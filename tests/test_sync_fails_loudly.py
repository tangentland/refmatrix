"""A sync that stops in an error fails loudly (task 26.2 r1/r2).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 2 round, bug and task files; each
section below the first is headed by the file it came from.

Task 26.2 r1 remedy: a sync that stops in an error fails LOUDLY (user requirement,
2026-11-10, verbatim: "if the sync stops in an error, it needs to fail loudly on the commandline
or console, not just logs").

WHY. 26.2 r1 GREEN (497f7f0) made `Store.purge_path` fail closed: when the memory that may own
the anchors at a path has unreadable metadata, it RAISES rather than deleting or keeping them
silently. A raise is only fail-closed if someone sees it. Four of the surfaces that carry a
sync are pinned here with that real raise as the error (x's `memory_content.metadata` =
`'{not json'` on a throwaway store). The fifth, the hooks' `rmx sync --flush-queue --async`
(ch-bsd 26.2 r2 #b2-1: "Four surfaces" was false), and the per-path refusal (#s2-1) are in
`tests/test_sync_fails_loudly.py`:

1. the in-process CLI (`rmx sync -f|-i P`, no daemon): non-zero exit, error naming x on STDERR;
2. the daemon-routed CLI (`rmx sync --since HEAD~1`): the daemon replies ok:false, and the CLI
   exits non-zero and names x;
3. the generated git hooks (`hooks.GIT_HOOK_SCRIPTS`): they ran `rmx sync ... >/dev/null 2>&1 ||
   true`, which discards every error. A real post-commit hook, installed by `_install_git_hooks`
   into a throwaway repo, must leave the error on the committing terminal's stderr;
4. the daemon watcher (no terminal): a failed watch flush was only written to `rmxd.log`.
   `rmx daemon status` must print it, naming the error, until a later successful flush clears
   it.

Nothing is mocked. The hook test puts a launcher named `rmx` on PATH that execs THIS checkout's
CLI (`python -m refmatrix.cli`), the way `~/bin/rmx` execs the deploy tree. It is a PATH shim,
not a stand-in: the sync it runs is the real one.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import hooks as hooks_mod
from tests.test_bridge_move_safety import X_MD, _bridge, _invoke
from tests.test_bridge_move_safety import MEMORY_X, _commit, _git, _init_repo, _proj_memdir, _restart, _set_metadata_raw, absolute_pythonpath, gitproj, gitproj_inproc
from refmatrix import sync as syncmod
from tests.test_bridge_move_safety import _anchor_paths, _memdir, _with_store
from tests.test_bridge_move_safety import ANCHORS, CHECKOUT_SRC


def _broken_x(proj: Path, root: Path, *, daemon_up: bool,
              memdir: "Path | None" = None) -> tuple[Path, str]:
    """Bridge the in-repo memdir (created unless given), then make x's metadata unreadable
    (daemon stopped for the write, restarted after when it was up). Returns (memdir, resolved
    a/x.md)."""
    memdir = memdir or _proj_memdir(proj, marker=False)
    _bridge(memdir)
    if daemon_up:
        dm.stop_daemon(root)
    _set_metadata_raw(root, "x", "{not json")
    if daemon_up:
        _restart(root)
    return memdir, str((memdir / "a" / "x.md").resolve())


def _edit_x(memdir: Path, n: int = 1) -> None:
    (memdir / "a" / "x.md").write_text(X_MD.format(id="x", body=f"edited body of x, rev {n}"),
                                       encoding="utf-8")


def _cli_env(root: Path) -> dict:
    """The env every subprocess / PATH-shim leg runs with: the throwaway root, and THIS
    checkout's `src` as an absolute PYTHONPATH (ch-bsd 26.2 r2 #m2-1)."""
    return {**os.environ, "REFMATRIX_ROOT": str(root),
            "PYTHONPATH": absolute_pythonpath(os.environ.get("PYTHONPATH"))}


# =============================================================================================
# 1. the in-process CLI
# =============================================================================================

