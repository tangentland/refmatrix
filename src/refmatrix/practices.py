"""Practice packs: the slot contract, selection, the stance, supersede and amend, parameters
(task-H1.c3 D9 to D14; ADR-0007 #practice-select #practice-stance #practice-slots).

task-H1.c3 (plan-32, 2026-11-30). Until here a practice pack was a directory of units that
every project compiled (task-I1.c D2): its manifest, `practice.md`, was prose a reader followed,
the slot it named for a unit was a comment, and nothing checked that a pack held what its
manifest said. A composed project now SELECTS its packs (`practices` in `.claude/rmx-hooks.json`,
D10), and each active pack is held to the slot contract (D9):

    practice:
      slots:
        stance: stance.md
        test-run: [test-output-to-file, no-skipped-groups]
        test-authoring: "none: H1.d"
        ...

Every slot of SLOTS is named; a list names the pack's unit ids; `"none: <reason>"` is an empty
slot, printed with its reason (D14); every unit of the pack sits in one slot; the stance is at
most STANCE_MAX_BYTES of plain text (no heading, wikilink or `rel:` line: it is generated into
every rostered agent and `CLAUDE.md`, D11); two active packs never fill one slot.

A project changes a pack's unit with its own unit and a typed edge (D12): `rel: supersedes ->
[[practice-<name>#<unit>]]` replaces it (the same kind); `rel: amends -> ...` is merged into it
by kind (text appended; a deny's binds narrowed, and the merged deny must still fire on one of
the target's own `fire` envelopes, or it is a replacement; a check gains an exception test).
A unit may name parameters (`needs: [test-runner]`, `{{test-runner}}` in its patterns and text)
that the selected stacks' `supplies:` fill (D13); with no supplier the unit is inert.

`resolve` does all of it on the loaded layers, so the uncomposed path (every packaged pack
active, as before) and the composed one (`compose.render`) share it; every problem is a
`UnitError` in `layers.errors`, so the compile refuses and `--check` prints it. Nothing here
calls the daemon or opens the store.
"""
from __future__ import annotations

import copy
import json
import os
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

SLOTS = ("stance", "test-run", "test-authoring", "dispatch", "proof", "completion")
STANCE_MAX_BYTES = 600
EMPTY_PREFIX = "none:"
LOCAL_DIR = ".claude/practices"
MANIFEST = "practice.md"
PRACTICE_NONE = "practice: none"
_HEADING_LINE = re.compile(r"(?m)^#{1,6}[ \t]")
_REL_LINE = re.compile(r"(?m)^rel:")
_PARAM_RE = re.compile(r"\{\{([a-z][a-z0-9-]*)\}\}")
# the bind keys whose values are EREs (a parameter there becomes an alternation)
_ERE_KEYS = ("tool", "unless")
_ERE_SPECIAL = re.compile(r"([.\[\]()*+?{}|^$\\])")

# Every line a c3 `--check` (and `--apply`) prints, by class (bsd-h1c3-early S11 / AC-38, the
# class fix of PATTERN hint-route-not-followed per function, #class-fix-per-function): a line
# that names a command names the one that fixes it, and
# `tests/test_composition.py::test_every_practice_hint_works` follows it literally in each
# project kind the class prints in (`kinds`). `PRACTICE_LINES[cls] = (template, kinds)`.
PRACTICE_LINES: "dict[str, tuple[str, tuple[str, ...]]]" = {
    "active": ("  practice  {name} ({source}: {where})", ("uncomposed", "composed")),
    "none": (f"  {PRACTICE_NONE} (`practices: []`: no practice unit is compiled and no stance "
             "is rendered)", ("composed",)),
    "empty-slot": ("  practice  {name}: slot {slot} empty: {reason}", ("uncomposed", "composed")),
    "superseded": ("  practice  {target} superseded by {by} ({where})",
                   ("uncomposed", "composed")),
    "amended": ("  practice  {target} amended by {by} ({where})", ("uncomposed", "composed")),
    "inert": ("  practice  {unit} inert: no selected stack supplies {keys}, so it is not "
              "compiled", ("uncomposed", "composed")),
    "no-supply": ("  practice  stack {stack} supplies no {key} (needed by {unit})",
                  ("composed",)),
    "not-announced": (f"  {PRACTICE_NONE} is not announced at SessionStart: no rendered "
                      "SessionStart command prints it on startup or resume", ("composed",)),
    "stance-current": ("  generated CLAUDE.md (the practice stance region)", ("composed",)),
    "stance-missing-file": ("  missing   CLAUDE.md: the practice stance has no copy; `rmx "
                            "install-hooks --apply` writes the file", ("composed",)),
    "stance-no-pair": ("  out of sync CLAUDE.md: no practice stance pair; `rmx install-hooks "
                       "--apply` backs it up, then inserts the pair under the first heading",
                       ("composed",)),
    "stance-differs": ("  out of sync CLAUDE.md: the practice stance region differs from the "
                       "render; `rmx install-hooks --apply` rewrites the region", ("composed",)),
}
PRACTICE_CLASSES = tuple(PRACTICE_LINES)


