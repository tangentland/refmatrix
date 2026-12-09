---
gmd: "0.1"
id: plan36-scope-baseline-2026-12-08
title: "Plan 36's scoped block against an unscoped baseline on 36.5's 46-row replay: 11 against 6 of 46 at 2 KB (McNemar p = 0.125), so the harness does not support scoping; no graph scope passes, the structural graph reaches 3; stale marks and demotion change nothing"
tags: [measurement, context, plan-36, injection, scope, drift, replay]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-08
---

# Does scoping beat an unscoped block, and do stale marks matter? {#root}

rel: implements -> [[agent-brief-rep-scope]]
rel: derives-from -> [[plan36-replay-2026-12-07]]
rel: evidence-for -> [[read-time-drift-2026-12-08#change-read]]

**Question (the user, 2026-12-08).** "If scoping doesn't measurably improve the 46-item block,
the whole effort is speculative." On [[plan36-replay-2026-12-07]]'s harness, does the scoped
block (S) hold more of the 46 priors than an unscoped block (B0) of the same bytes? And does
marking or demoting stale items change what S holds? The pre-registration ([[#prereg]]) was
committed (`1483364a`) before any arm ran. {#question}

**Answer. This harness does not support scoping.** S holds more priors than B0 (11 against 6
of 46 at 2 KB, 13 against 8 at 4 KB), but the paired exact McNemar gives p = 0.125 and 0.180,
so the pre-registered bar (p < 0.05 at 2 or 4 KB) is not met. The direction favours S, and the
test has little power: 7 rows are discordant at 2 KB, and the 6 rows only S reaches rest on 4
lessons. B1 (production) was not run: no lesson block reaches an agent start today. **Stale
marking is not moot by the rule as written, and has no effect on this data.** S's blocks are
8.9% stale at 2 KB and 10.3% at 4 KB (the 5% clause holds). But 40 of the 54 stale lines at
2 KB come from two items whose "code path" this repo never tracked. Counting only paths gone by
the cut and sites recorded before it, the share is 2.1% and 3.5%. Marks cost no prior (S+M = S at every budget). Demotion
does not beat S (11 against 11 at 2 KB, 12 against 13 at 4 KB): it drops a valid prior the
proxy calls stale. **No graph scope passes either** ([[#graph]]). The mentions walk G1 reaches 8
and 12 (p = 0.625, 0.219 against B0). The structural graph G2 (GMD edges node to node plus the
call graph) reaches 3 and 4, below B0. It is un-overloaded (p99 degree 56 against 421) and
narrow (29 pool items at 2 hops), but only 7 of the 46 priors lie within 2 hops. G1 beats G2
head to head at 4 KB (p = 0.0215). G2f equals G2, because no registry row at any cut had a
`sha:path:line` site. {#answer}

## Pre-registration {#prereg}

Written and committed before any arm ran. No reach, rank or stale count of any arm has been
computed. {#prereg-lead}

### Inputs {#prereg-inputs}

- **The harness:** `plan36-replay-2026-12-07/replay.py`, `rows.tsv` and `prior_gists.tsv`,
  unchanged, run from this clone (branch `rep-scope`, base master `8c312971`). The new arms are
  in `plan36-scope-baseline-2026-12-08/arms.py`, which imports `replay.py`'s functions rather
  than copying them.
- **Rebuilt inputs, in the scratchpad, never committed:** a copy of the memory dir without
  save-states (taken 2026-12-08, 547 files); `prompts.json`, the Agent and Task tool calls in
  the refmatrix project's transcripts (top-level and `*/subagents/`), keyed by the call's `name`
  and, for an unnamed call, its `description`, as M9's `routes.py` reads them. Every author the
  original joined has a call or a brief file; the same 6 rows stay unjoined.
- **Not used:** the store copy and the graph map (A1 and A5 only). No arm here reads a store.

{#prereg-inputs-list}

### The arms {#prereg-arms}

Common to every arm: the 46 rows whose prior is a pool item at an author's cut, the authors'
cuts, the final strength rule (a registry row's `Seen`, else 1 + distinct ch-bsd reports citing
the item before the cut), all kinds (no mode filter), and the headline's fill: the header line
`Lessons for this brief's areas (gist, id):`, then `- <gist> (<id>)` lines in order, stopping at
the first line that does not fit. Budgets 1,024, 2,048 and 4,096 B. A row with two authors is
reached when either author's block holds a prior. {#prereg-common}

- **B0, unscoped:** every pool item at the cut, ordered by strength (descending), then id. No
  area filter, no tiers. The block depends on the cut only, not on the brief.
- **B1, production:** not run. Master `8c312971` has no I1.g pack: no spawn-pack code, no
  `SubagentStart` hook in the user's or the dev tree's settings, and I1.g's GREEN never merged
  (L507). An agent start today carries its definition and preloaded skills, no lesson block
  and no recall, so production holds 0 of the 46 priors by construction. The only runnable
  stand-in (I1.g D4's recall step on a throwaway store per cut) runs an unbuilt design, which
  the brief rules out as a bespoke path. Asked of the lead (L562) on 2026-12-08; an amendment
  records any other answer before B1 runs.
- **S, scoped:** the published headline, computed by `replay.py`'s own variant
  `hop1-mode0-gen1-fine0` (coarse glob areas, one hop, area-free tier; order tier, strength,
  overlap, id). `arms.py` recomputes it and must match `replay.py` row for row. **It must
  reproduce 4, 11 and 13 of 46 at 1, 2 and 4 KB.** Any difference is reported first, by row
  and cause, and the arms are compared on this run's S.
- **S+M, scoped and stale-marked:** S's order; each stale item's line ends with
  ` [drift <type> <at>]`, exactly 24 B (`<type>` is `path` or `site`, `<at>` a `YYYY-MM-DD`),
  inside the same budget, so marks cost room.
- **S+D, scoped and stale-demoted:** S's candidates, ordered by tier, then fresh before stale,
  then strength, overlap and id. No marks.

{#prereg-arms-list}

### Stale at the cut {#prereg-stale}

A proxy: no item has `at` or `fp` yet. The cut's commit is `replay.py`'s `commit_at` (the last
first-parent master commit before the author's first Agent call). {#prereg-stale-lead}

- **Text read:** the item's text as the harness holds it (a memory's whole file, a registry
  row's whole row at the cut, a PATTERN doc at the cut, an impression bullet).
- **A code path** is a path `replay.paths_in` finds (module references included) that starts
  with `src/`, `tests/`, `scripts/`, `mod/`, `tools/`, `eval/` or `.claude/`. Workflow and docs
  paths are not code. It is stale (`path`) when it is absent from the cut's tree.
- **A site** is a `<path>::<qualname>` or a `` `<sha>:<path>:<line>` `` with its optional
  `` (`<qualname>`) `` and `"<locator>"`, on a code path. It is stale (`site`) when its path is
  absent at the cut; else when it gives a locator and any of the locator's lines (split on
  ` ⏎ `, stripped) is not in the file at the cut; else when its qualname's last part is not
  defined there (`def` or `class` in a `.py` file; the bare name anywhere in other files).
  `<module>` always resolves.
- **An item is stale** when any of its code paths or sites is stale. An item naming no code is
  never stale.
- **A diagnostic, outside the rule:** each stale path is split into *gone* (the path has
  history at or before the cut, so it was deleted or moved) and *not yet* (no history by the
  cut: a body read today names a later path, or the path never existed). Memory bodies are read
  as they are today, so *not yet* is mostly this proxy's anachronism, not drift. Stale shares
  are reported both ways; the decision uses the rule as written.

{#prereg-stale-list}

### Metrics {#prereg-metrics}

- Reach (the row's prior is in the block) per arm and budget over the 46, Wilson 95%; also by
  class (retrieval 29, salience 17).
- For each pair of arms (B0-S, S-S+M, S-S+D, B0-S+D) at each budget: the rows both reach, and
  the rows each reaches alone.
- Paired exact McNemar (two-sided binomial over the discordant rows) for S against B0 at 2 and
  4 KB (1 KB reported, outside the rule), and for S+D and S+M against S at each budget.
- For S+M and S+D: the share of block items that are stale (pooled over the distinct author
  blocks of the 46 rows), and the bytes the marks take (per block, and as a share of it).
- The pool's stale count at each distinct cut (and its share of the pool), by kind.

{#prereg-metrics-list}

### The decision rule {#prereg-rule}

- **Scoping** measurably improves the block only if S holds more priors than B0 with McNemar
  p < 0.05 at 2 KB or at 4 KB. B1 is not run, so its condition does not apply. Otherwise the doc
  says plainly that this harness does not support scoping. Two tests joined by "or" give a
  family-wise error above 0.05; the brief's rule is kept as written and the point is reported.
- **Stale marking** matters only if S+D beats S (reaches strictly more rows at 2 KB or at
  4 KB; its McNemar p reported beside it), or the stale share of S's blocks is 5% or more at
  2 KB or at 4 KB. Else it is moot on this data.

{#prereg-rule-list}

### Known when writing {#prereg-known}

The published headline (4, 11 and 13 of 46) and its row table, which rows it reaches and that
those 11 share 8 cross-cutting lessons each in the top 24 of its candidates by strength
([[plan36-replay-2026-12-07#reach-notes]]). B0's reach, the stale rule's counts and every
other number above were not computed. {#prereg-known-body}

### Addendum A1 (2026-12-08): the graph arms {#prereg-a1}

rel: implements -> [[agent-brief-rep-scope#amendments]]

The lead's A1 and its two corrections reached this clone while the arms above were being
pre-registered and run, and rep-scope read them only after. This addendum is written after B0,
S, S+M and S+D ran, so their results ([[#reach]]) were known: B0 reached 6 and 8, S 11 and 13.
No graph arm has run. The common rules of [[#prereg-common]] hold for every arm below, and each
is held to [[#prereg-rule]] against B0. {#prereg-a1-lead}

- **G1, the mentions walk, as published:** A1's walk ([[plan36-replay-2026-12-07#graph]]). It
  is read from a copy of the dev store's read snapshot (taken 2026-12-08, opened read-only,
  partition 4, `mentions` links to each cue module's concept), not from one `rmx-master query`
  per module, and is written as `graph_map.tsv` with `graph_pull.sh`'s name filter. `replay.py`,
  unchanged, computes it. **It must reproduce 5, 8 and 12 of 46**, and any difference is
  reported first.
- **G1s:** G1 plus symbol seeds, the cue's function names in A5's sense: a one-hop cue
  identifier, lowercased with leading underscores stripped, at least 4 characters, that some
  code entity `defines` in the store copy. A lesson is in scope when it mentions a module or a
  function seed. Strength order, as G1.
- **G2, the structural graph.** Nodes are a doc (`doc`), an anchored node (`doc#anchor`), and a
  function (its canonical name).
  - **GMD edges** are read with `tools/gmd/lint.py`'s `parse_doc` from every GMD doc in the
    cut's tree and every memory-copy file in the pool at the cut. Each `rel:` line is an edge
    from its owner as the parser gives it (`rel_owner`) to its target node, with its verb. Each
    other `[[wikilink]]` is an edge from its enclosing node to its target: the block's inline
    `{#id}` when the list item, paragraph or table row has one, else the nearest anchored
    heading. An owner that is the doc root or its H1 anchor is the doc. Frontmatter `imports`
    are doc-to-doc edges. **Containment** runs from a doc to each of its nodes, one way. A
    registry table row `| bug-N |` is the node `doc#bug-N`.
  - **Code edges** come from the store copy: `calls` and `called_by` between functions (tldr's
    call graph, today's). Out: `mentions`, `lead`, `co-occurs`, `denotes`, every `keyword/`
    concept, every dense or text-derived linkage, and the lesson → module edges derived from
    text.
  - **Seeds:** the brief's doc node (`workflow/agents/<name>.md` at the cut), and the specs,
    plans and ADRs it links. Those are the docs under `workflow/plans/`,
    `workflow/finished/plans/` or `docs/adr/` that the brief's GMD edges reach, or that the
    prompt or brief names by path or task id (the original's hop), or by a wikilink in the
    prompt. Code seeds are the functions that the store copy says are defined in the one-hop
    cue's named `src/` files.
  - **Walk:** every edge both ways, except containment (doc to node only). An item is in scope
    when any of its nodes (a memory or PATTERN doc's own nodes included) is within 2 hops of a
    seed (3 reported).
  - **Order:** path score, then strength, then id. Path score is the sum over L = 1..H of
    0.5^(L-1) × the number of walks of length L from the seeds to the item's nodes.
- **G2f:** G2 plus the registry `Files` sites at the cut, `` `<sha>:<path>:<line>` `` with
  `` (`<qualname>`) ``, as row-to-function edges: the qualname's last part, or, with no
  qualname, the innermost `def` holding that line in the file at that sha. Reported with the
  number of rows that carry such a site at each cut.
- **A sensitivity, outside the rule:** G2 and G2f with no containment out of the original's hub
  files (`replay.HUB_FILES`: plan-of-plans, handoff, the registries, CLAUDE.md and the rest).
- **Report:** edge counts by type and verb, the structural graph at this clone's HEAD (with
  the memory copy) against the store copy's linkage counts; the ceiling (pool items, and the
  46 priors, with any path to the seeds at any length); reach at 1, 2 and 4 KB with Wilson
  95%; exact McNemar of each graph arm against B0, of G2 and G2f against G1, and of G2f
  against G2; node degree (median, 99th percentile, max, the top 10 hubs) for the mentions
  graph G1 walks and for the structural graph; each author block's scope size at 1, 2 and
  3 hops (median, max), in pool items.

{#prereg-a1-list}

## Reproduction {#repro}

`replay.py`, unchanged, on the rebuilt inputs (`run-output-replay-repro.txt`): the headline is
**4, 11 and 13 of 46**, as published. Every reach cell of all eight glob variants matches
`run-output-replay.txt` (the A1 rows are absent because no graph map was built). `arms.py`'s S
equals the headline for every author and budget: same hits, items and bytes. {#repro-body}

The memory copy is a day newer than the original's. It holds 18 more impression bullets, in
ledger files written 2026-12-08, whose text starts with the date 2026-11-15, so the harness
dates them 2026-11-15. They enter the pools of later cuts. They moved 9 unreached priors' ranks
by 1 to 18 places and the mode filter's candidate median from 887 to 905. They changed no reach
cell. {#repro-drift}

## Results {#results}

Script `arms.py`; output `run-output-arms.txt`; prompt extraction `extract_prompts.py`. All in
`plan36-scope-baseline-2026-12-08/`, run 2026-12-08 on the scratchpad inputs. {#results-lead}

### Reach per arm {#reach}

The 46 in-pool rows, 40 distinct author blocks. Wilson 95% intervals. S+Ds is post-hoc
([[#deviations]]). {#reach-note}

| arm | 1 KB | 2 KB | 4 KB | retrieval 29, 1 / 2 / 4 KB | salience 17 | prior's best rank, median |
|---|---|---|---|---|---|---|
| B0 unscoped | 4 [0.03, 0.20] | 6 [0.06, 0.26] | 8 [0.09, 0.31] | 3 / 4 / 5 | 1 / 2 / 3 | 349 |
| **S scoped** | 4 [0.03, 0.20] | **11** [0.14, 0.38] | **13** [0.17, 0.43] | 3 / 9 / 11 | 1 / 2 / 2 | 134 |
| S+M stale-marked | 4 | 11 | 13 | 3 / 9 / 11 | 1 / 2 / 2 | 134 |
| S+D stale-demoted | 5 [0.05, 0.23] | 11 | 12 [0.16, 0.40] | 5 / 10 / 11 | 0 / 1 / 1 | 128 |
| S+Ds, strict demotion (post-hoc) | 4 | 11 | 13 | 3 / 9 / 11 | 1 / 2 / 2 | 123 |
| B1 production | not run ([[#prereg-arms-list]]) | | | | | |

{#reach-table}

Blocks fill alike: B0 holds a median 16 items in 1,956 B at 2 KB and 31 in 3,990 B at 4 KB; S
holds 15.5 in 2,006 B and 31 in 4,050 B. S's scope keeps a median 87% of the author's pool
(median pool 1,234 items): the area-free tier keeps most items. What scoping changes is mostly the order, with
area-matched items first. {#reach-fill}

### S against B0 {#vs-b0}

| budget | both | S only | B0 only | McNemar p (exact, two-sided) |
|---|---|---|---|---|
| 1 KB | 4 | 0 | 0 | 1.000 |
| **2 KB** | 5 | 6 | 1 | **0.125** |
| **4 KB** | 6 | 7 | 2 | **0.180** |

{#vs-b0-table}

- **S only at 2 KB:** `31a-spec-r1-B2`, `31b-spec-r1-B2` and `t02-r1-B2` (one prior between
  them, `registry_row_deferral`), `0930-B3` (`control-point-claim-without-census`), bug-198
  (`project_verbs_layer_antidrift`) and `t03-r1-B1` (`partial-bound`). That is 6 rows on 4
  lessons. At 4 KB S adds `0910-B1` and bug-200, and B0 catches up on `t03-r1-B1`.
- **B0 only:** `t06-r1-b-2` at 2 and 4 KB. Its prior `feedback_causal_story_before_evidence`
  ranks 10th unscoped and 468th scoped, because it names no area, so S's tier 1 puts it behind
  every area-matched item. `cah-r1-s-2` at 4 KB: `feedback_daemon_call_retries_multiply_timeouts`
  ranks 29th unscoped and is out of S's scope (its areas miss the cue). Scoping costs exactly
  the cross-cutting lessons that [[plan36-replay-2026-12-07#for-the-spec-list]] item 4 says
  should reach every brief.
- **Power.** With 7 discordant rows the exact test reaches p < 0.05 only at 7-0; 6-1 gives
  0.125, and 8-1 would give 0.039. Three of the 6 S-only rows share one prior, so the rows are
  less independent than the test assumes.

{#vs-b0-list}

### Stale marks and demotion {#stale}

Stale shares are pooled over the 40 distinct author blocks. *Strict* is the pre-registered
diagnostic ([[#prereg-stale-list]]): a path gone by the cut, or a site recorded before it that
no longer resolves. {#stale-lead}

| arm | budget | items | stale (rule) | strict (diagnostic) | blocks with a stale item |
|---|---|---|---|---|---|
| S | 1 KB | 281 | 33 (11.7%) | 4 (1.4%) | 31 of 40 |
| S | **2 KB** | 605 | **54 (8.9%)** | 13 (2.1%) | 36 |
| S | **4 KB** | 1,227 | **126 (10.3%)** | 43 (3.5%) | 38 |
| B0 | 2 KB / 4 KB | 626 / 1,268 | 32 (5.1%) / 39 (3.1%) | 0 / 7 (0.6%) | 32 / 32 |
| S+M | 2 KB / 4 KB | 589 / 1,198 | 53 (9.0%) / 121 (10.1%) | 12 / 39 | 36 / 38 |
| S+D | every budget | 283 / 607 / 1,212 | 0 | 0 | 0 |

{#stale-table}

- **What is stale in S's blocks.** At 2 KB, 28 of the 54 stale lines are
  `feedback_clean_corpus_hides_a_dead_gate`, which names `scripts/test-lint-gates.py`, a path
  never in this repo's history. Another 12 are `project_phase_c_shipped`, which names
  `.claude/settings.local.json`, a local file that is untracked by design. At 4 KB,
  `feedback_mutation_must_fail_not_hang` (the placeholder `src/x.py`) and
  `impression_bsd_silent_memory_paths` (the same settings file) join them. The strict lines are
  `registry_row_deferral` at later cuts and registry rows (bug-316, bug-228, bug-312, bug-177,
  bug-155 and others) naming paths that were since renamed or removed.
- **Marks cost room, not priors.** A mark is 24 B. Per block the marks take a median 24 B at
  1 and 2 KB and 48 B at 4 KB (max 48, 96 and 336 B): a median 2.5%, 1.3% and 1.2% of the block
  (max 8.4%). Across the 40 blocks they displace 4, 16 and 29 items. No prior leaves a block,
  and McNemar against S is 1.000 at every budget.
- **Demotion (S+D) is a wash.** At 1 KB it gains bug-564 and `t03-r1-B1` and loses
  `t03-r1-S3`. At 2 KB it gains bug-200 and loses `t03-r1-S3`. At 4 KB it loses `t03-r1-S3`.
  McNemar against S is 1.000 at every budget. The loss is the proxy's false positive:
  `t03-r1-S3`'s prior is `feedback_clean_corpus_hides_a_dead_gate`, ranked 3rd in S and 412th
  in S+D.
- **Post-hoc, demoting only strict-stale items (S+Ds)** reaches the same rows as S at every
  budget. Real drift does not touch the priors here.

{#stale-list}

### The pool's stale count at each cut {#pool-stale}

34 distinct cuts, from 2026-10-20 to 2026-12-07 (`run-output-arms.txt` lists each, by kind).
By the rule a median 1.6% of the pool is stale (range 1.1% to 13.1%); strict, 0.3% (0.0% to
11.2%). Until 2026-11-30 the pool is 1.1% to 2.1% stale and at most 0.5% strict, spread over
facts, registry rows and a few feedback items. From cut `fb058a8e` (2026-11-30) on it is 8.9% to
13.1% (strict 7.4% to 11.2%). That day 29.5 moved `src/refmatrix/cli.py` into the `cli/` package
(`7a506bb7`), and test-fold-cull (`472e8fb4`) folded the per-round test files. At the
2026-12-01 cut, 83 registry rows name `cli.py`, and registry rows are 144 of the 163 stale
items. Real drift sits in the registry, and most of it never reaches a block: strict lines are
43 of S's 1,227 at 4 KB. {#pool-stale-body}

## The graph arms (A1) {#graph}

Pre-registered in [[#prereg-a1]]. Script `graph.py` (`--map` writes G1's `graph_map.tsv` from
the store copy); outputs `run-output-graph.txt` and `run-output-replay-g1.txt` (`replay.py`,
unchanged, with that map). `graph.py` recomputes B0 and S, and they equal `arms.py`'s. Its G1
equals `replay.py`'s A1 for every author and budget. {#graph-lead}

### G1 reproduces {#graph-repro}

**G1 is 5, 8 and 12 of 46**, as published, and brief-only is 3, 4 and 6. The walk reaches the
same 31 priors at any rank. The store copy is a day newer, which moved the candidate median
from 596 to 592 and the best-rank median from 121 to 120. No reach cell changed.
{#graph-repro-body}

### Reach and the rule {#graph-reach}

| arm | 1 KB | 2 KB | 4 KB | priors in scope | McNemar against B0, 2 KB / 4 KB |
|---|---|---|---|---|---|
| B0 unscoped | 4 | 6 [0.06, 0.26] | 8 [0.09, 0.31] | 46 | - |
| S glob areas | 4 | 11 [0.14, 0.38] | 13 [0.17, 0.43] | 42 | 0.125 / 0.180 |
| **G1** mentions walk, module seeds | 5 | 8 [0.09, 0.31] | 12 [0.16, 0.40] | 31 | 0.625 / 0.219 |
| G1s, plus function seeds | 4 | 7 [0.08, 0.28] | 13 [0.17, 0.43] | 46 | 1.000 / 0.063 |
| **G2** structural, 2 hops | 2 | 3 [0.02, 0.18] | 4 [0.03, 0.20] | 7 | 0.375 / 0.289 (B0 ahead) |
| G2, 3 hops | 2 | 3 | 3 | 17 | 0.375 / 0.125 (B0 ahead) |
| **G2f** plus Files sites | 2 | 3 | 4 | 7 | 0.375 / 0.289 (B0 ahead) |
| G2 / G2f, no hub containment | 2 | 3 | 4 | 4 | 0.375 / 0.289 (B0 ahead) |
| G2f-cell (post-hoc) | 1 | 2 [0.01, 0.15] | 2 [0.01, 0.15] | 14 | 0.289 / 0.109 (B0 ahead) |

{#graph-reach-table}

- **No graph arm meets the rule.** The closest is G1s at 4 KB: it reaches 5 rows that B0 misses
  and misses none that B0 reaches (p = 0.0625). G1's own pairs are 3-1 and 5-1.
- **Head to head, the current graph beats the structural one.** G1 against G2: 6 rows to 1 at
  2 KB (p = 0.125) and 9 to 1 at 4 KB (**p = 0.0215**). G2's only row of its own is
  `t06-r1-b-1` (`feedback_measure_the_outcome_not_the_wall`, which no other arm here reaches).
  S also beats G2: 10 to 2 (p = 0.039) and 11 to 2 (p = 0.023).
- **G2f cannot differ from G2 on this data.** No registry row at any cut carries a
  `` `sha:path:line` `` site: the L578 form entered `bug_registry.md` on 2026-12-07
  (`0b3870f9`), after the last cut (`62a30d04`). The post-hoc G2f-cell reads each Files cell's
  backticked names of functions defined in a path the same cell names: 424 edges from 172 rows
  at the 2026-11-15 cut, 706 from 337 at the last. It brings 14 priors into a 2-hop scope and
  reaches two registry priors no other arm reaches here (bug-199, `h1c2-r1-B1`). Walk counts from
  a median 500 function seeds then rank rows by hub functions, and it reaches 2 of 46.

{#graph-reach-list}

### Narrow, and narrow in the wrong place {#graph-narrow}

Scope sizes per author block (40 blocks; a median pool of 1,236 items), as median / max:

| graph | 1 hop | 2 hops | 3 hops |
|---|---|---|---|
| G1, mentions (bipartite: lessons at hop 1, their concepts at 2, lessons sharing one at 3) | 475 / 851 | 475 / 851 | 1,001 / 1,414 |
| G1s | 997 / 1,400 | (one scope) | |
| G2 = G2f | 3 / 10 | 29 / 371 | 304 / 598 |
| G2f-cell (post-hoc) | 93 / 216 | 197 / 371 | 393 / 598 |

{#graph-narrow-table}

| graph | nodes | edges | degree median | p99 | max | top hubs |
|---|---|---|---|---|---|---|
| mentions (store copy, partition 4) | 91,272 | 1,590,555 | 5 | 421 | 8,048 | `only` 8,048, `one` 7,639, `every` 6,445, `file` 5,663, `run` 5,319, `test`, `row`, `bug`, `fix`, `read` (5,081-5,241) |
| structural, G2f at cut `02cab87f` (2026-12-07) | 36,174 | 24,194 contains, 17,785 wikilink, 8,067 `rel:`, 1 import; 25,144 call pairs | 2 | 56 | 966 | `fn:store` 966, `bug_registry` 711 (containment), `ledger-rulings#rulings` 663, `fn:root` 637, `plan-review-2026-11-13#lead` 539, `bsd-closed-findings` 534, `plan-of-plans#queue` 371, `fn:main` 371 |

{#graph-degree-table}

- **The structural graph is not overloaded.** Its p99 degree is 56 against the mentions
  graph's 421, and its hubs are real hubs: a registry's containment, a rulings table, a
  function called everywhere. The mentions graph's top ten hubs are common English words. The
  GMD part alone has median degree 1 (p99 62); the call graph alone has median 3 (p99 36). The
  `rel:` verbs at that cut: derives-from 1,525, related-to 1,261, depends-on 1,109,
  contradicts 837, implements 784, amends 630, evidence-for 518, then 10 more. The store holds
  the same relations as `rel` linkage types (related-to 2,617, derives-from 2,467, ...), but
  bound to shared concepts rather than node to node, beside 1.59 M `mentions` and 447 K `lead`
  links.
- **It stays narrow to 2 hops and is connected beyond.** From the seeds, 44 of the 46 priors have
  a path at some length, and a median 1,204 of the 1,236 pool items. Within 2 hops, 7 priors do;
  within 3, 17.
- **Why the 2-hop scope misses.** The seeds are thin: 23 of the 40 author blocks had no brief
  file at the cut (prompt-only dispatches), so their GMD seeds are only the specs the prompt
  names (median 1 doc seed). For the 15 rows whose authors had a brief doc, G2 reaches none at
  2 or 4 KB, and its 2-hop scope holds a median 8 items. From a brief, GMD edges lead to specs,
  rulings and reports, rarely to a lesson. What G2 does reach are feedback memories the specs
  cite (`t06-r1-b-1`, `t06-r1-b-2`, `t03-r1-S3`) and `registry_row_deferral` (`31a-spec-r1-B2`).
  The code side (a median 500 function seeds) touches no lesson without Files edges.

{#graph-narrow-list}

## Verdict under the rule {#verdict}

- **Scoping: not supported by this harness.** S holds more priors than B0 at 2 KB (11 against 6)
  and 4 KB (13 against 8), but neither difference reaches p < 0.05 (0.125, 0.180). The rule's
  B1 condition does not apply, since B1 was not run. Per the rule: **this harness does not
  support scoping.** The point estimate favours S. 46 rows cannot show an effect this size
  reliably, and the 6 rows only S reaches at 2 KB rest on 4 lessons.
- **Stale marking: not moot by the letter, no effect in substance.** S+D does not beat S
  (11 against 11 at 2 KB, 12 against 13 at 4 KB). The stale share of S's blocks, 8.9% at 2 KB
  and 10.3% at 4 KB, meets the 5% clause, so by the rule as written stale marking is not moot on
  this data. That share is mostly the proxy's noise: two items naming paths the repo never
  tracked make 40 of the 54 lines at 2 KB. The strict share (2.1%, 3.5%) is under 5%. Marking
  costs no prior. Demotion by the proxy lost a valid prior, and demotion by the strict reading
  changed nothing.
- **The graph scopes (A1): none supported.** No graph arm holds more priors than B0 with
  p < 0.05 at 2 or 4 KB. G1 (8, 12) and G1s (7, 13) are near B0's level or above it, and G2 and
  G2f (3, 4) are below it. Head to head, the current mentions graph beats the structural one at
  4 KB (9 to 1, p = 0.0215). The structural graph is un-overloaded and narrow (29 items at 2
  hops), but on these rows it is narrow in the wrong place: 7 of the 46 priors lie within 2 hops.

{#verdict-list}

## What the 46 rows can and cannot show {#limits}

- **n and independence.** 46 rows, 40 distinct author blocks. Rows share authors (red/green
  pairs, the t02 and t03 rows) and priors (`registry_row_deferral` is the prior of 3 rows).
  Wilson intervals overlap for every pair of arms. An S-over-B0 gap of this size (5 rows at
  2 KB) would need roughly twice as many rows to test reliably.
- **Reach is not use.** A prior in the block is a line the author still has to read and apply
  ([[plan36-replay-2026-12-07#deviations-list]]).
- **Scoping is measured under strength order only.** B0 and S both rank by strength. The result
  says nothing about scoping under a relevance order, where A5's BM25 reached a different set of
  rows ([[plan36-replay-2026-12-07#ranking-readings]]). No unscoped relevance order was run.
- **The stale proxy is not `fp`.** It reads paths in prose, which include examples, local
  untracked files and other repos' paths, and memory bodies as they are today. A real `fp` (the
  locator literal the writer records, [[read-time-drift-2026-12-08#change-write]]) would not
  fire on those. The strict diagnostic is closer to real drift. It still misses a symbol that
  moved inside a file that has no locator.
- **Production (B1) is empty today.** No lesson block reaches an agent start, so any block
  beats production. That comparison means nothing and was not computed.

{#limits-list}

## Deviations {#deviations}

- **S+Ds is post-hoc.** It was added after the pre-registered arms ran, because the literal
  rule's top stale items name paths this repo never tracked. It is reported as a reading, not
  under the rule.
- **The memory copy is a day newer than the original's** ([[#repro-drift]]). No reach cell
  changed.
- **The prompts** come from the transcripts as of 2026-12-08, keyed by `name` and, for an
  unnamed call, by `description`. Every author resolved to the same first call or brief file as
  in the original (the same 67 joined rows and 6 unjoined).
- **The graph arms were pre-registered late** ([[#prereg-a1]]): after B0, S, S+M and S+D had
  run, though before any graph arm ran. G2f-cell is post-hoc: it was added once G2f turned out
  to have no structured site at any cut.
- **G1 is read by SQL from the store copy, not by `rmx-master`.** One check against the live
  store (`mentions:verbs`) gave 1,533 rows there against 1,528 in the copy's partition 4. G1's
  reach reproduces either way.
- **Structural edge and degree counts are at the last cut** (`02cab87f`, 2026-12-07), not at
  this clone's HEAD as pre-registered. The last cut is the graph the arms walked.
- **Today's data in the graph arms.** The call graph and the mentions links are today's (an
  upper bound, as in the original). GMD edges come from the files at each cut, but memory
  bodies are today's.

{#deviations-list}

## Asks {#asks}

- **B1 (L562), sent 2026-12-08:** no I1.g pack exists in production, so B1 has no production
  path. rep-scope's pick: leave B1 out and state the 0-of-46 fact. The alternative is I1.g D4's
  recall step on a throwaway store per cut, which runs an unbuilt design. **Ruled by the lead,
  2026-12-08: rep-scope's pick.** B1 stays out. An agent start today carries no lesson block and
  no recall (I1.g never merged), so production reaches 0 of 46 by construction. No McNemar is
  run against it, and the D4-recall variant is not run.
- **A1 and its corrections** (`116d9aa3`, `6b5099f0`, `22a0827b`, `9840c778`) were committed to
  this branch while the first arms ran and were read after them. Per the lead's instruction they
  are pre-registered as a dated addendum ([[#prereg-a1]], `e2723f53`) before any graph arm ran.

{#asks-list}
