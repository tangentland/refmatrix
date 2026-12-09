---
gmd: "0.1"
id: agent-brief-rep-scope
title: "Brief: rep-scope (ch-architect, a measurement): does scoping beat an unscoped block on plan-36's 46-row replay, and do stale marks matter?"
tags: [agent-brief, measurement, plan-36, scope, drift]
metadata:
  node_type: brief
  created: 2026-12-08
---

# rep-scope: baseline vs scoped vs scoped + stale-marked {#root}

You are rep-scope, `ch-architect`. **Kind of work:** a measurement; no `src/` change, no tests.
The user, 2026-12-08: "Measure: they have a replay harness (36.5, 46 items). Run: baseline
injection vs. scoped injection vs. scoped+stale-marked injection. If scoping doesn't measurably
improve the 46-item block, the whole effort is speculative." It gates the proposal
[[read-time-drift-2026-12-08]] and plan-36's scope work (36.9, 36.10). {#lead}

rel: derives-from -> [[plan36-replay-2026-12-07]]

- **Where:** this clone, branch `rep-scope` from master `8c312971`. Output: the doc
  `workflow/measurements/plan36-scope-baseline-2026-12-08.md` (GMD) and its scripts and outputs
  in `workflow/measurements/plan36-scope-baseline-2026-12-08/`; commit only ids, ranks, counts
  and bytes, as the original did.
- **Read first:** [[plan36-replay-2026-12-07]] whole (`#method`, `#block`, `#reach`,
  `#ranking`, `#deviations`) and its committed harness (`replay.py`, `ranking.py`,
  `a5_report.py`, `rows.tsv`, `prior_gists.tsv`). Its inputs were never committed: rebuild them
  the same way (a copy of the memory dir without save-states, the lead's Agent-call prompts at
  each cut from the session transcripts, a copy of `.refmatrix/catalog.read.duckdb` opened
  `read_only=True` under `.venv-eval`), all in your scratchpad, read-only against the originals.
- **Pre-register first:** commit the doc's `#prereg` section (the arms, stale rule, metrics and
  decision rule below, and anything you add) before any arm runs.

## The arms {#arms}

Same 46 in-pool rows, the authors' cuts, the cue with one hop, the final strength rule, the
headline's fill, budgets 1, 2 and 4 KB.

- **B0, unscoped:** every pool item at the cut, by strength then id; no area filter, no tiers.
- **B1, production:** what an agent start is injected today (the I1.g pack), run through the
  production code on a throwaway store built from the pool copy at each cut. If that cannot be
  done in the time box, say why and leave it out; do not substitute a bespoke path.
- **S, scoped:** the published headline (coarse glob areas, one hop, area-free tier). It must
  reproduce 11 and 13 of 46 at 2 and 4 KB; report any difference before anything else.
- **S+M, scoped and stale-marked:** S, with each stale item's line carrying `[drift <type>
  <at>]` (24 B) inside the same budget, so marks cost room.
- **S+D, scoped and stale-demoted:** S, with stale items after fresh ones within each tier.

**Stale at the cut** (a proxy: no item has `at` or `fp` yet): an item that names a code path
absent at the cut's commit, or a `path::qualname` or `sha:path:line` site whose symbol or
locator text no longer resolves there. An item naming no code is never stale. Report the pool's
stale count at each cut.

## Metrics and the decision rule {#rule}

- Reach (the row's prior is in the block) per arm and budget, Wilson 95%; the rows each pair of
  arms reach in common.
- Paired exact McNemar, S against B0 (and against B1 if run), at 2 and 4 KB.
- For S+M and S+D: the share of block items that are stale, and the bytes the marks take.
- **Decision (pre-registered):** scoping measurably improves the block only if S holds more
  priors than B0 with McNemar p < 0.05 at 2 KB or at 4 KB (and against B1 if run). Otherwise the
  doc says plainly that this harness does not support scoping. Stale marking matters only if
  S+D beats S, or the stale share of S's blocks is 5% or more; else it is moot on this data.
- Say what the 46 rows can and cannot show (n, correlated authors, reach is not use), as the
  original's `#deviations` does.

## Rules {#rules}

- **Hard rules:** read-only against every live store and the memory dir (copies only); no
  filesystem search from `/`; never export `REFMATRIX_ROOT`. Token-conservative: targeted
  reads, `scripts/rmx-master` lookups, no subagents.
- **Orient first:** a memory recall on plan-36's replay and scoping; a context lookup on
  `replay.py`. Name what you found.
- **Ask (L562)** where the harness and this brief disagree. Report once, in your final message:
  the reach table, the McNemar results, the verdict under the rule, the stale shares, and what
  you could not run.