def practice_line(cls: str, **fields: str) -> str:
    """The line of class `cls` (PRACTICE_LINES), its fields filled."""
    return PRACTICE_LINES[cls][0].format(**fields)


@dataclass
class Pack:
    """One active pack: `source` is `packaged` or `local`, `where` its directory as printed."""
    name: str
    source: str
    where: str
    manifest_where: str
    stance_where: str = ""
    slots: "dict | None" = None


@dataclass
class PracticeState:
    """What `resolve` did, for the compile (`record`), the render (`stance`) and `--check`
    (`lines`)."""
    packs: "list[Pack]" = field(default_factory=list)
    stance: "str | None" = None
    empty: "list[tuple[str, str, str]]" = field(default_factory=list)
    pairs: "list[tuple[str, str, str, str]]" = field(default_factory=list)
    inert: "list[tuple[str, str, list[str]]]" = field(default_factory=list)
    no_supply: "list[tuple[str, str, str]]" = field(default_factory=list)

    @property
    def record(self) -> "list[dict]":
        return [{"name": p.name, "source": p.source} for p in self.packs]

    def lines(self, *, composed: bool) -> "list[str]":
        """The D14 lines of `--check`, in a fixed order."""
        out = [practice_line("active", name=p.name, source=p.source, where=p.where)
               for p in self.packs]
        if not self.packs and composed:
            out.append(practice_line("none"))
        out += [practice_line("empty-slot", name=n, slot=s, reason=r) for n, s, r in self.empty]
        for verb, target, by, where in self.pairs:
            out.append(practice_line("superseded" if verb == "supersedes" else "amended",
                                     target=target, by=by, where=where))
        out += [practice_line("inert", unit=u, keys=", ".join(k)) for u, _w, k in self.inert]
        out += [practice_line("no-supply", stack=st, key=k, unit=u)
                for st, k, u in self.no_supply]
        return out


# ---- which packs ------------------------------------------------------------------------------

def packaged_names() -> "list[str]":
    """The practice packs the package ships: each `templates/practices/<name>/` that holds a
    file besides package plumbing (a release built with its pack files removed ships none)."""
    node = resources.files("refmatrix.templates") / "practices"

    def holds_files(d) -> bool:
        for c in d.iterdir():
            if c.name in ("__init__.py", "__pycache__") or c.name.endswith(".pyc"):
                continue
            if c.is_file() or (c.is_dir() and holds_files(c)):
                return True
        return False
    try:
        return sorted(c.name for c in node.iterdir()
                      if c.is_dir() and not c.name.startswith(("_", ".")) and holds_files(c))
    except (FileNotFoundError, NotADirectoryError):
        return []


def local_dir(project_root: Path, name: str) -> Path:
    return Path(project_root) / LOCAL_DIR / name


def local_packs(project_root: Path) -> "list[str]":
    """The local pack directories of `project_root` (`.claude/practices/<name>/`)."""
    d = Path(project_root) / LOCAL_DIR
    if not d.is_dir():
        return []
    return sorted(c.name for c in d.iterdir() if c.is_dir() and not c.name.startswith("."))


