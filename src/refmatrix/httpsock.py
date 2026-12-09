"""The HTTP-over-unix-socket server the verb hosts share (task 24.2 d4, ADR 0008 #selector).

Why its own module (ADR 0008 #layering, Q173 = a, L424): the daemon and the hub are engine
modules and may not import `verbs` (ADR 0006 L2). This module is engine too, and knows no verb.
It holds

- the HOST SLOT: `refmatrix.verbs_host` registers itself here when `refmatrix.verbs` is imported,
  and the daemon (24.2) and the hub (24.3) read the slot when they bind. A process with no host
  registered binds no HTTP socket and says so (`http_error`), never a silent absence;
- the IN-HOST MARKER: a thread-local the host sets in a lane thread around a verb call. The
  daemon's own `call` and `ping` read it, so every call code running in the host makes to the
  host's own root becomes an in-process `Daemon.dispatch` (ADR 0008 #short-circuit, Q174 = a):
  the cut sits at the socket primitive, so no route from a verb to its own daemon is missed;
- `HttpServer`: ONE selector thread reads every connection non-blocking and submits only a
  complete, parsed request to a lane, so an idle or half-sent client holds no lane thread
  (bug-041's shape); the body cap and the arrival deadline are enforced there;
- `Lane`: a bounded executor with its own admission (the wait lane answers 503 at once when it
  is full, d3).

The server has no dependency outside the stdlib (d4). 24.3 reuses it for the hub (`hub-http.sock`),
adding only the HUB MARKER (`InHub`, `bounded`) beside the store host's."""
from __future__ import annotations

import json
import os
import selectors
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

# R5: the body cap and the arrival deadline of a whole request on the selector thread.
MAX_BODY_BYTES = 8 * 1024 * 1024
ARRIVAL_DEADLINE_S = 30.0
MAX_HEAD_BYTES = 64 * 1024
# macOS `sun_path` holds 104 bytes; a path of 104 or more cannot be bound (R4).
SUN_PATH_MAX = 104

_REASONS = {200: "OK", 202: "Accepted", 400: "Bad Request", 404: "Not Found",
            405: "Method Not Allowed", 409: "Conflict", 410: "Gone", 413: "Payload Too Large",
            422: "Unprocessable Entity", 424: "Failed Dependency", 425: "Too Early",
            500: "Internal Server Error", 503: "Service Unavailable", 504: "Gateway Timeout"}


# ================================================================================ the host slot ===

_HOST: "Any | None" = None
_HOST_LOCK = threading.Lock()


def register_host(host: Any) -> None:
    """Called by `refmatrix.verbs_host` at import (ADR 0008 #host-registration). The last
    registration wins: one host per process."""
    global _HOST
    with _HOST_LOCK:
        _HOST = host


def registered_host() -> "Any | None":
    return _HOST


def load_host() -> "Any | None":
    """The registered host, importing the host module first when none is registered (task 24.3
    R1). The hub is started by `rmx hub start` (whose entry imports `refmatrix.verbs_host`, ADR
    0008 #host-registration) AND bare, as `Hub(...).run()` in a test or an embedding process;
    a hub that bound no HTTP socket for the second reason would be a silent absence. The engine
    still imports no `verbs`: this module imports the host member by name, and the host
    registers itself in the slot (the one hand-off the ADR allows)."""
    if _HOST is None:
        import importlib
        importlib.import_module("refmatrix.verbs_host")
    return _HOST


NO_HOST_ERROR = ("no verb host registered: this process never imported refmatrix.verbs "
                 "(the CLI entries that start a daemon import it; ADR 0008 #host-registration)")


# ============================================================================= the in-host marker ===

