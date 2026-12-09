"""Switchable injection points: `rmx switch NAME [status|on|off] [--global]` (L423 (1)).

2026-12-01, L423: scan-prompt is paused so it can be compared with tool-keyed injection (POP
row 7); a tool-keyed point that beats it retires it. A comparison needs the point OFF for a
stretch of real prompts and a dated record of when it was off, so the state outlives a process
(a marker file, as `rmx learn`'s does) and every flip is one appended JSON line.

ONE table (`SWITCHES`) names every switchable injection point; row 7's tool-keyed points join
it when they exist. L600 (2026-12-08) added `prompt-recall` and `curator`: prompt-time
injection paused. Every point's push is gated by ONE function, `paused_push`, called where the
hook AND the mod run the point (the verb or the command, never the generated hook text). The
marker walk and the marker write are `learn_switch`'s (`first_marker`, `write_marker`), never a
copy, so the unreadable-marker rule (said, never read silently; the
walk falls through to the next scope) is the same for both switches.

Markers: `<store>/switches/<name>.off` and `<rmx home>/switches/<name>.off`, rmx home =
`RMX_HOME`, else `~/.refmatrix` (`taxonomy.user_home`). Either one turns the point off; there
is no env rule (unlike `RMX_LEARN`): a hook's environment is the generator's, and an operator
toggle that a stray export could override would make a comparison's off-stretch unreadable.

Flip logs: `<store>/switches/flips.jsonl` for a store-scope flip, `<rmx home>/switches/
flips.jsonl` for a global one; status shows the newest line for the switch across both.

Hook reports: `<rmx home>/switch-hook-reports.log` (bsd-0904 B2, L426, L430). The generated
hook command discards stderr (`2>/dev/null || true`), so a report the hook path makes (an
unreadable marker) is kept here, one line per distinct report per `HOOK_REPORT_EVERY_S`, and
status prints the last day's. It sits in the rmx home itself, beside bug-080's
`learn-switch.log`, outside EVERY marker directory: the store's `switches/` dir and the rmx
home's `switches/` dir (the global marker's own) can each be the unreadable thing, and the
log's first placement in the latter went down with an unreadable global marker (bsd-0904
confirm, L430).

CF1 (0904-CF1, L458): the same line is also recorded as a `report` row of the store's
`hook_failures.jsonl` by `hook_reports.reported` on the scan-prompt command (the tee of its
stderr), and said at the next SessionStart (`rmx hook reports: ...`). This log stays: it is
`rmx switch`'s surface (L430), and its dedupe is its own.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from refmatrix import learn_switch as _ls

# Every line of this module and of `rmx switch` that names an `rmx` command, one class each
# (L432, 2026-12-01; PATTERN hint-route-not-followed #class-fix-per-function: a printed route is
# a claim, so it lives in one table a test follows, and the code prints only through
# `switch_line`). Fields are filled by `str.format`.
SWITCH_LINES: dict[str, str] = {
    # `rmx switch scan-prompt` status's "pauses:" line: what the pause covers, and the route
    # that still answers while it is paused.
    "pauses-scan-prompt": ("the context block of the generated UserPromptSubmit scan-prompt "
                           "entry (a hook or mod push only: an explicit `rmx scan-prompt` still "
                           "answers; a paused push writes no query.log row, event or capture; "
                           "the curator line and prompt recall have their own switches, input "
                           "capture is untouched)"),
    # L600 (2026-12-08): the prompt recall's pack, on the hook entry and the mod's push.
    "pauses-prompt-recall": ("the memory pack of the generated UserPromptSubmit prompt-recall "
                             "entry (a hook or mod push only: an explicit `rmx memory recall` "
                             "still answers; a paused push writes no query.log row, event or "
                             "capture; SessionStart recall, scan-prompt, the curator line and "
                             "input capture are untouched)"),
    # L600: the curator line, wherever a hook or the mod says it.
    "pauses-curator": ("the curator line the generated hooks print (SessionStart and "
                       "UserPromptSubmit) and the mod's prompt push adds (a hook or mod call "
                       "only: an explicit `rmx curator status` still answers; a paused push "
                       "writes no query.log row, event or capture, keeps the queue and does not "
                       "mark the line said; scan-prompt, prompt recall and input capture are "
                       "untouched)"),
    # The body of a scope's `<name>.off` marker file: the routes that write and clear it.
    "marker-body": ("off\n"
                    "# the rmx injection point {name!r} is PAUSED for this scope.\n"
                    "# Written by `rmx switch {name} off`. Remove this file (or `rmx switch "
                    "{name} on`)\n"
                    "# to resume it.\n"),
    # `rmx switch NAME on|off` when the flip line could not be appended after the marker was
    # flipped: the route that shows what took effect.
    "flip-unrecorded": ("switch {name} {action} ({scope}): {error} -- see `rmx switch {name}` "
                        "for what took effect (the marker is written before the flip line)"),
}
SWITCH_CLASSES = tuple(SWITCH_LINES)


def switch_line(cls: str, **fields: str) -> str:
    """The line of class `cls` (SWITCH_LINES), its fields filled."""
    return SWITCH_LINES[cls].format(**fields)


# The switchable injection points: name -> what turning it off pauses. One row per point.
SWITCHES: dict[str, str] = {
    "scan-prompt": switch_line("pauses-scan-prompt"),
    # L600 (the user, 2026-12-08): prompt-time injection paused; recall comes back keyed on the
    # session's focus (plan 36), not on prompt words.
    "prompt-recall": switch_line("pauses-prompt-recall"),
    "curator": switch_line("pauses-curator"),
}

DIR_NAME = "switches"
FLIP_LOG_NAME = "flips.jsonl"
SCOPES = ("store", "global")
# The rules, in the order they are consulted; status prints the one that decided.
RULES = ("store-marker", "global-marker", "default")
HOOK_REPORTS_NAME = "switch-hook-reports.log"
# bug-699: which switch last said each unreadable marker directory on stderr, and when (in the rmx
# home, beside the reports log, outside every marker directory). A say by ANOTHER switch less
# than `HOOK_RUN_S` ago is this hook run's report: the scan entry's two switches and the recall
# entry run within its budgets (5 s and 10 s).
DIR_SAID_NAME = "switch-dir-said.json"
HOOK_RUN_S = 30.0
# One line per distinct report per hour: the hook fires on every prompt, the log must not.
HOOK_REPORT_EVERY_S = 3600.0
# What status shows and what the rate limit consults: the last day, read from the log's tail.
HOOK_REPORT_WINDOW_S = 86400.0
_HOOK_REPORT_TAIL_BYTES = 256 * 1024


@dataclass(frozen=True)
class State:
    """One switch's effective state AND its provenance. `marker_error` carries an unreadable
    marker (the walk fell through it): a surface says it, never reads it as absent."""
    name: str
    on: bool
    rule: str
    marker_error: str | None = None


def _check(name: str) -> None:
    if name not in SWITCHES:
        raise ValueError(f"unknown switch {name!r}; known: {', '.join(sorted(SWITCHES))}")


def rmx_home() -> Path:
    """`RMX_HOME`, else `~/.refmatrix`: `taxonomy.user_home`'s rule, read from it."""
    from refmatrix.taxonomy import user_home
    return user_home()