def local_names(project_root: Path, practices: "list[str] | None") -> "list[str]":
    """The active LOCAL packs: names in `practices` that no packaged pack holds and that have
    a local directory (an uncomposed project has none: None)."""
    if practices is None:
        return []
    shipped = set(packaged_names())
    have = set(local_packs(project_root))
    return [n for n in practices if n not in shipped and n in have]


def local_candidates(project_root: Path, name: str) -> "list[tuple[str, str, Path]]":
    from refmatrix import instructions
    out = []
    base = local_dir(project_root, name)
    for d in instructions.LAYER_DIRS:
        top = base / d
        if not top.is_dir():
            continue
        for p in sorted(top.rglob("*")):
            if p.is_file():
                inner = p.relative_to(top).as_posix()
                if instructions._unit_rel(inner, d):
                    out.append((d, inner, p))
    return out


def selection_problems(project_root: Path, practices: "list[str]") -> "list[str]":
    """D9's refusals of the selection itself (`compose.load`): a local pack named like a
    packaged one (whether or not selected: the name would mean two packs), and a name with no
    pack, packaged or local."""
    from refmatrix.compose import FLAGS_REL
    shipped = packaged_names()
    problems = []
    for name in local_packs(project_root):
        if name in shipped:
            problems.append(f"{LOCAL_DIR}/{name}/{MANIFEST}: a local pack named like the "
                            f"packaged practice {name}; rename the local pack (a packaged pack "
                            "is changed with `rel: supersedes` or `rel: amends`, task-H1.c D12)")
    have = set(local_packs(project_root))
    bad = [p for p in practices if p not in shipped and p not in have]
    if bad:
        problems.append(f"{FLAGS_REL}: `practices` names unknown practice(s) {', '.join(bad)}: no "
                        f"templates/practices/<name>/ pack (shipped: {', '.join(shipped)}) and no "
                        f"{LOCAL_DIR}/<name>/ in the project")
    return problems


# ---- the contract (D9) ------------------------------------------------------------------------

def _frontmatter(text: str) -> "tuple[dict | None, str]":
    import yaml
    if not text.startswith("---\n"):
        return None, text
    head, sep, body = text[4:].partition("\n---\n")
    if not sep:
        return None, text
    try:
        fm = yaml.safe_load(head)
    except yaml.YAMLError:
        return None, body
    return (fm if isinstance(fm, dict) else None), body


def _read(pack: Pack, rel: str, project_root: Path) -> "tuple[str | None, str]":
    """(text or None, why) of a file of `pack`."""
    try:
        if pack.source == "packaged":
            node = resources.files("refmatrix.templates") / "practices" / pack.name / rel
            return node.read_bytes().decode("utf-8"), ""
        return (local_dir(project_root, pack.name) / rel).read_bytes().decode("utf-8"), ""
    except FileNotFoundError:
        return None, "it does not exist"
    except (OSError, UnicodeDecodeError) as e:
        return None, f"it cannot be read ({type(e).__name__}: {e})"


def stance_problems(text: str) -> "list[tuple[str, str]]":
    """(rule, detail) of every way `text` (a stance) breaks D9."""
    out = []
    n = len(text.encode("utf-8"))
    if n > STANCE_MAX_BYTES:
        out.append(("stance over its size", f"the stance is {n:,} B; the limit is "
                                            f"{STANCE_MAX_BYTES} B (task-H1.c D9)"))
    if _HEADING_LINE.search(text):
        out.append(("stance holds a heading", "the stance is plain text: no heading line"))
    if "[[" in text:
        out.append(("stance holds a wikilink", "the stance is plain text: no `[[...]]` wikilink"))
    if _REL_LINE.search(text):
        out.append(("stance holds a rel: line", "the stance is plain text: no `rel:` edge line"))
    return out


