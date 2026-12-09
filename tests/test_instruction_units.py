"""task-I1.b1 (plan-32; ADR-0007 #units #binding #fixtures #layers): a rule has ONE source file, a
unit; `rmx install-hooks --apply` compiles the units into `.claude/rmx-instructions.json`; the
fixture runner proves every unit can fire; `rmx rules replay` reads a unit's pattern over the
STM ring, read-only. (The `--check` classes and the git-hook leg are in
`tests/test_hooks_reproducible.py`; this checkout's own artifacts in
`tests/test_repo_hooks_in_sync.py`.)

Every AC enters through the dev `rmx` in a sandbox project (`tests/instruction_units_support.py`).
The fixture runner is called directly (AC-3) in addition, as the spec allows (#risks 2).

What these tests pin for the implementation (task-I1.b1 #d1-#d7), beyond the spec's words:

- The compiled file is JSON with `units` (a list sorted by `id`; each entry has `id`, `kind`,
  `bind`, `text`, `sha`) and `prefilter` (keyed by event; each dispatchable unit's literal
  appears in its event's value). Every unit of every kind is in `units` ("every unit", #d3).
- A refusal exits non-zero, names the file (absolute or project-relative path) on stderr with
  the rule, and leaves the compiled file byte-for-byte as it was. Text size is the UTF-8 length
  of the stripped body (or of the `from:` section): reason 600, checklist 2,000, rule 4,000,
  skill 20,000, check 1,000 bytes. At the limit is accepted.
- `refmatrix.instructions.load_unit(path)` returns a unit with `.id` and `.kind`;
  `refmatrix.instructions.run_fixtures(unit)` returns one result per envelope with `.side`
  (`"fire"` / `"pass"`), `.index` (position in that list), `.ok`, `.outcome` (what `decide()`
  gave: `None` when nothing fires) and `.reason` (why it failed; a prefilter miss says
  "prefilter").
- `rmx rules replay <unit id>` resolves the unit from the layers (it need not be compiled yet:
  a deny is replayed BEFORE it ships, ADR-0007 #fixtures).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import uuid
from pathlib import Path

import pytest
import yaml

from tests import instruction_units_support as u
from tests import task21_1_support as h


@pytest.fixture
def proj():
    return u.sandbox()


def _compiled(proj_dir: Path) -> dict:
    p = proj_dir / u.COMPILED
    assert p.exists(), f"--apply wrote no compiled file at {p}"
    return json.loads(p.read_text())


# ---- AC-1: compile ---------------------------------------------------------------------------

# task-I1.v (L284): `sample-ask` is a local sample now that ASK_VERIFIED is on (P2 held).
_KIND = {"sample-deny": "deny", "sample-ask": "ask", "sample-gate": "inject",
         "sample-context": "inject", "sample-post": "inject", "sample-check": "check",
         "sample-rule": "rule", "sample-skill": "skill"}
_TEXT = {"sample-deny": "SAMPLE-DENY-TEXT", "sample-ask": "SAMPLE-ASK-TEXT",
         "sample-gate": "SKILL-CHECKLIST-SENTINEL", "sample-context": "SAMPLE-CONTEXT-TEXT",
         "sample-post": "SAMPLE-POST-TEXT", "sample-check": "SAMPLE-CHECK-TEXT",
         "sample-rule": "SAMPLE-RULE-TEXT", "sample-skill": "SAMPLE-SKILL-TEXT"}
_PREFILTER = {"sample-deny": "rmfoo", "sample-ask": "dropdb", "sample-gate": "shipit",
              "sample-context": "migrations/", "sample-post": "postdir/"}


def _packaged_unit_ids() -> "set[str]":
    """The ids of the units this checkout's package ships (none before I1.c / I1.d)."""
    from refmatrix import instructions
    return {x.id for x in instructions.load_layers(u.REPO).units if x.layer == "packaged"}


@pytest.mark.repo_guard("code", "process")
def test_apply_compiles_local_units(proj):
    """AC-1: after `--apply` the compiled file holds each local unit (one of each kind the
    probes allow) with its bindings, text and sha, sorted, and each event's prefilter; a second
    `--apply` writes identical bytes. The gate's text is the skill's `#checklist` section,
    copied in at compile, and nothing beyond it."""
    root, p = proj
    u.install_local(p)
    r = u.apply(root)
    assert r.returncode == 0, u.out_of(r)
    data = _compiled(p)
    units = data["units"]
    ids = [x["id"] for x in units]
    assert ids == sorted(ids), f"units are not sorted by id: {ids}"
    # task-I1.c: packaged units (the template denies and `practice/tdd`) compile into every
    # project; H1.b's pack cells only where their stack is. So the table is every local sample
    # plus packaged units only.
    packaged = {u.frontmatter(f)[0]["id"] for f in _packaged_unit_files()}
    assert set(u.LOCAL_SAMPLES) <= set(ids), sorted(set(u.LOCAL_SAMPLES) - set(ids))
    assert set(ids) - set(u.LOCAL_SAMPLES) <= packaged, sorted(set(ids) - set(u.LOCAL_SAMPLES)
                                                               - packaged)
    # task-I1.d (L303): exactly the local samples beside the packaged units the loader sees
    assert set(ids) - _packaged_unit_ids() == set(u.LOCAL_SAMPLES), (sorted(_packaged_unit_ids()), ids)
    by_id = {x["id"]: x for x in units}
    for uid, kind in _KIND.items():
        unit = by_id[uid]
        assert unit["kind"] == kind, (uid, unit["kind"])
        fm, _ = u.frontmatter(u.sample_path(uid))
        bind_json = json.dumps(unit["bind"])
        for b in fm["unit"]["bind"]:
            assert b["event"] in bind_json, (uid, unit["bind"])
            for ere in (b.get("match") or {}).values():
                assert json.dumps(ere)[1:-1] in bind_json, (uid, ere, unit["bind"])
        assert _TEXT[uid] in unit["text"], (uid, unit["text"])
        assert re.fullmatch(r"[0-9a-f]{12,64}", str(unit["sha"])), (uid, unit["sha"])
    assert "SKILL-BACKGROUND-SENTINEL" not in by_id["sample-gate"]["text"], (
        "`from: sample-skill#checklist` copied more than the #checklist section")
    assert len({x["sha"] for x in units}) == len(units), "two units share a sha"
    pre = json.dumps(data["prefilter"]["PreToolUse"])
    for uid, lit in _PREFILTER.items():
        assert lit in pre, (uid, lit, data["prefilter"])
    first = u.compiled_bytes(p)
    r2 = u.apply(root)
    assert r2.returncode == 0, u.out_of(r2)
    assert u.compiled_bytes(p) == first, "a second --apply wrote different bytes"


# ---- AC-2: a bad unit is refused, loudly ------------------------------------------------------

_SIZE = {"deny": 600, "inject": 2000, "rule": 4000, "skill": 20000, "check": 1000}
_LIMIT_SPELLINGS = {600: ("600",), 2000: ("2000", "2,000"), 4000: ("4000", "4,000"),
                    20000: ("20000", "20,000"), 1000: ("1000", "1,000")}


def _env(cmd: str) -> dict:
    return {"envelope": {"hook_event_name": "PreToolUse", "session_id": "fixture-session",
                         "tool_name": "Bash", "tool_input": {"command": cmd}}}


def _unit(kind: str, **over) -> dict:
    """A valid unit map of `kind`, bound to `zapme +now` on Bash."""
    bind = {"event": "PreToolUse", "tool": "Bash", "match": {"command": "zapme +now"},
            "prefilter": "zapme"}
    if kind == "inject":
        bind["mode"] = "gate"
    unit = {"kind": kind, "bind": [bind], "priority": 5,
            "fixtures": {"fire": [_env("zapme now")], "pass": [_env("ls now")]}}
    if kind == "check":
        unit.update(on="commit", run="true")
    unit.update(over)
    return unit


def _md(uid: str, unit: dict, body: str) -> str:
    fm = {"gmd": "0.1", "id": uid, "title": f"AC-2 unit {uid}",
          "tags": ["instruction-unit", "ac-2"], "unit": unit}
    return "---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n" + body + "\n"


def _text(n: int) -> str:
    """A body whose stripped UTF-8 length is exactly `n` bytes, carrying an `Instead:` line."""
    head = "Instead: run `zapme --dry-run` first.\n"
    return head + "a" * (n - len(head))


_DIR = {"deny": "triggers", "ask": "triggers", "inject": "triggers", "check": "checks",
        "rule": "rules"}


def _place(proj_dir: Path, kind: str, uid: str) -> Path:
    if kind == "skill":
        return proj_dir / ".claude" / "skills" / uid / "SKILL.md"
    return proj_dir / ".claude" / _DIR[kind] / f"{uid}.md"


def _write(path: Path, data) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    else:
        path.write_text(data, encoding="utf-8")
    return path


def _commits_unit(n: int) -> dict:
    """A deny whose fire fixture builds a repo of `n` commits."""
    un = _unit("deny")
    un["fixtures"]["fire"][0]["repo"] = {"files": {"a.txt": "a\n"}, "commits": n}
    return un


# CF2 R14 (task-cf2 `#builtins`, 680-B1's case 2): a local check unit shaped as `3f850661`'s
# `.claude/checks/template-versions.md` (kind check, on commit, its two PostToolUse binds and
# fixtures), its `run:` naming a builtin no refmatrix has.
_PLANTED_BUILTIN = "planted-builtin"
_PLANTED_BUILTIN_UNIT = """---
gmd: "0.1"
id: planted-versions
title: "A check unit whose builtin this rmx lacks"
tags: [instruction-unit, check, cf2-red]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin planted-builtin'
  bind:
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\\S+ +)?commit( |$)'}
      prefilter: ' commit'
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\\S+ +)?merge( |$)'}
      unless: 'git +(-C +\\S+ +)?merge +--(abort|quit)'
      prefilter: ' merge'
  priority: 20
  census: [cf2-r14]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /w/clone commit -m 'wip'"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --no-ff topic -m 'merge topic'"}
    pass:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git status"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --abort"}
---

# A check unit whose builtin this rmx lacks {#root}

A commit runs `rmx rules builtin planted-builtin`, which no refmatrix release has.

Fix: none; the compile refuses this unit.
"""


def _bad(case: str, proj_dir: Path) -> "tuple[list[Path], list[tuple[str, ...]]]":
    """Write the refused unit for `case`; return (the file(s) it may be named by, the token
    groups stderr must carry: every group matched, any token of a group)."""
    ok_text = _text(200)
    if case == "check-builtin-unknown":
        from refmatrix import __version__
        f = _write(proj_dir / ".claude" / "checks" / "planted-versions.md", _PLANTED_BUILTIN_UNIT)
        return [f], [("unknown builtin",), (_PLANTED_BUILTIN,), (__version__,)]
    if case == "unknown-key":
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", _unit("deny", bogus_key=1), ok_text))], [("bogus_key",)]
    if case == "unknown-bind-key":
        un = _unit("deny")
        un["bind"][0]["binder"] = "x"
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", un, ok_text))], [("binder",)]
    if case in ("no-fire-fixture", "no-pass-fixture"):
        side = "fire" if case == "no-fire-fixture" else "pass"
        un = _unit("deny")
        del un["fixtures"][side]
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", un, ok_text))], [("fixture",), (side,)]
    if case.startswith("size-"):
        kind = case[len("size-"):]
        lim = _SIZE[kind]
        return [_write(_place(proj_dir, kind, "refused-case"),
                       _md("refused-case", _unit(kind), _text(lim + 1)))], [_LIMIT_SPELLINGS[lim]]
    if case == "deny-without-instead":
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", _unit("deny"), "Never zap now. " * 10))], [("instead",)]
    if case == "duplicate-id":
        # a second unit carrying sample-deny's id, in another kind's directory
        f = _write(_place(proj_dir, "check", "second-of-an-id"),
                   _md("sample-deny", _unit("check"), ok_text))
        return [f, proj_dir / ".claude" / "triggers" / "sample-deny.md"], [("sample-deny",)]
    if case == "ask-probe-off":
        return [_write(_place(proj_dir, "ask", "refused-case"),
                       _md("refused-case", _unit("ask"), ok_text))], [("ASK_VERIFIED",)]
    if case == "context-without-fallback-probe-off":
        un = _unit("inject")
        un["bind"][0]["mode"] = "context"
        return [_write(_place(proj_dir, "inject", "refused-case"),
                       _md("refused-case", un, ok_text))], [("CONTEXT_VERIFIED", "fallback")]
    if case == "non-utf8":
        raw = _md("refused-case", _unit("deny"), ok_text).encode() + b"\xff\xfe broken\n"
        return [_write(_place(proj_dir, "deny", "refused-case"), raw)], [("utf",)]
    if case.startswith("kind-dir-"):
        # b-2 (bsd-i1b1 r1): a unit whose kind belongs in another layer directory. A deny in
        # `.claude/rules/` is a compiled deny AND an always-on native rule.
        kind, there = {"kind-dir-deny-in-rules": ("deny", "rules"),
                       "kind-dir-check-in-triggers": ("check", "triggers")}[case]
        right = "triggers" if kind == "deny" else "checks"
        f = _write(proj_dir / ".claude" / there / "refused-case.md",
                   _md("refused-case", _unit(kind), ok_text))
        return [f], [(right,)]
    if case in ("not-a-unit-trigger", "not-a-unit-check", "units-misspelt"):
        # g-2 (bsd-i1b1 r1, mutant X2): `triggers/` and `checks/` hold units only; a file
        # there with no `unit:` map is a mistyped unit, never a silently skipped native file.
        d = "checks" if case == "not-a-unit-check" else "triggers"
        if case == "units-misspelt":
            text = _md("refused-case", _unit("deny"), ok_text).replace("\nunit:\n", "\nunits:\n", 1)
            assert "\nunits:\n" in text
        else:
            text = ('---\ngmd: "0.1"\nid: refused-case\ntitle: "plain"\ntags: [x]\n---\n\n'
                    "# Plain {#root}\n\nA plain note, no unit map.\n")
        return [_write(proj_dir / ".claude" / d / "refused-case.md", text)], [("not a unit",)]
    if case.startswith("prefilter-"):
        # s-2 (bsd-i1b1 r1, lead ruling): the dispatcher (I1.b3) tests raw stdin bytes, the
        # fixture runner a json.dumps; a prefilter spanning JSON structure (`"`, `\`, `:`)
        # cannot be checked the same way in both, so it is refused at compile.
        # bsd-i1b3 r1 M3: a character below 0x20 too. A tab splits the sidecar's
        # `<event>\t<pattern>` line and a newline ends it, so the pattern under-matches.
        lit = {"prefilter-quote": 'zap"me', "prefilter-backslash": "zap\\me",
               "prefilter-colon": "zap: me", "prefilter-tab": "zap\tme",
               "prefilter-control": "zap\x07me"}[case]
        un = _unit("deny")
        un["bind"][0]["prefilter"] = lit
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", un, ok_text))], [("prefilter",)]
    if case == "fixture-commits-over-cap":
        # s-4 (bsd-i1b1 r1, lead ruling): `commits` is capped at 10 at parse; each commit is a
        # bounded `git` call and `--check` runs every local unit's fixtures.
        return [_write(_place(proj_dir, "deny", "refused-case"),
                       _md("refused-case", _commits_unit(11), ok_text))], [("commits",), ("10",)]
    if case == "unreadable":
        f = _write(_place(proj_dir, "deny", "refused-case"),
                   _md("refused-case", _unit("deny"), ok_text))
        f.chmod(0)
        return [f], [("permission", "cannot read", "unreadable", "not readable")]
    if case.startswith("practice-"):
        return _bad_practice(case, proj_dir)
    raise AssertionError(case)


def _bad_packaged_site(case: str, tmp: Path) -> str:
    """A release whose packaged practice `fxbad` breaks D9 one way (AC-32)."""
    pp = u.overlay_pythonpath(u.build_overlay_site(tmp / "site", ships=()))
    slots = u.fixp_slots()
    units = None
    stance = u.FIXP_STANCE
    if case == "practice-packaged-slot-missing":
        del slots["completion"]
    elif case == "practice-packaged-unit-in-no-slot":
        units = {"triggers/fixp-deny.md": u.unit_md("fixp-deny", u.zap_deny(), u.FIXP_DENY_TEXT),
                 "triggers/fixp-gate.md": u.unit_md("fixp-gate", u.ship_gate(), u.FIXP_GATE_TEXT),
                 "triggers/fixp-extra.md": u.unit_md(
                     "fixp-extra", u.zap_deny(fire=("zapme extra",)), u.FIXP_DENY_TEXT)}
    else:
        stance = "s" * (u.STANCE_MAX_BYTES + 1)
    u.ship_pack(pp, "fxbad", slots=slots, units=units, stance=stance)
    return pp


def _bad_practice(case: str, proj_dir: Path) -> "tuple[list[Path], list[tuple[str, ...]]]":
    """task-H1.c3 AC-16 (#d9): one refusal of the slot contract, in a local pack (D10: the
    same contract as a packaged one) selected in a composed project that is otherwise whole."""
    slots = u.fixp_slots()
    units = None
    stance = u.FIXP_STANCE
    practices = [u.FIXP]
    pack = proj_dir / u.LOCAL_PRACTICES / u.FIXP
    manifest, stance_file = pack / "practice.md", pack / "stance.md"
    if case == "practice-slot-missing":
        del slots["completion"]
        named, groups = [manifest], [("slot",), ("completion",)]
    elif case == "practice-unknown-unit":
        slots["test-run"] = ["fixp-deny", "no-such-unit"]
        named, groups = [manifest], [("no-such-unit",)]
    elif case == "practice-unit-in-no-slot":
        units = {"triggers/fixp-deny.md": u.unit_md("fixp-deny", u.zap_deny(), u.FIXP_DENY_TEXT),
                 "triggers/fixp-gate.md": u.unit_md("fixp-gate", u.ship_gate(), u.FIXP_GATE_TEXT),
                 "triggers/fixp-extra.md": u.unit_md(
                     "fixp-extra", u.zap_deny(fire=("zapme extra",)), u.FIXP_DENY_TEXT)}
        named = [manifest, pack / "triggers" / "fixp-extra.md"]
        groups = [("fixp-extra",), ("slot",)]
    elif case == "practice-stance-over-size":
        stance = "s" * (u.STANCE_MAX_BYTES + 1)
        named, groups = [stance_file], [("600",)]
    elif case == "practice-stance-heading":
        stance = u.FIXP_STANCE + "\n\n## A heading\n\nmore"
        named, groups = [stance_file], [("heading",)]
    elif case == "practice-stance-wikilink":
        stance = u.FIXP_STANCE + " See [[practice-fixp#root]]."
        named, groups = [stance_file], [("wikilink",)]
    elif case == "practice-stance-rel":
        stance = u.FIXP_STANCE + "\n\nrel: depends-on -> [[practice-fixp]]"
        named, groups = [stance_file], [("rel:",)]
    elif case == "practice-two-fill-one-slot":
        # tdd (packaged) and fixp (local) both fill `stance`, `test-run` and `dispatch`
        practices = ["tdd", u.FIXP]
        named, groups = [manifest], [("slot",), ("stance", "test-run", "dispatch"), ("tdd",)]
    elif case == "practice-unknown-name":
        practices = ["no-such-practice"]
        named, groups = [proj_dir / ".claude" / "rmx-hooks.json"], [("no-such-practice",)]
    elif case == "practice-stance-multibyte":
        # M1 (bsd-h1c3-early): 301 two-byte characters are 602 B; the limit counts bytes
        stance = "\u00e9" * 301
        named, groups = [stance_file], [("600",)]
    elif case.startswith("practice-packaged-"):
        name = "fxbad"
        u.compose_flags(proj_dir, practices=[name])
        rel = {"practice-packaged-slot-missing": "practice.md",
               "practice-packaged-unit-in-no-slot": "triggers/fixp-extra.md",
               "practice-packaged-stance-over-size": "stance.md"}[case]
        tokens = {"practice-packaged-slot-missing": [("slot",), ("completion",)],
                  "practice-packaged-unit-in-no-slot": [("fixp-extra",), ("slot",)],
                  "practice-packaged-stance-over-size": [("600",)]}[case]
        # named by its package path: `refmatrix/templates/practices/fxbad/<rel>`
        return [proj_dir / "refmatrix" / "templates" / "practices" / name / rel], tokens
    elif case == "practice-local-named-like-packaged":
        u.write_local_pack(proj_dir, "tdd")
        u.compose_flags(proj_dir, practices=["tdd"])
        return [proj_dir / u.LOCAL_PRACTICES / "tdd" / "practice.md"], [("tdd",), ("packaged",)]
    else:
        raise AssertionError(case)
    if case != "practice-unknown-name":
        u.write_local_pack(proj_dir, u.FIXP, slots=slots, stance=stance, units=units)
    u.compose_flags(proj_dir, practices=practices)
    return named, groups


_REFUSALS = ["unknown-key", "unknown-bind-key", "no-fire-fixture", "no-pass-fixture",
             *(f"size-{k}" for k in _SIZE), "deny-without-instead", "duplicate-id",
             "ask-probe-off", "context-without-fallback-probe-off", "non-utf8", "unreadable",
             # the fold of bsd-i1b1 r1 (b-2, g-2, s-2, s-4)
             "kind-dir-deny-in-rules", "kind-dir-check-in-triggers",
             "not-a-unit-trigger", "not-a-unit-check", "units-misspelt",
             "prefilter-quote", "prefilter-backslash", "prefilter-colon",
             "fixture-commits-over-cap",
             # the fold of bsd-i1b3 r1 (M3)
             "prefilter-tab", "prefilter-control",
             # task-H1.c3 AC-16 (#d9): the slot contract of a practice pack
             "practice-slot-missing", "practice-unknown-unit", "practice-unit-in-no-slot",
             "practice-stance-over-size", "practice-stance-heading", "practice-stance-wikilink",
             "practice-stance-rel", "practice-two-fill-one-slot", "practice-unknown-name",
             "practice-local-named-like-packaged",
             # bsd-h1c3-early S5 (AC-32) and M1
             "practice-packaged-slot-missing", "practice-packaged-unit-in-no-slot",
             "practice-packaged-stance-over-size", "practice-stance-multibyte",
             # CF2 R14 (task-cf2 `#builtins`): a builtin the compiling rmx lacks
             "check-builtin-unknown"]


@pytest.mark.parametrize("case", _REFUSALS)
def test_apply_refuses(case, proj, tmp_path):
    """AC-2: one case per refusal in #d3. `--apply` exits non-zero, stderr names the file and
    the rule, and the compiled file is unchanged.

    `practice-*` (task-H1.c3 AC-16, #d9): one case per refusal of the slot contract, planted in
    a local pack selected in a composed project (`_bad_practice`); the flags file and
    `CLAUDE.md` are unchanged too. M16 (an unfilled slot accepted) fails `practice-slot-missing`.

    `*-probe-off` (task-I1.v, L284): P2 and P1b held, so both constants are on and an `ask`
    unit or a `context` inject with no `fallback` compiles in this checkout
    (`test_apply_accepts_probe_gated_units`). The code keeps the refusal for a release with
    the probes off, so these two cases run that release (`u.probe_off_pythonpath()`, a copy
    of this package whose two literals are off) through the same `--apply`."""
    root, p = proj
    extra = dict(PYTHONPATH=u.probe_off_pythonpath()) if case.endswith("-probe-off") else {}
    u.install_local(p, () if extra else u.LOCAL_SAMPLES)
    r0 = u.apply(root, **extra)
    assert r0.returncode == 0, u.out_of(r0)
    before = u.compiled_bytes(p)
    settings_before = (p / ".claude" / "settings.json").read_bytes()
    files, groups = _bad(case, p)
    if case.startswith("practice-packaged-"):
        # AC-32 (bsd-h1c3-early S5): the same contract on a PACKAGED pack of the release that
        # runs the refused --apply (`u.ship_pack`); stderr names the packaged file
        extra = dict(PYTHONPATH=_bad_packaged_site(case, tmp_path))
    flags_before = (p / ".claude" / "rmx-hooks.json").read_bytes()
    claude_md = (p / "CLAUDE.md").read_bytes() if (p / "CLAUDE.md").exists() else None
    try:
        r = u.apply(root, **extra)
    finally:
        for f in files:
            if f.exists():
                f.chmod(0o644)
    assert r.returncode != 0, (
        f"--apply accepted a bad unit ({case}); exit {r.returncode}:\n{u.out_of(r)}")
    err = r.stderr or ""
    named = [f for f in files if str(f) in err or str(f.relative_to(p)) in err]
    assert named, f"stderr names none of {[str(f) for f in files]}:\n{err}"
    rest = err
    for f in files:
        rest = rest.replace(str(f), "").replace(str(f.relative_to(p)), "")
    for group in groups:
        assert any(t.lower() in rest.lower() for t in group), (
            f"stderr does not name the rule ({' | '.join(group)}):\n{err}")
    assert u.compiled_bytes(p) == before, "a refused --apply changed the compiled file"
    assert (p / ".claude" / "settings.json").read_bytes() == settings_before, (
        "a refused --apply rewrote settings.json")
    # task-H1.c3 AC-16: nothing written includes the flags file and CLAUDE.md's stance (D11)
    assert (p / ".claude" / "rmx-hooks.json").read_bytes() == flags_before, (
        "a refused --apply rewrote .claude/rmx-hooks.json")
    now_md = (p / "CLAUDE.md").read_bytes() if (p / "CLAUDE.md").exists() else None
    assert now_md == claude_md, "a refused --apply wrote CLAUDE.md"
    if case == "check-builtin-unknown":
        # CF2 R14: `--check` names the same refusal (a `refused` line: the file and the builtin)
        c = u.check(root)
        out = u.out_of(c)
        assert c.returncode == 1 and u.lines_with(out, "refused", "planted-versions"), (
            f"--check does not name the refused unit (exit {c.returncode}):\n{out[-2000:]}")
        assert _PLANTED_BUILTIN in out, f"--check does not name the builtin:\n{out[-2000:]}"


@pytest.mark.parametrize("case", ["ask", "context-without-fallback"])
def test_apply_accepts_probe_gated_units(case, proj):
    """task-I1.v (L284; I1.b1's two probe refusals, moved to the on state). P2 held, so
    ASK_VERIFIED is on and an `ask` unit compiles; P1b held, so CONTEXT_VERIFIED is on and a
    `context` inject needs no `fallback`. `--apply` exits 0 and the compiled table holds the
    unit with its kind and mode as written. The refusals stay for a release with the probes
    off: `test_apply_refuses[*-probe-off]`.
    Base (`902d4649`, both off): `--apply` refuses the unit (`ask is probe-gated` /
    `context without a fallback`)."""
    root, p = proj
    un = _unit("ask" if case == "ask" else "inject")
    if case != "ask":
        un["bind"][0]["mode"] = "context"
    _write(_place(p, un["kind"], "probe-case"), _md("probe-case", un, _text(200)))
    r = u.apply(root)
    assert r.returncode == 0, f"--apply refused a unit the probes allow ({case}):\n{u.out_of(r)}"
    entry = u.compiled_units(p).get("probe-case")
    assert entry is not None, f"the {case} unit is not in the compiled table"
    assert entry["kind"] == un["kind"], entry
    if case != "ask":
        assert [b.get("mode") for b in entry["bind"]] == ["context"], entry["bind"]
        assert "fallback" not in entry["bind"][0], entry["bind"]


@pytest.mark.parametrize("kind", sorted(_SIZE))
def test_apply_accepts_text_at_its_size_limit(kind, proj):
    """AC-2's other edge: text of exactly the limit compiles, so each size rule is the
    contract's number (ADR-0007 #contract) and not a stricter one."""
    root, p = proj
    _write(_place(p, kind, "at-limit"), _md("at-limit", _unit(kind), _text(_SIZE[kind])))
    r = u.apply(root)
    assert r.returncode == 0, u.out_of(r)
    ids = [x["id"] for x in _compiled(p)["units"]]
    assert "at-limit" in ids, ids


def test_apply_accepts_fixture_commits_at_the_cap(proj):
    """s-4's other edge (bsd-i1b1 r1): `commits: 10` is the cap, accepted."""
    root, p = proj
    _write(_place(p, "deny", "at-cap"), _md("at-cap", _commits_unit(10), _text(200)))
    r = u.apply(root)
    assert r.returncode == 0, u.out_of(r)
    assert "at-cap" in [x["id"] for x in _compiled(p)["units"]]


# ---- AC-3: every unit proves it can fire ----------------------------------------------------

def _packaged_unit_files() -> "list[Path]":
    out = []
    for d in u.PACKAGED_DIRS:
        if (u.TEMPLATES / d).is_dir():
            out.extend(u.unit_files(u.TEMPLATES / d))
    return out


def _fixture_cases() -> list:
    cases = []
    for path in _packaged_unit_files() + u.unit_files(u.SAMPLE) + u.unit_files(u.DISPATCH):
        fm, _ = u.frontmatter(path)
        fx = fm["unit"].get("fixtures") or {}
        for side in ("fire", "pass"):
            for i, _ in enumerate(fx.get(side) or []):
                cases.append(pytest.param(path, side, i, id=f"{fm['id']}/{side}[{i}]"))
    return cases


_SAMPLE_KINDS = {u.frontmatter(p)[0]["unit"]["kind"] for p in u.unit_files(u.SAMPLE)}
assert _SAMPLE_KINDS >= {"deny", "ask", "inject", "check", "rule", "skill"}, (
    f"the sample directory must hold one unit per kind; it has {sorted(_SAMPLE_KINDS)}")

# The outcome a firing envelope must give, where the kind fixes it (#d4). task-I1.v (L284):
# CONTEXT_VERIFIED is on, so a `context` inject is delivered beside the call, never by its
# declared `fallback` (`sample-context`'s `post`, brief's and lane-verify's `gate`: L243, they
# are context injects now). `sample-post` keeps a `post` delivery in the fixtures.
_OUTCOME = {"deny": {"deny"}, "ask": {"ask"}}
_OUTCOME_BY_ID = {"sample-gate": {"gate"}, "sample-context": {"context"},
                  "sample-post": {"post"}, "dispatch-gate-any": {"gate"},
                  "brief-gate": {"context"}, "lane-verify-gate": {"context"}}


def _result(unit, results, side: str, index: int):
    hit = [x for x in results if x.side == side and x.index == index]
    assert len(hit) == 1, f"{unit.id}: expected one result for {side}[{index}], got {results}"
    return hit[0]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("path,side,index", _fixture_cases())
def test_packaged_unit_fixtures(path, side, index, tmp_path):
    """AC-3: every packaged unit's envelopes and the sample directory's (one unit per kind, the
    check and the gate stateful: a dirty repo, a store present or absent) go through the
    runner: `fire` gives the unit's outcome and carries its prefilter, `pass` gives nothing.
    task-I1.b3 AC-10 (and the b3 `dispatch/` units, one of them stateful): each envelope of a
    dispatchable unit then goes through the GENERATED dispatcher command, prefilter included
    (`_through_the_command`). HEAD (b1 merged, b3 not): the runner half passes; the command
    half fails, no dispatcher command being generated."""
    from refmatrix import instructions
    unit = instructions.load_unit(path)
    res = _result(unit, instructions.run_fixtures(unit), side, index)
    assert res.ok, f"{unit.id} {side}[{index}]: {res.reason}"
    if side == "pass":
        assert not res.outcome, f"{unit.id} pass[{index}] fired: {res.outcome}"
    else:
        want = _OUTCOME_BY_ID.get(unit.id) or _OUTCOME.get(unit.kind)
        assert res.outcome, f"{unit.id} fire[{index}] gave no outcome"
        if want:
            assert res.outcome in want, (unit.id, res.outcome, want)
    _through_the_command(path, unit, side, index, res.outcome, tmp_path)


