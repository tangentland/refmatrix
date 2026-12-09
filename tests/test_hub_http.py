"""Task 24.3 (plan-24, the mod): the hub serves the mod's global tier on `hub-http.sock` --
discovery (`rmx_discover`), global memory (`tier="both"` on the hub), the federated and bus verbs
(`tier="hub"`, dispatched in-process), and the 25 s synchronous rule for a global write.

RED tests from `workflow/finished/plans/plan-24-mod-transport-tasks/task-24.3-hub-http-discovery.md`
(`#acceptance` AC-1..AC-4, AC-6, AC-7, and R1/R3/R4/R5/R8 where the ACs leave them open). Written
2026-12-02 by red-243 BEFORE the build; the GREEN builder makes them pass and never edits them.
Each test names its AC; the E line each fails on at base is in
`workflow/implementation_summaries/task-24.3-red-notes.md`.

What is real. One hub runs IN-PROCESS (`Hub(port=0).run()` on a thread, headless: `fastapi` and
`uvicorn` are masked from `sys.modules`) under a short `RMX_HOME`, with its own REAL global daemon
(`ensure_global_daemon` spawns it) and the real `Bus`. The client is 24.2's `HttpUnixClient`
(`tests/http_unix_support.py`). The project stores discovery answers about are REAL daemons (24.2's
`HostDaemon`: up, SIGSTOPped = busy) and a real initialised store with no daemon (absent). The
scenarios that need their own hub (a clean shutdown, `RMX_HUB_HTTP=0`, an over-long socket path, a
held global daemon) run the hub as a CHILD process (`HubProc`), so two hubs never share one process's
`RMX_HOME`. Seams (process boundaries and one call-through observer) are registered in
`workflow/test_mock_registry.md` (task 24.3 row).

Budgets. Nothing sits out a production timeout except ONE test at the real default (the held global
promote, 25 s: `test_ac7_...default_budget...`); every other deadline is `deadline_s: 2`, and no test
asserts an upper bound on elapsed time.

AC-5 moved to the mod work with R6 (L361, Q137): no test here. R7's pool (`hub-verb`) has no AC and
no test: a hub-tier verb's thread cannot be seen without registering a fixture verb in the hub's own
process, which would change the process-wide verb registry and schema hash.
"""
from __future__ import annotations

import json
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py
from refmatrix import daemon as dm
from refmatrix import discovery
from refmatrix import hub as hub_mod
from refmatrix import verbs, verbs_host
from refmatrix.store import Store
from tests import mod_fixtures
from tests.held_writer import QUIET_ENV, HeldWriterDaemon
from tests.http_unix_support import HostDaemon, HttpUnixClient
from tests.task21_1_support import clean_env, run_rmx
from tests.timing import HANG_GUARD_S, wait_for

S = "S-red243"
HUB_HTTP = "hub-http.sock"
# The socket is bound by `Hub.run` right after `hub.sock`: by the time the hub answers ping this
# bounds a bind that already happened. Short on purpose, so a hub without the feature fails at
# once, naming the socket, instead of sitting out the hang guard.
BIND_WAIT_S = 5.0
REAL_GLOBAL_BUDGET_S = 25.0


# ================================================================================ helpers ===

def _flat(text: str) -> str:
    return " ".join(text.split())


def _ok(resp) -> dict:
    assert resp.status == 200, (resp.status, resp.raw[:600])
    body = resp.json
    assert body.get("ok") is True, body
    return body["result"]


def _err(resp, status: int, etype: str) -> dict:
    assert (resp.status, resp.type) == (status, etype), (resp.status, resp.raw[:600])
    return resp.error


def hub_client(home: Path) -> HttpUnixClient:
    """A client on `<home>/hub-http.sock`. Fails HERE, naming the socket, when the hub never
    bound it (a hub without the feature)."""
    p = Path(home) / HUB_HTTP
    wait_for(p.exists, timeout=BIND_WAIT_S, what=f"{HUB_HTTP} to be bound under {home}")
    return HttpUnixClient(p)