def _contract(pack: Pack, units: list, project_root: Path, err) -> "str | None":
    """Check `pack` against D9; returns its stance text (None when the pack has none or it is
    refused)."""
    text, why = _read(pack, MANIFEST, project_root)
    if text is None:
        err(pack.manifest_where, "no practice manifest", f"the pack's {MANIFEST}: {why}")
        return None
    fm, _body = _frontmatter(text)
    pr = (fm or {}).get("practice")
    slots = pr.get("slots") if isinstance(pr, dict) else None
    if not isinstance(slots, dict):
        err(pack.manifest_where, "no slot map",
            "the frontmatter needs `practice: {slots: {...}}` naming every slot of "
            f"{', '.join(SLOTS)} (task-H1.c D9)")
        return None
    pack.slots = slots
    for slot in SLOTS:
        if slot not in slots:
            err(pack.manifest_where, "slot missing",
                f"the slot `{slot}` is not named; fill it, or write `{slot}: \"none: <reason>\"`")
    for slot in sorted(set(slots) - set(SLOTS), key=str):
        err(pack.manifest_where, "unknown slot", f"`{slot}` is not a slot ({', '.join(SLOTS)})")
    ids = {u.id: u for u in units}
    placed: "set[str]" = set()
    stance = None
    for slot in SLOTS:
        v = slots.get(slot)
        if v is None:
            continue
        if isinstance(v, str) and v.strip().lower().startswith(EMPTY_PREFIX):
            continue
        if slot == "stance":
            if not isinstance(v, str) or "/" in v or not v.endswith(".md"):
                err(pack.manifest_where, "bad stance slot",
                    "the stance slot names the pack's stance file (`stance.md`) or is "
                    "`\"none: <reason>\"`")
                continue
            pack.stance_where = f"{pack.where}/{v}"
            st, why = _read(pack, v, project_root)
            if st is None:
                err(pack.stance_where, "no stance file", f"the stance slot names {v}: {why}")
                continue
            _fm, body = _frontmatter(st)
            stance = body.strip()
            for rule, detail in stance_problems(stance):
                err(pack.stance_where, rule, detail)
            continue
        if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
            err(pack.manifest_where, "bad slot",
                f"the slot `{slot}` lists the pack's unit ids, or is `\"none: <reason>\"`")
            continue
        for uid in v:
            if uid not in ids:
                err(pack.manifest_where, "unknown unit",
                    f"the slot `{slot}` names `{uid}`, a unit the pack does not hold "
                    f"(it holds: {', '.join(sorted(ids)) or 'none'})")
            placed.add(uid)
    for uid, u in sorted(ids.items()):
        if uid not in placed:
            err(u.where, "unit in no slot",
                f"the pack's unit `{uid}` is in no slot of {pack.manifest_where}; name it in "
                "one")
    return stance


def _filled(slots: "dict | None") -> "set[str]":
    out = set()
    for slot, v in (slots or {}).items():
        if slot in SLOTS and not (isinstance(v, str)
                                  and v.strip().lower().startswith(EMPTY_PREFIX)):
            out.add(slot)
    return out


# ---- resolve -----------------------------------------------------------------------------------

