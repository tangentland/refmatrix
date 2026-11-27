---
gmd: "0.1"
id: agent-brief-green-311r6
title: "GREEN brief: task 31.1 R6 first (bug-264, bug-206); the lead's rulings on RED's traps (L305)"
tags: [agent-brief, green, plan-31, bug-264, bug-206]
metadata:
  node_type: brief
  created: 2026-11-27
---

# GREEN: 31.1 R6, an edit of a GMD doc keeps its anchors and their inbound edges {#root}

rel: implements -> [[task-31.1-frontmatter-type-refusal#r6]]
rel: depends-on -> [[agent-brief-green-i1d]]

You are green-311r6. RED is red-311r6's `4abf9c0f`, on branch `task-31.1-r6-anchor-keep` in
`/Volumes/littlebig/refmatrix-red-311r6`, with notes in `workflow/review-output/311r6-red-notes.md`.
The lane run there showed 8 failed and 1 passed. RED's scratch simulation of R6's narrow purge
(`0723d209`, never merged) passed the main legs and the watch leg. Build `#r6` (all of its
sub-anchors) and `#ac-11`'s legs. Write no tests and edit none of RED's. {#role}

- **Clone:** `/Volumes/littlebig/refmatrix-green-311r6`, cut from master at this brief's commit.
  Merge RED's branch first.
- **Rulings:** L305, binding (RED's seven traps).
  - Mutation 31's kill moves to 31.6.
  - Mutation 23 is not a case.
  - Mutations 19-30 and 32-33 each need a kill on your final sha.
- **Overlap (L303 (5)):** I1.d's AC-2 (green-i1d, `a4419f5d`, unmerged) re-keys the same
  `sync._sync_one` / `ingest._ingest_markdown_gmd` purge, so that it removes any entity at the
  path. Whichever task merges second rebases onto the other. Build on today's master, and keep
  the purge in one helper so that the rebase is one site.
- **Rules, tests and done:** as [[agent-brief-green-i1d]] `#where` and `#done`. That means:
  - group B lanes, at most 2 runs;
  - mutants on each `src/` change;
  - the verify set: the R6 tests, plus every importer of `sync`, `ingest`, `ingest_gmd` and
    `store`, plus the nine repo guards;
  - a summary at `workflow/implementation_summaries/task-31.1-r6-anchor-keep.md`;
  - a text report.
- **Box:** 120 minutes from dispatch.

{#body}
