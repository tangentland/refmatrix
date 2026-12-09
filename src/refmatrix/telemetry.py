"""
Query telemetry. JSONL append-only log at `.refmatrix/query.log`.

One record per query, fields:
    ts            ISO-8601 timestamp
    kind          'dsl' | 'pql' | 'neighbors' | 'co-occur' | 'top' | 'context' | 'scan'
    body          query string or anchor symbol
    source        the SURFACE that answered ('scan-prompt', 'grep-replica', ...)
    invocation    WHO asked: 'hook' | 'interactive' | 'mcp' | 'internal' | 'unknown'
                  (absent on rows written before 2026-09-15; readers default it)
    cardinality   integer for bitmap results, null otherwise
    latency_ms    elapsed milliseconds
    outcome       'ok' | 'empty' | 'consumer-closed' | 'error' — WHICH of the
                  four things happened (absent before 2026-09-20; readers
                  classify those rows from `error`/`exit_code`)
    answered_by   grep rows only: WHAT produced the answer — see ANSWERED_BY.
                  Absent before 2026-10-05 and NOT recoverable for those rows
                  (the paths that decide eligibility were never logged), so
                  readers report them as 'unknown' and never as 'floor'
    learn         grep rows only: the EFFECTIVE learning state of the call, so
                  a replayed log says which arm wrote the row
    error         "ExcType: msg" if the query FAILED, else null. A no-match
                  exit and a closed consumer are conventions, not failures,
                  and live in `outcome` (bug-052)

Disable by setting `REFMATRIX_NO_TELEMETRY=1` in the env. That gates the log
WRITES only: `cli_entry` installs the `CountingStream` stdout proxy regardless
(plan-9 r5 #m-11, recorded 2026-10-19 in task 21.1's close-out).

Use the `log_query` context manager:

    with log_query(store, kind="dsl", body=expr, source="query") as t:
        result = qe.run(expr)
        t.cardinality = len(result)
"""
from __future__ import annotations

import functools
import hashlib
import io
import json
import os
import re
import sys
import time
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path
import typing
from typing import Any

from refmatrix.store import Store


LOG_NAME = "query.log"
CLI_LOG_NAME = "cli.log"

# Recognized invocation "forms" — how an `rmx` call entered the system.
# `hook`        — fired by a Claude Code / git hook (set RMX_INVOCATION_SOURCE=hook)
# `interactive` — a human typed it at a tty
# `mcp`         — issued through the hub MCP server
# `internal`    — daemon/subprocess fan-out, eval harnesses
# `agent`       — run under Claude Code (`CLAUDECODE` set) with no explicit
#                 source: an agent's Bash call. Task 21.1 R2 (2026-10-14): the
#                 exploration found `invocation` = `unknown` on all 1,119 agent
#                 greps of its window, because an agent's Bash call has no tty
#                 and no hint, so agent adoption could not be counted at all.
# `unknown`     — pre-source-field logs, or no tty + no hint
INVOCATION_SOURCES = ("hook", "interactive", "mcp", "internal", "agent", "unknown", "mod")


# What actually happened on a logged call. `error` is reserved for the LAST
# one; the first three are conventions, not failures (bug-052).
#
# `grep-replica` showed 278 "errors" in query.log. 256 were `SystemExit: 1` —
# grep's no-match exit, which `rmx grep` honours on purpose — and 22 were
# `BrokenPipeError`, a downstream `| head` closing the pipe. Real failures were
# about six. cli.log carried the same distortion from the other side:
# `error_rate` counted every nonzero exit. The reader who found bug-049 had to
# dismiss 272 rows by hand before the signal was visible.
OUTCOMES = ("ok", "empty", "consumer-closed", "error")

# THE outcome vocabulary of a `query.log` row (task 21.1 R4, round-9 #m9-5):
# the four bug-052 values plus `skipped_budget` — a call whose budget expired
# before an answer (the per-prompt recall hook degrades to `[]` and exit 0
# under load; since bug-116 the daemon drops the queued read too). Without it a
# skipped prompt read as "recall ran and delivered 0".
CALL_OUTCOMES = ("ok", "empty", "consumer-closed", "error", "skipped_budget")

# Per-kind outcome vocabularies (round-10 #m10-4). Empty here on purpose: every
# kind validates against CALL_OUTCOMES until a kind needs its own (21.3 R3 adds
# `nudge`). `log_query` validates the final outcome against
# `OUTCOMES_BY_KIND.get(kind, CALL_OUTCOMES)` at WRITE time.
OUTCOMES_BY_KIND: "dict[str, tuple[str, ...]]" = {}


# WHAT answered a grep. Five-valued, and the reason it is not a boolean is the
# whole shape of the instrument: `cli._index_may_answer(paths)` is `not paths`,
# so a drop-in read that NAMES files can never be served from the learned index
# (bug-058 — a learned index answered with 1000 rows covering ~100 of a file's
# 500 matching lines). `index|floor` alone would therefore score every CORRECT
# drop-in read as a learning miss, and the loop would look dead exactly where
# the tool floor is the right answer.
#
#   index   the learned index answered
#   floor   the index was ELIGIBLE, had nothing, and rg/grep answered. The only
#           bucket whose rate the learning loop can move, and the denominator
#           any claim about learning has to use
#   dropin  paths were named; the index was never eligible. Not a miss
#   stdin   a grep reading a pipe: a filter, byte-exact, consults nothing
#   none    eligible, empty, --no-fallback — nothing answered
ANSWERED_BY = ("index", "floor", "dropin", "stdin", "none")

# A grep row whose producer never set the field. Written LOUDLY rather than
# omitted: an omitted field is indistinguishable from a pre-2026-10-05 row, so
# a future render path that forgets to label itself would read as history
# instead of as the hole it is.
ANSWERED_BY_UNSET = "unset"


def _budget_exception_types() -> tuple:
    """The exception types a BUDGETED call classifies as `skipped_budget`:
    `VerbBusyError` (every source of it reaches the recall hook's degrade path:
    `_left`'s deadline, the replica leg, `require_daemon`'s busy daemon) and the
    two timeouts. Imported lazily: verbs imports telemetry."""
    import socket
    from refmatrix.verbs import VerbBusyError
    return (VerbBusyError, TimeoutError, socket.timeout)


def _error_text(exc_type, exc_val) -> str:
    return f"{getattr(exc_type, '__name__', exc_type)}: {exc_val}"


def classify_outcome(exc_type, exc_val, *, budgeted: bool = False
                     ) -> "tuple[str, str | None]":
    """Map how a logged call ended onto (outcome, error).

    `error` is non-None only for the `error` outcome, so a reader counting
    `error` rows counts failures and nothing else. The other two exits keep
    their evidence in `outcome` — they are not dropped, they are named.

    `budgeted=True` is the recall hook's degrade path (task 21.1 R4, rounds
    9-12): its handlers catch `(VerbBusyError, VerbAbsentError)` around the
    verb legs and `(VerbBusyError, TimeoutError, socket.timeout, OSError,
    json.JSONDecodeError)` around the raw dials, so "it degraded" is not "its
    budget ran out" — a refused or reset connection degrades too. Classified
    by TYPE: a busy daemon or a timeout is `skipped_budget`; any other
    `OSError` (tested BEFORE the BrokenPipeError mapping, so a daemon-socket
    broken pipe is an `error`, never `consumer-closed`) and anything else is
    `error`.

    Since plan-3's one transport classifier (`verbs.classify_transport_error`,
    task 3.5/3.6, released with this in 0.80.1; bug-137 found this docstring
    still describing the old wrap-all-as-busy `_call`), the verb types are:
    - a timeout, or a reset / broken pipe / empty reply mid-request →
      `VerbBusyError` → `skipped_budget` when budgeted, `error` otherwise;
    - a missing or refused socket → `VerbAbsentError` (daemon not running):
      the recall leg reads the in-process store instead of degrading, so it
      normally never reaches here; where it does, it is `error` (an absent
      daemon is a failure, not a spent budget);
    - a socket path too long for AF_UNIX → a plain `VerbError` → `error`
      (the recall raises it as a ClickException; the hook does not degrade).
    The verb (MCP) route classifies unbudgeted by design, so every `VerbError`
    there is `error`: an MCP call carries no hook budget (round-11 #m11-6)."""
    if exc_type is None:
        return ("ok", None)
    if budgeted and isinstance(exc_type, type):
        # Timeouts first: TimeoutError and socket.timeout ARE OSErrors, so the
        # generic OSError test below would swallow them (round-12 #m12-2).
        if issubclass(exc_type, _budget_exception_types()):
            return ("skipped_budget", None)
        if issubclass(exc_type, OSError):
            return ("error", _error_text(exc_type, exc_val))
    if isinstance(exc_type, type) and issubclass(exc_type, SystemExit):
        code = getattr(exc_val, "code", None)
        if code is None or code == 0:
            return ("ok", None)
        if code == 1:
            # The command's own "nothing to report" exit: grep's no-match
            # contract, which `_grep_rg_fallback` raises deliberately after
            # printing the stderr note. `cardinality: 0` carries the detail.
            return ("empty", None)
        return ("error", f"SystemExit: {code}")
    if isinstance(exc_type, type) and issubclass(exc_type, BrokenPipeError):
        # `rmx grep ... | head -5`: head exits, the pipe closes, we raise. We
        # did the work; the reader stopped reading.
        return ("consumer-closed", None)
    return ("error", _error_text(exc_type, exc_val))


def _outcome_of(row: dict) -> str:
    """The outcome of a row, classified on READ for the rows written before
    the field existed. Rewriting the logs is not on the table — re-reading
    them by the same rules is what makes the historical rate honest."""
    known = row.get("outcome")
    if known in CALL_OUTCOMES:
        return known
    err = row.get("error")
    if err:
        head = str(err).split(":", 1)[0].strip()
        if head == "SystemExit":
            tail = str(err).split(":", 1)[1].strip() if ":" in str(err) else ""
            if tail in ("0", "None", ""):
                return "ok"
            return "empty" if tail == "1" else "error"
        if head == "BrokenPipeError":
            return "consumer-closed"
        return "error"
    code = row.get("exit_code")
    if isinstance(code, int) and code != 0:
        # A cli.log row with no exception recorded: exit 1 is the empty
        # convention, anything higher is a real failure.
        return "empty" if code == 1 else "error"
    return "ok"


def _disabled() -> bool:
    return os.environ.get("REFMATRIX_NO_TELEMETRY") in ("1", "true", "yes")


def invocation_source() -> str:
    """Classify *how* this `rmx` call was invoked — the telemetry "form" axis.

    Precedence (task 21.1 R2, decision-log #m-2), first match wins:
      1. explicit `RMX_INVOCATION_SOURCE` (hooks: `hook`; MCP: `mcp`;
         harnesses: `internal`);
      2. `CLAUDECODE` set → `agent` (an agent's Bash call has no tty and no
         hint; before 2026-10-14 every one of them logged `unknown`);
      3. stdin is a tty → `interactive`;
      4. otherwise `unknown`.
    Stated consequences: a `!`-typed human command inside Claude Code logs
    `agent`, and a bare grep the grep-rewrite-guard rewrote to `rmx grep` logs
    `agent` although the agent never chose rmx — adoption reads separate
    chosen calls by `source`, never by `invocation` alone. Always returns a
    member of INVOCATION_SOURCES.

    Task 24.2a R1: a verb call under a caller context (`verbs.CALLER`, set by the host for the
    mod's calls) answers the caller's `invocation` ahead of every rung above: the host process
    has no hook environment of its own, and the env var names the process, not the call."""
    from refmatrix.caller import CALLER
    c = CALLER.get()
    if c is not None and c.invocation:
        inv = c.invocation.strip().lower()
        return inv if inv in INVOCATION_SOURCES else "unknown"
    src = os.environ.get("RMX_INVOCATION_SOURCE")
    if src:
        src = src.strip().lower()
        return src if src in INVOCATION_SOURCES else "unknown"
    if os.environ.get("CLAUDECODE"):
        return "agent"
    try:
        if sys.stdin is not None and sys.stdin.isatty():
            return "interactive"
    except (ValueError, OSError):
        pass
    return "unknown"


class CountingStream(io.TextIOBase):
    """A transparent `sys.stdout` proxy that counts the BYTES written through it.

    This exists to answer a question the project could not previously ask: what
    does rmx charge the model's context window? Three hooks fire on every prompt
    and each writes its output straight into that window, and until 2026-09-15
    the telemetry recorded only how LONG they took.

    Counting happens here, once, wrapped around stdout in `cli_entry` — never at
    the individual renderers. It covers every command uniformly, and there is one
    copy of the logic instead of one per render site, which is the shape of bug
    `feedback_reuse_shared_stoplist` records (one junk-token defect, four call
    sites, because each grew its own copy).

    WHAT THIS IS AND IS NOT. `out_bytes` is **the bytes this process wrote to
    stdout** — measured, byte-exact, verified across eight renderers. It is NOT
    "what the hook injected", which an earlier version of this docstring claimed
    and which is false in both directions (ch-bsd r1 #s-11):

      * OVER-counts. Four installed hooks redirect stdout to `/dev/null`
        (`sync --flush-queue` x3, `primer --out`). A hook-env `rmx stats
        >/dev/null` logs its full 1,536 B and nothing was injected.
      * UNDER-counts. `grep-tool-teach.sh`, `enforce-test-to-file.sh`,
        `enforce-rmx-grep.sh`, `grep-rewrite-guard.sh` and
        `compile_guardrails.py` inject their own stdout and never reach
        `cli.log` at all — they are not `rmx` invocations.

    Treat the hook budget as a bound on what rmx COMMANDS emitted, not as the
    context window's actual intake.

    TRANSPARENCY IS LOAD-BEARING. `rich.Console` branches on `isatty()` to pick
    colour and width, so a proxy that misreported ttyness would change the very
    bytes it exists to measure. `encoding`, `flush()` and `fileno()` pass
    through for the same reason. (Verified 2026-09-15 that rich resolves
    `sys.stdout` lazily at write time, so a Console created at import — as
    `cli.console` is — picks up a wrapper installed afterwards.)
    """

    def __init__(self, inner):
        self._inner = inner
        self._out_bytes = 0

    @property
    def out_bytes(self) -> int:
        return self._out_bytes

    def write(self, s):
        # BYTES, not characters: a UTF-8 prompt would otherwise under-count.
        try:
            self._out_bytes += len(s.encode("utf-8", "replace"))
        except Exception:
            pass                      # never let accounting break the write
        return self._inner.write(s)

    def flush(self):
        return self._inner.flush()

    def close(self):
        """Close the PROXY only; never flush or close the stream it wraps.

        The proxy does not own `sys.__stdout__`. `cli_entry` restores `sys.stdout` in its
        `finally`, the last reference drops, and `io.IOBase`'s finalizer called `close()`,
        whose default `flush()`es the inner stream: on a consumer that had closed the pipe
        (`rmx ... | head`) that printed a SECOND "Exception ignored ... BrokenPipeError"
        traceback naming `telemetry.py`, on top of the interpreter's own one for stdout
        (plan-9 ch-bsd r5 #m-11, reproduced 2026-10-01; fixed in 21.1's close-out,
        2026-10-19). Nothing is swallowed: the closed consumer is already the row's
        `consumer-closed` outcome, and the interpreter still reports its own stdout once."""
        self._proxy_closed = True

    @property
    def closed(self):
        return getattr(self, "_proxy_closed", False)

    def isatty(self):
        try:
            return self._inner.isatty()
        except Exception:
            return False

    def fileno(self):
        return self._inner.fileno()

    def writable(self):
        return True

    @property
    def encoding(self):
        return getattr(self._inner, "encoding", "utf-8")

    @property
    def errors(self):
        return getattr(self._inner, "errors", None)

    def __getattr__(self, item):
        # Anything not modelled above (buffer, line_buffering, ...) belongs to
        # the wrapped stream. A missing attribute here would be a behaviour
        # change dressed as telemetry.
        return getattr(self._inner, item)


def log_cli_invocation(
    root: Path,
    *,
    argv: list[str],
    cwd: "str | None",
    exit_code: int,
    latency_ms: int,
    error: str | None,
    pid: int,
    out_bytes: "int | None" = None,
    outcome: "str | None" = None,
    cwd_error: "str | None" = None,
) -> None:
    """Append one JSONL record for an `rmx` CLI invocation to .refmatrix/cli.log.

    `out_bytes` is what this invocation wrote to stdout. NOT necessarily what a
    hook injected — a redirected hook over-counts and a non-rmx hook is absent
    entirely; see `CountingStream` (ch-bsd r1 #s-11). Optional, because callers
    that did not wrap stdout have nothing to report, and a row without it is
    UNKNOWN rather than free (readers must not average it in as a zero).

    Best-effort: silently skips if .refmatrix/ doesn't exist (e.g. `rmx init`
    invoked outside any project) or if write fails.
    """
    if _disabled():
        return
    if not root.is_dir():
        return
    record: dict[str, Any] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "argv": argv,
        "cwd": cwd,
        "exit_code": exit_code,
        "latency_ms": latency_ms,
        # WHICH of the four things happened (bug-052). Omitted by a caller
        # that does not know, and then classified on read from `exit_code`.
        "outcome": outcome,
        "error": error,
        "pid": pid,
        "source": invocation_source(),
        "out_bytes": out_bytes,
        # Deliberately an ESTIMATE and named as one. The decision this drives is
        # "is a hook spending 400 bytes or 40 KB", where a 20% error changes
        # nothing; pulling in a tokenizer to make a ratio look precise is the
        # expensive kind of false rigor. A field named `_est` cannot be quoted
        # as exact by accident.
        "out_tokens_est": (out_bytes // 4) if out_bytes is not None else None,
    }
    if cwd_error is not None:
        # The process's working directory was gone (bug-212, 2026-11-11): `cwd` is null and
        # this says why, so a reader sees an unknown cwd rather than a row that vanished.
        record["cwd_error"] = cwd_error
    _append_cli_row(root, record)


