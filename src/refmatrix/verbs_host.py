"""The verb host: a store's verbs served over its daemon's `rmxd-http.sock` (task 24.2, ADR 0008).

A member of the `verbs` family (ADR 0008 #host-member, ADR 0006 #family): the core imports it
last, and it reads the core late, by attribute (`_verbs.<name>`). When imported it registers
itself in the engine's slot (`httpsock.register_host`), which the daemon reads when it binds
(ADR 0008 #host-registration), so the engine never imports `verbs` (bug-478).

What lives here, and nowhere else (ADR 0008 #new-modules):

- the route table, generated from `VERBS` where `tier in ("store", "both")` (d5);
- request validation: a REQUIRED `session` (d6), a foreign root refused (d7), the per-verb
  schema hash (`X-Rmx-Schema`, 409), the 25 s synchronous budget (R7), keys up to 128 chars;
- the caller context, seeded INSIDE the lane thread (`ThreadPoolExecutor.submit` does not copy
  context variables), with `in_host=True`, and the engine's in-host marker around the verb;
- the error map (R6): clients map by `error.type`, never by status;
- the job registry for submit-then-poll and `rmx_job` (R13), the key reservation (425
  `InFlight`, d10c) and the not-confirmable `pending` marker file (d10, class `None`);
- the one telemetry row per request (R9);
- the HUB's host (task 24.3): `parse(..., hub=True)`, `HubHandler` and `VerbHost.serve_hub` serve
  the hub-tier and `tier="both"` verbs on `hub-http.sock` in process, within the 25 s clamp;
- `handle_in_process`, the same request handler `rmx verb run` runs when no daemon answers
  (R11, d9).

The five lanes (d3) are `httpsock.Lane`s sized by `RMX_VERB_READ_WORKERS` (4),
`RMX_VERB_WRITE_WORKERS` (4), `RMX_VERB_JOB_READ_WORKERS` (2), `RMX_VERB_JOB_WRITE_WORKERS` (2)
and `RMX_VERB_WAIT_WORKERS` (16) (L422 (1)). A verb thread only ever waits on op futures, and
the wait lane only on job futures: the wait graph has no cycle (ADR 0008 #acyclic)."""
from __future__ import annotations

import inspect
import json
import logging
import os
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from refmatrix import httpsock
from refmatrix import verbs as _verbs

_log = logging.getLogger(__name__)

# R7: the sync deadline is `verbs.SYNC_DEADLINE_S` (task 24.4 B4: one number, read late; the mod's
# route client and `modgen` read the same one)
HUB_WORKERS_KNOB = "RMX_HUB_VERB_WORKERS"    # 24.3 R7: the hub's one verb pool, default 8
HUB_WORKERS_DEFAULT = 8
# task-6d D3 (ADR 0008 #lanes-five, amended): the hub's long-poll lane. `rmx_bus_wait` blocks up
# to 20 s on the bus doorbell; on `hub-verb` a dozen sessions' polls would hold all 8 workers and
# starve every other hub verb. Its own lane, refusing at once (503 VerbBusyError) when full.
HUB_WAIT_KNOB = "RMX_HUB_WAIT_WORKERS"
HUB_WAIT_DEFAULT = 16
HUB_WAIT_VERBS = frozenset({"rmx_bus_wait"})
SUBMIT_DEADLINE_S = 600.0       # R13
JOB_POLL_MAX_S = 20.0           # R13: rmx_job's wait_s ceiling
JOB_KEEP_S = 600.0              # R13: a job is kept 10 minutes after it ends
KEY_MAX_CHARS = 128             # R8
RETRY_AFTER_S = "2"             # R6: 425 InFlight
PENDING_NAME = "idempotency-pending.jsonl"
PENDING_KEEP_S = 7 * 86400.0    # R8: markers are kept 7 days, as the key rows

LANE_KNOBS = (
    ("read", "RMX_VERB_READ_WORKERS", 4, False),
    ("write", "RMX_VERB_WRITE_WORKERS", 4, False),
    ("job_read", "RMX_VERB_JOB_READ_WORKERS", 2, False),
    ("job_write", "RMX_VERB_JOB_WRITE_WORKERS", 2, False),
    ("wait", "RMX_VERB_WAIT_WORKERS", 16, True),
)

# R9: the Claude Code hook events a row keeps as given; any other value is `other`, with the
# raw value beside it in `hook_event_raw`.
HOOK_EVENTS = frozenset({
    "SessionStart", "SessionEnd", "UserPromptSubmit", "PreToolUse", "PostToolUse",
    "PostToolUseFailure", "PermissionRequest", "Notification", "Stop", "SubagentStart",
    "SubagentStop", "PreCompact", "PostCompact", "InstructionsLoaded",
})


# ==================================================================================== errors ===

class UnknownJob(_verbs.VerbError):
    """`rmx_job` for an id this daemon does not hold: unknown, expired, or from before a restart
    (R13). Never a silent empty answer: a keyed write is re-submitted with its key, a read is
    reported lost."""


def _error(status: int, etype: str, message: str, *, headers: "dict | None" = None,
           subject: "str | None" = None) -> httpsock.Response:
    err: dict = {"type": etype, "message": message}
    if subject is not None:
        err["subject"] = subject
    return httpsock.Response(status, {"ok": False, "error": err}, dict(headers or {}))