@pytest.mark.parametrize("flag", ["-f", "-i"])
def test_in_process_sync_error_exits_nonzero_and_names_it_on_stderr(gitproj_inproc, flag):
    base, proj, root = gitproj_inproc
    memdir, p = _broken_x(proj, root, daemon_up=False)
    assert not dm.ping(root), "fixture: a daemon is up; this is the in-process leg"
    r = subprocess.run([sys.executable, "-m", "refmatrix.cli", "sync", "--project-root",
                        str(proj), flag, p], capture_output=True, text=True, cwd=str(proj),
                       env=_cli_env(root), timeout=180)
    assert r.returncode != 0, \
        f"`rmx sync {flag} P` exited 0 over a failed purge\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert MEMORY_X.search(r.stderr), \
        f"`rmx sync {flag} P`: stderr does not name memory x\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    # A CLEAN failure, as the daemon route gives (`Error: daemon sync_since failed: ...`): a raw
    # traceback reads like a crash, not a refusal (team-lead, 2026-11-10).
    assert "Traceback (most recent call last)" not in r.stderr, \
        f"`rmx sync {flag} P` failed as a raw traceback, not a clean error\nstderr:\n{r.stderr}"
    err = [ln for ln in r.stderr.splitlines() if ln.startswith("Error:")]
    assert any(MEMORY_X.search(ln + " ") and "metadata" in ln for ln in err), \
        f"`rmx sync {flag} P`: no `Error:` line naming memory x and its metadata\n" \
        f"stderr:\n{r.stderr}"


# =============================================================================================
# 2. the daemon-routed CLI
# =============================================================================================

def test_daemon_routed_sync_error_is_an_error_reply_and_a_loud_cli_exit(gitproj):
    base, proj, root = gitproj
    _init_repo(proj)
    memdir = _proj_memdir(proj, marker=False)
    _commit(proj, "c0")
    memdir, p = _broken_x(proj, root, daemon_up=True, memdir=memdir)
    _edit_x(memdir)
    _commit(proj, "c1: edit a/x.md")
    assert dm.ping(root), "fixture: the daemon is down; this is the daemon-routed leg"
    r = CliRunner().invoke(cli_mod.main, ["sync", "--project-root", str(proj),
                                          "--since", "HEAD~1"])
    text = f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}\nexception: {r.exception!r}"
    assert r.exit_code != 0, f"`rmx sync --since HEAD~1` exited 0 over a failed purge\n{text}"
    assert MEMORY_X.search(r.stderr), f"the CLI's stderr does not name memory x\n{text}"
    resp = dm.call(root, "sync_since", {"project_root": str(proj), "git_ref": "HEAD~1",
                                        "semantic": False}, timeout=120.0, retries=0)
    assert resp.get("ok") is False, f"the daemon replied success over a failed purge: {resp}"
    assert MEMORY_X.search(str(resp.get("error"))), f"the error reply does not name x: {resp}"


# =============================================================================================
# 3. the generated git hooks
# =============================================================================================

_DISCARD = re.compile(r"2>\s*/dev/null|>\s*/dev/null\s+2>&1|&>\s*/dev/null|\|\|\s*(true|:)\b")


@pytest.mark.parametrize("name", sorted(hooks_mod.GIT_HOOK_SCRIPTS))
def test_generated_git_hook_does_not_discard_the_sync_failure(name):
    """Every hook line that runs `rmx sync` keeps its stderr and its exit status: no
    `2>/dev/null`, no `>/dev/null 2>&1`, no `&>/dev/null`, no `|| true`. (stdout may be
    quieted with `>/dev/null`; the job may stay backgrounded.)"""
    lines = [ln for ln in hooks_mod.GIT_HOOK_SCRIPTS[name].splitlines() if "rmx sync" in ln]
    assert lines, f"{name}: no `rmx sync` line"
    bad = [ln for ln in lines if _DISCARD.search(ln)]
    assert not bad, f"{name} discards the sync's error: {bad}"


@pytest.mark.timeout(300)
def test_installed_post_commit_hook_leaves_a_failing_sync_on_the_terminal(gitproj_inproc):
    base, proj, root = gitproj_inproc
    _init_repo(proj)
    memdir = _proj_memdir(proj, marker=False)
    _commit(proj, "c0")
    memdir, p = _broken_x(proj, root, daemon_up=False, memdir=memdir)
    out = hooks_mod._install_git_hooks(proj, apply=True, force=True)
    assert (proj / ".git" / "hooks" / "post-commit").exists(), f"hook not installed: {out}"
    bindir = base / "bin"
    bindir.mkdir()
    shim = bindir / "rmx"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m refmatrix.cli "$@"\n',
                    encoding="utf-8")
    shim.chmod(0o755)
    _edit_x(memdir)
    _git(proj, "add", "-A")
    env = {**_cli_env(root), "PATH": f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    # hooks ON for this one commit. capture waits for EOF, i.e. for the backgrounded sync too.
    r = subprocess.run(["git", "-C", str(proj), "commit", "-q", "-m", "c1: edit a/x.md"],
                       capture_output=True, text=True, env=env, timeout=240)
    assert r.returncode == 0, f"the commit itself failed: {r.stdout}{r.stderr}"
    assert MEMORY_X.search(r.stderr), \
        f"the post-commit sync failed silently: nothing naming memory x on the terminal\n" \
        f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}"


# =============================================================================================
# 4. the daemon watcher
# =============================================================================================

