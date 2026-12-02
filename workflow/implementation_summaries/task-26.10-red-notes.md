---
gmd: "0.1"
id: task-26.10-red-notes
title: "Task 26.10 RED notes: R1-R10 per test, the E line each fails on at base, the spec issues"
tags: [task, plan-26, red, memory-index, feedback, class-map]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-02
---

# Task 26.10 RED notes {#root}

rel: implements -> [[agent-brief-red-2610]]
rel: evidence-for -> [[task-26.10-feedback-class-map#red]]
rel: related-to -> [[task-26.7-memory-index-by-subject]]

Branch `red-2610`, base `2afb9323` (arch-1f's spec `b37755ee` merged with master `ac5c4b26`, so L440 is
in). Tests: `tests/test_memory_index.py` (R1-R3, R5-R10; the `_save_state` helper gained an `env`
keyword, its callers unchanged) and `tests/test_memory_index_char_budget.py` (R4). No `src/` code, no new
file. Head `cb2184a9`. {#summary}

## Orient {#orient}

- Memory recall on the memory index and class maps: nothing.
- Context: `memory_index.py` (`_read_class_map`, `_class_map`, `_class_line`, `_class_lines`,
  `_render_entries`, `_tiered_body`, `named_ids`, `check_reach`, `graph_from_store`, `write`, `check`, `run`,
  `main`), `supersede.py` (`memory_edges`, `SupersedeView`: `succ` for `supersedes`, `amenders` for `amends`;
  a SECTION target maps to nothing), `handoff.py` (`_ss_update_index`: the flat path writes through
  `_mi.write` with the default `out` = stderr; the organised path prints the write's report to stderr),
  `ingest_gmd.py` (`regenerate_memory_index`: the report goes into the job result), `hooks.py` (the generated
  SessionStart bridge command).
- Registry: bug-398 (the class: feedback never folds), bug-325 (the one edge mapping), bug-421 (the
  daemon-down bridge renders from its own graph). No earlier row shares the 26.10 mechanism; 267-S1 is the
  finding R2 pins.

## Runs {#runs}

| log | sha | what | tally |
|---|---|---|---|
| `workflow/review-output/red-2610-r1.log` | `9ac98319` | every new case but R6 and R8 (21 cases; R9's two bridge cases ran a real daemon) | 19 failed, 2 passed |
| `workflow/review-output/red-2610-r2.log` | `9ac98319` | R6 (2) and R8 on `syn_fresh` | 3 failed |
| `workflow/review-output/red-2610-r3.log` | `cb2184a9` | both files whole, to show the existing tests stay green | 23 failed, 98 passed |
| `workflow/review-output/red-2610-base-supersedes.log` | `2afb9323` | the one non-26.10 failure of r3 at the base | 1 failed (same E line) |

Of r3's 23 failures, 22 are the 26.10 tests below (the two that pass at base are the R5 guard cases); the 23rd,
`tests/test_memory_index.py::test_no_second_supersedes_mapper_in_src`, fails at the base the same way
(`AssertionError: {'practices.py': 3}`): `src/refmatrix/practices.py` names `"supersedes"` and the guard's
`SUPERSEDES_ALLOWED` does not list it. It is master's, not this branch's (item 9 of [[#spec-issues]]). {#runs-body}

## The tests {#tests}

Every id is `tests/test_memory_index.py::` unless it starts `tests/test_memory_index_char_budget.py::`.
Each E line is the first failing assertion at `9ac98319` / `cb2184a9` (the file the log is in is named per row).
{#tests-body}

| R | node id | E line at base | log |
|---|---|---|---|
| R1 | `test_a_flat_dir_with_a_feedback_map_renders_one_line_per_class` | `AssertionError: no `- [feedback: ` class line:` (the five classified rules keep their own lines) | r1 |
| R2 | `test_in_a_marked_dir_no_feedback_memory_folds_by_age[2400]` | `AssertionError: the newest feedback memory was folded by age (267-S1); no class lines:` | r1 |
| R2 | `test_in_a_marked_dir_no_feedback_memory_folds_by_age[750]` | same line; the index holds `8 feedback memories folded` and five own lines, the newest rules gone | r1 |
| R3 | `test_class_lines_give_impressions_first_then_feedback[flat]` | `AssertionError: no `- [feedback: ` class lines:` ... `assert (0 == 6)` | r1 |
| R3 | `test_class_lines_give_impressions_first_then_feedback[marked]` | same | r1 |
| R4 | `tests/test_memory_index_char_budget.py::test_the_feedback_section_is_bounded_by_its_classes` | `AssertionError: 125 feedback lines over the bound of 10 class lines` | r1 |
| R5 | `test_the_check_fails_on_a_feedback_memory_not_classed_once[no-class]` | `AssertionError: exit 0, wanted a finding naming ['zz_loose']:` / `MEMORY.md: in sync` | r1 |
| R5 | `...[two-classes]` | `exit 0, wanted a finding naming ['a_rule']` / `in sync` | r1 |
| R5 | `...[stale-lesson]` | `exit 0, wanted a finding naming ['zz_gone']` / `in sync` | r1 |
| R5 | `...[non-feedback-lesson]` | `exit 0, wanted a finding naming ['zz_notes']` / `in sync` | r1 |
| R5 | `...[unreadable-map]` | `exit 0, wanted a finding naming ['reference_feedback_classes.md', 'no class sections']` / `in sync` | r1 |
| R5 | `...[marked-dir-without-a-map]` | `exit 0, wanted a finding naming ['reference_feedback_classes.md']` / `in sync` | r1 |
| R5 guard | `test_the_check_passes_where_every_feedback_memory_is_classed_or_no_map_is_needed[complete-map]` and `[flat-dir-without-a-map]` | none: green at base by design (spec R5) | r1 |
| R6 | `test_the_check_fails_a_successor_ranked_below_its_target[amends]` | `AssertionError: (0, 'MEMORY.md: in sync\n')` / `assert (0 == 1)` (the bad-order leg's exit) | r2 |
| R6 | `test_the_check_fails_a_successor_ranked_below_its_target[supersedes]` | same | r2 |
| R6 (Q195) | `test_the_check_fails_a_successor_ranked_below_its_target[cross-class]` | `assert None == {'feedback_am_old': ['feedback_am_new'], ...}` (the snapshot has no `successors`); see below | r4 |
| R7 | `test_unclassified_feedback_is_named_on_one_note_line[flat]` | `AssertionError: no index note line naming the map:` / `assert 0 == 1` | r1 |
| R7 | `test_unclassified_feedback_is_named_on_one_note_line[marked]` | same (the only note line is the existing `no score snapshot yet` one) | r1 |
| R8 | `test_the_sessionstart_bridge_renders_class_lines_and_drops_a_superseded_lesson` | `AssertionError: no `- [feedback: ` class line:` | r2 |
| R9 | `test_an_unreadable_class_map_falls_back_and_says_so_in_the_index[save-state-flat-feedback]` | `AssertionError: no index note line naming reference_feedback_classes.md:` / `assert (0 == 1)` | r1 |
| R9 | `...[save-state-flat-impression]` | `no index note line naming reference_impression_classes.md` / `assert (0 == 1)` | r1 |
| R9 | `...[bridge-marked-feedback]` | `no index note line naming reference_feedback_classes.md` | r1 |
| R9 | `...[bridge-marked-impression]` | `no index note line naming reference_impression_classes.md` | r1 |
| R10 | `test_one_class_map_reader_serves_every_kind` | `AttributeError: module 'refmatrix.memory_index' has no attribute 'CLASS_MAPS'. Did you mean: 'CLASS_MAP_REL'?` | r1 |

{#tests-table}

The `cross-class` variant (added at the lead's request, L440 / Q195; `70e96f0f`, log `red-2610-r4`: 3 failed,
the three R6 variants) puts the `amends` pair's target at the end of `Rules A` and its successor at the head
of `Pairs`, then the other way round, each after `rmx save-state` on the daemon's graph; `--check` must exit 0
with the ranking leg run (no `ranking: not checked`). Its exit-0 assertion is green at base. It is not a pure
guard: it also asserts the snapshot's `successors` census, which fails at base, because a cross-class pass
proves nothing unless the graph path ran. Mutant it kills: a rank rule applied across classes. I did not
merge `26452aee` (arch-1f); the notes' spec issues are against `2afb9323`'s wording. {#cross-class}

## Maintenance edits to three layout tests {#maintenance}

Not REDs: all three pass at base before and after. Each ran `--check` on an organised dir with feedback
memories and no feedback map, which Q190 / D4 now fails. Commit `3623a1f7`, log `red-2610-r5` (the layout file
and both memory-index files at that sha: 24 failed, 195 passed; the 24 are the 22 26.10 tests, the three R6
variants counted, plus `test_no_second_supersedes_mapper_in_src` (bug-493), and every layout test passes).
`write_feedback_map` moved to a new support module, `tests/memory_index_support.py` (there was none for these
files; `task21_1_support.py` and `task3_7_helpers.py` belong to other features), and the three memory-index
test files import it from there.

- `test_ac5_re_rendering_a_carried_block_carries_it_once` follows the ruling: the fixture gets a map with
  `feedback_f1`, `f2`, `f3` in one class, the exit-0 `--check` kept.
- `test_b1_long_title_organised_render_is_stable_over_three_renders` and
  `test_fu_hooks_a_long_curated_hook_keeps_its_full_text_over_three_renders[organised]` do NOT take a map, a
  departure from the ruling: both read the cut line of a feedback memory (`assert_every_entry_keeps_its_link`,
  `_line_for`), and under D3 a classified memory has no line, so a map would turn their exit-0 check green and
  their line assertions red once GREEN lands. Their long-title and long-hook memories are `reference` memories
  instead (`build_long_title_dir`, shared with the two other b1 tests, and the fu-hooks fixture, both layouts),
  so no feedback memory is in the dir, `--check` keeps its exit-0 `in sync` assertion, and the line cut stays
  what they test. If the lead wants the map there, the line assertions must go instead.

## What each test reads {#reads}

- **Entry points.** R1, R2, R7, R9 (flat): `rmx save-state --no-sync` in a subprocess, the budget through
  `RMX_MEMORY_INDEX_CHARS` where R2 needs one. R3: `memory_index.render` (the spec's entry). R4: `python -m
  refmatrix.memory_index`. R5 and R6's flat leg: `rmx memory index <memdir> --check` through the CLI. R6: `rmx
  save-state` then the real CLI over a daemon on `syn_fresh`. R8 and R9 (bridge): the command `hooks.py`
  generates for SessionStart, run through `task21_1_support.run_hook`, waited on through `ingest_gmd_status`.
  R10: `src/` read as `ast`.
- **Faked.** Nothing; no monkeypatch anywhere. Every memory dir is under `tmp_path` (R3, R5, R6 flat leg) or the
  sandbox (`syn_fresh`); no live store or memory dir is opened. No row for `workflow/test_mock_registry.md`.
- **Pinned beyond the spec's table** (each is a spec reading, listed so the lead can overrule it):
  the class line is `- [feedback: <title>](reference/reference_feedback_classes.md#<slug>) — <hook> (<id>); ...`
  with the ids as the short form; a hook's `;` reads as `,`; a lesson with no curated hook shows its first
  prose; a finding line names a memory by its id or its id without `feedback_` (R5, R6); `--check` prints
  its findings and `ranking: not checked` on stdout; the snapshot key is `successors` with value
  `{target: [sources]}` (R6's census: `feedback_old -> [feedback_new]`, `feedback_old2 -> [feedback_new2]`,
  `feedback_am_old -> [feedback_am_new]`, the SECTION-target pair mapped to nothing).
- **Budgets (R2).** 2400 holds every classified lesson; 750 forces the class lines to give. Calibrated with
  the same dir rendered by HEAD's impression class lines (12 lessons: all shown at 1600 and up, 6 at 750, so
  750 sits between the all-shown and the all-dropped budgets).
- **R10's planted must-fail** is a second module with its own `_read_class_map`, a `reference_planted_classes.md`
  literal and a class-line regex; the test asserts each rule names it, then that the real `src/` has none.

## Spec issues {#spec-issues}

1. `CLASS_MAP_REL` must survive D2: the existing tests read `mi.CLASS_MAP_REL` (`tests/test_memory_index.py`
   class-map block, `tests/test_memory_index_char_budget.py`). R10 allows one path literal per map, so GREEN
   derives `CLASS_MAP_REL` from `CLASS_MAPS["impression"]` instead of keeping both literals. The spec does not say.
2. D4's note must come out of `render`, not only `write`: `check()` compares the file with `render()`, and R5 and
   R6 assert that a finding exits 1 with no `STALE` line. A note added only in `write` makes every mapped dir with
   findings read `STALE`. The spec's "every write adds" leaves it open.
3. D5 and the existing `test_an_unparseable_class_map_renders_todays_line_and_says_why_once` both bind the
   impressions map: that test asserts exactly one stderr line (map and reason) from `render`. The note line is
   additional to it, never instead (D5 says "never stderr-only"); the spec could say the stderr line stays.
4. D3 "in the feedback section's place": R1 pins that the class lines sit before the project lines in a flat dir,
   not their order against an unclassified line. The spec leaves that order unsaid.
5. D4 names no text for a finding. R5 and R6 accept an id or its short form, the map's file name and the reason
   text `no class sections` (the text `ClassMapError` gives today); a pair finding must name both ids and no other
   pair's.
6. R3's "while an impression lesson can still drop": read as every impression class line showing no lesson before
   any feedback lesson drops (gists cut or not). If the intent is per class, say so.
7. The flat `save-state` path (`_ss_update_index`, flat branch) keeps nothing of the write's report; R7 and R9
   (flat) read the note and the map's path and reason from the command's stderr, where `_mi.write`'s default
   `out` puts them today. Capturing it there in a result dict would be a change to that path, not the spec's.
8. R2's `--limit` bound: the type-fold line's `--limit` must be at least the 13 feedback files on disk (the
   unclassified one included), as 26.7 R4 has it for every route.
9. Not 26.10: `test_no_second_supersedes_mapper_in_src` fails at master (`{'practices.py': 3}`); its allow-list
   lacks `practices.py`. A registry row and a one-name fix belong to the lead.