def map_exception(exc: BaseException) -> "tuple[int, str]":
    """R6's table, by class: `(status, error.type)`. The order is most specific first."""
    v = _verbs
    if isinstance(exc, UnknownJob):
        return 410, "UnknownJob"
    if isinstance(exc, v.SessionUnresolved):
        return 400, "SessionUnresolved"
    if isinstance(exc, v.VerbArgsError):
        return 400, type(exc).__name__
    if isinstance(exc, v.VerbNotConfirmedError):
        return 503, "NotConfirmed"
    if isinstance(exc, v.VerbBusyError):
        return 503, type(exc).__name__
    if isinstance(exc, v.VerbAbsentError):
        return 424, "VerbAbsentError"
    if isinstance(exc, v.VerbError):
        return 422, type(exc).__name__
    return 500, "InternalError"


# ==================================================================================== the host ===

class VerbHost:
    """The process-wide host object the engine's slot holds."""

    def __init__(self) -> None:
        self._hashes: "tuple | None" = None
        self._lock = threading.Lock()

    def schema_hashes(self) -> tuple:
        """`(all_hash, {verb: hash})`, computed once per process on first use (after every
        registration a process makes before it serves), like `_process_identity`."""
        with self._lock:
            if self._hashes is None:
                self._hashes = _verbs.verb_schema_hashes()
            return self._hashes

    def serve(self, daemon: Any, path: Path) -> httpsock.HttpServer:
        """The HTTP server for `daemon` on `path`, its five lanes built (not bound yet)."""
        lanes = {name: httpsock.Lane(name, _knob(env, default), reject_when_full=reject)
                 for name, env, default, reject in LANE_KNOBS}
        handler = Handler(daemon, lanes)
        srv = httpsock.HttpServer(path, handler.route, lanes, daemon._log, json_default=str)
        srv.on_stop = handler.flush_wait_counts          # task 33.2 D9
        return srv

    def serve_hub(self, hub: Any, path: Path) -> httpsock.HttpServer:
        """The HTTP server for the HUB on `path` (task 24.3 R1, R7): one `hub-verb` lane, apart
        from the hub's line-JSON threads, built and not bound yet."""
        lanes = {
            "hub": httpsock.Lane("hub", _knob(HUB_WORKERS_KNOB, HUB_WORKERS_DEFAULT),
                                 thread_prefix="hub-verb"),
            # task-6d D3: the long poll's own lane (its waits are leaves: the bus doorbell and
            # `bus.db`), refusing when full rather than queueing behind 20 s waits
            "hub_wait": httpsock.Lane("hub_wait", _knob(HUB_WAIT_KNOB, HUB_WAIT_DEFAULT),
                                      reject_when_full=True, thread_prefix="hub-wait"),
        }
        handler = HubHandler(hub, lanes)
        srv = httpsock.HttpServer(path, handler.route, lanes, handler.note,
                                  json_default=str)
        srv.on_stop = handler.flush_wait_counts          # task 33.2 D9
        return srv

    def prune_markers(self, root: Path) -> int:
        return prune_pending(Path(root))


