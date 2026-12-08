---
gmd: "0.1"
id: impl-task-26.10-feedback-class-map
title: "Task 26.10 GREEN: the feedback class map, one line per class, ranked, never folded by age"
tags: [implementation-summary, plan-26, memory-index, feedback, class-map, green]
metadata:
  node_type: implementation-summary
  kind: feature GREEN
  status: complete
  created: 2026-12-02
---

# Task 26.10 GREEN: the feedback class map {#root}

rel: implements -> [[task-26.10-feedback-class-map]]
rel: implements -> [[agent-brief-green-2610]]
rel: evidence-for -> [[task-26.10-red-notes]]
rel: derives-from -> [[finished-bugs#bug-398]]
rel: derives-from -> [[bsd-267-257fe8f6#s1]]

kind: feature GREEN. green-2610 (ch-builder), clone `/Volumes/littlebig/refmatrix-green-2610`,
branch `green-2610`, base `0a63a9ec` (red-2610's tests `7ccf63db` merged with master `51eb8698`),
head `9cba615a`. RED's tests are unchanged. Files: `src/refmatrix/memory_index.py`,
`src/refmatrix/cli/memory_cmds.py` (the `--check` help text). {#lead}

## Orient {#orient}

- Memory recall on the memory index, class maps and the bridge: nothing.
- Context: `memory_index.py` read whole (render, tiered body, class map, hooks, write, check,
  `run`); `supersede.py` (`SupersedeView.succ` for `supersedes`, `.amenders` for `amends`);
  `handoff.py` `_ss_update_index` (flat: `_mi.write` on stderr; marked: report buffered then
  printed to stderr); `ingest_gmd.py` `regenerate_memory_index` (the bridge's report is the
  write's `out`, so a note printed by the write reaches the job report).
- Registry: bug-398 (the class this task closes, Seen 3), bug-325 (the one edge mapping, reused,
  not re-parsed), bug-421 (the daemon-down bridge reads its own graph; `graph_from_store` is the
  one place `successors` is added, so every path has it).

## What changed {#changed}

- **D2, one table and one reader.** `CLASS_MAPS` (`ClassMap(rel, label, prefix, fallback)`) keyed
  by kind, impressions first. `_read_class_map(memdir, kind)`, `_class_map(memdir, kind)`, one
  `_CLASS_RE` built from the labels, `_class_line`, `_class_lines`, `named_ids` serve both kinds.
  `CLASS_MAP_REL` is `CLASS_MAPS["impression"].rel` (L441 (1)). `_norm_gist` is the one gist rule
  (`;` to `,`, a trailing `…` dropped) for a map gist and a feedback hook. {#d2}
- **D3, the render in both layouts.** `_class_sets` builds a `ClassSet` per kind whose map reads;
  a classified feedback memory has no line of its own, an unclassified one keeps its own line
  and never folds (class lines first, then unclassified lines: L441 (4)); a no-line lesson is on
  no class line, for both kinds. `_give_class_lines` is the one give: impressions to their floor
  and drops, then feedback, each the existing way (R3 global, L441 (6)). Marked: no feedback
  memory is in the fold queue once its map file exists, and the type-fold line counts every
  classified memory the class lines do not show, so `check_reach` holds. With no feedback map
  both layouts render as at `c200125f` (the 26.7 and char-budget tests below are green
  unchanged). {#d3}
- **D4, the check.** `check_classes(memdir, graph)` -> `ClassCheck(findings, ranking)`: unreadable
  map, no class, two classes, a lesson naming no file, a lesson that is not feedback, a
  successor ranked below its target in the same class, a marked dir with feedback and no map.
  `run`'s `--check` prints the drift verdict, then one line per finding and
  `ranking: not checked` when no `successors` were read (flat); exit 1 on a finding. The note
  line comes out of `render` (L441 (2)), so `write` writes it and `check` compares equal; the
  write's report prints the same line, the bridge's job report carries it. The `missing` map
  finding is `--check` only: a note for it would change every marked fleet dir. {#d4}
- **D1, successors.** `graph_from_store` adds `successors` (`{target: [sources]}`) from
  `SupersedeView.succ` and `.amenders` (the one edge mapping); `_snapshot_of` records it, and
  leaves it out of a virtual snapshot. {#d1}
- **D5.** An unreadable map: every memory of its kind renders as unclassified (own lines, none
  folded, both layouts); the reason is on the note line and in the report; the stderr line of an
  unreadable impressions map stays beside it (L441 (3)). {#d5}

## Tests {#tests}

Every log is in `workflow/review-output/`, read at head `9cba615a` (lane group B, slot rmxtest4).

| R | node (`tests/test_memory_index.py` unless named) | tally |
|---|---|---|
| R1 | `test_a_flat_dir_with_a_feedback_map_renders_one_line_per_class` | pass |
| R2 | `test_in_a_marked_dir_no_feedback_memory_folds_by_age[2400, 750]` | 2 pass |
| R3 | `test_class_lines_give_impressions_first_then_feedback[flat, marked]` | 2 pass |
| R4 | `tests/test_memory_index_char_budget.py::test_the_feedback_section_is_bounded_by_its_classes` | pass |
| R5 | `test_the_check_fails_on_a_feedback_memory_not_classed_once[6 cases]` and the 2 guard cases | 8 pass |
| R6 | `test_the_check_fails_a_successor_ranked_below_its_target[amends, supersedes, cross-class]` | 3 pass |
| R7 | `test_unclassified_feedback_is_named_on_one_note_line[flat, marked]` | 2 pass |
| R8 | `test_the_sessionstart_bridge_renders_class_lines_and_drops_a_superseded_lesson` | pass |
| R9 | `test_an_unreadable_class_map_falls_back_and_says_so_in_the_index[4 cases]` | 4 pass |
| R10 | `test_one_class_map_reader_serves_every_kind` | pass |

- `green-2610-r1`: all of R1-R10, 25 passed (97 deselected).
- `green-2610-r2`: `tests/test_memory_index.py` whole: 95 passed, 1 failed. The failure is
  `test_no_second_supersedes_mapper_in_src`: `AssertionError: {'practices.py': 3}`, bug-493,
  failing at master (red-2610's base log), not this task's.
- `green-2610-r3`: `test_memory_index_char_budget.py`, `test_memory_index_layout.py`,
  `test_memory_hook_repair.py`, `test_memory_layout.py`, `test_savestate_subfolder.py`,
  `test_save_state.py`: 273 passed, 3 failed. The three are the lead's to edit (below).
- `green-2610-r4`: `test_gmd_lint_requires_version.py`, `test_hooks_reproducible.py`,
  `test_memory_compile_scope.py`, `test_read_path_partition_and_budget.py`,
  `test_recall_hook_budget.py`: 401 passed, 1 xpassed.

The three failures of r3, sent to the lead: `tests/test_memory_index_layout.py`
`::test_ac5_re_rendering_a_carried_block_carries_it_once` (line 327),
`::test_b1_long_title_organised_render_is_stable_over_three_renders` (line 564),
`::test_fu_hooks_a_long_curated_hook_keeps_its_full_text_over_three_renders[organised]` (line 854).
Each runs `--check` on an organised dir with feedback memories and no feedback map and expects
exit 0; E: `AssertionError: MEMORY.md: in sync` / `MEMORY.md: reference/reference_feedback_classes.md:
missing; a marked dir with N feedback memories needs its feedback class map` / `assert 1 == 0`.
Q190 says that dir fails `--check`; the tests encode what the spec changes. {#layout-tests}

## Mutants {#mutants}

Each is a detached commit on `green-2610`'s head (the fix held), run on the one killing test, then
the tree restored to `9cba615a` and shown clean. The commits are unreachable after this report.

| mutant | sha | killed by | log | result |
|---|---|---|---|---|
| classified feedback keeps its line and folds by age | `245b2a3e` | R2 `[750]` | `green-2610-m1` | killed: `AssertionError: an unclassified rule keeps its own line` |
| a no-line lesson stays on its class line | `5416a70b` | R8 | `green-2610-m2` | killed: `assert ('f05' not in ['f00', 'f01', ...])` |
| a feedback gist taken from the body, not the curated hook | `977e35ae` | R1 | `green-2610-m3` | killed: `no `- [feedback: ` class line:` (lines show the decoy prose) |
| a class line read as an entry line (its items as a hook) | `b31deae4` | existing layout test `test_class_lines_rewrite_in_an_organised_dir_with_no_refusal_or_dead_hook` | `green-2610-m3b-full` | killed there; RED's R1, class-map and R9 tests alone passed 13 (`green-2610-m3b`); E: `assert not ['reference/reference_impression_classes.md#sa-1', 'reference/reference_impression_classes.md#sa-6']` |
| the finding on stderr only, no note line | `11930059` | R7 x2, R9 x4 | `green-2610-m4` | killed: 6 failed, `no index note line naming the map` |
| the ranking leg skipped when successors exist | `499f9018` | R6 `[amends, supersedes]` | `green-2610-m5` | killed: `assert (0 == 1)` on the bad-order exit; the cross-class case stays green |
| a second map reader in `handoff.py` | `d711279c` | R10 | `green-2610-m6` | killed (see open: by the planted-case assertion) |

## Census of sites (SA-3, step 4) {#census}

Every site of the mechanism "a class map's lessons rendered, read or judged":

- Reader: `_read_class_map` (one), fallback `_class_map` (one), regex `_CLASS_RE` (one), line
  builder `_class_line` / `_class_lines` (one), give `_give_class_lines` (one, both layouts).
- Callers: `_render_entries` and `_tiered_body` through `_class_sets`; `named_ids` (label picks
  the prefix); `_split_entry_line` (the class-line exclusion, now both labels);
  `check_classes` (reads through `_read_class_map`, no second parse).
- Edge mapping: `graph_from_store` reads `SupersedeView.succ` and `.amenders`, as `no_line` does.
- `_prose_lines` and `_NOTE_RE` keep a note line out of carried prose (R7 marked, twice-written).

## Self-audit {#self-audit}

```
## Self-audit
SA-1 real:     a copy of the live memory dir (400 files, flat, 125 feedback), a draft map of 10
               classes dealt round-robin, in /private/tmp/claude-501/.../scratchpad/live/memory:
               PYTHONPATH=<clone>/src .venv-eval/bin/python -m refmatrix.memory_index <copy> -> 
               "MEMORY.md: 165 -> 143 lines, 23542 chars (caps 200 lines / 24000 chars; 485
               memories on disk)"; then --check -> "MEMORY.md: in sync", "ranking: not checked",
               exit 0. The 10 feedback class lines are 285-299 chars (2,953 chars in all, against
               18,628 for 125 own lines on 2026-12-02); no `](feedback_` line is left.
SA-10 power:   see red-2610's notes (task-26.10-red-notes.md, #tests): each case fails at base
               2afb9323 by the E line it names, e.g. R1 `no `- [feedback: ` class line`, R10
               `AttributeError: ... no attribute 'CLASS_MAPS'`. The mutants above prove each guard
               fires at the fix: m1-m6 killed by their named test, m3b by the existing layout test.
SA-8 handoff:  nothing handed off on paper: the open items below are ruled in L445; the stale
               impression lesson and the missing-map note are bug-497 (0904-CF1's release).
```

## Open {#open}

Ruled in L445 (master `20af8271`):

1. **R10's real-src leg is shadowed** by the planted-case assertion when a second reader exists
   (it fails first, reading 3, not 2). Accepted: a second reader fails the test either way.
2. **A hidden classified memory that is not type-routable** (written, not yet bridged) is counted
   in the type-fold line and not returned by the type route; `check_reach`'s loud report is correct
   and transient, and the memory gets no own line.
3. **A stale impression lesson** (stderr-only) and **the missing-map finding** (`--check` only, no
   note line) are bug-497, folded into the next release's 0904-CF1 class fix. Not 26.10's.
4. **`test_no_second_supersedes_mapper_in_src`** fails at master (bug-493); left alone. It is the
   one failure of the final run.
5. **Not mine:** ADR 0007's L375 amendment (arch-1f), the plan row, the D6 draft map and the live
   classification, the Q193 line in `~/.claude/MEMORY-RULES.md`.

## Final run {#final}

red-2610 `24ff7980` merged at `d2a5b3b3` (the three layout-test edits, `tests/memory_index_support.py`,
the R6 cross-class case). `green-2610-final`: `tests/test_memory_index_layout.py`,
`tests/test_memory_index.py`, `tests/test_memory_index_char_budget.py` at `d2a5b3b3`:
`1 failed, 218 passed in 232.48s`; the one failure is bug-493's
`test_no_second_supersedes_mapper_in_src`. The three layout failures of `green-2610-r3` pass.

Lane runs used: 13 of 14 (r1-r4, m1-m6, m3b, m3b-full, final).
