"""A REAL daemon whose writer lock the test holds (task-hook-writes-queue RED, 2026-11-24).

Not a test module (no `test_` prefix): the harness `tests/test_hook_install_and_promote.py`,
`tests/test_save_state.py` and `tests/test_hook_writes.py` share for the hook-writes queue
(23.1 R11 on an interim spool; bug-309, bug-177).

WHY this harness and not `_PingOnlyDaemon`. bug-309's failure is a real daemon whose single
writer (`Daemon._store_lock`, the real `_FairLock`) is held by other work while the Stop hook's
`focus summarize --promote` waits on it: 72 of 136 promotes timed out at 8.04 s (measured
2026-11-24). `_PingOnlyDaemon` is a socket that answers `ping` and never answers anything else,
so it cannot show what the fix is about: the timed-out dial that is still queued inside the
daemon and LANDS when the writer frees, the drain on the daemon's own flush tick, the boot drain
after a crash. CLAUDE.md test discipline rule 4: busy / held behaviour runs on a real daemon,
never a patched `ping` / `daemon.call` / `daemon_status`.

What it is: `Daemon(root).serve_forever()` on the main thread of a CHILD process (the daemon a
user runs is its own process too, so SIGKILL is a real daemon death), plus ONE test-owned thread
in that child that acquires and releases the real `d._store_lock` when a control file appears and
disappears. Nothing below the socket is faked: the dispatcher, the ops, the flush tick, the
snapshot tick and the Store are the shipped ones. The holder is the only seam, registered in
`workflow/test_mock_registry.md`; T0.9 (c)'s test-daemon kit (`tests/daemons.py`, `hold_writer()`,
not built yet) replaces it when it lands (re-pointed 2026-11-27, L301: 23.2 has no requirement for it).

The child's argv carries `rmx-held-writer` so `discovery.pid_is_rmx` reads it as an rmx process,
as it reads a real daemon's (`.../bin/rmx daemon start`).
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

from tests.task21_1_support import rmx_env
from tests.timing import HANG_GUARD_S, wait_for

_CHILD = r'''
import os, sys, threading, time
from pathlib import Path
from refmatrix import daemon as dm

root, ctl = Path(sys.argv[2]), Path(sys.argv[3])
if sys.argv[6] == "1":
    # The verb host registers on import (ADR 0008 #host-registration), as `rmx daemon start`
    # imports it: without it this daemon binds no `rmxd-http.sock` (bug-626, `http=True`).
    import refmatrix.verbs_host  # noqa: F401
gate = sys.argv[4] == "1"
watch = sys.argv[5]
d = (dm.Daemon(root, watch_root=Path(watch), watch_debounce_ms=50) if watch
     else dm.Daemon(root))


def _put(name, text):
    tmp = ctl / f".{name}.tmp"
    tmp.write_text(text)
    os.replace(tmp, ctl / name)


if gate:
    # The yield gate (task bug-586 #harness). The ingest bodies look the factory up at call
    # time, so wrapping the module attribute reaches both. `_yield` parks BEFORE the real one,
    # with the lock held and the job's binding installed; `between` (run while the real yield
    # has the lock released) records what the writer is bound to, then runs the original.
    _real_factory = dm._partition_keeping_yield

    def _gated_factory(dd, sleep_s, between=None):
        def _between():
            with open(ctl / "released", "a") as f:
                f.write(dd._st().partition_name + "\n")
            if between is not None:
                between()

        real = _real_factory(dd, sleep_s, _between)

        def _yield():
            if (ctl / "park").exists():
                _put("writer", str(id(dd.store)))
                _put("parked", str(len(dd._store_lock._waiters)))
                while (ctl / "park").exists():
                    _put("waiters", str(len(dd._store_lock._waiters)))
                    time.sleep(0.01)
            real()
            # 0930-B2: the writer Store each yield hands back to the job (after reacquiring)
            with open(ctl / "writers", "a") as f:
                f.write(f"{id(dd.store)}\n")
        return _yield

    dm._partition_keeping_yield = _gated_factory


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


threading.Thread(target=_holder, name="test-writer-holder", daemon=True).start()
d.serve_forever()
'''

# No model loads in a held-writer test: nothing here embeds or reranks, and a cold private
# worker load (~7-8 s, bug-184 r6) is exactly the kind of wait the suite must not sit out.
QUIET_ENV = {"RMX_NO_EMBED_WARMUP": "1", "RMX_RERANK": "0"}


class HeldWriterDaemon:
    """A real daemon child on `root` whose `_store_lock` the test holds with `hold()` and frees
    with `release()`. `flush_s` is the child's `RMX_DAEMON_FLUSH_S`: the flush tick that runs
    the hook-writes drain (D2). A test that must see the BOOT drain alone passes 3600.

    `yield_gate=True` (task bug-586 `#harness`, 2026-12-06): the child wraps
    `dm._partition_keeping_yield`, the factory both cooperative ingest bodies call. While
    `park()` is set, the returned `_yield` parks BEFORE calling the real one (the lock held, the
    job's binding installed), writing `parked` = the lock's waiter count when it parked and
    refreshing `waiters` while it waits; `unpark()` lets it go. The wrapped `between` appends the
    writer's bound partition name to `released` (the real yield runs it with the lock
    released), then calls the original. 0930-B2: `writer` holds `id()` of the writer Store when
    the yield parked, and each yield appends the writer's `id()` to `writers` once it has
    reacquired the lock (`writer()`, `writers()`). The real yield, dispatcher, ops, pools, ticks
    and Store are unchanged. `watch_root` starts the daemon's own watcher on that directory with a 50 ms
    debounce. `http=True` (bug-626, 2026-12-07): the child imports `refmatrix.verbs_host` as
    `rmx daemon start` does, so the daemon binds `rmxd-http.sock` and serves the mod's verb
    requests beside line-JSON."""

    def __init__(self, root: Path, *, flush_s: float = 1.0, yield_gate: bool = False,
                 watch_root: "Path | None" = None, http: bool = False, **extra):
        from refmatrix import daemon as dm
        self.root = Path(root)
        self.ctl = self.root.parent / "held-writer.ctl"
        self.ctl.mkdir(exist_ok=True)
        for f in ("hold", "held", "park", "parked", "waiters", "released", "writer",
                  "writers"):
            (self.ctl / f).unlink(missing_ok=True)
        self.env = rmx_env(self.root, RMX_DAEMON_FLUSH_S=flush_s, **{**QUIET_ENV, **extra})
        self.log = open(self.root.parent / "held-writer.stderr.log", "wb")
        self.proc = subprocess.Popen(
            [sys.executable, "-c", _CHILD, "rmx-held-writer", str(self.root), str(self.ctl),
             "1" if yield_gate else "0", str(watch_root) if watch_root is not None else "",
             "1" if http else "0"],
            env=self.env, cwd=str(self.root.parent), stdout=self.log, stderr=subprocess.STDOUT)
        try:
            wait_for(lambda: self.proc.poll() is not None or dm.ping(self.root, timeout=0.5,
                                                                     retries=0),
                     what=f"the held-writer daemon on {self.root} to answer ping")
        except AssertionError:
            self.stop()
            raise
        if self.proc.poll() is not None:
            self.log.close()
            raise RuntimeError(f"held-writer daemon exited rc={self.proc.returncode} before "
                               f"it answered: {self.stderr_tail()}")

    @property
    def pid(self) -> int:
        return self.proc.pid

    def stderr_tail(self, n: int = 3000) -> str:
        p = self.root.parent / "held-writer.stderr.log"
        return p.read_text(errors="replace")[-n:] if p.exists() else ""

    def hold(self) -> None:
        (self.ctl / "hold").write_text("1")
        wait_for(lambda: (self.ctl / "held").exists() or self.proc.poll() is not None,
                 what="the holder thread to take the daemon's _store_lock")
        assert self.proc.poll() is None, f"daemon died taking the hold: {self.stderr_tail()}"

    def is_held(self) -> bool:
        return (self.ctl / "held").exists()

    # ---- the yield gate (yield_gate=True) ----

    def park(self) -> None:
        """The next cooperative-ingest yield parks before it releases the lock."""
        (self.ctl / "park").write_text("1")

    def unpark(self) -> None:
        (self.ctl / "park").unlink(missing_ok=True)

    def _int(self, name: str) -> "int | None":
        try:
            return int((self.ctl / name).read_text())
        except (OSError, ValueError):
            return None

    def parked(self) -> "int | None":
        """The lock's waiter count when a yield parked, or None while none has."""
        return self._int("parked")

    def waiters(self) -> "int | None":
        """The lock's waiter count, refreshed while a yield is parked."""
        return self._int("waiters")

    def writer(self) -> "int | None":
        """`id()` of the daemon's writer Store when a yield parked (0930-B2), or None."""
        return self._int("writer")

    def writers(self) -> list:
        """`id()` of the writer Store after each yield reacquired the lock, in order (0930-B2:
        a writer swapped inside a yield shows as a second id)."""
        p = self.ctl / "writers"
        return [int(x) for x in p.read_text().split()] if p.exists() else []

    def released(self) -> list:
        """The writer's bound partition at each yield's release, in order."""
        p = self.ctl / "released"
        return p.read_text().splitlines() if p.exists() else []

    def release(self) -> None:
        (self.ctl / "hold").unlink(missing_ok=True)
        wait_for(lambda: not (self.ctl / "held").exists() or self.proc.poll() is not None,
                 what="the holder thread to release the daemon's _store_lock")

    def kill(self) -> None:
        """A real daemon death: SIGKILL, no shutdown path runs."""
        if self.proc.poll() is None:
            os.kill(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=HANG_GUARD_S)
        self.log.close()

    def stop(self) -> None:
        (self.ctl / "hold").unlink(missing_ok=True)
        (self.ctl / "park").unlink(missing_ok=True)   # a parked job would hold the shutdown
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=HANG_GUARD_S)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=HANG_GUARD_S)
        if not self.log.closed:
            self.log.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()


# ---- shared readers -----------------------------------------------------------------------------

SPOOL = "hook_writes.spool"


def spool_dir(root: Path) -> Path:
    return Path(root) / SPOOL


def spool_files(root: Path) -> list[Path]:
    """The pending entries: `*.json` directly in the spool dir (not `bad/`, not `*.tmp`)."""
    d = spool_dir(root)
    return sorted(p for p in d.glob("*.json") if p.is_file()) if d.is_dir() else []


def facts_events(root: Path, *, op: str, name: str) -> list[dict]:
    """facts.log events of `op` for `name`, in log order."""
    import json
    from refmatrix.store import LOG_FILENAME
    p = Path(root) / LOG_FILENAME
    out = []
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("op") == op and ev.get("name") == name:
            out.append(ev)
    return out


def flat(text: str) -> str:
    """Whitespace-normalised text: rich wraps long lines at the console width."""
    return " ".join(text.split())
