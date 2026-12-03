"""A small HTTP-over-unix-socket client and a real verb-host daemon harness (task 24.2 RED).

Not a test module (no `test_` prefix). `tests/test_verb_host_http.py` uses it; task 24.3 (the hub's
verb socket, which reuses `refmatrix.httpsock`) is meant to reuse the CLIENT half unchanged.

Two halves.

1. `HttpUnixClient`: stdlib only. One request is one AF_UNIX connection: `POST /v1/verbs/<name>`
   with a JSON body, the response read by its `Content-Length`. It never retries and never hides a
   transport failure: a connection closed before a status line is `NoResponse` (a `ConnectionError`),
   so a test can tell a reset (R10: a client mid-request when the daemon fast-exits) from an
   answer. `open_idle()` hands back a raw connected socket that sends nothing (AC-11).

2. `HostDaemon` / `HostStore`: the shipped `Daemon(root).serve_forever()` on the main thread of a
   CHILD process (the daemon a user runs is its own process too, so SIGKILL is a real daemon
   death and a fast-exit is a real `os._exit(2)`), exactly as `tests/held_writer.py` and
   `tests/test_store_identity.py` build theirs. Nothing below the socket is faked: the dispatcher,
   the lanes, the ops, the Store and the host's own request handler are the shipped ones. The
   seams, all in the child and all registered in `workflow/test_mock_registry.md` (task 24.2 row):

   - FIXTURE VERBS, registered in `verbs.VERBS` before the daemon starts (the spec's AC-13 names a
     fixture verb itself). A gate verb parks on a control file; the rest are small probes (what
     `CALLER` holds, which thread ran, an exception of a named class, a write that is not
     confirmable). They are the only way to hold a lane or to raise a typed error on demand.
   - a WRITER HOLDER: one test-owned thread that takes and frees the real `d._store_lock` on a
     control file (the `HeldWriterDaemon` seam, unchanged in kind).
   - a FAST-EXIT TRIGGER: one thread that calls the shipped `Daemon._fast_exit_if_invalidated`
     with the DuckDB message the real detector sees (the `IdentityDaemon` seam).
   - a CONNECT SPY: `socket.socket.connect` wrapped to RECORD (and then perform) every connect the
     child makes to its OWN line-JSON socket, so "no self-dial" (R2, AC-2) is a count, not a hope.

   How a fixture verb is declared: the `@verb` fields of task 24.2a (`writes`, `idempotent_by`,
   `tier`) are passed to `verbs.verb(...)` when it accepts them, and set on the registered `Verb`
   when it does not yet (the base tree), so one harness serves both sides of 24.2a's build. The
   shape assumed is 24.2a R14's: `idempotent_by` is a dict keyed by action, `"*"` for a verb with
   no actions; `writes` is a bool.

Every root is under `rmx_sandbox.short_root` (macOS `sun_path` ~104 bytes) and stopped at teardown;
nothing here touches a live store.
"""
from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import rmx_sandbox  # tests/sandbox_site, on sys.path via tests/conftest.py
from tests.held_writer import QUIET_ENV
from tests.task21_1_support import rmx_env
from tests.timing import HANG_GUARD_S, wait_for

HTTP_SOCKET_NAME = "rmxd-http.sock"
IDENTITY_NAME = "identity.json"
# The identity record is written right after the sockets bind, so by the time ping answers it
# exists: this bounds a write that already happened. Short on purpose, so a daemon without the
# feature fails at once instead of sitting out the hang guard.
RECORD_WAIT_S = 5.0


# ============================================================================== the client ===

class NoResponse(ConnectionError):
    """The connection ended before a status line: a reset, an EOF, a closed socket."""


@dataclass
class HttpResponse:
    status: int
    headers: dict = field(default_factory=dict)       # lower-cased names
    raw: bytes = b""

    @property
    def json(self) -> dict:
        return json.loads(self.raw.decode("utf-8")) if self.raw else {}

    @property
    def error(self) -> dict:
        return self.json.get("error") or {}

    @property
    def type(self) -> "str | None":
        return self.error.get("type")