def _append_cli_row(root: Path, record: dict) -> None:
    """THE cli.log append: the shell rows (`log_cli_invocation`) and the verb host's `mod`
    rows (`log_mod_verb`, task 24.2 R9) are one table written one way. Task 33.2 D1: under the
    ledger's lock (`retention.append`), the row's bytes as before (`json.dumps(record)`); the
    store's daemon closes a full segment. The failure policy is unchanged (6b's G6)."""
    from refmatrix import retention
    try:
        retention.append(root / CLI_LOG_NAME, json.dumps(record) + "\n")
    except OSError:
        pass


def log_mod_verb(root: Path, *, verb: str, session: "str | None", hook_event: "str | None",
                 prompt_id: "str | None", agent_id: "str | None", t_start_ms: int,
                 t_end_ms: int, queue_ms: int, wall_ms: int, status: int,
                 mod_version: "str | None", mod_provenance: "str | None",
                 hook_events: "frozenset[str]") -> None:
    """One `cli.log` row per verb-host request (task 24.2 R9): `invocation: "mod"`, `cmd: "verb
    <name>"`, the caller's session, hook event, prompt and agent ids, the timings, the HTTP
    status and 24.7 d8's two mod headers. No argv and no args body: the row says what was
    called and how it went, never what it was asked. A `hook_event` outside the Claude Code
    events is `other`, its raw value beside it in `hook_event_raw`."""
    if _disabled() or not root.is_dir():
        return
    record: dict[str, Any] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "invocation": "mod",
        "source": "mod",
        "cmd": f"verb {verb}",
        "session": session,
        "hook_event": None,
        "prompt_id": prompt_id,
        "agent_id": agent_id,
        "t_start_ms": int(t_start_ms),
        "t_end_ms": int(t_end_ms),
        "queue_ms": int(queue_ms),
        "wall_ms": int(wall_ms),
        "latency_ms": int(wall_ms),
        "status": int(status),
        "outcome": "ok" if 200 <= int(status) < 300 else "error",
        "mod_version": mod_version,
        "mod_provenance": mod_provenance,
        "pid": os.getpid(),
    }
    if hook_event is not None:
        if hook_event in hook_events:
            record["hook_event"] = hook_event
        else:
            record["hook_event"] = "other"
            record["hook_event_raw"] = str(hook_event)
    _append_cli_row(root, record)


def log_wait_count(root: Path, *, verb: str, session: "str | None", count: int,
                   first_ts: str, last_ts: str) -> None:
    """Task 33.2 D9 (bug-609): ONE `cli.log` row for `count` empty `rmx_bus_wait` waits of a
    session, `{cmd, outcome: "empty", count, first_ts, last_ts, session}` beside the mod rows'
    `ts`, `invocation`, `source` and `status`. Every reader that counts calls counts it as
    `count` (`retention.row_count`)."""
    if _disabled() or not root.is_dir():
        return
    _append_cli_row(root, {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "invocation": "mod", "source": "mod",
        "cmd": f"verb {verb}", "session": session, "status": 200, "outcome": "empty",
        "count": int(count), "first_ts": first_ts, "last_ts": last_ts, "pid": os.getpid()})


def log_cli_intent(
    root: Path,
    *,
    op: str,
    argv: list[str],
    pid: int,
) -> None:
    """Persist the intent of an `rmx memory` invocation to cli.log BEFORE
    the command body runs. Pairs with the end-of-run record written by
    cli_entry's finally block. If the daemon crashes or the process is
    killed mid-op (the failure mode that motivated this — DuckDB SIGABRT
    under memory upsert), the start record survives and lets a recovery
    pass reconstruct what was intended.

    Schema: {"ts", "phase": "start", "op", "argv", "pid"}. The end-phase
    record from log_cli_invocation has no `phase` key, so a reader can
    pair (start, end) by pid + closest ts."""
    if _disabled():
        return
    if not root.is_dir():
        return
    record: dict[str, Any] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "phase": "start",
        "op": op,
        "argv": argv,
        "pid": pid,
        "source": invocation_source(),
    }
    from refmatrix import retention
    try:
        retention.append(root / CLI_LOG_NAME, json.dumps(record) + "\n")
    except OSError:
        pass


class _Unresolved:
    def __repr__(self) -> str:
        return "SESSION_UNRESOLVED"


# Sentinel: "resolve the row's session at __exit__". Distinct from None, which
# is a RESOLVED answer ("nothing resolves") the row must carry as null.
SESSION_UNRESOLVED = _Unresolved()


def resolve_event_session(root: "Path | None", envelope: "dict | None" = None, *,
                          session: "str | None" = None) -> "str | None":
    """The session a telemetry row or recall event carries: R9's ONE resolver
    with `purpose="event"` (null when nothing resolves — never the newest
    ring). Telemetry never fails the command it describes, so a resolver that
    raises is said on stderr and the row carries null.

    A miss is recorded exactly as for every other purpose and invocation (R9):
    the resolver itself decides, and a plain terminal (no owner, no
    `$CLAUDE_PID`) records nothing anyway. GREEN gated the record on the
    invocation class, which only ever changed the `$CLAUDE_PID`-set,
    no-hint shape one test ran in (21.1 ch-bsd r1 #b2, rev round 13,
    2026-10-19)."""
    if root is None:
        return None
    try:
        from refmatrix import verbs
        return verbs.resolve_session_source(
            Path(root), session, envelope=envelope, purpose="event").session
    except Exception as e:  # noqa: BLE001 — telemetry must not fail the command
        print(f"rmx: telemetry session not resolved: {type(e).__name__}: {e}",
              file=sys.stderr)
        return None


class log_query:
    """Context manager that times its body and appends a JSONL telemetry record."""

    def __init__(
        self,
        store: "Store | None",
        *,
        kind: str,
        body: str,
        source: str = "cli",
        root: "Path | None" = None,
        session: "str | None | object" = SESSION_UNRESOLVED,
        query_id: "str | None" = None,
        budget_s: "float | None" = None,
    ):
        self.store = store
        self.kind = kind
        self.body = body
        self.source = source
        # Task 21.1 R4 (2026-10-14): a row carried no session, no query id and
        # no cwd, so no per-session count could be computed and no recall event
        # could be joined to its query. `session=SESSION_UNRESOLVED` (the
        # default) resolves it at __exit__ through R9's ONE resolver with
        # `purpose="event"`; a caller that already resolved it for the same
        # call (the recall and scan emitters, whose events share the row's
        # session) passes it, so one call records at most one resolver miss.
        self.session = session
        # Minted ONCE per call; the recall events of the call carry the same id.
        self.query_id = query_id or uuid.uuid4().hex
        self.budget_s = budget_s
        # A path that ends the call without an exception (the recall hook's
        # degrade path returns `[]` and exit 0) sets these; __exit__ then uses
        # them in place of its own classification (R4).
        self.outcome: "str | None" = None
        self.error: "str | None" = None
        # Kind-specific fields the caller wants on the row (recall flags, the
        # used-lookup counters), merged last.
        self.extra: dict = {}
        # Telemetry needs a DIRECTORY, not a database. `root` lets the paths
        # that legitimately hold no Store still be recorded: the stdin filter
        # (which returns before any store resolution, by design — a filter must
        # not pay for an attach) and the daemon-RPC-served grep, whose rows were
        # dropped entirely by the `store is None` guard below. That silent drop
        # is why the 1,536 grep rows in this project's log are a partial census
        # of greps rather than all of them.
        # A CALLABLE is allowed and is what the stdin filter passes: resolving
        # the store root costs a cwd walk (and, under ~/.claude/projects, a
        # `discovery.discover_roots()`), and a grep reading a pipe must not pay
        # that before answering. Resolved at __exit__, after the bytes are out.
        self.root = root if (root is None or callable(root)) else Path(root)
        self.cardinality: int | None = None
        # grep only; see ANSWERED_BY. Set by whichever branch produces the
        # answer, and left None by every other kind of query.
        self.answered_by: str | None = None
        self.learn: bool | None = None
        self.t0: float = 0.0
        # bug-475: a call that was never a query (a subagent's report arriving as a prompt)
        # writes no row: a row for it would count a search nobody asked for.
        self.suppress: bool = False

    def _log_dir(self) -> "Path | None":
        if self.store is not None:
            return self.store.root
        if callable(self.root):
            try:
                r = self.root()
            except Exception:
                return None      # telemetry never fails the command it describes
            return Path(r) if r is not None else None
        return self.root

    def __enter__(self) -> "log_query":
        self.t0 = time.monotonic()
        return self

    def __exit__(self, exc_type, exc_val, _exc_tb) -> None:
        if _disabled() or self.suppress:
            return
        log_dir = self._log_dir()
        if log_dir is None:
            # No store AND no root: nowhere to append the record. Callers on
            # the RPC-served and stdin paths pass `root=` so they land in the
            # log rather than vanishing. Previously a store-less call raised
            # AttributeError out of __exit__.
            return
        latency_ms = int((time.monotonic() - self.t0) * 1000)
        # `invocation` is WHO asked (hook / interactive / mcp / internal);
        # `source` is WHICH SURFACE answered (scan-prompt / grep-replica / ...).
        # Two different axes, deliberately two different keys — `cli.log` uses
        # `source` for the form, and overloading the name across the two logs
        # would make every later join silently wrong.
        #
        # Added 2026-09-15 (plan-9). The field's absence is what stopped the
        # `brief/unanswered` confound gate: 174 of 465 zero-result rows came
        # from the always-on scan-prompt hook firing on "yes" and "go", and
        # nothing on the row could say so.
        try:
            form = invocation_source()
        except Exception:
            # Telemetry never fails the command it describes.
            form = "unknown"
        # `outcome` says WHICH of the four things happened; `error` is reserved
        # for the failure. Before bug-052 every exception landed in `error`, so
        # grep's no-match exit and a closed pipe read as failures.
        if self.outcome is not None:
            outcome, error = self.outcome, self.error
        else:
            outcome, error = classify_outcome(exc_type, exc_val)
        # Validated where it is written (task 21.1 R4, round-9 #m9-5): a value
        # outside the vocabulary is never silently kept or dropped.
        if outcome not in OUTCOMES_BY_KIND.get(self.kind, CALL_OUTCOMES):
            outcome, error = "error", f"outcome-invalid: {outcome}"
        session = self.session
        if session is SESSION_UNRESOLVED:
            session = resolve_event_session(log_dir)
        try:
            cwd = os.getcwd()
        except OSError:
            cwd = None
        record: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "kind": self.kind,
            "body": self.body,
            "source": self.source,
            "invocation": form,
            "cardinality": self.cardinality,
            "latency_ms": latency_ms,
            "outcome": outcome,
            "error": error,
            # R4: joinable per session and per call, and attributable (R5).
            "session": session,
            "query_id": self.query_id,
            "cwd": cwd,
            "root": str(log_dir),
        }
        if self.kind in ("recall", "context"):
            # The call's budget (`--timeout`), or null when it has none, so a
            # `skipped_budget` row says what it was skipped against.
            record["budget_s"] = self.budget_s
        if self.kind == "grep":
            # Always present on a grep row, even when no branch set it: see
            # ANSWERED_BY_UNSET. The field is what makes "did the index answer
            # this?" answerable at all, so a missing label is a defect to
            # surface, not a value to omit.
            record["answered_by"] = (
                self.answered_by if self.answered_by in ANSWERED_BY
                else ANSWERED_BY_UNSET
            )
            record["learn"] = self.learn
        elif self.answered_by is not None:
            record["answered_by"] = self.answered_by
        record.update(self.extra)
        if self.kind == "scan" and isinstance(record.get("body"), str):
            # Task 33.2 D10 (Q287 = a): a `scan` row's body was the raw UserPromptSubmit prompt
            # (5.8 MiB of prompt text kept); it is written as null with its hash and length.
            # Every other kind keeps its body (two `rmx telemetry` reports read it).
            raw = record["body"]
            record["body"] = None
            record["body_sha256"] = hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()
            record["body_len"] = len(raw)
        from refmatrix import retention
        try:
            retention.append(log_dir / LOG_NAME, json.dumps(record) + "\n")
        except OSError:
            pass


# ---- analysis -------------------------------------------------------------


def read_log(store: Store, since: str | None = None) -> list[dict]:
    """Read the JSONL log, oldest first. `since` filters by ISO timestamp prefix."""
    from refmatrix import jsonl_ledger
    # Task 33.2 D5: the class (segments, then the live file), each row once
    text = jsonl_ledger.read_class_bytes(store.root / LOG_NAME).decode("utf-8", "replace")
    out: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and r.get("ts", "") < since:
            continue
        out.append(r)
    return out


def summarize(store: Store, since: str | None = None) -> dict:
    """Compute the headline stats from the telemetry log."""
    rows = read_log(store, since=since)
    if not rows:
        return {"total": 0}

    total = len(rows)
    by_kind = Counter(r.get("kind", "?") for r in rows)
    by_source = Counter(r.get("source", "?") for r in rows)
    # Months of rows predate `invocation` (added 2026-09-15). They are UNKNOWN,
    # not absent: defaulting here is what keeps the pre-field baseline readable.
    by_invocation = Counter(r.get("invocation") or "unknown" for r in rows)
    body_counter = Counter(r.get("body", "") for r in rows)
    zero = [r for r in rows if r.get("cardinality") == 0]
    # Classified on read, so the months of rows written before `outcome`
    # existed are counted by the same rules (bug-052).
    by_outcome = Counter(_outcome_of(r) for r in rows)
    errors = [r for r in rows if _outcome_of(r) == "error"]
    # GREP rows only — the field is meaningless on a scan or a dsl query, and
    # mixing them would inflate whatever denominator a reader picks. Rows
    # written before 2026-10-05 report as `unknown` and are NOT folded into
    # `floor`: the paths that decide eligibility were never logged, so their
    # bucket is unrecoverable, and guessing it would manufacture the exact
    # number the field was added to measure.
    by_answered_by = Counter(
        r.get("answered_by") or "unknown"
        for r in rows if r.get("kind") == "grep"
    )

    latencies = [r["latency_ms"] for r in rows if isinstance(r.get("latency_ms"), int)]
    latencies.sort()

    def pct(p: float) -> int:
        if not latencies:
            return 0
        idx = min(len(latencies) - 1, int(p * len(latencies)))
        return latencies[idx]

    return {
        "total": total,
        "by_kind": dict(by_kind),
        "by_source": dict(by_source),
        "top_queries": body_counter.most_common(20),
        "by_invocation": dict(by_invocation),
        "zero_by_invocation": dict(
            Counter(r.get("invocation") or "unknown" for r in zero)),
        "zero_result_count": len(zero),
        "zero_result_examples": [r["body"] for r in zero[-10:]],
        "by_outcome": dict(by_outcome),
        "by_answered_by": dict(by_answered_by),
        "error_count": len(errors),
        "error_examples": [
            {"body": r["body"], "error": r["error"]} for r in errors[-5:]
        ],
        "latency_p50_ms": pct(0.50),
        "latency_p95_ms": pct(0.95),
        "latency_p99_ms": pct(0.99),
    }


def read_cli_log(root: Path, since: str | None = None) -> list[dict]:
    """Read .refmatrix/cli.log JSONL, oldest first. `since` filters by ISO ts prefix."""
    from refmatrix import jsonl_ledger
    # Task 33.2 D5: the class (segments, then the live file), each row once
    text = jsonl_ledger.read_class_bytes(root / CLI_LOG_NAME).decode("utf-8", "replace")
    out: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and r.get("ts", "") < since:
            continue
        out.append(r)
    return out


def _subcommand_of(argv: list[str]) -> str:
    """Bucket an argv list to its `rmx` subcommand, skipping global flags."""
    sub = argv[0] if argv else "<no-args>"
    if sub in ("--version", "-V", "-h", "--help") and len(argv) > 1:
        sub = argv[1]
    return sub