def rpc_at(home: Path, op: str, timeout: float = 10.0) -> dict:
    """One line-JSON op on the hub whose home is `home` (`hub.rpc` reads THIS process's home)."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(str(Path(home) / "hub.sock"))
        s.sendall((json.dumps({"op": op, "args": {}}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode())
    finally:
        s.close()


def stop_global_daemon(home: Path) -> None:
    """The global daemon a hub spawned lives on after the hub: stop it, or the run leaks it."""
    assert dm.stop_daemon(Path(home), timeout=15), f"the daemon at {home} did not stop"


# ================================================================== the hub as a child process ===

_HUB_CHILD = r'''
import sys
sys.modules["fastapi"] = None          # no `ui` extra: the hub is headless
sys.modules["uvicorn"] = None
from refmatrix import hub
hub.Hub(port=0).run()
'''


class HubProc:
    """`Hub(port=0).run()` as a child process under `home`, headless. `env` entries of None are
    removed from the child's environment (`clean_env`'s rule)."""

    def __init__(self, home: Path, **env):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.env = clean_env(HOME=str(self.home.parent), RMX_HOME=str(self.home),
                             RMX_HUB_MODELS="0", **{**QUIET_ENV, **env})
        self.env.pop("REFMATRIX_ROOT", None)
        self.stderr_path = self.home.parent / "hub-child.stderr.log"
        self.log = open(self.stderr_path, "wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-c", _HUB_CHILD, "rmx-hub-child"], env=self.env,
            cwd=str(self.home.parent), stdout=self.log, stderr=subprocess.STDOUT)
        try:
            wait_for(lambda: self.proc.poll() is not None or self._answers(),
                     what=f"the hub child on {self.home} to answer ping")
        except AssertionError:
            self.stop()
            raise
        assert self.proc.poll() is None, (
            f"the hub child exited rc={self.proc.returncode}: {self.stderr_tail()}")

    def _answers(self) -> bool:
        try:
            return bool(rpc_at(self.home, "ping", timeout=1.0).get("ok"))
        except (OSError, ValueError):
            return False

    def stderr_tail(self, n: int = 3000) -> str:
        return self.stderr_path.read_text(errors="replace")[-n:] if self.stderr_path.exists() else ""

    def info(self) -> dict:
        r = rpc_at(self.home, "hub_info")
        assert r.get("ok"), r
        return r["result"]

    def hub_log(self) -> str:
        p = self.home / "hub.log"
        return p.read_text(errors="replace") if p.exists() else ""

    def terminate(self) -> int:
        """SIGTERM, as launchd stops a hub: the hub drains and exits. Returns its exit code."""
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGTERM)
        return self.proc.wait(timeout=HANG_GUARD_S)

    def stop(self) -> None:
        try:
            if self.proc.poll() is None:
                self.proc.send_signal(signal.SIGTERM)
                try:
                    self.proc.wait(timeout=HANG_GUARD_S)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait(timeout=HANG_GUARD_S)
        finally:
            if not self.log.closed:
                self.log.close()


@pytest.fixture
def make_hub():
    """Child hubs, each on its own short home; every hub, global daemon and tree is cleaned up."""
    made: "list[tuple[HubProc, Path]]" = []

    def _make(tag: str, *, pad_home_to: "int | None" = None, **env) -> HubProc:
        """A hub on a fresh short home; `pad_home_to` pads the home path to exactly that many
        bytes (a project-dir name of `p`s), for the sun_path limit."""
        base = Path(rmx_sandbox.short_root(tag))
        if pad_home_to is None:
            home = base / "home" / ".refmatrix"
        else:
            pad = pad_home_to - len(str(base)) - len("/") - len("/.refmatrix")
            assert pad > 0, (base, pad_home_to)
            home = base / ("p" * pad) / ".refmatrix"
            assert len(str(home)) == pad_home_to
        try:
            hp = HubProc(home, **env)
        except BaseException:
            shutil.rmtree(base, ignore_errors=True)
            raise
        made.append((hp, base))
        return hp
    yield _make
    for hp, base in reversed(made):
        try:
            hp.stop()
            stop_global_daemon(hp.home)
        finally:
            shutil.rmtree(base, ignore_errors=True)


# ============================================================ the in-process hub and its stores ===

@pytest.fixture(scope="module")
def hub_main():
    """ONE hub in this process, headless (`fastapi` masked), under a short `RMX_HOME`
    `<base>/home/.refmatrix`, with HOME = `<base>/home` so the `~/.claude/projects` slug rule and
    the "home store" both live inside the sandbox tree. Its global daemon is the real one the hub
    spawns."""
    mp = pytest.MonkeyPatch()
    base = Path(rmx_sandbox.short_root("hh"))
    home_dir = base / "home"
    home = home_dir / ".refmatrix"
    home.mkdir(parents=True)
    (home_dir / "work").mkdir()
    (base / "z").mkdir()
    mp.setenv("HOME", str(home_dir))
    mp.setenv("RMX_HOME", str(home))
    mp.setenv("RMX_HUB_MODELS", "0")
    mp.setenv("RMX_NO_EMBED_WARMUP", "1")
    mp.setenv("RMX_RERANK", "0")
    mp.delenv("REFMATRIX_ROOT", raising=False)
    mp.setitem(sys.modules, "fastapi", None)         # `find_spec` answers None: no ui extra
    mp.setitem(sys.modules, "uvicorn", None)
    h = hub_mod.Hub(port=0)
    # The watchdog is not under test here: on its 15 s tick it restarts a daemon for every
    # discovered root, the test process's `$REFMATRIX_ROOT` store included, so the 25 s
    # held test (two ticks) leaked one (green-243-7/-8.log, bug-229's check).
    h.watchdog.interval = 3600.0
    th = threading.Thread(target=h.run, name="test-hub-run", daemon=True)
    th.start()
    try:
        wait_for(lambda: not th.is_alive() or hub_mod.is_running(),
                 what=f"the in-process hub on {home} to answer ping")
        assert th.is_alive(), "the hub's run() returned before it answered"
        yield SimpleNamespace(base=base, home=home, home_dir=home_dir, hub=h, thread=th)
    finally:
        h._stop.set()
        th.join(timeout=HANG_GUARD_S)
        try:
            stop_global_daemon(home)
        finally:
            shutil.rmtree(base, ignore_errors=True)
            mp.undo()


@pytest.fixture(scope="module")
def fleet(hub_main):
    """The stores discovery answers about, under `hub_main.base`: `a` (a real daemon, up),
    `busy` (a real daemon, SIGSTOPped: alive, not answering), `absent` (an initialised store, no
    daemon). `a/b/c` is a directory with no store of its own; `z` has none above it either."""
    base = hub_main.base
    fx = base / "fx"
    fx.mkdir()
    roots = {}
    for name in ("a", "busy", "absent"):
        r = base / name / ".refmatrix"
        r.mkdir(parents=True)
        s = Store(r)
        try:
            s.init()
        finally:
            s.close()
        roots[name] = r
    (base / "a" / "b" / "c").mkdir(parents=True)
    env = {"RMX_HOME": str(hub_main.home)}
    daemons = {n: HostDaemon(roots[n], fx=fx, serial=0, env=env) for n in ("a", "busy")}
    for d in daemons.values():
        d.identity()                       # identity.json is written once the sockets are bound
    daemons["busy"].freeze()
    discovery.register_root(roots["a"])    # `project="a"` resolves through the registry
    try:
        yield SimpleNamespace(base=base, roots=roots, daemons=daemons)
    finally:
        daemons["busy"].thaw()
        for d in daemons.values():
            d.stop()


# ============================================================================== AC-1 (R1) ===

def test_ac1_the_hub_binds_hub_http_sock_0600_with_no_ui_extra(hub_main):
    assert not hub_mod._http_available(), "the precondition: no fastapi, the hub is headless"
    sock_path = hub_main.home / HUB_HTTP
    hub_client(hub_main.home)
    st = sock_path.stat()
    assert stat.S_ISSOCK(st.st_mode), f"{sock_path} is not a socket"
    assert stat.S_IMODE(st.st_mode) == 0o600, oct(stat.S_IMODE(st.st_mode))
    assert hub_mod.hub_http_sock_path() == sock_path
    info = hub_mod.rpc("hub_info")["result"]
    assert info["http_sock"] == str(sock_path), info
    assert not info.get("http_error"), info


def test_ac1_rmx_hub_status_json_names_the_socket(hub_main):
    hub_client(hub_main.home)
    p = run_rmx(["hub", "status", "--json"], root=hub_main.home)
    assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
    st = json.loads(p.stdout)
    assert st["running"] is True, st
    assert st["http_sock"] == str(hub_main.home / HUB_HTTP), st
    assert not st.get("http_error"), st


def test_r1_a_stopped_hub_removes_its_http_socket(make_hub):
    hp = make_hub("hs")
    sock_path = hp.home / HUB_HTTP
    hub_client(hp.home)                                    # bound while the hub runs
    assert hp.terminate() == 0, hp.stderr_tail()
    assert not sock_path.exists(), f"{sock_path} was left behind by Hub.shutdown"


def test_r1_rmx_hub_http_0_disables_the_socket_and_says_so(make_hub):
    hp = make_hub("hd", RMX_HUB_HTTP="0")
    info = hp.info()
    assert not (hp.home / HUB_HTTP).exists(), "RMX_HUB_HTTP=0 still bound the socket"
    assert not info.get("http_sock"), info
    assert "RMX_HUB_HTTP" in str(info.get("http_error")), (
        f"the disabled state must be reported as such, not as a silent absence: {info}")
    assert rpc_at(hp.home, "ping").get("ok") is True, "hub.sock still serves"


def test_r1_an_overlong_socket_path_is_a_hub_log_line_and_an_http_error(make_hub):
    # `<home>/hub-http.sock` is 14 bytes past the home, `<home>/rmxd.sock` 10: a 92-byte home puts
    # the first at 106 (refused: sun_path holds 103) and leaves hub.sock and the daemon's own
    # socket bindable.
    hp = make_hub("hl", pad_home_to=92)
    info = hp.info()
    assert not (hp.home / HUB_HTTP).exists()
    assert not info.get("http_sock"), info
    assert "sun_path" in str(info.get("http_error")), info
    assert HUB_HTTP in hp.hub_log(), f"hub.log has no line about {HUB_HTTP}:\n{hp.hub_log()}"
    assert rpc_at(hp.home, "ping").get("ok") is True, "a refused HTTP bind must not stop hub.sock"


# ============================================================================== AC-2 (R2, R3) ===

@pytest.mark.parametrize("cwd_rel,env_rel,store_rel", [
    ("a", None, "a"),                      # the project dir itself
    ("a/b/c", None, "a"),                  # nested, no store of its own: the ancestor's
    ("z", None, None),                     # unrelated: no store
    ("home/work", None, None),             # under $HOME with only the home (global) store: none
    ("z", "a", "a"),                       # REFMATRIX_ROOT wins over the cwd
], ids=["store-dir", "nested", "unrelated", "home-only", "env-root"])
def test_ac2_discover_agrees_with_the_one_cwd_walk(hub_main, fleet, monkeypatch,
                                                  cwd_rel, env_rel, store_rel):
    from refmatrix import cli, mcp
    base, home = hub_main.base, hub_main.home
    cwd = base / cwd_rel
    if env_rel:
        monkeypatch.setenv("REFMATRIX_ROOT", str(base / env_rel / ".refmatrix"))
    else:
        monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    want = (base / store_rel / ".refmatrix").resolve() if store_rel else None

    res = _ok(hub_client(home).verb("rmx_discover", {"cwd": str(cwd)}, session=S))
    got = Path(res["store_root"]).resolve() if res.get("store_root") else None
    assert got == want, res

    walked = discovery.store_for_cwd(cwd)
    assert (walked.resolve() if walked else None) == want
    monkeypatch.chdir(cwd)
    cli_root = cli._root().resolve()
    assert cli_root == (want if want else home.resolve()), (
        "the CLI keeps its documented fallback: no project store -> the global store")
    mcp_root = mcp._resolve_root({}).resolve()
    if want:
        assert mcp_root == want
    else:
        assert mcp_root != home.resolve(), (
            "a session with no project store must not discover the home store as its project")


def test_ac2_a_projects_slug_cwd_resolves_to_that_projects_store(hub_main, fleet, monkeypatch):
    base = hub_main.base
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    proj = (base / "a").resolve()
    slug = str(proj).replace("/", "-").replace("_", "-")
    cwd = hub_main.home_dir / ".claude" / "projects" / slug
    cwd.mkdir(parents=True)
    res = _ok(hub_client(hub_main.home).verb("rmx_discover", {"cwd": str(cwd)}, session=S))
    assert Path(res["store_root"]).resolve() == (proj / ".refmatrix"), res
    walked = discovery.store_for_cwd(cwd)
    assert walked is not None and walked.resolve() == (proj / ".refmatrix")


def test_ac2_state_is_up_busy_or_absent_and_nothing_is_spawned(hub_main, fleet, monkeypatch):
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    base = hub_main.base
    c = hub_client(hub_main.home)

    up = _ok(c.verb("rmx_discover", {"cwd": str(base / "a")}, session=S))
    a_root, a_d = fleet.roots["a"], fleet.daemons["a"]
    assert up["state"] == "up", up
    assert up["pid"] == a_d.pid, up
    assert up["identity"] == a_d.identity(), "the 24.1 record is answered verbatim"
    assert not up.get("identity_error"), up
    assert up["socket"] == str(dm.socket_path(a_root)), up
    assert up["http_socket"] == str(a_root / "rmxd-http.sock"), up
    assert Path(up["project_root"]).resolve() == (base / "a").resolve(), up
    assert up["store_name"] == "a", up
    assert "rmx_bin" in up and (up["rmx_bin"] is None or isinstance(up["rmx_bin"], str)), up
    assert up["hub"]["version"] == hub_mod._hub_identity()["version"], up["hub"]
    assert up["hub"]["verb_schema_hash"] == verbs_host.VERB_HOST.schema_hashes()[0], up["hub"]

    busy = _ok(c.verb("rmx_discover", {"cwd": str(base / "busy")}, session=S))
    b_d = fleet.daemons["busy"]
    assert busy["state"] == "busy", busy         # alive and not answering is not absent
    assert busy["pid"] == b_d.pid, busy
    assert busy["identity"] == b_d.identity(), busy
    assert "rmx_bin" in busy, busy

    absent_root = fleet.roots["absent"]
    absent = _ok(c.verb("rmx_discover", {"cwd": str(base / "absent")}, session=S))
    assert absent["state"] == "absent", absent
    assert absent["identity"] is None, absent
    assert absent["pid"] is None, absent
    assert "rmx_bin" in absent and absent["rmx_bin"] is None, (
        "d12 / L438 (7): an absent store, no registry row for it -> `rmx_bin` is present and null")
    # discovery never spawns (d11): no pid file, no socket, no process naming the store
    assert not (absent_root / "rmxd.pid").exists()
    assert not dm.socket_path(absent_root).exists()
    ps = subprocess.run(["ps", "-axo", "command="], capture_output=True, text=True, check=True)
    assert str(absent_root) not in ps.stdout, "a process was started for the absent store"


def test_ac2_no_store_for_the_cwd_is_200_with_a_null_store_root_and_null_state(
        hub_main, fleet, monkeypatch):
    """L438 (7): the mod refuses visibly (d12), so the answer is 200 with null `store_root` AND
    null `state`, and still carries `rmx_bin` (null here)."""
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    res = _ok(hub_client(hub_main.home).verb(
        "rmx_discover", {"cwd": str(hub_main.base / "z")}, session=S))
    assert res["store_root"] is None, res
    assert res["state"] is None, res
    assert res["identity"] is None, res
    assert "rmx_bin" in res and res["rmx_bin"] is None, res


def test_ac2_an_unknown_project_name_is_200_with_a_null_store_root_and_null_state(
        hub_main, fleet):
    """L438 (7): the same answer as a cwd with no store, never an error."""
    res = _ok(hub_client(hub_main.home).verb(
        "rmx_discover", {"project": "zz-red243-no-such-project"}, session=S))
    assert res["store_root"] is None, res
    assert res["state"] is None, res
    assert "rmx_bin" in res and res["rmx_bin"] is None, res


def test_ac2_exactly_one_of_cwd_or_project_and_a_project_name_resolves(hub_main, fleet):
    from refmatrix import mcp
    c = hub_client(hub_main.home)
    for args in ({}, {"cwd": str(hub_main.base / "a"), "project": "a"}):
        _err(c.verb("rmx_discover", args, session=S), 400, "VerbArgsError")
    by_name = _ok(c.verb("rmx_discover", {"project": "a"}, session=S))
    assert Path(by_name["store_root"]).resolve() == fleet.roots["a"].resolve(), by_name
    one = discovery.root_for_project("a")
    assert one is not None and one.resolve() == fleet.roots["a"].resolve()
    assert mcp._resolve_project_root("a") == one, "mcp calls the one implementation"


# ============================================================================== AC-3 (R4) ===

# L439 (2): global reads are served from the daemon's snapshot, refreshed after a write (a 250 ms
# debounce, 0.3-0.6 s measured by green-243), as for `rmx memory add --global` then `get` on the
# CLI. A read after a hub write waits for it; the bound is a hang guard, never the assertion.
VISIBLE_WAIT_S = 10.0


def _global_get_when_visible(home: Path, name: str):
    last: list = []

    def got():
        last[:] = [run_rmx(["memory", "get", name, "--scope", "global"], root=home)]
        return last[0].returncode == 0
    try:
        wait_for(got, timeout=VISIBLE_WAIT_S, interval=0.2, what=f"global memory {name!r}")
    except AssertionError:
        pass                                    # the caller's assert reports the last answer
    return last[0]


def _recall_when_visible(c, args: dict, name: str) -> dict:
    last: list = []

    def got():
        last[:] = [c.verb("rmx_memory_recall", args, session=S)]
        r = last[0]
        if r.status != 200:
            return True                         # stop: `_ok` below reports the error answer
        return name in [m.get("name") for m in (r.json.get("result") or {}).get("memories", [])]
    try:
        wait_for(got, timeout=VISIBLE_WAIT_S, interval=0.2, what=f"{name!r} in a global recall")
    except AssertionError:
        pass                                    # the caller's assert reports the last answer
    return _ok(last[0])


def test_ac3_memory_add_over_the_hub_socket_lands_in_the_global_store(hub_main):
    name = "hub-http-ac3-note"
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory_add", {"name": name, "content": "ac3 body zz-global-marker",
                                  "mtype": "feedback"}, session=S))
    p = _global_get_when_visible(hub_main.home, name)
    assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
    assert "zz-global-marker" in _flat(p.stdout), p.stdout


def test_ac3_the_rmx_memory_add_action_and_a_global_recall_run_on_the_hub(hub_main):
    name = "hub-http-ac3-action"
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory", {"action": "add", "name": name, "content": "action body",
                              "mtype": "feedback"}, session=S))
    rec = _recall_when_visible(c, {"scope": "global", "recent": True, "k": 50}, name)
    assert name in [m.get("name") for m in rec["memories"]], rec


@pytest.mark.parametrize("verb,args", [
    ("rmx_memory_recall", {"scope": "project", "recent": True}),
    ("rmx_memory", {"action": "recall", "scope": "project", "recent": True}),
    # `rmx_memory_add` has no `scope` parameter and `Verb.run` ignores unknown keys, so only a
    # check the hub makes on EVERY tier="both" request refuses this one (else it writes global).
    ("rmx_memory_add", {"name": "ac3-proj", "content": "x", "scope": "project"}),
    # L438 (3): any scope other than global is refused before dispatch, `both` included
    ("rmx_memory_recall", {"scope": "both", "recent": True}),
    ("rmx_memory", {"action": "recall", "scope": "both", "recent": True}),
    ("rmx_memory_add", {"name": "ac3-both", "content": "x", "scope": "both"}),
], ids=["recall", "memory-recall", "memory-add", "recall-both", "memory-recall-both",
        "memory-add-both"])
def test_ac3_a_project_scope_request_on_the_hub_is_a_400(hub_main, verb, args):
    err = _err(hub_client(hub_main.home).verb(verb, args, session=S), 400, "VerbArgsError")
    assert "store's socket" in err["message"], err


def test_ac3_no_scope_means_global_for_add_and_for_recall(hub_main):
    """L438 (3) / d6: `rmx_memory_recall`'s own default is `project`; on the hub a request with
    no `scope` is the global store's. The add lands there and the scope-less recall finds it."""
    name = "hub-http-ac3-noscope"
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory_add", {"name": name, "content": "noscope zz-noscope-marker",
                                  "mtype": "feedback"}, session=S))
    p = _global_get_when_visible(hub_main.home, name)
    assert p.returncode == 0 and "zz-noscope-marker" in _flat(p.stdout), (p.stdout, p.stderr)
    rec = _recall_when_visible(c, {"recent": True, "k": 50}, name)
    assert name in [m.get("name") for m in rec["memories"]], rec


