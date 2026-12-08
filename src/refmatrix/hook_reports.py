"""The prompt-hook reporter (CF1, 0904-CF1; L429, L458, L460; spec `task-cf1-hook-report-surface`
D2): a line a hook command prints on stderr reaches a surface someone reads.

Why. The generated `rmx scan-prompt ... 2>/dev/null || true` discards stderr, and at exit 0 Claude
Code keeps a hook's stderr out of the model's context, so the unmasked `rmx memory recall
--stdin-json ... --pack` and `rmx handoff remind` lose their exit-0 warnings too. Three sightings
(bug-256, bug-268, 0904-B2) each moved ONE line to a record only a status command prints, and the
next author wrote `click.echo(..., err=True)` again. So the rule is held at the COMMAND, not at the
line: `@reported` wraps the click callback of each `REPORTED` command, tees `sys.stderr` for the
call (every write still reaches the real stderr, byte for byte) and `record`s what was printed as
`report` rows of `<store>/hook_failures.jsonl`, the file `instructions.failure_report` says at the
next SessionStart (`rmx hook reports: N report(s) ...`). A line added later anywhere under the
command is recorded too.

Engine module (ADR 0006 L1, L2): stdlib, `envknob`, `instructions` constants and
`telemetry.invocation_source`; no `verbs`, no `cli`.

bug-333 (D4): the writer never rewrites the file: one `O_APPEND` write per row, the wrapper's own
discipline (`hooks._counted`). The rate limit bounds it. The reap and the lock stay plan-33
33.2's, which moves both writers onto `jsonl_ledger` together.
"""
from __future__ import annotations

import functools
import json
import os
import re
import sys
import time
from pathlib import Path

from refmatrix import envknob

# The generated prompt commands this covers (L460: `handoff remind` is in: its one stderr source,
# the envelope parser, records a pointer-error row no surface prints; task 24.6 R8, bug-534:
# `curator status` is in, its spool warnings go to stderr and `_counted` sees no exit-0 line).
# `tests/test_hook_wiring.py::test_every_prompt_hook_command_keeps_its_stderr` walks the render
# against it.
REPORTED = ("scan-prompt", "memory recall", "handoff remind", "curator status")

# A row is skipped when the file's tail holds one with the same hook and key this recently.
EVERY_S_ENV = "RMX_HOOK_REPORT_EVERY_S"
EVERY_S = 3600.0
# At most this many rows from one call (the third carries `more: N`).
MAX_ROWS_PER_CALL = 3
# The tee keeps, and the dedupe reads, this many trailing bytes.
TAIL_BYTES = 64 * 1024
# The kind the rows carry: a kind `instructions.FAILURE_KINDS` names.
KIND = "report"
MARK = "__rmx_hook_reports__"

_HEX_ID_RE = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b", re.I)
_DIGITS_RE = re.compile(r"\d+")
_KEY_MAX_CHARS = 500


def normalise(line: str) -> str:
    """The dedupe key of a line: hex ids of 8+ characters and digit runs to `#`, whitespace
    collapsed. A line that names a new query id, pid or time each call is ONE report."""
    s = _HEX_ID_RE.sub("#", line)
    s = _DIGITS_RE.sub("#", s)
    return " ".join(s.split())[:_KEY_MAX_CHARS]


def _every_s() -> float:
    return envknob.env_float(EVERY_S_ENV, EVERY_S, logger=__name__)


def _recent_keys(path: Path, now: float, every_s: float,
                 kind: str = KIND) -> "set[tuple[str, str]]":
    """(hook, key) of the `kind` rows in the file's last `TAIL_BYTES` written within
    `every_s` of `now`. A missing file has none; an unreadable one RAISES (the caller says it)."""
    try:
        with open(path, "rb") as fh:
            size = fh.seek(0, os.SEEK_END)
            fh.seek(max(0, size - TAIL_BYTES))
            raw = fh.read()
    except FileNotFoundError:
        return set()
    out: "set[tuple[str, str]]" = set()
    for ln in raw.decode("utf-8", "replace").splitlines():
        try:
            r = json.loads(ln)
        except ValueError:
            continue                      # a cut first line or a bad one: `failure_report` counts it
        if not isinstance(r, dict) or r.get("kind") != kind or not r.get("key"):
            continue
        ts = r.get("ts")
        if isinstance(ts, (int, float)) and not isinstance(ts, bool) and 0 <= now - ts < every_s:
            out.add((str(r.get("hook")), str(r["key"])))
    return out