def resolve(layers, project_root: "Path | str", practices: "list[str] | None",
            stacks: "dict[str, dict] | None") -> PracticeState:
    """The active packs of `layers` (`practices`: a composed project's selection; None: every
    packaged pack, as an uncomposed project compiles them), checked (D9), changed by the
    project's supersedes and amends (D12) and filled from `stacks` (D13). Problems are appended
    to `layers.errors`; returns the PracticeState."""
    from refmatrix import instructions
    project_root = Path(project_root)
    state = PracticeState()

    def err(where: str, rule: str, detail: str) -> None:
        layers.errors.append(instructions.UnitError(where, rule, detail))

    def drop(u) -> None:
        """`u` leaves the compile; its local file is printed as refused, never run as a unit
        (a deny's amendment has no `event` of its own)."""
        if u in layers.units:
            layers.units.remove(u)
        for lf in layers.local:
            if lf.unit is u:
                lf.unit, lf.error = None, "refused: see the refused line for this file"

    shipped = packaged_names()
    names = list(shipped) if practices is None else list(practices)
    for name in names:
        if name in shipped:
            where = f"refmatrix/templates/practices/{name}"
            state.packs.append(Pack(name, "packaged", where, f"{where}/{MANIFEST}"))
        elif name in local_packs(project_root):
            where = f"{LOCAL_DIR}/{name}"
            state.packs.append(Pack(name, "local", where, f"{where}/{MANIFEST}"))
    by_pack = {p.name: [u for u in layers.units if u.rel.startswith(f"practices/{p.name}/")]
               for p in state.packs}

    # D9: each pack's contract, then no slot filled twice
    stances: "list[tuple[Pack, str]]" = []
    for pack in state.packs:
        st = _contract(pack, by_pack[pack.name], project_root, err)
        if st is not None:
            stances.append((pack, st))
        for slot in SLOTS:
            v = (pack.slots or {}).get(slot)
            if isinstance(v, str) and v.strip().lower().startswith(EMPTY_PREFIX):
                state.empty.append((pack.name, slot, v.strip()[len(EMPTY_PREFIX):].strip()
                                    or "(no reason given)"))
    seen: "dict[str, str]" = {}
    # two packs filling one slot is a SELECTION's fault (D9): an uncomposed project selects
    # nothing (every packaged pack compiles, as task-I1.c left it), so the rule is not its
    for pack in (state.packs if practices is not None else []):
        for slot in sorted(_filled(pack.slots)):
            if slot in seen:
                err(pack.manifest_where, "two packs fill one slot",
                    f"the slot `{slot}` is filled by {seen[slot]} and by {pack.name}; select "
                    "one of them, or empty the slot in one (`\"none: <reason>\"`)")
            else:
                seen[slot] = pack.name
    if stances:
        state.stance = stances[0][1]

    # D12: the project's supersedes and amends
    pack_units = {u.id: (name, u) for name, us in by_pack.items() for u in us}
    for u in list(layers.units):
        if u.edge is None or u.layer != "local" or u.rel.startswith("practices/"):
            continue
        verb, doc, target_id = u.edge
        if not doc.startswith("practice-"):
            err(u.where, f"{verb} a unit that is not a practice unit",
                f"`rel: {verb} -> [[{doc}#{target_id}]]`: only a practice pack's unit "
                "(`[[practice-<name>#<unit>]]`) can be superseded or amended (task-H1.c D12)")
            drop(u)
            continue
        pname = doc[len("practice-"):]
        if pname not in by_pack:
            err(u.where, f"{verb} a target in no active pack",
                f"`[[{doc}#{target_id}]]`: the practice {pname} is not an active pack here "
                f"(active: {', '.join(by_pack) or 'none'})")
            drop(u)
            continue
        hit = next((t for t in by_pack[pname] if t.id == target_id), None)
        if hit is None or hit not in layers.units:
            err(u.where, f"{verb} a unit the pack does not hold",
                f"`[[{doc}#{target_id}]]`: practice {pname} holds no unit `{target_id}` "
                f"(it holds: {', '.join(sorted(t.id for t in by_pack[pname])) or 'none'}); "
                "nothing to amend or supersede")
            drop(u)
            continue
        if verb == "supersedes":
            if u.kind != hit.kind:
                err(u.where, "supersedes with another kind",
                    f"`{u.id}` is a {u.kind} and supersedes `{target_id}`, a {hit.kind}: a "
                    "superseding unit is of the target's kind")
                drop(u)
                continue
            layers.units.remove(hit)
            state.pairs.append(("supersedes", target_id, u.id, u.where))
            continue
        merged = _amend(hit, u, err)
        if merged is None:
            drop(u)
            continue
        layers.units.remove(u)
        layers.units[layers.units.index(hit)] = merged
        state.pairs.append(("amends", target_id, u.id, u.where))
        # the amendment's fixtures run against the merged unit (`--check`)
        for lf in layers.local:
            if lf.unit is u:
                lf.unit = instructions.Unit(
                    id=merged.id, kind=merged.kind,
                    spec=dict(merged.spec, fixtures=u.spec.get("fixtures") or {}),
                    body=merged.body, text=merged.text, where=u.where, rel=u.rel,
                    layer="local")

    # D13: parameters
    stacks = stacks or {}
    for name, us in by_pack.items():
        for u in us:
            if u not in layers.units:
                continue
            filled = _parameters(u, stacks, state, err)
            if filled is None:
                layers.units.remove(u)
                for lf in layers.local:
                    if lf.unit is u:
                        lf.unit = None
                        lf.error = None
            else:
                layers.units[layers.units.index(u)] = filled
                for lf in layers.local:
                    if lf.unit is u:
                        lf.unit = filled
    return state


