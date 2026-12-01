---
gmd: "0.1"
id: task-1k-red-notes
title: "Task 1k RED notes: R0-c's envelopes, the AC-1..AC-14 tests and their E lines"
tags: [implementation-summary, red, compaction, save-state, recall-state, hooks]
metadata:
  node_type: implementation-summary
  status: red-complete
  created: 2026-11-30
---

# Task 1k RED notes {#root}

rel: implements -> [[task-1k-compaction-save-state#acceptance]]
rel: implements -> [[agent-brief-red-1k#root]]
rel: derives-from -> [[1k-compaction-evidence#root]]

red-1k (`ch-builder`, RED role, process v2) wrote the tests for the approved 1k spec. No production
code changed. The tests are appended to `tests/test_compaction_handoff.py`, and the envelopes are in
`tests/fixtures/handoff_envelopes/`. GREEN makes the tests pass and never changes them. {#lead}

## Orient {#orient}

- **Memory recall** on "compaction handoff precompact": only save-state cards came back, through
  `scripts/rmx-master`. The MCP recall returned 0 hits. No feedback rule is specific to 1k.
- **Context lookups:**
  - `_precompact_hook` is in `cli/state_cmds.py`. It skips a subagent and passes
    `sync=False` from the generated `--no-sync`.
  - `write_pulled_handoff` and `gate_status` are in `handoff.py`.
  - The PreCompact entry is inline in `hooks._claude_hook_block`.
- **Bug registry:**
  - bug-307: the gate, the pull and PreCompact key on `agent_id`. AC-3 and AC-6 keep that
    for the bridge and the nudge.
  - bug-308: deny is JSON at exit 0, and a failure allows. The new entries go through `_counted`.
  - In the `memory-session` family: bug-318 (the 40,000 B fit, D10) and bug-405 (agents
    ordering, which 1k's agents block inherits).

{#orient-body}

## R0-c: the real envelopes {#r0c}

R0-c ran on lane slot `rmxtest1` (Claude Code 2.1.333, headless `claude -p --setting-sources project`).
It used a throwaway project whose only hooks copied each stdin raw. Group B slots (`rmxtest4-6`)
hold no Claude token, so the probe ran on a token-holding slot. It was a probe, not a test run.

**All three sources fire headless:**
- `resume`: `claude -p --resume <sid> "..."`;
- `compact`: `--resume <sid> "/compact"`;
- `clear`: `--resume <sid> "/clear"`.

The lead does not need to record `resume` interactively. Fixtures are in
`tests/fixtures/handoff_envelopes/` (commit `526e9a42`, on its own), with ids, home and project
paths replaced and every key kept:
- `session_start_{startup,resume,compact,clear}.json`;
- `pre_compact_manual.json`;
- `user_prompt_submit.json` (prompt replaced);
- `post_tool_use_bash.json`;
- `assistant_usage_row.json` (content replaced).

**What the envelopes show:**
- `resume` adds `context_tokens`, `seconds_since_last_response`, `prompt_cache_likely_expired`
  and `estimated_cache_write_usd`.
- `compact` adds `model` (`claude-opus-5-5`) and `prompt_id`.
- `clear` and `startup` carry only the five common keys.
- The manual PreCompact has `custom_instructions: null`.
- The usage row's sum was 18,322, against the boundary's `preTokens` of 18,327, which matches the
  evidence's 0.1-1% trail. {#r0c-body}

## The tests and their E lines {#tests}

The tests were run on a group B lane (`rmxtest5`): log `red-1k-r1` at `af57bebc`, 28 failed in 152.53 s. In that run, AC-13 failed on its own fixture (`assert 8067 < 8000`, the goal block was over the 8,000 B the test assumes). `79a5d70e` cut the fixture to 70 rows, and `red-1k-r2` at `79a5d70e` shows its failure for the reason it names. Each line below gives the AC and then the E line.

- `tests/test_compaction_handoff.py::test_precompact_starts_the_bridge_after_the_save_and_prints_the_exact_instruction` (AC-1): E AssertionError: AC-1: savestate_cahsess01 never became a memory row: PreCompact started no bridge job; jobs: []
- `tests/test_compaction_handoff.py::test_a_refused_bridge_start_is_loud_counted_and_pointed_at[daemon-stopped]` (AC-2): E AssertionError: D2: want one stderr cause line naming the bridge: 'MEMORY.md: 32 -> 9 lines, …'
- `tests/test_compaction_handoff.py::test_a_refused_bridge_start_is_loud_counted_and_pointed_at[writer-held]` (AC-2): E AssertionError: D2: want one stderr cause line naming the bridge: 'MEMORY.md: 32 -> 1 lines, …'
- `tests/test_compaction_handoff.py::test_subagent_precompact_starts_no_bridge_job_and_prints_nothing` (AC-3): E AssertionError: AC-3 control: the lead's PreCompact started no bridge job
- `tests/test_compaction_handoff.py::test_nudge_fires_once_per_crossing_and_again_after_precompact` (AC-4): E AssertionError: expected exactly one generated PostToolUse command containing 'handoff nudge'; got []
- `tests/test_compaction_handoff.py::test_nudge_threshold_follows_the_override_the_window_table_or_stays_off[pct70]` (AC-5): E the same: no generated PostToolUse `handoff nudge`
- `tests/test_compaction_handoff.py::test_nudge_threshold_follows_the_override_the_window_table_or_stays_off[no-pct]` (AC-5): E the same
- `tests/test_compaction_handoff.py::test_nudge_threshold_follows_the_override_the_window_table_or_stays_off[unknown-model]` (AC-5): E the same
- `tests/test_compaction_handoff.py::test_nudge_never_fires_for_a_subagent_or_an_unreadable_transcript[agent_id]` (AC-6): E the same
- `tests/test_compaction_handoff.py::test_nudge_never_fires_for_a_subagent_or_an_unreadable_transcript[missing]` (AC-6): E the same
- `tests/test_compaction_handoff.py::test_nudge_never_fires_for_a_subagent_or_an_unreadable_transcript[garbage]` (AC-6): E the same
- `tests/test_compaction_handoff.py::test_the_nudge_says_no_commit_no_deploy_and_the_template_says_how` (AC-7): E AssertionError: expected exactly one generated UserPromptSubmit command containing 'handoff nudge'; got [] (the planted guard cases passed before it)
- `tests/test_compaction_handoff.py::test_compact_clear_and_resume_write_the_whole_recall_state_and_arm_the_gate[compact]` (AC-8): E AssertionError: D9: blocks missing from the compact file: ['goal', 'bridge', 'memories', 'focus']
- `tests/test_compaction_handoff.py::test_compact_clear_and_resume_write_the_whole_recall_state_and_arm_the_gate[clear]` (AC-8): E AssertionError: D9: blocks missing from the clear file: ['goal', 'bridge', 'memories', 'focus']
- `tests/test_compaction_handoff.py::test_compact_clear_and_resume_write_the_whole_recall_state_and_arm_the_gate[resume]` (AC-8): E AssertionError: L395: SessionStart(resume) named no handoff file; stdout 1611 B starting 'unowned_in_root=1 …'
- `tests/test_compaction_handoff.py::test_compact_says_continue_and_clear_or_resume_say_report_and_wait[compact]` (AC-9): E AssertionError: L395: after compact the file head must say continue: 'recall-state · session cahsess01 …'
- `tests/test_compaction_handoff.py::test_compact_says_continue_and_clear_or_resume_say_report_and_wait[clear]` (AC-9): E AssertionError: L395: after clear the file head must say report and wait: 'recall-state · session cahclear01 …'
- `tests/test_compaction_handoff.py::test_compact_says_continue_and_clear_or_resume_say_report_and_wait[resume]` (AC-9): E AssertionError: L395: SessionStart(resume) named no handoff file; …
- `tests/test_compaction_handoff.py::test_agent_rows_are_classified_from_their_clones_transcripts_and_ledger` (AC-10): E AssertionError: D9 3: done is classed [], want DONE: '- **mate-done** general-purpose teammate `a1kdone00001`, … idle since …'
- `tests/test_compaction_handoff.py::test_goal_block_is_the_status_files_active_goal_verbatim[handoff.md]` (AC-11): E AssertionError: D9 2: no restore command
- `tests/test_compaction_handoff.py::test_goal_block_is_the_status_files_active_goal_verbatim[STATUS.md]` (AC-11): E AssertionError: D9 2: no restore command
- `tests/test_compaction_handoff.py::test_goal_block_is_the_status_files_active_goal_verbatim[oversize]` (AC-11): E AssertionError: D9 2: no restore command
- `tests/test_compaction_handoff.py::test_goal_block_is_the_status_files_active_goal_verbatim[none]` (AC-11): E AssertionError: D9 2: want one line saying there is no status file: []
- `tests/test_compaction_handoff.py::test_versions_and_bridge_blocks_say_state_version_and_lag[current]` (AC-12): E AssertionError: D9 5: want one daemon and one hub line: ['daemon running pid=42748'] []
- `tests/test_compaction_handoff.py::test_versions_and_bridge_blocks_say_state_version_and_lag[behind]` (AC-12): E AssertionError: D9 5: want one daemon and one hub line: ['daemon running pid=42853'] []
- `tests/test_compaction_handoff.py::test_versions_and_bridge_blocks_say_state_version_and_lag[down]` (AC-12): E AssertionError: D9 5: want one daemon and one hub line: ['daemon not running'] []
- `tests/test_compaction_handoff.py::test_an_oversize_handoff_keeps_blocks_1_to_5_whole_the_pointer_small_and_memories_once` (AC-13): E AssertionError: L395: SessionStart(resume) named no handoff file; stdout 1637 B … (`red-1k-r2` at `79a5d70e`)
- `tests/test_compaction_handoff.py::test_installed_hooks_carry_the_nudge_the_bridge_and_the_three_source_recall` (AC-14): E AssertionError: ['PostToolUse nudge entries (want one, no matcher): []', 'want one UserPromptSubmit nudge entry', 'a command still has --no-sync', … "memory recall --session-start matchers: ['startup|resume|clear']", 'a focus context entry remains', …]

{#tests-body}

## Spec issues {#spec-issues}

spec issues:

1. **Where a counted row lives.** The spec does not say where the counted rows go
   (`precompact-bridge`, `nudge-off`, `nudge`). The tests read `<store>/hook_failures.jsonl` and
   look for the name as a word in `hook` or `stderr`.
2. **The handoffs-ledger cause.** The tests read this as a `handoffs/ledger.jsonl` row whose `event`
   names the bridge and whose `cause` is non-empty.
3. **No first lines for the D9 blocks.** The tests pin them:
   - `hub ` (beside `daemon `) for block 5;
   - `memory bridge` for block 6;
   - for blocks 9 and 10, the existing headers `# rmx recall · ` and `focus · N events`;
   - the head's source rule: `continue` after compact, `report` and `wait` after clear or resume.
4. **No text for the agent row (D9 3).** The tests pin:
   - `N commit(s)`;
   - `N dirty` or `clean`;
   - `<branch>@<tip>`;
   - the class words `DONE`, `PARTIAL`, `NOT-STARTED` and `LIVE`.

   Two parts of D9 are ambiguous, so the tests use only the unambiguous form of each:
   - LIVE's "written ≤ 10 min after last idle": only the waiting form is tested.
   - "A message to the lead": read as a `SendMessage` tool_use in the agent transcript after the
     last commit.
5. **A conflict with C1's existing tests.** Two C1 tests in this file disagree with D9 and D10:
   - `test_session_start_writes_the_full_recall_state_to_a_per_session_file` wants the file to be
     byte-identical to `rmx recall-state --session S`, and the pointer at most 1,024 B.
   - D9 makes the head depend on the source, and D10 allows a 9,000 B pointer.

   GREEN cannot change those tests, so this needs a lead ruling (or build-1j4's fold).
6. **AC-3 passes at base on its own claim.** At base no PreCompact starts a job, so the subagent
   half holds. The test is seen failing on its positive control (the lead's PreCompact starts no
   job).
7. **The hub is tested only as not running** (a real sandbox state). Nothing tests a hub version
   that is behind: no hub fake that reports a version is registered.
8. **`compaction_nudge` "imports"** is read as two things:
   - `CHANNEL_BUDGET_BYTES["compaction_nudge"] == 512`;
   - a `HOOK_COMMAND_CHANNELS` entry that maps to it.
9. **R0-c saw inputs D4 does not use.** The `compact` envelope carries `model`, and `resume`
   carries `context_tokens`. D4 reads the model and the usage from the transcript.
10. **One new mock.** `_VersionDaemon` (it answers `ping` with a set version, like
    `_OldOpDaemon`) is registered in `workflow/test_mock_registry.md`. {#spec-issues-body}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/lane-local.sh … red-1k-r1 (af57bebc) -> "28 failed in 152.53s"; R0-c: claude -p on rmxtest1 -> SessionStart sources startup, resume, compact, clear recorded
SA-10 power:   every test above fails at af57bebc / 79a5d70e with the E line given (no import, collection or fixture error after the AC-13 fixture fix)
SA-8 handoff:  spec issues 1-9 -> the lead (rulings for GREEN); issue 5 -> build-1j4's fold or a lead ruling
```

{#self-audit-body}