def _log_lines(root: Path) -> list[str]:
    p = root / dm.LOG_NAME
    return p.read_text(encoding="utf-8", errors="replace").splitlines() if p.exists() else []


def _poll_log(root: Path, pred, touch, *, bound: float = 120.0) -> list[str]:
    """Re-touch (each write is a fresh fs event) until a log line satisfies `pred`: the first
    event can land before the observer is scheduled (the test_task3_7_curator pattern)."""
    deadline = time.monotonic() + bound
    next_touch, n = 0.0, 0
    while time.monotonic() < deadline:
        hits = [ln for ln in _log_lines(root) if pred(ln)]
        if hits:
            return hits
        if time.monotonic() >= next_touch:
            n += 1
            touch(n)
            next_touch = time.monotonic() + 3.0
        time.sleep(0.2)
    raise AssertionError(f"no matching rmxd.log line in {bound}s ({n} touches):\n"
                         + "\n".join(_log_lines(root)[-20:]))


def _status() -> str:
    r = CliRunner().invoke(cli_mod.main, ["daemon", "status"])
    return f"{r.output}"


# X_MD with its `## Second {#two}` section deleted: the edit that makes the removal step judge
# `x#two` (L321, F10).
_X_WITHOUT_TWO = X_MD.replace("\n\n## Second {{#two}}\n\nbeta\n", "\n")
assert _X_WITHOUT_TWO != X_MD and "{{#one}}" in _X_WITHOUT_TWO


@pytest.mark.timeout(300)
def test_failed_watch_flush_is_printed_by_daemon_status_until_a_good_flush(gitproj):
    """The narrowest real trigger the watcher can reach (it drops hidden segments, so not the
    memdir): a project doc `docs/x.md` with GMD id `x` holds the `x#...` concepts while memory
    x's metadata is unreadable. The re-sync edit DELETES the doc's `## Second {#two}` heading,
    so the GMD pass's removal step (task 31.1 R6, #r6-removed-bridge) must decide whether
    memory x owns `x#two` before removing it; x's metadata cannot be read, so
    `Store._memory_owned_anchor_ids` raises `MemoryOwnershipError` naming x.

    The trigger moved with R6 (L321, F10): it used to be the GMD dispatch's whole-path
    `purge_path`, which raised on ANY re-sync of the doc; R6 removed that purge, so a plain edit
    no longer reaches the ownership check, and only an edit that removes an anchor does.

    Setup goes through the fixture's NON-watching daemon: an in-process `rmx sync` leaves this
    process holding the catalog (the command never closes its store), and the watching daemon
    then cannot start."""
    base, proj, root = gitproj
    _bridge(_proj_memdir(proj, marker=False))
    docs = proj / "docs"
    docs.mkdir()
    doc = docs / "x.md"
    doc.write_text(X_MD.format(id="x", body="a project doc that reuses the id x"),
                   encoding="utf-8")
    _invoke(["sync", "--project-root", str(proj), "-f", str(doc.resolve())])
    dm.stop_daemon(root)
    _set_metadata_raw(root, "x", "{not json")
    assert dm.spawn_daemon_subprocess(root, watch_root=[proj]) and dm.ping(root)
    try:
        failed = _poll_log(
            root, lambda ln: "watch flush failed" in ln,
            lambda n: doc.write_text(_X_WITHOUT_TWO.format(id="x", body=f"doc rev {n}"),
                                     encoding="utf-8"))
        assert MEMORY_X.search(failed[-1]), f"fixture: the flush failed for another reason: {failed}"
        out = _status()
        assert re.search(r"watch|flush", out, re.I) and MEMORY_X.search(out), \
            f"`rmx daemon status` does not print the failed watch flush naming memory x:\n{out}"
        # a later successful flush clears it: wait until the NEWEST flush line is a success
        ok = docs / "ok.md"

        def _good(_ln: str) -> bool:
            flushes = [x for x in _log_lines(root) if "watch flush" in x]
            return bool(flushes) and "watch flush failed" not in flushes[-1]
        _poll_log(root, _good, lambda n: ok.write_text(f"# ok\n\nrev {n}\n", encoding="utf-8"))
        out = _status()
        assert not MEMORY_X.search(out), \
            f"`rmx daemon status` still prints the old failure after a good flush:\n{out}"
    finally:
        if dm.ping(root):
            dm.stop_daemon(root)


# ---- folded from test_sync_fails_loudly_r2.py: Task 26.2, ch-bsd r2 remedy (`workflow/bullshit/2026-11-10-1915-task26.2-r2-remedy-9204814 

D_PY = "def d():\n    return 1\n"


# ---- setup: the auditor's probe, as fixtures ------------------------------------------------

