"""Phase 3: hub watchdog + control-socket RPC + global store + discovery."""
from __future__ import annotations

import shutil
import tempfile
import threading
import time
from pathlib import Path

import pytest

from refmatrix import discovery, hub
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
import os
from types import SimpleNamespace


@pytest.fixture
def short_home(monkeypatch):
    """A short RMX_HOME under /tmp — AF_UNIX socket paths cap at ~104 chars,
    and pytest's tmp_path is too deep for `<home>/hub.sock` to bind."""
    d = rmx_sandbox.short_root("rh")
    monkeypatch.setenv("RMX_HOME", d)
    yield Path(d)
    shutil.rmtree(d, ignore_errors=True)


def test_watchdog_restarts_down_daemon_when_auto(monkeypatch, tmp_path):
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(hub.daemon_mod, "ping", lambda r, timeout=0.5: False)
    restarts = []
    wd = hub.Watchdog()
    monkeypatch.setattr(wd, "_restart", lambda r, **kw: (restarts.append(r) or True))
    # The no-process branch kicks on the SECOND consecutive tick: a relaunch
    # in progress reads as "no process" while its pid file still names the
    # SIGTERMed pid, and the hub kicked five of those inside launchd's
    # ThrottleInterval (plan-4 r3 #s-3). This test ticked once and had been
    # red since that change landed (bug-034).
    wd.tick()
    assert restarts == [], "first no-process tick arms the counter, never kicks"
    wd.tick()
    assert restarts == [root]
    h = wd.health()[str(root.resolve())]
    assert h["restart_count"] == 1
    assert h["history"][-1]["up"] is False and h["history"][-1]["restarted"]


def test_watchdog_manual_policy_observes_only(monkeypatch, tmp_path):
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(hub.daemon_mod, "ping", lambda r, timeout=0.5: False)
    wd = hub.Watchdog()
    wd.set_policy(root, "manual")
    called = []
    monkeypatch.setattr(wd, "_restart", lambda r, **kw: called.append(r))
    wd.tick()
    assert called == []  # manual = no restart
    assert wd.health()[str(root.resolve())]["restart_count"] == 0


def test_watchdog_up_daemon_no_restart(monkeypatch, tmp_path):
    root = tmp_path / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(hub.daemon_mod, "ping", lambda r, timeout=0.5: True)
    wd = hub.Watchdog()
    called = []
    monkeypatch.setattr(wd, "_restart", lambda r, **kw: called.append(r))
    wd.tick()
    assert called == []
    assert wd.health()[str(root.resolve())]["history"][-1]["up"] is True


def test_control_socket_rpc_roundtrip(monkeypatch, short_home):
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    h = hub.Hub(port=0)
    th = threading.Thread(target=h.serve_sock, daemon=True)
    th.start()
    # wait for sock
    for _ in range(50):
        if hub.hub_sock_path().exists():
            break
        time.sleep(0.05)
    try:
        assert hub.rpc("ping")["ok"] is True
        info = hub.rpc("hub_info")
        assert info["ok"] and info["result"]["home"] == str(short_home)
        # projects with empty discovery
        proj = hub.rpc("projects")
        assert proj["ok"] and proj["result"]["projects"] == []
        # unknown op
        bad = hub.rpc("nope")
        assert bad["ok"] is False
    finally:
        h._stop.set()
        th.join(timeout=3)


def test_set_watchdog_via_rpc(monkeypatch, short_home):
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    h = hub.Hub(port=0)
    th = threading.Thread(target=h.serve_sock, daemon=True)
    th.start()
    for _ in range(50):
        if hub.hub_sock_path().exists():
            break
        time.sleep(0.05)
    try:
        r = hub.rpc("set_watchdog", {"root": "/x/.refmatrix", "policy": "manual"})
        assert r["ok"] and r["result"]["policy"] == "manual"
        assert h.watchdog.get_policy(Path("/x/.refmatrix")) == "manual"
    finally:
        h._stop.set()
        th.join(timeout=3)


