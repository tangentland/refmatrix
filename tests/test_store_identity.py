"""Task 24.1 (plan-24, the mod): every daemon start records the store's runtime identity in
`<store>/.refmatrix/identity.json`, and the verb `rmx_store_identity` / `rmx daemon identity`
reads it.

RED tests from `workflow/finished/plans/plan-24-mod-transport-tasks/task-24.1-store-runtime-identity.md`
(`#acceptance` AC-1..AC-6). Written 2026-12-01 by red-241 BEFORE the fix; the GREEN builder makes
them pass and never edits them.

What is real. The daemon is the shipped `Daemon(root).serve_forever()` on the main thread of a
CHILD process (the daemon a user runs is its own process too, so a fast-exit is a real
`os._exit(2)` and a stop is the real `rmx daemon stop` path). The one seam is a test-owned thread in
the child that waits for a control file (the start gate, and the fast-exit trigger that calls the
shipped `Daemon._fast_exit_if_invalidated` with the DuckDB message the real detector sees);
registered in `workflow/test_mock_registry.md`. AC-1's `VERBS` copy is the spec's one allowed patch
(a registry copy, not the function under test).

Every daemon root is under `rmx_sandbox.short_root` (macOS `sun_path`, ~104 bytes) and stopped at
teardown; nothing here touches a live store.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from click.testing import CliRunner

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py
from refmatrix import daemon as dm
from refmatrix import verbs
from refmatrix.cli import main as cli_main
from tests.held_writer import QUIET_ENV
from tests.task21_1_support import SRC, clean_env, rmx_env
from tests.timing import HANG_GUARD_S, wait_for

IDENTITY = "identity.json"
# The record is written by the daemon right after its socket binds, so by the time ping answers it
# exists: this is a bound on a write that already happened, not a wait on work in flight. Short on
# purpose, so a daemon that never writes it fails the test at once instead of sitting out the hang
# guard (RED at base: seven tests would otherwise wait 60 s each).
RECORD_WAIT_S = 5.0
VERB = "rmx_store_identity"

# R2's field list, verbatim from the spec (`#r2`); `stopped_at` / `stopped_epoch` are R4's and
# are absent while the daemon runs.
R2_FIELDS = {
    "format", "pid", "started_at", "started_epoch", "version", "rmx_bin", "rmx_bin_source",
    "rmx_bin_error", "code_path", "dev_tree", "dev_reason", "identity_error", "python",
    "store_root", "project_root", "store_name", "socket", "verb_schema_hash", "verb_hashes",
    "verb_count", "http_socket", "http_error",
}

_CHILD = r'''
import sys, threading, time
from pathlib import Path
from refmatrix import daemon as dm
# ADR 0008 #host-registration (24.2, L421 (7)): the engine never imports verbs; the host registers
# its schema hashes when `refmatrix.verbs` is imported, as `rmx daemon start` does in production.
from refmatrix import verbs  # noqa: F401,E402

root, ctl = Path(sys.argv[2]), Path(sys.argv[3])
while not (ctl / "start").exists():          # the test pre-seeds the root, then opens the gate
    time.sleep(0.02)
d = dm.Daemon(root)


def _fast_exit_trigger():
    while not (ctl / "fast-exit").exists():
        time.sleep(0.02)
    d._fast_exit_if_invalidated(RuntimeError("Failed to delete all rows from index"),
                                "identity test")


threading.Thread(target=_fast_exit_trigger, name="test-fast-exit-trigger", daemon=True).start()
d.serve_forever()
'''


class IdentityDaemon:
    """A real daemon child on `root`. `rmx_bin` is the child's `RMX_BIN` (None = unset). The child
    waits on a start gate so a test can seed the root with the child's own pid known (`proc.pid`)
    before the daemon opens. The child's argv[0] carries `rmx-identity-daemon`, so
    `discovery.pid_is_rmx` reads it as an rmx process, as it reads a real daemon's."""

    def __init__(self, root: Path, *, rmx_bin: "Path | None" = None):
        self.root = Path(root)
        # one control dir per child: the fast-exit file of a first daemon must not fire a second's
        n = len(list(self.root.parent.glob("identity-daemon-*.log")))
        self.ctl = self.root.parent / f"identity-{n}.ctl"
        self.ctl.mkdir()
        env = rmx_env(self.root, RMX_BIN=str(rmx_bin) if rmx_bin else None, **QUIET_ENV)
        # one stderr file per child: a second daemon on the same root must not truncate the first's
        self.stderr_path = self.root.parent / f"identity-daemon-{len(list(self.root.parent.glob('identity-daemon-*.log')))}.stderr.log"
        self.log = open(self.stderr_path, "wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-c", _CHILD, "rmx-identity-daemon", str(self.root), str(self.ctl)],
            env=env, cwd=str(self.root.parent), stdout=self.log, stderr=subprocess.STDOUT)

    @property
    def pid(self) -> int:
        return self.proc.pid

    @property
    def identity_path(self) -> Path:
        return self.root / IDENTITY

    def open_gate(self) -> None:
        (self.ctl / "start").write_text("1")

    def wait_up(self) -> None:
        wait_for(lambda: self.proc.poll() is not None or dm.ping(self.root, timeout=0.5, retries=0),
                 what=f"the daemon on {self.root} to answer ping")
        assert self.proc.poll() is None, (
            f"daemon exited rc={self.proc.returncode} before it answered: {self.stderr_tail()}"
            f"\n--- rmxd.log tail:\n{self.rmxd_log_tail()}")

    def start(self) -> "IdentityDaemon":
        self.open_gate()
        self.wait_up()
        return self

    def stderr_tail(self, n: int = 3000) -> str:
        return self.stderr_path.read_text(errors="replace")[-n:] if self.stderr_path.exists() else ""

    def rmxd_log_tail(self, n: int = 3000) -> str:
        p = self.root / dm.LOG_NAME
        return p.read_text(errors="replace")[-n:] if p.exists() else "(no rmxd.log)"

    def read_identity(self) -> dict:
        """The recorded file, once it exists (waits for it: ping can answer a moment before the
        record is written)."""
        wait_for(self.identity_path.exists, timeout=RECORD_WAIT_S,
                 what=f"{IDENTITY} to be written beside {dm.SOCKET_NAME}")
        return json.loads(self.identity_path.read_text(encoding="utf-8"))

    def fast_exit(self) -> int:
        (self.ctl / "fast-exit").write_text("1")
        return self.proc.wait(timeout=HANG_GUARD_S)

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=HANG_GUARD_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=HANG_GUARD_S)
        if not self.log.closed:
            self.log.close()


