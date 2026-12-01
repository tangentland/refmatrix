---
gmd: "0.1"
id: task-24.0-red-notes
title: "Task 24.0 RED notes: the hook-cost baseline tests, the interface they pin, each test's E line, spec issues"
tags: [red-notes, plan-24, hooks, measurement]
metadata:
  node_type: implementation-summary
  kind: feature red
  created: 2026-12-01
---

# Task 24.0 RED notes {#root}

rel: implements -> [[task-24.0-hook-cost-baseline]]
rel: related-to -> [[agent-brief-red-240]]

Branch `red-240`, tests at `396ad090` (file `tests/test_hook_cost_baseline.py`, 22 tests, no
production code). Run `red240-run2` on lane slot rmxtest1 (`LANE_GROUP=A`: the clone is not listed in
`scripts/lane-groups.conf`): **22 failed in 2.05s**, log `workflow/review-output/red240-run2.log`.
An earlier run, `red240-run1` at `4d1867af`, differed only in that two report tests read the
CLI's stdout before checking its exit (their E line was a `JSONDecodeError`); that is fixed and the
file re-run once. {#run}

## Orient {#orient}

- Memory recall on the task's subject (hook cost, `cli.log`, render timing): nothing.
- Context: `hooks._claude_hook_block` (renders the entries), `hooks.render_managed` (adds the user-global
  search hooks, which R3 lists as unmeasured instead), `telemetry.log_cli` (the `cli.log` row shape),
  `workflow/measurements/instruction-probes/cost/baseline.py` (I1.b0's timing code), the lane scripts.
- Bug registry on the area (hook cost, latency, baseline): no row about this mechanism; bug-116, bug-162
  and bug-176 are other hook-budget rows, none touch the harness.

## The interface the tests pin {#interface}

The spec names the files and the figures, not the call shapes. RED chose these; GREEN builds to them, or
the lead rules otherwise.

- `eval/hook_cost/harness.py`, loadable by file path with stdlib plus `refmatrix` only:
  `measure(project_root, *, runs, warmups, render=None, env=None) -> dict`, where `render(project_root,
  flags)` returns a `hooks._claude_hook_block`-shaped dict (default: that generator, fed the recorded flags
  and a THROWAWAY refmatrix root). Result: `sha`, `claude_version`, `machine`, `load_avg` (3 numbers),
  `runs`, `warmups`, `floor` (`median_ms`, `p95_ms`, `min_ms`, `max_ms`), `entries` (one per command, in
  render order: `event`, `matcher`, `key`, `command`, `median_ms`, `p95_ms`, `floor_ms`, `added_ms`) and
  `unmeasured` (`name`, `wall_ms`). CLI: `--project DIR --runs N --warmups N --out FILE`.
  Each entry gets one fixture envelope (`hook_event_name`, `session_id`, `cwd` outside the project,
  `tool_name` accepted by the matcher). Commands run with cwd and `REFMATRIX_ROOT` in a throwaway root,
  never under the project or the dev tree (d2).
- `eval/hook_cost/report.py` CLI: `--cli-log FILE [--harness-json FILE] --now ISO --window-days N
  [--json] [--out FILE --stage before]`. `--json` prints `prompts`, `commands` (key -> `p50`, `p95` runs per
  prompt), `tool_calls`, `excluded` (`no_session`, `unparseable`, `outside_window`, `before_first_prompt`,
  `not_hook`), `rows_read`, `rows_counted`, and with a harness file `wait_ms`, `sum_ms` (`p50`, `p95`) and
  `untimed_keys`. `--out` writes the GMD report: `## ... {#before}`, bullets `- sha:`, `- Claude Code:`,
  `- machine:`, `- load:`, `- window: 7 days ...`, a per-command table (median, p95, floor, added), a
  per-prompt table (wait, sum), an unmeasured list; no command line, argv value, cwd or raw row.
- The `cli.log` key of a row: the leading non-flag tokens of its argv, then its first flag (with its value
  only for `--event`). A prompt is a `focus hook --event input` row, and the rows after it in the same
  session, up to the next one, belong to it. p50 is the median, p95 the nearest rank. Tool calls per
  prompt are the `focus hook --event tool-pre` rows. A harness entry with `key` null runs once per prompt
  (UserPromptSubmit, Stop) or once per tool call (PreToolUse, PostToolUse); other events add nothing per
  prompt.

## Tests {#tests}

Every failure below is the feature being absent: neither `eval/hook_cost/` nor the committed report
exists at `396ad090`. The fixtures' own arithmetic was recounted outside the tests (260 non-blank
lines; 20 prompts; exclusions 4 not-hook, 3 no-session, 2 outside the window, 2 before the first prompt, 1
unparseable). The three E-line shapes (L = `harness.py`, R = `report.py`):

- **E-load**: `FileNotFoundError: [Errno 2] No such file or directory: '.../eval/hook_cost/harness.py'`
- **E-cli**: `AssertionError: .../Python: can't open file '.../eval/hook_cost/{harness,report}.py': [Errno 2] ...` then `assert 2 == 0`
- **E-doc**: `AssertionError: .../workflow/measurements/hook-cost-baseline.md does not exist: the BEFORE run was not committed`

| test | AC | E line |
|---|---|---|
| `test_a_planted_slow_entry_is_timed_above_its_sleep_and_the_floor_stays_low` | AC-1 | E-load |
| `test_the_harness_times_every_entry_the_render_holds` | AC-1 | E-load |
| `test_each_entry_gets_one_fixture_envelope_for_its_event_and_matcher` | AC-1 | E-load |
| `test_the_cli_times_every_entry_of_the_recorded_flags_and_never_touches_the_project_store` | AC-1 (R1, d2) | E-cli (L) |
| `test_an_entry_names_the_cli_log_key_its_rows_land_under` (5 cases) | AC-1/AC-2 join | E-cli (L) |
| `test_the_unmeasured_hooks_that_exist_are_listed_with_one_wall_clock_timing_each` | R3 | E-cli (L) |
| `test_the_baseline_script_calls_the_harness_it_keeps_no_second_timer` (a source guard, must-fail shape planted) | R1 | E-load |
| `test_counts_per_prompt_are_exact_over_two_interleaved_sessions` | AC-2 | E-cli (R) |
| `test_rows_that_are_not_counted_are_counted_as_excluded_never_dropped_silently` | AC-2 | E-cli (R) |
| `test_wait_per_event_is_its_longest_command_and_the_sum_is_printed_beside_it` | AC-2 | E-cli (R) |
| `test_a_row_is_keyed_by_its_subcommand_path_and_first_flag_never_its_values` (6 cases) | AC-2 | E-cli (R) |
| `test_the_report_after_a_run_lints_clean_and_holds_no_argv` | AC-3 | E-cli (R) |
| `test_the_committed_baseline_report_exists_lints_clean_and_holds_no_argv` | AC-3 | E-doc |

Fakes (both registered in `workflow/test_mock_registry.md`): a stub `rmx` on the hook's `$HOME/bin` that
records cwd, `REFMATRIX_ROOT` and args and exits 0; a stub `claude` printing a version. The planted
entries of AC-1 are an injected `render`, the generator's output being the thing a test cannot add an
entry to.

## Spec issues {#spec-issues}

1. **`cli.log` rows carry no `session`** (`telemetry.log_cli` writes `ts argv cwd exit_code latency_ms
   outcome error pid source out_bytes out_tokens_est`; the live log has none). R2 and AC-2 ("two interleaved
   sessions", "a row without a session is counted as excluded") need one, and d3 says no new field in any
   row. Tests use a `session` key; on the real log the report would exclude every row. The lead rules:
   a field on hook rows (against d3), or another attribution.
2. A prompt boundary is not defined. The marker row is `focus hook --event input`; its UserPromptSubmit
   siblings run in parallel and the log's `ts` has one-second resolution, so a sibling can land before the
   marker and count toward the previous prompt on real data.
3. The `cli.log` key, the tool-call definition (`tool-pre` rows; the instruction dispatcher's matcher is
   wider) and the percentile method are not defined; pinned above.
4. d2's "real test daemon" is not tested (the stub `rmx` answers); only that no command runs in the project's
   or the dev tree's store. The BEFORE run is where it is checked.
5. The measured set is `_claude_hook_block` alone; `render_managed` also adds the two user-global grep
   hooks, which R3 lists as unmeasured.
6. "Lints clean" is tested as zero errors and no warning other than `dangling-doc` on the report plus the
   spec; the repo-wide `./scripts/lint-gmd.sh` gate is the lead's.
7. `test_the_committed_baseline_report_...` cannot pass until GREEN's BEFORE run is committed at
   `workflow/measurements/hook-cost-baseline.md`.
