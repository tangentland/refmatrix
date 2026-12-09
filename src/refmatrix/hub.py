"""The refmatrix hub — one user-level, launchd-supervised process that sits
*above* the per-project daemons.

Responsibilities:
  * **Watchdog** — poll every discovered store's daemon, keep a health history,
    and restart the dead ones (launchctl kickstart when supervised, else
    `spawn_daemon_subprocess`, which execs — the hub never forks a daemon).
  * **Control socket** (`~/.refmatrix/hub.sock`) — newline-delimited JSON RPC so
    `rmx hub …` / terminal agents can query and drive the hub.
  * **Global store** — owns `~/.refmatrix/global/.refmatrix/` (partition
    `global`) for cross-project "Claude behavior" memories.
  * **Verb socket** (`~/.refmatrix/hub-http.sock`, task 24.3) — the mod's HTTP tier for what
    belongs to no one store: global memory, federated lookups, the bus, discovery. Served by
    `verbs_host` through `httpsock`; verbs run in process (`Hub.dispatch`).
  * **UI host** — when `refmatrix[ui]` is installed, `run()` also serves the
    FastAPI web app; otherwise it supervises headless.

The per-project daemons are unchanged; the hub never owns their catalogs.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

from refmatrix import daemon as daemon_mod
from refmatrix import discovery, httpsock, launchctl
from refmatrix.bus import Bus
from refmatrix.taxonomy import user_home

HUB_SOCK = "hub.sock"
HUB_PID = "hub.pid"
HUB_LOG = "hub.log"
HUB_LOCK = "hub.lock"
HUB_HTTP_SOCK = "hub-http.sock"
GLOBAL_PARTITION = "global"
DEFAULT_PORT = 7777
WATCHDOG_INTERVAL_S = float(os.environ.get("RMX_HUB_WATCH_INTERVAL", "15"))
# Liveness grace. A daemon busy in a GIL/lock-holding op (embed, big ingest,
# pagerank) can't answer a ping in time but is NOT dead — SIGKILL-restarting it
# mid-op churns the daemon and risks DuckDB WAL corruption. So: ping with a
# generous timeout, and only restart a non-answering daemon when EITHER its
# process is gone (genuinely dead → restart now) OR it has missed this many
# consecutive ticks while its process stays alive (a real wedge, past grace).
WATCHDOG_PING_TIMEOUT_S = float(
    os.environ.get("RMX_HUB_WATCH_PING_TIMEOUT", "2.0"))
WATCHDOG_GRACE_MISSES = int(
    os.environ.get("RMX_HUB_WATCH_GRACE_MISSES", "3"))
# plan-4 task 4.3: liveness is the daemon's heartbeat FILE, not its socket.
# A daemon whose process is alive and whose heartbeat is fresh is BUSY, never
# restarted, however many pings it misses; a heartbeat older than this is a
# wedge and enters the miss-grace path above; a missing process is dead.
HEARTBEAT_STALE_S = daemon_mod.HEARTBEAT_STALE_S
# A restart is graceful first (`daemon stop` → SIGTERM) and only escalates
# to `kickstart -k` (SIGKILL) after this many seconds — the 2026-09-14
# corruption was a SIGKILL on a daemon mid-reconnect to a model worker.
# Three pool drains at RMX_DAEMON_SHUTDOWN_TIMEOUT_S (10 s each) plus the store
# close: 30 s could SIGKILL a daemon doing exactly what it was asked (ch-bsd
# plan-4 r2 #s-5). Q6 records the reconciliation.
DEFAULT_KILL_GRACE_S = launchctl.EXIT_TIMEOUT_S      # one number for every supervisor (r3 #b-1)
RMX_HUB_KILL_GRACE_S = float(os.environ.get("RMX_HUB_KILL_GRACE_S", str(DEFAULT_KILL_GRACE_S)))
QUEUE_ALERT_INTERVAL_S = float(os.environ.get("RMX_HUB_QUEUE_ALERT_INTERVAL", "1800"))
# Retention for the hub's OWN machine-generated bus channels. `global:queues` is
# the 30-minute fleet alert; nothing reaped it, so it reached 3,044 of the bus's
# 3,193 active messages and buried `proj:refmatrix:bugs`, where two real reports
# went unanswered for three days and two hours. <=0 disables, matching
# RMX_HUB_QUEUE_ALERT_INTERVAL's shape. Only channels the hub itself publishes
# belong here — agent-authored reports are never reaped on a timer.
BUS_RETENTION_DAYS = float(os.environ.get("RMX_HUB_BUS_RETENTION_DAYS", "3"))
BUS_RETENTION_CHANNELS = ("global:queues",)
# task-6d D11: session addresses (`session:<sid>[:agent:<a>]`) are reaped at the same window:
# mail to a session that ended is read by no one. A prefix, so `proj:` reports are never reached.
BUS_RETENTION_PREFIXES = ("session:",)
# Catalog footprint that earns a line in the queue alert. DuckDB reuses freed
# blocks but never shrinks the file, so a store can grow without bound and
# nothing notices: cliquet reached 41GB for 45 documents while every health
# signal read green. 2GB is far above any healthy store here (the largest,
# viascope, sits in the hundreds of MB) and far below "the disk is gone".
STORE_BYTES_ALERT = int(os.environ.get("RMX_HUB_STORE_BYTES_ALERT", str(2 * 1024**3)))
HEALTH_HISTORY = 50


# ---- paths ----------------------------------------------------------------


def hub_home() -> Path:
    return user_home()


def hub_sock_path() -> Path:
    return hub_home() / HUB_SOCK


def hub_http_sock_path() -> Path:
    """The mod's tier of the hub (task 24.3 R1, d1): `hub-http.sock`, 0600, beside `hub.sock`."""
    return hub_home() / HUB_HTTP_SOCK


def hub_pid_path() -> Path:
    return hub_home() / HUB_PID


def hub_log_path() -> Path:
    return hub_home() / HUB_LOG


def global_store_root() -> Path:
    """Root of the user-level "global" store. This IS the hub home
    (`~/.refmatrix`) — the home dir doubles as the cross-project store, holding
    its catalog alongside the registry/taxonomy/bus. `_root()` falls back here
    when no project `.refmatrix` is found, so a bare `rmx` command targets the
    user's global store instead of auto-creating a junk one."""
    return hub_home()


def _cap_launchd_logs() -> None:
    """Task 33.2 D8 (bug-524's cap): the hub's own launchd logs over 4 MiB rotate to `.1`."""
    from refmatrix import retention
    for line in retention.cap_launchd_logs(hub_home(), "hub"):
        _log(f"launchd log: {line}")


def _log(msg: str) -> None:
    try:
        hub_home().mkdir(parents=True, exist_ok=True)
        with hub_log_path().open("a") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {msg}\n")
    except OSError:
        pass


# ---- global memory store --------------------------------------------------


def _bootstrap_global_store() -> None:
    """One-time schema create for the global store (the only sanctioned direct
    Store() open — the store's daemon doesn't exist yet). Ongoing access goes
    through `global_call` / the daemon."""
    from refmatrix.store import Store
    root = global_store_root()
    root.mkdir(parents=True, exist_ok=True)
    s = Store(root)
    s.init()
    s.close()


def ensure_global_daemon(*, wait_for_ready: float = 30.0,
                         errors: "list[str] | None" = None) -> bool:
    """Make sure the global store has a (watcher-less) daemon serving. The
    store is memory-only, so no filesystem watch. Returns True if up.

    `wait_for_ready` is the spawn's readiness window; a BUDGETED caller
    (`verbs.global_write` under `memory promote`'s 10 s) passes what is left
    of its budget instead of the 30 s default (task 3.5, ch-bsd plan-3 r8
    #s-2, 2026-10-19). `errors`, when given, receives the spawn failure so
    the caller can SAY why the global store is not running instead of only
    logging it to hub.log."""
    root = global_store_root()
    if daemon_mod.ping(root):
        return True
    _bootstrap_global_store()
    try:
        # Subprocess, not os.fork — the hub is multi-threaded (watchdog/bus/
        # queue threads) and forking it risks a deadlocked child (see
        # spawn_daemon_subprocess).
        daemon_mod.spawn_daemon_subprocess(
            root, partition=GLOBAL_PARTITION, watch_root=[],
            wait_for_ready=wait_for_ready)
    except Exception as e:
        _log(f"global daemon spawn failed: {e}")
        if errors is not None:
            errors.append(f"spawn failed: {e}")
        return False
    return daemon_mod.ping(root)


