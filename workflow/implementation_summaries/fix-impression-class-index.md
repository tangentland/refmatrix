---
gmd: "0.1"
id: impl-fix-impression-class-index
title: "MEMORY.md renders one line per ch-bsd impression class from a curated class map (M9 R3, L266)"
tags: [implementation-summary, memory-index, impressions, ch-bsd, small-fix]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
---

# Impression class lines in the memory index {#root}

rel: implements -> [[agent-brief-fix-impression-index]]
rel: derives-from -> [[exploration-impression-routes]]

Small fix on branch `impression-class-index` (clone `/Volumes/littlebig/refmatrix-impidx`),
based on master `4890b297`, master `151dd009` merged in at `812be63b`. One `src/` module,
`src/refmatrix/memory_index.py`; tests extend the three index test files, no new test file.
{#lead}

## Commits {#commits}

| sha | what |
|---|---|
| `5225d3fe` | RED: class lines, missing / unparseable map, budgets, organised dir |
| `2c5f06fd` | GREEN: first form (`id: gist`, five-lesson cap) |
| `b75061f4` | test: drop-order fixture stops mid-round (mutant M4c survived) |
| `86279ce2` | RED (lead amendments): `<gist> (<id>)`, cut before drop, `…`, `(+N more)`, every lesson |
| `0cf5025e` | GREEN (amendments) |
| `d88365bf` | test: bounded floor probe (mutant M4c hung instead of failing) |
| `812be63b` | merge master `151dd009` |
| `f34f18dd` | RED: a lesson id that names no memory is said on stderr (ruling 3a) |
| `83895264` | GREEN: the stale-id line |
| `88c53635` | `CLASS_LINE_CHARS = 300` (ruling 1); two tests sized from the cap |
| `73bb85a3` | test: word-boundary cut at two word lengths (mutant M11 survived at cap 300) |

{#commits-table}

## What changed {#changes}

- **The class map.** `CLASS_MAP_REL = reference/reference_impression_classes.md`, a GMD memory
  typed `reference`. Not `impressions/`: `Entry.kind` reads the folder first, so a file there
  counts as an impression, and ADR-0005 #authority makes a reference-typed file in
  `impressions/` a folder/type mismatch that organise reports on every run. In `reference/`
  folder, type and the `reference_` prefix agree, so organise has nothing to move; the bridge
  walks and parses it as an ordinary reference memory (checked: walk yields it, `parse_gmd`
  reads 16 nodes, `tools/gmd/lint.py` 0 errors). Shape: `## <title> {#<slug>}` per class, then
  every lesson in rank order, `- [[<id>]] — <gist>` or `- [[<id>#<anchor>]] — <gist>`. A `;` in
  a gist becomes `,`; a trailing `…` / `...` is stripped on read. The test helper
  `tests.test_memory_index.map_from_rows` builds the body from `classes-lessons.jsonl` rows.
  {#c-map}
- **The line.** `- [ch-bsd: <title>](<map>#<slug>) — <gist> (<id>); <gist> (<id>) (+N more)`,
  ids without `impression_bsd_`, anchors kept. A cut gist ends `…` right after its last whole
  word; a gist that fits is whole and unmarked. The map's own entry line is suppressed while its
  class lines render. {#c-line}
- **The budget order.** Per line (`CLASS_LINE_CHARS = 300`): every gist is cut to the widest
  common width that fits, down to `CLASS_GIST_FLOOR = 30` (a lone lesson may go below it, down
  to its id); only then does the lowest-ranked lesson drop, counted as `(+N more)`; the class
  line never drops. Under `MAX_INDEX_CHARS`: project notes fold first (the live index is already
  folded to fit), then one common gist width is searched down to the floor, then lessons drop,
  the class showing the most first, ties to the later class. {#c-budget}
- **Fallbacks.** Missing map: today's `ch-bsd impressions (N)` line, byte-identical. Unparseable
  map: today's line plus one stderr line naming the map, the line and the reason. A lesson id
  that names no memory file (shown or not): still rendered, and one stderr line names every such
  id. {#c-fallback}
- **Siblings.** Class lines are no hook source (`_split_entry_line`), so an organised write never
  keeps them as dead hooks; `_link_refs` drops `#frag`, so a renamed slug never reads as a gone
  file; `_named_count` counts the map plus every lesson id that resolves on disk, so the AC-6
  shrink guard does not fire on a re-write. {#c-siblings}

## Seen failing first {#red}

| RED commit | run against | result | E lines (summary) |
|---|---|---|---|
| `5225d3fe` | base `4890b297` | 11 failed, 129 passed | `AssertionError: []` (no class line, no stderr line) ×6, `StopIteration` ×2 (no class line to read), class-line count `0 == 8`, `[] == [3, 3, …]` |
| `86279ce2` | `b75061f4` | 6 failed, 136 passed | `AttributeError: … no attribute 'CLASS_LINE_CHARS'` ×2, old `id: gist` line, `IndexError`, a lesson dropped where gists should be cut (`[2]*7 + [1]` vs `[2]*8`) |
| `f34f18dd` | `812be63b` | 1 failed | `AssertionError: []`: no stderr line for a stale id |

The missing-map test passes at base by design: it pins today's bytes. Logs (git-ignored):
`workflow/review-output/impidx-red.log`, `impidx-red2.log`, `impidx-red3.log`. {#red-note}

## Mutations {#mutations}

16 mutants on `src/refmatrix/memory_index.py` at `73bb85a3`, each applied, run against the three
index test files, and restored by `git checkout` in its own step (src checked clean after every
restore, `__pycache__` cleared before every run). All 16 killed. Log (git-ignored):
`workflow/review-output/impidx-mutations-73bb85a3.log`. {#mutations-lead}

| mutant | killed by (first failing test) | result |
|---|---|---|
| M1 the map is never read | `test_the_class_map_renders_one_line_per_class_in_map_order` | 14 failed |
| M2 the ledger id, not its anchor | `test_the_class_map_renders_one_line_per_class_in_map_order` | 1 failed |
| M3 no stderr line for an unparseable map | `test_an_unparseable_class_map_…[duplicate-slug]` | 5 failed |
| M4a a line drops a lesson before cutting gists | `test_an_over_long_gist_is_cut_at_a_word_boundary_and_marked[9]` | 3 failed |
| M4b the char budget drops before cutting gists | `test_char_budget_cuts_gists_first_then_drops_lowest_rank_never_a_class` | 1 failed |
| M4c the char budget never drops | same | 1 failed |
| M4d drop order: earlier class first | same | 1 failed |
| M5 `_named_count` ignores class lines | `test_class_lines_rewrite_in_an_organised_dir_with_no_refusal_or_dead_hook` | 1 failed |
| M6 a class line is a hook source | same | 1 failed |
| M7 `#frag` kept in `_link_refs` | same | 1 failed |
| M8 no `…` on a cut gist | `test_an_over_long_gist_is_cut_at_a_word_boundary_and_marked[9]` | 4 failed |
| M9 `…` on a gist that fits | `test_the_class_map_renders_one_line_per_class_in_map_order` | 5 failed |
| M10 `(+N more)` off by one | `test_a_dropped_lesson_is_counted_as_n_more` | 2 failed |
| M11 cut mid-word | `test_an_over_long_gist_is_cut_at_a_word_boundary_and_marked[13]` | 1 failed |
| M12 a source `...` kept | `test_the_class_map_renders_one_line_per_class_in_map_order` | 1 failed |
| M13 a stale lesson id is silent | `test_a_lesson_id_that_names_no_memory_is_said_once_on_stderr` | 1 failed |

Survivors found and fixed on the way (test-side): M4c survived the first drop-order fixture
(a full round leaves every class equal; `b75061f4`), then hung on an unbounded probe
(`d88365bf`); M11 survived at cap 300, where the cut fell exactly before a space (`73bb85a3`).
{#mutations-survivors}

## Verify set {#verify}

`scripts/lane-local.sh` at `73bb85a3`, 22 files: the three index test files, every test file
importing `memory_index` (`test_bug199_r2_remedy`, `test_bug199_repair_rewrites_index`,
`test_gmd_lint_requires_version`, `test_memory_compile_scope`, `test_memory_hook_repair`,
`test_memory_layout`, `test_savestate_subfolder`, `test_task25_1_recall_budget`), the callers'
tests `test_save_state` and `test_read_path_partition_and_budget`, and the 9 repo guards. Log
`workflow/review-output/impidx-verify-73bb85a3.log`: **1 failed, 848 passed, 1 xpassed**.
{#verify-lead}

The one failure is `test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate`:
1,378 `dangling-doc` errors on memory ids. It is the slot's environment (the bug-155 class: an
rmxtest slot cannot read `~tholley/.claude/projects/*/memory`), proved by error, not by name:

- the same file on a lane at master `ec0f8f66`
  (`workflow/review-output/impidx-gmdlint-master-ec0f8f66.log`): 1 failed, 8 passed, the same
  1,378 errors, and its 22 E lines are byte-identical to the branch run's;
- the same file run locally as tholley at `73bb85a3`
  (`workflow/review-output/impidx-gmdlint-local-73bb85a3.log`): 9 passed.

The earlier lanes agree: `88c53635`, three index files plus the guards, 513 passed
(`impidx-verify-final.log`); base `4890b297`, 22 files, 832 passed and the same lint failure
(`impidx-verify-base.log`). {#verify-env}

## Real-dir render {#render}

The live memory dir, rendered to stdout only (never written). Without a map, the branch renders
byte-identical to base: 117 lines, 20,850 chars. With the SA-only map built from
`classes-lessons.jsonl` (`6db56cc4`; ten SA classes, `other:measurement-validity` → SA-9,
`other:test-power` → SA-10, five lessons each) on a scratch copy: {#render-lead}

| title | `CLASS_LINE_CHARS` | lessons per line min/median/max | shown | class lines | index | project notes folded |
|---|---|---|---|---|---|---|
| full | 200 | 1/1/1 | 10/50 | 1,939 B | 22,641 chars, 126 lines | 183 |
| full | **300** | 2/2/4 | 24/50 | 3,019 B | 23,691 chars, 126 lines | 183 |
| full | 500 | 3/3/4 | 32/50 | 3,319 B | 23,965 chars, 126 lines | 183 |
| `SA-n` + 3 words | 300 | 2/2.5/4 | 26/50 | 3,039 B | 23,707 chars | 183 |
| `SA-n` + 2 words | 300 | 2/3/4 | 28/50 | 3,037 B | 23,699 chars | 183 |

183 is every project note on disk: the fold has nothing left to take, so above 300 the char
budget, not the line cap, decides how much the class lines show. The shorter titles were measured
only, not built. No stale-id line fired on the real map: every lesson id resolves. {#render-note}

## Open {#open}

- A broken map can print its stderr line twice in one save-state (`check` then `write`): ruled
  fine (lead, 3b). {#open-twice}
- The real map is the lead's to write into the memory dir; nothing here writes it. {#open-map}