def _fixture_rmx(base: Path) -> Path:
    """A real executable named `rmx` (what `RMX_BIN` points at)."""
    p = base / "bin" / "rmx"
    p.parent.mkdir(parents=True)
    p.write_text("#!/bin/sh\nexit 0\n")
    p.chmod(0o755)
    return p


@pytest.fixture
def store():
    """(base, root): a short sandbox root `<base>/proj/.refmatrix`, removed at teardown. Daemons a
    test starts are registered with `track` and stopped before the root goes."""
    base = Path(rmx_sandbox.short_root("rmxid-"))
    root = base / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    started: list = []

    class _Store:
        def __init__(self):
            self.base, self.root, self.rmx = base, root, _fixture_rmx(base)

        def daemon(self, *, rmx_bin="fixture", gate=True) -> IdentityDaemon:
            d = IdentityDaemon(root, rmx_bin=self.rmx if rmx_bin == "fixture" else rmx_bin)
            started.append(d)
            return d.start() if gate else d

    try:
        yield _Store()
    finally:
        for d in started:
            d.stop()
        shutil.rmtree(base, ignore_errors=True)


# ============================================================================ harness control ===

def test_control_the_child_daemon_fast_exits_with_2_and_stops_through_the_cli(store, monkeypatch):
    """CONTROL (passes at base by design): the two ways AC-4 ends a daemon work on this harness
    before any identity file is involved: the real fast-exit path exits 2 with the socket bound,
    and `rmx daemon stop` ends a daemon so it stops answering. Without it a harness fault would
    read as the missing feature."""
    first = store.daemon()
    assert first.fast_exit() == 2
    second = store.daemon()
    monkeypatch.setenv("REFMATRIX_ROOT", str(store.root))
    r = CliRunner().invoke(cli_main, ["daemon", "stop"], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    wait_for(lambda: not dm.ping(store.root, timeout=0.3, retries=0),
             what="the stopped daemon to stop answering")
    second.proc.poll()
    assert not dm.is_alive(second.pid)


# =============================================================================== AC-1 (R1) ===

def _canon(obj) -> str:
    """R1's serialization, verbatim from the spec."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(obj) -> str:
    return hashlib.sha256(_canon(obj).encode("utf-8")).hexdigest()


def _non_json_defaults() -> "dict[str, list]":
    """verb -> params whose registered default is not JSON-serializable (R1 renders these by
    `repr`; the test lists which, so a new one is seen)."""
    out: dict = {}
    for name, v in verbs.VERBS.items():
        for p, default in v.defaults.items():
            try:
                json.dumps(default)
            except (TypeError, ValueError):
                out.setdefault(name, []).append(p)
    return out


def test_ac1_the_schema_export_is_the_spec_shape_and_its_hashes_are_the_spec_hashes():
    """R1: `{"format": 1, "verbs": [{name, description, schema, defaults, aliases}]}` sorted by
    name, JSON-safe; `all_hash` = sha256 over the full export, each per-verb hash over that
    verb's entry. RED at base: `verbs.verb_schema` does not exist."""
    export = verbs.verb_schema()
    assert export["format"] == 1
    names = [e["name"] for e in export["verbs"]]
    assert names == sorted(verbs.VERBS), "the export is every verb, sorted by name"
    for e in export["verbs"]:
        v = verbs.VERBS[e["name"]]
        # 24.2a R11-R14 (L421 (7), the lead): the four `@verb` fields, `timeouts` and
        # `idempotent_by` join each entry.
        # bug-638's `Verb.lane` (fix-cc `215cd81f`, accepted on POP row cc) is a `@verb` field
        # too (R1), set on a few verbs: it joins the entry, and its hash, only where it is set,
        # so no other verb's hash moved (bug-735).
        assert set(e) == {"name", "description", "schema", "defaults", "aliases", "surface",
                          "writes", "tier", "deferred", "timeouts", "idempotent_by",
                          "hub_actions", "hub_clamped"} | ({"lane"} if v.lane else set()), \
            e["name"]                                    # a3 (L443): the hub's data
        assert e.get("lane") == v.lane, e["name"]
        assert e["description"] == v.description and e["aliases"] == v.aliases, e["name"]
        assert e["hub_actions"] == (None if v.hub_actions is None else sorted(v.hub_actions)), e["name"]
        assert e["hub_clamped"] == sorted(v.hub_clamped), e["name"]
        assert e["schema"] == json.loads(json.dumps(v.schema)), e["name"]
    json.dumps(export)                           # JSON-safe: nothing raises
    by_name = {e["name"]: e for e in export["verbs"]}
    for verb_name, params in _non_json_defaults().items():
        for p in params:
            assert by_name[verb_name]["defaults"][p] == repr(verbs.VERBS[verb_name].defaults[p]), (
                f"{verb_name}.{p}: a default that is not JSON-serializable is rendered by repr")
    all_hash, per_verb = verbs.verb_schema_hashes()
    assert all_hash == _sha(export)
    assert per_verb == {e["name"]: _sha(e) for e in export["verbs"]}


def test_ac1_the_export_is_byte_identical_across_two_calls_and_two_interpreter_runs():
    """R1 / AC-1: byte-identical across two calls and two interpreter runs (a default rendered
    by an address-bearing `repr` would differ between runs)."""
    in_process = _canon(verbs.verb_schema())
    assert _canon(verbs.verb_schema()) == in_process
    code = ("import json, sys\n"
            "from refmatrix import verbs\n"
            "sys.stdout.write(json.dumps(verbs.verb_schema(), sort_keys=True, "
            "separators=(',', ':'), ensure_ascii=False))\n")
    env = clean_env(HOME=os.environ["HOME"])
    outs = []
    for _ in range(2):
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                           timeout=HANG_GUARD_S, cwd=str(SRC.parent))
        assert r.returncode == 0, r.stderr[-2000:]
        outs.append(r.stdout)
    assert outs[0] == outs[1], "two interpreter runs exported different bytes"
    assert outs[0] == in_process, "a fresh interpreter exported different bytes than this one"


