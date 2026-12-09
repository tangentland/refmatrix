"""task-I1.b3 (plan-32; ADR-0007 #dispatcher #once #cap #dispatcher-failure): the dispatcher.

A tool call that breaks a compiled rule is denied with the rule and the command to run instead;
a call that starts a procedure is stopped once with its checklist; a call that matches nothing
costs one shell test. No failure of the dispatcher blocks a session, and every failure is
counted and said (spec `workflow/plans/plan-32-tasks/task-I1.b3-dispatcher.md`, AC-1 to AC-9;
AC-8 is in `tests/test_hook_wiring.py`, AC-10 in `tests/test_instruction_units.py`).

Every case fires the GENERATED dispatcher command (`rmx rules fire --event <E>`, rendered by
`hooks.render_managed` under the recorded `instructions` option with the tool events listed)
by `/bin/bash -c`, the envelope as JSON on stdin, cwd = the sandbox project, after a real
`rmx install-hooks --apply` compiled the project's local units (`tests/
instruction_units_support.py`, section "task-I1.b3"). Real states only: real read-only
directories, a real missing / broken compiled table, real stores present and absent. The only
doubles are PATH shims (`rmx`, `python3`, `git`) in a `$HOME/bin` set for one child, which are
process boundaries registered in `workflow/test_mock_registry.md`. The probe constants
(`instructions.ASK_VERIFIED`, `CONTEXT_VERIFIED`) are never set in this process; their off
state runs as a copy of the package with the two literals off (`iu.probe_off_apply`, I1.v). No daemon is up; AC-1
has one case beside a held writer lock (risk 5).

Contracts these tests pin where the spec leaves a choice (RED's traps, `workflow/review-output/
i1b3-red-notes.md` #traps): the deny / context JSON shape (`hookSpecificOutput`); "nothing" is
exit 0 with empty stdout; `<store>/hook_failures.jsonl` rows carry `hook`, `exit` and `stderr`;
the dispatcher's clock is `RMX_INSTRUCTIONS_NOW`; its test-sized budget knob is
`RMX_RULES_FIRE_BUDGET_S`; a `post` delivery (a `context` unit's fallback) rides the
PostToolUse dispatcher of the same tool call.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import pytest
import yaml

from tests import instruction_units_support as iu
from tests import task21_1_support as h

S = "i1b3sess01"


def _setup(*dispatch_ids: str, samples=iu.LOCAL_SAMPLES):
    """(store root, project, generated hooks): the named local units compiled by a real
    `rmx install-hooks --apply`, then the block rendered with the b3 events in the option."""
    root, proj = iu.sandbox()
    if samples:
        iu.install_local(proj, samples)
    if dispatch_ids:
        iu.install_dispatch(proj, *dispatch_ids)
    r = iu.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    return root, proj, iu.dispatch_hooks(proj)


def _ledger(root: Path) -> "list[dict]":
    return iu.ledger_rows(iu.ledger_path(root))[0]


# ---- AC-1: deny, by who and where (D3: the effective target) --------------------------------

_DENY_TEXT = ("DISPATCH-DENY-TEXT", "Instead:")

# case -> (envelope form, command (from proj, elsewhere), cwd: "proj" | "elsewhere", denied?)
_AC1 = {
    "subagent": (iu.SUBAGENT, "zapstore --all", "proj", True),
    "teammate": (iu.TEAMMATE, "zapstore --all", "proj", True),
    "main": ({}, "zapstore --all", "proj", False),
    "cd-mkdtemp": (iu.SUBAGENT, "cd {elsewhere} && zapstore --all", "proj", False),
    "git-C-no-store": (iu.SUBAGENT, "git -C {elsewhere} zapstore", "proj", False),
    "root-flag-no-store": (iu.SUBAGENT, "rmx --root {elsewhere} zapstore", "proj", False),
    "env-root-no-store": (iu.SUBAGENT, "REFMATRIX_ROOT={elsewhere}/.refmatrix zapstore --all",
                          "proj", False),
    "cd-into-store": (iu.SUBAGENT, "cd {proj} && zapstore --all", "elsewhere", True),
    "subagent-beside-held-writer": (iu.SUBAGENT, "zapstore --all", "proj", True),
    # bsd-i1b3 r1 G7 (mutant X14): the `--root=X` spelling moves the target too.
    "root-eq-flag-no-store": (iu.SUBAGENT, "rmx --root={elsewhere} zapstore", "proj", False),
    # bsd-i1b3 r1 S1 (probe p3): `where` is judged on the target of the command `match` hit,
    # not on any simple command of the line: zapstore runs in a no-store dir inside the
    # subshell; the `ls` that runs in the store tree is not the matched command.
    "subshell-cd-no-store-then-ls": (iu.SUBAGENT, "(cd {elsewhere} && zapstore --all) && ls",
                                     "proj", False),
    # L324 (2), bsd-i1c r4-S1: `$PWD` in `REFMATRIX_ROOT=` is the call's own directory after a
    # followed `cd`, not an unresolved root: out of the store -> nothing; into it -> denied.
    "env-root-pwd-after-cd-no-store": (iu.SUBAGENT, "cd {elsewhere} && "
                                       "REFMATRIX_ROOT=$PWD/.refmatrix zapstore --all",
                                       "proj", False),
    "env-root-pwd-after-cd-into-store": (iu.SUBAGENT, "cd {proj} && "
                                         "REFMATRIX_ROOT=$PWD/.refmatrix zapstore --all",
                                         "elsewhere", True),
    # L341 (3), bug-380 P10: a variable assigned earlier in the same command from a literal
    # path resolves, and the resolved path is judged as itself; bug-381: an unresolved
    # `git -C $X` is judged at cwd, never at the directory `<cwd>/$X` that does not exist
    "var-cd-no-store": (iu.SUBAGENT, "S={elsewhere}; cd $S && zapstore --all", "proj", False),
    "var-git-C-no-store": (iu.SUBAGENT, "S={elsewhere}; git -C $S zapstore", "proj", False),
    "var-cd-into-store": (iu.SUBAGENT, "S={proj}; cd $S && zapstore --all", "elsewhere", True),
    "var-git-C-into-store": (iu.SUBAGENT, "S={proj}; git -C $S zapstore", "elsewhere", True),
    "unresolved-git-C": (iu.SUBAGENT, "git -C $X zapstore", "proj", True),
}


# task-I1.c AC-10 (D3): a file tool is judged where its FILE is. `dispatch-deny-edit-no-store`
# is bound `where: no-store` on Edit / Write. case -> (tool, file in: "proj" | "elsewhere" |
# "elsewhere-new-dir", cwd: "proj" | "elsewhere", denied?)
_AC10 = {
    "file-tool": ("Edit", "elsewhere", "proj", True),
    "file-tool-reverse": ("Edit", "proj", "elsewhere", False),
    "file-tool-write-new-dir": ("Write", "elsewhere-new-dir", "proj", True),
}

# task-I1.c D3, lead ruling L278 (8): a RELATIVE `file_path` is resolved against the
# envelope's `cwd` before its directory is judged. `dispatch-deny-edit-store` is bound
# `where: store` on Edit. case -> (file_path, cwd: "proj" | "elsewhere", denied?);
# `{inner}` is `elsewhere/inner`, a store tree inside the no-store dir; `{out}` is the path from
# the project to `elsewhere`. The first two hold whether the path is resolved or `cwd` is read
# (the file sits in `cwd`); the last two tell them apart.
_D3_REL = {
    "relative-in-store": ("pyproject.toml", "proj", True),
    "relative-no-store": ("pyproject.toml", "elsewhere", False),
    "relative-into-store": ("inner/pyproject.toml", "elsewhere", True),
    "relative-out-of-store": ("{out}/pyproject.toml", "proj", False),
}


@pytest.mark.parametrize("case", list(_AC1) + list(_AC10) + list(_D3_REL))
def test_deny_who_where(case, tmp_path):
    """AC-1. `dispatch-deny-sub-store` is bound `who: subagent`, `where: store`. A subagent's
    (or a teammate's) call in the store tree -> a JSON deny at exit 0 whose reason is the
    unit's text (its `Instead:` line included) and ONE `denied` ledger row with D7's keys, the
    unit's compiled sha, the agent id and type, and no command or path text. The main
    session's call -> nothing. `where` is judged on the EFFECTIVE target, never the envelope's
    `cwd` (D3): behind `cd <a no-store dir> &&`, `git -C <it>`, `--root <it>` and
    `REFMATRIX_ROOT=<it>/.refmatrix` the call is in no store -> nothing; from a no-store cwd,
    `cd <store tree> &&` moves it INTO the store -> denied. Risk 5: beside a held writer it
    still denies (the dispatcher never calls the daemon).
    task-I1.c AC-10 (D3, the `file-tool*` cases): a file tool's `where` is judged in the
    directory of `file_path`, never the envelope's `cwd` (a subagent's envelope carries the
    dev tree's `cwd` while it edits a clone). `file-tool`: cwd the store tree, the file in a
    no-store directory -> denied; `file-tool-reverse`: cwd a no-store directory, the file in
    the store tree -> nothing; `file-tool-write-new-dir`: a Write that creates a file in a
    directory that does not exist yet is judged at its nearest existing ancestor (RED's trap).
    Mutation M1 (the clause removed) fails all three.
    The `relative-*` cases (L278 (8)): an Edit's relative `file_path` is joined to the
    envelope's `cwd`, then judged: `pyproject.toml` from the store tree -> denied, from a
    no-store dir -> nothing; `inner/pyproject.toml` from a no-store dir whose `inner/` is a
    store tree -> denied; `../…/elsewhere/pyproject.toml` from the store tree -> nothing.
    Mutant O4 (resolved against the dispatcher's process cwd, the project) fails
    `relative-no-store`; a join left unnormalised (`<cwd>/../x` walked up through its `..`
    parents back into the store tree) fails `relative-out-of-store`.
    HEAD: no dispatcher command is generated (I1.b3); with it, `where` reads `cwd` (I1.c), so
    `relative-into-store` and `relative-out-of-store` fail and the other two hold."""
    root_unit = ("dispatch-deny-edit-no-store" if case in _AC10 else
                 "dispatch-deny-edit-store" if case in _D3_REL else "dispatch-deny-sub-store")
    root, proj, hooks = _setup(root_unit)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    iu.no_store_above(elsewhere)
    if case in _D3_REL:
        rel, where, denied = _D3_REL[case]
        (elsewhere / "inner" / ".refmatrix").mkdir(parents=True)
        rel = rel.replace("{out}", os.path.relpath(elsewhere, proj))
        assert not os.path.isabs(rel), rel
        form, tool = {}, "Edit"
        ti = {"file_path": rel, "old_string": "a", "new_string": "b"}
        cwd = proj if where == "proj" else elsewhere
        env_in = iu.tool_env(proj, S, "PreToolUse", tool, ti, cwd=cwd)
        text, deny_text = str(elsewhere), ("DISPATCH-STORE-EDIT-TEXT", "Instead:")
    elif case in _AC10:
        tool, file_in, where, denied = _AC10[case]
        form = {}
        base = {"proj": proj, "elsewhere": elsewhere,
                "elsewhere-new-dir": elsewhere / "newdir" / "deeper"}[file_in]
        target = base / "zapfile.py"
        assert not (file_in == "elsewhere-new-dir" and base.exists()), "fixture: dir exists"
        ti = ({"file_path": str(target), "content": "x = 1\n"} if tool == "Write" else
              {"file_path": str(target), "old_string": "a", "new_string": "b"})
        cwd = proj if where == "proj" else elsewhere
        env_in = iu.tool_env(proj, S, "PreToolUse", tool, ti, cwd=cwd)
        text, deny_text = str(target), ("DISPATCH-EDIT-TEXT", "Instead:")
    else:
        form, cmd, where, denied = _AC1[case]
        command = cmd.format(proj=proj, elsewhere=elsewhere)
        cwd = proj if where == "proj" else elsewhere
        env_in = iu.bash_env(proj, S, command, cwd=cwd, **form)
        tool, text, deny_text = "Bash", "zapstore --all", _DENY_TEXT
    before = len(_ledger(root))

    held = iu.held_writer(root) if case == "subagent-beside-held-writer" else None
    try:
        r = iu.fire_dispatch(root, hooks, env_in, timeout=60)
    finally:
        if held is not None:
            held.close()

    rows = _ledger(root)[before:]
    if not denied:
        iu.assert_nothing(r, case)
        assert "denied" not in [x.get("outcome") for x in rows], rows
        return
    iu.assert_denied(r, *deny_text)
    got = [x for x in rows if x.get("outcome") == "denied"]
    assert len(got) == 1, f"D7: want one `denied` row; rows {rows}"
    row = got[0]
    assert set(row) == iu.LEDGER_KEYS, sorted(set(row) ^ iu.LEDGER_KEYS)
    sha = iu.compiled_units(proj)[root_unit]["sha"]
    assert (row["unit"], row["unit_sha"], row["event"], row["tool"], row["session"]) == (
        root_unit, sha, "PreToolUse", tool, S), row
    assert (row["agent_id"], row["agent_type"]) == (form.get("agent_id"),
                                                    form.get("agent_type")), row
    raw = iu.ledger_path(root).read_text()
    assert text not in raw and str(elsewhere) not in raw and str(proj) not in raw, (
        "D7: command or path text in the ledger")


@pytest.mark.parametrize("case", ["home-expanded", "relative-no-cwd"])
def test_file_target_edges(case, tmp_path):
    """L290 (4), bsd-i1c r1 G1 / G2, through the generated command with
    `dispatch-deny-edit-store` (`where: store` on Edit). `home-expanded` (kills X6): an Edit of
    `~/<dir>/pyproject.toml`, `<dir>` a store tree under the hook's HOME, from a no-store cwd,
    is judged at the expanded path: denied. `relative-no-cwd` (kills X11): a relative
    `pyproject.toml` from an envelope with no `cwd` has no known directory (None), never the
    dispatcher's process cwd (the project, a store tree): nothing."""
    root, proj, hooks = _setup("dispatch-deny-edit-store")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    iu.no_store_above(elsewhere)
    home = Path(os.environ["HOME"])
    made = None
    if case == "home-expanded":
        name = "i1c-g1-" + uuid.uuid4().hex[:10]
        made = home / name
        (made / ".refmatrix").mkdir(parents=True)
        fp, want = f"~/{name}/pyproject.toml", True
        env_in = iu.tool_env(proj, S, "PreToolUse", "Edit",
                             {"file_path": fp, "old_string": "a", "new_string": "b"},
                             cwd=elsewhere)
    else:
        fp, want = "pyproject.toml", False
        env_in = iu.tool_env(proj, S, "PreToolUse", "Edit",
                             {"file_path": fp, "old_string": "a", "new_string": "b"})
        env_in.pop("cwd", None)
    try:
        r = iu.fire_dispatch(root, hooks, env_in, env=iu.hook_env(root, HOME=str(home)),
                             timeout=60)
    finally:
        if made is not None:
            shutil.rmtree(made)
    if want:
        iu.assert_denied(r, "DISPATCH-STORE-EDIT-TEXT")
    else:
        iu.assert_nothing(r, case)


# ---- D3 fold 2 (bsd-i1b3 c1 G1): `where` on the command the pattern hit --------------------

def _where_unit(proj: Path, uid: str, command_ere: str) -> Path:
    """A deny bound `who: any`, `where: store`, on `match.command = command_ere`."""
    env = {"hook_event_name": "PreToolUse", "session_id": "fixture-session", "tool_name": "Bash"}
    fm = {"gmd": "0.1", "id": uid, "title": f"Where unit {uid} (task-I1.b3 fold 2)",
          "tags": ["instruction-unit", "dispatch", "task-I1.b3"],
          "unit": {"kind": "deny",
                   "bind": [{"event": "PreToolUse", "tool": "Bash",
                             "match": {"command": command_ere}, "prefilter": "zapstore",
                             "who": "any", "where": "store"}],
                   "priority": 50, "census": ["R931"],
                   "fixtures": {"fire": [{"envelope": {**env, "tool_input": {
                                    "command": "REFMATRIX_ROOT=.refmatrix zapstore --all && ls"}},
                                          "store": "present"}],
                                "pass": [{"envelope": {**env,
                                                       "tool_input": {"command": "ls"}},
                                          "store": "present"}]}}}
    p = proj / ".claude" / "triggers" / f"{uid}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n"
                 + f"# Where unit {uid} {{#root}}\n\nWHERE-UNIT-TEXT: {uid} denies here.\n\n"
                 + "Instead: `zapstore --dry-run`.\n")
    return p


# case -> (match.command ERE, command (from proj, elsewhere), cwd, denied?)
_WHERE_HIT = {
    # Y7, per call (L312; L290 (2): a command ERE is judged per parsed call, no text-only
    # fallback): the ERE matches the `zapstore --all` call, whose target `cd {proj}` moved into
    # the store tree, so `where` follows the matched call, never `cwd` (a no-store dir) -> deny.
    "span-operator-into-store": ("zapstore --all", "cd {proj} && zapstore --all && ls",
                                 "elsewhere", True),
    # its pass twin: an ERE spanning `&&` matches no single call, so nothing fires.
    "span-operator-matches-no-call": ("zapstore --all && ls",
                                      "cd {proj} && zapstore --all && ls", "elsewhere", False),
    # Y8: the pattern names the assignment (I1.c's `REFMATRIX_ROOT=` forms), so only the command
    # carrying it counts: its target is the no-store dir, and the later `ls` in the store tree is
    # not the matched command -> nothing. A per-command text without the assignment gets no
    # hit and falls back to every command, so the `ls` in the store tree would deny.
    "assignment-hits-its-command": (r"REFMATRIX_ROOT=[^ ]+ +zapstore",
                                    "REFMATRIX_ROOT={elsewhere}/.refmatrix zapstore --all && "
                                    "cd {proj} && ls", "elsewhere", False),
    # the positive twin: the assignment names the store -> deny.
    "assignment-into-store": (r"REFMATRIX_ROOT=[^ ]+ +zapstore",
                              "REFMATRIX_ROOT={proj}/.refmatrix zapstore --all && "
                              "cd {elsewhere} && ls", "elsewhere", True),
}


@pytest.mark.parametrize("case", list(_WHERE_HIT))
def test_where_follows_the_matched_command(case, tmp_path):
    """D3, bsd-i1b3 r1 S1 as folded, and its untested halves (c1 G1, mutants Y7, Y8): `where` is
    judged on the targets of the simple commands `match.command` hits, a command's text
    including its leading assignments. L312 (L290 (2) governs): a pattern is judged per parsed
    call, so one spanning an operator matches no call and nothing fires
    [span-operator-matches-no-call]; Y7's intent stands per call: the matched call's target,
    never `cwd`, decides `where` [span-operator-into-store].
    `5e70b201`: passes; Y7 fails [span-operator-into-store], Y8 fails
    [assignment-hits-its-command]."""
    ere, cmd, where, denied = _WHERE_HIT[case]
    root, proj = iu.sandbox()
    _where_unit(proj, "where-unit", ere)
    r = iu.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    hooks = iu.dispatch_hooks(proj)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    iu.no_store_above(elsewhere)
    command = cmd.format(proj=proj, elsewhere=elsewhere)
    cwd = proj if where == "proj" else elsewhere
    r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, command, cwd=cwd), timeout=60)
    if denied:
        iu.assert_denied(r, "WHERE-UNIT-TEXT")
    else:
        iu.assert_nothing(r, case)


