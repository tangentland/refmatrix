---
gmd: "0.1"
id: agent-brief-bsd-fix499
title: "Brief: bsd-fix499 (ch-bsd): the fix-499 changeset only (L448)"
tags: [agent-brief, ch-bsd, bug-fix, changeset-review]
metadata:
  node_type: brief
  created: 2026-12-02
---

# bsd-fix499: review fix-499's changeset, nothing else {#root}

rel: implements -> [[plan-of-plans#queue]]

You are bsd-fix499, `ch-bsd`. fix-499 wrote its own test, so no independent hand wrote it; the
user ruled (L448) that ch-bsd reviews **that changeset only, not the greater release**. {#lead}

- **Range:** `aa09f183..e929ccac` on branch `fix-499` (clone `/Volumes/littlebig/refmatrix-bsd-fix499`,
  branch `bsd-fix499` at `e929ccac`). Read nothing of the release beyond what this diff touches and
  calls; carry no open OPEN.md rows into scope.
- **Read:** bug-499 in `workflow/bug_registry.md`; `workflow/implementation_summaries/fix-499.md`;
  the diff (`daemon.py` `_warm_adjacency` / `_start_adjacency_warm` / `_snapshot_catalog`,
  `pagerank.py` `_adj_freshness` / `cached_adjacency` / `_ADJ_BUILD_LOCK`, `store.py`
  `_snapshot_ident`, `tests/test_adjacency_cache.py`); the measurement `#context`
  (`git -C /Volumes/littlebig/refmatrix-perf-slowverbs show 650a1a45:workflow/measurements/slow-verbs-2026-12-02.md`).
- **Check:** does the fix do what it claims on the path production runs (a real daemon's first
  `context` after a write); can the two new tests fail for the reason they name (plant the
  mutant: the warm thread off, the old cache key); the warm thread's lifecycle (start, stop,
  shutdown, a snapshot swap mid-build, an exception: loud, never silent); the lock and the
  build race; anything the fixer's own test would not see. Rate by the `bsd-pass` ladder.
- **Run:** at most 2 lane runs (mutants on the file of the killing test, `mutation-loop` rules),
  in the foreground (Bash timeout 600000).
- **Artifact:** report as text: findings with level, evidence and a one-line fix each; a verdict
  (merge / hold); no report file (the lead persists it).
- **Hard rules:** read-only against every live store; no filesystem search from `/`, ever; commit
  any edit before switching branches; restore every mutant with `git checkout` in its own command.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=200 commits=6 lane_runs=3 active_min=60

## Amendments {#amendments}
