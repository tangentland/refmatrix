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

_KIND = {"sample-deny": "deny", "sample-gate": "inject", "sample-context": "inject",
         "sample-check": "check", "sample-rule": "rule", "sample-skill": "skill"}
_TEXT = {"sample-deny": "SAMPLE-DENY-TEXT", "sample-gate": "SKILL-CHECKLIST-SENTINEL",
         "sample-context": "SAMPLE-CONTEXT-TEXT", "sample-check": "SAMPLE-CHECK-TEXT",
         "sample-rule": "SAMPLE-RULE-TEXT", "sample-skill": "SAMPLE-SKILL-TEXT"}
_PREFILTER = {"sample-deny": "rmfoo", "sample-gate": "shipit", "sample-context": "migrations/"}


def _packaged_unit_ids() -> "set[str]":
    """The ids of the units this checkout's package ships (none before I1.c / I1.d)."""
    from refmatrix import instructions
    return {x.id for x in instructions.load_layers(u.REPO).units if x.layer == "packaged"}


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
    # task-I1.c / I1.d ship the first packaged units: they compile beside the local ones.
    packaged = _packaged_unit_ids()
    assert set(ids) - packaged == set(u.LOCAL_SAMPLES), (sorted(packaged), ids)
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


def _bad(case: str, proj_dir: Path) -> "tuple[list[Path], list[tuple[str, ...]]]":
    """Write the refused unit for `case`; return (the file(s) it may be named by, the token
    groups stderr must carry: every group matched, any token of a group)."""
    ok_text = _text(200)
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
    if case == "ask-unverified":
        return [_write(_place(proj_dir, "ask", "refused-case"),
                       _md("refused-case", _unit("ask"), ok_text))], [("ASK_VERIFIED",)]
    if case == "context-without-fallback":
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
    raise AssertionError(case)


_REFUSALS = ["unknown-key", "unknown-bind-key", "no-fire-fixture", "no-pass-fixture",
             *(f"size-{k}" for k in _SIZE), "deny-without-instead", "duplicate-id",
             "ask-unverified", "context-without-fallback", "non-utf8", "unreadable",
             # the fold of bsd-i1b1 r1 (b-2, g-2, s-2, s-4)
             "kind-dir-deny-in-rules", "kind-dir-check-in-triggers",
             "not-a-unit-trigger", "not-a-unit-check", "units-misspelt",
             "prefilter-quote", "prefilter-backslash", "prefilter-colon",
             "fixture-commits-over-cap",
             # the fold of bsd-i1b3 r1 (M3)
             "prefilter-tab", "prefilter-control"]


@pytest.mark.parametrize("case", _REFUSALS)
def test_apply_refuses(case, proj):
    """AC-2: one case per refusal in #d3. `--apply` exits non-zero, stderr names the file and
    the rule, and the compiled file is unchanged.

    `ask-unverified` / `context-without-fallback` hold while `ASK_VERIFIED` /
    `CONTEXT_VERIFIED` are off (probe P2 / P1 not yet committed, task-I1.b0 #verdicts): the
    commit that flips a constant on its evidence turns its case into an acceptance case."""
    root, p = proj
    u.install_local(p)
    r0 = u.apply(root)
    assert r0.returncode == 0, u.out_of(r0)
    before = u.compiled_bytes(p)
    settings_before = (p / ".claude" / "settings.json").read_bytes()
    files, groups = _bad(case, p)
    try:
        r = u.apply(root)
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

# The outcome a firing envelope must give, where the kind fixes it (#d4). `sample-context` may
# take its declared fallback while CONTEXT_VERIFIED is off.
_OUTCOME = {"deny": {"deny"}, "ask": {"ask"}}
_OUTCOME_BY_ID = {"sample-gate": {"gate"}, "sample-context": {"context", "post"},
                  "dispatch-gate-any": {"gate"}}


