"""Task 33.2 (telemetry retention): the RED tests' shared harness (spec
`workflow/plans/plan-33-consolidation-and-gc-tasks/task-33.2-telemetry-retention.md` `#red`).

Used by `tests/test_telemetry_retention.py`, `tests/test_hook_reports.py` (R7) and
`tests/test_hook_wiring.py` (R15). What is real: the per-test sandbox store (the conftest's
`REFMATRIX_ROOT`, a short `/tmp/rmx-*/r/<n>/.refmatrix`), a daemon spawned on it as `rmx daemon
start` does (`daemon.spawn_daemon_subprocess`) with D2's knobs in its environment, `rmx` children
for every read and answer, the generated hook commands run by `/bin/bash`. Nothing in `src/` is
patched; locks are held by a real `jsonl_ledger.locked`.

Seed rows copy the shapes of the dev store's logs (2026-12-08: a `mod` row of `cli.log`, a
`recall` row of `query.log`, a `delivered` row of `recall-events.jsonl`, a `_counted` row of
`hook_failures.jsonl`), with no prompt text (lesson `spec-lessons#t-real-input`). Every seeded
row carries `probe` (its index), so a test counts its own rows beside the rows the `rmx` calls
themselves append.

The output shapes the spec leaves open are RED's picks, sent to the lead (red-332, Q2-Q4):
`rmx daemon status --json` carries `retention[<class file name>]` with `last_tick` (null before
any run), `offered: {count, bytes}` and `subscriber_failures`; `rmx telemetry retention` names
each offered segment's file name; a rollup row's `key` is an object of D4's field names;
`RMX_RETENTION_NOW` is epoch seconds.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from collections import Counter
from pathlib import Path

from refmatrix import daemon as dm
from tests import task21_1_support as h

CLASSES = ("cli.log", "query.log", "recall-events.jsonl", "hook_failures.jsonl")
KIB = 1024
SEG = 64 * KIB                      # the test-sized segment (RMX_TELEMETRY_SEGMENT_BYTES)
DAY = 86_400
# Day 0: local noon of 2026-09-01, so a row's local and UTC days agree.
DAY0 = int(time.mktime((2026, 9, 1, 12, 0, 0, 0, 0, -1)))
NOW61 = DAY0 + 61 * DAY
TICK_S = "0.5"                      # RMX_FACTSLOG_COMPACT_INTERVAL_S in a test daemon
TICK_WAIT_S = 12.0                  # how long a test waits for the daemon's first retention run
NO_RUN = "no retention run in daemon status after the tick"
SESSION = "c0ffee00-3320-4a11-9b0e-000000000332"


# ---- seed rows (real shapes) --------------------------------------------------------------------

def _local(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts))


def cli_row(ts: float, i: int) -> dict:
    return {"ts": _local(ts), "invocation": "mod", "source": "mod", "cmd": "verb rmx_context",
            "session": SESSION, "hook_event": None, "prompt_id": None, "agent_id": None,
            "t_start_ms": int(ts * 1000), "t_end_ms": int(ts * 1000) + 6, "queue_ms": 1,
            "wall_ms": 6, "latency_ms": 6, "status": 200, "outcome": "ok",
            "mod_version": "0.93.1", "mod_provenance": "rmx@inline", "pid": 97667, "probe": i}


def query_row(ts: float, i: int) -> dict:
    return {"ts": _local(ts), "kind": "context", "body": f"retention probe {i}",
            "source": "context-mcp", "invocation": "mod", "cardinality": 3, "latency_ms": 41,
            "outcome": "ok", "error": None, "session": SESSION,
            "query_id": f"{i:032x}", "probe": i}


def event_row(ts: float, i: int) -> dict:
    return {"v": 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(ts)),
            "session": SESSION, "turn": 3, "query_id": f"{i:032x}", "channel": "prompt_recall",
            "invocation": "hook", "name": f"memory_probe_{i}", "entity_id": 1000 + i,
            "kind": "memory", "scope": "project", "partition": "probe", "rank": 1,
            "stage": "delivered", "offset_bytes": 0, "bytes": 305, "payload_bytes": 943,
            "arm": "delivered", "policy": "holdout-v1@0", "probe": i}


def hook_row(ts: float, i: int, *, kind: str = "dispatcher",
             stderr: str = "Error: No such command 'agent'.") -> dict:
    """As `hooks._counted` writes it: epoch `ts`, `hook`, `kind`, `exit`, `stderr`."""
    return {"ts": int(ts), "hook": "rules fire PreToolUse", "kind": kind, "exit": 2,
            "stderr": stderr, "probe": i}


ROW = {"cli.log": cli_row, "query.log": query_row, "recall-events.jsonl": event_row,
       "hook_failures.jsonl": hook_row}


def line(cls: str, ts: float, i: int) -> str:
    return json.dumps(ROW[cls](ts, i)) + "\n"


def fill(path: Path, cls: str, *, nbytes: int, start_ts: float, first: int = 0,
         step_s: float = 60.0) -> int:
    """Append whole rows of `cls` to `path` until it holds at least `nbytes`; returns the
    next probe index."""
    path.parent.mkdir(parents=True, exist_ok=True)
    i = first
    with path.open("a", encoding="utf-8") as fh:
        size = path.stat().st_size if path.exists() else 0
        while size < nbytes:
            ln = line(cls, start_ts + (i - first) * step_s, i)
            fh.write(ln)
            size += len(ln.encode())
            i += 1
    return i


def write_rows(path: Path, cls: str, stamps: "list[float]", *, first: int = 0) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for k, ts in enumerate(stamps):
            fh.write(line(cls, ts, first + k))
    return first + len(stamps)


def probes(path: Path) -> "list[int]":
    """The probe indices of `path`'s rows, in file order (missing file: none)."""
    out = []
    if not path.exists():
        return out
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("probe"), int):
            out.append(r["probe"])
    return out