# ---- amend (D12) -------------------------------------------------------------------------------

def _ere_alt(a: str, b: str) -> str:
    return f"({a})|({b})"


def _amend(target, am, err):
    """`target` with `am` merged into it, by kind; None (and a problem) when refused."""
    from refmatrix import instructions
    if am.kind != target.kind:
        err(am.where, "amends with another kind",
            f"`{am.id}` is a {am.kind} and amends `{target.id}`, a {target.kind}")
        return None
    spec = copy.deepcopy(target.spec)
    text = target.text
    if am.kind in ("rule", "skill", "inject"):
        if not am.text:
            err(am.where, "amendment with no text", "a text amendment appends its text")
            return None
        text = f"{target.text}\n\n{am.text}" if target.text else am.text
        limit = instructions.SIZE_LIMITS[am.kind]
        size = len(text.encode("utf-8"))
        if size > limit:
            err(am.where, "amended text over its size limit",
                f"`{target.id}`'s text with the amendment is {size:,} B; the limit for "
                f"{am.kind} units is {limit:,} B (task-H1.c D12)")
            return None
    elif am.kind in ("deny", "ask"):
        if am.text:
            err(am.where, "amendment holds text",
                "a deny's amendment holds only binds; the reason is the target's")
            return None
        for i, b in enumerate(spec.get("bind") or []):
            for a in am.spec.get("bind") or []:
                if "unless" in a:
                    b["unless"] = (_ere_alt(b["unless"], a["unless"]) if b.get("unless")
                                   else a["unless"])
                for k, v in (a.get("match") or {}).items():
                    if k in (b.get("match") or {}):
                        err(am.where, "amendment changes a match",
                            f"bind[{i}].match.{k} is the target's; an amendment adds match "
                            "pairs, it does not replace one")
                        return None
                    b.setdefault("match", {})[k] = v
                for k in ("who", "where", "when"):
                    if k in a:
                        if k in b and b[k] != a[k]:
                            err(am.where, "amendment changes a binding",
                                f"bind[{i}].{k} is {b[k]!r} in the target; an amendment narrows "
                                "a bind, it does not replace one of its keys")
                            return None
                        b[k] = a[k]
        probe = instructions.Unit(
            id=target.id, kind=target.kind,
            spec=dict(spec, fixtures={"fire": (target.spec.get("fixtures") or {}).get("fire")
                                      or [], "pass": []}),
            body=target.body, text=target.text, where=target.where, rel=target.rel,
            layer=target.layer)
        if not any(r.ok for r in instructions.run_fixtures(probe)):
            err(am.where, "amendment is a replacement",
                f"after the amendment no `fire` envelope of `{target.id}` fires: it replaces "
                "the unit, so write it as `rel: supersedes` (task-H1.c D12)")
            return None
    else:   # check: an exception test
        spec["exception"] = {"run": am.spec["run"], "by": am.id}
    return instructions.Unit(id=target.id, kind=target.kind, spec=spec, body=target.body,
                             text=text, where=target.where, rel=target.rel, layer=target.layer)


# ---- parameters (D13) --------------------------------------------------------------------------

def _values(key: str, stacks: "dict[str, dict]") -> "list[str]":
    out: "list[str]" = []
    for stack in sorted(stacks):
        v = (stacks[stack] or {}).get(key)
        for x in (v if isinstance(v, list) else [v] if v is not None else []):
            if isinstance(x, (str, int, float)) and str(x) not in out:
                out.append(str(x))
    return out


def _ere(v: str) -> str:
    return _ERE_SPECIAL.sub(r"\\\1", v)