def record(root: "Path | str", command: str, lines: "list[str]", *, exit: int,
           event: str = "UserPromptSubmit", now: "float | None" = None,
           kind: str = KIND) -> int:
    """THE writer of `report` rows into `<store>/hook_failures.jsonl`. One row per distinct
    normalised line, `{ts, hook: command, kind: "report", event, exit, stderr: <line cut at
    CAUSE_MAX_CHARS>, key: <normalised>}`, at most `MAX_ROWS_PER_CALL` a call (`more: N` on the
    last when lines were left), skipping a (hook, key) the file's tail holds within
    `RMX_HOOK_REPORT_EVERY_S`. No store dir: nothing is written, as `hooks._counted`. Returns the
    rows written; an `OSError` is RAISED.

    `kind` (bug-677): `sync.enqueue_owned` writes its refused paths as `hook` rows, said at
    SessionStart with the edit enqueue's own `_counted` failures (`rmx hooks: N hook command
    failure(s)`), through this writer and its rate limit rather than a third writer of the file
    (bug-333). The dedupe reads rows of the same kind."""
    from refmatrix.instructions import CAUSE_MAX_CHARS, HOOK_FAILURES_REL
    root = Path(root)
    if not root.is_dir():
        return 0
    now = time.time() if now is None else now
    path = root / HOOK_FAILURES_REL
    seen = _recent_keys(path, now, _every_s(), kind)
    fresh: "list[tuple[str, str]]" = []
    for raw in lines:
        line = " ".join(raw.split())
        if not line:
            continue
        key = normalise(line)
        if (command, key) in seen or any(k == key for _l, k in fresh):
            continue
        fresh.append((line, key))
    if not fresh:
        return 0
    left = len(fresh) - MAX_ROWS_PER_CALL
    out = []
    for i, (line, key) in enumerate(fresh[:MAX_ROWS_PER_CALL]):
        row = {"ts": int(now), "hook": command, "kind": kind, "event": event, "exit": exit,
               "stderr": line[:CAUSE_MAX_CHARS], "key": key}
        if left > 0 and i == MAX_ROWS_PER_CALL - 1:
            row["more"] = left
        out.append(json.dumps(row, ensure_ascii=False) + "\n")
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        for r in out:
            os.write(fd, r.encode("utf-8"))   # one O_APPEND write per row
    finally:
        os.close(fd)
    return len(out)


class _Tee:
    """`sys.stderr` for one call: every write passes to the real stream unchanged and is kept
    (the last `TAIL_BYTES` characters)."""

    def __init__(self, real) -> None:
        self._real = real
        self._buf = ""

    def write(self, s):
        self._buf = (self._buf + s)[-TAIL_BYTES:] if isinstance(s, str) else self._buf
        return self._real.write(s)

    def __getattr__(self, name):          # flush, isatty, encoding, buffer, fileno ...
        return getattr(self._real, name)

    @property
    def captured(self) -> str:
        return self._buf


def _exception_line(e: BaseException) -> "tuple[str | None, int]":
    """(the line an exception leaving a callback is kept as, the exit code). `Error: <message>`
    for a `ClickException`, as click prints it; `<Type>: <message>` otherwise; none for an exit
    with code 0."""
    import click
    if isinstance(e, click.exceptions.Exit):
        return None, int(e.exit_code or 0)
    if isinstance(e, SystemExit):
        code = e.code
        if code is None or code == 0:
            return None, 0
        if isinstance(code, int):
            return None, code             # the code's own line (if any) went through the tee
        return str(code), 1               # `sys.exit("message")` prints it, exit 1
    if isinstance(e, click.ClickException):
        return f"Error: {e.format_message()}", int(e.exit_code)
    if isinstance(e, click.exceptions.Abort):
        return "Aborted!", 1
    return f"{type(e).__name__}: {e}", 1


def reported(command: str, *, root, event="UserPromptSubmit"):
    """Wrap the click callback of the REPORTED command `command` (module docstring). `root` is a
    callable returning the store root (called after the callback, so a command that resolves it
    late is not resolved twice on a failure path); `event` is the hook event the rows name, or a
    callable of the callback's keyword arguments. Inactive unless the call is a hook
    (`telemetry.invocation_source() == "hook"`). A failure inside the reporter is said on the
    real stderr and never changes stdout or the exit. The wrapper carries `MARK` (D6)."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            from refmatrix.telemetry import invocation_source
            if invocation_source() != "hook":
                return fn(*args, **kwargs)
            real = sys.stderr
            tee = _Tee(real)
            sys.stderr = tee
            line, code = None, 0
            try:
                return fn(*args, **kwargs)
            except BaseException as e:    # kept as a line, then re-raised unchanged
                line, code = _exception_line(e)
                raise
            finally:
                sys.stderr = real
                try:
                    lines = tee.captured.splitlines()
                    if line:
                        lines.append(line)
                    if lines:
                        ev = event(kwargs) if callable(event) else event
                        record(root(), command, lines, exit=code, event=ev)
                except Exception as rec:   # said, never masked, never changes the call
                    real.write(f"rmx {command}: the stderr report was not recorded "
                               f"({type(rec).__name__}: {rec})\n")
                    real.flush()
        setattr(wrapper, MARK, command)
        return wrapper
    return deco