def _result(unit, results, side: str, index: int):
    hit = [x for x in results if x.side == side and x.index == index]
    assert len(hit) == 1, f"{unit.id}: expected one result for {side}[{index}], got {results}"
    return hit[0]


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
    a `post` delivery still requires exactly one. A prefilter that under-matches
    (AC-11) turns a `fire` into nothing. Kinds b3 does not dispatch (check, rule, skill) and an
    `ask` while ASK_VERIFIED is off (refused at compile) stop after the runner."""
    from refmatrix import instructions
    if unit.kind not in instructions.DISPATCHABLE:
        return
    if unit.kind == "ask" and not instructions.ASK_VERIFIED:
        return
    root, proj = u.sandbox()
    fm, _ = u.frontmatter(path)
    if u.SAMPLE in path.parents:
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
        """Every dispatcher entry the event renders for the call, fired; an event the render
        leaves out (no unit's outcome lands on it: D1, RED's trap 1, lead ruling 2026-11-26)
        delivers nothing and contributes nothing."""
        return [u.run_entry(hk["command"], root, ev_in, timeout=60)
                for _e, hk in u.dispatch_hooks_of(hooks, ev_in["hook_event_name"], ev_in)]

    if side == "pass":
        # task-I1.d: once the package ships several units, another one may answer the same
        # call (brief's gate is on every Agent call), so `pass` means THIS unit gives nothing:
        # every entry exits 0 and no output labels it.
        for r in every_entry(env_in):
            _assert_not_from(r, unit.id, where)
        if is_pre:
            for r in every_entry(u.as_post(env_in)):
                _assert_not_from(r, unit.id, where + " (PostToolUse)")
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
        assert out and first in str(out.get("additionalContext")), (where, out)
        assert "permissionDecision" not in out, (where, out)
        return
    raise AssertionError(f"{where}: unexpected outcome {outcome!r}")



def _local_fixture_cases() -> list:
    from refmatrix import instructions
    cases = []
    for path in u.checkout_local_unit_files():
        try:
            unit = instructions.load_unit(path)
        except instructions.UnitError:
            # refused by the loader: one case, which fails on load naming the file
            cases.append(pytest.param(path, "fire", 0, id=f"refused:{path.name}"))
            continue
        fx = unit.spec.get("fixtures") or {}
        for side in ("fire", "pass"):
            for i, _ in enumerate(fx.get(side) or []):
                cases.append(pytest.param(path, side, i, id=f"{unit.id}/{side}[{i}]"))
    # An empty local layer is a failure, not a skip: I1.c and I1.d ship local units.
    return cases or [pytest.param(None, "fire", 0, id="no-local-units")]


@pytest.mark.parametrize("path,side,index", _local_fixture_cases())
def test_this_checkouts_local_units(path, side, index, tmp_path):
    """task-I1.c AC-1 / task-I1.d AC-1: every unit of THIS checkout's local layer
    (`.claude/{triggers,checks,rules,skills}`, installed copies of packaged files excluded)
    proves itself the way a packaged unit does: the runner, then the generated dispatcher
    command in a sandbox holding the checkout's local layer and the clone's package. It runs in
    a clone (no store is read)."""
    assert path is not None, (
        "this checkout has no local units (.claude/triggers, .claude/skills, ...): I1.c's "
        "denies and I1.d's release-deploy and lane-verify are not written yet")
    from refmatrix import instructions
    unit = instructions.load_unit(path)
    res = _result(unit, instructions.run_fixtures(unit), side, index)
    assert res.ok, f"{unit.id} {side}[{index}]: {res.reason}"
    if side == "pass":
        assert not res.outcome, f"{unit.id} pass[{index}] fired: {res.outcome}"
    else:
        assert res.outcome, f"{unit.id} fire[{index}] gave no outcome"
        want = _OUTCOME.get(unit.kind)
        if want:
            assert res.outcome in want, (unit.id, res.outcome, want)
    _through_the_command(path, unit, side, index, res.outcome, tmp_path)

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
    ("skills/ch-test-engineer-docker/SKILL.md", True),
    ("skills/ch-security-auditor-python/SKILL.md", True),
    ("skills/sample-packaged-skill/SKILL.md", False), ("skills/self-audit/SKILL.md", False),
    ("skills/gmd-curator/SKILL.md", False), ("skills/gmd-curatorial/SKILL.md", False),
    ("agents/ch-bsd.md", False), ("commands/ch-bsd.md", False),
    ("triggers/stack-docker.md", False),
]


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

_TE, _IM, _AR, _BSD = "ch-test-engineer", "ch-implementer", "ch-architect", "ch-bsd"
_SKILLS = {
    "release-deploy": ("L", (), 10_000,
                       (("checklist-release", "Edit", "main", "store", "gate", None),
                        ("checklist-deploy", "Bash", "main", None, "gate", None))),
    "lane-verify": ("L", (_TE, _IM, _BSD), 6_000,
                    (("checklist", "Bash", "main", None, "context", "gate"),)),
    "brief": ("T", (), 6_000, (("checklist", "Agent", "main", None, "context", "gate"),)),
    "bsd-pass": ("T", (_BSD,), 6_000, (("checklist-lead", "Agent", "main", None, "gate", None),)),
    "self-audit": ("T", (_IM, _TE, _AR, _BSD), 6_000, ()),
    "dispatch-red-green": ("P", (_TE, _IM), 6_000, (("lead", "Agent", "main", None, "gate", None),)),
    "mutation-loop": ("P", (_TE,), 6_000, (("checklist", "Bash", "any", None, "gate", None),)),
}
# L303 (3): a skill's unit id IS its GMD `id:` (`instructions._parse`), and the packaged
# self-audit skill's `self-audit` is `workflow/SELF_AUDIT.md`'s id, so a tree that ingests both
# merges them on one doc. The skill keeps its NAME (`name:`, its directory, the agents'
# `skills:` lines); its id, and so its unit id, is `skill-self-audit`.
_UNIT_ID = {"self-audit": "skill-self-audit"}
_PRACTICE_SKILLS = ("dispatch-red-green", "mutation-loop")
_PRACTICE_SLOT = {"dispatch-red-green": "dispatch", "mutation-loop": "proof"}
_GATES = [(sid, g[0]) for sid, spec in _SKILLS.items() for g in spec[3]]
_PRELOAD_LIST_MAX = 24_000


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
    `fallback: gate`, L243). Every packaged file carries `metadata.version: 1.0.0` (L241), and
    a packaged skill has its generated copy under this checkout's `.claude/skills/`."""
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
        assert str((fm.get("metadata") or {}).get("version")) == "1.0.0", (
            f"{sid}: a packaged skill carries metadata.version: 1.0.0 (L241): {fm.get('metadata')}")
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
        for i, b in enumerate(gate.bind):
            where_b = f"{gate.id} bind[{i}]"
            assert b.get("event") == "PreToolUse", (where_b, b)
            assert re.fullmatch(str(b.get("tool")), tool), (where_b, "tool", b.get("tool"), tool)
            assert b.get("who", "any") == who, (where_b, "who", b.get("who", "any"), who)
            if where is not None:
                assert b.get("where") == where, (where_b, "where", b.get("where"), where)
            assert b.get("mode") == mode, (where_b, "mode", b.get("mode"), mode)
            assert b.get("fallback") == fallback, (where_b, "fallback", b.get("fallback"), fallback)
        if layer in ("T", "P"):
            gfm, _ = u.frontmatter(files[0])
            assert str((gfm.get("metadata") or {}).get("version")) == "1.0.0", (
                f"{gate.id}: a packaged trigger carries metadata.version: 1.0.0 (L241)")


