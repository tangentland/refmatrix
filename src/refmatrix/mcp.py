"""Hub-as-MCP — expose refmatrix retrieval as native tools for Claude.

A dependency-free MCP server speaking JSON-RPC 2.0 over stdio (newline-delimited
messages), so an MCP client can call `where` / `context` / `memory_recall(scope=
both)` / `query` / `bus` / `queues` / `focus` directly instead of shelling out
and parsing text. This is the integration-refinement payoff: rmx becomes a
first-class tool surface.

All data access is daemon-routed (federated search hits per-project daemons; bus
/queues go through the hub; focus is file-based). This server is for MCP clients
other than Claude Code: command `rmx mcp` (the snippet is in docs/INTEGRATION.md
`#other-mcp-clients`). Claude Code reaches the same verbs through the rmx mod, whose
tools are `mcp__rmx__<verb>` (task 24.8, d1: this module stays for other clients).
"""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from refmatrix.workdir import current_dir

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "refmatrix", "version": "1"}

# Channels are on unless explicitly disabled. When on, the server advertises the
# `claude/channel` capability and bridges hub bus messages → native push
# notifications (see the channel-bridge section below).
CHANNELS_ENABLED = os.environ.get("REFMATRIX_CHANNELS", "1") not in ("0", "false", "")


# ---- root resolution ------------------------------------------------------


def _resolve_project_root(project: str) -> "Path | None":
    """Map a project NAME to its `.refmatrix` root: `discovery.root_for_project`, the one
    implementation `rmx_discover` shares (task 24.3 R2)."""
    from refmatrix import discovery
    return discovery.root_for_project(project)


def _unknown_project(project: str) -> Exception:
    """R10 #r10-words: the error for a `project` that names no registered store,
    listing the discovered store names (sorted) from the same walk the lookup used."""
    from refmatrix import discovery
    from refmatrix.verbs import VerbUnknownProjectError
    known = sorted({discovery.store_name(r) for r in discovery.discover_roots()})
    return VerbUnknownProjectError(
        f"project {project!r} names no registered refmatrix store (known: "
        f"{', '.join(known)}); pass a registered project name or root=<path>")


def _resolve_root(args: dict, verb: "str | None" = None) -> Path:
    """The store an MCP call targets (`_target_root`), refused when it is a legacy-catalog
    dir: `store.refuse_legacy_catalog` raises `LegacyCatalogError`, which the dispatcher
    replies as `isError` carrying the refusal line, and the server keeps serving other calls
    (task S1 R5, 2026-11-19, ruling L190). Checked here, before any verb runs, so nothing is
    dialled, spawned or written for a refused store."""
    from refmatrix.store import refuse_legacy_catalog
    root = _target_root(args, verb)
    refuse_legacy_catalog(root)
    return root


def _target_root(args: dict, verb: "str | None" = None) -> Path:
    """The store an MCP call targets (task 25.1 R10, bug-181, user decision 2026-11-09):

    - `root` given → that store (it wins; `project` is not consulted);
    - `project` given (truthy) → the registered store of that name, else
      `VerbUnknownProjectError` — NEVER `$REFMATRIX_ROOT` or the cwd store. Before this,
      a name that resolved nothing fell through to the server's own store, so a typo
      read (and `rmx_memory_add` wrote) another project's memory with no error;
    - neither → `discovery.store_for_cwd` of the cwd (`$REFMATRIX_ROOT`, the projects-slug rule,
      the nearest project `.refmatrix`); with none, `<cwd>/.refmatrix`, which is no store.

    Every tool resolves through here before its verb runs, so the error reaches the
    caller before anything is dialled."""
    if args.get("root"):
        r = Path(args["root"])
        return r if r.name == ".refmatrix" else r / ".refmatrix"
    if args.get("project"):
        project = str(args["project"])
        pr = _resolve_project_root(project)
        if pr is None:
            raise _unknown_project(project)
        return pr
    from refmatrix import discovery
    env = discovery.env_root()
    if env is not None:
        return env
    # The shared cwd reader (bug-212 r1, ch-bsd s-1, 2026-11-11): a vanished cwd was
    # `FileNotFoundError: [Errno 2] No such file or directory`, naming nothing; the
    # dispatcher now replies `isError` with `WorkingDirectoryGone: the working directory
    # no longer exists (...)`, and the server keeps serving.
    cur = current_dir(remedy="name `root` or `project` in the call, set REFMATRIX_ROOT, or "
                            "start `rmx mcp` from an existing project directory")
    # ONE walk with the CLI and `rmx_discover` (task 24.3 R3, d10): `$REFMATRIX_ROOT`, the
    # `~/.claude/projects/<slug>` rule, the nearest NON-global `.refmatrix`. No store is
    # `<cwd>/.refmatrix` (not a store: nothing there is initialised), never the home store.
    if verb is not None:
        # bug-594, L516/L519: a memory write from a store-less cwd is refused here, before the
        # verb runs; it used to reach `local_write(create=True)` with no daemon and make a
        # store at `<cwd>/.refmatrix`. The dispatcher replies isError with the refusal line.
        from refmatrix.verbs import refuse_storeless_verb_write
        refuse_storeless_verb_write(verb, args, cur)
    found = discovery.store_for_cwd(cur)
    return found if found is not None else cur / ".refmatrix"