def global_call(op: str, args: dict | None = None, *, timeout: float = 60.0,
                retries: int = 2) -> dict:
    """Route a memory op to the global store's daemon (the single writer for
    global behavior memories). An interactive caller ensures the daemon is
    up first; a BUDGETED caller (`retries=0` — the hooks' global leg) never
    does: `ensure_global_daemon` pings bare and waits up to 30 s for a
    spawn, all outside the caller's deadline, and a hook must not spawn or
    wait for a daemon (bsd-plan2-r7 #m-3). Absent → the op fails fast and
    the caller says "global rows omitted". `retries=0` also keeps a held
    global store from costing 3× the timeout (bsd-plan2-r6 #b-1)."""
    if retries > 0:
        ensure_global_daemon()
    a = {**(args or {}), "partition": GLOBAL_PARTITION}
    return daemon_mod.call(global_store_root(), op, a, timeout=timeout, retries=retries)


# ---- watchdog -------------------------------------------------------------


class Watchdog:
    """Polls discovered stores and restarts dead daemons per policy.

    `policy[root]` is 'auto' (restart on death) or 'manual' (observe only).
    Default is auto. Health is a bounded ring of {ts, up, restarted} per root.
    """

    def __init__(self, interval: float = WATCHDOG_INTERVAL_S):
        self.interval = interval
        self._stop = threading.Event()
        self._lock = threading.Lock()
        # consecutive no-process ticks per root (r3 #s-3: one is a relaunch)
        self.noproc_counts: dict = {}
        self.policy: dict[str, str] = {}
        self.history: dict[str, deque] = {}
        self.restart_counts: dict[str, int] = {}
        # consecutive ping-miss counter per root, for the liveness grace window
        self.miss_counts: dict[str, int] = {}
        # root -> unix ts when a maintenance pause expires (inf = until
        # resumed). While paused the watchdog observes but NEVER restarts —
        # an operator doing a bootout/merge/repair must not fight a respawn
        # (a paused root's freshly-killed daemon got respawned 44s later and
        # took the catalog lock out from under a direct-store merge).
        self.paused_until: dict[str, float] = {}
        self._thread: threading.Thread | None = None

    # -- policy ----
    def get_policy(self, root: Path) -> str:
        return self.policy.get(str(Path(root).resolve()), "auto")

    def set_policy(self, root: Path, policy: str) -> None:
        if policy not in ("auto", "manual"):
            raise ValueError("policy must be 'auto' or 'manual'")
        self.policy[str(Path(root).resolve())] = policy

    # -- maintenance pause ----
    def pause(self, root: Path, seconds: "float | None" = None) -> float:
        """Suspend restarts for `root`. `seconds=None` pauses until `resume`.
        Returns the expiry timestamp (inf for indefinite)."""
        until = float("inf") if seconds is None else time.time() + float(seconds)
        with self._lock:
            self.paused_until[str(Path(root).resolve())] = until
        return until

    def resume(self, root: Path) -> bool:
        """Lift a maintenance pause. Returns True if one was active."""
        with self._lock:
            return self.paused_until.pop(
                str(Path(root).resolve()), None) is not None

    def is_paused(self, root: Path) -> bool:
        key = str(Path(root).resolve())
        with self._lock:
            until = self.paused_until.get(key)
            if until is None:
                return False
            if time.time() >= until:      # expired: auto-revert to policy
                del self.paused_until[key]
                return False
            return True

    # -- lifecycle ----
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, name="rmx-hub-watchdog", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception as e:  # never let the watchdog die
                _log(f"watchdog tick error: {e}")
            self._stop.wait(self.interval)

    def tick(self) -> None:
        _cap_launchd_logs()          # task 33.2 D8: again on the watchdog's loop
        for root in discovery.discover_roots():
            self._check(root)

    def _check(self, root: Path) -> None:
        key = str(Path(root).resolve())
        up = False
        try:
            up = bool(daemon_mod.ping(root, timeout=WATCHDOG_PING_TIMEOUT_S))
        except Exception:
            up = False
        restarted = False
        reason = ""
        if up:
            self.miss_counts[key] = 0
            self.noproc_counts[key] = 0
        elif self.is_paused(root):
            # Maintenance window: observe, never restart. Reset the miss
            # counter so a long pause doesn't bank grace-misses that trigger
            # an instant SIGKILL the moment the pause lifts.
            reason = "paused"
            self.miss_counts[key] = 0
        elif self.get_policy(root) == "auto":
            # Not answering — but is it DEAD or just BUSY/STARTING? A live
            # process holding the GIL/store-lock in a long op (embed, ingest,
            # pagerank) or still initializing isn't dead. Restarting it here is
            # a SIGKILL (`kickstart -k`) mid-op → churn + WAL-corruption risk.
            proc_alive = False
            try:
                proc_alive = daemon_mod.read_pid(root) is not None
            except Exception:
                proc_alive = False
            try:
                hb_age = float(daemon_mod.heartbeat_age(root))
            except Exception:
                hb_age = float("inf")
            if not proc_alive:
                # Two consecutive no-process ticks before a kick: a relaunch
                # in progress reads as "no process" for a moment (its pid
                # file names the SIGTERMed pid) and the hub kicked five of
                # them inside launchd's ThrottleInterval on 2026-09-15 —
                # each spawned early, each counted as a "wedge" restart
                # (ch-bsd plan-4 r3 #s-3). launchd's KeepAlive covers the
                # interval a genuinely dead job waits.
                n = self.noproc_counts.get(key, 0) + 1
                if n >= 2:
                    restarted = self._restart(root, alive=False)   # genuinely dead
                    reason = "no-process"
                    self.noproc_counts[key] = 0
                else:
                    reason = "no-process-1/2"
                    self.noproc_counts[key] = n
                self.miss_counts[key] = 0
            elif hb_age <= HEARTBEAT_STALE_S:
                # Alive and ticking: a long op, an index rebuild, a model-
                # worker reconnect. Never a restart (plan-4 task 4.3).
                reason = f"busy-heartbeat-{hb_age:.0f}s"
                self.miss_counts[key] = 0
            else:
                # No heartbeat (pre-0.69 daemon) or a stale one: the
                # miss-grace window decides, then a GRACEFUL restart.
                misses = self.miss_counts.get(key, 0) + 1
                self.miss_counts[key] = misses
                if misses >= WATCHDOG_GRACE_MISSES:
                    restarted = self._restart(root, alive=True)
                    reason = (f"wedged-{misses}-misses"
                              + ("" if hb_age == float("inf") else f"-heartbeat-{hb_age:.0f}s"))
                    self.miss_counts[key] = 0
                else:
                    reason = f"busy-grace-{misses}/{WATCHDOG_GRACE_MISSES}"
        with self._lock:
            ring = self.history.setdefault(key, deque(maxlen=HEALTH_HISTORY))
            ring.append({
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "up": up, "restarted": restarted,
                "reason": reason,
            })
            if restarted:
                self.restart_counts[key] = self.restart_counts.get(key, 0) + 1

    def _await_shutdown(self, root: Path) -> None:
        """CALLER'S PRECONDITION (`_check` → `_restart(alive=True)`): three
        missed pings AND a heartbeat older than HEARTBEAT_STALE_S (60 s),
        then `graceful_stop` signalled and waited RMX_HUB_KILL_GRACE_S with
        the pid still alive. The heartbeat is useless from here: the daemon
        stops its beat as the first act of shutdown, so the age only grows —
        r2's version read `heartbeat_age < grace` and could never fire from
        the state it was handed (ch-bsd plan-4 r3 #b-2, pattern
        guard-cannot-fire). The signal that a daemon is DRAINING is produced
        by the shutdown itself: `shutdown.started`, written at the top of
        serve_forever's finally. Marker younger than the daemon's shutdown
        budget + a live pid = draining: wait for the pid, bounded by what is
        left of that budget; then the caller kicks knowingly. No marker =
        the signal never reached a stop path = a wedge."""
        pid = daemon_mod.read_pid(root)
        if not pid or not daemon_mod.is_alive(pid):
            return
        age = daemon_mod.shutdown_started_age(root)
        if age >= daemon_mod.SHUTDOWN_BUDGET_S:
            return
        remaining = daemon_mod.SHUTDOWN_BUDGET_S - age
        # The root is named like every sibling watchdog line: at plan-4 r4
        # (#s-4) all 8 of these lines in the live hub.log came from tests and
        # nothing in them said which store they were about (task 4.5 R5b,
        # 2026-10-19).
        _log(f"watchdog {root}: pid={pid} still alive after the grace and shutting down "
             f"(shutdown.started {age:.0f}s ago); waiting up to {remaining:.0f}s "
             f"for its drain before kickstart -k")
        deadline = time.monotonic() + remaining
        while time.monotonic() < deadline:
            if not daemon_mod.is_alive(pid):
                return
            time.sleep(0.1)

    def _restart(self, root: Path, *, alive: bool = False) -> bool:
        """Restart a daemon: a live-but-wedged one gets a SIGNAL FIRST (the
        `stop` op when it answers ping, SIGTERM otherwise) and then the
        whole RMX_HUB_KILL_GRACE_S to close DuckDB cleanly; only then
        launchd kickstart -k (SIGKILL if it ignored the signal) or a direct
        spawn. A dead process needs no courtesy. (ch-bsd plan-4 r1 #b-3:
        the grace used to be an idle wait BEFORE any signal.)"""
        if alive:
            try:
                ok = graceful_stop(root, grace=RMX_HUB_KILL_GRACE_S)
                _log(f"watchdog graceful stop {root}: "
                     f"{'stopped' if ok else f'still alive after {RMX_HUB_KILL_GRACE_S:g}s grace'}")
                if not ok:
                    self._await_shutdown(root)
            except Exception as e:
                _log(f"watchdog graceful stop failed for {root}: {e}")
        try:
            if launchctl.is_loaded(root):
                launchctl.kickstart(root, restart=True)
                _log(f"watchdog kickstarted {root}")
                return True
        except Exception as e:
            _log(f"watchdog kickstart failed for {root}: {e}")
        try:
            # Subprocess, not os.fork — the watchdog runs in the multi-threaded
            # hub; forking it risks a deadlocked child.
            daemon_mod.spawn_daemon_subprocess(root)
            _log(f"watchdog spawned daemon for {root}")
            return True
        except Exception as e:
            _log(f"watchdog spawn failed for {root}: {e}")
            return False

    def health(self) -> dict:
        now = time.time()
        with self._lock:
            roots = set(self.history) | set(self.policy) | set(self.paused_until)
            return {
                root: {
                    "restart_count": self.restart_counts.get(root, 0),
                    "history": list(self.history.get(root, [])),
                    "policy": self.policy.get(root, "auto"),
                    "paused_until": self.paused_until.get(root),
                    "paused": (self.paused_until.get(root) or 0) > now,
                }
                for root in roots
            }


