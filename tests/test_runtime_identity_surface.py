"""plan-1 task 1.1 — the runtime identity is visible where operators look:
`rmx version -v`, `rmx daemon status`, the daemon's ping, `rmx hub status`."""
from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as daemon_mod
from refmatrix import upgrade as up
import json
import subprocess
import pytest
from refmatrix import hub as hub_mod
from tests.test_upgrade import _fake_tree, _fake_venv, _init_repo, _bump, _git


def _ident(dev_tree: bool) -> dict:
    return {"version": "9.9.9", "import_path": Path("/x/src/refmatrix/__init__.py"),
            "code_root": Path("/x"), "venv_tree": Path("/y") if dev_tree else Path("/x"),
            "editable_target": Path("/x/src"), "dev_tree": dev_tree}


def test_version_verbose_prints_code_path_and_dev_tree_flag(monkeypatch):
    monkeypatch.setattr(up, "runtime_identity", lambda **kw: _ident(True))
    out = CliRunner().invoke(cli_mod.main, ["version", "-v"]).output
    assert "code: /x/src/refmatrix/__init__.py" in out
    assert "DEV TREE" in out


def test_version_verbose_clean(monkeypatch):
    monkeypatch.setattr(up, "runtime_identity", lambda **kw: _ident(False))
    out = CliRunner().invoke(cli_mod.main, ["version", "-v"]).output
    assert "code:" in out and "DEV TREE" not in out


def test_daemon_ping_carries_code_path_and_dev_tree(tmp_path, monkeypatch):
    # identity is cached per process (a health probe must not glob
    # site-packages); reset the cache so the patched identity is what gets
    # computed for this test
    monkeypatch.setattr(daemon_mod, "_PROCESS_IDENTITY", None)
    monkeypatch.setattr(up, "runtime_identity", lambda **kw: _ident(True))

    class D:  # the ping op only touches root + store
        root = tmp_path
        store = None
    res = daemon_mod._op_ping(D(), {})
    assert res["code_path"] == "/x/src/refmatrix/__init__.py"
    assert res["dev_tree"] is True


def test_daemon_status_shows_the_daemons_code_path(tmp_path, monkeypatch):
    """Status reports what the DAEMON imported (its ping), not what the CLI
    imported — they are separate processes."""
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path)
    monkeypatch.setattr(daemon_mod, "read_pid", lambda root: 4242)
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {
        "ok": True, "result": {"pid": 4242, "version": "9.9.9",
                                "code_path": "/dev/src/refmatrix/__init__.py", "dev_tree": True}})
    out = CliRunner().invoke(cli_mod.main, ["daemon", "status"]).output
    assert "code: /dev/src/refmatrix/__init__.py" in out
    assert "DEV TREE" in out


def test_hub_queue_rows_carry_dev_tree(monkeypatch):
    from refmatrix import hub as hub_mod
    monkeypatch.setattr(hub_mod, "_daemon_identity", lambda root: {"dev_tree": True, "code_path": "/dev/x"})
    rows = hub_mod._annotate_identity([{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 0}])
    assert rows[0]["dev_tree"] is True and rows[0]["code_path"] == "/dev/x"


# ---- folded from test_plan1_remedy.py: plan-1 remediation (ch-bsd bsd-plan1-deploy-runtime-cabce24: #b-1, #b-2, 

# ---- #b-1 the queues alert gates on dev_tree ------------------------------

def test_queue_row_is_hot_on_dev_tree():
    assert hub_mod._queue_row_is_hot({"daemon_up": True, "stale_files": 0, "dev_tree": True})
    assert not hub_mod._queue_row_is_hot({"daemon_up": True, "stale_files": 0, "dev_tree": False})
    assert hub_mod._queue_row_is_hot({"daemon_up": True, "stale_files": 3})


def test_gather_queues_carries_identity_end_to_end(tmp_path, monkeypatch):
    """The wiring, not a dict copy: discover → stats → ping → row."""
    root = tmp_path / "p" / ".refmatrix"; root.mkdir(parents=True)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [root])
    monkeypatch.setattr("refmatrix.discovery.daemon_status", lambda r: {"up": True, "pid": 1})
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda r: "p")

    def fake_call(r, op, args=None, timeout=0.0, retries=2, **kw):
        if op == "stats":
            return {"ok": True, "result": {"stale_files": [], "health": {}}}
        if op == "ping":
            return {"ok": True, "result": {"pid": 1, "version": "9.9.9",
                                          "code_path": "/dev/src/refmatrix/__init__.py",
                                          "dev_tree": True}}
        return {"ok": False}
    monkeypatch.setattr(daemon_mod, "call", fake_call)
    rows = hub_mod.Hub._gather_queues(None)
    assert rows[0]["dev_tree"] is True and rows[0]["code_path"].startswith("/dev/")
    assert any(hub_mod._queue_row_is_hot(r) for r in rows)