def store_marker(root: "str | os.PathLike", name: str) -> Path:
    _check(name)
    return Path(root) / DIR_NAME / f"{name}.off"


def global_marker(name: str) -> Path:
    _check(name)
    return rmx_home() / DIR_NAME / f"{name}.off"


def flip_log(root: "str | os.PathLike | None", scope: str) -> Path:
    if scope not in SCOPES:
        raise ValueError(f"scope must be 'store' or 'global', got {scope!r}")
    if scope == "store":
        if root is None:
            raise ValueError("store scope needs a store root")
        return Path(root) / DIR_NAME / FLIP_LOG_NAME
    return rmx_home() / DIR_NAME / FLIP_LOG_NAME


def state(root: "str | os.PathLike | None", name: str) -> State:
    """Store marker, then global marker, then the default (ON)."""
    markers = [("store-marker", store_marker(root, name))] if root is not None else []
    markers.append(("global-marker", global_marker(name)))
    rule, error = _ls.first_marker(markers)
    return State(name, rule is None, rule or "default", error)


def set_on(root: "str | os.PathLike | None", name: str, on: bool, *, scope: str) -> Path:
    """Write (or clear) one scope's marker, then append the flip line to that scope's log.
    Returns the marker path. The scopes are independent, as `learn_switch.set_enabled`'s are:
    `on` at store scope leaves a global marker alone.

    The marker is flipped first: an `OSError` appending the log is RAISED to the caller after
    the flip took effect, so the operator is told the state changed but went unrecorded."""
    _check(name)
    log = flip_log(root, scope)
    marker = store_marker(root, name) if scope == "store" else global_marker(name)
    word = "on" if on else "off"
    _ls.write_marker(marker, on, switch_line("marker-body", name=name))
    line = {"at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "switch": name, "state": word, "scope": scope, "marker": str(marker)}
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
    return marker


def paused_push(root: "str | os.PathLike | None", name: str) -> "tuple[bool, list[str]]":
    """THE gate of a switchable injection point on a hook or mod push (L600, 2026-12-08):
    `(paused, warnings)`. Each site decides whether its call IS a push (an explicit command is
    not, and always answers); this decides whether the push is paused and says an unreadable
    marker. Scan-prompt's verb, the prompt recall (CLI hook form and verb) and the curator verb
    all ask it, so the check lives where the hook AND the mod run it, never only in generated
    hook text (0930-CF1's class: config ahead of the runtime).

    An unreadable marker is not an answer (the walk fell through it), but it is SAID where the
    hook keeps it (bsd-0904 B2, L426): the generated command's stderr may be lost, so the report
    goes to `hook_reports_log()` (which `rmx switch NAME` prints) as well as stderr, and on the
    returned warnings."""
    sw = state(root, name)
    warnings: list[str] = []
    if sw.marker_error:
        text = (f"marker UNREADABLE ({sw.marker_error}); "
                f"the switch reads {'ON' if sw.on else 'OFF'} (rule: {sw.rule})")
        markers = ([store_marker(root, name)] if root is not None else []) + [global_marker(name)]
        dirs = sorted({str(m.parent) for m in markers if str(m) in sw.marker_error})
        say_hook_report(name, text, dirs=dirs)
        warnings.append(f"switch {name}: {text}")
    return (not sw.on), warnings


def last_flip(root: "str | os.PathLike | None", name: str) -> "tuple[dict | None, list[str]]":
    """The newest flip line for `name` across the store's and the rmx home's logs, and the
    problems met reading them (an unreadable log, a malformed line: counted and said, never
    skipped silently)."""
    _check(name)
    newest: dict | None = None
    problems: list[str] = []
    for scope in SCOPES:
        if scope == "store" and root is None:
            continue
        log = flip_log(root, scope)
        try:
            text = log.read_text(encoding="utf-8")
        except FileNotFoundError:
            continue
        except OSError as e:
            problems.append(f"{log}: {type(e).__name__}: {e}")
            continue
        bad = 0
        for raw in text.splitlines():
            if not raw.strip():
                continue
            try:
                rec = json.loads(raw)
                at, sw = rec["at"], rec["switch"]
            except (ValueError, KeyError, TypeError):
                bad += 1
                continue
            if sw == name and (newest is None or at > newest["at"]):
                newest = rec
        if bad:
            problems.append(f"{log}: {bad} malformed line(s)")
    return newest, problems



def hook_reports_log() -> Path:
    """`<rmx home>/switch-hook-reports.log`: the reports the hook path cannot print. Never
    under a marker directory (`DIR_NAME`), which may be the unreadable thing it reports
    (L430)."""
    return rmx_home() / HOOK_REPORTS_NAME


def _read_hook_reports(log: Path) -> "tuple[list[tuple[float, str]], int]":
    """The `(epoch, rest)` lines in the log's tail and how many were malformed. A missing log
    is no lines; any other `OSError` is RAISED to the caller."""
    try:
        with open(log, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - _HOOK_REPORT_TAIL_BYTES))
            data = f.read()
    except FileNotFoundError:
        return [], 0
    lines = data.decode("utf-8", errors="replace").splitlines()
    if size > _HOOK_REPORT_TAIL_BYTES and lines:
        lines = lines[1:]           # the first line of a tail read is cut, not malformed
    out: list[tuple[float, str]] = []
    bad = 0
    for raw in lines:
        if not raw.strip():
            continue
        head, _, rest = raw.partition(" ")
        try:
            out.append((float(head), rest))
        except ValueError:
            bad += 1
    return out, bad