def test_ac1_changing_one_verbs_default_changes_its_hash_and_the_whole_hash_only(monkeypatch):
    """AC-1: a monkeypatched COPY of the registry (the spec's one allowed patch; registered in
    `workflow/test_mock_registry.md`) with one verb's default changed moves that verb's hash and
    the whole hash and no other verb's hash."""
    target, param = "rmx_memory_recall", "k"
    assert param in verbs.VERBS[target].defaults, "control: the verb the test edits has this default"
    before_all, before = verbs.verb_schema_hashes()
    registry = dict(verbs.VERBS)
    edited = verbs.VERBS[target]
    registry[target] = dataclasses.replace(
        edited, defaults={**edited.defaults, param: edited.defaults[param] + 1})
    monkeypatch.setattr(verbs, "VERBS", registry)
    after_all, after = verbs.verb_schema_hashes()
    assert after[target] != before[target], "the edited verb's hash did not move"
    assert after_all != before_all, "the whole-set hash did not move"
    assert {n: h for n, h in after.items() if n != target} == \
           {n: h for n, h in before.items() if n != target}, "another verb's hash moved"


# =============================================================================== AC-2 (R2, R3) ===

_ISO_MS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}")


def test_ac2_a_started_daemon_records_its_identity_beside_its_socket(store):
    """R2, R3, d1, d5: `identity.json` appears in the store dir with the spec's fields, `rmx_bin`
    from `$RMX_BIN`, the daemon's own pid, the schema hash, mode 0o600, and it is plain JSON a
    Python with no refmatrix reads. RED at base: no daemon writes the file."""
    d = store.daemon()
    data = d.read_identity()
    root = store.root

    assert R2_FIELDS <= set(data), sorted(R2_FIELDS - set(data))
    assert data["format"] == 1
    assert data["rmx_bin"] == str(store.rmx) and data["rmx_bin_source"] == "RMX_BIN"
    assert data["rmx_bin_error"] is None
    assert data["pid"] == d.pid == int((root / dm.PID_NAME).read_text()), (
        "the record's pid is the daemon's own, as `rmxd.pid` names it")
    assert data["verb_schema_hash"] == verbs.verb_schema_hashes()[0]
    assert data["verb_hashes"] == verbs.verb_schema_hashes()[1]
    assert data["verb_count"] == len(verbs.VERBS)
    assert stat.S_IMODE(os.stat(d.identity_path).st_mode) == 0o600
    assert Path(data["store_root"]).resolve() == root.resolve()
    assert Path(data["project_root"]).resolve() == root.parent.resolve()
    assert data["store_name"] == "proj"
    assert Path(data["socket"]).resolve() == dm.socket_path(root).resolve()
    assert data["python"] == sys.executable
    assert isinstance(data["started_epoch"], (int, float)) and _ISO_MS.match(data["started_at"]), (
        data["started_at"])
    # 24.2 R3/R4 (L421 (7), the lead): the host binds rmxd-http.sock beside the store and records
    # it; 24.1 had pinned these null until 24.2 filled them.
    assert data["http_error"] is None, data["http_error"]
    assert Path(data["http_socket"]).resolve() == (root / "rmxd-http.sock").resolve(), data
    assert isinstance(data["http_socket_bytes"], int) and data["http_socket_bytes"] > 0, data
    assert "stopped_at" not in data or not data["stopped_at"], "a running daemon has not stopped"
    # `code_path` / `dev_tree` / `dev_reason` / `identity_error` are the ping's, one computation.
    ping = dm.call(root, "ping")["result"]
    for k in ("code_path", "dev_tree", "dev_reason", "version"):
        assert data[k] == ping[k], (k, data[k], ping[k])

    # no field needs Python to interpret: a bare interpreter with no site and no refmatrix reads it
    code = ("import json, sys\n"
            "d = json.load(open(sys.argv[1], encoding='utf-8'))\n"
            "assert 'refmatrix' not in sys.modules\n"
            "print(d['pid'])\n")
    r = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(d.identity_path)],
                       capture_output=True, text=True, timeout=HANG_GUARD_S)
    assert r.returncode == 0 and r.stdout.strip() == str(d.pid), (r.stdout, r.stderr[-1000:])


