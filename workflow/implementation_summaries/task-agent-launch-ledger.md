---
gmd: "0.1"
id: impl-task-agent-launch-ledger
title: "The subagent launch ledger: PostToolUse(Agent) and SubagentStop rows, read by recall-state (Q141, L367)"
tags: [implementation-summary, agents, hooks, recall-state, handoff, small-fix]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# The subagent launch ledger {#root}

rel: implements -> [[agent-brief-build-agent-ledger#build]]
rel: implements -> [[ledger-rulings]]
rel: amends -> [[impl-fix-bug318-agents-in-flight#shipped]]
rel: related-to -> [[task-compaction-as-handoff]]

Agent `build-agent-ledger`, clone `/Volumes/littlebig/refmatrix-agent-ledger`, branch
`task-agent-launch-ledger` at base `9d46ac76`. Small path (L355), no ch-bsd pass (the user,
L367). RED `e58472d6` + `96366543`, GREEN `db7c1805`; lead fold (teammates stay listed) RED
`308cc5ef`, GREEN `de439a89`. {#lead}

## R0: the envelopes (Claude Code 2.1.332, probed 2026-11-30) {#r0}

Two `claude -p --setting-sources project --strict-mcp-config` runs in scratch projects under
`/private/tmp/claude-501/` whose own `.claude/settings.json` copied each hook's stdin to a file
(never this repo's or `~/.claude` settings). Committed redacted in `tests/fixtures/agent_ledger/`
(prompts, answers and last messages replaced by `CANARY-*`, the home dir by `/Users/u`).

| envelope | fields that matter |
|---|---|
| PostToolUse `Agent`, background | `tool_input` {description, prompt, subagent_type, run_in_background, name}; `tool_response` {`status: async_launched`, `agentId`, isAsync, outputFile, prompt, resolvedModel}; `tool_use_id`; the parent's `session_id`, `transcript_path` |
| PostToolUse `Agent`, foreground | `status: completed`, `agentId`, `agentType`, the answer in `content`, usage. Its SubagentStop fired BEFORE this PostToolUse |
| PostToolUse `Agent`, teammate | not producible by `claude -p` (with `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1` it still said `async_launched`). The fixture's `tool_response` is the live lead transcript's `toolUseResult` for this task's own launch: `status: teammate_spawned`, `agentId` = `agent_id`, `teammate_id`, `name`, `team_name`. R0 showed the hook's `tool_response` IS the record's `toolUseResult` (equal, same keys) |
| SubagentStart | `agent_id`, `agent_type` (not used) |
| SubagentStop | `agent_id`, `agent_type`, `agent_transcript_path` = `<parent transcript minus .jsonl>/subagents/agent-<agent_id>.jsonl`, `last_assistant_message`, `background_tasks` |

The agent id is `tool_response.agentId`. SubagentStop carries the agent id, so the stop row
closes by id (no fallback to the transcript was needed). The agent transcript path derives
from the parent transcript exactly as SubagentStop names it; at PostToolUse time it does not
exist yet for a background agent (`agent_transcript_exists: false`). {#r0-findings}

## What shipped {#shipped}

| where | what |
|---|---|
| `src/refmatrix/agent_ledger.py` (new) | `launch_row` / `stop_row` / `record` through `jsonl_ledger.append` (lock, `KEEP_S` 7 days, reap on append); `brief` = first `workflow/agents/<x>.md`, `clone` = first `/Volumes/littlebig/<dir>` in the prompt; the prompt, the answer and the last message are never stored. `last_activity`: a transcript tail (256 KB, widened to 4 MB until a `tool_use` is in the window) whose last `tool_use` has no result after it is `waiting`. `open_agents`: background launches with no stop (stops joined by id in any order; `completed` closed at launch) and every teammate (a stop shows `idle since <newest stop>` unless the transcript moved on after it: `#fold`), newest first, the newest 12 inspected, the rest counted |
| `hooks.py` `_add_agent_ledger_entries` | PostToolUse matcher `Agent` (`--event launch`) and SubagentStop (`--event stop`), each its own entry appended last, through `_counted` (kind `agents`): exit 0, no stdout, a failure one `hook_failures.jsonl` row. Always rendered |
| `cli.py` `rmx handoff agent --event launch\|stop` | the writer; an unreadable envelope, no agent id or an unwritable ledger is one stderr line and exit 1; a failed reap too (the row is written) |
| `verbs.py` `INTERNAL_CLI` | `("handoff", "agent")`: hook plumbing |
| `handoff.py` `agents_in_flight_text`, `compose_recall_state` | recall-state's `## Agents in flight`: open launches across sessions, newest first (name, type, background/teammate, agent id, launch time, parent session, parent agent when a subagent launched it, activity; then brief, clone, transcript path), then the save-state's transcript-parse lines whose agent has no ledger launch row (a stop row closes a background agent's line, never a teammate's). `AGENTS_SECTION_MAX_BYTES` = 5,000 B; the parse lines are cut first, then the oldest launches, each cut counted. No ledger: the save-state section carried whole, as before |
| `instructions.failure_report`, `telemetry.hook_failures_view` | `agents` rows are their own count: `rmx handoff agent: N agent-ledger failure(s) since <ts> (last: <event>: <cause>)`; the view's `agents` field (before, they would have counted as dispatcher failures) |
| generated docs, settings | README hooks table, ARCHITECTURE CLI tree (`scripts/gen-cli-tree.py`), INTEGRATION `#compaction-handoff`; this repo's `.claude/settings.json` gains the two entries, rendered for the dev-tree root (see `#settings`) |

{#shipped-table}

## This repo's settings.json {#settings}

The brief said to regenerate via the dev interpreter's `install-hooks --apply` in the clone. That
writes the clone's absolute paths into every baked command, and the committed file carries the
dev tree's (`test_repo_hooks_in_sync` skips in a clone for exactly that reason, bug-054); the U1
precedent (`0443ad0c`) committed dev-tree paths. So the managed block was rendered with
`hooks.render_managed(<dev tree>, <recorded flags>)` under the clone's `src` (the dev tree's
compiled instructions, flags and settings were byte-equal to the clone's), and only the two
missing entries were appended. The multiset comparison `check` uses then reads in sync: 2 added,
0 removed, 17 lines. The lead's `rmx install-hooks --check` in the dev tree after the merge is
the confirmation. {#settings-body}

## Tests {#tests}

| test | entry point | E line at base |
|---|---|---|
| `test_compaction_handoff.py::test_agent_launch_and_stop_rows_from_the_probed_envelopes[async\|teammate\|foreground]` | the generated PostToolUse(Agent) and SubagentStop commands, `/bin/bash -c`, R0 envelopes | `AssertionError: expected exactly one generated PostToolUse entry containing 'handoff agent --event launch'; got []` |
| `::test_recall_state_lists_open_ledger_agents_across_sessions_newest_first` | generated entries, then the SessionStart(clear) recall-state entry's handoff file | same |
| `::test_the_ledger_joins_the_save_states_transcript_parse_by_agent_id` | `rmx save-state --transcript`, generated entries, SessionStart(compact) | same |
| `::test_ledger_agents_are_capped_newest_first_within_the_section_budget` | one generated launch, 39 more of its rows, SessionStart(clear) | `ImportError: cannot import name 'AGENTS_SECTION_MAX_BYTES' from 'refmatrix.handoff'` (the constant is the contract; the section is absent at base too) |
| `test_hook_wiring.py::test_agent_ledger_failures_are_counted` | `install-hooks --apply`, the rendered PostToolUse(Agent) command with `<store>/agents` 0555, then the SessionStart dispatcher report | `AssertionError: want one PostToolUse(Agent) ledger entry: []` |
| `test_context_cost.py::test_instructions_view[hook-failures]` (extended: an `agents` row) | `rmx telemetry --context` | `assert (4, 3, 1, None) == (4, 2, 1, 1)` |
| `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` (seed) | the click tree | `AssertionError: [('handoff', 'agent')]` |

RED logs: `workflow/review-output/agent-ledger-red.log` (`e58472d6`: 8 failed, 276 passed, the 8
above and no other) and `agent-ledger-red2.log` (`96366543`: 1 failed, 38 passed). {#tests-red}

## Verify {#verify}

Verify set at `db7c1805`: the task's files, every test file importing a changed module (`cli`,
`hooks`, `handoff`, `instructions`, `telemetry`, `verbs`, `agent_ledger`, by grep) and the
brief's guards; 189 files, split in two local lane runs (group B).
`test_template_versions` does not exist at base `9d46ac76` (not run; see `#open`). {#verify-set}

| log | sha | files | tally |
|---|---|---|---|
| `agent-ledger-red.log` | `e58472d6` (RED) | 3 | 8 failed, 276 passed: the 8 new or changed cases, by their E lines (`#tests`) |
| `agent-ledger-red2.log` | `96366543` (RED 2) | 1 | 1 failed, 38 passed: `test_instructions_view[hook-failures]` |
| `agent-ledger-verify-a.log` | `db7c1805` | 95 | 2231 passed, 1 xfailed |
| `agent-ledger-verify-b.log` | `db7c1805` | 94 | 2 failed, 2034 passed, 1 skipped: the budget test's fixture (`#fold`, fixed in `308cc5ef`) and `test_registry_rule_waits_for_window_two` (fails at base, `#open-ac13`) |
| `agent-ledger-fold-red.log` | `308cc5ef` (fold RED) | 1 | 2 failed, 76 passed: the two fold cases, by their E lines (`#fold`) |
| `agent-ledger-fold-verify.log` | `de439a89` | 28 | 975 passed, 1 skipped, 0 failed |

The fold verify covers the area the fold changed: importers of `handoff` and `agent_ledger`,
the task's three test files and the brief's guards. `./scripts/lint-gmd.sh`: 0 errors, 0
warnings. {#verify-results}

## Self-audit {#self-audit}

```
1 real:     the generated PostToolUse(Agent) and SubagentStop commands, /bin/bash -c, on a
            throwaway store (HOME, RMX_HOME throwaway; the dev rmx): exit 0, stdout b'', rows
            written; `rmx recall-state` -> "- **build-agent-ledger** general-purpose teammate
            `abuild-agent-ledger-248b7fb51fee673a`, launched 2026-11-30T08:18:22Z in session
            32c160d3: waiting on Bash since 2026-11-30T08:30:00Z" + brief/clone/transcript line;
            the stopped async agent not listed. `last_activity` on this agent's own live
            transcript during a Bash call -> {'state': 'waiting', 'tool': 'Bash', 'since':
            '2026-11-30T08:16:23.503Z'} (a first read raced the record's flush: 'written')
2 wiring:   test_agent_launch_and_stop_rows_from_the_probed_envelopes enters via the generated
            hook commands; the reader tests via the generated SessionStart recall-state entry
3 census:   writers of hook_failures kinds: hooks._counted callers (capture, dispatcher, agents);
            readers: instructions.failure_report, telemetry.hook_failures_view (+ its text line)
            -> both split `agents`. Readers of the agents section: recall_state_blocks (CLI text,
            the verb's `text`, the handoff file, the --max-bytes fallback); --json / MCP carry
            `agent_ledger`. The save-state's own section (compose_save_state) is unchanged: it
            stays the transcript parse (the brief scopes the reader to recall-state)
4 bound:    hook: one `rmx` start (~0.1 s import warm) + one flock'd append; reap once a day over
            7 days of rows; no daemon, no retry. Reader: one ledger read + <= 12 transcript
            tails, each <= 4 MB; worst case 48 MB read when 12 transcripts hold no tool_use in
            their last 4 MB (each window step x4 from 256 KB)
5 busy:     no daemon or worker on either path; a held ledger lock blocks the append until the
            holder's single write or reap ends (the helper's flock, no timeout)
6 guard:    `waiting` fires on a transcript whose last tool_use has no result after it: reached
            by a real pending call (SA-1, live); test ..._across_sessions_newest_first. Closed
            at launch on status `completed`: the foreground fixture. `idle since` fires on a
            teammate stop row newer than the transcript's activity; the resumed branch on a
            transcript call after the stop: test ..._stays_listed_idle_and_a_stopped_background
            _agent_does_not, through the generated SubagentStop command. The byte cap: 40 rows,
            test ..._within_the_section_budget
7 loud:     ledger file 0444 -> hook exit 0, stdout b'', stderr "rmx handoff agent: no launch
            row written: PermissionError: [Errno 13] ...", one hook_failures row kind agents;
            a non-JSON envelope -> stderr "...hook envelope unreadable (not a JSON object, 10
            bytes)", one row; a stop with no agent_id (direct) -> exit 1 "ValueError: the
            SubagentStop envelope carries no agent_id". Note: chmod 0555 on an EXISTING agents/
            dir does not fail (lock and ledger files exist; the append opens the file), so the
            test plants a fresh 0555 dir
8 handoff:  teammate SubagentStop unprobed -> #open; test_template_versions absent -> #open
9 measure:  the 5,000 B section bound: measured on the 40-row fixture (test asserts <= bound
            and k >= 5 rows listed); would read > bound if the trim loop were off
10 power:   every new test fails at base (#tests); must-fail: the CANARY strings are planted in
            every prompt / answer / last message and asserted absent from the ledger; the budget
            fixture's 40 long rows exceed 5,000 B by ~4x
```

## Lead fold: a teammate's stop does not close it {#fold}

The lead, 2026-11-30, on `#open-teammate-stop`, keeping bug-318 part 3's rule "a teammate stays
listed with its last state": a `teammate_spawned` launch stays open whatever its stop rows say,
shown `idle since <newest stop>` when that stop is newer than the transcript's last activity
(a pending call's start, else its last write), else the transcript's activity (resumed by
SendMessage). A stop still closes `async_launched`; `completed` is closed at launch. The cap
(12) and the 5,000 B bound still hold. The transcript-parse join follows the same rule: a stop
row closes a parse line ending `ASYNC_RUNNING` (a background agent), never a teammate's.
Test first: `test_a_stopped_teammate_stays_listed_idle_and_a_stopped_background_agent_does_not`
(through the generated SubagentStop command; at `308cc5ef`: E `AssertionError: aledgeridle01
is not listed: '## Agents in flight ... - none open: every launch in the ledger has a stop row`)
and the join test extended (E `the parse's idle teammate was dropped by its stop row`)
with a second legacy background agent. The budget test's planted rows each got their own
transcript path: they copied row 0's, so `alot0000` showed inside every row and verify-b failed
on `['0039', '0000', '0038', ...]` (a fixture error, not the reader). {#fold-body}

## Open {#open}

- **In-process teammates and SubagentStop: unprobed.** `claude -p` spawns no teammate even with
  the teams env, so whether SubagentStop fires for a `teammate_spawned` agent, and whether it
  fires once or at every idle, is unknown. The reader does not depend on it (`#fold`): a
  teammate stays listed either way, `idle since <stop>` when a stop row exists.
  {#open-teammate-stop}
- **`test_registry_rule_waits_for_window_two` fails at base.** `tests/test_instruction_checks.py`
  AC-13 reads `.claude/rmx-hooks.json` (instructions on since `18d3ae80`, window 1) and
  `.claude/rules/bug-registry.md` (no `paths:` at `9d46ac76`): `AssertionError: AC-13:
  bug-registry.md paths: False, instructions option on: True`. This branch touches neither
  file. Needs a registry row from the lead. {#open-ac13}
- **`test_template_versions`** is in the brief's guard list but not in the tree at
  `9d46ac76` (OPEN.md row h1c2-r1-S3 hands it to build-h1c2). Not run. {#open-template-versions}
- **No age filter in the reader.** A launch whose session was restarted (the agent died with it)
  never gets a stop row and stays listed until the 7-day reap; its `last written <ts>` is the
  sign. {#open-age}
- **With the `instructions` option off** the ledger's failures are counted but no SessionStart
  entry says them (the report entry renders only when the option lists an event); `rmx
  telemetry --context` shows them. {#open-option-off}
