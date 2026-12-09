"""Task 23.0 R7/R8: the script-level contracts of the tier-1 and tier-2 lanes.

Most of R7/R8 is operator work (creating `rmxtest`, sudoers, installing Tart, building the
`rmx-golden` image) and AC-7/AC-8 are lane runs on that setup; none of it can run inside the
suite. What CAN be pinned here is the scripts' own refusals:

- both lane scripts exist, are executable, and refuse to run without a `<sha>`;
- `scripts/test-lane-vm.sh` refuses a third macOS VM (Apple's licence: at most two at once)
  BEFORE it clones one. `tart` is replaced by a recording fake on PATH (external binary; see
  workflow/test_mock_registry.md) that reports two running VMs.

Task 29.4d (`task-29.4-suite-health#r9` item 3; row-4 ruling 1, 2026-11-26): the slot lanes
are real now (`scripts/lane-local.sh`, slots `rmxtest1..7`), and the full-suite slot gains ONE
runner mode, `LANE_GROUP=FULL LANE_RUNNER=ptest`: the slot runs `scripts/ptest.sh --name
<log-name> …` in its worktree, copies the run directory back, and records the worktree's
`git status --porcelain` as `worktree-status.txt` (T0 R7.4 leg S's end-of-run check). The
script runs as a child process against a throwaway git checkout, with `sudo` replaced by a
recording fake on PATH (external binary, registered in workflow/test_mock_registry.md as the
fake `tart` is): it runs the slot's command as the current user with that slot's fake home as
`HOME` and the environment reset as sudo's `env_reset` does. Everything below `sudo` is real:
the slot lock, `git worktree`, the runner, its shards and the conftest. The real full-suite
slot is never used here: every call first proves `sudo` resolves to the fake.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from tests import suite_health_tree as sht

_REPO = Path(__file__).resolve().parents[1]
_USER_LANE = _REPO / "scripts" / "test-lane-user.sh"
_VM_LANE = _REPO / "scripts" / "test-lane-vm.sh"
_LOCAL_LANE = _REPO / "scripts" / "lane-local.sh"
_MINI_LANE = _REPO / "scripts" / "lane-mini.sh"


def _head_sha() -> str:
    return subprocess.run(["git", "-C", str(_REPO), "rev-parse", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


@pytest.mark.parametrize("script", [_USER_LANE, _VM_LANE], ids=["user-lane", "vm-lane"])
def test_lane_script_exists_and_refuses_without_a_sha(script, tmp_path):
    """R7/R8: `scripts/test-lane-user.sh <sha>` / `scripts/test-lane-vm.sh <sha>`."""
    assert script.is_file(), f"{script} does not exist"
    assert os.access(script, os.X_OK), f"{script} is not executable"
    r = subprocess.run([str(script)], capture_output=True, text=True, cwd=str(tmp_path),
                       timeout=60)
    assert r.returncode != 0, f"{script.name} ran with no sha: {r.stdout[-1000:]!r}"
    assert "sha" in (r.stderr + r.stdout).lower(), r.stderr[-1000:]


def _fake_tart(bindir: Path, record: Path) -> None:
    """A `tart` that records argv and lists two RUNNING macOS VMs (table or --format json)."""
    vms = [{"Source": "local", "Name": "rmx-run-aaaaaaa", "Disk": 50, "Size": 20,
            "State": "running", "OS": "darwin"},
           {"Source": "local", "Name": "other-vm", "Disk": 50, "Size": 20,
            "State": "running", "OS": "darwin"},
           {"Source": "local", "Name": "rmx-golden", "Disk": 50, "Size": 20,
            "State": "stopped", "OS": "darwin"}]
    table = ("Source Name             Disk Size State\n"
             "local  rmx-run-aaaaaaa  50   20   running\n"
             "local  other-vm         50   20   running\n"
             "local  rmx-golden       50   20   stopped\n")
    script = bindir / "tart"
    script.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$*\" >> {str(record)!r}\n"
        "case \"$1\" in\n"
        "  list)\n"
        "    case \"$*\" in\n"
        f"      *json*) printf '%s\\n' {json.dumps(json.dumps(vms))} ;;\n"
        f"      *) printf {json.dumps(table)} ;;\n"
        "    esac ;;\n"
        "  *) exit 0 ;;\n"
        "esac\n")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


def test_vm_lane_refuses_a_third_vm_before_cloning(tmp_path):
    """R8 Limits: 'the script refuses a third'. With two VMs running, no `tart clone` and no
    `tart run` is issued, and the refusal says why."""
    assert _VM_LANE.is_file(), f"{_VM_LANE} does not exist"
    bindir = tmp_path / "bin"
    bindir.mkdir()
    record = tmp_path / "tart.argv"
    record.touch()
    _fake_tart(bindir, record)
    env = dict(os.environ)
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    r = subprocess.run([str(_VM_LANE), _head_sha()], capture_output=True, text=True,
                       cwd=str(_REPO), env=env, timeout=120)
    calls = record.read_text().splitlines()
    assert r.returncode != 0, f"started a third VM: {r.stdout[-1000:]!r}"
    assert any(c.startswith("list") for c in calls), f"never asked tart what runs: {calls}"
    assert not any(c.startswith(("clone", "run")) for c in calls), calls
    msg = (r.stderr + r.stdout).lower()
    assert "two" in msg or "2" in msg, r.stderr[-1000:]


# ---- 29.4d: lane-local.sh's FULL runner mode (task-29.4 #r9 item 3) -------------------------

# Hang guard for one lane-local.sh call (not a bound under test): a fixture run is a git
# worktree, the runner's pytest-timeout probe and one shard of one trivial test.
_LANE_HANG_GUARD_S = 420.0

# T0 R7.4's clean-tree paths, the ones the slot's worktree status covers.
_STATUS_PATHS = "src tests docs workflow eval CLAUDE.md .claude/PROJECT_PROFILE.md"

_DIRTY_CASE = '''"""29.4d fixture: a test that writes into the checkout it runs in, once inside the paths the
lane's worktree status covers (tests/) and once outside them (the top of the tree)."""
from pathlib import Path


def test_writes_into_its_checkout():
    co = Path(__file__).resolve().parents[1]
    (co / "tests" / "dirt.txt").write_text("a test wrote this")
    (co / "top-dirt.txt").write_text("a test wrote this")
