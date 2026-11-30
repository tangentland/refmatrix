"""Daemon resilience: aborted repairs on the wire, adoption, launchd as a supervisor, booting daemons
at the write control point (plan-4 r1-r3, plan-5).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 4 round, bug and task files; each
section below the first is headed by the file it came from.

ch-bsd plan-4 r1 remediation (6ae4b6f): #b-1 an aborted repair is an
error on the wire; #b-2 adoption never SIGKILLs a busy predecessor and the
offline repair never opens the writer under one; #b-3 the graceful stop
signals FIRST and then waits the grace; #b-4 every invalidation detector
queues the boot repair; #b-5 the entities rebuild is DuckDB-only; #b-6
`hub status` shows each daemon's version and flags a stale one, and
`rmx hub relaunch-fleet` relaunches every supervised store; #s-7 the
heartbeat is derived from serving progress; #m-9 adoption is gated on the
supervisor; #m-10 a degraded read arms the repair; #m-11 boot repair is
proven on a spawned daemon; #m-12 stop_daemon reports why it could not ask."""
from __future__ import annotations

import json
import os
import shutil
import signal
import tempfile
import threading
import time
from concurrent.futures import Future
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import hub as hub_mod
from refmatrix import launchctl
from refmatrix.cli import main as cli_main
from refmatrix.store import RepairAbort, Store
from tests.test_hook_install_and_promote import _SilentDaemon
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
import plistlib
import socket
import subprocess
import sys
from refmatrix import launchctl as lc
import stat
import textwrap
import click
from refmatrix import discovery