# The `~/.claude/projects/<slug>` dirs `_outside_memdir` made, removed after each test.
_SLUG_DIRS: "list[Path]" = []


@pytest.fixture(autouse=True)
def _remove_slug_dirs():
    yield
    import shutil
    while _SLUG_DIRS:
        shutil.rmtree(_SLUG_DIRS.pop(), ignore_errors=True)


def _outside_memdir(proj: Path) -> Path:
    """Outside the project tree, where refmatrix's own memdir is: `$HOME/.claude/projects/<slug of
    proj>/memory` (the sandbox HOME). bug-677 (fix-677, the lead's ruling 2026-12-08): it was
    `<base>/.claude/projects/slug/memory`, a dir no store owns (not under `$HOME`, not the
    project's slug), so `sync --enqueue-only` now refuses x there and the flush never met it."""
    from refmatrix.discovery import projects_slug
    slug_dir = Path.home() / ".claude" / "projects" / projects_slug(proj)
    _SLUG_DIRS.append(slug_dir)
    return _memdir(slug_dir, marker=False, name="memory")


def _setup(base: Path, proj: Path, root: Path, *, daemon_up: bool) -> tuple[Path, str, str]:
    """Bridge x and y, write `docs/d.py`, break x's metadata. Returns (memdir, x.md, d.py), the
    paths resolved. The daemon is stopped for the metadata write and restarted after."""
    memdir = _outside_memdir(proj)
    _bridge(memdir)
    (proj / "docs").mkdir()
    d = proj / "docs" / "d.py"
    d.write_text(D_PY, encoding="utf-8")
    if daemon_up:
        dm.stop_daemon(root)
    _set_metadata_raw(root, "x", "{not json")
    if daemon_up:
        _restart(root)
    return memdir, str((memdir / "a" / "x.md").resolve()), str(d.resolve())


def _enqueue(*paths: str) -> None:
    out = _invoke(["sync", "--enqueue-only", *[a for p in paths for a in ("-f", p)]])
    assert "enqueued" in out, f"fixture: enqueue failed: {out}"


def _rmx(proj: Path, root: Path, *args: str) -> subprocess.CompletedProcess:
    """The real CLI in a child, as a hook runs it (cwd = the project)."""
    return subprocess.run([sys.executable, "-m", "refmatrix.cli", *args], capture_output=True,
                          text=True, cwd=str(proj), env=_cli_env(root), timeout=180)


def _async_lines(root: Path) -> list[str]:
    return [ln for ln in _log_lines(root) if "async flush" in ln]


def _status_sync_fails_loudly_r2() -> str:
    return CliRunner().invoke(cli_mod.main, ["daemon", "status"]).output


def _await_failed_flush(root: Path, n0: int, *, bound: float = 90.0) -> None:
    """Until the async flush over broken x has finished: `daemon status` names x (the fixed
    daemon), or `rmxd.log` gained an `async flush` line (497f7f0..440d816 log only failures).
    Then a short settle, so the runner has released the store lock."""
    deadline = time.monotonic() + bound
    while time.monotonic() < deadline:
        if len(_async_lines(root)) > n0 or MEMORY_X.search(_status_sync_fails_loudly_r2()):
            time.sleep(1.0)
            return
        time.sleep(0.5)
    raise AssertionError(f"the async flush gave no sign of finishing in {bound}s; rmxd.log:\n"
                         + "\n".join(_log_lines(root)[-15:]))


def _failed_async_flush(gitproj) -> tuple[Path, Path, Path, Path, str, str]:
    base, proj, root = gitproj
    memdir, x, d = _setup(base, proj, root, daemon_up=True)
    _enqueue(x, d)
    n0 = len(_async_lines(root))
    r = _rmx(proj, root, "sync", "--flush-queue", "--async", "--project-root", str(proj))
    assert "Traceback" not in r.stderr, f"fixture: the async flush CLI crashed:\n{r.stderr}"
    _await_failed_flush(root, n0)
    return base, proj, root, memdir, x, d


def _entities_at(root: Path, path: str) -> int:
    return _with_store(root, lambda s: s._connect().execute(
        "SELECT count(*) FROM entities WHERE path = ?", (path,)).fetchone()[0])


def _queued(root: Path) -> list[str]:
    q = root / syncmod.QUEUE_FILE
    if not q.exists():
        return []
    return [str(Path(ln.strip()).resolve()) for ln in q.read_text().splitlines() if ln.strip()]


# =============================================================================================
# b2-1 (a): `rmx daemon status` prints a failed async flush until a clean one clears it
# =============================================================================================