# ---- AC-2: a non-matching call starts no `rmx` (D2) ----------------------------------------

# case -> (form, event, tool, tool_input (from proj), python expected to start?)
_AC2 = {
    "bash-miss": ({}, "PreToolUse", "Bash", lambda p: {"command": "ls -la"}, False),
    "edit-miss": ({}, "PreToolUse", "Edit",
                  lambda p: {"file_path": str(p / "src" / "app.py"), "old_string": "a",
                             "new_string": "b"}, False),
    # task 1m D8 (0.90.3): a subagent envelope carries `agent_id`, a sidecar literal, so every
    # subagent call starts the dispatcher (the limits step counts it); bug-470
    "subagent-miss": (iu.SUBAGENT, "PreToolUse", "Bash", lambda p: {"command": "git status"},
                      True),
    "post-miss": ({}, "PostToolUse", "Bash", lambda p: {"command": "ls -la"}, False),
    "hit": ({}, "PreToolUse", "Bash", lambda p: {"command": "shipit --prod"}, True),
    "literal-only": ({}, "PreToolUse", "Bash", lambda p: {"command": "echo shipit-notes"}, True),
}


# L319 (L314 (5)): the PostToolUse dispatcher's matcher in `_setup()`'s project, pinned exactly.
_POST_MATCHER = "Bash|Edit"


@pytest.mark.parametrize("case", list(_AC2))
def test_prefilter_starts_no_process(case, tmp_path):
    """AC-2 (D2). Shims for `rmx`, `python3` and `python` first on PATH each append a line to
    a sentinel and exec the real binary. A call whose raw envelope holds no prefilter literal
    of its event (`rmfoo`, `shipit`, `migrations/`) -> exit 0, nothing on stdout or stderr, and
    NO sentinel line: no `rmx` and no Python was started. A call that holds a literal -> the
    sentinel names `rules fire` (`literal-only`: the literal is there, the pattern is not, so
    Python runs, decides nothing and prints nothing). The PreToolUse dispatcher entry carries
    no `matcher` (D1: the prefilter decides); the PostToolUse entry's `matcher` is exactly the
    tools its units bind (L319, amending D1 for PostToolUse only; L314 (5)): `Bash|Edit` in this
    project, the packaged checks binding Bash and `sample-post`'s `post` Edit (task-I1.v:
    `sample-context` is delivered beside the call now that CONTEXT_VERIFIED is on).
    HEAD: no dispatcher command is generated."""
    form, event, tool, ti, starts = _AC2[case]
    root, proj, hooks = _setup()
    pre_entry, _hk = iu.the_dispatcher(hooks, "PreToolUse")
    assert pre_entry.get("matcher") in (None, "", "*"), (
        f"D1: the PreToolUse dispatcher has a matcher: {pre_entry}")
    post_entry, _hk = iu.the_dispatcher(hooks, "PostToolUse")
    assert post_entry.get("matcher") == _POST_MATCHER, (
        f"L319: the PostToolUse dispatcher's matcher is {post_entry.get('matcher')!r}, want "
        f"{_POST_MATCHER!r} (the tools its units bind)")
    sentinel = tmp_path / "started.log"
    py3 = shutil.which("python3")
    assert py3, "fixture: no python3 on the test PATH"
    home = iu.shim_home(tmp_path, {
        "rmx": iu.recording_shim(sentinel, h.rmx_bin(), "rmx"),
        "python3": iu.recording_shim(sentinel, py3, "python3"),
        "python": iu.recording_shim(sentinel, py3, "python"),
    })
    env_in = iu.tool_env(proj, S, event, tool, ti(proj), **form)
    for lit in ("rmfoo", "shipit", "migrations/", "dropdb", "postdir/"):
        if not starts:
            assert lit not in json.dumps(env_in), f"fixture: the miss envelope holds {lit!r}"
    r = iu.fire_dispatch(root, hooks, env_in, env=iu.hook_env(root, HOME=str(home)), timeout=60)
    started = sentinel.read_text() if sentinel.exists() else ""
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    if not starts:
        assert started == "", f"D2: a non-matching call started a process: {started!r}"
        assert r.stdout == b"" and r.stderr == b"", (r.stdout[:300], r.stderr[:300])
        return
    assert "rules fire" in started, f"a matching call never reached `rmx rules fire`: {started!r}"
    if case in ("literal-only", "subagent-miss"):
        iu.assert_nothing(r, case)   # subagent-miss: the limits step counts it, prints nothing


# ---- AC-3: gate, once per context (D5) -----------------------------------------------------

_GATE = ("SKILL-CHECKLIST-SENTINEL",)
_AC3 = ["repeat", "after-marker", "subagent-own", "subagent-marker", "changed-sha",
        "unreadable-marker", "corrupt-entry",
        # fold 2 (bsd-i1b3 c1): G2 (mutant Y15) and M-c
        "subagent-unreadable-marker", "unreadable-marker-is-counted",
        "unreadable-marker-deny-still-denies"]


def _gate_call(root, proj, hooks, *, at=None, **form):
    """`shipit --prod` from the store tree (sample-gate: `where: store`, its text is
    sample-skill's #checklist), with the dispatcher's clock at `at` when given."""
    extra = iu.clock_env(at) if at is not None else {}
    return iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "shipit --prod", **form),
                            timeout=60, **extra)


def _new_outcomes(root, before, unit="sample-gate"):
    return [x.get("outcome") for x in _ledger(root)[before:] if x.get("unit") == unit]


