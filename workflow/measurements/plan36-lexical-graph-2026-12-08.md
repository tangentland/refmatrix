---
gmd: "0.1"
id: plan36-lexical-graph-2026-12-08
title: "Plan 36's lexical follow-up gate on 36.5's 46-row replay: BM25 unscoped, the split block, a lexical kNN graph and its union with the structural graph, against B0 (pre-registered)"
tags: [measurement, context, plan-36, injection, lexical, graph, replay]
metadata:
  node_type: measurement
  status: pre-registered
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
PageRank, or that graph joined with the structural one? Results are not yet written: this file
holds the pre-registration, committed before any arm ran. {#question}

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