def _aggregate_cli_rows(rows: list[dict]) -> dict:
    """Shared cli.log aggregation. `phase=='start'` intent markers are skipped
    (they pair with an end record — counting both double-counts memory ops)."""
    sub_counter: Counter[str] = Counter()
    argv_counter: Counter[str] = Counter()
    cwd_counter: Counter[str] = Counter()
    source_counter: Counter[str] = Counter()
    exit_counter: Counter[int] = Counter()
    outcome_counter: Counter[str] = Counter()
    errors: list[dict] = []
    latencies: list[int] = []
    total = 0

    from refmatrix.retention import row_count
    for r in rows:
        if r.get("phase") == "start":
            continue
        # Task 33.2 D9: an empty-wait count row stands for `count` calls (bug-609), so the
        # totals are what they were with one row per wait
        n = row_count(r)
        total += n
        argv = r.get("argv") or []
        sub_counter[_subcommand_of(argv)] += n
        argv_counter[" ".join(argv) if argv else "<no-args>"] += n
        cwd_counter[r.get("cwd") or "?"] += n
        source_counter[r.get("source") or "unknown"] += n
        code = r.get("exit_code", 0)
        if isinstance(code, int):
            exit_counter[code] += n
        outcome = _outcome_of(r)
        outcome_counter[outcome] += n
        if outcome == "error":
            errors.append({"argv": argv,
                           "error": r.get("error") or f"exit {code}",
                           "ts": r.get("ts")})
        lat = r.get("latency_ms")
        if isinstance(lat, int):
            latencies.append(lat)

    latencies.sort()

    def pct(p: float) -> int:
        if not latencies:
            return 0
        idx = min(len(latencies) - 1, int(p * len(latencies)))
        return latencies[idx]

    nonzero_exits = sum(c for code, c in exit_counter.items() if code != 0)

    return {
        "total": total,
        "by_subcommand": dict(sub_counter.most_common()),
        "by_source": dict(source_counter.most_common()),
        "top_invocations": argv_counter.most_common(20),
        "by_cwd": cwd_counter.most_common(10),
        "exit_codes": dict(exit_counter),
        "by_outcome": dict(outcome_counter),
        "error_count": len(errors),
        # FAILURES over calls. It was nonzero-exits over calls, which counted
        # every no-match `rmx grep` as a failed command (bug-052). The raw
        # fact keeps its own key rather than being dropped.
        "error_rate": (len(errors) / total) if total else 0.0,
        "nonzero_exit_rate": (nonzero_exits / total) if total else 0.0,
        "error_examples": errors[-5:],
        "latency_p50_ms": pct(0.50),
        "latency_p95_ms": pct(0.95),
        "latency_p99_ms": pct(0.99),
        "latency_max_ms": latencies[-1] if latencies else 0,
    }


def summarize_cli_log(root: Path, since: str | None = None) -> dict:
    """Headline stats for cli.log: invocation counts by subcommand, by source
    (form), error rate, latency percentiles, top exact-argv invocations."""
    rows = read_cli_log(root, since=since)
    if not rows:
        return {"total": 0}
    return _aggregate_cli_rows(rows)


def summarize_all(roots, since: str | None = None) -> dict:
    """Cross-project roll-up of cli.log across every known store. Answers
    "how much / in which form / which projects is rmx used". `roots` is an
    iterable of `.refmatrix` dir paths."""
    combined: list[dict] = []
    by_project: dict[str, int] = {}
    for root in roots:
        root = Path(root)
        rows = read_cli_log(root, since=since)
        real = [r for r in rows if r.get("phase") != "start"]
        if not real:
            continue
        name = root.resolve().parent.name or str(root)
        by_project[name] = by_project.get(name, 0) + len(real)
        combined.extend(rows)

    if not combined:
        return {"total": 0, "by_project": {}}

    agg = _aggregate_cli_rows(combined)
    agg["by_project"] = dict(
        sorted(by_project.items(), key=lambda kv: kv[1], reverse=True)
    )
    return agg


def read_query_log(root: Path, since: str | None = None) -> list[dict]:
    """Read .refmatrix/query.log by root (no Store needed). Oldest first. Task 33.2 D5: the
    class (segments, then the live file), each row once."""
    from refmatrix import jsonl_ledger
    text = jsonl_ledger.read_class_bytes(root / LOG_NAME).decode("utf-8", "replace")
    out: list[dict] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if since and r.get("ts", "") < since:
            continue
        out.append(r)
    return out


# Commands worth nudging toward — high-value reads that prove the graph is
# being used for more than ingest plumbing.
_HIGH_VALUE_CMDS = ("context", "memory", "concept", "where", "query")


def adoption_report(
    root: Path,
    *,
    stats: dict | None = None,
    daemon_up: bool | None = None,
    launchd_installed: bool | None = None,
    since: str | None = None,
) -> list[dict]:
    """Integration-refinement signals for one store. Log-derived signals are
    computed here; operational facts (entity counts, daemon/launchd state) are
    passed in by the caller so this stays import-light and unit-testable.

    Returns a list of `{kind, severity, message, fix_action?}`, highest
    severity first."""
    signals: list[dict] = []
    cli = summarize_cli_log(root, since=since)
    by_sub = cli.get("by_subcommand", {})
    by_source = cli.get("by_source", {})

    if daemon_up is False:
        signals.append({
            "kind": "daemon_down",
            "severity": "high",
            "message": "Daemon is not running for this store.",
            "fix_action": "daemon start",
        })
    if launchd_installed is False:
        signals.append({
            "kind": "unsupervised",
            "severity": "medium",
            "message": "Daemon is not supervised (no launchd plist); it won't restart on crash/login.",
            "fix_action": "daemon launchctl install",
        })

    if stats is not None:
        ents = stats.get("entities") or {}
        total_ents = sum(v for v in ents.values() if isinstance(v, int))
        if total_ents == 0:
            signals.append({
                "kind": "never_ingested",
                "severity": "high",
                "message": "Store is registered but holds no entities — nothing has been ingested.",
                "fix_action": "ingest .",
            })
        stale = stats.get("stale_files") or []
        if isinstance(stale, list) and len(stale) >= 10:
            signals.append({
                "kind": "stale",
                "severity": "medium",
                "message": f"{len(stale)} tracked files are stale or missing.",
                "fix_action": "sync",
            })

    if cli.get("total", 0) > 0 and by_source.get("hook", 0) == 0:
        signals.append({
            "kind": "no_hooks",
            "severity": "medium",
            "message": "No hook-driven invocations recorded — rmx isn't wired into your Claude/git hooks.",
            "fix_action": "install-hooks",
        })

    q = read_query_log(root, since=since)
    real_q = [r for r in q if r.get("kind") != "scan"]
    if real_q:
        zero = sum(1 for r in real_q if r.get("cardinality") == 0)
        rate = zero / len(real_q)
        if rate >= 0.30 and zero >= 5:
            signals.append({
                "kind": "high_zero_result",
                "severity": "medium",
                "message": f"{rate:.0%} of lookups return nothing — the index likely misses what you search for.",
                "fix_action": "ingest . --semantic",
            })

    if cli.get("total", 0) >= 20:
        unused = [c for c in _HIGH_VALUE_CMDS if by_sub.get(c, 0) == 0]
        if unused:
            signals.append({
                "kind": "underused_reads",
                "severity": "low",
                "message": "High-value commands never used: " + ", ".join(unused)
                + ". These turn the index into answers, not just storage.",
                "fix_action": None,
            })

    order = {"high": 0, "medium": 1, "low": 2}
    signals.sort(key=lambda s: order.get(s.get("severity", "low"), 3))
    return signals


def top_queried_concepts(store: Store, limit: int = 20) -> list[tuple[str, int]]:
    """Most-queried *concepts* — extracts symbols out of `context` / `neighbors` /
    `co-occur` / `top` calls (where body == concept name) and counts them.

    DSL/PQL bodies are skipped — we'd need to parse them to extract concepts,
    and the value of this signal comes from the higher-level lookups anyway.
    """
    rows = read_log(store)
    sym_counter: Counter[str] = Counter()
    for r in rows:
        if r.get("kind") in ("context", "neighbors", "co-occur", "top"):
            body = r.get("body") or ""
            if body and "AND" not in body and "OR" not in body:
                sym_counter[body] += 1
    return sym_counter.most_common(limit)


def zero_result_queries(store: Store, limit: int = 20) -> list[tuple[str, int]]:
    """Queries that returned cardinality 0 — gaps to fill.

    Excludes kind="scan" rows: those are raw UserPromptSubmit bodies logged
    for provenance, not real lookups; their zero-result rate is meaningless.
    """
    rows = read_log(store)
    counter: Counter[str] = Counter()
    for r in rows:
        if r.get("kind") == "scan":
            continue
        if r.get("cardinality") == 0:
            counter[r.get("body") or "?"] += 1
    return counter.most_common(limit)



# The commands only a UserPromptSubmit firing produces. `source == "hook"`
# alone is every hook event in the system (ch-bsd r1 #b-7).
PROMPT_ANCHORS = frozenset({"scan-prompt"})


def _command_groups() -> "frozenset[str]":
    """Names of click GROUPS (`memory`, `daemon`, ...) — commands whose second
    argv token is a subcommand rather than a value. Read from the CLI tree so
    this cannot drift as commands are added. An import failure degrades to a
    small static set rather than mis-grouping everything."""
    try:
        from refmatrix.cli import main as _main
        return frozenset(
            name for name, cmd in _main.commands.items()
            if hasattr(cmd, "commands"))
    except Exception:
        return frozenset({"memory", "daemon", "hub", "focus", "bus", "session",
                          "task", "queue", "subject", "flag"})

def _flag_value(argv: "list", flag: str) -> "str | None":
    """`--flag V` or `--flag=V` in an argv, else None."""
    for i, a in enumerate(argv):
        a = str(a)
        if a == flag and i + 1 < len(argv):
            return str(argv[i + 1])
        if a.startswith(flag + "="):
            return a[len(flag) + 1:]
    return None


def hook_producer(command: str, argv: "list") -> "str | None":
    """The `hook_budget.CHANNEL_BUDGET_BYTES` producer a HOOK-invoked cli.log row is, from its
    subcommand path and flags, or None when the command writes no budgeted hook output.

    Why (task 25.1 R11's last bullet, rev 7 F2, 2026-11-13): the compact|clear `rmx
    recall-state` hook landed in `by_command` beside every interactive run of the same
    command, so nothing read the HOOK's bytes against its budget. The memory-recall producers
    follow `recall_channel`'s first-match order (`--session-start`, then `--stdin-json`).
    `rmx handoff remind` (task-compaction-as-handoff R3b) is the `handoff_remind` producer,
    `rmx handoff nudge` (task 1k D3) the `compaction_nudge` one (`rmx focus context` is none
    since 1k D8 folded its resume entry into the handoff file);
    `rmx rules fire --event PreToolUse|PostToolUse` (task-I1.b3) `instruction_pre|_post`."""
    flags = {str(a) for a in argv}
    if command == "memory recall":
        if "--session-start" in flags:
            return "session_start"
        if "--stdin-json" in flags:
            return "prompt_recall"
        # `--recent` was PreCompact's generated recall; R2 removed it and L202 #m-4 retired
        # its `precompact` budget channel, so a `--recent` run is no hook producer now.
        return None
    if command == "focus hook":
        return "focus_input" if _flag_value(argv, "--event") == "input" else None
    if command == "rules fire":
        # task-I1.b3 #d6: the dispatcher's tool entries, one budgeted channel each; its
        # SessionStart report has no channel of its own (at most three short lines).
        return {"PreToolUse": "instruction_pre",
                "PostToolUse": "instruction_post"}.get(_flag_value(argv, "--event") or "")
    return {"recall-state": "recall_state", "scan-prompt": "scan_prompt",
            "curator status": "curator_status",
            "handoff remind": "handoff_remind",
            # task 1k D3: the early save-state nudge's own channel.
            "handoff nudge": "compaction_nudge"}.get(command)


def summarize_context(root: Path, *, since: "str | None" = None,
                      window_s: int = 5) -> dict:
    """What rmx charged the model's context window, from `cli.log`.

    Answers the question the project could not previously ask. Three hooks fire
    on every prompt and each writes its output straight into the window; until
    plan-9 the telemetry recorded only how long they took. `out_bytes` is the
    real payload — the bytes this process wrote to stdout, which is exactly what
    the hook captured and injected.

    TWO RULES THIS FUNCTION EXISTS TO ENFORCE:

    **A row without `out_bytes` is UNKNOWN, not free.** Months of history
    predate the field. Averaging those in as zeros would halve every figure and
    make the surface look cheap, so they are excluded from the counted set and
    reported separately as `uncounted`. A reader who sees a small mean and a
    large `uncounted` knows not to trust the mean.

    **Token counts are estimates and say so.** `out_tokens_est` is bytes // 4.
    The decision this drives is "is a hook spending 400 bytes or 40 KB", where a
    20% error changes nothing; a key named `total_tokens` would get quoted as
    exact.

    The hook budget groups hook-sourced rows into `window_s`-second windows —
    one window approximates one prompt's fan-out of hooks. That rule is a
    modelling choice, so it is returned in the payload rather than left for a
    reader to infer.
    """
    rows = read_cli_log(root, since=since)
    counted: list[dict] = []
    uncounted = 0
    from refmatrix.retention import row_count
    for r in rows:
        if r.get("phase") == "start":
            continue                 # intent records carry no output
        if isinstance(r.get("out_bytes"), int):
            counted.append(r)
        else:
            uncounted += row_count(r)    # task 33.2 D9: a count row is `count` calls

    groups = _command_groups()

    def _cmd(r: dict, _g=None) -> str:
        """The SUBCOMMAND PATH, never its arguments.

        `argv[:2]` looked right and was wrong: `scan-prompt <the user's whole
        prompt>` then became a distinct "command" per prompt, so the surface
        with the highest call volume in the product scattered into a row each
        and its percentiles were computed over samples of one. The group set
        comes from the click tree itself, so a new subcommand cannot silently
        reintroduce the bug.
        """
        argv = [a for a in (r.get("argv") or []) if not str(a).startswith("-")]
        if not argv:
            return "(none)"
        head = str(argv[0])
        if head in groups and len(argv) > 1:
            return f"{head} {argv[1]}"
        return head

    def _pct(vals: list[int], q: float) -> int:
        if not vals:
            return 0
        s = sorted(vals)
        return s[min(len(s) - 1, int(q * len(s)))]

    by_command: dict[str, dict] = {}
    for r in counted:
        by_command.setdefault(_cmd(r), []).append(int(r["out_bytes"]))
    commands = {}
    for name, vals in sorted(by_command.items()):
        commands[name] = {
            "n": len(vals),
            "total_bytes": sum(vals),
            "mean_bytes": sum(vals) // len(vals),
            "p50_bytes": _pct(vals, 0.50),
            "p95_bytes": _pct(vals, 0.95),
            "max_bytes": max(vals),
        }

    # ---- each hook producer against its budget (task 25.1 R11, rev 7 F2) ----
    # Only `source == "hook"` rows: an interactive `rmx recall-state` is the same command but
    # no hook's output. Every channel of the budget table is listed, a silent one with n 0,
    # so a producer that never ran is visible as such. `budget()` honours
    # RMX_HOOK_BUDGET_BYTES, as the producers themselves do; a non-integer value raises
    # ValueError naming the variable (never a silent fallback to the table). The mod's own
    # channels (task-6d's `bus_wake`) are no hook's output, so they are not listed here.
    from refmatrix import hook_budget
    produced: "dict[str, list[int]]" = {c: [] for c in hook_budget.HOOK_CHANNELS}
    for r in counted:
        if r.get("source") != "hook":
            continue
        prod = hook_producer(_cmd(r), list(r.get("argv") or []))
        if prod is not None:
            produced[prod].append(int(r["out_bytes"]))
    producers = {}
    for chan, vals in produced.items():
        cap = hook_budget.budget(chan)
        producers[chan] = {
            "n": len(vals),
            "total_bytes": sum(vals),
            "max_bytes": max(vals) if vals else 0,
            "budget": cap,
            "over_budget": sum(1 for v in vals if v > cap),
        }

    # ---- the per-prompt hook budget ------------------------------------
    # ANCHORED ON AN ACTUAL PROMPT. `source == "hook"` is exported by EVERY
    # rmx hook template — PostToolUse, PreToolUse, Stop, SubagentStop,
    # SessionStart, PreCompact — not just the UserPromptSubmit set this budget
    # is about. On this project's real cli.log only 11.8% of 5s hook windows
    # contained a scan-prompt, and 75% of hook rows are `focus hook --event
    # tool/tool-pre` pairs fired per TOOL CALL; the p50 of the old "per-prompt"
    # figure was a tool call (ch-bsd r1 #b-7). Nothing on the row says which
    # hook EVENT fired, so tuning window_s cannot fix it — the window has to be
    # anchored on the command that only a prompt produces.
    hook_rows = [r for r in counted if r.get("source") == "hook"]
    hook_rows.sort(key=lambda r: r.get("ts") or "")
    windows: list[int] = []
    cur_total = 0
    cur_start: "float | None" = None
    cur_has_prompt = False

    def _close() -> None:
        nonlocal cur_total, cur_has_prompt
        # A window with no prompt in it is not a prompt.
        if cur_has_prompt:
            windows.append(cur_total)
        cur_total, cur_has_prompt = 0, False

    for r in hook_rows:
        ts = _ts_epoch(r.get("ts"))
        if ts is None:
            continue
        if cur_start is None or (ts - cur_start) > window_s:
            if cur_start is not None:
                _close()
            cur_start = ts
        cur_total += int(r["out_bytes"])
        if _cmd(r) in PROMPT_ANCHORS:
            cur_has_prompt = True
    if cur_start is not None:
        _close()

    total_bytes = sum(int(r["out_bytes"]) for r in counted)
    # task-compaction-as-handoff R3b (L93, 2026-11-14): "telemetry records each pull (path,
    # bytes, seconds from session start to the read) so compliance is measured, not assumed".
    from refmatrix.handoff import handoff_events
    return {
        "handoff": handoff_events(root, since=since),
        # task-I1.b2 #d9 (ADR 0007 #telemetry): the instruction ledger, per unit and agent type.
        "instructions": instructions_view(root, since=since),
        # Task 31.5 R0.6 (2026-11-15): the injection capture's state and coverage, the ONE
        # `capture:` line. The scan hook discards stderr, so this is where a capture that
        # stopped, or a composite that failed (bug-256), becomes visible.
        "capture": capture_report(root, since=since),
        "counted": len(counted),
        "uncounted": uncounted,
        "total_bytes": total_bytes,
        "total_tokens_est": total_bytes // 4,
        "by_command": commands,
        "by_producer": producers,
        "hook_budget": {
            "windows": len(windows),
            "window_s": window_s,
            "anchored_on": sorted(PROMPT_ANCHORS),
            "caveat": ("bytes rmx COMMANDS wrote to stdout; a hook that "
                       "redirects to /dev/null still counts, and non-rmx "
                       "hooks are absent entirely"),
            "grouping": (
                f"hook-sourced rows within a {window_s}s window ANCHORED on a "
                f"scan-prompt row are one prompt's hook fan-out; windows with "
                f"no prompt command are excluded"),
            "total_bytes": sum(windows),
            "p50_bytes": _pct(windows, 0.50),
            "p95_bytes": _pct(windows, 0.95),
            "max_bytes": max(windows) if windows else 0,
            "p50_tokens_est": _pct(windows, 0.50) // 4,
        },
    }