def test_ensure_global_daemon(short_home):
    """Global store gets its OWN daemon; writes route through it (not a direct
    Store open) per the store-calls-via-daemon rule."""
    from refmatrix import daemon as daemon_mod
    assert hub.ensure_global_daemon() is True
    try:
        assert hub.global_store_root().is_dir()
        add = hub.global_call("memory_add", {
            "name": "behave", "content": "be terse", "mtype": "feedback",
            "tags": ["tone"]})
        assert add["ok"] and add["result"]["id"] > 0
    finally:
        daemon_mod.stop_daemon(hub.global_store_root())


def test_global_store_is_the_home_dir(monkeypatch, tmp_path):
    """The hub home (~/.refmatrix) IS the user-level global store — discovered,
    named "global" (not by its parent dir), and always present."""
    home = tmp_path / ".refmatrix"
    home.mkdir()
    monkeypatch.setenv("RMX_HOME", str(home))
    assert discovery.is_global_root(home) is True
    assert discovery.store_name(home) == "global"
    proj = tmp_path / "proj" / ".refmatrix"; proj.mkdir(parents=True)
    assert discovery.is_global_root(proj) is False
    # global is always discovered, alongside any registered project
    discovery.register_root(proj)
    roots = {str(r) for r in discovery.discover_roots()}
    assert str(home.resolve()) in roots   # the global/home store
    assert str(proj.resolve()) in roots


def test_registry_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setenv("RMX_HOME", str(tmp_path / "home"))
    r = tmp_path / "p" / ".refmatrix"
    r.mkdir(parents=True)
    discovery.register_root(r)
    assert str(r.resolve()) in discovery.load_registry()
    discovery.unregister_root(r)
    assert str(r.resolve()) not in discovery.load_registry()


# ---- port-orphan reap + start preflight (the 7777-wedge fixes) ----


def test_pid_on_port_parses_lsof(monkeypatch):
    import subprocess
    class R:
        stdout = "12345\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    assert hub._pid_on_port(7777) == 12345


def test_pid_on_port_none_when_free(monkeypatch):
    import subprocess
    class R:
        stdout = ""
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    assert hub._pid_on_port(7777) is None


def test_stop_hub_reaps_port_orphan(short_home, monkeypatch):
    """A zombie hub whose control socket is dead (is_running False) but whose
    uvicorn still holds the port must be killed by port. On `short_home`:
    `stop_hub` releases hub.pid, and without it this test removed the LIVE
    hub's pid file (bug-129)."""
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "hub_pid", lambda: None)
    # Orphan present on first probe, gone after the SIGTERM.
    seen = {"n": 0}
    def fake_pid_on_port(port):
        seen["n"] += 1
        return 99999 if seen["n"] == 1 else None
    monkeypatch.setattr(hub, "_pid_on_port", fake_pid_on_port)
    killed = []
    monkeypatch.setattr(hub.os, "kill", lambda pid, sig: killed.append((pid, sig)))
    assert hub.stop_hub() is True
    assert killed and killed[0][0] == 99999  # SIGTERM'd the orphan


def test_stop_hub_clean_when_nothing_running(short_home, monkeypatch):
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "hub_pid", lambda: None)
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    assert hub.stop_hub() is True


# ---- folded from test_bug129_hub_pidfile.py: bug-129: the live hub ran with no `~/.refmatrix/hub.pid`. 

@pytest.fixture
def short_home_bug129_hub_pidfile(monkeypatch):
    d = rmx_sandbox.short_root("rh")
    monkeypatch.setenv("RMX_HOME", d)
    yield Path(d)
    shutil.rmtree(d, ignore_errors=True)


