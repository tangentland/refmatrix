---
gmd: "0.1"
id: impl-fix-bug318-agents-in-flight
title: "bug-318 part 3: agents in flight in the save-state and the compaction handoff file"
tags: [implementation-summary, bug-318, handoff, compaction, small-fix]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-26
---

# bug-318 part 3: agents in flight {#root}

rel: implements -> [[agent-brief-fix-handoff#fix-3]]
rel: amends -> [[bug-registry]]
rel: related-to -> [[task-compaction-as-handoff]]

The open finding b318-r1-S1 (`workflow/bullshit/OPEN.md`): the compaction handoff carried no
in-flight agents, so after a compact the lead had to rebuild them from the compaction summary.
Small fix by one agent (fix-318p3), branch `fix-bug318-agents-in-flight` from master `ec0f8f66`. {#context}

## What shipped {#shipped}

| where | what |
|---|---|
| `handoff.py` `read_agents_in_flight` | reads the transcript `read_active_goal` reads; returns the still-owed background agents, newest `AGENTS_MAX` (12), and the count cut |
| `handoff.py` `_agents_block_lines` | the save-state's `## Agents in flight {#agents-in-flight}` section, rendered right after `{#active-goal}` |
| `handoff.py` `compose_save_state` | calls the reader; an `unknown` goal (unreadable / unparsable transcript) gives the same note; any exception while reading is one `- unknown:` line, never a failed save |
| `handoff.py` `_latest_savestate` / `recall_state_blocks` | the section is carried whole into recall-state as the block after the goal, so `fit_blocks` bounds it with the rest at 40,000 B (`HANDOFF_MAX_BYTES`) |

Each line: `- <name>: <description> (`<agent id>`) launched <UTC second>: <state>`. The cut line
says `+K older in-flight agent(s) not listed (the newest 12 are); all are in the transcript`. A
transcript that cannot be read or parsed gives one `- unknown: the transcript <path> could not
be ...` line. No transcript known gives no section, the same rule the goal block follows. {#line-shape}

## Transcript shapes found (probed 2026-11-26, read-only) {#shapes}

Probed on eight of this project's transcripts (field names and value kinds only; no text copied).
The test fixtures are synthetic and use these field names. {#shapes-scope}

- **Launch.** An `assistant` record whose `message.content` holds `{"type": "tool_use", "name":
  "Agent", "id": <tool_use_id>, "input": {"description", "prompt", "subagent_type", "name"?,
  "run_in_background"}}`. `run_in_background` is the STRING `"true"`, not a boolean. {#shape-launch}
- **Launch result.** A `user` record with a `tool_result` for that id. The record's top-level
  `toolUseResult.status` says the kind: `async_launched` for a plain background agent (`agentId`,
  `isAsync`, `outputFile`, `description`) or `teammate_spawned` for a named teammate (`agentId` =
  `agent_id`, `name`, `teammate_id` = `<name>@<team>`, `team_name`). A named agent launched
  without `run_in_background` is still `teammate_spawned`. A foreground unnamed agent's result is
  its final answer (not in flight). {#shape-result}
- **Plain agent completion.** A `<task-notification>` with `<task-id>` (= the `agentId`),
  `<tool-use-id>` (= the launch's tool_use id), `<output-file>`, `<status>` (`completed` or
  `failed` seen), `<summary>`, sometimes `<result>`/`<usage>`/`<note>`. It arrives either as a
  `user` record whose `message.content` is that string, or as an `attachment` record with
  `attachment.type: queued_command`, `commandMode: task-notification`, `origin: {"kind":
  "task-notification", ...}` and the string in `attachment.prompt`. Bash background tasks use the
  same tag with their own tool-use id, so the match is on the Agent launch's tool-use id. {#shape-done}
- **Teammates.** No teammate in eight transcripts got a task-notification. A teammate's events
  are `user` string records holding `<teammate-message teammate_id="<name>" color=...
  summary=...>` at the start of a line: either a message (has `summary`), or a body that is JSON
  `{"type": "idle_notification", "from", "timestamp", "idleReason", "result", "summary"?,
  "failureReason"?}` with `idleReason` `available` or `failed`. No shutdown or termination
  message appears. The lead's `SendMessage` tool_use (`input.to`) restarts a teammate. {#shape-teammate}

**In flight, decided.** A plain agent is in flight from its `async_launched` result until a
task-notification names its tool-use id, whatever the status. A teammate is listed with its last
state: `running` (nothing since launch), `working: the lead messaged it at T`, `sent a message at
T`, or `idle since T` (with `(failed)` when so), plus its last message's time and summary, or
`no message sent: still owed work` when it went idle having sent none. The transcript cannot tell
a final report from a partial one ("report part 1"), so this is the conservative reading the brief
asked for: an idle teammate is never taken as done. Quotes of the tags inside tool results, and
sidechain records, are ignored. {#in-flight}

## Tests {#tests}

Extended `tests/test_compaction_handoff.py` (no new file):

- `test_agents_in_flight_ride_the_save_state_and_the_handoff_file[save-state|precompact]`: a goal,
  then four launches (done by a user-record notification, done by a `queued_command`
  notification, running with a tool result QUOTING its notification, an idle teammate with no
  message). Through `rmx save-state --transcript` and the PreCompact hook, then SessionStart
  (compact): both files list the running agent (id, launch second) and the idle teammate marked
  idle, neither done agent; in the handoff file the section sits after the goal, before git.
- `test_agents_in_flight_are_capped_newest_first_within_the_handoff_bound`: 40 running agents, 200
  milestones and long memory titles: the file is <= 40,000 B, the section is under the head and
  before git, lists agents 28-39 and states `28 older`.
- `test_unreadable_transcript_says_so_in_one_line_and_guesses_no_goal[garbage|missing]` (extended):
  the agents section of the save-state and of the handoff file says so in one line.

RED at `24a96faa` (tests only; log `workflow/review-output/fix-bug318p3-red.log`): all 5 fail, each
with its E line `AssertionError: bug-318 p3: no `## Agents in flight` section in ...`
(save-state for the two entry tests and both unreadable cases, the handoff file for the cap test). {#red}

## Mutations {#mutations}

Each mutant was committed as an unreferenced commit (`refs/mutants/<x>`; the working tree was
restored with `git checkout -- src/refmatrix/handoff.py` in its own command and `__pycache__`
cleared), then run on the local lane against the five new and extended test cases.

| mutant | sha | change | result | killing E line |
|---|---|---|---|---|
| (a) completion ignored | `77a058dc` | `done.update(())`: no task-notification is counted | 2 failed, 3 passed | `AssertionError: save-state: a completed agent is listed as in flight` |
| (b) teammate idle = done | `16301302` | an idle notice adds the teammate to `done` | 2 failed, 3 passed | `AssertionError: save-state: the idle teammate is not listed as idle` (`assert (0 == 1)`) |
| (c) section outside the bound | `8317f2cb` | the block left out of `recall_state_blocks` and appended after `fit_blocks` | 3 failed, 2 passed | `AssertionError: the section is not after the goal and before git: (214, 15581, 1191)` |

Logs: `workflow/review-output/fix-bug318p3-mut-{a,b,c}.log`. {#mutation-table}

## Verify {#verify}

Lane `rmxtest1`, sha `96df9fc8`, 25 files: the test file, every test file importing
`handoff` or the recall-state support module, and the 9 repo guards: **931 passed, 1 xpassed in
1055.55s** (`workflow/review-output/fix-bug318p3-verify.log`). The xpass is the known non-strict
`xfail(strict=False, reason="bug-312 (flaky)")` in `test_task25_1_recall_budget.py`. GREEN on the
new tests alone: 5 passed (`fix-bug318p3-green.log`). `./scripts/lint-gmd.sh`: 0 errors. {#verify-run}

## Size {#size}

`handoff.py` +133 lines, of which ~111 are code (the rest docstrings and comments), one module.
That is a little over the brief's ~100; the lead's call whether to trim (the `SendMessage`
restart tracking and the message summary are the optional parts, ~10 lines). On the live lead
transcript (17 MB) the reader takes ~0.3 s and the section is ~2.6 KB with 12 listed and 6 cut. {#size-lines}

## Open {#open}

- The save-state is the source: a `/save-state` then `/clear` shows the agents as of the save; an
  agent that finished in between is still listed. The handoff file names the save-state it came
  from.
- A teammate's state is its last event only; a teammate that sent its final report and went idle
  is listed as idle with that message's time and summary, by design (see [[#in-flight]]).

## Lead fold: unparsable lines counted {#fold}

The lead asked, before merge, that agent-marker lines that are not JSON be counted rather than
skipped silently (CLAUDE.md `#no-silent-failures`). Fold RED at `9954c903` (tests only) failed
2 cases, both with `AssertionError: save-state: the skipped transcript lines are not counted`.
The fix at `0ae6ddfa` makes the section's `source:` line end with `(N unparsable line(s) skipped)`
when N > 0. The verify run at `0ae6ddfa` (test file + 9 guards) passed 429. Mutant d at
`c66f002e` (count dropped) failed 2 tests with the same E line. Logs, kept in the clone:
`fix-bug318p3-{fold-red,fold-verify,mut-d}.log`. Merged `7514ba6d`. {#fold-body}