'''

_BREAK_GITFILE_CASE = '''"""29.4d fixture: a test that overwrites its checkout's `.git` file, so no git command can
read the worktree afterwards (the worktree status cannot be taken)."""
from pathlib import Path


def test_breaks_its_checkouts_gitfile():
    co = Path(__file__).resolve().parents[1]
    (co / ".git").write_text("not a gitfile")
'''

_FAKE_SUDO = r'''#!/bin/bash
# fake sudo (tests/test_test_lanes.py, task 29.4d; workflow/test_mock_registry.md): records each
# call's argv (NUL-separated, one file per call), then runs the command as the CURRENT user with
# the environment reset (sudo's env_reset). `-u <slot>` runs it with that slot's fake home as
# HOME; a root call (the log copy) reads /Users/<slot>/... from the fake homes.
REC=@REC@
HOMES=@HOMES@
n=$(ls "$REC" | wc -l | tr -d ' ')
printf '%s\0' "$@" > "$REC/call-$(printf %03d "$n")"
user=root
while [ $# -gt 0 ]; do
  case "$1" in
    -n|-H) shift ;;
    -u) user=$2; shift 2 ;;
    *) break ;;
  esac
done
if [ "$user" = root ]; then
  args=()
  for a in "$@"; do
    case "$a" in /Users/rmxtest*) a="$HOMES/${a#/Users/}" ;; esac
    args+=("$a")
  done
  exec env -i PATH="$PATH" "${args[@]}"