# ---- control RPC server ---------------------------------------------------


class Hub:
    """Holds shared state (watchdog) and serves the hub.sock control RPC."""

    # task 24.3 R1: the HTTP verb socket (the server, its path), or why there is none. Class-level
    # so a hub that never bound one -- stopped before `run`, or built bare -- reads None.
    _http: "httpsock.HttpServer | None" = None
    _http_sock: "str | None" = None
    _http_error: "str | None" = None

    def __init__(self, *, port: int = DEFAULT_PORT):
        self.port = port
        self.watchdog = Watchdog()
        self.bus = Bus(log=_log)       # task-6d D9: a full subscriber queue is a hub.log line
        from refmatrix.scheduler import Scheduler
        self.scheduler = Scheduler()
        self._stop = threading.Event()
        # Shared model workers. The hub hosts ONE embedder + ONE reranker for
        # the whole fleet; per-project daemons connect over `models.sock`
        # instead of each spawning its own pair (7 stores x 2 models was
        # ~6.5 GB resident to serve one person typing in one project).
        # `RMX_HUB_MODELS=0` leaves them off and every daemon goes private.
        self._models = None
        self._sock: socket.socket | None = None
        self._alert_thread: threading.Thread | None = None

    @property
    def root(self) -> Path:
        """The store the hub fronts: the global one (task 24.3 d6). The hub's verb host reads it
        as the `root` of every request, as a store's daemon's `root` is its own."""
        return global_store_root()

    # -- ops ----
    def _op_ping(self, args: dict) -> dict:
        return {"pid": os.getpid(), "port": self.port}

    def _op_hub_info(self, args: dict) -> dict:
        return {
            "pid": os.getpid(),
            "port": self.port,
            "home": str(hub_home()),
            "watch_interval_s": self.watchdog.interval,
            "registry_size": len(discovery.load_registry()),
            "http_sock": self._http_sock,
            "http_error": self._http_error,
            # the hub supervises everything else; it says which tree IT runs
            **_hub_identity(),
        }

    def _op_projects(self, args: dict) -> dict:
        fp = bool(args.get("with_footprint", True))
        return {"projects": discovery.all_projects(with_footprint=fp)}

    def _op_usage(self, args: dict) -> dict:
        from refmatrix import telemetry
        roots = discovery.discover_roots()
        return telemetry.summarize_all(roots, since=args.get("since"))

    def _op_adoption(self, args: dict) -> dict:
        from refmatrix import telemetry
        out = []
        for root in discovery.discover_roots():
            st = discovery.daemon_status(root)
            stats = None
            if st["up"]:
                try:
                    # bug-634: the watchdog's ping timeout bounds it (the call's default was
                    # 60 s); the daemon reads the same deadline and answers a busy writer from
                    # its snapshot, so calls a held writer used to keep never stack up.
                    resp = daemon_mod.call(root, "stats", {"include_stale": True},
                                           timeout=WATCHDOG_PING_TIMEOUT_S)
                    if resp.get("ok"):
                        stats = resp["result"]
                except Exception:
                    stats = None
            lc = discovery.launchd_state(root)
            sigs = telemetry.adoption_report(
                root, stats=stats, daemon_up=st["up"],
                launchd_installed=lc["installed"], since=args.get("since"),
            )
            if sigs:
                out.append({"root": str(root), "name": discovery.store_name(root),
                            "signals": sigs})
        return {"projects": out}

    def _op_health(self, args: dict) -> dict:
        return {"health": self.watchdog.health()}

    def _op_restart(self, args: dict) -> dict:
        root = Path(args["root"])
        ok = self.watchdog._restart(root)
        return {"restarted": ok}

    def _op_set_watchdog(self, args: dict) -> dict:
        self.watchdog.set_policy(Path(args["root"]), args["policy"])
        return {"ok": True, "policy": args["policy"]}

    def _op_pause(self, args: dict) -> dict:
        until = self.watchdog.pause(
            Path(args["root"]), args.get("seconds"))
        return {"paused": True, "until": None if until == float("inf") else until}

    def _op_resume(self, args: dict) -> dict:
        was = self.watchdog.resume(Path(args["root"]))
        return {"resumed": was}

    def _op_stop(self, args: dict) -> dict:
        self._stop.set()
        return {"stopping": True}

    # -- bus ----
    def _op_bus_pub(self, args: dict) -> dict:
        msg = self.bus.publish(
            args["channel"], args.get("body"),
            sender=args.get("from", "?"), project=args.get("project"),
            mtype=args.get("type", "announce"), reply_to=args.get("reply_to"),
            origin_session=args.get("origin_session"), origin_agent=args.get("origin_agent"),
        )
        return {"message": msg}

    def _op_bus_wait(self, args: dict) -> dict:
        """task-6d D3/D4: the long poll of `rmx_bus_wait`. It blocks only on the bus doorbell and
        `bus.db` (leaves of the wait graph, ADR 0008 #acyclic) and returns `stopping` at once when
        the hub stops. The verb clamps `timeout_s` to the request deadline; the bus to 20 s."""
        from refmatrix import hook_budget
        return self.bus.wait(
            session=args.get("session"), caller_agent=args.get("caller_agent"),
            sessions=args.get("sessions") or [], agent=args.get("agent"),
            channels=args.get("channels") or [], loops=args.get("loops", "caller"),
            consume=bool(args.get("consume", True)), ack=args.get("ack"),
            timeout_s=float(args.get("timeout_s", 20)), n=args.get("n"), stop=self._stop,
            budget_bytes=hook_budget.budget("bus_wake"))

    def _op_bus_channels(self, args: dict) -> dict:
        return {"channels": self.bus.channels()}

    def _op_bus_history(self, args: dict) -> dict:
        return {"messages": self.bus.history(
            args["channel"], int(args.get("n", 50)),
            status=args.get("status", "active"))}

    def _op_bus_read(self, args: dict) -> dict:
        return {"messages": self.bus.read(
            args["agent"], args.get("channels") or ["*"],
            peek=bool(args.get("peek")), n=args.get("n"))}

    def _op_bus_mark_read(self, args: dict) -> dict:
        return self.bus.mark_read(
            args["agent"], args["channel"], args.get("upto_seq"))

    def _op_bus_delete(self, args: dict) -> dict:
        return self.bus.delete(args["id"])

    def _op_bus_archive(self, args: dict) -> dict:
        return self.bus.archive(
            msg_id=args.get("id"), channel=args.get("channel"),
            before_ts=args.get("before_ts"))

    def _op_bus_unarchive(self, args: dict) -> dict:
        return self.bus.unarchive(args["id"])

    def _op_bus_purge(self, args: dict) -> dict:
        return self.bus.purge(
            status=args.get("status", "deleted"),
            channel=args.get("channel"), before_ts=args.get("before_ts"))

    def _op_bus_stats(self, args: dict) -> dict:
        return self.bus.stats(agent=args.get("agent"))

    def _op_refine_list(self, args: dict) -> dict:
        return {"candidates": self.bus.refinement_queue(args.get("status", "pending"))}

    def _op_refine_accept(self, args: dict) -> dict:
        return self.bus.accept_refinement(args["id"])

    def _op_refine_reject(self, args: dict) -> dict:
        return self.bus.reject_refinement(args["id"])

    def _op_queues(self, args: dict) -> dict:
        return {"queues": self._gather_queues()}

    # -- short-term focus (per-project, read-only aggregation) ----
    def _op_focus(self, args: dict) -> dict:
        from refmatrix import stm as stm_mod
        s = stm_mod.Stm(Path(args["root"]), args.get("session") or "default")
        return {"graph": s.focus_graph(top=int(args.get("top", 30))),
                "tasks": s.task_list()}

    def _op_focus_sessions(self, args: dict) -> dict:
        from refmatrix import stm as stm_mod
        d = stm_mod.stm_dir(Path(args["root"]))
        sessions = []
        if d.is_dir():
            for p in d.glob("*.jsonl"):
                sessions.append(p.stem)
        return {"sessions": sessions}

    @property
    def OPS(self) -> dict[str, Callable[[dict], dict]]:
        return {
            "ping": self._op_ping,
            "hub_info": self._op_hub_info,
            "projects": self._op_projects,
            "usage": self._op_usage,
            "adoption": self._op_adoption,
            "health": self._op_health,
            "restart": self._op_restart,
            "set_watchdog": self._op_set_watchdog,
            "pause": self._op_pause,
            "resume": self._op_resume,
            "bus_pub": self._op_bus_pub,
            "bus_wait": self._op_bus_wait,
            "bus_channels": self._op_bus_channels,
            "bus_history": self._op_bus_history,
            "bus_read": self._op_bus_read,
            "bus_mark_read": self._op_bus_mark_read,
            "bus_delete": self._op_bus_delete,
            "bus_archive": self._op_bus_archive,
            "bus_unarchive": self._op_bus_unarchive,
            "bus_purge": self._op_bus_purge,
            "bus_stats": self._op_bus_stats,
            "refine_list": self._op_refine_list,
            "refine_accept": self._op_refine_accept,
            "refine_reject": self._op_refine_reject,
            "queues": self._op_queues,
            "focus": self._op_focus,
            "focus_sessions": self._op_focus_sessions,
            "stop": self._op_stop,
            "models": self._op_models,
        }

    # -- change-queue visibility ----
    def _gather_queues(self) -> list[dict]:
        """Per-project pending-work snapshot: stale files (change queue),
        plus the machine-wide refinement-queue depth."""
        out: list[dict] = []
        for root in discovery.discover_roots():
            st = discovery.daemon_status(root)
            stale = None
            health: dict = {}
            stats_failed = False
            if st["up"]:
                try:
                    resp = daemon_mod.call(
                        root, "stats",
                        {"include_stale": True, "include_health": True},
                        timeout=10.0)
                    if resp.get("ok"):
                        sf = resp["result"].get("stale_files") or []
                        stale = len(sf)
                        health = resp["result"].get("health") or {}
                except Exception:
                    stale = None
                    stats_failed = True
            row = {"project": discovery.store_name(root), "root": str(root),
                   "daemon_up": st["up"], "stale_files": stale}
            if st.get("busy"):
                # alive, not answering: NOT down (ch-bsd plan-3 r3 observation)
                row["daemon_busy"] = True
                row["identity"] = "unknown"
                row["identity_error"] = f"daemon busy pid={st.get('pid')}"
            if stats_failed:
                # Per-root work is capped: a daemon that could not answer
                # stats within 10 s will not answer an identity ping either.
                # Mark it unknown (hot) without paying another 2 s
                # (bsd-plan1-r4 #s-2: 8 roots x 12 s behind a 30 s rpc).
                row["identity"] = "unknown"
                row["identity_error"] = "stats call failed; daemon busy"
            # Only carry health keys that are ACTIONABLE, so a healthy row stays
            # as small as it is today and a sick one is impossible to miss.
            if health.get("memory_read_ok") is False:
                row["memory_read_ok"] = False
                row["memory_read_error"] = health.get("memory_read_error")
            if health.get("slot_bound") is False:
                row["serving_legacy_catalog"] = True
                row["db_file"] = health.get("db_file")
                row["active_slot"] = health.get("active_slot")
            b = health.get("store_bytes")
            if isinstance(b, int) and b > STORE_BYTES_ALERT:
                row["store_bytes"] = b
            # A daemon holding PRIVATE model workers means the fleet is split
            # (bug-024): N torch processes oversubscribe one CPU and every
            # hook rerank times out, while every other signal reads healthy.
            workers = health.get("workers") or {}
            if any(v in ("private", "in-process") for v in workers.values()):
                row["private_workers"] = workers
            # A graph derived by code that is no longer running (bug-039).
            # Two states, two treatments (ch-bsd plan-12 #b-3): a store that
            # carries a stamp from a DIFFERENT version is hot — that is the
            # incident. A store that was never stamped is carried and not hot,
            # because on the release that introduces stamping that is every
            # store in the fleet, and an alert on all eight rows at once is an
            # alert nobody reads again. It stops being unstamped at its next
            # ingest, with no gate to remember to turn back on.
            derive = health.get("derive") or {}
            # `_store_health` catches a failing `derive_status` into
            # `derive_error` and drops the `derive` key entirely — so until
            # this line NOTHING read that field, and any error on the derive
            # path removed the alert instead of raising it: a store whose
            # graph is stale AND whose detector is broken read exactly like a
            # clean one (found 2026-10-06 by two plan-12 guard tests that had
            # been failing since 15.1 shipped — bug-072).
            if health.get("derive_error"):
                row["derive_error"] = health["derive_error"]
            if derive.get("stale"):
                if derive.get("never_stamped"):
                    row["derive_unstamped"] = True
                elif derive.get("behind_code"):
                    # Only this is hot. Gating on version INEQUALITY instead
                    # would fire on all eight stores within two days — 34
                    # version bumps in ten days, six repos that never re-ingest
                    # — at roughly 1-in-34 signal (ch-bsd plan-12 r2). The
                    # deriving code moving is the condition bug-039 is about.
                    row["derive_stale"] = derive.get("oldest_version") or "?"
                else:
                    row["derive_version_drift"] = derive.get("oldest_version") or "?"
            out.append(row)
        return _annotate_identity(out)

    def _queue_alert_loop(self) -> None:
        if QUEUE_ALERT_INTERVAL_S <= 0:
            _log("queue-alert disabled (RMX_HUB_QUEUE_ALERT_INTERVAL <= 0)")
            return
        while not self._stop.is_set():
            self._stop.wait(QUEUE_ALERT_INTERVAL_S)
            if self._stop.is_set():
                break
            try:
                self._queue_alert_once()
            except Exception as e:
                _log(f"queue-alert error: {e}")
            # Reap on the same tick that publishes: the producer owns its own
            # retention, and a sweep needing its own thread is a thread that can
            # go missing without anyone noticing.
            self._bus_retention_once()
            self._prune_http_markers_once()

    def _prune_http_markers_once(self) -> int:
        """Drop the verb host's `idempotency-pending.jsonl` records past their 7 days (R8's
        retention, the daemon's flush tick does the same for a store); a failure is logged. A
        hub with no HTTP socket has no markers to prune."""
        host = httpsock.registered_host()
        if host is None or self._http is None:
            return 0
        try:
            n = host.prune_markers(global_store_root())
        except OSError as exc:
            _log(f"idempotency marker prune failed: {exc!r}")
            return 0
        if n:
            _log(f"idempotency pending markers pruned: {n} older than 7 days")
        return n

    def _bus_retention_once(self) -> int:
        """Reap expired messages on the hub's own channels. Returns the count.

        Failure is LOGGED, never swallowed: this sits between the hub and the
        bus, and a sweep that silently stops is indistinguishable from one that
        found nothing to do (CLAUDE.md #no-silent-failures). It also must not
        kill the alert tick it rides on.
        """
        if BUS_RETENTION_DAYS <= 0:
            return 0
        total = 0
        for channel in BUS_RETENTION_CHANNELS:
            try:
                out = self.bus.reap_channel(
                    channel, older_than_days=BUS_RETENTION_DAYS)
            except Exception as e:
                _log(f"bus retention failed on {channel}: "
                     f"{type(e).__name__}: {e}")
                continue
            n = out.get("purged", 0)
            total += n
            if n:
                _log(f"bus retention: purged {n} message(s) from {channel} "
                     f"older than {BUS_RETENTION_DAYS:g}d "
                     f"(cutoff {out.get('cutoff')})")
        for prefix in BUS_RETENTION_PREFIXES:
            try:
                out = self.bus.reap_prefix(prefix, older_than_days=BUS_RETENTION_DAYS)
            except Exception as e:
                _log(f"bus retention failed on {prefix}*: "
                     f"{type(e).__name__}: {e}")
                continue
            n = out.get("purged", 0)
            total += n
            if n:
                _log(f"bus retention: purged {n} message(s) from {prefix}* "
                     f"older than {BUS_RETENTION_DAYS:g}d "
                     f"(cutoff {out.get('cutoff')})")
        return total

    def _queue_alert_once(self) -> bool:
        """One tick of the queue alert: gather, gate, publish. Returns True
        when an alert was published. Factored out so the PUBLISH is testable
        with a fake bus (bsd-plan1-r2 #m-3)."""
        queues = self._gather_queues()
        pending = self.bus.refinement_queue("pending")
        pending_ids = {str(c.get("id")) for c in pending}
        hot = [q for q in queues if _queue_row_is_hot(q)]
        # A hot row is news EVERY tick — it means something is wrong now, and
        # suppressing the repeat would trade alert fatigue for a missed
        # incident. A pending candidate is news ONCE, when it arrives.
        #
        # The gate used to be `hot or pending_refine`, so a single candidate
        # left pending re-published the entire fleet snapshot on every tick
        # forever: five identical alerts on 2026-09-16 with every row clean,
        # caused by one bus-test candidate from two days earlier whose body was
        # the string "hi" (bug-043). Same alert-fatigue shape the `derive_stale`
        # gate was designed twice to avoid, missed on the sibling condition.
        announced = getattr(self, "_alerted_refinements", frozenset())
        new_refine = pending_ids - set(announced)

        # The sibling operand, fixed second (bug-048 / ch-bsd #s-3). The
        # comment above argued "a hot row is news EVERY tick" WITHOUT the
        # firing rate, and the rate says otherwise: 37 of 60 live messages
        # carried a hot row, and this project sat at `stale_files: 37` for 23
        # consecutive ticks — 13 h 47 m of identical alerts. A steady,
        # unchanging stale count is not an incident recurring every 30 minutes;
        # it is ONE incident. So `hot` gets what the refinement branch got:
        # news on arrival, news on a MATERIAL change, and a rare re-assert so
        # suppression never becomes amnesia.
        hot_sig = _hot_signature(hot)
        prev_sig = getattr(self, "_alerted_hot", frozenset())
        last_assert = getattr(self, "_hot_asserted_at", 0.0)
        now = time.time()
        hot_is_news = bool(hot) and (
            hot_sig != prev_sig
            or (now - last_assert) >= HOT_REASSERT_S
        )
        if hot_is_news or new_refine:
            self.bus.publish(
                "global:queues",
                {"queues": queues, "refinement_pending": len(pending)},
                sender="hub", mtype="alert",
            )
            # Only what we actually announced. An id that drains and later
            # reappears is a new arrival, not the old backlog.
            self._alerted_refinements = frozenset(pending_ids)
            self._alerted_hot = hot_sig
            if hot:
                self._hot_asserted_at = now
            return True
        # Quiet tick: forget ids that have DRAINED, so the same id arriving
        # again later reads as a new candidate rather than the old backlog.
        self._alerted_refinements = frozenset(set(announced) & pending_ids)
        # Same for hot: a row that CLEARS is forgotten, so its return reads as
        # a new incident rather than a continuation of the old one.
        self._alerted_hot = hot_sig
        if not hot:
            self._hot_asserted_at = 0.0
        return False

    # -- shared model workers ----
    def _start_models(self) -> None:
        """Stand up the fleet-wide embedder + reranker.

        Best-effort by design: if the socket cannot be bound, every daemon
        falls back to its own private worker and the fleet keeps serving —
        it just costs the memory this exists to save. The hub must never be
        a single point of failure for dense retrieval.
        """
        if os.environ.get("RMX_HUB_MODELS", "1") in ("0", "false", "False"):
            _log("shared model workers disabled (RMX_HUB_MODELS=0)")
            return
        try:
            from refmatrix.modelsrv import ModelServer
            srv = ModelServer(log=_log)
            if srv.start():
                self._models = srv
                srv.warm()
        except Exception as e:
            _log(f"shared model workers failed to start: {e!r}")

    def _stop_models(self) -> None:
        srv, self._models = self._models, None
        if srv is None:
            return
        try:
            srv.stop()
        except Exception as e:
            _log(f"shared model workers stop failed: {e!r}")

    def _op_models(self, args: dict) -> dict:
        """Status of the shared workers — which are loaded, where they listen."""
        if self._models is None:
            return {"enabled": False}
        return {"enabled": True, **self._models.status()}

    # -- socket server ----
    def serve_sock(self) -> None:
        sp = hub_sock_path()
        sp.parent.mkdir(parents=True, exist_ok=True)
        if sp.exists():
            sp.unlink()
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(sp))
        srv.listen(16)
        srv.settimeout(1.0)
        self._sock = srv
        _log(f"hub sock listening at {sp}")
        while not self._stop.is_set():
            try:
                conn, _ = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._handle, args=(conn,), daemon=True).start()
        try:
            srv.close()
            sp.unlink()
        except OSError:
            pass

    def dispatch(self, op: str, args: dict) -> dict:
        """One hub op and its reply envelope, `{"ok": True, "result": ...}` or `{"ok": False,
        "error": "<Type>: <message>"}`: THE handler `hub.sock`'s connections run and the one
        the hub's own verb host runs in process (task 24.3 d7), so the two never differ in the
        words of a refusal."""
        handler = self.OPS.get(op)
        if handler is None:
            return {"ok": False, "error": f"unknown op: {op}"}
        try:
            return {"ok": True, "result": handler(args)}
        except Exception as e:  # noqa: BLE001 -- the op's failure is the reply, as on hub.sock
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}

    def _handle(self, conn: socket.socket) -> None:
        try:
            buf = b""
            conn.settimeout(5.0)
            while not buf.endswith(b"\n"):
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
            req = json.loads(buf.decode())
            op = req.get("op")
            if op == "bus_sub":
                self._stream_bus_sub(conn, req.get("args") or {})
                return
            resp = self.dispatch(op, req.get("args") or {})
        except Exception as e:
            resp = {"ok": False, "error": f"{type(e).__name__}: {e}"}
        try:
            conn.sendall((json.dumps(resp) + "\n").encode())
        except OSError:
            pass
        finally:
            conn.close()

    def _stream_bus_sub(self, conn: socket.socket, args: dict) -> None:
        """Long-lived subscription: stream newline-JSON messages until the
        client disconnects. Optionally replays `history` backlog first."""
        patterns = args.get("channels") or args.get("patterns") or ["*"]
        if isinstance(patterns, str):
            patterns = [patterns]
        sub = self.bus.subscribe(patterns)
        conn.settimeout(1.0)
        try:
            backlog = int(args.get("history", 0))
            if backlog and len(patterns) == 1 and not patterns[0].endswith(("*", ":")):
                for m in self.bus.history(patterns[0], backlog):
                    conn.sendall((json.dumps(m) + "\n").encode())
            while not self._stop.is_set():
                try:
                    msg = sub.q.get(timeout=1.0)
                except Exception:
                    # idle: probe the socket so a dead client is noticed
                    try:
                        conn.sendall(b"")
                    except OSError:
                        break
                    continue
                try:
                    conn.sendall((json.dumps(msg) + "\n").encode())
                except OSError:
                    break
        finally:
            self.bus.unsubscribe(sub)
            try:
                conn.close()
            except OSError:
                pass

    # -- run ----
    def run(self, *, host: str = "127.0.0.1", serve_http: bool = True) -> None:
        hub_home().mkdir(parents=True, exist_ok=True)
        _cap_launchd_logs()          # task 33.2 D8: first thing at start
        # One hub per home, decided before this hub claims hub.pid or binds a
        # socket. The live hub holds hub.lock for its whole life; the port
        # alone cannot say so, because a hub binds it last and a second hub
        # started inside that window (rmx ui, a detached hub start) used to
        # overwrite hub.pid, rebind hub.sock and models.sock, lose the
        # uvicorn bind and release the pid file the live hub depends on
        # (bug-129, ch-bsd r1 s1 / r2 s1-r2).
        self._lock = _take_hub_lock()
        if self._lock is None:
            _log("another hub holds hub.lock — not starting")
            return
        # A port held WITHOUT the lock is an orphan uvicorn (a zombie hub, or
        # a hub from before the lock); it would make the HTTP server fail to
        # bind. A headless install never binds the port, so it is not asked.
        if serve_http and _http_available():
            other = _pid_on_port(self.port)
            if other and other != os.getpid():
                _log(f"hub port {self.port} already in use by pid {other} — run "
                     f"`rmx hub stop` (reaps the orphan) or kill it; not starting")
                _drop_hub_lock(self._lock)
                return
        _claim_pid_file(os.getpid())
        _log(f"hub starting pid={os.getpid()} port={self.port}")
        # First: every daemon we are about to start or supervise should find
        # the shared socket already listening, or it spawns a private worker
        # pair and keeps it for its lifetime.
        self._start_models()
        try:
            ensure_global_daemon()
            discovery.register_root(global_store_root())  # watchdog supervises it
        except Exception as e:
            _log(f"global store init failed: {e}")
        self.watchdog.start()
        self.scheduler.start()
        self._alert_thread = threading.Thread(
            target=self._queue_alert_loop, name="rmx-hub-queue-alert", daemon=True)
        self._alert_thread.start()
        # Bound BEFORE `hub.sock` accepts (the control socket's first answer therefore means the
        # verb socket is bound or its absence is reported in `hub_info`); a refusal is a log line
        # and `http_error`, never a stop (task 24.3 R1).
        self._start_http_sock()
        threading.Thread(target=self.serve_sock, name="rmx-hub-sock",
                         daemon=True).start()

        def _sig(_signum, _frame):
            self._stop.set()
        for s in (signal.SIGTERM, signal.SIGINT):
            try:
                signal.signal(s, _sig)
            except ValueError:
                pass  # not main thread

        if serve_http:
            try:
                self._serve_http(host)
                return
            except ImportError:
                _log("fastapi/uvicorn not installed — supervising headless "
                     "(install refmatrix[ui] for the web UI)")
        # Headless idle loop.
        while not self._stop.is_set():
            self._stop.wait(1.0)
        self.shutdown()

    def _start_http_sock(self) -> None:
        """Bind `hub-http.sock` and start the hub's verb host on it (task 24.3 R1, R7, d1).
        Every reason there is no socket is `_http_error` and one `hub.log` line; `hub.sock`
        serves on regardless."""
        path = hub_http_sock_path()
        n = len(os.fsencode(str(path)))
        host = None
        if os.environ.get("RMX_HUB_HTTP", "1").strip() == "0":
            self._http_error = "disabled by RMX_HUB_HTTP=0"
        elif n >= httpsock.SUN_PATH_MAX:
            self._http_error = (f"HTTP socket path {path} is {n} bytes; AF_UNIX allows at most "
                                f"{httpsock.SUN_PATH_MAX - 1} (macOS sun_path)")
        else:
            try:
                host = httpsock.load_host()
            except ImportError as exc:
                self._http_error = f"the verb host cannot be imported: {exc!r}"
            else:
                if host is None:
                    self._http_error = httpsock.NO_HOST_ERROR
        if self._http_error is None:
            try:
                if path.exists() or path.is_symlink():
                    path.unlink()                   # a predecessor's: hub.lock says it is gone
                server = host.serve_hub(self, path)
                server.bind()
                server.start()
            except Exception as exc:  # noqa: BLE001 -- recorded and logged; hub.sock serves on
                self._http_error = f"bind failed: {path}: {exc!r}"
            else:
                self._http = server
                self._http_sock = os.path.abspath(path)
        if self._http_error is not None:
            _log(f"{HUB_HTTP_SOCK} NOT bound: {self._http_error}")
        else:
            _log(f"{HUB_HTTP_SOCK} listening at {self._http_sock}")

    def _serve_http(self, host: str) -> None:
        import uvicorn  # noqa: F401  (ImportError bubbles to run())
        from refmatrix.ui.server import create_app
        # The port preflight runs at the top of run(), before this hub claims
        # hub.pid or binds a socket. Without it, an orphan still holding the
        # port (a zombie hub whose control socket died but whose uvicorn
        # survived) makes uvicorn fail to bind inside its thread; the thread
        # dies, the serve loop falls through to shutdown(), and the user sees
        # "hub started pid=X" immediately followed by "not running". It checks
        # for an active LISTENer via lsof rather than a probe bind() — a probe
        # without SO_REUSEADDR false-positives on a port in TIME_WAIT from a
        # just-stopped hub, which uvicorn (SO_REUSEADDR) would bind fine.
        app = create_app(self)
        config = uvicorn.Config(app, host=host, port=self.port,
                                log_level="warning")
        server = uvicorn.Server(config)

        # Run uvicorn in a thread so we can watch self._stop.
        th = threading.Thread(target=server.run, daemon=True)
        th.start()
        while not self._stop.is_set() and th.is_alive():
            self._stop.wait(0.5)
        server.should_exit = True
        th.join(timeout=5)
        self.shutdown()

    def shutdown(self) -> None:
        _log("hub stopping")
        # Models first: they hold ~900 MB across two children and no state,
        # so reaping them early gives the memory back and unlinks the socket
        # so daemons fail over to private workers immediately instead of
        # blocking on a socket nobody is accepting on.
        self._stop_models()
        self.watchdog.stop()
        if self._http is not None:
            # task 24.3 R1: the selector stops first (no new request is read), then the verb lane
            # drains without waiting out a 25 s request: its thread ends with the verb, and the
            # socket file is unlinked here.
            self._http.stop(timeout_s=2.0)
            for lane in self._http.lanes.values():
                lane.pool.shutdown(wait=False, cancel_futures=True)
        _release_pid_file(os.getpid())
        _drop_hub_lock(getattr(self, "_lock", None))