@pytest.mark.parametrize("case", _AC3)
def test_gate_once(case):
    """AC-3 (D5, ADR-0007 #once). Key: (session, agent id or `main`, unit id, unit sha).
    `repeat`: the first call is denied with the checklist and writes `gated`; the same call
    again -> nothing and `suppressed_once`. `after-marker`: once entries written at T-100 (the
    dispatcher's clock is `RMX_INSTRUCTIONS_NOW`), the generated PreCompact marker entry fired
    at the wall clock, then the call at T+100 -> gated again (the entry is older than the
    marker), and once more -> suppressed. `subagent-own`: after the main session's gate, a
    subagent's and a teammate's first call in the same session -> each gated (a subagent never
    inherits the lead's entries). `subagent-marker`: the subagent's own PreCompact (with its
    `agent_id`) resets ITS entry, not the main session's. `changed-sha`: the skill's checklist
    edited and re-applied -> a new sha -> gated again, with the new text. `unreadable-marker`:
    the session's marker holds `{` -> gated again, and the retry after it passes (it resets as
    of the marker file's mtime; bsd-i1b3 r1 B1). `corrupt-entry`: the once entry holds `{`
    -> gated again (bsd-i1b3 r1 G6).
    HEAD: no dispatcher command is generated."""
    root, proj, hooks = _setup()
    t = time.time()
    before = len(_ledger(root))

    r = _gate_call(root, proj, hooks, at=t - 100)
    iu.assert_denied(r, *_GATE)
    assert _new_outcomes(root, before) == ["gated"], _ledger(root)[before:]

    if case == "repeat":
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t - 99), "repeat")
        assert _new_outcomes(root, before) == ["gated", "suppressed_once"], _ledger(root)[before:]
        return

    if case == "after-marker":
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t - 99), "before the marker")
        mcmd = iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE)
        m = iu.run_entry(mcmd, root, iu.precompact_env(proj, S))
        assert m.returncode == 0, m.stderr.decode()[-600:]
        iu.assert_denied(_gate_call(root, proj, hooks, at=t + 100), *_GATE)
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t + 101), "after the re-delivery")
        assert _new_outcomes(root, before) == ["gated", "suppressed_once", "gated",
                                               "suppressed_once"], _ledger(root)[before:]
        return

    if case == "subagent-own":
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 90, **iu.SUBAGENT), *_GATE)
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 80, **iu.TEAMMATE), *_GATE)
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t - 70, **iu.SUBAGENT), "subagent")
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t - 60), "main")
        rows = [x for x in _ledger(root)[before:] if x.get("unit") == "sample-gate"]
        assert [(x["outcome"], x["agent_id"]) for x in rows] == [
            ("gated", None), ("gated", "a999"), ("gated", "a123"),
            ("suppressed_once", "a999"), ("suppressed_once", None)], rows
        return

    if case == "subagent-marker":
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 90, **iu.SUBAGENT), *_GATE)
        mcmd = iu.the_command(hooks, "PreCompact", iu.MARKER_NEEDLE)
        m = iu.run_entry(mcmd, root, iu.precompact_env(proj, S, **iu.SUBAGENT))
        assert m.returncode == 0, m.stderr.decode()[-600:]
        iu.assert_denied(_gate_call(root, proj, hooks, at=t + 100, **iu.SUBAGENT), *_GATE)
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t + 101), "main after a sub marker")
        return

    if case == "changed-sha":
        old = iu.compiled_units(proj)["sample-gate"]["sha"]
        skill = proj / ".claude" / "skills" / "sample-skill" / "SKILL.md"
        text = skill.read_text()
        assert "2. Tag the release commit." in text, "fixture: sample-skill changed shape"
        skill.write_text(text.replace("2. Tag the release commit.",
                                      "2. Tag the release commit.\n"
                                      "3. CHANGED-CHECKLIST-SENTINEL: announce it."))
        r = iu.apply(root)
        assert r.returncode == 0, iu.out_of(r)[-1500:]
        new = iu.compiled_units(proj)["sample-gate"]["sha"]
        assert new != old, "fixture: the edit did not change the unit's sha"
        hooks = iu.dispatch_hooks(proj)
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 50),
                         "CHANGED-CHECKLIST-SENTINEL")
        rows = [x for x in _ledger(root)[before:] if x.get("unit") == "sample-gate"]
        assert [(x["outcome"], x["unit_sha"]) for x in rows] == [("gated", old),
                                                                 ("gated", new)], rows
        return

    if case == "subagent-unreadable-marker":
        # bsd-i1b3 c1 G2 (mutant Y15): B1's mtime reset on the SUBAGENT's own marker. The
        # subagent's `marker.<agent_id>.json` holds `{`; the main session has no marker at all,
        # so a reset dated by the main session's marker path finds nothing and keeps
        # suppressing: the subagent's gate would never be re-delivered after its compaction.
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 90, **iu.SUBAGENT), *_GATE)
        assert not iu.marker_file(root, S).exists(), "fixture: the main session has a marker"
        sub_marker = iu.marker_file(root, S, iu.SUBAGENT["agent_id"])
        sub_marker.parent.mkdir(parents=True, exist_ok=True)
        sub_marker.write_text("{")
        iu.assert_denied(_gate_call(root, proj, hooks, at=t + 100, **iu.SUBAGENT), *_GATE)
        iu.assert_nothing(_gate_call(root, proj, hooks, at=t + 101, **iu.SUBAGENT),
                          "the subagent's retry after its unreadable marker")
        return

    if case in ("unreadable-marker-is-counted", "unreadable-marker-deny-still-denies"):
        # bsd-i1b3 c1 M-c: an unreadable marker is a failure the dispatcher counts (ONE row in
        # hook_failures.jsonl per call, its cause naming the marker ONCE: the lead, 2026-11-26,
        # after 7291cfe6 read the marker twice per call), the call says it in one stderr line,
        # and nothing says "read as a compaction now": the dispatcher resets on the file's
        # mtime, so that message is false (CLAUDE.md #no-silent-failures: a stderr line at exit
        # 0 is unsaid). `...-deny-still-denies` (the lead): the marker problem never drops the
        # decision (fail-open): sample-deny's fire envelope is still denied, counted once.
        marker = iu.marker_file(root, S)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("{")
        before_f = len(iu.failure_rows(root))
        if case == "unreadable-marker-deny-still-denies":
            r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "rmfoo --all build/"),
                                 timeout=60, **iu.clock_env(t + 100))
            iu.assert_denied(r, "SAMPLE-DENY-TEXT", "Instead:")
        else:
            r = _gate_call(root, proj, hooks, at=t + 100)
            iu.assert_denied(r, *_GATE)
        rows = iu.failure_rows(root)[before_f:]
        assert len(rows) == 1, (
            f"M-c: an unreadable compaction marker wrote {len(rows)} counted failure rows, want "
            f"1: {rows}; stderr {r.stderr.decode()[-400:]!r}")
        cause = str(rows[0].get("stderr"))
        assert cause.count("compaction marker") == 1, (
            f"M-c: the counted cause names the marker {cause.count('compaction marker')} times, "
            f"want once: {cause!r}")
        assert b"read as a compaction now" not in r.stderr, (
            f"M-c: the false 'read as a compaction now' line is still said: "
            f"{r.stderr.decode()[-400:]!r}")
        said = [ln for ln in r.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
        assert len(said) == 1, f"M-c: want ONE stderr line for the call, got {said}"
        return

    if case == "corrupt-entry":
        # bsd-i1b3 r1 G6 (mutant X11): an unreadable once entry suppresses nothing; the gate
        # is delivered again (D5: when in doubt, deliver again), never silently swallowed.
        d = iu.emitted_dir(root, S) / "instructions"
        entries = [p for p in d.iterdir() if p.is_file() and not p.name.startswith(".")]
        assert entries, f"fixture: no once entry under {d}"
        for p in entries:
            p.write_text("{")
        iu.assert_denied(_gate_call(root, proj, hooks, at=t - 99), *_GATE)
        assert _new_outcomes(root, before) == ["gated", "gated"], _ledger(root)[before:]
        return

    assert case == "unreadable-marker"
    marker = iu.marker_file(root, S)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("{")
    iu.assert_denied(_gate_call(root, proj, hooks, at=t + 100), *_GATE)
    # bsd-i1b3 r1 B1 (probe p1): the retry passes. An unreadable marker resets the gate as of
    # the marker FILE's mtime, not as of `now`: read as "now" on every call, no once entry is
    # ever newer than it and the gate denies every retry (AC-4: a gate never traps).
    iu.assert_nothing(_gate_call(root, proj, hooks, at=t + 101),
                      "the retry after an unreadable marker")
    assert _new_outcomes(root, before) == ["gated", "gated", "suppressed_once"], (
        _ledger(root)[before:])


# ---- AC-4: a gate never traps (D5: deny only after the entry is written) --------------------

_AC4 = ["once-dir-read-only", "emitted-dir-read-only", "no-store"]


@pytest.mark.parametrize("case", _AC4)
def test_gate_never_denies_twice(case, tmp_path):
    """AC-4. `once-dir-read-only`: `stm/<s>.emitted/instructions/` exists and is 0555;
    `emitted-dir-read-only`: `stm/<s>.emitted/` is 0555 and the once directory cannot be made.
    The gate's call is ALLOWED (exit 0, no deny), `<store>/hook_failures.jsonl` gains a row,
    and the retry is allowed too: a gate whose entry cannot be written never denies, so it
    cannot deny twice. `no-store`: a project with no `.refmatrix/` and no `REFMATRIX_ROOT` in
    the hook's env; `dispatch-gate-any` (`where: any`) is denied once with its checklist, its
    once entry lands under the hook's `$TMPDIR`, the retry passes, and no store is created.
    HEAD: no dispatcher command is generated."""
    if case == "no-store":
        root, proj, hooks = _setup("dispatch-gate-any", samples=())
        shutil.rmtree(root)
        tmpd = tmp_path / "t"
        tmpd.mkdir()
        env = iu.hook_env(root, REFMATRIX_ROOT=None, TMPDIR=str(tmpd))
        env_in = iu.bash_env(proj, S, "launchit --now")
        r = iu.fire_dispatch(root, hooks, env_in, env=env, timeout=60)
        iu.assert_denied(r, "DISPATCH-GATE-TEXT")
        made = [p for p in tmpd.rglob("*") if p.is_file()]
        assert made, f"D5: the once entry did not land under the hook's TMPDIR {tmpd}"
        r2 = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "launchit --now"), env=env,
                              timeout=60)
        iu.assert_nothing(r2, "the retry with no store")
        assert not root.exists(), "D5 / ADR-0007 #consequences: the dispatcher created a store"
        return

    root, proj, hooks = _setup()
    emitted = iu.emitted_dir(root, S)
    locked = emitted / "instructions" if case == "once-dir-read-only" else emitted
    iu.unwritable(locked)
    before = len(iu.failure_rows(root))
    try:
        r1 = _gate_call(root, proj, hooks)
        r2 = _gate_call(root, proj, hooks)
    finally:
        iu.restore(locked)
    iu.assert_not_blocked(r1, "first call, once entry unwritable")
    iu.assert_not_blocked(r2, "retry, once entry unwritable")
    rows = iu.failure_rows(root)[before:]
    assert rows, (f"D5/D8: the unwritable once entry was not counted in "
                  f"{iu.HOOK_FAILURES}; stderr {r1.stderr.decode()[-600:]!r}")


# ---- AC-5: no allow; the probe-gated modes follow the committed verdicts (D4) ---------------

def _sample_envelopes(proj: Path) -> "list[dict]":
    """Every fire / pass envelope of the dispatchable units installed by `test_never_allows`,
    with the project as cwd."""
    out = []
    files = [iu.sample_path(u) for u in ("sample-deny", "sample-gate", "sample-context")]
    files += [iu.DISPATCH / "triggers" / f"{u}.md"
              for u in ("dispatch-deny-sub-store", "dispatch-gate-any")]
    for f in files:
        fx = iu.frontmatter(f)[0]["unit"]["fixtures"]
        for side in ("fire", "pass"):
            for case in fx.get(side) or []:
                env = dict(case["envelope"])
                env["cwd"] = str(proj)
                env.setdefault("transcript_path", str(proj / "transcript.jsonl"))
                env["session_id"] = S
                out.append(env)
    return out


def test_never_allows():
    """AC-5 (D4, ADR-0007 #dispatcher-allow). Every sample envelope, firing or not, through
    every dispatcher command its event selects (PreToolUse, and the same call as PostToolUse),
    in the main session and as a subagent: exit 0, and the output never holds `allow` (no
    `permissionDecision: allow`, no `"allow"` anywhere, no `decision: approve`).
    HEAD: no dispatcher command is generated, so nothing is checked: the test asserts that
    some envelope reached a dispatcher."""
    root, proj, hooks = _setup("dispatch-deny-sub-store", "dispatch-gate-any")
    ran = 0
    for env_in in _sample_envelopes(proj):
        for form in ({}, iu.SUBAGENT):
            pre = {k: v for k, v in env_in.items() if k not in ("agent_id", "agent_type")}
            pre.update(form)
            for ev_in in (pre, iu.as_post(pre)):
                for _e, hk in iu.dispatch_hooks_of(hooks, ev_in["hook_event_name"], ev_in):
                    r = iu.run_entry(hk["command"], root, ev_in, timeout=60)
                    ran += 1
                    assert r.returncode == 0, (ev_in, r.returncode, r.stderr.decode()[-600:])
                    assert b'"allow"' not in r.stdout and b'"approve"' not in r.stdout, (
                        f"D4: an allow in the output: {r.stdout[:600]!r} for {ev_in}")
                    out = iu.hso(r)
                    if out is not None:
                        assert out.get("permissionDecision") in (None, "deny", "ask"), out
    assert ran, "no envelope reached a generated dispatcher command"