fi
[ -d "$HOMES/$user" ] || { echo "fake sudo: no slot home for $user" >&2; exit 1; }
# Each slot account has its own TMPDIR (CLAUDE.md #test-discipline rule 9). Without it the
# slot's pytest takes /private/tmp/pytest-of-<slot>, which on a workstation with the real
# rmxtest users belongs to them, and refuses it (the 0.88.0 merge gate, 2026-11-29).
exec env -i HOME="$HOMES/$user" USER="$user" LOGNAME="$user" TMPDIR="$HOMES/$user/tmp" SHELL=/bin/bash PATH="$PATH" "$@"
'''


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=lane-fixture",
                           "-c", "user.email=lane-fixture@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                           *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture(scope="module")
def lane_repo(tmp_path_factory):
    """A committed throwaway checkout for the slot to fetch: this checkout's runner, conftest
    and test support (tests/suite_health_tree.py), its real `.gitignore`, and four fixture test
    files. `src` is a symlink to this checkout's `src`. No `.venv-eval`: the slot links its own.
    Each test names its own run, so they share the one repo."""
    tree = sht.build(tmp_path_factory.mktemp("lane-repo"),
                     {"test_trivial.py": "case_trivial", "test_fail.py": "case_fail"})
    (tree / ".venv-eval").unlink()
    (tree / "tests" / "test_dirty.py").write_text(_DIRTY_CASE)
    (tree / "tests" / "test_break_gitfile.py").write_text(_BREAK_GITFILE_CASE)
    shutil.copy2(_REPO / ".gitignore", tree / ".gitignore")
    _git(tree, "init", "-q")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "lane fixture")
    return tree, _git(tree, "rev-parse", "HEAD")


class _Slots:
    """Fake slot accounts for `scripts/lane-local.sh`: the fake `sudo` first on PATH, and one
    fake home per slot user holding what `scripts/lane-slot-add.sh` gives a real one (a git repo
    at `~/lane/refmatrix` and `~/.venv-lane`, here a link to this test's interpreter prefix)."""

    def __init__(self, tmp: Path, users=("rmxtest1", "rmxtest4", "rmxtest7")):
        self.bindir, self.homes = tmp / "bin", tmp / "homes"
        self.rec, self.holds = tmp / "sudo-calls", tmp / "holds"
        for d in (self.bindir, self.homes, self.rec, self.holds):
            d.mkdir()
        sudo = self.bindir / "sudo"
        sudo.write_text(_FAKE_SUDO.replace("@REC@", str(self.rec))
                        .replace("@HOMES@", str(self.homes)))
        sudo.chmod(0o755)
        for u in users:
            (self.homes / u / "lane").mkdir(parents=True)
            subprocess.run(["git", "init", "-q", str(self.homes / u / "lane" / "refmatrix")],
                           check=True)
            (self.homes / u / ".venv-lane").symlink_to(Path(sys.prefix))
            (self.homes / u / "tmp").mkdir()

    def run(self, repo: Path, ref: str, name: str, *args: str, group: str,
            runner: "str | None" = None,
            guards: "str | None" = None, script: Path = _LOCAL_LANE,
            extra_env: "dict[str, str] | None" = None) -> "subprocess.CompletedProcess":
        env = {k: v for k, v in os.environ.items()
               if k not in ("LANE_GROUP", "LANE_RUNNER", "LANE_MAX_PER_REPO", "LANE_GUARDS",
                            "MINI_LANE_SLOTS", "MINI_LANE_VENV", "MINI_LANE_WAIT_S",
                            "LANE_FALLBACK_FROM", "LANE_FALLBACK_WAITED")}
        env["PATH"] = f"{self.bindir}{os.pathsep}{env.get('PATH', '')}"
        # Never the real sudo: with it, a FULL call would take the real full-suite slot.
        assert shutil.which("sudo", path=env["PATH"]) == str(self.bindir / "sudo")
        env.update(LANE_GROUP=group, LANE_HOLD_ROOT=str(self.holds), LOCAL_LANE_WAIT_S="0")
        if runner is not None:
            env["LANE_RUNNER"] = runner
        if guards is not None:
            env["LANE_GUARDS"] = guards
        env.update(extra_env or {})
        try:
            return subprocess.run([str(script), str(repo), ref, name, *args],
                                  capture_output=True, text=True, env=env,
                                  timeout=_LANE_HANG_GUARD_S)
        except subprocess.TimeoutExpired as e:
            pytest.fail(f"{script.name} {name} hung past {_LANE_HANG_GUARD_S} s (hang guard): "
                        f"{(e.stdout or b'')[-3000:]!r}")

    def calls(self) -> "list[list[str]]":
        return [p.read_bytes().decode().split("\0")[:-1] for p in sorted(self.rec.iterdir())]

    def slot_calls(self) -> "list[tuple[str, str]]":
        """(slot user, the command its `bash -c` got) for each `sudo -u` call."""
        return [(c[c.index("-u") + 1], c[-1]) for c in self.calls() if "-u" in c]

    def root_calls(self) -> "list[list[str]]":
        return [c for c in self.calls() if "-u" not in c]

    def runs_dir(self, user: str) -> Path:
        return self.homes / user / "lane" / "runs.noindex"


def _review(repo: Path) -> Path:
    return repo / "workflow" / "review-output"


@pytest.mark.parametrize("fixture_file,rc,listed", [
    ("tests/test_trivial.py", 0, []),
    ("tests/test_fail.py", 1, []),
    ("tests/test_dirty.py", 0, ["?? tests/dirt.txt"]),
], ids=["clean", "failing", "dirty"])
def test_the_full_runner_mode_runs_the_runner_in_the_slot_and_brings_its_run_back(
        lane_repo, tmp_path, fixture_file, rc, listed):
    """#r9 item 3: the runner command reaches the slot; the run directory and the status
    record come back; the lane exits with the runner's code. The status covers R7.4's paths
    only: `tests/dirt.txt` is listed, the top-level file and the slot's own `.venv-eval` link
    are not. Its first line names the sha and says the status was taken, so an empty status
    is never read as a missing one."""
    repo, sha = lane_repo
    slots = _Slots(tmp_path)
    name = f"full-{Path(fixture_file).stem}"
    r = slots.run(repo, sha, name, "--files", fixture_file, group="FULL", runner="ptest")
    out = r.stdout + r.stderr
    assert r.returncode == rc, f"exit {r.returncode}, the runner's would be {rc}:\n{out[-3000:]}"
    assert [u for u, _ in slots.slot_calls()] == ["rmxtest7"], slots.calls()
    cmd = slots.slot_calls()[0][1]
    assert f"scripts/ptest.sh --name {name} --files {fixture_file}" in cmd, cmd
    assert "-m pytest" not in cmd, f"the slot ran plain pytest:\n{cmd}"
    rd = _review(repo) / name
    summary = (rd / "summary.txt").read_text()
    assert f"sha {sha}" in summary, summary
    assert os.path.realpath(slots.runs_dir("rmxtest7")) in summary, \
        f"the run was not in the slot's worktree:\n{summary}"
    status = (rd / "worktree-status.txt").read_text().splitlines()
    assert status and "status taken" in status[0] and f"sha {sha}" in status[0], status
    assert status[1:] == listed, f"worktree status over {_STATUS_PATHS}: {status}"
    assert (_review(repo) / f"{name}.log").is_file(), "the runner's log did not come back"
    assert list(slots.runs_dir("rmxtest7").iterdir()) == [], "the slot's worktree was left"


@pytest.mark.parametrize("case", ["no-run-dir", "status-fails", "copy-fails"])
def test_a_full_runner_run_that_cannot_bring_its_record_back_did_not_complete(
        lane_repo, tmp_path, case):
    """#r9 item 3: 'a copy that fails or a status that cannot be taken is a non-zero exit with
    DID NOT COMPLETE and the reason on stderr' (exit 3), whatever the runner exited. Three
    real causes: the runner refuses (no run directory is made), the suite breaks the worktree's
    git file (no status can be taken), and the destination cannot be written (the copy back
    fails)."""
    repo, sha = lane_repo
    if case == "copy-fails":
        repo = tmp_path / "ro-repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(lane_repo[0]), str(repo)],
                       check=True)
        _review(repo).mkdir(parents=True)
        _review(repo).chmod(0o555)
    files = {"no-run-dir": "tests/no_such_test.py", "status-fails": "tests/test_break_gitfile.py",
             "copy-fails": "tests/test_trivial.py"}[case]
    slots = _Slots(tmp_path)
    try:
        r = slots.run(repo, sha, f"dnc-{case}", "--files", files, group="FULL", runner="ptest")
    finally:
        if case == "copy-fails":
            _review(repo).chmod(0o755)
    assert [u for u, _ in slots.slot_calls()] == ["rmxtest7"], slots.calls()
    assert r.returncode == 3, f"exit {r.returncode}:\n{(r.stdout + r.stderr)[-3000:]}"
    assert "DID NOT COMPLETE" in r.stderr, r.stderr[-3000:]


@pytest.mark.parametrize("group,runner,extra,why", [
    ("A", "ptest", (), "LANE_RUNNER"),
    ("B", "ptest", (), "LANE_RUNNER"),
    ("FULL", "pytest-xdist", (), "LANE_RUNNER"),
    ("FULL", "ptest", ("--name", "other"), "--name"),
    ("FULL", "ptest", ("existing",), "exists"),
], ids=["group-A", "group-B", "unknown-runner", "caller-name", "run-dir-exists"])
def test_the_runner_mode_is_refused_before_any_slot_starts(lane_repo, tmp_path, group, runner,
                                                            extra, why):
    """#r9 item 3: `LANE_RUNNER` with group A or B is refused, and so is a runner the lane does
    not know. In the FULL runner mode the lane names the run, so a caller's `--name` is refused,
    and an existing `workflow/review-output/<log-name>/` is never merged into."""
    repo, sha = lane_repo
    name = f"refused-{group}-{runner}-{len(extra)}"
    args = ["--files", "tests/test_trivial.py"]
    if extra == ("existing",):
        (_review(repo) / name).mkdir(parents=True)
    else:
        args += list(extra)
    slots = _Slots(tmp_path)
    r = slots.run(repo, sha, name, *args, group=group, runner=runner)
    assert r.returncode == 2 and "DID NOT RUN" in r.stderr, \
        f"exit {r.returncode}:\n{(r.stdout + r.stderr)[-3000:]}"
    assert why in r.stderr, r.stderr
    assert slots.calls() == [], f"a slot was started: {slots.calls()}"


@pytest.mark.parametrize("group,user", [("A", "rmxtest1"), ("FULL", "rmxtest7")])
def test_without_a_runner_the_slot_runs_plain_pytest_as_before(lane_repo, tmp_path, group, user):
    """#r9 item 3: 'Without `LANE_RUNNER`, `LANE_GROUP=FULL` runs plain pytest as today, and
    groups A and B are unchanged': the slot's command is the plain pytest one (the caller's
    `-q` dropped, bug-341), only the log comes back, and the exit is pytest's."""
    repo, sha = lane_repo
    slots = _Slots(tmp_path)
    name = f"plain-{group}"
    r = slots.run(repo, sha, name, "-q", "tests/test_trivial.py", group=group)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    assert [u for u, _ in slots.slot_calls()] == [user], slots.calls()
    cmd = slots.slot_calls()[0][1]
    assert "-m pytest -q -p no:cacheprovider tests/test_trivial.py" in cmd, cmd
    assert "ptest.sh" not in cmd and "worktree-status" not in cmd, cmd
    log = (_review(repo) / f"{name}.log").read_text().splitlines()
    assert log[-1] == "exit 0" and any("1 passed" in ln for ln in log), log[-5:]
    assert not (_review(repo) / name).exists(), "a run directory came back from a plain run"
    assert [c[-1] for c in slots.root_calls()] == [f"/Users/{user}/lane/logs/{name}.log"], \
        slots.root_calls()


_GUARD_CASE = '''"""bug-417 fixture: a marked repo-wide guard, and an unmarked test beside it."""
import pytest