def _knob(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        n = int(raw)
    except ValueError:
        _log.warning("%s=%r is not an integer; using %d", name, raw, default)
        return default
    return max(1, n)


# ========================================================================= parsed requests ===

@dataclass
class Call:
    """One validated verb request."""
    name: str
    verb: Any
    args: dict
    session: str
    caller: dict
    deadline_s: float
    submit: bool
    key: "str | None"
    action: "str | None"
    writes: bool
    klass: Any                          # the action's `idempotent_by` class (or "natural")
    schema: "str | None" = None
    headers: dict = field(default_factory=dict)


def _action_of(v, args: dict) -> "str | None":
    a = args.get("action")
    if a is not None:
        return str(a)
    if "action" in v.defaults:
        d = v.defaults["action"]
        return None if d is None else str(d)
    return None


def _is_write(v, action: "str | None") -> bool:
    w = v.writes
    if isinstance(w, bool):
        return w
    return action is not None and action in w


def _class_of(v, action: "str | None") -> Any:
    idem = v.idempotent_by or {}
    if action is not None and action in idem:
        return idem[action]
    return idem.get("*", "natural")


def _params(v) -> "set[str]":
    return {p for p in inspect.signature(v.fn).parameters if p != "root"}


# ============================================================================== the hub's rules ===

def _hub_scope(v, args: dict) -> "httpsock.Response | None":
    """R4, L438 (3): on the hub a `tier="both"` request serves the global store only. A `scope`
    other than `global` (`project`, `both`) is refused 400 BEFORE dispatch, whether or not the
    verb has a `scope` parameter (`rmx_memory_add` has none, and `Verb.run` would drop the key
    and write global); no `scope` means global (d6), set for a verb that reads one. `brief`
    refuses a `scope` (it is recall's, bug-200), so it is not given one."""
    if v.tier != "both":
        return None
    scope = args.get("scope")
    if scope not in (None, "global"):
        return _error(400, "VerbArgsError",
                      f"scope {scope!r}: project scope is served by the store's socket "
                      f"(<its .refmatrix>/rmxd-http.sock); the hub serves the global store "
                      f"(scope=global, the default) only")
    if scope is None and "scope" in _params(v) and args.get("action") != "brief":
        args["scope"] = "global"
    return None


def _declared_timeout(v, action: "str | None", args: dict) -> "float | None":
    """The bound `v` declares for this call (R13): a truthy flag argument that names a `timeouts`
    entry (`compile` of `rmx_memory brief`: a mode, not an action) first, else the action's
    entry, else `"*"`; no entry is `None`, unbounded."""
    t = v.timeouts or {}
    for k in t:
        if k != "*" and k != action and args.get(k) is True:
            return t[k]
    if action is not None and action in t:
        return t[action]
    return t.get("*")


def _hub_cli_hint(name: str, action: "str | None") -> str:
    if name.startswith("rmx_memory"):
        verb = action or ("recall" if name.endswith("recall") else "add")
        return f"rmx memory {verb} --global"
    return f"rmx verb run {name}"


def _hub_refusal(v, name: str, action: "str | None", args: dict,
                 submit: bool) -> "httpsock.Response | None":
    """What the hub refuses of an otherwise valid request (task 24.3 R5, R9, d14, L438):

    - `mode: "submit"`: the hub has no job lane, so every submit is 422 `HubJobUnsupported`;
    - a `tier="both"` verb's action outside its `hub_actions`: 404 naming the store's socket
      (`rmx_canon` `link` and `siblings` need a project store);
    - a `tier="both"` (verb, action) whose declared timeout is over 25 s or None and that the
      verb's `hub_clamped` data does not name: 422 `HubJobUnsupported`, naming the action, the
      limit and the CLI command that runs it. The hub-served set is the verb's declaration, not
      a list here; the declared timeouts, and so the store socket's behaviour, are unchanged."""
    hint = _hub_cli_hint(name, action)
    if submit:
        return _error(422, "HubJobUnsupported",
                      f"{name}: the hub has no job lane, so mode \"submit\" is refused; send it "
                      f"synchronously (at most {_verbs.SYNC_DEADLINE_S:g}s) or run `{hint}`")
    if v.tier != "both":
        return None
    if v.hub_actions is not None and action not in v.hub_actions:
        return _error(404, "UnknownVerb",
                      f"{name} action {action!r} needs a project store: use the store's socket "
                      f"(<its .refmatrix>/rmxd-http.sock); the hub serves "
                      f"{', '.join(sorted(v.hub_actions))} only")
    declared = _declared_timeout(v, action, args)
    served = "*" in v.hub_clamped or (action is not None and action in v.hub_clamped)
    if (declared is None or declared > _verbs.SYNC_DEADLINE_S) and not served:
        what = "unbounded" if declared is None else f"declared {declared:g}s"
        return _error(422, "HubJobUnsupported",
                      f"{name} action {action!r} is {what}, over the hub's {_verbs.SYNC_DEADLINE_S:g}s "
                      f"synchronous limit (the hub has no job lane); it ran nothing. Run "
                      f"`{hint}`")
    return None


def parse(name: str, body: dict, headers: "dict[str, str]", root: Path, *,
          in_process: bool = False, hub: bool = False) -> "Call | httpsock.Response":
    """Validate one request (R5, R6, d6, d7, R7, R8). Returns the `Call` or the refusal. Shared
    by the socket and by `rmx verb run`'s in-process path (R11). `hub=True` is the hub's door
    (task 24.3): `root` is the global store, the verbs are the `hub` and `both` tiers, and
    `_hub_refusal` / `_hub_scope` apply."""
    v = _verbs.VERBS.get(name)
    if v is None or v.tier not in (("hub", "both") if hub else ("store", "both")):
        if hub and v is not None:
            return _error(404, "UnknownVerb",
                          f"{name} is a store-tier verb: use the store's socket "
                          f"(<its .refmatrix>/rmxd-http.sock); the hub's socket does not serve it")
        return _error(404, "UnknownVerb", f"no {'hub' if hub else 'store'}-tier verb {name!r} "
                                          f"on this socket")
    if not isinstance(body, dict):
        return _error(400, "VerbArgsError", "the request body must be a JSON object")
    args = body.get("args", {})
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return _error(400, "VerbArgsError", "`args` must be a JSON object")
    args = dict(args)
    session = body.get("session")
    if not isinstance(session, str) or not session.strip():
        return _error(400, "SessionRequired",
                      "`session` is a required request field (task 24.2 d6): the host never "
                      "guesses a session")
    caller = body.get("caller") or {}
    if not isinstance(caller, dict):
        return _error(400, "VerbArgsError", "`caller` must be a JSON object")
    mode = body.get("mode")
    if mode not in (None, "submit"):
        return _error(400, "VerbArgsError", f"unknown mode {mode!r} (only \"submit\")")
    submit = mode == "submit"
    ceiling = SUBMIT_DEADLINE_S if submit else _verbs.SYNC_DEADLINE_S
    raw_dl = body.get("deadline_s")
    if raw_dl is None:
        deadline_s = ceiling
    elif isinstance(raw_dl, bool) or not isinstance(raw_dl, (int, float)) or raw_dl <= 0:
        return _error(400, "VerbArgsError", "`deadline_s` must be a positive number")
    else:
        deadline_s = min(float(raw_dl), ceiling)
    key = body.get("idempotency_key")
    if key is not None:
        if not isinstance(key, str) or not key:
            return _error(400, "VerbArgsError", "`idempotency_key` must be a non-empty string")
        if len(key) > KEY_MAX_CHARS:
            return _error(400, "VerbArgsError",
                          f"`idempotency_key` is {len(key)} characters; at most {KEY_MAX_CHARS}")
    schema = headers.get("x-rmx-schema")
    if schema:
        mine = VERB_HOST.schema_hashes()[1].get(name)
        if schema != mine:
            return _error(409, "SchemaMismatch",
                          f"schema mismatch for {name}: the request carries {schema}, this "
                          f"daemon serves {mine}; nothing ran", subject=name)
    # d7: one door per store
    root = Path(root)
    named = args.pop("root", None)
    if named is not None:
        try:
            cand = Path(str(named)).expanduser()
            cand = cand if cand.name == ".refmatrix" else cand / ".refmatrix"
            same = os.path.realpath(cand) == os.path.realpath(root)
        except (OSError, ValueError):
            same = False
        if not same:
            return _error(400, "VerbArgsError",
                          f"{named} is another store: use that store's socket "
                          f"(<its .refmatrix>/rmxd-http.sock); this socket serves {root} only")
    params = _params(v)
    # a hub verb with its OWN `project` parameter (rmx_discover) keeps it; on every other verb
    # `project` is the transport's target, which must be the store this socket serves
    project = None if (hub and "project" in params) else args.pop("project", None)
    if project is not None:
        from refmatrix import discovery
        if str(project) != discovery.store_name(root):
            return _error(400, "VerbArgsError",
                          f"project {project!r} is another store: use that store's socket; "
                          f"this socket serves {discovery.store_name(root)!r} only")
    if hub:
        refusal = _hub_scope(v, args)
        if refusal is not None:
            return refusal
    if "session" in params:
        given = args.get("session")
        if given not in (None, "") and given != session:
            return _error(400, "VerbArgsError",
                          f"args.session {given!r} differs from the request's session "
                          f"{session!r}; the request's is authoritative (L422 (4))")
        args["session"] = session
    if "timeout" in params and args.get("timeout") is None:
        args["timeout"] = deadline_s
    action = _action_of(v, args)
    if hub:
        refusal = _hub_refusal(v, name, action, args, submit)
        if refusal is not None:
            return refusal
    writes = _is_write(v, action)
    klass = _class_of(v, action) if writes else "natural"
    if (key is not None and writes and isinstance(klass, str)
            and klass not in ("transaction", "natural") and klass in params):
        args.setdefault(klass, key)       # a stored field: the verb skips a duplicate record
    if submit and writes and key is None:
        return _error(400, "VerbArgsError",
                      f"a submitted write ({name}) needs an idempotency_key (task 24.2 d10c): "
                      f"after a restart only the key can settle a lost job")
    if submit and name == "rmx_job":
        return _error(400, "VerbArgsError", "rmx_job is polled, never submitted")
    return Call(name=name, verb=v, args=args, session=session, caller=caller,
                deadline_s=deadline_s, submit=submit, key=key, action=action, writes=writes,
                klass=klass, schema=schema, headers=headers)


# ================================================================================== the jobs ===

@dataclass
class Job:
    id: str
    call: Call
    deadline: float                      # monotonic
    done: threading.Event = field(default_factory=threading.Event)
    ended_at: "float | None" = None      # monotonic
    result: Any = None
    replayed: bool = False
    warnings: "list[str]" = field(default_factory=list)
    error: "dict | None" = None
    abandoned: bool = False


# ============================================================================ the pending file ===

def _pending_path(root: Path) -> Path:
    return Path(root) / PENDING_NAME


def _append_pending(root: Path, rec: dict, *, fsync: bool) -> None:
    """One JSONL record. `fsync=True` for `pending`: durable before the write runs (d10)."""
    line = (json.dumps(rec, sort_keys=True, default=str) + "\n").encode("utf-8")
    fd = os.open(_pending_path(root), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
        if fsync:
            os.fsync(fd)
    finally:
        os.close(fd)


def _read_pending(root: Path) -> "list[dict]":
    p = _pending_path(root)
    if not p.exists():
        return []
    out = []
    for n, ln in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not ln.strip():
            continue
        try:
            out.append(json.loads(ln))
        except ValueError:
            _log.warning("%s line %d is not JSON; skipped", p, n)
    return out


def prune_pending(root: Path, *, now: "float | None" = None) -> int:
    """R8: drop marker records older than 7 days (atomic rewrite). Returns how many."""
    recs = _read_pending(root)
    if not recs:
        return 0
    cut = (time.time() if now is None else now) - PENDING_KEEP_S
    keep = [r for r in recs if float(r.get("ts") or 0) >= cut]
    if len(keep) == len(recs):
        return 0
    p = _pending_path(root)
    tmp = p.with_name(f"{PENDING_NAME}.tmp.{os.getpid()}")
    tmp.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in keep), encoding="utf-8")
    os.replace(tmp, p)
    return len(recs) - len(keep)