def test_b21a_failed_async_flush_is_printed_by_daemon_status_until_a_clean_flush(gitproj):
    base, proj, root, memdir, x, d = _failed_async_flush(gitproj)
    log = [ln for ln in _async_lines(root) if MEMORY_X.search(ln)]
    out = _status_sync_fails_loudly_r2()
    assert re.search(r"async", out, re.I) and MEMORY_X.search(out), \
        f"`rmx daemon status` does not print the failed async flush naming memory x " \
        f"(rmxd.log has it: {log}):\n{out}"
    # The route's next CLEAN flush clears it. Forget x through the daemon (the memory verb),
    # so the next flush of x.md has no unreadable owner; queue x.md and d.py again.
    _invoke(["memory", "forget", "x", "--yes"])
    _enqueue(x, d)
    deadline = time.monotonic() + 60
    queued = False
    while not queued and time.monotonic() < deadline:     # wait out a flush still pending
        resp = dm.call(root, "flush_queue_async", {"project_root": str(proj), "semantic": False},
                       timeout=30.0, retries=0)
        assert resp.get("ok"), f"flush_queue_async op failed: {resp}"
        queued = bool(resp["result"].get("queued"))
        if not queued:
            time.sleep(0.5)
    assert queued, "no async flush could be queued in 60s"
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and MEMORY_X.search(_status_sync_fails_loudly_r2()):
        time.sleep(0.5)
    out = _status_sync_fails_loudly_r2()
    assert not MEMORY_X.search(out), \
        f"`rmx daemon status` still prints the failure after a clean async flush:\n{out}"


# =============================================================================================
# b2-1 (b): the next async-flush invocation is loud while an error is recorded
# =============================================================================================

def test_b21b_next_async_flush_cli_prints_the_recorded_error_and_exits_nonzero(gitproj):
    base, proj, root, memdir, x, d = _failed_async_flush(gitproj)
    r = _rmx(proj, root, "sync", "--flush-queue", "--async", "--project-root", str(proj))
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, \
        f"`rmx sync --flush-queue --async` exited 0 while a failed async flush is recorded\n{text}"
    assert MEMORY_X.search(r.stderr), f"the recorded error naming memory x is not on stderr\n{text}"
    assert "Traceback (most recent call last)" not in r.stderr, f"a crash, not a report\n{text}"


# =============================================================================================
# b2-1 (c): the generated Claude hooks that run the flush keep its failure
# =============================================================================================

def _flush_hook_commands(root: Path) -> dict[str, str]:
    block = hooks_mod._claude_hook_block(root)["hooks"]
    out: dict[str, str] = {}
    for event in ("Stop", "SubagentStop", "SessionStart"):
        for group in block.get(event, []):
            for h in group.get("hooks", []):
                cmd = h.get("command", "")
                if "--flush-queue" in cmd:
                    out[event] = cmd
    return out


def test_b21c_generated_flush_hooks_do_not_discard_the_flush_failure(tmp_path):
    cmds = _flush_hook_commands(tmp_path / ".refmatrix")
    assert set(cmds) == {"Stop", "SubagentStop", "SessionStart"}, f"flush hooks found: {cmds}"
    bad = {}
    for event, cmd in cmds.items():
        # the flush invocation up to the next command separator / group close
        segs = [m.group(0) for m in re.finditer(r"rmx sync --flush-queue[^;)]*", cmd)]
        assert segs, f"{event}: no flush invocation in {cmd!r}"
        hits = [sg for sg in segs if _DISCARD.search(sg)]
        if hits:
            bad[event] = hits
    assert not bad, f"generated hooks discard the flush's failure: {bad}"


@pytest.mark.parametrize("event", ["Stop", "SessionStart"])
def test_b21c_generated_flush_hook_run_over_a_recorded_error_fails_naming_it(gitproj, event):
    """The hook command as generated, run by bash the way Claude Code runs it, with `$HOME/bin/rmx`
    (HOOK_ENV puts it first on PATH) a launcher that execs this checkout's CLI."""
    base, proj, root, memdir, x, d = _failed_async_flush(gitproj)
    cmd = _flush_hook_commands(root)[event]
    home = base / "home"
    (home / "bin").mkdir(parents=True)
    shim = home / "bin" / "rmx"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" -m refmatrix.cli "$@"\n',
                    encoding="utf-8")
    shim.chmod(0o755)
    env = {**_cli_env(root), "HOME": str(home)}
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, cwd=str(proj),
                       env=env, timeout=240)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, f"the {event} hook exited 0 over a recorded async-flush error\n{text}"
    assert MEMORY_X.search(r.stderr), f"the {event} hook's stderr does not name memory x\n{text}"


# =============================================================================================
# s2-1: one bad memory is refused per path; the rest of the batch is synced
# =============================================================================================