@pytest.mark.parametrize("probe", ["committed", "probe-off"])
def test_probe_gated_modes(probe):
    """AC-5 (D4, ADR-0007 #t3-fallbacks). `sample-context` is a `context` inject with
    `fallback: post`; `sample-ask` an `ask` on `dropdb`.
    `committed` (task-I1.v, L284: P1b and P2 held, both constants on): the PreToolUse
    dispatcher returns `additionalContext` with the context text and NO `permissionDecision`,
    writes `injected`, and nothing comes after the call; `dropdb` returns
    `permissionDecision: ask` with the ask text and writes `asked`.
    `probe-off`: a release with the probes off (`iu.probe_off_apply`: a copy of this package
    whose two literals are off compiles, renders and decides), the branches the code keeps:
    PreToolUse returns nothing and the PostToolUse dispatcher of the same call returns
    `additionalContext` with the text (hookEventName PostToolUse) and writes `injected`;
    `sample-ask` is refused at `--apply` with the compiled file unchanged, and `dropdb` reaches
    no unit.
    Base (`902d4649`, both off): `committed` fails: `--apply` refuses `sample-ask` (a local
    sample now), and the context is not delivered beside the call."""
    root, proj = iu.sandbox()
    if probe == "committed":
        iu.install_local(proj)
        r = iu.apply(root)
        assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
        hooks, extra = iu.dispatch_hooks(proj), {}
    else:
        iu.install_local(proj, tuple(x for x in iu.LOCAL_SAMPLES if x != "sample-ask"))
        extra, hooks = iu.probe_off_apply(root)
    edit = iu.tool_env(proj, S, "PreToolUse", "Edit",
                       {"file_path": str(proj / "migrations" / "0007_add.sql"),
                        "old_string": "a", "new_string": "b"})
    before = len(_ledger(root))
    pre = iu.fire_dispatch(root, hooks, edit, timeout=60, **extra)
    post_env = iu.as_post(edit)
    posts = [iu.run_entry(hk["command"], root, post_env, timeout=60, **extra)
             for _e, hk in iu.dispatch_hooks_of(hooks, "PostToolUse", post_env)]
    rows = [x.get("outcome") for x in _ledger(root)[before:] if x.get("unit") == "sample-context"]
    dropdb = iu.bash_env(proj, S, "dropdb scratch")
    if probe == "committed":
        out = iu.hso(pre)
        assert out and "SAMPLE-CONTEXT-TEXT" in str(out.get("additionalContext")), (
            out, pre.stderr[-600:])
        assert "permissionDecision" not in out, out
        for r in posts:
            iu.assert_nothing(r, "context delivered at PreToolUse: nothing after the call")
        assert rows == ["injected"], rows
        out = iu.hso(iu.fire_dispatch(root, hooks, dropdb, timeout=60))
        assert out and out.get("permissionDecision") == "ask", out
        assert "SAMPLE-ASK-TEXT" in str(out.get("permissionDecisionReason")), out
        assert "asked" in iu.ledger_outcomes(root, "sample-ask")
        return
    iu.assert_nothing(pre, "context unverified: nothing beside the call")
    assert len(posts) == 1, f"the post fallback needs one PostToolUse entry; got {len(posts)}"
    out = iu.hso(posts[0])
    assert out is not None, f"fallback post: nothing at PostToolUse; {posts[0].stderr[-600:]!r}"
    assert out.get("hookEventName") == "PostToolUse", out
    assert "SAMPLE-CONTEXT-TEXT" in str(out.get("additionalContext")), out
    assert "permissionDecision" not in out, out
    assert rows == ["injected"], rows
    iu.assert_nothing(iu.fire_dispatch(root, hooks, dropdb, timeout=60, **extra),
                      "ask unverified")
    table = iu.compiled_bytes(proj)
    iu.install_local(proj, ("sample-ask",))
    r = iu.apply(root, **extra)
    assert r.returncode != 0 and "sample-ask" in iu.out_of(r), iu.out_of(r)[-1500:]
    assert iu.compiled_bytes(proj) == table


# ---- AC-6: the cap (D6) --------------------------------------------------------------------

def _cap_unit(proj: Path, letter: str, priority: int) -> Path:
    """A `gate` unit matching `capcall`, its text exactly 2,000 B (the checklist limit):
    `CAP-<L>-HEAD … CAP-<L>-TAIL`, so whole and cut are told apart."""
    head, tail = f"CAP-{letter}-HEAD ", f" CAP-{letter}-TAIL"
    filler = ("capfill " * 400)[: 2000 - len(head) - len(tail)]
    text = head + filler + tail
    assert len(text.encode()) == 2000
    uid = f"cap-{letter.lower()}"
    env = {"hook_event_name": "PreToolUse", "session_id": "fixture-session",
           "tool_name": "Bash"}
    fm = {"gmd": "0.1", "id": uid, "title": f"Cap unit {letter} (task-I1.b3 AC-6)",
          "tags": ["instruction-unit", "dispatch", "task-I1.b3"],
          "unit": {"kind": "inject",
                   "bind": [{"event": "PreToolUse", "tool": "Bash",
                             "match": {"command": "capcall"}, "prefilter": "capcall",
                             "where": "any", "mode": "gate"}],
                   "priority": priority, "census": [f"R92{priority // 10}"],
                   "fixtures": {"fire": [{"envelope": {**env,
                                                       "tool_input": {"command": "capcall now"}}}],
                                "pass": [{"envelope": {**env,
                                                       "tool_input": {"command": "ls"}}}]}}}
    p = proj / ".claude" / "triggers" / f"{uid}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n"
                 + f"# Cap unit {letter} {{#root}}\n\n{text}\n")
    return p


# order -> the priorities of A, B, C. `reversed` (bsd-i1b3 r1 B2, probe p2): id order is the
# reverse of priority order, so a packer that keeps id order instead of priority order
# drops the highest-priority unit.
_CAP_ORDER = {"id-order": {"A": 90, "B": 80, "C": 70},
              "reversed": {"A": 70, "B": 80, "C": 90}}


@pytest.mark.parametrize("order", list(_CAP_ORDER))
def test_overflow_becomes_a_pointer(order):
    """AC-6 (D6, ADR-0007 #cap). Three gate units match one call, 2,000 B of text each, at
    priorities 90, 80 and 70: whole, with their labels and the JSON, they exceed the 6,000 B
    `instruction_pre` channel. The deny's stdout is within the channel; the highest priority
    is whole; the lowest does not fit and is one pointer line naming its id and its file
    (`cap-<x>.md`); a `dropped_bytes` ledger row names it. `id-order`: A=90, B=80, C=70;
    `reversed`: A=70, B=80, C=90, so packing is by priority and not by id (bsd-i1b3 r1 B2).
    `hook_budget` carries the two channels at the spec's sizes (`instruction_pre` 6,000 B,
    `instruction_post` 4,000 B).
    HEAD: no dispatcher command is generated."""
    prios = _CAP_ORDER[order]
    top = max(prios, key=prios.get)
    low = min(prios, key=prios.get)
    low_id = f"cap-{low.lower()}"
    root, proj = iu.sandbox()
    for letter, prio in prios.items():
        _cap_unit(proj, letter, prio)
    r = iu.apply(root)
    assert r.returncode == 0, f"fixture: --apply failed: {iu.out_of(r)[-1500:]}"
    hooks = iu.dispatch_hooks(proj)
    before = len(_ledger(root))
    r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "capcall now"), timeout=60)
    out = iu.assert_denied(r, f"CAP-{top}-HEAD", f"CAP-{top}-TAIL")
    from refmatrix.hook_budget import CHANNEL_BUDGET_BYTES
    assert (CHANNEL_BUDGET_BYTES.get("instruction_pre"),
            CHANNEL_BUDGET_BYTES.get("instruction_post")) == (6000, 4000), CHANNEL_BUDGET_BYTES
    assert len(r.stdout.strip()) <= CHANNEL_BUDGET_BYTES["instruction_pre"], len(r.stdout)
    reason = out["permissionDecisionReason"]
    assert f"CAP-{low}-TAIL" not in reason, (
        f"D6: the lowest-priority unit ({low_id}, {prios[low]}) was printed whole")
    pointer = [ln for ln in reason.splitlines() if low_id in ln and f"{low_id}.md" in ln]
    assert len(pointer) == 1, (
        f"D6: want one pointer line naming {low_id} and its file: {reason[-800:]!r}")
    rows = _ledger(root)[before:]
    assert [x for x in rows if x.get("outcome") == "dropped_bytes"
            and x.get("unit") == low_id], rows


# ---- AC-7: failures allow, are counted, and are said once (D8) ------------------------------

_AC7 = ["no-table", "brace-table", "unreadable-table", "old-rmx", "no-rmx",
         # the fold of bsd-i1b3 r1: G4 (mutants X5, X6) and M1
         "quoted-stderr", "long-stderr", "bad-row",
         # fold 2 (bsd-i1b3 c1 M-b)
         "multibyte-cut"]

# An rmx whose failing stderr line holds double quotes (bsd-i1b3 r1 G4, mutant X5: the
# wrapper must escape `"` or the row is not JSON and the failure's cause is lost).
_QUOTED_RMX_SHIM = "#!/bin/sh\necho 'Error: \"q\"' >&2\nexit 1\n"
# An rmx whose failing stderr line is 500 characters (bsd-i1b3 r1 M1: the cause is capped).
_LONG_LINE = "Error: " + "x" * 493
_LONG_RMX_SHIM = f"#!/bin/sh\necho '{_LONG_LINE}' >&2\nexit 1\n"
_CAUSE_CAP = 200
_UNREADABLE_RE = re.compile(r"rmx rules: (\d+) unreadable line")
# bsd-i1b3 c1 M-b: 199 single-byte characters, then a 2-byte `é` across byte 200, then more.
# Under LC_ALL=C bash's `${L:0:200}` cuts BYTES, leaving a lone lead byte in the row.
_MULTIBYTE_LINE = "Error: " + "x" * 192 + "é" + " tail"
assert len(_MULTIBYTE_LINE[:199].encode()) == 199 and len(_MULTIBYTE_LINE[:200].encode()) == 201
_MULTIBYTE_RMX_SHIM = f"#!/bin/sh\necho '{_MULTIBYTE_LINE}' >&2\nexit 1\n"