# =============================================================================== the handler ===

class Handler:
    """The per-daemon state: lanes, jobs, reservations, the not-confirmable markers."""

    def __init__(self, daemon: Any, lanes: "dict[str, httpsock.Lane]"):
        self.daemon = daemon
        self.root = Path(daemon.root)
        self.lanes = lanes
        self._lock = threading.Lock()
        self._jobs: "dict[str, Job]" = {}
        self._reserved: "set[str]" = set()
        # class-None keys: `done` -> its recorded answer; `pending` from a PREVIOUS process ->
        # NotConfirmed forever (within retention): only a restart can leave one.
        self._none_done: "dict[str, Any]" = {}
        self._none_prior_pending: "set[str]" = set()
        self._load_pending()
        # task 33.2 D9 (bug-609): the open empty-wait count per session
        self._waits: "dict[object, dict]" = {}
        self._waits_lock = threading.Lock()

    # ---- markers --------------------------------------------------------------------------
    def _load_pending(self) -> None:
        state: "dict[str, dict]" = {}
        for r in _read_pending(self.root):
            k = r.get("key")
            if k:
                state[k] = r
        for k, r in state.items():
            if r.get("state") == "done":
                self._none_done[k] = r.get("result")
            elif r.get("state") == "pending" and r.get("pid") != os.getpid():
                self._none_prior_pending.add(k)

    # ---- routing (the selector thread: fast, no store I/O) --------------------------------
    def route(self, req: httpsock.Request) -> "httpsock.Routed | httpsock.Response":
        path = req.path.split("?", 1)[0]
        prefix = "/v1/verbs/"
        if not path.startswith(prefix) or "/" in path[len(prefix):] or len(path) == len(prefix):
            resp = _error(404, "NotFound", f"no route {path!r}: this socket serves "
                                           f"POST /v1/verbs/<name> only")
            self._row(req, None, None, resp, t_start=req.t_complete)
            return resp
        name = path[len(prefix):]
        if req.method != "POST":
            resp = _error(405, "MethodNotAllowed", f"{req.method} {path}: use POST",
                          headers={"Allow": "POST"})
            self._row(req, name, None, resp, t_start=req.t_complete)
            return resp
        try:
            body = json.loads(req.body.decode("utf-8")) if req.body else {}
        except (UnicodeDecodeError, ValueError) as exc:
            resp = _error(400, "VerbArgsError", f"the body is not JSON: {exc}")
            self._row(req, name, None, resp, t_start=req.t_complete)
            return resp
        call = self._parse(name, body, req.headers)
        if isinstance(call, httpsock.Response):
            self._row(req, name, body if isinstance(body, dict) else None, call,
                      t_start=req.t_complete)
            return call
        if call.klass is None and call.key is not None and call.writes:
            if call.key in self._none_prior_pending:
                resp = self._not_confirmed_prior(call)
                self._row(req, name, body, resp, t_start=req.t_complete)
                return resp
        if call.key is not None:
            with self._lock:
                if call.key in self._reserved:
                    resp = _error(425, "InFlight",
                                  f"a request with idempotency_key {call.key!r} is still "
                                  f"running; nothing ran", headers={"Retry-After": RETRY_AFTER_S})
                    self._row(req, name, body, resp, t_start=req.t_complete)
                    return resp
                self._reserved.add(call.key)
        if call.submit:
            return self._submit(req, call, body)
        lane = self._lane_for(call)

        def rejected() -> httpsock.Response:
            self._release(call)
            resp = _error(503, "VerbBusyError", f"the {lane} lane is full; retry shortly")
            self._row(req, name, body, resp, t_start=time.monotonic())
            return resp
        return httpsock.Routed(lane=lane, work=lambda: self._sync(req, call, body),
                               rejected=rejected)

    def _parse(self, name: str, body: dict, headers: "dict[str, str]") -> "Call | httpsock.Response":
        return parse(name, body, headers, self.root)

    def _lane_for(self, call: Call) -> str:
        if call.name == "rmx_job":
            return "wait"
        # bug-638: a verb's declared lane (`Verb.lane`) before the one its `writes` implies
        return call.verb.lane or ("write" if call.writes else "read")

    def note(self, msg: str) -> None:
        """One line in the host's own log (the daemon's `rmxd.log`; the hub's `hub.log`)."""
        self.daemon._log(msg)

    def _invalidated(self, exc: BaseException, what: str) -> None:
        """A DuckDB invalidation is the daemon's to fast-exit on; the verb ran in its process."""
        self.daemon._fast_exit_if_invalidated(exc, what)

    def _marker(self, call: Call, deadline: float) -> httpsock.InHost:
        return httpsock.InHost(
            daemon=self.daemon, deadline=deadline, verb=call.name, handler=self,
            key=call.key if call.klass == "transaction" and call.writes else None)

    def _release(self, call: Call) -> None:
        if call.key is not None:
            with self._lock:
                self._reserved.discard(call.key)

    def _not_confirmed_prior(self, call: Call) -> httpsock.Response:
        return _error(503, "NotConfirmed",
                      f"{call.name} with idempotency_key {call.key!r} was pending when the "
                      f"daemon stopped: it may have completed; it is not confirmable and is "
                      f"not run again", subject=call.key)

    # ---- the synchronous path -------------------------------------------------------------
    def _sync(self, req: httpsock.Request, call: Call, body: dict) -> httpsock.Response:
        t_start = time.monotonic()
        deadline = req.t_complete + call.deadline_s
        resp: "httpsock.Response | None" = None
        try:
            if not call.writes and t_start > deadline:
                # bug-116: a read whose caller stopped waiting is never started
                resp = _error(504, "DeadlineExceeded",
                              f"{call.name} waited {t_start - req.t_complete:.1f}s in the "
                              f"{'read'} lane, past its {call.deadline_s:g}s deadline; not run")
                return resp
            resp = self._execute(call, deadline)
            return resp
        finally:
            self._release(call)
            self._row(req, call.name, body, resp, t_start=t_start)

    def _execute(self, call: Call, deadline: float) -> httpsock.Response:
        try:
            out, replayed, warnings = self.run_in_host(call, deadline)
        except Exception as exc:  # noqa: BLE001 -- mapped by class (R6); a 500 is logged
            return self._failure(call, exc, deadline)
        body: dict = {"ok": True, "result": out, "replayed": replayed}
        if warnings:
            body["warnings"] = warnings
        return httpsock.Response(200, body)

    def _failure(self, call: Call, exc: BaseException, deadline: float) -> httpsock.Response:
        status, etype = map_for(call, exc, deadline)
        if status == 500:
            tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
            self.note(f"verb {call.name} raised (500): {exc!r}\n{tb.rstrip()}")
            self._invalidated(exc, f"verb {call.name}")
        return _error(status, etype, message_for(etype, exc))

    def run_in_host(self, call: Call, deadline: float) -> "tuple[Any, bool, list[str]]":
        """Run the verb in THIS lane thread: the caller context and the in-host marker set
        here (d6), the class-`None` marker around it (d10). Returns `(result, replayed,
        warnings)`; raises what the verb raises."""
        if call.klass is None and call.key is not None and call.writes:
            if call.key in self._none_prior_pending:
                raise _verbs.VerbNotConfirmedError(
                    f"{call.name} with idempotency_key {call.key!r} was pending when the daemon "
                    f"stopped: it may have completed; not run again")
            if call.key in self._none_done:
                return self._none_done[call.key], True, []
        marker = self._marker(call, deadline)
        c = call.caller
        none_keyed = call.klass is None and call.key is not None and call.writes
        if none_keyed:
            _append_pending(self.root, {"key": call.key, "verb": call.name, "state": "pending",
                                        "pid": os.getpid(), "ts": time.time()}, fsync=True)
        try:
            with _verbs.caller(session=call.session, invocation="mod",
                               hook_event=c.get("hook_event"), prompt_id=c.get("prompt_id"),
                               agent_id=c.get("agent_id"), in_host=True), \
                    httpsock.entering(marker):
                out = call.verb.run(self.root, call.args)
        except BaseException:
            if none_keyed:
                self._mark_none(call, "released", None)
            raise
        if none_keyed:
            self._mark_none(call, "done", out)
        warnings = list(marker.warnings)
        replayed = False
        if marker.key is not None:
            if marker.keyed_ops == 0:
                msg = (f"idempotency_key {call.key!r} was settled by no op: {call.name} made no "
                       f"keyed write on this store")
                self.note(msg)
                warnings.append(msg)
            replayed = marker.keyed_ops > 0 and marker.replayed_ops == marker.keyed_ops
        elif isinstance(out, dict) and out.get("replayed") is True:
            replayed = True             # a stored-field class: the verb skipped the duplicate
        return out, replayed, warnings

    def _mark_none(self, call: Call, state: str, out: Any) -> None:
        try:
            _append_pending(self.root, {"key": call.key, "verb": call.name, "state": state,
                                        "pid": os.getpid(), "ts": time.time(),
                                        "result": out if state == "done" else None},
                            fsync=False)
        except OSError as exc:
            self.note(f"idempotency marker {state} for {call.key!r} NOT written: {exc!r}")
        if state == "done":
            self._none_done[call.key] = out

    # ---- submit-then-poll (R13) -----------------------------------------------------------
    def _submit(self, req: httpsock.Request, call: Call, body: dict) -> httpsock.Response:
        job = Job(id=uuid.uuid4().hex, call=call, deadline=req.t_complete + call.deadline_s)
        with self._lock:
            self._prune_jobs()
            self._jobs[job.id] = job
        lane = self.lanes["job_write" if call.writes else "job_read"]

        def run_job() -> None:
            t0 = time.monotonic()
            try:
                if not call.writes and t0 > job.deadline:
                    job.error = {"type": "DeadlineExceeded",
                                 "message": f"{call.name} waited past its {call.deadline_s:g}s "
                                            f"deadline in the job lane; not run"}
                    return
                try:
                    out, replayed, warnings = self.run_in_host(call, job.deadline)
                except Exception as exc:  # noqa: BLE001 -- the job's error, read by rmx_job
                    status, etype = map_for(call, exc, job.deadline)
                    if status == 500:
                        tb = "".join(traceback.format_exception(type(exc), exc,
                                                                exc.__traceback__))
                        self.note(f"job {job.id} {call.name} raised: {exc!r}\n{tb}")
                        self._invalidated(exc, f"job {call.name}")
                    job.error = {"type": etype, "message": message_for(etype, exc)}
                else:
                    job.result, job.replayed, job.warnings = out, replayed, warnings
            finally:
                job.ended_at = time.monotonic()
                job.done.set()
                self._release(call)
                self._row(req, call.name, body,
                          httpsock.Response(200 if job.error is None else
                                            map_status(job.error["type"]), {}),
                          t_start=t0)
        try:
            lane.admit(run_job)
        except RuntimeError:
            self._release(call)
            return _error(503, "VerbBusyError", "the daemon is stopping")
        return httpsock.Response(202, {"ok": True, "job_id": job.id})

    def _prune_jobs(self) -> None:
        now = time.monotonic()
        for jid in [j.id for j in self._jobs.values()
                    if j.ended_at is not None and now - j.ended_at > JOB_KEEP_S]:
            del self._jobs[jid]

    def poll(self, job_id: str, wait_s: float) -> dict:
        """`rmx_job`'s body: `{status, result?, error?, replayed?}` (L422 (3))."""
        with self._lock:
            self._prune_jobs()
            job = self._jobs.get(str(job_id))
        if job is None:
            raise UnknownJob(f"no job {job_id!r} in this daemon: unknown, expired (jobs are "
                             f"kept {JOB_KEEP_S / 60:g} minutes after they end) or from before "
                             f"a restart; re-submit a keyed write with its key, report a read "
                             f"as lost")
        wait = min(max(0.0, float(wait_s)), JOB_POLL_MAX_S)
        m = httpsock.in_host()
        if m is not None and m.deadline is not None:
            wait = min(wait, max(0.0, m.deadline - time.monotonic() - 0.5))
        now = time.monotonic()
        job.done.wait(min(wait, max(0.0, job.deadline - now)))
        if job.done.is_set():
            if job.error is not None:
                return {"status": "error", "error": job.error}
            out = {"status": "done", "result": job.result, "replayed": job.replayed}
            if job.warnings:
                out["warnings"] = job.warnings
            return out
        if time.monotonic() >= job.deadline:
            if not job.call.writes:
                job.abandoned = True
                return {"status": "error", "error": {
                    "type": "DeadlineExceeded",
                    "message": f"read job {job.id} passed its {job.call.deadline_s:g}s "
                               f"deadline; abandoned"}}
            return {"status": "error", "error": {
                "type": "NotConfirmed",
                "message": f"write job {job.id} passed its {job.call.deadline_s:g}s deadline "
                           f"and runs on: it may still complete or may have completed; "
                           f"re-submit with the same key to learn which"}}
        return {"status": "running"}

    # ---- telemetry (R9) -------------------------------------------------------------------
    def _empty_wait(self, name: "str | None", resp: "httpsock.Response | None") -> bool:
        """An `rmx_bus_wait` answered 2xx with no delivery and not `stopping` (D9)."""
        if name not in HUB_WAIT_VERBS or resp is None or not 200 <= resp.status < 300:
            return False
        b = resp.body if isinstance(resp.body, dict) else {}
        res = b.get("result") if isinstance(b.get("result"), dict) else None
        return res is not None and not res.get("messages") and not res.get("stopping")

    def _flush_wait(self, session: object) -> None:
        """Write the session's open empty-wait count as ONE `cli.log` row (D9)."""
        from refmatrix import telemetry
        with self._waits_lock:
            w = self._waits.pop(session, None)
        if w:
            telemetry.log_wait_count(self.root, verb=w["verb"], session=w["session"],
                                     count=w["count"], first_ts=w["first_ts"],
                                     last_ts=w["last_ts"])

    def flush_wait_counts(self) -> None:
        """The host's stop: every open count is written. A session's window is checked only on
        that session's next wait, so an ended session's count stays open until here, and a hard
        kill loses every ended session's count since the host started (bug-727)."""
        with self._waits_lock:
            sessions = list(self._waits)
        for sess in sessions:
            self._flush_wait(sess)

    def _row(self, req: httpsock.Request, name: "str | None", body: "dict | None",
             resp: "httpsock.Response | None", *, t_start: float) -> None:
        from refmatrix import telemetry
        if name in HUB_WAIT_VERBS:
            # Task 33.2 D9 (bug-609; Q292 = a): an empty wait is a count, not a row. The count
            # is written when the session's next wait delivers (before that wait's row), when
            # its window has passed (checked only on the same session's next wait: an ended
            # session's count waits for the host's stop, bug-727) and at the host's stop.
            # Amends 24.2 R9's "one row per call" for this one verb.
            sess = (body or {}).get("session") if isinstance(body, dict) else None
            now_m = time.monotonic()
            with self._waits_lock:
                w = self._waits.get(sess)
                stale = w is not None and now_m - w["t0"] >= _wait_window_s()
            if stale:
                self._flush_wait(sess)
            if self._empty_wait(name, resp):
                ts = time.strftime("%Y-%m-%dT%H:%M:%S")
                with self._waits_lock:
                    w = self._waits.get(sess)
                    if w is None:
                        w = self._waits[sess] = {"verb": name, "session": sess, "count": 0,
                                                 "first_ts": ts, "t0": now_m}
                    w["count"] += 1
                    w["last_ts"] = ts
                return
            self._flush_wait(sess)
        c = (body or {}).get("caller") if isinstance(body, dict) else None
        c = c if isinstance(c, dict) else {}
        t_end = time.monotonic()
        to_ms = lambda t: int(round((req.t_arrival_epoch + (t - req.t_arrival)) * 1000))  # noqa
        telemetry.log_mod_verb(
            self.root, verb=name or "?", session=(body or {}).get("session")
            if isinstance(body, dict) else None,
            hook_event=c.get("hook_event"), prompt_id=c.get("prompt_id"),
            agent_id=c.get("agent_id"), t_start_ms=to_ms(req.t_arrival),
            t_end_ms=to_ms(t_end),
            queue_ms=max(0, int(round((t_start - req.t_complete) * 1000))),
            wall_ms=max(0, int(round((t_end - req.t_arrival) * 1000))),
            status=resp.status if resp is not None else 500,
            mod_version=req.headers.get("x-rmx-mod-version"),
            mod_provenance=req.headers.get("x-rmx-mod-provenance"),
            hook_events=HOOK_EVENTS)