def test_s21_in_process_sync_refuses_x_and_still_syncs_the_rest_of_the_batch(gitproj_inproc):
    base, proj, root = gitproj_inproc
    memdir, x, d = _setup(base, proj, root, daemon_up=False)
    r = _rmx(proj, root, "sync", "--project-root", str(proj), "-f", x, "-f", d)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode != 0, f"`rmx sync -f x.md -f d.py` exited 0 over a refused path\n{text}"
    assert any(MEMORY_X.search(ln + " ") for ln in r.stderr.splitlines()
               if ln.startswith("Error:")), f"no `Error:` line naming memory x\n{text}"
    assert _entities_at(root, d) >= 1, f"docs/d.py was not synced: x's refusal took the batch\n{text}"
    assert set(_anchor_paths(root, "x")) == ANCHORS, \
        f"x's anchors after the refused sync: {_anchor_paths(root, 'x')}"


def test_s21_async_flush_refuses_x_requeues_it_and_syncs_d_py(gitproj):
    base, proj, root, memdir, x, d = _failed_async_flush(gitproj)
    dm.stop_daemon(root)
    assert _entities_at(root, d) >= 1, \
        f"docs/d.py was not synced: x's refusal took the async batch (queue now {_queued(root)})"
    assert set(_anchor_paths(root, "x")) == ANCHORS, \
        f"x's anchors after the refused flush: {_anchor_paths(root, 'x')}"
    q = _queued(root)
    assert x in q, f"x.md was not put back on the queue (the next flush must retry it): {q}"
    assert d not in q, f"d.py was re-queued although it synced: {q}"


# =============================================================================================
# s2-1, the removal-step twin (task 31.1 R6; L322): a GMD doc whose edit removes an anchor that
# an unreadable memory might own is refused PER PATH; the rest of the batch is synced
# =============================================================================================
#
# Under R6 the GMD pass removes the rows an edit no longer names, and asks
# `Store._memory_owned_anchor_ids` first; memory x's unreadable metadata makes it raise
# `MemoryOwnershipError`. Master refused that error per path in `_sync_one` (26.2 r2 s2-1);
# raised inside the batch GMD pass it rolls back every path of the batch. L322 withdrew L321
# (4), which had accepted the batch-wide raise.

_X_DOC = X_MD.format(id="x", body="a project doc that reuses the id x")
_X_DOC_EDITED = X_MD.replace("\n\n## Second {{#two}}\n\nbeta\n", "\n").format(
    id="x", body="the edit deletes the #two section")
_Y_DOC = ('---\ngmd: "0.1"\nid: ydoc\ntitle: "Y"\ntags: [t]\n---\n\n# Y {{#root}}\n\n'
          "{body}\n")
_GMD_MTIME = [1_700_000_000.0]