def json_rows(path: Path) -> "tuple[int, int]":
    """(JSON object lines, other non-empty lines) of `path`."""
    good = bad = 0
    for ln in path.read_bytes().splitlines():
        if not ln.strip():
            continue
        try:
            ok = isinstance(json.loads(ln), dict)
        except ValueError:
            ok = False
        good, bad = (good + 1, bad) if ok else (good, bad + 1)
    return good, bad


# ---- the class on disk (D1, D2, D5 names) -------------------------------------------------------

_SEG_RE = r"\.\d{6}$"


def segments(root: Path, cls: str) -> "list[Path]":
    """`<class>.<seq>` (6 digits), by sequence."""
    rx = re.compile(re.escape(cls) + _SEG_RE)
    return sorted(p for p in Path(root).iterdir() if rx.fullmatch(p.name))


def rollup_path(root: Path, cls: str) -> Path:
    return Path(root) / f"{cls}.rollup.jsonl"


def rollup(root: Path, cls: str) -> "list[dict]":
    p = rollup_path(root, cls)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def seg_name(r: dict) -> str:
    """A rollup row's `segment`, as the segment's file name (a path or a name)."""
    return Path(str(r.get("segment"))).name


def rolled_rows(root: Path, cls: str, seg: str) -> int:
    return sum(int(r.get("rows") or 0) for r in rollup(root, cls)
               if seg_name(r) == seg and "unreadable" not in r)


def rolled_days(root: Path, cls: str, seg: str) -> Counter:
    c: Counter = Counter()
    for r in rollup(root, cls):
        if seg_name(r) == seg and "unreadable" not in r:
            c[r.get("day")] += int(r.get("rows") or 0)
    return c


def row_days(path: Path, cls: str) -> Counter:
    """Rows per day as D2 point 3 dates them: local for cli.log / query.log, UTC for
    recall-events, the epoch's local day for hook_failures."""
    c: Counter = Counter()
    for ln in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        ts = r.get("ts")
        if cls == "hook_failures.jsonl":
            c[time.strftime("%Y-%m-%d", time.localtime(ts))] += 1
        else:
            c[str(ts)[:10]] += 1
    return c


# ---- the daemon and its knobs -------------------------------------------------------------------

def knobs(monkeypatch, *, now: "float | None" = NOW61, seg: int = SEG,
          class_max: "int | None" = None, tick: str = TICK_S, **extra) -> dict:
    """D2's knobs (and the tick interval) in this process's environment, which the spawned
    daemon inherits; returned for `rmx` children too."""
    env = {"RMX_TELEMETRY_SEGMENT_BYTES": str(seg),
           "RMX_TELEMETRY_CLASS_MAX_BYTES": str(class_max if class_max is not None
                                                else 128 * SEG),
           "RMX_TELEMETRY_KEEP_DAYS": "60",
           "RMX_FACTSLOG_COMPACT_INTERVAL_S": tick}
    if now is not None:
        env["RMX_RETENTION_NOW"] = str(int(now))
    env.update({k: str(v) for k, v in extra.items()})
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return env