# ---- tool handlers --------------------------------------------------------
#
# Every tool IS a verb (plan-3, 2026-09-14): TOOLS is generated from
# verbs.VERBS — name, description and schema come from the verb, and the
# handler is `_verb_tool(name)`, which resolves the store root from the
# transport args and runs the verb. A tool that called daemon/handoff/hub
# directly cannot exist here any more; tests/test_verb_parity.py asserts
# `set(TOOLS) == the model-surface verbs` (task 24.2a d6, R11: an engine verb such as
# `rmx_focus_observe` is the mod's own hook path, never a tool the model can call) and that every
# handler dispatches to its verb.


def _verb_tool(name: str):
    def fn(args: dict) -> dict:
        from refmatrix.verbs import VERBS, SaveStateIncompleteError, VerbArgsError, VerbError
        # Resolved BEFORE the verb runs, outside the VerbError net: an unknown `project`
        # (VerbUnknownProjectError, a VerbArgsError) is the dispatcher's isError, never a
        # verb answer against some other store (task 25.1 R10).
        root = _resolve_root(args, name)
        try:
            return VERBS[name].run(root, args)
        except VerbArgsError:
            raise          # caller bug: the dispatcher reports it as isError
        except SaveStateIncompleteError as e:
            # The handoff WAS written (bug-212 r6, ch-bsd r5 m-1, L98, 2026-11-14): the
            # isError reply carries the result -- `target`, `promoted`, `sync`, ... -- with
            # the error added, the same facts the CLI prints before its `Error:` line.
            return {**e.result, "error": str(e)}
        except VerbError as e:
            return {"error": str(e)}
    fn.__name__ = f"_t_{name[4:]}"
    fn.verb_name = name  # type: ignore[attr-defined]
    return fn


def _memory_partition(root: Path) -> str:
    """Delegates to verbs.memory_partition — ONE legacy-aware routing impl."""
    from refmatrix.verbs import memory_partition
    return memory_partition(root)


def _t_memory_add(args: dict) -> dict:
    """Daemon-routed write via the verb; in-proc fallback ONLY when the daemon
    is down (the documented bootstrap exception — a fresh store has no daemon
    yet and the first memory must still land)."""
    from refmatrix.verbs import VERBS, VerbAbsentError, VerbError, memory_partition
    root = _resolve_root(args, "rmx_memory_add")
    try:
        return VERBS["rmx_memory_add"].run(root, args)
    except VerbAbsentError:
        pass          # no daemon at all: the bootstrap fallback below
    except VerbError as e:
        return {"error": str(e)}   # busy or refused: never open the slot
    # The fallback opens through `verbs.local_write`, the checked opener (bug-212 r4, ruling
    # L72, 2026-11-13): its own `Store(root)` here wrote a catalog git tracks. A refusal comes
    # back as `{"error"}`, which the dispatcher replies as `isError`.
    from refmatrix.verbs import local_write
    part = memory_partition(root)

    def _add(s) -> dict:
        return {"id": s.add_memory(name=args["name"], content=args["content"],
                                   mtype=args.get("mtype", "observation"),
                                   tags=args.get("tags"),
                                   protected=bool(args.get("protect", False)))}
    try:
        out = local_write(root, _add, partition=part, create=True)
    except VerbError as e:
        return {"error": str(e)}
    return {"id": out["id"]}