# Task 33.2 D9 (Q292 = a): an open empty-wait count is written at most this long after its first
# wait (the knob is a test's; one case runs at the default).
WAIT_COUNT_WINDOW_ENV = "RMX_BUS_WAIT_COUNT_WINDOW_S"
WAIT_COUNT_WINDOW_S = 3600.0


def _wait_window_s() -> float:
    raw = os.environ.get(WAIT_COUNT_WINDOW_ENV)
    try:
        v = float(raw) if raw and raw.strip() else WAIT_COUNT_WINDOW_S
    except ValueError:
        v = WAIT_COUNT_WINDOW_S
    return v if v > 0 else WAIT_COUNT_WINDOW_S


def map_for(call: Call, exc: BaseException, deadline: float) -> "tuple[int, str]":
    """R6 for one call: a WRITE verb that met a busy daemon past its deadline is `NotConfirmed`
    (503, "may still complete"): its op was handed to the daemon and runs on, so the client must
    re-send with its key, never report a failure. Decided here, for every write verb, rather
    than by each `_call` site's `write=` flag (task 24.2 R6's "a write past its deadline")."""
    status, etype = map_exception(exc)
    if (etype == "VerbBusyError" and call.writes and time.monotonic() >= deadline):
        return 503, "NotConfirmed"
    return status, etype