# ---- #b-2 upgrade refuses in the incident state, on every path -----------

def test_upgrade_refuses_when_this_interpreter_runs_a_dev_tree(tmp_path, monkeypatch):
    deploy = tmp_path / "deploy"; _init_repo(deploy, "0.1.0")
    monkeypatch.setattr(up, "runtime_identity", lambda **kw: {
        "version": "0.1.0", "import_path": Path("/dev/src/refmatrix/__init__.py"),
        "code_root": Path("/dev"), "venv_tree": deploy, "editable_target": Path("/dev/src"),
        "dev_tree": True})
    with pytest.raises(up.UpgradeError, match="DEV TREE|dev tree"):
        up.upgrade(root=deploy, check=True)
    with pytest.raises(up.UpgradeError, match="DEV TREE|dev tree"):
        up.upgrade(root=deploy, install_fn=lambda r, log=print: None, restart_fn=lambda r, log=print: True)


@pytest.mark.usefixtures("deployed_rmx")
def test_upgrade_verifies_editable_on_the_already_up_to_date_path(tmp_path):
    """2026-09-14 state: the deploy tree WAS at master's sha; only the .pth
    was wrong. 'already up to date' must still verify the venv."""
    deploy = tmp_path / "deploy"; _init_repo(deploy, "0.1.0")
    (deploy / "src" / "refmatrix").mkdir(parents=True)
    dev = tmp_path / "dev"
    subprocess.run(["git", "clone", "-q", str(deploy), str(dev)], check=True)
    _fake_venv(deploy, dev / "src")             # wrong target, same head
    with pytest.raises(up.UpgradeError, match="editable target"):
        up.upgrade(root=deploy, from_dev=dev, install_fn=lambda r, log=print: None,
                   restart_fn=lambda r, log=print: True)


def test_editable_marker_present_but_unreadable_fails_loud(tmp_path):
    deploy = _fake_tree(tmp_path, "deploy")
    sp = deploy / ".venv" / "lib" / "python3.14" / "site-packages"; sp.mkdir(parents=True)
    (sp / "__editable__.refmatrix-0.0.0.pth").write_text("import __editable___refmatrix_finder\n")
    with pytest.raises(up.UpgradeError, match="unreadable|finder"):
        up.verify_editable(deploy)


@pytest.mark.usefixtures("deployed_rmx")
def test_daemon_restart_relaunch_fails_on_code_path_mismatch(tmp_path, monkeypatch):
    """The documented deploy path is ff + `daemon restart --relaunch`; it must
    compare what the NEW daemon imports with what this CLI imports."""
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    (tmp_path / ".refmatrix").mkdir()
    monkeypatch.setattr("refmatrix.launchctl.is_loaded", lambda root: False)
    monkeypatch.setattr(daemon_mod, "stop_daemon", lambda root, **kw: True)
    monkeypatch.setattr(daemon_mod, "spawn_daemon", lambda root, **kw: 4243)
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)
    from refmatrix import __version__
    seq = iter([(4242, __version__), (4243, __version__), (4243, __version__), (4243, __version__)])
    monkeypatch.setattr(daemon_mod, "served_identity", lambda root, timeout=1.0: next(seq))
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {
        "ok": True, "result": {"pid": 4243, "version": __version__,
                                "code_path": "/somewhere/else/refmatrix/__init__.py"}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0
    assert "code path" in r.output.lower() or "code_path" in r.output


# ---- #s-3 / #s-4 hub status distinguishes unknown; hub reports itself -----

def test_daemon_identity_marks_unknown_not_clean(monkeypatch):
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {
        "ok": True, "result": {"pid": 1, "version": "0.65.0"}})
    ident = hub_mod._daemon_identity(Path("/x"))
    assert ident.get("unknown") is True and ident.get("version") == "0.65.0"


