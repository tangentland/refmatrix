---
gmd: "0.1"
id: exploration-prior-knowledge
title: "Exploration: what the author of each ch-bsd finding should have known (M7 reconciliation, Q92 = a)"
tags: [exploration, measurement, m-lane, ch-bsd, injection, labelling, kappa]
metadata:
  node_type: exploration
  status: in-progress
  created: 2026-11-25
---

# Exploration: prior knowledge behind ch-bsd findings (M7, reconciled) {#root}

**Date:** 2026-11-25
**Status:** Pre-registration (committed alone before κ, shares or the recall test are computed).
**Motivation:** The user (Q92 = a, L259): per ch-bsd finding, what could have been injected that
would have prevented it. Two labellers labelled the 51 closed BULLSHIT-level and GATE rows of
[[bsd-closed-findings]] independently under [[agent-brief-m7-prior-knowledge#labels]]; this is
the reconciler's step ([[agent-brief-m7-prior-knowledge#process]]). M8 reuses the rubric only if
κ is acceptable ([[plan-of-plans#rulings]], L260).

rel: implements -> [[agent-brief-m7-prior-knowledge#process]]
rel: depends-on -> [[bsd-closed-findings]]
rel: motivates -> [[plan-of-plans#rulings]]

## Inputs {#inputs}

- `labels-a.jsonl` from branch `m7-labels-a` at `f9b307f3`, and `labels-b.jsonl` from
  `m7-labels-b` at `18b00a94`, copied unchanged into
  `workflow/measurements/prior-knowledge-2026-11-25/`. 51 rows each, ids matching `CLOSED.md`.
- Seen before this pre-registration: the field shapes and each labeller's marginal counts (class,
  reach, confidence, prior kind; A's are also in its commit message). No row was compared across
  labellers.

{#inputs-list}

## Pre-registration {#prereg}

### Agreement on class {#prereg-kappa}

- **Primary κ:** Cohen's κ on `class` (4 categories) over all 51 rows as labelled. Interval:
  bootstrap over rows, 2,000 resamples, `random.Random("m7")`, percentile 95%. The full 4 × 4
  confusion matrix is reported.
- **Sensitivity rows** (each reported with its κ and interval, and how many rows change class):
  1. **Before-commit GATE rows removed:** drop every row where either labeller cites a
     `claude#before-commit` anchor with class `check-gap` and confidence `low` (the union of A's
     and B's sets).
  2. **Index-line injection not counted:** both labellers counted the harness's start-of-agent
     attachment (CLAUDE.md and the MEMORY.md index) as `injected`, which the brief scopes to "a
     hook delivered it". (2a) Rows with `reach: injected` and `prior_kind: memory` (reached only
     through a MEMORY.md index line) are recoded `reach: not-reached`, `class: retrieval-miss`.
     (2b) Additionally, rows with `reach: injected` and `prior_kind: claude-md` are recoded the
     same way unless the class is `novel`.
  3. **A's `alt` field not used:** A's 4 rows carrying `alt` named the reach of a later artifact.
     Under the brief, `reach` belongs to `prior`; those rows are recoded `reach: not-reached`,
     `class: retrieval-miss`.
  4. **Brief-literal:** 2b and 3 applied together, with 1's rows removed.

{#prereg-kappa-list}

### Bands: is the rubric fit for M8? {#prereg-bands}

On the primary κ:

| κ (point) and lower bound | verdict | action for M8 |
|---|---|---|
| κ ≥ 0.60 and lower bound ≥ 0.40 | **acceptable** | M8 reuses the rubric, with the beyond-brief rules that moved rows written into it |
| 0.40 ≤ κ < 0.60, or κ ≥ 0.60 with lower bound < 0.40 | **conditional** | fix the rubric on the named sources of disagreement first; M8 runs two labellers on a 15-row pilot and needs κ ≥ 0.60 on it before labelling the rest |
| κ < 0.40 | **not acceptable** | the rubric is rewritten and M7 re-labelled before M8 starts |

If a sensitivity row's κ lands in a higher band than the primary, the rule it removes is named as
the fix (that rule is the disagreement). {#prereg-bands-note}

### Agreement on prior {#prereg-prior}

Exact: the two `prior` strings are equal after lower-casing. Same-artifact: the doc ids (before
`#`) are equal after lower-casing and treating `_` and `-` alike. Reported over all 51 rows and
over the rows where neither says `none`.

### Class shares {#prereg-shares}

Over the rows where both labellers give the same class: the share of each class, Wilson 95%.
Also reported under sensitivity 4.

### Recall test {#prereg-recall}

For every row both label `retrieval-miss`: the brief of the work the finding was about (the
report names it; a row whose brief cannot be found is counted and excluded). Query = the first 300
whitespace-separated words of the brief's body (after the frontmatter). Run
`scripts/rmx-master memory recall "<query>" --k 10` and `scripts/rmx-master context "<query>"`
(read verbs, against today's dev store). **Returned** = the output contains the prior: for a
bug-registry prior its `bug-NNN`; otherwise its doc id (`_`/`-` alike, case-insensitive). Tested
against each labeller's prior; the row counts as returned when either labeller's prior is.
Primary: `memory recall --k 10`, share with Wilson 95%. `context` is reported beside it, with the
caveat that it also searches docs, where later reports may cite the prior. The share is the
estimate of what agent-start context (I1.g) would have prevented. {#prereg-recall-note}

Script: `workflow/measurements/prior-knowledge-2026-11-25/reconcile.py`. Nothing raw is
committed: no brief text, no command output; ids, anchors and counts only.
