---
gmd: "0.1"
id: plan36-lexical-graph-2026-12-08
title: "Plan 36's lexical follow-up gate on 36.5's 46-row replay: the split block reaches 19 of 46 at 4 KB against B0's 8 (p = 0.0074, uncorrected, on the rows it was found on); BM25, the lexical kNN graph and its union with the structural graph do not pass"
tags: [measurement, context, plan-36, injection, lexical, graph, replay]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-08
---

# Do term weights beat the unscoped block? {#root}

rel: implements -> [[agent-brief-rep-scope#amendments]]
rel: derives-from -> [[plan36-scope-baseline-2026-12-08]]
rel: derives-from -> [[plan36-replay-2026-12-07]]

**Question (the lead's A2; the user: "do it").** On the 46-row replay, no scope beat the
unscoped strength block B0 ([[plan36-scope-baseline-2026-12-08#verdict]]). A5 found that BM25
relevance and strength order reach different priors
([[plan36-replay-2026-12-07#ranking-readings]]), and the structural graph had no bridge from a
lesson to code ([[plan36-scope-baseline-2026-12-08#graph-narrow-list]]). Does any of these
beat B0: BM25 over the whole pool, the split block, a lexical kNN graph ranked by personalised
PageRank, or that graph joined with the structural one? The pre-registration ([[#prereg]]) was
committed (`96a076de`) before any arm ran. {#question}

**Answer. One arm meets the rule as written: SP, the split block, at 4 KB.** It reaches 19 of
46 against B0's 8, with 13 rows to 2 and McNemar p = 0.0074. At 2 KB it is no better (7 against
6). Three things qualify the pass:

- **The tests are uncorrected.** Thirteen tests stand under the rule (ten before the
  file-level addendum). With Bonferroni or Holm, 0.0074 is above the bar (0.005 for ten tests,
  0.0038 for thirteen).
- **It is not a fresh test.** The split was found post hoc by A5 on these same 46 rows, so this
  run confirms its arithmetic (the 19 is exactly the union of S's and R1u's 2 KB hits), not that
  it holds on new rows.
- **Neither half is beaten.** SP is not significantly better than S (8 to 2, p = 0.109) or
  R1u (11 to 5, p = 0.210) alone.

Every other arm fails the rule:

- **R1u (BM25 over the whole pool)** reaches 8 and 13. It shares no reached row with B0
  (p = 0.79, 0.38).
- **SPu (the split with B0's unscoped half)** reaches 7 and 14 (p = 0.109 at 4 KB).
- **L (the lexical kNN graph)** reaches 4 and 6, below B0. R1u beats it at 4 KB (8 to 1,
  p = 0.039).
- **H (L plus G2's structural edges)** reaches 7 and 9 (p = 1.0).

The lexical graph does give the bridge the structural graph lacked: 62% to 75% of pool items
have a lexical edge to a code function. But PPR through it ranks priors no better than BM25
does.

**The file-to-file code graph (the lead's correction) passes nothing either** ([[#file]]).
L-file reaches 5 and 7, H-file 5 and 9, and G2-file equals G2. G2f-file (rep-scope's addition,
reported outside the rule's tests by the lead's ruling), with registry
Files-cell paths joined to files, reaches 0 and 3, and B0 beats it at 2 KB (p = 0.031).
{#answer}

## Pre-registration {#prereg}

Written and committed before any arm ran. {#prereg-lead}

### Inputs and common rules {#prereg-common}

- **Harness and inputs** as [[plan36-scope-baseline-2026-12-08#prereg-inputs-list]]: the same
  46 rows, authors' cuts, final strength rule, gists, one-hop cue, fill (header line, then
  `- <gist> (<id>)` lines, stopping at the first line that does not fit) and budgets (1, 2 and
  4 KB). B0 is the control. The script is `plan36-scope-baseline-2026-12-08/lexical.py`, which
  imports `replay.py`, `ranking.py`, `arms.py` and `graph.py`; its B0 and S must equal
  `arms.py`'s for every author and budget.
- **Item text** is A5's: the gist plus the first 600 B of the item's text
  ([[plan36-replay-2026-12-07#ranking-texts]]). **Cue text** is A5's: the Agent prompt, the
  brief file and every spec or plan the one hop reaches, at the cut.
- **Ties** in every order go by strength, then id.

{#prereg-common-list}

### The arms {#prereg-arms}

- **R1u, BM25 unscoped:** `ranking.py`'s R1a (IDF over the whole pool at the cut, k1 1.2, b 0.75,
  each distinct cue token a query term, A5's tokens), ranking the whole pool. The port is checked
  first. **R1aU** is the same function over A5's U (glob scope with the area-free tier, union the
  G1 walk), and it must reproduce A5's R1a, 8 and 13 of 46 at 2 and 4 KB. Any difference is
  reported first.
- **SP, the split block:** one header. The strength half fills to b/2 (header counted), stopping
  at its first line that does not fit. The R1u half then fills to b, skipping any item already
  in the block, and stops at its first line that does not fit. That is 512 + 512 B at 1 KB,
  1 + 1 KB at 2 KB and 2 + 2 KB at 4 KB. The brief says "half by strength" and calls this A5's
  post-hoc reading as a pre-registered run. A5's strength half was the scoped headline S. So:
  - **SP** takes S's order for the strength half (A5's recipe, with R1u in place of R1a over U).
  - **SPu** takes B0's order (unscoped, like R1u).
  Both are held to the rule.
- **L, the lexical kNN graph.**
  - **Nodes:** every pool item at the cut (one node per item, holding all of its GMD nodes);
    every other GMD node G2 parsed at the cut (doc and `doc#anchor`, from the tree and the
    memory-copy files in the pool's date range); and every code function at the cut. A function
    is a `def` (methods included) in a `.py` file under `src/`, `tests/`, `scripts/` or `tools/`
    in the cut's tree, merged by canonical name as G2's call graph names them.
  - **Node text:** a pool item has the item text. A GMD node has its label (a doc's title, a
    heading's text) plus the first 600 B of its own text: a doc's body before its first H2, a
    heading's section, an inline anchor's block, a registry table row. A function has, for each
    definition in path order, `path::qualname` and the first 600 B of its source, capped at
    1,200 B in all.
  - **Vectors:** tokens are A5's plus identifier parts. A `snake_case` or `CamelCase` name
    stays whole (A5's tokens hold it, lowercased), and each part of 3 or more characters that
    is not a stopword is added. Term frequency is the raw count; IDF is
    `ln((1 + N) / (1 + df)) + 1` over the cut's nodes; vectors are L2-normalised.
  - **Edges:** each node keeps its top 8 others by cosine (exact; a positive cosine only). An
    edge is kept if either end chose it, weighted by the cosine.
  - **Seeds:** the cue is one extra node, its vector built the same way under the cut's IDF,
    joined both ways to its top 8 by cosine. The functions defined in the one-hop cue's named
    `src/` files at the cut are seeds too.
  - **Order:** personalised PageRank, damping 0.85, 50 power iterations, restart uniform over
    the seed nodes, dangling mass returned to the restart vector. Pool items are ranked by their
    score. The repo's `ppr.py` does not fit: it is the ACL local push with an epsilon threshold
    and a lazy walk, not a 50-iteration power method. The power method is computed with scipy.
- **H, structural and lexical:** L's graph plus G2's edges, each at weight 1.0 (summed with a
  lexical edge on the same pair). G2's edges are rel, wikilink and import both ways, containment
  doc to node one way, and the call graph both ways. A G2 node that is a pool item's is that
  item's node; a G2 node with no text joins with only its structural edges. Seeds and PPR are
  as in L.
- **Pre-registered sensitivities, outside the rule:**
  - **L-split and H-split:** restart 0.5 on the cue and 0.5 spread evenly over the function
    seeds, since about 500 function seeds per cue would otherwise hold almost all of the
    restart mass.
  - **H-g2seeds:** H with G2's doc seeds (the brief's doc and its specs) added to the uniform
    restart.

{#prereg-arms-list}

### Fixed before running {#prereg-fixed}

k = 8, damping 0.85, 50 iterations, the token and text rules above, the 600 B and 1,200 B text
caps, the restart rules, and the node set. No tuning after looking. A parameter changed for a
reason is reported with both runs. {#prereg-fixed-body}

### The rule and the report {#prereg-rule}

- **Rule:** an arm measurably improves the block only if it holds more priors than B0 with
  paired exact McNemar p < 0.05 at 2 KB or at 4 KB. Five arms are under it (R1u, SP, SPu, L, H),
  each tested at two budgets, with no correction for the ten tests. That is reported, not
  adjusted.
- **Also:** each rule arm against S (the scoped headline), SP and SPu against R1u, L against H,
  and R1u against L. Reach per arm and budget with Wilson 95%, by class (retrieval 29,
  salience 17), and the rows each pair reaches alone.
- **For L and H:**
  - node degree (median, 99th percentile, max, the top 10 hubs) at each cut;
  - the ceiling: pool items, and rows whose prior is, within 2 unweighted hops of the seeds
    (the cue node and the function seeds);
  - the bridge: how many pool items have a lexical edge to a code function, at each cut.

{#prereg-rule-list}

### Known when writing {#prereg-known}

All of [[plan36-scope-baseline-2026-12-08]] (B0 6 and 8, S 11 and 13, G1 8 and 12, G2 3 and 4
of 46) and A5's results (R1a 8 and 13; the post-hoc split 19 at 4 KB). One sizing run built L's
graph at the last cut (`62a30d04`) to check that exact kNN fits the time box. At that cut there
are 35,781 lexical nodes and a 41,734-token vocabulary, the kNN takes 21 s, and 1,031 of the
1,432 pool items have a lexical edge to a function. No order was computed and no reach was
seen. {#prereg-known-body}

### Addendum (2026-12-08): the file-to-file code graph {#prereg-file}

rel: implements -> [[agent-brief-rep-scope#amendments]]

The lead's corrections (`acd9b472`, `81336164`) were on the branch before this doc's
pre-registration was committed, but rep-scope read them only after the function-level L and H
had run. Their results, and every other result above, were known when this was written:
L 4 and 6, H 7 and 9, SP 19 at 4 KB, G2 3 and 4. None of the file-level arms below has run.
The function-level arms stay as reported. {#prereg-file-lead}

- **The file graph at a cut.** One node per `.py` file under `src/` in the cut's tree, read with
  `ast`.
  - **Calls.** A file defines the names of its classes, functions and methods. A call's callee
    is its bare name, or the attribute name in `x.attr(...)`. A → B is a call edge for each
    distinct callee name A calls that B defines (A ≠ B), weighted by the count of such names.
  - **Imports.** A → B is an import edge when A imports B. Absolute `refmatrix...` and relative
    imports are resolved to `src` files, including a package's `__init__.py` and a submodule
    named in `from X import y`. An import-only edge has weight 1.
  - **Kinds** are counted per cut: calls only, imports only, both.
  - **Direction.** Walks and PPR treat the file graph as undirected; a pair's weight is the sum
    of its two directions.
- **L-file:** L with its function nodes replaced by the `src` file nodes. A file's vector is
  TF-IDF over its identifiers: each definition's name and each call site's callee name, with
  identifier parts. Tokens, IDF, k = 8, the cue node and PPR are as in L. There are no
  structural edges. Seeds are the cue node and the cue's named `src` files.
- **H-file:** L-file plus G2-file's structural edges. GMD edges have weight 1.0, as in H; file
  edges carry their symbol-count weight (the correction). Seeds and PPR are as in L-file.
- **G2-file:** G2 with the file graph as its code side. Seeds are the brief's doc, its specs
  and the cue's named `src` files. Scope is 2 hops (3 reported); order is path score (walk
  counts), then strength, then id. It is reported beside G2 (function level, as run).
- **G2f-file (rep-scope's addition):** G2-file plus each registry row at the cut joined to the
  `src` files its Files cell names. A path is the structured part of that field, and a file
  graph can use it where G2f's function sites did not exist at any cut.
- **Sensitivities, outside the rule:** L-file-split and H-file-split (restart half on the cue,
  half over the file seeds), and H-file-w1 (file edges at weight 1.0, A2's rule for G2's
  edges).
- **Rule and report:** L-file, H-file, G2-file and G2f-file are each held to [[#prereg-rule]]
  against B0. That makes 4 more tests, 14 in all, uncorrected. Also reported: each against
  its function-level twin (L, H, G2) and against S; edge counts by kind per cut; the file
  graph's degree and top hubs; for L-file and H-file the degree, the 2-hop ceiling and the
  bridge (pool items with a lexical edge to a file); and G2-file's and G2f-file's scope sizes
  at 1, 2 and 3 hops. The script is `plan36-scope-baseline-2026-12-08/filegraph.py`.

{#prereg-file-list}

## Reproduction {#repro}

`lexical.py`'s B0 and S equal `arms.py`'s for every author and budget. **R1aU reproduces A5's
R1a: 8 and 13 of 46** at 2 and 4 KB, with the same rows as A5. R1u, the same BM25 over the whole
pool, reaches the same rows at every budget: on these rows, A5's U removed no prior BM25 would
have reached. Output `plan36-scope-baseline-2026-12-08/run-output-lexical.txt`, run 2026-12-08
in 610 s over 34 cuts. {#repro-body}

## Results {#results}

### Reach per arm {#reach}

The 46 in-pool rows, 40 author blocks. Wilson 95% intervals. p is the paired exact McNemar
against B0 (rows the arm reaches alone : rows B0 reaches alone). {#reach-note}

| arm | 1 KB | 2 KB | 4 KB | retrieval 29, 1 / 2 / 4 KB | salience 17 | p against B0, 2 KB / 4 KB |
|---|---|---|---|---|---|---|
| B0 unscoped strength | 4 | 6 [0.06, 0.26] | 8 [0.09, 0.31] | 3 / 4 / 5 | 1 / 2 / 3 | - |
| S scoped strength | 4 | 11 [0.14, 0.38] | 13 [0.17, 0.43] | 3 / 9 / 11 | 1 / 2 / 2 | 0.125 / 0.180 |
| R1u BM25, whole pool | 3 | 8 [0.09, 0.31] | 13 [0.17, 0.43] | 1 / 5 / 7 | 2 / 3 / 6 | 0.791 (8:6) / 0.383 (13:8) |
| **SP** split, S half + R1u half | 6 | 7 [0.08, 0.28] | **19 [0.28, 0.56]** | 3 / 4 / 14 | 3 / 3 / 5 | 1.000 (3:2) / **0.0074 (13:2)** |
| SPu split, B0 half + R1u half | 4 | 7 [0.08, 0.28] | 14 [0.19, 0.45] | 2 / 4 / 9 | 2 / 3 / 5 | 1.000 (3:2) / 0.109 (8:2) |
| L lexical kNN, PPR | 3 | 4 [0.03, 0.20] | 6 [0.06, 0.26] | 1 / 1 / 2 | 2 / 3 / 4 | 0.754 (4:6) / 0.791 (6:8) |
| H lexical + structural, PPR | 5 | 7 [0.08, 0.28] | 9 [0.11, 0.33] | 3 / 4 / 4 | 2 / 3 / 5 | 1.000 (4:3) / 1.000 (6:5) |
| L-split (sensitivity) | 4 | 7 | 11 | 1 / 3 / 6 | 3 / 4 / 5 | 1.000 / 0.648 |
| H-split (sensitivity) | 4 | 8 | 12 | 1 / 4 / 8 | 3 / 4 / 4 | 0.727 / 0.388 |
| H-g2seeds (sensitivity) | 6 | 7 | 9 | 3 / 4 / 4 | 3 / 3 / 5 | 1.000 / 1.000 |

{#reach-table}

- **SP at 4 KB reaches 13 rows B0 misses** (`0930-B3`, `311-r1-B1`, `31a-spec-r1-B2`,
  `31b-spec-r1-B2`, `t02-r1-B2`, `b318-r1-B1`, `cah-r1-b-1`, `cah-r1-b-2`, bug-198, bug-199,
  bug-254, bug-634, `h1c2-r1-B1`). These 13 rows rest on 10 distinct priors: the three
  `registry_row_deferral` rows share one, and the two `cah-r1-b` rows (one author) share
  `reference_claude_code_mod_probe_facts`. B0 reaches 2 rows SP misses (`cah-r1-s-2`,
  `t06-r1-b-2`).
- **The split works at 4 KB and not at 2 KB.** At 2 KB each half holds 1 KB, about 7 lines, and
  SP reaches 7. S alone reaches 11 at 2 KB. At 4 KB each half holds what S and R1u each hold at
  2 KB, and their hit sets are disjoint, so SP reaches their union, 11 + 8 = 19.
- **The scoped half matters.** SP (S's half) reaches 19 at 4 KB and SPu (B0's half) 14. That
  pair was not pre-registered.
- **R1u reaches registry rows and salience misses** (6 of 17 at 4 KB), and B0 reaches
  cross-cutting lessons: at 2 and 4 KB they share no row.

{#reach-list}

### Against S, against R1u, and L against H {#pairs}

| pair | 2 KB: first only : second only, p | 4 KB |
|---|---|---|
| S vs R1u | 11 : 8, 0.648 | 13 : 13, 1.000 |
| S vs SP | 7 : 3, 0.344 | 2 : 8, 0.109 |
| S vs SPu | 7 : 3, 0.344 | 8 : 9, 1.000 |
| S vs L | 11 : 4, 0.119 | 13 : 6, 0.167 |
| S vs H | 8 : 4, 0.388 | 10 : 6, 0.455 |
| R1u vs SP | 5 : 4, 1.000 | 5 : 11, 0.210 |
| R1u vs SPu | 5 : 4, 1.000 | 5 : 6, 1.000 |
| L vs H | 1 : 4, 0.375 | 1 : 4, 0.375 |
| R1u vs L | 6 : 2, 0.289 | **8 : 1, 0.039** |

{#pairs-table}

No rule arm is significantly better than S. Plain BM25 beats the lexical graph at 4 KB.
{#pairs-body}

### L and H: degree, ceiling, bridge {#graphs}

34 cuts. At the last cut (`62a30d04`) L has 35,781 nodes (1,432 pool items, 10,669 functions,
the rest GMD nodes) and 202,185 lexical edges. H adds 126,229 directed structural entries (an
undirected edge counts once each way) and 1,016 nodes that have no text. {#graphs-lead}

| measure | L | H |
|---|---|---|
| degree median / p99 / max | 10 / 30-37 / 97-272 over the cuts | 21-23 / 90-104 / about 1,945 (in plus out) |
| top hubs, last cut | ch-bsd reports' `#findings` sections (about 270 each: six reports and `bsd-impression-anchors#imp-i-did-it-too`), `6b-triage#prepass-rows` 171, `fn:grep` 146 | `fn:store` 1,944, `fn:root` 1,414, `bug_registry` 766, `fn:main` 754, `fn:<module>` 674, then the same report sections |
| pool items within 2 hops of the seeds (median / max of 1,236) | 711 / 1,072 | 849 / 1,143 |
| rows whose prior is within 2 hops | 32 of 46 | 36 of 46 |
| pool items with a lexical edge to a function | 609 to 1,031 per cut (median 802; 62% to 75% of the pool) | (as L) |

{#graphs-table}

- **The bridge exists, but does not lead to priors.** Most lessons sit next to a function in
  the lexical graph, because identifiers in a lesson's text match the function's name and body.
  PPR from the cue and a median 583 function seeds spreads over a median 711 pool items within
  2 hops, and the walk ranks priors at a median 341 (L) and 206 (H), against BM25's 103.
- **Function seeds dilute the cue.** With the restart split half to the cue (L-split, outside
  the rule), L rises from 4 and 6 to 7 and 11. It is still not significant against B0.
- **L reaches two rows that no strength or BM25 arm reaches at 2 KB:** `0902-r1-B1` (bug-418)
  and `0904-B2` (bug-080). H keeps both.

{#graphs-list}

## The file-level code graph {#file}

Pre-registered in [[#prereg-file]]. Script `filegraph.py`, output `run-output-filegraph.txt`,
run 2026-12-08 in 284 s. B0 and S equal `arms.py`'s. {#file-lead}

| arm | 1 KB | 2 KB | 4 KB | p against B0, 2 KB / 4 KB | its function-level twin, 2 / 4 KB |
|---|---|---|---|---|---|
| L-file | 4 | 5 [0.05, 0.23] | 7 [0.08, 0.28] | 1.000 (5:6) / 1.000 (6:7) | L 4 / 6 (p 1.0, 1.0) |
| H-file | 3 | 5 [0.05, 0.23] | 9 [0.11, 0.33] | 1.000 (5:6) / 1.000 (6:5) | H 7 / 9 (p 0.625, 1.0) |
| G2-file | 2 | 3 | 4 | 0.375 / 0.289 (B0 ahead) | G2 3 / 4: the same rows |
| G2f-file (rep-scope's addition, outside the rule) | 0 | **0** | 3 | **0.031 (0:6, B0 ahead)** / 0.227 (3:8) | G2f 3 / 4 |
| L-file-split (sensitivity) | 4 | 6 | 7 | 1.000 / 1.000 | |
| H-file-split (sensitivity) | 3 | 6 | 13 | 1.000 / 0.302 (10:5) | |
| H-file-w1 (sensitivity) | 4 | 6 | 8 | 1.000 / 1.000 | |

{#file-table}

- **No file-level arm passes.** The one significant result runs the wrong way: B0 beats
  G2f-file at 2 KB (6 rows to 0, p = 0.031). Against S, G2-file and G2f-file lose (p 0.039 and
  0.023; 0.001 and 0.021), and L-file and H-file are not separable from it (p ≥ 0.21).
- **G2-file equals G2.** The code side still reaches no lesson without an edge from a lesson
  to a file.
- **G2f-file supplies that edge, and the edge crowds out the rest.** Files-cell paths join 100
  to 383 registry rows to `src` files per cut, and the 1-hop scope grows from a median 3 to 72
  items (2 hops: 245). Walk counts then rank the registry rows that name the cue's files ahead
  of everything else. 16 priors come into scope at 2 hops (G2: 7), but the block holds
  registry rows that are not priors, and reaches 0 and 3 of 46.
- **File nodes make L narrow, and cut the bridge.** A file's vector is its identifiers only,
  so only 2% to 3% of pool items have a lexical edge to a file (37 of 1,432 at the last cut),
  against 62% to 75% when function nodes carried their source text. L-file's 2-hop ceiling is a
  median 19 pool items (8 priors), H-file's 40 (9 priors), against 711 and 849 at function
  level. Reach barely moves: L-file 5 and 7 against L's 4 and 6.

{#file-list}

| file graph at the last cut (`62a30d04`) | |
|---|---|
| `src` files | 121 (72 at the first cut) |
| directed edges by kind | calls only 1,820; both 477; imports only 123 |
| undirected pairs | 1,941 |
| degree median / p99 / max | 29 / 94 / 104 |
| top hubs | `pagerank.py` 104, `jsonl_ledger.py` 96, `verbs.py` 89, `daemon.py` 87, `store.py` 84, `instructions.py` 76, `cli/__init__.py` 75 |

{#file-graph-table}

The top hub is an artefact of resolving calls by name. `pagerank.py` defines `get`, `items` and
`values` on its adjacency view, so every file that calls `dict.get` or `.items()` gains an
edge to it. A file graph built by name needs a stoplist of builtin method names or type
resolution before it can be trusted as a scope. H-file's hubs are the GMD ones (`bug_registry`
762, the ch-bsd reports' `#findings` sections, `ledger-rulings#rulings`). {#file-hub-note}

## Verdict under the rule {#verdict}

- **SP meets the rule at 4 KB** (19 against 8 of 46, p = 0.0074), and no other arm does (R1u,
  SPu, L and H all have p ≥ 0.109 against B0 at 2 and 4 KB). Read with its qualifications: the
  p-value does not survive a correction for the tests (Bonferroni bar 0.005 for ten, 0.0038 for
  thirteen); the split was
  found on these same rows; its 13 extra rows rest on 10 priors; and it is not significantly
  better than S or R1u alone. As a gate, SP is the one arrangement worth replaying on rows the
  split was not found on. On this harness it is a pass by the letter, not an independent
  confirmation.
- **The lexical graph is not a better scope or order** than plain BM25 (R1u beats L at 4 KB,
  p = 0.039), and joining it to the structural graph (H) does not change that.
- **The file-to-file code graph changes nothing** ([[#file]]). L-file reaches 5 and 7, H-file 5
  and 9, G2-file the same rows as G2 (3 and 4). None passes, and with them 13 tests stand
  under the rule. SP's 0.0074 remains the only pass. G2f-file, rep-scope's addition, is outside
  the rule's tests: it reaches 0 and 3, and B0 beats it at 2 KB (p = 0.031).

{#verdict-list}

## What this can and cannot show {#limits}

- **Same rows, same hypothesis.** A5 found the split on these 46 rows, so SP's pass shows the
  reading was computed right and holds as a pre-registered run. It cannot show the split
  generalises. Rows written after 2026-12-07, or another project's rows, would.
- **n and independence.** 46 rows and 40 author blocks. Shared priors (`registry_row_deferral`
  for three rows, one reference memory for the two `cah-r1-b` rows) make the effective n
  smaller than the McNemar test assumes.
- **Multiplicity.** Ten tests under the rule before the file-level addendum, and 13 after it
  (G2f-file is outside them), uncorrected as pre-registered.
- **Reach is not use**, as in [[plan36-replay-2026-12-07#deviations-list]].
- **Today's data in H.** G2's call graph and every memory body are today's. The lexical graph's
  functions and GMD nodes are read at each cut.

{#limits-list}

## Deviations {#deviations}

- **One sizing run before the pre-registration** built L's graph at the last cut, and is
  disclosed in [[#prereg-known]]. It printed node counts, the kNN time and the bridge count at
  that cut, and no reach or rank.
- **H's degree counts in- plus out-edges**, so a symmetric edge counts twice. That roughly
  doubles H's numbers against L's single count.
- **`fn:<module>`** in H's hubs is the store's module-level code concept, carried in with G2's
  call graph. It is not a function named in the cut's tree.
- No parameter was changed after the run.
- **G2f-file left the rule's tests by the lead's ruling** (2026-12-08). The ruling came in reply
  to rep-scope's raise request, which named the arm, and reached rep-scope after the arm had
  run. The addendum ([[#prereg-file-list]]) held it to the rule, and the
  lead ruled that rep-scope's addition be reported outside the family of tests the correction
  set. The tests under the rule are therefore 13, not the addendum's 14. Its numbers are
  unchanged.
- **The file-level arms followed the function-level ones.** The lead's file-to-file
  corrections were on the branch before `96a076de` but were read after L and H ran, so L, H and
  G2 stand as run at function level, and the file-level arms ran under the dated addendum
  (`f9e96c46`), each beside its function-level twin.

{#deviations-list}
