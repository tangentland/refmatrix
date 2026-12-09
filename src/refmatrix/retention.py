"""Telemetry retention (task 33.2, plan-33 POP row 1o; spec
`workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.2-telemetry-retention.md`).

Why. `cli.log` (66 MiB), `query.log` and the recall event log (156 MiB, 12.7 MiB a day) were
bare appends never reaped, and `hook_failures.jsonl` grew under a persistent failure (bug-333).
The rule (L450, L454, L537, Q289): the four ledgers rotate at 10 MiB; each class keeps 60 days
or 128 MiB, whichever comes first; a segment past either is rolled up (kept forever) and then
OFFERED to the user, never deleted unasked; `rmx telemetry retention --archive DIR | --delete`
is the answer.

The pieces, each the one home of its rule:

- **The writers' append** (`append`, D1): `jsonl_ledger.append_line` under the ledger's lock.
  Only the store's daemon passes `rotate_at` (`rotate_at`: set only in the process that called
  `install` for that root), so only its own appends close a segment (D2 point 1). A close
  raises the rotate event: it only queues the event and wakes the tick thread.
- **The rotate event** (D2b): `on_rotate(name, fn)` registers a subscriber in this process;
  `install` registers the three built-ins `rollup`, `limits`, `summary` in that order. Events
  are dispatched on the daemon's tick thread (`rmxd-factslog`), subscribers in registration
  order; each (segment, subscriber) done is recorded in `telemetry-retention.json`, so a
  restart runs only what is missing, and a raising subscriber is one `rmxd.log` line and a
  count in status.
- **The tick** (`tick`, D2 point 2): the backstop. A full run (the first tick of a daemon, then
  daily) finishes or starts a split, closes a class no daemon append closed, cuts a live file's
  rows past the keep time into a segment, rolls a grown segment's tail (point 7) and runs the
  limits; every tick dispatches any event still undone (a crash between a close and its
  subscribers).
- **The rollup** (`roll_segment`, D2 point 4, D4): one row per (segment, day, key) appended to
  `<class>.rollup.jsonl`, each carrying the byte range it covers (`from_byte`, `to_byte`), so a
  segment is never rolled twice over the same bytes, and a grown tail is a supplement keyed by
  its first byte.
- **The offer and the answer** (D3): `offer_line` for SessionStart, `answer` for `rmx telemetry
  retention`.
- **Lifetime counts** (`class_units`): the rollup for what it covers, raw rows for the rest.

Engine module (ADR 0006 L1): stdlib, `jsonl_ledger`, and the ledgers' names from `telemetry`
and `instructions` at load (each imports this module only inside a function, so no cycle).
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Callable

from refmatrix import jsonl_ledger

# The names are their writers' (`telemetry`, `instructions`): one spelling each (task 21.1 AC-9)
from refmatrix.instructions import HOOK_FAILURES_REL as HOOK_FAILURES  # noqa: E402
from refmatrix.telemetry import CLI_LOG_NAME, EVENTS_NAME, LOG_NAME  # noqa: E402

CLASSES = (CLI_LOG_NAME, LOG_NAME, EVENTS_NAME, HOOK_FAILURES)
STATE_NAME = "telemetry-retention.json"

SEGMENT_ENV = "RMX_TELEMETRY_SEGMENT_BYTES"
CLASS_MAX_ENV = "RMX_TELEMETRY_CLASS_MAX_BYTES"
KEEP_DAYS_ENV = "RMX_TELEMETRY_KEEP_DAYS"
NOW_ENV = "RMX_RETENTION_NOW"
SEGMENT_BYTES = 10 * 1024 * 1024
CLASS_MAX_BYTES = 128 * 1024 * 1024
KEEP_DAYS = 60
# A full tick run at most this often per daemon (its first tick always runs one).
FULL_EVERY_S = 86_400.0
BUILTINS = ("rollup", "limits", "summary")

Subscriber = Callable[[Path, str, Path, str], Any]


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        v = int(float(raw))
    except ValueError:
        raise ValueError(f"{name}={raw!r} is not a number") from None
    return v if v > 0 else default


def segment_bytes() -> int:
    return _env_int(SEGMENT_ENV, SEGMENT_BYTES)


def class_max_bytes() -> int:
    return _env_int(CLASS_MAX_ENV, CLASS_MAX_BYTES)


def keep_days() -> int:
    return _env_int(KEEP_DAYS_ENV, KEEP_DAYS)


def now() -> float:
    """The retention clock: `RMX_RETENTION_NOW` (epoch seconds, the test knob) or the wall."""
    raw = os.environ.get(NOW_ENV)
    if raw and raw.strip():
        try:
            return float(raw)
        except ValueError:
            raise ValueError(f"{NOW_ENV}={raw!r} is not epoch seconds") from None
    return time.time()


def today() -> str:
    return time.strftime("%Y-%m-%d", time.localtime(now()))


def _days_between(a: str, b: str) -> int:
    """Whole days from day `a` to day `b` (both `YYYY-MM-DD`)."""
    ta = time.mktime(time.strptime(a, "%Y-%m-%d"))
    tb = time.mktime(time.strptime(b, "%Y-%m-%d"))
    return int(round((tb - ta) / 86_400.0))


# ---- the registry and the event queue (D2b; one per daemon process) ------------------------------

_lock = threading.RLock()
_registry: "list[tuple[str, Subscriber]]" = []
_daemon_root: "Path | None" = None
_queue: "collections.deque[tuple[Path, str, Path, str]]" = collections.deque()
_wake: "threading.Event | None" = None
_log_fn: "Callable[[str], None] | None" = None


def on_rotate(name: str, fn: Subscriber) -> None:
    """Register `fn(root, class, segment, reason)` for every closed segment. A name already
    registered is replaced in its place (A1: the daemon's start installs the built-ins)."""
    with _lock:
        for i, (n, _f) in enumerate(_registry):
            if n == name:
                _registry[i] = (name, fn)
                return
        _registry.append((name, fn))


def subscribers() -> "list[tuple[str, Subscriber]]":
    with _lock:
        return list(_registry)


def install(root: Path, *, log: "Callable[[str], None]", wake: threading.Event) -> None:
    """The store's daemon owns its root's retention: its appends close segments and its tick
    thread dispatches the events. Registers the built-ins `rollup`, `limits`, `summary`."""
    global _daemon_root, _wake, _log_fn
    with _lock:
        _daemon_root = Path(root).resolve()
        _wake = wake
        _log_fn = log
    on_rotate("rollup", _sub_rollup)
    on_rotate("limits", _sub_limits)
    on_rotate("summary", _sub_summary)


def uninstall() -> None:
    global _daemon_root, _wake, _log_fn
    with _lock:
        _daemon_root = None
        _wake = None
        _log_fn = None


def _say(msg: str) -> None:
    fn = _log_fn
    if fn is not None:
        fn(msg)


def rotate_at(root: "Path | str") -> "int | None":
    """The segment size when this process is `root`'s daemon, else None (D1: a CLI, hook or
    hub process only appends)."""
    d = _daemon_root
    if d is None:
        return None
    try:
        if Path(root).resolve() != d:
            return None
    except OSError:
        return None
    try:
        return segment_bytes()
    except ValueError as e:
        # a malformed knob never fails the append it rides on: said once, nothing closes
        # until it is fixed (the tick's run says it too, per class)
        global _knob_said
        if not _knob_said:
            _knob_said = True
            _say(f"telemetry retention: {e}; no segment closes on an append until it is fixed")
        return None


_knob_said = False


def raise_event(root: Path, cls: str, seg: Path, reason: str) -> None:
    """Queue a close and wake the tick thread. Never runs a subscriber here: the append that
    closed the segment returns at once."""
    with _lock:
        _queue.append((Path(root), cls, Path(seg), reason))
        w = _wake
    if w is not None:
        w.set()


def append(path: "Path | str", line: "str | bytes") -> jsonl_ledger.AppendResult:
    """THE telemetry ledger append (D1): the writer's own serialized line(s), under the lock;
    the store's daemon closes a full segment and raises the event. Raises `OSError`."""
    path = Path(path)
    res = jsonl_ledger.append_line(path, line, rotate_at=rotate_at(path.parent))
    if res.closed is not None:
        raise_event(path.parent, path.name, res.closed, "size")
    return res


# ---- the state file ----------------------------------------------------------------------------

def state_path(root: Path) -> Path:
    return Path(root) / STATE_NAME


def load_state(root: Path) -> dict:
    """`telemetry-retention.json`, or an empty state. A file that is not a JSON object raises
    `ValueError` (the caller says it; it is never read as empty, which would offer again)."""
    p = state_path(root)
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    st = json.loads(raw)
    if not isinstance(st, dict):
        raise ValueError(f"{p} is not a JSON object")
    return st


def _save_state(root: Path, st: dict) -> None:
    p = state_path(root)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(st, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def update_state(root: Path, fn: "Callable[[dict], Any]") -> Any:
    """Read-modify-write the state under its own `jsonl_ledger.locked` (D2b)."""
    with jsonl_ledger.locked(state_path(root)):
        st = load_state(root)
        out = fn(st)
        _save_state(root, st)
        return out


def _cls_state(st: dict, cls: str) -> dict:
    c = st.setdefault("classes", {}).setdefault(cls, {})
    c.setdefault("segments", {})
    c.setdefault("offers", {})
    return c


# ---- rollup keys (D4) ----------------------------------------------------------------------------

def row_day(cls: str, row: dict) -> "str | None":
    """A row's day (D2 point 3): its `ts` prefix for `cli.log` and `query.log` (local) and
    the recall event log (UTC), the epoch's local day for `hook_failures.jsonl`."""
    ts = row.get("ts")
    if cls == HOOK_FAILURES:
        if isinstance(ts, (int, float)) and not isinstance(ts, bool):
            try:
                return time.strftime("%Y-%m-%d", time.localtime(ts))
            except (OverflowError, OSError, ValueError):
                return None
        return None
    if isinstance(ts, str) and len(ts) >= 10:
        return ts[:10]
    return None


def row_count(row: dict) -> int:
    """The calls a row stands for: a `cli.log` count row (D9) is its `count`; every other 1."""
    c = row.get("count")
    if (row.get("outcome") == "empty" and isinstance(c, int) and not isinstance(c, bool)
            and c > 0):
        return c
    return 1


def row_key(cls: str, row: dict) -> "tuple[dict, dict | None]":
    """(key, sum) of one row under D4. No session, name, query id, argv or body in a key; every
    field is one the writer wrote or a pure function of them fixed when the row is rolled."""
    if cls == "cli.log":
        from refmatrix import telemetry as tel
        cmd = (row.get("cmd") if row.get("invocation") == "mod"
               else tel._subcommand_of(row.get("argv") or []))
        key = {"cmd": cmd, "source": row.get("source"), "phase": row.get("phase"),
               "outcome": tel._outcome_of(row)}
        lat = row.get("latency_ms")
        ob = row.get("out_bytes")
        return key, {"latency_ms": lat if isinstance(lat, int) else 0,
                     "out_bytes": ob if isinstance(ob, int) else 0,
                     "out_bytes_rows": 1 if isinstance(ob, int) else 0}
    if cls == "query.log":
        lat = row.get("latency_ms")
        return ({"kind": row.get("kind"), "source": row.get("source"),
                 "invocation": row.get("invocation"), "outcome": row.get("outcome")},
                {"latency_ms": lat if isinstance(lat, int) else 0,
                 "zero_rows": 1 if row.get("cardinality") == 0 else 0})
    if cls == EVENTS_NAME:
        return ({"channel": row.get("channel"), "invocation": row.get("invocation"),
                 "stage": row.get("stage"), "scope": row.get("scope"),
                 "kind": row.get("kind")}, None)
    from refmatrix.instructions import USAGE_ERROR_RE
    kind = row.get("kind")
    return ({"kind": kind if isinstance(kind, str) and kind else "dispatcher",
             "hook": row.get("hook"),
             "usage_error": bool(USAGE_ERROR_RE.search(str(row.get("stderr") or "")))}, None)


def rollup_path(root: Path, cls: str) -> Path:
    return Path(root) / f"{cls}.rollup.jsonl"


def read_rollup(root: Path, cls: str) -> "list[dict]":
    """The class's rollup rows; a line that is not a JSON object raises `ValueError` (the
    rollup is the lifetime count: a damaged line is said, never skipped)."""
    p = rollup_path(root, cls)
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return []
    out = []
    for n, ln in enumerate(data.splitlines(), 1):
        if not ln.strip():
            continue
        r = jsonl_ledger._parse(ln)
        if r is None:
            raise ValueError(f"{p}:{n} is not a JSON object")
        out.append(r)
    return out


def _seg_name(r: dict) -> str:
    return Path(str(r.get("segment"))).name


def coverage(rows: "list[dict]") -> "dict[str, int]":
    """{segment name: the end of the bytes its rollup rows cover}."""
    cov: "dict[str, int]" = {}
    for r in rows:
        tb = r.get("to_byte")
        if isinstance(tb, int):
            name = _seg_name(r)
            cov[name] = max(cov.get(name, 0), tb)
    return cov


def _aggregate(cls: str, seg_name: str, data: bytes, from_byte: int) -> "list[dict]":
    groups: "dict[tuple, dict]" = {}
    bad = 0
    for ln in data.splitlines():
        if not ln.strip():
            continue
        row = jsonl_ledger._parse(ln)
        if row is None:
            bad += 1
            continue
        try:
            key, sm = row_key(cls, row)
        except Exception as e:  # noqa: BLE001 -- a row the key cannot read is unreadable, counted
            bad += 1
            _say(f"telemetry rollup: {seg_name}: a row's key could not be read "
                 f"({type(e).__name__}: {e}); counted unreadable")
            continue
        day = row_day(cls, row)
        gk = (day, json.dumps(key, sort_keys=True))
        g = groups.get(gk)
        if g is None:
            g = groups[gk] = {"segment": seg_name, "day": day, "class": cls, "key": key,
                              "rows": 0, "sum": None}
        g["rows"] += row_count(row)
        if sm is not None:
            acc = g["sum"] or {}
            for k, v in sm.items():
                acc[k] = acc.get(k, 0) + v
            g["sum"] = acc
    end = from_byte + len(data)
    out = []
    for g in groups.values():
        g["from_byte"], g["to_byte"] = from_byte, end
        out.append(g)
    if bad or not out:
        out.append({"segment": seg_name, "class": cls, "unreadable": bad,
                    "from_byte": from_byte, "to_byte": end})
    return out


def roll_segment(root: Path, cls: str, seg: Path) -> "tuple[int, int]":
    """Roll the bytes of `seg` no rollup row covers yet (D2 points 4 and 7): the whole segment
    the first time, a grown tail as a supplement keyed by its first byte. Only whole lines are
    rolled. Under the rollup's lock, so two rollers never roll the same bytes. Returns (rows
    rolled, the byte the tail started at); (0, size) when nothing was left to roll."""
    root, seg = Path(root), Path(seg)
    rp = rollup_path(root, cls)
    with jsonl_ledger.locked(rp):
        cov = coverage(read_rollup(root, cls)).get(seg.name, 0)
        with open(seg, "rb") as fh:
            fh.seek(cov)
            data = fh.read()
        cut = data.rfind(b"\n")
        data = data[:cut + 1] if cut >= 0 else b""
        if not data and cov > 0:
            return 0, cov
        rows = _aggregate(cls, seg.name, data, cov)
        payload = "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")
        fd = os.open(rp, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, payload)
        finally:
            os.close(fd)
    if cov > 0:
        _say(f"telemetry supplement: {seg.name} grew past its rolled size {cov}; rolled its tail "
             f"({sum(int(r.get('rows') or 0) for r in rows)} row(s))")
    return sum(int(r.get("rows") or 0) for r in rows), cov


# ---- the built-in subscribers (D2b) ------------------------------------------------------------

def _sub_rollup(root: Path, cls: str, seg: Path, reason: str) -> None:
    if Path(seg).exists():
        roll_segment(root, cls, Path(seg))


def _sub_limits(root: Path, cls: str, seg: Path, reason: str) -> None:
    apply_limits(root, cls)


def _sub_summary(root: Path, cls: str, seg: Path, reason: str) -> None:
    """Q293 = a (L540): one `rmxd.log` line per closed segment from its rollup."""
    name = Path(seg).name
    rows = [r for r in read_rollup(root, cls) if _seg_name(r) == name]
    n = sum(int(r.get("rows") or 0) for r in rows if "unreadable" not in r)
    bad = sum(int(r.get("unreadable") or 0) for r in rows if "unreadable" in r)
    days = sorted({str(r.get("day")) for r in rows if r.get("day")})
    errs = sum(int(r.get("rows") or 0) for r in rows if "unreadable" not in r
               and isinstance(r.get("key"), dict)
               and (r["key"].get("outcome") == "error"
                    or (cls == HOOK_FAILURES)))
    rate = f"{(100.0 * errs / n):.1f}%" if n else "n/a"
    extra = ""
    if cls == EVENTS_NAME:
        prompts = sum(int(r.get("rows") or 0) for r in rows if isinstance(r.get("key"), dict)
                      and r["key"].get("stage") == "delivered")
        try:
            size = Path(seg).stat().st_size
        except OSError:
            size = 0
        extra = (f", hook bytes per delivered item {size // prompts}" if prompts
                 else ", hook bytes per delivered item n/a")
    span = f"{days[0]}..{days[-1]}" if days else "no day"
    _say(f"telemetry summary {name}: {n} row(s), {len(days)} day(s) {span}, error rate "
         f"{rate}, {bad} unreadable{extra}")


# ---- dispatch ----------------------------------------------------------------------------------

def _record_close(root: Path, cls: str, seg: Path, reason: str) -> None:
    try:
        size = seg.stat().st_size
    except OSError:
        size = None

    def fn(st: dict) -> None:
        c = _cls_state(st, cls)
        s = c["segments"].setdefault(seg.name, {})
        if "closed_at" not in s:
            s.update({"closed_at": time.time(), "reason": reason, "bytes_at_close": size})
            c["last_close"] = {"at": time.time(), "segment": seg.name, "reason": reason}
    update_state(root, fn)


def dispatch(root: Path, cls: str, seg: Path, reason: str) -> "dict[str, str]":
    """Run every registered subscriber that has not run for `seg`, in registration order, on THIS
    thread (the tick's). Each is recorded done (with its outcome) as it finishes, so a restart
    runs only what is missing; a raising one is one log line and a count in status, and the
    next one runs. Returns {subscriber: "ok" | "failed"} for the ones run now."""
    root, seg = Path(root), Path(seg)
    _record_close(root, cls, seg, reason)
    outcomes: "dict[str, str]" = {}
    for name, fn in subscribers():
        st = load_state(root)
        done = (_cls_state(st, cls)["segments"].get(seg.name) or {}).get("done") or {}
        if name in done:
            continue
        err: "str | None" = None
        try:
            fn(root, cls, seg, reason)
        except Exception as e:  # noqa: BLE001 -- said and counted; the next subscriber runs
            err = f"{type(e).__name__}: {e}"
            _say(f"telemetry subscriber {name} failed on {seg.name} ({cls}): {err}")
        outcomes[name] = "failed" if err else "ok"

        def rec(st: dict, name=name, err=err) -> None:
            c = _cls_state(st, cls)
            s = c["segments"].setdefault(seg.name, {})
            s.setdefault("done", {})[name] = "failed" if err else "ok"
            if err:
                c["subscriber_failures"] = int(c.get("subscriber_failures") or 0) + 1
                c["last_error"] = f"{name} on {seg.name}: {err}"
        update_state(root, rec)
    if outcomes:
        ok = sum(1 for v in outcomes.values() if v == "ok")
        failed = [k for k, v in outcomes.items() if v != "ok"]
        offered = seg.name in (_cls_state(load_state(root), cls)["offers"])
        try:
            size = seg.stat().st_size
        except OSError:
            size = 0
        _say(f"telemetry close {seg.name}: class {cls}, reason {reason}, {size} bytes, offered "
             f"{'yes' if offered else 'no'}; subscribers {ok} ok"
             + (f", {len(failed)} failed ({', '.join(failed)})" if failed else ""))
    return outcomes


def _pending(root: Path) -> "list[tuple[str, Path]]":
    """(class, segment) of every on-disk segment some registered subscriber has not done (D2
    point 2 (e)): a crash or a stop between a close and its subscribers."""
    names = [n for n, _f in subscribers()]
    if not names:
        return []
    st = load_state(root)
    out = []
    for cls in CLASSES:
        if jsonl_ledger.split_in_flight(Path(root) / cls):
            continue
        segs = (_cls_state(st, cls)["segments"])
        for _n, p in jsonl_ledger.segments(Path(root) / cls):
            done = (segs.get(p.name) or {}).get("done") or {}
            if any(n not in done for n in names):
                out.append((cls, p))
    return out


def dispatch_pending(root: Path, *, catch_up: bool = True) -> int:
    """Dispatch the queued events, then (`catch_up`) every not-yet-done segment. Returns events
    run."""
    root = Path(root)
    n = 0
    while True:
        with _lock:
            ev = _queue.popleft() if _queue else None
        if ev is None:
            break
        r, cls, seg, reason = ev
        if Path(r).resolve() != root.resolve():
            continue
        dispatch(root, cls, seg, reason)
        n += 1
    if not catch_up:
        return n
    for cls, seg in _pending(root):
        st = load_state(root)
        reason = ((_cls_state(st, cls)["segments"].get(seg.name) or {}).get("reason")
                  or "size")
        dispatch(root, cls, seg, reason)
        n += 1
    return n


# ---- the tick's full run (D2 point 2) ----------------------------------------------------------

def _greedy_chunks(fh, size: int):
    """Yield the file's bytes cut at line boundaries into chunks of at most `size` bytes (a
    line longer than `size` is a chunk of its own)."""
    cur: "list[bytes]" = []
    n = 0
    for ln in fh:
        if cur and n + len(ln) > size:
            yield b"".join(cur)
            cur, n = [], 0
        cur.append(ln)
        n += len(ln)
    if cur:
        yield b"".join(cur)


def _write_segment(seg: Path, data: bytes) -> None:
    tmp = seg.with_name(f".{seg.name}.{os.getpid()}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, seg)


def _split(root: Path, cls: str) -> "list[Path]":
    """D2 point 2 (c): split `<class>.rotating` into segments of at most the segment size, at
    line boundaries, in order: the first number to `.seq`, each segment by temp + rename,
    `.rotating` removed, then `.seq` removed. A rerun after a crash reads the same first number
    and writes the same names. Returns the segments written."""
    live = Path(root) / cls
    rot = jsonl_ledger.rotating_path(live)
    seqf = jsonl_ledger.rotating_seq_path(live)
    out: "list[Path]" = []
    if rot.exists():
        first = jsonl_ledger.read_rotating_seq(live)
        if first is None:
            first = jsonl_ledger.next_seq(live)
            tmp = seqf.with_name(f".{seqf.name}.tmp")
            tmp.write_text(f"{first}\n", encoding="utf-8")
            os.replace(tmp, seqf)
        size = segment_bytes()
        with open(rot, "rb") as fh:
            for k, chunk in enumerate(_greedy_chunks(fh, size)):
                seg = jsonl_ledger.segment_path(live, first + k)
                if not (seg.exists() and seg.stat().st_size == len(chunk)):
                    _write_segment(seg, chunk)
                out.append(seg)
        rot.unlink()
        _say(f"telemetry split {cls}: {len(out)} segment(s) from {out[0].name if out else '-'}")
    if seqf.exists():
        seqf.unlink()
    return out


def _close_live(root: Path, cls: str, reason: str) -> "Path | None":
    """D2 point 2 (b): rename the whole live file to the next segment, under its lock."""
    live = Path(root) / cls
    with jsonl_ledger.locked(live):
        if not live.exists() or jsonl_ledger.split_in_flight(live):
            return None
        seg = jsonl_ledger.segment_path(live, jsonl_ledger.next_seq(live))
        os.rename(live, seg)
    return seg


def _age_cut(root: Path, cls: str) -> "Path | None":
    """D2 point 2 (a): a live file whose oldest rows are past the keep time has those rows (the
    leading run of them) sealed into a segment; the rest stays live. A rewrite of a file under
    the segment size, under its lock."""
    live = Path(root) / cls
    td, keep = today(), keep_days()
    with jsonl_ledger.locked(live):
        try:
            data = live.read_bytes()
        except FileNotFoundError:
            return None
        lines = data.splitlines(keepends=True)
        cut = 0
        old = 0
        for i, ln in enumerate(lines):
            if not ln.endswith(b"\n"):
                break                              # a partial last line stays live
            row = jsonl_ledger._parse(ln) if ln.strip() else None
            day = row_day(cls, row) if row is not None else None
            if row is None:
                continue                           # carried with the run it sits in
            if day is None or _days_between(day, td) <= keep:
                break
            old += 1
            cut = i + 1
        if not old:
            return None
        seg = jsonl_ledger.segment_path(live, jsonl_ledger.next_seq(live))
        _write_segment(seg, b"".join(lines[:cut]))
        tmp = live.with_name(f".{live.name}.{os.getpid()}.age.tmp")
        tmp.write_bytes(b"".join(lines[cut:]))
        os.replace(tmp, live)
    return seg


def _segment_last_day(root: Path, cls: str, seg: Path, rows: "list[dict]") -> "str | None":
    days = [str(r.get("day")) for r in rows if _seg_name(r) == seg.name and r.get("day")
            and "unreadable" not in r]
    return max(days) if days else None


def _segment_first_day(rows: "list[dict]", name: str) -> "str | None":
    days = [str(r.get("day")) for r in rows if _seg_name(r) == name and r.get("day")
            and "unreadable" not in r]
    return min(days) if days else None


def apply_limits(root: Path, cls: str) -> "list[str]":
    """D2 point 3 and 5: offer every segment past 60 days (its newest row's day), then, oldest
    first, segments until the live file and the segments not offered fit the class size. Each
    is rolled up first. The live file is never offered; nothing is deleted. Returns the names
    newly offered."""
    root = Path(root)
    live = root / cls
    if jsonl_ledger.split_in_flight(live):
        return []
    segs = [p for _n, p in jsonl_ledger.segments(live)]
    for p in segs:
        roll_segment(root, cls, p)              # rollup first (point 4)
    rows = read_rollup(root, cls)
    st = load_state(root)
    offers = _cls_state(st, cls)["offers"]
    td, keep, cmax = today(), keep_days(), class_max_bytes()
    new: "dict[str, dict]" = {}

    def offered(name: str) -> bool:
        return name in offers or name in new

    for p in segs:
        last = _segment_last_day(root, cls, p, rows)
        if last is not None and _days_between(last, td) > keep:
            new[p.name] = {"reason": "age"}
    try:
        total = live.stat().st_size if live.exists() else 0
    except OSError:
        total = 0
    sizes = {}
    for p in segs:
        try:
            sizes[p.name] = p.stat().st_size
        except FileNotFoundError:
            sizes[p.name] = 0
    total += sum(sizes[p.name] for p in segs if not offered(p.name))
    for p in segs:
        if total <= cmax:
            break
        if offered(p.name):
            continue
        new[p.name] = {"reason": "size"}
        total -= sizes[p.name]
    if not new:
        return []
    at = time.time()
    for name, o in new.items():
        o.update({"class": cls, "segment": name, "bytes": sizes.get(name, 0),
                  "first_day": _segment_first_day(rows, name),
                  "last_day": _segment_last_day(root, cls, root / name, rows),
                  "offered_at": at})

    def fn(st: dict) -> "list[str]":
        c = _cls_state(st, cls)
        added = []
        for name, o in new.items():
            if name not in c["offers"]:
                c["offers"][name] = o
                added.append(name)
        return added
    added = update_state(root, fn)
    for name in added:
        o = new[name]
        _say(f"telemetry offer {name}: class {cls}, reason {o['reason']}, {o['bytes']} bytes, "
             f"{o['first_day']}..{o['last_day']}; kept until the user answers "
             f"(rmx telemetry retention)")
    return added


def full_run(root: Path) -> "dict[str, dict]":
    """One run of the tick's daily step over the four classes, each on its own: a failure in
    one is one log line, recorded in status, and the next class runs (plan `#counted`)."""
    root = Path(root)
    report: "dict[str, dict]" = {}
    # `hook_failures.jsonl` first: its lifetime count is what SessionStart reads (D3's cost),
    # so its segments are rolled before the large classes' work
    for cls in (HOOK_FAILURES,) + tuple(c for c in CLASSES if c != HOOK_FAILURES):
        out = {"closed": [], "offered": [], "error": None}
        try:
            live = root / cls
            seg = segment_bytes()
            closed: "list[tuple[Path, str]]" = []
            if jsonl_ledger.split_in_flight(live):
                closed += [(p, "size") for p in _split(root, cls)]
            size = live.stat().st_size if live.exists() else 0
            if size > 2 * seg:
                with jsonl_ledger.locked(live):
                    if live.exists() and not jsonl_ledger.split_in_flight(live):
                        os.rename(live, jsonl_ledger.rotating_path(live))
                closed += [(p, "size") for p in _split(root, cls)]
            elif size >= seg:
                p = _close_live(root, cls, "size")
                if p is not None:
                    closed.append((p, "size"))
            else:
                p = _age_cut(root, cls)
                if p is not None:
                    closed.append((p, "age"))
            for p, reason in closed:
                dispatch(root, cls, p, reason)
            # D2 point 7 rides on point 4's "rollup first": `apply_limits` rolls every segment's
            # bytes past its rolled size before it judges, so a grown segment's late tail is
            # rolled once here (a supplement keyed by its first byte, `roll_segment`)
            out["offered"] = apply_limits(root, cls)
            out["closed"] = [p.name for p, _r in closed]
        except Exception as e:  # noqa: BLE001 -- said and recorded; the next class runs
            out["error"] = f"{type(e).__name__}: {e}"
            _say(f"telemetry retention {cls} FAILED: {out['error']}")
        report[cls] = out

        def rec(st: dict, cls=cls, out=out) -> None:
            c = _cls_state(st, cls)
            c["last_tick"] = time.time()
            if out["error"]:
                c["last_error"] = f"tick: {out['error']}"
        try:
            update_state(root, rec)
        except (OSError, ValueError) as e:
            _say(f"telemetry retention {cls}: the state was not written: {e}")
        st = load_state(root) if state_path(root).exists() else {}
        c = _cls_state(st, cls)
        on_disk = [n for n in c["offers"] if (root / n).exists()]
        _say(f"telemetry tick {cls}: closed {len(out['closed'])} "
             f"({', '.join(out['closed']) or '-'}), newly offered {len(out['offered'])}, "
             f"offered {len(on_disk)}" + (f", FAILED {out['error']}" if out["error"] else ""))
    return report


def begin_splits(root: Path) -> "list[str]":
    """D2 point 2 (c)'s first step at the daemon's start: each live file over twice the segment
    size is renamed to `<class>.rotating` (under its lock; a rename only). Returns the classes."""
    out = []
    seg = segment_bytes()
    for cls in CLASSES:
        live = Path(root) / cls
        with jsonl_ledger.locked(live):
            try:
                size = live.stat().st_size
            except FileNotFoundError:
                continue
            if size > 2 * seg and not jsonl_ledger.split_in_flight(live):
                os.rename(live, jsonl_ledger.rotating_path(live))
                out.append(cls)
    return out


def tick(root: Path, *, full: bool, catch_up: bool = True) -> None:
    """The daemon tick's retention step: a full run when due (else any split in flight is
    finished), then the queued events and (`catch_up`, the interval tick's) every event still
    undone. A wake (a close, the daemon's start) passes `catch_up=False`: it runs only what
    raised it, and the backstop stays the interval's. Raises only for a state it cannot read
    (the caller logs it)."""
    root = Path(root)
    if full:
        full_run(root)
    else:
        for cls in CLASSES:
            if jsonl_ledger.split_in_flight(root / cls):
                for p in _split(root, cls):
                    dispatch(root, cls, p, "size")
    dispatch_pending(root, catch_up=catch_up)


# ---- status (D3) --------------------------------------------------------------------------------

def status(root: Path) -> "dict[str, dict]":
    """`retention[<class>]` of `rmx daemon status --json` (red-332 A1): last_tick (null before
    any run), last_close, offered {count, bytes}, subscriber_failures, last_error."""
    root = Path(root)
    try:
        st = load_state(root)
    except (OSError, ValueError) as e:
        return {cls: {"last_tick": None, "last_close": None,
                      "offered": {"count": 0, "bytes": 0}, "subscriber_failures": 0,
                      "last_error": f"{STATE_NAME} unreadable: {e}"} for cls in CLASSES}
    out = {}
    for cls in CLASSES:
        c = _cls_state(st, cls)
        live_offers = [o for n, o in c["offers"].items()
                       if not o.get("removed") and (root / n).exists()]
        out[cls] = {"last_tick": c.get("last_tick"), "last_close": c.get("last_close"),
                    "offered": {"count": len(live_offers),
                                "bytes": sum(int(o.get("bytes") or 0) for o in live_offers)},
                    "subscriber_failures": int(c.get("subscriber_failures") or 0),
                    "last_error": c.get("last_error")}
    return out


def _when(t: "float | None") -> str:
    if not isinstance(t, (int, float)):
        return "never"
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def status_lines(root: Path) -> "list[str]":
    """The text form: one line per class."""
    out = []
    for cls, c in status(root).items():
        lc = c.get("last_close") or {}
        close = (f"{lc.get('segment')} ({lc.get('reason')}, {_when(lc.get('at'))})"
                 if lc else "never")
        line = (f"retention {cls}: last tick {_when(c.get('last_tick'))}, last close {close}, "
                f"offered {c['offered']['count']} ({c['offered']['bytes']} bytes)")
        if c.get("subscriber_failures"):
            line += f", {c['subscriber_failures']} subscriber failure(s)"
        if c.get("last_error"):
            line += f", last error: {c['last_error']}"
        out.append(line)
    return out


# ---- the offer at SessionStart and the answer (D3) -----------------------------------------------

def _offered_on_disk(root: Path, st: dict, classes=CLASSES) -> "list[dict]":
    out = []
    for cls in classes:
        for name, o in sorted(_cls_state(st, cls)["offers"].items()):
            if not o.get("removed") and (Path(root) / name).exists():
                out.append(dict(o, segment=name, **{"class": cls}))
    return out


def _mib(n: float) -> str:
    v = n / (1024 * 1024)
    return f"{v:.1f}" if v < 100 else f"{v:.0f}"


def offer_line(root: Path) -> "list[str]":
    """D3's SessionStart line, once per newly offered segment (the said set kept in
    `telemetry-retention.json`). Reads only that file and stats the offered segments."""
    root = Path(root)
    if not state_path(root).exists():
        return []
    st = load_state(root)
    said = set(st.get("said") or [])
    fresh = [o for o in _offered_on_disk(root, st) if o["segment"] not in said]
    if not fresh:
        return []
    names = [o["segment"] for o in fresh]

    def fn(st: dict) -> None:
        st["said"] = sorted(set(st.get("said") or []) | set(names))
    update_state(root, fn)
    classes = ", ".join(sorted({o["class"] for o in fresh}))
    nbytes = sum(int(o.get("bytes") or 0) for o in fresh)
    return [f"rmx telemetry: {len(fresh)} log segment(s), {_mib(nbytes)} MiB, past "
            f"{keep_days()} days or {_mib(class_max_bytes())} MiB ({classes}): kept until you "
            f"answer: rmx telemetry retention --archive DIR | --delete"]


def listing(root: Path, classes=CLASSES) -> "list[str]":
    st = load_state(Path(root))
    offs = _offered_on_disk(root, st, classes)
    if not offs:
        return [f"no telemetry segment offered ({', '.join(classes)}); "
                f"limits: {keep_days()} days or {_mib(class_max_bytes())} MiB per class"]
    out = [f"{len(offs)} telemetry segment(s) offered (past {keep_days()} days or "
           f"{_mib(class_max_bytes())} MiB), kept until you answer "
           f"(--archive DIR | --delete):"]
    for o in offs:
        out.append(f"  {o['segment']}  {o['class']}  {_mib(int(o.get('bytes') or 0))} MiB  "
                   f"{o.get('first_day')}..{o.get('last_day')}  reason {o.get('reason')}  "
                   f"offered {_when(o.get('offered_at'))}")
    return out


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _mark_removed(root: Path, cls: str, name: str, how: str, dest: "str | None") -> None:
    def fn(st: dict) -> None:
        o = _cls_state(st, cls)["offers"].get(name)
        if o is not None:
            o["removed"] = how
            o["removed_at"] = time.time()
            if dest:
                o["dest"] = dest
    update_state(root, fn)


def _remove_segment(root: Path, cls: str, seg: Path, how: str, dest: "str | None") -> None:
    """The answer takes the class's lock only to remove the segment's file and record it."""
    with jsonl_ledger.locked(Path(root) / cls):
        seg.unlink()
    _mark_removed(root, cls, seg.name, how, dest)


def answer_targets(root: Path, classes=CLASSES) -> "list[dict]":
    return _offered_on_disk(Path(root), load_state(Path(root)), classes)


def archive(root: Path, dest_dir: Path, targets: "list[dict]", store_name: str
            ) -> "tuple[list[str], list[str]]":
    """`--archive DIR`: each listed offered segment rolled first (its tail too), copied to
    `DIR/<store-name>/<class>/`, checked (size and sha256) at the destination, then removed
    from the store. A same-sha destination counts as archived; another sha is refused and the
    segment stays. Returns (lines, segments left)."""
    root = Path(root)
    lines, left = [], []
    for o in targets:
        cls, seg = o["class"], root / o["segment"]
        try:
            roll_segment(root, cls, seg)
            d = Path(dest_dir) / store_name / cls
            d.mkdir(parents=True, exist_ok=True)
            dest = d / seg.name
            size, sha = seg.stat().st_size, _sha256(seg)
            if dest.exists():
                if dest.stat().st_size != size or _sha256(dest) != sha:
                    lines.append(f"refused {seg.name}: {dest} exists with another sha256; "
                                 f"the segment stays in the store")
                    left.append(seg.name)
                    continue
            else:
                tmp = d / f".{seg.name}.{os.getpid()}.partial"
                shutil.copyfile(seg, tmp)
                with open(tmp, "rb") as fh:
                    os.fsync(fh.fileno())
                os.replace(tmp, dest)
                if dest.stat().st_size != size or _sha256(dest) != sha:
                    lines.append(f"refused {seg.name}: the copy at {dest} does not match "
                                 f"(size or sha256); the segment stays in the store")
                    left.append(seg.name)
                    continue
            _remove_segment(root, cls, seg, "archived", str(dest))
            lines.append(f"archived {seg.name} -> {dest} ({size} bytes, sha256 {sha[:12]})")
        except (OSError, ValueError) as e:
            lines.append(f"left {seg.name}: {type(e).__name__}: {e}")
            left.append(seg.name)
    return lines, left


def delete(root: Path, targets: "list[dict]") -> "tuple[list[str], list[str]]":
    """`--delete` after the user's yes: each listed offered segment rolled first, then removed."""
    root = Path(root)
    lines, left = [], []
    for o in targets:
        cls, seg = o["class"], root / o["segment"]
        try:
            roll_segment(root, cls, seg)
            size = seg.stat().st_size
            _remove_segment(root, cls, seg, "deleted", None)
            lines.append(f"deleted {seg.name} ({size} bytes; its rows stay counted in "
                         f"{rollup_path(root, cls).name})")
        except (OSError, ValueError) as e:
            lines.append(f"left {seg.name}: {type(e).__name__}: {e}")
            left.append(seg.name)
    return lines, left


# ---- lifetime counts (D2 point 4; D6) ------------------------------------------------------------

class Unit:
    """One stretch of the class in row order: a file on disk read raw (`path`, rows from byte
    `start`), or a removed segment known only by its rollup counts (`counts`)."""

    def __init__(self, name: str, *, path: "Path | None" = None, start: int = 0,
                 rolled: int = 0, counts: "dict[tuple, int] | None" = None,
                 first_day: "str | None" = None, unreadable: int = 0,
                 held_rolled: int = 0) -> None:
        self.name = name
        self.path = path
        self.start = start
        self.rolled = rolled            # rows the rollup covers in [0, start)
        self.held_rolled = held_rolled  # of the rollup's rows, task U1's held_out ones (bug-732)
        self.counts = counts or {}      # removed segment: {(kind, usage_error): rows}
        self.first_day = first_day
        self.unreadable = unreadable
        self._raw: "tuple[list[dict], int] | None" = None

    def raw(self) -> "tuple[list[dict], int]":
        """(rows, unreadable) of the whole file (a raw unit), in file order."""
        if self._raw is None:
            if self.path is None:
                self._raw = ([], 0)
            else:
                rows, bad = [], 0
                try:
                    data = self.path.read_bytes()
                except FileNotFoundError:
                    data = b""
                for ln in data.splitlines():
                    if not ln.strip():
                        continue
                    r = jsonl_ledger._parse(ln)
                    if r is None:
                        bad += 1
                    else:
                        rows.append(r)
                self._raw = (rows, bad)
        return self._raw

    def tail(self) -> "tuple[list[dict], int]":
        """(rows, unreadable) of the bytes past `start` (the whole file when nothing is rolled);
        a removed segment has none."""
        if self.path is None:
            return [], 0
        if self.start == 0:
            return self.raw()
        rows, bad = [], 0
        try:
            with open(self.path, "rb") as fh:
                fh.seek(self.start)
                data = fh.read()
        except FileNotFoundError:
            data = b""
        for ln in data.splitlines():
            if not ln.strip():
                continue
            r = jsonl_ledger._parse(ln)
            if r is None:
                bad += 1
            else:
                rows.append(r)
        return rows, bad

    def count(self) -> "tuple[int, int]":
        """(rows, unreadable) this unit holds, cheaply: a removed segment's rollup; a rolled
        segment's rollup plus its raw tail; anything else raw."""
        if self.path is None:
            return sum(self.counts.values()), self.unreadable
        rows, bad = self.tail()
        return self.rolled + len(rows), self.unreadable + bad

    def newest(self, k: int) -> "list[dict]":
        """The unit's newest `k` raw rows, in file order (read raw while the file is on disk)."""
        if self.path is None or k <= 0:
            return []
        rows, _bad = self.tail()
        if k > len(rows) and self.start:
            rows, _bad = self.raw()
        return rows[-k:]


def _key_counts(rows: "list[dict]") -> "tuple[dict[tuple, int], int]":
    """A segment's rollup rows as ({(kind, usage_error): rows}, unreadable): the hook_failures
    key (D4); a rollup row with no `usage_error` reads false."""
    counts: "dict[tuple, int]" = {}
    bad = 0
    for r in rows:
        if "unreadable" in r:
            bad += int(r.get("unreadable") or 0)
            continue
        k = r.get("key") if isinstance(r.get("key"), dict) else {}
        ck = (k.get("kind"), bool(k.get("usage_error")))
        counts[ck] = counts.get(ck, 0) + int(r.get("rows") or 0)
    return counts, bad


def _held_out_rolled(rows: "list[dict]") -> int:
    """The rows of a segment's rollup whose D4 key has stage `held_out` (recall-events.jsonl's
    key carries `stage`; no other class's does, so they read 0)."""
    return sum(int(r.get("rows") or 0) for r in rows
               if isinstance(r.get("key"), dict) and r["key"].get("stage") == "held_out")


def class_units(root: Path, cls: str) -> "list[Unit]":
    """The class in row order as units (segments by sequence, removed ones by their rollup;
    a split's `.rotating`; the live file). Raises `ValueError` on a damaged rollup."""
    root = Path(root)
    live = root / cls
    rollup = read_rollup(root, cls)
    by_seg: "dict[str, list[dict]]" = {}
    for r in rollup:
        by_seg.setdefault(_seg_name(r), []).append(r)
    cov = coverage(rollup)
    files = jsonl_ledger.class_files(live)
    on_disk = {p.name: p for p in files}
    prefix = cls + "."

    def seq_of(name: str) -> "int | None":
        t = name[len(prefix):] if name.startswith(prefix) else ""
        return int(t) if len(t) == jsonl_ledger.SEQ_DIGITS and t.isdigit() else None

    named = sorted({n for n in by_seg if seq_of(n) is not None} |
                   {p.name for p in files if seq_of(p.name) is not None},
                   key=lambda n: seq_of(n) or 0)
    units: "list[Unit]" = []
    rot_first = None
    rot = jsonl_ledger.rotating_path(live)
    if rot.exists():
        rot_first = jsonl_ledger.read_rotating_seq(live)
    rot_added = False
    for name in named:
        s = seq_of(name) or 0
        if rot.exists() and rot_first is not None and s >= rot_first:
            if not rot_added:            # `.rotating` stands in for the split's segments
                units.append(Unit(rot.name, path=rot))
                rot_added = True
            continue
        rows = by_seg.get(name, [])
        if name in on_disk or (root / name).exists():
            path = root / name
            c = cov.get(name, 0)
            if c:
                counts, bad = _key_counts(rows)
                units.append(Unit(name, path=path, start=c, rolled=sum(counts.values()),
                                  counts=counts, unreadable=bad,
                                  held_rolled=_held_out_rolled(rows)))
            else:
                units.append(Unit(name, path=path))
        else:
            counts, bad = _key_counts(rows)
            units.append(Unit(name, counts=counts, first_day=_segment_first_day(rows, name),
                              unreadable=bad, held_rolled=_held_out_rolled(rows)))
    if rot.exists() and not rot_added:
        units.append(Unit(rot.name, path=rot))
    if live.exists():
        units.append(Unit(live.name, path=live))
    return units


def lifetime_split(root: Path, cls: str) -> "tuple[int, dict[str, int]]":
    """D2 point 4's lifetime count (the rollup's rows plus the raw rows it does not cover) as
    (rows, {arm: rows}): the rows of task U1's hold-out arm are kept out of `rows` and counted
    by arm (`held_out`, `held_used`; `telemetry.hold_out_arm`, the rule `--agent-usage`'s fold
    uses). U1 AC-8 says that report prints the same counts with and without them, and 33.2
    D4's lifetime line is one of its lines (bug-732). Raw rows go through the rule whole;
    rolled rows by their D4 key's `stage`. A rolled `used` event of a withheld item cannot be
    told apart (its key carries no `ref_query_id`), so it stays in `rows`, as a removed segment
    is in no fold. Classes other than recall-events.jsonl have no hold-out rows."""
    from refmatrix import telemetry
    units = class_units(root, cls)
    total = sum(u.count()[0] for u in units)
    arms: "dict[str, int]" = {}
    if cls != EVENTS_NAME:
        return total, arms
    rolled = sum(u.held_rolled for u in units)
    if rolled:
        arms["held_out"] = rolled
    raw = [r for u in units for r in u.tail()[0]]
    arm_of = telemetry.hold_out_arm(raw)
    for r in raw:
        a = arm_of(r)
        if a:
            arms[a] = arms.get(a, 0) + 1
    return total - sum(arms.values()), arms


# ---- the launchd logs (D8, bug-524's cap; Q290 = a) ----------------------------------------------

LAUNCHD_LOG_MAX_BYTES = 4 * 1024 * 1024


def cap_launchd_logs(base: "Path | str", stem: str) -> "list[str]":
    """The daemon, the hub and the session indexer each check their own `StandardOutPath` and
    `StandardErrorPath` (`<base>/<stem>.stdout.log`, `.stderr.log`) first thing at start, and
    the daemon and the hub again on their loop: one over 4 MiB that IS this process's fd 1 or
    2 (launchd opened it `O_APPEND` and handed it over) is renamed to `<name>.1` (replacing the
    old one) and a fresh file at the path is `dup2`ed onto the fd, so no line is lost and the
    next launch appends to the fresh file. A file that is not this process's descriptor is not
    touched (another process's log). Returns one line per rotation or failure, for the caller
    to say after the swap (so the line lands in the fresh file)."""
    import sys
    out: "list[str]" = []
    for fd, which in ((1, "stdout"), (2, "stderr")):
        p = Path(base) / f"{stem}.{which}.log"
        try:
            sf, sp = os.fstat(fd), os.stat(p)
        except OSError:
            continue
        if (sf.st_dev, sf.st_ino) != (sp.st_dev, sp.st_ino) or sp.st_size <= LAUNCHD_LOG_MAX_BYTES:
            continue
        try:
            for stream in (sys.stdout, sys.stderr):
                try:
                    stream.flush()
                except (OSError, ValueError, AttributeError):
                    pass
            os.replace(p, p.with_name(p.name + ".1"))
            nfd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
            try:
                os.dup2(nfd, fd)
            finally:
                os.close(nfd)
            out.append(f"{p.name} was {sp.st_size} bytes, over the "
                       f"{LAUNCHD_LOG_MAX_BYTES} byte cap: rotated to {p.name}.1")
        except OSError as e:
            out.append(f"{p.name} over the {LAUNCHD_LOG_MAX_BYTES} byte cap and NOT rotated: "
                       f"{type(e).__name__}: {e}")
    return out


def oldest_raw_day(root: Path, cls: str) -> "str | None":
    """The day of the oldest row still on disk in the class (its first file's first row)."""
    for p in jsonl_ledger.class_files(Path(root) / cls):
        try:
            with open(p, "rb") as fh:
                for ln in fh:
                    row = jsonl_ledger._parse(ln) if ln.strip() else None
                    if row is not None:
                        return row_day(cls, row)
        except FileNotFoundError:
            continue
    return None


def lifetime_line(root: Path, classes=("query.log", "cli.log"),
                  since: "str | None" = None) -> "list[str]":
    """D4: `rmx telemetry`'s line of lifetime totals (and its usage report's) (the rollup plus
    the raw rows it does not cover), and a line when the window starts before the oldest raw
    row on disk (older rows are counted only in the rollup)."""
    root = Path(root)
    parts, olds, held = [], [], []
    for cls in classes:
        n, arms = lifetime_split(root, cls)
        old = oldest_raw_day(root, cls)
        parts.append(f"{cls} {n}")
        held.extend((a, f"{cls} {arms[a]}") for a in ("held_out", "held_used") if arms.get(a))
        if old:
            olds.append((cls, old))
    out = [f"lifetime rows (rollup + raw): {', '.join(parts)}"
           + (f"; oldest raw row: {', '.join(f'{c} {d}' for c, d in olds)}" if olds else "")]
    # Task U1 AC-8 and L291 (4) B4 (bug-732): the hold-out arm's rows are said on their own
    # lines, as `--agent-usage`'s fold says them, so they move no line printed without them.
    for arm, what in (("held_out", "held_out rows"),
                      ("held_used", "used events of held_out rows")):
        got = [p for a, p in held if a == arm]
        if got:
            out.append(f"lifetime {what} (task U1 hold-out arm, not counted above): "
                       f"{', '.join(got)}")
    if since:
        early = [f"{c} {d}" for c, d in olds if since[:10] < d]
        if early:
            out.append(f"the window starts ({since}) before the oldest raw row on disk "
                       f"({', '.join(early)}): older rows are counted in the rollup only")
    return out