# ============================================================================== AC-4 (R5, d7) ===

def test_ac4_bus_round_trips_in_process_and_a_store_verb_is_404(hub_main, monkeypatch):
    c = hub_client(hub_main.home)
    real = hub_mod.rpc
    calls: list = []

    def spy(*a, **kw):                         # a call-through observer: it records, then dials
        calls.append((a, kw))
        return real(*a, **kw)
    monkeypatch.setattr(hub_mod, "rpc", spy)
    _ok(c.verb("rmx_bus_pub", {"channel": "global:ac4", "body": "hello-ac4", "type": "note"},
               session=S))
    hist = _ok(c.verb("rmx_bus_history", {"channel": "global:ac4"}, session=S))
    assert "hello-ac4" in [m.get("body") for m in hist["messages"]], hist
    assert calls == [], f"a hub verb dialled hub.sock instead of dispatching in-process: {calls}"
    err = _err(c.verb("rmx_context", {"ref": "anything"}, session=S), 404, "UnknownVerb")
    assert "store" in err["message"].lower(), err


def test_r4_r5_the_tiers_match_the_spec():
    both = ("rmx_memory", "rmx_memory_add", "rmx_memory_recall")
    hub_only = ("rmx_where", "rmx_search", "rmx_locate", "rmx_projects", "rmx_queues",
                "rmx_refine", "rmx_discover") + tuple(
                    n for n in verbs.VERBS if n.startswith("rmx_bus_"))
    wrong = {n: getattr(verbs.VERBS.get(n), "tier", None) for n in both
             if getattr(verbs.VERBS.get(n), "tier", None) != "both"}
    wrong.update({n: getattr(verbs.VERBS.get(n), "tier", None) for n in hub_only
                  if getattr(verbs.VERBS.get(n), "tier", None) != "hub"})
    assert not wrong, f"verbs on the wrong tier (name -> tier): {wrong}"


