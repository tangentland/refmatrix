---
gmd: "0.1"
id: agent-brief-perf-consolidate
title: "Brief: perf-consolidate (ch-performance-tuner): inventory of logs, events and garbage across every store (L444)"
tags: [agent-brief, measurement, retention, garbage-collection]
metadata:
  node_type: brief
  created: 2026-12-02
---

# perf-consolidate: what grows, what is garbage, what reclaims it {#root}

rel: implements -> [[plan-of-plans#queue]]

You are perf-consolidate, `ch-performance-tuner`, on the M lane: a read-only inventory (L444, the
user's Q196 answer plus "garbage collection too"). It feeds a plan the lead writes. **You delete,
compact, vacuum or rotate nothing.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-perf-consolidate`, branch `perf-consolidate`,
  base master (the dispatch names the sha). Work files in the clone's `workflow/measurements/`.
- **Stores:** the dev store `/Users/tholley/claude_tools/refmatrix/.refmatrix`, the hub home
  `~/.refmatrix` (its global store under it), and the fleet from the known roster
  (`scripts/rmx-master projects` or the hub registry), never by walking a tree.
- **(1) Logs and events:** every append-only file (`facts.log`, `cli.log`, `query.log`,
  `recall-events.jsonl`, `rmxd.log`, `sync.log`, `helix.log`, `hook_failures.jsonl`,
  `learn.queue.jsonl`, the agent launch and limits ledgers, `hub.log`, the bus, STM rings and
  focus files, and any other you find in those dirs): size, growth per day (first and last row
  timestamps, or mtime history), its writers and readers (`rmx context` / `rmx grep` the name),
  whether it is a source of truth (`facts.log` replays the catalog) or telemetry, the retention
  code that touches it (`jsonl_ledger.reap`, `learn_queue.rotate`, the daemon's facts.log
  compaction tick, bus retention, `reap_handoffs`, STM prune) and whether it works. Explain from
  `rmxd.log` lines why the dev store's `facts.log` is 643 MB against the 256 MiB trigger.
- **(2) Garbage:** catalog files and slots (A/B/read sizes, free and unreclaimed space read from a
  COPY with duckdb `read_only=True` under `.venv-eval`), orphaned rows (entities whose file is
  gone, linkage rows to missing entities), Lance vectors with no entity, bitmap cells, the
  adjacency cache, backups under `~/.refmatrix/backups`, handoffs and save-states, `stm/`, lane
  worktrees and `/Volumes/littlebig/refmatrix-*` clones (count and size only), test temp roots.
  Name what existing commands reclaim each (`vacuum`, `prune-noise`, `forget`, compaction).
- **Answer:** one table per part: item, size, growth/day, class (source of truth / telemetry /
  operational / ledger / garbage), current retention or reclaim and whether it works, and a
  proposed policy (one line, a candidate). Then the defects found (retention that does not fire,
  a file with no bound) as candidate bug rows with evidence. Say what you could not measure.
- **Artifact:** `workflow/measurements/consolidation-inventory-2026-12-02.md` (GMD), committed;
  report as text with the two tables' top rows and the defects.
- **Hard rules:** read-only against every live store: copies only, never `Store()` or a daemon op
  that writes; no `rmx` write verb; no filesystem search from `/`, ever; no raw prompt or query
  text in the repo (counts, sizes, hashes); never delete or move a file.
- **Orient first:** a memory recall on retention, compaction, vacuum and the cliquet repair;
  context lookups on `jsonl_ledger`, `learn_queue`, `_start_factslog_compact_tick`, `vacuum`;
  a registry search on silent-failure and budget-latency families; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=400 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}
