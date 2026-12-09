"""rmx daemon — per-store Unix-socket server that holds one Store open
across many client invocations.

DuckDB is embedded + single-writer per file: every fresh `rmx` invocation
takes the exclusive write lock. When hooks fire in parallel (Edit/Write,
Stop, SubagentStop, SessionStart) the second client errors out with
`IOException: Could not set lock on file`. The daemon serializes all
access through one long-lived Store, so concurrent CLI clients become
sub-millisecond socket round-trips with no contention.

Protocol: newline-delimited JSON over `<root>/rmxd.sock`. Each request:
    {"op": "<name>", "args": {...}}
Response:
    {"ok": true,  "result": ...}
    {"ok": false, "error": "<message>"}

The daemon process is single-threaded: every request runs to completion
before the next is read. That matches the underlying Store's single-
writer semantics and keeps the protocol trivial.
"""
from __future__ import annotations

import contextlib
import errno
import json
import os
import signal
import socket
import sys
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Callable

from refmatrix import httpsock
from refmatrix.envknob import env_float
from refmatrix.store import Binding, Store, version_key
from refmatrix.subproc import subproc_embed_enabled


SOCKET_NAME = "rmxd.sock"
HTTP_SOCKET_NAME = "rmxd-http.sock"
PID_NAME = "rmxd.pid"
LOG_NAME = "rmxd.log"
# Task 33.2 D7 (bug-518): `rmxd.log` rotates at this size with one old file (`rmxd.log.1`).
DAEMON_LOG_MAX_ENV = "RMX_DAEMON_LOG_MAX_BYTES"
DAEMON_LOG_MAX_BYTES = 32 * 1024 * 1024
# task 24.1 (plan-24): the store runtime identity, one atomic JSON file beside the socket.
IDENTITY_NAME = "identity.json"
# Written by a READ surface that hit DuckDB index drift (plan-4 task 4.1):
# `{table, op, at}`. Boot repairs the named table before serving and clears
# it; `rmx daemon status` shows `repair pending: <table>` while it exists.
REPAIR_MARKER_NAME = "repair.needed"


def repair_marker_path(root: Path) -> Path:
    return Path(root) / REPAIR_MARKER_NAME


# Liveness the SUPERVISOR can read without a socket round-trip (plan-4 task
# 4.3): a file the daemon touches from a thread that holds no locks. A ping
# that must pass the accept loop is exactly what stalls when the daemon is
# busy; the heartbeat keeps ticking through an ingest, an index rebuild or a
# model-worker reconnect, so "busy" and "dead" are distinguishable.
# How long a supervised start waits for an unsupervised predecessor to stop
# gracefully before serve_forever's reap escalates (plan-4 task 4.4).
# The import-time knobs in this module, and the stop/flush/evict budgets, go through the
# shared `envknob.env_float` (ch-bsd 3.7 r6 #m-1, 2026-11-09): a typo
# (`RMX_ADOPT_GRACE_S=20s`) is the default plus one warning naming the variable. Before r6
# each was a bare `float()` at import, so one typo made `import refmatrix.daemon` raise and
# the daemon could not start at all. NOT every numeric read is converted yet: the runtime
# `float(os.environ.get(...))` / `int(...)` reads further down (shutdown timeout, index
# repair, factslog compaction, snapshot debounce, ingest yield, spawn wait, ...) are bug-188
# (ch-bsd 3.7 r7 #m-2); two of them treat <= 0 as "disabled", which env_float would reject.
ADOPT_GRACE_S = env_float("RMX_ADOPT_GRACE_S", 20.0, logger=__name__)
HEARTBEAT_NAME = "heartbeat"
HEARTBEAT_INTERVAL_S = env_float("RMX_HEARTBEAT_S", 5.0, logger=__name__)
# Older than this, a heartbeat no longer means "working" — shared by the
# hub watchdog and the daemon's own adoption/reap decisions (one number).
HEARTBEAT_STALE_S = env_float("RMX_HUB_HEARTBEAT_STALE_S", 60.0, logger=__name__)
# bug-634 (2026-12-08): the longest a cli-pool READ waits for the writer lock before it answers
# from the read snapshot (`_bounded_read`) or says the writer is busy. With no bound, `stats`
# calls (the hub's, `include_stale`) queued behind a 5-minute `sync_since` on the live dev store
# until the dispatcher pool read "20 of 20 workers still running", ping went unanswered, and
# the hub watchdog SIGTERMed the daemon (13:29:58). A caller's own deadline shortens it
# (`_read_writer_wait_s`).
READ_WRITER_WAIT_S = env_float("RMX_DAEMON_READ_WRITER_WAIT_S", 2.0, logger=__name__)


class WriterBusy(LookupError):
    """A bounded wait for the writer lock expired (`_daemon_bind(wait_s=...)`). A
    `LookupError`, as the bounded wait always raised, so a caller that says "unavailable" for
    any lookup failure still does; `_bounded_read` tells it apart from a lookup that failed
    inside the hold."""


# The deadline of the cli-pool op running on this thread (monotonic), set by the dispatcher
# from the caller's `deadline_s` (bug-634): a read must not keep a worker past the moment its
# caller stops waiting.
_OP_DEADLINE = threading.local()


def _read_writer_wait_s() -> float:
    """How long the read running on this thread may wait for the writer: `READ_WRITER_WAIT_S`,
    or half of what its caller's deadline has left when that is less (the other half answers
    from the snapshot), never below 0 (bug-634)."""
    wait = READ_WRITER_WAIT_S
    exp = getattr(_OP_DEADLINE, "expires", None)
    if exp is not None:
        wait = min(wait, (exp - time.monotonic()) / 2)
    return max(0.0, wait)


class _WaitExpired(Exception):
    """`Daemon.dispatch`'s in-process wait ran out (raised to the caller as `TimeoutError`)."""


class DeadlineExceeded(Exception):
    """A queued READ whose caller's `deadline_s` passed before a worker reached it
    (bug-116). Raised instead of running the op; the dispatcher answers with it."""

# ONE stop grace for every supervisor — the plist's ExitTimeOut is the
# source (ch-bsd plan-4 r3 #b-1: the hub waited 45 s, launchd 5 s, the CLI
# 5 s; nobody had put the numbers beside the ~50 s drain).
from refmatrix.launchctl import EXIT_TIMEOUT_S as DEFAULT_STOP_GRACE_S  # noqa: E402


# How long a dispatcher waits on one socket read slice before re-checking
# whether the daemon is shutting down. The 30 s ceiling is unchanged.
_RECV_POLL_S = 1.0


def stop_grace_s() -> float:
    """How long a stop order waits before escalating; `RMX_STOP_GRACE_S`
    overrides (tests, an operator in a hurry)."""
    # `env_float` (ch-bsd 3.7 r6 #m-1, 2026-11-09): a typo is the default + one warning,
    # never a `ValueError` out of a stop order.
    return env_float("RMX_STOP_GRACE_S", float(DEFAULT_STOP_GRACE_S), logger=__name__)


# The daemon's own shutdown budget. Every stage of serve_forever's finally
# now spends from ONE deadline (`_StopDeadline`), so the sum is bounded by
# `stop_grace_s()` whatever the per-stage constants say; this number only has
# to stay ABOVE that bound. A `shutdown.started` marker younger than this + a
# live pid is a daemon DRAINING, and the supervisor waits for it (r3 #b-2).
SHUTDOWN_BUDGET_S = 60.0

# Slack left between the last stage and the supervisor's SIGKILL: writing the
# "daemon stopped" line, closing the log fh and reaching os._exit all happen
# after the budgeted stages.
SHUTDOWN_EXIT_MARGIN_S = 2.0


class _StopDeadline:
    """One budget for the whole stop, spent stage by stage.

    bug-051 (ch-bsd #s-1): each shutdown stage carried its own constant and
    nobody added them up against the supervisor. Raising the flush budget
    5 -> 15 in the bug-041 remedy put the degraded stop at 59 s against
    launchd's `ExitTimeOut = 45`, and past ExitTimeOut launchd SIGKILLs —
    the documented cause of the entities ART-index corruption and the
    2026-09-14 crash loop. Both stops bug-041 reproduced (39 s, 38 s) fitted
    inside 45 before the bump and crossed it after.

    A constant cannot hold that invariant: the next stage budget someone
    changes breaks it again, silently, and only in the degraded path nobody
    exercises. So the stages ASK for time instead of assuming it, and a
    stage that asks late gets less or nothing.

    `now` is injectable so the arithmetic is testable without sleeping.
    """

    def __init__(self, grace_s: float, *, margin_s: float = SHUTDOWN_EXIT_MARGIN_S,
                 now: "Callable[[], float] | None" = None) -> None:
        self._now = now or time.monotonic
        self.deadline = self._now() + max(0.0, grace_s - margin_s)

    def left(self) -> float:
        """Seconds still available before the supervisor's kill deadline."""
        return max(0.0, self.deadline - self._now())

    def budget(self, want: float, *, reserve: float = 0.0) -> float:
        """Grant a stage `want` seconds, or what is left minus what later
        stages are owed — whichever is smaller, never negative.

        `reserve` is how much the stages AFTER this one still need (the
        bounded store close, mostly): a drain that spends it strands the
        catalog file lock, which is the stranding PID 79273 showed.
        """
        return max(0.0, min(want, self.left() - reserve))


def flush_budget_ceiling_s() -> float:
    """The most the final fragment flush may ever wait for `_store_lock`.
    `RMX_DAEMON_FLUSH_BUDGET_S` overrides (bug-041 raised it 5 -> 15)."""
    return env_float("RMX_DAEMON_FLUSH_BUDGET_S", 15.0, logger=__name__)  # r6 #m-1


def store_close_budget_s() -> float:
    """The bounded `Store.close()` budget; also the reserve every earlier
    stop stage keeps back for it."""
    return env_float("RMX_STORE_CLOSE_TIMEOUT_S", 5.0, logger=__name__)  # r6 #m-1


def remaining_flush_budget_s(elapsed_s: float) -> float:
    """What the final flush may spend once the stop has already taken
    `elapsed_s` — the ceiling, capped by what is left of the stop grace
    after the store close is paid for. Zero means skip the flush and say so
    (a silent skip is the 'relational tables ahead of the bitmaps' surface
    that wedged viascope)."""
    dl = _StopDeadline(max(0.0, stop_grace_s() - elapsed_s))
    return dl.budget(flush_budget_ceiling_s(), reserve=store_close_budget_s())


def shutdown_started_path(root: Path) -> Path:
    """Written as the FIRST act of shutdown (serve_forever's finally), so a
    supervisor can tell "draining" from "wedged" — the heartbeat cannot: the
    beat is stopped by that same shutdown, so its age only grows and r2's
    `_await_shutdown` read a value its caller had already ruled out (ch-bsd
    plan-4 r3 #b-2; pattern: guard-cannot-fire). Removed at boot."""
    return Path(root) / "shutdown.started"


def shutdown_started_age(root: Path) -> float:
    """Seconds since the shutdown marker was written; inf when there is none."""
    try:
        return max(0.0, time.time() - shutdown_started_path(root).stat().st_mtime)
    except OSError:
        return float("inf")


def heartbeat_path(root: Path) -> Path:
    return Path(root) / HEARTBEAT_NAME


def heartbeat_age(root: Path) -> float:
    """Seconds since the daemon last touched its heartbeat; `inf` when there
    is none (pre-0.69 daemon, or never started)."""
    try:
        return max(0.0, time.time() - heartbeat_path(root).stat().st_mtime)
    except OSError:
        return float("inf")


def read_repair_marker(root: Path) -> "dict | None":
    p = repair_marker_path(root)
    if not p.exists():
        return None
    try:
        body = json.loads(p.read_text() or "{}")
        return body if isinstance(body, dict) else {"table": str(body)}
    except (OSError, ValueError):
        return {"table": "unknown"}


_CP = "/bin/cp"


def _copy_out_of_process(src: Path, dst: Path, *, timeout_s: float = 600.0) -> None:
    """Byte-copy `src` to `dst` in a CHILD process, never through a descriptor of our own.

    bug-110 (2026-10-14, ch-bsd bug-105 r5 #s5-3): DuckDB guards a database file with a POSIX
    `fcntl` lock, and POSIX record locks belong to the (process, file) pair — ANY `close()` of
    ANY descriptor for that file in this process drops them. The snapshot's in-process
    `shutil.copy2` of the live writer slot therefore released the daemon's lock on its first
    run, and a second process could open the slot and commit. A child's descriptors are its
    own: its close cannot touch our locks (and fork does not inherit them). `cp -p` keeps
    `copy2`'s metadata semantics. Raises OSError on failure so callers keep their error path; a
    failed copy can leave a PARTIAL `dst` (a full volume wrote 23 of 40 MB, r1 #s-2), so callers
    must not install `dst` when this raises. `/bin/cp` by absolute path: the launchd PATH puts
    user bin dirs ahead of /bin (r1 #m-2).
    """
    import subprocess
    try:
        proc = subprocess.run([_CP, "-p", str(src), str(dst)],
                              capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as exc:
        raise OSError(errno.ETIMEDOUT, f"cp {src} -> {dst} timed out after {timeout_s}s") from exc
    if proc.returncode != 0:
        raise OSError(errno.EIO, f"cp {src} -> {dst} exited {proc.returncode}: "
                                 f"{proc.stderr.strip()}")


def _periodic_flush(store, lock, log) -> int:
    """The flush tick's body: under the writer lock, flush when ANY partition binding has dirty
    fragment bits, not only the home binding (bug-105 audit #b-1: a guard that looked at the
    home binding left another binding's bits unflushed until shutdown). Returns the number of
    dirty fragments flushed (0 when none)."""
    with lock:
        if not store.has_dirty_fragments():
            return 0
        n = store.dirty_fragment_count()
        store.flush_fragments()
        log(f"periodic flush: {n} fragment(s)")
        return n


class _FairLock:
    """Strict-FIFO mutex with the same surface as `threading.Lock`.

    Python's `threading.Lock` is not FIFO: when `release()` happens, any
    blocked waiter MAY win, but a thread that re-calls `acquire()`
    immediately after releasing often wins the next lock cycle because
    it's still hot on the same CPU and the OS hasn't yet woken the
    blocked waiter. The `_op_ingest_gmd` yield (`release() + sleep(1ms)
    + acquire()`) hits this directly — the ingest thread re-grabs the
    lock most cycles and CLI ops queue for the whole ingest.

    This lock hands ownership EXPLICITLY to the next queued waiter on
    release, so a yield always lets a waiter in if one is present.

    Surface compatible with `threading.Lock`:
      - `acquire(blocking=True, timeout=None) -> bool`
      - `release()`
      - context-manager (`with lock: ...`)
      - `locked() -> bool`
    """

    def __init__(self) -> None:
        self._mu = threading.Lock()
        self._held = False
        self._waiters: deque[threading.Event] = deque()

    def acquire(self, blocking: bool = True, timeout: float | None = None) -> bool:
        with self._mu:
            if not self._held and not self._waiters:
                self._held = True
                return True
            if not blocking:
                return False
            ev = threading.Event()
            self._waiters.append(ev)
        # Wait OUTSIDE the meta-mutex so release() can hand us the lock.
        # Use a finite poll if timeout is None to avoid lost-wake hangs;
        # threading.Event.wait(None) is well-defined but we want the
        # withdraw path on timeout below.
        woken = ev.wait(timeout)
        if woken:
            # release() popped us off and handed us ownership (`_held`
            # is already True). Done.
            return True
        # Timeout. Try to withdraw our ticket.
        with self._mu:
            try:
                self._waiters.remove(ev)
                return False
            except ValueError:
                # Race: release() handed ownership to us between the
                # timeout firing and re-acquiring `_mu`. We hold the
                # lock now. Pass it on to the next waiter (or release
                # outright) and report timeout to the caller.
                self._pass_or_release_locked()
                return False

    def release(self) -> None:
        with self._mu:
            if not self._held:
                raise RuntimeError("_FairLock released when unlocked")
            self._pass_or_release_locked()

    def _pass_or_release_locked(self) -> None:
        """Called with `_mu` held. Hands lock to next waiter or marks
        free."""
        if self._waiters:
            ev = self._waiters.popleft()
            # `_held` stays True — ownership transferred.
            ev.set()
        else:
            self._held = False

    def locked(self) -> bool:
        with self._mu:
            return self._held

    def __enter__(self) -> "_FairLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


class _MemMirror:
    """In-memory DuckDB mirror of the on-disk snapshot.

    Goal: serve daemon read ops from an uncompressed in-memory copy of
    the catalog so reads cost ~1ms (memory cursor) instead of ~10ms
    (open snapshot file + connect). Refreshes after every snapshot tick
    so the mirror lags the writer by at most one debounce window
    (`RMX_SNAPSHOT_DEBOUNCE_MS`, default 250ms).

    State machine:
      * `ready=False, store=None` — daemon just booted, no refresh yet.
      * `ready=True, store=<Store>` — mirror loaded; `borrow()` returns
        a Store usable for reads.
      * `ready=False, store=<old Store>` — refresh in flight; callers
        fall back to the on-disk snapshot Store via `_open_read_store`.

    Concurrency model: a single in-memory DuckDB connection serves all
    reads. DuckDB connections aren't thread-safe for concurrent
    cursors, so `borrow()` returns a context manager that holds
    `_use_lock` for the duration of one query. Reads are fast (no I/O)
    so the lock window is small; if it becomes a bottleneck, switch to
    one in-memory connection per thread (DuckDB `:memory:dbname`
    pattern with one master + per-thread duplicates).

    Memory cost: ~equal to snapshot file size. 64MB for a small project
    catalog, ~150MB for viascope-scale. Disable via `RMX_MEM_MIRROR=0`
    when running on memory-constrained hosts.
    """

    def __init__(self, daemon: "Daemon") -> None:
        self._daemon = daemon
        self._store: "Store | None" = None
        self._ready = False
        self._use_lock = threading.Lock()  # one reader at a time
        self._refresh_lock = threading.Lock()  # serialize refreshes
        self._last_refresh_ts: float = 0.0
        self._refresh_count = 0
        self._last_error: str | None = None

    @property
    def ready(self) -> bool:
        return self._ready

    def borrow(self) -> "Store | None":
        """Return the in-memory Store if ready, else None. Caller must
        NOT hold the returned Store across blocking ops — reads must
        complete quickly so `_use_lock` doesn't gate everyone.
        """
        if not self._ready:
            return None
        return self._store

    def acquire_use(self) -> threading.Lock:
        """Returns the cursor-use lock. `with mem_mirror.acquire_use():`
        gates concurrent cursors against the shared in-memory
        connection."""
        return self._use_lock

    def refresh(self) -> bool:
        """Rebuild the in-memory mirror from the current snapshot file.

        Closes any old in-memory Store, opens a fresh one against
        `:memory:`, ATTACHes the snapshot file, copies every catalog
        table over, then DETACHes. The new Store is swapped in
        atomically under `_refresh_lock`. Returns False if the
        snapshot file is missing (cold start) or the load fails;
        callers fall back to the on-disk path.

        Cheap to call: ~100-300ms for a viascope-scale catalog. The
        snapshot tick triggers this debounced by
        RMX_SNAPSHOT_DEBOUNCE_MS so a burst of writes pays one refresh.
        """
        snap = self._daemon._snapshot_file()
        if not snap.exists():
            return False
        with self._refresh_lock:
            try:
                new_store = self._load_from_snapshot(snap)
            except Exception as exc:
                self._last_error = repr(exc)
                self._daemon._log(f"mem mirror refresh failed: {exc!r}")
                return False
            # Swap in atomically. Anyone holding `_use_lock` finishes
            # their read against the old store; subsequent borrowers
            # get the new one.
            with self._use_lock:
                old = self._store
                self._store = new_store
                self._ready = True
                self._last_refresh_ts = time.time()
                self._refresh_count += 1
                self._last_error = None
            if old is not None:
                try:
                    old.close()
                except Exception:
                    pass
        return True

    def _load_from_snapshot(self, snap: Path) -> "Store":
        """Open an in-memory Store and populate every catalog table
        from the snapshot file. Tables are copied one at a time via
        `CREATE TABLE x AS SELECT * FROM src.x`, which preserves
        schema + data without re-running migrations.

        Uses the real `Store.__init__` so every lazily-checked attribute
        (`_link_buffer`, `_fragments`, etc.) is populated. Then overrides `db_path` to `:memory:` and
        connects the in-memory backend manually, bypassing the snapshot/
        symlink resolution from __init__ and the migration logic in
        `_connect`.
        """
        from refmatrix.store import Store
        writer = self._daemon.store
        assert writer is not None  # snapshot reader exists only while serving
        # Build a fully-initialized read-only Store, then redirect it
        # to the in-memory backend. read_only=True keeps __init__ off
        # any write-paths and gives us the correct sentinel state.
        # Bound to the writer's HOME, not its current binding (bug-586 R1): the mirror is
        # rebuilt from the snapshot tick, which may run while a session ingest holds the
        # writer bound to its `sessions-*` partition.
        s = Store(
            writer.root,
            partition=writer.home_partition,
            read_only=True,
        )
        # Override db_path AFTER __init__ — the snapshot/symlink block
        # in Store.__init__ pointed it at `catalog.read.duckdb`; we
        # want the in-memory backend instead.
        s.db_path = Path(":memory:")
        # Open the in-memory backend connection directly so we don't
        # trigger Store._connect's migration / schema-DDL paths.
        s._conn = s._backend.connect(s.db_path)
        mc = s._conn._duck
        # ATTACH the snapshot in read-only mode and clone every table
        # in `main` schema. Skip information_schema/system tables.
        from refmatrix.backend import attach_file
        attach_file(mc, snap, "src", read_only=True)
        try:
            # `duckdb_tables()` enumerates tables across all attached DBs
            # — information_schema views aren't reachable through an
            # ATTACH alias in DuckDB ≥ 0.10, but duckdb_tables() always
            # works.
            rows = mc.execute(
                "SELECT table_name FROM duckdb_tables() "
                "WHERE database_name='src' AND schema_name='main'"
            ).fetchall()
            for (table,) in rows:
                qt = table.replace('"', '""')
                mc.execute(f'CREATE TABLE "{qt}" AS SELECT * FROM src."{qt}"')
        finally:
            mc.execute("DETACH src")
        # Resolve partition_id off the freshly-loaded data, the read-only open's rule.
        s.resolve_bound_id_readonly()
        # Callers `close()` the borrowed Store at end of op — but the
        # mirror Store is shared, not per-op. Swap `close` for a no-op
        # so the convention works without leaking the in-memory state.
        # Real close happens only through `_MemMirror.close()` /
        # `refresh()` swap.
        s.close = lambda: None  # type: ignore[assignment]
        return s

    def close(self) -> None:
        with self._refresh_lock:
            old = self._store
            self._store = None
            self._ready = False
        if old is not None:
            try:
                old.close()
            except Exception:
                pass

    def stats(self) -> dict:
        return {
            "ready": self._ready,
            "last_refresh_ts": self._last_refresh_ts,
            "refresh_count": self._refresh_count,
            "last_error": self._last_error,
        }

# Replica refresh strategy switch. `apply_log_delta` replays log events
# one-by-one through the Store API (~tens of KB/s on a large catalog), so a
# multi-MB backlog can peg CPU for a very long time and never converge
# across restarts. Once the inactive slot is this far behind, rebuild it by
# copying the (already-current) writer file instead — O(file size), bounded,
# seconds. Small deltas still take the cheap incremental replay path.
REPLICA_REBUILD_DELTA_BYTES = int(
    os.environ.get("RMX_REPLICA_REBUILD_DELTA_BYTES", str(16 * 1024 * 1024))
)


def socket_path(root: Path) -> Path:
    return root / SOCKET_NAME


def pid_path(root: Path) -> Path:
    return root / PID_NAME


def is_alive(pid: int) -> bool:
    """Liveness of a pid. A zombie — our own child that exited and was not
    reaped yet — still answers `kill(pid, 0)`, so a SIGTERM'd child looked
    alive for the whole grace and got the stale-heartbeat SIGKILL (found by
    the plan-4 r3 signal-first test on a child daemon). `waitpid` reaps it
    when it is ours; a foreign pid (launchd's daemons) falls to `kill(0)`."""
    if pid <= 0:
        return False
    try:
        wpid, _status = os.waitpid(pid, os.WNOHANG)
        if wpid == pid:
            return False
    except ChildProcessError:
        pass                      # not our child: the signal probe decides
    except OSError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_pid(root: Path) -> int | None:
    p = pid_path(root)
    if not p.exists():
        return None
    try:
        pid = int(p.read_text().strip())
    except (OSError, ValueError):
        return None
    return pid if is_alive(pid) else None


def ping(root: Path, timeout: float = 0.5, retries: int = 2,
         retry_backoff: float = 0.15) -> bool:
    """Quick health check: send {"op":"ping"} and expect ok=true.

    Retries before answering False. A single 0.5s probe cannot tell a DEAD
    daemon from a BUSY one, and a healthy daemon is routinely busy at exactly
    the moment something checks: rebuilding an index at startup (observed
    `repaired idx_entity_links_lk_concept rows=23138`), flushing fragments, or
    holding the store lock for a write. cliquet was reported `stale pid …
    (socket unreachable)` while a direct RPC answered in 0.1s.

    Cost is unchanged when the daemon is healthy — one round trip, capped at
    `timeout`. The extra attempts are only paid on the path that is about to
    declare a daemon dead, which is the expensive thing to get wrong."""
    if httpsock.in_host_for(root) is not None:
        # Inside the verb host of this very store (ADR 0008 #short-circuit, Q174): the daemon
        # asking is the daemon asked, and it is serving this call. No socket.
        return True
    sock = socket_path(root)
    if not sock.exists():
        return False
    for attempt in range(max(1, retries + 1)):
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                s.connect(str(sock))
                s.sendall(b'{"op":"ping"}\n')
                data = _recv_line(s, timeout)
            if json.loads(data).get("ok") is True:
                return True
        except Exception:
            pass
        if attempt < retries:
            time.sleep(retry_backoff * (attempt + 1))
    return False


def served_identity(root: Path, timeout: float = 2.0) -> "tuple[int, str] | None":
    """`(pid, version)` the live daemon reports via ping, or None if no daemon
    answers. The authority on whether a restart actually swapped the process:
    compare against the installed `__version__` and the pre-restart pid."""
    try:
        resp = call(root, "ping", {}, timeout=timeout, retries=1)
    except Exception:
        return None
    if not isinstance(resp, dict) or not resp.get("ok"):
        return None
    result = resp.get("result") or {}
    pid = result.get("pid")
    ver = result.get("version")
    if pid is None or ver is None:
        return None
    return int(pid), str(ver)


def call(root: Path, op: str, args: dict | None = None,
         timeout: float = 60.0, retries: int = 2,
         retry_backoff: float = 0.05) -> dict:
    """Send a request to the daemon and return the parsed response.

    Retries on transient errors that surface when the daemon is mid-
    swap, mid-restart, or briefly socket-busy. Specifically:
      * empty-line response (`JSONDecodeError`) — socket closed before
        write, typical of a daemon restart racing the call.
      * `ConnectionResetError` / `BrokenPipeError` — peer reset.
      * `TimeoutError` while CONNECTING — the accept backlog was full.
    A timeout AFTER the request was sent is never retried (bug-116): the daemon
    has the request and is working on it or queuing it, so a re-send doubled the
    work and tripled the caller's wait (a hook's `--timeout 5` measured 15-18 s,
    2026-10-15 cli.log). The request carries `deadline_s` = `timeout`, and the
    daemon drops a queued READ once that has passed.
    Each retry doubles the backoff. Backoff is bounded: total wait
    is `retry_backoff * (2^retries - 1)` (default ~150 ms across
    2 retries). Long enough to absorb a swap window; short enough
    not to compound CLI latency.
    """
    marker = httpsock.in_host_for(root)
    if marker is not None:
        # ADR 0008 #short-circuit (Q174 = a, L424): code running in the verb host that calls the
        # host's own store is dispatched in process, never through its own socket (the
        # self-dial: an op queued behind the request waiting for it, a second snapshot attach,
        # bug-135). The reply and the transport failures are the socket's.
        return _inproc_call(marker, op, args or {}, float(timeout))
    hub = httpsock.in_hub()
    keyed = False
    if hub is not None:
        # task 24.3 R9, d14: a verb in the hub's host dials a store's daemon (the global one)
        # within the request's deadline, whatever bound the verb declares, and a keyed op
        # carries its `<key>#<index>` as it does in a store's host (R8).
        args, keyed = _keyed_args(hub, op, args or {})
    sock = socket_path(root)
    last_exc: Exception | None = None
    backoff = retry_backoff
    for attempt in range(retries + 1):
        sent = False
        timeout = httpsock.bounded(timeout)       # per attempt: the retries share one deadline
        payload = json.dumps({"op": op, "args": args or {},
                              "deadline_s": float(timeout)}).encode() + b"\n"
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                s.connect(str(sock))
                s.sendall(payload)
                sent = True
                data = _recv_line(s, timeout)
            resp = json.loads(data)
            if keyed:
                _settle_keyed(hub, resp)
            return resp
        except (socket.timeout, TimeoutError) as exc:
            last_exc = exc
            if sent or attempt >= retries:
                break
            time.sleep(backoff)
            backoff *= 2
        except (json.JSONDecodeError, ConnectionResetError, BrokenPipeError,
                ConnectionRefusedError) as exc:
            last_exc = exc
            if attempt >= retries:
                break
            time.sleep(backoff)
            backoff *= 2
    raise last_exc  # type: ignore[misc]


# The ops that settle an idempotency key inside their own transaction (task 24.2 R8, d10): a
# request whose class is "transaction" passes `<key>#<index>` to each of them, counted in call
# order. ONE place lists them; `_keyed_write` is the one helper they use.
KEYED_OPS: frozenset = frozenset({"memory_add"})


def _keyed_args(marker: "httpsock.InHost", op: str, args: dict) -> "tuple[dict, bool]":
    """`args` passed through JSON as the socket would carry them, with a keyed op given its
    `<key>#<index>` (R8). `(args, keyed)`; `keyed` says `_settle_keyed` has a reply to read."""
    a = json.loads(json.dumps(args))
    if op in KEYED_OPS:
        k = marker.next_key()
        if k is not None:
            a["idempotency_key"] = k
            a["idempotency_verb"] = marker.verb or ""
            return a, True
    return a, False


def _settle_keyed(marker: "httpsock.InHost", resp: dict) -> None:
    """What a keyed op's reply says about its key: a replay counts, a warning is the request's."""
    if resp.get("ok"):
        res = resp.get("result")
        if isinstance(res, dict):
            if res.get("replayed") is True:
                marker.replayed_ops += 1
            if res.get("idempotency_warning"):
                marker.warnings.append(str(res["idempotency_warning"]))


def _inproc_call(marker: "httpsock.InHost", op: str, args: dict, timeout: float) -> dict:
    """`call` for a verb running in this store's host: `Daemon.dispatch` with the request's
    deadline as the bound (R7), the args and the reply passed through JSON exactly as the socket
    would carry them, and a keyed op given its `<key>#<index>` (R8). A wait past the bound
    raises `TimeoutError` as the socket's read would; the op itself runs on (a write is never
    dropped)."""
    t = float(timeout)
    if marker.deadline is not None:
        t = min(t, max(0.001, marker.deadline - time.monotonic()))
    a, keyed = _keyed_args(marker, op, args)
    resp = json.loads(json.dumps(marker.daemon.dispatch(op, a, t)))
    if keyed:
        _settle_keyed(marker, resp)
    return resp


def _recv_line(s: socket.socket, timeout: float,
               acc: "bytearray | None" = None) -> bytes:
    """Read until first newline. Daemon always terminates responses with \\n.

    `acc` is an in/out buffer that SURVIVES a timeout. Without it, bug-041's
    poll loop (a 30 s block split into 1 s slices) destroyed every request
    whose bytes did not all arrive inside one slice: the accumulator was
    function-local, the `socket.timeout` threw it away, and the caller retried
    on the same socket with a fresh buffer, so the daemon answered
    `protocol error` for a well-formed request. Callers that poll MUST pass a
    buffer they own; callers doing a single blocking read need not
    (bug-047 / ch-bsd #b-3, 2026-09-16).
    """
    s.settimeout(timeout)
    chunks = acc if acc is not None else bytearray()
    while True:
        chunk = s.recv(65536)
        if not chunk:
            break
        chunks.extend(chunk)
        if b"\n" in chunk:
            break
    buf = bytes(chunks)
    nl = buf.find(b"\n")
    return buf[:nl] if nl >= 0 else buf


# ---------- server ----------------------------------------------------------


# How long one flush tick may spend draining queued grep-learn work. The drain
# takes the writer lock PER ENTRY and releases it in between, so this bounds
# the tick rather than the lock hold; leftovers ride to the next tick (bug-049).
# Parsed by `envknob.env_float` (ch-bsd 3.7 r6 #m-1, 2026-11-09): a typo is the default
# plus one warning, not a `ValueError` at `import refmatrix.daemon`.
LEARN_DRAIN_BUDGET_S = env_float("RMX_LEARN_DRAIN_BUDGET_S", 5.0, logger=__name__)


class SlotRepairError(RuntimeError):
    """`Daemon._repair_missing_slot_locked` failed; `stage` says where —
    "clone" (the copy of the surviving slot) or "reopen" (the writer reopen
    after it). ch-bsd r3 m-r3-3: one message for both named the wrong event.
    The message carries the cause (ch-bsd r4 m-r4-1): both log sites print
    `{exc!r}`, and without it they lost the errno (ENOSPC, EACCES, …)."""

    def __init__(self, stage: str, msg: str, cause: BaseException):
        super().__init__(f"{stage}: {msg}: {cause!r}")
        self.stage = stage


class Daemon:
    def __init__(self, root: Path, *, partition: str | None = None,
                 watch_root: "Path | list[Path] | None" = None,
                 watch_debounce_ms: int = 500,
                 watch_semantic: bool = False):
        self.root = Path(root).resolve()
        self.partition = partition
        # Filesystem watcher config. If `watch_roots` is non-empty,
        # serve_forever spawns a watchdog thread that schedules one
        # observer per root, debounces fs events across all of them,
        # and syncs the changed files through the daemon's Store.
        # Accepts a single Path (back-compat) or a list of Paths.
        if watch_root is None:
            self.watch_roots: list[Path] = []
        elif isinstance(watch_root, (list, tuple)):
            self.watch_roots = [Path(r).resolve() for r in watch_root]
        else:
            self.watch_roots = [Path(watch_root).resolve()]
        # Memory-only guard: the user-level global store (`~/.refmatrix`)
        # holds memories and must never track filesystem code/doc paths — a
        # historical $HOME ingest filled it with ~/Library cache churn and a
        # perpetual stale count. Derived from the root (same test
        # launchctl.plist_for_root uses) so every launch path agrees without
        # flag plumbing; also force-drops any watch roots for the same reason.
        self.memory_only = (
            self.root == (Path.home() / ".refmatrix").resolve()
        )
        if self.memory_only:
            self.watch_roots = []
        # Convenience scalar — first root, for callers that only need one
        # path (logs, sync_files default project_root). None if no watcher.
        self.watch_root: Path | None = (
            self.watch_roots[0] if self.watch_roots else None
        )
        self.watch_debounce_ms = watch_debounce_ms
        self.watch_semantic = watch_semantic
        # The last failed sync PER ROUTE (`watch`, `async-flush`), each
        # `{"route", "at", "error"}`, until that route's next clean flush
        # clears it (task 26.2 r1 + ch-bsd r2 #b2-1, user requirement
        # 2026-11-10: "if the sync stops in an error, it needs to fail loudly
        # on the commandline or console, not just logs"). Both routes run on
        # daemon threads with no terminal; `ping` carries the records, `rmx
        # daemon status` prints them, and the next `rmx sync --flush-queue
        # --async` (the Stop / SubagentStop / SessionStart hook) prints them and
        # exits 1. See `record_sync_error` / `clear_sync_error`.
        self._sync_errors: dict[str, dict] = {}
        self.store: Store | None = None
        self._stop = False
        self.log_fh = None
        # Async flush worker — single thread, serialized via a lock so it
        # never races the synchronous request handler on the shared Store.
        # Coalesces multiple fire-and-forget flush requests: if a flush is
        # already pending, additional `flush_async` calls are no-ops.
        import threading
        # guards `_sync_errors` (written by the watcher / async-flush threads)
        self._sync_errors_lock = threading.Lock()
        # FIFO lock — see `_FairLock`. The ingest yield (release+sleep+
        # acquire) is only useful if waiters are guaranteed a turn; the
        # built-in `threading.Lock` doesn't promise that and the ingest
        # thread re-grabs the lock most cycles, starving CLI ops.
        self._store_lock = _FairLock()
        self._async_flush_pending = False
        self._async_lock = threading.Lock()
        # Read-op refcount + gate. Each `_open_read_store` increments the
        # count; the dedicated read store's wrapper decrements on close
        # and notifies. `_refresh_replica_now` waits on this gate before
        # closing connections so the swap never runs while a reader
        # holds a cursor against the slot file. Prevents the
        # "NoneType not subscriptable" / empty-row race observed in
        # 0.3.23.
        self._swap_gate = threading.Condition()
        self._read_inflight = 0
        # Cooperative shutdown event. SIGTERM/SIGINT set this so long-running
        # work (sync_files batch, ingest loop) can poll and early-exit
        # cleanly instead of pinning pool.shutdown(wait=True) until the
        # batch finishes minutes later.
        self._shutdown_event = threading.Event()
        # {token: (op, started_at)} for the CALLS running RIGHT NOW. The
        # shutdown flush used to guess in the log ("leaked worker likely holds
        # it"); this is the evidence (bug-041).
        #
        # Keyed by a unique token, NOT by op name (bug-053 / ch-bsd #s-2).
        # Named keys made two concurrent calls of one op share an entry: the
        # second arrival overwrote the first's timestamp and whichever finished
        # first popped the key while the other still held the writer — so the
        # log said "nothing tracked — check the watcher" with an `ingest_path`
        # holding `_store_lock`. With `disp=20`, duplicate concurrent op names
        # are the normal case (the hub tick's `ping`, the watcher's and the
        # queue's `ingest_path`).
        self._inflight_ops: "dict[int, tuple[str, float]]" = {}
        self._inflight_seq = 0
        self._inflight_lock = threading.Lock()
        self._watch_stop: "threading.Event | None" = None
        self._watch_thread: "threading.Thread | None" = None
        self._replica_stop: "threading.Event | None" = None
        self._replica_thread: "threading.Thread | None" = None
        self._replica_last: dict | None = None
        # Index-repair tick (option B). See `_start_index_repair_tick`.
        self._repair_stop: "threading.Event | None" = None
        self._repair_thread: "threading.Thread | None" = None
        # facts.log compaction tick. See `_start_factslog_compact_tick`.
        self._factslog_stop: "threading.Event | None" = None
        self._factslog_thread: "threading.Thread | None" = None
        # Guard against re-entering fast-exit from multiple threads racing
        # the same FatalException.
        self._fast_exit_armed = False
        self._fast_exit_lock = threading.Lock()
        # Dense embedder cache. Populated lazily by `_embedder()` on
        # first `embed` / `ann_search` op so the daemon doesn't load
        # ~134 MB of sentence-transformers state unless someone asks
        # for it. None when [dense] extra isn't installed yet.
        self._embedder_inst = None
        # Out-of-process model workers (RMX_EMBED_SUBPROC=1). When enabled,
        # `_embedder()` returns a `RemoteEmbedder` over `_embed_worker` and
        # the ~610 MB model lives in a child that can actually be killed to
        # reclaim it. `_rerank_worker` backs the optional cross-encoder
        # stage, which is subprocess-only by policy — a 90 MB-to-1.1 GB
        # second model has no business resident in this process.
        self._embed_worker = None
        self._rerank_worker = None
        self._reranker_inst = None
        self._worker_lock = threading.Lock()
        # Shared-worker re-probe bookkeeping (bug-024): when the next
        # probe is allowed per role, and the backoff that produced it.
        # `_reprobe_backoff` also carries each role's cold-miss streak under
        # `recall.cold_streak_key(role)` (ch-bsd 3.7 r6 #s-1, 2026-11-09).
        self._reprobe_next: dict[str, float] = {}
        self._reprobe_backoff: dict[str, float] = {}
        # Snapshot-tier state. `_request_snapshot()` sets `_snapshot_dirty`
        # + signals `_snapshot_event`; the snapshot tick thread debounces
        # and produces `catalog.read.duckdb`. `_last_snapshot_ts` gates
        # ad-hoc `_snapshot_catalog()` calls so a burst pays one copy.
        self._snapshot_stop: "threading.Event | None" = None
        self._snapshot_event: "threading.Event | None" = None
        self._snapshot_thread: "threading.Thread | None" = None
        self._snapshot_dirty = False
        self._last_snapshot_ts: float = 0.0
        self._snapshot_lock = threading.Lock()
        # bug-499: the adjacency warm thread (`_start_adjacency_warm`) and its wake event;
        # `_snapshot_catalog` sets the event after each new snapshot.
        self._adj_warm_event: "threading.Event | None" = None
        self._adj_warm_thread: "threading.Thread | None" = None
        # Serialises hook-writes drains (task-hook-writes-queue, 2026-11-24): the boot drain
        # runs after the slot rebind, while the flush thread (started earlier) may already
        # tick. Two drains reading one spool would apply, delete and move the same files.
        # Not the store lock: an empty spool must never take the writer.
        self._hook_writes_drain_lock = threading.Lock()
        # Ingest job registry. Single-active guard: an in-flight ingest
        # blocks subsequent ingest starts (synchronous or detached) so
        # two ingests never trample each other on the same store. State
        # entries hold {id, status, files_total, files_done, started_at,
        # ended_at, result, error}. Cleared on daemon restart — no
        # cross-process persistence by design.
        self._ingest_jobs: dict[str, dict] = {}
        self._ingest_jobs_lock = threading.Lock()
        # The cooperative ingests in flight (0930-B2, L525): label -> what it ingests, entered
        # by `_cooperative_ingest` around every hold that yields through
        # `_partition_keeping_yield`, the synchronous `ingest_path` op included (it registers
        # no job). Guarded by `_ingest_jobs_lock`; `_writer_swap_refusal` reads it.
        self._coop_ingests: dict[str, str] = {}
        # `memory_compile` single-flight (task 26.6 / 19.4 R1, 2026-11-09): the
        # running compile's record, or None. Guarded by its OWN small lock and
        # never by `_store_lock`, so `status=True` and a second caller answer
        # while a compile holds the writer.
        self._compile_run: "dict | None" = None
        self._compile_flight_lock = threading.Lock()
        # In-memory mirror. Refreshed from `catalog.read.duckdb` after
        # every snapshot tick — reads served from here run against
        # uncompressed in-memory data with no file-system contention.
        # Disabled when `RMX_MEM_MIRROR=0`. See `_MemMirror`.
        self._mem_mirror: "_MemMirror | None" = None

    def _st(self) -> "Store":
        """The open Store, narrowed for op handlers. serve_forever()
        opens the store before any request is dispatched."""
        st = self.store
        assert st is not None  # opened in serve_forever() before dispatch
        return st

    def record_sync_error(self, route: str, error: str) -> None:
        """Record a failed sync on `route` (26.2 r2 #b2-1), replacing that
        route's previous record. The caller has already logged it."""
        with self._sync_errors_lock:
            self._sync_errors[route] = {"route": route, "at": time.time(),
                                        "error": error}

    def clear_sync_error(self, route: str) -> None:
        """A clean flush on `route` clears its record; other routes keep theirs."""
        with self._sync_errors_lock:
            self._sync_errors.pop(route, None)

    def sync_errors(self) -> "list[dict]":
        """The recorded sync errors, oldest first (copies)."""
        with self._sync_errors_lock:
            return sorted((dict(e) for e in self._sync_errors.values()),
                          key=lambda e: e["at"])

    def _log(self, msg: str) -> None:
        """One line in `rmxd.log`. Task 33.2 D7 (bug-518): over `RMX_DAEMON_LOG_MAX_BYTES`
        (32 MiB) the file is closed, renamed to `rmxd.log.1` (replacing the old one) and
        reopened; the size is the handle's position, no stat. Lines from several threads are
        serialized so a rotation never races a write."""
        if self.log_fh is None:
            return
        lock = self.__dict__.get("_log_lock")
        if lock is None:
            lock = self.__dict__.setdefault("_log_lock", threading.Lock())
        with lock:
            fh = self.log_fh
            if fh is None:
                return
            fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}\n")
            fh.flush()
            try:
                cap = int(os.environ.get(DAEMON_LOG_MAX_ENV) or DAEMON_LOG_MAX_BYTES)
            except ValueError:
                cap = DAEMON_LOG_MAX_BYTES
            if cap <= 0 or fh.tell() < cap:
                return
            path = Path(getattr(fh, "name", "") or (self.root / LOG_NAME))
            try:
                fh.close()
                os.replace(path, path.with_name(path.name + ".1"))
            except OSError as exc:
                self.log_fh = path.open("a", encoding="utf-8")
                self.log_fh.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} rmxd.log rotation "
                                  f"failed: {exc!r}; appending past the cap\n")
                self.log_fh.flush()
                return
            self.log_fh = path.open("a", encoding="utf-8")

    def _embedder(self):
        """Lazy-cached embedder through THE seam, `recall.shared_embedder` (task 3.7
        #fam-graph-read-recall): the daemon and the verb's no-daemon recall branch get
        their model the same way — the hub's shared worker when it is up, a private
        worker otherwise, the in-process model as the loud last resort. This accessor
        only adds the daemon's cache, its worker client and its log. Raises ImportError
        if the [dense] extra isn't installed — op handlers surface that cleanly."""
        existing = getattr(self, "_embedder_inst", None)
        if existing is not None:
            return existing
        from refmatrix import recall as recall_mod

        def _drop_private_worker() -> None:
            if self._stop_began():
                # bug-269: the stop abandoned the worker's load (`_close_workers`);
                # loading the model in-process now would put it in a stopping daemon.
                raise RuntimeError("daemon stopping: no in-process embedder fallback")
            # Only the embed worker: a live rerank worker is unrelated and killing it
            # would cost a needless model reload.
            w, self._embed_worker = self._embed_worker, None
            if w is not None:
                try:
                    w.close(timeout=2.0)
                except Exception as exc:  # noqa: BLE001 — named; the fallback proceeds
                    self._log(f"embed worker close failed after a spawn failure: {exc!r}")
        e = recall_mod.shared_embedder(self.root, remote=lambda: self._remote_embedder(),
                                       log=self._log, on_fallback=_drop_private_worker)
        self._embedder_inst = e
        return e

    def _remote_embedder(self):
        """The subprocess-backed embedder over this daemon's cached worker client
        (`recall.remote_embedder`). Raises ImportError when the [dense] extra is missing;
        every `_op_*` turns that into a clean client error."""
        from refmatrix.recall import remote_embedder
        return remote_embedder(self._model_client("embed"))

    def _model_client(self, role: str):
        """Return a client for `role` — the hub's shared worker when one is
        listening, otherwise a private worker of our own.

        The hub hosts one embedder and one reranker for the whole fleet
        because the models are identical and only the stores differ; seven
        daemons each holding both was ~6.5 GB to serve one person typing in
        one project. Falling back to a private worker rather than failing is
        the rule that keeps the hub from becoming a single point of failure
        for every store's dense retrieval.
        """
        attr = "_embed_worker" if role == "embed" else "_rerank_worker"
        with self._worker_lock:
            existing = getattr(self, attr, None)
            if existing is not None:
                return existing
            from refmatrix.recall import new_model_client
            client = new_model_client(role, log=self._log, stderr=self.log_fh)
            setattr(self, attr, client)
        if self._stop_began():
            # bug-272 (ch-bsd t03 r1 M1, ruling L177, 2026-11-15): serve_forever sets
            # `_shutdown_event` BEFORE `_close_workers` reads these slots, and
            # `new_model_client` can take up to PROBE_TIMEOUT_S on a mute hub. So either
            # `_close_workers` read the slot after this assignment and retires the client,
            # or the event was already set when this check ran: no client built across a
            # stop serves. Retired (not closed), it refuses every call, so none can spawn
            # a model process into the stopping daemon; the slot keeps it so later callers
            # get the same refusal instead of another hub probe.
            client.retire(timeout=2.0, abandon_in_flight=True)
            raise RuntimeError(f"daemon stopping: no new {role} model client")
        return client

    def _maybe_adopt_shared(self, *, now: "float | None" = None) -> list[str]:
        """Re-probe the hub's shared model socket for any role still holding a
        PRIVATE worker, and swap when it answers (bug-024, todo G14).

        `_model_client` decides shared-vs-private once, at first use. A daemon
        that booted or relaunched while the hub was down therefore stayed
        private for its whole life: on 2026-09-15 the fleet came back with 16
        private model processes beside the shared pair, N torch processes
        oversubscribed one CPU, and the shared reranker took 16-25 s for a pool
        it scores in 0.7 s alone. The hub's outage cost memory by design; it
        must not cost the fleet its sharing permanently.

        Runs on the existing background tick, never on a request path: the swap
        takes `_worker_lock`, so a call already in flight finishes against the
        worker it started with and only the NEXT call sees the new client.

        Backs off (doubling to `RMX_SHARED_REPROBE_MAX_S`) so a machine that
        will never have a hub does not probe at full rate forever. A hub that
        connects and times out on the header re-arms at the BASE window only
        for the FIRST such miss of a run (r5 #m-3: a cold hub is adopted one
        base window later); every consecutive header timeout doubles to the cap
        too (ch-bsd 3.7 r6 #s-1, 2026-11-09: r5 re-armed a MUTE hub at base
        forever, so this tick paid the 45 s `PROBE_TIMEOUT_S` per role every
        300 s). The run is counted in `_reprobe_backoff` under
        `recall.cold_streak_key(role)`, so it resets with the throttle. Returns the
        roles adopted, for the caller's log and for tests.

        The probe and its backoff are `recall.reprobe_shared_client`, the ONE re-probe a
        daemonless process uses too (task 3.7 remedy r3, ch-bsd r2 #s-1); this method
        owns only which roles qualify and the swap.
        """
        from refmatrix import modelsrv
        from refmatrix.recall import reprobe_shared_client

        if not modelsrv.shared_enabled():
            return []
        now = time.time() if now is None else float(now)
        adopted: list[str] = []
        for role, attr, cache in (("embed", "_embed_worker", "_embedder_inst"),
                                  ("rerank", "_rerank_worker", "_reranker_inst")):
            w = getattr(self, attr, None)
            if isinstance(w, modelsrv.SharedWorkerClient):
                continue                      # already shared
            if w is None:
                # An in-process embedder is a worker-less split, and the state
                # the re-probe could never heal (ch-bsd plan-12 #s-4): adopt
                # for it too, and drop the resident model when we do.
                from refmatrix.embedder import Embedder
                if not (role == "embed" and isinstance(
                        getattr(self, "_embedder_inst", None), Embedder)):
                    continue
            client = reprobe_shared_client(role, next_at=self._reprobe_next,
                                           backoff=self._reprobe_backoff, log=self._log,
                                           now=now)
            if client is None:
                continue
            with self._worker_lock:
                setattr(self, attr, client)
                setattr(self, cache, None)    # the proxy (or resident model) goes
            try:
                if w is not None:
                    # Retire, not close: an op that captured `w` before the swap
                    # must not respawn it (ch-bsd r12 #s-1).
                    getattr(w, "retire", w.close)(timeout=2.0)
            except Exception as exc:  # noqa: BLE001 — the swap already happened
                self._log(f"{role}: private worker close failed after adoption: "
                          f"{exc!r}")
            if w is None:
                # Precise on purpose: we released OUR reference. The model is
                # still resident until the last in-flight caller releases it —
                # minutes, for an ingest — and torch's allocator does not
                # return the RSS to the OS even then, which is why the worker
                # process exists at all. `worker_kinds()` flips to `shared`
                # here because that is what the NEXT call uses, not because the
                # memory is back (ch-bsd plan-12 r2).
                self._log(f"{role}: adopted hub-shared worker; released our "
                          f"reference to the in-process model (resident until "
                          f"in-flight callers finish)")
            else:
                pid = getattr(getattr(w, "_proc", None), "pid",
                              getattr(w, "pid", "?"))
                self._log(f"{role}: adopted hub-shared worker; closed private "
                          f"worker pid={pid}")
            adopted.append(role)
        return adopted

    def worker_kinds(self) -> dict:
        """`{role: "shared"|"private"|"none"}` — what this daemon actually
        holds. Without it a split fleet (bug-024) is invisible: every surface
        reports `daemon_up` and nothing says the models are not being shared."""
        from refmatrix import modelsrv

        from refmatrix.embedder import Embedder

        out = {}
        for role, attr in (("embed", "_embed_worker"), ("rerank", "_rerank_worker")):
            w = getattr(self, attr, None)
            if w is not None:
                out[role] = ("shared" if isinstance(w, modelsrv.SharedWorkerClient)
                             else "private")
                continue
            # No worker object is NOT automatically "no model": `_embedder()`
            # has a fallback that loads the model IN THIS PROCESS and leaves
            # `_embed_worker` None. That is the heaviest non-sharing state
            # there is — the daemon carrying the model itself, which is what
            # `project_daemon_ingest_jetsam_diagnosed` is about — and it used
            # to report "none" and produce no split flag (ch-bsd plan-12 #s-4).
            if role == "embed" and isinstance(
                    getattr(self, "_embedder_inst", None), Embedder):
                out[role] = "in-process"
            else:
                out[role] = "none"
        return out

    def _reranker(self, *, load: bool = False):
        """Lazy cross-encoder reranker, always out-of-process.

        `load=True` loads a cold private model NOW (the startup warmup, already
        on its own thread); otherwise a cold private worker warms in the
        background (ch-bsd r11 #b-1).

        Unlike the embedder there is no in-process branch. A reranker is a
        SECOND model in a daemon that already jetsams under one; keeping it
        subprocess-only means the co-residence question never reopens.
        Raises ImportError when the [dense] extra is missing.
        """
        existing = getattr(self, "_reranker_inst", None)
        if existing is not None:
            return existing
        from refmatrix.reranker import RemoteReranker, rerank_available
        from refmatrix.subproc import WorkerError

        if not rerank_available():
            raise ImportError("sentence-transformers not installed")
        client = self._model_client("rerank")
        r = RemoteReranker(client)
        if (not load and getattr(client, "reserve", None) is not None
                and not client.info(nowait=True)):
            # A COLD PRIVATE worker: `model_name` would load the model here,
            # and `_op_context` calls this before its budget starts — after an
            # idle eviction that put the full cold load inside the "budgeted"
            # op (ch-bsd r11 #b-1). Warm in the background; budgeted callers
            # skip until it lands and name its failure if it fails. Not cached:
            # the next call, once warm, takes the probing path below.
            client.warm_async()
            self._log("reranker: private worker cold; warming in the background")
            return r
        try:
            name = r.model_name
        except WorkerError as exc:
            if "ModuleNotFoundError" in str(exc) or "ImportError" in str(exc):
                raise ImportError(str(exc)) from exc
            raise
        self._reranker_inst = r
        self._log(f"reranker loaded (subprocess) model={name}")
        return r

    def _maybe_rerank(self, args: dict) -> bool:
        """Should this op run the rerank stage? Per-request `rerank` arg
        wins; otherwise the RMX_RERANK env default."""
        from refmatrix.reranker import rerank_enabled
        want = args.get("rerank")
        return rerank_enabled() if want is None else bool(want)

    def _stop_began(self) -> bool:
        """True once `serve_forever`'s shutdown set `_shutdown_event` (bug-269). Read
        with getattr: `__init__` always sets it, but a Daemon assembled without
        `__init__` (unit tests driving the warm-up or the embedder alone) has no stop
        to honour, and must not raise from a warm thread."""
        ev = getattr(self, "_shutdown_event", None)
        return ev is not None and ev.is_set()

    def _close_workers(self) -> None:
        """Terminate model workers. Called on shutdown so a daemon exit
        never strands a child holding ~610 MB (or its pipes).

        bug-269 (ruling L161, 2026-11-15): a private worker is retired with
        `abandon_in_flight=True`, so a stop sent during the startup warm-up no
        longer waits out the cold loads: each retire is bounded by its timeout plus
        the kill. bug-278 (ruling L180): a hub-shared client is retired the same way
        and shuts its in-flight connections down, so a call on a slow or mute hub
        no longer holds the stop for its own timeout. The warm thread it abandons then stops too (`_start_embedder_
        warmup`: no reranker load into a stopping daemon; `_embedder`: no in-process
        fallback once the stop began)."""
        for attr in ("_embed_worker", "_rerank_worker"):
            w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                # Retired: an in-flight op's warmup must not respawn a worker
                # after shutdown (ch-bsd r12 #s-1). Both client classes implement
                # `retire(abandon_in_flight=)` (bug-278, ruling L180): a private
                # worker is killed after a 2.0 s lock wait, a hub-shared client
                # shuts its in-flight connections down at once.
                w.retire(timeout=2.0, abandon_in_flight=True)
            except Exception as exc:
                self._log(f"worker close failed ({attr}): {exc!r}")
            setattr(self, attr, None)
        self._embedder_inst = None
        self._reranker_inst = None

    def _evict_idle_workers(self) -> None:
        """Reap workers idle past RMX_WORKER_IDLE_S (default 0 = never).

        This is the eviction that in-process caching could never provide:
        the memory comes back because the process is gone. Opt-in, because
        the next query then pays a cold model load — worth it on a
        memory-constrained host, not on a busy one.
        """
        # The same knob `modelsrv.ModelServer.idle_seconds` reads, through the same
        # parser (ch-bsd 3.7 r6 #m-1, 2026-11-09): a typo is 0 (never) + one warning.
        idle_s = env_float("RMX_WORKER_IDLE_S", 0.0, logger=__name__)
        if idle_s <= 0:
            return
        for attr, cache in (("_embed_worker", "_embedder_inst"),
                            ("_rerank_worker", "_reranker_inst")):
            w = getattr(self, attr, None)
            if w is None:
                continue
            try:
                if w.evict_if_idle(idle_s):
                    # Drop the proxy too: it caches dim/model_name, which
                    # stay valid, but a fresh proxy keeps the invariant
                    # "proxy exists => worker was reachable" simple.
                    setattr(self, cache, None)
            except Exception as exc:
                self._log(f"worker idle-evict failed ({attr}): {exc!r}")

    def _start_embedder_warmup(self) -> None:
        """Load the dense embedder in the background once the daemon is up.

        It used to load lazily on the first `embed` / `ann_search`, which put
        ~134MB of sentence-transformers startup on whoever asked first — and
        that is almost always the always-on UserPromptSubmit hook, which runs
        `memory recall --scope both` and therefore pays it on TWO stores.
        Measured in cli.log: 5.2s, 5.3s, 6.0s, 8.8s, 21.8s, every one of them
        the first recall after a daemon restart, against ~0.18s warm. The
        hook's 30s budget covers three stages, so a couple of cold stores
        could blow the whole thing and Claude Code discards ALL hook output on
        timeout — the context injection silently vanishes.

        Deliberately best-effort and off the critical path: a daemon with no
        [dense] extra installed, or a model that fails to load, is still a
        perfectly good daemon for every symbolic op. Set RMX_NO_EMBED_WARMUP=1
        to keep the old lazy behaviour (a memory-constrained host may prefer
        never to hold the model unless something asks).
        """
        if os.environ.get("RMX_NO_EMBED_WARMUP") in ("1", "true", "True"):
            self._log("embedder warmup disabled (RMX_NO_EMBED_WARMUP)")
            return

        def _warm() -> None:
            t0 = time.time()
            try:
                self._embedder()
                self._log(f"embedder warm in {time.time() - t0:.1f}s")
            except ImportError:
                self._log("embedder warmup skipped ([dense] extra not installed)")
            except Exception as exc:
                # Never fatal: symbolic ops do not need the embedder, and the
                # lazy path will retry on first real use.
                self._log(f"embedder warmup failed: {exc!r}")
            # Same argument for the reranker, and the same stakes: a cold
            # cross-encoder on the first recall would blow the hook budget
            # exactly the way the cold embedder used to.
            from refmatrix.reranker import rerank_enabled
            if not rerank_enabled():
                return
            if self._stop_began():
                # bug-269: a stop abandoned the embed load above; do not start the
                # second load into a stopping daemon.
                self._log("reranker warmup skipped: the daemon is stopping")
                return
            t1 = time.time()
            try:
                self._reranker(load=True)
                self._log(f"reranker warm in {time.time() - t1:.1f}s")
            except ImportError:
                self._log("reranker warmup skipped ([dense] extra not installed)")
            except Exception as exc:
                self._log(f"reranker warmup failed: {exc!r}")

        threading.Thread(target=_warm, name="rmx-embed-warm",
                         daemon=True).start()

    # ---- option D: SIGABRT/index-drift defense ----------------------------
    #
    # DuckDB secondary index drift on `idx_entity_links_lk_concept` after
    # bulk DELETEs can throw a fatal "Failed to delete all rows from index"
    # error. Once that fires DuckDB invalidates the database; any
    # subsequent op against that connection -- including from DuckDB's
    # own internal worker threads -- can throw a C++ exception that
    # bypasses Python's try/except and lands at std::terminate -> SIGABRT.
    #
    # Defense in depth:
    #   A. Pre-repair burst flushes (large path counts).
    #   B. Periodic index-repair tick.
    #   C. Fast-exit when invalidation is detected so we don't keep
    #      running against a poisoned connection long enough for an
    #      internal worker to crash the process.
    _FAST_EXIT_NEEDLES = (
        "Failed to delete all rows from index",
        "database has been invalidated",
    )

    @classmethod
    def _is_fatal_invalidation(cls, exc: BaseException) -> bool:
        msg = str(exc)
        return any(n in msg for n in cls._FAST_EXIT_NEEDLES)

    def _mark_repair_needed(self, table: str, *, op: str) -> Path:
        """A read surface hit index drift: record it for the boot-time
        repair instead of taking the daemon down (plan-4 task 4.1 — every
        `rmx grep` miss fast-exited the daemon 39 times on 2026-09-14).
        Idempotent; the marker names the first op that saw it."""
        self._repair_needed = table
        p = repair_marker_path(self.root)
        if not p.exists():
            try:
                p.write_text(json.dumps({"table": table, "op": op, "at": time.time()}))
            except OSError as e:
                self._log(f"could not write {p.name}: {e}")
        return p

    def _adopt_unsupervised(self, sock_path: Path) -> bool:
        """A SUPERVISED start (launchd's `--no-detach`) that finds a live
        daemon answering on this root — a manual `rmx daemon start` the
        supervisor does not own — asks it to stop gracefully and takes the
        root over. Before this, `serve_foreground` raised "already running"
        → exit 1 → KeepAlive respawn every 10 s: orderly's launchd job ran
        11,251 times in 1.3 days behind one unsupervised daemon (plan-4
        task 4.4). Returns True when a daemon was adopted (stopped or asked
        to stop; a survivor is escalated by `_reap_predecessor`)."""
        # Busy is not absent (ch-bsd plan-4 r1 #b-2): a predecessor that is
        # alive with a fresh heartbeat but not answering is WORKING; it gets
        # a stop request and the grace, never a kill from this path.
        pid = read_pid(self.root)
        answers = sock_path.exists() and ping(self.root, timeout=0.5, retries=0)
        fresh = heartbeat_age(self.root) <= HEARTBEAT_STALE_S
        if pid is None and not answers:
            return False
        if not answers and not fresh:
            return False          # stale or absent heartbeat: the reap decides
        if self.log_fh is None:
            try:
                self.log_fh = (self.root / LOG_NAME).open("a", encoding="utf-8")
            except OSError:
                pass
        self._log(f"adopted unsupervised daemon pid={pid or '?'} on {self.root} "
                  f"({'answers ping' if answers else 'busy, heartbeat fresh'}): asking it "
                  f"to stop so the supervised daemon owns the root")
        report: dict = {}
        stopped = stop_daemon(self.root, timeout=ADOPT_GRACE_S, report=report)
        if not stopped:
            self._log(f"adopted daemon pid={pid or '?'} did not stop within "
                      f"{ADOPT_GRACE_S:g}s ({report.get('stop_op', '?')}); the startup "
                      f"reap decides by heartbeat")
        return True

    def _start_heartbeat(self) -> None:
        """Touch `.refmatrix/heartbeat` every RMX_HEARTBEAT_S (5) from a
        thread that takes NO lock, so the supervisor's liveness signal is
        independent of every op. Interval is re-read so tests can shorten it,
        through the shared `envknob.env_float` (ch-bsd 3.7 r6 #m-1, 2026-11-09): a
        typo'd `RMX_HEARTBEAT_S` is the module default plus one warning, where a bare
        `float()` raised out of the daemon's startup."""
        import threading as _t
        if getattr(self, "_heartbeat_thread", None) and self._heartbeat_thread.is_alive():
            return
        self._heartbeat_stop = _t.Event()
        interval = env_float("RMX_HEARTBEAT_S", HEARTBEAT_INTERVAL_S, logger=__name__)
        _touch = self._heartbeat_touch

        def _runner():
            stop = self._heartbeat_stop
            while not stop.is_set():
                # Derived from SERVING progress (ch-bsd plan-4 r1 #s-7): once
                # the cli pool exists, the tick is a no-op submitted to the
                # pool and the file is touched when it COMPLETES — however
                # late. A saturated pool that is making progress ticks at its
                # own pace; only a pool whose no-op never completes (a
                # deadlock) stops the beat. r1 waited `interval` for the
                # result and discarded a late one, so a BUSY daemon (four
                # 19 s recalls queued behind the writer lock) read as a wedge
                # after 60 s — the state task 4.3 exists to protect (ch-bsd
                # plan-4 r2 #b-2). Before the pools exist (store open, boot
                # repairs) the tick is unconditional.
                pool = getattr(self, "_cli_pool", None)
                if pool is None:
                    _touch()
                else:
                    try:
                        pool.submit(lambda: True).add_done_callback(_touch)
                    except Exception:  # noqa: BLE001 — pool gone: no tick
                        pass
                stop.wait(interval)

        self._heartbeat_touch()  # first touch synchronously: alive from line one
        self._heartbeat_thread = _t.Thread(target=_runner, name="rmxd-heartbeat", daemon=True)
        self._heartbeat_thread.start()

    def _note_expired_read(self, op: str, late_s: float) -> None:
        """Count a read dropped at its caller's deadline (bug-116) and say so, at most
        one log line a minute with the running total, so a hook storm is visible
        without one line per dropped read."""
        with self._inflight_lock:
            n = self.__dict__.get("_expired_reads", 0) + 1
            self._expired_reads = n
            last = self.__dict__.get("_expired_logged_at", 0.0)
            now = time.monotonic()
            due = now - last >= 60.0
            if due:
                self._expired_logged_at = now
        if due:
            self._log(f"dropped expired read(s): total={n} (latest {op}, "
                      f"{late_s:.1f}s past its caller's deadline in the cli queue)")

    def _heartbeat_touch(self, _f=None) -> None:
        """Touch the heartbeat; a beat that cannot write is SAID, once per
        errno — a full disk or a removed `.refmatrix/` used to stop the beat
        in silence, and the hub then restarted a healthy daemon as "wedged"
        with nothing on either side saying why (ch-bsd plan-4 r1 #m / r3
        #m-6). `_f` is the done-callback's future, unused."""
        try:
            heartbeat_path(self.root).touch()
        except OSError as e:
            seen = self.__dict__.setdefault("_hb_errnos", set())
            if e.errno not in seen:
                seen.add(e.errno)
                self._log(f"heartbeat touch failed: {e!r} (said once per errno; the "
                          f"supervisor reads this daemon as wedged after "
                          f"{HEARTBEAT_STALE_S:g}s without a beat)")

    def _stop_heartbeat(self) -> None:
        ev = getattr(self, "_heartbeat_stop", None)
        if ev is not None:
            ev.set()
        th = getattr(self, "_heartbeat_thread", None)
        if th is not None and th.is_alive():
            th.join(timeout=2.0)

    def _run_pending_repair(self) -> "dict | None":
        """Boot-time repair (plan-4 task 4.2): when a read surface left
        `repair.needed`, rebuild the named table BEFORE serving and clear
        the marker. None when there is nothing to do. A `RepairAbort` (real
        duplicates) is logged loudly and the marker KEPT, so `daemon status`
        keeps saying `repair pending` until an operator resolves it."""
        from refmatrix.store import RepairAbort
        marker = read_repair_marker(self.root)
        if not marker:
            return None
        table = str(marker.get("table") or "unknown")
        if table != "entities":
            self._log(f"repair.needed names unknown table {table!r}; clearing the marker")
            repair_marker_path(self.root).unlink(missing_ok=True)
            return {"table": table, "skipped": "unknown-table"}
        try:
            with self._store_lock:
                rep = self.store.rebuild_entities_indexes()
        except RepairAbort as e:
            self._log(f"repair ABORTED for entities: {e}; marker kept — operator action needed")
            return {"table": table, "aborted": str(e)}
        repair_marker_path(self.root).unlink(missing_ok=True)
        self._repair_needed = None
        self._log(f"repaired entities rows={rep['rows']} indexes={rep['indexes']} "
                  f"(queued by {marker.get('op')})")
        return {"table": table, **rep}

    def _arm_deferred_exit(self, exc: BaseException, where: str) -> None:
        """A READ degraded on an invalidated store: answer the caller, then
        exit shortly so launchd's respawn runs the boot repair — instead of
        serving an invalidated DuckDB with a healthy ping until an unrelated
        op trips the fast-exit (ch-bsd plan-4 r1 #m-10). RMX_DEGRADE_EXIT_S
        (default 2) lets the reply flush first."""
        import threading as _t
        delay = env_float("RMX_DEGRADE_EXIT_S", 2.0, logger=__name__)  # r6 #m-1

        def _later():
            time.sleep(delay)
            self._fast_exit_if_invalidated(exc, where)
        _t.Thread(target=_later, name="rmxd-deferred-exit", daemon=True).start()

    WRITER_LOST_EXIT_CODE = 2

    def _writer_lost(self, reason: str) -> None:
        """THE writer-lost exit (bug-113; decision d9bw(d) — plan-18.3's
        in-daemon reclaim uses this one too). The writer could not be reopened,
        so this daemon holds no lock on its own catalog and another process
        could open it. Log one line, then `os._exit(2)` IMMEDIATELY, still
        holding `_store_lock`: no timer, no `_stop`, no graceful shutdown. The
        graceful path ends in `os._exit(0)`, and launchd's KeepAlive
        {SuccessfulExit=0} does not respawn a 0 exit (ch-bsd r1 b-1: an idle
        daemon's shutdown beat the old 2 s timer and stayed down). The op's
        reply is lost — the client sees the socket close; the log line is the
        record."""
        try:
            self._log(f"writer-lost: {reason}; exiting {self.WRITER_LOST_EXIT_CODE} "
                      "for the supervisor's respawn")
            if self.log_fh is not None:
                self.log_fh.flush()
        finally:
            os._exit(self.WRITER_LOST_EXIT_CODE)

    def _repair_missing_slot_locked(self, survivor: str, missing: str) -> None:
        """Clone the surviving rotation slot into the missing one and reopen
        the writer. Caller holds `_store_lock`. One body for the startup
        asymmetric repair and the merge op's copy2-failure exit (ch-bsd r2
        m-r2-5: B stayed missing until a restart). The writer is reopened
        through THE reopen whether or not the clone worked; a clone failure
        is raised after that."""
        survivor_path = self._replica_file(survivor)
        missing_path = self._replica_file(missing)
        if self.store is not None:
            # close() in its own finally (bug-110 r1 #m-3): a CHECKPOINT that raised
            # used to skip it, and the in-process copy then ran with the store open.
            try:
                self.store._connect().execute("CHECKPOINT")
                self.store.flush_fragments()
            except Exception as exc:
                self._log(f"rotation slot repair: pre-copy checkpoint failed: {exc!r}")
            finally:
                self.store.close()
        clone_exc: "BaseException | None" = None
        try:
            _copy_out_of_process(survivor_path, missing_path)
        except Exception as exc:
            clone_exc = exc
            try:
                missing_path.unlink()             # never leave a partial clone
            except FileNotFoundError:
                pass
            except OSError as uexc:
                self._log(f"rotation slot repair: unlink partial {missing_path.name}: {uexc!r}")
        marker = self._active_marker()
        current = marker.read_text().strip() if marker.exists() else ""
        if current not in ("A", "B") or not self._replica_file(current).exists():
            marker.write_text(survivor)
        try:
            self._reopen_writer(marker.read_text().strip())
        except Exception as exc:
            raise SlotRepairError("reopen", f"writer reopen after cloning {survivor} -> "
                                  f"{missing} failed", exc) from exc
        if clone_exc is not None:
            raise SlotRepairError("clone", f"clone {survivor} -> {missing} failed",
                                  clone_exc) from clone_exc
        log_size = self.store.log_path.stat().st_size \
            if self.store.log_path.exists() else 0
        self._write_slot_offset("A", log_size)
        self._write_slot_offset("B", log_size)
        self._log(
            f"rotation slot repair: cloned {survivor} -> "
            f"{missing}, active={self._active_slot}, "
            f"log_offset={log_size}"
        )

    def _install_writer_store(self, st: "Store", slot: str) -> None:
        """THE install of an opened writer Store (plan-23.1 R1.6 builds on this
        name): the daemon's store, its active slot, and the read replica link."""
        self.store = st
        self._active_slot = slot
        self._refresh_read_only_link()

    def _reopen_writer(self, slot: "str | None" = None) -> None:
        """THE writer reopen: open the Store on `slot` (default: the active
        slot) and its connection — the DuckDB file lock, via
        `backend.open_duckdb` — then install it. Caller holds `_store_lock`."""
        assert self._store_lock.locked(), "_reopen_writer needs _store_lock held"
        slot = slot or self._active_slot or self._read_active_slot()
        st = Store(self.root, partition=self.partition)
        st.db_path = self._replica_file(slot)
        try:
            st.init()
            st._connect()
        except BaseException:
            Daemon._force_close_store(st)
            raise
        self._install_writer_store(st, slot)

    def _cap_launchd_logs(self) -> None:
        """Task 33.2 D8: the daemon's launchd logs, checked again on the tick."""
        from refmatrix import retention
        for line in retention.cap_launchd_logs(self.root, "daemon"):
            self._log(f"launchd log: {line}")

    def _attach_backend_log(self) -> None:
        """Route the `refmatrix.backend` logger (open_duckdb's stale-holder
        warnings) into rmxd.log (ch-bsd r1 m-2); it had no handler here."""
        import logging as _logging
        daemon = self

        class _ToDaemonLog(_logging.Handler):
            def emit(self, record: _logging.LogRecord) -> None:
                daemon._log(f"backend: {record.getMessage()}")

        self._backend_log_handler = _ToDaemonLog(level=_logging.WARNING)
        lg = _logging.getLogger("refmatrix.backend")
        lg.addHandler(self._backend_log_handler)
        if lg.level == _logging.NOTSET or lg.level > _logging.WARNING:
            lg.setLevel(_logging.WARNING)

    def _detach_backend_log(self) -> None:
        import logging as _logging
        h = getattr(self, "_backend_log_handler", None)
        if h is not None:
            _logging.getLogger("refmatrix.backend").removeHandler(h)
            self._backend_log_handler = None

    def _fast_exit_if_invalidated(self, exc: BaseException, where: str) -> None:
        """If `exc` looks like DuckDB index-drift / DB-invalidation,
        log + exit hard so the supervisor can spawn a fresh daemon
        before a DuckDB internal worker crashes us via std::terminate."""
        if not self._is_fatal_invalidation(exc):
            return
        with self._fast_exit_lock:
            if self._fast_exit_armed:
                return
            self._fast_exit_armed = True
        # Queue the boot-time entities rebuild from EVERY detector, not only
        # the grep miss (ch-bsd plan-4 r1 #b-4: the watcher-flush order of
        # the incident still crash-looped). The rebuild is 0.3 s and
        # idempotent; a marker on a healthy table costs one rebuild.
        try:
            self._mark_repair_needed("entities", op=where)
        except Exception:  # noqa: BLE001 — never block the exit
            pass
        self._shutdown_event.set()
        self._stop = True
        try:
            self._log(
                f"fast-exit: {where}: detected DuckDB invalidation; "
                f"daemon exiting so supervisor can restart. exc={exc!r}"
            )
        except Exception:
            pass
        # Flush log fh before _exit so the message lands on disk.
        try:
            if self.log_fh is not None:
                self.log_fh.flush()
        except Exception:
            pass
        os._exit(2)

    def _final_flush(self, *, budget_s: "float | None" = None,
                     elapsed_s: "float | None" = None) -> bool:
        """Flush bitmap fragments before exit. True when the flush ran.

        `_start_periodic_flush`'s docstring names a skipped flush as the
        "relational tables ahead of the bitmaps" surface that wedged viascope,
        so when this is skipped the log has to say WHY with evidence rather
        than a guess. The first version waited a flat 5 s and then wrote
        "leaked worker likely holds it", which is a hypothesis; the in-flight
        op registry turns it into the op's name and how long it has been
        running (bug-041).

        Still bounded: blocking forever here leaves a zombie holding the
        writer-slot file lock, which stops the next spawn from taking over.

        The bound is no longer a constant. `elapsed_s` says how long the stop
        has already run, and the budget is what is left of the supervisor's
        ExitTimeOut once the bounded store close is paid for (bug-051 / ch-bsd
        #s-1: a flat 15 s here pushed the two stops bug-041 reproduced past
        launchd's 45 s, and a SIGKILL mid-close is what corrupts the entities
        ART index). A zero budget SKIPS the flush and says why.
        """
        if budget_s is None and elapsed_s is not None:
            budget_s = remaining_flush_budget_s(elapsed_s)
        if budget_s is not None and budget_s <= 0.0:
            spent = f"{elapsed_s:.1f}s" if elapsed_s is not None else "its stages"
            self._log(
                f"final flush skipped: no budget left — the stop spent {spent} "
                f"of its {stop_grace_s():.0f}s grace and the store close is owed "
                f"{store_close_budget_s():.0f}s. Flushing anyway risks a SIGKILL "
                "mid-close (the ART-index corruption path, 2026-09-14)."
            )
            return False
        if self.store is None:
            return False
        budget = (budget_s if budget_s is not None
                  else flush_budget_ceiling_s())
        try:
            if self._store_lock.acquire(timeout=budget):
                try:
                    self.store.flush_fragments()
                    return True
                finally:
                    self._store_lock.release()
            with self._inflight_lock:
                now = time.time()
                # Oldest first — the likeliest holder leads the line. One
                # entry per CALL, so two concurrent `ingest_path`s render as
                # two ages instead of collapsing to one (bug-053).
                held = ", ".join(
                    f"{op} ({now - t0:.0f}s)"
                    for op, t0 in sorted(self._inflight_ops.values(),
                                         key=lambda ot: ot[1]))
            # Built outside the f-string: nesting a multi-line quoted literal
            # inside an f-string expression is PEP 701 syntax (3.12+), and
            # `pyproject` declares `requires-python = ">=3.10"`. It parsed here
            # because the workstation runs 3.14 (bug-046 / ch-bsd #b-4).
            holder = held or ("nothing tracked — the holder is not an op, "
                              "check the watcher or a background tick")
            self._log(
                f"final flush skipped: _store_lock contended ({budget:.0f}s "
                f"timeout); in flight: {holder}; "
                f"exiting anyway so the next spawn isn't blocked"
            )
            return False
        except Exception as exc:
            self._log(f"final flush failed: {exc!r}")
            return False

    def _drain_pool(self, name: str, pool, timeout_s: float) -> None:
        """Bounded ThreadPoolExecutor shutdown. ThreadPoolExecutor.shutdown
        has no native timeout — `wait=True` is unbounded and `wait=False`
        returns immediately without draining. Workaround: cancel queued
        futures + initiate non-blocking shutdown, then join the worker
        threads with a per-thread budget bounded by `timeout_s` total.

        Leaks worker threads on timeout. Acceptable for shutdown — process
        exit reaps them. Cooperative cancellation (_shutdown_event) in the
        long-running ops should make the timeout rare."""
        import time as _time
        pool.shutdown(wait=False, cancel_futures=True)
        deadline = _time.monotonic() + timeout_s
        # Internal: ThreadPoolExecutor.shutdown(wait=False) leaves the
        # worker threads referenced on `_threads`. Public API exposes no
        # timed join. Reach through to the worker set; if the contract
        # changes upstream we fall back to a single sleep-until-deadline.
        workers = getattr(pool, "_threads", None)
        if not workers:
            return
        for t in list(workers):
            remaining = deadline - _time.monotonic()
            if remaining <= 0:
                break
            t.join(timeout=remaining)
        # Count what is ACTUALLY still running. The old message reported
        # `len(workers)` — the pool SIZE — so a single stuck thread in `disp`
        # read as "20 workers may outlive shutdown" and the log overstated the
        # damage by the width of the pool (bug-041).
        live = [t for t in list(workers) if t.is_alive()]
        if live:
            with self._inflight_lock:
                ops = sorted(op for op, _t0 in self._inflight_ops.values())
            self._log(
                f"pool drain {name}: timed out after {timeout_s:.0f}s, "
                f"{len(live)} of {len(workers)} workers still running"
                + (f" (in flight: {', '.join(ops)})" if ops else "")
            )

    def _reap_predecessor(self, sock_path: Path) -> bool:
        """Kill any predecessor daemon for this root so a fresh launch wins.

        Targets the pid named in the pid file (the single owner slot) — a
        wedged process that holds the file but no longer serves, or a healthy
        orphan that should defer to this newer launch. SIGTERM, then escalate
        to SIGKILL. Returns True when it is safe to bind (predecessor gone, or
        none existed); False only if a predecessor survives SIGKILL AND still
        answers the socket — in which case the caller yields to avoid a
        double-bind that could corrupt the DuckDB WAL.

        A stale socket file (no listener) is unlinked either way."""
        my_pid = os.getpid()
        old = read_pid(self.root)  # live pid from the pid file, or None
        if old is not None and old != my_pid and heartbeat_age(self.root) <= HEARTBEAT_STALE_S:
            # A predecessor whose heartbeat is fresh is WORKING (an ingest, an
            # index rebuild, a model reconnect). Killing it is the 2026-09-14
            # ART corruption; yield instead — launchd retries in 10 s and the
            # adoption above already asked it to stop (plan-4 r1 #b-2).
            self._log(f"startup: predecessor pid={old} has a fresh heartbeat "
                      f"({heartbeat_age(self.root):.0f}s); yielding, not killing")
            return False
        if old is not None and old != my_pid:
            try:
                os.kill(old, signal.SIGTERM)
            except ProcessLookupError:
                old = None
            except PermissionError:
                old = None  # not ours to kill; fall through to the ping gate
            if old is not None:
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and is_alive(old):
                    time.sleep(0.1)
                if is_alive(old):
                    try:
                        os.kill(old, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    # Brief grace for the kernel to tear it down + release the
                    # socket.
                    kdeadline = time.monotonic() + 2.0
                    while time.monotonic() < kdeadline and is_alive(old):
                        time.sleep(0.05)
        # If something still answers the socket after the reap, a process we
        # could not kill owns it — yield rather than stomp it.
        if sock_path.exists() and ping(self.root, timeout=0.3):
            return False
        # Clean up a stale socket left by a crashed/killed predecessor.
        if sock_path.exists():
            try:
                sock_path.unlink()
            except OSError:
                pass
        return True

    def _start_http(self) -> str:
        """Bind `rmxd-http.sock` and start the verb host on it (task 24.2 R3, R4, d11; ADR 0008
        #socket-bind). Called after `rmxd.sock` is bound, so `_reap_predecessor` has already
        succeeded and a stale file may be unlinked. Every reason there is no HTTP socket is
        recorded (`_http_error`, which the identity record carries) and logged as one
        `rmxd.log` line; the daemon keeps serving line-JSON. Returns the lanes' part of the
        pools line."""
        self._http = None
        self._http_socket: "str | None" = None
        self._http_socket_bytes: "int | None" = None
        self._http_error: "str | None" = None
        path = self.root / HTTP_SOCKET_NAME
        # The registered host, importing it when none is (`httpsock.load_host`, the hub's rule
        # since task 24.3 R1): a daemon run bare, `Daemon(root).serve_forever()` in a test or an
        # embedding process, served no verbs and said so only in rmxd.log (task 33.2 R13 runs one)
        host = httpsock.load_host()
        if os.environ.get("RMX_DAEMON_HTTP", "1").strip() == "0":
            self._http_error = "disabled by RMX_DAEMON_HTTP=0"
        elif self.memory_only:
            self._http_error = ("the global store's daemon binds no HTTP socket: the hub "
                                "serves its verbs (24.2 d11)")
        elif host is None:
            self._http_error = httpsock.NO_HOST_ERROR
        else:
            n = len(os.fsencode(str(path)))
            if n >= httpsock.SUN_PATH_MAX:
                self._http_error = (f"HTTP socket path {path} is {n} bytes; AF_UNIX allows at "
                                    f"most {httpsock.SUN_PATH_MAX - 1} (macOS sun_path)")
            else:
                try:
                    if path.exists() or path.is_symlink():
                        path.unlink()               # a predecessor's (R10): it was reaped
                    server = host.serve(self, path)
                    server.bind()
                    server.start()
                except Exception as exc:  # noqa: BLE001 -- recorded and logged; line-JSON serves on
                    self._http_error = f"bind failed: {path}: {exc!r}"
                else:
                    self._http = server
                    self._http_socket = os.path.abspath(path)
                    self._http_socket_bytes = n
        if self._http_error is not None:
            self._log(f"http socket NOT bound: {self._http_error}")
            return " http=off"
        lanes = self._http.lanes
        return " " + " ".join(f"verb_{k}={v.workers}" for k, v in lanes.items())

    def _sweep_stale_curator_tmp(self) -> None:
        """Startup sweep of `curator.spool/*.tmp` (task 3.7 #fam-refine-drain). A
        failure is logged, never fatal to the boot: the leftovers are invisible to
        readers and the next start retries."""
        from refmatrix import gmd_curator
        try:
            n = gmd_curator.sweep_stale_tmp(self.root)
        except OSError as exc:
            self._log(f"curator spool tmp sweep FAILED: {exc!r}")
            return
        if n:
            self._log(f"curator spool: swept {n} stale tmp file(s)")

    def serve_forever(self) -> int:
        sock_path = socket_path(self.root)
        # the identity record's `started_at` is when this serve began, not when the (slow) store
        # open let the socket bind (task 24.1 R2)
        self._started_epoch = time.time()
        # bug-267 (rulings L151, L169, 2026-11-15): off the main thread this
        # daemon is served INSIDE a host process. The host owns its signals
        # (Python only lets the main thread install handlers, so trying raised
        # ValueError before the serve loop's `try` and left the socket bound),
        # and its stop must end the serve thread, not the host (no force-exit
        # below). The daemon PROCESS -- `_run_detached`, `serve_foreground`,
        # rmxd -- serves on its main thread and keeps both.
        in_host = threading.current_thread() is not threading.main_thread()
        # Smart startup: reap any predecessor daemon for this root before we
        # bind. launchd serializes spawns of a job, so a fresh launch is the
        # legit owner — an older process still holding the pid file (a wedged
        # alive-but-not-serving daemon) or still answering on the socket (an
        # orphan / standalone fork that escaped the supervisor) must yield to
        # it, NOT the other way round. Without this, a wedged predecessor or an
        # orphan kept the socket and every relaunch crash-looped on a refused
        # connection while `launchctl list` showed the job "running".
        if not self._reap_predecessor(sock_path):
            # Could not guarantee the predecessor is gone (it ignored SIGKILL
            # or we lack permission) AND it still answers — yield rather than
            # double-bind and corrupt the DuckDB WAL.
            self.log_fh = self.log_fh or (self.root / LOG_NAME).open("a", encoding="utf-8")
            self._log("startup: predecessor still serving after reap; yielding")
            return 0

        self.log_fh = self.log_fh or (self.root / LOG_NAME).open("a", encoding="utf-8")
        self._attach_backend_log()
        self._log(f"daemon starting pid={os.getpid()} root={self.root}")
        # bug-261: every start makes the store dir ignore itself (the deploy relaunch reaches
        # every fleet store); a differing or unwritable file is said in the log and on stderr
        from refmatrix.store import ensure_store_gitignore
        _gi_state, _gi_line = ensure_store_gitignore(self.root)
        if _gi_line:
            self._log(_gi_line)
            if _gi_state in ("differs", "failed"):
                print(f"rmxd: {_gi_line}", file=sys.stderr, flush=True)
        pid_path(self.root).write_text(str(os.getpid()))
        try:
            # a fresh instance is not shutting down: the previous marker goes
            shutdown_started_path(self.root).unlink()
        except FileNotFoundError:
            pass
        except OSError as _e:
            self._log(f"could not remove a stale shutdown.started: {_e!r}")
        # The curator spool's stale `*.tmp` files are a previous instance's crash
        # leftovers (task 3.7 r5 M1); readers never glob them. Swept here, before
        # this instance's watcher can start writing a new one.
        self._sweep_stale_curator_tmp()
        # The hook-writes spool's crash leftovers too (task-hook-writes-queue D1).
        self._sweep_stale_hook_writes_tmp()
        # Heartbeat first: the store open + repairs below can take a while
        # and the supervisor must already see "alive", not "dead".
        self._start_heartbeat()
        # `kill -USR1 <pid>` dumps EVERY thread's stack to the stderr stream
        # (daemon.stderr.log under launchd / rmxd.stderr detached). bug-015:
        # the project daemon wedged three times in an hour — ping alive,
        # heartbeat stale, every op stalled, no job lines — and there was no
        # way to see which thread held the store lock.
        try:
            import faulthandler
            faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True)
        except Exception as exc:  # noqa: BLE001 — diagnostics must not stop a boot
            self._log(f"faulthandler not registered: {exc!r}")
        # Banner the stderr stream too so an abort message landing there
        # can be correlated back to a specific daemon launch in rmxd.log.
        # Best-effort: stderr may be /dev/null when serve_forever is run
        # outside _run_detached (tests, in-process), in which case the
        # writes are silently dropped.
        try:
            sys.stderr.write(
                f"=== {time.strftime('%Y-%m-%dT%H:%M:%S')} "
                f"daemon starting pid={os.getpid()} ===\n"
            )
            sys.stderr.flush()
        except Exception:
            pass

        # Open Store once. All subsequent client ops reuse this connection,
        # so DuckDB's single-writer lock is held exactly once for the life
        # of the daemon.
        self.store = Store(self.root, partition=self.partition)
        self.store.init()
        self._log(f"store opened backend={self.store._backend.kind}")

        # Defensive recreate of idx_entity_links_lk_concept. DuckDB
        # secondary indexes drift after bulk DELETEs (prune_noise --drop,
        # purge_entity on high-degree concepts) and especially after a
        # SIGKILL'd daemon's WAL replays at next open. The fatal "Failed
        # to delete all rows from index" surfaces on the next op that
        # tries to touch entity_links — invalidating the database until
        # restart. ~1s startup cost on a 100k-row table; cheap insurance.
        try:
            r = self.store.repair_entity_links_index()
            self._log(
                f"repaired idx_entity_links_lk_concept "
                f"rows={r.get('row_count', '?')}"
            )
        except Exception as e:
            self._log(f"repair_entity_links_index failed: {e}")
        # A read surface queued an entities rebuild (task 4.1): run it
        # now, single-writer, before anything is served.
        try:
            self._run_pending_repair()
        except Exception as e:  # noqa: BLE001 — logged, boot continues
            self._log(f"pending repair failed: {e!r}; marker kept")

        if self.watch_root is not None:
            self._start_watcher()

        # Periodic bitmap-fragment flush. Fragments live in-memory in the
        # Store and only persist on close() -- so a daemon crash, SIGKILL,
        # or power loss between explicit checkpoints leaves the relational
        # tables ahead of the on-disk bitmaps. Walk every 30s and flush
        # any dirty fragments under _store_lock so we never grow more than
        # 30 seconds of unrecoverable bitmap drift.
        self._start_periodic_flush()
        # Option B: periodic index repair (DuckDB-only) -- see method docs.
        self._start_index_repair_tick()

        # Read replica via two-file rotation. Files: catalog.A.duckdb,
        # catalog.B.duckdb. A marker `.refmatrix/active` stores which
        # slot is the current writer. Refresh = catch up the inactive
        # slot then atomically swap the marker; the just-promoted slot
        # becomes writer, the demoted slot becomes the frozen reader.
        # `rmx replica path` reports the reader file for CLI tools that
        # want a lock-free read connection.
        self._active_slot = self._read_active_slot()
        self._bootstrap_rotation_if_needed()
        # Defensive rebind: `Store(self.root, ...)` opened the legacy
        # `catalog.duckdb` by default. `_bootstrap_rotation_if_needed`
        # rebinds to the active slot ONLY when it has to copy the
        # legacy file into A/B. When both slots already exist, the
        # bootstrap returns early and the store is still pointed at
        # `catalog.duckdb` — writes leak into the legacy file until
        # the first replica swap rebinds. Force the rebind here so
        # every write from line one targets the rotation-tracked slot.
        active_path = self._replica_file(self._active_slot)
        if (self.store is not None
                and active_path.exists()
                and self.store.db_path != active_path):
            try:
                self.store._connect().execute("CHECKPOINT")
                self.store.flush_fragments()
                self.store.close()
            except Exception as exc:
                self._log(f"init slot rebind: close failed: {exc!r}")
            try:
                self.store = Store(self.root, partition=self.partition)
                self.store.db_path = active_path
                self.store.init()
                self._log(
                    f"init slot rebind: db_path -> {active_path.name}"
                )
            except Exception as exc:
                # Fall back to the legacy file; daemon stays alive but
                # writes will continue to land in catalog.duckdb. Log
                # so the operator notices the drift.
                #
                # "Log so the operator notices" was not enough. cliquet served
                # 1 entity out of 3545 from the legacy file after this fired,
                # and nothing surfaced it: `rmx daemon status` said running,
                # the hub said daemon_up + stale_files 0. The line below is
                # why `_store_health` reports `slot_bound`, and why the hub
                # alerts on it.
                self._log(
                    f"init slot rebind FAILED: {exc!r} — SERVING LEGACY "
                    f"catalog.duckdb; the rotation slot "
                    f"{active_path.name} is NOT bound and its contents are "
                    f"invisible until this is fixed"
                )
                self.store = Store(self.root, partition=self.partition)
                self.store.init()
        # Reconcile the on-disk marker to the slot we actually opened.
        # The rebind can land on a different slot than the marker named
        # (e.g. the intended slot was lock-held by a lingering daemon
        # during a supervised restart, or a prior swap drifted). Persist
        # the truth so the next swap / `rmx replica status` don't trust a
        # lying marker. No-op on the legacy fallback (real is None).
        real = self._writer_slot_from_store()
        if real is not None:
            self._active_slot = real
            if self._read_active_slot() != real:
                try:
                    self._active_marker().write_text(real)
                    self._log(f"init marker reconcile: active -> {real}")
                except OSError as exc:
                    self._log(f"init marker reconcile failed: {exc!r}")
        # Point read_only.duckdb at the reader (non-writer) slot so
        # out-of-process readers always have a lock-free path even before
        # the first rotation cycle. Derived from the real writer above.
        self._refresh_read_only_link()
        # Boot drain of the hook-writes spool (task-hook-writes-queue D2 / R11.7, AC-2): an
        # entry queued before a crash or a restart is applied now, on the rebound writer
        # slot and before the startup snapshot, not a flush interval later. A failure is
        # logged and the entries stay for the first tick; a store invalidation fast-exits.
        try:
            self._drain_hook_writes()
        except Exception as exc:  # noqa: BLE001 -- logged; fatal classified below
            self._log(f"hook_writes boot drain FAILED: {exc!r}; entries stay for the tick")
            self._fast_exit_if_invalidated(exc, "hook_writes boot drain")
        # Writer rotation is dropped: the writer stays pinned to the active
        # slot for the daemon's life. No refresh/swap thread is started — the
        # swap could promote a log-replayed slot missing under-logged state.
        # Snapshot-tier: unidirectional copy of writer catalog into
        # `catalog.read.duckdb`, regenerated within ~250ms after each write op.
        # This is the sole read path now (A/B kept only as the writer's slot).
        self._start_snapshot_tick()
        # facts.log rotation: keep the append-only mutation log from growing
        # unbounded across re-ingests (a churned store reached 2.4GB).
        self._start_factslog_compact_tick()
        # Materialize an initial snapshot at startup so readers spawning
        # right after `daemon start` already have a lock-free file to
        # open. Best-effort: a checkpoint failure here doesn't block
        # serve_forever — the snapshot tick retries on the first write.
        try:
            self._snapshot_catalog(force=True)
        except Exception as exc:
            self._log(f"startup snapshot failed: {exc!r}")
        # In-memory mirror. Constructed + warmed from the startup
        # snapshot above. Disabled with RMX_MEM_MIRROR=0 on memory-
        # constrained hosts. See `_MemMirror`.
        if os.environ.get("RMX_MEM_MIRROR", "1") != "0":
            self._mem_mirror = _MemMirror(self)
            if self._mem_mirror.refresh():
                self._log("mem mirror ready")
            else:
                self._log("mem mirror not ready (no snapshot yet)")

        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(sock_path))
        os.chmod(sock_path, 0o600)
        srv.listen(16)
        srv.settimeout(1.0)

        def _shutdown(*_):
            self._stop = True
            self._shutdown_event.set()
        if not in_host:
            signal.signal(signal.SIGTERM, _shutdown)
            signal.signal(signal.SIGINT, _shutdown)

        # Bounded thread pool for per-connection handlers so a long-running
        # op (e.g. a multi-minute ingest holding _store_lock) does not
        # block the accept loop. Without this, `rmx daemon stop` and every
        # other client call queue behind the slow op and the only escape
        # is SIGKILL -- which risks DuckDB WAL corruption.
        #
        # Two-pool design — separates interactive CLI ops from bulk
        # background work so a long-running ingest can't starve `rmx
        # query`, `rmx stats`, etc. queued behind it.
        #
        #   cli_pool  — small. Latency-sensitive reads (query, context,
        #               neighbors, stats, ping, etc.).
        #   bg_pool   — bigger. Bulk + mutating ops (ingest_path,
        #               ingest_gmd, sync_*, prune_noise, vacuum,
        #               checkpoint, flush_queue, learn_from_grep, etc.).
        #   disp_pool — accept-loop handoff. Reads the request, classifies
        #               by op name, hands off to the right backend pool.
        #               Sized to cli + bg + slack so it never becomes the
        #               bottleneck.
        #
        # `_store_lock` still serializes mutations — pools shape
        # *scheduling*, not lock semantics. The win is that a cli request
        # arriving while bg_pool is saturated lands directly in cli_pool's
        # own queue at position 0, instead of behind N bg tasks in a
        # single shared pool.
        #
        # Sizing: `RMX_DAEMON_CLI_WORKERS` (default 4),
        # `RMX_DAEMON_BG_WORKERS` (default 12). Legacy
        # `RMX_DAEMON_WORKERS` is honored as a total budget when set —
        # split 1:3 cli:bg.
        from concurrent.futures import ThreadPoolExecutor

        legacy = os.environ.get("RMX_DAEMON_WORKERS")
        if legacy:
            total = max(2, int(legacy))
            cli_workers = max(1, total // 4)
            bg_workers = max(1, total - cli_workers)
        else:
            cli_workers = int(os.environ.get("RMX_DAEMON_CLI_WORKERS", "4") or "4")
            bg_workers = int(os.environ.get("RMX_DAEMON_BG_WORKERS", "12") or "12")
        cli_pool = ThreadPoolExecutor(
            max_workers=cli_workers, thread_name_prefix="rmxd-cli",
        )
        bg_pool = ThreadPoolExecutor(
            max_workers=bg_workers, thread_name_prefix="rmxd-bg",
        )
        disp_pool = ThreadPoolExecutor(
            max_workers=cli_workers + bg_workers + 4,
            thread_name_prefix="rmxd-disp",
        )
        # Expose for handlers / introspection / shutdown.
        self._cli_pool = cli_pool
        self._bg_pool = bg_pool
        self._disp_pool = disp_pool
        # task 24.2 R3/d3: the verb host's HTTP socket binds AFTER rmxd.sock (above), with
        # lanes of its own that no op pool shares; their sizes ride on the pools line (L422 (1)).
        lanes_line = self._start_http()
        self._log(
            f"pools cli={cli_workers} bg={bg_workers} "
            f"disp={cli_workers + bg_workers + 4}" + lanes_line
        )
        # task 24.1 R2 (+ 24.2 R3, R4): both sockets are settled, so this daemon is the store's;
        # record who it is, with the HTTP socket or why there is none
        write_identity(self)
        self._start_embedder_warmup()

        def _run_handler(c) -> None:
            try:
                with c:
                    self._handle(c, cli_pool, bg_pool)
            except Exception as exc:
                self._log(f"handler thread crashed: {exc!r}")

        try:
            while not self._stop:
                try:
                    conn, _ = srv.accept()
                except socket.timeout:
                    continue
                disp_pool.submit(_run_handler, conn)
        finally:
            # FIRST act of shutdown: say so on disk. The supervisor reads
            # this marker to tell a draining daemon from a wedged one — the
            # heartbeat cannot, it stops a few lines below (r3 #b-2).
            try:
                shutdown_started_path(self.root).touch()
            except OSError as _e:
                self._log(f"could not write shutdown.started: {_e!r}")
            # ONE budget for everything below. Every stage asks it for time
            # rather than assuming its own constant is affordable, so the sum
            # cannot cross the supervisor's ExitTimeOut however the per-stage
            # numbers move (bug-051 / ch-bsd #s-1).
            _stop_dl = _StopDeadline(stop_grace_s())
            _stop_t0 = time.monotonic()
            _close_reserve = store_close_budget_s()
            # Make absolutely sure the cooperative shutdown event is set:
            # serve loop may have exited via something other than the signal
            # handler (exception, explicit stop op). Workers polling this
            # event need to see it regardless of how we got here.
            self._shutdown_event.set()
            # Set ALL stop events first, before any draining/joining. The
            # periodic ticks (flush, repair, replica) each grab _store_lock
            # for a multi-second DuckDB op; if a tick fires DURING the pool
            # drain it can still be mid-call when we get to its join, leak
            # its worker thread, and pin the daemon's DuckDB connection past
            # store.close() — which is what stranded PID 79273 holding
            # catalog.B's lock for 8 minutes after "daemon stopped".
            # Model workers first: they hold no locks and no store state,
            # so reaping them early gives back ~610 MB (and any reranker)
            # while the slower DuckDB teardown runs.
            try:
                self._close_workers()
            except Exception as exc:
                self._log(f"worker shutdown failed: {exc!r}")
            if self._watch_stop is not None:
                self._watch_stop.set()
            if getattr(self, "_flush_stop", None) is not None:
                self._flush_stop.set()
            self._stop_heartbeat()
            repair_stop = getattr(self, "_repair_stop", None)
            if repair_stop is not None:
                repair_stop.set()
            factslog_stop = getattr(self, "_factslog_stop", None)
            if factslog_stop is not None:
                factslog_stop.set()
                # task 33.2 D2b: the tick waits on the rotate event's wake, not on the stop
                wake = getattr(self, "_retention_wake", None)
                if wake is not None:
                    wake.set()
            replica_stop = getattr(self, "_replica_stop", None)
            if replica_stop is not None:
                replica_stop.set()
            snapshot_stop = getattr(self, "_snapshot_stop", None)
            if snapshot_stop is not None:
                snapshot_stop.set()
                # Wake the snapshot tick out of its event.wait().
                ev = getattr(self, "_snapshot_event", None)
                if ev is not None:
                    ev.set()
            # Step 1: stop the watcher BEFORE pool shutdowns. The watcher
            # debouncer fires _flush() outside the pools but grabs
            # _store_lock — if it kicks off a new flush while we're trying
            # to drain bg_pool, that flush can hold the lock for minutes
            # against a queued bg task and pin shutdown.
            if self._watch_thread is not None:
                self._watch_thread.join(
                    timeout=_stop_dl.budget(3.0, reserve=_close_reserve))
            # Step 2: bounded pool drain. `wait=True` is unbounded — an
            # in-flight ingest/sync (cancel_check now lets it early-exit)
            # should finish within a couple seconds. Hard timeout caps
            # the worst case; we accept leaking a worker thread (daemon=True
            # via thread_name_prefix on the executor's threads are not
            # daemon, so we live with the wait_for_workers ceiling).
            #
            # Each drain takes what the stop deadline can still afford: three
            # of them at a flat 10 s is 30 s of a 45 s grace before anything
            # else has run (bug-051).
            shutdown_timeout = float(
                os.environ.get("RMX_DAEMON_SHUTDOWN_TIMEOUT_S", "10") or "10"
            )
            # task 24.2 R10: the HTTP selector stops first (no new request is read), then its
            # five lanes drain by the same bounded path as the op pools, before them: a verb
            # thread waits on op futures, never the other way (ADR 0008 #acyclic).
            http = getattr(self, "_http", None)
            if http is not None:
                http.stop(timeout_s=_stop_dl.budget(2.0, reserve=_close_reserve))
                for _lane in http.lanes.values():
                    self._drain_pool(
                        f"verb-{_lane.name}", _lane.pool,
                        _stop_dl.budget(shutdown_timeout, reserve=_close_reserve))
            for _name, _pool in (("disp", disp_pool), ("cli", cli_pool),
                                 ("bg", bg_pool)):
                self._drain_pool(
                    _name, _pool,
                    _stop_dl.budget(shutdown_timeout, reserve=_close_reserve))
            if getattr(self, "_flush_thread", None) is not None:
                self._flush_thread.join(
                    timeout=_stop_dl.budget(3.0, reserve=_close_reserve))
            repair_thread = getattr(self, "_repair_thread", None)
            if repair_thread is not None:
                repair_thread.join(
                    timeout=_stop_dl.budget(3.0, reserve=_close_reserve))
            replica_thread = getattr(self, "_replica_thread", None)
            if replica_thread is not None:
                replica_thread.join(
                    timeout=_stop_dl.budget(3.0, reserve=_close_reserve))
            # Final flush before close() so anything queued in the last
            # interval lands. close() also flushes, but doing it explicitly
            # under _store_lock keeps the on-disk state consistent if
            # close() races with a late handler.
            #
            # Bounded acquire: if a leaked drain-pool worker still holds
            # _store_lock, blocking forever here turns the daemon into a
            # zombie process that keeps the writer-slot file lock and
            # stops the next spawn from refreshing the replica. The budget
            # is whatever the stop deadline can still afford after the store
            # close is reserved (bug-051; it was a flat 15 s, which is how
            # the degraded stop reached 59 s against a 45 s ExitTimeOut). If
            # we can't get the lock in that time, the worker is in a
            # C-extension call we can't preempt -- skip the flush, SAY SO,
            # and let the process exit so a fresh daemon can take over.
            self._final_flush(elapsed_s=time.monotonic() - _stop_t0)
            srv.close()
            if sock_path.exists():
                sock_path.unlink()
            pid_p = pid_path(self.root)
            if pid_p.exists():
                pid_p.unlink()
            if self.store is not None:
                # Bounded close. A leaked pool/repair worker holding the
                # DuckDB connection mid-statement makes self._conn.close()
                # block forever -- which pins this process alive holding
                # the catalog file lock, so the next daemon spawn can never
                # open it (the exact stranding we saw with PID 79273).
                # Run close() on a background thread and bail after a budget;
                # the outer _run_detached finally calls os._exit(0) so the
                # kernel releases all fcntl/duckdb locks regardless.
                import threading as _t
                close_done = _t.Event()
                close_err: list[BaseException] = []
                def _do_close():
                    try:
                        self._st().close()
                    except BaseException as exc:
                        close_err.append(exc)
                    finally:
                        close_done.set()
                # The reserve every earlier stage kept back, capped once more
                # by what the deadline actually has left (bug-051).
                close_budget = _stop_dl.budget(_close_reserve)
                _t.Thread(
                    target=_do_close, name="rmxd-close", daemon=True,
                ).start()
                if not close_done.wait(timeout=close_budget):
                    self._log(
                        f"store close timed out after {close_budget:.1f}s "
                        "-- leaked worker holds the connection; relying on "
                        "process exit to release file locks"
                    )
                elif close_err:
                    self._log(f"store close failed: {close_err[0]!r}")
            # task 24.1 R4: after the store closes, the record says "stopped" (a fast-exit
            # never reaches here, so a crash leaves a record with no `stopped_at`)
            write_identity_stopped(self)
            self._log("daemon stopped")
            # ch-bsd r2 m-r2-3: the handler serve_forever attached comes off
            # before the log fh closes (an in-process daemon left it on the
            # logger, writing through every earlier daemon's _log).
            self._detach_backend_log()
            if self.log_fh is not None:
                try:
                    self.log_fh.close()
                except Exception:
                    pass
            if not in_host:
                # Belt-and-suspenders force-exit for the daemon PROCESS
                # (the rmxd entrypoint, serve_foreground, and _run_detached,
                # whose finally also calls os._exit(0)): atexit handlers
                # registered by concurrent.futures.thread join all worker
                # threads before interpreter shutdown -- including any we
                # leaked in _drain_pool. Skip atexit; the kernel reaps the
                # threads and releases all DuckDB file locks immediately.
                # In a host (bug-267) the serve thread returns instead: the
                # pools were shut down by `_drain_pool` within the stop
                # deadline above (bug-051), and the host owns its exit.
                os._exit(0)
        return 0

    def _start_periodic_flush(self, interval_s: float | None = None) -> None:
        """Spawn a daemon thread that periodically calls
        store.flush_fragments() so in-memory bitmap state lands on disk
        even when no explicit close() / transaction() runs.

        Without this, fragments only persist at scope exit of an outer
        s.transaction() (added in the same series) or at Store.close().
        A SIGKILL between flushes leaves the relational tables ahead of
        the bitmaps -- exactly the corruption surface that wedged
        viascope earlier today.

        Interval defaults to 30s; override via RMX_DAEMON_FLUSH_S env."""
        import threading as _t
        if interval_s is None:
            interval_s = env_float("RMX_DAEMON_FLUSH_S", 30.0, logger=__name__)  # r6 #m-1
        self._flush_stop = _t.Event()

        def _runner():
            while not self._flush_stop.is_set():
                # wait first so we don't immediately race the initial
                # transaction.flush at startup
                if self._flush_stop.wait(interval_s):
                    return
                # Outside _store_lock on purpose: reaping a worker must
                # never queue behind a multi-minute ingest holding the lock.
                try:
                    self._evict_idle_workers()
                except Exception as exc:
                    self._log(f"worker evict tick failed: {exc!r}")
                # A daemon that went private while the hub was down must not
                # stay private after it returns (bug-024). Same tick, same
                # "outside _store_lock" reasoning as the evict above.
                try:
                    self._maybe_adopt_shared()
                except Exception as exc:
                    self._log(f"shared re-probe tick failed: {exc!r}")
                if self.store is None:
                    continue
                # Drain the grep-learn queue on the SAME tick, under the same
                # reasoning as the flush below: one lock acquisition for work
                # that used to take one per `rmx grep` (bug-049).
                try:
                    self._drain_learn_queue()
                except Exception as exc:
                    self._log(f"learn-queue drain tick failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "learn-queue drain")
                # The hook-writes spool, on the same tick and before the flush (D2): the
                # Stop hook's digest queued while the writer was held lands within one
                # interval of the writer freeing (task-hook-writes-queue, bug-309).
                try:
                    self._drain_hook_writes()
                except Exception as exc:
                    self._log(f"hook_writes drain tick failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "hook_writes drain")
                try:
                    _periodic_flush(self.store, self._store_lock, self._log)
                except Exception as exc:
                    self._log(f"periodic flush failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "periodic flush")

        self._flush_thread = _t.Thread(
            target=_runner, name="rmxd-flush", daemon=True,
        )
        self._flush_thread.start()

    def _drain_hook_writes(self) -> dict:
        """Apply the hook-writes spool: the ONE entry point for the flush tick and the boot
        drain (task-hook-writes-queue D2, L212, 2026-11-24; the sibling of
        `_drain_learn_queue`).

        WHY: since bug-309 the Stop hook's promote (and the save-state promote) append a
        durable entry and return when the writer is busy, instead of waiting it out and
        failing the hook. This applies them: `hook_writes.drain` takes `_store_lock` ONCE for
        a non-empty spool and never for an empty one, applies each partition in one
        transaction with the authoring-time guard, and deletes the files after the commit.
        A committing drain requests a snapshot so replica readers see the digest without an
        unrelated write. Returns `{"applied", "superseded", "bad", "failed", "committed"}`;
        every outcome is counted and logged by the drain."""
        from refmatrix import hook_writes
        if self.store is None:
            return {"applied": 0, "superseded": 0, "bad": 0, "failed": 0, "committed": False}
        with self._hook_writes_drain_lock:
            out = hook_writes.drain(self.root, self.store, store_lock=self._store_lock,
                                    log=self._log, is_fatal=Daemon._is_fatal_invalidation)
        if out.get("committed"):
            self._request_snapshot()
        return out

    def _sweep_stale_hook_writes_tmp(self) -> None:
        """Startup sweep of `hook_writes.spool/*.tmp` (task-hook-writes-queue D1), beside the
        curator spool's. A failure is logged, never fatal to the boot: a leftover is invisible
        to readers and the next start retries."""
        from refmatrix import hook_writes
        try:
            r = hook_writes.sweep_stale_tmp(self.root)
        except OSError as exc:
            self._log(f"hook_writes spool tmp sweep FAILED: {exc!r}")
            return
        if r["removed"] or r["kept"]:
            self._log(f"hook_writes spool: swept {r['removed']} stale tmp file(s), kept "
                      f"{r['kept']} younger than {hook_writes.TMP_SWEEP_MIN_AGE_S:g}s "
                      f"(possibly an enqueue in flight)")

    def _drain_learn_queue(self) -> dict:
        """Apply queued `rmx grep` teach records in ONE lock acquisition.

        Counterpart to `learn_queue.enqueue` on the CLI side (bug-049). Every
        loss is reported: malformed lines, unusable hits and overflow are
        counted by the drain, and a learn that raises is named here rather
        than swallowed — a graph that quietly stops learning only shows up as
        retrieval slowly getting worse.
        """
        from refmatrix import learn_queue as _lq
        from refmatrix import learn_switch as _ls

        # Resolved on EVERY tick, never cached at boot: this process can live
        # for days, and an operator who flips the marker expects the next tick
        # to honour it. A value read once at startup is how a shipped switch
        # does nothing.
        if not _ls.learning_enabled(self.root):
            # Refuse, but do NOT drain: the queue is the operator's backlog and
            # eating it here would lose work that learning-on would have
            # applied. The depth is named so a skipped tick is visible
            # (CLAUDE.md#no-silent-failures) rather than looking like an empty
            # queue.
            pending = _lq.pending_lines(self.root)
            # Task 33.2 D7 (bug-518): the line is written when the state or the queue depth
            # changes, not on every tick (it was half of rmxd.log's 93% repeated lines)
            if pending and self.__dict__.get("_learn_skip_said") != pending:
                self._log(f"learn drain: skipped (learning-disabled); "
                          f"{pending} record(s) left queued")
            self.__dict__["_learn_skip_said"] = pending
            return {"applied": 0, "patterns": 0,
                    "skipped": "learning-disabled", "pending": pending}

        self.__dict__.pop("_learn_skip_said", None)    # learning on: a later skip is said
        batch = _lq.drain(self.root)
        if not batch.entries and not batch.dropped_malformed \
                and not batch.dropped_overflow:
            return {"applied": 0, "patterns": 0}

        applied = 0
        failed = 0
        done = 0
        deadline = time.monotonic() + LEARN_DRAIN_BUDGET_S
        stopped = ""
        # ONE acquisition per entry, released in between -- NOT one acquisition
        # for the batch. Coalescing is what makes the queue cheap (N greps
        # become M patterns with duplicate hits folded away); holding the
        # writer for all M would trade the CLI's 30 s wall for starving ingest,
        # recall and save-state, which is the same failure wearing different
        # clothes. The yield is safe here and only here: each entry is its own
        # write, so the lock is never released mid-`s.transaction()` -- the
        # rule `ingest_path` follows and `_sync_paths` deliberately does not.
        for entry in batch.entries:
            if self._shutdown_event.is_set():
                stopped = "shutdown"
                break
            if time.monotonic() >= deadline:
                stopped = "budget"
                break
            try:
                with _daemon_bind(self):
                    r = _learn_grep_hits(self.store, entry["pattern"],
                                         entry["hits"], Path(self.root).parent)
                applied += int(r.get("added") or 0)
                done += 1
            except Exception as exc:  # noqa: BLE001 — classified below
                if Daemon._is_fatal_invalidation(exc):
                    # Same rule as `_op_learn_from_grep`: a teach must
                    # never take the daemon down mid-tick. Mark, arm, stop
                    # draining this batch.
                    self._log(f"learn drain: store invalid ({exc!r}); "
                              f"repair queued")
                    self._mark_repair_needed("entities", op="learn_queue")
                    self._arm_deferred_exit(
                        exc, "learn_queue (deferred: boot repairs entities)")
                    stopped = "store-invalid"
                    break
                failed += 1
                done += 1
                self._log(f"learn drain: {entry['pattern']!r} failed: {exc!r}")
            # Hand the lock to anyone waiting before taking it again. Without
            # this a tight loop can reacquire before a waiting thread is
            # scheduled, which is starvation with extra steps.
            time.sleep(0)

        # Nothing is dropped to make a tick look fast: what the budget or a
        # shutdown cut off goes back on the queue for the next tick.
        leftover = batch.entries[done:]
        if leftover:
            from refmatrix import learn_queue as _lq2
            _lq2.requeue(self.root, leftover)

        msg = (f"learn drain: {done}/{len(batch.entries)} pattern(s), "
               f"{applied} file(s) added")
        if stopped:
            msg += f", stopped on {stopped}, {len(leftover)} requeued"
        if failed:
            msg += f", {failed} failed"
        if batch.dropped_malformed:
            msg += f", {batch.dropped_malformed} malformed"
        if batch.dropped_overflow:
            msg += f", {batch.dropped_overflow} dropped over queue cap"
        self._log(msg)
        if applied:
            self._request_snapshot()
        return {"applied": applied, "patterns": len(batch.entries),
                "failed": failed,
                "malformed": batch.dropped_malformed,
                "overflow": batch.dropped_overflow}

    def _start_index_repair_tick(self, interval_s: float | None = None) -> None:
        """Option B: periodically DROP+CREATE idx_entity_links_lk_concept
        so secondary-index drift (which compounds across DELETE bursts)
        never accumulates past the tick window.

        Disabled by default since DuckDB 1.5.3 fixed the ART operator
        bug that drove the original recurrence (PR #22591). Enable by
        setting RMX_INDEX_REPAIR_S=60 (or any positive integer) if a
        new drift surface appears. Cost: ~1-5s under _store_lock per
        tick on a 100k-500k entity_links table -- non-trivial under
        CLI-priority workloads.
        """
        if self.store is None:
            return
        if interval_s is None:
            interval_s = float(
                os.environ.get("RMX_INDEX_REPAIR_S", "0") or "0"
            )
        if interval_s <= 0:
            return
        import threading as _t
        self._repair_stop = _t.Event()

        def _runner():
            stop = self._repair_stop
            assert stop is not None  # set just above, before the thread starts
            while not stop.is_set():
                if stop.wait(interval_s):
                    return
                if self.store is None:
                    continue
                try:
                    with _daemon_bind(self):
                        r = self.store.repair_entity_links_index()
                    self._log(
                        f"periodic index repair: rows={r.get('row_count','?')}"
                    )
                except Exception as exc:
                    self._log(f"periodic index repair failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "index repair")

        self._repair_thread = _t.Thread(
            target=_runner, name="rmxd-repair", daemon=True,
        )
        self._repair_thread.start()

    # ---- facts.log rotation ---------------------------------------------

    def _factslog_threshold(self) -> int:
        """Max facts.log size before compaction, in bytes. Default 256 MiB.
        <=0 disables auto-compaction."""
        return int(
            os.environ.get("RMX_FACTSLOG_MAX_BYTES", str(256 * 1024 * 1024))
            or 0
        )

    def _factslog_floor_path(self) -> Path:
        """Path to the compaction floor marker — the size facts.log must reach
        before auto-compaction is worth attempting again."""
        return self.root / "factslog.floor"

    def _read_factslog_floor(self) -> int:
        p = self._factslog_floor_path()
        if not p.exists():
            return 0
        try:
            return int(p.read_text().strip() or "0")
        except (OSError, ValueError):
            return 0

    def _write_factslog_floor(self, floor: int) -> None:
        p = self._factslog_floor_path()
        try:
            if floor <= 0:
                p.unlink(missing_ok=True)
            else:
                p.write_text(str(int(floor)))
        except OSError as exc:
            self._log(f"facts.log floor write failed: {exc!r}")

    # A compaction that reclaims less than this fraction of the log did not
    # earn its cost: the log is already at (or near) its minimal form and the
    # size gate alone would re-fire it on the very next tick, forever.
    _FACTSLOG_MIN_RECLAIM = 0.10
    # How much a floored log must grow past its compacted size before another
    # attempt can pay off.
    _FACTSLOG_REGROW = 1.25

    def _compact_factslog_if_needed(self, *, force: bool = False) -> dict:
        """Compact `.refmatrix/facts.log` when it grows past the threshold.

        facts.log is the append-only mutation log: every write appends, and
        re-ingests append duplicate events the catalog already folds by name.
        Left alone it grows unbounded (a re-ingested store hit 2.4 GB).
        `dump_catalog_to_log()` rewrites it from the authoritative catalog as a
        minimal, replay-faithful current-state snapshot (atomic tmp+rename).

        Held under `_store_lock` so no concurrent `_log_event` append races the
        swap (every write op already serializes on that lock). After the swap
        every byte-offset into the old, larger log is stale, so reset the A/B
        slot offsets to the new EOF — the snapshot is full current state,
        already materialized in the catalog, so there is nothing left for a
        delta-replay to apply.

        Size-gated: returns `{skipped: ...}` until the log exceeds the
        threshold. `force=True` compacts regardless of size."""
        if self.store is None:
            return {"skipped": "no-store"}
        log_path = self.store.log_path
        try:
            size = log_path.stat().st_size
        except OSError:
            return {"skipped": "no-log"}
        threshold = self._factslog_threshold()
        # A store whose MINIMAL snapshot already exceeds the threshold (a big
        # catalog: hundreds of thousands of entities/links) can never get back
        # under it. The size gate alone therefore re-fires every tick forever,
        # rewriting hundreds of MB under `_store_lock` and reclaiming nothing —
        # observed on a 202k-entity store as `270568387 -> 270568387 bytes`
        # every 30 minutes, which also blocked `stats` RPCs long enough for the
        # hub to report a null. The floor records "compacting at this size does
        # not help"; auto-compaction resumes only after real growth past it.
        floor = self._read_factslog_floor()
        effective = max(threshold, floor)
        if not force and (threshold <= 0 or size < effective):
            return {"skipped": "under-threshold", "size": size,
                    "threshold": threshold, "floor": floor or None}
        with _daemon_bind(self):
            counts = self.store.dump_catalog_to_log()
            try:
                new_size = log_path.stat().st_size
            except OSError:
                new_size = 0
            # Old offsets point past the new EOF; reset both slots to the end.
            for slot in ("A", "B"):
                if self._slot_offset_path(slot).exists():
                    self._write_slot_offset(slot, new_size)
        reclaimed = size - new_size
        ratio = (reclaimed / size) if size else 0.0
        if ratio < self._FACTSLOG_MIN_RECLAIM:
            new_floor = int(new_size * self._FACTSLOG_REGROW)
            self._write_factslog_floor(new_floor)
            self._log(
                f"facts.log compaction reclaimed {reclaimed} bytes "
                f"({ratio:.1%}) — at its minimal size; floor set to "
                f"{new_floor} bytes (no auto-compaction until it grows past)"
            )
        elif threshold > 0 and new_size >= threshold:
            # Productive, but the compacted log is STILL over the size gate, so the plain
            # gate would re-fire on the very next tick and rewrite the whole log under
            # `_store_lock` again. Live 2026-10-15: 294 -> 264 MB at 00:11, 323 -> 277 MB
            # at 00:43, every 30 minutes, and the 00:43 hold cost a Stop-hook promote its
            # reply (bug-115). Pause until the log has really regrown.
            new_floor = int(new_size * self._FACTSLOG_REGROW)
            self._write_factslog_floor(new_floor)
            self._log(
                f"facts.log compaction reclaimed {reclaimed} bytes ({ratio:.1%}) but "
                f"left {new_size} bytes, over the {threshold}-byte gate; floor set to "
                f"{new_floor} bytes (no auto-compaction until it grows past)"
            )
        else:
            # Productive and back under the gate — drop any floor so the plain size
            # gate governs.
            new_floor = 0
            if self._read_factslog_floor():
                self._write_factslog_floor(0)
        self._log(
            f"facts.log compacted {size} -> {new_size} bytes "
            f"(entity={counts.get('entity')} link={counts.get('link')} "
            f"memory_content={counts.get('memory_content')})"
        )
        return {"compacted": True, "old_size": size, "new_size": new_size,
                "counts": counts, "reclaimed": reclaimed,
                "floor": new_floor or None}

    def _start_factslog_compact_tick(self) -> None:
        """Spawn the facts.log compaction tick. Wakes every
        RMX_FACTSLOG_COMPACT_INTERVAL_S (default 1800s) and compacts when the
        log exceeds RMX_FACTSLOG_MAX_BYTES (default 256 MiB). Low frequency
        because `dump_catalog_to_log` scans the whole catalog under
        `_store_lock` (seconds on a 100k-entity store) — only paid when the log
        is genuinely bloated. Disable by setting either env <= 0."""
        if self.store is None:
            return
        interval_s = float(
            os.environ.get("RMX_FACTSLOG_COMPACT_INTERVAL_S", "1800") or "1800"
        )
        if interval_s <= 0:
            return
        compact = self._factslog_threshold() > 0
        import threading as _t
        self._factslog_stop = _t.Event()
        # Task 33.2 D2b: the telemetry rotate event wakes this thread (no new thread, plan
        # `#scheduler`); the subscribers run here, never on a request thread or under a lock.
        from refmatrix import retention
        wake = self._retention_wake = _t.Event()
        retention.install(self.root, log=self._log, wake=wake)
        last_full: "list[float | None]" = [None]
        # D2 point 2 (c), the first run's split: the live file over twice the segment size is
        # renamed to `<class>.rotating` now, before the socket binds, so every row appended
        # from here on (the launcher's own `cli.log` row among them) lands in the fresh live
        # file; the split itself runs on the tick thread at once (the wake below)
        try:
            for cls in retention.begin_splits(self.root):
                self._log(f"telemetry split begun: {cls} renamed to {cls}.rotating")
        except Exception as exc:  # noqa: BLE001 -- said; the tick retries the split
            self._log(f"telemetry split could not begin: {type(exc).__name__}: {exc}")
        wake.set()

        def _retention(full_due: bool) -> None:
            full = full_due and (last_full[0] is None
                                 or time.monotonic() - last_full[0] >= retention.FULL_EVERY_S)
            try:
                if full:
                    last_full[0] = time.monotonic()
                    self._cap_launchd_logs()
                retention.tick(self.root, full=full, catch_up=full_due)
            except Exception as exc:  # noqa: BLE001 -- said; the next tick retries
                self._log(f"telemetry retention failed: {type(exc).__name__}: {exc}")

        def _runner():
            stop = self._factslog_stop
            assert stop is not None  # set just above, before the thread starts
            deadline = time.monotonic() + interval_s
            while not stop.is_set():
                woke = wake.wait(max(0.0, deadline - time.monotonic()))
                if stop.is_set():
                    return
                if woke:
                    wake.clear()
                    if time.monotonic() < deadline:
                        _retention(False)          # a close's events, at once (D2b)
                        continue
                deadline = time.monotonic() + interval_s
                if self.store is None:
                    continue
                if compact:
                    try:
                        r = self._compact_factslog_if_needed()
                        if r.get("compacted"):
                            self._log(
                                f"periodic facts.log compaction: "
                                f"{r['old_size']} -> {r['new_size']} bytes"
                            )
                    except Exception as exc:
                        self._log(f"periodic facts.log compaction failed: {exc!r}")
                        self._fast_exit_if_invalidated(exc, "facts.log compaction")
                self._prune_idempotency()
                _retention(True)

        self._factslog_thread = _t.Thread(
            target=_runner, name="rmxd-factslog", daemon=True,
        )
        self._factslog_thread.start()

    def _prune_idempotency(self) -> None:
        """task 24.2 R8: keys and pending markers are kept 7 days, pruned by this maintenance
        tick. A failure is a log line (and a fast-exit on an invalidation), never silent."""
        try:
            with _daemon_bind(self):
                n = self._st().prune_idempotency_keys()
            if n:
                self._log(f"idempotency keys pruned: {n} older than 7 days")
        except Exception as exc:  # noqa: BLE001 -- logged; the next tick retries
            self._log(f"idempotency key prune failed: {exc!r}")
            self._fast_exit_if_invalidated(exc, "idempotency prune")
        host = httpsock.registered_host()
        if host is not None and getattr(self, "_http", None) is not None:
            try:
                n = host.prune_markers(self.root)
                if n:
                    self._log(f"idempotency pending markers pruned: {n} older than 7 days")
            except OSError as exc:
                self._log(f"idempotency marker prune failed: {exc!r}")

    # ---- read replica (rotation) ----------------------------------------

    def _replica_file(self, slot: str) -> Path:
        """Path to a rotation slot file (`A` or `B`)."""
        return self.root / f"catalog.{slot}.duckdb"

    def _writer_slot_from_store(self) -> str | None:
        """The slot letter the store is ACTUALLY open on, read off
        `store.db_path`. Authoritative over the `active` marker: a swap
        reopens the store on the new slot before persisting the marker,
        so if that persist fails (or an abrupt restart lands mid-swap)
        the marker drifts while the store keeps writing the real slot.
        Deriving the reader from this — not the marker — guarantees the
        `read_only.duckdb` symlink never lands on the locked writer.

        Returns None for the legacy `catalog.duckdb` (not a rotation
        slot), in which case callers fall back to the marker."""
        store = getattr(self, "store", None)
        if store is None:
            return None
        try:
            name = Path(store.db_path).name
        except Exception:
            return None
        if name == self._replica_file("A").name:
            return "A"
        if name == self._replica_file("B").name:
            return "B"
        return None

    def _open_read_store(self, partition: str | None = None, *,
                         allow_mirror: bool = True) -> "Store | None":
        """Return a Store usable for a single read op.

        Resolution order (fastest → safest):
          1. In-memory mirror (`_mem_mirror`). Zero file I/O, ~1ms reads.
             Lagged by `RMX_SNAPSHOT_DEBOUNCE_MS` (default 250ms) behind
             the writer.
          2. Snapshot file `catalog.read.duckdb`. ~10ms per open. Lock-
             free because the writer never holds the snapshot open
             exclusively. Same lag as the mirror.
          3. Writer rotation slot fallback. Used only when no snapshot
             file exists yet (very early bootstrap).

        For the mirror path, the returned Store is the SHARED in-memory
        Store — callers must NOT `close()` it. The refcount + close-
        patch dance only applies to file-backed paths (which need to
        coordinate with replica swap). The mirror's own `_use_lock`
        already serializes concurrent cursors against the shared
        connection.
        """
        # Mirror path: zero-latency, no file I/O. The mirror is ONE shared
        # Store, so its partition is NOT re-pointed here: re-pointing it
        # outside the use-lock let a concurrent reader on another partition
        # re-point it again before this caller's `fn` ran (ch-bsd r9 #b-1:
        # 39 of 40 context ops answered from the wrong partition).
        # `_read_with_fallback` binds the partition INSIDE the use-lock.
        mirror = getattr(self, "_mem_mirror", None) if allow_mirror else None
        if mirror is not None:
            mirror_store = mirror.borrow()
            if mirror_store is not None:
                return mirror_store
        # File-snapshot or slot fallback path.
        from refmatrix.store import Store
        snap = self._snapshot_file()
        if snap.exists():
            target = snap
        else:
            # getattr: `_active_slot` is set at startup; a daemon that never
            # started (an op called on a bare `Daemon(root)`) reads the marker.
            active = getattr(self, "_active_slot", None) or self._read_active_slot()
            target = self._replica_file(active)
            if not target.exists():
                return None
        # Reserve the refcount BEFORE the connect attempt so a swap that
        # races a failing connect can't sneak through between increment
        # and the failure path. Released in `close()` (success) or
        # immediately on failure below.
        with self._swap_gate:
            self._read_inflight += 1
        try:
            s = Store(
                self.root,
                partition=partition or self._st().home_partition,
                read_only=True,
            )
            s.db_path = target
            s._connect()  # surface lock errors here, not at first query
        except Exception as exc:
            with self._swap_gate:
                self._read_inflight -= 1
                if self._read_inflight == 0:
                    self._swap_gate.notify_all()
            self._log(f"open_read_store({target.name}) failed: {exc!r}")
            return None
        # Patch close() so the refcount drops + notifies exactly once.
        orig_close = s.close
        already_closed = [False]
        daemon_ref = self

        def _wrapped_close() -> None:
            if already_closed[0]:
                return
            already_closed[0] = True
            try:
                orig_close()
            finally:
                with daemon_ref._swap_gate:
                    daemon_ref._read_inflight -= 1
                    if daemon_ref._read_inflight == 0:
                        daemon_ref._swap_gate.notify_all()
        s.close = _wrapped_close  # type: ignore[assignment]
        return s

    @staticmethod
    def _is_invalidated_error(exc: Exception) -> bool:
        """True if `exc` indicates a DuckDB FATAL/invalidated catalog —
        the slot file is poisoned and only a rebuild recovers it."""
        msg = str(exc).lower()
        return (
            "has been invalidated" in msg
            or "fatal error" in msg
            or "internal error" in msg
        )

    def _read_only_link(self) -> Path:
        """Symlink the daemon maintains pointing at the current READER
        (inactive) slot. In-process Stores that need to read while the
        daemon holds the writer slot open with a lock prefer this link
        over `catalog.duckdb` so they always land on a lock-free file.
        Updated atomically on every rotation swap (and on startup).
        """
        return self.root / "read_only.duckdb"

    def _reader_slot(self) -> str:
        """The slot the read replica should point at: the one the writer
        is NOT on. Derived from the store's real db_path when it sits on a
        rotation slot (drift-proof), else from the `active` marker."""
        writer = self._writer_slot_from_store()
        if writer is None:
            writer = self._read_active_slot()
        return "B" if writer == "A" else "A"

    def _set_read_only_link(self, slot: str) -> None:
        """Atomically point `read_only.duckdb` at a SPECIFIC slot file.
        os.symlink-to-temp + os.replace. No-op if symlinks aren't available
        (Windows w/o developer mode); the Store side falls back to
        `catalog.duckdb` in that case.

        Used both for the steady-state reader (`_refresh_read_only_link`)
        and, mid-refresh, to move readers onto the just-freed old-writer
        slot before the slot being caught up gets write-locked."""
        import os as _os
        target = self._replica_file(slot).name
        link = self._read_only_link()
        tmp = link.with_name(link.name + ".tmp")
        try:
            if tmp.exists() or tmp.is_symlink():
                tmp.unlink()
            _os.symlink(target, tmp)
            _os.replace(tmp, link)
        except OSError as exc:
            self._log(f"read_only.duckdb symlink update failed: {exc!r}")

    def _refresh_read_only_link(self) -> None:
        """Point `read_only.duckdb` at the lock-free reader.

        Snapshot-tier wins when `catalog.read.duckdb` exists — readers land
        on a file the writer is never attached to, so there's zero lock
        contention even mid-rotation. Falls back to the rotation reader
        slot (`_reader_slot`) when no snapshot has been taken yet, which
        keeps the bootstrap window working."""
        snap = self._snapshot_file()
        if snap.exists():
            self._set_read_only_link_to(snap.name)
            return
        self._set_read_only_link(self._reader_slot())

    def _snapshot_file(self) -> Path:
        """Snapshot-tier reader file. Materialized by `_snapshot_catalog()`
        as an atomic file-copy of the writer's current DuckDB catalog,
        regenerated after every write op (debounced)."""
        return self.root / "catalog.read.duckdb"

    def _set_read_only_link_to(self, target_name: str) -> None:
        """Atomically point `read_only.duckdb` at `target_name`. Same
        primitive as `_set_read_only_link` but takes a filename instead
        of a slot letter — used by snapshot-tier which targets
        `catalog.read.duckdb` rather than a slot file."""
        import os as _os
        link = self._read_only_link()
        tmp = link.with_name(link.name + ".tmp")
        try:
            if tmp.exists() or tmp.is_symlink():
                tmp.unlink()
            _os.symlink(target_name, tmp)
            _os.replace(tmp, link)
        except OSError as exc:
            self._log(f"read_only.duckdb symlink update failed: {exc!r}")

    def _snapshot_catalog(self, *, force: bool = False) -> dict:
        """Materialize a frozen read-only copy of the writer's catalog at
        `catalog.read.duckdb` and swing `read_only.duckdb` to it.

        CHECKPOINT flushes WAL into the main file, then a file-level copy
        produces a self-contained snapshot — no second DuckDB process,
        no shared-lock attach. Atomic via tmp + os.replace. The copy runs
        in a child process (`_copy_out_of_process`): an in-process copy
        closes a descriptor of the live slot and drops our DuckDB lock
        (bug-110).

        Debounced by RMX_SNAPSHOT_DEBOUNCE_MS (default 250ms). The
        background snapshot tick is the normal driver; ad-hoc calls
        through `_op_snapshot(force=True)` bypass the debounce.

        Skipped (`{"skipped": "no store"}`) only before the daemon has
        opened its store."""
        if self.store is None:
            return {"skipped": "no store"}
        now = time.monotonic()
        debounce_s = float(
            os.environ.get("RMX_SNAPSHOT_DEBOUNCE_MS", "250") or "250"
        ) / 1000.0
        with self._snapshot_lock:
            if not force and (now - self._last_snapshot_ts) < debounce_s:
                return {
                    "skipped": "debounced",
                    "since_last_s": now - self._last_snapshot_ts,
                }
            snap_path = self._snapshot_file()
            tmp_path = snap_path.with_name(snap_path.name + ".tmp")
            with _daemon_bind(self):
                try:
                    self.store._connect().execute("CHECKPOINT")
                except Exception as exc:
                    self._log(f"snapshot CHECKPOINT failed: {exc!r}")
                    return {"error": "checkpoint", "detail": str(exc)}
                src = self.store.db_path
                try:
                    for p in (
                        tmp_path,
                        tmp_path.with_name(tmp_path.name + ".wal"),
                    ):
                        if p.exists() or p.is_symlink():
                            p.unlink()
                    _copy_out_of_process(src, tmp_path)
                    os.replace(tmp_path, snap_path)
                except OSError as exc:
                    self._log(f"snapshot copy failed: {exc!r}")
                    return {"error": "copy", "detail": str(exc)}
            self._set_read_only_link_to(snap_path.name)
            self._last_snapshot_ts = now
            # bug-499: a new snapshot is a new graph; the adjacency for it is built
            # off the request path, so the next context call meets it warm.
            _warm_ev = getattr(self, "_adj_warm_event", None)
            if _warm_ev is not None:
                _warm_ev.set()
            try:
                size = snap_path.stat().st_size
            except OSError:
                size = 0
            # Refresh the in-memory mirror off the new snapshot so the
            # next read sees fresh state. Best-effort: a refresh failure
            # leaves the previous mirror in place and `_open_read_store`
            # falls back to the snapshot file.
            mirror = getattr(self, "_mem_mirror", None)
            if mirror is not None:
                try:
                    mirror.refresh()
                except Exception as exc:
                    self._log(f"mem mirror refresh raised: {exc!r}")
            return {
                "snapshot_path": str(snap_path),
                "size": size,
                "source": str(src),
            }

    def _request_snapshot(self) -> None:
        """Mark catalog as having an outstanding write that needs to land
        in the snapshot. The snapshot tick picks this up within the
        debounce window and runs `_snapshot_catalog()`.

        Safe to call under `_store_lock` (sets a flag + signals an Event;
        does no DuckDB work itself). Write-op handlers call this at the
        tail of their handler so readers see fresh state within ~250ms."""
        self._snapshot_dirty = True
        ev = self._snapshot_event
        if ev is not None:
            ev.set()

    def _start_snapshot_tick(self) -> None:
        """Spawn the snapshot ticker. Sleeps on `_snapshot_event` until a
        write op fires; on wake, sleeps `RMX_SNAPSHOT_DEBOUNCE_MS` to
        coalesce burst writes, then runs `_snapshot_catalog(force=True)`.

        Disabled by setting RMX_SNAPSHOT_DEBOUNCE_MS=0."""
        if self.store is None:
            return
        debounce_ms = float(
            os.environ.get("RMX_SNAPSHOT_DEBOUNCE_MS", "250") or "250"
        )
        if debounce_ms <= 0:
            return
        debounce_s = debounce_ms / 1000.0
        import threading as _t
        self._snapshot_stop = _t.Event()
        self._snapshot_event = _t.Event()

        def _runner():
            stop = self._snapshot_stop
            ev = self._snapshot_event
            assert stop is not None and ev is not None  # set before thread start
            while not stop.is_set():
                ev.wait()
                if stop.is_set():
                    return
                ev.clear()
                if stop.wait(debounce_s):
                    return
                if not self._snapshot_dirty:
                    continue
                self._snapshot_dirty = False
                try:
                    self._snapshot_catalog(force=True)
                except Exception as exc:
                    self._log(f"snapshot tick failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "snapshot tick")

        self._snapshot_thread = _t.Thread(
            target=_runner, name="rmxd-snapshot", daemon=True,
        )
        self._snapshot_thread.start()
        self._start_adjacency_warm()

    def _warm_adjacency(self) -> dict:
        """Build the PPR adjacency of the CURRENT snapshot into the disk tier
        (`adjacency.cache.npz`), on a snapshot store of its own, so the next
        `context` call finds it instead of building the 157k-node graph inside
        its own rerank budget (bug-499). The cache key is the identity of the
        snapshot file the store opened (`Store._snapshot_ident`), so a write the
        snapshot has not absorbed yet cannot make a stale graph look current.
        Never touches `_store_lock` or the writer. Warms the partition
        `verbs.context` asks for, `discovery.store_name(root)`, resolved once when
        the thread starts: never the writer's `_partition_name`, which
        `with_partition` rebinds under other ops (bsd-fix499 S1).

        Returns `{"nodes", "seconds"}` when the build's key is on disk, else
        `{"skipped": reason}` or `{"error": reason}`; `_start_adjacency_warm`
        logs every result without `nodes` (bsd-fix499 S3)."""
        import json as _json

        from refmatrix.pagerank import cached_adjacency
        t0 = time.monotonic()
        rs = self._open_read_store(getattr(self, "_adj_warm_partition", None),
                                   allow_mirror=False)
        if rs is None:
            return {"skipped": "no read snapshot"}
        try:
            ident = getattr(rs, "_snapshot_ident", None)
            if ident is None:
                return {"skipped": "snapshot not identifiable"}
            adj = cached_adjacency(rs)
            try:
                meta = _json.loads(
                    (Path(rs.root) / "adjacency.cache.json").read_text())
                landed = meta["key"][-1] == ["snapshot", *ident]
            except (OSError, ValueError, KeyError, IndexError) as exc:
                return {"error": f"the disk tier cannot be read back ({exc!r})"}
            if not landed:
                return {"error": "the disk tier does not hold this snapshot's key "
                                 "(the write failed, or another process wrote its own)"}
            return {"nodes": len(adj), "seconds": time.monotonic() - t0}
        finally:
            _close_read_store(self, rs)      # a failed close is said and counted (bug-538)

    def _start_adjacency_warm(self) -> None:
        """Spawn the adjacency warm thread. It sleeps on `_adj_warm_event`
        (set by `_snapshot_catalog` after each new snapshot, and once now for
        the snapshot the daemon booted with), waits for a quiet period of
        `RMX_ADJ_WARM_QUIET_S` (default 1.0 s) with no newer snapshot so a write
        burst pays one build, then runs `_warm_adjacency`. Every outcome other
        than a persisted build is logged (an exception, a skip, a build whose
        disk-tier write did not land), never raised: the request path still
        builds on a miss (bsd-fix499 S3)."""
        import threading as _t

        from refmatrix import discovery
        quiet = env_float("RMX_ADJ_WARM_QUIET_S", 1.0, logger=__name__)
        # Resolved ONCE, not read from the writer per warm: `_st()._partition_name` is
        # rebound by `with_partition` under ingest jobs and memory ops (bsd-fix499 S1).
        self._adj_warm_partition = discovery.store_name(Path(self.root))
        stop = self._snapshot_stop
        ev = _t.Event()
        self._adj_warm_event = ev

        def _runner():
            assert stop is not None  # set by _start_snapshot_tick before this runs
            while not stop.is_set():
                if not ev.wait(timeout=1.0):
                    continue
                while not stop.is_set():
                    ev.clear()
                    if stop.wait(quiet):
                        return
                    if not ev.is_set():
                        break
                if stop.is_set():
                    return
                try:
                    res = self._warm_adjacency()
                    if "nodes" not in res:
                        self._log(f"adjacency warm: not persisted: {res}")
                except Exception as exc:
                    self._log(f"adjacency warm failed: {exc!r}")
                    self._fast_exit_if_invalidated(exc, "adjacency warm")

        self._adj_warm_thread = _t.Thread(
            target=_runner, name="rmxd-adjacency-warm", daemon=True)
        self._adj_warm_thread.start()
        if self._snapshot_file().exists():
            ev.set()

    @staticmethod
    def _force_close_store(st) -> None:
        """Guarantee a Store's DuckDB connection (and its file lock) is
        released, even if flush_fragments() would re-raise on a poisoned
        catalog. Drops `_conn` directly, then best-effort close(). Safe on
        None. This is the no-leak backstop for every transient slot Store
        the rotation opens."""
        if st is None:
            return
        conn = getattr(st, "_conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
            st._conn = None
        try:
            st.close()
        except Exception:
            pass

    def _active_marker(self) -> Path:
        """File storing the current writer-slot letter (A or B)."""
        return self.root / "active"

    def _read_active_slot(self) -> str:
        """Read the currently-active (writer) slot from disk. Defaults to A."""
        m = self._active_marker()
        if m.exists():
            try:
                val = m.read_text().strip()
                if val in ("A", "B"):
                    return val
            except OSError:
                pass
        return "A"

    def _inactive_slot(self, active: str | None = None) -> str:
        active = active or getattr(self, "_active_slot", None) or self._read_active_slot()
        return "B" if active == "A" else "A"

    def _slot_offset_path(self, slot: str) -> Path:
        """Path to the byte-offset marker for a slot. The marker stores the
        end-of-facts.log byte position up through which the slot is
        current. Refresh applies log events [offset..end-of-log] to the
        inactive slot, then writes the new offset alongside."""
        return self.root / f"catalog.{slot}.offset"

    def _read_slot_offset(self, slot: str) -> int:
        p = self._slot_offset_path(slot)
        if not p.exists():
            return 0
        try:
            return int(p.read_text().strip() or "0")
        except (OSError, ValueError):
            return 0

    def _write_slot_offset(self, slot: str, offset: int) -> None:
        p = self._slot_offset_path(slot)
        try:
            p.write_text(str(int(offset)))
        except OSError as exc:
            self._log(f"slot offset write failed for {slot}: {exc!r}")

    def _refresh_replica_now(self) -> dict:
        """No-op: writer rotation is dropped (see body). Kept so the
        `replica refresh` RPC and any lingering caller degrade gracefully."""
        # Writer rotation is DROPPED. The swap promoted the inactive slot —
        # caught up only by facts.log delta-replay — to writer; any state not
        # fully captured by the log (memory_content historically, plus any
        # under-logged table or off-log direct write made while the daemon was
        # down) was absent from the promoted slot, and the snapshot rebuilt
        # from the new writer lost it. Snapshot-tier (`catalog.read.duckdb`, a
        # full copy of the writer) is the read path, so the swap bought nothing
        # and only risked data loss. The writer now stays pinned to the active
        # slot for the daemon's life; the refresh thread is no longer started.
        # Retained as a no-op so the `replica refresh` RPC degrades gracefully.
        return {"enabled": False, "ok": True,
                "reason": "rotation dropped (snapshot-tier read path)"}

    def _bootstrap_rotation_if_needed(self) -> None:
        """One-shot migration of legacy single-file `catalog.duckdb` into the
        A/B rotation pair. Runs at most once per .refmatrix root."""
        import shutil
        if self.store is None:
            return
        a = self._replica_file("A")
        b = self._replica_file("B")
        if a.exists() and b.exists():
            # Already migrated. But pre-0.3.10 daemons didn't seed offset
            # files — if they're missing, set both to current log end so
            # the first delta-replay doesn't try to re-apply the whole log.
            try:
                if not self._slot_offset_path("A").exists() or \
                   not self._slot_offset_path("B").exists():
                    log_size = self.store.log_path.stat().st_size \
                        if self.store.log_path.exists() else 0
                    self._write_slot_offset("A", log_size)
                    self._write_slot_offset("B", log_size)
                    self._log(
                        f"rotation offsets seeded at log_offset={log_size} "
                        f"(0.3.10 upgrade)"
                    )
            except Exception as exc:
                self._log(f"offset seed failed: {exc!r}")
            return

        # Asymmetric repair: exactly one slot exists. Common cause: the
        # other slot's WAL got corrupted (a DuckDB SIGABRT-era artifact),
        # operator deleted it, and now we re-enter bootstrap. Without
        # this branch the legacy-copy path below would clobber the
        # surviving slot with a STALER pre-rotation snapshot. Instead:
        # copy the surviving slot into the missing one, preserve the
        # active marker that picked the survivor (or default to the
        # survivor itself), and skip the legacy seed entirely.
        if a.exists() ^ b.exists():
            survivor = "A" if a.exists() else "B"
            missing = "B" if survivor == "A" else "A"
            try:
                with self._store_lock:
                    self._repair_missing_slot_locked(survivor, missing)
            except Exception as exc:
                self._log(f"rotation slot repair failed: {exc!r}")
            return

        legacy = self.root / "catalog.duckdb"
        # The current Store opened catalog.duckdb. To bootstrap we close
        # it, copy the legacy file into both A and B, and reopen on A.
        try:
            with self._store_lock:
                self.store._connect().execute("CHECKPOINT")
                self.store.flush_fragments()
                self.store.close()
                if legacy.exists():
                    shutil.copy2(legacy, a)
                    shutil.copy2(legacy, b)
                else:
                    # Brand-new store with no legacy file. Just create an
                    # empty A; B will be seeded on first refresh.
                    a.touch()
                    b.touch()
                self._active_marker().write_text("A")
                self.store = Store(self.root, partition=self.partition)
                self.store.db_path = a
                self.store.init()
                self._active_slot = "A"
                # Seed both slots' offsets to current log position so the
                # first refresh sees no delta to replay (both slots are
                # already at the bootstrap snapshot point).
                try:
                    log_size = self.store.log_path.stat().st_size \
                        if self.store.log_path.exists() else 0
                except OSError:
                    log_size = 0
                self._write_slot_offset("A", log_size)
                self._write_slot_offset("B", log_size)
                self._log(
                    f"rotation bootstrapped: A={a.name} B={b.name} "
                    f"active=A log_offset={log_size}"
                )
        except Exception as exc:
            self._log(f"rotation bootstrap failed: {exc!r}")

    def _sync_watch_batch(self, groups: "dict[Path, list[str]]", *,
                          repair: bool = False) -> "tuple[list[dict], bool, bool]":
        """Sync one watch flush's paths, holding `_store_lock` for ONE chunk at a time.

        bug-500 (2026-12-02): the flush held the lock for its whole batch. On a copy of
        the 2 GB catalog two new docs held it 8.75 s (`upsert_entity` 53 ms a call), the
        live flush that stalled a `query` probe wrote for 60 s, and a batch of 190 paths
        is in the 30-day log. Every writer-lock waiter waited the batch out. The lock is
        released between chunks (`_FairLock` hands it to the first waiter on release), so
        a waiter waits at most one chunk's hold, as the ingest jobs' yield does. A chunk
        is one path, except `.py` paths, grouped (`_flush_chunks`).

        What a chunk keeps: `sync_files`' own transaction (it never spans a release), so
        the yield is only ever between transactions, the safe place its comment names.
        What the split costs: a GMD doc citing a doc synced in a later chunk of the same
        flush meets it as a pending `rel:` row, resolved when the target registers
        (`resolve_pending_refs`, bug-216 R10), not in a shared two-pass. A bold-label ref
        (`**Related:** ...`) or an ADR header ref between docs of DIFFERENT chunks has no
        pending row and is lost, as base already lost it when only the target was edited
        (bsd-fix498 S2, tracked as bug-508). One `sync.log` line per chunk; and a failing
        chunk raises with the earlier chunks committed (the whole batch used to roll back). Each chunk
        holds through `_daemon_bind`, bound to home (bug-586 R2: it bound nothing, so a chunk
        that took the lock in a session ingest's yield synced project files into the sessions
        partition); no binding is carried across the release (contrast
        `_partition_keeping_yield`).

        Returns `(reports, repaired, shut)`: each chunk's `sync_files` report, whether
        the pre-flush index repair ran, and whether shutdown ended the batch early."""
        from refmatrix.sync import sync_files
        reports: list[dict] = []
        repaired = False
        first = True
        for owner, owner_paths in groups.items():
            for chunk in _flush_chunks(owner_paths):
                if self._shutdown_event.is_set():
                    return reports, repaired, True
                with _daemon_bind(self):
                    if first and repair:
                        try:
                            self._st().repair_entity_links_index()
                            repaired = True
                        except Exception as rexc:
                            self._log(f"pre-flush repair failed: {rexc!r}")
                            self._fast_exit_if_invalidated(rexc, "pre-flush repair")
                    first = False
                    reports.append(sync_files(
                        self._st(), chunk,
                        project_root=owner,
                        semantic=self.watch_semantic,
                        cancel_check=self._shutdown_event.is_set,
                    ))
        return reports, repaired, False

    def _start_watcher(self) -> None:
        """Spawn a watchdog thread that debounces fs events and syncs the
        changed files through the daemon's Store. The flush callback grabs
        `_store_lock` so it never races synchronous request handlers."""
        import threading
        try:
            from watchdog.events import FileSystemEventHandler  # pyright: ignore[reportMissingImports]
            from watchdog.observers import Observer  # pyright: ignore[reportMissingImports]
        except ImportError as exc:
            self._log(f"watchdog not installed; watcher disabled: {exc}")
            return
        from refmatrix.watch import Debouncer, is_relevant, is_curator_relevant
        from refmatrix.sync import refusal_summary, sync_refusals

        self._watch_stop = threading.Event()
        def _enqueue_curator(paths: list[str]) -> int:
            """Spool curator-relevant paths: ONE new file per flush under
            `.refmatrix/curator.spool/` (task 3.7 #fam-refine-drain), `{ts, path,
            reason}` per line, written tmp → fsync → rename by
            `gmd_curator.write_spool`. It replaced appends to the shared
            `curator.queue`, whose drain destroyed entries it never read. Nothing
            is held in memory across a fast-exit. A failed write is logged with
            the count of paths it lost (C8); its `.tmp` is reaped by the next
            startup sweep."""
            from refmatrix import gmd_curator
            keep = [p for p in paths if is_curator_relevant(Path(p))]
            if not keep:
                return 0
            try:
                gmd_curator.write_spool(self.root, keep)
            except OSError as exc:
                self._log(f"curator spool write FAILED: {len(keep)} path(s) not queued "
                          f"for the gmd-curator: {exc!r}")
                return 0
            return len(keep)

        # Option A: pre-repair the entity_links secondary index when the
        # flush batch is big enough that an in-flight DELETE burst is
        # likely to trip index drift. Disabled by default now that DuckDB
        # 1.5.3 fixes the ART bug at root (PR #22591); re-enable by
        # setting RMX_PRE_REPAIR_THRESHOLD to a positive integer.
        # Threshold gates the cost (~1-3s under _store_lock per flush).
        pre_repair_threshold = int(
            os.environ.get("RMX_PRE_REPAIR_THRESHOLD", "0") or "0"
        )

        def _owning_root(p: Path) -> Path | None:
            """Return the watch_root that contains `p`, or None. Falls
            back to the first root for events from unexpected sources
            (shouldn't happen — observer only fires on scheduled paths)."""
            for r in self.watch_roots:
                try:
                    if p == r or p.is_relative_to(r):
                        return r
                except (ValueError, OSError):
                    continue
            return self.watch_roots[0] if self.watch_roots else None

        def _flush(paths: list[str]) -> None:
            # Skip entirely if shutdown was requested while debounce window
            # was open. Avoids grabbing _store_lock just to be cancelled.
            if self._shutdown_event.is_set():
                return
            # Group paths by the watch root that owns them so each batch
            # gets the right `project_root` for sync_files' relative-path
            # resolution + curator-queue logic.
            groups: dict[Path, list[str]] = {}
            for raw in paths:
                owner = _owning_root(Path(raw).resolve())
                if owner is None:
                    continue
                groups.setdefault(owner, []).append(raw)
            if not groups:
                return
            # The watcher and the socket request handlers never touch the shared
            # Store concurrently: `_sync_watch_batch` takes `_store_lock` per
            # chunk and releases it between chunks (bug-500).
            try:
                reports, repaired, shut = self._sync_watch_batch(
                    groups, repair=(pre_repair_threshold > 0
                                    and len(paths) >= pre_repair_threshold))
                tot = _sum_sync_reports(reports)
                total_added, total_updated = tot["added"], tot["updated"]
                total_purged = tot["purged"]
                total_vec_failed = tot["vector_delete_failed"]
                cancelled = tot["cancelled"] or shut
                if total_added or total_updated or total_purged:
                    # The snapshot tick wakes only on a request (the write ops and
                    # `flush_queue` make one; this flush never did). Every snapshot
                    # reader, `rmx_query` since bug-498 among them, would see the
                    # watcher's edits only after some unrelated write (bsd-fix498 S1).
                    self._request_snapshot()
                queued = _enqueue_curator(paths)
                tail = f" curator+{queued}" if queued else ""
                cancel_tail = " cancelled" if cancelled else ""
                repair_tail = " pre-repaired" if repaired else ""
                roots_tail = (
                    f" roots={len(groups)}" if len(self.watch_roots) > 1 else ""
                )
                flush_line = _watch_flush_line(
                    len(paths), total_added, total_updated, total_purged,
                    tail + cancel_tail + repair_tail + roots_tail,
                    total_vec_failed)
                # Paths refused per path (26.2 r2 #s2-1; a refused GMD file, task
                # 31.1 R2, through the one accessor) fail the flush loudly; the
                # rest of the batch is synced. The watcher has no queue: a refused
                # path is retried on its next fs event, and its unstamped mtime
                # (`#r2-sync-order`) makes every such flush refuse it again.
                refused = [e for r in reports for e in sync_refusals(r)]
                if refused:
                    msg = refusal_summary(refused)
                    # ONE line per flush, and it says the flush failed (task 31.1
                    # AC-4): the counts ride on the failure line rather than
                    # before it, so the newest `watch flush` line of a failed
                    # flush never reads as a success.
                    self._log(f"watch flush failed: {msg} [{flush_line}]")
                    self.record_sync_error("watch", msg)
                else:
                    self._log(flush_line)
                    if not cancelled:
                        # a clean flush clears the route's record (26.2 r1)
                        self.clear_sync_error("watch")
            except Exception as exc:
                self._log(f"watch flush failed: {exc!r}")
                # Recorded for `rmx daemon status` until a later flush succeeds
                # (26.2 r1, 2026-11-10): the log line alone reached no human.
                self.record_sync_error("watch", f"{type(exc).__name__}: {exc}")
                self._fast_exit_if_invalidated(exc, "watch flush")

        debouncer = Debouncer(self.watch_debounce_ms, _flush)

        class _Handler(FileSystemEventHandler):
            def _maybe(self_inner, raw_path: str) -> None:
                # Filtered against the watch root that OWNS the path (bug-216
                # R2, 2026-11-13): `is_relevant(p)` with no root never read
                # the spec, so its `!path` re-includes and the built-in
                # include of the rule docs could not reach this first filter
                # -- the hidden-dir rule dropped `.claude/PROJECT_PROFILE.md`
                # before `sync_files` ever saw it.
                p = Path(raw_path)
                if is_relevant(p, _owning_root(p.resolve())):
                    debouncer.add(str(p))

            def on_created(self_inner, event) -> None:
                if not event.is_directory:
                    self_inner._maybe(event.src_path)

            def on_modified(self_inner, event) -> None:
                if not event.is_directory:
                    self_inner._maybe(event.src_path)

            def on_deleted(self_inner, event) -> None:
                if not event.is_directory:
                    self_inner._maybe(event.src_path)

            def on_moved(self_inner, event) -> None:
                if event.is_directory:
                    return
                self_inner._maybe(event.src_path)
                self_inner._maybe(event.dest_path)

        observer = Observer()
        for r in self.watch_roots:
            observer.schedule(_Handler(), str(r), recursive=True)
        observer.start()
        debouncer.start()

        def _runner():
            stop = self._watch_stop
            assert stop is not None  # set before the watcher thread starts
            try:
                while not stop.is_set():
                    stop.wait(1.0)
            finally:
                debouncer.stop()
                observer.stop()
                observer.join(timeout=2.0)

        self._watch_thread = threading.Thread(
            target=_runner, name="rmxd-watcher", daemon=True,
        )
        self._watch_thread.start()
        roots_repr = (
            str(self.watch_roots[0])
            if len(self.watch_roots) == 1
            else "[" + ", ".join(str(r) for r in self.watch_roots) + "]"
        )
        self._log(
            f"watcher started roots={roots_repr} "
            f"debounce={self.watch_debounce_ms}ms"
        )

    def dispatch(self, op, args, deadline_s):
        """THE execution path of an op once its request is parsed (task 24.2 R1, d2; ADR 0008
        #dispatch): the line-JSON `_handle` and the verb host both call it, so the pool choice,
        the deadline drop (bug-116), the in-flight table, the heartbeat and the fast-exit check
        exist once. Returns the reply `{"ok": ..., "result" | "error": ...}` the socket sends.

        Called in process (the host), the wait for the op is bounded by `deadline_s`, as the
        socket client's read is: past it this raises `TimeoutError` and the op runs on (a
        write is never dropped). `_handle` passes no bound: its client owns the wait."""
        wait = (float(deadline_s) if isinstance(deadline_s, (int, float))
                and not isinstance(deadline_s, bool) and deadline_s > 0 else None)
        return self._dispatch(op, args or {}, deadline_s, self._cli_pool, self._bg_pool,
                              wait_s=wait, inproc=True)

    def _inflight_pop(self, token: int) -> None:
        with self._inflight_lock:
            self._inflight_ops.pop(token, None)

    def _dispatch(self, op, args: dict, deadline_s, cli_pool, bg_pool, *,
                  wait_s: "float | None", inproc: bool = False) -> dict:
        """`dispatch`'s body with the pools named (a test drives `_handle` with pools of its
        own). The ONE copy; nothing else routes an op. `inproc`: the caller is in this process,
        so the in-process-only ops (`INPROC_OPS`, whose args carry a callable no socket can)
        are reachable too."""
        handler = OPS.get(op)
        if handler is None and inproc:
            handler = INPROC_OPS.get(op)
        if handler is None:
            return {"ok": False, "error": f"unknown op: {op!r}"}
        if op == "ping":
            # Liveness is answered HERE, on the dispatcher thread, never from a work
            # pool (bug-115). `ping` takes no lock and reads one cached identity; queued
            # FIFO behind four multi-second reads it went unanswered, and the hub read a
            # busy daemon as wedged (2026-10-15 00:13:18 restart). A deadlock in the cli
            # pool is still caught: the heartbeat ticks only on cli-pool completions.
            return {"ok": True, "result": handler(self, args)}
        is_cli = op in CLI_OPS or op in INPROC_OPS
        target_pool = cli_pool if is_cli else bg_pool
        # The caller's patience (bug-116). A READ whose caller has stopped
        # waiting is never started: its answer has no reader, and running it
        # holds a cli worker the next caller needs. Writes are never dropped —
        # a client that timed out on a write has not withdrawn the write.
        expires = (time.monotonic() + float(deadline_s)
                   if is_cli and op not in CLI_WRITE_OPS
                   and isinstance(deadline_s, (int, float)) and deadline_s > 0
                   else None)
        run = handler
        if expires is not None:
            def run(d, a, _h=handler, _exp=expires, _op=op):
                late = time.monotonic() - _exp
                if late > 0:
                    self._note_expired_read(_op, late)
                    raise DeadlineExceeded(
                        f"deadline exceeded: {_op} waited past its caller's "
                        f"{float(deadline_s):g}s budget in the cli queue; not run")
                # bug-634: the op's writer waits read the caller's deadline from here.
                _OP_DEADLINE.expires = _exp
                try:
                    return _h(d, a)
                finally:
                    _OP_DEADLINE.expires = None
        try:
            with self._inflight_lock:
                self._inflight_seq += 1
                token = self._inflight_seq
                self._inflight_ops[token] = (op, time.time())
            popped_later = False
            try:
                fut = target_pool.submit(run, self, args)
                if is_cli:
                    # Any cli completion proves the pool is serving, so it beats
                    # (bug-115). The heartbeat's own no-op joins the BACK of the
                    # queue; with a queue deeper than the 60 s stale window that
                    # read a draining pool as a wedge.
                    fut.add_done_callback(self._heartbeat_touch)
                if wait_s is None:
                    result = fut.result()
                else:
                    # An in-process caller that stops waiting must not take the op out of
                    # the table while it still runs: its token goes when the op ENDS.
                    fut.add_done_callback(lambda _f, _t=token: self._inflight_pop(_t))
                    popped_later = True
                    import concurrent.futures as _cf
                    try:
                        result = fut.result(timeout=wait_s)
                    except _cf.TimeoutError:
                        raise _WaitExpired(f"timed out: {op} did not answer within "
                                           f"{wait_s:g}s in process") from None
            finally:
                # THIS call's token — popping by name cleared a
                # concurrent twin that was still running (bug-053).
                if not popped_later:
                    self._inflight_pop(token)
            return {"ok": True, "result": result}
        except _WaitExpired as exc:
            # The in-process caller's read timing out, as the socket's would: raised, never
            # a reply (the op runs on).
            raise TimeoutError(str(exc)) from None
        except DeadlineExceeded as exc:
            # Counted and logged (rate-limited) in `_note_expired_read`; not a
            # fault of the op, so it never reaches the invalidation check.
            return {"ok": False, "error": str(exc)}
        except Exception as exc:
            self._log(f"op {op} raised: {exc!r}")
            self._fast_exit_if_invalidated(exc, f"op {op}")
            return {"ok": False, "error": str(exc)}

    def _handle(self, conn: socket.socket, cli_pool, bg_pool) -> None:
        """Read one request, route it to the right pool, return the response.

        Runs on a dispatcher thread (disp_pool). Classifies the op via
        `CLI_OPS`; sends interactive ops to `cli_pool` and bulk/mutating
        ops to `bg_pool`. The dispatcher thread blocks on the future and
        writes the response, which is why `disp_pool` is sized larger
        than the sum of the two work pools."""
        try:
            # Poll in short slices instead of one 30 s block. A client that
            # connects and goes quiet — the hub's watchdog and queue ticks do
            # exactly this — used to pin a dispatcher thread for up to 30 s
            # against a 10 s drain budget, which is why `pool drain disp: timed
            # out` fired on EVERY shutdown, reproduced twice on 2026-09-16
            # (bug-041). The ceiling is unchanged; only the granularity is.
            conn.settimeout(_RECV_POLL_S)
            req_bytes = b""
            # The buffer lives OUT here, across slices. A request split by a
            # sender descheduled mid-`sendall` (the jetsam shape this machine
            # has on record) used to be destroyed by the slice timeout and
            # answered with `protocol error` — on the one path every op takes
            # (bug-047 / ch-bsd #b-3).
            acc = bytearray()
            deadline = time.monotonic() + 30.0
            while True:
                if self._shutdown_event.is_set():
                    if acc:
                        self._log(
                            f"dropped a partial request of {len(acc)} byte(s) "
                            f"at shutdown; the client will see no reply")
                    return              # let go of the socket; we are stopping
                try:
                    req_bytes = _recv_line(conn, timeout=_RECV_POLL_S, acc=acc)
                except (socket.timeout, TimeoutError):
                    req_bytes = b""     # partial bytes stay in `acc`
                if req_bytes or time.monotonic() >= deadline:
                    break
            if not req_bytes:
                if acc:
                    # Never silent: a request that arrived incomplete is a
                    # thing that HAPPENED, and the old code returned as if the
                    # client had simply never spoken.
                    self._log(
                        f"incomplete request abandoned after 30s: {len(acc)} "
                        f"byte(s) with no newline; no op ran")
                return
            req = json.loads(req_bytes.decode("utf-8"))
            resp = self._dispatch(req.get("op"), req.get("args") or {}, req.get("deadline_s"),
                                  cli_pool, bg_pool, wait_s=None)
        except Exception as exc:
            resp = {"ok": False, "error": f"protocol error: {exc!r}"}
        try:
            conn.sendall((json.dumps(resp) + "\n").encode("utf-8"))
        except OSError:
            pass


# ---------- the store runtime identity (task 24.1) --------------------------------


def identity_path(root: Path) -> Path:
    return Path(root) / IDENTITY_NAME


def _iso_ms(epoch: float) -> str:
    """UTC ISO-8601 with milliseconds, `2026-12-01T10:20:30.123Z`."""
    import datetime as _dt
    t = _dt.datetime.fromtimestamp(epoch, _dt.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def _verb_schema_hashes() -> tuple:
    """`(all_hash, {verb: hash})` from the registered verb host (ADR 0008 #engine-no-verbs,
    bug-478: the engine never imports `verbs`; the host, registered when `verbs` is imported,
    computes them once per process). Raises `LookupError` when no host is registered: the
    ping says so on the wire and the identity record carries nulls."""
    host = httpsock.registered_host()
    if host is None:
        raise LookupError(httpsock.NO_HOST_ERROR)
    return host.schema_hashes()


def build_identity(root: Path, started_epoch: "float | None" = None, *,
                   http_socket: "str | None" = None, http_socket_bytes: "int | None" = None,
                   http_error: "str | None" = None) -> dict:
    """The record R2 lists. `code_path` / `dev_tree` / `dev_reason` / `identity_error` are the
    ping's (one `_process_identity()` computation); the binary comes from the ONE resolver,
    `launchctl._rmx_path` (`$RMX_BIN`, else an rmx argv[0]), never a PATH lookup (R7, bug-028): a
    failure records `null` + `rmx_bin_error`, never a guess (d5)."""
    from refmatrix import __version__ as _v
    from refmatrix import discovery, launchctl
    started = time.time() if started_epoch is None else float(started_epoch)
    ident = _process_identity()
    try:
        rmx_bin: "str | None" = launchctl._rmx_path()
        bin_source: "str | None" = "RMX_BIN" if os.environ.get("RMX_BIN") else "argv0"
        bin_error: "str | None" = None
    except FileNotFoundError as e:
        rmx_bin, bin_source, bin_error = None, None, str(e)
    try:
        all_hash, per_verb = _verb_schema_hashes()
    except LookupError:
        all_hash, per_verb = None, {}
    store_root = os.path.abspath(root)
    return {
        "format": 1,
        "pid": os.getpid(),
        "started_at": _iso_ms(started),
        "started_epoch": started,
        "version": _v,
        "rmx_bin": rmx_bin,
        "rmx_bin_source": bin_source,
        "rmx_bin_error": bin_error,
        "code_path": ident["code_path"],
        "dev_tree": ident["dev_tree"],
        "dev_reason": ident.get("dev_reason"),
        "identity_error": ident.get("identity_error"),
        "python": sys.executable,
        "store_root": store_root,
        "project_root": os.path.dirname(store_root),
        "store_name": discovery.store_name(Path(root)),
        "socket": os.path.abspath(socket_path(root)),
        "verb_schema_hash": all_hash,
        "verb_hashes": per_verb,
        "verb_count": len(per_verb),
        # task 24.2 R3, R4: the HTTP socket, its byte length, or why there is none
        "http_socket": http_socket,
        "http_socket_bytes": http_socket_bytes,
        "http_error": http_error,
    }


def write_identity_file(root: Path, rec: dict) -> None:
    """R3: atomic and readable without refmatrix: `identity.json.tmp.<pid>` is written, fsynced
    (mode 0o600), then `os.replace`d over `identity.json`; plain UTF-8 JSON, one object. Raises
    `OSError` (naming the path) on failure; the tmp file is removed when it is a file."""
    final = identity_path(root)
    tmp = final.with_name(f"{IDENTITY_NAME}.tmp.{os.getpid()}")
    data = json.dumps(rec, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.fchmod(fd, 0o600)
            os.write(fd, data)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.replace(tmp, final)
    except OSError:
        try:
            if tmp.is_file():
                tmp.unlink()
        except OSError:
            pass            # the original error below is the one reported
        raise


def _identity_failed(d: "Daemon", what: str, path, exc: BaseException) -> None:
    """R3: a failed identity write is ONE line naming the path and the errno, in `rmxd.log`
    and on the daemon's stderr log; the daemon keeps serving (the record is for clients, the
    line-JSON socket does not depend on it). No silent failure on a memory path."""
    errno_ = getattr(exc, "errno", None)
    line = (f"identity {what} FAILED: {path} (errno {errno_}"
            f"{' ' + os.strerror(errno_) if errno_ else ''}): {exc!r}")
    line = " ".join(line.split())
    d._log(line)
    try:
        sys.stderr.write(f"{line}\n")
        sys.stderr.flush()
    except (OSError, ValueError):
        pass    # stderr closed: the rmxd.log line above is the record


def write_identity(d: "Daemon") -> None:
    """R2: record this daemon's identity at `serve_forever`, right after the socket binds, and
    remember what was written for the stop rewrite. A failure is logged and serving goes on."""
    path = identity_path(d.root)
    try:
        rec = build_identity(d.root, getattr(d, "_started_epoch", None),
                             http_socket=getattr(d, "_http_socket", None),
                             http_socket_bytes=getattr(d, "_http_socket_bytes", None),
                             http_error=getattr(d, "_http_error", None))
        write_identity_file(d.root, rec)
    except Exception as exc:  # noqa: BLE001 -- logged by name and errno; serving goes on
        _identity_failed(d, "write", getattr(exc, "filename", None) or path, exc)
        return
    d._identity_record = rec


def write_identity_stopped(d: "Daemon") -> None:
    """R4: rewrite the record with `stopped_at` / `stopped_epoch`, the same pid and every other
    field as written. Only when this daemon's own record is the file on disk (a successor that
    already replaced it is not overwritten); nothing when the start write failed."""
    rec = getattr(d, "_identity_record", None)
    if rec is None:
        return
    path = identity_path(d.root)
    try:
        try:
            on_disk = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            on_disk = None
        if on_disk is not None and on_disk.get("pid") != rec["pid"]:
            d._log(f"identity stop rewrite skipped: {path} now belongs to pid "
                   f"{on_disk.get('pid')}")
            return
        now = time.time()
        write_identity_file(d.root, {**rec, "stopped_at": _iso_ms(now), "stopped_epoch": now})
    except Exception as exc:  # noqa: BLE001 -- logged by name and errno
        _identity_failed(d, "stop rewrite", getattr(exc, "filename", None) or path, exc)


# ---------- op handlers -----------------------------------------------------


def _op_ping(d: Daemon, args: dict) -> dict:
    # `version` is the code the daemon PROCESS actually imported, which is the
    # only authority on whether a restart took: the CLI binary and the daemon
    # are separate processes, and a stale daemon serves old ops while `rmx
    # --version` reports the new install. `rmx daemon restart --relaunch`
    # polls this until it changes.
    from refmatrix import __version__ as _v
    # `code_path` / `dev_tree`: which tree THIS process imported. A daemon
    # whose venv points at a dev checkout ran uncommitted code all day on
    # 2026-09-14 while every status surface said "deployed". Computed once
    # at import (identity cannot change within a process) so the health
    # probe never globs site-packages and never fails because of it.
    ident = _process_identity()
    out = {
        "pid": os.getpid(),
        "root": str(d.root),
        "backend": d.store._backend.kind if d.store else None,
        "version": _v,
        "code_path": ident["code_path"],
        "dev_tree": ident["dev_tree"],
        # WHY it is a dev tree, so `_verify_relaunch` / `daemon status` name
        # the daemon's own reason (ch-bsd plan-4 r6 #m-2; task 4.6 R6-4).
        "dev_reason": ident.get("dev_reason"),
    }
    # The fallback identity is a GUESS; say so on the wire so every consumer
    # (hub rows, relaunch guard, daemon status) renders it as unverified
    # (bsd-plan1-r4 #b-1: the readers existed, the producer dropped it).
    if ident.get("identity_error"):
        out["identity_error"] = ident["identity_error"]
    # task 24.1 R6: the hash of this process's verb registry, so a client compares verbs
    # without reading identity.json. Never takes the ping down; a failure is on the wire.
    try:
        out["verb_schema_hash"] = _verb_schema_hashes()[0]
    except Exception as e:  # noqa: BLE001 -- liveness probe; the reason is the reply
        out["verb_schema_error"] = f"{type(e).__name__}: {e}"
    # The recorded sync errors per route, until each route's next clean flush
    # clears it (26.2 r1 + r2 #b2-1): `rmx daemon status` renders them from
    # here. Read with getattr: ping is the liveness probe and must answer for
    # any daemon-shaped object (the identity fields above follow the same
    # never-fail rule).
    errs = getattr(d, "sync_errors", None)
    if callable(errs):
        recorded = errs()
        if recorded:
            out["sync_errors"] = recorded
    return out


_PROCESS_IDENTITY: "dict | None" = None


def _process_identity() -> dict:
    global _PROCESS_IDENTITY
    if _PROCESS_IDENTITY is None:
        try:
            from refmatrix import upgrade as _up
            ident = _up.runtime_identity()
            _PROCESS_IDENTITY = {"code_path": str(ident["import_path"]),
                                 "dev_tree": bool(ident["dev_tree"]),
                                 "dev_reason": ident.get("dev_reason")}
        except Exception as e:  # noqa: BLE001 — never take the ping down
            import refmatrix
            _PROCESS_IDENTITY = {"code_path": str(getattr(refmatrix, "__file__", "?")),
                                 "dev_tree": False, "identity_error": str(e)}
    return _PROCESS_IDENTITY


def _op_enqueue(d: Daemon, args: dict) -> dict:
    """Append `paths` to the dirty queue: only those the store owns (`sync.enqueue_owned`,
    bug-677, the check the `rmx_sync` verb's `enqueue` shares); the rest are refused, recorded
    and named in `refused`."""
    from refmatrix import sync as syncmod
    paths = args.get("paths") or []
    if not paths:
        return {"enqueued": 0}
    return syncmod.enqueue_owned(d.root, [str(p) for p in paths])


def _op_flush_queue(d: Daemon, args: dict) -> dict:
    from refmatrix import sync as syncmod
    proot = Path(args.get("project_root") or Path.cwd()).resolve()
    semantic = bool(args.get("semantic"))
    with _daemon_bind(d):
        report = syncmod.flush_queue(
            d._st(), project_root=proot, semantic=semantic,
            cancel_check=d._shutdown_event.is_set,
        )
    d._request_snapshot()
    # Refused paths fail the op AFTER the batch committed: the healthy paths
    # are synced, and the reply is ok:false naming every refused one, which
    # the CLI prints as `Error: daemon <op> failed: ...` (26.2 r2 #s2-1).
    syncmod.raise_if_refused(report)
    return report


def _op_flush_queue_async(d: Daemon, args: dict) -> dict:
    """Fire-and-forget flush: ACK immediately, run the flush on a
    background thread. Coalesces — if a flush is already pending, this
    becomes a no-op so a burst of Edit hooks doesn't spawn N threads."""
    import threading
    from refmatrix import sync as syncmod
    proot = Path(args.get("project_root") or Path.cwd()).resolve()
    semantic = bool(args.get("semantic"))

    with d._async_lock:
        if d._async_flush_pending:
            return {"queued": False, "reason": "flush already pending",
                    "sync_errors": d.sync_errors()}
        d._async_flush_pending = True

    # What has failed so far goes back on THIS ack (26.2 r2 #b2-1): the hook
    # that ran the previous flush had no way to hear about it, the one running
    # now does. Read before the new flush starts, so it is the PREVIOUS outcome.
    recorded = d.sync_errors()

    def _runner():
        try:
            with _daemon_bind(d):
                report = syncmod.flush_queue(
                    d._st(), project_root=proot, semantic=semantic,
                    cancel_check=d._shutdown_event.is_set,
                )
            d._request_snapshot()
            # Refused paths are back on the queue (`flush_queue`); the flush
            # FAILED for them and says so (26.2 r2 #b2-1, #s2-1).
            refused = syncmod.sync_refusals(report)  # a refused GMD file too (31.1 R2)
            if refused:
                msg = syncmod.refusal_summary(refused)
                d._log(f"async flush failed: {msg}")
                d.record_sync_error("async-flush", msg)
            elif not report.get("cancelled"):
                d.clear_sync_error("async-flush")
        except Exception as exc:
            # Was log-only: the hook that queued this flush had already been
            # told "flush queued" and exited 0 (ch-bsd r2 #b2-1).
            d._log(f"async flush failed: {exc!r}")
            d.record_sync_error("async-flush", f"{type(exc).__name__}: {exc}")
        finally:
            with d._async_lock:
                d._async_flush_pending = False

    t = threading.Thread(target=_runner, name="rmxd-async-flush", daemon=True)
    t.start()
    return {"queued": True, "sync_errors": recorded}


def _refuse_filesystem_ingest(d: Daemon, op: str) -> None:
    """Refuse ops that would track filesystem paths into a memory-only
    store. Raising here surfaces as `{"ok": False, "error": ...}` at the
    dispatch layer, so the caller fails loudly instead of silently filling
    the global store with code/doc rows."""
    if d.memory_only:
        raise RuntimeError(
            f"{op} refused: {d.root} is the memory-only global store and "
            "does not track filesystem paths. Ingest into a project store, "
            "or use `rmx ingest-gmd --as-memory` for memory rows."
        )


def _partition_keeping_yield(d: Daemon, sleep_s: float, between=None):
    """A cooperative ingest's lock hand-off that keeps ITS partition binding.

    Both cooperative ingests (`_op_ingest_path`, the ingest-gmd job) bind the
    ONE shared writer Store's partition and used to keep it bound across the
    yield, which releases `_store_lock`. Job A yields; job B takes the lock,
    binds its own partition and yields while still bound; A reacquires and
    writes — rows AND derive stamps — into B's partition (bug-098: a forced
    reingest of this repo wrote project rows and its `ingest`/`semantic` stamps
    into `sessions-refmatrix` while the hook's session-card job ran). The
    binding is state of the LOCK HOLDER: record it before releasing, put it
    back after reacquiring.

    bug-586 R3 (2026-12-06): it also hands the lock over bound to HOME. bug-098's
    fix released the lock with the job's binding still installed, so any hold
    that took the lock in the window and bound nothing (`sync_files`, `sync_since`,
    the watcher; 2,651 code + 211 `tracked_files` project rows in refmatrix's
    `sessions-refmatrix`) wrote into the job's partition. Now: save the holder's
    binding, install home, release; `between` runs with the lock free and home
    bound; reacquire, reinstall the holder's. While `_store_lock` is free the
    writer is bound to home. The binding moves only through `Store.binding()` /
    `rebind()` / `home_binding()`, so its name, id and vector store move together.

    0930-B2 (L525, 2026-12-06): that claim holds because no writer swap happens in the
    window. Every user of this yield runs inside `_cooperative_ingest`, and every op that
    replaces the writer Store (`replica_merge`, its real and dry-run paths) is refused while
    one is in flight (`_writer_swap_refusal`). Before that, a merge in the window reopened a
    NEW writer: the yield bound it to the job's partition and the job's `_daemon_bind`
    unbound only the old Store, so the new writer stayed bound to `sessions-<p>` (bsd-0930
    #s2) and the job kept writing through the closed one (#m1). A writer that is not the
    Store this yield released is that broken invariant, and it fails loudly here instead of
    being rebound."""
    def _yield() -> None:
        st = d._st()
        held = st.binding()
        st.rebind(st.home_binding())
        d._store_lock.release()
        try:
            time.sleep(sleep_s)
            if between is not None:
                between()
        finally:
            d._store_lock.acquire()
            if d._st() is not st:
                raise RuntimeError(
                    "the writer Store was replaced during a cooperative ingest's yield: a "
                    "writer swap bypassed `_writer_swap_refusal` (0930-B2); the ingest stops "
                    "rather than write through a closed Store")
            st.rebind(held)
    return _yield


@contextlib.contextmanager
def _cooperative_ingest(d: Daemon, label: str, what: str):
    """Mark a cooperative ingest in flight for the length of its hold (0930-B2, L525).

    Every hold that yields through `_partition_keeping_yield` runs inside this, so
    `_writer_swap_refusal` sees the ingest whether or not it registered a job: the GMD body
    and the detached `ingest_path` do (`label` is their job id), the synchronous
    `ingest_path` op (`rmx ingest`, `tldr-warm`) does not (`label` is its log tag). The
    guard in `tests/test_ingest_partition_yield_race.py` fails a yield user outside it."""
    with d._ingest_jobs_lock:
        d._coop_ingests[label] = what
    try:
        yield
    finally:
        with d._ingest_jobs_lock:
            d._coop_ingests.pop(label, None)


# The writer-swap refusal's lines, one class per busy state (bug-619; PATTERN
# hint-route-not-followed `#class-fix-per-function`): `_writer_swap_refusal` prints only through
# this table, and `tests/test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works`
# plants each class on a real daemon and follows its line's route.
SWAP_REFUSAL_LINES = {
    "ingest-job": "ingest job {label} is running; retry when it ends (`rmx ingest-status {label}`)",
    "cooperative-ingest": "{what} ({label}) is running; retry when it ends",
}


def _writer_swap_refusal(d: Daemon, op: str) -> "str | None":
    """The refusal of an op that replaces the writer Store, or None when it may run (0930-B2,
    L525, 2026-12-06).

    A cooperative ingest holds the writer Store it resolved and releases `_store_lock` at
    every yield. An op that closed the writer and reopened a new one in that window
    (`replica_merge`, the only one among `OPS`: red-0930's census) left the job writing
    through the closed Store and the new writer bound to the job's partition. So such an op
    is refused while an ingest job is running or a cooperative ingest is in flight, naming
    each, and the refusal is decided before the op takes the lock: it is never queued behind
    a parked job (A1 (5)). Lock order is `_store_lock` before `_ingest_jobs_lock`, never the
    reverse, so an op may call this again inside its hold."""
    with d._ingest_jobs_lock:
        busy = {jid: SWAP_REFUSAL_LINES["ingest-job"].format(label=jid)
                for jid, js in d._ingest_jobs.items() if js["status"] == "running"}
        for label, what in d._coop_ingests.items():
            busy.setdefault(label, SWAP_REFUSAL_LINES["cooperative-ingest"].format(
                label=label, what=what))
    if not busy:
        return None
    return (f"{op} refused: it replaces the writer Store, which a cooperative ingest holds "
            f"across its yields; " + "; ".join(busy[k] for k in sorted(busy)))


@contextlib.contextmanager
def _daemon_bind(d: Daemon, partition: "str | None" = None, *,
                 wait_s: "float | None" = None):
    """THE way daemon code holds the writer (bug-586 R2, 2026-12-06): take `_store_lock`,
    resolve the writer INSIDE the hold, bind `partition` or the Store's home, yield the
    Store; on exit unbind, then release.

    Every `_store_lock` hold in daemon.py goes through here, the catalog-wide ones included
    (binding home costs them nothing, L522 q4); the exempt sites are store open/swap/close
    and the hand-offs to code that binds for itself, listed in the guard
    (`tests/test_ingest_partition_yield_race.py`, T3). Before this an op could hold the lock
    and bind nothing, so it wrote into whatever partition the last holder left bound: the
    bug-098 class, fixed site by site six times (r9 #b-1, r10 #s-1, bug-098, bug-105,
    bsd-bug105-hotfix-r4 #b4-1, bsd-fix499 #s1) before this class fix.

    `wait_s` bounds the wait (None = as long as it takes); a bounded wait that expires
    raises `LookupError`, the caller being a non-blocking read that says "unavailable"
    rather than queueing. A named partition that does not exist is created, as
    `with_partition` always has (L522 q3; refusing it is 23.1's `create=False`). This is
    23.1 R1's `daemon_bind` without `create=False` and the handle (L522 q2)."""
    lock = d._store_lock
    if wait_s is None:
        cm = lock
    elif lock.acquire(timeout=max(0.0, float(wait_s))):
        cm = _Acquired(lock)
    else:
        raise WriterBusy(f"the writer is busy past {max(0.0, float(wait_s)):.3g}s; "
                         f"this call does not wait longer")
    with cm:
        st = d._st()
        with st.with_partition(partition or st.home_partition):
            yield st


class _Acquired:
    """Releases a lock `_daemon_bind` already acquired with a timeout, on exit."""

    def __init__(self, lock) -> None:
        self._lock = lock

    def __enter__(self):
        return self._lock

    def __exit__(self, *exc) -> None:
        self._lock.release()


def _bounded_read(d: Daemon, partition: "str | None", fn, *, op: str):
    """THE way a cli-pool READ reaches the writer (bug-634, 2026-12-08): `fn(store)` on the
    writer when its lock comes free within `_read_writer_wait_s()`, else on the read snapshot
    (a private snapshot-file Store, never the writer, `_read_with_fallback(writer=False)`).
    Returns `(result, busy)`: `busy` is None from the writer, else the sentence the op puts on
    its reply so a caller can tell a lagging answer from a whole one. When the snapshot cannot
    answer either (none is open, or it lacks `partition`), raises `WriterBusy`, which the
    dispatcher answers as `ok: false`.

    Why: `stats` and `partition_list` took the writer with no bound. Behind a long write they
    kept their cli worker, and the dispatcher thread waiting on it, after the caller had gone;
    on 2026-12-08 the hub's `stats` calls filled the dispatcher pool and the watchdog killed
    the live dev daemon. bug-626 moved `memory_recall` to the snapshot path for the same
    reason. `fn` runs on whichever store answers, so it must read only through the store it is
    given."""
    wait = _read_writer_wait_s()
    entered = False
    try:
        with _daemon_bind(d, partition, wait_s=wait) as st:
            entered = True
            return fn(st), None
    except WriterBusy:
        if entered:
            raise
    busy = (f"the writer was busy past {wait:.3g}s; {op} answered from the read snapshot, "
            f"which lags the writer")
    try:
        return _read_with_fallback(d, partition, fn, private=True, writer=False), busy
    except LookupError as exc:
        raise WriterBusy(f"the writer is busy past {wait:.3g}s and the read snapshot cannot "
                         f"answer {op}: {exc}") from None


class _BoundedLock:
    """`lock`, acquired with at most `_read_writer_wait_s()` of waiting, read when it is taken
    (bug-634): for a read that hands the writer lock to code that takes it itself, after work
    of its own (`recall.ann_search` reranks after it). Past the bound, `WriterBusy`; the caller
    reads `entered` to tell that from a `WriterBusy` raised after the lock was taken."""

    def __init__(self, lock) -> None:
        self._lock = lock
        self.entered = False        # the lock was taken: a later WriterBusy is not this wait's
        self.waited = 0.0           # the bound the last acquire waited

    def __enter__(self):
        self.waited = _read_writer_wait_s()
        if not self._lock.acquire(timeout=self.waited):
            raise WriterBusy(f"the writer is busy past {self.waited:.3g}s; this read does "
                             f"not wait longer")
        self.entered = True
        return self._lock

    def __exit__(self, *exc) -> None:
        self._lock.release()


def _op_sync_files(d: Daemon, args: dict) -> dict:
    from refmatrix import sync as syncmod
    _refuse_filesystem_ingest(d, "sync")
    proot = Path(args.get("project_root") or Path.cwd()).resolve()
    files = args.get("files") or []
    semantic = bool(args.get("semantic"))
    with _daemon_bind(d):
        report = syncmod.sync_files(
            d._st(), [str(p) for p in files],
            project_root=proot, semantic=semantic,
            cancel_check=d._shutdown_event.is_set,
        )
    d._request_snapshot()
    # Refused paths fail the op AFTER the batch committed: the healthy paths
    # are synced, and the reply is ok:false naming every refused one, which
    # the CLI prints as `Error: daemon <op> failed: ...` (26.2 r2 #s2-1).
    syncmod.raise_if_refused(report)
    return report


def _op_ingest_path(d: Daemon, args: dict, *, ingest_job: "str | None" = None) -> dict:
    """Run a full ingest against the daemon-owned store. CLI routes here
    when the daemon is up so the catalog write lock stays single-owner.

    Cooperative: instead of holding `_store_lock` for the whole ingest, the
    dominant inner loops flush fragments and yield the lock every N units, so
    a big `tldr-warm` doesn't stall latency-sensitive writes (memory hooks)
    for minutes. Same machinery as `_run_ingest_gmd_body`.

    `ingest_job`: the registered job id when `ingest_path_start` runs this detached; the
    synchronous op registers none, and `_cooperative_ingest` names it by its log tag."""
    from refmatrix.ingest import ingest_path
    _refuse_filesystem_ingest(d, "ingest")
    path = Path(args["path"]).resolve()
    source = args.get("source") or "auto"
    semantic = bool(args.get("semantic"))
    yield_every = int(
        os.environ.get("RMX_INGEST_YIELD_EVERY_UNITS", "200") or "200"
    )
    yield_sleep_s = float(
        os.environ.get("RMX_INGEST_YIELD_SLEEP_S", "0.005") or "0.005"
    )

    _yield = _partition_keeping_yield(d, yield_sleep_s, d._request_snapshot)

    # Emit `ingest-progress` per pass so the blocking CLI ingest isn't a black
    # box — the CLI tails these lines live (see `_stream_ingest_progress`).
    job_id = f"ingest-{int(time.monotonic() * 1000) % 1_000_000}"
    t0 = time.monotonic()

    def _progress(phase: str, done: int = 0, total: int = 0) -> None:
        elapsed = time.monotonic() - t0
        detail = f"{done}/{total} " if total else ""
        d._log(f"ingest-progress {phase} {detail}job={job_id} "
               f"elapsed={elapsed:.0f}s {path}")

    # The named partition, else home (bug-586 R2): with no `partition` this ran in whatever
    # binding the last holder left, and its own yields then kept that binding for the run.
    # In flight for `_writer_swap_refusal` (0930-B2): its yields release the lock.
    with _cooperative_ingest(d, ingest_job or job_id, f"the ingest of {path}"), \
            _daemon_bind(d, args.get("partition")):
        # The GMD pass's failure count rides back in the result (ch-bsd r1 #s2, ruling
        # L112): its stderr line lands in daemon.stderr.log, which the caller never reads.
        gmd_failed0 = getattr(d._st(), "gmd_pass_failures", 0)
        # The rows the markdown GMD pass removed (task 31.1 R6) ride back the same way;
        # the list is THIS op's (reset under the lock), so it never grows across ops.
        d._st().gmd_anchors_removed = []
        d._st().gmd_memory_ownership_refused = []
        # The files the GMD pass's guard skipped, and how many it was given (task 31.1 R2):
        # THIS op's, reset under the lock like the lists above.
        d._st().gmd_files_skipped = []
        d._st().gmd_files_covered = 0
        d._st().gmd_reports = []  # the pass's report() text, THIS op's (bsd-350 B1)
        n = ingest_path(
            d._st(), path, source=source, semantic=semantic,
            yield_lock=_yield, yield_every=yield_every,
            progress_cb=_progress,
        )
    d._request_snapshot()
    gmd_failed = getattr(d._st(), "gmd_pass_failures", 0) - gmd_failed0
    removed = list(getattr(d._st(), "gmd_anchors_removed", []))
    out = {"entities": n, "path": str(path), "gmd_pass_failed": gmd_failed,
           "anchors_removed": len(removed), "anchors_removed_names": removed,
           # GMD docs refused per path (L322): the CLI turns them into its
           # `Error:` line and exit 1 (L325 (3) G1)
           "memory_ownership_errors":
               list(getattr(d._st(), "gmd_memory_ownership_refused", [])),
           # Files the GMD pass skipped per file (task 31.1 R2, bug-258): `[path, error]`
           # each; `gmd_pass_failure_message` turns them into the CLI's `Error:` line and the
           # `ingest_path_start` job's top-level `error`.
           "gmd_files_skipped": list(getattr(d._st(), "gmd_files_skipped", [])),
           "gmd_files_covered": int(getattr(d._st(), "gmd_files_covered", 0)),
           # every counter in report()'s words; `cli._say_gmd_report` prints it (bsd-350 B1)
           "gmd_report": "\n".join(getattr(d._st(), "gmd_reports", []))}
    if gmd_failed:
        out["gmd_pass_error"] = getattr(d._st(), "gmd_pass_last_error", None)
    return out


def _register_ingest_job(d: Daemon, *, files_total: int, args: dict) -> str:
    """Reserve the ingest slot or raise if another job is already running.

    Single-active-ingest guard: two ingests against the same daemon would
    fight over `_store_lock` AND interleave their two-pass parse/resolve
    state. Forbid it. Caller proceeds with the returned `job_id` and
    must eventually flip `status` to `done` or `error`.
    """
    job_id = uuid.uuid4().hex[:12]
    with d._ingest_jobs_lock:
        for jid, js in d._ingest_jobs.items():
            if js["status"] == "running":
                raise RuntimeError(
                    f"ingest already active: job {jid} "
                    f"({js['files_done']}/{js['files_total']} files)"
                )
        d._ingest_jobs[job_id] = {
            "id": job_id,
            "status": "running",
            "started_at": time.time(),
            "ended_at": None,
            "files_total": files_total,
            "files_done": 0,
            "current_file": None,
            "events": deque(maxlen=2000),
            "next_seq": 1,
            "result": None,
            "error": None,
            "args": {
                k: args.get(k) for k in
                ("targets", "verbose", "as_memory", "memory_mtype", "partition")
            },
        }
    return job_id


def _run_ingest_gmd_body(d: Daemon, job_id: str, files: list, args: dict, *,
                         skipped: "list | None" = None,
                         ignored: "list | None" = None) -> dict:
    """Execute one ingest against the daemon's Store. Mutates the job
    record in `d._ingest_jobs` as it goes — `files_done`, `current_file`,
    and an `events` deque every status query can stream from.

    Yields `_store_lock` between files (best-effort with stdlib Lock, FIFO
    with `_FairLock`) so cli-pool reads interleave. Triggers a snapshot
    every `RMX_INGEST_SNAPSHOT_EVERY` yields so readers see partial
    progress instead of an end-of-ingest cliff.
    """
    from refmatrix.ingest import gmd_doc_yield_every
    from refmatrix.ingest_gmd import ingest_gmd_paths
    job = d._ingest_jobs[job_id]
    yield_every = gmd_doc_yield_every()
    # Default sleep raised from 1ms to 5ms — paired with `_FairLock`,
    # 5ms gives the OS scheduler plenty of margin to wake a waiter
    # without measurably hurting ingest throughput on the bg side.
    yield_sleep_s = float(
        os.environ.get("RMX_INGEST_YIELD_SLEEP_S", "0.005") or "0.005"
    )
    # Mid-ingest snapshot cadence in yield-count units. 0 disables.
    # Default 1: request a snapshot on every yield. `_request_snapshot()`
    # is cheap (sets a flag + signals an Event); the actual file copy
    # runs on the snapshot-tick thread and is debounced by
    # `RMX_SNAPSHOT_DEBOUNCE_MS`. So one-per-yield doesn't fan out into
    # one-per-yield file copies — it just keeps the snapshot ticker
    # warm so the snapshot file is always reasonably fresh.
    snapshot_every = int(
        os.environ.get("RMX_INGEST_SNAPSHOT_EVERY", "1") or "1"
    )
    partition = args.get("partition") or d._st().home_partition
    log_every = max(1, yield_every)
    t0 = time.monotonic()
    yield_counter = [0]
    # Counted per phase under its own name: `skipped` is the memory walk's excluded
    # paths, the parameter this function returns to its caller (bug-733: 33.2 D7's
    # `skipped = {}` shadowed it, so every op result said `skipped: 0`).
    unchanged_skips: "dict[str, int]" = {}

    def _progress(phase: str, i: int, n: int, p: Path) -> None:
        with d._ingest_jobs_lock:
            job["files_done"] = i
            job["files_total"] = n
            job["current_file"] = str(p)
            job["events"].append({
                "seq": job["next_seq"],
                "phase": phase, "i": i, "n": n,
                "path": str(p), "ts": time.time(),
            })
            job["next_seq"] += 1
        if phase.endswith("-skip"):
            # Task 33.2 D7 (bug-518): an unchanged file is counted, and the run says one skip
            # summary line after it (a re-ingest of N unchanged docs wrote ~2N lines)
            unchanged_skips[phase] = unchanged_skips.get(phase, 0) + 1
            return
        if i == 1 or i == n or i % log_every == 0:
            elapsed = time.monotonic() - t0
            eta = (elapsed / max(i, 1)) * max(n - i, 0)
            d._log(
                f"ingest-progress {phase} {i}/{n} job={job_id} "
                f"elapsed={elapsed:.0f}s eta={eta:.0f}s {p}"
            )

    def _between() -> None:
        yield_counter[0] += 1
        if snapshot_every > 0 and yield_counter[0] % snapshot_every == 0:
            d._request_snapshot()

    _yield = _partition_keeping_yield(d, yield_sleep_s, _between)

    try:
        # In flight for `_writer_swap_refusal` (0930-B2): its yields release the lock.
        with _cooperative_ingest(d, job_id, f"ingest job {job_id}"), \
                _daemon_bind(d, partition):
            stats = ingest_gmd_paths(
                d._st(), files, verbose=bool(args.get("verbose")),
                yield_lock=_yield, yield_every=yield_every,
                as_memory=bool(args.get("as_memory")),
                memory_mtype_default=args.get("memory_mtype") or "curated",
                progress_cb=_progress,
                # the marker lookup stops at the bridge's targets (26.2 r1 #m-3), or at the
                # memdirs the caller found for them (`marker_roots`, task 26.5 AC-7, bug-213:
                # a file or subdir target is judged against its memdir, never itself)
                marker_roots=[Path(p).resolve() for p in (args.get("marker_roots")
                                                          or args.get("targets") or [])],
            )
    except Exception as exc:
        with d._ingest_jobs_lock:
            job["status"] = "error"
            job["error"] = repr(exc)
            job["ended_at"] = time.time()
        d._request_snapshot()
        raise
    d._request_snapshot()
    # An as-memory ingest IMPLIES memory vectors (bug-065). Here, at the one
    # completion point BOTH the synchronous op and the detached job pass
    # through — so `rmx save-state`, `rmx memory sync-disk`, the SessionStart
    # `--detach` catch-up hook and a by-hand run all get it, instead of the
    # one caller the first fix covered. Rows written without vectors are
    # durable and invisible to recall, which is the only way the next session
    # reaches them.
    if unchanged_skips:
        d._log(f"ingest-progress skip summary: {max(unchanged_skips.values())} unchanged file(s) "
               f"skipped ({', '.join(f'{k} {v}' for k, v in sorted(unchanged_skips.items()))}) "
               f"job={job_id}")
    emb = None
    report = stats.report()
    if args.get("as_memory"):
        from refmatrix.ingest_gmd import (drain_memory_vectors,
                                          render_memory_embed_line)
        emb = drain_memory_vectors(lambda a: _op_embed(d, a),
                                   partition=partition)
        line = render_memory_embed_line(emb)
        if line:
            d._log(f"ingest-gmd job={job_id} {line}")
            report = f"{report}\n{line}"
    # 19.4 R2 (task 26.6, 2026-11-09): the bridge regenerates `MEMORY.md` for
    # the STORE's memory root, marker-gated, after its last memory write — the
    # one point the synchronous op and the detached SessionStart job share, and
    # before the job reads `done`, so a caller that waited for `done` reads the
    # new index. The organised render reads the memdir's files, not the store.
    index = None
    if args.get("as_memory"):
        from refmatrix.ingest_gmd import (regenerate_memory_index_reported,
                                          render_memory_index_line)
        index = regenerate_memory_index_reported(
            d.root, files, memory_only=d.memory_only,
            read_graph=lambda: _bridge_index_graph(d, partition))
        line = render_memory_index_line(index)
        if line:
            d._log(f"ingest-gmd job={job_id} {line}")
            report = f"{report}\n{line}"
    # What the doc walk excluded by the ignore rules (bug-216 R2), counted and
    # named for the caller -- the daemon's stderr log reaches no one.
    from refmatrix.ingest_gmd import render_ignored_line
    ign_line = render_ignored_line(ignored or [])
    if ign_line:
        report = f"{report}\n{ign_line}"
    result = {
        "files": len(files), "report": report,
        "ignored": len(ignored or []),
        "docs": stats.docs, "nodes": stats.nodes,
        "rels": stats.rels, "mentions": stats.mentions,
        "unresolved": len(stats.unresolved),
        "stats": stats.as_dict(),
        # Structured, not scraped from the report (ch-bsd plan-5 #m-7).
        "embed": emb,
        "index": index,
        "job_id": job_id,
        # What the memory walk did NOT take, returned to the caller rather
        # than printed to this daemon's stderr log (ch-bsd 26.1 #s-3).
        **_skip_fields(skipped),
    }
    with d._ingest_jobs_lock:
        job["status"] = "done"
        job["result"] = result
        job["ended_at"] = time.time()
    return result


def _skip_fields(skipped: "list | None") -> dict:
    """`{"skipped": N, "skipped_paths": [...]}` for an op result: every path
    the memory walk excluded, counted and named for the CALLER to print
    (ch-bsd 26.1 #s-3, 2026-11-09; CLAUDE.md #no-silent-failures)."""
    names = [str(p) for p in (skipped or [])]
    return {"skipped": len(names), "skipped_paths": names}


def _op_ingest_gmd(d: Daemon, args: dict) -> dict:
    """Synchronous GMD ingest against the daemon-owned store. Errors if
    another ingest is already in flight against the same daemon.

    Honors `args['partition']` so `--as-memory` rows land in the caller's
    partition (e.g. `memory-<project>`) rather than the daemon's bound
    partition.
    """
    from refmatrix.ingest_gmd import collect_gmd_files
    if not args.get("as_memory"):
        _refuse_filesystem_ingest(d, "ingest-gmd")
    targets = [Path(p).resolve() for p in (args.get("targets") or [])]
    # The memory path walks a memdir with THE memory walk (task 26.1 AC-2).
    skipped: list = []
    ignored: list = []
    files = collect_gmd_files(targets, as_memory=bool(args.get("as_memory")),
                              skipped=skipped, ignored=ignored)
    if not files:
        return _no_candidates(skipped, ignored)
    job_id = _register_ingest_job(d, files_total=len(files), args=args)
    return _run_ingest_gmd_body(d, job_id, files, args, skipped=skipped, ignored=ignored)


def _no_candidates(skipped: list, ignored: list) -> dict:
    """The empty-walk reply, still naming what the walk excluded (bug-216 R2)."""
    from refmatrix.ingest_gmd import render_ignored_line
    line = render_ignored_line(ignored)
    return {"files": 0, "report": "no candidate files found" + (f"\n{line}" if line else ""),
            "ignored": len(ignored), **_skip_fields(skipped)}


def _op_ingest_gmd_start(d: Daemon, args: dict) -> dict:
    """Detached GMD ingest: register the job, dispatch onto `bg_pool`,
    and return the job_id immediately. The client polls via
    `ingest_gmd_status` (or tails events via the cursor) and disconnects
    without holding a 24h socket open.
    """
    from refmatrix.ingest_gmd import collect_gmd_files
    if not args.get("as_memory"):
        _refuse_filesystem_ingest(d, "ingest-gmd")
    targets = [Path(p).resolve() for p in (args.get("targets") or [])]
    # The memory path walks a memdir with THE memory walk (task 26.1 AC-2).
    skipped: list = []
    ignored: list = []
    files = collect_gmd_files(targets, as_memory=bool(args.get("as_memory")),
                              skipped=skipped, ignored=ignored)
    if not files:
        return _no_candidates(skipped, ignored)
    job_id = _register_ingest_job(d, files_total=len(files), args=args)

    def _runner() -> None:
        try:
            _run_ingest_gmd_body(d, job_id, files, args, skipped=skipped, ignored=ignored)
        except Exception as exc:
            d._log(f"detached ingest job {job_id} failed: {exc!r}")

    # Dispatched to bg_pool so it counts against bg worker budget like
    # the synchronous path. Daemon shutdown drains bg_pool, so a clean
    # `rmx daemon stop` still waits for in-flight ingest to finish.
    d._bg_pool.submit(_runner)
    return {
        "job_id": job_id,
        "files_total": len(files),
        "status": "running",
        "ignored": len(ignored),
        # the start reply carries the skips too, so `--detach` prints them
        # before it returns (ch-bsd 26.1 #s-3)
        **_skip_fields(skipped),
    }


def _run_detached_job(d: Daemon, job_id: str, fn, failure=None) -> None:
    """Run `fn()` on the bg pool under the ingest-job lifecycle: flip the job
    record to `done` (capturing the return as `result`) or `error`. The job
    record is otherwise progress-agnostic — `ingest_path`/`embed` emit their
    own `ingest-progress`/running-total log lines that the status op surfaces
    via the daemon log; per-file event granularity is GMD-only.

    `failure(result) -> str | None`: a body that RETURNS but did not do what it
    was asked (the ingest's failed GMD pass, ch-bsd r2 #m2) ends the job
    `error` with that message, the `result` kept beside it."""
    job = d._ingest_jobs[job_id]
    try:
        result = fn()
        why = failure(result) if failure is not None else None
        with d._ingest_jobs_lock:
            job["status"] = "error" if why else "done"
            job["ended_at"] = time.time()
            job["result"] = result
            if why:
                job["error"] = why
        if why:
            d._log(f"detached job {job_id} failed: {why}")
    except Exception as exc:
        with d._ingest_jobs_lock:
            job["status"] = "error"
            job["ended_at"] = time.time()
            job["error"] = repr(exc)
        d._log(f"detached job {job_id} failed: {exc!r}")


def _op_ingest_path_start(d: Daemon, args: dict) -> dict:
    """Fire-and-poll `ingest_path`: reserve the ingest slot, dispatch the same
    body `_op_ingest_path` runs onto bg_pool, return the job_id immediately.
    Poll completion via `ingest_gmd_status` (generic over all ingest jobs).
    The single-active guard in `_register_ingest_job` rejects a second start
    while one is running.

    A file target is refused HERE, before a job exists (bug-240): the job body's own check in
    `ingest_path` would only flip the job to `error` after this op had already answered
    `{job_id, status: running}` -- a success for a write that will never happen."""
    from refmatrix.ingest import gmd_pass_failure_message, refuse_file_target
    _refuse_filesystem_ingest(d, "ingest")
    refuse_file_target(args["path"])
    job_id = _register_ingest_job(d, files_total=0, args=args)
    # A failed markdown GMD pass ends the job `error` (ch-bsd r2 #m2, ruling L114), not `done`
    # with the count buried in `result`: the CLI exits 1 on the same condition, and an agent
    # polling `rmx_ingest_status` must read the same verdict, in the same words.
    d._bg_pool.submit(lambda: _run_detached_job(
        d, job_id, lambda: _op_ingest_path(d, args, ingest_job=job_id),
        failure=lambda r: gmd_pass_failure_message(r, r.get("path", args["path"]))))
    return {"job_id": job_id, "status": "running",
            "path": str(Path(args["path"]).resolve())}


def _op_embed_start(d: Daemon, args: dict) -> dict:
    """Fire-and-poll `embed`: dispatch the embedding pass onto bg_pool and
    return the job_id immediately. Poll via `ingest_gmd_status`. Shares the
    single-active-ingest slot so an embed and an ingest don't fight the store
    lock."""
    job_id = _register_ingest_job(d, files_total=0, args=args)
    d._bg_pool.submit(lambda: _run_detached_job(d, job_id, lambda: _op_embed(d, args)))
    return {"job_id": job_id, "status": "running"}


def _op_mem_mirror_status(d: Daemon, args: dict) -> dict:
    """Inspect the in-memory mirror: ready / last refresh / refresh
    count / last error. Lets operators verify the mirror is keeping
    up with the writer."""
    mirror = getattr(d, "_mem_mirror", None)
    if mirror is None:
        return {"enabled": False, "reason": "disabled or pre-init"}
    return {"enabled": True, **mirror.stats()}


def _op_ingest_gmd_status(d: Daemon, args: dict) -> dict:
    """Inspect ingest jobs. `args['job_id']` selects one job; omitted
    returns all jobs (sans events for compactness). `args['since_seq']`
    streams new per-file events with seq > since_seq, capped at
    `args['limit']` (default 500).
    """
    job_id = args.get("job_id")
    since_seq = int(args.get("since_seq", 0) or 0)
    limit = int(args.get("limit", 500) or 500)
    with d._ingest_jobs_lock:
        if not job_id:
            return {
                "jobs": [
                    {k: v for k, v in js.items() if k != "events"}
                    for js in d._ingest_jobs.values()
                ],
            }
        js = d._ingest_jobs.get(job_id)
        if js is None:
            raise KeyError(f"no such ingest job: {job_id}")
        events = [
            e for e in js["events"] if e["seq"] > since_seq
        ][:limit]
        job_summary = {k: v for k, v in js.items() if k != "events"}
        return {"job": job_summary, "events": events}


def _op_prestage_hashes(d: Daemon, args: dict) -> dict:
    """Backfill `gmd_content_hash` on entities for files whose content
    matches the current DB state. Bootstraps the auto-resume fast path
    on older stores without re-running the full ingest pipeline."""
    from refmatrix.ingest_gmd import collect_gmd_files, prestage_hashes
    targets = [Path(p).resolve() for p in (args.get("targets") or [])]
    # Prestage walks the SAME set the bridge ingests, or it stamps hashes on
    # files the bridge then skips (task 26.1 AC-2, plan-26 r2 m1).
    # What the doc walk's ignore rules excluded is RETURNED, not printed to
    # this daemon's stderr log (bug-216 R6b, 2026-11-13): `ignored` /
    # `ignored_paths`, the shape of `_skip_fields`.
    skipped: list = []
    ignored: list = []
    files = collect_gmd_files(targets, as_memory=bool(args.get("as_memory")),
                              skipped=skipped, ignored=ignored)
    partition = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, partition):
        report = prestage_hashes(d._st(), files)
    d._request_snapshot()
    return {**report, "walk_skipped": _skip_fields(skipped),
            "ignored": len(ignored), "ignored_paths": [str(p) for p in ignored]}


def _op_sync_since(d: Daemon, args: dict) -> dict:
    """Run `sync_since` through the daemon's long-lived Store. Targets the
    git post-commit hook (`rmx sync --since HEAD~1`), which used to grab
    the catalog write lock outside the daemon and block every other
    flush for the duration of a 100+ file diff."""
    from refmatrix import sync as syncmod
    _refuse_filesystem_ingest(d, "sync")
    proot = Path(args.get("project_root") or Path.cwd()).resolve()
    git_ref = args["git_ref"]
    semantic = bool(args.get("semantic"))
    with _daemon_bind(d):
        report = syncmod.sync_since(
            d._st(), git_ref, project_root=proot, semantic=semantic,
            cancel_check=d._shutdown_event.is_set,
        )
    d._request_snapshot()
    # Refused paths fail the op AFTER the batch committed: the healthy paths
    # are synced, and the reply is ok:false naming every refused one, which
    # the CLI prints as `Error: daemon <op> failed: ...` (26.2 r2 #s2-1).
    syncmod.raise_if_refused(report)
    return report


def _op_stats(d: Daemon, args: dict) -> dict:
    """Catalog counts (+ `stale_files` with `include_stale`). Honours `partition` (task
    3.7 C7: the `rmx_graph` stats action forwards the CLI's `-p`).

    Read through `_bounded_read` (bug-634): from the writer when its lock comes free within
    the read bound, else from the read snapshot with `busy` on the reply. `--stale` wants the
    writer's tracked_files (mtime > last_synced), fresher than the CLI's replica, which is
    never refreshed; the daemon's snapshot is a copy of the writer's catalog, so a busy answer
    lags it by the snapshot debounce, or by the write still holding the lock."""
    def _read(st) -> dict:
        got = st.stats()
        if args.get("include_stale"):
            got["stale_files"] = st.stale_files()
        if args.get("include_health"):
            got["health"] = _store_health(d, st)
        return got

    out, busy = _bounded_read(d, args.get("partition"), _read, op="stats")
    # Task 21.1 R7: reads this daemon dropped at their caller's deadline (bug-116's
    # counter), so the R7 usage report (R7) can reconcile them with the client-side
    # `skipped_budget` rows.
    out["expired_reads"] = int(getattr(d, "_expired_reads", 0) or 0)
    # bug-538: read Stores whose close failed (`_close_read_store`), logged in rmxd.log.
    out["read_close_failures"] = int(getattr(d, "_read_close_failures", 0) or 0)
    if busy:
        out["busy"] = busy
    return out


def _store_health(d: Daemon, probe: "Store | None" = None) -> dict:
    """Facts a monitor needs that `daemon_up` + `stale_files` cannot express.

    `probe`: the store the memory-read check reads (the one `stats` is reading: the writer
    under its lock, or the read snapshot when the writer is busy, bug-634); None = the
    writer.

    Written after a store ran for six days reporting `daemon_up: true,
    stale_files: 0` while EVERY memory read raised (1013 logged failures) and
    its catalog had grown to 41GB for 45 documents. Both signals were true and
    both were useless: neither exercises a read path, and neither looks at the
    file. So this reports three things that would have caught it on day one.

    Cheap by construction — one bounded query, one stat() per catalog file —
    because it runs on the hub's alert tick for every project.
    """
    h: dict = {}
    # 0. How much grep-learn work is waiting. The queue exists so a read never
    #    pays for a write (bug-049), but a queue nothing reports is just a
    #    quieter way to lose work: if the flush tick stops draining, the only
    #    symptom would be retrieval slowly getting worse. One line count.
    try:
        from refmatrix import learn_queue as _lq
        h["learn_queue_pending"] = _lq.pending_lines(d.root)
    except Exception as exc:  # noqa: BLE001 — named, never mute
        h["learn_queue_pending"] = -1
        h["learn_queue_error"] = f"{type(exc).__name__}: {exc}"
    # 0b. The hook-writes spool (task-hook-writes-queue D4, 2026-11-24): entries waiting for
    #     a drain, and unreadable ones moved to `bad/`. A spool that stops draining is the
    #     Stop hook's digest silently not reaching memory, so it is on the health surface,
    #     not only in rmxd.log. A directory listing; no store, no lock.
    try:
        from refmatrix import hook_writes as _hw
        _c = _hw.counts(d.root)
        h["hook_writes_pending"], h["hook_writes_bad"] = _c["pending"], _c["bad"]
    except Exception as exc:  # noqa: BLE001 — named, never mute
        h["hook_writes_pending"] = h["hook_writes_bad"] = -1
        h["hook_writes_error"] = f"{type(exc).__name__}: {exc}"
    # 1. Does a memory read actually work? A corrupt row, a bad index or a
    #    damaged zonemap surfaces here and nowhere else.
    try:
        (probe if probe is not None else d._st()).recent_memories(limit=1)
        h["memory_read_ok"] = True
    except Exception as exc:
        h["memory_read_ok"] = False
        h["memory_read_error"] = f"{type(exc).__name__}: {exc}"[:200]
    # 2. Footprint. DuckDB reuses freed blocks but never shrinks the file, so
    #    unbounded growth is invisible until the disk is gone.
    try:
        total = 0
        for pat in ("catalog*.duckdb", "*.wal"):
            for f in d.root.glob(pat):
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
        h["store_bytes"] = total
    except Exception:
        h["store_bytes"] = None
    # 3. WHICH catalog is being served. When the init slot rebind fails the
    #    daemon falls back to the legacy `catalog.duckdb` and serves whatever
    #    stale contents it holds — cliquet served 1 entity out of 3545 that
    #    way. The marker and the bound file disagreeing is the tell.
    try:
        h["db_file"] = d._st().db_path.name
        h["active_slot"] = d._read_active_slot()
        h["slot_bound"] = d._st().db_path.name != "catalog.duckdb"
    except Exception:
        pass
    # 4. WHICH CODE derived the graph. `stale_files` counts mtime drift on
    #    tracked files and cannot see a graph built by passes that have since
    #    changed — the condition that left this project's own store at a
    #    1-bundle scan-prompt floor for ten days with every other signal green
    #    (bug-039). A version mismatch here is the only cheap tell.
    try:
        # EVERY partition, not just the default one. `ingest_gmd_paths` stamps
        # `gmd` in whatever partition the caller held — including
        # `memory-<project>`, which is the product — so asking only the default
        # partition meant a stale memory graph never reached the hub row or the
        # hot gate, even though `rmx daemon status` showed it (ch-bsd plan-12
        # r2 #m-3, r3 follow-up).
        #
        # On a READ store, per partition. This runs on `stats` with
        # `include_health` (the hub's alert tick, every project; it ran on `ping`
        # when bug-098 was found), and `with_partition` on the WRITER without the
        # lock re-bound the partition under whatever write held the lock: an
        # ingest's rows and stamps landed in the partition the loop was visiting
        # (bug-098). `writer_wait_s=0`: it never waits on the lock either; a busy
        # writer is "unavailable".
        own_name = d._st().home_partition
        names = _read_with_fallback(
            d, None, lambda rs: [r[0] for r in rs._connect().execute(
                "SELECT name FROM partitions ORDER BY name").fetchall()],
            writer_wait_s=0)
        per = {}
        for name in names:
            per[name] = _read_with_fallback(
                d, name, lambda rs: rs.derive_status(), writer_wait_s=0)
        own = per.get(own_name) or next(iter(per.values()), {})
        stale_parts = {n: v for n, v in per.items() if v.get("stale")}
        # The WORST stale partition, by oldest derived version — not the first
        # alphabetically, which is what `next(...)` gave and which made
        # `reason` and `oldest_version` describe a different partition from the
        # `passes` beside them (ch-bsd plan-12 r4).
        behind = {n: v for n, v in stale_parts.items() if v.get("behind_code")}
        pool = behind or stale_parts
        worst_name = min(
            pool, key=lambda n: version_key(pool[n].get("oldest_version")
                                             or "999999"),
        ) if pool else None
        worst = per.get(worst_name) if worst_name else None
        # A composite describes the STORE. It carries no per-partition `passes`
        # or `code_hash`, because mixing one partition's rows with another's
        # verdict is the defect this shape keeps regrowing.
        h["derive"] = {
            "running_version": own.get("running_version"),
            "stale": bool(stale_parts),
            "behind_code": bool(behind),
            # Aggregated over the STALE partitions only. Spanning every
            # partition collapsed it on release day — the one day the
            # `derive_unstamped` label exists for — because a
            # `memory-<project>` partition has no tracked files and honestly
            # answers False, so the row rendered `derive-drift@?` instead
            # (ch-bsd plan-12 r4).
            "never_stamped": bool(stale_parts) and all(
                v.get("never_stamped") for v in stale_parts.values()),
            "stale_partitions": sorted(stale_parts),
            "worst_partition": worst_name,
            "oldest_version": (worst or own).get("oldest_version"),
            "reason": (worst or own).get("reason"),
        }
    except Exception as exc:
        h["derive_error"] = f"{type(exc).__name__}: {exc}"[:200]
    # 5. WHICH model workers this daemon holds. A fleet that quietly went
    #    private (bug-024) reports `daemon_up` on every surface while N torch
    #    processes oversubscribe one CPU and every hook rerank times out.
    try:
        h["workers"] = d.worker_kinds()
    except Exception as exc:
        h["workers_error"] = f"{type(exc).__name__}: {exc}"[:200]
    return h


def _op_checkpoint(d: Daemon, args: dict) -> dict:
    """DuckDB CHECKPOINT: flush WAL into the main file. Also rebuilds the
    `entity_links` secondary index, which can get out of sync with the
    table after `prune-noise --drop` (DuckDB FATAL during the next
    DELETE — "Failed to delete all rows from index"). Drop+recreate
    self-heals without losing data."""
    with _daemon_bind(d):
        con = d._st()._connect()._duck
        con.execute("DROP INDEX IF EXISTS idx_entity_links_lk_concept")
        con.execute(
            "CREATE INDEX idx_entity_links_lk_concept "
            "ON entity_links(linkage_id, concept_id)"
        )
        con.execute("CHECKPOINT")
    d._request_snapshot()
    return {"checkpointed": True, "index_rebuilt": True}


def _op_prune_noise(d: Daemon, args: dict) -> dict:
    namespaces = tuple(args.get("namespaces") or ("keyword",))
    min_df = int(args.get("min_df", 2))
    max_df_ratio = float(args.get("max_df_ratio", 0.25))
    drop = bool(args.get("drop", False))
    with _daemon_bind(d):
        result = d._st().prune_noise(
            namespaces=namespaces, min_df=min_df,
            max_df_ratio=max_df_ratio, drop=drop,
        )
    d._request_snapshot()
    return result


def _op_vacuum(d: Daemon, args: dict) -> dict:
    with _daemon_bind(d):
        result = d._st().vacuum()
    d._request_snapshot()
    return result


def _op_upsert_entity(d: Daemon, args: dict) -> dict:
    import json as _json
    meta = args.get("meta")
    if isinstance(meta, str):
        meta = _json.loads(meta)
    # Honours `partition` (task 3.7 #fam-matrix-edit-partition): it wrote to the daemon's
    # bound partition, so `rmx -p X add entity` landed where `-p X link` could not see it.
    with _daemon_bind(d, args.get("partition")):
        eid = d._st().upsert_entity(
            kind=args["kind"], name=args["name"],
            path=args.get("path"), tldr=args.get("tldr"),
            meta=meta, protected=bool(args.get("protected", True)),
        )
    d._request_snapshot()
    return {"id": eid}


def _op_add_concept(d: Daemon, args: dict) -> dict:
    """Honours `partition` (task 3.7 #fam-matrix-edit-partition): the concept used to land
    in the daemon's bound partition while `link` / `unlink` / `save_query` honoured `-p`."""
    with _daemon_bind(d, args.get("partition")):
        cid = d._st().add_concept(
            args["name"],
            description=args.get("description"),
            protected=bool(args.get("protected", True)),
        )
    d._request_snapshot()
    return {"id": cid}


def _op_add_linkage_type(d: Daemon, args: dict) -> dict:
    with _daemon_bind(d):
        lid = d._st().add_linkage_type(
            name=args["name"],
            directed=bool(args.get("directed", True)),
            description=args.get("description"),
        )
    d._request_snapshot()
    return {"id": lid}


def _op_top_concepts(d: Daemon, args: dict) -> dict:
    """Density-ranked concept entry points (reuses primer.concept_density) —
    the Graph-tab landing view. Symbol-shaped, noise-excluded by default."""
    from refmatrix.primer import concept_density, is_symbol_like
    n = int(args.get("n", 30))
    symbol_only = bool(args.get("symbol_only", True))
    min_refs = int(args.get("min_refs", 2))
    exclude_ns = set(args.get("exclude_ns") or ("keyword",))
    partition = args.get("partition")

    def _run(s):
        rows = concept_density(s, include_noise=False)  # partition-scoped
        out, seen = [], set()
        for r in rows:
            name = r["name"]
            if r["total"] < min_refs:
                break  # sorted desc — nothing below this clears the bar
            if "/" in name and name.split("/", 1)[0] in exclude_ns:
                continue
            if symbol_only and not is_symbol_like(name):
                continue
            if name in seen:  # dedup by name (belt + suspenders)
                continue
            seen.add(name)
            out.append({"name": name, "total": r["total"],
                        "by_link": r["by_link"]})
            if len(out) >= n:
                break
        return out

    if partition:
        # `concept_density` over every concept of the partition: 416 ms on a copy of the live
        # catalog, so its own snapshot Store, never the mirror's one reader lock (bsd-267 B1,
        # the PATTERN long-read-under-the-mirror-lock; tests/test_read_path_partition_and_budget
        # LIVE_COPY_MS).
        rows = _read_with_fallback(d, partition, _run, private=True)
    else:
        with _daemon_bind(d):
            rows = _run(d.store)
    return {"concepts": rows}


def _op_snapshot(d: Daemon, args: dict) -> dict:
    """Materialize a fresh `catalog.read.duckdb` and swing the
    `read_only.duckdb` symlink onto it. Bypasses the debounce when
    `force=True` (default) so CLI callers get a guaranteed-fresh
    snapshot. Returns `{snapshot_path, size, source}`, or `{skipped: ...}`
    before the daemon has opened its store."""
    return d._snapshot_catalog(force=bool(args.get("force", True)))


def _op_compact_factslog(d: Daemon, args: dict) -> dict:
    """Compact `.refmatrix/facts.log` from the authoritative catalog (size-
    gated unless `force=True`). Returns `{compacted, old_size, new_size,
    counts}` or `{skipped: ...}`. Runs on the bg pool: the catalog scan can
    take seconds on a large store."""
    return d._compact_factslog_if_needed(force=bool(args.get("force", False)))


def _op_partition_add(d: Daemon, args: dict) -> dict:
    """Register a partition row in the catalog. Routed through the daemon
    so `rmx partition add` doesn't try to grab the writer lock from a
    second process."""
    import time as _time
    name = args["name"]
    kind = args.get("kind", "repo")
    root_path = args.get("root_path")
    with _daemon_bind(d):
        con = d._st()._connect()
        con.execute(
            "INSERT OR IGNORE INTO partitions(name, kind, root_path, created_at) "
            "VALUES (?, ?, ?, ?)",
            (name, kind, root_path, _time.time()),
        )
        con.commit()
    d._request_snapshot()
    return {"name": name, "kind": kind}


def _op_partition_rename(d: Daemon, args: dict) -> dict:
    """Rename a partition. Routed through the daemon so the writer-side
    Store does the rename + directory moves under the held catalog lock."""
    old = args["old"]
    new = args["new"]
    with _daemon_bind(d):
        d._st().rename_partition(old, new)
    d._request_snapshot()
    return {"old": old, "new": new}


def _op_partition_merge(d: Daemon, args: dict) -> dict:
    """Preview a merge of SRC into DST (`dry_run=True`); a LIVE merge is refused.

    bug-105 r4 (2026-10-14, d9ae): a merge inside the running daemon cannot be made safe in the
    hotfix. Its partition rebind and the SRC drop run in separate holds of the FIFO writer lock,
    so every op queued behind the merge runs bound to the partition the merge just deleted
    (#b4-1, the bug-098 class), and a write naming SRC between merge chunks orphans its entity
    (#s4-1). With the daemon down there is no concurrent writer, so `rmx partition merge` runs
    OFFLINE (`Store.merge_partition`, `lock=None`). The live merge is redesigned by the helix
    plan, which owns merge (d9ac)."""
    src = args["src"]
    dst = args["dst"]
    if not args.get("dry_run"):
        raise ValueError(
            f"live partition merge is disabled (bug-105 #b4-1/#s4-1): `rmx hub pause`, "
            f"`rmx daemon stop`, run `rmx partition merge {src} {dst}` offline, then "
            f"`rmx hub resume`; the live "
            f"merge is redesigned in the helix plan")
    with _daemon_bind(d):
        return d._st().merge_partition(src, dst, dry_run=True)


def _op_partition_audit(d: Daemon, args: dict) -> dict:
    """Gather this store's layout FACTS and hand them to `partitions.audit`.

    The op collects; the decision logic is a pure function that never sees a
    store (ADR-0003). Read-only: it takes `_store_lock` because every catalog
    read here does, and it issues no writes — a repair tool that damaged the
    thing it was auditing is a failure this project can afford once."""
    from refmatrix import discovery
    from refmatrix.partitions import audit as _audit

    # Read through `_bounded_read` (bug-634): a busy writer answers from the read snapshot.
    def _facts(s) -> tuple:
        conn = s._connect()
        parts = [
            {"id": r["id"], "name": r["name"], "kind": r["kind"]}
            for r in conn.execute(
                "SELECT id, name, kind FROM partitions ORDER BY id"
            ).fetchall()
        ]
        by_id = {p["id"]: p["name"] for p in parts}
        counts: dict = {p["name"]: {} for p in parts}
        for row in conn.execute(
            "SELECT partition_id, kind, COUNT(*) AS n FROM entities "
            "GROUP BY partition_id, kind"
        ).fetchall():
            name = by_id.get(row["partition_id"])
            if name is None:
                # An entity whose partition is not registered: report it rather
                # than dropping it silently (feedback_no_silent_failures).
                counts.setdefault(f"<unregistered:{row['partition_id']}>", {})[
                    row["kind"]] = row["n"]
            else:
                counts[name][row["kind"]] = row["n"]
        return parts, counts

    (parts, counts), busy = _bounded_read(d, None, _facts, op="partition_audit")
    active = d._st().home_partition

    vec_dir = Path(d.root) / "vectors"
    try:
        vector_dirs = sorted(p.name for p in vec_dir.iterdir() if p.is_dir())
    except OSError:
        vector_dirs = []

    # Is there anything to INGEST right now? Same slug encoding `rmx session
    # ingest` uses (`~/.claude/projects/<cwd with / and _ mapped to ->`), so the
    # audit and the remedy agree on where transcripts live. A project with no
    # `.jsonl` cannot be remediated, and the finding is downgraded accordingly.
    project_dir = Path(d.root).parent
    slug = str(project_dir).replace("/", "-").replace("_", "-")
    transcripts = Path.home() / ".claude" / "projects" / slug
    try:
        sessions_available = any(transcripts.glob("*.jsonl"))
    except OSError:
        # Cannot tell: the conservative default is the REMEDIABLE one, so a
        # readable-transcripts failure never silently downgrades a real drift.
        sessions_available = True

    out = _audit(
        store_name=active if discovery.is_global_root(Path(d.root))
        else discovery.store_name(Path(d.root)),
        partitions=parts,
        active=active,
        row_counts=counts,
        vector_dirs=vector_dirs,
        is_global=discovery.is_global_root(Path(d.root)),
        sessions_available=sessions_available,
    )
    out["sessions_available"] = sessions_available
    out["root"] = str(d.root)
    if busy:
        out["busy"] = busy
    return out


def _op_partition_drop(d: Daemon, args: dict) -> dict:
    """Drop an EMPTY partition registration (ADR-0003 remediation).

    The fleet carries six zero-row registrations — one of them a test fixture
    name in a live catalog — and the audit's remedy for them was a repair the
    product could not perform, which sends an operator to hand-edit a catalog
    the daemon owns.

    Three refusals, because a remedy that can lose data is worse than the drift:
    a partition holding ROWS is a merge decision; the ACTIVE partition is where
    writes are going; and one with VECTORS on disk would leave a Lance dataset
    behind — the audit manufacturing the orphan-vectors finding it reports.
    """
    name = args["name"]
    with _daemon_bind(d):
        s = d._st()
        con = s._connect()
        if name == s.home_partition:
            return {"dropped": False, "reason": "refused: that is the ACTIVE partition"}
        row = con.execute("SELECT id FROM partitions WHERE name = ?", [name]).fetchone()
        if row is None:
            return {"dropped": False, "reason": f"no partition named {name!r}"}
        n = con.execute("SELECT COUNT(*) AS n FROM entities WHERE partition_id = ?",
                        [row["id"]]).fetchone()["n"]
        if n:
            return {"dropped": False,
                    "reason": f"refused: holds {n} rows — merge it, do not drop it"}
        if (Path(d.root) / "vectors" / name).is_dir():
            return {"dropped": False,
                    "reason": f"refused: vectors/{name} exists on disk; remove the "
                              "Lance dataset first or the drop creates an orphan"}
        con.execute("DELETE FROM partitions WHERE id = ?", [row["id"]])
    return {"dropped": True, "name": name}


def _op_partition_list(d: Daemon, args: dict) -> dict:
    """List all partitions in the catalog. Routed through the daemon so
    `rmx partition list` doesn't try to grab the catalog lock the daemon
    already holds. Read through `_bounded_read` (bug-634): a busy writer answers from the
    read snapshot, with `busy` on the reply."""
    def _read(st) -> list:
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "kind": r["kind"],
                "root_path": r["root_path"],
                "created_at": r["created_at"],
            }
            for r in st._connect().execute(
                "SELECT id, name, kind, root_path, created_at "
                "FROM partitions ORDER BY id"
            ).fetchall()
        ]

    rows, busy = _bounded_read(d, None, _read, op="partition_list")
    out = {"rows": rows, "daemon_partition": d._st().home_partition}
    if busy:
        out["busy"] = busy
    return out


def _op_grep_indexed(d: Daemon, args: dict) -> dict:
    """Index-backed grep: find concepts whose name matches PATTERN (substring
    or regex) and return their `linkage_evidence` rows. The CLI may follow up
    with a real `rg` fallback when this returns zero.

    The SQL lives in `Store.grep_evidence` — ONE implementation shared with the
    CLI's two read paths. This op had its own copy (matching regexes with
    `regexp_matches` where the CLI used `~`), and the copies had already
    drifted; bug-067's fix would otherwise have had to be written three times.
    """
    stats: dict = {}
    # Read through `_bounded_read` (bug-634): a busy writer answers from the read snapshot.
    rows, busy = _bounded_read(d, None, lambda s: s.grep_evidence(
            args["pattern"],
            regex=bool(args.get("regex", False)),
            linkage=args.get("linkage"),
            kind=args.get("kind"),
            limit=int(args.get("limit", 100) or 0),
            # Same rule as the CLI's two read paths — one implementation,
            # three callers (bug-073 / bug-074).
            ignore_case=bool(args.get("ignore_case", False)),
            verify_stats=stats,
            word=bool(args.get("word", False)),
        ), op="grep_indexed")
    # `capped` and `unreadable` travel with the rows so the CLI can say a cap
    # bit or rows were dropped on the RPC path too (ch-bsd r3 #b-1 / #s-6).
    out = {"rows": rows, "capped": bool(stats.get("capped")),
           "unreadable": int(stats.get("unreadable", 0))}
    if busy:
        out["busy"] = busy
    return out


def _learn_grep_hits(store, pattern: str, hits: list, project_root: Path) -> dict:
    """Fold grep fall-through hits into a `query/PATTERN` concept (one
    `mentions` link + `linkage_evidence` per file/line). A search miss + a grep
    hit is a strong signal the user cares about PATTERN, so the concept AND its
    entities are marked **protected** — `prune_noise` skips `protected` rows, so
    the index self-heals permanently instead of re-missing after the next prune.
    Caller holds `d._store_lock`. Returns {added, concept, concept_id}."""
    name = f"query/{pattern}"
    with store.transaction(), store.deferred_links():
        cid = store.add_concept(
            name, description=f"learned from grep query {pattern!r}",
            protected=True,
        )
        per_file: dict[str, list[int]] = {}
        for h in hits:
            f = h.get("file")
            ln = h.get("line")
            if not f:
                continue
            per_file.setdefault(f, []).append(ln if ln is not None else 0)
        added = 0
        for abs_path, lines in per_file.items():
            ap = Path(abs_path)
            try:
                rel = ap.relative_to(project_root).as_posix()
            except ValueError:
                rel = str(ap)
            kind = "code" if ap.suffix.lower() in {
                ".py", ".js", ".ts", ".go", ".rs", ".java", ".rb", ".php",
                ".cpp", ".c", ".h", ".hpp", ".pseudo",
            } else "doc"
            # protected: a learned hit must survive prune_noise so the index
            # doesn't churn (miss -> grep -> learn -> prune -> miss ...).
            eid = store.upsert_entity(kind=kind, name=rel, path=str(ap),
                                      protected=True)
            store.link("mentions", cid, eid)
            for line in lines:
                store.add_evidence(
                    "mentions", cid, eid, file=rel, line=line,
                    detail=f"learned from grep {pattern!r}",
                )
            added += 1
    return {"added": added, "concept": name, "concept_id": cid}


def _op_learn_from_grep(d: Daemon, args: dict) -> dict:
    """Promote rg fallback hits into the index (protected — see
    `_learn_grep_hits`). Future `rmx grep`/`context` calls hit the index."""
    pattern = args["pattern"]
    hits = args.get("hits") or []  # [{file, line}]
    project_root = Path(args.get("project_root") or Path.cwd()).resolve()
    if not pattern or not hits:
        return {"added": 0}
    from refmatrix import learn_switch as _ls
    if not _ls.learning_enabled(d.root):
        # Named, not silent: a caller that asked for a teach gets told why it
        # did not happen, the same way `store-invalid` is reported below.
        return {"added": 0, "skipped": "learning-disabled"}
    try:
        with _daemon_bind(d):
            result = _learn_grep_hits(d.store, pattern, hits, project_root)
    except Exception as exc:  # noqa: BLE001 — classified below
        if not Daemon._is_fatal_invalidation(exc):
            raise
        # A READ surface (every `rmx grep` miss, incl. the PreToolUse rewrite)
        # must never take the daemon down: degrade, name it, queue the repair
        # for boot (plan-4 task 4.1). Write ops keep the fast-exit.
        d._log(f"learn skipped: store invalid ({exc!r}); repair queued")
        d._mark_repair_needed("entities", op="learn_from_grep")
        d._arm_deferred_exit(exc, "learn_from_grep (deferred: boot repairs entities)")
        return {"added": 0, "skipped": "store-invalid"}
    d._request_snapshot()
    return result


def _op_set_flag(d: Daemon, args: dict) -> dict:
    """Set the `protected` or `noise` flag on entities matched by selector
    (names / like / namespace / kind), in the caller's partition. Writes a
    replayable event per row."""
    flag = args["flag"]
    value = bool(args.get("value"))
    part = args.get("partition") or d._st().home_partition
    sel = {k: args.get(k) for k in ("names", "like", "namespace", "kind")}
    with _daemon_bind(d, part):
        result = d._st().set_flag_by_selector(flag, value, **sel)
    d._request_snapshot()
    return result


def _op_forget(d: Daemon, args: dict) -> dict:
    """Purge entities matched by selector (names / like / namespace / kind) in
    the caller's partition — drops the row + bitmaps + linkages + Lance vector,
    tombstone-logged. `dry_run` previews the matched names."""
    part = args.get("partition") or d._st().home_partition
    dry_run = bool(args.get("dry_run"))
    sel = {k: args.get(k) for k in ("names", "like", "namespace", "kind")}
    with _daemon_bind(d, part):
        result = d._st().forget_by_selector(dry_run=dry_run, **sel)
    if not dry_run:
        d._request_snapshot()
    return result


def _op_untrack(d: Daemon, args: dict) -> dict:
    """Untrack tracked_files matching a path glob (or an explicit path list) in
    the caller's partition, purging the entities anchored there. Unlike
    `vacuum`, this works on paths that still exist on disk. `dry_run`
    previews."""
    part = args.get("partition") or d._st().home_partition
    dry_run = bool(args.get("dry_run"))
    with _daemon_bind(d, part):
        result = d._st().untrack_by_path(
            like=args.get("like"), paths=args.get("paths"), dry_run=dry_run,
        )
    if not dry_run:
        d._request_snapshot()
    return result


def _op_derive_status(d: Daemon, args: dict) -> dict:
    """Which code derived the caller's partition (bug-039).

    One indexed query, so a status surface can ask it on every invocation. The
    condition it reports — a graph built by passes that have since changed —
    has no other cheap tell: `stale_files` counts mtime drift on FILES and read
    `35` while this project's own store sat at a 1-bundle scan-prompt floor."""
    if args.get("all"):
        # Every partition, because `ingest_gmd_paths` stamps `gmd` in whatever
        # partition the caller held — including `memory-<project>`, which is
        # the product and which has no `tracked_files` for the unstamped rule
        # to fire on. Asking only the default partition left the memory corpus
        # with no derive-freshness signal at all (ch-bsd plan-12 #m-3).
        # Read through `_bounded_read` (bug-634); `with_partition` rebinds whichever store
        # answers, the writer under its lock or this op's private snapshot store.
        def _all(s) -> dict:
            names = [r[0] for r in s._connect().execute(
                "SELECT name FROM partitions ORDER BY name").fetchall()]
            out = {"partitions": {}}
            for name in names:
                with s.with_partition(name):
                    out["partitions"][name] = s.derive_status()
            # Deliberately NOT a copy of the default partition's fields. The
            # first version did that and overwrote only `stale`, so a caller
            # rendering the composite printed `derive: 0.71.0 (running
            # 0.71.0) — stale` — the self-contradicting line #s-1 removed,
            # rebuilt one scope out (ch-bsd plan-12 r2). The composite answers
            # only what is true OF THE WHOLE STORE.
            stale = [n for n, v in out["partitions"].items() if v.get("stale")]
            out["running_version"] = s.derive_status()["running_version"]
            out["stale"] = bool(stale)
            out["stale_partitions"] = sorted(stale)
            return out

        res, busy = _bounded_read(d, None, _all, op="derive_status")
    else:
        part = args.get("partition") or d._st().home_partition
        res, busy = _bounded_read(d, part, lambda s: s.derive_status(), op="derive_status")
    if busy:
        res["busy"] = busy
    return res


def _stamp_pass(store, pass_name: str, *, duration_s: "float | None" = None) -> None:
    """Record a completed derive, SAYING so when the record fails (task 15.4).

    Shared by the ops that own the end of a pass. Failure to stamp is printed
    and the derive stands: losing the derive would be worse than losing its
    record, and a store that silently stopped stamping would rebuild exactly
    the blind spot bug-039 closed. Mirrors `ingest._stamp_ingest`.
    """
    try:
        store.stamp_derive(pass_name, duration_s=duration_s)
    except Exception as exc:      # noqa: BLE001 — said, never mute
        import sys as _sys
        print(f"warning: derive stamp `{pass_name}` failed: "
              f"{type(exc).__name__}: {exc}", file=_sys.stderr)


def _op_derive_stamp(d: Daemon, args: dict) -> dict:
    """Record that a pass derived a partition — the WRITE half of task 15.4.

    `embed` and `sessions` complete in the CLI (embed loops over daemon-routed
    batches; the sessions pass walks JSONLs on disk and then indexes the cards),
    so neither has a daemon op that owns its end. They cannot open the active
    slot themselves — the daemon holds the writer — so the stamp comes back
    through here rather than through a second Store on the catalog.
    """
    pass_name = str(args.get("pass_name") or "").strip()
    if not pass_name:
        return {"ok": False, "error": "pass_name is required"}
    part = args.get("partition") or d._st().home_partition
    dur = args.get("duration_s")
    with _daemon_bind(d, part):
        version = d._st().stamp_derive(
            pass_name, duration_s=None if dur is None else float(dur))
    return {"ok": True, "pass_name": pass_name, "partition": part,
            "version": version}


def _op_derive_unstamp(d: Daemon, args: dict) -> dict:
    """Remove one pass's stamp from a NAMED partition (bug-098 residue).

    Both arguments are required: an unstamp aimed by default at whatever the
    daemon happens to be bound to is the shape of the bug it cleans up after.
    An unknown partition is refused, never created (`with_partition` would
    INSERT it)."""
    pass_name = str(args.get("pass_name") or "").strip()
    part = str(args.get("partition") or "").strip()
    if not pass_name or not part:
        return {"ok": False, "error": "pass_name and partition are both required"}
    with _daemon_bind(d):
        if not _has_partition(d._st(), part):
            return {"ok": False, "error": f"unknown partition {part!r}"}
        with d._st().with_partition(part):
            removed = d._st().unstamp_derive(pass_name)
    d._log(f"derive unstamp: pass={pass_name} partition={part} removed={removed}")
    d._request_snapshot()
    return {"ok": True, "pass_name": pass_name, "partition": part,
            "removed": removed}


def _op_derive_history(d: Daemon, args: dict) -> dict:
    """Recorded derives for the caller's partition (task 15.2), newest first.

    A READ: the daemon owns the writer, so a CLI asking for history must come
    through here rather than opening the active slot.
    """
    pass_name = args.get("pass_name") or None
    limit = int(args.get("limit") or 20)
    part = args.get("partition") or d._st().home_partition
    rows, busy = _bounded_read(
        d, part, lambda s: s.derive_history(pass_name=pass_name, limit=limit),
        op="derive_history")
    return {"rows": rows, **({"busy": busy} if busy else {})}


def _op_clear_tracked_stamps(d: Daemon, args: dict) -> dict:
    """Drop the ingest mtime stamps for the caller's partition without
    touching entities, so the next ingest re-derives every file. `like` scopes
    it to one subtree."""
    part = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, part):
        result = d._st().clear_tracked_stamps(like=args.get("like"))
    d._request_snapshot()
    return result


def _op_compile_pairs(d: Daemon, args: dict) -> dict:
    """Compile the df-filtered pair inventory for the caller's partition
    (see Store.compile_pairs). Heavy corpus scan; runs under the writer lock
    because it replaces the partition's pair_index wholesale."""
    part = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, part):
        result = d._st().compile_pairs(min_df=int(args.get("min_df", 3)))
    d._request_snapshot()
    return result


def _op_coref_link(d: Daemon, args: dict) -> dict:
    """Cross-doc coref pass for the caller's partition (see
    Store.link_cross_doc_coref). Needs a compiled pair_index."""
    part = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, part):
        result = d._st().link_cross_doc_coref(
            min_shared=int(args.get("min_shared", 2)))
    d._request_snapshot()
    return result


def _op_denotes_link(d: Daemon, args: dict) -> dict:
    """The one-time `denotes` derive (bug-216 R7(a), 2026-11-13): link every
    PATH-LESS concept named after an ingested doc or memory id -- and its
    spelling variants -- to that doc/memory, in the caller's partition
    (`args['partition']`, default the daemon's). Idempotent: a second run
    adds nothing. Returns `{added, concepts, targets, multi_target}` and logs
    the same counts. GMD ingest maintains the links from then on; this op
    repairs what was written before it (1,909+ misbound live rows), without
    rewriting a single existing edge. Run it as `rmx derive denotes` (or the
    MCP verb `rmx_derive_denotes`, bug-216 R14) -- announced and backed up
    first on a live store."""
    part = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, part):
        result = d._st().link_denotes(None)
        if result["added"]:
            d._st().flush_fragments()
    d._log(f"denotes_link partition={part} added={result['added']} "
           f"concepts={result['concepts']} targets={result['targets']} "
           f"multi_target={result['multi_target']}")
    d._request_snapshot()
    return {**result, "partition": part}


def _op_merge_verb_aliases(d: Daemon, args: dict) -> dict:
    """Fold legacy snake-case linkage verbs into their kebab canonical across
    the whole store (relational forward index + per-partition bitmaps +
    linkage_type), in-process under the writer lock — so a supervised daemon
    never has to be stopped. Idempotent; snapshot refreshed on any merge."""
    from refmatrix.store import _VERB_ALIASES
    results = []
    with _daemon_bind(d):
        for legacy, canon in _VERB_ALIASES.items():
            results.append(d._st().merge_verb_alias(legacy, canon))
    if any(r["merged"] for r in results):
        # merge_verb_alias rewrites the forward index + bitmaps with direct
        # SQL and no log events; snapshot the log so replay stays faithful.
        d._compact_factslog_if_needed(force=True)
        d._request_snapshot()
    return {"results": results}


def _op_query(d: Daemon, args: dict) -> dict:
    """Run a DSL or PQL expression and return result ids + names rendered
    as text or json. Routes through the daemon so the MCP verb works with no
    local store open.

    A READ, so it runs on the read store (`_read_with_fallback`, private: the
    same snapshot the CLI's `query-replica` route reads) and never takes
    `_store_lock` (bug-498, 2026-12-02). It used to read the WRITER under the
    lock and queued behind every holder: 2 of 53 probes took 6.8 s and 42.2 s,
    each returning the second a watch flush finished (perf-slowverbs
    `#query-tail`), against 0.02-0.2 s of work. Cost: the answer lags the
    writer by the snapshot debounce (the watch flush requests a snapshot after
    a flush that wrote, bsd-fix498 S1), as `context` and `describe` do. A
    partition the snapshot lacks is looked up on the writer, and only there:
    unknown to it too, it answers empty (a read never creates one); newer than
    the snapshot, the writer answers it. That lookup is bounded by
    `writer_wait_s=0`, the value `ping` and the derive-status probe already
    use (bug-098): a held writer is `LookupError`, busy to the caller, never a
    queue (bsd-fix498 S3).

    `explain=True` STAYS on the writer under the lock: `rmx query --explain` is
    the CLI's one route to this op and its contract is the writer's own,
    current answer ("never the lock-free replica, which a daemon refreshes on a
    debounce", tests/test_gmd_edit_keeps_anchors.py `_query_names`); the
    snapshot answered it stale right after a sync. That caller is a person at a
    prompt, not the MCP verb (`verbs.query` never sets `explain`). Its wait for
    the writer is bounded (`_read_writer_wait_s()`, bug-634): a writer busy past
    it refuses with `WriterBusy` (`ok: false`, the CLI's "daemon query failed:
    the writer is busy ..."), never a snapshot answer (bsd-634 B1)."""
    from refmatrix.query import QueryEngine
    expr = args["expr"]
    is_pql = bool(args.get("pql", False))
    include_noise = bool(args.get("include_noise", False))
    strict = bool(args.get("strict", False))
    limit = int(args.get("limit", 50))
    name_filter = args.get("name_filter")
    explain = bool(args.get("explain", False))
    _q_part = args.get("partition") or d._st().home_partition

    def _run(s):
        qe = QueryEngine(s, include_noise=include_noise, strict=strict)
        result = qe.run_pql(expr) if is_pql else qe.run(expr)
        if name_filter:
            from pyroaring import BitMap
            matching = BitMap(
                r[0] for r in s._connect().execute(
                    "SELECT id FROM entities WHERE name LIKE ?", (name_filter,)
                )
            )
            if isinstance(result, list):
                result = [(eid, w) for eid, w in result if eid in matching]
            elif hasattr(result, "__iter__") and not isinstance(result, int):
                result = result & matching

        if isinstance(result, int):
            return {"shape": "int", "value": result}
        if isinstance(result, list):
            rows = []
            for eid, w in result[:limit]:
                e = s.get_entity_by_id(eid)
                rows.append({
                    "id": eid,
                    "weight": w,
                    "name": e.name if e else None,
                    "kind": e.kind if e else None,
                    "path": e.path if e else None,
                })
            return {"shape": "weighted", "rows": rows, "cardinality": len(result)}

        ids = list(result)
        rows = []
        for eid in ids[:limit]:
            e = s.get_entity_by_id(eid)
            rows.append({
                "id": eid,
                "name": e.name if e else None,
                "kind": e.kind if e else None,
                "path": e.path if e else None,
            })
        out = {"shape": "bitmap", "rows": rows, "cardinality": len(ids)}
        if explain:
            evidence = {}
            for eid in ids[:limit]:
                ev_rows = s._connect().execute(
                    """
                    SELECT lt.name AS linkage, c.name AS concept_name,
                           ev.file, ev.line
                    FROM linkage_evidence ev
                    JOIN linkage_types lt ON lt.id = ev.linkage_id
                    JOIN entities c ON c.id = ev.concept_id
                    WHERE ev.entity_id = ?
                    """,
                    (eid,),
                ).fetchall()
                evidence[str(eid)] = [
                    {"linkage": r["linkage"], "concept": r["concept_name"],
                     "file": r["file"], "line": r["line"]}
                    for r in ev_rows
                ]
            out["evidence"] = evidence
        return out

    if explain:
        # The writer's own answer or none (bug-498's contract, above): the wait is bounded
        # (bug-634) and a writer busy past it is `WriterBusy`, `ok: false` to the caller, never
        # a snapshot answer (bsd-634 B1).
        with _daemon_bind(d, _q_part, wait_s=_read_writer_wait_s()) as st:
            return _run(st)
    return _read_with_fallback(d, _q_part, _run, private=True, writer_wait_s=0)


# `.py` paths of one watch flush sync together in groups of this many: `sync_files`
# re-walks the 5-10 MB tldr call graph once per call that touched a `.py` file, so one
# path a call would pay that walk per file (bug-500). Every other path is its own chunk.
_WATCH_FLUSH_PY_CHUNK = 8


def _flush_chunks(paths: "list[str]"):
    """The chunks one watch flush syncs, one `_store_lock` hold each (bug-500): every
    non-`.py` path alone, then the `.py` paths `_WATCH_FLUSH_PY_CHUNK` at a time.
    Chunks are independent: `sync_files` keys each path on its own entity row."""
    py: list[str] = []
    for p in paths:
        if p.lower().endswith(".py"):
            py.append(p)
        else:
            yield [p]
    for i in range(0, len(py), _WATCH_FLUSH_PY_CHUNK):
        yield py[i:i + _WATCH_FLUSH_PY_CHUNK]


def _sum_sync_reports(reports) -> dict:
    """Totals of one watch flush's per-root `sync_files` reports. A function so
    the vector-delete ACCUMULATION across roots is pinned, not only the line it
    feeds (ch-bsd r10 #m-1: mutant V16 dropped the sum and survived)."""
    tot = {"added": 0, "updated": 0, "purged": 0, "vector_delete_failed": 0,
           "cancelled": False}
    for r in reports:
        tot["added"] += r["added"]
        tot["updated"] += r["updated"]
        tot["purged"] += r["purged"]
        tot["vector_delete_failed"] += r.get("vector_delete_failed") or 0
        tot["cancelled"] = tot["cancelled"] or bool(r.get("cancelled"))
    return tot


def _watch_flush_line(n_paths: int, added: int, updated: int, purged: int,
                      tails: str, vec_failed: int) -> str:
    """The `rmxd.log` line for one watch flush. A function so the vector-
    delete count it carries is pinned by a test (ch-bsd r9 #s-2): the flush
    is the hot path bug-085 moved onto the batch helper."""
    vec_tail = f" vector_delete_FAILED={vec_failed}" if vec_failed else ""
    return (f"watch flush: paths={n_paths} +{added} ~{updated} -{purged}"
            f"{tails}{vec_tail}")


def _context_rerank_budget_s() -> float:
    """Seconds the context op's rerank may spend (`RMX_CONTEXT_RERANK_S`,
    default 3.0). Measured warm: ~0.1 s for 10 docs on the daemon's worker
    (ch-bsd r8); the hook's shared worker took 1.33 s for 10 (context.py)."""
    # `env_float` (ch-bsd 3.7 r6 #m-1, 2026-11-09): before r6 a typo was swallowed by a
    # bare `except ValueError` with no word; now it is the default plus one warning.
    v = env_float("RMX_CONTEXT_RERANK_S", 3.0, logger=__name__)
    return v if v > 0 else 3.0


def _op_context(d: Daemon, args: dict) -> dict:
    """Build a context bundle and return its rendered form. Read-side
    operations have to route through the daemon too because DuckDB blocks
    cross-process reads while another process holds the write lock."""
    from refmatrix.context import (annotate_items, build_context, render_json_spans,
                                   render_text_spans)
    ref = args["ref"]
    fmt = args.get("format", "text")
    linkages = args.get("linkages") or None
    max_entities = int(args.get("max_entities", 20))
    max_tokens = int(args.get("max_tokens", 4000))
    fuse = bool(args.get("fuse", False))
    strict = bool(args.get("strict", False))
    degree = int(args.get("degree", 0))
    include_sessions = bool(args.get("include_sessions", False))
    expand = int(args.get("expand", 0))
    hit_lines = args.get("hit_lines", "first")
    grep_backstop = bool(args.get("grep_backstop", True))
    entities_explicit = bool(args.get("entities_explicit", False))
    tokens_explicit = bool(args.get("tokens_explicit", False))
    # Bind the requested partition explicitly. build_context →
    # resolve_concept_ids filters by `self._partition_id`; without this the
    # op runs on the daemon's *ambient* partition, which drifts on a
    # long-lived multi-partition daemon (every memory op enters/exits a
    # `with_partition`). The result was anchor=None for valid concepts —
    # the "graph not coming up" bug. `partition` defaults to the daemon's
    # bound name so single-partition callers are unaffected.
    _ctx_part = args.get("partition") or d._st().home_partition
    # Same rerank stage `memory_recall` and `ann_search` carry. `context` was
    # symbolic-only, so a surface that already scored well on recall was
    # ordering purely by BM25. Resolved OUTSIDE the store lock: building the
    # reranker can spawn or connect to a worker, and that must not queue
    # behind an ingest holding the lock.
    # getattr, not attribute access: `_op_context` is called with lightweight
    # stub daemons in tests and by callers that never built the model
    # machinery. A read op must not hard-require the rerank stage to exist.
    _ctx_rr = None
    # Surfaced on the answer, not only in rmxd.log (ch-bsd r6 #s-2): the
    # answer is served unreranked, and a caller must be able to see that it
    # is — a ModelNotCached here is an operator action, not a log line.
    warnings: list[str] = []
    if getattr(d, "_maybe_rerank", None) and d._maybe_rerank(args):
        try:
            _ctx_rr = d._reranker()
            # Bounded per request (ch-bsd r8 #s-2). An over-budget pool is a
            # RerankSkipped, recorded on bundle.warnings, never a wait.
            if hasattr(_ctx_rr, "with_budget"):
                _ctx_rr = _ctx_rr.with_budget(_context_rerank_budget_s())
        except Exception as exc:
            d._log(f"context rerank unavailable: {exc!r}")
            warnings.append(f"rerank unavailable, answer is unreranked "
                            f"({type(exc).__name__}: {exc})")

    # Built on the READ path, as `describe` and `memory_get` are. The read
    # store is the SNAPSHOT, which trails the writer by the snapshot debounce
    # (RMX_SNAPSHOT_DEBOUNCE_MS), so a write made just before this call can be
    # missing from the answer (ch-bsd r9 #m-1). (ch-bsd r8
    # #s-2): `build_context` runs the rerank's model call, and on the writer
    # under `_store_lock` that call held every writer behind it — the
    # lock-holding wedge class of bug-085. `_read_with_fallback` takes the
    # writer lock only when no read store exists, and the budget above bounds
    # that case.
    def _build(rs):
        rr = _ctx_rr
        if rr is not None and rs is getattr(d, "store", None):
            # The read stores lack this partition (created inside the snapshot
            # debounce) or do not exist yet (boot), so this runs on the WRITER
            # under `_store_lock`. A rerank here held every writer behind it —
            # unbounded on a private worker, whose started pass is let finish
            # (ch-bsd r12 #s-3). Answer unreranked: the op's normal fallback
            # whenever a rerank is skipped, said on the answer.
            rr = None
            # Both causes named: this branch runs for a partition newer than
            # the snapshot AND at boot / when the snapshot will not open
            # (ch-bsd r13 #m-1); the store cannot tell which here.
            warnings.append("rerank skipped: no read snapshot had this partition "
                            "(created moments ago, or the snapshot is missing or "
                            "unreadable), so the answer came from the writer and "
                            "is unreranked")
        bundle = build_context(
            rs, ref,
            linkages=linkages,
            max_entities=max_entities,
            max_tokens=max_tokens,
            fuse=fuse,
            strict=strict,
            degree=degree,
            include_sessions=include_sessions,
            expand=expand,
            hit_lines=hit_lines,
            grep_backstop=grep_backstop,
            reranker=rr,
            _entities_explicit=entities_explicit,
            _tokens_explicit=tokens_explicit,
        )
        # Task 21.1 R11: the renderer RETURNS the byte spans of the items it names, and the
        # item rows' partition names are read here, on the store that served the bundle;
        # the CALLER emits the recall events (never this op, never under the writer lock).
        body, items = (render_json_spans(bundle) if fmt == "json"
                       else render_text_spans(bundle))
        return bundle, body, annotate_items(rs, items)
    # private: the build can spend up to the rerank budget inside `fn`, which
    # on the shared mirror would hold its single reader lock (ch-bsd r9 #b-2).
    bundle, body, items = _read_with_fallback(d, _ctx_part, _build, private=True,
                                              missing="raise")
    # bundle.warnings are IN the body (JSON `warnings`, text `# warning:`);
    # the op's own `warnings` carry only what the body cannot show (a
    # reranker that failed to construct). Merging both printed a score-time
    # degrade twice in text mode (ch-bsd r8 #m-2).
    # Self-heal: if the grep backstop fired (index missed, grep hit), fold the
    # hits into a protected `query/<ref>` concept so the next query hits the
    # index — and survives prune_noise. We hold the writer here (daemon); the
    # read-only replica/CLI path just displays the floor, never learns.
    grep_entries = bundle.groups.get("grep") or []
    from refmatrix import learn_switch as _ls_ctx
    if grep_backstop and grep_entries and _ls_ctx.learning_enabled(d.root):
        hits = []
        for ge in grep_entries:
            path = ge.entity.path
            if not path:
                continue
            for ln in (ge.lines or ([ge.line] if ge.line is not None else [])):
                hits.append({"file": path, "line": ln})
        if hits:
            try:
                # A best-effort write on a read's cli worker: bounded like a read's writer
                # wait (bug-634); a busy writer is `WriterBusy`, logged as skipped below.
                with _daemon_bind(d, wait_s=_read_writer_wait_s()):
                    _learn_grep_hits(d._st(), ref, hits, d._st().root.parent)
                d._request_snapshot()
            except Exception as exc:  # learning is best-effort; never fail a read
                d._log(f"context grep-learn skipped: {exc}")
    if warnings:
        return {"body": body, "warnings": warnings, "items": items}
    return {"body": body, "items": items}


def _op_describe(d: Daemon, args: dict) -> dict:
    """Full metadata dump for ONE entity: resolve the ref, then join every
    catalog fact about it. Read-only, so it runs on the read store like the
    other CLI reads (see `_op_memory_get` for the isolation rationale)."""
    ref = args.get("ref")
    if ref is None:
        raise ValueError("describe requires 'ref'")
    partition = args.get("partition") or d._st().home_partition
    kwargs = {
        "evidence_limit": int(args.get("evidence_limit", 20)),
        "edge_limit": int(args.get("edge_limit", 200)),
        "sibling_limit": int(args.get("sibling_limit", 200)),
        "include_vectors": bool(args.get("include_vectors", True)),
    }

    from refmatrix.graphread import describe_payload

    def _run(s):
        return describe_payload(s, str(ref), first=bool(args.get("first")), **kwargs)

    return _read_with_fallback(d, partition, _run)


def _memory_partition(d: "Daemon", args: dict) -> str:
    """Resolve which partition this memory op targets. Caller passes
    `partition` explicitly; absent, we fall back to the daemon's bound
    partition. The daemon binds for code-sync writes; memory ops
    normally land in `intuition` via explicit pass-through from the
    CLI, but we honor whatever the caller asked for."""
    return args.get("partition") or d._st().home_partition


def _op_memory_add(d: Daemon, args: dict) -> dict:
    """Upsert a memory entity + its sidecar content. ADR-0001 Phase B."""
    name = args["name"]
    content = args["content"]
    mtype = args.get("mtype") or "observation"
    tags = args.get("tags")
    metadata = args.get("metadata")
    protected = bool(args.get("protected", False))
    # `updated_at`: the content's authoring time (23.1 R11.3 item 2, task-hook-writes-queue,
    # 2026-11-24). The hook producers stamp it into the payload they both dial AND queue, so
    # whichever of the two lands second is skipped by `add_memory`'s guard. Absent = today.
    def _write() -> dict:
        eid = d._st().add_memory(
            name=name, content=content, mtype=mtype,
            tags=tags, metadata=metadata, protected=protected,
            updated_at=args.get("updated_at"),
        )
        return {"id": eid}

    with _daemon_bind(d, _memory_partition(d, args)):
        out = _keyed_write(d, args, _write)
    d._request_snapshot()
    return out


def _keyed_write(d: Daemon, args: dict, write: "Callable[[], dict]") -> dict:
    """THE helper every op in `KEYED_OPS` runs its write through (task 24.2 R8, d10, d10b).
    Called under `_store_lock`. With no `idempotency_key` in `args` it is `write()`.

    With one: inside ONE transaction, a key already recorded skips the effect and answers the
    recorded result with `replayed: true`; else the write runs and `Store.record_idempotency`
    inserts the key row in the SAME transaction, so after a crash "key present" means landed
    and "key absent" means safe to re-run. The key's `idempotency` event is appended to
    facts.log right after the commit, beside the effect's own events, so `rebuild_index_from_log`
    restores it. A key that cannot be recorded never undoes the write and is never silent: one
    `rmxd.log` line and `idempotency_warning` in the result, which the host lifts into the
    response's `warnings` (R8)."""
    key = args.get("idempotency_key")
    if not key:
        return write()
    st = d._st()
    verb_name = str(args.get("idempotency_verb") or "")
    rec = None
    with st.transaction():
        prior = st.recorded_idempotency(str(key))
        if prior is not None:
            return {**prior, "replayed": True}
        out = write()
        try:
            rec = st.record_idempotency(str(key), verb_name, out)
        except Exception as exc:  # noqa: BLE001 -- the effect stands; the miss is reported
            d._log(f"idempotency key {key!r} NOT recorded for {verb_name or '?'}: {exc!r}")
            d._fast_exit_if_invalidated(exc, "record_idempotency")
            return {**out, "idempotency_warning": f"key {key} not recorded: {exc}"}
    st._log_events([rec])
    return out


def _read_with_fallback(d: Daemon, partition: str, fn, *, private: bool = False,
                        missing: str = "empty",
                        writer_wait_s: "float | None" = None, writer: bool = True):
    """Run `fn(store)` against the fastest available read path, bound to
    `partition` for the whole of `fn`.

    Resolution: in-memory mirror → snapshot-file Store → the shared writer
    under `_store_lock`.

    The mirror is ONE shared Store and DuckDB connection, so `fn` runs under
    the mirror's use-lock, and the partition is bound INSIDE that same
    acquisition and restored after (ch-bsd r9 #b-1). A mirror that lacks the
    partition falls through to the snapshot file rather than answering from
    whatever partition it was last bound to.

    `private=True` skips the mirror: `fn` gets its own snapshot-file Store
    and connection. Use it for an op that may run long inside `fn` (the
    context op's rerank), which would otherwise hold the mirror's single
    reader lock against every other read (ch-bsd r9 #b-2).

    A partition the read stores lack is resolved against the WRITER (ch-bsd
    r10 #s-1): the snapshot Store's read-only fast path bound a missing name
    to id 1, so the op answered from the default partition under the
    requested name. Created inside the snapshot debounce → `fn` runs on the
    writer under `_store_lock`. Absent everywhere → `missing="empty"` (the
    default; a memory partition a fresh project never wrote is normal) runs
    `fn` bound to an id no row carries, so it sees zero rows;
    `missing="raise"` raises `ValueError("unknown partition ...")` (the
    context op: a typo'd `-p` must not read as "no matches").

    `writer_wait_s` bounds the wait for the writer lock wherever this would
    take it (None = wait). For an op that must not block — `ping`'s health
    check runs on every hub watchdog tick (bug-098) — pass 0: the writer is
    read only if its lock is free NOW, else `LookupError`. Never without the
    lock: binding the writer's partition unlocked is the bug-098 race.

    `writer=False` (task U1 L298 (3), 2026-11-26): the read never touches the writer or
    `_store_lock`, not even to ask whether the partition exists there. A partition the read
    stores lack, or no read store at all, is `LookupError`. The cue lookup's helper thread
    runs this way: it waited on the lock behind a held writer with only its reply bounded, one
    stuck thread per prompt (align-r11-13).
    """
    mirror = None if private else getattr(d, "_mem_mirror", None)
    ms = mirror.borrow() if mirror is not None else None
    if ms is not None:
        with mirror.acquire_use():
            row = None
            if partition is not None:
                row = ms._conn._duck.execute(
                    "SELECT id FROM partitions WHERE name=?", (partition,),
                ).fetchone()
            if partition is None or row is not None:
                prev = ms.binding()
                if partition is not None:
                    ms.rebind(Binding(partition, row[0]))
                try:
                    return fn(ms)
                finally:
                    ms.rebind(prev)
        d._log(f"read path: partition {partition!r} not in the mirror; "
               f"using the snapshot file")
    rs = d._open_read_store(partition, allow_mirror=False)
    if rs is not None:
        try:
            if partition is None or _has_partition(rs, partition):
                return fn(rs)
            if not writer:
                raise LookupError(f"partition {partition!r} is not in the read snapshot yet; "
                                  f"this read does not wait on the writer")
            # Checked under the writer lock below; if the writer lacks it too,
            # this already-open read store answers the empty case.
            with _daemon_bind(d, wait_s=writer_wait_s) as st:
                on_writer = _has_partition(st, partition)
            if not on_writer:
                if missing == "raise":
                    raise ValueError(f"unknown partition {partition!r}")
                d._log(f"read path: partition {partition!r} does not exist; "
                       f"answering empty")
                rs.rebind(Binding(partition, _NO_PARTITION_ID))
                return fn(rs)
            d._log(f"read path: partition {partition!r} is newer than the "
                   f"snapshot; reading the writer")
        finally:
            _close_read_store(d, rs)
    if not writer:
        raise LookupError("no read snapshot is open; this read does not wait on the writer")
    # Fallback: serialize under the write lock so the swap can't close
    # the connection mid-cursor. Held bound to home (bug-586 R2): a `partition=None` read
    # used to see whatever the last holder left bound.
    with _daemon_bind(d, wait_s=writer_wait_s) as st:
        if partition is not None and not _has_partition(st, partition):
            if missing == "raise":
                raise ValueError(f"unknown partition {partition!r}")
            # `with_partition` would CREATE the row: a read must not.
            prev = st.binding()
            st.rebind(Binding(partition, _NO_PARTITION_ID))
            try:
                return fn(st)
            finally:
                st.rebind(prev)
        if partition is None:
            return fn(st)
        with st.with_partition(partition):
            return fn(st)


# A partition id no row carries: a read bound to it sees nothing. Used for a
# partition that does not exist, instead of the read-only fast path's id 1
# (the default partition), which answered with another partition's rows
# (ch-bsd r10 #s-1).
_NO_PARTITION_ID = -1


def _close_read_store(d: Daemon, rs) -> None:
    """Close a read Store `_read_with_fallback` opened, and SAY a failed close (bug-538): it
    was `try: rs.close() except Exception: pass`, while `Store.close` swallowed its own steps,
    so a read whose store failed to close (a flush refused by the read-only snapshot, a
    connection that would not close) was said nowhere, on the path every in-host verb read
    and memory read takes since 0910-B1. Each failure is one `rmxd.log` line and one count in
    `d._read_close_failures`, which `stats` reports. The read's answer stands: the close runs
    after it."""
    errs: list = []
    try:
        rs.close()
        errs = list(getattr(rs, "close_errors", None) or [])
    except Exception as exc:  # noqa: BLE001 -- said and counted below
        errs = [f"close: {type(exc).__name__}: {exc}"]
    if errs:
        d._read_close_failures = int(getattr(d, "_read_close_failures", 0) or 0) + 1
        name = getattr(getattr(rs, "db_path", None), "name", "?")
        d._log(f"read store close failed ({name}): {'; '.join(errs)}")


def _has_partition(store, name: str) -> bool:
    return store._connect().execute(
        "SELECT 1 FROM partitions WHERE name=?", (name,)).fetchone() is not None


def _op_memory_get(d: Daemon, args: dict) -> dict:
    """Fetch a memory by name (active partition) or id (any partition).

    Routes through a dedicated read-only DuckDB connection
    (`_open_read_store`) so reads run concurrently with ingest writes
    AND with the periodic replica swap. The swap closes the WRITER
    connection; the reader has its own connection at the same slot
    and stays valid for the duration of the op."""
    target = args.get("name") if args.get("name") is not None else args.get("id")
    if target is None:
        raise ValueError("memory_get requires 'name' or 'id'")
    m = _read_with_fallback(
        d, _memory_partition(d, args),
        lambda s: s.get_memory(target),
    )
    return {"memory": m}


def _op_memory_iter(d: Daemon, args: dict) -> dict:
    """Stream memories in the active partition. Optional mtype + tags filter.
    See `_op_memory_get` for the read-isolation rationale."""
    mtype = args.get("mtype")
    limit = args.get("limit")
    tags = args.get("tags")
    tags_match = args.get("tags_match", "all")
    rows = _read_with_fallback(
        d, _memory_partition(d, args),
        lambda s: list(s.iter_memories(
            mtype=mtype, limit=limit, tags=tags, tags_match=tags_match)),
    )
    return {"rows": rows}


def _op_memory_search(d: Daemon, args: dict) -> dict:
    """Substring search over memory name + content, optional tags filter.
    Returns at most `limit` rows newest-first. See `_op_memory_get` for the
    read-isolation rationale."""
    query = args["query"]
    limit = int(args.get("limit", 20))
    tags = args.get("tags")
    tags_match = args.get("tags_match", "all")
    rows = _read_with_fallback(
        d, _memory_partition(d, args),
        lambda s: s.search_memories(
            query, limit=limit, tags=tags, tags_match=tags_match),
    )
    return {"rows": rows}


def _op_memory_recent(d: Daemon, args: dict) -> dict:
    """Phase C2: most recent memories within an optional `since_seconds`
    window, newest first, optional tags filter. Routed through the daemon so
    the in-process Store can't deadlock against the daemon's DuckDB write lock.
    See `_op_memory_get` for the read-isolation rationale."""
    since = args.get("since_seconds")
    limit = int(args.get("limit", 20))
    tags = args.get("tags")
    tags_match = args.get("tags_match", "all")
    rows = _read_with_fallback(
        d, _memory_partition(d, args),
        lambda s: s.recent_memories(
            since_seconds=since, limit=limit, tags=tags, tags_match=tags_match),
    )
    return {"rows": rows}


def _op_memory_forget(d: Daemon, args: dict) -> dict:
    """Delete a memory entity, its sidecar, and every entity_link it owns."""
    target = args.get("name") if args.get("name") is not None else args.get("id")
    if target is None:
        raise ValueError("memory_forget requires 'name' or 'id'")
    with _daemon_bind(d, _memory_partition(d, args)):
        failed0 = getattr(d._st(), "vector_delete_failures", 0)
        blocks0 = getattr(d._st(), "memory_blocks_purged", 0)
        ok = d._st().forget_memory(target)
        failed = getattr(d._st(), "vector_delete_failures", 0) - failed0
        blocks = getattr(d._st(), "memory_blocks_purged", 0) - blocks0
    d._request_snapshot()
    # the count leaves the daemon (ch-bsd r9 #s-2: a single forget dropped it);
    # so does the GMD block-node count (bug-302)
    return {"forgotten": ok, "vector_delete_failed": failed, "blocks_purged": blocks}


def _op_memory_retag(d: Daemon, args: dict) -> dict:
    """Mutate a memory's tags (add/remove/replace). Returns the new tags."""
    target = args.get("name") if args.get("name") is not None else args.get("id")
    if target is None:
        raise ValueError("memory_retag requires 'name' or 'id'")
    with _daemon_bind(d, _memory_partition(d, args)):
        new = d._st().retag_memory(
            target, add=args.get("add"), remove=args.get("remove"),
            replace=args.get("replace"),
        )
    d._request_snapshot()
    return {"tags": new}


def _op_memory_facets(d: Daemon, args: dict) -> dict:
    """Distinct mtypes + tags (with counts) for the UI filter dropdowns."""
    return _read_with_fallback(
        d, _memory_partition(d, args), lambda s: s.memory_facets())


def _op_memory_reclassify(d: Daemon, args: dict) -> dict:
    """Bulk-change memory mtype in a partition (selector: like/names/from_mtype)."""
    with _daemon_bind(d, _memory_partition(d, args)):
        res = d._st().reclassify_memories(
            to_mtype=args["to_mtype"], like=args.get("like"),
            names=args.get("names"), from_mtype=args.get("from_mtype"),
            dry_run=bool(args.get("dry_run")),
        )
    if not args.get("dry_run"):
        d._request_snapshot()
    return res


def _op_memory_clear_hashes(d: Daemon, args: dict) -> dict:
    """Clear the GMD content hash of the NAMED memory rows (`names`) in the caller's memory
    partition, so the next bridge re-ingests those files (task 26.5 AC-4 step 7 and AC-5,
    Q315 = a): `rmx memory organise` forces bug-213's sticky wrong-typed rows and the files a
    flat rollback moved back. A scoped write, never the partition-wide `clear_tracked_stamps`,
    so no derive verdict flips. Returns `{cleared, skipped, missing, partition}`."""
    names = args.get("names")
    if not isinstance(names, list):
        raise ValueError("memory_clear_hashes takes `names`, a list of memory row names")
    with _daemon_bind(d, _memory_partition(d, args)):
        res = d._st().clear_memory_gmd_hashes([str(n) for n in names])
    d._request_snapshot()
    return res


def _op_memory_dedup(d: Daemon, args: dict) -> dict:
    """Fold concept↔memory duplicate nodes in a partition (pre-0.7.6 debt), or,
    with `orphan_blocks`, ONLY purge the GMD block nodes whose memory/doc is
    gone (bug-302; `Store.purge_orphan_gmd_blocks`)."""
    with _daemon_bind(d, _memory_partition(d, args)):
        if args.get("orphan_blocks"):
            result = d._st().purge_orphan_gmd_blocks(dry_run=bool(args.get("dry_run")))
        else:
            result = d._st().fold_concept_dups(dry_run=bool(args.get("dry_run")))
    if not args.get("dry_run"):
        d._request_snapshot()
    return result


def _op_memory_bulk_forget(d: Daemon, args: dict) -> dict:
    """Bulk-delete memory rows by ids / names / mtypes (union semantics).

    Args:
        ids: list of entity-ids to forget (global; partition-agnostic).
        names: list of memory names to resolve within the active partition.
        mtypes: list of sidecar mtypes; every memory matching any of them
            in the active partition is purged. Drives the 271-card
            session-card cleanup on viascope (mtypes=[session-request,
            session-milestone]).
        dry_run: resolve the id set + per-mtype counts WITHOUT deleting.
        partition: override the daemon's bound partition (memory ops are
            usually scoped to `memory-<project>` even when the daemon
            owns the code-sync partition).

    Returns Store.bulk_forget_memories' shape: {forgotten, ids, by_mtype,
    dry_run}.
    """
    if (
        not args.get("ids")
        and not args.get("names")
        and not args.get("mtypes")
    ):
        raise ValueError(
            "memory_bulk_forget requires at least one of "
            "'ids', 'names', 'mtypes'"
        )
    dry_run = bool(args.get("dry_run"))
    with _daemon_bind(d, _memory_partition(d, args)):
        result = d._st().bulk_forget_memories(
            ids=args.get("ids"),
            names=args.get("names"),
            mtypes=args.get("mtypes"),
            dry_run=dry_run,
        )
    if not dry_run and result.get("forgotten", 0) > 0:
        d._request_snapshot()
    return result


def _op_memory_score(d: Daemon, args: dict) -> dict:
    """Phase B5: per-concept reinforcement signal. Returns the signed
    score (clamped to ±cap) plus the contributing concept_ids so the
    caller can render --explain."""
    name = args["concept"]
    halflife = args.get("halflife_days")
    cap = args.get("cap")
    explain = bool(args.get("explain", False))
    # On the READ path: this is a lock-free cli-pool op, and `with_partition`
    # on the WRITER without the lock re-bound the partition under whatever
    # write held it (bug-098).
    def _score(rs):
        cids = rs.resolve_concept_ids(name, strict=False)
        if not cids:
            return None
        scores = rs.reinforcement_scores(cids, halflife_days=halflife, cap=cap)
        components: list[dict] = []
        if explain:
            for cid in cids:
                components.extend({
                    "concept_id": cid,
                    **row,
                } for row in rs.reinforcement_components(
                    cid, halflife_days=halflife,
                ))
        return cids, scores, components

    got = _read_with_fallback(d, _memory_partition(d, args), _score)
    if got is None:
        return {"concept": name, "concept_ids": [], "signal": 0.0,
                "components": []}
    cids, scores, components = got
    return {
        "concept": name,
        "concept_ids": cids,
        "scores": scores,
        "signal": sum(scores.values()),
        "components": components,
    }


def _op_memory_link(d: Daemon, args: dict) -> dict:
    """Create a reinforces/contradicts/recalls/informs (or arbitrary
    DEFAULT_LINKAGES) edge from a memory entity to a concept entity.
    Auto-creates the concept by name if not already present so the
    typical add-memory + link flow stays single-step."""
    src = args.get("src_name") if args.get("src_name") is not None else args.get("src_id")
    if src is None:
        raise ValueError("memory_link requires 'src_name' or 'src_id'")
    linkage = args["linkage"]
    concept_name = args["concept"]
    weight = args.get("weight")
    with _daemon_bind(d, _memory_partition(d, args)):
        m = d._st().get_memory(src)
        if m is None:
            raise ValueError(f"no memory matching {src!r}")
        cid = d._st().add_concept(concept_name)
        d._st().link(linkage, cid, m["id"], weight=weight)
    d._request_snapshot()
    return {"src_id": m["id"], "concept_id": cid}


def _op_subject_upsert(d: Daemon, args: dict) -> dict:
    """Upsert a durable subject node (ADR-0002) in the memory partition."""
    label = args["label"]
    with _daemon_bind(d, _memory_partition(d, args)):
        rec = d._st().upsert_subject(label)
    d._request_snapshot()
    return rec


def _op_subject_link(d: Daemon, args: dict) -> dict:
    """File a leaf memory under a subject via a `part-of` edge."""
    leaf_id = int(args["leaf_id"])
    subject_id = int(args["subject_id"])
    with _daemon_bind(d, _memory_partition(d, args)):
        created = d._st().link_part_of(leaf_id, subject_id)
    d._request_snapshot()
    return {"linked": created}


MEMORY_COMPILE_INVOKERS = ("cli", "mcp", "hub")


def _op_memory_compile(d: Daemon, args: dict) -> dict:
    """Plan AND apply `memory compile` in the daemon — 19.4 R1's op half, built
    by task 26.6 (plan-26), 2026-11-09.

    Replaces `memory_compile_apply`, which took a plan the CLI had computed:
    with planning in the caller only a human at a terminal could compile, so
    the live subjects sat as compiled on 2026-07-31, junk labels and all. The
    hub (17.2's tick, when it lands) needs ONE call that does the whole run.
    The cost that kept planning out of the daemon — it reads the memory vector
    matrix, and a fat daemon is what jetsam kills — is bounded by the memory
    corpus (hundreds to low thousands of rows), not the code corpus.

    - `status=True` answers `{running, run}` from the single-flight record
      alone and NEVER takes `_store_lock`, so it answers during a compile.
    - SINGLE-FLIGHT per store: a call that arrives while one runs starts
      nothing and returns `{already_running: True, run_id, started_at}` without
      raising, so a caller that timed out and called again never queues a
      second compile behind the first (feedback_daemon_call_retries_multiply_
      timeouts). The record is claimed BEFORE the writer lock is requested, so
      a compile waiting for the lock already counts as running.
    - Plan and apply run inside ONE `_store_lock` + partition binding on the
      writer store: the apply files exactly the corpus the plan read (bug-098:
      a binding that moves under in-flight work writes the wrong partition).
    - `dry_run` (default True) plans only; `invoked_by` (cli|mcp|hub) is echoed
      in the result so a run says who started it.
    """
    from refmatrix import consolidate

    if args.get("status"):
        # Kept for a caller that still asks this op; the verb asks
        # `memory_compile_status`, which the dispatcher serves on the cli pool.
        return _op_memory_compile_status(d, args)
    part = _memory_partition(d, args)
    invoked_by = str(args.get("invoked_by") or "cli")
    if invoked_by not in MEMORY_COMPILE_INVOKERS:
        raise ValueError(f"memory_compile: invoked_by must be one of "
                         f"{'|'.join(MEMORY_COMPILE_INVOKERS)}, got {invoked_by!r}")
    scope = str(args.get("scope") or consolidate.DEFAULT_SCOPE)
    if scope not in consolidate.SCOPES:
        raise ValueError(f"memory_compile: scope must be one of "
                         f"{'|'.join(consolidate.SCOPES)}, got {scope!r}")
    dry_run = bool(args.get("dry_run", True))
    params = {k: args[k] for k in consolidate.COMPILE_PARAMS if args.get(k) is not None}
    with d._compile_flight_lock:
        if d._compile_run is not None:
            cur = d._compile_run
            return {"already_running": True, "run_id": cur["run_id"],
                    "started_at": cur["started_at"], "scope": cur["scope"],
                    "invoked_by": cur["invoked_by"], "dry_run": cur["dry_run"]}
        run = {"run_id": uuid.uuid4().hex[:12], "started_at": time.time(),
               "scope": scope, "invoked_by": invoked_by, "dry_run": dry_run,
               "partition": part}
        d._compile_run = run
    try:
        d._log(f"memory-compile start run={run['run_id']} scope={scope} "
               f"dry_run={dry_run} invoked_by={invoked_by} partition={part}")
        with _daemon_bind(d, part):
            result = consolidate.run_compile(
                d._st(), scope=scope, dry_run=dry_run,
                prune=bool(args.get("prune", True)), **params)
        if not dry_run:
            d._request_snapshot()
        d._log(f"memory-compile done run={run['run_id']} applied={result['applied']} "
               f"subjects={len(result['subjects'])} linked={result['linked']} "
               f"unlinked={result['unlinked']} stale_new={result['stale_new']} "
               f"stale_unmarked={result['stale_unmarked']} "
               f"stale_total={result['stale_total']}"
               + (f" stamp_error={result['stamp_error']}"
                  if result.get("stamp_error") else ""))
    except Exception as exc:
        d._log(f"memory-compile failed run={run['run_id']}: {type(exc).__name__}: {exc}")
        raise
    finally:
        with d._compile_flight_lock:
            d._compile_run = None
    return {**result, "invoked_by": invoked_by, "run_id": run["run_id"],
            "started_at": run["started_at"], "partition": part}


def _op_memory_compile_status(d: Daemon, args: dict) -> dict:
    """Is a memory compile running? `{running, run, partition}` from the
    single-flight record alone; NEVER takes `_store_lock`.

    Its own op, in `CLI_OPS`, because of where the dispatcher sends it, not
    what it does (26.6 r1 remedy #rm-status-route, ch-bsd 26.6 r1 #m-1,
    2026-11-10): as `memory_compile status=True` it was lock-free but routed to
    the bg pool, so it queued behind up to 12 bulk jobs (a reingest, a bridge)
    and timed out — the moment someone asks "is a compile running" is the
    moment the bg pool is busy."""
    part = _memory_partition(d, args)
    with d._compile_flight_lock:
        run = dict(d._compile_run) if d._compile_run else None
    return {"running": run is not None, "run": run, "partition": part}


def _names_for(store, ids: list) -> dict:
    """`{entity_id: name}` for the given ids — the map `--gmd` links against."""
    if not ids:
        return {}
    out: dict = {}
    con = store._read()
    for start in range(0, len(ids), 500):
        chunk = ids[start:start + 500]
        ph = ",".join("?" * len(chunk))
        for r in con.execute(
            f"SELECT id, name FROM entities WHERE id IN ({ph})", chunk,
        ).fetchall():
            out[str(int(r[0]))] = str(r[1])
    return out


def _op_memory_brief(d: Daemon, args: dict) -> dict:
    """Derive coverage briefs; optionally persist them as memory rows.

    DERIVATION IS A READ and runs on the read path, not under the writer lock.
    It decodes a couple of linkage fragments and runs two small SQL queries.
    The two plan-derived classes need a `memory compile` plan. `compile=True`
    builds it HERE, with `consolidate.compile_memories` at its default knobs
    (exclusions: `brief.EXCLUDE_MTYPES`, so the brief's own rows stay out),
    inside the same read closure the briefs derive in, so plan and briefs read
    one snapshot and nothing but the switch crosses the wire (T0.5 R5.3, ch-bsd
    plan-8 r5 #s-4, 2026-11-19: before it the CLI planned in its own process and
    shipped the plan, so only the CLI reached `corroborated` / `singleton`). It
    is a read, not the `memory_compile` op, which plans AND applies under
    `_store_lock`. A caller-built plan may still arrive as DATA (`plan`);
    `plan` with `compile` is refused. `scope` (default `memory`) names the
    compile corpus every detector reads, and it must match the plan's
    (26.6 r1 remedy #rm-one-corpus / #rm-stale-refs, 2026-11-10).

    `save=True` is the only write, and it takes `_store_lock` — one memory row
    per brief in the `brief/<class>` namespace, so a brief is recallable by
    every surface that already reads memories.
    """
    from refmatrix import brief as brief_mod

    part = _memory_partition(d, args)
    kw = {k: args[k] for k in
          ("min_members", "min_dates", "min_mentions", "classes", "scope")
          if args.get(k) is not None}
    compiling = bool(args.get("compile"))
    if compiling and args.get("plan") is not None:
        # The verb refuses this first; the op refuses it too, for any other caller.
        raise ValueError("memory_brief: `plan` and `compile` are exclusive; pass one, "
                         "not both")
    if args.get("plan") is not None:
        kw["plan"] = args["plan"]
    # ONE read closure for both the derivation and the id->name map `--gmd`
    # links evidence against (ch-bsd r2 #b-2-r2d). Two separate
    # `_read_with_fallback` calls worked but took the writer lock TWICE in the
    # pre-first-snapshot boot window — the window plan-4 and plan-5 spent five
    # rounds on — and could see two different snapshots, so an evidence id
    # could resolve against a newer catalog than the brief was derived from
    # (ch-bsd r3, answer to Q2).
    def _derive(s):
        run_kw = kw
        if compiling:
            from refmatrix.consolidate import DEFAULT_SCOPE, compile_memories
            # The brief's own output never enters its plan (26.6 one corpus;
            # bsd-t05 confirm #b-1-r2, L189, 2026-11-19: at default exclusions
            # a save-then-brief planned over its 15 saved `brief/*` rows).
            # `brief.EXCLUDE_MTYPES` IS consolidate's defaults plus `brief`,
            # `brief/*`: the union, defined once in brief.py.
            run_kw = {**kw, "plan": compile_memories(
                s, scope=kw.get("scope", DEFAULT_SCOPE),
                exclude_mtypes=brief_mod.EXCLUDE_MTYPES)}
        # The plan's unembedded rows reach the brief stats through
        # `compile_briefs` (skipped_by["unembedded"]), the one place both plan
        # sources pass, so they are counted once (bsd-t05 r1 #b-1, 2026-11-19).
        res = brief_mod.compile_briefs(s, **run_kw)
        bs = res.get("briefs") or []
        ids = sorted({int(e) for b in bs
                      for e in (b.as_dict() if hasattr(b, "as_dict") else b
                                ).get("evidence") or []})
        return res, _names_for(s, ids)

    # The clustering pass takes seconds, and the detectors alone 651 ms on a copy of the live
    # catalog: on the shared mirror either would hold the one reader lock against every other
    # read, so the brief gets its own snapshot Store (`private`, ch-bsd r9 #b-2's mechanism;
    # bsd-267 B1: every read op at 250 ms or more, LIVE_COPY_MS in
    # tests/test_read_path_partition_and_budget.py). One call (bsd-t05 r1 #m-1).
    result, names = _read_with_fallback(d, part, _derive, private=True)
    briefs = result.get("briefs") or []
    payload = {
        "briefs": [b.as_dict() if hasattr(b, "as_dict") else b for b in briefs],
        "names": names,
        "stats": result.get("stats", {}),
        "params": result.get("params", {}),
        "saved": 0,
    }
    if not args.get("save"):
        return payload

    saved = 0
    with _daemon_bind(d, part) as st:
        for b in briefs:
            rec = b.as_dict() if hasattr(b, "as_dict") else b
            st.add_memory(
                f"brief-{rec['class']}-{rec['label']}",
                rec["finding"],
                mtype=rec["mtype"],
                tags=["brief", rec["class"]],
                metadata={"evidence": rec["evidence"], **rec.get("detail", {})},
            )
            saved += 1
    d._request_snapshot()
    payload["saved"] = saved
    return payload


def _op_subject_list(d: Daemon, args: dict) -> dict:
    """Subject nodes with leaf counts (read-routed)."""
    rows = _read_with_fallback(
        d, _memory_partition(d, args), lambda s: s.list_subjects())
    return {"rows": rows}


def _op_subject_leaves(d: Daemon, args: dict) -> dict:
    """The memories filed under a subject (read-routed)."""
    target = args["subject"]
    rows = _read_with_fallback(
        d, _memory_partition(d, args), lambda s: s.subject_leaves(target))
    return {"rows": rows}


def _op_memory_index_graph(d: Daemon, args: dict) -> dict:
    """Task 26.7 (19.3 R5, save-state's path): the memory index graph of the memory partition
    -- subjects, the no-line set, curated-inbound, type counts, entity ids -- read over its own
    snapshot Store (`private`): it held the mirror's one reader lock for about 2.3 s on a copy
    of the live catalog, stalling every other mirror read on each save-state (bsd-267 B1). A
    thin adapter over THE function the bridge calls in-daemon over the writer store
    (`memory_index.graph_from_store`, bsd-267-early B1 and contracts)."""
    from refmatrix import memory_index
    return _read_with_fallback(d, _memory_partition(d, args), memory_index.graph_from_store,
                               private=True)


def _bridge_index_graph(d: Daemon, partition: str) -> dict:
    """The graph the bridge's index write renders from (19.3 R5 / 19.4 R2, bsd-267-early B1):
    read through `memory_index.graph_from_store` over the WRITER store under `_store_lock`,
    after the batch's last memory write, so it sees what the batch just wrote. Never the
    replica, the mirror, `search.cached_replica`, `Store(read_only=True)` or a `daemon.call`
    to this daemon: each lags the write by the snapshot tick (`RMX_SNAPSHOT_DEBOUNCE_MS`)."""
    from refmatrix import memory_index
    with _daemon_bind(d, partition):
        return memory_index.graph_from_store(d._st())


def _op_stop(d: Daemon, args: dict) -> dict:
    d._stop = True
    return {"stopping": True}


def _op_repair_entities(d: Daemon, args: dict) -> dict:
    """In-band entities rebuild (`rmx repair-index --entities`). Under the
    writer lock; clears `repair.needed` on success. If the store is already
    invalidated (a fatal fired), DuckDB refuses every statement until the
    process restarts — restart the daemon and boot runs the repair."""
    from refmatrix.store import RepairAbort
    try:
        with _daemon_bind(d):
            rep = d.store.rebuild_entities_indexes()
    except RepairAbort as e:
        # RAISE: `_handle` answers ok:false with this message (no fast-exit
        # needle in it). Returning an ok:false dict was wrapped in ok:true and
        # the CLI printed success (ch-bsd plan-4 r1 #b-1).
        raise RepairAbort(f"repair aborted: {e}") from e
    repair_marker_path(d.root).unlink(missing_ok=True)
    d._repair_needed = None
    d._log(f"repaired entities (op) rows={rep['rows']} indexes={rep['indexes']}")
    d._request_snapshot()
    return rep


def _op_repair_fragments(d: Daemon, args: dict) -> dict:
    """In-band bitmap fragment repair (`rmx repair-index --fragments`, bug-105).

    Moves every fragment bit into its entity's partition, restores bits that exist only
    in `entity_links`, and drops bits whose entity is gone, writing those to a manifest
    under `<store>/backups/` first. `dry_run` (default True) reports and changes nothing.
    Under the writer lock; a real repair requests a snapshot so readers see it."""
    dry_run = bool(args.get("dry_run", True))
    with _daemon_bind(d):
        rep = d.store.repair_fragments(dry_run=dry_run,
                                       manifest_dir=d.root / "backups")
    d._log(f"repair_fragments dry_run={dry_run} moved={rep['moved']} "
           f"added_from_links={rep['added_from_links']} "
           f"dropped_dead={rep['dropped_dead']} "
           f"dropped_dead_concept={rep['dropped_dead_concept']} "
           f"links_skipped={rep['links_skipped']} "
           f"links_dead_concept={rep['links_dead_concept']} "
           f"links_dead_entity={rep['links_dead_entity']} unread_dirs={rep['unread_dirs']} "
           f"manifest={rep['manifest']}")
    if not dry_run and rep["rows_changed"]:
        d._request_snapshot()
    return rep


def _op_replica_refresh(d: Daemon, args: dict) -> dict:
    """Force an immediate snapshot of primary → replica .duckdb file."""
    result = d._refresh_replica_now()
    d._request_snapshot()
    return result


def _op_replica_relink(d: Daemon, args: dict) -> dict:
    """Re-point `read_only.duckdb` at the true reader (non-writer) slot.

    Deliberately does NOT take `_store_lock`: `_refresh_read_only_link`
    only touches the symlink (derived from `store.db_path`), so this is
    safe to run even while the daemon is mid-operation. It's the recovery
    op a replica reader calls after hitting a lock conflict because the
    symlink had transiently drifted onto the writer slot."""
    d._refresh_read_only_link()
    reader = d._reader_slot()
    return {"ok": True, "reader_slot": reader,
            "reader_path": str(d._replica_file(reader))}


def _op_replica_audit(d: Daemon, args: dict) -> dict:
    """Drift detector: per-table row diff + entity collision counts across
    both rotation slots. Runs INSIDE the daemon because DuckDB refuses any
    other in-process connection to the writer-locked slot file. We borrow
    the store's existing writer connection (its main DB is the writer
    slot) and ATTACH the other slot read-only on it for the comparison."""
    from refmatrix import replica_merge as rm
    if d.store is None:
        return {"enabled": False, "reason": "the daemon has no store open"}
    a_path = d._replica_file("A")
    b_path = d._replica_file("B")
    if not (a_path.exists() and b_path.exists()):
        return {"enabled": True, "ok": False,
                "error": f"missing slot file: a_exists={a_path.exists()} "
                         f"b_exists={b_path.exists()}"}
    # Hold the store lock so the refresh thread can't swap slots or
    # close the reader file out from under our ATTACH mid-audit. The audit needs the WRITER's
    # connection, so a busy writer is answered as such, never waited on with no bound (bug-634).
    try:
        with _daemon_bind(d, wait_s=_read_writer_wait_s()):
            writer_slot = d._writer_slot_from_store() or d._active_slot or "A"
            reader_slot = "B" if writer_slot == "A" else "A"
            reader_path = d._replica_file(reader_slot)
            try:
                report = rm.audit_via_writer(
                    d.store._connect()._duck,
                    writer_slot=writer_slot,
                    reader_path=reader_path,
                    reader_slot=reader_slot,
                )
            except Exception as exc:
                return {"enabled": True, "ok": False, "error": f"audit: {exc!r}"}
    except WriterBusy as exc:   # raised only by the bounded acquire: the body catches its own
        return {"enabled": True, "ok": False, "error": f"busy: {exc}"}
    report["enabled"] = True
    report["ok"] = True
    return report


def _reopen_writer_after_merge(d: Daemon, slot: str, where: str) -> "str | None":
    """Every `_op_replica_merge` exit reopens the writer here (bug-113): the
    merge closes the writer, and an exit that does not reopen it leaves the
    live slot unlocked (ch-bsd bug-110 r1 #s-1). Delegates to THE reopen
    (`Daemon._reopen_writer`) and, when that fails, to THE writer-lost exit
    (`Daemon._writer_lost`), which does not return. Returns None on success;
    the error string is reached only where `_writer_lost` is replaced (tests)."""
    try:
        d._reopen_writer(slot)
    except Exception as exc:
        d._writer_lost(f"replica merge ({where}): writer reopen on slot {slot} "
                       f"failed: {exc!r}")
        return f"writer reopen on slot {slot} FAILED ({exc!r}); daemon exiting for respawn"
    return None


def _op_replica_merge(d: Daemon, args: dict) -> dict:
    """Merge slots A and B into one canonical catalog and atomically install
    it on both slots. Drift recovery for unlogged-write data loss.

    Args:
        dry_run: build the merge plan + counts without writing the catalog.

    Holds `_store_lock` (writer + readers blocked) for the whole merge.
    Drains in-flight read-replica connections via `_swap_gate` before
    closing the writer. On success: writer reopens on slot A, reader
    symlink repoints at slot B, both offset files point at the
    end-of-log byte position the merge captured."""
    from refmatrix import replica_merge as rm
    import shutil as _shutil

    if d.store is None:
        return {"enabled": False, "reason": "the daemon has no store open"}
    dry_run = bool(args.get("dry_run"))
    # Both paths close the writer and reopen a new Store (the dry run included), so both are
    # refused while a cooperative ingest is in flight (0930-B2, L525), before the lock: a
    # merge queued behind a parked job ran inside its yield and swapped the writer under it.
    refused = _writer_swap_refusal(d, "replica merge" + (" --dry-run" if dry_run else ""))
    if refused:
        return {"enabled": True, "ok": False, "refused": True, "error": refused}

    a_path = d._replica_file("A")
    b_path = d._replica_file("B")
    if not (a_path.exists() and b_path.exists()):
        return {"enabled": True, "ok": False,
                "error": f"missing slot file: a_exists={a_path.exists()} "
                         f"b_exists={b_path.exists()}"}

    t0 = time.monotonic()

    # Both dry-run and real merge have to close the writer first, because
    # the merge SQL opens fresh connections to BOTH slot files and DuckDB
    # refuses an in-process second connection (read-only or otherwise) to
    # the file the writer's lock is held on.

    # Drain readers via the swap gate, take the store lock for the
    # duration, close the writer, do the merge on a temp file. For real
    # merge: swap into both slots. For dry-run: discard temp.
    with d._swap_gate:
        wait_start = time.monotonic()
        while d._read_inflight > 0 and (time.monotonic() - wait_start) < 30.0:
            d._swap_gate.wait(timeout=5.0)
        if d._read_inflight > 0:
            return {"enabled": True, "ok": False,
                    "error": f"readers still in flight ({d._read_inflight}) "
                             f"after 30s; aborting merge"}

    with _daemon_bind(d):
        # An ingest registered between the check above and this hold has not resolved the
        # writer yet, or is in a yield: asked again under the lock, so none slips through.
        refused = _writer_swap_refusal(d, "replica merge" + (" --dry-run" if dry_run else ""))
        if refused:
            return {"enabled": True, "ok": False, "refused": True, "error": refused}
        # 1. Quiesce writer.
        try:
            d.store._connect().execute("CHECKPOINT")
            d.store.flush_fragments()
        except Exception as exc:
            return {"enabled": True, "ok": False,
                    "error": f"pre-merge checkpoint: {exc!r}"}

        # Snapshot log end-offset BEFORE we close the writer so the post-
        # merge offset reset reflects the on-disk state baked into the
        # merged catalog.
        try:
            log_end_offset = (
                d.store.log_path.stat().st_size
                if d.store.log_path.exists() else 0
            )
        except OSError:
            log_end_offset = 0

        prev_writer = d._writer_slot_from_store() or d._active_slot or "A"

        try:
            Daemon._force_close_store(d.store)
        except Exception:
            pass

        # Move any reader symlinks off the slots BEFORE we overwrite them.
        # The merged file will sit on both slots; we re-link to B once the
        # store has reopened on A.
        tmp_link = d.root / "read_only.duckdb"
        try:
            if tmp_link.exists() or tmp_link.is_symlink():
                tmp_link.unlink()
        except OSError as exc:
            d._log(f"merge: unlink read_only.duckdb: {exc!r}")

        # 2. Build merged catalog at a temp path. dry_run still writes the
        # file (it's the only way to get accurate counts) — we just delete
        # it before reopening the writer.
        tmp_target = d.root / "catalog.merge.tmp.duckdb"
        try:
            # bug-113: `dry_run` was never passed, so a dry run built the
            # whole merge on disk. merge_slots closes every connection it
            # opened and removes a half-built target on any error.
            report = rm.merge_slots(a_path, b_path, tmp_target, dry_run=dry_run)
            # Entities moved to a fresh id are named in the reply and the log,
            # never silent (bug-216 remedy B2c, bug-227): their vectors stay on
            # the old id until `rmx embed` re-embeds them (the merge marks both
            # ids unembedded).
            _moved = report.get("fresh_moved") or []
            # Every other id `vector_rows` names is one a NAME-LOSER vacated --
            # A's (r4) or B's (r5 S1, ruling L101): `vector_rows` holds exactly
            # the moves' two ids and those, so the vacated set is the rows' ids
            # minus the moved ones. (r4 intersected with `a_losers`, which never
            # named a B loser's id.)
            _moved_ids = {int(i) for pair in _moved for i in pair}
            _vacated = sorted({int(i) for _p, _k, i in (report.get("vector_rows") or [])}
                              - _moved_ids)
            if _moved or _vacated:
                parts = []
                if _moved:
                    parts.append(f"{len(_moved)} entity id(s) moved to a fresh id: "
                                 + ", ".join(f"{o}->{n}" for o, n in _moved))
                if _vacated:
                    parts.append(f"{len(_vacated)} id(s) a name-loser vacated: "
                                 + ", ".join(str(i) for i in _vacated))
                report["re_embed"] = (
                    "; ".join(parts) + " — their vectors were not moved (stale rows are "
                    "deleted on a real merge); run `rmx embed` to re-embed them")
                d._log(f"replica merge{' (dry run)' if dry_run else ''}: {report['re_embed']}")
        except Exception as exc:
            err = f"merge build: {exc!r}"
            rerr = _reopen_writer_after_merge(d, prev_writer, "merge build failed")
            if rerr:
                err += f"; {rerr}"
            return {"enabled": True, "ok": False, "error": err}

        if dry_run:
            # Nothing was written; reopen the prior writer slot.
            rerr = _reopen_writer_after_merge(d, prev_writer, "dry run")
            if rerr:
                return {"enabled": True, "ok": False, "error": f"dry_run reopen: {rerr}"}
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            report["enabled"] = True
            report["ok"] = True
            report["dry_run"] = True
            report["writer_slot"] = prev_writer
            report["reader_slot"] = "B" if prev_writer == "A" else "A"
            report["log_end_offset"] = log_end_offset
            report["elapsed_ms_total"] = elapsed_ms
            return report

        # 3. Atomic swap: replace BOTH slots with the merged file. Use
        # os.replace for atomicity within a filesystem. Drop stale .wal
        # files on both slots so DuckDB sees a clean snapshot.
        installed_a = False
        swap_failed: "dict | None" = None
        try:
            for slot in ("A", "B"):
                slot_path = d._replica_file(slot)
                wal_path = slot_path.with_name(slot_path.name + ".wal")
                if wal_path.exists():
                    try:
                        wal_path.unlink()
                    except OSError as exc:
                        d._log(f"merge: unlink {wal_path.name}: {exc!r}")
                if slot == "A":
                    # First slot uses os.replace from the temp file.
                    os.replace(tmp_target, slot_path)
                    installed_a = True
                else:
                    # Second slot gets a fresh copy of the now-installed A.
                    _shutil.copy2(d._replica_file("A"), slot_path)
            # Reset both offset markers to the post-merge log end-offset.
            d._write_slot_offset("A", log_end_offset)
            d._write_slot_offset("B", log_end_offset)
            # Promote A as writer.
            d._active_marker().write_text("A")
            d._active_slot = "A"
        except Exception as exc:
            # ch-bsd r1 b-2: this exit returned with the writer force-closed.
            d._log(f"merge: swap failed: {exc!r}")
            if installed_a:
                # A holds the merge; B is a partial copy. Remove B so the
                # rotation slot repair re-clones it from A, and make A the
                # writer it now is.
                b_slot = d._replica_file("B")
                for leftover in (b_slot, b_slot.with_name(b_slot.name + ".wal")):
                    try:
                        leftover.unlink()
                    except FileNotFoundError:
                        pass
                    except OSError as uexc:
                        d._log(f"merge: swap failed: unlink partial {leftover.name}: {uexc!r}")
                try:
                    d._write_slot_offset("A", log_end_offset)
                    d._active_marker().write_text("A")
                except OSError as mexc:
                    d._log(f"merge: swap failed: promote A: {mexc!r}")
                reopen_slot = "A"
            else:
                try:
                    tmp_target.unlink()
                except FileNotFoundError:
                    pass
                except OSError as uexc:
                    d._log(f"merge: swap failed: unlink {tmp_target.name}: {uexc!r}")
                reopen_slot = prev_writer
            err = f"swap: {exc!r}"
            rerr = _reopen_writer_after_merge(d, reopen_slot, "swap failed")
            if rerr:
                err += f"; {rerr}"
            elif installed_a:
                # Re-clone B now, under the same lock (ch-bsd r2 m-r2-5), so
                # merge/audit and the reader link do not wait for a restart.
                try:
                    d._repair_missing_slot_locked("A", "B")
                except SlotRepairError as rexc:
                    # ch-bsd r3 m-r3-3: say WHICH stage failed
                    d._log(f"merge: swap failed: B repair failed at the {rexc.stage} stage: "
                           f"{rexc!r}")
                    if rexc.stage == "clone":
                        err += (f"; catalog.B.duckdb is missing and its re-clone failed "
                                f"({rexc.__cause__!r}): restart the daemon to re-clone it from A")
                    else:
                        err += (f"; the writer reopen on A after re-cloning B failed "
                                f"({rexc.__cause__!r})")
                    if d.store is None or getattr(d.store, "_conn", None) is None:
                        rerr = _reopen_writer_after_merge(d, "A", "B repair failed")
                        if rerr:
                            err += f"; {rerr}"
            swap_failed = {"enabled": True, "ok": False, "error": err,
                           "_compact": installed_a and d.store is not None
                           and getattr(d.store, "_conn", None) is not None}

        if swap_failed is None:
            # 4. Reopen writer on slot A; 5. point the read replica at B.
            rerr = _reopen_writer_after_merge(d, "A", "post-merge")
            if rerr:
                return {"enabled": True, "ok": False, "error": f"post-merge reopen: {rerr}"}
            # 6. Vectors of both ids of every fresh-id move (bug-216 remedy r3
            # M1, ruling L97). AFTER the swap -- the merged catalog is installed
            # on both slots and the writer reopened on it -- and still under
            # `_store_lock`, so no embed interleaves. A failure here does NOT
            # undo the merge (the catalog merge is committed and installed): it
            # is named in the reply (`vector_delete_error`, which the CLI turns
            # into a non-zero exit) and logged; the ids stay marked unembedded,
            # so `rmx embed` rewrites them.
            _vrows = report.get("vector_rows") or []
            if _vrows:
                vres = d.store.drop_vector_rows(_vrows)
                report["vectors_deleted"] = vres
                d._log(f"replica merge: deleted {vres['deleted']} vector row(s) whose owner "
                       f"changed ({len(_vrows)} (partition, kind, id) row(s) named) in "
                       f"{vres['tables']} table(s)")
                if vres["errors"]:
                    report["vector_delete_error"] = (
                        "the catalog merge IS committed and installed, but deleting the "
                        "moved ids' vectors failed: " + "; ".join(vres["errors"])
                        + " — a dense read may return the wrong entity for those ids "
                        "until `rmx embed` re-embeds them")
                    d._log(f"replica merge: {report['vector_delete_error']}")

    if swap_failed is not None:
        # ch-bsd r3 m-r3-1: once A holds the merge and the writer is open on it,
        # the store IS post-merge whatever the swap did to B — so facts.log is
        # re-snapshotted exactly as on success, or a rebuild from the log drops
        # the rows the merge recovered. (Outside `_store_lock`: the compaction
        # takes it itself.)
        if swap_failed.pop("_compact"):
            try:
                d._compact_factslog_if_needed(force=True)
            except Exception as cexc:
                d._log(f"merge: swap failed: facts.log snapshot of the merged A failed: {cexc!r}")
                swap_failed["error"] += (f"; facts.log snapshot of the merged catalog failed "
                                         f"({cexc!r}): a rebuild from the log would drop the "
                                         "merged rows until it is compacted")
        else:
            swap_failed.pop("_compact", None)
        return swap_failed

    # merge_slots wrote the union with direct SQL — zero log events — so
    # facts.log still describes a pre-merge slot. Snapshot it from the merged
    # catalog (also resets both slot offsets to the fresh EOF).
    d._compact_factslog_if_needed(force=True)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    report["enabled"] = True
    report["ok"] = True
    report["dry_run"] = False
    report["writer_slot"] = "A"
    report["reader_slot"] = "B"
    report["log_end_offset"] = log_end_offset
    report["elapsed_ms_total"] = elapsed_ms
    return report


def _op_replica_status(d: Daemon, args: dict) -> dict:
    """Report rotation state: writer + reader slots, file paths + sizes,
    last-refresh timestamp + latency, refresh-thread liveness."""
    enabled = d.store is not None
    # Authoritative writer = the slot the store is actually open on;
    # the `active` marker can drift behind a swap that failed to persist.
    active = (d._writer_slot_from_store()
              or getattr(d, "_active_slot", None)
              or d._read_active_slot())
    inactive = "B" if active == "A" else "A"
    a_path = d._replica_file("A")
    b_path = d._replica_file("B")
    return {
        "enabled": enabled,
        "writer_slot": active,
        "reader_slot": inactive,
        "writer_path": str(d._replica_file(active)),
        "reader_path": str(d._replica_file(inactive)),
        "a_size": a_path.stat().st_size if a_path.exists() else 0,
        "b_size": b_path.stat().st_size if b_path.exists() else 0,
        "a_exists": a_path.exists(),
        "b_exists": b_path.exists(),
        "refresh_thread": (
            (_rt := getattr(d, "_replica_thread", None)) is not None
            and _rt.is_alive()
        ),
        "last": d._replica_last,
    }


def _op_embed(d: Daemon, args: dict) -> dict:
    """Run a batch embedding pass. Walks `Store.pending_embeddings` for
    the given kinds (or all if None), extracts text per kind, embeds in
    a single sentence-transformers call, upserts vectors via Lance, and
    stamps `entities.vectors_updated_at` for the touched rows.

    Args:
        kinds: optional list of entity kinds to embed.
            Default: ["code", "doc", "concept", "memory"].
        limit: cap rows per call so the daemon stays responsive
            (default 256). Caller iterates if more pending.
        rebuild: if True, ignore the `vectors_updated_at` filter and
            re-embed every row of the selected kinds.

    Routes through bg_pool (CPU-heavy under the model). Honors
    cooperative shutdown via `d._shutdown_event`."""
    # Once the stop began, `_model_client` refuses to build a model client (bug-272), so
    # no embedder is asked for: phase 2 of the locked op returns `cancelled` with the
    # pending row count before it would touch one.
    # (The op's own stop signal, as in phase 2: `d` may be any object carrying
    # `_shutdown_event` and `_embedder`, not only a Daemon.)
    emb = None
    if not d._shutdown_event.is_set():
        try:
            emb = d._embedder()
        except ImportError as exc:
            return {"ok": False, "error": f"dense extra not installed: {exc}"}
    from refmatrix import embedder as embmod

    kinds = args.get("kinds") or ["code", "doc", "concept", "memory"]
    limit = int(args.get("limit") or 256)
    rebuild = bool(args.get("rebuild"))
    # Honor a caller-specified partition so embed lands in the same slot
    # ann_search will later read from. Without this, vectors land in the
    # daemon's bound startup partition regardless of `-p` and memory
    # recall returns zero hits even after a "successful" rebuild.
    partition = args.get("partition") or d._st().home_partition

    # One embed op at a time, on a lock of its OWN (ch-bsd r10 #m-1). Since the
    # encode moved outside `_store_lock`, two concurrent ops (save-state's drain
    # beside `rmx embed`) selected the SAME pending rows and the shared worker
    # encoded them twice. Writers are not behind this lock; only other embeds.
    with _embed_serial(d):
        return _op_embed_locked(d, args, emb, embmod, kinds, limit, rebuild,
                                partition)


_EMBED_SERIAL_GUARD = threading.Lock()


def _embed_serial(d) -> "threading.Lock":
    """The daemon's embed-op lock, created on first use: `_op_embed` also runs
    on the CLI's bare `Daemon(root)` and on test shells."""
    lk = getattr(d, "_embed_serial_lock", None)
    if lk is None:
        with _EMBED_SERIAL_GUARD:
            lk = getattr(d, "_embed_serial_lock", None)
            if lk is None:
                lk = threading.Lock()
                d._embed_serial_lock = lk
    return lk


def _op_embed_locked(d, args, emb, embmod, kinds, limit, rebuild,
                     partition) -> dict:
    with _daemon_bind(d, partition):
        if rebuild:
            # `pending_embeddings` already skips current rows; for a
            # rebuild we ask the catalog directly so the WHERE clause
            # matches every row of the selected kinds.
            con = d._st()._connect()
            in_list = ",".join("?" * len(kinds))
            rows = con.execute(
                f"SELECT id, kind, name FROM entities "
                f"WHERE partition_id = ? AND kind IN ({in_list}) "
                f"ORDER BY id LIMIT ?",
                [d._st().partition_id, *kinds, limit],
            ).fetchall()
            rows = [(r[0], r[1], r[2]) for r in rows]
        else:
            rows = d._st().pending_embeddings(kinds=kinds, limit=limit)

        if not rows:
            return {"embedded": 0, "remaining": 0, "kinds": kinds}

        # Per-kind grouping so we upsert into the right Lance dataset.
        # Reset first so `degraded` describes THIS batch: the extraction can
        # fall back to an entity's name when its memory_content sidecar is
        # missing or its coref resolutions fail to apply, and that produces a
        # confident-looking vector for the wrong text. The count rides back on
        # the result so the CLI can say it out loud (task 6.1, 2026-09-16).
        embmod.reset_degraded()
        triples = embmod.extract_batch(d.store, rows)
        degraded = embmod.degraded_report()
        if not triples:
            return {"embedded": 0, "remaining": 0, "skipped_empty": len(rows),
                    "degraded": degraded}

        # The rows' clocks as of extraction: phase 3 writes a vector only for
        # a row that did not change while the model ran.
        eids0 = [t[0] for t in triples]
        in_e = ",".join("?" * len(eids0))
        seen_at = dict(d._st()._connect().execute(
            f"SELECT id, updated_at FROM entities WHERE id IN ({in_e})", eids0,
        ).fetchall())

    # Phase 2 — the model, OUTSIDE `_store_lock` (ch-bsd r9 #s-1): a 256-text
    # encode on a busy shared worker held every writer behind it, the
    # lock-holding wedge class of bug-085. Single batch encode keeps the model
    # warm and amortizes the tokenizer cost.
    if d._shutdown_event.is_set():
        # `degraded` rides on the cancel return too, as on `skipped_empty`: the
        # batch was extracted, so its fallback count is real and a caller
        # summing degraded rows across calls must not lose it (ch-bsd plan-6
        # r1 #m-2; task T0.4 R4.6).
        return {"embedded": 0, "remaining": len(rows), "cancelled": True,
                "degraded": degraded}
    vectors = emb.embed_texts([t for (_eid, _k, t) in triples])

    # Phase 3 — write back under the lock, skipping any row edited (or
    # deleted) while the model ran: stamping it would mark a vector of the
    # OLD text current. It stays pending and the next pass embeds it.
    with _daemon_bind(d, partition):
        now_at = dict(d._st()._connect().execute(
            f"SELECT id, updated_at FROM entities WHERE id IN ({in_e})", eids0,
        ).fetchall())
        keep = [i for i, t in enumerate(triples)
                if t[0] in now_at and now_at[t[0]] == seen_at.get(t[0])]
        changed = len(triples) - len(keep)
        embedded = 0
        by_kind: dict[str, list[int]] = {}
        for idx in keep:
            by_kind.setdefault(triples[idx][1], []).append(idx)
        for kind, idxs in by_kind.items():
            eids = [triples[i][0] for i in idxs]
            sub = vectors[idxs]
            d._st().upsert_vector(eids, sub, kind=kind, dim=emb.dim)
            embedded += len(eids)
        # A REAL count, not `len(pending_embeddings(limit=1))` — that was
        # 0-or-1 by construction and every "N left" surface printed it
        # (ch-bsd r1 #b-1).
        remaining = d._st().pending_embeddings_count(kinds=kinds)
    if changed:
        d._log(f"embed: {changed} row(s) changed while encoding; left pending")

    d._request_snapshot()
    return {
        "embedded": embedded,
        "remaining": remaining,
        "kinds": kinds,
        "dim": emb.dim,
        "model": emb.model_name,
        "degraded": degraded,
        "changed_while_encoding": changed,
    }


def _op_embed_gc(d: Daemon, args: dict) -> dict:
    """Drop lance vectors whose entity_id is absent from the catalog for
    the (partition, kind) pair. Pairs with `forget` / `purge` ops that
    delete catalog rows without touching the dense layer."""
    try:
        emb = d._embedder()
    except ImportError as exc:
        return {"ok": False, "error": f"dense extra not installed: {exc}"}

    kinds = args.get("kinds")
    if kinds is not None and not isinstance(kinds, list):
        kinds = list(kinds)
    dry_run = bool(args.get("dry_run"))
    partition = args.get("partition") or d._st().home_partition

    with _daemon_bind(d, partition):
        result = d._st().gc_vectors(
            kinds=kinds, dim=emb.dim, dry_run=dry_run,
        )
    if not dry_run:
        d._request_snapshot()
    return {"by_kind": result, "partition": partition, "dim": emb.dim}


def _prefilter_enabled(args: dict) -> bool:
    """Cull the dense candidate pool with the query's own concepts. Per-call
    `prefilter` arg wins; otherwise RMX_RECALL_PREFILTER (default off until
    measured)."""
    want = args.get("prefilter")
    if want is not None:
        return bool(want)
    return os.environ.get("RMX_RECALL_PREFILTER", "0") not in (
        "0", "false", "False")


def _op_promote_edges(d: "Daemon", args: dict) -> dict:
    """Promote recurring STM co-occurrence into durable LTM `co-occurs` edges.

    A write op, so it runs under `_store_lock` on the single writer — the same
    control point every other mutation goes through. Defaults to dry_run: the
    caller has to ask to mutate the graph.
    """
    from refmatrix.promote import promote_focus_edges

    dry_run = args.get("dry_run")
    dry_run = True if dry_run is None else bool(dry_run)
    partition = args.get("partition") or d._st().home_partition
    with _daemon_bind(d, partition):
        res = promote_focus_edges(
            d.store, d.root,
            session=args.get("session"),
            threshold=args.get("threshold"),
            max_edges=int(args.get("max_edges") or 200),
            dry_run=dry_run,
        )
    if not dry_run and res.get("promoted"):
        d._request_snapshot()
    # The pair list can be long; the caller asked for a count plus a sample.
    sample = int(args.get("sample") or 20)
    res["pairs"] = res.get("pairs", [])[:sample]
    return res


def _apply_rerank_safe(d: "Daemon", query: str, docs, k: int,
                       warnings: "list[str] | None" = None):
    """Run the cross-encoder stage, or return None to keep retrieval order.

    Every failure mode degrades rather than raises: no [dense] extra, a
    worker that died twice, a model that will not load. Reranking is a
    precision refinement on an answer we already have — it must never be
    the reason a recall returns nothing.

    A degrade is also appended to `warnings`, which the op returns beside its
    hits (ch-bsd r7 #s-1): the log line alone left a ModelNotCached — an
    operator action — invisible to every caller of `memory_recall` and
    `ann_search`.
    """
    def _warn(msg: str) -> None:
        d._log(msg)
        if warnings is not None:
            warnings.append(msg)

    from refmatrix.reranker import apply_rerank

    scored, untexted, tail = docs
    if not scored:
        # Worth a line. Without it, "rerank is enabled" is unfalsifiable from
        # the logs: a partition whose rows have no extractable body silently
        # returns retrieval order forever and looks identical to rerank being
        # off. Cheap -- it fires only when the whole shortlist was untexted.
        d._log(
            f"rerank skipped: no extractable text in the shortlist "
            f"({len(untexted)} untexted, {len(tail)} beyond pool)"
        )
        return None
    try:
        rr = d._reranker()
    except ImportError as exc:
        _warn(f"rerank skipped (dense extra missing): {exc}; hits unreranked")
        return None
    except Exception as exc:
        _warn(f"rerank skipped (reranker unavailable, {type(exc).__name__}: {exc}); "
              f"hits unreranked")
        return None
    try:
        return apply_rerank(rr, query, scored, untexted, tail, k=k)
    except Exception as exc:
        if _is_missing_extra(exc):
            # The import now fails in the WORKER, on first real use, not in the
            # daemon's `_reranker()` probe (ch-bsd r12 #m-1): same operator
            # action, same words.
            _warn(f"rerank skipped (dense extra missing): {exc}; hits unreranked")
        else:
            _warn(f"rerank failed ({type(exc).__name__}: {exc}); hits unreranked")
        return None


def _is_missing_extra(exc: BaseException) -> bool:
    """A worker-side import failure: the [dense] extra is not installed."""
    return isinstance(exc, ImportError) or (
        type(exc).__name__ == "WorkerError"
        and ("ModuleNotFoundError" in str(exc) or "ImportError" in str(exc)))


def _op_ann_search(d: Daemon, args: dict) -> dict:
    """Dense ANN search via Lance. Accepts either a precomputed
    `vector` (list of floats) or a `query` string that gets embedded
    server-side. Returns `[{id, distance}, ...]` ascending by L2.

    Args:
        query: text to embed and search by.
        vector: alternative — caller supplies the vector directly.
        k: top-k (default 20).
        kinds: optional filter (default: all kinds in the partition).
        partition: override the daemon Store's bound partition for
            this read. Memory recall sets partition='intuition' so a
            daemon bound to its project partition can still serve hybrid
            memory queries. Lance datasets live at
            `<root>/vectors/<partition>/<kind>.lance` so the read
            crosses partition without touching the bound store.
    """
    try:
        emb = d._embedder()
    except ImportError as exc:
        return {"ok": False, "error": f"dense extra not installed: {exc}"}
    from refmatrix.recall import ann_search
    query = args.get("query")
    rerank = None
    if d._maybe_rerank(args) and query:
        def rerank(q, docs, k, warnings):
            return _apply_rerank_safe(d, q, docs, k, warnings=warnings)
    # ONE algorithm (task 3.7 #fam-graph-read-recall): `recall.ann_search` is also
    # what the `rmx_graph` dense action runs in-process when no daemon exists.
    # The store is resolved INSIDE `_store_lock` (remedy r1 R-RM1): `d._st()` read
    # before the lock could see a store mid-swap. Exempt from `_daemon_bind` (bug-586 R2):
    # it hands the lock to `recall.ann_search`, which embeds and reranks OUTSIDE it. With no
    # `partition` the read is home's: home is not read here (that would touch the store
    # before the lock), but whoever frees `_store_lock` leaves the writer bound to home
    # (`_daemon_bind` unbinds before it releases, the yield installs home first, R3). That
    # holds for the writer in place when the lock is freed; a writer swapped inside a yield
    # would come back bound to the job's partition, so no swap runs during a cooperative
    # ingest (`_writer_swap_refusal`, 0930-B2) and a new writer opens bound to home. The lock
    # is handed bounded (`_BoundedLock`, bug-634); past the bound the same search runs on the
    # read snapshot (private, never the writer) with `busy` on the reply, as every other
    # moved read answers (bug-703). The query is embedded once, here, for both legs.
    vector = args.get("vector")
    if vector is None and query:
        vector = emb.embed_texts([query])[0]
    common = dict(query=query, vector=vector, k=int(args.get("k") or 20),
                  kinds=args.get("kinds"), partition=args.get("partition"), rerank=rerank,
                  log=d._log)
    lock = _BoundedLock(d._store_lock)
    try:
        return ann_search(d._st, emb, lock=lock, **common)
    except WriterBusy:
        if lock.entered:
            raise
    busy = (f"the writer was busy past {lock.waited:.3g}s; ann_search answered from the read "
            f"snapshot, which lags the writer")
    try:
        out = _read_with_fallback(d, args.get("partition"),
                                  lambda rs: ann_search(rs, emb, lock=None, **common),
                                  private=True, writer=False)
    except LookupError as exc:
        raise WriterBusy(f"the writer is busy past {lock.waited:.3g}s and the read snapshot "
                         f"cannot answer ann_search: {exc}") from None
    # `warnings` too: the verb's dense hits and `rmx search-dense` print the reply's warnings.
    out["busy"] = busy
    out.setdefault("warnings", []).append(busy)
    return out


# The precomputed-query stand-in lives in recall.py now (task 3.7): the `graph_recall`
# op and the verb's no-daemon recall embed before any store is opened through it too.
from refmatrix.recall import PrecomputedQuery as _PrecomputedQuery  # noqa: E402


def _op_graph_recall(d: Daemon, args: dict) -> dict:
    """`rmx recall`'s algorithm, server-side (task 3.7 #fam-graph-read-recall, r1 B2):
    `recall.graph_recall` — the bitmap pre-filter, pure dense by default, `hybrid_recall`
    when `symbolic` ids are given, the symbolic-only fallback — with NO rerank and NO BM25
    fusion (that is `memory_recall`, a different contract). The CLI used to run this in
    its own process with its own `Embedder()`.

    The model call happens FIRST, outside any lock (ch-bsd r9 #s-1); the ranking reads a
    READ store bound to the requested partition (`_read_with_fallback`, the bug-098
    pattern: mirror → snapshot file → the writer only under `_store_lock`). An unknown
    partition raises rather than answering from another one."""
    from refmatrix import discovery, recall as recall_mod
    query = args.get("query")
    no_dense = bool(args.get("no_dense"))
    try:
        emb = recall_mod.prepare_graph_recall_embedder(d._embedder, query,
                                                       no_dense=no_dense)
    except ImportError as exc:
        return {"ok": False, "error": f"dense extra not installed: {exc}"}
    symbolic = args.get("symbolic")
    # The daemon's bound partition from its own attribute, never an unlocked store
    # read (remedy r1 R-RM2); the Store's default when the daemon was started unbound.
    partition = (args.get("partition") or d.partition or os.environ.get("RMX_PARTITION")
                 or discovery.store_name(d.root))
    return _read_with_fallback(
        d, partition,
        lambda s: recall_mod.graph_recall(
            s, emb, query=query, k=int(args.get("k") or 10), kinds=args.get("kinds"),
            concept=args.get("concept"), symbolic=[int(x) for x in symbolic] if symbolic
            else None, no_dense=no_dense),
        private=True, missing="raise")


def _op_memory_recall(d: Daemon, args: dict) -> dict:
    """Hybrid memory recall: dense ANN ⊕ symbolic content_rank, RRF-fused —
    the lexical side the pure-dense `ann_search` op lacks. `fuse=False` falls
    back to pure dense. Reads on the daemon's read path bound to the requested
    memory partition, so content_rank (DuckDB, partition-scoped) and the Lance
    ANN both target it, off the writer lock (bug-626). Not always: `_read_with_fallback`
    still falls back to the writer under `_store_lock`, with no wait bound, when the
    snapshot lacks the partition (the debounce window after it is created) and when no
    read store opens; a read there can wait behind a long write (bug-633, open; bsd-0931
    S1). Fused hits carry an RRF `score` (higher = better); dense hits carry the raw L2
    `distance`."""
    try:
        emb = d._embedder()
    except ImportError as exc:
        return {"ok": False, "error": f"dense extra not installed: {exc}"}
    query = args.get("query")
    if not query:
        return {"ok": False, "error": "need 'query' text"}
    k = int(args.get("k") or 20)
    kinds = args.get("kinds")
    fuse = args.get("fuse", True)
    partition = _memory_partition(d, args)

    from refmatrix.recall import dense_recall, hybrid_memory_recall

    want_rerank = d._maybe_rerank(args)
    from refmatrix.reranker import DEFAULT_POOL_MULT, MAX_POOL
    retrieve_k = min(max(k, k * DEFAULT_POOL_MULT), MAX_POOL) if want_rerank else k

    # Resolve the dense candidate cull BEFORE taking the lock. It reads the
    # concept index, which does not need the writer, and holding _store_lock
    # across it puts every other op behind a query-shaped lookup.
    _cand = None
    if _prefilter_enabled(args):
        from refmatrix.recall import concept_prefilter
        try:
            # A READ store, not the writer: binding the writer's partition
            # without the lock re-bound it under a write in flight (bug-098).
            _cand = _read_with_fallback(
                d, partition, lambda rs: concept_prefilter(rs, query))
        except Exception as exc:
            d._log(f"concept prefilter skipped: {exc!r}")

    # Task U1 L280 (2): the hook's prompt recall asks for the concept ids of its prompt's gate
    # terms (`cue_terms`), resolved on the read store this op already reads, outside the lock;
    # they ride back in the reply for the caller's recall events only. A failure is returned,
    # not raised: the recall itself is unaffected, and the caller counts it.
    # It runs on its own thread WHILE the query is embedded (`CueLookup`), so it adds about
    # nothing to the op's latency (AC-13).
    cue_job = None
    if args.get("cue_terms"):
        from refmatrix.use_observations import CueLookup, cue_ids
        terms = list(args["cue_terms"])
        # L298 (3): the helper thread reads the mirror / snapshot only, never `_store_lock`;
        # a snapshot without the partition is a `cue_error` within the budget, and the
        # thread ends.
        cue_job = CueLookup(lambda: _read_with_fallback(d, partition,
                                                        lambda rs: cue_ids(rs, terms),
                                                        writer=False))

    # The model call happens HERE, outside the lock (ch-bsd r9 #s-1).
    q_emb = _PrecomputedQuery(emb, query, emb.embed_texts([query]))
    # L291 (8) S3: the wait is min(the cap or its knob, the caller's remaining budget).
    if cue_job:
        from refmatrix.use_observations import cue_lookup_timeout
        cue_reply: dict = cue_job.reply(timeout=cue_lookup_timeout(args.get("cue_timeout_s")))
    else:
        cue_reply = {}
    # bug-300 R3 (2026-11-23): a fused recall whose symbolic leg returned
    # nothing says so on BOTH returns below; the verb, CLI and MCP pass
    # `warnings` through.
    fuse_warnings: list[str] = []

    # bug-626 (2026-12-07): the search, the rerank docs and the item meta are READS, on the
    # daemon's own read path (`_read_with_fallback`, private: its own snapshot-file Store, as
    # `snapshot_read` and `context` run), not the writer under `_store_lock`, except where
    # `_read_with_fallback` itself falls back to the writer with no wait bound: a partition
    # the snapshot lacks, or no read store at all (bug-633, open; bsd-0931 S1). Under the lock
    # this op waited on whatever write held the store, on a cli-pool worker it kept after its
    # caller left: on 0.93.0 the mod's prompt recall (the verb in the host, where no replica
    # leg runs) answered 503 at its 5 s deadline on 30 of 81 prompts in the live query.log of
    # 2026-12-06/07 (19 in this op, 11 in a `snapshot_read` queued behind the blocked cli
    # workers; `rmxd.log` dropped reads up to 105 s past their deadline), while the CLI's
    # lock-free replica leg answered the same query in 2.1-2.3 s and this op did not answer in
    # 30 s (rmx-master, paired, load 6). The read lags the writer by the snapshot debounce,
    # as every replica-served recall always has.
    def _search(rs) -> dict:
        if fuse:
            got = hybrid_memory_recall(
                rs, q_emb, query, k=retrieve_k, kinds=kinds,
                candidate_ids=_cand, warnings=fuse_warnings)
        else:
            got = dense_recall(rs, q_emb, query, k=retrieve_k, kinds=kinds,
                               candidate_ids=_cand)
        rdocs = None
        if want_rerank:
            from refmatrix.reranker import collect_rerank_docs
            try:
                rdocs = collect_rerank_docs(rs, got, k=k)
            except Exception as exc:
                d._log(f"rerank doc collect failed: {exc!r}")
                rdocs = None
        # Task 21.1 R10/R11: each hit carries its row's name, catalog kind, partition NAME
        # and mtype, so the caller's ONE emission site can log a `retrieved` event for every
        # hit (the hook's payload drops session/* rows, the retrieval does not) without a
        # per-hit round trip. One read query, the partition read from the row itself.
        return {"hits": got, "docs": rdocs,
                "meta": rs.item_meta([int(eid) for eid, _ in got])}

    found = _read_with_fallback(d, partition, _search, private=True)
    hits, docs, meta = found["hits"], found["docs"], found["meta"]

    from refmatrix.context import apply_item_meta

    def _m(hits_out: list) -> list:
        # THE item-meta merge, shared with the CLI's replica path and `annotate_items`
        # (21.1 ch-bsd r1 #s5, 2026-10-19: three hand-rolled copies became one).
        return apply_item_meta(hits_out, meta)

    rr_warnings: list[str] = []
    if want_rerank and docs is not None:
        reranked = _apply_rerank_safe(d, query, docs, k, warnings=rr_warnings)
        if reranked is not None:
            res = {"hits": _m([{"id": eid, "score": sc, "fused": bool(fuse),
                                "reranked": True} for eid, sc in reranked]), **cue_reply}
            if fuse_warnings:
                res["warnings"] = list(fuse_warnings)
            return res

    hits = hits[:k]
    if fuse:
        out = {"hits": _m([{"id": eid, "score": sc, "fused": True} for eid, sc in hits])}
    else:
        out = {"hits": _m([{"id": eid, "distance": dist} for eid, dist in hits])}
    out.update(cue_reply)
    if fuse_warnings or rr_warnings:
        out["warnings"] = fuse_warnings + rr_warnings
    return out


def _edge_ends(st: "Store", args: dict) -> "tuple[int, int]":
    """`(concept_id, entity_id)` for a link op: ids when the caller sent them
    (`_DaemonWriter.link`), else the NAMES `concept` / `entity` resolved on the writer,
    under the caller's lock (task 3.7 remedy r1 R-S1: the verbs used to resolve names on
    the lagging snapshot, so add-then-link failed). An unknown name raises ValueError."""
    if args.get("concept_id") is not None and args.get("entity_id") is not None:
        return int(args["concept_id"]), int(args["entity_id"])
    part = args.get("partition") or st.home_partition
    return (_concept_id_by_name(st, args.get("concept"), part),
            _entity_id_by_name(st, args.get("entity"), part))


def _concept_id_by_name(st: "Store", name: "str | None", part: str) -> int:
    """`name`'s concept id in the partition `_daemon_bind` bound, named `part` in the error
    (bug-586 R1: daemon.py never reads the binding's name off the Store)."""
    e = st.resolve_entity(str(name)) if name else None
    if e is None or e.kind != "concept":
        raise ValueError(f"no concept named {name!r} in partition {part!r}")
    return int(e.id)


def _entity_id_by_name(st: "Store", name: "str | None", part: str) -> int:
    e = st.resolve_entity(str(name)) if name else None
    if e is None:
        raise ValueError(f"no entity named {name!r} in partition {part!r}")
    return int(e.id)


def _op_link(d: Daemon, args: dict) -> dict:
    """Create a typed concept->entity edge. Routes `rmx link` through the
    daemon so the catalog write-lock stays single-owner. Takes ids or names."""
    with _daemon_bind(d, args.get("partition")):
        cid, eid = _edge_ends(d._st(), args)
        created = d._st().link(
            args["linkage"], cid, eid,
            weight=args.get("weight"), protect=bool(args.get("protect", False)),
        )
    d._request_snapshot()
    return {"created": bool(created)}


def _op_unlink(d: Daemon, args: dict) -> dict:
    """Remove a typed concept->entity edge (`rmx unlink`)."""
    with _daemon_bind(d, args.get("partition")):
        cid, eid = _edge_ends(d._st(), args)
        removed = d._st().unlink(args["linkage"], cid, eid)
    d._request_snapshot()
    return {"unlinked": bool(removed)}


def _op_link_canon(d: Daemon, args: dict) -> dict:
    """Wire a local concept to a canonical hub in another partition
    (`rmx canon link`). The canon-partition Store opened inside link_canon
    is same-process as the daemon, so DuckDB permits the second connection
    (the lock conflict is only cross-process)."""
    with _daemon_bind(d, args.get("partition")):
        # The local concept by id or by NAME, resolved under the writer (task 3.7
        # remedy r1 R-S1).
        local = (int(args["local_concept_id"]) if args.get("local_concept_id") is not None
                 else _concept_id_by_name(d._st(), args.get("concept"),
                                          args.get("partition") or d._st().home_partition))
        canon_id = d._st().link_canon(
            local, args["canon_partition"], args["canon_concept_name"],
        )
    d._request_snapshot()
    return {"canon_id": canon_id}


def _op_save_query(d: Daemon, args: dict) -> dict:
    """Persist a named saved query (`rmx save-query`)."""
    with _daemon_bind(d, args.get("partition")):
        d._st().save_query(args["name"], args["body"])
    d._request_snapshot()
    return {"saved": True, "name": args["name"]}


def _op_rebuild_index(d: Daemon, args: dict) -> dict:
    """Replay facts.log into the daemon's own catalog (wipe + rebuild) —
    the same machinery the daemon runs on startup repair, held under the
    write lock so nothing races the rebuild."""
    with _daemon_bind(d):
        result = d._st().rebuild_index_from_log()
    d._request_snapshot()
    return {"result": result}


def _op_pagerank(d: Daemon, args: dict) -> dict:
    """Recompute the global PageRank prior for a partition and persist it to
    the `pagerank` sidecar (stage 2 of scan-prompt ranking). Heavy-ish offline
    compute → bg_pool. Binds the requested partition explicitly so it doesn't
    run on the daemon's ambient (drifting) partition."""
    from refmatrix import pagerank as pr_mod
    part = args.get("partition") or d._st().home_partition
    damping = float(args.get("damping", 0.85))
    link_weight = float(args.get("link_weight", 2.0))
    max_iter = int(args.get("max_iter", 100))
    topn = int(args.get("top", 10))
    # Read the graph under the lock...
    with _daemon_bind(d, part):
        adj = pr_mod.build_adjacency(d._st(), link_weight=link_weight)
    # ...but run the CPU-bound power iteration OUTSIDE the store lock. The
    # vectorized path releases the GIL during the matvec, so the daemon stays
    # responsive to pings while computing — otherwise a multi-second hold makes
    # the hub watchdog think the daemon is dead and SIGKILL-restart it mid-op.
    raw = pr_mod.pagerank(adj, damping=damping, max_iter=max_iter)
    n = len(raw)
    scores = {nid: score * n for nid, score in raw.items()}
    # ...then write + resolve top names under the lock again.
    with _daemon_bind(d, part):
        written = pr_mod.store_scores(d._st(), scores)
        # Stamp AFTER the scores are written, inside the same lock (task
        # 15.4). Before this, pagerank was one of three passes that derived
        # state and recorded nothing, so a partition carrying one `gmd` row
        # answered for a graph four passes had touched. The power iteration
        # above runs outside the lock and can raise; a stamp placed earlier
        # would claim a derive that never landed.
        _stamp_pass(d._st(), "pagerank")
        con = d._st()._connect()
        top_named = []
        for eid, score in sorted(scores.items(), key=lambda kv: -kv[1])[:topn]:
            r = con.execute(
                "SELECT name, kind FROM entities WHERE id = ?", (int(eid),),
            ).fetchone()
            top_named.append({
                "id": int(eid), "name": r[0] if r else str(eid),
                "kind": r[1] if r else "?", "ratio": round(score, 3)})
    d._request_snapshot()
    return {"partition": part, "nodes": written, "top": top_named}


OPS: dict[str, Callable[[Daemon, dict], Any]] = {
    "ping": _op_ping,
    "pagerank_compute": _op_pagerank,
    "enqueue": _op_enqueue,
    "flush_queue": _op_flush_queue,
    "flush_queue_async": _op_flush_queue_async,
    "sync_files": _op_sync_files,
    "sync_since": _op_sync_since,
    "ingest_path": _op_ingest_path,
    "ingest_path_start": _op_ingest_path_start,
    "ingest_gmd": _op_ingest_gmd,
    "ingest_gmd_start": _op_ingest_gmd_start,
    "ingest_gmd_status": _op_ingest_gmd_status,
    "embed_start": _op_embed_start,
    "mem_mirror_status": _op_mem_mirror_status,
    "prestage_hashes": _op_prestage_hashes,
    "context": _op_context,
    "describe": _op_describe,
    "query": _op_query,
    "grep_indexed": _op_grep_indexed,
    "learn_from_grep": _op_learn_from_grep,
    "upsert_entity": _op_upsert_entity,
    "add_concept": _op_add_concept,
    "add_linkage_type": _op_add_linkage_type,
    "link": _op_link,
    "unlink": _op_unlink,
    "link_canon": _op_link_canon,
    "save_query": _op_save_query,
    "rebuild_index": _op_rebuild_index,
    "top_concepts": _op_top_concepts,
    "partition_add": _op_partition_add,
    "partition_audit": _op_partition_audit,
    "partition_drop": _op_partition_drop,
    "partition_list": _op_partition_list,
    "partition_rename": _op_partition_rename,
    "partition_merge": _op_partition_merge,
    "prune_noise": _op_prune_noise,
    "set_flag": _op_set_flag,
    "forget": _op_forget,
    "untrack": _op_untrack,
    "clear_tracked_stamps": _op_clear_tracked_stamps,
    "derive_status": _op_derive_status,
    "derive_history": _op_derive_history,
    "derive_stamp": _op_derive_stamp,
    "derive_unstamp": _op_derive_unstamp,
    "compile_pairs": _op_compile_pairs,
    "coref_link": _op_coref_link,
    "denotes_link": _op_denotes_link,
    "merge_verb_aliases": _op_merge_verb_aliases,
    "vacuum": _op_vacuum,
    "stats": _op_stats,
    "checkpoint": _op_checkpoint,
    "snapshot": _op_snapshot,
    "compact_factslog": _op_compact_factslog,
    "replica_refresh": _op_replica_refresh,
    "replica_status": _op_replica_status,
    "replica_relink": _op_replica_relink,
    "replica_audit": _op_replica_audit,
    "replica_merge": _op_replica_merge,
    "embed": _op_embed,
    "embed_gc": _op_embed_gc,
    "ann_search": _op_ann_search,
    "graph_recall": _op_graph_recall,
    "memory_recall": _op_memory_recall,
    "promote_edges": _op_promote_edges,
    "memory_add": _op_memory_add,
    "memory_get": _op_memory_get,
    "memory_iter": _op_memory_iter,
    "memory_search": _op_memory_search,
    "memory_recent": _op_memory_recent,
    "memory_forget": _op_memory_forget,
    "memory_retag": _op_memory_retag,
    "memory_facets": _op_memory_facets,
    "memory_reclassify": _op_memory_reclassify,
    "memory_clear_hashes": _op_memory_clear_hashes,
    "memory_dedup": _op_memory_dedup,
    "memory_bulk_forget": _op_memory_bulk_forget,
    "memory_link": _op_memory_link,
    "memory_score": _op_memory_score,
    "memory_brief": _op_memory_brief,
    "subject_upsert": _op_subject_upsert,
    "subject_link": _op_subject_link,
    "memory_compile": _op_memory_compile,
    "memory_compile_status": _op_memory_compile_status,
    "subject_list": _op_subject_list,
    "subject_leaves": _op_subject_leaves,
    "memory_index_graph": _op_memory_index_graph,
    "stop": _op_stop,
    "repair_entities": _op_repair_entities,
    "repair_fragments": _op_repair_fragments,
}

def _op_snapshot_read(d: Daemon, args: dict) -> dict:
    """`verbs.snapshot_read` for a verb running in this daemon's host (task 24.2 d8, ADR 0008
    #file-helpers): `fn(store)` on the daemon's own read path (`_read_with_fallback`), never a
    second attach of `catalog.read.duckdb` in the process that rotates it (bug-135).
    `args["fn"]` is a callable, so the op is reachable only in process (`INPROC_OPS`).

    Private (0910-B1, L467, 2026-12-03): `fn` gets its own snapshot-file Store and connection,
    then the writer under the lock, never the shared mirror. Every verb read the host sends
    lands here (scan-prompt, graph, memory, focus, matrix, and every mod read from 24.5), each
    an `fn` of unbounded cost; on the mirror each held its one use-lock for its whole run and a
    second reader's non-blocking try failed (bsd-pattern-long-read-under-the-mirror-lock). The
    price is one read-only open and close of the snapshot file per call."""
    fn = args.get("fn")
    if not callable(fn):
        raise ValueError("snapshot_read takes a callable `fn`; it runs only in process")
    out = _read_with_fallback(d, args.get("partition"), fn, private=True)
    if not isinstance(out, dict):
        raise TypeError(f"snapshot_read: fn must return a dict, got {type(out).__name__}")
    return {**out, "source": "snapshot"}


# Ops `Daemon.dispatch` runs for a caller in this process only: their args carry what JSON
# cannot, so `_handle` (the socket) never reaches them. They run on the cli pool as reads.
INPROC_OPS: "dict[str, Callable[[Daemon, dict], Any]]" = {
    "snapshot_read": _op_snapshot_read,
}


# Ops dispatched to the small `cli_pool` — latency-sensitive, mostly
# reads, expected to complete in milliseconds-to-low-seconds. Everything
# else (ingest, sync, prune, vacuum, checkpoint, large list ops, learn-
# on-miss writebacks) goes to `bg_pool`. `stop` is cli because we want
# it to take effect immediately even while bg work is in flight.
# The cli-pool ops that WRITE (or stop the daemon). Interactive, so they share the cli pool,
# but bug-116's deadline drop never applies to them: a caller that timed out on a write has
# not withdrawn it (ch-bsd 23/17 r7 found `partition_add` / `partition_rename` were dropped).
CLI_WRITE_OPS: frozenset[str] = frozenset({"partition_add", "partition_rename", "stop"})


CLI_OPS: set[str] = {
    # A status surface asks it on every invocation, and the store most likely
    # to be stale is the one with a fat ingest in the bg pool (plan-12 #s-2).
    "derive_status",
    "derive_history",
    "ping",
    "stats",
    "context",
    "describe",
    "query",
    "grep_indexed",
    "partition_add",
    # Read-only and asked by an operator waiting at a prompt, so it belongs
    # on the interactive pool rather than behind a bulk ingest (ADR-0003).
    "partition_audit",
    "partition_list",
    "partition_rename",
    "replica_refresh",
    "replica_status",
    "replica_relink",
    "replica_audit",
    "snapshot",
    "ann_search",
    "graph_recall",
    "memory_recall",
    "memory_get",
    "memory_iter",
    "memory_search",
    "memory_recent",
    "memory_score",
    "subject_list",
    "subject_leaves",
    "memory_index_graph",
    # Lock-free, and asked while the bg pool is busy (26.6 r1 #rm-status-route).
    "memory_compile_status",
    "ingest_gmd_status",
    "mem_mirror_status",
    "stop",
}


# ---------- daemonize -------------------------------------------------------


def spawn_daemon(root: Path, *, partition: str | None = None,
                 wait_for_ready: float | None = None,
                 watch_root: "Path | list[Path] | None" = None,
                 watch_debounce_ms: int = 500,
                 watch_semantic: bool = False) -> int:
    """Fork a background daemon for `root` and return when it's accepting
    connections. Idempotent: if a daemon is already running for `root`,
    returns its PID immediately. Safe under concurrent calls — uses an
    exclusive `daemon.lock` flock so only one fork wins; the loser polls
    until the winner is healthy.

    `watch_root` accepts either a single Path or a list of Paths. With
    multiple paths, the daemon schedules one observer per root and
    groups path events back to their owning root for sync_files.
    """
    import fcntl
    _harden_fork_safety()
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)

    # Fast path before locking. Trust ping(): a healthy socket means a
    # daemon is up even if `rmxd.pid` is missing or stale (an orphaned
    # daemon whose pid file was overwritten by a losing concurrent
    # spawn — see the bind-race below).
    if ping(root):
        existing = read_pid(root)
        if existing is not None:
            return existing

    lock_path = root / "daemon.lock"
    lockf = lock_path.open("w")
    try:
        # Block on the lock — multiple Claude SessionStart hooks may fire
        # at once. The first one starts the daemon (and holds the lock
        # through fork + readiness wait); the rest wait here briefly,
        # then re-check and return the now-running pid.
        fcntl.flock(lockf.fileno(), fcntl.LOCK_EX)

        # Re-check under the lock. Use ping() as the authoritative signal:
        # the previous daemon's serve_forever() unlinks any prior socket
        # file before binding (so a losing concurrent spawn would have
        # stomped the original socket path with a now-dead bind). If ping
        # answers, *someone* is alive on the socket; treat it as the
        # daemon and don't start another that would just re-race.
        if ping(root):
            existing = read_pid(root)
            if existing is not None:
                return existing
            # ping ok but pid file gone — orphaned-but-functional daemon.
            # Return its pid via the ping reply.
            try:
                resp = call(root, "ping", timeout=0.5)
                pid = (resp.get("result") or {}).get("pid")
                if isinstance(pid, int):
                    return pid
            except Exception:
                pass
            # Couldn't get a pid, but it's serving — caller doesn't strictly
            # need one. Return -1 as a sentinel.
            return -1

        if wait_for_ready is None:
            # A fresh store's first boot (index repair + rotation bootstrap +
            # model-worker connects) can take >5s; the old hardcoded 5.0
            # aborted eval/cold-start spawns that were about to succeed.
            try:
                wait_for_ready = float(
                    os.environ.get("RMX_DAEMON_SPAWN_WAIT", "15") or "15")
            except ValueError:
                wait_for_ready = 15.0

        # Two-stage fork so the daemon becomes session leader, untied from
        # the parent shell. Standard double-fork incantation. The child
        # closes the lockfile fd before serving so the parent's flock is
        # the only thing keeping siblings out.
        pid = os.fork()
        if pid > 0:
            # Parent: wait for socket to come up, then release lock.
            deadline = time.time() + wait_for_ready
            while time.time() < deadline:
                if ping(root):
                    return read_pid(root) or pid
                time.sleep(0.05)
            raise RuntimeError(
                f"daemon did not start within {wait_for_ready:.1f}s "
                f"(see {root / LOG_NAME})"
            )

        # Child 1
        os.setsid()
        pid = os.fork()
        if pid > 0:
            os._exit(0)

        # Child 2 — the actual daemon. Detach FDs. stdin -> /dev/null;
        # stdout/stderr -> rmxd.stderr so DuckDB's abort message
        # (printed to std::cerr right before std::terminate -> SIGABRT)
        # is captured. Append, not truncate, so a tight crash loop
        # leaves a full record. Falls back to /dev/null if the open
        # fails (e.g. permission, full disk) so we never block startup.
        lockf.close()
        devnull = os.open(os.devnull, os.O_RDWR)
        os.dup2(devnull, 0)
        try:
            err_fd = os.open(
                str(root / "rmxd.stderr"),
                os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                0o600,
            )
            os.dup2(err_fd, 1)
            os.dup2(err_fd, 2)
            os.close(err_fd)
        except OSError:
            os.dup2(devnull, 1)
            os.dup2(devnull, 2)
        os.close(devnull)
        try:
            Daemon(
                root, partition=partition,
                watch_root=watch_root,
                watch_debounce_ms=watch_debounce_ms,
                watch_semantic=watch_semantic,
            ).serve_forever()
        finally:
            os._exit(0)
    finally:
        # Parent path only — child2 already _exit'd.
        try:
            lockf.close()
        except Exception:
            pass


# Socket timeout for the daemon's calls on the hub's shared model workers.
# One embed batch or one rerank of ~20 docs is sub-second warm; a worker that
# is loading or broken must cost an op seconds, not the client's 300 s default
# (bug-015: the daemon wedged behind it while holding the store lock).
#
# FLOORED AT THE PROBE BUDGET. `_model_client` qualifies a worker by waiting
# `modelsrv.PROBE_TIMEOUT_S` (45 s) for its `info`, because a COLD worker loads
# its model inside that call — measured 14.9 s (embed) and 33 s (rerank) on
# 2026-09-15. Shipping 30 s here meant the fleet would wait 45 s to decide a
# worker was USABLE and then allow 30 s for the work, which is less than the
# cold load it had just measured. That is what killed `rmx embed --kinds
# memory` at 30.8 s after a successful 4h23m LongMemEval ingest (bug-030 —
# whose row blamed a probe timeout leak that was already fixed in d576a81 and
# which, being LONGER than the op budget, could not have shortened anything).
#
# Both constants had a test; their RELATIONSHIP had none, so they drifted into
# contradiction. `tests/test_worker_budget_invariant.py` now pins the pair.
# The bug-015 bound is untouched: this stays far below the 300 s client
# default, so a mute worker still costs an op seconds, not minutes.
def _shared_op_timeout_default() -> float:
    # Local import to match this module's convention (modelsrv is pulled in at
    # use sites, not at the top); it costs nothing — modelsrv imports only
    # socket/threading and subproc, never a model.
    from refmatrix import modelsrv
    # `env_float` (task 3.7 remedy r5 #m-2, 2026-11-09): a typo'd value is the default
    # plus one named warning, not a `ValueError` at `import refmatrix.daemon`.
    return max(
        modelsrv.env_float("RMX_SHARED_OP_TIMEOUT_S", 45.0),
        modelsrv.PROBE_TIMEOUT_S,
    )


SHARED_OP_TIMEOUT_S = _shared_op_timeout_default()


def spawn_daemon_subprocess(
    root: Path, *, partition: str | None = None,
    watch_root: "Path | list[Path] | None" = None,
    watch_semantic: bool = False, wait_for_ready: float = 30.0,
) -> int:
    """Start the daemon for `root` as a fresh `rmx daemon start` SUBPROCESS
    instead of an in-process `os.fork`.

    For multi-threaded callers — notably the hub (watchdog + bus + queue-alert
    threads) — `os.fork` hands the child a snapshot in which every mutex held
    by another thread (malloc arena, the import lock, logging, a C-extension
    lock) stays locked forever, so the child can deadlock. That is the CPython
    "fork in a multi-threaded process may deadlock the child" hazard and the
    same class as the objc fork-safety abort. Re-launching via the CLI means
    the process that ultimately daemonizes (`spawn_daemon`) is single-threaded
    when IT forks, so the fork is safe.

    Idempotent (returns the running pid if one is already up). Blocks until the
    daemon answers ping or `wait_for_ready` elapses; returns its pid (or -1 if
    serving without a readable pidfile), else raises RuntimeError."""
    import subprocess
    import sys as _sys

    root = Path(root).resolve()
    # ONE deadline for the whole spawn, set at entry (task 3.6 #3, ch-bsd
    # plan-3 r9 #s-2, 2026-10-19). The launcher used to get `W + 5` s and the
    # readiness poll then a FRESH `W`: worst case `2W + 5`, measured 25.2 s
    # for promote's 10 s budget with a stalled launcher. Both now spend the
    # same window, so the worst case is `W`.
    t_start = time.monotonic()
    deadline = t_start + float(wait_for_ready)
    if ping(root):
        return read_pid(root) or -1

    argv = [_sys.executable, "-m", "refmatrix.cli"]
    if partition:
        argv += ["-p", partition]
    argv += ["daemon", "start"]
    # None / [] → no file watcher (matches the hub callers' spawn_daemon use).
    if not watch_root:
        argv += ["--no-watch"]
    else:
        roots = [watch_root] if isinstance(watch_root, Path) else list(watch_root)
        for r in roots:
            argv += ["--watch-root", str(r)]
    if watch_semantic:
        argv += ["--semantic"]

    # The launcher's own spawn window (RMX_DAEMON_SPAWN_WAIT, 15 s default)
    # is set to this caller's whole window: otherwise it exits 1 while a slow
    # daemon is still booting, and the fail-fast below would report a start
    # that was about to succeed (ch-bsd bug-129 r6 s1-r6).
    env = dict(os.environ, REFMATRIX_ROOT=str(root),
               RMX_DAEMON_SPAWN_WAIT=str(wait_for_ready))
    # `rmx daemon start` blocks until the daemon is accepting connections, then
    # returns — so run it and let it daemonize. Its own fork is single-threaded
    # and safe. stderr goes to a file, not a pipe: the daemonized grandchild
    # may keep the descriptor, and a pipe would hold run() open until it
    # exits. A launcher that exits non-zero with no daemon answering fails
    # here with its reason, instead of being polled for the whole readiness
    # window with the cause discarded (bug-129 r5 m1-r5: the hub's UI froze
    # 30 s on a bad root and reported nothing).
    import tempfile
    with tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.run(
                argv, env=env, timeout=max(0.1, deadline - time.monotonic()),
                stdout=subprocess.DEVNULL, stderr=err, check=False)
        except subprocess.TimeoutExpired:
            proc = None   # killed at the deadline; the poll below says so
        if proc is not None and proc.returncode != 0 and not ping(root):
            err.seek(0)
            tail = err.read()[-2000:].decode("utf-8", "replace").strip()
            raise RuntimeError(
                f"`rmx daemon start` for {root} exited {proc.returncode}: "
                f"{tail or '(no stderr)'}")

    # Poll after a launcher that exited 0 (or timed out): under load the inner
    # `daemon start` can return before its child has bound the socket. A
    # non-zero exit already waited the whole window and raised above.
    while time.monotonic() < deadline:
        if ping(root):
            return read_pid(root) or -1
        time.sleep(0.1)
    if ping(root):
        return read_pid(root) or -1
    how = ("the launcher was still running at the deadline and was killed"
           if proc is None else "the daemon never answered ping")
    raise RuntimeError(
        f"subprocess daemon did not start for {root} within "
        f"{time.monotonic() - t_start:.1f}s of a {wait_for_ready:.1f}s window ({how})")


def graceful_stop(root: Path, *, grace: float,
                  report: "dict | None" = None) -> bool:
    """Ask a daemon to stop and give it `grace` seconds: the `stop` op when
    it answers ping, SIGTERM at t=0 when it does not — the SIGNAL GOES
    FIRST, the wait comes after. Never SIGKILL; returns False when the pid
    is still alive after the grace so the caller escalates knowingly.
    Lives here (not in hub.py) so `stop_daemon` — the adoption path and
    `rmx daemon stop` — has the same order: r1 fixed the hub and left this
    sibling spending its whole grace before the first signal (ch-bsd plan-4
    r2 #b-3, 4th fix-at-the-quoted-line). `report` records what was sent."""
    rep = report if report is not None else {}
    pid = read_pid(root)
    answers = False
    try:
        answers = bool(ping(root, timeout=0.5, retries=0))
    except Exception:  # noqa: BLE001 — a transport error is "not answering"
        answers = False
    if pid is None and not answers:
        rep["stop_op"] = "skipped: no daemon"
        return True
    if answers:
        try:
            call(root, "stop", {}, timeout=2.0, retries=0)
            rep["stop_op"] = "sent"
        except Exception as e:  # noqa: BLE001 — recorded, not swallowed
            rep["stop_op"] = f"failed: {type(e).__name__}: {e}"
        if pid is None:
            # pidfile stale/absent: the ping result carries the real pid
            try:
                resp = call(root, "ping", timeout=0.5, retries=0)
                cand = (resp.get("result") or {}).get("pid")
                if isinstance(cand, int):
                    pid = cand
            except Exception:  # noqa: BLE001 — no pid to wait on, then
                pass
    else:
        rep["stop_op"] = "skipped: not answering ping (SIGTERM sent now)"
    rep["pid"] = pid          # the pid the grace waited on, pid file or ping-discovered
    if rep.get("stop_op") != "sent" and pid is not None:
        try:
            os.kill(pid, signal.SIGTERM)
            rep["signal"] = "SIGTERM"
        except ProcessLookupError:
            return True
        except PermissionError:
            rep["signal"] = "SIGTERM refused (permission)"
    deadline = time.monotonic() + max(0.0, grace)
    while time.monotonic() < deadline:
        if pid is None:
            if not socket_path(root).exists():
                return True
        elif not is_alive(pid):
            return True
        time.sleep(0.05)
    return pid is None or not is_alive(pid)


def stop_daemon(root: Path, *, timeout: "float | None" = None,
                report: "dict | None" = None) -> bool:
    """`graceful_stop` (signal first, then the grace) and, for a daemon that
    ignored a delivered stop op, SIGTERM + 2 s; then the heartbeat-gated
    SIGKILL. Returns True if the daemon stopped (or none was running).
    `report` records WHY the stop op was or was not sent (`stop_op`), the
    signal, and the kill decision, so a supervisor's log can tell a
    delivered stop from a swallowed one (ch-bsd plan-4 r1 #m-12).

    `timeout=None` means `stop_grace_s()`. The default was launchd's OLD
    5 s, so every caller that took it — `rmx daemon stop`, `rmx compact`,
    `upgrade`'s restart, the hub UI's stop, `restart --relaunch`'s kick —
    gave a ~50 s drain a tenth of the grace the plist's ExitTimeOut grants,
    and reported a working daemon as "did not stop" (ch-bsd plan-4 r4 #s-3;
    task 4.5 R2, 2026-10-19). Adoption still passes ADOPT_GRACE_S explicitly
    (plan-4 Q6)."""
    if timeout is None:
        timeout = stop_grace_s()
    rep = report if report is not None else {}
    if graceful_stop(root, grace=timeout, report=rep):
        return True
    # the ping-discovered pid survives a stale pid file (ch-bsd plan-4 r3
    # #m-5: `read_pid` returned None here and a running daemon was reported
    # "stopped")
    pid = rep.get("pid") or read_pid(root)
    if pid is None:
        return True
    if rep.get("signal") is None:
        # the stop op was delivered and ignored: one SIGTERM, 2 s
        try:
            os.kill(pid, signal.SIGTERM)
            rep["signal"] = "SIGTERM (after the stop op)"
        except ProcessLookupError:
            return True
        deadline2 = time.time() + 2.0
        while time.time() < deadline2:
            if not is_alive(pid):
                return True
            time.sleep(0.05)
    # Final escalation: SIGKILL — but ONLY for a wedge (stale or absent
    # heartbeat). A daemon whose heartbeat is fresh is WORKING (an ingest,
    # an index rebuild, a model reconnect) and killing it mid-write is the
    # 2026-09-14 ART corruption (plan-4 r1 #b-2/#b-3; constitution XII:
    # supervisors never SIGKILL a working daemon). The caller gets False
    # and decides — adoption yields, the watchdog kickstarts knowingly.
    hb_age = heartbeat_age(root)
    if hb_age <= HEARTBEAT_STALE_S:
        rep["kill"] = (f"withheld: heartbeat {hb_age:.0f}s old (working); "
                       f"SIGTERM sent, pid {pid} still alive")
        return False
    try:
        os.kill(pid, signal.SIGKILL)
        rep["kill"] = f"SIGKILL (heartbeat {hb_age:.0f}s stale)"
    except ProcessLookupError:
        return True
    deadline3 = time.time() + 2.0
    while time.time() < deadline3:
        if not is_alive(pid):
            return True
        time.sleep(0.05)
    return not is_alive(pid)


def _harden_fork_safety() -> None:
    """Pre-set env vars that prevent macOS libsystem_c from SIGABRT-ing
    forked children in the embedder's loky worker pool.

    Symptom this fixes: daemon dies with `EXC_CRASH / SIGABRT` and the
    crash report carries
    `asi: libsystem_c.dylib: crashed on child side of fork pre-exec`.
    sentence-transformers spawns loky workers via fork; on macOS the
    Objective-C runtime aborts forked children if any framework was
    touched in the parent. Setting these env vars before the embedder
    is loaded is the standard bypass.

    `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` — silences the ObjC
    initialize-after-fork abort.
    `TOKENIZERS_PARALLELISM=false` — Hugging Face tokenizers disables
    its own fork warning + worker pool that triggers the same path.

    Idempotent: only `setdefault`s, so a launchd plist override still
    wins."""
    import os as _os
    _os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")
    _os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def is_supervised_start() -> bool:
    """Is this process launchd's own start of a refmatrix daemon? True under
    the plist's explicit `RMX_SUPERVISED=1` OR launchd's `XPC_SERVICE_NAME`
    (exported to every job it spawns) naming one of our daemon labels. The
    second needs no plist re-render and cannot be forgotten by a deploy
    (ch-bsd plan-4 r2 #b-1: `relaunch-fleet` restarted two stores on plists
    without the variable, and a supervised start on them exited 1 into the
    KeepAlive loop plan 4 exists to end)."""
    if os.environ.get("RMX_SUPERVISED") == "1":
        return True
    return os.environ.get("XPC_SERVICE_NAME", "").startswith("com.refmatrix.daemon.")


def refuse_unsupervised_start(root: Path) -> None:
    """The UNSUPERVISED foreground gate, typed (ch-bsd plan-4 r2 #b-4): a
    daemon that answers is refused as "already running"; one that is alive
    but not answering (booting, rebuilding, holding the writer lock) is
    refused as BUSY — never reaped, which is what the bare `ping` gate did
    (a busy daemon fell through to `_reap_predecessor`). Only an absent
    daemon lets the caller serve."""
    from refmatrix import discovery
    st = discovery.daemon_status(root, retries=0)
    if st.get("up"):
        raise RuntimeError(
            f"daemon already running for {root}; stop it before "
            f"launching in the foreground (`rmx daemon stop`), or run under "
            f"the supervisor (RMX_SUPERVISED=1) to adopt it"
        )
    if st.get("busy"):
        raise RuntimeError(
            f"daemon busy pid={st.get('pid')} for {root} (alive, not answering — "
            f"starting, rebuilding an index, or holding the store lock); not "
            f"reaping it. Wait, `rmx daemon stop`, or run under the supervisor "
            f"(RMX_SUPERVISED=1) to adopt it"
        )


def serve_foreground(root: Path, *, partition: str | None = None,
                     watch_root: "Path | list[Path] | None" = None,
                     watch_debounce_ms: int = 500,
                     watch_semantic: bool = False,
                     supervised: "bool | None" = None) -> int:
    """Run the daemon in the foreground (no fork). Used by supervisors
    like launchd / systemd that own the process lifecycle and need the
    daemon process to stay attached to them. Returns 0 on clean exit.

    Stdout/stderr are NOT redirected — the supervisor handles that
    (`StandardOutPath` / `StandardErrorPath` in the plist).

    `watch_root` accepts either a single Path or a list of Paths.
    """
    import fcntl
    _harden_fork_safety()
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)

    daemon = Daemon(
        root, partition=partition,
        watch_root=watch_root,
        watch_debounce_ms=watch_debounce_ms,
        watch_semantic=watch_semantic,
    )
    # A live unsupervised daemon on this root is adopted (asked to stop),
    # not a reason to exit 1 into a KeepAlive spawn loop (plan-4 task 4.4) —
    # but only by the SUPERVISOR's start (ch-bsd plan-4 r1 #m-9): a manual
    # foreground start on a supervised store must not evict launchd's
    # daemon. `is_supervised_start` reads launchd's own XPC_SERVICE_NAME as
    # well as the plist's RMX_SUPERVISED, so the gate does not depend on a
    # plist re-render (r2 #b-1: two of eight stores ran the old plist).
    # Task 33.2 D8 (bug-524): the launchd logs are capped first thing, before the supervised
    # start's adoption and the unsupervised "already running" refusal, so a relaunch loop's
    # lines land in a fresh file
    from refmatrix import retention as _retention
    for _line in _retention.cap_launchd_logs(root, "daemon"):
        print(f"rmx daemon: launchd log: {_line}", file=sys.stderr)
    if supervised is None:
        supervised = is_supervised_start()
    if supervised:
        daemon._adopt_unsupervised(socket_path(root))
    else:
        refuse_unsupervised_start(root)

    lock_path = root / "daemon.lock"
    lockf = lock_path.open("w")
    try:
        fcntl.flock(lockf.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as e:
        lockf.close()
        raise RuntimeError(
            f"another daemon spawn holds {lock_path}; refusing to start"
        ) from e

    try:
        daemon.serve_forever()
    finally:
        try:
            lockf.close()
        except Exception:
            pass
    return 0