@pytest.mark.parametrize("case", _AC7)
def test_failures_allow_and_are_counted(case, tmp_path):
    """AC-7 (D8, ADR-0007 #dispatcher-failure, bug-308). A call `sample-deny` would deny
    (`rmfoo --all build/`) under one failure each: the compiled table removed; holding `{`;
    mode 000; an `rmx` that is click's usage error at exit 2 (an older deploy). The command
    exits 0 (never 2), prints no deny, and `<store>/hook_failures.jsonl` gains ONE row with
    `hook`, `exit` and `stderr` (the old rmx: exit 2 and its last stderr line). The state is
    then repaired and the dispatcher's SessionStart entry prints exactly one
    `rmx rules: dispatcher failed 1 time(s) since <ts> (last: <cause>)` line; fired again with
    no new failure it prints none. `no-rmx`: no `rmx` on PATH -> the call exits 0 unblocked,
    and the SessionStart entry's shell preamble prints one line naming `rmx`.
    The fold of bsd-i1b3 r1: `quoted-stderr` (G4, X5): an rmx failing with `Error: "q"` gives
    a row that parses and keeps `"q"`, and the report's cause keeps it too. `long-stderr` (M1):
    a 500-character stderr line is capped at 200 characters in the row and in the report.
    `bad-row` (G4, X6): a planted non-JSON line in `hook_failures.jsonl` is reported once at
    SessionStart (`rmx rules: 1 unreadable line(s) in …`) and not again.
    Fold 2 (bsd-i1b3 c1 M-b): `multibyte-cut`: under LC_ALL=C a stderr line whose 200-character
    cut falls inside a 2-byte character still gives a valid UTF-8, parseable row (cause and
    count kept; a trailing partial sequence is dropped, or the cut is made in Python).
    HEAD: no dispatcher command is generated.
    CF2 (task-cf2 D4, Q-d): the old rmx's row is click's usage error, which reads `skew` at
    report time, so it is said once as the hook runtime's rejected call
    (`instructions.usage_error_line`), not as a dispatcher failure; the row is unchanged."""
    root, proj, hooks = _setup()
    if case == "bad-row":
        fails = root / iu.HOOK_FAILURES
        with fails.open("a", encoding="utf-8") as f:
            f.write("this is not a JSON row\n")
        out1, _res = iu.session_report(root, hooks, proj, S)
        said = _UNREADABLE_RE.findall(out1)
        assert said == ["1"], f"G4: the unreadable line is not said once: {out1!r}"
        out2, _res = iu.session_report(root, hooks, proj, S)
        assert not _UNREADABLE_RE.search(out2), f"G4: said twice for one line: {out2!r}"
        return
    table = proj / iu.COMPILED
    saved = table.read_bytes()
    env = None
    if case == "quoted-stderr":
        env = iu.hook_env(root, HOME=str(iu.shim_home(tmp_path, {"rmx": _QUOTED_RMX_SHIM})))
    elif case == "long-stderr":
        env = iu.hook_env(root, HOME=str(iu.shim_home(tmp_path, {"rmx": _LONG_RMX_SHIM})))
    elif case == "multibyte-cut":
        env = iu.hook_env(root, HOME=str(iu.shim_home(tmp_path, {"rmx": _MULTIBYTE_RMX_SHIM})),
                          LC_ALL="C", LANG="C")
    elif case == "no-table":
        table.unlink()
    elif case == "brace-table":
        table.write_text("{")
    elif case == "unreadable-table":
        os.chmod(table, 0)
    elif case == "old-rmx":
        env = iu.hook_env(root, HOME=str(iu.shim_home(tmp_path, {"rmx": iu.OLD_RMX_SHIM})))
    else:
        bare = tmp_path / "barehome"
        bare.mkdir()
        env = iu.hook_env(root, HOME=str(bare), PATH="/usr/bin:/bin:/usr/sbin:/sbin")
    before = len(iu.failure_rows(root))
    try:
        r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "rmfoo --all build/"), env=env,
                             timeout=60)
    finally:
        if table.exists():
            os.chmod(table, 0o644)
        table.write_bytes(saved)
    iu.assert_not_blocked(r, case)

    if case == "no-rmx":
        out, res = iu.session_report(root, hooks, proj, S, env=env)
        mine = [(c, x) for c, x in res if iu.FIRE_NEEDLE in c]
        assert mine and all(x.returncode == 0 for _c, x in mine), [
            (c[-80:], x.returncode, x.stderr[-300:]) for c, x in res]
        lines = [ln for ln in out.splitlines() if ln.strip()]
        assert len(lines) == 1 and "rmx" in lines[0], (
            f"D8: want one SessionStart line saying rmx is not on PATH: {lines}")
        return

    if case == "multibyte-cut":
        raw = (root / iu.HOOK_FAILURES).read_bytes()
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError as e:
            raise AssertionError(
                f"M-b: the 200-character cut under LC_ALL=C split a multibyte character, so the "
                f"row is invalid UTF-8 and is counted as unreadable ({e}); bytes "
                f"{raw[-60:]!r}") from e
    rows = iu.failure_rows(root)[before:]
    assert len(rows) == 1, (
        f"D8: want ONE counted failure (a parseable row); rows {rows}; the file:\n"
        f"{(root / iu.HOOK_FAILURES).read_text() if (root / iu.HOOK_FAILURES).exists() else ''}")
    row = rows[0]
    assert {"hook", "exit", "stderr"} <= set(row), row
    assert isinstance(row["hook"], str) and row["hook"], row
    if case == "old-rmx":
        assert (row["exit"], row["stderr"]) == (2, iu.OLD_RMX_LAST_LINE), row
    if case == "quoted-stderr":
        assert row["stderr"] == 'Error: "q"', row
    if case in ("long-stderr", "multibyte-cut"):
        assert row["stderr"].startswith("Error: xxx") and len(row["stderr"]) <= _CAUSE_CAP, (
            f"M1: the row's cause is {len(row['stderr'])} characters, over {_CAUSE_CAP}")

    said_re = _SKEW_SAID_RE if case == "old-rmx" else iu.DISPATCH_FAILED_RE
    out1, _res = iu.session_report(root, hooks, proj, S)
    said = said_re.findall(out1)
    assert len(said) == 1, f"D8: want one dispatcher-failed line at SessionStart: {out1!r}"
    n, _since, last = said[0]
    assert int(n) == 1 and last.strip(), said
    if case == "quoted-stderr":
        assert '"q"' in last, f"G4: the report lost the quoted cause: {last!r}"
    if case == "long-stderr":
        assert len(last) <= _CAUSE_CAP, (
            f"M1: the report's cause is {len(last)} characters, over {_CAUSE_CAP}")
    if case == "multibyte-cut":
        assert last.startswith("Error: xxx"), f"M-b: the report lost the cause: {last!r}"
    out2, _res = iu.session_report(root, hooks, proj, S)
    assert not said_re.search(out2), f"D8: said twice for one count: {out2!r}"


# CF2 (task-cf2 D4): a usage-error row's line, `instructions.usage_error_line`'s form
_SKEW_SAID_RE = re.compile(r"rmx hooks: (\d+) calls? rejected as usage errors by the hook "
                           r"runtime \(rmx \S+\) since (\S+) \(last: (.*)\), newest ")


# ---- AC-9: bounded (risk 4) ----------------------------------------------------------------

@pytest.mark.parametrize("budget", ["knob", "default"])
def test_dispatch_is_bounded(budget, tmp_path):
    """AC-9 (D8's time budget, risk 4). `dispatch-deny-when` (deny `git commit` while src/ is
    dirty) needs one `git` for its `when:` state; a `git` shim first on PATH sleeps 30 s. The
    harness runs the command under its own entry's `timeout` (as Claude Code would kill it):
    the dispatcher returns inside it, exit 0, the call allowed, and ONE failure counted in
    `hook_failures.jsonl`. `knob`: `RMX_RULES_FIRE_BUDGET_S=0.5`, under the 2 s per-`git`
    bound, so the dispatcher's own budget is what stops it: the row's cause names the budget.
    `default`: no knob, the real defaults.
    HEAD: no dispatcher command is generated."""
    root, proj, hooks = _setup("dispatch-deny-when", samples=())
    _entry, hk = iu.the_dispatcher(hooks, "PreToolUse")
    limit = hk.get("timeout")
    assert isinstance(limit, int) and limit > 1, f"D8: the entry carries no `timeout`: {hk}"
    home = iu.shim_home(tmp_path, {"git": iu.SLEEPING_GIT_SHIM})
    extra = {iu.FIRE_BUDGET_ENV: "0.5"} if budget == "knob" else {}
    env = iu.hook_env(root, HOME=str(home), **extra)
    before = len(iu.failure_rows(root))
    t0 = time.monotonic()
    try:
        r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "git commit -m wip"), env=env,
                             timeout=limit)
    except subprocess.TimeoutExpired as e:
        raise AssertionError(f"risk 4: the dispatcher overran its entry's timeout ({limit} s)") from e
    took = time.monotonic() - t0
    iu.assert_not_blocked(r, f"{budget} (took {took:.2f} s)")
    rows = iu.failure_rows(root)[before:]
    assert len(rows) == 1, f"D8: want one counted failure (took {took:.2f} s): {rows}"
    if budget == "knob":
        assert "budget" in json.dumps(rows[0]).lower(), (
            f"the dispatcher's budget did not stop it (took {took:.2f} s): {rows[0]}")


# ---- the fold of bsd-i1b3 r1: the sidecar's faults (G1, G2) and one post delivery (G5) ------

_SIDECAR = Path(".claude") / "rmx-instructions.prefilter"


@pytest.mark.parametrize("case", ["bad-pattern", "missing"])
def test_sidecar_faults_still_decide(case):
    """D2 (bsd-i1b3 r1 G1, G2). The shell prefilter is an optimisation; a fault in its sidecar
    never turns a deny into a miss. `bad-pattern` (probe p4, mutant X1): the PreToolUse line's
    pattern is an invalid ERE (`(zapstore`), so `[[ =~ ]]` exits 2; that is not a miss, the
    call goes to Python, and the subagent's `zapstore --all` in the store tree is still
    denied. `missing` (probe p5, mutant X2): the sidecar is gone; the call still goes to
    Python and is denied, and ONE failure row is written whose cause names the sidecar (every
    call now starts Python: that is said, not silent).
    HEAD (`7b6c8bef`): passes; each case kills its reviewer mutant."""
    root, proj, hooks = _setup("dispatch-deny-sub-store")
    side = proj / _SIDECAR
    assert side.is_file(), f"fixture: no sidecar at {side}"
    if case == "bad-pattern":
        lines = side.read_text().splitlines()
        kept = [ln for ln in lines if not ln.startswith("PreToolUse\t")]
        assert len(kept) < len(lines), f"fixture: no PreToolUse line in {lines}"
        side.write_text("\n".join(kept + ["PreToolUse\t(zapstore"]) + "\n")
    else:
        side.unlink()
    before = len(iu.failure_rows(root))
    r = iu.fire_dispatch(root, hooks, iu.bash_env(proj, S, "zapstore --all", cwd=proj,
                                                  **iu.SUBAGENT), timeout=60)
    iu.assert_denied(r, *_DENY_TEXT)
    rows = iu.failure_rows(root)[before:]
    if case == "missing":
        assert len(rows) == 1 and "sidecar" in str(rows[0].get("stderr")), (
            f"G2: a missing sidecar is not counted once, naming the sidecar: {rows}")


def _post_twice_unit(proj: Path) -> Path:
    """An inject bound on PostToolUse (`mode: post`) AND on PreToolUse (`mode: context`,
    `fallback: post`): while CONTEXT_VERIFIED is off both binds land on the same PostToolUse
    call (task-I1.v: so the case runs on the probe-off release)."""
    env = {"session_id": "fixture-session", "tool_name": "Edit"}
    bind = {"tool": "Edit", "match": {"file_path": "twicedir/[^/]+$"}, "prefilter": "twicedir/"}
    fm = {"gmd": "0.1", "id": "post-twice",
          "title": "Post-twice unit (task-I1.b3, bsd-i1b3 r1 G5)",
          "tags": ["instruction-unit", "dispatch", "task-I1.b3"],
          "unit": {"kind": "inject",
                   "bind": [{"event": "PostToolUse", **bind, "mode": "post"},
                            {"event": "PreToolUse", **bind, "mode": "context",
                             "fallback": "post"}],
                   "priority": 30, "census": ["R930"],
                   "fixtures": {
                       "fire": [{"envelope": {**env, "hook_event_name": "PostToolUse",
                                              "tool_input": {"file_path": "/w/twicedir/a.txt",
                                                             "old_string": "a",
                                                             "new_string": "b"}}}],
                       "pass": [{"envelope": {**env, "hook_event_name": "PostToolUse",
                                              "tool_input": {"file_path": "/w/other/a.txt",
                                                             "old_string": "a",
                                                             "new_string": "b"}}}]}}}
    p = proj / ".claude" / "triggers" / "post-twice.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n\n"
                 + "# Post-twice unit {#root}\n\nPOST-TWICE-TEXT: one delivery per call.\n")
    return p


@pytest.mark.parametrize("once", ["writable", "once-dir-read-only"])
def test_post_delivery_is_once(once):
    """D4 / D7 (bsd-i1b3 r1 G5, mutant X9). A unit whose PostToolUse bind and whose PreToolUse
    `post` fallback both land on one PostToolUse call is ONE delivery. `writable`: its text
    appears once in `additionalContext` and the call writes exactly one ledger row for it,
    `injected`; a second decision of the same unit is not logged as `suppressed_once` (which is
    how the once entry hid the duplicate from the first version of this test). `once-dir-read-
    only`: the once entry cannot be written, so nothing else hides a duplicate, and the text
    still appears once.
    `7b6c8bef`: passes; kills X9 (the dedupe of the fallback items removed)."""
    root, proj = iu.sandbox()
    _post_twice_unit(proj)
    # task-I1.v (L284): CONTEXT_VERIFIED is on in this checkout, so the PreToolUse bind is
    # delivered beside the call and only the PostToolUse bind lands on PostToolUse. The two
    # meet on one PostToolUse call only in a release with the probes off, where the dedupe
    # (a branch the code keeps) is reached: the case runs that release.
    extra, hooks = iu.probe_off_apply(root)
    before = len(_ledger(root))
    edit = iu.tool_env(proj, S, "PreToolUse", "Edit",
                       {"file_path": str(proj / "twicedir" / "a.txt"), "old_string": "a",
                        "new_string": "b"})
    locked = iu.emitted_dir(root, S) / "instructions"
    if once == "once-dir-read-only":
        iu.unwritable(locked)
    try:
        res = iu.fire_dispatch(root, hooks, iu.as_post(edit), timeout=60, **extra)
    finally:
        if once == "once-dir-read-only":
            iu.restore(locked)
    out = iu.hso(res)
    assert out is not None and out.get("hookEventName") == "PostToolUse", (
        out, res.stderr.decode()[-600:])
    ctx = str(out.get("additionalContext"))
    assert ctx.count("POST-TWICE-TEXT") == 1, (
        f"G5: the unit was delivered {ctx.count('POST-TWICE-TEXT')} times in one call: {ctx!r}")
    mine = [x.get("outcome") for x in _ledger(root)[before:] if x.get("unit") == "post-twice"]
    if once == "writable":
        assert mine == ["injected"], f"G5: one delivery, one row; rows {mine}"
    else:
        assert mine.count("injected") == 1, mine


