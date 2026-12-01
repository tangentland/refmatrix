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