def start_daemon(root: Path) -> None:
    dm.spawn_daemon_subprocess(Path(root), watch_root=[])
    assert dm.ping(Path(root)), f"the sandbox daemon on {root} never answered"


def stop_daemon(root: Path) -> None:
    if dm.ping(Path(root), timeout=0.5, retries=0):
        assert dm.stop_daemon(Path(root), timeout=15), f"the daemon at {root} did not stop"


def rmx(root: Path, *args, input: "str | None" = None, timeout: float = 120,
        **env) -> subprocess.CompletedProcess:
    return h.run_rmx(list(args), root=Path(root), input=input, timeout=timeout,
                     **{"COLUMNS": "250", **env})


def status(root: Path, **env) -> "tuple[dict | None, str]":
    """(the parsed `rmx daemon status --json`, the raw output)."""
    r = rmx(root, "daemon", "status", "--json", **env)
    raw = (r.stdout or "") + (r.stderr or "")
    if r.returncode != 0:
        return None, raw
    try:
        return json.loads(r.stdout), raw
    except ValueError:
        return None, raw


def retention_of(st: "dict | None", cls: str) -> "dict | None":
    if not isinstance(st, dict):
        return None
    ret = st.get("retention")
    if not isinstance(ret, dict):
        return None
    c = ret.get(cls)
    return c if isinstance(c, dict) else None


def wait_retention(root: Path, cls: str, *, since: "object" = None,
                   timeout: float = TICK_WAIT_S, **env) -> dict:
    """The class's `retention` block of `rmx daemon status --json` once its `last_tick` is set
    (and differs from `since`). Fails with `NO_RUN` naming the last status seen."""
    deadline = time.monotonic() + timeout
    raw = ""
    while True:
        st, raw = status(root, **env)
        c = retention_of(st, cls)
        if c is not None and c.get("last_tick") not in (None, "never", since):
            return c
        if time.monotonic() >= deadline:
            raise AssertionError(f"{NO_RUN} ({cls}, {timeout:g}s): {raw[-600:]}")
        time.sleep(0.3)


def poll(pred, timeout: float, interval: float = 0.1):
    """`pred()`'s first truthy value within `timeout`, else its last (falsy) value."""
    deadline = time.monotonic() + timeout
    while True:
        v = pred()
        if v or time.monotonic() >= deadline:
            return v
        time.sleep(interval)


def offers(root: Path, **env) -> "tuple[str, subprocess.CompletedProcess]":
    """`rmx telemetry retention`'s listing."""
    r = rmx(root, "telemetry", "retention", **env)
    return (r.stdout or "") + (r.stderr or ""), r


def counted_cmd(root: Path, cause_file: Path, *, hook: str = "retention-probe",
                kind: str = "dispatcher") -> str:
    """The generated counted-failure wrapper (`hooks._counted`) around a body that prints the
    cause file's text on stderr and exits 3."""
    from refmatrix import hooks
    body = f"cat '{cause_file}' >&2; exit 3"
    return hooks._counted(body, Path(root), hook=hook, kind=kind)


def session_start(root: Path, tag: str) -> str:
    """stdout of the generated SessionStart report entry (`rules fire --event SessionStart`),
    as Claude Code runs it."""
    from tests import instruction_units_support as iu
    cmd = h.generated_cmd(Path(root), "SessionStart", "rules fire --event SessionStart")
    r = iu.run_entry(cmd, Path(root),
                     iu.session_start_env(Path(root).parent, f"r332{tag}{os.getpid()}",
                                          "startup"))
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")[-1500:]
    return r.stdout.decode("utf-8", "replace")


# D3's line; the day and byte limits are printed as configured (the test's knobs).
OFFER_LINE_RE = re.compile(r"^rmx telemetry: (\d+) log segment\(s\), [\d.]+ MiB, past \d+ days "
                           r"or [\d.]+ MiB \(([^)]*)\): kept until you answer: rmx telemetry "
                           r"retention --archive DIR \| --delete$", re.M)