@dataclass
class InHost:
    """What a lane thread carries while the host runs a verb in it.

    `daemon` is the serving daemon (anything with `dispatch` and `root`); `deadline` is the
    request's absolute `time.monotonic()` deadline, which bounds every in-process dispatch the
    verb makes (R7); `key` is the request's idempotency key when its class is `"transaction"`,
    passed to each keyed op as `<key>#<index>` (R8); `handler` is the host's per-daemon state
    (the job registry for `rmx_job`)."""
    daemon: Any
    deadline: "float | None" = None
    key: "str | None" = None
    verb: "str | None" = None
    handler: Any = None
    keyed_ops: int = 0
    replayed_ops: int = 0
    warnings: "list[str]" = field(default_factory=list)

    def next_key(self) -> "str | None":
        if self.key is None:
            return None
        k = f"{self.key}#{self.keyed_ops}"
        self.keyed_ops += 1
        return k


_LOCAL = threading.local()


def in_host() -> "InHost | None":
    return getattr(_LOCAL, "marker", None)


def _store_dir(root: "Path | str") -> str:
    return os.path.realpath(os.fspath(root))


def in_host_for(root: "Path | str") -> "InHost | None":
    """The marker when this thread runs inside the host of `root`'s daemon, else None."""
    m = in_host()
    if m is None:
        return None
    try:
        same = _store_dir(m.daemon.root) == _store_dir(root)
    except (OSError, TypeError, ValueError):
        return None
    return m if same else None


@dataclass
class InHub(InHost):
    """What a lane thread of the HUB's verb host carries while it runs a verb (task 24.3 d7, d14).

    The same bookkeeping as `InHost` (the request's `deadline`, the keyed-op counter, the
    warnings), with `daemon` = the hub, which has no store to dispatch into: `hub.dispatch`
    serves a hub op in process (`verbs._hub_rpc`), and `bounded` limits every dial the verb makes
    to another store's daemon by `deadline` (the 25 s synchronous clamp, R9). It lives in its OWN
    thread-local slot, so `in_host_for` (a store's host) never reads a hub marker."""


def in_hub() -> "InHub | None":
    """The marker when this thread runs a verb in the hub's host, else None."""
    return getattr(_LOCAL, "hub_marker", None)


def bounded(timeout: "float | None") -> "float | None":
    """`timeout` bounded by what is left of the hub request's deadline (R9): the ONE clamp every
    dial and every budgeted write reads. Outside the hub it is `timeout` unchanged; `None`
    (unbounded) inside the hub is what is left. Never below 1 ms."""
    m = in_hub()
    if m is None or m.deadline is None:
        return timeout
    left = max(0.001, m.deadline - time.monotonic())
    return left if timeout is None else min(float(timeout), left)


class entering:
    """`with entering(marker):` sets the marker for the block and restores the prior one. An
    `InHub` marker goes in the hub slot, an `InHost` in the store host's."""

    def __init__(self, marker: InHost):
        self.marker = marker
        self._attr = "hub_marker" if isinstance(marker, InHub) else "marker"
        self._prev: "InHost | None" = None

    def __enter__(self) -> InHost:
        self._prev = getattr(_LOCAL, self._attr, None)
        setattr(_LOCAL, self._attr, self.marker)
        return self.marker

    def __exit__(self, *exc) -> None:
        setattr(_LOCAL, self._attr, self._prev)


# ===================================================================================== requests ===

@dataclass
class Request:
    method: str
    path: str
    headers: "dict[str, str]"           # lower-cased names
    body: bytes
    t_arrival: float                    # time.monotonic() of the first byte
    t_arrival_epoch: float              # time.time() of the first byte
    t_complete: float                   # time.monotonic() when the request was whole


@dataclass
class Response:
    status: int
    body: Any                           # a JSON-able object
    headers: "dict[str, str]" = field(default_factory=dict)


@dataclass
class Routed:
    """A request the host accepted: run `work()` on `lane`; `rejected()` answers when the lane
    is full (the wait lane, d3)."""
    lane: str
    work: "Callable[[], Response]"
    rejected: "Callable[[], Response]"


