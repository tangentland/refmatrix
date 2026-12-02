---
gmd: "0.1"
id: impl-task-24.3-hub-http-discovery
title: "Task 24.3 GREEN: the hub serves the mod's global tier on hub-http.sock (discovery, global memory, federated and bus verbs, the 25 s rule)"
tags: [implementation-summary, green, mod, plan-24, task-24-3, hub, http, discovery]
metadata:
  node_type: implementation-summary
  status: complete-with-open-items
  kind: feature GREEN
  created: 2026-12-02
---

# green-243: the hub's verb socket {#root}

rel: implements -> [[agent-brief-green-243#root]]
rel: implements -> [[task-24.3-hub-http-discovery#acceptance]]
rel: derives-from -> [[task-24.3-red-notes]]
rel: related-to -> [[refmatrix/adr-0008-two-tier-verb-host]]

kind: feature GREEN (L415). Branch `green-243`, base `c1e7f198`. No test was written or changed.
Src head `d8dbcfb1` (the later commits add and remove two temporary diagnostic test files, see
[[#open]]). Lane runs used: 8 of 12, all `scripts/lane-local.sh` slot rmxtest4 (group B), logs
`workflow/review-output/green-243-{1,dbg,dbg2,2,3,4,5,chk}.log`. {#head}

## Orient {#orient}

- Memory recall on the hub HTTP tier, discovery, global writes: one memory, "the shared memory daemon is
  the hub's global store" (confirms d6: the global store is a store with partition `global`).
- Context: `hub.py` (`Hub.run`, `serve_sock`, `_handle`, `OPS`), `httpsock`, `verbs_host` (`parse`,
  `Handler`, `map_for`), `verbs.py` (`global_write`, `_dial`, `_hub_rpc`, the memory, canon and refine
  verbs), `discovery.py`, `mcp._target_root`, `cli._root`, `daemon.call` / `_inproc_call`.
- Registry: bug-389 (one cwd walk: `resolve_root` is now `store_for_cwd`'s walk), bug-471 (every root
  here is under a short `/tmp` dir, HOME and RMX_HOME redirected), bug-487 (lane runs in the
  foreground; one run of 15 min went to the background and was read from its output file),
  bug-479 (the two census failures below are its E lines, at base). No earlier row has the
  hub-in-process-dispatch mechanism.

## What was built {#built}

- **R1.** `hub.hub_http_sock_path()`; `Hub._start_http_sock` binds it 0600 through `httpsock` and the
  verb host (`VerbHost.serve_hub`), before `hub.sock` accepts (a ping answered means it is bound or its
  absence is in `hub_info`; the spec said "after hub.sock": the bind order is reversed on purpose). Every
  refusal (`RMX_HUB_HTTP=0`, a path over 103 bytes, no host, a bind error) is `http_error` plus a
  `hub.log` line; `hub.sock` serves on. `hub_info` / `rmx hub status` carry `http_sock`, `http_error`;
  `rmx hub status --json` is new. `Hub.shutdown` stops it and unlinks the socket.
  `httpsock.load_host()` imports the host when none is registered (a bare `Hub(...).run()`, which RED's
  child hubs do): see [[#open]] 1.
- **R2.** `rmx_discover` (engine, hub tier) and `rmx discover` (CLI twin, in `CLI_MAP`). One of `cwd` /
  `project`; answers the spec's record plus `rmx_bin` and `rmx_bin_error` in every state. No store: 200
  with `store_root`, `state` and `rmx_bin` null (L438 (7)). `rmx_bin` is the identity's, else the store's
  launchd plist `ProgramArguments[0]` (`discovery.rmx_bin_for`), else null.
- **R3.** `discovery._store_walk` is the ONE walk (slug rule, then the nearest non-global `.refmatrix`);
  `resolve_root` = walk or the global store; `store_for_cwd` = `$REFMATRIX_ROOT` (`discovery.env_root`) or
  the walk, else None. `mcp._target_root` calls it (it gains the slug rule and the global exclusion);
  `cli._root` is unchanged (it calls `resolve_root`). `discovery.root_for_project` replaces
  `mcp._resolve_project_root`'s body (which now calls it).
- **R4, R9 (L438 (2), (3)).** `parse(..., hub=True)` in `verbs_host`: `_hub_scope` (a `scope` other than
  `global` on a `tier="both"` request is 400 before dispatch, whether or not the verb has a `scope`
  parameter; no scope is global) and `_hub_refusal` (submit, a store-only action, a (verb, action)
  declared over 25 s or unbounded and not in the verb's `hub_clamped`: 422 `HubJobUnsupported` naming the
  action, the limit and the CLI command). The hub-served set is data on the `@verb`: `hub_actions` and
  `hub_clamped` (new `Verb` fields, `tier="both"` only); the declared `timeouts` are unchanged.
- **The 25 s clamp, one choke point.** `httpsock.InHub` (the hub's marker, its own thread-local slot) and
  `httpsock.bounded(timeout)`; `daemon.call` bounds every attempt by the request's deadline, `verbs._dial`
  and `verbs.global_write` read the same helper. `_memory_add_write` routes every add on the hub through
  `global_write` (so `rmx_memory` action `add` and `rmx_memory_add` share it). A hub write's `NotConfirmed`
  says "the hub waits at most <deadline>s for a global write".
- **R5, d7 (L438 (4)).** `rmx_memory`, `rmx_memory_add`, `rmx_memory_recall` are `tier="both"`;
  `rmx_canon` is `tier="both"` with `hub_actions={"find"}` (`link` and `siblings` answer 404 naming the
  store's socket); `rmx_refine` is `tier="hub"` (the rest were already). `Hub.dispatch` is the one op
  handler `hub.sock` and the hub's host run; `verbs._hub_rpc` calls it in process when `InHub` is set.
  `Hub.root` is the global store, the hub host's `root`.
- **R7, R8.** `HubHandler` (a `Handler` subclass: the hub's `parse`, one lane `hub-verb`, default 8,
  `RMX_HUB_VERB_WORKERS`, the `InHub` marker, the hub's log). Telemetry rows go to the global root's
  `cli.log` through the host's one `_row`. The `Handler` gained five small seams (`_parse`, `_lane_for`,
  `note`, `_invalidated`, `_marker`); the store host's behaviour is unchanged.
- Keyed writes on the hub: a `transaction` key rides the `memory_add` op to the global daemon as in a
  store's host (`daemon._keyed_args` / `_settle_keyed`, shared with `_inproc_call`); class-`None` keys use
  the host's marker file in the hub home, pruned by the hub's existing alert tick.

## Acceptance criteria {#acceptance}

After L439 (the lead's test edits merged at `7dc9737c`, `39d76ffc` and `d12b5dfb`; `rmx_memory` `promote`
made store-tier by `ba1b46a6`), lane slot rmxtest4:

- `green-243-6.log` (`ba1b46a6`; `test_hub_http`, `test_verb_parity`, `test_store_identity`,
  `test_verb_host_http`): 303 passed, 2 failed (the parity tables, since edited by the lead).
- `green-243-7.log` (`39d76ffc`; `test_hub_http`, `test_verb_parity`, `test_runtime_identity_surface`):
  "261 passed in 55.61s", exit 1: the sandbox leak check (bug-229), see [[#leak]].
- `green-243-8.log` (`39d76ffc`; `test_hub_http` alone): "45 passed in 46.25s", exit 1, the same leak.
- `green-243-9.log` (probe `d4bc1f8f` = `39d76ffc` plus one line in `hub_main`, branch
  `green-243-probe-watchdog`, not for merge): "45 passed in 43.00s", exit 0, no leak.
- `green-243-10.log` (merged `d12b5dfb`, the lead's `34cc747d` carries that same line; `test_hub_http`,
  `test_verb_parity`, `test_runtime_identity_surface`): **"261 passed in 52.99s", exit 0, no leak.**

The two census failures (`test_l2_the_engine_imports_of_verbs_do_not_rise`,
`test_a_member_reads_the_core_late_and_holds_no_global`) are bug-479, failing the same way at base; they
are not in the final run's files.

Verb parity, store identity, census, MCP, the 24.2 host, instruction and hook tests, `green-243-2.log`
(`b972a5c9`, 17 files): 13 failed, 1332 passed, of which: 5 are the above, 3 `test_hub.py` shutdown tests
and 1 of `test_runtime_identity_surface.py` (the 3 fixed by `d8dbcfb1`; the 1 is the lead's, [[#open]] 4), 2
`test_verb_parity.py` ([[#open]] 4), 2 `test_import_layering_census.py` (bug-479's E lines at base,
`handoff.py: 2 imports of refmatrix.verbs, ratchet 1` and `state_cmds.py:427`; I added no import of `verbs`
to the engine). `green-243-4.log` (9 files, hooks, recall budget, verbs, MCP session): 454 passed, 1 xpassed.
`green-243-5.log` (git hooks, lanes): 186 passed.

## Census of sites (class fix) {#census}

- Every dial from a verb to a store daemon goes through `daemon.call`: the one clamp. The other
  `daemon_mod.call` sites in `verbs.py` (lines 546, 978, 2234, 2241) reach it too. A write path that
  bypassed it would need its own socket.
- Every verb-to-hub call is `_hub_rpc` (checked with `grep`: 14 callers, one boundary).
- `_memory_add_write` is the one add-to-global site; `rmx_memory` action `add` and `rmx_memory_add` both
  end there. Other `rmx_memory` write actions on the hub dial `daemon.call` with root = the global store.
- The cwd walk: `cli._root`, `instructions._opens_user_store`, `mcp._target_root`, `rmx_discover` all end in
  `discovery._store_walk` (the `instructions.store_tree` walk of bug-395 is still its own; not touched).

## Self-audit {#self-audit}

```
SA-1 real:     rmx discover --cwd <store dir> (throwaway HOME/RMX_HOME under /tmp) -> {"store_root": ".../p/.refmatrix",
               "state": "absent", "pid": null, "rmx_bin": null, "hub": {"version": "0.90.4", ...}};
               --cwd <dir with no store> -> {"store_root": null, "state": null, ...};
               rmx hub status --json (no hub) -> {"running": false, "sock": ..., "home": ...}.
               A real hub (in process, headless, throwaway root) answered rmx_projects, rmx_discover,
               rmx_memory_add, recall, scope both (400), dedup (422 HubJobUnsupported), canon link (404),
               bus pub (200), rmx_context (404), and on a real held global daemon rmx_memory forget at
               the default budget: 503 NotConfirmed after 25.0 s "...did not answer within 24.9841s ...
               (the hub waits at most 25s for a global write; it is not retried)".
SA-10 power:   RED's notes list each test's E line at base (43 failed, 1 passed at 4b3c32c9,
               workflow/review-output/red-243-base-5.log); no test was written here.
               The 5 still failing: items 2 and 3 of the open list, with their E lines.
SA-8 handoff:  open items below; none is on paper only: 1 -> lead ruling on the engine's host load,
               2/3 -> RED test repairs, 4 -> the lead's edits (L421 (7)), 5, 6 -> POP rows 24.4 / 24.5.
```

## The leaked daemon {#leak}

Runs -7 and -8 passed every test and exited 1: one `daemon start --no-watch` process, spawned in
`test_ac7_a_global_write_on_a_held_daemon_is_clamped_to_25s_at_the_default_budget`, outlived the session,
on `r/<n>/.refmatrix`, the test's own per-test store (`REFMATRIX_ROOT`), not the held global store.

- **Who spawned it:** `Watchdog._check` through `_restart` (`hub.py`), not `global_write` or
  `ensure_global_daemon` (their spawn passes `-p global`; this argv has no `-p`). The module-scoped
  `hub_main` hub of `tests/test_hub_http.py` runs in the test process with its watchdog on (15 s tick).
  `discovery.discover_roots` adds `$REFMATRIX_ROOT`, the per-test store, which has no daemon; two
  consecutive "no-process" ticks restart it. Only the 25 s test spans two ticks under one per-test root.
  Reproduced in a scratch script (`RMX_HUB_WATCH_INTERVAL=1`, an empty `REFMATRIX_ROOT`): `hub.log` says
  "watchdog spawned daemon for <that root>".
- **Not a src bug; busy is not absent on both spawn paths.** `global_write` reads `daemon_status` (a live
  rmx pid that does not answer is busy: `VerbBusyError`, no spawn); the watchdog restarts only a daemon
  with no live pid, never one with a live pid and a heartbeat under 60 s. A real busy global daemon never
  gets a second one beside it. `HeldWriterDaemon` writes `rmxd.pid`, so the fixture is realistic too.
- **Fix: the lead's test edit** `34cc747d`: `h.watchdog.interval = 3600.0` in `hub_main`, so the
  in-process hub's watchdog ticks once. Run -9 (the probe) and -10 (merged) exit 0 with no leak. No bug
  row.

## Open {#open}

Items 2 and 3 were ruled by L439 and are closed: promote is store-tier (404 on the hub), the AC-3 reads
poll. They are kept for the record.

1. **The hub loads the verb host itself** (`httpsock.load_host`, an `importlib` import by name). ADR 0008
   says the CLI entries import `verbs_host` and the engine never imports `verbs`; `hub_start` now does
   import it, but RED's child hubs run bare `Hub(port=0).run()`, which binds no socket without it. The
   layering census counts only `import refmatrix.verbs`, so it passes; the lead rules whether the ADR
   gets a line for it.
2. **RED test fault, AC-7 (2 tests):** `test_ac7_a_global_promote_on_a_held_daemon_is_not_confirmed_within_the_deadline`
   and `..._is_clamped_to_25s_at_the_default_budget`. E: `assert (422, 'VerbError') == (503, 'NotConfirmed')`,
   body `no memory matching the id/name`. On the hub the root IS the global store, so `promote`'s first leg is
   a lock-free read of a name that does not exist; the held writer is never touched. `rmx_memory` `forget`
   (or `add`) in `PROMOTE` passes both (scratch run `green-243-chk.log`).
3. **RED test fault, AC-3 (3 tests):** `test_ac3_memory_add_over_the_hub_socket_lands_in_the_global_store`,
   `test_ac3_no_scope_means_global_for_add_and_for_recall` (E: `Error: no global memory matching '<name>'`),
   `test_ac3_the_rmx_memory_add_action_and_a_global_recall_run_on_the_hub` (E: `assert
   'hub-http-ac3-action' in ['hub-http-ac3-note']`). The global daemon serves reads from its snapshot
   (`_request_snapshot`, debounce 250 ms): measured 0.3 to 0.57 s until an add is readable, so a read at once
   misses it. A `wait_for` on the read passes all three. No snapshot-per-write was added.
4. **Existing tests the lead edits (L421 (7)):** `tests/test_verb_parity.py::test_pairing_covers_every_cli_twin`
   and `::test_every_cli_twin_declares_its_wiring_class`, E `AssertionError: ['rmx_discover']`: `PAIRING`
   needs `"rmx_discover": (("discover",), {}, set())` (its `cwd` and `project` options have the verb's
   defaults) and `CLI_INVOKE` needs an entry for `["discover", "--cwd", ...]`.
   `tests/test_runtime_identity_surface.py::test_hub_info_carries_identity`, E `AttributeError: 'FakeHub'
   object has no attribute '_http_sock'`: `FakeHub` needs `_http_sock = None` and `_http_error = None`
   (the requirement: `hub_info` carries them).
5. **Not built, by the spec:** `python -m refmatrix.modgen --discovery-cases` (R3's table; 24.4's generator
   does not exist). `hub_actions` / `hub_clamped` are not in `verb_schema()` entries (adding keys changes
   every entry and `tests/test_store_identity.py`'s pinned key set); 24.4 reads them from `VERBS` or the
   lead adds them to the export.
6. **Left as the spec has them:** 24.5's use of `rmx_bin_error`, a hub job lane (a 24.8 candidate, d14),
   keyed writes on the hub reply `replayed` only from the global daemon's own answer.