def _stop_with_successor(monkeypatch, *, successor_pid: int) -> None:
    """Run stop_hub while a successor hub writes its pid between the old
    hub's exit and the successor binding its control socket."""
    calls = {"n": 0}

    def is_running():
        calls["n"] += 1
        if calls["n"] == 1:
            return True  # the old hub answers; stop_hub sends `stop`
        # Old hub gone; launchd's successor has written its pid (once) but
        # not yet bound hub.sock, so nothing answers ping.
        if calls["n"] == 2:
            hub.hub_pid_path().write_text(str(successor_pid))
        return False

    monkeypatch.setattr(hub, "is_running", is_running)
    monkeypatch.setattr(hub, "rpc", lambda op, args=None, timeout=30.0: {"ok": True})
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    hub.stop_hub(timeout=1.0)


def test_stop_hub_keeps_a_successors_pid_file(short_home_bug129_hub_pidfile, monkeypatch):
    hub.hub_pid_path().write_text(str(_dead_pid()))
    _stop_with_successor(monkeypatch, successor_pid=222)
    assert hub.hub_pid() == 222, "stop_hub deleted the pid file the successor wrote"


def _dead_pid() -> int:
    import subprocess
    p = subprocess.Popen(["true"])
    p.wait()
    return p.pid


def test_stop_hub_removes_the_stopped_hubs_pid_file(short_home_bug129_hub_pidfile, monkeypatch):
    dead = _dead_pid()  # the stopped hub has exited; stop_hub waits for that
    hub.hub_pid_path().write_text(str(dead))
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    assert hub.stop_hub(timeout=1.0) is True
    assert not hub.hub_pid_path().exists()


def _bare_hub():
    h = object.__new__(hub.Hub)
    h._stop_models = lambda: None
    h.watchdog = SimpleNamespace(stop=lambda: None)
    return h


def test_shutdown_keeps_another_hubs_pid_file(short_home_bug129_hub_pidfile):
    hub.hub_pid_path().write_text("222")
    hub.Hub.shutdown(_bare_hub())
    assert hub.hub_pid() == 222, "shutdown deleted a pid file naming another hub"


def test_shutdown_removes_its_own_pid_file(short_home_bug129_hub_pidfile):
    hub.hub_pid_path().write_text(str(os.getpid()))
    hub.Hub.shutdown(_bare_hub())
    assert not hub.hub_pid_path().exists()


def test_only_the_helpers_reach_the_pid_file():
    """One claim, one release and one reader own hub.pid. Any other reference
    to `hub_pid_path`, `HUB_PID` or the literal "hub.pid" anywhere in
    `src/refmatrix/` — an alias, `os.unlink(...)`, `hub_home() / HUB_PID` —
    is a path around the owner check (ch-bsd r1 s2)."""
    import ast
    # Owners are the four functions IN hub.py; a same-named function in any
    # other module is not exempt (ch-bsd r2 m1-r2).
    owners = {"_claim_pid_file", "_release_pid_file", "hub_pid", "hub_pid_path"}
    pkg = Path(hub.__file__).parent
    bad = []
    for f in sorted(pkg.rglob("*.py")):
        tree = ast.parse(f.read_text())
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node

        def owner(node):
            while node in parents:
                node = parents[node]
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    return node.name
            return None

        for node in ast.walk(tree):
            hit = ((isinstance(node, ast.Name) and node.id in {"hub_pid_path", "HUB_PID"})
                   or (isinstance(node, ast.alias)
                       and node.name in {"hub_pid_path", "HUB_PID"})
                   or (isinstance(node, ast.Attribute)
                       and node.attr in {"hub_pid_path", "HUB_PID"})
                   or (isinstance(node, ast.Constant) and node.value == "hub.pid"))
            if not hit:
                continue
            where = owner(node)
            is_decl = (f.name == "hub.py" and where is None
                       and isinstance(parents.get(node), ast.Assign))
            if (f.name == "hub.py" and where in owners) or is_decl:
                continue
            bad.append(f"{f.relative_to(pkg)}:{node.lineno} ({where})")
    assert bad == [], f"hub.pid reached outside its owners: {bad}"