def message_for(etype: str, exc: BaseException) -> str:
    """The error's words; a `NotConfirmed` always says the write may still land."""
    msg = str(exc) or type(exc).__name__
    if etype == "NotConfirmed" and "may still complete" not in msg:
        msg += " -- the write is not confirmed: it may still complete or may have completed"
    return msg


def map_status(etype: str) -> int:
    return {"UnknownJob": 410, "SessionUnresolved": 400, "VerbArgsError": 400,
            "NotConfirmed": 503, "VerbBusyError": 503, "VerbAbsentError": 424,
            "DeadlineExceeded": 504, "InternalError": 500}.get(etype, 422)


# ====================================================================================== the hub ===

class HubHandler(Handler):
    """The hub's request handler (task 24.3): `Handler` with the hub's rules. One `hub-verb` lane
    (R7) and, since task-6d D3, a `hub-wait` lane for the long poll (`HUB_WAIT_VERBS`); the
    hub's `parse` (tier, scope, the 25 s rules), the `InHub` marker so `_hub_rpc` and
    every dial the verb makes run in process / within the deadline (d7, R9), and the hub's own
    log. The "store" is the global store: `root` is `hub.global_store_root()`, where the
    telemetry rows and the class-None markers go (R8). There are no jobs: `_hub_refusal` refuses
    every submit, so `_submit` is never reached."""

    def _parse(self, name: str, body: dict, headers: "dict[str, str]") -> "Call | httpsock.Response":
        return parse(name, body, headers, self.root, hub=True)

    def _lane_for(self, call: Call) -> str:
        return "hub_wait" if call.name in HUB_WAIT_VERBS else "hub"

    def note(self, msg: str) -> None:
        from refmatrix import hub as _hub
        _hub._log(msg)

    def _invalidated(self, exc: BaseException, what: str) -> None:
        """Nothing to fast-exit: the hub opens no catalog (`_bootstrap_global_store` closes its
        one open); a store's DuckDB invalidation is that store's daemon's."""

    def _marker(self, call: Call, deadline: float) -> httpsock.InHost:
        return httpsock.InHub(
            daemon=self.daemon, deadline=deadline, verb=call.name, handler=self,
            key=call.key if call.klass == "transaction" and call.writes else None)

    def _failure(self, call: Call, exc: BaseException, deadline: float) -> httpsock.Response:
        """`Handler._failure`, with a hub write's `NotConfirmed` saying the hub's own limit: the
        wait was cut by this request's deadline (at most 25 s), not by the verb's declared bound
        (`rmx_memory` declares 120 s), so the number in the message is the one that held."""
        resp = super()._failure(call, exc, deadline)
        err = resp.body.get("error") if isinstance(resp.body, dict) else None
        if err and err.get("type") == "NotConfirmed":
            err["message"] += (f" (the hub waits at most {call.deadline_s:g}s for a global "
                               f"write; it is not retried)")
        return resp