@pytest.mark.repo_guard("code")
def test_reads_the_tree():
    pass


def test_not_a_guard():
    pass
'''


_TRIVIAL_NODE = "tests/test_trivial.py::test_nothing"
_GUARDS_LINE_NODE = "# local-lane repo guards added: 0 (node-only run: not a verify run)"
_GUARDS_LINE_FILTERED = "# local-lane repo guards added: 0 (filtered run: not a verify run)"
# L608 (0940-CF1): `LANE_GUARDS=0` is a task run's one opt-out, and line 2 says so. The note is
# the one text both lanes print after their `repo guards added: 0`
# (`test_every_verify_lane_runs_the_repo_guards_by_default` reads it in lane-mini.sh).
_OPT_OUT_NOTE = " (LANE_GUARDS=0: the run opted out)"
_GUARDS_LINE_OPT_OUT = "# local-lane repo guards added: 0" + _OPT_OUT_NOTE


def _branch_repo(root: Path, cases: "dict[str, str]", change: str) -> "tuple[Path, str, str]":
    """A throwaway checkout with `cases` (tests/<name>: text) committed on master and a task
    branch whose one commit adds `change`, so the lanes' diff mode has a branch to read:
    (tree, master's sha, the task's sha). `src` is a link to this checkout's (`sht.build`), so
    `change` is never under it."""
    assert not change.startswith("src/"), "src/ is this checkout's own, through a link"
    tree = sht.build(root, {"test_trivial.py": "case_trivial", "test_plain_case.py": "case_trivial"})
    (tree / ".venv-eval").unlink()
    for name, text in cases.items():
        (tree / "tests" / name).write_text(text)
    _git(tree, "init", "-q", "-b", "master")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "guard fixture")
    base = _git(tree, "rev-parse", "HEAD")
    _git(tree, "checkout", "-q", "-b", "task")
    (tree / change).parent.mkdir(parents=True, exist_ok=True)
    (tree / change).write_text("# the task's change\n")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "the task's change")
    return tree, base, _git(tree, "rev-parse", "HEAD")


def _guards_line(why: str, added: int, lane: str = "local") -> str:
    return f"# {lane}-lane repo guards added: {added} by scripts/repo-guards.py ({why})"


@pytest.mark.parametrize("named,guards,change,added,tally,why", [
    (("tests/test_trivial.py",), None, "scripts/touch.sh", True, "2 passed", "diff"),
    (("tests/test_trivial.py",), None, "docs/touch.md", False, "1 passed", "diff"),
    (("tests/test_trivial.py",), "all", "docs/touch.md", True, "2 passed", "all"),
    (("tests/test_trivial.py",), "0", "scripts/touch.sh", False, "1 passed", _GUARDS_LINE_OPT_OUT),
    (("tests/test_trivial.py", "tests/test_guard_case.py"), None, "scripts/touch.sh", False,
     "3 passed", "diff"),
    ((_TRIVIAL_NODE, "-x"), "all", "scripts/touch.sh", False, "1 passed", _GUARDS_LINE_NODE),
    ((_TRIVIAL_NODE, "tests/test_plain_case.py"), "all", "scripts/touch.sh", True, "3 passed",
     "all"),
    (("tests/test_trivial.py", "-k", "nothing"), "all", "scripts/touch.sh", False, "1 passed",
     _GUARDS_LINE_FILTERED),
], ids=["code-diff-takes-the-code-guard", "text-diff-leaves-it-out", "all", "opt-out",
        "guard-file-named", "node-only", "node-and-file", "filtered"])
def test_a_slot_run_carries_every_marked_repo_guard(tmp_path, named, guards, change, added,
                                                     tally, why):
    """chg-guards (amends L608 / L609's "every guard on the final run": a guarded run took
    14-19 min): with `LANE_GUARDS` unset a run carries the marked guards the branch's diff can
    turn red (`scripts/repo-guards.py`, by each guard's labels): a `code` guard comes with a
    code change (`scripts/touch.sh`) and stays out of a text-only one (`docs/touch.md`).
    `LANE_GUARDS=all` carries every guard whatever the diff; `LANE_GUARDS=0` none, and line 2
    says so. Line 2 names the diff base, the count and why. `2db3faf3`: every guard, whatever
    the diff. bug-417: a guard whose file the run already names is not passed twice.
    Amendment 3: a run whose args name no whole file (node ids only: a red, mutant or
    seen-failing run, seconds long) gets none, and the log's second line says why; a run that
    names one file beside node ids is a file run and gets them. bsd-0900's confirm S1: a file
    run with `-k`, `-m`, `--deselect` or `--ignore` gets none and says it is not a verify run."""
    tree, base, sha = _branch_repo(tmp_path / "repo", {"test_guard_case.py": _GUARD_CASE}, change)
    slots = _Slots(tmp_path)
    name = f"guards-{len(named)}-{int(added)}-{guards or 'diff'}"
    r = slots.run(tree, sha, name, *named, group="A", guards=guards)
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    cmd = slots.slot_calls()[0][1]
    node = "tests/test_guard_case.py::test_reads_the_tree"
    assert (node in cmd) is added, f"guard node {'missing from' if added else 'added to'}: {cmd}"
    already = int("tests/test_guard_case.py" in named)
    chosen = int(added) + already
    line2 = {"diff": _guards_line(f"diff {base[:8]}..{sha[:8]}: 1 paths changed "
                                  f"({'code' if change.startswith('scripts') else 'process'}); "
                                  f"{chosen} of 1 marked guards, {already} already named",
                                  int(added)),
             "all": _guards_line(f"LANE_GUARDS=all: every guard, 1 of 1 marked guards, "
                                 f"{already} already named", int(added))}.get(why, why)
    log = (_review(tree) / f"{name}.log").read_text().splitlines()
    assert log[1] == line2, f"log line 2: {log[1]!r}, want {line2!r}"
    assert log[-1] == "exit 0" and any(tally in ln for ln in log), log[-5:]


@pytest.mark.parametrize("script", ["lane-local.sh", "lane-mini.sh"])
def test_a_guard_mode_the_lanes_do_not_know_is_refused(tmp_path, script):
    """chg-guards: `LANE_GUARDS` is unset (by the diff), `all` or `0`; any other value (the old
    `LANE_GUARDS=1` opt-in among them) is refused before a slot or the mini is reached, exit 2,
    DID NOT RUN, so a typo never runs as some other mode. Only `sudo` and `ssh` are faked."""
    tree, _base, sha = _branch_repo(tmp_path / "repo", {}, "docs/touch.md")
    slots_ = _Slots(tmp_path)
    rec = tmp_path / "ssh-calls"
    rec.mkdir()
    ssh = slots_.bindir / "ssh"
    ssh.write_text(_FAKE_SSH.replace("@REC@", str(rec)).replace("@BARE@", str(tmp_path / "no")))
    ssh.chmod(0o755)
    r = slots_.run(tree, sha, "bad-mode", "tests/test_trivial.py", group="A", guards="1",
                   script=_REPO / "scripts" / script)
    assert r.returncode == 2 and "DID NOT RUN" in r.stderr and "not a mode" in r.stderr, \
        (r.returncode, r.stderr[-2000:])
    assert slots_.calls() == [] and list(rec.iterdir()) == [], "a slot or the mini was reached"


_FAILING_GUARD = '''"""0940-CF1 fixture: a marked repo-wide guard that fails, as bug-701's did on master."""
import pytest