# ---- lifecycle (module-level, for the CLI) --------------------------------


def _http_available() -> bool:
    """Whether the `[ui]` extra (fastapi + uvicorn) is installed — the hub
    serves HTTP only then, and supervises headless otherwise."""
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in ("fastapi", "uvicorn"))


_HUB_LOCK_HELD = None  # this process's hub.lock file, while it holds it


def _forget_hub_lock_in_child() -> None:
    """At fork, the child closes its copy of hub.lock WITHOUT unlocking.

    flock belongs to the open file description, which a fork shares, and
    O_CLOEXEC fires only on exec. Until bug-129 r4 the hub forked daemons
    without exec (`daemon.spawn_daemon` from the UI's daemon start and the
    bus's refinement accept), and a daemon kept a dead hub's lock alive for
    its whole life, so every later hub stood down (ch-bsd r3 b1-r3). Those
    sites now exec; this hook covers any fork that remains. Closing the copy drops only the
    child's reference; LOCK_UN here would release the PARENT's lock."""
    global _HUB_LOCK_HELD
    if _HUB_LOCK_HELD is not None:
        _HUB_LOCK_HELD.close()
        _HUB_LOCK_HELD = None


os.register_at_fork(after_in_child=_forget_hub_lock_in_child)


def _take_hub_lock():
    """Take hub.lock for the life of this process, or None if another hub
    holds it. The kernel releases it when the process dies, and forked
    children drop their copy (`_forget_hub_lock_in_child`), so a dead hub
    never leaves it held."""
    import fcntl
    global _HUB_LOCK_HELD
    f = open(hub_home() / HUB_LOCK, "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    _HUB_LOCK_HELD = f
    return f


def _drop_hub_lock(lock) -> None:
    """Unlock, then close. Unlocking releases the lock for every descriptor
    that shares it, so a child that somehow still holds a copy cannot keep
    a stopped hub's lock."""
    import fcntl
    global _HUB_LOCK_HELD
    if lock is None:
        return
    try:
        fcntl.flock(lock, fcntl.LOCK_UN)
    finally:
        lock.close()
        if _HUB_LOCK_HELD is lock:
            _HUB_LOCK_HELD = None


def _claim_pid_file(pid: int) -> None:
    """Write hub.pid whole (tmp + rename), so a reader never sees it half
    written."""
    p = hub_pid_path()
    tmp = p.with_name(f"{p.name}.{pid}.tmp")
    tmp.write_text(str(pid))
    os.replace(tmp, p)


def _release_pid_file(pid: int | None) -> bool:
    """Remove hub.pid only while it still names `pid`. Returns True if removed.

    bug-129 (2026-10-15): the live hub ran with `hub_pid()` None. The measured
    cause was the test suite: two `stop_hub` tests ran without an `RMX_HOME`
    and released the live file. Every stopper — `Hub.shutdown` and
    `stop_hub` — still goes through this one check, so neither a stray caller
    nor a successor that wrote its pid inside a stop can lose another hub's
    file. A declined release is logged, so the next one is visible."""
    held = hub_pid()
    if pid is None or held != pid:
        if hub_pid_path().exists():
            _log(f"hub.pid names {held if held is not None else 'no readable pid'}, "
                 f"not {pid}: left in place")
        return False
    try:
        hub_pid_path().unlink()
    except FileNotFoundError:
        return False
    return True


def hub_pid() -> int | None:
    p = hub_pid_path()
    if not p.exists():
        return None
    try:
        return int(p.read_text().strip())
    except (ValueError, OSError):
        return None


def is_running() -> bool:
    """A hub is up if its control socket answers ping."""
    sp = hub_sock_path()
    if not sp.exists():
        return False
    try:
        return rpc("ping", timeout=0.5).get("ok", False)
    except Exception:
        return False


def rpc(op: str, args: dict | None = None, *, timeout: float = 30.0) -> dict:
    """Send a control-RPC to the running hub. Returns the parsed response."""
    sp = hub_sock_path()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(str(sp))
        s.sendall((json.dumps({"op": op, "args": args or {}}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
        return json.loads(buf.decode()) if buf else {"ok": False, "error": "no response"}
    finally:
        s.close()


def subscribe_stream(patterns, *, history: int = 0):
    """Connect to the hub bus and yield messages as they arrive. Blocks;
    the caller breaks out (e.g. KeyboardInterrupt). Closes on hub shutdown."""
    if isinstance(patterns, str):
        patterns = [patterns]
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(str(hub_sock_path()))
    s.sendall((json.dumps({"op": "bus_sub",
                           "args": {"channels": patterns, "history": history}}) + "\n").encode())
    buf = b""
    try:
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                line = line.strip()
                if line:
                    yield json.loads(line)
    finally:
        s.close()


def spawn_hub(*, port: int = DEFAULT_PORT, host: str = "127.0.0.1",
              wait: float = 5.0) -> int:
    """Fork a detached hub process and wait until it answers. Idempotent."""
    if is_running():
        return hub_pid() or -1
    pid = os.fork()
    if pid == 0:  # child
        os.setsid()
        # Detach stdio.
        devnull = os.open(os.devnull, os.O_RDWR)
        os.dup2(devnull, 0)
        os.dup2(devnull, 1)
        os.dup2(devnull, 2)
        try:
            Hub(port=port).run(host=host)
        finally:
            os._exit(0)
    # parent
    deadline = time.time() + wait
    while time.time() < deadline:
        if is_running():
            return hub_pid() or pid
        time.sleep(0.1)
    return pid


def _pid_on_port(port: int) -> int | None:
    """PID of the process LISTENing on `port`, or None. Best-effort via lsof
    (no extra dep). Used to find/reap a hub orphan that lost its control
    socket but still holds the HTTP port."""
    import subprocess
    try:
        out = subprocess.run(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
            capture_output=True, text=True, timeout=5).stdout.split()
    except Exception:
        return None
    for tok in out:
        if tok.isdigit():
            return int(tok)
    return None


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def stop_hub(*, timeout: float = 15.0, port: int = DEFAULT_PORT) -> bool:
    """Ask the hub to stop; fall back to SIGTERM, then reap any orphan still
    holding the HTTP port. Returns True if nothing is left running."""
    if is_running():
        try:
            rpc("stop", timeout=2.0)
        except Exception:
            pass
    pid = hub_pid()
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not is_running():
            _release_pid_file(pid)
            break
        if pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                break
            except OSError:
                pass
        time.sleep(0.2)
    # The control socket and the port go dark before the hub has stopped its
    # model workers (4-5 s in every live stop since 2026-10-07) and released
    # hub.lock; reporting "stopped" then let a successor that is not the
    # same launchd job (`hub stop && hub start`, `hub stop && rmx ui`) find
    # the lock held and stand down (bug-129 r3 s1-r3). Wait for the process.
    while pid and _pid_alive(pid) and time.time() < deadline:
        time.sleep(0.1)
    # Reap a port-orphan: a zombie hub whose control socket is dead (so
    # is_running()/rpc can't reach it) but whose uvicorn still squats the
    # port, blocking every future `hub start`. The socket-based stop above
    # is blind to it; kill it by port.
    orphan = _pid_on_port(port)
    if orphan and orphan != os.getpid():
        try:
            os.kill(orphan, signal.SIGTERM)
            for _ in range(15):
                time.sleep(0.2)
                if _pid_on_port(port) != orphan:
                    break
            else:
                os.kill(orphan, signal.SIGKILL)
        except OSError:
            pass
    return (not is_running() and _pid_on_port(port) is None
            and not (pid and _pid_alive(pid)))


def graceful_stop(root: Path, *, grace: float) -> bool:
    """The hub's view of `daemon.graceful_stop` (signal first, then the
    grace, never SIGKILL) with the decision logged. One implementation for
    the watchdog, the adoption path and `rmx daemon stop` (ch-bsd plan-4 r2
    #b-3: r1 fixed the order here and left the daemon's sibling behind)."""
    report: dict = {}
    ok = daemon_mod.graceful_stop(root, grace=grace, report=report)
    _log(f"graceful stop {root}: {report} → {'stopped' if ok else 'still alive'}")
    return ok


# How long a persistent hot fleet stays quiet before it re-asserts itself.
# Far longer than the 30-minute tick — the point is that a standing incident is
# not re-announced on the tick, while a fleet that is STILL broken tomorrow
# morning says so rather than being silently forgotten (bug-048).
HOT_REASSERT_S = float(os.environ.get("RMX_HOT_REASSERT_S") or 6 * 3600)

# Below this ratio, a change in a row's stale count is the same incident
# breathing (37 -> 38 -> 36), not a new one. An order of magnitude is a real
# escalation and does re-alert.
_HOT_ESCALATION_RATIO = 4.0


def _hot_bucket(n: int) -> int:
    """Coarse magnitude bucket for a hot row's count.

    The alert must fire when a backlog gets MATERIALLY worse and stay quiet
    while it jitters. Bucketing by powers of `_HOT_ESCALATION_RATIO` gives both
    from one comparison: 37 and 38 share a bucket, 10 and 400 do not.
    """
    n = int(n or 0)
    if n <= 0:
        return 0
    b, edge = 1, 1.0
    while n > edge * _HOT_ESCALATION_RATIO:
        edge *= _HOT_ESCALATION_RATIO
        b += 1
    return b


def _hot_signature(hot: "list[dict]") -> frozenset:
    """Identity of the CURRENT incident set: which stores are hot, why, and
    roughly how badly. Two ticks with the same signature are the same incident,
    so the second one is not news (bug-048 / ch-bsd #s-3)."""
    sig = set()
    for q in hot:
        name = str(q.get("project") or q.get("name") or q.get("root") or "?")
        # The REASONS, not just the count: a row that was hot for stale files
        # and is now also hot for a dev tree is a different incident.
        reasons = tuple(sorted(
            k for k in ("memory_read_ok", "serving_legacy_catalog", "store_bytes",
                        "dev_tree", "private_workers", "derive_stale")
            if (q.get(k) is False if k == "memory_read_ok" else bool(q.get(k)))
        ))
        if q.get("identity") == "unknown":
            reasons = reasons + ("identity_unknown",)
        sig.add((name, _hot_bucket(q.get("stale_files") or 0), reasons))
    return frozenset(sig)


def _queue_row_is_hot(q: dict) -> bool:
    """Does this per-project queue row warrant a `global:queues` alert?
    Stale work, a failing memory read, a legacy catalog binding, an oversize
    store — and, since 0.68.1, a daemon running a tree other than the one
    its venv belongs to (`dev_tree`). ch-bsd bsd-plan1 #b-1: the identity
    used to ride along only when something ELSE was hot."""
    return bool((q.get("stale_files") or 0) > 0
                or q.get("memory_read_ok") is False
                or q.get("serving_legacy_catalog")
                or q.get("store_bytes")
                or q.get("dev_tree")
                # a daemon whose tree cannot be verified is not clean either
                # (bsd-plan1-r2 #m-4: orderly at 0.65.0, no code_path)
                or q.get("identity") == "unknown"
                # the fleet split onto private/in-process models: every other
                # signal reads healthy while the shared reranker takes 16-25 s
                # for a pool it scores in 0.7 s alone (bug-024)
                or bool(q.get("private_workers"))
                # a graph derived by code that is not running (bug-039). Only
                # the STAMPED-and-different case; `derive_unstamped` is carried
                # and stays cold on purpose (ch-bsd plan-12 #b-3)
                or bool(q.get("derive_stale")))


def _daemon_identity(root: Path, timeout: float = 2.0) -> dict:
    """What a live daemon reports about the tree it runs. Three shapes:
    `{code_path, dev_tree}` (0.66.3+ daemon), `{unknown: True, version}`
    (an older daemon whose ping carries no code path), `{unknown: True}`
    (no answer). Unknown is NOT clean — every consumer renders it as
    UNVERIFIED (ch-bsd bsd-plan1 #s-3: orderly's 0.65.0 daemon showed as a
    plain green row)."""
    try:
        resp = daemon_mod.call(root, "ping", {}, timeout=timeout, retries=1)
    except Exception:
        return {"unknown": True}
    if not isinstance(resp, dict) or not resp.get("ok"):
        return {"unknown": True}
    r = resp.get("result") or {}
    if not r.get("code_path"):
        return {"unknown": True, "version": r.get("version")}
    if r.get("identity_error"):
        # The daemon could not compute its identity and fell back to
        # refmatrix.__file__ / dev_tree=False. That fallback is a guess, not
        # a verification: unknown, and the error rides along so the operator
        # sees WHY (bsd-plan1-r3 #m-4).
        return {"unknown": True, "version": r.get("version"),
                "error": str(r["identity_error"])}
    return {"code_path": str(r["code_path"]), "dev_tree": bool(r.get("dev_tree")),
            "version": r.get("version")}


def _annotate_identity(rows: list[dict]) -> list[dict]:
    """Stamp identity on every up daemon's queue row: `dev_tree`/`code_path`,
    or `identity: "unknown"` (+ `version`) when the daemon predates the
    ping field. The `global:queues` alert gates on `dev_tree` via
    `_queue_row_is_hot`."""
    for row in rows:
        if not row.get("daemon_up") or row.get("identity") == "unknown":
            continue
        ident = _daemon_identity(Path(row["root"]))
        if ident.get("unknown"):
            row["identity"] = "unknown"
            if ident.get("version"):
                row["version"] = ident["version"]
            if ident.get("error"):
                row["identity_error"] = ident["error"]
        else:
            row["dev_tree"] = ident["dev_tree"]
            row["code_path"] = ident["code_path"]
    return rows


def _hub_identity() -> dict:
    """Which tree THIS hub process runs — computed once, never raises."""
    global _HUB_IDENTITY
    try:
        return _HUB_IDENTITY
    except NameError:
        pass
    try:
        from refmatrix import upgrade as _up
        ident = _up.runtime_identity()
        _HUB_IDENTITY = {"version": ident.get("version"),
                         "code_path": str(ident["import_path"]),
                         "dev_tree": bool(ident["dev_tree"]),
                         "dev_reason": ident.get("dev_reason")}
    except Exception as e:  # noqa: BLE001 — identity must never take the hub down
        import refmatrix
        _HUB_IDENTITY = {"version": getattr(refmatrix, "__version__", None),
                         "code_path": str(getattr(refmatrix, "__file__", "?")),
                         "dev_tree": False, "identity_error": str(e)}
    return _HUB_IDENTITY


def status() -> dict:
    running = is_running()
    info: dict[str, Any] = {"running": running, "pid": hub_pid(),
                            "sock": str(hub_sock_path()), "home": str(hub_home())}
    if running:
        try:
            r = rpc("hub_info")
            if r.get("ok"):
                info.update(r["result"])
        except Exception:
            pass
    return info
