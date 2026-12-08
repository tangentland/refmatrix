---
gmd: "0.1"
id: task-cf1-red-notes
title: "Task CF1 RED notes: R1-R6 per test, the E line each fails on at base, the spec issues"
tags: [task, class-fix, cf1, red, hooks, silent-failure, memory-index]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-02
---

# Task CF1 RED notes {#root}

rel: implements -> [[agent-brief-red-cf1]]
rel: evidence-for -> [[task-cf1-hook-report-surface#red]]
rel: related-to -> [[finished-bugs#bug-497]]
rel: related-to -> [[finished-bugs#bug-528]]

Branch `red-cf1`, base `9069ec18` (master with the approved spec). Tests: new `tests/test_hook_reports.py`
(R1-R3), `tests/test_hook_wiring.py` (R4 as the `every-kind` case, R5), `tests/test_memory_index.py` (R6).
No `src/` code. Test head `bf57345d` (R5 amended by L460; R2's fixture and three index tests changed by L462). {#summary}

## Orient {#orient}

- Memory recall (hook failures, stderr, SessionStart reports): `impression_bsd_scan_hook_stderr_is_not_a_surface`
  (run the GENERATED command in the triggering state, then look for the report off stderr) and
  `feedback_hook_text_is_paid_in_tokens` (a duplicated warning is a defect).
- Context: `_said_rows` and `failure_report` (`instructions.py`), `_map_findings`, `check_classes`
  (`memory_index.py`), read in the clone; the store lookup of `_said_rows` answered with stale edges (bug-526),
  so callers came from `rg -n`.
- Registry: bug-497 and bug-528 are the two rows CF1 folds; the `silent-failure` family has 45 rows, among
  them bug-256 and bug-268, the sightings the spec cites. No other row shares the mechanism.

## Runs {#runs}

| log | sha | what | tally |
|---|---|---|---|
| `red-cf1-run1` | `92b5e5f9` | all six rows (R1-R6) on the mini | 12 failed, 5 passed (R2's two cases and the three old `said-once` cases) |
| `red-cf1-run2` | `9870a943` | `tests/test_hook_reports.py` after R1 gained its control run | 7 failed, 2 passed (R2) |
| `red-cf1-run3` | `90f64188` | R5 alone, amended by L460 | 1 failed: `E       ModuleNotFoundError: No module named 'refmatrix.hook_reports'` |
| `red-cf1-run4-base` | `bf57345d` | R2 on the L462 quiet store, at base | 2 passed |
| `red-cf1-run5-green` | `9b62083a` (probe: green-cf1 `db239847` plus this branch's four test files) | R2, the three memory-index tests of L462 | 7 passed |

R2's passes are the point of a guard: a healthy call records nothing, and the case asserts the call
delivered, so the silence is not an empty call's. {#runs-table}

## The tests {#tests}

| R | node id | E line at base (`red-cf1-run1` / `-run2`) |
|---|---|---|
| R1 | `tests/test_hook_reports.py::test_a_prompt_hook_report_reaches_session_start[scan: corrupt focus graph]` | `AssertionError: scan: corrupt focus graph: want ONE `report` row in hook_failures.jsonl, got 0; the file: []` |
| R1 | `…[scan: unreadable store switch marker]` | same, `got 0` |
| R1 | `…[scan: unwritable injection-capture]` | same, `got 0` |
| R1 | `…[scan: non-integer RMX_HOOK_BUDGET_BYTES]` | same, `got 0` (the row must carry `exit` 1 behind `\|\| true`) |
| R1 | `…[recall: daemon down, recall skipped]` | same, `got 0` |
| R2 | `tests/test_hook_reports.py::test_a_healthy_prompt_records_no_report[scan]` and `[recall]` | green at base (guard) |
| R3 | `tests/test_hook_reports.py::test_a_repeated_report_is_one_row_per_hour[default-hourly]` | `want 1 `report` row(s) … got 0` |
| R3 | `…[knob-0]` | `want 3 `report` row(s) … got 0` |
| R4 | `tests/test_hook_wiring.py::test_a_failure_row_is_said_once_across_releases[every-kind]` | `AssertionError: every-kind: rows said again, or a cut file not read: …` (said `{agents: 1, dispatcher: 1, handoff: 3}`, wanted `{}`) |
| R5 | `tests/test_hook_wiring.py::test_every_prompt_hook_command_keeps_its_stderr` | `ModuleNotFoundError: No module named 'refmatrix.hook_reports'` (`red-cf1-run3`, after L460: the walk covers every command, masked or not; REPORTED holds `handoff remind`; planted `rmx planted 2>/dev/null \|\| true` and `rmx unmasked`) |
| R6 | `tests/test_memory_index.py::test_every_class_map_finding_is_on_the_note_line[stale-lesson / save-state flat]` | `AssertionError: stale-lesson / save-state flat: `--check` does not fail on a lesson that names no memory: rc=0 'MEMORY.md: in sync\n…name no memory file: impression_bsd_gone_one'` |
| R6 | `…[stale-lesson / bridge marked]` | same, rc=0 |
| R6 | `…[missing-map / bridge marked]` | `AssertionError: missing-map / bridge marked: want ONE note line naming reference_feedback_classes.md` (the index has the two feedback lines and no note) |

{#tests-table}

Each R1 case also runs a control: the same state with the scan command's redirect off prints the line
(`fixture <case>: the state does not print its line` otherwise); the recall command keeps its stderr as
generated. The control passed for all five states at base, so each failure above is the missing row and no
other cause. The R1 recall state is the daemon-down degrade (`memory_cmds._degrade_or_raise`,
`# rmx: warning: recall skipped: …`, exit 0), not the spec's `:1033` example. {#r1-states}

## Spec issues {#spec-issues}

- D6 against `rmx handoff remind`: ruled by L460. D6 stands as written; `handoff remind` is in REPORTED, and R5 was amended to it (`#runs`).
- (bug-532) `rmx save-state` prints the stale-lesson line twice on stderr at base (two renders), a duplicated line
  that `feedback_hook_text_is_paid_in_tokens` calls a defect. R6 counts the one stderr line on the `--check`
  run, where base prints one; the spec's "one stale-lesson stderr line" is true of the render, not of
  save-state.
- (bug-533) `rmx memory index --check` prints `MEMORY.md: in sync` and then the findings, exit 1. The spec's E for
  the stale lesson ("exit 0, `in sync`") is right at base, but `in sync` stays in the output after the fix;
  R6 asserts exit 1 and the finding, not the absence of `in sync`.
- D2 cuts a row's `stderr` at `CAUSE_MAX_CHARS` = 200, and the capture line's query id comes after a long
  store path, so in a sandbox the id is cut off the row. R3 therefore counts rows and does not compare
  their text; the dedupe keys on the normalised full line only if GREEN keys before the cut.
- The report line's count wording is `report(s)` in D3; R1 and R4 accept `report` and `reports` with or
  without `(s)`.
- R2's recall case needs an embedded, daemon-served store (`build_b325_store(embed=True)`): a recall on a
  store with no daemon always warns, so there is no cheaper healthy store. R6's bridge cases need the same
  daemon, with the model warmup off.

## L462 amendment {#l462}

R2's store was not quiet: the bug-325 cycle pair made the scan report `supersedes cycle`, and the recall with
no global daemon said `global rows omitted`. `build_b325_store` gained `without=` (default none, other
callers unchanged); R2's store drops `b325_cycle_a` and `b325_cycle_b` and serves the global store with a
second sandbox daemon. Three existing tests (`test_save_state_writes_the_index_from_the_daemons_graph`,
`test_save_state_is_bounded_when_the_daemon_cannot_answer`, `test_the_daemon_down_bridge_renders_from_its_own_stores_graph`)
now read `_other_notes`: any `- index note:` line but D5's `missing (N feedback memories)` still fails them.