def _sub(text: str, vals: "dict[str, list[str]]", how: str) -> str:
    def one(m):
        vs = vals[m.group(1)]
        if how == "ere":
            return "(" + "|".join(_ere(v) for v in vs) + ")"
        if how == "first":
            return vs[0]
        return " or ".join(vs)
    return _PARAM_RE.sub(one, text)


def _prefilter(text: str, vals: "dict[str, list[str]]") -> "str | None":
    """A prefilter is one literal every filled value must hold: the common prefix of the
    values (None: no prefilter, every envelope of the event is read)."""
    from refmatrix import instructions
    m = _PARAM_RE.search(text)
    if m is None:
        return text
    vs = vals[m.group(1)]
    # one value: the literal as written; more: their common prefix, and no text after it (it
    # no longer follows the prefix in every value)
    out = text[:m.start()] + (vs[0] + text[m.end():] if len(vs) == 1
                              else os.path.commonprefix(vs))
    if (not out.strip() or any(c in out for c in instructions.PREFILTER_FORBIDDEN)
            or _PARAM_RE.search(out)):
        return None
    return out


def _parameters(u, stacks, state: PracticeState, err):
    """`u` with its `{{param}}`s filled (the unit itself when it names none); None when a
    parameter has no supplier (inert, recorded)."""
    from refmatrix import instructions
    needs = u.spec.get("needs") or []
    raw = json.dumps(u.spec) + u.text
    used = sorted(set(_PARAM_RE.findall(raw)))
    if not needs and not used:
        return u
    undeclared = [k for k in used if k not in needs]
    if undeclared:
        err(u.where, "parameter not in needs",
            f"`{{{{{undeclared[0]}}}}}` is used but `needs` does not list it")
        return u
    vals = {k: _values(k, stacks) for k in needs}
    for stack in sorted(stacks):
        for k in needs:
            if (stacks[stack] or {}).get(k) is None:
                state.no_supply.append((stack, k, u.id))
    missing = [k for k in needs if not vals[k]]
    if missing:
        state.inert.append((u.id, u.where, missing))
        return None
    spec = copy.deepcopy(u.spec)
    for b in spec.get("bind") or []:
        for k in _ERE_KEYS:
            if isinstance(b.get(k), str):
                b[k] = _sub(b[k], vals, "ere")
        for k, v in list((b.get("match") or {}).items()):
            if isinstance(v, str):
                b["match"][k] = _sub(v, vals, "ere")
        if isinstance(b.get("prefilter"), str):
            pre = _prefilter(b["prefilter"], vals)
            if pre is None:
                b.pop("prefilter")
            else:
                b["prefilter"] = pre
        when = b.get("when") or {}
        for state_arg in when.values():
            if isinstance(state_arg, dict) and isinstance(state_arg.get("paths"), list):
                out = []
                for pth in state_arg["paths"]:
                    m = _PARAM_RE.fullmatch(pth) if isinstance(pth, str) else None
                    out += vals[m.group(1)] if m else [_sub(pth, vals, "first")]
                state_arg["paths"] = out
    fx = spec.get("fixtures") or {}
    spec["fixtures"] = json.loads(_sub(json.dumps(fx), vals, "first")) if fx else fx
    filled = instructions.Unit(id=u.id, kind=u.kind, spec=spec, body=u.body,
                               text=_sub(u.text, vals, "text"), where=u.where, rel=u.rel,
                               layer=u.layer, edge=u.edge)
    if _PARAM_RE.search(json.dumps(spec) + filled.text):
        err(u.where, "parameter left unfilled", "a `{{...}}` is left after the fill")
    return filled


# ---- the stance (D11) --------------------------------------------------------------------------

def stance_region(stance: "str | None") -> str:
    """The generated region between the stance markers: the stance on its own lines, or empty
    (no active stance)."""
    return f"\n{stance}\n" if stance else "\n"


def with_stance(text: str, stance: "str | None") -> str:
    """An agent core with the stance at its marker (D11); a core with no marker unchanged, and
    with no stance the core keeps its bare marker."""
    from refmatrix.instructions import STANCE_BEGIN, STANCE_END, STANCE_MARKER
    if not stance or STANCE_MARKER not in text:
        return text
    return text.replace(STANCE_MARKER, STANCE_BEGIN + stance_region(stance) + STANCE_END, 1)


