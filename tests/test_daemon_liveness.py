"""A busy daemon is not a dead one, and the embedder warms before it is asked.

Both defects showed up on the same store within an hour: `rmx daemon status`
reported cliquet as `stale pid 59049 (socket unreachable)` while a direct RPC
ping answered in 0.1s, and every slow UserPromptSubmit hook in cli.log
(5.2s, 5.3s, 6.0s, 8.8s, 21.8s) was the first `memory recall` after a daemon
restart, paying the ~134MB sentence-transformers load on a user prompt.
"""
from __future__ import annotations

import os
import threading
import time

import pytest

from refmatrix import daemon as dm
from refmatrix import discovery
import shutil
import signal
import socket
import tempfile
from pathlib import Path
from click.testing import CliRunner
from refmatrix import cli as cli_mod
from refmatrix import modelsrv, reranker, scan
from refmatrix.hooks import _claude_hook_block
from refmatrix.store import Store
from refmatrix.subproc import recv_frame, send_frame
from tests.test_hooks_reproducible import _cmds
import rmx_sandbox
import ast
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from refmatrix import search_hooks


def test_ping_retries_before_declaring_a_daemon_dead(tmp_path, monkeypatch):
    """A single 0.5s probe cannot tell dead from busy. The retry is only paid
    on the path about to call a live daemon dead."""
    calls = {"n": 0}
    monkeypatch.setattr(dm, "socket_path", lambda root: tmp_path / "rmxd.sock")
    (tmp_path / "rmxd.sock").touch()

    import socket as sock_mod

    class Boom:
        def __init__(self, *a, **k): calls["n"] += 1
        def __enter__(self): raise OSError("busy")
        def __exit__(self, *a): return False
        def settimeout(self, t): pass

    monkeypatch.setattr(sock_mod, "socket", Boom)
    assert dm.ping(tmp_path, timeout=0.01, retries=2, retry_backoff=0.001) is False
    assert calls["n"] == 3, "one initial attempt plus two retries"


def test_ping_absent_socket_short_circuits(tmp_path, monkeypatch):
    """No socket = nothing to retry against; must not burn the backoff.

    29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): the old `elapsed < 0.2` is replaced by what it
    protected, asserted directly: no connect attempt is made and no backoff is slept."""
    import socket as sock_mod

    monkeypatch.setattr(dm, "socket_path", lambda root: tmp_path / "nope.sock")
    sockets: list = []
    sleeps: list = []
    monkeypatch.setattr(sock_mod, "socket", lambda *a, **k: sockets.append(a) or None)
    monkeypatch.setattr(dm.time, "sleep", lambda s: sleeps.append(s))
    assert dm.ping(tmp_path, timeout=0.5, retries=2, retry_backoff=0.5) is False
    assert sockets == [] and sleeps == [], (
        f"an absent socket was retried: {len(sockets)} connect attempt(s), backoff {sleeps}")


def test_daemon_status_reports_busy_for_a_live_unresponsive_process(tmp_path, monkeypatch):
    """The distinction that matters: reporting a live daemon as dead invites a
    kill, and killing mid-startup is how the damage compounds."""
    monkeypatch.setattr(dm, "ping", lambda root, **kw: False)
    monkeypatch.setattr(dm, "socket_path", lambda root: tmp_path / "rmxd.sock")
    (tmp_path / "rmxd.sock").touch()
    monkeypatch.setattr(discovery, "_read_pid", lambda root: os.getpid())
    # A live pid is not enough: `busy` requires the pid to BE an rmx process
    # (`pid_is_rmx`), so a stale pid file whose number a foreign process has
    # reused reads as absent rather than busy (bsd-plan5-r2 #b-1-r2). Under
    # pytest the command line is `python -m pytest`, which correctly does not
    # match — so the fixture, not the code, was wrong, and this test had been
    # red ever since that guard landed (bug-034).
    monkeypatch.setattr(discovery, "pid_is_rmx", lambda pid: True)
    st = discovery.daemon_status(tmp_path)
    assert st["up"] is False and st["busy"] is True


def test_a_foreign_process_reusing_the_pid_number_is_not_busy(tmp_path, monkeypatch):
    """The other half of the same contract, which nothing asserted: a live pid
    that is NOT rmx must read absent, or a reused pid number keeps a dead
    store looking occupied forever."""
    monkeypatch.setattr(dm, "ping", lambda root, **kw: False)
    monkeypatch.setattr(dm, "socket_path", lambda root: tmp_path / "rmxd.sock")
    (tmp_path / "rmxd.sock").touch()
    monkeypatch.setattr(discovery, "_read_pid", lambda root: os.getpid())
    monkeypatch.setattr(discovery, "pid_is_rmx", lambda pid: False)
    st = discovery.daemon_status(tmp_path)
    assert st["up"] is False and st["busy"] is False


def test_daemon_status_reports_dead_when_the_process_is_gone(tmp_path, monkeypatch):
    monkeypatch.setattr(dm, "ping", lambda root, **kw: False)
    monkeypatch.setattr(dm, "socket_path", lambda root: tmp_path / "rmxd.sock")
    (tmp_path / "rmxd.sock").touch()
    monkeypatch.setattr(discovery, "_read_pid", lambda root: 2 ** 22)  # no such pid
    st = discovery.daemon_status(tmp_path)
    assert st["up"] is False and st["busy"] is False