def test_ac2_without_rmx_bin_and_without_an_rmx_argv0_the_binary_is_null_with_its_error(store):
    """d5: with `RMX_BIN` unset and argv[0] not an rmx executable, `rmx_bin` is null and
    `rmx_bin_error` names `RMX_BIN`: never a guess (never PATH's rmx). RED at base."""
    d = store.daemon(rmx_bin=None)
    data = d.read_identity()
    assert data["rmx_bin"] is None, data["rmx_bin"]
    assert data["rmx_bin_source"] is None
    assert data["rmx_bin_error"] and "RMX_BIN" in data["rmx_bin_error"], data["rmx_bin_error"]


# =============================================================================== AC-3 (R3) ===

def test_ac3_a_failed_identity_write_is_logged_once_and_the_daemon_keeps_serving(store):
    """R3: the tmp file's name is a directory, so the write fails; the daemon still answers ping,
    `rmxd.log` (and the daemon's stderr log) hold ONE line naming the path and errno, and no
    `identity.json` appears. The daemon is the one real process: its pid is known before it opens,
    so the fixture pre-creates `identity.json.tmp.<pid>` as a directory. RED at base."""
    d = store.daemon(gate=False)
    tmp = store.root / f"{IDENTITY}.tmp.{d.pid}"
    tmp.mkdir()
    d.open_gate()
    d.wait_up()
    log = store.root / dm.LOG_NAME

    def _lines() -> list:
        return [ln for ln in log.read_text(errors="replace").splitlines() if tmp.name in ln]

    lines = wait_for(_lines, timeout=RECORD_WAIT_S, what=f"rmxd.log to name {tmp.name}")
    assert len(lines) == 1, f"one line, not {len(lines)}: {lines}"
    assert re.search(r"errno\W*21|EISDIR", lines[0], re.I), (
        f"the line names the path but not the errno: {lines[0]!r}")
    assert any(tmp.name in ln for ln in d.stderr_tail(20000).splitlines()), (
        "the daemon's stderr log carries no line naming the path (R3)")
    assert dm.ping(store.root, timeout=2.0), "a failed identity write must not take the daemon down"
    assert not d.identity_path.exists(), "no half-written identity.json"