_t_memory_add.verb_name = "rmx_memory_add"  # type: ignore[attr-defined]
_SPECIAL = {"rmx_memory_add": _t_memory_add}


def _build_tools() -> dict:
    from refmatrix.verbs import VERBS
    return {name: {"description": v.description, "schema": v.schema,
                   "fn": _SPECIAL.get(name) or _verb_tool(name)}
            for name, v in VERBS.items() if v.surface == "model"}


TOOLS: dict[str, dict] = _build_tools()

# Module-level handler names kept for callers/tests that reach a tool by
# function (`mcp._t_query(...)`); each is the generated dispatcher.
_t_where = TOOLS["rmx_where"]["fn"]
_t_search = TOOLS["rmx_search"]["fn"]
_t_context = TOOLS["rmx_context"]["fn"]
_t_query = TOOLS["rmx_query"]["fn"]
_t_memory_recall = TOOLS["rmx_memory_recall"]["fn"]
_t_bus_pub = TOOLS["rmx_bus_pub"]["fn"]
_t_bus_history = TOOLS["rmx_bus_history"]["fn"]
_t_bus_channels = TOOLS["rmx_bus_channels"]["fn"]
_t_bus_read = TOOLS["rmx_bus_read"]["fn"]
_t_bus_mark_read = TOOLS["rmx_bus_mark_read"]["fn"]
_t_bus_delete = TOOLS["rmx_bus_delete"]["fn"]
_t_bus_archive = TOOLS["rmx_bus_archive"]["fn"]
_t_bus_unarchive = TOOLS["rmx_bus_unarchive"]["fn"]
_t_bus_purge = TOOLS["rmx_bus_purge"]["fn"]
_t_bus_stats = TOOLS["rmx_bus_stats"]["fn"]
_t_queues = TOOLS["rmx_queues"]["fn"]
_t_focus = TOOLS["rmx_focus"]["fn"]
_t_projects = TOOLS["rmx_projects"]["fn"]
_t_focus_note = TOOLS["rmx_focus_note"]["fn"]
_t_change_subject = TOOLS["rmx_change_subject"]["fn"]
_t_memory = TOOLS["rmx_memory"]["fn"]
_t_locate = TOOLS["rmx_locate"]["fn"]
_t_task = TOOLS["rmx_task"]["fn"]
_t_ingest = TOOLS["rmx_ingest"]["fn"]
_t_ingest_status = TOOLS["rmx_ingest_status"]["fn"]
_t_save_state = TOOLS["rmx_save_state"]["fn"]
_t_recall_state = TOOLS["rmx_recall_state"]["fn"]

from refmatrix.verbs import _MEMORY_OPS, _memory_payload  # noqa: E402,F401  (re-exported for callers/tests)


# ---- JSON-RPC dispatch ----------------------------------------------------


def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_message(msg: dict):
    """Dispatch one JSON-RPC message. Returns a response dict, or None for
    notifications (no id)."""
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "initialize":
        caps: dict = {"tools": {}}
        if CHANNELS_ENABLED:
            caps["experimental"] = {"claude/channel": {}}
        return _result(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": caps,
            "serverInfo": SERVER_INFO,
        })
    if method in ("notifications/initialized", "initialized"):
        if CHANNELS_ENABLED:
            _ensure_channel_bridge()
        return None
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": [
            {"name": n, "description": t["description"], "inputSchema": t["schema"]}
            for n, t in TOOLS.items()
        ]})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        tool = TOOLS.get(name) if isinstance(name, str) else None
        if tool is None:
            return _error(req_id, -32602, f"unknown tool: {name}")
        try:
            out = tool["fn"](params.get("arguments") or {})
            return _result(req_id, {
                "content": [{"type": "text", "text": json.dumps(out, default=str)}],
                "isError": bool(isinstance(out, dict) and out.get("error")),
            })
        except Exception as e:
            return _result(req_id, {
                "content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}],
                "isError": True,
            })
    if req_id is not None:
        return _error(req_id, -32601, f"method not found: {method}")
    return None