def report_from_hook(name: str, text: str, *, now: "float | None" = None) -> bool:
    """Keep one hook-path report for switch `name` in `hook_reports_log()`: the line
    `<epoch> switch <name>: <text>`, unless the same line was kept less than
    `HOOK_REPORT_EVERY_S` ago. True when a line was written. An `OSError` reading or writing
    the log is RAISED: the caller says it on whatever surface it still has."""
    import time
    _check(name)
    now = time.time() if now is None else now
    log = hook_reports_log()
    rest = f"switch {name}: {text}"
    lines, _bad = _read_hook_reports(log)
    if any(r == rest and 0 <= now - ts < HOOK_REPORT_EVERY_S for ts, r in lines):
        return False
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{now:.3f} {rest}\n")
    return True


def recent_hook_reports(name: str, *, now: "float | None" = None
                        ) -> "tuple[list[tuple[float, str]], list[str]]":
    """Switch `name`'s hook reports of the last `HOOK_REPORT_WINDOW_S`, oldest first, and the
    problems met reading the log (unreadable, malformed lines: counted and said)."""
    import time
    _check(name)
    now = time.time() if now is None else now
    log = hook_reports_log()
    try:
        lines, bad = _read_hook_reports(log)
    except OSError as e:
        return [], [f"{log}: {type(e).__name__}: {e}"]
    prefix = f"switch {name}: "
    recent = [(ts, r) for ts, r in lines
              if r.startswith(prefix) and now - ts < HOOK_REPORT_WINDOW_S]
    return recent, ([f"{log}: {bad} malformed line(s)"] if bad else [])