@pytest.mark.parametrize("verb,args", [
    ("rmx_projects", {}),
    ("rmx_queues", {}),
    ("rmx_refine", {"action": "list"}),
    ("rmx_canon", {"action": "find", "concept": "zz-red243-concept"}),
    ("rmx_search", {"dsl": "mentions:zz-red243"}),
    ("rmx_locate", {"file": "zz-red243.py"}),
])
def test_r5_the_federated_and_hub_verbs_are_served_on_the_hub_socket(hub_main, verb, args):
    resp = hub_client(hub_main.home).verb(verb, args, session=S)
    assert resp.type != "UnknownVerb", (resp.status, resp.raw[:400])
    assert resp.status == 200, (resp.status, resp.raw[:600])


@pytest.mark.parametrize("args", [
    {"action": "link", "concept": "zz-red243-concept", "canon_name": "zz-red243-canon"},
    {"action": "siblings", "concept": "zz-red243-concept"},
], ids=["link", "siblings"])
def test_r5_rmx_canon_link_and_siblings_are_store_tier_and_404_on_the_hub(hub_main, args):
    """L438 (4): `rmx_canon`'s tier is per action: `find` is served on the hub (above), `link`
    and `siblings` need a project store and answer 404 naming the store socket."""
    resp = hub_client(hub_main.home).verb("rmx_canon", args, session=S)
    assert resp.status == 404, (resp.status, resp.raw[:400])
    msg = resp.error.get("message", "").lower()
    assert "store" in msg and "socket" in msg, resp.error