class _Reached(Exception):
    pass


def test_a_hub_that_loses_the_port_leaves_the_live_hubs_pid_file(short_home_bug129_hub_pidfile, monkeypatch):
    """A second hub (launchd while an unsupervised hub holds :7777, or
    `rmx ui` -> spawn_hub) must check the port before it claims hub.pid or
    starts anything; claiming first overwrote the live hub's pid and its
    shutdown then removed the file (ch-bsd r1 s1)."""
    hub.hub_pid_path().write_text("4191")
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: 4191)
    h = object.__new__(hub.Hub)
    h.port = 7777

    def reached():
        raise _Reached("the losing hub started its model workers")
    h._start_models = reached
    h._stop_models = lambda: None
    h.watchdog = SimpleNamespace(stop=lambda: None)
    hub.Hub.run(h, serve_http=True)
    assert hub.hub_pid() == 4191


def test_a_declined_release_is_logged(short_home_bug129_hub_pidfile, monkeypatch):
    lines = []
    monkeypatch.setattr(hub, "_log", lines.append)
    hub.hub_pid_path().write_text("222")
    assert hub._release_pid_file(111) is False
    assert any("hub.pid" in ln and "222" in ln for ln in lines), lines


def _hub_that_must_not_start():
    h = object.__new__(hub.Hub)
    h.port = 7777

    def reached():
        raise _Reached("this hub started its model workers")
    h._start_models = reached
    h._stop_models = lambda: None
    h.watchdog = SimpleNamespace(stop=lambda: None)
    return h


def test_a_hub_started_inside_the_live_hubs_startup_stands_down(short_home_bug129_hub_pidfile, monkeypatch):
    """The live hub binds the port last, so while it starts the port is free
    and ping fails; a second hub launched then (rmx ui, detached hub start)
    passed the preflight, overwrote hub.pid, and removed it on losing the
    uvicorn bind (ch-bsd r2 s1-r2). The live hub's lifetime lock on
    hub.lock is what stops it."""
    import fcntl
    hub.hub_pid_path().write_text("4191")
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)  # port not bound yet
    live = open(hub.hub_home() / "hub.lock", "a")
    try:
        fcntl.flock(live, fcntl.LOCK_EX | fcntl.LOCK_NB)  # the live hub holds it
        hub.Hub.run(_hub_that_must_not_start(), serve_http=True)
    finally:
        live.close()
    assert hub.hub_pid() == 4191


def test_a_headless_install_still_starts_when_the_port_is_held(short_home_bug129_hub_pidfile, monkeypatch):
    """Without the [ui] extra the hub never serves HTTP, so a held port is not
    its business: it supervises headless, as it did before the preflight moved
    (ch-bsd r2 m2-r2 a)."""
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: 4191)
    monkeypatch.setattr(hub, "_http_available", lambda: False)
    with pytest.raises(_Reached):
        hub.Hub.run(_hub_that_must_not_start(), serve_http=True)


def test_stop_hub_reports_an_unreadable_pid_file(short_home_bug129_hub_pidfile, monkeypatch):
    lines = []
    monkeypatch.setattr(hub, "_log", lines.append)
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    hub.hub_pid_path().write_text("garbage")
    hub.stop_hub(timeout=0.5)
    assert any("hub.pid" in ln for ln in lines), lines


