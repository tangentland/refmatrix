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
    """What one `append` or `append_line` did: `reaped` rows dropped by the reap it ran (0 when
    none was due), `reap_ran` whether a reap was due and attempted, `reap_error` the reap's
    failure (the row was still written); `closed` the segment an `append_line` closed (task 33.2
    D2 point 1: the live file renamed to `<name>.<seq>`), else None."""
    reaped: int = 0
    reap_ran: bool = False
    reap_error: "str | None" = None
    closed: "Path | None" = None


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


# ---- task 33.2: segments, the class and its split (D1, D2, D5) ----------------------------------
#
# A telemetry ledger (`cli.log`, `query.log`, `recall-events.jsonl`, `hook_failures.jsonl`) is a
# CLASS: its closed segments `<name>.<seq>` (6 digits, increasing) and the live file `<name>`.
# Only the store's daemon closes a segment (it passes `rotate_at`); every other writer only
# appends. The daemon's tick splits a live file over twice the segment size through
# `<name>.rotating` (D2 point 2 (c)); `class_files` is the one listing every reader goes
# through, so each row is read once at every step of the split (D5's split rule).

SEQ_DIGITS = 6


def segment_path(path: Path, seq: int) -> Path:
    return Path(path).with_name(f"{Path(path).name}.{seq:0{SEQ_DIGITS}d}")


def rotating_path(path: Path) -> Path:
    return Path(path).with_name(f"{Path(path).name}.rotating")


def rotating_seq_path(path: Path) -> Path:
    return Path(path).with_name(f"{Path(path).name}.rotating.seq")


def segments(path: Path) -> "list[tuple[int, Path]]":
    """The class's closed segments as (seq, path), by sequence. A missing directory has none."""
    path = Path(path)
    prefix = path.name + "."
    out: "list[tuple[int, Path]]" = []
    try:
        names = os.listdir(path.parent)
    except FileNotFoundError:
        return out
    for n in names:
        tail = n[len(prefix):] if n.startswith(prefix) else ""
        if len(tail) == SEQ_DIGITS and tail.isdigit():
            out.append((int(tail), path.parent / n))
    out.sort()
    return out


def read_rotating_seq(path: Path) -> "int | None":
    """The first sequence number of the split in flight (`<name>.rotating.seq`), or None when
    there is none. A file that holds no number is an error the caller says (it would hide which
    segments the split wrote)."""
    try:
        raw = rotating_seq_path(path).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    if not raw.isdigit():
        raise ValueError(f"{rotating_seq_path(path)} holds {raw[:40]!r}, not a sequence number")
    return int(raw)


def next_seq(path: Path) -> int:
    """The next segment's sequence number: past every segment on disk and past a split's first
    number (a split in flight reserves the numbers from its first up)."""
    segs = segments(path)
    top = segs[-1][0] if segs else 0
    first = read_rotating_seq(path)
    if first is not None:
        top = max(top, first - 1)
    return top + 1


def split_in_flight(path: Path) -> bool:
    return rotating_path(path).exists() or rotating_seq_path(path).exists()


def class_files(path: Path) -> "list[Path]":
    """D5: the class's files in row order, segments by sequence, then the live file. The split
    rule: while `<name>.rotating` exists it stands in place of the segments its split writes
    (every segment numbered from the first number in `<name>.rotating.seq` up; with no `.seq`
    yet none exists), so each row is read once. A `.seq` with no `.rotating` is a finished
    split: every segment is listed."""
    path = Path(path)
    segs = segments(path)
    rot = rotating_path(path)
    files: "list[Path]" = []
    if rot.exists():
        first = read_rotating_seq(path)
        files = [p for n, p in segs if first is None or n < first] + [rot]
    else:
        files = [p for _n, p in segs]
    if path.exists():
        files.append(path)
    return files