def test_r5_rmx_projects_names_the_global_store(hub_main):
    res = _ok(hub_client(hub_main.home).verb("rmx_projects", {}, session=S))
    assert "global" in [p.get("name") for p in res["projects"]], res


# ============================================================================== AC-6 (d13) ===

def test_ac6_the_global_daemon_has_no_http_socket_and_a_project_daemon_has(hub_main, fleet):
    home = hub_main.home
    ident_path = home / "identity.json"
    wait_for(ident_path.exists, timeout=BIND_WAIT_S,
             what="the global daemon's identity.json (written once its sockets are bound)")
    ident = json.loads(ident_path.read_text(encoding="utf-8"))
    assert not (home / "rmxd-http.sock").exists(), "the global daemon bound rmxd-http.sock (d13)"
    assert not ident.get("http_socket"), ident
    # the must-fail case: a project daemon, started the same way, DOES bind it
    assert (fleet.roots["a"] / "rmxd-http.sock").exists()
    assert fleet.daemons["a"].identity().get("http_socket")


# ============================================================================== R8 ===

def test_r8_a_hub_request_leaves_one_mod_row_in_the_hub_homes_cli_log(hub_main):
    sess = "S-red243-r8"
    _ok(hub_client(hub_main.home).verb("rmx_projects", {}, session=sess,
                                       caller={"hook_event": "UserPromptSubmit",
                                               "prompt_id": "p-r8"}))
    log = hub_main.home / "cli.log"

    def rows():
        if not log.exists():
            return []
        return [r for r in (json.loads(ln) for ln in log.read_text().splitlines() if ln.strip())
                if r.get("session") == sess]
    wait_for(lambda: rows(), what="the row in the hub home's cli.log")
    got = rows()
    assert len(got) == 1, got
    r = got[0]
    assert r.get("invocation") == "mod" and r.get("cmd") == "verb rmx_projects", r
    assert r.get("hook_event") == "UserPromptSubmit" and r.get("prompt_id") == "p-r8", r
    assert r["wall_ms"] >= r["queue_ms"] >= 0, r


# ============================================================================== AC-7 (R9, d14) ===

@pytest.fixture(scope="module")
def held_hub():
    """A child hub whose global daemon is a REAL daemon the test can hold (`HeldWriterDaemon`:
    alive, answers ping, its single writer taken). The hub finds it up and spawns nothing."""
    base = Path(rmx_sandbox.short_root("hw"))
    home = base / "home" / ".refmatrix"
    home.mkdir(parents=True)
    s = Store(home)
    try:
        s.init()
    finally:
        s.close()
    held = HeldWriterDaemon(home, RMX_HOME=str(home))
    hp = None
    try:
        hp = HubProc(home)
        yield SimpleNamespace(home=home, held=held, hub=hp)
    finally:
        try:
            if hp is not None:
                hp.stop()
        finally:
            held.stop()
            shutil.rmtree(base, ignore_errors=True)


# L439 (1): the held-daemon tests time a real global write. `promote` copies a PROJECT memory
# to global, so on the hub (root = the global store) its read leg fails at once and never
# reaches `global_write`; it is store-tier per action (L438 (4)'s mechanism), 404 here.
HELD_WRITE = {"action": "add", "scope": "global", "name": "zz-red243-held-add",
              "content": "held body", "mtype": "feedback"}


@pytest.mark.parametrize("action,extra", [
    ("forget", {}),
    ("retag", {"add": ["zz-red243-tag"]}),
    ("link", {"concept": "zz-red243-concept", "linkage": "mentions"}),
], ids=["forget", "retag", "link"])
def test_ac7_the_global_actions_the_mod_sends_are_served_on_the_hub(hub_main, action, extra):
    """L438 (2): add, promote, forget, retag and link (scope global) run on the hub within the
    25 s clamp: none of them is refused as `HubJobUnsupported`, though `rmx_memory` declares
    120 s for them on the store socket. The memory exists, so each is a real write."""
    name = f"hub-http-ac7-{action}"
    c = hub_client(hub_main.home)
    _ok(c.verb("rmx_memory_add", {"name": name, "content": f"{action} body",
                                  "mtype": "feedback"}, session=S))
    resp = c.verb("rmx_memory", {"action": action, "scope": "global", "name": name, **extra},
                  session=S)
    assert resp.type != "HubJobUnsupported", (resp.status, resp.raw[:500])
    assert resp.status == 200, (resp.status, resp.raw[:600])


def test_ac7_a_global_write_on_a_held_daemon_is_not_confirmed_within_the_deadline(held_hub):
    c = hub_client(held_hub.home)
    held_hub.held.hold()
    try:
        err = _err(c.verb("rmx_memory", HELD_WRITE, session=S, deadline_s=2), 503, "NotConfirmed")
    finally:
        held_hub.held.release()
    assert "not confirmed" in err["message"].lower(), err


def test_ac7_a_global_write_on_a_held_daemon_is_clamped_to_25s_at_the_default_budget(held_hub):
    """The ONE test at the real default (CLAUDE.md rule 6): no `deadline_s`, so the hub's own
    25 s clamp is what ends the wait, and its message says so. A lower bound on the elapsed time
    only: the clamp is not shorter than it says."""
    c = hub_client(held_hub.home)
    held_hub.held.hold()
    try:
        t0 = time.monotonic()
        err = _err(c.verb("rmx_memory", HELD_WRITE, session=S), 503, "NotConfirmed")
        elapsed = time.monotonic() - t0
    finally:
        held_hub.held.release()
    assert "not confirmed" in err["message"].lower() and "25s" in err["message"], err
    assert elapsed >= REAL_GLOBAL_BUDGET_S - 2, f"answered after {elapsed:.1f}s, before the 25 s budget"


def test_ac7_promote_is_store_tier_and_404_on_the_hub(hub_main):
    """L439 (1): `promote` moves a project memory to global; the hub holds no project store,
    so the action answers 404 naming the store socket, as `rmx_canon`'s store-tier actions do."""
    resp = hub_client(hub_main.home).verb(
        "rmx_memory", {"action": "promote", "scope": "global", "name": "zz-red243-promote"},
        session=S)
    assert resp.status == 404, (resp.status, resp.raw[:400])
    msg = resp.error.get("message", "").lower()
    assert "store" in msg and "socket" in msg, resp.error