@pytest.mark.repo_guard("code")
def test_guard_fails():
    assert False, "planted repo guard failure"
'''


def test_a_task_run_fails_on_a_failing_repo_guard(tmp_path):
    """L608 (0940-CF1; the PATTERN's sightings bug-416, bug-699, bug-701, 634-B2): a task run
    (its own file named, `LANE_GUARDS` unset, a code change: `scripts/touch.sh`) carries the marked
    `code` guards, so a change that
    turns one red fails the task's own run, which names the guard, instead of merging green and
    leaving master red until the release's full suite. `28075b0f`: the run added no guard and
    exited 0."""
    tree, base, sha = _branch_repo(tmp_path / "repo", {"test_guard_fail.py": _FAILING_GUARD},
                                   "scripts/touch.sh")
    slots = _Slots(tmp_path)
    r = slots.run(tree, sha, "guards-failing", "tests/test_trivial.py", group="A")
    log = (_review(tree) / "guards-failing.log").read_text().splitlines()
    assert r.returncode != 0, (
        f"a task run passed over a failing repo guard: exit {r.returncode}, line 2 {log[1]!r}")
    want = _guards_line(f"diff {base[:8]}..{sha[:8]}: 1 paths changed (code); 1 of 1 marked "
                        "guards, 0 already named", 1)
    assert log[1] == want, f"log line 2: {log[1]!r}, want {want!r}"
    assert any("FAILED tests/test_guard_fail.py::test_guard_fails" in ln for ln in log), log[-8:]
    assert log[-1] == "exit 1" and any("1 failed, 1 passed" in ln for ln in log), log[-5:]


_UNPARSABLE_GUARD = "import pytest\n\n\n@pytest.mark.repo_guard\ndef test_broken(:\n    pass\n"


def test_a_run_whose_repo_guards_cannot_be_listed_does_not_run(tmp_path):
    """bug-417 (bsd-0900's confirm: the lane-level refusal no test held): when the marked
    guards at the run's sha cannot be listed (here a marked file that does not parse), the lane
    starts no slot, exits 2 with DID NOT RUN, and the helper names the file; it never runs a
    verify set without its guards. The lane resolves the sha before the guard step (a bad ref
    stops at `bad ref`), so an unlistable guard is how this refusal is reached.
    `1fc098e9`: refused with a traceback that names no file."""
    tree = sht.build(tmp_path / "repo", {"test_trivial.py": "case_trivial"})
    (tree / ".venv-eval").unlink()
    (tree / "tests" / "test_broken_guard.py").write_text(_UNPARSABLE_GUARD)
    _git(tree, "init", "-q")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "an unparsable marked guard")
    sha = _git(tree, "rev-parse", "HEAD")
    slots = _Slots(tmp_path)
    r = slots.run(tree, sha, "guards-unlisted", "tests/test_trivial.py", group="A",
                  guards="all")
    assert r.returncode == 2 and "DID NOT RUN" in r.stderr, \
        f"exit {r.returncode}:\n{(r.stdout + r.stderr)[-3000:]}"
    assert "repo-guards: tests/test_broken_guard.py does not parse at" in r.stderr, r.stderr
    assert slots.slot_calls() == [], f"a slot was started: {slots.calls()}"


# ---- bug-720: a busy mini falls back to a local slot ------------------------------------------

_FAKE_SSH = r'''#!/bin/bash
# fake ssh (tests/test_test_lanes.py, bug-720; workflow/test_mock_registry.md): records each
# call's argv (NUL-separated, one file per call). `true` (the reachability probe) succeeds; a
# git push's receive-pack runs against a local bare repo; a slot's `bash -s` finds every slot
# busy (exit 75, lockf -t 0's EX_TEMPFAIL), its script kept beside the calls as <rec>.stdin-<n>.
# Anything else is refused.
REC=@REC@
BARE=@BARE@
n=$(ls "$REC" | wc -l | tr -d ' ')
printf '%s\0' "$@" > "$REC/ssh-$(printf %03d "$n")"
while [ $# -gt 0 ]; do
  case "$1" in
    -o|-p|-i|-l) shift 2 ;;
    -*) shift ;;
    *) break ;;
  esac
done
shift
cmd="$*"
case "$cmd" in
  true) exit 0 ;;
  *git-receive-pack*) exec git receive-pack "$BARE" ;;
  "bash -s") cat > "$REC.stdin-$n"; exit 75 ;;