# ======================================================================= the in-process twin ===

def handle_in_process(name: str, body: dict, root: Path) -> "tuple[int, dict]":
    """`rmx verb run`'s absent path (R11, d9): the SAME validation and error map as the host,
    the verb run in this process under `CALLER(invocation="mod", session=S)`, NOT in-host (the
    verb takes its own path: the line-JSON socket when a daemon is up, C4a when absent).
    Submit-then-poll and `rmx_job` need the daemon's memory, so they are refused here."""
    call = parse(name, body, {}, Path(root), in_process=True)
    if isinstance(call, httpsock.Response):
        return call.status, call.body
    if call.submit or call.name == "rmx_job":
        return 424, {"ok": False, "error": {
            "type": "VerbAbsentError",
            "message": "jobs live in the daemon's memory: no daemon answers for this store"}}
    c = call.caller
    try:
        with _verbs.caller(session=call.session, invocation="mod",
                           hook_event=c.get("hook_event"), prompt_id=c.get("prompt_id"),
                           agent_id=c.get("agent_id"), in_host=False):
            out = call.verb.run(Path(root), call.args)
    except Exception as exc:  # noqa: BLE001 -- the host's error map (R6)
        status, etype = map_exception(exc)
        return status, {"ok": False, "error": {"type": etype,
                                               "message": str(exc) or type(exc).__name__}}
    replayed = isinstance(out, dict) and out.get("replayed") is True
    return 200, {"ok": True, "result": json.loads(json.dumps(out, default=str)),
                 "replayed": replayed}


# ===================================================================================== rmx_job ===

@_verbs.verb("rmx_job",
             "Poll a submitted verb job (task 24.2 R13): waits up to wait_s (at most 20 s) and "
             "answers {status: running | done | error, result?, error?}. An unknown, expired or "
             "pre-restart id is UnknownJob (410), never an empty answer.",
             surface="engine", timeouts={"*": JOB_POLL_MAX_S})
def job(root: Path, job_id: str, wait_s: float = 20.0) -> dict:
    """Runs on the wait lane, inside the host that holds the job (jobs live in its memory)."""
    m = httpsock.in_host_for(root)
    if m is None or m.handler is None:
        raise _verbs.VerbAbsentError(
            "rmx_job answers only inside the daemon's verb host: jobs live in its memory")
    return m.handler.poll(job_id, wait_s)


VERB_HOST = VerbHost()
httpsock.register_host(VERB_HOST)