def test_practice_tdd_names_its_slots():
    """task-I1.d #skills / ADR-0007 #practice-slots: the practice manifest (`practice.md`, id
    `practice-tdd`, one anchor per unit, L241's version) fills the `dispatch` slot with
    dispatch-red-green and the `proof` slot with mutation-loop."""
    p = u.PRACTICE_TDD / "practice.md"
    assert p.is_file(), f"no practice manifest at {p.relative_to(u.REPO)}"
    fm, body = u.frontmatter(p)
    assert fm.get("id") == "practice-tdd", fm.get("id")
    assert str((fm.get("metadata") or {}).get("version")) == "1.0.0", fm.get("metadata")
    for sid, slot in _PRACTICE_SLOT.items():
        assert "{#" + sid + "}" in body, f"practice.md has no anchor for its unit `{sid}`"
        lines = [ln for ln in body.splitlines() if sid in ln and re.search(rf"\b{slot}\b", ln)]
        assert lines, f"practice.md does not put `{sid}` in its `{slot}` slot on one line"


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

def test_preload_lists_match_skill_binds():
    """task-I1.d AC-11 (M2): for this checkout, each skill unit's `SubagentStart` binds name
    exactly the agent files whose `skills:` list holds it; a skill added to one side only
    fails. The four lists are the spec's (#skills), practice skills first (#preloads), and the
    largest stays under 24,000 B. A forked agent has no file and so no list (P11)."""
    from refmatrix import instructions
    layers = instructions.load_layers(u.REPO)
    assert not layers.errors, [str(e) for e in layers.errors]
    # Keyed by the skill's NAME (its directory): an agent's `skills:` line names that, and the
    # unit id may differ from it (L303 (3): `skill-self-audit`).
    skills = {Path(x.where).parent.name: x for x in layers.units if x.kind == "skill"}
    binds = {sid: {str(b["who"])[len("agent:"):] for b in x.bind
                   if b.get("event") == "SubagentStart"
                   and str(b.get("who", "")).startswith("agent:")}
             for sid, x in skills.items()}
    lists = {name: u.agent_skills(p) for name, p in u.agent_files().items()}
    by_skill: "dict[str, set]" = {}
    for agent, names in lists.items():
        for s in names:
            by_skill.setdefault(s, set()).add(agent)
    for sid in sorted(set(binds) | set(by_skill)):
        assert binds.get(sid, set()) == by_skill.get(sid, set()), (
            f"`{sid}`: its SubagentStart binds name {sorted(binds.get(sid, set()))}, the agent "
            f"files listing it are {sorted(by_skill.get(sid, set()))}")
    for sid, (_l, preloaded, _lim, _g) in sorted(_SKILLS.items()):
        assert by_skill.get(sid, set()) == set(preloaded), (
            f"`{sid}` is preloaded in {sorted(by_skill.get(sid, set()))}; the spec's list is "
            f"{sorted(preloaded)}")
    for agent, names in sorted(lists.items()):
        practice = [i for i, s in enumerate(names) if s in _PRACTICE_SKILLS]
        other = [i for i, s in enumerate(names) if s not in _PRACTICE_SKILLS]
        assert not (practice and other) or max(practice) < min(other), (
            f"{agent}: practice skills come first in its skills: line: {names}")
        total = sum(_skill_file(s).stat().st_size for s in names if s in _SKILLS)
        assert total < _PRELOAD_LIST_MAX, f"{agent}: its preloads are {total:,} B ({names})"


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
        # lane-verify #checklist: a test run or a lane script, main only (context → gate, L243)
        "test-run-main": (lambda: u.bash_env(proj, session, _TEST_RUN), ("lane-verify#checklist",)),
        "lane-script-main": (lambda: u.bash_env(proj, session, _LANE_RUN),
                             ("lane-verify#checklist",)),
        "test-run-subagent": (lambda: u.bash_env(proj, session, _TEST_RUN, **sub), ()),
        "not-a-test-run": (lambda: u.bash_env(proj, session, "ls tests/ | head -5"), ()),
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
               "sed-n-read"]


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


