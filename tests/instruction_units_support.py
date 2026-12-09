"""Shared harness for task I1.b1's tests (units, the compiler, the fixture runner, the parity
gate): `tests/test_instruction_units.py`, the parity cases of `tests/test_hooks_reproducible.py`
and `tests/test_repo_hooks_in_sync.py`.

Not a test module (no `test_` prefix). Everything enters through the dev `rmx` as a child
process (`tests/task21_1_support.py`'s `run_rmx`: the clone's `src` first on `PYTHONPATH`, the
sandbox `HOME`, `REFMATRIX_ROOT` = the per-test sandbox store), in the sandbox project that store
sits in (`<sandbox>/r/<n>/`, a short `mkdtemp()`-style root made by the conftest). Nothing here
patches `src/`; the only state built is real files on disk and real `git`.

The unit format these tests pin (task-I1.b1 #d1, ADR-0007 #units #binding #fixtures) is what
the files under `tests/fixtures/instruction_units/` hold: GMD frontmatter plus a `unit:` map
(`kind`, `bind` list, `priority`, `census`, `fixtures`, `from`, and for checks `on` / `run`);
the unit's text is the markdown body after the frontmatter, stripped, or the section a
`from: <skill id>#<anchor>` names. Local units live in the project's `.claude/` under the
directory of their kind: `triggers/` (deny, ask, inject), `checks/`, `rules/`,
`skills/<id>/SKILL.md`.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from tests import task21_1_support as h

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
FIX = REPO / "tests" / "fixtures" / "instruction_units"
SAMPLE = FIX / "sample"
PLANTED = FIX / "planted"
PACKAGED_SAMPLE = FIX / "packaged"
TEMPLATES = SRC / "refmatrix" / "templates"
# The packaged layer (task-I1.b1 #d2): units ship under these template directories.
PACKAGED_DIRS = ("triggers", "checks", "rules", "skills", "practices")
COMPILED = Path(".claude") / "rmx-instructions.json"

# The sample units a sandbox project gets as its LOCAL layer, one of each kind the probes allow.
# task-I1.v (L284): P2 holds, `ASK_VERIFIED` is on, so `sample-ask` compiles and is among them.
# P1b holds, `CONTEXT_VERIFIED` is on, so `sample-context` is delivered beside the call and no
# longer lands on PostToolUse; `sample-post` (a `mode: post` inject on Edit) keeps a local unit
# that delivers after the call, so a default project still renders both tool entries.
LOCAL_SAMPLES = ("sample-deny", "sample-ask", "sample-gate", "sample-context", "sample-post",
                 "sample-check", "sample-rule", "sample-skill")

# The install-hooks flags every sandbox apply uses: no user-level writes (agent-env, search
# scripts), no briefing; git hooks only where a test asks for them.
APPLY_ARGS = ("install-hooks", "--no-briefing", "--no-agent-env", "--no-search",
              "--apply", "--force")


def frontmatter(path: Path) -> "tuple[dict, str]":
    """(frontmatter dict, body) of a unit file, read the plain way (`---` fences, YAML)."""
    text = Path(path).read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path}: no frontmatter"
    head, _, body = text[4:].partition("\n---\n")
    return yaml.safe_load(head) or {}, body


def unit_files(base: Path) -> "list[Path]":
    """Every `.md` under `base` whose frontmatter carries a `unit:` map, sorted."""
    out = []
    for p in sorted(Path(base).rglob("*.md")):
        try:
            fm, _ = frontmatter(p)
        except AssertionError:
            continue
        if isinstance(fm.get("unit"), dict):
            out.append(p)
    return out


def sample_path(uid: str) -> Path:
    hits = [p for p in unit_files(SAMPLE) if frontmatter(p)[0].get("id") == uid]
    assert len(hits) == 1, f"sample unit {uid}: {hits}"
    return hits[0]


def local_target(proj: Path, sample: Path) -> Path:
    """Where a sample unit goes in a project's local layer: the same path under `.claude/`
    as under the sample directory (`triggers/x.md`, `skills/<id>/SKILL.md`, …)."""
    return Path(proj) / ".claude" / sample.relative_to(SAMPLE)


def install_local(proj: Path, ids=LOCAL_SAMPLES) -> "dict[str, Path]":
    """Copy the named sample units into the project's local layer; {id: installed path}."""
    out = {}
    for uid in ids:
        src = sample_path(uid)
        dst = local_target(proj, src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out[uid] = dst
    return out


def sandbox() -> "tuple[Path, Path]":
    """(store root, project dir) of THIS test's sandbox store (the conftest's per-test
    `REFMATRIX_ROOT`, `<sandbox>/r/<n>/.refmatrix`)."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    return root, root.parent


def rmx(root: Path, *args, timeout: float = 60, **extra) -> subprocess.CompletedProcess:
    """The dev `rmx` against the sandbox store, cwd = its project."""
    return h.run_rmx(list(args), root=root, cwd=root.parent, timeout=timeout, **extra)


def apply(root: Path, *, git: bool = False, **extra) -> subprocess.CompletedProcess:
    args = list(APPLY_ARGS)
    if not git:
        args.insert(1, "--no-git")
    return rmx(root, *args, **extra)


def check(root: Path, **extra) -> subprocess.CompletedProcess:
    """`rmx install-hooks --check`, with the mod loaded by the user settings of
    `mod_config_dir()` unless the caller names its own `CLAUDE_CONFIG_DIR` (CF2, task-cf2
    `#risks`: a project whose agents list `mcp__rmx__` tools fails the runtime leg with
    `mod-off` when no settings scope loads a mod; the projects checked here are checked for
    their artifacts, so their sessions have the mod)."""
    extra.setdefault("CLAUDE_CONFIG_DIR", mod_config_dir())
    return rmx(root, "install-hooks", "--check", **extra)


_MOD_CONFIG: "list[str]" = []


def mod_config_dir() -> str:
    """A Claude config dir whose user `settings.json` loads a mod (`env.CLAUDE_CODE_PLUGIN_DIRS`)
    serving this release's tools: `<dir>/../mod` holds `.claude-plugin/plugin.json` (name `rmx`)
    and `modgen.render()`'s `verb-schema.json`. Built once per run under the sandbox's short
    root; the HOME stays the caller's (green-cf2, task-cf2 `#risks`)."""
    if not _MOD_CONFIG:
        base = short_home("ivmod")
        mod = base / "mod"
        (mod / ".claude-plugin").mkdir(parents=True)
        (mod / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": "rmx", "version": "9.8.7"}) + "\n", encoding="utf-8")
        (mod / "src" / "generated").mkdir(parents=True)
        (mod / "src" / "generated" / "verb-schema.json").write_text(
            json.dumps(real_verb_schema()) + "\n", encoding="utf-8")
        (base / "claude").mkdir()
        (base / "claude" / "settings.json").write_text(
            json.dumps({"env": {"CLAUDE_CODE_PLUGIN_DIRS": str(mod)}}) + "\n", encoding="utf-8")
        _MOD_CONFIG.append(str(base / "claude"))
    return _MOD_CONFIG[0]


def out_of(r: subprocess.CompletedProcess) -> str:
    return (r.stdout or "") + (r.stderr or "")


def lines_with(text: str, *needles: str) -> "list[str]":
    """The output lines that carry every needle (a class word and a file name on ONE line)."""
    return [ln for ln in text.splitlines() if all(n in ln for n in needles)]


def compiled_bytes(proj: Path) -> "bytes | None":
    p = Path(proj) / COMPILED
    return p.read_bytes() if p.exists() else None


# ---- a refmatrix that ships a packaged rule -------------------------------------------------
#
# No unit ships in b1 (task-I1.b #c-no-units), yet AC-4's first case edits "a generated rule".
# A generated rule needs a template, so the tests build the real state: a copy of this
# checkout's `refmatrix` package whose `templates/rules/` holds one rule unit, put first on the
# child's PYTHONPATH. The child runs that copy (asserted below), the way a consumer runs a
# release that ships a rule. Nothing in `src/` is patched or redirected.

_PROBE_CONSTANTS = ("ASK_VERIFIED", "CONTEXT_VERIFIED")


def set_probes_off(pkg: Path) -> None:
    """task-I1.v (L284): in a COPY of the package (`pkg` = `<site>/refmatrix`), the two probe
    constants as they were committed before P1b and P2 held: each literal line `NAME = True` /
    `NAME = False` of `instructions.py` becomes `NAME = False`. The copy is then a release with
    the probes off, the state the compile refusals, the `fallback:` routes and the PostToolUse
    dedupe of a `post` fallback still exist for (the code keeps those branches, so their
    off-state cases stay). Each literal must be found exactly once: a renamed or moved constant
    fails here, never silently leaves the copy on. L351: the copy's packaged `ask` units are
    its denies again (`asks_as_denies`), since a release with ASK_VERIFIED off ships none."""
    import re
    f = Path(pkg) / "instructions.py"
    text = f.read_text(encoding="utf-8")
    for name in _PROBE_CONSTANTS:
        text, n = re.subn(rf"(?m)^{name} = (?:True|False)$", f"{name} = False", text)
        assert n == 1, f"{f}: the literal `{name} = <bool>` is not on exactly one line ({n})"
    f.write_text(text, encoding="utf-8")
    asks_as_denies(sorted((Path(pkg) / "templates").rglob("*.md")))


def asks_as_denies(files) -> int:
    """L351 (2026-11-29): window 1 ships I1.c's fifteen denies as `kind: ask` units. A release
    with the probes off (before P2 held, I1.v) could not compile an `ask`, so in that release
    they were denies, as they are again once an L-row promotes them. In each unit file of
    `files` (copies: the probe-off package, a sandbox's local layer) the frontmatter's one
    `  kind: ask` line becomes `  kind: deny`; how many were rewritten. Each file is then read
    back the plain way and none may still be an `ask`: a unit format the rewrite misses fails
    here, never leaves the probe-off release refusing units nobody planted."""
    import re
    n = 0
    for f in files:
        f = Path(f)
        text = f.read_text(encoding="utf-8")
        if not text.startswith("---\n"):
            continue
        head, sep, body = text[4:].partition("\n---\n")
        if not sep or not re.search(r"(?m)^unit:$", head):
            continue        # not a unit (a command's or a skill's frontmatter)
        head, k = re.subn(r"(?m)^  kind: ask$", "  kind: deny", head)
        if k:
            f.write_text("---\n" + head + sep + body, encoding="utf-8")
            n += k
        fm = yaml.safe_load(head) or {}
        unit = fm.get("unit") if isinstance(fm, dict) else None
        assert not (isinstance(unit, dict) and unit.get("kind") == "ask"), (
            f"{f}: still an `ask` unit after the probe-off rewrite")
    return n


def _assert_probes_off(pp: str) -> None:
    r = subprocess.run([sys.executable, "-c",
                        "import refmatrix.instructions as i; "
                        "print(i.ASK_VERIFIED, i.CONTEXT_VERIFIED)"],
                       env=h.clean_env(PYTHONPATH=pp), capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 0 and r.stdout.split() == ["False", "False"], (
        f"the probe-off overlay's constants are not both off in a child: {r.stdout!r} "
        f"{r.stderr[-400:]!r}")


_PROBE_OFF_SITE: "list[Path]" = []


def probe_off_pythonpath() -> str:
    """The child PYTHONPATH of a copy of this checkout's package, every packaged unit kept, with
    the probe constants off (`set_probes_off`). Built once per test process under a short
    `mkdtemp()` root; the copy is read-only for the tests, so one build serves them all."""
    import tempfile
    if not _PROBE_OFF_SITE:
        site = build_overlay_site(Path(tempfile.mkdtemp(prefix="probeoff-")), ships=(),
                                  probes_off=True)
        _PROBE_OFF_SITE.append(site)
    return overlay_pythonpath(_PROBE_OFF_SITE[0])


def probe_off_apply(root: Path) -> "tuple[dict, dict]":
    """(extra env for every child, the hook block): the project of `root` compiled and rendered
    by a real `install-hooks --apply --instructions <every b3 event>` run by the probe-off copy,
    so both the table and the dispatcher entries are the probe-off release's. Fire the entries
    with `**extra` too, so the dispatcher that decides is that release's as well."""
    extra = dict(PYTHONPATH=probe_off_pythonpath())
    r = rmx(root, "install-hooks", "--no-git", "--no-briefing", "--no-agent-env", "--no-search",
            "--apply", "--force", "--instructions", ",".join(DISPATCH_EVENTS), **extra)
    assert r.returncode == 0, f"fixture: probe-off --apply failed: {out_of(r)[-1500:]}"
    return extra, settings_hooks(root.parent)


def build_overlay_site(dest: Path,
                       ships: "tuple[str, ...]" = ("rules/sample-packaged-rule.md",), *,
                       strip_packaged: bool = False, probes_off: bool = False) -> Path:
    """`dest/refmatrix`: a copy of this checkout's package whose `templates/` also ships each
    file of `ships` (paths under `tests/fixtures/instruction_units/packaged/`; default the one
    packaged rule). `strip_packaged` (task-I1.c): first remove every packaged unit file of the
    copy (`templates/{triggers,checks,rules,skills,practices}/**/*.md`), so the copy is a
    release that ships no unit, the state I1.b1's zero-unit rulings were made in.
    `probes_off` (task-I1.v): the copy's probe constants are off (`set_probes_off`). Returns
    `dest` (the PYTHONPATH entry)."""
    pkg = Path(dest) / "refmatrix"
    shutil.copytree(SRC / "refmatrix", pkg,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if probes_off:
        set_probes_off(pkg)
    if strip_packaged:
        for d in PACKAGED_DIRS:
            for f in sorted((pkg / "templates" / d).rglob("*.md")):
                f.unlink()
    for rel in ships:
        target = pkg / "templates" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        init = target.parent / "__init__.py"
        if not init.exists():
            init.write_text("")
        shutil.copyfile(PACKAGED_SAMPLE / rel, target)
    cohere_packs(pkg / "templates")
    pp = overlay_pythonpath(dest)
    r = subprocess.run([sys.executable, "-c", "import refmatrix; print(refmatrix.__file__)"],
                       env=h.clean_env(PYTHONPATH=pp), capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 0 and r.stdout.strip().startswith(str(pkg)), (
        f"the overlay package is not what a child imports: {r.stdout!r} {r.stderr!r}")
    if probes_off:
        _assert_probes_off(pp)
    return Path(dest)


def cohere_packs(templates: Path) -> None:
    """Keep each packaged practice manifest of a fixture release (`templates/practices/*/`)
    true to the units the release still ships (task-H1.c3 D9): a site that removes unit files
    (`build_no_unit_site`, `build_no_check_site`) would otherwise ship a manifest naming units
    it does not hold, which the slot contract refuses. A slot whose units are all gone becomes
    `"none: not shipped in this fixture release"`."""
    for man in sorted(Path(templates).glob("practices/*/practice.md")):
        text = man.read_text(encoding="utf-8")
        head, sep, body = text[4:].partition("\n---\n")
        fm = yaml.safe_load(head) or {}
        slots = (fm.get("practice") or {}).get("slots")
        if not isinstance(slots, dict):
            continue
        ids = set()
        for f in man.parent.rglob("*.md"):
            if f.name in ("practice.md", "stance.md"):
                continue
            ufm, _ = frontmatter_of(f.read_text(encoding="utf-8"))
            if isinstance(ufm.get("unit"), dict):
                ids.add(ufm.get("id"))
        changed = False
        for slot, v in list(slots.items()):
            if isinstance(v, list):
                kept = [x for x in v if x in ids]
                if kept != v:
                    changed = True
                    slots[slot] = kept or "none: not shipped in this fixture release"
        if not changed:
            continue                    # a release that ships the whole pack keeps its bytes
        man.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True)
                       + "---\n" + body, encoding="utf-8")


def overlay_pythonpath(site: Path) -> str:
    """The child PYTHONPATH with `site` in place of this checkout's `src`."""
    rest = [p for p in h.clean_env()["PYTHONPATH"].split(os.pathsep)
            if p and p != str(SRC)]
    return os.pathsep.join([str(site)] + rest)


# ---- task-H1.b: the stack-neutral cores, the SDD commands and the pack files ---------------
#
# The names H1.b packages (task-H1.b #m-roles, #m-commands): twelve role cores beside the
# curator, thirteen SDD commands beside H1.a's six project and two user-level commands. The
# one-path builder and the runner (agent-defs, L363: no general-purpose agent for rmx work,
# L362) make fourteen; row 1l (L392) retires ch-test-engineer, ch-implementer and ch-gap-master:
# eleven cores remain.

CORE_ROLES = ("ch-alignment", "ch-architect", "ch-bsd", "ch-builder", "ch-code-reviewer",
              "ch-doc-writer", "ch-performance-tuner", "ch-runner", "ch-security-auditor",
              "ch-work-summary", "general-purpose")
SDD_COMMANDS = ("ch-analyze", "ch-audit", "ch-bsd", "ch-clarify", "ch-constitution",
                "ch-crucible", "ch-handoff", "ch-implement", "ch-plan", "ch-review",
                "ch-specify", "ch-tasks", "ch-test-gen")
SESSION_COMMANDS = ("commit-state", "detour", "return", "stash", "stash-list", "stash-pop")
USER_COMMANDS = ("recall-state", "save-state")
# ADR-0007 #packs-first: the stacks the first packs cover. A skill directory named `<x>-<one of
# these>` is shaped like a cell, so it must be named for a packaged role (AC-4).
FIRST_STACKS = ("python", "shell", "postgres", "node", "node-express", "docker")


def packaged_agent_names() -> "list[str]":
    """The packaged agents' names (file stems), read the installer's way
    (`importlib.resources`, task-H1.b risk 2)."""
    from importlib import resources
    return sorted(p.name[:-3] for p in resources.files("refmatrix.templates.agents").iterdir()
                  if p.is_file() and p.name.endswith(".md"))


def packaged_tree(dirs: "tuple[str, ...]" = ("rules", "skills")) -> "dict[str, bytes]":
    """{path under templates/: bytes} of every packaged file under `dirs`, read through
    `importlib.resources` (package plumbing excluded)."""
    from importlib import resources

    out: "dict[str, bytes]" = {}

    def walk(node, prefix: str) -> None:
        for c in sorted(node.iterdir(), key=lambda q: q.name):
            if c.name in ("__init__.py", "__pycache__") or c.name.endswith(".pyc"):
                continue
            rel = f"{prefix}/{c.name}"
            if c.is_dir():
                walk(c, rel)
            elif c.is_file():
                out[rel] = c.read_bytes()

    root = resources.files("refmatrix.templates")
    for d in dirs:
        if (root / d).is_dir():
            walk(root / d, d)
    return out


def pack_of(rel: str, roles) -> "tuple[str | None, str] | None":
    """(role, stack) when `rel` (a path under `templates/`) is a pack file by task-H1.b #d6,
    read here independently of `src/` (the second hand on D6): `rules/stack-<x>.md` is
    (None, x); a file under `skills/<role>-<x>/`, `<role>` the LONGEST packaged agent name the
    directory starts with (followed by `-`), is (role, x). Anything else: None."""
    parts = rel.split("/")
    if (len(parts) == 2 and parts[0] == "rules" and parts[1].startswith("stack-")
            and parts[1].endswith(".md") and len(parts[1]) > len("stack-.md")):
        return None, parts[1][len("stack-"):-len(".md")]
    if len(parts) >= 3 and parts[0] == "skills":
        d = parts[1]
        hits = [r for r in roles if d.startswith(r + "-") and len(d) > len(r) + 1]
        if hits:
            role = max(hits, key=len)
            return role, d[len(role) + 1:]
    return None


def pack_files(tree: "dict[str, bytes]", roles) -> "dict[str, tuple[str | None, str]]":
    """{rel: (role, stack)} of the pack files in `tree`."""
    return {rel: p for rel in sorted(tree) if (p := pack_of(rel, roles)) is not None}


def frontmatter_of(text: str) -> "tuple[dict, str]":
    """`frontmatter` for text in hand (a packaged file's bytes, decoded)."""
    assert text.startswith("---\n"), "no frontmatter"
    head, _, body = text[4:].partition("\n---\n")
    return yaml.safe_load(head) or {}, body


PACK_CELL_MAX_BYTES = 6000      # task-H1.b #d4, ADR-0007 #composition-rules
DETECT_KEYS = frozenset({"manifests", "extensions", "requires", "dependencies"})  # H1.c #d2


def pack_problems(tree: "dict[str, bytes]", roles) -> "list[str]":
    """`rel: problem` for every pack file of `tree` that is not well formed (task-H1.b AC-4):

    - a cell (`skills/<role>-<x>/SKILL.md`) is at most 6,000 B, a `skill` unit with a
      `SubagentStart` bind for `agent:<role>` and no `agent:` bind for another role, and
      carries the `metadata.version` of its newest `VERSIONS.json` row (#d10, L241;
      `released_version`, bug-654);
    - a skill directory shaped like a cell (`<x>-<stack>`, the stack a first-pack or a
      packaged pack's) that starts with no packaged role is a cell named for no role;
    - a rule half (`rules/stack-<x>.md`) is a `rule` unit with a non-empty `paths:` list and a
      `detect:` map of H1.c's keys, and carries its newest row's version too; `stack-docker`'s
      manifests match a `Dockerfile`."""
    import fnmatch

    roles = list(roles)
    packs = pack_files(tree, roles)
    stacks = set(FIRST_STACKS) | {s for _, s in packs.values()}
    out: "list[str]" = []
    for rel in sorted(tree):
        parts = rel.split("/")
        if parts[0] != "skills" or len(parts) != 3 or parts[2] != "SKILL.md":
            continue
        if rel not in packs and any(parts[1].endswith("-" + s) for s in stacks):
            out.append(f"{rel}: a cell named for no packaged role (roles: {', '.join(roles)})")
    for rel, (role, stack) in packs.items():
        parts = rel.split("/")
        if parts[0] == "skills" and parts[-1] != "SKILL.md":
            continue                       # a cell's other files ride with its SKILL.md
        data = tree[rel]
        try:
            fm, _ = frontmatter_of(data.decode("utf-8"))
        except (AssertionError, UnicodeDecodeError, yaml.YAMLError) as e:
            out.append(f"{rel}: unreadable frontmatter ({type(e).__name__})")
            continue
        unit = fm.get("unit") if isinstance(fm.get("unit"), dict) else {}
        version = (fm.get("metadata") or {}).get("version") if isinstance(
            fm.get("metadata"), dict) else None
        want_v = released_version(rel)
        if str(version) != want_v:
            out.append(f"{rel}: metadata.version is {version!r}, want {want_v}")
        if parts[0] == "skills":
            if len(data) > PACK_CELL_MAX_BYTES:
                out.append(f"{rel}: {len(data):,} B, over the {PACK_CELL_MAX_BYTES:,} B cell "
                           "limit")
            if unit.get("kind") != "skill":
                out.append(f"{rel}: not a skill unit (kind {unit.get('kind')!r})")
            binds = unit.get("bind") or []
            whos = {b.get("who") for b in binds if isinstance(b, dict)}
            if not any(isinstance(b, dict) and b.get("event") == "SubagentStart"
                       and b.get("who") == f"agent:{role}" for b in binds):
                out.append(f"{rel}: no SubagentStart bind for agent:{role}")
            other = sorted(w for w in whos if isinstance(w, str) and w.startswith("agent:")
                           and w != f"agent:{role}")
            if other:
                out.append(f"{rel}: bound for another role ({', '.join(other)})")
        else:
            if unit.get("kind") != "rule":
                out.append(f"{rel}: not a rule unit (kind {unit.get('kind')!r})")
            paths = fm.get("paths")
            if not (isinstance(paths, list) and paths
                    and all(isinstance(p, str) and p for p in paths)):
                out.append(f"{rel}: no `paths:` list")
            detect = fm.get("detect")
            if not (isinstance(detect, dict) and detect):
                out.append(f"{rel}: no `detect:` map")
            else:
                extra = sorted(set(detect) - DETECT_KEYS)
                if extra:
                    out.append(f"{rel}: `detect:` keys {extra} are not H1.c's "
                               f"({', '.join(sorted(DETECT_KEYS))})")
                if stack == "docker" and not any(
                        fnmatch.fnmatch("Dockerfile", m)
                        for m in (detect.get("manifests") or []) if isinstance(m, str)):
                    out.append(f"{rel}: `detect.manifests` matches no `Dockerfile`")
    return out


# ---- task-I1.b2: the marker and ledger entries, fired as Claude Code fires them -------------
#
# task-I1.b2 (plan-32; 10.3 R1-R4 with D1-D5, ADR-0007 #ledger #ledger-row #ledger-writers).
# The three entries this task adds hang on the recorded `instructions` option (task-I1.b
# #c-flag): `.claude/rmx-hooks.json`'s `flags.instructions` is the list of events whose
# instruction entries are rendered. `render_hooks` renders the managed block the way
# `install-hooks --check` does (`hooks.render_managed` over a flags dict); `fire` runs every
# command an event binds whose matcher matches the event's value, each by `/bin/bash -c` with
# the envelope as JSON on stdin and cwd = the project (tests/task21_1_support.py's recipe).
#
# Envelope fields are the ones Claude Code 2.1.331 sends (probe P3 and P5,
# `workflow/measurements/instruction-probes.md` #P3 #P5): a subagent's PreCompact and
# SessionStart(compact) carry the LEAD's `session_id` plus `agent_id` and `agent_type`; an
# `InstructionsLoaded` envelope carries `file_path`, `memory_type`, `load_reason` and, for a
# path rule, `globs` and `trigger_file_path`. A teammate's form was not observable headless
# (P3, #forms); it is built as the parent's `session_id` plus its own `agent_id`, the shape
# bug-307 recorded.

import hashlib  # noqa: E402
import json  # noqa: E402
import time  # noqa: E402

INSTRUCTION_EVENTS = ("PreCompact", "SessionStart", "InstructionsLoaded")
INSTRUCTIONS_ARG = ",".join(INSTRUCTION_EVENTS)
MARKER_NEEDLE = "focus hook --event compact-marker"
LOADED_NEEDLE = "rules loaded"
SAVE_NEEDLES = ("save-state --precompact", "handoff precompact")
# Base generator flags for these tests: no user-level search scripts, no background primer
# (a `( rmx primer … ) & disown` child would outlive the test on a SessionStart(startup)).
BASE_FLAGS = {"search": False, "primer": False}
SUBAGENT = {"agent_id": "a999", "agent_type": "ch-implementer"}
TEAMMATE = {"agent_id": "a123", "agent_type": "ch-bsd"}
# ADR-0007 #ledger-row / task-I1.b2 #d7: every row carries exactly these keys.
LEDGER_KEYS = frozenset({"v", "ts", "session", "agent_id", "agent_type", "event", "tool",
                         "unit", "unit_sha", "type", "outcome", "bytes", "cause"})
# The clock knobs: the handoff ledger's (`handoff.HANDOFF_NOW_ENV`) and the instruction
# ledger's (RED's name, a trap for the lead's ruling). Both are set on every timed call.
HANDOFF_NOW_ENV = "RMX_HANDOFF_NOW"
INSTRUCTIONS_NOW_ENV = "RMX_INSTRUCTIONS_NOW"
DAY = 86_400


def render_hooks(proj: Path, *, instructions=INSTRUCTION_EVENTS, **flags) -> dict:
    """The managed hook block of `proj` under BASE_FLAGS + `flags`, with
    `flags.instructions = list(instructions)` unless `instructions` is None (the key absent)."""
    from refmatrix import hooks as hooks_mod
    f = {**BASE_FLAGS, **flags}
    if instructions is not None:
        f["instructions"] = list(instructions)
    return hooks_mod.render_managed(Path(proj), f)["hooks"]


def matches(matcher, value) -> bool:
    import re as _re
    if matcher in (None, "", "*") or value is None:
        return True
    return _re.fullmatch(matcher, value) is not None


def entries_with(hooks: dict, event: str, needle: str) -> "list[tuple[dict, str]]":
    """[(entry, command)] of every command of `event` containing `needle`."""
    return [(e, hk["command"]) for e in hooks.get(event, [])
            for hk in e.get("hooks", []) if needle in hk.get("command", "")]


def the_command(hooks: dict, event: str, needle: str) -> str:
    hits = [c for _e, c in entries_with(hooks, event, needle)]
    assert len(hits) == 1, (
        f"expected exactly one generated {event} command containing {needle!r}; got {hits}")
    return hits[0]


def envelope(proj: Path, event: str, session: str, **kw) -> dict:
    t = Path(proj) / "transcript.jsonl"
    if not t.exists():
        t.write_text("")
    return {"session_id": session, "transcript_path": str(t), "cwd": str(proj),
            "hook_event_name": event, **kw}


def precompact_env(proj: Path, session: str, *, trigger: str = "auto", **kw) -> dict:
    return envelope(proj, "PreCompact", session, trigger=trigger, custom_instructions="", **kw)


def session_start_env(proj: Path, session: str, source: str, **kw) -> dict:
    return envelope(proj, "SessionStart", session, source=source, **kw)


def rule_load_env(proj: Path, session: str, rule: Path, **kw) -> dict:
    """A path rule loaded by a Read (P3's `path_glob_match` form)."""
    return envelope(proj, "InstructionsLoaded", session, prompt_id="p-0001",
                    effort={"level": "high"}, file_path=str(rule), memory_type="Project",
                    load_reason="path_glob_match", globs=["docs/adr/**"],
                    trigger_file_path=str(Path(proj) / "docs" / "adr" / "0001-x.md"), **kw)


def file_load_env(proj: Path, session: str, path: Path, *, reason: str, **kw) -> dict:
    """A CLAUDE.md-family load (`session_start`, `include`, `compact`)."""
    return envelope(proj, "InstructionsLoaded", session, file_path=str(path),
                    memory_type="Project", load_reason=reason, **kw)


def run_entry(cmd: str, root: Path, env_in: dict, *, cwd: "Path | None" = None,
              env: "dict | None" = None, timeout: float = 120, **extra
              ) -> subprocess.CompletedProcess:
    """One generated command as Claude Code runs it (stdout/stderr as bytes)."""
    env = env if env is not None else h.rmx_env(root, **extra)
    return subprocess.run(["/bin/bash", "-c", cmd], input=json.dumps(env_in).encode(),
                          env=env, cwd=str(cwd or Path(root).parent), capture_output=True,
                          timeout=timeout)


def fire(root: Path, hooks: dict, event: str, value, env_in: dict, *,
         only: "str | None" = None, timeout: float = 120, **extra
         ) -> "list[tuple[str, subprocess.CompletedProcess]]":
    """Every command `event` binds whose matcher matches `value`, in config order (`only`:
    just the commands containing that needle)."""
    out = []
    for e in hooks.get(event, []):
        if not matches(e.get("matcher"), value):
            continue
        for hk in e.get("hooks", []):
            c = hk["command"]
            if only is not None and only not in c:
                continue
            out.append((c, run_entry(c, root, env_in, timeout=timeout, **extra)))
    return out


def result_of(results, needle: str) -> subprocess.CompletedProcess:
    hits = [r for c, r in results if needle in c]
    assert len(hits) == 1, (f"the fan-out ran {len(hits)} commands containing {needle!r}: "
                            f"{[c[-90:] for c, _r in results]}")
    return hits[0]


def clock_env(epoch: float) -> dict:
    return {HANDOFF_NOW_ENV: str(int(epoch)), INSTRUCTIONS_NOW_ENV: str(int(epoch))}


def emitted_dir(root: Path, session: str) -> Path:
    """10.3 f2: `stm/<session>.emitted/`."""
    return Path(root) / "stm" / f"{session}.emitted"


def marker_file(root: Path, session: str, agent_id: "str | None" = None) -> Path:
    """10.3 f2 `marker.json`; D3 `marker.<agent_id>.json` for a subagent's own compaction."""
    name = f"marker.{agent_id}.json" if agent_id else "marker.json"
    return emitted_dir(root, session) / name


def file_state(p: Path) -> "tuple[bytes, int] | None":
    return (p.read_bytes(), p.stat().st_mtime_ns) if p.exists() else None


def stm_snapshot(root: Path) -> "dict[str, bytes]":
    """Every file under `<store>/stm/` except the `.emitted` directories, by relative path."""
    base = Path(root) / "stm"
    out = {}
    if base.is_dir():
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(base)
            if p.is_file() and not any(part.endswith(".emitted") for part in rel.parts):
                out[str(rel)] = p.read_bytes()
    return out


def ledger_path(root: Path) -> Path:
    """ADR-0007 #ledger / task-I1.b2 #d7: `<store>/instructions/ledger.jsonl`."""
    return Path(root) / "instructions" / "ledger.jsonl"


def handoff_ledger_path(root: Path) -> Path:
    return Path(root) / "handoffs" / "ledger.jsonl"


def ledger_rows(path: Path) -> "tuple[list[dict], int]":
    """(rows, unreadable lines) of a JSONL ledger, read the plain way."""
    rows, bad = [], 0
    if not Path(path).exists():
        return rows, bad
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            r = json.loads(ln)
        except (ValueError, RecursionError):   # a line nested past the recursion limit
            bad += 1
            continue
        if isinstance(r, dict):
            rows.append(r)
        else:
            bad += 1
    return rows, bad


def epoch_of(ts) -> float:
    """A marker or row timestamp as epoch seconds: a number, or an ISO-8601 string (naive =
    local time, as `handoff._now_ts` writes)."""
    from datetime import datetime
    if isinstance(ts, (int, float)):
        return float(ts)
    s = str(ts).replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d.timestamp() if d.tzinfo else time.mktime(d.timetuple()) + d.microsecond / 1e6


def row_epoch(row: dict) -> float:
    t = row.get("t")
    return float(t) if isinstance(t, (int, float)) else epoch_of(row.get("ts"))


def path_hash_unit(path: Path) -> str:
    """D7: a file that is not a unit is `file:<sha256 of its path>` (the path string as the
    envelope gave it; these tests give the resolved spelling)."""
    return "file:" + hashlib.sha256(str(path).encode("utf-8")).hexdigest()


def held_writer(root: Path):
    """The sandbox store opened read-write in THIS process: its catalog's writer lock is held
    until `close()`. Proven held: a second process cannot open the catalog file."""
    from refmatrix.store import Store
    s = Store(root)
    s.init()
    probe = subprocess.run([sys.executable, "-c",
                            "import duckdb, sys; duckdb.connect(sys.argv[1])", str(s.db_path)],
                           capture_output=True, text=True, timeout=30)
    assert probe.returncode != 0, "the writer lock is not held; the case would prove nothing"
    return s


def telemetry_context(root: Path, *, json_format: bool, **extra) -> subprocess.CompletedProcess:
    args = ["telemetry", "--context"] + (["--format", "json"] if json_format else [])
    return h.run_rmx(args, root=root, timeout=120, COLUMNS="250", **extra)


def unwritable(d: Path):
    """chmod 0555 on a real directory; the caller restores it (`restore`)."""
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o555)
    probe = d / ".probe"
    try:
        probe.write_text("x")
    except OSError:
        return d
    probe.unlink()
    raise AssertionError(f"{d} is still writable after chmod 0555 (running as root?)")


def restore(d: Path) -> None:
    if d.exists():
        os.chmod(d, 0o755)


# ---- task-I1.b3: the dispatcher, fired as Claude Code fires it -------------------------------
#
# task-I1.b3 (plan-32; ADR-0007 #dispatcher #once #cap #dispatcher-failure). The dispatcher is
# `rmx rules fire --event <E>`, one generated command per enabled event (#d1), behind a bash
# prefilter (#d2). These helpers render the managed block with the tool events enabled in the
# recorded `instructions` option, find the dispatcher command(s) an event runs for a tool (the
# entry's `matcher` against `tool_name`, and P4's `if` field when the entry carries one), and
# run each by `/bin/bash -c` with the envelope on stdin, cwd = the project (Claude Code runs a
# hook in the project dir; the envelope's `cwd` is where the agent is).
#
# Process boundaries only: a PATH shim `rmx`, `python3` or `git` in `$HOME/bin` (the generated
# HOOK_ENV puts `$HOME/bin` first on PATH), with `HOME` set for that one child. Registered in
# workflow/test_mock_registry.md. Nothing in `src/` is patched; the probe constants are read,
# never set.

import fnmatch  # noqa: E402
import re  # noqa: E402
import uuid  # noqa: E402

DISPATCH = FIX / "dispatch"
FIRE_NEEDLE = "rules fire"
TOOL_EVENTS = ("PreToolUse", "PostToolUse")
# Every event the option may list once b3 lands: b2's three plus the tool events.
DISPATCH_EVENTS = INSTRUCTION_EVENTS + TOOL_EVENTS
HOOK_FAILURES = "hook_failures.jsonl"
# The four STM capture entries D9 renders through D8's helper (task-I1.b3 #d9).
CAPTURE_EVENTS = ("input", "tool", "tool-pre", "say")
CAPTURE_HOOK_EVENT = {"input": "UserPromptSubmit", "tool": "PostToolUse",
                      "tool-pre": "PreToolUse", "say": "Stop"}
# RED's names for contracts the spec leaves open (traps in workflow/review-output/
# i1b3-red-notes.md): the dispatcher's test-sized budget knob (AC-9).
FIRE_BUDGET_ENV = "RMX_RULES_FIRE_BUDGET_S"
# The SessionStart report lines (task-I1.b3 #d8, #d9).
DISPATCH_FAILED_RE = re.compile(
    r"rmx rules: dispatcher failed (\d+) times? since (.+?) \(last: (.+)\)")
CAPTURE_FAILED_RE = re.compile(
    r"rmx focus hook: (\d+) capture failures? since (.+?) \(last: ([^:]+): (.+)\)")


def install_dispatch(proj: Path, *names: str) -> "dict[str, Path]":
    """Copy the named `dispatch/` units into the project's local layer."""
    out = {}
    for uid in names:
        src = DISPATCH / "triggers" / f"{uid}.md"
        assert src.is_file(), src
        dst = Path(proj) / ".claude" / "triggers" / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out[uid] = dst
    return out


def compiled_units(proj: Path) -> "dict[str, dict]":
    """{unit id: compiled entry} of `.claude/rmx-instructions.json`."""
    doc = json.loads((Path(proj) / COMPILED).read_text(encoding="utf-8"))
    return {e["id"]: e for e in doc["units"]}


def dispatch_hooks(proj: Path, **flags) -> dict:
    """The managed block with every b3 event in the option (call after `apply`)."""
    return render_hooks(proj, instructions=DISPATCH_EVENTS, **flags)


def tool_env(proj: Path, session: str, event: str, tool: str, tool_input: dict, *,
             cwd: "Path | str | None" = None, **kw) -> dict:
    """A PreToolUse / PostToolUse envelope (Claude Code 2.1.331's fields; P3, P9)."""
    env = envelope(proj, event, session, tool_name=tool, tool_input=dict(tool_input),
                   tool_use_id="toolu_" + uuid.uuid4().hex[:16], permission_mode="default",
                   **kw)
    if cwd is not None:
        env["cwd"] = str(cwd)
    if event == "PostToolUse":
        env["tool_response"] = ({"stdout": "", "stderr": "", "interrupted": False}
                                if tool == "Bash" else {"success": True})
    return env


def bash_env(proj, session, command, *, event="PreToolUse", **kw) -> dict:
    return tool_env(proj, session, event, "Bash", {"command": command}, **kw)


def as_post(env_in: dict) -> dict:
    """The PostToolUse envelope of the same tool call."""
    out = dict(env_in, hook_event_name="PostToolUse")
    out["tool_response"] = ({"stdout": "", "stderr": "", "interrupted": False}
                            if out.get("tool_name") == "Bash" else {"success": True})
    return out


def if_matches(rule, env_in: dict) -> bool:
    """P4's `if` field (permission-rule syntax, `Tool` or `Tool(spec)`), evaluated the way the
    probe saw it filter: a Bash spec is a glob over each `&&` / `||` / `;` / `|` segment of
    the command (`x:*` = prefix `x`); any other tool's spec is a glob over its `file_path`. A
    rule this cannot read fails the test (trap: RED's harness reads only these forms)."""
    if rule in (None, ""):
        return True
    m = re.fullmatch(r"\s*([A-Za-z_][\w:.-]*)\s*(?:\((.*)\))?\s*", str(rule), re.S)
    assert m, f"trap (P4 `if`): the harness cannot read the entry's `if` {rule!r}"
    tool, spec = m.groups()
    if tool != env_in.get("tool_name"):
        return False
    if spec is None:
        return True
    ti = env_in.get("tool_input") or {}
    if tool == "Bash":
        pat = spec[:-2] + "*" if spec.endswith(":*") else spec
        parts = re.split(r"&&|\|\||;|\|", str(ti.get("command") or ""))
        return any(fnmatch.fnmatchcase(p.strip(), pat) for p in parts)
    fp = str(ti.get("file_path") or "")
    return fnmatch.fnmatchcase(fp, spec) or fnmatch.fnmatchcase(fp, "*/" + spec.lstrip("/"))


def dispatch_hooks_of(hooks: dict, event: str, env_in: "dict | None" = None
                      ) -> "list[tuple[dict, dict]]":
    """[(entry, hook)] of every dispatcher command `event` runs for `env_in`: the entry's
    matcher against `tool_name` (tool events) or `source` (SessionStart), and the hook's `if`."""
    value = None
    if env_in is not None:
        value = env_in.get("tool_name") if event in TOOL_EVENTS else env_in.get("source")
    out = []
    for e in hooks.get(event, []):
        if env_in is not None and not matches(e.get("matcher"), value):
            continue
        for hk in e.get("hooks", []):
            if FIRE_NEEDLE not in hk.get("command", ""):
                continue
            if env_in is not None and event in TOOL_EVENTS and not if_matches(hk.get("if"), env_in):
                continue
            out.append((e, hk))
    return out


def the_dispatcher(hooks: dict, event: str) -> "tuple[dict, dict]":
    """THE generated dispatcher entry and hook of `event` (D1: one per event)."""
    hits = dispatch_hooks_of(hooks, event)
    assert len(hits) == 1, (
        f"D1: expected exactly one generated {event} command containing {FIRE_NEEDLE!r}; got "
        f"{[hk.get('command', '')[-120:] for _e, hk in hits]}")
    return hits[0]


def fire_dispatch(root: Path, hooks: dict, env_in: dict, *, env: "dict | None" = None,
                  cwd: "Path | None" = None, timeout: float = 120, **extra
                  ) -> subprocess.CompletedProcess:
    """Run the one dispatcher command the envelope's event selects (stdout/stderr as bytes).
    A tool call no dispatcher entry selects is a test failure (the dispatcher exists and its
    matcher / `if` select the call, or the call is not one the dispatcher may skip)."""
    event = env_in["hook_event_name"]
    hits = dispatch_hooks_of(hooks, event, env_in)
    assert len(hits) == 1, (
        f"D1: expected exactly one {event} dispatcher command selecting "
        f"{env_in.get('tool_name') or env_in.get('source')}; got "
        f"{[hk.get('command', '')[-120:] for _e, hk in hits]}")
    return run_entry(hits[0][1]["command"], root, env_in, cwd=cwd, env=env,
                     timeout=timeout, **extra)


def session_report(root: Path, hooks: dict, proj: Path, session: str, *,
                   source: str = "startup", env: "dict | None" = None, **extra
                   ) -> "tuple[str, list]":
    """Fire SessionStart(`source`): every command whose matcher matches and that is the
    dispatcher or the session-start focus entry (the two that may print the D8 / D9 report
    lines; the rest of the fan-out talks to the daemon or the hub). Returns (stdout of all,
    results)."""
    env_in = session_start_env(proj, session, source)
    res = []
    for e in hooks.get("SessionStart", []):
        if not matches(e.get("matcher"), source):
            continue
        for hk in e.get("hooks", []):
            c = hk.get("command", "")
            if FIRE_NEEDLE in c or "focus hook --event session-start" in c:
                res.append((c, run_entry(c, root, env_in, env=env, timeout=120, **extra)))
    out = "".join(r.stdout.decode("utf-8", "replace") for _c, r in res)
    return out, res


def hso(r: subprocess.CompletedProcess) -> "dict | None":
    """The `hookSpecificOutput` of a dispatcher's stdout; None when stdout is empty."""
    raw = r.stdout.decode("utf-8", "replace").strip()
    if not raw:
        return None
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise AssertionError(f"the dispatcher printed non-JSON stdout: {raw[:400]!r}") from e
    assert isinstance(doc, dict) and isinstance(doc.get("hookSpecificOutput"), dict), doc
    return doc["hookSpecificOutput"]


def assert_denied(r: subprocess.CompletedProcess, *sentinels: str) -> dict:
    """D4: a deny is JSON at exit 0 with the unit's text as the reason."""
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    out = hso(r)
    assert out is not None, f"no deny: stdout empty; stderr {r.stderr.decode()[-800:]!r}"
    assert out.get("permissionDecision") == "deny", out
    reason = str(out.get("permissionDecisionReason") or "")
    for s in sentinels:
        assert s in reason, f"the reason does not carry {s!r}: {reason[:600]!r}"
    return out


def assert_nothing(r: subprocess.CompletedProcess, what: str = "") -> None:
    """A call the dispatcher lets through untouched: exit 0, nothing on stdout."""
    assert r.returncode == 0, (what, r.returncode, r.stderr.decode()[-800:])
    assert r.stdout.strip() == b"", f"{what}: expected nothing, got {r.stdout[:600]!r}"


def assert_not_blocked(r: subprocess.CompletedProcess, what: str = "") -> None:
    """D8: exit 0 (never 2) and no deny / ask on stdout."""
    assert r.returncode == 0, (what, r.returncode, r.stderr.decode()[-800:])
    raw = r.stdout.decode("utf-8", "replace")
    assert '"deny"' not in raw and '"ask"' not in raw, f"{what}: blocked: {raw[:600]!r}"


def failure_rows(root: Path) -> "list[dict]":
    """`<store>/hook_failures.jsonl` (task-I1.b3 #d8), read the plain way."""
    rows, _bad = ledger_rows(Path(root) / HOOK_FAILURES)
    return rows


def ledger_outcomes(root: Path, unit: "str | None" = None) -> "list[str]":
    rows, _bad = ledger_rows(ledger_path(root))
    return [r.get("outcome") for r in rows if unit is None or r.get("unit") == unit]


# ---- PATH shims (process boundaries; workflow/test_mock_registry.md) ------------------------

def shim_home(base: Path, scripts: "dict[str, str]") -> Path:
    """A `HOME` whose `bin/` holds each named script (mode 0755). HOOK_ENV puts `$HOME/bin`
    first on PATH, so the generated command finds these before the venv's."""
    home = Path(base) / "shimhome"
    b = home / "bin"
    b.mkdir(parents=True, exist_ok=True)
    for name, body in scripts.items():
        p = b / name
        p.write_text(body)
        os.chmod(p, 0o755)
    return home


def recording_shim(sentinel: Path, real: str, tag: str) -> str:
    """Append one line to `sentinel`, then exec the real binary."""
    return (f"#!/bin/sh\nprintf '%s %s\\n' '{tag}' \"$*\" >> '{sentinel}'\n"
            f"exec '{real}' \"$@\"\n")


OLD_RMX_SHIM = """#!/bin/sh
# An older deployed rmx with no `rules` group (a rollback after install window 1): click's
# usage error, exit 2 (bug-308).
echo "Usage: rmx [OPTIONS] COMMAND [ARGS]..." >&2
echo "Try 'rmx --help' for help." >&2
echo "" >&2
echo "Error: No such command 'rules'." >&2
exit 2
"""
OLD_RMX_LAST_LINE = "Error: No such command 'rules'."

# A git that hangs (a stuck mount, an fsmonitor hook); `exec` so a kill reaches the sleep.
SLEEPING_GIT_SHIM = "#!/bin/sh\nexec sleep 30\n"


# ---- CF2 (0930-CF1): an older deployed `rmx`, the runtime a generated config runs on -------
#
# task-cf2-generated-config-ahead-of-runtime `#red`: the older runtime is a REAL click runtime at
# `$HOME/bin/rmx` (first on `hooks.HOOK_ENV`'s PATH and the commit-msg hook's): a dev-interpreter
# script that imports this checkout's `refmatrix` (the child's PYTHONPATH), removes what the
# older release lacks, then runs `cli.main`. A builtin is popped from `checks.BUILTINS` BEFORE the
# CLI is imported, so master's run-time lookup and CF2's `click.Choice` both lack it. One helper
# serves every CF2 row: a fake of the deployed binary, a process boundary
# (workflow/test_mock_registry.md). A drop that names nothing the CLI has fails the runtime loudly
# (KeyError / StopIteration), except an option form, which a release before the option simply
# lacks (`version --cli` before CF2: the drop is a no-op at a base without it).

OLDER_RMX_SCRIPT = '''#!{python}
# CF2 RED: an older deployed rmx (tests/instruction_units_support.py `older_rmx`).
import json
import sys

DROP = json.loads({drop!r})
from refmatrix import checks
for _name in DROP["builtins"]:
    del checks.BUILTINS[_name]
import click
from refmatrix.cli import main


def _cmd(path):
    c = main
    for part in path.split():
        c = c.commands[part]
    return c


for _path in DROP["commands"]:
    *_parent, _last = _path.split()
    del _cmd(" ".join(_parent)).commands[_last]
for _path, _form in DROP["options"]:
    _c = _cmd(_path)
    for _p in _c.params:
        for _forms in (_p.opts, getattr(_p, "secondary_opts", [])):
            if _form in _forms:
                _forms.remove(_form)
    _c.params = [_p for _p in _c.params
                 if not isinstance(_p, click.Option) or _p.opts or _p.secondary_opts]
for _path, _opt, _value in DROP["choices"]:
    _p = next(_p for _p in _cmd(_path).params if _opt in _p.opts)
    _kept = [_c for _c in _p.type.choices if _c != _value]
    assert len(_kept) < len(_p.type.choices), (_path, _opt, _value)
    _p.type = click.Choice(_kept, case_sensitive=_p.type.case_sensitive)
sys.exit(main())
'''


def older_rmx(home: Path, *, commands=(), options=(), choices=(), builtins=()) -> Path:
    """Write the older runtime at `<home>/bin/rmx` (mode 0755) and return its path.
    `commands`: command paths it lacks (`"handoff nudge"`); `options`: (command path, option
    form) pairs (`("save-state", "-m")`); `choices`: (command path, option, value) triples
    (`("handoff agent", "--event", "check")`); `builtins`: `rules builtin` names."""
    drop = json.dumps({"commands": list(commands), "options": [list(x) for x in options],
                       "choices": [list(x) for x in choices], "builtins": list(builtins)})
    b = Path(home) / "bin"
    b.mkdir(parents=True, exist_ok=True)
    p = b / "rmx"
    p.write_text(OLDER_RMX_SCRIPT.format(python=sys.executable, drop=drop), encoding="utf-8")
    os.chmod(p, 0o755)
    return p


def short_home(prefix: str) -> Path:
    """A fresh HOME under the sandbox's short root (resolved, so a printed path compares)."""
    import rmx_sandbox
    return Path(rmx_sandbox.short_root(prefix)).resolve()


def cf2_env(root: Path, home: Path, **over) -> dict:
    """The env of a child `rmx`, and of the generated commands it runs, in the HOME `home`: its
    own Claude config dir (the user settings `rmx mod enable` writes), `upgrade.deploy_root`'s
    default (`<home>/refmatrix`), the search scripts under `<home>/.claude/hooks` (the conftest's
    per-test `RMX_CLAUDE_HOOKS_DIR` redirected there: a redirected dir passes bug-008's
    foreign-tree refusal), and no plugin dirs inherited from the runner. `over` as `hook_env`
    (None drops a key)."""
    base = {"HOME": str(home), "CLAUDE_CONFIG_DIR": str(Path(home) / ".claude"),
            "RMX_CLAUDE_HOOKS_DIR": str(Path(home) / ".claude" / "hooks"),
            "RMX_DEPLOY_ROOT": None, "CLAUDE_CODE_PLUGIN_DIRS": None}
    base.update(over)
    return hook_env(root, **base)


def cf2_rmx(root: Path, home: Path, *args: str, timeout: float = 240,
            **over) -> subprocess.CompletedProcess:
    """The dev `rmx` (`h.rmx_bin()`, the checker) in the sandbox project, HOME `home`."""
    return subprocess.run([h.rmx_bin(), *map(str, args)], env=cf2_env(root, home, **over),
                          cwd=str(Path(root).parent), capture_output=True, text=True,
                          timeout=timeout)


def cf2_apply(root: Path, home: Path, *extra: str, git: bool = False,
              **over) -> subprocess.CompletedProcess:
    """`APPLY_ARGS` (no user-level writes, no briefing) in HOME `home`, `--no-git` unless
    `git`."""
    args = list(APPLY_ARGS) + list(extra)
    if not git:
        args.insert(1, "--no-git")
    return cf2_rmx(root, home, *args, **over)


def deploy_tree(home: Path) -> Path:
    """A deploy tree at `<home>/refmatrix` (`upgrade.deploy_root`'s default) whose mod
    `rmx mod enable` adds, as `test_mod_operator.py`'s fixture builds it; returns its mod dir."""
    deploy = Path(home) / "refmatrix"
    (deploy / "mod" / ".claude-plugin").mkdir(parents=True)
    (deploy / "pyproject.toml").write_text(
        '[project]\nname = "refmatrix"\nversion = "9.8.7"\n', encoding="utf-8")
    (deploy / "mod" / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "rmx", "version": "9.8.7"}) + "\n", encoding="utf-8")
    return deploy / "mod"


