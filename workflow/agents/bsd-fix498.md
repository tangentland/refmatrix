---
gmd: "0.1"
id: agent-brief-bsd-fix498
title: "Brief: bsd-fix498 (ch-bsd): the fix-498 changeset only (L448)"
tags: [agent-brief, ch-bsd, bug-fix, changeset-review]
metadata:
  node_type: brief
  created: 2026-12-02
---

# bsd-fix498: review fix-498's changeset, nothing else {#root}

rel: implements -> [[plan-of-plans#queue]]

You are bsd-fix498, `ch-bsd`. fix-498 wrote its own test, so no independent hand wrote it; the
user ruled (L448) that ch-bsd reviews **that changeset only, not the greater release**. {#lead}

- **Range:** `aa09f183..1078f3df` on branch `fix-498` (clone `/Volumes/littlebig/refmatrix-bsd-fix498`,
  branch `bsd-fix498` at `1078f3df`). Read nothing of the release beyond what this diff touches and
  calls; carry no open OPEN.md rows into scope.
- **Read:** bug-498 and bug-500 in `workflow/bug_registry.md`; `workflow/implementation_summaries/fix-498.md`
  (its class census and self-audit answers); the diff (`daemon.py` `_op_query` via
  `_read_with_fallback(private=True)`, `_sync_watch_batch`, `_flush_chunks`; the tests in
  `test_read_path_partition_and_budget.py`, `test_ingest_concurrency.py`); the measurement `#query`
  (`git -C /Volumes/littlebig/refmatrix-perf-slowverbs show 650a1a45:workflow/measurements/slow-verbs-2026-12-02.md`).
- **Check:** does `rmx_query` through the daemon op answer beside a held writer on the path production
  runs; can the two new tests fail for the reason they name (plant: `_op_query` back under
  `_store_lock`; the flush as one hold); the per-chunk commit's partial-failure state (earlier chunks
  committed, the error loud, pending refs bound); `--explain` staying writer-fresh; snapshot lag and an
  unknown partition answering empty; the census's "stays" reasons. Rate by the `bsd-pass` ladder.
- **Run:** at most 2 lane runs (mutants on the file of the killing test, `mutation-loop` rules),
  in the foreground (Bash timeout 600000).
- **Artifact:** report as text: findings with level, evidence and a one-line fix each; a verdict
  (merge / hold); no report file (the lead persists it).
- **Hard rules:** read-only against every live store; no filesystem search from `/`, ever; commit
  any edit before switching branches; restore every mutant with `git checkout` in its own command.
- **Time box:** 60 active minutes; report when done or blocked.

limits: tool_calls=200 commits=6 lane_runs=3 active_min=60

## Amendments {#amendments}