def regions(text: str) -> "list[str]":
    """The text between each stance marker pair of `text`."""
    from refmatrix.instructions import STANCE_BEGIN, STANCE_END
    return re.findall(re.escape(STANCE_BEGIN) + r"(.*?)" + re.escape(STANCE_END), text, re.S)


def claude_md(current: "str | None", stance: "str | None") -> "str | None":
    """The project's `CLAUDE.md` with its stance region rendered (D11), or None when nothing is
    to be written: with a pair, the region holds the stance (empty with none); with no pair and a
    stance, the pair goes under the first heading (or on top of a file with none); with no file
    and a stance, a file holding the pair; with no stance and no pair (or no file), nothing."""
    from refmatrix.instructions import STANCE_BEGIN, STANCE_END
    block = STANCE_BEGIN + stance_region(stance) + STANCE_END
    if current is not None and STANCE_BEGIN in current and STANCE_END in current:
        return re.sub(re.escape(STANCE_BEGIN) + r".*?" + re.escape(STANCE_END),
                      lambda _m: block, current, count=1, flags=re.S)
    if not stance:
        return None
    if current is None:
        return block + "\n"
    lines = current.splitlines(keepends=True)
    for i, ln in enumerate(lines):
        if _HEADING_LINE.match(ln):
            head = "".join(lines[:i + 1])
            if not head.endswith("\n"):
                head += "\n"
            return head + "\n" + block + "\n" + "".join(lines[i + 1:])
    return block + "\n\n" + current


# ---- SessionStart (D14) ------------------------------------------------------------------------

def practice_lines(root: "Path | str", raw: str) -> "list[str]":
    """The SessionStart line of D14: `practice: none ...` on `startup` and `resume` when the
    compiled file records `practices: []`; nothing on `compact` or `clear`, with a practice
    active, with no compiled file, or with no `practices` key (a missing key is never `[]`:
    bsd-h1c3-early S2). `root` is the store the entry was generated for; the compiled file is
    beside it, in its project. An envelope that is not JSON, or a compiled file that cannot be
    read, raises ValueError naming it (the caller says it and exits 1, counted)."""
    from refmatrix.instructions import COMPILED_REL
    try:
        env = json.loads(raw) if raw.strip() else {}
    except ValueError as e:
        raise ValueError(f"the SessionStart envelope is not JSON ({e})") from None
    if not isinstance(env, dict) or env.get("source") not in ("startup", "resume"):
        return []
    cp = Path(root).parent / COMPILED_REL
    try:
        doc = json.loads(cp.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:
        raise ValueError(f"the compiled table {cp} cannot be read ({type(e).__name__}: {e})"
                         ) from None
    if not isinstance(doc, dict) or doc.get("practices") != []:
        return []
    return [f"rmx rules: {PRACTICE_NONE}: this project selects no practice pack "
            "(`practices: []` in .claude/rmx-hooks.json), so no practice unit runs and no "
            "stance is rendered"]


def announced(hooks: dict) -> bool:
    """Does a rendered SessionStart command print the D14 line on both `startup` and
    `resume`? Judged on the rendered hook block (bsd-h1c3-early S2): the dispatcher's
    SessionStart entry (`rules fire --event SessionStart`) under a matcher that selects both.
    Since bsd-0900 B1 that entry renders beside every counted producer (`hooks.
    _add_failure_report_entry`), the `instructions` option off included, so only a project
    whose rmx block is not managed (`--no-claude`) is not announced."""
    def selects(matcher, value: str) -> bool:
        if matcher in (None, "", "*"):
            return True
        try:
            return re.fullmatch(matcher, value) is not None
        except re.error:
            return False
    hit = {"startup": False, "resume": False}
    for e in (hooks or {}).get("SessionStart", []):
        for hk in e.get("hooks", []):
            if "rules fire --event SessionStart" not in str(hk.get("command", "")):
                continue
            for src in hit:
                hit[src] = hit[src] or selects(e.get("matcher"), src)
    return all(hit.values())