def test_a_forked_child_does_not_keep_the_hub_lock(short_home_bug129_hub_pidfile):
    """The hub forks without exec (`daemon.spawn_daemon` from the UI and the
    bus); O_CLOEXEC does not apply, so the child held a copy of hub.lock and a
    dead hub's lock outlived it, refusing every later hub (ch-bsd r3 b1-r3).
    The child must drop its copy at fork."""
    lock = hub._take_hub_lock()
    assert lock is not None
    r, w = os.pipe()
    pid = os.fork()
    if pid == 0:
        import time as _t
        os.write(w, b"x")  # the at-fork hooks have run by now
        _t.sleep(3)
        os._exit(0)
    os.close(w)
    try:
        assert os.read(r, 1) == b"x"
        assert hub._take_hub_lock() is None, "the child's fork hook released the hub's lock"
        lock.close()  # the hub dies without unlocking: the kernel closes its fd
        again = hub._take_hub_lock()
        assert again is not None, "a forked child still holds the dead hub's lock"
        hub._drop_hub_lock(again)
    finally:
        os.kill(pid, 9)
        os.waitpid(pid, 0)


def test_shutdown_releases_the_hub_lock(short_home_bug129_hub_pidfile):
    h = _bare_hub()
    h._lock = hub._take_hub_lock()
    hub.Hub.shutdown(h)
    again = hub._take_hub_lock()
    assert again is not None
    hub._drop_hub_lock(again)


def test_a_port_refusal_releases_the_hub_lock(short_home_bug129_hub_pidfile, monkeypatch):
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: 4191)
    monkeypatch.setattr(hub, "_http_available", lambda: True)
    hub.Hub.run(_hub_that_must_not_start(), serve_http=True)
    again = hub._take_hub_lock()
    assert again is not None
    hub._drop_hub_lock(again)


def test_stop_hub_waits_for_the_old_hub_to_exit(short_home_bug129_hub_pidfile, monkeypatch):
    """The socket and port go dark before the hub's 4-5 s model shutdown and
    its lock release; `stop_hub` reported stopped first, and a successor that
    is not the same launchd job then stood down (ch-bsd r3 s1-r3)."""
    import subprocess
    import threading
    old = subprocess.Popen(["sleep", "1.5"])
    threading.Thread(target=old.wait, daemon=True).start()  # reap, no zombie
    hub.hub_pid_path().write_text(str(old.pid))
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    try:
        assert hub.stop_hub(timeout=10.0) is True
        assert old.poll() is not None, "stop_hub returned while the old hub was alive"
    finally:
        old.kill()


def _no_fork(monkeypatch):
    """The hub process must never fork a daemon: a forked (no exec) daemon
    copies every descriptor the hub holds — uvicorn's listening socket as
    well as hub.lock — so after the hub dies its successor finds the port
    held, stands down with exit 0, and `rmx hub stop` SIGKILLs the daemon as
    a port orphan (ch-bsd bug-129 r4 s1-r4). Asserted by behaviour, not by
    spelling: an alias or getattr route to `spawn_daemon` still reaches
    os.fork (r5 s1-r5)."""
    from refmatrix import daemon as daemon_mod

    def refuse(*a, **k):
        raise AssertionError("the hub process forked")
    monkeypatch.setattr(os, "fork", refuse)
    monkeypatch.setattr(daemon_mod, "ping", lambda root, timeout=0.5: False)
    started = []
    monkeypatch.setattr(daemon_mod, "spawn_daemon_subprocess",
                        lambda root, **kw: started.append(Path(root)) or 4242)
    return started