_REAL_SCHEMA: "list[str]" = []


def real_verb_schema() -> dict:
    """This release's `mod/src/generated/verb-schema.json`, rendered by `modgen.render()` (the
    generator's own output, not a read of the checked-in copy)."""
    if not _REAL_SCHEMA:
        from refmatrix import modgen
        _REAL_SCHEMA.append(modgen.render()[modgen.GEN + "verb-schema.json"])
    return json.loads(_REAL_SCHEMA[0])


def cf2_mod_home(home: Path, *, drop_verbs=(), schema: "dict | None" = None) -> Path:
    """`deploy_tree(home)` plus its `src/generated/verb-schema.json`: the real schema without
    the verbs named in `drop_verbs` (an older mod), or `schema` as given. Returns the mod dir."""
    mod = deploy_tree(home)
    if schema is None:
        schema = real_verb_schema()
        names = {v["name"] for v in schema["verbs"]}
        assert set(drop_verbs) <= names, f"fixture: no such verb {set(drop_verbs) - names}"
        schema["verbs"] = [v for v in schema["verbs"] if v["name"] not in set(drop_verbs)]
    gen = mod / "src" / "generated"
    gen.mkdir(parents=True)
    (gen / "verb-schema.json").write_text(json.dumps(schema, indent=1) + "\n", encoding="utf-8")
    return mod


