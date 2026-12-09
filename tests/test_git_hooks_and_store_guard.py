"""The git hooks in throwaway worktrees and the store write control point that refuses a git-tracked
catalog, with the catalog-opener census (bug-212).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 7 round, bug and task files; each
section below the first is headed by the file it came from.

bug-212: the 0.82.0 git hooks fail loudly, but in throwaway worktrees the loudness is a crash
dump, and some of the "errors" are not errors at all.

WHY. Seen 2026-11-11 committing through throwaway worktrees (`git worktree add /tmp/x main;
git -C /tmp/x commit ...; git worktree remove /tmp/x`) in fleet repos carrying the 0.82.0 hooks
(`hooks.GIT_HOOK_SCRIPTS`). 0.82.0 made the hooks loud because the user asked for it (2026-11-10,
verbatim: "if the sync stops in an error, it needs to fail loudly on the commandline or console,
not just logs"). What printed was raw Python tracebacks:

(a) post-checkout on `git worktree add` gets a NULL previous HEAD (`$1` = 40 zeros, `$3` = 1) and
    ran `rmx sync --since 0000...0000..<sha>`; `sync.changed_since` let git's
    `CalledProcessError` escape;
(b) the backgrounded post-commit outlived `git worktree remove`, and `cli_entry`'s `Path.cwd()`
    raised `FileNotFoundError`;
(c) the hooks' only gate, `[ -d "$ROOT/.refmatrix" ]`, passes in a fresh worktree or clone of a
    repo that TRACKS `.refmatrix/CLAUDE.md` (cliquet, atldb, viascope do) although no store
    exists there, so the hook synced a non-store dir -- and created a store in it;
(d) `rmx sync --since <ref git rejects>` is a traceback rather than a clean `Error:` line.

The contracts (team-lead, 2026-11-11):

1. no store, no sync: in a worktree or clone with no store of its own, every generated hook
   exits 0, runs no `rmx`, writes nothing under the checkout's `.refmatrix/`, and never syncs the
   main checkout's store with the checkout's paths;
2. an initial checkout (post-checkout `$1` all zeros) is not a branch switch: no sync, exit 0,
   nothing printed -- pinned in the MAIN checkout, where a store exists, so it is not contract 1;
3. a real git failure under `rmx sync --since` is a clean error -- non-zero exit, an `Error:`
   line naming the ref and git's own message, no traceback -- on the in-process route and the
   daemon route;
4. a vanished working directory is never a traceback: a project command fails as a clean
   `Error:` naming the directory; `rmx version` may instead succeed and print the version;
5. end to end: worktree add + commit + remove, generated hooks installed, a store in the main
   checkout: no traceback anywhere, no `rmx sync FAILED` line, and the main store holds no path
   of the worktree's.

Plus a guard against the over-broad fix (a gate that never syncs): the MAIN checkout, which has
a store, still syncs on commit and on a branch switch. It passes at HEAD; it is proven by a
mutation that makes every hook gate `exit 0`.

What is real: git, the GENERATED hook bodies (written by `hooks._install_git_hooks` into tmp
repos only), the sync, the store, a throwaway daemon for contract 3's daemon leg. The one stand-in
is a PATH shim named `rmx` (registered in workflow/test_mock_registry.md): it appends `$PWD` and
argv to a log, then execs THIS checkout's real CLI through a console-script-shaped entry file (the
shape `~/bin/rmx` has; `python -m` would put the cwd on `sys.path`). It replaces nothing -- the
recorded invocation is the observation, and the sync it runs is the real one. Whether a hook RAN
at all is read from `GIT_TRACE` (git logs each hook it starts), so a "no rmx call" assertion can
never pass because the hook did not fire.

Store predicate. The tests never name catalog files: "the hook created no store" is "the
checkout's `.refmatrix/` holds exactly what git checked out". A store in the main checkout is a
`Store(root).init()`, the way every throwaway store in this suite is made.
"""
from __future__ import annotations

import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from refmatrix import daemon as dm
from refmatrix import hooks as hooks_mod
from refmatrix.store import Store
from tests.test_bridge_move_safety import _commit, _init_repo, absolute_pythonpath, gitproj, gitproj_inproc
import hashlib
import json
import socket
from refmatrix import launchctl
from refmatrix.store import WRITER_CATALOG_FILES
from refmatrix import store as store_mod
import ast
import signal
import time
from tests.test_hook_install_and_promote import rmx_lookalike_process
from click.testing import CliRunner
from refmatrix import cli as cli_mod
from refmatrix import mcp as mcp_mod
from refmatrix import verbs
from tests.test_memory_bridge import GMD, _big_dir, live

NULL_SHA = "0" * 40
TRACEBACK = "Traceback (most recent call last)"
FAILED_LINE = "rmx sync FAILED"
CLAUDE_MD = "# refmatrix briefing\n\nThis file is tracked; the store beside it is not.\n"
# The fleet shape: `.refmatrix/CLAUDE.md` tracked, everything else under `.refmatrix/` ignored.
GITIGNORE = ".refmatrix/*\n!.refmatrix/CLAUDE.md\n"


# =============================================================================================
# the tmp repo, the shim, and git with / without hooks
# =============================================================================================

class Repo:
    def __init__(self, base: Path):
        self.base = base
        self.proj = base / "proj"
        self.store = self.proj / ".refmatrix"
        self.bindir = base / "bin"
        self.calls_log = base / "rmx-calls.log"
        self.trace = base / "git-trace.log"
        self.nohooks = base / "nohooks"          # never created: hooksPath to an empty place


def _base_env() -> dict:
    """Git identity, no system / global git config (a developer's `core.hooksPath` must not
    route the throwaway repo's hooks elsewhere), no store pinned by env: the hooks resolve their
    store from the cwd, as they do in a real repo. The sandbox's HOME / RMX_HOME ride in from
    `os.environ` (tests/sandbox_site), so a fallback to the global store lands in the sandbox."""
    env = {k: v for k, v in os.environ.items()
           if k not in ("REFMATRIX_ROOT", "RMX_PARTITION", "GIT_DIR", "GIT_WORK_TREE",
                        "GIT_INDEX_FILE", "GIT_TRACE")}
    env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "PYTHONPATH": absolute_pythonpath(os.environ.get("PYTHONPATH"))})
    return env


def _hook_env(repo: Repo) -> dict:
    env = _base_env()
    env["PATH"] = f"{repo.bindir}{os.pathsep}{env.get('PATH', '')}"
    env["GIT_TRACE"] = str(repo.trace)
    return env


