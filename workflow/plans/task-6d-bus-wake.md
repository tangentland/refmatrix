---
gmd: "0.1"
id: task-6d-bus-wake
title: "Task 6d: the bus wake: the mod long-polls the hub with rmx_bus_wait and delivers a bus message into the session or agent it is addressed to (0.93.0, L527, L530)"
tags: [task, spec, mod, bus, hub, wake, process-v2]
metadata:
  node_type: task
  status: approved
  created: 2026-12-06
  updated: 2026-12-06
  author: ch-architect (Opus 5.5, arch-6d)
---

# Task 6d: the bus wake {#root}

**Goal.** A bus message addressed to a session, to one of its agents, or replying to what that
session published, reaches it without a poll: the mod long-polls the hub (`rmx_bus_wait`) and
starts a turn with `$.prompt.submit` (session) or `$.session.send` (agent). It replaces
`claude/channel` for Claude Code sessions (gone since 24.8, L502) and is the transport row 7a's
monitor pushes a stall through. Feature kind: RED, then GREEN. {#goal}

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[ledger-rulings#rulings-table]]
rel: depends-on -> [[mod-probe-batch9-results#results]]
rel: derives-from -> [[task-24.3-hub-http-discovery#r6]]
rel: derives-from -> [[task-24.5-mod-core#r10]]
rel: amends -> [[refmatrix/adr-0008-two-tier-verb-host#lanes-five]]

**R1 gate: passed.** A timer's `$.prompt.submit` wakes an idle session, interactive and
headless; `wait: false` enters a running turn at its next step; the submitting mod's own
`prompt.submit` hook does not hear its submits ([[mod-probe-batch9-results#meaning]]). It does
hear the woken turn's `turn.start` and `turn.complete`, and the submit resolves as that turn
starts (`logs/interactive-rp11.log` lines 2-5): D6's idle tracking and D7's ack-on-resolve read
those, never the prompt hook. **R2
gate (the lead, batch 10, before GREEN merges):** a timer's `$.session.send({ to: { agentId } })`
starts a turn in an idle teammate (the API says so; it resolves "once queued", so a queued,
never-woken message would be silent, bug-487's shape). If it reads no, AC-11's fallback (the
text into the lead's session, naming the agent) becomes the only path. {#gates}

## Decisions {#decisions}

- **D1 Who receives.** Addresses are channels: `session:<sid>` (the main loop) and
  `session:<sid>:agent:<agentId>` (an agent of that session). A message also reaches the loop
  that published its parent (`reply_to`): a reply comes back to who asked. Channel
  subscriptions are opt-in patterns, plugin option `wake_channels` (default `proj:{store}:*`,
  what `claude/channel` forwarded less `global:*`, whose 30-minute `global:queues` alert would
  wake every session); they reach the main loop. A pattern never matches a `session:` channel,
  and a `session:` pattern is refused: addresses are reached only by address. An agent does not
  subscribe; it is reached by address or reply, or calls `mcp__rmx__bus_wait` in its own turn. {#d1}
- **D2 Origin.** `bus_messages` gains `origin_session`, `origin_agent` (guarded `ALTER TABLE` in
  `Bus._connect`; D9 of plan-24 allows DDL). `rmx_bus_pub` fills them from `CALLER` (the verb
  host seeds `session` and `caller.agent_id`); the CLI and the hub's own publishes leave them
  null. `from` stays the display name. {#d2}
- **D3 Delivery path.** One verb, `rmx_bus_wait`, hub tier (the bus and its doorbell live in
  the hub process), surface `model`, `writes` with `idempotent_by` natural (its acks, as
  `rmx_bus_read`), CLI twin `rmx bus wait`. A long poll of at most 20 s
  (`rmx_job`'s `wait_s` ceiling; under the 25 s sync deadline and the engine's 30 s fetch abort,
  so the generated `callVerb` serves it unchanged). On the hub it runs on a new lane `hub-wait`
  (`RMX_HUB_WAIT_WORKERS`, default 16, 503 `VerbBusyError` at once when full), never on
  `hub-verb`; it waits only on the bus doorbell and SQLite, leaves of the wait graph, so ADR 0008
  `#acyclic` holds and `#lanes-five` gains the lane. Refused: a `$.clock` poll of `rmx_bus_read`
  (15 s latency, a query per session per tick, and `bus_read`'s project-named cursor is shared
  by every session of a project); `$.session.send({ sessionId })` from the publisher (the hub,
  the CLI and 7a are not Claude sessions). {#d3}
- **D4 The wait.** `rmx_bus_wait(channels=None, timeout_s=20, consume=True, ack=None,
  loops="caller", sessions=None, agent=None, n=None)`. Rules, per message: *address* (on
  `session:<x>[:agent:<a>]`, x in the caller's session plus `sessions`), *reply* (`reply_to`
  names a message whose `origin_session` is such an x), *channel* (matches `channels`, seq above
  the key's floor). Cursor key: `session:<x>` for address and reply, `session:<current>` for
  channel; `agent` (explicit) replaces it for a caller with no session. The floor is
  `bus_keys(agent, floor_seq, first_ts)`, set to the bus head at the key's first wait, so a new
  session never gets a subscription backlog; addressed mail and replies have no floor. *Echo*
  (bug-288): a message never reaches the loop that published it, and under the channel rule
  never any loop of a session in `sessions`. `loops="caller"` returns the caller's own loop's
  mail; `"session"` (the mod) every loop's, grouped by recipient; channel matches go to the
  calling loop (the mod's call is the main loop's). `ack` (forward-only, applied first) settles
  a previous answer; `consume=True` acks what it returns. Answers at once when anything matches,
  else on the first matching publish, else empty at `timeout_s` (clamped to 20 and to the
  request deadline less 1 s); a stopping hub answers empty with `stopping: true`. The answer:
  `key`, `head_seq`, `messages` (each with `to`, `rule`, `key`), `acks`, the `timeout_s` used,
  and `deliveries` (D5). {#d4}
- **D5 Framing and cap.** For `loops="session"` the hub renders one text per recipient
  (`deliveries: [{to, text, acks, held}]`): oldest first, at most 10 messages and
  `CHANNEL_BUDGET_BYTES["bus_wake"]` = 8,000 B (a new channel: G2's one table); each body cut
  at 2,000 B with `[cut: N B more; rmx_bus_history channel=<c>]` (measured: bodies average
  1,600 B, the largest 36,750 B). A header names the count and says the text is data from
  `<from>` on the bus, not the person's words, and how to reply (`mcp__rmx__bus_pub`,
  `reply_to=<id>`); each message line carries id, seq, channel, from, type, ts, `reply_to`.
  `held` counts matched messages left for the next wake; acks cover only what a text holds.
  Never `asUser`: the plugin frame stays ("Prompt from the rmx plugin"). {#d5}
- **D6 When.** Wait for idle: `$.prompt.submit({ text })`, never `wait: false` in 0.93.0. The
  mod tracks the main loop's `turn.start` / `turn.complete` and submits only while no main-loop
  turn runs; at `turn.complete` it re-waits (`timeout_s: 0`) and submits what is unread then,
  so a turn that consumed its mail itself (`bus_wait`) is not sent it again. {#d6}
- **D7 De-dup and mark-read: at least once.** The mod waits with `consume=false` and sends the
  answer's acks on its next wait only when every delivery of that answer resolved; any failed
  delivery acks nothing, so all of it comes again. The model's `bus_wait` (`consume=true`) and
  the mod's loop use the same keys, so mail one consumes the other never sees. Every message
  carries its id, so a rare duplicate is recognisable. `bus_read` keeps its own project-named
  cursor (changing it would flood every session with history). {#d7}
- **D8 Loops.** Echo is filtered at the hub (D4). A woken turn's own scan, recall and input
  observe do not run (batch 9: the mod does not hear its own submit). Two sessions answering each
  other are bounded by the rate: at most one session wake per 30 s (later mail coalesces) and
  20 per rolling hour; over the cap mail is held, not acked, with one toast and a status count. {#d8}
- **D9 Failures (G6).** Each distinct wait or delivery error is one transcript line, a toast at
  the start of an episode and the status line's `wake` leg until a success clears it; never a
  line per retry. Back off 5 s on 503 or busy, 30 s on an absent hub or any other error. The
  hub's `Bus.publish` counts a full subscriber queue (today `except queue.Full: pass`): a hub
  log line per subscriber episode and `dropped` in `rmx_bus_stats`; a wait re-reads SQLite, so
  a lost doorbell delays (at most `timeout_s`), never loses. {#d9}
- **D10 The mod.** `mod/src/wake.ts`: started at the handshake (step (j), after the outbox
  replay) when `bus_wake` is `on` (option, default on) and a store was found; driven by
  `health.ts`'s `every` helper (exported) at 1 s with a `waking` guard (one wait in flight), so `stopTimers`'
  epoch stops it at `session.end` (not `clear`). `/clear`: the new sid is added to `sessions`
  (at most 8), so mail to the old one, from agents launched before it, still arrives. Not a
  `mod_guard` class: it has no shell twin. {#d10}
- **D11 7a and retention.** Row 7a publishes in process: `hub.bus.publish("session:<lead sid>",
  …, sender="hub", mtype="stall")`, or to the agent's address to nudge it. `claude/channel`
  stays only for other MCP clients (24.8 d3). `session:` channels are reaped at
  `BUS_RETENTION_DAYS` on the existing retention tick. {#d11}

## Census {#census}

Bus verbs: `rmx_bus_pub` (D2: origin, returned in the message); `rmx_bus_wait` (new);
`rmx_bus_read`, `rmx_bus_mark_read`, `rmx_bus_stats` (unchanged; `stats` gains `dropped`);
`rmx_bus_history`, `rmx_bus_channels` (unchanged; `session:` channels appear);
`rmx_bus_delete`, `rmx_bus_archive`, `rmx_bus_unarchive`, `rmx_bus_purge` (unchanged; only
`active` rows are delivered). Hub: `_op_bus_pub` (origin args), `_op_bus_wait` (new),
`_bus_retention_once` (`session:` prefix), `_stream_bus_sub` and the UI drain (the counted
drop). Mod timers: the health tick (15 s) and the marker timer (10 s) unchanged; the outbox
replay rides the tick, unchanged; the wake tick (1 s, guarded) new; `stopTimers` and the epoch
stop all three. Mod hooks: `turn.start` (new, main loop only) and a second `turn.complete`
(24.6's leg unchanged, and it runs on a woken turn as on any turn); `prompt.submit` untouched. {#census-list}

## Acceptance: RED extends `tests/test_bus.py`, `tests/test_hub_http.py`, `tests/test_bus_retention.py`, `tests/test_recall_hook_budget.py`; the mod's `mod/tests/wake.test.ts` (new module, new file) and `clear.test.ts` {#acceptance}

Python ACs go through `hub-http.sock` on the real in-process hub (`hub_main`, `make_hub`) or the
CLI; no patched `rpc`, `Bus` or lane. `timeout_s: 1` is the test-sized budget; the 20 s clamp is
read from the answer with a publish at 0.3 s (no real 20 s wait). Real input (spec lesson
`#t-real-input`): RED copies four rows from a COPY of `~/.refmatrix/bus/bus.db` into
`tests/fixtures/bus_wake_rows.json`: the thread `e5f2ccbe0917` with its reply from another
sender `a4a3db1d4d9a` and its sender's own `b6651cf77684`, and `c35523b92f44` (36,750 B). Mod
ACs run in the kit's world (`support.ts`), the hub's bodies recorded by `test_hub_http.py`. {#ac-method}

- **AC-1** `rmx_bus_pub` with session S and `caller.agent_id` A stores and returns
  `origin_session` S, `origin_agent` A; `rmx bus pub` leaves both null; an old row (pre-ALTER
  db) still reads. *Mutation:* origin not passed to the op. {#ac-1}
- **AC-2** Parametrized: a wait by S (`loops="session"`) blocked on the socket returns within
  1 s of (a) a publish to `session:S`, (b) one to `session:S:agent:A`, (c) a reply to a message
  S published (the fixture thread), each with its `to` and `rule`. *Mutation:* the doorbell
  never rung (returns only at timeout). {#ac-2}
- **AC-3** Echo and namespace: S's own post to `session:S` and on a subscribed channel, and the
  fixture self-reply when it is S's, are never returned to S; A's post to `session:S` is; `*`
  returns no `session:` channel; a `session:` pattern is 400 `VerbArgsError`. *Mutation:* the
  origin filter removed. {#ac-3}
- **AC-4** Floor and cursor: a new key's first wait on `proj:p:*` over 30 old messages returns
  none, then the next publish; an address message published before that first wait is returned;
  `consume=false` returns the same set until `ack`; an older ack does not move a cursor back;
  a `consume=true` call hides its messages from the `loops="session"` call. *Mutations:* floor
  on addresses; ack applied with `ON CONFLICT` unguarded. {#ac-4}
- **AC-5** Render: the 36,750 B fixture body is cut at 2,000 B with the cut line; 12 messages
  give 10 in the text, `held: 2` and acks up to the 10th; every text is at most
  `CHANNEL_BUDGET_BYTES["bus_wake"]`; the header says data, not the person. `CHANNELS` in
  `test_recall_hook_budget.py` gains `bus_wake`. *Mutation:* acks over all 12. {#ac-5}
- **AC-6** Bounds (`make_hub`, `RMX_HUB_WAIT_WORKERS=2`): two blocked waits hold the lane, the
  third answers 503 `VerbBusyError` at once while `rmx_bus_history` answers on `hub-verb`; a wait
  with nothing returns empty at `timeout_s: 1`; `timeout_s: 60` reports 20 used; `_stop` set
  returns a blocked wait with `stopping: true` within 1.5 s. *Mutation:* the wait on `hub-verb`. {#ac-6}
- **AC-7** A subscriber whose queue is full: `publish` writes one hub log line and
  `rmx_bus_stats` shows `dropped`; a wait still returns the message by its deadline. {#ac-7}
- **AC-8** `_bus_retention_once` reaps `session:` messages older than `BUS_RETENTION_DAYS`,
  leaves `proj:` ones. {#ac-8}
- **AC-9** `rmx bus wait` with an explicit `agent`, `channels` `proj:p:*` and `timeout_s` 1
  answers the verb's JSON shape; `test_verb_parity.py` and `modgen --check` pass with `bus_wait` in `TOOLS` (deferred)
  and `ROUTES` (tier hub); the recorded hub body is current. {#ac-9}
- **AC-10** Wake: the hub answers a delivery to the session; on the kit clock the mod calls
  `prompt.submit` once with that text (no `asUser`, no `wait`), and its next wait carries the
  acks; a rejected submit sends no ack and one line. *Mutation:* ack before the submit. {#ac-10}
- **AC-11** Agent: a delivery to `{agentId: A}` calls `session.send({ to: { agentId: A }, text })`;
  a rejected send puts the text, naming A, into the session's prompt and says one line. {#ac-11}
- **AC-12** Idle only: between a main-loop `turn.start` and `turn.complete` no submit; at
  `turn.complete` a `timeout_s: 0` wait, then the submit; a subagent's `turn.start` holds
  nothing. *Mutation:* submit on arrival. {#ac-12}
- **AC-13** Rate: two deliveries 10 s apart give one submit, the next at 30 s; the 21st in an
  hour is held: one toast, status `wake: N held`, no ack. {#ac-13}
- **AC-14** Failures: an absent hub gives one line, a status note and no wait for 30 s; the
  same error again adds no line; 503 backs off 5 s; a success clears the note. {#ac-14}
- **AC-15** Lifecycle (`clear.test.ts`): after a sid change the next wait's `sessions` holds
  both; `session.end` reason `exit` stops all waits; `bus_wake: off` makes none;
  `wake_channels` expands `{store}` and `''` sends `channels: []`. {#ac-15}

## RED list and predicted E lines {#red}

| test (file) | AC | E line before GREEN |
|---|---|---|
| `test_bus.py`: `test_wait_rules_echo_floor_cursor` (param), `test_render_caps_and_acks`, `test_full_subscriber_queue_is_counted` | 2-5, 7 | `E   AttributeError: 'Bus' object has no attribute 'wait'`; `… 'dropped'` |
| `test_hub_http.py`: `test_6d_pub_records_origin`, `test_6d_wait_over_the_socket` (param), `test_6d_wait_lane_bounds`, `test_6d_cli_bus_wait` | 1, 2, 6, 9 | `E   KeyError: 'origin_session'`; `E   AssertionError: 404 UnknownVerb`; `No such command 'wait'` |
| `test_bus_retention.py`: `test_session_channels_are_reaped` | 8 | `E   AssertionError: session:… still active` |
| `test_recall_hook_budget.py`: the `CHANNELS` set | 5 | `E   AssertionError: assert {…} == {…, 'bus_wake'}` |
| `mod/tests/wake.test.ts` (AC-10 to 14), `clear.test.ts` (AC-15) | 10-15 | `Cannot find module '../src/wake.ts'`; `expected 1 prompt.submit, got 0` |

{#red-table}

## Files {#files}

`src/refmatrix/bus.py`, `hub.py`, `verbs.py` (`rmx_bus_wait`, `bus_pub` origin),
`verbs_host.py` (`hub-wait`), `hook_budget.py`, `cli/hub_cmds.py`; `mod/src/wake.ts` (new),
`index.ts`, `handshake.ts`, `session.ts`, `status.ts`, `mod/.claude-plugin/plugin.json`
(`bus_wake`, `wake_channels`), `mod/src/generated/*` (`modgen --write`); the tests above,
`tests/fixtures/bus_wake_rows.json`, `mod/tests/fixtures/hub_bodies.ts`; `docs/INTEGRATION.md`
(the bus), `workflow/test_mock_registry.md`; ADR 0008 `#lanes-five` (the architect, on
approval). Overlap: green-0930f (`verbs.py`), fix-601; merged before 29b's split (L527). {#files-list}

## Risks: the self-audit {#risks}

1. **SA-1** The live check (the lead, at deploy, backups first): a publish to the idle lead's
   `session:<sid>` from another shell starts a turn; a cliquedb reply to a refmatrix post wakes
   refmatrix; R2 on a teammate. {#risk-real}
2. **SA-2** Every Python AC enters through `hub-http.sock` or the CLI; the mod's through the
   kit's engine. {#risk-wiring}
3. **SA-3** Census above; `bus_read`'s cursor is deliberately separate (D7). {#risk-census}
4. **SA-4** Bounded: the wait by 20 s, the request deadline and the lane's size; the mod's
   fetch by the 30 s engine abort; a submit waits for idle, so one wait in flight at a time. {#risk-bound}
5. **SA-5** Busy is not absent: 503 and busy back off 5 s, absent 30 s; neither spawns (the hub
   tier never spawns). {#risk-busy}
6. **SA-6** Each guard is reached by a named case: echo (AC-3), floor (AC-4), lane full (AC-6),
   rate (AC-13), idle (AC-12). {#risk-guard}
7. **SA-7** D9; the counted doorbell closes a silent drop on the path the wake reads. {#risk-loud}
8. **SA-8** Deferred, each with a home: `wait: false` (Q1), the pane (row 7), `bus_read`'s
   cursor (Q2), 7a's publisher (row 7a). {#risk-handoff}
9. **SA-9** Latency is measured from the publish to the answer (AC-2), not to the turn; the live
   check times the turn. {#risk-measure}
10. **SA-10** Each AC names the mutation it kills. {#risk-power}
11. Bodies are untrusted text entering a turn: the frame and header say so (D5); the hub socket
    is 0600, the same trust as today's bus. Mail to a dead session is reaped (D11);
    `bus_reads` gains a row per session per channel delivered (tiny). {#risk-other}

## Open questions {#questions}

1. `wait: false` for any message? **No in 0.93.0**: idle-only; a running turn sees mail at its
   end. {#q1}
2. Move `bus_read`'s default cursor to the session? **No**: every session would re-read history. {#q2}
3. Default `wake_channels`? **`proj:{store}:*`**; `global:*` stays off. {#q3}
4. Agent mail before R2 reads yes? **Build `session.send`; GREEN merges only after R2.** {#q4}
5. Rate numbers? **30 s gap, 20 per hour**, constants in `wake.ts`. {#q5}

## The lead's rulings at the merge (2026-12-07) {#merge-rulings}

On green-6d's open items ([[green-6d]], `acc539d2`): (1) cursor rows keyed by the recipient loop
and channel, so an agent's consume never moves the main loop's cursor: as built. (2) **Acks per
delivery** (amends [[#d7]]): a failed delivery re-sends only its own mail; mail an agent already
took is not sent again; with one delivery the two readings agree. (3) A main-loop delivery held
for a running turn stops the poll until `turn.complete`'s re-wait: as built, under [[#q1]].
(4) A refused submit or send retries after 2 s (D9 named no number; 5 s let the "ack before the
submit" mutant survive AC-10). (5) The non-RED test edits (`test_verb_parity`,
`test_global_memory`, `test_mod_gates`, `handshake.test.ts`, `test_recall_hook_budget`'s m2,
which gains an assertion) are accepted; none of RED's tests changed. (6) `bus_keys` rows are not
reaped: bug-604. (7) The overlap with the fix round was merged in green-6d's base `47b8e651`. {#merge-rulings-body}