def _write_bumped(p: Path, text: str) -> str:
    """Write, and stamp a strictly later mtime so the sync's mtime gate sees the edit."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    _GMD_MTIME[0] += 10.0
    os.utime(p, (_GMD_MTIME[0], _GMD_MTIME[0]))
    return str(p.resolve())


def _setup_gmd_batch(base: Path, proj: Path, root: Path, *, daemon_up: bool) -> tuple[str, str]:
    """Memory x bridged (outside the project); project docs `docs/x.md` (GMD id x, holding the
    `x#...` concepts) and `docs/y.md` (GMD id ydoc) synced while x is healthy; then x's
    metadata broken, and both docs edited: x's edit deletes `{#two}`, y's adds `zanzibar`.
    Returns (x doc, y doc), resolved. Every sync is a child CLI (an in-process `rmx sync`
    keeps this process holding the catalog); with a daemon up the child hands it over."""
    _bridge(_outside_memdir(proj))
    x = _write_bumped(proj / "docs" / "x.md", _X_DOC)
    y = _write_bumped(proj / "docs" / "y.md", _Y_DOC.format(body="y, first version."))
    r = _rmx(proj, root, "sync", "--project-root", str(proj), "-f", x, "-f", y)
    assert r.returncode == 0, f"fixture: the healthy sync failed:\n{r.stdout}\n{r.stderr}"
    if daemon_up:
        dm.stop_daemon(root)
    assert set(_anchor_paths(root, "x").values()) == {x}, \
        f"fixture: the doc did not take x's concepts: {_anchor_paths(root, 'x')}"
    _set_metadata_raw(root, "x", "{not json")
    if daemon_up:
        _restart(root)
    _write_bumped(Path(x), _X_DOC_EDITED)
    _write_bumped(Path(y), _Y_DOC.format(body="y, edited: names zanzibar."))
    return x, y


def _y_synced(root: Path) -> bool:
    """y's edit landed: its new body term is indexed on ydoc's rows."""
    return _with_store(root, lambda s: s._connect().execute(
        "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
        "JOIN entities c ON c.id = el.concept_id WHERE (o.name = 'ydoc' OR o.name LIKE "
        "'ydoc#%') AND c.kind = 'concept' AND lower(c.name) LIKE '%zanzibar%'").fetchone()[0]) > 0


_X_DOC_ANCHORS = {"x#root", "x#one", "x#two"}


@pytest.mark.parametrize("route", ["sync", "ingest"])
def test_s21_removal_step_in_process_refuses_x_and_still_syncs_y(gitproj_inproc, route):
    """`sync`: `rmx sync -f x.md -f y.md`. `ingest` (L325 (3), G1): `rmx ingest <proj>`, the
    code+docs pass, whose per-path refusal raise (`_ingest_markdown_gmd`) no test pinned;
    mutant `66186c90` deletes it and the ingest exits 0 over a refused doc."""
    base, proj, root = gitproj_inproc
    x, y = _setup_gmd_batch(base, proj, root, daemon_up=False)
    args = (["sync", "--project-root", str(proj), "-f", x, "-f", y] if route == "sync"
            else ["ingest", str(proj)])
    r = _rmx(proj, root, *args)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert _y_synced(root), f"{route}: docs/y.md was not synced: x's refusal took the batch\n{text}"
    assert r.returncode != 0, f"`rmx {' '.join(args[:1])}` exited 0 over a refused path\n{text}"
    assert any(MEMORY_X.search(ln + " ") for ln in r.stderr.splitlines()
               if ln.startswith("Error:")), f"no `Error:` line naming memory x\n{text}"
    assert "Traceback (most recent call last)" not in r.stderr, f"a crash, not a report\n{text}"
    got = _anchor_paths(root, "x")
    assert set(got) >= _X_DOC_ANCHORS and set(got.values()) == {x}, \
        f"x's anchors after the refused sync: {got}"


def test_s21_removal_step_async_flush_refuses_x_requeues_it_and_syncs_y(gitproj):
    base, proj, root = gitproj
    x, y = _setup_gmd_batch(base, proj, root, daemon_up=True)
    _enqueue(x, y)
    n0 = len(_async_lines(root))
    r = _rmx(proj, root, "sync", "--flush-queue", "--async", "--project-root", str(proj))
    assert "Traceback" not in r.stderr, f"fixture: the async flush CLI crashed:\n{r.stderr}"
    _await_failed_flush(root, n0)
    dm.stop_daemon(root)
    assert _y_synced(root), \
        f"docs/y.md was not synced: x's refusal took the async batch (queue now {_queued(root)})"
    got = _anchor_paths(root, "x")
    assert set(got) >= _X_DOC_ANCHORS and set(got.values()) == {x}, \
        f"x's anchors after the refused flush: {got}"
    q = _queued(root)
    assert x in q, f"docs/x.md was not put back on the queue (the next flush must retry it): {q}"
    assert y not in q, f"docs/y.md was re-queued although it synced: {q}"


def test_m3_non_memory_ingest_gmd_refusal_exits_1_with_an_error_line(gitproj_inproc):
    """L325 (4), M3: the non-memory `rmx ingest-gmd <file>` route can refuse a doc through the
    removal step's ownership check; as s2-1, the refusal is an `Error:` line naming the memory
    and exit 1 (at `5e557913` it is a stdout report line and exit 0). x keeps its rows."""
    base, proj, root = gitproj_inproc
    x, _y = _setup_gmd_batch(base, proj, root, daemon_up=False)
    r = _rmx(proj, root, "ingest-gmd", x)
    text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
    assert r.returncode == 1, f"`rmx ingest-gmd x.md` exited {r.returncode} over a refused doc\n{text}"
    assert any(MEMORY_X.search(ln + " ") for ln in r.stderr.splitlines()
               if ln.startswith("Error:")), f"no `Error:` line naming memory x\n{text}"
    assert "Traceback (most recent call last)" not in r.stderr, f"a crash, not a report\n{text}"
    got = _anchor_paths(root, "x")
    assert set(got) >= _X_DOC_ANCHORS and set(got.values()) == {x}, \
        f"x's anchors after the refused ingest-gmd: {got}"


# =============================================================================================
# m2-1: a child leg imports this checkout whatever PYTHONPATH the caller set
# =============================================================================================

def test_m21_child_env_imports_this_checkout_under_a_relative_pythonpath(monkeypatch, tmp_path):
    """The caller ran pytest with `PYTHONPATH=src` (relative). A child in a throwaway cwd must
    still import `<checkout>/src/refmatrix`, through the env the tests hand down."""
    # ONLY the relative entry for the checkout: the caller's absolute one is removed, or it
    # would mask the defect (the sandbox's own absolute entries stay).
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(
        ["src", *[e for e in os.environ.get("PYTHONPATH", "").split(os.pathsep)
                  if e and os.path.normpath(e) != CHECKOUT_SRC]]))
    env = _cli_env(tmp_path / ".refmatrix")
    r = subprocess.run([sys.executable, "-c", "import refmatrix; print(refmatrix.__file__)"],
                       capture_output=True, text=True, cwd=str(tmp_path), env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    got = Path(r.stdout.strip()).resolve()
    assert got == Path(CHECKOUT_SRC, "refmatrix", "__init__.py").resolve(), \
        f"the child imported {got}, not this checkout ({CHECKOUT_SRC}); env PYTHONPATH=" \
        f"{env.get('PYTHONPATH')!r}"
    assert env["PYTHONPATH"].split(os.pathsep)[0] == CHECKOUT_SRC
    assert all(os.path.isabs(e) for e in env["PYTHONPATH"].split(os.pathsep) if e)


# ---- task 24.2a AC-4 (R6): `rmx_sync`, one attempt, busy is loud -------------------------------


def test_sync_flush_against_a_held_writer_raises_busy_and_opens_no_catalog():
    """AC-4 (R6). `rmx_sync(action="flush")` on a REAL daemon whose writer lock the test holds
    raises `VerbBusyError` within its (test-sized) `timeout`, never falls back to an in-process
    flush, and leaves every catalog file as it was. The `enqueue` action appends to
    `dirty.queue` (no catalog is opened). HEAD: no `rmx_sync` verb (the daemon, the hold and the
    catalog snapshot run first and are the fixture's proof)."""
    from refmatrix import verbs
    from tests.held_writer import HeldWriterDaemon
    root = Path(os.environ["REFMATRIX_ROOT"])
    (root / "dirty.queue").unlink(missing_ok=True)

    def sync(**args):
        return verbs.VERBS["rmx_sync"].run(root, args)
    with HeldWriterDaemon(root, flush_s=3600) as hd:
        before = {p.name: p.stat().st_mtime_ns for p in root.glob("catalog*")}
        hd.hold()
        assert hd.is_held() and before, f"fixture: the writer is not held or no catalog: {before}"
        t0 = time.monotonic()
        with pytest.raises(verbs.VerbBusyError):
            sync(action="flush", timeout=1.0)
        assert time.monotonic() - t0 < 30, "the flush sat out a production timeout"
        assert hd.is_held() and hd.proc.poll() is None
        after = {p.name: p.stat().st_mtime_ns for p in root.glob("catalog*")}
        assert after == before, f"a catalog file changed while the writer was held: {before} {after}"
        hd.release()
        out = sync(action="enqueue", files=["a/queued-24-2a.py"])
        assert isinstance(out, dict), out
        assert "a/queued-24-2a.py" in (root / "dirty.queue").read_text(), "enqueue wrote no line"


# =============================================================================================
# task 24.6 AC-12 (L425 (2), q5; red-246): the verb's public hand-off
# =============================================================================================

def test_the_sync_verbs_handoff_acks_and_carries_the_recorded_error(gitproj):
    """AC-12: `rmx_sync(action="flush", handoff=True)` is the Stop hook's `--async` as a declared
    parameter: it dials `flush_queue_async`, answers the ACK (`queued`), not the flush's counts,
    and while a failed async flush is recorded the ack carries it (`sync_errors`, naming memory
    x: the same record `rmx sync --flush-queue --async` prints and exits non-zero on, b2-1).
    The mod's turn reads that field to say it on the status line. HEAD: `handoff` is not a
    declared parameter (`async_handoff` is `**internal`), so the call is a waiting `flush` and
    answers the flush's counts."""
    from refmatrix import verbs
    base, proj, root = gitproj
    memdir, x, d = _setup(base, proj, root, daemon_up=True)
    _enqueue(x, d)
    n0 = len(_async_lines(root))
    v = verbs.VERBS["rmx_sync"]
    try:
        ack = v.run(root, {"action": "flush", "handoff": True})
    except verbs.VerbError as e:        # HEAD: the flag is dropped and the WAITING flush runs
        raise AssertionError(f"expected {{'queued': True, …}}, received the waiting flush's "
                             f"error: {e}") from None
    assert ack.get("queued") is True, f"expected {{'queued': True, …}}, received {ack}"
    assert not ack.get("sync_errors"), f"the first ack already carries an error: {ack}"
    _await_failed_flush(root, n0)
    again = v.run(root, {"action": "flush", "handoff": True})
    errs = again.get("sync_errors")
    assert errs and MEMORY_X.search(" ".join(map(str, errs))), (
        f"the recorded async-flush error is not in the ack: {again}")