def test_hub_status_renders_unverified_and_hub_identity(monkeypatch):
    monkeypatch.setattr(hub_mod, "status", lambda: {
        "running": True, "pid": 7, "port": 7777, "registry_size": 2,
        "version": "9.9.9", "code_path": "/deploy/src/refmatrix/__init__.py", "dev_tree": False})
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None: {"ok": True, "result": {"health": {
        "/a/very/long/store/path/for/wrapping/.refmatrix": {"history": [{"up": True}], "policy": "auto", "restart_count": 0},
        "/b/.refmatrix": {"history": [{"up": True}], "policy": "auto", "restart_count": 0},
    }}})
    monkeypatch.setattr(hub_mod, "_daemon_identity", lambda root: (
        {"unknown": True, "version": "0.65.0"} if str(root).startswith("/a")
        else {"code_path": "/dev/x", "dev_tree": True}))
    # bug-294: narrow tty must not split the store path
    out = CliRunner().invoke(cli_mod.main, ["hub", "status"], env={"COLUMNS": "40"}).output
    assert "/a/very/long/store/path/for/wrapping/.refmatrix" in out
    assert "UNVERIFIED" in out and "0.65.0" in out
    assert "DEV TREE" in out
    assert "code: /deploy/src/refmatrix/__init__.py" in out


def test_hub_info_carries_identity(monkeypatch):
    class FakeHub:
        port = 7777
        _http_sock = None              # task 24.3 R1: hub_info reports the HTTP socket
        _http_error = None
        class watchdog: interval = 5
    monkeypatch.setattr("refmatrix.discovery.load_registry", lambda: {})
    info = hub_mod.Hub._op_hub_info(FakeHub(), {})
    assert "code_path" in info and "dev_tree" in info and "version" in info


# ---- #m-7 identity computed once, ping never fails because of it ----------

def test_ping_uses_cached_identity(monkeypatch, tmp_path):
    daemon_mod._process_identity()               # populate the per-process cache once
    def boom(**kw):
        raise RuntimeError("must not be called per ping")
    monkeypatch.setattr(up, "runtime_identity", boom)
    class D:
        root = tmp_path
        store = None
    res = daemon_mod._op_ping(D(), {})
    assert "code_path" in res and "dev_tree" in res


# ---- round 2 (bsd-plan1-r2): the relaunch guard must fire in the incident state ----

def _relaunch_env(monkeypatch, tmp_path, *, cli_ident, ping_result):
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    (tmp_path / ".refmatrix").mkdir(exist_ok=True)
    monkeypatch.setattr("refmatrix.launchctl.is_loaded", lambda root: False)
    monkeypatch.setattr(daemon_mod, "stop_daemon", lambda root, **kw: True)
    monkeypatch.setattr(daemon_mod, "spawn_daemon", lambda root, **kw: 4243)
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)
    from refmatrix import __version__
    seq = iter([(4242, __version__)] + [(4243, __version__)] * 6)
    monkeypatch.setattr(daemon_mod, "served_identity", lambda root, timeout=1.0: next(seq))
    monkeypatch.setattr(up, "runtime_identity", lambda **kw: cli_ident)
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: ping_result)