def encode_response(resp: Response, *, default: "Callable | None" = None) -> bytes:
    try:
        payload = json.dumps(resp.body, default=default).encode("utf-8")
    except (TypeError, ValueError) as exc:
        # A result that cannot be serialised is the server's fault, never a silent drop.
        resp = Response(500, {"ok": False, "error": {
            "type": "InternalError", "message": f"the response is not JSON: {exc!r}"}})
        payload = json.dumps(resp.body).encode("utf-8")
    head = [f"HTTP/1.1 {resp.status} {_REASONS.get(resp.status, 'Status')}",
            "Content-Type: application/json", f"Content-Length: {len(payload)}",
            "Connection: close"]
    head += [f"{k}: {v}" for k, v in resp.headers.items()]
    return ("\r\n".join(head) + "\r\n\r\n").encode("ascii") + payload


# ======================================================================================== lanes ===

class Lane:
    """A bounded executor. `reject_when_full`: admission refuses once `workers` requests are in
    the lane (queued or running), so a caller is answered at once instead of queueing (the wait
    lane, d3). Otherwise requests queue and the host's own deadline drop applies."""

    def __init__(self, name: str, workers: int, *, reject_when_full: bool = False,
                 thread_prefix: "str | None" = None):
        self.name = name
        self.workers = max(1, int(workers))
        self.reject_when_full = reject_when_full
        self.pool = ThreadPoolExecutor(max_workers=self.workers,
                                       thread_name_prefix=thread_prefix or f"rmxd-verb-{name}")
        self._lock = threading.Lock()
        self._in = 0

    def admit(self, fn: "Callable[[], None]") -> bool:
        with self._lock:
            if self.reject_when_full and self._in >= self.workers:
                return False
            self._in += 1

        def _run() -> None:
            try:
                fn()
            finally:
                with self._lock:
                    self._in -= 1
        try:
            self.pool.submit(_run)
        except RuntimeError:            # the pool is shut down: the daemon is stopping
            with self._lock:
                self._in -= 1
            raise
        return True


# ======================================================================================= server ===

class _Conn:
    __slots__ = ("sock", "buf", "t0", "t0_epoch")

    def __init__(self, sock: socket.socket):
        self.sock = sock
        self.buf = bytearray()
        self.t0 = time.monotonic()
        self.t0_epoch = time.time()