# =============================================================================== AC-4 (R4) ===

def test_ac4_a_graceful_stop_adds_stopped_at_and_keeps_the_rest(store, monkeypatch):
    """R4/d4: `rmx daemon stop` rewrites the file with `stopped_at` / `stopped_epoch` and the same
    pid; the file is not deleted. RED at base: no file, so none to rewrite."""
    d = store.daemon()
    running = d.read_identity()
    assert "stopped_at" not in running or not running["stopped_at"]
    monkeypatch.setenv("REFMATRIX_ROOT", str(store.root))
    r = CliRunner().invoke(cli_main, ["daemon", "stop"], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    d.proc.poll()
    wait_for(lambda: json.loads(d.identity_path.read_text(encoding="utf-8")).get("stopped_at"),
             timeout=RECORD_WAIT_S, what=f"{IDENTITY} to gain stopped_at after `rmx daemon stop`")
    stopped = json.loads(d.identity_path.read_text(encoding="utf-8"))
    assert stopped["pid"] == running["pid"] == d.pid
    assert isinstance(stopped["stopped_epoch"], (int, float))
    assert stopped["stopped_epoch"] >= stopped["started_epoch"]
    for k in ("verb_schema_hash", "rmx_bin", "store_root", "started_at", "version"):
        assert stopped[k] == running[k], f"the stop rewrite changed {k}"


def test_ac4_a_fast_exit_leaves_no_stopped_at_and_the_next_daemon_replaces_the_file_whole(store):
    """R4/d4: `os._exit(2)` writes nothing, so a crash reads as "crashed" (no `stopped_at`); the
    next daemon on the root replaces the predecessor's file whole, nothing merges. RED at base."""
    first = store.daemon()
    before = first.read_identity()
    assert first.fast_exit() == 2, "control: the real fast-exit path exits 2"
    crashed = json.loads(first.identity_path.read_text(encoding="utf-8"))
    assert crashed == before, "a fast-exit must write nothing"
    assert not crashed.get("stopped_at")

    second = store.daemon()
    after = second.read_identity()
    assert after["pid"] == second.pid != before["pid"], "the file was not replaced by the new daemon"
    assert after["started_epoch"] >= before["started_epoch"]
    assert not after.get("stopped_at"), "a predecessor's stop marker leaked into the new record"
    assert R2_FIELDS <= set(after)


# =============================================================================== AC-5 (R5) ===

def _strip_age(result: dict) -> dict:
    out = json.loads(json.dumps(result))
    out.get("live", {}).pop("heartbeat_age_s", None)
    return out


def test_ac5_the_verb_returns_the_file_with_the_live_state_and_the_twin_prints_the_same(
        store, monkeypatch):
    """R5: `rmx_store_identity` (via `VERBS[...].run`) returns the file plus
    `live: {up, busy, pid, heartbeat_age_s}` and `consistent`; `rmx daemon identity --json` prints
    the same dict; with the daemon stopped `live.up` is False and the file still answers. RED at
    base: no verb, no command."""
    d = store.daemon()
    on_disk = d.read_identity()
    root = store.root
    verb = verbs.VERBS[VERB]

    got = verb.run(root, {})
    for k, val in on_disk.items():
        assert got[k] == val, f"the verb changed the recorded field {k}"
    assert set(got["live"]) == {"up", "busy", "pid", "heartbeat_age_s"}, got["live"]
    assert got["live"]["up"] is True and got["live"]["busy"] is False
    assert got["live"]["pid"] == d.pid
    age = got["live"]["heartbeat_age_s"]
    assert age is None or age >= 0, age
    assert got["consistent"] is True, "file.pid == live.pid while up"

    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(cli_main, ["daemon", "identity", "--json"], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    assert _strip_age(json.loads(r.output)) == _strip_age(verb.run(root, {})), (
        "the twin prints a different dict than the verb returns")

    # the daemon stops: the file still answers, live says down
    stop = CliRunner().invoke(cli_main, ["daemon", "stop"], catch_exceptions=False)
    assert stop.exit_code == 0, stop.output
    d.proc.poll()
    wait_for(lambda: not dm.ping(root, timeout=0.3, retries=0), what="the daemon to stop answering")
    down = verb.run(root, {})
    assert down["live"]["up"] is False
    assert down["pid"] == d.pid and down["verb_schema_hash"] == on_disk["verb_schema_hash"]


def test_ac5_with_no_file_and_no_daemon_the_verb_is_absent(store):
    """R5: missing file and no daemon up: `VerbAbsentError` ("this store has never recorded an
    identity"), the one condition that licenses a fallback. RED at base: the verb is unknown."""
    with pytest.raises(verbs.VerbAbsentError, match="never recorded"):
        verbs.VERBS[VERB].run(store.root, {})


def test_ac5_with_no_file_and_a_daemon_up_the_error_is_plain_and_names_the_path(store):
    """R5: a daemon that failed R3 (no file, daemon up) is a plain `VerbError` naming the path,
    NOT `VerbAbsentError` (absent would license a fallback for a store that is being served)."""
    d = store.daemon(gate=False)
    (store.root / f"{IDENTITY}.tmp.{d.pid}").mkdir()
    d.open_gate()
    d.wait_up()
    with pytest.raises(verbs.VerbError) as ei:
        verbs.VERBS[VERB].run(store.root, {})
    assert not isinstance(ei.value, verbs.VerbAbsentError), "a served store is not absent"
    assert IDENTITY in str(ei.value), str(ei.value)


# =============================================================================== AC-6 (R6, R7) ===

def test_ac6_ping_carries_the_same_schema_hash_as_the_file(store):
    """R6: `daemon.call(root, "ping")["result"]["verb_schema_hash"]` equals the file's, through
    the wire (not a hand-built dict: bsd impression `faked_wire_field`). RED at base."""
    d = store.daemon()
    data = d.read_identity()
    ping = dm.call(store.root, "ping")["result"]
    assert ping["verb_schema_hash"] == data["verb_schema_hash"] == verbs.verb_schema_hashes()[0]


_WHICH_RMX = re.compile(r"""shutil\.which\(\s*["']rmx["']|\bwhich rmx\b""")


def _which_rmx_sites(text: str) -> list:
    return [ln for ln in text.splitlines() if _WHICH_RMX.search(ln)]


def test_r7_no_which_rmx_in_the_daemon_or_the_verbs():
    """R7 (a guard on a stated rule, bug-028 / task 4.6): the binary a daemon records is
    `$RMX_BIN` or argv[0], never `which rmx`. It plants its must-fail case: the matcher flags both
    spellings. NOTE: passes at base by design (the rule already holds); it is here to stay true."""
    assert _which_rmx_sites('p = shutil.which("rmx")\n') and _which_rmx_sites("# run which rmx\n"), (
        "the guard's matcher cannot fire")
    for rel in ("daemon.py", "verbs.py"):
        text = (SRC / "refmatrix" / rel).read_text(encoding="utf-8")
        assert not _which_rmx_sites(text), f"{rel}: {_which_rmx_sites(text)}"