def test_the_ui_starts_a_daemon_by_exec(short_home_bug129_hub_pidfile, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from refmatrix import discovery
    from refmatrix.ui import server as srv
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    monkeypatch.setattr(discovery, "all_projects", lambda with_footprint=True: [])
    started = _no_fork(monkeypatch)
    root = tmp_path / "p" / ".refmatrix"
    root.mkdir(parents=True)
    r = TestClient(srv.create_app(hub.Hub(port=0))).post(
        "/api/daemon", json={"root": str(root), "action": "start"})
    assert r.json()["ok"], r.json()
    assert started == [root]


def test_a_refinement_accept_starts_a_daemon_by_exec(short_home_bug129_hub_pidfile, monkeypatch, tmp_path):
    from refmatrix import bus as busmod
    from refmatrix import daemon as daemon_mod
    from refmatrix import discovery
    started = _no_fork(monkeypatch)
    root = tmp_path / "p" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(discovery, "store_name", lambda r: "p")
    monkeypatch.setattr(daemon_mod, "call",
                        lambda r, op, args=None, **kw: {"ok": True, "result": {"id": 7}})
    eid = busmod.Bus()._write_memory(
        {"scope": "project", "project": "p"},
        {"name": "n", "content": "c", "mtype": "feedback", "tags": []})
    assert eid == 7
    assert started == [root]


def test_a_daemon_that_cannot_start_fails_fast_with_its_reason(short_home_bug129_hub_pidfile, tmp_path):
    """A launcher that exits non-zero used to be polled for the full 30 s
    with its stderr discarded; inside the hub's UI handler that froze the web
    UI and lost the cause (ch-bsd bug-129 r5 m1-r5)."""
    import time as _t
    from refmatrix import daemon as daemon_mod
    root = tmp_path / "nostore" / ".refmatrix"  # no store was ever created here
    t0 = _t.monotonic()
    with pytest.raises(RuntimeError) as e:
        daemon_mod.spawn_daemon_subprocess(root, wait_for_ready=30.0)
    assert _t.monotonic() - t0 < 15.0, "polled the readiness window for a dead launcher"
    assert "exited" in str(e.value), str(e.value)


def test_stop_hub_reports_a_hub_that_outlives_the_timeout(short_home_bug129_hub_pidfile, monkeypatch):
    import subprocess
    import threading
    old = subprocess.Popen(["sleep", "5"])
    threading.Thread(target=old.wait, daemon=True).start()
    hub.hub_pid_path().write_text(str(old.pid))
    monkeypatch.setattr(hub, "is_running", lambda: False)
    monkeypatch.setattr(hub, "_pid_on_port", lambda port: None)
    try:
        assert hub.stop_hub(timeout=0.5) is False
    finally:
        old.kill()


def test_the_launcher_gets_the_whole_readiness_window(short_home_bug129_hub_pidfile, monkeypatch, tmp_path):
    """`rmx daemon start` gives up after RMX_DAEMON_SPAWN_WAIT (15 s default)
    and exits 1 while its daemon is still booting. With the fail-fast that
    read as a failure for any 15-45 s boot (ch-bsd bug-129 r6 s1-r6), so the
    launcher is handed the caller's whole window: a non-zero exit then means
    it really did not start."""
    import subprocess
    from refmatrix import daemon as daemon_mod
    seen = {}

    def fake_run(argv, env=None, **kw):
        seen["wait"] = env.get("RMX_DAEMON_SPAWN_WAIT")
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(subprocess, "run", fake_run)
    pings = iter([False, True])
    monkeypatch.setattr(daemon_mod, "ping", lambda root, timeout=0.5: next(pings, True))
    monkeypatch.setattr(daemon_mod, "read_pid", lambda root: 4242)
    assert daemon_mod.spawn_daemon_subprocess(tmp_path / ".refmatrix",
                                              wait_for_ready=42.0) == 4242
    assert seen["wait"] is not None and float(seen["wait"]) >= 42.0, seen


def test_the_ui_handlers_that_start_daemons_run_off_the_event_loop(short_home_bug129_hub_pidfile, monkeypatch):
    """An `async def` handler blocks the event loop for a whole daemon start;
    a plain `def` runs in FastAPI's threadpool (bug-129 r5 m1-r5, r6 m1-r6)."""
    import inspect
    from refmatrix import discovery
    from refmatrix.ui import server as srv
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    app = srv.create_app(hub.Hub(port=0))
    routes = {(r.path, m): r.endpoint for r in app.routes
              for m in getattr(r, "methods", ()) or ()}
    for key in (("/api/daemon", "POST"), ("/api/refine/accept", "POST")):
        assert key in routes, key
        assert not inspect.iscoroutinefunction(routes[key]), key
