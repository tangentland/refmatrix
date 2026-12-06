---
gmd: "0.1"
id: impl-fix-549g
title: "fix-549g: context's direction labels, a content hit's path, a section's inbound edges (bug-549, bug-550, bug-551)"
tags: [implementation-summary, bug-fix, context, primer, plan-24]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-05
---

# fix-549g: three renderer rows, one area {#root}

rel: implements -> [[agent-brief-fix-549g]]
rel: derives-from -> [[task-24.6-context-and-observation#bug-group]]

kind: bug fix

Branch `fix-549g`, code sha `07c603b5` (base `c4e69977`). Three registry rows in `context.py`'s
renderer and the PRIMER, one agent, no red run (L413-L415); the rows are the evidence. {#lead}

## What changed {#changes}

- **bug-549, the class.** A call is stored `caller_entity --calls--> callee_concept` and
  `callee_entity --called_by--> caller_concept` (`Store.derive_called_by`). From a concept anchor
  the rows read the other way round, so labels read from the stored name were backwards.
  `context.direction_from_anchor(anchor_kind, linkage)` and `linkage_label(...)` are the one table;
  `render_text_spans` (the only reader of `LINKAGE_LABELS`) and `primer.build_primer` both read
  it. Group keys and JSON stay the stored linkage names; only the label (and the PRIMER's count
  names) follow the anchor.
- **bug-550.** `_single_location` printed a path for a code content hit only; a doc, memory or
  section hit now prints its path (entity path, else the evidence file) and its line when known.
- **bug-551.** `_section_inbound_rows` reads a `doc#anchor` concept's typed edges on the
  entity side (`rel: implements -> [[plan-x#queue]]` is `(implements, entity=queue,
  concept=<citing section>)`). It yields the citing concepts only (no siblings), skips
  `DENOTES_TERM_LINKAGES` (a section's `mentions` rows there are the terms it mentions), caps per
  linkage, and runs in both the plain and the `--fuse` walk through `_rows_for`.
  `_entity_anchored_rows` gained `siblings=False` for it.

## Census of sites {#census}

`rg -n "LINKAGE_LABELS|_single_location|_concept_rows|_entity_anchored_rows" src tests`: labels
are read at one site (`context.py` render, now `linkage_label`); `primer.py` is the only other
site that names `calls` / `called_by` for a concept. `graphread._concept_rows` (timeline) reads
concept-side rows only and prints no direction label: untouched. `_single_location` has one
caller (`_location_block`).

## Tests {#tests}

Run once at `07c603b5` on the local lane (slot rmxtest4), log
`workflow/review-output/fix-549g-r1.log`: `62 passed in 7.89s`
(`tests/test_context.py` and `tests/test_v2_features.py`).

| row | test |
|---|---|
| bug-549 | `test_context_direction_labels_read_from_the_anchor[concept-anchor, entity-anchor]`; `test_primer_counts_read_from_the_concept` |
| bug-550 | `test_markdown_content_hit_prints_its_path_and_line` |
| bug-551 | `test_section_anchor_lists_the_typed_edges_into_it` (plain and fused) |

## Self-audit {#self-audit}

```
SA-1 real:     python -m refmatrix.cli context target --no-grep (cwd = throwaway /tmp/rx* store, clone src on PYTHONPATH)
               -> "CALLS (called_by): mod.py::gamma_callee" and
                  "CALLED BY (calls): mod.py::alpha_caller, mod.py::beta_caller"
               a GMD fixture: `build_context(s, "plan-x#queue")` -> IMPLEMENTED BY / DEPENDS-ON: impl-y#work
SA-10 power:   N/A: bug fix, no red run (L413-L415). The tests were not run at base; the lane's
               import guard refuses a base `src` against the branch's tests, so no E line was taken.
SA-8 handoff:  none
```

## Open items {#open}

- The group header for a concept anchor reads `CALLS (called_by):`, the stored name in
  parentheses; 24.6's R10 (the S form) may want the parenthesis dropped. Not changed here.
- The bug rows stay `open` until the lead merges.