def test_ac7_an_action_declared_over_25s_is_refused_on_the_hub_without_running(held_hub):
    err = _err(hub_client(held_hub.home).verb(
        "rmx_memory", {"action": "dedup", "scope": "global"}, session=S),
        422, "HubJobUnsupported")
    msg = err["message"]
    assert "dedup" in msg and "25" in msg and "rmx memory" in msg, err


def test_ac7_a_submit_request_is_refused_on_the_hub(held_hub):
    err = _err(hub_client(held_hub.home).verb(
        "rmx_memory_add", {"name": "ac7-submit", "content": "x"}, session=S,
        mode="submit", idempotency_key="k-ac7-submit"), 422, "HubJobUnsupported")
    assert "25" in err["message"], err


# ======================================================== task 24.5 R13: the recorded bodies ===

HUB_FIXTURE = "hub_bodies.ts"


def _record_hub_bodies(hub_main, fleet) -> dict:
    """One recording of the hub bodies 24.5's TS tests answer the hub socket with (task 24.5
    R13): `rmx_discover` for a cwd under a store with its daemon up (`a/b/c`), for a store with no
    daemon and no identity (`absent`) and for a cwd with no store (`z`), and `rmx_queues`."""
    base = hub_main.base
    c = hub_client(hub_main.home)

    def rec(r) -> dict:
        return {"status": r.status, "body": r.json}

    out = {
        "discover_up": rec(c.verb("rmx_discover", {"cwd": str(base / "a" / "b" / "c")},
                                  session=S)),
        "discover_absent": rec(c.verb("rmx_discover", {"cwd": str(base / "absent")}, session=S)),
        "discover_none": rec(c.verb("rmx_discover", {"cwd": str(base / "z")}, session=S)),
        "queues_200": rec(c.verb("rmx_queues", {}, session=S)),
    }
    subs = {str(base): "<base>", str(hub_main.home): "<rmx_home>",
            str(hub_main.home_dir): "<home>"}
    for real in list(subs):
        subs[str(Path(real).resolve())] = subs[real]
    return mod_fixtures.normalise(out, subs)


WAKE_REC_SESSION = "S-6d-rec"


def _record_wake_bodies(make_hub, tag: str) -> dict:
    """task-6d AC-9 (red-6d): the hub's `rmx_bus_wait` answer the mod's wake reads, recorded on a
    FRESH child hub (so its seqs are the same each time): mail to the session's address and to
    one of its agents, waited for as the mod waits (`loops="session"`, `consume=false`). Message
    ids and stamps are replaced by placeholders, in publish order."""
    hp = make_hub(tag)
    c = hub_client(hp.home)
    sent = [_pub(c, f"session:{WAKE_REC_SESSION}", session="T-6d-rec", sender="sender-a",
                 body="mail to the session"),
            _pub(c, f"session:{WAKE_REC_SESSION}:agent:{WAKE_AGENT}", session="T-6d-rec",
                 sender="sender-a", body="mail to its agent")]
    r = c.verb("rmx_bus_wait", {"loops": "session", "consume": False, "timeout_s": 1},
               session=WAKE_REC_SESSION)
    subs = {m["id"]: f"<msg{i + 1}>" for i, m in enumerate(sent)}
    subs.update({m["ts"]: "<ts>" for m in sent})
    return mod_fixtures.normalise({"bus_wait_wake": {"status": r.status, "body": r.json}}, subs)


def test_the_recorded_hub_bodies_are_what_the_hub_answers(hub_main, fleet, make_hub, monkeypatch):
    """task 24.5 R13 (a guard, green at HEAD by design): `mod/tests/fixtures/hub_bodies.ts` is a
    recording of THIS hub. Two recordings must agree (a volatile field the normaliser misses fails
    here), and the committed file must equal them. The planted case: a one-byte edit is reported.
    task-6d AC-9 (red-6d) adds `bus_wait_wake`, each recording on its own fresh hub."""
    monkeypatch.delenv("REFMATRIX_ROOT", raising=False)
    first = {**_record_hub_bodies(hub_main, fleet), **_record_wake_bodies(make_hub, "wr1")}
    second = {**_record_hub_bodies(hub_main, fleet), **_record_wake_bodies(make_hub, "wr2")}
    assert first == second, ("two recordings differ: a field the normaliser does not cover "
                             f"moves between runs:\n{json.dumps([first, second], indent=1)[:6000]}")
    fresh = mod_fixtures.render("HUB_BODIES", "tests/test_hub_http.py", first)
    assert mod_fixtures.mismatch(fresh, mod_fixtures.one_byte_edit(fresh), HUB_FIXTURE), (
        "the planted one-byte edit was not reported: the comparison cannot fail")
    problem = mod_fixtures.mismatch(fresh, mod_fixtures.committed(HUB_FIXTURE), HUB_FIXTURE)
    assert problem is None, problem


# ============================================== task-6d: the bus wake (RED, red-6d) ===
#
# Written by red-6d BEFORE the build (task-6d-bus-wake, approved L529); GREEN makes them pass and
# never edits them. The E line each failed on at the RED sha is in
# `workflow/implementation_summaries/6d-red-notes.md`. Every call enters through `hub-http.sock`
# or the CLI (#risk-wiring); `timeout_s: 1` is the test-sized wait budget (#ac-method) and the
# 20 s clamp is read from the answer, never sat out.

WAKE_ROWS = {r["id"]: r for r in json.loads(
    (Path(__file__).parent / "fixtures" / "bus_wake_rows.json").read_text())["rows"]}
WAKE_THREAD, WAKE_REPLY = "e5f2ccbe0917", "a4a3db1d4d9a"
WAKE_AGENT = "ag-6d"


def _pub(c: HttpUnixClient, channel: str, *, session: "str | None", agent: "str | None" = None,
         body: str = "x", mtype: str = "note", reply_to: "str | None" = None,
         sender: "str | None" = None) -> dict:
    args = {"channel": channel, "body": body, "type": mtype}
    if sender:
        args["from"] = sender
    if reply_to:
        args["reply_to"] = reply_to
    return _ok(c.verb("rmx_bus_pub", args, session=session,
                      caller={"agent_id": agent} if agent else None))["message"]