limits: tool_calls=450 active_min=200

## Amendments {#amendments}

- **A1 (the lead, 2026-12-08): the structural graph arms, before you pre-register.** The user:
  "can we test the structural graph variant (gmd edges and call-graph) too". Add two arms,
  each held to the same decision rule against B0 (McNemar p < 0.05 at 2 or 4 KB):
  - **G1, graph walk:** the original's A1 ([[plan36-replay-2026-12-07#graph]],
    `graph_pull.sh`) as published, seeds the cue's modules; also with symbol-level seeds (the
    cue's function names), which the original skipped for time. It must reproduce 5, 8 and 12
    of 46; report any difference first.
  - **G2, typed edges and the call graph as a scope:** the original's R4
    ([[plan36-replay-2026-12-07#ranking]]: `rel:` and store links as typed paths of length 1
    and 2, plus F0-F2 over `calls` / `called_by`), but over the whole pool at the cut, not U:
    an item with any path is in scope, ranked by path score then strength; items with none are
    left out. Report reach, and how many pool items each row's scope holds.
  The original's R3 and R4 reached 1 of 46 as orders over U; say whether G2's result differs
  and why. The extra time is in the limits line below.

limits: tool_calls=600 active_min=270

- **Correction (the lead, 2026-12-08): G2 is the structural-only graph, not R4.** The user:
  "this is the idea of ditching or filtering mentions and all of the dense linkage in the
  current graph and replacing it with one built purely from gmd edges and tldr's call-graph".
  R4 kept every store linkage but `is_a` and `co-occurs`, `mentions` included, so it is not
  that graph. G2 is now:
  - **Edges, only these:** GMD `rel:` edges and `[[wikilinks]]` as written in the files at the
    cut, and tldr's call graph (`calls` / `called_by`, with file → function `defines` so a
    named file reaches its functions). **Out:** `mentions`, `lead`, `co-occurs`, `denotes`,
    every `keyword/` concept, every dense or text-derived linkage, and the original's
    lesson → module edges derived from text.
  - **Seeds:** the brief's doc node and the specs and plans it links (GMD side); the functions
    defined in the cue's named `src` files (code side).
  - **Scope:** items within 2 hops (report 3 as well), ranked by path score, then strength.
  - **G2f:** G2 plus registry rows' `Files` sites (`sha:path:line (qualname)`, a structured
    field, not extracted from prose) as row → function edges. Report both.
  - **Report:** edge counts by type, structural graph against the current one; how many pool
    items have any path to the cue at all (the ceiling); reach at 1, 2 and 4 KB; McNemar
    against B0 and against G1 (the mentions walk): the head-to-head of the two graphs.
  If G2 is already in your `#prereg` as R4-over-the-pool, replace it with this in a dated
  addendum before it runs.
  - **Why, the user:** "this way we have an un-overloaded graph to traverse". So also report,
    for both graphs, the node degree (median, 99th percentile, max, and the top 10 hubs) and
    each row's scope size at 1, 2 and 3 hops (median, max): whether the walk stays narrow.

- **Correction (the lead, 2026-12-08): G2's GMD edges are node to node, read from the files.**
  The user: "the g2f structured graph should have the gmd linkages be node-to-node, doc-to-doc
  not mentions". Do not take GMD edges from the store's linkage bitmaps, where a link target is
  a concept every linking entity shares (the `mentions` shape). Build them from the files at
  the cut with the GMD parser: each `rel:` line is an edge from the node it attaches to (the
  nearest enclosing anchored block, `doc#anchor`) to its target node (`doc#anchor`, or the doc);
  each `[[wikilink]]` is an edge from its enclosing node to its target; a doc's frontmatter
  `imports` and doc-level `rel:` lines are doc-to-doc edges; and each anchor is joined to its
  doc (containment), so a doc reaches its nodes. Keep the verb on each edge and report edge
  counts by verb. The code side stays tldr's call graph, and G2f's `Files` sites join a registry
  row's node to the functions it names.

