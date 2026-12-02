---
gmd: "0.1"
id: agent-brief-perf-slowverbs
title: "Brief: perf-slowverbs (ch-performance-tuner): measure and diagnose rmx_context, rmx_query, rmx_memory_recall, rmx_ingest latency"
tags: [agent-brief, measurement, performance, plan-24]
metadata:
  node_type: brief
  created: 2026-12-02
---

# perf-slowverbs: why are four verbs declared slow? {#root}

rel: implements -> [[plan-of-plans#queue]]

You are perf-slowverbs, `ch-performance-tuner`, on the M lane (read-only measurement; no `src/`).
24.4's spec review (arch-244) proposes a new store-side mechanism because `rmx_context` declares
60 s and `rmx_query`, `rmx_memory_recall`, `rmx_ingest` 30 s, over the mod's 25 s synchronous
budget. The user asked: why are they slow? Measure first: a declared bound is a ceiling, not a
latency, and no mechanism is named before it is measured. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-perf-slowverbs`, branch `perf-slowverbs`, base
  master (the dispatch names the sha). Work files in the clone's `workflow/measurements/`.
- **Read first:** `workflow/measurements/hook-cost-baseline.md` (24.0: wait per prompt p50 3.8 s,
  p95 38 s); `docs/PERFORMANCE.md`; the four verbs in `src/refmatrix/verbs.py` and their
  `timeouts=` (24.2a R13); 24.5 R3 (`plan-24-mod-transport-tasks/task-24.5-mod-core.md`).
- **Measure (1): what they take today.** Copy (never open in place) the dev tree's
  `/Users/tholley/claude_tools/refmatrix/.refmatrix/cli.log` and `query.log` and
  `~/.refmatrix/cli.log` into your clone's scratch area; per verb and its CLI twin
  (`context`, `query`, `memory recall`, `ingest`), by `source` (hook / cli / mcp) and over the
  last 30 days: count, p50, p95, p99, max of `latency_ms`, and how many exceeded 25 s.
- **Measure (2): where the slow ones spend it.** For the cases over 5 s: which leg (daemon
  queue wait, DuckDB, the embedder / reranker workers via the hub's `models.sock`, a cold model
  load, the replica snapshot, a busy-daemon retry, grep fallback). Use the existing logs
  (`rmxd.log`, `query.log` fields) first; profile only on a throwaway copy of the store (copy
  `catalog.read.duckdb` to the scratch area, `read_only=True`, under `.venv-eval`), or a test
  store under a short `mkdtemp()` root. Never `rmx` writes, never a daemon on the live store.
- **Answer:** per verb: its real distribution, the dominant cause of its tail with evidence (log
  lines, a profile), whether a bound at or under 25 s would hold for its p99 today, and what a
  fix would be (one line each; name it as a candidate, not a claim, unless measured). Say
  plainly what you could not measure.
- **Artifact:** `workflow/measurements/slow-verbs-2026-12-02.md` (GMD; numbers with their
  source and command), committed; report as text with the per-verb table and the causes.
- **Hard rules:** read-only against every live store (copies only; `scripts/rmx-master` read
  verbs); no filesystem search from `/`, ever; raw prompts and query text never go into the
  repo (counts and hashes only); no `src/` change.
- **Orient first:** a memory recall on latency, the embedder workers and hook cost; context
  lookups on `build_context`, `memory_recall`, `ingest_path`, `daemon.call`; a registry search on
  the budget-latency family; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=300 commits=6 lane_runs=2 active_min=90

## Amendments {#amendments}