def replayed(obj) -> bool:
    """True when a `replayed: true` appears anywhere in a response body. R8 says a synchronous
    keyed write answers `200` with `"replayed": true`, and 24.2a R14 says a stored-field verb
    answers `{"recorded": false, "replayed": true}`; where a submitted job carries it is not
    pinned, so the job tests search the whole body and the synchronous ones assert the spec's
    own position."""
    if isinstance(obj, dict):
        return obj.get("replayed") is True or any(replayed(v) for v in obj.values())
    if isinstance(obj, list):
        return any(replayed(v) for v in obj)
    return False


class HttpUnixClient:
    def __init__(self, sock_path: Path, *, timeout: float = HANG_GUARD_S):
        self.sock_path = Path(sock_path)
        self.timeout = timeout
        self._pool: "ThreadPoolExecutor | None" = None

    def connect(self, timeout: "float | None" = None) -> socket.socket:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout if timeout is None else timeout)
        s.connect(str(self.sock_path))
        return s

    def open_idle(self) -> socket.socket:
        """A connected socket that has sent nothing."""
        return self.connect()

    def request(self, method: str, path: str, *, body: "dict | bytes | None" = None,
                headers: "dict | None" = None, timeout: "float | None" = None) -> HttpResponse:
        if isinstance(body, dict):
            payload = json.dumps(body).encode("utf-8")
        else:
            payload = body or b""
        head = [f"{method} {path} HTTP/1.1", "Host: rmx", "Connection: close"]
        if body is not None:
            head += ["Content-Type: application/json", f"Content-Length: {len(payload)}"]
        for k, v in (headers or {}).items():
            head.append(f"{k}: {v}")
        data = ("\r\n".join(head) + "\r\n\r\n").encode("ascii") + payload
        s = self.connect(timeout)
        try:
            s.sendall(data)
            return self._read_response(s)
        finally:
            s.close()

    @staticmethod
    def _read_response(s: socket.socket) -> HttpResponse:
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                raise NoResponse(f"connection closed before a status line ({len(buf)} bytes read)")
            buf += chunk
        head, _, rest = buf.partition(b"\r\n\r\n")
        lines = head.decode("iso-8859-1").split("\r\n")
        status = int(lines[0].split(" ", 2)[1])
        headers = {}
        for ln in lines[1:]:
            k, _, v = ln.partition(":")
            headers[k.strip().lower()] = v.strip()
        want = int(headers.get("content-length", "0"))
        while len(rest) < want:
            chunk = s.recv(65536)
            if not chunk:
                raise NoResponse(f"connection closed mid-body ({len(rest)} of {want} bytes)")
            rest += chunk
        return HttpResponse(status=status, headers=headers, raw=rest[:want] if want else rest)

    def verb(self, name: str, args: "dict | None" = None, *, session: "str | None" = "S-red242",
             caller: "dict | None" = None, deadline_s: "float | None" = None,
             mode: "str | None" = None, idempotency_key: "str | None" = None,
             schema: "str | None" = None, timeout: "float | None" = None,
             method: str = "POST", path: "str | None" = None, extra: "dict | None" = None
             ) -> HttpResponse:
        """`POST /v1/verbs/<name>` with R5's body. `session=None` omits the field (the 400 row)."""
        body: dict = {"args": args or {}}
        if session is not None:
            body["session"] = session
        if caller is not None:
            body["caller"] = caller
        if deadline_s is not None:
            body["deadline_s"] = deadline_s
        if mode is not None:
            body["mode"] = mode
        if idempotency_key is not None:
            body["idempotency_key"] = idempotency_key
        body.update(extra or {})
        headers = {"X-Rmx-Schema": schema} if schema is not None else None
        return self.request(method, path or f"/v1/verbs/{name}", body=body, headers=headers,
                            timeout=timeout)

    def verb_async(self, *a, **kw) -> "Future[HttpResponse]":
        """The same call on a thread; `.result(timeout)` gives the response or raises."""
        if self._pool is None:
            self._pool = ThreadPoolExecutor(max_workers=64, thread_name_prefix="http-client")
        return self._pool.submit(self.verb, *a, **kw)

    def close(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
            self._pool = None


# ======================================================================== the child process ===

_CHILD = r'''
import os, socket, sys, threading, time, typing
from pathlib import Path
from refmatrix import daemon as dm, verbs

root, ctl, fx = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
fx.mkdir(exist_ok=True)

# --- the connect spy (R2): record every connect THIS process makes to its OWN line-JSON socket
_own = os.path.abspath(str(dm.socket_path(root)))
_real_connect = socket.socket.connect


def _spy(self, addr):
    try:
        if os.path.abspath(os.fsdecode(addr)) == _own:
            with open(ctl / "self-dials.log", "a") as f:
                f.write(f"{time.time()} {threading.current_thread().name}\n")
    except (TypeError, ValueError):
        pass                                   # a non-path address (an inet connect): not ours
    return _real_connect(self, addr)


socket.socket.connect = _spy


# --- the fixture verbs
def _reg(name, fn, desc, **decl):
    """Register with the 24.2a `@verb` fields when the decorator takes them, else set them."""
    try:
        verbs.verb(name, desc, **decl)(fn)
    except TypeError:
        verbs.verb(name, desc)(fn)
        for k, v in decl.items():
            setattr(verbs.VERBS[name], k, v)


def _gate(gate):
    with open(fx / f"{gate}.entered", "a") as f:
        f.write("1\n")
    t0 = time.monotonic()
    while not (fx / f"{gate}.release").exists():
        if time.monotonic() - t0 > 90:
            raise RuntimeError(f"gate {gate} was never released")
        time.sleep(0.01)


def fx_gate(root: Path, gate: str, *, timeout: "float | None" = None) -> dict:
    _gate(gate)
    return {"gate": gate, "timeout": timeout}


def fx_echo(root: Path, *, timeout: "float | None" = None) -> dict:
    cv = getattr(verbs, "CALLER", None)
    c = cv.get() if cv is not None else None
    fields = ("session", "invocation", "hook_event", "prompt_id", "agent_id", "in_host")
    return {"timeout": timeout, "thread": threading.current_thread().name,
            "caller": ({k: getattr(c, k, None) for k in fields} if c is not None else None)}


def fx_mark(root: Path, name: str) -> dict:
    (fx / f"ran-{name}").write_text("1")
    return {"ran": name}


def fx_raise(root: Path, kind: str, message: str = "boom") -> dict:
    cls = {"VerbError": verbs.VerbError, "VerbArgsError": verbs.VerbArgsError,
           "VerbBusyError": verbs.VerbBusyError, "VerbAbsentError": verbs.VerbAbsentError,
           "SessionUnresolved": verbs.SessionUnresolved, "RuntimeError": RuntimeError}[kind]
    raise cls(message)


def fx_invalidate(root: Path) -> dict:
    raise RuntimeError("Failed to delete all rows from index")


def fx_local_write(root: Path) -> dict:
    return verbs.local_write(root, lambda s: {"opened": True}, partition=None)


def fx_write_gate(root: Path, gate: str) -> dict:
    _gate(gate)
    return {"gate": gate}


def fx_unconfirmable(root: Path, gate: str) -> dict:
    with open(fx / f"runs-{gate}.log", "a") as f:
        f.write("start\n")
    _gate(gate)
    with open(fx / f"runs-{gate}.log", "a") as f:
        f.write("effect\n")
    return {"gate": gate}


def fx_hub_only(root: Path) -> dict:
    return {"served": "by the hub"}


def _second_reader_got_the_mirror_lock() -> bool:
    """A second reader's NON-BLOCKING try of the daemon's shared mirror use-lock, made from a
    thread of its own while the caller's read is still running (bsd-0910 B1)."""
    got: list = []

    def run():
        lk = d._mem_mirror.acquire_use()
        ok = lk.acquire(blocking=False)
        got.append(ok)
        if ok:
            lk.release()

    t = threading.Thread(target=run, name="test-second-reader")
    t.start()
    t.join(30)
    return got[0]


def fx_mirror_probe(root: Path) -> dict:
    """`verbs.snapshot_read` in this host runs a `fn` that makes the second reader's try while
    it runs (the read is held open by the join, not a sleep). The control is the same try from a
    plain `_read_with_fallback` read on the mirror, so a probe that cannot see a held lock is
    named in the answer."""
    part = d.store._partition_name
    in_host = verbs.snapshot_read(
        root, lambda st: {"second_reader_got_it": _second_reader_got_the_mirror_lock()},
        partition=part)
    control = dm._read_with_fallback(d, part, lambda st: _second_reader_got_the_mirror_lock())
    return {"mirror_ready": d._mem_mirror.ready,
            "in_host_read_second_reader_got_it": in_host["second_reader_got_it"],
            "control_mirror_read_second_reader_got_it": control}


_reg("rmx_fx_gate", fx_gate, "FIXTURE: park on a gate file (a read)")
_reg("rmx_fx_echo", fx_echo, "FIXTURE: what the host handed this verb")
_reg("rmx_fx_mark", fx_mark, "FIXTURE: leave a marker that the verb ran")
_reg("rmx_fx_raise", fx_raise, "FIXTURE: raise the named exception")
_reg("rmx_fx_invalidate", fx_invalidate, "FIXTURE: raise a DuckDB invalidation")
_reg("rmx_fx_local_write", fx_local_write, "FIXTURE: reach local_write inside the host",
     writes=True, idempotent_by={"*": "natural"})
_reg("rmx_fx_write_gate", fx_write_gate, "FIXTURE: park on a gate file (a write)",
     writes=True, idempotent_by={"*": "natural"})
_reg("rmx_fx_unconfirmable", fx_unconfirmable, "FIXTURE: a write that cannot be confirmed",
     writes=True, idempotent_by={"*": None})
_reg("rmx_fx_hub_only", fx_hub_only, "FIXTURE: a hub-tier verb", tier="hub")
_reg("rmx_fx_mirror_probe", fx_mirror_probe,
     "FIXTURE: can a second reader take the mirror lock while an in-host snapshot_read runs")

d = dm.Daemon(root)


def _holder():
    held = False
    while True:
        want = (ctl / "hold").exists()
        if want and not held:
            d._store_lock.acquire()
            held = True
            (ctl / "held").write_text("1")
        elif held and not want:
            (ctl / "held").unlink()
            d._store_lock.release()
            held = False
        time.sleep(0.01)


def _fast_exit_trigger():
    while not (ctl / "fast-exit").exists():
        time.sleep(0.02)
    d._fast_exit_if_invalidated(RuntimeError("Failed to delete all rows from index"),
                                "verb host test")


threading.Thread(target=_holder, name="test-writer-holder", daemon=True).start()
threading.Thread(target=_fast_exit_trigger, name="test-fast-exit-trigger", daemon=True).start()
d.serve_forever()
'''


class HostDaemon:
    """A real daemon child on `root` (see the module docstring for what is real)."""

    def __init__(self, root: Path, *, fx: Path, serial: int, env: "dict | None" = None,
                 wait: bool = True):
        self.root = Path(root)
        self.fx = Path(fx)
        self.ctl = self.root.parent / f"host-{serial}.ctl"
        self.ctl.mkdir()
        self.env = rmx_env(self.root, **{**QUIET_ENV, **(env or {})})
        self.stderr_path = self.root.parent / f"host-{serial}.stderr.log"
        self.log = open(self.stderr_path, "wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-c", _CHILD, "rmx-verb-host", str(self.root), str(self.ctl),
             str(self.fx)],
            env=self.env, cwd=str(self.root.parent), stdout=self.log, stderr=subprocess.STDOUT)
        if wait:
            self.wait_up()

    # ---- lifecycle ------------------------------------------------------------------------
    @property
    def pid(self) -> int:
        return self.proc.pid

    def wait_up(self) -> None:
        from refmatrix import daemon as dm
        wait_for(lambda: self.proc.poll() is not None or dm.ping(self.root, timeout=0.5, retries=0),
                 what=f"the daemon on {self.root} to answer ping")
        assert self.proc.poll() is None, (
            f"daemon exited rc={self.proc.returncode} before it answered: {self.stderr_tail()}"
            f"\n--- rmxd.log tail:\n{self.rmxd_log()[-3000:]}")

    def stderr_tail(self, n: int = 3000) -> str:
        return (self.stderr_path.read_text(errors="replace")[-n:]
                if self.stderr_path.exists() else "")

    def rmxd_log(self) -> str:
        p = self.root / "rmxd.log"
        return p.read_text(errors="replace") if p.exists() else ""

    def kill(self) -> None:
        """A real daemon death: SIGKILL, no shutdown path runs."""
        if self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=HANG_GUARD_S)
        if not self.log.closed:
            self.log.close()

    def stop(self) -> None:
        """A clean stop (SIGTERM; the daemon drains)."""
        (self.ctl / "hold").unlink(missing_ok=True)
        if self.proc.poll() is None:
            self.proc.send_signal(signal.SIGCONT)
            self.proc.terminate()
            try:
                self.proc.wait(timeout=HANG_GUARD_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=HANG_GUARD_S)
        if not self.log.closed:
            self.log.close()

    def freeze(self) -> None:
        """SIGSTOP: alive and not answering (the busy state a real wedged daemon is in)."""
        os.kill(self.proc.pid, signal.SIGSTOP)

    def thaw(self) -> None:
        os.kill(self.proc.pid, signal.SIGCONT)

    def fast_exit(self) -> None:
        (self.ctl / "fast-exit").write_text("1")

    # ---- the HTTP surface -----------------------------------------------------------------
    @property
    def http_path(self) -> Path:
        return self.root / HTTP_SOCKET_NAME

    def identity(self) -> dict:
        p = self.root / IDENTITY_NAME
        wait_for(p.exists, timeout=RECORD_WAIT_S, what=f"{IDENTITY_NAME} beside rmxd.sock")
        return json.loads(p.read_text(encoding="utf-8"))

    def client(self) -> HttpUnixClient:
        """A client on the host's HTTP socket. Asserts the daemon recorded one and bound it, so a
        daemon without the feature fails HERE, naming the missing socket, not in a later step."""
        ident = self.identity()
        assert ident.get("http_socket"), (
            f"identity.json http_socket is {ident.get('http_socket')!r} "
            f"(http_error={ident.get('http_error')!r}): {HTTP_SOCKET_NAME} was never bound "
            f"under {self.root}")
        assert self.http_path.exists(), f"{HTTP_SOCKET_NAME} is recorded but absent under {self.root}"
        return HttpUnixClient(self.http_path)

    # ---- gates and holds ------------------------------------------------------------------
    def entered(self, gate: str) -> int:
        p = self.fx / f"{gate}.entered"
        return len(p.read_text().splitlines()) if p.exists() else 0

    def wait_entered(self, gate: str, n: int = 1) -> None:
        wait_for(lambda: self.entered(gate) >= n or self.proc.poll() is not None,
                 what=f"{n} caller(s) to be parked in gate {gate!r}")
        assert self.proc.poll() is None, f"daemon died: {self.stderr_tail()}"

    def release(self, gate: str) -> None:
        (self.fx / f"{gate}.release").write_text("1")

    def ran(self, name: str) -> bool:
        return (self.fx / f"ran-{name}").exists()

    def runs(self, gate: str) -> "list[str]":
        p = self.fx / f"runs-{gate}.log"
        return p.read_text().splitlines() if p.exists() else []

    def hold_writer(self) -> None:
        (self.ctl / "hold").write_text("1")
        wait_for(lambda: (self.ctl / "held").exists() or self.proc.poll() is not None,
                 what="the holder thread to take the daemon's _store_lock")
        assert self.proc.poll() is None, f"daemon died taking the hold: {self.stderr_tail()}"

    def release_writer(self) -> None:
        (self.ctl / "hold").unlink(missing_ok=True)
        wait_for(lambda: not (self.ctl / "held").exists() or self.proc.poll() is not None,
                 what="the holder thread to release the daemon's _store_lock")

    def self_dials(self) -> int:
        p = self.ctl / "self-dials.log"
        return len(p.read_text().splitlines()) if p.exists() else 0

    # ---- the files the host writes --------------------------------------------------------
    def cli_rows(self) -> "list[dict]":
        p = self.root / "cli.log"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]

    def facts_lines(self) -> "list[str]":
        p = self.root / "facts.log"
        return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


