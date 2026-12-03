---
gmd: "0.1"
id: agent-brief-perf-checkpoint
title: "Brief: perf-checkpoint (ch-performance-tuner): a facts.log checkpoint plus segments, measured on a copy (L455)"
tags: [agent-brief, measurement, facts-log, checkpoint, plan-33]
metadata:
  node_type: brief
  created: 2026-12-02
---

# perf-checkpoint: what a facts.log checkpoint would cost and save {#root}

rel: implements -> [[plan-33-consolidation-and-gc#steps]]

You are perf-checkpoint, `ch-performance-tuner`, M lane: a read-only measurement (L455) that a
spec for plan-33 33.4 will be written from. **You change nothing in any store.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-perf-checkpoint`, branch `perf-checkpoint`, base
  master (the dispatch names the sha). Scripts in `workflow/measurements/factslog-checkpoint-2026-12-02/`,
  run with `.venv-eval/bin/python -I` on copies in a scratch dir outside the repo.
- **Read:** L455 and Q202 (`workflow/ledgers/`), plan-33 `#steps` 33.4, the inventory
  `workflow/measurements/consolidation-inventory-2026-12-02.md` `#factslog` and `#c3`,
  `Store.dump_catalog_to_log`, `_compact_factslog_if_needed`, the replay (`rmx rebuild
  --from-log`), `_snapshot_catalog`, task 17.4's verify and plan-18 18.1's fingerprint gate.
- **Copies:** CoW copies (`cp -c`) of the dev store's `catalog.read.duckdb` and `facts.log`,
  opened with duckdb `read_only=True` or as private copies; never the live files.
- **Measure:**
  - (1) checkpoint size and build time per encoding: Parquet with zstd per table (DuckDB `COPY`
    / `EXPORT DATABASE`), today's JSONL dump, and that dump compressed with what is installed;
    peak RSS each.
  - (2) Load time: a fresh catalog from the checkpoint plus a tail replay, against today's
    rebuild from the whole log.
  - (3) The verify: checkpoint + tail equals the catalog by the fingerprint gate; prove that it
    fails on a planted difference.
  - (4) Coverage: every catalog table and column against the ops replay applies; name what a
    checkpoint holds that replay cannot rebuild, and every write path that skips the log.
  - (5) History: compression ratio of old segments (the 6.7 h tail and a day).
  - (6) Consistency: can a checkpoint built from the read snapshot be tied to an exact
    `facts.log` offset, and what lock would the rotation need (read the code; do not run it live).
- **Answer:** a table per item with numbers, a recommended encoding, and the risks for the spec;
  say what you could not measure.
- **Artifact:** `workflow/measurements/factslog-checkpoint-2026-12-02.md` (GMD, repo lint clean)
  with its scripts, committed; report as text with the tables' top rows.
- **Hard rules:** read-only against every live store: copies only, no `Store()` on a live path,
  no daemon op, no `rmx` write verb; install nothing (name a missing tool as a gap); no
  filesystem search from `/`, ever; no raw prompt or query text in the repo; never delete or
  move a file outside your scratch dir.
- **Orient first:** a memory recall on facts.log compaction, replay and the 0.7.6 memory-body
  loss; context lookups on the functions above; a registry search on budget-latency and
  graph-consistency; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=400 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}
