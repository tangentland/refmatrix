---
gmd: "0.1"
id: task-24.5-mod-core
title: "Task 24.5: the mod core — a session.start handshake (discovery, identity, version and per-verb schema check), the store's tools registered in the engine, absent spawns the project's rmx while busy never does, a status line and toasts, with every failure said"
tags: [task, plan-24, mod, session, handshake, status-line, outbox, state]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-12-04
---

# Task 24.5: the mod core {#root}

> Plan: [plan-24-mod-transport](../plan-24-mod-transport.md)
> Status: Approved by the user 2026-11-30 (L365); revised for build 2026-12-04 (L476,
> [[#rev-2026-12-04]]: L443's carried items folded, every cited name checked against 0.91.0,
> the RED list). The user's answers are applied (L361: Q136, Q137).
> Open: re-probe rows 17, 21, 23 and 24 (R12; the lead's, read before this task merges); the
> questions in [[#rev-questions]]. Spec written 2026-10-20; amended 2026-11-29
> ([[#rev-2026-11-29]]); the r5 text is at master `0044a4e3`.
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
| d2 | Discovery, in `discovery.store_for_cwd`'s order (24.3 d10). (1) `$.env.get("REFMATRIX_ROOT")`, when set and non-empty, IS the store (`discovery.env_root`): its `identity.json` is read with `$.fs.read` and its state comes from the first `rmx_store_identity`; the hub is not asked, because `rmx_discover` runs in the hub's process and cannot see the session's environment. (2) Else the hub's `rmx_discover(cwd = $.session.root())`. (3) Hub down: walk `$.session.root()` and its ancestors with `$.fs.stat` for the nearest `.refmatrix` DIRECTORY that is not the global root (`RMX_HOME`, else `$HOME/.refmatrix`), then `$.fs.read` its `identity.json` (missing: identity null). The walk has no `~/.claude/projects/<slug>/` branch (it needs the hub's store list), so a session rooted there with the hub down has no store and says so. Parity: `DISCOVERY_CASES` | D5's hub-down source; the only discovery logic in TS is that walk |
| d3 | Per tool: tool `<t>` serves verb `rmx_<t>` (24.4 d4). Register it when `VERB_HASHES["rmx_<t>"] == identity.verb_hashes["rmx_<t>"]`, the STORE's identity for every tool, hub-tier ones included (discovery carries only the hub's all-verb `hub.verb_schema_hash`; a hub on another build answers each call 409 `SchemaMismatch` through `X-Rmx-Schema`, and the status shows `hub vX≠vY`: [[#rev-questions]] q2); otherwise skip it and say so (toast + status `schema: N skipped`); a version difference with equal hashes registers and shows `vX≠vY`. Identity null (no `identity.json`): no tools, and the status says so (q7) | D5: never serve a mismatched schema silently; equal schemas across versions are safe |
| d4 | A tool result is a STRING: `{ result: JSON.stringify(dict) }`, the text the `refmatrix` MCP server returns today; a verb error is `{ isError: true, result: "<type>: <message>" }`. The host's envelope `warnings` (`client.ts` `onMeta`, L443 a7; ADR 0008 #key-loud) are never dropped: each is one `$.ui.log` line, and on a model tool call they follow the JSON in the tool's string (q3) | the engine validates a hook's answer against the tool's output shape and refused an object ("expected string, received object", [[plan-24-mod-transport#probes]], r2 b2); `deny` means a refusal and is logged as one |
| d5 | Absent (the twin's `TransportAbsent`: ENOENT or ECONNREFUSED on THIS store's socket) → `$.process.run([rmx_bin, "verb", "run", <verb>, "--session", s, "--json"], { stdin, cwd: project_root, timeoutMs })`, stdin `{"args": …}` plus `idempotency_key` for a keyed write and never `mode` (the in-process path refuses a submit: 424 `VerbAbsentError`); busy / undialable → the typed error, never a spawn. `rmx_bin` is the discover answer's (the identity's, else the store's launchd plist: 24.3 d12), the identity file's when the hub is down; null → an error naming `identity.json`, and the answer's `rmx_bin_error` when it has one | D4; the spawned CLI re-classifies the daemon itself (24.2 R11), so the mod never decides "absent" alone and never opens a store |
| d6 | `$.state` contract `rmx.{focus, health}` in `mod/types/index.d.ts`. No delivered or injected set lives there (24.6 d3) | a render subscription redraws the status line on `set`; the state is a projection of the store |
| d7 | NEITHER `$.state` NOR `$.store` is a system of record for memory or STM: the daemon's store and the GMD memory files stay authoritative | a crash or a worker loss drops `$.state`; the CLI, subagents, the shell fallback and save-state all read the ring from the store |
| d8 | `$.store` keys: `discovery:<cwd>` (a CACHE of discovery: socket, identity hash, version, last-seen; invalidated on any mismatch with the live answer), `settings`, `outbox` | cross-session, per plugin, JSON, 4 MiB total: fit for a cache and a small queue, not for data |
| d9 | The outbox holds ENGINE-surface writes only (24.6's observe events, sync enqueues) that failed twice (absent AND the spawn failed); a model tool's write returns the error to the model instead | the model must know a write did not land |
| d10 | Outbox entries carry an idempotency key (`sha256(verb, args, session, first-attempt ts)`) and replay FIFO at `session.start` and on the health tick that sees the daemon up. A replay answered busy or 425 `InFlight` (after `client.ts`'s one retry: L443 a12) stops the pass and is retried next tick; a replay answered `NotConfirmed` is TERMINAL: the entry is dropped with a toast and a transcript line and the pass goes on. An entry older than 3 days is dropped unsent, loudly (the host keeps keys 7 days) | at-least-once delivery with the host's at-most-once apply (24.2 d10; L361, Q136 = b) |
| d11 | Outbox overflow drops the OLDEST entry and raises a toast, a transcript line and a status count every time; nothing is dropped silently | a client queue with a hard cap cannot "demote, never lose", so the loss is made loud |
| d12 | (moved) The pane and the bus wake are the mod work's, with A1 (c) | L361 (Q137); [[plan-24-mod-transport#mod-work]] |
| d13 | The plugin is named `rmx`, so its tools are `mcp__rmx__…` and do not collide with the `refmatrix` MCP server: until 24.8 removes that server from `.mcp.json`, a session offers both tool sets and the mod serves only its own. Every `$.tool.register` is still wrapped in `try`: a session that does have an MCP server named `rmx` makes it throw (batch 2 #p7), and the throw must not skip the rest of `session.start`; the mod then registers nothing further, says so once, and passes `mcp__rmx__*` calls on with `next(e)` | L361 (Q133); a plugin's `tool.call` hook intercepts `mcp__<name>__*` calls even for tools it never registered |
| d16 | Every SYNCHRONOUS request and every `rmx_job` poll carries `deadline_s = min(deadlineS ?? 25, 25)`; a submit carries the JOB's deadline: the call's `timeout` argument, else the declared bound, the field omitted when that is `None` (the host's 600, `SUBMIT_DEADLINE_S`) (L443 B2). A (verb, action) whose declared timeout is over 25 s, or `None`, runs SUBMIT-THEN-POLL (24.2 R13: `mode: "submit"` → a job id; `rmx_job(job_id, wait_s ≤ 20)` until done), each fetch under 25 s. `modgen` computes the mode into `ROUTES[verb].modes` per action from the verb's declared `@verb(timeouts=…)` (24.2a R13; ADR 0008 #submit-computed), and `client.ts` looks it up in `_declared_timeout`'s order (a truthy flag argument naming an entry, then the action, then `"*"`; L443), so a new long action cannot be served synchronously by accident. The hub never gets a submit (it has no job lane). Every submitted write carries an idempotency key, and a write job lost to a restart is re-submitted once with the same key (24.4 `client.ts`) | the engine aborts every `$.http.fetch` at 30 s (batch 2 #p5); a synchronous 60-180 s verb would always fail (r3); a 25 s cap on a submit would cut every job at 25 s (L443 B2) |
| d17 | After `/clear` (no `session.start`, `$.state` wiped, timers alive: batch 2 #p8) the mod detects the new session by a `$.session.id()` change on the next tick or hook and RE-SEEDS `rmx.focus` / `rmx.health` from the store (`rmx_store_identity`, `rmx_focus(context)`) | the state is a projection; the store holds the truth, so re-seeding loses nothing (r3) |
| d14 | `userConfig` holds mod-only knobs: `health_interval_s`, `status_line`, `outbox_max_entries`. Every hook argument comes from the generated `hookargs.ts` and the project's recorded flags in `.claude/rmx-hooks.json`, read at the handshake (24.4 R1, 24.6 d2) | one source per value; `--check` re-renders from the recorded flags |

## Requirements {#requirements}

1. **R1 — module shape.** `mod/src/index.ts` (the module `mod/hooks/hooks.json` names,
   `../src/index.ts`) exports `register: Register`; hooks: `session.start`
   (handshake), `session.end` (reason `clear`: re-key timers, `health` and 24.6's
   marker to the new `$.session.id()` and reset per-session state; any other reason: stop timers,
   clear `health`), `tool.call` with one matcher per
   generated tool (`{ tool: "mcp__rmx__<tool>" }`, 24.4 d4, registered at load for every `TOOLS`
   entry; the handler serves only the session's registered set, R11), and `agent.spawn` for the
   agent map (R2). Each `on("<event>", hook)` call names its event literally (24.4 R1);
   `claude plugin validate` decides whether a matcher computed in a loop loads, and if it does
   not, one unfiltered `tool.call` hook with R11's name check replaces the matchers. Every hook body runs in a `try` whose `catch` writes `$.ui.log(<plugin>: <event>:
   <type>: <message>)` (transcript and debug log, G6) and then continues the chain (`next(e)`)
   where the event allows; a guard-free observer never blocks the user's work. {#r1}
2. **R2 — the handshake, awaited in `session.start`.** (0) FIRST, synchronously, before any
   await: the stand-down marker of 24.6 d8 is set (`RMX_MOD_LIVE`, `RMX_MOD_EVENTS`) and its own
   10 s timer started. 24.5 builds the marker with `RMX_MOD_EVENTS` EMPTY: no class moves, and no
   shell entry carries the guard, until 24.6 adds its classes; (a) `$.session.root()`; (b)
   discovery per d2 (the hub socket is `$.env.get("RMX_HOME")` + `/hub-http.sock`, else
   `$.env.get("HOME")` + `/.refmatrix/hub-http.sock`, as `hub.hub_http_sock_path`); (c) identity:
   the answer's `identity` (the file verbatim) or the file read per d2; `verb_hashes`, `version`,
   `http_socket`, `http_error` and `rmx_bin` are its fields; (d) compare per d3; (e) `await $.tool.register` for
   each passing model tool (`isDeferred` from `TOOLS`) BEFORE `next(e)` resolves, so they are
   listed by turn one; (f) write `health`; (g) start the health tick (`$.clock.every`,
   which outlives the dispatch); (h) replay the outbox; (i) read the project's recorded hook
   flags from `<root>/.claude/rmx-hooks.json` and its prefilter sidecar
   `<root>/.claude/rmx-instructions.prefilter` (L443 a5): the `<event>\t<ERE>` lines
   `instructions.render_sidecar` writes, parsed back to a `PrefilterTable` (the ERE is the
   event's literals joined by `|`, each special escaped with `\`; an empty pattern is `[]`, every
   envelope) and held in module memory for 24.6's `prefilterFires(event, raw, table)`; no sidecar
   is `{}`, no tool-event delivery; an unparseable line is q4. **The agent map:** the `agent.spawn` hook passes
   the event on unchanged and records `agentId → subagentType` from `next`'s answer in module
   memory (`mod/src/agents.ts`, read by `agentTypeOf(agentId)`); 24.6 R6 reads it, because tool events carry no agent type
   ([[plan-24-mod-transport#reprobe]] row 11). An agent missing from the map sends no type. The map holds whatever
   name the engine gives: `ch-<role>` today, `rmx:<role>` once the mod work registers the
   agents (plan D11). No
   store for the root → no tools, status `rmx: no store here`, nothing else. Each failed step is a
   line naming the step. {#r2}
3. **R3 — routing a tool call.** A call to `mcp__rmx__<t>` serves verb `rmx_<t>` (24.4 d4). The
   target is `{ socketPath, tier }` (L443; `client.ts` `Target`): `ROUTES[verb].tier` `store` →
   the store's `http_socket`; `hub` → the hub's `hub-http.sock`; `both` → the hub when the call's
   `scope` is `global`, or when the verb has no `scope` parameter and its non-null `hubActions`
   names the action (`rmx_canon` find; q1); else the store. A `project` / `root` argument naming another store re-runs discovery for it (cached
   per d8) and targets that store's socket. `session` is always `await $.session.id()`; `caller`
   carries `agent_id` from `e.agentId` (a subagent's call). `deadlineS` is the call's `timeout`
   argument when it is a number, and `client.ts` clamps it per d16; no client race (24.4 d7). The
   modes are generated output (`ROUTES[verb].modes`, d16); read at 0.91.0, after L446 (no
   `store_clamped`; the four verbs below declare what they take): {#r3}

   | verb / action | declared | mode on the store |
   |---|---|---|
   | `rmx_graph` recall, dense / timeline / every other action | 180 / 60 / 10 s | submit / submit / sync |
   | `rmx_session`, every action | 60 s | submit |
   | `rmx_canon` link / find / siblings | 60 s / `None` / 25 s | submit / submit (the hub serves it clamped: q1) / sync |
   | `rmx_curate`, every action (forget 600 s, 3.7 R-RM5) | 60 s | submit |
   | `rmx_memory` brief, get, list, promote, search | 10 s | sync |
   | `rmx_memory` every other action / `compile: true` | 120 / 600 s | submit on the STORE; with `scope="global"` the hub serves add, forget, link, recall, retag within 25 s (`hubClamped`) and refuses the rest 422 `HubJobUnsupported` (24.3 d14) |
   | `rmx_memory_add` | 30 s | submit on the store (the hub clamps it) |
   | `rmx_memory_compile` (status: 10 s, sync) | 600 s | submit |
   | `rmx_change_subject` | 30 s | submit |
   | `rmx_matrix`, `rmx_rules_check` | 60 s | submit |
   | `rmx_derive_denotes` | 600 s | submit |
   | `rmx_save_state` | `None` | submit |
   | `rmx_focus` summarize / every other action | 60 s / ≤ 25 s | submit / sync |
   | `rmx_sync` (engine) flush, flush-async / flush-wait / enqueue | 60 / 600 / 25 s | submit / submit / sync |
   | `rmx_context`, `rmx_query`, `rmx_memory_recall` | 25 s (L446) | sync |
   | `rmx_ingest` | 10 s (L446) | sync; it answers a job id, `rmx_ingest_status` polls |
   | every other verb / action (bus, where / search / locate, notes, discovery, identity, `rmx_job`) | ≤ 25 s | sync |

   The D4 spawn path (`rmx verb run`) is not a fetch: it runs the verb synchronously in its own
   process with `timeoutMs` = the call's `timeout`, else the declared bound for the action, at
   most `$.process.run`'s cap (10 min since r3; no probe record holds it: q5).
4. **R4 — absent, busy, undialable (d5).** A fetch rejection's class is the twin's
   (`mod/src/transport.ts`, 24.4 R3): ENOENT and ECONNREFUSED → `TransportAbsent` → the spawn;
   ENAMETOOLONG → `TransportUndialable`; the engine's 30 s abort, any other errno and a non-JSON
   body → `TransportBusy` (a write: "not confirmed … may still complete"); never a spawn for the
   last two. The rejections the tests feed are `TRANSPORT_CASES`' `ts.rejection` cells: the
   probe's strings with three edits and no other, the plugin, the URL and the socket path
   (L443 B3), re-copied under the same three edits when re-probe row 21's record replaces
   `eval/mod_probe/fetch_rejections.json`. A spawn's answer is typed as an HTTP answer is, by its
   stdout body's `error.type` through `ERROR_BY_TYPE` (`--json` prints the host's body; by type,
   never by status), so `NotConfirmed` (terminal in the outbox, d10) and `VerbBusyError`
   (retried) stay apart although both exit 3. Only when stdout is not the host's JSON does the
   exit code decide: 2 → `VerbArgsError`, 3 → `VerbBusyError`, 4 → `VerbAbsentError`, 5 →
   `VerbError`, other → `HostError` with stderr's first line. A spawn timeout is `TransportBusy`
   (a write: not confirmed). {#r4}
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
   v0.91.0 | focus: <subject> | q:<depth>` plus, only when present, `vX≠vY`, `hub vX≠vY`,
   `schema: N skipped`, `outbox:N`, `hub↓`, `http: <error>`. Busy shows `◐busy`, absent
   `○absent`. {#r7}
8. **R8 — the outbox (d9-d11).** `mod/src/outbox.ts`: `enqueue`, `replay`, `count`; stored under
   `$.store` `outbox` as a list; size checked as JSON length before each `set`; overflow per d11;
   replay sends `idempotencyKey` (24.2 R8). 24.5 makes no engine write of its own: `enqueue` is
   reached through `engineWrite($, verb, args)` (`mod/src/route.ts`), the one call 24.6's observe
   and sync writes make. `NotConfirmed` extends `VerbBusyError` in `errors.ts`, so the replay
   tests for it first. {#r8}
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
    contradicts a decision here adds a row to [[#rev-2026-12-04]] ([[#rev-reprobe]] says what
    each could change). Answered on 2.1.304 and
    kept: `$.state` and `$.session.id()` are shared with subagents; `/clear` raises
    `session.end` reason `clear`, no `session.start`, a new id, live timers and a wiped
    `$.state` (d1, d17); a same-named MCP server makes `$.tool.register` throw (d13). Routing
    is by the SESSION's root, not an agent's cwd: an agent working in a littlebig clone reaches
    the session's store, as `scripts/rmx-master` does today, and what it may call stays its
    `tools:` list and the units keyed on `who: subagent`; 24.8 renames the tools in both.
    {#r12}
13. **R13 — tests (`claude plugin test mod`).** `mod/tests/*.test.ts` drive the hooks through the
    module's `register` as the kit loads it (`claude-code/testing`: `test`, `describe`, `expect`,
    `mock`, `tier`; a test gets `(world, on)`, red-244's probe on 2.1.333) and answer the `$` ops
    beneath the plugin (`http.fetch`, `process.run`, `store.*`, `env.get`, `fs.*` are op events)
    with recorded host bodies; `mock.clock` advances the tick. A test that needs a 24.5 module
    beyond `index.ts` imports it inside the test (`await import(…)`), so a missing module fails
    that test alone. The bodies are recorded from a REAL host by the suites that own it
    (`tests/test_verb_host_http.py`, `tests/test_hub_http.py`) into `mod/tests/fixtures/`, and
    each suite checks its committed fixture against a fresh recording (volatile fields
    normalised), so a host change cannot leave the TS tests on a stale body. {#r13}
14. **R14 — `userConfig` (d14).** `health_interval_s` 15, `status_line` (picker: full / compact
    / off), `outbox_max_entries` 2000. Validated by `claude plugin validate`; a test runs with
    a non-default value and sees it used. {#r14}
15. **R15 — timers.** The health tick runs on `$.clock.every` started in `session.start` (it outlives the dispatch, is cancelled on reload and at `session.end` except reason `clear`,
    d1, where batch 2 shows it survives). No hook sleeps: a sleep spends the hook budget. The
    one wait is `client.ts`'s 425 retry, `$.clock.sleep(Retry-After)` (at most 5 s; a `$` call,
    during which the hook budget pauses: batch 2 #p5). {#r15}
16. **R16 — re-seed after `/clear` (d17).** Every hook and the tick compare `$.session.id()` with
    the last seen id; on a change: reset per-session module state, re-seed `rmx.focus` and
    `rmx.health` from the store, and restart the per-session prompt counter (24.6 R1). Two things are NOT per-session and are never reset or rewritten here:
    the set of tools registered in the engine (PROCESS-scoped: registration happened once at
    `session.start` and the tools stay registered across `/clear`; only R11's collision path leaves
    it empty), and queued outbox entries, which keep the session they were recorded under (only
    NEW entries take the new id), so an old session's STM events are never attributed to the new
    one. {#r16}

## Acceptance criteria {#acceptance}

1. **AC-1 (R2, d3).** Handshake test: a discovery answer whose `identity.verb_hashes` differ for
   one model verb registers the other 39 tools, not that one, toasts once, and the status line
   shows `schema: 1 skipped`; equal hashes and a different version register all 40 and show
   `vX≠vY`. `$.tool.register` calls all resolve before `session.start`'s `next(e)`. {#ac-1}
2. **AC-2 (d2).** Hub fetch rejected (absent) → the walk over the kit's `fs` ops (answered from
   the case rows, or a real scratch tree where the kit reads the disk) finds `a/.refmatrix` from
   `a/b/c` and not the global root; every `DISCOVERY_CASES` row passes, `env_root_wins`
   (`REFMATRIX_ROOT` set) included. {#ac-2}
3. **AC-3 (R3, d1).** A tool call made after a mocked `/clear` (`session.end` reason `clear`, then
   a new `$.session.id()` value) sends the NEW session; a subagent call carries `agent_id`. {#ac-3}
4. **AC-4 (R4, d5).** Rejections from `TRANSPORT_CASES`: missing and refused → one `process.run`
   with the identity's `rmx_bin` and `["verb", "run", <verb>, "--session", <s>, "--json"]`,
   stdin `{"args": …}` with no `mode`; an engine abort, a reset (an unknown errno) and a non-JSON
   body → `TransportBusy`, ZERO `process.run`; too-long → `TransportUndialable`, zero spawns;
   `rmx_bin: null` → an error result naming `identity.json` (and `rmx_bin_error` when the answer
   has one). A spawn whose stdout body is `NotConfirmed` and whose exit is 3 is `NotConfirmed`,
   not `VerbBusyError`; exit 9 with stdout that is not JSON is `HostError` naming stderr's first
   line. {#ac-4}
5. **AC-5 (R6, R7).** Over a mocked clock: pid 10 → 11 with no `stopped_at` raises the fast-exit
   toast; three changes in 5 min raise crash-loop; the status line text matches R7 for up / busy /
   absent / skew / hub down. {#ac-5}
6. **AC-6 (R8, d9-d11).** An engine write (`engineWrite`) that fails absent + spawn-failed is enqueued with a key;
   the next tick with the daemon up replays it once with that key and it leaves the outbox; a
   model tool write in the same state returns an error result and enqueues nothing; filling
   past 2,000 entries drops the oldest with a toast and a transcript line each time. A replay
   answered 425 `InFlight` stays queued and is retried; one answered `NotConfirmed` is dropped
   with one toast and one line, and the entries behind it replay in the SAME pass; an entry 3
   days + 1 minute old is dropped unsent with the same notices; a busy answer stops the pass.
   {#ac-6}
7. **AC-7 (R2, the agent map).** A mocked `agent.spawn` whose `next` answers `{ agentId: "a1" }`
   for `subagentType: "ch-builder"` makes `agentTypeOf("a1")` (the read 24.6 R6's `tool.check`
   envelope uses) answer `ch-builder`; the hook returns `next`'s answer unchanged. {#ac-7}
8. **AC-8 (R11, d13).** In a scratch project whose `.mcp.json` names a server `refmatrix`: the
   mod's tools register, both tool sets are listed, and a call to each reaches its own server.
   With a server named `rmx` instead: `$.tool.register` throws, the rest of `session.start`
   still runs (the status line is set, the health tick fires), the status names it, and calls
   to that server's tools reach it (its log shows the `tools/call`s). The second case also
   runs under `claude plugin test` with the register op answered by the probe's exact throw
   (batch 2 #p7, its plugin name replaced). The headless half is a probe record (q6).
   {#ac-8}
9. **AC-9 (R12).** Rows 17, 21, 23 and 24 of [[plan-24-mod-transport#reprobe]] hold results, with
   their records under `eval/mod_probe/`. {#ac-9}
10. **AC-10 (R1).** A hook forced to throw — `$.session.id()` rejecting with a non-Error inside a
    tool call, a `$` op `client.ts` does not wrap (a fetch rejection never reaches R1's catch: the
    twin classifies it) — leaves a transcript line naming the event, and the tool call still
    answers with an error result. {#ac-10}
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
14. **AC-14 (R3, d16).** Every synchronous request and every `rmx_job` poll the tests record
    carries `deadline_s ≤ 25`, and a submit carries the job's deadline (`rmx_graph` recall: 180)
    (L443 B2); a `rmx_graph(action="recall")` tool call sends `mode: "submit"`, then polls
    `rmx_job` until a `done` answer and returns its result as the tool's string; a mocked fetch
    rejected with the probe's `aborted: no complete answer within 30000ms` is reported busy
    (write: "not confirmed"). `modgen`'s computed modes equal R3's table:
    `tests/test_modgen.py::test_route_modes_match_24_5_r3s_table` (24.4, green at 0.91.0). {#ac-14}

## Test strategy {#test-strategy}

TypeScript tests under `mod/tests/` (`handshake`, `routing`, `health`, `outbox`, `config`,
`clear`, `result_shape`, and `prefilter` extended), run by `claude plugin test mod` from
`tests/test_mod_gates.py` (24.4 R7), whose `TS_TEST_FILES` names them; a run that includes it is
a local-lane run (`scripts/lane-local.sh`, L443 a10), never the mini. Host bodies come from
recorded 24.2 / 24.3 responses committed under
`mod/tests/fixtures/`, produced by the Python suites (R13). The op answers beneath the plugin and
`mock.clock` are doubles of the host, registered in `workflow/test_mock_registry.md`. Probes
run in a scratch project with `--plugin-dir`, never against this repo's live store or
settings. Each test is seen failing first (L355 (c)); the list is [[#red-list]].
{#test-strategy-body}

## Files to modify {#files}

| file | change |
|---|---|
| `mod/src/index.ts` | `register`, hook wiring (R1) |
| `mod/src/handshake.ts`, `mod/src/discovery.ts`, `mod/src/route.ts` | R2, R3, R4, R11; `engineWrite` (R8) |
| `mod/src/sidecar.ts` | R2 (i): the project's prefilter sidecar parsed to a `PrefilterTable` |
| `mod/src/health.ts`, `mod/src/status.ts`, `mod/src/agents.ts` | R6, R7, the agent map (R2) |
| `mod/src/outbox.ts` | R8 |
| `mod/types/index.d.ts`, `mod/.claude-plugin/plugin.json` | the `PluginState` contract, `"types"`, `version` (R5), `userConfig` (R14) |
| `mod/tests/*.test.ts`, `mod/tests/fixtures/` | AC-1..AC-14 (AC-9's records are the lead's) |
| `tests/test_verb_host_http.py`, `tests/test_hub_http.py`, `tests/test_modgen.py` | the recorded host bodies and the sidecar cases, each checked against a fresh recording (R13) |
| `tests/test_mod_gates.py` | `TS_TEST_FILES` gains this task's files; the manifest's `types` and `userConfig` (R5, R14) |
| `workflow/test_mock_registry.md` | the TS op answers beneath the plugin (`http.fetch`, `process.run`, `store.*`, `env.get`, `fs.*`) and `mock.clock`, each classified (r2 m3) |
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

## Revision 2026-12-04 (for build: L443, 0.91.0, the RED list) {#rev-2026-12-04}

rel: derives-from -> [[ledger-rulings#rulings]]
rel: depends-on -> [[impl-task-24.4-generated-mod-surface#open]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#submit-computed]]
rel: depends-on -> [[refmatrix/adr-0008-two-tier-verb-host#key-loud]]

L476 resumes plan-24 at this task. The rows below are what changed in the text above: L443's
clauses carried to 24.5 (arch-244's answers, `task-24.4-spec-answers.md` on branch `arch-244`
`c42d00e2`), L446's measurement, and every name, file, field and error this spec cites, checked
with `rg -n` over `src/` and `mod/` at `93762f65` (0.91.0). A row marked ARCH-DRIFT is in another
owner's text and is not edited here. {#rev-lead}

| # | kind | point | at 0.91.0 | change |
|---|---|---|---|---|
| 1 | L443 B2 | d16, AC-14: "every request carries `deadline_s ≤ 25`" | `client.ts:123,155` send `min(deadlineS ?? 25, 25)` on a sync request and a poll; `:164-166` send the job's bound on a submit | d16 and AC-14 read "every synchronous request and every poll"; a submit carries the job's deadline |
| 2 | L443 B3 | R4: the probe strings the tests feed | `transport_cases.ts` cells name `http://rmx/v1/verbs/rmx_context` and `/tmp/rmx-case/…`; the record names `http://rmx/probe?case=a` | R4: three edits and no other (plugin, URL, socket path); row 21's re-record is re-copied the same way |
| 3 | ARCH-DRIFT | 24.4 R4 still says "the replacement is the only edit" (plugin and path) | L443 B3 adds the URL | the lead's edit to 24.4 (merged); not made here |
| 4 | L443 a5 | the prefilter's source | `prefilter.ts:570` `prefilterFires(event, raw, table = PREFILTER)`; `instructions.py:2330` `SIDECAR_REL`; `:2460` `render_sidecar` writes `<event>\t<ERE>` | R2 (i): the sidecar read and parsed at the handshake (`mod/src/sidecar.ts`); q4 |
| 5 | L443 a4 | `target` | `client.ts:8` `Target = { socketPath, tier: 'store' \| 'hub' }` | R3: the target is `{ socketPath, tier }`; a `both` verb resolves to one of the two before `callVerb` |
| 6 | L443 a4 | the mode lookup | `client.ts` `pick`: a truthy flag naming an entry, then the action, then `"*"` (`verbs_host._declared_timeout`'s order) | d16 names it |
| 7 | L443 a7 | `warnings` and `replayed` reach the caller | `client.ts:115` `onMeta`; `verbs_host.py:600,735` put `warnings` on a 200 and a done poll | d4: never dropped; where they go is q3 |
| 8 | L443 a12 | a second 425 | `client.ts:101` sleeps `Retry-After` (≤ 5 s) and retries once; a second 425 throws `InFlight` | d10 ("after `client.ts`'s one retry"); R15 names the one wait |
| 9 | L443 a10 | where the TS gates run | `claude` 2.1.333 on the workstation; the mini has none | test strategy: a local-lane run |
| 10 | L446 | R3's table (B1, B5) | no `store_clamped`; `rmx_context`, `rmx_query`, `rmx_memory_recall` declare 25 s, `rmx_ingest` 10 s | R3's table re-read from `ROUTES` (row 11); "60 s op bound" and "30 s" are gone |
| 11 | drift | R3's table against `ROUTES[*].modes` | submit also for `rmx_session` (every action), `rmx_canon` find (`None`), `rmx_rules_check`, `rmx_matrix`, `rmx_change_subject`, `rmx_derive_denotes`, `rmx_memory_add`, `rmx_memory_compile`, `rmx_focus` summarize, `rmx_sync` flush*; sync for `rmx_memory` brief, get, list, promote, search | the table holds them; it is generated output, pinned by `tests/test_modgen.py:321` |
| 12 | drift | d3 compares `VERB_HASHES[name]` by tool name | `TOOLS[].name` is bare (`context`); `VERB_HASHES`, `ROUTES` and `identity.verb_hashes` are keyed `rmx_context` | d3, R3: tool `<t>` serves verb `rmx_<t>` |
| 13 | drift | AC-1: "a discovery answer whose `verb_hashes` differ" | `rmx_discover` answers `identity` (the file verbatim) beside `store_root`, `state`, `rmx_bin`; the hashes are under it | AC-1 reads `identity.verb_hashes` |
| 14 | drift | d3 for hub-tier tools | `rmx_discover`'s `hub` part is `{version, verb_schema_hash}` only (`verbs.py` `discover`) | d3: the store identity's hashes for every tool, 409 per call as the backstop, `hub vX≠vY` on R7; q2 |
| 15 | drift | d2: the walk stats `.refmatrix/identity.json` | `discovery.py:132` takes the nearest `.refmatrix` DIRECTORY (not the global root); the identity may be absent | d2 (3): the directory, then its file; identity null is q7 |
| 16 | drift | d2 ignores `REFMATRIX_ROOT` | `discovery.py:166` `env_root() or _store_walk(cwd)`; `DISCOVERY_CASES` `env_root_wins`; `rmx_discover` reads the HUB's environment | d2 (1): the session's `REFMATRIX_ROOT` is the store, the hub not asked |
| 17 | drift | the walk's slug branch | `discovery.py:127` `root_from_projects_slug` needs `discover_roots()` | d2: not in the TS walk; said |
| 18 | drift | R2 (b): the hub socket path wording | `hub.py:97-99` `hub_home() / "hub-http.sock"`; `taxonomy.user_home` = `$RMX_HOME`, else `~/.refmatrix` | R2 (b): `$RMX_HOME/hub-http.sock`, else `$HOME/.refmatrix/hub-http.sock` |
| 19 | drift | d5: `rmx_bin` from the identity alone | `rmx_discover` answers `rmx_bin` from `discovery.rmx_bin_for` (identity, else the plist) and `rmx_bin_error` (`verbs.py:2457`) | d5, AC-4 |
| 20 | drift | d5's stdin | `verbs_host.py:849`: in process, a submit or `rmx_job` is 424 `VerbAbsentError` | d5, AC-4: stdin `{"args": …}` (+ `idempotency_key`), never `mode` |
| 21 | drift | R4 maps the spawn by exit code | `verb_cmds.py:21-25`: `NotConfirmed`, `VerbBusyError`, `InFlight`, `DeadlineExceeded` all exit 3; `--json` prints the typed body | R4: typed by stdout's `error.type`; the exit code only when stdout is not JSON |
| 22 | drift | AC-4: "refused / reset / timeout → `TransportBusy`" | `transport.ts:45` ECONNREFUSED → `TransportAbsent`; `TRANSPORT_CASES` `refused` expects absent | AC-4: refused spawns; reset, abort and non-JSON are busy |
| 23 | drift | AC-10's trigger (a fetch throwing a non-Error) | `client.ts` `exchange` catches every fetch rejection into the twin, which reads `String(err?.message ?? err)` | AC-10: `$.session.id()` rejects instead |
| 24 | drift | R2 (0), AC-12: 24.6's marker | not built (24.6); nothing in `mod/` sets `RMX_MOD_LIVE` | R2 (0): 24.5 sets it with `RMX_MOD_EVENTS` empty; 24.6 adds classes |
| 25 | drift | R1: one `tool.call` matcher per registered tool | the set passing d3 is known only after `session.start` awaits; `on(...)` runs at load (`index.ts:14`) | R1: a matcher per `TOOLS` entry at load, R11's check in the handler; `claude plugin validate` decides on a computed matcher |
| 26 | drift | AC-7: `ch-implementer`, "the next `tool.check` envelope" | no such agent (`ch-builder`, L392); `tool.check` is 24.6's | AC-7 reads `agentTypeOf` |
| 27 | drift | R13: "recorded 24.2 / 24.3 bodies … produced by the Python suites" | no recording exists: `tests/fixtures/` has `transport_errors.json` alone; no `mod/tests/fixtures/` | R13: the host suites record and check them |
| 28 | drift | R8: the outbox's writer | 24.5 has no engine write; `rmx_focus_observe`, `rmx_sync` are 24.6's | R8: `engineWrite` is the entry; `NotConfirmed` before `VerbBusyError` |
| 29 | drift | R3: `$.process.run`'s 10 min cap | no probe record names `process.run`'s options, cap or timeout shape | q5 |
| 30 | drift | R7's example version | `pyproject.toml:7` 0.91.0 | `v0.91.0` |
| 31 | held | the rest of what the spec cites | identity fields `pid`, `version`, `rmx_bin`, `verb_hashes`, `http_socket`, `http_error`, `stopped_at` (`daemon.py:3915-3937, 4016`); the error classes and `ERROR_BY_TYPE` (`errors.ts`); 425 / 503 / 410 / 424 / 422 (`verbs_host.py` `map_exception`, `RETRY_AFTER_S`); `rmx_job` `wait_s ≤ 20`; keys kept 7 days (`PENDING_KEEP_S`); `rmx_store_identity`, `rmx_queues` (hub), `rmx_focus` context; `hooks.json` → `../src/index.ts`; plugin `rmx`; manifest keys `types`, `userConfig` (2.1.333) | no change |
| A1 | re-probe row 21 (batch 4, 2.1.337, the lead, 2026-12-05) | R4, AC-4: too-long is `TransportUndialable` because the rejection says ENAMETOOLONG | on 2.1.337 a 104- or 124-byte path rejects `failed: ENOENT: …`, which the twin reads as absent and so would spawn ([[mod-probe-batch4-results#too-long]]) | R4: before any fetch, a socket path of 104 UTF-8 bytes or more (`httpsock.SUN_PATH_MAX`) answers `TransportUndialable` with the twin's words, zero fetches, zero spawns; the ENAMETOOLONG mapping stays; the lead adds the test (a world with a long socket path) |
| A2 | re-probe rows 17 and 30 (batch 4) | R2 (e), q5 / R3, R4 | row 17: `isDeferred: false` is offered without ToolSearch; row 30: options `cwd, env, stdin, timeoutMs, terminal, sandbox`, 30 s default, 1..600000 or an immediate host-check rejection, a timeout rejects `aborted: still running after <N>ms` | none: both hold the text as written (L480 (3)'s clamp is required) |
| B1 | GREEN (green-245 `#open` 3), ruled by the lead 2026-12-05 | d8: `$.store` keys `discovery:<cwd>` and `settings` | not built: discovery is asked once per session (AC-8 run: `rmx_discover` answered and registration began 57 ms later); no consumer reads `settings` | d8 holds `outbox` only; the discovery cache returns if a measurement shows session start paying for the hub call |
| B2 | GREEN (`#open` 3), the lead | R16: every hook re-seeds on a changed session id | a hook marks the re-seed and the next tick does it, so a hook never waits on two fetches; AC-12 already reads "after the next tick they are re-seeded" | R16 reads: a hook or the tick that sees a changed id marks it; the next tick re-seeds |
| B3 | GREEN (`#open` 7), the lead | the mod's version | `mod/src/version.ts` and `plugin.json` carry `0.91.0` beside `pyproject.toml`, held equal by `test_the_mod_version_is_the_release_version`; a release bump touches three files | accepted; generating `version.ts` from `pyproject.toml` in `modgen` is carried to 24.7 (distribution) |
| B4 | GREEN (`#open` 4), the lead | R1's state writes, `register`'s type | `claude plugin validate` refuses a generic `update($, ref, fn)` (a `$.state` reference must be a literal `{plugin, key}`), so `status.ts` holds one version-checked write per key; `Register` is cast | accepted: the validator is the authority (24.4 R7) |

{#rev-table}

### What the re-probe rows could change {#rev-reprobe}

- **Row 17** (a tool registered `isDeferred: false` is offered without ToolSearch): all 40
  generated tools are `isDeferred: true` at 0.91.0, so either answer leaves 24.5 as written; a
  result showing deferred mod tools unreachable through ToolSearch would make R2 (e) register them
  non-deferred (a `deferred` change in `verbs.py`, regenerated) and add a row here. {#rp-17}
- **Row 21** (rejection shapes and the 30 s abort on the engine in use): other strings change the
  twin's two patterns, `TRANSPORT_CASES` (re-copied under L443 B3's three edits) and AC-4's
  inputs; an abort other than 30 s moves `SYNC_DEADLINE_S` (25) and d16's margin; an engine
  `socketPath` limit under the OS's 104 B leaves a store whose `http_socket_bytes` falls between
  the two undialable for the mod alone, with no tool served (d5 forbids the spawn though the CLI
  could dial it): that needs a ruling. {#rp-21}
- **Row 23** (subagents call mod tools interactively): a "no" leaves 24.5 as built while the
  `refmatrix` MCP server still serves subagents (d13); it holds 24.8 R1, not this merge. {#rp-23}
- **Row 24** (teammates see mod events and tools): a "no" means a teammate gets no mod tools and
  no map entry; 24.5 holds while MCP stays; it holds 24.6's stand-down classes (d8) and 24.8.
  {#rp-24}

### Questions (one line each) {#rev-questions}

- **q1 (R3):** route a `both` verb with no `scope` parameter to the hub when its non-null
  `hubActions` names the action (`rmx_canon` find: one sync call, not a store submit;
  `rmx_memory_add`, `hubActions` null, stays on the store)? Recommended: yes (arch-244 a4's note,
  which L443 does not name). {#q1}
- **q2 (d3):** check hub-tier tools against the store identity's per-verb hashes, with the 409
  per call as the backstop and `hub vX≠vY` on the status? Recommended: yes; the other choice is
  per-verb hashes in `rmx_discover`'s `hub` part (a 24.3 change). {#q2}
- **q3 (d4):** envelope `warnings` on a model tool call: (a) recommended, a `$.ui.log` line each
  and the warnings after the JSON in the tool's string; (b) the log line only. {#q3}
- **q4 (R2 (i)):** an unparseable sidecar line: (a) recommended, that event reads every envelope
  (`null`) and the handshake says so; (b) it delivers nothing. {#q4}
- **q5 (R3, R4):** `$.process.run`'s cap, option names and timeout shape are in no record: a new
  re-probe row (the lead's), or RED pins them from the kit's op answers? {#q5}
- **q6 (AC-8):** the headless half (a scratch project, `claude -p --plugin-dir mod`) is a probe
  record under `eval/mod_probe/`, the lead's like R12's rows? Recommended: yes; RED writes the
  `claude plugin test` half. {#q6}
- **q7 (d3):** a store with no `identity.json`: no tools and the status says so (recommended:
  nothing to compare, and d5 has no `rmx_bin` hub-down), or register all unchecked? {#q7}

### The RED list {#red-list}

rel: depends-on -> [[task-24.4-red-notes#ts-runtime]]

Each AC's tests, the file under `mod/tests/` (TS, run by `claude plugin test mod`) or `tests/`
(pytest), and the E line each fails with at `93762f65`. HEAD's `register` (`index.ts:14`)
hooks nothing, so a test through it fails on its first expected op; a test that imports a 24.5
module inside the test fails on red-244's form, `cannot import "../src/<x>.ts": no such file`.
These are predicted from HEAD; RED records the exact text. AC-9 and AC-8's headless half are
the lead's probes (q6). {#red-list-lead}

| # | AC | test | E line at HEAD (predicted) |
|---|---|---|---|
| 1 | AC-1 | `handshake` › a verb whose identity hash differs is not registered, the other 39 are, with one toast and `schema: 1 skipped` | `expected 39 tool.register ops, received 0` |
| 2 | AC-1 | `handshake` › equal hashes under another version register all 40 and show `vX≠vY` | `expected 40 tool.register ops, received 0` |
| 3 | AC-1 | `handshake` › every `tool.register` resolves before `session.start`'s `next(e)` | `no tool.register op before next(e)` |
| 4 | AC-2 | `handshake` › hub down, the walk finds `a/.refmatrix` from `a/b/c`, never the global root | `expected store a/.refmatrix, received no fs.stat op` |
| 5 | AC-2 | `handshake` › each `DISCOVERY_CASES` row resolves as `store_for_cwd` (6 rows, `env_root_wins` included) | `store_at_cwd: expected a/.refmatrix, received undefined` |
| 6 | R2 | `handshake` › no store for the root registers nothing and the status says `rmx: no store here` | `expected status "rmx: no store here", received undefined` |
| 7 | R2 (0), AC-12 | `handshake` › `RMX_MOD_LIVE` is set before the first await, `RMX_MOD_EVENTS` empty | `expected env.set RMX_MOD_LIVE, received no env.set op` |
| 8 | R2 (i) | `handshake` › the handshake reads `rmx-hooks.json` and the sidecar, and holds the sidecar's table | `cannot import "../src/sidecar.ts": no such file` |
| 9 | AC-7 | `handshake` › `agent.spawn` records `a1 → ch-builder` and returns `next`'s answer unchanged | `cannot import "../src/agents.ts": no such file` |
| 10 | AC-8 | `handshake` › a register throw naming an MCP server `rmx` stops registration, sets the status, and the tick and the outbox still run; `mcp__rmx__*` calls pass to `next(e)` | `expected status naming an MCP server "rmx", received undefined` |
| 11 | AC-3 | `routing` › after a `/clear` a tool call sends the new session | `the call was not answered by the mod: no http.fetch op` |
| 12 | AC-3 | `routing` › a subagent's call carries `caller.agent_id` | `no http.fetch op` |
| 13 | R3 | `routing` › the target per tier (context → store, bus_pub → hub, memory_recall global → hub, memory_recall both → store, canon find → hub per q1, canon link → store) | `context: no http.fetch op` |
| 14 | R3 | `routing` › a `project` argument naming another store re-runs discovery and targets its socket | `expected an rmx_discover request, received none` |
| 15 | AC-4 | `routing` › missing and refused spawn once: `rmx_bin`, the argv, stdin with no `mode` | `expected 1 process.run op, received 0` |
| 16 | AC-4 | `routing` › an abort, a reset and a non-JSON body are busy, too-long is undialable, all with zero spawns | `abort: expected an error result, received no answer from the mod` |
| 17 | AC-4 | `routing` › `rmx_bin: null` answers an error naming `identity.json` and `rmx_bin_error` | `expected isError, received no answer from the mod` |
| 18 | R4 | `routing` › a spawn is typed by its stdout body (`NotConfirmed`, exit 3); exit 9 with non-JSON stdout is `HostError` with stderr's first line | `expected NotConfirmed, received no answer from the mod` |
| 19 | AC-10 | `routing` › `$.session.id()` rejecting with a non-Error leaves a line naming `tool.call` and answers an error | `expected a ui.log op naming tool.call, received none` |
| 20 | AC-14 | `routing` › every sync request and every poll carries `deadline_s ≤ 25`; the submit carries 180 | `no http.fetch op` |
| 21 | AC-14 | `routing` › a graph recall submits, polls `rmx_job` to done and returns the result as the string | `expected mode "submit", received no request` |
| 22 | AC-14 | `routing` › the engine's abort is busy; a write's says "not confirmed" | `expected TransportBusy text, received no answer from the mod` |
| 23 | AC-5 | `health` › pid 10 → 11 with no `stopped_at` toasts fast-exit | `expected a ui.toast op, received none` |
| 24 | AC-5 | `health` › three pid changes in 5 min toast crash-loop | `expected a ui.toast op, received none` |
| 25 | AC-5 | `health` › the status line for up, busy, absent, skew, hub down (5 cases) | `up: expected "rmx … ●up …", received undefined` |
| 26 | R6 | `health` › `http_error` toasts once naming the path and length | `expected 1 ui.toast op, received 0` |
| 27 | AC-6 | `outbox` › an `engineWrite` absent + spawn-failed is enqueued with a key and replayed once on the next up tick | `cannot import "../src/route.ts": no such file` |
| 28 | AC-6 | `outbox` › a model tool's write in that state answers an error and enqueues nothing | `expected isError, received no answer from the mod` |
| 29 | AC-6 | `outbox` › past `outbox_max_entries` the oldest is dropped with a toast and a line each time | `cannot import "../src/route.ts": no such file` |
| 30 | AC-6 | `outbox` › a 425 stays queued; `NotConfirmed` is dropped and the pass goes on; busy stops the pass | `expected 2 replay requests, received 0` |
| 31 | AC-6 | `outbox` › an entry 3 days + 1 minute old is dropped unsent with the notices | `expected a ui.toast op, received none` |
| 32 | AC-11 | `config` › `health_interval_s = 5` ticks every 5 s; after `session.end` exit no timer fires | `expected 1 tick at 5 s, received 0` |
| 33 | AC-12 | `clear` › after a `/clear` the tick fires, sends the new session, and `RMX_MOD_LIVE` is under 15 s old | `expected an rmx_store_identity request, received none` |
| 34 | AC-12 | `clear` › `rmx.*` wiped to version 0 is re-seeded from the store on the next tick | `expected state.set rmx.health, received none` |
| 35 | AC-12 | `clear` › a tool registered before the clear is still answered by the mod | `the call reached next(e)` |
| 36 | AC-12 | `clear` › an entry queued before the clear replays under its own session, one after under the new | `cannot import "../src/route.ts": no such file` |
| 37 | AC-13 | `result_shape` › a recorded 200 body resolves `text == JSON.stringify(dict)` | `no tool named mcp__rmx__context answered` |
| 38 | AC-13 | `result_shape` › a recorded 422 body resolves `isError` with `"VerbError: …"` | `no tool named mcp__rmx__context answered` |
| 39 | d4, q3 | `result_shape` › a body's `warnings` become `ui.log` lines and follow the JSON (per q3) | `no tool named mcp__rmx__context answered` |
| 40 | R2 (i) | `prefilter` (extended) › the sidecar cases parse to the tables `render_sidecar` wrote them from | `cannot import "../src/sidecar.ts": no such file` |
| 41 | R13 | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` (`TS_TEST_FILES` + 7 files) | `AssertionError: claude plugin test mod: exit 1` |
| 42 | R5, R14 | `tests/test_mod_gates.py::test_the_manifest_declares_types_and_user_config` | `KeyError: 'types'` |

{#red-table}

Guards, green at HEAD by design (not REDs): the recorders RED adds, which record a real host and
check the committed fixture (`tests/test_verb_host_http.py::test_the_recorded_store_bodies_are_what_the_host_answers`,
`tests/test_hub_http.py::test_the_recorded_hub_bodies_are_what_the_hub_answers`,
`tests/test_modgen.py::test_the_sidecar_cases_are_what_render_sidecar_writes`), and 24.4's
`tests/test_modgen.py::test_route_modes_match_24_5_r3s_table` (AC-14's `modgen` half). Each new
guard plants a must-fail case (a fixture edited by one byte). {#red-guards}
