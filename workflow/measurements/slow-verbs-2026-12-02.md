---
gmd: "0.1"
id: slow-verbs-2026-12-02
title: "Why rmx_context, rmx_query, rmx_memory_recall and rmx_ingest are declared slow: their measured latency and the cause of each tail"
tags: [measurement, performance, plan-24, latency, verbs]
metadata:
  node_type: measurement
  created: 2026-12-02
---

# Slow verbs: declared bounds against measured latency {#root}

rel: implements -> [[agent-brief-perf-slowverbs]]
rel: evidence-for -> [[task-24.4-generated-mod-surface]]
rel: depends-on -> [[hook-cost-baseline]]

A declared `@verb(timeouts=...)` is a ceiling, not a latency. 24.4 computes each verb's mode from that ceiling (`submit` over 25 s, else `sync`), and 24.5 R3 lists `rmx_context` (60 s), `rmx_query`, `rmx_memory_recall` and `rmx_ingest` (30 s each) as over the mod's 25 s budget. This note measures what the four take. Base `196252e3`; read-only; no `src/` change. Counts and hashes only: no prompt or query text is stored here. {#why}

## Answer {#answer}

None of the four is slow at its median. Three of the four hold a 25 s bound at their p99 today; `rmx_query` does not, and the cause is not its work. {#answer-lead}

| verb | declared | real p50 (30 d, MCP route or its nearest source) | real worst seen | dominant tail cause (measured) | would a 25 s bound hold for p99? |
|---|---|---|---|---|---|
| `rmx_context` | 60 s | 3.5 s MCP (n=17); 1.2-1.6 s warm in live probes | 5.5 s logged; 13.3 s in a probe under my own load | the first call after a catalog write rebuilds the 157k-node adjacency graph (+2.4 s on a quiet copy, +3 s loaded) and spends its 3 s rerank budget doing so | yes, about 4x margin |
| `rmx_query` | 30 s | 0.05 s (live probes; the MCP route is not logged) | **42.2 s** in 1 of 53 probes | the daemon op holds `_store_lock`, so it queues behind a watch flush (a flush of 2 new docs holds the lock 8.8 s on a copy; 60 s seen live) | **no**: 1 of 53 probes passed 25 s |
| `rmx_memory_recall` | 30 s | 0.59 s MCP (n=74) | 2.0 s logged; 1.7 s in a probe | none in the MCP route: it reads the replica and the hub's shared workers, never the writer. Its fallback daemon leg holds `_store_lock` (not sampled during a hold) | yes |
| `rmx_ingest` | 30 s | enqueue 5.7-6.6 ms (throwaway daemon) | not logged | none: the op registers a job and returns; the job runs on after the reply | yes (the reply is a job id) |

The number that decides 24.4 is `rmx_query`: its 30 s declaration is not generous, because the op can wait on the writer. The CLI twin of `rmx query` hides this: it reads the snapshot in process (p99 0.08 s), so its log says nothing about the MCP route. {#answer-decision}

## Method {#method}

- **Logs.** Copies of the dev tree's `.refmatrix/cli.log`, `query.log`, `rmxd.log` and of `~/.refmatrix/cli.log`, `query.log`, `rmxd.log`, `hub.log`, taken 2026-12-02 10:00 and kept outside the repo (they hold prompt text). Window: 30 days to 2026-12-02T10:00 (rows from 2026-11-02). Percentiles are nearest-rank over `latency_ms`.
- **Live probes.** Read ops only, through the DEPLOYED client (`~/refmatrix/.venv/bin/python`, `daemon.call(..., retries=0)`) against the live daemon's socket: `context` (degree 1, the payload `verbs.context` sends), `query`, `memory_recall`, plus `ping` and `mem_mirror_status`. 53 cycles, one of each about every 14 s, 10:06-10:20, machine load 4-11 on 16 cpus with test lanes running; 24 earlier context calls at 10:04-10:05. No `rmx` write, no `Store()` on a live catalog, no daemon on the live store. A watcher recorded the mtimes of `facts.log` and `adjacency.cache.json` beside the probes.
- **Profiles.** On a copy: `catalog.read.duckdb` (2.05 GB), `vectors/` and `adjacency.cache.*` copied to a short root; `Store(read_only=True)` under `.venv-eval` with the clone's `src/`; one writable copy-on-write clone (`cp -c`) for the flush test. Numbers from the copy are file-backed, not the daemon's in-memory mirror.
- **Throwaway daemon.** A daemon under a temp root with `HOME` redirected (no hub), for the `ingest_path_start` enqueue.
- Scripts: `workflow/measurements/slow-verbs-2026-12-02/`. {#method-list}

## Per-verb distributions {#distributions}

30 days, both stores (the home store adds 2 rows). `over 25 s` counts rows whose `latency_ms` exceeded 25 000. The MCP routes of `rmx_query` and `rmx_ingest` write no `query.log` row (`verbs.query` and `verbs.ingest` call `_call` only), so those two have no logged MCP distribution; their CLI twins differ in route (below). {#dist-lead}

| verb path (log, key) | n | p50 s | p95 s | p99 s | max s | over 25 s | note |
|---|---|---|---|---|---|---|---|
| `rmx_context`, MCP route (`query.log` context / context-mcp) | 17 | 3.52 | 5.53 | 5.53 | 5.53 | 0 | daemon op, rerank budget 3 s |
| `rmx context` CLI twin (`query.log` context / context-replica) | 173 | 0.71 | 2.96 | 4.30 | 5.74 | 0 | in-process snapshot read, no rerank |
| `rmx context` CLI twin (`cli.log`, source agent) | 176 | 0.79 | 3.02 | 4.42 | 5.87 | 0 | |
| `rmx_query`, MCP route | 0 | - | - | - | - | - | not logged |
| `rmx query` CLI twin (`query.log` dsl / query-replica) | 20 | 0.06 | 0.08 | 0.08 | 0.08 | 0 | snapshot read, not the daemon op |
| `rmx query` CLI twin (`cli.log`, source agent) | 21 | 0.09 | 0.22 | 1.12 | 1.12 | 0 | |
| `rmx_memory_recall`, MCP route (`query.log` recall / memory-recall-mcp, query mode) | 74 | 0.59 | 1.33 | 2.00 | 2.00 | 0 | |
| `rmx memory recall` CLI, agent query (`query.log`, query mode) | 170 | 1.25 | 2.54 | 3.59 | 5.04 | 0 | |
| `rmx memory recall` CLI, hook `--stdin-json` (`query.log`) | 1524 | 2.19 | 5.06 | 5.15 | 10.72 | 0 | the hook's 5 s budget; 141 rows at 4.5 s or more |
| `rmx memory recall` CLI, session-start (`query.log`) | 30 | 0.10 | 0.30 | 0.41 | 0.41 | 0 | |
| `rmx memory recall` CLI (`cli.log`, source agent) | 183 | 1.12 | 2.54 | 5.04 | 10.73 | 0 | |
| `rmx memory recall` CLI (`cli.log`, source hook) | 1560 | 2.17 | 5.07 | 5.15 | 9.24 | 0 | |
| `rmx_ingest`, MCP route (enqueue) | 0 | - | - | - | - | - | not logged |
| `rmx ingest-gmd` CLI twin, BLOCKING (`cli.log`, source agent) | 17 | 23.16 | 1000.94 | 1000.94 | 1000.94 | 8 | blocks to the job's end; the verb returns a job id |
| `rmx ingest-gmd` CLI, hook (`cli.log`, source hook) | 36 | 0.05 | 0.28 | 2.84 | 2.84 | 0 | SessionStart bridge |
| `rmx reingest` CLI, BLOCKING (`cli.log`, source agent) | 9 | 0.00 | 3796.34 | 3796.34 | 3796.34 | 2 | |

Background ingest jobs, from `rmxd.log` `ingest-progress` lines (max `elapsed` per job id): 302 jobs in 30 days, p50 1 s, p95 40 s, max 3083 s, 35 over 25 s. These are job lengths, not the verb's wait: the verb returns before the job runs. Refusals (`ingest already active`): 21 in 30 days, answered at once. {#dist-jobs}

## rmx_context {#context}

**What it takes.** The MCP route logged 17 calls in 30 days: 2.63 to 5.53 s, median 3.52 s, none under 2.6 s. The same 17 refs replayed through the daemon op (two passes, read-only, 34 calls) took 0.31 to 1.74 s, median about 0.9 s. So the logged 3.5 s is not the refs; it is the daemon's state at the time of the call. {#context-what}

**Live probes (53 calls).** p50 1.62 s, p95 8.1 s, max 13.3 s. Split by whether `facts.log` grew since the previous context call (watcher; 35 calls after it started):

| since the previous call | n | median s | range s | rerank outcome |
|---|---|---|---|---|
| a catalog write happened | 4 | 4.49 | 3.89-5.17 | all 4: `rerank skipped: rerank budget already spent; BM25 order kept` |
| no write | 31 | 1.61 | 1.25-3.72 | reranked (the 3.2 and 3.7 s calls followed a rebuild at 10:10:19 while I ran probes of my own) |

{#context-split}

**Cause, measured.**
1. The op opens a per-call snapshot Store (`_read_with_fallback(..., private=True)`, `daemon.py:5602`), so the in-process adjacency cache never survives a call. The only reuse is the on-disk tier `adjacency.cache.npz`, keyed by `facts.log` size (`pagerank.py` `cached_adjacency`).
2. `facts.log` grew at 10:04:28; the first context call after it ran 3.95 s and rewrote the npz at 10:04:47. `facts.log` grew at 10:10:07; the npz was rewritten at 10:10:19 (watcher mtimes).
3. On the copy, in process, no rerank: adjacency from a valid disk tier 0.033 s; a call on a fresh Store with a valid disk tier 0.75-1.0 s; the same call with the disk tier stale 3.31 s; the same Store again 0.70 s. The rebuild is `build_adjacency` (1 864 461 `add` calls over 156 967 nodes; 4.4 s of a 6.1 s cold call under cProfile).
4. The rerank budget is 3.0 s from the op's start (`_context_rerank_budget_s`, `daemon.py:5546`). A call that spends it on the rebuild reaches the reranker with none left, skips it, and returns a BM25-ordered answer with a warning. The rerank itself is cheap: 0.165 s for the recall pool on the hub's worker (copy profile), and the warm probes rerank inside 1.2-1.6 s in total.
5. Writes are frequent: 2225 `watch flush` lines in 30 days (median 95 a day, max 270), each growing `facts.log`. The CLI twin shows the same two modes: 41 of 173 `context-replica` rows (24%) took 2 to 6 s, the rest 0.5 to 1 s. {#context-cause}

**Not explained.** All 17 MCP rows were slow, and two pairs, 4 s apart, were both slow (2026-11-30 06:56:46 and :50; 13:22:33 and :37). A write between the calls of each pair would explain it; I cannot see one in the logs. {#context-gap}

## rmx_query {#query}

**What it takes.** The work is small: on the copy, nine DSL expressions took 0.016 to 0.20 s, `NOT mentions:...` over 165 073 entities 0.11 s, a six-way OR 0.20 s. In the live probes the daemon op took p50 0.05 s, 51 of 53 under 0.2 s. {#query-work}

**The tail.** Two probes were slow: 6.84 s at 10:15:08 and **42.23 s** at 10:16:52. Each returned at the second a `watch flush` line was logged (`rmxd.log` 10:15:08 and 10:16:52), and `facts.log` grew every second from 10:14:52 to 10:15:08 and from 10:15:54 to 10:16:54. The recall and context probes beside them were not delayed. {#query-tail}

**Cause, from the code and a measured hold.**
1. `_op_query` runs `with d._store_lock, d._st().with_partition(...)` (`daemon.py:5400`): it reads the WRITER, so it queues behind every holder. `context` and `memory_recall`'s first leg read the snapshot or the mirror and do not.
2. The watch flush holds that lock for the whole `sync_files` of its batch (`daemon.py:3444-3460`). On a copy-on-write clone of the 2.05 GB catalog, `sync_files` of two new GMD docs took 8.75 s, 7.77 s of it in DuckDB `execute`; `upsert_entity` ran 115 times for 6.1 s (53 ms a call).
3. A flush's hold grows with its batch: 30 days of flushes had a median of 1 path, p95 7, max 190. The live flush that stalled the 42 s probe wrote for 60 s.
4. `partition_list` also takes `_store_lock` (`daemon.py:5035`), but `memory_partition` reads the snapshot first and asks the daemon only when no snapshot exists. {#query-cause}

**Why the logs do not show it.** `rmx query` on the CLI reads the snapshot in process unless `--explain`; the MCP verb always calls the daemon op. The 20 `query-replica` rows (p99 0.08 s) measure a different route. {#query-hidden}

## rmx_memory_recall {#recall}

**What it takes.** MCP route, 74 query-mode calls in 30 days: p50 0.59 s, p99 2.0 s. The verb's first leg reads the replica snapshot in the caller's process and embeds and reranks on the hub's shared workers (`verbs.py:1588`, `recall.replica_memory_recall`); it never takes the writer lock. On the copy: 0.22 s a call warm (embed 14 ms, rerank 165 ms, SQL about 30 ms), 0.98 s for the first call in a process (opening the replica). {#recall-what}

**Daemon leg (the fallback).** 53 probes: p50 0.45 s, p95 0.88 s, max 1.69 s. `_op_memory_recall` holds `_store_lock` across the dense search and the rerank doc collection (`daemon.py:7222`), so this leg has the `rmx_query` exposure. No probe landed inside a flush hold; this is unmeasured, not clean. {#recall-daemon}

**The hook route** is the same code under the hook's 5 s budget. p50 2.19 s, p95 5.06 s (the budget), max 10.72 s; 141 of 1524 rows at 4.5 s or more. The quiet fixture timing of the same command is 0.85 s (`hook-cost-baseline`), so the live median is 2.6 times it.
- Not the writer: an `rmxd.log` flush event within 45 s of the call was as common for the slow rows (22%) as for the fast (26%); ingest, hook-drain, compaction and start events together 23% against 29%.
- Concurrency: with 2 or more other recall, scan or context calls running, p50 was 4.32 s (n=42), against 1.92 s alone (n=48) and 2.19 s with one (n=1433).
- Cold model load: 19 hub worker warm-ups in 30 days, 17 of them 2.4-4.8 s; 2026-11-25 7.1 s; **2026-11-03 102.3 s** (embed) and 9.4 s (rerank), once. A call that arrives while the worker loads waits for it. {#recall-hook}

## rmx_ingest {#ingest}

The verb returns a job id and no work (`verbs.ingest`: `ingest_path_start` or `embed_start`). The op checks the target, takes `_ingest_jobs_lock` only, registers the job and submits it to the bg pool (`daemon.py:4460`, `4484`, `_register_ingest_job`); it never touches `_store_lock`. On a throwaway daemon, three runs: enqueue 5.7 to 6.6 ms; a second start while one runs refused in 0.7-1.2 ms; `embed_start` refused in 1.0-4.9 ms; a status poll 0.2 ms; a 4-file job finished in 0.51 s and the next start was accepted in 0.4 ms. {#ingest-what}

The slow `ingest` numbers belong to the CLI twin, which blocks to the end of the job (agent-sourced `ingest-gmd`: p50 23 s, max 1001 s; `reingest` max 3796 s), and to the background job itself (above). Neither is the verb's wait. {#ingest-twin}

## Would a bound at or under 25 s hold at p99 today {#bound}

| verb | evidence | verdict |
|---|---|---|
| `rmx_context` | MCP max 5.5 s (n=17); probes 53, max 13.3 s only under my own concurrent profiling; rerank already bounded at 3 s inside the op | holds; a cold call returns an unreranked answer at 4-5 s, not a late one |
| `rmx_query` | 1 of 53 probes at 42.2 s, 1 at 6.8 s; the hold scales with a flush's batch (up to 190 paths) | **does not hold**; needs the op off the writer lock |
| `rmx_memory_recall` | MCP max 2.0 s (n=74); daemon leg max 1.7 s; a cold hub worker once took 102 s | holds, except in a worker cold-load window; the daemon leg is exposed to a flush hold |
| `rmx_ingest` | enqueue in milliseconds | holds |

{#bound-table}

## Candidates (named, not measured as fixes) {#candidates}

- **`rmx_query`**: serve `_op_query` from the mirror or the snapshot as `context` does, or give it the CLI's replica route; removes the dependence on `_store_lock`. A mod `submit` mode would not help a read that is only waiting for a lock.
- **`rmx_context`**: refresh the adjacency in the daemon when the snapshot refreshes (it already runs after every write batch), so the first call after a write meets a warm cache; or key the disk tier by something a write does not change. Either would also restore the rerank on those calls.
- **Flush hold**: the hold is `upsert_entity` at 53 ms a call on a 2 GB catalog; shorter holds, or yielding the lock between files as the ingest jobs do, would bound every writer-lock waiter at once.
- **`rmx_memory_recall` daemon leg**: take the dense search off `_store_lock`, as the prefilter already is.
- **Cold hub worker**: the one 102 s window; a 25 s bound turns it into a typed busy error rather than a late answer. {#candidates-list}

## Not measured {#unmeasured}

- The MCP routes of `rmx_query` and `rmx_ingest` have no log; their numbers come from probes (query) and a throwaway daemon (ingest), not from real agent calls.
- Under a held writer lock: the daemon recall leg and the ingest enqueue were not sampled during a flush. The enqueue's only lock is `_ingest_jobs_lock`, plus a free bg-pool worker; a saturated bg pool (12 workers) was not tried.
- An ingest job's own duration at real size: the throwaway daemon aborted on the objc fork-safety check until `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES` was set (crash reports 10:09:19-10:09:43), and its 4-file job (0.51 s) is not representative. The job durations above are from `rmxd.log`.
- The daemon's in-memory mirror: profiles are file-backed. The live daemon's RSS was 5.4 GB; a mirror refresh's CPU cost against concurrent reads was not separated.
- Why all 17 logged MCP context calls are slow (see [[#context-gap]]), and whether `facts.log` grew between each pair.
- Historical flush hold times: `rmxd.log` logs a flush at its end only. One copy measurement (8.75 s) and two live bursts of continuous `facts.log` growth (16 s and 60 s) are all I have.
- `scan-prompt` is not one of the four verbs; its tail (p50 4.19 s, p99 22.8 s, 5 of 1510 over 25 s) was not diagnosed. {#unmeasured-list}

## Commands {#commands}

All under `workflow/measurements/slow-verbs-2026-12-02/`; logs and probe outputs stay in the session scratch area. Probe phrases for recall come from a file named by `RMX_PROBE_PHRASES`, one per line, never from the repo.

- Distributions: `python3 -I final_tables.py` (needs the four log copies under `logs/`).
- Live probes: `~/refmatrix/.venv/bin/python -I live_poll.py <out.jsonl> 840`, with `statwatch.py <out.jsonl> 700` beside it; the first 24 context calls: `live_time.py`.
- Context profile: `.venv-eval/bin/python -I prof_ctx.py prof` and `prof_adj.py`; query `prof_query.py`; recall `prof_recall.py prof`; flush `prof_flush.py` on a `cp -c` clone.
- Replay of the logged refs through the daemon op: `replay_ctx.py`. Correlations: `conc.py`, `corr.py`. Ingest enqueue: `ingest_time.py` with `OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES`. {#commands-list}
