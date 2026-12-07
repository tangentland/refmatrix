---
gmd: "0.1"
id: task-cf1-hook-report-surface-summary
title: "Task CF1 GREEN summary: the prompt-hook reporter, the report kind, the index findings"
tags: [task, class-fix, cf1, green, hooks, silent-failure, memory-index]
metadata:
  node_type: summary
  kind: class fix GREEN
  pop_row: 1p
  created: 2026-12-03
---

# Task CF1 GREEN summary {#root}

rel: implements -> [[agent-brief-green-cf1]]
rel: implements -> [[task-cf1-hook-report-surface#files]]
rel: evidence-for -> [[task-cf1-hook-report-surface#red]]
rel: related-to -> [[task-cf1-red-notes]]
rel: related-to -> [[finished-bugs#bug-497]]
rel: related-to -> [[finished-bugs#bug-528]]

`kind: class fix GREEN`. Branch `green-cf1`, base `ce086ed3` (RED's tests `a090d0e7`, master
`dc9d690d`), src head `db239847`. No test RED wrote was changed. {#summary}

## What changed {#changed}

- New `src/refmatrix/hook_reports.py` (D2): `REPORTED = ("scan-prompt", "memory recall", "handoff
  remind")`; `@reported(command, root=..., event=...)` wraps a click callback, active only when
  `invocation_source() == "hook"`, tees `sys.stderr` for the call (every write reaches the real
  stream unchanged), keeps an exception leaving the callback as one line (`Error: <message>` for a
  `ClickException`), re-raises it, and calls `record`; a failure inside the reporter is said on the
  real stderr and never changes stdout or the exit. `record` is THE writer of `report` rows into
  `<store>/hook_failures.jsonl`: one `O_APPEND` write per row, one row per distinct normalised line
  (hex ids of 8+ with a digit, then digit runs, to `#`), at most 3 a call (`more: N` on the third),
  skipped when the file's last 64 KiB hold the same `hook` and `key` within
  `RMX_HOOK_REPORT_EVERY_S` (3600 s). The wrapper marks the callback `__rmx_hook_reports__`.
- The decorator on `scan_prompt_cmd` (`cli/scan_cmds.py`), `memory_recall` (`cli/memory_cmds.py`;
  the row's `event` is `SessionStart` for `--session-start`, else `UserPromptSubmit`) and
  `handoff_remind` (`cli/state_cmds.py`).
- `instructions.py`: `FAILURE_KINDS` gains `report`; `failure_report` says one line `rmx hook
  reports: N report(s) since <ts> (last: <command>: <line>), newest <ts>`; `_said_rows` sums every
  kind in `FAILURE_KINDS` (bug-528, L458 Q206 = a: it left out `handoff`, so each SessionStart said
  the rows past the dispatcher and capture counts again).
- `hooks._add_failure_report_entry` also counts a REPORTED command as a producer (the render stays
  byte-identical: the agent ledger already renders the entry). `telemetry.hook_failures_view` counts
  `report` (it reads `FAILURE_KINDS`); `instructions_lines` prints `report N`.
- `memory_index._map_findings` is the one judge for both surfaces (D5, bug-497): a stale impression
  lesson is a finding (`<id> names no memory`), and the missing feedback map of a marked dir moved
  into it from `check_classes` (`missing (N feedback memories)`, new keyword `marked`). The one
  stderr line of `_say_stale_lessons` stays. `switches.py`: docstring only (its log stays,
  its line is also recorded). {#changes}

## The R rows {#rows}

Logs in `workflow/review-output/`. `green-cf1-run1` is `tests/test_hook_reports.py`,
`tests/test_hook_wiring.py` and `tests/test_memory_index.py` at `db239847`: 6 failed, 179 passed.

| R | test | result at `db239847` |
|---|---|---|
| R1 | `test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start` (5 cases) | 5 passed |
| R2 | `test_hook_reports.py::test_a_healthy_prompt_records_no_report[scan]`, `[recall]` | 2 FAILED, see `#open` 1 |
| R3 | `test_hook_reports.py::test_a_repeated_report_is_one_row_per_hour` (2 cases) | 2 passed |
| R4 | `test_hook_wiring.py::test_a_failure_row_is_said_once_across_releases[every-kind]` (and the 3 older cases) | 4 passed |
| R5 | `test_hook_wiring.py::test_every_prompt_hook_command_keeps_its_stderr` | passed |
| R6 | `test_memory_index.py::test_every_class_map_finding_is_on_the_note_line` (3 cases) | 3 passed |

The four other failures of `green-cf1-run1` are in `#open` 2 and 3. {#rows-table}

## Runs {#runs}

| log | sha | what | tally |
|---|---|---|---|
| `green-cf1-run1` | `db239847` | RED's three files (`test_hook_reports`, `test_hook_wiring`, `test_memory_index`) | 6 failed, 179 passed; the failures are `#open` 1-3 |
| `green-cf1-run3` | `6e710239` (red-cf1 `018e9218` merged, L462) | RED's three files again | 1 failed, 184 passed: only bug-493 (`test_no_second_supersedes_mapper_in_src`, `{'practices.py': 3}`, same E at master); R1-R6 all pass |
| `green-cf1-run2` | `db239847` | the tests of the files touched: `test_context_cost`, `test_hooks_reproducible`, `test_hooks`, `test_hook_install_and_promote`, `test_import_layering_census`, `test_split_module`, `test_pointer_error_surfacing`, `test_recall_hook_budget`, `test_injection_capture`, `test_rerank_degrades_are_surfaced`, `test_repo_hooks_in_sync`, `test_verb_parity`, `test_mcp_parity`, `test_instruction_units`, `test_learn_switch` | 4 failed, 1364 passed, 1 skipped, 1 xpassed |
| `green-cf1-base-run2` | master `dc9d690d` | the 4 failures of run 2 | the same 4 fail, same E lines (`handoff.py: 2 imports of refmatrix.verbs, ratchet 1`; `state_cmds.py:427: binds from the package ...` (428 at `db239847`: my one import line above it); `.claude/rmx-instructions.json is out of sync with its units` twice) |
| `green-cf1-base-supersedes` | master `dc9d690d` | `test_no_second_supersedes_mapper_in_src` | fails, `{'practices.py': 3}` |
| `green-cf1-m1` .. `-m6` | mutant commits | the killing nodes (`#mutants-table`) | each fails for its E line |

Lane runs used: 11 of 12. {#runs-table}

## Mutants {#mutants}

Each mutant is a `git stash create` commit (the tree restored by `git checkout -- <file>` in its
own command, tree shown clean, no mutation left), run on the mini on the killing node only.

| # | file | mutation | killing test | log | E line |
|---|---|---|---|---|---|
| M1 | `hook_reports.py` | record only on a non-zero exit (`if lines and code:`) | R1 (4 of 5 cases) | `green-cf1-m1` | `want ONE `report` row in hook_failures.jsonl, got 0` |
| M2 | `hook_reports.py` | dedupe key is the raw line | R3 `[default-hourly]` | `green-cf1-m2` | `want 1 `report` row(s) for 3 identical-but-for-the-id calls, got 3` |
| M3 | `instructions.py` | `_said_rows` sums `two + agents` (without `handoff`, `report`) | R4 `[every-kind]` | `green-cf1-m3` | `every-kind: rows said again, or a cut file not read` |
| M4 | `instructions.py` | `failure_report` skips the `report` kind | R1 (5 cases) | `green-cf1-m4` | `want ONE `rmx hook reports: 1 report` line at SessionStart, got []` |
| M5 | `hook_reports.py` | the wrapper drops its mark (the walk would pass an unmarked REPORTED command) | R5 | `green-cf1-m5` | `handoff remind: REPORTED but its callback carries the mark None` (and the two others) |
| M6 | `memory_index.py` | the stale impression lesson is on stderr only | R6 (2 stale cases) | `green-cf1-m6` | `--check does not fail on a lesson that names no memory: rc=0 'MEMORY.md: in sync` |

Survivor by design: `_add_failure_report_entry` not counting a REPORTED command. No render changes,
because the launch ledger's always-rendered producers already add the report entry, so no test can
fail on it (the spec's "byte-identical"). {#mutants-table}

## The noise run {#noise}

Spec `#mutants`. The three generated commands, run as hooks (`bash -c` of the rendered
UserPromptSubmit entries, `RMX_INVOCATION_SOURCE=hook`), against a COPY of the live read snapshot
(`catalog.read.duckdb` copied as the active slot of `mkdtemp()/refmatrix/.refmatrix`, no daemon, no
hub, `HOME` a temp dir; `REFMATRIX_ROOT` set on those subprocesses only, never exported), with six
real-shaped prompts (symbol questions, a test fix, "ok thanks", a save-state remark), each with a
fresh session id:

- `scan-prompt`: delivered 1.5-7.6 kB on 5 of 6 prompts; **0 lines recorded**. (A first pass with
  the copy under a root with no corpus recorded `rmx: grep backstop timed out after 15s over <tmp
  root> — no floor hits for [...]`: the grep floor ran over the 2 GB copy; an artifact of the copy,
  gone with the project dir named as the live one.)
- `handoff remind`: **0 lines** (the bash fast path exits before `rmx` when no gate file exists).
- `memory recall`: 1 row in 6 calls, `# rmx: warning: recall skipped: memory recall needs the daemon
  up (dense embedder lives there) or a replica + shared model workers` (the copy has no daemon: I may
  not start one; the one row is the hourly rate limit working across six identical lines). A
  recall against a served store is R2's recall case (`#open` 1).

The copy and its directory are removed at the end of the run. {#noise-lines}

## Self-audit {#self-audit}

```
SA-1 real:     the three generated commands as hooks on a copy of the live snapshot (above): scan 0 lines
               on 6 prompts, remind 0, recall 1 row (daemon-less copy); the first noise pass recorded a
               real grep-backstop line from scan-prompt into hook_failures.jsonl with exit 0 behind the
               command's own `2>/dev/null || true`
SA-10 power:   RED's R1, R3-R6 fail at `92b5e5f9` (no fix) for the E lines in task-cf1-red-notes `#tests-table`
               (logs red-cf1-run1/2/3); each mutant above fails its killing test for its own reason
SA-8 handoff:  R2's fixture and the 3 existing index tests -> `#open` 1, 2 (the lead's tests);
               registry rows (bug-497 fixed, bug-256/268 Guard) -> the lead
```
{#self-audit-body}

## Open {#open}

1. (Settled by L462: red-cf1 moved R2 to a healthy store and the three index tests to D5's note; `green-cf1-run3` passes them.) **R2 failed on RED's fixture** (`green-cf1-run1`): `[scan]` E `a healthy call recorded a report:
   ... 'rmx scan-prompt: supersedes cycle among b325_cycle_a, b325_cycle_b; delivered the original
   (bug-325)'` (`build_b325_store` holds the bug-325 cycle pair on purpose, and the plain prompt
   reaches it); `[recall]` E `... '# rmx: warning: global rows omitted: global store: daemon not
   running for <sandbox>/h/.refmatrix ...'` (no global-store daemon in the sandbox). Both lines are
   real stderr of REPORTED commands, so Q205 = a records them: the fixture is not healthy. The lead's
   to rule (a store without the cycle pair and a served global store, or a line that is not recorded).
2. **Three existing tests encode what D5 changes** (a marked dir with feedback and no feedback map now
   carries one `- index note: ...: missing (N feedback memories)` line): `tests/test_memory_index.py`
   `test_save_state_writes_the_index_from_the_daemons_graph`,
   `test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer]`,
   `test_the_daemon_down_bridge_renders_from_its_own_stores_graph`; each fails on `assert "- index
   note: " not in text` with `- index note: reference/reference_feedback_classes.md: 1 finding: missing
   (29 feedback memories)`. Their fixtures need a feedback map. Not edited.
3. Failures at master with the same E line, not CF1's: `test_memory_index.py::test_no_second_supersedes_mapper_in_src` (bug-493) fails with `{'practices.py': 3}`
   at `green-cf1-run1` and at master `dc9d690d` (`green-cf1-base-supersedes`); and the 4 of `green-cf1-run2` (the two layering tests and the two `test_repo_hooks_in_sync` drift tests, `green-cf1-base-run2`).
4. bug-532 (save-state prints the stale-lesson line twice) and bug-533 (`--check` prints `in sync`
   before the findings) stay, as ruled. Registry rows (bug-497 fixed, bug-256 and bug-268's Guard
   becomes R1, R5, bug-528 fixed) and ADR 0007's amendment are the lead's and ch-architect's.
5. The reporter reads `sys.stderr` at the write: a handler that bound the stream before the call (a
   `logging.StreamHandler()` created at import) bypasses the tee. The census finds none on these
   three commands (the logging lastResort handler reads `sys.stderr` per write); child processes
   writing fd 2 directly would also bypass it (none found, D1).
{#open-list}