@pytest.mark.parametrize("case", _GATE_CASES)
def test_first_skills_gate(case, tmp_path):
    """task-I1.d AC-1 (each `fire` envelope shown not gated before its skill exists), AC-5 (the
    right text reaches the right context, once: an Agent call → brief, then
    dispatch-red-green#lead, in that order, inside `instruction_pre`; with `subagent_type`
    ch-bsd, bare or namespaced → bsd-pass#checklist-lead as well; the same call again →
    nothing) and AC-10 (with CONTEXT_VERIFIED as committed, brief and lane-verify gate). Each
    expected gate is a JSON deny at exit 0 whose reason labels exactly the expected units, in
    order, each carrying its skill section whole (bsd-pass may be the one pointer line, #risks
    4), with a `gated` row; the retry prints nothing and writes `suppressed_once`. A case that
    expects no gate gets none of the seven skills' gates and no `gated` row for them."""
    from refmatrix import instructions
    from refmatrix.hook_budget import budget
    root, proj, hooks = _gate_sandbox()
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    env_in, want = _gate_case(case, proj, session, tmp_path)
    ours = _ours(proj)
    res = u.fire_every_entry(root, hooks, env_in)
    out = u.delivered(res, case)
    labels = _labels(out)
    got = [ours[x] for x in labels if x in ours]
    if not want:
        assert got == [], f"{case}: gated by {got}; this call is not one of theirs"
        rows, _ = u.ledger_rows(u.ledger_path(root))
        assert not [r for r in rows if r.get("unit") in ours and r.get("outcome") == "gated"], rows
        return
    assert out is not None, (
        f"{case}: not gated (no dispatcher output; want {list(want)}). Compiled gates: "
        f"{sorted(ours.values())}; PreToolUse entries: "
        f"{len(u.dispatch_hooks_of(hooks, 'PreToolUse', env_in))}")
    assert out.get("permissionDecision") == "deny", (case, out)
    assert got == list(want), f"{case}: the reason labels {got}; want {list(want)} in that order"
    assert stdout_ok(res, budget("instruction_pre")), (case, u.stdout_bytes(res))
    reason = str(out.get("permissionDecisionReason"))
    by_from = {v: k for k, v in ours.items()}
    for frm in want:
        uid = by_from[frm]
        sid, anchor = frm.split("#", 1)
        text = instructions.section(instructions.load_unit(_skill_file(sid)).body, anchor)
        assert _compiled_units(proj)[uid]["text"] == text, (
            f"{uid}: its compiled text is not {sid}'s `#{anchor}` section")
        outcomes = u.ledger_outcomes(root, uid)
        if text in reason:
            assert outcomes == ["gated"], (uid, outcomes)
        else:
            assert frm == "bsd-pass#checklist-lead" and frm == want[-1], (
                f"{case}: {frm}'s section is not whole in the reason; only the lowest-priority "
                f"third Agent gate may become a pointer line (#risks 4):\n{reason[:1500]}")
            assert outcomes == ["dropped_bytes"], (uid, outcomes)
    again = u.fire_every_entry(root, hooks, env_in)
    assert u.delivered(again, case + " (retry)") is None, (
        f"{case}: the retry was not let through: {[r.stdout[:400] for r in again]}")
    for frm in want:
        outcomes = u.ledger_outcomes(root, by_from[frm])
        if outcomes[0] == "gated":
            assert outcomes == ["gated", "suppressed_once"], (frm, outcomes)