def _ts_epoch(ts: "str | None") -> "float | None":
    """`%Y-%m-%dT%H:%M:%S` -> epoch seconds. Unparseable stays None rather than
    silently becoming 0, which would collapse every row into one window."""
    if not ts:
        return None
    try:
        return time.mktime(time.strptime(str(ts)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return None


# ---- task 21.1: the ONE recall-event schema (C7) ----------------------------
#
# Why (2026-10-07 exploration, plan-21): 3 CLI `context` calls were counted
# against 1,119 agent greps and no MCP call could be counted at all, and no
# instrument said which recalled item reached the payload or was later used.
# Plan-19's 19.2 / 19.5 / 19.6 have no measurement without it. Everything below
# is the single writer, the single row classifier and the single report.

EVENTS_NAME = "recall-events.jsonl"

# R10's closed SURFACE enum, the ONE channel enum of C7. `cli` / `mcp` are
# invocations (R2), never channels.
RECALL_CHANNELS = ("session_start", "prompt_recall", "scan_prompt", "precompact",
                   "context", "recall", "nudge")

# Task U1 D3 (2026-11-26): `held_out` = retrieved, ranked and fitted into the payload's budget,
# then left out of it by the hold-out arm (`use_observations`). Additive: `v` stays 1, and no
# reader of `delivered` reads it (the agent-usage fold and `delivered_in_session` skip it).
EVENT_STAGES = ("retrieved", "delivered", "used", "held_out")

# R10: every emitter writes every field (null where the table allows null);
# 19.2's fold imports this tuple.
RECALL_EVENT_FIELDS_V1 = (
    "v", "ts", "session", "turn", "query_id",
    "channel", "invocation",
    "name", "entity_id", "kind", "scope", "partition",
    "cwd", "root",
    "rank", "stage",
    "offset_bytes", "bytes", "payload_bytes",
    "body_offset_bytes", "body_bytes",
    "arm", "policy",
    "stm_session", "stm_source", "stm_events_n", "focus_topics_n", "overlap",
    "phase", "restored_cluster_id",
    "block_id", "block_sha", "rev", "unchanged",
    "evidence", "ref_query_id", "lag_turns",
    # bug-325 (additive, `v` stays 1): on a delivered row of a hook channel, the memory the call
    # RETRIEVED when the payload carries its live successor in its place (the row's `name`).
    "superseded",
    # bsd-325 c1 S5 (additive): on a delivered row of a hook channel, the live heads of a
    # superseded memory delivered ON PURPOSE (a typed edge, an anchor the prompt named) with a
    # `superseded by:` pointer; absent on a substitution and on a leak.
    "superseded_by",
    # Task U1 D2/D2b (additive, `v` stays 1), on the delivered and held_out rows of the two
    # prompt channels' hook calls (null elsewhere): `cue` = at most 16 concept ids of the prompt
    # terms that retrieved the item, `cue_n` = how many gate terms the prompt had (a term with
    # no concept is counted and dropped; no term text is ever stored), `path` = the item's file
    # (doc / code; a memory's source file when it has one), `mode` = the counts of tool types
    # over the session's last 20 ring events before the call, `mode_n` = the events read.
    "cue", "cue_n", "path", "mode", "mode_n",
    # L291 (3) B3 (additive): the concept id of the item's own name when the prompt spelled it,
    # recorded at write time, so the report can tell "the cue named the item" (D8's `informed`)
    # from a use the cue did not name (`caused`); the cue holds concept ids, not entity ids.
    "name_cid",
    # bug-348 (additive): true when a prompt token's canonical form is the item's name's, with
    # or without a concept of that name (`name_cid` is null for those); a boolean, no text.
    "cue_named",
)

# R5 class 0: an event lacking any of these is `malformed`.
_EVENT_REQUIRED = ("v", "stage", "name", "channel", "cwd", "root", "ts")
_EVENT_TS_RE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")

# Until 19.6 chooses an arm per prompt (d5b), every emitter writes these -- except the delivered
# and held_out rows of a hook-invoked scan_prompt / prompt_recall call, which carry task U1's
# hold-out arm (`DELIVERED_ARM` / `HELD_OUT_ARM`, policy `use_observations.policy(rate)`).
FIXED_ARM = "fixed"
FIXED_POLICY = "fixed-v0"
DELIVERED_ARM = "delivered"
HELD_OUT_ARM = "held-out"

# R12's backward read of the delivered set.
_DELIVERED_BLOCK = 64 * 1024
DELIVERED_CAP_BYTES = 4 * 1024 * 1024


def event_ts(t: "float | None" = None) -> str:
    """R10's UTC stamp, fixed width (`YYYY-MM-DDTHH:MM:SS.mmmZ`), so lexical
    order is time order and no reader depends on its own TZ or a DST change
    (round-4 #s-2). Every other writer stamps local naive time; query.log rows
    keep that form and are joined to events by `query_id`, never by `ts`."""
    t = time.time() if t is None else float(t)
    ms = int(round((t - int(t)) * 1000))
    sec = int(t)
    if ms >= 1000:
        sec, ms = sec + 1, ms - 1000
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(sec)) + f".{ms:03d}Z"


def event_kind(entity_kind: "str | None", mtype: "str | None") -> "str | None":
    """R10a, the ONLY place the catalog-kind → event-kind map lives. `function`
    / `class` are `is_a` concepts, not entity kinds, and session cards and
    subjects are memory rows told apart by `mtype`. Anything else is None: the
    emitter writes no event for it and counts it (`unmapped_kind=<n>`), so a
    new catalog kind surfaces instead of being copied raw."""
    if entity_kind in ("code", "doc", "concept"):
        return entity_kind
    if entity_kind == "memory":
        if mtype == "subject":
            return "subject"
        if mtype == "session":
            return "session"
        return "memory"
    return None


def recall_channel(*, session_start: bool, stdin_json: bool, recent: bool,
                   invocation: str, trigger: "str | None" = None) -> str:
    """R11: which channel a `memory recall` call is, first match wins. The only
    generated hook that runs `--recent` is PreCompact's, so `--recent` is
    `precompact` only under `invocation == "hook"`; an agent's or a human's
    `--recent` is `recall`.

    Task 24.2a R9: a call that NAMES its trigger is believed before any inference of the
    flags: `prompt` is `prompt_recall`, `session_start` is `session_start` (the mod's calls
    carry no CLI flags). `precompact` has no trigger: nothing has produced the channel since
    C1."""
    if trigger is not None:
        if trigger == "prompt":
            return "prompt_recall"
        if trigger == "session_start":
            return "session_start"
        raise ValueError(f"recall_channel: unknown trigger {trigger!r}")
    if session_start:
        return "session_start"
    if stdin_json:
        return "prompt_recall"
    if recent and invocation == "hook":
        return "precompact"
    return "recall"


def _recall_flags_of(row: dict) -> "tuple[bool, bool, bool] | None":
    """The `recall_channel` inputs of a `kind=recall` query.log row, or None
    when the row carries none of `session_start` / `stdin_json` / `recent`.

    Both writers (`cli._RecallCall.close_row`, `verbs.memory_recall`) set the
    three flags on every row, and no `kind=recall` row predates this task, so a
    flagless row is a WRITER DEFECT. It is counted by the report
    (`recall_unflagged=<n>`), never classified: GREEN guessed the channel from
    `invocation` + body, and the guess filed a query-less SessionStart-shaped
    row as `precompact` (21.1 ch-bsd r1 #b1, spec rev round 13, 2026-10-19)."""
    if any(k in row for k in ("session_start", "stdin_json", "recent")):
        return (bool(row.get("session_start")), bool(row.get("stdin_json")),
                bool(row.get("recent")))
    return None


def channel_of_row(row: dict) -> "str | None":
    """The R11 channel of a query.log `recall` / `context` row, recomputed from
    the row by `recall_channel` (R7). None for a recall row without its flags
    (a writer defect the caller counts; see `_recall_flags_of`)."""
    if row.get("kind") == "context":
        return "context"
    flags = _recall_flags_of(row)
    if flags is None:
        return None
    ss, sj, rc = flags
    return recall_channel(session_start=ss, stdin_json=sj, recent=rc,
                          invocation=row.get("invocation") or "unknown")


def cli_recall_channel(row: dict) -> "str | None":
    """The R11 channel of a cli.log `memory recall` end row, or None for any
    other command (bug-196, T0.8 R8.1, 2026-11-15).

    The cli.log leg of `--agent-usage` printed ONE `memory recall commands=<n>`
    total, so a pre-21.1 store (whose recalls exist only in cli.log) showed its
    34 agent recalls nowhere: they were summed with 210 hook calls. The channel
    is recomputable from the row with the SAME `recall_channel` the query.log
    leg uses: the flag NAMES survive argv redaction (only values are hashed),
    and `source` is `invocation_source()`, the value query.log stores as
    `invocation`. No second copy of the R11 rule exists here."""
    argv = [str(a) for a in (row.get("argv") or [])]
    if argv[:2] != ["memory", "recall"]:
        return None
    flags = set(argv[2:])
    return recall_channel(session_start="--session-start" in flags,
                          stdin_json="--stdin-json" in flags,
                          recent="--recent" in flags,
                          invocation=row.get("source") or "unknown")


def _log_ts_seconds(ts: "str | None") -> "float | None":
    """A log row's `ts` (`time.strftime("%Y-%m-%dT%H:%M:%S")`, local time, on
    both query.log and cli.log) as POSIX seconds for an offset test, or None
    when it does not parse. The caller counts a None; it never guesses."""
    try:
        return datetime.fromisoformat(str(ts)).timestamp()
    except (TypeError, ValueError):
        return None


# The widest `ts` gap between one call's query.log row and its cli.log end row
# (ruling L130, 2026-11-15). Both are stamped at second precision when they are
# written, and `log_query.__exit__` runs inside `main()` BEFORE `cli_entry`'s
# `finally` stamps the end row, so the end row is never EARLIER than the query
# row. That ordering proves the sign only, not the 1 s bound: between the two
# stamps `memory_recall` runs `rec.emit()` (STM ring read, name spans, the
# recall-events write), then `cli_entry` runs `render_phase_report` and
# `_root()`, and under load that can pass 1 s, which loses the pair (a double
# count). The bound is measured, not derived (ch-bsd T0.8 r1 #m1, 2026-11-15):
# over a copy of the live logs, 613 query-to-end gaps were 610 at 0 s and 3 at
# 1 s, and widening the window to 2, 3, 5, 10 or 30 s paired no further row,
# while recall latency reached p95 3.6 s and max 10.8 s.
CLI_QUERY_PAIR_WINDOW_S = 1


def pair_cli_recalls_with_query_log(cli_rows: "list[dict]", query_rows: "list[dict]"
                                    ) -> "tuple[list[dict], int, int, int]":
    """Split cli.log `memory recall` end rows into the calls query.log does NOT
    hold, so `--agent-usage` counts each call once (bug-196, T0.8 R8.2, ruling
    L130, 2026-11-15).

    Since task 21.1 one `rmx memory recall` writes BOTH a cli.log end row and a
    `kind=recall` query.log row, and the two share no call id (query.log has
    `query_id`, cli.log has `pid`; neither has the other's). Adding a field
    would leave every row already written unmatchable, so the key is what both
    rows already carry: cwd (`os.getcwd()` on both), the R11 channel (flags on
    one, argv flag names on the other), the invocation (`invocation` on one,
    `source` on the other), and `ts` with the end row 0 to
    `CLI_QUERY_PAIR_WINDOW_S` seconds after the query row. Pairing is per call
    and one-to-one: each query row absorbs at most one end row (the earliest
    eligible, end rows taken in `ts` order, which is a maximum matching for
    equal-width windows), so two hook calls in the same second stay two calls,
    and a post-21.1 call whose query row was never written stays counted.

    `query_rows` are the query.log recall rows the report already counts (in
    window, attributed, and FLAGGED: the precondition is `channel_of_row(q) is
    not None` for every row, which the report's `rec` filter guarantees; an
    unflagged row is a writer defect the report prints as `recall_unflagged`,
    and its call's end row is then counted on the cli.log leg). Returns (unpaired cli rows, paired count,
    cli rows whose `ts` did not parse, query rows whose `ts` did not parse).
    Neither kind of row can be paired: an end row is kept among the unpaired
    (its call is counted once, on the cli.log leg), and a query row cannot
    absorb its end row (its call may then be counted on both legs). Both counts
    are printed by the report, never hidden."""
    open_q: "dict[tuple, list[float]]" = {}
    q_bad_ts = 0
    for q in query_rows:
        ch = channel_of_row(q)
        t = _log_ts_seconds(q.get("ts"))
        if t is None:
            q_bad_ts += 1
            continue
        open_q.setdefault((q.get("cwd"), ch, q.get("invocation") or "unknown"), []).append(t)
    for times in open_q.values():
        times.sort()
    unpaired: list[dict] = []
    timed: "list[tuple[float, dict]]" = []
    c_bad_ts = 0
    for r in cli_rows:
        t = _log_ts_seconds(r.get("ts"))
        if t is None:
            c_bad_ts += 1
            unpaired.append(r)
        else:
            timed.append((t, r))
    paired = 0
    for t, r in sorted(timed, key=lambda tr: tr[0]):
        times = open_q.get((r.get("cwd"), cli_recall_channel(r), r.get("source") or "unknown"))
        hit = next((i for i, qt in enumerate(times or ())
                    if 0 <= t - qt <= CLI_QUERY_PAIR_WINDOW_S), None)
        if hit is None:
            unpaired.append(r)
            continue
        del times[hit]
        paired += 1
    return unpaired, paired, c_bad_ts, q_bad_ts


def _global_root_default() -> Path:
    from refmatrix import hub
    return Path(hub.global_store_root())


def emit_recall_events(events: "list[dict]", *, root: Path,
                       global_root: "Path | None" = None,
                       unwritten: "Counter | None" = None) -> int:
    """The ONLY writer of recall events (R8, R11). Each surface calls it
    EXACTLY ONCE per call, after its payload is written. Fills every field of
    `RECALL_EVENT_FIELDS_V1` (null where allowed), stamps one UTC `ts` and the
    caller's `cwd` / `root`, drops (and counts on stderr) an item whose kind is
    unmapped or whose partition is unknown, and splits the list by `scope`: a
    `global` event goes to the GLOBAL root's file (d8e), every other to
    `root`'s. Lock-free like query.log: one `write()` of one complete line per
    event, `O_APPEND`, never under the daemon's writer lock. A failed append is
    said on stderr and the command continues (telemetry never fails the command
    it describes). Returns the number of events written. `unwritten`, when given,
    counts by `stage` every event that was not written (task U1 D7: a withheld
    item whose `held_out` row failed is said with its count by the producer)."""
    def _miss(evs) -> None:
        if unwritten is not None:
            for ev in evs:
                unwritten[ev.get("stage")] += 1
    if not events:
        return 0
    if _disabled():
        _miss(events)
        return 0
    ts = event_ts()
    try:
        cwd = os.getcwd()
    except OSError as e:
        print(f"rmx: recall-event append failed: cwd unreadable ({e})", file=sys.stderr)
        _miss(events)
        return 0
    groot = Path(global_root) if global_root is not None else None
    by_file: "dict[Path, list[tuple[bytes, str | None]]]" = {}
    unmapped = no_partition = 0
    for ev in events:
        rec = {f: ev.get(f) for f in RECALL_EVENT_FIELDS_V1}
        rec["v"] = 1
        rec["ts"] = ts
        rec["cwd"] = cwd
        rec["root"] = str(root)
        if rec["kind"] is None:
            unmapped += 1
            _miss([rec])
            continue
        if not rec["name"]:
            no_partition += 1               # an item with no name cannot be keyed (19.2 R1)
            _miss([rec])
            continue
        if not rec["partition"]:
            no_partition += 1
            _miss([rec])
            continue
        if rec["scope"] == "global":
            if groot is None:
                groot = _global_root_default()
            dest = groot / EVENTS_NAME
        else:
            rec["scope"] = rec["scope"] or "project"
            dest = Path(root) / EVENTS_NAME
        by_file.setdefault(dest, []).append(
            ((json.dumps(rec, default=str) + "\n").encode("utf-8"), rec["stage"]))
    if unmapped:
        print(f"rmx: recall events: unmapped_kind={unmapped} item(s) not logged",
              file=sys.stderr)
    if no_partition:
        print(f"rmx: recall events: partition_unresolved={no_partition} item(s) "
              f"(no partition or no name) not logged", file=sys.stderr)
    written = 0
    for dest, lines in by_file.items():
        if not dest.parent.is_dir():
            print(f"rmx: recall-event append failed: no store at {dest.parent}",
                  file=sys.stderr)
            _miss({"stage": st} for _ln, st in lines)
            continue
        # Task 33.2 D1: one write of the call's events under the ledger's lock
        # (`retention.append`), each row's bytes as before; the store's daemon closes a full
        # segment. A failed append is said and counted, as before.
        from refmatrix import retention
        try:
            retention.append(dest, b"".join(line for line, _st in lines))
        except OSError as e:
            print(f"rmx: recall-event append failed: {e}", file=sys.stderr)
            _miss({"stage": st} for _ln, st in lines)
            continue
        written += len(lines)
    return written


# R10 `block_id` per surface (the emitted block's stable id).
RECALL_BLOCK_IDS = {"session_start": "session-start", "prompt_recall": "prompt-recall",
                    "scan_prompt": "scan-prompt", "precompact": "precompact",
                    "context": "context", "recall": "recall", "nudge": "nudge"}


def recall_item(row: dict, *, rank: int) -> dict:
    """An emitter item from a recall hit or row: its name, id, catalog kind and mtype (R10a
    maps them), scope and the partition NAME the row was read from — never the bound one."""
    return {"name": row.get("name"), "entity_id": row.get("id") or row.get("entity_id"),
            "catalog_kind": row.get("kind") or "memory", "mtype": row.get("mtype"),
            "partition": row.get("partition"), "scope": row.get("scope") or "project",
            "rank": rank, "superseded": row.get("superseded")}


def _item_fields(it: dict) -> dict:
    return {"name": it.get("name"), "entity_id": it.get("entity_id"),
            "kind": event_kind(it.get("catalog_kind"), it.get("mtype")),
            "scope": it.get("scope") or "project", "partition": it.get("partition"),
            "rank": it.get("rank"), "superseded": it.get("superseded"),
            "superseded_by": it.get("superseded_by")}


def _obs_fields(it: dict, obs: dict) -> dict:
    """Task U1 D2/D2b's fields of one delivered / held_out row of an observed call: the item's
    own `cue` and `path`, the call's `cue_n`, `mode` and `mode_n`."""
    return {"cue": list(it.get("cue") or []), "cue_n": obs.get("cue_n"),
            "path": it.get("path"), "mode": obs.get("mode"), "mode_n": obs.get("mode_n"),
            "name_cid": it.get("name_cid"), "cue_named": it.get("cue_named")}


def call_events(*, channel: str, invocation: str, session: "str | None",
                query_id: str, retrieved: "list[dict]", delivered: "list[dict]",
                payload: "bytes | None", block_id: "str | None",
                phase: "dict | None" = None, turn: "int | None" = None,
                held: "list[dict] | None" = None,
                obs: "dict | None" = None) -> "list[dict]":
    """One call's `retrieved` and `delivered` events, NOT yet written: `emit_call` writes
    them alone, `emit_context_call` together with its `used` events, so either way the call
    reaches the ONE writer once (R11; 21.1 r1 #s1). `phase` is `stm.phase_fields(...)` on the
    prompt-time channels (it carries `turn`); other channels pass `turn`. `block_sha` is the
    sha256 of the exact payload bytes the command wrote.

    `obs` (task U1 D2-D3, 2026-11-26) is given only by a hook-invoked scan_prompt /
    prompt_recall call (`use_observations.Plan.obs`): its delivered rows then carry
    `arm: delivered` and `obs["policy"]` (`holdout-v1@<rate>`) plus the U1 fields, and each
    item of `held` (withheld by the arm, no span) is ONE `held_out` row with its retrieved
    `rank`, `arm: held-out`, the same policy and fields, and null offsets. Every other row --
    the call's `retrieved` rows, and every row of any other call -- keeps `fixed`."""
    import hashlib
    common = {"session": session, "turn": turn, "query_id": query_id, "channel": channel,
              "invocation": invocation, "arm": FIXED_ARM, "policy": FIXED_POLICY,
              "block_id": block_id,
              "block_sha": hashlib.sha256(payload).hexdigest() if payload is not None else None}
    if phase:
        common.update(phase)
    if held and obs is None:
        raise ValueError("call_events: held_out rows need the call's hold-out policy (obs)")
    observed = ({"arm": DELIVERED_ARM, "policy": obs["policy"]} if obs is not None else {})
    events: list[dict] = []
    for it in retrieved:
        events.append({**common, **_item_fields(it), "stage": "retrieved"})
    # R10: a `delivered` event IS a span in the payload. An item whose span was not found is
    # not delivered; it is counted on stderr, never written with null offsets (21.1 r1 #b3/
    # #m2, 2026-10-19: the table recall and scan-prompt's JSON wrote such events).
    unspanned = sum(1 for it in delivered if it.get("offset_bytes") is None)
    if unspanned:
        print(f"rmx: {channel}: delivered_unspanned={unspanned} (not logged as delivered)",
              file=sys.stderr)
    for it in (it for it in delivered if it.get("offset_bytes") is not None):
        ev = {**common, **_item_fields(it), "stage": "delivered",
              "offset_bytes": it.get("offset_bytes"), "bytes": it.get("bytes"),
              "payload_bytes": len(payload) if payload is not None else None,
              "body_offset_bytes": it.get("body_offset_bytes"),
              "body_bytes": it.get("body_bytes")}
        if obs is not None:
            ev.update(observed, **_obs_fields(it, obs))
        events.append(ev)
    for it in held or []:
        # D3: a withheld item names no span. Its `rank` is the call's own retrieved rank.
        events.append({**common, **_item_fields(it), "stage": "held_out",
                       "arm": HELD_OUT_ARM, "policy": obs["policy"],
                       "offset_bytes": None, "bytes": None,
                       "payload_bytes": len(payload) if payload is not None else None,
                       "body_offset_bytes": None, "body_bytes": None,
                       **_obs_fields(it, obs)})
    return events


def emit_call(root: Path, *, channel: str, invocation: str, session: "str | None",
              query_id: str, retrieved: "list[dict]", delivered: "list[dict]",
              payload: "bytes | None", block_id: "str | None",
              phase: "dict | None" = None, turn: "int | None" = None,
              global_root: "Path | None" = None, held: "list[dict] | None" = None,
              obs: "dict | None" = None) -> int:
    """`call_events` handed to the ONE writer in ONE `emit_recall_events` call (R11).

    Task U1 D7: when the call withheld items (`held`) and any of their `held_out` rows was not
    written, ONE stderr line says how many: a withheld item is otherwise invisible."""
    events = call_events(channel=channel, invocation=invocation, session=session,
                         query_id=query_id, retrieved=retrieved, delivered=delivered,
                         payload=payload, block_id=block_id, phase=phase, turn=turn,
                         held=held, obs=obs)
    missed: Counter = Counter()
    n = emit_recall_events(events, root=root, global_root=global_root, unwritten=missed)
    if held and missed.get("held_out"):
        print(f"rmx: {channel}: hold-out: {missed['held_out']} of {len(held)} withheld "
              f"item(s) have no held_out row (the event write failed); they were held out "
              f"unrecorded", file=sys.stderr)
    return n


def emit_context_call(root: Path, *, ref: str, items: "list[dict]",
                      payload: "bytes | None", query_id: str, session: "str | None",
                      invocation: str, turn: "int | None" = None) -> int:
    """The `context` channel's ONE emission (R11) for any of R3's four routes: `retrieved`
    for every item the bundle names, `delivered` for those with a span in the payload, and
    R12's `context_by_name` `used` events, all in ONE `emit_recall_events` call. The `used`
    lookup runs FIRST and excludes this call's own `query_id`, so a key is used when any
    OTHER call of the session delivered it -- an earlier context call included -- and the
    event points to that key's newest such delivery.

    GREEN emitted the delivered events, then looked up and wrote the `used` ones in a second
    writer call; to keep the call from finding its own delivery it dropped every `context`
    channel delivery, so `rmx context A` attaching memory M followed by `rmx context M` was
    no use, and the call reached the writer twice (21.1 ch-bsd r1 #s1, spec rev round 13,
    2026-10-19)."""
    delivered = [it for it in items if it.get("offset_bytes") is not None]
    used = used_events(root, session=session, invocation=invocation,
                       evidence="context_by_name",
                       match=lambda d: context_used_keys(ref, delivered, d),
                       body=ref, turn=turn, query_id=query_id, channel="context",
                       exclude_query_id=query_id)
    events = call_events(channel="context", invocation=invocation, session=session,
                         query_id=query_id, retrieved=items, delivered=delivered,
                         payload=payload, block_id=RECALL_BLOCK_IDS["context"], turn=turn)
    return emit_recall_events(events + used, root=root)


# ---- R12: `used` events -------------------------------------------------------------------

# A name in a note is matched on whole tokens: a token boundary is any character outside
# [A-Za-z0-9_.-] (so a sentence-final `name.` is the token `name.` and does NOT match — an
# under-count, the safe direction for a never-decaying counter).
_NOTE_TOKEN_RE = re.compile(r"[A-Za-z0-9_.\-]+")
_WIKILINK_RE = re.compile(r"\[\[([^\]#|]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")


def _matchable(name: str) -> bool:
    """Only names of length >= 6 or containing one of `_ . -` can fire, so a short
    delivered name (`run`, `rank`) cannot match prose."""
    return bool(name) and (len(name) >= 6 or any(c in name for c in "_.-"))


def note_used_keys(text: str, delivered: "dict") -> "list[tuple]":
    """R12 `focus_note` matcher: every delivered key whose `name` is a whole token of the
    note, or the `<doc>` of a `[[<doc>]]` / `[[<doc>#<anchor>]]` wikilink — one key per
    `(name, kind, scope)`, however often the name occurs."""
    names = set(_NOTE_TOKEN_RE.findall(text or ""))
    names |= {m.strip() for m in _WIKILINK_RE.findall(text or "")}
    return [key for key in delivered if key[0] in names and _matchable(key[0])]


def _log_used_lookup(root: Path, *, evidence: str, body: str, session: "str | None",
                     cap_hits: int = 0, used_no_session: bool = False) -> None:
    """A `used-lookup` query.log row, written ONLY when the lookup was cut at its cap or
    could not run for want of a session — the two under-counts R12 says are counted."""
    with log_query(None, kind="used-lookup", body=body[:200], source=f"used-{evidence}",
                   root=root, session=session) as t:
        t.outcome = "empty" if used_no_session else "ok"
        t.extra.update(cap_hits=cap_hits, used_no_session=used_no_session)


def used_events(root: Path, *, session: "str | None", invocation: str, evidence: str,
                match, body: str = "", turn: "int | None" = None,
                query_id: "str | None" = None, channel: "str | None" = None,
                global_root: "Path | None" = None,
                exclude_query_id: "str | None" = None) -> "list[dict]":
    """R12's `used` events for one EXPLICIT call (the caller hands them to the ONE writer
    with its own events, in its one `emit_recall_events` call). A `hook` call never emits (the helix
    confound cannot recur); with no resolved session nothing is emitted and the miss is
    counted (`used_no_session`) for agent/MCP calls — the newest ring is never used. `match`
    maps the session's delivered set (`delivered_in_session`) to the keys this call used;
    each key emits ONE event pointing back (`ref_query_id`) to its delivered event, to the
    file of that event's scope (a global memory's use goes to the global file, d8e). A call
    that has its own query.log row and events (a context call) passes its `query_id` and
    `channel`, so every event of the call shares them (R4); a call with neither (`memory
    get`, `focus note`) mints an id, and the event carries the delivered event's channel.
    `exclude_query_id` leaves that call's own deliveries out of the lookup (#s1)."""
    if invocation == "hook":
        return []
    if not session:
        if invocation in ("agent", "mcp"):
            _log_used_lookup(root, evidence=evidence, body=body, session=None,
                             used_no_session=True)
        return []
    # Task U1 L291 (4) B4: the session's held_out rows are looked up too, so a withheld item the
    # agent fetches anyway gets its used event (pointing at the held_out row); without it the
    # held-out arm could never be `caused`, and the loss is unrecoverable after the fact.
    delivered = delivered_in_session(session, root=root, global_root=global_root,
                                     exclude_query_id=exclude_query_id, include_held=True)
    if delivered.cap_hits:
        _log_used_lookup(root, evidence=evidence, body=body, session=session,
                         cap_hits=delivered.cap_hits)
    keys = match(delivered)
    if not keys:
        return []
    qid = query_id or uuid.uuid4().hex
    events = []
    for key in dict.fromkeys(keys):
        d = delivered[key]
        lag = (turn - d["turn"]) if isinstance(turn, int) and isinstance(d.get("turn"), int) \
            else None
        events.append({"session": session, "turn": turn, "query_id": qid,
                       "channel": channel or d.get("channel"), "invocation": invocation,
                       "name": d.get("name"), "entity_id": d.get("entity_id"),
                       "kind": d.get("kind"), "scope": d.get("scope") or "project",
                       "partition": d.get("partition"), "stage": "used",
                       "arm": FIXED_ARM, "policy": FIXED_POLICY,
                       "evidence": evidence, "ref_query_id": d.get("query_id"),
                       "lag_turns": lag})
    return events


def context_used_keys(ref: str, delivered_here: "list[dict]", delivered: "dict"
                      ) -> "list[tuple]":
    """R12 `context_by_name`: the call's `ref`, stripped, equals a delivered name exactly
    (case-sensitive) AND this context call delivered an item of that name and kind — its
    anchor, or (for `kind=memory`) the memory body it attached to a concept/doc/code anchor.
    `delivered` is the session's set WITHOUT this call's own `query_id` (spec rev round 13,
    21.1 r1 #s1): any other call's delivery counts, an earlier context call's included."""
    ref = (ref or "").strip()
    here = {(it.get("name"), event_kind(it.get("catalog_kind"), it.get("mtype")))
            for it in delivered_here}
    return [key for key in delivered
            if key[0] == ref and (key[0], key[1]) in here and key[2] == "project"]


class DeliveredSet(dict):
    """`delivered_in_session`'s answer: `(name, kind, scope) -> event`, plus
    what the bounded read cost (`bytes_read`) and whether a file was cut at the
    cap (`cap_hits`), so the caller can count the under-count."""
    bytes_read: int = 0
    cap_hits: int = 0


def _lines_backwards(path: Path, cap: int) -> "tuple[list[bytes], int, bool]":
    """Complete lines of `path`, NEWEST first, read backwards in 64 KB blocks
    and stopping at `cap` bytes. Returns (lines, bytes_read, capped)."""
    out: list[bytes] = []
    read = 0
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        pos = f.tell()
        carry = b""
        while pos > 0 and read < cap:
            n = min(_DELIVERED_BLOCK, pos, cap - read)
            pos -= n
            f.seek(pos)
            chunk = f.read(n)
            read += n
            buf = chunk + carry
            parts = buf.split(b"\n")
            carry = parts[0]                 # possibly partial: completed next round
            for ln in reversed(parts[1:]):
                if ln.strip():
                    out.append(ln)
        capped = pos > 0
        if not capped and carry.strip():
            out.append(carry)                # the file's first line, complete
    return out, read, capped


def _held_ref_key(ev: dict, qid) -> tuple:
    """A held_out row's identity as a `used` event names it: (its query id, name, kind,
    scope)."""
    return (qid, ev.get("name"), ev.get("kind"), ev.get("scope") or "project")


def hold_out_arm(rows: "list") -> "typing.Callable[[object], str | None]":
    """THE rule for which recall-event rows belong to task U1's hold-out arm, shared by
    `--agent-usage`'s fold and its lifetime line (bug-732: the lifetime line, added by 33.2 D4,
    counted every row, so held_out rows moved a line AC-8 says they never move). Returns a
    function of one row: `"held_out"` for a `held_out` row (AC-8: a withheld item reached no
    payload), `"held_used"` for a `used` event whose `ref_query_id` names a `held_out` row among
    `rows` (L291 (4) B4: the agent fetched a withheld item), else None."""
    refs = {_held_ref_key(ev, ev.get("query_id")) for ev in rows
            if isinstance(ev, dict) and ev.get("stage") == "held_out"}

    def arm(ev: object) -> "str | None":
        if not isinstance(ev, dict):
            return None
        if ev.get("stage") == "held_out":
            return "held_out"
        if ev.get("stage") == "used" and _held_ref_key(ev, ev.get("ref_query_id")) in refs:
            return "held_used"
        return None
    return arm


def hold_out_counts(units: "list") -> "dict[str, int]":
    """The hold-out arm's rows of the recall-events class, `{"held_out": n, "held_used": m}`
    (zero arms left out), over `retention.class_units`' units: the lifetime line of
    `--agent-usage` (33.2 D4) keeps them out of its count and says them on their own lines
    (U1 AC-8, L291 (4) B4; bug-732). Raw rows go through `hold_out_arm` whole; rolled rows by
    their D4 key's `stage`. A rolled `used` event of a withheld item cannot be told apart (the
    key carries no `ref_query_id`), so it stays in the count, as a removed segment is in no
    fold either."""
    arms: "dict[str, int]" = {}
    rolled = sum(int(r.get("rows") or 0) for u in units for r in u.rollup_rows
                 if isinstance(r.get("key"), dict) and r["key"].get("stage") == "held_out")
    if rolled:
        arms["held_out"] = rolled
    raw = [r for u in units for r in u.tail()[0]]
    arm_of = hold_out_arm(raw)
    for r in raw:
        a = arm_of(r)
        if a:
            arms[a] = arms.get(a, 0) + 1
    return arms


def delivered_in_session(session: "str | None", *, root: Path,
                         global_root: "Path | None" = None,
                         exclude_query_id: "str | None" = None,
                         include_held: bool = False) -> DeliveredSet:
    """R12's lookup: the `delivered` events of `session`, newest per
    `(name, kind, scope)`, from `root`'s and the global root's
    `recall-events.jsonl`, read BACKWARDS from the end and capped at 4 MB per
    file. A delivery older than the cap is not found — an under-count, the safe
    direction for a never-decaying counter — and the cut is counted
    (`cap_hits`). Events with a null session are in no set; `precompact`
    deliveries are excluded until 19.5 R1 decides whether PreCompact stdout
    reaches the agent (d5d). Runs only on the explicit `used` calls.
    `include_held` (task U1 L291 (4) B4) adds the session's `held_out` rows, newest per key
    across both stages, for `used_events`; the default set stays deliveries only."""
    found = DeliveredSet()
    if not session:
        return found
    groot = Path(global_root) if global_root is not None else _global_root_default()
    seen_paths = set()
    from refmatrix import jsonl_ledger
    for base in (Path(root), groot):
        p = base / EVENTS_NAME
        try:
            key_path = p.resolve()
        except OSError:
            key_path = p
        if key_path in seen_paths:
            continue
        # Task 33.2 D5: the class, newest file first; the 4 MB backward cap continues into the
        # newest segment (a close cuts the live file, never the session's deliveries)
        try:
            files = jsonl_ledger.class_files(p)
        except (OSError, ValueError) as e:
            print(f"rmx: delivered-set read failed for {p}: {e}", file=sys.stderr)
            continue
        if not files:
            continue
        seen_paths.add(key_path)
        lines: "list[bytes]" = []
        left = DELIVERED_CAP_BYTES
        capped = False
        try:
            for f in reversed(files):
                if left <= 0:
                    capped = True
                    break
                got, nread, cut = _lines_backwards(f, left)
                lines += got
                left -= nread
                found.bytes_read += nread
                if cut:
                    capped = True
                    break
        except FileNotFoundError:
            # a segment archived or a split finished between the listing and the read: the
            # class is listed again, once (D5)
            lines, left, capped = [], DELIVERED_CAP_BYTES, False
            try:
                for f in reversed(jsonl_ledger.class_files(p)):
                    if left <= 0:
                        capped = True
                        break
                    got, nread, cut = _lines_backwards(f, left)
                    lines += got
                    left -= nread
                    if cut:
                        capped = True
                        break
            except OSError as e:
                print(f"rmx: delivered-set read failed for {p}: {e}", file=sys.stderr)
                continue
        except OSError as e:
            print(f"rmx: delivered-set read failed for {p}: {e}", file=sys.stderr)
            continue
        found.cap_hits += int(capped)
        for ln in lines:
            try:
                ev = json.loads(ln)
            except ValueError:
                continue                     # counted by the report, not here
            stages = ("delivered", "held_out") if include_held else ("delivered",)
            if not isinstance(ev, dict) or ev.get("stage") not in stages:
                continue
            if ev.get("session") != session or ev.get("channel") == "precompact":
                continue
            if exclude_query_id is not None and ev.get("query_id") == exclude_query_id:
                continue                     # the asking call's own delivery (r1 #s1)
            key = (ev.get("name"), ev.get("kind"), ev.get("scope") or "project")
            if key not in found:             # newest first: keep the first seen
                found[key] = ev
    return found


# ---- R5: the ONE row classifier ----------------------------------------------

@functools.lru_cache(maxsize=4096)
def _realpath_of_absolute(p: str) -> str:
    return os.path.realpath(p)


def norm_path(p: "str | Path | None") -> "str | None":
    """THE spelling of a filesystem place for every log that keys on a path: `realpath`, so
    macOS's `/tmp` -> `/private/tmp` (and `/var` -> `/private/var`) symlinks, and any other,
    collapse to one string whichever spelling the writer or the reader was handed. The
    query.log / event classifier (`_test_base`) and the pointer-error log's scope
    (`stm.scope_key`) both call it.

    Converged 21.1 ch-bsd r1 #s3 (2026-10-19): the classifier had its own `_norm_tmp` fold
    and the pointer-error log stamped `os.path.abspath`, so one store had two scopes there
    (`/tmp/x` vs `/private/tmp/x`, probe1). Cached: a report classifies every row of a log
    whose paths repeat, and `realpath` costs an lstat per component.

    An empty or null path is NO place: None, never the cwd (`abspath("")` is the cwd, and the
    cache then pinned the first caller's cwd for the life of the process -- a `root: null`
    pointer-error row was attributed to whichever store read it, 21.1 ch-bsd r2 #m3,
    2026-10-19). Only ABSOLUTE spellings are cached; a relative one is made absolute against
    the caller's cwd first, every call."""
    if p is None or not str(p).strip():
        return None
    return _realpath_of_absolute(os.path.abspath(str(p)))


def _tmp_root() -> str:
    return norm_path("/tmp")


def _test_base(p: "str | Path | None") -> "str | None":
    """R5's test base of a path: up to and including the `pytest-<N>` component
    that follows a `pytest-of-<user>` component; else, under `/tmp` (either
    spelling: the path is `norm_path`-ed), the first component below it when it
    starts with `rmx-` (23.0's sandbox root); else None (a live tree)."""
    if not p:
        return None
    s = norm_path(p)
    if s is None:
        return None
    parts = Path(s).parts
    for i, comp in enumerate(parts[:-1]):
        if comp.startswith("pytest-of-") and parts[i + 1].startswith("pytest-"):
            return str(Path(*parts[: i + 2]))
    tmp = Path(_tmp_root()).parts
    n = len(tmp)
    if len(parts) > n and parts[:n] == tmp and parts[n].startswith("rmx-"):
        return str(Path(*parts[: n + 1]))
    return None


ROW_CLASSES = ("attributed", "test_artifact", "legacy_fixture", "legacy_unattributed",
               "malformed")


def row_provenance(row: dict, *, reader_root: "Path | None" = None,
                   source: "typing.Literal['query_log', 'events']" = "query_log") -> str:
    """Classify one `query.log` row or `recall-events.jsonl` event (task 21.1
    R5, d8d, d9g). EVERY reader of those two logs calls this; no reader keeps
    its own copy, and no reader decides `malformed` itself. First match wins:

    0. `malformed` (`source="events"` only): a required field missing, `v`
       not 1, a channel outside the enum, or a `ts` not in R10's UTC form;
    1. `test_artifact`: the row's KEY PATH (`root`, else `cwd`) has a test
       base that differs from the reader's. Keyed on `root` (round-3 #s-3): one
       test run has two test bases — the sandbox store roots under
       `/tmp/rmx-*` and pytest's `tmp_path` — and the root is the store the row
       was written for. A row with NO test base is never a test artifact;
    2. `legacy_fixture`: no `cwd`/`root`, `kind == "grep"` and `body` exactly
       `alpha|beta` (the 235 fixture rows in the global store, 2026-10-14);
    3. `legacy_unattributed`: any other row with neither `cwd` nor `root`;
    4. `attributed`.
    `reader_root=None` is a LIVE reader (no test base)."""
    if source == "events":
        if not isinstance(row, dict) or any(row.get(k) is None for k in _EVENT_REQUIRED):
            return "malformed"
        if row.get("v") != 1 or row.get("channel") not in RECALL_CHANNELS:
            return "malformed"
        if not isinstance(row.get("ts"), str) or not _EVENT_TS_RE.match(row["ts"]):
            return "malformed"
    key = row.get("root") or row.get("cwd")
    if key:
        base = _test_base(key)
        if base is not None and base != _test_base(reader_root):
            return "test_artifact"
    if not row.get("cwd") and not row.get("root"):
        if row.get("kind") == "grep" and row.get("body") == "alpha|beta":
            return "legacy_fixture"
        return "legacy_unattributed"
    return "attributed"


def is_test_artifact_row(row: dict, *, reader_root: "Path | None" = None,
                         source: "typing.Literal['query_log', 'events']" = "query_log"
                         ) -> bool:
    """`row_provenance(...) == "test_artifact"` and nothing else (23.0 AC-4
    calls it as `is_test_artifact_row(row)` on live rows)."""
    return row_provenance(row, reader_root=reader_root, source=source) == "test_artifact"


# ---- R7: `rmx telemetry --agent-usage` ------------------------------------------

def _read_jsonl_counted(path: Path) -> "tuple[list[dict], int]":
    """Every parseable object row of a JSONL file, plus the count of lines that
    did not parse — counted and printed by the report, never skipped silently."""
    from refmatrix import jsonl_ledger
    # Task 33.2 D5: a telemetry ledger is read as its class (segments, then the live file); a
    # file with no segments reads as itself
    data = jsonl_ledger.read_class_bytes(path)
    return _parse_jsonl_counted(data.decode("utf-8", errors="replace"))


def _parse_jsonl_counted(text: str) -> "tuple[list[dict], int]":
    """`_read_jsonl_counted` over text already read (a caller that reads a log's tail, bug-570)."""
    rows: list[dict] = []
    bad = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(r, dict):
            rows.append(r)
        else:
            bad += 1
    return rows, bad


def _in_window(ts: "str | None", since: "str | None", until: "str | None") -> bool:
    """ISO-prefix window: `since` inclusive, `until` exclusive."""
    t = str(ts or "")
    if since and t < since:
        return False
    if until and t >= until:
        return False
    return True


def _pcts(vals: "list[int]") -> "tuple[int, int]":
    if not vals:
        return 0, 0
    s = sorted(vals)
    return (s[min(len(s) - 1, int(0.50 * len(s)))],
            s[min(len(s) - 1, int(0.95 * len(s)))])


def _lat(rows: "list[dict]") -> str:
    p50, p95 = _pcts([r["latency_ms"] for r in rows
                      if isinstance(r.get("latency_ms"), int)])
    return f"p50={p50}ms p95={p95}ms"


def agent_usage_report(root: Path, *, since: "str | None" = None,
                       until: "str | None" = None, include_internal: bool = False,
                       by_session: bool = False,
                       expired_reads: "int | str | None" = None) -> "list[str]":
    """How the agent used rmx context / grep / recall, from ONE store's
    `query.log`, `cli.log` and `recall-events.jsonl` (task 21.1 R7).

    Every row is classified by `row_provenance` with `reader_root` = this root:
    `attributed` and `legacy_unattributed` rows are counted, `test_artifact`
    and `legacy_fixture` rows are not, and all three non-attributed counts are
    printed (R5's totals rule), so nothing is silently included or dropped.
    `invocation=internal` rows (eval harnesses) are excluded unless
    `include_internal`. A `cli.log` command is counted once (its `phase=start`
    intent row is not a call). `expired_reads` is the daemon's dropped-read
    count from `_op_stats`, or the reason it is unavailable — never a 0 for a
    daemon that did not answer."""
    root = Path(root)
    out: list[str] = [f"agent usage · window {since or '-'} .. {until or '-'} "
                      f"(since inclusive, until exclusive)"]
    qrows, q_bad = _read_jsonl_counted(root / LOG_NAME)
    counts = Counter()
    kept: list[dict] = []
    internal = 0
    for r in qrows:
        if not _in_window(r.get("ts"), since, until):
            continue
        cls = row_provenance(r, reader_root=root)
        counts[cls] += 1
        if cls not in ("attributed", "legacy_unattributed"):
            continue
        if not include_internal and (r.get("invocation") or "unknown") == "internal":
            internal += 1
            continue
        kept.append(r)
    out.append(f"excluded_test_rows={counts['test_artifact']} "
               f"legacy_fixture_rows={counts['legacy_fixture']} "
               f"legacy_unattributed={counts['legacy_unattributed']}")
    out.append(f"query.log: counted={len(kept)} unparseable={q_bad} "
               f"internal_excluded={internal}")

    def _route(r: dict) -> str:
        return r.get("source") or "?"

    ctx = [r for r in kept if r.get("kind") == "context"]
    grp = [r for r in kept if r.get("kind") == "grep"]
    rec_all = [r for r in kept if r.get("kind") == "recall"]
    # 21.1 r1 #b1: a recall row without its channel flags is a writer defect --
    # counted on its own line and left out of every channel group, never guessed.
    rec = [r for r in rec_all if channel_of_row(r) is not None]
    unflagged = len(rec_all) - len(rec)

    out.append("totals:")
    for name, rows in sorted(Counter(_route(r) for r in ctx).items()):
        out.append(f"  context {name}: {rows}")
    for name, rows in sorted(Counter(_route(r) for r in grp).items()):
        out.append(f"  grep {name}: {rows}")
    out.append(f"  memory_recall rows: {len(rec_all)}")
    out.append(f"  recall_unflagged={unflagged}")

    out.append("by invocation:")
    invs = sorted({r.get("invocation") or "unknown" for r in ctx + grp + rec})
    for inv in invs:
        out.append(f"  invocation={inv}")
        mine = [r for r in ctx + grp + rec if (r.get("invocation") or "unknown") == inv]
        groups: dict[str, list[dict]] = {}
        for r in mine:
            if r.get("kind") == "context":
                groups.setdefault(f"context {_route(r)}", []).append(r)
            elif r.get("kind") == "grep":
                groups.setdefault(f"grep {_route(r)}", []).append(r)
                ab = r.get("answered_by") or "unknown"
                groups.setdefault(f"grep {_route(r)} answered_by={ab}", []).append(r)
            else:
                groups.setdefault(f"memory_recall {channel_of_row(r)}", []).append(r)
        for label in sorted(groups):
            out.append(f"    {label}: {len(groups[label])} {_lat(groups[label])}")

    # R7 / round-8 #nm-5: per recall channel and for context, the count of each
    # outcome, so a skipped prompt never reads as "recall ran and delivered 0".
    out.append("outcomes:")
    by_channel: dict[str, Counter] = {}
    for r in rec + ctx:
        by_channel.setdefault(channel_of_row(r), Counter())[_outcome_of(r)] += 1
    for ch in sorted(by_channel):
        c = by_channel[ch]
        extra = "".join(f" {k}={c[k]}" for k in ("empty", "consumer-closed") if c.get(k))
        out.append(f"  {ch}: ok={c['ok']} skipped_budget={c['skipped_budget']} "
                   f"error={c['error']}{extra}")
    invalid = sum(1 for r in kept if str(r.get("error") or "").startswith("outcome-invalid:"))
    if invalid:
        out.append(f"outcome-invalid={invalid}")
    if expired_reads is None:
        out.append("expired_reads: unavailable (not queried)")
    else:
        out.append(f"expired_reads: {expired_reads}")

    # R12's lookup counters, from the `used-lookup` rows the used emitters write.
    lookups = [r for r in kept if r.get("kind") == "used-lookup"]
    out.append(f"used_lookup_cap_hits={sum(int(r.get('cap_hits') or 0) for r in lookups)} "
               f"used_no_session={sum(1 for r in lookups if r.get('used_no_session'))}")

    # cli.log: one count per command (phase=start intent rows excluded), per R11
    # channel, and only for calls query.log does not already hold (bug-196, T0.8
    # R8.1 + R8.2, ruling L130, 2026-11-15). The single `commands=<n>` total this
    # replaced summed 210 hook calls with the 34 agent recalls and, on a post-21.1
    # store, counted every paired call a second time.
    crows, c_bad = _read_jsonl_counted(root / CLI_LOG_NAME)
    c_test = 0
    c_internal = 0
    cli_recalls: list[dict] = []
    for r in crows:
        if r.get("phase") == "start" or not _in_window(r.get("ts"), since, until):
            continue
        if row_provenance(r, reader_root=root) == "test_artifact":
            c_test += 1
            continue
        if cli_recall_channel(r) is None:
            continue
        if not include_internal and (r.get("source") or "unknown") == "internal":
            c_internal += 1
            continue
        cli_recalls.append(r)
    cli_only, paired, c_bad_ts, q_bad_ts = pair_cli_recalls_with_query_log(cli_recalls, rec)
    out.append(f"cli.log: memory_recall end_rows={len(cli_recalls)} "
               f"paired_with_query_log={paired} counted={len(cli_only)} "
               f"ts_unparseable={c_bad_ts} query_ts_unparseable={q_bad_ts} "
               f"internal_excluded={c_internal} excluded_test_rows={c_test} "
               f"unparseable={c_bad}")
    by_cli_channel: "dict[str, Counter]" = {}
    for r in cli_only:
        by_cli_channel.setdefault(cli_recall_channel(r), Counter())[
            r.get("source") or "unknown"] += 1
    for ch in sorted(by_cli_channel):
        c = by_cli_channel[ch]
        invs = " ".join(f"{inv}={c[inv]}" for inv in sorted(c))
        out.append(f"  cli.log memory_recall {ch}: {sum(c.values())} invocation {invs}")

    # recall-events.jsonl, classified by the same function (source="events").
    erows, e_bad = _read_jsonl_counted(root / EVENTS_NAME)
    ecount = Counter()
    folded = Counter()
    held_out = 0
    held_used = 0
    # Task U1 L291 (4) B4: a `used` event pointing (`ref_query_id`) at a `held_out` row is the
    # agent fetching a withheld item; like the held_out row it reached no payload's count, so it
    # is kept out of the fold and said on its own line (`hold_out_arm`, the one rule).
    arm_of = hold_out_arm(erows)
    for ev in erows:
        cls = row_provenance(ev, reader_root=root, source="events")
        ecount[cls] += 1
        if cls == "attributed" and _in_window(ev.get("ts"), since, until):
            arm = arm_of(ev)
            if arm == "held_out":
                # Task U1 AC-8: a withheld item reached no payload. Its rows are counted on
                # their own line, never folded into the counts this report printed before U1.
                held_out += 1
                continue
            if arm == "held_used":
                held_used += 1
                continue
            folded[(ev.get("channel"), ev.get("stage"))] += 1
    out.append(f"recall-events.jsonl: folded={sum(folded.values())} "
               f"malformed={ecount['malformed']} unparseable={e_bad} "
               f"excluded_test_rows={ecount['test_artifact']}")
    for (ch, st), n in sorted(folded.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        out.append(f"  events {ch} {st}: {n}")
    if held_out:
        out.append(f"  events held_out (task U1 hold-out arm, not folded): {held_out}")
    if held_used:
        out.append(f"  events used of held_out rows (task U1 hold-out arm, not folded): "
                   f"{held_used}")

    if by_session:
        out.append("by session:")
        sc = Counter(r.get("session") or "(null)" for r in kept)
        for sess, n in sorted(sc.items(), key=lambda kv: (-kv[1], kv[0])):
            out.append(f"  {sess}: {n} calls")
    out.append("note: stm_events_n counts every ring line until 19.0 R2 stamps "
               "an origin on subagent events.")
    return out


# ---- task 31.5 S0: the per-prompt injection capture ---------------------------------------------
#
# Why (plan-31 task 31.5, release A, 2026-11-15): every prompt pays for `rmx scan-prompt` (up to
# 9,000 B) and the per-prompt recall pack, and the 2026-11-13 pilot could not support a cut: it
# saw only what reached the model. What rmx rendered and then dropped (the byte fit, the token
# stop, an unchanged or cadence-skipped composite) was never logged, and nothing was split by
# block. The capture writes ONE record per hook call, after the payload is printed, holding every
# block with its kind and its state. It is per call, carries text and is bounded and prunable, so
# it is its own file joined by `query_id`, not new fields on the per-item recall-event schema.
#
# Privacy (ruling L133 B1, bug-261): block text echoes prompt terms (the content header lists up
# to eight), so the directory writes its own `.gitignore` (`*`) before EVERY write into it. A
# fleet repo's own ignore rules cannot be relied on, and `rmx save-state --commit` runs
# `git add -A`. The prompt itself is stored only as a sha256.

CAPTURE_DIR = "injection-capture"
CAPTURE_OFF_MARKER = "injection-capture.off"
CAPTURE_MODE_FILE = "injection-capture.mode"
CAPTURE_ENV = "RMX_INJECTION_CAPTURE"
CAPTURE_ERRORS_NAME = "errors.jsonl"
# `full` builds every bundle the token stop skipped; `names` builds nothing extra and records
# later symbol bundles as `not_built` (R0.4 `#r0-4-mode`, ruling L140 M1: both paths ship, the
# choice is a setting in one store, never a release).
CAPTURE_MODES = ("full", "names")
# The release default the pre-release cost band chose (R0.5 `#r0-5-bands`, AC-0.13, measured
# 2026-11-15 on a copy of this project's live catalog, fresh processes, the hook's arguments):
# mode `full` ran `capture_ms` p95 in seconds, far over the 250 ms row, so the default is
# `names`, whose p95 sat in single-digit milliseconds, under 750 ms. The numbers are in
# `workflow/implementation_summaries/task-31.5-s0-capture.md#band`. `full` stays one setting
# away (`injection-capture.mode`).
CAPTURE_DEFAULT_MODE = "names"
CAPTURE_CHANNELS = ("scan_prompt", "prompt_recall", "session_start", "precompact")
CAPTURE_KINDS = ("symbol_named", "content", "symbol_other", "composite", "recall_hit", "marker")
CAPTURE_STATES = ("delivered", "dropped_bytes", "dropped_tokens", "not_built",
                  "suppressed_unchanged", "suppressed_cadence", "delivered_hook_only")
# R0.4: 64 MiB per store across all day files (15 kB per prompt, 30 kB at worst: at least 2,000
# prompts), 42 days (the longest window 21.5 R12 reads), errors.jsonl stops at 1 MiB.
CAPTURE_BOUND_BYTES = 64 * 1024 * 1024
CAPTURE_RETENTION_DAYS = 42
CAPTURE_ERRORS_CAP_BYTES = 1024 * 1024
CAPTURE_RECORD_V = 1
# Room the pruner leaves for the record it is about to append: the record's own length is known
# only once its `pruned` list is, so the pruner aims under the bound by the record's length
# without that list plus this slack, and the append then checks the exact length.
_CAPTURE_PRUNE_SLACK = 4096
_CAPTURE_DAY_RE = re.compile(r"^capture-(\d{8})\.jsonl$")


class CaptureState(typing.NamedTuple):
    """The capture switch as one store and this process's environment set it (R0.4).
    `mode` is `full` / `names` when the capture is on, else None; `off_by` names the switch
    that turned it off; `invalid` describes an unrecognised mode word (the capture is then off,
    and the report line says `invalid mode`)."""
    mode: "str | None"
    off_by: "str | None"
    invalid: "str | None"

    @property
    def on(self) -> bool:
        return self.mode is not None


def capture_state(root: Path) -> CaptureState:
    """Is the capture on in `root`'s store, and in which mode? First match wins:
    `REFMATRIX_NO_TELEMETRY` (no telemetry means no capture), `RMX_INJECTION_CAPTURE=0`, the
    marker file `<root>/injection-capture.off`, then the mode: `RMX_INJECTION_CAPTURE`
    (`full` / `names`), the one word in `<root>/injection-capture.mode`, the release default.
    An unrecognised word, in the variable or the file, turns the capture OFF (fail closed: a
    mistyped setting never captures in a mode nobody chose) and is reported as an invalid
    mode. The first two switches turn off the capture and nothing else (AC-0.18)."""
    if _disabled():
        return CaptureState(None, "REFMATRIX_NO_TELEMETRY", None)
    raw = os.environ.get(CAPTURE_ENV)
    word = (raw or "").strip()
    if word == "0":
        return CaptureState(None, f"{CAPTURE_ENV}=0", None)
    if (Path(root) / CAPTURE_OFF_MARKER).exists():
        return CaptureState(None, CAPTURE_OFF_MARKER, None)
    if word:
        if word.lower() in CAPTURE_MODES:
            return CaptureState(word.lower(), None, None)
        return CaptureState(None, "invalid mode", f"{word!r} in {CAPTURE_ENV}")
    mf = Path(root) / CAPTURE_MODE_FILE
    try:
        fword = mf.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return CaptureState(CAPTURE_DEFAULT_MODE, None, None)
    except (OSError, UnicodeDecodeError) as e:
        return CaptureState(None, "invalid mode",
                            f"{CAPTURE_MODE_FILE} unreadable ({type(e).__name__}: {e})")
    if fword.lower() in CAPTURE_MODES:
        return CaptureState(fword.lower(), None, None)
    return CaptureState(None, "invalid mode", f"{fword!r} in {CAPTURE_MODE_FILE}")


def _utf8(text: str) -> bytes:
    """`text` as UTF-8 for a capture's counts and hashes. `surrogatepass` (bug-276, L178 S1,
    2026-11-15): a lone surrogate reaches the CLI through the hook's JSON envelope
    (`"\\ud800"`), and a strict encode raised UnicodeEncodeError in the capture after the
    payload was printed, so capture-on exited 1 where capture-off exited 0."""
    return text.encode("utf-8", "surrogatepass")


def _sha256_text(text: str) -> str:
    import hashlib
    return hashlib.sha256(_utf8(text)).hexdigest()


def _record_line(rec: dict) -> bytes:
    """One record as one JSONL line. UTF-8 text as it is; a record carrying a lone surrogate
    (bug-276) is written ASCII-escaped instead (`\\ud800`), which is valid JSON and
    round-trips, rather than bytes no UTF-8 reader can decode."""
    try:
        return (json.dumps(rec, ensure_ascii=False) + "\n").encode("utf-8")
    except UnicodeEncodeError:
        return (json.dumps(rec) + "\n").encode("ascii")


def capture_block(kind: str, state: str, *, text: "str | None" = None,
                  names: "typing.Iterable[str]" = (), dedup_rows: int = 0, **extra) -> dict:
    """One scan block of a capture record (R0.2): `kind`, `state`, `bytes` and `sha256` of
    `text` when the state stores text (else null), the item `names` it carries, the rows the
    cross-section dedup removed from it (`dedup_rows`, counted, never stored) and `text`. An
    unknown kind or state is a caller bug and raises."""
    if kind not in CAPTURE_KINDS:
        raise ValueError(f"capture_block: unknown kind {kind!r}")
    if state not in CAPTURE_STATES:
        raise ValueError(f"capture_block: unknown state {state!r}")
    b = {"kind": kind, "state": state,
         "bytes": len(_utf8(text)) if text is not None else None,
         "sha256": _sha256_text(text) if text is not None else None,
         "names": list(names), "dedup_rows": int(dedup_rows), "text": text}
    b.update(extra)
    return b


def capture_hit(*, state: str, name: str, rank: int, mtype: "str | None", scope: str,
                hook_bytes: "int | None", content: "str | None") -> dict:
    """One `recall_hit` block (R0.2): the hit's identity, its hook line's bytes (newline
    included) and its body's bytes and sha256, from the memory's content. No body text is
    stored: a memory body is addressable by name."""
    if state not in ("delivered", "delivered_hook_only", "dropped_bytes"):
        raise ValueError(f"capture_hit: a recall hit cannot be {state!r}")
    body = str(content) if content else None
    return {"kind": "recall_hit", "state": state, "name": name, "rank": int(rank),
            "mtype": mtype, "scope": scope or "project", "hook_bytes": hook_bytes,
            "body_bytes": len(_utf8(body)) if body is not None else None,
            "body_sha256": _sha256_text(body) if body is not None else None,
            "names": [name]}


def _capture_say(msg: str) -> None:
    """One stderr line for callers that keep stderr. The generated scan hook discards stderr
    (`2>/dev/null`), so every failure is ALSO counted in errors.jsonl where it can be, and a
    directory that cannot be written shows as missing coverage on the report line (R0.6)."""
    print(f"rmx: injection capture: {msg}", file=sys.stderr)


def _capture_ignore(d: Path) -> bool:
    """`injection-capture/.gitignore` (`*`) exists, created when absent, checked before EVERY
    write into the directory (ruling L140 M3): a check made only when the directory is created
    would leave a hand-made directory, or one left by a crash between the mkdir and the write,
    written into unprotected. One stat per call. False (and said) when it cannot be made: then
    nothing is written into the directory."""
    g = d / ".gitignore"
    try:
        os.stat(g)
        return True
    except FileNotFoundError:
        pass
    except OSError as e:
        _capture_say(f"{g} unreadable ({type(e).__name__}: {e}); nothing written")
        return False
    try:
        fd = os.open(str(g), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return True                    # a parallel hook process made it first
    except OSError as e:
        _capture_say(f"cannot create {g} ({type(e).__name__}: {e}); nothing written")
        return False
    try:
        os.write(fd, b"*\n")
    except OSError as e:
        _capture_say(f"cannot write {g} ({type(e).__name__}: {e}); nothing written")
        return False
    finally:
        os.close(fd)
    return True


def _capture_error(d: Path, *, reason: str, channel: str, query_id: "str | None",
                   exc: "BaseException | None" = None) -> None:
    """One `errors.jsonl` line per failed or skipped append (R0.4): ts, query_id, channel,
    reason and the error's class and message. No payload text. Said on stderr too; stops
    growing at 1 MiB (said, never silently)."""
    err = f"{type(exc).__name__}: {exc}" if exc is not None else None
    _capture_say(f"{reason} for query {query_id}" + (f" ({err})" if err else ""))
    if not _capture_ignore(d):
        return
    p = d / CAPTURE_ERRORS_NAME
    try:
        size = os.stat(p).st_size
    except FileNotFoundError:
        size = 0
    except OSError as e:
        _capture_say(f"{p} unreadable ({type(e).__name__}: {e}); {reason} not counted")
        return
    if size >= CAPTURE_ERRORS_CAP_BYTES:
        _capture_say(f"{p} is at its {CAPTURE_ERRORS_CAP_BYTES} B cap; {reason} not counted")
        return
    line = (json.dumps({"ts": event_ts(), "query_id": query_id, "channel": channel,
                        "reason": reason, "error": err}) + "\n").encode("utf-8")
    try:
        fd = os.open(str(p), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    except OSError as e:
        _capture_say(f"cannot append to {p} ({type(e).__name__}: {e}); {reason} not counted")
        return
    try:
        os.write(fd, line)
    except OSError as e:
        _capture_say(f"cannot append to {p} ({type(e).__name__}: {e}); {reason} not counted")
    finally:
        os.close(fd)


def _capture_day_files(d: Path) -> "tuple[list[tuple[str, Path]], OSError | None]":
    """(yyyymmdd, path) of every day file the directory LISTS, oldest first, and the error
    when it cannot be listed. A listed name may already be gone: two hook processes prune in
    parallel. An absent directory lists nothing; any other listing failure (a directory at
    0o300: writable, not readable; bug-276) is returned for the caller to count, never raised:
    it made scan-prompt and `rmx telemetry --context` exit 1."""
    out = []
    try:
        names = os.listdir(d)
    except FileNotFoundError:
        return [], None
    except OSError as e:
        return [], e
    for n in names:
        m = _CAPTURE_DAY_RE.match(n)
        if m:
            out.append((m.group(1), d / n))
    return sorted(out), None


def _capture_prune(d: Path, today: str, *, reserve: int, channel: str,
                   query_id: "str | None") -> "tuple[list[str], int]":
    """R0.4's write-time retention and bound, before the append: remove every earlier day file
    older than 42 days, then the oldest earlier day files while the total plus `reserve` (the
    record about to be appended) exceeds 64 MiB. The current day's file is never removed.
    Returns the names removed and the bytes of the day files left.

    A listed file whose stat or unlink says it does not exist was removed by the other hook
    process of the same prompt: not an error, not listed, not counted (AC-0.9). Any other
    stat or unlink failure is counted in errors.jsonl (`prune_failed`). A file whose unlink
    failed stays in the total with its size, so it still holds the bound. A file whose STAT
    failed has no known size: it stays listed (and can still be pruned by age or by the
    bound) but adds 0 bytes to the total (ch-bsd 315 r1 M6: the docstring said "kept in the
    total"; the size is unknowable, so the docstring now says what the code does).

    A directory that cannot be listed is counted once (`list_failed`): nothing is pruned and
    the bound is not checked against files it cannot see."""
    import datetime as _dt
    cutoff = (_dt.datetime.strptime(today, "%Y%m%d")
              - _dt.timedelta(days=CAPTURE_RETENTION_DAYS)).strftime("%Y%m%d")
    present: "list[tuple[str, Path, int]]" = []
    listed, list_err = _capture_day_files(d)
    if list_err is not None:
        _capture_error(d, reason="list_failed", channel=channel, query_id=query_id,
                       exc=list_err)
    for day, p in listed:
        try:
            size = os.stat(p).st_size
        except FileNotFoundError:
            continue                     # listed, then gone: the other process pruned it
        except OSError as e:
            _capture_error(d, reason="prune_failed", channel=channel, query_id=query_id,
                           exc=e)
            size = 0
        present.append((day, p, size))
    pruned: "list[str]" = []

    def _remove(p: Path) -> bool:
        try:
            os.unlink(p)
        except FileNotFoundError:
            return True                  # removed by the other process meanwhile
        except OSError as e:
            _capture_error(d, reason="prune_failed", channel=channel, query_id=query_id,
                           exc=e)
            return False
        pruned.append(p.name)
        return True

    kept: "list[tuple[str, Path, int]]" = []
    for day, p, size in present:
        if day != today and day < cutoff and _remove(p):
            continue
        kept.append((day, p, size))
    total = sum(size for _d, _p, size in kept)
    survivors: "list[tuple[str, Path, int]]" = []
    for day, p, size in kept:            # oldest first
        if day != today and total + reserve > CAPTURE_BOUND_BYTES and _remove(p):
            total -= size
            continue
        survivors.append((day, p, size))
    return pruned, sum(size for _d, _p, size in survivors)


def write_capture(root: Path, *, channel: str, query_id: "str | None",
                  blocks: "list[dict] | typing.Callable[[], list[dict]]",
                  blocks_error: "str | None" = None, **fields) -> "dict | None":
    """THE capture writer's entry point, at both call sites (scan-prompt, the recall pack):
    ONE guard around the whole capture, so no failure of any class changes the call's exit
    status (bug-276, L178 S1, 2026-11-15). The writer caught only OSError, and a lone
    surrogate in the prompt (UnicodeEncodeError) or an unlistable directory made the hook
    exit 1 after its payload was printed; the three recall `--pack` hooks keep their exit
    status. Any exception here becomes ONE `capture_failed` line in errors.jsonl (where the
    directory can hold it) and one stderr line, and the record is not written.

    `blocks` may be a callable so the blocks are built inside the guard (the recall route
    renders them from the pack); `blocks_error` is a producer's own capture failure, already
    caught where it happened (scan-prompt assembles its blocks before the print, inside
    `scan_prompt`), recorded the same way. `fields` are `_write_capture`'s."""
    d = Path(root) / CAPTURE_DIR
    try:
        if blocks_error is not None:
            raise RuntimeError(f"capture blocks not built: {blocks_error}")
        built = blocks() if callable(blocks) else blocks
        return _write_capture(root, channel=channel, query_id=query_id, blocks=built,
                              **fields)
    except Exception as e:  # noqa: BLE001 -- bug-276: counted and said, never raised
        try:
            if d.is_dir():
                _capture_error(d, reason="capture_failed", channel=channel,
                               query_id=query_id, exc=e)
            else:
                _capture_say(f"capture_failed for query {query_id} "
                             f"({type(e).__name__}: {e}); no capture dir to count it in")
        except Exception as e2:  # noqa: BLE001 -- the count failed too: said, the exit kept
            print(f"rmx: injection capture: capture_failed for query {query_id} "
                  f"({type(e).__name__}); counting it failed too ({type(e2).__name__})",
                  file=sys.stderr)
        return None


def _write_capture(root: Path, *, channel: str, invocation: str, session: "str | None",
                   query_id: "str | None", prompt: "str | None", budget_bytes: "int | None",
                   max_tokens: "int | None", payload: "bytes | None", mode: str,
                   blocks: "list[dict]", capture_built: int = 0, build_ms: float = 0.0,
                   composite_error: "str | None" = None, stm_error: "str | None" = None,
                   t0: "float | None" = None, now: "float | None" = None) -> "dict | None":
    """THE capture writer (R0.2, R0.4): one JSON line per hook call, appended to
    `<root>/injection-capture/capture-<UTC yyyymmdd>.jsonl` AFTER the payload was printed.
    Returns the record written, or None when none was (each such case is said on stderr and
    counted in errors.jsonl where the directory can hold it). Never raises on an I/O failure:
    a failed capture changes neither the payload nor the exit status (AC-0.10).

    `payload` is the exact bytes the command wrote (None when it wrote nothing); `blocks` come
    from `capture_block` / `capture_hit` in render order (`i` is assigned here); `build_ms` is
    the time the producer spent on capture-only work (the bundles the token stop skipped) and
    `t0` (`time.perf_counter()`) the instant the caller began the capture after its print, so
    `capture_ms` is the wall time the capture added before the command exits. The prompt is
    stored as sha256 and length only."""
    if channel not in CAPTURE_CHANNELS:
        raise ValueError(f"write_capture: {channel!r} is not a capture channel")
    if mode not in CAPTURE_MODES:
        raise ValueError(f"write_capture: unknown capture mode {mode!r}")
    import hashlib
    from refmatrix import __version__
    t_start = time.perf_counter() if t0 is None else t0
    now_s = time.time() if now is None else float(now)
    today = time.strftime("%Y%m%d", time.gmtime(now_s))
    root = Path(root)
    d = root / CAPTURE_DIR
    if not root.is_dir():
        _capture_say(f"no store at {root}; record for query {query_id} not written")
        return None
    try:
        d.mkdir(exist_ok=True)
    except OSError as e:
        _capture_say(f"cannot create {d} ({type(e).__name__}: {e}); record for query "
                     f"{query_id} not written")
        return None
    if not _capture_ignore(d):
        return None
    out = payload if payload is not None else b""
    rec: "dict[str, Any]" = {
        "v": CAPTURE_RECORD_V, "ts": event_ts(now_s), "rmx_version": __version__,
        "channel": channel, "invocation": invocation, "session": session,
        "query_id": query_id,
        "prompt_sha256": (hashlib.sha256(_utf8(prompt)).hexdigest()
                          if prompt else None),
        "prompt_chars": len(prompt) if prompt else 0,
        "budget_bytes": budget_bytes, "max_tokens": max_tokens,
        "payload_sha256": hashlib.sha256(out).hexdigest(), "payload_bytes": len(out),
        "capture_mode": mode, "capture_ms": None, "capture_built": int(capture_built),
        "pruned": [], "composite_error": composite_error, "stm_error": stm_error,
        "blocks": [{"i": i, **b} for i, b in enumerate(blocks)],
    }
    estimate = len(_record_line(rec)) + _CAPTURE_PRUNE_SLACK
    pruned, total = _capture_prune(d, today, reserve=estimate, channel=channel,
                                   query_id=query_id)
    rec["pruned"] = pruned
    rec["capture_ms"] = round(float(build_ms) + (time.perf_counter() - t_start) * 1000.0, 1)
    line = _record_line(rec)
    if total + len(line) > CAPTURE_BOUND_BYTES:
        # The hard stop within a day (R0.4): only the current day's file is left and it is
        # at the bound, so no record is appended until the next UTC day.
        _capture_error(d, reason="over_bound", channel=channel, query_id=query_id)
        return None
    day_file = d / f"capture-{today}.jsonl"
    try:
        fd = os.open(str(day_file), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    except OSError as e:
        _capture_error(d, reason="append_failed", channel=channel, query_id=query_id, exc=e)
        return None
    try:
        # One write() of one complete line on an O_APPEND descriptor, as the event log does;
        # a regular file takes it whole. A short write is completed, and a line torn by a
        # parallel writer is counted by the reader (`malformed`), never skipped silently.
        view = memoryview(line)
        while view:
            n = os.write(fd, view)
            view = view[n:]
    except OSError as e:
        _capture_error(d, reason="append_failed", channel=channel, query_id=query_id, exc=e)
        return None
    finally:
        os.close(fd)
    return rec


def _capture_channel_of_row(row: dict) -> "str | None":
    """The capture channel a query.log row is, or None: a scan row is `scan_prompt`; a recall
    row is its R11 channel when that is a capture channel."""
    if row.get("kind") == "scan":
        return "scan_prompt"
    if row.get("kind") == "recall":
        ch = channel_of_row(row)
        return ch if ch in CAPTURE_CHANNELS else None
    return None


def capture_report(root: Path, *, since: "str | None" = None) -> dict:
    """What the capture holds and how much of the hook traffic it covers (R0.6), for the ONE
    `capture:` line of `rmx telemetry --context`: the switch state, the day files and their
    bytes, the newest record, and over the report window: captured records against hook calls
    in `query.log` (a hook call is a `query.log` row with `invocation` `hook` on a capture
    channel; a record counts when its `query_id` is one of them), errors by reason from
    errors.jsonl, records with a `composite_error` (bug-256) or an `stm_error` (bug-268), and
    unparseable lines (`malformed`, a line torn by a parallel writer). With `since`, a record
    or error line is in the window when its `query_id` is on a `query.log` row of the window
    (query.log stamps local time, the capture UTC: the join key, not the clock, decides).

    The coverage window starts at the capture's first call (ch-bsd 315 r1 M3, L178): the
    `query.log` row of the earliest call any record joins, in log order, so hook rows written
    before the capture existed are not counted as uncaptured. With no record at all every
    hook row counts, so a capture that never wrote reads `0 captured of N`.

    Never raises on what it reads (bug-276): a directory it cannot list or a file it cannot
    read is named on the line (`unreadable`), and a capped errors.jsonl is named
    (`errors_capped`, M2) so a count that stopped is not read as complete."""
    root = Path(root)
    st = capture_state(root)
    d = root / CAPTURE_DIR
    files, total_bytes, malformed = 0, 0, 0
    unreadable: "list[str]" = []
    records: "list[dict]" = []
    listed, list_err = _capture_day_files(d)
    if list_err is not None:
        unreadable.append(f"{d.name}/ ({type(list_err).__name__})")
    for _day, p in listed:
        try:
            size = os.stat(p).st_size
            with open(p, "rb") as f:
                for raw in f:
                    if not raw.strip():
                        continue
                    try:
                        r = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, ValueError):
                        malformed += 1
                        continue
                    if isinstance(r, dict):
                        records.append(r)
                    else:
                        malformed += 1
            total_bytes += size
            files += 1
        except FileNotFoundError:
            continue                     # pruned by a hook process while this report read
        except OSError as e:
            unreadable.append(f"{p.name} ({type(e).__name__})")
    all_rows = read_query_log(root)
    rec_qids = {r.get("query_id") for r in records}
    start = next((i for i, r in enumerate(all_rows) if r.get("query_id") in rec_qids), 0)
    qrows = [r for r in all_rows if not since or r.get("ts", "") >= since]
    window = {r.get("query_id") for r in qrows} if since else None
    hook_qids = {r.get("query_id") for r in all_rows[start:]
                 if r.get("invocation") == "hook" and _capture_channel_of_row(r)
                 and (window is None or r.get("query_id") in window)}
    in_win = [r for r in records if window is None or r.get("query_id") in window]
    ep = d / CAPTURE_ERRORS_NAME
    try:
        errs, e_bad = _read_jsonl_counted(ep)
        capped = ep.exists() and ep.stat().st_size >= CAPTURE_ERRORS_CAP_BYTES
    except OSError as e:
        errs, e_bad, capped = [], 0, False
        unreadable.append(f"{ep.name} ({type(e).__name__})")
    reasons = Counter(str(e.get("reason")) for e in errs
                      if window is None or e.get("query_id") in window)
    return {
        "on": st.on, "mode": st.mode, "off_by": st.off_by, "invalid": st.invalid,
        "day_files": files, "total_bytes": total_bytes,
        "newest": max((str(r.get("ts")) for r in records if r.get("ts")), default=None),
        "records": len(in_win),
        "captured": len({r.get("query_id") for r in in_win} & hook_qids),
        "hook_calls": len(hook_qids),
        "errors": dict(sorted(reasons.items())),
        "errors_unparseable": e_bad,
        "errors_capped": capped,
        "unreadable": unreadable,
        "composite_errors": sum(1 for r in in_win if r.get("composite_error")),
        "stm_errors": sum(1 for r in in_win if r.get("stm_error")),
        "malformed": malformed,
    }


def capture_line(rep: dict) -> str:
    """`capture_report` as the ONE `capture:` line (R0.6). An off capture says which switch
    turned it off, so an absent count is never read as "no errors" (R0.7); a capped errors
    file says `errors_capped` and an unreadable path says `unreadable` (L178)."""
    if rep["on"]:
        state = f"on (mode {rep['mode']})"
    elif rep["off_by"] == "invalid mode":
        state = f"off (invalid mode: {rep['invalid']})"
    else:
        state = f"off ({rep['off_by']})"
    calls = rep["hook_calls"]
    errs = " ".join(f"{k}={v}" for k, v in rep["errors"].items()) or "none"
    if rep["errors_unparseable"]:
        errs += f" unparseable={rep['errors_unparseable']}"
    if rep["errors_capped"]:
        errs += f" errors_capped (errors.jsonl at its {CAPTURE_ERRORS_CAP_BYTES} B cap)"
    tail = f" · unreadable {', '.join(rep['unreadable'])}" if rep["unreadable"] else ""
    return (f"capture: {state} · {rep['day_files']} day file(s), {rep['total_bytes']:,} B, "
            f"newest {rep['newest'] or 'none'} · {rep['captured']} captured of {calls} hook "
            f"call{'' if calls == 1 else 's'} ({rep['records']} record(s)) · errors {errs} · "
            f"composite_errors={rep['composite_errors']} · stm_errors={rep['stm_errors']} · "
            f"malformed={rep['malformed']}{tail}")


# ---- the `instructions` view (task-I1.b2 #d9; ADR 0007 #telemetry) ----------------------------

def instructions_view(root: Path, *, since: "str | None" = None) -> dict:
    """`rmx telemetry --context`'s `instructions` view over `<store>/instructions/ledger.jsonl`
    (ADR 0007 "the raw view"): one entry per (unit, agent type) with the count by outcome, the
    bytes summed, and the last use (the newest row's `ts`, verbatim), plus the unreadable
    lines, counted by the shared ledger helper (task-I1.b2 #d6), never skipped. `agent_type`
    is None for the main session. A file row (`file:<sha>`) whose hash is a known instruction
    file (`instructions.known_files`) carries that file's name; any other is named by its
    hash. `since` keeps rows whose `ts` is at or after the ISO prefix (the other views' rule).

    Shape (RED's trap 5): {"units": [{"unit", "name", "agent_type", "outcomes", "bytes",
    "last"}], "unreadable_lines": N, "hook_failures": `hook_failures_view` (bsd-i1b3 r1 S4; its
    `rows` is the count)}, plus "error" when the ledger cannot be read and "notes" when a
    known-file listing was incomplete."""
    from refmatrix import instructions, jsonl_ledger
    out: dict = {"units": [], "unreadable_lines": 0,
                 "hook_failures": hook_failures_view(root)}
    p = instructions.ledger_path(root)
    try:
        rows, out["unreadable_lines"] = jsonl_ledger.read(p)
    except OSError as e:
        out["error"] = f"{p}: {type(e).__name__}: {e}"
        return out
    groups: "dict[tuple, dict]" = {}
    for r in rows:
        ts = r.get("ts")
        if since and str(ts or "") < since:
            continue
        key = (str(r.get("unit")), r.get("agent_type") or None)
        g = groups.setdefault(key, {"unit": key[0], "name": None, "agent_type": key[1],
                                    "outcomes": {}, "bytes": 0, "last": None})
        oc = str(r.get("outcome"))
        g["outcomes"][oc] = g["outcomes"].get(oc, 0) + 1
        if isinstance(r.get("bytes"), int) and not isinstance(r.get("bytes"), bool):
            g["bytes"] += r["bytes"]
        if isinstance(ts, str) and (g["last"] is None
                                    or _iso_epoch(ts) >= _iso_epoch(g["last"])):
            g["last"] = ts
    names: "dict[str, str]" = {}
    if any(u.startswith("file:") for u, _a in groups):
        names, notes = instructions.known_files(Path(root).parent)
        if notes:
            out["notes"] = notes
    for g in groups.values():
        g["name"] = names.get(g["unit"]) if g["unit"].startswith("file:") else g["unit"]
    out["units"] = sorted(groups.values(),
                          key=lambda g: (-_iso_epoch(g["last"] or ""), g["unit"],
                                         g["agent_type"] or ""))
    return out


def _iso_epoch(ts: str) -> float:
    """An ISO-8601 `ts` (with or without an offset) as epoch seconds; 0 when unreadable, so an
    unreadable `ts` sorts last instead of failing the view."""
    from refmatrix.instructions import ledger_row_epoch
    # No catch of its own (lead ruling (b), 2026-11-26): `ledger_row_epoch` already returns None
    # for any `ts` it cannot convert (ch-bsd i1b2 r1 #b-1), and it is the only call here.
    t = ledger_row_epoch({"ts": ts})
    return t if t is not None else 0.0


def hook_failures_view(root: Path) -> dict:
    """The counted hook failures (`<store>/hook_failures.jsonl`, task-I1.b3 #d8, #d9) for
    `telemetry --context`: risk 7 names it a loud point beside the SessionStart line, and it did
    not read the file (bsd-i1b3 r1 S4). {"rows", "dispatcher", "capture", "agents" (the
    subagent launch ledger's entries, Q141 / L367), "handoff" (the compaction producers, task
    1k), "report" (the prompt hook commands' stderr lines, CF1), "unreadable_lines", "last" (the newest
    row's time, ISO), "last_cause"}, or {"error"} when the file exists and cannot be read. Every
    row is counted; the report's once-per-count state is not consulted. Split by the report's
    own `instructions._failure_kind` (bsd-0900 M2: one split, so the two surfaces cannot name a
    row differently)."""
    from refmatrix import instructions, jsonl_ledger
    p = Path(root) / instructions.HOOK_FAILURES_REL
    try:
        rows, bad = jsonl_ledger.read_class(p)     # task 33.2 D5: the class
    except OSError as e:
        return {"error": f"{p}: {type(e).__name__}: {e}"}
    counts = {k: 0 for k in instructions.FAILURE_KINDS}
    for r in rows:
        counts[instructions._failure_kind(r)] += 1
    last = rows[-1] if rows else None
    return {"rows": len(rows), **counts, "unreadable_lines": bad,
            "last": instructions._row_ts(last) if last else None,
            "last_cause": instructions._row_cause(last) if last else None}


def instructions_lines(view: dict) -> "list[str]":
    """The `instructions` view as plain lines (RED's trap 6: `click.echo`, never a rich table
    that wraps): a head line with the entry and unreadable counts, then one line per entry:
    the name (or the unit hash), the outcome counts, the bytes, the last use to the minute and
    the agent type when it is not the main session."""
    units = view.get("units") or []
    head = (f"instructions: {len(units)} unit/agent entr{'y' if len(units) == 1 else 'ies'}, "
            f"{view.get('unreadable_lines', 0)} unreadable line(s)")
    if view.get("error"):
        head += f"; {view['error']}"
    out = [head]
    for g in units:
        name = g.get("name") or (g["unit"][:17] if g["unit"].startswith("file:") else g["unit"])
        outcomes = ", ".join(f"{k} {v}" for k, v in sorted(g["outcomes"].items()))
        last = (g.get("last") or "")[:16].replace("T", " ") or "-"
        who = f"  agent {g['agent_type']}" if g.get("agent_type") else ""
        out.append(f"  {name}  {outcomes}  {g['bytes']} B  last {last}{who}")
    hf = view.get("hook_failures")
    if isinstance(hf, dict):
        if hf.get("error"):
            out.append(f"  hook_failures: unreadable: {hf['error']}")
        else:
            # bug-732: every kind the view splits by (`FAILURE_KINDS`), so a kind a later task
            # adds (CF2's `skew`, 24.6's `hook`) is printed and the split sums to the count.
            from refmatrix.instructions import FAILURE_KINDS
            tail = (f", last {hf['last']}: {hf['last_cause']}" if hf.get("last") else "")
            split = ", ".join(f"{k} {hf.get(k, 0)}" for k in FAILURE_KINDS)
            out.append(f"  hook_failures: {hf.get('rows', 0)} ({split}), "
                       f"{hf.get('unreadable_lines', 0)} unreadable line(s){tail}")
    for n in view.get("notes") or []:
        out.append(f"  note: {n}")
    return out
