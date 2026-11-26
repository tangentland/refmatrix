---
gmd: "0.1"
id: agent-brief-m8-registry-prior
title: "M8 brief: the bug registry reviewed like M7 (prior / reach / class); rubric rules first, then a 15-row pilot"
tags: [agent-brief, measurement, m8, bug-registry, prior-knowledge]
metadata:
  node_type: brief
  created: 2026-11-26
---

# M8: what should the bug's author have known? {#root}

rel: implements -> [[plan-of-plans#queue]]
rel: depends-on -> [[agent-brief-m7-prior-knowledge#labels]]
rel: derives-from -> [[exploration-prior-knowledge#sources-list]]

M8 is POP queue row M8 (Q93 = a, L260). It reviews the bug registry the way M7 reviewed ch-bsd
findings. L263 gates it: the rubric gets three written rules first (below), then two labellers
run a 15-row pilot, which must reach κ ≥ 0.60 on `class` before the full population is
labelled. {#lead}

## The rubric: M7's labels, plus three rules {#rubric}

The labels are [[agent-brief-m7-prior-knowledge#labels]], verbatim (`prior`, `prior_kind`,
`reach`, `class`, `confidence`, `why`). For a registry row, "the author" is whoever wrote the
change that introduced the defect (the commit or branch the row's root cause names). When the
lead found the bug in its own session, the lead is the author. "Before the range's base"
means before the commit that introduced the defect. {#rubric-lead}

- **R1: what the start-of-agent attachment reaches (L263 (a)).** Text that sits verbatim in
  the attachment every session or agent gets (`CLAUDE.md` and its `@` imports:
  `PROJECT_PROFILE.md`, `OPEN.md`, `PRIMER.md`) counts as `reach: injected`. A memory that the
  attachment shows only as a `MEMORY.md` index line counts as `injected` **only if that line
  itself states the lesson that would have prevented the defect**. A line that names only the
  topic counts as `not-reached`, and the class follows from that: `retrieval-miss`. A memory
  that a hook delivered (recall-events.jsonl shows it for that session before the defect's
  commit) is `injected`, as before. **Why:** the agent holds the attachment's text, but an
  index line that names only the topic tells it nothing. M9 measured that difference: index
  lines reach 8/13 of the misses, but only 4/13 name the lesson. {#r1}
- **R2: `reach` belongs to `prior` (L263 (b)).** `prior` is the earliest artifact that
  covered the defect, and `reach` is that artifact's reach. There is no `alt` field. If a
  later artifact (still from before the defect) was reached, name it in `why` only. **Why:**
  M7's four `alt` rows were all disagreements, and dropping `alt` resolved all four. {#r2}
- **R3: a generic process rule as the only prior (L263 (c)).** When the only earlier text
  that covers the defect is a rule that applies to every change and names nothing about this
  defect's mechanism (`CLAUDE.md#before-commit`, `#test-discipline`, an ORCHESTRATION step,
  a SELF_AUDIT question), label it as such: `prior: <that anchor>`, `prior_kind:
  claude-md|rule`, `reach` per the evidence, `class: check-gap`, and add
  `"generic": true`. The κ that gates the pilot is computed **on rows without `generic`**;
  κ over all rows is reported beside it. **Why:** in M7, 10 of the 37 agreements came from
  this convention, not from independent judgement; they inflated κ from 0.54 to 0.62. {#r3}

## Population {#population}

Every registry row with `Seen` ≥ 2, plus every row added on or after 2026-10-20. Get a row's
date from the commit that added its `| bug-NNN |` line
(`git log --format=%ad --date=short -S'| bug-NNN |' -- workflow/bug_registry.md | tail -1`). Write
the population to `workflow/measurements/registry-prior-2026-11-26/population.tsv` (id, added,
seen, status). {#population-body}

## Pilot {#pilot}

The 15 pilot rows are the population rows with the smallest `sha256(id)`, so the choice is
deterministic and neither labeller picks it. Each labeller labels those 15 rows on their own, in
`labels-pilot-<a|b>.jsonl` in that directory, and does not read the other's file. Then one
of them, as the reconciler, reports:
- κ on `class`, with a bootstrap interval, computed without `generic` rows and over all rows;
- exact and same-artifact agreement on `prior`;
- each disagreement, with its source traced to a rubric rule or to a missing rule.

The bands are fixed now: κ ≥ 0.60 means the full population is labelled with this rubric. Below
0.60, the lead amends the rubric on the named disagreements and the pilot runs again on the
next 15 rows. {#pilot-body}

## Rules {#rules}

- Every live store is read-only to you. Use `scripts/rmx-master` read verbs and the read-only
  MCP tools. Work on copies only for any log (`recall-events.jsonl`).
- Commit nothing raw: no transcript text and no prompt text. Write only ids, anchors, counts,
  and one-sentence reasons in your own words.
- Never `find /`, never export `REFMATRIX_ROOT`, never push, never touch the dev tree.
- Work in your own littlebig clone of the dev tree's `master`, then run `./scripts/lint-gmd.sh`
  and reach zero errors.
- Report the sha and the counts. {#rules-body}