def _quiet(cwd: Path, repo: Repo, *args: str) -> None:
    """Setup git: hooks OFF (hooksPath to a dir that does not exist)."""
    r = subprocess.run(["git", "-C", str(cwd), "-c", f"core.hooksPath={repo.nohooks}", *args],
                       env=_base_env(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"setup git {' '.join(args)}: {r.stdout}{r.stderr}"


def _hooked(cwd: Path, repo: Repo, *args: str, stdin: "str | None" = None
            ) -> subprocess.CompletedProcess:
    """The git op under test, hooks ON. `capture_output` reads both pipes to EOF, and the
    hooks' backgrounded `( cd ... && rmx sync ... ) &` holds them, so this returns only after
    every backgrounded sync has finished."""
    return subprocess.run(["git", "-C", str(cwd), *args], env=_hook_env(repo), input=stdin,
                          capture_output=True, text=True, timeout=240)


def _write_shim(repo: Repo) -> None:
    repo.bindir.mkdir()
    entry = repo.bindir / "rmx_entry.py"
    entry.write_text("import sys\nfrom refmatrix.cli import cli_entry\nsys.exit(cli_entry())\n",
                     encoding="utf-8")
    shim = repo.bindir / "rmx"
    shim.write_text("#!/bin/sh\n"
                    f"printf '%s\\t%s\\n' \"$PWD\" \"$*\" >> '{repo.calls_log}'\n"
                    f"exec '{sys.executable}' '{entry}' \"$@\"\n", encoding="utf-8")
    shim.chmod(0o755)


def _calls(repo: Repo) -> list[tuple[str, str]]:
    if not repo.calls_log.exists():
        return []
    out = []
    for ln in repo.calls_log.read_text(encoding="utf-8").splitlines():
        pwd, _, argv = ln.partition("\t")
        out.append((pwd, argv))
    return out


def _hooks_ran(repo: Repo) -> str:
    return repo.trace.read_text(encoding="utf-8", errors="replace") if repo.trace.exists() else ""


def _tree(d: Path) -> list[str]:
    return sorted(str(p.relative_to(d)) for p in d.rglob("*")) if d.exists() else []


def _store_paths_under(repo: Repo, prefix: Path) -> list[str]:
    """Every entity path in the MAIN store under `prefix` (all partitions)."""
    s = Store(repo.store)
    try:
        rows = s._connect().execute("SELECT path FROM entities WHERE path LIKE ?",
                                    (f"{prefix}/%",)).fetchall()
    finally:
        s.close()
    return sorted(str(r[0]) for r in rows)


def _store_has_path(repo: Repo, path: Path) -> bool:
    s = Store(repo.store)
    try:
        n = s._connect().execute("SELECT count(*) FROM entities WHERE path = ?",
                                 (str(path),)).fetchone()[0]
    finally:
        s.close()
    return int(n) > 0


@pytest.fixture
def repo():
    """A git repo `proj` on `main` with the fleet layout (`.refmatrix/CLAUDE.md` tracked, a real
    store beside it), a branch `other` one commit ahead (adds `other.py`), the GENERATED hooks
    installed, and the recording shim. Everything under a short resolved `/tmp` root."""
    base = Path(rmx_sandbox.short_root("b212-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
        (r.proj / "README.md").write_text("r\n", encoding="utf-8")
        r.store.mkdir()
        (r.store / "CLAUDE.md").write_text(CLAUDE_MD, encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c0")
        tracked = subprocess.run(["git", "-C", str(r.proj), "ls-files", ".refmatrix"],
                                 capture_output=True, text=True).stdout.split()
        assert tracked == [".refmatrix/CLAUDE.md"], f"fixture: tracked under .refmatrix: {tracked}"
        _quiet(r.proj, r, "checkout", "-q", "-b", "other")
        (r.proj / "other.py").write_text("def other():\n    return 1\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c1 on other")
        _quiet(r.proj, r, "checkout", "-q", "main")
        out = hooks_mod._install_git_hooks(r.proj, apply=True, force=True)
        for name in hooks_mod.GIT_HOOK_SCRIPTS:
            assert (r.proj / ".git" / "hooks" / name).exists(), f"hook not installed: {out}"
        _write_shim(r)
        yield r
    finally:
        shutil.rmtree(base, ignore_errors=True)


# =============================================================================================
# 1. no store, no sync -- in a worktree and in a clone
# =============================================================================================

def _storeless_checkout(repo: Repo, where: str) -> Path:
    """A second checkout of `main` that has `.refmatrix/CLAUDE.md` (tracked) and no store.
    Made with hooks OFF: the op under test is the only hooked one."""
    if where == "worktree":
        co = repo.base / "wt"
        _quiet(repo.proj, repo, "worktree", "add", "-q", "-b", "feature", str(co), "main")
    else:
        co = repo.base / "clone"
        r = subprocess.run(["git", "clone", "-q", "--template=", str(repo.proj), str(co)],
                           env=_base_env(), capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, f"clone: {r.stdout}{r.stderr}"
        hooks_mod._install_git_hooks(co, apply=True, force=True)
    assert _tree(co / ".refmatrix") == ["CLAUDE.md"], \
        f"fixture: the {where} is not storeless: {_tree(co / '.refmatrix')}"
    return co


def _op(hook: str, repo: Repo, co: Path, where: str) -> subprocess.CompletedProcess:
    other = "other" if where == "worktree" else "origin/other"
    if hook == "post-commit":
        (co / f"new_in_{where}.py").write_text("def new():\n    return 2\n", encoding="utf-8")
        _quiet(co, repo, "add", "-A")
        return _hooked(co, repo, "commit", "-q", "-m", f"commit in the {where}")
    if hook == "post-checkout":
        return _hooked(co, repo, "checkout", "-q", "other")        # a REAL branch switch
    if hook == "post-merge":
        return _hooked(co, repo, "merge", "-q", "--no-edit", other)
    assert hook == "post-rewrite"
    return _hooked(co, repo, "commit", "-q", "--amend", "-m", f"c0 amended in the {where}")


@pytest.mark.timeout(300)
@pytest.mark.parametrize("where", ["worktree", "clone"])
@pytest.mark.parametrize("hook", sorted(hooks_mod.GIT_HOOK_SCRIPTS))
def test_a_checkout_without_a_store_of_its_own_runs_no_sync(repo, hook, where):
    co = _storeless_checkout(repo, where)
    r = _op(hook, repo, co, where)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert f"hooks/{hook}" in _hooks_ran(repo), \
        f"fixture: git never ran {hook} (GIT_TRACE), so 'no rmx call' would prove nothing"
    calls = _calls(repo)
    assert not calls, \
        f"{hook} in a {where} with no store of its own ran rmx: {calls}\n{text}"
    assert TRACEBACK not in r.stderr, f"{hook} in a {where} printed a raw traceback\n{text}"
    assert _tree(co / ".refmatrix") == ["CLAUDE.md"], \
        f"{hook} in a {where} wrote into its .refmatrix/ (a store where none was): " \
        f"{_tree(co / '.refmatrix')}"
    assert _store_paths_under(repo, co) == [], \
        f"{hook} in a {where} synced the MAIN store with the {where}'s paths: " \
        f"{_store_paths_under(repo, co)}"


# =============================================================================================
# 2. an initial checkout (null previous HEAD) is not a branch switch
# =============================================================================================

@pytest.mark.timeout(300)
def test_post_checkout_with_a_null_previous_head_runs_no_sync_and_prints_nothing(repo):
    """Git passes `$1` = 40 zeros on an initial checkout (`git worktree add`, `git clone`). It
    is driven in the MAIN checkout, which HAS a store, so the null sha alone must stop it."""
    head = subprocess.run(["git", "-C", str(repo.proj), "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    hook = repo.proj / ".git" / "hooks" / "post-checkout"
    r = subprocess.run([str(hook), NULL_SHA, head, "1"], cwd=str(repo.proj),
                       env=_hook_env(repo), capture_output=True, text=True, timeout=240)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"post-checkout exited {r.returncode}\n{text}"
    assert not _calls(repo), \
        f"post-checkout with a null previous HEAD ran rmx: {_calls(repo)}\n{text}"
    assert r.stdout == "" and r.stderr == "", \
        f"post-checkout with a null previous HEAD printed something\n{text}"


# =============================================================================================
# the guard: the main checkout, which has a store, still syncs
# =============================================================================================

@pytest.mark.timeout(300)
@pytest.mark.parametrize("hook", ["post-commit", "post-checkout"])
def test_the_main_checkout_with_a_store_still_syncs(repo, hook):
    """Passes at HEAD; proven by the mutation `[ -d "$ROOT/.refmatrix" ] || exit 0` -> `exit 0`
    in every GIT_HOOK_SCRIPTS body. A bug-212 fix that silences the hooks everywhere fails it."""
    if hook == "post-commit":
        path = repo.proj / "main_new.py"
        path.write_text("def main_new():\n    return 3\n", encoding="utf-8")
        _quiet(repo.proj, repo, "add", "-A")
        r = _hooked(repo.proj, repo, "commit", "-q", "-m", "commit in the main checkout")
    else:
        path = repo.proj / "other.py"
        r = _hooked(repo.proj, repo, "checkout", "-q", "other")
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert TRACEBACK not in r.stderr, f"{hook} in the main checkout crashed\n{text}"
    syncs = [c for c in _calls(repo) if c[1].startswith("sync")]
    assert syncs and all(Path(pwd).resolve() == repo.proj for pwd, _ in syncs), \
        f"{hook} in the main checkout (store present) ran no sync there: {_calls(repo)}\n{text}"
    assert _store_has_path(repo, path), \
        f"{hook} in the main checkout did not sync {path.name} into the main store\n{text}"


# =============================================================================================
# 3. a ref git rejects is a clean error (in-process and daemon routes)
# =============================================================================================

BAD_REFS = ["no-such-ref-bug212", f"{NULL_SHA}..HEAD"]


def _git_says(proj: Path, ref: str) -> str:
    """git's OWN message for this ref (read, not hardcoded: the wording is git's), without the
    `fatal: ` prefix, which a clean error may drop."""
    r = subprocess.run(["git", "-C", str(proj), "diff", "--name-only", ref],
                       capture_output=True, text=True)
    assert r.returncode != 0, f"fixture: git accepts {ref!r}"
    first = next(ln for ln in r.stderr.splitlines() if ln.strip())
    return first.removeprefix("fatal: ").strip()


def _entry(base: Path) -> Path:
    e = base / "rmx_entry.py"
    e.write_text("import sys\nfrom refmatrix.cli import cli_entry\nsys.exit(cli_entry())\n",
                 encoding="utf-8")
    return e


def _assert_clean_since_error(r: subprocess.CompletedProcess, ref: str, says: str,
                              route: str) -> None:
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, f"[{route}] `rmx sync --since {ref}` exited 0\n{text}"
    assert TRACEBACK not in r.stderr, \
        f"[{route}] `rmx sync --since {ref}` failed as a raw traceback\n{text}"
    err = [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")]
    assert any(ref in ln and says in ln for ln in err), \
        f"[{route}] no `Error:` line naming the ref {ref!r} and git's message {says!r}\n{text}"


@pytest.mark.timeout(300)
@pytest.mark.parametrize("ref", BAD_REFS)
def test_sync_since_a_ref_git_rejects_is_a_clean_error_in_process(gitproj_inproc, ref):
    base, proj, root = gitproj_inproc
    _init_repo(proj)
    _commit(proj, "c0")
    assert not dm.ping(root), "fixture: a daemon is up; this is the in-process leg"
    says = _git_says(proj, ref)
    r = subprocess.run([sys.executable, str(_entry(base)), "sync", "--project-root", str(proj),
                        "--since", ref], cwd=str(proj), capture_output=True, text=True,
                       env={**_base_env(), "REFMATRIX_ROOT": str(root)}, timeout=240)
    _assert_clean_since_error(r, ref, says, "in-process")


@pytest.mark.timeout(300)
@pytest.mark.parametrize("ref", BAD_REFS)
def test_sync_since_a_ref_git_rejects_is_a_clean_error_through_the_daemon(gitproj, ref):
    base, proj, root = gitproj
    _init_repo(proj)
    _commit(proj, "c0")
    assert dm.ping(root), "fixture: the daemon is down; this is the daemon-routed leg"
    says = _git_says(proj, ref)
    r = subprocess.run([sys.executable, str(_entry(base)), "sync", "--project-root", str(proj),
                        "--since", ref], cwd=str(proj), capture_output=True, text=True,
                       env={**_base_env(), "REFMATRIX_ROOT": str(root)}, timeout=240)
    _assert_clean_since_error(r, ref, says, "daemon")
    assert dm.ping(root), "the daemon died over a bad --since ref"


# =============================================================================================
# 4. a vanished working directory is a clean error
# =============================================================================================

@pytest.mark.timeout(120)
@pytest.mark.parametrize("argv", [["sync", "--since", "HEAD~1"], ["stats"], ["version"]],
                         ids=["sync-since", "stats", "version"])
def test_rmx_started_in_a_vanished_cwd_is_a_clean_error(argv):
    """The shape of the backgrounded post-commit that outlives `git worktree remove`: the shell
    `cd`s into the dir, the dir goes, then `rmx` starts. No `REFMATRIX_ROOT` (a hook has none).
    A project command fails as a clean `Error:` naming the directory; `version` may also
    succeed (it needs no project) -- either way, never a traceback."""
    base = Path(rmx_sandbox.short_root("b212v-")).resolve()
    try:
        gone = base / "gone"
        gone.mkdir()
        entry = _entry(base)
        r = subprocess.run(["/bin/sh", "-c", 'cd "$1" && rmdir "$1" && shift && exec "$@"',
                            "sh", str(gone), sys.executable, str(entry), *argv],
                           cwd=str(base), env=_base_env(), capture_output=True, text=True,
                           timeout=110)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr, \
        f"`rmx {' '.join(argv)}` in a vanished cwd crashed with a raw traceback\n{text}"
    err = [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")]
    if argv == ["version"]:
        # team-lead, 2026-11-11: `rmx version` needs no project, so it MAY succeed in a vanished
        # cwd -- then it must really print the version. Otherwise it fails as a clean `Error:`.
        if r.returncode == 0:
            assert re.search(r"^refmatrix \S+", r.stdout, re.M), \
                f"`rmx version` exited 0 in a vanished cwd without printing the version\n{text}"
        else:
            assert err, f"`rmx version` failed in a vanished cwd with no `Error:` line\n{text}"
        return
    assert r.returncode != 0, f"`rmx {' '.join(argv)}` in a vanished cwd exited 0\n{text}"
    assert any("director" in ln.lower() or "cwd" in ln.lower() for ln in err), \
        f"`rmx {' '.join(argv)}`: no `Error:` line saying the working directory is gone\n{text}"


# =============================================================================================
# 5. end to end: worktree add, commit, remove
# =============================================================================================

@pytest.mark.timeout(420)
def test_worktree_add_commit_remove_prints_no_traceback_and_leaves_the_main_store_alone(repo):
    """The 2026-11-11 session, in a tmp repo: every hook git fires on the way is the GENERATED
    one. The commit's backgrounded post-commit is left running while the worktree is removed
    (git returns first; the pipes are drained afterwards), which is how (b) happened."""
    wt = repo.base / "wt"
    errs: dict[str, str] = {}

    add = _hooked(repo.proj, repo, "worktree", "add", "-q", "-b", "feature", str(wt), "main")
    errs["worktree add"] = add.stderr
    assert add.returncode == 0, f"worktree add failed: {add.stdout}{add.stderr}"

    (wt / "feature_only.py").write_text("def feature_only():\n    return 4\n", encoding="utf-8")
    _quiet(wt, repo, "add", "-A")
    commit = subprocess.Popen(["git", "-C", str(wt), "commit", "-q", "-m", "commit in wt"],
                              env=_hook_env(repo), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True)
    try:
        assert commit.wait(timeout=120) == 0, "the commit in the worktree failed"
        rm = _hooked(repo.proj, repo, "worktree", "remove", str(wt))
        errs["worktree remove"] = rm.stderr
        # drain the commit's pipes to EOF: its backgrounded post-commit holds them until done
        _out, errs["commit"] = commit.communicate(timeout=240)
    finally:
        if commit.poll() is None:
            commit.kill()
    assert rm.returncode == 0, f"worktree remove failed: {rm.stdout}{rm.stderr}"
    assert not wt.exists(), "the worktree is still on disk after `git worktree remove`"

    ran = _hooks_ran(repo)
    assert "hooks/post-checkout" in ran and "hooks/post-commit" in ran, \
        "fixture: git did not run post-checkout and post-commit (GIT_TRACE)"
    dump = "\n".join(f"--- {k} stderr:\n{v}" for k, v in errs.items())
    crashed = [k for k, v in errs.items() if TRACEBACK in v]
    assert not crashed, f"raw traceback(s) during {crashed}\n{dump}\nrmx calls: {_calls(repo)}"
    failed = [k for k, v in errs.items() if FAILED_LINE in v]
    assert not failed, \
        f"a hook reported a failed sync during {failed} (there was no store to sync)\n{dump}"
    assert _store_paths_under(repo, wt) == [], \
        f"the main store was synced with the worktree's paths: {_store_paths_under(repo, wt)}"


# ---- folded from test_bug212_r1_remedy.py: bug-212 remedy r1: the RED tests for the ch-bsd r1 findings b-1, s-1, m-1, m-2, m-3 

# =============================================================================================
# b-1: a repo that TRACKS its catalog files
# =============================================================================================

# Two committed layouts, both seen in the fleet survey of 2026-11-11 (read-only):
#   slots  -- catalog.A.duckdb + catalog.B.duckdb + `active` + the legacy catalog.duckdb
#             (cliquet on main, atldb on its branch);
#   legacy -- catalog.duckdb only (prep_prolific on master).
LAYOUTS = ["slots", "legacy"]


def _status_refmatrix(co: Path) -> str:
    """`git status` of the checkout's `.refmatrix/`, untracked files included -- empty when the
    hook wrote nothing there."""
    r = subprocess.run(["git", "-C", str(co), "status", "--porcelain", "--untracked-files=all",
                        "--", ".refmatrix"], env=_base_env(), capture_output=True, text=True,
                       timeout=60)
    assert r.returncode == 0, f"git status: {r.stdout}{r.stderr}"
    return r.stdout


def _tracked_catalogs(co: Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(co), "ls-files", "--",
                        *[f".refmatrix/{n}" for n in WRITER_CATALOG_FILES]],
                       env=_base_env(), capture_output=True, text=True, timeout=60)
    return sorted(r.stdout.split())


@pytest.fixture(params=LAYOUTS)
def tracked_repo(request):
    """A git repo `proj` on `main` whose `.refmatrix/` is a real store AND committed: the
    catalog file(s) of the layout are tracked (nothing under `.refmatrix/` is ignored, the way
    a repo that once ran `git add -A` looks). Branch `other` is one commit ahead (adds
    `other.py`); the GENERATED hooks are installed; the recording shim is on PATH for hooked
    ops. No daemon: a test that wants one starts it. Short resolved `/tmp` root."""
    layout = request.param
    base = Path(rmx_sandbox.short_root("b212t-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / "README.md").write_text("r\n", encoding="utf-8")
        r.store.mkdir()
        (r.store / "CLAUDE.md").write_text(CLAUDE_MD, encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        legacy = r.store / "catalog.duckdb"
        assert legacy.is_file(), f"fixture: Store.init made no catalog.duckdb: {list(r.store.iterdir())}"
        if layout == "slots":
            shutil.copyfile(legacy, r.store / "catalog.A.duckdb")
            shutil.copyfile(legacy, r.store / "catalog.B.duckdb")
            (r.store / "active").write_text("A\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c0 (the store committed)")
        want = (["catalog.A.duckdb", "catalog.B.duckdb", "catalog.duckdb"]
                if layout == "slots" else ["catalog.duckdb"])
        assert _tracked_catalogs(r.proj) == [f".refmatrix/{n}" for n in want], \
            f"fixture: tracked catalogs {_tracked_catalogs(r.proj)}"
        _quiet(r.proj, r, "checkout", "-q", "-b", "other")
        (r.proj / "other.py").write_text("def other():\n    return 1\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c1 on other")
        _quiet(r.proj, r, "checkout", "-q", "main")
        hooks_mod._install_git_hooks(r.proj, apply=True, force=True)
        for name in hooks_mod.GIT_HOOK_SCRIPTS:
            assert (r.proj / ".git" / "hooks" / name).exists(), f"hook not installed: {name}"
        _write_shim(r)
        assert _status_refmatrix(r.proj) == "", \
            f"fixture: the main checkout's .refmatrix/ is dirty before any hook ran:\n" \
            f"{_status_refmatrix(r.proj)}"
        yield r, layout
    finally:
        dm.stop_daemon(r.store)
        shutil.rmtree(base, ignore_errors=True)


def _tracked_checkout(repo: Repo, where: str) -> Path:
    """A second checkout of `main` (hooks OFF while it is made): its `.refmatrix/` holds the
    COMMITTED catalog files, so a file-presence gate passes there."""
    if where == "worktree":
        co = repo.base / "wt"
        _quiet(repo.proj, repo, "worktree", "add", "-q", "-b", "feature", str(co), "main")
    else:
        co = repo.base / "clone"
        r = subprocess.run(["git", "clone", "-q", "--template=", str(repo.proj), str(co)],
                           env=_base_env(), capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, f"clone: {r.stdout}{r.stderr}"
        hooks_mod._install_git_hooks(co, apply=True, force=True)
    present = [n for n in WRITER_CATALOG_FILES if (co / ".refmatrix" / n).exists()]
    assert present, f"fixture: the {where} has no committed catalog file -- not the b-1 layout"
    assert not (co / ".refmatrix" / dm.SOCKET_NAME).exists(), \
        f"fixture: the {where} has a daemon socket"
    assert _status_refmatrix(co) == "", f"fixture: the {where} is dirty before the op"
    return co


def _op_bug212_r1_remedy(hook: str, repo: Repo, co: Path, where: str) -> subprocess.CompletedProcess:
    other = "other" if where == "worktree" else "origin/other"
    if hook == "post-commit":
        (co / f"new_in_{where}.py").write_text("def new():\n    return 2\n", encoding="utf-8")
        _quiet(co, repo, "add", f"new_in_{where}.py")
        return _hooked(co, repo, "commit", "-q", "-m", f"commit in the {where}")
    if hook == "post-checkout":
        return _hooked(co, repo, "checkout", "-q", "other")        # a REAL branch switch
    if hook == "post-merge":
        return _hooked(co, repo, "merge", "-q", "--no-edit", other)
    assert hook == "post-rewrite"
    return _hooked(co, repo, "commit", "-q", "--amend", "-m", f"c0 amended in the {where}")


@pytest.mark.timeout(300)
@pytest.mark.parametrize("where", ["worktree", "clone"])
@pytest.mark.parametrize("hook", sorted(hooks_mod.GIT_HOOK_SCRIPTS))
def test_a_checkout_of_a_repo_that_tracks_its_catalog_runs_no_sync(tracked_repo, hook, where):
    """b-1: a worktree or clone carries the committed catalog and no daemon. The hook must not
    run `rmx` there, must leave `git status` clean of `.refmatrix/`, and (worktree) a plain
    `git worktree remove` must succeed."""
    repo, layout = tracked_repo
    co = _tracked_checkout(repo, where)
    r = _op_bug212_r1_remedy(hook, repo, co, where)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert f"hooks/{hook}" in _hooks_ran(repo), \
        f"fixture: git never ran {hook} (GIT_TRACE), so 'no rmx call' would prove nothing"
    status = _status_refmatrix(co)
    calls = _calls(repo)
    assert not calls, (f"[{layout}] {hook} in a {where} of a repo that TRACKS its catalog ran "
                       f"rmx: {calls}\ngit status .refmatrix/:\n{status}\n{text}")
    assert TRACEBACK not in r.stderr, f"{hook} in a {where} printed a raw traceback\n{text}"
    assert FAILED_LINE not in r.stderr, f"{hook} in a {where} printed a FAILED line\n{text}"
    assert status == "", (f"[{layout}] {hook} in a {where} left .refmatrix/ dirty (a tracked "
                          f"catalog written?):\n{status}")
    if where == "worktree":
        rm = _hooked(repo.proj, repo, "worktree", "remove", str(co))
        assert rm.returncode == 0, \
            f"[{layout}] plain `git worktree remove` refused after {hook}: {rm.stdout}{rm.stderr}"
        assert not co.exists(), "the worktree is still on disk after `git worktree remove`"


@pytest.mark.timeout(300)
@pytest.mark.parametrize("hook", ["post-commit", "post-checkout"])
def test_the_main_checkout_of_a_repo_that_tracks_its_catalog_runs_no_in_process_sync(
        tracked_repo, hook):
    """b-1, the main checkout: the catalog is tracked and NO daemon answers. An in-process sync
    would write the tracked binary (the remedy's gate: a live socket OR an untracked catalog;
    here there is neither), so the hook runs no `rmx` and `.refmatrix/` stays clean."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    if hook == "post-commit":
        (repo.proj / "main_new.py").write_text("def main_new():\n    return 3\n",
                                                encoding="utf-8")
        _quiet(repo.proj, repo, "add", "main_new.py")
        r = _hooked(repo.proj, repo, "commit", "-q", "-m", "commit in the main checkout")
    else:
        r = _hooked(repo.proj, repo, "checkout", "-q", "other")
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert f"hooks/{hook}" in _hooks_ran(repo), f"fixture: git never ran {hook} (GIT_TRACE)"
    status = _status_refmatrix(repo.proj)
    assert not _calls(repo), (f"[{layout}] {hook} in the main checkout (catalog tracked, no "
                              f"daemon) ran rmx: {_calls(repo)}\ngit status .refmatrix/:\n"
                              f"{status}\n{text}")
    assert status == "", f"[{layout}] {hook} left the main checkout's .refmatrix/ dirty:\n{status}"


@pytest.mark.timeout(300)
def test_a_repo_that_tracks_its_catalog_still_syncs_through_a_live_daemon(tracked_repo,
                                                                          monkeypatch):
    """GUARD (passes at HEAD): the socket half of the remedy's gate. With a live daemon the
    sync goes through it (no in-process write by the hook's process), so a repo that tracks its
    catalog is still kept fresh. A gate reduced to "untracked catalog only" fails this."""
    repo, layout = tracked_repo
    monkeypatch.setenv("PYTHONPATH", absolute_pythonpath(os.environ.get("PYTHONPATH")))
    assert len(str(dm.socket_path(repo.store))) < 100, dm.socket_path(repo.store)
    pid = dm.spawn_daemon_subprocess(repo.store, watch_root=[])
    assert pid and dm.ping(repo.store), "fixture: the daemon did not come up"
    path = repo.proj / "main_new.py"
    path.write_text("def main_new():\n    return 3\n", encoding="utf-8")
    _quiet(repo.proj, repo, "add", "main_new.py")
    r = _hooked(repo.proj, repo, "commit", "-q", "-m", "commit with the daemon up")
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert TRACEBACK not in r.stderr and FAILED_LINE not in r.stderr, text
    syncs = [c for c in _calls(repo) if c[1].startswith("sync")]
    assert syncs and all(Path(pwd).resolve() == repo.proj for pwd, _ in syncs), \
        f"[{layout}] post-commit with a live daemon (catalog tracked) ran no sync: " \
        f"{_calls(repo)}\n{text}"
    assert dm.stop_daemon(repo.store), "the daemon did not stop"
    assert _store_has_path(repo, path), \
        f"[{layout}] the daemon-routed sync did not index {path.name}\n{text}"


# =============================================================================================
# m-3: a root commit is synced against the empty tree, not reported as a failure
# =============================================================================================

@pytest.fixture
def fresh_repo():
    """A git repo with NO commit yet, a real (ignored) store, the generated hooks and the
    shim."""
    base = Path(rmx_sandbox.short_root("b212f-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / ".gitignore").write_text(".refmatrix/\n", encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        hooks_mod._install_git_hooks(r.proj, apply=True, force=True)
        _write_shim(r)
        yield r
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(300)
def test_a_root_commit_is_synced_not_reported_as_a_failure(fresh_repo):
    repo = fresh_repo
    path = repo.proj / "root_file.py"
    path.write_text("def root_file():\n    return 0\n", encoding="utf-8")
    _quiet(repo.proj, repo, "add", "-A")
    r = _hooked(repo.proj, repo, "commit", "-q", "-m", "the root commit")
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the root commit itself failed\n{text}"
    assert "hooks/post-commit" in _hooks_ran(repo), "fixture: git never ran post-commit"
    assert TRACEBACK not in r.stderr, f"post-commit on a root commit crashed\n{text}"
    assert FAILED_LINE not in r.stderr and "Error:" not in r.stderr, \
        f"post-commit on a root commit (no HEAD~1) reported a failure\n{text}\n" \
        f"rmx calls: {_calls(repo)}"
    assert [c for c in _calls(repo) if c[1].startswith("sync")], \
        f"post-commit on a root commit ran no sync (it must index the commit): {_calls(repo)}"
    assert _store_has_path(repo, path), \
        f"the root commit's {path.name} was not indexed\n{text}"


# =============================================================================================
# s-1: a vanished cwd is a clean error at EVERY entry point that reads the cwd
# =============================================================================================

def _vanished(argv: list[str], env: dict, stdin: "str | None" = None,
              timeout: int = 110) -> subprocess.CompletedProcess:
    """Run `argv` with its working directory already deleted: a shell `cd`s in, removes the
    dir, execs. The shape of a backgrounded hook outliving `git worktree remove`."""
    base = Path(rmx_sandbox.short_root("b212c-")).resolve()
    try:
        gone = base / "gone"
        gone.mkdir()
        return subprocess.run(["/bin/sh", "-c", 'cd "$1" && rmdir "$1" && shift && exec "$@"',
                               "sh", str(gone), *argv], cwd=str(base), env=env, input=stdin,
                              capture_output=True, text=True, timeout=timeout)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _says_cwd_gone(line: str) -> bool:
    low = line.lower()
    return "director" in low or "cwd" in low


@pytest.fixture
def named_store():
    """A throwaway store for `REFMATRIX_ROOT` -- the remedy the cwd error text recommends."""
    base = Path(rmx_sandbox.short_root("b212s-")).resolve()
    root = base / "st" / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    try:
        yield base, root
    finally:
        shutil.rmtree(base, ignore_errors=True)


CWD_ARGVS = [["sync", "--since", "HEAD~1"], ["stats"], ["grep", "foo"], ["context", "foo"],
             ["query", "kind:function"]]


@pytest.mark.timeout(120)
@pytest.mark.parametrize("argv", CWD_ARGVS, ids=lambda a: "-".join(a[:2]).replace("~", ""))
def test_a_vanished_cwd_with_refmatrix_root_set_is_a_clean_error(named_store, argv):
    """s-1: the cwd error says "cd to a project, or set REFMATRIX_ROOT". Set it, and the
    command must still not traceback: the partition is resolved from the cwd
    (`discovery.partition_marker`), and that cwd is gone -- a clean `Error:` naming it."""
    base, root = named_store
    entry = _entry(base)
    env = {**_base_env(), "REFMATRIX_ROOT": str(root)}
    r = _vanished([sys.executable, str(entry), *argv], env)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr, \
        f"`rmx {' '.join(argv)}` (REFMATRIX_ROOT set) in a vanished cwd crashed with a raw " \
        f"traceback\n{text}"
    assert r.returncode != 0, f"`rmx {' '.join(argv)}` in a vanished cwd exited 0\n{text}"
    err = [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")]
    assert any(_says_cwd_gone(ln) for ln in err), \
        f"`rmx {' '.join(argv)}`: no `Error:` line saying the working directory is gone\n{text}"


@pytest.mark.timeout(120)
@pytest.mark.parametrize("argv", [["cctree"], ["hub", "pause", "nosuch-bug212"]],
                         ids=["cctree", "hub-pause"])
def test_a_vanished_cwd_is_a_clean_error_outside_root_resolution(named_store, argv):
    """s-1: commands that read the cwd WITHOUT `cli._root()` -- `cctree.resolve_path` (no
    `--project`) and `discovery._cwd_root` (via `discover_roots`, reached by
    `hub pause <name>`). No `REFMATRIX_ROOT`. Never a traceback; one `Error:` line."""
    base, _root = named_store
    r = _vanished([sys.executable, str(_entry(base)), *argv], _base_env())
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr, \
        f"`rmx {' '.join(argv)}` in a vanished cwd crashed with a raw traceback\n{text}"
    assert r.returncode != 0, f"`rmx {' '.join(argv)}` in a vanished cwd exited 0\n{text}"
    assert [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")], \
        f"`rmx {' '.join(argv)}` in a vanished cwd failed with no `Error:` line\n{text}"


@pytest.mark.timeout(120)
def test_an_mcp_tool_call_in_a_vanished_cwd_names_the_working_directory(named_store):
    """s-1: `mcp._resolve_root` reads the cwd when the call names no root/project and no
    `REFMATRIX_ROOT` is set. The dispatcher turns any exception into `isError`, so this is not
    a traceback -- but the text was `FileNotFoundError: [Errno 2] No such file or directory`,
    which names nothing. It must say the working directory is gone, and the server keeps
    serving."""
    base, _root = named_store
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "rmx_query", "arguments": {"dsl": "kind:function"}}},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"}]
    stdin = "".join(json.dumps(m) + "\n" for m in msgs)
    r = _vanished([sys.executable, str(_entry(base)), "mcp"], _base_env(), stdin=stdin)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr, f"`rmx mcp` in a vanished cwd crashed\n{text}"
    replies = {}
    for ln in r.stdout.splitlines():
        try:
            msg = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and "id" in msg:
            replies[msg["id"]] = msg
    assert 2 in replies and 3 in replies, f"the MCP server stopped answering\n{text}"
    res = replies[2].get("result") or {}
    body = " ".join(c.get("text", "") for c in res.get("content", []))
    assert res.get("isError") is True, f"rmx_query in a vanished cwd did not fail\n{text}"
    assert _says_cwd_gone(body) and not body.startswith("FileNotFoundError"), \
        f"rmx_query in a vanished cwd failed without saying the working directory is gone: " \
        f"{body!r}"


_LIB_PROBE = r"""
import json, sys
from pathlib import Path
from refmatrix import sync
from refmatrix.store import Store
s = Store(Path(sys.argv[1]))
try:
    if sys.argv[2] == "sync_since":
        sync.sync_since(s, "HEAD")
    else:
        sync.sync_files(s, [sys.argv[3]])
except BaseException as e:
    print(json.dumps({"raised": type(e).__name__, "oserror": isinstance(e, OSError),
                      "msg": str(e)}))
else:
    print(json.dumps({"raised": None}))
finally:
    s.close()
"""


@pytest.mark.timeout(120)
@pytest.mark.parametrize("fn", ["sync_since", "sync_files"])
def test_sync_library_entries_in_a_vanished_cwd_raise_the_named_cwd_error(named_store, fn):
    """s-1: `sync.sync_since` (sync.py `project_root or Path.cwd()`) and `sync.sync_files` ->
    `_sync_paths` (the same default) are library entries the daemon ops also reach. With no
    `project_root` and the cwd gone they must raise the shared helper's error -- one that says
    the working directory is gone -- not a bare `FileNotFoundError` (an OSError naming no
    path)."""
    base, root = named_store
    probe = base / "probe.py"
    probe.write_text(_LIB_PROBE, encoding="utf-8")
    afile = base / "a.py"
    afile.write_text("def a():\n    return 1\n", encoding="utf-8")
    r = _vanished([sys.executable, str(probe), str(root), fn, str(afile)], _base_env())
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the probe itself failed\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["raised"] is not None, f"sync.{fn} in a vanished cwd raised nothing\n{text}"
    assert not out["oserror"] and _says_cwd_gone(out["msg"]), \
        f"sync.{fn} in a vanished cwd raised {out['raised']}: {out['msg']!r} -- not the named " \
        f"cwd error"


# =============================================================================================
# m-1: the cwd-less telemetry row is written, once, and says why
# =============================================================================================

@pytest.mark.timeout(120)
def test_a_cwd_less_run_writes_one_telemetry_row_naming_the_lost_cwd():
    """GUARD (passes at HEAD; proven by mutations A and B): `rmx version` in a vanished cwd,
    no `REFMATRIX_ROOT`, a fresh `RMX_HOME`: exactly one `cli.log` row there, `cwd` null,
    `cwd_error` naming the directory. Mutation A (the row filed through `_root()`, whose cwd
    error the pre-existing `except Exception: pass` swallows) drops the row silently."""
    from refmatrix.telemetry import CLI_LOG_NAME
    base = Path(rmx_sandbox.short_root("b212m-")).resolve()
    try:
        home = base / "rmxhome"
        home.mkdir()
        env = {k: v for k, v in _base_env().items() if k != "REFMATRIX_NO_TELEMETRY"}
        env["RMX_HOME"] = str(home)
        gone_parent = Path(rmx_sandbox.short_root("b212g-")).resolve()
        try:
            gone = gone_parent / "gone"
            gone.mkdir()
            r = subprocess.run(["/bin/sh", "-c", 'cd "$1" && rmdir "$1" && shift && exec "$@"',
                                "sh", str(gone), sys.executable, str(_entry(base)), "version"],
                               cwd=str(gone_parent), env=env, capture_output=True, text=True,
                               timeout=110)
        finally:
            shutil.rmtree(gone_parent, ignore_errors=True)
        text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
        assert r.returncode == 0, f"`rmx version` in a vanished cwd failed\n{text}"
        log = home / CLI_LOG_NAME
        rows = ([json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines()
                 if ln.strip()] if log.exists() else [])
        assert len(rows) == 1, f"expected exactly one cli.log row in RMX_HOME, got {rows}\n{text}"
        row = rows[0]
        assert row.get("argv") == ["version"], row
        assert row.get("cwd") is None, f"the cwd-less row carries a cwd: {row}"
        assert str(gone) in (row.get("cwd_error") or ""), \
            f"the cwd-less row's cwd_error does not name {gone}: {row}"
    finally:
        shutil.rmtree(base, ignore_errors=True)


# =============================================================================================
# m-2: the daemon-down + launchd-installed branch of `rmx sync --since`
# =============================================================================================

_PLIST = ('<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0"><dict>'
          '<key>Label</key><string>bug212-placeholder</string></dict></plist>\n')


@pytest.mark.timeout(300)
def test_sync_since_a_bad_ref_on_a_supervised_store_with_the_daemon_down_is_a_clean_error(
        gitproj_inproc):
    """GUARD (passes at HEAD; proven by mutation D, `GitRefError(Exception)`): no daemon, but
    the store is launchd-installed (`launchctl.is_installed` = the plist FILE exists; a
    placeholder in the sandbox's LaunchAgents dir, never loaded). That branch computes the
    changed paths itself and catches only `RuntimeError`. A control call with a GOOD ref proves
    the branch is the one that ran ("daemon down -- enqueued")."""
    base, proj, root = gitproj_inproc
    _init_repo(proj)
    _commit(proj, "c0")
    assert not dm.ping(root), "fixture: a daemon is up; this is the daemon-down leg"
    plist = launchctl.plist_path(root)
    sandbox = os.environ.get("RMX_SANDBOX_ROOT")
    assert sandbox and str(plist.resolve()).startswith(str(Path(sandbox).resolve())), \
        f"refusing: the plist path {plist} is outside the test sandbox {sandbox}"
    assert not plist.exists(), f"fixture: {plist} already exists"
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_text(_PLIST, encoding="utf-8")
    try:
        env = {**_base_env(), "REFMATRIX_ROOT": str(root)}
        entry = _entry(base)
        ctl = subprocess.run([sys.executable, str(entry), "sync", "--project-root", str(proj),
                              "--since", "HEAD"], cwd=str(proj), capture_output=True, text=True,
                             env=env, timeout=240)
        ctext = f"stdout:\n{ctl.stdout}\nstderr:\n{ctl.stderr}"
        assert ctl.returncode == 0 and "daemon down" in ctl.stdout, \
            f"fixture: the daemon-down + installed branch did not run for a good ref\n{ctext}"
        ref = "no-such-ref-bug212"
        says = _git_says(proj, ref)
        r = subprocess.run([sys.executable, str(entry), "sync", "--project-root", str(proj),
                            "--since", ref], cwd=str(proj), capture_output=True, text=True,
                           env=env, timeout=240)
        _assert_clean_since_error(r, ref, says, "daemon-down+launchd")
    finally:
        plist.unlink()


# =============================================================================================
# a2 (lead decision 2026-11-13): an in-process sync never writes a git-TRACKED catalog
# =============================================================================================
#
# The hook gate's socket half (`[ -S "$ROOT/.refmatrix/rmxd.sock" ]`) cannot tell a live daemon
# from a socket file a crashed daemon left behind. With no listener the CLI falls to an
# in-process sync and writes the tracked catalog -- b-1 again, behind the new gate. So the CLI
# itself refuses: an in-process `rmx sync` (plain and `--since`) whose target catalog git
# tracks fails with ONE `Error:` line naming the tracked file and the remedy (untrack it, or
# start the daemon), exit non-zero, catalog bytes unchanged.


def _catalog_digests(store: Path) -> dict[str, str]:
    return {n: hashlib.sha256((store / n).read_bytes()).hexdigest()
            for n in WRITER_CATALOG_FILES if (store / n).exists()}


def _target_catalog(layout: str) -> str:
    """The file an in-process write lands in: the `active` slot, else the legacy file (the
    files HEAD wrote in the b-1 runs: catalog.A.duckdb / catalog.duckdb)."""
    return "catalog.A.duckdb" if layout == "slots" else "catalog.duckdb"


def _refusal_head(target: Path) -> str:
    """The lead's wording contract for the in-process refusal (bug-212 r2, 2026-11-13), the
    tracked line and the `ls-files`-failure line alike: `refusing to open <target> read-write
    in-process: ...`. `target` is the FULL path of the catalog the open would land on, not its
    basename: the tracked-names list `(catalog.A.duckdb, ...)` already carries the basename, so
    a line that dropped the target still matched the basename (GREEN r2 mutations K6/K8
    survived). "open ... read-write", not "write": `_read_store()` with no replica and no
    daemon reaches the same `_store_rw()` for a READ (GREEN r2 flag 5, lead ruling)."""
    return f"refusing to open {target} read-write in-process:"


def _refusal_lines(stderr: str, target: Path) -> list[str]:
    """`Error:` lines carrying `_refusal_head(target)` -- the full target path -- AND both
    remedies (untrack the catalog; start the daemon)."""
    head = _refusal_head(target)
    out = []
    for ln in stderr.splitlines():
        if not ln.startswith("Error:"):
            continue
        low = ln.lower()
        if head in ln and ("untrack" in low or "rm --cached" in low) and "daemon" in low:
            out.append(ln)
    return out


def _stale_socket(path: Path) -> None:
    """A unix socket FILE with no listener: bound, then closed without unlinking -- what a
    daemon killed with SIGKILL leaves."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        s.bind(str(path))
    finally:
        s.close()
    assert path.is_socket(), f"fixture: {path} is not a socket file"


@pytest.mark.timeout(300)
@pytest.mark.parametrize("mode", ["files", "since"])
def test_an_in_process_sync_refuses_to_write_a_git_tracked_catalog(tracked_repo, mode):
    """a2: `rmx sync --files <f>` and `rmx sync --since HEAD~1`, no daemon, cwd = the main
    checkout (no `REFMATRIX_ROOT`, as a hook runs it): one loud refusal, non-zero exit, the
    tracked catalog untouched."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    path = repo.proj / "main_new.py"
    path.write_text("def main_new():\n    return 3\n", encoding="utf-8")
    _quiet(repo.proj, repo, "add", "main_new.py")
    _quiet(repo.proj, repo, "commit", "-q", "-m", "a commit to sync")
    before = _catalog_digests(repo.store)
    argv = (["sync", "--files", str(path)] if mode == "files"
            else ["sync", "--since", "HEAD~1"])
    r = subprocess.run([sys.executable, str(_entry(repo.base)), *argv], cwd=str(repo.proj),
                       env=_base_env(), capture_output=True, text=True, timeout=240)
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    after = _catalog_digests(repo.store)
    changed = sorted(n for n in before if after.get(n) != before[n])
    assert TRACEBACK not in r.stderr, f"[{layout}] `rmx {' '.join(argv)}` crashed\n{text}"
    assert not changed, (f"[{layout}] in-process `rmx {' '.join(argv)}` wrote the git-tracked "
                         f"catalog {changed} (exit {r.returncode})\n{text}")
    assert r.returncode != 0, \
        f"[{layout}] `rmx {' '.join(argv)}` on a tracked catalog exited 0\n{text}"
    target = repo.store / _target_catalog(layout)
    assert len(_refusal_lines(r.stderr, target)) == 1, \
        f"[{layout}] no single `Error:` line `{_refusal_head(target)} ...` with the remedy " \
        f"(untrack it, or start the daemon)\n{text}"
    assert _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] git sees the tracked catalog modified:\n{_status_refmatrix_catalogs(repo.proj)}"


def _status_refmatrix_catalogs(co: Path) -> str:
    r = subprocess.run(["git", "-C", str(co), "status", "--porcelain", "--",
                        *[f".refmatrix/{n}" for n in WRITER_CATALOG_FILES]],
                       env=_base_env(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"git status: {r.stdout}{r.stderr}"
    return r.stdout


@pytest.mark.timeout(300)
def test_post_commit_with_a_stale_socket_on_a_tracked_catalog_refuses_loudly(tracked_repo):
    """a2 through the GENERATED post-commit: the main checkout tracks its catalog and holds a
    socket file with no listener (a crashed daemon's leftover), so a socket-presence gate
    passes. The tracked catalog must be left byte-identical; if the hook ran `rmx`, the
    refusal must be loud on the committing terminal (its `Error:` line naming the tracked file
    and the remedy, then the hook's `rmx sync FAILED` line). The git op itself still exits 0."""
    repo, layout = tracked_repo
    sock = repo.store / dm.SOCKET_NAME
    _stale_socket(sock)
    assert not dm.ping(repo.store), "fixture: something answers on the stale socket"
    assert _status_refmatrix_catalogs(repo.proj) == "", "fixture: the catalog is already dirty"
    before = _catalog_digests(repo.store)
    (repo.proj / "main_new.py").write_text("def main_new():\n    return 3\n", encoding="utf-8")
    _quiet(repo.proj, repo, "add", "main_new.py")
    r = _hooked(repo.proj, repo, "commit", "-q", "-m", "commit beside a stale socket")
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}\nrmx calls: {_calls(repo)}"
    assert r.returncode == 0, f"the git op itself failed\n{text}"
    assert "hooks/post-commit" in _hooks_ran(repo), "fixture: git never ran post-commit"
    after = _catalog_digests(repo.store)
    changed = sorted(n for n in before if after.get(n) != before[n])
    assert TRACEBACK not in r.stderr, f"[{layout}] post-commit crashed\n{text}"
    assert not changed, (f"[{layout}] post-commit beside a stale socket wrote the git-tracked "
                         f"catalog {changed}\ngit status:\n"
                         f"{_status_refmatrix_catalogs(repo.proj)}\n{text}")
    if _calls(repo):
        target = repo.store / _target_catalog(layout)
        assert len(_refusal_lines(r.stderr, target)) == 1 and FAILED_LINE in r.stderr, \
            f"[{layout}] post-commit ran rmx beside a stale socket and the refusal was not " \
            f"loud (one `Error:` `{_refusal_head(target)} ...` + the remedy, then " \
            f"`{FAILED_LINE}`)\n{text}"


@pytest.mark.timeout(300)
def test_an_in_process_sync_of_a_store_outside_any_git_repo_still_writes():
    """GUARD (passes at HEAD) against an over-broad a2 fix: a store that is not inside any git
    repository (`git ls-files` fails there) is not "tracked" -- the in-process sync indexes."""
    base = Path(rmx_sandbox.short_root("b212n-")).resolve()
    try:
        proj = base / "proj"
        root = proj / ".refmatrix"
        s = Store(root)
        s.init()
        s.close()
        probe = subprocess.run(["git", "-C", str(proj), "rev-parse", "--git-dir"],
                               env=_base_env(), capture_output=True, text=True)
        assert probe.returncode != 0, f"fixture: {proj} is inside a git repo: {probe.stdout}"
        f = proj / "loose.py"
        f.write_text("def loose():\n    return 5\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(_entry(base)), "sync", "--files", str(f)],
                           cwd=str(proj), env=_base_env(), capture_output=True, text=True,
                           timeout=240)
        text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"
        assert r.returncode == 0 and TRACEBACK not in r.stderr, \
            f"in-process `rmx sync --files` on a store outside git failed\n{text}"
        st = Store(root)
        try:
            n = st._connect().execute("SELECT count(*) FROM entities WHERE path = ?",
                                      (str(f),)).fetchone()[0]
        finally:
            st.close()
        assert int(n) > 0, f"the sync did not index {f.name}\n{text}"
    finally:
        shutil.rmtree(base, ignore_errors=True)


# ---- folded from test_bug212_r2_red.py: bug-212 r2 RED: kill the four mutations GREEN r1 left alive (G3, E1, E2, W1), and move the 

def _digests(store: Path) -> dict[str, str]:
    return {n: hashlib.sha256((store / n).read_bytes()).hexdigest()
            for n in WRITER_CATALOG_FILES if (store / n).exists()}


def _changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    return sorted(n for n in before if after.get(n) != before[n])


def _errors(stderr: str) -> list[str]:
    return [ln for ln in stderr.splitlines() if ln.startswith("Error:")]


def _corrupt_index(proj: Path) -> None:
    """Overwrite `.git/index` with bytes that are not an index, and prove `ls-files` now fails
    while `rev-parse --show-toplevel` (the hooks' first line) still works."""
    (proj / ".git" / "index").write_bytes(b"not a git index -- bug-212 r2\n" * 4)
    ls = subprocess.run(["git", "-C", str(proj), "ls-files"], env=_base_env(),
                        capture_output=True, text=True, timeout=60)
    assert ls.returncode != 0, f"fixture: ls-files still works on the corrupt index: {ls.stdout}"
    top = subprocess.run(["git", "-C", str(proj), "rev-parse", "--show-toplevel"],
                         env=_base_env(), capture_output=True, text=True, timeout=60)
    assert top.returncode == 0 and Path(top.stdout.strip()).resolve() == proj, \
        f"fixture: rev-parse --show-toplevel fails on the corrupt index: {top.stdout}{top.stderr}"


@pytest.fixture
def corrupt_index_repo():
    """A repo `proj` whose store is COMMITTED (catalog.duckdb tracked -- the b-1 shape) and whose
    `.git/index` is then corrupted. Generated hooks installed, recording shim written. No daemon."""
    base = Path(rmx_sandbox.short_root("b212x-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / "README.md").write_text("r\n", encoding="utf-8")
        r.store.mkdir()
        (r.store / "CLAUDE.md").write_text(CLAUDE_MD, encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c0 (the store committed)")
        (r.proj / "two.py").write_text("def two():\n    return 2\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c1")
        hooks_mod._install_git_hooks(r.proj, apply=True, force=True)
        _write_shim(r)
        _corrupt_index(r.proj)
        assert not (r.store / dm.SOCKET_NAME).exists(), "fixture: a daemon socket exists"
        yield r
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _rev(proj: Path, ref: str) -> str:
    r = subprocess.run(["git", "-C", str(proj), "rev-parse", ref], env=_base_env(),
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"rev-parse {ref}: {r.stderr}"
    return r.stdout.strip()


# =============================================================================================
# G3: the shell gate -- a failing `git ls-files` is said on stderr and syncs nothing
# =============================================================================================

@pytest.mark.timeout(300)
@pytest.mark.parametrize("hook", sorted(hooks_mod.GIT_HOOK_SCRIPTS))
def test_a_hook_whose_git_ls_files_fails_says_so_and_does_not_sync(corrupt_index_repo, hook):
    """G3: the gate cannot ask git whether the catalog is tracked (corrupt index). Unknown is
    not "untracked": the hook prints `refmatrix: <hook>: git ls-files failed; not syncing`,
    runs no `rmx`, and exits 0 (a hook failure must not fail the user's git op)."""
    repo = corrupt_index_repo
    head, prev = _rev(repo.proj, "HEAD"), _rev(repo.proj, "HEAD~1")
    argv = {"post-checkout": [prev, head, "1"]}.get(hook, [])
    stdin = f"{prev} {head}\n" if hook == "post-rewrite" else None
    before = _digests(repo.store)
    r = subprocess.run([str(repo.proj / ".git" / "hooks" / hook), *argv], cwd=str(repo.proj),
                       env=_hook_env(repo), input=stdin, capture_output=True, text=True,
                       timeout=240)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}\nrmx calls: {_calls(repo)}"
    assert r.returncode == 0, f"{hook} with a failing ls-files exited non-zero\n{text}"
    assert TRACEBACK not in r.stderr, f"{hook} crashed\n{text}"
    said = f"refmatrix: {hook}: git ls-files failed; not syncing"
    assert said in r.stderr.splitlines(), \
        f"{hook}: `git ls-files` failed and the hook did not say `{said}` on stderr\n{text}"
    assert not _calls(repo), f"{hook} ran rmx although it could not tell whether git tracks " \
                             f"the catalog\n{text}"
    assert _changed(before, _digests(repo.store)) == [], f"{hook} wrote the catalog\n{text}"


# =============================================================================================
# E2: the Python check -- a failing `git ls-files` raises, and the CLI refuses in one line
# =============================================================================================

def test_git_tracked_catalogs_raises_when_ls_files_fails(corrupt_index_repo):
    """E2, the function: inside a repository whose `ls-files` fails, the answer is UNKNOWN --
    `TrackedCatalogCheckError` naming the git failure -- never `[]` ("untracked")."""
    repo = corrupt_index_repo
    with pytest.raises(store_mod.TrackedCatalogCheckError) as ei:
        got = store_mod.git_tracked_catalogs(repo.store)
        pytest.fail(f"git_tracked_catalogs returned {got!r} on a corrupt index")
    assert "ls-files" in str(ei.value), f"the error does not name the failing git call: {ei.value}"


@pytest.mark.timeout(300)
def test_an_in_process_sync_refuses_when_git_ls_files_fails(corrupt_index_repo):
    """E2, end to end: `rmx sync --files <f>`, no daemon. Whether git tracks the catalog is
    unknown, so the in-process open is refused: ONE `Error:` line
    `refusing to open <full catalog path> read-write in-process: ...` that names the failing
    `ls-files` with its exit code and both remedies; exit non-zero, catalog bytes unchanged.
    The full path is required because GREEN r2's mutation K8 (the target dropped from this
    line) survived a basename check (r3 RED, lead 2026-11-13)."""
    repo = corrupt_index_repo
    f = repo.proj / "two.py"
    before = _digests(repo.store)
    r = subprocess.run([sys.executable, str(_entry(repo.base)), "sync", "--files", str(f)],
                       cwd=str(repo.proj), env=_base_env(), capture_output=True, text=True,
                       timeout=240)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    changed = _changed(before, _digests(repo.store))
    assert TRACEBACK not in r.stderr, f"`rmx sync` crashed on a failing ls-files\n{text}"
    assert not changed, f"`rmx sync` wrote {changed} although git could not say whether it " \
                        f"tracks them\n{text}"
    assert r.returncode != 0, f"`rmx sync` exited 0 on a failing ls-files\n{text}"
    errs = _errors(r.stderr)
    assert len(errs) == 1, f"expected exactly one `Error:` line, got {errs}\n{text}"
    low = errs[0].lower()
    head = _refusal_head(repo.store / "catalog.duckdb")
    assert head in errs[0], f"the refusal does not start `{head}`: {errs[0]!r}"
    assert "ls-files exited" in low and ("untrack" in low or "rm --cached" in low) \
        and "daemon" in low, \
        f"the refusal does not name the failing ls-files (with its exit code) and both " \
        f"remedies: {errs[0]!r}"


# =============================================================================================
# E1: the store's repository answers, not the hook's
# =============================================================================================

def _make_tracked_store_repo(proj: Path, repo: Repo) -> Path:
    """`proj` becomes a repo whose store (legacy `catalog.duckdb`) is committed."""
    proj.mkdir()
    _quiet(proj, repo, "init", "-q", "--template=", "-b", "main")
    store = proj / ".refmatrix"
    s = Store(store)
    s.init()
    s.close()
    (proj / "b.txt").write_text("b\n", encoding="utf-8")
    _quiet(proj, repo, "add", "-A")
    _quiet(proj, repo, "commit", "-q", "-m", "B: the store committed")
    ls = subprocess.run(["git", "-C", str(proj), "ls-files", ".refmatrix/catalog.duckdb"],
                        env=_base_env(), capture_output=True, text=True, timeout=60)
    assert ls.stdout.split() == [".refmatrix/catalog.duckdb"], f"fixture: B tracks {ls.stdout!r}"
    return store


@pytest.fixture
def two_repos():
    """Repo A (`proj`, store ignored) with a linked worktree `wt` that holds its own ignored
    store (so the generated gate lets the hook through), the generated hooks, and a shim that
    records `$GIT_DIR`. Repo B (`b`) whose store's catalog is COMMITTED. No daemon anywhere."""
    base = Path(rmx_sandbox.short_root("b212e-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / ".gitignore").write_text(".refmatrix/\n", encoding="utf-8")
        (r.proj / "a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "A c0")
        wt = base / "wt"
        _quiet(r.proj, r, "worktree", "add", "-q", "-b", "feature", str(wt), "main")
        s = Store(wt / ".refmatrix")
        s.init()
        s.close()
        hooks_mod._install_git_hooks(r.proj, apply=True, force=True)
        r.bindir.mkdir()
        entry = r.bindir / "rmx_entry.py"
        entry.write_text("import sys\nfrom refmatrix.cli import cli_entry\nsys.exit(cli_entry())\n",
                         encoding="utf-8")
        shim = r.bindir / "rmx"
        shim.write_text("#!/bin/sh\n"
                        f"printf '%s\\t%s\\t%s\\n' \"$PWD\" \"${{GIT_DIR-<unset>}}\" \"$*\" "
                        f">> '{r.calls_log}'\n"
                        f"exec '{sys.executable}' '{entry}' \"$@\"\n", encoding="utf-8")
        shim.chmod(0o755)
        b_store = _make_tracked_store_repo(base / "b", r)
        yield r, wt, b_store
    finally:
        dm.stop_daemon(base / "b" / ".refmatrix")
        shutil.rmtree(base, ignore_errors=True)


def _git_dir_calls(repo: Repo) -> list[tuple[str, str, str]]:
    if not repo.calls_log.exists():
        return []
    out = []
    for ln in repo.calls_log.read_text(encoding="utf-8").splitlines():
        pwd, git_dir, argv = (ln.split("\t", 2) + ["", ""])[:3]
        out.append((pwd, git_dir, argv))
    return out


def test_git_tracked_catalogs_ignores_a_foreign_git_dir_in_the_environment(two_repos,
                                                                          monkeypatch):
    """E1, the function: with A's worktree `GIT_DIR` (absolute) in the environment, the answer
    for B's store is B's -- its committed `catalog.duckdb` -- not what A's index says."""
    repo, wt, b_store = two_repos
    gd = subprocess.run(["git", "-C", str(wt), "rev-parse", "--absolute-git-dir"],
                        env=_base_env(), capture_output=True, text=True, timeout=60).stdout.strip()
    assert "/worktrees/" in gd, f"fixture: not a linked worktree's git dir: {gd}"
    monkeypatch.setenv("GIT_DIR", gd)
    assert store_mod.git_tracked_catalogs(b_store) == ["catalog.duckdb"], \
        "git_tracked_catalogs answered from the hook's repository (GIT_DIR in the env), not " \
        "from the repository that contains the store"


@pytest.mark.timeout(300)
def test_a_worktree_hook_of_one_repo_cannot_vouch_for_a_store_in_another(two_repos):
    """E1, end to end: `REFMATRIX_ROOT` names B's store; a commit in A's worktree fires the
    generated post-commit, which runs `rmx sync` with A's absolute `GIT_DIR` exported. B's
    catalog is tracked, so the in-process sync into it is refused, loudly, bytes unchanged."""
    repo, wt, b_store = two_repos
    (wt / "w.py").write_text("def w():\n    return 3\n", encoding="utf-8")
    _quiet(wt, repo, "add", "w.py")
    before = _digests(b_store)
    env = {**_hook_env(repo), "REFMATRIX_ROOT": str(b_store)}
    r = subprocess.run(["git", "-C", str(wt), "commit", "-q", "-m", "commit in A's worktree"],
                       env=env, capture_output=True, text=True, timeout=240)
    calls = _git_dir_calls(repo)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}\nrmx calls: {calls}"
    assert r.returncode == 0, f"the commit itself failed\n{text}"
    syncs = [c for c in calls if c[2].startswith("sync")]
    assert syncs, f"fixture: post-commit in A's worktree ran no `rmx sync`\n{text}"
    git_dir = syncs[0][1]
    assert git_dir.startswith("/") and "/worktrees/" in git_dir, \
        f"fixture: the worktree hook did not export an absolute GIT_DIR (got {git_dir!r}); " \
        f"this is not the E1 shape\n{text}"
    changed = _changed(before, _digests(b_store))
    assert TRACEBACK not in r.stderr, f"the hook's rmx crashed\n{text}"
    assert not changed, (f"the in-process sync wrote B's git-tracked {changed}: the tracked-"
                         f"catalog check read A's repository through the exported GIT_DIR\n{text}")
    target = b_store / "catalog.duckdb"
    assert len(_refusal_lines(r.stderr, target)) == 1 and FAILED_LINE in r.stderr, \
        f"the refusal was not loud (one `Error:` `{_refusal_head(target)} ...` + the remedy, " \
        f"then `{FAILED_LINE}`)\n{text}"
    assert _status_refmatrix_catalogs(b_store.parent) == "", "git sees B's catalog modified"


# =============================================================================================
# W1: the vanished-cwd remedy never tells the user to set what they already set
# =============================================================================================

def test_the_cwd_gone_remedy_depends_on_refmatrix_root(monkeypatch):
    """W1, the function: unset -> "set REFMATRIX_ROOT" is offered; set -> it is not."""
    from refmatrix.workdir import cwd_gone_message
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    assert "set REFMATRIX_ROOT" in cwd_gone_message(), cwd_gone_message()
    monkeypatch.setenv("REFMATRIX_ROOT", "/tmp/somewhere/.refmatrix")
    msg = cwd_gone_message()
    assert "set REFMATRIX_ROOT" not in msg, \
        f"with REFMATRIX_ROOT already set the remedy still says to set it: {msg!r}"
    assert "exist" in msg.lower(), f"the remedy does not say to cd to an existing dir: {msg!r}"


@pytest.fixture
def w1_store():
    base = Path(rmx_sandbox.short_root("b212w-")).resolve()
    root = base / "st" / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    try:
        yield base, root
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(120)
@pytest.mark.parametrize("root_set", [True, False], ids=["root-set", "root-unset"])
def test_a_vanished_cwd_error_offers_refmatrix_root_only_when_unset(w1_store, root_set):
    """W1, end to end (`rmx stats` in a deleted cwd): the one `Error:` line names the gone
    directory; it says "set REFMATRIX_ROOT" exactly when REFMATRIX_ROOT is unset."""
    base, root = w1_store
    env = _base_env()
    if root_set:
        env["REFMATRIX_ROOT"] = str(root)
    r = _vanished([sys.executable, str(_entry(base)), "stats"], env)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    assert len(errs) == 1 and "director" in errs[0].lower(), \
        f"expected one `Error:` line naming the gone working directory\n{text}"
    if root_set:
        assert "set REFMATRIX_ROOT" not in errs[0], \
            f"REFMATRIX_ROOT is set and the remedy still says to set it: {errs[0]!r}"
    else:
        assert "set REFMATRIX_ROOT" in errs[0], \
            f"REFMATRIX_ROOT is unset and the remedy does not offer it: {errs[0]!r}"


@pytest.mark.timeout(120)
@pytest.mark.parametrize("root_set", [True, False], ids=["root-set", "root-unset"])
def test_cctree_in_a_vanished_cwd_says_pass_project(w1_store, root_set):
    """W1, cctree: its remedy is its own flag. `rmx cctree` in a deleted cwd says
    "pass --project", and never "set REFMATRIX_ROOT" (cctree does not read it)."""
    base, root = w1_store
    env = _base_env()
    if root_set:
        env["REFMATRIX_ROOT"] = str(root)
    r = _vanished([sys.executable, str(_entry(base)), "cctree"], env)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    assert len(errs) == 1, f"expected one `Error:` line\n{text}"
    assert "pass --project" in errs[0] and "set REFMATRIX_ROOT" not in errs[0], \
        f"cctree's remedy is not `pass --project`: {errs[0]!r}"


# =============================================================================================
# a2 at the write control point: every in-process writer refuses a git-tracked catalog
# =============================================================================================

_MEMORY_FILE = """---
gmd: "0.1"
id: feedback_bug212_r2_probe
title: "bug-212 r2 probe memory"
tags: [feedback, probe]
metadata:
  node_type: memory
  type: feedback
---

# bug-212 r2 probe memory {#root}

A probe body for the write-control-point refusal (bug-212 r2).
"""

WRITERS = ["ingest", "memory-add", "bridge"]


def _writer_argv(writer: str, proj: Path, base: Path) -> list[str]:
    """The CLI argv for one in-process writer, with its input made under `proj` / `base`."""
    if writer == "ingest":
        pkg = proj / "pkg"
        pkg.mkdir(exist_ok=True)
        (pkg / "mod_r2.py").write_text("def mod_r2():\n    return 7\n", encoding="utf-8")
        return ["ingest", str(pkg)]
    if writer == "memory-add":
        return ["memory", "add", "bug212_r2_probe", "-c", "a probe body (bug-212 r2)"]
    assert writer == "bridge"
    memdir = base / "memdir"
    memdir.mkdir(exist_ok=True)
    (memdir / "feedback_bug212_r2_probe.md").write_text(_MEMORY_FILE, encoding="utf-8")
    return ["ingest-gmd", "--as-memory", str(memdir)]


def _landed(writer: str, store: Path, proj: Path) -> bool:
    """Did the writer's row reach the catalog (read after the process exited; no daemon)?"""
    s = Store(store)
    try:
        con = s._connect()
        if writer == "ingest":
            n = con.execute("SELECT count(*) FROM entities WHERE path = ?",
                            (str(proj / "pkg" / "mod_r2.py"),)).fetchone()[0]
        elif writer == "memory-add":
            n = con.execute("SELECT count(*) FROM entities WHERE kind = 'memory' AND name = ?",
                            ("bug212_r2_probe",)).fetchone()[0]
        else:
            n = con.execute("SELECT count(*) FROM entities WHERE kind = 'memory' AND "
                            "(name LIKE ? OR path LIKE ?)",
                            ("%bug212_r2_probe%", "%feedback_bug212_r2_probe%")).fetchone()[0]
    finally:
        s.close()
    return int(n) > 0


def _run_writer(writer: str, proj: Path, base: Path) -> subprocess.CompletedProcess:
    argv = _writer_argv(writer, proj, base)
    return subprocess.run([sys.executable, str(_entry(base)), *argv], cwd=str(proj),
                          env=_base_env(), capture_output=True, text=True, timeout=240)


@pytest.mark.timeout(300)
@pytest.mark.parametrize("writer", WRITERS)
def test_every_in_process_writer_refuses_a_git_tracked_catalog(tracked_repo, writer):
    """a2 at `_store_rw()`: no daemon, cwd = the main checkout of a repo that commits its
    catalog. The writer refuses with ONE `Error:` line naming the file the write would land in
    and both remedies (untrack it, or start the daemon), exit non-zero, catalog bytes
    unchanged, `git status` clean."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    before = _digests(repo.store)
    r = _run_writer(writer, repo.proj, repo.base)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    changed = _changed(before, _digests(repo.store))
    assert TRACEBACK not in r.stderr, f"[{layout}] `{writer}` crashed\n{text}"
    assert not changed, (f"[{layout}] in-process `{writer}` wrote the git-tracked catalog "
                         f"{changed} (exit {r.returncode})\n{text}")
    assert r.returncode != 0, f"[{layout}] `{writer}` on a tracked catalog exited 0\n{text}"
    errs = _errors(r.stderr)
    target = repo.store / _target_catalog(layout)
    assert len(errs) == 1 and _refusal_lines(r.stderr, target) == errs, \
        f"[{layout}] `{writer}`: expected ONE `Error:` line `{_refusal_head(target)} ...` " \
        f"with the remedy (untrack it, or start the daemon); got {errs}\n{text}"
    assert _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] git sees the tracked catalog modified after `{writer}`"


def test_the_write_control_point_itself_refuses_a_git_tracked_catalog(tracked_repo,
                                                                     monkeypatch):
    """a2: the refusal lives IN `cli._store_rw()` -- the one in-process writer every command
    reaches -- not per command. Called directly on a tracked store, it raises a
    `ClickException` `refusing to open <full target path> read-write in-process: ...` BEFORE
    the catalog opens; the bytes are unchanged.

    "Before it opens" is observed, not inferred from the bytes (GREEN r2 mutation K5 -- a
    `s._connect()` ahead of the refusal -- left the bytes unchanged and passed this test; only
    the subprocess writers caught it): `Store._connect` is wrapped by a RECORDER that calls the
    real method and notes the catalog it opened. A double of a collaborator, not of the SUT
    (registered in workflow/test_mock_registry.md); no connect may name this store's catalog."""
    import click

    from refmatrix import cli
    repo, layout = tracked_repo
    monkeypatch.setenv("REFMATRIX_ROOT", str(repo.store))
    monkeypatch.chdir(repo.proj)
    connects: list[str] = []
    real_connect = Store._connect

    def recording_connect(self, *a, **kw):
        connects.append(str(getattr(self, "db_path", "?")))
        return real_connect(self, *a, **kw)

    monkeypatch.setattr(Store, "_connect", recording_connect)
    before = _digests(repo.store)
    opened = None
    try:
        with pytest.raises(click.ClickException) as ei:
            opened = cli._store_rw()
    finally:
        if opened is not None:
            opened.close()
    target = repo.store / _target_catalog(layout)
    assert _refusal_head(target) in ei.value.message, \
        f"[{layout}] the refusal does not start `{_refusal_head(target)}`: {ei.value.message!r}"
    opened_here = [c for c in connects if Path(c).parent == repo.store]
    assert not opened_here, \
        f"[{layout}] `_store_rw()` connected to {opened_here} BEFORE refusing: the refusal " \
        f"must come before the catalog opens"
    assert _changed(before, _digests(repo.store)) == [], f"[{layout}] the catalog changed"


# A READ with no replica file and no daemon reaches `_store_rw()` too: `_read_store()` ->
# `_reader_store()` finds no replica -> `_store()` -> `_store_rw()`, which opens the WRITER
# catalog read-write and flushes on close. Refusing that on a tracked catalog is correct
# (fail-closed; lead ruling on GREEN r2 flag 5, 2026-11-13), but the line must not claim a
# write -- hence "open ... read-write".
#
# Measured 2026-11-13 at ed36b6a: "no catalog.read.duckdb" alone does NOT reach that path.
# `cli._replica_reader_path()` falls back to the INACTIVE slot (`active` marker) or to the
# legacy `catalog.duckdb`, and opens it read-only -- so in `tracked_repo`'s two layouts a read
# is served (`pairs show` exit 0, bytes unchanged). The fall-through needs every reader file
# absent: `active` = A with only `catalog.A.duckdb` on disk (no B, no legacy file, no snapshot,
# no `read_only.duckdb`). That is the RED fixture; the two common layouts are the GUARD.
READ_ARGVS = [["pairs", "show", "foo_bar"], ["memory", "get", "bug212_r2_absent"]]


@pytest.fixture
def slot_only_tracked_repo():
    """A repo whose committed store is ONE rotation slot: `active` = A, `catalog.A.duckdb`, and
    no other catalog or reader file. No daemon. Short resolved `/tmp` root."""
    base = Path(rmx_sandbox.short_root("b212r-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        r.store.mkdir()
        (r.store / "CLAUDE.md").write_text(CLAUDE_MD, encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        legacy = r.store / "catalog.duckdb"
        shutil.copyfile(legacy, r.store / "catalog.A.duckdb")
        legacy.unlink()
        (r.store / "active").write_text("A\n", encoding="utf-8")
        for name in ("catalog.B.duckdb", "catalog.duckdb", "catalog.read.duckdb",
                     "read_only.duckdb"):
            assert not (r.store / name).exists(), f"fixture: {name} exists"
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c0 (one slot committed)")
        assert store_mod.git_tracked_catalogs(r.store) == ["catalog.A.duckdb"], \
            "fixture: catalog.A.duckdb is not tracked"
        yield r
    finally:
        dm.stop_daemon(r.store)
        shutil.rmtree(base, ignore_errors=True)


def _run_read(repo: Repo, argv: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_entry(repo.base)), *argv], cwd=str(repo.proj),
                          env=_base_env(), capture_output=True, text=True, timeout=240)


@pytest.mark.timeout(300)
@pytest.mark.parametrize("argv", READ_ARGVS, ids=["pairs-show", "memory-get"])
def test_a_read_with_no_replica_on_a_tracked_catalog_is_refused_as_an_open(
        slot_only_tracked_repo, argv):
    """GREEN r2 flag 5, lead ruling: no reader file of any kind, no daemon, a tracked catalog.
    The read falls to the writer catalog through `_store_rw()`; it is refused with ONE
    `Error:` line `refusing to open <full target path> read-write in-process: ...` (both
    remedies), exit non-zero, catalog bytes unchanged -- and the line does not say "write"."""
    repo = slot_only_tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    before = _digests(repo.store)
    r = _run_read(repo, argv)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    changed = _changed(before, _digests(repo.store))
    assert TRACEBACK not in r.stderr, f"`rmx {' '.join(argv)}` crashed\n{text}"
    assert not changed, f"`rmx {' '.join(argv)}` (a read) changed the tracked catalog " \
                        f"{changed}\n{text}"
    assert r.returncode != 0, f"`rmx {' '.join(argv)}` exited 0\n{text}"
    errs = _errors(r.stderr)
    target = repo.store / "catalog.A.duckdb"
    assert len(errs) == 1 and _refusal_lines(r.stderr, target) == errs, \
        f"`rmx {' '.join(argv)}`: expected ONE `Error:` line `{_refusal_head(target)} ...` " \
        f"with both remedies; got {errs}\n{text}"
    # m-1 (ch-bsd r2, L72, 2026-11-13): the TAIL must not claim a write either -- 67f55cb's
    # line said "the write would modify a committed file ... so the write goes through it".
    low = errs[0].lower()
    assert "in-process write" not in low and "the write" not in low, \
        f"a READ's refusal claims a write: {errs[0]!r}"


@pytest.mark.timeout(300)
def test_a_read_on_a_tracked_store_with_a_reader_file_is_served_not_refused(tracked_repo):
    """GUARD (passes at ed36b6a) against an over-broad fix: in `tracked_repo`'s layouts a
    reader file exists (the inactive slot, or the legacy catalog), so `rmx pairs show` is served
    read-only from it -- exit 0, no refusal line, catalog bytes unchanged."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    before = _digests(repo.store)
    r = _run_read(repo, ["pairs", "show", "foo_bar"])
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0 and TRACEBACK not in r.stderr and not _errors(r.stderr), \
        f"[{layout}] a read with a reader file on disk failed\n{text}"
    assert _changed(before, _digests(repo.store)) == [], f"[{layout}] the read changed the catalog"


@pytest.fixture(params=["no-repo", "ignored"])
def writable_store(request):
    """GUARD fixture: a store `proj/.refmatrix` that is in no git repository, or in one whose
    `.gitignore` ignores `.refmatrix/` (the catalog is untracked)."""
    kind = request.param
    base = Path(rmx_sandbox.short_root("b212g-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        if kind == "ignored":
            _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
            (r.proj / ".gitignore").write_text(".refmatrix/\n", encoding="utf-8")
        s = Store(r.store)
        s.init()
        s.close()
        if kind == "ignored":
            _quiet(r.proj, r, "add", "-A")
            _quiet(r.proj, r, "commit", "-q", "-m", "c0 (store ignored)")
            assert store_mod.git_tracked_catalogs(r.store) == [], "fixture: catalog tracked"
        else:
            probe = subprocess.run(["git", "-C", str(r.proj), "rev-parse", "--git-dir"],
                                   env=_base_env(), capture_output=True, text=True)
            assert probe.returncode != 0, f"fixture: {r.proj} is inside a git repo"
        yield r, kind
    finally:
        dm.stop_daemon(r.store)
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(300)
@pytest.mark.parametrize("writer", WRITERS)
def test_every_in_process_writer_still_writes_an_untracked_catalog(writable_store, writer):
    """GUARD (passes at HEAD) against an over-broad fix: a store in no repository, or with an
    ignored catalog, is written in-process -- exit 0, no `Error:` line, the row lands."""
    repo, kind = writable_store
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    r = _run_writer(writer, repo.proj, repo.base)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0 and TRACEBACK not in r.stderr and not _errors(r.stderr), \
        f"[{kind}] in-process `{writer}` on an untracked catalog failed\n{text}"
    assert _landed(writer, repo.store, repo.proj), \
        f"[{kind}] in-process `{writer}` exited 0 but its row is not in the catalog\n{text}"


# ---- folded from test_bug212_r4_red.py: bug-212 r4 RED: ch-bsd r2 (`workflow/bullshit/2026-11-13-1556-bug212-r2-r3-67f55cb.md`, DI 

# bug-417: a repo-wide guard; scripts/repo-guards.py adds it to a run by its labels


SRC = Path(__file__).resolve().parents[1] / "src" / "refmatrix"


def _cli(repo: Repo, argv: list[str], env: "dict | None" = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(_entry(repo.base)), *argv], cwd=str(repo.proj),
                          env=env or _base_env(), capture_output=True, text=True, timeout=240)


def _assert_refused_cli(repo: Repo, layout: str, what: str, r: subprocess.CompletedProcess,
                        before: dict[str, str]) -> None:
    """The r2/r3 contract, for any in-process opener: no traceback; catalog bytes unchanged;
    exit non-zero; exactly ONE `Error:` line `refusing to open <full target> read-write
    in-process: ...` with both remedies; `git status` shows no catalog modified."""
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    changed = _changed(before, _digests(repo.store))
    status = _status_refmatrix_catalogs(repo.proj)
    assert TRACEBACK not in r.stderr, f"[{layout}] {what} crashed\n{text}"
    assert not changed and status == "", (
        f"[{layout}] {what} wrote the git-tracked catalog {changed} (exit {r.returncode})\n"
        f"git status:\n{status}\n{text}")
    assert r.returncode != 0, f"[{layout}] {what} on a tracked catalog exited 0\n{text}"
    target = repo.store / _target_catalog(layout)
    errs = _errors(r.stderr)
    assert len(errs) == 1 and _refusal_lines(r.stderr, target) == errs, (
        f"[{layout}] {what}: expected ONE `Error:` line `{_refusal_head(target)} ...` with both "
        f"remedies; got {errs}\n{text}")


# =============================================================================================
# b-1: every in-process opener refuses a git-tracked catalog, not only the `_store_rw()` ones
# =============================================================================================

SEED = "bug212_r4_seed"
EMPTY_PARTITION = "bug212r4empty"


def _seed_and_commit(repo: Repo) -> None:
    """Put a concept `SEED` (a target for `protect` / `noise`) and an empty partition
    `EMPTY_PARTITION` (a target for `partition drop`) in the committed store, and commit the
    catalog again, hooks off: the catalog is tracked AND clean before the op."""
    s = Store(repo.store)
    try:
        s.add_concept(SEED)
        with s.with_partition(EMPTY_PARTITION):   # registers an empty partition row
            pass
    finally:
        s.close()
    _quiet(repo.proj, repo, "add", "-A", ".refmatrix")
    _quiet(repo.proj, repo, "commit", "-q", "-m", "seed a concept")
    assert _status_refmatrix_catalogs(repo.proj) == "", "fixture: catalog dirty after seeding"


CLI_WRITERS = {
    "add-concept": ["add", "concept", "bug212_r4_new"],
    "add-entity": ["add", "entity", "bug212_r4_doc", "--kind", "doc"],
    "protect": ["protect", SEED],
    "noise": ["noise", SEED],
    "focus-change-subject": ["focus", "change-subject", "bug212 r4 subject", "-s",
                             "bug212-r4-session"],
    "init": ["init", "--no-hooks", "--no-agents"],
    # Found by this file's census, not by ch-bsd r2's: `partition drop` with no daemon opens
    # `Store` imported as `_Store` (cli.py `partition_drop`) and DELETEs the partition row.
    "partition-drop": ["partition", "drop", EMPTY_PARTITION, "-y"],
}


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
@pytest.mark.parametrize("writer", list(CLI_WRITERS))
def test_every_cli_writer_outside_store_rw_refuses_a_git_tracked_catalog(tracked_repo, writer):
    """b-1: the CLI writers that reach `verbs.local_write` (`add concept|entity`, `protect`,
    `noise`) or hand-roll `Store(...)` (`focus change-subject` -> `verbs.change_subject`;
    `init`; `partition drop`), run in-process (no daemon) in the main checkout of a repo that commits its
    catalog. At 67f55cb every one of them writes the committed file."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    _seed_and_commit(repo)
    before = _digests(repo.store)
    argv = list(CLI_WRITERS[writer])
    r = _cli(repo, argv)
    _assert_refused_cli(repo, layout, f"`rmx {' '.join(argv)}`", r, before)


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
def test_the_mcp_memory_add_fallback_refuses_a_git_tracked_catalog(tracked_repo):
    """b-1: MCP `rmx_memory_add` with no daemon falls back to `mcp._t_memory_add`'s own
    `Store(root)`. On a tracked catalog the tool call must come back `isError` carrying the
    refusal (`refusing to open <full target> read-write in-process: ...`, both remedies), the
    server keeps serving, and the catalog bytes are unchanged."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    before = _digests(repo.store)
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
             "params": {"name": "rmx_memory_add",
                        "arguments": {"name": "bug212_r4_mcp",
                                      "content": "probe (bug-212 r4)"}}},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"}]
    stdin = "".join(json.dumps(m) + "\n" for m in msgs)
    r = subprocess.run([sys.executable, str(_entry(repo.base)), "mcp"], cwd=str(repo.proj),
                       env=_base_env(), input=stdin, capture_output=True, text=True,
                       timeout=240)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    replies = {}
    for ln in r.stdout.splitlines():
        try:
            m = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(m, dict) and "id" in m:
            replies[m["id"]] = m
    assert 2 in replies and 3 in replies, f"the MCP server stopped answering\n{text}"
    res = replies[2].get("result") or {}
    body = " ".join(c.get("text", "") for c in res.get("content", []))
    changed = _changed(before, _digests(repo.store))
    assert not changed and _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] MCP rmx_memory_add wrote the git-tracked catalog {changed}: {body!r}"
    target = repo.store / _target_catalog(layout)
    low = body.lower()
    assert res.get("isError") is True and _refusal_head(target) in body \
        and ("untrack" in low or "rm --cached" in low) and "daemon" in low, \
        f"[{layout}] MCP rmx_memory_add did not come back as the refusal: " \
        f"isError={res.get('isError')} body={body!r}"


_PROMOTE_PROBE = r"""
import json, sys
from pathlib import Path
from refmatrix import handoff, stm
root = Path(sys.argv[1])
s = stm.Stm(root, "bug212-r4-promote")
s.record("note", "a focus event for the bug-212 r4 promote probe")
print(json.dumps(handoff._promote_digest(root, s), default=str))
"""


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
def test_the_save_state_promote_fallback_refuses_a_git_tracked_catalog(tracked_repo):
    """b-1: `handoff._promote_digest` (save-state's STM promote) with no daemon opens
    `Store(root)` itself. Its contract is "never raises; returns {"error"}" -- so on a tracked
    catalog it must return `{"error": <the refusal>}` and no `id`, catalog bytes unchanged."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    probe = repo.base / "promote_probe.py"
    probe.write_text(_PROMOTE_PROBE, encoding="utf-8")
    before = _digests(repo.store)
    r = subprocess.run([sys.executable, str(probe), str(repo.store)], cwd=str(repo.proj),
                       env=_base_env(), capture_output=True, text=True, timeout=240)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the promote probe itself failed\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    changed = _changed(before, _digests(repo.store))
    assert not changed and _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] the promote wrote the git-tracked catalog {changed}: {out}"
    target = repo.store / _target_catalog(layout)
    assert "id" not in out and _refusal_head(target) in str(out.get("error", "")), \
        f"[{layout}] the promote did not return the refusal as its error: {out}"


# =============================================================================================
# b-1 bypass guard: the census of every in-process way a writer catalog is opened or replaced
# =============================================================================================
#
# r4 (L72) keyed the census on ONE constructor, `Store(`. ch-bsd r4 (03d7b27, 2026-11-14) found
# `rmx compact` and `rmx migrate-to-duckdb --overwrite` opening the same catalog FILE with the
# raw `open_duckdb` and renaming / unlinking over it -- invisible to a `Store(` scan, and both
# wrote a committed catalog. L95: the census keys on the guarded RESOURCE. Three families:
#   store -- a read-write `Store(` call, under any name `Store` is bound to;
#   raw   -- `open_duckdb(` / `duckdb.connect(` whose path is not the literal ":memory:" and
#            which pass no `read_only=True`;
#   move  -- `.rename(` / `.replace(` / `.unlink(` / `os.replace|rename|remove|unlink(` /
#            `shutil.move(` whose source or target is a catalog path: an expression whose text
#            names a writer catalog (`catalog.duckdb`, `catalog.{slot}.duckdb`,
#            `db_path`), or a local bound to one;
#   copy  -- `shutil.copy|copy2|copyfile|copyfileobj(` whose DESTINATION is a catalog path, and
#            `<catalog path>.write_bytes(` (ch-bsd r5 m-3, L98, 2026-11-14: a copy onto a slot
#            replaces its bytes as surely as a rename; a copy FROM a catalog writes nothing
#            guarded). `os` / `shutil` count under any import alias (daemon.py's `_shutil`).

# Sites (`module:qualname`) that must call the one store-level check (directly or via one
# wrapper) before they open or replace a catalog:
CHECKED_OPENERS = {
    "cli.__init__:_store_rw",          # the CLI's in-process writer (L72)
    "verbs:local_write",      # the verbs' in-process writer (L72)
    "cli.catalog_cmds:compact",            # raw open + rename over the writer slot (L95)
}
# Library sites that open or replace a catalog for a caller, by the function name callers
# call; every caller in src/ must be a checked site.
# S1 (2026-11-19) deleted the only one, `migrate:migrate_catalog` (`rmx migrate-to-duckdb`, L95),
# with the second catalog backend; the mechanism stays for the next library opener.
LIBRARY_OPENERS: "dict[str, str]" = {}
UNCHECKED_ALLOWED = {
    # The daemon IS the single writer; a tracked catalog written through it is the accepted
    # route (lead decisions a1/a2; only bug-214's untracking removes it).
    "daemon:Daemon._reopen_writer",
    "daemon:Daemon.serve_forever",
    "daemon:Daemon._bootstrap_rotation_if_needed",
    # Daemon-only: merges the A/B slots inside the daemon (held by
    # `test_daemon_only_sites_are_called_only_from_the_daemon`).
    "replica_merge:merge_slots",
    # The daemon's replica-merge op installs the merged file over its own slots (os.replace,
    # then `_shutil.copy2` of A onto B), and its slot repair re-clones a missing slot; the
    # rotation bootstrap above copies the legacy catalog onto A and B (`shutil.copy2`). The
    # daemon owns those files.
    "daemon:_op_replica_merge",
    "daemon:Daemon._repair_missing_slot_locked",
    # The hub's global store (`~/.refmatrix/global`), created and owned by the hub.
    "hub:_bootstrap_global_store",
    # The canon partition opened from inside an already-open writer of the same store.
    "store:Store.link_canon",
    # A Store method on an already-open writer (opened through a checked opener or the daemon):
    # rebuilding the index replaces that writer's own file.
    "store:Store.rebuild_index_from_log",
    # The backend opener internals behind every `Store` open (the guard sits at the Store).
    "backend:_open_write",
    "backend:DuckDBBackend.connect",
}

# A WRITER catalog name (`store.WRITER_CATALOG_FILES`, or a slot f-string), a `db_path`, or the
# helpers that return a writer slot path (`cli._active_slot_path()`, the daemon's
# `_replica_file()`); not the read replica `catalog.read.duckdb`, which no writer opens and no
# fleet repo commits. A path reached any other way (a helper not named here) is outside what a
# static scan can see -- the behaviour tests are the backstop.
_CATALOG_TEXT = re.compile(r"catalog(\.([AB]|\{[^}]*\}))?\.(duckdb|db)\b|db_path|_active_slot_path\(|_replica_file\(")


def _store_aliases(tree: ast.AST) -> set[str]:
    """Every name `Store` is bound to in a module: `Store` itself, `import Store as X`, and
    `X = Store` / `X = <mod>.Store`. cli.py's `partition_drop` opened `Store` imported as
    `_Store` -- a scanner keyed on the literal name missed it."""
    names = {"Store"}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            names |= {a.asname for a in n.names if a.name == "Store" and a.asname}
        elif isinstance(n, ast.Assign) and (
                (isinstance(n.value, ast.Name) and n.value.id == "Store")
                or (isinstance(n.value, ast.Attribute) and n.value.attr == "Store")):
            names |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return names


def _module_aliases(tree: ast.AST, module: str) -> set[str]:
    """Every name the stdlib `module` (`os`, `shutil`) is bound to: itself and `import X as Y`."""
    names = {module}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.asname for a in n.names if a.name == module and a.asname}
    return names


_COPY_FUNCS = ("copy", "copy2", "copyfile", "copyfileobj")


def _is_memory_literal(node: "ast.AST | None") -> bool:
    return isinstance(node, ast.Constant) and node.value == ":memory:"


def _scan_source(mod: str, text: str) -> list[tuple[str, int, str]]:
    """The census of ONE module's source: (`module:qualname`, line, family) per site."""
    tree = ast.parse(text, mod)
    aliases = _store_aliases(tree)
    os_names = _module_aliases(tree, "os")
    shutil_names = _module_aliases(tree, "shutil")
    found: list[tuple[str, int, str]] = []
    stack: list[str] = []
    catalog_names: list[set[str]] = [set()]

    def is_catalog(node: "ast.AST | None") -> bool:
        if node is None:
            return False
        if isinstance(node, ast.Name) and node.id in catalog_names[-1]:
            return True
        return bool(_CATALOG_TEXT.search(ast.unparse(node)))

    class V(ast.NodeVisitor):
        def visit_FunctionDef(self, n):
            stack.append(n.name)
            names = set()
            for a in ast.walk(n):
                if isinstance(a, ast.Assign) and _CATALOG_TEXT.search(ast.unparse(a.value)):
                    names |= {t.id for t in a.targets if isinstance(t, ast.Name)}
            catalog_names.append(names)
            self.generic_visit(n)
            catalog_names.pop()
            stack.pop()
        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_ClassDef(self, n):
            stack.append(n.name)
            self.generic_visit(n)
            stack.pop()

        def visit_Call(self, n):
            site = f"{mod}:{'.'.join(stack) or '<module>'}"
            f = n.func
            kw = {k.arg: k.value for k in n.keywords}
            ro = kw.get("read_only")
            read_only = isinstance(ro, ast.Constant) and ro.value is True
            if ((isinstance(f, ast.Name) and f.id in aliases)
                    or (isinstance(f, ast.Attribute) and f.attr == "Store")):
                if not read_only:
                    found.append((site, n.lineno, "store"))
            elif ((isinstance(f, ast.Name) and f.id == "open_duckdb")
                  or (isinstance(f, ast.Attribute) and f.attr == "open_duckdb")
                  or (isinstance(f, ast.Attribute) and f.attr == "connect"
                      and isinstance(f.value, ast.Name) and f.value.id == "duckdb")):
                path = n.args[0] if n.args else kw.get("database")
                if not read_only and not _is_memory_literal(path):
                    found.append((site, n.lineno, "raw"))
            elif (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                  and f.value.id in shutil_names and f.attr in _COPY_FUNCS):
                dst = n.args[1] if len(n.args) > 1 else (kw.get("dst") or kw.get("fdst"))
                if is_catalog(dst):
                    found.append((site, n.lineno, "copy"))
            elif (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
                  and ((f.value.id in os_names
                        and f.attr in ("replace", "rename", "remove", "unlink"))
                       or (f.value.id in shutil_names and f.attr == "move"))):
                if any(is_catalog(a) for a in n.args):
                    found.append((site, n.lineno, "move"))
            elif isinstance(f, ast.Attribute) and f.attr == "write_bytes":
                if is_catalog(f.value):
                    found.append((site, n.lineno, "copy"))
            elif isinstance(f, ast.Attribute) and f.attr in ("rename", "replace", "unlink"):
                if is_catalog(f.value) or (f.attr != "unlink" and n.args
                                           and is_catalog(n.args[0])):
                    found.append((site, n.lineno, "move"))
            self.generic_visit(n)

    V().visit(tree)
    return found


def _census() -> list[tuple[str, int, str]]:
    out: list[tuple[str, int, str]] = []
    for p in sorted(SRC.rglob("*.py")):
        mod = ".".join(p.relative_to(SRC).with_suffix("").parts)
        out += _scan_source(mod, p.read_text(encoding="utf-8"))
    return out


def _functions_calling(names: set[str], *, module: "str | None" = None) -> set[str]:
    """Top-level function and method names (bare) whose body calls any of `names` directly
    (as `f(...)` or `x.f(...)`); restricted to `module` (`store` for store.py) when given."""
    out: set[str] = set()
    for p in sorted(SRC.rglob("*.py")):
        mod = ".".join(p.relative_to(SRC).with_suffix("").parts)
        if module is not None and mod != module:
            continue
        for fn in ast.walk(ast.parse(p.read_text(encoding="utf-8"), str(p))):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for n in ast.walk(fn):
                if isinstance(n, ast.Call):
                    f = n.func
                    nm = f.id if isinstance(f, ast.Name) else (
                        f.attr if isinstance(f, ast.Attribute) else None)
                    if nm in names:
                        out.add(fn.name)
                        break
    return out


def _sites_calling(name: str) -> set[str]:
    """`module:qualname` of every function in src/ whose body calls `name`."""
    out: set[str] = set()
    for p in sorted(SRC.rglob("*.py")):
        mod = ".".join(p.relative_to(SRC).with_suffix("").parts)
        tree = ast.parse(p.read_text(encoding="utf-8"), str(p))

        def walk(body, prefix):
            for n in body:
                if isinstance(n, ast.ClassDef):
                    walk(n.body, prefix + [n.name])
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q = prefix + [n.name]
                    for c in ast.walk(n):
                        if isinstance(c, ast.Call):
                            f = c.func
                            nm = f.id if isinstance(f, ast.Name) else (
                                f.attr if isinstance(f, ast.Attribute) else None)
                            if nm == name:
                                out.add(f"{mod}:{'.'.join(q)}")
                                break
        walk(tree.body, [])
    return out


def _calls_in(module: str, qualname: str) -> set[str]:
    p = SRC / f"{module.replace('.', '/')}.py"
    tree = ast.parse(p.read_text(encoding="utf-8"), str(p))
    parts = qualname.split(".")
    body = tree.body
    node = None
    for part in parts:
        node = next(n for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                      ast.ClassDef)) and n.name == part)
        body = node.body
    calls = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            calls.add(f.id if isinstance(f, ast.Name) else (
                f.attr if isinstance(f, ast.Attribute) else ""))
    return calls


@pytest.mark.repo_guard("code")
def test_the_census_scanner_sees_the_known_openers():
    """The scanner is proven to FIND opens before its silence means anything (a gate over a
    clean corpus cannot tell you it stopped checking): one known site from EACH family --
    `cli:_store_rw` (store), `cli:compact` (raw, and move: its rename over the slot) -- plus the
    daemon's writer reopen (L95: a "sees" guard on `cli:compact`). S1 deleted the other raw
    site this named, `migrate:migrate_catalog`."""
    seen = {(site, fam) for site, _, fam in _census()}
    for must in (("cli.__init__:_store_rw", "store"), ("verbs:local_write", "store"),
                 ("daemon:Daemon._reopen_writer", "store"), ("cli.catalog_cmds:compact", "raw"),
                 ("cli.catalog_cmds:compact", "move")):
        assert must in seen, f"the census scanner did not find {must}; it is broken"


_SYNTHETIC = """
from refmatrix.store import Store as _S
from refmatrix import store as store_mod
from refmatrix.backend import open_duckdb
import duckdb, os

def aliased_import(root):
    _S(root)

def aliased_assign(root):
    X = store_mod.Store
    X(root)

def attribute_ctor(root):
    store_mod.Store(root)

def read_only_ok(root):
    store_mod.Store(root, read_only=True)
    _S(root, read_only=True)

def raw_open(root):
    con = open_duckdb(root / "catalog.duckdb")

def raw_connect(p):
    duckdb.connect(p)

def memory_ok():
    open_duckdb(":memory:")
    duckdb.connect(database=":memory:")
    duckdb.connect(":memory:")

def raw_read_only_ok(p):
    open_duckdb(p, read_only=True)

def move_onto(root, new):
    src = root / f"catalog.{'A'}.duckdb"
    new.rename(src)

def move_away(root, backup):
    (root / "catalog.duckdb").rename(backup)

def unlink_one(root):
    legacy = root / "catalog.duckdb"
    legacy.unlink()

def os_replace(root, tmp):
    os.replace(tmp, root / "catalog.B.duckdb")

def not_a_catalog(root):
    (root / "notes.txt").unlink()
    (root / "x.json").rename(root / "y.json")
"""


@pytest.mark.repo_guard("code")
def test_the_census_scanner_finds_every_family_in_a_synthetic_module():
    """Y6 (ch-bsd r4 m-1, L95): the alias logic was unpinned -- `_store_aliases` returning
    `{"Store"}` left every census test green, because the one aliased site in src/ had been
    routed. A synthetic module carries a positive (and a negative) for every family, so the
    scanner's own logic is tested whether or not src/ still has an example."""
    got = {(site.split(":")[1], fam) for site, _, fam in _scan_source("synthetic", _SYNTHETIC)}
    want = {("aliased_import", "store"), ("aliased_assign", "store"),
            ("attribute_ctor", "store"), ("raw_open", "raw"), ("raw_connect", "raw"),
            ("move_onto", "move"), ("move_away", "move"), ("unlink_one", "move"),
            ("os_replace", "move")}
    assert want <= got, f"the scanner missed {sorted(want - got)}"
    never = {"read_only_ok", "memory_ok", "raw_read_only_ok", "not_a_catalog"}
    false = sorted(x for x in got if x[0] in never)
    assert not false, f"the scanner flagged sites that open nothing read-write: {false}"


_SYNTHETIC_COPY = """
import shutil
import shutil as _sh
import os as _os

def copy2_onto(root, src):
    shutil.copy2(src, root / "catalog.A.duckdb")

def copy_onto_slot(root, src):
    slot = root / f"catalog.{'B'}.duckdb"
    shutil.copy(src, slot)

def copyfile_aliased(root, src):
    _sh.copyfile(src, root / "catalog.duckdb")

def copyfileobj_onto(root, fsrc):
    with open(root / "catalog.A.duckdb", "wb") as fdst:
        shutil.copyfileobj(fsrc, open(root / "catalog.A.duckdb", "wb"))

def write_bytes_onto(root):
    (root / "catalog.duckdb").write_bytes(b"")

def move_aliased(root, tmp):
    _sh.move(tmp, root / "catalog.duckdb")
    _os.replace(tmp, root / "catalog.A.duckdb")

def copy_from_catalog_ok(root, backup):
    shutil.copy2(root / "catalog.duckdb", backup)
    _sh.copyfile(root / "catalog.A.duckdb", root / "snapshot.tmp")

def copy_to_the_read_replica_ok(root, active):
    shutil.copy2(active, root / "catalog.read.duckdb")

def write_bytes_elsewhere_ok(root):
    (root / "notes.bin").write_bytes(b"")
"""


@pytest.mark.repo_guard("code")
def test_the_census_scanner_finds_the_copy_family_on_the_destination():
    """m-3 (ch-bsd r5, L98, 2026-11-14): `shutil.copy` / `copy2` / `copyfile` / `copyfileobj`
    and `Path.write_bytes` ONTO a writer-catalog path replace its bytes as surely as a rename,
    and the census did not scan them (today only the daemon does it, so nothing escaped; a
    future CLI copy onto `catalog.A.duckdb` would have passed). Keyed on the DESTINATION: a copy
    FROM a catalog (a backup, a snapshot) writes nothing guarded. `shutil` / `os` under an alias
    (`import shutil as _shutil`, as daemon.py does) count too."""
    got = {(site.split(":")[1], fam)
           for site, _, fam in _scan_source("synthetic", _SYNTHETIC_COPY)}
    want = {("copy2_onto", "copy"), ("copy_onto_slot", "copy"), ("copyfile_aliased", "copy"),
            ("copyfileobj_onto", "copy"), ("write_bytes_onto", "copy"),
            ("move_aliased", "move")}
    assert want <= got, f"the scanner missed {sorted(want - got)}"
    never = {"copy_from_catalog_ok", "copy_to_the_read_replica_ok", "write_bytes_elsewhere_ok"}
    false = sorted(x for x in got if x[0] in never)
    assert not false, f"the scanner flagged copies that write no writer catalog: {false}"


@pytest.mark.repo_guard("code")
def test_the_census_sees_the_daemons_slot_copies():
    """m-3: the real copies onto writer slots -- the daemon's replica merge
    (`_shutil.copy2(d._replica_file("A"), slot_path)`) and its rotation bootstrap
    (`shutil.copy2(legacy, a)` / `(legacy, b)`) -- are in the census, so the allowlist's
    reasons for those two sites cover what they actually do."""
    seen = {(site, fam) for site, _, fam in _census()}
    for must in (("daemon:_op_replica_merge", "copy"),
                 ("daemon:Daemon._bootstrap_rotation_if_needed", "copy")):
        assert must in seen, f"the census does not see {must}"


@pytest.mark.repo_guard("code")
def test_no_read_write_store_open_outside_the_allowlist():
    """b-1 bypass guard (L72, L95): every in-process way a writer catalog is opened read-write
    or replaced -- any family -- is allowed only in a checked opener, a library opener whose
    callers check, or a named unchecked site."""
    allowed = CHECKED_OPENERS | set(LIBRARY_OPENERS) | UNCHECKED_ALLOWED
    stray = sorted({f"{site} [{fam}] (line {line})" for site, line, fam in _census()
                    if site not in allowed})
    assert not stray, (
        "in-process catalog opens / replaces outside the allowlist -- each skips the "
        "tracked-catalog check; route it through a checked opener, or add it to the "
        "allowlist WITH a reason:\n  " + "\n  ".join(stray))


@pytest.mark.repo_guard("code")
def test_the_allowlist_names_no_site_that_no_longer_opens():
    """The allowlist cannot outlive its sites: an entry the census no longer sees is a
    standing hole for the next one, so it fails until removed."""
    seen = {site for site, _, _ in _census()}
    stale = sorted((CHECKED_OPENERS | set(LIBRARY_OPENERS) | UNCHECKED_ALLOWED) - seen)
    assert not stale, f"allowlist entries the census no longer sees: {stale}"


def _library_callers() -> set[str]:
    out: set[str] = set()
    for site, fn in LIBRARY_OPENERS.items():
        out |= _sites_calling(fn) - {site}
    return out


@pytest.mark.repo_guard("code")
def test_every_checked_opener_calls_the_one_store_level_check():
    """L72 + L95: ONE store-level check -- a function in store.py that asks
    `git_tracked_catalogs` and refuses -- called by every checked opener and by every caller
    of a library opener, directly or through one wrapper (e.g. a CLI wrapper that turns the
    refusal into a `ClickException`). At 03d7b27 `cli:compact` and `cli:migrate_to_duckdb`
    (the caller of `migrate.migrate_catalog`) call nothing that checks."""
    checks = _functions_calling({"git_tracked_catalogs"}, module="store") - {
        "git_tracked_catalogs"}
    assert checks, ("store.py has no function that calls `git_tracked_catalogs` -- the "
                    "tracked-catalog check is not store-level")
    wrappers = _functions_calling(checks)
    missing = []
    for site in sorted(CHECKED_OPENERS | _library_callers()):
        mod, qual = site.split(":")
        calls = _calls_in(mod, qual)
        if not (calls & checks or calls & (wrappers - {qual.split(".")[-1]})):
            missing.append(site)
    assert not missing, (f"checked openers that do not call the store-level check "
                         f"{sorted(checks)} (directly or via one wrapper): {missing}")


@pytest.mark.repo_guard("code")
def test_daemon_only_sites_are_called_only_from_the_daemon():
    """`replica_merge:merge_slots` is allowed unchecked as daemon-only; that reason is held
    here, not asserted in a comment: every caller lives in daemon.py."""
    callers = _sites_calling("merge_slots") - {"replica_merge:merge_slots"}
    assert callers and all(c.startswith("daemon:") for c in callers), \
        f"merge_slots has a caller outside the daemon: {sorted(callers)}"


# =============================================================================================
# m-3: a hanging git is a loud TrackedCatalogCheckError within the timeout, not a hang
# =============================================================================================

_TRACKED_PROBE = r"""
import json, sys, time
from pathlib import Path
from refmatrix import store
t0 = time.monotonic()
try:
    got = store.git_tracked_catalogs(Path(sys.argv[1]))
except BaseException as e:
    print(json.dumps({"raised": type(e).__name__, "msg": str(e),
                      "elapsed": time.monotonic() - t0}))
else:
    print(json.dumps({"raised": None, "got": got, "elapsed": time.monotonic() - t0}))
"""

# L72's timeout is 10 s per git call; the bound leaves headroom for interpreter start and two
# calls on a loaded machine, and stays far below the fake's 120 s sleep.
HANG_BOUND_S = 45


def _hanging_git(bindir: Path, mode: str) -> None:
    """A PATH shim named `git` (registered `external`): `all` sleeps on every call; any other
    `mode` names ONE git subcommand (`ls-files`, `diff`) that sleeps, while every other call
    goes to the real git. `exec sleep`, so a kill on timeout leaves no grandchild holding the
    pipes."""
    real = shutil.which("git")
    assert real, "fixture: no git on PATH"
    bindir.mkdir(exist_ok=True)
    body = ("#!/bin/sh\nexec sleep 120\n" if mode == "all" else
            f'#!/bin/sh\ncase " $* " in *" {mode} "*) exec sleep 120 ;; esac\n'
            f'exec "{real}" "$@"\n')
    g = bindir / "git"
    g.write_text(body, encoding="utf-8")
    g.chmod(0o755)


def _run_bounded(argv: list[str], *, cwd: Path, env: dict,
                 bound: float) -> "subprocess.CompletedProcess | None":
    """Run `argv` in its own process group; None (and the group killed) past `bound`."""
    p = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=bound)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return None
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(180)
@pytest.mark.parametrize("mode", ["all", "ls-files"], ids=["rev-parse-hangs", "ls-files-hangs"])
def test_a_hanging_git_raises_the_check_error_within_the_timeout(tracked_repo, mode):
    """m-3 (L72): with `git` hanging -- on the first call (`rev-parse`) or only on `ls-files` --
    `git_tracked_catalogs` raises `TrackedCatalogCheckError` saying it timed out, within the
    bound. At 67f55cb neither call has a timeout: it hangs past the bound."""
    repo, layout = tracked_repo
    _hanging_git(repo.base / "hangbin", mode)
    probe = repo.base / "tracked_probe.py"
    probe.write_text(_TRACKED_PROBE, encoding="utf-8")
    env = _base_env()
    env["PATH"] = f"{repo.base / 'hangbin'}{os.pathsep}{env.get('PATH', '')}"
    r = _run_bounded([sys.executable, str(probe), str(repo.store)], cwd=repo.proj, env=env,
                     bound=HANG_BOUND_S)
    assert r is not None, (f"[{layout}/{mode}] git_tracked_catalogs did not return within "
                           f"{HANG_BOUND_S}s with git hanging: no timeout on the git call")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the probe itself failed\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["raised"] == "TrackedCatalogCheckError", \
        f"[{layout}/{mode}] a hanging git did not raise TrackedCatalogCheckError: {out}"
    assert "time" in out["msg"].lower(), \
        f"[{layout}/{mode}] the error does not say the git call timed out: {out['msg']!r}"
    # 29.4 R3 class A (T0.3 + 29.4c, 2026-11-15): the old `elapsed < HANG_BOUND_S` repeated the
    # kill bound above. `_run_bounded` kills the probe at HANG_BOUND_S and the test fails on
    # `r is None`, so the outcome (the probe returned, raised the check error, said "time") is
    # the whole assertion. HANG_BOUND_S keeps its own name as the four kill bounds' value (L141).


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(180)
def test_an_in_process_writer_with_a_hanging_git_fails_loudly(tracked_repo):
    """m-3, end to end: `rmx sync --files <f>`, no daemon, `git` hanging. One `Error:` line
    `refusing to open <full target> read-write in-process: ...` naming the timeout, exit
    non-zero, catalog bytes unchanged -- within the bound, never a silent hang."""
    repo, layout = tracked_repo
    _hanging_git(repo.base / "hangbin", "all")
    env = _base_env()
    env["PATH"] = f"{repo.base / 'hangbin'}{os.pathsep}{env.get('PATH', '')}"
    f = repo.proj / "README.md"
    before = _digests(repo.store)
    r = _run_bounded([sys.executable, str(_entry(repo.base)), "sync", "--files", str(f)],
                     cwd=repo.proj, env=env, bound=HANG_BOUND_S)
    assert r is not None, (f"[{layout}] `rmx sync --files` with git hanging did not finish "
                           f"within {HANG_BOUND_S}s: a silent hang")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert _changed(before, _digests(repo.store)) == [], f"[{layout}] the catalog changed\n{text}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    head = _refusal_head(repo.store / _target_catalog(layout))
    assert len(errs) == 1 and head in errs[0] and "time" in errs[0].lower(), \
        f"[{layout}] expected ONE `Error:` line `{head} ...` naming the timeout; got {errs}\n{text}"


# =============================================================================================
# m-4: `rev-parse` failure inside a repository is unknown (fail closed); the env strip is pinned
# =============================================================================================

@pytest.mark.repo_guard("code")
def test_a_foreign_git_dir_in_the_env_does_not_hide_a_tracked_catalog(tracked_repo,
                                                                      monkeypatch):
    """m-4 / X3 (GUARD at 67f55cb -- both calls are stripped there; the mutation X3, which kept
    the hook's `GIT_*` on `rev-parse` only, survived 117/117): with `GIT_DIR=/nonexistent` in
    the environment, `rev-parse` must still ask the store's own repository."""
    repo, layout = tracked_repo
    monkeypatch.setenv("GIT_DIR", "/nonexistent")
    want = sorted(Path(p).name for p in subprocess.run(
        ["git", "-C", str(repo.proj), "ls-files", "--", ".refmatrix"], env=_base_env(),
        capture_output=True, text=True).stdout.split() if Path(p).name in WRITER_CATALOG_FILES)
    got = store_mod.git_tracked_catalogs(repo.store)
    assert sorted(got) == want, \
        f"[{layout}] with GIT_DIR=/nonexistent in the env the check answered {got}, not {want}"


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
def test_a_writer_with_a_foreign_git_dir_in_the_env_still_refuses(tracked_repo):
    """m-4 / X3 end to end (GUARD at 67f55cb): `rmx sync --files <f>` with `GIT_DIR=/nonexistent`
    exported -- one refusal line, catalog bytes unchanged."""
    repo, layout = tracked_repo
    env = {**_base_env(), "GIT_DIR": "/nonexistent"}
    before = _digests(repo.store)
    r = _cli(repo, ["sync", "--files", str(repo.proj / "README.md")], env=env)
    _assert_refused_cli(repo, layout, "`rmx sync --files` (GIT_DIR=/nonexistent)", r, before)


def _corrupt_head(repo: Repo) -> None:
    (repo.proj / ".git" / "HEAD").write_text("not a ref -- bug-212 r4\n", encoding="utf-8")
    rp = subprocess.run(["git", "-C", str(repo.store), "rev-parse", "--is-inside-work-tree"],
                        env=_base_env(), capture_output=True, text=True)
    assert rp.returncode != 0, f"fixture: rev-parse still works on a corrupt HEAD: {rp.stdout}"


@pytest.mark.repo_guard("code")
def test_a_failing_rev_parse_inside_a_repository_raises(tracked_repo):
    """m-4 (L72): a corrupted `.git/HEAD` in a repo that tracks the catalog makes `rev-parse`
    fail. A `.git` exists above the store, so the answer is UNKNOWN: `TrackedCatalogCheckError`,
    never `[]` (only "no `.git` anywhere at or above the store dir" is `[]`)."""
    repo, layout = tracked_repo
    _corrupt_head(repo)
    with pytest.raises(store_mod.TrackedCatalogCheckError):
        got = store_mod.git_tracked_catalogs(repo.store)
        pytest.fail(f"[{layout}] git_tracked_catalogs returned {got!r} with a corrupt .git/HEAD")


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
def test_an_in_process_writer_in_a_repository_with_a_corrupt_head_refuses(tracked_repo):
    """m-4 end to end: `rmx sync --files <f>`, no daemon, corrupt `.git/HEAD`, catalog tracked.
    Refused (one `Error:` line with the full target), catalog bytes unchanged -- not a write."""
    repo, layout = tracked_repo
    _corrupt_head(repo)
    before = _digests(repo.store)
    r = _cli(repo, ["sync", "--files", str(repo.proj / "README.md")])
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert _changed(before, _digests(repo.store)) == [], \
        f"[{layout}] the in-process sync wrote the tracked catalog (corrupt HEAD read as 'not " \
        f"a repository')\n{text}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    head = _refusal_head(repo.store / _target_catalog(layout))
    assert len(errs) == 1 and head in errs[0], \
        f"[{layout}] expected ONE `Error:` line `{head} ...`; got {errs}\n{text}"


# =============================================================================================
# L82 (2026-11-13): the save-state promote refusal is loud; `sync.changed_since` cannot hang
# =============================================================================================

@pytest.mark.repo_guard("code")
@pytest.mark.timeout(300)
@pytest.mark.parametrize("commit", [False, True], ids=["plain", "commit"])
def test_save_state_whose_promote_is_refused_says_so_on_stderr_and_exits_non_zero(tracked_repo,
                                                                                  commit):
    """L82: `rmx save-state` with no daemon on a store whose catalog git tracks. The handoff is
    written (it lands in the memory dir, outside the store, BEFORE the promote), the STM promote
    is refused -- and that refusal is printed on STDERR with a non-zero exit. At 67f55cb the
    promote wrote the tracked catalog; with only the r4 refusal in place it would come back as
    `{"error": ...}`, which the command prints as `promote skipped:` on stdout and exits 0 --
    a silent refusal (ch-bsd r2 flag, red-212r2 r4 flag). `--no-sync` keeps the memory bridge
    (another in-process writer, already covered) out of this test, so the promote is the only
    store write.

    `commit` (ch-bsd r4 m-2, mutation Y7, L95): the user-level `/save-state` runs
    `rmx save-state --commit`, so the exit code is pinned on THAT path too -- the commit lands,
    and the command still exits non-zero."""
    from refmatrix import stm
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    session = "bug212-r4-savestate"
    st = stm.Stm(repo.store, session)
    st.record("note", "a focus event for the bug-212 r4 save-state probe")
    memdir = repo.base / "memdir"
    memdir.mkdir()
    before = _digests(repo.store)
    head_before = subprocess.run(["git", "-C", str(repo.proj), "rev-parse", "HEAD"],
                                 env=_base_env(), capture_output=True, text=True).stdout.strip()
    argv = ["save-state", "-s", session, "--memory-dir", str(memdir), "--no-sync",
            "--no-lint", "-m", "bug-212 r4 probe"] + (["--commit"] if commit else [])
    r = _cli(repo, argv)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    changed = _changed(before, _digests(repo.store))
    assert TRACEBACK not in r.stderr, f"[{layout}] save-state crashed\n{text}"
    assert not changed and _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] save-state's promote wrote the git-tracked catalog {changed}\n{text}"
    saved = sorted(p.name for p in memdir.rglob("savestate_*.md"))
    assert saved, f"[{layout}] save-state wrote no handoff file under {memdir}\n{text}"
    head = _refusal_head(repo.store / _target_catalog(layout))
    assert any(head in ln for ln in r.stderr.splitlines()), \
        f"[{layout}] the promote refusal (`{head} ...`) is not on stderr\n{text}"
    assert r.returncode != 0, f"[{layout}] save-state exited 0 although its promote was " \
                              f"refused\n{text}"
    if commit:
        head_after = subprocess.run(["git", "-C", str(repo.proj), "rev-parse", "HEAD"],
                                    env=_base_env(), capture_output=True, text=True).stdout.strip()
        assert head_after != head_before, f"[{layout}] --commit made no commit\n{text}"


_CHANGED_SINCE_PROBE = r"""
import json, sys, time
from pathlib import Path
from refmatrix import sync
t0 = time.monotonic()
try:
    got = sync.changed_since(Path(sys.argv[1]), sys.argv[2])
except BaseException as e:
    print(json.dumps({"raised": type(e).__name__, "runtime_error": isinstance(e, RuntimeError),
                      "msg": str(e), "elapsed": time.monotonic() - t0}))
else:
    print(json.dumps({"raised": None, "got": [str(p) for p in got],
                      "elapsed": time.monotonic() - t0}))
"""


@pytest.fixture
def ignored_store_repo():
    """A repo with two commits and a real store whose catalog git IGNORES (the store gate and
    the tracked-catalog check both let a sync through), no daemon. Short resolved `/tmp` root."""
    base = Path(rmx_sandbox.short_root("b212d-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        _quiet(r.proj, r, "init", "-q", "--template=", "-b", "main")
        (r.proj / ".gitignore").write_text(".refmatrix/\n", encoding="utf-8")
        (r.proj / "a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c0")
        (r.proj / "b.py").write_text("def b():\n    return 2\n", encoding="utf-8")
        _quiet(r.proj, r, "add", "-A")
        _quiet(r.proj, r, "commit", "-q", "-m", "c1")
        s = Store(r.store)
        s.init()
        s.close()
        assert store_mod.git_tracked_catalogs(r.store) == [], "fixture: catalog tracked"
        yield r
    finally:
        dm.stop_daemon(r.store)
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(180)
def test_changed_since_with_a_hanging_git_diff_raises_within_the_bound(ignored_store_repo):
    """L82: `sync.changed_since` (what the post-commit hook's `rmx sync --since` runs) with
    `git diff` hanging raises within the bound -- a `RuntimeError` (every `--since` caller
    turns a RuntimeError into one `Error:` line; a bare `subprocess.TimeoutExpired` would be a
    traceback) saying it timed out. At 67f55cb `git diff` has no timeout: it hangs."""
    repo = ignored_store_repo
    _hanging_git(repo.base / "hangbin", "diff")
    probe = repo.base / "changed_since_probe.py"
    probe.write_text(_CHANGED_SINCE_PROBE, encoding="utf-8")
    env = _base_env()
    env["PATH"] = f"{repo.base / 'hangbin'}{os.pathsep}{env.get('PATH', '')}"
    r = _run_bounded([sys.executable, str(probe), str(repo.proj), "HEAD~1"], cwd=repo.proj,
                     env=env, bound=HANG_BOUND_S)
    assert r is not None, (f"sync.changed_since did not return within {HANG_BOUND_S}s with "
                           f"`git diff` hanging: no timeout on the git call")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 0, f"the probe itself failed\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["raised"] is not None and out["runtime_error"], \
        f"a hanging `git diff` did not raise a RuntimeError: {out}"
    assert "time" in out["msg"].lower(), f"the error does not say git timed out: {out['msg']!r}"


@pytest.mark.repo_guard("code")
@pytest.mark.timeout(180)
def test_sync_since_with_a_hanging_git_diff_fails_loudly(ignored_store_repo):
    """L82, end to end -- the post-commit path: `rmx sync --since HEAD~1`, no daemon, an
    ignored catalog (so the store opens), `git diff` hanging. One `Error:` line naming the
    timeout, exit non-zero, within the bound; never a silent hang in the backgrounded hook."""
    repo = ignored_store_repo
    _hanging_git(repo.base / "hangbin", "diff")
    env = _base_env()
    env["PATH"] = f"{repo.base / 'hangbin'}{os.pathsep}{env.get('PATH', '')}"
    r = _run_bounded([sys.executable, str(_entry(repo.base)), "sync", "--since", "HEAD~1"],
                     cwd=repo.proj, env=env, bound=HANG_BOUND_S)
    assert r is not None, (f"`rmx sync --since HEAD~1` with `git diff` hanging did not finish "
                           f"within {HANG_BOUND_S}s: a silent hang")
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    assert len(errs) == 1 and "time" in errs[0].lower(), \
        f"expected ONE `Error:` line naming the git timeout; got {errs}\n{text}"


# ---- folded from test_bug212_r5_red.py: bug-212 r5 RED: ch-bsd r4 (`workflow/bullshit/2026-11-14-0040-bug212-r4-03d7b27.md`, DIRTY 

def _text(r: subprocess.CompletedProcess) -> str:
    return f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"


def _one_refusal_line(stderr: str, store: Path) -> list[str]:
    """`Error:` lines carrying a refusal head for SOME catalog file of `store` (for the cases
    where which slot is the target depends on the daemon's rotation): `refusing to open
    <store>/<file> read-write in-process:`, with both remedies."""
    out = []
    for ln in stderr.splitlines():
        low = ln.lower()
        if (ln.startswith("Error:") and f"refusing to open {store}/" in ln
                and " read-write in-process:" in ln
                and ("untrack" in low or "rm --cached" in low) and "daemon" in low):
            out.append(ln)
    return out


# =============================================================================================
# b-1: `rmx compact` refuses a git-tracked catalog (S1 deleted the `rmx migrate-to-duckdb` half)
# =============================================================================================

def _compact_leftovers(store: Path) -> list[str]:
    return sorted(p.name for p in store.iterdir()
                  if p.name == "catalog-export" or p.name.endswith((".new.duckdb", ".bloat",
                                                                     ".legacy-bloat")))


@pytest.mark.timeout(300)
def test_compact_refuses_a_git_tracked_catalog(tracked_repo):
    """b-1 (i): `rmx compact --no-keep-backup`, no daemon, a repo that commits its catalog. One
    `Error:` line `refusing to open <full writer slot> read-write in-process: ...`, exit
    non-zero, catalog bytes unchanged, `git status` clean (at 03d7b27: exit 0, ` M
    catalog.A.duckdb` and ` D catalog.duckdb`), and no compaction leftovers."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    before = _digests(repo.store)
    r = _cli(repo, ["compact", "--no-keep-backup"])
    text = _text(r)
    changed = _changed(before, _digests(repo.store))
    status = _status_refmatrix_catalogs(repo.proj)
    assert TRACEBACK not in r.stderr, f"[{layout}] compact crashed\n{text}"
    assert not changed and status == "", (
        f"[{layout}] `rmx compact` rewrote the git-tracked catalog {changed} (exit "
        f"{r.returncode})\ngit status:\n{status}\n{text}")
    assert r.returncode != 0, f"[{layout}] `rmx compact` on a tracked catalog exited 0\n{text}"
    target = repo.store / _target_catalog(layout)
    errs = _errors(r.stderr)
    assert len(errs) == 1 and _refusal_lines(r.stderr, target) == errs, \
        f"[{layout}] expected ONE `Error:` line `{_refusal_head(target)} ...`; got {errs}\n{text}"
    assert not _compact_leftovers(repo.store), \
        f"[{layout}] compact left {_compact_leftovers(repo.store)}"


@pytest.mark.timeout(300)
def test_compact_refuses_before_it_stops_a_running_daemon(tracked_repo, monkeypatch):
    """b-1 (ii): with a daemon running, `rmx compact` on a tracked catalog refuses BEFORE it
    pings or stops the daemon -- the daemon the refusal names as the remedy is still the same
    process afterwards (at 03d7b27 compact stops it, compacts in-process, and spawns a new
    one)."""
    repo, layout = tracked_repo
    monkeypatch.setenv("PYTHONPATH", absolute_pythonpath(os.environ.get("PYTHONPATH")))
    assert len(str(dm.socket_path(repo.store))) < 100, dm.socket_path(repo.store)
    pid = dm.spawn_daemon_subprocess(repo.store, watch_root=[])
    assert pid and dm.ping(repo.store), "fixture: the daemon did not come up"
    pid_before = dm.read_pid(repo.store)
    assert pid_before, "fixture: no daemon pid file"
    r = _cli(repo, ["compact", "--no-keep-backup"])
    text = _text(r)
    pid_after = dm.read_pid(repo.store)
    assert dm.ping(repo.store) and pid_after == pid_before, (
        f"[{layout}] `rmx compact` on a tracked catalog stopped the running daemon (pid "
        f"{pid_before} -> {pid_after}, answering={dm.ping(repo.store)})\n{text}")
    assert TRACEBACK not in r.stderr, f"[{layout}] compact crashed\n{text}"
    assert r.returncode != 0, f"[{layout}] `rmx compact` exited 0\n{text}"
    errs = _errors(r.stderr)
    assert len(errs) == 1 and _one_refusal_line(r.stderr, repo.store) == errs, \
        f"[{layout}] expected ONE refusal `Error:` line for a catalog under {repo.store}; " \
        f"got {errs}\n{text}"
    assert not _compact_leftovers(repo.store), \
        f"[{layout}] compact left {_compact_leftovers(repo.store)}"


# =============================================================================================
# s-1: a refused memory bridge in save-state is loud (the L82 sibling)
# =============================================================================================

@pytest.mark.timeout(300)
def test_save_state_whose_memory_bridge_is_refused_says_so_on_stderr_and_exits_non_zero(
        tracked_repo):
    """s-1 (L95): a real `rmx save-state --no-promote` (lint off; the bridge ON, as
    `/save-state` runs it) on a tracked catalog, no daemon. The handoff is written; the memory
    bridge (`ingest-gmd --as-memory` of the memory dir) is refused -- and that refusal is on
    STDERR with a non-zero exit. At 03d7b27: `memory bridge FAILED ...` on stdout, exit 0."""
    from refmatrix import stm
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    session = "bug212-r5-bridge"
    stm.Stm(repo.store, session).record("note", "a focus event for the bug-212 r5 bridge probe")
    memdir = repo.base / "memdir"
    memdir.mkdir()
    before = _digests(repo.store)
    r = _cli(repo, ["save-state", "-s", session, "--memory-dir", str(memdir), "--no-promote",
                    "--no-lint", "-m", "bug-212 r5 bridge probe"])
    text = _text(r)
    changed = _changed(before, _digests(repo.store))
    assert TRACEBACK not in r.stderr, f"[{layout}] save-state crashed\n{text}"
    assert not changed and _status_refmatrix_catalogs(repo.proj) == "", \
        f"[{layout}] save-state's bridge wrote the git-tracked catalog {changed}\n{text}"
    assert sorted(memdir.rglob("savestate_*.md")), \
        f"[{layout}] save-state wrote no handoff file under {memdir}\n{text}"
    head = _refusal_head(repo.store / _target_catalog(layout))
    assert any(head in ln for ln in r.stderr.splitlines()), \
        f"[{layout}] the bridge refusal (`{head} ...`) is not on stderr\n{text}"
    assert r.returncode != 0, \
        f"[{layout}] save-state exited 0 although its memory bridge was refused\n{text}"


# =============================================================================================
# m-3: MCP `rmx_save_state` reports a failed promote as an error, like the CLI's exit 1
# =============================================================================================

def _mcp(repo: Repo, cwd: Path, calls: list[tuple[str, dict]]) -> tuple[dict, str]:
    """Run `rmx mcp` with `initialize`, the tool calls (ids 2..), and a trailing `ping`;
    return {id: reply} and the run's text."""
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
    for i, (name, args) in enumerate(calls, start=2):
        msgs.append({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                     "params": {"name": name, "arguments": args}})
    msgs.append({"jsonrpc": "2.0", "id": 99, "method": "ping"})
    r = subprocess.run([sys.executable, str(_entry(repo.base)), "mcp"], cwd=str(cwd),
                       env=_base_env(), input="".join(json.dumps(m) + "\n" for m in msgs),
                       capture_output=True, text=True, timeout=240)
    replies = {}
    for ln in r.stdout.splitlines():
        try:
            m = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(m, dict) and "id" in m:
            replies[m["id"]] = m
    return replies, _text(r)


@pytest.mark.timeout(300)
def test_mcp_save_state_with_a_refused_promote_is_an_error_reply(tracked_repo):
    """m-3 (L95): MCP `rmx_save_state` (no daemon, tracked catalog, sync and lint off) whose
    promote is refused replies `isError` carrying the refusal -- the CLI's exit 1 for the same
    result -- and the handoff is still written. At 03d7b27 the reply is a SUCCESS whose
    `promoted` field holds the error as data."""
    from refmatrix import stm
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    session = "bug212-r5-mcp-save"
    stm.Stm(repo.store, session).record("note", "a focus event for the bug-212 r5 MCP probe")
    memdir = repo.base / "memdir"
    memdir.mkdir()
    before = _digests(repo.store)
    replies, text = _mcp(repo, repo.proj, [("rmx_save_state", {
        "session": session, "memory_dir": str(memdir), "sync": False, "lint": False,
        "message": "bug-212 r5 MCP probe"})])
    assert 2 in replies and 99 in replies, f"the MCP server stopped answering\n{text}"
    res = replies[2].get("result") or {}
    body = " ".join(c.get("text", "") for c in res.get("content", []))
    assert _changed(before, _digests(repo.store)) == [], \
        f"[{layout}] MCP save-state's promote wrote the tracked catalog: {body!r}"
    assert sorted(memdir.rglob("savestate_*.md")), \
        f"[{layout}] MCP save-state wrote no handoff under {memdir}: {body!r}"
    head = _refusal_head(repo.store / _target_catalog(layout))
    assert res.get("isError") is True and head in body, (
        f"[{layout}] MCP rmx_save_state with a refused promote did not reply as an error "
        f"carrying the refusal: isError={res.get('isError')} body={body[:600]!r}")


# =============================================================================================
# m-4: a refused change-subject leaves the STM subject as it was, and says so
# =============================================================================================

@pytest.mark.timeout(300)
def test_a_refused_change_subject_leaves_the_stm_subject_unchanged_and_says_so(tracked_repo):
    """m-4 (L95): the session already has an STM subject. `rmx focus change-subject <new>` is
    refused (no daemon, tracked catalog): the STM subject is STILL the old one, and the one
    `Error:` line carries the refusal and says the subject was not changed. At 03d7b27 the STM
    subject switches to <new> before the store write is refused."""
    from refmatrix import stm
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    session = "bug212-r5-subject"
    stm.Stm(repo.store, session).set_subject("bug212 r5 prior subject")
    before = _digests(repo.store)
    r = _cli(repo, ["focus", "change-subject", "bug212 r5 new subject", "-s", session])
    text = _text(r)
    now = (stm.Stm(repo.store, session).get_subject() or {}).get("label")
    assert TRACEBACK not in r.stderr, f"[{layout}] change-subject crashed\n{text}"
    assert _changed(before, _digests(repo.store)) == [], f"[{layout}] the catalog changed\n{text}"
    assert now == "bug212 r5 prior subject", (
        f"[{layout}] a refused change-subject switched the STM subject to {now!r}: the next "
        f"promote would file under a subject the store does not hold\n{text}")
    assert r.returncode != 0, f"[{layout}] the refused change-subject exited 0\n{text}"
    errs = _errors(r.stderr)
    target = repo.store / _target_catalog(layout)
    assert len(errs) == 1 and _refusal_head(target) in errs[0], \
        f"[{layout}] expected ONE `Error:` line `{_refusal_head(target)} ...`; got {errs}\n{text}"
    low = errs[0].lower()
    assert "subject" in low and any(w in low for w in ("unchanged", "not changed", "not set",
                                                         "kept")), \
        f"[{layout}] the refusal does not say the subject was left unchanged: {errs[0]!r}"


# =============================================================================================
# m-5: a busy daemon is not an absent one -- init / partition drop do not open in-process
# =============================================================================================

@pytest.fixture
def busy_store(ignored_store_repo):
    """`ignored_store_repo` (catalog IGNORED, so the tracked-catalog check passes and only the
    busy gate can stop the write) with an empty partition `EMPTY_PARTITION`, and a BUSY daemon:
    the pid file names a live rmx-lookalike process (`discovery.daemon_status` classifies a
    live rmx pid with no answering socket as busy) that never answers."""
    repo = ignored_store_repo
    s = Store(repo.store)
    try:
        with s.with_partition(EMPTY_PARTITION):
            pass
    finally:
        s.close()
    proc = rmx_lookalike_process()
    try:
        dm.pid_path(repo.store).write_text(str(proc.pid))
        from refmatrix import discovery
        st = discovery.daemon_status(repo.store, retries=0)
        assert st.get("busy") and not st.get("up"), f"fixture: not a busy daemon: {st}"
        yield repo
    finally:
        proc.kill()
        proc.wait()
        dm.pid_path(repo.store).unlink(missing_ok=True)


def _partitions(store: Path) -> set[str]:
    s = Store(store, read_only=True)
    try:
        return {r[0] for r in s._connect().execute("SELECT name FROM partitions").fetchall()}
    finally:
        s.close()


@pytest.mark.timeout(300)
@pytest.mark.parametrize("cmd", ["init", "partition-drop"])
def test_init_and_partition_drop_refuse_the_in_process_route_under_a_busy_daemon(busy_store,
                                                                                 cmd):
    """m-5 (L95): the daemon is alive but not answering. `rmx init` and `rmx partition drop`
    must not take the in-process route (ping false is not "absent"; `local_write`'s own
    precondition is `VerbAbsentError` only): one `Error:` line naming the busy daemon, exit
    non-zero, catalog bytes unchanged, the partition still registered. At 03d7b27 both open
    the writer catalog in-process and exit 0."""
    repo = busy_store
    before = _digests(repo.store)
    argv = (["init", "--no-hooks", "--no-agents"] if cmd == "init"
            else ["partition", "drop", EMPTY_PARTITION, "-y"])
    r = _cli(repo, argv)
    text = _text(r)
    assert TRACEBACK not in r.stderr, f"`rmx {' '.join(argv)}` crashed\n{text}"
    assert r.returncode != 0, \
        f"`rmx {' '.join(argv)}` took the in-process route under a busy daemon (exit 0)\n{text}"
    assert _changed(before, _digests(repo.store)) == [], \
        f"`rmx {' '.join(argv)}` wrote the catalog under a busy daemon\n{text}"
    if cmd == "partition-drop":
        assert EMPTY_PARTITION in _partitions(repo.store), \
            f"the partition was dropped under a busy daemon\n{text}"
    errs = _errors(r.stderr)
    assert len(errs) == 1 and "busy" in errs[0].lower(), \
        f"expected ONE `Error:` line naming the busy daemon; got {errs}\n{text}"


# =============================================================================================
# GUARDS (pass at 03d7b27; each is proven by the ch-bsd r4 mutation it kills)
# =============================================================================================

@pytest.mark.timeout(300)
def test_a_deleted_tracked_catalog_is_refused_and_not_recreated(tracked_repo):
    """GUARD for Y2 (`local_write` checks only when the catalog file exists): every writer
    catalog git tracks is deleted from the worktree (` D`). `rmx init` -- a `create=True`
    caller -- is still refused (git lists a tracked file even when it is deleted), and no
    catalog file is re-created; `git status` is exactly what it was."""
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    for name in WRITER_CATALOG_FILES:
        (repo.store / name).unlink(missing_ok=True)
    status_before = _status_refmatrix_catalogs(repo.proj)
    assert status_before and all(ln.startswith(" D") for ln in status_before.splitlines()), \
        f"fixture: not every catalog shows as deleted:\n{status_before}"
    r = _cli(repo, ["init", "--no-hooks", "--no-agents"])
    text = _text(r)
    recreated = sorted(n for n in WRITER_CATALOG_FILES if (repo.store / n).exists())
    assert not recreated, f"[{layout}] `rmx init` re-created the tracked {recreated}\n{text}"
    assert _status_refmatrix_catalogs(repo.proj) == status_before, \
        f"[{layout}] git status changed\n{text}"
    assert TRACEBACK not in r.stderr and r.returncode != 0, text
    errs = _errors(r.stderr)
    assert len(errs) == 1 and _one_refusal_line(r.stderr, repo.store) == errs, \
        f"[{layout}] expected ONE refusal `Error:` line; got {errs}\n{text}"


@pytest.fixture
def no_catalog_store():
    """A project dir `proj` with an EMPTY `.refmatrix/` (no catalog yet), in no git repository,
    no daemon -- the bootstrap state the `create=True` fallbacks exist for."""
    base = Path(rmx_sandbox.short_root("b212b-")).resolve()
    r = Repo(base)
    try:
        r.proj.mkdir()
        r.store.mkdir()
        probe = subprocess.run(["git", "-C", str(r.proj), "rev-parse", "--git-dir"],
                               env=_base_env(), capture_output=True, text=True)
        assert probe.returncode != 0, f"fixture: {r.proj} is inside a git repo"
        assert not any((r.store / n).exists() for n in WRITER_CATALOG_FILES)
        yield r
    finally:
        dm.stop_daemon(r.store)
        shutil.rmtree(base, ignore_errors=True)


def _memory_rows(store: Path, like: str) -> int:
    s = Store(store, read_only=True)
    try:
        return int(s._connect().execute(
            "SELECT count(*) FROM entities WHERE kind = 'memory' AND name LIKE ?",
            (like,)).fetchone()[0])
    finally:
        s.close()


@pytest.mark.timeout(300)
def test_the_mcp_memory_add_fallback_creates_a_missing_catalog(no_catalog_store):
    """GUARD for Y5b (the MCP `rmx_memory_add` fallback with `create=False`): on a store with
    no catalog yet and no daemon, the first memory still lands -- the catalog is created and
    holds it (the documented bootstrap exception)."""
    repo = no_catalog_store
    replies, text = _mcp(repo, repo.proj, [("rmx_memory_add", {
        "name": "bug212_r5_boot", "content": "first memory on a fresh store (bug-212 r5)"})])
    assert 2 in replies, f"the MCP server stopped answering\n{text}"
    res = replies[2].get("result") or {}
    body = " ".join(c.get("text", "") for c in res.get("content", []))
    assert res.get("isError") is not True and '"id"' in body, \
        f"MCP rmx_memory_add on a store with no catalog failed: {body!r}"
    assert any((repo.store / n).exists() for n in WRITER_CATALOG_FILES), \
        f"no catalog was created under {repo.store}"
    assert _memory_rows(repo.store, "bug212_r5_boot") == 1, "the memory row is not there"


@pytest.mark.timeout(300)
def test_the_save_state_promote_creates_a_missing_catalog(no_catalog_store):
    """GUARD for Y5c (the save-state promote with `create=False`): on a store with no catalog
    yet and no daemon, `handoff._promote_digest` returns an `id`, and the digest row exists."""
    repo = no_catalog_store
    probe = repo.base / "promote_probe.py"
    probe.write_text(_PROMOTE_PROBE, encoding="utf-8")
    r = subprocess.run([sys.executable, str(probe), str(repo.store)], cwd=str(repo.proj),
                       env=_base_env(), capture_output=True, text=True, timeout=240)
    text = _text(r)
    assert r.returncode == 0, f"the promote probe itself failed\n{text}"
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert "error" not in out and out.get("id"), \
        f"the promote on a store with no catalog failed: {out}"
    assert _memory_rows(repo.store, "focus_summary_%") == 1, "the digest row is not there"


# ---- folded from test_bug212_r6_red.py: bug-212 r6 RED: ch-bsd r5 (`workflow/bullshit/2026-11-14-0318-bug212-r5-355eb1f.md`, DIRTY 

# =============================================================================================
# m-1: MCP rmx_save_state's isError reply carries the result
# =============================================================================================

@pytest.mark.timeout(300)
@pytest.mark.parametrize("spool", ["unwritable", "writable"])
def test_mcp_save_state_error_reply_carries_the_result(busy_store, spool):
    """m-1 (L98): a save-state whose promote FAILS: MCP `rmx_save_state` replies `isError`,
    and its body is the RESULT with the error added -- `target` (the handoff file, which
    exists), `remove_failed`, `lint`, `promoted`, and `error` naming the failure -- not the bare
    message. At c854bad the body is `{"error": "<message>"}` only.

    task-hook-writes-queue (L212, 2026-11-24): a busy daemon no longer fails the promote, it
    QUEUES it (R11.4-R11.5). So the failure this test needs is now made a different, real way:
    the busy daemon's spool directory is unwritable, the enqueue fails, and the reply must name
    THAT cause beside "save-state wrote" (`unwritable`). `writable` pins the new outcome on the
    same busy daemon: a SUCCESS reply (no `isError`) whose `promoted` is the queued result
    with the `QUEUED_WRITE_MSG` note, and the handoff written."""
    import os
    from refmatrix import stm
    from tests.held_writer import spool_dir
    repo = busy_store
    session = "bug212-r6-mcp"
    stm.Stm(repo.store, session).record("note", "a focus event for the bug-212 r6 MCP probe")
    memdir = repo.base / "memdir"
    memdir.mkdir()
    sp = spool_dir(repo.store)
    if spool == "unwritable":
        sp.mkdir()
        os.chmod(sp, 0o500)
    try:
        replies, text = _mcp(repo, repo.proj, [("rmx_save_state", {
            "session": session, "memory_dir": str(memdir), "sync": False, "lint": False,
            "message": "bug-212 r6 MCP probe"})])
    finally:
        if sp.exists():
            os.chmod(sp, 0o700)
    assert 2 in replies and 99 in replies, f"the MCP server stopped answering\n{text}"
    res = replies[2].get("result") or {}
    raw = " ".join(c.get("text", "") for c in res.get("content", []))
    try:
        body = json.loads(raw)
    except json.JSONDecodeError:
        pytest.fail(f"the reply body is not the JSON result: {raw[:600]!r}")
    if spool == "writable":
        assert res.get("isError") is not True, f"a queued promote is not an error: {raw[:600]!r}"
        name = "focus_summary_" + "".join(ch for ch in session if ch.isalnum())[:12]
        promoted = body.get("promoted") or {}
        assert not promoted.get("error") and promoted.get("queued") == name, raw[:600]
        assert promoted.get("note") == verbs.QUEUED_WRITE_MSG.format(name=name), raw[:600]
        assert Path(body["target"]).is_file(), body.get("target")
        return
    assert res.get("isError") is True, f"not an isError reply: {raw[:600]!r}"
    missing = sorted(k for k in ("target", "remove_failed", "lint", "promoted", "error")
                     if k not in body)
    assert not missing, f"the isError reply dropped {missing} of the result: {raw[:600]!r}"
    assert Path(body["target"]).is_file(), f"the reply's target does not exist: {body['target']}"
    assert "save-state wrote" in body["error"], body["error"]
    assert "Permission denied" in body["error"] and "hook_writes.spool" in body["error"], (
        f"the error does not name the failed enqueue: {body['error']}")


# =============================================================================================
# m-2: a bridge only deferred behind a running ingest job is a warning, not a failure
# =============================================================================================

DEFER_DOCS = 1500


def _start_running_job(base: Path, root: Path) -> str:
    """A REAL ingest job on the daemon (a big as-memory dir), so the bridge's own ingest is
    refused with "ingest already active" and waits on it."""
    other = _big_dir(base, "other", DEFER_DOCS)
    resp = dm.call(root, "ingest_gmd_start", {"targets": [str(other)], "as_memory": True,
                                              "memory_mtype": "curated",
                                              "partition": verbs.memory_partition(root)},
                   timeout=30)
    assert resp.get("ok"), resp
    return resp["result"]["job_id"]


def _session_and_memdir(base: Path, root: Path, session: str) -> Path:
    from refmatrix import stm
    stm.Stm(root, session).record("note", "a focus event for the bug-212 r6 deferral probe")
    memdir = base / "memory"
    memdir.mkdir()
    (memdir / "mine_r6.md").write_text(GMD.format(id="mine_r6", body="mine"), encoding="utf-8")
    return memdir


def _job_status(root: Path, jid: str) -> str:
    r = dm.call(root, "ingest_gmd_status", {"job_id": jid}, timeout=10)
    return ((r.get("result") or {}).get("job") or {}).get("status")


@pytest.mark.timeout(300)
def test_a_deferred_bridge_is_not_a_failed_save_state_verb(live, monkeypatch):
    """m-2 (L98), the verb: `verbs.save_state` (promote off, the bridge ON) while a real ingest
    job runs, with the bridge wait shortened through `RMX_BRIDGE_WAIT_S`. It RETURNS; the
    result's `sync.deferred` is `{job: <id>, reason: ...}` naming the still-running job, and
    `sync.error` is empty. At c854bad it raises `SaveStateIncompleteError`."""
    base, root = live
    jid = _start_running_job(base, root)
    monkeypatch.setenv("RMX_BRIDGE_WAIT_S", "0.2")
    memdir = _session_and_memdir(base, root, "bug212-r6-defer-verb")
    try:
        res = verbs.save_state(root, session="bug212-r6-defer-verb", memory_dir=str(memdir),
                               promote=False, lint=False, sync=True)
    except verbs.SaveStateIncompleteError as e:
        pytest.fail(f"a bridge only deferred behind running job {jid} failed the save: {e}")
    sync = res.get("sync") or {}
    deferred = sync.get("deferred") or {}
    assert deferred.get("job") == jid and "running" in str(deferred.get("reason", "")), \
        f"sync.deferred does not name the running job {jid}: {sync}"
    assert not sync.get("error"), f"a deferral is still reported as sync.error: {sync}"
    assert Path(res["target"]).is_file()


@pytest.mark.timeout(300)
def test_a_deferred_bridge_is_a_stderr_warning_and_exit_0(live, monkeypatch):
    """m-2 (L98), the CLI: `rmx save-state --no-promote --no-lint` while a real ingest job runs.
    Exit 0, a stderr line naming the job id, no `Error:` line. At c854bad: exit 1."""
    base, root = live
    jid = _start_running_job(base, root)
    monkeypatch.setenv("RMX_BRIDGE_WAIT_S", "0.2")
    memdir = _session_and_memdir(base, root, "bug212-r6-defer-cli")
    r = CliRunner().invoke(cli_mod.main, ["save-state", "-s", "bug212-r6-defer-cli",
                                          "--memory-dir", str(memdir), "--no-promote",
                                          "--no-lint"])
    text = f"exit {r.exit_code}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.exit_code == 0, f"a bridge deferred behind running job {jid} failed the save\n{text}"
    assert jid in r.stderr, f"no stderr warning naming the running job {jid}\n{text}"
    assert not _errors(r.stderr), f"a deferral printed an `Error:` line\n{text}"


@pytest.mark.timeout(300)
def test_a_deferred_bridge_is_not_an_mcp_error(live, monkeypatch):
    """m-2 (L98), MCP: `rmx_save_state` (promote off, bridge on) while a real ingest job runs
    replies NOT isError, and the reply carries `sync.deferred` naming the job."""
    base, root = live
    jid = _start_running_job(base, root)
    monkeypatch.setenv("RMX_BRIDGE_WAIT_S", "0.2")
    memdir = _session_and_memdir(base, root, "bug212-r6-defer-mcp")
    rep = mcp_mod.handle_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {
        "name": "rmx_save_state", "arguments": {
            "root": str(root), "session": "bug212-r6-defer-mcp", "memory_dir": str(memdir),
            "promote": False, "lint": False}}})
    res = rep.get("result") or {}
    raw = " ".join(c.get("text", "") for c in res.get("content", []))
    assert res.get("isError") is not True, \
        f"a bridge deferred behind running job {jid} replied isError: {raw[:600]!r}"
    body = json.loads(raw)
    deferred = (body.get("sync") or {}).get("deferred") or {}
    assert deferred.get("job") == jid, f"the reply carries no sync.deferred for {jid}: {raw[:600]!r}"


# ---- GUARD: any OTHER bridge failure still fails the save -----------------------------------

@pytest.mark.timeout(300)
def test_a_refused_bridge_still_fails_the_save_verb_and_mcp(tracked_repo):
    """GUARD (passes at c854bad; against a fix that reads every bridge error as a deferral): a
    bridge REFUSED on a tracked catalog is a failure -- `verbs.save_state` raises
    `SaveStateIncompleteError` naming the memory bridge, and MCP `rmx_save_state` replies
    isError. (The CLI's exit 1 for the same case is the r5 test
    `test_save_state_whose_memory_bridge_is_refused_says_so_on_stderr_and_exits_non_zero`.)"""
    from refmatrix import stm
    repo, layout = tracked_repo
    assert not dm.ping(repo.store), "fixture: a daemon answers"
    stm.Stm(repo.store, "bug212-r6-guard").record("note", "guard probe")
    memdir = repo.base / "memdir"
    memdir.mkdir()
    probe = repo.base / "verb_probe.py"
    probe.write_text(
        "import json, sys\nfrom refmatrix import verbs\n"
        "try:\n"
        "    verbs.save_state(__import__('pathlib').Path(sys.argv[1]), session='bug212-r6-guard',"
        " memory_dir=sys.argv[2], promote=False, lint=False, sync=True)\n"
        "except verbs.SaveStateIncompleteError as e:\n"
        "    print(json.dumps({'raised': True, 'msg': str(e), 'deferred': "
        "(e.result.get('sync') or {}).get('deferred')}))\n"
        "else:\n"
        "    print(json.dumps({'raised': False}))\n", encoding="utf-8")
    r = subprocess.run([sys.executable, str(probe), str(repo.store), str(memdir)],
                       cwd=str(repo.proj), env=_base_env(), capture_output=True, text=True,
                       timeout=240)
    assert r.returncode == 0, _text(r)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["raised"] and "memory bridge failed" in out["msg"] and not out.get("deferred"), \
        f"[{layout}] a refused bridge did not fail the save verb: {out}"
    replies, text = _mcp(repo, repo.proj, [("rmx_save_state", {
        "session": "bug212-r6-guard", "memory_dir": str(memdir), "promote": False,
        "lint": False})])
    res = (replies.get(2) or {}).get("result") or {}
    assert res.get("isError") is True, f"[{layout}] MCP replied success on a refused bridge\n{text}"


# ---- folded from test_bug212_r7_red.py: bug-212 r7 RED: ch-bsd r6 confirm-lite (`workflow/bullshit/2026-11-14-0533-bug212-r6-28258 

@pytest.mark.timeout(300)
def test_memory_sync_disk_deferred_behind_a_running_job_warns_on_stderr(live, monkeypatch):
    """m-2, GUARD (passes at bcd861c; proven by bsd's M3, the warning replaced with `pass`):
    `rmx memory sync-disk <dir>` while a REAL ingest job holds the daemon's single-active-ingest
    slot, with the wait shortened through `RMX_BRIDGE_WAIT_S`. Exactly one stderr line
    `warning: memory bridge deferred: ...` naming the job id, exit 0, no `Error:` line -- a
    deferral is neither silent nor a failure (L98)."""
    base, root = live
    jid = _start_running_job(base, root)
    monkeypatch.setenv("RMX_BRIDGE_WAIT_S", "0.2")
    memdir = base / "memory"
    memdir.mkdir()
    (memdir / "mine_r7.md").write_text(GMD.format(id="mine_r7", body="mine"), encoding="utf-8")
    r = CliRunner().invoke(cli_mod.main, ["memory", "sync-disk", str(memdir)])
    text = f"exit {r.exit_code}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    warn = [ln for ln in r.stderr.splitlines()
            if ln.startswith("warning: memory bridge deferred:")]
    assert len(warn) == 1 and jid in warn[0], \
        f"expected ONE stderr `warning: memory bridge deferred:` line naming job {jid}\n{text}"
    assert r.exit_code == 0, f"a deferred sync-disk exited {r.exit_code}\n{text}"
    assert not _errors(r.stderr), f"a deferred sync-disk printed an `Error:` line\n{text}"


# =============================================================================================
# bug-261: a store dir ignores itself (`.refmatrix/.gitignore` holding `*`)
# =============================================================================================
# A fleet repo whose own `.gitignore` lacks `.refmatrix/` (atlftpd) left the live store untracked
# and NOT ignored, so `git add -A` / `rmx save-state --commit` would commit the catalogs and STM
# rings. These repos carry NO ignore rule of their own: the store dir's file is the only one.

def _bare_repo(prefix: str) -> tuple[Path, Path]:
    """A git repo `proj` with a README and no `.gitignore` anywhere, under a short root."""
    base = Path(rmx_sandbox.short_root(prefix)).resolve()
    proj = base / "proj"
    proj.mkdir()
    r = subprocess.run(["git", "-C", str(proj), "init", "-q", "--template=", "-b", "main"],
                       env=_base_env(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    (proj / "README.md").write_text("r\n", encoding="utf-8")
    return base, proj


def _untracked(proj: Path) -> list[str]:
    r = subprocess.run(["git", "-C", str(proj), "status", "--porcelain", "--untracked-files=all"],
                       env=_base_env(), capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return [ln[3:] for ln in r.stdout.splitlines()]


def test_rmx_init_makes_a_store_dir_git_never_adds(monkeypatch):
    """bug-261: `rmx init` in a repo with no ignore rule writes `.refmatrix/.gitignore` (`*`), so
    `git status` lists nothing under `.refmatrix/` (README.md shows: no blanket rule hides it)."""
    base, proj = _bare_repo("b261i-")
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    try:
        r = CliRunner().invoke(cli_mod.main, ["init", "--path", str(proj), "--no-hooks",
                                              "--no-agents"])
        text = f"exit {r.exit_code}\n{r.output}"
        assert r.exit_code == 0, text
        assert (proj / ".refmatrix" / "catalog.duckdb").exists() or \
            any((proj / ".refmatrix").glob("catalog*.duckdb")), f"no store made\n{text}"
        listed = _untracked(proj)
        assert "README.md" in listed, f"fixture: git lists nothing at all: {listed}"
        leaked = [p for p in listed if p.startswith(".refmatrix")]
        assert not leaked, f"git would add the store's files: {leaked}\n{text}"
        assert "store gitignore: wrote" in text, text
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(300)
@pytest.mark.parametrize("state", ["absent", "differs"])
@pytest.mark.parametrize("entry", ["daemon start", "install-hooks --apply"])
def test_an_existing_store_dir_gets_its_gitignore_and_a_differing_one_is_kept(
        entry, state, monkeypatch):
    """bug-261: a store made before the fix (no `.gitignore` in it) gets one at the next daemon
    start or `install-hooks --apply`; a `.gitignore` there with other rules is left as it is,
    and the entry says so (the daemon's log, the install plan)."""
    base, proj = _bare_repo("b261e-")
    store = proj / ".refmatrix"
    other = "catalog*.duckdb\n"
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    monkeypatch.setenv("PYTHONPATH", absolute_pythonpath(os.environ.get("PYTHONPATH")))
    try:
        s = Store(store)
        s.init()
        s.close()
        gi = store / ".gitignore"
        assert not gi.exists(), "fixture: Store.init wrote the file; the test proves nothing"
        if state == "differs":
            gi.write_text(other, encoding="utf-8")
        if entry == "daemon start":
            assert len(str(dm.socket_path(store))) < 100, dm.socket_path(store)
            pid = dm.spawn_daemon_subprocess(store, watch_root=[])
            assert pid and dm.ping(store), "fixture: the daemon did not come up"
            assert dm.stop_daemon(store), "the daemon did not stop"
            said = (store / dm.LOG_NAME).read_text(encoding="utf-8")
        else:
            monkeypatch.chdir(proj)
            r = CliRunner().invoke(cli_mod.main, ["install-hooks", "--apply", "--no-git",
                                                  "--no-claude", "--no-briefing"])
            said = f"exit {r.exit_code}\n{r.output}"
            assert r.exit_code == 0, said
        if state == "absent":
            assert gi.read_text(encoding="utf-8") == store_mod.STORE_IGNORE_BODY, said
            leaked = [p for p in _untracked(proj) if p.startswith(".refmatrix")]
            assert not leaked, f"[{entry}] git would add the store's files: {leaked}"
            assert f"store gitignore: wrote {gi}" in said, f"[{entry}] not said:\n{said}"
        else:
            assert gi.read_text(encoding="utf-8") == other, f"[{entry}] the user's file changed"
            assert f"store gitignore: {gi} differs" in said, f"[{entry}] not said:\n{said}"
    finally:
        dm.stop_daemon(store)
        shutil.rmtree(base, ignore_errors=True)