def test_6d_pub_records_origin(hub_main, monkeypatch):
    """AC-1 (D2): `rmx_bus_pub` with session S and `caller.agent_id` A stores and returns
    `origin_session` S and `origin_agent` A; `rmx bus pub` (the CLI, no session) leaves both null;
    a row written by a pre-ALTER bus still reads, its origin null. Mutation: origin not passed to
    the op."""
    sess = "S-6d-origin"
    c = hub_client(hub_main.home)
    msg = _pub(c, "proj:p6d:origin", session=sess, agent=WAKE_AGENT, body="origin-1")
    assert (msg["origin_session"], msg["origin_agent"]) == (sess, WAKE_AGENT), msg
    hist = {m["id"]: m for m in _ok(c.verb("rmx_bus_history", {"channel": "proj:p6d:origin"},
                                           session=sess))["messages"]}
    assert (hist[msg["id"]]["origin_session"], hist[msg["id"]]["origin_agent"]) == (
        sess, WAKE_AGENT), hist[msg["id"]]

    p = run_rmx(["bus", "pub", "proj:p6d:origin", "from-the-cli"], root=hub_main.home)
    assert p.returncode == 0, (p.returncode, p.stdout, p.stderr)
    hist = _ok(c.verb("rmx_bus_history", {"channel": "proj:p6d:origin"}, session=sess))["messages"]
    cli = [m for m in hist if m["body"] == "from-the-cli"]
    assert len(cli) == 1 and (cli[0]["origin_session"], cli[0]["origin_agent"]) == (None, None), cli

    # a bus.db from before the ALTER: today's columns, no origin; Bus reads it and then writes it
    from refmatrix import bus as bus_mod
    old_home = Path(rmx_sandbox.short_root("ob"))
    try:
        (old_home / "bus").mkdir(parents=True)
        con = __import__("sqlite3").connect(old_home / "bus" / "bus.db")
        con.executescript(
            "CREATE TABLE bus_messages (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, "
            "channel TEXT NOT NULL, ts TEXT NOT NULL, sender TEXT, project TEXT, mtype TEXT, "
            "body TEXT, reply_to TEXT, status TEXT NOT NULL DEFAULT 'active');"
            "INSERT INTO bus_messages(id,channel,ts,sender,project,mtype,body,reply_to) VALUES "
            "('old000000001','proj:p6d:old','2026-12-01T10:00:00','old','p6d','note','\"old\"',NULL);")
        con.commit()
        con.close()
        monkeypatch.setenv("RMX_HOME", str(old_home))
        b = bus_mod.Bus()
        old = b.history("proj:p6d:old")
        assert [m["id"] for m in old] == ["old000000001"], old
        assert (old[0]["origin_session"], old[0]["origin_agent"]) == (None, None), old[0]
        new = b.publish("proj:p6d:old", "after the alter", sender="t")
        assert [m["id"] for m in b.history("proj:p6d:old")] == ["old000000001", new["id"]]
    finally:
        shutil.rmtree(old_home, ignore_errors=True)


@pytest.mark.parametrize("case", ["address", "agent", "reply"])
def test_6d_wait_over_the_socket(hub_main, case):
    """AC-2: a wait by S (`loops="session"`) BLOCKED on the socket returns within 1 s of (a) a
    publish to `session:S`, (b) one to `session:S:agent:A`, (c) a reply to a message S published
    (the fixture thread, its reply from another sender), each with its `to` and `rule`. The wait's
    budget is 5 s and the publish lands at 0.3 s, so an answer at the budget is the mutation: the
    doorbell never rung."""
    sess, other = f"S-6d-sock-{case}", f"T-6d-sock-{case}"
    c = hub_client(hub_main.home)
    if case == "reply":
        th = WAKE_ROWS[WAKE_THREAD]
        parent = _pub(c, "proj:refmatrix:process", session=sess, body=th["body"],
                      mtype=th["type"], sender=th["from"])
    fut = c.verb_async("rmx_bus_wait", {"loops": "session", "consume": False, "timeout_s": 5},
                       session=sess)
    time.sleep(0.3)
    t0 = time.monotonic()
    if case == "address":
        m, to, rule = _pub(c, f"session:{sess}", session=other), f"session:{sess}", "address"
    elif case == "agent":
        to, rule = f"session:{sess}:agent:{WAKE_AGENT}", "address"
        m = _pub(c, to, session=other)
    else:
        rep = WAKE_ROWS[WAKE_REPLY]
        m = _pub(c, "proj:refmatrix:process", session=other, body=rep["body"], mtype=rep["type"],
                 sender=rep["from"], reply_to=parent["id"])
        to, rule = f"session:{sess}", "reply"
    resp = fut.result(timeout=HANG_GUARD_S)
    took = time.monotonic() - t0
    got = {x["id"]: x for x in _ok(resp)["messages"]}
    assert m["id"] in got, f"case {case}: the wait did not return the message: {got}"
    assert (got[m["id"]]["to"], got[m["id"]]["rule"]) == (to, rule), got[m["id"]]
    assert took < 1.0 + 0.5, (
        f"case {case}: answered {took:.2f}s after the publish, not within 1 s: the doorbell")


def test_6d_wait_lane_bounds(make_hub):
    """AC-6 (D3, D4): on a hub with `RMX_HUB_WAIT_WORKERS=2` an empty wait answers empty at
    `timeout_s: 1`; `timeout_s: 60` is clamped to 20 (read from the answer, a publish at 0.3 s
    ends it); two blocked waits hold the `hub-wait` lane, a third answers 503 `VerbBusyError` at
    once while `rmx_bus_history` answers on `hub-verb`; a stopping hub returns the blocked waits
    with `stopping: true` within 1.5 s. Mutation: the wait on `hub-verb` (8 workers: no 503)."""
    hp = make_hub("hw6", RMX_HUB_WAIT_WORKERS="2")
    c = hub_client(hp.home)

    t0 = time.monotonic()
    empty = _ok(c.verb("rmx_bus_wait", {"timeout_s": 1}, session="S-6d-empty"))
    assert empty["messages"] == [] and empty["timeout_s"] == 1, empty
    assert time.monotonic() - t0 >= 0.9, "an empty wait answered before its timeout"

    fut = c.verb_async("rmx_bus_wait", {"timeout_s": 60}, session="S-6d-clamp")
    time.sleep(0.3)
    _pub(c, "session:S-6d-clamp", session="T-6d-clamp")
    clamped = _ok(fut.result(timeout=HANG_GUARD_S))
    assert clamped["timeout_s"] == 20, f"timeout_s 60 was not clamped to 20: {clamped['timeout_s']}"
    assert len(clamped["messages"]) == 1, clamped

    held = [c.verb_async("rmx_bus_wait", {"timeout_s": 15}, session=f"S-6d-hold-{i}")
            for i in range(2)]
    time.sleep(0.5)
    t0 = time.monotonic()
    third = c.verb("rmx_bus_wait", {"timeout_s": 15}, session="S-6d-third")
    assert (third.status, third.type) == (503, "VerbBusyError"), (third.status, third.raw[:400])
    assert time.monotonic() - t0 < 2.0, "the third wait was not refused at once"
    _ok(c.verb("rmx_bus_history", {"channel": "session:S-6d-clamp"}, session="S-6d-third"))

    done: "list[float]" = []
    for f in held:
        f.add_done_callback(lambda _f: done.append(time.monotonic()))
    t_stop = time.monotonic()
    assert rpc_at(hp.home, "stop").get("ok"), "the hub refused `stop`"
    answers = [f.result(timeout=HANG_GUARD_S) for f in held]
    for a in answers:
        body = _ok(a)
        assert body.get("stopping") is True and body["messages"] == [], body
    assert max(done) - t_stop <= 1.5 + 0.5, (
        f"the blocked waits answered {max(done) - t_stop:.2f}s after the stop, not within 1.5 s")


