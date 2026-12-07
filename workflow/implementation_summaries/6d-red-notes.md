---
gmd: "0.1"
id: task-6d-red-notes
title: "Task 6d RED notes: the bus wake (AC-1 to AC-15), each test's E line at the RED sha, the mutation it kills, the spec issues"
tags: [task, red, feature, bus, hub, mod, wake]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# Task 6d RED notes {#root}

rel: implements -> [[agent-brief-red-6d]]
rel: evidence-for -> [[task-6d-bus-wake#red]]

Branch `red-6d`, base `4388e761`, test sha `35a170e7`. No `src/` or `mod/src/` code. Python
runs: `workflow/review-output/red-6d-py1.log` (local lane slot rmxtest4, the mini answered
"unreachable, DID NOT RUN"): **26 failed, 16 passed** (the 16 are `test_bus.py`'s existing
tests). TS: `workflow/review-output/red-6d-ts1.log` (`test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file`,
rmxtest5): 1 failed, its quoted tally **149 pass, 13 fail**; per-test lines from
`claude plugin test mod` on a `git archive` of `35a170e7` in the scratchpad (bug-559), the same
149 / 13. {#summary}

## Orient {#orient}

- Memory recall (bus, `claude/channel`, bug-288, bug-487): the store answered `VerbBusyError:
  recall not confirmed within 25s`; nothing recalled.
- Context: `Bus`, `_op_bus_pub`, `CHANNEL_BUDGET_BYTES`, the mod kit, read in the clone
  (`bus.py`, `hub.py`, `verbs.py` `rmx_bus_*`, `verbs_host.py` `HubHandler`, `hook_budget.py`,
  `mod/tests/support.ts`, `mod/src/health.ts`, `handshake.ts`, `session.ts`, `stop.ts`).
- Registry: bug-288 (closed with the channel bridge's retirement, 24.8), bug-487 (a queued,
  never-woken teammate: the R2 gate's shape), bug-559 (the gate's truncated TS lines), bug-485
  (`daemon-concurrency`, write ops reported busy). No bus row in `memory-session`.
  {#orient-list}

## Tests and E lines {#tests}

Predicted lines are `#red-table`'s. Every Python test enters through `hub-http.sock` (a real
in-process `Hub` bound with `Hub._start_http_sock`, or `hub_main` / `make_hub`) or the CLI,
except AC-1's pre-ALTER read (a `Bus` on an old-schema `bus.db`, a storage migration).

| test (node) | AC | predicted | actual E line at `35a170e7` | mutation it kills |
|---|---|---|---|---|
| `tests/test_bus.py::test_wait_rules_echo_floor_cursor[ac2-address-session]` | 2 | `'Bus' object has no attribute 'wait'` | `AssertionError: ('rmx_bus_wait', 404, b'{"ok": false, "error": {"type": "UnknownVerb", "message": "no hub-tier verb \'rmx_bus_wait\' on this socket"}}')` | the address rule missing |
| `…[ac2-address-agent]` | 2 | same | same 404 line | the agent address missing |
| `…[ac2-reply]` | 2, 3 | same | same 404 line | the reply rule missing; echo of S's thread |
| `…[ac3-echo-address]` | 3 | same | same 404 line | the origin filter removed |
| `…[ac3-echo-channel]` | 3 | same | same 404 line | the origin filter removed (channel rule) |
| `…[ac3-echo-self-reply]` | 3 | same | same 404 line | the origin filter removed (reply rule) |
| `…[ac3-agent-to-main]` | 3 | same | same 404 line | echo filtered per session, not per loop |
| `…[ac3-star]` | 3 | same | same 404 line | a pattern matching `session:` |
| `…[ac3-session-pattern]` | 3 | same | `AssertionError: (404, b'{"ok": false, "error": {"type": "UnknownVerb", …}}')` | a `session:` pattern accepted |
| `…[ac4-floor]` | 4 | same | same 404 line | no floor (backlog on the first wait) |
| `…[ac4-address-unfloored]` | 4 | same | same 404 line | the floor applied to addresses |
| `…[ac4-consume-false]` | 4 | same | same 404 line | `consume=false` acking |
| `…[ac4-older-ack]` | 4 | same | same 404 line | the ack applied `ON CONFLICT` unguarded |
| `…[ac4-consume-true]` | 4 | same | same 404 line | the model's and the mod's keys differ |
| `tests/test_bus.py::test_render_caps_and_acks` | 5 | `'Bus' object has no attribute 'wait'` | `KeyError: 'bus_wake'` | acks over all 12; no cut; over the cap |
| `tests/test_bus.py::test_full_subscriber_queue_is_counted` | 7 | `… 'dropped'` | `AssertionError: rmx_bus_stats has no \`dropped\` count: {'totals': {'active': 2}, …}` | `except queue.Full: pass` kept |
| `tests/test_bus_retention.py::test_session_channels_are_reaped` | 8 | `AssertionError: session:… still active` | `AssertionError: session:… still active past 3.0d: {'f4c8067ff9dd', '0ade6a5546a1'}` | retention left to `global:queues` |
| `tests/test_recall_hook_budget.py::test_r1_hook_budget_table_names_every_channel_event_and_command` | 5 | `AssertionError: assert {…} == {…, 'bus_wake'}` | `AssertionError: assert {'compaction_...ion_pre', ...} == {'bus_wake', ...on_post', ...}` | the channel not in the table |
| `tests/test_recall_hook_budget.py::test_r1_env_override_and_non_integer` | 5 | (not predicted) | `ValueError: hook_budget: unknown channel 'bus_wake'; known: compaction_nudge, …` | the same (it reads `CHANNELS`) |
| `tests/test_hub_http.py::test_6d_pub_records_origin` | 1 | `KeyError: 'origin_session'` | `KeyError: 'origin_session'` | origin not passed to the op |
| `tests/test_hub_http.py::test_6d_wait_over_the_socket[address]` | 2 | `AssertionError: 404 UnknownVerb` | `AssertionError: (404, b'{"ok": false, "error": {"type": "UnknownVerb", …}}')` | the doorbell never rung |
| `…[agent]`, `…[reply]` | 2 | same | same 404 line | the same |
| `tests/test_hub_http.py::test_6d_wait_lane_bounds` | 6 | `AssertionError: 404 UnknownVerb` | `AssertionError: (404, b'{"ok": false, "error": {"type": "UnknownVerb", …}}')` | the wait on `hub-verb`; no clamp; `_stop` unread |
| `tests/test_hub_http.py::test_6d_cli_bus_wait` | 9 | `No such command 'wait'` | `AssertionError: (2, '', "Usage: rmx bus [OPTIONS] COMMAND [ARGS]...` (stderr: `Error: No such command 'wait'.`) | no CLI twin; no deferred tool / hub route |
| `tests/test_hub_http.py::test_the_recorded_hub_bodies_are_what_the_hub_answers` | 9 | (not predicted) | `AssertionError: mod/tests/fixtures/hub_bodies.ts is not what the host answers now:` (the fresh `bus_wait_wake` is a 404) | a stale recorded wake body |
| `mod/tests/wake.test.ts` "the recorded hub answer carries what the wake reads" | 10, 11 | (not predicted) | `AssertionError: expected the recorded rmx_bus_wait answer HUB_BODIES.bus_wait_wake` | the hub's delivery shape drifting from the mod's |
| wake "AC-10: a delivery to the session is submitted once …" | 10 | `expected 1 prompt.submit, got 0` | `AssertionError: expected 1 prompt.submit, got 0` | ack before the submit; `asUser` / `wait` set |
| wake "AC-10: a rejected submit sends no ack and says one line" | 10 | same | `AssertionError: expected a prompt.submit attempt, got none` | ack before the submit; a line per retry |
| wake "AC-11: a delivery to an agent is `session.send`" | 11 | same | `AssertionError: expected 1 session.send, got 0` | agent mail to the main loop |
| wake "AC-11: a rejected send … into the session's prompt" | 11 | same | `AssertionError: expected a session.send attempt, got none` | no fallback |
| wake "AC-12: no submit while a main-loop turn runs …" | 12 | same | `AssertionError: the mod stopped waiting during the turn` | submit on arrival |
| wake "AC-12: a subagent's `turn.start` holds nothing" | 12 | same | `AssertionError: expected 1 prompt.submit, got 0` | idle tracked for every loop |
| wake "AC-13: two deliveries 10 s apart …" | 13 | same | `AssertionError: expected 1 prompt.submit, got 0` | no 30 s gap |
| wake "AC-13: the 21st wake in an hour is held …" | 13 | same | `AssertionError: expected 20 wakes in the first 11 minutes, got 0` | no hourly cap; held mail acked |
| wake "AC-14: an absent hub is one line …" | 14 | same | `AssertionError: expected a wait, got none` | no back-off; a line per retry |
| `mod/tests/clear.test.ts` "after a sid change the next wait's `sessions` holds both sids" | 15 | `Cannot find module '../src/wake.ts'` | `AssertionError: expected an rmx_bus_wait request, received none` | the old sid dropped at `/clear` |
| clear "`session.end` reason `exit` stops every wait" | 15 | same | `AssertionError: expected an rmx_bus_wait request, received none` | the wake outside `stopTimers`' epoch |
| clear "`wake_channels` expands `{store}` …" | 15 | same | `AssertionError: expected an rmx_bus_wait request, received none` | the option unread |
| clear "`bus_wake: off` makes no wait" | 15 | same | **passes at RED** (issue 12) | the option ignored |

{#tests-table}

## Spec issues {#issues}

1. **Bus-level E line versus the entry point.** `#red-table` predicts `'Bus' object has no
   attribute 'wait'` for `test_bus.py`, a call on `Bus`; `#ac-method` and `#risk-wiring` say every
   Python AC enters through `hub-http.sock` or the CLI. RED followed `#ac-method`: `test_bus.py`
   binds a real in-process hub's verb socket per test, so the E lines are the 404; no `Bus.wait`
   signature is pinned, GREEN chooses it. {#i1}
2. **`to` and `rule` values.** D4 says each message carries `to` and `rule`, D5 each delivery `to`;
   neither gives the value. RED pins `to` as the recipient loop's address, `session:<S>` or
   `session:<S>:agent:<A>` (messages and deliveries alike), and `rule` as D4's words `address`,
   `reply`, `channel`. AC-11's "a delivery to `{agentId: A}`" is read as the agent's address. {#i2}
3. **`acks` is opaque.** Its shape is unstated. Python hands an answer's (or a delivery's) `acks`
   back as `ack`; the mod tests check the next wait's `ack` equals the one delivery's `acks` (with
   one delivery an answer's `acks` and the delivery's are the same under either reading). {#i3}
4. **The mod tests do not read the recorded body for their deliveries.** `#ac-method` says the
   mod ACs use the hub's bodies recorded by `test_hub_http.py`. Until GREEN records them the
   fixture has no wake body, so every behavioural test would fail on a missing fixture, not on
   the wake. The tests build D5-shaped deliveries; the recording is pinned by the recorder test
   (`bus_wait_wake`, a fresh child hub per recording so its seqs repeat; ids and stamps become
   placeholders) and by one TS test that reads it for `to`, `text`, `acks`, `held`. {#i4}
5. **`hook_budget._check_tables` refuses a channel on no hook command and no event.**
   `bus_wake` is the mod's, carried by no generated hook; "G2's one table" does not say where it
   is placed. GREEN needs a place like `_NON_R0_EVENT_CHANNELS`, else the module fails at import.
   Adding it to `CHANNELS` also fails `test_r1_env_override_and_non_integer` (unpredicted). {#i5}
6. **CLI spelling.** Unstated. RED pins `rmx bus wait <channels…> --agent A --timeout-s N --json`
   (channels positional, as `rmx bus read`); `test_verb_parity.py`'s default parity applies. {#i6}
7. **Timing bounds.** AC-2 "within 1 s" is asserted under 1.5 s from the publish (the wait's
   budget is 5 s); AC-6 "within 1.5 s" under 2.0 s from the stop; the 503 "at once" under 2 s. {#i7}
8. **AC-7's log line** is matched as a new `hub.log` line with `drop` or `full` in it, exactly
   one for two drops; `dropped` is a top-level key of `rmx_bus_stats`, at least 2. {#i8}
9. **AC-5's cut count.** "N B more" may count the decoded body or the stored JSON: RED accepts
   N from `len(body) - 2004` to `stored_bytes - 2000`; the cut line names the message's channel.
   The header is matched by `\bdata\b` and `\bnot\b.{0,40}\b(person|user)`, and the text must
   carry the id, the sender, `mcp__rmx__bus_pub` and `reply_to`. {#i9}
10. **The status, toast and line texts the mod tests read.** A wake line names `wake`,
    `bus_wait`, `prompt.submit` or `session.send`; the held toast says `held`; the status leg
    reads `wake: N held`; a status containing `wake` is the AC-14 note. {#i10}
11. **"One line" under retries.** A rejected submit redelivers each second (`consume=false`);
    RED reads AC-10's and AC-11's "one line" with D9 (one line per distinct error episode). {#i11}
12. **`bus_wake: off` passes at RED.** A "makes none" case cannot fail before the wake exists;
    its control (the hub was asked `rmx_queues`) shows the mod ran. Its mutation (the option
    ignored) is killed once GREEN builds the wake. {#i12}
13. **AC-12's re-wait** is looked for after `turn.complete` plus `advance(0)`, so a
    `$.clock.after(0)` counts as at once. {#i13}
14. **The fixture.** `bus_wake_rows.json` keeps the bodies as strings of the same stored JSON
    length (`stored_bytes`, the spec's 36,750 B) and line count; the topic `thiquet` became
    `proj-b`, `cliquedb` `proj-a`, `cliquedb-claude` `sender-a`. The generator ran from the
    scratchpad against the copy, read-only; it is not committed. {#i14}
15. **The kit.** `support.ts` gained two harness-only answers, `prompt.submit` and
    `session.send` (with `submitDeny` / `sendDeny`); kit mode is untouched because there
    `prompt.submit` is also the event the mod hooks. Their `workflow/test_mock_registry.md` row is
    not written (the spec lists the registry under `#files`; the lead names its owner). {#i15}

{#issues-list}

## Self-audit {#self-audit}

- **SA-1** ran for real: both lanes at `35a170e7`, logs named above; the TS per-test lines from
  the archive run.
- **SA-2** entry points: `hub-http.sock` (14 rule cases, render, dropped, origin, socket wait,
  lane bounds), the CLI (`rmx bus pub`, `rmx bus wait`), the hub's real retention sweep, the mod's
  `register` with fired hooks.
- **SA-3** census: the spec's `#census` list; this RED touches no `src/`.
- **SA-4** bounded: every wait has `timeout_s` 1 or 5 (60 only to read the clamp, ended by a
  publish at 0.3 s); futures under `HANG_GUARD_S`.
- **SA-5** busy versus absent: AC-14 tests both back-offs apart.
- **SA-6** each guard has a case that reaches it (echo, floor, lane full, rate, idle).
- **SA-7** loud: AC-7's counted drop and AC-14's one line.
- **SA-8** nothing handed off on paper: issue 15's registry row is named for the lead.
- **SA-9** latency is measured from the publish (AC-2), as `#risk-measure` says.
- **SA-10** each row names its mutation; `bus_wake: off` is the one test that cannot fail before
  the wake exists (issue 12).

{#self-audit-list}
