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

Branch `red-240`, tests at `36615fd7` (file `tests/test_hook_cost_baseline.py`, 24 tests, no
production code), master merged in at `60a2e6cb` (L417). Run `red240-run3` on lane slot rmxtest1
(`LANE_GROUP=A`: the clone is not listed in `scripts/lane-groups.conf`): **24 failed in 2.20s**, log
`workflow/review-output/red240-run3.log`. Earlier runs: `red240-run1` (`4d1867af`) and `red240-run2`
(`396ad090`, 22 failed) were before L417; run 1 differed from run 2 only in that two report tests read
the CLI's stdout before checking its exit (a `JSONDecodeError` E line), fixed. {#run}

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
  prompt), `tool_calls`, `excluded` (`no_cwd`, `unparseable`, `outside_window`, `before_first_prompt`,
  `not_hook`, `no_prompt_cwd`), `no_prompt_cwds` (`cwds`, `rows`, `tool_pre`), `rows_read`, `rows_counted`,
  and with a harness file `wait_ms`, `sum_ms` (`p50`, `p95`) and `untimed_keys`. `--out` writes the GMD
  report: `## ... {#before}`, bullets `- sha:`, `- Claude Code:`, `- machine:`, `- load:`,
  `- window: 7 days ...`, a per-command table (median, p95, floor, added), a per-prompt table (wait, sum),
  an unmeasured list, one line saying how many cwds had no prompt marker and their rows and `tool-pre`
  calls ("... no prompt marker: 1 cwd, 5 rows, 3 tool-pre calls"), and a limitation line (two sessions at
  once in the same cwd merge); no command line, argv value, cwd or raw row.
- **Attribution (L417 (1)):** a row's session is its `cwd`; `cli.log` gets no new field. A row with no
  `cwd` is excluded and counted; a cwd with no prompt marker is excluded and counted.
- **Prompt boundary (L417 (2)):** a prompt runs from one `focus hook --event input` marker to the next in
  its cwd. A UserPromptSubmit row (key `focus hook --event input`, `scan-prompt ...`,
  `memory recall --stdin-json`, `rules fire --event UserPromptSubmit`) goes with the nearest marker within
  2 s on either side; every other row goes with the last marker at or before it (none: excluded as
  `before_first_prompt`). Exclusion order for a row with several reasons: not-hook, outside the window,
  no cwd, no-prompt cwd, before the first prompt.
- The `cli.log` key of a row: the leading non-flag tokens of its argv, then its first flag (with its value
  only for `--event`). p50 is the median, p95 the nearest rank. Tool calls per prompt are the
  `focus hook --event tool-pre` rows. A harness entry with `key` null runs once per prompt
  (UserPromptSubmit, Stop) or once per tool call (PreToolUse, PostToolUse); other events add nothing per
  prompt.

## Tests {#tests}

Every failure below is the feature being absent: neither `eval/hook_cost/` nor the committed report
exists at `36615fd7`. The fixtures' own arithmetic was recounted outside the tests by an independent
attribution of the written file (265 non-blank lines; 20 prompts; exclusions 4 not-hook, 3 no-cwd, 2 outside
the window, 2 before the first prompt, 5 in the clone cwd, 1 unparseable; file in ascending `ts`; the early
`scan-prompt` of three prompts lands within 2 s of its own marker). The three E-line shapes (L = `harness.py`, R = `report.py`):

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
| `test_a_sibling_logged_just_before_its_marker_still_counts_toward_its_prompt` (L417 (2): three prompts, `scan-prompt` 1 s before its marker) | AC-2 | E-cli (R) |
| `test_only_a_prompt_event_row_reaches_back_to_the_next_marker` (L417 (2): a `tool-pre` 1 s before the first marker is excluded) | AC-2 | E-cli (R) |
| `test_the_report_after_a_run_lints_clean_and_holds_no_argv` (now also the clone-cwd line and the limitation line) | AC-3 | E-cli (R) |
| `test_the_committed_baseline_report_exists_lints_clean_and_holds_no_argv` | AC-3 | E-doc |

Fakes (both registered in `workflow/test_mock_registry.md`): a stub `rmx` on the hook's `$HOME/bin` that
records cwd, `REFMATRIX_ROOT` and args and exits 0; a stub `claude` printing a version. The planted
entries of AC-1 are an injected `render`, the generator's output being the thing a test cannot add an
entry to.

## Spec issues {#spec-issues}

Each ruled by L417 (master `60a2e6cb`, spec `#amend-l417`) unless it says otherwise.

1. `cli.log` rows carry no `session`: ruled, attribution is by `cwd`, d3 holds. Tests: two interleaved cwds,
   the no-`cwd` and no-marker-cwd exclusions, the merged-sessions limitation line.
2. The prompt boundary: ruled, marker to marker in a cwd, a UserPromptSubmit row to the nearest marker within
   2 s, every other row to the last marker at or before it. Tests: the early-`scan-prompt` case and the
   before-first-marker case. The set of UserPromptSubmit keys is RED's choice (listed above).
3. The `cli.log` key, the tool-call definition and the percentile method: RED's `#interface` is the
   contract (L417 (3)).
4. d2's real daemon is not tested (the stub `rmx` answers); checked at the BEFORE run (L417 (4)).
5. The measured set is `_claude_hook_block` alone; the grep hooks are listed as unmeasured (L417 (4)).
6. "Lints clean" is zero errors and no non-`dangling-doc` warning on the report plus the spec; the repo
   gate is the lead's (L417 (4)).
7. `test_the_committed_baseline_report_...` passes once GREEN commits the BEFORE report (L417 (4)).
8. The merge of master into `red-240` fired `rmx rules check fixed-is-reachable` on bug-registry rows that
   came in from master (no change of RED's); nothing to fix on this branch.
