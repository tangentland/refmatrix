"""Shared verb layer — ONE typed function per agent-facing capability.

Why this module exists (parity audit 2026-09-06): the CLI and the MCP server
each hand-built payloads for the same daemon ops, so argument names, defaults,
and knob coverage drifted — a dead rmx_query ({"dsl"} vs args["expr"]), a
semantic-less MCP ingest, a partition split-brain. The fix is structural, not
disciplinary:

- Every capability is one `@verb` function. Its SIGNATURE is the single
  source of truth for argument names and defaults.
- The MCP tool schema is GENERATED from that signature (`Verb.schema`); a new
  kwarg is automatically a new tool arg.
- Daemon-op payloads are built in exactly one place (the verb body), so an
  op-arg rename can only be wrong once and is covered by one test.
- The CI parity gate (tests/test_verb_parity.py) asserts the paired click
  command's defaults equal the verb's defaults for every shared parameter,
  so a CLI-side default change that skips the verb fails the build.

Verbs are daemon-routed (the single write/read control point). Surfaces with
richer routing (the CLI's replica-first context read) keep their routing but
MUST build op payloads via the verb's `payload_*` helpers.
"""
from __future__ import annotations

import inspect
import json
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable


class VerbError(RuntimeError):
    """Raised when a verb cannot run (daemon down, bad args). MCP wrappers
    render it as {"error": str}; CLI wrappers as a ClickException."""


class VerbBusyError(VerbError):
    """The store's daemon is alive but not answering (starting, rebuilding an
    index, holding the writer lock). Callers retry or report; they must NEVER
    treat it as absent — an in-process fallback would open the active slot
    under the writer (ch-bsd plan-3 r2 #b-2, 3rd sighting of busy≠absent)."""


class VerbNotConfirmedError(VerbBusyError):
    """A WRITE the daemon has (or may have) taken was not confirmed within the caller's bound:
    it may still complete, or may have completed (task 24.2 R6's `NotConfirmed`). Busy, so every
    busy handler still sees it; the verb host answers it 503 with `type: NotConfirmed`, and a
    keyed client re-sends with the same key instead of reporting a failure."""


class VerbAbsentError(VerbError):
    """No daemon for this store (no process, no socket). The ONLY condition a
    documented bootstrap fallback may act on."""


class VerbArgsError(VerbError, ValueError):
    """A required argument is missing — a caller bug, not a runtime condition.
    Also a ValueError so transport code that reports caller mistakes as
    exceptions (the MCP dispatcher's isError path) sees it as one."""


class VerbUnknownProjectError(VerbArgsError):
    """An MCP caller named a `project` that resolves to no registered store (task 25.1 R10,
    bug-181, user decision 2026-11-09).

    It is a caller mistake, so it is a `VerbArgsError` (the dispatcher answers `isError`). It
    is NOT `VerbAbsentError`: absent is the one condition that licenses a bootstrap fallback
    (`mcp._t_memory_add`'s in-process fallback, through the checked opener
    `verbs.local_write`), and an unknown name says nothing about any daemon. Before it, `mcp._resolve_root` fell through to `$REFMATRIX_ROOT` and then the cwd
    store, so a typo in `project=` quietly read -- and wrote -- another store."""


class SaveStateIncompleteError(VerbError):
    """`save_state` WROTE the handoff, but a memory-path step after it failed: the STM
    promote, or the memory bridge. Carries the full `result` so a renderer can still show
    what was written; the message is the one error line every caller prints.

    Why one mechanism in the verb (bug-212 r5, ruling L95, 2026-11-14): r4 (L82) made a failed
    promote loud in the CLI only -- the CLI built `save-state wrote <target> but its promote
    failed: ...` itself and exited 1, while MCP `rmx_save_state` replied SUCCESS with the
    error as data. A refused memory bridge was `memory bridge FAILED` on stdout, exit 0
    (ch-bsd r4 s-1). Now the verb decides: the CLI prints this as its `Error:` line (exit 1)
    and the MCP dispatcher's normal `VerbError` path replies `isError`."""

    def __init__(self, message: str, result: dict):
        super().__init__(message)
        self.result = result


# ---- registry + schema generation -----------------------------------------


@dataclass
class Verb:
    name: str                    # MCP tool name (rmx_*)
    fn: Callable                 # fn(root: Path, **kwargs) -> dict
    description: str
    schema: dict = field(default_factory=dict)
    defaults: dict = field(default_factory=dict)
    aliases: dict = field(default_factory=dict)   # tool arg -> verb param
    # task 24.2a d5/R11-R14: what the host and the mod read off the verb, never a side table.
    surface: str = "model"       # "model" (an MCP tool) | "engine" (the mod's own hook paths)
    writes: "bool | frozenset[str]" = False   # True, or the set of the verb's write actions
    tier: str = "store"          # "store" | "hub" | "both": which daemon serves it
    deferred: bool = True        # the mod may register the tool deferred (24.4)
    timeouts: "dict[str, float | None] | None" = None   # action -> default bound; "*" = all
    idempotent_by: "dict[str, str | None] | None" = None   # write action -> how a repeat is told
    # task 24.3 R5, R9 (L438 (2), (4)): what the HUB serves of a `tier="both"` verb, as data beside
    # the declared `timeouts` (never a list in `hub.py`). `hub_actions`: the actions served on the
    # hub (None = every action); the others answer 404 naming the store's socket.
    # `hub_clamped`: the actions (or `"*"`) the hub serves clamped to its 25 s budget although
    # their declared timeout is over it or None; any other action declared over 25 s or unbounded
    # answers 422 `HubJobUnsupported` (d14: the hub has no job lane).
    hub_actions: "frozenset[str] | None" = None
    hub_clamped: "frozenset[str]" = frozenset()
    # bug-638 (perf-cc F10): the synchronous lane the store's host runs the verb in, declared by
    # what it writes: None takes it from `writes` ("write" for a writer); "read" for a verb whose
    # only writes are ledger files beside the store (no catalog row), so a 3 s commit check
    # never holds one of the write lane's workers the store's writers wait on.
    lane: "str | None" = None

    def run(self, root: Path, args: dict) -> dict:
        """Invoke with an MCP-style args dict: unknown keys are ignored so
        transport-level extras (root/project/session already resolved by the
        caller) never crash a verb; known keys map to kwargs; declared aliases
        (`from` -> `sender`, `note` -> `text`) map onto their param."""
        params = set(self.defaults) | {
            p for p in inspect.signature(self.fn).parameters if p != "root"}
        kwargs: dict = {}
        # Canonical spelling first, aliases only for params still unset —
        # `{"agent": "A", "from": "B"}` means agent=A (ch-bsd plan-3 #meh-9:
        # first-key-wins let the alias override the documented param).
        for k, v in args.items():
            if v is not None and k in params and k not in self.aliases:
                kwargs[k] = v
        for k, v in args.items():
            if v is None or k not in self.aliases:
                continue
            target = self.aliases[k]
            if target in params and target not in kwargs:
                kwargs[target] = v
        missing = [p for p, prm in inspect.signature(self.fn).parameters.items()
                   if p != "root" and prm.default is inspect.Parameter.empty
                   and prm.kind not in (prm.VAR_POSITIONAL, prm.VAR_KEYWORD)
                   and p not in kwargs]
        if missing:
            raise VerbArgsError(
                f"{self.fn.__name__} requires "
                + ", ".join(f"'{m}'" for m in missing)
                + (f" (alias: {', '.join(repr(a) for a, t in self.aliases.items() if t in missing)})"
                   if any(t in missing for t in self.aliases.values()) else ""))
        return self.fn(root, **kwargs)


VERBS: dict[str, Verb] = {}

_PY_TO_JSON = {int: "integer", str: "string", bool: "boolean", float: "number"}


def _json_type(annot) -> dict:
    """Map a Python annotation to a JSON-schema fragment. Conservative: an
    unrecognized annotation becomes {} (any type), never a wrong constraint."""
    origin = typing.get_origin(annot)
    if origin is typing.Literal:
        vals = list(typing.get_args(annot))
        return {"type": "string", "enum": vals}
    if origin in (list, tuple):
        args = typing.get_args(annot)
        item = _json_type(args[0]) if args else {}
        return {"type": "array", "items": item}
    if origin is typing.Union or str(origin) == "types.UnionType":
        non_none = [a for a in typing.get_args(annot) if a is not type(None)]
        if len(non_none) == 1:
            return _json_type(non_none[0])
        return {}
    if annot in _PY_TO_JSON:
        return {"type": _PY_TO_JSON[annot]}
    return {}


def _schema_from_signature(fn: Callable) -> tuple[dict, dict]:
    """(json_schema, defaults) derived from fn's signature. `root` is the
    transport-resolved store root and is excluded; the registrar appends the
    transport extras (root/project/session) uniformly."""
    hints = typing.get_type_hints(fn)
    sig = inspect.signature(fn)
    props: dict = {}
    required: list = []
    defaults: dict = {}
    for pname, p in sig.parameters.items():
        if pname == "root" or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        props[pname] = _json_type(hints.get(pname, Any))
        if p.default is inspect.Parameter.empty:
            required.append(pname)
        else:
            defaults[pname] = p.default
    schema = {"type": "object", "properties": props, "required": required}
    return schema, defaults


# Store targeting, read by the MCP transport (`mcp._resolve_root`) before the
# verb runs. `session` is NOT a transport prop: the verbs that take a session
# declare it (ch-bsd plan-3 #meh-9 — it used to be appended to tools that
# never read it).
_TRANSPORT_PROPS = {
    "root": {"type": "string",
             "description": "Store root (path to a project or its .refmatrix); "
                            "default: the server's project"},
    "project": {"type": "string",
                "description": "Target another project by the NAME of a registered "
                               "refmatrix store; an unknown name is an error "
                               "(VerbUnknownProjectError), never a fallback to the "
                               "server's own store"},
}


VERB_SURFACES = ("model", "engine")
VERB_TIERS = ("store", "hub", "both")


def verb(name: str, description: str, *,
         aliases: "dict[str, str] | None" = None,
         descriptions: "dict[str, str] | None" = None,
         surface: str = "model", writes: "bool | set[str] | frozenset[str]" = False,
         tier: str = "store", deferred: bool = True,
         timeouts: "dict[str, float | None] | None" = None,
         idempotent_by: "dict[str, str | None] | None" = None,
         hub_actions: "set[str] | frozenset[str] | None" = None,
         hub_clamped: "set[str] | frozenset[str]" = frozenset(),
         lane: "str | None" = None) -> Callable:
    """Register `fn` as the ONE implementation of tool `name`. `aliases` maps
    an extra tool-arg spelling onto a verb param (`{"from": "sender"}` —
    `from` is a Python keyword; `{"note": "text"}` — a documented convenience).
    The alias is part of the generated schema, and a param that has an alias
    is no longer `required` (either spelling satisfies it). `descriptions`
    maps params to the per-property text the schema carries.

    The fields of task 24.2a (d5, R11-R14), defaults `surface="model"`, `writes=False`,
    `tier="store"`, `deferred=True`, are set explicitly on every verb whose truth differs:
    `surface` ("model": an MCP tool; "engine": a verb only the mod's own hook paths call),
    `writes` (True, or the set of the verb's write actions), `tier`, `deferred`, `timeouts`
    (action -> the default bound the body applies, `"*"` without actions, `None` = deliberately
    unbounded; bodies read it through `verb_timeout`) and `idempotent_by` (R14, required for every
    write action: `"transaction"`, a stored field name, `"natural"`, or `None` = not confirmable).

    `hub_actions` and `hub_clamped` (task 24.3, `tier="both"` only): see `Verb`."""
    if surface not in VERB_SURFACES:
        raise ValueError(f"@verb {name}: surface {surface!r} is not one of {VERB_SURFACES}")
    if tier not in VERB_TIERS:
        raise ValueError(f"@verb {name}: tier {tier!r} is not one of {VERB_TIERS}")
    if tier != "both" and (hub_actions is not None or hub_clamped):
        raise ValueError(f"@verb {name}: hub_actions / hub_clamped belong to tier=\"both\" verbs")
    if lane not in (None, "read", "write"):
        raise ValueError(f"@verb {name}: lane {lane!r} is not read, write or None")
    write_set: "bool | frozenset[str]" = (writes if isinstance(writes, bool)
                                           else frozenset(writes))
    aliases = dict(aliases or {})
    descriptions = dict(descriptions or {})

    def _register(fn: Callable) -> Callable:
        schema, defaults = _schema_from_signature(fn)
        for param, text in descriptions.items():
            if param in schema["properties"]:
                schema["properties"][param]["description"] = text
        for alias, param in aliases.items():
            frag = dict(schema["properties"].get(param) or {})
            frag["description"] = f"alias for {param}"
            schema["properties"][alias] = frag
        aliased_params = set(aliases.values())
        schema["required"] = [r for r in schema.get("required", [])
                              if r not in aliased_params]
        schema["properties"] = {**schema["properties"], **_TRANSPORT_PROPS}
        VERBS[name] = Verb(name=name, fn=fn, description=description,
                           schema=schema, defaults=defaults, aliases=aliases,
                           surface=surface, writes=write_set, tier=tier, deferred=deferred,
                           timeouts=dict(timeouts) if timeouts is not None else None,
                           idempotent_by=(dict(idempotent_by) if idempotent_by is not None
                                          else None),
                           hub_actions=(frozenset(hub_actions) if hub_actions is not None
                                        else None),
                           hub_clamped=frozenset(hub_clamped), lane=lane)
        return fn
    return _register


# ---- shared plumbing -------------------------------------------------------


def require_daemon(root: Path, *, retries: int = 2) -> dict:
    """Classify the store's daemon: up → the status dict; busy → VerbBusyError
    (typed, so no caller string-matches a message); absent → VerbAbsentError."""
    import os as _os
    from refmatrix import discovery, httpsock
    if httpsock.in_host_for(root) is not None:
        # task 24.2 R2: inside this store's verb host the daemon is the caller's own process
        # and is serving it: its status, without a socket or a `ps`.
        return {"up": True, "pid": _os.getpid(), "busy": False, "socket": True,
                "rss_mb": None, "in_host": True}
    st = discovery.daemon_status(root, retries=retries)
    if st.get("up"):
        return st
    if st.get("busy"):
        raise VerbBusyError(
            f"daemon busy pid={st.get('pid')} for {root} (alive, not answering — "
            f"starting, rebuilding an index, or holding the store lock); retry shortly")
    raise VerbAbsentError(f"daemon not running for {root}")


def classify_transport_error(e: BaseException, *, op: str, root: "Path | str",
                             timeout: float, write: bool = False) -> VerbError:
    """THE one place a `daemon.call` transport exception becomes words and a type.

    Why (task 3.5 amendment #req-amend, 2026-10-19, the project-store sibling of
    ch-bsd plan-3 r8 #s-2): `_call` wrapped EVERY transport exception as "did
    not answer within Ns; the daemon is busy", so `rmx memory forget` under a
    pytest tmp root said a busy daemon timed out on an op that never reached a
    socket ("AF_UNIX path too long"); r8 found the same lie on the global leg.
    Q11: absent is not busy, and neither is unreachable.

    - missing / refused socket → `VerbAbsentError` "not running" (a daemon
      that died without unlinking its socket is absent);
    - socket path too long (macOS `sun_path` ~104 bytes) → a PLAIN `VerbError`
      saying so — NOT absent: absent licenses the in-process store fallback,
      and an undiallable path proves nothing about whether a daemon holds it;
    - a real timeout → `VerbBusyError` "did not answer within Ns";
    - anything else (reset / broken pipe / an empty reply — a daemon dying or
      restarting mid-request) → `VerbBusyError` naming the type and message,
      the classification `_call` always gave it.

    `write=True` (a WRITE op): a timeout also says the write is NOT CONFIRMED
    and may still land — the request may already be in the daemon's hands,
    which a refused or missing socket rules out. That distinction is a
    transport fact, so it is worded here, not by each caller (task 3.6
    #r10-amend S2, ch-bsd plan-3 r10 #s-2: `focus summarize --promote`
    carried it as its own "daemon busy: promote not confirmed" for every
    OSError, bsd-plan2-r3 #m-6).

    Returns the error; the caller raises it (`raise … from e`)."""
    import socket as _socket
    kind = type(e).__name__
    if isinstance(e, (FileNotFoundError, ConnectionRefusedError)):
        return VerbAbsentError(f"daemon not running for {root}: {op} found no listening "
                               f"socket ({kind})")
    if isinstance(e, OSError) and "path too long" in str(e).lower():
        return VerbError(f"cannot dial the daemon for {root}: its socket path is too long "
                         f"for AF_UNIX (macOS limit ~104 bytes); {op} was not sent — use a "
                         f"shorter store root")
    if isinstance(e, (TimeoutError, _socket.timeout)):
        # The exception's words ("timed out"), not its class name: callers
        # render this to users, and r4 pinned that no raw `TimeoutError`
        # leaks into a busy message (`_promote_digest`).
        why = f" ({e})" if str(e) else ""
        if write:
            return VerbNotConfirmedError(f"daemon op {op} on {root} did not answer within "
                                 f"{timeout:g}s{why}; the daemon is busy — the write is "
                                 f"not confirmed within {timeout:g}s and the daemon may "
                                 f"still complete it")
        return VerbBusyError(f"daemon op {op} on {root} did not answer within {timeout:g}s"
                             f"{why}; the daemon is busy")
    return VerbBusyError(f"daemon op {op} on {root} failed in transport ({kind}: {e}); "
                         f"treating the daemon as busy")


def _call(root: Path, op: str, payload: dict, *, timeout: float,
          retries: int = 2, write: bool = False) -> dict:
    """`timeout` is REQUIRED (task 24.2a R13): a helper a verb reaches carries no bound of its
    own, the verb declares it (`@verb(timeouts=...)`, read through `verb_timeout`).
    `retries=0` for budgeted paths: `daemon.call` retries on timeout, so a
    5 s bound with the library default is a 15 s wait. `write=True` for a WRITE
    op: a timeout then also says the write is not confirmed (task 3.7 C5)."""
    require_daemon(root, retries=0 if retries == 0 else 2)
    return _dial(root, op, payload, timeout=timeout, retries=retries, write=write)


def _dial(root: Path, op: str, payload: dict, *, timeout: float, retries: int,
          write: bool) -> dict:
    """`_call` after its probe: ONE `daemon.call`, its transport failure typed and worded by
    `classify_transport_error`, an answered `ok:false` raised as `VerbError`. Split out
    (task-hook-writes-queue, 2026-11-24) so `_write_or_local`'s queued path can probe once,
    derive the dial's budget from what the probe left, and dial without a second probe."""
    from refmatrix import daemon as daemon_mod, httpsock
    timeout = httpsock.bounded(timeout)       # in the hub's host: the request's deadline (R9)
    try:
        r = daemon_mod.call(root, op, payload, timeout=timeout, retries=retries)
    except Exception as e:  # noqa: BLE001 — transport-level only (call does socket+json)
        raise classify_transport_error(e, op=op, root=root, timeout=timeout,
                                       write=write) from e
    if not r.get("ok"):
        raise VerbError(str(r.get("error")))
    return r.get("result", {})


def global_write(op: str, args: dict, *, timeout: "float | None" = None) -> dict:
    """THE path from a verb to the global store's daemon for a WRITE.

    Why one helper (task 3.5, ch-bsd plan-3 r8 #s-2, 2026-10-19): `memory add
    --global` and `memory promote` each called `hub.global_call` themselves and
    drifted apart. `add --global` went through `global_call`'s ensure branch and
    started an absent global daemon; r7's bound on `promote` switched it to
    `retries=0`, which skips that branch, so a cold global store failed promote
    in 0.0 s with `[Errno 2] No such file or directory` (r8 probe P2). Both now
    route here, and the global daemon's three states are named, not inferred
    from an errno:

    - up     → ONE write.
    - busy   (a live rmx pid that does not answer ping) → `VerbBusyError`; never
      spawned over, never called "not running".
    - absent → started the way `ensure_global_daemon` always has; if it cannot
      be started, `VerbAbsentError` saying "not running" with the spawn cause.

    `timeout=None` keeps `memory add --global`'s documented unbounded wait
    (ensure, then `global_call`'s defaults) -- except in the hub's verb host, where every
    write is within the request's deadline (`httpsock.bounded`). With a `timeout` the whole thing —
    status probe, spawn readiness, the write — fits that budget: the spawn
    waits only what is left, and the write is one attempt (`retries=0`) bounded
    by what is left after that. Returns the op's `result`."""
    import time as _time
    from refmatrix import discovery, hub as hub_mod, httpsock
    groot = hub_mod.global_store_root()
    # In the hub's host the whole write is bounded by the request's deadline, whatever the
    # caller asked (task 24.3 R9, d14): an unbounded `timeout=None` becomes what is left of it.
    timeout = httpsock.bounded(timeout)
    deadline = (_time.monotonic() + float(timeout)) if timeout is not None else None

    def left() -> "float | None":
        if deadline is None:
            return None
        rem = deadline - _time.monotonic()
        if rem <= 0:
            raise VerbBusyError(f"global store {op} not confirmed within {timeout:g}s — "
                                f"the global daemon at {groot} is busy")
        return rem

    st = discovery.daemon_status(groot, retries=0 if timeout is not None else 2)
    if not st.get("up"):
        if st.get("busy"):
            raise VerbBusyError(
                f"global store daemon busy pid={st.get('pid')} at {groot} (alive, not "
                f"answering — starting, or holding the store lock); retry shortly")
        causes: list[str] = []
        wait = left()
        try:
            started = (hub_mod.ensure_global_daemon(errors=causes) if wait is None
                       else hub_mod.ensure_global_daemon(wait_for_ready=wait, errors=causes))
        except Exception as e:  # noqa: BLE001 — the bootstrap's own failure, said below
            started, causes = False, causes + [f"{type(e).__name__}: {e}"]
        if not started:
            why = "; ".join(causes) or "it did not answer after the spawn"
            raise VerbAbsentError(f"global store daemon not running at {groot} and could "
                                  f"not be started ({why})")
    rem = left()
    try:
        g = (hub_mod.global_call(op, args) if rem is None
             else hub_mod.global_call(op, args, timeout=rem, retries=0))
    except Exception as e:  # noqa: BLE001 — transport-level; typed by THE classifier
        # A daemon that went away between the probe and the write is absent,
        # a stall is busy, an undiallable path is neither (#req-amend).
        c = classify_transport_error(e, op=op, root=groot,
                                     timeout=rem if rem is not None else 60.0)
        raise type(c)(f"global store: {c}") from e
    if not g.get("ok"):
        raise VerbError(str(g.get("error")))
    return g.get("result", {})


def legacy_memory_partition_exists(root: Path, legacy: str) -> bool:
    """THE legacy-partition detector: is the pre-merge `memory-<project>`
    partition row present in this store?

    One place (task 3.6 #r10-amend S1, ch-bsd plan-3 r10 #s-1, 2026-10-19):
    the CLI had its own detector with a process cache while
    `memory_partition` had none on the no-snapshot branch, and the two
    disagreed on the same store — the split-brain family. Both use this now.

    A read-only open (the snapshot when there is one, else the primary
    catalog), CLOSED before returning and never cached: a cached read-only
    attach of the writer's file is bug-135, and a cached answer goes stale
    the moment a partition is created or merged. A store with no catalog file
    yet has no legacy partition. Open/read errors propagate to the caller.

    Call it only where no daemon holds the catalog (the absent branch), or
    with a snapshot present; under a live daemon the primary file is locked."""
    from refmatrix.store import Store
    s = Store(root, read_only=True)
    try:
        if not Path(s.db_path).exists():
            return False
        row = s._connect().execute(
            "SELECT 1 FROM partitions WHERE name=?", (legacy,)).fetchone()
        return row is not None
    finally:
        s.close()


def memory_partition(root: Path, *, timeout: "float | None" = None) -> str:
    """Legacy-aware memory partition (memory-<project> pre-merge, else the
    project partition). THE routing every memory verb must use — one handler
    skipping it caused the 0.21.1 / 0.25.x / 2026-09-06 split-brain family.

    `timeout` bounds the probe for budgeted callers (the hooks): the
    `partition_list` op takes the writer lock daemon-side, and with the
    library's two retries a held writer cost every prompt ~20 s on
    2026-09-14 (ch-bsd plan-2 r5 #b-1)."""
    import logging
    from refmatrix import daemon as daemon_mod, discovery, httpsock
    project = discovery.store_name(root)
    legacy = f"memory-{project}"
    if httpsock.in_host_for(root) is not None:
        # In this store's verb host (task 24.2 d8): the daemon's own lock-free read path, the
        # in-host replica probe below. Never `partition_list`, which waits on the writer.
        held = snapshot_read(root, lambda s: {"legacy": s._connect().execute(
            "SELECT 1 FROM partitions WHERE name=?", (legacy,)).fetchone() is not None},
            partition=None)
        return legacy if held["legacy"] else project
    # Busy is not absent (ch-bsd plan-3 r3 #s-3): a daemon that holds the
    # store raises (the caller must not write around it); NO daemon keeps
    # the project default — the bootstrap case.
    # The lock-free replica answers in milliseconds and never waits on the
    # writer; `partition_list` takes the writer lock daemon-side, so under a
    # watcher flush every budgeted caller timed out here (bsd-plan2-r7
    # re-measure, 2026-09-15). Daemon op only when there is no replica yet.
    try:
        from refmatrix import search as _search
        rs, rlock = _search.cached_replica(root)
        with rlock:
            row = rs._connect().execute(
                "SELECT 1 FROM partitions WHERE name=?", (legacy,)).fetchone()
        return legacy if row is not None else project
    except Exception as e:  # noqa: BLE001 — no replica yet (bootstrap window): the daemon decides
        logging.getLogger(__name__).debug("memory_partition: replica unavailable for %s (%s)", root, e)
    try:
        require_daemon(root, retries=0 if timeout is not None else 2)
    except VerbAbsentError:
        # NO daemon and no snapshot: read the partitions table ourselves, with
        # a closed-after read-only open (task 3.6 #r10-amend S1, ch-bsd plan-3
        # r10 #s-1, 2026-10-19). Returning the project partition blind here —
        # which is what bug-135's fix left once `cached_replica` stopped
        # caching the writer's file — split MCP `rmx_memory_add` (→ `p`) from
        # CLI `memory add` (→ `memory-p`) on a pre-merge, never-snapshotted
        # store. No daemon holds the catalog in this branch, so the open is safe.
        try:
            return legacy if legacy_memory_partition_exists(root, legacy) else project
        except Exception as e:  # noqa: BLE001 — typed for the caller, never guessed past
            raise VerbBusyError(
                f"no daemon for {root}, and its catalog could not be read to find the "
                f"memory partition ({type(e).__name__}: {e}) — another process holds it; "
                f"retry shortly") from e
    op_timeout = min(10.0, timeout) if timeout else 10.0
    try:
        # One attempt: a held writer does not free in 10 s, and a retried
        # probe multiplied every caller's wait by three (bsd-plan3-r4 #b-2).
        r = daemon_mod.call(root, "partition_list", {}, timeout=op_timeout, retries=0)
    except Exception as e:  # noqa: BLE001 — transport-level; typed by THE classifier
        # Op-level busy is BUSY (bsd-plan3-r4 #s-4): guessing here let the
        # write that follows land on the guessed partition once the lock
        # freed — the split-brain family this function exists to prevent.
        # A refused / missing socket is ABSENT, not busy (task 3.6 #2, ch-bsd
        # plan-3 r9 #s-1): raised as the classifier types it, and never
        # guessed past — the caller decides what absent means.
        raise classify_transport_error(e, op="partition_list", root=root,
                                       timeout=op_timeout) from e
    if r.get("ok"):
        if any(row.get("name") == legacy for row in r["result"].get("rows", [])):
            return legacy
        return project
    # An ANSWERED error (unknown op on an old daemon) is the one case the
    # project default is a legitimate guess — and it is said, never mute.
    logging.getLogger(__name__).warning(
        "memory_partition: partition_list answered an error for %s (%s); using %r",
        root, r.get("error"), project)
    return project


def project_partition(root: Path) -> str:
    """The project-store partition a verb uses when the caller names none, through THE
    resolver `discovery.resolve_partition` (`$RMX_PARTITION` → `.refmatrix/partition`
    marker → store name) that the CLI's `_resolve_partition` also calls (task 3.7 C7,
    remedy r1 R-B2). The CLI passes its `-p` value explicitly; MCP callers get this."""
    from refmatrix import discovery
    return discovery.resolve_partition(root)


# ---- verb-layer store access: the read snapshot and the no-daemon writer -----


def _writer_catalog_files(root: Path) -> "list[Path]":
    """Every file a WRITER may hold for this store: the rotation slots, the pre-rotation
    `catalog.duckdb` and the legacy pre-DuckDB file. `snapshot_read` refuses a replica that
    is any of them.
    The names are `store.WRITER_CATALOG_FILES`, the one list the git hooks' store gate is
    rendered from too (bug-212, 2026-11-11)."""
    from refmatrix.store import WRITER_CATALOG_FILES
    return [p for p in (root / name for name in WRITER_CATALOG_FILES) if p.exists()]


def snapshot_read(root: Path, fn: "Callable[[Any], dict]", *, partition: str) -> dict:
    """THE verb-layer reader: run `fn(store)` against a READ-ONLY store and return its dict
    with `source` added ("snapshot" | "in-process").

    Why (task 3.7 C3, spec review r1 B1, 2026-10-19): there was no verb-layer reader. The
    CLI's `_read_store` raises `ClickException` and falls to `_store_rw` (the writer slot),
    and `search.cached_replica` caches a Store for the life of the process — the bug-136
    hazard inside the long-lived `rmx mcp`. This helper:

    - opens `catalog.read.duckdb` read-only PER CALL and closes it; nothing is cached, so a
      rotated snapshot is seen by the very next call;
    - refuses a replica that is a symlink or the same file as a writer catalog (the active
      slot must never be read through the replica name) — a plain `VerbError`;
    - daemon up or busy with no snapshot yet → `VerbBusyError` worded as a read ("no read
      snapshot yet"); busy is never treated as absent;
    - daemon truly ABSENT → the store's primary catalog opened read-only in-process EVEN
      when an old snapshot exists (spec review r2 S2: with no daemon the snapshot is stale,
      and an in-process write would vanish from the next read).

    A partition with no row in the catalog reads as EMPTY: the read-only open's own fallback
    is partition id 1, which would answer from whichever partition owns that id."""
    from refmatrix import discovery, httpsock
    from refmatrix.store import Store
    root = Path(root)
    marker = httpsock.in_host_for(root)
    if marker is not None:
        # In the verb host of this store (task 24.2 d8, ADR 0008 #file-helpers): through
        # `Daemon.dispatch` -- the same in-flight entry, deadline drop and fast-exit check as an
        # op -- onto the daemon's own read path; never a second attach (bug-135).
        import time as _time
        left = (None if marker.deadline is None
                else max(0.001, marker.deadline - _time.monotonic()))
        try:
            r = marker.daemon.dispatch("snapshot_read", {"fn": fn, "partition": partition},
                                       left)
        except TimeoutError as e:
            raise classify_transport_error(e, op="snapshot_read", root=root,
                                           timeout=left or 0.0) from e
        if not r.get("ok"):
            raise VerbError(str(r.get("error")))
        return r["result"]
    st = discovery.daemon_status(root, retries=0)
    s = Store(root, partition=partition, read_only=True)
    if not st.get("up") and not st.get("busy"):
        primary = s._active_slot_path() or (s.root / s._backend.db_filename)
        if not primary.exists():
            raise VerbError(f"no refmatrix catalog at {root} ({primary.name} missing) — "
                            f"run `rmx init` first")
        s.db_path = primary
        source = "in-process"
    else:
        snap = root / "catalog.read.duckdb"
        if snap.is_symlink() or any(snap.exists() and snap.samefile(w)
                                    for w in _writer_catalog_files(root)):
            raise VerbError(f"{snap} is not the read snapshot (it resolves to a writer "
                            f"catalog); refusing to read the active slot through it")
        if not snap.exists():
            state = "up" if st.get("up") else "busy (alive, not answering)"
            raise VerbBusyError(
                f"no read snapshot yet for {root}: its daemon pid={st.get('pid')} is {state} "
                f"and has not produced catalog.read.duckdb; a read never opens the store "
                f"under a live daemon — retry after the daemon's first snapshot")
        s.db_path = snap
        source = "snapshot"
    try:
        con = s._connect()
        if con.execute("SELECT 1 FROM partitions WHERE name=?", (partition,)).fetchone() is None:
            s._partition_id = -1
        out = fn(s)
    finally:
        s.close()
    if not isinstance(out, dict):
        raise TypeError(f"snapshot_read: fn must return a dict, got {type(out).__name__}")
    return {**out, "source": source}


# The `rmx_memory` actions that write memory rows (bug-584 A1, ruling L519). `score` reads,
# `promote` writes the global store by name (its explicit route), and `brief` writes only with
# `save`.
MEMORY_WRITE_ACTIONS = frozenset({"add", "forget", "bulk_forget", "link", "retag",
                                   "reclassify", "dedup"})

# The `rmx_curate` actions refused store-less (bsd-0930 B3, bug-597, L525): every action
# writes rows (a flag or a purge), except a `forget` that previews (`dry_run`, its default;
# A1 (7): a dry run writes nothing and is not refused). Before this `writes_memory` had no
# `rmx_curate`, so `rmx forget` and `rmx verb run rmx_curate` from a store-less dir deleted the
# global store's memory rows.
CURATE_WRITE_ACTIONS = frozenset({"protect", "unprotect", "noise", "unnoise", "forget"})

# The graph-write verbs refused store-less (L528, green-0930f A1): each write action of their
# `Verb.writes` (`rmx_matrix`'s six, `rmx_canon` link, `rmx_derive_denotes`). They add no
# memory row, but the global store is memory-only, and from a store-less dir `_root()` hands
# them the global store: the misroute L516 refuses.
STORELESS_GRAPH_WRITE_VERBS = frozenset({"rmx_matrix", "rmx_canon", "rmx_derive_denotes"})


def writes_memory(name: str, args: dict) -> bool:
    """True when verb `name` called with `args` is a write the store-less refusal applies to
    (bug-584 A1, L519; bsd-0930 B3 and L528): it writes rows into the store it is called on,
    and from a dir with no project store that store is the global one. The name is fix-584's;
    since L528 the predicate covers more than memory rows: curate's flag and purge writes
    (`rmx_curate`, any entity kind) and the graph writes (`STORELESS_GRAPH_WRITE_VERBS`) too.

    Not such a write: an explicit global route (`rmx_memory_add` `to_global`, `rmx_focus`
    summarize `global_`, `rmx_memory` promote), a preview (`rmx_curate` forget with `dry_run`),
    and a bus, ring, taxonomy, rules or file-ingest write (the global store holds the bus, and
    refuses file ingest on its own, `store.is_memory_only_root`). Every write key of `VERBS`
    is either refused here or exempt with its reason
    (`tests/test_global_memory.py::test_every_write_verb_is_refused_storeless_or_exempt`)."""
    a = args or {}
    if name == "rmx_memory_add":
        return not a.get("to_global")
    if name in ("rmx_save_state", "rmx_change_subject"):
        return True
    if name == "rmx_memory_compile":
        return bool(a.get("apply"))
    if name == "rmx_memory":
        action = a.get("action")
        return action in MEMORY_WRITE_ACTIONS or (action == "brief" and bool(a.get("save")))
    if name == "rmx_focus":
        return (a.get("action") == "summarize" and bool(a.get("promote"))
                and not (a.get("global_") or a.get("global")))
    if name == "rmx_curate":
        action = a.get("action")
        if action == "forget":
            return not a.get("dry_run", True)
        return action in CURATE_WRITE_ACTIONS
    if name in STORELESS_GRAPH_WRITE_VERBS:
        w = VERBS[name].writes
        return w is True or a.get("action") in w
    return False


def refuse_storeless_verb_write(name: str, args: dict, cwd: Path) -> None:
    """THE store-less refusal of a verb call whose store came from the caller's directory
    (bug-584 A1, bug-594; L516, L519): `rmx verb run` and the MCP server's cwd fallback call
    it before the verb runs. Raises `discovery.StorelessMemoryWrite` when `writes_memory` and
    `discovery.refuse_storeless_memory_write` say so; `rmx_save_state`'s `memory_dir` is its
    source. Before it, an MCP `rmx_memory_add` or `rmx_save_state` with no daemon reached
    `local_write(create=True)` on `<cwd>/.refmatrix` and made a store wherever the client ran
    (bug-594), and `rmx verb run` wrote the global store."""
    if not writes_memory(name, args):
        return
    from refmatrix import discovery
    md = (args or {}).get("memory_dir")
    # A2: neither `rmx verb run` nor the MCP server has a `--global` flag, so the refusal names
    # the home dir route, never the flag.
    discovery.refuse_storeless_memory_write(
        Path(cwd), [Path(md).expanduser().resolve()] if md else [], global_flag=False)


def local_write(root: Path, fn: "Callable[[Any], dict]", *, partition: "str | None",
                create: bool = False) -> dict:
    """THE no-daemon writer: open the store read-write in-process, run `fn(store)`, CLOSE,
    and return `fn`'s dict with `source: "in-process"`.

    Why one helper (task 3.7 C4a, spec review r2 S2): today's CLI serves writes in-process
    when NO daemon runs and the suite depends on it; the verbs keep that, through one place
    shaped like `_memory_write`'s local fallback. Callers reach it on `VerbAbsentError` ONLY
    — never busy, never an undiallable socket path: opening the writer slot under a live
    daemon is the 2026-09-14 lock crash. A call that reads AND writes does its reads inside
    `fn` on this handle; holding a `snapshot_read` in-process handle while this opens is
    bug-135's `StaleDuckDBInstance … already attached` (spec review r3 M3).

    It is one of the TWO checked in-process openers (`cli._store_rw()` is the other; bug-212
    r4, ruling L72, 2026-11-13): before `fn` runs it calls `store.refuse_tracked_catalog_open`
    and raises its refusal as a `VerbError`, so no verb, MCP fallback, save-state promote or
    CLI bypass writes a catalog git tracks. `partition=None` is the store's own default
    partition. `create=True` lets the catalog not exist yet (opening creates it): `rmx init`,
    and the three bootstrap fallbacks whose hand-rolled `Store(root)` always created it
    (`change_subject`, MCP `rmx_memory_add`, the save-state promote) -- routing them here
    changes only the tracked-catalog check, not what they do on a store with no catalog."""
    from refmatrix import httpsock
    from refmatrix.store import Store, TrackedCatalogRefused, refuse_tracked_catalog_open
    if httpsock.in_host() is not None:
        # task 24.2 d8: C4a is the ABSENT path, and inside the verb host the daemon is present:
        # opening the writer slot here would open it under the writer.
        raise VerbError(f"local_write refused inside the verb host of {root}: the daemon is "
                        f"present, so the write goes through it (C4a is the absent path only)")
    s = Store(Path(root), partition=partition)
    if not create and not s.db_path.exists():
        raise VerbError(f"no refmatrix catalog at {root} ({s.db_path.name} missing) — "
                        f"run `rmx init` first")
    try:
        refuse_tracked_catalog_open(s.root, s.db_path)
    except TrackedCatalogRefused as exc:
        raise VerbError(str(exc)) from exc
    try:
        out = fn(s)
    finally:
        s.close()
    if not isinstance(out, dict):
        raise TypeError(f"local_write: fn must return a dict, got {type(out).__name__}")
    return {**out, "source": "in-process"}


# ---- the queued fourth outcome (23.1 R11.4 on the interim spool; task-hook-writes-queue) ----

# The time `_write_or_local`'s queued path keeps back from the caller's deadline for the
# enqueue itself, so a dial that times out still leaves room to append the entry inside the
# hook's `--timeout`; and the shortest dial worth making (below it, enqueue without dialing).
ENQUEUE_RESERVE_S = 1.0
MIN_DIAL_S = 0.5
# The ONE wording of a queued write (R11.4). Not inside `classify_transport_error`: that
# returns errors, and a queued promote is a success.
QUEUED_WRITE_MSG = ("daemon busy: queued {name} for the next drain; it is applied when the "
                    "writer frees")
HOOK_WRITES_QUEUE = "hook_writes"


def _enqueue_hook_write(root: Path, op: str, payload: dict, *, partition: str,
                        subject: "str | None", origin: str, why: str) -> dict:
    """Append the R11.2 entry and return the queued result. A spool that cannot take it
    raises `VerbError` naming why the write was queued, the path and the OS error (D6: an
    enqueue that fails is not a queued promote; it stays loud). The enqueue is reached only
    when the write was not confirmed inside the caller's timeout, and the message says so:
    PreCompact's L204 ledger counts such a failure as a commit deferred by the bound."""
    from refmatrix import hook_writes
    name = payload["name"]
    entry = {"op": op, "partition": partition, "name": name, "args": dict(payload),
             "subject": subject, "origin": origin, "ts": payload["updated_at"]}
    try:
        path = hook_writes.enqueue(root, entry)
    except OSError as exc:
        raise VerbError(f"{name} was not confirmed within the timeout ({why}) and could not "
                        f"be queued to {hook_writes.spool_dir(root)}: {type(exc).__name__}: "
                        f"{exc}; the write was NOT saved") from exc
    return {"queued": name, "queue": HOOK_WRITES_QUEUE, "source": "queue", "spool": str(path)}


def _write_or_local(root: Path, op: str, payload: dict, *, timeout: float,
                    local: "Callable[[Any], dict] | None", partition: str,
                    queue: "str | None" = None, deadline: "float | None" = None,
                    subject: "str | None" = None, origin: "str | None" = None,
                    local_create: bool = False) -> dict:
    """One daemon WRITE, single attempt (C4/C5), with `local_write` as the absent-daemon
    bootstrap (C4a). Busy, refused and undiallable all raise from `_call`; only
    `VerbAbsentError` reaches the in-process store.

    `queue="hook_writes"` adds the FOURTH outcome (23.1 R11.4, task-hook-writes-queue, L212,
    2026-11-24; bug-309: 72 of 136 Stop-hook promotes timed out on a held writer). For a
    best-effort writer whose id has no consumer outside the entry: a BUSY daemon (the probe
    says busy, or the dial raised `VerbBusyError`) appends a durable spool entry and returns
    `{"queued": <name>, "queue": "hook_writes", "source": "queue"}` instead of raising.
    - `deadline` (a `time.monotonic()` value) is required with `queue=`: ONE probe
      (`require_daemon(retries=0)`) classifies the daemon, then the dial gets
      `deadline - now - ENQUEUE_RESERVE_S`; under `MIN_DIAL_S` there is no dial and the
      entry is appended directly, so the whole path fits the caller's budget.
    - `payload` must carry `updated_at` (the authoring time, also the entry's `ts`): the
      dial and the entry are the same write, and `Store.add_memory`'s guard makes the one
      that lands second a no-op.
    - `local=None` (allowed only with `queue=`): an ABSENT daemon raises `VerbAbsentError`
      and queues nothing -- an absent daemon will not drain the spool, and a hook must not
      open the Store (constitution VII). Refused and undiallable still raise.
    `subject` (the label the entry files under) and `origin` ride in the entry. `timeout`
    is the non-queued path's dial budget. `local_create` is `local_write`'s `create=` (the
    save-state promote's bootstrap creates a missing catalog, as it always has)."""
    full = {**payload, "partition": partition}
    if queue is None:
        if local is None:
            raise VerbArgsError("_write_or_local: local=None is allowed only with queue=")
        try:
            res = _call(root, op, full, timeout=timeout, retries=0, write=True)
        except VerbAbsentError:
            return local_write(root, local, partition=partition, create=local_create)
        return {**res, "source": "daemon"}

    import time as _time
    from refmatrix import hook_writes
    if queue != HOOK_WRITES_QUEUE:
        raise VerbArgsError(f"_write_or_local: unknown queue {queue!r}")
    if deadline is None:
        raise VerbArgsError("_write_or_local: queue= requires deadline=")
    if op not in hook_writes.OPS:
        raise VerbArgsError(f"_write_or_local: {op!r} cannot be queued "
                            f"({', '.join(hook_writes.OPS)} only)")
    if origin not in hook_writes.ORIGINS:
        raise VerbArgsError(f"_write_or_local: origin {origin!r} is not one of "
                            f"{', '.join(hook_writes.ORIGINS)}")
    ts = payload.get("updated_at")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)):
        raise VerbArgsError("_write_or_local: a queued write's payload needs a numeric "
                            "updated_at (its authoring time)")

    def _enqueue(why: str) -> dict:
        return _enqueue_hook_write(root, op, payload, partition=partition, subject=subject,
                                   origin=origin, why=why)

    try:
        require_daemon(root, retries=0)
    except VerbBusyError as exc:
        return _enqueue(str(exc))
    except VerbAbsentError:
        if local is None:
            raise
        return local_write(root, local, partition=partition, create=local_create)
    left = deadline - _time.monotonic() - ENQUEUE_RESERVE_S
    if left < MIN_DIAL_S:
        return _enqueue(f"under {MIN_DIAL_S:g}s of the budget left for a dial after the "
                        f"{ENQUEUE_RESERVE_S:g}s enqueue reserve")
    try:
        res = _dial(root, op, full, timeout=left, retries=0, write=True)
    except VerbBusyError as exc:
        return _enqueue(str(exc))
    except VerbAbsentError:
        if local is None:
            raise
        return local_write(root, local, partition=partition, create=local_create)
    return {**res, "source": "daemon"}


# ---- payload builders (shared by verbs AND bespoke CLI routing) ------------


def payload_context(ref: str, *, degree: int = 0, expand: int = 0,
                    hit_lines: str = "first", max_entities: int | None = None,
                    max_tokens: int | None = None, linkage: str | None = None,
                    fuse: bool = False, strict: bool = False,
                    include_sessions: bool = False,
                    grep_backstop: bool = True, fmt: str = "json") -> dict:
    """The daemon `context` op payload — the one place its arg names exist."""
    payload = {
        "ref": ref, "format": fmt, "degree": degree, "expand": expand,
        "hit_lines": hit_lines, "fuse": fuse, "strict": strict,
        "include_sessions": include_sessions, "grep_backstop": grep_backstop,
        "entities_explicit": max_entities is not None,
        "tokens_explicit": max_tokens is not None,
    }
    if max_entities is not None:
        payload["max_entities"] = max_entities
    if max_tokens is not None:
        payload["max_tokens"] = max_tokens
    if linkage:
        payload["linkages"] = [linkage]
    return payload


def payload_query(dsl: str) -> dict:
    """The daemon `query` op payload. The op reads `expr` — sending `dsl`
    was the parity audit's finding 1 (a dead tool from day one)."""
    return {"expr": dsl}


_DURATION_UNITS = {"s": 1.0, "m": 60.0, "h": 3600.0, "d": 86400.0, "w": 604800.0}


def parse_duration(text: str) -> float:
    """`30m`, `1h`, `7d`, `2w` (or bare seconds) -> seconds. VerbError on junk."""
    t = str(text).strip().lower()
    if not t:
        raise VerbError("empty duration")
    if t[-1] in _DURATION_UNITS:
        try:
            return float(t[:-1]) * _DURATION_UNITS[t[-1]]
        except ValueError as e:
            raise VerbError(f"bad duration {text!r}") from e
    try:
        return float(t)
    except ValueError as e:
        raise VerbError(f"bad duration {text!r}; use 30m / 1h / 7d / bare seconds") from e


def mt_excluded(mtype: "str | None", patterns) -> bool:
    """True when `mtype` matches any glob in `patterns` (fnmatchcase, so
    `session/*` hides session/recall-state + session/digest)."""
    if not patterns:
        return False
    from fnmatch import fnmatchcase
    m = mtype or ""
    return any(fnmatchcase(m, pat) for pat in patterns)


def global_recall_rows(q: "str | None", *, k: int, recent: bool,
                       since_s: "float | None", timeout: float,
                       retries: int = 2) -> list[dict]:
    """Rows from the hub-owned global behavior store, routed through ITS
    daemon (never a direct Store open). Lexical/recent only — no embedder —
    so the always-on hooks stay cheap. No global store on this machine → [].
    A global store that does not ANSWER raises VerbError — the caller decides
    whether that is fatal (scope=global) or a warning on a merged answer
    (scope=both); it is never a silent project-only answer (ch-bsd plan-3
    #sk-7)."""
    from refmatrix import hub as hub_mod
    if not hub_mod.global_store_root().exists():
        return []
    if recent:
        op, args = "memory_recent", {"since_seconds": since_s, "limit": k}
    elif q:
        op, args = "memory_search", {"query": q, "limit": k}
    else:
        return []
    groot = hub_mod.global_store_root()
    try:
        # `retries=0` from budgeted callers: the library default retried a
        # 30 s timeout three times on a held global store (bsd-plan2-r6 #b-1).
        resp = hub_mod.global_call(op, args, timeout=timeout, retries=retries)
    except Exception as e:  # noqa: BLE001 — transport-level; typed by THE classifier
        # Task 3.7 R53 (ch-bsd plan-3 r12 #m-2): this said "global store <op>
        # failed: <raw errno>" as one plain VerbError for a held, a stopped and a
        # refused global daemon alike. Typed like `global_write`: absent, busy,
        # or undiallable — the caller's scope=both warning can now tell them apart.
        c = classify_transport_error(e, op=op, root=groot, timeout=timeout)
        raise type(c)(f"global store: {c}") from e
    if not resp.get("ok"):
        raise VerbError(f"global store {op} failed: {resp.get('error')}")
    rows = resp.get("result", {}).get("rows", [])
    for r in rows:
        r["scope"] = "global"
    return rows


def merge_scope(project_rows: list, global_rows: list, k: int, scope: str) -> list:
    """Combine project + global recall. `both` round-robins so global behavior
    memories are guaranteed representation, not truncated behind project hits."""
    for r in project_rows:
        r.setdefault("scope", "project")
    for r in global_rows:
        r.setdefault("scope", "global")
    if scope == "global":
        return global_rows[:k]
    if scope == "project":
        return project_rows[:k]
    out, seen = [], set()
    pi = gi = 0
    while len(out) < k and (pi < len(project_rows) or gi < len(global_rows)):
        if pi < len(project_rows):
            r = project_rows[pi]; pi += 1
            if r.get("name") not in seen:
                seen.add(r.get("name")); out.append(r)
        if len(out) >= k:
            break
        if gi < len(global_rows):
            r = global_rows[gi]; gi += 1
            if r.get("name") not in seen:
                seen.add(r.get("name")); out.append(r)
    return out


def attach_context(root: Path, rows: list[dict], degree: int,
                   partition: "str | None" = None,
                   warnings: "list[str] | None" = None,
                   *, timeout: float) -> list[dict]:
    """degree>0: stash a rendered context bundle on each row (`row["context"]`)
    via the daemon `context` op — the same op `rmx context` uses. A row whose
    bundle failed carries `context=None` AND `context_error=<why>`, and the
    failure is appended to `warnings` when given — degraded, never silently
    (ch-bsd plan-3 #sk-7)."""
    if degree <= 0:
        return rows
    from refmatrix import daemon as daemon_mod
    try:
        require_daemon(root)
    except VerbError as e:      # busy or absent — named, never a bare skip
        if warnings is not None:
            warnings.append(f"context: {e}; no bundles attached")
        return rows
    for row in rows:
        err = None
        try:
            payload = {"ref": row["name"], "format": "text", "degree": degree,
                       "entities_explicit": False, "tokens_explicit": False}
            if partition:
                payload["partition"] = partition
            resp = daemon_mod.call(root, "context", payload, timeout=timeout,
                                   retries=2 if timeout >= 120.0 else 0)
            if resp.get("ok"):
                row["context"] = resp.get("result", {}).get("body")
            else:
                row["context"] = None
                err = str(resp.get("error"))
        except Exception as e:  # noqa: BLE001 — named on the row, not dropped
            row["context"] = None
            err = str(e)
        if err:
            row["context_error"] = err
            if warnings is not None:
                warnings.append(f"context for {row.get('name')!r}: {err}")
    return rows


def payload_memory_recall(query: str, *, k: int, kinds: "list[str] | None",
                          fuse: bool, rerank: "bool | None",
                          partition: "str | None" = None,
                          cue_terms: "list[str] | None" = None) -> dict:
    """The daemon `memory_recall` op payload — one place for its arg names."""
    payload: dict = {"query": query, "k": k, "kinds": list(kinds or ["memory"]),
                     "fuse": bool(fuse)}
    if cue_terms:
        payload["cue_terms"] = list(cue_terms)
    if rerank is not None:
        payload["rerank"] = bool(rerank)
    if partition:
        payload["partition"] = partition
    return payload


def payload_ingest(path: str, *, source: str = "auto", semantic: bool = True,
                   partition: "str | None" = None) -> dict:
    """The daemon whole-path ingest payload (`ingest_path` blocking op and
    `ingest_path_start` job op share it) — one place for its arg names."""
    payload: dict = {"path": str(path), "source": source, "semantic": bool(semantic)}
    if partition:
        payload["partition"] = partition
    return payload


def recent_rows(fetch: Callable[["float | None", int], list], *, k: int,
                patterns, since_seconds: "float | None",
                widen_if_empty: bool) -> "tuple[list[dict], bool]":
    """THE recent-mode row rule, shared by the daemon-routed verb and the CLI's
    daemon-down reader fallback (ch-bsd plan-3 #sk-4: the fallback used to be
    a second copy). `fetch(since_seconds, limit)` returns newest-first rows.
    Over-fetch ×10 when an mtype filter is active so k survive it; when the
    window is empty and it was a DEFAULT window, widen to newest-k regardless
    of age (an empty orient pass is worse than an older one). Returns
    (rows, widened)."""
    effective_k = k * 10 if patterns else k
    rows = [r for r in fetch(since_seconds, effective_k)
            if not mt_excluded(r.get("mtype"), patterns)][:k]
    if rows or not widen_if_empty:
        return rows, False
    rows = [r for r in fetch(None, effective_k)
            if not mt_excluded(r.get("mtype"), patterns)][:k]
    return rows, True


def ann_similarity(distance: float) -> float:
    """Cosine similarity (higher = closer) from a Lance L2 distance over
    L2-normalized vectors: ‖a−b‖² = 2(1 − cos) → cos = 1 − d²/2."""
    return 1.0 - (distance * distance) / 2.0


def display_score(h: dict) -> "float | None":
    """Higher = better, agreeing with rank order. A fused hit carries an RRF
    `score`; a pure-dense hit an L2 `distance` converted to cosine."""
    if h.get("fused"):
        sc = h.get("score")
        return float(sc) if isinstance(sc, (int, float)) else None
    d = h.get("distance")
    if d is None:
        d = h.get("score")  # pure-dense legacy hit shape
    return ann_similarity(float(d)) if isinstance(d, (int, float)) else None


def annotate_hit(m: dict, h: dict) -> dict:
    """Stamp the honest ranking fields on a recalled memory row: `score`
    (display score), `distance` (raw L2, kept), `fused`, plus `reranked` /
    `replica` when the hit carries them. ONE place, so MCP rows and CLI rows
    carry the same fields (ch-bsd plan-3 #sk-4)."""
    m["score"] = display_score(h)
    m["distance"] = h.get("distance")
    m["fused"] = bool(h.get("fused"))
    for extra in ("reranked", "replica"):
        if h.get(extra):
            m[extra] = True
    return m


# Set by `rmx mcp` (`mcp.serve_stdio`): this process outlives the Claude session it was spawned
# in, so nothing in its own environment names the CURRENT session (bug-109).
_LONG_LIVED = False


class SessionResolution(typing.NamedTuple):
    """`(session, source)`; unpacks like bug-109's 2-tuple, so its callers keep working."""
    session: "str | None"
    source: str


class SessionUnresolved(VerbError):
    """A WRITE whose session did not resolve (task 21.1 D2): it is refused, never routed to
    the newest ring or the default id. The message names the sources tried."""


# The caller context lives in `refmatrix.caller` (below telemetry and use_observations, which read
# it without importing this module); these are the same objects under their verb-layer names.
from refmatrix.caller import CALLER, Caller, caller, push_caller  # noqa: E402,F401


# task 24.4 B4 (L443): the synchronous deadline, in seconds, of the verb host and of the mod's route
# client: the most a sync request (and every `rmx_job` poll) may wait. It sits below the engine's
# 30 s `$.http.fetch` abort (re-probe row 21). One number: `verbs_host` reads it for its ceiling,
# `modgen` uses it as the threshold of `modes` and emits it into `verbs.ts`, and an action with no
# bound of its own DECLARES it in `@verb(timeouts=...)` instead of `None` (a `None` is "may outrun
# any budget": submit-then-poll).
SYNC_DEADLINE_S = 25.0


def verb_timeout(name: str, action: "str | None" = None) -> "float | None":
    """The default bound `@verb(timeouts=...)` declares for `name` (R13): the entry for `action`,
    else the `"*"` entry. `None` is a deliberate "unbounded". An undeclared verb or action is a
    programming error and raises: no body invents a bound of its own."""
    v = VERBS[name]
    t = v.timeouts or {}
    if action is not None and action in t:
        return t[action]
    if "*" in t:
        return t["*"]
    raise KeyError(f"{name}: no declared timeout for action {action!r} (declared: {sorted(t)})")


def resolve_session_source(root: Path, session: "str | None" = None, *,
                           envelope: "dict | None" = None,
                           purpose: typing.Literal["write", "read", "event"]
                           ) -> SessionResolution:
    """THE session resolver (bug-109, extended by task 21.1 D1/D2). `source` is one of
    explicit / caller / envelope / pointer / env / latest / default / none.

    Order: `session` (explicit) → `CALLER.session` (task 24.2a d1: the mod's own session; with
    `CALLER.in_host` and nothing named the ladder below NEVER runs, d2) →
    `envelope["session_id"]` (a hook's stdin envelope) →
    long-lived (`rmx mcp`): the pid pointer for `os.getppid()`, then `$RMX_SESSION`;
    per-call: `$RMX_SESSION`, then the pointer for the pid `owner_lookup()` returns → the
    TAIL of `purpose`, which is REQUIRED so every caller states what it does with the answer:
      read  → the newest ring, labelled `latest` (the ONE allowed `latest_session` call in
              src/), else `default`;
      write → raises `SessionUnresolved` naming the sources tried (D2: bug-109 wrote a note
              into the newest ring, another session's whenever two ran at once);
      event → `(None, "none")`: telemetry rows and events carry `session: null`, never a
              guess (the round-4 #m-2 rule).
    `CLAUDE_CODE_SESSION_ID` is read by no session resolver: the MCP server's copy is a
    snapshot of its spawn and names a dead session after `/resume` or `/clear` (live
    2026-10-14). (One path does read it, and is no resolver: the hook's curator line,
    `verbs._curator_hook_session`, keys its once-per-session dedupe on it.) A miss is
    recorded for every purpose (round-7 #s-4): `owner-lookup-failed` when the process lookup
    failed, `pointer-unresolved` when an owner was found, `$CLAUDE_PID` is set or the
    process is long-lived; nothing in a plain terminal, which has no pointer to miss. There
    is no switch to turn that off for some invocations: GREEN's `record_miss` gate dropped the
    misses of `unknown` / `interactive` / `internal` calls to suit one test's fixture, against
    R9's "a miss is recorded exactly as bug-109 records it" (21.1 ch-bsd r1 #b2, spec rev
    round 13, 2026-10-19). A row that cannot be written is said on stderr
    (`stm.say_unrecorded`, #s2)."""
    import os
    from refmatrix import stm as stm_mod
    if purpose not in ("write", "read", "event"):
        raise ValueError(f"resolve_session_source: unknown purpose {purpose!r}")
    if session:
        return SessionResolution(session, "explicit")
    c = CALLER.get()
    if c is not None and c.session:
        return SessionResolution(c.session, "caller")
    if envelope and envelope.get("session_id"):
        return SessionResolution(str(envelope["session_id"]), "envelope")
    if c is not None and c.in_host:
        # d2 (task 24.2a): the host's process ancestry is launchd's, so ANY ladder answer there
        # is a guess. Said once per call, recorded as a miss of its own (never as
        # `pointer-unresolved`, which names a ladder that did not run).
        if not stm_mod.record_pointer_error("host-no-session", root=root, owner=None,
                                            long_lived=False, purpose=purpose):
            stm_mod.say_unrecorded("host-no-session")
        if purpose == "event":
            return SessionResolution(None, "none")
        raise SessionUnresolved(
            "SessionUnresolved: the host was given no session for this call (a call from the "
            "mod names its session; the host never guesses one from a process ancestry)")
    if _LONG_LIVED:
        owner, status = os.getppid(), "found"
    else:
        owner, status = stm_mod.owner_lookup()
    env = os.environ.get("RMX_SESSION")
    if _LONG_LIVED:
        ptr = stm_mod.read_pid_pointer(owner, root=root) if owner else None
        if ptr:
            return SessionResolution(ptr, "pointer")
        if env:
            return SessionResolution(env, "env")
    else:
        if env:
            return SessionResolution(env, "env")
        ptr = stm_mod.read_pid_pointer(owner, root=root) if owner else None
        if ptr:
            return SessionResolution(ptr, "pointer")
    if status == "failed":
        if not stm_mod.record_pointer_error("owner-lookup-failed", root=root, owner=None,
                                            long_lived=_LONG_LIVED, purpose=purpose):
            stm_mod.say_unrecorded("owner-lookup-failed")
    elif _LONG_LIVED or owner or os.environ.get("CLAUDE_PID"):
        if not stm_mod.record_pointer_error("pointer-unresolved", root=root, owner=owner,
                                            long_lived=_LONG_LIVED, purpose=purpose):
            stm_mod.say_unrecorded("pointer-unresolved")
    if purpose == "write":
        tried = "explicit session, hook envelope, " + (
            f"pid pointer for the server's parent pid {owner}, $RMX_SESSION" if _LONG_LIVED
            else f"$RMX_SESSION, pid pointer for owner {owner if owner else '(none found)'}")
        raise SessionUnresolved(
            f"SessionUnresolved: no session for this write (tried {tried}); "
            f"pass --session / set RMX_SESSION, or let the input hook write the pointer")
    if purpose == "event":
        return SessionResolution(None, "none")
    latest = stm_mod.latest_session(root)
    if latest:
        return SessionResolution(latest, "latest")
    return SessionResolution(stm_mod.session_id(), "default")


# ---- the verbs -------------------------------------------------------------


@verb("rmx_context",
      "Token-budgeted context bundle for a symbol/concept (anchor + typed "
      "neighbors + helix staleness notes). expand=N adds source lines per "
      "code hit; hit_lines=nums|text lists every hit line per file.",
      timeouts={"*": SYNC_DEADLINE_S})
def context(root: Path, ref: str, *, degree: int = 1, expand: int = 0,
            hit_lines: typing.Literal["first", "nums", "text"] = "first",
            max_entities: int | None = None, max_tokens: int | None = None,
            linkage: str | None = None, fuse: bool = False,
            strict: bool = False, include_sessions: bool = False,
            grep_backstop: bool = True, session: str | None = None) -> dict:
    """The MCP `rmx_context` route (task 21.1 R3: `source=context-mcp`). The query.log row is
    written HERE, on the caller side — never inside the daemon op, never under its writer
    lock — and so are the call's recall events (R11) and its `context_by_name` uses (R12),
    over the payload the MCP server writes (`json.dumps(result, default=str)`)."""
    import json as _json
    from refmatrix import context as context_mod, discovery, telemetry as tel
    inv = tel.invocation_source()
    payload = payload_context(
        ref, degree=degree, expand=expand, hit_lines=hit_lines,
        max_entities=max_entities, max_tokens=max_tokens, linkage=linkage,
        fuse=fuse, strict=strict, include_sessions=include_sessions,
        grep_backstop=grep_backstop)
    payload["partition"] = discovery.store_name(root)
    with tel.log_query(None, kind="context", body=ref, source="context-mcp", root=root) as t:
        session = tel.resolve_event_session(root, session=session)
        t.session = session
        result = _call(root, "context", payload, timeout=verb_timeout("rmx_context"))
        items = result.pop("items", None) or []
        out = result
        body = result.get("body")
        if isinstance(body, str):
            try:
                parsed = _json.loads(body)
            except ValueError:
                parsed = None
            if isinstance(parsed, dict):
                # The op's warnings ride beside the body (an unreranked answer,
                # ch-bsd r6 #s-2); parsing the body must not drop them.
                if result.get("warnings"):
                    # MERGED with the body's own (score-time) warnings, never
                    # overwriting them (ch-bsd r8 #m-2).
                    parsed["warnings"] = list(parsed.get("warnings") or []) + [
                        w for w in result["warnings"]
                        if w not in (parsed.get("warnings") or [])]
                out = parsed
        t.cardinality = int(out.get("total_neighbors") or 0) if isinstance(out, dict) else None
    text = _json.dumps(out, default=str)
    tel.emit_context_call(root, ref=ref,
                          items=context_mod.name_spans(text, items),
                          payload=text.encode("utf-8"), query_id=t.query_id,
                          session=session, invocation=inv, turn=_live_turn(root, session))
    return out


@verb("rmx_query",
      "Run a refmatrix DSL query in the current project "
      "(e.g. 'mentions:parser AND defines:parser').",
      timeouts={"*": SYNC_DEADLINE_S})
def query(root: Path, dsl: str) -> dict:
    from refmatrix import discovery
    payload = {**payload_query(dsl), "partition": discovery.store_name(root)}
    return _call(root, "query", payload, timeout=verb_timeout("rmx_query"))


@verb("rmx_memory_add",
      "Add or update a durable memory in the project memory store "
      "(daemon-routed write; legacy-aware partition).",
      writes=True, timeouts={"*": 30.0}, idempotent_by={"*": "transaction"},
      tier="both", hub_clamped={"*"})
def memory_add(root: Path, name: str, content: str, *,
               mtype: str = "observation",
               tags: list[str] | None = None,
               metadata: dict | None = None,
               protect: bool = False, to_global: bool = False) -> dict:
    """`to_global` writes to the shared cross-project behavior store through
    the hub (CLI `--global`); otherwise this project's memory partition.

    Tags outside the shared vocabulary come back as `tag_warnings` (task 3.7
    #fam-taxonomy, spec review r1 M6: the CLI printed that note, MCP adds never
    got it). Soft: the write always happens, and a corrupt vocabulary is itself
    the warning, never a block."""
    from refmatrix import taxonomy as tax
    warns = tax.tag_warnings(tags or [])
    payload = {"name": name, "content": content, "mtype": mtype, "tags": tags,
               "metadata": metadata, "protected": protect}
    res = _memory_add_write(root, payload, to_global=to_global,
                            timeout=verb_timeout("rmx_memory_add"))
    return {**res, "tag_warnings": warns} if warns else res


def _memory_add_write(root: Path, payload: dict, *, to_global: bool, timeout: float) -> dict:
    from refmatrix import httpsock
    # On the hub the store IS the global one (task 24.3 d6): every add is `global_write`'s
    # path, whichever verb carried it (`rmx_memory_add`, `rmx_memory` action=add).
    if to_global or httpsock.in_hub() is not None:
        # DELIBERATELY unbounded (`timeout=None`), unlike the `promote` action's
        # global write, which passes its remaining budget. The difference is the
        # caller, not an oversight: `memory add --global` is a user-initiated
        # plain write with no budget over it, and the documented choice there is
        # to wait rather than drop the write. `promote` runs under the memory
        # group's read budget and promised 10 s (ch-bsd plan-3 r7 #b-2's
        # sibling). Both go through ONE helper since task 3.5 (r8 #s-2,
        # 2026-10-19): the two had diverged on whether an absent global daemon
        # is started.
        return global_write("memory_add", payload)
    return _call(root, "memory_add", {**payload, "partition": memory_partition(root)},
                 timeout=timeout, write=True)


_RECALL_DESCRIPTIONS = {
    "query": "Natural-language query for dense ANN recall; empty/omitted with no "
             "other mode means recent=true",
    "k": "Max memories returned (CLI `-k`; default 10)",
    "scope": "project: this store; global: the shared behavior store; both: "
             "round-robin merge (what the SessionStart hook uses)",
    "kinds": "Entity kinds to recall from (default ['memory']; add 'doc' for "
             "ingested .md memory files)",
    "fuse": "RRF-fuse dense ANN with symbolic content_rank (BM25); opt-in",
    "rerank": "Cross-encoder rerank of the dense shortlist; omit for the daemon's "
              "RMX_RERANK default",
    "since_seconds": "recent-mode window in seconds (programmatic twin of `since`)",
    "since": "recent-mode window: 30m / 1h / 7d / 2w or bare seconds",
    "recent": "Newest-first by created_at, no embedder needed",
    "session_start": "recent with a 7d default window, widened to newest-k when "
                     "empty (the SessionStart hook mode)",
    "exclude_mtype": "mtype globs to drop (fnmatch); default ['session/*'] hides "
                     "save-state handoffs + STM digests — pass [] for none (subject rows "
                     "follow include_subjects either way)",
    "include_session": "Opt back into session/* cards (same as exclude_mtype=[])",
    "include_subjects": "Opt back into live subject rows (hidden by default: a subject is a "
                        "compile artefact whose members are the hits); a stale subject "
                        "stays hidden",
    "pack": "Add `text`: the pointer-first pack (one `- name — hook  (fetch)` line per "
            "hit, whole bodies while they fit, a `+N more` trailer) under max_bytes",
    "max_bytes": "UTF-8 byte budget of the pack's `text`; default the channel's "
                 "hook_budget entry (RMX_HOOK_BUDGET_BYTES overrides)",
    "subject": "Recall the leaves filed under a subject (id, subject_<slug>, or "
               "bare label), newest first",
    "degree": ">0 attaches a context bundle (body + one-hop neighbours) per row",
    "timeout": "Budget in seconds for the WHOLE recall (partition probe, recall, "
               "per-hit fetch, global store, context); past it the call fails "
               "as busy. The hooks pass 5 / 10; omit for the library defaults",
}


# The words of the one no-daemon, no-worker refusal (task 25.1 R5, d8): the hook modes record it
# through the existing degrade recorder (`outcome: "error"`, `error: "VerbAbsentError: …"`) and
# exit 0; interactive / MCP callers reach it only when even `shared_embedder` had no replica.
RECALL_ABSENT_MSG = ("memory recall needs the daemon up (dense embedder lives there) "
                     "or a replica + shared model workers")

# The line `_dense_legs` adds to `warnings` naming the HEALTHY leg that served (R5: the hub
# worker's replica, or the daemon RPC). It rides the warnings list so an MCP caller sees it, but
# it reports, it does not warn: the CLI prints it only under `memory recall --verbose` (task
# 25.1 rev 7 F6, 2026-11-13). The no-daemon leg is a degrade and stays a real warning.
RECALL_LEG_PREFIX = "recall leg: "


def is_recall_leg_line(w: str) -> bool:
    return str(w).startswith(RECALL_LEG_PREFIX)


def recall_patterns(exclude_mtype: "list[str] | None", *, include_session: bool,
                    include_subjects: bool) -> "list[str]":
    """THE recall exclusion globs (task 25.1 R2, 19.1 R2): `exclude_mtype` when given, else
    `session/*` unless `include_session`; `subject` is added unless `include_subjects`. A
    subject row is a compile artefact (its members are the hits), and the fixture's five
    subjects took the per-prompt top slots at HEAD."""
    base = (list(exclude_mtype) if exclude_mtype is not None
            else ([] if include_session else ["session/*"]))
    if not include_subjects and "subject" not in base:
        base.append("subject")
    return base


def is_stale_subject(row: dict) -> bool:
    """19.4 R5's mark: a subject whose compile found it stale (`metadata.stale = true`) is never a
    recall hit, not even with `include_subjects` (task 25.1 AC-6)."""
    return (row.get("mtype") == "subject"
            and bool((row.get("metadata") or {}).get("stale")))


def recall_rows_filter(rows: "list[dict]", patterns) -> "list[dict]":
    """The exclusion every recall source gets, in one place: the mtype globs, then the stale
    subjects."""
    return [r for r in rows
            if not mt_excluded(r.get("mtype"), patterns) and not is_stale_subject(r)]


# The channel each recall mode packs for when the caller names none (an MCP `pack=true`), THE
# map: `cli.memory_recall`'s `--pack` reads it too. `recent` packs like the session-start list
# since the PreCompact recall's `precompact` channel was retired (task-compaction-as-handoff
# L202 #m-4); bsd-cah confirm-lite #s-3 (L208, 2026-11-24) found this copy still naming it, so
# `rmx_memory_recall(recent=true, pack=true)` raised "unknown channel".
_PACK_CHANNEL_OF_MODE = {"session-start": "session_start", "recent": "session_start",
                         "subject": "prompt_recall", "dense": "prompt_recall"}


def pack_recall(root: Path, rows: "list[dict]", *, mode: str, query: "str | None", k: int,
                max_bytes: "int | None", channel: "str | None" = None,
                since: "str | None" = None, subject: "str | None" = None,
                warnings: "list[str] | None" = None) -> dict:
    """`recall_pack.pack` over a recall's FINAL rows (task 25.1 R4: once, after the merge and
    the exclusion), with the curated hooks built here: `memory_index.load_hooks` of the
    project's memdir, UNCHANGED (its keys are relative paths and, since 26.1, ids too). Global
    rows get no project hook -- there is no registered global curated-memory dir, so they fall
    back to their first sentence (a same-named project hook would be another row's pointer).

    The budget is `max_bytes` when given, else `hook_budget.budget(<channel>)` (the env
    override included; a non-integer `RMX_HOOK_BUDGET_BYTES` raises `VerbArgsError` naming it).
    Returns the pack fields: `text`, `spans`, `named`, `more`, `payload_bytes`, `line_bytes`
    (every hit's hook-line bytes, named or not: task 31.5's capture records a dropped hit's).

    An unreadable curated-hooks index is SAID, never dropped (bsd-251 s-2, ruling L68,
    2026-11-14; CLAUDE.md #no-silent-failures): with a `warnings` list it is appended there and
    the pack falls back to each memory's first sentence; with none -- a caller that has nowhere
    to say it -- it raises `VerbError` naming the cause. The CLI's busy fall-through used to pass
    no list, so a broken MEMORY.md silently degraded every hook line."""
    from refmatrix import handoff, hook_budget, memory_index, recall_pack
    label = channel or _PACK_CHANNEL_OF_MODE.get(mode, "prompt_recall")
    key = label if label in hook_budget.CHANNEL_BUDGET_BYTES else \
        _PACK_CHANNEL_OF_MODE.get(mode, "prompt_recall")
    try:
        n = hook_budget.resolve(key, max_bytes)
    except ValueError as e:
        raise VerbArgsError(str(e)) from e
    memdir = handoff.default_memory_dir(Path(root).parent)
    hooks: dict = {}
    if memdir.is_dir():
        try:
            hooks = memory_index.load_hooks(memdir)
        except Exception as e:  # noqa: BLE001 -- said (warnings) or raised, never dropped
            msg = f"curated hooks unreadable ({type(e).__name__}: {e})"
            if warnings is None:
                raise VerbError(f"{msg}; pass a warnings list to pack with first "
                                f"sentences instead") from e
            warnings.append(f"{msg}; hook lines use each memory's first sentence")
    p = recall_pack.pack(rows, hooks=hooks, global_hooks={}, max_bytes=n, channel=label,
                         query=query, mode=mode, k_more=k, since=since, subject=subject)
    return {"text": p.text, "spans": p.spans, "named": list(p.named), "more": p.more,
            "payload_bytes": p.payload_bytes, "line_bytes": list(p.line_bytes)}


@verb("rmx_memory_recall",
      "Recall memories. Modes: query (dense ANN), recent=true (newest-first, "
      "since=30m|1h|7d), session_start=true (recent, 7d window, widened to "
      "newest-k when empty), subject=<slug> (leaves filed under a subject). "
      "session/* cards (save-state handoffs, STM digests) are hidden unless "
      "include_session=true or exclude_mtype=[]; subject rows are hidden unless "
      "include_subjects=true (a stale subject never shows). scope=both adds the global "
      "behavior store. pack=true adds `text`: one pointer line per hit under a "
      "max_bytes UTF-8 budget. Pass `project` (name) or `root` to target another store. "
      "`warnings` names the leg that served (replica snapshot or daemon RPC, and which "
      "embedder) and any degraded leg — never a silent partial answer.",
      descriptions=_RECALL_DESCRIPTIONS, timeouts={"*": SYNC_DEADLINE_S}, tier="both",
      hub_clamped={"*"})
def memory_recall(root: Path, *, query: str | None = None, k: int = 10,
                  scope: typing.Literal["project", "global", "both"] = "project",
                  kinds: list[str] | None = None, fuse: bool = False,
                  rerank: bool | None = None,
                  since_seconds: float | None = None,
                  since: str | None = None,
                  recent: bool = False, session_start: bool = False,
                  exclude_mtype: list[str] | None = None,
                  include_session: bool = False,
                  include_subjects: bool = False,
                  subject: str | None = None, degree: int = 0,
                  partition: str | None = None,
                  pack: bool = False, max_bytes: int | None = None,
                  timeout: float | None = 30.0, trigger: typing.Literal[
                      "prompt", "session_start"] | None = None,
                  session: str | None = None, **internal) -> dict:
    """The recall verb: ONE which-rows computation for the hooks, the interactive CLI and MCP
    (task 25.1 R5, d6).

    Called with `trace=<list>` (the CLI, which owns its call's row and events), it only answers
    and appends what it retrieved to the list. Called bare -- the MCP `rmx_memory_recall` /
    `rmx_memory recall` route -- it is its call's emission site (task 21.1 R3/R11): ONE
    `kind=recall` query.log row and ONE emission of `recall`-channel events over the payload the
    MCP server writes (`json.dumps(result, default=str)`).

    `**internal` (never in the MCP schema; `Verb.run` drops any MCP argument of these names):
    `trace`, `embedder_policy` ("shared" default, "hub_only" for the hook modes, d10 / r4 #n2)
    and `channel` (the 21.1 channel the CLI is serving, the pack header's name).

    Task 24.2a R9/R2: `trigger` names the channel a caller that has no CLI flags is serving
    (`prompt` -> `prompt_recall`, `session_start`), read before any inference; `session` is the
    caller's own session, used verbatim for the call's row and events."""
    params = {k: v for k, v in locals().items()
              if k not in ("root", "internal", "trigger", "session")}
    policy = internal.get("embedder_policy", "shared")
    channel = internal.get("channel")
    trace = internal.get("trace")
    if trace is not None:
        return _memory_recall_rows(root, trace=trace, embedder_policy=policy,
                                   channel=channel, cue=internal.get("cue"), **params)
    import json as _json
    import time as _time
    from refmatrix import context as context_mod, stm as stm_mod, telemetry as tel
    from refmatrix import use_observations as _uo
    if trigger == "prompt" and query and stm_mod.is_agent_message(query):
        # bug-475 (fix-hooknoise): a subagent's report is no prompt: nothing searched, no query
        # row, no recall events, as the CLI's `--stdin-json` path answers it.
        return {"memories": [], "mode": "dense", "widened": False, "since_seconds": None,
                "warnings": []}
    t_call = _time.time()
    inv = tel.invocation_source()
    # L600 (2026-12-08): `rmx switch prompt-recall off` pauses the prompt recall's push (the
    # mod's `prompt.submit` lands here; the shell hook's `--stdin-json` form asks the same gate
    # in `cli.memory_cmds`). A pull (no UserPromptSubmit caller, or an explicit call) still
    # answers. Paused: no memories, nothing written (no query row, no events, no capture).
    sw_warn: list = []
    if trigger == "prompt" and push_caller() is not None and inv in ("hook", "mod"):
        from refmatrix import switches as _sw
        paused, sw_warn = _sw.paused_push(root, "prompt-recall")
        if paused:
            return {"memories": [], "mode": "paused", "widened": False, "since_seconds": None,
                    "text": "", "warnings": sw_warn}
    ev_channel = tel.recall_channel(session_start=bool(session_start), stdin_json=False,
                                    recent=bool(recent or session_start), invocation=inv,
                                    trigger=trigger)
    # Task 24.6 d4, AC-11 (L425 (1)): under a caller that stands for UserPromptSubmit, a
    # `trigger="prompt"` pack IS the hook's push, so it carries the push's whole channel, by the
    # same functions the CLI's `--stdin-json --pack` hook runs (`recall_pack_holdout`,
    # `recall_observe`, `recall_capture_blocks`): U1's hold-out arm, each served row's `cue`, and
    # 31.5's capture record. A call with no `hook_event` is a pull: none of them.
    push = (trigger == "prompt" and bool(pack) and bool(query)
            and push_caller() is not None)
    trace = []
    with tel.log_query(None, kind="recall", body=(query or "")[:200],
                       source="memory-recall-mcp", root=root, budget_s=timeout) as t:
        t.extra.update(session_start=bool(session_start or trigger == "session_start"),
                       stdin_json=trigger == "prompt",
                       recent=bool(recent or session_start or trigger == "session_start"))
        session = tel.resolve_event_session(root, session=session)
        t.session = session
        uo_plan = (_uo.plan(root, channel=ev_channel, invocation=inv, session=session)
                   if push else None)
        cue_req = ({"terms": _uo.gate_terms(query)}
                   if push and _uo.observed(ev_channel, inv) else None)
        res = _memory_recall_rows(root, trace=trace, embedder_policy=policy,
                                  channel=channel or (ev_channel if push else None),
                                  cue=cue_req, **params)
        if sw_warn:                      # an unreadable switch marker, said on the answer too
            res.setdefault("warnings", []).extend(sw_warn)
        if "edge_lines_removed" in res:  # task 34.2 D3: a push call's strip, counted on its row
            t.extra["edge_lines_removed"] = int(res["edge_lines_removed"])
        if push:
            base_pack = dict(res)        # the packer's own result: the capture's blocks (31.5)
            held_view = recall_pack_holdout(root, uo_plan, list(res.get("memories") or []), res)
            res["text"], res["spans"] = held_view["text"], held_view["spans"]
            res["named"] = [r.get("name") for r in held_view["delivered"]]
            res["payload_bytes"] = len(held_view["text"].encode("utf-8"))
            if uo_plan is not None and uo_plan.skip:
                t.extra["holdout_skipped"] = uo_plan.skip
            if held_view["held"]:
                t.extra["held_out"] = len(held_view["held"])
            cue_err = recall_cue_error(cue_req, served=bool(held_view["delivered"]
                                                            or held_view["held"]))
            if cue_err:
                t.extra["cue_error"] = cue_err
                res.setdefault("warnings", []).append(f"prompt_recall: cue not recorded "
                                                      f"({cue_err})")
    if push:
        _recall_push_emit(root, res, base_pack, held_view, uo_plan, cue_req, trace=trace,
                          query=query, channel=ev_channel, invocation=inv, session=session,
                          query_id=t.query_id, t0=t_call,
                          budget_bytes=_recall_pack_budget(ev_channel, max_bytes))
        return res
    payload = _json.dumps(res, default=str).encode("utf-8")
    rows = res.get("memories") or []
    tel.emit_call(root, channel=ev_channel, invocation=inv, session=session,
                  query_id=t.query_id,
                  retrieved=[tel.recall_item(r, rank=i) for i, r in enumerate(trace, 1)],
                  delivered=context_mod.name_spans(
                      payload, [tel.recall_item(r, rank=i) for i, r in enumerate(rows, 1)]),
                  payload=payload, block_id=tel.RECALL_BLOCK_IDS[ev_channel],
                  turn=_live_turn(root, session))
    return res


# ---- the prompt recall's push half (task U1 D2/D3, 31.5 S0; moved here by 24.6 AC-11) --------
#
# ONE implementation for the CLI's `memory recall --stdin-json --pack` hook (`cli.memory_cmds.
# _RecallCall`) and the verb's push under a UserPromptSubmit caller (the mod's `prompt.submit`):
# the hold-out on the pack, the cue and path of each served row with the call's `mode`, and the
# capture's blocks. Before 24.6 they lived only in `_RecallCall`, so the mod's recall wrote no
# hold-out, no cue and no capture record (L425 (1)).

def recall_pack_holdout(root: Path, plan, rows: "list[dict]", res: dict) -> dict:
    """Task U1 D3 on a `--pack` payload: the chosen hits' hook lines leave the pack, nothing
    takes their place. Returns `{text, spans, delivered, held, ranks}`: the pack's text after
    the hold-out, the kept hits' spans, the delivered (NAMED, kept) rows, the withheld rows and
    the delivered rows' ranks in the base pack (a withheld hit does not move its neighbours'
    ranks; None when nothing was withheld). The arm is chosen by file (L291 (1)), so each hit's
    path is set before selection; a pack whose spans and named rows disagree holds nothing out
    (L291 (9) M2), said and counted by the plan."""
    from refmatrix import telemetry as _tel, use_observations as _uo
    named = list(res.get("named") or [])
    delivered = list(rows[:len(named)])
    text, spans = str(res.get("text") or ""), list(res.get("spans") or [])
    held: list = []
    ranks = None
    if plan is not None and text:
        items = [{**_tel.recall_item(r, rank=i), **sp,
                  "metadata": r.get("metadata"),
                  "source_path": r.get("source_path") or r.get("path")}
                 for i, (r, sp) in enumerate(zip(delivered, spans), 1)]
        _uo.set_paths(items, {}, Path(root).parent)
        if len(spans) != len(delivered):
            plan._stop(f"the pack named {len(delivered)} hit(s) but gave {len(spans)} span(s)")
        chosen = plan.select(items) if len(items) == len(delivered) else []
        if chosen:
            payload, kept, done = _uo.withhold(text.encode("utf-8"), items, chosen)
            text = payload.decode("utf-8")
            keep = [i for i in range(len(items)) if i not in set(done)]
            held = [delivered[i] for i in done]
            delivered = [delivered[i] for i in keep]
            ranks = [i + 1 for i in keep]
            spans = [{k: v for k, v in it.items()
                      if k in ("offset_bytes", "bytes", "body_offset_bytes", "body_bytes")}
                     for it in kept]
    return {"text": text, "spans": spans, "delivered": delivered, "held": held, "ranks": ranks}


def recall_observe(root: Path, plan, *, query: str, session: "str | None",
                   cue_req: "dict | None", delivered: list, delivered_rows: list, held: list,
                   held_rows: list, phase: "dict | None") -> dict:
    """Task U1 D2/D2b for the prompt recall: each delivered and withheld hit's `cue` (the
    prompt's gate-term concepts, returned with the recall itself, L280 (2)) and `path`, and the
    call's `mode` over the ring as it stood before the prompt. Annotates the items in place and
    returns the plan's observation."""
    from refmatrix import use_observations as _uo
    gate = _uo.gate_terms(query)
    for it, row in list(zip(delivered, delivered_rows)) + list(zip(held, held_rows)):
        it["metadata"] = row.get("metadata")
        it["source_path"] = row.get("source_path") or row.get("path")
    items = delivered + held
    req = cue_req or {}
    term_ids = list(req.get("ids") or [])
    by_term = req.get("by_term") or {}
    _uo.set_paths(items, {}, Path(root).parent)
    _uo.annotate(items, term_ids=term_ids, name_ids={},
                 names=_uo.name_map((t, (ids or [None])[0]) for t, ids in by_term.items()),
                 terms=gate)
    mode, mode_n = _uo.mode_counts(root, session, (phase or {}).get("stm_events_n"))
    return plan.obs(cue_n=len(gate), mode=mode, mode_n=mode_n)


def recall_cue_error(req: "dict | None", *, served: bool) -> "str | None":
    """Why an observed prompt recall that served rows has no cue ids, else None (L280 (2))."""
    if req is None or not req.get("terms") or not served:
        return None
    if req.get("error"):
        return str(req["error"])
    if "ids" not in req:
        return "no recall leg returned cue ids"
    return None


def recall_capture_blocks(res: "dict | None") -> "list[dict]":
    """The pack as capture blocks (task 31.5 R0.2): the header line and the `+M more` trailer
    as `marker`s, and ONE `recall_hit` per hit the packer was given, in rank order: `delivered`
    (hook line and body), `delivered_hook_only`, or `dropped_bytes` (behind the trailer). From
    the packer's own result (`named`, `spans`, `line_bytes`), never a search of the text. No
    body text is stored."""
    from refmatrix import telemetry as _tel
    if res is None:
        return []
    text = str(res.get("text") or "")
    lines = text.splitlines(keepends=True)
    rows = list(res.get("memories") or [])
    named = list(res.get("named") or [])
    spans = list(res.get("spans") or [])
    line_bytes = list(res.get("line_bytes") or [])
    out: "list[dict]" = []
    if lines:
        out.append(_tel.capture_block("marker", "delivered", text=lines[0]))
    for i, r in enumerate(rows):
        if i < len(named):
            sp = spans[i] if i < len(spans) else {}
            state = ("delivered" if sp.get("body_bytes") is not None
                     else "delivered_hook_only")
            hook_bytes = sp.get("bytes")
        else:
            state = "dropped_bytes"
            hook_bytes = line_bytes[i] if i < len(line_bytes) else None
        out.append(_tel.capture_hit(state=state, name=str(r.get("name")), rank=i + 1,
                                    mtype=r.get("mtype"), scope=r.get("scope") or "project",
                                    hook_bytes=hook_bytes, content=r.get("content")))
    if res.get("more") and len(lines) > 1:
        out.append(_tel.capture_block("marker", "delivered", text=lines[-1]))
    return out


def recall_pack_spans(delivered: list, spans: "list[dict] | None") -> None:
    """Each delivered item's byte span from the pack's own layout (task 25.1 R9: the hook line
    and, when the pack carried it whole, the body), never a search; a count that disagrees spans
    nothing (`call_events` counts every row `delivered_unspanned`)."""
    sp_list = spans if spans is not None and len(spans) == len(delivered) else \
        [None] * len(delivered)
    for it, sp in zip(delivered, sp_list):
        if isinstance(sp, dict):
            it["offset_bytes"], it["bytes"] = sp["offset_bytes"], sp["bytes"]
            it["body_offset_bytes"] = sp.get("body_offset_bytes")
            it["body_bytes"] = sp.get("body_bytes")
            continue
        it["offset_bytes"], it["bytes"] = sp if sp else (None, None)
        it["body_offset_bytes"] = it["body_bytes"] = None


def _recall_push_emit(root: Path, res: dict, base_pack: dict, held_view: dict, plan,
                      cue_req: "dict | None", *, trace: list, query: str, channel: str,
                      invocation: str, session: "str | None", query_id, t0: float,
                      budget_bytes: int) -> None:
    """The verb push's ONE emission of recall events and its capture record, as the CLI hook's
    `_RecallCall.emit` writes them (AC-11: equal rows)."""
    from refmatrix import stm as stm_mod, telemetry as tel
    from refmatrix import use_observations as _uo
    payload = str(res.get("text") or "").encode("utf-8")
    stm_error = None
    if trace or held_view["delivered"]:
        phase, stm_error = stm_mod.phase_fields_checked(root, session, query, t0=t0,
                                                        prompt_time=True)
        retrieved = [tel.recall_item(r, rank=i) for i, r in enumerate(trace, 1)]
        rows = held_view["delivered"]
        ranks = held_view["ranks"] if held_view["ranks"] is not None and \
            len(held_view["ranks"]) == len(rows) else list(range(1, len(rows) + 1))
        delivered = [tel.recall_item(r, rank=rk) for r, rk in zip(rows, ranks)]
        held = [tel.recall_item(r, rank=0) for r in held_view["held"]]
        obs = None
        if plan is not None:
            obs = recall_observe(root, plan, query=query, session=session, cue_req=cue_req,
                                 delivered=delivered, delivered_rows=rows, held=held,
                                 held_rows=held_view["held"], phase=phase)
            held = _uo.held_rows(held, list(range(len(held))), retrieved)
        recall_pack_spans(delivered, held_view["spans"])
        tel.emit_call(root, channel=channel, invocation=invocation, session=session,
                      query_id=query_id, retrieved=retrieved, delivered=delivered,
                      payload=payload, block_id=tel.RECALL_BLOCK_IDS[channel], phase=phase,
                      held=held, obs=obs)
    if channel in tel.CAPTURE_CHANNELS:
        mode = tel.capture_state(root).mode
        if mode is not None:
            import time as _time
            tel.write_capture(root, channel=channel, invocation=invocation, session=session,
                              query_id=query_id, prompt=query,
                              budget_bytes=budget_bytes, max_tokens=None, payload=payload,
                              mode=mode, blocks=lambda: recall_capture_blocks(base_pack),
                              stm_error=stm_error, t0=_time.perf_counter())


def _recall_pack_budget(channel: str, max_bytes: "int | None") -> int:
    """The pack's byte budget as `pack_recall` resolved it (the capture records it)."""
    from refmatrix import hook_budget
    key = channel if channel in hook_budget.CHANNEL_BUDGET_BYTES else "prompt_recall"
    try:
        return hook_budget.resolve(key, max_bytes)
    except ValueError as e:
        raise VerbArgsError(str(e)) from e


def strip_push_rows(rows: "list[dict]") -> "tuple[list[dict], int]":
    """Task 34.2 D2/D3 (2026-12-08): the rows with every memory body (`content`) less the lines
    the GMD parser reads as `rel:` edges (`gmd_syntax.strip_edge_lines`), and how many lines
    went. Every row, global ones included; a row whose body holds none is returned as it is."""
    from refmatrix.gmd_syntax import strip_edge_lines
    out: list[dict] = []
    removed = 0
    for r in rows:
        body = r.get("content")
        if isinstance(body, str) and body:
            text, n = strip_edge_lines(body)
            if n:
                r = {**r, "content": text}
                removed += n
        out.append(r)
    return out, removed


def push_rows(read: "typing.Callable", rows: "list[dict]", warnings: "list[str]",
              left_s: "float | None", *, project: bool,
              merge: "typing.Callable[[list[dict]], list[dict]] | None" = None
              ) -> "tuple[list[dict], dict | None, int]":
    """THE row step of a push channel's recall (`supersede.HOOK_CHANNELS`), for the verb and the
    CLI's replica fall-through alike. Returns `(rows, supersede stats or None, edge lines
    removed)`.

    1. bug-325 (Q88 = a, L254): with `project` rows, each superseded memory is replaced by its
       live successor(s), read by `read(fn)` (the verb's snapshot, the CLI's replica), inside
       the call's budget `left_s`; a skip is said and counted (`supersede.live_rows`). Global
       rows are left as they are (the view reads the project store).
    2. `merge` (the CLI fall-through's global leg, which comes after the supersede step there).
    3. Task 34.2 D3: the strip, its own step on every row, global ones included, whether the
       supersede step ran, was skipped or did not apply; the count is the call's
       `edge_lines_removed`, 0 included. It is never inside `live_rows`, which a budget or a
       failed read skips."""
    from refmatrix import supersede as supersede_mod
    sup = None
    if project and rows:
        rows, sup = supersede_mod.live_rows(read, rows, warnings, left_s)
    if merge is not None:
        rows = merge(rows)
    rows, removed = strip_push_rows(rows)
    return rows, sup, removed


def _live_turn(root: Path, session: "str | None") -> "int | None":
    from refmatrix import stm as stm_mod
    return stm_mod.live_turn(root, session)


def _dense_legs(root: Path, *, query: str, k: int, kinds: "list[str] | None", fuse: bool,
                rerank: "bool | None", partition: str, left: Callable[[float], float],
                retries: int, warnings: "list[str]", embedder_policy: str,
                cue: "dict | None" = None
                ) -> "tuple[list[dict], Callable[[int], dict | None]]":
    """The dense recall's three legs, in THE order (task 25.1 R5, r4 #n1, d10):

    1. the replica leg with the HUB's shared worker only (skipped under
       `RMX_RECALL_REPLICA_FIRST=0`, read in this process): lock-free, never waits on the writer;
    2. otherwise the daemon RPC (its warm embedder, its rerank default);
    3. only when step 2 raises `VerbAbsentError` (no daemon), and only under
       `embedder_policy="shared"`: the replica leg again, embedding through
       `recall.shared_embedder(root)` (private worker, else the cached in-process model).
       Under "hub_only" (the hook modes: a spawn or a model load is 6-33 s against a 5 s
       budget) the absent daemon raises `VerbAbsentError(RECALL_ABSENT_MSG)`.

    So a live daemon always answers before any caller spawns a worker or loads a model.
    Returns `(hits, fetch)`: hits best-first in the RPC shape, and the row resolver of the leg
    that served (a replica hit is fetched from the same replica, a daemon hit from the
    daemon). `warnings` gains the leg (and embedder) that served.

    `cue` (task U1 L280 (2); the CLI's hook prompt recall only): `{"terms": [...]}` in, and the
    leg that served adds `ids` (the terms' concept ids, resolved by that leg's own store) or
    `error`. An out-parameter, so the ids never reach the verb's result (MCP / CLI output)."""
    from refmatrix import recall as recall_mod
    terms = list((cue or {}).get("terms") or []) or None

    def _cue(src: dict) -> None:
        if cue is None or terms is None:
            return
        if src.get("cue_error"):
            cue["error"] = src["cue_error"]
        elif "cue_ids" in src:
            cue["ids"] = list(src["cue_ids"])
            cue["by_term"] = dict(src.get("cue_by_term") or {})
        else:
            cue["error"] = "the recall leg returned no cue ids"
    if embedder_policy not in recall_mod.EMBEDDER_POLICIES:
        raise VerbArgsError(f"embedder_policy must be one of {recall_mod.EMBEDDER_POLICIES}, "
                            f"got {embedder_policy!r}")
    if recall_mod.replica_first_enabled():
        r = recall_mod.replica_memory_recall(
            root, partition=partition, query=query, k=k, kinds=kinds, fuse=fuse,
            rerank=rerank, left=left, warnings=warnings, embedder_policy="hub_only",
            cue_terms=terms)
        if r is not None:
            warnings.append(f"{RECALL_LEG_PREFIX}replica snapshot (embedder: {r['embedder']}; "
                            f"rerank default resolved in this process)")
            _cue(r)
            return r["hits"], r["fetch"]
    try:
        payload = payload_memory_recall(query, k=k, kinds=kinds, fuse=fuse, rerank=rerank,
                                        partition=partition, cue_terms=terms)
        if terms:
            # L291 (8) S3: the daemon's cue wait is capped by THIS call's remaining budget too.
            from refmatrix.use_observations import CUE_LOOKUP_TIMEOUT_S
            payload["cue_timeout_s"] = left(CUE_LOOKUP_TIMEOUT_S)
        res = _call(root, "memory_recall", payload, timeout=left(180.0), retries=retries)
    except VerbAbsentError as e:
        # `from e`, never `from None` (2026-11-13): a refused connect AFTER a good ping is a
        # transport fact (ConnectionRefusedError under the classifier's VerbAbsentError), and
        # the hook's recorder types its row by that raw cause (task 21.1 R4), not by these words.
        if embedder_policy != "shared":
            raise VerbAbsentError(RECALL_ABSENT_MSG) from e
        r = recall_mod.replica_memory_recall(
            root, partition=partition, query=query, k=k, kinds=kinds, fuse=fuse,
            rerank=rerank, left=left, warnings=warnings, embedder_policy="shared",
            cue_terms=terms)
        if r is None:
            raise VerbAbsentError(RECALL_ABSENT_MSG) from e
        _cue(r)
        # A DEGRADED leg, so a real warning, not a `recall leg:` report (rev 7 F6, 2026-11-13):
        # no daemon answered and this process embedded the query itself (a private worker or
        # an in-process model, 6-33 s) -- the CLI says it on every run, as AC-4 (g) requires.
        warnings.append(f"no daemon: recall served from the replica snapshot "
                        f"(embedder: {r['embedder']})")
        return r["hits"], r["fetch"]
    _cue(res)
    # An unreranked answer says so (ch-bsd r7 #s-1).
    warnings.extend(res.get("warnings") or [])
    warnings.append(f"{RECALL_LEG_PREFIX}daemon RPC (the daemon's embedder and rerank default)")

    def fetch(eid: int) -> "dict | None":
        # Typed and one attempt under the deadline (bsd-plan3-r4 #s-3).
        m = _call(root, "memory_get", {"id": eid, "partition": partition},
                  timeout=left(30.0), retries=retries).get("memory")
        if m is None and kinds and "doc" in kinds:
            # A `kind=doc` hit (the CLI's old doc leg, task 25.1 R5): its entity and file body,
            # read from the verb-layer snapshot (never the writer slot under a live daemon).
            m = snapshot_read(root, lambda s: {"row": recall_mod.entity_row(s, eid, kinds)},
                              partition=partition)["row"]
        return m
    return list(res.get("hits", [])), fetch


def _hit_id(h: dict) -> "int | None":
    eid = h.get("id") or h.get("entity_id")
    return None if eid is None else int(eid)


def _rank_order(hits: "list[dict]") -> "list[dict]":
    """Best first: an L2 `distance` ascending, else a `score` (RRF or cross-encoder logit)
    descending -- the order every dense leg's hits are read in."""
    return sorted(hits, key=lambda h: (
        h["distance"] if h.get("distance") is not None else -(h.get("score") or 0.0)))


def _dense_rows(hits: "list[dict]", fetch: Callable[[int], "dict | None"], patterns,
                k: int, fetched: "dict[int, dict | None]") -> "list[dict]":
    """The first `k` hits, in order, whose rows pass the recall exclusion, each annotated with
    its hit's ranking fields. `fetched` caches rows by id across calls, so the rerank-exempt
    pass (two orders over one pool) does not fetch a row twice."""
    rows: list[dict] = []
    for h in hits:
        if len(rows) >= k:
            break
        eid = _hit_id(h)
        if eid is None:
            continue
        if eid not in fetched:
            fetched[eid] = fetch(eid)
        m = fetched[eid]
        if m and recall_rows_filter([m], patterns):
            rows.append(annotate_hit(dict(m), h))
    return rows


# Rows a cross-encoder must not reorder (task 25.1 rev 7 J3): a subject is a compile label whose
# members are the hits; scored against a prompt it sinks to the bottom of every rerank.
RERANK_EXEMPT_MTYPES = frozenset({"subject"})


def place_rerank_exempt(pre: "list[dict]", ranked: "list[dict]", k: int) -> "list[dict]":
    """Merge two orders of ONE recall (task 25.1 rev 7 J3/J4, 2026-11-13): `pre` is the
    unreranked answer with the exempt rows in it, `ranked` the reranked answer without them.
    Each exempt row of `pre` keeps its index; every other slot takes the next `ranked` row, so
    the non-exempt rows read exactly as the reranked answer does. An exempt row is marked
    `rerank_exempt` (its `score` is the unreranked one, not a cross-encoder logit). When
    `ranked` runs out before `pre` does, the remaining exempt rows follow in `pre` order."""
    out: list[dict] = []
    rest = iter(ranked)
    for row in pre:
        if len(out) >= k:
            break
        if row.get("mtype") in RERANK_EXEMPT_MTYPES:
            row["rerank_exempt"] = True
            out.append(row)
            continue
        nxt = next(rest, None)
        if nxt is not None:
            out.append(nxt)
    for row in rest:
        if len(out) >= k:
            break
        out.append(row)
    return out


def _memory_recall_rows(root: Path, *, query: str | None = None, k: int = 10,
                        scope: str = "project", kinds: list[str] | None = None,
                        fuse: bool = False, rerank: bool | None = None,
                        since_seconds: float | None = None, since: str | None = None,
                        recent: bool = False, session_start: bool = False,
                        exclude_mtype: list[str] | None = None,
                        include_session: bool = False, include_subjects: bool = False,
                        subject: str | None = None,
                        degree: int = 0, partition: str | None = None,
                        pack: bool = False, max_bytes: int | None = None,
                        timeout: "float | None", trace: "list | None" = None,
                        embedder_policy: str = "shared",
                        channel: "str | None" = None, cue: "dict | None" = None) -> dict:
    """ONE implementation of "which memories come back" for the CLI (hook and interactive) and
    the MCP tool (2026-09-14: the session-start default window, the widen-when-empty rule and
    the session/* exclusion lived only in cli.py; task 25.1 R5, 2026-11-11: so did the
    replica-first dense leg and the `kind=doc` leg).

    Returns {"memories": rows, "mode": "session-start|recent|subject|dense",
    "widened": bool, "since_seconds": float|None, "warnings": [str]} and, when `pack`, the
    pack fields `text`, `spans`, `named`, `more`, `payload_bytes` (R4: packed ONCE, here, on
    the final rows). Dense rows carry `score`/`distance`/`fused` (`annotate_hit`)."""
    import time as _time
    patterns = recall_patterns(exclude_mtype, include_session=include_session,
                               include_subjects=include_subjects)
    warnings: list[str] = []
    widened = False
    since_defaulted = False
    # ONE deadline for the whole recall (ch-bsd plan-2 r5 #b-1: the per-prompt
    # hook held the turn ~20 s p50 with no bound at all). The default is
    # 30 s — the MCP tool used to inherit None and held an agent's turn
    # 210 s on a held writer (bsd-plan3-r4 #b-2); the CLI passes its own
    # budget explicitly. `timeout=None` is a deliberate "no bound".
    deadline = (_time.monotonic() + float(timeout)) if timeout else None

    def _left(default: float) -> float:
        if deadline is None:
            return default
        rem = deadline - _time.monotonic()
        if rem <= 0:
            raise VerbBusyError(
                f"recall not confirmed within {timeout:g}s — daemon busy; the "
                f"hook skipped this turn")
        return min(default, rem)

    _retries = 0 if deadline is not None else 2
    if session_start:
        recent = True
        if since is None and since_seconds is None:
            since_seconds = 7 * 86400.0
            since_defaulted = True
    if since is not None and since_seconds is None:
        since_seconds = parse_duration(since)
    if not (recent or subject or query):
        # MCP contract since 0.21: an empty query means "what is recent".
        recent = True

    want_project = scope in ("project", "both")
    try:
        # A caller that already resolved the partition under this budget
        # (the CLI twin) passes it: the verb re-probed `partition_list` and
        # spent 10 of the twin's 30 s on a held writer (bsd-plan3-r5 #m-4).
        partition = (partition or memory_partition(root, timeout=_left(10.0) if deadline else None)
                     if want_project else None)
    except VerbBusyError:
        raise
    project_rows: list[dict] = []
    mode = "dense"

    try:
      if subject:
        mode = "subject"
        if want_project:
            r = _call(root, "subject_leaves", {"subject": subject, "partition": partition},
                      timeout=_left(60.0), retries=_retries)
            project_rows = recall_rows_filter(r.get("rows", []), patterns)[:k]
            if trace is not None:
                trace.extend(project_rows)
      elif recent:
        mode = "session-start" if session_start else "recent"
        if want_project:
            def _fetch(since_s, limit):
                # A stale subject never comes back, include_subjects or not (AC-6).
                return recall_rows_filter(
                    _call(root, "memory_recent", {"since_seconds": since_s,
                                                  "limit": limit,
                                                  "partition": partition},
                          timeout=_left(60.0), retries=_retries).get("rows", []), [])
            project_rows, widened = recent_rows(
                _fetch, k=k, patterns=patterns, since_seconds=since_seconds,
                widen_if_empty=since_defaulted)
            if trace is not None:
                trace.extend(project_rows)
            if widened:
                since_seconds = None
      else:
        if want_project:
            # Over-fetch when rows will be filtered out. Under `include_subjects` the reranked
            # pass below filters the subjects out, and it must fetch the pool the call without
            # the opt-in fetches, or its rows would not be that call's (rev 7 J3).
            ann_k = k * 3 if (patterns or include_subjects) else k

            def _dense(rr: "bool | None", ws: "list[str]", cue_out: "dict | None" = None):
                hs, fe = _dense_legs(root, query=query, k=ann_k, kinds=kinds, fuse=fuse,
                                     rerank=rr, partition=partition, left=_left,
                                     retries=_retries, warnings=ws,
                                     embedder_policy=embedder_policy, cue=cue_out)
                return _rank_order(hs), fe

            hits, fetch = _dense(rerank, warnings, cue)
            if trace is not None:
                trace.extend(hits)       # every hit is retrieved, filtered or not (R11)
            fetched: "dict[int, dict | None]" = {}
            if include_subjects and any(h.get("reranked") for h in hits):
                # Rev 7 J3 (2026-11-13, spec #j3-subjects-exempt): a subject row is a LABEL a
                # cross-encoder cannot score against a prompt -- the daemon's default rerank
                # put the 4 live subjects of the fixture at ranks 32-35 of 36, so the opt-in
                # never showed one. Subjects are exempt: the non-subject rows are the reranked
                # answer's (exactly what the call without the opt-in returns), and each subject
                # keeps the index it has in the unreranked answer. Only when a rerank ran.
                pre_ws: list[str] = []
                pre_hits, pre_fetch = _dense(False, pre_ws)
                warnings.extend(w for w in pre_ws if w not in warnings)
                if trace is not None:
                    seen = {_hit_id(h) for h in hits}
                    trace.extend(h for h in pre_hits if _hit_id(h) not in seen)
                ranked = _dense_rows(hits, fetch, [*patterns, *sorted(RERANK_EXEMPT_MTYPES)],
                                     k, fetched)
                pre = _dense_rows(pre_hits, pre_fetch, patterns, k, fetched)
                project_rows = place_rerank_exempt(pre, ranked, k)
            else:
                project_rows = _dense_rows(hits, fetch, patterns, k, fetched)
      for r in project_rows:
        r["scope"] = "project"

      rows = project_rows
      if scope != "project":
        gk = k * 10 if patterns else k
        # The caller's budget is checked OUTSIDE the global leg's handler (a spent budget is
        # this call's, not the global store's: see below). Inside, every VerbError is the
        # GLOBAL store's — since task 3.7 R53 typed it, a held global daemon is a
        # VerbBusyError too, and on scope=both it is a warning beside the project
        # rows, never a reason to throw them away (as the CLI twin's leg does).
        # Task 25.1 R5 (2026-11-13): every CLI caller now reaches this leg (the CLI's own
        # global leg is gone), so the CLI's rule for a budget spent BEFORE this leg moves
        # here: on scope=both the project rows already answered within the budget and come
        # back with "global rows omitted" (the live 2026-09-15 hook incident that
        # tests/test_plan2_remedy_r6.py pins); on scope=global there is nothing else: busy.
        grows: list[dict] = []
        try:
            g_timeout = _left(30.0)
        except VerbBusyError as e:
            if scope == "global":
                raise
            warnings.append(f"global rows omitted: {e}")
            g_timeout = None
        if g_timeout is not None:
            try:
                grows = recall_rows_filter(global_recall_rows(
                    query or None, k=gk, recent=bool(recent) and not subject,
                    since_s=since_seconds, timeout=g_timeout, retries=_retries), patterns)
                if trace is not None:
                    trace.extend(grows)
            except VerbError as e:
                if scope == "global":
                    raise
                warnings.append(f"global rows omitted: {e}")
                grows = []
        rows = merge_scope(project_rows, grows, k, scope)
      from refmatrix import supersede as supersede_mod
      supersede_stats = None
      edge_lines_removed = None
      if channel in supersede_mod.HOOK_CHANNELS:
        rows, supersede_stats, edge_lines_removed = push_rows(
            lambda fn: snapshot_read(root, fn, partition=partition), rows, warnings,
            None if deadline is None else deadline - _time.monotonic(), project=want_project)
      rows = attach_context(root, rows, degree, partition, warnings,
                            timeout=_left(120.0) if degree > 0 else 120.0)
    except VerbBusyError as e:
        if deadline is not None:
            raise VerbBusyError(
                f"recall not confirmed within {timeout:g}s ({e}) — daemon busy; "
                f"the hook skipped this turn") from e
        raise
    out = {"memories": rows, "mode": mode, "widened": widened,
           "since_seconds": since_seconds, "warnings": warnings}
    if supersede_stats is not None:
        out["supersede"] = supersede_stats
    if edge_lines_removed is not None:
        out["edge_lines_removed"] = edge_lines_removed
    if pack:
        out.update(pack_recall(root, rows, mode=mode, query=query, k=k, max_bytes=max_bytes,
                               channel=channel, since=since if not widened else None,
                               subject=subject, warnings=warnings))
    return out


@verb("rmx_ingest",
      "Fire-and-poll ingest/embed: enqueues on the daemon, returns a job_id "
      "immediately; poll rmx_ingest_status. mode=embed for dense vectors.",
      writes=True, timeouts={"*": 10.0}, idempotent_by={"*": "natural"})
def ingest(root: Path, *, path: str | None = None,
           mode: typing.Literal["ingest", "embed"] = "ingest",
           source: str = "auto", semantic: bool = True,
           kinds: list[str] | None = None, limit: int | None = None,
           rebuild: bool | None = None,
           partition: str | None = None) -> dict:
    from refmatrix import discovery
    part = partition or discovery.store_name(root)
    if mode == "embed":
        payload: dict = {"partition": part}
        for key, val in (("kinds", kinds), ("limit", limit),
                         ("rebuild", rebuild)):
            if val is not None:
                payload[key] = val
        return _call(root, "embed_start", payload, timeout=verb_timeout("rmx_ingest"))
    # semantic default True matches the CLI: a semantic-less ingest is the
    # 0.48.0 termless-corpus failure ("main path must exercise core
    # mechanisms").
    target = path or str(Path(root).parent)
    # bug-240: a file is refused BEFORE `_call` dials the daemon -- with the daemon down the
    # agent must hear "use rmx sync -f", not "not running" (which it would answer by starting
    # a daemon and retrying the same wrong call). A caller mistake, so VerbArgsError (isError).
    from refmatrix.ingest import IngestFileTargetError, refuse_file_target
    try:
        refuse_file_target(target)
    except IngestFileTargetError as e:
        raise VerbArgsError(str(e)) from e
    return _call(root, "ingest_path_start", {
        "path": target, "source": source,
        "semantic": semantic, "partition": part,
    }, timeout=verb_timeout("rmx_ingest"))


@verb("rmx_save_state",
      "Compile + persist the session handoff (GMD memory: git state + STM "
      "focus + tasks), promote the STM digest, lint, file it under the "
      "active subject, and run the memory bridge (ingest-gmd --as-memory "
      "over the memory dir so the next SessionStart recall sees every "
      "memory file) — identical post-steps to the CLI.",
      writes=True, idempotent_by={"*": None},
      timeouts={"*": None})
def save_state(root: Path, *, message: str | None = None,
               promote: bool = True, dry_run: bool = False,
               session: str | None = None, memory_dir: str | None = None,
               lint: bool = True, sync: bool = True,
               transcript: str | None = None, timeout: float | None = None) -> dict:
    """The CLI `rmx save-state` calls this and renders; `--commit` (git) is a
    CLI-only post-step. `dry_run` returns the rendered `doc` and writes
    nothing. Result carries `events`, `target`, `promoted`, `subject`,
    `lint`, `filed_subject`, `sync`, `active_goal`, and `index`: the MEMORY.md outcome, with
    `index.unnamed` when the index does not name this save-state (an organised render that was
    refused or failed, bsd-267 B2). A failed promote or memory bridge raises
    `SaveStateIncompleteError` (with that result) AFTER the handoff is written.

    `transcript` (task-compaction-as-handoff R6, L198, 2026-11-24): the session's Claude Code
    transcript, whose active `/goal` becomes the save-state's `{#active-goal}` block; the
    PreCompact hook passes its envelope's `transcript_path`. Without it, the transcript Claude
    Code keeps for the session id is used when it exists (`handoff.session_transcript_path`).

    `timeout` (s-2, L202/L203): ONE overall bound in seconds. The savestate file is written to
    disk first; the store commit (the promote), the subject filing and the lint then get what
    is left, one attempt each. An overrun raises `SaveStateIncompleteError` with the file
    written, so the caller says the commit was deferred; nothing is lost."""
    import time as _time
    from refmatrix import handoff, stm as stm_mod
    repo = Path(root).parent
    deadline = _time.monotonic() + float(timeout) if timeout is not None else None
    sess, session_source = resolve_session_source(root, session, purpose="write")
    s = stm_mod.Stm(root, sess)
    memdir = (Path(memory_dir).resolve() if memory_dir
              else handoff.default_memory_dir(repo))
    try:
        res = handoff.compose_save_state(
            s, root, repo=repo, memdir=memdir,
            today=_time.strftime("%Y-%m-%d"), message=message,
            promote=promote, dry_run=dry_run, transcript=transcript, deadline=deadline,
            memory_partition=lambda budget: memory_partition(root, timeout=budget))
    except handoff.SaveStateWriteError as exc:
        # A save that could not write is an error to EVERY caller, never a
        # result with a `target` (task 26.3 remedy-r1).
        raise VerbError(str(exc)) from exc
    res["session"] = sess
    res["session_source"] = session_source
    res["memory_dir"] = str(memdir)
    if not dry_run:
        # PreCompact runs save-state: after a compaction the context no longer holds the last
        # STM composite, so forget the "sent" markers and let it be sent once more (ch-bsd
        # scan-order r1 #m1, 2026-11-15).
        from refmatrix.composite import clear_sent_markers
        res["composite_markers_cleared"] = clear_sent_markers(root)
    res["subject"] = s.get_subject()
    if dry_run:
        res["dry_run"] = True
        return res
    fin = handoff.finalize_save_state(s, root, res, repo=repo, lint=lint, sync=sync,
                                      deadline=deadline)
    res["lint"] = fin.get("lint")
    res["filed_subject"] = fin.get("filed_subject")
    # A subject-filing failure is a memory-path failure: carried, not dropped
    # (bsd-plan2-r4 #s-2: the key was written by finalize and read by nobody).
    res["filed_subject_error"] = fin.get("filed_subject_error")
    # Memory bridge outcome — surfaced, not swallowed: an MCP caller sees
    # `sync.error` when the store did not take the handoff.
    res["sync"] = fin.get("sync")
    # And whether those rows got VECTORS (bug-065). A memory the bridge wrote
    # but nothing embedded is durable and unreachable by recall, which is the
    # half that matters — so the count rides back to every caller, CLI and MCP.
    res["embed"] = fin.get("embed")
    # Task 26.5 AC-6 (Q318): in a marked dir, the organise check's one line (never on a dry
    # run, never under `sync=False`: `--no-sync` and the PreCompact save pass it). Computed
    # before the incomplete raise below, so a save that ends incomplete still says it.
    if sync:
        line = organise_save_line(root, memdir)
        if line is not None:
            res["organise"] = line
    res.pop("doc", None)
    # The handoff is written; a promote or bridge that failed after it is the CALL's error
    # (bug-212 r5, L95): one message, raised here for every adapter, with the result attached.
    failed = []
    if (res.get("promoted") or {}).get("error"):
        failed.append(f"its promote failed: {res['promoted']['error']}")
    if (res.get("sync") or {}).get("error"):
        failed.append(f"its memory bridge failed: {res['sync']['error']}")
    if failed:
        raise SaveStateIncompleteError(
            f"save-state wrote {res['target']} but " + "; and ".join(failed), res)
    return res


# ---- `rmx memory organise` (task 26.5) -------------------------------------------------------
# The verb half (`#d1-surface`): it resolves the memdir's store, makes every daemon call and
# sequences the steps; `memory_organise` does the file work. The bounds are `#bounds`', named
# here so no body carries a literal (R13): the hash-clear op and the read-snapshot request.
ORGANISE_CLEAR_S = 30.0
ORGANISE_SNAPSHOT_S = 10.0
ORGANISE_ACTIONS = ("preview", "apply", "rollback", "check")
ORGANISE_HELD = "held (plan-27 Q4)"


class OrganiseRefusedError(VerbError):
    """`rmx memory organise` refused because the state needs a fix first (the daemon, the
    lock, the marker, `--require-cwd-match`): exit 2 on the CLI, a `VerbError` naming the fix
    on MCP and the mod."""


def _organise_refusal(exc: Exception) -> VerbError:
    """An engine refusal as the verb raises it: the call is wrong (`kind="args"`) ->
    `VerbArgsError`; the state needs a fix -> `OrganiseRefusedError`. Both are exit 2 on the
    CLI (`#exit-codes`)."""
    if getattr(exc, "kind", "fix") == "args":
        return VerbArgsError(str(exc))
    return OrganiseRefusedError(str(exc))


def _organise_store(given: Path) -> dict:
    """AC-1 `#fresh-candidates`: the memdir's store from its slug, matched against the
    supervised roots, the registry and the global store, never the caller's root (P3). The
    home dir's memdir resolves to the global store and is `held` (plan-27 Q4). When only the
    caller's root would match, the call is refused naming it and `rmx daemon start`, which
    registers it; a slug that matches nothing is `no store` (files organised, no bridge)."""
    from refmatrix import discovery, memory_organise as mo
    found = discovery.root_from_projects_slug(given, include_caller=False)
    if found is not None:
        return {"mode": "held" if discovery.is_global_root(found) else "store", "root": found}
    caller = discovery.root_from_projects_slug(given)
    if caller is not None:
        raise OrganiseRefusedError(mo.ORGANISE_LINES["caller-store"].format(
            memdir=given, caller=caller, dir=mo.quote(caller.parent)))
    return {"mode": "no store", "root": None}


def _organise_read(root: Path, fn: "Callable[[Any], dict]", partition: str) -> dict:
    """`snapshot_read` for the organise verb. A daemon that has not written its first read
    snapshot is asked for one (the `snapshot` op) before the read: a fresh store under a live
    daemon has none, and its absence says nothing about the rows."""
    from refmatrix import discovery
    snap = Path(root) / "catalog.read.duckdb"
    if not snap.exists() and discovery.daemon_status(root, retries=0).get("up"):
        _call(root, "snapshot", {"force": True}, timeout=ORGANISE_SNAPSHOT_S, retries=0)
    return snapshot_read(root, fn, partition=partition)


def _organise_mtype_repair(root: Path, partition: str, resolved: Path, plan: dict) -> list:
    """AC-2's `mtype_repair` (R-264b): the memory rows of files the plan leaves in place whose
    stored mtype disagrees with ADR-0005 #authority for their file, by name."""
    from refmatrix import memory_organise as mo
    dup = {i for i, _ps in plan["duplicate_ids"]}
    want = {}
    for f in mo.unmoved_facts(plan):
        auth = mo.authority_mtype(resolved, f)
        if auth is not None and f["id"] not in dup:
            want[f["id"]] = auth
    if not want:
        return []

    def _rows(s) -> dict:
        return {"rows": {str(n): str(m) for n, m in s._connect().execute(
            "SELECT e.name, mc.mtype FROM entities e JOIN memory_content mc "
            "ON mc.entity_id = e.id WHERE e.partition_id = ? AND e.kind = 'memory'",
            (s._partition_id,)).fetchall()}}
    rows = _organise_read(root, _rows, partition)["rows"]
    return sorted(i for i, a in want.items() if i in rows and rows[i] != a)


def _organise_refresh(root: Path, partition: str, resolved: Path,
                      copy: "Path | None") -> dict:
    """AC-2 `#rev-round-5`: what the bridge will refresh, by the bridge's own classifier
    (`plan_memory_refresh`, 26.2 AC-1b) over the staged copy with a path map from the memdir
    to the copy, or over the dir as it is (`copy` None: the check, AC-6)."""
    from refmatrix import memory_layout
    from refmatrix.ingest_gmd import plan_memory_refresh
    target = (copy.resolve() if copy is not None else resolved)
    paths = list(memory_layout.iter_memory_files(target))
    path_map = [(str(resolved), str(target))] if copy is not None else None

    def _plan(s) -> dict:
        st = plan_memory_refresh(s, paths, path_map=path_map)
        return {"moved": st.moved, "stale_before": st.stale_before, "forced": st.forced,
                "moved_legacy": st.moved_legacy, "refresh_pending": st.refresh_pending}
    out = _organise_read(root, _plan, partition)
    out.pop("source", None)
    return out


def _organise_survey(store: dict, partition: "str | None", resolved: Path, plan: dict, *,
                     slug: str, marker: "dict | None", stage: bool, keep_rendered: bool,
                     staged_projection: bool) -> dict:
    """The read-only half every action shares: 26.4's rewrite list, `mtype_repair`, the
    staged index verdict (AC-3) and the refresh projection (AC-2). With no store, or the
    global store held, the store reads are `n/a`."""
    from refmatrix import memory_layout, memory_organise as mo
    normalise = memory_layout.normalise_savestate_types(resolved, apply=False)
    live = store["mode"] == "store"
    repair = (_organise_mtype_repair(store["root"], partition, resolved, plan) if live
              else [])
    proj = None
    if live and staged_projection:
        proj = (lambda copy: _organise_refresh(store["root"], partition, resolved, copy))
    st = (mo.stage(resolved, plan, slug, marker=marker, keep_rendered=keep_rendered,
                   on_copy=proj) if stage else
          {"verdict": "not staged", "rendered": None, "said": "", "projection": None})
    refresh = st.get("projection")
    if live and refresh is None:
        refresh = _organise_refresh(store["root"], partition, resolved, None)
    return {"normalise": normalise, "mtype_repair": repair if live else "n/a",
            "index": {"verdict": st["verdict"], "rendered": st["rendered"]},
            "index_said": st.get("said") or "",
            "refresh": refresh if live else None}


def _organise_bridge(given: Path, store: dict, partition: "str | None",
                     force: "list[str]") -> dict:
    """AC-4 step 7 / AC-5: the hash clear of `force` (Q315, `forced`), then the bridge
    through `handoff` into the resolved store. `no store` and `held` skip both, said."""
    from refmatrix import handoff
    if store["mode"] == "no store":
        return {"forced": 0, "bridge": "no store"}
    if store["mode"] == "held":
        return {"forced": 0, "bridge": ORGANISE_HELD}
    forced: "int | str" = 0
    forced_error = None
    if force:
        try:
            r = _call(store["root"], "memory_clear_hashes",
                      {"names": list(force), "partition": partition},
                      timeout=ORGANISE_CLEAR_S, retries=0, write=True)
            forced = int(r.get("cleared") or 0)
        except VerbError as e:
            forced, forced_error = "not run", str(e)
    sync = handoff.bridge_memory_dir(given, store["root"])
    if sync.get("error"):
        bridge: "dict | str" = {"error": sync["error"]}
    elif sync.get("deferred"):
        bridge = {"deferred": sync["deferred"]}
    else:
        bridge = {k: sync.get(k) for k in ("moved", "stale_before", "forced", "moved_legacy",
                                           "skipped_unchanged", "duplicate_ids",
                                           "mtype_normalised", "embed", "partition",
                                           "skipped")}
    return {"forced": forced, "forced_error": forced_error, "bridge": bridge}


def _organise_exit(git_top, bridge) -> int:
    if isinstance(bridge, dict) and bridge.get("error"):
        return 1
    return 3 if git_top is not None else 0


@verb("rmx_memory_organise",
      "Move a memory dir's files into ADR-0005's type folders: preview (default, writes "
      "nothing), apply (backup, then moves; git mv where tracked, staged never committed), "
      "rollback <archive> (per id, from the apply's record), check (exit 1 on a finding). "
      "The store is the memory dir's own, never the caller's.",
      writes={"apply", "rollback"},
      timeouts={"preview": 20.0, "check": 20.0, "apply": 600.0, "rollback": 600.0},
      idempotent_by={"apply": "natural", "rollback": "natural"},
      aliases={"root": "explicit_root"},
      descriptions={
          "memory_dir": "the memory dir as ~/.claude/projects/<slug>/memory (absolute, never "
                        "its symlink target)",
          "action": "preview | apply | rollback | check",
          "archive": "the archive a rollback restores (rollback only)",
          "only": "narrow the moves to those into one table folder",
          "require_cwd_match": "refuse when the caller's store is not the memory dir's",
          "prefer_archive": "rollback: ids whose archive copy wins over an edited current one",
          "project": "transport: a store named here must be the memory dir's own",
          "explicit_root": "transport `root`: it must be the memory dir's own store"})
def memory_organise(root: Path, *, memory_dir: str,
                    action: typing.Literal["preview", "apply", "rollback", "check"] = "preview",
                    archive: str | None = None, only: str | None = None,
                    require_cwd_match: bool = False,
                    prefer_archive: list[str] | None = None,
                    project: str | None = None, explicit_root: str | None = None) -> dict:
    """THE `rmx memory organise` (task 26.5): the CLI renders this result, MCP returns it.

    The store is the memory dir's (AC-1): its slug against the supervised roots, the registry
    and the global store, never the caller's root, the cwd or the transport's default root; an
    explicit `project` / `root` naming another store is a `VerbArgsError` naming both. Exit
    codes (`#exit-codes`): 0 done (untracked) or a clean check; 1 a check finding, or a
    failure after the backup; 2 refused before any change (raised: `VerbArgsError` /
    `OrganiseRefusedError`); 3 done in a git-tracked dir, staged for the user's commit; 4
    apply refused by the index verdict."""
    from refmatrix import memory_layout, memory_organise as mo
    if action not in ORGANISE_ACTIONS:
        raise VerbArgsError(f"action {action!r} is not one of {', '.join(ORGANISE_ACTIONS)}")
    if action == "rollback" and not archive:
        raise VerbArgsError("action=rollback needs `archive` (the archive to restore)")
    if action != "rollback" and archive:
        raise VerbArgsError(f"`archive` goes with action=rollback only, not {action}; "
                                f"nothing ran")
    if prefer_archive and action != "rollback":
        raise VerbArgsError("`prefer_archive` goes with action=rollback only")
    if only is not None and only not in memory_layout.FOLDERS:
        raise VerbArgsError(f"--only {only!r} is not a table folder "
                                f"({', '.join(sorted(memory_layout.FOLDERS))})")
    try:
        return _memory_organise(root, memory_dir=memory_dir, action=action, archive=archive,
                                only=only, require_cwd_match=require_cwd_match,
                                prefer_archive=prefer_archive, project=project,
                                explicit_root=explicit_root)
    except mo.OrganiseRefused as e:
        raise _organise_refusal(e) from e


def _memory_organise(root: Path, *, memory_dir: str, action: str, archive: "str | None",
                     only: "str | None", require_cwd_match: bool,
                     prefer_archive: "list[str] | None", project: "str | None",
                     explicit_root: "str | None") -> dict:
    import os as _os
    from refmatrix import discovery, memory_organise as mo
    given = mo.check_memdir_path(memory_dir)
    resolved = given.resolve()
    slug = mo.slug_of(given)
    store = _organise_store(given)
    if project is not None or explicit_root is not None:
        named = Path(root)
        if store["mode"] != "store" or named.resolve() != Path(store["root"]).resolve():
            raise VerbArgsError(
                f"the call names the store {named} (project {project!r}), but the memory dir "
                f"{given} belongs to {store['root'] or store['mode']}; its store comes from the "
                f"memory dir, never the caller. Nothing ran")
    if require_cwd_match:
        cur = discovery.store_for_cwd(Path(_os.getcwd()))
        if cur is None or store["root"] is None or \
                Path(cur).resolve() != Path(store["root"]).resolve():
            raise OrganiseRefusedError(
                f"--require-cwd-match: the caller's store is {cur or 'none'}, the memory dir "
                f"{given} belongs to {store['root'] or store['mode']}; nothing was changed")
    live = store["mode"] == "store"
    partition = memory_partition(store["root"]) if live else None
    res: dict = {"action": action, "memdir": str(memory_dir), "resolved": str(resolved),
                 "symlink": str(resolved) if given.is_symlink() else None,
                 "store": str(store["root"]) if live else store["mode"],
                 "partition": partition if live else store["mode"],
                 "backup": None, "record": None, "rollback_command": None, "moved": [],
                 "vanished": [], "appeared": [], "normalise_errors": [], "forced": 0,
                 "bridge": None, "staged": None, "status": None, "exit": 0}
    if action in ("preview", "check"):
        return _organise_read_only(res, given, resolved, slug, store, partition, only=only,
                                   check=action == "check")
    with mo.Lock(slug):
        if action == "apply":
            return _organise_apply(res, given, resolved, slug, store, partition, only=only)
        return _organise_rollback(res, given, resolved, slug, store, partition,
                                  archive=str(archive), prefer=set(prefer_archive or ()))


def _organise_common(res: dict, resolved: Path, plan: dict, survey: dict,
                     marker: "dict | None") -> None:
    from refmatrix import memory_organise as mo
    git = mo.Git(resolved)
    res.update(plan=mo.public_plan(plan), prose=mo.prose(resolved), git=git.describe(),
               marker=sorted(marker) if marker is not None else "absent",
               index=survey["index"])
    res["plan"]["normalise"] = survey["normalise"]
    res["plan"]["mtype_repair"] = survey["mtype_repair"]
    refresh = survey["refresh"]
    res["plan"]["moved_legacy"] = refresh["moved_legacy"] if refresh else "n/a"
    res["plan"]["refresh_pending"] = refresh["refresh_pending"] if refresh else "n/a"
    res["refresh"] = refresh
    res["_git"] = git


def _organise_read_only(res: dict, given: Path, resolved: Path, slug: str, store: dict,
                        partition: "str | None", *, only: "str | None", check: bool) -> dict:
    """AC-2 (preview) and AC-6 (check): nothing in the memdir is written. The preview keeps
    the rendered index under the backups dir for review; the check keeps nothing."""
    from refmatrix import memory_organise as mo
    marker, _raw = mo.read_marker(resolved)
    plan = mo.plan(resolved, only=only)
    survey = _organise_survey(store, partition, resolved, plan, slug=slug, marker=marker,
                              stage=True, keep_rendered=not check,
                              staged_projection=not check)
    _organise_common(res, resolved, plan, survey, marker)
    res.pop("_git")
    if check:
        repair = survey["mtype_repair"] if isinstance(survey["mtype_repair"], list) else []
        findings = mo.check_findings(plan, survey["normalise"], repair, survey["refresh"],
                                     survey["index"]["verdict"])
        res["findings"] = findings
        res["status"] = "findings" if findings else "clean"
        res["exit"] = 1 if findings else 0
    else:
        res["status"] = "preview"
    return res


def _organise_apply(res: dict, given: Path, resolved: Path, slug: str, store: dict,
                    partition: "str | None", *, only: "str | None") -> dict:
    """AC-4, under AC-8's lock: the marker check, the plan, the daemon check and the verdict
    before any change; then backup, rewrites, moves, record, marker, index, bridge, staging,
    each only after the one before succeeded."""
    from refmatrix import memory_layout, memory_organise as mo
    marker, marker_bytes = mo.read_marker(resolved)
    plan = mo.plan(resolved, only=only)
    if store["mode"] == "store":
        try:
            require_daemon(store["root"])
        except VerbAbsentError as e:
            raise OrganiseRefusedError(mo.ORGANISE_LINES["daemon-down"].format(
                error=e, run="apply", dir=mo.quote(Path(store["root"]).parent))) from e
        except VerbBusyError:
            pass                       # busy is not absent: the bridge may defer (SA-5)
    survey = _organise_survey(store, partition, resolved, plan, slug=slug, marker=marker,
                              stage=False, keep_rendered=False, staged_projection=False)
    repair = survey["mtype_repair"] if isinstance(survey["mtype_repair"], list) else []
    if not plan["moves"] and not survey["normalise"] and not repair and \
            marker is not None and "organised" in marker:
        _organise_common(res, resolved, plan, survey, marker)
        res.pop("_git")
        res.update(status="no-op", exit=0)
        return res
    try:
        verdict = mo.stage(resolved, plan, slug, marker=marker, keep_rendered=False,
                           on_copy=(lambda copy: _organise_refresh(
                               store["root"], partition, resolved, copy))
                           if store["mode"] == "store" else None)
    except mo.OrganiseFailed as e:
        _organise_common(res, resolved, plan, survey, marker)
        res.pop("_git")
        res.update(status="failed", error=str(e), exit=1)
        return res
    survey["index"] = {"verdict": verdict["verdict"], "rendered": verdict["rendered"]}
    if verdict.get("projection") is not None:
        survey["refresh"] = verdict["projection"]
    _organise_common(res, resolved, plan, survey, marker)
    git = res.pop("_git")
    if verdict["verdict"] not in ("ok", "not staged"):
        res.update(status="refused", exit=4,
                   error=f"index: {verdict['verdict']}: {verdict['said'].strip()}")
        return res
    try:
        arc, backed = mo.backup(given, resolved, slug, marker_bytes)
    except mo.OrganiseFailed as e:
        res.update(status="failed", error=str(e), exit=1)
        return res
    res["backup"] = str(arc)
    res["rollback_command"] = mo.rollback_command(given, arc)
    # Before the first write (265-S2): an interrupt from here on has named both.
    mo.announce(f"backup: {arc}", f"rollback: {res['rollback_command']}")

    def _fail(what: str, e: Exception) -> dict:
        res.update(status="failed", exit=1,
                   error=f"{what}: {type(e).__name__}: {e}; roll back with: "
                         f"{res['rollback_command']}")
        return res

    def _ids(moved_to: dict, written: dict) -> dict:
        # The record is what the apply wrote (265-B1, `#d6-record`): the rewrite's own sha,
        # else the backup's sha of the bytes the move moved. Never the disk read after the
        # moves: a save-state or an agent writing during the run would be recorded as the
        # apply's, and a rollback would restore over it with no aside.
        ids: dict = {}
        for f in plan["facts"]:
            if f["rel"] in moved_to or str(f["path"]) in written:
                ids[f["id"]] = {"path": moved_to.get(f["rel"], f["rel"]),
                                "sha256": written.get(str(f["path"]))
                                or (backed.get(f["rel"]) or {}).get("sha256")}
        return ids
    # The record of what the apply WILL write, before any write (265-S2): a run stopped
    # part-way (an interrupt, a kill) rolls back byte-identical from it.
    planned = {e["path"]: e["sha256"] for e in survey["normalise"]
               if e.get("sha256") and not e.get("error")}
    try:
        mo.write_record(arc, given, resolved,
                        _ids({m["from"]: m["to"] for m in plan["moves"]}, planned), {})
    except (OSError, mo.OrganiseFailed) as e:
        return _fail("the apply's record could not be written", e)
    try:
        rewrites = memory_layout.normalise_savestate_types(resolved, apply=True)
    except OSError as e:
        return _fail("the save-state type rewrites failed", e)
    res["rewrites"] = rewrites
    res["normalise_errors"] = [e for e in rewrites if e.get("error")]
    try:
        mv = mo.apply_moves(resolved, plan, git)
    except mo.OrganiseFailed as e:
        res["moved"] = getattr(e, "moved", [])
        return _fail("a move failed", e)
    res.update(moved=mv["moved"], vanished=mv["vanished"], appeared=mv["appeared"])
    new_of = {m["from"]: m["to"] for m in mv["moved"]}
    wrote = {e["path"]: e["sha256"] for e in rewrites if e.get("sha256")}
    ids = _ids(new_of, wrote)
    try:
        res["record"] = str(mo.write_record(arc, given, resolved, ids, {}))
        mk = mo.write_marker(resolved, marker, arc)
        res["marker_written"] = mk
        res["index_said"] = mo.write_index(resolved)
    except (OSError, mo.OrganiseFailed) as e:
        return _fail("the record, the marker or the index write failed", e)
    br = _organise_bridge(given, store, partition, repair)
    res.update(forced=br["forced"], bridge=br["bridge"])
    if br.get("forced_error"):
        res["forced_error"] = br["forced_error"]
    extra: list = []
    git_state = None
    if git.top is not None:
        extra = [r for r in ("MEMORY.md", memory_layout.MARKER_NAME)
                 if (resolved / r).exists()]
        extra += [ids[f["id"]]["path"] for f in plan["facts"]
                  if str(f["path"]) in wrote and f["id"] in ids]
        # What this staging adds to the index, for the rollback to take out (265-S1).
        git_state = {"added": sorted(r for r in set(extra) if r not in git.tracked)}
    try:
        mo.write_record(arc, given, resolved, ids, mo.index_shas(resolved),
                        git_state=git_state)
    except (OSError, mo.OrganiseFailed) as e:
        return _fail("the record's index sums could not be written", e)
    if git.top is not None:
        try:
            git.stage(extra, what="stage the index, the marker and the rewritten files")
            moved_tracked = [x for m in mv["moved"] for x in (m["from"], m["to"])
                             if m["to"] in git.tracked]
            res["staged"] = git.summary(moved_tracked + extra,
                                        f"memory: organise {given.parent.name} into the "
                                        f"ADR-0005 type folders")
        except mo.OrganiseFailed as e:
            return _fail("staging in the owning repo failed", e)
    res["exit"] = _organise_exit(git.top, res["bridge"])
    res["status"] = ("bridge failed" if res["exit"] == 1 else
                     "staged" if res["exit"] == 3 else "applied")
    return res


def _organise_rollback(res: dict, given: Path, resolved: Path, slug: str, store: dict,
                       partition: "str | None", *, archive: str, prefer: set) -> dict:
    """AC-5, under AC-8's lock: the archive is checked (this dir's, readable) and the daemon
    (when a bridge will run) before any change; then the per-id restore, the forced re-bridge
    of every file it moved, and the staging of a tracked dir."""
    from refmatrix import memory_organise as mo
    arch = mo.read_archive(archive, given, resolved)
    if store["mode"] == "store":
        try:
            require_daemon(store["root"])
        except VerbAbsentError as e:
            raise OrganiseRefusedError(mo.ORGANISE_LINES["daemon-down"].format(
                error=e, run="rollback", dir=mo.quote(Path(store["root"]).parent))) from e
        except VerbBusyError:
            pass
    git = mo.Git(resolved)
    res["git"] = git.describe()
    res["backup"] = archive
    try:
        rb = mo.rollback(given, resolved, archive, arch, slug, git, prefer_archive=prefer)
    except (OSError, mo.OrganiseFailed) as e:
        res.update(status="failed", exit=1,
                   error=f"the rollback failed part-way: {type(e).__name__}: {e}")
        return res
    res["rollback"] = {k: v for k, v in rb.items() if k != "touched"}
    br = _organise_bridge(given, store, partition, rb["moved_ids"])
    res.update(forced=br["forced"], bridge=br["bridge"])
    if br.get("forced_error"):
        res["forced_error"] = br["forced_error"]
    try:
        # After the bridge, the last writer this run starts (265-M7).
        res["rollback"]["mtimes_restored"] = len(mo.restore_mtimes(resolved, arch["manifest"]))
    except OSError as e:
        res.update(status="failed", exit=1,
                   error=f"restoring the archive's mtimes failed: {type(e).__name__}: {e}")
        return res
    if git.top is not None:
        try:
            # The inverse of the apply's staging (265-S1, the lead's reading of AC-5): only
            # paths the index holds are staged (the apply's additions left it in the
            # rollback), and the commit names only paths git knows.
            ours = set(rb["touched"]) | set(rb["unstaged"])
            git.stage(sorted(r for r in ours if r in git.tracked),
                      what="stage the rollback's files")
            known = git.known()
            res["staged"] = git.summary(sorted(r for r in ours if r in known),
                                        f"memory: roll back the organise of "
                                        f"{given.parent.name}")
        except mo.OrganiseFailed as e:
            res.update(status="failed", exit=1, error=f"staging in the owning repo failed: {e}")
            return res
    res["exit"] = _organise_exit(git.top, res["bridge"])
    res["status"] = ("bridge failed" if res["exit"] == 1 else
                     "staged" if res["exit"] == 3 else "rolled back")
    return res


def organise_save_line(root: Path, memdir: Path) -> "str | None":
    """AC-6 `#d7-body` (Q318): save-state's one-line organise summary, from the check without
    its index verdict (no copy is staged on a save), or None in a flat dir. A check that fails
    or passes its declared bound reads `organise: not checked (<reason>)`; it never fails the
    save, and save-state never moves a file (plan Q2)."""
    import threading
    from refmatrix import memory_layout, memory_organise as mo
    try:
        if not memory_layout.is_organised(memdir):
            return None
    except memory_layout.MemoryLayoutError as e:
        return f"organise: not checked ({e})"
    bound = verb_timeout("rmx_memory_organise", "check")
    box: dict = {}

    def _run() -> None:
        try:
            resolved = Path(memdir).resolve()
            plan = mo.plan(resolved)
            partition = memory_partition(root)
            survey = _organise_survey({"mode": "store", "root": root}, partition, resolved,
                                      plan, slug="save-state", marker=None, stage=False,
                                      keep_rendered=False, staged_projection=False)
            repair = survey["mtype_repair"] if isinstance(survey["mtype_repair"], list) else []
            box["findings"] = mo.check_findings(plan, survey["normalise"], repair,
                                                survey["refresh"], "not staged")
            box["reported"] = {k: len(plan[k]) for k in ("type_mismatch", "by_prefix",
                                                          "unplaceable") if plan[k]}
        except Exception as e:  # noqa: BLE001 — said on the line, never fails the save
            box["error"] = f"{type(e).__name__}: {e}"
    t = threading.Thread(target=_run, name="organise-save-line", daemon=True)
    t.start()
    t.join(bound)
    if t.is_alive():
        return f"organise: not checked (the check passed its {bound:g}s bound)"
    if "error" in box:
        return f"organise: not checked ({box['error']})"
    cmd = f"rmx memory organise {_shlex_quote(str(memdir))} --check"
    if not box["findings"]:
        rep = ", ".join(f"{k} {n}" for k, n in box["reported"].items())
        return "organise: clean" + (f" (reported: {rep})" if rep else "")
    return (f"organise: {len(box['findings'])} finding(s): "
            + "; ".join(f.split(':')[0] for f in box["findings"]) + f" -- run `{cmd}`")


def _shlex_quote(s: str) -> str:
    import shlex
    return shlex.quote(s)


# Per-action defaults (task 3.7 C6, spec review r1 S1). A dispatcher param whose default
# differs by action — focus `top` is 20 for `context` and 60 for `topics` — is typed
# `X | None = None` and resolved HERE, so every CLI action twin's click default can be
# compared with the value the verb really uses (tests/test_verb_parity.py walks them all).
ACTION_DEFAULTS: dict[tuple[str, str], dict[str, Any]] = {
    ("rmx_focus", "context"): {"top": 20},
    ("rmx_focus", "topics"): {"top": 60},
    ("rmx_focus", "tail"): {"n": 20},
    ("rmx_focus", "show"): {"context": 0},
    ("rmx_focus", "composite"): {"k": 3, "max_tokens": 1200},
}


def action_default(verb_name: str, action: str, param: str, value: Any) -> Any:
    """`value` when the caller sent one, else the `ACTION_DEFAULTS` entry for
    `(verb_name, action)` (None when the action has none for `param`)."""
    if value is not None:
        return value
    return ACTION_DEFAULTS.get((verb_name, action), {}).get(param)


# STM actions that WRITE a ring file: an unresolved session is refused (task 21.1 D2).
_FOCUS_WRITES = frozenset({"clear_subject", "detour", "return", "clear"})
# `summarize --promote` writes durable memory; it reads the session's ring, so (as before) its
# session resolves as a READ and falls back to the newest ring when nothing names one.
_FOCUS_WRITE_ACTIONS = frozenset({"clear_subject", "detour", "return", "clear", "summarize"})


@verb("rmx_focus",
      "Short-term focus (STM) for the project. action=context (default): the focus graph + "
      "task stack + intent dialogue; tail / show / export / topics read the session log; "
      "subject / subjects / clear_subject manage the active subject; detour / detours / "
      "return are soft return-points; composite is the GMD topic composite; clear empties "
      "the session ring; summarize condenses the session's STM into a digest (promote=true "
      "writes it to durable memory); call_text returns the full text of one Agent, Task, "
      "SendMessage or MCP call the ring keeps by name only (tool_use_id required).",
      writes=_FOCUS_WRITE_ACTIONS,
      # R13: `subjects` is a 10 s read, `summarize` a 60 s promote (the Stop hook passes 5);
      # every other action is a local read or ring write.
      timeouts={"*": SYNC_DEADLINE_S, "subjects": 10.0, "summarize": 60.0},
      # R14: a ring or subject write is `natural` when a repeat leaves the state of one run; a
      # detour or a return pushes or pops a mark, so a repeat is not confirmable.
      idempotent_by={"clear_subject": "natural", "clear": "natural", "summarize": "natural",
                     "detour": None, "return": None})
def focus(root: Path, *, action: typing.Literal[
              "context", "tail", "show", "topics", "subject", "subjects", "clear_subject",
              "composite", "export", "detour", "detours", "return", "clear",
              "summarize", "call_text"] = "context",
          top: int | None = None, session: str | None = None, n: int | None = None,
          line: int | None = None, context: int | None = None, label: str | None = None,
          selector: str | None = None, k: int | None = None, max_tokens: int | None = None,
          no_expand: bool = False, no_autoscale: bool = False,
          timeout: float | None = None, partition: str | None = None,
          promote: bool = False, global_: bool = False,
          tool_use_id: str | None = None) -> dict:
    """One dispatcher over the `rmx focus` group (task 3.7 #fam-focus). `context` is the
    pre-3.7 behaviour unchanged — existing MCP callers send no `action`.

    Every STM action resolves its session through THE resolver (`resolve_session_source`,
    `purpose="read"` for reads, `"write"` for writes) and returns `session` +
    `session_source`. Three defects died with the old CLI bodies:

    - `clear` (#fam-focus-clear) skipped the resolver and cleared `$RMX_SESSION` or the
      literal `default` ring; hooks do not export RMX_SESSION, so an agent cleared the
      wrong ring and was told "focus cleared". It resolves as a write now.
    - `subjects` (#fam-focus-subjects) listed the CODE partition while `change_subject`
      writes `memory_partition(root)`, and an `ok:false` printed "no subjects yet".
    - `composite` (#fam-focus-composite) had no session and `composite.py` picked the
      newest ring itself."""
    from refmatrix import stm as stm_mod
    ad = lambda p, v: action_default("rmx_focus", action, p, v)  # noqa: E731
    if action == "subjects":
        return _focus_subjects(root, timeout=float(ad("timeout", timeout)))
    sess, source = resolve_session_source(
        root, session, purpose="write" if action in _FOCUS_WRITES else "read")
    prov = {"session": sess, "session_source": source}
    s = stm_mod.Stm(root, sess)
    if action == "summarize":
        return _focus_summarize(root, s, promote=promote, to_global=global_,
                                timeout=float(ad("timeout", timeout)), partition=partition,
                                prov=prov)
    if action == "context":
        return {**_focus_context(s, top=int(ad("top", top))), **prov}
    if action == "tail":
        return {"events": s.tail(int(ad("n", n))), **prov}
    if action == "export":
        events = s.all_events()
        return {"events": [{"line": i, **e} for i, e in enumerate(events, 1)],
                "total": len(events), **prov}
    if action == "show":
        if line is None:
            raise VerbArgsError("focus show requires 'line' (a 1-based log line)")
        events = s.all_events()
        if line < 1 or line > len(events):
            raise VerbArgsError(f"line {line} out of range (1..{len(events)}) for session "
                                f"{sess}")
        ctx = int(ad("context", context))
        lo, hi = max(1, line - ctx), min(len(events), line + ctx)
        return {"line": line, "total": len(events),
                "events": [{"line": i, **events[i - 1]} for i in range(lo, hi + 1)], **prov}
    if action == "topics":
        return {**_focus_topics(root, s, top=int(ad("top", top))), **prov}
    if action == "subject":
        return {"subject": s.get_subject(), **prov}
    if action == "clear_subject":
        return {"cleared": s.clear_subject(), **prov}
    if action == "detour":
        m = s.focus_mark(label or "")
        return {"label": m["label"], "line": m["line"], "ts": m["ts"], **prov}
    if action == "detours":
        marks = s.focus_marks()
        return {"detours": [{"index": i, "label": m["label"], "line": m.get("line"),
                             "ts": m.get("ts")}
                            for i, m in enumerate(reversed(marks), 1)], **prov}
    if action == "return":
        return {**s.focus_return(selector), **prov}
    if action == "clear":
        s.clear()
        return {"cleared": True, **prov}
    if action == "call_text":
        # task 24.6 R9: the ONE read of the call log (read on demand only; the guard in
        # tests/test_stm.py holds that `call_log_get` has this one caller).
        if not tool_use_id:
            raise VerbArgsError("focus call_text requires 'tool_use_id'")
        try:
            got = stm_mod.call_log_get(root, sess, tool_use_id)
        except (OSError, ValueError) as e:
            raise VerbError(f"call log of session {sess} not read: "
                            f"{type(e).__name__}: {e}") from None
        if got is None:
            raise VerbArgsError(f"no call text for {tool_use_id} in session {sess}: the call "
                                f"log keeps only the mod path's Agent, Task, SendMessage and "
                                f"MCP calls")
        return {**got, "tool_use_id": tool_use_id, **prov}
    if action == "composite":
        from refmatrix.composite import build_topic_composite
        kk, mt = int(ad("k", k)), int(ad("max_tokens", max_tokens))

        def _run(st) -> dict:
            return {"composite": build_topic_composite(
                st, root, k=kk, max_tokens=mt, expand=not no_expand,
                autoscale=not no_autoscale, session=sess)}
        # The partition the CLI's `-p` names, else THE resolver (remedy r1 R-B2: the
        # composite ignored `-p` and the `.refmatrix/partition` marker).
        return {**snapshot_read(root, _run, partition=partition or project_partition(root)),
                **prov}
    raise VerbArgsError(f"unknown focus action {action!r}")


def _focus_summarize(root: Path, s, *, promote: bool, to_global: bool, timeout: float,
                     partition: "str | None", prov: dict) -> dict:
    """`rmx focus summarize` as a `rmx_focus` action (task 24.2a R7): the body of the CLI command,
    which is now its `CLI_ACTIONS` twin. Without `promote` the answer is the session's digest;
    with it the digest is written to durable memory, and what the command printed is data:
    `{"name", "id", ...}`, or `{"queued": <name>}` when a busy writer made the write a spool
    entry (task-hook-writes-queue, L212; bug-309), plus `filing_error` when the subject filing
    that follows a project promote failed (the promote itself landed).

    `timeout` bounds the whole call: the Stop hook passes 5 so a busy daemon never holds the turn
    (bsd-plan2-r2 #s-1: it took 55 s / 15 s / 6 s on 2026-09-14). The project promote is one
    probe and one dial under what is left of it; a busy or timed-out writer queues the digest
    (with the session's active subject), an ABSENT daemon raises `VerbAbsentError` (a hook never
    opens the Store, constitution VII) and refused, undiallable and a failed enqueue raise
    `VerbError` with the cause. The global leg runs under `global_write` (task 3.6 #r11-amend:
    an absent global daemon is started inside the budget, a held one is busy)."""
    import re as _re
    import time as _time
    from refmatrix.handoff import _focus_digest
    # The deadline FIRST, before any probe (R11.4, round 12 m5): the probe's cost comes out of
    # the timeout, so the dial's budget is what is really left.
    deadline = _time.monotonic() + float(timeout)
    digest = _focus_digest(s)
    if not promote:
        return {"digest": digest, **prov}
    slug = _re.sub(r"[^A-Za-z0-9]+", "", s.session)[:12] or "default"
    name = f"focus_summary_{slug}"
    args = {"name": name, "content": digest, "mtype": "session/digest",
            "tags": [f"session:{s.session}", "summary"],
            "metadata": {"title": f"Session summary {s.session[:8]}"},
            "protected": False}
    if to_global:
        res = global_write("memory_add", args, timeout=float(timeout))
        return {"name": name, "id": res.get("id"), "scope": "global", **prov}
    # The authoring time, stamped into the ONE payload the dial and the queued entry share
    # (R11.3 item 2): whichever lands second is skipped by `add_memory`'s guard.
    args["updated_at"] = _time.time()
    subj = s.get_subject()
    label = (subj.get("label") or subj.get("subject")) if subj else None
    res = _write_or_local(
        root, "memory_add", args, timeout=float(timeout), local=None,
        partition=partition or project_partition(root), queue=HOOK_WRITES_QUEUE,
        deadline=deadline, subject=label, origin="stop-hook")
    if res.get("queued"):
        # The subject filing rides in the entry; nothing else to do this turn.
        return {"name": name, "queued": res["queued"], **prov}
    eid = res.get("id")
    out = {"name": name, "id": eid, "subject": label, **prov}
    if label and eid:
        # ONE deadline covers the whole hook path: the filing is two more daemon calls and
        # each gets only what is left (bsd-plan2-r3 #b-1: 180 s with a subject set; r4 #m-3).
        err = _file_under_subject(root, int(eid), label, partition=partition or
                                  project_partition(root), timeout=float(timeout),
                                  deadline=deadline)
        if err:
            out["filing_error"] = err
    return out


def _file_under_subject(root: Path, leaf_eid: int, label: str, *, partition: str,
                        timeout: float, deadline: float) -> "dict | None":
    """File a just-promoted leaf under the session's subject (`part-of`), two daemon calls each
    given only what is left of `deadline`. None on success, else `{"kind", "message", "label",
    "id"}`: the promote already landed, so a failure is DATA the caller words (the CLI raises
    it, the host reports it), never a quiet pass. `kind`: `refused` (an answered `ok:false`),
    `transport` (a timeout or an empty reply: not confirmed) or `down` (no daemon)."""
    import json as _json
    import socket as _socket
    import time as _time
    from refmatrix import daemon as daemon_mod

    def left() -> float:
        return max(0.05, min(timeout, deadline - _time.monotonic()))
    op = "subject_upsert"
    try:
        r = daemon_mod.call(root, op, {"label": label, "partition": partition},
                            timeout=left(), retries=0)
        if not r.get("ok"):
            raise RuntimeError(r.get("error", "subject_upsert failed"))
        sid = (r.get("result") or {}).get("id")
        if sid:
            op = "subject_link"
            r = daemon_mod.call(root, op, {"leaf_id": int(leaf_eid), "subject_id": int(sid),
                                           "partition": partition},
                                timeout=left(), retries=0)
            if not r.get("ok"):
                raise RuntimeError(r.get("error", "subject_link failed"))
    except (TimeoutError, _socket.timeout, OSError, _json.JSONDecodeError) as e:
        c = classify_transport_error(e, op=op, root=root, timeout=timeout, write=True)
        return {"kind": "transport", "message": str(c), "label": label, "id": leaf_eid}
    except RuntimeError as e:
        return {"kind": "refused", "message": str(e), "label": label, "id": leaf_eid}
    return None


def _focus_context(s, *, top: int) -> dict:
    """Graph + tasks + what `rmx focus context` renders around them: the
    intent `dialogue` (input / say / reason events, newest last, with their
    1-based line in the full log), git `milestones`, `last_line` (ref → last
    line that mentioned it) and `events_total` — so an MCP caller gets what
    the CLI shows (ch-bsd plan-3 r2 #s-3). The session's own lines only (bug-103):
    a subagent's or teammate's line keeps its number in the full log and is skipped."""
    from refmatrix import stm as stm_mod
    events = s.all_events()
    last_line: dict[str, int] = {}
    dialogue: list[dict] = []
    milestones: list[dict] = []
    for i, e in enumerate(events, 1):
        if not stm_mod.is_own_event(e):
            continue
        for r in (e.get("refs") or []):
            last_line[r] = i
        k = e.get("kind")
        if k in ("input", "say", "reason"):
            dialogue.append({"line": i, "kind": k, "terse": e.get("terse", "")})
        elif k == "git":
            milestones.append({"line": i, "terse": e.get("terse", "")})
    return {"graph": s.focus_graph(top=top), "tasks": s.task_list(),
            "dialogue": dialogue, "milestones": milestones,
            "last_line": last_line, "events_total": len(events)}


def _focus_topics(root: Path, s, *, top: int) -> dict:
    """The session's topic clusters as a timeline: each `{lead, members, first_line,
    last_line}` (members by weight, the L<n> range into the full log), ordered by first
    appearance. Shell/path noise is dropped before clustering (it would merge topics).
    `anomalies` carries this root's pointer-error clauses (task 21.1 D6), which the CLI
    prints as its LAST line — also when there are no topics."""
    from refmatrix import handoff, stm as stm_mod
    g = s.focus_graph(top=top)
    clean = {"nodes": [nd for nd in g["nodes"]
                       if nd["name"].lower() not in handoff._SS_FOCUS_NOISE],
             "edges": g["edges"]}
    clusters = stm_mod.cluster_focus(clean)
    topics: list[dict] = []
    if clusters:
        first: dict[str, int] = {}
        last: dict[str, int] = {}
        for i, e in enumerate(s.all_events(), 1):
            if not stm_mod.is_own_event(e):
                continue                    # bug-103: an agent's line is not the lead's topic
            for r in (e.get("refs") or []):
                first.setdefault(r, i)
                last[r] = i
        weight = {nd["name"]: nd["weight"] for nd in g["nodes"]}
        for c in clusters:
            members = sorted(c, key=lambda nm: weight.get(nm, 0), reverse=True)
            lines = [last[nm] for nm in c if nm in last] + [first[nm] for nm in c if nm in first]
            topics.append({"lead": members[0], "members": members,
                           "first_line": min(lines) if lines else None,
                           "last_line": max(lines) if lines else None})
        topics.sort(key=lambda t: t["first_line"] if t["first_line"] is not None else 10**9)
    return {"topics": topics, "events_total": g["events"],
            "anomalies": handoff.session_pointer_anomalies(root)}


def _focus_subjects(root: Path, *, timeout: float) -> dict:
    """Durable subjects from `memory_partition(root)` — the partition `change_subject`
    writes (task 3.7 #fam-focus-subjects) — through ONE budgeted daemon attempt (#budgets:
    10 s for the partition probe and the list together). A refusal is a `VerbError` with
    the daemon's words, a stall is busy; only an ABSENT daemon reads in-process (C4a)."""
    import time as _time
    deadline = _time.monotonic() + timeout

    def left() -> float:
        rem = deadline - _time.monotonic()
        if rem <= 0:
            raise VerbBusyError(f"focus subjects not answered within {timeout:g}s — the "
                                f"daemon for {root} is busy")
        return rem
    part = memory_partition(root, timeout=left())
    try:
        res = _call(root, "subject_list", {"partition": part}, timeout=left(), retries=0)
    except VerbAbsentError:
        return snapshot_read(root, lambda st: {"rows": st.list_subjects(), "partition": part},
                             partition=part)
    return {"rows": res.get("rows", []), "partition": part, "source": "daemon"}


@verb("rmx_focus_note",
      "Record a deliberate reasoning note into the project's short-term "
      "memory — the WHY behind a decision/tradeoff. `note` is an accepted "
      "alias for `text`.", aliases={"note": "text"},
      writes=True, idempotent_by={"*": None},
      timeouts={"*": SYNC_DEADLINE_S})
def focus_note(root: Path, text: str, *, session: str | None = None) -> dict:
    """A `write`: an unresolved session raises `SessionUnresolved` (task 21.1 D2), never the
    newest ring. The note is also R12's `focus_note` evidence: every delivered name it names
    as a whole token (or as a `[[doc]]` wikilink) emits one `used` event per delivered key —
    resolved from the note's own session, so a long-lived server uses its parent's pointer,
    never its spawn-time `CLAUDE_CODE_SESSION_ID`."""
    from refmatrix import stm as stm_mod, telemetry as tel
    sess, source = resolve_session_source(root, session, purpose="write")
    s = stm_mod.Stm(root, sess)
    ev = s.record("reason", str(text)[:800])
    inv = tel.invocation_source()
    evs = tel.used_events(root, session=sess, invocation=inv, evidence="focus_note",
                          match=lambda d: tel.note_used_keys(str(text), d),
                          body=str(text), turn=_live_turn(root, sess))
    if evs:
        tel.emit_recall_events(evs, root=root)
    return {"noted": True, "session": s.session, "session_source": source,
            "refs": ev.get("refs", [])[:6]}


@verb("rmx_change_subject",
      "Set the active subject (named STM partition + durable LTM container) "
      "for this session's thread of work. `subject` is an accepted alias "
      "for `label`.", aliases={"subject": "label"}, writes=True, timeouts={"*": 30.0},
      idempotent_by={"*": "natural"})
def change_subject(root: Path, label: str, *,
                   session: str | None = None) -> dict:
    from refmatrix import stm as stm_mod
    sess, source = resolve_session_source(root, session, purpose="write")
    s = stm_mod.Stm(root, sess)
    part = memory_partition(root)
    # The durable subject row FIRST, the session's STM subject only after it landed (bug-212
    # r5, ch-bsd r4 m-4, L95, 2026-11-14): r4 set the STM subject and then had the store write
    # refused, so the next promote filed under a subject the store did not hold. A failed
    # store write leaves the STM subject as it was and says so.
    prior = (s.get_subject() or {}).get("label")
    try:
        try:
            r = _call(root, "subject_upsert", {"label": label, "partition": part},
                      timeout=verb_timeout("rmx_change_subject"))
            eid = r.get("id")
        except VerbAbsentError:
            # No daemon at all (bootstrap): in-process. A BUSY daemon raises —
            # opening the slot under the writer is the lock crash. Through `local_write`,
            # the checked opener (bug-212 r4, ruling L72, 2026-11-13): a hand-rolled
            # `Store(root)` here wrote a catalog git tracks.
            eid = local_write(root, lambda s2: {"id": s2.upsert_subject(label)["id"]},
                              partition=part, create=True)["id"]
    except VerbError as e:
        kept = f"still {prior!r}" if prior else "none set"
        raise type(e)(f"{e}; the session's subject is unchanged ({kept})") from e
    rec = s.set_subject(label)
    return {"session_source": source, "subject": rec["subject"], "label": rec["label"], "id": eid,
            "session": s.session}


@verb("rmx_projects",
      "List all refmatrix projects on this machine: name, store root, "
      "daemon + supervision state; footprint=true adds disk usage "
      "(slower — stats every store).",
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def projects(root: Path, *, footprint: bool = False) -> dict:
    # `root` is the transport convention; discovery is machine-wide.
    from refmatrix import discovery
    return {"projects": discovery.all_projects(with_footprint=footprint)}


@verb("rmx_discover",
      "Which store owns a directory or a named project, and what is its daemon doing (task 24.3 "
      "R2): pass exactly one of `cwd` or `project`. Answers `{store_root, project_root, "
      "store_name, state: up | busy | absent | null, pid, identity (the store's identity.json "
      "verbatim, or null), identity_error, socket, http_socket, rmx_bin, hub: {version, "
      "verb_schema_hash}}`. A directory with no store, or an unknown project name, answers "
      "`store_root: null` and `state: null` (never an error): the caller refuses visibly. "
      "Read-only: it never starts a daemon.",
      surface="engine", tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def discover(root: Path, *, cwd: str | None = None, project: str | None = None) -> dict:
    """The mod asks once per session so store discovery is not re-implemented in TypeScript
    (D2). `cwd` is `discovery.store_for_cwd`'s walk -- the same one the CLI and the MCP server
    use; `project` is `discovery.root_for_project`'s. The record is read as written
    (`daemon.identity_path`), never rebuilt (d11); `state` is `discovery.daemon_status`
    (busy is alive and not answering, never absent). `rmx_bin` is the identity's, else the
    store's launchd registration, else null (d12; L438 (7))."""
    from refmatrix import daemon as daemon_mod, discovery, hub as hub_mod
    if (cwd is None) == (project is None):
        raise VerbArgsError("rmx_discover takes exactly one of `cwd` or `project`")
    store = (discovery.store_for_cwd(Path(cwd).expanduser()) if cwd is not None
             else discovery.root_for_project(str(project)))
    hub_part = {"version": hub_mod._hub_identity().get("version"),
                "verb_schema_hash": _verb_host_hash()}
    out: dict = {"store_root": None, "project_root": None, "store_name": None, "state": None,
                 "pid": None, "identity": None, "identity_error": None, "socket": None,
                 "http_socket": None, "rmx_bin": None, "rmx_bin_error": None, "hub": hub_part}
    if store is None:
        return out
    store = Path(store)
    st = discovery.daemon_status(store, retries=1)
    state = "up" if st["up"] else ("busy" if st["busy"] else "absent")
    ident = None
    try:
        ident = json.loads(daemon_mod.identity_path(store).read_text(encoding="utf-8"))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        out["identity_error"] = f"{daemon_mod.identity_path(store)} cannot be read: {e}"
    try:
        out["rmx_bin"] = discovery.rmx_bin_for(store, ident if isinstance(ident, dict) else None)
    except (OSError, ValueError) as e:      # plistlib.InvalidFileException is a ValueError
        out["rmx_bin_error"] = f"{type(e).__name__}: {e}"
    out.update(
        store_root=str(store),
        project_root=str(store.parent) if store.name == ".refmatrix" else None,
        store_name=discovery.store_name(store), state=state,
        pid=st["pid"] if state != "absent" else None, identity=ident,
        socket=str(daemon_mod.socket_path(store)),
        http_socket=str(store / daemon_mod.HTTP_SOCKET_NAME))
    return out


def _verb_host_hash() -> "str | None":
    """The process's verb-registry hash (the host's, computed once)."""
    from refmatrix import httpsock
    host = httpsock.registered_host()
    return host.schema_hashes()[0] if host is not None else None


# ---- verbs migrated from mcp.py (plan-3, 2026-09-14): every tool is a verb ----


@verb("rmx_where", "Find where something is across ALL your refmatrix projects + global memory — code, docs, concepts, memories. The 'where are my keys?' tool.",
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def where(root: Path, query: str, *, limit: int = 40) -> dict:
    from refmatrix import search as search_mod
    return search_mod.federated_where(query, limit=int(limit))


@verb("rmx_search", "Run a refmatrix DSL query across all projects (e.g. 'mentions:parser AND defines:parser').",
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def search(root: Path, dsl: str, *, limit: int = 50) -> dict:
    from refmatrix import search as search_mod
    return search_mod.federated_query(dsl, limit=int(limit))


@verb("rmx_locate", 'Locate full filesystem paths by filename (basename, no path) and/or keywords/concepts, across all live stores.',
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def locate(root: Path, *, file: str | None = None,
           keywords: list[str] | None = None, n: int = 10) -> dict:
    from refmatrix import search as search_mod
    return search_mod.federated_locate(file, keywords or [], limit=int(n))


@verb("rmx_task", 'Task pushdown stack for the active session: push, pop, list, current, swap. Snapshots focus on push; restores it on pop (git-stash semantics).',
      writes={"push", "pop", "swap"}, idempotent_by={"push": None, "pop": None, "swap": None},
      timeouts={"*": SYNC_DEADLINE_S})
def task(root: Path, *, action: typing.Literal["push", "pop", "list", "current", "swap"] = "list",
         desc: str | None = None, selector: str | None = None,
         session: str | None = None) -> dict:
    from refmatrix import stm as stm_mod
    sess, source = resolve_session_source(
        root, session, purpose="read" if action in ("list", "current") else "write")
    s = stm_mod.Stm(root, sess)

    def _src(r):
        # r1 #b-1: a write's session provenance travels with its result
        return {**r, "session_source": source} if isinstance(r, dict) else r
    if action == "push":
        if not desc:
            raise VerbError("task push requires 'desc'")
        return _src(s.task_push(desc))
    if action == "pop":
        return _src(s.task_pop(selector))
    if action == "list":
        return {"tasks": s.task_list()}
    if action == "current":
        return {"current": s.task_current()}
    if action == "swap":
        return _src(s.task_swap())
    raise VerbError(f"unknown task action {action!r}")


@verb("rmx_queues", 'Change-queue visibility: pending sync/stale work per project + refinement-queue depth.',
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def queues(root: Path) -> dict:
    return _hub_rpc("queues")


@verb("rmx_ingest_status", 'Poll an ingest/embed job started by rmx_ingest. Omit job_id to list all jobs; since_seq streams new events.',
      timeouts={"*": 15.0})
def ingest_status(root: Path, *, job_id: str | None = None,
                  since_seq: int | None = None, limit: int | None = None) -> dict:
    payload = {k: v for k, v in (("job_id", job_id), ("since_seq", since_seq),
                                 ("limit", limit)) if v is not None}
    return _call(root, "ingest_gmd_status", payload, timeout=verb_timeout("rmx_ingest_status"))


@verb("rmx_recall_state", "Recall session state — pull the prior handoff and orient (read-only). Returns: the latest save-state handoff (prior git/focus/tasks/recent-memory links), the live session's STM focus digest (top symbols, topics, milestones, intent arc), recent memories, current git state, daemon health, and anomalies (dirty tree, unmerged/undeployed commits, stale daemon, and each stdout line or failure of the project's .claude/recall-checks/ executables, run only in a project listed in ~/.refmatrix/recall-checks.allow). Mirror of rmx_save_state.",
      timeouts={"*": SYNC_DEADLINE_S})
def recall_state(root: Path, *, session: str | None = None,
                 memory_dir: str | None = None, max_bytes: int | None = None) -> dict:
    """The resume report. With `max_bytes` (task 25.1 R11: the SessionStart `compact|clear`
    hook runs `rmx recall-state --max-bytes N`), it also carries `text` -- the report rendered
    by `handoff.recall_state_blocks` and fitted, whole blocks only, to N UTF-8 bytes, with a
    trailer naming `rmx recall-state` when anything was cut -- and `payload_bytes`.

    A memdir that exists but cannot be read is a `VerbError` with one line of words (the user's
    2026-11-10 rule: a failure fails loudly on the console, never as a traceback); no daemon is
    NOT a failure -- the file-based blocks (handoff, git) still render and the daemon block
    says it is not running."""
    return recall_state_report(root, session=session, memory_dir=memory_dir,
                               max_bytes=max_bytes)


def recall_state_report(root: Path, *, session: str | None = None,
                        memory_dir: str | None = None, max_bytes: int | None = None,
                        whole: bool = False, source: str | None = None,
                        focus_top: int | None = None, arm: bool = False) -> dict:
    """`recall_state`'s body. `arm` (L580 (2), the `--handoff` hook only): start the watch
    when an agent is open (`handoff.arm_watch`). `whole` / `source` (task 1k D8/D9, L395): compose the WHOLE
    recall-state the handoff file and a plain `rmx recall-state` print
    (`handoff.compose_recall_state`): CLI-only, so the MCP tool keeps its structured payload
    without the slower legs (the pack child, the clones' git reads)."""
    import os as _os
    from refmatrix import handoff, stm as stm_mod
    repo = Path(root).parent
    memdir = (Path(memory_dir).resolve() if memory_dir
              else handoff.default_memory_dir(repo))
    if memdir.exists() and not _os.access(memdir, _os.R_OK | _os.X_OK):
        raise VerbError(f"recall-state: the memory dir {memdir} is not readable")
    # The pointer-error clauses are read BEFORE this call resolves its session: a read that
    # misses records a row, and the report is about the rows that were there (task 21.1 D6).
    pointer_clauses = handoff.session_pointer_anomalies(root)
    sess, sess_source = resolve_session_source(root, session, purpose="read")
    s = stm_mod.Stm(root, sess)
    try:
        rep = handoff.compose_recall_state(s, root, repo=repo, memdir=memdir,
                                           pointer_anomalies=pointer_clauses, whole=whole,
                                           source=source, focus_top=focus_top, arm=arm)
    except OSError as e:
        raise VerbError(f"recall-state: {type(e).__name__}: {e}") from e
    rep.setdefault("session", sess)
    rep.setdefault("session_source", sess_source)
    if max_bytes is not None:
        from refmatrix import hook_budget
        try:
            n = hook_budget.resolve("recall_state", max_bytes)
        except ValueError as e:
            raise VerbArgsError(str(e)) from e
        text, dropped = handoff.fit_recall_state(rep, n)
        rep["text"] = text
        rep["payload_bytes"] = hook_budget.nbytes(text)
        rep["blocks_dropped"] = dropped
    return rep


# Read actions of the `memory` verb run under this budget with ONE attempt
# (bsd-plan3-r4 #b-2); the CLI twins fall through to the lock-free replica
# past it, the MCP tool reports busy.
MEMORY_READ_ACTIONS = frozenset({"get", "list", "search", "brief"})
MEMORY_READ_BUDGET_S = 10.0
MEMORY_COMPILE_TIMEOUT_S = 600.0     # declared here so `rmx_memory` can name it (R13)

_MEMORY_OPS = {
    "get": "memory_get", "list": "memory_iter", "search": "memory_search",
    "forget": "memory_forget", "reclassify": "memory_reclassify",
    "retag": "memory_retag", "link": "memory_link", "score": "memory_score",
    "bulk_forget": "memory_bulk_forget", "dedup": "memory_dedup",
    "brief": "memory_brief",
}


def _memory_payload(action: str, a: dict) -> dict:
    """Daemon-op payload for a memory action; keys mirror the CLI memory
    subcommands (the proven callers) so the op contract stays single-sourced."""
    def keyed():
        if a.get("id") is None and a.get("name") is None:
            raise VerbArgsError(f"memory {action} requires 'id' or 'name'")
        return {"id": int(a["id"])} if a.get("id") is not None else {"name": a["name"]}
    if action in ("get", "forget"):
        return keyed()
    if action == "list":
        return {k: a[k] for k in ("mtype", "limit", "tags", "tags_match") if a.get(k) is not None}
    if action == "search":
        p = {"query": a["query"]}
        for k in ("limit", "tags", "tags_match"):
            if a.get(k) is not None:
                p[k] = a[k]
        return p
    if action == "reclassify":
        p = {"to_mtype": a["to_mtype"]}
        for k in ("from_mtype", "like", "names", "dry_run"):
            if a.get(k) is not None:
                p[k] = a[k]
        return p
    if action == "retag":
        p = keyed()
        for k in ("add", "remove", "replace"):
            if a.get(k) is not None:
                p[k] = a[k]
        return p
    if action == "link":
        p = {"src_id": int(a["id"])} if a.get("id") is not None else {"src_name": a["name"]}
        p["linkage"] = a.get("linkage", "related-to")
        p["concept"] = a["concept"]
        if a.get("weight") is not None:
            p["weight"] = a["weight"]
        return p
    if action == "score":
        p = {"concept": a["concept"]}
        for k in ("halflife_days", "cap", "explain"):
            if a.get(k) is not None:
                p[k] = a[k]
        return p
    if action == "bulk_forget":
        p = {"dry_run": bool(a.get("dry_run", False))}
        for k in ("ids", "names", "mtypes"):
            if a.get(k) is not None:
                p[k] = a[k]
        return p
    if action == "dedup":
        p = {"dry_run": bool(a.get("dry_run", False))}
        if a.get("orphan_blocks"):
            p["orphan_blocks"] = True
        return p
    if action == "brief":
        # The COMPILE scope (memory | pattern) whose corpus the detectors read
        # (26.6 r1 remedy #rm-one-corpus) arrives as `compile_scope` and goes
        # out on the op's wire key `scope`; the op refuses any other value and
        # a plan compiled for a different scope. Recall's `scope` (project |
        # global | both) is NEVER forwarded here: one parameter name carrying
        # two vocabularies let MCP brief the pattern corpus by accident
        # (bug-198, ch-bsd 26.6 r2 #m-2-r2, 2026-11-10).
        p = {}
        for k in ("min_members", "min_dates", "min_mentions", "classes", "plan"):
            if a.get(k) is not None:
                p[k] = a[k]
        if a.get("compile_scope") is not None:
            p["scope"] = a["compile_scope"]
        if a.get("save"):
            p["save"] = True
        if a.get("compile"):
            # T0.5 R5.3 (ch-bsd plan-8 r5 #s-4, 2026-11-19): the op builds the plan itself,
            # on the snapshot it derives the briefs from. Only the switch crosses the wire.
            p["compile"] = True
        return p
    return {}


_RECALL_FORWARD = ("session", "query", "k", "scope", "since", "since_seconds", "recent",
                   "exclude_mtype", "include_session", "subject", "kinds", "fuse",
                   "degree", "partition")


_MEMORY_DESCRIPTIONS = {
    # bug-198 (2026-11-10): the two scope keys are two vocabularies, so each
    # says which action reads it and what its values mean.
    "scope": "recall — project: this store; global: the shared behavior "
             "store; both: round-robin merge. get — project (default) or global: "
             "global reads the shared behavior store, never a same-named project "
             "row. Refused by brief (its compile scope is `compile_scope`); ignored "
             "by every other action",
    "compile_scope": "brief only — the memory-compile scope whose corpus all four "
                     "detectors read: memory (default; every memory except "
                     "impressions and `tag: pattern` docs) or pattern (impressions "
                     "only). Any other value is refused",
    "compile": "brief only — build the `memory compile` plan (default knobs, on "
               "`compile_scope`) inside the daemon so the plan-derived classes "
               "corroborated and singleton run; without it they are reported under "
               "`classes_not_run`. Costs the clustering pass. Refused together with `plan`",
    "plan": "brief only — an already-built `memory compile` plan (its scope must equal "
            "`compile_scope`). Refused together with `compile`",
    "orphan_blocks": "dedup only — instead of the concept↔memory fold, purge the GMD "
                     "block nodes (`<doc>#<anchor>`) whose memory or doc is gone "
                     "(bug-302); with `dry_run` lists them and purges nothing",
}


@verb("rmx_memory", "Full access to the project memory store — parity with the CLI `rmx memory` group. `action` selects the op; pass that op's params alongside.",
      descriptions=_MEMORY_DESCRIPTIONS,
      writes={"add", "forget", "reclassify", "retag", "link", "score", "bulk_forget", "dedup",
              "promote", "brief"},
      # R13: the read actions run under the read budget with ONE attempt, a compiling `brief`
      # under the compile bound (the `compile` entry: a mode of `brief`, not an action), every
      # other action under 120 s.
      timeouts={"*": 120.0, "get": MEMORY_READ_BUDGET_S, "list": MEMORY_READ_BUDGET_S,
                "search": MEMORY_READ_BUDGET_S, "brief": MEMORY_READ_BUDGET_S,
                "promote": MEMORY_READ_BUDGET_S, "compile": MEMORY_COMPILE_TIMEOUT_S},
      # R14: every write below is keyed by the stored name or id it names, so a repeat leaves the
      # state of running it once; `add` and `promote` upsert by name (`add_memory`'s guard).
      idempotent_by={"add": "natural", "forget": "natural", "reclassify": "natural",
                     "retag": "natural", "link": "natural", "score": "natural",
                     "bulk_forget": "natural", "dedup": "natural", "promote": "natural",
                     "brief": "natural"},
      # task 24.3 R9 (L438 (2), amended by L439 (1)): the global actions the mod sends are served
      # on the hub within its 25 s clamp although `"*"` declares 120 s; every other action
      # declared over 25 s (dedup, reclassify, score, bulk_forget, a compiling brief) is refused
      # there. `promote` is store-tier: it copies a PROJECT memory to the global store, and the
      # hub has no project store (L439), so it answers 404 naming the store's socket.
      tier="both", hub_clamped={"recall", "add", "forget", "retag", "link"},
      hub_actions={"recall", "add", "get", "list", "search", "forget", "reclassify", "retag",
                   "link", "score", "bulk_forget", "dedup", "brief"})
def memory(root: Path, action: typing.Literal[
               "recall", "add", "get", "list", "search", "forget", "reclassify",
               "retag", "link", "score", "bulk_forget", "dedup", "promote",
               "brief"], *,
           name: str | None = None, id: int | None = None, content: str | None = None,
           mtype: str | None = None, to_mtype: str | None = None,
           from_mtype: str | None = None, query: str | None = None,
           scope: str | None = None, k: int | None = None, limit: int | None = None,
           tags: list[str] | None = None, tags_match: str | None = None,
           add: list[str] | None = None, remove: list[str] | None = None,
           replace: list[str] | None = None, names: list[str] | None = None,
           ids: list[int] | None = None, mtypes: list[str] | None = None,
           like: str | None = None, concept: str | None = None,
           linkage: str | None = None, weight: float | None = None,
           halflife_days: float | None = None, cap: float | None = None,
           explain: bool | None = None, protect: bool | None = None,
           dry_run: bool | None = None, partition: str | None = None,
           since: str | None = None, since_seconds: float | None = None,
           recent: bool | None = None, exclude_mtype: list[str] | None = None,
           include_session: bool | None = None, subject: str | None = None,
           kinds: list[str] | None = None, fuse: bool | None = None,
           degree: int | None = None,
           min_members: int = 3, min_dates: int = 3, min_mentions: int = 4,
           classes: list[str] | None = None, save: bool = False,
           plan: dict | None = None,
           compile_scope: typing.Literal["memory", "pattern"] | None = None,
           compile: bool = False, orphan_blocks: bool | None = None,
           timeout: float | None = None, session: str | None = None) -> dict:
    """One dispatcher over the CLI `rmx memory` group. recall/add reuse the
    dedicated verbs (recall forwards every recall knob it accepts); promote
    copies project→global; everything else routes to the daemon's memory_*
    op with the project partition injected.

    brief's `compile` (T0.5 R5.3, ch-bsd plan-8 r5 #s-4, 2026-11-19) makes the
    plan-derived classes verb-first: before it only the CLI could reach
    `corroborated` / `singleton`, because only the CLI built a plan (in its own
    process, then shipped it as `plan`), so an MCP caller got both under
    `classes_not_run` unless it hand-built a plan. The plan is now built by the
    `memory_brief` op on the snapshot the briefs read."""
    a = {k: v for k, v in locals().items() if k not in ("root", "action", "timeout")}
    if action == "brief" and scope is not None:
        # bug-200 m-1 (ch-bsd bug-197/198 r1, 2026-11-10): bug-198 renamed the
        # brief's compile scope to `compile_scope` and stopped forwarding
        # `scope`, so a caller still sending the OLD key `scope=pattern` got the
        # MEMORY corpus back with no error. A renamed parameter's old spelling
        # is refused, not dropped -- before any daemon call, MCP path included.
        raise VerbArgsError(
            f"memory brief: `scope` is recall's project|global|both and is not read "
            f"by brief (got {scope!r}); pass the compile scope as "
            f"`compile_scope` (memory|pattern)")
    if action == "brief" and compile and plan is not None:
        # T0.5 ruling (2026-11-19): two plan sources in one call is refused, never
        # resolved by picking one. Either would silently discard what the caller sent.
        raise VerbArgsError(
            "memory brief: `plan` and `compile` are exclusive; `compile` builds the plan "
            "in the daemon from the snapshot the briefs read, `plan` supplies one already "
            "built. Pass one, not both")
    if action == "brief" and compile_scope is not None:
        # Before ANY daemon call (bug-198): the Literal is a schema hint, not
        # a check — `Verb.run` (the MCP path) passes whatever the client sent.
        from refmatrix.consolidate import SCOPES
        if compile_scope not in SCOPES:
            raise VerbArgsError(
                f"memory brief: compile_scope must be one of {'|'.join(SCOPES)}, "
                f"got {compile_scope!r} (recall's project|global|both is `scope`)")
    if action == "recall":
        kw = {k: v for k, v in a.items()
              if k in _RECALL_FORWARD and v is not None}
        # Through the registry: the recall verb is its own entry with its own declared bound
        # (R13), not a helper of this one.
        return VERBS["rmx_memory_recall"].run(root, kw)
    if action == "add":
        if not name or content is None:
            raise VerbError("memory add requires name and content")
        return memory_add(root, name, content, mtype=mtype or "observation",
                          tags=tags, protect=bool(protect))
    # READ actions are bounded and single-attempt (bsd-plan3-r4 #b-2: `memory
    # get` on a held writer took 390 s to reach the replica fallthrough its
    # CLI twin offers — 30 s of partition probing, then 3 × 120 s). Writes
    # keep the long timeout: a retried write is worse than a slow one.
    is_read = action in MEMORY_READ_ACTIONS and not (
        action == "brief" and save)
    # `promote` reads the project store and then writes the GLOBAL one, so its
    # project-side leg is budgeted like a read while the global write keeps its
    # own path: the library default made the verb wait 90.2 s on a held writer
    # (ping, ping, memory_get × 3) against Q11's stated one attempt, and its
    # CLI twin 180.2 s (ch-bsd plan-3 r6 #b-2, bug-027).
    budgeted = is_read or action == "promote"
    # A brief that compiles pays the clustering pass inside the op, which the
    # 10 s read budget was never sized for: before T0.5 the CLI ran that pass in
    # its own process, unbounded, and only the derivation met the budget. It
    # gets what a compile gets (one attempt either way).
    compiling = action == "brief" and bool(compile)
    # The module constants are the test-sized knob (a test patches `MEMORY_READ_BUDGET_S`); the
    # declared `timeouts` above name the same values for the schema (R13).
    read_budget = MEMORY_COMPILE_TIMEOUT_S if compiling else MEMORY_READ_BUDGET_S
    import time as _time
    budget = (float(timeout) if timeout is not None else read_budget) if budgeted else None
    _deadline = (_time.monotonic() + budget) if budget else None

    def _left(default: float) -> float:
        if _deadline is None:
            return default
        rem = _deadline - _time.monotonic()
        if rem <= 0:
            raise VerbBusyError(f"memory {action} not confirmed within {budget:g}s — daemon busy")
        return min(default, rem)
    if action == "get" and scope not in (None, "project"):
        return _memory_get_global(root, name=name, id=id, scope=scope, left=_left)
    part = partition or memory_partition(root, timeout=_left(10.0) if budgeted else None)
    require_daemon(root, retries=0 if budgeted else 2)  # busy is typed, never "not running"
    if action == "promote":
        key = {"id": int(id)} if id is not None else {"name": name}
        m = _call(root, "memory_get", {**key, "partition": part},
                  timeout=_left(30.0), retries=0).get("memory")
        if not m:
            raise VerbError("no memory matching the id/name")
        tg = list(dict.fromkeys((m.get("tags") or []) + ["behavior"]))
        # The leg that actually costs the time. Round 7 bounded the project
        # READ above and left this at `global_call`'s `timeout=60, retries=2`
        # default, so a held GLOBAL store still cost 180.2 s — r6 #b-2's number
        # to the decimal, one leg over (r7 #b-2). The bound is what is LEFT of
        # the budget (r8 M4: a fixed 30 s survived the r7 test). Since task 3.5
        # (r8 #s-2, 2026-10-19) the write goes through `global_write`, which
        # also STARTS an absent global daemon inside that budget — `retries=0`
        # had skipped `global_call`'s ensure branch, so a cold global store
        # failed promote in 0.0 s with a raw `[Errno 2]`. `Store.add_memory`
        # upserts on name, so a single attempt cannot leave a half-written row.
        return global_write("memory_add", {
            "name": m["name"], "content": m["content"],
            "mtype": m.get("mtype") or "feedback", "tags": tg,
            "metadata": m.get("metadata")}, timeout=_left(30.0))
    op = _MEMORY_OPS.get(action)
    if op is None:
        raise VerbError(f"unknown memory action {action!r}")
    try:
        payload = {**_memory_payload(action, a), "partition": part}
    except KeyError as exc:
        raise VerbError(f"missing required arg for {action}: {exc}") from exc
    if is_read:
        res = _call(root, op, payload, timeout=_left(read_budget), retries=0)
        if action == "get" and id is None and name and (res or {}).get("memory"):
            emit_memory_get_used(root, name, scope="project")
        return res
    # A WRITE honours an explicit `timeout` (task 3.4 R3, ch-bsd plan-3 r8
    # #t34-build, 2026-10-19): `rmx memory bulk-forget` deletes up to every row
    # of an mtype — the 271-card viascope cleanup — and its own daemon call had
    # carried 600 s before it was routed through this verb. Ignoring the
    # caller's timeout here would have cut that to 120 s the day it moved.
    # A compiling `brief --save` gets ONE attempt, as `memory_compile` does: three
    # 600 s attempts would be a half-hour wait (feedback_daemon_call_retries_multiply_timeouts).
    res = _call(root, op, payload, timeout=float(timeout) if timeout is not None
                else (MEMORY_COMPILE_TIMEOUT_S if compiling
                      else verb_timeout("rmx_memory", action)),
                retries=0 if compiling else 2)
    if action == "retag":
        # Task 3.7 #fam-taxonomy (r1 M6): MCP retags got no off-vocabulary note.
        from refmatrix import taxonomy as tax
        warns = tax.tag_warnings(replace if replace is not None else (add or []))
        if warns:
            res = {**res, "tag_warnings": warns}
    return res


def _memory_get_global(root: Path, *, name: "str | None", id: "int | None", scope: str,
                       left: Callable[[float], float]) -> dict:
    """`memory get --scope global` (task 25.1 R6, 19.1 R6): the row from the GLOBAL store,
    through its daemon, never a same-named project row -- the fetch pointer a packed global hit
    prints. One attempt under the read budget; the transport failure is typed by THE
    classifier, as on the recall's global leg."""
    from refmatrix import hub as hub_mod
    if scope != "global":
        raise VerbArgsError(f"memory get: scope must be project or global, got {scope!r}")
    if id is None and not name:
        raise VerbArgsError("memory get requires 'id' or 'name'")
    key = {"id": int(id)} if id is not None else {"name": name}
    groot = hub_mod.global_store_root()
    if not groot.exists():
        raise VerbAbsentError(f"no global store at {groot}")
    t = left(MEMORY_READ_BUDGET_S)
    try:
        resp = hub_mod.global_call("memory_get", key, timeout=t, retries=0)
    except Exception as e:  # noqa: BLE001 -- transport-level; typed by THE classifier
        c = classify_transport_error(e, op="memory_get", root=groot, timeout=t)
        raise type(c)(f"global store: {c}") from e
    if not resp.get("ok"):
        raise VerbError(f"global store memory_get failed: {resp.get('error')}")
    m = (resp.get("result") or {}).get("memory")
    if m is not None:
        m["scope"] = "global"
        if id is None and name:
            emit_memory_get_used(root, name, scope="global")
    return {"memory": m}


# A compile reads the memory vector matrix and holds the writer for the plan AND
# the apply; on a ~1,000-memory store that is seconds, but a busy writer queue
# adds its wait on top. One attempt (retries=0) bounded by `MEMORY_COMPILE_TIMEOUT_S`
# (defined above `rmx_memory`, which names it in its declared timeouts).


@verb("rmx_memory_compile",
      "Compile the memory corpus into subjects (dense+concept clusters named by their "
      "highest-lift shared concept). Dry run by default: returns the plan. apply=true "
      "writes subject nodes + part-of edges for ONE scope (memory | pattern), marks "
      "compiled subjects left empty `stale` (never deleted), and stamps the "
      "memory-compile derive pass. One compile per store at a time: a second call "
      "answers already_running; status=true reports a running compile.",
      descriptions={
          "scope": "memory = every memory except impressions and `tag: pattern` docs; "
                   "pattern = impressions only (subjects named subject_pattern_*)",
          "apply": "write the plan (default false = plan only)",
          "invoked_by": "who started the run (cli | mcp | hub), echoed in the result",
          "status": "report whether a compile is running; touches nothing",
          "exclude_mtypes": "mtype globs kept out of clustering; default "
                            "session*/digest*/subject",
          "prune": "re-file this scope's compiled leaves (false accretes)",
      },
      writes=True, timeouts={"*": MEMORY_COMPILE_TIMEOUT_S, "status": 10.0},
      idempotent_by={"*": "natural"})
def memory_compile(root: Path, *,
                   scope: typing.Literal["memory", "pattern"] = "memory",
                   apply: bool = False,
                   k: int = 8, threshold: float | None = None,
                   threshold_pct: float = 95.0, mutual: bool = True,
                   beta: float = 1.0, gamma: float = 0.5, bridge_min: float = 0.35,
                   hub_df_frac: float = 0.10, min_size: int = 2,
                   signal: typing.Literal["fused", "dense", "concept"] = "fused",
                   exclude_mtypes: list[str] | None = None,
                   max_subjects: int | None = None, prune: bool = True,
                   invoked_by: typing.Literal["cli", "mcp", "hub"] = "mcp",
                   status: bool = False, partition: str | None = None,
                   timeout: float | None = None) -> dict:
    """`rmx memory compile` as a verb — 19.4 R1's op half, built by task 26.6
    (plan-26), 2026-11-09. `memory compile` was LEGACY (CLI-only, planning in
    the CLI process); the daemon op `memory_compile` now plans and applies, and
    this verb is the one caller the CLI and MCP share. `scope` is the parity
    surface 26.9's pattern compile uses.

    ONE attempt (`retries=0`): a compile re-sent after a reset would land on a
    running compile, and the op's single-flight answer is the guard, not the
    transport's retry loop (feedback_daemon_call_retries_multiply_timeouts).

    `status=True` asks the `memory_compile_status` op, which the daemon serves
    on its cli pool: asked through `memory_compile` it queued behind the bg
    pool's bulk jobs (26.6 r1 remedy #rm-status-route, 2026-11-10). An applied
    run's result carries `subjects_gmd`, the subjects index the CLI writes to
    `--out` (#rm-subjects-gmd)."""
    part = partition or memory_partition(root)
    if status:
        return _call(root, "memory_compile_status", {"partition": part},
                     timeout=float(timeout) if timeout is not None
                     else verb_timeout("rmx_memory_compile", "status"),
                     retries=0)
    payload = {"scope": scope, "dry_run": not apply, "invoked_by": invoked_by,
               "partition": part, "prune": bool(prune),
               "k": k, "threshold": threshold, "threshold_pct": threshold_pct,
               "mutual": mutual, "beta": beta, "gamma": gamma,
               "bridge_min": bridge_min, "hub_df_frac": hub_df_frac,
               "min_size": min_size, "signal": signal,
               "exclude_mtypes": list(exclude_mtypes) if exclude_mtypes else None,
               "max_subjects": max_subjects}
    return _call(root, "memory_compile", payload,
                 timeout=float(timeout) if timeout is not None else MEMORY_COMPILE_TIMEOUT_S,
                 retries=0, write=bool(apply))


# The `denotes` derive reads every doc/memory id and path-less concept of a
# partition and writes one link per pair; seconds on a live store, plus the
# writer queue. One attempt (retries=0) bounded by this.
DERIVE_DENOTES_TIMEOUT_S = 600.0


@verb("rmx_derive_denotes",
      "Link every path-less concept named after an ingested doc or memory id (and its "
      "spelling variants) to that doc/memory with a `denotes` edge, so graph walks treat "
      "a misbound [[doc-id]] citation as reaching the doc. Idempotent: a second run adds "
      "nothing. Returns {added, concepts, targets, multi_target}. Needs the daemon.",
      descriptions={
          "partition": "partition to derive (default: the daemon's bound partition)",
      },
      writes=True, timeouts={"*": DERIVE_DENOTES_TIMEOUT_S}, idempotent_by={"*": "natural"})
def derive_denotes(root: Path, *, partition: str | None = None,
                   timeout: float | None = None) -> dict:
    """The `denotes` derive as a verb (bug-216 R14, 2026-11-13). Before this it
    ran only as `daemon.call(root, "denotes_link", ...)`, a capability no agent
    and no operator command could reach (.claude/PROJECT_PROFILE.md
    #constraints: every capability is a verb first; CLI and MCP expose it).
    Daemon-only by design: the derive writes links, and a write never opens the
    store in-process behind a daemon's back -- daemon down raises
    `VerbAbsentError`, which the CLI turns into a non-zero exit and the MCP
    tool into an `error`. ONE attempt (`retries=0`,
    feedback_daemon_call_retries_multiply_timeouts)."""
    payload = {"partition": partition} if partition else {}
    return _call(root, "denotes_link", payload,
                 timeout=float(timeout) if timeout is not None else DERIVE_DENOTES_TIMEOUT_S,
                 retries=0, write=True)


from refmatrix.checks import CHECK_TIMEOUT_S  # noqa: E402  (the runner's per-check bound)


@verb("rmx_rules_check",
      "Run this repository's compiled check units for a git event and report each failure. "
      "on=commit runs the commit checks over the staged files; merge runs the merge and "
      "commit checks over the merging branch's range (MERGE_HEAD); release runs the release "
      "and commit checks; auto reads the event from the repository (MERGE_HEAD, then the "
      "staged version line of pyproject.toml); head=true judges the commit HEAD names, "
      "already made, with on=auto. A merge read from the repository on a branch other than "
      "master runs the commit checks only. Returns {event, ran, passed, failed: [{id, "
      "outcome: fail|could not run|not judged, why, text, stderr, cause, seconds}], seconds, "
      "window, rows, problems, unrecorded}. Each run writes a "
      "check_run ledger row and one check_failed row per failure to the project store; with "
      "no store, `unrecorded` says the rows were not written. No daemon call.",
      descriptions={
          "on": "commit, merge, release, or auto (read from the repository)",
          "message": "path of the commit message file the checks read (RMX_CHECK_MESSAGE)",
          "repo": "the repository to check (default: the store's project directory)",
          "head": "judge the commit HEAD names, already made (needs on=auto)",
      },
      # every run appends ledger rows, so a repeat is not confirmable
      writes=True, idempotent_by={"*": None},
      timeouts={"*": CHECK_TIMEOUT_S})
def rules_check(root: Path, on: typing.Literal["commit", "merge", "release", "auto"], *,
                message: "str | None" = None, repo: "str | None" = None,
                head: bool = False) -> dict:
    """task-I1.e #d1 (plan-32; ADR-0007 #contract): the check runner as the ONE capability the
    generated `commit-msg` hook (`rmx rules check --on auto`), a person and an agent (MCP
    `rmx_rules_check`) all call. Its logic is `checks`: the event and the files are read from the
    repository, every compiled `check` of the event runs as `sh -c` from the repository root,
    side by side, each bounded by `RMX_CHECK_TIMEOUT_S`.

    A compiled table that cannot be read, or a repository whose git state cannot be read,
    raises `VerbError` naming it (no check ran: never "passed"). The ledger rows go to `root`
    only when that store exists (a clone with no store writes none, and never the global one:
    the CLI hands the work tree's own `.refmatrix`); a row that cannot be written is listed in
    `problems`, and the caller fails on it.

    `head` (bug-640): judge the commit HEAD names, already made: the command the PostToolUse
    leg names when its budget left a check not judged. The context comes from
    `checks.check_context`, the one builder both triggers share (bug-636)."""
    from refmatrix import checks, instructions
    try:
        top = checks.toplevel(Path(repo) if repo else Path(root).parent)
        entries = checks.load_checks(top)
        ctx = checks.check_context(top, on, message, head=bool(head))
    except checks.CheckError as e:
        raise VerbError(f"rules check: {e}") from None
    try:
        rep = checks.run_checks(entries, ctx)
    except checks.CheckError as e:
        raise VerbError(f"rules check: {e}") from None
    finally:
        ctx.close()
    out = rep.as_dict()
    out["repo"] = str(top)
    out["rows"] = 0
    out["problems"] = []
    out["unrecorded"] = None
    rows = checks.ledger_rows(rep)
    if rows and not Path(root).is_dir():
        # A clone with no store: no row, never the global store, and never silently (the rows
        # are ledger evidence, no-silent-failures; lead, L306 follow-up). Said, not failed: a
        # commit in a storeless checkout is not stopped for want of a ledger.
        out["unrecorded"] = (f"no store at {root}: {len(rows)} ledger row(s) (check_run, "
                             "check_failed) not written")
    if Path(root).is_dir():
        for row in rows:
            try:
                wrote = instructions.append_ledger_row(Path(root), row)
            except (instructions.LedgerWriteError, ValueError) as e:
                out["problems"].append(f"ledger row not written: {e}")
                break
            out["rows"] += 1
            if wrote.get("reap_error"):
                out["problems"].append(f"ledger reap failed: {wrote['reap_error']}")
    return out


ACTION_DEFAULTS.update({
    # task 35.4 D2: a replace is a dry run until asked (1s); an attr_set applies unless asked
    # not to (35.0 D4.3: a computed replace that needs no base).
    ("rmx_section", "replace"): {"apply": False},
    ("rmx_section", "attr_set"): {"apply": True},
})


@verb("rmx_section",
      "Read or edit ONE section of a GMD doc by ref `<doc-id>#<anchor>` (or `<path>.md#<anchor>`, "
      "`<project>/<doc-id>#<anchor>`, `[[...]]`), through the GMD toolkit, without reading the "
      "rest of the file. action=read (default) returns {text, sha, bytes, lines, children, "
      "truncated}, text cut to max_bytes. action=replace swaps the section for `content` (its "
      "anchor line first): a dry run (diff, graph, lint) until apply=true with `base`, 12+ hex "
      "of the section's `sha` from a read or a dry run; the write is refused when the section "
      "changed since, or when it drops an anchor or edge not named in drop_anchors / drop_edges. "
      "action=attr_get returns the node's attributes {attrs, inline}; action=attr_set sets "
      "`values` (KEY=VALUE) and removes `unset` keys, and applies unless apply=false; it returns "
      "the section's new `sha`, the base for a following replace. A write (replace, attr_set) "
      "needs `repo`, the git work tree whose doc it writes. The lean edit: read, then replace "
      "apply=true base=<sha[:12]>. A repeated write is a no-op (changed: false), except an "
      "attr_set that unsets a key: its replay is refused naming the key, which says the first "
      "call landed. Every result "
      "names ref, doc_id, repo, path and the toolkit that ran. No store read or write: the "
      "daemon's watcher ingests the written file.",
      descriptions={
          "ref": "<doc-id>#<anchor>; a doc ending in .md or .gmd is a path in the tree",
          "base": "12 or more hex characters of the section's sha (from a read or a dry run); "
                  "apply=true needs it unless the content is unchanged",
          "drop_anchors": "anchors the replace may drop (each as its id, e.g. `sub`)",
          "drop_edges": "edges the replace may drop, in the form a refusal prints: "
                        "`#<owner> rel: <verb> -> <target>`",
          "values": "attr_set: KEY=VALUE entries",
          "unset": "attr_set: keys to remove from the attribute block",
          "key": "attr_get: one key to read",
          "max_bytes": "bound on a read's text and a replace's diff, whole lines; 0 means whole",
          "repo": "the git work tree whose doc is read or written (required for a write; a "
                  "read defaults to the store's project)",
          "apply": "replace: write (default false, a dry run); attr_set: default true",
      },
      writes={"replace", "attr_set"},
      # ADR 0008: a replayed write is the toolkit's no-op (`changed: false`), checked before base.
      # One exception, stated in the description and the timeout text (bug-693, the lead's ruling
      # (b) on bsd-354 S4): a replayed `unset` is refused naming the key (35.0 B6 keeps refusing
      # an absent key, which catches a mistyped one), and that refusal says the first call landed.
      idempotent_by={"replace": "natural", "attr_set": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def section(root: Path, ref: str, *,
            action: typing.Literal["read", "replace", "attr_get", "attr_set"] = "read",
            content: "str | None" = None, base: "str | None" = None,
            apply: "bool | None" = None, drop_anchors: "list[str] | None" = None,
            drop_edges: "list[str] | None" = None, key: "str | None" = None,
            values: "list[str] | None" = None, unset: "list[str] | None" = None,
            max_bytes: int = 16000, repo: "str | None" = None) -> dict:
    """task 35.4 (plan-35, POP row 1s): the section verb. Thin: the mechanics (the tree, the ref's
    doc-id walk, the scope, the toolkit and its budget, the answer's mapping) are
    `refmatrix.gmd_section` (ADR 0006: an engine module behind a thin verb); the extent, the
    write contract, the lock and every anchor-level refusal are the GMD toolkit's. No daemon
    call, as `rmx_rules_check`: the CLI runs it in its own process on its cwd's tree, the mod
    tool in the daemon's verb host on the tree `repo` names."""
    from refmatrix import gmd_section
    try:
        return gmd_section.run(
            root, ref, action=action, content=content, base=base,
            apply=bool(action_default("rmx_section", action, "apply", apply)),
            drop_anchors=drop_anchors, drop_edges=drop_edges, key=key, values=values,
            unset=unset, max_bytes=max_bytes, repo=repo,
            deadline_s=gmd_section.deadline(float(verb_timeout("rmx_section", action))))
    except gmd_section.SectionArgsError as e:
        raise VerbArgsError(str(e)) from None
    except gmd_section.SectionError as e:
        raise VerbError(str(e)) from None


# ---- the hook paths the mod takes over (task 24.2a R3, R4, R6, R8) ---------------------------
#
# Engine verbs (`surface="engine"`, d6): the model never calls them and they are no MCP tools; the
# mod's own hook paths do, and so do the CLI twins that stand for the shell entries. Each verb is
# the CLI command's own body moved here, the CLI a thin adapter (D7): the shell entries' output and
# exit codes do not change.


@verb("rmx_focus_observe",
      "Record one Claude Code hook event (UserPromptSubmit input, PreToolUse tool-pre, "
      "PostToolUse tool, Stop say) in the named session's short-term memory ring. `session` is "
      "required and used as given. A `tool` event for a tool_use_id the ring already holds is "
      "dropped and answered recorded=false.",
      surface="engine", writes=True, timeouts={"*": SYNC_DEADLINE_S},
      idempotent_by={"*": "tool_use_id"})
def focus_observe(root: Path, event: typing.Literal["input", "tool-pre", "tool", "say"],
                  session: str, *, tool: str | None = None, input: dict | None = None,
                  result: dict | str | None = None, tool_use_id: str | None = None,
                  prompt: str | None = None, text: str | None = None,
                  transcript_path: str | None = None, agent_id: str | None = None,
                  cwd: str | None = None, owner_pid: int | None = None) -> dict:
    """task 24.2a R3: `rmx focus hook --event input / tool-pre / tool / say`'s body
    (`stm_capture.observe`), with the tool's name, input AND result as data (d3). The session is
    never resolved here (R2): the caller names it. A ring that cannot be written raises
    `VerbError` (the CLI twin's one `Error:` line and exit 1), never swallowed.

    Task 24.6 R9: under a mod caller (`caller.invocation == "mod"`, set by the verb host and by
    `rmx verb run`) a `tool-pre` of a textless call also keeps its full text in the session's
    call log; the shell twin (no mod caller) writes none (U1 D2c unchanged on that path)."""
    from refmatrix import stm_capture
    c = CALLER.get()
    try:
        return stm_capture.observe(
            root, event, session, tool=tool, input=input, result=result,
            tool_use_id=tool_use_id, prompt=prompt, text=text, transcript_path=transcript_path,
            agent_id=agent_id, cwd=cwd, owner_pid=owner_pid,
            call_log=c is not None and c.invocation == "mod")
    except OSError as e:
        raise VerbError(f"STM not written: {type(e).__name__}: {e}") from None


@verb("rmx_scan_prompt",
      "Read a prompt and emit the context bundles for the symbols it mentions, plus the session's "
      "topic composite. Returns {text, blocks: [{block_id, block_sha, text}], warnings}. Under a "
      "caller that stands for UserPromptSubmit it is the push the hook is: the injection "
      "capture record and the held-out arm.",
      surface="engine", timeouts={"*": 5.0})
def scan_prompt(root: Path, *, text: str, session: str | None, max_tokens: int = 2000,
                per_concept_tokens: int = 600, max_concepts: int = 5,
                exclude_namespace: list[str] = ["keyword"], include_noise: bool = False,
                fmt: typing.Literal["text", "json"] = "text",
                degree: int = 0,
                rank: typing.Literal["salience", "ppr", "enrich", "net", "assoc"] = "ppr",
                content: bool = True, content_tokens: int = 600, composite: bool = True,
                composite_max_tokens: int = 1200, composite_k: int = 3,
                composite_no_expand: bool = False, composite_every: int = 1,
                composite_intra_edges: int = 3, timeout: float = 5.0,
                max_bytes: int | None = None, **internal) -> dict:
    """task 24.2a R4, d7: `rmx scan-prompt`'s body moved out of the CLI, which is now its twin.
    `session` is the call's own session (the CLI's resolved one, which may be None: rows and
    events then carry null, never a guess), used verbatim for the row, the events, the STM seeds
    and the composite (R2: bug-100). The payload is `text` without the trailing newline the
    CLI's echo adds (L421 (2)). What is already delivered is decided as the CLI decides it, from
    the composite's sent marker.

    d7 / L421 (1): under a caller whose `hook_event` is `UserPromptSubmit` (a push) the call also
    writes the injection capture record (31.5 S0) and runs U1's hold-out (`use_observations.plan`
    asks `observed`); with no such caller it is a pull and writes neither. `**internal` (never in
    the schema): `partition` (the CLI's `-p`), `wall_t0` (the process start the phase fields
    measure from) and `deliver` (called with the text the moment it is ready, before the call's
    events and capture record are written, so a failure there never costs the hook its output)."""
    import hashlib
    import time as _time
    from refmatrix import discovery, hook_budget as _hb, stm as stm_mod, telemetry as _tel
    from refmatrix import use_observations as _uo
    from refmatrix.context import annotate_items
    from refmatrix.scan import scan_prompt as _scan
    from refmatrix.telemetry import log_query
    t_call = _time.time()
    # Task 25.1 R0b: the text render is byte-capped (a JSON render is a structured answer, not a
    # hook payload, so a cap is refused there rather than silently ignored).
    if fmt == "json":
        if max_bytes is not None:
            raise VerbArgsError("--max-bytes caps the text format; drop it or "
                                "use --format text")
        cap = None
    else:
        try:
            cap = _hb.resolve("scan_prompt", max_bytes)
        except ValueError as e:
            raise VerbArgsError(str(e)) from e
    prompt = text
    # bug-475 (fix-hooknoise): a subagent's report is no prompt: nothing scanned, nothing written.
    # The predicate is `stm.is_agent_message`, the one the CLI's envelope reader asks too.
    if not prompt.strip() or stm_mod.is_agent_message(prompt):
        return {"text": "", "blocks": [], "warnings": []}
    # L423 (1), 2026-12-01: `rmx switch scan-prompt off` pauses the hook's push (and the mod's
    # `prompt.submit`, which inherits it here), so scan-prompt can be compared with tool-keyed
    # injection. The INVOCATION decides, not the push alone: the CLI marks every text render a
    # push (24.2a), and an explicit `rmx scan-prompt` still answers. Paused: no text, nothing
    # written (no query row, no events, no capture record, no hold-out).
    # The gate and its unreadable-marker report are `switches.paused_push`'s (L600: one gate
    # for every switchable point).
    switch_warnings: list = []
    if push_caller() is not None and _tel.invocation_source() in ("hook", "mod"):
        from refmatrix import switches as _sw
        paused, switch_warnings = _sw.paused_push(root, "scan-prompt")
        if paused:
            return {"text": "", "blocks": [], "warnings": switch_warnings}
    composite_root = root if composite else None
    # Task 31.5 S0 (release A, 2026-11-15): the injection capture's switch and mode, read ONCE
    # per call, and only for the push. A JSON render is an answer, not a hook payload: never
    # captured (R0.3).
    capture = (_tel.capture_state(root)
               if fmt == "text" and push_caller() is not None else None)
    capture_mode = capture.mode if capture is not None else None
    # Task U1 D3-D7: the hold-out plan, read ONCE when the call starts (None unless this is the
    # hook's text payload). With the store's rate above 0 and no record possible, it already
    # said so on stderr (which the generated command discards, so the row counts it too, T5).
    uo_plan = (_uo.plan(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                        session=session) if fmt == "text" else None)
    gate = _uo.gate_terms(prompt) if uo_plan is not None else []
    part = internal.get("partition") or discovery.resolve_partition(root, override=None)

    def _run(s) -> dict:
        trace: dict = {}
        with log_query(s, kind="scan", body=prompt[:200], source="scan-prompt",
                       session=session) as tlog:
            result = _scan(
                s, prompt,
                max_tokens=max_tokens,
                per_concept_tokens=per_concept_tokens,
                max_concepts=max_concepts,
                rank=rank,
                degree=degree,
                exclude_namespaces=tuple(exclude_namespace),
                include_noise=include_noise,
                fmt=fmt,
                composite=composite,
                composite_root=composite_root,
                composite_k=composite_k,
                composite_expand=not composite_no_expand,
                composite_max_tokens=composite_max_tokens,
                content=content,
                content_tokens=content_tokens,
                composite_every=composite_every,
                composite_intra_edges=composite_intra_edges,
                rerank_timeout=timeout,
                trace=trace,
                # One byte held back for the newline the CLI's echo writes: the cap is on what
                # the hook PRINTS (2026-11-13: a text of exactly `cap` bytes was cap+1 on the wire).
                max_bytes=None if cap is None else max(1, cap - 1),
                capture=capture_mode,
                session=session,
            )
            tlog.cardinality = result.count("=== context for") if result else 0
            # bug-325: the call's successor substitutions and supersedes cycles, on its row
            # (the generated command discards stderr, so a cycle is COUNTED here).
            sup = trace.get("supersede") or {}
            tlog.extra.update({f"supersede_{k}": int(v) for k, v in sup.items()})
            if "edge_lines_removed" in trace:
                # task 34.2 D3: the memory bodies' edge lines the strip removed, its own field
                tlog.extra["edge_lines_removed"] = int(trace["edge_lines_removed"])
            # The item rows' partitions, read on the store that served them (R10).
            annotate_items(s, trace.get("retrieved") or [])
            annotate_items(s, trace.get("delivered") or [])
            held: list = []
            if uo_plan is not None and result:
                result, held = _scan_holdout(s, uo_plan, result, trace, gate)
            if uo_plan is not None and uo_plan.skip:
                tlog.extra["holdout_skipped"] = uo_plan.skip
            if held:
                tlog.extra["held_out"] = len(held)
        return {"result": result, "trace": trace, "qid": tlog.query_id, "held": held}

    ran = snapshot_read(root, _run, partition=part)
    out, trace, qid, held = ran["result"], ran["trace"], ran["qid"], ran["held"]
    payload = (out + "\n").encode("utf-8") if out else None
    if out and internal.get("deliver") is not None:
        internal["deliver"](out)        # the CLI twin prints it NOW, before any row is written
    # R11: the scan_prompt channel's ONE emission, after the payload is out; the phase inputs
    # come from ONE pre-prompt state read (R9), never a second read of live files.
    # bug-268 (2026-11-15): a focus graph of the wrong shape raised here, after the payload,
    # and the call exited 1 with no events; it is now counted (`stm_error`), never raised.
    phase, stm_error = stm_mod.phase_fields_checked(
        root, session, prompt, t0=internal.get("wall_t0", t_call), prompt_time=True)
    obs = None
    if uo_plan is not None:
        # D2b: the activity mode over the ring as it stood before this prompt.
        mode, mode_n = _uo.mode_counts(root, session, phase.get("stm_events_n"))
        obs = uo_plan.obs(cue_n=len(gate), mode=mode, mode_n=mode_n)
    _tel.emit_call(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                   session=session, query_id=qid,
                   retrieved=trace.get("retrieved") or [],
                   delivered=(trace.get("delivered") or []) if payload else [],
                   payload=payload, block_id=_tel.RECALL_BLOCK_IDS["scan_prompt"],
                   # bug-348: a hold-out that cut every section (the content bundle is cut
                   # whole too now) prints nothing, and its held_out rows are still the
                   # observation; `held` is empty whenever no hold-out ran.
                   phase=phase, held=held, obs=obs)
    if capture_mode is not None:
        # Task 31.5 R0.2: ONE capture record per call, after the payload is out. The outcome
        # lives on the record; the query.log row is already written (R0.2-outcome).
        cap_info = trace.get("capture") or {}
        # 24.6 R10 (AC-13): a withheld item is named in no block (the capture records what
        # was delivered, and the hold-out's own rows name what was withheld)
        gone = {str(h.get("name")) for h in held if h.get("name")}
        blocks = [({**b, "names": [n for n in b.get("names") or [] if n not in gone]}
                   if gone and b.get("names") else b) for b in cap_info.get("blocks") or []]
        _tel.write_capture(root, channel="scan_prompt", invocation=_tel.invocation_source(),
                           session=session, query_id=qid, prompt=prompt, budget_bytes=cap,
                           max_tokens=max_tokens, payload=payload, mode=capture_mode,
                           blocks=blocks,
                           blocks_error=cap_info.get("error"),
                           capture_built=int(cap_info.get("built") or 0),
                           build_ms=float(cap_info.get("build_ms") or 0.0),
                           composite_error=trace.get("composite_error"),
                           stm_error=stm_error, t0=_time.perf_counter())
    warnings = switch_warnings + [w for w in (trace.get("composite_error"),
                                              f"stm: {stm_error}" if stm_error else None) if w]
    blocks = ([{"block_id": _tel.RECALL_BLOCK_IDS["scan_prompt"],
                "block_sha": hashlib.sha256(payload).hexdigest(), "text": out}]
              if payload else [])
    return {"text": out, "blocks": blocks, "warnings": warnings}


def _scan_holdout(s, plan, result: str, trace: dict, gate: "list[str]") -> "tuple[str, list]":
    """Task U1 D2/D3 on scan-prompt's text payload: the cue and path of every delivered item
    (ONE read on the snapshot `s` the call already holds), then the plan's chosen items cut out
    of the payload, nothing in their place. `trace["delivered"]` becomes what stays (offsets
    moved); returns (the payload text, the withheld items with their retrieved rank)."""
    from refmatrix import use_observations as _uo
    delivered = trace.get("delivered") or []
    # The concepts the scan already resolved its candidates to (`match_concepts`), so the cue
    # costs no second concept lookup; only the items' paths are read.
    resolved = trace.get("concepts") or {}
    term_ids, name_ids = _uo.cue_from_resolved(gate, resolved)
    _t, _n, paths = _uo.cue_and_paths(
        s, [], [], [i for it in delivered if (i := it.get("entity_id")) is not None])
    _uo.set_paths(delivered, paths, Path(s.root).parent)
    _uo.annotate(delivered, term_ids=term_ids, name_ids=name_ids,
                 names=_uo.name_map((n, c) for n, (c, _tok) in resolved.items()), terms=gate)
    chosen = plan.select(delivered)
    if not chosen:
        return result, []
    base = result.encode("utf-8")
    # L291 (1) B1: a symbol section whose every item is withheld goes whole (`section_cut`).
    sections = [tuple(c) for it in delivered if (c := it.get("section_cut"))]
    # L298 (2): a group whose every entry is withheld goes with its label.
    sections += [(int(it["offset_bytes"]) + int(g[0]), int(it["offset_bytes"]) + int(g[0])
                  + int(g[1])) for it in delivered for key in ("group_cut", "label_cut")
                 if (g := it.get(key)) and it.get("offset_bytes") is not None]
    gone: list = []
    payload, kept, done = _uo.withhold(base, delivered, chosen, extra=sections, applied=gone)
    # L317 (bug-348): a kept pathless anchor whose every entry went is cut with its section, as
    # rate 0 drops a bundle with nothing left to show: retrieved, not delivered, not held out.
    drop = _uo.emptied_anchors(delivered, done)
    held_idx = done
    if drop:
        gone = []
        payload, kept, done = _uo.withhold(base, delivered, sorted(set(done) | set(drop)),
                                           extra=sections, applied=gone)
        held_idx = [i for i in done if i not in set(drop)]
    held = _uo.held_rows(delivered, held_idx, trace.get("retrieved") or [])
    if done:
        # L291 (1) B1 the tier headers name no removed section; L291 (9) M1 the footers count
        # what is left. Both edit the cut payload (the kept items' offsets move with them).
        payload, kept = _uo.apply_edits(
            payload, kept, _uo.header_edits(payload, delivered, gone)
            + _uo.footer_edits(base, payload, delivered, done, gone))
        # Task 24.6 A1 (5): the legend names exactly the codes the kept rows use (L298 (2)).
        payload, kept = _uo.apply_edits(payload, kept, _uo.legend_edits(payload))
    trace["delivered"] = kept
    return payload.decode("utf-8"), held


# R6: ONE attempt per call; busy is `VerbBusyError`, never an in-process fallback for `flush`.
@verb("rmx_sync",
      "Drain the store's dirty queue (action=flush: one attempt, answered with the flush's counts; "
      "wait=true allows the long bound a big queue needs; handoff=true hands the flush to the "
      "daemon and answers its ack, {queued, sync_errors}) or append paths to it "
      "(action=enqueue, files required). A busy daemon is VerbBusyError, never an in-process "
      "flush.",
      surface="engine", writes=True,
      # `flush`: the one attempt a hook-time caller makes; `flush-wait`: a caller that will wait
      # for a big drain; `handoff`: the hand-off (an ack, not a flush), the Stop hook's form on
      # both transports, declared SYNCHRONOUS (at most `SYNC_DEADLINE_S`), so the mod's turn
      # returns on the ack, not on the drain (task 24.6 AC-12, q5: it replaced `flush-async`)
      timeouts={"flush": 60.0, "flush-wait": 600.0, "handoff": SYNC_DEADLINE_S,
                "enqueue": SYNC_DEADLINE_S},
      idempotent_by={"flush": "natural", "enqueue": "natural"})
def sync(root: Path, action: typing.Literal["flush", "enqueue"], *,
         files: list[str] | None = None, wait: bool = False, handoff: bool = False,
         timeout: float | None = None, **internal) -> dict:
    """task 24.2a R6: `rmx sync --flush-queue` / `--enqueue-only` as a verb. `flush` dials the
    daemon's `flush_queue` op ONCE (`retries=0`), under `timeout` (default: the declared `flush`
    bound, or `flush-wait` with `wait=True`); the answer is the op's own dict (`added`,
    `updated`, `purged`, `touched`). The op takes the writer, so a held writer makes the call
    time out as `VerbBusyError` (the caller retries later), never an in-process flush.
    `enqueue` appends `files` to `dirty.queue` and opens no catalog; with no store directory
    there is nothing to enqueue against and it is a no-op (a hook fires on edits outside any
    indexed project). Only the paths the store owns are appended (`sync.enqueue_owned`, bug-677:
    its project tree and its project's memory dir); each other path is refused, recorded in the
    store's `hook_failures.jsonl` (said at the next SessionStart) and named in the answer's
    `refused`. `handoff=True` (task 24.6 AC-12, q5; it was the undeclared
    `async_handoff`, which `Verb.run` dropped for a mod caller) dials `flush_queue_async`, which
    acks and flushes on a daemon thread: the CLI twin's `--async` and the mod's Stop flush; it
    answers `queued` and any recorded `sync_errors`. `**internal` (never in the schema):
    `project_root` and `semantic`."""
    from refmatrix import sync as syncmod
    if action == "enqueue":
        if not files:
            raise VerbArgsError("sync enqueue requires files")
        if not Path(root).is_dir():
            return {"enqueued": 0, "skipped": f"no store at {root}"}
        return syncmod.enqueue_owned(Path(root), [str(p) for p in files])
    if action != "flush":
        raise VerbArgsError(f"unknown sync action {action!r}")
    handoff = bool(handoff)
    key = "handoff" if handoff else "flush-wait" if wait else "flush"
    t = float(timeout) if timeout is not None else verb_timeout("rmx_sync", key)
    op = "flush_queue_async" if handoff else "flush_queue"
    payload = {"project_root": str(internal.get("project_root") or Path(root).parent),
               "semantic": bool(internal.get("semantic", False))}
    return _call(root, op, payload, timeout=t, retries=0, write=True)


@verb("rmx_rules_fire",
      "Run one tool call through the compiled instruction table: the dispatcher behind the "
      "PreToolUse / PostToolUse hook entries. Returns the decision as data: {decision: deny | "
      "ask | null, reason, context, units, failures}.",
      surface="engine", writes=True,
      # bug-638: it writes the rules ledger and the once files, no store row: the read lane
      lane="read",
      # DISPATCH_TIMEOUT_S (10) minus the one second the dispatcher keeps for itself (D8)
      timeouts={"*": 9.0},
      # a repeat appends its own ledger rows and the once-ledger answers it differently
      idempotent_by={"*": None})
def rules_fire(root: Path, event: typing.Literal["PreToolUse", "PostToolUse"], session: str,
               envelope: dict, **internal) -> dict:
    """task 24.2a R8 (ADR 0007 #dispatcher): `instructions.fire` behind a verb, with the same
    compiled table, `decide`, once-ledger, budget and ledger rows. `session` is the call's own
    (used verbatim: it replaces the envelope's `session_id`, the key `fire` reads). `failures` is
    what the CLI twin counts and exits 1 on, AFTER the decision is printed (D8, bug-308).
    `**internal`: `started`, a `time.monotonic()` value, the start of the dispatcher's budget (the
    CLI passes its process start)."""
    import time as _time
    from refmatrix import instructions
    env = {**envelope, "session_id": session} if session else dict(envelope)
    res = instructions.fire(Path(root), event, json.dumps(env),
                            started=internal.get("started", _time.monotonic()))
    return {**instructions.decision_of(res.stdout), "units": list(res.units),
            "failures": list(res.failures)}


def emit_memory_get_used(root: Path, name: str, *, scope: str = "project") -> int:
    """R12 `memory_get_by_name`: an explicit, BY-NAME memory read (the CLI `rmx memory get`
    on its verb path AND its replica fall-through, and the MCP `rmx_memory get` action) of a
    memory this session was delivered emits ONE `used` event. A `hook` call, a read by id,
    recall's internal per-hit `memory_get` (`_call(root, "memory_get", …)`) and the daemon op
    never emit (19 #b-6)."""
    from refmatrix import telemetry as tel
    inv = tel.invocation_source()
    if inv == "hook":
        return 0
    session = tel.resolve_event_session(root)
    key = (name, "memory", scope)
    evs = tel.used_events(root, session=session, invocation=inv,
                          evidence="memory_get_by_name",
                          match=lambda d: [key] if key in d else [], body=name,
                          turn=_live_turn(root, session))
    return tel.emit_recall_events(evs, root=root) if evs else 0


def _bus_sender(root: Path, explicit: "str | None") -> str:
    """explicit `from`/`agent` → $RMX_AGENT → this store's project name →
    hostname (a bus command run outside any store). Co-located agents share a
    hostname; the project is the only default that tells receivers WHO
    published."""
    import os
    import socket
    from refmatrix import discovery
    if explicit:
        return explicit
    env = os.environ.get("RMX_AGENT")
    if env:
        return env
    if Path(root).parent.is_dir():
        return discovery.store_name(root)   # the project the store belongs to
    return socket.gethostname()


def _hub_rpc(op: str, args: "dict | None" = None) -> dict:
    """The ONE hub boundary for the verbs: a hub that is down, an op that
    answers ok:false, or a socket that times out are all a typed VerbError
    with the hub's own words — never `{}` (ch-bsd plan-3 r2 #b-1: ten bus
    twins and `rmx hub queues` swallowed refusals and died on the empty
    dict).

    In the hub's own verb host (`hub-http.sock`, task 24.3 d7) the op is dispatched in
    process (`Hub.dispatch`, the handler `hub.sock`'s own connection runs), never dialled:
    the hub dialling itself is the self-dial of 24.2's ADR 0008 one level up."""
    import socket as _socket
    from refmatrix import hub as hub_mod, httpsock
    in_hub = httpsock.in_hub()
    if in_hub is not None:
        resp = json.loads(json.dumps(in_hub.daemon.dispatch(op, args or {}), default=str))
    else:
        if not hub_mod.is_running():
            raise VerbError(f"hub not running — `{op}` needs it (`rmx hub start`)")
        try:
            resp = hub_mod.rpc(op, args) if args is not None else hub_mod.rpc(op)
        except (TimeoutError, _socket.timeout, OSError) as e:
            raise VerbError(f"hub rpc {op} failed ({e}) — a daemon is busy or the hub "
                            f"is wedged; retry, or `rmx hub status`") from e
    if not isinstance(resp, dict) or not resp.get("ok"):
        err = (resp or {}).get("error") if isinstance(resp, dict) else resp
        raise VerbError(f"hub {op} refused: {err or 'no response'}")
    return resp.get("result", {})


@verb("rmx_bus_pub", "Publish a message to the agent bus (proj:<name>:<topic> or global:<topic>). `from` defaults to this server's project; pass `reply_to` (a prior message id) to thread a reply. `about` tags the message with the project it concerns (default: the <name> of a proj:<name>: channel); it is a tag, never a store lookup. `project` is the transport target like on every tool: publish FROM that registered store.", aliases={"from": "sender"},
      descriptions={"about": "The project this message is about: a free tag stored on the "
                             "message (the hub row's `project`), never resolved to a store. "
                             "Default: the <name> of a proj:<name>:<topic> channel."},
      tier="hub", writes=True, idempotent_by={"*": None},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_pub(root: Path, channel: str, body: str, *, type: str = "announce",
            sender: str | None = None, about: str | None = None,
            reply_to: str | None = None) -> dict:
    """Why `about` (task 25.1 #r10-bus, user decision 2026-11-10, built rev 7 F1 2026-11-13):
    `project` was both the MCP transport target and this verb's message tag, and the transport
    reads the key first -- so tagging a message about a project with no store raised under
    R10, and a known name both moved the sender AND tagged the row. The tag is `about`;
    `project` is only the transport's (`mcp._resolve_root`)."""
    if about is None and channel.startswith("proj:"):
        parts = channel.split(":")
        about = parts[1] if len(parts) > 1 else None
    # task-6d D2: the publishing loop, from the caller context the verb host seeds (`session`,
    # `caller.agent_id`); the CLI and the hub's own publishes leave both null. The wake's echo
    # filter and its reply rule read them; `from` stays the display name.
    c = CALLER.get()
    return _hub_rpc("bus_pub", {"channel": channel, "body": body, "type": type,
                                "from": _bus_sender(root, sender), "project": about,
                                "reply_to": reply_to,
                                "origin_session": (c.session or None) if c else None,
                                "origin_agent": (c.agent_id or None) if c else None})


@verb("rmx_bus_wait", "Wait (long poll, at most 20 s) for bus mail addressed to you: messages on your session's address `session:<sid>` (or your agent's, `session:<sid>:agent:<agentId>`), replies to messages you published, and new messages on the `channels` patterns you name (never a `session:` pattern). Returns at once when something is unread, else on the first matching publish, else empty at `timeout_s`. `consume=true` marks what it returns read; otherwise pass the answer's `acks` back as `ack`. Reply to a message with bus_pub and its id as `reply_to`.",
      descriptions={
          "channels": "Subscription patterns (`proj:<name>:*`, exact names); a `session:` "
                      "pattern is refused: addresses are reached only by address.",
          "timeout_s": "How long to wait when nothing is unread; clamped to 20 s and to the "
                       "request's deadline less 1 s.",
          "consume": "Mark what is returned read (default). False: the same mail comes again "
                     "until its `acks` are passed back as `ack`.",
          "ack": "A previous answer's (or delivery's) `acks`, settled before the wait; "
                 "forward-only, an older ack never un-reads.",
          "loops": "`caller`: your own loop's mail; `session`: every loop of the session, "
                   "rendered per recipient into `deliveries` (the mod's wake).",
          "sessions": "Earlier session ids of this process (after /clear) whose mail is "
                      "yours too.",
          "agent": "The cursor key for a caller with no session (the CLI).",
          "n": "At most this many messages, oldest first.",
      },
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_wait(root: Path, *, channels: list[str] | None = None, timeout_s: float = 20.0,
             consume: bool = True, ack: list[dict] | None = None,
             loops: typing.Literal["caller", "session"] = "caller",
             sessions: list[str] | None = None, agent: str | None = None,
             n: int | None = None) -> dict:
    """task-6d D3/D4 (the bus wake): the long poll the mod's wake runs (`loops="session"`,
    `consume=false`) and the one a model or an agent can call in its own turn. It runs on the
    hub's `hub-wait` lane (`verbs_host.HubHandler`), never on `hub-verb`, so a dozen sessions
    each holding a 20 s poll never starve the hub's other verbs. The session and the agent come
    from the caller context the host seeds; `agent` is the key of a caller with none (`rmx bus
    wait --agent`). The wait is clamped here to the hub request's deadline less 1 s (so the
    answer always beats the 25 s sync deadline) and in the bus to 20 s."""
    from refmatrix import bus as bus_mod, httpsock
    pats = [channels] if isinstance(channels, str) else list(channels or [])
    bad = [p for p in pats if bus_mod.refused_pattern(p)]
    if bad:
        raise VerbArgsError(f"a session: pattern is refused: {bad}; addresses are reached only "
                            f"by address (your own `session:<sid>` mail comes without one)")
    c = CALLER.get()
    session = (c.session or None) if c else None
    caller_agent = (c.agent_id or None) if c else None
    if not session and not agent:
        raise VerbArgsError("rmx_bus_wait needs the caller's session (the mod's request "
                            "carries it) or an explicit `agent` key")
    if ack is not None and not isinstance(ack, list):
        raise VerbArgsError(f"`ack` is a previous answer's `acks` list, got {type(ack).__name__}")
    for a in ack or []:
        if not (isinstance(a, dict) and isinstance(a.get("key"), str)
                and isinstance(a.get("channel"), str) and isinstance(a.get("seq"), int)
                and not isinstance(a.get("seq"), bool)):
            raise VerbArgsError(f"an ack is {{key, channel, seq}} as an answer gave it: {a!r}")
    try:
        t = float(timeout_s)
    except (TypeError, ValueError):
        raise VerbArgsError(f"timeout_s must be a number of seconds, got {timeout_s!r}") from None
    if t != t or t < 0:
        raise VerbArgsError(f"timeout_s must be >= 0, got {timeout_s!r}")
    left = httpsock.bounded(None)
    if left is not None:
        t = min(t, max(0.0, left - 1.0))
    return _hub_rpc("bus_wait", {"session": session, "caller_agent": caller_agent,
                                 "sessions": list(sessions or []), "agent": agent,
                                 "channels": pats, "loops": loops, "consume": bool(consume),
                                 "ack": ack, "timeout_s": t, "n": n})


@verb("rmx_bus_history", 'Read recent messages on a bus channel.',
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def bus_history(root: Path, channel: str, *, n: int = 20,
                status: typing.Literal["active", "archived", "deleted", "all"] = "active") -> dict:
    return _hub_rpc("bus_history", {"channel": channel, "n": int(n), "status": status})


@verb("rmx_bus_channels", 'List live bus channels (with message counts), optionally filtered by a glob like `proj:*` or `proj:cliquedb:*`. Channel discovery for the bus.',
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def bus_channels(root: Path, *, glob: str | None = None) -> dict:
    import fnmatch
    chans = _hub_rpc("bus_channels").get("channels", [])
    if glob:
        chans = [c for c in chans if fnmatch.fnmatch(str(c.get("channel", "")), glob)]
    return {"channels": chans}


@verb("rmx_bus_read", 'Read bus messages you have NOT seen yet across matching channels, advancing your read-cursor (unless peek=true). `channels` is a list of patterns (`proj:*`, `global:`, exact); default `*`. Use this instead of bus_history to poll for new messages without re-reading old ones.', aliases={"from": "agent"},
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_read(root: Path, *, channels: list[str] | None = None, channel: str | None = None,
             agent: str | None = None, peek: bool = False, n: int | None = None) -> dict:
    chans = channels if channels is not None else ([channel] if channel else ["*"])
    if isinstance(chans, str):
        chans = [chans]
    return _hub_rpc("bus_read", {"agent": _bus_sender(root, agent), "channels": chans,
                                 "peek": bool(peek), "n": n})


@verb("rmx_bus_mark_read", 'Mark a channel read up to a point (default: everything) without returning the messages.', aliases={"from": "agent"},
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_mark_read(root: Path, channel: str, *, agent: str | None = None,
                  upto_seq: int | None = None) -> dict:
    return _hub_rpc("bus_mark_read", {"agent": _bus_sender(root, agent),
                                      "channel": channel, "upto_seq": upto_seq})


@verb("rmx_bus_delete", 'Soft-delete a bus message by id — hidden from history/read, recoverable until purge.',
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_delete(root: Path, id: str) -> dict:
    return _hub_rpc("bus_delete", {"id": id})


@verb("rmx_bus_archive", 'Archive bus messages (still readable via bus_history status=archived): by `id`, or a whole `channel` (optionally only those with ts < `before_ts`).',
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_archive(root: Path, *, id: str | None = None, channel: str | None = None,
                before_ts: float | None = None) -> dict:
    return _hub_rpc("bus_archive", {"id": id, "channel": channel, "before_ts": before_ts})


@verb("rmx_bus_unarchive", 'Restore an archived bus message to active.',
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_unarchive(root: Path, id: str) -> dict:
    return _hub_rpc("bus_unarchive", {"id": id})


@verb("rmx_bus_purge", 'Hard-remove bus messages — the only destructive path. Default reaps soft-deleted rows; status=archived reaps the archive; status=all + before_ts prunes old history.',
      tier="hub", writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def bus_purge(root: Path, *, status: str = "deleted", channel: str | None = None,
              before_ts: float | None = None) -> dict:
    return _hub_rpc("bus_purge", {"status": status, "channel": channel, "before_ts": before_ts})


@verb("rmx_bus_stats", 'Bus overview: per-status totals + per-channel breakdown (active/archived/deleted) + your unread counts.', aliases={"from": "agent"},
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def bus_stats(root: Path, *, agent: str | None = None) -> dict:
    return _hub_rpc("bus_stats", {"agent": _bus_sender(root, agent)})


# ---- task 3.7 batch A: curation, taxonomy, curator ---------------------------

_CURATE_FLAGS = {"protect": ("protected", True), "unprotect": ("protected", False),
                 "noise": ("noise", True), "unnoise": ("noise", False)}


@verb("rmx_curate",
      "Entity curation — the PRIMER's `rmx protect|unprotect|noise|unnoise|forget <sel>`. "
      "Select by names, like (SQL LIKE glob), namespace, and/or kind. forget previews by "
      "default (dry_run=true); a destructive forget selected only by kind/namespace also "
      "needs broad=true.",
      writes=True, idempotent_by={"*": "natural"},
      timeouts={"*": 60.0, "forget": 600.0})
def curate(root: Path, action: typing.Literal["protect", "unprotect", "noise", "unnoise",
                                              "forget"], *,
           names: list[str] | None = None, like: str | None = None,
           namespace: str | None = None, kind: str | None = None,
           dry_run: bool = True, broad: bool = False, partition: str | None = None,
           timeout: float | None = None) -> dict:
    """Task 3.7 #fam-curation over the existing `set_flag` / `forget` daemon ops (writes via
    `_call`, one attempt: 60 s; a destructive forget 600 s, #budgets). No daemon at all →
    the same selector on the in-process store (C4a). `forget` previews unless
    `dry_run=False` (#fam-curation-forget): an agent's first call shows what WOULD go, and a
    sweep selected only by `kind` / `namespace` must also say `broad=True` — the refusal
    names the count it would remove. The CLI keeps its confirm / `-y` gate and passes
    `dry_run=False, broad=True` after it."""
    sel = {"names": list(names) if names else None, "like": like,
           "namespace": namespace, "kind": kind}
    if not any(sel.values()):
        raise VerbArgsError(f"curate {action} needs a selector: names, like, namespace, "
                            f"or kind — a bare call would touch every entity")
    part = partition or project_partition(root)
    if action in _CURATE_FLAGS:
        flag, value = _CURATE_FLAGS[action]
        return _write_or_local(
            root, "set_flag", {"flag": flag, "value": value, **sel},
            timeout=float(timeout) if timeout is not None else verb_timeout("rmx_curate", action),
            partition=part,
            local=lambda s: s.set_flag_by_selector(flag, value, **sel))
    if action != "forget":
        raise VerbArgsError(f"unknown curate action {action!r}")
    # The preview runs the same selector scan as the purge, so it carries the same 600 s
    # budget (remedy r1 R-RM5: 60 s cut a large preview short).
    forget_budget = float(timeout) if timeout is not None else verb_timeout("rmx_curate", "forget")
    preview_budget = forget_budget

    def _preview() -> dict:
        return _write_or_local(root, "forget", {"dry_run": True, **sel},
                               timeout=preview_budget, partition=part,
                               local=lambda s: s.forget_by_selector(dry_run=True, **sel))
    if dry_run:
        return _preview()
    if not sel["names"] and not sel["like"] and not broad:
        n = len(_preview().get("names") or [])
        raise VerbArgsError(
            f"forget selected only by kind/namespace would remove {n} entit"
            f"{'y' if n == 1 else 'ies'}; pass broad=true to confirm a sweep that wide "
            f"(or narrow it with names / like)")
    return _write_or_local(root, "forget", {"dry_run": False, **sel},
                           timeout=forget_budget, partition=part,
                           local=lambda s: s.forget_by_selector(dry_run=False, **sel))


@verb("rmx_taxonomy",
      "The shared memory-tag vocabulary (~/.refmatrix/taxonomy.json): list it, add a tag "
      "under a category, or remove a tag. Memory tags outside it come back as tag_warnings "
      "from rmx_memory_add / rmx_memory retag.",
      writes={"add", "remove"}, idempotent_by={"add": "natural", "remove": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def taxonomy(root: Path, action: typing.Literal["list", "add", "remove"], *,
             category: str | None = None, tag: str | None = None,
             desc: str = "", color: str = "#64748b") -> dict:
    """Task 3.7 #fam-taxonomy. `root` is unused — the vocabulary is user-level, shared by
    every store. `add` / `remove` refuse to write over a corrupt file (the data-loss
    defect: it silently loaded the defaults and the next add overwrote the user's
    vocabulary); `list` degrades to an empty vocabulary with a warning; a read never
    writes (#fam-taxonomy-corrupt)."""
    from refmatrix import taxonomy as tax
    if action == "list":
        data, warnings = tax.read()
        return {"categories": data.get("categories", {}), "path": str(tax.taxonomy_path()),
                "warnings": warnings}
    try:
        if action == "add":
            if not category or not tag:
                raise VerbArgsError("taxonomy add requires 'category' and 'tag'")
            tax.add_tag(category, tag, description=desc, color=color)
            return {"added": True, "tag": tag, "category": category}
        if action == "remove":
            if not tag:
                raise VerbArgsError("taxonomy remove requires 'tag'")
            return {"removed": tax.remove_tag(tag), "tag": tag}
    except tax.TaxonomyCorrupt as e:
        raise VerbError(str(e)) from e
    except OSError as e:
        # Remedy r1 R-RM6: a write that cannot write (a read-only home, a full disk)
        # names the file instead of escaping as a raw OSError.
        raise VerbError(f"taxonomy file {tax.taxonomy_path()} could not be written "
                        f"({type(e).__name__}: {e})") from e
    raise VerbArgsError(f"unknown taxonomy action {action!r}")


@verb("rmx_curator",
      "The gmd-curator change queue (a spool of watcher flushes). action=status returns the "
      "queued {ts, path, reason} entries of the oldest spool files plus a `token` naming "
      "exactly those files; action=drain with that token deletes exactly them — a flush "
      "written after the status is never in the token, so nothing is drained unread.",
      writes={"drain"}, idempotent_by={"drain": "natural"},
      timeouts={"*": SYNC_DEADLINE_S})
def curator(root: Path, action: typing.Literal["status", "drain"] = "status", *,
            max_entries: int = 500, token: list[str] | None = None, limit: int = 10,
            max_bytes: int | None = None, **internal) -> dict:
    """Task 3.7 #fam-refine-drain (r1 B3, redesigned r4). The shared `curator.queue` file was
    the defect: drain read nothing, so entries appended between an agent's status and its
    drain were destroyed unread, and the hooks drained it on every prompt. Now each watcher
    flush is its own spool file (`gmd_curator`), status names the files it read, and drain
    deletes exactly those. A file a concurrent drain already took is `missing`, never an
    error and never a reason to delete anything else.

    Task 24.6 R1 (event map row 1): `status` also answers `text`, the line the hook prints (a
    summary under `hook_budget`'s `curator_status` bytes, `limit` paths at most, whole paths
    only; `""` for an empty spool), and `shown`, the paths that line names. The render moved
    here from `rmx curator status`, so the mod adds the same line the shell entry prints and
    renders nothing itself.

    Task 24.6 A1 (4): bug-476's once-per-change rule is decided HERE, so the shell hook and the
    mod say the line once per session and again only when it changes. A HOOK call's `text` is
    `""` (and `said_before` true) when its session already got this exact line
    (`_curator_hook_session` names the session; any other call always gets the line).
    `**internal` (never in the schema): `drains` (the CLI's `status --drain`, which prints every
    entry it drains, so it is never suppressed: bsd-0904 B1)."""
    from refmatrix import gmd_curator
    try:
        if action == "status":
            out = gmd_curator.read_spool(root, max_entries=max_entries)
            if not internal.get("drains") and _curator_hook_call():
                # L600 (2026-12-08): `rmx switch curator off` pauses the line a hook or the
                # mod's push says; the queue is read and kept, nothing is drained, and the line
                # is not marked said (it is said once the switch is on again). An explicit
                # `rmx curator status` (and any `--drain`) still answers.
                from refmatrix import switches as _sw
                paused, sw_warn = _sw.paused_push(root, "curator")
                # The gate said an unreadable marker on stderr (the shell hook's surface, which
                # `rmx curator status` would print a second time from `warnings`); a caller's
                # (the mod's) host stderr reaches no transcript, so it gets it on `warnings`.
                if sw_warn and CALLER.get() is not None:
                    out["warnings"] = list(out.get("warnings") or []) + sw_warn
                if paused:
                    out["text"], out["shown"], out["paused"] = "", [], True
                    return out
            out["text"], out["shown"] = _curator_line(root, out, limit=limit,
                                                      max_bytes=max_bytes)
            session = None if internal.get("drains") else _curator_hook_session()
            if session and out["text"]:
                said, warns = _curator_line_said_before(Path(root), out["text"], session)
                if warns:
                    out["warnings"] = list(out.get("warnings") or []) + warns
                if said:
                    out["text"], out["said_before"] = "", True
            return out
        if action == "drain":
            if not token:
                raise VerbArgsError("curator drain requires the `token` from curator status "
                                    "(the spool file names it read)")
            return gmd_curator.drain_spool(root, list(token))
    except gmd_curator.SpoolTokenError as e:
        raise VerbArgsError(str(e)) from e
    except OSError as e:
        raise VerbError(f"curator spool under {root}: {e}") from e
    raise VerbArgsError(f"unknown curator action {action!r}")


def _curator_hook_call() -> bool:
    """True when a hook or the mod asks for the curator line (L600's `curator` switch): a
    caller standing for a hook event (the mod's push), or the shell hook
    (`RMX_INVOCATION_SOURCE=hook`, which HOOK_ENV exports). An agent's or an operator's
    explicit `rmx curator status` is no hook call. The predicate `_curator_hook_session`
    narrows to the calls that also name a session."""
    from refmatrix import telemetry as _tel
    c = CALLER.get()
    if c is not None and c.hook_event:
        return True
    return _tel.invocation_source() == "hook"


def _curator_hook_session() -> "str | None":
    """The session whose hook asks for the curator line, or None when the call is no hook's
    (task 24.6 A1 (4); bug-476, bsd-0904 B1). The mod's push names it on its caller
    (`hook_event` set, `session` the request's); the shell hook (`RMX_INVOCATION_SOURCE=hook`,
    which HOOK_ENV exports) reads `CLAUDE_CODE_SESSION_ID`, which Claude Code sets in every child
    of a session. An agent's explicit `rmx curator status` (or a mod call with no hook event) is
    no hook call: it always gets the line. Which call is a hook's is `_curator_hook_call`."""
    import os
    if not _curator_hook_call():
        return None
    c = CALLER.get()
    if c is not None and c.hook_event:
        return (c.session or "").strip() or None
    return os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip() or None


def _curator_line_said_before(root: Path, line: str, session: str
                              ) -> "tuple[bool, list[str]]":
    """bug-476 (2026-12-01): `curator-queue: 249 ... change(s)` came back unchanged on every
    prompt of a session, ~500 B each. (True when `session` was already given exactly `line`,
    the warnings): the last line said is kept under the store, one file per session, so parallel
    sessions never share a write. A state that cannot be read or written is a warning (the
    caller says it on stderr) and the line is given. Moved from `cli.hub_cmds` by task 24.6 A1
    (4), so the shell hook and the mod share one rule and one state."""
    import hashlib
    import os
    import re
    import threading
    name = re.sub(r"[^A-Za-z0-9._-]", "_", session)[:120]
    p = root / "curator_said" / f"{name}.sha"
    digest = hashlib.sha256(line.encode("utf-8")).hexdigest()
    warns: "list[str]" = []
    try:
        if p.read_text(encoding="ascii").strip() == digest:
            return True, warns
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as e:
        warns.append(f"could not read the said-line state {p}: {type(e).__name__}: {e}")
    tmp = p.with_name(f".{p.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(digest + "\n", encoding="ascii")
        os.replace(tmp, p)
    except OSError as e:
        warns.append(f"could not keep the said-line state {p}: {type(e).__name__}: {e}; the "
                     f"line prints again next prompt")
        try:
            tmp.unlink(missing_ok=True)
        except OSError as e2:
            warns.append(f"could not remove the temp {tmp}: {type(e2).__name__}: {e2}")
    return False, warns


def _curator_line(root: Path, out: dict, *, limit: int,
                  max_bytes: "int | None") -> "tuple[str, list[str]]":
    """(the curator status line, the paths it names): the queued paths relative to the project,
    sorted, at most `limit`, fitted to the `curator_status` byte budget WHOLE paths only, in
    order (task 25.1 R0b: it printed 1,885 B with 30 queued paths, every prompt, inside the scan
    command); `("", [])` for an empty spool. One byte is held back for the newline a printer
    adds: the cap is on what is PRINTED."""
    from refmatrix import hook_budget as _hb

    def _rel(p: str) -> str:
        try:
            return str(Path(p).resolve().relative_to(Path(root).parent))
        except ValueError:
            return p
    rels = sorted({_rel(e["path"]) for e in out.get("entries") or [] if e.get("path")})
    if not rels:
        return "", []
    try:
        cap = _hb.resolve("curator_status", max_bytes)
    except ValueError as e:
        raise VerbArgsError(str(e)) from e
    overflow = max(0, len(rels) - limit)
    left = (out.get("spool") or {}).get("remaining_files") or 0
    spool = f" ({left} more spool file(s) not read yet)" if left else ""
    paths = [("" if i == 0 else ", ") + r for i, r in enumerate(rels[:limit])]
    paths[0] = (f"curator-queue: {len(rels)} curator-relevant file change(s) since "
                f"last drain. Spawn `gmd-curator` (ingest mode) to cross-link, "
                f"surface drift, and crystallize. Paths: ") + paths[0]
    tail = (f", +{overflow} more" if overflow else "") + spool
    blocks = paths + ([tail] if tail else [])

    def _trailer(dropped: int) -> str:
        not_shown = dropped - (1 if tail else 0) + overflow
        return (f"+{not_shown} more path(s) not shown within {cap} B{spool}; "
                f"`rmx curator status --json` lists all")
    f = _hb.fit_blocks(blocks, max(1, cap - 1), trailer=_trailer)
    return f.text, rels[:min(f.kept, len(paths))]


# ---- task 3.7 batch B: graph-read and canon ------------------------------------------

ACTION_DEFAULTS.update({
    ("rmx_graph", "neighbors"): {"limit": 50},
    ("rmx_graph", "co_occur"): {"limit": 20, "linkage": "mentions"},
    ("rmx_graph", "top"): {"linkage": "mentions", "k": 10},
    ("rmx_graph", "recall"): {"k": 10},
    ("rmx_graph", "dense"): {"k": 10},
    ("rmx_graph", "timeline"): {"k": 40},
})


def _int_ids(values: "list[str] | list[int] | None", *, what: str) -> "list[int] | None":
    """`-s` values arrive as strings from the CLI and MCP; each must be an entity id."""
    if not values:
        return None
    out = []
    for v in values:
        try:
            out.append(int(v))
        except (TypeError, ValueError) as e:
            raise VerbArgsError(f"{what} values must be integer entity ids; got {v!r}") from e
    return out


def _as_list(v: "str | list[str] | None") -> "list[str] | None":
    if v is None:
        return None
    return [v] if isinstance(v, str) else list(v)


def session_memories(root: Path, *, partition: str, timeout: float,
                     query: "str | None" = None, limit: int = 100000) -> list[dict]:
    """Session cards (`mtype == "session"`) from the sessions partition through THE read
    routing (task 3.7 #fam-session-store / #fam-graph-read): the daemon's `memory_search`
    (with `query`) or `memory_iter` op, ONE attempt bounded by `timeout`; an ABSENT daemon
    reads in-process read-only (`snapshot_read`, C4a). Busy raises `VerbBusyError` and a
    refusal `VerbError` — never the writer slot opened read-write, which is what
    `_iter_session_memories` did whenever ping failed (the 2026-09-14 lock-crash shape)."""
    if query:
        op, payload = "memory_search", {"query": query, "limit": limit}
    else:
        op, payload = "memory_iter", {"mtype": "session", "limit": limit}
    try:
        res = _call(root, op, {**payload, "partition": partition}, timeout=timeout, retries=0)
        rows = res.get("rows", [])
    except VerbAbsentError:
        def _read(s) -> dict:
            # The SAME store calls the daemon ops make (`memory_search` / `memory_iter`),
            # so an in-process answer matches a daemon one.
            if query:
                return {"rows": list(s.search_memories(query, limit=limit))}
            return {"rows": list(s.iter_memories(mtype="session", limit=limit))}
        rows = snapshot_read(root, _read, partition=partition)["rows"]
    return [r for r in rows if r.get("mtype") == "session"]


def session_memory_get(root: Path, name: str, *, partition: str,
                       timeout: float) -> "dict | None":
    """One session card by memory name through THE read routing: the daemon's `memory_get`
    op, one bounded attempt; an ABSENT daemon reads in-process read-only (C4a). Replaces
    `_resolve_session`'s direct read-WRITE `Store(...)` open (task 3.7 #fam-session-store)."""
    try:
        return _call(root, "memory_get", {"name": name, "partition": partition},
                     timeout=timeout, retries=0).get("memory")
    except VerbAbsentError:
        return snapshot_read(root, lambda s: {"memory": s.get_memory(name)},
                             partition=partition)["memory"]


def _timeline_git_leg(project: str, concept: str, files: dict, warnings: list[str]) -> list[dict]:
    """The code-introduction commit by git pickaxe, scoped to the concept's files. A leg
    that cannot run (no git binary, not a repository, a timeout) is a `warnings` entry —
    C8: never an `except: pass`."""
    import shutil
    import subprocess
    if not shutil.which("git"):
        warnings.append("git leg skipped: no `git` on PATH")
        return []
    pathspec = list(files.values()) or ["."]
    try:
        out = subprocess.run(["git", "-C", project, "log", "--reverse", "-i", "-S", concept,
                              "--pretty=%h%x09%aI%x09%s", "--", *pathspec],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        warnings.append(f"git leg failed ({type(e).__name__}: {e})")
        return []
    if out.returncode != 0:
        why = (out.stderr or "").strip().splitlines()[:1]
        warnings.append(f"git leg skipped: git log exited {out.returncode}"
                        f"{(' — ' + why[0]) if why else ''}")
        return []
    first = next((ln for ln in out.stdout.splitlines() if ln.strip()), None)
    if not first:
        return []
    h, aiso, subj = (first.split("\t") + ["", "", ""])[:3]
    return [{"date": aiso, "type": "git", "ref": h,
             "detail": f"introduced `{concept}` — {subj[:60]}"}]


@verb("rmx_graph",
      "Read-only graph navigation beside rmx_context / rmx_query. action=neighbors (depth-N "
      "linkage walk), co_occur (concepts sharing entities), top (top-k by weight), describe "
      "(every stored fact about one entity), recall (bitmap-prefiltered dense recall, RRF "
      "with symbolic ids), dense (raw ANN), stats (catalog counts; stale=true lists stale "
      "files), timeline (when a concept was introduced / worked on).",
      timeouts={"*": 10.0, "recall": 180.0, "dense": 180.0, "timeline": 60.0})
def graph(root: Path, action: typing.Literal["neighbors", "co_occur", "top", "describe",
                                             "recall", "dense", "stats", "timeline"], *,
          concept: str | list[str] | None = None, depth: int = 1,
          linkage: str | list[str] | None = None, limit: int | None = None,
          include_noise: bool = False, strict: bool = False, ref: str | None = None,
          first: bool = False, edge_limit: int = 200, evidence_limit: int = 20,
          sibling_limit: int = 200, no_vectors: bool = False, query: str | None = None,
          k: int | None = None, kinds: list[str] | None = None,
          symbolic: list[str] | None = None, no_dense: bool = False, stale: bool = False,
          hops: int = 0, since: str | None = None, until: str | None = None,
          git: bool = True, partition: str | None = None,
          timeout: float | None = None) -> dict:
    """Task 3.7 #fam-graph-read: one dispatcher over the graph-read commands, each routed
    by #budgets (snapshot reads never touch the writer slot; daemon ops are one attempt;
    no daemon at all ⇒ in-process read-only, C4a). Defects that died with the old CLI
    bodies: `neighbors` read through `_store()` (the WRITE accessor), `search-dense` sent
    no `partition`, `recall` loaded `Embedder()` in the caller, `concept timeline`
    swallowed its legs and opened the writer slot for sessions."""
    from refmatrix import graphread
    ad = lambda p, v: action_default("rmx_graph", action, p, v)  # noqa: E731
    part = partition or project_partition(root)
    if action in ("neighbors", "co_occur", "top", "timeline") and not concept:
        raise VerbArgsError(f"graph {action} requires 'concept'")
    if action == "neighbors":
        return snapshot_read(root, lambda s: graphread.neighbors_payload(
            s, str(concept), depth=depth, linkages=_as_list(linkage),
            limit=int(ad("limit", limit)), include_noise=include_noise, strict=strict),
            partition=part)
    if action == "co_occur":
        lk = linkage if isinstance(linkage, str) else (linkage[0] if linkage else None)
        return snapshot_read(root, lambda s: graphread.co_occur_payload(
            s, str(concept), linkage=str(ad("linkage", lk)), limit=int(ad("limit", limit)),
            include_noise=include_noise), partition=part)
    if action == "top":
        lk = linkage if isinstance(linkage, str) else (linkage[0] if linkage else None)

        def _top(s) -> dict:
            try:
                return graphread.top_payload(s, str(concept), linkage=str(ad("linkage", lk)),
                                             k=int(ad("k", k)))
            except LookupError as e:
                raise VerbError(str(e)) from e
        return snapshot_read(root, _top, partition=part)
    if action == "describe":
        if not ref:
            raise VerbArgsError("graph describe requires 'ref'")
        kw = {"evidence_limit": evidence_limit, "edge_limit": edge_limit,
              "sibling_limit": sibling_limit, "include_vectors": not no_vectors}
        try:
            return _call(root, "describe", {"ref": str(ref), "first": first,
                                            "partition": part, **kw},
                         timeout=float(ad("timeout", timeout)), retries=0)
        except VerbAbsentError:
            return snapshot_read(root, lambda s: graphread.describe_payload(
                s, str(ref), first=first, **kw), partition=part)
    if action == "recall":
        return _graph_recall(root, query=query, k=int(ad("k", k)), kinds=kinds,
                             concept=_as_list(concept), symbolic=_int_ids(symbolic,
                                                                          what="symbolic"),
                             no_dense=no_dense, partition=part,
                             timeout=float(ad("timeout", timeout)))
    if action == "dense":
        if not query:
            raise VerbArgsError("graph dense requires 'query'")
        return _graph_dense(root, query=query, k=int(ad("k", k)), kinds=kinds,
                            partition=part, timeout=float(ad("timeout", timeout)))
    if action == "stats":
        if not stale:
            return snapshot_read(root, lambda s: s.stats(), partition=part)
        # The replica's tracked_files is never refreshed, so --stale is the daemon's
        # (r3 S1): the writer's, or its read snapshot's when the writer is busy past the
        # read bound, with `busy` on the reply (bug-634); one attempt; no daemon ⇒
        # in-process (C4a).
        try:
            return _call(root, "stats", {"include_stale": True, "partition": part},
                         timeout=float(ad("timeout", timeout)), retries=0)
        except VerbAbsentError:
            return snapshot_read(root, lambda s: {**s.stats(), "stale_files": s.stale_files()},
                                 partition=part)
    if action == "timeline":
        return _graph_timeline(root, str(concept), hops=hops, since=since, until=until,
                               k=int(ad("k", k)), git=git, partition=part,
                               timeout=float(ad("timeout", timeout)))
    raise VerbArgsError(f"unknown graph action {action!r}")


def _graph_recall(root: Path, *, query: "str | None", k: int, kinds: "list[str] | None",
                  concept: "list[str] | None", symbolic: "list[int] | None",
                  no_dense: bool, partition: str, timeout: float) -> dict:
    """recall through the NEW daemon op `graph_recall` (one attempt, 180 s for a cold
    model start). On `VerbAbsentError` ONLY (spec decision 2026-10-20): the SAME library
    function in-process over a read-only store, with the embedder from the ONE seam the
    daemon uses (`recall.shared_embedder`), embedded before the store opens. Busy never
    runs in-process."""
    payload = {"query": query, "k": k, "kinds": list(kinds) if kinds else None,
               "concept": concept, "symbolic": symbolic, "no_dense": no_dense,
               "partition": partition}
    try:
        return _call(root, "graph_recall", payload, timeout=timeout, retries=0)
    except VerbAbsentError:
        return _graph_recall_in_process(root, query=query, k=k, kinds=kinds,
                                        concept=concept, symbolic=symbolic,
                                        no_dense=no_dense, partition=partition)


def _graph_recall_in_process(root: Path, *, query: "str | None", k: int,
                             kinds: "list[str] | None", concept: "list[str] | None",
                             symbolic: "list[int] | None", no_dense: bool,
                             partition: str) -> dict:
    """The no-daemon branch of `_graph_recall` (C4a): embed first, then read."""
    from refmatrix import recall as recall_mod
    try:
        emb = recall_mod.prepare_graph_recall_embedder(
            lambda: recall_mod.shared_embedder(root), query, no_dense=no_dense)
    except ImportError as e:
        raise VerbError(f"dense extra not installed: {e}") from e
    return snapshot_read(root, lambda s: recall_mod.graph_recall(
        s, emb, query=query, k=k, kinds=kinds, concept=concept, symbolic=symbolic,
        no_dense=no_dense), partition=partition)


def _graph_dense(root: Path, *, query: str, k: int, kinds: "list[str] | None",
                 partition: str, timeout: float) -> dict:
    """search-dense: the daemon `ann_search` op WITH `partition` (the old CLI omitted it,
    so ids resolved against the daemon's partition under `-p`), names resolved from the
    SAME partition's snapshot. No daemon ⇒ `recall.ann_search` in-process over a
    read-only store with the shared embedder (C4a); no cross-encoder runs there, which
    a warning says when rerank is on."""
    from refmatrix import recall as recall_mod
    payload = {"query": query, "k": k, "partition": partition}
    if kinds:
        payload["kinds"] = list(kinds)
    warnings: list[str] = []
    try:
        res = _call(root, "ann_search", payload, timeout=timeout, retries=0)
        src = "daemon"
    except VerbAbsentError:
        try:
            emb = recall_mod.shared_embedder(root)
        except ImportError as e:
            raise VerbError(f"dense extra not installed: {e}") from e
        from refmatrix.reranker import rerank_enabled
        if rerank_enabled():
            warnings.append("no daemon: the cross-encoder rerank did not run "
                            "(in-process dense answers in retrieval order)")

        def _run(s) -> dict:
            out = recall_mod.ann_search(s, emb, query=query, k=k, kinds=kinds,
                                        partition=partition)
            if out.get("ok") is False:
                raise VerbError(str(out.get("error")))
            return {"res": out, "names": _entity_names(s, [h["id"] for h in out["hits"]])}
        r = snapshot_read(root, _run, partition=partition)
        return _dense_hits(r["res"], r["names"], warnings, source="in-process")
    if res.get("ok") is False:
        raise VerbError(str(res.get("error")))
    ids = [h["id"] for h in res.get("hits", [])]
    try:
        names = snapshot_read(root, lambda s: {"names": _entity_names(s, ids)},
                              partition=partition)["names"]
    except VerbBusyError as e:
        names = {}
        warnings.append(f"hit names unresolved ({e})")
    return _dense_hits(res, names, warnings, source=src)


def _entity_names(s: Any, ids: "list[int]") -> "dict[int, tuple[str, str]]":
    con = s._connect()
    out = {}
    for eid in ids:
        row = con.execute("SELECT kind, name FROM entities WHERE id = ?", [eid]).fetchone()
        if row:
            out[int(eid)] = (row[0], row[1])
    return out


def _dense_hits(res: dict, names: dict, warnings: list[str], *, source: str) -> dict:
    hits = []
    for rank, h in enumerate(res.get("hits", []), 1):
        kind, name = names.get(int(h["id"]), (None, None))
        hits.append({"rank": rank, **h, "kind": kind, "name": name})
    return {"hits": hits, "warnings": list(res.get("warnings") or []) + warnings,
            "source": source}


def _graph_timeline(root: Path, concept: str, *, hops: int, since: "str | None",
                    until: "str | None", k: int, git: bool, partition: str,
                    timeout: float) -> dict:
    """concept timeline (#fam-graph-read): the graph leg from the snapshot (an unknown
    concept is a `VerbError`); the session leg through the daemon `memory_search` /
    `memory_iter` ops on the sessions partition under ONE budget (`session_memories`);
    the git leg by subprocess. A leg that fails or is skipped is a `warnings` entry —
    the old body's two `except Exception: pass` blocks and its direct `Store(...)` open
    on the writer slot are gone."""
    import time as _time
    from refmatrix import graphread
    deadline = _time.monotonic() + timeout

    def _graph(s) -> dict:
        try:
            return graphread.timeline_graph_leg(s, concept, hops=hops)
        except LookupError as e:
            raise VerbError(str(e)) from e
    g = snapshot_read(root, _graph, partition=partition)
    warnings: list[str] = []
    git_events = _timeline_git_leg(g["project"], concept, g["files"], warnings) if git else []
    sp = graphread.sessions_partition(root)
    direct: list = []
    indirect: list = []
    try:
        direct = session_memories(root, partition=sp, query=concept, limit=max(k * 4, 100),
                                  timeout=max(0.05, deadline - _time.monotonic()))
        if g["files"]:
            indirect = session_memories(root, partition=sp,
                                        timeout=max(0.05, deadline - _time.monotonic()))
    except VerbError as e:
        warnings.append(f"session leg skipped: {e}")
    return graphread.build_timeline(concept, hops=hops, k=k, graph=g, git_events=git_events,
                                    direct_rows=direct, indirect_rows=indirect, since=since,
                                    until=until, warnings=warnings)


@verb("rmx_canon",
      "Cross-project canon view beside rmx_where. action=find (which live stores host a "
      "concept; `skipped` names stores that could not be read), siblings (concepts in other "
      "partitions sharing this concept's canon hub), link (wire this partition's concept to "
      "a canonical concept, created if missing).",
      writes={"link"}, idempotent_by={"link": "natural"},
      # task 24.3 R5 (L438 (4)): `find` is federated and served on the hub, bounded there by the
      # request's deadline (it declares no timeout of its own); `siblings` and `link` need a
      # project store and stay on its socket.
      tier="both", hub_actions={"find"}, hub_clamped={"find"},
      timeouts={"find": None, "siblings": SYNC_DEADLINE_S, "link": 60.0})
def canon(root: Path, action: typing.Literal["find", "siblings", "link"], *,
          concept: str | None = None, canon_name: str | None = None,
          canon_partition: str = "canon", partition: str | None = None,
          timeout: float | None = None) -> dict:
    """Task 3.7 #fam-canon. `find` is federated over every live store (as `rmx_where`;
    `federated_concept` reads replicas and claims no timeout); `siblings` is a snapshot
    read; `link` is ONE classified write via the partition-correct `link_canon` op (60 s,
    `write=True`), the local concept resolved from the read route first — an unknown
    concept sends nothing. No daemon ⇒ the resolve AND the write happen inside
    `local_write`'s one handle (C4a)."""
    if not concept:
        raise VerbArgsError(f"canon {action} requires 'concept'")
    if action == "find":
        from refmatrix import search as search_mod
        return search_mod.federated_concept(concept)
    part = partition or project_partition(root)

    def _local_id(s) -> int:
        e = s.get_entity("concept", concept)
        if e is None:
            raise VerbError(f"no concept '{concept}' in partition '{part}' — add it first "
                            f"(`rmx add concept {concept}`)")
        return int(e.id)
    if action == "siblings":
        return snapshot_read(root, lambda s: {"concept": concept, "partition": part,
                                              "rows": s.siblings_via_canon(_local_id(s))},
                             partition=part)
    if action == "link":
        name = canon_name or concept
        t = float(action_default("rmx_canon", action, "timeout", timeout))
        # Remedy r1 R-S1 / R-RM4: the concept travels as a NAME, resolved by the op under
        # the writer, through the one matrix write path.
        return _matrix_write(
            root, "link_canon", {"concept": concept, "canon_partition": canon_partition,
                                 "canon_concept_name": name}, partition=part, timeout=t,
            local=lambda s: {"canon_id": s.link_canon(_local_id(s), canon_partition, name)})
    raise VerbArgsError(f"unknown canon action {action!r}")


# ---- task 3.7 batch C: matrix-edit, session, refine ---------------------------------

ACTION_DEFAULTS.update({
    ("rmx_matrix", "list_entities"): {"limit": 200},
    ("rmx_matrix", "run"): {"limit": 50},
})
_MATRIX_WRITE_BUDGET_S = 60.0


def _resolve_concept_id(s: Any, ref: str) -> int:
    e = s.resolve_entity(ref)
    if e is None or e.kind != "concept":
        raise VerbError(f"no concept named {ref!r} — `rmx add concept {ref}` first")
    return int(e.id)


def _resolve_entity_id(s: Any, ref: str) -> int:
    e = s.resolve_entity(ref)
    if e is None:
        raise VerbError(f"no entity named {ref!r}")
    return int(e.id)


def _matrix_write(root: Path, op: str, payload: dict, *, partition: str, timeout: float,
                  local: "Callable[[Any], dict]") -> dict:
    """One matrix WRITE (C4/C5): an ABSENT daemon runs `local` (which resolves its own
    names) in ONE `local_write` handle (C4a); otherwise the op is one classified attempt
    and resolves any names itself, under the writer (remedy r1 R-S1)."""
    try:
        require_daemon(root, retries=0)
    except VerbAbsentError:
        return local_write(root, local, partition=partition)
    return _write_or_local(root, op, payload, timeout=timeout, partition=partition,
                           local=local)


@verb("rmx_matrix",
      "Low-level matrix edits and saved queries: add_concept / add_entity / "
      "add_linkage_type, link / unlink a (linkage, concept, entity) bit, list_entities / "
      "list_linkages / list_queries, save_query and run a saved query.",
      writes={"add_concept", "add_entity", "add_linkage_type", "link", "unlink", "save_query"},
      timeouts={"*": _MATRIX_WRITE_BUDGET_S},
      idempotent_by={"add_concept": "natural", "add_entity": "natural",
                     "add_linkage_type": "natural", "link": "natural", "unlink": "natural",
                     "save_query": "natural"})
def matrix(root: Path, action: typing.Literal[
               "add_concept", "add_entity", "add_linkage_type", "link", "unlink",
               "list_entities", "list_linkages", "list_queries", "run", "save_query"], *,
           name: str | None = None, description: str | None = None, no_protect: bool = False,
           kind: str | None = None, path: str | None = None, tldr: str | None = None,
           meta: str | None = None, directed: bool = True, concept: str | None = None,
           entity: str | None = None, linkage: str = "mentions",
           want_protected: bool | None = None, want_noise: bool | None = None,
           limit: int | None = None, is_pql: bool = False, ids_only: bool = False,
           body: str | None = None, partition: str | None = None,
           timeout: float | None = None) -> dict:
    """Task 3.7 #fam-matrix-edit. Writes go through the daemon ops (`add_concept`,
    `upsert_entity`, `add_linkage_type`, `link`, `unlink`, `save_query`) — one attempt,
    60 s, `write=True` — with the CLI's `-p` partition (the `add_concept` /
    `upsert_entity` ops ignored it until this task); no daemon ⇒ `local_write`. Reads
    (`list_*`, `run`) come from `snapshot_read`."""
    import json as _json
    part = partition or project_partition(root)
    t = float(timeout) if timeout is not None else _MATRIX_WRITE_BUDGET_S
    lim = action_default("rmx_matrix", action, "limit", limit)

    def need(**kw):
        missing = [k for k, v in kw.items() if not v]
        if missing:
            raise VerbArgsError(f"matrix {action} requires " + ", ".join(repr(m) for m in missing))
    if action == "add_concept":
        need(name=name)
        return _matrix_write(root, "add_concept", {"name": name, "description": description,
                                                    "protected": not no_protect},
                             partition=part, timeout=t, local=lambda s: {"id": s.add_concept(
                                 name, description=description, protected=not no_protect)})
    if action == "add_entity":
        need(kind=kind, name=name)
        try:
            meta_d = _json.loads(meta) if meta else None
        except ValueError as e:
            raise VerbArgsError(f"matrix add_entity: meta is not JSON ({e})") from e
        return _matrix_write(root, "upsert_entity", {
            "kind": kind, "name": name, "path": path, "tldr": tldr, "meta": meta,
            "protected": not no_protect}, partition=part, timeout=t,
            local=lambda s: {"id": s.upsert_entity(kind=kind, name=name, path=path,
                                                   tldr=tldr, meta=meta_d,
                                                   protected=not no_protect)})
    if action == "add_linkage_type":
        need(name=name)
        return _matrix_write(root, "add_linkage_type", {
            "name": name, "directed": directed, "description": description},
            partition=part, timeout=t, local=lambda s: {"id": s.add_linkage_type(
                name=name, directed=directed, description=description)})
    if action in ("link", "unlink"):
        need(concept=concept, entity=entity)
        # Remedy r1 R-S1: the verb sends NAMES and the op resolves them under the
        # writer — ids resolved on the snapshot lagged the writer, so `add concept`
        # followed at once by `link` failed "no concept named".

        def _ends(s) -> "tuple[int, int]":
            return _resolve_concept_id(s, concept), _resolve_entity_id(s, entity)
        if action == "link":
            def _local(s) -> dict:
                cid, eid = _ends(s)
                return {"created": bool(s.link(linkage, cid, eid, protect=not no_protect))}
            res = _matrix_write(root, "link", {"linkage": linkage, "concept": concept,
                                               "entity": entity, "protect": not no_protect},
                                partition=part, timeout=t, local=_local)
        else:
            def _local(s) -> dict:
                cid, eid = _ends(s)
                return {"unlinked": bool(s.unlink(linkage, cid, eid))}
            res = _matrix_write(root, "unlink", {"linkage": linkage, "concept": concept,
                                                 "entity": entity},
                                partition=part, timeout=t, local=_local)
        return {**res, "concept": concept, "entity": entity, "linkage": linkage}
    if action == "save_query":
        need(name=name, body=body)
        return _matrix_write(root, "save_query", {"name": name, "body": body},
                             partition=part, timeout=t,
                             local=lambda s: (s.save_query(name, body),
                                              {"saved": True, "name": name})[1])
    if action == "list_entities":
        def _ents(s) -> dict:
            rows: list[dict] = []
            if want_protected is None and want_noise is None:
                for e in s.iter_entities(kind):
                    if len(rows) >= int(lim):
                        break
                    rows.append({"id": e.id, "kind": e.kind, "name": e.name, "path": e.path,
                                 "tldr": e.tldr})
            else:
                for eid, nm, ekind, prot, noise in s.find_entity_ids(
                        kind=kind, protected=want_protected, noise=want_noise)[:int(lim)]:
                    rows.append({"id": eid, "kind": ekind, "name": nm,
                                 "protected": bool(prot), "noise": bool(noise)})
            return {"rows": rows}
        return snapshot_read(root, _ents, partition=part)
    if action == "list_linkages":
        return snapshot_read(root, lambda s: {"rows": [dict(lk) for lk in s.list_linkages()]},
                             partition=part)
    if action == "list_queries":
        return snapshot_read(root, lambda s: {"rows": [{"name": n, "body": b}
                                                       for n, b in s.list_saved_queries()]},
                             partition=part)
    if action == "run":
        need(name=name)

        def _run(s) -> dict:
            from refmatrix.query import QueryEngine
            q = s.get_saved_query(name)
            if q is None:
                raise VerbError(f"no saved query: {name}")
            qe = QueryEngine(s)
            result = qe.run_pql(q) if is_pql else qe.run(q)
            if isinstance(result, list):
                rows = []
                for eid, w in result[:int(lim)]:
                    e = s.get_entity_by_id(eid)
                    rows.append({"id": int(eid), "name": e.name if e else None,
                                 "weight": float(w)})
                return {"rows": rows, "shape": "weighted", "cardinality": len(result)}
            ids = list(result)
            if ids_only:
                return {"rows": [{"id": int(i)} for i in ids], "shape": "ids",
                        "cardinality": len(ids)}
            rows = []
            for eid in ids[:int(lim)]:
                e = s.get_entity_by_id(eid)
                if e:
                    rows.append({"id": e.id, "kind": e.kind, "name": e.name, "path": e.path})
            return {"rows": rows, "shape": "bitmap", "cardinality": len(ids)}
        return snapshot_read(root, _run, partition=part)
    raise VerbArgsError(f"unknown matrix action {action!r}")


def _session_row(m: dict) -> dict:
    from refmatrix import graphread
    title = graphread.session_title(m)
    meta = m.get("metadata")
    if isinstance(meta, str):
        try:
            import json as _json
            meta = _json.loads(meta)
        except ValueError:
            meta = {}
    return {"id": m.get("id"), "name": m.get("name"),
            "session_id": graphread.session_meta_get(m, "session_id"),
            "project": graphread.session_meta_get(m, "project"),
            "branch": graphread.session_meta_get(m, "branch"),
            "started": graphread.session_meta_get(m, "started"),
            "ended": graphread.session_meta_get(m, "ended"),
            "turn_count": graphread.session_meta_get(m, "turn_count"),
            "title": title, "metadata": meta if isinstance(meta, dict) else {}}


def session_passes_filters(mem: dict, *, project_filter: "str | None" = None,
                           branch: "str | None" = None, commit: "str | None" = None,
                           touched: "str | None" = None, since_iso: "str | None" = None,
                           until_iso: "str | None" = None) -> bool:
    """The session list / recall metadata filters (moved from the CLI, task 3.7)."""
    from refmatrix import graphread as g
    if project_filter and project_filter not in (g.session_meta_get(mem, "project") or ""):
        return False
    if branch and g.session_meta_get(mem, "branch") != branch:
        return False
    if commit and not any(commit in c for c in g.session_meta_list(mem, "commits")):
        return False
    if touched and not any(touched in f for f in g.session_meta_list(mem, "files_touched")):
        return False
    ended = g.session_meta_get(mem, "ended") or ""
    if since_iso and ended and ended < since_iso:
        return False
    if until_iso and ended and ended > until_iso:
        return False
    return True


@verb("rmx_session",
      "Session-history lookup over the sessions-<project> index: action=list (paginated, "
      "newest first), recall (search cards by query + metadata filters), show (one card by "
      "session id, 8-char prefix or memory name). project_filter filters by project.",
      timeouts={"*": 60.0})
def session(root: Path, action: typing.Literal["list", "recall", "show"], *,
            query: str | None = None, project_filter: str | None = None,
            branch: str | None = None, commit: str | None = None,
            touched: str | None = None, since: str | None = None, until: str | None = None,
            k: int = 20, limit: int = 50, offset: int = 0, session_id: str | None = None,
            mode: typing.Literal["card", "raw", "turns"] = "card",
            partition: str | None = None, timeout: float | None = None) -> dict:
    """Task 3.7 #fam-session. Every read goes through `session_memories` /
    `session_memory_get` (the daemon's memory_iter / memory_search / memory_get ops, one
    attempt, 60 s; busy ⇒ `VerbBusyError`, refused ⇒ `VerbError`; absent ⇒ read-only
    in-process, C4a) — `session recall`, `_iter_session_memories` and `_resolve_session`
    opened the writer slot read-WRITE whenever ping failed. `project_filter` is the CLI
    `--project` FILTER: `project` is the MCP store selector (C9, r1 S2)."""
    from refmatrix import graphread
    part = partition or graphread.sessions_partition(root)
    t = float(timeout) if timeout is not None else verb_timeout("rmx_session")
    since_iso, until_iso = graphread.since_to_iso(since), graphread.since_to_iso(until)
    filt = {"project_filter": project_filter, "branch": branch, "commit": commit,
            "touched": touched, "since_iso": since_iso, "until_iso": until_iso}

    def _ended(m) -> str:
        return graphread.session_meta_get(m, "ended") or ""
    if action == "list":
        mems = [m for m in session_memories(root, partition=part, timeout=t)
                if session_passes_filters(m, **filt)]
        mems.sort(key=_ended, reverse=True)
        page = mems[offset:] if limit <= 0 else mems[offset:offset + limit]
        return {"sessions": [_session_row(m) for m in page], "total": len(mems),
                "partition": part}
    if action == "recall":
        from refmatrix.kwic import kwic_one
        if query:
            mems = session_memories(root, partition=part, timeout=t, query=query,
                                    limit=max(k * 4, 100))
        else:
            mems = session_memories(root, partition=part, timeout=t)
        mems = [m for m in mems if session_passes_filters(m, **filt)]
        if not query:
            mems.sort(key=_ended, reverse=True)
        rows = []
        for m in mems[:k]:
            r = _session_row(m)
            r["snippet"] = (kwic_one(m.get("content") or "", query, width=160) or None
                            if query else None)
            rows.append(r)
        return {"sessions": rows, "partition": part}
    if action == "show":
        if not session_id:
            raise VerbArgsError("session show requires 'session_id'")
        names = [session_id] + ([] if session_id.startswith("session-")
                                else [f"session-{session_id[:8]}"])
        for nm in names:
            row = session_memory_get(root, nm, partition=part, timeout=t)
            if row:
                return {"session": row, "mode": mode}
        hits = [m for m in session_memories(root, partition=part, timeout=t)
                if (graphread.session_meta_get(m, "session_id") or "").startswith(session_id)
                or m.get("name", "").endswith(session_id)]
        if len(hits) > 1:
            # Like `refine show` (remedy r1 R-L): a prefix never silently picks one.
            ids = ", ".join((graphread.session_meta_get(m, "session_id") or m.get("name", ""))
                            for m in hits[:5])
            raise VerbArgsError(f"{session_id!r} matches {len(hits)} sessions: {ids}")
        if hits:
            return {"session": hits[0], "mode": mode}
        raise VerbError(f"no session matching {session_id!r} in partition {part!r}")
    raise VerbArgsError(f"unknown session action {action!r}")


def refine_pick(cand_id: str, rows: list[dict]) -> dict:
    """An id or an UNAMBIGUOUS id prefix → one candidate. A prefix matching two raises
    `VerbArgsError`: accept writes a memory, so a prefix never silently picks one."""
    exact = [c for c in rows if c.get("id") == cand_id]
    if exact:
        return exact[0]
    hits = [c for c in rows if str(c.get("id", "")).startswith(cand_id)]
    if not hits:
        raise VerbError(f"no candidate matching {cand_id!r}")
    if len(hits) > 1:
        raise VerbArgsError(f"{cand_id!r} matches {len(hits)} candidates: "
                            + ", ".join(c["id"] for c in hits[:5]))
    return hits[0]


def refine_rows(status: str) -> list[dict]:
    """The hub's refinement queue at `status`, through THE hub boundary `_hub_rpc`: a hub
    refusal or a timeout is a `VerbError` with the hub's words — `_refine_rows` turned an
    `ok:false` into `[]`, which `refine list` printed as "no pending candidates"."""
    return list(_hub_rpc("refine_list", {"status": status}).get("candidates", []))


@verb("rmx_refine",
      "Read-only views of the hub's refinement queue (promotion candidates from the bus "
      "and the gmd-curator): action=list (filter by status / scope / project_filter; "
      "limit caps the rows shown, total counts all), show (one candidate by id or unique "
      "prefix). Accepting / rejecting is the human approval gate (CLI / hub UI only).",
      tier="hub",
      timeouts={"*": SYNC_DEADLINE_S})
def refine(root: Path, action: typing.Literal["list", "show"], *,
           status: typing.Literal["pending", "accepted", "rejected", "all"] = "pending",
           scope: str | None = None, project_filter: str | None = None, limit: int = 20,
           cand_id: str | None = None) -> dict:
    """Task 3.7 #fam-refine. `root` is unused — the queue is the hub's, machine-wide."""
    if action == "list":
        rows = refine_rows(status)
        if scope:
            rows = [c for c in rows if c.get("scope") == scope]
        if project_filter:
            rows = [c for c in rows if c.get("project") == project_filter]
        shown = rows[:limit] if limit and limit > 0 else rows
        return {"candidates": shown, "total": len(rows), "shown": len(shown)}
    if action == "show":
        if not cand_id:
            raise VerbArgsError("refine show requires 'cand_id'")
        return {"candidate": refine_pick(cand_id, refine_rows("all"))}
    raise VerbArgsError(f"unknown refine action {action!r}")


# ---- the verb-schema export and its hashes (task 24.1 R1) ------------------


def _json_safe_default(value):
    """A registered default as the export carries it: itself when JSON-serializable, else its
    `repr` (R1). A `repr` that embeds an address would differ between runs; the tests list the
    non-JSON defaults, so a new one is seen."""
    try:
        json.dumps(value)
    except (TypeError, ValueError):
        return repr(value)
    return value


# task 24.4 a2 (L443): an action's default `timeout` is its DECLARED bound, read from
# `@verb(timeouts=...)` -- one source. The CLI twins' click defaults are compared with these
# (tests/test_verb_parity.py), so they must stay present in `ACTION_DEFAULTS`.
for _vname, _actions in (("rmx_focus", ("subjects", "summarize")),
                         ("rmx_graph", ("describe", "recall", "dense", "stats", "timeline")),
                         ("rmx_canon", ("link",))):
    for _action in _actions:
        ACTION_DEFAULTS.setdefault((_vname, _action), {})["timeout"] = verb_timeout(_vname, _action)
del _vname, _actions, _action


def verb_schema(registry: "dict[str, Verb] | None" = None) -> dict:
    """The export every consumer of the verb surface reads (the daemon's identity record, the
    mod's handshake, 24.4's artifact): `{"format": 1, "verbs": [{name, description, schema,
    defaults, aliases}, ...]}` sorted by `name`, JSON-safe. A pure function of `VERBS`, no I/O,
    so two calls and two interpreter runs give the same bytes. 24.2a's `@verb` fields (`surface`,
    `writes`, `tier`, `deferred`, `timeouts`, `idempotent_by`) joined each entry, and so its hash,
    when they landed; so did 24.3's `hub_actions` and `hub_clamped` (task 24.4 a3)."""
    reg = VERBS if registry is None else registry
    entries = []
    for name in sorted(reg):
        v = reg[name]
        entries.append({
            "name": name,
            "description": v.description,
            "schema": json.loads(json.dumps(v.schema)),
            "defaults": {k: _json_safe_default(d) for k, d in sorted(v.defaults.items())},
            "aliases": dict(sorted(v.aliases.items())),
            # task 24.2a d5, R11-R14: the fields the host and the mod read off the verb. A
            # declared timeout or idempotency class that changes changes THIS verb's hash only.
            "surface": v.surface,
            "writes": sorted(v.writes) if isinstance(v.writes, frozenset) else v.writes,
            "tier": v.tier,
            "deferred": v.deferred,
            "timeouts": dict(sorted((v.timeouts or {}).items())),
            "idempotent_by": dict(sorted((v.idempotent_by or {}).items())),
            # task 24.4 a3 (L443): what the HUB serves of a `tier="both"` verb. The client acts
            # on it (a hub target never gets a submit), so it is in the export and its hash.
            "hub_actions": None if v.hub_actions is None else sorted(v.hub_actions),
            "hub_clamped": sorted(v.hub_clamped),
            # bug-638: a declared lane joins the entry (and its hash) only where it is set, so
            # no other verb's hash moves
            **({"lane": v.lane} if v.lane is not None else {}),
        })
    return {"format": 1, "verbs": entries}


def _canonical_sha256(obj) -> str:
    import hashlib
    blob = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def verb_schema_hashes(registry: "dict[str, Verb] | None" = None
                       ) -> "tuple[str, dict[str, str]]":
    """`(all_hash, {verb name: hash})`: sha256 over the canonical JSON of the full export and of
    each verb's entry. The whole-set hash is the fast equality check; the per-verb hashes let a
    client register only the tools whose schema matches (plan-24 D5)."""
    export = verb_schema(registry)
    return (_canonical_sha256(export),
            {e["name"]: _canonical_sha256(e) for e in export["verbs"]})


@verb("rmx_store_identity",
      "Read this store's recorded runtime identity (`<store>/.refmatrix/identity.json`, written "
      "by every daemon start): the rmx binary and version it runs, the verb-schema hash and a "
      "hash per verb, its sockets, started_at (and stopped_at after a graceful stop). Adds "
      "`live: {up, busy, pid, heartbeat_age_s}` from the daemon's own state and `consistent` "
      "(the recorded pid is the live pid; null when no daemon is up). With no record and no "
      "daemon the store is absent (the one condition that licenses a fallback); with no record "
      "and a daemon up or booting the record's write failed, and the error says so.",
      timeouts={"*": SYNC_DEADLINE_S})
def store_identity(root: Path) -> dict:
    """task 24.1 R5 (plan-24, d6): the read side of `daemon.write_identity`. Reads the file
    (never the live store), asks `discovery.daemon_status(root, retries=0)` for the live half,
    and says in `consistent` whether the two name the same process. `heartbeat_age_s` is null
    with no live daemon or no heartbeat file."""
    from refmatrix import daemon as daemon_mod
    from refmatrix import discovery
    path = daemon_mod.identity_path(root)
    st = discovery.daemon_status(root, retries=0)
    served = bool(st["up"] or st["busy"])
    try:
        rec = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if served:
            raise VerbError(
                f"{path} is missing although a daemon is {'up' if st['up'] else 'starting'} "
                f"(pid {st['pid']}): its identity write failed or has not run yet; see "
                f"{Path(root) / daemon_mod.LOG_NAME}") from None
        raise VerbAbsentError(
            f"this store has never recorded an identity: no {path} and no daemon") from None
    except (OSError, ValueError) as e:
        raise VerbError(f"{path} cannot be read as the identity record: {e}") from None
    if not isinstance(rec, dict):
        raise VerbError(f"{path} is not an identity record (a JSON object)")
    age = daemon_mod.heartbeat_age(root) if served else float("inf")
    live = {
        "up": bool(st["up"]),
        "busy": bool(st["busy"]),
        "pid": st["pid"] if served else None,
        "heartbeat_age_s": None if age == float("inf") else round(age, 3),
    }
    return {**rec, "live": live,
            "consistent": (rec.get("pid") == live["pid"]) if st["up"] else None}


# ---- CLI twins (asserted by tests/test_verb_parity.py) --------------------
# verb name -> click command path. None = MCP-only, with the reason in MCP_ONLY.
CLI_MAP: dict[str, "tuple[str, ...] | None"] = {
    "rmx_context": ("context",),
    "rmx_query": ("query",),
    "rmx_memory_add": ("memory", "add"),
    "rmx_memory_recall": ("memory", "recall"),
    "rmx_ingest": ("ingest",),
    "rmx_save_state": ("save-state",),
    "rmx_focus": ("focus", "context"),
    "rmx_focus_note": ("focus", "note"),
    "rmx_change_subject": ("focus", "change-subject"),
    "rmx_projects": ("projects",),
    # task 24.3 R2 (d5): the mod's one discovery question, asked from a shell
    "rmx_discover": ("discover",),
    "rmx_where": None,
    "rmx_search": None,
    "rmx_locate": ("locate",),
    "rmx_task": ("task", "list"),
    "rmx_queues": ("hub", "queues"),
    "rmx_ingest_status": ("ingest-status",),
    "rmx_recall_state": ("recall-state",),
    "rmx_memory": ("memory", "get"),
    "rmx_bus_pub": ("bus", "pub"),
    "rmx_bus_wait": ("bus", "wait"),
    "rmx_bus_history": ("bus", "history"),
    "rmx_bus_channels": ("bus", "channels"),
    "rmx_bus_read": ("bus", "read"),
    "rmx_bus_mark_read": ("bus", "mark-read"),
    "rmx_bus_delete": ("bus", "delete"),
    "rmx_bus_archive": ("bus", "archive"),
    "rmx_bus_unarchive": ("bus", "unarchive"),
    "rmx_bus_purge": ("bus", "purge"),
    "rmx_bus_stats": ("bus", "stats"),
    # task 3.7 batch A: each dispatcher's twin; its other actions are CLI_ACTIONS
    "rmx_curate": ("protect",),
    "rmx_taxonomy": ("taxonomy", "list"),
    "rmx_curator": ("curator", "status"),
    "rmx_graph": ("neighbors",),
    "rmx_canon": ("canon", "find"),
    "rmx_matrix": ("add", "concept"),
    "rmx_session": ("session", "list"),
    "rmx_refine": ("refine", "list"),
    # task 26.6 R-D (19.4 R1's op half): `memory compile` left LEGACY_UNPAIRED.
    "rmx_memory_compile": ("memory", "compile"),
    # task 26.5: the one mover of a memory dir's files (the save-state command's route).
    "rmx_memory_organise": ("memory", "organise"),
    # bug-216 R14: the `denotes` derive (the op `denotes_link`).
    "rmx_derive_denotes": ("derive", "denotes"),
    "rmx_rules_check": ("rules", "check"),
    # task 35.4 D2: the section verb's default action; its other actions are CLI_ACTIONS twins.
    "rmx_section": ("section", "read"),
    # task 24.1 R5 (plan-24): the store's runtime identity.
    "rmx_store_identity": ("daemon", "identity"),
    # task 24.2a R10 (plan-24): the hook paths the mod takes over are twins of their engine verbs.
    # `focus hook` keeps `session-start` and `compact-marker` and `rules fire` keeps
    # `SessionStart` and `SubagentStart` as CLI bodies (SessionStart is not moved); `sync` is two
    # actions behind one command (`--flush-queue`, `--enqueue-only`) and its other forms stay CLI.
    "rmx_focus_observe": ("focus", "hook"),
    "rmx_scan_prompt": ("scan-prompt",),
    "rmx_sync": ("sync",),
    "rmx_rules_fire": ("rules", "fire"),
    # task 24.2 R13: the job poll lives in the daemon's verb host (jobs are its memory).
    "rmx_job": None,
}
# How each twin is WIRED to its verb (asserted by test_verb_parity.py by
# recording the call while the click command runs — ch-bsd plan-3 r1 #bs-1
# found "has a CLI command that calls it" was an existence check):
#   calls   — the click command invokes `verbs.<fn>` and renders the result
#   payload — a bespoke-routed surface (replica-first read, blocking ingest)
#             that builds its daemon payload through the verb's payload_*
#             helper, as the module docstring requires
CLI_WIRING: dict[str, str] = {
    "rmx_context": "payload",       # replica-first read; payload_context
    "rmx_query": "payload",         # replica-first read; payload_query
    "rmx_ingest": "payload",        # blocking whole-path op; payload_ingest
    **{n: "calls" for n, p in CLI_MAP.items()
       if p is not None and n not in ("rmx_context", "rmx_query", "rmx_ingest")},
}
MCP_ONLY: dict[str, str] = {
    "rmx_job": "the poll of a submitted job (task 24.2 R13): jobs live in the daemon's verb "
               "host, so it is served there only (an engine verb, not an MCP tool); `rmx verb "
               "run` reaches it over the host's socket",
    "rmx_where": "federated cross-store lookup for agents; the CLI equivalent "
                 "is `rmx locate` (paths) + per-store `rmx context`",
    "rmx_search": "federated DSL over every live store; the CLI `query` is "
                  "single-store by design",
}


# ---- the REVERSE walk: every invocable CLI path, classified exactly once ---
# Task 3.4 (ch-bsd plan-3 r8 #s-4 / #t34-build, 2026-10-19). `CLI_MAP` proves
# every verb has a twin; nothing proved every click command is a twin or a
# DECIDED exception, so a new agent-facing command with no verb was
# indistinguishable from an accepted internal one. tests/test_verb_parity.py
# walks `cli.main` (195 invocable paths at d4bf001: 193 leaves plus the
# `invoke_without_command` groups `learn` and `queue`) and requires each path
# in EXACTLY ONE of: a `CLI_MAP` value, `CLI_ACTIONS`, `INTERNAL_CLI`,
# `HIDDEN_ALIASES`, `LEGACY_UNPAIRED`. A key that names no invocable path fails
# too — an allowlist nobody reads is the defect the walk exists to catch.

# A dispatcher verb's ACTION twins: click path -> (verb, action). The verb's
# own `CLI_MAP` twin (`memory get`, `task list`) is not repeated here. Every
# action is a member of the verb's `action` Literal, and every command here
# CALLS the verb (wiring class `calls`) — the seven memory writes were routed
# through `memory()` by task 3.4 R3 instead of being excepted.
CLI_ACTIONS: dict[tuple[str, ...], tuple[str, str]] = {
    ("memory", "list"): ("rmx_memory", "list"),
    ("memory", "search"): ("rmx_memory", "search"),
    ("memory", "promote"): ("rmx_memory", "promote"),
    ("memory", "brief"): ("rmx_memory", "brief"),
    ("memory", "forget"): ("rmx_memory", "forget"),
    ("memory", "reclassify"): ("rmx_memory", "reclassify"),
    ("memory", "retag"): ("rmx_memory", "retag"),
    ("memory", "link"): ("rmx_memory", "link"),
    ("memory", "score"): ("rmx_memory", "score"),
    ("memory", "bulk-forget"): ("rmx_memory", "bulk_forget"),
    ("memory", "dedup"): ("rmx_memory", "dedup"),
    ("task", "push"): ("rmx_task", "push"),
    ("task", "pop"): ("rmx_task", "pop"),
    ("task", "current"): ("rmx_task", "current"),
    ("task", "swap"): ("rmx_task", "swap"),
    # Task 3.7 batch A (#fam-focus incl. `export` #decisions-r2, #fam-curation,
    # #fam-taxonomy, #fam-refine-drain): these left LEGACY_UNPAIRED by gaining a verb.
    ("focus", "tail"): ("rmx_focus", "tail"),
    ("focus", "topics"): ("rmx_focus", "topics"),
    ("focus", "show"): ("rmx_focus", "show"),
    ("focus", "subject"): ("rmx_focus", "subject"),
    ("focus", "subjects"): ("rmx_focus", "subjects"),
    ("focus", "clear-subject"): ("rmx_focus", "clear_subject"),
    ("focus", "composite"): ("rmx_focus", "composite"),
    ("focus", "export"): ("rmx_focus", "export"),
    ("focus", "detour"): ("rmx_focus", "detour"),
    ("focus", "detours"): ("rmx_focus", "detours"),
    ("focus", "return"): ("rmx_focus", "return"),
    ("focus", "clear"): ("rmx_focus", "clear"),
    # task 24.6 R9: the call log's one read (C4)
    ("focus", "call-text"): ("rmx_focus", "call_text"),
    # task 24.2a R7: `focus summarize` is the verb action `summarize` (the Stop hook's promote).
    ("focus", "summarize"): ("rmx_focus", "summarize"),
    ("unprotect",): ("rmx_curate", "unprotect"),
    ("noise",): ("rmx_curate", "noise"),
    ("unnoise",): ("rmx_curate", "unnoise"),
    ("forget",): ("rmx_curate", "forget"),
    ("taxonomy", "add"): ("rmx_taxonomy", "add"),
    ("taxonomy", "remove"): ("rmx_taxonomy", "remove"),
    ("curator", "drain"): ("rmx_curator", "drain"),
    # Task 3.7 batch B (#fam-graph-read incl. `stats` #decisions-r2, #fam-canon).
    ("co-occur",): ("rmx_graph", "co_occur"),
    ("top",): ("rmx_graph", "top"),
    ("describe",): ("rmx_graph", "describe"),
    ("recall",): ("rmx_graph", "recall"),
    ("search-dense",): ("rmx_graph", "dense"),
    ("stats",): ("rmx_graph", "stats"),
    ("concept", "timeline"): ("rmx_graph", "timeline"),
    ("canon", "siblings"): ("rmx_canon", "siblings"),
    ("canon", "link"): ("rmx_canon", "link"),
    # Task 3.7 batch C (#fam-matrix-edit, #fam-session, #fam-refine).
    ("add", "entity"): ("rmx_matrix", "add_entity"),
    ("add", "linkage-type"): ("rmx_matrix", "add_linkage_type"),
    ("link",): ("rmx_matrix", "link"),
    ("unlink",): ("rmx_matrix", "unlink"),
    ("list", "entities"): ("rmx_matrix", "list_entities"),
    ("list", "linkages"): ("rmx_matrix", "list_linkages"),
    ("list", "queries"): ("rmx_matrix", "list_queries"),
    ("run",): ("rmx_matrix", "run"),
    ("save-query",): ("rmx_matrix", "save_query"),
    ("session", "recall"): ("rmx_session", "recall"),
    ("session", "show"): ("rmx_session", "show"),
    ("refine", "show"): ("rmx_refine", "show"),
    # task 35.4 (Q1 = Q299 a): the section verb's write and attribute actions.
    ("section", "replace"): ("rmx_section", "replace"),
    ("section", "attr-get"): ("rmx_section", "attr_get"),
    ("section", "attr-set"): ("rmx_section", "attr_set"),
}

# CLI-only BY DECISION. On 2026-10-06 the user accepted CLI-only commands for
# internal and test-harness surfaces (workflow/deferral_registry.md row 47);
# each reason quotes those words. Task 16.1's `grep-learn` joins this map when
# the command exists — seeding it now would be a stale key.
_INTERNAL_DECISION = ('user, 2026-10-06 (deferral row 47): "I\'m okay with internal '
                      'harness/testing cli only commands"')
INTERNAL_CLI: dict[tuple[str, ...], str] = {
    ("derive", "log"): f"derive-pass history for the operator — {_INTERNAL_DECISION}",
    # Task 33.2 D3: the user's answer to the telemetry archive offer (archive or delete the
    # offered segments); no agent deletes telemetry, subagents are read-only on live stores
    ("telemetry", "retention"): (f"the user's answer to the telemetry archive offer (task 33.2 "
                                 f"D3) — {_INTERNAL_DECISION}"),
    ("derive", "diff"): f"derive-pass impact diff — {_INTERNAL_DECISION}",
    ("derive", "status"): f"derive-pass state — {_INTERNAL_DECISION}",
    ("derive", "unstamp"): f"derive-pass repair switch — {_INTERNAL_DECISION}",
    # Task 26.7 AC-B5: the memory index's operator command over files (no store read, no
    # write): the write, `--check`, `--check-reach` and the one `--allow-shrink` write a shrink
    # refusal prints as its remedy (bsd-267 B5); its logic is `memory_index.run`.
    ("memory", "index"): (f"the memory index's operator command, the remedy a shrink refusal "
                          f"prints (task 26.7) — {_INTERNAL_DECISION}"),
    # L423 (1), 2026-12-01: an operator command, not an agent verb: it pauses an injection
    # point for a comparison (POP row 7); its logic is `refmatrix.switches`.
    ("switch",): (f"the injection-point switch (scan-prompt pause L423; prompt-recall and "
                  f"curator pauses L600) — "
                  f"{_INTERNAL_DECISION}"),
    # task 24.7 d9 (q1, L500): an operator command, not an agent verb: it writes the user's
    # Claude Code settings (CLAUDE_CODE_PLUGIN_DIRS) to load the deploy tree's mod, so only the
    # operator runs it, in their own process, as `switch`; its logic is `refmatrix.modctl`.
    **{("mod", sub): (f"the operator command for the deploy tree's Claude Code mod: {what} "
                      f"(task 24.7) — {_INTERNAL_DECISION}")
       for sub, what in (("status", "which copy loads and which served each session"),
                         ("enable", "adds the deploy copy to the user settings' env"),
                         ("disable", "removes it"))},
    ("learn",): f"the grep→graph learning switch, bare form — {_INTERNAL_DECISION}",
    ("learn", "on"): f"the grep→graph learning switch — {_INTERNAL_DECISION}",
    ("learn", "off"): f"the grep→graph learning switch — {_INTERNAL_DECISION}",
    ("learn", "status"): f"the grep→graph learning switch — {_INTERNAL_DECISION}",
    # task-compaction-as-handoff R3b (L202 fold; classification ruled L204, 2026-11-24).
    **{("handoff", sub): (f"hook plumbing, invoked only by the generated hooks "
                          f"(task-compaction-as-handoff): the {what} — {_INTERNAL_DECISION}")
       for sub, what in (("gate", "PreToolUse read gate"),
                         ("pulled", "PostToolUse(Read) pull marker"),
                         ("remind", "UserPromptSubmit reminder"),
                         ("precompact", "PreCompact instruction with the checkpoint off"))},
    # task-I1.b1 #d7 (plan-32): read-only over the STM ring, beside the dispatcher's hook
    # plumbing (ADR-0007 #dispatcher); its logic is `instructions.replay`.
    ("rules", "replay"): (f"instruction-unit replay over the STM ring, read-only, run by the "
                          f"lead before a deny ships (task-I1.b1) — {_INTERNAL_DECISION}"),
    # task-I1.b2 #d8 (plan-32): the generated InstructionsLoaded entry's ledger writer, hook
    # plumbing (ADR 0007 #ledger-writers); its logic is `instructions.record_loaded`.
    ("rules", "loaded"): (f"hook plumbing, invoked only by the generated InstructionsLoaded "
                          f"entry: the instruction ledger's `loaded` row writer (task-I1.b2) "
                          f"— {_INTERNAL_DECISION}"),
    # task-I1.b3 #d1 (plan-32): `rules fire` was hook plumbing here; task 24.2a R8 moved it to
    # `CLI_MAP` (the twin of `rmx_rules_fire`: PreToolUse / PostToolUse). Its SessionStart and
    # SubagentStart events keep their CLI bodies (`instructions.failure_report`), named by the
    # path's row in `CLI_MAP`.
    # task-I1.e #d5 (plan-32): the packaged checks' logic over git state and files, called only
    # by a check unit's `run:` (`rmx rules builtin <name>`); its logic is `checks.BUILTINS`.
    ("rules", "builtin"): (f"hook plumbing, invoked only by a check unit's `run:` line: the "
                           f"packaged checks' builtins (task-I1.e) — {_INTERNAL_DECISION}"),
    # Q141 / L367 (2026-11-30): the subagent launch ledger's writer; its logic is
    # `agent_ledger.record`, its reader is recall-state.
    ("handoff", "agent"): (f"hook plumbing, invoked only by the generated PostToolUse(Agent) and "
                           f"SubagentStop entries: the subagent launch ledger's row writer "
                           f"(Q141, L367) — {_INTERNAL_DECISION}"),
    # task 1k D3 (L393, L396): the early save-state nudge; its logic is `handoff.nudge`.
    ("handoff", "nudge"): (f"hook plumbing, invoked only by the generated PostToolUse and "
                           f"UserPromptSubmit nudge entries: one line telling the lead to run "
                           f"/save-state before compaction (task 1k) — {_INTERNAL_DECISION}"),
}

# The six `_alias` copies: a HIDDEN command running the same callback as a
# visible one. The target's classification applies. "Skip hidden" is not the
# rule — task 16.1's `grep-learn` will be hidden and belongs in INTERNAL_CLI.
HIDDEN_ALIASES: dict[tuple[str, ...], tuple[str, ...]] = {
    ("add-concept",): ("add", "concept"),
    ("add-entity",): ("add", "entity"),
    ("add-linkage-type",): ("add", "linkage-type"),
    ("list-entities",): ("list", "entities"),
    ("list-linkages",): ("list", "linkages"),
    ("list-queries",): ("list", "queries"),
}

# Today's unpaired surface, each with a DECISION. Pinned in the test to the
# frozen 140-path baseline and shrink-only: a path leaves by gaining a verb
# (then it is a CLI_MAP twin) or an INTERNAL_CLI reason; a new command may not
# land here. The decision table is in
# workflow/implementation_summaries/task-3.4-internal-cli-allowlist.md.
# `verb-it` ("agent-facing; owes a verb") was removed by task 3.7 AC-G1 once its last path
# gained a verb or a re-decision; `_legacy` refuses it at import, so it cannot return.
LEGACY_CATEGORIES: dict[str, str] = {
    "operator": "daemon / hub / launchctl / replica / partition / schedule administration",
    "maintenance": "store maintenance, repair, migration, derive passes",
    "hook": "invoked by a generated Claude Code hook, not by an agent",
    "harness": "test, eval, telemetry or debug harness",
}


def _legacy(category: str, reason: str, *paths: "tuple[str, ...]") -> dict:
    """One family, one reason. Fails at import on an unknown category so a
    typo cannot ship a path the test would only catch later."""
    if category not in LEGACY_CATEGORIES:
        raise ValueError(f"unknown LEGACY_UNPAIRED category {category!r}")
    return {p: (category, reason) for p in paths}


LEGACY_UNPAIRED: dict[tuple[str, ...], tuple[str, str]] = {
    # -- hook: called by the generated Claude Code hooks (hooks.py /
    #    search_hooks.py), not by agents. `focus hook`, `focus summarize`, `scan-prompt` and
    #    `sync` left this category with task 24.2a (they are the twins of verbs the mod calls);
    #    `primer`, `grep` and `ingest-gmd` stay (not moved).
    **_legacy("hook", "invoked by a generated Claude Code hook (hooks.py / search_hooks.py)",
              ("primer",), ("grep",), ("ingest-gmd",)),
    # -- operator: process supervision and store administration.
    **_legacy("operator", "the human approval gate of the \"no silent writes\" refinement "
              "queue (accept writes a memory, reject drops it); the hub UI is the other "
              "surface for the same gate, and no template or agent calls `rmx refine` "
              "(task 3.7 #fam-refine-gate, re-decided)",
              ("refine", "accept"), ("refine", "reject")),
    **_legacy("operator", "the operator's hook installer: renders, applies and checks the "
              "generated hook config (`rmx install-hooks --check` is a pre-commit gate)",
              ("install-hooks",)),
    **_legacy("operator", "per-store daemon lifecycle",
              ("daemon", "start"), ("daemon", "stop"), ("daemon", "restart"),
              ("daemon", "status")),
    **_legacy("operator", "launchd supervision (macOS LaunchAgents)",
              ("daemon", "launchctl", "install"), ("daemon", "launchctl", "kickstart"),
              ("daemon", "launchctl", "print"), ("daemon", "launchctl", "status"),
              ("daemon", "launchctl", "uninstall"),
              ("hub", "launchctl", "install"), ("hub", "launchctl", "status"),
              ("hub", "launchctl", "uninstall"),
              ("session", "launchctl", "install"), ("session", "launchctl", "status"),
              ("session", "launchctl", "uninstall")),
    **_legacy("operator", "hub lifecycle and fleet control",
              ("hub", "start"), ("hub", "stop"), ("hub", "status"), ("hub", "pause"),
              ("hub", "resume"), ("hub", "relaunch-fleet"), ("ui",), ("mcp",),
              ("bus", "sub")),
    **_legacy("operator", "replica slot rotation administration",
              ("replica", "audit"), ("replica", "merge"), ("replica", "path"),
              ("replica", "refresh"), ("replica", "status")),
    **_legacy("operator", "partition layout administration (ADR-0003)",
              ("partition", "add"), ("partition", "audit"), ("partition", "drop"),
              ("partition", "list"), ("partition", "merge"), ("partition", "rename")),
    **_legacy("operator", "scheduled per-project jobs",
              ("schedule", "add"), ("schedule", "list"), ("schedule", "remove")),
    **_legacy("operator", "install, identity and store setup",
              ("init",), ("upgrade",), ("version",), ("info",), ("watch",)),
    # -- maintenance: derive passes, repair, migration, compaction.
    **_legacy("maintenance", "derive / ingest pass over the store",
              ("reingest",), ("rebuild",), ("embed",), ("pagerank",),
              ("graphify-warm",), ("tldr-warm",), ("session", "ingest"),
              ("pairs", "compile"), ("focus", "rebuild"),
              ("focus", "promote-edges"), ("coref", "link")),
    **_legacy("maintenance", "a by-hand run of the memory bridge (an alias of `ingest-gmd "
              "--as-memory <dir>`, kept for the guardrail compiler's callers); the automatic "
              "bridge runs as `ingest-gmd` and in-process from save-state",
              ("memory", "sync-disk")),
    **_legacy("maintenance", "curator queue lint, driven by the scheduler (scheduler.py "
              "op `curator-scan`), not by an agent",
              ("curator", "scan")),
    **_legacy("maintenance", "store repair, compaction and cleanup",
              ("checkpoint",), ("compact",), ("compact-log",), ("repair-index",),
              ("vacuum",), ("prune-noise",), ("untrack",), ("merge-verb-aliases",),
              ("audit-same-as",), ("queue",), ("queue", "clear")),
    **_legacy("maintenance", "catalog export and import",
              ("export",), ("import",), ("dump-log",)),
    # -- harness: telemetry, logs, eval conditions and debugging.
    **_legacy("harness", "telemetry, log and debug inspection",
              ("telemetry",), ("cli-log",), ("log",), ("cctree",),
              ("fingerprint",), ("tools-primer",), ("focus", "size")),
    **_legacy("harness", "a debug view of the coref inventory `pairs compile` (maintenance) "
              "builds; no template, primer or hook teaches it and 0 of 12 cli.logs call it "
              "(task 3.7 #fam-graph-read-pairs, re-decided)",
              ("pairs", "show")),
    **_legacy("harness", "counter aggregation over every session card (turns, prompts, top "
              "branches / models / files) — an analytics view with no agent evidence; it "
              "reads through the rmx_session list action (task 3.7 #fam-session-stats, "
              "re-decided)",
              ("session", "stats")),
    **_legacy("harness", "a manual STM event append for tests and debugging; no generated "
              "hook runs it (every focus hook runs `focus hook --event …`)",
              ("focus", "record")),
}


# ---- task 24.2 R11: the transport twin ----------------------------------------------------------
# `rmx verb run <name>` runs ANY verb through the host's request handler (over `rmxd-http.sock`
# when the daemon answers, else in process). It is no verb's twin, so the reverse walk lists it
# here: the parity walk's one TRANSPORT_CLI entry.
TRANSPORT_CLI: dict[tuple[str, ...], str] = {
    ("verb", "run"): "the generic transport twin of every store-tier verb (task 24.2 R11, d9): "
                     "the mod's absent path spawns it with the host's exact semantics",
}


# The `verbs` family members, imported LAST (ADR 0006 rule 5): each reads the core late, by
# attribute. `verbs_host` registers the verb host into the engine's slot (ADR 0008
# #host-registration), so any process that imports `refmatrix.verbs` can serve verbs.
from refmatrix import verbs_host  # noqa: E402,F401