def _said_by_another(name: str, dirs: "list[str]", now: float) -> "tuple[bool, str | None]":
    """bug-699 (2026-12-08): one unreadable `switches/` directory is ONE report per hook run.
    Since L600 one hook run reads several switches through the same directory (the scan entry's
    scan-prompt and curator line, the recall entry beside it), and each said the same broken
    directory on stderr, so CF1 recorded a `report` row per switch.

    `(skip, problem)`: skip is True when every directory in `dirs` was said on stderr by ANOTHER
    switch less than `HOOK_RUN_S` ago (that say is this hook run's report). The same switch
    always says again (a new hook run: its own report, which CF1's hourly dedupe folds). Then
    `dirs` are recorded as said by `name`. A state that cannot be read or written is never a
    reason to stay quiet: skip is False and the problem is said with the report."""
    if not dirs:
        return False, None
    path = rmx_home() / DIR_SAID_NAME
    try:
        try:
            said = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            said = {}
        if not isinstance(said, dict):
            said = {}
    except (OSError, ValueError) as e:
        return False, f"{path}: {type(e).__name__}: {e}"

    def by_other(d: str) -> bool:
        rec = said.get(d)
        return (isinstance(rec, dict) and rec.get("switch") != name
                and isinstance(rec.get("at"), (int, float)) and 0 <= now - rec["at"] < HOOK_RUN_S)
    if all(by_other(d) for d in dirs):
        return True, None
    said.update({d: {"switch": name, "at": now} for d in dirs})
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(said, sort_keys=True), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        return False, f"{path}: {type(e).__name__}: {e}"
    return False, None


def say_hook_report(name: str, text: str, *, dirs: "list[str] | None" = None) -> None:
    """The hook path's one way to say a switch report: kept by `report_from_hook` AND said on
    stderr (an explicit run with a hook's environment still sees it). A log that cannot be
    written is said on stderr with the report, the only surface left (bsd-0904 B2; the
    recording helper for the whole scan / recall hook path is CLASS-FIX 0904-CF1's).

    `dirs`, the unreadable marker directories the report is about: when another switch said
    each of them in this hook run (`_said_by_another`, bug-699), the report is kept in the log
    (so `rmx switch NAME` still prints it) but not said on stderr a second time."""
    import sys
    import time
    line = f"rmx: switch {name}: {text}"
    try:
        report_from_hook(name, text)
    except OSError as e:
        line += (f" (and the report could not be kept in {hook_reports_log()}: "
                 f"{type(e).__name__}: {e})")
        print(line, file=sys.stderr)
        return
    skip, problem = _said_by_another(name, list(dirs or []), time.time())
    if skip:
        return
    if problem:
        line += f" (the once-per-hook-run state could not be used: {problem})"
    print(line, file=sys.stderr)