def test_relaunch_fails_when_cli_and_daemon_both_run_a_dev_tree(tmp_path, monkeypatch):
    """The 2026-09-14 state: every plist runs ~/bin/rmx, the same venv/.pth as
    the CLI, so BOTH import the dev tree — paths match. The guard must look at
    dev_tree on both sides, not only compare paths."""
    from refmatrix import __version__
    dev = "/dev/src/refmatrix/__init__.py"
    ident = {"version": __version__, "import_path": Path(dev), "code_root": Path("/dev"),
             "venv_tree": Path("/deploy"), "editable_target": Path("/dev/src"), "dev_tree": True}
    _relaunch_env(monkeypatch, tmp_path, cli_ident=ident, ping_result={
        "ok": True, "result": {"pid": 4243, "version": __version__, "code_path": dev, "dev_tree": True}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0
    assert "DEV TREE" in r.output


def test_relaunch_fails_when_the_daemons_code_path_cannot_be_read(tmp_path, monkeypatch):
    """A ping without code_path (or a ping error) is not 'verified'."""
    from refmatrix import __version__
    ident = {"version": __version__, "import_path": Path("/deploy/src/refmatrix/__init__.py"),
             "code_root": Path("/deploy"), "venv_tree": Path("/deploy"),
             "editable_target": Path("/deploy/src"), "dev_tree": False}
    _relaunch_env(monkeypatch, tmp_path, cli_ident=ident, ping_result={
        "ok": True, "result": {"pid": 4243, "version": __version__}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0
    assert "code path" in r.output.lower()


def test_queue_alert_once_publishes_on_dev_tree(monkeypatch):
    published = []
    class FakeBus:
        def refinement_queue(self, status): return []
        def publish(self, channel, payload, *, sender, mtype): published.append((channel, payload, sender, mtype))
    class FakeHub:
        bus = FakeBus()
        def _gather_queues(self):
            return [{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 0, "dev_tree": True}]
    hub_mod.Hub._queue_alert_once(FakeHub())
    assert published and published[0][0] == "global:queues"
    assert published[0][1]["queues"][0]["dev_tree"] is True
    published.clear()
    class QuietHub(FakeHub):
        def _gather_queues(self):
            return [{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 0, "dev_tree": False}]
    hub_mod.Hub._queue_alert_once(QuietHub())
    assert published == []


def test_unknown_identity_row_is_hot():
    assert hub_mod._queue_row_is_hot({"daemon_up": True, "stale_files": 0, "identity": "unknown"})


# ---- round 3 (bsd-plan1-r3): identity_error is unknown; ping errors are loud ----

def test_relaunch_fails_when_the_ping_itself_raises(tmp_path, monkeypatch):
    """#m-3-r3: the exception branch, not only the missing-field branch."""
    from refmatrix import __version__
    ident = {"version": __version__, "import_path": Path("/deploy/src/refmatrix/__init__.py"),
             "code_root": Path("/deploy"), "venv_tree": Path("/deploy"),
             "editable_target": Path("/deploy/src"), "dev_tree": False}
    _relaunch_env(monkeypatch, tmp_path, cli_ident=ident, ping_result=None)

    def boom(root, op, args=None, **kw):
        raise OSError("socket reset")
    monkeypatch.setattr(daemon_mod, "call", boom)
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0
    assert "cannot be read" in r.output


def test_relaunch_fails_when_the_daemon_could_not_compute_its_identity(tmp_path, monkeypatch):
    """#m-4-r3: a ping carrying `identity_error` is the daemon saying "I do
    not know which tree I run"; the guard must not treat its fallback
    code_path/dev_tree=False as verified."""
    from refmatrix import __version__
    p = "/deploy/src/refmatrix/__init__.py"
    ident = {"version": __version__, "import_path": Path(p),
             "code_root": Path("/deploy"), "venv_tree": Path("/deploy"),
             "editable_target": Path("/deploy/src"), "dev_tree": False}
    _relaunch_env(monkeypatch, tmp_path, cli_ident=ident, ping_result={
        "ok": True, "result": {"pid": 4243, "version": __version__, "code_path": p,
                               "dev_tree": False, "identity_error": "no pth"}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0
    assert "identity" in r.output.lower() and "no pth" in r.output


def test_daemon_identity_with_identity_error_is_unknown(monkeypatch):
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {
        "ok": True, "result": {"version": "9.9.9", "code_path": "/x/refmatrix/__init__.py",
                               "dev_tree": False, "identity_error": "boom"}})
    ident = hub_mod._daemon_identity(Path("/r"))
    assert ident.get("unknown") is True
    assert ident.get("version") == "9.9.9"
    assert "boom" in (ident.get("error") or "")
    rows = hub_mod._annotate_identity([{"root": "/r", "daemon_up": True}])
    assert rows[0]["identity"] == "unknown"
    assert hub_mod._queue_row_is_hot({**rows[0], "stale_files": 0})


def test_daemon_status_flags_identity_error_as_unverified(tmp_path, monkeypatch):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)
    monkeypatch.setattr(daemon_mod, "read_pid", lambda root: 4242, raising=False)
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {
        "ok": True, "result": {"pid": 4242, "version": "9.9.9", "uptime_s": 1,
                               "code_path": "/x/refmatrix/__init__.py", "dev_tree": False,
                               "identity_error": "boom"}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "status"])
    assert r.exit_code == 0, r.output
    assert "UNVERIFIED" in r.output and "boom" in r.output


def test_queue_alert_once_reports_whether_it_published(monkeypatch):
    class FakeBus:
        def __init__(self): self.published = []
        def refinement_queue(self, status): return []
        def publish(self, channel, payload, *, sender, mtype): self.published.append(channel)
    class HotHub:
        bus = FakeBus()
        def _gather_queues(self):
            return [{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 2}]
    class ColdHub:
        bus = FakeBus()
        def _gather_queues(self):
            return [{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 0}]
    assert hub_mod.Hub._queue_alert_once(HotHub()) is True
    assert hub_mod.Hub._queue_alert_once(ColdHub()) is False


# ---- round 4 (bsd-plan1-r4 #b-1-r4): the field must cross the wire -------------

def test_real_ping_carries_identity_error_and_every_consumer_sees_unknown(monkeypatch, tmp_path):
    """The r3 readers were tested against hand-written ping results while
    `_op_ping` dropped the field. Produce it the way production does: the
    real `_process_identity()` with `runtime_identity` raising, the real
    `_op_ping`, and the real consumers fed that exact result."""
    from refmatrix import upgrade as _up
    monkeypatch.setattr(daemon_mod, "_PROCESS_IDENTITY", None)
    def boom(**kw):
        raise RuntimeError("no pth")
    monkeypatch.setattr(_up, "runtime_identity", boom)
    d = daemon_mod.Daemon(tmp_path / ".refmatrix")
    res = daemon_mod._op_ping(d, {})
    assert res.get("identity_error") == "no pth"
    assert res["dev_tree"] is False and res["code_path"]
    # hub → daemon: the row is unknown (hot), not verified-clean
    monkeypatch.setattr(daemon_mod, "call", lambda root, op, args=None, **kw: {"ok": True, "result": res})
    ident = hub_mod._daemon_identity(Path("/r"))
    assert ident.get("unknown") is True and "no pth" in ident.get("error", "")
    # relaunch guard: not verified
    from refmatrix import __version__
    ident_cli = {"version": __version__, "import_path": Path(res["code_path"]),
                 "code_root": Path("/deploy"), "venv_tree": Path("/deploy"),
                 "editable_target": Path("/deploy/src"), "dev_tree": False}
    _relaunch_env(monkeypatch, tmp_path, cli_ident=ident_cli,
                  ping_result={"ok": True, "result": {**res, "pid": 4243, "version": __version__}})
    r = CliRunner().invoke(cli_mod.main, ["daemon", "restart", "--relaunch", "--standalone"])
    assert r.exit_code != 0 and "no pth" in r.output
    monkeypatch.setattr(daemon_mod, "_PROCESS_IDENTITY", None)


def test_hub_status_flags_the_hubs_own_identity_error(monkeypatch):
    """#b-1-r4 second half: the hub's own `identity_error` reaches the CLI
    through hub_info but was never rendered."""
    monkeypatch.setattr(hub_mod, "status", lambda: {
        "running": True, "pid": 1, "port": 7777, "registry_size": 0, "sock": "/s", "home": "/h",
        "version": "9.9.9", "code_path": "/x/refmatrix/__init__.py", "dev_tree": False,
        "identity_error": "hub pth missing"})
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: {"ok": True, "result": {"health": {}}})
    r = CliRunner().invoke(cli_mod.main, ["hub", "status"])
    assert r.exit_code == 0, r.output
    assert "UNVERIFIED" in r.output and "hub pth missing" in r.output


def test_hub_queues_reports_a_busy_fleet_instead_of_a_traceback(monkeypatch, tmp_path):
    """#s-2-r4: live, `rmx hub queues` printed a 40-line TimeoutError
    traceback while one daemon held its store for 30 s."""
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    monkeypatch.setattr(hub_mod, "is_running", lambda: True)
    def slow(op, args=None, **kw):
        raise TimeoutError("timed out")
    monkeypatch.setattr(hub_mod, "rpc", slow)
    r = CliRunner().invoke(cli_mod.main, ["hub", "queues"])
    assert r.exit_code != 0
    assert "Traceback" not in r.output
    assert "timed out" in r.output and "busy" in r.output.lower()


def test_gather_queues_skips_the_identity_ping_when_the_status_call_failed(monkeypatch, tmp_path):
    """#s-2-r4: per-root work is capped — no 2 s identity ping on a root
    whose 10 s status call already failed."""
    root = tmp_path / "p" / ".refmatrix"; root.mkdir(parents=True)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [root])
    monkeypatch.setattr("refmatrix.discovery.daemon_status", lambda r, **kw: {"up": True, "pid": 1, "busy": False})
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda r: "p")
    calls = []
    def call(r, op, args=None, **kw):
        calls.append(op)
        raise TimeoutError("timed out")
    monkeypatch.setattr(daemon_mod, "call", call)
    hub = hub_mod.Hub.__new__(hub_mod.Hub)
    rows = hub_mod.Hub._gather_queues(hub)
    assert rows and rows[0]["daemon_up"] is True
    assert "ping" not in calls, calls
    assert rows[0].get("identity") == "unknown"