def stdout_ok(results, cap: int) -> bool:
    """Each dispatcher entry's stdout within the channel (D6)."""
    return all(len(r.stdout.strip()) <= cap for r in results)


@pytest.mark.parametrize("sid", ["brief", "lane-verify"])
def test_context_skills_take_their_fallback(sid, tmp_path):
    """task-I1.d AC-10 / L243: brief and lane-verify compile as `mode: context` with
    `fallback: gate`. The fixture names the mode it expects from the committed constant: while
    CONTEXT_VERIFIED is off the first envelope is denied with the checklist and the retry
    passes; the commit that turns the constant on changes this expectation in the same diff."""
    from refmatrix import instructions
    root, proj, hooks = _gate_sandbox()
    hits = [e for e in _compiled_units(proj).values() if e.get("from") == f"{sid}#checklist"]
    assert len(hits) == 1, f"no compiled gate from `{sid}#checklist`: {sorted(_ours(proj).values())}"
    entry = hits[0]
    assert [(b.get("mode"), b.get("fallback")) for b in entry["bind"]] == [
        ("context", "gate")] * len(entry["bind"]), entry["bind"]
    expect = "context" if instructions.CONTEXT_VERIFIED else "gate"
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    env_in = (u.agent_env(proj, session, "ch-implementer") if sid == "brief"
              else u.bash_env(proj, session, _TEST_RUN))
    out = u.delivered(u.fire_every_entry(root, hooks, env_in), sid)
    first = entry["text"].strip().splitlines()[0]
    if expect == "gate":
        assert out and out.get("permissionDecision") == "deny", (sid, out)
        assert first in str(out.get("permissionDecisionReason")), (sid, out)
        again = u.delivered(u.fire_every_entry(root, hooks, env_in), sid + " (retry)")
        assert again is None or entry["id"] not in _labels(again), (sid, again)
    else:
        assert out and "permissionDecision" not in out, (sid, out)
        assert first in str(out.get("additionalContext")), (sid, out)


