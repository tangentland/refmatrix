---
gmd: "0.1"
id: plan36-confirm-2026-12-08
title: "Plan 36's confirmation run on 89 replay rows: the split block against the unscoped block at 4 KB, one primary test (pre-registered)"
tags: [measurement, context, plan-36, injection, replay, confirmation]
metadata:
  node_type: measurement
  status: pre-registered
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
89, and on the 43 new rows? Results are not yet written: this file holds the pre-registration,
committed before any arm ran on a new row. {#question}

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