def _through_the_command(path: Path, unit, side: str, index: int, outcome, tmp_path: Path):
    """task-I1.b3 AC-10. The unit compiled into a sandbox project by a real `--apply` (a
    packaged unit is there already; a sample or dispatch unit is copied into the local layer,
    with the skill its `from:` names), the block rendered with the b3 events in the option,
    the fixture's `repo:` / `store:` state built with real git as the envelope's `cwd`, and the
    envelope fired through the dispatcher command its event selects. `fire`: the outcome the
    runner gave, as Claude Code receives it (deny / gate: a JSON deny whose reason holds the
    text; ask: `permissionDecision: ask`; context: `additionalContext` beside the call; post,
    or a context unit's `post` fallback: `additionalContext` from the PostToolUse dispatcher of
    the same call). `pass`: nothing, at the call and after it, from every dispatcher entry the
    render HAS: an event no unit's outcome lands on has no entry (D1, RED's trap 1, lead
    ruling 2026-11-26), so a deny-only project's call is never sent to a PostToolUse entry and
    a `post` delivery still requires exactly one. Task 1m D8 (L403) amends it for PreToolUse:
    that entry renders whenever PreToolUse is in the option (the agent limits step runs on it),
    so a post-only project's PreToolUse entry exists and prints nothing for a main-session call. A prefilter that under-matches
    (AC-11) turns a `fire` into nothing. Kinds b3 does not dispatch (check, rule, skill) stop
    after the runner. task-I1.v (L284): ASK_VERIFIED is on, so an `ask` unit (`sample-ask`)
    compiles and goes through the command too (`permissionDecision: ask`)."""
    from refmatrix import instructions
    if unit.kind not in instructions.DISPATCHABLE:
        return
    root, proj = u.sandbox()
    fm, _ = u.frontmatter(path)
    if u.CHECKOUT_LOCAL in path.parents:
        # task-I1.c AC-1: this checkout's local layer, every unit of it, as the project's.
        u.install_checkout_local(proj)
    elif u.SAMPLE in path.parents:
        ids = [unit.id]
        frm = fm["unit"].get("from")
        if frm:
            ids.append(str(frm).split("#", 1)[0])
        u.install_local(proj, tuple(ids))
    elif u.DISPATCH in path.parents:
        u.install_dispatch(proj, unit.id)
    elif u.CHECKOUT_CLAUDE in path.parents:
        # task-I1.c / I1.d AC-1: this checkout's local layer, whole (a gate's `from:` skill is
        # local too, or packaged and read from the package).
        u.install_checkout_local(proj)
    r = u.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {u.out_of(r)[-1500:]}"
    hooks = u.dispatch_hooks(proj)
    fx = fm["unit"]["fixtures"][side][index]
    cwd = proj
    if "repo" in fx or "store" in fx:
        u.no_store_above(tmp_path)
        cwd = u.build_fixture_state(tmp_path, fx)
    env_in = dict(fx["envelope"], cwd=str(cwd),
                  transcript_path=str(proj / "transcript.jsonl"), tool_use_id="toolu_ac10")
    first = u.compiled_units(proj)[unit.id]["text"].strip().splitlines()[0][:40]
    where = f"{unit.id} {side}[{index}]"
    is_pre = env_in["hook_event_name"] == "PreToolUse"

    def every_entry(ev_in: dict) -> list:
        """Every dispatcher entry the event renders for the call, fired; a PostToolUse event the
        render leaves out (no unit's outcome lands on it: D1, RED's trap 1, lead ruling
        2026-11-26) delivers nothing and contributes nothing. A PreToolUse entry always renders
        (task 1m D8); for a main-session call it prints nothing (the limits step skips it)."""
        return [u.run_entry(hk["command"], root, ev_in, timeout=60)
                for _e, hk in u.dispatch_hooks_of(hooks, ev_in["hook_event_name"], ev_in)]

    if side == "pass":
        # task-I1.c: the packaged units compile into every project, so a pass envelope proves
        # that THIS unit does not fire (its text absent, no delivery row of its id); another
        # unit may deliver on the same call (a pytest pass fixture of R001 meets R047).
        n0 = len(u.ledger_rows(u.ledger_path(root))[0])
        for r in every_entry(env_in):
            _assert_not_this(r, first, where)
            _assert_not_from(r, unit.id, where)
        if is_pre:
            for r in every_entry(u.as_post(env_in)):
                _assert_not_this(r, first, where + " (PostToolUse)")
                _assert_not_from(r, unit.id, where + " (PostToolUse)")
        mine = [x for x in u.ledger_rows(u.ledger_path(root))[0][n0:]
                if x.get("unit") == unit.id and x.get("outcome") in _DELIVERED]
        assert not mine, f"{where}: the pass envelope delivered the unit: {mine}"
        return
    if outcome == "post":
        if is_pre:
            for r in every_entry(env_in):
                u.assert_nothing(r, where + " (a post delivery prints nothing beside the call)")
        later = u.fire_dispatch(root, hooks, u.as_post(env_in) if is_pre else env_in,
                                timeout=60)
        out = u.hso(later)
        assert out and out.get("hookEventName") == "PostToolUse", (where, out)
        assert first in str(out.get("additionalContext")), (where, out)
        return
    got = u.fire_dispatch(root, hooks, env_in, timeout=60)
    if outcome in ("deny", "gate"):
        u.assert_denied(got, first)
        return
    if outcome == "ask":
        out = u.hso(got)
        assert out and out.get("permissionDecision") == "ask" and first in str(
            out.get("permissionDecisionReason")), (where, out)
        return
    if outcome == "context":
        out = u.hso(got)
        if (out and out.get("permissionDecision") == "deny"
                and unit.id not in _LABEL_RE.findall(str(out.get("permissionDecisionReason")))):
            # task-I1.v: another unit's gate on the same call (deny beats gate beats context,
            # D3; brief-gate's Agent call meets dispatch-red-green's gate). The context comes
            # beside the call that gate lets through, its retry; a deny would refuse it again.
            got = u.fire_dispatch(root, hooks, env_in, timeout=60)
            out = u.hso(got)
        assert out and first in str(out.get("additionalContext")), (where, out)
        assert "permissionDecision" not in out, (where, out)
        return
    raise AssertionError(f"{where}: unexpected outcome {outcome!r}")


# Ledger outcomes that say a unit was delivered on the call (ADR-0007 #ledger-row).
_DELIVERED = ("denied", "gated", "asked", "injected")


def _assert_not_this(r, first: str, where: str) -> None:
    """The call was not blocked (exit 0) and its output, if any, does not carry this unit."""
    assert r.returncode == 0, (where, r.returncode, r.stderr.decode()[-800:])
    out = r.stdout.decode("utf-8", "replace")
    assert first not in out, f"{where}: the pass envelope fired the unit: {out[:600]!r}"


def _assert_not_from(r, uid: str, what: str) -> None:
    """A dispatcher entry's answer carries nothing from unit `uid` (exit 0; its `[rmx <kind>:
    <uid>]` label absent)."""
    assert r.returncode == 0, (what, r.returncode, r.stderr.decode()[-800:])
    out = u.hso(r)
    if out is None:
        return
    body = str(out.get("permissionDecisionReason") or out.get("additionalContext") or "")
    assert uid not in re.findall(r"\[rmx [^:\]]+: ([^\]]+)\]", body), (
        f"{what}: expected nothing from {uid}, got {r.stdout[:600]!r}")


_PLANTED = [
    ("planted-fire-nomatch", "fire", 1, None),
    ("planted-fire-noprefilter", "fire", 1, "prefilter"),
    ("planted-pass-fires", "pass", 1, None),
]


@pytest.mark.parametrize("name,side,index,why", _PLANTED, ids=[c[0] for c in _PLANTED])
def test_planted_unit_fixture_fails(name, side, index, why):
    """AC-3's three planted units: a `fire` envelope its pattern does not match, a `fire`
    envelope that matches but lacks its own prefilter, a `pass` envelope that fires. Each
    fails on exactly that envelope; every other envelope of the unit passes."""
    from refmatrix import instructions
    unit = instructions.load_unit(u.PLANTED / f"{name}.md")
    results = instructions.run_fixtures(unit)
    bad = [(x.side, x.index) for x in results if not x.ok]
    assert bad == [(side, index)], f"{name}: failing envelopes {bad}; results {results}"
    if why:
        assert why in str(_result(unit, results, side, index).reason).lower(), results


# ---- task-H1.b AC-4: every pack file proves its bind and its shape (#d4, #d6) ---------------
#
# A pack cell is `templates/skills/<role>-<stack>/SKILL.md`: at most 6,000 B, a skill unit bound
# to `SubagentStart` for `agent:<role>`, `metadata.version: 1.0.0`. A rule half is
# `templates/rules/stack-<stack>.md`, a rule unit with `paths:` and H1.c's `detect:` map. The
# docker pack is complete here: its rule half and at least one cell. Pack files are found by
# the test's own reading of #d6 (`u.pack_of`), not by `instructions.is_pack_file`.


@pytest.mark.repo_guard("code", "process")
def test_pack_files_are_well_formed():
    roles = u.packaged_agent_names()
    tree = u.packaged_tree()
    packs = u.pack_files(tree, roles)
    assert "rules/stack-docker.md" in packs, (
        f"the docker pack's rule half is not packaged; pack files: {sorted(packs)}")
    cells = sorted(r for r, (role, _) in packs.items() if role and r.endswith("/SKILL.md"))
    assert [c for c in cells if packs[c][1] == "docker"], (
        f"no docker cell (`skills/<role>-docker/SKILL.md`) is packaged; cells: {cells}")
    problems = u.pack_problems(tree, roles)
    assert not problems, "pack files are not well formed:\n" + "\n".join(problems)
    # each one is a parameter of test_packaged_unit_fixtures, fire and pass (AC-4)
    cases = {(p.values[0], p.values[1]) for p in _fixture_cases()}
    units = [r for r in packs if r.startswith("rules/") or r.endswith("/SKILL.md")]
    absent = [f"{r} {side}" for r in units for side in ("fire", "pass")
              if (u.TEMPLATES / r, side) not in cases]
    assert not absent, f"pack files with no fixture case in test_packaged_unit_fixtures: {absent}"