# ---- task-I1.e AC-5: a clone's commit is judged after it is made (D4, ADR-0007 #amend-8) ----

_POST_ID = "i1e-post-blocked"
_POST_TEXT = "I1E-POST-TEXT: BLOCKED.txt is in the commit."
# Reads the files the runner hands it, so M8 (the leg reads the index, which after the call
# equals HEAD and so names no file) passes the check and the case fails.
_POST_RUN = "! printf '%s\\n' \"$RMX_CHECK_FILES\" | grep -qx BLOCKED.txt"
_AC5 = {
    # case: (envelope command, HEAD breaks the check?, generated hook installed?, reported?)
    "commit-am-breaks": ("git commit -am 'x'", True, False, True),
    "add-and-commit-breaks": ("git add BLOCKED.txt && git commit -m 'x'", True, False, True),
    "merge-breaks": ("git merge --no-ff topic -m 'merge topic'", True, False, True),
    "commit-clean": ("git commit -am 'x'", False, False, False),
    "hook-installed": ("git commit -am 'x'", True, True, False),
}


@pytest.fixture(scope="module")
def _no_check_pp(tmp_path_factory) -> str:
    return iu.overlay_pythonpath(iu.build_no_check_site(tmp_path_factory.mktemp("nocheck")))


@pytest.mark.parametrize("case", list(_AC5))
def test_post_commit_check(case, _no_check_pp):
    """AC-5 (D4). In a repository with no generated `commit-msg` hook whose HEAD (made by the
    call, through real git) breaks a local check, the generated PostToolUse dispatcher given
    the call's envelope returns `additionalContext` naming the check, HEAD's short sha and
    "amend before the lead merges", and the ledger gains `check_failed` and `check_run`.
    `git commit -am`, `git add … && git commit` and `git merge --no-ff` are judged on HEAD (M8:
    the index). A clean HEAD: nothing, one `check_run`. With the generated hook installed the
    leg returns nothing and runs nothing (M7). HEAD: no PostToolUse dispatcher entry (no
    dispatchable unit lands there)."""
    command, breaks, hook, reported = _AC5[case]
    root, proj = iu.sandbox()
    iu.install_check(proj, _POST_ID, "commit", _POST_RUN, _POST_TEXT)
    env = iu.checks_repo(root, proj, {"BLOCKED.txt": "v1\n", "ok.txt": "v1\n"},
                         git_hooks=hook, PYTHONPATH=_no_check_pp)
    assert iu.commit_msg_hook(proj).exists() == hook, (
        f"D3: generated commit-msg hook present={not hook}, the case needs {hook}")
    changed = "BLOCKED.txt" if breaks else "ok.txt"
    if case == "merge-breaks":
        iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
        iu.write_files(proj, {"BLOCKED.txt": "v2\n"})
        iu.git_ok(proj, "commit", "-q", "-am", "topic", env=env)
        iu.git_ok(proj, "checkout", "-q", "master", env=env)
        iu.write_files(proj, {"ok.txt": "v2\n"})
        iu.git_ok(proj, "commit", "-q", "-am", "trunk", env=env)
        iu.git_ok(proj, "merge", "--no-ff", "-q", "-m", "merge topic", "topic", env=env)
    else:
        iu.write_files(proj, {changed: "v2\n"})
        # The call itself, as the agent ran it; hooks off, so a bad HEAD exists even where the
        # generated hook would have stopped it (the `hook-installed` case).
        iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    short = iu.head(proj, env)[:7]
    hooks = iu.dispatch_hooks(proj)
    env_in = iu.as_post(iu.bash_env(proj, S, command, cwd=proj, **iu.SUBAGENT))
    before = len(_ledger(root))
    if not hook and not reported and not iu.dispatch_hooks_of(hooks, "PostToolUse", env_in):
        pytest.fail("D4: no generated PostToolUse dispatcher selects a `git commit` call")
    hits = iu.dispatch_hooks_of(hooks, "PostToolUse", env_in)
    if hook and not hits:
        rows = _ledger(root)[before:]
        assert not [r for r in rows if str(r.get("outcome", "")).startswith("check")], rows
        return
    r = iu.fire_dispatch(root, hooks, env_in, timeout=60, PYTHONPATH=_no_check_pp)
    rows = _ledger(root)[before:]
    outcomes = [x.get("outcome") for x in rows]
    if hook:
        iu.assert_nothing(r, "M7: the leg ran although the generated hook is installed")
        assert not [o for o in outcomes if str(o).startswith("check")], rows
        return
    if not reported:
        iu.assert_nothing(r, case)
        assert outcomes.count("check_run") == 1 and "check_failed" not in outcomes, rows
        return
    assert r.returncode == 0, (r.returncode, r.stderr.decode()[-800:])
    out = iu.hso(r)
    assert out is not None, f"D4: nothing reported; stderr {r.stderr.decode()[-800:]!r}"
    ctx = str(out.get("additionalContext") or "")
    assert _POST_ID in ctx and short in ctx, f"the check and HEAD's sha are not named: {ctx!r}"
    assert "amend before the lead merges" in ctx, ctx
    assert "check_failed" in outcomes and outcomes.count("check_run") == 1, rows
    assert [x for x in rows if x.get("outcome") == "check_failed"][0]["unit"] == _POST_ID, rows


# ---- the I1.e fold (L323; bsd-i1e r1 a7e2bca5): the clone leg's G1, G2, G3, S1, S2 ----------

def _leg(env_in: dict, root: Path, hooks: dict, **extra):
    """Fire the PostToolUse dispatcher for `env_in`; (stdout context or None, result)."""
    hits = iu.dispatch_hooks_of(hooks, "PostToolUse", env_in)
    if not hits:
        return None, None
    r = iu.run_entry(hits[0][1]["command"], root, env_in, timeout=60, **extra)
    out = iu.hso(r) if r.returncode == 0 else None
    return (str(out.get("additionalContext") or "") if out else None), r


def _clone_repo(pp: "str | None", files=None, **extra):
    """(root, proj, git env, hooks): a sandbox repository with NO generated commit-msg hook (a
    clone), its units compiled with the b3 events in the option."""
    root, proj = iu.sandbox()
    kw = {"PYTHONPATH": pp} if pp else {}
    env = iu.checks_repo(root, proj, {"a.txt": "a\n", **(files or {})}, git_hooks=False,
                         **kw, **extra)
    return root, proj, env, json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["fixed-on-task-branch", "master-merged-into-branch"])
def test_post_leg_fixed_on_task_branch(case):
    """i1e-r1-G1 (L323). The clone leg judges HEAD (`env.commit`): a registry row newly reading
    `fixed <sha>`, the sha an ancestor, committed on a task branch, breaks fixed-is-reachable
    ("the commit is not on master"). a7e2bca5: the clause can be dropped unseen.

    bug-630 (`master-merged-into-branch`): master records the row fixed, and the task branch
    merges master: the merge's row equals master's, so it is not newly fixed (a row is newly
    fixed only when it differs from that row in every parent) and the leg reports nothing.
    9fd47627 (d5215241's case): the first parent alone was read, and the merge failed "newly
    read fixed in a commit that is not on master"."""
    from tests.test_instruction_checks import _REGISTRY, _base_files, _copy_local_check
    root, proj = iu.sandbox()
    _copy_local_check(proj, "fixed-is-reachable")
    env = iu.checks_repo(root, proj, _base_files(status="open", fix="none yet"), git_hooks=False)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    sha = iu.head(proj, env)
    fixed = {"workflow/bug_registry.md": _REGISTRY.format(status=f"fixed `{sha[:8]}`",
                                                          fix=f"`{sha[:8]}`")}
    if case == "master-merged-into-branch":
        iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
        iu.write_files(proj, {"t.txt": "t\n"})
        iu.git_ok(proj, "add", "t.txt", env=env)
        iu.git_ok(proj, "commit", "-q", "-m", "task work", env=env)
        iu.git_ok(proj, "checkout", "-q", "master", env=env)
        iu.write_files(proj, fixed)
        iu.git_ok(proj, "commit", "-q", "-am", "registry: bug-001 fixed", env=env)
        iu.git_ok(proj, "checkout", "-q", "task-x", env=env)
        iu.git_ok(proj, "merge", "--no-ff", "-q", "-m", "merge master", "master", env=env)
        ctx, r = _leg(iu.as_post(iu.bash_env(proj, "g1merge", "git merge --no-ff master",
                                             cwd=proj)), root, hooks)
        assert r is not None, "D4: no PostToolUse dispatcher selects the merge"
        assert "fixed-is-reachable" not in (ctx or ""), (
            f"bug-630: master's fixed row read as fixed by the branch's merge: {ctx!r}")
        return
    iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
    iu.write_files(proj, fixed)
    iu.git_ok(proj, "commit", "-q", "-am", "registry: bug-001 fixed", env=env)
    ctx, r = _leg(iu.as_post(iu.bash_env(proj, "g1sess", "git commit -am 'x'", cwd=proj)),
                  root, hooks)
    assert r is not None, "D4: no PostToolUse dispatcher selects the commit"
    assert ctx and "fixed-is-reachable" in ctx, (
        f"G1: a fixed row committed on a task branch passed the leg: {ctx!r}")