class HttpServer:
    """The selector loop over one listening unix socket.

    `route(req) -> Routed | Response` is the host's; the server writes a `Response` itself, and
    submits a `Routed` to its lane. The lane thread writes the answer and closes the connection.
    `log(msg)` is the daemon's log line writer."""

    def __init__(self, path: Path, route: "Callable[[Request], Routed | Response]",
                 lanes: "dict[str, Lane]", log: "Callable[[str], None]", *,
                 json_default: "Callable | None" = None,
                 arrival_deadline_s: float = ARRIVAL_DEADLINE_S,
                 max_body_bytes: int = MAX_BODY_BYTES):
        self.path = Path(path)
        self.route = route
        self.lanes = lanes
        self.log = log
        self.json_default = json_default
        self.arrival_deadline_s = arrival_deadline_s
        self.max_body_bytes = max_body_bytes
        self._stop = threading.Event()
        self._srv: "socket.socket | None" = None
        self._thread: "threading.Thread | None" = None
        self._conns: "dict[int, _Conn]" = {}

    # ---- lifecycle ------------------------------------------------------------------------
    def bind(self) -> None:
        """Bind and listen (mode 0o600). Raises `OSError` naming the path; the caller records
        it. A path of 104 bytes or more is refused before any bind (R4)."""
        n = len(os.fsencode(str(self.path)))
        if n >= SUN_PATH_MAX:
            raise OSError(f"HTTP socket path {self.path} is {n} bytes; AF_UNIX allows at most "
                          f"{SUN_PATH_MAX - 1} (macOS sun_path); not bound")
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            srv.bind(str(self.path))
            os.chmod(self.path, 0o600)
            srv.listen(128)
            srv.setblocking(False)
        except OSError:
            srv.close()
            raise
        self._srv = srv

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="rmxd-http-selector",
                                        daemon=True)
        self._thread.start()

    def stop(self, timeout_s: float = 2.0) -> None:
        """Stop the selector, close every open connection and the listener, and unlink the
        socket file. The lanes are drained by the caller's bounded path (R10). `on_stop` (set
        by the verb host: task 33.2 D9's open empty-wait counts) runs first; a failure in it is
        one log line, and the stop goes on."""
        cb = getattr(self, "on_stop", None)
        if cb is not None:
            try:
                cb()
            except Exception as exc:  # noqa: BLE001 -- logged; the stop goes on
                self.log(f"http server on_stop failed: {exc!r}")
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
        try:
            if self.path.exists():
                self.path.unlink()
        except OSError as exc:
            self.log(f"http socket unlink failed: {self.path}: {exc!r}")

    # ---- the loop -------------------------------------------------------------------------
    def _loop(self) -> None:
        sel = selectors.DefaultSelector()
        assert self._srv is not None
        sel.register(self._srv, selectors.EVENT_READ, None)
        try:
            while not self._stop.is_set():
                try:
                    events = sel.select(timeout=0.25)
                except OSError as exc:
                    self.log(f"http selector failed: {exc!r}")
                    time.sleep(0.05)
                    continue
                for key, _mask in events:
                    if key.data is None:
                        self._accept(sel)
                    else:
                        self._readable(sel, key.data)
                self._expire(sel)
        finally:
            for c in list(self._conns.values()):
                self._drop(sel, c)
            try:
                sel.unregister(self._srv)
            except (KeyError, ValueError, OSError):
                pass
            self._srv.close()
            sel.close()

    def _accept(self, sel) -> None:
        assert self._srv is not None
        while True:
            try:
                s, _ = self._srv.accept()
            except (BlockingIOError, InterruptedError):
                return
            except OSError as exc:
                self.log(f"http accept failed: {exc!r}")
                return
            s.setblocking(False)
            c = _Conn(s)
            self._conns[s.fileno()] = c
            sel.register(s, selectors.EVENT_READ, c)

    def _drop(self, sel, c: _Conn) -> None:
        self._conns.pop(c.sock.fileno(), None)
        try:
            sel.unregister(c.sock)
        except (KeyError, ValueError, OSError):
            pass
        try:
            c.sock.close()
        except OSError:
            pass

    def _detach(self, sel, c: _Conn) -> None:
        """Hand the connection to a lane: off the selector, blocking for the answer."""
        self._conns.pop(c.sock.fileno(), None)
        try:
            sel.unregister(c.sock)
        except (KeyError, ValueError, OSError):
            pass
        c.sock.setblocking(True)
        c.sock.settimeout(10.0)

    def _expire(self, sel) -> None:
        now = time.monotonic()
        for c in list(self._conns.values()):
            if now - c.t0 > self.arrival_deadline_s:
                if c.buf:
                    self.log(f"http request incomplete after {self.arrival_deadline_s:g}s: "
                             f"{len(c.buf)} byte(s) received; connection closed, nothing ran")
                else:
                    self.log(f"http connection idle for {self.arrival_deadline_s:g}s with no "
                             f"request; closed")
                self._drop(sel, c)

    def _readable(self, sel, c: _Conn) -> None:
        try:
            chunk = c.sock.recv(65536)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            self._drop(sel, c)
            return
        if not chunk:
            self._drop(sel, c)
            return
        c.buf.extend(chunk)
        parsed = self._parse(c)
        if parsed is None:
            return
        self._detach(sel, c)
        if isinstance(parsed, Response):
            self._write(c.sock, parsed)
            return
        try:
            routed = self.route(parsed)
        except Exception as exc:  # noqa: BLE001 -- the host's own fault: a 500, logged
            self.log(f"http route failed: {exc!r}")
            routed = Response(500, {"ok": False, "error": {"type": "InternalError",
                                                           "message": repr(exc)}})
        if isinstance(routed, Response):
            self._write(c.sock, routed)
            return
        lane = self.lanes[routed.lane]

        def _work(sock=c.sock, r=routed) -> None:
            try:
                resp = r.work()
            except Exception as exc:  # noqa: BLE001 -- the work function maps verb errors
                self.log(f"http lane {lane.name} work failed: {exc!r}")
                resp = Response(500, {"ok": False, "error": {"type": "InternalError",
                                                             "message": repr(exc)}})
            self._write(sock, resp)
        try:
            admitted = lane.admit(_work)
        except RuntimeError:
            self._write(c.sock, Response(503, {"ok": False, "error": {
                "type": "VerbBusyError", "message": "the daemon is stopping"}}))
            return
        if not admitted:
            self._write(c.sock, routed.rejected())

    def _write(self, sock: socket.socket, resp: Response) -> None:
        try:
            sock.sendall(encode_response(resp, default=self.json_default))
        except OSError as exc:
            self.log(f"http response not delivered ({resp.status}): {exc!r}")
        finally:
            try:
                sock.close()
            except OSError:
                pass

    def _parse(self, c: _Conn) -> "Request | Response | None":
        buf = bytes(c.buf)
        end = buf.find(b"\r\n\r\n")
        if end < 0:
            if len(buf) > MAX_HEAD_BYTES:
                return Response(400, {"ok": False, "error": {
                    "type": "VerbArgsError", "message": "request head too large"}})
            return None
        try:
            lines = buf[:end].decode("iso-8859-1").split("\r\n")
            method, target, _ver = lines[0].split(" ", 2)
            headers = {}
            for ln in lines[1:]:
                k, sep, v = ln.partition(":")
                if sep:
                    headers[k.strip().lower()] = v.strip()
            want = int(headers.get("content-length", "0") or "0")
        except ValueError as exc:
            return Response(400, {"ok": False, "error": {
                "type": "VerbArgsError", "message": f"malformed HTTP request: {exc}"}})
        if want < 0 or want > self.max_body_bytes:
            return Response(413, {"ok": False, "error": {
                "type": "VerbArgsError",
                "message": f"body of {want} bytes exceeds the {self.max_body_bytes} byte cap"}})
        body = buf[end + 4:]
        if len(body) < want:
            return None
        return Request(method=method, path=target, headers=headers, body=body[:want],
                       t_arrival=c.t0, t_arrival_epoch=c.t0_epoch, t_complete=time.monotonic())


