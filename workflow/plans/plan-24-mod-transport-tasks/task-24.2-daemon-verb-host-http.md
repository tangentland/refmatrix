---
gmd: "0.1"
id: task-24.2-daemon-verb-host-http
title: "Task 24.2: the in-daemon verb host and the per-store HTTP socket rmxd-http.sock — verbs only, run in-process without a self-dial, on bounded lanes of their own, with a required session, a 25 s synchronous budget and submit-then-poll for longer verbs"
tags: [task, plan-24, daemon, http, verbs, mod, transport]
metadata:
  node_type: task
  status: drafting
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.2: the in-daemon verb host and `rmxd-http.sock` {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Drafting until the user approves plan-24 (spec written 2026-10-20; amended
> 2026-11-29, [[#rev-2026-11-29]]; the r5 text is at master `0044a4e3`).
> Depends on: [[task-24.2a-hook-verbs-explicit-session]] (the `Caller` context, `@verb` fields,
> the census of writes), [[task-24.1-store-runtime-identity]] (the identity file this task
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
| d10 | **A write is confirmed by its class, and the host keeps no key ledger.** `natural`: running it again is safe, so a lost answer is answered by running it again. A stored field (`tool_use_id`): the verb skips the duplicate. `None`: not confirmable, so a lost answer is `NotConfirmed`, said to the caller and never re-run by host or client | 24.2a R14's census; [[plan-24-mod-transport#q-keys]]. The r5 design (an `idempotency_keys` catalog table written in the effect's transaction and to `facts.log`) is specified only for an action the census marks `needs-key` |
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
   "submit"}`; header `X-Rmx-Schema: <per-verb hash>` optional. Body cap 8 MiB. The whole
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
   | other `VerbError` | 422 |
   | `VerbAbsentError`: always ANOTHER daemon (hub, global store), never the mod's spawn signal | 424 |
   | `VerbBusyError`; a full wait lane; a write past its deadline (`NotConfirmed`, "may still complete") | 503 |
   | a queued read past its deadline: never run (bug-116); a write is never dropped | 504 |
   | anything else: logged with its traceback; `_fast_exit_if_invalidated` applies | 500 |

7. **R7, budgets.** `deadline_s` defaults to 25 and is capped at 25 for a synchronous request:
   the engine aborts any fetch at 30 s ([[plan-24-mod-transport#probes-batch2]]; re-probe row
   21). The host passes it as the verb's `timeout` when the caller left that unset, and to
   every `dispatch` the verb makes. The mod has no fetch timeout of its own, so this
   server-side bound is the one that holds. {#r7}
8. **R8, write confirmation (d10).** The host reads the action's `idempotent_by` and does
   nothing more for `natural` and field-keyed actions. For a `None` action, a job lost to a
   restart or past its deadline is answered `NotConfirmed`, and the host never re-runs it.
   When 23.1 makes every `memory_add` an enqueue (L183), that action stays `natural` and
   nothing here changes; C2's `hook_writes.spool` stays the shell producers' path. {#r8}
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
    under the caller's `deadline_s` (≤ 600). `rmx_job(job_id, wait_s = 20)` (engine, read)
    runs on `verb_wait_pool` and answers `running`, `done` with the result, or `error`. At its
    deadline a READ job is `DeadlineExceeded` (abandoned); a WRITE job still running is
    `NotConfirmed` while the write runs on. Jobs are kept in memory 10 min after they end; an
    unknown id is `UnknownJob`, never a silent empty answer. {#r13}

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
7. **AC-7 (R8).** Two `rmx_focus_observe` `tool` requests with one `tool_use_id` leave one ring
   event, also across a daemon restart; a `natural` write sent twice leaves the state of one;
   a `None` write job killed with the daemon is never re-run by the host. {#ac-7}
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
    lane. {#ac-13}

## Tests and files {#files}

Tests are named for the behaviour (`tests/test_verb_host_http.py`, with a small
`tests/http_unix_support.py` client that 24.3 reuses) and run on a real test daemon under a
short `mkdtemp()` root; held lanes use gates, never sleeps at production timeouts beyond the
one test per budget. {#test-strategy}

| file | change |
|---|---|
| `src/refmatrix/httpsock.py` | new: the selector loop, request parsing, the lanes (d3, d4) |
| `src/refmatrix/daemon.py` | `dispatch`, the socket's bind and stop, the job registry, identity fields (R1, R3, R4, R10, R13) |
| `src/refmatrix/verbs.py` | the in-host short-circuit; `rmx_job`; `TRANSPORT_CLI` (R2, R11, R13) |
| `src/refmatrix/telemetry.py`, `refmatrix.cli` | the mod row; `rmx verb run` (R9, R11) |
| `docs/adr/`, `docs/INDEX.md` | the ADR (R12) |

## Revision 2026-11-29 (the plan-24 freshness revision) {#rev-2026-11-29}

| point | state at `0044a4e3` | change |
|---|---|---|
| d12's ADR number 0005 | taken (0005 memory layout, 0006 module layout, 0007 instructions) | d12: the next free number |
| d16's "SQLite mirror in `store.py`" | gone; `store.py` has no `CATALOG_DDL` | cut with the table |
| idempotency keys in a catalog table (d10, d13, d15, d16, R8; AC-7, AC-14, AC-16, AC-17) | overlaps C2's `hook_writes.spool` and L183's enqueue-and-return; nothing is known to need it | d10, R8: three classes, no ledger, no `idempotency_key` field, no 425 `InFlight`; the table returns only for a `needs-key` action ([[plan-24-mod-transport#q-keys]]) |
| 24.0 R2's shared row schema | 24.0 no longer defines one | R9 lists its fields |
| pre-compact save-state as the submit example | compaction stays on the shell entries ([[plan-24-mod-transport#q-handoff]]) | R13 keeps submit-then-poll for long model tools (24.5 R3) |
| `tests/test_task24_2_*`, logged RED runs | CLAUDE.md `#test-discipline`; L355 (c) | [[#files]] |