# ---- channel bridge (hub bus → native push notifications) -----------------
#
# The hub already streams matching bus messages over its control socket
# (`subscribe_stream`). We tap that stream on a daemon thread and re-emit each
# message as a `notifications/claude/channel` notification, so bus traffic to
# `proj:<project>:*` / `global:*` arrives in-context with zero polling. The
# client only acts on these if it negotiated the `claude/channel` capability;
# otherwise they're harmless no-ops.

_OUT_LOCK = threading.Lock()
_CHANNEL_STOP = threading.Event()
_CHANNEL_THREAD: "threading.Thread | None" = None


def _emit(obj: dict) -> None:
    """Serialize a JSON-RPC object to stdout. Shared by the request loop and
    the channel bridge, so writes from both never interleave."""
    line = json.dumps(obj, default=str)
    with _OUT_LOCK:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()


def _channel_patterns() -> list[str]:
    """Which bus channels to forward. Default: this project + global. Override
    with REFMATRIX_CHANNEL_PATTERNS (comma-separated)."""
    env = os.environ.get("REFMATRIX_CHANNEL_PATTERNS")
    if env:
        return [p.strip() for p in env.split(",") if p.strip()]
    pats = ["global:*"]
    try:
        from refmatrix import discovery
        name = discovery.store_name(_target_root({}))
        if name:
            pats.insert(0, f"proj:{name}:*")
    except Exception:
        pass
    return pats


def _channel_notification(msg: dict) -> dict:
    """Map a bus message to a claude/channel notification. The body becomes the
    content; routing fields become meta (→ tag attributes). meta keys must be
    bare identifiers, so we only pass known-safe ones."""
    body = msg.get("body")
    content = body if isinstance(body, str) else json.dumps(body, default=str)
    meta = {}
    for k in ("channel", "from", "type", "id", "ts", "project"):
        v = msg.get(k)
        if v is not None:
            meta[k] = str(v)
    return {"jsonrpc": "2.0", "method": "notifications/claude/channel",
            "params": {"content": content, "meta": meta}}


def _channel_loop() -> None:
    from refmatrix import hub as hub_mod
    patterns = _channel_patterns()
    while not _CHANNEL_STOP.is_set():
        if not hub_mod.is_running():
            _CHANNEL_STOP.wait(5.0)
            continue
        try:
            for msg in hub_mod.subscribe_stream(patterns, history=0):
                if _CHANNEL_STOP.is_set():
                    break
                try:
                    _emit(_channel_notification(msg))
                except Exception:
                    pass
        except Exception:
            # hub restarted / socket dropped — back off, then reconnect.
            _CHANNEL_STOP.wait(3.0)


def _ensure_channel_bridge() -> None:
    """Start the bus→channel bridge once, on `initialized`."""
    global _CHANNEL_THREAD
    if _CHANNEL_THREAD is not None and _CHANNEL_THREAD.is_alive():
        return
    _CHANNEL_THREAD = threading.Thread(
        target=_channel_loop, name="rmx-mcp-channel", daemon=True)
    _CHANNEL_THREAD.start()


def serve_stdio() -> None:
    """Read newline-delimited JSON-RPC from stdin, write responses to stdout."""
    from refmatrix import verbs as _verbs
    _verbs._LONG_LIVED = True   # bug-109: resolve the session per call, never from our spawn env
    # Task 21.1 R1, before the first request: every verb this server serves, and every child
    # it spawns, logs `invocation=mcp` (the docstring at telemetry.invocation_source said the
    # server set it; it never did, so no MCP call was countable). And the spawn-time
    # `CLAUDE_CODE_SESSION_ID` is dropped from our environment: no session resolver reads it
    # (the hook's curator-line dedupe, `verbs._curator_hook_session`, does, and
    # applies only under `RMX_INVOCATION_SOURCE=hook`), and a child must not inherit an id
    # that names a dead session after /resume or /clear.
    saved = {k: os.environ.get(k) for k in ("RMX_INVOCATION_SOURCE", "CLAUDE_CODE_SESSION_ID")}
    os.environ["RMX_INVOCATION_SOURCE"] = "mcp"
    os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            resp = handle_message(msg)
            if resp is not None:
                _emit(resp)
    finally:
        # The server's environment is set for its serving lifetime; an in-process caller
        # (the test suite) gets its own back when the loop ends.
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    _CHANNEL_STOP.set()
