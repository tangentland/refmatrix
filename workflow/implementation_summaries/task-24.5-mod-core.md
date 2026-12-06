---
gmd: "0.1"
id: impl-task-24.5-mod-core
title: "Task 24.5 GREEN: the mod core (handshake, discovery, routing with the absent spawn, outbox, health tick, status line, agent map, sidecar, manifest types and userConfig)"
tags: [implementation-summary, green, mod, plan-24, task-24-5, typescript]
metadata:
  node_type: implementation-summary
  status: complete-with-open-items
  kind: feature GREEN
  created: 2026-12-05
---

# green-245: the mod core {#root}

rel: implements -> [[agent-brief-green-245#root]]
rel: implements -> [[task-24.5-mod-core#acceptance]]
rel: derives-from -> [[task-24.5-red-notes]]
rel: related-to -> [[impl-task-24.4-generated-mod-surface]]

kind: feature GREEN (L415). Branch `green-245`, base `1dcc5c34`. Head `df14ccd6` plus this summary's
commit; the lead's test edit `7e91df19` (RED's `support.ts` `store.get` double, [[#dispute]]) is merged at
`d3c627be`. No test RED wrote was changed by GREEN; one test was added
(`tests/test_mod_gates.py::test_the_mod_version_is_the_release_version`, a guard with its planted
case). **At the head all 93 TS tests pass and `tests/test_mod_gates.py` is 12 passed.** Lane runs
used: 5 of 8, all `scripts/lane-local.sh` (group B, slot rmxtest4); logs
`workflow/review-output/green-245-{r1,r1b,gates,guards,final}.log`. `claude plugin test` on a
`git archive` of a committed sha (not through the lane, [[#open]] item 1): `green-245-ts1.log`
(d3be0ef9), `-ts2.log` (71dc46d9, before the merge: 88 pass 5 fail), `-ts3.log` (df14ccd6: 93 pass
0 fail), `-ts-patched-support.log` (scratch), `-a1-probe.log` (scratch probe of A1). {#head}

## Orient {#orient}

- Memory recall: `reference_claude_code_mod_probe_facts` and its 2.1.332 amendment (the loader's
  form rule, `/clear`, the collision throw, string results). Nothing on the mod core itself.
- Context: `mod/src/generated/{client,errors,verbs}.ts` (`callVerb`, `ERROR_BY_TYPE`, `ROUTES`),
  `verbs.discover` / `store_identity`, `verbs_host.parse` (`root` and `project` are refused on
  another store's socket), `cli/verb_cmds.py` (`rmx verb run` body, exit codes),
  `instructions.render_sidecar`.
- Registry: the generated-config family; no row on a TS mod core. The validator's static rules
  (below) are new facts, not in `reference_claude_code_mod_probe_facts`. {#orient-body}

## What was built {#built}

All under `mod/` (nothing in `src/`):

- `src/index.ts`: `register(on, options)` resets the module and wires `session.start`,
  `session.end`, one `tool.call` matcher per generated tool (a computed matcher loads:
  `claude plugin validate` prints `tool.call{tool=?}`), and `agent.spawn`; each body is in a `try`
  whose catch logs `rmx: <event>: <Type>: <message>`; a `tool.call` on a tool the mod registered
  answers the error itself, and a hook the engine fails is answered by `.catch`.
- `src/handshake.ts` (R2, R11): the marker first (both `env.set` and the 10 s timer issued before
  any await), session root, discovery, per-verb hash compare, `await $.tool.register` for the
  passing tools, health, tick, outbox replay, project hooks and sidecar. A register throw naming an
  MCP server stops registration, sets the status and the handshake goes on. `session.end` reason
  `clear` keeps everything; any other reason stops the timers (epoch bump, so an uncancellable
  timer fires nothing) and clears `rmx.health`.
- `src/discovery.ts` (d2): `REFMATRIX_ROOT`, else the hub's `rmx_discover(cwd)` (its answer final),
  else the walk with `$.fs.stat` that skips the global root; `discoverOther` for a call's `project`
  or `root`, cached by name until a call finds it absent.
- `src/route.ts` (R3, R4, d4, d5, d16): `tierOf` (`both` goes to the hub for `scope: "global"`, or
  for a verb with no `scope` parameter whose `hubActions` names the action), `serveToolCall`,
  `engineWrite`, and the one `dispatch` that calls `callVerb` and spawns `rmx verb run` on
  `TransportAbsent` of a STORE socket only. A spawn is typed by its stdout body's `error.type`, by
  exit code only when stdout is not the host's JSON; a process that cannot run or has no exit status
  is `TransportBusy`.
- `src/outbox.ts` (R8, d9-d11): `enqueue`, `replay`, `count`, `sha256`-based `writeKey`; FIFO replay
  with the entry's own session and key; `NotConfirmed` terminal, `InFlight` / busy / absent stop the
  pass, an entry over 3 days is dropped unsent; every drop is a toast and a transcript line.
- `src/health.ts`, `src/status.ts` (R5-R7, R15, R16): the tick (`rmx_store_identity` or the file,
  `rmx_queues` on the hub), fast exit, crash loop, skew and `http_error` toasts once per change,
  `rmx.health` / `rmx.focus` written with a version-checked retry, the status line (`full`,
  `compact`, `off`), re-seed of `rmx.focus` when the session id changed or `$.state` was wiped.
- `src/sidecar.ts`, `src/agents.ts`: `parseSidecar`, `sidecarTable`, `loadProjectHooks`;
  `recordAgent`, `agentTypeOf`. `src/session.ts`, `src/version.ts`: shared state and `MOD_VERSION`.
- `types/index.d.ts`, `.claude-plugin/plugin.json`: `PluginState { rmx: { focus, health } }`,
  `"types"`, `"version": "0.91.0"`, `userConfig` (`health_interval_s`, `status_line`,
  `outbox_max_entries`).
- `tests/test_mod_gates.py`: the version guard (`MOD_VERSION`, `plugin.json` and `pyproject.toml`
  must agree), with a planted must-fail case. {#built-body}

**The validator is a static analyser and it shaped the code** (`claude plugin validate`, 2.1.337):
`$.state.get/set` take a literal `{ plugin, key }` written at the call or in a const of the SAME
file, so there is no generic `update($, ref, fn)`: `status.ts` holds one version-checked
read-modify-write per key; `types/index.d.ts` must be `export type ...` plus `declare module
'claude-code' { interface PluginState {...} }` (a bare `export {}` or a global interface is
refused); `$` may be passed to helpers, but never assigned (`S.$ = $` is an error). {#validator}

## Acceptance criteria {#acceptance}

Tallies: `green-245-ts2.log` is the head before the lead's `support.ts` edit (88 pass 5 fail, the
"at 71dc46d9" column); `green-245-ts3.log` is the head `df14ccd6` (93 pass 0 fail, the second column).

| AC | tests (`mod/tests/`) | at 71dc46d9 | at df14ccd6 |
|---|---|---|---|
| AC-1 | `handshake`: schema skew 39 + toast + status; equal hashes 40 + `vX≠vY`; register before `next(e)` | pass | pass |
| AC-2 | `handshake`: hub-down walk, global root skipped, 6 `DISCOVERY_CASES` rows | pass | pass |
| AC-3 | `routing`: new session after `/clear`; subagent `caller.agent_id` | pass | pass |
| AC-4, R4 | `routing`: spawn argv and stdin; busy, undialable never spawn; `rmx_bin: null`; typed spawn bodies | pass | pass |
| AC-5, R6, R7 | `health`: fast exit, graceful stop, crash loop, status line (5 cases), `http_error` | pass | pass |
| AC-6 | `outbox`: enqueue + replay once; a model write enqueues nothing | 1 of 5 pass | pass |
| AC-6 | `outbox`: overflow drop, 425 / `NotConfirmed` / busy pass, 3-day entry | fail (support) | pass |
| AC-7 | `agents`: `a1 → ch-builder`, answer unchanged | pass | pass |
| AC-8 (kit half) | `handshake`: register throw names an MCP server, tick and outbox read still run | pass | pass |
| AC-10 | `routing`: a rejecting `$.session.id()` leaves a `tool.call` line and an error result | pass | pass |
| AC-11 | `config`: `health_interval_s = 5` ticks every 5 s, no timer after `exit` | pass | pass |
| AC-12 | `clear`: tick sends the new session, marker fresh, `rmx.*` re-seeded, tool still answered | pass | pass |
| AC-12 | `clear` (in `outbox.test.ts`): an entry keeps its own session | fail (support) | pass |
| AC-13 | `result_shape`: 200 → `JSON.stringify(dict)`, 422 → `VerbError: ...`, warnings | pass | pass |
| AC-14 | `routing`: deadlines, submit-then-poll, engine abort busy / not confirmed | pass | pass |
| R2 (i), R13 | `sidecar`: held table, the sidecar cases | pass | pass |
| R5, R14 | `tests/test_mod_gates.py::test_the_manifest_declares_types_and_user_config` | pass | pass |
| R13 | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` and the unmutated control | fail (the 5) | pass |
| AC-9, AC-8 headless | the lead's probes | not built | not built |

Python, lane `green-245-final` (df14ccd6): `tests/test_mod_gates.py` 12 passed (at 71dc46d9,
`green-245-gates`: 10 passed, 2 failed, the two that run the whole TS suite, for the 5 above).
`green-245-guards`: the three recorders and `test_route_modes_match_24_5_r3s_table` 4 passed. `green-245-r1` (d3be0ef9): validate, manifest,
version guard passed. {#acceptance-body}

## The disputed helper (ruled) {#dispute}

`mod/tests/support.ts` `answers()['store.get']` is `value: clone(w.store.get(e.key))`, and `clone` is
`JSON.parse(JSON.stringify(x))`: a key never set (the outbox before the first enqueue) throws
`JSON Parse error: Unexpected identifier "undefined"`, in the kit world and in the harness. E lines
at the head: `outbox > an engineWrite absent + spawn-failed is enqueued with a key and replayed once
on the next up tick: AssertionError: expected 1 outbox entry, received 0`, and `Expected: 3 / 4 / 1 /
2, Received: 0` for the other four. The requirement is R8's first read of an empty `$.store`. The fix
is one line: `value: w.store.has(e.key) ? clone(w.store.get(e.key)) : undefined`. Production code is
unchanged by it: it does not catch a failing `$.store.get` (that would hide a failing memory path).
Ruled by the lead: the engine's `$.store.get` answers `undefined` for an unset key, RED's double was
wrong, and the lead's edit `7e91df19` is this line. {#dispute-body}

## Census of sites (the mechanisms) {#census}

- **Absent spawns, busy never does:** one `dispatch` in `route.ts`; `serveToolCall` and
  `engineWrite` both call it, and `spawnVerb` is reached from nowhere else (`rg -n spawnVerb mod/src`:
  the definition and `dispatch`). The hub tier is never spawned (a hub verb has no in-process path).
- **Typed error text `<Type>: <message>`:** `errText` in `session.ts`, used by the tool answer, every
  transcript line and the catch.
- **`$.state` references:** only `status.ts` (`rg -n "\$\.state" mod/src`).
- **`$.store` outbox:** only `outbox.ts`; `S.outbox` is the one count behind `outbox:N`.
- **Timers:** one `every` in `health.ts` (tick and marker); every callback checks the epoch.
- **Toasts:** `toast()` in `session.ts`; fast exit, crash loop, skew, `http_error`, outbox drops.
- **The three version places:** guarded by the new test.
- **Hook failure:** each of the four hooks has a `try` and a `.catch`.
{#census-body}

## Self-audit {#self-audit}

SA-1 real: `claude plugin validate mod` -> exit 0 (it loads the module and prints the hooks it found:
`session.start, session.end, tool.call{tool=?}, agent.spawn`, the state it writes `rmx.focus,
rmx.health`, the env it reads `HOME, REFMATRIX_ROOT, RMX_HOME`); `claude plugin test` on the head ->
`88 pass 5 fail` (`green-245-ts2.log`), the engine loading the mod as it does in a session. NOT run:
a real `claude -p --plugin-dir mod` session, a real daemon behind the socket, a real `rmx verb run`
spawn (the lead's probes: rows 17, 21, 23, 24, 30, AC-9, AC-8 headless).

SA-10 power: the tests are RED's, seen failing at `af5b39c2` for the reasons in
[[task-24.5-red-notes#tests]]; GREEN changed none. The one test GREEN added plants its must-fail
case: `test_the_mod_version_is_the_release_version` asserts a `plugin.json` at `0.0.0` and a
`version.ts` at `9.0.91.0` are each reported by name.

SA-8 handoff: [[#open]], each item with its owner.
{#self-audit-body}

## Amendment A1: a long socket path is undialable before any fetch {#a1}

The lead's amendment (re-probe row 21 on 2.1.337: a path of 104 or 124 bytes no longer rejects with
ENAMETOOLONG but with `ENOENT`, which the twin reads as absent, so the mod would spawn; 101 and 103
bytes dial). `storeTargetOf(f, op)` in `session.ts` is the one place a store `Target` is made (the
routing, the health tick, the focus seed and the outbox replay all call it): when the UTF-8 byte
length of the socket path is 104 or more (`SUN_PATH_MAX`) it throws `TransportUndialable` with the
classifier's words (`cannot dial the daemon for <path>: its socket path is too long for AF_UNIX
(macOS limit ~104 bytes); <op> was not sent — use a shorter store root`), before any `$.http.fetch`
and, since only `TransportAbsent` spawns, with no spawn. `classifyTransportError` is unchanged. No
test was added (the lead adds it). Probe, not a test of record: a scratch test over RED's
`support.ts` (`green-245-a1-probe.log`) gave, for 101 and 103 bytes, one fetch; for 104 and 124, an
error result `TransportUndialable: cannot dial the daemon for ...`, 0 fetches, 0 spawns. {#a1-body}

## Open {#open}

1. **Test runs outside the lane.** The lane's pytest message keeps the last 2,500 characters of
   `claude plugin test`, which hid the failures, so the per-test output came from
   `claude plugin test` on `git archive <committed sha> mod` in the scratchpad (a clean copy of a
   committed tree, no store touched): `green-245-ts1.log`, `-ts2.log`. The lane runs are the gate's.
2. **The support.ts line** ([[#dispute]]): done, merged at `d3c627be`; `$.store.get` of a missing
   key answering `undefined` is now the engine's documented behaviour (2.1.337 types, the lead).
3. **Not built, no AC pins them:** d8's `$.store` keys `discovery:<cwd>` and `settings` (discovery
   is asked once per session; a named `project` is cached in memory); the per-hook re-seed of R16
   (a changed session id marks the re-seed and the next tick does it, so a hook does not wait on two
   fetches); a `$.process.run` timeout's real shape (L480 (3); `rmx verb run` is given
   `timeoutMs` = the call's timeout or declared bound plus 5 s, so the CLI's own deadline answers
   first; row 30 is the lead's).
4. **Spec deviations the validator forced:** no generic `update($, ref, fn)` ([[#validator]]);
   `register`'s type is cast (`Register` takes one argument and the engine passes two).
5. **Unprobed engine behaviour the code assumes:** `$.clock.every` may return a cancel handle (a
   function or `{ cancel }`; if not, the epoch guard stops the callbacks); `isError` on a hook
   answer (AC-13's recorded refusal is the lead's, d4's fallback is `"error: <type>: <message>"`).
6. **TypeScript warnings:** `claude plugin validate` prints strict-mode warnings
   (`noUncheckedIndexedAccess`, `.ts` import suffix) for the new files as it does for 24.4's;
   none is an error and the gate is exit 0.
7. **Release bump** now touches three places (`pyproject.toml`, `plugin.json`, `mod/src/version.ts`);
   the version guard fails when one is missed. A generated `version.ts` would remove the third
   (a `modgen` change, not this task's).
8. **Not for GREEN:** AC-9, AC-8's headless half, rows 17, 21, 23, 24, 30 (the lead); bug-553.
{#open-body}
