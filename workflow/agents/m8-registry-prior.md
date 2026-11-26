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

**Added after the pilot (2026-11-26).** The pilot passed: κ on `class` was 0.885, with 14
of 15 rows agreeing (bug-286 the only split). These three rules write down the choices both
labellers made independently where the rubric was silent; they do not change any pilot
label. {#rubric-added}

- **R4: a lead-authored row whose reach cannot be shown.** No transcript exists from before
  2026-10-19, `recall-events.jsonl` starts on 2026-10-20, and no `MEMORY.md` snapshot survives
  from before 2026-11-10. When the lead wrote the defect and the prior's reach cannot be
  shown, label it `reach: unknown-transcript`, `class: check-gap`. M7's "or the author was
  the lead" clause wins over R1. {#r4}
- **R5: a subagent author whose transcript is gone.** Read the brief and the agent definition
  that applied at that date. If neither carries the prior, label it
  `reach: unknown-transcript`, `class: retrieval-miss`. If either does, label it
  `reach: brief|definition`, `class: salience-miss`. {#r5}
- **R6: who wrote it, when no transcript exists.** The author is a subagent when the commit
  message, its branch name, or an `implementation_summaries/` file names an agent role,
  brief or RED/GREEN step. Otherwise the author is the lead. {#r6}

**Added after the full run's overlap (2026-11-26).** On the 20 overlap rows κ was 0.394, with
6 of 20 rows disagreeing (048, 150, 171, 211, 292, 327). Every disagreement falls in a gap
one of the labellers named. These rules close those gaps. Each labeller re-labels the rows in
their own half that these rules change, then both label the 20 rows that come next in
sha256 order after the first overlap. The reconciler reports both κs: the first overlap
re-scored under R7-R11, and the second overlap. The lead runs no further amendment round:
whatever band the second overlap lands in is reported as the result, and the class shares
carry its interval. {#rubric-added-2}

- **R7: a lead-authored row with a prior is `check-gap`, whatever reach is shown** (A's
  convention; M7's "or the author was the lead"). The lead holds `CLAUDE.md`, the index and
  the registry, so for the lead the gap is enforcement, not delivery. `reach` still records
  what the evidence shows. {#r7}
- **R8: what "covers" means.** A prior covers the defect when a reader applying it literally
  to the defective change would have flagged that change. A rule that names the defect's
  class covers it (for example, "no silent failure on a memory path" for an uncounted
  `except` on a memory path). An analogy from another mechanism or domain does not cover it:
  label that row `prior: none`. {#r8}
- **R9: the task's own spec or brief as the prior.** When the defect breaks a requirement
  written in the authoring task's own spec or brief, the prior is that anchor,
  `reach: brief`, `class: salience-miss`, unless R7 makes it `check-gap`. {#r9}
- **R10: which commit is the defect's.** It is the commit the row's root cause names. When
  the root cause is a later fix that missed a sibling site, it is that fix commit (bug-048's
  case); otherwise it is the original code. {#r10}
- **R11: R3's scope, and bundled rows.** A rule counts as `generic` only when no item in it
  names this defect's mechanism. A checklist item that names the mechanism (for example,
  "GMD lint" for a dangling link) is a specific prior. When one row records several defects,
  label the first one its root cause names. {#r11}

## Full run {#full-run}

The population is labeller A's `population.tsv` (`284df3c2`, 204 rows). Each labeller labels
half of it: A takes the rows whose `sha256(id)` has an even last hex digit, B the odd. Both
also label the 20 rows that come next after the pilot in sha256 order, as a drift check:
κ is reported on those 20, and the pilot's 15 labels carry over unchanged. Files:
`labels-full-<a|b>.jsonl`. When both are done, A reconciles:
- the overlap κ;
- the class shares with Wilson intervals over all labelled rows;
- the family grouping of root causes;
- the read-the-registry-first test (whether a later sibling row repeats an earlier row's
  root cause);
- the forward-column proposal for `workflow/bug_registry.md` and
  `.claude/rules/bug-registry.md`.

All of it goes in `docs/architecture/explorations/registry-prior.md` (GMD). The registry
and the rules file are not edited by the labellers; the lead does that as one small fix.
{#full-run-body}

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
