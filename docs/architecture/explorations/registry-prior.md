---
gmd: "0.1"
id: exploration-registry-prior
title: "Exploration: what the author of each bug-registry defect should have known (M8 reconciliation)"
tags: [exploration, measurement, m-lane, bug-registry, prior-knowledge, labelling, kappa]
metadata:
  node_type: exploration
  status: provisional
  created: 2026-11-26
---

# Exploration: prior knowledge behind bug-registry defects (M8, reconciled) {#root}

**Date:** 2026-11-26
**Status:** Reconciled, provisional until reviewed.
**Motivation:** POP queue row M8 (Q93 = a, L260): review the bug registry the way M7 reviewed
ch-bsd findings. For each defect, what was already written down before the commit that
introduced it, did it reach the author, and what kind of miss was it. Two labellers worked
independently under [[agent-brief-m8-registry-prior#rubric]]; this is labeller A's
reconciliation ([[agent-brief-m8-registry-prior#full-run]]). {#motivation}

rel: implements -> [[agent-brief-m8-registry-prior#full-run]]
rel: depends-on -> [[agent-brief-m8-registry-prior#rubric]]
rel: depends-on -> [[agent-brief-m8-registry-prior#rubric-added-2]]
rel: derives-from -> [[exploration-prior-knowledge#results]]
rel: evidence-for -> [[bug_registry#registry]]

## Headline {#headline}

- **Two thirds of registry defects were new.** 138 of 204 rows (0.68, Wilson [0.61, 0.74]) had
  no earlier artifact that covered them. M7 found the opposite for ch-bsd findings (89% had a
  prior): an audit finds what the project already knew; the registry mostly records what it
  learned for the first time.
- **When a prior existed, the main gap is enforcement, not delivery.** Of the 66 rows with a
  prior, 40 are `check-gap`: almost all written by the lead, who holds the memory, `CLAUDE.md`
  and the registry (R7). Only 11 are `retrieval-miss`, all by subagents.
- **The read-the-registry rule fired and did not help.** 10 rows have an earlier registry row
  as their earliest prior; 8 of those 10 defects were introduced BY a fix commit, so the rule
  "read the registry before fixing" applied and the sibling still shipped. A registry search by
  the files the author was editing ranks the sibling in the top 5 for 3 of 10; a search by the
  mechanism, for 6 of 10.
- **Agreement is moderate, not good.** The second overlap, the result by the brief's ruling,
  has κ = 0.52 on `class` (interval [0.00, 1.00] on 20 rows, 3 non-novel): the **conditional**
  band. Pooled over all 55 double-labelled rows κ = 0.58 [0.35, 0.78]. Nearly every
  disagreement is whether a prior **covers** the defect at all (R8), not which class a covered
  defect gets. The shares below carry that uncertainty. {#headline-list}

## Inputs {#inputs}

All in `workflow/measurements/registry-prior-2026-11-26/`:

- `population.tsv` (`284df3c2`): 204 rows, every registry row with `Seen` ≥ 2 or added on or
  after 2026-10-20. Six rows were added inside merge commits and dated with `git log -m`.
- Labeller A: `labels-pilot-a.jsonl` (15; labels as first committed, `author` and
  `author_role` added to match B's), `labels-full-a.jsonl` (110: the even-digit half, both
  overlaps, and two rows re-scored under R9, at `12bf249b`).
- Labeller B: `labels-pilot-b.jsonl`, `labels-full-b.jsonl` (131: B's odd half with the 11
  odd pilot rows re-scored, both overlaps) and `relabel-b.tsv` (the 24 rows R7-R11 changed),
  copied unchanged from `m8-pilot-b` at `72dac932` (`25bc60a5` plus the `author` /
  `author_role` fields; no label changed). A read none of B's labels before B reported each
  round done.
- Scoring: the pilot κ uses the two pilot files as first labelled. Everything else uses a
  re-scored row from a `labels-full-*` file where one exists (B's 11 pilot rows; A's bug-262),
  else the pilot label. bug-141 is lead-authored in B's pilot file and subagent-authored in
  B's full file (its R10 re-score dates the defect from bug-109's fix); the full file's label
  is used.
- `reconcile.py` was committed (`77fd1f57`) before B's labels were read and amended after for
  the second overlap and two fixes (a NaN sort in the bootstrap, B's `defect_commit` field);
  `run-output-reconcile.txt` is its output. {#inputs-list}

Rubric: M7's labels ([[agent-brief-m7-prior-knowledge#labels]]) plus R1-R3, R4-R6 after the
pilot, R7-R11 after the first overlap. Rows: the owner labels its half (A even last hex digit
of `sha256(id)`, B odd); both label the 15 pilot rows, the 20 rows after them (overlap 1) and
the 20 after those (overlap 2). {#inputs-rubric}

## Agreement {#agreement}

Cohen's κ on `class`; percentile bootstrap over rows, 2,000 resamples, `random.Random("m8")`,
resamples with one class only dropped (overlap 2: 10 dropped). {#agreement-method}

| set | n | raw | κ (all rows) | κ (no `generic`) | prior exists vs novel κ |
|---|---|---|---|---|---|
| pilot (R1-R3) | 15 | 14/15 | 0.885 [0.615, 1.000] | 0.885 | — |
| overlap 1, first scoring (lead) | 20 | 14/20 | 0.394 | — | — |
| overlap 1, re-scored under R7-R11 | 20 | 13/20 | 0.320 [-0.065, 0.672] | 0.320 | 0.348 [-0.100, 0.706] |
| **overlap 2 (the result)** | 20 | 17/20 | **0.520 [0.000, 1.000]** | 0.627 | 0.500 [0.000, 1.000] |
| pooled (all 55) | 55 | 44/55 | 0.583 [0.346, 0.776] | 0.610 [0.384, 0.812] | 0.577 [0.328, 0.784] |

{#agreement-table}

**Band.** On the bands M7 fixed ([[exploration-prior-knowledge#prereg-bands]]) overlap 2 is
**conditional** (0.40 ≤ κ < 0.60); the brief ruled no further amendment round, so this is the
result. Its interval is uninformative because 15 of the 20 rows are novel to both labellers;
the pooled κ is the better estimate of the rubric's reliability and sits in the same band.
{#agreement-band}

**Prior agreement (pooled).** Exact 38/55, same artifact 40/55, and 7 of the 12 rows where
both name a prior name the same artifact. Author (R6) agreement 50/55. {#agreement-prior}

**Re-scoring overlap 1 lowered κ (0.394 → 0.320).** R7-R11 settled the class rule for a lead
row with a prior, but both labellers then re-judged coverage under R8 and moved different rows
(A: bug-048 to check-gap via R10, bug-260 to salience-miss via R9; B: five rows, bug-297,
260, 213, 292 and 171, see `relabel-b.tsv`). The rules closed the class question and exposed the coverage question
underneath it. {#agreement-rescore}

### Disagreements and their source {#disagreements}

Eleven class disagreements over the 55 rows; eight are "a prior exists" against "novel".
Confusion (rows A, columns B; retrieval / salience / check-gap / novel): retrieval [2, 0, 0, 0];
salience [0, 2, 1, 1]; check-gap [0, 0, 7, 6]; novel [1, 1, 1, 33]. A finds a prior on 19 of
55 rows, B on 15. {#disagreements-matrix}

| row | A | B | source |
|---|---|---|---|
| bug-286 (pilot) | novel | retrieval-miss (plist-set impression) | R8: an analogy from another mechanism (A) vs covering (B) |
| bug-297 | check-gap, bug-155 read | novel | R8: does bug-155's HOME-derived memdir cover a new lane user's gate? |
| bug-292 | check-gap, family-list memory | novel | R8, and R1: does the index line state the lesson? |
| bug-171 | salience-miss, private-split memory | novel | R8: the mirror case (a client choice kept for good) |
| bug-150 | novel | check-gap, no-silent-failures | R8's "memory path" scope: is `rmx refine` one? |
| bug-165 | check-gap, save-state noise memory | novel | R11 within one root-cause sentence: the prior covers its second half |
| bug-176 | check-gap, quoted-line-sibling | novel | R10: a sibling fix named in the symptom, not in the root cause |
| bug-189 | check-gap, generic overlay line | novel | R3: A applies it; B never sets `generic` |
| bug-211 | salience-miss, read-identifiers memory, ch-bsd author | check-gap, `CLAUDE.md#before-commit`, lead | R6 (a ch-bsd report persisted by the lead: whose text?) and R2 (B's anchor is older) |
| bug-213 | novel, 26.2 GREEN | salience-miss, 26.4 spec | R10: which commit; R9 then follows from B's choice |
| bug-327 | check-gap, lead | novel, 3.6 test engineer | R6: who wrote it; then R7 or R8 |

{#disagreements-table}

**Missing rules, in order of rows moved:** (1) R8 is still a judgement: "applying it literally
would have flagged the change" splits labellers on mirror cases, scope words ("memory path")
and half-sentence coverage: 7 rows. (2) R6 for text a subagent wrote and the lead committed
(ch-bsd reports, specs): 2 rows. (3) R10 when the sibling fix is in the symptom cell or the
defect needs two commits: 2 rows. (4) R3: one labeller never applied it: 1 row. A sharper
R8 would need worked examples per family; we did not run another round to test one.
{#disagreements-rules}

### Open rubric points (no further amendment round) {#open-points}

The brief ruled out another round, so these stay open. They are where the next labeller will
split. B's six (from B's hand-off, 2026-11-26), then A's three, then two older gaps both
labellers hit. {#open-points-lead}

| # | from | rule | gap | rows |
|---|---|---|---|---|
| 1 | B | R8 | a prior naming the defect's class on a different code path or component: "names the class" covers, "an analogy from another mechanism" does not, and the line between them is not drawn | bug-186, 153, 306, 292, 297, 142, 250 |
| 2 | B | R9 | a spec statement that describes an outcome but does not forbid what the defect did: is it a requirement the defect broke? | bug-184, 228 (B: salience-miss via the 21.1 spec; A: retrieval-miss) |
| 3 | B | R9 vs R2 | "the prior is that anchor" against "the earliest artifact" when an earlier memory also covers the defect | bug-158 (B let R9's spec anchor win) |
| 4 | B | R10 | the root cause names old code and a later change only triggered or exposed it, without being a fix that missed a sibling | bug-176, 013, 081, 174, 212 (B: old code); bug-141 (B: bug-109's fix) |
| 5 | B | R6 | a commit message names an auditor's remedy round ("ch-bsd r1 remedy"): an agent role, but not the code's author | bug-130, 215, 293 (no class depends on it) |
| 6 | B | R9 | the anchor's form when the brief exists only in an agent transcript, not as a repo file | bug-285 (B cited the registry row the brief invokes) |
| 7 | A | R10 | the "later fix that missed a sibling" is named in the symptom cell, not the root-cause cell | bug-176 (A: the fix; B: old code) |
| 8 | A | R10 | the root cause names a latent condition that a later caller first exposes | bug-235 |
| 9 | A | R10 | the defect needs two mechanisms to interact: which commit is the defect's | bug-264, 204 |
| 10 | both | none | the cause is unmeasured, or the defect has no commit (user config, an uncommitted draft, fleet repos) | bug-316, 229, 317, 219, 180, 183, 249, 214, 252, 328 |
| 11 | B | R1/R5 | code or a docstring the author read that cites the prior: does that count as reach? | bug-199, 158 |

{#open-points-table}

Points 2 and 7 each explain an overlap disagreement or a pilot prior split directly; point 1
is the R8 gap that drives most of the pooled disagreements ([[#disagreements-rules]]).
{#open-points-note}

## Class shares {#shares}

One label per row, the owner's (pilot rows: the R7-R11 re-score where one exists, else the
pilot label). Wilson 95% intervals. {#shares-method}

| class | rows | share | interval |
|---|---|---|---|
| novel | 138 | 0.676 | [0.610, 0.737] |
| check-gap | 40 | 0.196 | [0.147, 0.256] |
| salience-miss | 15 | 0.074 | [0.045, 0.118] |
| retrieval-miss | 11 | 0.054 | [0.030, 0.094] |

{#shares-table}

**Their uncertainty is wider than Wilson's.** The Wilson interval is sampling error only. The
labellers differ systematically on "a prior exists": on the 55 shared rows A finds one on 0.35,
B on 0.27. Each labelled half the population, so the pooled share (0.32, [0.26, 0.39]) is a
midpoint; read the not-novel share as roughly 0.25-0.40, and every non-novel class share as
carrying overlap 2's κ of 0.52. {#shares-caveat}

**By author (R6), Wilson 95%.**

| author | rows | novel | check-gap | salience-miss | retrieval-miss |
|---|---|---|---|---|---|
| lead | 151 | 113, 0.75 [0.67, 0.81] | 38, 0.25 [0.19, 0.33] | 0 [0.00, 0.03] | 0 [0.00, 0.03] |
| subagent | 53 | 25, 0.47 [0.34, 0.60] | 2, 0.04 [0.01, 0.13] | 15, 0.28 [0.18, 0.42] | 11, 0.21 [0.12, 0.34] |

{#shares-author-table}

Subagent rows are where delivery matters: about half had a prior, and 11 of 53 had one that
never reached them (R5), the population agent-start context (I1.g) is meant to reach; 15 more
had it in hand (brief, definition, attachment) and still made the defect. For the lead, R7
makes every prior a `check-gap` by rule, so lead rows cannot show a delivery miss in this
design: a quarter of the lead's defects were already known and unenforced.
{#shares-author}

**Prior kinds** for the 66 rows with a prior: memory 21, impression 19, spec 10, registry row 10,
`CLAUDE.md` 5, rule 1. Most cited: `feedback_no_silent_failures` (7 rows),
`impression_bsd_cost_measured_idle` (5), `CLAUDE.md` anchors (4), the 21.1 spec (3).
{#shares-kinds}

## Families of root causes {#families}

Assigned mechanically from each row's Tags cell, first match in a fixed order (silent-failure,
test-isolation, budget-latency, daemon-concurrency, graph-consistency, generated-config,
retrieval-ranking, memory-session, docs-process; `reconcile.py` `FAMILIES`). No labeller judged
the family. {#families-method}

| family | rows | prior exists | interval | check-gap | salience | retrieval | novel |
|---|---|---|---|---|---|---|---|
| test-isolation | 42 | 15 | [0.23, 0.51] | 9 | 2 | 4 | 27 |
| graph-consistency | 35 | 8 | [0.12, 0.39] | 3 | 3 | 2 | 27 |
| silent-failure | 25 | 12 | [0.30, 0.67] | 11 | 1 | 0 | 13 |
| generated-config | 22 | 7 | [0.16, 0.53] | 4 | 2 | 1 | 15 |
| budget-latency | 20 | 4 | [0.08, 0.42] | 4 | 0 | 0 | 16 |
| daemon-concurrency | 18 | 8 | [0.25, 0.66] | 3 | 3 | 2 | 10 |
| retrieval-ranking | 13 | 3 | [0.08, 0.50] | 2 | 1 | 0 | 10 |
| other | 13 | 1 | [0.01, 0.33] | 0 | 1 | 0 | 12 |
| memory-session | 9 | 3 | [0.12, 0.65] | 1 | 0 | 2 | 6 |
| docs-process | 7 | 5 | [0.36, 0.92] | 3 | 2 | 0 | 2 |

{#families-table}

- **Silent failure is the one family where the knowledge was mostly there and unenforced:**
  11 of its 12 covered rows are check-gap, and 6 of the 12 cite the same 2026-05-27 rule
  (`feedback_no_silent_failures`, 7 rows overall). A mechanical
  guard (a scan for broad `except` / masked exits on memory paths, with a counted allow-list)
  addresses the largest single block of check-gap rows. {#families-silent}
- **Test isolation is the largest family** and the one with the most retrieval misses (4):
  budgets asserted against live daemons, cold model workers, swapped module state. Its priors
  are impressions about measuring under load, which a test author rarely reaches.
  {#families-tests}
- **Graph consistency is mostly new** (27 of 35 novel): replay, evidence and block-node defects
  arise from mechanisms written down only after they broke. {#families-graph}

## Read-the-registry-first test {#sibling}

Question: does a later row repeat an earlier row's root cause, and would reading the registry
have caught it? {#sibling-question}

- **Siblings exist but are few.** 10 of 204 rows (0.05, [0.03, 0.09]) have an earlier registry
  row as their earliest prior; 36 labels name some earlier bug row anywhere (prior or `why`).
- **The rule as written applied and did not prevent them.** `.claude/rules/bug-registry.md`
  says to read the registry BEFORE fixing. In 8 of the 10 the defect-introducing commit was
  itself a fix (subject names a fix, remedy, fold, GREEN step or bug id), so the rule was in
  force when the sibling shipped.
- **Search by file misses; search by mechanism finds.** A TF-IDF search over the registry rows
  numbered below the later row, queried with the later row's Files cell (what the author knew
  while editing), ranks the sibling in the top 5 for 3 of 10 ([0.11, 0.60]). Queried with the
  later row's root-cause cell (an upper bound: the author already knows the mechanism), 6 of 10
  ([0.31, 0.83]). Siblings share a mechanism, not a file (bug-297 ← bug-155, bug-296 ← bug-284,
  bug-190 ← bug-014 all miss by file and hit by mechanism). {#sibling-list}

## Forward-column proposal {#forward}

For the lead's one small fix to `workflow/bug_registry.md` and `.claude/rules/bug-registry.md`
(labellers edit neither). Each column is aimed at a finding above. {#forward-lead}

1. **`Family`** (fixed vocabulary: the ten names in [[#families]]). Siblings share a
   mechanism, not a file ([[#sibling]]); a family column makes "read the rows of this family" a
   one-line filter, and lets the registry be read by mechanism at write time. {#forward-family}
2. **`Prior`**: `<anchor> / <reach> / <class>`, or `none / n/a / novel`, filled when the row is
   logged, under this rubric (R1-R11). The writer knows the author and the session; a
   labeller weeks later does not (29 of 66 covered rows here are `unknown-transcript`). It makes
   M8 a running count instead of a study. {#forward-prior}
3. **`Guard`**: the check that now enforces the lesson (test id, lint rule, hook), or
   `prose-only`. A `check-gap` row with `prose-only` is an open item: 40 rows are check-gap
   and the prior-to-check conversion is the lever for them. {#forward-guard}

Rule changes in `.claude/rules/bug-registry.md`: {#forward-rules}

- Before **writing** a change, not only before fixing: search the registry for the change's
  mechanism and family (`rmx memory search` / `rmx grep` on the family and the root-cause
  words), not for the file names. The 8 fix-commit siblings show the "before fixing" trigger
  fires too late or on the wrong query.
- When logging a row: fill `Family`, `Prior` and `Guard`; a `check-gap` row names its guard or
  says `prose-only`, and a second row in the same family with `prose-only` is escalated to a
  guard task.

{#forward-rules-body}

## Deviations and limits {#limits}

- **No pre-registration document.** The method lived in `reconcile.py`, committed before B's
  labels were read (`77fd1f57`); the pooled κ, the binary κ and the second overlap were added
  after the first overlap's κ was known (from the lead). {#limits-prereg}
- **Four labelling passes for A.** A's 98-row half was labelled in four parallel passes from
  one context; their class conventions were harmonised by one rule before commit (`c84ba1b3`),
  which R7 later wrote down. {#limits-passes}
- **bug-262 judged under R9 after B's hand-off note** (not B's labels): B named the bug-216
  spec's R13 as possibly covering pilot bug-262. A read the spec at the defect commit
  `87b2ec3c`: R13 requires the clear and pending-ref events on BOTH replay paths, naming
  `_apply_event_body`, and the commit removed them from that path on decision d9bu while the
  spec still said both. Decision: R9 applies; prior
  `task-bug216-rule-docs-in-graph#r13`, reach `brief`, `salience-miss` (author green-216 per
  its GREEN step), for bug-262 and its overlap twin bug-260 (`12bf249b`). The pilot label
  (novel) stays in `labels-pilot-a.jsonl`; the re-score is in `labels-full-a.jsonl`. This
  raises overlap-1 agreement by one row (bug-260). {#limits-r9}
- **Reach is mostly unknowable before 2026-10-20.** No transcript, no recall-events and no
  index snapshot exist; R4/R5 decide those rows by rule. {#limits-reach}
- **Families are tag-derived**, so a row tagged loosely lands in `other` (13 rows) or in an
  earlier family in the order. {#limits-families}
- **The sibling test's fix-commit check** reads the first sha in A's `why` or B's
  `defect_commit` and classifies by commit subject. {#limits-sibling}
