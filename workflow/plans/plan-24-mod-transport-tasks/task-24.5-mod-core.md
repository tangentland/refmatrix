---
gmd: "0.1"
id: task-24.5-mod-core
title: "Task 24.5: the mod core — a session.start handshake (discovery, identity, version and per-verb schema check), the store's tools registered in the engine, absent spawns the project's rmx while busy never does, a status line and toasts, with every failure said"
tags: [task, plan-24, mod, session, handshake, status-line, outbox, state]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.5: the mod core {#root}

> Plan: [plan-24-mod-transport](../plan-24-mod-transport.md)
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answers are applied (L361: Q136, Q137).
> Open: re-probe rows 17, 21, 23 and 24 (R12); the tool names follow 24.4 d4. Spec written
> 2026-10-20; amended 2026-11-29 ([[#rev-2026-11-29]]); the r5 text is at master `0044a4e3`.
> Critical path (L357): yes (the mod is the hook surface).
> Depends on: [[task-24.4-generated-mod-surface]] (tools, client, errors, the twin),
> [[task-24.3-hub-http-discovery]] (discovery), [[task-24.2-daemon-verb-host-http]]
> (the per-store socket, `rmx verb run`, idempotency), [[task-24.1-store-runtime-identity]].
> Feeds: 24.6 (events and state build on this core), 24.7 (packaging), 24.8 (MCP retirement).

rel: part-of -> [[plan-24-mod-transport]]
rel: depends-on -> [[task-24.4-generated-mod-surface]]
rel: depends-on -> [[task-24.3-hub-http-discovery]]
rel: depends-on -> [[task-24.2-daemon-verb-host-http]]
rel: depends-on -> [[task-24.1-store-runtime-identity]]
rel: implements -> [[plan-24-mod-transport#goals]]
rel: implements -> [[exploration-claude-code-mod-transport#verb-host-absent]]
rel: implements -> [[exploration-claude-code-mod-transport#distribution]]
rel: derives-from -> [[bsd-plan24-spec-review-cdcfbc3#s5]]
rel: related-to -> [[feedback_mcp_server_reload_and_orphans]]
rel: related-to -> [[project_hub_version_handshake]]
rel: implements -> [[exploration-claude-code-mod-transport#facilities]]

## Why {#why}

G1 (real session identity), G4 (tools in the engine), G5 (live surfaces) and G6 (failures
visible) all start at one place: the moment a session starts, the mod must learn which store owns
the session's directory, what that store runs, whether its verbs match the mod's, and then serve
the model's tool calls and show the store's health — without a Python process per call, without
guessing the session, and without ever spawning over a busy daemon. {#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | The session id is `await $.session.id()` (the transcript's name), read per call, never cached past a `session.end`; on `session.end` reason `clear` the timers and 24.6's stand-down marker KEEP RUNNING and re-key to the new id; they stop only for the other reasons (exit, logout, resume, signal, the end of a `-p` run) | G1; `/clear` ends the session with no new `session.start` (types: SessionEndInput, session.start), so a cached id would name the dead session, and timers stopped there would never restart for the rest of the process (r2 b1) |
| d2 | Discovery: hub `rmx_discover(cwd)` first; hub down → walk `$.session.root()`'s ancestors with `$.fs.stat` for `.refmatrix/identity.json` (24.3 d10's rule, parity-tested by `discovery_cases.ts`) and `$.fs.read` it | D5's hub-down source; the only discovery logic in TS is that walk |
| d3 | Per verb: register when `VERB_HASHES[name] == identity.verb_hashes[name]`; otherwise skip it and say so (toast + status `schema: N skipped`); a version difference with equal hashes registers and shows `vX≠vY` | D5: never serve a mismatched schema silently; equal schemas across versions are safe |
| d4 | A tool result is a STRING: `{ result: JSON.stringify(dict) }`, the text the `refmatrix` MCP server returns today; a verb error is `{ isError: true, result: "<type>: <message>" }` | the engine validates a hook's answer against the tool's output shape and refused an object ("expected string, received object", [[plan-24-mod-transport#probes]], r2 b2); `deny` means a refusal and is logged as one |
| d5 | Absent (24.4's twin says `TransportAbsent` on THIS store's socket) → `$.process.run([identity.rmx_bin, "verb", "run", name, "--session", s, "--json"], { stdin, cwd: project_root, timeoutMs })`; busy / undialable → the typed error, never a spawn; `rmx_bin` null → an error naming `identity.json` | D4; the spawned CLI re-classifies the daemon itself (24.2 R11), so the mod never decides "absent" alone and never opens a store |
| d6 | `$.state` contract `rmx.{focus, health}` in `mod/types/index.d.ts`. No delivered or injected set lives there (24.6 d3) | a render subscription redraws the status line on `set`; the state is a projection of the store |
| d7 | NEITHER `$.state` NOR `$.store` is a system of record for memory or STM: the daemon's store and the GMD memory files stay authoritative | a crash or a worker loss drops `$.state`; the CLI, subagents, the shell fallback and save-state all read the ring from the store |
| d8 | `$.store` keys: `discovery:<cwd>` (a CACHE of discovery: socket, identity hash, version, last-seen; invalidated on any mismatch with the live answer), `settings`, `outbox` | cross-session, per plugin, JSON, 4 MiB total: fit for a cache and a small queue, not for data |
| d9 | The outbox holds ENGINE-surface writes only (24.6's observe events, sync enqueues) that failed twice (absent AND the spawn failed); a model tool's write returns the error to the model instead | the model must know a write did not land |
| d10 | Outbox entries carry an idempotency key (`sha256(verb, args, session, first-attempt ts)`) and replay FIFO at `session.start` and on the health tick that sees the daemon up. A replay answered busy or 425 `InFlight` stops the pass and is retried next tick; a replay answered `NotConfirmed` is TERMINAL: the entry is dropped with a toast and a transcript line and the pass goes on. An entry older than 3 days is dropped unsent, loudly (the host keeps keys 7 days) | at-least-once delivery with the host's at-most-once apply (24.2 d10; L361, Q136 = b) |
| d11 | Outbox overflow drops the OLDEST entry and raises a toast, a transcript line and a status count every time; nothing is dropped silently | a client queue with a hard cap cannot "demote, never lose", so the loss is made loud |
| d12 | (moved) The pane and the bus wake are the mod work's, with A1 (c) | L361 (Q137); [[plan-24-mod-transport#mod-work]] |
| d13 | The plugin is named `rmx`, so its tools are `mcp__rmx__…` and do not collide with the `refmatrix` MCP server: until 24.8 removes that server from `.mcp.json`, a session offers both tool sets and the mod serves only its own. Every `$.tool.register` is still wrapped in `try`: a session that does have an MCP server named `rmx` makes it throw (batch 2 #p7), and the throw must not skip the rest of `session.start`; the mod then registers nothing further, says so once, and passes `mcp__rmx__*` calls on with `next(e)` | L361 (Q133); a plugin's `tool.call` hook intercepts `mcp__<name>__*` calls even for tools it never registered |
| d16 | Every mod verb call carries `deadline_s ≤ 25`. A (verb, action) whose effective default timeout is over 25 s, or unbounded, runs SUBMIT-THEN-POLL through 24.2 R13 (`mode: "submit"` → a job id; `rmx_job(job_id, wait_s ≤ 20)` until done), each fetch under 25 s; the rule is computed by `modgen` into `ROUTES[name].modes` per action from the verb's DECLARED `@verb(timeouts=…)` (24.2a R13; an AST gate forbids literal timeouts in bodies), so a new long action cannot be served synchronously by accident. Every submitted write carries an idempotency key, and a write job lost to a restart is re-submitted once with the same key (24.4 `client.ts`) | the engine aborts every `$.http.fetch` at 30 s (batch 2 #p5); a synchronous 60-180 s verb would always fail (r3) |
| d17 | After `/clear` (no `session.start`, `$.state` wiped, timers alive: batch 2 #p8) the mod detects the new session by a `$.session.id()` change on the next tick or hook and RE-SEEDS `rmx.focus` / `rmx.health` from the store (`rmx_store_identity`, `rmx_focus(context)`) | the state is a projection; the store holds the truth, so re-seeding loses nothing (r3) |
| d14 | `userConfig` holds mod-only knobs: `health_interval_s`, `status_line`, `outbox_max_entries`. Every hook argument comes from the generated `hookargs.ts` and the project's recorded flags in `.claude/rmx-hooks.json`, read at the handshake (24.4 R1, 24.6 d2) | one source per value; `--check` re-renders from the recorded flags |

## Requirements {#requirements}

1. **R1 — module shape.** `mod/src/index.ts` exports `register: Register`; hooks: `session.start`
   (handshake), `session.end` (reason `clear`: re-key timers, `health` and 24.6's
   marker to the new `$.session.id()` and reset per-session state; any other reason: stop timers,
   clear `health`), `tool.call` with one matcher per
   registered tool (`{ tool: "mcp__rmx__<tool>" }`, 24.4 d4), and `agent.spawn` for the agent map
   (R2). Each `on("<event>", hook)` call names its event literally (24.4 R1). Every hook body runs in a `try` whose `catch` writes `$.ui.log(<plugin>: <event>:
   <type>: <message>)` (transcript and debug log, G6) and then continues the chain (`next(e)`)
   where the event allows; a guard-free observer never blocks the user's work. {#r1}
2. **R2 — the handshake, awaited in `session.start`.** (0) FIRST, synchronously, before any
   await: 24.6's stand-down marker is set and its own timer started (24.6 d8); (a) `$.session.root()`; (b) discovery per
   d2 (hub socket `$.env.get("RMX_HOME")` else `$.env.get("HOME")` + `/.refmatrix/hub-http.sock`);
   (c) identity from the answer or the file; (d) compare per d3; (e) `await $.tool.register` for
   each passing model tool (`isDeferred` from `TOOLS`) BEFORE `next(e)` resolves, so they are
   listed by turn one; (f) write `health`; (g) start the health tick (`$.clock.every`,
   which outlives the dispatch); (h) replay the outbox; (i) read the project's recorded hook
   flags from `<root>/.claude/rmx-hooks.json`. **The agent map:** the `agent.spawn` hook passes
   the event on unchanged and records `agentId → subagentType` from `next`'s answer in module
   memory; 24.6 R6 reads it, because tool events carry no agent type
   ([[plan-24-mod-transport#reprobe]] row 11). An agent missing from the map sends no type. The map holds whatever
   name the engine gives: `ch-<role>` today, `rmx:<role>` once the mod work registers the
   agents (plan D11). No
   store for the root → no tools, status `rmx: no store here`, nothing else. Each failed step is a
   line naming the step. {#r2}
3. **R3 — routing a tool call.** `ROUTES[name].tier` picks the target: `store` → the store's
   `http_socket`; `hub` → the hub socket; `both` → the hub when the call's `scope` is `global`, else
   the store. A `project` / `root` argument naming another store re-runs discovery for it (cached
   per d8) and targets that store's socket. `session` is always `await $.session.id()`; `caller`
   carries `agent_id` from `e.agentId` (a subagent's call). `deadlineS` = min(the verb's `timeout`
   argument or default, 25); no client race (24.4 d7). Per d16, the modes at spec time (3.7's
   defaults; `modgen` recomputes them): {#r3}

   | verb / action | default timeout | mode |
   |---|---|---|
   | `rmx_graph` recall, dense | 180 s | submit-then-poll |
   | `rmx_graph` timeline | 60 s | submit-then-poll |
   | `rmx_session` list | 60 s | submit-then-poll |
   | `rmx_canon` link | 60 s | submit-then-poll |
   | `rmx_curate` forget (preview, purge) | 600 s (3.7 R-RM5) | submit-then-poll |
   | `rmx_memory` write actions (promote, dedup, bulk_forget, score, link, …) | 120 s | submit-then-poll on the STORE; with `scope="global"` (served by the hub, which has no job lane) synchronous within 25 s through `global_write`'s budget, or refused `HubJobUnsupported` for an action declared over 25 s (24.3 d14) |
   | `rmx_save_state` | unbounded | submit-then-poll |
   | `rmx_context` | 60 s op bound, rerank budgeted inside | sync at 25 s (an unreranked answer comes back with its warning before then) |
   | `rmx_query`, `rmx_memory_recall` | 30 s | sync at 25 s (recall's legs scale by `_left`, degraded legs are warnings) |
   | `rmx_ingest` | returns a job id already | sync; `rmx_ingest_status` polls |
   | every other verb / action (≤ 25 s, bus, where / search / locate, focus, notes, discovery, identity) | ≤ 25 s | sync |

   The D4 spawn path (`rmx verb run`) is not a fetch: it runs the verb synchronously with
   `timeoutMs` = the verb's own timeout (≤ 10 min, `$.process.run`'s cap).
4. **R4 — absent, busy, undialable (d5).** As d5; a spawn's nonzero exit maps 2 → args, 3 →
   busy, 4 → absent dependency, 5 → error, other → `HostError` with stderr's first line. A spawn
   timeout is busy. {#r4}
5. **R5 — `$.state` (d6, d7).** `rmx.focus = { session, subject, top: string[], updated,
   promptSeq: number }` (`promptSeq`: 24.6 R1's per-session prompt counter, reset on a new session)
   (written from `rmx_focus` after each turn by 24.6 and at the handshake here);
   `rmx.health = { store, state, pid, version, modVersion, skew, schemaSkipped: string[],
   queueDepth, outbox, lastFastExit, crashes5m, hub: "up" | "down", httpError, failures (24.6 R6's counted hook failures) }`. Writes use
   `update($, ref, fn)` (`ifVersion`, retried on a miss). Declared in `mod/types/index.d.ts`,
   named in `plugin.json` `"types"`. {#r5}
6. **R6 — the health tick (every `health_interval_s`, default 15 s).** `rmx_store_identity` on the store socket (or the file
   when the socket is absent), `rmx_queues` on the hub; derives: pid change without `stopped_at` →
   fast-exit toast; ≥ 3 pid changes in 5 min → crash-loop toast; version or schema skew → toast
   once per change; `http_error` (24.2 R4) → toast once with the path and length; hub down →
   status `hub↓`. {#r6}
7. **R7 — the status line.** One `$.ui.status` line from `health` + `focus`: `rmx <store> ●up |
   v0.81.0 | focus: <subject> | q:<depth>` plus, only when present, `vX≠vY`, `schema: N skipped`,
   `outbox:N`, `hub↓`, `http: <error>`. Busy shows `◐busy`, absent `○absent`. {#r7}
8. **R8 — the outbox (d9-d11).** `mod/src/outbox.ts`: `enqueue`, `replay`, `count`; stored under
   `$.store` `outbox` as a list; size checked as JSON length before each `set`; overflow per d11;
   replay sends `idempotencyKey` (24.2 R8). {#r8}
9. **R9 — (moved to the mod work: the pane.)** {#r9}
10. **R10 — (moved to the mod work: the bus wake.)** {#r10}
11. **R11 — coexistence and collision (d13).** Each `$.tool.register` is in `try`; the first throw
    naming an MCP server stops further registration, sets status `rmx: an MCP server named
    "rmx" is configured` and writes one transcript line, and `session.start` CONTINUES (health,
    outbox, marker). The `tool.call` handlers check the session's registered set and call
    `next(e)` for any name not in it. {#r11}
12. **R12 — probes.** The facts this task relies on are rows of
    [[plan-24-mod-transport#reprobe]], each with its result or `to probe`: the module loads
    and its form (1, 2), the agent map (11), tool offer and deferral (17), subagent tool
    service interactively (23), teammates (24), fetch rejection shapes and the 30 s abort on
    2.1.332 (21). Rows 17, 21, 23 and 24 are read before this task merges; a result that
    contradicts a decision here adds a row to [[#rev-2026-11-29]]. Answered on 2.1.304 and
    kept: `$.state` and `$.session.id()` are shared with subagents; `/clear` raises
    `session.end` reason `clear`, no `session.start`, a new id, live timers and a wiped
    `$.state` (d1, d17); a same-named MCP server makes `$.tool.register` throw (d13). Routing
    is by the SESSION's root, not an agent's cwd: an agent working in a littlebig clone reaches
    the session's store, as `scripts/rmx-master` does today, and what it may call stays its
    `tools:` list and the units keyed on `who: subagent`; 24.8 renames the tools in both.
    {#r12}
13. **R13 — tests (`claude plugin test mod`).** `mod/tests/*.test.ts` drive the hooks with the
    engine's `$` and answer the `$` ops beneath the plugin (`http.fetch`, `process.run`,
    `store.*`, `env.get` are op events) with recorded host bodies; `mock.clock` advances the tick.
    {#r13}
14. **R14 — `userConfig` (d14).** `health_interval_s` 15, `status_line` (picker: full / compact
    / off), `outbox_max_entries` 2000. Validated by `claude plugin validate`; a test runs with
    a non-default value and sees it used. {#r14}
15. **R15 — timers.** The health tick runs on `$.clock.every` started in `session.start` (it outlives the dispatch, is cancelled on reload and at `session.end` except reason `clear`,
    d1, where batch 2 shows it survives). No hook sleeps: a sleep spends the hook budget. {#r15}
16. **R16 — re-seed after `/clear` (d17).** Every hook and the tick compare `$.session.id()` with
    the last seen id; on a change: reset per-session module state, re-seed `rmx.focus` and
    `rmx.health` from the store, and restart the per-session prompt counter (24.6 R1). Two things are NOT per-session and are never reset or rewritten here:
    the set of tools registered in the engine (PROCESS-scoped: registration happened once at
    `session.start` and the tools stay registered across `/clear`; only R11's collision path leaves
    it empty), and queued outbox entries, which keep the session they were recorded under (only
    NEW entries take the new id), so an old session's STM events are never attributed to the new
    one. {#r16}

## Acceptance criteria {#acceptance}

1. **AC-1 (R2, d3).** Handshake test: a discovery answer whose `verb_hashes` differ for one model
   verb registers every other tool, not that one, toasts once, and the status line shows
   `schema: 1 skipped`; equal hashes and a different version register all and show `vX≠vY`.
   `$.tool.register` calls all resolve before `session.start`'s `next(e)`. {#ac-1}
2. **AC-2 (d2).** Hub fetch rejected (absent) → the walk over a mocked `fs` finds
   `a/.refmatrix/identity.json` from `a/b/c` and not `~/.refmatrix`; the
   `discovery_cases.ts` table passes. {#ac-2}
3. **AC-3 (R3, d1).** A tool call made after a mocked `/clear` (`session.end` reason `clear`, then
   a new `$.session.id()` value) sends the NEW session; a subagent call carries `agent_id`. {#ac-3}
4. **AC-4 (R4, d5).** Fetch rejections from the probe table: missing → one `process.run` with the
   identity's `rmx_bin` and `["verb", "run", name, "--session", ...]`; refused / reset / timeout →
   `TransportBusy`, ZERO `process.run`; too-long → undialable, zero spawns; `rmx_bin: null` → an
   error result naming `identity.json`. {#ac-4}
5. **AC-5 (R6, R7).** Over a mocked clock: pid 10 → 11 with no `stopped_at` raises the fast-exit
   toast; three changes in 5 min raise crash-loop; the status line text matches R7 for up / busy /
   absent / skew / hub down. {#ac-5}
6. **AC-6 (R8, d9-d11).** An engine write that fails absent + spawn-failed is enqueued with a key;
   the next tick with the daemon up replays it once with that key and it leaves the outbox; a
   model tool write in the same state returns an error result and enqueues nothing; filling
   past 2,000 entries drops the oldest with a toast and a transcript line each time. A replay
   answered 425 `InFlight` stays queued and is retried; one answered `NotConfirmed` is dropped
   with one toast and one line, and the entries behind it replay in the SAME pass; an entry 3
   days + 1 minute old is dropped unsent with the same notices; a busy answer stops the pass.
   {#ac-6}
7. **AC-7 (R2, the agent map).** A mocked `agent.spawn` whose `next` answers `{ agentId: "a1" }`
   for `subagentType: "ch-implementer"` makes the next `tool.check` envelope for `a1` carry
   that type; the hook returns `next`'s answer unchanged. {#ac-7}
8. **AC-8 (R11, d13).** In a scratch project whose `.mcp.json` names a server `refmatrix`: the
   mod's tools register, both tool sets are listed, and a call to each reaches its own server.
   With a server named `rmx` instead: `$.tool.register` throws, the rest of `session.start`
   still runs (the status line is set, the health tick fires), the status names it, and calls
   to that server's tools reach it (its log shows the `tools/call`s). The second case also
   runs under `claude plugin test` with the register op answered by the probe's exact throw.
   {#ac-8}
9. **AC-9 (R12).** Rows 17, 21, 23 and 24 of [[plan-24-mod-transport#reprobe]] hold results, with
   their records under `eval/mod_probe/`. {#ac-9}
10. **AC-10 (R1).** A hook forced to throw (a mocked `http.fetch` that throws a non-Error) leaves a
    transcript line naming the event, and the tool call still answers with an error result. {#ac-10}
11. **AC-11 (R14, R15).** With `options.health_interval_s = 5`, the mocked clock shows a tick
    every 5 s; after `session.end` reason `exit` no timer fires. {#ac-11}
12. **AC-12 (R1, d1 — r2 b1).** Simulated `/clear`: `session.end` reason `clear`, then
    `$.session.id()` answers a new id. The mocked clock still fires the health tick, the next
    `rmx_store_identity` request carries the NEW session, 24.6's
    `RMX_MOD_LIVE` was set within the last 15 s, and `$.state` `health` / `focus` and NEW outbox
    entries are keyed to the new id. Because `/clear` WIPES `$.state` (batch 2 #p8), the simulation also
    resets every `rmx.*` value to version 0; after the next tick they are re-seeded from the
    store (R16). After the simulated clear, a model call to a tool registered before it is still
    answered by the mod (not passed to `next(e)`), and an outbox entry queued before the clear is
    replayed with its ORIGINAL session while one queued after carries the new id. {#ac-12}
13. **AC-13 (d4 — r2 b2).** Through `$.tool.call` on the mod's context tool (`mcp__rmx__context` under 24.4 d4) with `{ ref:
    "x" }`, under `claude plugin test`, with `http.fetch` answered by a recorded 24.2 body holding a
    real verb dict: the call resolves with `text` equal to `JSON.stringify(dict)` and no engine
    refusal; with a recorded 422 body it resolves `isError: true` with `"VerbError: …"`. If the
    engine refuses a hook's `isError` answer, the test records it and d4 falls back to the string
    `"error: <type>: <message>"` with a revision row. {#ac-13}
14. **AC-14 (R3, d16).** Every request the tests record carries `deadline_s ≤ 25`; a
    `rmx_graph(action="recall")` tool call sends `mode: "submit"`, then polls `rmx_job` until a
    `done` answer and returns its result as the tool's string; a mocked fetch rejected with the
    probe's `aborted: no complete answer within 30000ms` is reported busy (write: "not confirmed").
    `modgen`'s computed modes equal R3's table for 3.7's registry. {#ac-14}

## Test strategy {#test-strategy}

TypeScript tests under `mod/tests/` (`handshake`, `routing`, `health`, `outbox`, `config`,
`clear`, `result_shape`), run by `claude plugin test mod` from `tests/test_mod_gates.py` (24.4
R7). Host bodies come from recorded 24.2 / 24.3 responses committed under
`mod/tests/fixtures/`, produced by the Python suites. The op answers beneath the plugin and
`mock.clock` are doubles of the host, registered in `workflow/test_mock_registry.md`. Probes
run in a scratch project with `--plugin-dir`, never against this repo's live store or
settings. Each test is seen failing first (L355 (c)). {#test-strategy-body}

## Files to modify {#files}

| file | change |
|---|---|
| `mod/src/index.ts` | `register`, hook wiring (R1) |
| `mod/src/handshake.ts`, `mod/src/discovery.ts`, `mod/src/route.ts` | R2, R3, R4, R11 |
| `mod/src/health.ts`, `mod/src/status.ts`, `mod/src/agents.ts` | R6, R7, the agent map (R2) |
| `mod/src/outbox.ts` | R8 |
| `mod/types/index.d.ts`, `mod/.claude-plugin/plugin.json` | the `PluginState` contract, `"types"`, `version` (R5), `userConfig` (R14) |
| `mod/tests/*.test.ts`, `mod/tests/fixtures/` | AC-1..AC-13 |
| `workflow/test_mock_registry.md` | the TS op answers beneath the plugin (`http.fetch`, `process.run`, `store.*`, `env.get`) and `mock.clock`, each classified (r2 m3) |
| `eval/mod_probe/` | R12's records |

## Revision 2026-11-29 (the plan-24 freshness revision) {#rev-2026-11-29}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]

Revisions r2 to r5 are folded into the text above (timers surviving `/clear`, string tool
results, `deadline_s ≤ 25` with submit-then-poll, the collision rule, the re-seed, the
process-scoped tool set). Their tables are at master `0044a4e3`. {#rev-earlier}

| point | state at `0044a4e3` | change |
|---|---|---|
| the pane and the bus wake (d12, R9, R10, AC-7, `bus_wake`) | A1 (c) is post-mod; the wake serves a messaging design not yet made | moved to the mod work (L361, Q137) |
| `userConfig` repeating hook arguments (`recall_k` 5 against the generated 12) | the arguments are generated and the flags are recorded per project | d14, R14 |
| outbox keys, 425 `InFlight`, terminal `NotConfirmed` (d10, AC-6, AC-15) | 24.2 builds the key table (L361, Q136 = b) | kept as in r5; AC-15 is folded into AC-6 |
| the plugin's name and the `$.state` keys | the plugin is `rmx` (L361, Q133); nothing keeps the old names (plan D9) | d6, d13, R1, R11, AC-8: `rmx.*` keys, `mcp__rmx__…` tools, no collision with the `refmatrix` MCP server |
| `refmatrix.injected` / `delivered` in the `$.state` contract | cut from 24.6 | d6 |
| the agent type for `who: agent:<type>` units | tool events carry `agentId` only (re-probe row 11) | R2's agent map; AC-7 |
| teammates; an agent whose cwd is a clone; `e.agentId` against the envelope's `agent_id` | teammates are unprobed and the operating model runs on them (re-probe row 24); the two ids are the same string (row 25) | R12 |
| the loader's form rule | found on 2.1.332 | R1 |