# ======================================================================================= client ===

def request(sock_path: "Path | str", method: str, path: str, body: "dict | None" = None, *,
            headers: "dict | None" = None, timeout: float = 30.0) -> "tuple[int, dict, bytes]":
    """One request over a unix socket: `(status, headers, raw body)`. Transport failures raise
    (`OSError`, `TimeoutError`, `ConnectionError` for a close before a status line); the caller
    classifies them. Used by `rmx verb run` (R11)."""
    payload = json.dumps(body).encode("utf-8") if body is not None else b""
    head = [f"{method} {path} HTTP/1.1", "Host: rmx", "Connection: close",
            "Content-Type: application/json", f"Content-Length: {len(payload)}"]
    head += [f"{k}: {v}" for k, v in (headers or {}).items()]
    data = ("\r\n".join(head) + "\r\n\r\n").encode("ascii") + payload
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
        s.settimeout(timeout)
        s.connect(str(sock_path))
        s.sendall(data)
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = s.recv(65536)
            if not chunk:
                raise ConnectionError(f"connection closed before a status line "
                                      f"({len(buf)} bytes read)")
            buf += chunk
        head_b, _, rest = buf.partition(b"\r\n\r\n")
        lines = head_b.decode("iso-8859-1").split("\r\n")
        status = int(lines[0].split(" ", 2)[1])
        hdrs = {}
        for ln in lines[1:]:
            k, _, v = ln.partition(":")
            hdrs[k.strip().lower()] = v.strip()
        want = int(hdrs.get("content-length", "0") or "0")
        while len(rest) < want:
            chunk = s.recv(65536)
            if not chunk:
                raise ConnectionError(f"connection closed mid-body ({len(rest)} of {want})")
            rest += chunk
    return status, hdrs, rest[:want]