def _read_listed(path: Path, read_one: "Callable[[Path], object]") -> "list[object]":
    """`read_one` over `class_files(path)`. A listed file that vanished before it was opened (a
    split's `.rotating` removed, a segment archived) lists the class again, once; a second
    vanish is raised (D5)."""
    for attempt in (0, 1):
        out: "list[object]" = []
        try:
            for p in class_files(path):
                out.append(read_one(p))
            return out
        except FileNotFoundError:
            if attempt:
                raise
    return []                                   # unreachable


def read_class_bytes(path: Path) -> bytes:
    """Every byte of the class in row order (D5). A missing class is b"". Each file ends at a
    line boundary but the live file (a writer's partial last line is its own)."""
    parts = _read_listed(path, lambda p: Path(p).read_bytes())
    out = []
    for b in parts:
        assert isinstance(b, bytes)
        if out and out[-1] and not out[-1].endswith(b"\n"):
            out.append(b"\n")                  # a segment cut mid-line: never glue two rows
        out.append(b)
    return b"".join(out)


def tail_class_bytes(path: Path, cap: int) -> "tuple[bytes, bool]":
    """The class's last `cap` bytes, newest file first and continuing into older segments, from
    a line boundary; (bytes, capped). A missing class is (b"", False)."""
    for attempt in (0, 1):
        try:
            files = class_files(path)
            chunks: "list[bytes]" = []
            left = cap
            capped = False
            for p in reversed(files):
                if left <= 0:
                    capped = True
                    break
                with open(p, "rb") as fh:
                    size = fh.seek(0, os.SEEK_END)
                    start = max(0, size - left)
                    fh.seek(start)
                    data = fh.read()
                if data and not data.endswith(b"\n") and chunks:
                    data += b"\n"
                chunks.append(data)
                left -= len(data)
                if start > 0:
                    capped = True
                    break
            data = b"".join(reversed(chunks))
            if capped:
                nl = data.find(b"\n")
                data = data[nl + 1:] if nl >= 0 else b""
            return data, capped
        except FileNotFoundError:
            if attempt:
                raise
    return b"", False                           # unreachable


def read_class(path: Path) -> "tuple[list[dict], int]":
    """`read` over the whole class (D5): (rows, unreadable lines) in class order."""
    rows: "list[dict]" = []
    bad = 0
    for ln in read_class_bytes(path).splitlines():
        if not ln.strip():
            continue
        row = _parse(ln)
        if row is None:
            bad += 1
        else:
            rows.append(row)
    return rows, bad


def append_line(path: Path, line: "str | bytes", *, rotate_at: "int | None" = None
                ) -> AppendResult:
    """THE telemetry ledger append (task 33.2 D1): `line` (the writer's own serialized row or
    rows, each ending in a newline, so every row's bytes stay as the writer made them) in ONE
    `O_APPEND` write under the ledger's lock. It never reaps.

    `rotate_at` is passed only by the store's daemon for its own root (`retention.rotate_at`):
    when the write leaves the file at or over it (the position after an `O_APPEND` write is the
    file's size, whoever wrote the rest), the live file is renamed, under the lock already held,
    to the next `<name>.<seq>` and `closed` names it; the next append starts a fresh live file.
    No close while a split is in flight (its numbers are reserved). Raises `OSError`."""
    path = Path(path)
    data = line.encode("utf-8") if isinstance(line, str) else bytes(line)
    out = AppendResult()
    with locked(path):
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, data)
            size = os.fstat(fd).st_size
        finally:
            os.close(fd)
        if rotate_at is not None and rotate_at > 0 and size >= rotate_at \
                and not split_in_flight(path):
            seg = segment_path(path, next_seq(path))
            os.rename(path, seg)
            out.closed = seg
    return out


def path_moved(fh, path: Path) -> bool:
    """Whether `path` now names another file than the open `fh` (a rotation renamed it: task
    33.2 D7's `rmxd.log` tailers reopen on it). A path that does not exist yet is not moved."""
    try:
        return os.fstat(fh.fileno()).st_ino != os.stat(path).st_ino
    except FileNotFoundError:
        return False