# ---- AC-10: a fixture's repo / store state, built with real git -----------------------------

_GIT_DROP = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
             "GIT_COMMON_DIR", "GIT_PREFIX")


def _git(cwd: Path, *args: str) -> None:
    env = {k: v for k, v in os.environ.items() if k not in _GIT_DROP}
    env["GIT_TERMINAL_PROMPT"] = "0"
    r = subprocess.run(["git", "-c", "user.name=b3-red", "-c", "user.email=b3-red@localhost",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                       cwd=str(cwd), env=env, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, (args, r.stderr)


def build_fixture_state(base: Path, fx: dict) -> Path:
    """`base/state`: a unit fixture's `repo:` (files, commits, dirty paths, branch) and
    `store:` (present / absent) built with real files and real git (task-I1.b1 #d1)."""
    d = Path(base) / "state"
    d.mkdir(parents=True)
    repo = fx.get("repo")
    if repo is not None:
        files = repo.get("files") or {}
        for rel, content in files.items():
            p = d / str(rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(content))
        _git(d, "init", "-q")
        _git(d, "symbolic-ref", "HEAD", f"refs/heads/{repo.get('branch') or 'main'}")
        for n in range(int(repo.get("commits") or 0)):
            if n == 0:
                _git(d, "add", "-A")
            _git(d, "commit", "-q", "--allow-empty", "-m", f"fixture commit {n + 1}")
        for rel in repo.get("dirty") or []:
            with (d / str(rel)).open("a") as f:
                f.write("dirty\n")
    if fx.get("store") == "present":
        (d / ".refmatrix").mkdir()
    return d


def no_store_above(d: Path) -> None:
    """Fixture sanity: no project store at or above `d` (the sandbox home's excluded)."""
    home = Path(os.environ.get("RMX_HOME") or Path(os.environ["HOME"]) / ".refmatrix")
    for p in (Path(d), *Path(d).parents):
        st = p / ".refmatrix"
        assert not (st.is_dir() and st.resolve() != home.resolve()), (
            f"fixture error: {d} sits under a store ({st}); the case would prove nothing")


def hook_env(root: Path, **over) -> dict:
    """`task21_1_support.rmx_env(root)` with any key replaced (`HOME` for a shim home,
    `REFMATRIX_ROOT=None` to drop it, `PATH`, `TMPDIR`, a knob). `rmx_env` passes `HOME` and
    `REFMATRIX_ROOT` itself, so they cannot be overridden through its `**extra`."""
    base = {"HOME": os.environ["HOME"], "REFMATRIX_ROOT": str(root)}
    base.update(over)
    return h.clean_env(**base)


# ---- task-I1.d: the first skills, their gates and preloads ----------------------------------
#
# task-I1.d (plan-32; ADR-0007 #contract #t3-fallbacks #practice-slots #pointers). Seven skills,
# each in its layer: T the template (`templates/skills/`), P `practice/tdd`
# (`templates/practices/tdd/skills/`), L this checkout's own (`.claude/skills/`, never shipped).
# A gate is a trigger unit in the SAME layer's `triggers/` whose `from:` names
# `<skill>#<anchor>`; a preload is a `SubagentStart` bind `who: agent:<type>` on the skill unit,
# mirrored by the agent file's `skills:` line (#skill-units, #preloads).

CHECKOUT_CLAUDE = REPO / ".claude"
PRACTICE_TDD = TEMPLATES / "practices" / "tdd"
# Where each layer keeps its skills and its triggers (task-I1.d #skills-lead).
LAYER_SKILLS = {"T": TEMPLATES / "skills", "P": PRACTICE_TDD / "skills",
                "L": CHECKOUT_CLAUDE / "skills"}
LAYER_TRIGGERS = {"T": TEMPLATES / "triggers", "P": PRACTICE_TDD / "triggers",
                  "L": CHECKOUT_CLAUDE / "triggers"}


def fire_every_entry(root: Path, hooks: dict, env_in: dict, *, timeout: float = 60,
                     env: "dict | None" = None) -> "list[subprocess.CompletedProcess]":
    """Every dispatcher command the envelope's event renders for the call, fired. An event the
    render leaves out (no unit delivers on it: D1, lead ruling 2026-11-26) contributes nothing,
    so a project whose units do not exist yet answers with an empty list: "not gated"."""
    return [run_entry(hk["command"], root, env_in, env=env, timeout=timeout)
            for _e, hk in dispatch_hooks_of(hooks, env_in["hook_event_name"], env_in)]


def delivered(results: "list[subprocess.CompletedProcess]", what: str = "") -> "dict | None":
    """The ONE `hookSpecificOutput` the fired entries printed (each must exit 0); None when
    every entry printed nothing. Two entries printing for one call is a failure."""
    outs = []
    for r in results:
        assert r.returncode == 0, (what, r.returncode, r.stderr.decode()[-800:])
        o = hso(r)
        if o is not None:
            outs.append((o, r))
    assert len(outs) <= 1, f"{what}: {len(outs)} dispatcher entries printed for one call: {outs}"
    return outs[0][0] if outs else None


def stdout_bytes(results: "list[subprocess.CompletedProcess]") -> int:
    return sum(len(r.stdout.strip()) for r in results)


def agent_env(proj: Path, session: str, subagent_type: str, *, form: str = "fg",
              **kw) -> dict:
    """A PreToolUse on the Agent tool, as Claude Code 2.1.331 sends it (P9: `tool_input` holds
    `description`, `prompt`, `subagent_type`; the background form adds `run_in_background:
    true`; the fork form is `subagent_type: fork` with no `run_in_background`)."""
    ti = {"description": "RED wave probe", "prompt": "Implement the task spec; report as text.",
          "subagent_type": subagent_type}
    if form == "fg":
        ti["run_in_background"] = False
    elif form == "bg":
        ti["run_in_background"] = True
    elif form == "fork":
        ti["subagent_type"] = "fork"
    else:
        raise AssertionError(form)
    return tool_env(proj, session, "PreToolUse", "Agent", ti, **kw)


def edit_env(proj: Path, session: str, file_path: "Path | str", old: str, new: str, *,
             cwd: "Path | str | None" = None, **kw) -> dict:
    return tool_env(proj, session, "PreToolUse", "Edit",
                    {"file_path": str(file_path), "old_string": old, "new_string": new},
                    cwd=cwd, **kw)


def agent_skills(path: Path) -> "list[str]":
    """The `skills:` list of an agent file's frontmatter ([] when it has none)."""
    fm, _ = frontmatter(path)
    got = fm.get("skills") or []
    if isinstance(got, str):
        got = [s.strip() for s in got.split(",") if s.strip()]
    assert isinstance(got, list) and all(isinstance(s, str) for s in got), (path, got)
    return list(got)


def agent_files(claude: "Path | None" = None) -> "dict[str, Path]":
    """{agent name: file} of this checkout's installed agent files (`.claude/agents/*.md`; the
    `.local.md` overlays and `.example` files are not agents). The name is the frontmatter
    `name:`, else the file stem. `claude`: another tree's `.claude/` (L336: a composed copy)."""
    out = {}
    for p in sorted(((claude or CHECKOUT_CLAUDE) / "agents").glob("*.md")):
        if p.name.endswith(".local.md"):
            continue
        fm, _ = frontmatter(p)
        out[str(fm.get("name") or p.stem)] = p
    return out


# ---- L303 (2): a refmatrix that ships no packaged unit --------------------------------------
#
# Four tests (`test_check_compiled_file_absent[zero-units]`, `test_check_classes[sidecar-stale-
# removed]`, `test_instruction_entries_follow_the_recorded_option[tool-units-context]` and
# `[tool-units-post-fallback]`) need a project whose layers hold no other dispatchable unit. Once I1.c and I1.d ship packaged gates
# and denies, the checkout's own package is never that, so they run a copy of it with every
# packaged unit removed, the way `build_no_check_site` (red-i1e) removes the checks.

def build_no_unit_site(dest: Path, ships: "tuple[str, ...]" = (), *,
                       probes_off: bool = False) -> Path:
    """`dest/refmatrix`: a copy of this checkout's package with every packaged unit file removed
    (`templates/{triggers,checks,rules,skills}/` and the same under `templates/practices/*/`;
    the `__init__.py` files stay), then each file of `ships` added (paths under
    `tests/fixtures/instruction_units/packaged/`). `probes_off` (task-I1.v): the copy's probe
    constants are off (`set_probes_off`). Returns `dest` (the PYTHONPATH entry)."""
    pkg = Path(dest) / "refmatrix"
    shutil.copytree(SRC / "refmatrix", pkg,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    if probes_off:
        set_probes_off(pkg)
    t = pkg / "templates"
    bases = [t] + [p for p in (t / "practices").glob("*") if p.is_dir()]
    removed = 0
    for base in bases:
        for d in ("triggers", "checks", "rules", "skills"):
            for p in sorted((base / d).glob("**/*")) if (base / d).is_dir() else []:
                if p.is_file() and p.name != "__init__.py":
                    p.unlink()
                    removed += 1
    for rel in ships:
        target = t / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        init = target.parent / "__init__.py"
        if not init.exists():
            init.write_text("")
        shutil.copyfile(PACKAGED_SAMPLE / rel, target)
    cohere_packs(t)
    pp = overlay_pythonpath(dest)
    r = subprocess.run([sys.executable, "-c",
                        "import refmatrix, refmatrix.instructions as i; "
                        "print(refmatrix.__file__); "
                        "print(sum(1 for f in i.packaged_files() if f.rel.endswith('.md')))"],
                       env=h.clean_env(PYTHONPATH=pp), capture_output=True, text=True,
                       timeout=30)
    lines = r.stdout.split()
    assert r.returncode == 0 and lines and lines[0].startswith(str(pkg)), (
        f"the no-unit package is not what a child imports: {r.stdout!r} {r.stderr!r}")
    assert int(lines[1]) == len(ships), (
        f"the no-unit package still ships {lines[1]} unit files (want {len(ships)})")
    if probes_off:
        _assert_probes_off(pp)
    return Path(dest)


def settings_hooks(proj: Path) -> dict:
    """The managed hook block an `--apply` wrote into `proj/.claude/settings.json` (rendered by
    the child's package, so by a no-unit site when one is on its PYTHONPATH)."""
    return json.loads((Path(proj) / ".claude" / "settings.json").read_text())["hooks"]


# ---- task-I1.c: this checkout's local units, and real repos for the first denies ------------
#
# task-I1.c (plan-32; ADR-0007 #layers-l219, #practice-slots). The eleven refmatrix-only denies
# are LOCAL units of this checkout (`.claude/triggers/`, Q58 = b, Q61 = a); the two template
# denies and the three `practice/tdd` units are PACKAGED (`templates/triggers/`,
# `templates/practices/tdd/triggers/`) and so compile into every sandbox project already.
# `install_checkout_local` copies this checkout's local unit files into a sandbox project the
# way `install_local` copies the sample units: the sandbox then compiles them with a real
# `--apply`, as `test_this_checkouts_local_units` (AC-1) requires.

CHECKOUT_LOCAL = REPO / ".claude"
# Directories of the local layer that hold units only: every `.md` there is copied (a file the
# compiler would refuse must reach the compiler). `rules/` and `skills/` also hold native files
# (this checkout's `rules/bug-registry.md`, whose `globs: **/*` is not even YAML), so only their
# unit-bearing files are copied.
_UNIT_ONLY = ("triggers", "checks")
_MIXED = ("rules", "skills")


def _unit_bearing(p: Path) -> bool:
    try:
        fm, _ = frontmatter(p)
    except (AssertionError, yaml.YAMLError):
        return False
    return isinstance(fm, dict) and isinstance(fm.get("unit"), dict)


def checkout_local_files() -> "list[Path]":
    """Every local unit file of THIS checkout (`.claude/{triggers,checks}/**/*.md`, and the
    unit-bearing files of `.claude/{rules,skills}/`), sorted."""
    out: "list[Path]" = []
    for d in _UNIT_ONLY:
        if (CHECKOUT_LOCAL / d).is_dir():
            out.extend(sorted((CHECKOUT_LOCAL / d).rglob("*.md")))
    for d in _MIXED:
        if (CHECKOUT_LOCAL / d).is_dir():
            out.extend(p for p in sorted((CHECKOUT_LOCAL / d).rglob("*.md")) if _unit_bearing(p))
    return out


def install_checkout_local(proj: Path, *, probes_off: bool = False) -> "list[Path]":
    """Copy every local unit file of this checkout into `proj`'s `.claude/`, same relative
    paths; the installed paths. `probes_off` (L351): the layer as a release with the probes off
    compiles it, its `ask` units as denies (`asks_as_denies`)."""
    out = []
    for src in checkout_local_files():
        dst = Path(proj) / ".claude" / src.relative_to(CHECKOUT_LOCAL)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        out.append(dst)
    if probes_off:
        asks_as_denies(out)
    return out


# A small project tree, the shape of this repo where the first denies look (a `version` line in
# `pyproject.toml` and `src/refmatrix/__init__.py`, `src/`, `tests/`, `workflow/`).
PROJECT_FILES = {
    "README.md": "readme\n",
    "pyproject.toml": ('[project]\nname = "refmatrix"\nversion = "0.85.0"\n'
                       'requires-python = ">=3.10"\n\n[tool.ruff]\ntarget-version = "py310"\n'),
    "src/refmatrix/__init__.py": '__version__ = "0.85.0"\n',
    "src/refmatrix/cli.py": "x = 1\n",
    "src/refmatrix/store.py": "y = 1\n",
    "tests/test_a.py": "def test_a():\n    assert True\n",
    "workflow/plan.md": "# plan\n",
}


def make_repo(d: Path, *, dirty: "tuple[str, ...]" = (), files=PROJECT_FILES) -> Path:
    """`d` as a real git repo holding `files` (written only where absent, so a sandbox project's
    own files stay), the `files` committed, then each path of `dirty` modified: tracked and
    differing from HEAD. Untracked files (`.claude/`, `.refmatrix/`) stay untracked."""
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    for rel, content in files.items():
        p = d / rel
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
    _git(d, "init", "-q")
    _git(d, "symbolic-ref", "HEAD", "refs/heads/master")
    _git(d, "add", "--", *files)
    _git(d, "commit", "-q", "-m", "fixture: the project files")
    for rel in dirty:
        with (d / rel).open("a") as f:
            f.write("# modified, not committed\n")
    return d


# ---- task-I1.e: checks, the commit-msg hook and the PostToolUse leg on HEAD -----------------
#
# task-I1.e (plan-32; ADR-0007 #t4-two-triggers #amend-8). The runner is `rmx rules check --on
# <commit|merge|release>`; trigger one is a generated `.git/hooks/commit-msg`, trigger two the
# PostToolUse dispatcher on `HEAD` in a repository without that hook. These helpers build a real
# git repository in the sandbox project and drive real `git commit` / `git merge --no-ff`, so
# the hook runs the way it runs for a user. No `src/` is patched; the only extra state is a copy
# of the package with its packaged checks removed (`build_no_check_site`), the way
# `build_overlay_site` builds a refmatrix that ships a rule.

import signal  # noqa: E402

CHECK_EVENTS_ARG = ",".join(DISPATCH_EVENTS)
# RED's name for D2's test knob (`CHECK_TIMEOUT_S`, 60 by default): a trap for the lead's ruling.
CHECK_TIMEOUT_ENV = "RMX_CHECK_TIMEOUT_S"
GIT_ID = {"GIT_AUTHOR_NAME": "i1e-red", "GIT_AUTHOR_EMAIL": "i1e-red@localhost",
          "GIT_COMMITTER_NAME": "i1e-red", "GIT_COMMITTER_EMAIL": "i1e-red@localhost",
          "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
          "GIT_TERMINAL_PROMPT": "0"}
# The refmatrix git hooks beside commit-msg: each starts a background `rmx sync` that would
# outlive the test, and none is under test here, so `checks_repo` removes them after `--apply`.
SYNC_GIT_HOOKS = ("post-commit", "post-merge", "post-checkout", "post-rewrite")


def build_no_check_site(dest: Path) -> Path:
    """`dest/refmatrix`: a copy of this checkout's package with every packaged check unit
    (`templates/checks/*.md`, `templates/practices/*/checks/*.md`) removed: a refmatrix that ships
    no check, so a test's local checks are the only ones. Returns `dest` (the PYTHONPATH entry)."""
    pkg = Path(dest) / "refmatrix"
    shutil.copytree(SRC / "refmatrix", pkg,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    t = pkg / "templates"
    for p in list((t / "checks").glob("**/*.md")) + list(t.glob("practices/*/checks/**/*.md")):
        p.unlink()
    cohere_packs(t)
    pp = overlay_pythonpath(dest)
    r = subprocess.run([sys.executable, "-c", "import refmatrix; print(refmatrix.__file__)"],
                       env=h.clean_env(PYTHONPATH=pp), capture_output=True, text=True,
                       timeout=30)
    assert r.returncode == 0 and r.stdout.strip().startswith(str(pkg)), (
        f"the no-check package is not what a child imports: {r.stdout!r} {r.stderr!r}")
    return Path(dest)


def git_env(root: Path, **over) -> dict:
    """The env of a real `git` (and so of the hooks it runs, and of the `rmx` they call): the
    sandbox rmx env, a fixed identity, no system or global git config, no GIT_DIR-style
    variable inherited from the runner."""
    env = h.rmx_env(root, **GIT_ID)
    for k in _GIT_DROP:
        env.pop(k, None)
    for k, v in over.items():
        if v is None:
            env.pop(k, None)
        else:
            env[k] = str(v)
    return env


def run_bounded(argv, *, cwd: Path, env: dict, timeout: float = 60,
                input: "str | None" = None) -> "tuple[int | None, str, float]":
    """(exit code or None on timeout, stdout+stderr, seconds). The child runs in its own
    session and the whole group is killed on timeout, so a hung check's `sleep` never outlives
    the test."""
    t0 = time.monotonic()
    p = subprocess.Popen(argv, cwd=str(cwd), env=env, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         start_new_session=True)
    try:
        out, _ = p.communicate(input=input, timeout=timeout)
        return p.returncode, out, time.monotonic() - t0
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return None, out, time.monotonic() - t0


def git(repo: Path, *args: str, env: dict, timeout: float = 60, hooks: bool = True
        ) -> "tuple[int | None, str, float]":
    """A real git call in `repo`; `hooks=False` sets `core.hooksPath=/dev/null` (fixture
    commits that must not run the check)."""
    pre = ["git", "-c", "commit.gpgsign=false"]
    if not hooks:
        pre += ["-c", "core.hooksPath=/dev/null"]
    return run_bounded(pre + list(args), cwd=repo, env=env, timeout=timeout)


def git_ok(repo: Path, *args: str, env: dict, hooks: bool = False) -> str:
    rc, out, _ = git(repo, *args, env=env, hooks=hooks)
    assert rc == 0, f"fixture git {args} failed ({rc}): {out[-1500:]}"
    return out


def head(repo: Path, env: dict) -> str:
    return git_ok(repo, "rev-parse", "HEAD", env=env).strip()


def write_files(repo: Path, files: "dict[str, str]") -> None:
    for rel, content in files.items():
        p = Path(repo) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)


def check_unit_md(uid: str, on: str, run: str, text: str, *, binds=None,
                  version: "str | None" = None) -> str:
    """A check unit file (task-I1.b1 #d1 plus I1.e's D4 bind): `on`, `run`, a PostToolUse bind
    on `git commit` and one on `git merge`, and fire / pass envelopes."""
    if binds is None:
        binds = [{"event": "PostToolUse", "tool": "Bash", "match": {"command": "git +commit"},
                  "prefilter": "git commit"},
                 {"event": "PostToolUse", "tool": "Bash", "match": {"command": "git +merge"},
                  "prefilter": "git merge"}]

    def env_of(cmd):
        return {"envelope": {"hook_event_name": "PostToolUse", "session_id": "fixture-session",
                             "tool_name": "Bash", "tool_input": {"command": cmd}}}

    unit = {"kind": "check", "on": on, "run": run, "bind": binds, "priority": 20,
            "census": ["R999"],
            "fixtures": {"fire": [env_of("git commit -m wip")],
                         "pass": [env_of("git status")]}}
    fm = {"gmd": "0.1", "id": uid, "title": f"I1.e RED check {uid}",
          "tags": ["instruction-unit", "i1e-red"], "unit": unit}
    if version:
        fm["metadata"] = {"version": version}
    return ("---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n\n"
            f"# {uid} {{#root}}\n\n{text}\n")


def install_check(proj: Path, uid: str, on: str, run: str, text: str, **kw) -> Path:
    p = Path(proj) / ".claude" / "checks" / f"{uid}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(check_unit_md(uid, on, run, text, **kw))
    return p


def apply_checks(root: Path, *, git_hooks: bool = True, commit_msg: "bool | None" = True,
                 **extra) -> subprocess.CompletedProcess:
    """`rmx install-hooks --apply --force` with the instructions option on (every b3 event),
    git hooks installed unless `git_hooks=False`. `commit_msg` is window 2's opt-in (bug-441), on
    by default here (the tests of the blocking hook need it): True passes `--commit-msg`, False
    `--no-commit-msg`, None neither (the recorded one stays)."""
    args = ["install-hooks", "--no-briefing", "--no-agent-env", "--no-search", "--apply",
            "--force", "--instructions", CHECK_EVENTS_ARG]
    if commit_msg is not None:
        args.append("--commit-msg" if commit_msg else "--no-commit-msg")
    if not git_hooks:
        args.insert(1, "--no-git")
    return rmx(root, *args, **extra)


def checks_repo(root: Path, proj: Path, files: "dict[str, str] | None" = None, *,
                git_hooks: bool = True, **extra) -> dict:
    """A real git repository in the sandbox project: `.gitignore` (the store), `files`, one
    initial commit on `master` made with hooks off, then the instructions option applied
    (compiling the project's units; the commit-msg hook installed when `git_hooks`). The
    background-sync git hooks are removed (SYNC_GIT_HOOKS). Returns the git env."""
    env = git_env(root, **extra)
    write_files(proj, {".gitignore": ".refmatrix/\n", "README.md": "readme\n", **(files or {})})
    git_ok(proj, "init", "-q", "-b", "master", env=env)
    git_ok(proj, "add", "-A", env=env)
    git_ok(proj, "commit", "-q", "-m", "fixture: initial", env=env)
    r = apply_checks(root, git_hooks=git_hooks, **extra)
    assert r.returncode == 0, f"fixture: --apply failed: {out_of(r)[-1500:]}"
    for name in SYNC_GIT_HOOKS:
        p = Path(proj) / ".git" / "hooks" / name
        if p.exists():
            p.unlink()
    return env


def commit_msg_hook(proj: Path) -> Path:
    return Path(proj) / ".git" / "hooks" / "commit-msg"


# ---- task-H1.c2: a later release of the package (D7, D8) ------------------------------------
#
# A copy installed by THIS checkout is an older release's copy to a refmatrix that ships a newer
# version of the same file. The tests build that release for real: a copy of the package
# (`build_overlay_site`) whose listed templates gain a body line and a version bump, with the
# rows appended to its `VERSIONS.json` by `scripts/template-versions.py` itself, the one writer.
# The child that runs the copy classes this checkout's copies against those rows.

VERSIONS_SCRIPT = REPO / "scripts" / "template-versions.py"


def released_version(rel: str) -> str:
    """The version of `rel` (a path under templates/) in its newest `VERSIONS.json` row: the
    value a test expects a packaged file's `metadata.version` to be. A test that pinned the
    version as a literal broke at every bump (bug-654: 0.93.1 bumped brief, bsd-pass and
    dispatch-red-green past `_SKILL_VERSION`'s pins); read from the table, the check keeps its
    claim (the file carries the version its newest release row records) and still fails when a
    bump lands with no row or a row with no bump. A file with no row is a failure, not 1.0.0."""
    import json as _json
    rows = _json.loads((TEMPLATES / "VERSIONS.json").read_text(encoding="utf-8"))["files"]
    assert rows.get(rel), f"{rel}: no row in templates/VERSIONS.json (L241, task-H1.c D7)"
    return str(rows[rel][-1]["version"])


# (role kind, project path, path under templates/): one versioned file of each D8 kind
CLASS_FILES = {
    "agent": (".claude/agents/ch-alignment.md", "agents/ch-alignment.md"),
    "command": (".claude/commands/ch-analyze.md", "commands/ch-analyze.md"),
    "rule": (".claude/rules/stack-docker.md", "rules/stack-docker.md"),
    "skill": (".claude/skills/self-audit/SKILL.md", "skills/self-audit/SKILL.md"),
}
USER_LEVEL_FILE = "commands/recall-state.md"
NEWER_MARK = "H1C2-NEWER-RELEASE: a line a later release added."


def versions_script(*args: str, timeout: float = 120) -> subprocess.CompletedProcess:
    """`scripts/template-versions.py` run as a child (this interpreter, the clone's `src`)."""
    return subprocess.run([sys.executable, str(VERSIONS_SCRIPT), *map(str, args)],
                          env=h.clean_env(), capture_output=True, text=True, timeout=timeout)


def bump(text: str, to: str) -> str:
    """`text` as a later release ships it: its `metadata.version` line set to `to` and one body
    line added (a new body, so a new source_sha)."""
    import re
    new, n = re.subn(r"(?m)^(  version: )\S+$", rf"\g<1>{to}", text, count=1)
    assert n == 1, "the template carries no `  version:` line to bump"
    return new.rstrip("\n") + f"\n\n{NEWER_MARK}\n"


_BUMP_PARTS = ("patch", "minor", "major")


def version_above(v: str, part: str) -> str:
    """`v` bumped at `part` (`patch`, `minor` or `major`). A planted or "newer release" version is
    relative to the file's OWN version, never an absolute one: H1.c2's fixtures shipped
    self-audit at an absolute 1.1.0 and 2.0.0 and expected `1.0.0 -> 1.1.0`, so agent-defs' bump
    of self-audit to 1.1.0 (L363) failed them on the fixture, not on the class they test."""
    assert part in _BUMP_PARTS, f"not a semver part: {part!r}"
    major, minor, patch = (int(x) for x in v.split("."))
    return {"patch": f"{major}.{minor}.{patch + 1}", "minor": f"{major}.{minor + 1}.0",
            "major": f"{major + 1}.0.0"}[part]


def newer_pair(rel: str, part: str) -> str:
    """`<this checkout's version> -> <the newer release's>` of a template (`rel` under
    templates/), as `--check` and `--apply` print it for a copy `build_newer_site(..., part)`
    classes stale."""
    from refmatrix import instructions
    v = instructions.file_version((TEMPLATES / rel).read_text(encoding="utf-8"))
    assert v, f"fixture: {rel} carries no `metadata.version`"
    return f"{v} -> {version_above(v, part)}"


def build_newer_site(dest: Path, part: str,
                     rels: "tuple[str, ...]" = tuple(r for _, r in CLASS_FILES.values())
                     + (USER_LEVEL_FILE,), *, ships: "tuple[str, ...]" = ()) -> str:
    """The child PYTHONPATH of a refmatrix that ships each of `rels` (paths under templates/)
    bumped at `part` above its own version (`version_above`, `bump`), its rows appended by the
    real script; `ships` as `build_overlay_site` (the fixture files the older release shipped
    too, so a project composed on it still renders)."""
    from refmatrix import instructions
    site = build_overlay_site(Path(dest), ships=ships)
    templates = Path(site) / "refmatrix" / "templates"
    for rel in rels:
        f = templates / rel
        text = f.read_text(encoding="utf-8")
        v = instructions.file_version(text)
        assert v, f"fixture: {rel} carries no `metadata.version` to bump"
        f.write_text(bump(text, version_above(v, part)), encoding="utf-8")
    r = versions_script("--templates", templates, "--append")
    assert r.returncode == 0, f"fixture: the script did not append the {part} rows:\n{r.stderr}"
    r = versions_script("--templates", templates)
    assert r.returncode == 0, f"fixture: the {part} release fails its own guard:\n{r.stderr}"
    return overlay_pythonpath(site)


# ---- task-H1.c3: practice packs (D9 to D14) ------------------------------------------------
#
# task-H1.c3 (plan-32; ADR-0007 #practice-select #practice-stance #practice-slots). A practice
# pack is a manifest (`practice.md`, whose frontmatter `practice.slots` maps the six slots), a
# stance (`stance.md`) and units. These helpers write a LOCAL pack (`.claude/practices/<name>/`,
# D10: the same contract as a packaged one) and select it in a composed project, so a test
# plants one fault in a pack that is otherwise whole. Nothing in `src/` is patched.

PRACTICE_SLOTS = ("stance", "test-run", "test-authoring", "dispatch", "proof", "completion")
STANCE_BEGIN = "<!-- rmx:practice-stance:begin -->"
STANCE_END = "<!-- rmx:practice-stance:end -->"
STANCE_MARKER = "<!-- rmx:practice-stance -->"
STANCE_MAX_BYTES = 600          # task-H1.c #d9
PRACTICE_NONE = "practice: none"  # task-H1.c #d14
LOCAL_PRACTICES = Path(".claude") / "practices"
FIXP = "fixp"
FIXP_STANCE = "FIXP-STANCE-TEXT: a new test is seen failing before the change that passes it."
FIXP_DENY_TEXT = "FIXP-DENY-TEXT: zapme is never run in place.\nInstead: run `zapme --dry-run`."
FIXP_GATE_TEXT = "FIXP-GATE-TEXT: before shipit --prod, read the release checklist."
FIXP_CHECK_TEXT = "FIXP-CHECK-TEXT: this commit fails the fixture practice's completion check."


def _bash_envelope(cmd: str, event: str = "PreToolUse") -> dict:
    return {"envelope": {"hook_event_name": event, "session_id": "fixture-session",
                         "tool_name": "Bash", "tool_input": {"command": cmd}}}


def unit_md(uid: str, unit: dict, body: str, *, rel_lines=(), metadata=None) -> str:
    """A unit file: frontmatter (`metadata` when given, then `unit`), an H1 with `{#root}`, the
    `rel:` lines at column 0 (a supersede or amend, D12), then `body`."""
    fm: dict = {"gmd": "0.1", "id": uid, "title": f"H1.c3 fixture {uid}",
                "tags": ["instruction-unit", "h1c3-fixture"]}
    if metadata:
        fm["metadata"] = metadata
    fm["unit"] = unit
    rels = "".join(f"{ln}\n" for ln in rel_lines)
    return ("---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n\n"
            + f"# {uid} {{#root}}\n\n" + (rels + "\n" if rels else "") + body + "\n")


def zap_deny(*, kind: str = "deny", fire=("zapme --all", "zapme now"),
             passes=("ls -la",), **bind_extra) -> dict:
    """A Bash deny (or ask) on `zapme` in command position."""
    bind = {"event": "PreToolUse", "tool": "Bash", "match": {"command": "^zapme( |$)"},
            "prefilter": "zapme", **bind_extra}
    return {"kind": kind, "bind": [bind], "priority": 30, "census": ["R997"],
            "fixtures": {"fire": [_bash_envelope(c) for c in fire],
                         "pass": [_bash_envelope(c) for c in passes]}}


def ship_gate(*, fire=("shipit --prod",), passes=("shipit --staging",)) -> dict:
    """An inject (gate) on `shipit --prod`: a text unit."""
    bind = {"event": "PreToolUse", "tool": "Bash", "match": {"command": "shipit +--prod"},
            "prefilter": "shipit", "mode": "gate"}
    return {"kind": "inject", "bind": [bind], "priority": 40, "census": ["R996"],
            "fixtures": {"fire": [_bash_envelope(c) for c in fire],
                         "pass": [_bash_envelope(c) for c in passes]}}


def practice_md(name: str, slots: dict) -> str:
    """A practice manifest (D9): `practice.slots` in its frontmatter."""
    fm = {"gmd": "0.1", "id": f"practice-{name}", "title": f"H1.c3 fixture practice {name}",
          "tags": ["practice-pack", "h1c3-fixture"],
          "metadata": {"node_type": "manifest", "version": "1.0.0", "practice": name},
          "practice": {"slots": slots}}
    return ("---\n" + yaml.safe_dump(fm, sort_keys=False, allow_unicode=True) + "---\n\n"
            + f"# practice/{name} {{#root}}\n\nThe fixture practice {name}.\n")


def stance_md(text: str) -> str:
    """A stance file (D9, D11): frontmatter, then the stance text itself (no heading)."""
    return ('---\nid: practice-stance\ntitle: "H1.c3 fixture stance"\n'
            "metadata:\n  version: 1.0.0\n---\n\n" + text + "\n")


def fixp_slots() -> dict:
    return {"stance": "stance.md", "test-run": ["fixp-deny"],
            "test-authoring": "none: a fixture practice", "dispatch": ["fixp-gate"],
            "proof": "none: a fixture practice", "completion": "none: a fixture practice"}


def write_local_pack(proj: Path, name: str = FIXP, **kw) -> Path:
    """`.claude/practices/<name>/` (`write_pack`). Returns the pack directory."""
    return write_pack(Path(proj) / LOCAL_PRACTICES / name, name, **kw)


def ship_pack(site_pp: str, name: str, **kw) -> Path:
    """`templates/practices/<name>/` in the overlay package of `site_pp` (a PYTHONPATH from
    `overlay_pythonpath`): a PACKAGED pack of that release, so a test reaches D12 and D13 with
    a pack the release already knows (`write_pack`). Returns the pack directory."""
    d = Path(site_pp.split(os.pathsep)[0]) / "refmatrix" / "templates" / "practices" / name
    write_pack(d, name, **kw)
    for sub in [d] + [c for c in d.rglob("*") if c.is_dir()]:
        init = sub / "__init__.py"
        if not init.exists():
            init.write_text("")
    return d


def write_pack(d: Path, name: str, *, slots: "dict | None" = None,
               stance: "str | None" = FIXP_STANCE,
               units: "dict[str, str] | None" = None) -> Path:
    """A pack at `d`: `practice.md`, `stance.md` (unless `stance` is None) and `units`
    (pack-relative path -> text; default `fixp-deny` and `fixp-gate`)."""
    if units is None:
        units = {"triggers/fixp-deny.md": unit_md("fixp-deny", zap_deny(), FIXP_DENY_TEXT),
                 "triggers/fixp-gate.md": unit_md("fixp-gate", ship_gate(), FIXP_GATE_TEXT)}
    files = {"practice.md": practice_md(name, fixp_slots() if slots is None else slots),
             **units}
    if stance is not None:
        files["stance.md"] = stance_md(stance)
    for rel, text in files.items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return d


def compose_flags(proj: Path, *, practices, roster=None, **more) -> None:
    """Record a composition in `proj`'s flags file (D1), keeping what is there: `roster`
    (default the empty roster, no agent and no command) and `practices`."""
    p = Path(proj) / ".claude" / "rmx-hooks.json"
    d = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {"flags": {}}
    d["roster"] = {"agents": [], "commands": []} if roster is None else roster
    d["practices"] = list(practices)
    d.update(more)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")


def stance_regions(text: str) -> "list[str]":
    """The text between each stance marker pair (D11)."""
    out, rest = [], text
    while STANCE_BEGIN in rest:
        rest = rest.split(STANCE_BEGIN, 1)[1]
        if STANCE_END not in rest:
            out.append(None)
            break
        region, rest = rest.split(STANCE_END, 1)
        out.append(region)
    return out


def hint_commands(line: str) -> "list[list[str]]":
    """Every `rmx …` command a line names in backticks, as argv after `rmx`."""
    import re
    return [c.split()[1:] for c in re.findall(r"`(rmx [^`]+)`", line)]