class HostStore:
    """A short sandbox store `<base>/proj/.refmatrix` (initialised), its fixture dir, and the
    daemons started on it. `start()` again after a `kill()` is the launchd respawn."""

    def __init__(self, tag: str = "vh", *, pad_root_to: "int | None" = None):
        base = Path(rmx_sandbox.short_root(tag))
        if pad_root_to is not None:
            # a project directory name padded so len(str(root)) == pad_root_to (AC-5)
            fixed = len(str(base / ".refmatrix")) + 1
            proj = "p" * max(1, pad_root_to - fixed)
            self.root = base / proj / ".refmatrix"
        else:
            self.root = base / "proj" / ".refmatrix"
        self.base = base
        self.root.mkdir(parents=True)
        self.fx = base / "fx"
        self.fx.mkdir()
        from refmatrix.store import Store
        s = Store(self.root)
        try:
            s.init()
        finally:
            s.close()
        self.daemons: "list[HostDaemon]" = []

    def start(self, *, wait: bool = True, **env) -> HostDaemon:
        d = HostDaemon(self.root, fx=self.fx, serial=len(self.daemons), env=env or None,
                       wait=wait)
        self.daemons.append(d)
        return d

    def close(self) -> None:
        for d in self.daemons:
            d.stop()
        shutil.rmtree(self.base, ignore_errors=True)