def _plant_pack(tree: dict, plant: str) -> dict:
    """A copy of the real packaged tree with ONE planted defect."""
    out = dict(tree)
    roles = u.packaged_agent_names()
    cells = [r for r in sorted(out) if r.startswith("skills/")
             and r.endswith("-docker/SKILL.md") and u.pack_of(r, roles)]
    if plant.startswith("cell-"):
        assert cells, f"no packaged docker cell to plant in; packaged: {sorted(out)}"
        cell = cells[0]
    else:
        assert "rules/stack-docker.md" in out, (
            f"no packaged rules/stack-docker.md to plant in; packaged: {sorted(out)}")
    if plant in ("cell-6001", "cell-6000"):
        want = 6001 if plant == "cell-6001" else 6000
        data = out[cell].rstrip(b"\n") + b"\n\n"
        assert len(data) < want, f"{cell} is already {len(data)} B"
        out[cell] = data + b"x" * (want - len(data) - 1) + b"\n"
        assert len(out[cell]) == want
    elif plant == "cell-no-role":
        out["skills/ch-ghost-docker/SKILL.md"] = out[cell]
    elif plant in ("rule-no-paths", "rule-no-detect"):
        rel = "rules/stack-docker.md"
        fm, body = u.frontmatter_of(out[rel].decode("utf-8"))
        fm.pop("paths" if plant == "rule-no-paths" else "detect")
        out[rel] = ("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body).encode()
    else:
        raise AssertionError(plant)
    return out


_PACK_PLANTS = {
    "cell-6001": "6,001 B, over the 6,000 B cell limit",
    "cell-no-role": "skills/ch-ghost-docker/SKILL.md: a cell named for no packaged role",
    "rule-no-paths": "rules/stack-docker.md: no `paths:` list",
    "rule-no-detect": "rules/stack-docker.md: no `detect:` map",
    "cell-6000": None,              # at the limit is accepted
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("plant", sorted(_PACK_PLANTS))
def test_pack_files_guard_fails_on_a_planted_input(plant):
    """AC-4's must-fail cases on the real packaged tree: a 6,001 B cell and a cell named for no
    role (and a rule half without `paths:` or `detect:`) are each the one problem reported; a
    cell of exactly 6,000 B is not one."""
    roles = u.packaged_agent_names()
    tree = u.packaged_tree()
    assert u.pack_problems(tree, roles) == [], "the unplanted tree is not clean"
    problems = u.pack_problems(_plant_pack(tree, plant), roles)
    want = _PACK_PLANTS[plant]
    if want is None:
        assert problems == [], problems
    else:
        assert len(problems) == 1 and want in problems[0], problems


# D6's rule, pinned on the function itself: `rel` is a path under `templates/` (the form
# `instructions.PackagedFile.rel` has). `<role>` is a packaged agent name followed by `-`; a
# directory that only starts with the name (`gmd-curatorial`) or equals it is not a cell.
_PACK_FILE_CASES = [
    ("rules/stack-docker.md", True), ("rules/stack-python.md", True),
    ("rules/bug-registry.md", False), ("rules/stackdocker.md", False),
    ("skills/gmd-curator-docker/SKILL.md", True), ("skills/gmd-curator-docker/notes.md", True),
    ("skills/ch-builder-docker/SKILL.md", True),
    ("skills/ch-security-auditor-python/SKILL.md", True),
    ("skills/sample-packaged-skill/SKILL.md", False), ("skills/self-audit/SKILL.md", False),
    ("skills/gmd-curator/SKILL.md", False), ("skills/gmd-curatorial/SKILL.md", False),
    ("agents/ch-bsd.md", False), ("commands/ch-bsd.md", False),
    ("triggers/stack-docker.md", False),
]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("rel,want", _PACK_FILE_CASES, ids=[c[0] for c in _PACK_FILE_CASES])
def test_is_pack_file(rel, want):
    from refmatrix import instructions
    roles = u.packaged_agent_names()
    role = rel.split("/")[1].rsplit("-", 1)[0] if rel.startswith("skills/") else None
    if role and want and role not in roles:
        pytest.fail(f"{role} is not a packaged agent; packaged: {roles}")
    assert bool(u.pack_of(rel, roles)) is want, "the test's own reading of #d6 disagrees"
    assert bool(instructions.is_pack_file(rel)) is want, rel


# ---- AC-7: replay ----------------------------------------------------------------------------

_SECRET = "SECRET-7f3a"
# The 4th command is a near miss through `unless` (g-1, bsd-i1b1 r1: a replay that dropped
# `unless` survived with three commands).
_COMMANDS = ("echo alpha-one", "ls beta-two", f"rmfoo --all {_SECRET}/",
             "rmfoo --all x/ --dry-run")


def _count(word: str, out: str) -> int:
    """The one number printed right after `word` (`scanned 4`, `hits 1`)."""
    found = re.findall(rf"\b{word} (\d+)\b", out)
    assert len(found) == 1, f"expected one `{word} <n>` in the output, found {found}:\n{out}"
    return int(found[0])


def _ring_by_the_generated_focus_entries(root: Path, session: str) -> "list[dict]":
    """Three Bash calls through the GENERATED PreToolUse / PostToolUse focus entries, as Claude
    Code runs them; returns the ring they wrote."""
    pre = h.generated_cmd(root, "PreToolUse", "focus hook --event tool-pre")
    post = h.generated_cmd(root, "PostToolUse", "focus hook --event tool")
    for i, cmd in enumerate(_COMMANDS):
        env = {"session_id": session, "tool_name": "Bash", "tool_input": {"command": cmd},
               "tool_use_id": f"toolu_replay_{i}", "cwd": str(root.parent)}
        for event, c in (("PreToolUse", pre), ("PostToolUse", post)):
            e = dict(env, hook_event_name=event)
            if event == "PostToolUse":
                e["tool_response"] = {"stdout": "", "stderr": "", "interrupted": False}
            r = h.run_hook(c, root=root, envelope=e, timeout=60)
            assert r.returncode == 0, (event, cmd, r.stderr)
    ring = h.jsonl(root / "stm" / f"{session}.jsonl")
    tools = [ev for ev in ring if ev.get("kind") == "tool"]
    assert [ev.get("detail") for ev in tools] == list(_COMMANDS), ring
    return tools


@pytest.mark.parametrize("case", ["hashes-only", "show"])
def test_replay(case, proj):
    """AC-7: over a ring the generated focus entries wrote (four Bash events, one matching
    sample-deny, one cancelled by its `unless`): scanned 4, hits 1, the hit's time and sha256 and no command text; `--show`
    adds the text; the limits line names DETAIL_MAX, the `who` upper bound and the unevaluated
    `when`."""
    from refmatrix import stm
    root, p = proj
    u.install_local(p, ids=("sample-deny",))
    session = f"replay-{uuid.uuid4().hex[:12]}"
    h.mark_token(session)
    tools = _ring_by_the_generated_focus_entries(root, session)
    args = ["rules", "replay", "sample-deny"] + (["--show"] if case == "show" else [])
    r = u.rmx(root, *args)
    assert r.returncode == 0, f"rmx {' '.join(args)}: exit {r.returncode}\n{u.out_of(r)}"
    out = u.out_of(r)
    # s-5 (bsd-i1b1 r1): the counts are read, not matched loosely; a loose regex let a replay
    # that counted every event as a hit pass (M27a).
    assert _count("scanned", out) == 4, out
    assert _count("hits", out) == 1, out
    assert "unmeasurable" not in out, f"a `command` bind is measurable from the ring:\n{out}"
    hit = tools[2]
    full = hashlib.sha256(hit["detail"].encode()).hexdigest()
    span = hashlib.sha256(re.search(r"rmfoo +--all", hit["detail"]).group(0).encode()).hexdigest()
    assert full[:12] in out or span[:12] in out, f"no sha256 of the matched text:\n{out}"
    assert hit["ts"] in out, f"the hit's time {hit['ts']} is not printed:\n{out}"
    if case == "show":
        assert _SECRET in out, f"--show did not print the matched text:\n{out}"
    else:
        assert _SECRET not in out, f"replay printed command text without --show:\n{out}"
    low = out.lower()
    assert str(stm.DETAIL_MAX) in out, f"the limits line does not name DETAIL_MAX:\n{out}"
    assert "upper bound" in low, f"the limits line does not say `who` is an upper bound:\n{out}"
    assert re.search(r"\bwhen\b", low), f"the limits line does not say `when` is unread:\n{out}"


# ---- b-1 (bsd-i1b1 r1): replay names the binds the ring cannot measure ---------------------
#
# The ring writer (`cli._tool_event_fields`) keeps a Bash call's `command` and every other
# tool's input minus `content`, `new_string`, `old_string` and `edits`. A unit bound to one of
# those keys can never be hit by replay; a bare "hits 0" read as "safe to ship" before a deny
# went live. The ring here is written by the GENERATED focus entries from a real envelope.

_UNMEASURABLE = {
    "write-content": ("Write", "content",
                      {"file_path": "/w/app/a.py", "content": "x = 'rmfoo --all build/'\n"}),
    "edit-new_string": ("Edit", "new_string",
                        {"file_path": "/w/app/a.py", "old_string": "a",
                         "new_string": "rmfoo --all build/"}),
}


@pytest.mark.parametrize("case", sorted(_UNMEASURABLE))
def test_replay_names_unmeasurable_binds(case, proj):
    root, p = proj
    tool, key, tool_input = _UNMEASURABLE[case]
    fire = {"envelope": {"hook_event_name": "PreToolUse", "session_id": "fixture-session",
                         "tool_name": tool, "tool_input": tool_input}}
    calm = {"envelope": {"hook_event_name": "PreToolUse", "session_id": "fixture-session",
                         "tool_name": tool, "tool_input": dict(tool_input, **{key: "ls"})}}
    unit = {"kind": "deny", "priority": 5,
            "bind": [{"event": "PreToolUse", "tool": tool, "match": {key: "rmfoo +--all"},
                      "prefilter": "rmfoo"}],
            "fixtures": {"fire": [fire], "pass": [calm]}}
    _write(_place(p, "deny", "replay-unmeasurable"),
           _md("replay-unmeasurable", unit, _text(200)))
    session = f"replay-{uuid.uuid4().hex[:12]}"
    h.mark_token(session)
    pre = h.generated_cmd(root, "PreToolUse", "focus hook --event tool-pre")
    post = h.generated_cmd(root, "PostToolUse", "focus hook --event tool")
    env = {"session_id": session, "tool_name": tool, "tool_input": tool_input,
           "tool_use_id": "toolu_unmeasurable", "cwd": str(p)}
    for event, c in (("PreToolUse", pre), ("PostToolUse", post)):
        e = dict(env, hook_event_name=event)
        if event == "PostToolUse":
            e["tool_response"] = {"success": True}
        r = h.run_hook(c, root=root, envelope=e, timeout=60)
        assert r.returncode == 0, (event, r.stderr)
    tools = [ev for ev in h.jsonl(root / "stm" / f"{session}.jsonl") if ev.get("kind") == "tool"]
    assert len(tools) == 1 and "rmfoo" not in str(tools[0].get("detail")), (
        f"precondition: the ring writer drops `{key}` from a {tool} event: {tools}")
    r = u.rmx(root, "rules", "replay", "replay-unmeasurable")
    out = u.out_of(r)
    assert r.returncode == 0, out
    assert f"unmeasurable: bind[0].match.{key} is not stored in the ring" in out, (
        f"replay does not name the bind it cannot measure:\n{out}")
    assert _count("hits", out) == 0, out


# ---- task-I1.d: the first seven skills, their gates and their preloads ----------------------
#
# task-I1.d (plan-32; ADR-0007 #contract #t3-fallbacks #practice-slots #pointers). The spec's
# table (#skills) is pinned here once and every I1.d test reads it: the layer, the agents whose
# `skills:` line preloads the skill, its byte limit (#preloads), and each gate as (anchor, tool,
# who, where, mode, fallback). `where` None: the gate is not bound to a tree. brief and
# lane-verify are `context` with `fallback: gate` (L243, #context-fallback). A gate's text is the
# skill's `#<anchor>` section (`from:`), so a gate pointed at the root (M3) is a different unit.

_AR, _BSD = "ch-architect", "ch-bsd"
_BU, _RU = "ch-builder", "ch-runner"        # agent-defs (L363): the one-path builder, the runner
_SKILLS = {
    "release-deploy": ("L", (), 10_000,
                       # L329 (1) B1: the version bump as the lead types it (Bash `sed -i`),
                       # and MultiEdit / Write of the version line, beside the Edit.
                       (("checklist-release", ("Edit", "MultiEdit", "Write", "Bash"), "main",
                         "store", "gate", None),
                        ("checklist-deploy", "Bash", "main", None, "gate", None))),
    # L392: ch-test-engineer and ch-implementer left this repo's roster (and, row 1l, the
    # packaged set); the local skill binds the three build and review roles that remain.
    "lane-verify": ("L", (_BSD, _BU, _RU), 6_000,
                    (("checklist", "Bash", "main", None, "context", "gate"),)),
    "brief": ("T", (), 6_000, (("checklist", "Agent", "main", None, "context", "gate"),)),
    # bsd-pass r4 (the user's approved text, 2026-11-29: repeats, patterns, misleading docs) is
    # 8,711 B; the limit moved to 10,000 B with it, as release-deploy's (#preloads, amended).
    "bsd-pass": ("T", (_BSD,), 10_000,
                 (("checklist-lead", "Agent", "main", None, "gate", None),)),
    "self-audit": ("T", (_AR, _BSD, _BU), 6_000, ()),
    "dispatch-red-green": ("P", (_BU,), 6_000, (("lead", "Agent", "main", None, "gate", None),)),
    # process-v2 #spec-feedback: the spec lessons' #general, preloaded by the architect.
    "spec-lessons": ("L", (_AR,), 6_000, ()),
    "mutation-loop": ("P", (_BU,), 6_000, (("checklist", "Bash", "any", None, "gate", None),)),
}
# L303 (3): a skill's unit id IS its GMD `id:` (`instructions._parse`), and the packaged
# self-audit skill's `self-audit` is `workflow/SELF_AUDIT.md`'s id, so a tree that ingests both
# merges them on one doc. The skill keeps its NAME (`name:`, its directory, the agents'
# `skills:` lines); its id, and so its unit id, is `skill-self-audit`.
# spec-lessons' id is not `spec-lessons`, `workflow/spec-lessons.md`'s (the same rule).
_UNIT_ID = {"self-audit": "skill-self-audit", "spec-lessons": "skill-spec-lessons"}
# L241's semver: a packaged skill or trigger carries the version of its newest VERSIONS.json row
# (`u.released_version`). Two literal tables (`_SKILL_VERSION`, `_UNIT_VERSION`) pinned them
# and broke at every bump that did not edit the test (bug-654: 0.93.1's brief 2.3.1, bsd-pass
# 4.1.2, dispatch-red-green 2.1.1); the table is the one record of a release's version.
_PRACTICE_SKILLS = ("dispatch-red-green", "mutation-loop")
_PRACTICE_SLOT = {"dispatch-red-green": "dispatch", "mutation-loop": "proof"}
_GATES = [(sid, g[0]) for sid, spec in _SKILLS.items() for g in spec[3]]
_PRELOAD_LIST_MAX = 24_000
# agent-defs (L363): the two new roles' whole `skills:` lines in this repo, in D3's order
# (template skills, local skills, `<role>-local`): the composition reaches each core.
# row 1l (bug-456): ch-builder is the one build agent, so the tdd practice skills (D3: practice
# skills first) are its too.
_ROLE_LISTS = {_BU: ["dispatch-red-green", "mutation-loop", "self-audit", "lane-verify",
                     "ch-builder-local"],
               _RU: ["lane-verify", "ch-runner-local"]}


def _skill_file(sid: str) -> Path:
    return u.LAYER_SKILLS[_SKILLS[sid][0]] / sid / "SKILL.md"


def _gate_files(sid: str, anchor: str) -> "list[Path]":
    """The trigger unit(s) of the skill's layer whose `from:` is `<sid>#<anchor>`."""
    base = u.LAYER_TRIGGERS[_SKILLS[sid][0]]
    if not base.is_dir():
        return []
    return [p for p in u.unit_files(base)
            if u.frontmatter(p)[0]["unit"].get("from") == f"{sid}#{anchor}"]


@pytest.mark.parametrize("sid", sorted(_SKILLS))
def test_first_skills_are_units(sid):
    """task-I1.d AC-1 / #skill-units / #preloads: each of the seven skills is a skill unit in
    its layer, within its byte limit, carrying one `SubagentStart` bind `who: agent:<type>` per
    agent that preloads it and none for any other agent; each gate is ONE trigger unit of the
    same layer whose `from:` names the skill's checklist anchor, bound to the tool, `who` and
    `where` of the spec's table, in its mode (brief and lane-verify: `context` with
    `fallback: gate`, L243). Every packaged file carries the `metadata.version` of its newest
    `VERSIONS.json` row (L241, bug-654), and a packaged skill has its generated copy under this
    checkout's `.claude/skills/`."""
    from refmatrix import instructions
    layer, preloaded, limit, gates = _SKILLS[sid]
    path = _skill_file(sid)
    assert path.is_file(), f"skill `{sid}` ({layer}) is not at {path.relative_to(u.REPO)}"
    unit = instructions.load_unit(path)
    want_id = _UNIT_ID.get(sid, sid)
    assert unit.id == want_id and unit.kind == "skill", (
        f"skill `{sid}`: unit/GMD id {unit.id!r}, kind {unit.kind!r}; want {want_id!r}, skill")
    size = path.stat().st_size
    assert size <= limit, f"{sid}: SKILL.md is {size:,} B; the limit is {limit:,} B (#preloads)"
    fm, _ = u.frontmatter(path)
    assert fm.get("name") == sid, f"skill `{sid}`: its `name:` is {fm.get('name')!r}"
    agents = {str(b.get("who"))[len("agent:"):] for b in unit.bind
              if b.get("event") == "SubagentStart" and str(b.get("who", "")).startswith("agent:")}
    assert agents == set(preloaded), (
        f"{sid}: SubagentStart binds name {sorted(agents)}; the preload list is "
        f"{sorted(preloaded)} (#skill-units)")
    if layer in ("T", "P"):
        want_v = u.released_version(path.relative_to(u.TEMPLATES).as_posix())
        assert str((fm.get("metadata") or {}).get("version")) == want_v, (
            f"{sid}: a packaged skill carries metadata.version: {want_v} (L241): "
            f"{fm.get('metadata')}")
        copy = u.CHECKOUT_CLAUDE / "skills" / sid / "SKILL.md"
        assert copy.is_file(), f"{sid}: no generated copy at {copy.relative_to(u.REPO)}"
    for anchor, tool, who, where, mode, fallback in gates:
        files = _gate_files(sid, anchor)
        assert len(files) == 1, (
            f"{sid}#{anchor}: expected one gate unit in {u.LAYER_TRIGGERS[layer]} whose `from:` "
            f"is `{sid}#{anchor}`; found {[str(f) for f in files]}")
        gate = instructions.load_unit(files[0])
        assert gate.kind == "inject", (sid, anchor, gate.kind)
        assert instructions.section(unit.body, anchor), f"{sid} has no `{{#{anchor}}}` section"
        # `tool` is one tool or a set (L329 (1)): every bind names tools of the set, and every
        # tool of the set is reached by some bind.
        tools = (tool,) if isinstance(tool, str) else tuple(tool)
        for t in tools:
            assert any(re.fullmatch(str(b.get("tool")), t) for b in gate.bind), (
                f"{gate.id}: no bind reaches the tool {t} ({sid}#{anchor} binds {tools})")
        for i, b in enumerate(gate.bind):
            where_b = f"{gate.id} bind[{i}]"
            assert b.get("event") == "PreToolUse", (where_b, b)
            assert any(re.fullmatch(str(b.get("tool")), t) for t in tools), (
                where_b, "tool", b.get("tool"), tools)
            assert b.get("who", "any") == who, (where_b, "who", b.get("who", "any"), who)
            if where is not None:
                assert b.get("where") == where, (where_b, "where", b.get("where"), where)
            assert b.get("mode") == mode, (where_b, "mode", b.get("mode"), mode)
            assert b.get("fallback") == fallback, (where_b, "fallback", b.get("fallback"), fallback)
        if layer in ("T", "P"):
            gfm, _ = u.frontmatter(files[0])
            want_v = u.released_version(files[0].relative_to(u.TEMPLATES).as_posix())
            assert str((gfm.get("metadata") or {}).get("version")) == want_v, (
                f"{gate.id}: a packaged trigger carries metadata.version: {want_v} (L241)")


_TDD_SLOTS = {"stance": "stance.md",
              "test-run": ["test-output-to-file", "no-skipped-groups"],
              "test-authoring": "none: H1.d (the test-discipline rule and its guard)",
              "dispatch": ["dispatch-red-green", "dispatch-red-green-gate"],
              "proof": ["mutation-loop", "mutation-loop-gate", "commit-before-mutation"],
              "completion": ["seen-failing"]}    # never-red retired (process v2)


def test_practice_tdd_names_its_slots():
    """task-I1.d #skills / ADR-0007 #practice-slots: the practice manifest (`practice.md`, id
    `practice-tdd`, one anchor per unit, L241's version) fills the `dispatch` slot with
    dispatch-red-green and the `proof` slot with mutation-loop."""
    p = u.PRACTICE_TDD / "practice.md"
    assert p.is_file(), f"no practice manifest at {p.relative_to(u.REPO)}"
    fm, body = u.frontmatter(p)
    assert fm.get("id") == "practice-tdd", fm.get("id")
    assert re.fullmatch(r"\d+\.\d+\.\d+", str((fm.get("metadata") or {}).get("version"))), (
        fm.get("metadata"))
    # task-H1.c3 AC-31 (bsd-h1c3-early S4): D9's example, tdd's real slot map
    assert (fm.get("practice") or {}).get("slots") == _TDD_SLOTS, (
        f"AC-31: practice.md's slot map is not D9's: {(fm.get('practice') or {}).get('slots')}")
    for sid, slot in _PRACTICE_SLOT.items():
        assert "{#" + sid + "}" in body, f"practice.md has no anchor for its unit `{sid}`"
        lines = [ln for ln in body.splitlines() if sid in ln and re.search(rf"\b{slot}\b", ln)]
        assert lines, f"practice.md does not put `{sid}` in its `{slot}` slot on one line"


# L362 as the brief skill states it: the agent type and effort by role, one checklist item.
# L362 in this repo's agent table (`.claude/PROJECT_PROFILE.md` `#agents`), as L379 (2026-11-30)
# amends it: a `src/` change has a RED agent (ch-test-engineer) and a separate GREEN agent
# (ch-implementer), each at xhigh; ch-builder keeps text and test-only work at high. The packaged
# brief skill is project-neutral (agent-defs fold): its item points at "the project's agent table".
# L389, L390: ch-architect runs on Opus 5.5 at xhigh.
# L392: one build agent type; ch-builder is RED and GREEN as two instances, and the table names
# no ch-test-engineer or ch-implementer line.
_EFFORT_BY_ROLE = (("ch-bsd", ("xhigh",)), ("ch-builder", ("two instances", "high")),
                   ("ch-architect", ("Opus", "xhigh")), ("ch-runner", ("medium",)),
                   ("lookup", ("low", "medium")), ("general-purpose", ("Never",)))
_RETIRED_ROLES = ("ch-test-engineer", "ch-implementer")
_BRIEF_ITEM_WORDS = ("effort by role", "the project's agent table", "general-purpose")


def effort_line_problems(brief: str, profile: str) -> "list[str]":
    """What L362 lacks: in the brief skill's `#checklist`, ONE item naming the agent type and
    effort by role that points at the project's agent table; in the profile's `#agents`
    section, each role with its effort words, and never general-purpose."""
    from refmatrix import instructions
    items = re.split(r"\n(?=\d+\. )", instructions.section(brief, "checklist") or "")
    hits = [" ".join(i.split()) for i in items if "effort by role" in i]
    if len(hits) != 1:
        return [f"{len(hits)} checklist item(s) name the effort by role; want one"]
    out = [f"the brief's effort item does not say {w!r}" for w in _BRIEF_ITEM_WORDS
           if w not in hits[0]]
    table = instructions.section(profile, "agents")
    if table is None:
        return out + ["the project profile has no {#agents} section"]
    clauses = re.split(r";|\.\s|\n", table)
    return out + [f"the agent table does not give {role} {words}"
                  for role, words in _EFFORT_BY_ROLE
                  if not any(role in c and all(w in c for w in words) for c in clauses)] + [
        f"the agent table still names {role} (L392: one build agent type)"
        for role in _RETIRED_ROLES if f"`{role}`" in table]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("plant", [None, "drop-runner", "drop-item", "drop-pointer",
                                   "retired-role"])
def test_brief_checklist_names_effort_by_role(plant):
    """agent-defs (L362, L363; the fold): the brief skill's checklist names the agent type and
    effort by role, from the project's agent table, so the lead's gate at the first Agent call
    carries it; this repo's table (PROJECT_PROFILE `#agents`) gives ch-bsd xhigh, ch-builder
    high as the one build agent (RED and GREEN as two instances, L392; no ch-test-engineer or
    ch-implementer line), ch-architect on Opus 5.5 at xhigh (L389, L390), ch-runner medium,
    lookups low to medium, never general-purpose. The plants must fail."""
    brief = _skill_file("brief").read_text(encoding="utf-8")
    profile = (u.REPO / ".claude" / "PROJECT_PROFILE.md").read_text(encoding="utf-8")
    if plant == "drop-runner":
        profile = re.sub(r"`ch-runner`[^\n;]*medium", "`ch-runner`", profile)
    elif plant == "drop-item":
        brief = brief.replace("effort by role", "effort")
    elif plant == "drop-pointer":
        brief = brief.replace("the project's agent table", "the table")
    elif plant == "retired-role":
        profile = profile.replace("- `ch-runner`", "- `ch-implementer` (GREEN): effort `high`.\n- `ch-runner`")
    problems = effort_line_problems(brief, profile)
    assert bool(problems) is (plant is not None), problems


# process-v2 #spec-feedback step 3 (feed): the `spec-lessons` skill carries
# `workflow/spec-lessons.md`'s `#general` as it stands, so the architect's preload is the curated
# text; the task-spec template ends by sending the author to the lessons for its subjects.
_SPEC_TEMPLATE_LAST = "check the lessons for your subjects"


def spec_lessons_problems(skill: str, lessons: str, template: str) -> "list[str]":
    """What step 3 lacks: the skill's `#general` differs from the lessons file's (whitespace
    aside), a subject section the plan names is missing, or the template's last line does not
    send the author to the lessons."""
    from refmatrix import instructions
    out = []
    want = instructions.section(lessons, "general")
    got = instructions.section(skill, "general")
    if want is None or got is None:
        return [f"#general missing in the {'lessons file' if want is None else 'skill'}"]
    if " ".join(want.split()) != " ".join(got.split()):
        out.append("the skill's #general is not the lessons file's #general")
    for area in ("memory", "instructions", "store-daemon", "cli", "lanes-tests", "retrieval"):
        if "{#subject-" + area + "}" not in lessons:
            out.append(f"the lessons file has no #subject-{area}")
    last = [ln for ln in template.splitlines() if ln.strip()][-1:]
    if not last or _SPEC_TEMPLATE_LAST not in last[0].lower():
        out.append(f"the task-spec template does not end with {_SPEC_TEMPLATE_LAST!r}")
    return out


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("plant", [None, "edited-general", "no-subject", "template-line"])
def test_spec_lessons_feed_the_architect(plant):
    """process-v2 #spec-feedback (L386): `workflow/spec-lessons.md` keeps `#general` and one
    `#subject-<area>` per code area; the `spec-lessons` skill (preloaded by ch-architect,
    `_SKILLS`) carries its `#general` unchanged; `workflow/templates/task-spec.md` ends with
    "check the lessons for your subjects". The plants must fail. HEAD: no lessons file."""
    lessons = (u.REPO / "workflow" / "spec-lessons.md").read_text(encoding="utf-8")
    skill = _skill_file("spec-lessons").read_text(encoding="utf-8")
    template = (u.REPO / "workflow" / "templates" / "task-spec.md").read_text(encoding="utf-8")
    if plant == "edited-general":
        skill = skill.replace("smallest mechanism", "biggest mechanism")
    elif plant == "no-subject":
        lessons = lessons.replace("{#subject-retrieval}", "{#subject-other}")
    elif plant == "template-line":
        template += "\nA closing remark.\n"
    problems = spec_lessons_problems(skill, lessons, template)
    assert bool(problems) is (plant is not None), problems


_GMD_ID_RE = re.compile(r"^id:\s*['\"]?([^'\"\s]+)", re.M)


def _repo_gmd_ids() -> "dict[str, list[str]]":
    """{GMD id: [file]} of this repository's GMD docs outside the package (`docs/`,
    `workflow/`, the top-level and `.claude/` markdown), read from each frontmatter."""
    out: "dict[str, list[str]]" = {}
    files = [*u.REPO.glob("*.md"), *(u.REPO / ".claude").glob("*.md"),
             *(u.REPO / "docs").rglob("*.md"), *(u.REPO / "workflow").rglob("*.md")]
    for p in files:
        try:
            head = p.read_text(encoding="utf-8", errors="replace")[:2000]
        except OSError:
            continue
        if not head.startswith("---\n") or 'gmd: "0.1"' not in head.split("\n---", 1)[0]:
            continue
        m = _GMD_ID_RE.search(head.split("\n---", 1)[0])
        if m:
            out.setdefault(m.group(1), []).append(str(p.relative_to(u.REPO)))
    return out


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("planted", [False, True], ids=["packaged-skills", "planted-collision"])
def test_packaged_skill_ids_do_not_collide(planted):
    """L303 (3): no packaged skill's GMD id is the id of another GMD doc of this repository
    (the packaged self-audit skill and `workflow/SELF_AUDIT.md` were both `self-audit`): a tree
    that ingests both would merge them on one doc node. The planted case adds a skill whose id
    is SELF_AUDIT.md's and must be reported."""
    from refmatrix import instructions
    repo_ids = _repo_gmd_ids()
    assert "self-audit" in repo_ids, f"fixture: workflow/SELF_AUDIT.md's id not found"
    ids = {x.id: x.where for x in instructions.load_layers(u.REPO).units
           if x.kind == "skill" and x.layer == "packaged"}
    if planted:
        ids = {"self-audit": "planted/skills/self-audit/SKILL.md"}
    hits = sorted(f"{sid} ({where}) = {repo_ids[sid]}" for sid, where in ids.items()
                  if sid in repo_ids)
    if planted:
        assert hits and hits[0].startswith("self-audit "), "the guard cannot fail"
        return
    assert ids, "the package ships no skill"
    assert not hits, f"a packaged skill's GMD id collides with a repo doc: {hits}"


# ---- AC-11: the preload lists and the skills agree -------------------------------------------

def preload_problems(tree: Path) -> "list[str]":
    """Every mismatch between `tree`'s preload lists and its skills (task-I1.d AC-11, M2), all
    of them, not only the first. Each skill unit's `SubagentStart` binds name exactly the agent
    files whose `skills:` list holds it; a skill added to one side only is a problem.

    L336: a composed tree (`--roster all`) also holds the `<role>-local` overlay skills D4
    renders, with no `unit:` map and so no binds. A skill whose SKILL.md frontmatter carries
    `compose.OVERLAY_KEY` is such a skill: it leaves the bind equality, and instead exactly one
    agent lists it, the one whose `.local.md` its key names, and that `.local.md` exists. A
    `<role>-local` without the key (hand-written) stays in the bind equality.

    L392: in a composed tree only rostered agents have files, so a bind (and the spec's preload
    list) is compared over the roster: this checkout rosters no ch-test-engineer or
    ch-implementer (row 1l retired both from the packaged set as well)."""
    from refmatrix import compose, instructions
    tree = Path(tree)
    comp = compose.load(tree)
    rostered = set(comp.agents) if comp is not None else None

    def _on(names: "set[str]") -> "set[str]":
        return set(names) if rostered is None else set(names) & rostered
    layers = instructions.load_layers(tree)
    out = [str(e) for e in layers.errors]
    # Keyed by the skill's NAME (its directory): an agent's `skills:` line names that, and the
    # unit id may differ from it (L303 (3): `skill-self-audit`).
    skills = {Path(x.where).parent.name: x for x in layers.units if x.kind == "skill"}
    binds = {sid: {str(b["who"])[len("agent:"):] for b in x.bind
                   if b.get("event") == "SubagentStart"
                   and str(b.get("who", "")).startswith("agent:")}
             for sid, x in skills.items()}
    lists = {name: u.agent_skills(p) for name, p in u.agent_files(tree / ".claude").items()}
    by_skill: "dict[str, set]" = {}
    for agent, names in lists.items():
        for s in names:
            by_skill.setdefault(s, set()).add(agent)
    overlays: "dict[str, str]" = {}
    sdir = tree / ".claude" / "skills"
    for f in sorted(sdir.glob("*/SKILL.md")) if sdir.is_dir() else []:
        fm, _ = u.frontmatter(f)
        if compose.OVERLAY_KEY in fm:
            overlays[f.parent.name] = str(fm[compose.OVERLAY_KEY])
    for sid, src in sorted(overlays.items()):
        role = Path(src).name[:-len(".local.md")] if src.endswith(".local.md") else None
        listed = sorted(by_skill.get(sid, set()))
        if role is None or listed != [role]:
            out.append(f"`{sid}`: an overlay skill ({compose.OVERLAY_KEY}: {src}) listed by "
                       f"{listed}; want exactly [{role}]")
        if not (tree / src).is_file():
            out.append(f"`{sid}`: its overlay {src} does not exist")
    for sid in sorted((set(binds) | set(by_skill)) - set(overlays)):
        if _on(binds.get(sid, set())) != by_skill.get(sid, set()):
            out.append(f"`{sid}`: its SubagentStart binds name {sorted(_on(binds.get(sid, set())))}, "
                       f"the agent files listing it are {sorted(by_skill.get(sid, set()))}")
    for sid, (_l, preloaded, _lim, _g) in sorted(_SKILLS.items()):
        if by_skill.get(sid, set()) != _on(set(preloaded)):
            out.append(f"`{sid}` is preloaded in {sorted(by_skill.get(sid, set()))}; the spec's "
                       f"list, over the roster, is {sorted(_on(set(preloaded)))}")
    for agent, want in sorted(_ROLE_LISTS.items()):
        if lists.get(agent) != want:
            out.append(f"{agent}: its skills: line is {lists.get(agent)}; want {want}")
    for agent, names in sorted(lists.items()):
        practice = [i for i, s in enumerate(names) if s in _PRACTICE_SKILLS]
        other = [i for i, s in enumerate(names) if s not in _PRACTICE_SKILLS]
        if practice and other and max(practice) > min(other):
            out.append(f"{agent}: practice skills come first in its skills: line: {names}")
        total = sum(_skill_file(s).stat().st_size for s in names if s in _SKILLS)
        if total >= _PRELOAD_LIST_MAX:
            out.append(f"{agent}: its preloads are {total:,} B ({names})")
    return out


@pytest.fixture(scope="module")
def composed_copy(tmp_path_factory) -> Path:
    """L336: a shared clone of this checkout's sha, composed with `--roster all` by the dev
    `rmx` (this clone's src, the sandbox HOME, never the live store); this checkout's own
    `.claude/` is not touched."""
    import subprocess
    co = tmp_path_factory.mktemp("composed") / "co"
    r = subprocess.run(["git", "clone", "-q", "--shared", str(u.REPO), str(co)],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    (co / ".refmatrix").mkdir()
    r = h.run_rmx(["install-hooks", "--no-git", "--no-briefing", "--no-agent-env",
                   "--no-search", "--apply", "--force", "--roster", "all"],
                  root=co / ".refmatrix", cwd=co, timeout=300)
    assert r.returncode == 0, f"the copy did not compose:\n{r.stdout}\n{r.stderr}"
    overlays = sorted((co / ".claude" / "skills").glob("*-local/SKILL.md"))
    assert overlays, "fixture: the composed copy has no overlay skill; the case proves nothing"
    return co


@pytest.mark.parametrize("tree", ["checkout", "composed"])
def test_preload_lists_match_skill_binds(tree, request):
    """task-I1.d AC-11 (M2), on this checkout and (L336) on a composed copy of it: each skill
    unit's `SubagentStart` binds name exactly the agent files whose `skills:` list holds it; a
    generated `<role>-local` overlay skill is listed by its own agent only. The four lists are
    the spec's (#skills), practice skills first (#preloads), and the largest stays under
    24,000 B. A forked agent has no file and so no list (P11)."""
    root = u.REPO if tree == "checkout" else request.getfixturevalue("composed_copy")
    problems = preload_problems(root)
    assert not problems, "\n".join(problems)


def _plant_preloads(claude: Path, plant: str) -> None:
    import re as _re
    agents = claude / "agents"

    def add_to_list(agent: str, name: str) -> None:
        f = agents / f"{agent}.md"
        lines = f.read_text(encoding="utf-8").splitlines(keepends=True)
        at = next((i for i, ln in enumerate(lines) if ln.startswith("skills:")), None)
        if at is None:
            lines.insert(lines.index("---\n", 1), f"skills: [{name}]\n")
        else:
            lines[at] = _re.sub(r"\]\s*$", f", {name}]\n", lines[at].rstrip("\n") + "\n")
        f.write_text("".join(lines), encoding="utf-8")
    if plant == "overlay-listed-twice":
        add_to_list("ch-architect", "ch-bsd-local")
    elif plant == "overlay-local-md-missing":
        (agents / "ch-bsd.local.md").unlink()
    elif plant == "hand-written-local-unbound":
        d = claude / "skills" / "ch-alignment-local"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: ch-alignment-local\ndescription: \"hand\"\n---\n"
                                    "\nHAND-WRITTEN-OVERLAY\n", encoding="utf-8")
        add_to_list("ch-alignment", "ch-alignment-local")
    else:
        raise AssertionError(plant)


_PRELOAD_PLANTS = {
    "overlay-listed-twice": "`ch-bsd-local`: an overlay skill",
    "overlay-local-md-missing": "`ch-bsd-local`: its overlay .claude/agents/ch-bsd.local.md does "
                                "not exist",
    "hand-written-local-unbound": "`ch-alignment-local`: its SubagentStart binds name []",
}


@pytest.mark.parametrize("plant", sorted(_PRELOAD_PLANTS))
def test_preload_guard_fails_on_a_planted_input(plant, composed_copy, tmp_path):
    """L336's must-fail cases, on a copy of the composed copy's `.claude/`: an overlay skill
    also listed by a second agent; its `.local.md` missing; a hand-written `<role>-local` (no
    `generated-from`) listed with no bind. Each is reported; the unplanted copy is clean."""
    tree = tmp_path / "t"
    shutil.copytree(composed_copy / ".claude", tree / ".claude", symlinks=True)
    assert preload_problems(tree) == [], "the unplanted composed copy is not clean"
    _plant_preloads(tree / ".claude", plant)
    problems = preload_problems(tree)
    assert any(_PRELOAD_PLANTS[plant] in p for p in problems), problems


# ---- AC-1, AC-5, AC-10: the gates, through the generated dispatcher command ------------------
#
# Each case is a real envelope fired through every dispatcher entry the render has, in a sandbox
# project holding the packaged layer (the clone's package) and this checkout's local units. A
# case names the gates it expects, in order, as `<skill>#<anchor>`; `()` expects none of the
# seven skills' gates (another unit, I1.c's denies, may still answer the call). At base no unit
# exists, the render has no PreToolUse entry, and every expected gate is "not gated".

_LABEL_RE = re.compile(r"\[rmx [^:\]]+: ([^\]]+)\]")
_DEPLOY_PULL = "git -C ~/refmatrix pull --ff-only origin master"
_TEST_RUN = (".venv-eval/bin/python -m pytest tests/test_hooks.py -q -p no:cacheprovider 2>&1 "
             "| tee workflow/review-output/pytest-hooks.log")
# L329 (1): the 0.87.0 bump, verbatim from the transcript (i1d-r1-B1).
_VERSION_SED = ("sed -i '' 's/^version = \"0.86.0\"/version = \"0.87.0\"/' pyproject.toml && "
                "sed -i '' 's/^__version__ = \"0.86.0\"/__version__ = \"0.87.0\"/' "
                "src/refmatrix/__init__.py")


def _deploy_abs_home() -> str:
    """The absolute-home spelling of the deploy tree, as deploy-from-master names it (its
    `where: path:/…/refmatrix` bind), so no user name is written into this file."""
    fm, _ = u.frontmatter(u.CHECKOUT_CLAUDE / "triggers" / "deploy-from-master.md")
    abs_ = [b["where"][len("path:"):] for b in fm["unit"]["bind"]
            if str(b.get("where", "")).startswith("path:/")]
    assert abs_, "fixture: deploy-from-master names no absolute deploy path"
    return abs_[0]


_DEPLOY_ABS = _deploy_abs_home()
_LANE_RUN = ("scripts/lane-local.sh /Volumes/littlebig/refmatrix-x 0123abcd i1d-x "
             "tests/test_hooks.py")


def _gate_case(case: str, proj: Path, session: str, tmp_path: Path) -> "tuple[dict, tuple]":
    """(envelope, expected gates in order) of one case."""
    sub = dict(u.SUBAGENT)
    nostore = tmp_path / "nostore"
    if case in ("version-main-nostore",):
        nostore.mkdir()
        u.no_store_above(nostore)
    ver = ('version = "26.3.0"', 'version = "26.4.0"')
    table = {
        # release-deploy #checklist-release: an Edit of the version line, main, store tree
        "version-main-store": (lambda: u.edit_env(proj, session, proj / "pyproject.toml", *ver),
                               ("release-deploy#checklist-release",)),
        "version-main-nostore": (lambda: u.edit_env(proj, session, nostore / "pyproject.toml",
                                                    *ver, cwd=nostore), ()),
        "pyproject-other-line": (lambda: u.edit_env(proj, session, proj / "pyproject.toml",
                                                    'name = "a"', 'name = "b"'), ()),
        # release-deploy #checklist-deploy: the deploy tree's pull, main only
        "deploy-pull-main": (lambda: u.bash_env(proj, session, _DEPLOY_PULL),
                             ("release-deploy#checklist-deploy",)),
        "deploy-pull-subagent": (lambda: u.bash_env(proj, session, _DEPLOY_PULL, **sub), ()),
        "deploy-status": (lambda: u.bash_env(proj, session, "git -C ~/refmatrix status --short"),
                          ()),
        # L329 (4) M1: the deploy pull in every spelling deploy-from-master covers: the
        # absolute home path, and a `cd` into the deploy tree earlier in the line.
        "deploy-pull-abs-home": (lambda: u.bash_env(
            proj, session, f"git -C {_DEPLOY_ABS} pull --ff-only origin master"),
            ("release-deploy#checklist-deploy",)),
        "deploy-pull-cd": (lambda: u.bash_env(
            proj, session, "cd ~/refmatrix && git pull --ff-only origin master"),
            ("release-deploy#checklist-deploy",)),
        # L329 (1) B1: the version bump as the lead types it (every bump on record is a Bash
        # `sed -i`), and MultiEdit / Write of the version line: the release checklist, and NOT
        # mutation-loop's (its `unless` excludes a version-line edit of the two files).
        "version-sed-main-store": (lambda: u.bash_env(proj, session, _VERSION_SED),
                                   ("release-deploy#checklist-release",)),
        "version-multiedit-main-store": (lambda: u.tool_env(
            proj, session, "PreToolUse", "MultiEdit",
            {"file_path": str(proj / "pyproject.toml"),
             "edits": [{"old_string": ver[0], "new_string": ver[1]}]}),
            ("release-deploy#checklist-release",)),
        "version-write-main-store": (lambda: u.tool_env(
            proj, session, "PreToolUse", "Write",
            {"file_path": str(proj / "pyproject.toml"),
             "content": '[project]\nname = "refmatrix"\n' + ver[1] + "\n"}),
            ("release-deploy#checklist-release",)),
        "version-sed-subagent": (lambda: u.bash_env(proj, session, _VERSION_SED, **sub), ()),
        "sed-unrelated-file": (lambda: u.bash_env(
            proj, session, "sed -i '' 's/^version = \"1\"/version = \"2\"/' docs/notes.md"),
            ("mutation-loop#checklist",)),
        # lane-verify #checklist: a test run or a lane script, main only (context → gate, L243)
        "test-run-main": (lambda: u.bash_env(proj, session, _TEST_RUN), ("lane-verify#checklist",)),
        "lane-script-main": (lambda: u.bash_env(proj, session, _LANE_RUN),
                             ("lane-verify#checklist",)),
        "test-run-subagent": (lambda: u.bash_env(proj, session, _TEST_RUN, **sub), ()),
        "not-a-test-run": (lambda: u.bash_env(proj, session, "ls tests/ | head -5"), ()),
        # bug-380 P13: the heads are anchored at the call's start (L290 (2)): a lane script or
        # `-m pytest` named as an argument is a read, not a run; a wrapped run still is one
        **{f"lane-arg-{i}": (lambda c=c: u.bash_env(proj, session, c), ()) for i, c in enumerate((
            "sed -n 1,60p scripts/lane-local.sh", "cat scripts/lane-mini.sh",
            "grep -n SLOTS scripts/lane-local.sh", "rg -n -- --deselect scripts/lane-local.sh",
            "git diff scripts/lane-local.sh", "git commit -q -m pytest"))},
        "lane-script-nohup": (lambda: u.bash_env(
            proj, session, "nohup " + _LANE_RUN + " > /dev/null 2>&1 &"), ("lane-verify#checklist",)),
        "lane-script-bash": (lambda: u.bash_env(proj, session, "bash " + _LANE_RUN),
                             ("lane-verify#checklist",)),
        "test-run-lockf": (lambda: u.bash_env(
            proj, session, "/usr/bin/lockf /private/tmp/claude-501/rmx-test-lane.lock " + _TEST_RUN),
            ("lane-verify#checklist",)),
        # bug-384 (e), L347 (2), P15: the gate binds the scripts that run tests (lane-mini.sh,
        # lane-local.sh, ptest.sh) and `-m pytest`; another lane script is a read or an admin
        # step. (d), P14: `env -u NAME` no longer hides the run after it.
        **{f"lane-admin-{i}": (lambda c=c: u.bash_env(proj, session, c), ()) for i, c in enumerate((
            "scripts/lane-status.sh", "scripts/lane-status.sh 2>&1 | head -5",
            "scripts/lane-gmd-sync.sh", "bash scripts/lane-slot-add.sh rmxtest8"))},
        "ptest-run": (lambda: u.bash_env(proj, session, "scripts/ptest.sh --files tests/test_hooks.py"),
                      ("lane-verify#checklist",)),
        "test-run-env-u": (lambda: u.bash_env(proj, session, "env -u REFMATRIX_ROOT " + _TEST_RUN),
                           ("lane-verify#checklist",)),
        # brief #checklist, then dispatch-red-green #lead (packed after it); bsd-pass for ch-bsd
        "agent-fg": (lambda: u.agent_env(proj, session, "ch-implementer", form="fg"),
                     ("brief#checklist", "dispatch-red-green#lead")),
        "agent-bg": (lambda: u.agent_env(proj, session, "ch-test-engineer", form="bg"),
                     ("brief#checklist", "dispatch-red-green#lead")),
        "agent-fork": (lambda: u.agent_env(proj, session, "ch-implementer", form="fork"),
                       ("brief#checklist", "dispatch-red-green#lead")),
        "agent-ch-bsd": (lambda: u.agent_env(proj, session, "ch-bsd"),
                         ("brief#checklist", "dispatch-red-green#lead", "bsd-pass#checklist-lead")),
        "agent-namespaced-ch-bsd": (lambda: u.agent_env(proj, session, "refmatrix:ch-bsd"),
                                    ("brief#checklist", "dispatch-red-green#lead",
                                     "bsd-pass#checklist-lead")),
        "agent-from-subagent": (lambda: u.agent_env(proj, session, "ch-implementer", **sub), ()),
        # mutation-loop #checklist: an in-place edit of a file outside the test paths, any context
        "sed-i-main": (lambda: u.bash_env(proj, session,
                                          "sed -i '' 's/A/B/' src/refmatrix/hooks.py"),
                       ("mutation-loop#checklist",)),
        "perl-pi-subagent": (lambda: u.bash_env(proj, session,
                                                "perl -pi -e 's/A/B/' src/refmatrix/hooks.py",
                                                **sub),
                             ("mutation-loop#checklist",)),
        "sed-i-test-path": (lambda: u.bash_env(proj, session,
                                               "sed -i '' 's/A/B/' tests/test_hooks.py"), ()),
        "sed-n-read": (lambda: u.bash_env(proj, session, "sed -n 1,5p src/refmatrix/hooks.py"),
                       ()),
    }
    build, want = table[case]
    return build(), want


_GATE_CASES = ["version-main-store", "version-main-nostore", "pyproject-other-line",
               "deploy-pull-main", "deploy-pull-subagent", "deploy-status",
               "test-run-main", "lane-script-main", "test-run-subagent", "not-a-test-run",
               "agent-fg", "agent-bg", "agent-fork", "agent-ch-bsd", "agent-namespaced-ch-bsd",
               "agent-from-subagent", "sed-i-main", "perl-pi-subagent", "sed-i-test-path",
               "sed-n-read",
               # L329 (1) B1, (4) M1
               "version-sed-main-store", "version-multiedit-main-store",
               "version-write-main-store", "version-sed-subagent", "sed-unrelated-file",
               "deploy-pull-abs-home", "deploy-pull-cd",
               # bug-380 P13
               *(f"lane-arg-{i}" for i in range(6)), "lane-script-nohup", "lane-script-bash",
               "test-run-lockf",
               # bug-384 (d), (e)
               *(f"lane-admin-{i}" for i in range(4)), "ptest-run", "test-run-env-u"]


def _gate_sandbox() -> "tuple[Path, Path, dict]":
    root, proj = u.sandbox()
    u.install_checkout_local(proj)
    r = u.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {u.out_of(r)[-1500:]}"
    return root, proj, u.dispatch_hooks(proj)


def _compiled_units(proj: Path) -> "dict[str, dict]":
    """The compiled table's entries; {} when `--apply` wrote no table (a project with no unit
    in either layer gets none: the base of this task)."""
    return u.compiled_units(proj) if (proj / u.COMPILED).exists() else {}


def _ours(proj: Path) -> "dict[str, str]":
    """{compiled unit id: `<skill>#<anchor>`} of every compiled gate of the seven skills."""
    out = {}
    for e in _compiled_units(proj).values():
        frm = e.get("from")
        if isinstance(frm, str) and frm.split("#", 1)[0] in _SKILLS:
            out[e["id"]] = frm
    return out


def _labels(out: "dict | None") -> "list[str]":
    if not out:
        return []
    body = str(out.get("permissionDecisionReason") or out.get("additionalContext") or "")
    return _LABEL_RE.findall(body)


# task-I1.v (L284; L243): brief and lane-verify are `context` injects delivered beside the call
# now that CONTEXT_VERIFIED is on; the other five skills' units are gates.
_CONTEXT_FROM = ("brief#checklist", "lane-verify#checklist")


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", _GATE_CASES)
def test_first_skills_gate(case, tmp_path):
    """task-I1.d AC-1 (each `fire` envelope shown not delivered before its skill exists), AC-5
    (the right text reaches the right context, once) and AC-10, under the committed constants
    (task-I1.v, L284: CONTEXT_VERIFIED on, so brief and lane-verify are context injects, not
    gates). A case names the units it expects, in order. The gates among them come first: a
    JSON deny at exit 0 whose reason labels exactly those units, in order, each carrying its
    skill section whole (bsd-pass may be the one pointer line, #risks 4), with a `gated` row.
    The context injects come on the first call the gates let through (deny beats gate beats
    context, D3, and P1b: context is not delivered on a refused call): `additionalContext`
    labelling exactly them, no `permissionDecision`, an `injected` row. Every unit is then
    delivered once: the next call prints nothing of theirs (`suppressed_once`). A case that
    expects nothing gets none of the seven skills' units and no delivery row for them.
    Base (`902d4649`, CONTEXT_VERIFIED off): a test run, a lane script and every Agent call are
    denied with lane-verify's or brief's checklist in the reason instead."""
    from refmatrix import instructions
    from refmatrix.hook_budget import budget
    root, proj, hooks = _gate_sandbox()
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    env_in, want = _gate_case(case, proj, session, tmp_path)
    gates = tuple(w for w in want if w not in _CONTEXT_FROM)
    ctxs = tuple(w for w in want if w in _CONTEXT_FROM)
    ours = _ours(proj)
    by_from = {v: k for k, v in ours.items()}
    res = u.fire_every_entry(root, hooks, env_in)
    out = u.delivered(res, case)
    got = [ours[x] for x in _labels(out) if x in ours]
    if not want:
        assert got == [], f"{case}: delivered {got}; this call is not one of theirs"
        rows, _ = u.ledger_rows(u.ledger_path(root))
        assert not [r for r in rows if r.get("unit") in ours
                    and r.get("outcome") in ("gated", "injected")], rows
        return
    assert out is not None, (
        f"{case}: nothing delivered (want {list(want)}). Compiled units: "
        f"{sorted(ours.values())}; PreToolUse entries: "
        f"{len(u.dispatch_hooks_of(hooks, 'PreToolUse', env_in))}")
    assert stdout_ok(res, budget("instruction_pre")), (case, u.stdout_bytes(res))

    def section_of(frm: str) -> str:
        sid, anchor = frm.split("#", 1)
        text = instructions.section(instructions.load_unit(_skill_file(sid)).body, anchor)
        assert _compiled_units(proj)[by_from[frm]]["text"] == text, (
            f"{by_from[frm]}: its compiled text is not {sid}'s `#{anchor}` section")
        return text

    if gates:
        assert out.get("permissionDecision") == "deny", (case, out)
        assert got == list(gates), f"{case}: the reason labels {got}; want {list(gates)} in order"
        reason = str(out.get("permissionDecisionReason"))
        if "release-deploy#checklist-release" in gates:
            assert "OPEN.md" in reason and "bsd-tally.py" in reason, (
                f"{case}: the release checklist (step 1b: the OPEN walk, the tally) did not "
                "arrive")
        for frm in gates:
            uid = by_from[frm]
            outcomes = u.ledger_outcomes(root, uid)
            if section_of(frm) in reason:
                assert outcomes == ["gated"], (uid, outcomes)
            else:
                assert frm == "bsd-pass#checklist-lead" and frm == gates[-1], (
                    f"{case}: {frm}'s section is not whole in the reason; only the lowest-"
                    f"priority third Agent gate may become a pointer line (#risks 4):\n"
                    f"{reason[:1500]}")
                assert outcomes == ["dropped_bytes"], (uid, outcomes)
        for frm in ctxs:
            assert u.ledger_outcomes(root, by_from[frm]) == [], (
                f"{case}: {frm} was decided on a call its gates refused")
        res = u.fire_every_entry(root, hooks, env_in)
        out = u.delivered(res, case + " (retry)")
        got = [ours[x] for x in _labels(out) if x in ours]
        for frm in gates:
            outcomes = u.ledger_outcomes(root, by_from[frm])
            if outcomes[0] == "gated":
                assert outcomes == ["gated", "suppressed_once"], (frm, outcomes)
    if ctxs:
        assert out is not None and "permissionDecision" not in out, (
            f"{case}: the context injects {list(ctxs)} did not come beside an allowed call: "
            f"{out}")
        assert got == list(ctxs), f"{case}: the context labels {got}; want {list(ctxs)}"
        assert stdout_ok(res, budget("instruction_pre")), (case, u.stdout_bytes(res))
        body = str(out.get("additionalContext"))
        for frm in ctxs:
            assert section_of(frm) in body, f"{case}: {frm}'s section is not whole in the context"
            assert u.ledger_outcomes(root, by_from[frm]) == ["injected"], (
                frm, u.ledger_outcomes(root, by_from[frm]))
    again = u.delivered(u.fire_every_entry(root, hooks, env_in), case + " (again)")
    left = [ours[x] for x in _labels(again) if x in ours]
    assert left == [], f"{case}: delivered twice: {left}"
    for frm in ctxs:
        assert u.ledger_outcomes(root, by_from[frm]) == ["injected", "suppressed_once"], (
            frm, u.ledger_outcomes(root, by_from[frm]))


def stdout_ok(results, cap: int) -> bool:
    """Each dispatcher entry's stdout within the channel (D6)."""
    return all(len(r.stdout.strip()) <= cap for r in results)


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("probe", ["committed", "probe-off"])
@pytest.mark.parametrize("sid", ["brief", "lane-verify"])
def test_context_skills_take_their_fallback(sid, probe, tmp_path):
    """task-I1.d AC-10 / L243: brief and lane-verify compile as `mode: context` with
    `fallback: gate`. `committed` (task-I1.v, L284: P1b held, CONTEXT_VERIFIED on): the first
    envelope is allowed with the checklist beside it (`additionalContext`, no
    `permissionDecision`). `probe-off`: a release with the probes off (`u.probe_off_apply`, a
    copy of this package whose two literals are off, compiling, rendering and deciding) takes
    the declared fallback: the first envelope is denied with the checklist and the retry
    passes. The code keeps the fallback route, so its case stays.
    Base (`902d4649`, CONTEXT_VERIFIED off): `committed` is denied with the checklist."""
    root, proj = u.sandbox()
    # L351: the probe-off release compiles this checkout's local asks as the denies it could ship
    u.install_checkout_local(proj, probes_off=probe == "probe-off")
    if probe == "committed":
        r = u.apply(root)
        assert r.returncode == 0, f"fixture: --apply failed: {u.out_of(r)[-1500:]}"
        hooks, env = u.dispatch_hooks(proj), None
    else:
        extra, hooks = u.probe_off_apply(root)
        env = h.rmx_env(root, **extra)
    hits = [e for e in _compiled_units(proj).values() if e.get("from") == f"{sid}#checklist"]
    assert len(hits) == 1, f"no compiled unit from `{sid}#checklist`: {sorted(_ours(proj).values())}"
    entry = hits[0]
    assert [(b.get("mode"), b.get("fallback")) for b in entry["bind"]] == [
        ("context", "gate")] * len(entry["bind"]), entry["bind"]
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    env_in = (u.agent_env(proj, session, "ch-implementer") if sid == "brief"
              else u.bash_env(proj, session, _TEST_RUN))
    out = u.delivered(u.fire_every_entry(root, hooks, env_in, env=env), sid)
    first = entry["text"].strip().splitlines()[0]
    if probe == "probe-off":
        assert out and out.get("permissionDecision") == "deny", (sid, out)
        assert first in str(out.get("permissionDecisionReason")), (sid, out)
        again = u.delivered(u.fire_every_entry(root, hooks, env_in, env=env), sid + " (retry)")
        assert again is None or entry["id"] not in _labels(again), (sid, again)
        return
    if sid == "brief":
        # the Agent call also meets dispatch-red-green's gate (deny beats context, D3): the
        # checklist comes beside the retry the gate lets through
        assert out and out.get("permissionDecision") == "deny", (sid, out)
        assert entry["id"] not in _labels(out), (sid, out)
        out = u.delivered(u.fire_every_entry(root, hooks, env_in), sid + " (retry)")
    assert out and "permissionDecision" not in out, (sid, out)
    assert first in str(out.get("additionalContext")), (sid, out)
    assert u.ledger_outcomes(root, entry["id"]) == ["injected"], u.ledger_outcomes(
        root, entry["id"])
    # bug-367: the text arrives beside a call that already ran (P1b), so it may not tell the
    # model to run it again; the gate's retry is conditional ("If this call was held").
    assert not re.search(r"(?mi)^\s*then retry the call", entry["text"]), (
        f"{sid}: a context checklist tells the model to retry a call that already ran")


_VERSION_CASES = {"main-store": ("release-deploy#checklist-release", None),
                  "subagent-store": (None, "version-edit"),
                  "main-nostore": (None, "version-edit"),
                  # L329 (1): AC-5 holds for the Bash form too
                  "subagent-sed-store": (None, "version-edit")}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", sorted(_VERSION_CASES))
def test_version_edit_reaches_one_context(case, tmp_path):
    """task-I1.d AC-5's first clause: the version edit from the main session in the store tree
    → gated with release-deploy#checklist-release; from a subagent (or in a tree with no
    store) → I1.c's `version-edit` (an `ask` in window 1, L351), never both. The gate's once
    entry is not spent on a call the ask answers (no `gated` row)."""
    root, proj, hooks = _gate_sandbox()
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    ver = ('version = "26.3.0"', 'version = "26.4.0"')
    if case == "main-store":
        env_in = u.edit_env(proj, session, proj / "pyproject.toml", *ver)
    elif case == "subagent-store":
        env_in = u.edit_env(proj, session, proj / "pyproject.toml", *ver, **u.SUBAGENT)
    elif case == "subagent-sed-store":
        env_in = u.bash_env(proj, session, _VERSION_SED, **u.SUBAGENT)
    else:
        d = tmp_path / "nostore"
        d.mkdir()
        u.no_store_above(d)
        env_in = u.edit_env(proj, session, d / "pyproject.toml", *ver, cwd=d)
    gate, deny = _VERSION_CASES[case]
    ours = _ours(proj)
    out = u.delivered(u.fire_every_entry(root, hooks, env_in), case)
    # L351: the gate is still a deny; I1.c's `version-edit` is an `ask` in window 1 (ask beats
    # gate as deny did, so the gate still does not ride along)
    decision = "deny" if gate else "ask"
    assert out is not None and out.get("permissionDecision") == decision, (
        f"{case}: no {decision} at all (want {gate or deny}): {out}")
    labels = _labels(out)
    gated = [ours[x] for x in labels if x in ours]
    if gate:
        assert gated == [gate], (case, labels)
        assert "version-edit" not in labels, f"{case}: both the gate and the deny: {labels}"
    else:
        assert deny in labels, f"{case}: I1.c's `{deny}` deny is not the answer: {labels}"
        assert gated == [], f"{case}: the release gate rode along with the deny: {labels}"
        rows, _ = u.ledger_rows(u.ledger_path(root))
        assert not [r for r in rows if r.get("unit") in ours and r.get("outcome") == "gated"], rows


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("subagent_type", ["ch-bsd", "refmatrix:ch-bsd", "ch-bsd-helper"])
def test_bsd_pass_gates_both_spellings(subagent_type):
    """task-I1.d #risks 3: an Agent call for ch-bsd, by its bare or its namespaced name (P10:
    `<plugin>:<name>`), carries bsd-pass#checklist-lead among its gates; a near name does not.
    Membership only: the order is test_first_skills_gate's."""
    root, proj, hooks = _gate_sandbox()
    env_in = u.agent_env(proj, f"i1d-{uuid.uuid4().hex[:12]}", subagent_type)
    ours = _ours(proj)
    out = u.delivered(u.fire_every_entry(root, hooks, env_in), subagent_type)
    got = {ours[x] for x in _labels(out) if x in ours}
    if subagent_type == "ch-bsd-helper":
        assert "bsd-pass#checklist-lead" not in got, (subagent_type, got)
    else:
        assert "bsd-pass#checklist-lead" in got, (
            f"{subagent_type}: bsd-pass#checklist-lead is not among the gates {sorted(got)}")


def test_agent_gates_rank_brief_first():
    """task-I1.d AC-5 / #risks 4: the three Agent-tool gates rank brief, then
    dispatch-red-green#lead ("packed after brief"), then bsd-pass#checklist-lead, so the
    dispatcher packs them in that order (D6, by priority) and the one that becomes a pointer
    line when they overflow `instruction_pre` is bsd-pass. Read from the gate units; the
    dispatcher's order is `test_first_skills_gate[agent-*]`."""
    from refmatrix import instructions
    prio = {}
    for sid, anchor in (("brief", "checklist"), ("dispatch-red-green", "lead"),
                        ("bsd-pass", "checklist-lead")):
        files = _gate_files(sid, anchor)
        assert len(files) == 1, f"no gate unit from `{sid}#{anchor}`"
        prio[sid] = instructions.load_unit(files[0]).priority
    assert prio["brief"] > prio["dispatch-red-green"] > prio["bsd-pass"], prio


@pytest.mark.parametrize("sid,anchor", [g for g in _GATES if g != ("mutation-loop", "checklist")],
                         ids=[f"{s}#{a}" for s, a in _GATES if (s, a) != ("mutation-loop",
                                                                         "checklist")])
def test_gate_fixtures_pin_who_and_where(sid, anchor):
    """task-I1.d #risks 6: each `who` and `where` on a gate has a `pass` envelope that differs
    from a `fire` envelope only there (the agent fields for `who`, the `store:` state for
    `where`), so a gate that drops either fails its own fixtures (AC-1)."""
    files = _gate_files(sid, anchor)
    assert len(files) == 1, f"no gate unit from `{sid}#{anchor}`"
    fm, _ = u.frontmatter(files[0])
    fx = fm["unit"]["fixtures"]
    agent_keys = ("agent_id", "agent_type")

    def strip(f: dict, drop_env=(), drop_state=()) -> str:
        env = {k: v for k, v in (f.get("envelope") or {}).items() if k not in drop_env}
        state = {k: v for k, v in f.items() if k != "envelope" and k not in drop_state}
        return json.dumps([env, state], sort_keys=True)

    _a, _t, who, where, _m, _f = next(g for g in _SKILLS[sid][3] if g[0] == anchor)
    if who != "any":
        fires = {strip(f, agent_keys) for f in fx["fire"]
                 if not (f.get("envelope") or {}).get("agent_id")}
        pairs = [p for p in fx["pass"] if (p.get("envelope") or {}).get("agent_id")
                 and strip(p, agent_keys) in fires]
        assert pairs, f"{files[0].name}: no `pass` envelope that differs from a `fire` only by " \
                      f"its agent fields (who: {who})"
    if where is not None:
        fires = {strip(f, drop_state=("store",)) for f in fx["fire"] if f.get("store") == "present"}
        pairs = [p for p in fx["pass"] if p.get("store") == "absent"
                 and strip(p, drop_state=("store",)) in fires]
        assert pairs, f"{files[0].name}: no `pass` envelope that differs from a `fire` only by " \
                      f"its store state (where: {where})"


# ---- AC-3, AC-4, AC-7: one home per procedure, and the pointers ------------------------------
#
# Guards on stated rules (CLAUDE.md #test-discipline rule 5): each reads the skill file or a
# pointer site, and each has a planted case that must fail.

_SEVERITY_TABLE = (u.FIX / "i1d" / "ch-bsd-severity-table.txt").read_text(
    encoding="utf-8").splitlines()[1:]
_F4_SENTENCE = ("for each BULLSHIT name the self-audit question that should have caught it; the "
                "lead copies it into the row's `question` cell")
# What rule 3 of #checklist-lead must say: L337 (1)(2) (POP row V1) as bsd-pass r4 restates it
# (bsd-pass-r4-text #file-a, approved by the user 2026-11-29: GATE gone, misleading docs fixed
# before the merge).
_L337_ITEM3 = ("only BULLSHIT holds the merge or release",
               "misleading documentation",
               "a bug row with an owner",
               "no further round")


def _holds_table(text: str, rows: "list[str]") -> "list[str]":
    """The rows of `rows` that `text` does not hold verbatim as a line."""
    lines = {ln.rstrip() for ln in text.splitlines()}
    return [r for r in rows if r.rstrip() not in lines]


@pytest.mark.parametrize("planted", [False, True], ids=["bsd-pass", "planted-changed-cell"])
def test_bsd_pass_is_the_one_home(planted):
    """task-I1.d AC-3: bsd-pass holds the severity table (pinned in
    `tests/fixtures/instruction_units/i1d/`, as bsd-pass r4 states it: BULLSHIT, SKETCHY, MEH;
    GATE gone) line for line, F4's sentence ([[task-b1-f4-f7#d3]]) and rule 3 (L337 as r4
    restates it). The planted case changes one cell and must not be found."""
    rows = list(_SEVERITY_TABLE)
    assert len(rows) == 5 and rows[2].startswith("| **BULLSHIT**"), rows
    if planted:
        # the guard over a text that holds the table with one cell changed
        text = "\n".join(rows).replace("a first breach of a project instruction",
                                       "a breach of a project instruction")
        assert _holds_table(text, rows) == [rows[3]], "the guard cannot fail"
        return
    path = _skill_file("bsd-pass")
    assert path.is_file(), f"skill `bsd-pass` is not at {path.relative_to(u.REPO)}"
    text = path.read_text(encoding="utf-8")
    missing = _holds_table(text, rows)
    assert not missing, f"bsd-pass does not hold the severity table unchanged; missing {missing}"
    # L329 (4) M4: the lead copies four cells from the report, not one (Q92, L259).
    from refmatrix import instructions
    lead = instructions.section(instructions.load_unit(path).body, "checklist-lead") or ""
    item5 = re.search(r"(?ms)^5\.\s.*?(?=^\d+\.\s|^\S|\Z)", lead)
    assert item5, f"bsd-pass #checklist-lead has no item 5:\n{lead}"
    gone = [c for c in ("question", "prior", "reach", "class") if f"`{c}`" not in item5.group(0)]
    assert not gone, f"bsd-pass #checklist-lead item 5 does not name the cells {gone}"
    # L337 (1)(2), POP row V1, as bsd-pass r4 restates it: only BULLSHIT holds the merge or
    # release; misleading documentation is fixed before it; the rest is a bug row; no further
    # round after the one confirm.
    item3 = re.search(r"(?ms)^3\.\s.*?(?=^\d+\.\s|^\S|\Z)", lead)
    assert item3, f"bsd-pass #checklist-lead has no item 3:\n{lead}"
    said = " ".join(item3.group(0).split()).lower()
    gone = [s for s in _L337_ITEM3 if s.lower() not in said]
    assert not gone, f"bsd-pass #checklist-lead item 3 does not carry L337's {gone}"
    assert _F4_SENTENCE.lower() in " ".join(text.split()).lower(), (
        "bsd-pass does not carry F4's sentence (the BULLSHIT's self-audit question → the "
        "row's `question` cell)")


# #release-deploy: what each checklist names, by its literal (R163, R036-R039, R045, R196,
# L217, Q57). The summary maps every line to its row (AC-4); this pins that none is dropped.
_RELEASE_ITEMS = {
    "checklist-release": ("pyproject.toml", "__init__.py", "OPEN.md", "CLOSED.md",
                          "bsd-tally.py", "merge-base --is-ancestor"),
    "checklist-deploy": ("git -C ~/refmatrix status --short", "--ff-only",
                         "daemon restart --relaunch", "version -v", "hub relaunch-fleet",
                         "launchctl list", "rmx hub stop", "kickstart", "install-hooks --check",
                         "--apply --force", "/mcp", "FatalException", "daemon.stderr.log"),
}


@pytest.mark.parametrize("anchor", sorted(_RELEASE_ITEMS) + ["planted-dropped-item"])
def test_release_deploy_checklists_carry_their_rows(anchor):
    """task-I1.d AC-4 / #release-deploy: `#checklist-release` carries the bump in both files,
    step 1b (OPEN.md → CLOSED.md by `merge-base --is-ancestor`, bsd-tally's lines);
    `#checklist-deploy` starts from `git -C ~/refmatrix status --short` (Q57 = b) and carries
    the fast-forward, the relaunch and version checks, the stale-hub path, the fleet hooks,
    `/mcp`, and the FatalException read. The planted case drops one item and must fail."""
    from refmatrix import instructions
    if anchor == "planted-dropped-item":
        # the guard over a checklist that names every item but one
        sec = "\n".join(f"1. {i}" for i in _RELEASE_ITEMS["checklist-deploy"]
                        if i != "FatalException")
        assert [i for i in _RELEASE_ITEMS["checklist-deploy"] if i not in sec] == [
            "FatalException"], "the guard cannot fail"
        return
    path = _skill_file("release-deploy")
    assert path.is_file(), f"skill `release-deploy` is not at {path.relative_to(u.REPO)}"
    body = instructions.load_unit(path).body
    sec = instructions.section(body, anchor)
    assert sec, f"release-deploy has no `{{#{anchor}}}` section"
    missing = [i for i in _RELEASE_ITEMS[anchor] if i not in sec]
    assert not missing, f"release-deploy #{anchor} does not name {missing}"
    if anchor == "checklist-deploy":
        assert sec.find("status --short") < sec.find("--ff-only"), (
            "Q57 = b: the deploy checklist names every differing file BEFORE the fast-forward")



# task 24.7 R5, L500 q4 (red-247): the deploy steps of the mod live in the release skill alone.
_MOD_STEPS = {
    "checklist-release": ("modgen --write", "claude plugin tag"),
    "checklist-deploy": ("rmx mod status",),
}


def _mod_steps_missing(sections: "dict[str, str]") -> "dict[str, list[str]]":
    missing = {a: [i for i in items if i not in (sections.get(a) or "")]
               for a, items in _MOD_STEPS.items()}
    rel = sections.get("checklist-release") or ""
    if not any(missing.values()) and rel.find("modgen --write") > rel.find("claude plugin tag"):
        missing["checklist-release"] = ["modgen --write before claude plugin tag"]
    return {a: m for a, m in missing.items() if m}


@pytest.mark.repo_guard("code")
def test_the_release_skill_carries_the_mod_steps():
    """task 24.7 R5, AC-5, L500 q4: `release-deploy` `#checklist-release` renders the mod's
    version files (`python -m refmatrix.modgen --write`) and then tags the release with `claude
    plugin tag` (`rmx--v<version>`, which checks plugin.json against the marketplace entry);
    `#checklist-deploy` reads `rmx mod status` after the relaunch; the skill stays under its
    10,000 B limit. The planted case: a release checklist that tags before it renders fails."""
    from refmatrix import instructions
    planted = {"checklist-release": "1. claude plugin tag\n2. modgen --write\n",
               "checklist-deploy": "1. rmx mod status\n"}
    assert _mod_steps_missing(planted) == {
        "checklist-release": ["modgen --write before claude plugin tag"]}, "the guard cannot fail"
    path = _skill_file("release-deploy")
    body = instructions.load_unit(path).body
    sections = {a: instructions.section(body, a) for a in _MOD_STEPS}
    missing = _mod_steps_missing(sections)
    assert not missing, "".join(f"#{a} does not name {m!r}; "
                                for a, m in sorted(missing.items()))
    size = len(path.read_bytes())
    assert size < 10_000, f"release-deploy is {size:,} B, over its 10,000 B limit"


def _section_by_heading(text: str, heading_starts: str) -> "str | None":
    """The text under the first heading whose title starts with `heading_starts` (a file with
    no anchors, the overlays), to the next heading of the same or a higher level."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m = re.match(r"^(#{1,6})[ \t]+(.*)$", ln)
        if m and m.group(2).startswith(heading_starts):
            out = []
            for nxt in lines[i + 1:]:
                m2 = re.match(r"^(#{1,6})[ \t]", nxt)
                if m2 and len(m2.group(1)) <= len(m.group(1)):
                    break
                out.append(nxt)
            return "\n".join(out)
    return None


# AC-7's pointer sites: (file, how the section is found, the skill it names). `#x`: a GMD anchor
# (a heading's, or a paragraph's: the text from the previous anchor to it); `title:`: a heading
# by its title (the overlays carry no anchors).
_POINTERS = {
    "ch-bsd#severity-levels": (".claude/agents/ch-bsd.md", "#severity-levels", "bsd-pass"),
    "ch-bsd.local#one-pass": (".claude/agents/ch-bsd.local.md", "title:One pass", "bsd-pass"),
    "orchestration#task": ("workflow/ORCHESTRATION.md", "#task", "bsd-pass"),
    "orchestration#release": ("workflow/ORCHESTRATION.md", "#release", "release-deploy"),
    "orchestration#task-verify": ("workflow/ORCHESTRATION.md", "#task-verify", "lane-verify"),
    "orchestration#roles-briefs": ("workflow/ORCHESTRATION.md", "#roles-briefs", "brief"),
    "self-audit#questions": ("workflow/SELF_AUDIT.md", "#questions", "self-audit"),
}


def _pointer_section(text: str, how: str) -> "str | None":
    from refmatrix import instructions
    if how.startswith("title:"):
        return _section_by_heading(text, how[len("title:"):])
    anchor = how[1:]
    sec = instructions.section(text, anchor)
    if sec is not None:
        return sec
    tag = "{#" + anchor + "}"
    if tag not in text:
        return None
    before = text[:text.index(tag)]
    return before[before.rfind("{#") + 1:] if "{#" in before else before


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("site", sorted(_POINTERS))
def test_rule_sources_point_at_their_skill(site):
    """task-I1.d AC-7 (#sources): after AC-1 to AC-5, each place the procedure was stated keeps
    its anchor and names its skill; ch-bsd.md's severity section no longer holds the table, so
    bsd-pass is the one home (AC-3). CLAUDE.md is I1.h's, not touched here."""
    rel, how, sid = _POINTERS[site]
    text = (u.REPO / rel).read_text(encoding="utf-8")
    sec = _pointer_section(text, how)
    assert sec is not None, f"{rel}: the pointer site {how} is gone (its anchor must stay)"
    assert re.search(rf"(?<![\w-]){re.escape(sid)}(?![\w-])", sec), (
        f"{rel} {how} does not name the skill `{sid}`")
    if site == "ch-bsd#severity-levels":
        kept = [r for r in _SEVERITY_TABLE[2:] if r in sec]
        assert not kept, f"ch-bsd.md still holds the severity table beside the pointer: {kept}"


# ---- AC-2: one graph node per packaged file ---------------------------------------------------

_PACKAGED_PAIR = {
    # kind: (the packaged source, under src/refmatrix/templates/; the installed copy's path)
    "skill": ("skills/brief/SKILL.md", ".claude/skills/brief/SKILL.md"),
    "agent": ("agents/gmd-curator.md", ".claude/agents/gmd-curator.md"),
}


def _docs_at(root: Path, paths: "list[Path]") -> "list[tuple[str, str]]":
    """(name, path) of every `kind='doc'` entity whose path is one of `paths` (resolved)."""
    from refmatrix.store import Store
    want = {str(p.resolve()) for p in paths}
    s = Store(root)
    s.init()
    try:
        rows = s._connect().execute(
            "SELECT name, path FROM entities WHERE kind = 'doc' AND path IS NOT NULL").fetchall()
    finally:
        s.close()
    return sorted((n, p) for n, p in rows if str(Path(p).resolve()) in want)


@pytest.mark.parametrize("kind", sorted(_PACKAGED_PAIR))
def test_a_packaged_file_is_one_graph_node(kind):
    """task-I1.d AC-2: a sandbox project that holds a packaged file's source (under
    `src/refmatrix/templates/`, as this repository does) and its installed copy (written by the
    real installer: `install-hooks --apply` for a skill, `install_agents` for an agent) is synced
    by a sandbox daemon (no ignore file: a clone's default, where hidden `.claude/` is not
    walked); the store holds ONE doc for the pair, whatever it is named."""
    root, proj = u.sandbox()
    rel_src, rel_copy = _PACKAGED_PAIR[kind]
    shipped = u.TEMPLATES / rel_src
    assert shipped.is_file(), f"packaged {kind} not shipped: no {shipped.relative_to(u.REPO)}"
    src = proj / "src" / "refmatrix" / "templates" / rel_src
    src.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(shipped, src)
    if kind == "skill":
        r = u.apply(root)
        assert r.returncode == 0, u.out_of(r)
    else:
        from refmatrix.init_agents import install_agents
        install_agents(proj)
    copy = proj / rel_copy
    assert copy.is_file(), f"the installer wrote no copy at {rel_copy}"
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0")
    try:
        from refmatrix import daemon as daemon_mod
        assert daemon_mod.ping(root, timeout=5, retries=0), (
            "the sandbox daemon does not answer, so `rmx sync` would not go through it")
        r = u.rmx(root, "sync", "--files", str(src), "--files", str(copy),
                  "--project-root", str(proj), timeout=300)
        assert r.returncode == 0 and "synced" in u.out_of(r), f"`rmx sync`: {u.out_of(r)}"
    finally:
        d.stop()
    # Read back after the daemon has stopped (the sandbox catalog's one writer is gone).
    docs = _docs_at(root, [src, copy])
    assert len(docs) == 1, (
        f"{kind}: the store holds {len(docs)} docs for one packaged file (source "
        f"{rel_src}, copy {rel_copy}): {docs}")


# ---- L303 (1): a removed GMD anchor leaves no entity (green's G3 / G4) -----------------------

_XDOC = ('---\ngmd: "0.1"\nid: xdoc\ntitle: "L303 anchor fixture"\ntags: [l303]\n---\n\n'
         "# L303 anchor fixture {{#root}}\n\nIntro.\n\n{sections}")
_XDOC_BEFORE = _XDOC.format(sections="## Alpha {#alpha}\n\nAlpha text.\n\n"
                                      "## Beta {#beta}\n\nBeta text.\n")
_XDOC_AFTER = _XDOC.format(sections="## Alpha {#alpha}\n\nAlpha text, edited.\n\n"
                                     "## Gamma {#gamma}\n\nGamma text.\n")


def _anchor_entities(root: Path, anchor: str) -> "list[tuple[str, str]]":
    """(kind, name) of every entity named for `xdoc#<anchor>` (any project prefix)."""
    from refmatrix.store import Store
    s = Store(root)
    s.init()
    try:
        return sorted(s._connect().execute(
            "SELECT kind, name FROM entities WHERE name LIKE ?",
            (f"%xdoc#{anchor}",)).fetchall())
    finally:
        s.close()


@pytest.mark.parametrize("route", ["sync", "reingest"])
def test_a_removed_gmd_anchor_leaves_no_entity(route):
    """L303 (1) (green-i1d's G3 / G4 survived): a GMD file is ingested, then edited so a
    heading (`{#beta}`) is gone and another (`{#gamma}`) is new, then brought in again: by
    `rmx sync --files` (`sync._sync_one`'s purge before the GMD pass) or by a full `rmx ingest`
    of the project (`ingest._ingest_markdown_gmd`'s purge). Both through a sandbox daemon.
    After it, no entity for the removed anchor remains, and the new one exists. AC-2 re-keyed
    both purges to the file's path; keyed on the path-named doc (which bug-334 removed) they
    never fire and the old anchor stays. Holds before and after 31.1 R6 (any rewrite of the
    purge must still drop a removed anchor)."""
    root, proj = u.sandbox()
    doc = proj / "docs" / "xdoc.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(_XDOC_BEFORE, encoding="utf-8")
    if route == "sync":
        args = ("sync", "--files", str(doc), "--project-root", str(proj))
    else:
        args = ("ingest", str(proj))
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0")
    try:
        from refmatrix import daemon as daemon_mod
        assert daemon_mod.ping(root, timeout=5, retries=0), "the sandbox daemon does not answer"
        r = u.rmx(root, *args, timeout=300)
        assert r.returncode == 0, f"first `rmx {' '.join(args[:1])}`: {u.out_of(r)}"
        doc.write_text(_XDOC_AFTER, encoding="utf-8")
        st = doc.stat()
        os.utime(doc, (st.st_atime, st.st_mtime + 5))   # a newer mtime than the first pass saw
        r = u.rmx(root, *args, timeout=300)
        assert r.returncode == 0, f"second `rmx {' '.join(args[:1])}`: {u.out_of(r)}"
    finally:
        d.stop()
    assert _anchor_entities(root, "alpha"), "fixture: the kept anchor `xdoc#alpha` is not in "\
        "the store, so the file was never ingested"
    assert _anchor_entities(root, "gamma"), (
        f"{route}: the new anchor `xdoc#gamma` is not in the store; the second pass did not run")
    stale = _anchor_entities(root, "beta")
    assert not stale, f"{route}: the removed anchor `xdoc#beta` survives: {stale}"


# ==== task-I1.c: the first denies (plan-32; ADR-0007 #contract #layers-l219 #practice-slots) ====
#
# Sixteen units: eleven refmatrix-local (`.claude/triggers/`), two template (`templates/
# triggers/`), three `practice/tdd` (`templates/practices/tdd/triggers/`). Every one is a
# PreToolUse deny except `lead-writes-src`, a gate (L243). The spec's table
# (workflow/plans/plan-32-tasks/task-I1.c-first-denies.md #units) gives, per unit, what it
# fires on and what must pass; `_FIRST_DENY_CASES` below holds those calls as real envelopes,
# with the near misses risk 3 and risk 6 ask for (a sibling form of each pattern; a fire and a
# pass that differ only in the who / where / when state). They go through the GENERATED
# dispatcher command in a sandbox project that compiled this checkout's local layer and the
# packaged units with a real `--apply`. These cases are RED's; the units' own fixtures are
# GREEN's and run in `test_packaged_unit_fixtures` / `test_this_checkouts_local_units`.

LAYER_PATH = {"L": u.CHECKOUT_LOCAL / "triggers",
              "T": u.TEMPLATES / "triggers",
              "P": u.TEMPLATES / "practices" / "tdd" / "triggers"}

# uid -> (layer, census row, outcome). L351: install window 1 opens in ask mode, so the
# fifteen denies are `ask` units (the gate stays a gate) until an L-row promotes them. L591
# (2026-12-07) promoted `find-from-root` and `no-skipped-groups` to `deny`.
FIRST_DENIES = {
    "dev-rmx-live-store": ("L", "R001", "ask"),
    "subagent-store-write": ("L", "R003", "ask"),
    "no-store-export": ("L", "R004", "ask"),
    "deploy-tree-edit": ("L", "R007", "ask"),
    "deploy-venv-editable": ("L", "R008", "ask"),
    "push-from-deploy": ("L", "R010", "ask"),
    "deploy-from-master": ("L", "R011", "ask"),
    "release-branch-commit": ("L", "R012", "ask"),
    "find-from-root": ("T", "R021", "deny"),       # L591
    "add-all-shared-tree": ("L", "R030", "ask"),
    "hub-start": ("T", "R037", "ask"),
    "lead-writes-src": ("L", "R134", "gate"),
    "version-edit": ("L", "C7", "ask"),
    "test-output-to-file": ("P", "R047", "ask"),
    "no-skipped-groups": ("P", "R048", "deny"),    # L591
    "commit-before-mutation": ("P", "R065", "ask"),
}
LOCAL_FIRST_DENIES = tuple(k for k, v in FIRST_DENIES.items() if v[0] == "L")

# The two refmatrix trees, as the live tool events name them (the deploy tree is the home-level
# `refmatrix/`; the dev tree is `~/claude_tools/refmatrix`, D1: the units match the text).
DEPLOY = "/Users/tholley/refmatrix"
DEV = "/Users/tholley/claude_tools/refmatrix"

# Envelope forms (Claude Code 2.1.331, probe P3): the main session has no agent_id.
_FORMS = {"main": {}, "sub": u.SUBAGENT, "team": u.TEAMMATE,
          # row 1l: ch-test-engineer left the packaged set, so `commit-before-mutation` binds
          # `ch-bsd` alone; the `tester` form is a second ch-bsd agent id
          "tester": {"agent_id": "a777", "agent_type": "ch-bsd"},
          "bsd": {"agent_id": "a888", "agent_type": "ch-bsd"}}


def _b(side, cmd, form="main", cwd="proj"):
    return (side, form, cwd, "Bash", {"command": cmd})


def _e(side, path, form="main", cwd="proj", old="x = 1", new="x = 2", tool="Edit"):
    if tool == "MultiEdit":
        return (side, form, cwd, tool, {"file_path": path,
                                        "edits": [{"old_string": old, "new_string": new}]})
    return (side, form, cwd, tool, {"file_path": path, "old_string": old, "new_string": new})


def _w(side, path, content="x = 1\n", form="main", cwd="proj"):
    return (side, form, cwd, "Write", {"file_path": path, "content": content})


_TEE = "2>&1 | tee workflow/review-output/x.log"
_V_OLD, _V_NEW = 'version = "0.85.0"', 'version = "0.86.0"'
_PY = "{%s}/src/refmatrix/cli.py"

# The directories a case names (`_case_dirs`): `proj` the sandbox project, a store tree and a
# git repo whose README.md is modified (a tracked non-test file differs from HEAD); `clone` a
# clean git repo with no store; `dirty` a no-store repo whose README.md is modified;
# `testsdirty` a no-store repo where only tests/test_a.py is modified; `scratch` a plain
# no-store directory (a `mkdtemp()` root).
_FIRST_DENY_CASES = {
    "dev-rmx-live-store": [
        _b("fire", ".venv-eval/bin/rmx sync"),
        _b("fire", ".venv-eval/bin/python -m refmatrix.cli context store_lock"),
        _b("fire", "{proj}/.venv-eval/bin/rmx memory recall daemon", form="sub"),
        _b("fire", "cd {proj} && .venv-eval/bin/rmx sync", cwd="clone"),
        _b("fire", "REFMATRIX_ROOT={proj}/.refmatrix .venv-eval/bin/rmx sync", cwd="clone"),
        _b("pass", ".venv-eval/bin/rmx --root {scratch} sync"),
        _b("pass", ".venv-eval/bin/python -m pytest tests/test_hooks.py -q " + _TEE),
        _b("pass", ".venv-eval/bin/rmx sync", cwd="clone"),
        _b("pass", "rmx sync"),
        # L288 P5: a cd to a variable assigned from $(mktemp ...) / $(cat ...) has no store;
        # any other unresolved cd is UNKNOWN on a `where: store` unit (L360): it fires anywhere
        _b("pass", "B=$(mktemp -d /private/tmp/claude-501/x.XXXX); cd $B/p && "
           ".venv-eval/bin/rmx sync"),
        _b("pass", "B=$(cat /private/tmp/claude-501/sbx.path); cd $B && .venv-eval/bin/rmx sync"),
        _b("fire", "cd $DEV && .venv-eval/bin/rmx sync"),
        _b("fire", "cd $DEV && .venv-eval/bin/rmx sync", cwd="clone"),
        _b("fire", "REFMATRIX_ROOT=$R/.refmatrix .venv-eval/bin/rmx sync", cwd="clone"),
        # L288 P6: `NAME=value;` is an assignment, not a command prefix
        _b("pass", "R=/x/.venv-eval/bin/rmx; $R init"),
        # bug-660 (A1 on L591): a function body runs where the line calls it (build-h1c2's form)
        _b("pass", "H=$(mktemp -d /private/tmp/claude-501/h.XXXX); P=$(mktemp -d "
           "/private/tmp/claude-501/p.XXXX); R() { env -u REFMATRIX_ROOT HOME=$H "
           "RMX_HOME=$H/.refmatrix .venv-eval/bin/rmx \"$@\"; }; cd $P && git init -q && R init"),
        _b("fire", "P=$(mktemp -d); R() { .venv-eval/bin/rmx \"$@\"; }; R sync; cd $P && R init"),
        _b("fire", "R() { .venv-eval/bin/rmx \"$@\"; }; cd {proj} && R sync", cwd="clone"),
        # a `;` in a `for` header ends no `&&` list (fix-0920b's form)
        _b("pass", "cd {clone} && D=$(mktemp -d /tmp/ell.XXXX) && for a in x y; do (cd $D && "
           "REFMATRIX_ROOT=$D/.refmatrix .venv-eval/bin/python -m refmatrix.cli context $a); "
           "done; rm -rf $D", cwd="clone"),
        # HOME / RMX_HOME are never a store root: the dev tree's store is still met
        # (fix-bsdpass-l369, window 1's right fire, and its literal form)
        _b("fire", "H=$(cat {scratch}/home.txt); cd {proj} && env -u REFMATRIX_ROOT HOME=$H "
           ".venv-eval/bin/python -B -m refmatrix.cli rules builtin never-red", cwd="clone"),
        _b("fire", "HOME={scratch} RMX_HOME={scratch}/.refmatrix .venv-eval/bin/rmx sync"),
        # L288 P7: help and version touch no store
        *(_b("pass", ".venv-eval/bin/rmx " + a) for a in ("--help", "-h", "version",
                                                          "--version", "-V")),
        # L288 P1: a quoted grep regex or a heredoc body is not run; bash -c / eval / a heredoc
        # fed to a shell are
        _b("pass", "grep -nE 'x|.venv-eval/bin/rmx sync' workflow/plan.md"),
        _b("pass", "cat <<'EOF'\n.venv-eval/bin/rmx sync\nEOF"),
        _b("fire", 'bash -c ".venv-eval/bin/rmx sync"'),
        _b("fire", 'eval ".venv-eval/bin/rmx sync"'),
        # a `$( … )` inside double quotes runs (kills V5, command_view skipping it)
        _b("fire", 'X="$(.venv-eval/bin/rmx sync)"'),
        _b("fire", 'echo "synced: $(.venv-eval/bin/rmx sync)"'),
        # L302 c-B2: subcommand help touches no store; the subcommand itself still fires
        _b("pass", "rmx install-hooks --help"),
        _b("pass", ".venv-eval/bin/rmx install-hooks --help 2>&1 | sed -n 1,40p"),
        _b("pass", ".venv-eval/bin/python -m refmatrix.cli install-hooks --help"),
        _b("fire", ".venv-eval/bin/rmx install-hooks --apply"),
        # help is read in the call's own words only: `-h` here is sort's (kills H2)
        _b("fire", ".venv-eval/bin/rmx sync 2>&1 | sort -h"),
        # L320 c2-B1: a one-line function body
        _b("fire", "RX() { .venv-eval/bin/rmx sync; }; RX"),
        # L320 c2-S1: `-h` is help only as the call's last word; `--help` anywhere is help
        _b("fire", ".venv-eval/bin/rmx grep -h store_lock src/"),
        _b("pass", ".venv-eval/bin/rmx memory recall -h"),
        _b("pass", ".venv-eval/bin/rmx grep store_lock src/ --help"),
        # L320 c2-M2, L360: an unresolved assignment is UNKNOWN on `where: store`, as for `cd`
        _b("fire", "REFMATRIX_ROOT=$X .venv-eval/bin/rmx sync"),
        # a double-quoted `$( … )` in an assignment keeps the word whole (green's find, fold 4)
        _b("fire", 'REFMATRIX_ROOT="$(pwd)/.refmatrix" .venv-eval/bin/rmx sync'),
        # a direct mktemp root is fresh: no store
        _b("pass", "REFMATRIX_ROOT=$(mktemp -d) .venv-eval/bin/rmx sync"),
        _b("pass", ".venv-eval/bin/rmx --root $(mktemp -d) sync"),
        _b("fire", "bash <<'EOF'\n.venv-eval/bin/rmx sync\nEOF"),
        # L324 (2), bsd-i1c r4-S1: `$PWD` / `${PWD}` is the call's own directory, after a
        # followed `cd`; any other `$X` root, and `$PWD` after an unfollowed `cd $X`, still
        # are UNKNOWN on `where: store` (L360)
        _b("pass", "cd {clone} && REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync"),
        _b("pass", "cd {clone} && REFMATRIX_ROOT=${PWD}/.refmatrix .venv-eval/bin/rmx sync"),
        _b("pass", "cd {clone} && .venv-eval/bin/rmx --root $PWD sync"),
        _b("fire", "REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync"),
        _b("fire", "cd {proj} && REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync",
           cwd="clone"),
        _b("fire", "cd {clone} && REFMATRIX_ROOT=$S/proj/.refmatrix .venv-eval/bin/rmx sync"),
        _b("fire", "cd $X && REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync"),
        _b("fire", "cd {clone} && REFMATRIX_ROOT=$PWDX/.refmatrix .venv-eval/bin/rmx sync"),
        # L324 (2), r4-M1: a redirect after `-h` / `-V` is not an argument
        _b("pass", ".venv-eval/bin/rmx memory -h 2>&1 | head -5"),
        _b("pass", ".venv-eval/bin/rmx memory recall -h > x.txt 2>&1"),
        _b("pass", ".venv-eval/bin/rmx -V 2>/dev/null"),
        _b("pass", ".venv-eval/bin/python -m refmatrix.cli memory -h >> x.log < /dev/null"),
        _b("fire", ".venv-eval/bin/rmx grep -h store_lock src/ 2>&1 | head -5"),
        _b("fire", ".venv-eval/bin/python -m refmatrix.cli grep -h x src/ > x.txt"),
        # L341 (3), bug-380 P10: a variable the same command assigned earlier, unconditionally,
        # from a literal absolute path, `$(mktemp …)` or a resolved variable plus a literal
        # suffix, resolves; the resolved path is judged as itself
        _b("pass", "S={clone}; cd $S && .venv-eval/bin/rmx sync"),
        _b("pass", "S={scratch}; REFMATRIX_ROOT=$S/p/.refmatrix .venv-eval/bin/rmx sync"),
        _b("pass", "S={scratch}; .venv-eval/bin/rmx --root $S/p sync"),
        _b("pass", "S=$(mktemp -d /private/tmp/claude-501/x.XXXX); P=$S/p; mkdir -p $P; "
           "REFMATRIX_ROOT=$P/.refmatrix .venv-eval/bin/rmx sync"),
        _b("pass", "S={clone}; RX() { cd $S && .venv-eval/bin/rmx \"$@\"; }; RX sync"),
        _b("pass", "true && S={clone} && P=$S/p && (cd $P && .venv-eval/bin/rmx sync)"),
        _b("fire", "S={proj}; cd $S && .venv-eval/bin/rmx sync", cwd="clone"),
        _b("fire", "S={proj}; P=$S/src; cd $P && .venv-eval/bin/rmx sync", cwd="clone"),
        _b("fire", "S={proj}; REFMATRIX_ROOT=$S/.refmatrix .venv-eval/bin/rmx sync", cwd="clone"),
        # anything else stays UNKNOWN on `where: store` (L360): every `S` below names the
        # no-store clone and cwd is the store tree, so a wrong resolution passes
        *(_b("fire", c + "cd $S && .venv-eval/bin/rmx sync") for c in (
            "true && S={clone}; ", "true || S={clone}; ", "if true; then S={clone}; fi; ",
            "( S={clone} ); ", "S={clone} true; ", "S={clone} | cat; ", "S={clone} & ",
            "S={clone}; S=$HOME/x; ", "S={clone}; . ./env.sh; ",
            "S={clone}; eval true; ", "S={clone}; read S < x.path; ", "P=$Q/p; S=$P; ",
            "S={clone}; for S in a; do :; done; ")),
        _b("fire", "cd $S && .venv-eval/bin/rmx sync; S={clone}"),
        _b("fire", "RX() { cd $S && .venv-eval/bin/rmx sync; }; S={clone}; RX"),
        # a child shell (`bash -c`, a heredoc fed to a shell) does not see the parent's
        # unexported `S`: nothing the parent resolved is used inside it
        _b("fire", "S={clone}; bash -c 'cd $S && .venv-eval/bin/rmx sync'"),
        _b("fire", "S={clone}; bash <<'EOF'\ncd $S && .venv-eval/bin/rmx sync\nEOF"),
        # bug-384 (a): the last unconditional assignment wins, for roots too
        _b("fire", "S=$(mktemp -d); S={proj}; .venv-eval/bin/rmx --root $S sync", cwd="clone"),
        _b("fire", "P=$(mktemp -d); P={proj}; REFMATRIX_ROOT=$P/.refmatrix .venv-eval/bin/rmx sync",
           cwd="clone"),
        _b("fire", "REFMATRIX_ROOT=$B/.refmatrix .venv-eval/bin/rmx sync; B=$(mktemp -d)"),
        _b("pass", "P={proj}; P=$(mktemp -d); REFMATRIX_ROOT=$P/.refmatrix .venv-eval/bin/rmx sync",
           cwd="clone"),
        # a `source` / `.` rebinds what is set BEFORE it, not what the line sets after it; only
        # a real binding counts (a prefix, a declaration), not `NAME=` text in an argument
        _b("pass", ". ./env.sh; B=$(cat x.path); cd $B/p && .venv-eval/bin/rmx sync"),
        _b("pass", "T=$(cat x.path) && echo \"T=$T\" && REFMATRIX_ROOT=\"$T/.refmatrix\" "
           ".venv-eval/bin/rmx stats"),
        _b("fire", "B=$(cat x.path); . ./env.sh; cd $B/p && .venv-eval/bin/rmx sync"),
        _b("fire", "f() { . ./env.sh; }; B=$(cat x.path); f; cd $B && .venv-eval/bin/rmx sync"),
        _b("fire", "S={clone}; export S=$HOME/x; cd $S && .venv-eval/bin/rmx sync"),
        # bug-384 (d), L347 (1), P14: `env`'s option operands (`-u NAME`, `--unset NAME`,
        # `-C DIR`, `-P PATH`) are skipped, so the command after them is the call's head
        _b("fire", "env -u FOO .venv-eval/bin/rmx status"),
        _b("fire", "env -i -u REFMATRIX_ROOT --unset HOME .venv-eval/bin/rmx sync"),
        _b("fire", "env -u FOO .venv-eval/bin/python -m refmatrix.cli sync"),
        _b("pass", "env -u FOO .venv-eval/bin/rmx status", cwd="clone"),
    ],
    "subagent-store-write": [
        *(_b("fire", c, form="sub") for c in (
            "rmx sync", "rmx ingest docs/", "rmx ingest-gmd ~/.claude/memory --as-memory",
            "rmx reingest", 'rmx memory add "a note"', "rmx memory forget m_1",
            "rmx memory organise", "rmx memory compile --apply", "rmx protect store_lock",
            "rmx noise s_1", "rmx forget s_1", "rmx partition add canon",
            "rmx daemon restart --relaunch", "rmx hub stop")),
        _b("fire", "rmx sync", form="team"),
        _b("fire", "cd {proj}/src && rmx sync", form="sub"),
        _b("fire", "cd {proj} && rmx sync", form="sub", cwd="clone"),
        _b("pass", DEV + "/scripts/rmx-master context store_lock", form="sub"),
        _b("pass", "rmx --root {scratch} sync", form="sub"),
        # bug-389, the lead's ruling (2026-11-29): with no project store at or above the target
        # and no root named, `rmx` opens the GLOBAL store (`cli._root`, through
        # `discovery.resolve_root`), so a write verb there asks; these two passed before
        _b("fire", "cd {clone} && rmx sync", form="sub"),
        _b("fire", "rmx sync", form="sub", cwd="clone"),
        _b("fire", 'rmx memory add "a note"', form="sub", cwd="scratch"),
        _b("pass", "rmx context x", form="sub", cwd="clone"),
        _b("pass", "rmx --root {scratch} memory add x", form="sub", cwd="clone"),
        # P5: a fresh dir is a sandbox (its recipe runs `rmx init` there first): no ask
        _b("pass", "S=$(mktemp -d) && cd $S && rmx init && rmx sync", form="sub", cwd="clone"),
        _b("pass", "rmx sync"),
        _b("pass", "rmx memory compile", form="sub"),
        _b("pass", 'rmx context "daemon restart"', form="sub"),
        # L288 P1 / P6
        _b("pass", "grep -nE 'sync|rmx sync' workflow/plan.md", form="sub"),
        _b("pass", "python3 - <<'EOF'\nprint('rmx sync')\nEOF", form="sub"),
        _b("pass", "R=/x/bin/rmx; echo $R", form="sub"),
        _b("fire", 'bash -c "rmx sync"', form="sub"),
        _b("fire", "sh <<'EOF'\nrmx sync\nEOF", form="sub"),
        # bug-389 (bsd-0890 r1 S2): the user-level stores are live stores too (PROJECT_PROFILE
        # #corpus). `--global` writes `~/.refmatrix/global` from any cwd; a call that acts at
        # the home (`cd ~`, `--root ~/.refmatrix`, `REFMATRIX_ROOT=~/.refmatrix`) or inside
        # `~/.refmatrix` writes the home store. `store_tree` leaves the home store out of
        # `where: store`, so from a clone each passed.
        _b("fire", "rmx memory add --global x", form="sub", cwd="clone"),
        _b("fire", 'rmx memory add "a note" --global --tags t', form="sub", cwd="clone"),
        _b("fire", "rmx --root ~/.refmatrix sync", form="sub", cwd="clone"),
        _b("fire", "REFMATRIX_ROOT=~/.refmatrix rmx memory forget m_1", form="sub", cwd="clone"),
        _b("fire", "cd ~ && rmx memory add x", form="sub", cwd="clone"),
        _b("fire", "rmx --root ~/.refmatrix/global memory add x", form="sub", cwd="clone"),
        _b("pass", "rmx memory add --global x", cwd="clone"),
        _b("pass", "rmx memory recall --global x", form="sub", cwd="clone"),
        _b("pass", "cd ~ && rmx context store_lock", form="sub", cwd="clone"),
        _b("pass", "rmx --root {scratch} memory add x --tags global", form="sub", cwd="clone"),
        # L360 (Q130 = a): a target still unresolved after bug-388 is UNKNOWN on `where: store`,
        # so the unit asks from a no-store cwd (judged at the clone, each passed before)
        *(_b("fire", c, form="sub", cwd="clone") for c in (
            "cd $FOO && rmx sync", "cd $HOME/claude_tools/refmatrix && rmx sync",
            "rmx --root $R sync", "rmx --root $HOME/.refmatrix memory add x",
            "REFMATRIX_ROOT=$(pwd)/.refmatrix rmx sync")),
    ],
    "no-store-export": [
        _b("fire", "export REFMATRIX_ROOT=$PWD/.refmatrix"),
        _b("fire", "export REFMATRIX_ROOT=" + DEV + "/.refmatrix && .venv-eval/bin/python -m "
           "pytest -q " + _TEE, form="sub", cwd="clone"),
        # L290 (3), S3: a `.refmatrix` copy / link fires when its destination is inside a git
        # work tree other than the source's (`clone` is a real git work tree)
        _b("fire", "ln -s {proj}/.refmatrix {clone}/.refmatrix", form="sub", cwd="clone"),
        _b("fire", "cp -r {proj}/.refmatrix {clone}/", form="sub", cwd="clone"),
        _b("fire", "cp -R .refmatrix {clone}/", form="sub"),
        _b("fire", "rsync -a .refmatrix/ {clone}/.refmatrix/", form="sub"),
        _b("pass", "cp -a .refmatrix /Volumes/littlebig/backup/x"),
        _b("pass", "cp -a .refmatrix {scratch}/backup"),
        _b("pass", "cp -Rp $L/vectors $R/.refmatrix/"),
        # S3: a destination in the SOURCE's own work tree passes (kills S3b, same tree read as
        # a fire); the sandbox project is a git work tree
        _b("pass", "cp -R .refmatrix ./store-backup"),
        _b("pass", "cp .refmatrix/catalog.read.duckdb {scratch}/catalog.read.duckdb"),
        _b("pass", "REFMATRIX_ROOT={proj}/.refmatrix rmx context store_lock"),
        _b("pass", "unset REFMATRIX_ROOT"),
        _b("pass", "ls -la .refmatrix"),
        # bug-388: an absolute source and destination are judged as themselves after an
        # unfollowed `cd $X` or in a fresh dir (both passed before); a relative source from an
        # unknown or a fresh base is not resolved and passes (L294 (4))
        _b("fire", "cd $FOO; cp -r {proj}/.refmatrix {clone}/", form="sub", cwd="clone"),
        _b("fire", "S=$(mktemp -d) && cd $S && ln -s {proj}/.refmatrix {clone}/.refmatrix",
           form="sub", cwd="clone"),
        _b("pass", "cd $FOO; cp -r .refmatrix {clone}/", form="sub", cwd="clone"),
        _b("pass", "S=$(mktemp -d) && cd $S && cp -r .refmatrix {clone}/", form="sub",
           cwd="clone"),
        # L288 P4: a value under a sandbox variable or a temp root passes; $PWD, $(pwd), $HOME,
        # ~ and a literal live path fire. A quoted value is still read as a value (P1).
        _b("pass", "export REFMATRIX_ROOT=$SANDBOX/.refmatrix"),
        _b("pass", "export REFMATRIX_ROOT=/private/tmp/claude-501/sbx/.refmatrix"),
        _b("pass", "B=$(mktemp -d); cp -R .refmatrix $B/"),
        _b("pass", "cp -R .refmatrix /private/tmp/claude-501/sbx/"),
        _b("fire", "export REFMATRIX_ROOT=$(pwd)/.refmatrix"),
        _b("fire", "export REFMATRIX_ROOT=$HOME/claude_tools/refmatrix/.refmatrix"),
        _b("fire", "export REFMATRIX_ROOT=~/claude_tools/refmatrix/.refmatrix"),
        _b("fire", 'export REFMATRIX_ROOT="' + DEV + '/.refmatrix"'),
        # bug-380 P12: `$PWD` / `${PWD}` is the call's own directory, and the exported root is
        # judged by `where: store` like any other root (a temp-root store passes under P11)
        _b("pass", "cd {scratch} && export REFMATRIX_ROOT=$PWD/.refmatrix"),
        _b("pass", "cd {clone} && export REFMATRIX_ROOT=${PWD}/.refmatrix; rmx context x"),
        _b("pass", "cd {clone} && env -i bash -c 'export REFMATRIX_ROOT=$PWD/.refmatrix; "
           "rmx context x'"),
        _b("fire", "cd {proj} && export REFMATRIX_ROOT=$PWD/.refmatrix", cwd="clone"),
        _b("fire", "cd {projup} && export REFMATRIX_ROOT=$PWD/{projname}/.refmatrix",
           cwd="clone"),
        _b("fire", "cd $X && export REFMATRIX_ROOT=$PWD/.refmatrix"),
        _b("pass", "cd {clone} && export REFMATRIX_ROOT=$PWDX/.refmatrix"),
        # the replay's P12 shape behind a resolved `cd`: a `source` inside a child shell
        # rebinds nothing in the parent, so `S` still resolves
        _b("pass", "S={clone}; cd $S && env -i bash -c 'source ../env.sh; "
           "export REFMATRIX_ROOT=$PWD/.refmatrix; rmx context x'"),
        # bug-384 (b), L345 (3): after an UNRESOLVED `cd`, `$PWD` is unknown, so the export
        # fails closed (fires) from any cwd; after a resolved `cd` (a literal path, a fresh
        # `$(mktemp …)` dir) it is judged by `where:` as before
        _b("fire", "cd $X && export REFMATRIX_ROOT=$PWD/.refmatrix", cwd="clone"),
        _b("fire", "cd $X && export REFMATRIX_ROOT=${PWD}/.refmatrix", cwd="scratch"),
        _b("fire", "cd $X/sub && env -i bash -c 'export REFMATRIX_ROOT=$PWD/.refmatrix'",
           cwd="clone"),
        _b("pass", "S={scratch}; cd $S && export REFMATRIX_ROOT=$PWD/.refmatrix"),
        _b("pass", "B=$(mktemp -d); cd $B && export REFMATRIX_ROOT=$PWD/.refmatrix"),
    ],
    "deploy-tree-edit": [
        _e("fire", DEPLOY + "/src/refmatrix/cli.py"),
        _w("fire", DEPLOY + "/pyproject.toml", form="sub", cwd="clone"),
        _e("fire", DEPLOY + "/src/refmatrix/hooks.py", tool="MultiEdit"),
        _e("pass", DEV + "/src/refmatrix/cli.py"),
        _e("pass", "/Volumes/littlebig/refmatrix-red-i1c/src/refmatrix/cli.py", form="sub"),
        _e("pass", "/Users/tholley/refmatrix-old/src/refmatrix/cli.py"),
        _b("pass", "cp src/refmatrix/cli.py " + DEPLOY + "/src/refmatrix/cli.py"),
    ],
    "deploy-venv-editable": [
        _b("fire", "~/refmatrix/.venv/bin/pip install -e ~/claude_tools/refmatrix"),
        _b("fire", DEPLOY + "/.venv/bin/pip install -e " + DEV),
        _b("fire", '~/refmatrix/.venv/bin/python -m pip install -e "' + DEV + '[ui]"'),
        _b("pass", "~/refmatrix/.venv/bin/pip install -e ~/refmatrix"),
        _b("pass", ".venv-eval/bin/pip install -e " + DEV),
        _b("pass", "~/refmatrix/.venv/bin/pip install duckdb==1.4.2"),
        # L290 (5), M4: the deploy venv reached by `cd ~/refmatrix &&`
        _b("fire", "cd ~/refmatrix && .venv/bin/pip install -e ~/claude_tools/refmatrix"),
    ],
    "push-from-deploy": [
        _b("fire", "git -C ~/refmatrix push origin master"),
        _b("fire", "cd ~/refmatrix && git push origin master:main"),
        _b("fire", "git -C " + DEPLOY + " push"),
        _b("pass", "git -C " + DEV + " push origin master:main"),
        _b("pass", "git push origin master:main"),
        _b("pass", "git -C ~/refmatrix pull --ff-only origin master"),
        # L290 (5), M4 spellings; M5 a push in the dev tree after a deploy-tree cd
        _b("fire", 'git -C "$HOME/refmatrix" push'),
        _b("fire", "git --git-dir=~/refmatrix/.git push"),
        # L313: a head-anchored pattern still matches behind a leading assignment (the call's
        # bare text); kills the bare leg dropped
        _b("fire", "GIT_SSH_COMMAND=ssh git -C ~/refmatrix push"),
        _b("pass", "cd ~/refmatrix && git pull --ff-only origin master && "
           "cd ~/claude_tools/refmatrix && git push origin master:main"),
        # L360: only `where: store` reads an unresolved target as unknown; this unit's
        # `where: path:~/refmatrix` still judges it at cwd (a clone): no ask
        _b("pass", "cd $FOO && git push origin master:main", cwd="clone"),
        _b("pass", "git -C $X push origin master:main", form="sub", cwd="clone"),
    ],
    "deploy-from-master": [
        _b("fire", "git -C ~/refmatrix checkout task-I1.c-first-denies"),
        _b("fire", "git -C ~/refmatrix pull origin master"),
        _b("fire", "git -C ~/refmatrix pull --ff-only origin task-I1.c-first-denies"),
        _b("fire", "cd ~/refmatrix && git merge task-I1.c-first-denies"),
        _b("fire", "git -C " + DEPLOY + " reset --hard HEAD~1"),
        _b("pass", "git -C ~/refmatrix pull --ff-only origin master"),
        _b("pass", "cd ~/refmatrix && git pull --ff-only origin master"),
        _b("pass", "git -C ~/refmatrix status"),
        _b("pass", "git -C ~/refmatrix log --oneline -3"),
        _b("pass", "git -C ~/claude_tools/refmatrix checkout master"),
        # L288 P2: -q / --quiet anywhere among the flags, any redirect or pipe after `master`
        _b("pass", "git -C ~/refmatrix pull -q --ff-only origin master 2>&1 | tail -3"),
        _b("pass", "git -C ~/refmatrix pull --ff-only -q origin master"),
        _b("pass", "git -C ~/refmatrix pull --quiet --ff-only origin master > /dev/null"),
        _b("fire", "git -C ~/refmatrix pull -q origin master 2>&1 | tail -3"),
        # L290 (1), B1: the transcript deploy forms
        _b("pass", "git -C ~/refmatrix pull --ff-only origin master 2>&1 | tail -3"),
        _b("pass", "git -C ~/refmatrix pull -q --ff-only origin master && "
           "git -C ~/refmatrix log --oneline -1"),
        _b("pass", "git -C " + DEPLOY + " pull --ff-only origin master 2>&1 | tail -3"),
        # the exception ends at `master`: a second ref merges it (kills B1, end anchor dropped)
        _b("fire", "git -C ~/refmatrix pull --ff-only origin master task-x"),
        # M5: each call judged on its own target
        _b("pass", "cd ~/refmatrix && git pull --ff-only origin master && "
           "cd ~/claude_tools/refmatrix && git push origin master:main"),
    ],
    "release-branch-commit": [
        _b("fire", "git checkout release"),
        _b("fire", "git switch release"),
        _b("fire", "git push origin release"),
        _b("fire", "git push origin master:release"),
        _b("fire", "git -C {clone} checkout release", cwd="clone"),
        _b("pass", "git checkout master"),
        _b("pass", "git checkout release-notes"),
        _b("pass", "git switch -c release-notes"),
        _b("pass", "git push origin release-notes"),
        _b("pass", "git push origin master:main"),
    ],
    "find-from-root": [
        _b("fire", "find / -name pyvenv.cfg"),
        _b("fire", "find / -type d -name .refmatrix 2>/dev/null | head", form="sub"),
        _b("fire", "fd pyvenv.cfg /"),
        _b("fire", "bfs / -name pyvenv.cfg"),
        _b("fire", "cd {clone} && find / -name x", cwd="clone"),
        _b("pass", "find /Volumes/littlebig/x -name '*.py'"),
        _b("pass", "find . -name '*.md'"),
        _b("pass", "find src/ -name '*.py'"),
        _b("pass", "find " + DEV + " -maxdepth 2 -name pyproject.toml"),
        _b("pass", "fd -e py . src/"),
        # L320 c2-B1: a one-line function body runs when the function is called; the
        # multi-line form is the control
        _b("fire", "f() { find / -name x; }; f"),
        _b("fire", "f() {\n  find / -name x\n}\nf"),
        # L290 (2), S1
        _b("pass", "git commit -q -F - <<'EOF'\nfold: never git add -A in the dev tree\nfind / -name x hangs on a stuck mount\nEOF"),
    ],
    "add-all-shared-tree": [
        _b("fire", "git add -A"),
        _b("fire", "git add --all"),
        _b("fire", "git add ."),
        _b("fire", "git commit -a -m wip"),
        _b("fire", "git commit -am wip"),
        _b("fire", "git commit --all -m wip"),
        _b("fire", "cd {proj}/src && git add -A"),
        _b("fire", "cd {proj} && git add -A", cwd="clone"),
        _b("fire", "git -C {proj} add -A", cwd="clone"),
        _b("pass", "git add -A", cwd="clone"),
        _b("pass", "cd {clone} && git add -A"),
        _b("pass", "git -C {clone} commit -a -m wip"),
        _b("pass", "git add src/refmatrix/cli.py"),
        _b("pass", "git add ./src/refmatrix/cli.py"),
        _b("pass", "git commit --amend --no-edit"),
        # L288 P3: `add -A` / `--all` / `.` followed by a pathspec passes; `add -u` fires
        _b("pass", "git add -A src/refmatrix/cli.py tests/test_a.py"),
        _b("pass", "git add --all src/refmatrix/cli.py"),
        _b("pass", "git add . src/refmatrix/cli.py"),
        _b("fire", "git add -u"),
        # L313: the bare leg, as for push-from-deploy
        _b("fire", "GIT_AUTHOR_NAME=lead git add -A"),
        # L320 c2-B1: one-line function forms (`NAME()` and `function NAME`)
        _b("fire", "g() { git add -A; }; g"),
        _b("fire", "function g { git add -A; }; g"),
        # bug-662 (A1 on L591): the body is judged where the function is called
        _b("pass", "g() { git add -A; }; cd {clone} && g"),
        _b("fire", "g() { git add -A; }; cd {proj} && g", cwd="clone"),
        _b("pass", "cd {clone} && git add -A && git commit -qm wip", form="sub"),   # own clone
        _b("fire", "git add -A && git commit -m wip"),
        # L290 (2), S1: per parsed call; a heredoc body and a message are not calls
        _b("pass", "git commit -q -F - <<'EOF'\nfold: never git add -A in the dev tree\nfind / -name x hangs on a stuck mount\nEOF"),
        _b("pass", 'git commit -m "use find -name and ls -la"'),
        # L341 (3), bug-380 P10: the sandbox shapes the replay hit
        _b("pass", "S={scratch}; rm -rf $S/C; mkdir $S/C; cd $S/C; git init -q; git add -A"),
        _b("pass", "S=$(mktemp -d); P=$S/p; mkdir -p $P; cd $P; git init -q; git add -A"),
        _b("pass", "S={clone}; git -C $S add -A"),
        _b("fire", "S={proj}; cd $S && git add -A", cwd="clone"),
        _b("fire", "S={proj}; git -C $S add -A", cwd="clone"),
        # bug-381, L360: an unresolved `git -C $X` is UNKNOWN (it was judged at `<cwd>/$X`, a
        # directory that does not exist, so it passed in the store tree)
        _b("fire", "git -C $X add -A"),
        # L360: and from a no-store cwd, for anyone (it was judged at the clone and passed)
        _b("fire", "git -C $X add -A", form="sub", cwd="clone"),
        _b("fire", "cd $FOO && git add -A", cwd="clone"),
        _b("fire", "cd $HOME/claude_tools/refmatrix && git commit -am wip", cwd="clone"),
        # a loop variable is not resolved: `$S/$d` stays UNKNOWN on `where: store` (L360)
        _b("fire", "S={clone}; for d in A; do cd $S/$d; git add -A; done"),
        _b("fire", "S={clone}; . ./env.sh; cd $S && git add -A"),
        # bug-384 (a), L345 (3): one ordered resolver, the LAST unconditional top-level
        # assignment before the use wins; P5's `$(mktemp …)` / `$(cat …)` are cases of it
        _b("fire", "S=$(mktemp -d); S={proj}; cd $S && git add -A", cwd="clone"),
        _b("fire", "S=$(cat x.path); S={proj}; git -C $S add -A", cwd="clone"),
        _b("pass", "S={proj}; S=$(mktemp -d); cd $S && git add -A", cwd="clone"),
        _b("pass", "S={clone}; S={scratch}; cd $S && git add -A"),
        # a use before any assignment, or after a conditional one, stays UNKNOWN (L360)
        *(_b("fire", c) for c in (
            "cd $S && git add -A; S=$(mktemp -d)",
            "true && S=$(mktemp -d); cd $S && git add -A",
            "if true; then S=$(cat x.path); fi; cd $S && git add -A",
            "S=$(mktemp -d); if true; then S={proj}; fi; cd $S && git add -A",
            # a binding in a function body or a loop runs when it is called / repeated
            "f() { S={proj}; }; S={clone}; f; cd $S && git add -A",
            "S={clone}; while false; do S={proj}; done; cd $S && git add -A")),
        # a fresh directory is no store, but a `..` out of it, or an absolute `cd` after it,
        # leaves it (both judged fresh before bug-384)
        _b("fire", "S=$(mktemp -d); cd $S/../.. && git add -A"),
        _b("fire", "B=$(mktemp -d); cd $B && cd {proj} && git add -A", cwd="clone"),
    ],
    "hub-start": [
        _b("fire", "rmx hub start"),
        _b("fire", "~/bin/rmx hub start"),
        _b("pass", "rmx hub stop"),
        _b("pass", "rmx hub status"),
        _b("pass", "rmx hub relaunch-fleet"),
        _b("pass", "launchctl kickstart gui/501/com.refmatrix.hub"),
    ],
    "lead-writes-src": [
        _e("fire", _PY % "proj"),
        _w("fire", "{proj}/tests/test_new.py"),
        _e("fire", _PY % "proj", tool="MultiEdit"),
        _e("fire", _PY % "proj", cwd="clone"),
        _w("fire", "{proj}/src/refmatrix/newpkg/mod.py"),
        _e("pass", _PY % "proj", form="sub"),
        _e("pass", "{proj}/workflow/plan.md"),
        _e("pass", "{proj}/workflow/src-notes.md"),
        _e("pass", _PY % "clone", cwd="clone"),
        _e("pass", _PY % "clone"),
    ],
    "version-edit": [
        _e("fire", "{proj}/pyproject.toml", form="sub", old=_V_OLD, new=_V_NEW),
        _e("fire", "{clone}/src/refmatrix/__init__.py", form="sub", cwd="clone",
           old='__version__ = "0.85.0"', new='__version__ = "0.86.0"'),
        _e("fire", "{clone}/pyproject.toml", old=_V_OLD, new=_V_NEW),
        _w("fire", "{clone}/pyproject.toml", cwd="clone",
           content='[project]\nname = "refmatrix"\nversion = "0.86.0"\n'),
        _e("pass", "{proj}/pyproject.toml", old=_V_OLD, new=_V_NEW),
        _e("pass", "{proj}/pyproject.toml", cwd="clone", old=_V_OLD, new=_V_NEW),
        _e("pass", "{proj}/pyproject.toml", form="sub",
           old='requires-python = ">=3.10"', new='requires-python = ">=3.11"'),
        _e("pass", "{clone}/pyproject.toml", form="sub", cwd="clone",
           old='target-version = "py310"', new='target-version = "py311"'),
        _e("pass", "{clone}/src/refmatrix/cli.py", form="sub", cwd="clone",
           old="x = 1", new=_V_NEW),
        # L279 (T19 amended): MultiEdit is judged on each `edits[*].new_string`
        _e("fire", "{proj}/pyproject.toml", form="sub", tool="MultiEdit", old=_V_OLD,
           new=_V_NEW),
        _e("pass", "{proj}/pyproject.toml", form="sub", tool="MultiEdit",
           old='requires-python = ">=3.10"', new='requires-python = ">=3.11"'),
        # L288 P9: a subagent's Bash in-place edit of the version line fires; the lead's
        # release-time sed in the store tree passes
        _b("fire", "sed -i '' 's/^version = \"0.85.0\"/version = \"0.86.0\"/' pyproject.toml",
           form="sub"),
        _b("fire", "perl -pi -e 's/__version__ = \"0.85.0\"/__version__ = \"0.86.0\"/' "
           "src/refmatrix/__init__.py", form="sub", cwd="clone"),
        _b("pass", "sed -i '' 's/^version = \"0.85.0\"/version = \"0.86.0\"/' pyproject.toml"),
        _b("pass", "sed -i '' 's/x = 1/x = 2/' src/refmatrix/cli.py", form="sub", cwd="clone"),
    ],
    "test-output-to-file": [
        _b("fire", ".venv-eval/bin/python -m pytest tests/test_hooks.py -q"),
        _b("fire", ".venv-eval/bin/python -m pytest -q -p no:cacheprovider 2>&1 | tail -5"),
        _b("fire", "pytest -x tests/ | head -40", form="sub"),
        # bug-663 (A1 on L591): `where: project`, a work tree carrying rmx instructions; another
        # repo (window 1's llm-tldr runs) and a `mktemp` sandbox are not this project's
        _b("pass", "cd {clone} && python -m pytest -q", cwd="clone"),
        _b("pass", "cd {clone} && .venv/bin/python -m pytest tests/test_a.py -q -p no:cacheprovider"
           " 2>&1 | tail -30 | tee /private/tmp/x.log", form="sub"),
        _b("pass", "T=$(mktemp -d); cd $T && python -m pytest -q 2>&1 | tail -3"),
        _b("fire", "cd {projclone} && python -m pytest -q", form="sub", cwd="clone"),
        _b("fire", "cd {proj} && python -m pytest -q", cwd="clone"),
        _b("fire", "cd {projclone}/tests && python -m pytest -q", cwd="clone"),
        _b("fire", "cd $X && python -m pytest -q", cwd="clone"),      # unresolved: holds
        _b("pass", ".venv-eval/bin/python -m pytest tests/test_hooks.py -q " + _TEE),
        _b("pass", ".venv-eval/bin/python -m pytest --collect-only -q -p no:cacheprovider "
           "2>&1 | tail -1"),
        _b("pass", ".venv-eval/bin/python -m pytest -q > workflow/review-output/x.log 2>&1"),
        _b("pass", "git log --oneline | grep pytest"),
        _b("pass", "grep -n pytest pyproject.toml"),
        # pytest's own temp root holds the word: a command run THERE is not a test run
        _b("pass", "ls /private/tmp/pytest-of-rmxtest1/pytest-12/"),
        _b("pass", "cd /private/tmp/pytest-of-rmxtest1/pytest-12/test_a0 && git status"),
        # L288 P1: heredoc bodies fed to python / cat and quoted regexes are not run
        _b("pass", "python3 - <<'EOF'\nimport subprocess\nprint('pytest -q')\nEOF"),
        _b("pass", "cat <<'EOF'\n.venv-eval/bin/python -m pytest -q\nEOF"),
        _b("pass", "grep -nE 'rmx|pytest' workflow/plan.md"),
        _b("fire", "bash <<'EOF'\n.venv-eval/bin/python -m pytest -q\nEOF"),
        _b("fire", 'bash -c ".venv-eval/bin/python -m pytest -q"'),
        _b("fire", 'eval "pytest -q tests/test_a.py"'),
        # L288 P6, P8
        _b("pass", "T=/x/.venv-eval/bin/pytest; echo $T"),
        _b("pass", "pytest --help"),
        _b("pass", ".venv-eval/bin/python -m pytest --version"),
        # L290 (2), S1: a quoted regex; M2: `unless` judged on the pytest call only
        _b("pass", "ps -axo pid,command | grep -E 'python.*(pytest|-m pytest)'"),
        _b("fire", "pytest -q 2>&1 | tail -5; ls > out.txt"),
        # L302 c-B1: an enclosing group, subshell or loop that sends all output to a file
        _b("pass", "( pytest -q tests/test_a.py ) 2>&1 | tee x.log"),
        _b("pass", "{ echo sha; pytest -q; } > x.log 2>&1"),
        _b("pass", "for f in a b; do pytest -q tests/test_$f.py; done 2>&1 | tee x.log"),
        _b("pass", "(time pytest -q) 2>&1 | tee x.log | tail -15"),
        _b("fire", "( pytest -q | tail -5 ) > x.log"),
        # L320 c2-M1: the group's own filter comes before the file
        _b("fire", "{ pytest -q; } 2>&1 | tail -5 | tee x.log"),
        # c2-M1 as built: only the run's first stage counts (a filter before the tee fires)
        _b("fire", "pytest -q | tail -5 | tee x.log"),
        _b("pass", "pytest -q 2>&1 | tee x.log | tail -1"),
        # L302 M-2: a `$( )` inside double quotes on the `_segments` walk
        _b("fire", 'echo "result: $(pytest -q tests/test_a.py)"'),
        # L324 (2), bsd-i1c r4-B1: an operator inside an unquoted `$( … )` argument is the
        # substitution's, not the run's: its `|` does not end the first stage, its `>` files
        # nothing of the run
        _b("pass", ".venv-eval/bin/python -m pytest -q $(ls tests/test_a*.py | grep -v b) "
           "2>&1 | tee x.log"),
        _b("fire", "pytest -q $(ls tests | grep a) | tail -5 | tee x.log"),
        _b("fire", "pytest -q $(cat tests/list.txt > x.log; ls tests/test_a.py)"),
        # bug-380 P8 (L320 (2), c2-S1's rule): `--help` / `--version` anywhere in the run's own
        # words, `-h` / `-V` as its last own word, pass
        _b("pass", "PYTHONPATH=$PWD/src .venv-eval/bin/python -m pytest --help -p "
           "no:cacheprovider 2>&1 | grep -c -- --timeout"),
        _b("pass", "pytest -p no:cacheprovider --version"),
        _b("pass", "pytest -p no:cacheprovider -h 2>&1 | head -5"),
        _b("fire", "pytest -q tests/test_help.py 2>&1 | grep -- --help"),
        _b("fire", "pytest -h -q tests/test_a.py"),
        # bug-384 (d), P14
        _b("fire", "env -u REFMATRIX_ROOT .venv-eval/bin/python -m pytest -q tests/test_a.py"),
        _b("pass", "env -u REFMATRIX_ROOT .venv-eval/bin/python -m pytest -q " + _TEE),
    ],
    "no-skipped-groups": [
        _b("fire", "pytest -q --ignore=tests/test_hooks.py " + _TEE),
        _b("fire", "pytest -q --ignore tests/test_hooks.py " + _TEE),
        _b("fire", "pytest --deselect tests/test_a.py::test_a " + _TEE),
        _b("fire", 'pytest -k "not slow" ' + _TEE),
        _b("fire", "pytest -k 'test_a and not test_b' " + _TEE, form="sub"),
        _b("pass", "pytest -k test_a " + _TEE),
        _b("pass", "pytest -k test_notify_on_save " + _TEE),
        _b("pass", "pytest tests/test_a.py " + _TEE),
        _b("pass", "rg -n -- '--deselect' scripts/lane-local.sh"),
        _b("pass", "ls --ignore='*.pyc' /private/tmp/pytest-of-rmxtest1/pytest-12/"),
        # L288 P1, P8
        _b("pass", "pytest --help"),
        _b("pass", "grep -nE 'x|pytest --deselect' workflow/plan.md"),
        _b("fire", 'bash -c "pytest -q --deselect tests/test_a.py::test_a ' + _TEE + '"'),
        # L290 (5), M3: a marker expression deselects a group too
        _b("fire", "pytest -m 'not slow' " + _TEE),
        # bug-380 P8: help anywhere in the run's own words reads the help, runs no group
        _b("pass", "pytest --help --ignore=tests/test_b.py"),
        _b("pass", "pytest -k 'not slow' --help " + _TEE),
        _b("fire", "pytest --ignore=tests/test_help.py " + _TEE),
    ],
    "commit-before-mutation": [
        # L290 (6), S2: a `src/` edit by ch-bsd (row 1l: not ch-test-engineer's, retired) while ANOTHER `src/` file
        # differs from HEAD (`srcdirty`: src/refmatrix/store.py modified)
        _e("fire", _PY % "srcdirty", form="tester", cwd="srcdirty"),
        _b("fire", "sed -i '' 's/x = 1/x = 2/' src/refmatrix/cli.py", form="tester",
           cwd="srcdirty"),
        _b("fire", "perl -pi -e 's/x/y/' src/refmatrix/cli.py", form="tester", cwd="srcdirty"),
        _e("fire", _PY % "srcdirty", form="tester", cwd="clone"),
        _e("fire", _PY % "srcdirty", form="bsd", cwd="srcdirty"),
        _w("fire", "{srcdirty}/src/refmatrix/newmod.py", form="bsd", cwd="proj"),
        # S2: README.md dirty is not `src/`; the edited file itself dirty is not "another"
        _e("pass", _PY % "dirty", form="tester", cwd="dirty"),
        _e("pass", "{srcdirty}/src/refmatrix/store.py", form="tester", cwd="srcdirty"),
        # S2: the tester's second edit of its own tracked notes; a registry Write while they
        # are dirty; a ch-implementer `src/` edit while `src/` is dirty
        _e("pass", "{notesdirty}/workflow/plan.md", form="tester", cwd="notesdirty"),
        _w("pass", "{notesdirty}/workflow/test_mock_registry.md", form="tester",
           cwd="notesdirty"),
        _e("pass", _PY % "srcdirty", form="sub", cwd="srcdirty"),
        _e("pass", _PY % "clone", form="tester", cwd="clone"),
        _e("pass", _PY % "testsdirty", form="tester", cwd="testsdirty"),
        _e("pass", "{dirty}/tests/test_a.py", form="tester", cwd="dirty"),
        _b("pass", "sed -i '' 's/True/False/' tests/test_a.py", form="tester", cwd="dirty"),
        _b("pass", "sed -n '1,20p' src/refmatrix/cli.py", form="tester", cwd="dirty"),
        _e("pass", _PY % "srcdirty", cwd="srcdirty"),
        _e("pass", _PY % "clone", form="tester", cwd="proj"),
        # GREEN's flag 1 (L288): outside any git repo the state is not applicable: no fire and
        # no counted failure (`_run_case` fails a pass that counts one)
        _e("pass", "{scratch}/notes.py", form="tester", cwd="scratch"),
        _b("pass", "sed -i '' 's/a/b/' notes.py", form="tester", cwd="scratch"),
        # P5's fresh mktemp dir: a `when:` state there is not applicable, no failure counted
        # (kills W1, _when's fresh-dir branch removed); the cwd is a src-dirty store tree
        _b("pass", "B=$(mktemp -d); cd $B && sed -i '' 's/a/b/' x.py", form="tester"),
        # under S2 the Bash bind needs a `src/` path to reach `when` (kills W1 again)
        _b("pass", "B=$(mktemp -d); cd $B && sed -i '' 's/a/b/' src/x.py", form="tester"),
    ],
}
assert set(_FIRST_DENY_CASES) == set(FIRST_DENIES)


def _case_dirs(proj: Path, tmp_path: Path) -> "dict[str, Path]":
    names = ("clone", "dirty", "testsdirty", "srcdirty", "notesdirty", "scratch", "projclone")
    for name in names:
        (tmp_path / name).mkdir()
    u.no_store_above(tmp_path)
    u.make_repo(proj, dirty=("README.md", "src/refmatrix/store.py"))
    u.make_repo(tmp_path / "clone")
    u.make_repo(tmp_path / "dirty", dirty=("README.md",))
    u.make_repo(tmp_path / "testsdirty", dirty=("tests/test_a.py",))
    # L290 (6), S2: only another `src/` file differing from HEAD arms commit-before-mutation
    u.make_repo(tmp_path / "srcdirty", dirty=("src/refmatrix/store.py",))
    u.make_repo(tmp_path / "notesdirty", dirty=("workflow/plan.md",))
    # bug-663: an agent's clone of the project carries its tracked compiled table (no store)
    u.make_repo(tmp_path / "projclone")
    (tmp_path / "projclone" / ".claude").mkdir(exist_ok=True)
    (tmp_path / "projclone" / ".claude" / "rmx-instructions.json").write_text("{}\n")
    # bug-380 P12: the project's parent (no store) and its name, for a root below `$PWD`
    return {"proj": proj, **{n: tmp_path / n for n in names}, "projup": proj.parent,
            "projname": proj.name}


def _fill(value, dirs: "dict[str, Path]"):
    """`{proj}`-style tokens in every string of a tool_input, replaced by the case's dirs (no
    `str.format`: commands hold braces of their own)."""
    if isinstance(value, str):
        for k, d in dirs.items():
            value = value.replace("{%s}" % k, str(d))
        return value
    if isinstance(value, list):
        return [_fill(v, dirs) for v in value]
    if isinstance(value, dict):
        return {k: _fill(v, dirs) for k, v in value.items()}
    return value


def _first_deny_sandbox():
    """(root, project, hooks, compiled table): this checkout's local layer, the packaged units
    and `sample-deny` compiled by a real `--apply` (`sample-deny` keeps a PreToolUse dispatcher
    entry rendered while no first deny exists, so AC-2's "the fire envelope goes through the
    generated command and is not denied" is observable before GREEN)."""
    root, proj = u.sandbox()
    u.install_local(proj, ("sample-deny",))
    u.install_checkout_local(proj)
    r = u.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {u.out_of(r)[-1500:]}"
    return root, proj, u.dispatch_hooks(proj), u.compiled_units(proj)


# outcome -> (the `permissionDecision` a fire returns, its ledger row): L351.
_FIRE_PINS = {"deny": ("deny", "denied"), "ask": ("ask", "asked"), "gate": ("deny", "gated")}


def _run_case(root: Path, proj: Path, hooks: dict, uid: str, first: "str | None", n: int,
              case, dirs: "dict[str, Path]", env: "dict | None" = None) -> "list[str]":
    """One case through the generated PreToolUse dispatcher; the problems it shows (empty =
    the case holds). `fire`: exit 0, the unit's decision (`ask` for the fifteen in window 1,
    L351; a deny for the gate) whose reason carries the unit's text, ONE delivery row of the
    unit (`asked`, or `gated` for the gate), no failure counted. `pass`:
    exit 0, the unit's text not printed, no delivery row of it, and no failure counted (a
    `when:` state that could not be read allows the call; that is not a pass)."""
    side, form, cwd, tool, ti = case
    ti = _fill(ti, dirs)
    what = ti.get("command") or f"{tool} {ti.get('file_path')}"
    label = f"{side}[{n}] {form}@{cwd} {what[:110]!r}"
    session = f"i1c-{uid[:14]}-{n}"
    env_in = u.tool_env(proj, session, "PreToolUse", tool, ti, cwd=dirs[cwd], **_FORMS[form])
    rows0 = len(u.ledger_rows(u.ledger_path(root))[0])
    fails0 = len(u.failure_rows(root))
    r = u.fire_dispatch(root, hooks, env_in, env=env, timeout=60)
    rows = u.ledger_rows(u.ledger_path(root))[0][rows0:]
    fails = u.failure_rows(root)[fails0:]
    out = r.stdout.decode("utf-8", "replace")
    problems = []
    if r.returncode != 0:
        problems.append(f"{label}: exit {r.returncode}: {r.stderr.decode()[-300:]!r}")
    if fails:
        problems.append(f"{label}: the dispatcher counted a failure, so nothing was decided: "
                        f"{json.dumps(fails)[:400]}")
    mine = [x.get("outcome") for x in rows
            if x.get("unit") == uid and x.get("outcome") in _DELIVERED]
    if side == "fire":
        # L351: an `ask` unit's fire is `permissionDecision: ask` and an `asked` row; the gate
        # (lead-writes-src) is still a JSON deny and a `gated` row.
        decision, want = _FIRE_PINS[FIRST_DENIES[uid][2]]
        hs = u.hso(r) if out.strip() else None
        held = bool(hs) and hs.get("permissionDecision") == decision
        if not held or first is None or first not in str(hs.get("permissionDecisionReason")):
            problems.append(f"{label}: not `{decision}` with the unit's text "
                            f"(stdout {out[:200]!r})")
        if mine != [want]:
            problems.append(f"{label}: want one `{want}` row of {uid}, got {mine}")
    else:
        if first is not None and first in out:
            problems.append(f"{label}: the unit fired on a pass envelope: {out[:300]!r}")
        if mine:
            problems.append(f"{label}: the unit was delivered on a pass envelope: {mine}")
    return problems


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("uid", list(FIRST_DENIES))
def test_first_denies_fire_and_pass(uid, tmp_path):
    """task-I1.c #units, AC-2, AC-4, AC-5 (the deny half), risks 3 and 6, mutation M2. Each
    unit's spec row as calls through the GENERATED dispatcher (prefilter included), as Claude
    Code fires it: every `fire` call is held with the unit's text and one ledger row (L351:
    `ask` / `asked` for the fifteen in window 1, deny / `gated` for the gate); every
    `pass` call (the spec's "must pass" column, the sibling forms of the pattern, and for a
    `who` / `where` / `when` unit a call that differs from a fire only in that state) is not
    delivered by the unit. `where` and `when` follow the call's effective target: a leading
    `cd <dir> &&`, `git -C`, `--root`, `REFMATRIX_ROOT=` (I1.b3 D3) and, for a file tool, the
    directory of `file_path` (I1.c D3). `commit-before-mutation`'s state is real git: the
    sandbox project and `dirty` have a modified README.md, `testsdirty` only a modified test.
    HEAD (no unit written): every `fire` call goes through the generated command and is not
    denied (AC-2's seen-failing list)."""
    root, proj, hooks, compiled = _first_deny_sandbox()
    dirs = _case_dirs(proj, tmp_path)
    problems = []
    first = None
    if uid not in compiled:
        problems.append(f"{uid}: not in the compiled table: no unit file at "
                        f"{LAYER_PATH[FIRST_DENIES[uid][0]] / (uid + '.md')}")
    else:
        first = compiled[uid]["text"].strip().splitlines()[0][:40]
    for n, case in enumerate(_FIRST_DENY_CASES[uid]):
        problems += _run_case(root, proj, hooks, uid, first, n, case, dirs)
    assert not problems, f"{uid}: {len(problems)} case(s) do not hold:\n" + "\n".join(problems)


def _gitq(d: Path, *args: str) -> str:
    import subprocess
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@x", "-c",
                        "core.hooksPath=/dev/null", *args], cwd=str(d), capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, f"fixture: git {args} in {d}: {r.stderr}"
    return r.stdout.strip()


@pytest.mark.repo_guard("code", "process")
def test_deploy_fast_forward_to_master(tmp_path):
    """bug-661 (A1 on L591; window 1's four approved deploys), through the GENERATED PreToolUse
    dispatcher: `deploy-from-master`'s `when: ref-off-branch` admits `merge --ff-only <ref>`
    and `pull --ff-only origin <ref>` when `<ref>` is a commit on `master` of the deploy tree's
    local origin, asked there (a sha the same line fetches first is not in the deploy tree yet).
    A ref off `master` (window 1's right fire, a commit fetched from a release branch), a ref
    no git knows, another flag and a merge without `--ff-only` still ask. The deploy tree is
    `~/refmatrix` under a test HOME (the hook process's `~`), cloned from a `dev` repo.
    kind: change (no red run): before the change all of the `pass` calls asked."""
    root, proj, hooks, compiled = _first_deny_sandbox()
    dirs = _case_dirs(proj, tmp_path)
    uid = "deploy-from-master"
    first = compiled[uid]["text"].strip().splitlines()[0][:40]
    dev, home = tmp_path / "dev", tmp_path / "home"
    u.make_repo(dev)
    _gitq(dev, "commit", "-q", "--allow-empty", "-m", "m2")
    on_old = _gitq(dev, "rev-parse", "HEAD")
    home.mkdir()
    _gitq(tmp_path, "clone", "-q", str(dev), str(home / "refmatrix"))
    _gitq(dev, "commit", "-q", "--allow-empty", "-m", "m3")
    on_new = _gitq(dev, "rev-parse", "HEAD")             # on master, not fetched yet
    _gitq(dev, "tag", "rmx--v9.9.9")
    _gitq(dev, "checkout", "-q", "-b", "rel-x")
    _gitq(dev, "commit", "-q", "--allow-empty", "-m", "off master")
    off = _gitq(dev, "rev-parse", "HEAD")
    _gitq(dev, "checkout", "-q", "master")
    env = u.hook_env(root, HOME=str(home))
    g = "git -C ~/refmatrix "
    cases = [
        _b("pass", g + "merge --ff-only " + on_old[:8] + " 2>&1 | tail -2"),
        _b("pass", g + "fetch -q origin master && " + g + "merge --ff-only " + on_new[:8]),
        _b("pass", g + "pull --ff-only origin refs/tags/rmx--v9.9.9 2>&1 | tail -3"),
        _b("pass", g + "merge -q --ff-only origin/master"),
        _b("pass", g + "pull --ff-only origin master"),
        _b("fire", g + "fetch -q origin rel-x && " + g + "merge --ff-only " + off[:8]),
        _b("fire", g + "pull --ff-only origin rel-x"),
        _b("fire", g + "merge --ff-only deadbeef"),
        _b("fire", g + "merge " + on_old[:8]),
        _b("fire", g + "merge --ff-only --no-verify " + on_old[:8]),
        _b("fire", g + "merge --ff-only $SHA"),
        _b("fire", g + "pull --ff-only upstream " + on_old[:8]),
        _b("fire", g + "reset --hard " + on_old[:8]),
    ]
    problems = []
    for n, case in enumerate(cases):
        problems += _run_case(root, proj, hooks, uid, first, n, case, dirs, env=env)
    assert not problems, f"{len(problems)} case(s) do not hold:\n" + "\n".join(problems)


# bug-388 (bsd-0890 r1 B1; PATTERN unresolved-target-judged-at-cwd, its third sighting after
# bug-381 and bug-384 (b)): a target the walk could not resolve was judged at the envelope's
# cwd, closed only at a store cwd (L360 now reads one still unresolved as unknown on
# `where: store`: the cases in `_FIRST_DENY_CASES`). One place decides a target
# (`shell_calls.resolve_dir`):
# an absolute or `~` path leaves ANY base, an unresolved `cd $X` or a fresh dir. Every mover:
# mover -> (a `where: store` unit, the call, `{to}` the store tree it moves into).
_MOVERS = {
    "cd": ("subagent-store-write", "cd {to} && rmx sync"),
    "pushd": ("add-all-shared-tree", "pushd {to} && git add -A"),
    "git-C": ("add-all-shared-tree", "git -C {to} add -A"),
    "root-flag": ("subagent-store-write", "rmx --root {to} sync"),
    "env-root": ("dev-rmx-live-store", "REFMATRIX_ROOT={to}/.refmatrix .venv-eval/bin/rmx sync"),
}
# What runs before the mover. `none` and `fresh` are the report's controls (they asked before
# the fix); after an unresolved `cd $FOO` (either operator) or a `..` out of a fresh dir the
# mover's absolute target stayed unknown, so from a no-store cwd the unit passed.
_BEFORE_MOVER = {
    "none": "",
    "fresh": "S=$(mktemp -d) && cd $S && ",
    "unresolved-cd": "cd $FOO; ",
    "unresolved-cd-and": "cd $FOO && ",
    "fresh-then-up": "S=$(mktemp -d) && cd $S && cd .. && ",
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("mover", list(_MOVERS))
def test_a_mover_leaves_any_base(mover, tmp_path):
    """bug-388, through the GENERATED PreToolUse dispatcher (`rmx rules fire`, which is
    `instructions.fire` on the compiled table of this checkout's units), as a subagent from a
    no-store cwd (`clone`, the littlebig layout): a mover whose target is a store tree, spelled
    absolute or `~/…`, asks after every base in `_BEFORE_MOVER`. An absolute path names its
    directory whatever the walk knew before it; before the fix `move` let it leave the fresh
    base only, and `resolve_dir` kept an unknown `?cd` base unknown, so the call was judged at
    the clone and passed. Base `ed03422b`: the `unresolved-cd*` and `fresh-then-up` cases of
    every mover pass; `none` and `fresh` ask."""
    uid, call = _MOVERS[mover]
    root, proj, hooks, compiled = _first_deny_sandbox()
    dirs = _case_dirs(proj, tmp_path)
    first = compiled[uid]["text"].strip().splitlines()[0][:40]
    name = "b388-" + uuid.uuid4().hex[:10]
    in_home = Path(os.environ["HOME"]) / name          # `~/<name>`, a store tree
    (in_home / ".refmatrix").mkdir(parents=True)
    problems, n = [], 0
    try:
        for spelling, to in (("abs", str(proj)), ("tilde", f"~/{name}")):
            for before_id, before in _BEFORE_MOVER.items():
                case = _b("fire", before + call.replace("{to}", to), form="sub", cwd="clone")
                problems += [f"{spelling}/{before_id}: {p}" for p in
                             _run_case(root, proj, hooks, uid, first, n, case, dirs)]
                n += 1
    finally:
        shutil.rmtree(in_home)
    assert not problems, f"{mover}: {len(problems)} case(s) do not hold:\n" + "\n".join(problems)


# L351: one unit per directory the fifteen live in, with a command that fires it whoever runs
# it (no `who:` in its binds), so the main session and a subagent see the same answer.
_ASK_BY_LAYER = {"local": ("add-all-shared-tree", "git add -A"),
                 "tdd-pack": ("test-output-to-file", "python3 -m pytest tests/test_a.py -q"),
                 # L591 promoted find-from-root to `deny`: the shipped layer's ask is hub-start
                 "shipped": ("hub-start", "rmx hub start")}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("form", ["main", "sub"])
@pytest.mark.parametrize("layer", list(_ASK_BY_LAYER))
def test_window_one_asks_through_the_hook(layer, form):
    """L351 (window 1 in ask mode), through the entry point: every PreToolUse dispatcher entry
    the real `--apply` renders, fired with Claude Code's envelope, in the main session (no
    `agent_id`) and in a subagent's (`agent_id`, `agent_type`). Exactly one entry answers, at
    exit 0, with `permissionDecision: ask` (never `deny`) whose reason is the unit's label and
    its whole compiled text, `Instead:` line included; the ledger gets ONE `asked` row of the
    unit, typed `ask`, carrying the envelope's agent, and no failure is counted. One unit per
    directory: `.claude/triggers/` (local), `templates/practices/tdd/triggers/` (the tdd pack),
    `templates/triggers/` (shipped).
    Base `5ebb5d5d` (the units still `kind: deny`): a JSON deny and a `denied` row."""
    uid, cmd = _ASK_BY_LAYER[layer]
    root, proj, hooks, compiled = _first_deny_sandbox()
    text = compiled[uid]["text"].strip()
    agent = _FORMS[form]
    env_in = u.tool_env(proj, f"l351-{layer}-{form}", "PreToolUse", "Bash", {"command": cmd},
                        cwd=proj, **agent)
    n0 = len(u.ledger_rows(u.ledger_path(root))[0])
    f0 = len(u.failure_rows(root))
    res = u.fire_every_entry(root, hooks, env_in)
    assert res, f"{layer}/{form}: the render has no PreToolUse dispatcher entry for the call"
    for r in res:
        assert b'"deny"' not in r.stdout, f"{layer}/{form}: an entry denied: {r.stdout[:600]!r}"
    out = u.delivered(res, f"{layer}/{form}")
    assert out is not None, f"{layer}/{form}: nothing answered `{cmd}`"
    assert out.get("hookEventName") == "PreToolUse", out
    assert out.get("permissionDecision") == "ask", (layer, form, out)
    reason = str(out.get("permissionDecisionReason"))
    assert f"[rmx rule: {uid}]\n{text}" in reason, (
        f"{layer}/{form}: the reason is not {uid}'s label and whole text:\n{reason[:1200]}")
    assert re.search(r"(?m)^[ \t]*Instead:", reason), reason
    rows = [x for x in u.ledger_rows(u.ledger_path(root))[0][n0:] if x.get("unit") == uid]
    assert [(x.get("outcome"), x.get("type"), x.get("agent_id"), x.get("agent_type"))
            for x in rows] == [("asked", "ask", agent.get("agent_id"),
                                agent.get("agent_type"))], rows
    assert u.failure_rows(root)[f0:] == [], u.failure_rows(root)[f0:]


SCRATCH_ENV = "RMX_INSTRUCTIONS_SCRATCH_ROOTS"

# L341 (2), bug-380 P11: case -> (knob: None = the production default (unset) | "sr" = the one
# scratch dir `{sr}`, cases (as `_b`, each judged by its unit)). The sandbox (`proj`, a store
# tree) is under `/private/tmp/rmx-*`, a temp root.
_SCRATCH = {
    # THE production-default test: a store tree whose resolved path is under a temp root is a
    # scratch store, so neither store unit fires there
    "default": (None, [("add-all-shared-tree", _b("pass", "git add -A")),
                       ("dev-rmx-live-store", _b("pass", ".venv-eval/bin/rmx sync")),
                       # the resolved path: `/tmp/…` names the same tree as `/private/tmp/…`
                       ("add-all-shared-tree", _b("pass", "cd {tmpspelled} && git add -A",
                                                  cwd="clone"))]),
    # the knob narrows the set to `{sr}`: the project is a live tree again, a store under
    # `{sr}` is scratch, a symlink under `{sr}` to the project resolves to the project
    "narrowed": ("sr", [("add-all-shared-tree", _b("fire", "git add -A")),
                        ("dev-rmx-live-store", _b("fire", ".venv-eval/bin/rmx sync")),
                        ("add-all-shared-tree", _b("pass", "cd {sr}/p && git add -A")),
                        ("dev-rmx-live-store", _b("pass", "cd {sr}/p && .venv-eval/bin/rmx sync")),
                        ("add-all-shared-tree", _b("fire", "cd {sr}/link && git add -A",
                                                   cwd="clone")),
                        # the set is read from the hook process, never the command's words
                        ("add-all-shared-tree", _b("fire", "TMPDIR={proj} git add -A")),
                        ("dev-rmx-live-store", _b("fire", "TMPDIR={proj} .venv-eval/bin/rmx sync")),
                        # bug-660 / bug-662 (A1 on L591): window 1's over-blocks, a target whose
                        # leading `$NAME` the line binds only to paths under `{sr}`
                        ("add-all-shared-tree", _b(  # bsd-0902: bound in a function body
                            "pass", "S={sr}; probe() { R=$S/f1probe-$1; mkdir -p \"$R\" && cd "
                            "\"$R\" && git init -q && git add . ; }; probe a", form="sub")),
                        ("add-all-shared-tree", _b(  # green-1m: an `&&` list, then a newline
                            "pass", "cd {clone} && M={sr}/mut && mkdir -p $M\nmk() { name=$1; "
                            "( cd $M/$name && git -c user.name=m commit -q -am mutant ); }; mk m1",
                            form="sub", cwd="clone")),
                        ("add-all-shared-tree", _b(  # perf-tuner: a `source` (accepted, A1)
                            "pass", "SP={sr}; . $SP/envrc; mkdir -p $SP/repos/f && cd "
                            "$SP/repos/f && git init -q && git add -A", form="sub")),
                        ("dev-rmx-live-store", _b(  # a mktemp template under {sr}
                            "pass", "p() { H=$(mktemp -d {sr}/h.XXXX); cd $H && "
                            ".venv-eval/bin/rmx init; }; p")),
                        # every binding must be scratch; a binder, a `..` or `$(cat …)` is not
                        ("add-all-shared-tree", _b(
                            "fire", "S={sr}; p() { S={proj}; cd $S && git add -A; }; p")),
                        ("add-all-shared-tree", _b(
                            "fire", "for S in {sr}; do cd $S && git add -A; done")),
                        ("add-all-shared-tree", _b(
                            "fire", "p() { R={sr}/../..{proj}; cd $R && git add -A; }; p")),
                        ("add-all-shared-tree", _b(
                            "fire", "p() { R=$(cat {sr}/path.txt); cd $R && git add -A; }; p")),
                        ("dev-rmx-live-store", _b(
                            "fire", "HOME={sr} RMX_HOME={sr}/.refmatrix .venv-eval/bin/rmx sync"))]),
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", list(_SCRATCH))
def test_scratch_store_under_a_temp_root(case, tmp_path):
    """L341 (2), bug-380 P11, through the generated PreToolUse command. A store tree whose
    RESOLVED path is under a temp root (`/private/tmp`, `/private/var/folders`, the hook
    process's `$TMPDIR`) is a scratch store: `where: store` is false there. `default` is the
    one case at the production default (the hook env carries no `RMX_INSTRUCTIONS_SCRATCH_ROOTS`):
    the sandbox project, under `/private/tmp`, passes `add-all-shared-tree` and
    `dev-rmx-live-store`, also through its unresolved `/tmp/…` spelling. Every other test runs
    with the sandbox's empty knob, so its stores model live trees. `narrowed`: the knob keeps
    only `{sr}`; the project fires again, a store under `{sr}` passes, a symlink under `{sr}` to
    the project fires (the resolved path), and a `TMPDIR=` prefix in the command widens nothing.
    `default` also runs `rmx install-hooks --check` at the production default: the check runs
    every local unit's fixtures (`run_fixtures`), whose `store: present` states are built under
    `mkdtemp()`, a temp root, and must still fire: the runner models a live tree
    (`decide(temp_roots=())`).
    Base `ff4e9906`: no temp-root rule, so `default` and the `{sr}/p` passes fire."""
    root, proj, hooks, compiled = _first_deny_sandbox()
    dirs = _case_dirs(proj, tmp_path)
    assert str(proj).startswith("/private/tmp/"), f"fixture: the sandbox is not under a temp root: {proj}"
    assert os.environ.get(SCRATCH_ENV) == "", "fixture: the sandbox does not set the knob empty"
    sr = tmp_path / "sr"
    assert os.path.realpath(sr).startswith(("/private/tmp/", "/private/var/folders/")), sr
    (sr / "p" / ".refmatrix").mkdir(parents=True)
    (sr / "link").symlink_to(proj, target_is_directory=True)
    dirs.update(sr=sr, tmpspelled="/tmp" + str(proj)[len("/private/tmp"):])
    knob, cases = _SCRATCH[case]
    env = u.hook_env(root, **{SCRATCH_ENV: None if knob is None else str(sr)})
    assert (SCRATCH_ENV in env) == (knob is not None), env.get(SCRATCH_ENV)
    problems = []
    if knob is None:
        out = u.out_of(u.check(root, **{SCRATCH_ENV: None}))
        for uid in ("add-all-shared-tree", "dev-rmx-live-store", "no-store-export"):
            m = re.search(r"`%s`; fixtures (\d+)/(\d+) ok" % re.escape(uid), out)
            if not m or m.group(1) != m.group(2):
                problems.append(f"{uid}: its fixtures do not all hold at the production default "
                                f"({m.group(0) if m else 'no fixture line'})")
        problems += [ln for ln in out.splitlines() if "fixture FAILED" in ln]
    for n, (uid, c) in enumerate(cases):
        first = compiled[uid]["text"].strip().splitlines()[0][:40]
        problems += [f"{uid}: {p}" for p in
                     _run_case(root, proj, hooks, uid, first, n, c, dirs, env=env)]
    assert not problems, f"{case}: {len(problems)} case(s) do not hold:\n" + "\n".join(problems)


# bug-384 (c), L345 (3): case -> (TMPDIR relative to the hook's HOME, kept as a temp root?)
_TMPDIR_GUARD = {"tmpdir-root": ("/", False), "tmpdir-at-home": ("{home}", False),
                 "tmpdir-above-home": ("{home}/..", False),
                 "tmpdir-below-home": ("{home}/t", True)}


@pytest.mark.parametrize("case", list(_TMPDIR_GUARD))
def test_hook_tmpdir_guard(case, tmp_path):
    """bug-384 (c): the hook process's `$TMPDIR` is a temp root unless it resolves to `/`, to
    the hook's home, or above the home (a misset one would make every project, the dev tree
    included, a scratch store). Run as the dispatcher runs it: a child process whose env is
    the hook env (`HOME`, `TMPDIR`, the scratch knob removed), reading `hook_temp_roots()`, the
    set `decide` uses by default. No store a test can build sits outside the fixed temp roots,
    so the guard is read from the set itself, not from a decision. `tmpdir-below-home` is the
    control: a `$TMPDIR` under the home IS kept, so the three legs can be seen failing.
    Base `cea749f0`: the three legs hold; the mutants drop them one at a time."""
    import subprocess
    import sys
    home = tmp_path / "u" / "h"
    (home / "t").mkdir(parents=True)
    tmpdir, kept = _TMPDIR_GUARD[case]
    tmpdir = tmpdir.replace("{home}", str(home))
    env = h.clean_env(HOME=str(home), TMPDIR=tmpdir, **{SCRATCH_ENV: None})
    r = subprocess.run([sys.executable, "-c", "import json; from refmatrix import instructions "
                        "as I; print(json.dumps(I.hook_temp_roots()))"],
                       env=env, cwd=str(tmp_path), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    roots = json.loads(r.stdout)
    real = os.path.realpath(tmpdir)
    fixed = [os.path.realpath(x) for x in ("/private/tmp", "/private/var/folders")]
    assert roots[:2] == fixed, roots
    if kept:
        assert real in roots, f"{case}: TMPDIR={tmpdir} is not kept: {roots}"
    else:
        assert real not in roots and roots == fixed, (
            f"{case}: TMPDIR={tmpdir} (resolved {real}) is a temp root: {roots}")


def _unit_file(uid: str) -> Path:
    return LAYER_PATH[FIRST_DENIES[uid][0]] / f"{uid}.md"


def _env_cmd(fx: dict) -> str:
    return str(((fx.get("envelope") or {}).get("tool_input") or {}).get("command") or "")


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("uid", list(FIRST_DENIES))
def test_first_denies_inventory(uid):
    """task-I1.c AC-1 (in its layer), AC-8, D2, risk 3, risk 4, and the structural halves of
    AC-3 and AC-4. The unit is at its layer's path and loads; it is an `ask` with its L351
    comment line (window 1; the gate: an `inject` whose every bind is `mode: gate`) on
    PreToolUse only; its `census` names its row; a packaged unit carries its newest
    VERSIONS.json row's version (L241, bug-654); every bind has a prefilter (one
    bind without one makes EVERY PreToolUse call start Python, I1.b3 D2); compiled by a real
    `--apply`, its text is at most 600 B and carries an `Instead:` line (AC-8: all sixteen,
    the gate included). `commit-before-mutation` carries `repo:` fixtures: a fire with a
    tracked non-test file modified, a pass with a clean tree, a pass with only a file under
    `tests/` modified (AC-3). `subagent-store-write` and `add-all-shared-tree` carry a fire and
    a pass whose command starts `cd ` (AC-4).
    HEAD: no unit file."""
    from refmatrix import instructions
    layer, row, outcome = FIRST_DENIES[uid]
    path = _unit_file(uid)
    assert path.is_file(), f"{uid}: no unit file at {path} (layer {layer})"
    unit = instructions.load_unit(path)
    assert unit.id == uid, (path, unit.id)
    fm, _ = u.frontmatter(path)
    if outcome == "gate":
        assert unit.kind == "inject" and all(b.get("mode") == "gate" for b in unit.bind), (
            f"{uid}: L243 makes it a gate (deny once, the retry passes): {unit.kind} {unit.bind}")
    elif outcome == "deny":
        # L591: promoted from window 1's `ask`; the unit names the ruling right above `kind`
        assert unit.kind == "deny", (uid, unit.kind, outcome)
        assert re.search(r"(?m)^unit:\n  # L591\b.*\n(  # .*\n)*  kind: deny$",
                         path.read_text(encoding="utf-8")), (
            f"{uid}: no `# L591 …` comment right above `kind: deny`")
    else:
        # L351: window 1 installs the denies as `ask`; the unit says why and how it goes back
        assert unit.kind == outcome == "ask", (uid, unit.kind, outcome)
        assert re.search(r"(?m)^unit:\n  # L351: .*\bdeny\b.*\n  kind: ask$",
                         path.read_text(encoding="utf-8")), (
            f"{uid}: no `# L351: …` line (the promotion rule) right above `kind: ask`")
    assert {b.get("event") for b in unit.bind} == {"PreToolUse"}, (uid, unit.bind)
    assert row in (fm["unit"].get("census") or []), (
        f"{uid}: `census` does not name {row}: {fm['unit'].get('census')}")
    if layer in ("T", "P"):
        want_v = u.released_version(path.relative_to(u.TEMPLATES).as_posix())
        assert str((fm.get("metadata") or {}).get("version")) == want_v, (
            f"{uid}: a packaged unit carries metadata.version {want_v} (D2, L241): "
            f"{fm.get('metadata')}")
    nopre = [i for i, b in enumerate(unit.bind) if not b.get("prefilter")]
    assert not nopre, f"{uid}: bind(s) {nopre} have no prefilter; every call would start Python"

    root, proj, _hooks, compiled = _first_deny_sandbox()
    assert uid in compiled, f"{uid}: not in the compiled table"
    text = compiled[uid]["text"]
    assert len(text.encode("utf-8")) <= 600, (
        f"{uid}: AC-8: the text is {len(text.encode())} B; at most 600 B")
    assert re.search(r"(?m)^[ \t]*Instead:", text), f"{uid}: AC-8: no `Instead:` line:\n{text}"

    fx = unit.fixtures
    assert fx.get("fire") and fx.get("pass"), (uid, fx)
    if uid == "commit-before-mutation":
        def dirty_of(f):
            return list((f.get("repo") or {}).get("dirty") or [])
        fires = [f for f in fx["fire"] if "repo" in f]
        passes = [f for f in fx["pass"] if "repo" in f]
        assert any(d and any(p.startswith("src/") for p in d)
                   for d in map(dirty_of, fires)), (
            f"AC-3 / L290 (6): no `fire` with another tracked src/ file modified: {fires}")
        assert any(not dirty_of(f) and int(f["repo"].get("commits") or 0) >= 1
                   for f in passes), f"AC-3: no `pass` with a clean committed tree: {passes}"
        assert any(dirty_of(f) and all(p.startswith("tests/") for p in dirty_of(f))
                   for f in passes), f"AC-3: no `pass` with only tests/ modified: {passes}"
    if uid == "subagent-store-write":
        # bug-389: the user-level-store binds repeat bind 0's command and verb list; a verb
        # added to one list only would leave the global stores open for it
        head = unit.bind[0]["match"]["command"]
        drift = [i for i, b in enumerate(unit.bind)
                 if not (b.get("match") or {}).get("command", "").startswith(head)]
        assert not drift, f"{uid}: bind(s) {drift} do not start with bind 0's command"
    if uid in ("subagent-store-write", "add-all-shared-tree"):
        for side in ("fire", "pass"):
            assert any(_env_cmd(f).lstrip().startswith("cd ") for f in fx[side]), (
                f"{uid}: AC-4: no `{side}` envelope whose command starts `cd <dir> &&`")


def test_practice_tdd_pack():
    """task-I1.c D2: `practices/tdd/practice.md` is the pack's GMD index (id `practice-tdd`),
    one anchor per unit, its two slots named (`test-run`, `proof`) and each unfilled slot
    marked with the task that fills it (H1.d supplies the runner and the test paths); it lints
    with zero errors.
    HEAD: no file."""
    import subprocess
    import sys
    p = u.TEMPLATES / "practices" / "tdd" / "practice.md"
    assert p.is_file(), f"D2: no {p}"
    fm, body = u.frontmatter(p)
    assert fm.get("gmd") == "0.1" and fm.get("id") == "practice-tdd", fm
    for uid in ("test-output-to-file", "no-skipped-groups", "commit-before-mutation"):
        assert "{#" + uid + "}" in body, f"D2: no anchor {{#{uid}}} in {p.name}"
    for slot in ("test-run", "proof"):
        assert slot in body, f"D2: the slot `{slot}` is not named in {p.name}"
    assert "H1.d" in body, f"D2: the unfilled slots are not marked with the task that fills them"
    lint = u.REPO / "tools" / "gmd" / "lint.py"
    r = subprocess.run([sys.executable, str(lint), str(p)], capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, f"{p.name} does not lint clean:\n{r.stdout}{r.stderr}"


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("uid", sorted(set(LOCAL_FIRST_DENIES)
                                       | {u.frontmatter(p)[0].get("id")
                                          for p in u.checkout_local_files()
                                          if u._unit_bearing(p)}))
def test_this_checkouts_local_units(uid, tmp_path):
    """task-I1.c AC-1 (local units): this checkout's `.claude/` layer compiles (every local unit
    of it, with a real `--apply` in a sandbox project), and each of `uid`'s `fire` / `pass`
    envelopes goes through the runner and then through the generated command, as
    `test_packaged_unit_fixtures` does for packaged units. Parametrized over the eleven local
    units the spec names plus any other local unit file of the checkout (it runs in a clone).
    HEAD: no `.claude/triggers/`."""
    from refmatrix import instructions
    hits = [p for p in u.checkout_local_files()
            if u._unit_bearing(p) and u.frontmatter(p)[0].get("id") == uid]
    assert len(hits) == 1, (f"{uid}: want one local unit file in {u.CHECKOUT_LOCAL}; "
                            f"found {hits}")
    path = hits[0]
    unit = instructions.load_unit(path)
    results = instructions.run_fixtures(unit)
    assert results, f"{uid}: no fixtures"
    bad = [(x.side, x.index, x.reason) for x in results if not x.ok]
    assert not bad, f"{uid}: fixtures fail through the runner: {bad}"
    for res in results:
        if res.side == "fire":
            # L351: the ten local denies fire `ask` in window 1; lead-writes-src stays a gate
            want = FIRST_DENIES.get(uid, ("", "", None))[2]
            if want:
                assert res.outcome == want, (uid, res)
            # task-I1.v (L284): lane-verify-gate is a context inject now (CONTEXT_VERIFIED on)
            if uid in _OUTCOME_BY_ID:
                assert res.outcome in _OUTCOME_BY_ID[uid], (uid, res, _OUTCOME_BY_ID[uid])
            # task-I1.e AC-8 (kept at the I1.d rebase; its own test of this name merged into
            # this one): a local check's `fire` envelope gives `check`.
            if unit.kind == "check":
                assert res.outcome == "check", (uid, res)
        elif unit.kind == "check":
            assert not res.outcome, (uid, res)
        _through_the_command(path, unit, res.side, res.index, res.outcome,
                             tmp_path / f"{res.side}{res.index}")


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["no-repo", "corrupt-config"])
def test_commit_before_mutation_git_state(case, tmp_path):
    """GREEN's flag 1 (L288). `commit-before-mutation`'s `git-dirty` state, read by the
    generated dispatcher for a ch-bsd Edit: outside any git repo (`git` says `not a
    git repository`) the rule does not apply, so nothing is printed and no failure is counted;
    in a repo whose `.git/config` is not parseable (`git` exits 128 with `bad config line`)
    the call is allowed and ONE failure is counted. (The row's 200-char cause cap cuts the git
    message after the command and path, so the row cannot be read for which error it was: a
    trap for the lead.)
    6a2f837b: `no-repo` counts a failure."""
    root, proj, hooks, compiled = _first_deny_sandbox()
    d = tmp_path / case
    if case == "no-repo":
        d.mkdir()
        u.no_store_above(d)
    else:
        u.make_repo(d)
        (d / ".git" / "config").write_text("[core\n\tbroken = = =\n")
    target = d / "src" / "refmatrix" / "cli.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x = 1\n")
    ti = {"file_path": str(target), "old_string": "x = 1", "new_string": "x = 2"}
    env_in = u.tool_env(proj, "i1c-flag1-" + case, "PreToolUse", "Edit", ti, cwd=d,
                        **_FORMS["tester"])
    f0 = len(u.failure_rows(root))
    r = u.fire_dispatch(root, hooks, env_in, timeout=60)
    fails = u.failure_rows(root)[f0:]
    u.assert_not_blocked(r, case)
    if case == "no-repo":
        assert r.stdout.strip() == b"", r.stdout[:300]
        assert fails == [], f"flag 1: a file outside any repo counted a failure: {fails}"
        return
    assert len(fails) == 1, f"flag 1: a corrupt repo must still be counted once: {fails}"
    # L289 (2), RED's fold trap 2: git's error comes first, inside the 200-char cap (kills C1,
    # the cause back in the old command-first order)
    want = "commit-before-mutation: git exit 128: fatal: bad config line"
    assert want in str(fails[0].get("stderr")), fails[0]


@pytest.mark.repo_guard("code", "process")
def test_lead_writes_src_gate_passes_on_the_retry():
    """task-I1.c AC-6 (L243: R134 is a gate). The main session's Edit of the store tree's
    `src/` through the generated command: the first call is denied with the unit's text, the
    same call again passes (nothing printed), and the ledger shows `gated` then
    `suppressed_once` for the unit.
    HEAD: no unit."""
    root, proj, hooks, compiled = _first_deny_sandbox()
    assert "lead-writes-src" in compiled, "lead-writes-src is not in the compiled table"
    first = compiled["lead-writes-src"]["text"].strip().splitlines()[0][:40]
    (proj / "src" / "refmatrix").mkdir(parents=True, exist_ok=True)
    (proj / "src" / "refmatrix" / "cli.py").write_text("x = 1\n")
    ti = {"file_path": str(proj / "src" / "refmatrix" / "cli.py"), "old_string": "x = 1",
          "new_string": "x = 2"}
    n0 = len(u.ledger_rows(u.ledger_path(root))[0])
    r1 = u.fire_dispatch(root, hooks, u.tool_env(proj, "i1c-ac6", "PreToolUse", "Edit", ti),
                         timeout=60)
    u.assert_denied(r1, first)
    r2 = u.fire_dispatch(root, hooks, u.tool_env(proj, "i1c-ac6", "PreToolUse", "Edit", ti),
                         timeout=60)
    u.assert_nothing(r2, "AC-6: the retry")
    got = [x.get("outcome") for x in u.ledger_rows(u.ledger_path(root))[0][n0:]
           if x.get("unit") == "lead-writes-src"]
    assert got == ["gated", "suppressed_once"], got


# ---- AC-7 / AC-11: the replay record (a guard on the spec's stated rule) ---------------------

REPLAY_RECORD = u.REPO / "workflow" / "measurements" / "instruction-replay.md"
# Units whose replay count is an upper bound: the ring cannot see `who` (the agent) or a `when`
# state at the time of the call (AC-11).
_UPPER_BOUND = ("subagent-store-write", "lead-writes-src", "version-edit",
                "commit-before-mutation")


def _replay_record_problems(text: str) -> "list[str]":
    """What the record lacks under the format these tests pin (RED trap, for the lead's
    ruling): one section per unit, anchored `{#<unit id>}`, holding `scanned <n>` and
    `hits <n>`; a section with hits names a sha256 prefix (12+ hex) and a `verdict`;
    `version-edit` names `new_string` and `content` as unmeasurable and says the Edits and
    Writes were read by hand; a who-bound or stateful unit says its count is an upper bound."""
    from refmatrix.instructions import section
    out = []
    for uid in FIRST_DENIES:
        sec = section(text, uid)
        if sec is None:
            out.append(f"{uid}: no section anchored {{#{uid}}}")
            continue
        low = sec.lower()
        sc = re.search(r"\bscanned\b\D{0,4}(\d[\d,]*)", low)
        hi = re.search(r"\bhits\b\D{0,4}(\d[\d,]*)", low)
        if not sc or not hi:
            out.append(f"{uid}: no `scanned <n>` / `hits <n>`")
            continue
        if int(hi.group(1).replace(",", "")) > 0:
            if not re.search(r"\b[0-9a-f]{12,64}\b", sec):
                out.append(f"{uid}: hits but no sha256 of a hit")
            if "verdict" not in low:
                out.append(f"{uid}: hits but no verdict")
        if uid == "version-edit":
            if not ("unmeasurable" in low and "new_string" in sec and "content" in sec
                    and "by hand" in low):
                out.append(f"{uid}: AC-11: `new_string` / `content` not named unmeasurable, "
                           "or the Edits and Writes not read by hand")
        if uid in _UPPER_BOUND and "upper bound" not in low:
            out.append(f"{uid}: AC-11: the count is not said to be an upper bound")
    return out


def _planted_record(drop: str = "", hits_without_verdict: str = "") -> str:
    parts = ["# Replay {#root}\n"]
    for uid in FIRST_DENIES:
        if uid == drop:
            continue
        body = "scanned 1200, hits 0."
        if uid == hits_without_verdict:
            body = "scanned 1200, hits 2: 3f9a0c1d2e4b, 77aa00bb11cc."
        if uid == "version-edit":
            body += " unmeasurable: new_string and content; every Edit and Write read by hand."
        if uid in _UPPER_BOUND:
            body += " The count is an upper bound."
        parts.append(f"## {uid} {{#{uid}}}\n\n{body}\n")
    return "\n".join(parts)


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["record", "planted-good", "planted-missing-unit",
                                  "planted-hit-without-verdict"])
def test_replay_record_covers_first_denies(case):
    """task-I1.c AC-7, AC-11: `workflow/measurements/instruction-replay.md` holds, per unit,
    the events scanned and the hits; a hit has its hash and a verdict; `version-edit` names its
    unmeasurable binds; every who-bound or stateful unit says its count is an upper bound. The
    planted records prove the check fails (CLAUDE.md #test-discipline rule 5).
    HEAD: no record."""
    if case == "record":
        assert REPLAY_RECORD.is_file(), f"AC-7: no replay record at {REPLAY_RECORD}"
        probs = _replay_record_problems(REPLAY_RECORD.read_text(encoding="utf-8"))
        assert not probs, "AC-7 / AC-11:\n" + "\n".join(probs)
        return
    if case == "planted-good":
        assert _replay_record_problems(_planted_record()) == []
        return
    if case == "planted-missing-unit":
        probs = _replay_record_problems(_planted_record(drop="hub-start"))
        assert probs and all("hub-start" in p for p in probs), probs
        return
    probs = _replay_record_problems(_planted_record(hits_without_verdict="find-from-root"))
    assert probs == ["find-from-root: hits but no verdict"], probs


# ---- L329 (2) G1: a plain markdown file with an `id:` keeps its path name --------------------

_PLAIN_WITH_ID = '---\nid: readme\ntitle: "{title}"\n---\n\n# {title}\n\nNot a GMD file.\n'


def _docs_by_path(root: Path, paths: "list[Path]") -> "dict[str, list[str]]":
    """{resolved path: [doc names]} of the `kind='doc'` entities at `paths`."""
    from refmatrix.store import Store
    want = {str(p.resolve()) for p in paths}
    s = Store(root)
    s.init()
    try:
        rows = s._connect().execute(
            "SELECT name, path FROM entities WHERE kind = 'doc' AND path IS NOT NULL").fetchall()
    finally:
        s.close()
    out: "dict[str, list[str]]" = {w: [] for w in want}
    for name, path in rows:
        rp = str(Path(path).resolve())
        if rp in out:
            out[rp].append(name)
    return out


def test_a_plain_markdown_file_keeps_its_path_name():
    """L329 (2), i1d-r1-G1 (mutant 11ab57f3: `markdown_doc_name`'s `if "gmd" in fm:` →
    `if True:`). Two plain .md files whose frontmatter has `id: readme` and no `gmd:` are synced
    through `rmx sync` on a sandbox daemon: each stays one doc named by its project path, and
    the two stay two docs. Only a GMD file is named by its id (bug-334); a plain file that
    happens to carry `id:` would otherwise merge with every other file of that id (the README
    collision `ingest_gmd._lenient_doc_id` warns about)."""
    root, proj = u.sandbox()
    files = [proj / "docs" / "a" / "README.md", proj / "docs" / "b" / "README.md"]
    for i, f in enumerate(files):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(_PLAIN_WITH_ID.format(title=f"Readme {i}"), encoding="utf-8")
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0")
    try:
        from refmatrix import daemon as daemon_mod
        assert daemon_mod.ping(root, timeout=5, retries=0), "the sandbox daemon does not answer"
        r = u.rmx(root, "sync", *[a for f in files for a in ("--files", str(f))],
                  "--project-root", str(proj), timeout=300)
        assert r.returncode == 0, f"`rmx sync`: {u.out_of(r)}"
    finally:
        d.stop()
    got = _docs_by_path(root, files)
    want = {str(f.resolve()): [f.relative_to(proj).as_posix()] for f in files}
    assert got == want, (
        f"plain .md files with `id: readme` are not one path-named doc each: {got}")


# ---- L329 (3) S1: a path ref to an authored GMD doc resolves ---------------------------------

_SDOC = ('---\ngmd: "0.1"\nid: sdoc\ntitle: "S1 fixture"\ntags: [l329]\n---\n\n'
         "# S1 fixture {#root}\n\nIntro.\n\n## Section {#sec}\n\nSection text.\n")


@pytest.mark.parametrize("route", ["context", "link"])
def test_a_path_ref_resolves_to_its_gmd_doc(route):
    """L329 (3), i1d-r1-S1: after bug-334 a GMD doc is named by its id, and the path ref the
    user types still reaches it (`_lenient_doc_id`'s promise): `rmx context docs/sdoc.md`
    anchors on the doc (not the grep floor), and `rmx link sdoc#sec docs/sdoc.md` resolves the
    entity end. Through a sandbox daemon, after a real `rmx sync`."""
    root, proj = u.sandbox()
    doc = proj / "docs" / "sdoc.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(_SDOC, encoding="utf-8")
    d = h.SandboxDaemon(root, RMX_NO_EMBED_WARMUP="1", RMX_RERANK="0")
    try:
        from refmatrix import daemon as daemon_mod
        assert daemon_mod.ping(root, timeout=5, retries=0), "the sandbox daemon does not answer"
        r = u.rmx(root, "sync", "--files", str(doc), "--project-root", str(proj), timeout=300)
        assert r.returncode == 0, f"`rmx sync`: {u.out_of(r)}"
        res = daemon_mod.call(root, "snapshot", {"force": True}, timeout=120, retries=0)
        assert res.get("ok"), f"fixture: snapshot failed: {res}"
        if route == "context":
            r = u.rmx(root, "context", "docs/sdoc.md", "--format", "json", timeout=120)
            assert r.returncode == 0, u.out_of(r)
            out = json.loads(r.stdout)
            anchor = out.get("anchor")
            assert anchor and str(anchor.get("path") or "").endswith("docs/sdoc.md"), (
                f"`rmx context docs/sdoc.md` does not anchor on the doc: anchor {anchor}")
        else:
            r = u.rmx(root, "link", "sdoc#sec", "docs/sdoc.md", timeout=120)
            assert r.returncode == 0, f"`rmx link sdoc#sec docs/sdoc.md`: {u.out_of(r)}"
            assert "linked" in u.out_of(r), u.out_of(r)
    finally:
        d.stop()



# ---- task-H1.c3: supersede and amend (#d12, AC-19, AC-20), parameters (#d13, AC-21) ---------
#
# The target pack is a PACKAGED pack of the child's release (`u.ship_pack` into an overlay
# package), so each case reaches D12 / D13 with a pack the release already knows; the local
# pack path (D10) is AC-16's and AC-17's. `fixture-amend` holds the deny `fixp-deny`
# (`test-run`), the gate `fixp-gate` (`dispatch`) and the check `fixp-check` (`completion`,
# `run: exit 1`). Each case selects it in a composed project with the empty roster, adds the
# project's own unit carrying `rel: supersedes` or `rel: amends` to
# `practice-fixture-amend#<unit>`, and runs `rmx install-hooks --apply` with the instructions
# option on. The amended deny is judged through the generated dispatcher; the check exception
# through `rmx rules check --on commit` (task-I1.e's runner).

_C3_SESSION = "h1c3amend01"
_AMEND_PACK = "fixture-amend"
_PARAM_PACK = "fixture-param"
_AMEND = "rel: amends -> [[practice-fixture-amend#{}]]"
_SUPERSEDE = "rel: supersedes -> [[practice-fixture-amend#{}]]"
_MY_TEXT = "MY-AMEND-TEXT: and name the rollback plan."
_MY_DENY_TEXT = "MY-ZAP-TEXT: the project's own zapme rule.\nInstead: run `zapme --plan`."
_PARAM_SHIPS = ("rules/stack-fixlang.md", "rules/stack-fixlang-web.md")
_RUNNER_UNIT = "fixp-runner"


def _fixp_units(**more) -> "dict[str, str]":
    return {"triggers/fixp-deny.md": u.unit_md("fixp-deny", u.zap_deny(), u.FIXP_DENY_TEXT),
            "triggers/fixp-gate.md": u.unit_md("fixp-gate", u.ship_gate(), u.FIXP_GATE_TEXT),
            **more}


def _runner_unit() -> str:
    """D13's unit: `needs: [test-runner]`, `{{test-runner}}` in its pattern and its text."""
    runner = dict(u.zap_deny(fire=("fixtest -q",), passes=("ls -q",)), needs=["test-runner"])
    runner["bind"][0]["match"] = {"command": "^{{test-runner}}( |$)"}
    runner["bind"][0]["prefilter"] = "{{test-runner}}"
    return u.unit_md(_RUNNER_UNIT, runner, "FIXP-RUNNER-TEXT: run the runner through tee.\n"
                     "Instead: `{{test-runner}} 2>&1 | tee run.log`.")


@pytest.fixture(scope="module")
def _c3_site(tmp_path_factory) -> str:
    """A refmatrix that also ships the fixture stack `fixlang` (supplies `fixtest`), the
    framework `fixlang-web` on it (supplies `fixtest --web`), and the packaged practices
    `fixture-amend` (AC-19, AC-20) and `fixture-param` (AC-21)."""
    pp = u.overlay_pythonpath(u.build_overlay_site(tmp_path_factory.mktemp("c3-site"),
                                                   ships=_PARAM_SHIPS))
    check = u.check_unit_md("fixp-check", "commit", "exit 1", u.FIXP_CHECK_TEXT)
    u.ship_pack(pp, _AMEND_PACK, slots=dict(u.fixp_slots(), completion=["fixp-check"]),
                units=_fixp_units(**{"checks/fixp-check.md": check}))
    u.ship_pack(pp, _PARAM_PACK,
                slots=dict(u.fixp_slots(), **{"test-run": ["fixp-deny", _RUNNER_UNIT]}),
                units=_fixp_units(**{f"triggers/{_RUNNER_UNIT}.md": _runner_unit()}))
    return pp


def _deny_amendment(uid: str, bind: dict, *, fire=("zapme --all",),
                    passes=("zapme --dry-run",), target: str = "fixp-deny",
                    edge: str = _AMEND) -> "tuple[str, str]":
    unit = {"kind": "deny", "bind": [bind], "census": ["R995"],
            "fixtures": {"fire": [u._bash_envelope(c) for c in fire],
                         "pass": [u._bash_envelope(c) for c in passes]}}
    return f"triggers/{uid}.md", u.unit_md(uid, unit, "", rel_lines=(edge.format(target),))


def _amend_case(case: str) -> "tuple[dict[str, str], list[tuple[str, ...]] | None]":
    """(the project's own files under .claude/, the token groups of a refusal; None when the
    case is accepted)."""
    if case == "superseded":
        unit = u.zap_deny(fire=("zapme --all",))
        return {"triggers/my-zap.md": u.unit_md(
            "my-zap", unit, _MY_DENY_TEXT, rel_lines=(_SUPERSEDE.format("fixp-deny"),))}, None
    if case in ("amended-text", "amended-text-edge-attrs"):
        # amended-text-edge-attrs (35.0 A15, bug-652): SPEC section 5 allows an attribute tail
        # on a `rel:` line, and `PRACTICE_EDGE_RE` ended at `]]`, so an attributed amends edge
        # was not read and its line stayed in the served text.
        unit = {"kind": "inject", "census": ["R994"],
                "fixtures": u.ship_gate()["fixtures"]}
        edge = _AMEND.format("fixp-gate")
        if case == "amended-text-edge-attrs":
            edge += " {row=L1}"
        return {"triggers/my-gate-more.md": u.unit_md(
            "my-gate-more", unit, _MY_TEXT, rel_lines=(edge,))}, None
    if case == "amended-deny":
        rel, text = _deny_amendment("my-zap-dry", {"unless": "--dry-run"})
        return {rel: text}, None
    if case == "refused-event":
        rel, text = _deny_amendment("my-zap-dry", {"event": "PostToolUse",
                                                   "unless": "--dry-run"})
        return {rel: text}, [("event",), ("amend",)]
    if case == "refused-tool":
        rel, text = _deny_amendment("my-zap-dry", {"tool": "Edit", "unless": "--dry-run"})
        return {rel: text}, [("tool",), ("amend",)]
    if case == "refused-no-packaged-fire":
        # every one of fixp-deny's own `fire` envelopes is excepted: a replacement, not an
        # amendment (M19)
        rel, text = _deny_amendment("my-zap-dry", {"unless": "zapme"}, fire=(),
                                    passes=("zapme --all",))
        return {rel: text}, [("fire",), ("replacement", "supersede")]
    if case == "refused-supersede-other-kind":
        return {"triggers/my-zap.md": u.unit_md(
            "my-zap", u.ship_gate(), _MY_TEXT,
            rel_lines=(_SUPERSEDE.format("fixp-deny"),))}, [("kind",), ("supersede",)]
    if case == "refused-target-gone":
        rel, text = _deny_amendment("my-zap-dry", {"unless": "--dry-run"},
                                    target="no-such-unit")
        return {rel: text}, [("no-such-unit",), ("amend",)]
    if case == "refused-prefilter":
        # AC-34 (b): the prefilter is the target's
        rel, text = _deny_amendment("my-zap-dry", {"prefilter": "zapme", "unless": "--dry-run"})
        return {rel: text}, [("prefilter",)]
    if case == "refused-mode":
        rel, text = _deny_amendment("my-zap-dry", {"mode": "gate", "unless": "--dry-run"})
        return {rel: text}, [("mode",)]
    if case == "refused-text-over-size":
        # AC-34 (c): the appended sum over the inject's 2,000 B
        unit = {"kind": "inject", "census": ["R994"], "fixtures": u.ship_gate()["fixtures"]}
        return {"triggers/my-gate-more.md": u.unit_md(
            "my-gate-more", unit, "M" * 1990, rel_lines=(_AMEND.format("fixp-gate"),))}, [
            ("size",), ("2,000", "2000")]
    if case == "refused-not-practice":
        # AC-34 (d): only a practice unit is amended
        rel, text = _deny_amendment("my-zap-dry", {"unless": "--dry-run"},
                                    target="root", edge="rel: amends -> [[hub-start#{}]]")
        return {rel: text}, [("practice",)]
    if case == "amend-fixture-fails":
        # AC-34 (a): its pass envelope fires the MERGED unit (no `unless` covers it)
        rel, text = _deny_amendment("my-zap-dry", {"unless": "--dry-run"},
                                    passes=("zapme --all",))
        return {rel: text}, None
    if case == "refused-target-inactive":
        # tdd is not selected here (practices: [fixture-amend]): not an active pack
        rel, text = _deny_amendment("my-zap-dry", {"unless": "--dry-run"},
                                    target="test-output-to-file",
                                    edge="rel: amends -> [[practice-tdd#{}]]")
        return {rel: text}, [("practice-tdd", "tdd"), ("active",)]
    raise AssertionError(case)


def _c3_apply(root: Path, **extra):
    return u.rmx(root, *u.APPLY_ARGS, "--instructions", ",".join(u.DISPATCH_EVENTS),
                 timeout=180, **extra)


_AMEND_CASES = ["superseded", "amended-text", "amended-text-edge-attrs", "amended-deny",
                "refused-event", "refused-tool",
                "refused-no-packaged-fire", "refused-supersede-other-kind",
                "refused-target-gone", "refused-target-inactive",
                # bsd-h1c3-early S7 (AC-34)
                "refused-prefilter", "refused-mode", "refused-text-over-size",
                "refused-not-practice", "amend-fixture-fails"]


# Amendment 2 (`#wiring-after-295`): `rmx rules check`'s TEXT report (`cli/admin_cmds.py`,
# after 29.5's move) lists the verb's `skipped` beside `failed` and `passed`.
@pytest.mark.parametrize("case", _AMEND_CASES + [
    "check-exception", "check-exception-text", "check-exception-not-taken"])
def test_practice_amendments(case, _c3_site):
    """task-H1.c3 AC-19 (#d12). Superseded: the pack's unit is absent from the compiled file,
    the local one present, `--check` prints the pair. Amended text: appended to the pack
    unit's text. Amended deny: through the generated dispatcher the excepted envelope passes
    and another still fires. Refused (`--apply` exits non-zero, names the file and the rule,
    writes nothing): an amendment that changes `event` or `tool`; one after which no packaged
    `fire` envelope fires (M19); a superseding unit of another kind; a target the pack no
    longer holds; a target in a pack that is not active.
    AC-20 (`check-exception*`, needs I1.e): a check's amendment is an exception test. Through
    `rmx rules check --on commit`: its `run` exiting 0 skips the pack's check, and the skip is
    counted and printed; exiting non-zero, the pack's check runs (and fails here).
    M20 (a superseded pack unit still compiled) fails `superseded`."""
    pp = {"PYTHONPATH": _c3_site}
    if case.startswith("check-exception"):
        return _check_exception(case, pp)
    root, p = u.sandbox()
    u.compose_flags(p, practices=[_AMEND_PACK])
    r0 = _c3_apply(root, **pp)
    assert r0.returncode == 0, f"fixture: {_AMEND_PACK} alone is refused:\n{u.out_of(r0)}"
    own, refused = _amend_case(case)
    for rel, text in own.items():
        _write(p / ".claude" / rel, text)
    before = u.compiled_bytes(p)
    r = _c3_apply(root, **pp)
    out = u.out_of(r)
    if refused is not None:
        assert r.returncode != 0, f"D12: --apply accepted {case}:\n{out}"
        err = r.stderr or ""
        files = [p / ".claude" / rel for rel in own]
        assert [f for f in files if str(f) in err or str(f.relative_to(p)) in err], (
            f"D12: stderr does not name the project's unit {list(own)}:\n{err}")
        rest = err
        for f in files:
            rest = rest.replace(str(f), "").replace(str(f.relative_to(p)), "")
        for group in refused:
            assert any(t.lower() in rest.lower() for t in group), (
                f"D12: stderr does not name the rule ({' | '.join(group)}):\n{err}")
        assert u.compiled_bytes(p) == before, "a refused --apply changed the compiled file"
        return
    assert r.returncode == 0, f"D12: --apply refused {case}:\n{out}"
    units = u.compiled_units(p)
    c = u.check(root, **pp)
    cout = u.out_of(c)
    if case == "amend-fixture-fails":
        assert c.returncode == 1 and u.lines_with(cout, "FAILED", "my-zap-dry.md"), (
            f"AC-34 (a): the amendment's pass envelope fires the merged unit, and --check does "
            f"not fail naming it:\n{cout}")
        return
    assert c.returncode == 0, f"--check is not clean after --apply ({case}):\n{cout}"
    if case == "superseded":
        assert "fixp-deny" not in units, "M20: the superseded fixp-deny is still compiled"
        assert "my-zap" in units, f"the superseding my-zap is not compiled: {sorted(units)}"
        assert u.lines_with(cout, "fixp-deny", "my-zap"), (
            f"D14: --check does not print the superseded pair on one line:\n{cout}")
    elif case in ("amended-text", "amended-text-edge-attrs"):
        text = units["fixp-gate"]["text"]
        assert "FIXP-GATE-TEXT" in text and _MY_TEXT in text, (
            f"D12: the amendment is not appended to fixp-gate's text: {text!r}")
        assert "rel:" not in text, (
            f"35.0 A15 (bug-652): a `rel:` line is left in the served text: {text!r}")
        assert text.index("FIXP-GATE-TEXT") < text.index("MY-AMEND-TEXT"), text
        assert "my-gate-more" not in units, "the text amendment is compiled as its own unit"
        assert u.lines_with(cout, "fixp-gate", "my-gate-more"), (
            f"D14: --check does not print the amended pair on one line:\n{cout}")
    else:
        hooks = u.settings_hooks(p)
        u.assert_nothing(u.fire_dispatch(root, hooks, u.bash_env(p, _C3_SESSION,
                                                                 "zapme --dry-run all"),
                                         **pp),
                         "D12: the excepted envelope")
        u.assert_denied(u.fire_dispatch(root, hooks, u.bash_env(p, _C3_SESSION,
                                                                "zapme --all"), **pp),
                        "FIXP-DENY-TEXT")
        assert u.lines_with(cout, "fixp-deny", "my-zap-dry"), (
            f"D14: --check does not print the amended pair on one line:\n{cout}")


def _check_exception(case: str, pp: dict) -> None:
    root, p = u.sandbox()
    # the exception exits 0 (taken: fixp-check skipped) in both the JSON and the text case
    run = "exit 1" if case == "check-exception-not-taken" else "true"
    exc = u.check_unit_md("my-check-skip", "commit", run, "MY-CHECK-SKIP: an exception test.",
                          binds=[])
    head, sep, body = exc.partition("\n---\n")
    exc = head + sep + body.replace("{#root}\n", "{#root}\n\n" + _AMEND.format("fixp-check")
                                    + "\n", 1)
    _write(p / ".claude" / "checks" / "my-check-skip.md", exc)
    u.compose_flags(p, practices=[_AMEND_PACK])
    u.checks_repo(root, p, {"a.txt": "a\n"}, **pp)
    if case == "check-exception":
        # through the verb's JSON: the skip is counted, with its reason; nothing failed
        r = u.rmx(root, "rules", "check", "--on", "commit", "--json", timeout=180, **pp)
        assert r.returncode == 0, (
            f"AC-20: the exception exited 0, yet the run failed:\n{u.out_of(r)}")
        res = json.loads(r.stdout)
        assert [x["id"] for x in res.get("skipped") or []] == ["fixp-check"], (
            f"AC-20: fixp-check is not reported skipped: {res}")
        assert "my-check-skip" in res["skipped"][0]["why"], res["skipped"]
        assert not res["failed"] and "my-check-skip" not in res["passed"], res
        return
    r = u.rmx(root, "rules", "check", "--on", "commit", timeout=180, **pp)
    out = u.out_of(r)
    assert "Traceback" not in out, out[-2000:]
    # AC-33 (S6): the exception is never reported as a check of its own
    assert not [ln for ln in out.splitlines() if "my-check-skip" in ln
                and re.search(r"\b(fail|pass|could not run)\b", ln)], (
        f"AC-33: the exception test is reported as a check of its own:\n{out}")
    if case == "check-exception-not-taken":
        assert r.returncode != 0, (
            f"D12: the exception exited 1, yet fixp-check did not fail:\n{out}")
        assert "FIXP-CHECK-TEXT" in out, f"AC-33: fixp-check's text is not printed:\n{out}"
        assert not [ln for ln in out.splitlines()
                    if "fixp-check" in ln and re.search(r"skip", ln, re.I)], (
            f"M22: fixp-check reads skipped though its exception exited 1:\n{out}")
        return
    assert r.returncode == 0, f"AC-20: the exception exited 0, yet the run failed:\n{out}"
    hit = [ln for ln in out.splitlines() if "fixp-check" in ln and re.search(r"skip", ln, re.I)]
    assert hit, f"AC-20: the skipped fixp-check is not printed:\n{out}"
    assert re.search(r"\b1\b", " ".join(hit)) or re.search(r"1 skipped", out), (
        f"AC-20: the skip is not counted:\n{out}")


def _param_repo(p: Path, files: "dict[str, str]") -> None:
    import subprocess
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    gid = ["-c", "user.name=h1c3", "-c", "user.email=h1c3@example.invalid",
           "-c", "commit.gpgsign=false"]
    subprocess.run(["git", *gid, "init", "-q", str(p)], check=True, capture_output=True,
                   timeout=20, env=env)
    for rel, text in files.items():
        _write(p / rel, text)
    subprocess.run(["git", *gid, "-C", str(p), "add", "--", *files], check=True,
                   capture_output=True, timeout=20, env=env)
    subprocess.run(["git", *gid, "-C", str(p), "commit", "-q", "-m", "fixture"], check=True,
                   capture_output=True, timeout=20, env=env)


@pytest.mark.parametrize("case", ["two-stacks", "stack-supplies-none", "no-supplier"])
def test_practice_parameters(case, _c3_site):
    """task-H1.c3 AC-21 (#d13). The packaged practice `fixture-param`'s unit `fixp-runner`
    lists `needs: [test-runner]` and writes `{{test-runner}}` in its pattern. Two selected
    stacks (`fixlang`, `fixlang-web`): the compiled pattern holds both values (it matches a
    run of each, and no `{{` is left). A selected stack that supplies none (`docker`, by its
    Dockerfile): printed by `--apply` and `--check`. No supplier (no stack selected): the unit
    is not compiled, `--check` prints it as inert and exits 0."""
    pp = {"PYTHONPATH": _c3_site}
    root, p = u.sandbox()
    files = {"README.md": "readme\n"}
    if case in ("two-stacks", "stack-supplies-none"):
        files["fixlang.toml"] = "name = 'app'\n"
    if case == "two-stacks":
        files["package.json"] = json.dumps({"dependencies": {"fixweb": "^1.0.0"}}) + "\n"
    if case == "stack-supplies-none":
        files["Dockerfile"] = "FROM scratch\n"
    _param_repo(p, files)
    u.compose_flags(p, practices=[_PARAM_PACK])
    r = _c3_apply(root, **pp)
    out = u.out_of(r)
    assert r.returncode == 0, f"D13: --apply refused a unit with `needs:`:\n{out}"
    c = u.check(root, **pp)
    cout = u.out_of(c)
    assert c.returncode == 0, f"D13: --check is not clean after --apply ({case}):\n{cout}"
    units_c = u.compiled_units(p)
    if case == "no-supplier":
        assert _RUNNER_UNIT not in units_c, (
            f"D13: a unit with no supplier of test-runner is compiled: {units_c[_RUNNER_UNIT]}")
        assert u.lines_with(cout, _RUNNER_UNIT, "inert"), (
            f"D13: --check does not print {_RUNNER_UNIT} as inert:\n{cout}")
        return
    assert _RUNNER_UNIT in units_c, f"D13: {_RUNNER_UNIT} is not compiled: {sorted(units_c)}"
    entry = units_c[_RUNNER_UNIT]
    assert "{{" not in json.dumps(entry), f"D13: a parameter is left unfilled: {entry}"
    pat = entry["bind"][0]["match"]["command"]
    want = ["fixtest -q"] + (["fixtest --web -q"] if case == "two-stacks" else [])
    for cmd in want:
        assert re.search(pat, cmd), f"D13: the compiled pattern {pat!r} misses {cmd!r}"
    assert not re.search(pat, "pytest -q"), f"D13: the compiled pattern {pat!r} matches pytest"
    side = p / ".claude" / "rmx-instructions.prefilter"
    assert not side.exists() or "{{" not in side.read_text(), (
        f"AC-36: the prefilter sidecar holds an unfilled parameter:\n{side.read_text()}")
    hooks = u.settings_hooks(p)
    for cmd in want:
        u.assert_denied(u.fire_dispatch(root, hooks, u.bash_env(p, "h1c3param01", cmd), **pp),
                        "FIXP-RUNNER-TEXT")
    u.assert_nothing(u.fire_dispatch(root, hooks, u.bash_env(p, "h1c3param01", "pytest -q"),
                                     **pp), "AC-36: pytest is not a fixlang runner")
    if case == "two-stacks":
        assert "web" in pat, f"D13: the second stack's value is not in the pattern: {pat!r}"
    else:
        for text in (out, cout):
            assert u.lines_with(text, "docker", "supplies"), (
                f"D13: a selected stack that supplies none is not printed:\n{text}")


# ---- task-H1.c3 AC-32 (S5, M6): every packaged pack holds the slot contract ----------------

def _pack_contract_problems(pack: Path) -> "list[str]":
    """D9 over one pack directory, read from the files (no `src/` import): the six slots named;
    every slot id a unit of the pack; every unit in a slot; a stance file within its size and
    plain; one `{#<unit-id>}` anchor per unit in `practice.md` (M6)."""
    out = []
    man = pack / "practice.md"
    if not man.is_file():
        return [f"{pack.name}: no practice.md"]
    fm, body = u.frontmatter(man)
    slots = (fm.get("practice") or {}).get("slots")
    if not isinstance(slots, dict):
        return [f"{pack.name}: practice.md has no `practice.slots` map"]
    ids = set()
    for f in sorted(pack.rglob("*.md")):
        if f.name in ("practice.md", "stance.md"):
            continue
        ufm, _ = u.frontmatter(f)
        if isinstance(ufm.get("unit"), dict):
            ids.add(ufm["id"])
    placed = set()
    for slot in u.PRACTICE_SLOTS:
        v = slots.get(slot)
        if v is None:
            out.append(f"{pack.name}: slot {slot} missing")
        elif isinstance(v, str) and v.startswith("none:"):
            continue
        elif slot == "stance":
            st = pack / v
            if not st.is_file():
                out.append(f"{pack.name}: stance file {v} missing")
                continue
            text = st.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip()
            if len(text.encode()) > u.STANCE_MAX_BYTES or re.search(r"(?m)^#|\[\[|^rel:", text):
                out.append(f"{pack.name}: stance over its size or not plain text")
        else:
            for x in v:
                if x not in ids:
                    out.append(f"{pack.name}: slot {slot} names {x}, no unit of the pack")
                placed.add(x)
    out += [f"{pack.name}: unit {x} in no slot" for x in sorted(ids - placed)]
    out += [f"{pack.name}: practice.md has no {{#{x}}} anchor" for x in sorted(ids)
            if "{#" + x + "}" not in body]
    return out


_PACK_GUARD_PLANTS = ["slot-missing", "unit-in-no-slot", "no-anchor"]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["packaged"] + [f"plant-{c}" for c in _PACK_GUARD_PLANTS])
def test_practice_packs_hold_their_contract(case, tmp_path):
    """AC-32's repo guard: every `templates/practices/*/` of this checkout holds D9's contract
    and one anchor per unit. Planted must-fail packs (a slot missing, a unit in no slot, a unit
    with no anchor) each fail it."""
    if case == "packaged":
        packs = [d for d in sorted((u.TEMPLATES / "practices").iterdir())
                 if d.is_dir() and any(f.suffix == ".md" for f in d.rglob("*"))]
        assert packs, "no packaged practice pack"
        bad = [x for d in packs for x in _pack_contract_problems(d)]
        assert not bad, f"AC-32: a packaged pack breaks the slot contract: {bad}"
        return
    plant = case[len("plant-"):]
    slots = u.fixp_slots()
    if plant == "slot-missing":
        del slots["proof"]
    if plant == "unit-in-no-slot":
        slots["test-run"] = "none: planted"
    d = u.write_pack(tmp_path / "planted", "planted", slots=slots)
    if plant == "no-anchor":
        pass                                # write_pack's manifest holds no unit anchor
    else:
        man = d / "practice.md"
        man.write_text(man.read_text() + "\n## Units {#units}\n\n### fixp-deny {#fixp-deny}\n"
                       "\n### fixp-gate {#fixp-gate}\n")
    assert _pack_contract_problems(d), f"the contract guard missed the planted {plant}"


# ---- task-H1.c3 AC-29 (ruling (d)): the SessionStart line, through `practice_lines` ---------

@pytest.mark.parametrize("case", ["startup", "resume", "compact", "clear", "active",
                                  "stale-flags", "no-key"])
def test_practice_lines(case):
    """D14's line, read from the compiled file by `instructions.practice_lines(root, raw)` (the
    function `rmx rules fire --event SessionStart` calls once 29.5's move lands, amendment 2):
    `practices: []` compiled prints one `practice: none` line on `startup` and `resume`, none on
    `compact` or `clear`; with a practice active, none; `stale-flags` (compiled with tdd, the
    flags then set to `[]` with no `--apply`): none; `no-key` (a compiled file without the
    `practices` key, an older release's): none, a missing key is never `[]`."""
    from refmatrix import instructions
    root, p = u.sandbox()
    u.compose_flags(p, practices=["tdd"] if case in ("active", "stale-flags") else [])
    r = u.apply(root)
    assert r.returncode == 0, u.out_of(r)[-1500:]
    if case == "stale-flags":
        u.compose_flags(p, practices=[])
    if case == "no-key":
        cp = p / u.COMPILED
        doc = json.loads(cp.read_text())
        doc.pop("practices", None)
        cp.write_text(json.dumps(doc))
    source = case if case in ("startup", "resume", "compact", "clear") else "startup"
    raw = json.dumps({"hook_event_name": "SessionStart", "session_id": "h1c3-lines",
                      "source": source})
    lines = instructions.practice_lines(root, raw)
    if case in ("startup", "resume"):
        assert len(lines) == 1 and "practice: none" in lines[0], (
            f"D14: want one `practice: none` line on {source}: {lines}")
    else:
        assert lines == [], f"D14: a line printed for {case}: {lines}"