def test_6d_cli_bus_wait(hub_main):
    """AC-9 (D3): `rmx bus wait` with an explicit agent, the channel `proj:p:*` and
    `timeout_s` 1 answers the verb's JSON shape. The verb's registration and its generated mod
    surface are `test_6d_bus_wait_verb_and_mod_surface`."""
    p = run_rmx(["bus", "wait", "proj:p6d:*", "--agent", "ag-6d-cli", "--timeout-s", "1", "--json"],
                root=hub_main.home)
    assert p.returncode == 0, (p.returncode, p.stdout[-800:], p.stderr[-800:])
    ans = json.loads(p.stdout)
    assert {"key", "head_seq", "messages", "acks", "timeout_s", "deliveries"} <= set(ans), ans
    assert "ag-6d-cli" in str(ans["key"]) and ans["timeout_s"] == 1, ans


@pytest.mark.repo_guard("code")  # bug-489: it reads mod/src/generated/verbs.ts, so every lane carries it
def test_6d_bus_wait_verb_and_mod_surface():
    """AC-9 (D3): the verb is `rmx_bus_wait` on the hub tier, surface model, a natural-idempotent
    write, its CLI twin `bus wait`; the generated mod surface (`modgen`) carries it as a deferred
    tool and a hub-tier route. Split from `test_6d_cli_bus_wait` (bug-489) so the repo guard that
    every lane run carries starts no hub."""
    from refmatrix import modgen
    v = verbs.VERBS["rmx_bus_wait"]
    assert (v.tier, v.surface, v.writes) == ("hub", "model", True), (v.tier, v.surface, v.writes)
    assert v.idempotent_by == {"*": "natural"}, v.idempotent_by
    assert verbs.CLI_MAP["rmx_bus_wait"] == ("bus", "wait"), verbs.CLI_MAP.get("rmx_bus_wait")
    ts = (Path(__file__).resolve().parents[1] / "mod" / "src" / "generated" / "verbs.ts").read_text()
    tools = {t["name"]: t for t in modgen._read_const(ts, "TOOLS")}
    assert tools.get("bus_wait", {}).get("isDeferred") is True, sorted(tools)
    assert modgen._read_const(ts, "ROUTES")["rmx_bus_wait"]["tier"] == "hub"


# ============================================================== task 33.2 R11 (AC-11, D9) ===

def _wait_rows(home: Path, sess: str) -> "list[dict]":
    log = home / "cli.log"
    if not log.exists():
        return []
    rows = [json.loads(ln) for ln in log.read_text().splitlines() if ln.strip()]
    return [r for r in rows if r.get("session") == sess and r.get("cmd") == "verb rmx_bus_wait"]


@pytest.mark.parametrize("case", ["empty-then-delivery", "window-end", "host-stop"])
def test_an_empty_bus_wait_is_a_count_not_a_row(make_hub, case):
    """Task 33.2 R11 (AC-11, D9, bug-609: one hub `cli.log` row per 20 s wake wait, ~4,100 a
    day per idle session). A wait answered 2xx with no delivery writes no row; the host counts
    it per session and writes ONE row `{cmd: "verb rmx_bus_wait", outcome: "empty", count,
    first_ts, last_ts, session}` when the session's next wait delivers (before that wait's row),
    when the window has passed (checked on each wait; RED's knob `RMX_BUS_WAIT_COUNT_WINDOW_S`,
    default 3600, Q3) and at the host's stop. `rmx cli-log --summary` reads a count row as its
    `count`, so the totals are what they were with one row per wait."""
    # host-stop runs at the knob's real default (unset: 3600 s; A1 Q3, CLAUDE.md test rule 6)
    window = {"window-end": "1", "host-stop": None}.get(case, "3600")
    hp = make_hub(f"r332{case[:2]}", RMX_BUS_WAIT_COUNT_WINDOW_S=window)
    c = hub_client(hp.home)
    sess = f"S-r332-{case}"

    def wait_empty() -> None:
        got = _ok(c.verb("rmx_bus_wait", {"timeout_s": 0, "consume": True}, session=sess))
        assert not got.get("messages"), got

    if case == "empty-then-delivery":
        for _ in range(20):
            wait_empty()
        _pub(c, f"session:{sess}", session="T-r332-other", body="the delivery")
        got = _ok(c.verb("rmx_bus_wait", {"timeout_s": 0, "consume": True}, session=sess))
        assert got.get("messages"), got
        wait_for(lambda: _wait_rows(hp.home, sess), what="the wait rows in the hub's cli.log")
        time.sleep(0.5)
        rows = _wait_rows(hp.home, sess)
        assert len(rows) == 2, f"{len(rows)} cli.log rows for 20 empty waits and one delivery"
        assert (rows[0].get("outcome"), rows[0].get("count")) == ("empty", 20), rows[0]
        assert rows[0].get("first_ts") and rows[0].get("last_ts"), rows[0]
        assert rows[1].get("outcome") == "ok" and "count" not in rows[1], rows[1]
        waits = sum(r.get("count", 1) for r in rows)
        assert waits == 21, f"the rows say {waits} waits for 21"
        all_rows = [json.loads(ln) for ln in (hp.home / "cli.log").read_text().splitlines()
                    if ln.strip()]
        p = run_rmx(["cli-log", "--summary", "--json"], root=hp.home,
                    REFMATRIX_NO_TELEMETRY="1")
        assert p.returncode == 0, p.stdout + p.stderr
        want = sum(r.get("count", 1) if r.get("outcome") == "empty" and "count" in r else 1
                   for r in all_rows if r.get("phase") != "start")
        assert json.loads(p.stdout)["total"] == want, (
            f"rmx cli-log --summary counts {json.loads(p.stdout)['total']} calls; the rows say "
            f"{want} (a count row read as one call)")
        return
    n = 3 if case == "window-end" else 5
    for _ in range(n):
        wait_empty()
    if case == "window-end":
        time.sleep(1.3)
        wait_empty()                     # the window has passed: the open count is flushed
        time.sleep(0.5)
        rows = _wait_rows(hp.home, sess)
        assert len(rows) == 1, f"{len(rows)} cli.log rows for {n + 1} empty waits across a window"
        assert (rows[0].get("outcome"), rows[0].get("count")) == ("empty", n), rows[0]
    hp.terminate()
    rows = _wait_rows(hp.home, sess)
    want = [n, 1] if case == "window-end" else [n]
    assert [r.get("count") for r in rows] == want, (
        f"{len(rows)} cli.log rows for {n + (case == 'window-end')} empty waits at the host's "
        f"stop: {rows}")