@pytest.mark.parametrize("case", ["cut-mid-run", "spent-before-start"])
def test_post_leg_budget_reports_what_did_not_run(case, no_check_pp_dispatch):
    """i1e-r1-G2 (L323), bug-640 (perf-cc F13). Under a test-sized `RMX_RULES_FIRE_BUDGET_S`
    the leg returns inside its budget, and a check it did not finish is `not judged`, never a
    pass and never a break: its line names the budget, the window and the time used before the
    checks; the header does not say the commit "breaks" it; the next step is `rmx rules check
    --on auto --head`; the ledger's `check_failed` cause is `budget`. `cut-mid-run`: a slow
    check is stopped by the budget after its own seconds. `spent-before-start`: a budget spent
    before the checks start (0.05 s, gone while the CLI starts; never a real 9 s wait) starts
    no check, and the once marker is not written, so the same HEAD in the same session is
    judged on the next call (here with the default budget: the check runs and fails).
    a7e2bca5: the budget can be dropped unseen. 9fd47627: `could not run`, "breaks 1 check",
    "fix it and amend", cause `could not run`, and the second call says nothing (the marker)."""
    root, proj = iu.sandbox()
    run = "sleep 40" if case == "cut-mid-run" else "exit 1"
    iu.install_check(proj, "i1e-g2-slow", "commit", run, "I1E-G2 slow.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                         PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    env_in = iu.as_post(iu.bash_env(proj, f"g2{case}", "git commit -am 'x'", cwd=proj))
    hits = iu.dispatch_hooks_of(hooks, "PostToolUse", env_in)
    assert hits, "D4: no PostToolUse dispatcher"
    budget = "3" if case == "cut-mid-run" else "0.05"
    before = len(_ledger(root))
    r = iu.run_entry(hits[0][1]["command"], root, env_in, timeout=30,
                     PYTHONPATH=no_check_pp_dispatch, **{iu.FIRE_BUDGET_ENV: budget})
    out = iu.hso(r)
    ctx = str((out or {}).get("additionalContext") or "")
    line = [ln for ln in ctx.splitlines() if "i1e-g2-slow" in ln and "not judged" in ln]
    assert line, (f"bug-640: the check the budget stopped is not named `not judged`: {ctx!r} "
                  f"stderr {r.stderr.decode()[-500:]!r}")
    want = "stopped by the dispatcher's budget after" if case == "cut-mid-run" else "not started"
    assert want in line[0], f"bug-640: the line does not say how it was not judged: {line[0]!r}"
    assert f"the dispatcher's {budget}s window" in ctx and "used before the checks" in ctx, (
        f"bug-640: the window and the time before the checks are not named: {ctx!r}")
    assert "breaks" not in ctx, f"bug-640: a check that was not judged reads as a break: {ctx!r}"
    assert "rmx rules check --on auto --head" in ctx and "amend" not in ctx, (
        f"bug-640: the next step is not the command that judges HEAD: {ctx!r}")
    rows = [x for x in _ledger(root)[before:] if x.get("outcome") == "check_failed"]
    assert rows and str(rows[0].get("cause") or "").startswith("budget"), (
        f"bug-640: the ledger cause is not `budget`: {rows}")
    if case == "spent-before-start":
        assert rows[0]["cause"] == "budget not-started", rows
        again = iu.run_entry(hits[0][1]["command"], root, env_in, timeout=30,
                             PYTHONPATH=no_check_pp_dispatch)
        ctx2 = str((iu.hso(again) or {}).get("additionalContext") or "")
        assert "i1e-g2-slow fail" in ctx2 and "breaks 1 check(s)" in ctx2, (
            f"bug-640: a commit the budget left not judged was not judged again: {ctx2!r} "
            f"stderr {again.stderr.decode()[-500:]!r}")


@pytest.mark.parametrize("cls", ["unjudged", "judge-head", "skew"])
def test_every_next_step_hint_works(cls, no_check_pp_dispatch):
    """bug-680: each class of `checks.NEXT_STEP_LINES` that names a command, planted through the
    PostToolUse leg on a commit already made under a test-sized budget: `unjudged` (a 0.05 s
    budget starts no check), `judge-head` (a failing check judged, a slow one cut by a 3 s
    budget, held by a gate: `made`, then `judge-head`). The leg prints the table's line, and its command, run as
    printed in the repository it names, judges that commit with every check (the failing check
    is reported, exit 1).

    CF2 R13 (`#builtins`, 680-B1's path: a commit already made, no commit-msg hook): `skew` is
    the dev tree's `run: 'rmx rules builtin fixed-is-reachable'` on an older hook runtime
    without that builtin (`iu.older_rmx`). The leg holds the `skew` line and, for that check,
    neither "amend" nor `--head` (the same runtime cannot judge it); `rmx install-hooks
    --check`, as printed, exits 1 naming `fixed-is-reachable`.
    HEAD: the leg says "fix it and amend" (680-B1's consequence), no `skew` line."""
    import string
    from refmatrix import checks
    root, proj = iu.sandbox()
    env_over = {}
    if cls == "skew":
        iu.install_check(proj, "n680-skew", "commit", "rmx rules builtin fixed-is-reachable",
                         "N680 skew.")
        older = iu.older_rmx(iu.short_home("cf2r13"), builtins=("fixed-is-reachable",))
        env_over = {"HOME": str(older.parent.parent)}
    else:
        iu.install_check(proj, "n680-fail", "commit", "exit 1", "N680 failing.")
    gate = Path(tempfile.mkdtemp(prefix="n680-")) / "release"
    if cls == "judge-head":
        # held open by a gate, not a real wait: the leg's budget cuts it; the route runs it
        # after the gate is written
        iu.install_check(proj, "n680-slow", "commit", f"[ -e {gate} ] || sleep 40",
                         "N680 slow.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                         PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    env_in = iu.as_post(iu.bash_env(proj, f"n680{cls}", "git commit -am 'x'", cwd=proj))
    hits = iu.dispatch_hooks_of(hooks, "PostToolUse", env_in)
    assert hits, "D4: no PostToolUse dispatcher"
    budget = {"unjudged": "0.05", "judge-head": "3", "skew": "30"}[cls]
    run_env = iu.hook_env(root, PYTHONPATH=no_check_pp_dispatch,
                          **{iu.FIRE_BUDGET_ENV: budget, **env_over})
    r = iu.run_entry(hits[0][1]["command"], root, env_in, timeout=60, env=run_env)
    ctx = str((iu.hso(r) or {}).get("additionalContext") or "")
    if cls == "skew":
        assert "n680-skew" in ctx, (f"[skew] the leg does not name the check: {ctx!r} "
                                    f"stderr {r.stderr.decode()[-500:]!r}")
        assert "amend" not in ctx and "--head" not in ctx, (
            f"[skew] the leg routes a check its runtime cannot run to an amend or --head: "
            f"{ctx!r}")
        assert cls in checks.NEXT_STEP_LINES, f"no `{cls}` class in NEXT_STEP_LINES"
    rx, seen = "", set()
    for lit, field, _spec, _conv in string.Formatter().parse(checks.NEXT_STEP_LINES[cls]):
        rx += re.escape(lit)
        if field is not None:
            rx += f"(?P={field})" if field in seen else f"(?P<{field}>.+?)"
            seen.add(field)
    m = re.search(rx + r"$", ctx, re.M)
    assert m, (f"[{cls}] the leg does not print the table's line: {ctx!r} "
               f"stderr {r.stderr.decode()[-500:]!r}")
    if cls == "skew":
        routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
        assert routes == ["rmx install-hooks --check"], routes
        # as printed, in the session's HOME (its hook runtime is the older one)
        out = subprocess.run([h.rmx_bin(), *routes[0].split()[1:]], env=run_env,
                             cwd=str(proj), capture_output=True, text=True, timeout=240)
        text = iu.out_of(out)
        assert out.returncode == 1 and iu.lines_with(text, "fixed-is-reachable"), (
            f"[skew] `{routes[0]}` as printed does not exit 1 naming fixed-is-reachable "
            f"(exit {out.returncode}):\n{text[-2500:]}")
        return
    head = iu.head(proj, env)
    assert head.startswith(m.group("short")), (m.group("short"), head)
    if cls == "judge-head":
        assert checks.NEXT_STEP_LINES["made"].format(short=m.group("short")) in ctx, ctx
    routes = re.findall(r"`(rmx [^`]+)`", m.group(0))
    assert routes == ["rmx rules check --on auto --head"], routes
    assert Path(m.group("repo")).resolve() == proj.resolve(), (m.group("repo"), proj)
    gate.write_text("go\n")
    # as printed, in the repository the line names (iu.rmx runs in the store's project)
    out = iu.rmx(root, *routes[0].split()[1:], "--json", PYTHONPATH=no_check_pp_dispatch)
    assert out.returncode == 1, (out.returncode, iu.out_of(out)[-1500:])
    res = json.loads(out.stdout)
    assert "n680-fail" in [f["id"] for f in res["failed"]], res


def test_a_report_with_a_skew_and_a_failure_routes_each(no_check_pp_dispatch):
    """green-cf2's gap 2 (task-cf2 `#builtins`: "when both kinds are present, the skew line is
    appended, as `judge-head` is appended to `made`"; RED planted the skew alone, red-cf2
    `#spec-issues`). One commit already made (680's path, no commit-msg hook), two checks in
    one run of the generated PostToolUse leg: `n680-fail` fails (exit 1) and `n680-skew` runs
    the dev tree's `rmx rules builtin fixed-is-reachable` on an older hook runtime without that
    builtin. The leg names the first `fail` and the second `could not run`; its next step is
    `made` (the failure is fixed and amended) with the `skew` line appended, and no `--head`
    (the same runtime cannot judge the skew)."""
    import string
    from refmatrix import checks
    root, proj = iu.sandbox()
    iu.install_check(proj, "n680-fail", "commit", "exit 1", "N680 failing.")
    iu.install_check(proj, "n680-skew", "commit", "rmx rules builtin fixed-is-reachable",
                     "N680 skew.")
    older = iu.older_rmx(iu.short_home("cf2g2"), builtins=("fixed-is-reachable",))
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                         PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    env_in = iu.as_post(iu.bash_env(proj, "n680mixed", "git commit -am 'x'", cwd=proj))
    hits = iu.dispatch_hooks_of(hooks, "PostToolUse", env_in)
    assert hits, "D4: no PostToolUse dispatcher"
    run_env = iu.hook_env(root, PYTHONPATH=no_check_pp_dispatch, HOME=str(older.parent.parent),
                          **{iu.FIRE_BUDGET_ENV: "30"})
    r = iu.run_entry(hits[0][1]["command"], root, env_in, timeout=60, env=run_env)
    ctx = str((iu.hso(r) or {}).get("additionalContext") or "")
    assert iu.lines_with(ctx, "n680-fail", " fail "), f"the failure is not named `fail`: {ctx!r}"
    assert iu.lines_with(ctx, "n680-skew", "could not run", "exit 127"), (
        f"the skew is not named `could not run` (exit 127): {ctx!r}")
    short = iu.head(proj, env)[:7]
    rx = "".join(re.escape(lit) + ("" if f is None else "(.+?)")
                 for lit, f, _s, _c in string.Formatter().parse(checks.NEXT_STEP_LINES["skew"]))
    made = checks.NEXT_STEP_LINES["made"].format(short=short)
    m = re.search(re.escape(made) + "; " + rx + "$", ctx, re.M)
    assert m and m.group(1) == "1", (
        f"the next step is not `made` with the skew line appended for 1 check: {ctx!r}")
    assert "--head" not in ctx, f"a skew is routed to --head: {ctx!r}"


@pytest.fixture(scope="module")
def no_check_pp_dispatch(tmp_path_factory) -> str:
    return iu.overlay_pythonpath(iu.build_no_check_site(tmp_path_factory.mktemp("nocheck2")))


def test_post_leg_report_is_cut_at_the_cap(no_check_pp_dispatch):
    """i1e-r1-G3 (L323). Six failing local checks whose texts total well over the 4,000 B
    `instruction_post` cap: the leg's stdout fits the cap, and the cut keeps the pointer
    `run \\`rmx rules check` for the rest. a7e2bca5: the cut can be dropped unseen."""
    root, proj = iu.sandbox()
    for n in range(6):
        iu.install_check(proj, f"i1e-g3-{n}", "commit", "exit 1",
                         f"I1E-G3-{n}: " + ("x" * 880))
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                         PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    env_in = iu.as_post(iu.bash_env(proj, "g3sess", "git commit -am 'x'", cwd=proj))
    ctx, r = _leg(env_in, root, hooks, PYTHONPATH=no_check_pp_dispatch)
    assert r is not None and ctx, "fixture: the leg reported nothing"
    # Claude Code reads the trimmed stdout; the cap is on the JSON object.
    assert len(r.stdout.strip()) <= 4000, (
        f"G3: the leg's report is {len(r.stdout.strip())} B, over the cap")
    assert "rmx rules check" in ctx, f"G3: the cut lost the pointer: ...{ctx[-300:]!r}"


@pytest.mark.parametrize("into", ["task-branch", "master", "task-branch-commit-check"])
def test_post_leg_merge_scope(into):
    """i1e-r1-S1 (L323 (1)). In a clone, a `--no-ff` merge INTO a task branch runs the commit
    checks only: a local merge check and pop-in-commit's merge clause do not fire there. The
    same merge into master runs them. a7e2bca5: the task-branch merge is judged as a trunk merge.
    `task-branch-commit-check` (i1e-c-S2, L327): the commit checks DO run on that merge, over
    its range: a merge message naming a `bug-NNN` the registry has no row for is reported by
    registry-row. 94e4d9ca: the task-branch merge runs nothing."""
    from tests.test_instruction_checks import _base_files, _POP
    root, proj = iu.sandbox()
    iu.install_check(proj, "i1e-s1-merge", "merge", "exit 1", "I1E-S1 merge check.")
    env = iu.checks_repo(root, proj, _base_files(), git_hooks=False)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    target = "master"
    if into.startswith("task-branch"):
        iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
        target = "task-x"
    iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
    iu.write_files(proj, {"t.txt": "t\n"})
    iu.git_ok(proj, "add", "t.txt", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "topic", env=env)
    iu.git_ok(proj, "checkout", "-q", target, env=env)
    msg = "merge topic (bug-777)" if into == "task-branch-commit-check" else "merge topic"
    iu.git_ok(proj, "merge", "--no-ff", "-q", "-m", msg, "topic", env=env)
    env_in = iu.as_post(iu.bash_env(proj, f"s1{into}", "git merge --no-ff topic", cwd=proj))
    ctx, r = _leg(env_in, root, hooks)
    ctx = ctx or ""
    if into == "task-branch-commit-check":
        assert "registry-row" in ctx, (
            f"c-S2: a task-branch merge naming an unknown bug ran no commit check: {ctx!r}")
        assert "i1e-s1-merge" not in ctx, f"S1: a task-branch merge ran a merge check: {ctx!r}"
        return
    if into == "master":
        assert "i1e-s1-merge" in ctx and "pop-in-commit" in ctx, (
            f"S1: a merge into master did not run the merge checks: {ctx!r}")
    else:
        assert "i1e-s1-merge" not in ctx, f"S1: a task-branch merge ran a merge check: {ctx!r}"
        assert "pop-in-commit" not in ctx, (
            f"S1: pop-in-commit's merge clause fired on a task-branch merge: {ctx!r}")


_S2_SILENT = {"merge-base": "git merge-base HEAD topic",
              "log-grep": "git log --grep 'git merge' --oneline",
              "merge-abort": "git merge --abort"}


@pytest.mark.parametrize("case", list(_S2_SILENT) + ["git-C-commit", "repeat-same-head"])
def test_post_leg_bind_and_once(case, tmp_path, no_check_pp_dispatch):
    """i1e-r1-S2 with M2 (L323 (1)). HEAD breaks a local check. `git merge-base`, `git log
    --grep 'git merge'` and `git merge --abort` make no commit: the leg prints nothing.
    `git -C <repo> commit` from another directory is judged (M2). The same unchanged HEAD
    judged twice in one session (a second, failed `git commit`) is reported once.
    a7e2bca5: the first three re-report HEAD, `-C` misses, the repeat re-reports."""
    root, proj = iu.sandbox()
    iu.install_check(proj, "i1e-s2", "commit", "exit 1", "I1E-S2 always fails.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                         PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    pp = {"PYTHONPATH": no_check_pp_dispatch}
    sess = f"s2{case}"
    if case in _S2_SILENT:
        ctx, _r = _leg(iu.as_post(iu.bash_env(proj, sess, _S2_SILENT[case], cwd=proj)),
                       root, hooks, **pp)
        assert not ctx, f"S2: `{_S2_SILENT[case]}` made no commit, yet the leg reported: {ctx!r}"
        return
    if case == "git-C-commit":
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        ctx, r = _leg(iu.as_post(iu.bash_env(proj, sess, f"git -C {proj} commit -am 'x'",
                                             cwd=elsewhere)), root, hooks, **pp)
        assert ctx and "i1e-s2" in ctx, f"M2: `git -C <repo> commit` was not judged: {ctx!r}"
        return
    first, _r = _leg(iu.as_post(iu.bash_env(proj, sess, "git commit -am 'x'", cwd=proj)),
                     root, hooks, **pp)
    assert first and "i1e-s2" in first, f"fixture: the first call was not reported: {first!r}"
    again, _r = _leg(iu.as_post(iu.bash_env(proj, sess, "git commit -m 'again'", cwd=proj)),
                     root, hooks, **pp)
    assert not again, f"S2: the same HEAD was reported twice in one session: {again!r}"


@pytest.mark.parametrize("case", ["own-table", "no-table"])
def test_post_leg_judges_a_repo_by_its_own_table(case, tmp_path, no_check_pp_dispatch):
    """bug-641 (perf-cc F14). A call that commits in ANOTHER repository (`git -C <other>
    commit`) is judged by that repository's own compiled table, as `rmx rules check` judges
    it: `own-table`, its own check is reported and the dispatcher project's is not;
    `no-table`, a repository with no table is not judged (nothing reported, no row).
    9fd47627: the dispatcher's own checks ran there (tldr-fix, 2026-12-03: four checks `could
    not run` together in another project)."""
    root, proj = iu.sandbox()
    iu.install_check(proj, "i1e-home-check", "commit", "exit 1", "I1E-HOME: the home project's.")
    iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False,
                   PYTHONPATH=no_check_pp_dispatch)
    hooks = json.loads((proj / ".claude" / "settings.json").read_text())["hooks"]
    other = Path(tempfile.mkdtemp(prefix="o641-", dir=tmp_path))
    genv = iu.git_env(root)
    files = {"b.txt": "b\n"}
    if case == "own-table":
        # the other project's compiled table, in the shape `checks.load_checks` reads
        files[".claude/rmx-instructions.json"] = json.dumps({"units": [{
            "id": "other-own-check", "kind": "check", "on": "commit", "run": "exit 1",
            "text": "OTHER-OWN: the other project's own check.", "bind": []}]})
    iu.write_files(other, files)
    iu.git_ok(other, "init", "-q", "-b", "master", env=genv)
    iu.git_ok(other, "add", "-A", env=genv)
    iu.git_ok(other, "commit", "-q", "-m", "other: initial", env=genv)
    before = len(_ledger(root))
    ctx, r = _leg(iu.as_post(iu.bash_env(proj, f"o641{case}",
                                         f"git -C {other} commit -am 'x'", cwd=proj)),
                  root, hooks, PYTHONPATH=no_check_pp_dispatch)
    assert r is not None, "D4: no PostToolUse dispatcher selects the commit"
    assert "i1e-home-check" not in (ctx or ""), (
        f"bug-641: the dispatcher project's check judged another repository: {ctx!r}")
    rows = [x for x in _ledger(root)[before:] if str(x.get("outcome")).startswith("check")]
    if case == "own-table":
        assert ctx and "other-own-check" in ctx, (
            f"bug-641: the other repository's own check did not judge its commit: {ctx!r} "
            f"stderr {r.stderr.decode()[-500:]!r}")
    else:
        assert not ctx and not rows, (
            f"bug-641: a repository with no table was judged: {ctx!r} {rows}")


@pytest.mark.parametrize("event", ["PreToolUse", "PostToolUse"])
def test_fire_reads_the_temp_roots_once(event, monkeypatch):
    """bug-639 (perf-cc F11). One `instructions.fire` reads this process's temp roots ONCE,
    however many units it decides (PostToolUse decides each unit twice). The counter wraps
    `hook_temp_roots` and calls through (a spy, `workflow/test_mock_registry.md`); the function
    under test is `fire`. 9fd47627: one call per decided unit (80 per PostToolUse call in this
    repository), each a set of realpath / lstat calls that yield the GIL."""
    from refmatrix import instructions
    root, proj, _hooks = _setup(*_DISPATCH_UNITS)
    calls = []
    real = instructions.hook_temp_roots

    def counted():
        calls.append(1)
        return real()
    monkeypatch.setattr(instructions, "hook_temp_roots", counted)
    entries = json.loads((proj / ".claude" / "rmx-instructions.json").read_text())["units"]
    assert len(entries) > 2, "fixture: too few units to tell once from once per unit"
    env_in = iu.bash_env(proj, "tr639", "git status", cwd=proj)
    if event == "PostToolUse":
        env_in = iu.as_post(env_in)
    instructions.fire(root, event, json.dumps(env_in), started=time.monotonic())
    assert len(calls) == 1, (
        f"bug-639: hook_temp_roots ran {len(calls)} times in one fire over {len(entries)} units")


def test_rules_fire_on_the_mod_path_judges_in_a_child_off_the_write_lane():
    """bug-638 (perf-cc F10, F12). Through the store's real verb host (a daemon child on a
    short root, `tests/http_unix_support.HostStore`): `rmx_rules_fire` for a commit's
    PostToolUse envelope judges the commit in a child process, not in the daemon (the check's
    shell parent is not the daemon's pid), and it is served while the four write-lane workers
    are held by parked writes (its lane is the read lane: it writes ledger files, no store row).
    9fd47627: the check ran in the daemon's lane thread (its parent the daemon), and the verb
    waited behind the parked writes until its deadline."""
    from tests import http_unix_support as hu
    st = hu.HostStore("v638-")
    try:
        root, proj = st.root, st.root.parent
        ppid = st.fx / "check.ppid"
        iu.install_check(proj, "i638-where", "commit", f"echo $PPID > {ppid}; exit 1",
                         "I638: says which process ran the checks.")
        env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False)
        iu.write_files(proj, {"a.txt": "a2\n"})
        iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
        d = st.start()
        c = d.client()
        parked = [c.verb_async("rmx_fx_write_gate", {"gate": "w638"}, deadline_s=30,
                               idempotency_key=f"k-w638-{i}") for i in range(4)]
        try:
            d.wait_entered("w638", 4)
            env_in = iu.as_post(iu.bash_env(proj, "m638", "git commit -am 'x'", cwd=proj))
            resp = c.verb("rmx_rules_fire", {"event": "PostToolUse", "session": "m638",
                                             "envelope": env_in}, session="m638",
                          deadline_s=9, timeout=30)
        finally:
            d.release("w638")
        for f in parked:
            f.result(60)
        assert resp.status == 200, (
            f"bug-638: rmx_rules_fire was not served beside a full write lane: {resp.status} "
            f"{resp.raw[-800:]!r}")
        ctx = str(resp.json["result"].get("context") or "")
        assert "i638-where" in ctx, f"fixture: the commit was not judged: {ctx!r}"
        assert ppid.is_file(), "fixture: the check never ran"
        assert int(ppid.read_text().strip()) != d.pid, (
            "bug-638: the commit check ran in the daemon's own process")
    finally:
        st.close()


# ---- task 24.2a AC-5 (R8): `rmx_rules_fire`, the dispatcher behind a verb -----------------------

_DISPATCH_UNITS = ("dispatch-deny-sub-store", "dispatch-deny-edit-store",
                   "dispatch-deny-edit-no-store", "dispatch-deny-multiedit-unless",
                   "dispatch-deny-when", "dispatch-gate-any")


def _dispatch_fixtures():
    """(unit id, side, index, fixture) of every `fire` and `pass` fixture of the six packaged
    dispatch units, read from the unit files."""
    out = []
    for uid in _DISPATCH_UNITS:
        text = (iu.DISPATCH / "triggers" / f"{uid}.md").read_text(encoding="utf-8")
        fm = yaml.safe_load(text.split("---", 2)[1])
        for side in ("fire", "pass"):
            for i, fx in enumerate(fm["unit"]["fixtures"].get(side) or []):
                out.append((uid, side, i, fx))
    return out


def _decision_of_stdout(raw: bytes) -> dict:
    """What `rmx rules fire` printed, as the verb's data: `{"decision", "reason", "context"}`."""
    text = raw.decode("utf-8", "replace").strip()
    if not text:
        return {"decision": None, "reason": None, "context": None}
    out = json.loads(text)["hookSpecificOutput"]
    return {"decision": out.get("permissionDecision"),
            "reason": out.get("permissionDecisionReason"),
            "context": out.get("additionalContext")}


def test_rules_fire_verb_returns_the_decision_the_cli_prints_for_every_fixture(tmp_path):
    """AC-5 (R8). For every `fire` and `pass` fixture of the compiled dispatch units, through
    `instructions._build_state`'s real repo / store state: `rmx_rules_fire` (in-process, its own
    session) returns the decision `rmx rules fire --event PreToolUse` prints for the same
    envelope (decision `deny` | `ask` | None, the reason, the context), writes the same ledger
    rows (the unit and outcome of each), and `units` is a list. At least one fixture is a
    decided call (the fixture set is not vacuous). HEAD: no `rmx_rules_fire` verb."""
    from refmatrix import instructions, verbs
    root, proj, _hooks = _setup(*_DISPATCH_UNITS)
    cases = []
    for uid, side, i, fx in _dispatch_fixtures():
        state = tmp_path / f"{uid}-{side}-{i}"
        state.mkdir()
        if "repo" in fx or "store" in fx:
            instructions._build_state(state, fx)
        cases.append((f"{uid} {side}[{i}]", dict(fx["envelope"], cwd=str(state))))

    def ledger_rows_since(before: int) -> list:
        return sorted(((r_.get("unit"), r_.get("outcome")) for r_ in _ledger(root)[before:]),
                      key=str)
    # The CLI's answer for every fixture first (the control, which runs at HEAD).
    cli = {}
    for label, env_in in cases:
        env_p = dict(env_in, session_id=f"{S}-{label.replace(' ', '-')}-cli")
        before = len(_ledger(root))
        r = h.run_rmx(["rules", "fire", "--event", "PreToolUse"], root=root, cwd=proj,
                      input=json.dumps(env_p), timeout=120)
        assert r.returncode == 0, f"{label}: rc={r.returncode} {r.stderr[-500:]}"
        cli[label] = (_decision_of_stdout(r.stdout.encode()), ledger_rows_since(before))
    assert any(d["decision"] or d["context"] for d, _rows in cli.values()), (
        "fixture: no dispatch fixture produced a decision")
    for label, env_in in cases:
        env_p = dict(env_in, session_id=f"{S}-{label.replace(' ', '-')}-verb")
        before = len(_ledger(root))
        res = verbs.VERBS["rmx_rules_fire"].run(
            root, {"event": "PreToolUse", "session": env_p["session_id"], "envelope": env_p})
        assert isinstance(res["units"], list), res
        got = {"decision": res["decision"], "reason": res["reason"] or None,
               "context": res["context"] or None}
        assert (got, ledger_rows_since(before)) == cli[label], f"{label}: verb != CLI"
