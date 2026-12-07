---
gmd: "0.1"
id: refmatrix/adr-0008-two-tier-verb-host
title: "ADR-0008: The two-tier verb host: each store's daemon serves that store's verbs, and nothing else, over its own HTTP unix socket, in process and on lanes of its own; the hub serves the global tier the same way; raw ops stay on line-JSON"
tags: [adr, verbs, daemon, hub, http, mod, transport, idempotency, layering, plan-24]
metadata:
  status: Accepted
  created: 2026-12-01
---

# ADR-0008: The two-tier verb host {#root}

**Status:** Accepted (the user, 2026-12-01, L424; written by ch-architect as Proposed; Q173-Q176
answered (a)) · **Date:** 2026-12-01 · **Implementation:** task 24.2 builds the per-store
tier after 24.2a merges; task 24.3 builds the hub tier on 24.2's server; 24.4 and 24.5 are its
clients

The mod cannot run Python, so the verbs move to the server. Each project store's daemon serves
that store's verbs, and nothing else, as `POST /v1/verbs/<name>` on a unix socket beside its
line-JSON socket. The hub serves the hub-tier verbs (discovery, global memory, federated
lookups) the same way on a socket of its own. A verb runs in the process that owns its store,
through the one execution path the line-JSON ops already take, never by dialling its own
socket, on bounded lanes that no op pool shares. A request names its session. A synchronous
call is bounded at 25 s, and a longer one is submitted and polled. A keyed write is applied at
most once, and its key is settled by the store that owns the effect, in the write's own
transaction. This ADR records what the 24.2 spec decided. It adds two rules the spec left open,
where the host's code lives ([[#layering]]) and where the self-dial is cut ([[#in-process]]),
and lists them for the lead ([[#open-questions]]).

rel: part-of -> [[refmatrix/adr-0000-adr-overview]]
rel: derives-from -> [[plan-24-mod-transport#decisions]]
rel: derives-from -> [[exploration-claude-code-mod-transport#http-tiers]]
rel: derives-from -> [[exploration-claude-code-mod-transport#verb-host]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: specifies -> [[task-24.2-daemon-verb-host-http]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#layering]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#split]]
rel: depends-on -> [[task-24.2a-hook-verbs-explicit-session#r14]]
rel: depends-on -> [[task-24.1-store-runtime-identity]]
rel: related-to -> [[task-24.3-hub-http-discovery#decisions]]
rel: related-to -> [[task-24.4-generated-mod-surface#r3]]
rel: related-to -> [[task-24.5-mod-core#decisions]]

## Context {#context}

- **The mod's only ways out are HTTP and a spawn.** A mod is TypeScript in the engine: no
  Node, no Python. It can call `$.http.fetch` over a unix socket or `$.process.run`, which
  brings back the spawn. The daemons speak line-JSON, so the mod needs HTTP surfaces
  ([[exploration-claude-code-mod-transport#findings]]). {#context-mod}
- **The verbs run in the caller today.** `verbs.py` runs in the CLI or `rmx mcp` process and
  reaches the daemon through `_call` → `daemon.call`. The verb layer holds the budgets, the
  partition resolution, the payload builders, C4a and the error typing. A mod calling raw ops
  would rewrite that layer in TypeScript, which is the drift `verbs.py` exists to remove
  ([[exploration-claude-code-mod-transport#verb-host]]). {#context-client-side}
- **A verb run inside the daemon as written breaks three ways**
  ([[task-24.2-daemon-verb-host-http#why]]). `_call` dials the daemon's own socket, so the op
  queues behind the request that waits for it, and four verbs on four cli workers are a
  deadlock. `snapshot_read` attaches the read snapshot a second time in the process that
  rotates it (bug-135). `local_write` opens the writer slot under the writer. {#context-self-dial}
- **The engine bounds every fetch, and the client can bound nothing.** Claude Code aborts any
  `$.http.fetch` at 30 s, and a fetch raced away by a timer is not cancelled (2.1.304,
  [[plan-24-mod-transport#probes-batch2]]; to be re-probed on 2.1.332, row 21 of
  [[plan-24-mod-transport#reprobe]]). {#context-30s}
- **The user's decisions this ADR records.** D2, two tiers; D3, verbs only, raw ops stay on
  `rmxd.sock`; D4, an absent daemon means the mod spawns the project's `rmx`, and busy never
  spawns; D9, the move is one-way, so DDL and API breaks are expected and only what a live
  caller needs is kept ([[plan-24-mod-transport#breaks]]); Q136 = b, the catalog key table
  (L361). The plan and its specs were approved with this ADR as 24.2's first step (L365). 24.2
  is on the critical path (L357). {#context-decisions}
- **The tree at `ef6eaa40`.** `daemon.py` is 7,814 lines and `verbs.py` 4,100. ADR 0006's L2
  census has been on master since `a4d40c2d`: no engine module may join the list of engine
  imports of `verbs`. 24.1's GREEN (`3348fc44`) added `from refmatrix import verbs` inside
  `daemon._verb_schema_hashes` (`daemon.py:3553`), and the census does not list `daemon`
  ([[#open-questions]] 1). {#context-tree}

## Decision {#decision}

### 1. Two tiers, split by ownership {#tiers}

| tier | socket | serves | runs in | built by |
|---|---|---|---|---|
| per store | `<root>/.refmatrix/rmxd-http.sock`, beside `rmxd.sock` | the verbs whose `tier` is `"store"` or `"both"`, for this store only | that store's daemon | 24.2 |
| hub | `~/.refmatrix/hub-http.sock` | the verbs whose `tier` is `"hub"` or `"both"`: discovery, global memory, federated lookups, the bus verbs | the hub | 24.3 |

{#tiers-table}

- **One door per store.** A store's host serves only its own root: a request naming another
  store is refused 400 `VerbArgsError`, naming that store's socket (24.2 d7). The global
  store's daemon binds no HTTP socket, because the hub fronts it (24.2 d11; 24.3 d6, d13). The
  hub never serves a project store's verbs (24.3 d6). {#one-door}
- **The verb's `tier` field is the only routing fact** (24.2a d5). Both route tables are
  generated from `VERBS`. {#tier-field}
- **Why two tiers.** A project's reads and writes keep working through a hub outage, and busy
  and absent stay per store, as `classify_transport_error` models them. The hub answers what
  no single store owns, discovery among it
  ([[exploration-claude-code-mod-transport#http-tiers]]). {#tiers-why}

rel: derives-from -> [[task-24.3-hub-http-discovery#decisions]]

### 2. Verbs only {#verbs-only}

- Each HTTP socket serves `POST /v1/verbs/<rmx_name>` and nothing else: no op route, no
  admin route, no proxy. Raw ops stay on `rmxd.sock` and `hub.sock`, in line-JSON, for the CLI,
  `rmx mcp` and the operator tools (D3; 24.3 d2, d3). {#verbs-only-routes}
- **The host is a transport.** It parses the request, seeds the caller context, runs the
  verb's function and maps the answer. It never re-implements a verb's budget, partition
  resolution or error typing, so a mod call cannot bypass them, and the existing parity gate
  covers the route list ([[exploration-claude-code-mod-transport#http-verbs-only]]).
  {#verbs-only-transport}

### 3. A verb runs where its store is, and never dials its own daemon {#in-process}

- **One execution path.** `Daemon.dispatch(op, args, deadline_s)` is the body of `_handle`
  after the request is parsed. `_handle` calls it, and so does the host. The pool choice, the
  deadline drop (bug-116), the in-flight table, the heartbeat and the fast-exit check each
  exist once (24.2 d2). {#dispatch}
- **The self-dial is cut at the socket primitive.** Every call that code running in the host
  makes to the host's own root becomes `dispatch` in process, with the reply shaped exactly as
  the socket's. That includes the status probe. The cut sits where every route passes: the
  daemon's own `call` (and the `ping` built on it), which reads an engine-level marker that the
  host sets in the lane thread. Calls to another root, such as `global_write` to the global
  store's daemon, keep the socket. The spec's d1 names four helpers in `verbs.py` instead. A
  census of the tree finds other routes from a verb to its own daemon: `_dial`, which
  `_write_or_local` calls directly (`verbs.py:716`), `verbs.py:469`, `verbs.py:878`, and engine
  helpers that verbs reach (`search.py:178`, `:330`; `handoff.py:438`, `:2870`, `:2904`;
  `bus.py:539`; `fingerprint.py:198` to `:219`). A cut at four helpers misses them; a cut at
  the primitive misses none ([[#open-questions]] 2). {#short-circuit}
- **Two helpers open store files themselves, and keep their own in-host branch.** In the host,
  `snapshot_read` goes through `dispatch`, with the same in-flight entry, deadline drop and
  fast-exit check as an op. `local_write` raises `VerbError`, because C4a belongs to the absent
  path, and in the host the daemon is present (24.2 d8). {#file-helpers}
- **The hub, one level up.** Hub-tier verbs run in the hub with a caller context that names
  the hub. `_hub_rpc` dispatches to `Hub.OPS` directly and never dials `hub.sock` (24.3 d7).
  {#hub-in-process}

### 4. Lanes of its own, and a wait graph with no cycle {#lanes}

- **Five lanes, none shared with the op pools** (`rmxd-cli`, `rmxd-bg`, `rmxd-disp`). Two
  synchronous lanes, read and write, default 4 threads each. Two job lanes for submitted
  verbs, read and write, default 2 each. One wait lane for `rmx_job` polls, default 16, which
  answers 503 at once when it is full (24.2 d3). Each size is a default with a knob; the spec
  names the knobs. The hub has two lanes and no job lane (24.3 R7, d14): `hub-verb` (default
  8) for every hub verb but one, and `hub-wait` (`RMX_HUB_WAIT_WORKERS`, default 16) for
  `rmx_bus_wait`'s long poll of at most 20 s, which answers 503 `VerbBusyError` at once when it
  is full, as the store's wait lane does, so a parked wait never holds a `hub-verb` thread
  (amended 2026-12-06, L529, [[#amend-2026-12-06]]). {#lanes-five}
- **One selector thread owns the connections.** It reads every connection non-blocking
  (stdlib `selectors`) and submits only a complete, parsed request to a lane, so an idle or
  slow client holds no lane thread (bug-041's shape). The body cap and the arrival deadline
  are enforced there. The daemon gains no dependency (24.2 d4). {#selector}
- **The wait graph is acyclic, which is why the host cannot deadlock.** The selector submits
  to a lane and never waits on one. The wait lane waits on job futures. The hub's `hub-wait`
  lane waits only on the bus doorbell and on SQLite (`bus.db`), both leaves (amended
  2026-12-06, [[#amend-2026-12-06]]). The synchronous and
  job lanes wait on op futures, through `dispatch`. The op pools wait on `_store_lock`. Nothing
  waits upward: an op never calls a verb or submits to a verb lane; a verb never waits on
  another verb's lane, since a verb that calls a verb calls it on its own thread; and no verb
  dials its own store ([[#short-circuit]]). A change that adds an upward edge breaks this
  decision. {#acyclic}
- **Separation by class.** Two observe writes per tool call cannot starve reads; a 20 s poll
  never holds a read worker; a 180 s read job never queues a write job (24.2 d3). Writes are
  never dropped. A read queued past its deadline never runs. {#lanes-why}

### 5. The session is required {#session}

`session` is a required request field; without it the answer is 400 `SessionRequired`. The
host seeds the caller context (`session`, `invocation="mod"`, `hook_event`, `prompt_id`,
`agent_id`, `in_host=True`) inside the lane thread, because `ThreadPoolExecutor.submit` does
not copy context variables (24.2 d6). With `in_host` set, the pid-pointer ladder never runs: a
verb that needs a session and has none raises `SessionUnresolved`
([[task-24.2a-hook-verbs-explicit-session#r1]], d2). This is G1 on the transport: every event
carries the session the engine gave it ([[plan-24-mod-transport#goals]]). {#session-body}

### 6. Budgets: 25 s synchronous, submit-then-poll above it {#budgets}

- **A synchronous call is bounded on the server, below the client's abort.** `deadline_s`
  defaults to 25 and is capped at 25. The host passes it as the verb's `timeout` when the
  caller left that unset, and as the deadline of every `dispatch` the verb makes. It is the one
  bound that holds, because the mod has no fetch timeout that frees anything
  ([[task-24.2-daemon-verb-host-http#r7]]; 24.4 d7). A read still queued at its deadline never
  runs (504). A write past its deadline answers 503 `NotConfirmed` and still lands. {#sync}
- **A longer call is submitted and polled.** A request with `"mode": "submit"` is validated
  and answered 202 with a job id at once. The verb runs on the job lane its write class picks,
  under the caller's deadline (at most 600 s). `rmx_job(job_id, wait_s ≤ 20)` polls on the wait
  lane. A read job past its deadline is abandoned; a write job still running is `NotConfirmed`
  and runs on. A job is kept in memory 10 minutes after it ends. An unknown id, or one from
  before a restart, is 410 `UnknownJob`, never an empty answer
  ([[task-24.2-daemon-verb-host-http#r13]]). {#submit}
- **Which actions are submitted is computed, never chosen per call.** The mod's generator
  reads each action's declared timeout (24.2a R13) and marks every action over 25 s, or
  unbounded, as submit-then-poll (24.5 d16). {#submit-computed}
- **The hub has no job lane in plan-24.** A hub-tier action declared over 25 s is refused 422
  `HubJobUnsupported` (24.3 d14). {#hub-budget}
- **The number follows the engine; the rule does not.** 25 s comes from the 30 s abort measured
  on 2.1.304. If re-probe row 21 finds another abort on 2.1.332, the constant in R7 moves. The
  rule stays: a server-side bound below the client's abort, and submit-then-poll above it.
  {#budget-number}

### 7. Idempotency: at most once, settled with the effect {#idempotency}

Clients deliver at least once: the mod's outbox replays (24.5 d10), and a job lost to a
restart is re-submitted with its key (24.4). The host applies a keyed write at most once. The
key is settled when the effect commits, by the store that owns the effect, according to the
action's declared class ([[task-24.2a-hook-verbs-explicit-session#r14]];
[[task-24.2-daemon-verb-host-http#r8]]): {#idempotency-lead}

| class | how the key is settled | what a restart can tell |
|---|---|---|
| `"transaction"` (catalog writes) | `Store.record_idempotency` writes the key row inside the same DuckDB transaction as the effect, once per op, as `<key>#<op-index>` | key present means the effect landed; key absent means a re-run is safe |
| a stored field (`tool_use_id`, `idempotency_key`) | the record carries the field, and the verb skips a duplicate | the record is the proof |
| `"natural"` | nothing: running twice leaves the state of running once | a re-run is harmless |
| `None` (not confirmable) | a durable `pending` marker is fsynced before the write | a key still pending after a restart answers `NotConfirmed`, never a re-run |

{#idempotency-classes}

- **The key is a catalog fact.** Its DDL is in `duckdb_catalog.CATALOG_DDL`. Each key write is
  also a `facts.log` event, `op: "idempotency"`, in the effect's own post-commit batch, so the
  key and its effect are in the log together or not at all. `rebuild_index_from_log` restores
  keys, `dump_catalog_to_log` emits the keys still inside retention, and a replica merge keeps
  one row per key (24.2 d10b). A key that a rebuild lost would let a replayed write land twice.
  {#key-catalog-fact}
- **A write submit needs a key, and one key runs once at a time.** A submitted write without a
  key is 400. While a keyed request runs, a second request with its key answers 425 `InFlight`
  from an in-memory reservation, and nothing runs (24.2 d10c). {#key-in-flight}
- **Retention outlives every replay.** Keys and markers are kept 7 days. The mod's outbox drops
  an entry older than 3 days (24.5 d10), so no replay arrives after its key is gone.
  {#key-retention}
- **Transports carry keys; only the owning store settles them.** A tier that forwards a write
  to another store's daemon passes the key with the op, and that daemon settles it
  ([[#open-questions]] 3). {#key-carried}
- **A key that fails to record is never silent.** It is a `rmxd.log` line and a `warnings`
  entry in the response. {#key-loud}

### 8. The error contract {#errors}

- Every answer is `{"ok": true, "result": …}` or `{"ok": false, "error": {"type", "message",
  "subject"?}}`. **Clients map an error by `error.type`, never by status.** The status table
  ([[task-24.2-daemon-verb-host-http#r6]]) is for people and generic tools. {#error-type}
- **424 is never the mod's spawn signal.** 424 `VerbAbsentError` means another daemon is absent
  (the global store's, the hub), never the store whose socket answered. The mod spawns only on
  a transport failure that its classifier calls absent (24.4 R3). A reset in mid-request is
  busy, not absent (24.2 R10). {#error-absent}
- **Schema skew is refused, never served.** An `X-Rmx-Schema` header that differs from the
  verb's hash answers 409 `SchemaMismatch` with both hashes, and the verb does not run (24.1's
  hash; D5's handshake). {#error-skew}

### 9. The socket and its lifecycle {#socket}

- **Filesystem permissions are the auth.** The socket is mode `0o600`, with no TCP port, like
  `rmxd.sock`. The browser UI's `:7777` is not a transport (24.3 d1, d2). {#socket-auth}
- **It binds after `rmxd.sock`, and fails loudly.** A stale file is unlinked only after
  `_reap_predecessor` succeeded. A path of 104 bytes or more binds nothing: one `rmxd.log` line
  names the path and its length, `identity.json` records `http_socket: null` and `http_error`,
  and the daemon keeps serving line-JSON. `RMX_DAEMON_HTTP=0` disables the socket the same
  visible way (24.2 R3, R4). {#socket-bind}
- **It stops with the daemon.** The lanes drain by `_drain_pool`'s bounded path. A fast-exit
  leaves the file and the next start replaces it (24.2 R10). {#socket-stop}
- **Every request is measured.** Each appends one `cli.log` row with `invocation: "mod"`, so
  the mod path and the shell path are measured in one table (24.2 R9). {#socket-telemetry}

### 10. Layering: where the host's code lives {#layering}

The spec places the code by file but does not say how a daemon in the engine layer runs
functions from the capability layer. ADR 0006's L2 says the engine does not import `verbs`, and
its census lets no module join the list
([[refmatrix/adr-0006-module-layout-and-layering#census-verbs]]). This ADR inverts the
dependency instead of breaching L2. The spec did not make this decision
([[#open-questions]] 1). {#layering-lead}

- **`refmatrix/httpsock.py` is an engine module and knows no verb.** It holds the selector
  loop, the request framing, the body cap and arrival deadline, the lanes and their admission,
  and the response writer. It takes its routes from a host object. 24.3 reuses it unchanged.
  {#httpsock-engine}
- **The host is a member of the `verbs` family**, `refmatrix/verbs_host.py`
  ([[refmatrix/adr-0006-module-layout-and-layering#family]]). It holds the route table built
  from `VERBS` by tier, request validation, the caller-context seeding, the error map, the job
  registry, the key reservation and the pending marker, the telemetry row, and the request
  handler that `rmx verb run` shares. It reads the core late, by attribute
  ([[refmatrix/adr-0006-module-layout-and-layering#late-core-list]]). {#host-member}
- **The host registers by import.** The `verbs` core imports its members last (ADR 0006's rule
  5). When imported, the host registers itself in one engine-side slot, which the daemon and
  the hub read when they bind. So any process that imports `refmatrix.verbs` before it serves
  has the host. The CLI entries that start the daemon and the hub import it explicitly. A hub
  started bare (`Hub(...).run()` in a test or an embedding process) imports neither, so
  `httpsock.load_host` imports `refmatrix.verbs_host` by name when the slot is empty (task 24.3
  R1). With no host registered after that, no HTTP socket is bound, and `http_error` says "no
  verb host registered": loud, never a silent absence. {#host-registration}
- **The engine never imports the `verbs` core.** `daemon.py` and `hub.py` reach the host only
  through the slot. The one engine-side import is `httpsock.load_host`'s, above: the host
  member by name (`importlib`), which then registers itself in the slot. ADR 0006's census is a
  static one and does not see it (corrected 2026-12-03, bsd-0910 S3: this bullet said the engine
  imported nothing of the family). The import in `daemon._verb_schema_hashes` that 24.1 added
  moves behind the slot: the host supplies the schema hashes. {#engine-no-verbs}
- **New code goes in new modules** ([[refmatrix/adr-0007-instruction-architecture#implementation]];
  ADR 0006's strict reading for `daemon.py`, its second open question as answered by L348).
  `daemon.py` gains `dispatch`, which is moved out of `_handle` and is not new; the bind and
  stop of the socket through `httpsock`; the in-process marker of [[#short-circuit]]; and the
  identity fields. The job registry and the key reservation, which the spec's files table puts
  in `daemon.py`, live in the host. `Store.record_idempotency`, the DDL, the log event, and the
  rebuild, dump and merge rules belong to the store family, `duckdb_catalog` and
  `replica_merge`, as the spec says. {#new-modules}

rel: amends -> [[task-24.2-daemon-verb-host-http#files]]

### 11. The CLI twin is the absent path {#cli-twin}

- `rmx verb run <name> [--session S] [--json]` reads `{"args": …}` on stdin and runs the same
  request handler as the host. It goes over the HTTP socket when the daemon answers. Otherwise
  it runs the verb in the CLI process with `CALLER(invocation="mod", session=S)`, which takes
  the verb's own path: the line-JSON socket when the daemon is up, C4a when it is absent. Its
  exit codes are 0, 2 (args), 3 (busy), 4 (absent dependency) and 5 (other) (24.2 R11). It is
  the parity walk's one `TRANSPORT_CLI` entry. {#cli-twin-run}
- It is D4's absent path. The mod spawns the project's `rmx`, named by discovery or the
  identity record and never by `PATH`, and gets the host's exact semantics. Busy never runs in
  the CLI process: exit 3, and no catalog file opened
  ([[exploration-claude-code-mod-transport#verb-host-absent]]). {#cli-twin-absent}

## Consequences {#consequences}

- **A second public surface per store, and one at the hub.** Its contract is the `/v1/` path,
  the request body, the error types and the per-verb schema hash. A change to any of them
  changes the mod's generated client (24.4), and the handshake catches it (D5; 24.1's hash).
  {#consequence-surface}
- **What an upgrade changes, and what it keeps (D9).** Changed: the catalog gains
  `idempotency_keys` (a DDL change, as D9 expects); a daemon op may carry an optional key
  argument; the daemon gains a socket file and identity fields. Kept, each for a caller that
  still exists: the `rmxd.sock` and `hub.sock` line-JSON protocols, unchanged, because every
  deployed `rmx` speaks them during an upgrade (24.2 R1; 24.3 d3); `rmx mcp` and the
  pid-pointer ladder, for the shell entries and other MCP clients (24.8 d1, d3, d4). A daemon
  from before 24.2 has no HTTP socket: the mod sees `ENOENT`, which the classifier calls
  absent, and spawns the project's `rmx`. An `rmx` that old has no `verb run` either, so the
  window is the deploy's restart, and the handshake makes it visible.
  {#consequence-upgrade}
- **A long-path store is out of the mod's reach.** `rmxd-http.sock` is 5 bytes longer than
  `rmxd.sock`, so a root can fit one and not the other. Such a store keeps its line-JSON
  clients. The mod's classifier calls the path undialable, never absent, so nothing spawns
  (24.4 R3); `rmxd.log` and `identity.json` say why. {#consequence-long-path}
- **Threads.** Up to 28 lane threads and one selector per daemon. Executors start threads on
  demand, so a daemon that never served HTTP holds the selector alone. {#consequence-threads}
- **Same-user trust, unchanged.** Any process of the user can call any verb, writes included,
  as it can call any raw op on `rmxd.sock` today. The verb surface is narrower than the op
  surface beside it. {#consequence-trust}
- **The daemon's write path changes.** A writing op may record a key inside its transaction.
  That is the critical path: one ch-bsd pass before 24.2 merges (L357).
  {#consequence-critical}
- **`daemon.py` does not grow by the host, and L2 needs no new entry** ([[#layering]]).
  {#consequence-layering}
- **Hub writes stay synchronous** until a hub job lane exists (24.3 d14). A global write longer
  than 25 s stays a CLI command. {#consequence-hub}
- **A self-dial is a tested defect.** 24.2's AC-2 counts connects to the host's own socket. A
  new route from a verb to its own daemon is covered by [[#short-circuit]] without a new rule.
  {#consequence-self-dial}

## Alternatives refused {#alternatives}

1. **The mod calls raw ops.** The verb layer would be rewritten in TypeScript: the drift class
   `verbs.py` exists to remove ([[exploration-claude-code-mod-transport#verb-host]]).
   {#alt-raw-ops}
2. **The verbs stay client-side, in a helper process** (`rmx mcp`, or a Python sidecar the mod
   spawns per session). The spawn and the orphans that G4 removes come back; D4 keeps a spawn
   for the absent path only. {#alt-sidecar}
3. **The mod speaks line-JSON to `rmxd.sock`, through a new `verb` op.** `$.http.fetch` speaks
   HTTP; changing `rmxd.sock`'s protocol strands every deployed `rmx` mid-upgrade (D9's kept
   protocols; 24.3 d3); and a `verb` op runs on the op pools, which is alternative 4.
   {#alt-line-json}
4. **Verbs run in the daemon, on the op pools.** A verb waits on an op future in the pool it
   occupies: four verbs on four cli workers is a deadlock. Hence lanes of their own
   ([[#acyclic]]). {#alt-op-pools}
5. **Verbs run in the daemon and dial `rmxd.sock` as they do today.** The self-dial, a second
   snapshot attach (bug-135) and a writer opened under the writer ([[#context-self-dial]]).
   {#alt-self-dial}
6. **A TCP port per store, or the hub's `:7777`.** Ports need allocating and are open to any
   local user; `:7777` has unauthenticated POSTs that spawn processes and would freeze the
   UI's ad hoc shapes into an API (24.3 d1, d2). {#alt-tcp}
7. **One tier: the hub proxies every store.** A hub outage would strand every project's reads
   and writes; busy and absent would stop being per store; every call takes an extra hop
   ([[exploration-claude-code-mod-transport#http-tiers]]). {#alt-hub-only}
8. **A thread per connection** (`ThreadingHTTPServer`), **or a third-party server in the
   daemon.** The first lets an idle client hold a thread (bug-041's shape); the second adds a
   dependency to the daemon, and the hub's server must work without the `ui` extra (24.2 d4).
   {#alt-server}
9. **No keys: at-least-once delivery, applied at least once.** The outbox's replays would
   duplicate memory rows; the user chose the key table (Q136 = b, L361). {#alt-no-keys}
10. **Keys in a ledger file beside the catalog, outside the write's transaction.** A crash
    between the effect and the key leaves the one question a key exists to answer unanswered;
    a rebuild from the log would lose keys the catalog had (24.2 d10, d10b). {#alt-key-file}
11. **A longer synchronous budget.** The engine aborts at 30 s, and the mod has no timeout of
    its own ([[#budget-number]]). {#alt-long-sync}
12. **The daemon imports `verbs`; ADR 0006's L2 ratchet gains `daemon`.** That amends an
    Accepted ADR for convenience, against its "no module joins", and makes the host the
    engine's largest upward edge. Inverting the dependency costs one slot ([[#layering]]).
    {#alt-import-up}

## Not decided here {#not-decided}

The spec's wire details (field names, the `rmx_job` result shape, where `replayed` sits, which
errors carry `subject`), the knob names and default sizes, the request-arrival timeout and body
cap, the prune schedule, the mod's classifier (24.4), its outbox (24.5) and the hub's discovery
verbs (24.3). Each belongs to its spec. {#not-decided-list}

## Open questions for the lead {#open-questions}

1. **Layering ([[#layering]]).** Accept the inversion: `httpsock` in the engine, the host as
   a `verbs` family member that registers by import, and an engine that never imports `verbs`.
   It amends 24.2's files table, moving the job registry and the key reservation out of
   `daemon.py`. Related: master breaches L2 today. `daemon.py:3553` (24.1 GREEN, `3348fc44`)
   imports `verbs`, and the census (`a4d40c2d`, a day earlier) has no `daemon` entry, so
   `test_l2_the_engine_imports_of_verbs_do_not_rise` should fail at master. This is checked by
   reading only; no test was run. Recommended: a bug row, fixed by 24.2's GREEN through the
   slot, which is the one fix that does not amend ADR 0006. {#q-layering}
2. **Where the self-dial is cut ([[#short-circuit]]).** The spec's d1 and R2 name `_call`,
   `require_daemon`, `snapshot_read` and `local_write`. Recommended: the cut sits in
   `daemon.call` and `daemon.ping`, through an engine-level marker the host sets in the lane
   thread, so the other routes listed there are cut by construction. `snapshot_read` and
   `local_write` keep their own branches. Under this answer, `CALLER` needs no `daemon` field.
   AC-2's connect count is the guard and needs no change. {#q-short-circuit}
3. **Keys on the hub tier ([[#key-carried]]).** 24.3 serves "the same request, response and
   error map" but says nothing about `idempotency_key`, and its global writes reach the global
   store's daemon over line-JSON through `global_write`. Recommended: 24.3 passes the key with
   the op, and the global daemon settles it with `Store.record_idempotency`. Until it does, the
   hub answers a keyed request 400 rather than ignoring the key. {#q-hub-keys}
4. **Re-probe row 21.** Recommended: acceptance does not wait for it. The 25 s is R7's
   constant, and [[#budget-number]] says what moves if the probe differs. {#q-row-21}

## Implementation {#implementation}

24.2 builds the per-store tier after 24.2a merges; its RED is on branch `red-242`. 24.3 builds
the hub tier on `httpsock` and the host. Constraints the specs inherit from this ADR: the wait
graph stays acyclic ([[#acyclic]]); every in-host route to the host's own root is cut at the
primitive ([[#short-circuit]]); the engine never imports `verbs` ([[#engine-no-verbs]]); a key
is settled only by the store that owns the effect ([[#key-carried]]). {#implementation-body}

## Amendments {#amendments}

rel: derives-from -> [[task-6d-bus-wake#d3]]
rel: derives-from -> [[ledger-rulings#rulings-table]]

- **2026-12-06 (L529, task 6d, the bus wake).** The status stays Accepted. The hub gains a
  second lane, `hub-wait` (`RMX_HUB_WAIT_WORKERS`, default 16), for `rmx_bus_wait` alone, and
  it refuses at admission when full (503 `VerbBusyError`), so the long poll the mod keeps
  parked per session never starves `hub-verb`, which the health tick's `rmx_queues` and
  discovery need ([[#lanes-five]]). The new edge is a leaf ([[#acyclic]]): a wait waits on the
  bus doorbell, an in-memory queue that `Bus.publish` fills with `put_nowait` and never waits
  on, and on `bus.db`; it calls no verb, dials no daemon and submits to no lane. The 25 s
  synchronous budget holds: a wait is at most 20 s and is clamped to the request's deadline
  less 1 s ([[#budgets]]). {#amend-2026-12-06}