def test_embedder_warmup_runs_off_the_critical_path(monkeypatch):
    """Warmup must not block startup and must not be able to kill the daemon."""
    d = object.__new__(dm.Daemon)
    d.log_fh = None
    d._log = lambda msg: None
    done = threading.Event()

    def boom():
        done.set()
        raise RuntimeError("model missing")

    d._embedder = boom
    monkeypatch.delenv("RMX_NO_EMBED_WARMUP", raising=False)
    d._start_embedder_warmup()          # must return immediately
    assert done.wait(5), "warmup thread should have run"


def test_embedder_warmup_can_be_disabled(monkeypatch):
    """A memory-constrained host may prefer to hold the model only on demand."""
    d = object.__new__(dm.Daemon)
    d.log_fh = None
    d._log = lambda msg: None
    called = {"n": 0}
    d._embedder = lambda: called.__setitem__("n", called["n"] + 1)
    monkeypatch.setenv("RMX_NO_EMBED_WARMUP", "1")
    d._start_embedder_warmup()
    time.sleep(0.2)
    assert called["n"] == 0


# ---- folded from test_bug015_wedge.py: bug-015: the project daemon wedged three times in an hour (ping alive, 

def test_sigusr1_dumps_every_thread_stack_to_the_daemon_stderr_log():
    base = Path(rmx_sandbox.short_root("rmxw-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    Store(root).init()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    try:
        os.kill(pid, signal.SIGUSR1)
        # launchd routes stderr to daemon.stderr.log; a spawned daemon to rmxd.stderr
        logs = [root / "daemon.stderr.log", root / "rmxd.stderr"]
        deadline = time.monotonic() + 5
        text = ""
        while time.monotonic() < deadline:
            text = "".join(l.read_text() for l in logs if l.exists())
            if "serve_forever" in text:
                break
            time.sleep(0.1)
        assert "Thread 0x" in text and "serve_forever" in text, text[-800:]
        assert dm.ping(root), "the dump must not stop the daemon"
    finally:
        dm.stop_daemon(root); shutil.rmtree(base, ignore_errors=True)


def test_daemon_shared_worker_client_is_bounded(tmp_path, monkeypatch):
    seen = {}

    class _Client:
        def __init__(self, role, *, log=None, timeout=None):
            seen["timeout"] = timeout

        def info(self, *, timeout=None):
            return {"model": "x"}
    monkeypatch.setattr(modelsrv, "shared_enabled", lambda: True)
    monkeypatch.setattr(modelsrv, "shared_available", lambda timeout=0.5: True)
    monkeypatch.setattr(modelsrv, "SharedWorkerClient", _Client)
    d = dm.Daemon(tmp_path / ".refmatrix"); d._log = lambda msg: None
    d._model_client("rerank")
    assert seen["timeout"] == dm.SHARED_OP_TIMEOUT_S and 5.0 <= dm.SHARED_OP_TIMEOUT_S <= 60.0


def test_scan_prompt_bounds_its_reranker(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(reranker, "shared_reranker",
                        lambda log=None, **kw: seen.update(kw) or None)
    root = tmp_path / ".refmatrix"
    s = Store(root); s.init()
    try:
        with s.with_partition("p"):
            c = s.add_concept("wedge")
            s.link("mentions", c, s.upsert_entity(kind="doc", name="a.md", path="a.md"))
        scan.scan_prompt(s, "tell me about wedge", composite=False, rerank_timeout=2.0)
    finally:
        s.close()
    assert seen.get("timeout") == 2.0 and seen.get("probe_timeout") == 1.0, seen


def test_scan_prompt_cli_and_generator_carry_the_timeout(tmp_path, monkeypatch):
    cmd = cli_mod.main.commands["scan-prompt"]
    opt = next(p for p in cmd.params if p.name == "timeout")
    assert opt.default == 5.0
    block = _claude_hook_block(tmp_path / ".refmatrix")
    ups = [c for _, _, c in _cmds(block, "UserPromptSubmit") if "rmx scan-prompt" in c]
    assert ups and all("--timeout 5" in c for c in ups), ups


class _BrokenWorker:
    def __init__(self):
        self.calls = 0

    def call(self, op, req, blob=None):
        self.calls += 1
        raise BrokenPipeError(32, "Broken pipe")

    def close(self, timeout=0.0):
        pass


def test_model_server_drops_a_worker_whose_pipe_broke():
    srv = modelsrv.ModelServer(log=None)
    broken = _BrokenWorker()
    srv._clients["rerank"] = broken
    a, b = socket.socketpair()
    rw = a.makefile("rwb")
    send_frame(rw, {"role": "rerank", "op": "rerank", "query": "q", "docs": ["d"]})
    a.shutdown(socket.SHUT_WR)
    srv._handle(b)
    hdr, _ = recv_frame(rw)
    assert hdr["ok"] is False and "BrokenPipe" in hdr["error"]
    assert "rerank" not in srv._clients, "a worker whose pipe broke must be dropped"
    assert broken.calls == 1


def test_model_server_keeps_the_worker_when_the_client_socket_broke():
    """The `op=info failed: BrokenPipeError` lines were the DAEMON giving up
    (bounded probe) while the worker warmed: the client socket is gone, the
    worker is fine, and dropping it cascaded across the fleet."""
    srv = modelsrv.ModelServer(log=None)

    class _Fine:
        calls = 0

        def call(self, op, req, blob=None):
            self.calls += 1
            return {"ok": True, "model": "x"}, b""

        def close(self, timeout=0.0):
            raise AssertionError("a healthy worker must not be closed")
    fine = _Fine()
    srv._clients["embed"] = fine
    a, b = socket.socketpair()
    rw = a.makefile("rwb")
    send_frame(rw, {"role": "embed", "op": "info"})
    rw.close(); a.close()                       # the client is GONE before the reply
    srv._handle(b)                              # the request is still buffered; the reply hits EPIPE
    assert srv._clients.get("embed") is fine and fine.calls == 1


def test_drop_worker_only_drops_the_worker_that_failed():
    srv = modelsrv.ModelServer(log=None)
    old, new = _BrokenWorker(), _BrokenWorker()
    srv._clients["rerank"] = new
    srv._drop_worker("rerank", BrokenPipeError(), worker=old)   # stale reference
    assert srv._clients.get("rerank") is new
    srv._drop_worker("rerank", BrokenPipeError(), worker=new)
    assert "rerank" not in srv._clients


def test_shared_probe_covers_a_cold_worker():
    assert modelsrv.PROBE_TIMEOUT_S >= 40.0     # measured warm: embed 14.9 s, rerank 33 s


# ---- folded from test_bug115_liveness_under_load.py: bug-115 / bug-116: liveness must not queue behind work, and abandoned work must not run. 

def _daemon(tmp_path) -> dm.Daemon:
    root = tmp_path / ".refmatrix"
    root.mkdir()
    d = dm.Daemon(root)
    d._log = lambda m: None
    return d


def _dispatch_async(d, req: dict, cli_pool, bg_pool):
    """Send `req` through the real `_handle` on its own thread; return (thread, box)."""
    a, b = socket.socketpair()
    a.sendall((json.dumps(req) + "\n").encode())
    box: dict = {}

    def run():
        d._handle(b, cli_pool, bg_pool)
        b.close()
        try:
            a.settimeout(5)
            box["resp"] = json.loads(a.recv(65536).decode().strip() or "null")
        except Exception as e:  # noqa: BLE001 — the test reads box
            box["err"] = e
        a.close()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t, box


def test_ping_answers_while_every_cli_worker_is_busy(tmp_path):
    """The hub decides wedged-vs-busy by ping. A ping that waits for a cli worker reads a
    BUSY daemon as dead, which is the 00:13:18 restart."""
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    gate = threading.Event()
    cli.submit(gate.wait, 10)                 # the one cli worker is occupied
    try:
        t, box = _dispatch_async(d, {"op": "ping", "args": {}}, cli, bg)
        t.join(1.0)
        assert not t.is_alive(), "ping waited behind a busy cli worker"
        assert box.get("resp", {}).get("ok") is True, box
    finally:
        gate.set()
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


def test_heartbeat_stays_fresh_while_a_deep_queue_is_draining(tmp_path, monkeypatch):
    """A pool that completes work every 0.1 s is alive. At HEAD the heartbeat's no-op joins
    the BACK of the queue, so a queue deeper than the stale window reads as a wedge even
    though work is finishing the whole time."""
    monkeypatch.setenv("RMX_HEARTBEAT_S", "0.05")
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    d._cli_pool = cli

    import refmatrix.daemon as dmod
    calls = {"n": 0}

    def slow_read(dd, args):
        calls["n"] += 1
        time.sleep(0.1)
        return {"ok": 1}

    monkeypatch.setitem(dmod.OPS, "bug115_slow_read", slow_read)
    monkeypatch.setattr(dmod, "CLI_OPS", dmod.CLI_OPS | {"bug115_slow_read"})
    threads = [_dispatch_async(d, {"op": "bug115_slow_read", "args": {}}, cli, bg)[0]
               for _ in range(30)]           # ~3 s of queued work on one worker
    time.sleep(0.15)
    d._start_heartbeat()
    try:
        worst = 0.0
        t_end = time.monotonic() + 1.5
        while time.monotonic() < t_end:
            worst = max(worst, dm.heartbeat_age(d.root))
            time.sleep(0.05)
        assert calls["n"] >= 5, "control: the pool must be completing work"
        assert worst < 0.6, f"heartbeat went {worst:.2f}s stale while work was completing"
    finally:
        d._stop_heartbeat()
        for t in threads:
            t.join(10)
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


def test_a_request_whose_deadline_passed_in_the_queue_never_runs(tmp_path, monkeypatch):
    """bug-116: a hook that gave up after `--timeout 5` left its request queued; the daemon
    then spent a worker on an answer nobody would read."""
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    ran = []
    import refmatrix.daemon as dmod
    monkeypatch.setitem(dmod.OPS, "bug116_read", lambda dd, a: ran.append(1) or {"x": 1})
    monkeypatch.setattr(dmod, "CLI_OPS", dmod.CLI_OPS | {"bug116_read"})
    gate = threading.Event()
    cli.submit(gate.wait, 10)
    try:
        t, box = _dispatch_async(d, {"op": "bug116_read", "args": {}, "deadline_s": 0.2},
                                 cli, bg)
        time.sleep(0.5)                       # the caller's deadline has passed
        gate.set()
        t.join(3)
        time.sleep(0.2)
        assert ran == [], "the daemon ran a request after its caller's deadline"
        resp = box.get("resp") or {}
        assert resp.get("ok") is False and "deadline" in resp.get("error", ""), box
    finally:
        gate.set()
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


def test_a_request_inside_its_deadline_still_runs(tmp_path, monkeypatch):
    """Control for the test above: the deadline only drops LATE work."""
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    import refmatrix.daemon as dmod
    monkeypatch.setitem(dmod.OPS, "bug116_read", lambda dd, a: {"x": 1})
    monkeypatch.setattr(dmod, "CLI_OPS", dmod.CLI_OPS | {"bug116_read"})
    try:
        t, box = _dispatch_async(d, {"op": "bug116_read", "args": {}, "deadline_s": 5},
                                 cli, bg)
        t.join(3)
        assert box.get("resp") == {"ok": True, "result": {"x": 1}}, box
    finally:
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


def test_a_write_past_its_deadline_still_runs(tmp_path, monkeypatch):
    """The safety half of bug-116: a client that timed out on a WRITE has not withdrawn it
    (`focus summarize --promote` says "the daemon may still complete it"). Only reads drop."""
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    ran = []
    import refmatrix.daemon as dmod
    monkeypatch.setitem(dmod.OPS, "bug116_write", lambda dd, a: ran.append(1) or {"w": 1})
    gate = threading.Event()
    bg.submit(gate.wait, 10)
    try:
        t, box = _dispatch_async(d, {"op": "bug116_write", "args": {}, "deadline_s": 0.2},
                                 cli, bg)
        time.sleep(0.5)
        gate.set()
        t.join(3)
        assert ran == [1], "a write was dropped at its caller's deadline"
        assert box.get("resp") == {"ok": True, "result": {"w": 1}}, box
    finally:
        gate.set()
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


def _silent_server(path: Path):
    """Accepts, reads the request, never answers. Counts connections."""
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(str(path))
    srv.listen(8)
    seen = {"conns": 0, "reqs": []}
    held = []

    def loop():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            seen["conns"] += 1
            try:
                c.settimeout(2)
                seen["reqs"].append(json.loads(c.recv(65536).decode().splitlines()[0]))
            except Exception:  # noqa: BLE001
                pass
            held.append(c)

    threading.Thread(target=loop, daemon=True).start()
    return srv, seen


def test_call_does_not_resend_a_request_the_daemon_already_has(monkeypatch):
    """A socket timeout means the daemon RECEIVED the request and is still working (or
    queued). Re-sending it doubles the work and triples the caller's wait."""
    base = Path(rmx_sandbox.short_root("b115-"))
    sock = base / "s.sock"
    monkeypatch.setattr(dm, "socket_path", lambda root: sock)
    srv, seen = _silent_server(sock)
    try:
        t0 = time.monotonic()
        with pytest.raises((socket.timeout, TimeoutError)):
            dm.call(base, "stats", {}, timeout=0.3, retries=2)
        took = time.monotonic() - t0
        assert seen["conns"] == 1, f"request sent {seen['conns']} times"
        assert took < 0.6, f"a 0.3 s timeout took {took:.2f}s"
    finally:
        srv.close()


def test_call_tells_the_daemon_how_long_it_will_wait(monkeypatch):
    base = Path(rmx_sandbox.short_root("b116-"))
    sock = base / "s.sock"
    monkeypatch.setattr(dm, "socket_path", lambda root: sock)
    srv, seen = _silent_server(sock)
    try:
        with pytest.raises((socket.timeout, TimeoutError)):
            dm.call(base, "stats", {}, timeout=0.3, retries=0)
        time.sleep(0.1)
        assert seen["reqs"] and seen["reqs"][0].get("deadline_s") == pytest.approx(0.3), seen
    finally:
        srv.close()


def test_grep_tool_teach_hook_stands_down_while_learning_is_off(tmp_path):
    """The user, 2026-10-15: the grep->graph loop is off until plan 16's passive shim
    exists. The rewrite already honours `learn.off`; the Grep-tool teach hook spawned
    `rmx grep` regardless."""
    script = search_hooks.render_scripts()[search_hooks.TEACH_NAME]
    hook = tmp_path / "teach.sh"
    hook.write_text(script)
    hook.chmod(0o755)
    home = tmp_path / "home"
    (home / ".refmatrix").mkdir(parents=True)
    (home / ".refmatrix" / "learn.off").touch()
    proj = tmp_path / "proj"
    (proj / ".refmatrix").mkdir(parents=True)
    calls = tmp_path / "calls"
    fake = tmp_path / "bin" / "rmx"
    fake.parent.mkdir()
    fake.write_text(f"#!/bin/sh\necho \"$@\" >> {calls}\n")
    fake.chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{fake.parent}:/usr/bin:/bin",
           "RMXGREP_RMX": str(fake)}
    payload = json.dumps({"tool_input": {"pattern": "foo", "path": str(proj)},
                          "cwd": str(proj)})
    r = subprocess.run([str(hook)], input=payload, text=True, env=env,
                       capture_output=True, timeout=10)
    assert r.returncode == 0, r.stderr
    time.sleep(0.5)                            # the spawn is detached
    assert not calls.exists(), f"teach hook ran rmx with learning off: {calls.read_text()}"
    # Control: without the marker the hook does spawn.
    (home / ".refmatrix" / "learn.off").unlink()
    subprocess.run([str(hook)], input=payload, text=True, env=env,
                   capture_output=True, timeout=10)
    time.sleep(0.5)
    assert calls.exists(), "control: the hook must spawn when learning is on"


@pytest.mark.parametrize("op", ["partition_add", "partition_rename"])
def test_a_cli_pool_write_past_its_deadline_still_runs(tmp_path, monkeypatch, op):
    """ch-bsd 23/17 r7: two WRITES live on the cli pool; the deadline drop must skip them."""
    d = _daemon(tmp_path)
    cli = ThreadPoolExecutor(max_workers=1)
    bg = ThreadPoolExecutor(max_workers=1)
    ran = []
    import refmatrix.daemon as dmod
    monkeypatch.setitem(dmod.OPS, op, lambda dd, a: ran.append(1) or {"w": 1})
    gate = threading.Event()
    cli.submit(gate.wait, 10)
    try:
        t, box = _dispatch_async(d, {"op": op, "args": {}, "deadline_s": 0.2}, cli, bg)
        time.sleep(0.5)
        gate.set()
        t.join(3)
        assert ran == [1], f"{op} was dropped at its caller's deadline"
        assert box.get("resp") == {"ok": True, "result": {"w": 1}}, box
    finally:
        gate.set()
        cli.shutdown(wait=True)
        bg.shutdown(wait=True)


# ---- bug-634: cli-pool reads never wait on the writer with no bound ----------------------------

from tests.timing import HANG_GUARD_S  # noqa: E402


def _held_writer_store() -> Path:
    """The sandbox store, with one doc, so `stats` has rows to count."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    st = Store(root)
    st.init()
    st.link("mentions", st.add_concept("bug634_probe"),
            st.upsert_entity(kind="doc", name="bug634_doc.md"))
    st.close()
    return root


def _timed_call(root: Path, op: str, args: dict, timeout: float) -> dict:
    t0 = time.monotonic()
    try:
        resp = dm.call(root, op, args, timeout=timeout, retries=0)
    except Exception as exc:  # the unbounded wait this test exists to catch
        resp = {"ok": False, "error": f"no reply: {exc!r}"}
    return {"op": op, "resp": resp, "s": time.monotonic() - t0}


def test_stats_and_partition_list_answer_beside_a_held_writer_and_ping_survives():
    """bug-634 (2026-12-08): `stats` (the hub's, `include_stale`) and `partition_list` waited on
    the writer lock with no bound; behind a 5-minute `sync_since` on the live dev store they
    filled the dispatcher pool ("20 of 20 workers still running"), ping went unanswered and the
    hub watchdog killed the daemon. On a real daemon with its writer held and pools of 2 cli,
    2 bg and 8 dispatcher workers, 14 such calls (more than both pools hold) each answer inside
    their 8 s deadline from the read snapshot, saying `busy`; ping answers while they are in
    flight; once the writer is free the next `stats` is whole. The read bound is the
    test-sized knob (0.2 s); the real default is the next test's. Ping is asked as the
    watchdog asks it (`WATCHDOG_PING_TIMEOUT_S`)."""
    from refmatrix import hub as hub_mod
    from tests.held_writer import HeldWriterDaemon
    root = _held_writer_store()
    stats_args = {"include_stale": True}
    with HeldWriterDaemon(root, flush_s=3600, RMX_DAEMON_CLI_WORKERS=2,
                          RMX_DAEMON_BG_WORKERS=2, RMX_DAEMON_READ_WRITER_WAIT_S=0.2) as hd:
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        before = dm.call(root, "stats", stats_args, timeout=60, retries=0)
        assert before.get("ok") and "busy" not in before["result"], before
        hd.hold()
        try:
            calls = [("stats", stats_args), ("partition_list", {})] * 7
            with ThreadPoolExecutor(max_workers=len(calls) + 1) as ex:
                futs = [ex.submit(_timed_call, root, op, a, 8.0) for op, a in calls]
                time.sleep(0.2)               # the flood is in the daemon's pools
                ping = ex.submit(dm.ping, root, timeout=hub_mod.WATCHDOG_PING_TIMEOUT_S)
                got = [f.result(timeout=HANG_GUARD_S) for f in futs]
                pinged = ping.result(timeout=HANG_GUARD_S)
            assert hd.is_held(), "fixture: the hold ended before the replies"
        finally:
            hd.release()
        after = dm.call(root, "stats", stats_args, timeout=60, retries=0)
    bad = [g for g in got if not g["resp"].get("ok")]
    assert not bad, f"{len(bad)} of {len(got)} reads did not answer beside the held writer: {bad}"
    assert all("busy" in g["resp"]["result"] for g in got), got
    assert pinged, "ping went unanswered while the reads were in flight"
    for g in got:
        res = g["resp"]["result"]
        if g["op"] == "stats":
            assert isinstance(res.get("stale_files"), list) and res.get("entities"), res
        else:
            assert res["daemon_partition"] in [r["name"] for r in res["rows"]], res
    assert after.get("ok") and "busy" not in after["result"], after
    assert after["result"]["entities"] == before["result"]["entities"], (after, before)
    assert isinstance(after["result"].get("stale_files"), list), after


def test_a_read_waits_for_the_writer_at_most_its_default_bound_or_half_its_deadline():
    """bug-634, the real default: `READ_WRITER_WAIT_S` is 2 s, so a `stats` call with a 10 s
    deadline beside a held writer answers `busy` from the snapshot after about 2 s; a call with
    a 1 s deadline waits half of it (`_read_writer_wait_s`), leaving the rest for the snapshot
    read, and still answers. The one test that sits out the default bound (rule 6)."""
    from tests.held_writer import HeldWriterDaemon
    assert dm.READ_WRITER_WAIT_S == 2.0
    root = _held_writer_store()
    with HeldWriterDaemon(root, flush_s=3600) as hd:
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        hd.hold()
        try:
            long = _timed_call(root, "stats", {"include_stale": True}, 10.0)
            short = _timed_call(root, "stats", {"include_stale": True}, 1.0)
            assert hd.is_held(), "fixture: the hold ended before the replies"
        finally:
            hd.release()
    assert long["resp"].get("ok"), long
    assert "past 2s" in long["resp"]["result"]["busy"], long
    assert 1.8 <= long["s"] < 6.0, long
    assert short["resp"].get("ok"), short
    import re
    waited = float(re.search(r"past ([0-9.]+)s", short["resp"]["result"]["busy"]).group(1))
    assert 0.3 <= waited <= 0.5, short
    assert short["s"] < 1.0, short


# The cli-pool ops that may wait on the writer with no bound, each with its reason (bug-634's
# census). Every other cli-pool op reaches the writer only through a bounded wait.
_UNBOUNDED_WRITER_OK = {
    "partition_add": "a write (CLI_WRITE_OPS): it waits for the writer by contract (bug-116)",
    "partition_rename": "a write (CLI_WRITE_OPS): it waits for the writer by contract (bug-116)",
    "stop": "a write (CLI_WRITE_OPS): the stop path bounds its own drain",
    "snapshot": "it CHECKPOINTs the writer to copy it; a snapshot cannot answer for itself",
}
# bug-633 (open): `_read_with_fallback`'s writer branch (the snapshot lacks the partition, or
# none is open) waits on the writer with no bound. bsd-634 B3's census named these 13 cli-pool
# ops on it at f44fe83c (`snapshot_read`, the in-process verb read, among them). Each must still
# be named by the guard: bug-633's fix removes its rows here, and a 14th op fails the guard.
_BUG_633_OPS = ("context", "describe", "graph_recall", "memory_get", "memory_index_graph",
                "memory_iter", "memory_recall", "memory_recent", "memory_score", "memory_search",
                "snapshot_read", "subject_leaves", "subject_list")
_UNBOUNDED_WRITER_OK.update({
    op: "bug-633 (open): `_read_with_fallback`'s default writer branch has no wait bound"
    for op in _BUG_633_OPS})


# Helpers the census models at their call sites instead of walking into: their bodies hold the
# lock for their callers, so whether a call waits with a bound is read from its arguments.
_MODELLED_WAITS = {"_daemon_bind", "_read_with_fallback"}


def _assigned(fn) -> dict:
    """{name: [value, ...]} for every binding of a plain name in `fn` (None for a binding
    whose value cannot be read: a tuple target, `+=`, a loop or `with ... as` target)."""
    out: dict = {}
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                for nm in ast.walk(t):
                    if isinstance(nm, ast.Name):
                        out.setdefault(nm.id, []).append(
                            n.value if isinstance(t, ast.Name) else None)
        elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and isinstance(n.target, ast.Name):
            out.setdefault(n.target.id, []).append(n.value)
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
            out.setdefault(n.target.id, []).append(None)
        elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
            for nm in ast.walk(n.target):
                if isinstance(nm, ast.Name):
                    out.setdefault(nm.id, []).append(None)
        elif isinstance(n, (ast.With, ast.AsyncWith)):
            for item in n.items:
                for nm in ast.walk(item.optional_vars) if item.optional_vars else ():
                    if isinstance(nm, ast.Name):
                        out.setdefault(nm.id, []).append(None)
    return out


def _is_bound(expr, assigned: dict) -> bool:
    """A writer wait that bounds: a number, a `_read_writer_wait_s()` call, or a name every
    binding of which in the function is one of those. None, a parameter, `args.get(...)` or an
    expression that may be None does not (bsd-634 B3)."""
    if isinstance(expr, ast.Constant):
        return isinstance(expr.value, (int, float)) and not isinstance(expr.value, bool)
    if isinstance(expr, ast.Call):
        return ast.unparse(expr.func) == "_read_writer_wait_s"
    if isinstance(expr, ast.Name):
        vals = assigned.get(expr.id)
        return bool(vals) and all(v is not None and _is_bound(v, {}) for v in vals)
    return False


def _unbounded_writer_waits(tree, handlers: dict) -> list:
    """Each wait on the writer with no bound reachable from `handlers` ({op: handler name})
    in `tree`: a `_daemon_bind(...)` whose `wait_s` is missing or not a bound; a
    `_read_with_fallback(...)` that may reach the writer (no `writer=False`) with no bounded
    `writer_wait_s` (its default branch is None, bug-633); and `_store_lock`, by attribute or
    by name (`getattr`), not handed to `_BoundedLock(...)`. Reach: every module function and
    every `d.`/`self.` `Daemon` method an op names, called or not (an alias such as
    `f = d._snapshot_catalog` reaches it too), except the two helpers modelled above.
    bsd-634 B3 (2026-12-08): f44fe83c's walker passed any non-constant `wait_s`, walked
    calls only, and was given `CLI_OPS` alone."""
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    meths = {m.name: m for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "Daemon"
             for m in c.body if isinstance(m, ast.FunctionDef)}
    out: list = []

    def walk(fn, seen, op):
        if id(fn) in seen:
            return
        seen.add(id(fn))
        handed = {id(x) for c in ast.walk(fn) if isinstance(c, ast.Call)
                  and ast.unparse(c.func) == "_BoundedLock" for a in c.args for x in ast.walk(a)}
        assigned = _assigned(fn)
        for c in ast.walk(fn):
            if id(c) in handed:
                continue
            if isinstance(c, ast.Attribute) and c.attr == "_store_lock":
                out.append(f"{op}: {fn.name}:{c.lineno} takes _store_lock with no bound")
            elif isinstance(c, ast.Constant) and c.value == "_store_lock":
                out.append(f"{op}: {fn.name}:{c.lineno} takes _store_lock by name with no bound")
            elif (isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                  and c.func.id == "_daemon_bind"):
                w = next((k.value for k in c.keywords if k.arg == "wait_s"), None)
                if w is None or not _is_bound(w, assigned):
                    out.append(f"{op}: {fn.name}:{c.lineno} _daemon_bind with no bounded wait_s")
            elif (isinstance(c, ast.Call) and isinstance(c.func, ast.Name)
                  and c.func.id == "_read_with_fallback"):
                kw = {k.arg: k.value for k in c.keywords}
                writer = kw.get("writer")
                if isinstance(writer, ast.Constant) and writer.value is False:
                    continue
                w = kw.get("writer_wait_s")
                if w is None or not _is_bound(w, assigned):
                    out.append(f"{op}: {fn.name}:{c.lineno} _read_with_fallback may reach the "
                               f"writer with no bounded writer_wait_s")
            elif isinstance(c, ast.Name) and c.id in funcs and c.id not in _MODELLED_WAITS:
                walk(funcs[c.id], seen, op)
            elif (isinstance(c, ast.Attribute) and isinstance(c.value, ast.Name)
                  and c.value.id in ("d", "self") and c.attr in meths):
                walk(meths[c.attr], seen, op)

    for op, name in sorted(handlers.items()):
        walk(funcs[name], set(), op)
    return out


def test_no_cli_pool_read_waits_on_the_writer_with_no_bound():
    """bug-634's class guard: a cli-pool op outside `_UNBOUNDED_WRITER_OK` reaches the writer
    only through a bounded wait (`_bounded_read`, `_daemon_bind(wait_s=...)`, `_BoundedLock`).
    The planted op below takes the writer as `stats` did before the fix, and must be named."""
    planted = ast.parse(
        "class Daemon:\n"
        "    def _locked(self):\n"
        "        with self._store_lock:\n"
        "            pass\n"
        "def _op_planted(d, args):\n"
        "    with _daemon_bind(d, args.get('partition')):\n"
        "        return d._st().stats()\n"
        "def _op_planted_method(d, args):\n"
        "    d._locked()\n"
        "def _op_planted_ok(d, args):\n"
        "    with _daemon_bind(d, wait_s=_read_writer_wait_s()):\n"
        "        return _BoundedLock(d._store_lock)\n")
    hits = _unbounded_writer_waits(planted, {"p": "_op_planted", "m": "_op_planted_method",
                                             "ok": "_op_planted_ok"})
    assert [h.split(":")[0] for h in hits] == ["m", "p"], hits
    assert (set(_UNBOUNDED_WRITER_OK) - {"snapshot"} - set(_BUG_633_OPS)
            == set(dm.CLI_WRITE_OPS))
    tree = ast.parse(Path(dm.__file__).read_text())
    # bsd-634 B3: `_dispatch` runs `INPROC_OPS` on the cli pool too (`is_cli`), so the census
    # walks both (0910-B1's lesson in the sibling census: `snapshot_read` went unseen).
    pool = set(dm.CLI_OPS) | set(dm.INPROC_OPS)
    assert "snapshot_read" in pool and set(_UNBOUNDED_WRITER_OK) <= pool

    def handler(op: str) -> str:
        return (dm.OPS.get(op) or dm.INPROC_OPS[op]).__name__

    handlers = {op: handler(op) for op in pool - set(_UNBOUNDED_WRITER_OK)}
    assert "stats" in handlers and "partition_list" in handlers
    found = _unbounded_writer_waits(tree, handlers)
    assert not found, "a cli-pool read waits on the writer with no bound:\n" + "\n".join(found)
    stale = [op for op in _BUG_633_OPS if not _unbounded_writer_waits(tree, {op: handler(op)})]
    assert not stale, (f"allow-listed as bug-633 but the guard names no unbounded wait: {stale}; "
                       "if bug-633's fix bounded them, remove them from _BUG_633_OPS")


# bsd-634 B3's plants: an op that waits on the writer with no bound, in each form the guard at
# f44fe83c passed (bsd-634 `#b3`, `q4_census.py`), and the bounded forms it must keep passing.
# Each is appended to the real daemon.py, so helpers and `Daemon` methods resolve as they do
# for a real op.
_WAIT_FORMS = {
    "read_with_fallback_default_writer":
        (True, "def _op_x(d, args):\n"
               "    return _read_with_fallback(d, None, lambda s: 1, private=True)\n"),
    "bind_wait_from_a_variable":
        (True, "def _op_x(d, args):\n"
               "    w = args.get('wait')\n"
               "    with _daemon_bind(d, wait_s=w):\n"
               "        pass\n"),
    "bind_wait_none_in_an_expression":
        (True, "def _op_x(d, args):\n"
               "    with _daemon_bind(d, wait_s=None if args else 1):\n"
               "        pass\n"),
    "store_lock_by_getattr":
        (True, "def _op_x(d, args):\n"
               "    with getattr(d, '_store_lock'):\n"
               "        pass\n"),
    "bound_method_alias":
        (True, "def _op_x(d, args):\n"
               "    f = d._snapshot_catalog\n"
               "    return f()\n"),
    "bounded_read":
        (False, "def _op_x(d, args):\n"
                "    return _bounded_read(d, None, lambda s: 1, op='x')\n"),
    "read_with_fallback_writer_false":
        (False, "def _op_x(d, args):\n"
                "    return _read_with_fallback(d, None, lambda s: 1, private=True, "
                "writer=False)\n"),
    "read_with_fallback_wait_zero":
        (False, "def _op_x(d, args):\n"
                "    return _read_with_fallback(d, None, lambda s: 1, writer_wait_s=0)\n"),
    "bind_wait_from_read_writer_wait_s":
        (False, "def _op_x(d, args):\n"
                "    w = _read_writer_wait_s()\n"
                "    with _daemon_bind(d, wait_s=w):\n"
                "        pass\n"),
    "bounded_lock":
        (False, "def _op_x(d, args):\n"
                "    with _BoundedLock(d._store_lock):\n"
                "        pass\n"),
}


@pytest.mark.parametrize("form", sorted(_WAIT_FORMS))
def test_the_writer_wait_guard_names_every_unbounded_form(form):
    """bsd-634 B3 (2026-12-08): the class guard must fail for each way an op can wait on the
    writer with no bound, not only the two it planted. At f44fe83c it named none of the five
    unbounded forms below; the bounded forms must stay unnamed, so a guard that names
    everything cannot pass either."""
    unbounded, code = _WAIT_FORMS[form]
    tree = ast.parse(Path(dm.__file__).read_text())
    tree.body.extend(ast.parse(code).body)
    hits = _unbounded_writer_waits(tree, {"x": "_op_x"})
    if unbounded:
        assert hits, f"the guard does not name the unbounded form {form!r}:\n{code}"
    else:
        assert not hits, f"the guard names the bounded form {form!r}: {hits}"


def _raw_request(root: Path, req: dict, timeout: float) -> dict:
    """One request on the daemon socket carrying exactly `req`: with no `deadline_s` it is what
    a caller that sends none looks like to `_dispatch` (`dm.call` always sends one)."""
    t0 = time.monotonic()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(str(dm.socket_path(root)))
        s.sendall(json.dumps(req).encode() + b"\n")
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    return {"resp": json.loads(buf), "s": time.monotonic() - t0}


def test_an_op_with_no_deadline_after_a_deadline_op_on_the_worker_sees_no_deadline():
    """bug-704 (bsd-634 M2, probe P3's shape), a pin: the dispatcher sets the op deadline
    thread-local (`_OP_DEADLINE.expires`) for an op whose caller sent `deadline_s`, and clears
    it in a `finally`. On ONE cli worker with the writer held, a `stats` with a 0.4 s deadline
    waits half of it (0.2 s); the next `stats`, sent with no deadline on the same worker, must
    wait the whole read bound (the test-sized knob, 1 s), not the expired deadline left behind
    (which reads as a 0 s wait). The same after a deadline op that raises (an unknown partition
    beside a busy writer is `ok: false`). Passes at f44fe83c; with the `finally`'s reset deleted
    the no-deadline op waits half of what the earlier op's deadline had left (0.0746 s on the
    mutant's lane run, `red-634-mut704`), or 0 once it has passed."""
    import re
    from tests.held_writer import HeldWriterDaemon
    root = _held_writer_store()

    def waited(x: dict) -> float:
        busy = (x["resp"].get("result") or {}).get("busy") or ""
        m = re.search(r"past ([0-9.]+)s", busy)
        assert x["resp"].get("ok") and m, x
        return float(m.group(1))

    with HeldWriterDaemon(root, flush_s=3600, RMX_DAEMON_CLI_WORKERS=1,
                          RMX_DAEMON_READ_WRITER_WAIT_S=1.0) as hd:
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        hd.hold()
        try:
            a = _raw_request(root, {"op": "stats", "args": {}, "deadline_s": 0.4}, 8.0)
            b = _raw_request(root, {"op": "stats", "args": {}}, 8.0)
            c = _raw_request(root, {"op": "stats", "args": {"partition": "no-such-part"},
                                    "deadline_s": 0.4}, 8.0)
            e = _raw_request(root, {"op": "stats", "args": {}}, 8.0)
            assert hd.is_held(), "fixture: the hold ended before the replies"
        finally:
            hd.release()
    assert 0.1 <= waited(a) <= 0.25, a
    assert not c["resp"].get("ok"), f"fixture: the deadline op did not raise: {c}"
    assert waited(b) == pytest.approx(1.0), f"the deadline carried to the next op: {b}"
    assert waited(e) == pytest.approx(1.0), f"the deadline carried past a raise: {e}"