# ================================================================================ readers ===

def catalog_rows(root: Path, sql: str, params: tuple = ()) -> list:
    """Rows of a SELECT against the store's catalog, opened in this process. ONLY for a root whose
    daemon has stopped (a clean stop or a SIGKILL): it opens the writer slot."""
    from refmatrix.store import Store
    s = Store(Path(root))
    try:
        return s._connect().execute(sql, params).fetchall()
    finally:
        s.close()


def memory_rows(root: Path, name: str) -> int:
    return int(catalog_rows(root, "SELECT count(*) FROM entities WHERE kind='memory' AND name=?",
                            (name,))[0][0])


def key_rows(root: Path, key_prefix: str) -> int:
    return int(catalog_rows(root, "SELECT count(*) FROM idempotency_keys WHERE key LIKE ?",
                            (key_prefix + "%",))[0][0])


_CLI = r'''
import duckdb, sys
log = sys.argv[1]
_real = duckdb.connect


def _spy(*a, **k):
    with open(log, "a") as f:
        f.write(str(a[0] if a else k.get("database")) + "\n")
    return _real(*a, **k)


duckdb.connect = _spy
from refmatrix.cli import main
sys.argv = ["rmx"] + sys.argv[2:]
main()
'''


@dataclass
class CliRun:
    rc: int
    out: str
    err: str
    opened: "list[str]"        # every duckdb.connect the CLI process made


def run_verb_cli(root: Path, name: str, args: dict, *, session: "str | None" = None,
                 timeout: float = HANG_GUARD_S, **env) -> CliRun:
    """`rmx verb run <name> [--session S]` as a real child, the args JSON on stdin (R11). The
    child's `duckdb.connect` is wrapped to RECORD the catalog files it opens (AC-10: a busy
    daemon must leave "no catalog file opened"); the call still goes through."""
    spy = Path(root).parent / "cli-duckdb-opens.log"
    spy.unlink(missing_ok=True)
    argv = ["verb", "run", name, "--json"] + (["--session", session] if session else [])
    p = subprocess.run([sys.executable, "-c", _CLI, str(spy), *argv],
                       input=json.dumps({"args": args}), env=rmx_env(root, **env),
                       cwd=str(Path(root).parent), capture_output=True, text=True,
                       timeout=timeout)
    opened = spy.read_text().splitlines() if spy.exists() else []
    return CliRun(p.returncode, p.stdout, p.stderr, opened)
