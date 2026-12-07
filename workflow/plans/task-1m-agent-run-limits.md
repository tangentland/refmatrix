---
gmd: "0.1"
id: task-1m-agent-run-limits
title: "Task 1m: agent run limits: the PreToolUse dispatcher counts each subagent's calls, commits, lane runs and active minutes, and denies further work at a limit until an amendment raises it (L403)"
tags: [task, spec, agents, limits, hooks, dispatcher, lanes, process-v2]
metadata:
  node_type: task
  status: approved
  created: 2026-11-30
  updated: 2026-11-30
  author: ch-architect (Opus 5.5, spec-1m)
---

# Task 1m: agent run limits {#root}

> Feature (process v2), POP row 1m, L403: "we need guards in place to stop agents from looping
> uncontrolled - limits on number of commits, time, etc". Builds on the launch ledger (row 1c)
> and the PreToolUse dispatcher (I1.b3), and folds in bug-452 (D13). Evidence:
> [[1m-agent-limits-evidence]].

rel: implements -> [[ledger-rulings#rulings-table]]
rel: derives-from -> [[1m-agent-limits-evidence#root]]
rel: depends-on -> [[impl-task-agent-launch-ledger#shipped]]
rel: depends-on -> [[process-v2#kinds]]
rel: amends -> [[task-I1.b3-dispatcher#d1]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]

## Decisions {#decisions}

- **D1 Four limits, per agent over its whole brief.** Tool calls, commits, lane runs and active
  minutes, counted per `agent_id` across every round (a fold resumed by the lead's message does
  not reset them). Churn builds up over fold rounds: the two runs behind the ruling had 10 rounds
  each, and no round alone was extreme ([[1m-agent-limits-evidence#churn]]). Dropped: edits of
  one file and identical consecutive calls, since the evidence shows no loop in either
  ([[1m-agent-limits-evidence#dropped]]). Lane concurrency (at most 2 in flight) stays the
  lane scripts' business. {#d1}
- **D2 Time is active minutes, not wall.** Active minutes are the sum of the gaps between an
  agent's consecutive counted calls, each gap capped at 10 min (the longest a foreground call
  can run). A hook acts only at a call, so it cannot stop an agent that is waiting. A wall
  clock would charge a stalled ask (277 min, build-h1c2) or a wait for the lead to the agent,
  and deny its first call after the wait. Idle time and stalls remain the job of
  `utilization.py`'s wall alert. The limit is the brief's box. *Question for the user: Q-1m-1.*
  {#d2}
- **D3 Counting reads simple commands, not text.** A commit is a call one of whose
  `shell_calls.calls` (dispatch mode) has `git_verb == "commit"`. A lane run is a call whose
  command word, after a leading `timeout [opts] <dur>`, ends in `lane-local.sh` or
  `lane-mini.sh` and has at least one argument. `timeout` is skipped by the classifier, so
  `WRAPPERS` stays unchanged for other units. A call counts at most one commit and one lane run.
  A regex count of today's transcripts gave 332 lane runs where the parse gives 249
  ([[1m-agent-limits-evidence#m-counts]]). {#d3}
- **D4 Where a limit comes from.** First, a class default chosen by the launch row's
  `subagent_type`. The **review** class is `ch-bsd`, `ch-architect`, `ch-runner`,
  `ch-code-reviewer`, `ch-alignment`, `ch-security-auditor`, `ch-performance-tuner`,
  `ch-work-summary`, `Explore` and `Plan`. Every other type is **build**, and so is an agent with
  no launch row. A teammate's envelope `agent_type` is its name, so it is never used for the
  class. Second, `limits:` lines in the brief (the launch row's `brief`, resolved against the
  project root). Each is one column-0 line, `limits: tool_calls=N commits=N lane_runs=N
  active_min=N`, where any subset of keys is allowed and each value is a positive integer. The
  first such line anywhere in the brief is the dispatch's. Later lines count only below
  `## Amendments {#amendments}`. For each key the last line wins. A later line anywhere else is
  ignored, and the failure is counted. Raising a limit means writing a raise line, and that line
  is an amendment. {#d4}

  | class | tool_calls | commits | lane_runs | active_min with no line |
  |---|---|---|---|---|
  | build | 400 | 30 | 12 | 180 |
  | review | 300 | 10 | 6 | 120 |

  Replayed over 52 runs, these defaults stop 6 runs, none of them in its first round. The tight
  set stops build-295 in its first round ([[1m-agent-limits-evidence#replay]]). The bands are in
  [[1m-agent-limits-evidence#bands]]. {#d4-table}
- **D5 At a limit: deny, never ask.** An agent is at its limit when any count is equal to or
  greater than its limit. Every call except `SendMessage` is then denied, the call that would
  cross the limit included. A denied call is not counted. The state is the counts themselves, so
  no latch is stored: only a raise frees the agent. The reason text is fixed: `[rmx limit] <name>:
  <limit> <n>/<max> (<brief>). You are at a run limit (L403): every tool except SendMessage is
  denied. Report to the lead now. Make the first line "LIMIT <limit> <n>/<max>", then list the
  shas done, what is not done, and any background run still going. Do not retry. Only an
  amendment to your brief raises a limit.` (L558, 2026-12-07, chg-limits: the text now also asks for a raise request, the shas done, what is left, the amount and why; and a call that brings a count to 80% of its limit, or one below a small limit, carries a one-time near-limit notice asking the same: `agent_limits.near_notice`.) The `ask` path is never used, because an ask stalls a
  background subagent until the user answers it. The lead session (no `agent_id`) is never
  limited. {#d5}
- **D6 One step in `rules fire`, run first on PreToolUse.** For an envelope with `agent_id`,
  the step checks D5 before any unit decides. A limit deny is the call's whole output, so no
  unit runs and I1.g writes no pack (its D4). Otherwise the step appends one row
  `{t, commit, lane}` to `<store>/agents/limits/<agent_id>.jsonl`, but only when the call's final
  outcome is neither deny nor gate (a gated call and its retry count once). The first deny for a
  limit appends `{t, stop, n, max}`. Each later denied call appends `{t, denied}`. Two calls in
  one assistant message can overshoot a limit by one each, which is accepted. The clock is
  `agent_ledger.now()` (`RMX_AGENTS_NOW`). {#d6}
- **D7 An agent cannot raise its own limits.** A subagent's `Edit`, `Write`, `MultiEdit` or
  `NotebookEdit` whose path resolves to its launch row's brief is denied, with a reason that
  names the rule. A Bash write to the brief is not covered (named in risk 3). {#d7}
- **D8 The entry and the prefilter.** The PreToolUse dispatcher entry renders whenever
  PreToolUse is in the recorded `instructions` option, whether or not a unit lands on it. This
  amends I1.b3 D1 / RED's trap 1 for PreToolUse only. The sidecar's PreToolUse line gains the
  literal `agent_id`; a line that is `""` stays `""`. A main-session call that mentions
  `agent_id` starts Python and the step skips it. The lead's off switch is the file
  `<store>/agents/limits.off`: while it exists, the step neither counts nor denies. {#d8}
- **D9 It fails open, and every failure is counted.** An unreadable brief or ledger, a malformed
  `limits:` value or an unwritable limits file each allow the call. Each is one dispatcher
  failure (ADR 0007 `#dispatcher-failure`). A key whose value is malformed keeps its default.
  {#d9}
- **D10 How the lead sees it.** There are two channels:
  - The agent's own `LIMIT` line (D5): a SendMessage preview, or a background agent's answer.
  - `scripts/utilization.py`. `snapshot` prints one line per agent that has reached 80% of any
    limit or is stopped: `limit <name>: calls a/b commits c/d lanes e/f active g/h min[,
    stopped <limit> since <ts>, denied k]`. It also counts the stopped agents and says
    `limits off` when the off switch exists. `watch` exits 3 on a `stop` row newer than its own
    start; rows already present when it starts are its baseline. Both read the store named by
    `--store` (default `<repo>/.refmatrix`).
  The `## Agents in flight` section of recall-state is left alone here, because `handoff.py`
  belongs to green-1k (`#files`). {#d10}
- **D11 The cost has a band, written before the measurement.** The measure is the mean added
  wall time of the generated PreToolUse command per replayed subagent envelope, over 200
  envelopes sampled from the evidence transcripts, with limits on against limits off:
  - ≤ 60 ms: it ships.
  - 60-120 ms: it ships, and a queue row moves the count into the shell.
  - over 120 ms: it is not installed, and the numbers go to the user.
  Today 83% of subagent calls already start the dispatcher, and a Python start costs 227 ms
  ([[1m-agent-limits-evidence#cost]]). {#d11}
- **D12 The reap.** A limits file whose mtime is older than `agent_ledger.KEEP_S` is removed by
  the ledger's own reap. A reap error is counted, as the ledger's are. {#d12}
- **D13 The watch stays armed (bug-452, folded here).** `watch` sorts its alerts into two
  classes. Only a **stop** alert exits 3; an **advisory** one is logged in its sample, printed
  once when it first appears, and the watch goes on.
  - stop: an agent limit stop (D10); an open ledger agent whose last tool call has been
    `waiting` for over 30 min (`agent_ledger.open_agents`: a stalled ask, which no hook can
    see); memory free below its floor; a lane run waiting for a slot past its threshold.
  - advisory: load, Spotlight, hogs, the per-repo lane cap, POP drift, and an agent past 150% of
    a `lane-groups.conf` box. On 2026-11-30 the watch exited three times in 20 min on load
    and POP drift, and on stale registrations ("807/60 min" for finished agents). The hook now
    enforces time, and the ledger alert catches stalls
    ([[1m-agent-limits-evidence#watch]]).
  {#d13}

## Acceptance: RED writes `tests/test_agent_limits.py` (new feature file) {#acceptance}

Every case fires the generated PreToolUse dispatcher command (`iu.dispatch_hooks`,
`iu.fire_dispatch`) by `/bin/bash -c` in a sandbox project with a store directory. Launch rows
come from the generated PostToolUse(`Agent`) command fed the R0 fixtures in
`tests/fixtures/agent_ledger/` (teammate and async). A brief file holds the `limits:` lines.
State is seeded, never patched: count rows are written into the limits file. The clock knob
stands in for every wait. The real inputs, redacted, are the Bash commands quoted in
[[1m-agent-limits-evidence#m-counts]], taken from today's transcripts. {#acceptance-lead}

- **AC-1 Render** (amends I1.b3 D1). With PreToolUse in the option and no PreToolUse unit, the
  entry renders, and the sidecar's PreToolUse line holds `agent_id`. With a unit, the line is
  the unit's ERE plus `agent_id`. `install-hooks --check` is clean after `--apply`. RED edits
  the trap-1 cases `tests/test_hook_wiring.py::_tool_entries_follow_the_units` and
  `tests/test_instruction_units.py` (around :559 and :601) to the new rule. `[render]` {#ac-1}
- **AC-2 Counting, on real inputs.** After one envelope each:
  - `LANE_GROUP=A timeout 900 scripts/lane-local.sh <clone> <sha> <log> "<test>" > <file>`
    counts one lane run.
  - `cd <clone> && grep -n "guard" scripts/lane-local.sh scripts/lane-mini.sh` counts no lane
    run.
  - `git add -A && … ; git commit -q -F - <<'EOF' …` counts one commit.
  - A `python3 - <<'EOF'` heredoc whose body says `git commit` counts no commit.
  - `git -C <clone> commit -m x` counts one commit.
  - A `Read` counts one call only.
  - A main-session envelope writes no row and prints nothing.
  `[count-<case>]` {#ac-2}
- **AC-3 Deny at each limit** (`tool_calls`, `commits`, `lane_runs`, `active_min`). The brief
  sets the limit low. At the limit:
  - The next `Read` prints `permissionDecision: deny`. Its reason holds the limit, `n/max`, the
    brief path, `SendMessage` and `LIMIT`, and no output anywhere holds `ask`.
  - The denied call writes no count row.
  - A `SendMessage` prints nothing.
  - One `stop` row is written, then one `denied` row per later denied call.
  `[deny-<limit>]` {#ac-3}
- **AC-4 The gap cap.** The limit is `active_min=30`. Calls come at t, +5, +10 min, then after a
  3 h gap, then at +5: all are allowed (5 + 5 + 10 + 5 = 25). The next call at +5 reaches 30 and
  is denied. `[gap-cap]` {#ac-4}
- **AC-5 Sources.** Each is checked against seeded counts:
  - (a) No launch row: the build defaults apply (399 call rows seeded: the next call is allowed,
    the one after it denied).
  - (b) `subagent_type: ch-bsd` with 10 commits is denied, and `ch-builder` with 10 commits is
    allowed.
  - (c) The brief's first line overrides the class default.
  - (d) A later line below `## Amendments` raises the limit, and the denied agent's next call is
    allowed.
  - (e) A later line above `## Amendments` is ignored (the call is still denied) and one failure
    is counted.
  `[source-<case>]` {#ac-5}
- **AC-6 Own brief.** A subagent's `Edit` of its brief is denied with the rule named. The same
  `Edit` from the main session gets nothing from this step. `[own-brief]` {#ac-6}
- **AC-7 Gated is not counted.** With a gate unit on Bash `git`, the first call is gated and
  writes no row; its retry writes one. `[gate-once]` {#ac-7}
- **AC-8 Fails open and counted.** Three cases: a fresh `agents/limits/` with mode 0555;
  `limits: commits=lots`; a brief path that cannot be read. Each exits 0 with no deny and writes
  one `hook_failures` row of kind `dispatcher`. In the `commits=lots` case, `commits` keeps its
  default. `[fail-open-<case>]` {#ac-8}
- **AC-9 Off switch.** With `limits.off` present, an agent past its limit is not denied and no
  row is written. `[off]` {#ac-9}
- **AC-10 The lead sees it.** `scripts/utilization.py snapshot --store <sandbox store>` prints
  the stopped agent's `limit` line and the count. `watch --interval 1 --until 5 --store …`
  exits 3 on a stop row written after it started, and exits 0 when the only stop row is one
  present before it started. `[lead-sees]` {#ac-10}
- **AC-11 Seen in a real agent** (GREEN's summary). In a `claude -p` scratch project with the
  generated entries, a foreground subagent's brief carries `limits: tool_calls=3`. Its 4th call
  is denied and its answer starts `LIMIT tool_calls 3/3`. Then D11's measured band. {#ac-11}
- **AC-12 The watch stays armed** (D13, bug-452). Three cases, each with `--interval 1` and the
  clock knob:
  - A stale `lane-groups.conf` registration (`--groups <file>`, past 150%) is printed once, and
    the watch exits 0 at `--until`.
  - A launch row whose transcript's last `tool_use` has no result and is 31 min old exits 3,
    naming the agent and the tool.
  - At 29 min the same case does not exit.
  `[watch-<case>]` {#ac-12}

Must fail on a mutant:
- the step runs after the units: AC-3, AC-7
- `ask` instead of deny: AC-3
- a regex in place of `shell_calls`: AC-2
- no gap cap: AC-4
- `agent_type` as the class key: AC-5 (b), teammate fixture
- a raise line read outside the amendments: AC-5 (e)
- a failure that denies: AC-8
- no `agent_id` literal: AC-1, and AC-3 on a `Read` that misses the prefilter
- every alert exits the watch (bug-452 as it stands): AC-12

{#mutants}

## Files and overlap {#files}

| File | Change |
|---|---|
| `src/refmatrix/agent_limits.py` (new) | classes and defaults, the brief's `limits:` lines, the counts, D3, D5-D7 |
| `src/refmatrix/instructions.py` | `fire`: the step first on PreToolUse, the count after the decision; `delivery_events` and `render_sidecar` (D8) |
| `src/refmatrix/agent_ledger.py` | D12 reap |
| `scripts/utilization.py` | D10, D13 (bug-452: fixed by this task, its registry row closed at the merge), `--store`, `--groups` |
| `src/refmatrix/hooks.py` | one docstring sentence in `_claude_hook_block` (the render rule); whichever of this task and green-1k merges second edits it |
| `.claude/skills/brief/SKILL.md` and its packaged copy | the `limits:` line carries the box; a raise is an amendment's `limits:` line |
| `docs/INTEGRATION.md` | one paragraph in the hooks section |
| `tests/test_agent_limits.py` (new); `tests/test_hook_wiring.py`, `tests/test_instruction_units.py` | AC-1..AC-10, AC-12 |

Overlap with work in flight:
- **I1.g** puts its `Agent` recall step in `fire`. The limits step runs before it, and a limits
  deny writes no pack (I1.g D4 holds). The second of the two to merge re-reads the first's
  `fire`.
- **green-1k** owns `hooks.py` and `handoff.py`. The render rule lives in
  `instructions.delivery_events`, so this task changes no code in either, only one docstring
  sentence in `hooks.py`.
- **I1.d's** `Agent` gates are units, so the step runs before them.
- The lead edits `scripts/lane-groups.conf`; this task does not.

{#files-body}

## Risks {#risks}

1. **Real:** AC-11 is a real agent. At the install window the lead dispatches one dev-tree
   teammate with `limits: tool_calls=5` and pastes its `stop` row.
2. **Wiring:** every AC fires the generated command, and the step is called directly only in
   addition.
3. **Holes, named:** a Bash write to the brief (D7); parallel calls overshoot by one (D6); a
   subagent's own spawns get their own counts; agents launched before the install have no
   history and start from zero.
4. **Bound:** the step reads three small files (the ledger has a 7-day reap, a brief is about
   10 KB, a limits file has at most ~600 rows) and appends one row. Python starts are D11's
   band.
5. **Stale by another task:** I1.g and I1.b3's trap-1 tests (`#files`); re-read against master
   at the merge.
6. **Decision against risks:** D2 drops wall time, and risk 1's real run checks active minutes
   only. utilization.py keeps the wall alert.

{#risks-body}

## Open {#open}

- **Q-1m-1 (D2):** **Settled: active minutes (Q170 = a, L410).** should the time limit be active minutes (recommended) or wall time from
  launch? Wall time would deny an agent's first call after a stall or a wait between rounds, and
  4 of the 6 replayed stops would come sooner. Active minutes stop a runaway just as early,
  because a looping agent is never idle.
- **Q-1m-2 (D4):** **Settled: 12 (Q171, L411); a re-run is on the fix surface only (L411).** should the build-class lane default be 20 (recommended: it stops only the two
  10-round runs) or 30 (it stops none on the evidence, so only time and calls would ever fire)?

Check the lessons for your subjects (`workflow/spec-lessons.md`: instructions and composition,
lanes and tests). {#open-body}
