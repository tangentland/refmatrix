---
gmd: "0.1"
id: task-30.6-edge-type-worth
title: "Task 30.6: what each edge type is worth to retrieval — a leave-one-type-out grid over type and walk depth, on the hook's own path and budget, with bands written before the run (G30's `denotes` evaluation folded in)"
tags: [task, plan-30, measurement, edge-types, adjacency, ppr, scan-prompt, denotes, adr-0004, m-lane]
metadata:
  node_type: task
  status: drafting
  plan: plan-30-materialisation
  created: 2026-11-29
  updated: 2026-11-29
---

# Task 30.6: what each edge type is worth to retrieval {#root}

> Plan: [[plan-30-materialisation]] ([[plan-30-materialisation#t6]]). Status: drafting.
> Runs after release C ([[task-30.4-daemon-adjacency-ppr-op]]) is deployed and after G22
> ([[task-dq1-operational-content-out-of-graph]]) is deployed and re-derived on the refmatrix
> store (L128). G30 ([[task-bug216-denotes-fold-evaluation]]) is folded in: `denotes` is one row.
> **Size:** the M lane ([[plan-of-plans#lanes]]), no `src/`. By [[orchestration#task-small]] it is
> small: one new module under `eval/production/` and its test file, no shared path. One agent
> writes the tests and the harness, the tests seen failing first; planted must-fail cases stand in
> for mutations; the report gets the lead's read, as L244 (Q75) ruled for G30's. Spec form: L165,
> L232.

rel: part-of -> [[plan-30-materialisation]]
rel: implements -> [[plan-30-materialisation#t6]]
rel: implements -> [[refmatrix/adr-0004-unified-location-space-index#q-expansion]]
rel: implements -> [[refmatrix/adr-0004-unified-location-space-index#gate-depth]]
rel: implements -> [[refmatrix/adr-0004-unified-location-space-index#gate-prior]]
rel: depends-on -> [[task-30.4-daemon-adjacency-ppr-op]]
rel: depends-on -> [[task-dq1-operational-content-out-of-graph]]
rel: derives-from -> [[task-bug216-denotes-fold-evaluation]]
rel: depends-on -> [[task-U1-use-observations#d8]]
rel: depends-on -> [[task-23.0-test-sandbox]]
rel: derives-from -> [[spec-alignment-2026-11-26#rows-9-10]]
rel: derives-from -> [[ledger-rulings]]
rel: depends-on -> [[self-audit]]
rel: reinforces -> [[feedback_go_no_go_ranges_not_predrop]]
rel: reinforces -> [[feedback_measure_the_path_users_run]]
rel: reinforces -> [[feedback_measure_the_outcome_not_the_wall]]

## Why {#why}

Every typed edge enters the adjacency at one hand-set weight (`build_adjacency`,
`link_weight = 2.0`; a mention is 1.0), and every type the store holds gets a group in a context
bundle. No type has been measured for what it does to the payload. ADR-0004 reserves both
knobs for a per-type evaluation: the prior moves only on one, and depth is opt-in per type "after
measurement". The depth results on record are global: a degree-2 walk measured 5x worse and
seeded-PPR degree measured flat. 30.6 runs the grid once, on the path the hook runs, so each
later change to what is produced, injected or weighted cites a row of it. {#why-body}

## What is measured {#measured}

The linkage types the refmatrix partition holds (`rmx_graph stats`, read snapshot, 2026-11-29;
R0 re-reads them at the run): 34 registered, 31 with bits. {#measured-lead}

| family | types (bits) | grid row |
|---|---|---|
| term | `mentions` 1,166,777 | yield only: it is the substrate the matcher and BM25 read, so it has no OFF arm |
| term | `lead` 325,843 | own |
| identity | `same_as` 56,573; `denotes` 3,253 (G30) | own, each |
| structure | `part-of` 21,295; `has-part` 2,923 | own, each |
| code | `called_by` 9,871; `calls` 5,896; `defines` 3,819; `imports` 3,143; `is_a` 1,356 | own, each |
| authored `rel:` | `related-to` 1,653; `derives-from` 1,499; `depends-on` 1,063; `amends` 897; `specifies` 887; `reinforces` 642; `implements` 566 | own, each |
| authored `rel:`, under 500 bits | 13 types, 1,119 bits together (`evidence-for` 380 … `similar_to` 1) | one row, `rel-rest` |
| no bits | `informs`, `shares_data_with`, `specified_by` | listed, not run |
{#measured-table}

A type acts at three sites, all read from the code at `c4b066d6`: the adjacency (the PageRank
prior under `scan._salience`, and the per-prompt rerank `rank_related_for_prompt`, the daemon's
`ppr_rank` after 30.4); its one-hop group in each bundle (`build_context`: `DEFAULT_LINKAGE_ORDER`,
then every other held type); and the seeded walk at `degree` 1 to 3 (`_PPR_DEGREE_KNOBS`), which
reads the same adjacency ([[task-30.4-daemon-adjacency-ppr-op#r7]]). The hook runs degree 0.
{#measured-sites}

## The path, the budget and the grid {#grid}

- **Path.** `rmx scan-prompt` with the flags the generated hook command carries, read from
  `hooks.py`'s output at the run sha, never retyped (today `--max-tokens 2000 --timeout 5`),
  against a throwaway daemon that holds the adjacency. The harness is `eval/production/`
  code and adds no switch to `src/`. An arm root carries no STM ring, so the composite block is
  empty in every arm. {#grid-path}
- **Arms differ by data only**, built as G30 builds its OFF arm
  ([[task-bug216-denotes-fold-evaluation#decisions]] e1, e1b, e2). `BASE` is a clone of the live
  catalog taken after G22's re-derive. `OFF[X]` is a clone with type X removed from every place
  the run sha stores a link, then `rmx pagerank` on the clone. `W2[X]` is a clone with X's
  `entity_links.weight` doubled; it runs only for a row that reads `earns`. One arm daemon at a
  time, no watcher, no sync, no hub. {#grid-arms}
- **Fixed budget.** Every call in every arm and at every depth runs under the hook's own limits:
  the token flag above and the 9,000-byte `scan_prompt` entry of `hook_budget`. A type or a deeper
  walk can displace bytes, never add them. {#grid-budget}
- **Grid.** 18 rows (17 own, `rel-rest`) x depth 0, 1, 2, 3 (`--degree`), each cell `OFF[X]`
  against `BASE` at that depth; plus `BASE` at each depth against `BASE` at 0. {#grid-cells}
- **Prompts and labels.** The frozen set is the `scan_prompt` calls in the store's
  `recall-events.jsonl` for the 14 days before the clone; prompt text is re-read from the local
  transcripts and never committed (the archive rule of
  [[task-21.5-tool-used-signal#r14-archive]]); the call-id list's sha256 is committed before any
  arm runs. An item is **used** when U1's report rules class it `caused` or `informed` in the
  original session ([[task-U1-use-observations#d8]]), applied by `use_observations`' own code;
  `already-held` items and items created after their call are dropped from both arms and counted.
  {#grid-labels}
- **Measures per cell.** `lost`: used items `BASE` delivers and `OFF[X]` does not. `gained`: the
  reverse. `net = lost - gained`, with a 95% interval from a bootstrap over sessions. `share`: the
  bytes of items whose `linkage` is X over `BASE`'s delivered bytes. `yield`: used items per
  delivered KB in X's group, beside the payload's mean. Reported without a band: the share of
  calls whose delivered set differs, the mean Jaccard, the displacement of the top 150 PageRank
  entities. {#grid-measures}

## Bands, written before any run {#bands}

**Per type, read at depth 0.** The first row that holds is the reading. {#bands-type-lead}

| # | condition | reading | action |
|---|---|---|---|
| 1 | under 100 calls differ from `BASE`, and `share` is under 1% | inert | nothing changes; its bits are reported |
| 2 | under 10 used items in the differing calls | not established | nothing changes; re-run after 21 more days of U1 rows |
| 3 | `net` above 0, interval excludes 0 | earns | keep. `W2[X]` runs: a follow-up spec raises X's prior only if `W2[X]` beats `BASE` the same way; else the prior stays |
| 4 | interval includes 0, and `share` is under 5% or `yield` is at least half the payload's mean | holds | nothing changes |
| 5 | interval includes 0, `share` at least 5%, `yield` under half the payload's mean | costs bytes | make it cheaper, then re-measure: a follow-up spec caps or drops X's group in the hook's bundles (X stays produced and in the adjacency), re-run on this harness before its release |
| 6 | `net` below 0, interval excludes 0 | harms | a follow-up spec takes X out of the adjacency and the hook's bundles; X stops being produced only if that spec's census finds no other reader. The user is told first |
{#bands-type}

**Per depth d = 1, 2, 3** (`BASE` at d against `BASE` at 0, the same counts). {#bands-depth-lead}

| condition | reading | action |
|---|---|---|
| under 10 used items in the differing calls | not established | the hook stays at degree 0 |
| depth d delivers more uses, interval excludes 0 | depth earns | a follow-up spec moves the generated hook to the smallest such d |
| interval includes 0 | flat | degree 0 stays. A row whose `OFF[X]` beats `BASE` at d is reported as "the walk wants typed edges"; nothing changes |
| depth d delivers fewer uses, interval excludes 0 | harms | degree 0 stays; [[refmatrix/adr-0004-unified-location-space-index#gate-depth]] records the second result |
{#bands-depth}

**The `denotes` row** also prints G30's own reading
([[task-bug216-denotes-fold-evaluation#r4]]: its M1 to M4 and, when its R0 allows, FOLD-OFF) on
this spec's labels. Which reading governs that row is question 2. {#bands-denotes}

**R0, the probe, and its bands.** Read-only, before the grid, R0 records the held types and
their bits, every place the run sha stores a link, the file set an arm root needs, and G30's own
probe items for `denotes` ([[task-bug216-denotes-fold-evaluation#r0]]). Two `BASE` runs with
the reranker on, minutes apart:
mean Jaccard at least 0.98, the grid runs as production does; under 0.98, it runs with
`RMX_RERANK=0` and the report says the delivered sets are pre-rerank. One arm at four depths,
timed: the whole grid at or under 12 h runs whole; over 12 h, depths 1 to 3 run on `BASE` and
the eight rows with the largest `share`, and the other cells print `not run`. {#bands-r0}

## Acceptance criteria {#acceptance}

Tests: `tests/test_edge_type_worth.py`, on fixture stores built by the real ingester in 23.0's
sandbox, through the CLI. {#acceptance-lead}

| AC | criterion | proof |
|---|---|---|
| 1 | An arm differs where it must: on a fixture where doc A reaches B only through type X, `OFF[X]` does not deliver B and counts 0 links of X in every storage place R0 names. A row whose arm equals `BASE` in links exits 1, `arms identical` | `test_off_arm_removes_the_type`; planted: an arm built without the delete |
| 2 | Same code: each arm records the sha and `refmatrix.__file__`; unequal exits 1 | `test_arms_run_one_checkout` |
| 3 | The counters and the band reader: one fixture case per row of [[#bands-type]] and [[#bands-depth]] gives that reading | `test_band_reading[case]`; planted: arms swapped turns `earns` into `harms` |
| 4 | Nothing live: the live store's files are stat-equal before and after, and no socket is opened outside the tmp root | `test_live_store_untouched`; planted: the harness pointed at a live root fails |
| 5 | Fixed budget: the flags come from the generated hook command, and a call over 9,000 bytes at any depth fails the run | `test_budget_is_the_hooks` |
| 6 | The daemon path: an arm with any in-process fallback ([[task-30.4-daemon-adjacency-ppr-op#r6]]) prints the count and reads no band | `test_fallback_voids_the_arm` |
| 7 | Labels are U1's: a fixture session with a caused, an informed, an already-held and an ignored item yields those four classes through `use_observations` | `test_labels_use_u1_rules` |
| 8 | The real run: R0, then the grid on clones of the refmatrix catalog. Every cell prints a reading or `not run`; every count prints, 0 included; the clones are deleted | the measurement file `workflow/measurements/edge-type-worth-<date>.md` |
| 9 | The record: the prompt-id hash is committed before the first arm; the measurement file is lint-clean; ADR-0004's decision log gains one line per reading other than `inert` or `holds`, `denotes` under its own entry | the commit order; `./scripts/lint-gmd.sh` |
{#acceptance-table}

## Store and compute {#needs}

- Read-only. The agent copies `catalog.read.duckdb` and the store's `recall-events.jsonl`; R0
  names the file set an arm root needs. If it needs any other live file, that copy is the lead's,
  announced. Arm stores live under a short `mkdtemp()` root; the transcript archive is mode
  `0700`, announced, never committed. No live store is written.
- 19 arm stores (APFS clones; `BASE` and 18 `OFF`), one arm daemon at a time, each holding
  one adjacency (30.2's memory band). The real run is the M lane's, on the workstation; the
  harness tests run in a lane slot.
- Corpus: the refmatrix store (G30 O-2). {#needs-list}

## Risks {#risks}

- **The label favours `BASE`.** A use is likelier for an item the live session was shown, so
  `gained` is under-counted. Band 6 can therefore be trusted; band 3 over-reads, which is why a
  raised prior needs `W2[X]` as well. The report states this beside every `earns`.
- **One corpus.** refmatrix is doc-heavy; a code type's row here does not speak for a code-heavy
  store (question 3).
- **A removed type moves two sites at once** (adjacency and bundle group). `share` and `yield`
  are read on `BASE` alone and separate them only in part; band 5 and band 6 name different
  follow-ups for that reason.
- **`calls` / `called_by` and `part-of` / `has-part` are inverse pairs** in an undirected graph:
  removing one leaves its twin. The report reads each pair's two rows together.
- **Self-audit:** SA-1 by AC-8; SA-2 through the CLI; SA-5 by AC-6; SA-6 and SA-10 by the planted
  cases; SA-7 by counts printed at 0; SA-8: each follow-up is a spec the report names, entered in
  the POP by the lead; SA-9 by the first three risks. {#risks-list}

## Out of scope {#out-of-scope}

Any `src/` change, and any change to what is produced, injected or weighted: each is a follow-up
spec. Learned usage weights (21.5 phase B, frozen). Fleet stores. The reranker's own worth.
G30's separate harness and test file: this harness carries its row. {#out-of-scope-body}
