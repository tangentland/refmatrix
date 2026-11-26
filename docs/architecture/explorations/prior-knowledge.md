---
gmd: "0.1"
id: exploration-prior-knowledge
title: "Exploration: what the author of each ch-bsd finding should have known (M7 reconciliation, Q92 = a)"
tags: [exploration, measurement, m-lane, ch-bsd, injection, labelling, kappa]
metadata:
  node_type: exploration
  status: provisional
  created: 2026-11-25
---

# Exploration: prior knowledge behind ch-bsd findings (M7, reconciled) {#root}

**Date:** 2026-11-25
**Status:** Reconciled, provisional until reviewed. The pre-registration ([[#prereg]]) was
committed alone at `908b2865` before κ, the shares or the recall test were computed.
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

## Results {#results}

Scripts `reconcile.py` and `recall_probe.py`; outputs `run-output-reconcile.txt` and
`run-output-recall.txt`, all in `workflow/measurements/prior-knowledge-2026-11-25/`. Run
2026-11-25. {#results-note}

| item | result, 95% interval | band / reading |
|---|---|---|
| 1. κ on `class`, 51 rows | **0.620 [0.445, 0.775]**; 37 of 51 agree (0.725) | **acceptable** for M8 (κ ≥ 0.60, lower bound ≥ 0.40), with the caveats in [[#sources]] |
| 2. `prior` agreement | exact 28/51 = 0.549 [0.414, 0.677]; same artifact 36/51 = 0.706 [0.570, 0.813]; with neither `none` (n 40): exact 0.600, same artifact 0.800 [0.652, 0.895] | 32 of the 37 class-agreed rows also agree on the artifact |
| 3. class shares, 37 agreed rows | retrieval-miss 13 = 0.351 [0.218, 0.512]; salience-miss 7 = 0.189 [0.095, 0.342]; check-gap 13 = 0.351 [0.218, 0.512]; novel 4 = 0.108 [0.043, 0.247] | brief-literal (sensitivity 4, 34 agreed of 43): retrieval-miss 27 = 0.794 [0.632, 0.897], salience 3, check-gap 0, novel 4 |
| 4. disagreements | 14 rows, listed in [[#disagreements]] | 4 of them are A's `alt` rows |
| 5. recall test, 13 agreed retrieval-misses | `memory recall --k 10` on the author's brief returns either labeller's prior for **3/13 = 0.23 [0.08, 0.50]** (A's prior 1, B's 3); `context` 1/13 = 0.08 [0.01, 0.33] | the estimate of what agent-start context (I1.g) would have prevented, on these rows |

{#results-table}

### Confusion matrix {#confusion}

Rows = labeller A, columns = labeller B.

| A \ B | retrieval-miss | salience-miss | check-gap | novel | A total |
|---|---|---|---|---|---|
| retrieval-miss | **13** | 1 | 2 | 1 | 17 |
| salience-miss | 0 | **7** | 0 | 3 | 10 |
| check-gap | 4 | 0 | **13** | 1 | 18 |
| novel | 1 | 1 | 0 | **4** | 6 |
| B total | 18 | 9 | 15 | 9 | 51 |

{#confusion-table}

### The beyond-brief rules, and what each does to κ {#sources}

| source | rows it moves | κ without it | reading |
|---|---|---|---|
| none (primary) | — | 0.620 [0.445, 0.775] | acceptable |
| 1. GATE rows citing `claude#before-commit` as check-gap, low confidence (pre-registered) | A 8, B 0; union 8 removed | 0.547 [0.346, 0.724] | conditional |
| 1''. the same at any confidence (the lead's description) | A 10, B 11 (both 10); union 11 removed | 0.542 [0.332, 0.728] | conditional |
| 2a. MEMORY.md index-line injection not counted | A 5, B 6 recoded to retrieval-miss | 0.594 [0.405, 0.751] | conditional |
| 2b. … nor the CLAUDE.md attachment | A 17, B 19 recoded | 0.474 [0.262, 0.666] | conditional |
| 3. A's `alt` not used | A 4 recoded; all 4 were disagreements | 0.727 [0.571, 0.864] | acceptable |
| 4. brief-literal (2b + 3, 1's rows removed), n 43 | — | 0.570 [0.345, 0.775] | conditional |

{#sources-table}

- **Before-commit rows.** They are agreements by a shared convention, not by independent
  judgement: both cite the same anchor on the same GATE rows. A marks them low confidence and B
  medium, so the lead's "B has 12 at low confidence" does not match B's file (11 rows, all
  medium). Without them κ is 0.54-0.55: on the substantive rows the rubric is conditional.
- **Injected.** Counting the harness's start-of-agent attachment as `injected` moves 17 of A's
  and 19 of B's rows out of retrieval-miss. Dropping only the index-line route moves κ little
  (0.594); dropping the CLAUDE.md attachment too lowers it to 0.474. It also decides the class
  shares: as labelled, retrieval-miss is 0.35 of agreed rows; brief-literal, 0.79.
- **`alt`.** A's four `alt` rows name the reach of a later artifact, which makes them check-gap;
  B labels the earliest artifact, not reached, retrieval-miss. Dropping `alt` resolves all four.
- **Verdict.** The primary κ meets the pre-registered "acceptable" band, so M8 may reuse the
  rubric. It must write three rules in first: (a) whether the start-of-agent attachment counts as
  `injected` (it decides the shares), (b) `reach` belongs to `prior`, the earliest artifact, so
  no `alt`, and (c) how a GATE with no specific earlier lesson is labelled (the convention carries
  10 of the 37 agreements). No sensitivity row lands in a higher band than the primary.

{#sources-list}

### Disagreements {#disagreements}

`id`: A class / reach / prior → B class / reach / prior.

- `315-r1-S1`: salience-miss / brief / `task-31.5-scan-prompt-block-measure#r0-6-list` → novel / n/a / none
- `315-r1-S2`: retrieval-miss / not-reached / `bsd-pattern-sibling-render-path#rule` → novel / n/a / none
- `315-r1-S3`: retrieval-miss / not-reached / `impression_bsd_arbiter_cannot_see_mechanism#root` → salience-miss / read / `feedback_clean_corpus_hides_a_dead_gate#rule`
- `31a-spec-r1-B3`: retrieval-miss / not-reached / `impression_bsd_registry_row_deferral#rule` → check-gap / read / `impression_bsd_registry_row_deferral#apply`
- `b300-r1-b-1`: novel / n/a / none → salience-miss / injected (memory index line) / `feedback_check_the_sibling_condition#rule`
- `b318-r1-B2`: novel / n/a / none → retrieval-miss / unknown-transcript / `impression_bsd_ledger_2026_11_11_13#imp-fail-closed-covers-every-call`
- `c2-r1-g-1`: retrieval-miss / not-reached / `bsd-impressions#imp-unpinned-defensive-guard` → check-gap / injected / `claude#before-commit`
- `cah-cl-s-3`: check-gap / definition (A `alt`) / `impression_bsd_verb_bound_twin_bypass#root` → retrieval-miss / not-reached / `impression_bsd_verb_bound_twin_bypass#how`
- `cah-r1-b-3`: salience-miss / brief / `task-compaction-as-handoff#r3b` → novel / n/a / none
- `i1b1-r1-b-1`: check-gap / definition (A `alt`) / `impression_bsd_json_format_drops_the_payload#root` → retrieval-miss / not-reached / `impression_bsd_faked_wire_field#lead`
- `s1-r1-b-2`: check-gap / brief (A `alt`) / `impression_bsd_registry_row_deferral#rule` → retrieval-miss / not-reached / `impression_bsd_registry_row_deferral#apply`
- `scanorder-r1-S3`: check-gap / not-reached / `impression_bsd_renderer_destroys_payload#rule` → novel / n/a / none
- `t04-r1-B1`: check-gap / brief (A `alt`) / `impression_bsd_registry_row_deferral#rule` → retrieval-miss / not-reached / `impression_bsd_registry_row_deferral#apply`
- `t05-cl-b-1-r2`: salience-miss / read / `task-26.6-compile-subject-hygiene#rm-one-corpus` → novel / n/a / none

Seven of the 14 are prior-or-none splits: one labeller found a covering artifact, the other
none. Four are `alt`. The other three (`315-r1-S3`, `31a-spec-r1-B3`, `c2-r1-g-1`) are reach or
artifact judgements on the same row. {#disagreements-note}

### Recall test {#recall}

The 13 rows both label retrieval-miss: `294a-r1-b-1`, `294a-r1-s-1`, `315-r1-S4`,
`31a-spec-r1-B2`, `31b-spec-r1-B1`, `31b-spec-r1-B2`, `b318-r1-B1`, `cah-r1-b-1`, `cah-r1-b-2`,
`t02-r1-B1`, `t02-r1-B2`, `t03-r1-B1`, `t08-r1-S2`. {#recall-rows}

- **Briefs.** The reports name the range and clone but not the brief, so each author's brief is
  the lead's Agent-call prompt to it (read from a copy of the transcripts, never committed; 12
  authors) or its `workflow/agents/<name>.md` (`fix-handoff`). Rows with a RED and a GREEN author
  were tested with both briefs; the row counts once. All 13 rows had a brief.
- **Returned by `memory recall --k 10`:** `31a-spec-r1-B2` (both labellers' prior),
  `31b-spec-r1-B2` and `t02-r1-B2` (B's prior, `impression_bsd_registry_row_deferral`). All three
  are the same deferral impression. **`context`:** `t03-r1-B1` only (B's prior).
- **Positive control.** Querying each of three priors' own topic returns the two memory priors by
  `memory recall` and all three by `context`. A bug-registry row (`bug-103`) is reachable only by
  `context`, never by `memory recall`. Three of the 13 rows have a bug-row prior for A.
- **Caveat.** `context` also searches docs, where later reports cite these priors; it found fewer
  than `memory recall` anyway.

{#recall-list}

## Deviations and limits {#deviations}

- The before-commit sensitivity was pre-registered at low confidence. The lead's description and
  B's file differ (B labels medium), so the any-confidence form is reported beside it.
- Briefs were located from the lead's Agent-call prompts, not the reports (which do not name
  them).
- The recall test ran today's store through `rmx-master` read verbs. Those verbs log their
  queries in the live store's own logs, as any lookup does. Nothing from a brief is in the repo.
- Not measured: why each labeller chose its prior (only its one-line reason is in the file), and
  whether a returned prior would have been read: a hit in a top-10 recall list is reach, not use.

{#deviations-list}
