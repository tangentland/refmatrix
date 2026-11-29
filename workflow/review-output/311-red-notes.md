---
gmd: "0.1"
id: 311-red-notes
title: "31.1 R1-R5 RED notes (red-311): E lines, mutation contract, traps"
tags: [red, notes, plan-31, task-31.1, bug-244, bug-255, bug-258]
metadata:
  node_type: report
  created: 2026-11-29
---

# 31.1 R1-R5 RED notes {#root}

rel: implements -> [[agent-brief-red-311#rules]]
rel: depends-on -> [[task-31.1-frontmatter-type-refusal#acceptance]]
rel: depends-on -> [[task-31.1-frontmatter-type-refusal#mutations]]

RED branch `task-31.1-type-refusal-red` from master `59cad657`. Tests only: nothing in `src/`,
`tools/gmd/` or `scripts/` changed. {#lead}

## What was written {#written}

- New `tests/test_gmd_frontmatter_refusal.py` (AC-1, AC-2, AC-3, AC-4, AC-5, AC-7, AC-9, AC-10).
- New `tests/fixtures/rmx_gmd_pass_raises.py`: the R4 patch script.
- `tests/test_bug241_r2_l112.py`, `tests/test_bug241_r3_l114.py`: the four S2/M2 tests were
  re-pointed at the patch (AC-6). The daemon routes start the daemon as the script in the
  foreground, register it on the spawn ledger and root it under the `base` fixture's
  `short_root`. The in-process route runs the CLI as the script. `BAD_MD` left both files, and
  the docstrings no longer say "No mocks".

{#written-body}

## Lane runs {#runs}

| log | sha | what | counts |
|---|---|---|---|
| `311-red-r1.log` (mini) | `ab64c57e` | the new file, both S2/M2 files, `test_suite_discipline`, `test_wallclock_census` | 57 failed, 116 passed (4:25) |
| `311-red-m8.log` (local) | `55bfb964` (scratch) | mutation 8: the fixture stops patching | 5 failed (all five ids of the four re-pointed tests; S2's op test has two params), 8 passed |
| `311-red-m9.log` (mini) | `e221537a` (scratch) | mutation 9: an empty `id:` refused too | 12 failed (6 AC-1 empty rows, 6 list rows as at base), 50 passed |

The 57 failures are exactly the new RED tests. Everything else passed at RED: the AC-1
characterization rows, the AC-7 empty legs, AC-10 (iii), the four re-pointed tests and their
two guards, and the repo guards. {#runs-body}

## E lines (from `311-red-r1.log`) {#elines}

All test ids below are in `tests/test_gmd_frontmatter_refusal.py`.

| test (full node id) | AC | E line at RED | passes when |
|---|---|---|---|
| `tests/test_gmd_frontmatter_refusal.py::test_ac1_parse_gmd_refuses_a_non_empty_list_id_or_title[*]` (18: 6 shapes x strict/lenient/memory) | AC-1 | `Failed: DID NOT RAISE <class 'ValueError'>` | `parse_gmd` raises `GmdFrontmatterError` naming the key and `['a', 'b']`, for plain files too |
| `tests/test_gmd_frontmatter_refusal.py::test_ac1_every_other_shape_parses_as_at_base[*]` (42) | AC-1 | characterization, passes | unchanged |
| `tests/test_gmd_frontmatter_refusal.py::test_ac2_one_bad_file_is_skipped_and_named_and_the_batch_is_gmd_parsed[{docs-strict,docs-lenient,as-memory,plan-refresh}-list-id]` | AC-2 | `TypeError: cannot use 'list' as a dict key (unhashable type: 'list')` | the guard skips the file, `skipped_unparseable` = `[(bad, "GmdFrontmatterError: …")]` |
| `tests/test_gmd_frontmatter_refusal.py::test_ac2_one_bad_file_is_skipped_and_named_and_the_batch_is_gmd_parsed[{docs-strict,docs-lenient,as-memory}-list-title]` | AC-2 | `TypeError: expected string or bytes-like object, got 'list'` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac2_one_bad_file_is_skipped_and_named_and_the_batch_is_gmd_parsed[plan-refresh-list-title]` | AC-2 | `AssertionError: skipped_unparseable: []` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac3_the_ingest_op_result_names_the_skipped_file[list-id]`, `[list-title]` | AC-3 | `AssertionError: the GMD pass failed as a whole over one bad file: {… 'gmd_pass_failed': 4 …}` | op result `gmd_pass_failed` 0, `gmd_files_skipped` names the file |
| `tests/test_gmd_frontmatter_refusal.py::test_ac3_the_ingest_op_result_names_the_skipped_file[non-utf8]` | AC-5 | `AssertionError: the op result does not name the skipped file in \`gmd_files_skipped\`: {… 'gmd_pass_failed': 0 …}` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac3_rmx_ingest_names_the_skipped_file_and_exits_1[daemon-list-id]`, `[in_process-list-id]` | AC-3 | `AssertionError: the whole pass fell back:` (the "registered as plain docs" sentence) | one `Error:` line, `GMD pass skipped 1 markdown file …`, exit 1 |
| `tests/test_gmd_frontmatter_refusal.py::test_ac3_rmx_ingest_names_the_skipped_file_and_exits_1[daemon-non-utf8]`, `[in_process-non-utf8]` | AC-5 | ``AssertionError: `rmx ingest` exited 0 over a skipped file:`` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac3_the_agent_routes_job_record_names_the_skipped_file` | AC-3 | `AssertionError: the job record's top-level error does not name the skipped file: {… 'status': 'error' …}` | the job's top-level `error` carries the same sentence |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_flush_queue_refuses_the_file_twice_keeps_its_rows_and_syncs_the_rest[list-title]` | AC-4 | `TypeError: expected string or bytes-like object, got 'list'` | R2 sync order, both flushes, then the fix |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_flush_queue_refuses_the_file_twice_keeps_its_rows_and_syncs_the_rest[non-utf8]` | AC-5 | ``AssertionError: flush 1: `gmd_refused` does not name …/docs/a.md: None`` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_rmx_sync_names_the_refused_file_exits_1_and_refuses_it_again[list-title]` | AC-4 | `AssertionError: run 1: a crash` (the `TypeError` traceback) | `Error:` refusal line naming the path, exit 1, twice |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_rmx_sync_names_the_refused_file_exits_1_and_refuses_it_again[non-utf8]` | AC-5 | ``AssertionError: run 1: `rmx sync` exited 0 over a refused file`` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_a_daemon_records_the_refusal_on_every_flush_until_the_file_is_fixed[list-title]` | AC-4 | `AssertionError: the watch flush does not fail naming …/docs/a.md: '… watch flush failed: TypeError("expected string or bytes-like object, got \'list\'")'` | the watch and async-flush routes record the refusal, two async flushes, then the fix clears it |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_a_daemon_records_the_refusal_on_every_flush_until_the_file_is_fixed[non-utf8]` | AC-5 | `AssertionError: the watch flush does not fail naming …/docs/a.md: '… watch flush: paths=2 +1 ~0 -0'` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac5_a_file_the_gmd_pass_itself_skips_is_refused_unstamped_and_refused_again` | AC-5 | ``AssertionError: flush 1: the path the GMD pass skipped is not in `gmd_refused`: {'added': 1, … 'touched': 2 …}`` | step 2 of `#r2-sync-order` |
| `tests/test_gmd_frontmatter_refusal.py::test_ac7_the_lint_names_a_list_id_or_title_on_line_1_with_no_traceback[list-id-inline]`, `[list-id-items]`, `[list-name-no-id]` | AC-7 | `AssertionError: the lint crashed:` (the `TypeError` traceback) | one `bad-frontmatter-type` error on line 1 naming the key, exit 1 |
| `tests/test_gmd_frontmatter_refusal.py::test_ac7_the_lint_names_a_list_id_or_title_on_line_1_with_no_traceback[list-title-inline]`, `[list-title-items]` | AC-7 | `AssertionError: expected one bad-frontmatter-type issue: []` | same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac7_the_lint_names_a_list_id_or_title_on_line_1_with_no_traceback[empty-id]`, `[empty-title]` | AC-7 | characterization, passes | unchanged |
| `tests/test_gmd_frontmatter_refusal.py::test_ac7_the_upstream_gate_test_carries_the_frontmatter_type_cases` | AC-7 | `AssertionError: the upstream gate test lacks the 31.1 R3 cases` | upstream `scripts/test-lint-gates.py` has `bad-frontmatter-type` cases and passes |
| `tests/test_gmd_frontmatter_refusal.py::test_ac9_the_lint_refuses_exactly_what_parse_gmd_refuses[*]` (6 list shapes) | AC-9 | `AssertionError: <shape>: parse_gmd refuses {'strict': False, 'lenient': False, 'memory': False}` | both sides refuse the list rows |
| the same test, the 14 other shapes | AC-9 | characterization, passes | unchanged |
| `tests/test_gmd_frontmatter_refusal.py::test_ac10_both_sides_refuse_so_the_parity_step_adds_nothing[gmd-list-title]`, `[plain-list-id]` | AC-10 (i) | `AssertionError: the lint does not refuse <file>:` | the lint refuses; parity says nothing, exit 0 |
| `tests/test_gmd_frontmatter_refusal.py::test_ac10_a_lint_without_the_check_is_a_frontmatter_parity_error[gmd-list-title]`, `[plain-list-id]` | AC-10 (ii) | ``AssertionError: expected one `[frontmatter-parity]` error naming <file> and 'ingester only':`` | the new finding kind |
| `tests/test_gmd_frontmatter_refusal.py::test_ac10_the_repo_scope_has_no_frontmatter_parity_finding` | AC-10 (iii) | guard, passes | unchanged |
| `tests/test_bug241_r2_l112.py::test_s2_the_ingest_op_result_counts_a_failed_gmd_pass[metadata]`, `[none]`, `tests/test_bug241_r2_l112.py::test_s2_rmx_ingest_fails_loudly_naming_the_gmd_pass[daemon]`, `[in_process]`, `tests/test_bug241_r3_l114.py::test_m2_a_failed_gmd_pass_is_reported_at_the_top_of_the_job_record` | AC-6 | characterization, pass at RED (re-pointed at the patch) | stay green after GREEN |

{#elines-table}

## Mutation contract, rows 1-18 {#mutations}

GREEN's `src/` does not exist yet, so rows other than 8 and 9 are a contract: each names the
test that must kill the mutation once GREEN exists. Rows 8 and 9 were also run at RED, on
scratch branches. {#mutations-intro}

| # | mutation | killing test(s) |
|---|---|---|
| 1 | drop the `id` half | `test_ac1_parse_gmd_refuses…[list-id-*,plain-list-id-*]`, `test_ac2_…[*-list-id]`, `test_ac9_…[list-id-*]` |
| 2 | drop the `title` half | `test_ac1_parse_gmd_refuses…[list-title-*,plain-list-title-*]`, `test_ac2_…[*-list-title]`, `test_ac4_*[list-title]` |
| 3 | check only after the `gmd`-key test | `test_ac1_parse_gmd_refuses…[plain-list-id-*,plain-list-title-*]` (strict expects the raise; lenient too), `test_ac9_…[plain-*]`, `test_ac10_…[plain-list-id]` |
| 4 | `_ingest_markdown_gmd` stops recording skips | `test_ac3_the_ingest_op_result_names_the_skipped_file[*]`, `test_ac3_rmx_ingest_names_the_skipped_file_and_exits_1[*]` (both routes), `test_ac3_the_agent_routes_job_record…` |
| 5 | the op drops `gmd_files_skipped` | `test_ac3_the_ingest_op_result_names_the_skipped_file[*]`, `test_ac3_rmx_ingest…[daemon-*]`; `[in_process-*]` stays green |
| 6 | `_sync_paths` stops filling `gmd_refused` | `test_ac4_flush_queue…[*]`, `test_ac4_rmx_sync…[*]`, `test_ac4_a_daemon…[*]`, `test_ac5_…` |
| 7 | the accessor returns `memory_ownership_errors` only | `test_ac4_flush_queue…` (`raise_if_refused` does not raise; the queue lacks a.md), `test_ac4_rmx_sync…` (exit 0), `test_ac4_a_daemon…` (no record, no requeue) |
| 8 | the fixture stops patching | **run at RED:** the four re-pointed tests fail (`311-red-m8.log`: `test_s2_the_ingest_op_result_counts_a_failed_gmd_pass[metadata]`, `[none]`, `test_s2_rmx_ingest_fails_loudly_naming_the_gmd_pass[daemon]`, `[in_process]`, `test_m2_a_failed_gmd_pass_is_reported_at_the_top_of_the_job_record`) |
| 9 | refuse an empty `id:` | **run at RED:** `test_ac1_every_other_shape_parses_as_at_base[empty-id-*,empty-list-id-*]` fail (`311-red-m9.log`); `test_ac9_…[empty-id,empty-list-id]` kills it when the raise is a `GmdFrontmatterError` |
| 10 | the lint checks `id` only | `test_ac7_…[list-title-*]`, `test_ac9_…[list-title-*,plain-list-title]`, `test_ac10_both_sides…[gmd-list-title]` |
| 11 | the lint still adds the refused doc to its id table | `test_ac7_…[list-id-*,list-name-no-id]` (the traceback returns) |
| 12 | the lint errors on an empty `title:` | `test_ac7_…[empty-title]`, `test_ac9_…[empty-title]` |
| 13 | `scan()` compares only lint-GMD files | `test_ac10_a_lint_without_the_check…[plain-list-id]` |
| 14 | `scan()` reports nothing when one side refuses | `test_ac10_a_lint_without_the_check…[*]` |
| 15 | refusal asked after the guard's purge | `test_ac4_flush_queue…`, `test_ac4_rmx_sync…`, `test_ac4_a_daemon…`: the planted relpath row `docs/a.md` gets a new id or is gone ([[#trap-relpath]]) |
| 16 | a refused path stays in `touched_existing` | `test_ac4_flush_queue…` and `test_ac4_rmx_sync…` (`the refused file's mtime was stamped`, then no refusal on the second flush/run) |
| 17 | `flush_queue` does not requeue a GMD-refused path | `test_ac4_flush_queue…` (`the queue must hold exactly the refused file`), `test_ac4_a_daemon…` (`not back on the queue`) |
| 18 | step 2 dropped | `test_ac5_a_file_the_gmd_pass_itself_skips…` (stamped at flush 1; no refusal at flush 2) |
| own-1 | the refusal message omits the value | `test_ac1_parse_gmd_refuses…[*]` (asserts `` `id` `` / `` `title` `` and `['a', 'b']`) |
| own-2 | the parity finding names the wrong side ("lint only") | `test_ac10_a_lint_without_the_check…[*]` (`ingester only`) |
| own-3 | the ingest sentence miscounts the rest | `test_ac3_rmx_ingest…[*]` (`the other 3 were GMD-parsed`) |

No row is "none". {#mutations-table}

## Traps (contracts the tests fix that the spec leaves open) {#traps}

- **The relpath row is planted.** {#trap-relpath} Since bug-334 (I1.d) a GMD file has no
  relpath-named twin, so AC-4's "its relpath row exists and the guard would fire" is not true of
  a fresh store. `_sync_project` plants `doc docs/a.md` with no `gmd_version`, as a store synced
  before bug-334 holds it, so mutation 15 can be seen. GREEN must keep that row, with its id,
  when the file is refused.
- **The sync refusal's text.** `frontmatter_refusal`'s wording is unspecified, so AC-4 asserts
  only the path in `gmd_refused`. The CLI line must contain the absolute path and `refused`
  (the `refusal_summary` form). The watch and async-flush log lines must name the absolute
  path. The batch-skip text of AC-5's second leg must carry the parser's own error.
- **Non-UTF-8.** `parse_gmd` keeps raising `UnicodeDecodeError` (pinned as base by AC-1), never
  `GmdFrontmatterError`. On the ingest route the skip text starts with `UnicodeDecodeError`. On
  the sync route the pre-check refuses the file before the purge.
- **The sentence.** AC-3 pins `GMD pass skipped 1 markdown file`, the path, the error class and
  `the other 3 were GMD-parsed`. There is exactly one `Error:` line, and the text `registered as
  plain docs` is absent. The job record is checked on its top-level `error` only; its `status`
  is not pinned.
- **AC-10 (ii)'s double** filters `parse_doc`'s `bad-frontmatter-type` issues (a text override
  through `gmd_gate_tree.build`). GREEN's `scan()` must read the lint's refusal from
  `lint.parse_doc`'s issues. A separate lint helper would bypass the double, and (ii) would
  then see both sides refuse. AC-10's files sit under the gate tree's `docs/`, so
  `_project_root` resolves to the tree.
- **`name:`.** A list `name:` with no `id:` must give an error message that names `name`.
- **The upstream check** reads `$GMD_UPSTREAM`, else `~/claude_tools/gmd`, as 31.4's AC-6 test
  does. The lane found the file: the test failed on the missing cases, not on a missing file.
- **Registry rows for the lead to number** (`workflow/test_mock_registry.md`; RED did not edit
  it):
  - R4's `tests/fixtures/rmx_gmd_pass_raises.py`;
  - AC-5's in-process `monkeypatch` of `refmatrix.ingest_gmd.parse_gmd` for one path;
  - AC-10 (ii)'s lint without the check.
- **Not tested by RED.** AC-8 / R0 (the census and the probes are a measurement for the
  summary), and AC-6's "old `BAD_MD` versions fail at GREEN" record (GREEN's summary).

{#traps-body}
