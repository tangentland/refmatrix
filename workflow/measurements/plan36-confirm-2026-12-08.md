---
gmd: "0.1"
id: plan36-confirm-2026-12-08
title: "Plan 36's confirmation run on 89 replay rows: the split block beats the unscoped block at 4 KB (32 vs 17, p = 0.0059) and goes forward; the new rows alone 13 vs 9 (p = 0.39); scoping not supported"
tags: [measurement, context, plan-36, injection, replay, confirmation]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-08
---

# Does the split block hold up on rows it was not found on? {#root}

rel: implements -> [[agent-brief-rep-scope#amendments]]
rel: derives-from -> [[plan36-lexical-graph-2026-12-08]]
rel: derives-from -> [[plan36-scope-baseline-2026-12-08]]
rel: depends-on -> [[plan36-rows-ext-2026-12-08]]

**Question (the lead's A3, L615).** On 46 rows the split block SP reached 19 against B0's 8 at
4 KB (p = 0.0074), on the rows it was found on, and fails a correction
([[plan36-lexical-graph-2026-12-08#verdict]]). lbl-ext added 46 held-out rows blind to every
arm ([[plan36-rows-ext-2026-12-08]]); the lead's spot-check drops three. Does SP beat B0 on all
89, and on the 43 new rows? The pre-registration ([[#prereg]]) was committed at `363973e4`,
before any arm ran on a new row; the results follow it. {#question}

## Answer {#answer}

- **The split block goes forward under the pre-registered rule.** At 4 KB SP reaches 32 of 89
  rows and B0 17 (SP alone 21, B0 alone 6, p = 0.0059). On the 43 new rows SP reaches 13 and
  B0 9.
- **The new rows alone do not confirm it.** 13 against 9 is 8:4 discordant, p = 0.39. SP's
  margin fell from +11 of 46 rows to +4 of 43. Three of the 8 new rows SP reaches alone rest on
  `impression_bsd_registry_row_deferral`, the prior behind 3 of the original 13. The rule asked
  for a count on the new rows, not a test, so the decision passes. The evidence that the split
  generalises beyond the rows it was found on is weak.
- **Scoping is not supported.** S against B0 is 20 vs 11 at 2 KB (p = 0.035) and 24 vs 17 at
  4 KB (p = 0.17). Neither is rejected under Holm (bars 0.0083 and 0.0125), and no test in the
  secondary family is.

{#answer-list}

## Pre-registration {#prereg}

### Rows and inputs {#prereg-rows}

- **Rows:** the original 46 in-pool rows (`plan36-replay-2026-12-07/rows.tsv`) and lbl-ext's
  `rows-ext.tsv` without 680-B1, 0930-B1 and bug-681 ([[plan36-rows-ext-2026-12-08#lead-check]]):
  43 new rows, 89 in all. A row counts when an author joins and holds a pool prior at the cut,
  as `replay.py` decides. lbl-ext found every kept row does; any that does not is reported and
  left out, and n is the rest.
- **Subsets** by lbl-ext's source column:
  - **new**: the 43;
  - **no RL**: without `BSD-RL` and `FWD-RL`, 67;
  - **strict**: also without `M7-ADJ`, 59.
- **Gists:** `prior_gists.tsv` and `prior_gists-ext.tsv`; the original gist wins a shared key.
  The harness applies a prior's gist to that item in every block, so a new prior's hand gist can
  change bytes in an original row's block. The 46 original rows are reported against their
  published reach.
- **Prompts:** re-extracted 2026-12-08 by `extract_prompts.py` (1,014 calls, 645 keys). All 40
  new authors resolve, and no original author's first call moved. The memory copy and the store
  copy are the ones the 46-row runs used (2026-12-08).

{#prereg-rows-list}

### Arms, unchanged {#prereg-arms}

B0, S, R1u, SP (S's half and R1u's half), SPu, G1, L, H, L-file and H-file, exactly as defined
and run in [[plan36-scope-baseline-2026-12-08#prereg]] (with its addendum
[[plan36-scope-baseline-2026-12-08#prereg-a1]]) and [[plan36-lexical-graph-2026-12-08#prereg]]
(with its addendum [[plan36-lexical-graph-2026-12-08#prereg-file]]). No parameter changes. The scripts (`replay.py`,
`arms.py`, `graph.py`, `lexical.py`, `filegraph.py`) run unchanged. `confirm.py` only wraps
`replay.tsv` to add the new rows and gists, runs the stages, and reports the tests below.
Budgets are 1, 2 and 4 KB. {#prereg-arms-body}

- G1's map is rebuilt for the cue modules of all 89 rows, as A1 built it
  ([[plan36-scope-baseline-2026-12-08#prereg-a1]]). {#prereg-a1-ref}

### The tests {#prereg-tests}

Every test is a paired exact McNemar (two-sided binomial over the discordant rows). A test
passes when it is rejected **and** the first arm reaches more rows. {#prereg-tests-lead}

- **Primary, one test:** SP against B0 at 4 KB on all in-pool rows, p < 0.05.
- **Secondary, one family of 7, Holm at 0.05:**
  - SP against B0 at 2 KB;
  - S against B0 at 2 KB and at 4 KB;
  - R1u against B0 at 2 KB and at 4 KB;
  - SP against S at 4 KB;
  - SP against R1u at 4 KB.
- **Robustness, beside the primary, not tests of the decision:** the primary on no RL, on
  strict, on the new rows alone, and on the original 46.
- **Descriptive only, outside every test:** reach at 1, 2 and 4 KB, with Wilson 95% intervals,
  for B0, S, R1u, SP, SPu, G1, L, H, L-file and H-file on all in-pool rows and on the new rows.

{#prereg-tests-list}

### The decision {#prereg-decision}

- **The split block goes forward** only if the primary passes **and** SP reaches more rows than
  B0 on the 43 new rows (a count, not a test).
- **Scoping (S) is supported** only if S against B0 passes under Holm at 2 KB or at 4 KB.
- Both are said plainly, whichever way they fall.

{#prereg-decision-list}

### Known when writing {#prereg-known}

Every result on the 46 rows, and lbl-ext's doc (row ids, sources, priors, labels, the lead's
drops). No arm has been run on a new row. The prompt extract, the check that the new authors
resolve, and the merge of master `6ba0e5f4` touched no arm. One limit is stated in advance: the
name-matched file call graph (L-file, H-file, descriptive only) has a builtin-method hub,
`pagerank.py`'s `get`, `items` and `values`, which this run does not fix
([[plan36-lexical-graph-2026-12-08#file-hub-note]]). {#prereg-known-body}

## Results {#results}

Run outputs: `plan36-scope-baseline-2026-12-08/run-output-confirm-*.txt` (one per stage, and
the report). {#results-lead}

### Rows {#results-rows}

All 89 rows are in the pool: 46 original and 43 new, none left out. The subsets are no RL 67 and
strict 59; the classes are retrieval 46 and salience 43. The harness's self-checks hold on the
89 rows for every author and budget: S equals `replay.py`'s headline, G1 equals `replay.py`'s
graph-hop1 variant, and B0 and S equal `arms.py`'s in the graph, lexical and file-graph
stages. {#results-rows-body}

### Primary {#primary}

| test | SP | B0 | SP alone : B0 alone | p | result |
|---|---|---|---|---|---|
| SP vs B0, 4 KB, all 89 | 32 [0.27, 0.46] | 17 [0.12, 0.28] | 21 : 6 | 0.0059 | pass |

{#primary-table}

- **SP alone (21; new rows starred):** `0930-B3`, `311-r1-B1`, `31a-spec-r1-B2`,
  `31a-spec-r1-B3`\*, `31b-spec-r1-B2`, `b318-r1-B1`, bug-198, bug-199, bug-254, bug-413\*,
  bug-497\*, bug-577\*, bug-634, bug-644\*, bug-647\*, `cah-r1-b-1`, `cah-r1-b-2`,
  `h1c2-r1-B1`, `s1-r1-b-2`\*, `t02-r1-B2`, `t04-r1-B1`\*.
- **B0 alone (6):** `0930-B2`\*, `267e-B2`\*, `267e-B3`\*, `311r6-c-B1`\*, `cah-r1-s-2`,
  `t06-r1-b-2`.
- **Distinct priors:** SP's 21 rows rest on 15 priors (6 rows on
  `impression_bsd_registry_row_deferral`, 2 on `reference_claude_code_mod_probe_facts`), B0's 6
  on 6. Counted by prior, 15 : 6 gives p = 0.078. That count is post hoc and outside the rule.

{#primary-list}

### Secondary family, Holm at 0.05 {#secondary}

Ordered by p, as Holm steps. The first test is not rejected, so none is.

| test | first | second | first alone : second alone | p | Holm bar | result |
|---|---|---|---|---|---|---|
| SP vs R1u, 4 KB | 32 | 20 | 18 : 6 | 0.023 | 0.0071 | not rejected |
| S vs B0, 2 KB | 20 | 11 | 12 : 3 | 0.035 | 0.0083 | not rejected |
| SP vs S, 4 KB | 32 | 24 | 12 : 4 | 0.077 | 0.0100 | not rejected |
| S vs B0, 4 KB | 24 | 17 | 13 : 6 | 0.167 | 0.0125 | not rejected |
| SP vs B0, 2 KB | 15 | 11 | 7 : 3 | 0.344 | 0.0167 | not rejected |
| R1u vs B0, 4 KB | 20 | 17 | 19 : 16 | 0.736 | 0.0250 | not rejected |
| R1u vs B0, 2 KB | 12 | 11 | 12 : 11 | 1.000 | 0.0500 | not rejected |

{#secondary-table}

### Robustness: the primary on subsets {#robustness}

| subset | n | SP | B0 | SP alone : B0 alone | p |
|---|---|---|---|---|---|
| all | 89 | 32 | 17 | 21 : 6 | 0.0059 |
| no RL | 67 | 26 | 11 | 17 : 2 | 0.00073 |
| strict | 59 | 21 | 9 | 14 : 2 | 0.0042 |
| new rows | 43 | 13 | 9 | 8 : 4 | 0.388 |
| original 46 | 46 | 19 | 8 | 13 : 2 | 0.0074 |

{#robustness-table}

The relabelled rows (BSD-RL and FWD-RL, 22) hold 4 of B0's 6 rows and 4 of SP's 21, so the
margin grows without them. The new rows hold most of B0's wins (4 of 6). {#robustness-note}

### The 46 original rows under the combined inputs {#original-46}

Every arm reaches the published counts on the 46 rows except B0 at 1 and 2 KB: 2 and 5 against
the published 4 and 6 ([[plan36-scope-baseline-2026-12-08#results]]). B0 loses `315-r1-S4`
(two authors) and bug-278 at 1 KB, and bug-564 at 2 KB. In each block one item fewer fits (8 to
7 at 1 KB, 16 to 15 at 2 KB). Pool, strength, cut and prompt are unchanged for these rows. The
only input that changed is the gist file, so an item above the prior now carries a longer
`prior_gists-ext.tsv` gist, as [[#prereg-rows-list]] foresaw. At 4 KB B0 still reaches 8, and
the primary on the 46 rows is the published 19 vs 8 (p = 0.0074). {#original-46-body}

| arm | 1 KB | 2 KB | 4 KB |
|---|---|---|---|
| B0 | 2 (published 4) | 5 (published 6) | 8 |
| S | 4 | 11 | 13 |
| R1u | 3 | 8 | 13 |
| SP | 6 | 7 | 19 |
| SPu | 4 | 5 | 13 |
| G1 | 5 | 8 | 12 |
| L | 3 | 4 | 6 |
| H | 5 | 7 | 9 |
| L-file | 4 | 5 | 7 |
| H-file | 3 | 5 | 9 |

{#original-46-table}

### Descriptive reach, outside every test {#descriptive}

All 89 rows with Wilson 95% intervals; the new rows (of 43) at 1, 2 and 4 KB.

| arm | 1 KB | 2 KB | 4 KB | new rows 1 / 2 / 4 KB |
|---|---|---|---|---|
| B0 | 5 [0.02, 0.12] | 11 [0.07, 0.21] | 17 [0.12, 0.28] | 3 / 6 / 9 |
| S | 9 [0.05, 0.18] | 20 [0.15, 0.32] | 24 [0.19, 0.37] | 5 / 9 / 11 |
| R1u | 6 [0.03, 0.14] | 12 [0.08, 0.22] | 20 [0.15, 0.32] | 3 / 4 / 7 |
| SP | 11 [0.07, 0.21] | 15 [0.10, 0.26] | 32 [0.27, 0.46] | 5 / 8 / 13 |
| SPu | 7 [0.04, 0.15] | 11 [0.07, 0.21] | 23 [0.18, 0.36] | 3 / 6 / 10 |
| G1 | 6 [0.03, 0.14] | 15 [0.10, 0.26] | 25 [0.20, 0.38] | 1 / 7 / 13 |
| L | 5 [0.02, 0.12] | 8 [0.05, 0.17] | 11 [0.07, 0.21] | 2 / 4 / 5 |
| H | 6 [0.03, 0.14] | 12 [0.08, 0.22] | 15 [0.10, 0.26] | 1 / 5 / 6 |
| L-file | 7 [0.04, 0.15] | 9 [0.05, 0.18] | 12 [0.08, 0.22] | 3 / 4 / 5 |
| H-file | 7 [0.04, 0.15] | 11 [0.07, 0.21] | 17 [0.12, 0.28] | 4 / 6 / 8 |

{#descriptive-table}

- **SP's gain is at 4 KB only**, as on the 46 rows: at 2 KB each half holds about 1 KB and SP
  reaches 15, fewer than S alone (20).
- **G1 matches SP on the new rows at 4 KB** (13 each) and is second to SP on all 89 (25). It is
  descriptive here and was not tested.
- The stage outputs also print arms outside this pre-registration (S+M, S+D, G2, G2f, the
  lexical and file-graph sensitivities). They are not reported here.

{#descriptive-list}

## Decision {#decision}

- **The split block SP goes forward.** The primary passes (32 vs 17 of 89, p = 0.0059), and SP
  reaches more of the 43 new rows than B0 (13 vs 9).
- **Scoping (S) is not supported.** S against B0 is not rejected under Holm at 2 KB
  (p = 0.035, bar 0.0083) or at 4 KB (p = 0.167, bar 0.0125).

{#decision-list}

## What this can and cannot show {#limits}

- **The new rows alone are not significant.** 8 : 4, p = 0.39, and SP's per-row margin on them
  is about a third of its margin on the 46 rows. The pass rests mostly on the rows the split was
  found on (13 : 2 there).
- **Shared priors.** One prior, `impression_bsd_registry_row_deferral`, carries 6 of SP's 21
  rows, 3 of them new. Counted by prior, SP's lead is 15 : 6 (p = 0.078, post hoc). McNemar's
  independence assumption is generous here, as in
  [[plan36-lexical-graph-2026-12-08#limits-list]].
- **One labeller.** lbl-ext built every new row, its labels and the new gists, blind to the arms.
  The lead spot-checked the rows and dropped three. The RL rows are relabels under lbl-ext's
  rule. The primary holds without them (p = 0.00073) and on strict (p = 0.0042).
- **The gists were written knowing the row.** Each prior's gist was written by hand from the
  item and its row's why (rep-365's for the original priors, lbl-ext's for the new). An item
  that is no row's prior keeps M9's gist where M9 wrote one, else its title or first sentence
  (`replay.py`). R1u, SP's R1u half, L and H score an item on its
  gist plus its first 600 B, so a hand gist can lift a prior in the lexical order. B0 orders by
  strength and S by area and strength, so neither scores the gist. This favours SP's R1u half
  over B0, on the original rows as on the new.
- **Reach is not use**, as in [[plan36-replay-2026-12-07#deviations-list]].
- **Today's data.** Every memory body, and G1's and H's call graph, come from the 2026-12-08
  copies at every cut. The lexical and file graphs read functions and GMD nodes at each cut.
- **The file call graph's builtin-method hub**, stated in advance ([[#prereg-known-body]]).
  L-file and H-file are descriptive only and name-match calls, so `pagerank.py`'s `get`,
  `items` and `values` are the top hub. This run does not fix it.
- **Robustness and descriptive numbers have no correction** and decide nothing.

{#limits-list}

## Deviations {#deviations}

- **`lexical.py` and `filegraph.py` changed for memory, not results.** The 89-row lexical stage
  held every cut's graph at once and reached 10.6 GB, so rep-scope stopped it before it printed
  any reach. Both scripts now run authors grouped by their cut and free a cut's graph after its
  last author, then assemble results in row order. Rerun on the 46 rows, the changed scripts
  print the same lines as the committed `run-output-lexical.txt` and `run-output-filegraph.txt`,
  except the order of same-day cut lines, the key order of one counter and one tie in a hub
  list. No reach, rank or test changed. No arm parameter changed.
- **The stages ran in two parts.** A `pkill` aimed at the 46-row regression also matched the
  89-row run's wrapper loop and stopped it after its lexical stage had finished (1,722 s). The
  file-graph stage was then run alone (738 s) on the same root and inputs, followed by the
  report.
- **The merge of master `6ba0e5f4`** (`5a11fde3`) got a false fail from the commit check
  (`fixed-is-reachable` on bug-371 and bug-599, rows brought from master). It was not amended.
- No parameter was changed after the run, and no arm ran on a new row before `363973e4`.

{#deviations-list}

## Files {#files}

- `plan36-scope-baseline-2026-12-08/confirm.py`: the wrapper, the stages and the report.
- `plan36-scope-baseline-2026-12-08/run-output-confirm-report.txt`: every number above.
- `plan36-scope-baseline-2026-12-08/run-output-confirm-{replay,arms,graph,lexical,filegraph}.txt`:
  each stage's output on the 89 rows (ids, ranks, counts and bytes only).
- `plan36-scope-baseline-2026-12-08/lexical.py`, `filegraph.py`: the memory change
  ([[#deviations-list]]).

{#files-list}
