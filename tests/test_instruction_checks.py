"""task-I1.e (plan-32; ADR-0007 #contract #t4-two-triggers #amend-8): the check runner, its two
triggers, and the first eleven T4 checks (spec `workflow/plans/plan-32-tasks/
task-I1.e-first-checks.md`, AC-1 to AC-13; AC-4 is in `tests/test_hooks_reproducible.py`, AC-5
in `tests/test_instruction_dispatch.py`, AC-8's fixture half in `tests/test_instruction_units.py`,
AC-10 in `tests/test_verb_parity.py`).

Every case drives real `git` in a sandbox project (`tests/instruction_units_support.py`,
section "task-I1.e"): `rmx install-hooks --apply --instructions …` compiles the project's check
units and installs the generated `commit-msg` hook, then a real `git commit` or
`git merge --no-ff` runs it, the way a user's commit does. The runner is also called directly as
`rmx rules check --on <event>`. No daemon is up (risk 5); AC-1 has one case beside a held
writer lock. The local checks here are shell lines the test writes; where the packaged checks
would add their own verdicts, the test runs a copy of the package that ships no check
(`build_no_check_site`), the real state of a refmatrix release with none.

Contracts these tests pin where the spec leaves a choice (RED's traps, `workflow/review-output/
i1e-red-notes.md` #traps): a check's `run:` is a shell command line run from the repository
root; D2's knob is `RMX_CHECK_TIMEOUT_S`; a failure prints a line naming the unit id; a
`could not run` failure prints `could not run` on the line naming the unit; the ledger rows are
`outcome: check_failed` / `check_run` with `event` = the `--on` event; the self-audit lines are
`workflow/SELF_AUDIT.md`'s summary form; a test "named with its E line" is
`<file>::<test>` and `E <error>` on one line.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

import pytest

from tests import gmd_gate_tree  # task 31.3 R6: the one gate-tree helper
from tests import instruction_units_support as iu

REPO = iu.REPO


@pytest.fixture(scope="module")
def no_check_pp(tmp_path_factory) -> str:
    """The child PYTHONPATH of a refmatrix that ships no check (`build_no_check_site`)."""
    site = iu.build_no_check_site(tmp_path_factory.mktemp("nocheck"))
    return iu.overlay_pythonpath(site)


def _failed_lines(out: str, uid: str) -> "list[str]":
    """Output lines that name `uid` as failed (a line with the id and `fail` or `could not
    run`)."""
    return [ln for ln in out.splitlines()
            if uid in ln and re.search(r"fail|could not run", ln, re.I)]


# ---- AC-1: the hook stops a bad commit ------------------------------------------------------

_STOP_ID = "i1e-stop-blocked"
_STOP_TEXT = "I1E-STOP-TEXT: BLOCKED.txt is in this commit. Run `git restore --staged BLOCKED.txt`."
_STOP_RUN = "! git diff --cached --name-only | grep -qx BLOCKED.txt"
_AC1 = ["staged", "commit-a", "add-and-commit", "amend", "without", "beside-held-writer",
        "no-rmx-on-path"]


@pytest.mark.parametrize("case", _AC1)
def test_commit_msg_hook(case, no_check_pp):
    """AC-1. After `--apply` with a local check that fails when BLOCKED.txt is staged, every
    way of committing it (`git commit`, `commit -a`, `git add … && git commit` in one bash line,
    `--amend`) exits non-zero, prints the unit's text, and leaves HEAD where it was; a commit
    without it is made. No daemon is up; one case holds the store's writer lock (risk 5: the
    commit is neither slowed nor stopped by it). Risk 7: with no `rmx` on PATH the commit is
    stopped with a line naming `rmx`. HEAD: no `commit-msg` hook is generated, so every commit
    is made."""
    root, proj = iu.sandbox()
    iu.install_check(proj, _STOP_ID, "commit", _STOP_RUN, _STOP_TEXT)
    env = iu.checks_repo(root, proj, {"BLOCKED.txt": "v1\n", "ok.txt": "v1\n"},
                         PYTHONPATH=no_check_pp)
    hook = iu.commit_msg_hook(proj)
    assert hook.is_file() and os.access(hook, os.X_OK), (
        f"D3: no executable generated commit-msg hook after --apply: {sorted(os.listdir(hook.parent))}")
    before = iu.head(proj, env)
    held = None
    if case == "no-rmx-on-path":
        env = dict(env, PATH="/usr/bin:/bin")
    blocked = case != "without"
    if case in ("staged", "beside-held-writer", "no-rmx-on-path"):
        iu.write_files(proj, {"BLOCKED.txt": "v2\n"})
        iu.git_ok(proj, "add", "BLOCKED.txt", env=env)
        argv = ["git", "commit", "-m", "i1e: change BLOCKED"]
    elif case == "commit-a":
        iu.write_files(proj, {"BLOCKED.txt": "v2\n"})
        argv = ["git", "commit", "-a", "-m", "i1e: commit -a"]
    elif case == "add-and-commit":
        iu.write_files(proj, {"BLOCKED.txt": "v2\n"})
        argv = ["/bin/bash", "-c", "git add BLOCKED.txt && git commit -m 'i1e: add and commit'"]
    elif case == "amend":
        iu.write_files(proj, {"BLOCKED.txt": "v2\n"})
        iu.git_ok(proj, "add", "BLOCKED.txt", env=env)
        argv = ["git", "commit", "--amend", "-m", "i1e: amend"]
    else:
        iu.write_files(proj, {"ok.txt": "v2\n"})
        iu.git_ok(proj, "add", "ok.txt", env=env)
        argv = ["git", "commit", "-m", "i1e: change ok"]
    if case == "beside-held-writer":
        held = iu.held_writer(root)
    try:
        rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=60)
    finally:
        if held is not None:
            held.close()
    assert rc is not None, f"the commit hung (killed after {secs:.0f}s):\n{out[-1500:]}"
    after = iu.head(proj, env)
    if not blocked:
        assert rc == 0 and after != before, f"a clean commit was not made ({rc}):\n{out[-1500:]}"
        return
    assert rc != 0, f"M1: a commit holding BLOCKED.txt was made (exit 0):\n{out[-1500:]}"
    assert after == before, "the commit was stopped but HEAD moved"
    if case == "no-rmx-on-path":
        named = [ln for ln in out.splitlines() if re.search(r"\brmx\b", ln)]
        assert named, f"risk 7: the stop does not name the missing rmx:\n{out[-1500:]}"
        return
    assert "I1E-STOP-TEXT" in out, f"the unit's text is not printed:\n{out[-1500:]}"
    assert _failed_lines(out, _STOP_ID), f"the failed check is not named:\n{out[-1500:]}"
    # risk 5 (beside a held writer): the stop is the check's own (its text and id above), not a
    # lock error; `run_bounded`'s kill is the hang guard. No wall-clock bound (29.4 #r3-rule).


# ---- AC-2: the event comes from the repository ----------------------------------------------

_EV_RUN = "printf '%s ON=%s\\n' {uid} \"$RMX_CHECK_ON\" >> {log}"
_AC2 = {"commit": {"ev-commit"},
        "pyproject-other-line": {"ev-commit"},
        "version-line": {"ev-commit", "ev-release"},
        "merge-no-ff": {"ev-commit", "ev-merge"}}


@pytest.mark.parametrize("case", list(_AC2))
def test_hook_event(case, tmp_path, no_check_pp):
    """AC-2. Three local checks, one per event, each appending its id to a log. A `--no-ff`
    merge runs the merge check AND the commit check (M2: MERGE_HEAD not read; M3: a merge
    skips the commit checks); a commit that changes the version line of `pyproject.toml` runs
    the release and commit checks; a commit that changes another line of it, or any other
    file, runs the commit check only. HEAD: no hook, nothing runs."""
    root, proj = iu.sandbox()
    log = tmp_path / "events.log"
    for uid, on in (("ev-commit", "commit"), ("ev-merge", "merge"), ("ev-release", "release")):
        iu.install_check(proj, uid, on, _EV_RUN.format(uid=uid, log=log), f"{uid} ran.")
    pyproject = '[project]\nname = "x"\nversion = "0.1.0"\ndescription = "d1"\n'
    env = iu.checks_repo(root, proj, {"pyproject.toml": pyproject, "a.txt": "a\n"},
                         PYTHONPATH=no_check_pp)
    if case == "merge-no-ff":
        iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
        iu.write_files(proj, {"t.txt": "t\n"})
        iu.git_ok(proj, "add", "t.txt", env=env)
        iu.git_ok(proj, "commit", "-q", "-m", "topic work", env=env)
        iu.git_ok(proj, "checkout", "-q", "master", env=env)
        iu.write_files(proj, {"m.txt": "m\n"})
        iu.git_ok(proj, "add", "m.txt", env=env)
        iu.git_ok(proj, "commit", "-q", "-m", "master work", env=env)
        log.unlink(missing_ok=True)
        argv = ["git", "merge", "--no-ff", "-m", "merge topic", "topic"]
    else:
        if case == "commit":
            iu.write_files(proj, {"a.txt": "a2\n"})
            path = "a.txt"
        else:
            new = pyproject.replace('"d1"', '"d2"') if case == "pyproject-other-line" \
                else pyproject.replace('"0.1.0"', '"0.1.1"')
            iu.write_files(proj, {"pyproject.toml": new})
            path = "pyproject.toml"
        iu.git_ok(proj, "add", path, env=env)
        argv = ["git", "commit", "-m", f"i1e: {case}"]
    rc, out, _ = iu.run_bounded(argv, cwd=proj, env=env, timeout=60)
    assert rc == 0, f"the {case} did not complete ({rc}):\n{out[-1500:]}"
    ran = {ln.split()[0] for ln in log.read_text().splitlines()} if log.exists() else set()
    assert ran == _AC2[case], f"{case}: ran {sorted(ran)}, want {sorted(_AC2[case])}\n{out[-800:]}"


# ---- AC-3: not running is failing -----------------------------------------------------------

_AC3 = {"not-found": "i1e-no-such-command-zz --flag",
        "not-executable": "./scripts/i1e-noexec.sh",
        "times-out": "sleep 45",
        # CF2 R12 (task-cf2 `#builtins`, 680-B1's case 1): the dev tree's own local unit's run
        # (`.claude/checks/fixed-is-reachable.md`), on a hook runtime without that builtin
        "builtin-skew": "rmx rules builtin fixed-is-reachable"}


def _check_failed_cause(root: Path, uid: str) -> str:
    """The cause of `uid`'s newest `check_failed` row in the store's instruction ledger."""
    rows = [r for r in iu.ledger_rows(iu.ledger_path(root))[0]
            if r.get("outcome") == "check_failed" and r.get("unit") == uid]
    assert rows, f"no check_failed row for {uid}"
    return str(rows[-1].get("cause") or "")


@pytest.mark.parametrize("case", list(_AC3))
def test_unrunnable_check_fails(case, no_check_pp):
    """AC-3 (D2). A check whose command does not exist, one that is not executable, and one
    that outlives the test-sized timeout (`RMX_CHECK_TIMEOUT_S=2`) each fail as `could not run`,
    named, and the commit is stopped (M4: cannot-start counts as passed; M5: no timeout). The
    timed-out commit returns well inside the 45 s the command asks for. HEAD: no hook, the
    commit is made.

    CF2 R12 (`#builtins`): `builtin-skew` runs the commit-msg hook on the older runtime
    (`iu.older_rmx` at `$HOME/bin/rmx`, the hook PATH's first) without `fixed-is-reachable`: the
    check could not run (`exit 127`, click's `Invalid value for` line), never `fail`; its
    `check_failed` cause starts `skew`; the next step names `rmx install-hooks --check`, never
    "fix, stage the fix". `not-found`'s cause starts `cannot-start` (a 127 is not every skew).
    HEAD: "D2: no line names i1e-unrunnable-builtin-skew as `could not run`" (it reads `fail`,
    exit 1, `no builtin check 'fixed-is-reachable'`)."""
    root, proj = iu.sandbox()
    uid = f"i1e-unrunnable-{case}"
    iu.install_check(proj, uid, "commit", _AC3[case], f"I1E-UNRUNNABLE {case}.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n",
                                       "scripts/i1e-noexec.sh": "#!/bin/sh\nexit 0\n"},
                         PYTHONPATH=no_check_pp, **{iu.CHECK_TIMEOUT_ENV: "2"})
    os.chmod(proj / "scripts" / "i1e-noexec.sh", 0o644)
    if case == "builtin-skew":
        older = iu.older_rmx(iu.short_home("cf2r12"), builtins=("fixed-is-reachable",))
        env = dict(env, HOME=str(older.parent.parent))
    before = iu.head(proj, env)
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "add", "a.txt", env=env)
    rc, out, secs = iu.run_bounded(["git", "commit", "-m", "i1e: unrunnable"], cwd=proj,
                                   env=env, timeout=40)
    assert rc is not None, f"M5: the commit waited out the check's sleep ({secs:.0f}s)"
    assert rc != 0, f"M4: an unrunnable check let the commit through:\n{out[-1500:]}"
    assert iu.head(proj, env) == before, "stopped, but HEAD moved"
    named = [ln for ln in out.splitlines() if uid in ln and "could not run" in ln]
    assert named, f"D2: no line names {uid} as `could not run`:\n{out[-1500:]}"
    if case == "times-out":
        # The knob, not a clock: the line says the check timed out after the 2 s it was given
        # (M5 is killed by `rc is not None`: with no timeout the 45 s sleep outlives the guard).
        assert [ln for ln in named if re.search(r"after 2(\.0)?\s*s", ln)
                and iu.CHECK_TIMEOUT_ENV in ln], (
            f"the timeout line does not name the 2 s knob:\n{out[-1500:]}")
    if case == "not-found":
        cause = _check_failed_cause(root, uid)
        assert cause.startswith("cannot-start"), f"a missing command's cause is {cause!r}"
    if case == "builtin-skew":
        assert [ln for ln in named if "exit 127" in ln and "Invalid value for" in ln], (
            f"the line does not name `exit 127` and click's usage error:\n{out[-1500:]}")
        failed = [ln for ln in out.splitlines() if uid in ln and re.search(r"\bfail\b", ln)]
        assert not failed, f"a skew reads as `fail`: {failed}"
        cause = _check_failed_cause(root, uid)
        assert cause.startswith("skew"), f"the ledger cause is {cause!r}, not `skew`"
        assert "rmx install-hooks --check" in out and "fix, stage the fix" not in out, (
            f"the next step of a skew is not `rmx install-hooks --check`:\n{out[-1500:]}")


# ---- AC-6: the command sees the right files -------------------------------------------------

_DUMP_SH = r"""#!/bin/sh
# I1.e RED: write what a check sees to $1.
{
  printf 'ON=%s\n' "$RMX_CHECK_ON"
  printf 'RANGE=%s\n' "$RMX_CHECK_RANGE"
  printf 'PWD=%s\n' "$(pwd -P)"
  printf 'FILES<<\n%s\n>>\n' "$RMX_CHECK_FILES"
  printf 'MSG<<\n'; [ -n "$RMX_CHECK_MESSAGE" ] && cat "$RMX_CHECK_MESSAGE"; printf '\n>>\n'
  printf 'REVS<<\n'; [ -n "$RMX_CHECK_RANGE" ] && git rev-list "$RMX_CHECK_RANGE"; printf '>>\n'
} > "$1"
"""


def _dump(path: Path) -> dict:
    text = path.read_text()
    out = {}
    for k in ("ON", "RANGE", "PWD"):
        m = re.search(rf"(?m)^{k}=(.*)$", text)
        out[k] = m.group(1) if m else None
    for k in ("FILES", "MSG", "REVS"):
        m = re.search(rf"(?ms)^{k}<<\n(.*?)\n?>>$", text)
        out[k] = m.group(1) if m else ""
    return out


@pytest.mark.parametrize("event", ["commit", "merge"])
def test_check_environment(event, tmp_path, no_check_pp):
    """AC-6 (D1). A commit check and a merge check that dump their environment. `commit`: the
    commit check sees exactly the commit's files, the message file's text, and runs from the
    repository root. `merge`: both checks see exactly the files the branch changed (not the
    trunk's own commit), a range whose `git rev-list` is the branch's commits, and the merge
    message (M9: RMX_CHECK_FILES empty on a merge). HEAD: no hook, no dump."""
    root, proj = iu.sandbox()
    for uid, on in (("dump-commit", "commit"), ("dump-merge", "merge")):
        iu.install_check(proj, uid, on, f"sh scripts/i1e-dump.sh {tmp_path / uid}.txt",
                         f"{uid} dumps.")
    env = iu.checks_repo(root, proj, {"scripts/i1e-dump.sh": _DUMP_SH, "base.txt": "b\n"},
                         PYTHONPATH=no_check_pp)
    real_root = str(Path(proj).resolve())
    if event == "commit":
        iu.write_files(proj, {"a.txt": "a\n", "sub/c.txt": "c\n"})
        iu.git_ok(proj, "add", "a.txt", "sub/c.txt", env=env)
        rc, out, _ = iu.run_bounded(["git", "commit", "-m", "I1E-MSG-commit"], cwd=proj,
                                    env=env, timeout=60)
        assert rc == 0, out[-1500:]
        d = tmp_path / "dump-commit.txt"
        assert d.exists(), f"the commit check did not run:\n{out[-800:]}"
        got = _dump(d)
        assert set(got["FILES"].split()) == {"a.txt", "sub/c.txt"}, got
        assert "I1E-MSG-commit" in got["MSG"], got
        assert got["PWD"] == real_root, got
        assert not (tmp_path / "dump-merge.txt").exists(), "a merge check ran on a commit"
        return
    iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
    branch_shas = []
    for name in ("m1.txt", "m2.txt"):
        iu.write_files(proj, {name: name})
        iu.git_ok(proj, "add", name, env=env)
        iu.git_ok(proj, "commit", "-q", "-m", f"topic {name}", env=env)
        branch_shas.append(iu.head(proj, env))
    iu.git_ok(proj, "checkout", "-q", "master", env=env)
    iu.write_files(proj, {"trunk.txt": "t\n"})
    iu.git_ok(proj, "add", "trunk.txt", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "trunk work", env=env)
    rc, out, _ = iu.run_bounded(["git", "merge", "--no-ff", "-m", "I1E-MSG-merge", "topic"],
                                cwd=proj, env=env, timeout=60)
    assert rc == 0, out[-1500:]
    for uid in ("dump-commit", "dump-merge"):
        d = tmp_path / f"{uid}.txt"
        assert d.exists(), f"{uid} did not run on the merge:\n{out[-800:]}"
        got = _dump(d)
        assert set(got["FILES"].split()) == {"m1.txt", "m2.txt"}, (uid, got)
        assert got["RANGE"], (uid, got)
        assert set(got["REVS"].split()) == set(branch_shas), (uid, got, branch_shas)
        assert "I1E-MSG-merge" in got["MSG"], (uid, got)
        assert got["PWD"] == real_root, (uid, got)


# ---- AC-7: each builtin fails on its state and passes without it ----------------------------

_REGISTRY = """# Bug registry {{#root}}

| ID | Symptom / error | File(s) | Root cause | Fix | Tags | Status | Seen | Family | Prior | Guard |
|----|-----------------|---------|------------|-----|------|--------|------|--------|-------|-------|
| bug-001 | a symptom | `a.py` | a cause | {fix} | t | {status} | 1 | other | `none` / n/a / novel | prose-only |
"""
_OPEN = """# Open ch-bsd findings {#root}

| id | report | level | question | prior | reach | class | finding (one line) | consequence | owner / next | opened |
|---|---|---|---|---|---|---|---|---|---|---|
| x1-r1-B1 | [[bsd-x1]] | BULLSHIT | SA-1 | none | n/a | novel | a defect | a consequence | X1 fold | 2026-11-26 |
"""
# The row reader (fix-handoff-check): the dev tree's registry carries its convention comment
# between rows (lines 88-97 at 4027565a); every row after it was invisible to the row reader, so
# fixed-is-reachable read 44 of 394 rows. The judged row (bug-001) stands after such a comment here.
_REGISTRY_SPLIT = _REGISTRY.replace(
    "| bug-001 |",
    "| bug-000 | a symptom | `a.py` | a cause | `aaaaaaa` | t | fixed `aaaaaaa` | 1 | other "
    "| `none` / n/a / novel | prose-only |\n\n<!--\nEntry conventions: one row per bug.\n-->\n"
    "| bug-001 |")
_PLAN = "---\ngmd: \"0.1\"\nid: plan-x\ntitle: \"X\"\ntags: [plan]\nmetadata:\n  status: {s}\n---\n\n# X {{#root}}\n"
_POP = "# POP {{#root}}\n\nrow {n}\n"
_TPL = "src/refmatrix/templates/skills/probe/SKILL.md"


def _templates(version: str, body: str, *, rows: "tuple[str, ...]",
               behind: bool = False) -> dict:
    """A packaged template at `version` with `body`, and VERSIONS.json holding `rows`: the 1.0.0
    row is always the sha of `body one` (the base), a later row the sha of `body` at it.
    `behind`: the template is at 1.1.0 while its table stops at 1.0.0 (committed so)."""
    from refmatrix import instructions

    def text(v: str, b: str) -> str:
        return (f'---\ngmd: "0.1"\nid: probe\ntitle: "probe"\ntags: [skill]\nmetadata:\n'
                f"  node_type: skill\n  version: {v}\n---\n\n# probe {{#root}}\n\n{b}\n")
    if behind:
        version, body = "1.1.0", "body two"
    table = {"schema": 1, "about": "probe", "files": {"skills/probe/SKILL.md": [
        {"version": v, "sha": instructions.source_sha(
            text(v, "body one" if v == "1.0.0" else body))} for v in rows]}}
    return {_TPL: text(version, body),
            "src/refmatrix/templates/VERSIONS.json": json.dumps(table, indent=2) + "\n"}


_POP_TABLE = ("# POP {{#root}}\n\n| # | item | state |\n|---|---|---|\n| a | the a work | {a} |\n"
              "| lc | the lc work | ruled |\n")
_PYPROJECT = '[project]\nname = "x"\nversion = "{v}"\n'
_SELF_AUDIT = """## Self-audit
1 real:     rmx x -> ok
2 wiring:   tests/test_x.py::test_x enters via rmx x
3 census:   rmx grep x -> 1 site; covered: all
4 bound:    one call, 2 s; worst case 2 s
5 busy:     busy -> no daemon call; down -> same
6 guard:    the guard fires on state s; test tests/test_x.py::test_x
7 loud:     forced f -> exit 1, stderr "x"
8 handoff:  none
9 measure:  none: no number
10 power:   tests/test_x.py::test_x fails at base: E "AssertionError"
"""
_TEST_FILE = "def test_alpha_one():\n    assert True\n"
_NAMED = "- tests/test_alpha.py::test_alpha_one E AssertionError: alpha missing (bug-001)\n"
# 24.6's merge-notes line (b4d40212, bsd-0920 B3): the test is named with its E line for mutant
# M10, and M7 is recorded as surviving it.
_M7_LINE = ("- tests/test_scan_prompt_block_order.py::test_the_prompt_command_prints_at_most_its_"
            "budget E AssertionError: assert 10411 <= 8488 (mutant b4d40212 M10, log "
            "lead-246-mut2b.log; M7, the overflow line past its cap, survived it: the fixture's "
            "overflow line is short)\n")

# check/state -> fails?
_AC7 = {
    "pop-in-commit/plan-status-without-pop": True,
    "pop-in-commit/plan-status-with-pop": False,
    "pop-in-commit/merge-without-pop": True,
    "registry-row/unknown-bug": True,
    "registry-row/known-bug": False,
    "fixed-is-reachable/sha-not-ancestor": True,
    "fixed-is-reachable/sha-ancestor": False,
    # i1e-r1-G1 (L323): an ancestor sha, but the commit is made on a task branch, not master.
    "fixed-is-reachable/sha-ancestor-on-task-branch": True,
    "open-findings/release-names-nothing": True,
    "open-findings/release-rules-the-row": False,
    "seen-failing/test-not-named": True,
    "seen-failing/test-named": False,
    # L314: a table row with the full `<file>::<test>` node id and its E line also names it.
    "seen-failing/test-named-in-table-row": False,
    # L314 (b) as RED notes write it: the node id in one cell, the error in its own cell with no
    # `E ` prefix, so only the table form accepts it (kills green's M10table).
    "seen-failing/test-named-in-table-row-plain-error-cell": False,
    # Its must-fail twin: a `…::test` shorthand is not the full node id (ruled to fail).
    "seen-failing/test-named-in-table-row-shorthand": True,
    # bug-418 (rule 7, bsd-0900 B3 left open): an entry whose E text names no error (`E none`,
    # `E -`, a table row whose error cell is `-`) is not seen failing, unless the same line names
    # the mutant commit and its log.
    "seen-failing/test-named-e-none": True,
    "seen-failing/test-named-in-table-row-e-dash": True,
    "seen-failing/test-named-e-none-with-mutant-and-log": False,
    # bsd-0900's confirm of B3 (NO-GO at 957dcb2e): the E text is judged by its first word, so
    # prose after a no-error word does not make it an error (89078c41's own line first) ...
    "seen-failing/test-named-e-none-colon-prose": True,
    "seen-failing/test-named-e-none-period-prose": True,
    "seen-failing/test-named-e-na-dash-prose": True,
    # ... and the mutant exception needs a commit of the repo judged and a log present under
    # workflow/review-output/ at the commit judged, not three tokens.
    "seen-failing/test-named-e-none-fake-mutant": True,
    # process-v2-texts (26.7's and H1.c3's merges): a table row may name the test by its short
    # name when the row or its section names the test's file; a short name whose file is named
    # only in another section is not named, and bug-418's no-error rule still holds.
    "seen-failing/test-named-short-in-table-row-file-in-row": False,
    "seen-failing/test-named-short-in-table-row-file-in-section": False,
    "seen-failing/test-named-short-in-table-row-file-elsewhere": True,
    "seen-failing/test-named-short-in-table-row-e-dash": True,
    # L413-L415 (row 1l): a summary or merge message declaring `kind: bug fix` or `kind: change`
    # is the efficient path, with no red run, so a new test needs no E line; a feature, a group
    # and a mixed declaration still do.
    "seen-failing/kind-bug-fix-no-e-line": False,
    "seen-failing/kind-change-no-e-line": False,
    "seen-failing/kind-feature-no-e-line": True,
    "seen-failing/kind-bug-fix-group-no-e-line": True,
    "seen-failing/kind-bug-fix-and-feature-no-e-line": True,
    # bug-574 (0920-B3, L503): a recorded surviving mutant holds the merge unless the same line
    # names the test that kills it, with its E line. 24.6's M7 line is the case to catch, and a
    # declared kind does not exempt it.
    "seen-failing/mutant-survived-24-6-line": True,
    "seen-failing/mutant-survived-in-summary-file": True,
    "seen-failing/mutant-survived-with-feature-test-named": True,
    "seen-failing/mutant-survived-killed-by-test-with-e-line": False,
    "seen-failing/mutant-survived-killed-by-table-row": False,
    "seen-failing/mutant-survived-killed-by-test-that-does-not-exist": True,
    "seen-failing/mutant-survived-killed-by-test-e-none": True,
    "seen-failing/mutant-survived-without-a-mutant-id": False,
    "seen-failing/no-mutant-survived": False,
    # bug-637: prose ABOUT a mutant names none (perf-cc's F8 sentence failed its own merge); a
    # mutation table's row records one with or without an id
    "seen-failing/mutant-prose-names-no-mutant": False,
    "seen-failing/mutation-table-row-without-an-id": True,
    "pop-in-commit/pop-in-merge-commit-itself": False,  # the POP staged in the merge commit
    # L580 (3): a merge naming `POP row <id>` changes that row, not only the file; a word of
    # the list that is no row (`and the plans table`) is prose.
    "pop-in-commit/merge-names-row-unchanged": True,
    "pop-in-commit/merge-names-row-changed": False,
    "pop-in-commit/merge-names-rows-one-unchanged": True,
    "pop-in-commit/merge-names-row-and-prose": False,
    # bug-680 (L599, bug-635's class guard): a changed packaged template keeps its VERSIONS row
    "template-versions/bumped-without-row": True,
    "template-versions/bumped-with-row": False,
    "template-versions/body-edited-without-bump": True,
    # a template already behind its table, and the commit does not touch it: not judged
    "template-versions/template-unchanged": False,
    # bsd-680 B2: each gate of the builtin pinned (read at the commit, not the work tree; a
    # removed template; the `.md` and top-dir filters; the merge route), and M1 (rows judged)
    "template-versions/row-unstaged": True,
    "template-versions/template-removed": False,
    "template-versions/init-py-changed": False,
    "template-versions/notes-md-changed": False,
    "template-versions/merge-bumped-without-row": True,
    "template-versions/merge-bumped-with-row": False,
    "template-versions/versions-row-dropped": True,
    # bsd-680 M4: a merge of a branch that touched no template, over trunk rows changed after
    # it left (the trunk's own body edit with no bump, made under --no-verify), is not judged
    "template-versions/merge-unrelated-over-changed-trunk-rows": False,
    "pop-in-commit/no-pop-in-project": False,         # the no-POP skip
    "registry-row/no-registry-in-project": False,     # the no-file skip
    "open-findings/no-open-md-in-project": False,     # the no-file skip
    # The row reader (fix-handoff-check): the judged row stands after a comment between rows.
    "fixed-is-reachable/sha-not-ancestor-after-a-comment": True,
    # Task 35.3 R3 (D4): the POP's views read records; a commit (a merge: its range, or the
    # merge commit's own change) that carries only a record the POP's views read carries the
    # POP. G1: a `.md` under workflow/ that no view reads does not.
    "pop-in-commit/plan-status-with-pop-record": False,
    "pop-in-commit/merge-with-pop-record": False,
    "pop-in-commit/pop-record-in-merge-commit-itself": False,
    "pop-in-commit/view-reads-another-dir": False,
    "pop-in-commit/pop-record-archived-by-git-mv": False,
    "pop-in-commit/plan-status-with-unread-md": True,
    # Task 35.3 A2 (7): L580's row check reads the records (D4), never the rendered view: a
    # merge naming `POP row a` that changes only row a's record (the view left unrendered)
    # passes; one that changes row b's record and not row a's is stopped for row a.
    "pop-in-commit/record-merge-names-row-changed": False,
    "pop-in-commit/record-merge-names-row-unchanged": True,
    # Task 35.3 G2: open-findings reads OPEN.md's rendered view over the finding records.
    "open-findings/records-release-names-nothing": True,
    "open-findings/records-release-rules-the-row": False,
    # Task 35.3 R4 (D4): a commit carrying only a findings record runs question-cell, and the
    # stop names the record (`findings/<id>.md`), which a reader of the rendered region cannot.
    "question-cell/finding-record-without-question": True,
    # G11a, bug-454 (0902-r1-B1): a table row naming the test whose only other cell is not an
    # error (an AC id, a description) gives no E line, in the full node-id form (`_error_text`)
    # and the short-name form (`_table_error` for both) alike. bsd-0902's `f1probe.log` rows.
    "seen-failing/test-named-short-in-table-row-ac-cell": True,
    "seen-failing/test-named-in-table-row-ac-cell": True,
    "seen-failing/test-named-in-table-row-description-cell": True,
    "seen-failing/test-named-short-in-table-row-description-cell": True,
    # ... and its controls: an `E …` cell beside the AC id, and a cell naming an exception with
    # no `E ` that is NOT the row's last cell (the AC id follows it), in both forms.
    "seen-failing/test-named-in-table-row-ac-and-e-cell": False,
    "seen-failing/test-named-in-table-row-exception-cell-before-ac": False,
    "seen-failing/test-named-short-in-table-row-exception-cell-before-ac": False,
    # G11a, bug-685: the survivor scan reads what the range adds, not a changed summary whole
    # (the 35.0 merge, 98cc2bc7: a one-line `rel:` rewrite of an old summary brought its
    # resolved survivor rows in), and a survive word inside an anchor id is no survivor. The
    # control: a survivor row the range adds to a changed summary's mutation table still stops.
    "seen-failing/changed-summary-old-resolved-survivor": False,
    "seen-failing/added-line-survive-word-in-anchor-id": False,
    "seen-failing/changed-summary-added-survivor-row": True,
    # G11a, bug-469: fixed-is-reachable judges the rows the branch wrote. An agent's merge of
    # the dev tree's master (`origin/master`; the clone's own `master` ref is stale) brings a
    # row master fixed: passes. The lead's merge of a task branch that wrote a fixed row whose
    # sha is off the history stops; one whose sha is the branch's own fix (reachable once
    # merged) passes. A plain commit writing such a row: `sha-not-ancestor` above.
    "fixed-is-reachable/master-into-branch-stale-local-master": False,
    "fixed-is-reachable/branch-into-master-sha-off-history": True,
    "fixed-is-reachable/branch-into-master-sha-on-branch": False,
    # G11a, bug-700 (green-g11a's cases): a kind counts only from a summary the range adds or
    # from the lines it adds. A merge that rewrites one line of an old `kind: bug fix` summary
    # and adds a test it names nowhere stops; a changed summary whose ADDED line declares the
    # kind is the efficient path and passes.
    "seen-failing/changed-old-bug-fix-summary-new-test-unnamed": True,
    "seen-failing/changed-summary-added-kind-line": False,
    # G11a A1, bug-702 (green-g11a's case): a survive word joined to a name by `-` or `_` (a
    # test id, an anchor id) is part of the name: a mutation-table row naming RED's test id,
    # its mutant killed, records no survivor (green-g11a's own summary draft was stopped).
    "seen-failing/mutation-row-test-id-with-survive-word": False,
    # G11a A1, bsd-g11a B1: a row's error is read by its column (L314 (3)). The project's own
    # notes rows, copied with only the test renamed, pass: an E column with no `E ` prefix and
    # no class name (red-331.md:39, red-331b.md:38, red-354.md:61), and a mutation row whose
    # name cell carries `killed by …::test E …` or `` `test`: E `…` `` (green-342.md:108,
    # green-331.md:272, green-354.md:122).
    "seen-failing/real-red-331-e-column": False,
    "seen-failing/real-red-331b-e-lane-column": False,
    "seen-failing/real-red-354-e-column": False,
    "seen-failing/real-green-342-killed-by-in-name-cell": False,
    "seen-failing/real-green-331-e-in-name-cell": False,
    "seen-failing/real-green-354-e-in-name-cell": False,
    # G11a A1, bsd-g11a S1: the prose branch's non-E forms name no E line for the test.
    "seen-failing/prose-its-e-line-is-elsewhere": True,
    "seen-failing/prose-e-before-the-node": True,
    "seen-failing/table-row-not-an-xfail": True,
    "seen-failing/prose-not-renamed": True,
    # G11a A1, bsd-g11a S2: bare or emphasised `pass` names no error (red-331.md:54's row,
    # accepted by 33.1's merge), in an E column and after `E`.
    "seen-failing/real-red-331-e-column-emphasised-pass": True,
    "seen-failing/prose-e-bare-pass": True,
    "seen-failing/prose-e-emphasised-pass": True,
    # G11a A1, bsd-g11a B2: off the trunk no row is the branch's. RED into GREEN and GREEN into
    # RED after either side merged the dev tree's master (`origin/master`), and a clone whose
    # origin is another clone merging dev master through FETCH_HEAD, pass (S1-S3b) ...
    "fixed-is-reachable/red-into-green-after-green-merged-master": False,
    "fixed-is-reachable/green-into-red-after-green-merged-master": False,
    "fixed-is-reachable/red-into-green-after-red-merged-master": False,
    "fixed-is-reachable/green-into-red-after-red-merged-master": False,
    "fixed-is-reachable/clone-of-clone-merges-dev-master-through-fetch-head": False,
    # ... and the stops stay (S4 is `branch-into-master-sha-off-history`): a bad row in one
    # branch of the lead's octopus merge (S5), RED's bad row carried through GREEN into the
    # lead's merge (S6).
    "fixed-is-reachable/octopus-one-branch-sha-off-history": True,
    "fixed-is-reachable/red-through-green-sha-off-history": True,
    # G11a A2 (green-g11a's case, a gap in RED's): a renamed test named with its reason passes
    # in the form 33.1's merge message used (079865ea: "renamed: restated by A6 …"), so S1's
    # narrowing of `renamed` / `xfail` to a reason keeps the real form.
    "seen-failing/real-331-merge-renamed-with-reason": False,
    # G11a A3 (green-g11a, L611; bsd-g11a #confirm-b1): two more real E shapes pass. green-353's
    # mutation row gives the E inside its result cell after the log (`killed, `log`: `E …``),
    # and plan 24's RED notes give pytest-shaped text under `exact at base` (24.5, 24.6).
    "seen-failing/real-green-353-e-inside-result-cell": False,
    "seen-failing/real-red-24-5-exact-at-base": False,
    "seen-failing/real-red-24-6-exact-at-base": False,
    # ... a notes row that gives its E line by reference (`the same`, plan 24.6) stops: notes
    # copy each E line (L611) ...
    "seen-failing/real-red-24-6-e-by-reference": True,
    # ... and only a strict xfail exempts (bsd-g11a C-S1)
    "seen-failing/xfail-not-strict": True,
    "seen-failing/xfail-reason-only": True,
    "seen-failing/xfail-strict-true": False,
}
# G11a A1, bsd-g11a #open-0902: 0902-r1-B1's description plants, cells that name a failure but
# give no error, in a table with no E column, in the node-id and the short-name form: each stops.
_DESCRIPTIONS = {"fails-a-row": "the check fails a row with no E cell",
                 "asserts": "asserts the stop names the row",
                 "must-fail": "must fail",
                 "failing-state": "the failing state of AC-3",
                 "raises": "raises ValueError on a bad row"}
_AC7.update({f"seen-failing/description-{k}-{form}": True
             for k in _DESCRIPTIONS for form in ("node", "short")})
# States whose project keeps no such file (the builtin's no-file skip, GREEN's decision).
_NO_FILE = {"pop-in-commit/no-pop-in-project": "workflow/plan-of-plans.md",
            "registry-row/no-registry-in-project": "workflow/bug_registry.md",
            "open-findings/no-open-md-in-project": "workflow/bullshit/OPEN.md"}

# bug-685: an old summary on master before the branch, shaped as task-I1.c-first-denies.md's
# mutation table (`V5_RESULT` is the V5 row's result cell, `REL_ATTR` the `rel:` attribute the
# 35.0 merge rewrote from the 0.1 form to the 0.2 form).
_OLD_SUMMARY_REL = "workflow/implementation_summaries/task-old.md"
_OLD_SUMMARY = """# task-old {#root}

## Mutants {#mutants}

| mutant | sha | result |
|---|---|---|
| V5 no unmask inside double quotes | `0d55a19c` | V5_RESULT |
| W1 the fresh-dir branch removed | `be796646` | killed |

- 19 mutants were run: 16 killed, 3 survived.

## The survivors, killed {#fold2-survivors}

V5 was killed by red-old `c3a099bb`, re-applied on the fold's head.

rel: related-to -> [[task-old#mutants]] REL_ATTR
"""
_V5_SURVIVED = "**survived** (203 passed): no case"


def _old_summary(v5: str = "killed", rel_attr: str = '{rows: "L320"}') -> str:
    return _OLD_SUMMARY.replace("V5_RESULT", v5).replace("REL_ATTR", rel_attr)


# state -> (the old summary on master, the same file on the branch)
_OLD_SUMMARY_STATES = {
    "seen-failing/changed-summary-old-resolved-survivor": (
        _old_summary(_V5_SURVIVED), _old_summary(_V5_SURVIVED, "{row=L320}")),
    "seen-failing/added-line-survive-word-in-anchor-id": (
        _old_summary(), _old_summary().replace(
            "re-applied on the fold's head.\n",
            "re-applied on the fold's head.\n\nM3 and M5 are now killed by the fold-2 tests. "
            "{#fold2-survivors-body}\n")),
    "seen-failing/changed-summary-added-survivor-row": (
        _old_summary(), _old_summary().replace(
            "| `be796646` | killed |\n",
            "| `be796646` | killed |\n| the cap compared with < instead of <= | `abcdef12` | survived: no "
            "case |\n")),
}
# bug-700 (green-g11a): the old summary declares `kind: bug fix` on master; the branch rewrites
# its `rel:` attribute only, or adds a `kind: bug fix` line of its own to it.
_OLD_SUMMARY_STATES["seen-failing/changed-old-bug-fix-summary-new-test-unnamed"] = (
    "kind: bug fix\n\n" + _old_summary(),
    "kind: bug fix\n\n" + _old_summary(rel_attr="{row=L320}"))
_OLD_SUMMARY_STATES["seen-failing/changed-summary-added-kind-line"] = (
    _old_summary(), "kind: bug fix\n\n" + _old_summary())


# A shell line that sources a repo-relative file (`. ./scripts/x.sh`, `source scripts/x.sh`):
# checks run from the repository root (AC-6), so a script's shared helper is named that way.
_SOURCE_RE = re.compile(r"""^\s*(?:\.|source)\s+["']?(?:\./)?([^\s"';|&]+)["']?\s*(?:#.*)?$""")


def _sourced_files(text: str) -> "list[str]":
    """The repo-relative files a shell script sources, in order."""
    return [m.group(1) for ln in text.splitlines() if (m := _SOURCE_RE.match(ln))]


def _copy_repo_file(proj: Path, rel: str, seen: "set[str]") -> None:
    """This checkout's `rel` into the sandbox project, with every file it sources (bsd-0931
    0931-CF1: gmd-lint and units-compile share one sourced interpreter helper)."""
    f = REPO / rel
    if rel in seen or not f.is_file():
        return
    seen.add(rel)
    (proj / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(f, proj / rel)
    os.chmod(proj / rel, f.stat().st_mode)
    if f.suffix == ".sh":
        for s in _sourced_files(f.read_text(encoding="utf-8", errors="replace")):
            _copy_repo_file(proj, s, seen)


def _copy_local_check(proj: Path, uid: str) -> None:
    """This checkout's local check `uid` into the sandbox project, with every file of this
    checkout its `run:` names (a project script it calls) and every file those source."""
    src = REPO / ".claude" / "checks" / f"{uid}.md"
    assert src.is_file(), f"AC-7: this checkout has no local check {src.relative_to(REPO)}"
    dst = proj / ".claude" / "checks" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    fm, _ = iu.frontmatter(src)
    seen: "set[str]" = set()
    for tok in re.split(r"[\s'\"]+", str(fm["unit"].get("run") or "")):
        if tok and "/" in tok:
            _copy_repo_file(proj, tok[2:] if tok.startswith("./") else tok, seen)


def _base_files(status: str = "fixed", fix: str = "`aaaaaaa`", *,
                without: "str | None" = None) -> dict:
    files = {"pyproject.toml": _PYPROJECT.format(v="0.1.0"),
            "workflow/plan-of-plans.md": _POP.format(n=0),
            "workflow/bug_registry.md": _REGISTRY.format(status=status, fix=fix),
            "workflow/bullshit/OPEN.md": _OPEN,
            "workflow/plans/plan-x.md": _PLAN.format(s="drafting")}
    files.pop(without, None)
    return files


# ---- task 35.3: the POP and the findings ledger as views over records ----------------------

_GMD = REPO / "tools" / "gmd" / "gmd"
_VIEW_DOC = ('---\ngmd: "0.2"\nid: {id}\ntitle: "{t}"\ntags: [t]\n---\n\n# {t} {{#root}}\n\n'
             "{body}")
_POP_VIEW = ("## Queue {{#queue}}\n\nThe queue. {{#queue-lead}}\n\n"
             '<!-- gmd:view from={src} cols=@anchor,item,state head="#,item,state" '
             "sort=order,@anchor -->\n<!-- gmd:view-end -->\n")
# 35.3 D2's findings views, verbatim
_OPEN_VIEW = ('<!-- gmd:view from=findings/ where=!outcome cols=@title,report,severity,question,'
              'prior,reach,class,finding,consequence,owner,opened head="id,report,level,question,'
              'prior,reach,class,finding (one line),consequence,owner / next,opened" '
              "sort=opened,order,@anchor -->\n<!-- gmd:view-end -->\n")
_CLOSED_VIEW = ('<!-- gmd:view from=findings/ where=outcome cols=@title,report,severity,question,'
                'prior,reach,class,finding,outcome,evidence,closed head="id,report,level,'
                'question,prior,reach,class,finding (one line),outcome,evidence,closed" '
                "sort=closed,order,@anchor -->\n<!-- gmd:view-end -->\n")
_FINDING_REL = "workflow/bullshit/findings/x1-r1-b1.md"


def _record(doc_id: str, anchor: str, title: str, attrs, node_type: str) -> str:
    body = "".join(f"{k}: {v}\n" for k, v in attrs)
    return (f'---\ngmd: "0.2"\nid: {doc_id}\ntitle: "{title}"\ntags: [{node_type}]\n'
            f"metadata:\n  node_type: {node_type}\n---\n\n# {title} {{#{anchor}}}\n\n{body}")


def _row_record(rdir: str, anchor: str, state: str, order: int) -> str:
    return _record(f"{rdir}/{anchor}", anchor, f"Row {anchor}",
                   [("order", order), ("item", f"the {anchor} work"), ("state", state)],
                   "pop-row")


def _finding_record(question: "str | None") -> str:
    attrs = [("order", 10), ("report", "bsd-x1"), ("severity", "BULLSHIT"),
             ("question", question), ("prior", "none"), ("reach", "n/a"), ("class", "novel"),
             ("finding", "a defect"), ("consequence", "a consequence"), ("owner", "X1 fold"),
             ("opened", "2026-11-26")]
    return _record("bullshit/findings/x1-r1-b1", "x1-r1-b1", "x1-r1-B1",
                   [(k, v) for k, v in attrs if v is not None], "bsd-finding")


def _rendered(files: dict, docs: "tuple[str, ...]") -> dict:
    """`files` with each doc of `docs` rendered by `tools/gmd/gmd view render` in a scratch
    repo: a view is written by the toolkit, never by hand."""
    d = Path(tempfile.mkdtemp(prefix="t353-"))
    try:
        (d / ".git").mkdir()
        iu.write_files(d, files)
        r = subprocess.run(["bash", str(_GMD), "view", "render", *(str(d / x) for x in docs)],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, f"fixture: view render: {r.stdout}{r.stderr}"
        return {**files, **{x: (d / x).read_text(encoding="utf-8") for x in docs}}
    finally:
        shutil.rmtree(d)


def _pop_record_files(rdir: str = "pop/queue") -> dict:
    """The POP as a 0.2 view over `workflow/<rdir>/` (rows a and b), rendered."""
    files = {"workflow/plan-of-plans.md": _VIEW_DOC.format(
                 id="plan-of-plans", t="POP", body=_POP_VIEW.format(src=rdir + "/")),
             f"workflow/{rdir}/a.md": _row_record(rdir, "a", "open", 10),
             f"workflow/{rdir}/b.md": _row_record(rdir, "b", "open", 20)}
    return _rendered(files, ("workflow/plan-of-plans.md",))


def _findings_files(question: "str | None") -> dict:
    """OPEN.md and CLOSED.md as D2's views over one finding record, x1-r1-B1, rendered."""
    files = {"workflow/bullshit/OPEN.md": _VIEW_DOC.format(
                 id="bsd-open-findings", t="Open ch-bsd findings",
                 body="Every open finding. {#rules}\n\n" + _OPEN_VIEW),
             "workflow/bullshit/CLOSED.md": _VIEW_DOC.format(
                 id="bsd-closed-findings", t="Closed ch-bsd findings",
                 body="Every closed finding. {#purpose}\n\n" + _CLOSED_VIEW),
             _FINDING_REL: _finding_record(question)}
    return _rendered(files, ("workflow/bullshit/OPEN.md", "workflow/bullshit/CLOSED.md"))


def _copy_question_cell(proj: Path) -> None:
    """This checkout's local `question-cell` and what its run reaches: `scripts/bsd-tally.py`
    and the vendored toolkit the tally loads by path (35.3 D4)."""
    _copy_local_check(proj, "question-cell")
    (proj / "scripts").mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO / "scripts" / "bsd-tally.py", proj / "scripts" / "bsd-tally.py")
    shutil.copytree(REPO / "tools" / "gmd", proj / "tools" / "gmd")


_RECORD_STATES = {"pop-in-commit/plan-status-with-pop-record": "pop/queue",
                  "pop-in-commit/merge-with-pop-record": "pop/queue",
                  "pop-in-commit/pop-record-in-merge-commit-itself": "pop/queue",
                  "pop-in-commit/view-reads-another-dir": "rows",
                  "pop-in-commit/pop-record-archived-by-git-mv": "pop/queue",
                  "pop-in-commit/plan-status-with-unread-md": "pop/queue",
                  "pop-in-commit/record-merge-names-row-changed": "pop/queue",
                  "pop-in-commit/record-merge-names-row-unchanged": "pop/queue"}


def _merge(proj, env, files: dict, message: str, *, pop: bool = True):
    iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
    if pop:
        files = {**files, "workflow/plan-of-plans.md": _POP.format(n=9)}
    iu.write_files(proj, files)
    iu.git_ok(proj, "add", *files, env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "topic work", env=env)
    iu.git_ok(proj, "checkout", "-q", "master", env=env)
    iu.write_files(proj, {"trunk.txt": "t\n"})
    iu.git_ok(proj, "add", "trunk.txt", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "trunk work", env=env)
    return ["git", "merge", "--no-ff", "-m", message, "topic"]


def _commit(proj, env, files: dict, message: str):
    iu.write_files(proj, files)
    iu.git_ok(proj, "add", *files, env=env)
    return ["git", "commit", "-m", message]


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("cs", list(_AC7))
def test_builtin(cs):
    """AC-7 (D5). Through the generated hook, so through `rmx rules check`, in a sandbox
    repository built with real git, with the real package (its packaged checks) and, for its
    own states, this checkout's local `fixed-is-reachable`: each builtin's failing state stops the commit or
    merge naming the check; its passing state does not name it (M10, each condition dropped in
    turn). States: a plan's `metadata.status` changed, or a merge, without the POP; a message
    naming a `bug-NNN` the registry has no row for; a row newly reading `fixed` with a sha off
    the trunk's history; a release commit (the version line) that names no open BULLSHIT row
    with `ruled L<n>` / `not shipped`; a merge adding a test the message does not name with its
    E line (a table row may name it by its short name when the row or its section names the
    file: process-v2-texts). L314 item 3, GREEN's own branches: a POP staged in the merge commit
    itself passes; a project with no POP, no registry or no OPEN.md passes the check that reads
    it. The row reader: a row after a comment between registry rows is judged too. G11a: a
    table row whose only other cell is an AC id or a description names no error (bug-454); the
    survivor scan reads what the range adds to a changed summary, never an anchor id (bug-685);
    fixed-is-reachable judges the rows the branch wrote, through real merges both ways
    (bug-469). G11a A1 (bsd-g11a): a row's error is read by its column, so the project's own
    notes rows pass and description cells naming a failure stop (B1, #open-0902); the prose
    forms with no E line and a bare or emphasised `pass` stop (S1, S2); off the trunk no row
    is the branch's (B2: RED/GREEN merges after a master merge, a clone of a clone). bug-680
    (L599): a commit changing a packaged template with no VERSIONS row for its version, or its
    body with no bump, stops naming the template, version and `--append`; with its row it
    passes; a template already behind that the commit does not touch is not judged. bsd-680
    B2/M1: a row left unstaged fails (the commit is judged, not the work tree); a removed
    template, an `__init__.py` and a non-template `.md` pass; a merge is judged over its range;
    a commit dropping a template's row fails. Process v2
    retired handoff-ac, never-red and self-audit-section ([[#test_retired_checks_are_gone]]).
    HEAD: no hook, nothing is checked."""
    check_id, state = cs.split("/")
    fails = _AC7[cs]
    root, proj = iu.sandbox()
    if check_id in ("fixed-is-reachable", "template-versions"):
        _copy_local_check(proj, check_id)
    base = _base_files(without=_NO_FILE.get(cs))
    if check_id == "template-versions":
        base.update(_templates("1.0.0", "body one", rows=("1.0.0",),
                               behind=state == "template-unchanged"))
    if cs in _OLD_SUMMARY_STATES:
        base[_OLD_SUMMARY_REL] = _OLD_SUMMARY_STATES[cs][0]
    if cs in _RECORD_STATES:
        base.update(_pop_record_files(_RECORD_STATES[cs]))
    elif state.startswith("records-"):
        base.update(_findings_files("SA-1"))
    elif check_id == "question-cell":
        _copy_question_cell(proj)
        base.update(_findings_files("SA-1"))
    env = iu.checks_repo(root, proj, base)
    hook = iu.commit_msg_hook(proj)
    assert hook.is_file(), "D3: no generated commit-msg hook (the packaged checks are compiled)"
    if check_id == "pop-in-commit":
        plan = {"workflow/plans/plan-x.md": _PLAN.format(s="approved")}
        if state == "plan-status-without-pop":
            argv = _commit(proj, env, plan, "i1e: approve plan-x")
        elif state == "plan-status-with-pop":
            argv = _commit(proj, env, {**plan, "workflow/plan-of-plans.md": _POP.format(n=1)},
                           "i1e: approve plan-x")
        elif state == "pop-in-merge-commit-itself":
            # The lead's form: the branch leaves the POP alone; the POP row is staged in the
            # merge commit itself (`merge --no-commit`, edit, `commit`), so the range's files do
            # not hold it but the merge commit changes it against its first parent.
            _merge(proj, env, {"t.txt": "t\n"}, "unused", pop=False)
            iu.git_ok(proj, "merge", "--no-ff", "--no-commit", "topic", env=env)
            iu.write_files(proj, {"workflow/plan-of-plans.md": _POP.format(n=7)})
            iu.git_ok(proj, "add", "workflow/plan-of-plans.md", env=env)
            argv = ["git", "commit", "-m", "merge topic\n\n" + _SELF_AUDIT]
        elif state.startswith("merge-names-"):
            # L580 (3): the POP is a queue table; the branch changes row `a` only.
            iu.write_files(proj, {"workflow/plan-of-plans.md": _POP_TABLE.format(a="open")})
            iu.git_ok(proj, "add", "workflow/plan-of-plans.md", env=env)
            iu.git_ok(proj, "commit", "-q", "-m", "pop: the queue table", env=env)
            names = {"merge-names-row-unchanged": "POP row lc",
                     "merge-names-row-changed": "POP row a",
                     "merge-names-rows-one-unchanged": "POP rows a, lc",
                     "merge-names-row-and-prose": "POP rows a and the plans table"}[state]
            argv = _merge(proj, env, {"workflow/plan-of-plans.md": _POP_TABLE.format(a="merged")},
                          f"merge topic; {names}\n\n" + _SELF_AUDIT, pop=False)
        elif state in ("plan-status-with-pop-record", "view-reads-another-dir",
                       "plan-status-with-unread-md"):
            # 35.3 R3 / G1: the commit carries the plan and one file beside it, not the POP
            rdir = _RECORD_STATES[cs]
            beside = ({"workflow/notes.md": "# notes\n"} if state.endswith("unread-md")
                      else {f"workflow/{rdir}/a.md": _row_record(rdir, "a", "merged", 10)})
            argv = _commit(proj, env, {**plan, **beside}, "i1e: approve plan-x")
        elif state == "merge-with-pop-record":
            argv = _merge(proj, env, {"workflow/pop/queue/a.md": _row_record(
                "pop/queue", "a", "merged", 10)}, "merge topic\n\n" + _SELF_AUDIT, pop=False)
        elif state.startswith("record-merge-names-row-"):
            # 35.3 A2 (7): the branch edits one record only; the POP's region is not rendered
            row = "a" if state.endswith("-changed") else "b"
            argv = _merge(proj, env, {f"workflow/pop/queue/{row}.md": _row_record(
                "pop/queue", row, "merged", 10 if row == "a" else 20)},
                "merge topic; POP row a\n\n" + _SELF_AUDIT, pop=False)
        elif state in ("pop-record-in-merge-commit-itself", "pop-record-archived-by-git-mv"):
            # 35.3 R3: the record changes in the merge commit itself (the lead's form); in the
            # second, a finished row's record moves by `git mv` (Q306), so only a rename-blind
            # diff (`--no-renames`) shows the source path a view reads (mutant 16)
            _merge(proj, env, {"t.txt": "t\n"}, "unused", pop=False)
            iu.git_ok(proj, "merge", "--no-ff", "--no-commit", "topic", env=env)
            if state == "pop-record-in-merge-commit-itself":
                iu.write_files(proj, {"workflow/pop/queue/a.md": _row_record(
                    "pop/queue", "a", "merged", 10)})
                iu.git_ok(proj, "add", "workflow/pop/queue/a.md", env=env)
            else:
                (proj / "workflow" / "finished" / "pop" / "queue").mkdir(parents=True)
                iu.git_ok(proj, "mv", "workflow/pop/queue/b.md",
                          "workflow/finished/pop/queue/b.md", env=env)
            argv = ["git", "commit", "-m", "merge topic\n\n" + _SELF_AUDIT]
        else:   # merge-without-pop, no-pop-in-project
            argv = _merge(proj, env, {"t.txt": "t\n"}, "merge topic\n\n" + _SELF_AUDIT,
                          pop=False)
    elif check_id == "registry-row":
        bug = "bug-001" if state == "known-bug" else "bug-777"
        argv = _commit(proj, env, {"a.txt": "a\n"}, f"i1e: fix {bug}")
    elif check_id == "template-versions":
        bump = _templates("1.1.0", "body two", rows=("1.0.0",))
        bump_row = _templates("1.1.0", "body two", rows=("1.0.0", "1.1.0"))
        vrel = "src/refmatrix/templates/VERSIONS.json"
        if state == "row-unstaged":
            # the bump staged, its row only in the work tree: the commit holds no row
            iu.write_files(proj, bump_row)
            iu.git_ok(proj, "add", _TPL, env=env)
            argv = ["git", "commit", "-m", "i1e: a template bump"]
        elif state == "template-removed":
            iu.git_ok(proj, "rm", "-q", _TPL, env=env)
            argv = ["git", "commit", "-m", "i1e: a template removed"]
        elif state == "merge-unrelated-over-changed-trunk-rows":
            iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
            iu.write_files(proj, {"z.txt": "z\n"})
            iu.git_ok(proj, "add", "z.txt", env=env)
            iu.git_ok(proj, "commit", "-q", "--no-verify", "-m", "topic work", env=env)
            iu.git_ok(proj, "checkout", "-q", "master", env=env)
            # trunk X: the template bumped with its row; trunk Y: its body edited, no bump
            body_three = _templates("1.1.0", "body three", rows=("1.0.0", "1.1.0"))[_TPL]
            for files in (bump_row, {_TPL: body_three}):
                iu.write_files(proj, files)
                iu.git_ok(proj, "add", *files, env=env)
                iu.git_ok(proj, "commit", "-q", "--no-verify", "-m", "trunk work", env=env)
            argv = ["git", "merge", "--no-ff", "-m", "merge topic", "topic"]
        elif state.startswith("merge-"):
            # a branch (made before the guard: its own commit skips the hook) merged into
            # the trunk; the merge is judged over its range
            iu.git_ok(proj, "checkout", "-q", "-b", "topic", env=env)
            files = bump if state == "merge-bumped-without-row" else bump_row
            iu.write_files(proj, files)
            iu.git_ok(proj, "add", *files, env=env)
            iu.git_ok(proj, "commit", "-q", "--no-verify", "-m", "topic work", env=env)
            iu.git_ok(proj, "checkout", "-q", "master", env=env)
            iu.write_files(proj, {"trunk.txt": "t\n"})
            iu.git_ok(proj, "add", "trunk.txt", env=env)
            iu.git_ok(proj, "commit", "-q", "--no-verify", "-m", "trunk work", env=env)
            argv = ["git", "merge", "--no-ff", "-m", "merge topic", "topic"]
        else:
            files = {"bumped-without-row": bump,
                     "bumped-with-row": bump_row,
                     "body-edited-without-bump": _templates("1.0.0", "body two",
                                                            rows=("1.0.0",)),
                     "template-unchanged": {"a.txt": "a\n"},
                     "init-py-changed": {"src/refmatrix/templates/skills/__init__.py": "x = 1\n"},
                     "notes-md-changed": {"src/refmatrix/templates/notes.md": "# notes\n"},
                     "versions-row-dropped": {vrel: json.dumps(
                         {"schema": 1, "about": "probe", "files": {}}, indent=2) + "\n"},
                     }[state]
            argv = _commit(proj, env, files, "i1e: a template change")
    elif check_id == "fixed-is-reachable":
        iu.git_ok(proj, "checkout", "-q", "-b", "elsewhere", env=env)
        iu.write_files(proj, {"e.txt": "e\n"})
        iu.git_ok(proj, "add", "e.txt", env=env)
        iu.git_ok(proj, "commit", "-q", "-m", "unmerged work", env=env)
        off = iu.head(proj, env)
        iu.git_ok(proj, "checkout", "-q", "master", env=env)
        reg = _REGISTRY_SPLIT if state.endswith("after-a-comment") else _REGISTRY
        iu.write_files(proj, {"workflow/bug_registry.md": reg.format(
            status="open", fix="none yet")})
        iu.git_ok(proj, "add", "workflow/bug_registry.md", env=env)
        iu.git_ok(proj, "commit", "-q", "-m", "registry: bug-001 open", env=env)
        def fixed_row(s: str) -> dict:
            return {"workflow/bug_registry.md": reg.format(status=f"fixed `{s[:8]}`",
                                                           fix=f"`{s[:8]}`")}

        def fixture_commit(files: dict, msg: str) -> str:
            iu.write_files(proj, files)
            iu.git_ok(proj, "add", *files, env=env)
            iu.git_ok(proj, "commit", "-q", "-m", msg, env=env)      # hooks off
            return iu.head(proj, env)

        if state == "master-into-branch-stale-local-master":
            # bug-469, the clone layout: the dev tree's master (`origin/master` here) gained a
            # fix and the row recording it; the clone's own `master` ref never moved.
            iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
            fixture_commit({"t.txt": "t\n"}, "task work")
            iu.git_ok(proj, "checkout", "-q", "--detach", "master", env=env)
            fix = fixture_commit({"fix.txt": "fix\n"}, "the fix, on the dev tree's master")
            fixture_commit(fixed_row(fix), "registry: bug-001 fixed")
            iu.git_ok(proj, "update-ref", "refs/remotes/origin/master", "HEAD", env=env)
            iu.git_ok(proj, "checkout", "-q", "task-x", env=env)
            argv = ["git", "merge", "--no-ff", "-m",
                    "Merge origin/master into task-x\n\n" + _SELF_AUDIT, "origin/master"]
        elif state.startswith("branch-into-master-"):
            # bug-469, the lead's merge: the task branch wrote the fixed row (and its POP row);
            # off-history names `elsewhere`'s unmerged commit, on-branch the branch's own fix.
            iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
            sha = (fixture_commit({"fix.txt": "fix\n"}, "the fix")
                   if state.endswith("sha-on-branch") else off)
            fixture_commit({**fixed_row(sha), "workflow/plan-of-plans.md": _POP.format(n=9)},
                           "registry: bug-001 fixed")
            iu.git_ok(proj, "checkout", "-q", "master", env=env)
            fixture_commit({"trunk.txt": "t\n"}, "trunk work")
            argv = ["git", "merge", "--no-ff", "-m", "merge task-x\n\n" + _SELF_AUDIT, "task-x"]
        elif "-merged-master" in state:
            # bsd-g11a B2 (S3, S3b): RED's branch, GREEN's branch off it; the dev tree's master
            # (`origin/master`; the clone's `master` stale) fixes bug-001; one side merges it,
            # the other works on; then one side merges the other, off the trunk.
            into, other = state.split("-after-")[0].split("-into-")[::-1]
            merged = "green" if "after-green-" in state else "red"
            iu.git_ok(proj, "checkout", "-q", "-b", "red", env=env)
            fixture_commit({"r1.txt": "red\n"}, "RED's tests")
            iu.git_ok(proj, "checkout", "-q", "-b", "green", env=env)
            fixture_commit({"g1.txt": "green\n"}, "GREEN's fix")
            iu.git_ok(proj, "checkout", "-q", "--detach", "master", env=env)
            fix = fixture_commit({"fix.txt": "fix\n"}, "the fix, on the dev tree's master")
            fixture_commit(fixed_row(fix), "registry: bug-001 fixed")
            iu.git_ok(proj, "update-ref", "refs/remotes/origin/master", "HEAD", env=env)
            iu.git_ok(proj, "checkout", "-q", merged, env=env)
            iu.git_ok(proj, "merge", "--no-ff", "-q", "-m", f"Merge origin/master into {merged}",
                      "origin/master", env=env)
            iu.git_ok(proj, "checkout", "-q", "red" if merged == "green" else "green", env=env)
            fixture_commit({"more.txt": "more\n"}, "more work")
            iu.git_ok(proj, "checkout", "-q", into, env=env)
            argv = ["git", "merge", "--no-ff", "-m",
                    f"Merge {other} into {into}\n\n" + _SELF_AUDIT, other]
        elif state == "clone-of-clone-merges-dev-master-through-fetch-head":
            # bsd-g11a B2 (S2): this clone's origin is another clone, whose master is as stale
            # as this one's; dev master's fix and row arrive only through FETCH_HEAD.
            iu.git_ok(proj, "update-ref", "refs/remotes/origin/master", "master", env=env)
            iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
            fixture_commit({"t.txt": "t\n"}, "task work")
            dev = Path(tempfile.mkdtemp(prefix="dev", dir=str(proj.parent)))
            iu.git_ok(proj, "clone", "-q", str(proj), str(dev / "d"), env=env)
            dev = dev / "d"
            iu.git_ok(dev, "checkout", "-q", "master", env=env)
            iu.write_files(dev, {"fix.txt": "fix\n"})
            iu.git_ok(dev, "add", "fix.txt", env=env)
            iu.git_ok(dev, "commit", "-q", "-m", "the fix, on dev master", env=env)
            fix = iu.head(dev, env)
            iu.write_files(dev, fixed_row(fix))
            iu.git_ok(dev, "add", "workflow/bug_registry.md", env=env)
            iu.git_ok(dev, "commit", "-q", "-m", "registry: bug-001 fixed", env=env)
            iu.git_ok(proj, "fetch", "-q", str(dev), "master", env=env)
            argv = ["git", "merge", "--no-ff", "-m",
                    "Merge dev master into task-x\n\n" + _SELF_AUDIT, "FETCH_HEAD"]
        elif state == "octopus-one-branch-sha-off-history":
            # bsd-g11a B2 (S5): the lead merges two branches at once; task-y wrote the bad row
            iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
            fixture_commit({"t.txt": "t\n"}, "task-x work")
            iu.git_ok(proj, "checkout", "-q", "-b", "task-y", "master", env=env)
            fixture_commit({**fixed_row(off), "workflow/plan-of-plans.md": _POP.format(n=9)},
                           "registry: bug-001 fixed")
            iu.git_ok(proj, "checkout", "-q", "master", env=env)
            fixture_commit({"trunk.txt": "t\n"}, "trunk work")
            argv = ["git", "merge", "--no-ff", "-m", "merge task-x and task-y\n\n" + _SELF_AUDIT,
                    "task-x", "task-y"]
        elif state == "red-through-green-sha-off-history":
            # bsd-g11a B2 (S6): RED writes the bad row after GREEN branched; GREEN merges RED;
            # the lead merges GREEN
            iu.git_ok(proj, "checkout", "-q", "-b", "red", env=env)
            fixture_commit({"r1.txt": "red\n"}, "RED's tests")
            iu.git_ok(proj, "checkout", "-q", "-b", "green", env=env)
            fixture_commit({"g1.txt": "green\n"}, "GREEN's fix")
            iu.git_ok(proj, "checkout", "-q", "red", env=env)
            fixture_commit(fixed_row(off), "registry: bug-001 fixed")
            iu.git_ok(proj, "checkout", "-q", "green", env=env)
            iu.git_ok(proj, "merge", "--no-ff", "-q", "-m", "Merge red into green", "red",
                      env=env)
            fixture_commit({"workflow/plan-of-plans.md": _POP.format(n=9)}, "POP row")
            iu.git_ok(proj, "checkout", "-q", "master", env=env)
            fixture_commit({"trunk.txt": "t\n"}, "trunk work")
            argv = ["git", "merge", "--no-ff", "-m", "merge green\n\n" + _SELF_AUDIT, "green"]
        else:
            sha = off if state.startswith("sha-not-ancestor") else iu.head(proj, env)
            if state == "sha-ancestor-on-task-branch":
                iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
            argv = _commit(proj, env, fixed_row(sha), "registry: bug-001 fixed")
    elif check_id == "open-findings":
        msg = "release 0.2.0" + ("\n\nx1-r1-B1 ruled L12"
                                 if state.endswith("release-rules-the-row") else "")
        argv = _commit(proj, env, {"pyproject.toml": _PYPROJECT.format(v="0.2.0"),
                                   "workflow/plan-of-plans.md": _POP.format(n=2)}, msg)
    elif check_id == "question-cell":
        # 35.3 R4: the record loses its question; OPEN.md is re-rendered in the working tree
        # (as the recipe does) but only the record is staged
        iu.write_files(proj, {_FINDING_REL: _finding_record(None)})
        r = subprocess.run(["bash", str(_GMD), "view", "render",
                            str(proj / "workflow" / "bullshit" / "OPEN.md")],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, f"fixture: view render: {r.stdout}{r.stderr}"
        iu.git_ok(proj, "add", _FINDING_REL, env=env)
        argv = ["git", "commit", "-m", "bsd: x1-r1-B1's question"]
    elif check_id == "seen-failing":
        named = {"test-not-named": "",
                 "test-named": _NAMED,
                 "test-named-in-table-row": (
                     "| test | E line |\n|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | E AssertionError: alpha missing |\n"),
                 "test-named-in-table-row-plain-error-cell": (
                     "| test | AC | E line |\n|---|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | AC-1 | AssertionError: alpha missing |\n"),
                 "test-named-in-table-row-shorthand": (
                     "| test | AC | E line |\n|---|---|---|\n"
                     "| \u2026::test_alpha_one | AC-1 | AssertionError: alpha missing |\n"),
                 "test-named-e-none": "- tests/test_alpha.py::test_alpha_one E none\n",
                 "test-named-in-table-row-e-dash": (
                     "| test | AC | E line |\n|---|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | AC-1 | - |\n"),
                 # a real mutant line: the fixture's first commit stands for the mutant commit,
                 # and the branch adds its log under workflow/review-output/
                 "test-named-e-none-with-mutant-and-log": (
                     "- tests/test_alpha.py::test_alpha_one E none at base; it fails on mutant "
                     f"`{iu.head(proj, env)[:10]}` (`alpha-mut1.log`)\n"),
                 # 89078c41's line, the one that made bsd-0900 B3 a finding
                 "test-named-e-none-colon-prose": (
                     "- tests/test_alpha.py::test_alpha_one E none: a transition guard (bug-193), "
                     "passes at the base by design; it fails when the caps differ\n"),
                 "test-named-e-none-period-prose": (
                     "- tests/test_alpha.py::test_alpha_one E none. passes by design\n"),
                 "test-named-e-na-dash-prose": (
                     "- tests/test_alpha.py::test_alpha_one E n/a - a guard\n"),
                 "test-named-e-none-fake-mutant": (
                     "- tests/test_alpha.py::test_alpha_one E none; not a mutant run; deadbeef; "
                     "see verify.log\n"),
                 "test-named-short-in-table-row-file-in-row": (
                     "| file | test | E line |\n|---|---|---|\n"
                     "| tests/test_alpha.py | test_alpha_one | E AssertionError: alpha missing |\n"),
                 "test-named-short-in-table-row-file-in-section": (
                     "## Seen failing: tests/test_alpha.py\n\n| test | E line |\n|---|---|\n"
                     "| test_alpha_one | AssertionError: alpha missing |\n\n## Next\n"),
                 "test-named-short-in-table-row-file-elsewhere": (
                     "## Files\n\ntests/test_alpha.py is added.\n\n## Seen failing\n\n"
                     "| test | E line |\n|---|---|\n"
                     "| test_alpha_one | AssertionError: alpha missing |\n"),
                 "test-named-short-in-table-row-e-dash": (
                     "| file | test | E line |\n|---|---|---|\n"
                     "| tests/test_alpha.py | test_alpha_one | - |\n"),
                 # L413-L415: the declared kind, and no test named at all
                 "kind-bug-fix-no-e-line": "kind: bug fix\n",
                 "kind-change-no-e-line": "- **kind:** change\n",
                 "kind-feature-no-e-line": "kind: feature\n",
                 "kind-bug-fix-group-no-e-line": "kind: bug-fix group\n",
                 "kind-bug-fix-and-feature-no-e-line": "kind: bug fix\nkind: feature\n",
                 # bug-574: 24.6's merge-notes line (b4d40212), the case to catch
                 "mutant-survived-24-6-line": "kind: bug fix\n" + _M7_LINE,
                 "mutant-survived-in-summary-file": "kind: bug fix\n",
                 "mutant-survived-with-feature-test-named": _NAMED + _M7_LINE,
                 "mutant-survived-killed-by-test-with-e-line": (
                     "kind: bug fix\n- M7, the overflow line past its cap, survived the old "
                     "tests; killed by tests/test_alpha.py::test_alpha_one E AssertionError: "
                     "overflow line over 512 B\n"),
                 "mutant-survived-killed-by-table-row": (
                     "kind: bug fix\n| mutant | result | killer | E line |\n|---|---|---|---|\n"
                     "| M7 | survived the old tests | killed by tests/test_alpha.py::test_alpha_one "
                     "| E AssertionError: overflow line over 512 B |\n"),
                 "mutant-survived-killed-by-test-that-does-not-exist": (
                     "kind: bug fix\n- M7 survived; killed by tests/test_nope.py::test_nope "
                     "E AssertionError: overflow\n"),
                 "mutant-survived-killed-by-test-e-none": (
                     "kind: bug fix\n- M7 survived; killed by tests/test_alpha.py::test_alpha_one "
                     "E none\n"),
                 # a survivor word with no mutant beside it is no survivor claim
                 "mutant-survived-without-a-mutant-id": (
                     "kind: bug fix\n- the old fixture survived the refactor\n"),
                 "no-mutant-survived": (
                     "kind: bug fix\n- every planted mutant failed a test; no mutant survived, "
                     "0 survivors\n"),
                 "mutant-prose-names-no-mutant": (
                     "kind: bug fix\n- Effect: the summary is scanned twice, and a surviving "
                     "mutant that it records is reported twice.\n"),
                 "mutation-table-row-without-an-id": (
                     "kind: bug fix\n| mutation | result |\n|---|---|\n"
                     "| the cap compared with < instead of <= | survived the old tests |\n"),
                 # G11a, bug-454: the row's only other cell is an AC id or a description
                 "test-named-short-in-table-row-ac-cell": (
                     "## Seen failing: tests/test_alpha.py\n\n| test | AC |\n|---|---|\n"
                     "| test_alpha_one | AC-3 |\n\n## Next\n"),
                 "test-named-in-table-row-ac-cell": (
                     "| test | AC |\n|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | AC-3 |\n"),
                 "test-named-in-table-row-description-cell": (
                     "| test | what it checks |\n|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | the parser refuses a bad row |\n"),
                 "test-named-short-in-table-row-description-cell": (
                     "## Seen failing: tests/test_alpha.py\n\n| test | what it checks |\n"
                     "|---|---|\n| test_alpha_one | the parser refuses a bad row |\n\n## Next\n"),
                 "test-named-in-table-row-ac-and-e-cell": (
                     "| test | AC | E line |\n|---|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | AC-3 | E AssertionError: alpha "
                     "missing |\n"),
                 "test-named-in-table-row-exception-cell-before-ac": (
                     "| test | E line | AC |\n|---|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | ValueError: bad row | AC-3 |\n"),
                 "test-named-short-in-table-row-exception-cell-before-ac": (
                     "## Seen failing: tests/test_alpha.py\n\n| test | E line | AC |\n"
                     "|---|---|---|\n| test_alpha_one | ValueError: bad row | AC-3 |\n\n"
                     "## Next\n"),
                 # G11a, bug-685: the change is in the old summary (`_OLD_SUMMARY_STATES`)
                 "changed-summary-old-resolved-survivor": "kind: change\n",
                 "added-line-survive-word-in-anchor-id": "kind: change\n",
                 "changed-summary-added-survivor-row": "kind: change\n",
                 # G11a, bug-700 (green-g11a): the kind is in the old summary, not the message
                 "changed-old-bug-fix-summary-new-test-unnamed": "",
                 "changed-summary-added-kind-line": "",
                 # G11a A1, bug-702 (green-g11a): the draft's m4 row
                 "mutation-row-test-id-with-survive-word": (
                     "kind: bug fix\n| mutant | sha | killing test | result |\n|---|---|---|---|\n"
                     "| m4 | `7105e2bc` | `test_builtin[seen-failing/changed-summary-added-"
                     "survivor-row]` | killed |\n"),
                 # G11a A1, bsd-g11a B1: real notes rows, verbatim but for the test's name and
                 # file (`test_alpha_one`, `tests/test_alpha.py`)
                 "real-red-331-e-column": (
                     "| # | test (file) | case | E at the RED sha (log) |\n|---|---|---|---|\n"
                     "| R1 | `test_alpha_one` (`tests/test_alpha.py`) | ingest | `ingest: facts.log "
                     "grew by 306 bytes on an unchanged re-ingest; all: [..., 'entities slots 28 "
                     "-> 29', 'seq_entities_id 34 -> 35']` (f7dcee9a) |\n"),
                 "real-red-331b-e-lane-column": (
                     "| case | test (file) [params] | E (lane `red-331b-7373d2d1`) |\n|---|---|---|\n"
                     "| B1 | `test_alpha_one` (`tests/test_alpha.py`) [gmd-citer, plain-citer] x "
                     "[first rmx-sync, first rmx-ingest] | first-ingest legs: `the rmx sync of "
                     "the edited citer left 0 related-to(adr/0001) link(s) and 0 evidence row(s), "
                     "not (1, 1) (its ADR cross-ref was unlinked)`; first-sync legs: `after the "
                     "first rmx-sync the citer ... has 0 related-to(adr/0001) link(s) and 0 "
                     "evidence row(s)` (sync's builder finds no GMD ADR at all) |\n"),
                 "real-red-354-e-column": (
                     "| row | test (`tests/test_alpha.py`) | cases | E at the RED sha |\n"
                     "|---|---|---|---|\n"
                     "| R4 | `test_alpha_one` | tree, home, neither | `No such command 'section'` "
                     "|\n"),
                 "real-green-342-killed-by-in-name-cell": (
                     "| # | mutant | sha | killing test | log | result |\n|---|---|---|---|---|---|\n"
                     "| M5 | `amended_by` attached to rows and entries, not printed | `68ede382` | "
                     "R3; since A1, bug-706's `[json]` case | `green-342-m5`, `green-342-m5-files` "
                     "(both files whole: 89 passed) | passed R3 at `68ede382`; **not equivalent** "
                     "(bsd-342 S6, [[#a1]]): killed by tests/test_alpha.py::test_alpha_one E "
                     "AssertionError: amended_by printed: ['b325_amend_note'] (the `[json]` case, "
                     "red-342 A2, on `fa7cd1fe`) |\n"),
                 "real-green-331-e-in-name-cell": (
                     "## Mutants (tests/test_alpha.py)\n\n"
                     "| id | mutation | killing test: failed cases |\n|---|---|---|\n"
                     "| u1 | `purge_path` logs `untrack` unconditionally (the code at `0bf2d179`; "
                     "commit `274b1a8b`) | `test_alpha_one`: E `a sync of an untracked "
                     "unsupported file logged [('untrack', .../notes/scratch.xyz), ...]` (its "
                     "seen-failing run) |\n\n## Next\n"),
                 "real-green-354-e-in-name-cell": (
                     "## Mutation table (tests/test_alpha.py)\n\n"
                     "| mutant | change in `gmd_section.py` | sha | killed by | log |\n"
                     "|---|---|---|---|---|\n"
                     "| keys | the toolkit key check off | `2f634578` | `test_alpha_one[missing-key]`"
                     ": E `missing-key: exit 0` | `green-354-mut-keys` |\n\n## Next\n"),
                 # bsd-g11a S1: the forms `q1.log` passed at base and at head
                 "prose-its-e-line-is-elsewhere": (
                     "- tests/test_alpha.py::test_alpha_one: its E line is in #cases\n"),
                 "prose-e-before-the-node": (
                     "- E lines: see tests/test_alpha.py::test_alpha_one and AC-3\n"),
                 "table-row-not-an-xfail": (
                     "| test | AC | note |\n|---|---|---|\n"
                     "| tests/test_alpha.py::test_alpha_one | AC-3 | not an xfail |\n"),
                 "prose-not-renamed": "- tests/test_alpha.py::test_alpha_one (AC-3, not renamed)\n",
                 # bsd-g11a S2: red-331.md:54 (33.1's merge accepted it), and `pass` after `E`
                 "real-red-331-e-column-emphasised-pass": (
                     "| # | test (file) | case | E at the RED sha (log) |\n|---|---|---|---|\n"
                     "| R5 | `test_alpha_one` (`tests/test_alpha.py`) | after-unchanged-reingest, "
                     "after-edits, compact-log-then-edit | *pass* at 825664a2 (guards) |\n"),
                 "prose-e-bare-pass": (
                     "- tests/test_alpha.py::test_alpha_one E pass at 825664a2 (guards)\n"),
                 "prose-e-emphasised-pass": (
                     "- tests/test_alpha.py::test_alpha_one E *pass* at 825664a2 (guards)\n"),
                 # G11a A3 (green-g11a): real rows, verbatim but for the test's name and file
                 "real-green-353-e-inside-result-cell": (
                     "| # | mutation | killing test | result |\n|---|---|---|---|\n"
                     "| 1 | `_covered`: any `workflow/*.md` counts as the POP | "
                     "`test_alpha.py::test_alpha_one` (G1) | killed, `g353-mut-1`: `E "
                     "AssertionError: M10: pop-in-commit/plan-status-with-unread-md was let "
                     "through (exit 0)` |\n"),
                 "real-red-24-5-exact-at-base": (
                     "| # | node | predicted | exact at base |\n|---|---|---|---|\n"
                     "| 42 | `tests/test_alpha.py::test_alpha_one` | `KeyError: 'types'` | "
                     "`KeyError: 'types'` |\n"),
                 "real-red-24-6-exact-at-base": (
                     "## tests/test_alpha.py\n\n| # | node | predicted | exact at base |\n"
                     "|---|---|---|---|\n"
                     "| 36 | `::test_alpha_one` | `AssertionError: stm.call_log_get: 0 callers in "
                     "src/, expected 1` | `AssertionError: stm.call_log_get: 0 callers in src/, "
                     "expected 1: []` |\n\n## Next\n"),
                 "real-red-24-6-e-by-reference": (
                     "## tests/test_alpha.py\n\n| # | node | predicted | exact at base |\n"
                     "|---|---|---|---|\n"
                     "| 34 | `::test_alpha_one` | the same | the same |\n\n## Next\n"),
                 "xfail-not-strict": (
                     "- tests/test_alpha.py::test_alpha_one xfail(strict=False, "
                     "reason=\"bug-001\")\n"),
                 "xfail-reason-only": (
                     "- tests/test_alpha.py::test_alpha_one xfail(reason=\"bug-001\")\n"),
                 "xfail-strict-true": (
                     "- tests/test_alpha.py::test_alpha_one xfail(strict=True, reason=\"bug-001\")\n"),
                 # G11a A2 (green-g11a): 079865ea's message line, the test renamed
                 "real-331-merge-renamed-with-reason": (
                     "tests/test_alpha.py::test_alpha_one renamed: restated by A6 (bug-669) into "
                     "the cases [in-the-walk, in-the-markdown-batch] through flush_queue\n"),
                 }.get(state)
        if named is None:
            # bsd-g11a #open-0902: a description cell in a table with no E column
            m = re.fullmatch(r"description-(.+)-(node|short)", state)
            assert m, f"no notes text for {cs}"
            desc = _DESCRIPTIONS[m.group(1)]
            named = (f"| test | what it checks |\n|---|---|\n"
                     f"| tests/test_alpha.py::test_alpha_one | {desc} |\n"
                     if m.group(2) == "node" else
                     f"## Seen failing: tests/test_alpha.py\n\n| test | what it checks |\n"
                     f"|---|---|\n| test_alpha_one | {desc} |\n\n## Next\n")
        files = {"tests/test_alpha.py": _TEST_FILE}
        if cs in _OLD_SUMMARY_STATES:
            files[_OLD_SUMMARY_REL] = _OLD_SUMMARY_STATES[cs][1]
        if state == "mutant-survived-in-summary-file":
            files["workflow/implementation_summaries/fix-x-notes.md"] = _M7_LINE
        if state == "test-named-e-none-with-mutant-and-log":
            files["workflow/review-output/alpha-mut1.log"] = "E AssertionError: alpha missing\n"
        argv = _merge(proj, env, files, "merge topic\n\n" + named + "\n" + _SELF_AUDIT)
    before = iu.head(proj, env)
    rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung ({secs:.0f}s):\n{out[-1500:]}"
    hit = _failed_lines(out, check_id)
    if fails:
        assert rc != 0, f"M10: {cs} was let through (exit 0):\n{out[-2000:]}"
        assert iu.head(proj, env) == before, "stopped, but HEAD moved"
        assert hit, f"{cs}: the stop does not name {check_id}:\n{out[-2000:]}"
        if state == "mutant-survived-in-summary-file":
            # bug-637: the added summary is read once, so its survivor is reported once
            n = out.count("a surviving mutant is recorded")
            assert n == 1, f"bug-637: the survivor is reported {n} times:\n{out[-2000:]}"
        if check_id == "template-versions":
            # the template, its version and the command that appends the row are named
            want = {"body-edited-without-bump":
                    f"{_TPL}: its body changed with no version bump (still 1.0.0",
                    "versions-row-dropped": f"{_TPL}: version 1.0.0 has no row"}.get(
                        state, f"{_TPL}: version 1.1.0 has no row")
            assert want in out and "scripts/template-versions.py --append" in out, out[-2000:]
        if state == "changed-summary-added-survivor-row":
            # bug-685's control: the stop names the row the range added (read in its table)
            assert "the cap compared with <" in out, (
                f"{cs}: the added survivor row is not named:\n{out[-2000:]}")
        if state.startswith("merge-names-"):
            # L580 (3): stopped for the named row (lc), not for the file or for row a
            assert "names POP row lc" in out and "names POP row a," not in out, out[-2000:]
        if state == "record-merge-names-row-unchanged":
            # 35.3 A2 (7): stopped for the named row, whose record did not change
            assert "names POP row a" in out, f"{cs}: not stopped for row a:\n{out[-2000:]}"
        if check_id == "question-cell":
            # 35.3 R4: the tally reads the record, so its stop names it (mutant 4 names OPEN.md)
            assert "findings/x1-r1-b1.md" in out, (
                f"{cs}: the stop does not name the record:\n{out[-2000:]}")
    else:
        assert not hit, f"{cs}: {check_id} failed on its passing state:\n{out[-2000:]}"


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["master-into-branch", "branch-into-master",
                                  "master-into-branch-fixed-by-master",
                                  "fixed-in-merge-commit-off-history"])
def test_merge_being_made(case):
    """Trigger one (the generated commit-msg hook, `rmx rules check --on auto`) on a merge
    being made.

    bug-636 (perf-cc F5): a merge of master into a task branch is demoted to the commit checks,
    as the PostToolUse leg demotes it (one context builder, `checks.check_context`): a local
    merge check does not run there (`master-into-branch`), and does on a merge into master
    (`branch-into-master`). 9fd47627: trigger one judged the branch's merge as a trunk merge.

    bug-630: master records a row fixed, and the task branch merges master: the merged row
    equals master's, so it is not newly fixed and fixed-is-reachable passes
    (`master-into-branch-fixed-by-master`; 9fd47627: "newly read fixed in a commit that is not
    on master"). A row fixed in the merge commit itself differs from every parent and is still
    judged: a sha off the history fails it (`fixed-in-merge-commit-off-history`, 3aca3122's
    shape)."""
    root, proj = iu.sandbox()
    _copy_local_check(proj, "fixed-is-reachable")
    iu.install_check(proj, "i636-merge", "merge", "exit 1", "I636: a merge check.")
    env = iu.checks_repo(root, proj, _base_files(status="open", fix="none yet"))
    base = iu.head(proj, env)
    iu.git_ok(proj, "checkout", "-q", "-b", "task-x", env=env)
    iu.write_files(proj, {"t.txt": "t\n"})
    iu.git_ok(proj, "add", "t.txt", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "task work", env=env)
    iu.git_ok(proj, "checkout", "-q", "master", env=env)
    master_files = {"m.txt": "m\n", "workflow/plan-of-plans.md": _POP.format(n=4)}
    if case == "master-into-branch-fixed-by-master":
        master_files["workflow/bug_registry.md"] = _REGISTRY.format(
            status=f"fixed `{base[:8]}`", fix=f"`{base[:8]}`")
    iu.write_files(proj, master_files)
    iu.git_ok(proj, "add", *master_files, env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "trunk work", env=env)      # hooks off
    into, other = (("task-x", "master") if case.startswith("master-into-branch")
                   else ("master", "task-x"))
    iu.git_ok(proj, "checkout", "-q", into, env=env)
    iu.git_ok(proj, "merge", "--no-ff", "--no-commit", other, env=env)
    if case == "fixed-in-merge-commit-off-history":
        iu.write_files(proj, {"workflow/bug_registry.md": _REGISTRY.format(
            status="fixed `deadbee0`", fix="`deadbee0`"),
            "workflow/plan-of-plans.md": _POP.format(n=8)})
        iu.git_ok(proj, "add", "workflow/bug_registry.md", "workflow/plan-of-plans.md", env=env)
    rc, out, _ = iu.run_bounded(["git", "commit", "-m", f"merge {other}\n\n" + _SELF_AUDIT],
                                cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung:\n{out[-1500:]}"
    merge_hit = _failed_lines(out, "i636-merge")
    fixed_hit = _failed_lines(out, "fixed-is-reachable")
    if case == "branch-into-master":
        assert merge_hit, f"bug-636: a merge into master ran no merge check:\n{out[-2000:]}"
    elif case == "fixed-in-merge-commit-off-history":
        assert fixed_hit, (f"bug-630: a row fixed in the merge commit itself was not judged:\n"
                           f"{out[-2000:]}")
    else:
        assert not merge_hit, (f"bug-636: master merged into a task branch ran a merge check:\n"
                               f"{out[-2000:]}")
        assert not fixed_hit, (f"bug-630: master's fixed row was judged as the merge's own:\n"
                               f"{out[-2000:]}")
        assert rc == 0, f"the merge into the task branch was stopped:\n{out[-2000:]}"


def test_rules_check_seconds_and_head(no_check_pp):
    """bug-631 F6: each check's `seconds` is its own run, not the time until the wait in start
    order reached it: a 0-second check started after a 1-second one reads well under 1 s (one
    real second; no production bound is waited out). bug-640: `rmx rules check --on auto
    --head` judges the commit HEAD names, already made (the command the leg names when its
    budget left a check not judged): its failing check is reported, exit 1, and the passing
    one is listed with its seconds. 9fd47627: the fast check read the slow one's end; no
    `--head` option (usage error, exit 2)."""
    root, proj = iu.sandbox()
    iu.install_check(proj, "a631-slow", "commit", "sleep 1", "A631 slow.")
    iu.install_check(proj, "b631-fast", "commit", "exit 1", "B631 fast and failing.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, git_hooks=False, PYTHONPATH=no_check_pp)
    iu.write_files(proj, {"a.txt": "a2\n"})
    iu.git_ok(proj, "commit", "-q", "-am", "x", env=env)
    r = iu.rmx(root, "rules", "check", "--on", "auto", "--head", "--json",
               PYTHONPATH=no_check_pp)
    assert r.returncode == 1, (r.returncode, iu.out_of(r)[-1500:])
    res = json.loads(r.stdout)
    assert res["event"] == "commit" and [f["id"] for f in res["failed"]] == ["b631-fast"], res
    secs = res["seconds"]
    assert secs["a631-slow"] >= 0.9, f"F6: the slow check's own seconds: {secs}"
    assert secs["b631-fast"] < 0.5, f"F6: the fast check read the slow one's end: {secs}"


@pytest.mark.repo_guard("code")
def test_pop_in_commit_head_reads_a_record_moved_by_git_mv():
    """Task 35.3 D4 (GREEN's test, a gap in RED's: R3 judges the commit being made through the
    hook, and only that path's `--cached` diff). `rmx rules check --head`, the PostToolUse leg's
    command, judges a merge commit already made whose own change moves a POP record by `git mv`
    (Q306): its first-parent diff is rename-blind (`--no-renames`), so it lists the source path
    the POP's view reads and pop-in-commit passes. Mutant 16h (that diff with rename detection
    on: only the destination shows, which no view reads)."""
    root, proj = iu.sandbox()
    base = _base_files()
    base.update(_pop_record_files("pop/queue"))
    env = iu.checks_repo(root, proj, base, git_hooks=False)
    _merge(proj, env, {"t.txt": "t\n"}, "unused", pop=False)
    iu.git_ok(proj, "merge", "--no-ff", "--no-commit", "topic", env=env)
    (proj / "workflow" / "finished" / "pop" / "queue").mkdir(parents=True)
    iu.git_ok(proj, "mv", "workflow/pop/queue/b.md", "workflow/finished/pop/queue/b.md", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "merge topic\n\n" + _SELF_AUDIT, env=env)
    r = iu.rmx(root, "rules", "check", "--on", "auto", "--head", "--json")
    res = json.loads(r.stdout)
    assert res["event"] == "merge", res
    assert "pop-in-commit" not in [f["id"] for f in res["failed"]], (
        f"--head: pop-in-commit failed on a merge whose own change moves a record:\n"
        f"{iu.out_of(r)[-2000:]}")


# ---- AC-8 / the table: the eleven checks exist where the spec puts them ---------------------

_TABLE = {
    # id: (layer dir under the repo, on)
    "gmd-lint": (".claude/checks", "commit"),
    "pop-in-commit": ("src/refmatrix/templates/checks", "commit"),
    "registry-row": ("src/refmatrix/templates/checks", "commit"),
    "fixed-is-reachable": (".claude/checks", "commit"),
    "no-local-mcp": (".claude/checks", "commit"),
    "impressions-cap": (".claude/checks", "commit"),
    "question-cell": (".claude/checks", "commit"),
    "open-findings": ("src/refmatrix/templates/checks", "release"),
    "seen-failing": ("src/refmatrix/templates/practices/tdd/checks", "merge"),
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("uid", list(_TABLE))
def test_first_checks_table(uid):
    """#checks. Each of the kept checks (process v2 #bookkeeping) is one unit file in
    its layer (T `templates/checks/`,
    P `templates/practices/tdd/checks/`, L this checkout's `.claude/checks/`), a `check` with the
    table's `on`, loading clean; every packaged one carries its newest VERSIONS row's version;
    a local one's `run:` names a file that exists in this checkout (AC-8), unless it calls a
    builtin (`rmx rules builtin <name>`). HEAD: no such file."""
    d, on = _TABLE[uid]
    p = REPO / d / f"{uid}.md"
    assert p.is_file(), f"#checks: {p.relative_to(REPO)} does not exist"
    from refmatrix import instructions
    unit = instructions.load_unit(p)
    assert unit.id == uid and unit.kind == "check", (unit.id, unit.kind)
    assert unit.spec.get("on") == on, (uid, unit.spec.get("on"))
    fm, _ = iu.frontmatter(p)
    if d.startswith("src/"):
        # L241: the version of its newest VERSIONS.json row, not a literal (bug-654)
        want_v = iu.released_version(p.relative_to(iu.TEMPLATES).as_posix())
        assert (fm.get("metadata") or {}).get("version") == want_v, (uid, fm.get("metadata"))
    else:
        run = str(unit.spec["run"])
        paths = [t for t in re.split(r"[\s'\"]+", run) if "/" in t and not t.startswith("-")]
        if not re.match(r"\s*rmx rules builtin \S+", run):
            assert paths, f"AC-8: {uid}'s run names no project file: {run!r}"
        for t in paths:
            assert (REPO / t).is_file(), f"AC-8: {uid}'s run names {t}, not in this checkout"


# ---- process v2: the retired checks are gone -------------------------------------------------

_RETIRED = {"handoff-ac": "src/refmatrix/templates/checks",
            "never-red": "src/refmatrix/templates/practices/tdd/checks",
            "self-audit-section": "src/refmatrix/templates/checks"}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("uid", sorted(_RETIRED))
def test_retired_checks_are_gone(uid):
    """Process v2 (`process-v2#changes` item 1, L386) retired three commit checks. None has a
    unit file in the package, a compiled entry in this checkout's table or a builtin: `rmx rules
    builtin <id>` (the unit's own `run:`) is refused naming the kept builtins. HEAD: the unit file
    exists and the builtin runs.

    CF2 `#builtins` (680-B1's case 1): the refusal is click's usage line for the `Choice` NAME
    (`Invalid value for '{…}': '<id>' is not one of …`, exit 127), moved from master's
    `no builtin check '<id>'` (`ClickException`, exit 1) as the spec says; `returncode != 0`
    holds at 127."""
    p = REPO / _RETIRED[uid] / f"{uid}.md"
    assert not p.exists(), f"{p.relative_to(REPO)} is a retired check and still ships"
    table = json.loads((REPO / ".claude" / "rmx-instructions.json").read_text(encoding="utf-8"))
    assert uid not in {u.get("id") for u in table["units"]}, f"{uid} is still compiled here"
    root, proj = iu.sandbox()
    iu.checks_repo(root, proj, {"a.txt": "a\n"})
    r = iu.rmx(root, "rules", "builtin", uid)
    out = iu.out_of(r)
    assert r.returncode != 0 and "Invalid value for" in out and f"{uid!r} is not one of" in out, (
        r.returncode, out[-1500:])
    assert "seen-failing" in out, f"the refusal does not name the kept builtins:\n{out[-1500:]}"


# ---- AC-11: nothing to check, and a broken table --------------------------------------------

@pytest.mark.parametrize("case", ["no-check", "garbage-table", "unreadable-table"])
def test_runner_edges(case, no_check_pp):
    """AC-11. `rmx rules check --on commit` with no check unit exits 0 and says so; with a
    compiled file it cannot read (not JSON; mode 000) it exits non-zero and names the file
    (M11: an unreadable table read as "no checks"). HEAD: no `rules check` command (usage
    error, exit 2)."""
    root, proj = iu.sandbox()
    if case != "no-check":
        iu.install_check(proj, "i1e-edge", "commit", "true", "I1E-EDGE.")
    iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=no_check_pp)
    table = proj / iu.COMPILED
    if case == "garbage-table":
        table.write_text("{ not json")
    elif case == "unreadable-table":
        assert table.is_file(), "fixture: no compiled file to make unreadable"
        os.chmod(table, 0)
    try:
        r = iu.rmx(root, "rules", "check", "--on", "commit", PYTHONPATH=no_check_pp)
    finally:
        if table.exists():
            os.chmod(table, stat.S_IRUSR | stat.S_IWUSR)
    out = iu.out_of(r)
    assert "Traceback" not in out, out[-1500:]
    if case == "no-check":
        assert r.returncode == 0, (r.returncode, out[-1500:])
        assert re.search(r"no checks?\b", out, re.I), f"AC-11: does not say so:\n{out}"
    else:
        assert r.returncode not in (0, 2), (r.returncode, out[-1500:])
        assert "rmx-instructions.json" in out, f"AC-11: the file is not named:\n{out}"


# ---- AC-12: the rows carry no content -------------------------------------------------------

def test_check_rows(no_check_pp):
    """AC-12 (D1). One commit through the hook with a failing and a passing local check, the
    staged file and the message each carrying a sentinel: the ledger gains exactly one
    `check_run` row and one `check_failed` row; the failed row holds the unit id, the event
    (`commit`) and the outcome, with the ledger's keys only; no row holds the file name, the
    message text or the unit's text (M12). HEAD: no hook, no row."""
    root, proj = iu.sandbox()
    secret_file = "I1E-SECRET-FILE.txt"
    iu.install_check(proj, "i1e-row-fail", "commit", "exit 1", "I1E-ROW-TEXT fails always.")
    iu.install_check(proj, "i1e-row-pass", "commit", "true", "I1E-ROW-PASS.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=no_check_pp)
    before = len(iu.ledger_rows(iu.ledger_path(root))[0])
    iu.write_files(proj, {secret_file: "x\n"})
    iu.git_ok(proj, "add", secret_file, env=env)
    rc, out, _ = iu.run_bounded(["git", "commit", "-m", "I1E-SECRET-MSG"], cwd=proj, env=env,
                                timeout=60)
    assert rc not in (0, None), f"the failing check did not stop the commit:\n{out[-1500:]}"
    rows, bad = iu.ledger_rows(iu.ledger_path(root))
    rows = rows[before:]
    assert bad == 0, bad
    runs = [r for r in rows if r.get("outcome") == "check_run"]
    failed = [r for r in rows if r.get("outcome") == "check_failed"]
    assert len(runs) == 1, f"want one check_run row: {rows}"
    assert len(failed) == 1, f"want one check_failed row (the failing unit only): {rows}"
    f = failed[0]
    assert set(f) == set(iu.LEDGER_KEYS), sorted(set(f) ^ set(iu.LEDGER_KEYS))
    assert f["unit"] == "i1e-row-fail" and f["event"] == "commit", f
    blob = json.dumps(rows)
    for s in (secret_file, "I1E-SECRET", "I1E-ROW-TEXT"):
        assert s not in blob, f"M12: a row carries {s!r}: {rows}"


# ---- AC-9: measured before window 2 ---------------------------------------------------------

@pytest.mark.repo_guard("code", "process")
def test_replay_record():
    """AC-9 (D6, L295 (4)). `workflow/measurements/instruction-check-replay.md` is GMD and
    names each of the eleven checks with the commits or merges scanned, the failures and a
    verdict for each failure (`real miss` or `check bug`); no failure is left unexplained, and
    `gmd-lint`'s replay ran each commit's own `scripts/lint-gmd.sh`. HEAD: no such file."""
    p = REPO / "workflow" / "measurements" / "instruction-check-replay.md"
    assert p.is_file(), f"AC-9: {p.relative_to(REPO)} does not exist"
    fm, body = iu.frontmatter(p)
    assert fm.get("gmd") == "0.1" and fm.get("id"), fm
    for uid in _TABLE:
        rows = [ln for ln in body.splitlines() if ln.startswith("|") and f"`{uid}`" in ln]
        assert rows, f"AC-9: no table row names `{uid}`"
    assert not re.search(r"(?i)\bunexplained\b|\bTBD\b|\btodo\b", body), "an open verdict"
    assert re.search(r"(?i)own .*lint-gmd\.sh|lint-gmd\.sh.* own", body), (
        "L295 (4): the record does not say gmd-lint ran each commit's own wrapper")


# ---- AC-13: the registry rule changes with its check ----------------------------------------

def _rule_has_paths(text: str) -> bool:
    """A top-level `paths:` key in the rule's frontmatter, read by line (the file's frontmatter
    need not be YAML a plain loader accepts)."""
    if not text.startswith("---\n"):
        return False
    head = text[4:].partition("\n---\n")[0]
    return re.search(r"(?m)^paths:\s*\S", head) is not None


@pytest.mark.repo_guard("process")
@pytest.mark.xfail(strict=True, reason="bug-399")
def test_registry_rule_waits_for_window_two():
    """AC-13 (ADR-0007 #removal-order, L234). `.claude/rules/bug-registry.md` takes `paths:`
    only in the window-2 commit, which also turns the instructions option on in this
    checkout's `.claude/rmx-hooks.json`. Until then it has none; after, it must. A planted
    `paths:` text proves the reader can fail."""
    assert _rule_has_paths("---\npaths: workflow/bug_registry.md\n---\n\nx\n"), "dead reader"
    rule = (REPO / ".claude" / "rules" / "bug-registry.md").read_text()
    flags = json.loads((REPO / ".claude" / "rmx-hooks.json").read_text()).get("flags") or {}
    live = bool(flags.get("instructions"))
    assert _rule_has_paths(rule) == live, (
        f"AC-13: bug-registry.md paths: {_rule_has_paths(rule)}, instructions option on: {live}")


# ---- the I1.e fold (L323; bsd-i1e r1 a7e2bca5): B1, B2, B3, G1 ------------------------------

_B1_TEXT = "I1E-B1-TEXT: the thing is missing. Add it."


@pytest.mark.parametrize("case", ["commit", "merge"])
def test_hook_stop_says_commit_again(case, no_check_pp):
    """i1e-r1-B1 (L323 (1)). At trigger one the hook stops a commit that was never made, so its
    report says the commit was not made (fix, stage, commit again) and never `amend`: amend
    would rewrite the PREVIOUS commit. A merge stopped with MERGE_HEAD held says to run
    `git commit` after the fix, never `merge again` / amend. a7e2bca5: the report says "amend"."""
    root, proj = iu.sandbox()
    iu.install_check(proj, "i1e-b1", case, "exit 1", _B1_TEXT)
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=no_check_pp)
    if case == "merge":
        argv = _merge(proj, env, {"t.txt": "t\n"}, "merge topic", pop=False)
    else:
        argv = _commit(proj, env, {"a.txt": "a2\n"}, "i1e: b1")
    rc, out, _ = iu.run_bounded(argv, cwd=proj, env=env, timeout=60)
    assert rc not in (0, None), f"fixture: the check did not stop the {case}:\n{out[-1500:]}"
    assert not re.search(r"(?i)\bamend", out), f"B1: a trigger-one stop says amend:\n{out}"
    # rmx's own lines (git prints its own "Not committing merge; use 'git commit'…").
    mine = "\n".join(ln for ln in out.splitlines() if "rmx" in ln)
    if case == "merge":
        assert (proj / ".git" / "MERGE_HEAD").exists(), "fixture: MERGE_HEAD is not held"
        assert "git commit" in mine, (
            f"B1: rmx's report does not name a held MERGE_HEAD's next step `git commit`:\n{out}")
        # The merge's own next step (L323 (1)), not the commit text that also names `git commit`
        # (green-i1e's L1m: the MERGE_HEAD branch of the next step dropped).
        assert "MERGE_HEAD" in mine, (
            f"B1: rmx's report does not say MERGE_HEAD is kept (the merge text):\n{out}")
    else:
        assert re.search(r"(?i)\bnot made\b", mine), (
            f"B1: rmx's report does not say the commit was not made:\n{out}")
        assert "MERGE_HEAD" not in mine, f"B1: a plain commit's stop gets the merge text:\n{out}"


def _unit_files_all() -> "list[Path]":
    out = []
    for base in (iu.TEMPLATES / "checks", iu.TEMPLATES / "practices", REPO / ".claude" / "checks"):
        if base.is_dir():
            out += [p for p in sorted(base.rglob("*.md"))
                    if isinstance(iu.frontmatter(p)[0].get("unit"), dict)
                    and iu.frontmatter(p)[0]["unit"].get("kind") == "check"]
    return out


@pytest.mark.parametrize("path", _unit_files_all(), ids=lambda p: p.stem)
def test_check_units_are_trigger_neutral(path):
    """i1e-r1-B1 (L323 (1)): the units' Fix lines are trigger-neutral: no unit tells the reader
    to amend (wrong at trigger one, where the commit was never made). a7e2bca5: seven units
    end in "…and amend"."""
    _fm, body = iu.frontmatter(path)
    hits = [ln for ln in body.splitlines() if re.search(r"(?i)\bamend", ln)]
    assert not hits, f"B1: {path.relative_to(REPO)} tells the reader to amend: {hits}"


# The local unit's own script; I1.e's, not a gate file. The gate's files are placed by
# tests/gmd_gate_tree.py from the `# gate-file:` lines of scripts/lint-gmd.sh (task 31.3 R6).
_LINT_COPY = ("scripts/checks/gmd-lint.sh",)


def _install_gmd_lint(proj: Path) -> None:
    """This checkout's local `gmd-lint` unit and the files it runs (its wrapper, and the gate:
    every file `scripts/lint-gmd.sh` declares, placed by the one gate-tree helper) into the
    sandbox project: a clone's layout, with no `.venv-eval` of its own. With the minimal ledger
    doc the gate's third step needs (task 31.3 `#r3`: no ledger doc is exit 2)."""
    _copy_local_check(proj, "gmd-lint")
    for rel in _LINT_COPY:
        src = REPO / rel
        assert src.is_file(), f"fixture: {rel} is not in this checkout"
        (proj / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, proj / rel)
        os.chmod(proj / rel, src.stat().st_mode)
    gmd_gate_tree.build(into=proj, ledger=True)


_GOOD_DOC = '---\ngmd: "0.1"\nid: i1e-b2-doc\ntitle: "B2"\ntags: [t]\n---\n\n# B2 {#root}\n\nok\n'


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["no-interpreter", "origin-venv-eval", "two-hop-origin"])
def test_gmd_lint_in_a_clone(case, tmp_path, no_check_pp):
    """i1e-r1-B2 (L323 (1)). A clone has no `.venv-eval`. `no-interpreter`: a lint-scope commit
    gives gmd-lint `could not run` (the wrapper exits 127, interpreter not found), never `fail`,
    and the line naming it names the missing interpreter (i1e-c-M1, L327).
    `origin-venv-eval`: the clone's origin holds `.venv-eval/bin/python`, the wrapper resolves
    it and the lint runs: a clean doc passes. `two-hop-origin` (i1e-c-S1, L327): the clone's
    origin is a clone with no venv whose own origin holds it (a GREEN clone made from a RED
    clone); the wrapper walks the origins and the lint runs. a7e2bca5: `gmd-lint fail … exit 2`
    in the first two; 94e4d9ca: `could not run` in the third."""
    root, proj = iu.sandbox()
    _install_gmd_lint(proj)
    extra = {}
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=no_check_pp,
                         RMX_DEV_PYTHON=None)
    assert not (proj / ".venv-eval").exists(), "fixture: the clone has a .venv-eval"
    if case in ("origin-venv-eval", "two-hop-origin"):
        origin = tmp_path / "origin"
        origin.mkdir()
        # The whole venv, not its python alone: a venv interpreter reached through a symlink in
        # another directory finds no `pyvenv.cfg` beside it and runs without the venv's
        # site-packages (tests/devbin.py; green-i1e, lane i1e-green-l323-new).
        os.symlink(Path(iu.sys.executable).parent.parent, origin / ".venv-eval")
        assert (origin / ".venv-eval" / "pyvenv.cfg").is_file(), (
            f"fixture: {iu.sys.executable} is not a venv interpreter")
        iu.git_ok(origin, "init", "-q", env=env)
        first = origin
        if case == "two-hop-origin":
            first = tmp_path / "middle"        # a clone of the venv tree, with no venv itself
            first.mkdir()
            iu.git_ok(first, "init", "-q", env=env)
            iu.git_ok(first, "remote", "add", "origin", str(origin), env=env)
            assert not (first / ".venv-eval").exists(), "fixture: the middle clone has a venv"
        iu.git_ok(proj, "remote", "add", "origin", str(first), env=env)
    argv = _commit(proj, env, {"docs/i1e-b2.md": _GOOD_DOC}, "i1e: b2 doc")
    rc, out, _ = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, out[-1500:]
    lines = [ln for ln in out.splitlines() if "gmd-lint" in ln]
    if case == "no-interpreter":
        assert rc != 0, f"B2: the commit was made with no interpreter to lint:\n{out[-1500:]}"
        assert [ln for ln in lines if "could not run" in ln], (
            f"B2: a missing dev interpreter is not `could not run`:\n{out[-1500:]}")
        assert not [ln for ln in lines if re.search(r"\bfail\b", ln)], (
            f"B2: a missing dev interpreter reads as a lint failure:\n{out[-1500:]}")
        named = [ln for ln in lines if "could not run" in ln]
        assert [ln for ln in named if "interpreter" in ln], (
            f"c-M1: the could-not-run line does not name the missing interpreter: {named}")
    else:
        assert not _failed_lines(out, "gmd-lint"), (
            f"B2: with the origin's .venv-eval the lint did not run clean:\n{out[-1500:]}")
        assert rc == 0, out[-1500:]


def test_save_state_commit_stopped_by_the_hook(no_check_pp):
    """i1e-r1-B3 (L323 (1)). `rmx save-state --commit` in a repository whose generated hook
    stops the commit exits non-zero, names the stopped check, and never says "committed
    (nothing to commit)"; HEAD does not move. Through the real hook. a7e2bca5: the stop is
    swallowed (`_ss_sh`), "committed (nothing to commit)", exit 0."""
    root, proj = iu.sandbox()
    iu.install_check(proj, "i1e-b3", "commit", "exit 1", "I1E-B3-TEXT: stopped.")
    env = iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=no_check_pp)
    iu.write_files(proj, {"a.txt": "a2\n"})
    before = iu.head(proj, env)
    env = dict(env, RMX_SESSION="i1e-b3-session")
    rc, out, _ = iu.run_bounded([iu.h.rmx_bin(), "save-state", "--commit", "-m", "i1e b3"],
                                cwd=proj, env=env, timeout=180)
    assert rc is not None, out[-2000:]
    assert "nothing to commit" not in out, f"B3: a stopped commit read as nothing:\n{out[-2000:]}"
    assert rc != 0, f"B3: save-state --commit exited 0 after the hook stopped it:\n{out[-2000:]}"
    assert "i1e-b3" in out, f"B3: the stopped check is not named:\n{out[-2000:]}"
    assert iu.head(proj, env) == before, "HEAD moved"


# ---- bsd-0931: units-compile (0931-CF1) and release-row-shipped (0931-r1-B3) ----------------
#
# Spec: `workflow/agents/red-0931.md` (the brief is the spec) with
# [[2026-12-07-pattern-template-edit-uncompiled#class-fix]]. Two project check units on commit
# (so on a merge too, AC-2), each in `.claude/checks/` with its script under `scripts/checks/`,
# driven here the way the I1.e cases drive gmd-lint: a planted repository, the generated
# commit-msg hook, a real `git commit` / `git merge --no-ff`, the runner's RMX_CHECK_FILES.
# RED's contracts where the brief leaves a choice: the unit ids are `units-compile` and
# `release-row-shipped`; the shared interpreter helper is a file both scripts source by its
# repo-relative path (checks run from the repository root).

_UC = "units-compile"
_UC_GATE = ".claude/triggers/sample-gate.md"            # an inject unit, from: sample-skill#checklist
_UC_SKILL = ".claude/skills/sample-skill/SKILL.md"
_BSD_SKILL = "src/refmatrix/templates/skills/bsd-pass/SKILL.md"  # feeds bsd-pass-gate (B1)
_INJECT_CAP = 2000                                       # ADR-0007 #contract


def _with_section_size(text: str, anchor: str, size: int) -> str:
    """`text` (a skill file) with a padding paragraph opening its `{#anchor}` section, so that
    the section an inject unit takes with `from:` is exactly `size` UTF-8 bytes (measured with
    the compiler's own `instructions.section`)."""
    from refmatrix import instructions
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines)
          if re.match(r"^#{1,6}[ \t]", ln) and ln.rstrip().endswith("{#" + anchor + "}")]
    assert len(at) == 1, f"fixture: {len(at)} headings carry {{#{anchor}}}"
    i = at[0]

    def build(n: int) -> str:
        return "\n".join(lines[:i + 1] + ["", "P" * n, ""] + lines[i + 1:])

    n = 1
    for _ in range(4):
        out = build(n)
        cur = len(instructions.section(out, anchor).encode("utf-8"))
        if cur == size:
            return out
        n += size - cur
        assert n >= 1, f"fixture: {{#{anchor}}} is already over {size} B"
    raise AssertionError(f"fixture: could not size {{#{anchor}}} to {size} B")


def _copy_new_check(proj: Path, uid: str, *, must: bool) -> None:
    """The local check `uid` (bsd-0931's, built by GREEN) into the sandbox project when this
    checkout has it. A passing state needs it (`must`): without the unit a pass proves nothing.
    A failing state runs without it, so at RED it fails on what it names: the commit is made."""
    present = (REPO / ".claude" / "checks" / f"{uid}.md").is_file()
    assert present or not must, (
        f"bsd-0931: this checkout has no local check .claude/checks/{uid}.md, so this passing "
        "state is not judged")
    if present:
        _copy_local_check(proj, uid)


def _uc_repo(root: Path, proj: Path, pp: str, *, must: bool, **extra) -> dict:
    """A planted checkout: this checkout's package under `src/` (the packaged layer the check
    compiles with PYTHONPATH=src), a local inject unit (`sample-gate`) taking its text from a
    local skill section (`sample-skill#checklist`), and the local `units-compile` check with its
    script and the helper it sources. Committed on `master`, the hook installed."""
    _copy_new_check(proj, _UC, must=must)
    iu.install_local(proj, ids=("sample-gate", "sample-skill"))
    shutil.copytree(iu.SRC / "refmatrix", proj / "src" / "refmatrix",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return iu.checks_repo(root, proj, {"a.txt": "a\n"}, PYTHONPATH=pp, **extra)


def _sized(proj: Path, rel: str, anchor: str, size: int) -> dict:
    return {rel: _with_section_size((proj / rel).read_text(encoding="utf-8"), anchor, size)}


def _report(out: str) -> str:
    """rmx's report lines (the runner's own lines and the check's output it quotes)."""
    return "\n".join(ln for ln in out.splitlines() if ln.startswith(("rmx", "  ")))


# case -> (the file whose inject section is sized, its anchor, the inject unit, size, event)
_UC_REFUSE = {
    # B1's own sighting: a packaged template's section one byte over its gate's cap
    "packaged-over-cap": (_BSD_SKILL, "checklist-lead", "bsd-pass-gate", _INJECT_CAP + 1,
                          "commit"),
    "local-over-cap": (_UC_SKILL, "checklist", "sample-gate", _INJECT_CAP + 1, "commit"),
    "local-over-cap-merge": (_UC_SKILL, "checklist", "sample-gate", _INJECT_CAP + 1, "merge"),
    # at the cap is accepted (ADR-0007 #contract): the clean case
    "local-at-cap": (_UC_SKILL, "checklist", "sample-gate", _INJECT_CAP, "commit"),
    "packaged-at-cap": (_BSD_SKILL, "checklist-lead", "bsd-pass-gate", _INJECT_CAP, "commit"),
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", list(_UC_REFUSE))
def test_units_compile_refuses_an_over_cap_inject(case, no_check_pp):
    """0931-CF1 (bsd-0931 B1, bug-646, e5940bfd). A commit (or a `--no-ff` merge) that grows a
    skill section an inject unit takes with `from:` one byte past the 2,000 B cap is stopped by
    `units-compile`, and rmx's report names the refused unit and the size (`2,001 B`): the
    compiler's refusal, read from this checkout's `src/` (the packaged case edits only the
    planted `src/refmatrix/templates/`, so a check that compiled any other package passes it).
    At the cap the commit is made. Base 259fc7a3: no such unit, so nothing stops the commit."""
    rel, anchor, unit, size, event = _UC_REFUSE[case]
    fails = size > _INJECT_CAP
    root, proj = iu.sandbox()
    env = _uc_repo(root, proj, no_check_pp, must=not fails, RMX_DEV_PYTHON=iu.sys.executable)
    files = _sized(proj, rel, anchor, size)
    if event == "merge":
        argv = _merge(proj, env, files, "merge topic", pop=False)
    else:
        argv = _commit(proj, env, files, f"red-0931: {case}")
    before = iu.head(proj, env)
    rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung ({secs:.0f}s):\n{out[-1500:]}"
    if not fails:
        assert not _failed_lines(out, _UC), f"{case}: units-compile failed at the cap:\n{out[-2000:]}"
        assert rc == 0, f"{case}: the commit was not made ({rc}):\n{out[-2000:]}"
        return
    assert rc != 0, f"0931-CF1: {case} was committed with its inject over the cap:\n{out[-2000:]}"
    assert iu.head(proj, env) == before, "stopped, but HEAD moved"
    assert [ln for ln in _failed_lines(out, _UC) if re.search(r"\bfail\b", ln)], (
        f"0931-CF1: the stop does not name units-compile as failed:\n{out[-2000:]}")
    report = _report(out)
    assert unit in report, f"0931-CF1: the refused unit {unit} is not named:\n{out[-2000:]}"
    assert f"{size:,} B" in report, f"0931-CF1: the size {size:,} B is not named:\n{out[-2000:]}"


# A path the commit touches -> does units-compile fire on it? The tree holds an over-cap local
# inject (committed with hooks off) in every case, so only RMX_CHECK_FILES decides.
_UC_PATHS = {
    "src/refmatrix/templates/skills/bsd-pass/SKILL.md": True,
    "src/refmatrix/templates/agents/ch-bsd.md": True,
    ".claude/skills/rc-note/SKILL.md": True,
    ".claude/triggers/sample-gate.md": True,
    ".claude/checks/units-compile.md": True,
    ".claude/rules/rc-note.md": True,
    ".claude/agents/rc-note.md": True,
    "a.txt": False,
    "docs/rc-note.md": False,
    "src/refmatrix/cli/__init__.py": False,
}


def _touched(proj: Path, rel: str) -> str:
    p = proj / rel
    if p.is_file():
        return p.read_text(encoding="utf-8") + ("\n# rc\n" if rel.endswith(".py") else "\n")
    if rel.startswith(".claude/skills/"):
        return "---\nname: rc-note\ndescription: \"a native skill\"\n---\n\n# rc note\n\ntext\n"
    return "# rc note\n\ntext\n"


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("rel", list(_UC_PATHS))
def test_units_compile_fires_on_unit_paths(rel, no_check_pp):
    """0931-CF1 (#class-fix's trigger set). With an over-cap inject already in the tree, a
    commit touching `src/refmatrix/templates/**` or `.claude/{skills,triggers,checks,rules,
    agents}/**` is stopped by units-compile (it compiles the working tree, as gmd-lint lints
    it); a commit touching any other path (a plain file, docs/, src/ outside templates/) does
    not run the compile and is made. Base 259fc7a3: no such unit; every commit is made."""
    fires = _UC_PATHS[rel]
    root, proj = iu.sandbox()
    env = _uc_repo(root, proj, no_check_pp, must=not fires, RMX_DEV_PYTHON=iu.sys.executable)
    iu.write_files(proj, _sized(proj, _UC_SKILL, "checklist", _INJECT_CAP + 1))
    iu.git_ok(proj, "add", _UC_SKILL, env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "fixture: an over-cap inject, hooks off", env=env)
    argv = _commit(proj, env, {rel: _touched(proj, rel)}, "red-0931: touch one path")
    before = iu.head(proj, env)
    rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung ({secs:.0f}s):\n{out[-1500:]}"
    hit = _failed_lines(out, _UC)
    if fires:
        assert rc != 0 and hit, f"0931-CF1: a commit of {rel} did not run the compile:\n{out[-2000:]}"
        assert iu.head(proj, env) == before, "stopped, but HEAD moved"
        assert "sample-gate" in _report(out), f"the refused unit is not named:\n{out[-2000:]}"
    else:
        assert not hit, f"0931-CF1: units-compile fired on {rel}:\n{out[-2000:]}"
        assert rc == 0, f"the commit of {rel} was not made ({rc}):\n{out[-2000:]}"


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", ["no-interpreter", "two-hop-origin"])
def test_units_compile_in_a_clone(case, tmp_path, no_check_pp):
    """0931-CF1 with bug-253's walk. A clone has no `.venv-eval`. `no-interpreter`: a unit-path
    commit gives units-compile `could not run` (exit 127), never `fail`, on a line that names
    the missing interpreter. `two-hop-origin`: the clone's origin is a clone with no venv whose
    own origin holds it (a GREEN clone made from a RED clone); the check finds it and the
    compile runs: an over-cap inject is a `fail` naming the unit. Base 259fc7a3: no such unit."""
    root, proj = iu.sandbox()
    env = _uc_repo(root, proj, no_check_pp, must=False, RMX_DEV_PYTHON=None)
    assert not (proj / ".venv-eval").exists(), "fixture: the clone has a .venv-eval"
    if case == "two-hop-origin":
        origin = tmp_path / "origin"
        origin.mkdir()
        os.symlink(Path(iu.sys.executable).parent.parent, origin / ".venv-eval")
        assert (origin / ".venv-eval" / "pyvenv.cfg").is_file(), (
            f"fixture: {iu.sys.executable} is not a venv interpreter")
        iu.git_ok(origin, "init", "-q", env=env)
        middle = tmp_path / "middle"
        middle.mkdir()
        iu.git_ok(middle, "init", "-q", env=env)
        iu.git_ok(middle, "remote", "add", "origin", str(origin), env=env)
        iu.git_ok(proj, "remote", "add", "origin", str(middle), env=env)
    argv = _commit(proj, env, _sized(proj, _UC_SKILL, "checklist", _INJECT_CAP + 1),
                   f"red-0931: {case}")
    rc, out, _ = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, out[-1500:]
    lines = [ln for ln in out.splitlines() if _UC in ln]
    assert rc != 0, f"0931-CF1: the over-cap commit was made ({case}):\n{out[-2000:]}"
    if case == "no-interpreter":
        cnr = [ln for ln in lines if "could not run" in ln]
        assert cnr, f"0931-CF1: a missing interpreter is not `could not run`:\n{out[-2000:]}"
        assert not [ln for ln in lines if re.search(r"\bfail\b", ln)], (
            f"0931-CF1: a missing interpreter reads as a compile failure:\n{out[-2000:]}")
        assert [ln for ln in cnr if "interpreter" in ln], (
            f"0931-CF1: the could-not-run line does not name the interpreter: {cnr}")
    else:
        assert [ln for ln in lines if re.search(r"\bfail\b", ln)], (
            f"0931-CF1: the origin's interpreter was not found, the compile did not run:\n"
            f"{out[-2000:]}")
        assert "sample-gate" in _report(out), f"the refused unit is not named:\n{out[-2000:]}"


@pytest.mark.repo_guard("code", "process")
def test_units_compile_fires_on_a_practice_pack(no_check_pp):
    """green-0931 A1 (GREEN's own case; RED's path table has no practice pack). A composed
    project selects a local practice pack (`.claude/practices/fixp/`); a commit that grows the
    pack's inject unit one byte past the 2,000 B cap is stopped by units-compile, which names
    the pack's unit and the size. Only the composition passes the active packs to the loader,
    so a compile of the uncomposed layers (`load_layers(".")`, the brief's first form) never
    reads the pack and lets the commit through (green-0931 question 2), and a trigger set
    without `.claude/practices/` never runs the compile."""
    root, proj = iu.sandbox()
    env = _uc_repo(root, proj, no_check_pp, must=True, RMX_DEV_PYTHON=iu.sys.executable)
    iu.write_local_pack(proj)
    iu.compose_flags(proj, practices=[iu.FIXP])
    iu.git_ok(proj, "add", "-A", env=env)
    iu.git_ok(proj, "commit", "-q", "-m", "fixture: a local practice pack, composed, hooks off",
              env=env)
    gate = f".claude/practices/{iu.FIXP}/triggers/fixp-gate.md"
    over = iu.unit_md("fixp-gate", iu.ship_gate(), "G" * (_INJECT_CAP + 1))
    argv = _commit(proj, env, {gate: over}, "green-0931: a practice pack's inject over its cap")
    before = iu.head(proj, env)
    rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung ({secs:.0f}s):\n{out[-1500:]}"
    assert rc != 0, f"A1: a practice pack's over-cap inject was committed:\n{out[-2000:]}"
    assert iu.head(proj, env) == before, "stopped, but HEAD moved"
    assert [ln for ln in _failed_lines(out, _UC) if re.search(r"\bfail\b", ln)], (
        f"A1: the stop does not name units-compile as failed:\n{out[-2000:]}")
    report = _report(out)
    assert "fixp-gate" in report, f"A1: the pack's refused unit is not named:\n{out[-2000:]}"
    assert f"{_INJECT_CAP + 1:,} B" in report, f"A1: the size is not named:\n{out[-2000:]}"


def _interpreter_walk_problems(scripts: "dict[str, str]", read) -> "list[str]":
    """The one-path rule for the dev-interpreter walk (bug-253; 0931-CF1 "one path, not a
    copy"): each script in `scripts` (name -> text) sources at least one repo file, they all
    source the same helper, the helper (`read(rel)` -> text or None) walks `origin`, and no
    script walks it itself."""
    problems = []
    sourced = {name: set(_sourced_files(text)) for name, text in scripts.items()}
    for name, text in scripts.items():
        if "remote.origin.url" in text:
            problems.append(f"{name} walks the origins itself (a copy, not the shared helper)")
        if not sourced[name]:
            problems.append(f"{name} sources no helper")
    common = set.intersection(*sourced.values()) if sourced else set()
    walkers = [rel for rel in sorted(common) if "remote.origin.url" in (read(rel) or "")]
    if not walkers:
        problems.append(f"no helper sourced by all of {sorted(scripts)} walks the origins "
                        f"(sourced: { {k: sorted(v) for k, v in sourced.items()} })")
    return problems


@pytest.mark.repo_guard("code", "process")
def test_one_dev_interpreter_helper():
    """0931-CF1: units-compile and gmd-lint resolve the dev interpreter through ONE sourced
    helper (bug-253's walk: RMX_DEV_PYTHON, ./.venv-eval, the origin chain), not two copies.
    A guard on that stated rule, reading the two scripts; its planted cases show it fires on a
    copied walk and passes the shared form. Base 259fc7a3: gmd-lint.sh holds the walk itself
    and units-compile.sh does not exist."""
    walk = 'ORIGIN=$(git -C "$HERE" config --get remote.origin.url) || break\n'
    helper = {"scripts/checks/dev-python.sh": "#!/bin/sh\n" + walk}
    shared = ". ./scripts/checks/dev-python.sh\nexec true\n"
    assert _interpreter_walk_problems({"a.sh": shared, "b.sh": shared}, helper.get) == [], (
        "the guard refuses the shared form")
    assert _interpreter_walk_problems({"a.sh": shared, "b.sh": "#!/bin/sh\n" + walk},
                                      helper.get), "the guard passes a copied walk"
    names = ("scripts/checks/gmd-lint.sh", "scripts/checks/units-compile.sh")
    texts = {n: (REPO / n).read_text(encoding="utf-8") if (REPO / n).is_file() else ""
             for n in names}

    def read(rel):
        p = REPO / rel
        return p.read_text(encoding="utf-8") if p.is_file() else None

    problems = _interpreter_walk_problems(texts, read)
    missing = [n for n in names if not (REPO / n).is_file()]
    assert not problems and not missing, (
        f"0931-CF1: the dev-interpreter walk is not one shared helper: {problems}; "
        f"missing: {missing}")


# ---- release-row-shipped (0931-r1-B3) --------------------------------------------------------

_RRS = "release-row-shipped"
_RELEASES = """---
gmd: "0.1"
id: release-plan
title: "Release plan"
tags: [planning, releases]
---

# Release plan {{#root}}

A release that ships moves to [[pop-finished]] and is deleted here, in one commit. {{#moved}}

## Releases {{#queue-releases}}

The order of the releases ahead. {{#queue-releases-lead}}

| release | holds | state | fixed by |
|---|---|---|---|
{rows}| **Row 7's releases** | the mod work | grouped later | L361 |

**Shipped:** 0.1.0 and 0.2.0 in [[finished-work]]. {{#queue-releases-shipped}}

## Later releases {{#proposed-1-0}}

| release | theme | holds |
|---|---|---|
{later}| **1.0.0** | the cut | the last 0.99.x |
"""


def _row(v: str) -> str:
    return f"| **{v}** | the {v} release | **cut**; next: the deploy | L1 |\n"


def _releases(rows=(), later=()) -> str:
    return _RELEASES.format(rows="".join(_row(v) for v in rows),
                            later="".join(f"| **{v}** | a theme | a scope |\n" for v in later))


# case -> (base releases.md, what the commit or merge writes, event, the shipped rows named)
_NEUTRAL = _releases(rows=("0.3.0",))
_RRS_CASES = {
    "shipped-row": (_NEUTRAL, {"workflow/releases.md": _releases(rows=("0.2.0", "0.3.0"))},
                    "commit", ("0.2.0",)),
    "two-shipped-rows": (_NEUTRAL, {"workflow/releases.md": _releases(
        rows=("0.1.0", "0.2.0", "0.3.0"))}, "commit", ("0.1.0", "0.2.0")),
    "annotated-tag": (_NEUTRAL, {"workflow/releases.md": _releases(rows=("0.2.0", "0.3.0"))},
                      "commit", ("0.2.0",)),
    # the row stands in the tree; the commit touches only the POP
    "shipped-row-pop-commit": (_releases(rows=("0.2.0", "0.3.0")),
                               {"workflow/plan-of-plans.md": _POP.format(n=5)}, "commit",
                               ("0.2.0",)),
    "shipped-row-merge": (_NEUTRAL, {"workflow/releases.md": _releases(rows=("0.2.0", "0.3.0"))},
                          "merge", ("0.2.0",)),
    # passing states
    "unshipped-rows": (_NEUTRAL, {"workflow/releases.md": _releases(rows=("0.3.0", "0.4.0"))},
                       "commit", ()),
    "shipped-in-another-section": (_NEUTRAL, {"workflow/releases.md": _releases(
        rows=("0.3.0",), later=("0.2.0",))}, "commit", ()),
    # does not fire: the row stands in the tree, the commit touches neither file
    "quiet-on-other-paths": (_releases(rows=("0.2.0", "0.3.0")), {"a.txt": "a2\n"}, "commit",
                             ()),
}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("case", list(_RRS_CASES))
def test_release_row_shipped(case, no_check_pp):
    """0931-r1-B3 (the interim check until 35.3's generated views). The tags `rmx--v0.1.0` and
    `rmx--v0.2.0` exist. A commit or `--no-ff` merge touching `workflow/releases.md` or
    `workflow/plan-of-plans.md`, while a `| **X.Y.Z** |` row of releases.md's `#queue-releases`
    table names a tagged version, is stopped by `release-row-shipped`: rmx's report names each
    such row's version and the rule (a release that ships moves to pop-finished and is deleted
    here, in one commit). Untagged rows, a tagged version in another section's table, and a
    commit touching neither file pass. Base 259fc7a3: no such unit; every commit is made."""
    base, files, event, named = _RRS_CASES[case]
    root, proj = iu.sandbox()
    _copy_new_check(proj, _RRS, must=not named)
    env = iu.checks_repo(root, proj, {"a.txt": "a\n", "workflow/releases.md": base,
                                      "workflow/plan-of-plans.md": _POP.format(n=0)},
                         PYTHONPATH=no_check_pp)
    for v in ("0.1.0", "0.2.0"):
        if case == "annotated-tag":
            iu.git_ok(proj, "tag", "-a", f"rmx--v{v}", "-m", f"release {v}", env=env)
        else:
            iu.git_ok(proj, "tag", f"rmx--v{v}", env=env)
    if event == "merge":
        argv = _merge(proj, env, files, "merge topic", pop=False)
    else:
        argv = _commit(proj, env, files, "red-0931: release rows")
    before = iu.head(proj, env)
    rc, out, secs = iu.run_bounded(argv, cwd=proj, env=env, timeout=120)
    assert rc is not None, f"the hook hung ({secs:.0f}s):\n{out[-1500:]}"
    hit = _failed_lines(out, _RRS)
    if not named:
        assert not hit, f"0931-r1-B3: {case}: release-row-shipped failed:\n{out[-2000:]}"
        assert rc == 0, f"{case}: the commit was not made ({rc}):\n{out[-2000:]}"
        return
    assert rc != 0, f"0931-r1-B3: {case}: a shipped release's row was let through:\n{out[-2000:]}"
    assert iu.head(proj, env) == before, "stopped, but HEAD moved"
    assert [ln for ln in hit if re.search(r"\bfail\b", ln)], (
        f"0931-r1-B3: the stop does not name release-row-shipped as failed:\n{out[-2000:]}")
    report = _report(out)
    for v in named:
        assert v in report, f"0931-r1-B3: the shipped row {v} is not named:\n{out[-2000:]}"
    assert "pop-finished" in report, f"0931-r1-B3: the rule is not named:\n{out[-2000:]}"
