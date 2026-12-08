"""Short-term (working) memory — a per-project, isolated focus graph.

STM is two things, both under `<root>/stm/`:

  * an append-only **event ring** (`<session>.jsonl`) — raw provenance of what
    happened (input / tool / rmx / result), trimmed to a soft cap; and
  * a maintained **focus graph** (`<session>.focus.json`) — node-addressable,
    score-evicted, decayed. This is "an rmx of what I'm working on right now."

The focus graph is NOT a flat ring. Nodes are addressable by a stable key (the
ref name), refreshed in place (never duplicated). Each turn applies recency
decay; admission is gated + capped so one noisy turn can't churn the whole
graph; eviction is by a composite score (recency · frequency · graph centrality
· pin) so structurally-central hubs survive. Evicting a node that still has a
live neighbor leaves a cheap **frontier stub** — a breadcrumb to rehydrate from
long-term memory.

Per-project + file-based by design: project A's focus never bleeds into B, and
STM works whether or not the hub/daemon is running.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import typing
import weakref
from contextlib import contextmanager
from pathlib import Path

from . import jsonl_ledger
from .scan import _PROMPT_STOPWORDS

# Event ring (raw provenance).
RING_SIZE = int(os.environ.get("RMX_STM_SIZE", "500"))
# Focus-graph node budget (scored eviction kicks in above this).
NODE_BUDGET = int(os.environ.get("RMX_STM_NODES", "200"))
# Cap on how many nodes one turn may admit (anti-churn).
MAX_ADMIT_PER_TURN = int(os.environ.get("RMX_STM_ADMIT", "12"))
# Per-turn recency decay factor.
DECAY = float(os.environ.get("RMX_STM_DECAY", "0.85"))
# Frontier stubs are cheap but bounded.
FRONTIER_BUDGET = max(8, NODE_BUDGET // 2)
COOCCUR_WINDOW = 4
# Verbatim surface action retained on the timeline (never graph-ingested).
DETAIL_MAX = int(os.environ.get("RMX_STM_DETAIL_MAX", "600"))
# Cap on parked (started-but-unfinished) tool calls.
INFLIGHT_BUDGET = 64

# Score weights. Pin dominates so a pinned node is never evicted ahead of junk.
W_RECENCY, W_FREQ, W_CENTRALITY, W_PIN = 1.0, 0.5, 0.8, 10.0

EVENT_KINDS = ("input", "tool", "rmx", "result", "say", "git", "mark", "reason")

_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}(?:\.[A-Za-z_][A-Za-z0-9_]+)*")
# A path-like ref ends where its word ends (bug-104, 2026-12-08): without the lookahead the
# 1-5 letter tail cut `s.replace(` to `s.repla` and `sys.path.insert` to `sys.path.inser`, and
# those truncations led the lead's focus topics. A truncated name is never a real file.
_PATH_RE = re.compile(r"[\w./-]+\.[A-Za-z]{1,5}(?!\w)")
# Reuse the maintained NL function-word stoplist from the prompt scanner
# (articles/pronouns/prepositions/conjunctions/auxiliaries) — a focus note is
# prose, same problem as a prompt. Union with the shell/path/domain noise that
# is specific to ref-extraction over command lines and absolute paths.
_STOP = _PROMPT_STOPWORDS | {
    "rmx", "true", "false", "none", "null", "self", "args", "kwargs",
    # common adverbs / fillers the prompt list omits (prose-only noise)
    "here", "there", "now", "also", "because", "just", "very", "much",
    "more", "most", "some", "any", "all", "each", "every", "both", "either",
    "neither", "only", "even", "still", "again", "back", "over", "out", "up",
    "down", "too", "use", "used", "using", "uses", "try", "tried", "trying",
    "get", "got", "make", "made", "note", "noted", "like", "want", "need",
    "see", "seen", "test", "testing", "tested",
    # shell commands + tool names: noise when a Bash command line or a
    # tool envelope is ref-extracted. The signal in a command is its file
    # paths, not `echo`/`grep`/`Bash`.
    "bash", "sh", "zsh", "echo", "grep", "rg", "cat", "sed", "awk", "ls",
    "cd", "cp", "mv", "head", "tail", "git", "python", "python3", "pip",
    "rtk", "tee", "xargs", "find", "sleep", "export", "sudo", "chmod",
    "mkdir", "touch", "curl", "wget", "tool", "read", "edit",
    "write", "glob", "bash_tool",
    # home-dir path segments that appear in every absolute path
    "users", "home", "tmp", "var", "usr", "opt", "bin", "dev",
    "tholley", "claude_tools", "claude",
}


# Machine-noise gates, shared by the input hook (skip at ingest), the topic
# composite (skip at render), and `rebuild_focus` (skip on replay).
_JUNK_PREFIX = ("toolu_", "msg_", "call_", "run_", "req_", "wf_")
# Hex-ish id: >=4 hex chars AND >=1 digit, so real all-letter words like
# "face"/"cafe" survive but "a22a"/"e8fb2e" are gated.
_HEXISH = re.compile(r"^(?=.*[0-9])[0-9a-f]{4,}$", re.I)
_UUIDISH = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}", re.I)


def is_junk_ref(name: str) -> bool:
    """Shape-based junk gate for a ref/node name: tool/message/run ids, bare hex
    blobs, uuids, and deep absolute-path tails (tmp/scratchpad blobs). These
    carry no topical signal and must never enter the focus graph or composite."""
    n = (name or "").strip()
    if not n:
        return True
    if n.startswith(_JUNK_PREFIX):
        return True
    if _HEXISH.match(n) or _UUIDISH.search(n):
        return True
    if n.startswith("/") and n.count("/") >= 4:
        return True
    return False


def is_ambient_text(text: str) -> bool:
    """True for machine-injected turns that are NOT user intent: hub/bus channel
    messages (`<channel …>`) and system/task notifications. Claude Code delivers
    these as 'user' prompts, but they carry no topical signal — recording them
    pollutes the focus graph and every downstream composite."""
    t = (text or "").lstrip()
    return (
        t.startswith("<channel")
        or t.startswith("<task-notification")
        or t.startswith("[SYSTEM NOTIFICATION")
    )


def _tmp_for(p: Path) -> Path:
    """The per-writer temp name every STM write goes through (bug-474, bug-601).

    One fixed `<file>.json.tmp` per file let two parallel captures of one session take each
    other's temp file (`FileNotFoundError ... <session>.focus.json.tmp`, 15 live rows); S2
    (bsd-i1b3 r1) fixed only the in-flight write, and bug-474 (2026-12-01) named the temp per
    process. That was right while capture ran as one shell hook per call. Task 24.6 moved
    capture into the daemon, ONE process whose verb lanes run observes of one session at once,
    so two threads met on `.<session>.inflight.json.<pid>.tmp` and the loser's `os.replace`
    found no source (bug-601, 2026-12-06, the daemon's pid in the live line). The name now
    carries the pid, the thread and a random suffix: no two writers, in any process or thread,
    share it. It stays hidden and ends in `.tmp`, so no `*.json`/`*.jsonl` glob reads it. The
    lost update under a read-modify-write is `_rmw_locked`'s, not this."""
    return p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}."
                       f"{os.urandom(4).hex()}.tmp")


class _PathLock:
    """One in-process lock per STM file, held in a weak map so a long-lived daemon keeps one
    only while a thread uses it (`threading.Lock` itself takes no weak reference)."""
    __slots__ = ("lock", "__weakref__")

    def __init__(self) -> None:
        self.lock = threading.Lock()


_RMW_LOCKS: "weakref.WeakValueDictionary[str, _PathLock]" = weakref.WeakValueDictionary()
_RMW_LOCKS_GUARD = threading.Lock()
_RMW_HELD = threading.local()


def _rmw_held(p: Path) -> bool:
    """True when THIS thread holds `_rmw_locked(p)`."""
    return str(p) in getattr(_RMW_HELD, "paths", ())


@contextmanager
def _rmw_locked(p: Path):
    """Serialize one STM file's read-modify-write (bug-601, closing bug-332's lost update).

    The in-flight sidecar, the focus graph, the task stack and the detour marks are each read,
    changed and replaced whole. Two writers that read the same version each replace it with
    their own change, and one change is lost: bug-332 saw 11 of 12 parallel `tool-pre` parks
    survive. Two writers exist in two shapes: the daemon's verb lanes (threads of one process,
    the mod's path since 24.6) and the shell capture hook (one process per call, still the path
    in a session without the mod). So the hold is both: a per-file in-process lock, then the
    same exclusive `flock` the JSONL ledgers take (`jsonl_ledger.locked`, on the hidden
    `.<name>.lock` beside the file; never matched by a `*.json`/`*.jsonl` glob). A thread that
    already holds `p` re-enters without taking either again: a second `flock` from the same
    thread on a new descriptor would wait on itself. Lock order: the in-flight, task and mark
    files may take the graph's lock inside theirs (a sweep's `record`, a pop's re-warm); the
    graph's holder takes no other, so no two holds wait on each other. Raises OSError when the
    lock file cannot be created (an unwritable `stm/`), as the write itself would."""
    key = str(p)
    held = getattr(_RMW_HELD, "paths", None)
    if held is None:
        held = _RMW_HELD.paths = set()
    if key in held:
        yield
        return
    with _RMW_LOCKS_GUARD:
        pl = _RMW_LOCKS.get(key)
        if pl is None:
            pl = _RMW_LOCKS[key] = _PathLock()
    with pl.lock:
        with jsonl_ledger.locked(p):
            held.add(key)
            try:
                yield
            finally:
                held.discard(key)


def _require_rmw_held(p: Path) -> None:
    """The guard on every read-modify-write save (bug-601): a save of `p` outside
    `_rmw_locked(p)` is a site that bypassed the lock, and raises instead of racing."""
    if not _rmw_held(p):
        raise RuntimeError(f"STM read-modify-write of {p.name} outside its lock (bug-601): "
                           f"hold stm._rmw_locked around the read and the save")


def stm_dir(root: Path) -> Path:
    return Path(root) / "stm"


def session_id() -> str:
    return os.environ.get("RMX_SESSION") or "default"


def _proc_info(pid: int) -> "tuple[int, str, str] | None":
    """`(ppid, executable path, start)` for `pid` with no subprocess, or None when the process is
    gone or the lookup is unavailable (bug-109 r2). macOS: libproc `proc_pidinfo` +
    `proc_pidpath` (~1 us; the `ps` it replaces cost ~60 ms per hook under load and could time
    out). Linux: /proc. `start` is the kernel start time, unique per process incarnation."""
    import sys
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if pid <= 0:
        return None
    if sys.platform == "darwin":
        lib = _libproc()
        if lib is None:
            return None
        import ctypes
        info = _BSDInfo()
        if lib.proc_pidinfo(pid, 3, 0, ctypes.byref(info), ctypes.sizeof(info)) != \
                ctypes.sizeof(info):
            return None
        buf = ctypes.create_string_buffer(4096)
        n = lib.proc_pidpath(pid, buf, 4096)
        path = buf.value.decode("utf-8", "replace") if n > 0 else \
            info.comm.decode("utf-8", "replace")
        return int(info.ppid), path, f"{info.start_sec}.{info.start_usec:06d}"
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        fields = stat[stat.rindex(")") + 2:].split()
        try:
            path = os.readlink(f"/proc/{pid}/exe")
        except OSError:
            path = stat[stat.index("(") + 1:stat.rindex(")")]
        return int(fields[1]), path, fields[19]
    except (OSError, ValueError, IndexError):
        return None


_LIBPROC = None


def _libproc():
    global _LIBPROC, _BSDInfo
    if _LIBPROC is None:
        import ctypes

        class _Info(ctypes.Structure):   # struct proc_bsdinfo, 136 bytes
            _fields_ = [("_h", ctypes.c_uint32 * 4), ("ppid", ctypes.c_uint32),
                        ("_ids", ctypes.c_uint32 * 7), ("comm", ctypes.c_char * 16),
                        ("name", ctypes.c_char * 32), ("_m", ctypes.c_uint32 * 5),
                        ("nice", ctypes.c_int32), ("start_sec", ctypes.c_uint64),
                        ("start_usec", ctypes.c_uint64)]
        _BSDInfo = _Info
        try:
            _LIBPROC = ctypes.CDLL("/usr/lib/libproc.dylib")
        except OSError:
            _LIBPROC = False
    return _LIBPROC or None


_BSDInfo = None


def _is_claude(path: str) -> bool:
    """A Claude Code executable: `.../claude`, or the native installer's versioned binary
    `.../claude/versions/<x.y.z>` (whose kernel name is the version, not `claude`)."""
    p = Path(path)
    return p.name == "claude" or p.parent.name == "versions" and p.parent.parent.name == "claude"


def _proc_start(pid: int) -> str | None:
    """The start time of `pid`, or None when no such process exists. Two processes that held the
    same pid at different times have different start times, so a pid pointer is trusted only
    while this still matches what it recorded (bug-109)."""
    info = _proc_info(pid)
    return info[2] if info else None


def _ps_comm_chain() -> "list[tuple[int, str]] | None":
    """Fallback ancestor chain `[(pid, comm), ...]` from `ps`, whose `comm` is argv[0] (`claude`
    for an npm-installed CLI running under `node`). None when `ps` cannot run."""
    import subprocess
    try:
        out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,comm="], capture_output=True,
                             text=True, timeout=3.0).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    table: dict[int, tuple[int, str]] = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), Path(parts[2].strip()).name)
    if not table:
        return None
    chain, pid = [], os.getpid()
    for _ in range(16):
        if pid not in table:
            break
        chain.append((pid, table[pid][1]))
        if table[pid][0] <= 1 or table[pid][0] in [c[0] for c in chain]:
            break
        pid = table[pid][0]
    return chain


