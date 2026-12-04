---
gmd: "0.1"
id: agent-brief-perf-relform
title: "Brief: perf-relform (ch-performance-tuner): prose vs sparse rows vs dense grid as a model's relational context (POP row 1y)"
tags: [agent-brief, measurement, context, format]
metadata:
  node_type: brief
  created: 2026-12-04
---

# perf-relform: which subgraph form a model reads best {#root}

rel: implements -> [[plan-of-plans#queue]]

You are perf-relform, `ch-performance-tuner`, on a **read-only measurement** (POP row 1y, L478):
which rendering of a subgraph lets a model answer relational questions most accurately per
token. Its winner is an input to 24.6's injection spec. You change no `src/`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-perf-relform`, branch `perf-relform`, base
  master (the dispatch names the sha). Store access: copy the dev tree's
  `.refmatrix/catalog.read.duckdb` to a short `mkdtemp()` root and read the copy (read-only);
  `scripts/rmx-master` read verbs for anything else.
- **Read:** L478; `src/refmatrix/context.py` (`build_context`, its bundle and its text
  rendering: the path users run); `.refmatrix/PRIMER.md`'s format; the memory
  `project_agent_rmx_pull_baseline_2026_12_01`.
- **Build:** 5 real subgraphs from the copy (a hub function, a memory with its `rel:` edges, a
  bug's files and rules, a doc section's links, a mixed neighbourhood), 12-30 entities each.
  Render each three ways from the SAME bundle `build_context` produces: (P) the current prose /
  text output; (S) labeled sparse rows: a legend of purpose-named cell codes, one row per entity
  naming only its non-empty cells as `code:label`, row totals, ranked rows first, the rest
  listed by id; (G) a dense grid with a legend. Write 8 relational questions per subgraph with
  answers computed from the graph (membership, two-hop, which rule governs X, what supersedes
  what, counts).
- **Readers:** spawn reader subagents (Task), one per (subgraph, form, model) with the rendering
  and the questions only: models Opus and Sonnet; 5 x 3 x 2 = 30 readers, effort low.
- **Measure:** accuracy per form and model, the rendering's bytes and tokens, accuracy per
  1,000 tokens, and the error kinds (a wrong column, a missed row, an invented edge).
- **Artifact:** `workflow/measurements/relational-context-form-2026-12.md` (GMD): the table, the
  renderers and questions committed beside it, a recommendation with its numbers. Report as
  text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; no external calls beyond the reader subagents.
- **Orient first:** a memory recall on injection presentation, the PRIMER and the agent-pull
  baseline; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=300 commits=8 lane_runs=1 active_min=150

## Amendments {#amendments}

**2026-12-04, the lead: cut for usage (the user: short on weekly usage).** Replaces the build,
readers and time box above: 3 subgraphs (not 5), 6 questions each; forms P and S on all three,
G on one only; **readers: Sonnet only, effort low, ONE reader per form** answering every
subgraph of that form in one call (3 readers in all, not 30). Keep your own work lean: no
exploratory reruns, one commit of renderers + questions + results. {#amend-usage}

limits: tool_calls=120 commits=4 lane_runs=0 active_min=60
