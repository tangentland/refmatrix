---
gmd: "0.1"
id: plan36-scope-baseline-2026-12-08
title: "Plan 36's scoped block against an unscoped baseline and stale-marked variants, on 36.5's 46-row replay (pre-registered)"
tags: [measurement, context, plan-36, injection, scope, drift, replay]
metadata:
  node_type: measurement
  status: pre-registered
  created: 2026-12-08
---

# Does scoping beat an unscoped block, and do stale marks matter? {#root}

rel: implements -> [[agent-brief-rep-scope]]
rel: derives-from -> [[plan36-replay-2026-12-07]]
rel: evidence-for -> [[read-time-drift-2026-12-08#change-read]]

**Question (the user, 2026-12-08).** "If scoping doesn't measurably improve the 46-item block,
the whole effort is speculative." On [[plan36-replay-2026-12-07]]'s harness, does the scoped
block (S) hold more of the 46 priors than an unscoped block (B0) of the same bytes? And does
marking or demoting stale items change what S holds? Results are not yet written: this file
holds only the pre-registration, committed before any arm ran. {#question}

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