def owner_lookup() -> "tuple[int | None, str]":
    """`(owner_pid, status)`, status one of `found`, `none` (not under Claude Code: a plain
    terminal, a daemon) or `failed` (the process table could not be read, so the owner is
    UNKNOWN, not absent: r2 #b-1).

    `$CLAUDE_PID` wins only when it names a real ancestor (Claude Code sets it per child; an
    inherited one can name an OUTER Claude, r1 #s-1); else the nearest ancestor whose
    executable is Claude's; else, when the kernel lookup is unavailable, the `ps` argv[0]
    chain."""
    chain: list[int] = []
    paths: dict[int, str] = {}
    pid = os.getpid()
    for _ in range(16):
        info = _proc_info(pid)
        if info is None:
            break
        chain.append(pid)
        paths[pid] = info[1]
        if info[0] <= 1 or info[0] in chain:
            break
        pid = info[0]
    if len(chain) < 2:
        ps = _ps_comm_chain()
        if not ps:
            return None, "failed"
        chain = [c[0] for c in ps]
        env = os.environ.get("CLAUDE_PID")
        if env and env.isdigit() and int(env) in chain:
            return int(env), "found"
        for cpid, comm in ps[1:]:
            if comm == "claude":
                return cpid, "found"
        return None, "none"
    env = os.environ.get("CLAUDE_PID")
    if env and env.isdigit() and int(env) in chain:
        return int(env), "found"     # the common case under Claude: no subprocess at all
    # No usable $CLAUDE_PID (the rare path): the NEAREST ancestor that is Claude by executable
    # OR by argv[0] (an npm-installed CLI runs as `node`; a re-exec keeps argv[0]), so one `ps`
    # call supplies the argv[0] names.
    argv0 = dict(_ps_comm_chain() or [])
    for cpid in chain[1:]:
        if _is_claude(paths.get(cpid, "")) or argv0.get(cpid) == "claude":
            return cpid, "found"
    return None, "none"


def owner_claude_pid(*, long_lived: bool = False) -> int | None:
    """The Claude Code process this one runs under (bug-109). The long-lived MCP server is
    spawned BY the Claude process, so its owner is `os.getppid()` (19.0 R5) and nothing in its
    own environment is consulted. A per-call process: `owner_lookup()`."""
    if long_lived:
        return os.getppid()
    return owner_lookup()[0]


# ---- session pointers + the pointer-error log (bug-109, task 21.1 R9 D3-D9) ----------------
#
# bug-109 (2026-10-14) kept one pointer per Claude pid under EACH store's `stm/by-pid/`. A
# pointer belongs to a Claude PROCESS, not a store: when the session's cwd moved into another
# tree the input hook wrote it into a store the MCP server never read (r1 #m-4). Task 21.1 D3
# moves pointers and their error log to ONE user-level directory, `<global store root>/by-pid/`,
# and D8 makes every mutation of that machine-wide log go through one locked writer.

_ERRORS_MAX_BYTES = 256 * 1024
_ERRORS_WINDOW_S = 86400.0

# The STM hook reasons (19.0) are reported apart from the session-pointer reasons (D6 (2)).
# `milestone-unreadable` (bug-233, 2026-12-08): a git call whose ref state, repo or HEAD could
# not be read is no milestone; the capture counts it here and says it on stderr.
STM_HOOK_REASONS = frozenset({"sweep-failed", "composite-failed", "enrichment-unresolved",
                              "milestone-unreadable"})


def is_own_event(ev: dict) -> bool:
    """Is this ring line the session's own (the lead's), not a subagent's or a teammate's?
    bug-103: their hook envelopes carry the lead's `session_id` plus their own `agent_id`, so
    their calls land in the lead's ring as `origin: agent:<id>` (the whole log keeps them, the
    timeline is full provenance), and every reader of the lead's focus (the graph, the digest,
    `focus context`, `focus topics`, the R9 event count) takes only the lines this says yes to.
    A line with no `origin` (input, say, mark, an older build's line) is the session's own."""
    return ev.get("origin") in (None, "parent")


def pointer_dir() -> Path:
    """`<hub.global_store_root()>/by-pid/` (D3): ONE location for every store root. Creates
    only `by-pid/` itself, and only when the global store root already exists — no read ever
    creates a store (bug-109 r2 #s-1)."""
    from refmatrix import hub
    d = Path(hub.global_store_root()) / "by-pid"
    if d.parent.is_dir() and not d.is_dir():
        try:
            d.mkdir(exist_ok=True)
        except OSError as e:
            import sys
            print(f"rmx: session-pointer dir not created ({d}): {e}", file=sys.stderr)
    return d


def errors_log_path() -> Path:
    """The ONE name of the pointer-error log (round-9 #m9-2): every reader, writer and
    report text takes the path from here."""
    return pointer_dir() / "_errors.jsonl"


def pid_pointer_path(pid: int) -> Path:
    return pointer_dir() / f"{int(pid)}.json"


def proc_identity(pid: "int | None") -> "tuple[int, str] | None":
    """`(pid, start)` for a live process, or None when its start time cannot be read — the
    ONE accessor for a start value (round-10 #m10-2). It judges no liveness."""
    if pid is None:
        return None
    start = _proc_start(int(pid))
    return (int(pid), start) if start is not None else None


def liveness_available() -> bool:
    """Whether a process lookup works at all here (round-9 #m9-1): this process's own start
    time is readable. Called ONCE per SessionStart run before any liveness decision, so an
    unavailable lookup never reads every live owner as dead."""
    return _proc_start(os.getpid()) is not None


def start_token(start: "str | None") -> "str | None":
    """An 8-hex token of a process start time (the migration claim names carry it)."""
    import hashlib
    return hashlib.sha1(start.encode()).hexdigest()[:8] if start is not None else None


def owner_alive(pid: "int | None", pid_start: "str | None" = None, *,
                start_token: "str | None" = None) -> "bool | None":
    """THE liveness predicate (D6). None when the row is UNOWNED (no pid, or no start value
    to compare) — nothing else; True when `pid` is still the process that held `pid_start`
    (or whose start hashes to `start_token`); False otherwise. Callers check
    `liveness_available()` first: with no process lookup every pid reads as dead here."""
    if pid is None or (pid_start is None and start_token is None):
        return None
    cur = _proc_start(int(pid))
    if cur is None:
        return False
    if start_token is not None:
        return _start_token_of(cur) == start_token
    return cur == pid_start


_start_token_of = start_token


def _errors_lock_path() -> Path:
    return pointer_dir() / "_errors.lock"


@contextmanager
def _errors_locked():
    """`fcntl.flock(LOCK_EX)` on `<pointer_dir>/_errors.lock` (D8, round-8 #nm-2): the log is
    machine-wide, so bug-109's unlocked read-modify-write halving lost appends of other
    processes. Raises OSError when the global store root is absent."""
    import fcntl
    d = pointer_dir()
    if not d.is_dir():
        raise OSError(f"pointer dir absent (no global store root): {d}")
    fh = open(_errors_lock_path(), "a")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _parse_error_line(line: str) -> "dict | None":
    try:
        row = json.loads(line)
    except ValueError:
        return None
    if not isinstance(row, dict):
        return None
    try:
        t = float(row["t"])
    except (KeyError, TypeError, ValueError):
        return None
    if t != t:                            # NaN
        return None
    return row


def _watermark_path(pid: int) -> Path:
    return pointer_dir() / f"_errors.seen.{int(pid)}"


def scope_key(root: "Path | str | None") -> "str | None":
    """THE scope spelling of a store root in the pointer-error log: the writer stamps it and
    every reader (`_row_in_scope`, the per-root watermark, `dropped_by_root`,
    `handoff.session_pointer_anomalies`) compares with it. `os.path.abspath` alone kept
    `/private/tmp/x` and `/tmp/x` as two scopes of one store, so a row written under one
    spelling was invisible to a reader holding the other (21.1 ch-bsd r1 #s3, 2026-10-19:
    `cli._root()` resolves the cwd walk but `REFMATRIX_ROOT` and `mcp`'s `args["root"]` arrive
    as given). It IS `telemetry.norm_path` (realpath), the one the query.log/event
    classifier uses, so the two logs agree on what one place is. A null or empty root is
    None: a row stamped with it belongs to NO store, and every scoped reader counts it as
    `unscoped-row` (D6; r2 #m3)."""
    from refmatrix.telemetry import norm_path
    return norm_path(root)


def _root_watermark_path(root: Path) -> Path:
    import hashlib
    h = hashlib.sha1(str(scope_key(root)).encode()).hexdigest()[:12]
    return pointer_dir() / f"_errors.seen.root.{h}"


