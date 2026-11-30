---
gmd: "0.1"
id: task-26.7-red-live-copy-2026-11-30
title: "Task 26.7 RED: the live refmatrix memory dir and catalog, copied, under HEAD 87cd6504's index render"
tags: [measurement, memory-index, plan-26, read-only]
metadata:
  node_type: measurement
  created: 2026-11-30
  author: build-267 (ch-builder)
  base: 87cd6504
---

# Task 26.7 RED: the live memory dir under HEAD's render {#root}

rel: evidence-for -> [[task-26.7-memory-index-by-subject]]

AC-0 as amended (L301) records one run on copies of the live memory dir and catalog at RED;
the suite test runs on a synthetic organised dir. Read-only: the memory dir was copied with
`cp -R` into a scratch `mkdtemp()` root, the catalog as `.refmatrix/catalog.read.duckdb`, opened
by duckdb with `read_only=True`. HEAD is the clone's `memory_index.py` at `87cd6504`. {#method}

## Numbers {#numbers}

| what | value |
|---|---|
| the live `MEMORY.md` | 25,309 chars, 25,749 bytes, 144 lines (over the 24,000 budget: it predates fix-0900's 150-char lines) |
| memories on disk | 455: 184 project, 108 feedback, 85 impression, 53 save-state, 25 reference |
| `.memory-layout` marker | absent: the live dir is un-organised, so the 19.3 render (AC-D) does not run there |
| HEAD's render of the copy | 22,846 chars, 144 lines, 143 entry lines, 184 project notes folded |
| feedback lines in that render | 108 lines, 16,107 chars (70% of it); feedback never folds at HEAD |
| `supersedes` targets that are memory files (supersede.py's mapping) | 28 |
| of those, with a line in the live index | 7: `feedback_bsd_iterate_before_surfacing`, `feedback_keep_red_and_green_separate_under_urgency`, `feedback_ldq_enter_pop_first`, `feedback_operational_content_not_in_graph`, `feedback_plan_decisions_are_questions`, `feedback_rmx_binary_is_deploy`, `feedback_rmxgrep_plain_escape` |
| `encoded-as` edges | 0 (I1.h adds them) |
| subject rows, partition `refmatrix` | 88: 57 live memory-scope, 30 stale, 1 hand-declared; 0 pattern-scope |

{#numbers-table}

## What it means for 26.7 {#reading}

- HEAD's headroom is about 1,150 chars, roughly 8 feedback entries at 150 chars. The no-line
  rule frees 7 lines (about 1 KB); only the tiered fold, with feedback last, bounds the index.
  {#headroom}
- The live dir has no marker. Under AC-D and ADR 0007 `#memory-index` ("only where the
  `.memory-layout` marker is present"), 26.7 changes nothing in the live index until the marker
  is placed (26.8, after 26.5). Whether L372 wants the live index bounded before that is the
  lead's question, raised at the step-3 stop. {#marker-gap}

rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]
