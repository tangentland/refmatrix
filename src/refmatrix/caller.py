"""The caller context of a verb call (task 24.2a d1, R1).

Why its own module: `verbs.CALLER` / `verbs.Caller` / `verbs.caller` are the names the spec and
the tests use, but `telemetry` and `use_observations` must read the context too, and the layering
census (`tests/test_import_layering_census.py`, L2) forbids the engine from importing `verbs` any
more than it already does. The definitions live here, below both, and `verbs` re-exports them:
there is ONE `ContextVar`, whichever name reaches it."""
from __future__ import annotations

import contextlib
import contextvars
from dataclasses import dataclass


@dataclass(frozen=True)
class Caller:
    """Who is calling a verb. The host (24.2) sets it around a verb call from what the mod's
    request carries; the CLI twins of the moved hook paths set it around theirs. `session` is the
    session the caller NAMES (believed as given, G1); `invocation` replaces the process
    environment's `RMX_INVOCATION_SOURCE` for telemetry (`"mod"`); `hook_event` is the Claude Code
    event the call stands for (`"UserPromptSubmit"` makes a scan or recall verb a push, d7);
    `prompt_id` and `agent_id` ride into the rows; `in_host` says the verb runs inside the
    daemon's host, whose process ancestry is launchd's, so the pid ladder never runs (d2)."""
    session: "str | None" = None
    invocation: "str | None" = None
    hook_event: "str | None" = None
    prompt_id: "str | None" = None
    agent_id: "str | None" = None
    in_host: bool = False


CALLER: "contextvars.ContextVar[Caller | None]" = contextvars.ContextVar("rmx_caller",
                                                                         default=None)


@contextlib.contextmanager
def caller(**fields):
    """Set `CALLER` to `Caller(**fields)` for the block and restore the PRIOR value after it
    (nesting and errors included)."""
    token = CALLER.set(Caller(**fields))
    try:
        yield CALLER.get()
    finally:
        CALLER.reset(token)


def push_caller() -> "Caller | None":
    """The current caller when it IS a push (`hook_event == "UserPromptSubmit"`, d7), else None.
    The ONE definition: the scan, the recall, the capture and U1's hold-out all ask it."""
    c = CALLER.get()
    return c if c is not None and c.hook_event == "UserPromptSubmit" else None
