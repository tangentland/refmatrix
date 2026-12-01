"""Switchable injection points: `rmx switch NAME [status|on|off] [--global]` (L423 (1)).

2026-12-01, L423: scan-prompt is paused so it can be compared with tool-keyed injection (POP
row 7); a tool-keyed point that beats it retires it. A comparison needs the point OFF for a
stretch of real prompts and a dated record of when it was off, so the state outlives a process
(a marker file, as `rmx learn`'s does) and every flip is one appended JSON line.

ONE table (`SWITCHES`) names every switchable injection point; row 7's tool-keyed points join
it when they exist. The marker walk and the marker write are `learn_switch`'s (`first_marker`,
`write_marker`), never a copy, so the unreadable-marker rule (said, never read silently; the
walk falls through to the next scope) is the same for both switches.

Markers: `<store>/switches/<name>.off` and `<rmx home>/switches/<name>.off`, rmx home =
`RMX_HOME`, else `~/.refmatrix` (`taxonomy.user_home`). Either one turns the point off; there
is no env rule (unlike `RMX_LEARN`): a hook's environment is the generator's, and an operator
toggle that a stray export could override would make a comparison's off-stretch unreadable.

Flip logs: `<store>/switches/flips.jsonl` for a store-scope flip, `<rmx home>/switches/
flips.jsonl` for a global one; status shows the newest line for the switch across both.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from refmatrix import learn_switch as _ls

# The switchable injection points: name -> what turning it off pauses. One row per point.
SWITCHES: dict[str, str] = {
    "scan-prompt": ("the context block of the generated UserPromptSubmit scan-prompt entry "
                    "(a hook or mod push only: an explicit `rmx scan-prompt` still answers; "
                    "the curator line, prompt recall and input capture are untouched)"),
}

DIR_NAME = "switches"
FLIP_LOG_NAME = "flips.jsonl"
SCOPES = ("store", "global")
# The rules, in the order they are consulted; status prints the one that decided.
RULES = ("store-marker", "global-marker", "default")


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
    _ls.write_marker(marker, on, (
        "off\n"
        f"# the rmx injection point {name!r} is PAUSED for this scope.\n"
        f"# Written by `rmx switch {name} off`. Remove this file (or `rmx switch {name} on`)\n"
        "# to resume it.\n"))
    line = {"at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "switch": name, "state": word, "scope": scope, "marker": str(marker)}
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, sort_keys=True) + "\n")
    return marker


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

