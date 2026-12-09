"""Task 33.2: telemetry retention (POP row 1o; spec
`workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.2-telemetry-retention.md`).

RED's tests R1-R6, R8, R10, R13, R14 and R16 of the spec's `#red` table (R7 is in
`tests/test_hook_reports.py`, R9 in `tests/test_daemon_learn_guard.py` and
`tests/test_ingest_progress.py`, R11 in `tests/test_hub_http.py`, R12 in
`tests/test_telemetry_outcomes.py`, R15 in `tests/test_hook_wiring.py`).

Why (spec `#why`): `cli.log`, `query.log` and `recall-events.jsonl` are bare appends never
reaped, `hook_failures.jsonl` grows under a persistent failure, `rmxd.log` is 93% two repeated
lines and never rotates, the launchd logs held a relaunch loop's 20,293 lines. The rule (L450,
L454, L537): the four ledgers rotate at 10 MiB, each class keeps 60 days or 128 MiB, a segment
past either is offered for archiving and deleted only when the user asks, a rollup first.

Each test runs the path a user runs: a real daemon on the per-test sandbox store with D2's
knobs (a 64 KiB segment, a clock), `rmx` children for appends, status and the answer, the
generated hook commands under `/bin/bash`. R13 runs an in-process `Daemon` (the
`tests/test_daemon_dense_ops.py` shape) to register a test subscriber through
`retention.on_rotate`, the registry's public API. The harness is
`tests/telemetry_retention_support.py`.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from refmatrix import daemon as dm
from refmatrix import discovery, jsonl_ledger
from tests import task21_1_support as h
from tests import telemetry_retention_support as T

KIB, SEG, DAY = T.KIB, T.SEG, T.DAY


@pytest.fixture
def store():
    """The per-test sandbox store (the conftest's `REFMATRIX_ROOT`); any daemon a case started
    on it is stopped at teardown."""
    root = Path(os.environ["REFMATRIX_ROOT"])
    yield root
    T.stop_daemon(root)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _verb(root: Path, name: str, args: dict, **env) -> subprocess.CompletedProcess:
    """`rmx verb run <name> --session S --json`, the args on stdin: with the daemon up the call
    is served by the daemon's verb host, which appends the request's `cli.log` row."""
    return T.rmx(root, "verb", "run", name, "--json", "--session", T.SESSION,
                 input=json.dumps({"args": args}), **env)


def _greedy_chunks(data: bytes, size: int) -> "list[bytes]":
    """`data` cut at line boundaries into chunks of at most `size` bytes."""
    out, cur = [], b""
    for ln in data.splitlines(keepends=True):
        if cur and len(cur) + len(ln) > size:
            out.append(cur)
            cur = b""
        cur += ln
    if cur:
        out.append(cur)
    return out


# ==== R1 (AC-1): a class closes a segment when it fills =========================================

_R1 = {
    # (class, how the crossing append is made)
    "cli-daemon": ("cli.log", "daemon"),
    "query-daemon": ("query.log", "daemon"),
    "events-daemon": ("recall-events.jsonl", "daemon"),
    "cli-append": ("cli.log", "cli"),
    "hook-failures-tick": ("hook_failures.jsonl", "wrapper"),
    "first-run-split": ("cli.log", "split"),
}


@pytest.mark.parametrize("case", list(_R1))
def test_a_telemetry_class_closes_a_segment_when_it_fills(store, monkeypatch, tmp_path, case):
    """AC-1 (D1, D2 points 1-2). The daemon's own append that leaves a class at or over the
    segment size closes it at once: `<class>.000001`, a rename, the next append in a fresh live
    file (`*-daemon`: the tick interval is an hour, so only the append can close). A CLI
    process's append past the size closes nothing (`cli-append`, a guard that passes at HEAD).
    `hook_failures.jsonl`, written by the bash wrapper and CLI processes only, is closed by the
    next tick. A live file over twice the size at the first run is split by the tick into
    segments of at most the size, at line boundaries, in order, and rows appended meanwhile
    land in the fresh live file.

    `events-daemon`: the daemon's `rmx_memory get` of a memory the session was delivered emits
    the `used` event (`verbs.emit_memory_get_used`) from the verb host. SA-3 asks GREEN to
    name the classes the daemon appends to; if `recall-events.jsonl` is not one of them this
    case's premise is wrong and GREEN reports it, never edits it."""
    root = store
    cls, how = _R1[case]
    live = root / cls
    if how == "split":
        T.knobs(monkeypatch, now=T.DAY0 + DAY)
        T.fill(live, cls, nbytes=3 * SEG + SEG // 2, start_ts=T.DAY0)
        before = live.read_bytes()
        T.start_daemon(root)
        segs = T.poll(lambda: T.segments(root, cls), T.TICK_WAIT_S)
        assert len(segs) >= 4, (
            f"{cls} is {len(before) // KIB} KiB, over twice a {SEG // KIB} KiB segment, and the "
            f"tick split it into {len(segs)} segment(s): {[p.name for p in segs]}")
        T.wait_retention(root, cls)
        assert not (root / f"{cls}.rotating").exists(), "the split left its .rotating file"
        assert not (root / f"{cls}.rotating.seq").exists(), "the split left its .seq file"
        for p in segs:
            b = p.read_bytes()
            assert 0 < len(b) <= SEG and b.endswith(b"\n"), (
                f"{p.name}: {len(b)} bytes, not a whole-line segment of at most {SEG}")
        joined = b"".join(p.read_bytes() for p in segs)
        assert joined == before, (
            "the segments are not the old live file's rows, each once, in order "
            f"({len(joined)} bytes in segments, {len(before)} before)")
        # rows appended meanwhile (the status calls' own cli.log rows) are in the fresh file
        assert not live.exists() or not T.probes(live), "a seeded row is still live"
        return

    env = T.knobs(monkeypatch, now=None, tick="3600" if how in ("daemon", "cli") else T.TICK_S)
    nxt = T.fill(live, cls, nbytes=70 * KIB, start_ts=time.time() - 3 * 3600)
    T.start_daemon(root)
    if how == "daemon":
        if cls == "recall-events.jsonl":
            r = _verb(root, "rmx_memory_add", {"name": "memory_probe_0",
                                               "content": "the delivered probe memory"}, **env)
            assert r.returncode == 0, r.stdout + r.stderr
            r = _verb(root, "rmx_memory", {"action": "get", "name": "memory_probe_0"}, **env)
        else:
            r = _verb(root, "rmx_context", {"ref": "retention_probe"}, **env)
        assert r.returncode == 0, r.stdout + r.stderr
    elif how == "cli":
        r = T.rmx(root, "cli-log", "-n", "1", **env)
        assert r.returncode == 0, r.stdout + r.stderr
    else:
        cause = tmp_path / "cause.txt"
        cause.write_text("Error: No such command 'agent'.\n", encoding="utf-8")
        r = subprocess.run(["/bin/bash", "-c", T.counted_cmd(root, cause)],
                           env=h.rmx_env(root, **env), capture_output=True, text=True,
                           timeout=60)
        assert r.returncode == 0, r.stderr
    size = live.stat().st_size if live.exists() else 0
    wait = 3.0 if how == "cli" else (5.0 if how == "daemon" else T.TICK_WAIT_S)
    segs = T.poll(lambda: T.segments(root, cls), wait)
    if how == "cli":
        assert not segs, (f"a CLI append past the size closed {[p.name for p in segs]}: only "
                          "the store's daemon closes a segment (D1)")
        return
    who = "the daemon's own append" if how == "daemon" else "the tick"
    assert segs, (f"{cls} is {max(size, 70 * KIB) // KIB} KiB over a {SEG // KIB} KiB segment "
                  f"and no segment was closed ({who})")
    assert [p.name for p in segs] == [f"{cls}.000001"], [p.name for p in segs]
    assert not live.exists() or live.stat().st_size < SEG, (
        f"the live {cls} is still {live.stat().st_size} bytes after the close")
    got = T.probes(segs[0]) + T.probes(live)
    assert got == list(range(nxt)), "a seeded row was lost, doubled or reordered by the close"


# ==== R2 (AC-2, AC-3): rolled up, then offered; never removed by the tick =======================

def _seg_file(root: Path, cls: str, seq: int) -> Path:
    return root / f"{cls}.{seq:06d}"


def _build(root: Path, layout: "list[tuple[str, float, int]]", cls: str = "cli.log",
           bad_line_in: "int | None" = None) -> "dict[str, int]":
    """Write `layout` [(file, first-row epoch, bytes)] (file `live` or a sequence number as a
    string); returns {file name: JSON rows}. `bad_line_in` puts one non-JSON line in the middle
    of that segment."""
    nxt, rows = 0, {}
    for which, ts, nbytes in layout:
        p = root / cls if which == "live" else _seg_file(root, cls, int(which))
        start = nxt
        nxt = T.fill(p, cls, nbytes=nbytes, start_ts=ts, first=nxt)
        rows[p.name] = nxt - start
        if bad_line_in is not None and which == str(bad_line_in):
            lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
            lines.insert(len(lines) // 2, "this line is not a JSON object\n")
            p.write_text("".join(lines), encoding="utf-8")
    return rows


_AGED = T.DAY0 - 2 * DAY            # newest row 62 days before day 0 + 61
_YOUNG = T.DAY0 + 55 * DAY
_R2 = {
    # name: (layout, class max, offered sequence numbers, the bad-line segment)
    "age": ([("1", _AGED, SEG - 600), ("2", T.DAY0 + 10 * DAY, SEG - 600),
             ("live", T.NOW61 - 3600, 8 * KIB)], None, [1], None),
    "size": ([("1", _YOUNG, SEG - 600), ("2", _YOUNG + DAY, SEG - 600),
              ("3", _YOUNG + 2 * DAY, SEG - 600), ("4", _YOUNG + 3 * DAY, SEG - 600),
              ("live", T.NOW61 - 3600, SEG // 2)], 3 * SEG, [1, 2], None),
    "both": ([("1", _AGED, SEG - 600), ("2", _YOUNG, SEG - 600), ("3", _YOUNG + DAY, SEG - 600),
              ("4", _YOUNG + 2 * DAY, SEG - 600), ("live", T.NOW61 - 3600, SEG // 2)],
             3 * SEG, [1, 2], None),
    "live-over-size": ([("live", T.NOW61 - 3600, 40 * KIB)], 16 * KIB, [], None),
    "unreadable": ([("1", _AGED, SEG - 600), ("live", T.NOW61 - 3600, 8 * KIB)], None, [1], 1),
}


@pytest.mark.parametrize("case", list(_R2))
def test_a_segment_past_60_days_or_the_class_size_is_rolled_up_and_offered(store, monkeypatch,
                                                                           case):
    """AC-2, AC-3 (D2 points 3-5). At `RMX_RETENTION_NOW` = day 0 + 61: a segment whose newest
    row's day is more than 60 days old is offered (`age`); with the class over its byte limit
    the oldest segments are offered until the live file and the rest fit (`size`, `both`); the
    live file is never offered, even alone over the limit (`live-over-size`); a line that is not
    a JSON object is counted on an `unreadable` rollup row (`unreadable`). Every offered segment
    is in the rollup first, and its rolled rows per day equal its rows per day. Then ten more
    ticks with no answer: every offered segment is still on disk and still listed (AC-3)."""
    root = store
    layout, cmax, want, bad = _R2[case]
    env = T.knobs(monkeypatch, class_max=cmax)
    rows = _build(root, layout, bad_line_in=bad)
    segs = T.segments(root, "cli.log")
    before = {p.name: _sha(p) for p in segs}
    days = {p.name: T.row_days(p, "cli.log") for p in segs}
    T.start_daemon(root)
    c = T.wait_retention(root, "cli.log", **env)
    listing, r = T.offers(root, **env)
    assert r.returncode == 0, listing
    offered = [_seg_file(root, "cli.log", n).name for n in want]
    for name in before:
        if name in offered:
            assert name in listing, f"{case}: {name} is past a limit and not offered: {listing}"
        else:
            assert name not in listing, f"{case}: {name} is inside both limits and offered"
    assert (c.get("offered") or {}).get("count") == len(offered), (case, c)
    for name in offered:
        assert T.rolled_rows(root, "cli.log", name) == rows[name], (
            f"{case}: {name} offered with {T.rolled_rows(root, 'cli.log', name)} rows in the "
            f"rollup, {rows[name]} in the segment (rollup first, every row once)")
        assert T.rolled_days(root, "cli.log", name) == days[name], (
            f"{case}: {name}'s rows per day differ between the rollup and the segment")
    if bad is not None:
        name = _seg_file(root, "cli.log", bad).name
        unr = [x for x in T.rollup(root, "cli.log") if T.seg_name(x) == name and "unreadable" in x]
        assert [x["unreadable"] for x in unr] == [1], (
            f"the non-JSON line of {name} is not counted on an unreadable rollup row: {unr}")
    time.sleep(10 * float(T.TICK_S) + 1.0)          # AC-3: ten more ticks, no answer
    for name, sha in before.items():
        p = root / name
        assert p.exists() and _sha(p) == sha, f"{case}: the tick removed or changed {name}"
    listing2, _r = T.offers(root, **env)
    for name in offered:
        assert name in listing2, f"{case}: {name} is no longer listed after ten ticks"


# ==== R3 (AC-4): the user is asked before a segment leaves ======================================

def _offered_store(root: Path, monkeypatch, **kw) -> "tuple[dict, dict]":
    """The `age` layout of R2 served by a daemon that has offered segment 1: returns (env,
    {name: JSON rows})."""
    env = T.knobs(monkeypatch, **kw)
    rows = _build(root, _R2["age"][0])
    T.start_daemon(root)
    T.wait_retention(root, "cli.log", **env)
    name = _seg_file(root, "cli.log", 1).name
    assert T.poll(lambda: name in T.offers(root, **env)[0], 5.0), "segment 1 was not offered"
    return env, rows


def _run_tty(root: Path, args: "list[str]", answer: str, env: dict
             ) -> subprocess.CompletedProcess:
    """`rmx <args>` with a terminal on stdin (a pty), `answer` typed into it."""
    m, s = os.openpty()
    try:
        p = subprocess.Popen([h.rmx_bin(), *args], stdin=s, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, env=h.rmx_env(root, **env),
                             cwd=str(root.parent), text=True)
        os.close(s)
        s = -1
        os.write(m, answer.encode())
        out, err = p.communicate(timeout=120)
        return subprocess.CompletedProcess(p.args, p.returncode, out, err)
    finally:
        if s != -1:
            os.close(s)
        os.close(m)


_R3 = ["session-start-once", "archive", "delete-yes", "delete-no", "delete-no-terminal",
       "dest-same-sha", "dest-other-sha", "telemetry-options"]


@pytest.mark.parametrize("case", _R3)
def test_the_user_is_asked_before_a_segment_leaves(store, monkeypatch, tmp_path, case):
    """AC-4 (D3). The generated SessionStart entry prints the offer line once per newly offered
    segment and not again until another is offered; `--archive DIR` moves each offered segment
    to `DIR/<store-name>/<class>/` with size and sha256 checked; `--delete` removes after a yes
    typed at a terminal, keeps on a no, and with no terminal and no `--yes` keeps everything and
    exits 1; a destination file of the same sha256 counts as archived, another is refused and
    the segment stays. In every case the live file and the unoffered segment are untouched and
    the archived or deleted segment's rows stay counted in the rollup. `telemetry-options`:
    `rmx telemetry --since`, `--agent-usage`, `--zero-results` run as before the group (a guard
    that passes at HEAD)."""
    root = store
    if case == "telemetry-options":
        for args in (["--since", "2026-01-01"], ["--agent-usage"], ["--zero-results"]):
            r = T.rmx(root, "telemetry", *args)
            out = r.stdout + r.stderr
            assert r.returncode == 0 and "Usage:" not in out and "No such" not in out, (args, out)
        return
    if case == "session-start-once":
        env, rows = _offered_store(root, monkeypatch)
        out1 = T.session_start(root, "a")
        lines = T.OFFER_LINE_RE.findall(out1)
        assert len(lines) == 1, f"no offer line on a store with an offered segment: {out1!r}"
        assert lines[0][0] == "1" and "cli.log" in lines[0][1], lines
        out2 = T.session_start(root, "b")
        assert not T.OFFER_LINE_RE.search(out2), f"the offer line said again: {out2!r}"
        st = T.retention_of(T.status(root, **env)[0], "cli.log") or {}
        T.stop_daemon(root)
        T.fill(_seg_file(root, "cli.log", 3), "cli.log", nbytes=8 * KIB, start_ts=_AGED,
               first=10_000)
        env = T.knobs(monkeypatch, now=T.NOW61 + DAY)
        T.start_daemon(root)
        T.wait_retention(root, "cli.log", since=st.get("last_tick"), **env)
        out3 = T.session_start(root, "c")
        lines = T.OFFER_LINE_RE.findall(out3)
        assert len(lines) == 1 and lines[0][0] == "1", (
            f"a newly offered segment is not said once (count 1): {out3!r}")
        return

    env, rows = _offered_store(root, monkeypatch)
    seg1, seg2, live = (_seg_file(root, "cli.log", 1), _seg_file(root, "cli.log", 2),
                        root / "cli.log")
    sha1, sha2, live_probes = _sha(seg1), _sha(seg2), T.probes(live)
    dest_dir = tmp_path / "archive" / discovery.store_name(root) / "cli.log"
    dest = dest_dir / seg1.name
    if case in ("archive", "dest-same-sha", "dest-other-sha"):
        if case != "archive":
            dest_dir.mkdir(parents=True)
            if case == "dest-same-sha":
                shutil.copyfile(seg1, dest)
            else:
                dest.write_bytes(b"another file of the same name\n")
        other = dest.read_bytes() if dest.exists() else None
        r = T.rmx(root, "telemetry", "retention", "--archive", str(tmp_path / "archive"), **env)
        out = r.stdout + r.stderr
        if case == "dest-other-sha":
            assert r.returncode == 1, f"another sha at the destination was not refused: {out}"
            assert seg1.exists() and _sha(seg1) == sha1, "the refused segment left the store"
            assert dest.read_bytes() == other, "the refused destination file was changed"
            assert seg1.name in out, f"the refusal does not name the segment left: {out}"
        else:
            assert r.returncode == 0, out
            assert not seg1.exists(), f"the archived segment is still in the store: {out}"
            assert dest.exists() and _sha(dest) == sha1, "the archive's copy differs or is gone"
    else:
        args = ["telemetry", "retention", "--delete"]
        if case == "delete-no-terminal":
            r = T.rmx(root, *args, input="", **env)
        else:
            r = _run_tty(root, args, "y\n" if case == "delete-yes" else "n\n", env)
        out = r.stdout + r.stderr
        if case == "delete-yes":
            assert r.returncode == 0, out
            assert not seg1.exists(), f"--delete answered yes left the segment: {out}"
        else:
            assert r.returncode == 1, f"{case}: kept segments exit 1 naming them: {out}"
            assert seg1.exists() and _sha(seg1) == sha1, f"{case}: removed with no yes: {out}"
    assert _sha(seg2) == sha2, f"{case}: the unoffered segment was touched"
    assert T.probes(live) == live_probes, f"{case}: the live file's rows changed"
    assert T.rolled_rows(root, "cli.log", seg1.name) == rows[seg1.name], (
        f"{case}: the segment's rows are no longer counted in the rollup")


# ==== R4 (AC-5): an interrupted rotation or answer counts each row once =========================

@pytest.mark.parametrize("case", ["half-split", "rolled-not-offered", "archived-not-removed"])
def test_an_interrupted_rotation_or_answer_counts_each_row_once(store, monkeypatch, tmp_path,
                                                                 case):
    """AC-5 (D2 points 2(c) and 4, D3). Each crash point, left on disk as the crash leaves it:
    `half-split`: `cli.log.rotating` with its `.seq` (first number 1) and the first segment
    written; the next run finishes the split with the same names, each row once.
    `rolled-not-offered`: a segment closed and rolled up while inside the limits, offered by a
    later run (day 0 + 62) without being rolled again. `archived-not-removed`: the archive's
    copy written, the store's not yet removed; the rerun of `--archive` removes it and the
    rows stay counted once."""
    root = store
    if case == "half-split":
        T.knobs(monkeypatch, now=T.DAY0 + DAY)
        rot = root / "cli.log.rotating"
        T.fill(rot, "cli.log", nbytes=3 * SEG + SEG // 2, start_ts=T.DAY0)
        data = rot.read_bytes()
        (root / "cli.log.rotating.seq").write_text("1\n", encoding="utf-8")
        _seg_file(root, "cli.log", 1).write_bytes(_greedy_chunks(data, SEG)[0])
        live_first = T.write_rows(root / "cli.log", "cli.log", [T.DAY0 + 3600] * 5, first=50_000)
        T.start_daemon(root)
        T.wait_retention(root, "cli.log")
        assert not rot.exists() and not (root / "cli.log.rotating.seq").exists(), (
            "the interrupted split was not finished")
        segs = T.segments(root, "cli.log")
        assert b"".join(p.read_bytes() for p in segs) == data, (
            "the finished split is not the .rotating rows, each once, in order: "
            f"{[p.name for p in segs]}")
        assert T.probes(root / "cli.log")[:5] == list(range(50_000, live_first))
        return
    if case == "rolled-not-offered":
        cls = "hook_failures.jsonl"       # no CLI process appends a live-clock row to it
        env = T.knobs(monkeypatch, now=T.DAY0 + DAY)
        nxt = T.fill(root / cls, cls, nbytes=70 * KIB, start_ts=T.DAY0)
        T.start_daemon(root)
        c = T.wait_retention(root, cls, **env)
        seg = _seg_file(root, cls, 1)
        assert T.poll(lambda: T.rolled_rows(root, cls, seg.name), 5.0), (
            "the closed segment was not rolled up")
        assert seg.name not in T.offers(root, **env)[0], "a young segment was offered"
        n = T.json_rows(seg)[0]
        T.stop_daemon(root)
        env = T.knobs(monkeypatch, now=T.DAY0 + 62 * DAY)
        T.start_daemon(root)
        T.wait_retention(root, cls, since=c.get("last_tick"), **env)
        assert T.poll(lambda: seg.name in T.offers(root, **env)[0], 5.0), (
            "the rolled segment past 60 days was not offered")
        assert T.rolled_rows(root, cls, seg.name) == n, (
            f"{seg.name} rolled again: {T.rolled_rows(root, cls, seg.name)} rows in the "
            f"rollup for {n} in the segment")
        assert sorted(T.probes(seg) + T.probes(root / cls))[:nxt] == list(range(nxt))
        return
    env, rows = _offered_store(root, monkeypatch)
    seg1 = _seg_file(root, "cli.log", 1)
    dest = tmp_path / "archive" / discovery.store_name(root) / "cli.log" / seg1.name
    dest.parent.mkdir(parents=True)
    shutil.copyfile(seg1, dest)                   # the copy landed, the removal did not
    r = T.rmx(root, "telemetry", "retention", "--archive", str(tmp_path / "archive"), **env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not seg1.exists(), "the rerun left the archived segment in the store"
    total = (T.rolled_rows(root, "cli.log", seg1.name)
             + len(T.probes(_seg_file(root, "cli.log", 2))) + len(T.probes(root / "cli.log")))
    assert total == sum(rows.values()), (
        f"lifetime rows {total} after the rerun, {sum(rows.values())} written")


# ==== R5 (AC-6): an append during a rotation is kept ============================================

def _cause(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "cause.txt"
    p.write_text(text + "\n", encoding="utf-8")
    return p


def _rows_now(path: Path) -> int:
    return len(path.read_bytes().splitlines()) if path.exists() else 0


@pytest.mark.parametrize("case", ["cli-row-lock-held", "wrapper-lock-held", "lockf-missing",
                                  "quote-bytes", "fresh-store", "python-writer-bytes"])
def test_an_append_during_a_rotation_is_kept(store, tmp_path, case):
    """AC-6 (D1). Every writer appends under the ledger's lock (`jsonl_ledger.locked`, held
    here by the test): an `rmx` process's `cli.log` row waits for it; the bash wrapper's
    (`hooks._counted`'s failure path, `/usr/bin/lockf -s -t 2 9`) waits for it; with `lockf`
    missing the wrapper says so on stderr and still appends (the faked boundary: the rendered
    `/usr/bin/lockf` path pointed at a missing file, `workflow/test_mock_registry.md`); a cause
    holding `'`, `%` and `"` is written byte for byte as today (a guard that passes at HEAD); in
    a fresh store with no lock file the wrapper creates it and writes its row; each Python
    writer's row bytes are today's (a guard: `json.dumps` order and escaping, never `append`'s
    sorted keys)."""
    root = store
    hf = root / "hook_failures.jsonl"
    if case == "cli-row-lock-held":
        log = root / "cli.log"
        n0 = _rows_now(log)
        with jsonl_ledger.locked(log):
            p = subprocess.Popen([h.rmx_bin(), "cli-log", "-n", "1"], env=h.rmx_env(root),
                                 cwd=str(root.parent), stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            time.sleep(4.0)
            during = _rows_now(log)
        assert p.wait(timeout=60) == 0
        assert during == n0, "rmx appended a cli.log row while the test held the ledger lock"
        assert _rows_now(log) == n0 + 1, "the waiting cli.log row was lost after the release"
        return
    if case in ("wrapper-lock-held", "lockf-missing"):
        cmd = T.counted_cmd(root, _cause(tmp_path, "Error: No such command 'agent'."))
        if case == "lockf-missing":
            assert "/usr/bin/lockf -s -t 2 9" in cmd, (
                f"the wrapper's failure path takes no lock (no `/usr/bin/lockf`): {cmd[-400:]}")
            cmd = cmd.replace("/usr/bin/lockf", str(tmp_path / "no-such-lockf"))
        n0 = _rows_now(hf)
        with jsonl_ledger.locked(hf):
            p = subprocess.Popen(["/bin/bash", "-c", cmd], env=h.rmx_env(root),
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(1.2)
            during = _rows_now(hf)
            if case == "wrapper-lock-held":
                assert during == n0, "wrapper appended while the ledger lock was held"
            time.sleep(0.3)
        _out, err = p.communicate(timeout=30)
        assert p.returncode == 0, err
        assert _rows_now(hf) == n0 + 1, f"the wrapper's row was lost: {err}"
        said = "hook_failures lock not taken in 2 s; row appended unlocked" in err
        assert said == (case == "lockf-missing"), (case, err)
        return
    if case == "quote-bytes":
        cause = "it's 100% \"done\""
        r = subprocess.run(["/bin/bash", "-c", T.counted_cmd(root, _cause(tmp_path, cause))],
                           env=h.rmx_env(root), capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        last = hf.read_bytes().splitlines(keepends=True)[-1]
        ts = json.loads(last)["ts"]
        want = ('{"ts": %d, "hook": "retention-probe", "kind": "dispatcher", "exit": 3, '
                '"stderr": "it\'s 100%% \\"done\\""}\n' % ts).encode()
        assert last == want, f"the wrapper's row bytes changed: {last!r} != {want!r}"
        return
    if case == "fresh-store":
        fresh = Path(tempfile.mkdtemp(dir=str(root.parent))) / ".refmatrix"
        fresh.mkdir()
        r = subprocess.run(["/bin/bash", "-c",
                            T.counted_cmd(fresh, _cause(tmp_path, "Error: boom"))],
                           env=h.rmx_env(root), capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        assert _rows_now(fresh / "hook_failures.jsonl") == 1, r.stderr
        assert (fresh / ".hook_failures.jsonl.lock").exists(), (
            "the wrapper created no lock file in a fresh store")
        return
    # python-writer-bytes
    from refmatrix import hook_reports
    from refmatrix import telemetry as tel
    rec = {"ts": "2026-12-08T00:10:29", "zeta": 1, "alpha": "café", "probe": 0}
    tel._append_cli_row(root, rec)
    last = (root / "cli.log").read_bytes().splitlines(keepends=True)[-1]
    assert last == (json.dumps(rec) + "\n").encode(), last
    with tel.log_query(None, kind="context", body="café zeta", source="context-mcp",
                       root=root):
        pass
    last = (root / "query.log").read_bytes().splitlines(keepends=True)[-1]
    assert last == (json.dumps(json.loads(last)) + "\n").encode(), last
    assert b"\\u00e9" in last, last
    hook_reports.record(root, "scan-prompt", ["rmx: café warning 42"], exit=0, now=T.NOW61)
    last = hf.read_bytes().splitlines(keepends=True)[-1]
    assert last == (json.dumps(json.loads(last), ensure_ascii=False) + "\n").encode(), last
    assert list(json.loads(last))[:3] == ["ts", "hook", "kind"], last


# ==== R6 (AC-7): readers see the same rows across a rotation ====================================

_NO_TEL = {"REFMATRIX_NO_TELEMETRY": "1"}     # the readers' own calls append no row


def _cli_log_probes(root: Path) -> "list[int]":
    # wide: `rmx cli-log --json` prints each row through the rich console, which wraps at COLUMNS
    r = T.rmx(root, "cli-log", "-n", "100000", "--json", **{**_NO_TEL, "COLUMNS": "100000"})
    assert r.returncode == 0, r.stdout + r.stderr
    out = []
    for ln in r.stdout.splitlines():
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("probe"), int):
            out.append(row["probe"])
    return out


def _split_live(root: Path, cls: str, at: int) -> None:
    """The state a close leaves: the first `at` rows in `<class>.000001`, the rest live."""
    live = root / cls
    lines = live.read_bytes().splitlines(keepends=True)
    _seg_file(root, cls, 1).write_bytes(b"".join(lines[:at]))
    live.write_bytes(b"".join(lines[at:]))


def _read(root: Path, reader: str):
    from refmatrix import telemetry as tel
    if reader == "cli-log":
        return sorted(_cli_log_probes(root))
    if reader == "telemetry":
        r = T.rmx(root, "telemetry", "--format", "json", **_NO_TEL)
        assert r.returncode == 0, r.stdout + r.stderr
        return json.loads(r.stdout).get("total")
    if reader == "agent-usage":
        r = T.rmx(root, "telemetry", "--agent-usage", "--include-internal", **_NO_TEL)
        assert r.returncode == 0, r.stdout + r.stderr
        return r.stdout
    found = tel.delivered_in_session(T.SESSION, root=root, global_root=root)
    return sorted(found)


_R6_ROTATION = {"cli-log": "cli.log", "telemetry": "query.log",
                "agent-usage": "recall-events.jsonl", "delivered": "recall-events.jsonl"}
_SPLIT_STATES = ["rotating-alone", "seq-written", "some-segments", "rotating-removed",
                 "seq-removed"]


@pytest.mark.parametrize("case", list(_R6_ROTATION) + [f"split-{s}" for s in _SPLIT_STATES])
def test_readers_see_the_same_rows_across_a_rotation(store, case):
    """AC-7 (D5). Every reader goes through `jsonl_ledger.class_files`: the same rows after a
    close as before it (`rmx cli-log`, `rmx telemetry`, `rmx telemetry --agent-usage`,
    `delivered_in_session` across the segment edge; the rotated state is built on disk as a
    close leaves it, RED's pick Q5), and each row once at every step of a split, each state
    built on disk: `.rotating` alone; its `.seq` written; some segments written (their rows
    are still in `.rotating`); `.rotating` removed; `.seq` removed."""
    root = store
    if not case.startswith("split-"):
        cls = _R6_ROTATION[case]
        stamps = [T.NOW61 - 3600 + 30 * k for k in range(40)]
        T.write_rows(root / cls, cls, stamps)
        if case == "agent-usage":
            T.write_rows(root / "query.log", "query.log", stamps)
        before = _read(root, case)
        assert before, f"{case}: the reader found nothing before the rotation"
        _split_live(root, cls, 25)
        after = _read(root, case)
        assert after == before, f"{case}: rows lost or doubled across a rotation"
        return
    state = case[len("split-"):]
    stamps = [T.NOW61 - 7200 + 10 * k for k in range(150)]
    lines = [T.line("cli.log", ts, k) for k, ts in enumerate(stamps)]
    _seg_file(root, "cli.log", 1).write_text("".join(lines[:20]), encoding="utf-8")
    if state in ("rotating-alone", "seq-written", "some-segments"):
        (root / "cli.log.rotating").write_text("".join(lines[20:140]), encoding="utf-8")
    if state in ("seq-written", "some-segments", "rotating-removed"):
        (root / "cli.log.rotating.seq").write_text("2\n", encoding="utf-8")
    done = {"some-segments": 1, "rotating-removed": 3, "seq-removed": 3}.get(state, 0)
    for k in range(done):
        _seg_file(root, "cli.log", 2 + k).write_text(
            "".join(lines[20 + 40 * k:60 + 40 * k]), encoding="utf-8")
    (root / "cli.log").write_text("".join(lines[140:]), encoding="utf-8")
    got = _cli_log_probes(root)
    twice = len(got) - len(set(got))
    lost = 150 - len(set(got))
    assert not twice and not lost, (
        f"{state}: {twice} rows read twice and {lost} lost during a split")
    assert got == list(range(150)), f"{state}: rows out of class order"


# ==== R8 (AC-9): rmxd.log rotates at its cap; the tailer follows ================================

_RMXD_FILL = "{ts} learn drain: skipped (learning-disabled); 109 record(s) left queued {tag}\n"


def _rmxd_fill(path: Path, nbytes: int, tag: str) -> None:
    with path.open("a", encoding="utf-8") as fh:
        n = 0
        while n < nbytes:
            ln = _RMXD_FILL.format(ts=time.strftime("%Y-%m-%dT%H:%M:%S"), tag=tag)
            fh.write(ln)
            n += len(ln)


def test_rmxd_log_rotates_at_its_cap_and_tailers_follow(store, monkeypatch, tmp_path):
    """AC-9 (D7, bug-518). With `RMX_DAEMON_LOG_MAX_BYTES` = 64 KiB, the daemon's `_log` that
    takes `rmxd.log` over the cap renames it to `rmxd.log.1` and reopens; an `rmx ingest` that
    streams `ingest-progress` from `rmxd.log` while the rotation happens prints the lines
    written after it (the tailer reopens on a new inode); a second rotation replaces `.1` and
    no `.2` is made. The log is filled while the daemon is stopped (its writes are counted by
    its handle's position, D7), calibrated so the ingest's own lines cross the cap."""
    root = store
    cap = 64 * KIB
    env = T.knobs(monkeypatch, tick="3600", RMX_DAEMON_LOG_MAX_BYTES=cap)
    log, old = root / "rmxd.log", root / "rmxd.log.1"
    _rmxd_fill(log, cap // 2, "calibrate")
    s0 = log.stat().st_size
    T.start_daemon(root)
    T.stop_daemon(root)
    cycle = log.stat().st_size - s0                  # one start and stop's own lines
    src = tmp_path / "corpus"
    src.mkdir()
    for k in range(60):
        (src / f"m{k}.py").write_text(f"def f{k}():\n    return {k}\n", encoding="utf-8")
        (src / f"d{k}.md").write_text(f"# Doc {k}\n\nbody about f{k}\n", encoding="utf-8")
    _rmxd_fill(log, cap - log.stat().st_size - cycle - 400, "first-fill")
    T.start_daemon(root)
    r = T.rmx(root, "ingest", str(src), "--semantic", timeout=300, **env)
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    size = log.stat().st_size + (old.stat().st_size if old.exists() else 0)
    assert old.exists(), (f"rmxd.log is {size // KIB} KiB over a {cap // KIB} KiB cap, "
                          "no rmxd.log.1")
    assert log.stat().st_size < cap and old.stat().st_size <= cap + 4 * KIB, (
        log.stat().st_size, old.stat().st_size)
    fresh = [ln.split("ingest-progress ", 1)[1].split(" job=", 1)[0].strip()
             for ln in log.read_text(encoding="utf-8").splitlines() if "ingest-progress " in ln]
    assert len(fresh) >= 2, f"the cap fell after the ingest's lines, not during: {fresh}"
    assert fresh[0] in r.stdout, (
        f"the streaming ingest stopped at the rotation: {fresh[0]!r} not in its output")
    T.stop_daemon(root)
    _rmxd_fill(log, cap, "second-fill")
    T.start_daemon(root)
    assert T.poll(lambda: "second-fill" in old.read_text(encoding="utf-8"), 10.0), (
        "the second rotation did not replace rmxd.log.1")
    assert not (root / "rmxd.log.2").exists(), "a second rotation kept a .2"


# ==== R10 (AC-10): a launchd log is capped at start ==============================================

_HUB_CHILD = r'''
import sys
sys.modules["fastapi"] = None          # no `ui` extra: the hub is headless
sys.modules["uvicorn"] = None
from refmatrix import hub
hub.Hub(port=0).run()
'''


def _launchd_files(base: Path, stem: str) -> "tuple[Path, Path]":
    out, err = base / f"{stem}.stdout.log", base / f"{stem}.stderr.log"
    for p in (out, err):
        with p.open("ab") as fh:              # launchd opens O_APPEND; 5 MiB of old lines
            chunk = (b"2026-12-01T00:00:00 rmx daemon: relaunch loop line\n" * 2048)
            while fh.tell() < 5 * 1024 * KIB:
                fh.write(chunk)
    return out, err


@pytest.mark.parametrize("who", ["daemon-already-running", "hub", "session-indexer"])
def test_a_launchd_log_is_capped_at_start(store, monkeypatch, who):
    """AC-10 (D8, bug-524's cap; Q290 = a). launchd opens `StandardOutPath` and
    `StandardErrorPath` `O_APPEND` and hands them to the process as fd 1 and 2 (the faked
    boundary: the test opens them the same way; `workflow/test_mock_registry.md`). Over
    4 MiB, the process renames each to `<name>.1` first thing at start and `dup2`s a fresh
    file onto the fd, so its own lines land in the fresh file. The daemon checks before the
    start's "already running" refusal; the hub and the session indexer at their start."""
    root = store
    cap = 4 * 1024 * KIB
    if who == "daemon-already-running":
        T.start_daemon(root)
        base, stem = root, "daemon"
        argv = [h.rmx_bin(), "daemon", "start", "--no-detach", "--no-watch"]
        env = h.rmx_env(root)
    elif who == "session-indexer":
        base, stem = root, "session-indexer"
        argv = [h.rmx_bin(), "session", "ingest"]
        env = h.rmx_env(root)
    else:
        import rmx_sandbox                   # tests/sandbox_site, on sys.path via conftest
        home = Path(rmx_sandbox.short_root("r332h")) / "home" / ".refmatrix"
        home.mkdir(parents=True)
        base, stem = home, "hub"
        argv = [sys.executable, "-c", _HUB_CHILD]
        env = h.clean_env(HOME=str(home.parent), RMX_HOME=str(home), RMX_HUB_MODELS="0")
        env.pop("REFMATRIX_ROOT", None)
    out_p, err_p = _launchd_files(base, stem)
    with out_p.open("ab") as fo, err_p.open("ab") as fe:
        p = subprocess.Popen(argv, stdout=fo, stderr=fe, env=env, cwd=str(base.parent))
    try:
        if who == "hub":
            T.poll(lambda: (base / "hub-http.sock").exists() or p.poll() is not None, 30.0)
        else:
            p.wait(timeout=120)
    finally:
        if p.poll() is None:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=30)
        if who == "hub":
            dm.stop_daemon(base, timeout=15)
    for path in (out_p, err_p):
        old = path.with_name(path.name + ".1")
        assert old.exists(), (f"{path.name} {path.stat().st_size // (1024 * KIB)} MiB over a "
                              f"4 MiB cap at start, no {old.name}")
        assert old.stat().st_size >= 5 * 1024 * KIB and path.stat().st_size < cap, (
            f"{path.name}: {old.stat().st_size} bytes in .1, {path.stat().st_size} live")
    if who == "daemon-already-running":
        assert p.returncode != 0
        assert "already running" in err_p.read_text(encoding="utf-8", errors="replace"), (
            "the start's own refusal line is not in the fresh daemon.stderr.log")


# ==== R13 (AC-13): the rotate event runs each subscriber once, off the request thread ===========

# The daemon a test subscriber runs in: the shipped `Daemon(root).serve_forever()` on the main
# thread of a child process (the `tests/http_unix_support.py` HostDaemon shape). Once the daemon
# answers ping, a thread registers the test subscribers through `retention.on_rotate` (after the
# start's own built-ins) and writes `registered`. Each subscriber appends one JSON line per call
# to the record file: its tag, its thread's name, the segment, the reason, and the rows the
# rollup held for that segment when it ran. `hold` waits for the gate file; `boom` raises.
_R13_CHILD = r'''
import json, sys, threading, time
from pathlib import Path
root, rec, gate, spec = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
from refmatrix import daemon as dm, retention

def sub(tag, hold, boom):
    def fn(r, cls, seg, reason):
        name = Path(str(seg)).name
        rp = Path(r) / f"{cls}.rollup.jsonl"
        rolled = 0
        if rp.exists():
            for ln in rp.read_text(encoding="utf-8").splitlines():
                x = json.loads(ln) if ln.strip() else {}
                if Path(str(x.get("segment"))).name == name and "unreadable" not in x:
                    rolled += int(x.get("rows") or 0)
        with rec.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"tag": tag, "thread": threading.current_thread().name,
                                 "seg": name, "reason": reason, "rolled": rolled}) + "\n")
        while hold and not gate.exists():
            time.sleep(0.05)
        if boom:
            raise RuntimeError(f"probe-{tag} subscriber raised")
    return fn

def register():
    while not dm.ping(root, timeout=0.5, retries=0):
        time.sleep(0.05)
    for item in spec.split(","):
        tag, _, mode = item.partition(":")
        retention.on_rotate(f"probe-{tag}", sub(tag, mode == "hold", mode == "boom"))
    (rec.parent / "registered").write_text("1")

threading.Thread(target=register, daemon=True).start()
dm.Daemon(root).serve_forever()
'''


def _r13_daemon(root: Path, tmp: Path, spec: str, env: dict) -> subprocess.Popen:
    (tmp / "registered").unlink(missing_ok=True)
    log = (tmp / f"child-{spec.replace(':', '-').replace(',', '_')}.log").open("wb")
    p = subprocess.Popen([sys.executable, "-c", _R13_CHILD, str(root), str(tmp / "calls.jsonl"),
                          str(tmp / "gate"), spec], env=h.rmx_env(root, **env),
                         cwd=str(root.parent), stdout=log, stderr=subprocess.STDOUT)
    assert T.poll(lambda: (tmp / "registered").exists() or p.poll() is not None, 30.0)
    assert p.poll() is None, (tmp / log.name).read_text(errors="replace")[-2000:]
    return p


def _r13_stop(root: Path, p: subprocess.Popen) -> None:
    try:
        T.stop_daemon(root)
        p.wait(timeout=30)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=30)


def _r13_calls(tmp: Path) -> "list[dict]":
    p = tmp / "calls.jsonl"
    return [json.loads(ln) for ln in p.read_text().splitlines()] if p.exists() else []


def _summary_lines(root: Path, seg: str) -> "list[str]":
    return [ln for ln in (root / "rmxd.log").read_text(encoding="utf-8").splitlines()
            if "summary" in ln and seg in ln]


@pytest.mark.parametrize("case", ["gate-order-raise", "restart", "long-interval"])
def test_the_rotate_event_runs_each_subscriber_once_off_the_request_thread(store, monkeypatch,
                                                                            tmp_path, case):
    """AC-13 (D2b). A real daemon (`Daemon.serve_forever`, which installs the registry and its
    built-ins `rollup`, `limits`, `summary` at start; A1 Q4) with test subscribers registered
    through `retention.on_rotate` after the start; the daemon's own append (its verb host's
    `cli.log` row for an `rmx verb run`) closes a 4 KiB segment. `gate-order-raise`: the verb
    call returns while the first test subscriber is held on a gate; subscribers run on the tick
    thread (`rmxd-factslog`, no new thread), after the built-in rollup, in registration order,
    each once per segment; one that raises is said in `rmxd.log` and the next still runs; one
    `summary` line per close. `restart`: a second daemon on the root runs only the subscriber
    the first never had, and writes no second `summary` line. `long-interval`: with the tick
    interval an hour the close's work is done within seconds (closes drive it)."""
    importlib.import_module("refmatrix.retention")
    root = store
    env = T.knobs(monkeypatch, now=None, seg=4 * KIB,
                  tick="3600" if case == "long-interval" else "0.5")
    T.fill(root / "cli.log", "cli.log", nbytes=4 * KIB - 300, start_ts=time.time() - 600)
    spec = {"gate-order-raise": "a:hold,b:boom,c", "restart": "a",
            "long-interval": "a"}[case]
    p = _r13_daemon(root, tmp_path, spec, env)
    try:
        r = _verb(root, "rmx_context", {"ref": "retention_probe"}, **env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert not (tmp_path / "gate").exists()      # the call returned with the gate shut
        segs = T.poll(lambda: T.segments(root, "cli.log"), 5.0)
        assert segs, "the daemon's own append filled the segment and closed nothing"
        seg = segs[0].name
        calls = T.poll(lambda: _r13_calls(tmp_path), 5.0)
        assert calls, "no subscriber ran within 5 s of the close"
        assert calls[0]["thread"] == "rmxd-factslog", (
            f"a subscriber ran off the tick thread: {calls}")
        assert calls[0]["rolled"] > 0, "a test subscriber ran before the built-in rollup"
        assert calls[0]["seg"] == seg, calls
        if case == "gate-order-raise":
            time.sleep(0.5)
            assert [c["tag"] for c in _r13_calls(tmp_path)] == ["a"], (
                f"a subscriber ran past the held one: {_r13_calls(tmp_path)}")
            (tmp_path / "gate").write_text("open")
            assert T.poll(lambda: [c["tag"] for c in _r13_calls(tmp_path)] == ["a", "b", "c"],
                          5.0), _r13_calls(tmp_path)
            log = (root / "rmxd.log").read_text(encoding="utf-8")
            assert "probe-b" in log and "RuntimeError" in log, "the raising subscriber is unsaid"
        if case != "long-interval":
            time.sleep(1.5)                          # three ticks: nothing runs twice
            tags = [c["tag"] for c in _r13_calls(tmp_path)]
            assert len(tags) == len(set(tags)), f"a subscriber ran twice: {tags}"
    finally:
        (tmp_path / "gate").write_text("open")
        _r13_stop(root, p)
    assert len(_summary_lines(root, seg)) == 1, (
        f"want one summary line for {seg}: {_summary_lines(root, seg)}")
    if case != "restart":
        return
    (tmp_path / "calls.jsonl").unlink()
    p = _r13_daemon(root, tmp_path, "a,d", env)
    try:
        assert T.poll(lambda: _r13_calls(tmp_path), 5.0), "the restart ran no missing subscriber"
        time.sleep(1.5)
        assert [c["tag"] for c in _r13_calls(tmp_path)] == ["d"], (
            f"after a restart only the missing one runs: {_r13_calls(tmp_path)}")
    finally:
        _r13_stop(root, p)
    assert len(_summary_lines(root, seg)) == 1, (
        f"the restart wrote a second summary line: {_summary_lines(root, seg)}")


# ==== R14 (AC-14): a ledger that never fills is cut by age ======================================

@pytest.mark.parametrize("case", ["old-and-new", "nothing-old"])
def test_a_ledger_that_never_fills_is_cut_by_age(store, monkeypatch, case):
    """AC-14 (D2 point 2(a)). `hook_failures.jsonl` far under the segment size: at day 0 + 61
    the tick seals its rows more than 60 days old into a segment, rolls it up and offers it,
    and keeps the 10-day-old rows live. With no row past 60 days nothing is sealed."""
    root = store
    env = T.knobs(monkeypatch)
    cls = "hook_failures.jsonl"
    old = [T.NOW61 - 61 * DAY - 60 * k for k in range(8)][::-1]
    new = [T.NOW61 - 10 * DAY + 60 * k for k in range(5)]
    stamps = (old if case == "old-and-new" else []) + new
    T.write_rows(root / cls, cls, stamps)
    T.start_daemon(root)
    T.wait_retention(root, cls, **env)
    segs = T.segments(root, cls)
    if case == "nothing-old":
        assert not segs, f"rows inside 60 days were sealed: {[p.name for p in segs]}"
        assert T.probes(root / cls) == list(range(5))
        return
    assert [p.name for p in segs] == [f"{cls}.000001"], [p.name for p in segs]
    assert T.probes(segs[0]) == list(range(8)), "the sealed segment is not the 8 old rows"
    assert T.probes(root / cls) == list(range(8, 13)), "the newer rows did not stay live"
    assert T.rolled_rows(root, cls, segs[0].name) == 8, "the sealed segment is not rolled up"
    assert segs[0].name in T.offers(root, **env)[0], "the sealed segment is not offered"


# ==== R16 (AC-16): a late unlocked row in a closed segment is counted ===========================

@pytest.mark.parametrize("case", ["tick", "answer"])
def test_a_late_unlocked_row_in_a_closed_segment_is_counted(store, monkeypatch, tmp_path, case):
    """AC-16 (D2 point 7). The bash wrapper's unlocked fallback can write a row into a segment
    just closed. `tick`: the next run rolls the segment's new tail once (a supplement keyed by
    its first byte), and a later run does not roll it again. `answer`: `--archive` on such a
    segment rolls the tail before it moves the segment."""
    root = store
    cls = "hook_failures.jsonl"
    now = T.DAY0 + DAY if case == "tick" else T.NOW61
    env = T.knobs(monkeypatch, now=now)
    start = T.DAY0 if case == "tick" else T.DAY0 - 2 * DAY
    T.fill(root / cls, cls, nbytes=70 * KIB, start_ts=start)
    T.start_daemon(root)
    c = T.wait_retention(root, cls, **env)
    seg = _seg_file(root, cls, 1)
    assert T.poll(lambda: T.rolled_rows(root, cls, seg.name), 5.0), "the segment was not rolled"
    n = T.json_rows(seg)[0]
    with seg.open("a", encoding="utf-8") as fh:          # the late, unlocked row
        fh.write(T.line(cls, start + 3600, 77_777))
    if case == "answer":
        assert T.poll(lambda: seg.name in T.offers(root, **env)[0], 5.0), "not offered"
        r = T.rmx(root, "telemetry", "retention", "--archive", str(tmp_path / "a"), **env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert T.rolled_rows(root, cls, seg.name) == n + 1, (
            "the answer moved the segment without rolling its late row")
        return
    for k in (1, 2):
        T.stop_daemon(root)
        env = T.knobs(monkeypatch, now=now + k * DAY)
        T.start_daemon(root)
        c = T.wait_retention(root, cls, since=c.get("last_tick"), **env)
        assert T.rolled_rows(root, cls, seg.name) == n + 1, (
            f"run {k}: {T.rolled_rows(root, cls, seg.name)} rows rolled for {n + 1} in the "
            "grown segment (the late row lost or rolled twice)")


# ==== green-332 (AC-2, D2 point 4): nothing is offered that is not rolled up ======================

def test_a_segment_whose_rollup_cannot_be_written_is_not_offered(store, monkeypatch):
    """AC-2's "every offered segment is in the rollup first", on the failure path (green-332;
    RED's R2 runs only rollups that succeed). The rollup's lock path is a directory, so no
    rollup row can be appended (a real state on disk, no patch); with the class over its byte
    limit nothing is offered, and the failure is said in status. An offer made before (or
    without) the rollup would leave an offered segment whose rows the rollup never counted."""
    root = store
    layout, cmax, _want, _bad = _R2["size"]
    env = T.knobs(monkeypatch, class_max=cmax)
    _build(root, layout)
    (root / ".cli.log.rollup.jsonl.lock").mkdir()
    T.start_daemon(root)
    c = T.wait_retention(root, "cli.log", **env)
    listing, r = T.offers(root, **env)
    offered = [p.name for p in T.segments(root, "cli.log") if p.name in listing]
    assert not offered, (f"offered with no rollup row for them: {offered} "
                         f"(rollup rows: {len(T.rollup(root, 'cli.log'))})")
    assert (c.get("offered") or {}).get("count") == 0, c
    assert c.get("subscriber_failures") or c.get("last_error"), (
        f"the rollup that could not be written is not said in status: {c}")
