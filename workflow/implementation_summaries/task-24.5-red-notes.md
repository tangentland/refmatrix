---
gmd: "0.1"
id: task-24.5-red-notes
title: "Task 24.5 RED notes: the mod core's tests, the E line each fails on at base, the guards, the spec issues"
tags: [task, plan-24, red, mod, typescript, handshake]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-04
---

# Task 24.5 RED notes {#root}

rel: implements -> [[agent-brief-red-245]]
rel: evidence-for -> [[task-24.5-mod-core#red-list]]
rel: depends-on -> [[task-24.4-red-notes#ts-runtime]]

Branch `red-245`, base `36b44479`; the head is named in the report. No `src/` and no `mod/src/` code.
Written: `mod/tests/{handshake,routing,health,config,clear,result_shape,agents,sidecar,outbox}.test.ts`,
`mod/tests/support.ts` (the world beneath the plugin, not a test file), the recorded bodies
`mod/tests/fixtures/{store_bodies,hub_bodies,sidecar_cases}.ts`, their recorders
(`tests/mod_fixtures.py` and one test each in `tests/test_verb_host_http.py`, `tests/test_hub_http.py`,
`tests/test_modgen.py`), `tests/test_mod_gates.py` (`TS_TEST_FILES` + 9, the manifest test), one row in
`workflow/test_mock_registry.md`. {#summary}

## Orient {#orient}

- Memory recall: `reference_claude_code_mod_probe_facts` (2.1.304: `/clear`, the collision throw,
  fetch rejections, string results) and its 2.1.332 amendment (the loader's form rule, `agent.spawn`
  answering `{model, agentId}`, tool events with no agent type). Nothing on the testing kit itself.
- Context: `mod/src/` at base is 24.4's surface (`client.ts` `callVerb`, `transport.ts`, `errors.ts`,
  `discovery_cases.ts`, `prefilter.ts`); `index.ts` registers nothing. `verbs.discover`,
  `verbs.store_identity`, the daemon's identity fields, `instructions.render_sidecar` / `sidecar_table`.
- Bug registry: no row on a TS test kit; the recorders follow the generated-config family's rule (a
  committed artifact checked against a fresh render). {#orient-body}

## The kit, probed (2.1.333) {#kit}

What the tests rest on, found with throwaway mods in the scratchpad (nothing committed). {#kit-lead}

- A test is `test(name, [{ options, plugins }], async ($, on) => ...)`; `$` drives the engine side
  (`$.session.start`, `$.session.end`, `$.tool.call`, `$.agent.spawn`); `on('<noun>.<verb>', ...)`
  answers the mod's `$` ops beneath it with `{ value }`, or refuses with `{ deny }`, which the mod sees
  as a `HooksError` `rmx: $.<noun>.<verb>: <deny>`. A throw beneath is "no implementation". Beneath
  `session.start` must answer `{ cwd }`, beneath `session.end` `{ sessionId }`.
- `mock.clock(on)` answers `clock.now/sleep/after/every` and fires them on `advance`; it holds a
  `sleep` until advanced. `mock.store`, `mock.env`, `mock.session` exist; there is no `mock.fs`.
- A mod hook that throws is SKIPPED: the chain goes on beneath.
- `register(on, options)`: `userConfig` reaches the mod as `register`'s second argument, defaults
  filled; `$.plugin` is only `.name` / `.root`.
- `$.process.run(argv, init)`: `init` keeps `cwd`, `env`, `stdin`, `timeoutMs`, `terminal`, `sandbox`
  and drops any other key; `timeoutMs` is 1..600000 ("host check"); the engine's default is 30000
  (its source). Answer `{exitCode, stdout, stderr, isStdoutTruncated, isStderrTruncated}`.
- `$.http.fetch(url, init)` answers `{status, ok, headers: record, text}`; `$.fs.stat` answers
  `{kind: file|dir|other, size, mtimeMs, isLink}`; `$.fs.ancestors` takes `.md` names only.
- A test file may not `await import(...)` (refused as in a hooks module), and a module the kit loads
  is NOT the instance a test file imports. {#kit-body}

## Tests, the predicted and the exact E line at base {#tests}

TS run: `workflow/review-output/red-245-ts.log` (`claude plugin test` on `git archive af5b39c2 mod`, a
scratch copy of the committed tree: 87 tests in 13 files, 47 pass, 40 fail; the 47 are 24.4's and one
control). Python run: `workflow/review-output/red-245-red.log` (lane B, sha `af5b39c2`: 2 failed, 4
passed). A file that does not load is one `(fail) the file did not load`. {#tests-lead}

| # | node | predicted | exact at base |
|---|---|---|---|
| 1 | `handshake.test.ts` › handshake › a verb whose identity hash differs is not registered, the other 39 are, with one toast and `schema: 1 skipped` | `expected 39 tool.register ops, received 0` | `AssertionError: expected 39 tool.register ops, received 0` |
| 2 | › equal hashes under another version register all 40 and show `vX≠vY` | `expected 40 tool.register ops, received 0` | `AssertionError: expected 40 tool.register ops, received 0` |
| 3 | › every `tool.register` resolves before `session.start`'s `next(e)` | `no tool.register op before next(e)` | `AssertionError: no tool.register op before next(e)` |
| 4 | › hub down, the walk finds `a/.refmatrix` from `a/b/c`, never the global root | `expected store a/.refmatrix, received no fs.stat op` | `AssertionError: expected store a/.refmatrix, received no fs.stat op` |
| 4b | › hub down, a session whose only store above is the global root has no store (d2's global-root half) | not listed | `AssertionError: expected status "rmx: no store here", received undefined` |
| 5 | › each `DISCOVERY_CASES` row resolves as `store_for_cwd`: `<row>` (6 node ids) | `store_at_cwd: expected a/.refmatrix, received undefined` | `store_at_cwd: expected a/.refmatrix, received []`; `store_above_cwd` the same; `nearest_store_wins: expected a/b/.refmatrix, received []`; `no_store_above`, `unrelated_sibling`: `expected status "rmx: no store here", received undefined`; `env_root_wins: expected e/.refmatrix, received []` |
| 6 | › no store for the root registers nothing and the status says `rmx: no store here` | `expected status "rmx: no store here", received undefined` | `AssertionError: expected status "rmx: no store here", received undefined` |
| 7 | › `RMX_MOD_LIVE` is set before the first await, `RMX_MOD_EVENTS` empty | `expected env.set RMX_MOD_LIVE, received no env.set op` | `AssertionError: expected env.set RMX_MOD_LIVE, received no env.set op before undefined` |
| 8 | `sidecar.test.ts` › handshake › the handshake reads `rmx-hooks.json` and the sidecar, and holds the sidecar's table | `cannot import "../src/sidecar.ts": no such file` | file: `cannot import "../src/sidecar.ts" (from tests/sidecar.test.ts): no such file under <mod>` |
| 9 | `agents.test.ts` › handshake › `agent.spawn` records `a1 → ch-builder` and returns `next`'s answer unchanged | `cannot import "../src/agents.ts": no such file` | file: `cannot import "../src/agents.ts" (from tests/agents.test.ts): no such file under <mod>` |
| 10 | `handshake.test.ts` › a register throw naming an MCP server `rmx` stops registration, ... pass to `next(e)` | `expected status naming an MCP server "rmx", received undefined` | `AssertionError: expected status naming an MCP server "rmx", received undefined` |
| 11 | `routing.test.ts` › routing › after a `/clear` a tool call sends the new session | `the call was not answered by the mod: no http.fetch op` | `AssertionError: the call was not answered by the mod: no http.fetch op (answer {"result":"ENGINE-ANSWERED"})` |
| 12 | › a subagent's call carries `caller.agent_id` | `no http.fetch op` | `AssertionError: no http.fetch op` |
| 13 | › the target per tier (...) | `context: no http.fetch op` | `AssertionError: context {"ref":"x"}: no http.fetch op` |
| 14 | › a `project` argument naming another store re-runs discovery and targets its socket | `expected an rmx_discover request, received none` | `AssertionError: expected an rmx_discover request, received none` |
| 15 | › missing and refused spawn once: `rmx_bin`, the argv, stdin with no `mode` | `expected 1 process.run op, received 0` | `AssertionError: missing: expected 1 process.run op, received 0` |
| 16 | › an abort, a reset and a non-JSON body are busy, too-long is undialable, all with zero spawns | `abort: expected an error result, received no answer from the mod` | `AssertionError: abort: expected an error result, received {"result":"ENGINE-ANSWERED"}` |
| 17 | › `rmx_bin: null` answers an error naming `identity.json` and `rmx_bin_error` | `expected isError, received no answer from the mod` | `AssertionError: expected isError, received {"result":"ENGINE-ANSWERED"}` |
| 18 | › a spawn is typed by its stdout body (`NotConfirmed`, exit 3); exit 9 with non-JSON stdout is `HostError` ... | `expected NotConfirmed, received no answer from the mod` | `AssertionError: expected NotConfirmed, received {"result":"ENGINE-ANSWERED"}` |
| 19 | › `$.session.id()` rejecting with a non-Error leaves a line naming `tool.call` and answers an error | `expected a ui.log op naming tool.call, received none` | `AssertionError: expected a ui.log op naming tool.call, received none` |
| 20 | › every sync request and every poll carries `deadline_s ≤ 25`; the submit carries 180 | `no http.fetch op` | `AssertionError: no http.fetch op` |
| 21 | › a graph recall submits, polls `rmx_job` to done and returns the result as the string | `expected mode "submit", received no request` | `AssertionError: expected mode "submit", received no request` |
| 22 | › the engine's abort is busy; a write's says "not confirmed" | `expected TransportBusy text, received no answer from the mod` | `AssertionError: expected TransportBusy text, received {"result":"ENGINE-ANSWERED"}` |
| 23 | `health.test.ts` › health › pid 10 → 11 with no `stopped_at` toasts fast-exit | `expected a ui.toast op, received none` | `AssertionError: expected a ui.toast op, received none` |
| 24 | › three pid changes in 5 min toast crash-loop | `expected a ui.toast op, received none` | `AssertionError: expected a ui.toast op, received none` |
| 25 | › the status line for up, busy, absent, skew, hub down (5 cases) | `up: expected "rmx … ●up …", received undefined` | `AssertionError: up: expected "rmx … ●up …", received undefined` |
| 26 | › `http_error` toasts once naming the path and length | `expected 1 ui.toast op, received 0` | `AssertionError: expected 1 ui.toast op, received 0` |
| 27 | `outbox.test.ts` › outbox › an `engineWrite` absent + spawn-failed is enqueued with a key and replayed once on the next up tick | `cannot import "../src/route.ts": no such file` | file: `cannot import "../src/route.ts" (from tests/outbox.test.ts): no such file under <mod>` |
| 28 | › a model tool's write in that state answers an error and enqueues nothing | `expected isError, received no answer from the mod` | file-level, as 27 (issue 1) |
| 29 | › past `outbox_max_entries` the oldest is dropped with a toast and a line each time | `cannot import "../src/route.ts": no such file` | file-level, as 27 |
| 30 | › a 425 stays queued; `NotConfirmed` is dropped and the pass goes on; busy stops the pass | `expected 2 replay requests, received 0` | file-level, as 27 (issue 1) |
| 31 | › an entry 3 days + 1 minute old is dropped unsent with the notices | `expected a ui.toast op, received none` | file-level, as 27 (issue 1) |
| 32 | `config.test.ts` › config › `health_interval_s = 5` ticks every 5 s; after `session.end` exit no timer fires | `expected 1 tick at 5 s, received 0` | `AssertionError: expected 1 tick at 5 s, received 0` |
| 33 | `clear.test.ts` › clear › after a `/clear` the tick fires, sends the new session, and `RMX_MOD_LIVE` is under 15 s old | `expected an rmx_store_identity request, received none` | `AssertionError: expected an rmx_store_identity request, received none` |
| 34 | › `rmx.*` wiped to version 0 is re-seeded from the store on the next tick | `expected state.set rmx.health, received none` | `AssertionError: expected state.set rmx.health, received none` |
| 35 | › a tool registered before the clear is still answered by the mod | `the call reached next(e)` | `AssertionError: the call reached next(e)` |
| 36 | `outbox.test.ts` › clear › an entry queued before the clear replays under its own session, one after under the new | `cannot import "../src/route.ts": no such file` | file-level, as 27 |
| 37 | `result_shape.test.ts` › result_shape › a recorded 200 body resolves `text == JSON.stringify(dict)` | `no tool named mcp__rmx__context answered` | `AssertionError: no tool named mcp__rmx__context answered` |
| 38 | › a recorded 422 body resolves `isError` with `"VerbError: …"` | `no tool named mcp__rmx__context answered` | `AssertionError: no tool named mcp__rmx__context answered` |
| 39 | › a body's `warnings` become `ui.log` lines and follow the JSON (per q3) | `no tool named mcp__rmx__context answered` | `AssertionError: no tool named mcp__rmx__context answered` |
| 40 | `sidecar.test.ts` › prefilter › the sidecar cases parse to the tables `render_sidecar` wrote them from | `cannot import "../src/sidecar.ts": no such file` | file-level, as 8 |
| 41 | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` | `AssertionError: claude plugin test mod: exit 1` | `AssertionError: claude plugin test mod: exit 1` |
| 42 | `tests/test_mod_gates.py::test_the_manifest_declares_types_and_user_config` | `KeyError: 'types'` | `KeyError: 'types'` |

{#tests-table}

### Guards and the control, green at HEAD by design {#guards}

Run `red-245-red.log` (sha `af5b39c2`): all four passed. Each new guard plants its must-fail case:
the fresh text with one byte changed must be reported (`mod_fixtures.one_byte_edit`), and the two host
recorders first require two fresh recordings on two stores to agree, so a volatile field the
normaliser misses fails there, never as a flaky fixture. {#guards-lead}

- `tests/test_verb_host_http.py::test_the_recorded_store_bodies_are_what_the_host_answers`
- `tests/test_hub_http.py::test_the_recorded_hub_bodies_are_what_the_hub_answers`
- `tests/test_modgen.py::test_the_sidecar_cases_are_what_render_sidecar_writes` (four cases: the
  packaged table with and without the PreToolUse option, ERE specials escaped, an unfiltered event's
  empty pattern)
- `tests/test_modgen.py::test_route_modes_match_24_5_r3s_table` (24.4's, AC-14's `modgen` half)
- control: `health.test.ts` › health › a graceful restart (the record carried `stopped_at`) is no
  fast-exit (green at HEAD: nothing toasts; it stops test 23 from passing on a toast at every pid change)

The fixtures were recorded on lane B (`red-245-record.log`, sha `faa98c31`): the recorders failed with
no committed file and printed the fresh text, which is what is committed; the two recordings agreed.
A throwaway sketch in the scratchpad (`agents.ts`, `sidecar.ts`, part of `index.ts`, not committed)
passed tests 3, 4b, 6, 7, 8, 9, 40 and two discovery rows, so the world and the harness can go
green. {#guards-body}

## Spec issues for the lead {#issues}

1. **R13's `await import(...)` is refused by the kit** ("a dynamic import(); a hooks module imports
   its own files with an import declaration", also in a test file), so a missing 24.5 module fails its
   whole file. The tests that need `agents.ts`, `sidecar.ts` or `route.ts` are in files of their own:
   `agents.test.ts` (9), `sidecar.test.ts` (8, and 40, moved out of `prefilter.test.ts` so 24.4's three
   prefilter tests keep loading), `outbox.test.ts` (27-31 and 36). `TS_TEST_FILES` gains 9 files, not
   7. Tests 28, 30 and 31 fail on the file's import at base, not on their predicted lines.
2. **A module the kit loads is not the instance a test imports**, so `agentTypeOf`, the held sidecar
   table and `engineWrite` cannot be read through the kit. Those tests import `register` and drive it
   through `harness()` (tests/support.ts): a stand-in `on`, `$` and clock over the same answers. AC-7's
   "through the kit" half (the spawn answer passes unchanged) is true at base and is not a test.
3. **q5, from the kit:** `$.process.run`'s options are `cwd`, `env`, `stdin`, `timeoutMs` (others are
   dropped silently); the cap is 600000 ms and the engine's default 30000 ms, so a spawn with no
   `timeoutMs` is cut at 30 s. How a spawn timeout surfaces is not known: R4's "a spawn timeout is
   `TransportBusy`" has no test.
4. **The rejection the tests feed has a fourth edit.** The kit turns `{ deny: d }` into
   `rmx: $.http.fetch: d`; the tests pass the probe's string minus its leading `rmx: `, so the mod sees
   `rmx: $.http.fetch: $.http.fetch(<url>) over <sock> failed: ...`. The twin's patterns match either.
5. **The `types` manifest key.** The engine's schema text says the contract "declares the noun in
   `interface EngineInterface`", while `claude plugin validate` asks for a state key in
   `interface PluginState { <plugin>: {...} }`. Test 42 asks for `PluginState`'s `rmx` with `focus` and
   `health` (R5); GREEN confirms with `claude plugin validate`.
6. **AC-10.** The kit cannot make an op reject with a non-Error: a refused `session.id` is a
   `HooksError`. And R1's catch "continues the chain (`next(e)`)", while AC-10 wants an error result;
   test 19 asks the mod to answer the error itself. A ruling on R1's `next(e)` for `tool.call` is needed.
7. **A throwing mod hook is skipped by the engine**: a hook that does not catch hands the call on, so
   every R1 catch must answer for its event.
8. **The clock.** R2 (0) sets the marker "before any await", and `$.clock.now()` is an op, so the first
   value cannot come from the mocked clock: test 7 checks the value is decimal epoch seconds, and
   AC-12 is checked as "the last `env.set RMX_MOD_LIVE` happened within 15 s of mocked time" (the 10 s
   timer on `$.clock.every`). An outbox entry's time and age (d10's 3 days) are pinned to
   `$.clock.now()`.
9. **The recorded spawn of `rmx_context` with the daemon absent exits 4 `VerbAbsentError`** ("daemon
   not running"): a daemon-only verb does not run in process, so d5's spawn serves only verbs that run
   without a daemon, and for `rmx_context` the model gets that error. The spawn tests answer stdout
   with the recorded context body (the CLI prints the host's body, 24.2 AC-10).
10. `NotConfirmed` and `InFlight` bodies are derived from the recorded 503 `VerbBusyError` envelope
    (type and message replaced): no fixture verb raises them on demand.
11. **Wording pinned** where the spec gives none: the status `rmx: no store here` (exact),
    `an MCP server named "rmx"`, the up line `^rmx proj ●up \| v0\.91\.0 \| focus: .* \| q:<n>` with
    `<n>` the store's `stale_files` in `rmx_queues` (the spec names no depth source), `◐busy`,
    `○absent`, `≠`, `hub↓`; toasts `/fast[- ]exit/i` and `/crash[- ]?loop/i`; an outbox drop's toast and
    line name "outbox" (the line also "drop"); a `NotConfirmed` drop line names `NotConfirmed`; a tool
    error's string is `<Type>: <message>`.
12. **Names pinned:** `sidecar.ts` exports `parseSidecar(text) -> { table, problems }` and
    `sidecarTable()`; an unparseable line is an ERE holding an unescaped special (q4 (a): its event
    reads `null`, one `ui.log` line names the file); `$.store` `outbox` is a list; the content of
    `rmx-hooks.json` is not pinned, only that it is read.
13. AC-8's headless half and AC-9 are the lead's (q6). `RMX_MOD_EVENTS=""` assumes the engine accepts
    an empty value (unprobed). d2 (1)'s "state from the first `rmx_store_identity`" is not asserted.
14. The hub fixture's `queues` list follows the hub's registry at recording time (the fleet's `a` and
    the global store); a suite order that registers more roots would change it and fail the recorder.

{#issues-body}

## Self-audit {#self-audit}

- Ran it for real: the two lane runs above and the TS run on the committed tree; each E line is
  quoted from those logs.
- The guards can fire: each new recorder plants a one-byte edit and asserts it is reported.
- Each test fails for the reason it names: the table above; the file-level failures are named so.
- Slip: before committing I ran `claude plugin test` on scratch copies of the uncommitted tests to find
  load errors, and once against a throwaway sketch, as red-244 did. The definition says no run before a
  commit; the seen-failing record is the committed-tree run only.

{#self-audit-body}
