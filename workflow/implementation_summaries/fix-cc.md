---
gmd: "0.1"
id: fix-cc
title: "fix-cc summary: the commit-check bug group (bug-640, 630, 636, 637, 641, 639, 638, 631 F2/F6)"
tags: [implementation-summary, bug-fix-group, rules-check, dispatcher]
metadata:
  node_type: implementation-summary
  kind: "bug fix"
  status: complete
  created: 2026-12-07
---

# fix-cc summary {#root}

rel: implements -> [[agent-brief-fix-cc]]
rel: derives-from -> [[commit-check-review-2026-12-07]]
rel: depends-on -> [[bug_registry]]

- **kind:** bug fix (a bug-fix group with no major finding: one agent, no red run, L415).
- **Branch:** `fix-cc`, base master `9fd47627`, master `60b9260b` merged in (`74650a8c`: the
  units compile again); the fix and its tests are `215cd81f`, the rename and the registry cells
  `7cc3ebfe`, the trimmed unit text and the regenerated files `2063efef`. {#lead}

## Orient {#orient}

- **Memory recall** ("rules check commit-check dispatcher budget could not run", rmx-master):
  `feedback_clean_corpus_hides_a_dead_gate` (a changed gate is shown failing on a planted bad
  doc: done for F2 below) and `feedback_measure_slow_before_mechanism` (timings below are
  measured, not declared); the rest were process rules.
- **Context:** `run_checks`, `decide`, `_post_checks`, `hook_context` / `head_context`,
  `rules_check`, `_lane_for`, read in the clone.
- **Registry**, by mechanism and family (`silent-failure`, `generated-config`, rules check):
  bug-574 and bug-576 (the survivor rule this group narrows; bug-576's plural `survive` is still
  open and not in this group), bug-596 (a ch-bsd report's survivor line, open, its own rule),
  bug-445 (a timed-out check kills only `sh`), bug-495 (the gate run twice). No earlier row had
  this group's mechanisms. {#orient-list}

## Per row: the fix and its test {#rows}

| row | fix | test (through the entry point) |
|---|---|---|
| bug-640 | `not judged` (cause `budget`) for a check the budget stopped or never started; no check starts once the budget is gone; the window, the time used before the checks and each check's own seconds named; the header counts only `fail` as a break; next step `rmx rules check --on auto --head` (new `--head`, verb arg `head`); the once marker only when every check finished; ledger cause `<class> <s>s` or `budget not-started`; a cut check's output marked partial | `tests/test_instruction_dispatch.py::test_post_leg_budget_reports_what_did_not_run[cut-mid-run]`, `[spent-before-start]` (budget knob 0.05 s, gone while the CLI starts) |
| bug-630 | `fixed-is-reachable`: a row is newly fixed only when it differs from that row in every parent (`_Env.parents`, `_Env.olds`) | `tests/test_instruction_checks.py::test_merge_being_made[master-into-branch-fixed-by-master]`, `[fixed-in-merge-commit-off-history]`; `tests/test_instruction_dispatch.py::test_post_leg_fixed_on_task_branch[master-merged-into-branch]` |
| bug-636 | `checks.check_context`: one builder for `rules_check` and the leg; `demote_off_trunk` for a merge read from the repository on a branch other than master | `test_merge_being_made[master-into-branch]`, `[branch-into-master]` (trigger one, the generated commit-msg hook) |
| bug-637 | one read per path (`source_texts(*also)`); `recorded_survivors`: a mutation table's row or a mutant named by its id; seen-failing 1.4.0 with its VERSIONS row | `test_builtin[seen-failing/mutant-survived-in-summary-file]` (reported once), `[seen-failing/mutant-prose-names-no-mutant]`, `[seen-failing/mutation-table-row-without-an-id]` |
| bug-641 | the leg loads each repository's own table (`checks.load_checks(repo)`); none: not judged | `test_post_leg_judges_a_repo_by_its_own_table[own-table]`, `[no-table]` |
| bug-639 | `fire` reads `hook_temp_roots()` once, passed to every `decide` | `test_fire_reads_the_temp_roots_once[PreToolUse]`, `[PostToolUse]` (a pass-through counter, registered in the mock registry) |
| bug-638 | in the verb host the leg runs in a child process (`_judge_in_child`, `leg_child_main`); `Verb.lane`, and `rmx_rules_fire` declares `lane="read"` | `test_rules_fire_on_the_mod_path_judges_in_a_child_off_the_write_lane` (a real daemon child, its write lane held by four parked writes) |
| bug-631 | F6: each check's own seconds (a poll loop, not a wait in start order), in the report, `as_dict` and the `check_run` row; F2: `lint-gmd.sh` runs its three steps side by side, output in step order, exit the worst | `tests/test_instruction_checks.py::test_rules_check_seconds_and_head` (F6); F2 by the gate's own run and a planted bad doc (below) |

{#rows-table}

F1 (the upstream `lint.py` parse cache) is not in this group: it waits for 35.0 (L560). {#f1}

## Census of sites {#census}

- **Context builders:** `hook_context` (was `rules_check`'s) and `head_context` (was the leg's)
  are now reached only through `check_context`; perf-cc's harness calls `head_context` directly
  (a measurement script, not a production path). {#census-context}
- **Check tables:** `checks.load_checks` (the `rules_check` verb and, now, the leg) is the one
  loader of a repository's checks; `_read_table` stays the dispatcher's decision table (the
  units `decide` reads), which is the right table for the decision. {#census-tables}
- **Parents:** `_Env.old` (first parent) stays for `pop-in-commit`: its "the merge commit
  changes the POP" is a change against the trunk side by design (the lead stages the POP row in
  the merge commit). Only `fixed-is-reachable` judged a change as the merge's own. {#census-old}
- **`hook_temp_roots`:** `decide`'s default (None: read it), the fixture runner (`()`), and
  `fire` (once, passed down). No other caller. {#census-roots}
- **Runner and report:** `run_checks` has two callers (the verb, the leg); `next_step` is called
  only by `run_checks`; `format_report` by the CLI and the leg; the CLI rebuilds the report with
  each failure's `cause` and `seconds`. {#census-report}
- **Lanes:** `Handler._lane_for` is the one store-host lane choice; the hub's own `_lane_for`
  has no read/write split and is unchanged. {#census-lanes}

## Timings, before and after {#timings}

perf-cc's harness (`workflow/measurements/commit-check-review-2026-12-07/harness.py`, 3 reps,
median) on throwaway clones of this clone, judging their HEAD (both touch in-scope `.md` files),
the clone's `src` first, `RMX_HOME` a scratch dir:

| | before (`9fd47627`) | after (`215cd81f`) |
|---|---|---|
| gmd-lint alone | 2.674 s | 1.818 s |
| `run_checks` side by side | 2.817 / 2.821 / 2.831 s | 1.817 / 1.821 / 1.827 s |
| seconds reported for `impressions-cap` | 2.83 s (gmd-lint's end) | 0.014 s (its own) |
| `head_context` | 0.040 s | 0.039 s |

{#timings-table}

perf-cc's `budget.py` (K=4 CPU-bound threads beside `instructions.fire`, one run; its
`run_checks` wrapper widened in a scratch copy to pass the new `window_s`): before, 24.4-28.1 s
used before the checks and gmd-lint `could not run`, "stopped by the dispatcher's time budget
after 0.9s"; after, 8.7-8.8 s before the checks (the rest is the in-process import of
`refmatrix.hooks` and git calls under the GIL; on the mod path the child process takes the
checks off it), and the cut reads "not judged ... (the dispatcher's 9s window: 8.7s were used
before the checks started, 0.3s were left for them)", the rest "not started". {#timings-load}

The gate alone (`RMX_DEV_PYTHON=… ./scripts/lint-gmd.sh` in this clone): 1.78 s wall, exit 0;
with a planted doc holding a dangling link it exits 1, "lint-gmd: lint exit 1, anchor parity
exit 0, ledger anchors exit 0". {#timings-gate}

## Tests {#tests}

One mini-lane run at `2063efef` (slot rmxtest1), the brief's two files plus the verb-schema contract files the change touches (`tests/test_verb_parity.py`, `tests/test_modgen.py`): **436 passed, 1 xfailed** (the existing strict xfail bug-399), log `workflow/review-output/fix-cc-r1.log`. The 16 new or extended cases are collected (`workflow/review-output/fix-cc-collect.log`, 195 in the two files). {#tests-tally}

bug-630 seen live on this branch: merging master `60b9260b` into `fix-cc` (`74650a8c`), the deployed leg reported "fixed-is-reachable: bug-646 newly read fixed in a commit that is not on master", master's own row; the fix reads every parent. {#tests-live}

### A1: the re-merge of master `ebc60d5d` (fix-cc-m, kind: change) {#a1-remerge}

Merge commit `9f4fa0e4` (`scripts/merge-master.sh`, then `--continue` after the two source
conflicts); no fix changed. `.claude/rmx-instructions.json` and `.prefilter` were regenerated by
the script's compile of the merged layers (42 units) and its proof read them equal to a fresh
compile. `tests/test_instruction_checks.py`: master's bug-654 side kept (the version read from
`iu.released_version`, so fix-cc's `_CHECK_VERSION = {"seen-failing": "1.4.0"}` table, which no
test read any longer, went; the 1.4.0 row it named is in `VERSIONS.json`). `workflow/bug_registry.md`:
master's tidy had folded the new-rows table into the index and `#details`, so fix-cc's Fix and
Guard cells for bug-630, 631, 636-641 (the only cells it changed) were written into those
sections and index rows with the tidy script's own renderers; bug-630 keeps master's "seen
again ... `1bce5669`" note after fix-cc's Fix text, and its Seen 3; `bug-registry-tidy.py
--dry-run` reads 642 ids, as before. `scripts/check-generated.sh`: modgen clean; its
`install-hooks --check` leg resolves the global store's project in a clone with no `.refmatrix/`,
so it was run against the clone under a throwaway HOME: artifacts clean, settings drift by path
prefix only (the check says so). Nothing to regenerate. `templates/VERSIONS.json`: the newest row
is unique in all 75 files; the merge adds only fix-cc's seen-failing 1.4.0 row (seven files carry
a duplicate older 1.0.0 row on both sides, not the newest).

One mini-lane run at `9f4fa0e4` (slot rmxtest1), the brief's two files: **223 passed, 1 xfailed**,
log `workflow/review-output/fix-cc-m-9f4fa0e4.log`. {#a1-tally}

## Questions to the lead, and departures {#questions}

L562 (operating-rules `#asking`) reached this run after the build; these decisions were picked
without asking and are now sent as questions (the answers land in the brief's `#amendments`):

- **Q1 (gap):** bug-638's "declare its lane by what it writes". Picked: a new optional
  `Verb.lane` (`rmx_rules_fire` `lane="read"`), `writes` kept True. {#q1}
- **Q2 (gap):** bug-637's "recorded mutant line". Picked: a mutation table's row, or a line
  naming a mutant by its id. {#q2}
- **Q3 (scope):** the lane run added `tests/test_verb_parity.py` and `tests/test_modgen.py` to the
  brief's two files, because the verb schema changed. {#q3}

Departures from the preloaded skills (read on the lead's bug-642 note, after the report): no
45-minute status line was sent (one blocked message and the report); everything else matches
(efficient path, one lane run at a committed sha, no mutation run on the efficient path, so no
mutation table). After the lane run, master `bf8a5f75` was merged (`39922879`: no `src/` code,
the brief skill's text) and the compiled table regenerated; the tests were not re-run, as no
code they reach changed. {#departures}

## Self-audit {#self-audit}

```
SA-1 real:     rmx rules check --on auto --head (dev src, throwaway clone of 215cd81f) ->
               "rmx rules check: 7 check(s) for commit passed"; budget.py K=4 through
               instructions.fire -> "gmd-lint: not judged, stopped by the dispatcher's budget
               after 0.5s of its own run (the dispatcher's 9s window: 8.7s were used before the
               checks started, 0.3s were left for them)"
SA-10 power:   N/A: a bug-fix group has no red run (L413-L415); each row's registry symptom is
               its evidence, and each test above names the 9fd47627 behaviour it fails on
SA-8 handoff:  bug-631 F1 -> 35.0 (L560); bug-576 (plural `survive`) and bug-596 stay open rows;
               ADR 0008 #lanes-five does not yet name `Verb.lane` -> the lead (report item 5)
```

{#self-audit-block}