def _spawn():
    base = Path(rmx_sandbox.short_root("rmxp4-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    Store(root).init()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    return base, root, pid


@pytest.fixture
def stopped():
    """A real daemon, SIGSTOPped: alive, holds its pid file + socket, cannot
    answer, cannot handle SIGTERM — the state a SIGKILL corrupts."""
    base, root, pid = _spawn()
    os.kill(pid, signal.SIGSTOP)
    yield base, root, pid
    try:
        os.kill(pid, signal.SIGCONT)
    except ProcessLookupError:
        pass
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


# ---- #b-1 abort on the wire ---------------------------------------------------

def test_repair_entities_op_raises_so_the_dispatcher_answers_ok_false(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    d = dm.Daemon(root); d.store = Store(root); d.store.init()
    d._log = lambda m: None
    monkeypatch.setattr(d.store, "rebuild_entities_indexes",
                        lambda: (_ for _ in ()).throw(RepairAbort("2 real duplicate groups")))
    with pytest.raises(RepairAbort, match="duplicate"):
        dm._op_repair_entities(d, {})
    d.store.close()


def test_repair_index_entities_cli_reports_the_abort(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr("refmatrix.discovery.daemon_status", lambda r, **kw: {"up": True, "busy": False, "pid": 1})
    monkeypatch.setattr(dm, "call", lambda r, op, args=None, **kw: {"ok": False, "error": "repair aborted: 2 real duplicate groups"})
    r = CliRunner().invoke(cli_main, ["repair-index", "--entities"])
    assert r.exit_code != 0 and "aborted" in r.output and "rebuilt" not in r.output


# ---- #b-2 busy predecessor / offline writer --------------------------------------

def test_adoption_never_kills_a_busy_predecessor(stopped, monkeypatch):
    base, root, pid = stopped
    monkeypatch.setenv("RMX_ADOPT_GRACE_S", "1")
    monkeypatch.setattr(dm, "ADOPT_GRACE_S", 1.0)
    d = dm.Daemon(root)
    logs = []
    d._log = lambda m: logs.append(m)
    t0 = time.monotonic()
    adopted = d._adopt_unsupervised(dm.socket_path(root))
    assert adopted is True
    assert time.monotonic() - t0 < 8.0     # grace 1 s + stop_daemon's own 2 s SIGTERM wait
    assert dm.is_alive(pid), "the predecessor was killed"
    assert any("did not stop" in m for m in logs), logs
    # the reap defers to a fresh heartbeat: no SIGKILL, yield instead
    assert d._reap_predecessor(dm.socket_path(root)) is False
    assert dm.is_alive(pid)
    assert any("heartbeat" in m and "yield" in m for m in logs), logs


def test_repair_index_entities_refuses_a_busy_daemon(monkeypatch):
    d = _SilentDaemon()
    try:
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        r = CliRunner().invoke(cli_main, ["repair-index", "--entities"])
        assert r.exit_code != 0 and "busy" in r.output
        assert not list(d.root.glob("catalog*.duckdb")), "opened the writer under a busy daemon"
    finally:
        d.close()


# ---- #b-3 signal first, then the grace ----------------------------------------------

def test_graceful_stop_signals_first_then_waits_the_grace(stopped):
    base, root, pid = stopped
    t0 = time.monotonic()
    ok = hub_mod.graceful_stop(root, grace=1.0)
    elapsed = time.monotonic() - t0
    assert ok is False and 0.9 < elapsed < 3.0
    assert dm.is_alive(pid), "graceful_stop must never SIGKILL"


def _log_tail(root: Path, n: int = 3000) -> str:
    log = root / "rmxd.log"
    return log.read_text(errors="replace")[-n:] if log.exists() else "(no rmxd.log)"


def test_graceful_stop_on_a_live_daemon_returns_quickly():
    """bug-231 (29.4 R3 class A; T0.3 + 29.4c, 2026-11-15): `< 8.0` on a `grace=10.0` stop failed
    under load at 10.05 s and 9.02 s, and the T0.3 base sweep's dominant failure was the grace
    itself running out (bug-269). The outcome is asserted under the hang guard: the stop returns
    True and the pid is gone. That the wait ends when the pid goes, not at the deadline, is
    `test_t03_outcome_mechanisms.py::test_bug231_graceful_stop_returns_when_the_pid_is_gone_not_
    at_the_deadline`. The elapsed time and the daemon's own log go in the failure message only."""
    from tests.timing import HANG_GUARD_S

    base, root, pid = _spawn()
    try:
        t0 = time.monotonic()
        ok = hub_mod.graceful_stop(root, grace=HANG_GUARD_S)
        elapsed = time.monotonic() - t0
        alive = dm.is_alive(pid)
        assert ok is True and not alive, (
            f"graceful_stop(grace={HANG_GUARD_S:g}) returned {ok} after {elapsed:.1f} s with "
            f"pid {pid} alive={alive}; rmxd.log tail:\n{_log_tail(root)}")
    finally:
        dm.stop_daemon(root); shutil.rmtree(base, ignore_errors=True)


def test_watchdog_restart_order_is_signal_then_grace_then_kick(monkeypatch, tmp_path):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setenv("RMX_HOME", str(tmp_path / "home"))
    calls = []
    monkeypatch.setattr(hub_mod, "graceful_stop", lambda r, grace: calls.append(("graceful_stop", grace)) or False)
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: True)
    monkeypatch.setattr(launchctl, "kickstart", lambda r, restart=False: calls.append(("kickstart", restart)) or "l")
    monkeypatch.setattr(hub_mod, "RMX_HUB_KILL_GRACE_S", 7.0)
    hub_mod.Watchdog()._restart(root, alive=True)
    assert calls == [("graceful_stop", 7.0), ("kickstart", True)]


# ---- #b-4 every detector queues the repair ------------------------------------------

def test_fast_exit_queues_the_boot_repair(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    d = dm.Daemon(root); d._log = lambda m: None
    exited = []
    monkeypatch.setattr(dm.os, "_exit", lambda code: exited.append(code))
    d._fast_exit_if_invalidated(RuntimeError("Failed to delete all rows from index"), "watch flush")
    assert exited == [2]
    body = json.loads(dm.repair_marker_path(root).read_text())
    assert body["table"] == "entities" and body["op"] == "watch flush"


# ---- #b-6 versions visible; fleet relaunch ----------------------------------------------

def test_hub_status_shows_each_daemons_version_and_flags_stale(monkeypatch):
    monkeypatch.setattr(hub_mod, "status", lambda: {
        "running": True, "pid": 1, "port": 7777, "registry_size": 2, "sock": "/s", "home": "/h",
        "version": "0.69.1", "code_path": "/x/refmatrix/__init__.py", "dev_tree": False})
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: {"ok": True, "result": {"health": {
        "/a/.refmatrix": {"history": [{"up": True}], "policy": "auto", "restart_count": 0, "paused": False},
        "/b/.refmatrix": {"history": [{"up": True}], "policy": "auto", "restart_count": 0, "paused": False}}}})
    monkeypatch.setattr(hub_mod, "_daemon_identity", lambda root, **kw: (
        {"code_path": "/x/refmatrix/__init__.py", "dev_tree": False, "version": "0.66.3"}
        if str(root).startswith("/a") else
        {"code_path": "/x/refmatrix/__init__.py", "dev_tree": False, "version": "0.69.1"}))
    r = CliRunner().invoke(cli_main, ["hub", "status"])
    assert r.exit_code == 0, r.output
    a = [l for l in r.output.splitlines() if "/a/.refmatrix" in l][0]
    b = [l for l in r.output.splitlines() if "/b/.refmatrix" in l][0]
    assert "v0.66.3" in a and "STALE" in a
    assert "v0.69.1" in b and "STALE" not in b


@pytest.mark.usefixtures("deployed_rmx")
def test_relaunch_fleet_relaunches_every_supervised_store(monkeypatch, tmp_path):
    roots = [tmp_path / "a" / ".refmatrix", tmp_path / "b" / ".refmatrix"]
    for r in roots:
        r.mkdir(parents=True)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: list(roots))
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: str(r).endswith("a/.refmatrix"))
    monkeypatch.setattr(launchctl, "check", lambda r, **kw: (True, ""))  # plists in sync (r2 #b-1 adds the drift check; r4 passes the binary)
    ran = []

    class R:
        returncode = 0
        stdout = "relaunch verified pid 1->2 version=x code=/deploy\n"
        stderr = ""
    monkeypatch.setattr("subprocess.run", lambda argv, **kw: ran.append((argv, kw.get("env", {}).get("REFMATRIX_ROOT"))) or R())
    # bug-294: a narrow tty must not split a store path mid-word (pinned width,
    # so the result no longer depends on the caller's terminal)
    r = CliRunner().invoke(cli_main, ["hub", "relaunch-fleet"], env={"COLUMNS": "40"})
    assert r.exit_code == 0, r.output
    assert all(str(root) in r.output for root in roots), r.output
    assert len(ran) == 1 and ran[0][1] == str(roots[0]) and "daemon" in ran[0][0] and "--relaunch" in ran[0][0]
    assert "b/.refmatrix" in r.output and "not supervised" in r.output


# ---- #s-7 heartbeat from serving progress ----------------------------------------------

class _DeadPool:
    def submit(self, fn, *a, **kw):
        return Future()          # never completes: a deadlocked pool


class _LivePool:
    def submit(self, fn, *a, **kw):
        f = Future(); f.set_result(fn(*a, **kw)); return f


def test_heartbeat_stops_when_the_serving_pool_is_dead(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setenv("RMX_HEARTBEAT_S", "0.05")
    d = dm.Daemon(root); d._log = lambda m: None
    d._cli_pool = _DeadPool()
    d._start_heartbeat()
    try:
        time.sleep(0.3)
        hb = dm.heartbeat_path(root)
        t1 = hb.stat().st_mtime
        time.sleep(0.4)
        assert hb.stat().st_mtime == t1, "heartbeat advanced without the serving pool making progress"
    finally:
        d._stop_heartbeat()
    d._cli_pool = _LivePool()
    d._start_heartbeat()
    try:
        time.sleep(0.3)
        t2 = hb.stat().st_mtime
        time.sleep(0.3)
        assert hb.stat().st_mtime > t2
    finally:
        d._stop_heartbeat()


# ---- #m-9 adoption is gated on the supervisor ---------------------------------------------

@pytest.mark.usefixtures("deployed_rmx")   # task 4.6 M2: rendered via the removed `which rmx`
def test_plist_marks_the_daemon_supervised_and_adoption_is_gated(tmp_path):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    assert b"RMX_SUPERVISED" in launchctl.render_plist(root)
    base, r, pid = _spawn()
    try:
        with pytest.raises(RuntimeError, match="already running"):
            dm.serve_foreground(r, supervised=False)
        assert dm.is_alive(pid) and dm.ping(r)
    finally:
        dm.stop_daemon(r); shutil.rmtree(base, ignore_errors=True)


# ---- #m-10 a degraded read arms the repair --------------------------------------------------

def test_degraded_learn_arms_a_deferred_exit(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    d = dm.Daemon(root); d.store = Store(root); d.store.init()
    d._request_snapshot = lambda: None; d._log = lambda m: None
    monkeypatch.setenv("RMX_DEGRADE_EXIT_S", "0.2")
    monkeypatch.setattr(dm, "_learn_grep_hits", lambda *a: (_ for _ in ()).throw(
        RuntimeError("Failed to delete all rows from index. Only deleted 0 out of 1 rows.")))
    exited = []
    monkeypatch.setattr(dm.os, "_exit", lambda code: exited.append(code))
    res = dm._op_learn_from_grep(d, {"pattern": "x", "hits": [{"file": "a.py", "line": 1}]})
    assert res == {"added": 0, "skipped": "store-invalid"} and exited == []
    time.sleep(0.8)
    assert exited == [2], "the repair was never armed"
    d.store.close()


# ---- #m-11 boot repair on a spawned daemon ----------------------------------------------------

def test_boot_repair_runs_on_a_spawned_daemon():
    base = Path(rmx_sandbox.short_root("rmxp4b-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    s = Store(root); s.init(); s.add_memory(name="m", content="b", mtype="project"); s.close()
    dm.repair_marker_path(root).write_text(json.dumps({"table": "entities", "op": "test", "at": 0}))
    try:
        pid = dm.spawn_daemon_subprocess(root, watch_root=[])
        assert pid and dm.ping(root)
        deadline = time.monotonic() + 20
        while dm.repair_marker_path(root).exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        assert not dm.repair_marker_path(root).exists()
        assert "repaired entities" in (root / "rmxd.log").read_text()
    finally:
        dm.stop_daemon(root); shutil.rmtree(base, ignore_errors=True)


# ---- #m-12 stop_daemon says why -----------------------------------------------------------------

def test_stop_daemon_reports_why_it_could_not_ask(stopped):
    base, root, pid = stopped
    report: dict = {}
    ok = dm.stop_daemon(root, timeout=0.5, report=report)
    assert ok is False
    assert report.get("stop_op") and "not answering" in report["stop_op"]


# ---- folded from test_plan4_remedy_r2.py: bsd-plan4-r2 remedy (round 3 of plan 4). --------------

# ---- #b-1 supervised gate + plist drift ----------------------------------------

def test_supervised_gate_recognises_launchd_without_the_plist_variable(monkeypatch):
    monkeypatch.delenv("RMX_SUPERVISED", raising=False)
    monkeypatch.delenv("XPC_SERVICE_NAME", raising=False)
    assert dm.is_supervised_start() is False
    monkeypatch.setenv("XPC_SERVICE_NAME", "com.refmatrix.daemon.proj-0123abcd")
    assert dm.is_supervised_start() is True
    monkeypatch.setenv("XPC_SERVICE_NAME", "com.apple.something")
    assert dm.is_supervised_start() is False
    monkeypatch.setenv("RMX_SUPERVISED", "1")
    assert dm.is_supervised_start() is True


def test_supervised_start_under_xpc_service_name_adopts_instead_of_exiting_1(monkeypatch):
    """The incident shape: an unsupervised daemon holds the root; launchd
    starts the supervised one with the OLD plist (no RMX_SUPERVISED)."""
    base = Path(rmx_sandbox.short_root("rmxx-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    Store(root).init()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    monkeypatch.delenv("RMX_SUPERVISED", raising=False)
    monkeypatch.setenv("XPC_SERVICE_NAME", launchctl.label_for_root(root))
    try:
        d = dm.Daemon(root)
        logs = []
        d._log = lambda m: logs.append(m)
        # the gate serve_foreground applies, on the daemon it built
        assert dm.is_supervised_start() is True
        assert d._adopt_unsupervised(dm.socket_path(root)) is True
        assert any("adopted unsupervised daemon" in m for m in logs)
    finally:
        dm.stop_daemon(root)
        shutil.rmtree(base, ignore_errors=True)


def _installed_plist(tmp_path, monkeypatch, root, **flags) -> Path:
    """A plist on disk + a launchd that reports it loaded with exactly the
    rendered env (tests override `is_loaded` / `loaded_env` for drift)."""
    agents = tmp_path / "LaunchAgents"; agents.mkdir(exist_ok=True)
    monkeypatch.setattr(launchctl, "LAUNCH_AGENTS_DIR", agents)
    p = launchctl.plist_path(root)
    p.write_bytes(launchctl.render_plist(root, **flags))
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: True)
    monkeypatch.setattr(launchctl, "loaded_env",
                        lambda r: dict(plistlib.loads(p.read_bytes())["EnvironmentVariables"]))
    return p


@pytest.mark.usefixtures("deployed_rmx")
def test_plist_check_sees_a_missing_supervised_variable(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    p = _installed_plist(tmp_path, monkeypatch, root)
    ok, why = launchctl.check(root)
    assert ok is True and why == "", why
    data = plistlib.loads(p.read_bytes())
    del data["EnvironmentVariables"]["RMX_SUPERVISED"]
    p.write_bytes(plistlib.dumps(data))
    ok, why = launchctl.check(root)
    assert ok is False and "RMX_SUPERVISED" in why, why


@pytest.mark.usefixtures("deployed_rmx")
def test_plist_check_keeps_the_installed_flags(tmp_path, monkeypatch):
    """The render depends on install-time flags; the check re-renders from
    the installed ProgramArguments, so a `--no-watch --semantic --watch-root`
    install is not reported as drift."""
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    extra = tmp_path / "extra"; extra.mkdir()
    _installed_plist(tmp_path, monkeypatch, root, watch=False, semantic=True,
                     debounce_ms=900, watch_roots=[extra])
    ok, why = launchctl.check(root)
    assert ok is True, why


@pytest.mark.usefixtures("deployed_rmx")
def test_plist_check_reports_a_missing_plist(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    monkeypatch.setattr(launchctl, "LAUNCH_AGENTS_DIR", tmp_path / "LaunchAgents")
    ok, why = launchctl.check(root)
    assert ok is False and "not installed" in why


@pytest.mark.usefixtures("deployed_rmx")
def test_launchctl_install_check_cli_exits_1_on_drift(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    p = _installed_plist(tmp_path, monkeypatch, root)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "launchctl", "install", "--check"])
    assert r.exit_code == 0 and "in sync" in r.output, r.output
    data = plistlib.loads(p.read_bytes())
    data["EnvironmentVariables"].pop("RMX_SUPERVISED")
    p.write_bytes(plistlib.dumps(data))
    r = CliRunner().invoke(cli_mod.main, ["daemon", "launchctl", "install", "--check"])
    assert r.exit_code == 1 and "RMX_SUPERVISED" in r.output, r.output


@pytest.mark.usefixtures("deployed_rmx")
def test_relaunch_fleet_reinstalls_a_drifted_plist_before_restarting(monkeypatch, tmp_path):
    from refmatrix import discovery
    from refmatrix import launchctl as lc
    a = tmp_path / "a" / ".refmatrix"; b = tmp_path / "b" / ".refmatrix"
    for r in (a, b):
        r.mkdir(parents=True)
    monkeypatch.setattr(discovery, "discover_roots", lambda: [a, b])
    monkeypatch.setattr(lc, "is_loaded", lambda r: True)
    monkeypatch.setattr(lc, "check", lambda r, **kw: (False, "RMX_SUPERVISED missing") if r == a else (True, ""))
    calls = []
    monkeypatch.setattr(lc, "reinstall", lambda r, **kw: calls.append(("reinstall", r)) or lc.plist_path(r))
    monkeypatch.setattr(cli_mod.subprocess if hasattr(cli_mod, "subprocess") else subprocess, "run",
                        lambda argv, **kw: calls.append(("restart", Path(kw["env"]["REFMATRIX_ROOT"])))
                        or subprocess.CompletedProcess(argv, 0, "ok pid=1 v", ""))
    r = CliRunner().invoke(cli_mod.main, ["hub", "relaunch-fleet"])
    assert r.exit_code == 0, r.output
    assert calls == [("reinstall", a), ("restart", a), ("restart", b)], calls
    assert "reinstalled" in r.output and "RMX_SUPERVISED" in r.output


@pytest.mark.usefixtures("deployed_rmx")   # task 4.6 M2: rendered via the removed `which rmx`
def test_reinstall_verifies_the_label_is_loaded_afterwards(tmp_path, monkeypatch):
    """`install --force` has left a label unloaded (thiquet, 2026-09-14);
    `reinstall` re-runs a plain install when the forced one did not load."""
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    _installed_plist(tmp_path, monkeypatch, root)
    calls = []
    loaded = {"n": 0}

    def fake_install(r, *, force=False, **kw):
        calls.append(("install", force)); return launchctl.plist_path(r)

    def fake_is_loaded(r):
        loaded["n"] += 1
        return loaded["n"] > 1        # unloaded right after the forced install, loaded after the plain one
    monkeypatch.setattr(launchctl, "install", fake_install)
    monkeypatch.setattr(launchctl, "is_loaded", fake_is_loaded)
    monkeypatch.setattr(launchctl, "check", lambda r, **kw: (True, ""))
    launchctl.reinstall(root)
    assert calls == [("install", True), ("install", False)], calls


# ---- #b-2 heartbeat ticks on completion ---------------------------------------------

class _SlowPool:
    """Every no-op completes, but only after `delay` seconds: a saturated
    pool that is making progress."""
    def __init__(self, delay):
        self.delay = delay
    def submit(self, fn, *a, **kw):
        f = Future()
        threading.Timer(self.delay, lambda: f.set_result(fn(*a, **kw))).start()
        return f


class _DeadPool_plan4_remedy_r2:
    def submit(self, fn, *a, **kw):
        return Future()


def test_heartbeat_advances_when_the_pool_completes_late(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setenv("RMX_HEARTBEAT_S", "0.1")
    d = dm.Daemon(root); d._log = lambda m: None
    d._cli_pool = _SlowPool(0.3)          # 3x the interval
    d._start_heartbeat()
    try:
        hb = dm.heartbeat_path(root)
        t0 = hb.stat().st_mtime
        time.sleep(0.9)
        assert hb.stat().st_mtime > t0, "a progressing pool must tick, however late"
    finally:
        d._stop_heartbeat()
    d._cli_pool = _DeadPool_plan4_remedy_r2()
    d._start_heartbeat()
    try:
        time.sleep(0.3)
        t1 = dm.heartbeat_path(root).stat().st_mtime
        time.sleep(0.4)
        assert dm.heartbeat_path(root).stat().st_mtime == t1, "a deadlocked pool must not tick"
    finally:
        d._stop_heartbeat()


# ---- #b-3 stop_daemon signals first --------------------------------------------------

def test_stop_daemon_signals_first_when_ping_fails(monkeypatch):
    """29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): `elapsed < 1.5` on a 5 s grace stood for
    "the signal goes first, the wait comes after". That order is asserted directly: the SIGTERM
    is recorded before the grace's first wait (a sleep of its poll loop). Both recorders call
    the real function through."""
    import signal as _signal

    events: list = []
    real_kill, real_sleep = dm.os.kill, dm.time.sleep
    d = _SilentDaemon()

    def kill(pid, sig):
        if sig == _signal.SIGTERM and pid == d.pid:
            events.append("SIGTERM")
        return real_kill(pid, sig)

    def sleep(s):
        events.append("wait")
        return real_sleep(s)

    try:
        report: dict = {}
        with monkeypatch.context() as mp:
            mp.setattr(dm.os, "kill", kill)
            mp.setattr(dm.time, "sleep", sleep)
            ok = dm.stop_daemon(d.root, timeout=5.0, report=report)
        assert ok is True, report
        assert "SIGTERM" in events and "wait" not in events[:events.index("SIGTERM")], (
            f"the grace waited before the signal was sent: {events[:6]}", report)
        assert d.proc.poll() is not None, "SIGTERM was not delivered at t=0"
        assert report.get("signal") == "SIGTERM" and "not answering" in report.get("stop_op", ""), report
    finally:
        d.close()


def test_daemon_graceful_stop_exists_and_the_hub_delegates(monkeypatch):
    seen = []
    monkeypatch.setattr(dm, "graceful_stop", lambda root, *, grace, report=None: seen.append(grace) or True)
    assert hub_mod.graceful_stop(Path("/nowhere/.refmatrix"), grace=3.5) is True
    assert seen == [3.5]


# ---- #b-4 foreground gate is typed -----------------------------------------------------

def test_foreground_start_refuses_a_busy_daemon_without_reaping_it():
    """bug-009 / #b-4 through the entry point: `serve_foreground(root,
    supervised=False)` on a silent busy daemon raises the typed `busy`
    refusal, leaves the daemon alive and its socket in place. It runs in a
    subprocess with a bound: a gate regressed to the bare `ping` shape reaps
    the daemon and falls into `serve_forever`, which must FAIL this test, not
    take the pytest process over or hang it."""
    d = _SilentDaemon(seeded=True)
    try:
        code = ("import sys; from pathlib import Path; from refmatrix import daemon as dm; "
                "dm.serve_foreground(Path(sys.argv[1]), supervised=False)")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(sys.path), RMX_SUPERVISED="0")
        env.pop("XPC_SERVICE_NAME", None)
        t0 = time.monotonic()
        p = subprocess.Popen([sys.executable, "-c", code, str(d.root)], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            _, err = p.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill(); p.communicate()
            pytest.fail("serve_foreground did not refuse: it started serving (the gate reaped the busy daemon)")
        # The hang guard is communicate(timeout=20) above (wall-clock class A, bug-296): the elapsed
        # time goes in the message, never in an upper-bound assert.
        assert p.returncode != 0 and "busy" in err, f"{err[-600:]} (after {time.monotonic() - t0:.1f}s)"
        assert d.proc.poll() is None, "the busy predecessor was reaped"
        assert dm.socket_path(d.root).exists()
    finally:
        d.close()


def test_unsupervised_gate_lets_an_absent_root_serve_and_refuses_a_live_one(tmp_path):
    root = tmp_path / ".refmatrix"; root.mkdir()
    dm.refuse_unsupervised_start(root)          # absent: no raise
    base = Path(rmx_sandbox.short_root("rmxg-"))
    live = base / "proj" / ".refmatrix"; live.parent.mkdir()
    Store(live).init()
    pid = dm.spawn_daemon_subprocess(live, watch_root=[])
    try:
        assert pid and dm.ping(live)
        with pytest.raises(RuntimeError, match="already running"):
            dm.refuse_unsupervised_start(live)
    finally:
        dm.stop_daemon(live); shutil.rmtree(base, ignore_errors=True)


# ---- #s-5 watchdog waits while the heartbeat is fresh after the signal ------------

def test_watchdog_waits_while_the_pid_is_alive_and_draining(monkeypatch, tmp_path):
    """r3 #b-2 rewrote this test's premise: the heartbeat is stopped by the
    shutdown itself, so "fresh heartbeat" was a state the caller could never
    present. The signal is `shutdown.started`, written by the daemon; the
    wait ends when the pid goes (the caller-path test lives in
    test_plan4_remedy_r3.py on a real draining process)."""
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setenv("RMX_HOME", str(tmp_path / "home"))
    calls = []
    monkeypatch.setattr(hub_mod, "graceful_stop", lambda r, grace: calls.append(("graceful_stop", grace)) or False)
    monkeypatch.setattr(dm, "read_pid", lambda r: 4242)
    t_start = time.monotonic()
    monkeypatch.setattr(dm, "is_alive", lambda pid: time.monotonic() - t_start < 0.4)   # drains for 0.4 s
    monkeypatch.setattr(dm, "heartbeat_age", lambda r: 999.0)                            # the caller's state
    (root / "shutdown.started").touch()                                                 # the daemon's word
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: True)
    monkeypatch.setattr(launchctl, "kickstart", lambda r, restart=False: calls.append(("kickstart", restart)) or "l")
    monkeypatch.setattr(hub_mod, "RMX_HUB_KILL_GRACE_S", 0.2)
    hub_mod.Watchdog()._restart(root, alive=True)
    assert calls == [("graceful_stop", 0.2), ("kickstart", True)]
    assert time.monotonic() - t_start >= 0.4, "must wait while the daemon is draining"


def test_kill_grace_default_covers_the_drain_budget():
    assert hub_mod.DEFAULT_KILL_GRACE_S >= 3 * 10 + 10


# ---- #m-6 repair_entities through the dispatcher -----------------------------------------

class _NowPool:
    def submit(self, fn, *a, **kw):
        f = Future()
        try:
            f.set_result(fn(*a, **kw))
        except BaseException as e:  # noqa: BLE001 — the dispatcher reads it back
            f.set_exception(e)
        return f


def _dispatch(d, req: dict) -> dict:
    a, b = socket.socketpair()
    a.sendall((json.dumps(req) + "\n").encode())
    d._handle(b, _NowPool(), _NowPool())
    b.close()
    out = a.recv(65536).decode().strip()
    a.close()
    return json.loads(out)


def test_repair_entities_abort_reaches_the_wire_and_the_daemon_keeps_serving(monkeypatch):
    base = Path(rmx_sandbox.short_root("rmxd-"))
    root = base / ".refmatrix"
    s = Store(root); s.init(); s.close()
    d = dm.Daemon(root)
    d.store = Store(root); d.store.init()
    d._log = lambda m: None
    exits = []
    monkeypatch.setattr(dm.os, "_exit", lambda code: exits.append(code))
    monkeypatch.setattr(d.store, "rebuild_entities_indexes",
                        lambda: (_ for _ in ()).throw(RepairAbort("repair aborted: 2 real duplicate group(s)")))
    try:
        resp = _dispatch(d, {"op": "repair_entities", "args": {}})
        assert resp["ok"] is False and "repair aborted" in resp["error"], resp
        assert exits == [], "an abort must not fast-exit the daemon"
        ping = _dispatch(d, {"op": "ping", "args": {}})
        assert ping["ok"] is True
    finally:
        d.store.close()
        shutil.rmtree(base, ignore_errors=True)


# ---- #b-1 (live follow-up, bug-013): a forced reinstall must actually reload -----

_PRINT = """\
gui/501/com.refmatrix.daemon.x = {
\tactive count = 1
\tpath = /Users/x/Library/LaunchAgents/com.refmatrix.daemon.x.plist
\tstate = running
\tenvironment = {
\t\tOBJC_DISABLE_INITIALIZE_FORK_SAFETY => YES
\t\tREFMATRIX_ROOT => /proj/.refmatrix
\t\tRMX_SUPERVISED => 1
\t}
\tdefault environment = {
\t\tPATH => /usr/bin:/bin
\t}
}
"""


def test_loaded_env_parses_launchctl_print(monkeypatch):
    monkeypatch.setattr(launchctl.subprocess, "run",
                        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, _PRINT, ""))
    env = launchctl.loaded_env(Path("/proj/.refmatrix"))
    assert env == {"OBJC_DISABLE_INITIALIZE_FORK_SAFETY": "YES",
                   "REFMATRIX_ROOT": "/proj/.refmatrix", "RMX_SUPERVISED": "1"}
    monkeypatch.setattr(launchctl.subprocess, "run",
                        lambda argv, **kw: subprocess.CompletedProcess(argv, 113, "", "Could not find service"))
    assert launchctl.loaded_env(Path("/proj/.refmatrix")) is None


def _fake_launchctl(monkeypatch, tmp_path, root, *, loaded_seq, env_after=None):
    """launchd stand-in: `is_loaded` answers from `loaded_seq` (last value
    repeats), `loaded_env` from `env_after` (None = the rendered env), and
    every launchctl subprocess succeeds."""
    calls: list = []
    seq = list(loaded_seq)
    monkeypatch.setattr(launchctl, "_require_darwin", lambda: None)
    monkeypatch.setattr(launchctl, "LAUNCH_AGENTS_DIR", tmp_path / "LaunchAgents")
    monkeypatch.setattr(launchctl, "BOOTOUT_WAIT_S", 0.3)
    monkeypatch.setattr(launchctl, "is_loaded",
                        lambda r: seq.pop(0) if len(seq) > 1 else seq[0])

    def fake_run(argv, **kw):
        verb = argv[1] if argv and argv[0] == "launchctl" else argv[0]
        if verb != "print":                 # `_migrate_legacy` / `is_loaded` probes
            calls.append(verb)
        return subprocess.CompletedProcess(argv, 0, "", "")
    monkeypatch.setattr(launchctl.subprocess, "run", fake_run)

    def fake_env(r):
        if env_after is not None:
            return env_after
        want = plistlib.loads(launchctl.render_plist(r))["EnvironmentVariables"]
        return dict(want)
    monkeypatch.setattr(launchctl, "loaded_env", fake_env)
    return calls


@pytest.mark.usefixtures("deployed_rmx")
def test_install_force_raises_when_the_bootout_does_not_complete(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    (tmp_path / "LaunchAgents").mkdir()
    calls = _fake_launchctl(monkeypatch, tmp_path, root, loaded_seq=[True])   # never unloads
    launchctl.plist_path(root).write_bytes(launchctl.render_plist(root))
    with pytest.raises(RuntimeError, match="still loaded"):
        launchctl.install(root, force=True)
    assert "bootout" in calls and "bootstrap" not in calls, calls   # never bootstrap against a loaded label


@pytest.mark.usefixtures("deployed_rmx")
def test_install_force_reloads_and_verifies_the_loaded_env(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    (tmp_path / "LaunchAgents").mkdir()
    calls = _fake_launchctl(monkeypatch, tmp_path, root, loaded_seq=[True, False, True])
    launchctl.plist_path(root).write_bytes(b"old")
    p = launchctl.install(root, force=True)
    assert calls == ["bootout", "bootstrap"], calls
    assert p.read_bytes() == launchctl.render_plist(root)


@pytest.mark.usefixtures("deployed_rmx")
def test_install_raises_when_the_loaded_job_lacks_the_rendered_env(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    (tmp_path / "LaunchAgents").mkdir()
    _fake_launchctl(monkeypatch, tmp_path, root, loaded_seq=[False, True],
                    env_after={"REFMATRIX_ROOT": str(root.resolve())})
    with pytest.raises(RuntimeError, match="RMX_SUPERVISED"):
        launchctl.install(root)


@pytest.mark.usefixtures("deployed_rmx")
def test_check_reports_a_loaded_job_that_lacks_the_rendered_env(tmp_path, monkeypatch):
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    _installed_plist(tmp_path, monkeypatch, root)
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: True)
    monkeypatch.setattr(launchctl, "loaded_env", lambda r: {"REFMATRIX_ROOT": str(root.resolve())})
    ok, why = launchctl.check(root)
    assert ok is False and "loaded job" in why and "RMX_SUPERVISED" in why, why


@pytest.mark.usefixtures("deployed_rmx")
def test_check_reports_an_installed_but_unloaded_label(tmp_path, monkeypatch):
    """The bug-013 state: plist current on disk, nothing loaded, a standalone
    daemon on the root."""
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    _installed_plist(tmp_path, monkeypatch, root)
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: False)
    ok, why = launchctl.check(root)
    assert ok is False and "not loaded" in why, why


@pytest.mark.usefixtures("deployed_rmx")
def test_relaunch_bootstraps_an_installed_but_unloaded_plist_instead_of_spawning(tmp_path, monkeypatch):
    """bug-013 state: plist installed, label not loaded. The bootstrap goes through `reinstall`
    with the resolved binary, so the installed flags survive (task 4.6 S1; it was a bare
    `install(root)` -- default flags, `which rmx`)."""
    from refmatrix import __version__
    from refmatrix import upgrade as up
    root = tmp_path / "proj" / ".refmatrix"; root.mkdir(parents=True)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(sys, "platform", "darwin")
    calls = []
    monkeypatch.setattr(launchctl, "is_installed", lambda r: True)
    monkeypatch.setattr(launchctl, "is_loaded", lambda r: False)
    monkeypatch.setattr(launchctl, "install",
                        lambda r, **kw: calls.append(("install", kw.get("rmx"))) or launchctl.plist_path(r))
    monkeypatch.setattr(launchctl, "reinstall",
                        lambda r, **kw: calls.append(("reinstall", kw.get("rmx"))) or launchctl.plist_path(r))
    monkeypatch.setattr(launchctl, "kickstart",
                        lambda r, restart=False: calls.append(("kickstart", restart)) or "l")
    monkeypatch.setattr(dm, "spawn_daemon", lambda r, **kw: calls.append(("spawn",)) or 1)
    monkeypatch.setattr(dm, "stop_daemon", lambda r, **kw: calls.append(("stop",)) or True)
    ident = up.runtime_identity()
    seen = {"n": 0}

    def served(r, timeout=1.0):
        seen["n"] += 1
        return None if seen["n"] == 1 else (7, __version__)   # nothing before, the new daemon after
    monkeypatch.setattr(dm, "served_identity", served)
    monkeypatch.setattr(dm, "call", lambda r, op, a=None, **kw: {"ok": True, "result": {
        "code_path": str(ident["import_path"]), "dev_tree": False}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch"])
    assert r.exit_code == 0, r.output
    assert calls == [("reinstall", os.environ["RMX_BIN"])], calls
    assert "bootstrapped" in r.output


# ---- folded from test_plan4_remedy_r3.py: bsd-plan4-r3 remedy (round 4 of plan 4): launchd is a supervisor too. 

def _draining_process(root: Path, *, exit_after_term_s: float, heartbeat: bool,
                      marker: bool = False, ignore_term: bool = False) -> subprocess.Popen:
    """A real process shaped like a daemon mid-drain: argv names rmx, it
    traps SIGTERM and exits `exit_after_term_s` later (never, when
    `ignore_term`), keeps its heartbeat fresh when `heartbeat`, and writes
    `shutdown.started` on SIGTERM when `marker` — what the daemon does."""
    code = f"""
import signal, sys, time, pathlib
root = pathlib.Path({str(root)!r})
hb = root / "heartbeat"; mk = root / "shutdown.started"
state = {{"term_at": None}}
def on_term(*_):
    state["term_at"] = time.monotonic()
    if {bool(marker)!r}:
        mk.touch()
signal.signal(signal.SIGTERM, on_term)
print("ready", flush=True)
t0 = time.monotonic()
while time.monotonic() - t0 < 300:
    if {bool(heartbeat)!r}:
        hb.touch()
    if (state["term_at"] is not None and not {bool(ignore_term)!r}
            and time.monotonic() - state["term_at"] >= {float(exit_after_term_s)!r}):
        sys.exit(0)
    time.sleep(0.1)
"""
    p = subprocess.Popen([sys.executable, "-c", code, "rmx", "daemon", "start"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    assert p.stdout.readline().strip() == "ready"
    return p


@pytest.fixture
def root():
    base = Path(rmx_sandbox.short_root("rmxp4-"))
    r = base / ".refmatrix"; r.mkdir()
    Store(r).init()
    try:
        yield r
    finally:
        shutil.rmtree(base, ignore_errors=True)


def _age(path: Path, seconds: float) -> None:
    t = time.time() - seconds
    os.utime(path, (t, t))


# ---- #b-1 launchd's own budget --------------------------------------------------------------

def test_plist_carries_an_exit_timeout_equal_to_the_kill_grace(root, monkeypatch):
    monkeypatch.setenv("RMX_BIN", "/usr/local/bin/rmx")
    d = plistlib.loads(lc.render_plist(root))
    assert d["ExitTimeOut"] == int(hub_mod.DEFAULT_KILL_GRACE_S) == 45
    assert lc.EXIT_TIMEOUT_S == hub_mod.DEFAULT_KILL_GRACE_S


def _launchd_fakes(monkeypatch, *, stopped: bool):
    calls = []
    monkeypatch.setattr(lc, "is_loaded", lambda r: True)
    monkeypatch.setattr(lc, "is_installed", lambda r: True)
    monkeypatch.setattr(lc, "kickstart",
                        lambda r, restart=False: calls.append(("kickstart", restart)) or "label")
    monkeypatch.setattr(dm, "graceful_stop",
                        lambda r, *, grace, report=None: calls.append(("graceful_stop", grace)) or stopped)
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: calls.append((op, args)) or {"ok": True})
    return calls


def test_daemon_restart_under_launchd_stops_gracefully_then_kicks_without_k(root, monkeypatch):
    calls = _launchd_fakes(monkeypatch, stopped=True)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart"])
    assert r.exit_code == 0, r.output
    ops = [c[0] for c in calls]
    assert ("graceful_stop", hub_mod.DEFAULT_KILL_GRACE_S) in calls, calls
    assert ops.index("graceful_stop") < ops.index("kickstart"), calls   # the stop order goes FIRST
    assert ("kickstart", False) in calls and ("kickstart", True) not in calls, calls


def test_daemon_restart_under_launchd_kicks_with_k_only_when_the_stop_was_ignored_and_says_so(root, monkeypatch):
    calls = _launchd_fakes(monkeypatch, stopped=False)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart"])
    assert r.exit_code == 0, r.output
    assert ("kickstart", True) in calls, calls
    assert "still alive" in r.output and "kickstart -k" in r.output, r.output


def test_verify_relaunch_never_kills_a_predecessor_with_a_fresh_heartbeat(root, monkeypatch):
    from refmatrix import __version__
    _launchd_fakes(monkeypatch, stopped=False)
    kills = []
    monkeypatch.setattr(dm, "served_identity", lambda r, timeout=2.0: (4242, __version__))
    monkeypatch.setattr(dm, "heartbeat_age", lambda r: 0.0)
    monkeypatch.setattr(cli_mod.os, "kill", lambda pid, sig: kills.append((pid, sig)))
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch"])
    assert r.exit_code != 0
    assert "heartbeat" in r.output and "4242" in r.output, r.output
    assert kills == [], "a predecessor with a fresh heartbeat is WORKING; never SIGKILL it"


@pytest.mark.usefixtures("deployed_rmx")
def test_verify_relaunch_kills_a_predecessor_only_when_its_heartbeat_is_stale(root, monkeypatch):
    from refmatrix import __version__, upgrade
    _launchd_fakes(monkeypatch, stopped=False)
    kills = []
    state = {"pid": 4242}
    monkeypatch.setattr(dm, "served_identity", lambda r, timeout=2.0: (state["pid"], __version__))
    monkeypatch.setattr(dm, "heartbeat_age", lambda r: float("inf"))

    def kill(pid, sig):
        kills.append((pid, sig)); state["pid"] = 4243
    monkeypatch.setattr(cli_mod.os, "kill", kill)
    mine = str(upgrade.runtime_identity()["import_path"])
    monkeypatch.setattr(dm, "call", lambda r, op, args=None, *, timeout=60.0, retries=2:
                        {"ok": True, "result": {"code_path": mine, "dev_tree": False, "pid": state["pid"]}})
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch"])
    assert r.exit_code == 0, r.output
    assert kills == [(4242, 9)], kills


@pytest.mark.timeout(60)
def test_standalone_restart_waits_for_a_draining_predecessor_instead_of_spawning_beside_it(root, monkeypatch):
    """A predecessor that exits 7 s after SIGTERM with a fresh heartbeat is
    draining; the old path gave it 5 s, withheld the SIGKILL (fresh beat),
    ignored the False and spawned a second daemon beside it."""
    p = _draining_process(root, exit_after_term_s=7.0, heartbeat=True)
    dm.pid_path(root).write_text(str(p.pid))
    spawned = []
    monkeypatch.setattr(dm, "spawn_daemon", lambda *a, **kw: spawned.append(time.monotonic()) or 1)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    try:
        t0 = time.monotonic()
        r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--standalone"])
        assert r.exit_code == 0, r.output
        rc = p.wait(timeout=1.0)
        assert rc == 0, f"the predecessor was killed (rc={rc}); it was draining"
        assert spawned and time.monotonic() - t0 >= 6.5, "spawned before the predecessor was gone"
    finally:
        if p.poll() is None:
            p.kill(); p.wait()


@pytest.mark.timeout(60)
def test_standalone_restart_refuses_to_spawn_beside_a_working_predecessor_that_will_not_stop(root, monkeypatch):
    p = _draining_process(root, exit_after_term_s=0.0, heartbeat=True, ignore_term=True)
    dm.pid_path(root).write_text(str(p.pid))
    spawned = []
    monkeypatch.setattr(dm, "spawn_daemon", lambda *a, **kw: spawned.append(1) or 1)
    monkeypatch.setenv("RMX_STOP_GRACE_S", "2")
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    try:
        r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--standalone"])
        assert r.exit_code != 0, r.output
        assert "still alive" in r.output and "heartbeat" in r.output, r.output
        assert spawned == [], "spawned a second daemon beside a live one"
        assert p.poll() is None, "a working predecessor was killed"
    finally:
        p.kill(); p.wait()


# ---- #b-2 the shutdown produces its own signal --------------------------------------------

@pytest.mark.timeout(90)
def test_a_real_daemon_writes_shutdown_started_as_its_first_act_of_shutdown(root):
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    marker = root / "shutdown.started"
    assert not marker.exists()
    t0 = time.time()
    try:
        dm.call(root, "stop", {}, timeout=5.0, retries=0)
    except Exception:  # noqa: BLE001 — the daemon may close the socket before answering
        pass
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and dm.is_alive(pid):
        time.sleep(0.1)
    assert not dm.is_alive(pid)
    assert marker.exists() and marker.stat().st_mtime >= t0 - 1.0
    assert dm.shutdown_started_age(root) < 60.0


def test_await_shutdown_waits_on_a_fresh_marker_until_the_pid_exits(root):
    p = _draining_process(root, exit_after_term_s=2.0, heartbeat=False)
    dm.pid_path(root).write_text(str(p.pid))
    hb = root / "heartbeat"; hb.touch(); _age(hb, 61)          # the caller's state
    try:
        os.kill(p.pid, signal.SIGTERM)
        (root / "shutdown.started").touch()
        t0 = time.monotonic()
        hub_mod.Watchdog()._await_shutdown(root)
        elapsed = time.monotonic() - t0
        assert elapsed >= 1.5, f"returned in {elapsed*1000:.0f} ms — did not wait for the drain"
        assert p.poll() is not None
    finally:
        if p.poll() is None:
            p.kill(); p.wait()


def test_await_shutdown_returns_at_once_without_a_marker(root, monkeypatch):
    """No marker = not shutting down: the caller's stale-heartbeat state
    alone must not buy a second grace (the r3 arithmetic)."""
    p = _draining_process(root, exit_after_term_s=0.0, heartbeat=False, ignore_term=True)
    dm.pid_path(root).write_text(str(p.pid))
    hb = root / "heartbeat"; hb.touch(); _age(hb, 61)
    try:
        # 29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): `elapsed < 0.3` is an ordering check now.
        # The call returns while the test-owned process (which ignores SIGTERM) is still alive,
        # and without one poll-loop sleep: no marker buys no wait.
        sleeps: list = []
        real_sleep = hub_mod.time.sleep
        with monkeypatch.context() as mp:
            mp.setattr(hub_mod.time, "sleep", lambda s: sleeps.append(s) or real_sleep(s))
            hub_mod.Watchdog()._await_shutdown(root)
        assert sleeps == [], f"waited on a pid with no shutdown marker: {len(sleeps)} poll(s)"
        assert p.poll() is None, "the process the call would wait on had already exited"
    finally:
        p.kill(); p.wait()


@pytest.mark.timeout(60)
def test_watchdog_check_waits_for_a_daemon_that_is_draining_after_its_signal(root, monkeypatch):
    """The CALLER's path (`_check`, not `_restart`): heartbeat stale, pid
    alive, the grace expires with the pid still draining — the kick lands
    after the process is gone, never on top of it."""
    p = _draining_process(root, exit_after_term_s=3.0, heartbeat=False, marker=True)
    dm.pid_path(root).write_text(str(p.pid))
    hb = root / "heartbeat"; hb.touch(); _age(hb, 61)
    events = []
    monkeypatch.setattr(hub_mod, "RMX_HUB_KILL_GRACE_S", 1.0)
    monkeypatch.setattr(hub_mod, "WATCHDOG_GRACE_MISSES", 1)
    monkeypatch.setattr(hub_mod.launchctl, "is_loaded", lambda r: True)
    monkeypatch.setattr(hub_mod.launchctl, "kickstart",
                        lambda r, restart=False: events.append(("kick", time.monotonic(), p.poll())) or "label")
    monkeypatch.setattr(hub_mod, "_log", lambda m: events.append(("log", m)))
    try:
        t0 = time.monotonic()
        hub_mod.Watchdog()._check(root)
        elapsed = time.monotonic() - t0
        kicks = [e for e in events if e[0] == "kick"]
        assert kicks and kicks[0][2] is not None, "kicked while the predecessor was still draining"
        assert elapsed >= 3.0, f"{elapsed:.1f}s"
        assert any("waiting" in e[1] for e in events if e[0] == "log"), events
    finally:
        if p.poll() is None:
            p.kill(); p.wait()


# ---- #s-3 no kick inside a relaunch's throttle gap -------------------------------------------

def test_watchdog_dead_branch_needs_two_consecutive_no_process_ticks(root, monkeypatch):
    monkeypatch.setattr(dm, "ping", lambda r, timeout=1.0, **kw: False)
    monkeypatch.setattr(dm, "read_pid", lambda r: None)
    restarts = []
    w = hub_mod.Watchdog()
    monkeypatch.setattr(w, "_restart", lambda r, *, alive=False: restarts.append(alive) or True)
    w._check(root)
    assert restarts == [], "kicked on the first no-process tick (a relaunch in progress)"
    w._check(root)
    assert restarts == [False]


@pytest.mark.usefixtures("deployed_rmx")
def test_daemon_restart_relaunch_pauses_the_watchdog_for_the_root_and_resumes(root, monkeypatch):
    from refmatrix import __version__, upgrade
    calls = _launchd_fakes(monkeypatch, stopped=True)
    mine = str(upgrade.runtime_identity()["import_path"])
    # no predecessor answers before the kick; the new instance after it
    monkeypatch.setattr(dm, "served_identity",
                        lambda r, timeout=2.0: ((777, __version__)
                                                if any(c[0] == "kickstart" for c in calls) else None))
    monkeypatch.setattr(dm, "call", lambda r, op, args=None, *, timeout=60.0, retries=2:
                        {"ok": True, "result": {"code_path": mine, "dev_tree": False, "pid": 777}})
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch"])
    assert r.exit_code == 0, r.output
    ops = [c[0] for c in calls]
    assert ops.index("pause") < ops.index("kickstart") < ops.index("resume"), calls
    pause_args = next(c[1] for c in calls if c[0] == "pause")
    assert Path(pause_args["root"]).resolve() == root.resolve()
    assert pause_args["seconds"] >= hub_mod.DEFAULT_KILL_GRACE_S


def test_daemon_restart_relaunch_survives_a_hub_that_is_down(root, monkeypatch):
    calls = _launchd_fakes(monkeypatch, stopped=True)
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: (_ for _ in ()).throw(ConnectionRefusedError()))
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart"])
    assert r.exit_code == 0, r.output
    assert ("kickstart", False) in calls


# ---- #s-4 the binary is the caller's, and never a dev tree ----------------------------------

def test_render_check_and_reinstall_take_the_callers_binary(root, monkeypatch):
    monkeypatch.setenv("RMX_BIN", "/env/bin/rmx")
    d = plistlib.loads(lc.render_plist(root, rmx="/given/bin/rmx"))
    assert d["ProgramArguments"][0] == "/given/bin/rmx"
    import inspect
    assert "rmx" in inspect.signature(lc.check).parameters
    assert "rmx" in inspect.signature(lc.reinstall).parameters


def _fake_binary(tmp_path: Path, *, dev_tree: bool) -> Path:
    from tests.fake_rmx import identity_binary
    return identity_binary(tmp_path, dev_tree=dev_tree)


def test_install_refuses_a_dev_tree_binary(root, tmp_path, monkeypatch):
    """Every launchd surface is faked here too: under mutation P4-G (the
    refusal removed) this test once installed a REAL LaunchAgent for its tmp
    root (bug-023) — a test must not be able to reach launchd even when the
    code under test is wrong."""
    dev = _fake_binary(tmp_path, dev_tree=True)
    ident = lc.binary_identity(str(dev))
    assert ident["dev_tree"] is True
    runs = []
    monkeypatch.setattr(lc, "plist_path", lambda r: tmp_path / "agents" / "x.plist")
    monkeypatch.setattr(lc, "LAUNCH_AGENTS_DIR", tmp_path / "agents")
    monkeypatch.setattr(lc, "_migrate_legacy", lambda r: False)
    monkeypatch.setattr(lc, "is_loaded", lambda r: False)
    monkeypatch.setattr(lc.subprocess, "run",
                        lambda cmd, **kw: runs.append(list(cmd)[:2])
                        or subprocess.CompletedProcess(cmd, 0, "", ""))
    with pytest.raises(RuntimeError, match="dev tree"):
        lc.install(root, rmx=str(dev))
    assert not (tmp_path / "agents" / "x.plist").exists(), "the plist was written before the refusal"
    assert runs == [], runs


def test_check_names_a_dev_tree_binary_without_writing(root, tmp_path, monkeypatch):
    dev = _fake_binary(tmp_path, dev_tree=True)
    monkeypatch.setattr(lc, "installed_flags", lambda r: {})
    monkeypatch.setattr(lc, "plist_path", lambda r: tmp_path / "x.plist")
    (tmp_path / "x.plist").write_bytes(b"<plist/>")
    ok, why = lc.check(root, rmx=str(dev))
    assert ok is False and "dev tree" in why, why
    assert (tmp_path / "x.plist").read_bytes() == b"<plist/>"


# ---- #m-5 the discovered pid is kept ---------------------------------------------------------

def test_stop_daemon_keeps_the_ping_discovered_pid_after_a_failed_grace(monkeypatch):
    from tests.test_hook_install_and_promote import _PingOnlyDaemon
    d = _PingOnlyDaemon(seeded=True)
    try:
        # the live process is one that IGNORES SIGTERM and keeps its
        # heartbeat fresh (working); the ping answers with its pid
        d.proc.kill(); d.proc.wait()
        d.proc = _draining_process(d.root, exit_after_term_s=0.0, heartbeat=True, ignore_term=True)
        d.pid = d.proc.pid
        # the pid file is stale; the ping carries the real pid
        dm.pid_path(d.root).write_text("999999")
        rep = {}
        t0 = time.monotonic()
        out = dm.stop_daemon(d.root, timeout=1.0, report=rep)
        assert out is False, rep
        assert rep.get("pid") == d.pid, rep
        assert str(rep.get("kill", "")).startswith("withheld"), rep
        assert d.proc.poll() is None
        assert time.monotonic() - t0 < 10.0
    finally:
        d.close()


# ---- #m-6 a beat that cannot write says so, once ---------------------------------------------

def test_heartbeat_touch_failure_is_logged_once_per_errno(tmp_path):
    root = tmp_path / "gone" / ".refmatrix"
    d = dm.Daemon(root)
    lines = []
    d._log = lambda m: lines.append(m)
    d._heartbeat_touch()
    d._heartbeat_touch()
    assert len(lines) == 1 and "heartbeat touch failed" in lines[0], lines
    root.mkdir(parents=True)
    d._heartbeat_touch()
    assert (root / "heartbeat").exists()
    assert len(lines) == 1, lines


def test_forced_install_stops_the_daemon_gracefully_before_the_bootout(root, monkeypatch, tmp_path):
    """`reinstall` on drift = `install(force=True)` = a bootout, which is
    launchd's SIGTERM + SIGKILL at the OLD plist's ExitTimeOut (5 s): the
    first relaunch-fleet on the new plists would have killed every draining
    daemon. The daemon is asked to stop with the grace first."""
    calls = []
    monkeypatch.setenv("RMX_BIN", "/usr/local/bin/rmx")
    monkeypatch.setattr(lc, "_refuse_dev_tree", lambda rmx: None)
    monkeypatch.setattr(lc, "_migrate_legacy", lambda r: False)
    monkeypatch.setattr(lc, "is_loaded", lambda r: True)
    monkeypatch.setattr(lc, "_wait_loaded", lambda r, *, expected, timeout=3.0: True)
    monkeypatch.setattr(lc, "_loaded_env_drift", lambda r, rendered: [])   # launchd's own view: faked
    monkeypatch.setattr(lc, "plist_path", lambda r: tmp_path / "x.plist")
    monkeypatch.setattr(lc, "LAUNCH_AGENTS_DIR", tmp_path)
    monkeypatch.setattr(lc.subprocess, "run",
                        lambda cmd, **kw: calls.append(("run", list(cmd)[:2]))
                        or subprocess.CompletedProcess(cmd, 0, "", ""))
    monkeypatch.setattr(dm, "graceful_stop",
                        lambda r, *, grace, report=None: calls.append(("graceful_stop", grace)) or True)
    lc.install(root, force=True)
    ops = [c[0] for c in calls]
    assert "graceful_stop" in ops, calls
    assert ops.index("graceful_stop") < ops.index("run"), calls      # the stop order before launchd's
    assert calls[ops.index("graceful_stop")][1] == lc.EXIT_TIMEOUT_S
    assert (tmp_path / "x.plist").exists()


def test_hub_plist_carries_the_exit_timeout_too(deployed_rmx):
    d = plistlib.loads(lc.render_hub_plist())
    assert d["ExitTimeOut"] == int(lc.EXIT_TIMEOUT_S)


def test_forced_hub_install_stops_the_hub_before_the_bootout(monkeypatch, tmp_path, deployed_rmx):
    """launchd SIGKILLed the hub at 04:26:17 (2026-09-15) on a `kickstart -k`
    — a forced reinstall boots it out the same way."""
    calls, st = _hub_install_fakes(monkeypatch, tmp_path)
    seen = []
    real_rpc = hub_mod.rpc
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: seen.append(op) or real_rpc(op, args, **kw))
    lc.install_hub(force=True)
    assert "stop" in seen, seen
    first_run_phase = calls[0][1]
    assert calls[0][0][1] == "bootout" and first_run_phase == "loaded", calls   # the stop op came before launchd's signal


def _hub_install_fakes(monkeypatch, tmp_path, *, unload_polls=2, vanish_after_bootstrap=False):
    """launchd as a state machine: loaded → (bootout) unloading for
    `unload_polls` reads → unloaded → (bootstrap) loaded again; with
    `vanish_after_bootstrap` the label reads loaded once and is then gone —
    the live 05:27:46 race (bug-022)."""
    calls = []
    st = {"phase": "loaded", "polls": 0, "vanished": False}

    def hub_is_loaded():
        if st["phase"] == "unloading":
            st["polls"] += 1
            if st["polls"] >= unload_polls:
                st["phase"] = "unloaded"
            return st["phase"] != "unloaded"
        if st["phase"] == "loaded-again" and vanish_after_bootstrap and not st["vanished"]:
            st["vanished"] = True
            st["phase"] = "unloaded"
            return True
        return st["phase"] in ("loaded", "loaded-again")

    def run(cmd, **kw):
        cmd = list(cmd)
        calls.append((cmd[:2], st["phase"]))
        if "bootout" in cmd:
            st["phase"] = "unloading"
        if "bootstrap" in cmd:
            st["phase"] = "loaded-again"
        return subprocess.CompletedProcess(cmd, 0, "", "")

    stopped = {"v": False}

    def rpc(op, args=None, *, timeout=30.0):
        if op == "stop":
            stopped["v"] = True; return {"ok": True}
        if stopped["v"]:
            raise ConnectionRefusedError()
        return {"ok": True}
    # RMX_BIN comes from the `deployed_rmx` fixture every caller takes: a binary that
    # answers `dev_tree: false`, its identity cached before `subprocess.run` is faked below.
    assert lc.binary_identity(os.environ["RMX_BIN"]).get("dev_tree") is False, \
        "_hub_install_fakes needs the deployed_rmx fixture"
    monkeypatch.setattr(lc, "hub_is_loaded", hub_is_loaded)
    monkeypatch.setattr(lc, "hub_plist_path", lambda: tmp_path / "hub.plist")
    monkeypatch.setattr(lc, "LAUNCH_AGENTS_DIR", tmp_path)
    monkeypatch.setattr(lc.subprocess, "run", run)
    monkeypatch.setattr(hub_mod, "rpc", rpc)
    monkeypatch.setattr(lc, "HUB_SETTLE_S", 0.0, raising=False)
    monkeypatch.setattr(lc, "BOOTOUT_WAIT_S", 2.0)
    return calls, st


def test_forced_hub_install_bootstraps_only_after_the_domain_released_the_label(monkeypatch, tmp_path, deployed_rmx):
    calls, st = _hub_install_fakes(monkeypatch, tmp_path, unload_polls=3)
    lc.install_hub(force=True)
    boots = [c for c in calls if "bootstrap" in c[0]]
    assert boots and boots[0][1] == "unloaded", calls
    assert (tmp_path / "hub.plist").exists()


def test_forced_hub_install_refuses_to_rewrite_while_the_old_job_is_still_loaded(monkeypatch, tmp_path, deployed_rmx):
    calls, st = _hub_install_fakes(monkeypatch, tmp_path, unload_polls=10 ** 9)
    monkeypatch.setattr(lc, "BOOTOUT_WAIT_S", 0.5)
    with pytest.raises(RuntimeError, match="did not unload"):
        lc.install_hub(force=True)
    assert not (tmp_path / "hub.plist").exists()
    assert not any("bootstrap" in c[0] for c in calls), calls


def test_forced_hub_install_bootstraps_again_when_the_label_vanishes_after_the_bootstrap(monkeypatch, tmp_path, deployed_rmx):
    """The live race: `launchctl print` said loaded right after the
    bootstrap, and a second later the label was gone (the late bootout
    completing). The settle re-check catches it and bootstraps once more."""
    calls, st = _hub_install_fakes(monkeypatch, tmp_path, vanish_after_bootstrap=True)
    lc.install_hub(force=True)
    boots = [c for c in calls if "bootstrap" in c[0]]
    assert len(boots) == 2, calls
    assert lc.hub_is_loaded()


# ---- folded from test_plan5_remedy.py: bsd-plan5-r2 remedy (round 3 of plan 5). -----------------

REPO = Path(__file__).resolve().parents[1]
GMD = "---\ngmd: \"0.1\"\nid: {id}\ntitle: t\ntags: [x]\n---\n\n# T {{#root}}\n\n{body}\n"


def _seeded_root() -> tuple[Path, Path]:
    """A real initialised store on a short /tmp path (unix-socket length)."""
    base = Path(rmx_sandbox.short_root("rmxb-"))
    root = base / ".refmatrix"
    s = Store(root); s.init(); s.close()
    return base, root


def _slot_stat(root: Path) -> dict:
    return {p.name: (p.stat().st_mtime_ns, p.stat().st_size)
            for p in root.glob("catalog*.duckdb")}


def _child(*argv_tail: str) -> subprocess.Popen:
    """A real live process; argv decides whether it looks like an rmx daemon.
    Waits for the interpreter to exec: the venv launcher's argv[0] lives under
    the repo path (`.../refmatrix/.venv-eval/...`) for a moment, and `ps`
    would report that as rmx."""
    p = subprocess.Popen([sys.executable, "-c",
                          "import sys,time; print('ready', flush=True); time.sleep(300)",
                          *argv_tail], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    assert p.stdout.readline().strip() == "ready"
    return p


class _BootingDaemon:
    """serve_forever's boot window: pid file written, Store open, socket NOT
    bound yet. The pid is a real process whose argv names rmx, as the
    supervised daemon's does (`.../bin/rmx daemon start --no-detach`)."""

    def __init__(self):
        self.base, self.root = _seeded_root()
        self.proc = _child("rmx", "daemon", "start")
        dm.pid_path(self.root).write_text(str(self.proc.pid))
        assert not dm.socket_path(self.root).exists()

    def close(self):
        self.proc.kill(); self.proc.wait()
        shutil.rmtree(self.base, ignore_errors=True)


@pytest.fixture
def booting():
    d = _BootingDaemon()
    try:
        yield d
    finally:
        d.close()


# ---- #b-1-r2 ---------------------------------------------------------------

def test_booting_daemon_is_busy_not_absent(booting):
    st = discovery.daemon_status(booting.root, retries=0)
    assert st["up"] is False and st["busy"] is True and st["pid"] == booting.proc.pid, st
    assert st["socket"] is False


def test_write_control_point_refuses_a_booting_daemon(booting, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: booting.root)
    before = _slot_stat(booting.root)
    assert before, "fixture must be seeded"
    with pytest.raises(click.ClickException, match="busy"):
        cli_mod._store(write=True)
    memdir = booting.base / "mem"; memdir.mkdir()
    (memdir / "m.md").write_text(GMD.format(id="m", body="x"))
    out = cli_mod._sync_memory_dir(memdir)
    assert out["error"] and "busy" in out["error"] and f"pid={booting.proc.pid}" in out["error"], out
    assert _slot_stat(booting.root) == before, "the slot was written under a booting daemon"


def test_stale_pid_reused_by_a_foreign_process_is_absent():
    base, root = _seeded_root()
    proc = _child("not-a-daemon")
    try:
        dm.pid_path(root).write_text(str(proc.pid))
        st = discovery.daemon_status(root, retries=0)
        assert st["busy"] is False and st["up"] is False, st
        proc.kill(); proc.wait()
        st = discovery.daemon_status(root, retries=0)
        assert st["busy"] is False and st["up"] is False, st
    finally:
        if proc.poll() is None:
            proc.kill(); proc.wait()
        shutil.rmtree(base, ignore_errors=True)


def test_pid_is_rmx_treats_a_permission_denied_pid_as_existing(monkeypatch):
    """A pid we may not signal EXISTS (another user's daemon on a shared
    store): the safe direction is to let `ps` decide, not to call it absent
    (bsd-plan5-r3 #m-1 — the one branch that went the other way)."""
    import subprocess as _sp

    def kill(pid, sig):
        raise PermissionError("not ours")
    monkeypatch.setattr(discovery.os, "kill", kill)
    monkeypatch.setattr(_sp, "run", lambda *a, **kw: _sp.CompletedProcess(a[0], 0, "/x/bin/rmx daemon start\n", ""))
    assert discovery.pid_is_rmx(4242) is True
    monkeypatch.setattr(_sp, "run", lambda *a, **kw: _sp.CompletedProcess(a[0], 0, "/usr/sbin/cupsd\n", ""))
    assert discovery.pid_is_rmx(4242) is False


def test_pid_is_rmx_reads_the_process_command_line():
    a = _child("rmx", "daemon", "start"); b = _child("something-else")
    try:
        assert discovery.pid_is_rmx(a.pid) is True
        assert discovery.pid_is_rmx(b.pid) is False
    finally:
        for p in (a, b):
            p.kill(); p.wait()
    assert discovery.pid_is_rmx(a.pid) is False   # gone → not rmx


def test_daemon_status_command_says_starting_for_a_booting_daemon(booting, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: booting.root)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "status"])
    assert "busy" in r.output and "stale" not in r.output, r.output
    assert f"pid={booting.proc.pid}" in r.output


# ---- #s-4-r2: the silent-socket case on a SEEDED store -----------------------

def test_silent_daemon_on_a_seeded_store_leaves_the_slot_untouched(monkeypatch):
    from tests.test_hook_install_and_promote import _SilentDaemon
    d = _SilentDaemon(seeded=True)
    try:
        before = _slot_stat(d.root)
        assert before, "seeded fixture has catalog files"
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        memdir = d.base / "mem"; memdir.mkdir()
        (memdir / "m.md").write_text(GMD.format(id="m", body="x"))
        out = cli_mod._sync_memory_dir(memdir)
        assert out["error"] and "busy" in out["error"], out
        with pytest.raises(click.ClickException, match="busy"):
            cli_mod._store(write=True)
        assert _slot_stat(d.root) == before
    finally:
        d.close()


# ---- #m-5-r2: wording ---------------------------------------------------------

def test_busy_message_says_retry_once(booting, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: booting.root)
    with pytest.raises(click.ClickException) as ei:
        cli_mod._store(write=True)
    assert str(ei.value).count("retry shortly") == 1, str(ei.value)
    memdir = booting.base / "mem2"; memdir.mkdir()
    (memdir / "m.md").write_text(GMD.format(id="m", body="x"))
    out = cli_mod._sync_memory_dir(memdir)
    assert out["error"].count("retry shortly") == 1, out["error"]


# ---- #b-2-r2 / #s-3-r2: the alias is back, thin, and the compiler is loud ----

def test_sync_disk_is_a_thin_alias_of_the_bridge(tmp_path, monkeypatch):
    """No daemon at all → the bridge runs in-process; the row lands; the old
    --mtype/--dry-run knobs are gone."""
    root = tmp_path / ".refmatrix"
    s = Store(root); s.init(); s.close()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    memdir = tmp_path / "mem"; memdir.mkdir()
    (memdir / "alias_row.md").write_text(GMD.format(id="alias_row", body="hello"))
    r = CliRunner().invoke(cli_mod.main, ["memory", "sync-disk", str(memdir)])
    assert r.exit_code == 0, r.output
    s = Store(root)
    try:
        assert s.get_entity("memory", "alias_row") is not None
    finally:
        s.close()
    for bad in (["--mtype", "x"], ["--dry-run"]):
        r = CliRunner().invoke(cli_mod.main, ["memory", "sync-disk", *bad, str(memdir)])
        assert r.exit_code == 2, (bad, r.output)


def test_sync_disk_alias_fails_loud_when_the_bridge_fails(booting, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: booting.root)
    memdir = booting.base / "mem3"; memdir.mkdir()
    (memdir / "m.md").write_text(GMD.format(id="m", body="x"))
    r = CliRunner().invoke(cli_mod.main, ["memory", "sync-disk", str(memdir)])
    assert r.exit_code != 0 and "busy" in r.output, r.output


def _fake_rmx(bin_dir: Path, *, ingest_exit: int) -> Path:
    """A PATH shim standing in for `rmx`: records argv, fails the bridge step
    on demand, answers the list/get calls with nothing."""
    log = bin_dir / "calls.log"
    sh = bin_dir / "rmx"
    sh.write_text(textwrap.dedent(f"""\
        #!/bin/sh
        echo "$@" >> "{log}"
        case "$1" in
          ingest-gmd) echo "bridge said no" >&2; exit {ingest_exit} ;;
          memory) exit 0 ;;
        esac
        exit 0
        """))
    sh.chmod(sh.stat().st_mode | stat.S_IEXEC)
    return log


def _compiler_copy(tmp_path: Path) -> Path:
    proj = tmp_path / "proj"
    (proj / ".claude" / "p20-0" / "guardrails").mkdir(parents=True)
    shutil.copy(REPO / ".claude" / "p20-0" / "compile_guardrails.py",
                proj / ".claude" / "p20-0" / "compile_guardrails.py")
    (proj / ".claude" / "p20-0" / "guardrails" / "g.md").write_text("# g\n")
    return proj


def test_compile_guardrails_seeds_via_the_bridge_and_fails_when_it_fails(tmp_path):
    proj = _compiler_copy(tmp_path)
    bin_dir = tmp_path / "bin"; bin_dir.mkdir()
    env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}")
    script = proj / ".claude" / "p20-0" / "compile_guardrails.py"

    log = _fake_rmx(bin_dir, ingest_exit=2)
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env)
    calls = log.read_text()
    assert calls.startswith("ingest-gmd --as-memory "), calls
    assert "sync-disk" not in calls
    assert r.returncode != 0, r.stdout + r.stderr
    assert "bridge said no" in r.stderr and "ingest-gmd" in r.stderr

    log.unlink()
    _fake_rmx(bin_dir, ingest_exit=0)
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "memory sync-disk" not in script.read_text()


def test_session_start_guardrail_entry_is_not_silenced(tmp_path):
    from refmatrix.hooks import _claude_hook_block
    proj = _compiler_copy(tmp_path)
    block = _claude_hook_block(proj / ".refmatrix", project_root=proj)
    cmds = [h["command"] for e in block["hooks"]["SessionStart"] for h in e["hooks"]]
    guard = [c for c in cmds if "compile_guardrails.py" in c]
    assert len(guard) == 1, cmds
    assert "|| true" not in guard[0], guard[0]
    # the script's own stdout/stderr/exit reach the session; only `command -v` is quiet
    assert guard[0].rstrip().endswith('compile_guardrails.py"; fi'), guard[0]
    # absent p20-0 dir → exit 0 (the guard is a plain `if`), present → the script's exit
    assert guard[0].lstrip().startswith("if [ -d")
