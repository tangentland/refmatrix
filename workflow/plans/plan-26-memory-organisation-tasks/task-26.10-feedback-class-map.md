---
gmd: "0.1"
id: task-26.10-feedback-class-map
title: "Task 26.10: the feedback class map: MEMORY.md renders feedback one line per class, ranked, never folded by age"
tags: [task, plan-26, memory-index, feedback, class-map, budget]
metadata:
  node_type: task
  status: drafting
  plan: plan-26-memory-organisation
  kind: feature
  pop_row: 1f
  created: 2026-12-02
  updated: 2026-12-02
---

# Task 26.10: the feedback class map {#root}

> Plan: [[plan-26-memory-organisation]] · POP row 1f · kind: feature (RED and GREEN apart,
> L377, L379) · rulings L375, L437 · depends on 26.7 (merged) · release: the one after 0.90.4,
> with 0904-CF1 · read at `c200125f`.

rel: part-of -> [[plan-26-memory-organisation]]
rel: implements -> [[ledger-rulings#rulings]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]
rel: depends-on -> [[task-26.7-memory-index-by-subject]]
rel: amends -> [[task-26.7-memory-index-by-subject#cap]]
rel: derives-from -> [[bsd-267-257fe8f6#s1]]
rel: derives-from -> [[bug_registry#bug-398]]
rel: derives-from -> [[agent-brief-arch-1f]]

**Why.** 26.7's render folds feedback last, but every feedback memory has the same virtual
score, so its tie-break folds the NEWEST rules first and amendments before what they amend
(267-S1). In a flat dir feedback never folds, so the index regrows past the load limit
(bug-398, Seen 3). On the live dir (read 2026-12-02): 125 feedback memories take 18,628 of
`MEMORY.md`'s 23,976 chars, all 10 impression class lines show no lesson (`(+5 more)`) and 187
project notes are folded. L375 answers Q146: feedback gets a curated class map like ch-bsd
impressions; nothing folds feedback by age. {#why}

## Decisions {#decisions}

### D1. The map: path and shape {#d1-map}

`reference/reference_feedback_classes.md`, a `reference` memory, GMD, the impressions map's
shape: `## <title> {#<slug>}` per class (about 10), then the class's rules in rank order, one
per line, `- [[<feedback id>]]`, an optional ` — <gist>` after it (Q-a). Every feedback memory
on disk is in exactly one class, superseded ones too. Within a class a successor ranks above
the rule it `amends` or `supersedes`; the edges are `supersede.py`'s mapping (bug-325), read by
`graph_from_store` and recorded in the score snapshot as `successors` (`{target: [sources]}`),
never a second parse. A successor and its target in different classes carry no rank rule (Q-h).
{#d1-body}

### D2. One reader, keyed by kind {#d2-reader}

One table, `memory_index.CLASS_MAPS`, keyed by kind: `impression` (today's
`reference/reference_impression_classes.md`, label `ch-bsd`, id prefix `impression_bsd_`) and
`feedback` (D1's path, label `feedback`, prefix `feedback_`). `_read_class_map(memdir, kind)`
is the one parser, `_class_map(memdir, kind)` the one fallback, and the class-line builder,
`_CLASS_RE` and `named_ids` serve every row of the table. No second reader, path literal or
class-line regex. A lesson with no gist shows its memory's hook (the sidecar's curated hook,
else the first prose), normalised as a map gist is. {#d2-body}

### D3. The render, both layouts {#d3-render}

Where the feedback map reads:
- A classified feedback memory has no line of its own. Each class renders ONE line, in map
  order, in the feedback section's place:
  `- [feedback: <title>](reference/reference_feedback_classes.md#<slug>) — <hook> (<id>); … (+N more)`,
  the id without `feedback_`, at most `CLASS_LINE_CHARS` (Q-b). The map has no line of its own.
- **Nothing folds feedback by age.** Under the char budget, after the project notes (flat) or
  the rest and curated-inbound tiers (marked) are folded, the class lines give: impressions
  first, to their floor and drops, then feedback, each the existing way (gists cut to a common
  width, then the lowest-ranked lesson dropped). 26.7's feedback tier is empty here.
- An unclassified feedback memory keeps its own line and never folds (Q-d).
- **Marked dir only:** a no-line lesson (ADR 0007; 26.7 `#adr-0007-delta`) is on no class
  line and in no count, for both kinds. A classified memory is never inlined under a subject
  block; the subject line still counts it and its command returns it. The feedback type-fold
  route counts every classified memory its class line does not show, so `check_reach` holds.
- **Flat dir:** no graph is read (26.7 AC-D); a superseded lesson shows at its rank.
- `load_hooks` returns every classified memory's curated hook byte-identical before and after
  (26.7 AC-E): a class-line item is never read back as a hook.

With no feedback map, both layouts render as at `c200125f`, byte for byte: no fleet dir
changes. **Budget (bug-398):** feedback costs at most its class lines plus the unclassified
lines, so adding a classified rule does not grow the index. {#d3-body}

### D4. The check {#d4-check}

`memory_index.check_classes(memdir, graph)` is the one judge. Findings: a feedback memory in no
class; one in two classes; a lesson naming no memory file, or a memory that is not feedback; an
unreadable map; a successor ranked below its target (only when the graph has `successors`, else
`ranking: not checked` is printed and is not a pass); a marked dir with feedback memories and
no map (Q-c). It reports in three places:
- **`rmx memory index <memdir> --check`** (and the module entry): one line per finding, exit 1
  on any, beside today's drift verdict. This is the gate D6 and D7 run.
- **The index itself:** every write (save-state, the bridge, so the SessionStart render) adds
  ONE `- index note:` line per map with findings, at most `CLASS_LINE_CHARS`: the count, the
  ids that fit, the map path. `MEMORY.md` is the one surface every session loads; stderr on
  the hook path reaches no one (0904-CF1). The bridge writes only in a marked dir (26.6), so
  in a flat dir save-state refreshes the note.
- **The write's report** (`out`): save-state prints it and the bridge's job report carries it.
{#d4-body}

rel: derives-from -> [[2026-12-01-pattern-scan-hook-stderr-not-a-surface#mechanism]]

### D5. An unreadable map {#d5-unreadable}

The render takes every feedback memory as unclassified (own lines, none folded, both layouts);
the reason (`ClassMapError`'s text) goes on D4's note line and in the write's report, and
`--check` exits 1. A curation slip never empties the index and is never stderr-only. The
impressions map takes the same note line and keeps its single-line fallback (Q-g). {#d5-body}

### D6. The one-time classification {#d6-classification}

1. **Draft** (from this spec's approval, beside GREEN): one `ch-builder` with a data brief
   (L379's one-agent case), in its littlebig clone. It reads the 125 feedback files from a copy,
   takes the `amends` / `supersedes` edges from `scripts/rmx-master` read verbs, and writes
   D1's map with no gists. It commits it, with the class names and per-class counts, under
   `workflow/measurements/feedback-classes-2026-12/` (ids only, Q-e).
2. **Validate** (after GREEN merges): on a copy of the live dir with the draft and the marker
   placed on the copy, the index is written from a copy of `catalog.read.duckdb` (26.7 AC-S1's
   method). It records `--check` exit 0 with the ranking leg run, `check_reach` ok, the chars
   before and after, the feedback section's chars and the lessons shown per class.
3. **The user reviews the class names** (one Q with the table).
4. **The lead**, on the deployed release: backs up the live memory dir, writes the map, runs
   `rmx save-state` (the flat render takes the class lines), and gets
   `rmx memory index <live memdir> --check` exit 0 (`ranking: not checked` in flat).
{#d6-body}

### D7. Order {#d7-order}

This spec and RED's tests are approved together (L377), with the early look (L369) → GREEN →
merge → the release after 0.90.4 → deploy → D6 step 4 → L373's marker step (a check on a copy
with map and marker placed: render ≤ 24,000, `--check` exit 0 with ranking, `check_reach` ok,
the 26.1 guards and save-state accept it) → backup → marker. The marker is never placed
before D6 step 4 passes (267-S1). {#d7-body}

## Specs this changes {#specs-changed}

- 26.7 `#cap`, AC-3 (feedback the last fold tier): in a mapped dir that tier is empty;
  unchanged without a map. AC-A2: class lines kept and counted; a no-line lesson leaves them.
  AC-E: D3's hook clause. AC-D and 26.1 AC-9: hold wherever no feedback map exists.
- 26.8 AC-7's `--check`: runs D4's findings, so the marker step needs a complete map.
- ADR 0007 `#memory-index`, `#amend-12` (Q146 open): closed by L375. ch-architect writes the
  amendment when this spec is approved.
{#specs-changed-body}

## RED tests {#red}

All in `tests/test_memory_index.py` unless named, each memdir under a short `mkdtemp()` root
(`rmx_sandbox`), daemon cases on 26.7's syn store (`syn_fresh`). Each fails at `c200125f` for
the reason in its E column. Existing class-map, AC-D and char-budget tests stay green unchanged.

| # | test | entry point | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_flat_dir_with_a_feedback_map_renders_one_line_per_class` | `rmx save-state`, flat dir | D3's class lines in map and rank order, the curated hook as gist, no own line for a classified memory or the map, an unclassified one keeps its line; `load_hooks` unchanged | no `- [feedback: ` line |
| R2 | `test_in_a_marked_dir_no_feedback_memory_folds_by_age` | `rmx save-state`, marked, folding budget | spread `created`, equal scores: the newest rule ranked first stays named; lessons drop lowest rank first; the unclassified one keeps its line | the newest feedback memory folded (267-S1) |
| R3 | `test_class_lines_give_impressions_first_then_feedback` [flat, marked] | `memory_index.render`, shrinking `max_chars` | no feedback lesson drops while an impression lesson can still drop | no feedback class line |
| R4 | `test_the_feedback_section_is_bounded_by_its_classes` (`test_memory_index_char_budget.py`) | `python -m refmatrix.memory_index <memdir>` | 125 live-shaped feedback memories in 10 classes: no `STILL OVER`, the class lines ≤ 10 × `CLASS_LINE_CHARS`; 20 more classified rules add no line and stay in that bound | 125 feedback lines over the bound |
| R5 | `test_the_check_fails_on_a_feedback_memory_not_classed_once` [no class, two classes, stale lesson, non-feedback lesson, unreadable map, marked dir without map] | `rmx memory index <memdir> --check` | exit 1, a line naming each id or the map and reason; a complete map: exit 0; a flat dir without a map: exit 0 (a guard case, green at HEAD) | exit 0, `in sync` |
| R6 | `test_the_check_fails_a_successor_ranked_below_its_target` [amends, supersedes] | `rmx save-state` then `--check`, marked | exit 1 naming the pair; the snapshot's `successors` come from `supersede.py` (26.7 AC-S8's census extended); reordered: exit 0; flat: `ranking: not checked` | exit 0 |
| R7 | `test_unclassified_feedback_is_named_on_one_note_line` [flat, marked] | `rmx save-state` | one `- index note:` line ≤ `CLASS_LINE_CHARS` naming the count, ids and map; the printed report names them; gone after they are classed | no note line |
| R8 | `test_the_sessionstart_bridge_renders_class_lines_and_drops_a_superseded_lesson` | the generated SessionStart command (`rmx ingest-gmd --as-memory --detach`), waited on through its job | a newly superseded lesson is on no class line and in no count; its successor is named; `--check-reach` ok, every classified memory named or returned by the feedback type route | no `- [feedback: ` line |
| R9 | `test_an_unreadable_class_map_falls_back_and_says_so_in_the_index` [feedback, impression] × [save-state flat, bridge marked] | as named | D5: own lines, none folded; one note line naming the map and reason; the bridge's job report carries it | no note line naming the map |
| R10 | `test_one_class_map_reader_serves_every_kind` | guard over `src/` with a planted must-fail | `CLASS_MAPS` holds both kinds; one parser; no other `reference_*_classes.md` literal or class-line regex | `AttributeError: … no attribute 'CLASS_MAPS'` |

{#red-table}

**Mutants GREEN kills:** classified feedback folded by `created` (R2); a no-line lesson on its
class line (R8); a class-line item read back as the hook (R1); the D5 reason on stderr only
(R9); the ranking leg skipped when `successors` exist (R6); a second map reader (R10).

## Files {#files}

| file | change |
|---|---|
| `src/refmatrix/memory_index.py` | D2's table and reader; D3 in `_render_entries` and `_tiered_body`; `check_classes`; the note line; `successors` in `graph_from_store` and the snapshot; `run`'s `--check` |
| `src/refmatrix/cli/memory_cmds.py` | `--check`'s help text and exit, if `run` does not carry them |
| `tests/test_memory_index.py`, `tests/test_memory_index_char_budget.py` | R1-R10, extended (no new file) |
| `docs/adr/0007-instruction-architecture.md` | the L375 amendment (ch-architect) |
| `workflow/plans/plan-26-memory-organisation.md` | the 26.10 row (the lead) |

## Open questions {#questions}

- **Q-a:** lesson text: no gist, the memory's curated hook (recommended: one text, no copy to drift), or a written gist per rule like impressions?
- **Q-b:** keep `CLASS_LINE_CHARS` 300 for feedback, about 3 rules per class and 30 of 125 always-on (recommended: "like impressions", ADR 0007's 3,000 B target), or a wider feedback line?
- **Q-c:** a marked dir with feedback memories and no feedback map fails `--check` (recommended: 26.7's age fold runs there), while a flat dir without one stays as at HEAD?
- **Q-d:** unclassified feedback keeps its own line and never folds (recommended: the newest rules stay visible until classed; the check bounds them), or folds behind the type route?
- **Q-e:** commit the draft map, ids and class names only, under `workflow/measurements/` (recommended: the ids are already cited in public docs), or keep it out of the repo?
- **Q-f:** add one line to the user's `~/.claude/MEMORY-RULES.md`: a new feedback memory in a dir with the map joins one class, above any rule it amends or supersedes (recommended, the user's authorisation)?
- **Q-g:** the impressions map takes D3's no-line omission and D5's note line too (recommended: one reader, one behaviour), or stays as it is?
- **Q-h:** may a successor sit in a different class from its target, with no rank rule (recommended), or must it share the class?

{#questions-list}
