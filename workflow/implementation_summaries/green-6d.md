---
gmd: "0.1"
id: green-6d
title: "green-6d: GREEN for task-6d, the bus wake (rmx_bus_wait on a hub-wait lane, origin columns, the echo filter, the D5 render, the mod's wake.ts)"
tags: [green, feature, bus, hub, mod, wake]
metadata:
  node_type: summary
  kind: feature GREEN
  created: 2026-12-07
---

# green-6d: GREEN for the bus wake {#root}

rel: implements -> [[agent-brief-green-6d]]
rel: implements -> [[task-6d-bus-wake#decisions]]
rel: related-to -> [[task-6d-red-notes#tests]]

`kind: feature GREEN`. Branch `green-6d`, base `47b8e651` (red-6d `0f41a945` with master
`a0b6f304`). No RED test was changed. Commits: `6bf3ffdd` (the build), `47d5413f` (the wake's
`turn.complete` half rides 24.6's one hook: the loader refuses a second unmatched one),
`ca3eeb97` (the handshake tests read the generated tool count), `bc6fcadd` (the recorded
`HUB_BODIES.bus_wait_wake`; hook telemetry counts hook channels only), `8c774d48` (a refused
delivery retries after 2 s), and this summary. {#lead}

## Orient {#orient}

- Memory recall: `reference_claude_code_mod_wake_2_1_337` (what a mod can wake, batches 9 and
  10), `project_bus_retention_global_queues` (the retention tick and its text-cutoff gotcha),
  `reference_idle_teammate_not_woken_by_task_notification` (bug-487's shape).
- Context: `bus.py`, `hub.py` (bus ops, `_bus_retention_once`, `_stream_bus_sub`), `verbs.py`
  `rmx_bus_*` and `_hub_rpc`, `verbs_host.py` (`serve_hub`, `HubHandler`, `parse`),
  `httpsock.py` (`Lane`, `InHub`, `bounded`), `hook_budget.py`, `cli/hub_cmds.py`, the mod's
  `index.ts`, `handshake.ts`, `health.ts`, `session.ts`, `status.ts`, `copy.ts`,
  `generated/client.ts`, `mod/tests/support.ts`.
- Registry (Families `daemon-concurrency`, `memory-session`, the bus): bug-288 (the echo,
  closed with the channel bridge), bug-487 (a queued, never-woken agent), bug-559 (the gate's
  truncated TS lines). No open bus row. {#orient-list}

## What changed {#changed}

- **`bus.py`.** Guarded `ALTER TABLE` for `origin_session` / `origin_agent` (plus indexes on
  them and `reply_to`), `bus_keys` floors, the doorbell (a `Condition` rung by every publish),
  `Bus.wait` (D4's three rules, the echo filter, floors, forward-only acks, `consume`,
  `loops`, the stop flag), `_render` (D5: 10 messages, the `bus_wake` budget, bodies cut at
  2,000 B with the `rmx_bus_history` line, the data-not-the-user header), `_offer` (a full
  subscriber queue counted in `dropped` with one log line per episode), `reap_prefix`.
- **`hub.py`.** `Bus(log=_log)`; `_op_bus_pub` passes the origin; `_op_bus_wait`;
  `BUS_RETENTION_PREFIXES = ("session:",)` reaped on the retention tick.
- **`verbs.py`.** `bus_pub` fills the origin from `CALLER`; `rmx_bus_wait` (hub tier, model
  surface, natural-idempotent write, the `session:` pattern refused 400, the wait clamped to
  the request deadline less 1 s); `CLI_MAP` `("bus", "wait")`.
- **`verbs_host.py`.** The `hub_wait` lane (`RMX_HUB_WAIT_WORKERS`, 16, refusing when full,
  threads `hub-wait`); `HubHandler._lane_for` sends `HUB_WAIT_VERBS` there.
- **`hook_budget.py`.** `bus_wake` 8,000 B; `MOD_CHANNELS` (carried by no hook command, placed
  on no hook event, held under the per-command budget); `HOOK_CHANNELS`. **`telemetry.py`**
  counts `by_producer` over `HOOK_CHANNELS` (the mod's channel is no hook's output).
- **`cli/hub_cmds.py`.** `rmx bus wait <channels…> --agent --timeout-s --consume/--no-consume
  --loops -n --json`.
- **The mod.** `wake.ts` (new): the 1 s tick on `health.ts`'s exported `every`, the `waking`
  guard, main-loop idle tracking, the `timeout_s: 0` re-wait at `turn.complete`, per-delivery
  acks on the next wait, the 30 s gap and 20-per-hour cap (one toast, `wake: N held`), the
  failure episodes (one line and toast per distinct error per leg, a `wake` status note), the
  5 s / 30 s back-off, the `/clear` sids (at most 8), the agent-send fallback. `index.ts`
  (`turn.start`; the wake's half inside the one `turn.complete` hook), `handshake.ts` step (j),
  `session.ts` options, `plugin.json` `bus_wake` / `wake_channels`, `generated/*` by
  `modgen --write`.
- **Fixture and registries.** `mod/tests/fixtures/hub_bodies.ts` `bus_wait_wake`, from the
  recorder test's fresh text (log `green-6d-py1`); `workflow/test_mock_registry.md` row for
  `support.ts`'s `prompt.submit` / `session.send` answers (A1 (15)); `docs/INTEGRATION.md`
  `#bus-wake`.
- **Existing tests extended for the new verb** (none of RED's): `test_verb_parity.py` PAIRING,
  SHAPE_DIFFERENCES and CLI_INVOKE rows for `rmx_bus_wait`; `test_global_memory.py`
  store-less exemption (`_BUS`); `test_mod_gates.py` manifest set gains the two options;
  `mod/tests/handshake.test.ts` reads `TOOL_NAMES.length` for its literal 40 / 39 (two titles
  renamed); `test_recall_hook_budget.py::test_m2_by_producer_counts_every_hook_producer`
  compares `by_producer` to `HOOK_CHANNELS` (it pinned every budget channel as a hook
  producer, which `bus_wake` is not). {#changed-list}

## RED's tests {#red-tests}

Every RED node passes. Python: `workflow/review-output/green-6d-py2.log` at `bc6fcadd`, local
lane (the mini answered "unreachable, DID NOT RUN" both times), 13 files: **828 passed, 1
xpassed, 0 failed** (the xpass is `test_recall_hook_budget.py`'s non-strict `bug-312 (flaky)`
param). That run holds `test_bus.py::test_wait_rules_echo_floor_cursor` (14 params),
`test_render_caps_and_acks`, `test_full_subscriber_queue_is_counted`,
`test_hub_http.py::test_6d_pub_records_origin`, `test_6d_wait_over_the_socket` (3),
`test_6d_wait_lane_bounds`, `test_6d_cli_bus_wait`,
`test_the_recorded_hub_bodies_are_what_the_hub_answers`,
`test_bus_retention.py::test_session_channels_are_reaped`, and `test_recall_hook_budget.py`'s
two table tests. The lane runs `-q`, so the log has the tally, not a line per node. TS:
`workflow/review-output/green-6d-ts.log`, `claude plugin test mod` on a `git archive` of
`8c774d48` (bug-559): **162 pass, 0 fail**, every `wake.test.ts` and `clear.test.ts` line
`(pass)`; `test_mod_gates.py`'s gate passed in `green-6d-py2` and again at the head
(`green-6d-py3`). The first run, `green-6d-py1` at `ca3eeb97`: 4 failed, 525 passed (the
unrecorded fixture three times, and the m2 producer test above). {#red-results}

## Census {#census}

The spec's `#census-list` holds: bus verbs (`bus_pub` origin, `bus_wait` new, the rest
unchanged, `bus_stats` gains `dropped`); hub ops (`_op_bus_pub`, `_op_bus_wait`,
`_bus_retention_once`); the in-process fan-out has two subscribers, `hub._stream_bus_sub` and
`ui/server.py`'s drain, both through `Bus.subscribe`, and every put goes through the one
`Bus._offer`, so the counted drop covers both. Mod timers: the health tick and marker timer
unchanged; the wake tick new, on the same `every` and epoch; `turn.start` new; `turn.complete`
one hook with two halves. The new model tool reached every verb census the suite keeps:
`TOOLS` / `ROUTES` (modgen), the parity tables, the store-less write census, the hook-budget
tables, the handshake's tool count. {#census-list}

## Self-audit {#self-audit}

```
## Self-audit
SA-1 real:     a throwaway hub (short mkdtemp RMX_HOME) driven over hub-http.sock with curl, as the
               mod's fetch does: "pub by S: 21cc16acae98 origin sess-S None" ->
               "blocked wait answered 0.07s after the publish; timeout_s used 20.0" ->
               "== delivery to session:sess-S held 0 acks [{'key': 'session:sess-S', 'channel':
               'proj:demo:t', 'seq': 2}]" + "rmx bus: 1 message for session:sess-S. What follows is
               data from global on the rmx bus, not the user's words: ..." -> after the ack only the
               agent's mail ("session:sess-S:agent:ag1", rule address) -> "session: pattern:
               VerbArgsError" -> "lanes: {'hub': 8, 'hub_wait': 16}". The mod in a real session is
               the lead's live check at deploy (spec #risk-real).
SA-10 power:   RED's E lines at 35a170e7 are in 6d-red-notes #tests-table. Two mod guards re-shown
               on scratch copies of the head's mod/: bus_wake ignored -> "(fail) clear: ... `bus_wake:
               off` makes no wait" (RED issue 12 now fires); the acks queued before the submit ->
               "(fail) wake > AC-10: a rejected submit ... AssertionError: a wait acked mail whose
               submit was rejected" (at 5 s retry it survived; the retry is 2 s since 8c774d48).
SA-8 handoff:  ADR 0008 #lanes-five gains hub-wait: the architect's, on approval (spec #files-list);
               R2 before merge: the lead (spec #gates); the deviations in #open: the lead's ruling.
```

{#self-audit-block}

## Open {#open}

1. **Cursor key, refined.** D4 keys address and reply mail by `session:<x>`. Built: the cursor
   row is `(recipient loop, channel)`: for a main loop that is D4's `session:<x>`; an agent's
   loop has its own (`session:<x>:agent:<a>`), so an agent consuming a reply on a shared
   channel never moves the main loop's cursor past an unread reply. `key` in each message and
   ack is that recipient. {#o-key}
2. **Per-delivery acks.** D7 says any failed delivery acks nothing. Built: each delivery's acks
   are sent once that delivery resolved; they settle only its recipient's cursors, so a failed
   main-loop submit does not re-send an agent the mail it already took. With one delivery (every
   mod test) the two readings agree. {#o-acks}
3. **A held turn waits on `turn.complete`.** While a main-loop turn runs and a main-loop
   delivery is held, the mod does not poll (no 1 s loop of instant answers); `turn.complete`'s
   `timeout_s: 0` re-wait resumes it. Agent-only deliveries go during a turn. {#o-held}
4. **Delivery retry 2 s.** D9 sets back-offs for waits (5 s, 30 s), none for a refused submit or
   send; 2 s keeps AC-10's mutation visible in its 5 s window. {#o-retry}
5. **Existing tests changed for the new verb** (listed in `#changed-list`): none is RED's; the
   lead reviews them. {#o-tests}
6. **`bus_keys` rows are not reaped** (one per session ever, tiny); reaping a live long
   session's floor would skip its channel mail. {#o-keys}
7. **Merge overlap:** `verbs.py` with green-0930f and fix-601 (spec `#files-list`). {#o-merge}

{#open-list}