_VERSION_CASES = {"main-store": ("release-deploy#checklist-release", None),
                  "subagent-store": (None, "version-edit"),
                  "main-nostore": (None, "version-edit")}


@pytest.mark.parametrize("case", sorted(_VERSION_CASES))
def test_version_edit_reaches_one_context(case, tmp_path):
    """task-I1.d AC-5's first clause: the version edit from the main session in the store tree
    → gated with release-deploy#checklist-release; from a subagent (or in a tree with no
    store) → I1.c's `version-edit` deny, never both. The gate's once entry is not spent on a
    call the deny answers (no `gated` row)."""
    root, proj, hooks = _gate_sandbox()
    session = f"i1d-{uuid.uuid4().hex[:12]}"
    ver = ('version = "26.3.0"', 'version = "26.4.0"')
    if case == "main-store":
        env_in = u.edit_env(proj, session, proj / "pyproject.toml", *ver)
    elif case == "subagent-store":
        env_in = u.edit_env(proj, session, proj / "pyproject.toml", *ver, **u.SUBAGENT)
    else:
        d = tmp_path / "nostore"
        d.mkdir()
        u.no_store_above(d)
        env_in = u.edit_env(proj, session, d / "pyproject.toml", *ver, cwd=d)
    gate, deny = _VERSION_CASES[case]
    ours = _ours(proj)
    out = u.delivered(u.fire_every_entry(root, hooks, env_in), case)
    assert out is not None and out.get("permissionDecision") == "deny", (
        f"{case}: no deny at all (want {gate or deny}): {out}")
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


def _holds_table(text: str, rows: "list[str]") -> "list[str]":
    """The rows of `rows` that `text` does not hold verbatim as a line."""
    lines = {ln.rstrip() for ln in text.splitlines()}
    return [r for r in rows if r.rstrip() not in lines]


@pytest.mark.parametrize("planted", [False, True], ids=["bsd-pass", "planted-changed-cell"])
def test_bsd_pass_is_the_one_home(planted):
    """task-I1.d AC-3: bsd-pass holds ch-bsd.md's severity table (as it stood at the base sha,
    pinned in `tests/fixtures/instruction_units/i1d/`) unchanged, line for line, and F4's
    sentence ([[task-b1-f4-f7#d3]]). The planted case changes one cell and must not be found."""
    rows = list(_SEVERITY_TABLE)
    assert len(rows) == 6 and rows[2].startswith("| **BULLSHIT**"), rows
    if planted:
        # the guard over a text that holds the table with one cell changed
        text = "\n".join(rows).replace("survives every test", "survives most tests")
        assert _holds_table(text, rows) == [rows[3]], "the guard cannot fail"
        return
    path = _skill_file("bsd-pass")
    assert path.is_file(), f"skill `bsd-pass` is not at {path.relative_to(u.REPO)}"
    text = path.read_text(encoding="utf-8")
    missing = _holds_table(text, rows)
    assert not missing, f"bsd-pass does not hold the severity table unchanged; missing {missing}"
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