esac
echo "fake ssh: unexpected command: $cmd" >&2
exit 1
'''

_FALLBACK_HEAD = " fallback=mini: both mini verify slots busy for 0s (bug-720)"


@pytest.mark.parametrize("slots,falls_back", [(None, True), ("3", False)],
                         ids=["verify-slots-fall-back", "named-slots-do-not"])
def test_a_busy_mini_falls_back_to_a_local_slot(tmp_path, slots, falls_back):
    """bug-720 (seen 3, 2026-12-08): with both mini verify slots busy, `lane-mini.sh` waited up to
    an hour (`MINI_LANE_WAIT_S`, default 3600) and never fell back, while local slots sat free.
    Now, past its short wait (here 0 s), it runs `lane-local.sh` with the caller's args, says so
    on stderr and on the local log's head line, and the local run's exit is its own. A caller
    that names its slots (`MINI_LANE_SLOTS`, the nightly) does not fall back: exit 4, DID NOT
    RUN, no local slot started. Only process boundaries are faked: `ssh` (every slot busy) and
    `sudo` (the local slots)."""
    tree = sht.build(tmp_path / "repo", {"test_trivial.py": "case_trivial"})
    (tree / ".venv-eval").unlink()
    _git(tree, "init", "-q")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "mini fallback fixture")
    sha = _git(tree, "rev-parse", "HEAD")
    slots_ = _Slots(tmp_path)
    rec, bare = tmp_path / "ssh-calls", tmp_path / "mirror.git"
    rec.mkdir()
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    ssh = slots_.bindir / "ssh"
    ssh.write_text(_FAKE_SSH.replace("@REC@", str(rec)).replace("@BARE@", str(bare)))
    ssh.chmod(0o755)
    extra = {"MINI_LANE_WAIT_S": "0"}
    if slots is not None:
        extra["MINI_LANE_SLOTS"] = slots
    r = slots_.run(tree, sha, "mini-fallback", "tests/test_trivial.py", "-q", group="A",
                   guards="0", script=_MINI_LANE, extra_env=extra)
    tried = sorted({c.split("\0")[c.split("\0").index("bash -s") - 1]
                    for c in (p.read_text() for p in rec.iterdir()) if "bash -s" in c})
    if not falls_back:
        assert r.returncode == 4 and "DID NOT RUN" in r.stderr, (r.returncode, r.stderr[-2000:])
        assert tried == ["rmxtest3@mini"], tried
        assert slots_.slot_calls() == [], f"a named-slot run fell back: {slots_.calls()}"
        return
    assert tried == ["rmxtest1@mini", "rmxtest2@mini"], tried
    assert "falling back to scripts/lane-local.sh" in r.stderr, r.stderr[-2000:]
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    assert [u for u, _ in slots_.slot_calls()] == ["rmxtest1"], slots_.calls()
    log = (_review(tree) / "mini-fallback.log").read_text().splitlines()
    # the fake sudo runs the slot as the test's own user, so `whoami` on the head line is not the slot
    assert log[0].startswith("# local-lane slot=") and log[0].endswith(_FALLBACK_HEAD), \
        f"head line: {log[0]!r}"
    assert log[1] == _GUARDS_LINE_OPT_OUT, log[1]
    assert log[-1] == "exit 0" and any("1 passed" in ln for ln in log), log[-5:]


def test_the_nightly_carries_every_repo_guard(tmp_path):
    """chg-guards item 3: a task run carries only the guards its diff can turn red, so the
    nightly (`scripts/nightly-suite.sh`, the mini's `rmxtest3`) runs master with
    `LANE_GUARDS=all` and line 2 of its log says so: drift no diff touched shows within a day.
    Run through the nightly's entry point; only `ssh` is faked (every slot busy: the script the
    mini slot would run is kept), so the nightly writes its "Did not run" note and exits 3.
    `2db3faf3`: the nightly passed no mode, and line 2 read as a diff of master with itself."""
    tree, base, _sha = _branch_repo(tmp_path / "repo", {"test_guard_case.py": _GUARD_CASE},
                                    "docs/touch.md")
    slots_ = _Slots(tmp_path)
    rec, bare = tmp_path / "ssh-calls", tmp_path / "mirror.git"
    rec.mkdir()
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    ssh = slots_.bindir / "ssh"
    ssh.write_text(_FAKE_SSH.replace("@REC@", str(rec)).replace("@BARE@", str(bare)))
    ssh.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LANE_", "MINI_LANE_",
                                                                     "NIGHTLY_"))}
    env.update(PATH=f"{slots_.bindir}{os.pathsep}{env.get('PATH', '')}", LANE_GROUP="A",
               LANE_HOLD_ROOT=str(slots_.holds), NIGHTLY_REPO=str(tree), NIGHTLY_WAIT_S="0")
    r = subprocess.run([str(_REPO / "scripts" / "nightly-suite.sh")], capture_output=True,
                       text=True, env=env, timeout=_LANE_HANG_GUARD_S)
    assert r.returncode == 3 and "Did not run" in r.stderr, (r.returncode, r.stderr[-2000:])
    sent = [p.read_text() for p in sorted(tmp_path.glob("ssh-calls.stdin-*"))]
    assert sent, f"no slot script reached the mini: {sorted(p.name for p in rec.iterdir())}"
    want = _guards_line("LANE_GUARDS=all: every guard, 1 of 1 marked guards, 1 already named", 0,
                        "mini")
    assert f'echo "{want}"' in sent[0], [ln for ln in sent[0].splitlines() if "guards" in ln]
    assert f"sha={base}" in sent[0] or base in sent[0], "the nightly did not run master"


def test_a_local_run_refuses_fallback_knobs_it_did_not_get_from_the_mini(tmp_path):
    """bug-720: `LANE_FALLBACK_FROM` / `LANE_FALLBACK_WAITED` are lane-mini.sh's to set; a value
    it would never write (here a wait that is not a number) is refused before any slot starts,
    so the head line's note cannot carry text from the caller."""
    tree = sht.build(tmp_path / "repo", {"test_trivial.py": "case_trivial"})
    (tree / ".venv-eval").unlink()
    _git(tree, "init", "-q")
    _git(tree, "add", "-A")
    _git(tree, "commit", "-q", "-m", "fallback knob fixture")
    sha = _git(tree, "rev-parse", "HEAD")
    slots_ = _Slots(tmp_path)
    r = slots_.run(tree, sha, "bad-knob", "tests/test_trivial.py", group="A", guards="0",
                   extra_env={"LANE_FALLBACK_FROM": "mini", "LANE_FALLBACK_WAITED": "2m; x"})
    assert r.returncode == 2 and "DID NOT RUN" in r.stderr, (r.returncode, r.stderr[-2000:])
    assert slots_.slot_calls() == [], slots_.calls()


@pytest.mark.repo_guard("code")
def test_the_mini_lane_waits_briefly_by_default():
    """bug-720: `lane-mini.sh`'s default `MINI_LANE_WAIT_S` is short (at most 300 s) so a busy
    mini falls back to a local slot before an agent's Bash call or patience runs out; the
    nightly names its own wait. A behaviour test would sit out the default, so this reads the
    one default (CLAUDE.md `#test-discipline` rule 5: a guard on a stated rule). Planted:
    the old 3600 s default fires it."""
    pat = re.compile(r"\$\{MINI_LANE_WAIT_S:-(\d+)\}")

    def defaults(text: str) -> "list[int]":
        return [int(v) for v in pat.findall(text)]

    code = _MINI_LANE.read_text(encoding="utf-8")
    planted = code.replace(f"MINI_LANE_WAIT_S:-{defaults(code)[0]}}}", "MINI_LANE_WAIT_S:-3600}")
    assert defaults(planted) == [3600] and not all(v <= 300 for v in defaults(planted)), \
        "the guard cannot fire"
    assert len(defaults(code)) == 1 and defaults(code)[0] <= 300, \
        f"lane-mini.sh's default MINI_LANE_WAIT_S: {defaults(code)}"


def _lanes_without_guards(scripts: "dict[str, str]") -> "list[str]":
    """Every verify lane (`scripts/lane-*.sh` that runs pytest: CLAUDE.md `#test-discipline`
    rule 9's two) that does not add the marked repo-wide guards through `repo-guards.py`."""
    return sorted(n for n, t in scripts.items()
                  if n.startswith("lane-") and "m pytest" in t and "repo-guards.py" not in t)


@pytest.mark.repo_guard("code")
def test_every_verify_lane_adds_the_marked_repo_guards():
    """bug-417: both verify lanes take the guard list from the one helper; a lane script that
    runs pytest without it is named (planted: lane-mini.sh with the call removed).
    `fbc1ad46`: neither lane adds them."""
    scripts = {p.name: p.read_text(encoding="utf-8")
               for p in sorted((_REPO / "scripts").glob("*.sh"))}
    lanes = {n for n, t in scripts.items() if n.startswith("lane-") and "m pytest" in t}
    assert lanes == {"lane-local.sh", "lane-mini.sh"}, lanes
    planted = dict(scripts, **{"lane-mini.sh": scripts["lane-mini.sh"].replace(
        "repo-guards.py", "repo-guards-gone.py")})
    assert "lane-mini.sh" in _lanes_without_guards(planted), "the guard cannot fire"
    assert _lanes_without_guards(scripts) == [], (
        f"verify lanes that do not add the marked repo-wide guards: {_lanes_without_guards(scripts)}")


# A `[ ... ]` test of LANE_GUARDS in a lane script: its `${LANE_GUARDS:-<default>}`, the operator
# and the value it is compared with.
_LANE_GUARDS_TEST = re.compile(
    r'"?\$\{?LANE_GUARDS(?::-([^}"]*))?\}?"?\s*(!=|==|=)\s*"?([^"\s\]]*)"?')


# The values a lane compares `LANE_GUARDS` with (chg-guards): `0` (none) and `all` (every
# guard); unset is the diff mode.
_GUARD_MODES = ("0", "all")


def _lanes_keeping_the_opt_in(scripts: "dict[str, str]") -> "list[str]":
    """L608 (0940-CF1): each verify lane whose code (comment lines dropped) does not run the
    repo guards by default with `LANE_GUARDS=0` as the one opt-out: a `LANE_GUARDS` test that
    compares with anything but `0` or `all` (the old `= 1` opt-in), a `${LANE_GUARDS:-0}`
    default, no `LANE_GUARDS` test at all, or no line-2 opt-out note (`_OPT_OUT_NOTE`)."""
    bad = []
    for name in ("lane-local.sh", "lane-mini.sh"):
        code = "\n".join(ln for ln in scripts[name].splitlines()
                         if not ln.lstrip().startswith("#"))
        tests = _LANE_GUARDS_TEST.findall(code)
        if not tests:
            bad.append(f"{name}: no LANE_GUARDS=0 opt-out")
        bad += [f"{name}: LANE_GUARDS test {op} {value!r} (default {default!r})"
                for default, op, value in tests if value not in _GUARD_MODES or default == "0"]
        if _OPT_OUT_NOTE not in code:
            bad.append(f"{name}: no line-2 opt-out note {_OPT_OUT_NOTE!r}")
    return bad


@pytest.mark.repo_guard("code")
def test_every_verify_lane_runs_the_repo_guards_by_default():
    """L608 (0940-CF1): `scripts/lane-mini.sh` makes the same default as `lane-local.sh`, whose
    behaviour `test_a_slot_run_carries_every_marked_repo_guard` and
    `test_a_task_run_fails_on_a_failing_repo_guard` run; the mini cannot run here, so this reads
    both scripts' `LANE_GUARDS` tests (CLAUDE.md `#test-discipline` rule 5: a guard on the
    stated rule). Planted must-fail copies: each script with the old opt-in test added
    (`= 1`, `!= 1`), with every `LANE_GUARDS` test removed, and without the opt-out note.
    `28075b0f`: both scripts add guards only on `LANE_GUARDS=1`."""
    scripts = {n: (_REPO / "scripts" / n).read_text(encoding="utf-8")
               for n in ("lane-local.sh", "lane-mini.sh")}
    old_opt_in = {"lane-local.sh": 'elif [ "${LANE_GUARDS:-}" != 1 ]; then :\n',
                  "lane-mini.sh": 'if [ "${LANE_GUARDS:-}" = 1 ]; then :; fi\n'}
    for name, line in old_opt_in.items():
        planted = dict(scripts, **{name: scripts[name] + "\nif false; then :\n" + line + "fi\n"})
        assert any(b.startswith(f"{name}: LANE_GUARDS test")
                   for b in _lanes_keeping_the_opt_in(planted)), f"cannot fire on {name}'s opt-in"
        gone = dict(scripts, **{name: _LANE_GUARDS_TEST.sub('"$X" = 0', scripts[name])})
        assert f"{name}: no LANE_GUARDS=0 opt-out" in _lanes_keeping_the_opt_in(gone), \
            f"cannot fire on {name} without an opt-out"
        mute = dict(scripts, **{name: scripts[name].replace(_OPT_OUT_NOTE, " (opted out)")})
        assert f"{name}: no line-2 opt-out note {_OPT_OUT_NOTE!r}" in \
            _lanes_keeping_the_opt_in(mute), f"cannot fire on {name} without the note"
    assert _lanes_keeping_the_opt_in(scripts) == [], (
        "verify lanes that do not run the repo guards by default (LANE_GUARDS=0 the one "
        f"opt-out): {_lanes_keeping_the_opt_in(scripts)}")


# ---- the nightly full suite's E-line comparison (L559, scripts/nightly_compare.py) -----------

_NIGHTLY_COMPARE = _REPO / "scripts" / "nightly_compare.py"


def _suite_log(slot_wt: str, failures: "dict[str, list[str]]", nested: bool = False) -> str:
    """A plain `pytest -q` lane log as lane-mini.sh copies it back: one FAILURES section per
    failed test (its traceback and E lines), the short summary naming each node id with no
    message (cut to 80 columns, as in full-0901), and the bare tally. `nested` puts a fixture
    suite's own FAILURES section into the first report's captured output."""
    out = [f"# mini-lane slot=rmxtest3 sha={'a' * 40} host=mini", "# mini-lane repo guards added: 0",
           "." * 40 + " [100%]"]
    if failures:
        out.append("=" * 35 + " FAILURES " + "=" * 35)
        for i, (node, body) in enumerate(failures.items()):
            out.append(f"_____ {'.'.join(node.split('::')[1:])} _____")
            out += ["", "    def test_it():", ">       assert False"]
            out += [ln.replace("<WT>", slot_wt) for ln in body]
            out += ["", f"{node.split('::')[0]}:7: AssertionError"]
            if nested and i == 0:
                out += ["----- Captured stdout call -----", "=" * 10 + " FAILURES " + "=" * 10,
                        "_____ test_inner _____", "E   AssertionError: the fixture suite's own",
                        "=" * 10 + " short test summary info " + "=" * 10,
                        "FAILED tests/fixtures/x.py::test_inner"]
    out.append("=" * 25 + " short test summary info " + "=" * 25)
    out += [f"FAILED {node}" for node in failures]
    out += [f"{len(failures)} failed, 7000 passed in 5600.00s (1:33:20)", "exit 1"]
    return "\n".join(out) + "\n"


_A = "tests/test_alpha.py::TestBeta::test_gamma[p-1]"
_B = "tests/test_delta.py::test_epsilon"


@pytest.mark.parametrize("prev,cur,cls,node", [
    ({}, {_A: ["E       AssertionError: drift"]}, "new", _A),
    ({_A: ["E       AssertionError: drift"]}, {}, "gone", _A),
    ({_A: ["E       AssertionError: no memory dir under <WT>/src", "E       assert None"]},
     {_A: ["E       AssertionError: no memory dir under <WT>/src", "E       assert 0"]},
     "unchanged", _A),
    ({_A: ["E       AssertionError: 3 traces"]}, {_A: ["E       AssertionError: 4 traces"]},
     "changed", _A),
], ids=["new", "gone", "unchanged", "changed-e-line"])
def test_the_nightly_comparison_classes_each_failure_by_its_e_line(tmp_path, prev, cur, cls,
                                                                   node):
    """L559: the nightly .md lists each failure of tonight's log against the previous nightly
    log by (node id, phase) and E line (`conftest.e_line`: the first `E ` line of the report),
    through the helper's CLI as scripts/nightly-suite.sh calls it. Both logs also carry `_B`
    with one E line and a different lane worktree each night (rmxtest3's
    ~/lane/runs/nightly-<date>.XXXX): `unchanged` both times, never `changed`. The first report
    of tonight's log carries a fixture suite's own FAILURES section in its captured output."""
    common = {_B: ["E       FileNotFoundError: <WT>/tests/fixtures/x.md"]}
    prev_log, cur_log, md = tmp_path / "prev.log", tmp_path / "cur.log", tmp_path / "n.md"
    prev_wt = "/Users/rmxtest3/lane/runs/nightly-2026-12-06.Ab1Z"
    cur_wt = "/Users/rmxtest3/lane/runs/nightly-2026-12-07.q9Xe"
    prev_log.write_text(_suite_log(prev_wt, {**prev, **common}))
    cur_log.write_text(_suite_log(cur_wt, {**cur, **common}, nested=True))
    r = subprocess.run([sys.executable, str(_NIGHTLY_COMPARE), "--log", str(cur_log), "--prev",
                        str(prev_log), "--sha", "a" * 40, "--stamp", "2026-12-07", "--out",
                        str(md), "--slot", "rmxtest3@mini"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    text = md.read_text(encoding="utf-8")
    listed = {}
    for c in ("new", "changed", "gone", "unchanged"):
        part = text.split(f"{{#{c}}}", 1)[1].split("\n## ", 1)[0]
        listed[c] = {ln.split("`")[1] for ln in part.splitlines() if ln.startswith("- `")}
    want = {c: set() for c in listed}
    want[cls].add(node)
    want["unchanged"].add(_B)
    assert listed == want, text
    # the .md quotes the log's own E line (the worktree as that night's log wrote it)
    e = (cur[node][0].replace("<WT>", cur_wt) if node in cur
         else prev[node][0].replace("<WT>", prev_wt)).strip()
    assert f"- `{node}` [call]: `{e}`" in text, text
    if cls == "changed":
        assert f"(was: `{prev[node][0].strip()}`)" in text, text
    assert f"{len(cur) + 1} failed, 7000 passed in 5600.00s (1:33:20)" in text, text
    n = {c: len(v) for c, v in want.items()}
    assert (f"{n['new']} new, {n['changed']} changed, {n['gone']} gone, "
            f"{n['unchanged']} unchanged") in r.stdout, r.stdout
