---
gmd: "0.1"
id: task-24.2-daemon-verb-host-http
title: "Task 24.2: the in-daemon verb host and the per-store HTTP socket rmxd-http.sock — verbs only, run in-process without a self-dial, on bounded lanes of their own, with a required session, a 25 s synchronous budget, submit-then-poll for longer verbs, and idempotency keys settled in the write's own transaction"
tags: [task, plan-24, daemon, http, verbs, mod, transport]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.2: the in-daemon verb host and `rmxd-http.sock` {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answer is applied (L361: Q136 = b).
> Open: the ADR of d12 is not written yet; re-probe row 21 (the 30 s abort on 2.1.332). Spec
> written 2026-10-20; amended 2026-11-29 ([[#rev-2026-11-29]]); the r5 text is at master
> `0044a4e3`.
> Depends on: [[task-24.2a-hook-verbs-explicit-session]] (the `Caller` context, `@verb` fields,
> the write classes), [[task-24.1-store-runtime-identity]] (the identity file this task
> completes).
> Feeds: 24.3 (reuses `httpsock`), 24.4 (routes generated from the same `VERBS`), 24.5.
> Critical path (L357): yes (daemon write path). An ADR comes first (d12).

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.2a-hook-verbs-explicit-session]]
rel: depends-on -> [[task-24.1-store-runtime-identity]]
rel: implements -> [[exploration-claude-code-mod-transport#verb-host]]
rel: implements -> [[exploration-claude-code-mod-transport#http-verbs-only]]
rel: implements -> [[exploration-claude-code-mod-transport#http-tiers]]
rel: derives-from -> [[bsd-plan24-spec-review-cdcfbc3#s4]]
rel: derives-from -> [[bsd-plan24-spec-review-r2-03c2d1f#s6]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[project_daemon_arch]]

## Why {#why}

The mod cannot run Python, and D3 says the per-store surface is the verbs, run server-side, so
a mod call keeps every verb's budget, partition resolution and error typing. Today `verbs.py`
runs in the CALLER and reaches the daemon through `_call` → `daemon.call`. Run the same
function inside the daemon and `_call` dials the daemon's own socket: the op queues behind the
request that waits for it, and four concurrent verbs on four cli workers are a deadlock.
`snapshot_read` would attach the read snapshot a second time in the process that rotates it
(bug-135), and `local_write` would open the writer slot under the writer. The host needs an
execution path of its own. {#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | Inside the host, `_call`, `require_daemon`, `snapshot_read` and `local_write` consult `CALLER.daemon`: the same root ⇒ in-process dispatch; another root ⇒ the normal socket path | the deadlock and the self-ping disappear by construction; the CLI and MCP paths are untouched |
| d2 | In-process dispatch goes through ONE extracted method, `Daemon.dispatch(op, args, deadline_s)`, which `_handle` also calls | the pool choice, deadline drop, in-flight table, heartbeat and fast-exit check are the line-JSON path's; a second copy would drift |
| d3 | Five bounded lanes, none shared with the op pools: `verb_read_pool` and `verb_write_pool` (synchronous, default 4 each), `verb_job_read_pool` and `verb_job_write_pool` (submitted jobs, default 2 each), `verb_wait_pool` (default 16) for `rmx_job` polls, which answers 503 at once when full. A verb thread only waits on op futures | no cycle; two observe writes per tool call cannot starve reads; a 20 s poll never holds a read worker; a 180 s read never queues a save-state |
| d4 | The HTTP server is stdlib, in a new module `refmatrix/httpsock.py` that 24.3 reuses: ONE thread runs a `selectors` loop that reads every connection non-blocking and submits only complete, parsed requests to a lane | an idle or slow client never holds a worker (bug-041's shape); no new dependency in the daemon |
| d5 | Routes: `POST /v1/verbs/<rmx_name>` only, generated from `VERBS` where `tier in ("store", "both")` | D3; the route list cannot drift from `VERBS` |
| d6 | `session` is a REQUIRED request field; the host seeds `CALLER(session=…, in_host=True)` INSIDE the lane thread and never runs the ladder | G1; `ThreadPoolExecutor.submit` does not copy `contextvars` |
| d7 | A request naming another store is refused 400 `VerbArgsError` ("use that store's socket") | a host serving other stores would open their writer in-process |
| d8 | `snapshot_read` in-host goes THROUGH `dispatch`, with the same in-flight entry, deadline drop and fast-exit check as an op; `local_write` in-host raises `VerbError` | one execution path for everything that touches the store in-process |
| d9 | The CLI gets one generic twin, `rmx verb run <name> [--session S] [--json]`, reading args JSON on stdin and sharing the host's request handler | D4's absent path spawns the PROJECT's rmx with exactly the host's semantics |
| d10 | A write carrying `idempotency_key` is applied at most once, and the key is SETTLED ATOMICALLY WITH THE EFFECT, by the write's declared class (24.2a R14). `"transaction"` (catalog writes): the key and its result go into an `idempotency_keys` table inside the SAME DuckDB transaction as the write, so after a crash "key present" means landed and "key absent" means safe to re-run. A stored field (`tool_use_id`, or the key itself in a ring or JSONL record): the verb skips a record whose field is present. `"natural"`: the verb simply runs. `None`, not confirmable: a durable `pending` marker is fsynced before the write, and a key still pending after a restart answers `NotConfirmed`, never a re-run | the user, L361 (Q136 = b): the table is built here; the move to the mod is one-way, so a DDL change is expected (plan D9). A job lives in memory, so after a fast-exit only the key can say whether a write happened |
| d10b | The key table is a CATALOG fact like every other: its DDL is in `duckdb_catalog.CATALOG_DDL`, and every key write is ALSO a `facts.log` event of kind `idempotency`, carried in the EFFECT'S OWN post-commit `_log_events` batch. So the key and the effect are in the log together or absent together, `rebuild_index_from_log` restores keys, `dump_catalog_to_log` emits the keys still inside retention, and a replica merge keeps one row per key | a key that a rebuild loses would let a replayed write land twice |
| d10c | Every SUBMITTED write carries an `idempotency_key`; a submit of a `writes` action without one is 400. While a keyed request runs, a second with its key answers 425 `InFlight` from an in-memory reservation | after a restart only the key can settle a lost job; two copies of one write must not run side by side |
| d11 | The global store's daemon does not bind `rmxd-http.sock` | its verbs are served by the hub (24.3) |
| d12 | An ADR records the two-tier verb host, authored by ch-architect before this task is built, under the next free number (0005 to 0007 are taken) | the daemon gains a second public surface and five lanes: an architectural decision |

## Requirements {#requirements}

1. **R1, `Daemon.dispatch`.** The body of `_handle` after the request is parsed moves to
   `dispatch(op, args, deadline_s) -> dict`; `_handle` calls it. No behaviour change on the
   line-JSON path. {#r1}
2. **R2, the in-host short-circuit (d1, d8).** `verbs._call`: when `CALLER` carries a daemon
   whose root equals `root`, return `daemon.dispatch(...)` mapped exactly as the socket reply
   is. `require_daemon` returns the host's own status without a socket. `global_write` is
   unchanged. {#r2}
3. **R3, the socket.** `rmxd-http.sock` beside `rmxd.sock`, bound after it, mode `0o600`, a
   stale file unlinked only after `_reap_predecessor` succeeded. `RMX_DAEMON_HTTP=0` disables
   it, recorded in `identity.json` as `http_error`. {#r3}
4. **R4, `sun_path` fails loudly.** A path of 104 bytes or more → no bind, one `rmxd.log` line
   naming the path and its length, `http_socket: null` and `http_error` in `identity.json`;
   the daemon keeps serving line-JSON. `http_socket_bytes` is recorded on success. {#r4}
5. **R5, the request.** `POST /v1/verbs/<name>`, JSON body `{"args": {...}, "session": str,
   "caller": {"hook_event"?, "prompt_id"?, "agent_id"?}, "deadline_s"?: number, "mode"?:
   "submit", "idempotency_key"?: str}`; header `X-Rmx-Schema: <per-verb hash>` optional. Body cap 8 MiB. The whole
   request must arrive within 30 s on the selector thread, else the connection is closed with
   a log line. {#r5}
6. **R6, the response and the error map.** Success `200 {"ok": true, "result": …}`. Errors
   `{"ok": false, "error": {"type", "message", "subject"?}}`. CLIENTS MAP AN ERROR BY
   `error.type`, NEVER BY STATUS. {#r6}

   | raised | status |
   |---|---|
   | `VerbArgsError`, missing `session` (`SessionRequired`), foreign root, `SessionUnresolved` | 400 |
   | unknown verb / wrong method | 404 / 405 |
   | `X-Rmx-Schema` ≠ the verb's hash (`SchemaMismatch`, both hashes; the verb does not run) | 409 |
   | `rmx_job` for an unknown or expired id (`UnknownJob`) | 410 |
   | an idempotency key whose request is still running (`InFlight`, `Retry-After: 2`; nothing runs) | 425 |
   | other `VerbError` | 422 |
   | `VerbAbsentError`: always ANOTHER daemon (hub, global store), never the mod's spawn signal | 424 |
   | `VerbBusyError`; a full wait lane; a write past its deadline, or a not-confirmable write's key pending from before a restart (`NotConfirmed`, "may still complete / may have completed") | 503 |
   | a queued read past its deadline: never run (bug-116); a write is never dropped | 504 |
   | anything else: logged with its traceback; `_fast_exit_if_invalidated` applies | 500 |

7. **R7, budgets.** `deadline_s` defaults to 25 and is capped at 25 for a synchronous request:
   the engine aborts any fetch at 30 s ([[plan-24-mod-transport#probes-batch2]]; re-probe row
   21). The host passes it as the verb's `timeout` when the caller left that unset, and to
   every `dispatch` the verb makes. The mod has no fetch timeout of its own, so this
   server-side bound is the one that holds. {#r7}
8. **R8, idempotency (d10 to d10c).** Keys up to 128 chars. The host reads the action's
   `idempotent_by` and passes the key down. `"transaction"`: into every daemon op the verb
   makes, as `<key>#<op-index>`, where ONE helper, `Store.record_idempotency(key, verb,
   result)`, checks and inserts `(key, verb, key_ts, result_json)` inside the op's own
   transaction and returns the `idempotency` log record for that op's `_log_events` batch. A
   key already present skips the effect and returns the recorded result; when every op of a
   request answered from a recorded key the response is `200` with `"replayed": true`. A
   field name: into the verb, which skips the duplicate and answers `replayed`. `None`: the
   marker file `.refmatrix/idempotency-pending.jsonl` (`pending`, then `done` or `released`).
   Rows and markers are kept 7 days, pruned by the existing maintenance tick; the mod's
   outbox caps an entry's age at 3 days (24.5 d10). A failure to record is a `rmxd.log` line
   and a `warnings` entry in the response. C2's `hook_writes.spool` stays the shell
   producers' path; when 23.1 makes every `memory_add` an enqueue (L183), its key travels in
   the queue entry. {#r8}
9. **R9, one telemetry row per call.** Each request appends a `cli.log` row through the helper
   the shell rows use: `invocation: "mod"`, `cmd: "verb <name>"`, `hook_event` (a Claude Code
   hook event name, `SubagentStart` and `InstructionsLoaded` included; any other value is
   `other` with the raw value beside it), `session`, `prompt_id`, `agent_id`, `t_start_ms`,
   `t_end_ms`, `queue_ms`, `wall_ms`, `status`, and 24.7's two mod headers. No argv, no args
   body. {#r9}
10. **R10, fast-exit and respawn.** The HTTP thread stops with the daemon; all five lanes
    drain by `_drain_pool`'s bounded path. A fast-exit leaves the socket file and the next
    start replaces it. A client mid-request sees a reset, which 24.4's classifier calls busy,
    not absent. {#r10}
11. **R11, `rmx verb run` (d9).** Reads `{"args": …}` from stdin and runs the SAME request
    handler over `rmxd-http.sock` when the daemon answers, else the verb in-process with
    `CALLER(invocation="mod", session=S)`. Exit 0 / 2 (args) / 3 (busy) / 4 (absent
    dependency) / 5 (other). It is the parity walk's one `TRANSPORT_CLI` entry. {#r11}
12. **R12, the ADR (d12),** lint-clean and Accepted before the build starts; `docs/adr/0000`
    and `docs/INDEX.md` rows. {#r12}
13. **R13, submit-then-poll.** A request with `"mode": "submit"` is validated and answered at
    once `202 {"ok": true, "job_id"}`; the verb runs on the job lane its `writes` class picks,
    under the caller's `deadline_s` (≤ 600). A write submit needs a key (d10c). `rmx_job(job_id, wait_s = 20)` (engine, read)
    runs on `verb_wait_pool` and answers `running`, `done` with the result, or `error`. At its
    deadline a READ job is `DeadlineExceeded` (abandoned); a WRITE job still running is
    `NotConfirmed` while the write runs on. Jobs are kept in memory 10 min after they end; an
    unknown id is `UnknownJob`, never a silent empty answer: the client re-submits a keyed
    write with the same key, and reports a read as lost. {#r13}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** The line-JSON daemon suites pass unchanged after the extraction. {#ac-1}
2. **AC-2 (R2, d3).** With one cli worker and four verb read workers, four concurrent
   `rmx_context` requests over the socket all answer 200 (a self-dial would deadlock), and no
   socket call to the host's own root is made. {#ac-2}
3. **AC-3 (d8).** A graph verb that uses `snapshot_read` answers in-host with no second DuckDB
   attach (the daemon log has no `already attached`); a verb forced onto `local_write` in-host
   gets `VerbError`. {#ac-3}
4. **AC-4 (R5, R6).** One test per table row: status, `type` and `subject` as specified; a 409
   runs nothing. {#ac-4}
5. **AC-5 (R4).** Under a root whose HTTP socket path is 104 bytes or more and whose line-JSON
   path is shorter, the daemon serves ping, `identity.json` has the `http_error`, and
   `rmxd.log` has the line. {#ac-5}
6. **AC-6 (R6, R7, d3).** A read queued behind a held read lane past its deadline answers 504
   and never runs; a write whose op is held past its deadline answers 503 `NotConfirmed` and
   its effect lands after release; with the write lane saturated a read still answers 200; a
   synchronous `deadline_s: 60` is clamped to 25. {#ac-6}
7. **AC-7 (R8, d10).** Two requests with one key: a ring write (`rmx_focus_observe`, keyed by
   `tool_use_id`) leaves one event and the second answers `replayed`, also across a daemon
   restart; a catalog write (`rmx_memory_add`, `"transaction"`) leaves one memory row and one
   `idempotency_keys` row; a repeat sent while the first is held in its op answers 425
   `InFlight`, and after release answers `replayed`. {#ac-7}
8. **AC-8 (R9).** Each request of AC-2 leaves one `cli.log` row with `invocation: "mod"`, its
   session, `hook_event` and `prompt_id`, and `wall_ms ≥ queue_ms`. {#ac-8}
9. **AC-9 (R10).** A daemon fast-exited mid-request gives the client a reset; the respawned
   daemon serves the socket again. {#ac-9}
10. **AC-10 (R11).** `rmx verb run rmx_focus_note --session S` with the daemon up and with it
    absent leaves the same note and prints the same body; with a busy daemon, exit 3 and no
    catalog file opened. {#ac-10}
11. **AC-11 (d4).** Five idle connections hold no lane thread: a sixth client's verb answers
    within its budget with one read worker. {#ac-11}
12. **AC-12 (d6).** A verb that reads `verbs.CALLER` inside the lane sees the request's
    session. {#ac-12}
13. **AC-13 (R13, d3).** A fixture verb that sleeps past 25 s, submitted, answers 202 at once;
    `rmx_job` answers `running` within `wait_s`, then `done`; after a daemon restart the id
    answers `UnknownJob`; three waiting polls and a long read job leave a synchronous
    `rmx_context` answering 200; a write job starts while two read jobs hold the read job
    lane; a write submit without a key answers 400. {#ac-13}
14. **AC-14 (d10, d10c: kill mid-job).** A catalog write job killed with the daemon AFTER the
    reservation and BEFORE its transaction commits: after respawn a re-submit with the same
    key RUNS the write and the store holds exactly one effect. Killed after the commit and
    before the response: the re-submit answers `replayed`, still one effect. A not-confirmable
    write (`rmx_save_state`) killed mid-run: the re-submit answers `NotConfirmed` and does
    not run. {#ac-14}
15. **AC-15 (d10b: rebuild).** A keyed `rmx_memory_add` lands; `rebuild_index_from_log` runs;
    a re-submit with the same key answers `replayed` and the store holds ONE row.
    `dump_catalog_to_log` of a store with a 6-day-old and an 8-day-old key emits only the
    first; a replica merge of two slots holding one key keeps one row. {#ac-15}
16. **AC-16 (24.2a R14).** The parity test fails on a copied registry with a `writes` action
    lacking `idempotent_by`, and lists exactly the declared `None` actions. {#ac-16}

## Tests and files {#files}

Tests are named for the behaviour (`tests/test_verb_host_http.py`, with a small
`tests/http_unix_support.py` client that 24.3 reuses) and run on a real test daemon under a
short `mkdtemp()` root; held lanes use gates, never sleeps at production timeouts beyond the
one test per budget. {#test-strategy}

| file | change |
|---|---|
| `src/refmatrix/httpsock.py` | new: the selector loop, request parsing, the lanes (d3, d4) |
| `src/refmatrix/daemon.py` | `dispatch`, the socket's bind and stop, the job registry, the key reservation, identity fields (R1, R3, R4, R8, R10, R13) |
| `src/refmatrix/duckdb_catalog.py`, `src/refmatrix/store.py`, `src/refmatrix/replica_merge.py` | the `idempotency_keys` DDL, `Store.record_idempotency`, the log event in rebuild and dump, the merge rule (d10b, R8) |
| `src/refmatrix/verbs.py` | the in-host short-circuit; `rmx_job`; `TRANSPORT_CLI` (R2, R11, R13) |
| `src/refmatrix/telemetry.py`, `refmatrix.cli` | the mod row; `rmx verb run` (R9, R11) |
| `docs/adr/`, `docs/INDEX.md` | the ADR (R12) |

## Revision 2026-11-29 (the plan-24 freshness revision) {#rev-2026-11-29}

| point | state at `0044a4e3` | change |
|---|---|---|
| d12's ADR number 0005 | taken (0005 memory layout, 0006 module layout, 0007 instructions) | d12: the next free number |
| d16's "SQLite mirror in `store.py`" | gone; `store.py` has no `CATALOG_DDL` | d10b names `duckdb_catalog.CATALOG_DDL` alone |
| idempotency keys in a catalog table (r5's d10, d13, d15, d16, R8) | this revision first cut them pending a census; the user chose to build them (L361, Q136 = b) | d10 to d10c, R8, AC-7, AC-14 to AC-16: r5's design, shorter, with the classes read from 24.2a R14 |
| 24.0 R2's shared row schema | 24.0 no longer defines one | R9 lists its fields |
| pre-compact save-state as the submit example | compaction stays on the shell entries (L361, Q139) | R13 keeps submit-then-poll for long model tools (24.5 R3) |
| `tests/test_task24_2_*`, logged RED runs | CLAUDE.md `#test-discipline`; L355 (c) | [[#files]] |