def _owner_watermark_t(key: str) -> "float | None":
    """The `t` watermark of owner `<pid>:<start>`, or None when it has no watermark file (or
    the file belongs to an earlier process that held the pid)."""
    pid, _, start = key.partition(":")
    try:
        d = json.loads(_watermark_path(int(pid)).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or d.get("pid_start") != start:
        return None
    try:
        return float(d.get("t"))
    except (TypeError, ValueError):
        return None


def _owner_key(row: dict) -> "str | None":
    if row.get("owner") is None or row.get("owner_start") is None:
        return None
    return f"{row['owner']}:{row['owner_start']}"


def _truncation_row(removed: "list[str]", oldest_kept_t: "float | None") -> dict:
    """The `errors-truncated` row for a halving (D6). `dropped` and `dropped_by_root` roll up
    the removed truncation rows' counts (round-9 #m9-3), so non-truncation rows + Σ`dropped`
    = every row ever appended. `unseen_dropped` is a NEWS counter (round-10 #m10-3): per owner,
    removed rows above that owner's watermark at halving time (no file: all), and a removed
    truncation row's count only when that row's own `t` is above the watermark."""
    dropped = 0
    by_root: dict[str, int] = {}
    unseen: dict[str, int] = {}
    wm_cache: dict[str, "float | None"] = {}

    def _above(key: str, t: float) -> bool:
        if key not in wm_cache:
            wm_cache[key] = _owner_watermark_t(key)
        w = wm_cache[key]
        return w is None or t > w

    for line in removed:
        if not line.strip():
            continue
        row = _parse_error_line(line)
        if row is None:
            dropped += 1                      # an unreadable line was a row too
            continue
        if row.get("reason") == "errors-truncated":
            dropped += int(row.get("dropped") or 0)
            for k, v in (row.get("dropped_by_root") or {}).items():
                k = scope_key(k)              # one spelling per store (21.1 r1 #s3)
                if k is None:
                    continue                  # a rootless count was counted as unscoped
                by_root[k] = by_root.get(k, 0) + int(v)
            for k, v in (row.get("unseen_dropped") or {}).items():
                if _above(k, float(row["t"])):
                    unseen[k] = unseen.get(k, 0) + int(v)
            continue
        dropped += 1
        if row.get("root"):
            rk = scope_key(row["root"])
            by_root[rk] = by_root.get(rk, 0) + 1
        key = _owner_key(row)
        if key is not None and _above(key, float(row["t"])):
            unseen[key] = unseen.get(key, 0) + 1
    return {"t": time.time(), "reason": "errors-truncated", "dropped": dropped,
            "oldest_kept_t": oldest_kept_t, "dropped_by_root": by_root,
            "unseen_dropped": unseen, "owner": None, "owner_start": None}


def _append_error_rows(rows: "list[dict]", *, skip_existing_migrated: bool = False) -> bool:
    """The ONLY function that opens `_errors.jsonl` for writing (D8). Under ONE hold of
    `_errors_locked()`: when the file is over `_ERRORS_MAX_BYTES` it writes the newer half
    plus the `errors-truncated` row to a tmp file and `os.replace`s it, then appends `rows`,
    one `write()` each. `skip_existing_migrated` is the migration's idempotence check, made
    inside the same hold: a row whose `(t, reason, migrated_from)` is already in the log is
    not appended again. Returns False (never raises) when the lock or the write failed."""
    p = errors_log_path()
    try:
        with _errors_locked():
            try:
                size = p.stat().st_size
            except FileNotFoundError:
                size = 0
            if size > _ERRORS_MAX_BYTES:
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                half = len(lines) // 2
                kept = lines[half:]
                oldest = None
                for ln in kept:
                    r = _parse_error_line(ln)
                    if r is not None:
                        oldest = float(r["t"])
                        break
                trow = _truncation_row(lines[:half], oldest)
                tmp = _tmp_for(p)
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write("".join(kept))
                    f.write(json.dumps(trow) + "\n")
                os.replace(tmp, p)
            if skip_existing_migrated and p.exists():
                have = set()
                for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    r = _parse_error_line(ln)
                    if r is not None and r.get("migrated_from"):
                        have.add((float(r["t"]), r.get("reason"), r.get("migrated_from")))
                rows = [r for r in rows
                        if (float(r["t"]), r.get("reason"), r.get("migrated_from")) not in have]
            if rows:
                fd = os.open(str(p), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
                try:
                    for r in rows:
                        os.write(fd, (json.dumps(r) + "\n").encode("utf-8"))
                finally:
                    os.close(fd)
        return True
    except (OSError, ValueError, TypeError):
        return False


def record_pointer_error(reason: str, *, root: Path, owner: "int | None", **fields) -> bool:
    """Append one SCOPED row to the user-level pointer-error log (D8). Every hook ends in
    `2>/dev/null || true`, so stderr is not a channel there: a pointer that was not written,
    a session that did not resolve, an STM hook step that failed, is recorded HERE, and
    `rmx recall-state`, `rmx focus topics` and the SessionStart writer report it.

    `root` is the row's SCOPE (the writer's store root), not the file's location; `owner` is
    the Claude pid the caller resolved (None when it found none), and `owner_start` is taken
    from `proc_identity(owner)`. Never raises; returns whether the row was written.

    EVERY caller consumes the return: `if not record_pointer_error(...): say_unrecorded(...)`
    (D8: "printed once at every call site that has a stderr"). GREEN left it unchecked at 10
    of 11 sites, so an envelope with no session_id and no global store root vanished without
    a trace (21.1 ch-bsd r1 #s2, probe3, 2026-10-19); `tests/test_task21_1_pointer_surfacing`
    holds every site to it."""
    ident = proc_identity(owner) if owner is not None else None
    row = {"t": time.time(), "reason": reason, "root": scope_key(root),
           "owner": int(owner) if owner is not None else None,
           "owner_start": ident[1] if ident else None, **fields}
    return _append_error_rows([row])


def say_unrecorded(reason: str, *, who: str = "rmx") -> None:
    """THE one stderr line for a pointer-error row that `record_pointer_error` could not
    write (D8; 21.1 r1 #s2). One wording at every site, naming the log it could not reach."""
    import sys
    print(f"{who}: pointer-error row not recorded ({reason}): {errors_log_path()} is "
          f"unwritable or the global store root is absent", file=sys.stderr)


def _row_in_scope(row: dict, root: "Path | None", owner: "tuple[int, str] | None") -> bool:
    if row.get("reason") == "errors-truncated":
        # The one global row: surfaced to a reader whose scope has a non-zero count in it.
        if root is not None and int(
                (row.get("dropped_by_root") or {}).get(scope_key(root), 0)) <= 0:
            return False
        if owner is not None and int(
                (row.get("unseen_dropped") or {}).get(f"{owner[0]}:{owner[1]}", 0)) <= 0:
            return False
        return True
    if root is not None and (not row.get("root")
                             or scope_key(row["root"]) != scope_key(root)):
        return False
    if owner is not None and (row.get("owner") != owner[0]
                              or row.get("owner_start") != owner[1]):
        return False
    return True


def read_pointer_errors(*, root: "Path | None" = None,
                        owner: "tuple[int, str] | None" = None,
                        since: float = 0.0) -> "list[dict]":
    """Rows of the user-level log with `t >= since`, oldest first, filtered by scope (D6):
    `root=` keeps rows of that store root, `owner=(pid, pid_start)` rows of that owner; both
    keep rows matching both. A line that does not parse (bug-109 r3 #m-2) is returned as
    `{"reason": "unreadable-line", "line": n}` and a row with no (or a null/empty) `root` (a writer
    defect) as
    `{"reason": "unscoped-row", ...}` to every scoped reader — counted apart, never attributed
    to the reader's scope silently. No legacy `<root>/stm/by-pid/` file is read (round-7
    #s-3)."""
    out: list[dict] = []
    try:
        lines = errors_log_path().read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return out
    scoped = root is not None or owner is not None
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        row = _parse_error_line(line)
        if row is None:
            out.append({"reason": "unreadable-line", "line": n})
            continue
        if float(row["t"]) < since:
            continue
        # A null or empty `root` is as rootless as a missing one (21.1 r2 #m3).
        if scoped and not row.get("root") and row.get("reason") != "errors-truncated":
            out.append({**row, "reason": "unscoped-row", "unscoped_reason": row.get("reason")})
            continue
        if not scoped or _row_in_scope(row, root, owner):
            out.append(row)
    return out


def write_pid_pointer(pid: int, session: str, *, root: Path, hook: str = "input") -> bool:
    """Record that Claude process `pid` is now running `session` (bug-109; D3: under the
    user-level `pointer_dir()`, D4: `hook` names the writer — `input` or
    `session-start:<source>`). The input hook calls this first on every envelope with a
    session id, and the SessionStart writer on start/resume/clear/compact, so after `/clear`
    the pointer names the new session before the first prompt. Returns True when the file was
    (re)written, False when it already named `session` AND this process incarnation, or when
    it was REFUSED: a pid whose start time cannot be read is recorded as `ps-failed` (r1 #b-1;
    its owner_start is null, so the row is UNOWNED, #nm-1). `root` only scopes the error row.
    Raises OSError when the pointer dir cannot be written (the hook records `write-failed`)."""
    p = pid_pointer_path(pid)
    ident = proc_identity(pid)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if ident is not None and isinstance(d, dict) and d.get("session") == session \
                and d.get("pid_start") == ident[1]:
            return False
    except (OSError, ValueError):
        pass
    if ident is None:
        if not record_pointer_error("ps-failed", root=root, owner=int(pid), session=session):
            say_unrecorded("ps-failed")
        return False
    if not p.parent.is_dir():
        raise OSError(f"pointer dir absent (no global store root): {p.parent}")
    tmp = _tmp_for(p)
    tmp.write_text(json.dumps({"session": session, "pid": int(pid), "pid_start": ident[1],
                               "t": time.time(), "hook": hook}), encoding="utf-8")
    tmp.replace(p)
    return True


def read_pid_pointer(pid: int, *, root: Path) -> "str | None":
    """The session Claude process `pid` is running, per its pointer, or None. A missing file
    is not an error by itself (the resolver's row covers it); a pointer that is present but
    not a JSON object is recorded as `pointer-unreadable`, and one whose `pid_start` no
    longer matches (pid reuse) as `pointer-stale` (D5) — never None silently. Liveness is
    judged by `owner_alive` only (round-9 #m9-1)."""
    p = pid_pointer_path(pid)
    try:
        raw = p.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as e:
        if not record_pointer_error("pointer-unreadable", root=root, owner=int(pid),
                                    error=str(e)):
            say_unrecorded("pointer-unreadable")
        return None
    try:
        d = json.loads(raw)
    except ValueError:
        d = None
    if not isinstance(d, dict) or not d.get("session"):
        if not record_pointer_error("pointer-unreadable", root=root, owner=int(pid)):
            say_unrecorded("pointer-unreadable")
        return None
    if owner_alive(int(pid), d.get("pid_start")) is not True:
        if not record_pointer_error("pointer-stale", root=root, owner=int(pid),
                                    pointer_session=str(d.get("session"))):
            say_unrecorded("pointer-stale")
        return None
    return str(d["session"])


# ---- the SessionStart writer's surfacing, migration and prune (D4, D6, D7) ----------------

def _reason_counts(rows: "list[dict]") -> str:
    """`reason=n …` in first-seen order; `errors-truncated` rows print their counts."""
    counts: dict[str, int] = {}
    trunc: list[str] = []
    for r in rows:
        reason = str(r.get("reason"))
        if reason == "errors-truncated":
            trunc.append(f"errors-truncated(dropped={int(r.get('dropped') or 0)})")
            continue
        counts[reason] = counts.get(reason, 0) + 1
    return " ".join([f"{k}={v}" for k, v in counts.items()] + trunc)


def advance_owner_watermark(owner: "tuple[int, str]") -> "list[dict]":
    """Set (1) of the SessionStart writer (D6): its OWNER's rows added since that owner's
    last surfacing, selected and the per-owner watermark `_errors.seen.<pid>` = `{pid_start,
    t}` advanced inside ONE hold of the lock. Keyed on `t`, never a byte offset: the halving
    moves every offset. A watermark file whose `pid_start` differs is an earlier process that
    held the pid, and is ignored. Unreadable lines carry no `t` and come back every time."""
    with _errors_locked():
        wp = _watermark_path(owner[0])
        w = None
        try:
            d = json.loads(wp.read_text())
            if isinstance(d, dict) and d.get("pid_start") == owner[1]:
                w = float(d["t"])
        except (OSError, ValueError, TypeError, KeyError):
            w = None
        rows = read_pointer_errors(owner=owner, since=w if w is not None else 0.0)
        rows = [r for r in rows if r.get("reason") == "unreadable-line"
                or w is None or float(r["t"]) > w]
        ts = [float(r["t"]) for r in rows if r.get("t") is not None]
        if ts:
            tmp = _tmp_for(wp)
            tmp.write_text(json.dumps({"pid_start": owner[1], "t": max(ts)}))
            os.replace(tmp, wp)
    return rows


def consumed_ended_sessions(root: Path) -> "tuple[list[dict], int, int]":
    """Set (2) of the SessionStart writer (D6, round-9 #s9-2): this root's rows of DEAD
    owners not yet shown, consumed BY OWNER — the per-root file `_errors.seen.root.<h>` =
    `{root, consumed: [[pid, pid_start, t_max], …]}` — inside one hold of the lock. A per-root
    `t` watermark lost an older live owner's rows once a younger dead owner's were printed.
    Rows of a live owner are neither printed nor consumed; unowned rows (null owner or null
    owner_start, #nm-1) are only counted. Entries older than the 24 h window are pruned in the
    same hold. Callers check `liveness_available()` first. Returns (rows, unowned, collision)."""
    now = time.time()
    since = now - _ERRORS_WINDOW_S
    collision = 0
    with _errors_locked():
        rf = _root_watermark_path(root)
        consumed: dict[tuple, float] = {}
        before = None
        try:
            d = json.loads(rf.read_text())
            before = d
            if isinstance(d, dict) and d.get("root") == scope_key(root):
                for e in d.get("consumed") or []:
                    consumed[(int(e[0]), str(e[1]))] = float(e[2])
            else:
                collision = 1
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, IndexError):
            collision = 1
        picked: list[dict] = []
        unowned = 0
        for r in read_pointer_errors(root=root, since=since):
            if r.get("reason") in ("unreadable-line", "unscoped-row", "errors-truncated"):
                continue
            if r.get("owner") is None or r.get("owner_start") is None:
                unowned += 1
                continue
            key = (int(r["owner"]), str(r["owner_start"]))
            if owner_alive(key[0], key[1]) is not False:
                continue
            t_max = consumed.get(key)
            if t_max is not None and float(r["t"]) <= t_max:
                continue
            picked.append(r)
        for r in picked:
            key = (int(r["owner"]), str(r["owner_start"]))
            consumed[key] = max(consumed.get(key, float("-inf")), float(r["t"]))
        consumed = {k: v for k, v in consumed.items() if v >= since}
        after = {"root": scope_key(root),
                 "consumed": [[k[0], k[1], v] for k, v in
                              sorted(consumed.items(), key=lambda kv: kv[1])]}
        if after != before:
            tmp = _tmp_for(rf)
            tmp.write_text(json.dumps(after))
            os.replace(tmp, rf)
    return picked, unowned, collision


def unowned_in_root(root: Path) -> int:
    """Unowned rows (null owner or null owner_start) of `root` in the last 24 h."""
    n = 0
    for r in read_pointer_errors(root=root, since=time.time() - _ERRORS_WINDOW_S):
        if r.get("reason") in ("unreadable-line", "unscoped-row", "errors-truncated"):
            continue
        if r.get("owner") is None or r.get("owner_start") is None:
            n += 1
    return n


def prune_dead_pointer_files() -> "tuple[int, int]":
    """D7: remove each pointer file and each `_errors.seen.<pid>` watermark whose process is
    dead (`owner_alive(...) is False`), and each per-root watermark whose root path no longer
    exists. A pointer is only a cache of the process relation and a watermark only of what
    its process was shown, so nothing is lost. Callers check `liveness_available()` first:
    with no process lookup every live pointer would read as dead.

    Returns `(pruned, unreadable)`: a file that cannot be read or parsed is not judged dead,
    and is COUNTED, so the SessionStart line says it (`prune_unreadable=<n>`); GREEN's
    `continue` dropped it uncounted (21.1 ch-bsd r1 #s2, 2026-10-19)."""
    d = pointer_dir()
    if not d.is_dir():
        return 0, 0
    n = 0
    unreadable = 0
    with _errors_locked():
        for f in sorted(d.iterdir()):
            name = f.name
            try:
                if name.endswith(".json") and name[:-5].isdigit():
                    data = json.loads(f.read_text())
                    if isinstance(data, dict) and owner_alive(
                            int(name[:-5]), data.get("pid_start")) is False:
                        f.unlink()
                        n += 1
                elif name.startswith("_errors.seen.root."):
                    data = json.loads(f.read_text())
                    if isinstance(data, dict) and data.get("root") \
                            and not Path(data["root"]).exists():
                        f.unlink()
                        n += 1
                elif name.startswith("_errors.seen.") and name[13:].isdigit():
                    data = json.loads(f.read_text())
                    if isinstance(data, dict) and owner_alive(
                            int(name[13:]), data.get("pid_start")) is False:
                        f.unlink()
                        n += 1
            except (OSError, ValueError):
                unreadable += 1           # an unreadable file is not judged dead; counted
                continue
    return n, unreadable


def _legacy_dir(root: Path) -> Path:
    return stm_dir(root) / "by-pid"


def drop_legacy_pointers_migration(root: Path) -> "tuple[int, int]":
    """D3: bug-109's per-store pointer files `<root>/stm/by-pid/<pid>.json` are never read;
    the SessionStart writer deletes them, counted. Returns `(dropped, failed)`: a file whose
    unlink failed is counted and said (`legacy_pointers_undropped=<n>`), never skipped
    silently (21.1 ch-bsd r1 #s2, 2026-10-19)."""
    n = 0
    failed = 0
    ld = _legacy_dir(root)
    if not ld.is_dir():
        return 0, 0
    for f in ld.glob("*.json"):
        if f.stem.isdigit():
            try:
                f.unlink()
                n += 1
            except OSError:
                failed += 1
                continue
    return n, failed


def migrate_legacy_errors(root: Path, *, liveness: bool) -> "tuple[list[str], list[str]]":
    """D6's one-shot migration of bug-109's `<root>/stm/by-pid/_errors.jsonl` into the
    user-level log (round-7 #s-3; rounds 8-11). Returns (stdout lines, stderr lines).

    1. CLAIM by `os.rename` to `_errors.migrating.<pid>.<start_token>.jsonl` (own identity
       from `proc_identity`; none → skipped, the legacy file left for the next run). A run
       that loses the race gets FileNotFoundError and counts `migrate-claim-lost`. Before
       claiming, a claim whose claimant is DEAD (`owner_alive(pid, start_token=…) is False`)
       is adopted, so a crash leaves no orphan; a live or unknown claimant's claim is left.
    2. APPEND each parseable row with its ORIGINAL `t`, `root` and `migrated_from`, plus one
       `legacy-unreadable` row stamped with the legacy file's mtime, through the ONE writer
       with its `(t, reason, migrated_from)` idempotence check inside the lock.
    3. RENAME the claim to `_errors.migrated.jsonl` only when every append returned True;
       otherwise say `migration incomplete` and leave the claim for the next run."""
    out: list[str] = []
    err: list[str] = []
    ld = _legacy_dir(root)
    legacy = ld / "_errors.jsonl"
    claims = sorted(ld.glob("_errors.migrating.*.jsonl")) if ld.is_dir() else []
    if not legacy.exists() and not claims:
        out.append("migrated=0")
        return out, err
    ident = proc_identity(os.getpid())
    if ident is None:
        out.append("migration skipped: process lookup unavailable")
        return out, err
    own_claim = ld / f"_errors.migrating.{ident[0]}.{start_token(ident[1])}.jsonl"
    migrated_total = 0
    lost = 0
    todo: "list[tuple[Path, float | None]]" = []
    if liveness:
        for c in claims:
            parts = c.name.split(".")
            # _errors.migrating.<pid>.<token>.jsonl
            if len(parts) != 5 or not parts[2].isdigit() or c == own_claim:
                continue
            if owner_alive(int(parts[2]), start_token=parts[3]) is not False:
                continue
            try:
                mtime = c.stat().st_mtime
                os.rename(c, own_claim)
            except FileNotFoundError:
                lost += 1
                continue
            todo.append((own_claim, mtime))
            break                         # one claim at a time under our own name
    if not todo and legacy.exists():
        try:
            mtime = legacy.stat().st_mtime
            os.rename(legacy, own_claim)
            todo.append((own_claim, mtime))
        except FileNotFoundError:
            lost += 1
    for claim, mtime in todo:
        rows: list[dict] = []
        bad = 0
        try:
            text = claim.read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            lost += 1
            continue
        for line in text.splitlines():
            if not line.strip():
                continue
            r = _parse_error_line(line)
            if r is None:
                bad += 1
                continue
            r = dict(r)
            r["root"] = scope_key(root)
            r["migrated_from"] = scope_key(legacy)
            r.setdefault("owner", None)
            r.setdefault("owner_start", None)
            rows.append(r)
        if bad:
            rows.append({"t": mtime, "reason": "legacy-unreadable", "n": bad,
                         "root": scope_key(root), "migrated_from": scope_key(legacy),
                         "owner": None, "owner_start": None})
        before = _count_migrated(scope_key(legacy), root)
        ok = _append_error_rows(rows, skip_existing_migrated=True)
        if not ok:
            err.append(f"migration incomplete: {len(rows)} rows not written (global store "
                       f"root absent or unwritable)")
            continue
        after = _count_migrated(scope_key(legacy), root)
        migrated_total += max(0, after[0] - before[0])
        try:
            os.rename(claim, ld / "_errors.migrated.jsonl")
        except FileNotFoundError:
            lost += 1
            continue
    if lost:
        out.append(f"migrate-claim-lost={lost}")
    if not err and (todo or not lost):
        out.append(f"migrated={migrated_total}")
    return out, err


def _count_migrated(migrated_from: str, root: Path) -> "tuple[int, int]":
    """(parseable legacy rows, legacy-unreadable rows) already migrated from one file."""
    rows = [r for r in read_pointer_errors(root=root)
            if r.get("migrated_from") == migrated_from]
    return (sum(1 for r in rows if r.get("reason") != "legacy-unreadable"),
            sum(1 for r in rows if r.get("reason") == "legacy-unreadable"))


def session_start_surfacing(root: Path, owner: "int | None"
                            ) -> "tuple[list[str], list[str]]":
    """Everything the SessionStart writer (D4) does after its pointer write, as (stdout
    lines, stderr lines): the one-shot migration of this root's legacy files (D6, D3), set
    (1) — its owner's rows — and set (2) — this root's ended-session rows, consumed by owner
    — on STDOUT where SessionStart output reaches the agent (round-8 #ns-2), the unowned
    count, and the prune (D7). `liveness_available()` is read ONCE; with it False nothing is
    consumed, adopted or pruned and each step says so."""
    out: list[str] = []
    err: list[str] = []
    live = liveness_available()
    mig_out, mig_err = migrate_legacy_errors(root, liveness=live)
    err += mig_err
    dropped_ptrs, undropped_ptrs = drop_legacy_pointers_migration(root)
    # (1) the owner's rows
    if owner is not None:
        ident = proc_identity(owner)
        if ident is None:
            out.append("own rows skipped: process lookup unavailable")
        else:
            try:
                own = advance_owner_watermark(ident)
            except OSError as e:
                err.append(f"rmx: session-pointer surfacing failed: {e}")
                own = []
            if own:
                out.append(f"rmx: pointer errors of this Claude process: "
                           f"{_reason_counts(own)} (see rmx recall-state)")
    # (2) this root's ended sessions
    if not live:
        out.append("ended_sessions skipped: process lookup unavailable")
        unowned = unowned_in_root(root)
    else:
        try:
            ended, unowned, collision = consumed_ended_sessions(root)
        except OSError as e:
            err.append(f"rmx: ended-session surfacing failed: {e}")
            ended, unowned, collision = [], unowned_in_root(root), 0
        if ended:
            out.append(f"ended_sessions: {_reason_counts(ended)} (see rmx recall-state)")
        if collision:
            out.append(f"watermark-collision={collision}")
    if unowned:
        out.append(f"unowned_in_root={unowned} (see rmx recall-state)")
    # D7 prune
    if not live:
        out.append("prune skipped: process lookup unavailable")
        pruned = None
    else:
        try:
            pruned, prune_unreadable = prune_dead_pointer_files()
        except OSError as e:
            err.append(f"rmx: by-pid prune failed: {e}")
            pruned = None
    status = list(mig_out) + [f"legacy_pointers_dropped={dropped_ptrs}"]
    if undropped_ptrs:
        status.append(f"legacy_pointers_undropped={undropped_ptrs}")
    if pruned is not None:
        status.append(f"pruned={pruned}")
        if prune_unreadable:
            status.append(f"prune_unreadable={prune_unreadable}")
    out.append("rmx session-pointer: " + " ".join(status))
    return out, err


def latest_session(root: Path) -> str | None:
    """The session id whose event ring was written most recently, or None if
    no STM exists yet. Lets read surfaces (`focus tail/context`, save-state)
    default to the active Claude session instead of the bare "default" ring —
    the hook keys STM by the Claude `session_id`, which a plain shell does not
    have in `$RMX_SESSION`."""
    d = stm_dir(root)
    if not d.is_dir():
        return None
    newest: tuple[float, str] | None = None
    for p in d.glob("*.jsonl"):
        if p.name.endswith(".tmp"):
            continue
        try:
            mtime = p.stat().st_mtime
        except OSError:
            continue
        # A subject ring is named `<session>__<subject>.jsonl`; the resumable
        # unit is still the Claude session, so strip the subject suffix.
        stem = p.stem.split("__", 1)[0]
        if newest is None or mtime > newest[0]:
            newest = (mtime, stem)
    return newest[1] if newest else None


def _safe(session: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", session) or "default"


# ---- the call log (task 24.6 R9, plan D12; L361 Q138, L497 q8) -----------------------------
#
# The ring keeps an Agent, Task, SendMessage or `mcp__*` call by tool name only (U1 D2c). On the
# mod path the `tool-pre` observe also keeps the call's full text here, beside the ring:
# `stm/<session>.calls.log` (the records, appended) and `stm/<session>.calls.idx` (one line
# `<tool_use_id> <offset> <length>` per record), so the ring's `tool_use_id` is the key a read
# seeks by. ONE writer (`call_log_append`), ONE reader (`call_log_get`, whose one caller is
# `rmx_focus(action="call_text")`; a guard in tests/test_stm.py fails a second). Never an input:
# scan, recall, the composite, topics, summarize, digests, save-state and the handoff do not open
# it. Runtime state, never committed; q8: the session archive's rules (no age reap, removed only on
# the user's word: `Stm.clear`, 34.1b's secret forget).

CALL_LOG_MAX_BYTES = 65_536


def call_log_paths(root: Path, session: str) -> "tuple[Path, Path]":
    d = stm_dir(Path(root))
    key = _safe(str(session))
    return d / f"{key}.calls.log", d / f"{key}.calls.idx"


def _call_log_index(idx: Path) -> "dict[str, tuple[int, int]]":
    out: "dict[str, tuple[int, int]]" = {}
    try:
        text = idx.read_text(encoding="utf-8")
    except FileNotFoundError:
        return out
    for ln in text.splitlines():
        parts = ln.split()
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            out.setdefault(parts[0], (int(parts[1]), int(parts[2])))
    return out


def call_log_append(root: Path, session: str, tool_use_id: str, text: str) -> bool:
    """Append one call's text (cut at `CALL_LOG_MAX_BYTES` UTF-8 bytes on a character boundary,
    with `truncated` and the full byte `length` recorded) and its index line. Once per
    `tool_use_id`: a second append for an id the index holds writes nothing and answers False.
    A tool_use_id with whitespace cannot be an index key and raises ValueError. Raises OSError
    when the pair cannot be written (a memory path: never masked)."""
    if not tool_use_id or any(c.isspace() for c in tool_use_id):
        raise ValueError(f"call log: tool_use_id {tool_use_id!r} cannot key the index")
    log, idx = call_log_paths(root, session)
    raw = text.encode("utf-8")
    cut = raw[:CALL_LOG_MAX_BYTES].decode("utf-8", "ignore").encode("utf-8")
    rec = (json.dumps({"tool_use_id": tool_use_id, "truncated": len(cut) < len(raw),
                       "length": len(raw), "text": cut.decode("utf-8")},
                      ensure_ascii=False) + "\n").encode("utf-8")
    # bug-565 (bsd-0920 S2): several Agent calls in one message fire their `tool-pre` observes
    # at once. The once-check, the record's offset and the index line are ONE step under the
    # ledger helper's lock (`jsonl_ledger.locked`, the lock every append-only ledger takes);
    # unlocked, two appends read the same end of file and the index named the wrong records.
    with jsonl_ledger.locked(log):
        if tool_use_id in _call_log_index(idx):
            return False
        with open(log, "ab") as f:
            offset = f.seek(0, os.SEEK_END)
            f.write(rec)
        with open(idx, "a", encoding="utf-8") as f:
            f.write(f"{tool_use_id} {offset} {len(rec)}\n")
    return True


def call_log_get(root: Path, session: str, tool_use_id: str) -> "dict | None":
    """The logged text of one call, `{"text", "truncated", "length"}`, read by seeking to the
    record the index names (the log is never scanned); None when the index has no such id. A
    record that does not parse at its indexed place raises ValueError (said, never guessed)."""
    log, idx = call_log_paths(root, session)
    at = _call_log_index(idx).get(tool_use_id)
    if at is None:
        return None
    with open(log, "rb") as f:
        f.seek(at[0])
        raw = f.read(at[1])
    try:
        rec = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ValueError(f"call log {log}: the record of {tool_use_id} at {at[0]} does not "
                         f"parse ({type(e).__name__}: {e})") from None
    if rec.get("tool_use_id") != tool_use_id:
        raise ValueError(f"call log {log}: the record at {at[0]} is "
                         f"{rec.get('tool_use_id')!r}, not {tool_use_id!r}")
    return {"text": rec.get("text", ""), "truncated": bool(rec.get("truncated")),
            "length": int(rec.get("length", 0))}


# ---- the compaction marker (task 10.3 R1-R4 with task-I1.b2 D1-D5; ADR 0007 #once) ----------
#
# "The window was emptied here." Compaction and /clear drop every byte a hook injected, so an
# injected rule must be delivered again after them (ADR 0007 #once: an entry older than its own
# context's marker suppresses nothing). One file per context under the session's `.emitted`
# directory, written by temp + replace (10.3 f2: one writer per file, no read-modify-write
# between the concurrent hooks). A subagent's or a teammate's envelope carries the LEAD's
# `session_id` plus its own `agent_id` (bug-307, 2026-11-24), so its compaction writes
# `marker.<agent_id>.json` and never the session's (task-I1.b2 #d3): its context is not the
# lead's. The marker is not a ring event and not a focus-graph field (10.3 R3).

MARKER_SCHEMA = 1
MARKER_SOURCES = ("precompact", "compact", "clear")


class Marker(typing.NamedTuple):
    """The newest compaction of one context: `ts` epoch seconds, `source` one of
    `MARKER_SOURCES`, or `unreadable` (10.3 f5: a file that exists and cannot be read counts
    as "marker now", because a missed reset is the unsafe direction)."""
    ts: float
    source: str


def emitted_dir(root: Path, session: str) -> Path:
    """`<store>/stm/<session>.emitted/`: the session's last-emitted state (10.3 f2): the
    markers, and the once-ledger entries of task-I1.b3 under `instructions/` (ADR 0007
    #once)."""
    return stm_dir(root) / f"{_safe(str(session))}.emitted"


def marker_path(root: Path, session: str, agent_id: "str | None" = None) -> Path:
    """`marker.json` for the main thread; `marker.<agent_id>.json` for a subagent's or a
    teammate's own compaction (task-I1.b2 #d3)."""
    name = f"marker.{_safe(str(agent_id))}.json" if agent_id else "marker.json"
    return emitted_dir(root, session) / name


def mark_compaction(root: Path, session: str, *, source: str,
                    agent_id: "str | None" = None, writer: str = "rmx focus hook") -> dict:
    """Write the context's marker (10.3 R1): `{schema, ts, source, writer}` by temp file +
    replace, creating the directory. Raises `OSError` when it cannot be written (the caller
    says it in ONE `Error: compaction marker not written: ...` line, exit 1; 10.3 R4,
    task-I1.b2 #d2, never exit 2: bug-308) and `ValueError` for a source that is not a
    compaction. Deletes nothing."""
    import sys
    if source not in MARKER_SOURCES:
        raise ValueError(f"not a compaction source: {source!r} (want one of "
                         f"{', '.join(MARKER_SOURCES)})")
    p = marker_path(root, session, agent_id)
    doc = {"schema": MARKER_SCHEMA, "ts": time.time(), "source": source, "writer": writer}
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = _tmp_for(p)
    try:
        tmp.write_text(json.dumps(doc, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        try:
            tmp.unlink(missing_ok=True)
        except OSError as e:
            # The write's own error is the one raised; a leftover temp is said, not hidden.
            print(f"rmx: could not remove the temp marker {tmp}: {type(e).__name__}: {e}",
                  file=sys.stderr)
        raise
    return doc


def last_marker(root: Path, session: str, agent_id: "str | None" = None, *,
                say: bool = True) -> "Marker | None":
    """The context's marker (10.3 R2): None when it has none. A subagent's read is its own file
    only: it never falls back to the session's marker (task-I1.b2 #d3; ADR 0007 #once, "a
    subagent never inherits the lead's entries"). A file that exists and cannot be read or
    parsed is `Marker(ts=<its mtime>, source="unreadable")` plus ONE stderr line (10.3 f5, as
    amended by bsd-i1b3 confirm-lite M-c: the mtime, not now). `say=False` is for a caller that
    says the problem itself, once (the dispatcher counts it as its failure line). Every
    reader calls this; nothing opens the file directly."""
    import sys
    p = marker_path(root, session, agent_id)
    problem = None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:      # unreadable, not UTF-8, or not JSON
        d, problem = None, f"{type(e).__name__}: {e}"
    if problem is None:
        if not isinstance(d, dict):
            problem = "not a JSON object"
        elif not isinstance(d.get("ts"), (int, float)) or isinstance(d.get("ts"), bool):
            problem = "no numeric ts"
        elif d.get("source") not in MARKER_SOURCES:
            problem = f"unknown source {d.get('source')!r}"
    if problem is not None:
        # The ts of an unreadable marker is the FILE's mtime (bsd-i1b3 confirm-lite M-c,
        # 2026-11-26): the dispatcher resets its once entries on it (r1 B1: "now" trapped a
        # gate, every retry was newer than nothing), so the message says what is done. A file
        # whose mtime cannot be read either resets nothing: ts 0.
        try:
            mtime = p.stat().st_mtime
            said = f"read as a compaction at its mtime {mtime:.0f}"
        except OSError as e:
            mtime = 0.0
            said = f"its mtime is unreadable too ({type(e).__name__}); it resets nothing"
        if say:
            print(f"rmx: compaction marker {p} unreadable ({problem}); {said}", file=sys.stderr)
        return Marker(ts=mtime, source="unreadable")
    return Marker(ts=float(d["ts"]), source=str(d["source"]))


def subject_slug(label: str) -> str:
    """Slug a subject label into a stable partition-key fragment. Lowercase,
    non-alphanumerics → `_`, collapsed, capped. Empty → 'subject'."""
    s = re.sub(r"[^a-z0-9]+", "_", str(label).lower()).strip("_")
    return s[:48] or "subject"


def cluster_cid(members: "typing.Iterable[str]") -> str:
    """THE member-set hash of a cluster: 8 hex chars of sha256 over the sorted
    member names joined by `\\n`.

    Task 26.6 builds plan-19's 19.4 R6 here (19.6 R9 shares it, d9ca; round-11
    #m11-4 pinned the bytes), 2026-11-09. `memory compile` named unlabeled and
    duplicate-label clusters by their ORDER (`unlabeled-3`, `tandem-2`), so a
    re-compile that only reordered clusters renamed them and a `--subject` line
    in `MEMORY.md` could name a different group. A name derived from the member
    SET is independent of order; a changed membership is a different subject.
    The `\\n` join keeps {`ab`, `c`} and {`a`, `bc`} apart."""
    import hashlib
    joined = "\n".join(sorted(str(m) for m in members))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:8]


def _partition_key(session: str, subject: "str | None") -> str:
    """The on-disk key for an STM partition. Bare session when no subject is
    active; `<session>__<subject-slug>` when one is. The `__` separator never
    collides with a Claude session id (a hyphenated uuid)."""
    base = _safe(session)
    return f"{base}__{subject}" if subject else base


def _edge_key(a: str, b: str) -> str:
    return "\x00".join(sorted((a, b)))


class Stm:
    """File-backed short-term memory for one (root, session)."""

    def __init__(self, root: Path, session: str | None = None,
                 size: int = RING_SIZE, node_budget: int = NODE_BUDGET,
                 subject: "str | None" = None):
        self.root = Path(root)
        self.session = session or session_id()
        self.size = size
        self.node_budget = node_budget
        self._dir = stm_dir(self.root)
        # The active-subject pointer is keyed by the RAW session, so every
        # subject of a session shares one pointer. An explicit `subject` arg
        # overrides it (None = inherit the active subject, "" = force bare).
        self._subject_path = self._dir / f"{_safe(self.session)}.subject.json"
        self.subject = subject if subject is not None else self._read_subject()
        self.subject = self.subject or None
        self._rebind()

    def _rebind(self) -> None:
        """(Re)point the ring/graph/tasks/marks files at the active partition
        key — `<session>` or `<session>__<subject>`."""
        key = _partition_key(self.session, self.subject)
        self._key = key
        self._path = self._dir / f"{key}.jsonl"
        self._graph_path = self._dir / f"{key}.focus.json"
        self._tasks_path = self._dir / f"{key}.tasks.json"
        self._marks_path = self._dir / f"{key}.marks.json"
        self._inflight_path = self._dir / f"{key}.inflight.json"

    # ---- subject (named STM partition; durable face lives in the memory store) ----
    def _read_subject(self) -> "str | None":
        try:
            d = json.loads(self._subject_path.read_text())
            return d.get("subject") or None
        except (OSError, json.JSONDecodeError):
            return None

    def set_subject(self, label: str) -> dict:
        """Set the active subject for this session and rebind to its partition.
        Returns the pointer record. Idempotent for the same label."""
        slug = subject_slug(label)
        self._dir.mkdir(parents=True, exist_ok=True)
        rec = {"subject": slug, "label": label,
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        tmp = _tmp_for(self._subject_path)
        tmp.write_text(json.dumps(rec))
        tmp.replace(self._subject_path)
        self.subject = slug
        self._rebind()
        return rec

    def get_subject(self) -> "dict | None":
        try:
            return json.loads(self._subject_path.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def clear_subject(self) -> bool:
        """Unset the active subject (revert to the bare session ring). Returns
        True if one was set."""
        existed = self._subject_path.exists()
        try:
            self._subject_path.unlink()
        except OSError:
            pass
        self.subject = None
        self._rebind()
        return existed

    # ---- event ring (provenance) ----
    def record(self, kind: str, terse: str, *, refs: list[str] | None = None,
               detail: str | None = None, extra: dict | None = None) -> dict:
        """Append one event to the ring.

        `detail` is the verbatim surface action — the shell command, the grep
        pattern, the tool_input — kept on the TIMELINE only. It never reaches
        `_extract_refs` and never enters the focus graph, so it cannot admit
        `Bash`/`echo`/path-segment noise as concept nodes. `terse` stays the
        graph-facing summary; `detail` answers "what was actually run", which
        `terse` deliberately drops once path refs are extractable."""
        if kind not in EVENT_KINDS:
            kind = "tool"
        rlist = refs if refs is not None else _extract_refs(terse)
        ev = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "session": self.session,
            "kind": kind,
            "terse": terse[:500],
            "refs": rlist,
            "task": self.current_task_desc(),
        }
        if detail:
            ev["detail"] = detail[:DETAIL_MAX]
        if kind == "input":
            # R9: an input event carries its prompt's sha256 and a sub-second epoch, so a
            # pre-prompt snapshot can be matched to it (the ring's `ts` is cut to the second).
            ev["t"] = time.time()
            ev["prompt_sha"] = prompt_sha(terse)
        if extra:
            ev.update(extra)
        self._dir.mkdir(parents=True, exist_ok=True)
        with self._path.open("a") as f:
            f.write(json.dumps(ev) + "\n")
        # The jsonl is the FULL, append-only session log — never trimmed, so the
        # complete context is always retrievable from disk (`focus export`). The
        # live focus GRAPH stays bounded independently via node-budget eviction,
        # so an unbounded log doesn't grow the working set.
        if is_own_event(ev):
            # bug-103: an agent's line stays in the log, never in the lead's focus graph
            self._ingest_into_graph(rlist, new_turn=(kind == "input"))
        return ev

    # ---- in-flight tool calls (PreToolUse) --------------------------------
    #
    # PostToolUse only fires for calls that COMPLETE. A tool that hangs, is
    # denied, or takes the session down leaves no trace at all — precisely the
    # moment a post-mortem wants. PreToolUse writes the call here first; the
    # matching PostToolUse clears it. Whatever is still parked when the next
    # turn starts never finished, and gets folded into the ring as an
    # `abandoned` event.
    #
    # A sidecar rather than a ring entry: the ring is append-only, so a
    # pre/post pair would either double every tool event or need a rewrite.

    def _read_inflight(self) -> dict:
        try:
            d = json.loads(self._inflight_path.read_text())
            return d if isinstance(d, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_inflight(self, d: dict) -> None:
        """Replace the sidecar by temp + rename (a per-writer temp). RAISES OSError when it
        cannot be written: until task-I1.b3 (C13, lead ruling on RED's trap 17, 2026-11-26)
        an `except OSError: pass` here made a `tool-pre` capture into an unwritable `stm/`
        exit 0 with nothing parked and nothing said. The capture command now says it in one
        line and exits 1; with the `instructions` option on, its generated entry counts it
        (`hooks._counted`). The caller holds `_rmw_locked` over its read and this write
        (bug-601); a write without it raises."""
        import sys
        _require_rmw_held(self._inflight_path)
        self._dir.mkdir(parents=True, exist_ok=True)
        # A per-writer temp name (bsd-i1b3 r1 S2, bug-474, bug-601): with one fixed
        # `.json.tmp`, 12 parallel captures shared the file and a failure was blamed on the
        # wrong caller.
        tmp = _tmp_for(self._inflight_path)
        try:
            tmp.write_text(json.dumps(d))
            tmp.replace(self._inflight_path)
        except OSError:
            try:
                tmp.unlink(missing_ok=True)
            except OSError as e:
                # The write's own error is the one raised; a leftover temp is said, not hidden.
                print(f"rmx: could not remove the temp in-flight file {tmp}: "
                      f"{type(e).__name__}: {e}", file=sys.stderr)
            raise

    def inflight_begin(self, key: str, *, terse: str, refs: list[str],
                       detail: str | None = None, sig: dict | None = None,
                       call: "dict | None" = None) -> dict:
        """Park a tool call as started. Bounded so a runaway session can't grow
        the sidecar without limit. `call` is the builder's call fields (`tool`, `cwd`,
        `tool_use_id`, `origin`; task 24.6 R4), kept so the sweep's `abandoned` line carries
        them as the completed `tool` line would. The read and the write are one hold of
        `_rmw_locked` (bug-601/bug-332: parallel parks of one session each kept their own)."""
        rec = {"t": time.time(), "terse": terse[:500], "refs": refs,
               "detail": (detail or "")[:DETAIL_MAX] or None}
        if sig is not None:
            rec["sig"] = sig       # bug-318: {repo: ref state} before the ref-moving verbs
        if call:
            rec["call"] = dict(call)
        with _rmw_locked(self._inflight_path):
            d = self._read_inflight()
            if len(d) > INFLIGHT_BUDGET:
                for k in sorted(d, key=lambda k: d[k].get("t", 0))[:len(d) // 2]:
                    d.pop(k, None)
            d[key] = rec
            self._write_inflight(d)
        return rec

    def inflight_end(self, key: str) -> dict | None:
        """Clear a completed call. Returns the parked record if there was one. One hold of
        `_rmw_locked` over the read and the write (bug-601)."""
        with _rmw_locked(self._inflight_path):
            d = self._read_inflight()
            rec = d.pop(key, None)
            if rec is not None:
                self._write_inflight(d)
        return rec

    def inflight_sweep(self, *, max_age_s: float = 90.0) -> list[dict]:
        """Fold calls that never completed into the ring as `abandoned` tool
        events. Called at the top of each turn (the `input` hook), so a hang or
        a denial shows up on the timeline by the next prompt.

        The unlocked first read only decides that there is nothing to do (no file, nothing
        stale), so a sweep with nothing parked creates no lock file; the fold itself re-reads
        and writes under `_rmw_locked` (bug-601), so a park that lands meanwhile is kept."""
        def _stale(d: dict, now: float) -> dict:
            return {k: v for k, v in d.items() if now - float(v.get("t") or 0) > max_age_s}

        if not _stale(self._read_inflight(), time.time()):
            return []
        out = []
        with _rmw_locked(self._inflight_path):
            d = self._read_inflight()
            stale = _stale(d, time.time())
            if not stale:
                return []
            for k, v in stale.items():
                call = v.get("call") if isinstance(v.get("call"), dict) else {}
                out.append(self.record(
                    "tool", v.get("terse") or "tool",
                    refs=list(v.get("refs") or []),
                    detail=v.get("detail"),
                    extra={**call, "abandoned": True},
                ))
                d.pop(k, None)
            self._write_inflight(d)
        return out

    # ---- the pre-prompt state (task 21.1 R9) --------------------------------
    #
    # The recall and scan hooks run IN PARALLEL with `focus hook --event input`
    # (Claude Code runs an event's hooks in parallel), and the input hook changes
    # the ring and the graph they read: its sweep folds parked calls in, then the
    # input record ingests the prompt. Live 2026-10-14: 17 of session db80475a's
    # 78 recorded prompts directly followed a sweep. No wall-clock margin on a
    # second-truncated `ts` separates this prompt from the last, so the input
    # hook writes ONE snapshot as its FIRST state change, and every prompt-time
    # reader resolves its phase inputs through `pre_prompt_state`.

    def _pre_path(self) -> Path:
        return self._dir / f"{self._key}.pre.json"

    def events_n(self) -> int:
        """R9's event count: complete ring lines whose `origin` is `parent` or
        absent (19.0 R2's field), so a background subagent's events landing in
        the parent ring do not move it. Until 19.0 R2 ships no event carries
        `origin` and every line counts (stated in the R7 usage report's footer)."""
        if not self._path.exists():
            return 0
        n = 0
        try:
            with self._path.open("rb") as f:
                for ln in f:
                    if not ln.endswith(b"\n"):
                        continue                  # a torn last line is not complete
                    if b'"origin"' not in ln:
                        n += 1
                        continue
                    try:
                        if is_own_event(json.loads(ln)):
                            n += 1
                    except ValueError:
                        continue
        except OSError:
            return 0
        return n

    def snapshot_pre_prompt(self, prompt: str) -> None:
        """Write `<session>.pre.json` = `{prompt_sha, wall, turn, events_n, graph,
        topic_cache, topic_match}` by tmp + `os.replace`. The input hook calls it
        for EVERY non-empty prompt, ambient included (the sweep changes state on
        an ambient prompt too), BEFORE its sweep and its input record — so a
        reader that finds no matching snapshot after reading the live state read
        a state the input hook had not yet touched."""
        g = self._load_graph()
        rec = {"prompt_sha": prompt_sha(prompt), "wall": time.time(),
               "turn": int(g.get("turn", 0)), "events_n": self.events_n(),
               "graph": g, "topic_cache": {}, "topic_match": {}}
        self._dir.mkdir(parents=True, exist_ok=True)
        p = self._pre_path()
        tmp = _tmp_for(p)
        tmp.write_text(json.dumps(rec))
        os.replace(tmp, p)

    def tail(self, n: int = 50) -> list[dict]:
        """Last n events. Reads the full log but keeps only the last n in
        memory (deque) so it stays cheap as the log grows."""
        if not self._path.exists():
            return []
        from collections import deque
        out = []
        try:
            with self._path.open() as f:
                for ln in deque(f, maxlen=n):
                    try:
                        out.append(json.loads(ln))
                    except json.JSONDecodeError:
                        pass
        except OSError:
            return []
        return out

    def all_events(self) -> list[dict]:
        """The ENTIRE session log (full context), not just a recent window."""
        if not self._path.exists():
            return []
        out = []
        try:
            for ln in self._path.read_text().splitlines():
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
        except OSError:
            return []
        return out

    def own_events(self) -> list[dict]:
        """The session's own lines (`is_own_event`), oldest first: what the lead's digest
        reads (bug-103). A reader that numbers lines into the full log (`focus show`) keeps
        `all_events` and skips with `is_own_event` instead."""
        return [e for e in self.all_events() if is_own_event(e)]

    def event_count(self) -> int:
        """Cheap total event count (line count, no parse)."""
        if not self._path.exists():
            return 0
        try:
            with self._path.open() as f:
                return sum(1 for _ in f)
        except OSError:
            return 0

    def clear(self) -> None:
        """Empty the session's STM: the ring, graph, tasks and marks, and the call log pair
        beside the ring (task 24.6 R9: `focus clear` is the user's word, q8)."""
        for p in (self._path, self._graph_path, self._tasks_path, self._marks_path,
                  *call_log_paths(self.root, self.session)):
            try:
                p.unlink()
            except OSError:
                pass

    # ---- focus graph (maintained, scored) ----
    def _load_graph(self) -> dict:
        """The raw focus graph, for EVERY reader. An absent or unparseable file is an empty
        graph, as always. A file that parses but is not a focus graph (`focus_graph_problem`)
        is corrupt (bug-268, folded by ruling L178, 2026-11-15): it is said once per process
        in one stderr line, recorded for the call's capture record (`graph_corruption`), and
        read as an empty graph, so the next focus hook rewrites it. Before the fold only the
        telemetry phase read checked the shape; the focus hook (`snapshot_pre_prompt`,
        `_ingest_into_graph`), `focus_graph` (the composite, `focus context`) and `pin` raised
        on `[]` and the hook died before it could rewrite the file, so the corruption stuck."""
        if not self._graph_path.exists():
            return {"turn": 0, "nodes": {}, "edges": {}}
        try:
            g = json.loads(self._graph_path.read_text())
        except (json.JSONDecodeError, OSError):
            return {"turn": 0, "nodes": {}, "edges": {}}
        problem = focus_graph_problem(g)
        if problem:
            _say_corrupt(self._graph_path, problem)
            return {"turn": 0, "nodes": {}, "edges": {}}
        g.setdefault("turn", 0); g.setdefault("nodes", {}); g.setdefault("edges", {})
        return g

    def _save_graph(self, g: dict) -> None:
        """Replace the focus graph. The caller holds `_rmw_locked(self._graph_path)` over the
        load it changed and this save (bug-601); a save without it raises."""
        _require_rmw_held(self._graph_path)
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = _tmp_for(self._graph_path)
        tmp.write_text(json.dumps(g))
        tmp.replace(self._graph_path)
        _CORRUPT_SEEN.pop(str(self._graph_path), None)     # rewritten: no longer corrupt

    def _apply_turn(self, g: dict, refs: list[str], *, new_turn: bool) -> None:
        """Fold one event's refs into graph `g` in place — the pure ingest step,
        shared by the live `record` path and the offline `rebuild_focus` replay.
        Does NOT load or save; the caller owns persistence."""
        if new_turn:
            g["turn"] += 1
            for nd in g["nodes"].values():
                if not nd.get("frontier"):
                    nd["recency"] *= DECAY  # staleness falls out of scoring
        turn = g["turn"]
        admitted = self._admit(g, refs[:MAX_ADMIT_PER_TURN], turn)
        # co-occurrence edges among admitted refs (in-place weight bump)
        for i in range(len(admitted)):
            for j in range(i + 1, len(admitted)):
                k = _edge_key(admitted[i], admitted[j])
                g["edges"][k] = g["edges"].get(k, 0.0) + 1.0
        self._evict(g)

    def _ingest_into_graph(self, refs: list[str], *, new_turn: bool) -> None:
        if not refs and not new_turn:
            return
        with _rmw_locked(self._graph_path):
            g = self._load_graph()
            self._apply_turn(g, refs, new_turn=new_turn)
            self._save_graph(g)

    def rebuild_focus(self, *, drop_ambient: bool = True,
                      drop_junk: bool = True, dry_run: bool = False) -> dict:
        """Recompute the focus graph from the event ring, dropping machine noise
        that older ingests admitted: ambient turns (hub/bus channel messages,
        system/task notifications recorded as `input`), shape-junk refs
        (tool/message ids, hex blobs, deep tmp paths), and a subagent's or a
        teammate's lines (`is_own_event`, bug-103; counted in `dropped_events`
        with the ambient turns). Replays the SAME ingest
        math over the surviving events into a fresh graph and swaps it in.

        The ring is left intact (full provenance); only the maintained graph is
        rewritten. When `dry_run`, the fresh graph is computed and measured but
        NOT swapped in — the on-disk graph is untouched. Returns a stats dict for
        reporting / dry-run callers; `dry_run` is echoed back in it. A real rebuild holds the
        graph's `_rmw_locked` from the ring read to the swap (bug-601), so an event recorded
        meanwhile is in the replay or ingested after the swap, never lost to it."""
        if dry_run:
            return self._rebuild_focus(drop_ambient=drop_ambient, drop_junk=drop_junk,
                                       dry_run=True)
        with _rmw_locked(self._graph_path):
            return self._rebuild_focus(drop_ambient=drop_ambient, drop_junk=drop_junk,
                                       dry_run=False)

    def _rebuild_focus(self, *, drop_ambient: bool, drop_junk: bool, dry_run: bool) -> dict:
        events = self.all_events()
        g = {"turn": 0, "nodes": {}, "edges": {}}
        dropped_events = 0
        dropped_refs = 0
        for ev in events:
            kind = ev.get("kind", "tool")
            terse = ev.get("terse", "")
            if not is_own_event(ev):
                # bug-103: a replay must not re-admit an agent's refs the record kept out
                dropped_events += 1
                continue
            if drop_ambient and kind == "input" and is_ambient_text(terse):
                dropped_events += 1
                continue
            refs = ev.get("refs") or []
            if drop_junk:
                kept = [r for r in refs if not is_junk_ref(r)]
                dropped_refs += len(refs) - len(kept)
                refs = kept
            self._apply_turn(g, refs, new_turn=(kind == "input"))
        if not dry_run:
            self._save_graph(g)
        return {"session": self._key, "events": len(events),
                "dropped_events": dropped_events, "dropped_refs": dropped_refs,
                "nodes": len(g["nodes"]), "edges": len(g["edges"]),
                "dry_run": dry_run}

    def _admit(self, g: dict, refs: list[str], turn: int) -> list[str]:
        """Create/refresh nodes in place (stable key = ref name). Rehydrates a
        frontier stub on re-touch. Returns the admitted names."""
        out = []
        for name in refs:
            if not name:
                continue
            nd = g["nodes"].get(name)
            if nd is None:
                g["nodes"][name] = {
                    "name": name, "kind": _ref_kind(name),
                    "recency": 1.0, "freq": 1, "pin": 0, "frontier": False,
                    "first_turn": turn, "last_turn": turn,
                    "updated": time.strftime("%Y-%m-%dT%H:%M:%S"),
                }
            else:
                nd["recency"] = 1.0          # touch resets recency
                nd["freq"] = nd.get("freq", 0) + 1
                nd["frontier"] = False       # rehydrate stub
                nd["last_turn"] = turn
                nd["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            out.append(name)
        return out

    def _degree(self, g: dict) -> dict[str, int]:
        return _graph_degree(g)

    def _score(self, nd: dict, maxfreq: int, deg: dict, maxdeg: int) -> float:
        return _node_score(nd, maxfreq, deg, maxdeg)

    def _evict(self, g: dict) -> None:
        nodes = g["nodes"]
        real = [n for n, nd in nodes.items() if not nd.get("frontier")]
        if len(real) <= self.node_budget:
            self._evict_frontier(g)
            return
        deg = self._degree(g)
        maxdeg = max(deg.values()) if deg else 1
        while len(real) > self.node_budget:
            maxfreq = max((nodes[n].get("freq", 0) for n in real), default=1) or 1
            cand = [n for n in real if not nodes[n].get("pin")]
            if not cand:
                break  # everything pinned
            victim = min(cand, key=lambda n: self._score(nodes[n], maxfreq, deg, maxdeg))
            # surviving real neighbor? → leave a frontier breadcrumb, else delete
            has_live_neighbor = any(
                (other in nodes and not nodes[other].get("frontier") and other != victim)
                for other in _neighbors(g, victim)
            )
            if has_live_neighbor:
                nodes[victim]["frontier"] = True
                nodes[victim]["recency"] = 0.0
            else:
                _drop_node(g, victim)
            real = [n for n, nd in nodes.items() if not nd.get("frontier")]
            deg = self._degree(g)
            maxdeg = max(deg.values()) if deg else 1
        self._evict_frontier(g)

    def _evict_frontier(self, g: dict) -> None:
        nodes = g["nodes"]
        front = [n for n, nd in nodes.items() if nd.get("frontier")]
        if len(front) <= FRONTIER_BUDGET:
            return
        front.sort(key=lambda n: nodes[n].get("last_turn", 0))  # oldest first
        for victim in front[: len(front) - FRONTIER_BUDGET]:
            _drop_node(g, victim)

    def focus_graph(self, *, top: int = 30, include_frontier: bool = False) -> dict:
        """Ranked snapshot of the maintained focus graph (best-scoring first)."""
        view = focus_view(self._load_graph(), top=top, include_frontier=include_frontier)
        return {"session": self.session, "turn": view["turn"],
                "events": self.event_count(), "nodes": view["nodes"],
                "edges": view["edges"], "focus": view["focus"]}

    def pin(self, name: str, value: bool = True) -> bool:
        with _rmw_locked(self._graph_path):
            g = self._load_graph()
            nd = g["nodes"].get(name)
            if nd is None:
                return False
            nd["pin"] = 1 if value else 0
            if value:
                nd["frontier"] = False
            self._save_graph(g)
        return True

    # ---- task pushdown stack ----
    def _load_tasks(self) -> list[dict]:
        if not self._tasks_path.exists():
            return []
        try:
            return json.loads(self._tasks_path.read_text())
        except (json.JSONDecodeError, OSError):
            return []

    def _save_tasks(self, stack: list[dict]) -> None:
        """The caller holds `_rmw_locked(self._tasks_path)` over its load and this save
        (bug-601); a save without it raises."""
        _require_rmw_held(self._tasks_path)
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = _tmp_for(self._tasks_path)
        tmp.write_text(json.dumps(stack, indent=2))
        tmp.replace(self._tasks_path)

    def current_task_desc(self) -> str | None:
        stack = self._load_tasks()
        return stack[-1]["desc"] if stack else None

    def task_push(self, desc: str) -> dict:
        snap = self.focus_graph(top=12)["focus"]
        with _rmw_locked(self._tasks_path):
            stack = self._load_tasks()
            stack.append({"desc": desc, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                          "focus_snapshot": snap})
            self._save_tasks(stack)
        return {"depth": len(stack), "current": desc}

    def _find_task(self, stack: list[dict], selector: str) -> "int | None":
        """Resolve a stack index from a selector: a 1-based index as shown by
        `stash-list` (top = 1), or a case-insensitive desc substring (most
        recent match wins). Enables out-of-order pop."""
        s = str(selector).strip()
        if not s:
            return len(stack) - 1 if stack else None
        if s.lstrip("+").isdigit():
            i = len(stack) - int(s)   # display 1 == top == stack[-1]
            return i if 0 <= i < len(stack) else None
        for i in range(len(stack) - 1, -1, -1):
            if s.lower() in stack[i]["desc"].lower():
                return i
        return None

    def task_pop(self, selector: str | None = None) -> dict:
        """Pop a stash and restore ITS focus snapshot (git-stash semantics: you
        resume exactly where you stashed). Default = top; `selector` (index or
        desc substring) pops out of order."""
        with _rmw_locked(self._tasks_path):
            stack = self._load_tasks()
            if not stack:
                return {"popped": None, "depth": 0, "restored": None,
                        "restored_focus": []}
            idx = (len(stack) - 1) if selector is None \
                else self._find_task(stack, selector)
            if idx is None:
                return {"popped": None, "depth": len(stack), "restored": None,
                        "restored_focus": [],
                        "error": f"no stash matching {selector!r}"}
            popped = stack.pop(idx)
            self._save_tasks(stack)
        snap = popped.get("focus_snapshot") or []
        # Re-warm the resumed work's focus.
        self._ingest_into_graph(list(snap), new_turn=False)
        return {"popped": popped["desc"], "depth": len(stack),
                "restored": popped["desc"], "restored_focus": snap}

    def task_list(self) -> list[dict]:
        return self._load_tasks()

    def task_current(self) -> dict | None:
        stack = self._load_tasks()
        return stack[-1] if stack else None

    def task_swap(self) -> dict:
        with _rmw_locked(self._tasks_path):
            stack = self._load_tasks()
            if len(stack) < 2:
                return {"swapped": False, "current": stack[-1]["desc"] if stack else None}
            stack[-1], stack[-2] = stack[-2], stack[-1]
            self._save_tasks(stack)
        return {"swapped": True, "current": stack[-1]["desc"]}

    # ---- soft branch detours (lightweight focus rewind points) ----
    # A detour is NOT a stash: no git, no stack discipline — just a focus
    # return-point you bookmark before chasing a related-but-off-task tangent,
    # then rewind to. The tangent stays in the full log (clusters as its own
    # topic); `return` re-warms the pre-detour focus.
    def _load_marks(self) -> list[dict]:
        p = self._marks_path
        if not p.exists():
            return []
        try:
            return json.loads(p.read_text())
        except (json.JSONDecodeError, OSError):
            return []

    def _save_marks(self, marks: list[dict]) -> None:
        """The caller holds `_rmw_locked(self._marks_path)` over its load and this save
        (bug-601); a save without it raises."""
        _require_rmw_held(self._marks_path)
        self._dir.mkdir(parents=True, exist_ok=True)
        p = self._marks_path
        tmp = _tmp_for(p)
        tmp.write_text(json.dumps(marks, indent=2))
        tmp.replace(p)

    def _find_mark(self, marks: list[dict], selector: str) -> "int | None":
        s = str(selector).strip()
        if not s:
            return len(marks) - 1 if marks else None
        if s.lstrip("+").isdigit():
            i = len(marks) - int(s)   # display 1 == most recent == marks[-1]
            return i if 0 <= i < len(marks) else None
        for i in range(len(marks) - 1, -1, -1):
            if s.lower() in marks[i]["label"].lower():
                return i
        return None

    def focus_mark(self, label: str = "") -> dict:
        """Drop a soft-detour return-point: the current focus snapshot + log
        line. Also logs a `mark` event so the detour shows on the timeline."""
        snap = self.focus_graph(top=12)["focus"]
        with _rmw_locked(self._marks_path):
            marks = self._load_marks()
            mark = {"label": label or f"detour-{len(marks) + 1}",
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "line": self.event_count() + 1, "focus_snapshot": snap}
            marks.append(mark)
            self._save_marks(marks)
        self.record("mark", f"⤴ detour: {mark['label']}", refs=[])
        return mark

    def focus_marks(self) -> list[dict]:
        return self._load_marks()

    def focus_return(self, selector: str | None = None) -> dict:
        """Rewind focus to a detour return-point (re-warm its snapshot). The
        tangent's events stay in the log. Default = most recent; `selector`
        (index or label substring) returns from a specific detour."""
        with _rmw_locked(self._marks_path):
            marks = self._load_marks()
            if not marks:
                return {"returned": None, "focus": [], "remaining": 0}
            idx = (len(marks) - 1) if selector is None \
                else self._find_mark(marks, selector)
            if idx is None:
                return {"returned": None, "focus": [], "remaining": len(marks),
                        "error": f"no detour matching {selector!r}"}
            mark = marks.pop(idx)
            self._save_marks(marks)
        snap = mark.get("focus_snapshot") or []
        self._ingest_into_graph(list(snap), new_turn=False)
        self.record("mark", f"⤶ return: {mark['label']}", refs=list(snap)[:6])
        return {"returned": mark["label"], "line": mark.get("line"),
                "focus": snap, "remaining": len(marks)}


def _graph_degree(g: dict) -> dict[str, int]:
    deg: dict[str, int] = {}
    for k in g["edges"]:
        a, b = k.split("\x00")
        deg[a] = deg.get(a, 0) + 1
        deg[b] = deg.get(b, 0) + 1
    return deg


def _node_score(nd: dict, maxfreq: int, deg: dict, maxdeg: int) -> float:
    freq = (nd.get("freq", 0) / maxfreq) if maxfreq else 0.0
    cen = (deg.get(nd["name"], 0) / maxdeg) if maxdeg else 0.0
    return (W_RECENCY * nd.get("recency", 0.0) + W_FREQ * freq
            + W_CENTRALITY * cen + W_PIN * nd.get("pin", 0))


def focus_view(g: dict, *, top: int = 30, include_frontier: bool = False) -> dict:
    """The ranked view of a RAW focus graph (`{turn, nodes, edges}`) that
    `Stm.focus_graph` returns — factored out (task 21.1 R9) so a snapshot graph
    from `<session>.pre.json` is clustered by exactly the code that clusters the
    live one."""
    nodes = g.get("nodes", {})
    deg = _graph_degree(g)
    maxdeg = max(deg.values()) if deg else 1
    real = [nd for nd in nodes.values() if not nd.get("frontier")]
    maxfreq = max((nd.get("freq", 0) for nd in real), default=1) or 1
    scored = sorted(
        real, key=lambda nd: _node_score(nd, maxfreq, deg, maxdeg), reverse=True)
    keep = set(n["name"] for n in scored[:top])
    out_nodes = [{
        "name": nd["name"], "kind": nd["kind"],
        "weight": round(_node_score(nd, maxfreq, deg, maxdeg), 3),
        "recency": round(nd.get("recency", 0), 3),
        "count": nd.get("freq", 0), "degree": deg.get(nd["name"], 0),
        "pin": nd.get("pin", 0), "last": nd.get("updated"),
    } for nd in scored[:top]]
    if include_frontier:
        for nd in nodes.values():
            if nd.get("frontier") and nd["name"] in {
                    x for e in g.get("edges", {}) for x in e.split("\x00") if x in keep}:
                out_nodes.append({"name": nd["name"], "kind": nd["kind"],
                                  "weight": 0, "frontier": True})
                keep.add(nd["name"])
    edges = []
    for k, w in g.get("edges", {}).items():
        a, b = k.split("\x00")
        if a in keep and b in keep:
            edges.append({"source": a, "target": b, "weight": round(w, 2)})
    return {"turn": g.get("turn", 0), "nodes": out_nodes, "edges": edges,
            "focus": [n["name"] for n in out_nodes if not n.get("frontier")]}


# ---- R9: the pre-prompt state, race-free --------------------------------------------------

# The match window between the input hook's snapshot `wall` and a parallel
# reader's entry `t0`. INTERIM and UNMEASURED: 19.0 R0 measures the real
# |wall - t0| over >= 50 prompts and commits S = max(2 s, 3 x the largest
# measured skew) here (workflow/deferral_registry.md row "PRE_PROMPT_SKEW_S").
# 10 s is a generous bound chosen before that measurement; GREEN's comment cited
# a "1-3 s observed" skew with no log behind it, so the number is dropped
# (21.1 ch-bsd r1 #m3, 2026-10-19). Residual, stated: a prompt textually
# identical to the previous one and submitted within S of it reads that
# prompt's snapshot.
PRE_PROMPT_SKEW_S = 10.0


def prompt_sha(prompt: str) -> str:
    """sha256 of the prompt. `surrogatepass` (bug-276's class, found in the L178 fold's real
    run, 2026-11-15): a lone surrogate in the hook envelope's prompt made this strict encode
    raise in `pre_prompt_state` once a `<session>.pre.json` existed, so `scan-prompt` exited 1
    whether or not the capture was on."""
    import hashlib
    return hashlib.sha256((prompt or "").encode("utf-8", "surrogatepass")).hexdigest()


class PrePromptState(typing.NamedTuple):
    graph: dict
    topic_cache: dict
    turn: int
    events_n: int
    source: str                         # snapshot | live
    topic_match: "dict[str, str]"


def pre_prompt_state(root: Path, session: str, prompt: str, *, t0: float) -> PrePromptState:
    """THE prompt-time reader of STM state (R9). Reads the LIVE state first (focus graph,
    ring count), THEN `<session>.pre.json`: when the snapshot names this prompt (sha256) and
    its `wall` is within `PRE_PROMPT_SKEW_S` of the reader's process-entry `t0`, the
    snapshot's values (`source=snapshot`), else the live ones (`source=live`). Exact because
    the snapshot is written before the input hook's first change to the ring or the graph."""
    s = Stm(root, session)
    live_graph = s._load_graph()                # bug-268: a wrong shape reads empty, said
    live_n = s.events_n()
    try:
        pre = json.loads(s._pre_path().read_text())
    except (OSError, ValueError):
        pre = None
    if isinstance(pre, dict) and pre.get("prompt_sha") == prompt_sha(prompt):
        try:
            close = abs(float(pre.get("wall")) - float(t0)) <= PRE_PROMPT_SKEW_S
        except (TypeError, ValueError):
            close = False
        if close:
            # bug-268: a wrong-shaped snapshot graph is corrupt like the live one: said
            # once, and the live state is read instead. bug-285 (2026-11-18): a `graph`
            # that is not an object at all (`[]`, `5`) is the same corruption, not a skip.
            g = pre.get("graph")
            problem = (focus_graph_problem(g) if isinstance(g, dict)
                       else f"not an object ({type(g).__name__})")
            if problem:
                _say_corrupt(s._pre_path(), f"its graph: {problem}")
                return PrePromptState(graph=live_graph, topic_cache={},
                                      turn=int(live_graph.get("turn", 0)),
                                      events_n=live_n, source="live", topic_match={})
            return PrePromptState(graph=pre["graph"], topic_cache=pre.get("topic_cache") or {},
                                  turn=int(pre.get("turn") or 0),
                                  events_n=int(pre.get("events_n") or 0), source="snapshot",
                                  topic_match=pre.get("topic_match") or {})
    return PrePromptState(graph=live_graph, topic_cache={}, turn=int(live_graph.get("turn", 0)),
                          events_n=live_n, source="live", topic_match={})


def phase_inputs(pre: PrePromptState, prompt: "str | None") -> dict:
    """R10's raw phase inputs from ONE pre-prompt state: the topic count of the pre-prompt
    graph (`topic_composites` over its focus view) and the prompt-term ∩ composite-member
    overlap (null for a channel with no prompt)."""
    topics = topic_composites(focus_view(pre.graph))
    members: set[str] = set()
    for t in topics:
        members.update(t.get("members") or [])
    overlap = (len(set(_extract_refs(prompt)) & members) if prompt is not None else None)
    return {"stm_events_n": pre.events_n, "focus_topics_n": len(topics),
            "overlap": overlap, "stm_source": pre.source}


# bug-268: the corrupt focus-graph files this process read (path -> what is wrong), and the
# ones it has already said, so a call that reads one file several times says it once.
_CORRUPT_SEEN: "dict[str, str]" = {}
_CORRUPT_SAID: "set[str]" = set()


def _say_corrupt(path: Path, problem: str) -> None:
    """Record a corrupt focus-graph file and say it in ONE stderr line per process."""
    import sys
    key = str(path)
    _CORRUPT_SEEN[key] = f"{Path(path).name}: {problem}"
    if key in _CORRUPT_SAID:
        return
    _CORRUPT_SAID.add(key)
    print(f"rmx: STM focus graph {Path(path).name} is corrupt ({problem}); read as an empty "
          f"graph, the next focus hook rewrites it", file=sys.stderr)


def graph_corruption(root: Path, session: "str | None") -> "str | None":
    """What was wrong with `session`'s focus graph or snapshot graph, if THIS process read one
    of them corrupt and nothing rewrote it since; else None (bug-268, for `stm_error`)."""
    if not session:
        return None
    s = Stm(root, session)
    found = [_CORRUPT_SEEN[k] for k in (str(s._graph_path), str(s._pre_path()))
             if k in _CORRUPT_SEEN]
    return "; ".join(found) or None


def _is_num(v) -> bool:
    """A finite JSON number. `json` reads `Infinity` / `NaN`, and a non-finite `turn` passed
    a plain number check, then raised OverflowError at `int(turn)` (found in the L178 fold)."""
    import math
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(v))


def focus_graph_problem(g) -> "str | None":
    """What makes `g` not a raw focus graph (`{turn, nodes, edges}`), or None when it is one.

    bug-268 (2026-11-15): `Stm._load_graph` caught only unparseable JSON, so a file of valid
    JSON and the wrong shape (`[]`, a node that is an int, a node with no `name`) reached
    `phase_fields` and crashed `rmx scan-prompt` and `rmx memory recall` with a traceback after
    the payload was printed, which the hooks' `2>/dev/null` hid. The checks are exactly what the
    readers consume: `turn` a number; `nodes` an object of objects, each with a string `name`
    and a `kind`, and numeric `freq` / `recency` / `pin` when present; `edges` an object whose
    keys are `a\x00b` and whose values are numbers. Missing `turn` / `nodes` / `edges` keys
    are defaulted by the loader, as before."""
    if not isinstance(g, dict):
        return f"not a JSON object ({type(g).__name__})"
    if "turn" in g and not _is_num(g["turn"]):
        return f"turn is {type(g['turn']).__name__}, not a number"
    nodes = g.get("nodes", {})
    if not isinstance(nodes, dict):
        return f"nodes is {type(nodes).__name__}, not an object"
    for key, nd in nodes.items():
        if not isinstance(nd, dict):
            return f"node {key!r} is {type(nd).__name__}, not an object"
        if not isinstance(nd.get("name"), str):
            return f"node {key!r} has no string name"
        if "kind" not in nd:
            return f"node {key!r} has no kind"
        for f in ("freq", "recency", "pin"):
            if f in nd and not _is_num(nd[f]):
                return f"node {key!r} {f} is {type(nd[f]).__name__}, not a number"
    edges = g.get("edges", {})
    if not isinstance(edges, dict):
        return f"edges is {type(edges).__name__}, not an object"
    for key, w in edges.items():
        if key.count("\x00") != 1:
            return f"edge key {key!r} does not join two names"
        if not _is_num(w):
            return f"edge {key!r} weight is {type(w).__name__}, not a number"
    return None


def phase_fields_checked(root: Path, session: "str | None", prompt: "str | None", *,
                         t0: float, prompt_time: bool) -> "tuple[dict, str | None]":
    """`phase_fields` plus the call's `stm_error` (bug-268): when this process read the
    session's focus graph (or its snapshot graph) corrupt, the phase fields are null (an empty
    graph read in its place is not this session's phase; never a guess) and the second value
    says what was wrong, for the capture record and its count on the `capture:` line. The
    corruption itself was already said on stderr, once, by the loader."""
    phase = phase_fields(root, session, prompt, t0=t0, prompt_time=prompt_time)
    err = graph_corruption(root, session)
    if err:
        return {"turn": None, "stm_session": None, "stm_source": None, "stm_events_n": None,
                "focus_topics_n": None, "overlap": None}, err
    return phase, None


def phase_fields(root: Path, session: "str | None", prompt: "str | None", *, t0: float,
                 prompt_time: bool) -> dict:
    """R10's phase fields of one event set, from ONE state read. Prompt-time channels
    (`prompt_recall`, `scan_prompt`): `pre_prompt_state` — `turn` is the 0-based ordinal of
    this prompt among the session's recorded prompts. `session_start` / `precompact` have
    no prompt: the live state (`stm_source=live`, `overlap: null`) and `turn` = the live
    graph's `turn - 1`. No session: every field null (never another session's ring). A focus
    graph of the wrong shape reads empty (bug-268); `phase_fields_checked` is the hook
    callers' form, which nulls the fields and returns the corruption."""
    empty = {"turn": None, "stm_session": None, "stm_source": None, "stm_events_n": None,
             "focus_topics_n": None, "overlap": None}
    if not session:
        return empty
    if prompt_time:
        pre = pre_prompt_state(root, session, prompt or "", t0=t0)
        return {"turn": pre.turn, "stm_session": session, **phase_inputs(pre, prompt or "")}
    s = Stm(root, session)
    g = s._load_graph()
    live = PrePromptState(graph=g, topic_cache={}, turn=int(g.get("turn", 0)),
                          events_n=s.events_n(), source="live", topic_match={})
    return {"turn": live_turn(root, session), "stm_session": session,
            **phase_inputs(live, None)}


def live_turn(root: Path, session: "str | None") -> "int | None":
    """The `turn` of a non-prompt-time event (R9): the live graph's `turn - 1`, the ordinal
    of the prompt being answered; null with no session or no ring."""
    if not session:
        return None
    s = Stm(root, session)
    if not s._path.exists() and not s._graph_path.exists():
        return None
    return int(s._load_graph().get("turn", 0)) - 1


# ---- D9: ONE hook-envelope reader -----------------------------------------------------------

# scan-prompt's four prompt keys, the ONE tuple (round-9 #s9-4).
HOOK_PROMPT_KEYS = ("prompt", "user_prompt", "text", "message")

AGENT_MESSAGE_PREFIX = "<agent-message "
# bsd-0904 S1 (L426, 2026-12-01): the harness's wrappers for a prompt that is not the user's.
# In 7 days of the dev store's query.log `<task-notification>` drew 330 scans and
# `<cross-session-message` 33, against 56 agent messages, while only the first was skipped.
NOT_USER_PROMPT_PREFIXES = (AGENT_MESSAGE_PREFIX, "<task-notification>",
                            "<cross-session-message ")


def is_agent_message(prompt: str) -> bool:
    """True for a prompt that is a harness delivery, not the user's (bug-475, 2026-12-01).

    Claude Code delivers a subagent's report to the lead as a UserPromptSubmit whose prompt
    starts `<agent-message from="...">`; scan-prompt and memory recall searched it and injected
    context for the symbols in the agent's text on every report. A background task's
    `<task-notification>` and a `<cross-session-message from="...">` arrive the same way and
    are skipped the same way (bsd-0904 S1, L426): `NOT_USER_PROMPT_PREFIXES`. The ONE
    predicate, read where the hook's prompt is resolved (`cli._resolve_query_env`) so every
    verb that reads the prompt from the envelope, the mod's `prompt.submit` included, inherits
    it."""
    return prompt.lstrip().startswith(NOT_USER_PROMPT_PREFIXES)


class HookEnvelope(typing.NamedTuple):
    envelope: "dict | None"
    prose: "str | None"

    @property
    def prompt(self) -> str:
        """`prose` when set, else the first `HOOK_PROMPT_KEYS` value that is a string, else
        ''. (Behaviour change, recorded: `_resolve_query` read `prompt` only, and
        `scan.read_stdin_prompt` returned the raw JSON for an object with none of the keys.)"""
        if self.prose is not None:
            return self.prose
        for k in HOOK_PROMPT_KEYS:
            v = (self.envelope or {}).get(k)
            if isinstance(v, str):
                return v.strip()
        return ""

    @property
    def is_agent_message(self) -> bool:
        """bug-475: the prompt is a subagent's report (`is_agent_message`)."""
        return is_agent_message(self.prompt)


def read_hook_envelope(raw: str, *, root: Path, hook: str, require_session: bool,
                       prose_ok: bool) -> HookEnvelope:
    """Parse a Claude Code hook's stdin envelope — the ONE parser (D9, round-8 #nm-4; the
    user's converge rule: `focus hook`, `_resolve_query` and `scan.read_stdin_prompt` each
    had their own, each with its own silent fallback). Callers now: `cli.focus_hook` and
    `cli._resolve_query` (scan-prompt and memory recall); `scan.read_stdin_prompt` had no
    caller and was deleted (21.1 ch-bsd r1 #m1, 2026-10-19).

    `prose_ok=True` (scan-prompt; `_resolve_query` without `--stdin-json`): input that is
    not a JSON object is PROSE — `HookEnvelope(None, raw.strip())`, nothing recorded (`fix
    the {braces` is a prompt, not an error). `prose_ok=False` (the STM hooks,
    `--stdin-json`): it prints one stderr line, records `envelope-unreadable` and returns
    `HookEnvelope(None, None)`. `require_session=True` with a falsy `session_id` prints one
    line, records `envelope-no-session` and returns `HookEnvelope(None, None)`. Rows are
    scoped to `root` and the owner `owner_lookup()` finds (D8): the generated focus entries
    end `2>/dev/null || true`, so the row, not the stderr line, is the durable channel."""
    import sys
    text = raw or ""
    try:
        d = json.loads(text) if text.strip() else None
    except ValueError:
        d = None
    if not isinstance(d, dict):
        if prose_ok:
            return HookEnvelope(None, text.strip())
        print(f"rmx {hook}: hook envelope unreadable (not a JSON object, "
              f"{len(text)} bytes)", file=sys.stderr)
        owner, _ = owner_lookup()
        if not record_pointer_error("envelope-unreadable", root=root, owner=owner, hook=hook,
                                    bytes=len(text)):
            say_unrecorded("envelope-unreadable", who=f"rmx {hook}")
        return HookEnvelope(None, None)
    if require_session and not d.get("session_id"):
        print(f"rmx {hook}: hook envelope carries no session_id", file=sys.stderr)
        owner, _ = owner_lookup()
        if not record_pointer_error("envelope-no-session", root=root, owner=owner, hook=hook):
            say_unrecorded("envelope-no-session", who=f"rmx {hook}")
        return HookEnvelope(None, None)
    return HookEnvelope(d, None)


def cluster_focus(graph: dict, *, min_size: int = 2) -> list[list[str]]:
    """Partition a `focus_graph()` snapshot into topic clusters by label
    propagation over the co-occurrence edges. Each cluster is a thread of work
    (symbols that co-occurred). Returns node-name lists, largest first.

    Deterministic: node iteration follows the graph's score order and labels
    break ties by lowest id, so the same graph always yields the same topics
    (no Math.random / dict-order dependence)."""
    import collections
    nodes = [n["name"] for n in graph.get("nodes", [])]
    adj: dict[str, dict[str, float]] = {n: {} for n in nodes}
    for e in graph.get("edges", []):
        a, b, w = e.get("source"), e.get("target"), e.get("weight", 1.0)
        if a in adj and b in adj:
            adj[a][b] = adj[a].get(b, 0.0) + w
            adj[b][a] = adj[b].get(a, 0.0) + w
    label = {n: i for i, n in enumerate(nodes)}
    for _ in range(30):
        changed = False
        for n in nodes:  # graph order = score order → deterministic
            if not adj[n]:
                continue
            tally: dict[int, float] = collections.defaultdict(float)
            for m, w in adj[n].items():
                tally[label[m]] += w
            best = max(tally.items(), key=lambda kv: (kv[1], -kv[0]))[0]
            if label[n] != best:
                label[n] = best
                changed = True
        if not changed:
            break
    clusters: dict[int, list[str]] = collections.defaultdict(list)
    for n in nodes:
        clusters[label[n]].append(n)
    return sorted((c for c in clusters.values() if len(c) >= min_size),
                  key=len, reverse=True)


def topic_composites(graph: dict, *, k: int = 3, min_size: int = 2) -> list[dict]:
    """Top-`k` topic clusters of a `focus_graph()` snapshot, each rendered as an
    induced subgraph: the cluster's nodes plus every co-occurrence edge whose
    endpoints are BOTH in the cluster. Largest cluster first; members sorted by
    focus weight (strongest head first). Deterministic — inherits
    `cluster_focus`'s label-propagation determinism.

    This is the aggregation surface for "the current topic": the focus graph
    already fuses every prompt+result (their extracted refs) into a scored,
    decayed co-occurrence graph; this splits it into the k dominant threads and
    hands back each thread's self-contained subgraph for rendering/expansion."""
    nmap = {n["name"]: n for n in graph.get("nodes", [])}
    out: list[dict] = []
    for members in cluster_focus(graph, min_size=min_size)[:k]:
        keep = set(members)
        nodes = sorted(
            (nmap[n] for n in members if n in nmap),
            key=lambda nd: nd.get("weight", 0.0), reverse=True)
        if not nodes:
            continue
        edges = [e for e in graph.get("edges", [])
                 if e.get("source") in keep and e.get("target") in keep]
        out.append({"members": [nd["name"] for nd in nodes],
                    "nodes": nodes, "edges": edges})
    return out


def _neighbors(g: dict, name: str) -> list[str]:
    out = []
    for k in g["edges"]:
        a, b = k.split("\x00")
        if a == name:
            out.append(b)
        elif b == name:
            out.append(a)
    return out


def _drop_node(g: dict, name: str) -> None:
    g["nodes"].pop(name, None)
    for k in [k for k in g["edges"] if name in k.split("\x00")]:
        del g["edges"][k]


def _ref_kind(ref: str) -> str:
    if "/" in ref or re.search(r"\.[A-Za-z]{1,5}$", ref):
        return "code" if re.search(r"\.(py|js|ts|go|rs|java|c|cpp|h)$", ref) else "doc"
    return "concept"


def _extract_refs(text: str) -> list[str]:
    refs: list[str] = []
    for m in _PATH_RE.findall(text):
        if "/" in m or "." in m:
            refs.append(m)
    for m in _IDENT_RE.findall(text):
        if m.lower() not in _STOP and not m.isdigit():
            refs.append(m)
    seen: dict[str, None] = {}
    for r in refs:
        seen.setdefault(r, None)
    return list(seen)[:12]