- **A2 (the lead, 2026-12-08): the lexical arms, a follow-up gate.** The user: "do it", on
  five arms after the gate (term counts as weights: BM25 unscoped, the split block, a lexical
  kNN graph, and its union with the structural graph). A new doc,
  `workflow/measurements/plan36-lexical-graph-2026-12-08.md`, its `#prereg` committed before any
  arm runs; same 46 rows, cuts, cue (one hop), fill and budgets (1, 2, 4 KB); B0 as the control.
  - **R1u, BM25 unscoped:** `ranking.py`'s BM25 over the whole pool at the cut, the cue as the
    query, its item texts and tokens as A5 defined them.
  - **SP, the split block:** half the budget by strength, half by R1u, duplicates dropped and
    the room refilled from the same half (1+1 KB at 2 KB, 2+2 KB at 4 KB; at 1 KB, 512+512 B).
    A5 read 19 of 46 at 4 KB post hoc; this is its pre-registered run.
  - **L, the lexical kNN graph:** nodes are the pool items, the GMD nodes (as G2 parsed them)
    and the code functions at the cut; each node's vector is TF-IDF over A5's tokens plus
    identifier tokens (a whole `snake_case` or `CamelCase` name kept, and its parts), length
    normalised; each node keeps its top 8 neighbours by cosine (an edge kept if either end
    chose it), weight the cosine. The cue is a seed node with the same vector, joined to its
    top 8; the functions in the cue's named `src` files are seeds too. Rank pool items by
    personalised PageRank from the seeds (damping 0.85, 50 iterations, the repo's `ppr.py` if
    it fits), ties by strength.
  - **H, structural and lexical:** G2's edges (weight 1.0) together with L's (their cosine),
    the same seeds and PPR.
  - **Fixed before running:** k = 8, damping 0.85, the token rules above. No tuning after
    looking; a parameter changed for a reason is reported with both runs.
  - **Rule:** an arm measurably improves the block only if it holds more priors than B0 with
    paired exact McNemar p < 0.05 at 2 or 4 KB. Also report each arm against S (the scoped
    headline) and SP against R1u.
  - **For L and H also report:** node degree (median, p99, max, top hubs), how many pool items
    lie within 2 hops of the seeds (the ceiling), and how many lessons have a lexical edge to a
    code function (the bridge the structural graph lacked).

limits: tool_calls=1100 active_min=520

- **Correction (the lead, 2026-12-08): the call graph is file to file.** The user: "the call
  graph creates edges between files based on called class/functions/methods". In A2's L and H,
  and in a re-run of G2 (as G2-file), the code side is a file graph: one node per `src` file,
  an edge A → B when code in A calls a class, function or method defined in B, weighted by the
  number of distinct such symbols; an import of B by A (the user: "or imports") is an edge
  too, weight 1 when no call joins them. Report edge counts by kind (calls, imports, both).
  The cue's named `src` files are the code seeds directly. In
  L a file node's vector is TF-IDF over the file's identifiers (definitions and calls), so a
  lesson's lexical edge lands on the file. Report G2-file beside G2 (function level, as run),
  and if your A2 `#prereg` is already committed, add this as a dated addendum before L or H
  runs.

- **Raise (the lead, 2026-12-08):** rep-scope asked at commits 8/10 for the file-graph
  addendum, its results and two spares. The deployed 0.93.2 hook still counts commits (L610
  cut 2 lands at 0.94.0's deploy). G2f-file (registry `Files` paths as row → file edges) is
  rep-scope's addition: report it labelled as such, outside the rule's family.

limits: tool_calls=1100 commits=14 active_min=520

- **A3 (the lead, 2026-12-08): the confirmation run on 89 rows, your last round (L612).** L615:
  lbl-ext's rows are on master (`6ba0e5f4`, [[plan36-rows-ext-2026-12-08]]); merge master into
  your branch first. Drop 680-B1, 0930-B1 and bug-681 (the lead's `#lead-check`): 43 new rows,
  89 in all. Re-extract the Agent calls so the nine authors first dispatched 2026-12-08 resolve
  (your `extract_prompts.py`). A new doc, `workflow/measurements/plan36-confirm-2026-12-08.md`,
  its `#prereg` committed before any arm runs on a new row.
  - **Primary, one test:** SP against B0 at 4 KB on all 89 rows, paired exact McNemar,
    p < 0.05.
  - **Secondary, one family, Holm at 0.05:** SP against B0 at 2 KB; S against B0 at 2 and 4 KB;
    R1u against B0 at 2 and 4 KB; SP against S and against R1u at 4 KB.
  - **Robustness, reported beside the primary:** the primary test without the `BSD-RL` and
    `FWD-RL` rows; on the strict 59 (no RL, no `M7-ADJ`); and on the 43 new rows alone.
  - **Descriptive only, outside every test:** reach at 1, 2 and 4 KB for B0, S, R1u, SP, SPu,
    G1, L, H, L-file and H-file on all 89.
  - **Decision:** the split block goes forward only if the primary passes and SP reaches more
    than B0 on the 43 new rows. Scoping (S) is supported only if S against B0 passes under Holm.
    Say both plainly.
  - The name-matched call graph's builtin-method hub (`pagerank.py`'s `get`, `items`, `values`)
    goes in the doc's limits; fix nothing in it now. Report once, then stop: this is your last
    round.

limits: tool_calls=1500 commits=24 active_min=760
