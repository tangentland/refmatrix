"""One helper for the store's append-only JSONL ledgers: append, reap and read.

task-I1.b2 #d6 (plan-32; ADR 0007 `#ledger`, 2026-11-26). Two ledgers share it:
`<store>/handoffs/ledger.jsonl` (task-compaction-as-handoff: writes, pulls, stand-downs,
reaps, PreCompact saves; rows kept `handoff.HANDOFF_KEEP_S`, 7 days) and
`<store>/instructions/ledger.jsonl` (the instruction ledger: one row per delivery, rows kept
`instructions.LEDGER_KEEP_S`, 90 days). ADR 0007 says the second's "append, reap and
unreadable-line count are the helper `handoffs/ledger.jsonl` uses, shared, not copied": before
this module the handoff ledger's append lived in `handoff._record_event`, its reap inside
`handoff.reap_handoffs` and its count inside `handoff.handoff_events`, so a second ledger would
have been a third copy of each.

Contract:

- **append** writes one JSON line. It also reaps, at most once per `REAP_EVERY_S` (a day), on
  the ledger's own clock (the caller passes `now`, so each ledger's test knob moves it:
  `RMX_HANDOFF_NOW`, `RMX_INSTRUCTIONS_NOW`; CLAUDE.md #test-discipline rule 6, no real
  waits). The last reap's time is the stamp file beside the ledger. AC-6 of task-I1.b2 made
  the handoff ledger reap on an append too (lead ruling on RED's trap 2): its reap at a handoff
  write stays as it was.
- **reap** drops the rows older than the keep time and KEEPS every line it cannot read: an
  unreadable line is counted by `read`, never dropped (a reap that ate it would hide the
  damage the count exists to show).
- **read** returns the rows and the count of unreadable lines (not JSON, or JSON that is not
  an object). Nothing is skipped uncounted (CLAUDE.md #no-silent-failures).

Concurrency: hooks fire in parallel (Claude Code runs an event's commands at once), and a reap
rewrites the file by temp + `os.replace`. An append that landed between the reap's read and its
replace would be lost, so append and reap both hold an exclusive `flock` on a lock file beside
the ledger (`.<name>.lock`). An append holds it for one write; a reap for one pass over a file
that is itself bounded by the keep time. Readers take no lock: `os.replace` is atomic, so a
reader sees the old file or the new one. No daemon call, no store open, no retry: this is a
file append, so a subagent's hook may write it (ADR 0007 `#ledger`).

Failures raise `OSError` to the caller, which says it in one line (bug-308: never exit 2). A
reap that fails inside an append does NOT lose the row: the row is still appended and the reap
error rides back in the result for the caller to say.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Optional

# At most one reap per this many seconds of the ledger's clock, on an append (task-I1.b2 #d7).
REAP_EVERY_S = 86_400

RowEpoch = Callable[[dict], Optional[float]]


@dataclass
class AppendResult:
    """What one `append` did: `reaped` rows dropped by the reap it ran (0 when none was due),
    `reap_ran` whether a reap was due and attempted, `reap_error` the reap's failure (the row was
    still written)."""
    reaped: int = 0
    reap_ran: bool = False
    reap_error: "str | None" = None


def lock_path(path: Path) -> Path:
    return Path(path).with_name(f".{Path(path).name}.lock")


def stamp_path(path: Path) -> Path:
    """The last reap's time (the ledger clock's epoch seconds), one number."""
    return Path(path).with_name(f".{Path(path).name}.reaped")


@contextlib.contextmanager
def locked(path: Path) -> Iterator[None]:
    """An exclusive flock on the ledger's lock file for the body. Creates the ledger's
    directory (an `OSError` from either names the path). Public since bug-565: `stm`'s call
    log holds it around its check-append-index (the same lock, the same race, one helper)."""
    lp = lock_path(path)
    lp.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lp, os.O_WRONLY | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)            # closing the descriptor releases the flock


def _last_reap(path: Path) -> "float | None":
    """The stamp's epoch, or None when there is none or it cannot be read (then a reap runs:
    an extra reap costs one pass, a missed one keeps rows past their time)."""
    try:
        return float(stamp_path(path).read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def reap_due(path: Path, now: float) -> bool:
    """A reap is due when none is stamped, or the stamp is a day or more behind `now`, or ahead
    of it (a clock that went back must not stop the reap until it catches up)."""
    last = _last_reap(path)
    return last is None or not (0 <= now - last < REAP_EVERY_S)


def _parse(raw: bytes) -> "dict | None":
    """One line's row, or None when it is not UTF-8 JSON holding an object.

    A line nested deeper than the parser's recursion limit (`[[[[…` over ~100k levels) raises
    `RecursionError`, not a `ValueError`; it escaped `reap` and `read`, so one such line broke
    every append and the views (ch-bsd i1b2 confirm-lite #s-1, 2026-11-26). It is an unreadable
    line like any other: None here, kept by the reap, counted by `read`."""
    try:
        row = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):  # UnicodeDecodeError, JSONDecodeError: ValueErrors
        return None
    return row if isinstance(row, dict) else None


def _reap_unlocked(path: Path, *, now: float, keep_s: float, row_epoch: RowEpoch) -> int:
    path = Path(path)
    removed = 0
    if path.is_file():
        kept: "list[bytes]" = []
        for ln in path.read_bytes().splitlines():
            row = _parse(ln) if ln.strip() else None
            t = None                    # unreadable: kept, counted by `read`
            if row is not None:
                try:
                    t = row_epoch(row)
                except Exception:       # noqa: BLE001 -- a row whose time cannot be read is kept
                    # ch-bsd i1b2 r1 #b-1 (2026-11-26): `{"ts": "0001-01-01T00:00:00"}` made
                    # `time.mktime` raise OverflowError out of the reap, so every append failed
                    # and the stamp was never written. A time this function cannot read is "no
                    # readable time": the row stays, like an unreadable line.
                    t = None
            if t is not None and now - t > keep_s:
                removed += 1
            else:
                kept.append(ln)
        if removed:
            tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
            tmp.write_bytes(b"".join(x + b"\n" for x in kept))
            os.replace(tmp, path)
    sp = stamp_path(path)
    tmp = sp.with_name(f"{sp.name}.{os.getpid()}.tmp")
    tmp.write_text(f"{now}\n", encoding="utf-8")
    os.replace(tmp, sp)
    return removed


def reap(path: Path, *, now: float, keep_s: float, row_epoch: RowEpoch) -> int:
    """Drop every row older than `keep_s` at `now` (its age from `row_epoch`; a row with no
    readable time is kept), keep every unreadable line, stamp the reap. Returns the rows
    dropped. Raises `OSError`."""
    with locked(path):
        return _reap_unlocked(path, now=now, keep_s=keep_s, row_epoch=row_epoch)


def append(path: Path, row: dict, *, now: float, keep_s: float,
           row_epoch: RowEpoch) -> AppendResult:
    """Append `row` as one JSON line; first reap when one is due (`reap_due`). Raises `OSError`
    when the row cannot be written; a failed reap is returned, not raised, and the row is
    still written."""
    path = Path(path)
    out = AppendResult()
    # ensure_ascii=True (ch-bsd i1b2 r1 #s-1): a lone surrogate in a row is escaped, as the
    # handoff ledger wrote it before this helper, instead of raising UnicodeEncodeError.
    line = json.dumps(row, sort_keys=True, ensure_ascii=True) + "\n"
    with locked(path):
        if reap_due(path, now):
            out.reap_ran = True
            try:
                out.reaped = _reap_unlocked(path, now=now, keep_s=keep_s, row_epoch=row_epoch)
            except OSError as e:
                # A file the reap cannot read or replace: said by the caller, the row is still
                # written. Any other exception is a bug in this module (an unreadable row time
                # is already "no readable time" above) and crashes loudly (lead ruling (b),
                # 2026-11-26).
                out.reap_error = f"{type(e).__name__}: {e}"
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)
    return out


def read(path: Path) -> "tuple[list[dict], int]":
    """(rows, unreadable lines) of the ledger, in file order. A missing ledger is ([], 0).
    Blank lines are not rows and not unreadable. Raises `OSError` for a ledger that exists
    and cannot be read."""
    rows: "list[dict]" = []
    bad = 0
    try:
        data = Path(path).read_bytes()
    except FileNotFoundError:
        return rows, bad
    for ln in data.splitlines():
        if not ln.strip():
            continue
        row = _parse(ln)
        if row is None:
            bad += 1
        else:
            rows.append(row)
    return rows, bad
