---
gmd: "0.1"
id: consolidation-inventory-2026-12-02
title: "Inventory of logs, events and garbage across every store (L444): what grows, what is garbage, what reclaims it"
tags: [measurement, retention, garbage-collection, facts-log, catalog, lance, p1]
metadata:
  node_type: measurement
  created: 2026-12-02
---

# Inventory of logs, events and garbage, 2026-12-02 {#root}

Read-only inventory by `perf-consolidate` (`ch-performance-tuner`) for L444 (the user's Q196
answer "Inventory now, then a plan", plus "garbage collection too"). Base master `047d5fce`.
Nothing was deleted, compacted, vacuumed or rotated; every catalog read is on a copy opened
`read_only=True` under `.venv-eval`; every log read is a read of the live file. Measured
2026-12-02 between 10:15 and 10:45 PST. The lead writes the plan from these numbers. {#lead}

rel: depends-on -> [[agent-brief-perf-consolidate#root]]
rel: evidence-for -> [[plan-18-duckdb-store-maintenance#root]]
rel: evidence-for -> [[plan-17-nightly-store-maintenance#root]]
rel: related-to -> [[bug_registry#bug-219]]

## Answer first {#answer}

1. **The dev `facts.log` is over its trigger because the trigger cannot be met.** The smallest
   log the catalog can produce, the compaction snapshot, is 629,500,672 bytes (600.3 MiB), 2.35
   times the 268,435,456-byte gate. Every compaction since 2026-10-15 (55 of 55) lands over the gate, so the
   daemon sets a floor at 1.25 times the snapshot (now 786,875,840 bytes, 750.4 MiB) and the
   gate is dead; the log oscillates between 600 and 750 MiB. The daemon compacts about twice a
   day, each time rewriting the 520 to 600 MiB snapshot under `_store_lock` (16.7 s, 2.4 GiB
   peak RSS, measured on a copy). See [[#factslog]].
2. **Most of what grows is not information.** In the 6.7 h since the last compaction, 99% of
   re-linked edges carry the key and the weight they had, and 71.5% of entity events repeat the
   previous event of the same entity. About 85% of the tail's bytes are such rewrites. The same
   rewrites leave one dead row per upsert in the DuckDB catalog: `entities` holds 17.0 M row
   slots for 211,244 live rows, and the catalog file is 1,951 MiB where a rebuild of the same
   data is 270 MiB. See [[#c1]] and [[#c4]].
3. **Garbage is measured in GiB, logs in MiB.** Reclaimable and measured: catalogs 2.42 GiB
   (4.84 GiB with the read snapshot copies), backups 12.3 GiB under the hub home and the dev
   store, 22.3 GiB of non-clone dirs on littlebig (15.3 GiB of them `refmatrix-backup-*` store
   copies), 24.4 GiB under the claude temp root, Lance version metadata 184 MiB apparent (257 MiB
   of disk blocks) in the dev store. The telemetry logs that grow forever total about 230 MiB in
   the dev store.
4. **Retention that fires:** the facts.log tick (but its gate is dead), the three
   `jsonl_ledger` ledgers and `reap_handoffs` (their stamps are current; no row is old enough yet
   to show a deletion). **Retention that does not exist:** `cli.log`, `query.log`,
   `recall-events.jsonl`, `rmxd.log`, `sync.log`, `helix.log`, the launchd stdout and stderr
   logs, STM rings, `curator.spool`, `hook_failures.jsonl` (bug-333), Lance version history,
   backups, littlebig clones, test temp roots. See [[#retention-audit]].

## Method and limits {#method}

- Roster: the eight launchd daemon plists in `~/Library/LaunchAgents` (never a tree walk):
  `refmatrix` (the dev store), `tholley` (the hub home `~/.refmatrix`, whose global store sits
  in it), `atldb`, `atlftpd`, `cliquedb`, `cliquet`, `orderly`, `viascope`. The hub's
  `registry.json` (2026-07-10) lists only three of the eight roots.
- Catalog numbers come from the eight `catalog.read.duckdb` snapshots copied to a scratch dir
  (mtime 02:14 to 10:16) and opened `read_only=True` with `memory_limit` and `threads` set.
  "Live" is `count(*)`; "slots" is `duckdb_tables().estimated_size`, which counts deleted rows
  still held in row groups (verified on a scratch table, [[#c1]]).
- Reclaim estimates are a rebuild of the copy into a fresh file through `init_catalog` (the real
  schema, primary keys and indexes), with orphan evidence and pagerank rows dropped (and, for
  the dev store, also without dropping them). Nothing was applied to a live store. The rebuilt
  files carry the `init_catalog` schema only: `idx_entities_canonical` is created later by
  `Store._connect()`, so each estimate is a few MiB low; row counts per table were checked
  against the source, nothing else was compared.
- `dump_catalog_to_log` was timed in a fresh process on a throwaway root holding a copy of the
  dev catalog (production function, no contention, no daemon).
- Growth per day is from row timestamps where a log has them (a full scan, last 7 and 30 days),
  from `rmxd.log` compaction lines for `facts.log`, and from dated catalog backups for the
  catalog. Logs with no timestamps (launchd stdout and stderr) are sized only.
- Scripts and raw outputs: `workflow/measurements/consolidation-inventory-2026-12-02/`
  ([[#scripts]]). No prompt or query text is stored in them.

## Why the dev facts.log is 643 MB against a 256 MiB trigger {#factslog}

| fact | value | source |
|---|---|---|
| gate (`RMX_FACTSLOG_MAX_BYTES` default) | 268,435,456 B (256 MiB) | `daemon.py:2691` |
| log at 10:16 | 678,296,017 B (646.9 MiB); 702 MB at 10:33 | `stat` |
| last compaction | 2026-12-02 03:15:09, 787,371,886 to 629,500,672 B | `rmxd.log` |
| snapshot content | link 2,193,427 events 457.6 MB (72.7%), evidence 289,851 94.4 MB (15.0%), entity 211,063 62.1 MB (9.9%), memory_content 764 11.2 MB (1.8%), noise 3.8 MB | `factscan.py` |
| floor after it | 786,875,840 B (750.4 MiB) = 1.25 x snapshot | `factslog.floor` |
| snapshot re-measured on the 10:16 catalog copy | 625,674,739 B, 16.7 s wall, 18.7 s CPU, 2.4 GiB peak RSS | `dump_time.py` |

The mechanism, read in `daemon.py:2727-2812`: `_compact_factslog_if_needed` compacts when the
log passes `max(gate, floor)`. A compaction that leaves the log still over the gate sets the
floor to 1.25 times the new size (bug-115's fix, 2026-10-15, so a log whose minimal form is over
the gate does not recompact every 30 minutes). The snapshot of this store reached the gate on
2026-10-14 (253 to 266 MB in six compactions that day) and has been over it since 2026-10-15
01:43: all 55 compactions since landed over the gate (53 "over the gate" lines, two "at its
minimal size"). From then the effective trigger is the floor, 1.25
times a snapshot that itself grows with the catalog (211,063 entities and 2.19 M links today).
At 643 MB the log was 14 MB over a snapshot of 629.5 MB, mid-cycle. The 256 MiB number is
reached only by stores whose snapshot is under it: cliquet (43 MB at its one compaction), hub,
atldb, orderly, atlftpd. Three of eight stores have a snapshot over the gate: dev, viascope
(floor 700 MiB), cliquedb (floor 380 MiB).

Cost of the cycle (14 days to 2026-12-02): 28 compactions, 14,626 MiB rewritten, 4,458 MiB
reclaimed, regrowth 278.7 MiB per day between compactions. Each is one 17 s hold of
`_store_lock` in the daemon, with the 2.4 GiB peak RSS of a fresh process.

What the 49.7 MB tail (03:15 to 09:56) holds, `tailchurn.py`: 104,912 link, 107,536 unlink and
81,541 entity events. 97,984 link/unlink pairs cancel (92% of unlink events have a matching
re-link of the same key), and of the re-links 122,969 carry the weight they had and 1,168 a
different one. 21,372 distinct entities produced the 81,541 entity events; 58,320 (71.5%)
equal the previous event of the same entity. One doc node (`ledger-rulings#rulings`) accounts
for 14.9 MB of the 56.6 MB of link and unlink bytes; the top five sources (rulings, questions,
the POP, the mock registry, the bug registry) for 37.5%. The driver is a re-ingest of a big
registry doc after each edit: unlink every `mentions` edge, link them again.

## Part 1: logs and events {#part1}

Dev store `/Users/tholley/claude_tools/refmatrix/.refmatrix`, sizes at 10:16 to 10:30. Growth is
the mean of the last 7 days (the 30-day mean in brackets); activity is bursty (2026-11-30 wrote
34 MiB of `recall-events.jsonl`, 11-21 to 11-23 none). Classes: SoT =
source of truth, telem = telemetry, ops = operational state, ledger = a bounded ledger.

| item | size | growth per day | class | writers, readers | retention today, does it work | proposed policy (candidate) |
|---|---|---|---|---|---|---|
| `facts.log` | 647 MiB, 3.02 M lines | 279 MiB regrowth between compactions; +13 MB in 4 min under load | SoT (replay and replica transport, not history) | `Store._log_event` on every write; `rebuild_index_from_log`, `apply_log_delta`, `replica_merge`, the adjacency cache key | compaction tick, 1800 s, gate 256 MiB plus floor; fires (83 compactions, 28 in 14 d), gate dead ([[#factslog]]) | stop writing no-op events at the source ([[#c4]]); make the gate a ratio over the snapshot; shrink the link encoding (209 B per edge) |
| `recall-events.jsonl` | 156.4 MiB, 152,709 rows since 10-20 | 12.7 (5.0) MiB; peak 34 MiB | telem | `telemetry` (hooks 89% of rows: scan_prompt 74,927, prompt_recall 60,389); `rmx telemetry --use`, a backward 4 MB reader | none | keep 30 days via `jsonl_ledger.reap`; stop repeating `root`, `cwd`, `block_sha` per row (24 MB of 156) |
| `cli.log` | 66.4 MiB, 264,593 rows since 06-03 | 2.8 (1.2) MiB | telem | `telemetry.log_cli_invocation` and `log_cli_intent` for every `rmx` call, hook rows 80%; `rmx telemetry`, `cli-log` | none | keep 90 days via `jsonl_ledger.reap` |
| `rmxd.log` | 28.6 MiB, 201,563 lines since 06-04 | 1.0 (0.6) MiB | ops | `Daemon._log`; people, `rmx log` | none, file opened `"a"` forever; 93% of its bytes are two noise classes ([[#c5]]) | log a learn-skip once per state change; one summary line per ingest, not one per skipped file; size-capped rotation |
| `query.log` | 5.8 MiB, 17,306 rows | 0.29 (0.11) MiB | telem, holds raw prompt and query text in `scan` rows | `scan`, `telemetry`, `use_observations`, `verbs`; `rmx telemetry` | none | keep 30 days; stop storing the body (hash and length) |
| `sync.log` | 1.06 MiB, 18,011 lines | 0.03 MiB | ops | `sync.py`, hooks | none | cap by size |
| `helix.log` | 0.50 MiB, 3,049 rows | 0.01 MiB | telem | `helix.py`; `brief.py` | none | keep 90 days |
| `learn.queue.jsonl` | 0.26 MiB, 109 records, frozen since 10-15 | 0 | ops (a backlog) | `learn_queue.enqueue` (off while `learn.off`); the daemon drain tick, skipped while learning is off | the queue is kept on purpose; the skip line is logged every tick ([[#c5]]) | an age cap on the backlog; one skip line per change |
| `hook_failures.jsonl` | 44 KB, 249 rows in 3 d | 0.01 MiB | ledger | `instructions.py`, `hooks.py`; `failure_report` reads all of it at SessionStart | none (bug-333, open) | route through `jsonl_ledger` |
| `instructions/ledger.jsonl` | 0.41 MiB, 1,287 rows in 3 d | 0.06 MiB | ledger | `instructions.py` through `jsonl_ledger.append`; `rmx rules` | `jsonl_ledger.reap`, 90 days, daily on append: stamp current, no row old enough to prove a deletion | none; steady state about 5 to 13 MiB |
| `agents/launches.jsonl`, `agents/limits/` | 58 KB (114 rows), 31 files | 0.01 MiB | ledger | `agent_ledger`, `agent_limits` | `jsonl_ledger.reap`, 7 days: stamp current; limits files 0 older than 7 d | none |
| `handoffs/` | 30 files, 284 KB | tiny | ops | `handoff.py`; the next session | `reap_handoffs` on write, 7 days: 0 of 30 older than 7 d | none |
| `stm/` | 234 top-level files and 6 `.emitted` dirs, 74.8 MiB; 156 files (24 MiB) older than 30 d | 0.9 MiB mean since 09-06 | ops (working memory) | `stm.py`, the capture hooks; promotion to memory at Stop and PreCompact | none by age; `prune_dead_pointer_files` clears only `by-pid` pointers | prune a ring and its `focus.json` 30 days after its session's promotion |
| `injection-capture/` | 10.5 MiB, 9 day files | about 1.2 MiB | telem | `telemetry` | write-time, 42 days (`CAPTURE_RETENTION_DAYS`); oldest file is 8 days old, so unproven | none |
| `curator.spool/` | 183 files, 764 KB; 92 older than 7 d, oldest 11-09 | 0 now | ops (a queue) | `gmd_curator.write_spool`; drained only by `curator status --drain` | none | a TTL and a counted report of what it dropped |
| `session-indexer.stdout.log` | 0.87 MiB, 15,424 lines | no timestamps | ops | launchd `StandardOutPath`; the session indexer | none | size-capped rotation |
| `daemon.stderr.log` | 62 KB | no timestamps | ops | launchd | none | size-capped rotation |
| `.rmxgrep-teach/` | 767 empty files | 0 (learning is off) | ops | the grep shim | none | remove the dir while learning is off |

Hub home `~/.refmatrix` and fleet, the same files (sizes in MiB at the survey, `logsurvey-table.txt`):

| store | `facts.log` (floor) | `cli.log` | `recall-events` | `rmxd.log` | other |
|---|---|---|---|---|---|
| hub home | 107 (none; last compaction 10-07) | 10.2 | 1.75 | 1.5 | `daemon.stderr.log` 2.4 MiB: 20,293 identical "daemon already running ... stop it before launching under a supervisor" lines ([[#c11]]); `hub.log` 0.32; `bus/` 5 MiB (`bus.db` 3.3, topic files frozen since July; `rmx bus purge` is manual); `curator.queue` 0.77 untouched since 08-04 |
| viascope | 560 (700) | 8.8 | none | 2.9 | 1,938 compactions logged (2.4 GB to 331 MB on 06-23, before the floor) |
| cliquedb | 304 (380) | 23.3 | 19.3 (stopped 11-25) | 2.8 | `query.log` 1.6, `sync.log` 1.0 |
| cliquet | 152 (none) | 4.4 | 0.17 | 0.4 | one compaction (10-02) |
| orderly | 36 | 4.2 | none | 0.07 | `daemon.stderr.log` 1.8 MiB: 12,295 identical "already running" lines |
| atldb | 66 | 1.9 | none | 0.13 | |
| atlftpd | 7 | 0.27 | none | 0.02 | |

Fleet logs grow under 0.7 MiB a day each (cliquedb `recall-events` 0.64 until 11-25, `cli.log`
0.24, the rest under 0.1). The dev store is the only one under load.

## Retention code audit {#retention-audit}

| mechanism | code | covers | fires | works |
|---|---|---|---|---|
| facts.log compaction tick | `daemon._start_factslog_compact_tick` (1800 s) to `_compact_factslog_if_needed`, `Store.dump_catalog_to_log` | `facts.log` | 83 compactions in dev `rmxd.log` | rewrites on the floor, not the gate; costs 17 s of writer lock each ([[#c3]]) |
| `jsonl_ledger.append` and `reap` | `jsonl_ledger.py` (daily stamp `.<name>.reaped`) | agents ledger 7 d, handoff ledger 7 d, instructions ledger 90 d | stamps 2026-12-01 15:14 to 2026-12-02 02:40 | yes by stamp; a deletion cannot be shown, the oldest ledger is 6 days old |
| `handoff.reap_handoffs` | `handoff.py:2051`, on each handoff write | handoff files and markers, 7 d | yes | 0 of 30 files older than 7 d |
| `learn_queue.rotate`, `drain`, overflow cap 5,000 | `learn_queue.py`, `daemon._drain_learn_queue` | `learn.queue.jsonl` | only while learning is on; off since 2026-10-15 | the backlog is held on purpose; its skip line is the noise of [[#c5]] |
| `stm.prune_dead_pointer_files` | `stm.py:821` | `by-pid` pointers only | at SessionStart | yes, for pointers; no session-ring prune exists |
| capture retention | `telemetry.CAPTURE_RETENTION_DAYS = 42`, write-time | `injection-capture/` | on write | unproven (oldest file 8 d) |
| `Store.vacuum` (`rmx vacuum`, manual) | `store.py:8284` | empty concepts, tracked files whose path is gone, evidence whose entity is gone (step 3) | never scheduled | concept-side orphans stay (46,040 in dev); the purge paths do not delete evidence ([[#c2]]) |
| `rmx compact` (manual, offline) | `catalog_cmds.py` EXPORT/IMPORT, stops the daemon | one writer slot | never scheduled | not run here; the rebuild on a copy took 4 s |
| `rmx bus purge`, `prune-noise --drop`, `forget` | `hub_cmds.py`, `store.prune_noise`, `removal_cmds.py` | bus, noise concepts, chosen entities | manual | n/a |
| Lance `cleanup_old_versions` / `compact_files` | none in `src/` (grep) | Lance datasets | never | plan-17 task 17.1 specifies it, post-mod |
| backups, littlebig clones, test temp, lane homes | none | | | manual |

## Part 2: garbage {#part2}

Dev store unless named. "Reclaim" is what exists today; the size is a measured rebuild or a
`du`, never an applied change.

| item | size | growth per day | class | current reclaim, does it work | proposed policy (candidate) |
|---|---|---|---|---|---|
| dev catalog `catalog.B.duckdb` (the active writer) | 1,950.8 MiB; 6,978 used and 825 free blocks of 256 KiB (206 MiB, 10.6%); a rebuild is 269.8 MiB (382.5 unfiltered), 4 to 5 s | 47.4 MiB (2026-11-14 to 12-02); 24 MiB mean since 10-15 (789 MiB then) | garbage 86% | `rmx compact` (manual, stops the daemon); plan-18 18.3 (in-daemon swap) unbuilt; free blocks under-report by 8x | build 18.3 and trigger it on `estimated_size / live rows`, not free blocks ([[#c1]]) |
| `catalog.read.duckdb` snapshot | 1,950.8 MiB, a full copy | follows the writer | derived | rewritten by the snapshot tick (CHECKPOINT then a file copy, 250 ms debounce): once in 4 min under load | shrinks with the writer; consider a clone or link copy |
| stale slot and legacy catalogs | dev `catalog.A.duckdb` 13.8 MiB (Jun 10); legacy `catalog.duckdb` in all eight stores, 58 MB together; viascope `catalog.B.duckdb` 368.5 MiB (Jun 10) plus a `.wal` 7.4 MiB; cliquedb `catalog.A.duckdb.prefix-bak` 175.3 MiB (Jul 27) | 0 | garbage | none | delete after the owner's OK ([[#c10]]) |
| `entities` dead row slots | 17.0 M slots, 211,244 live (80.5x); 4,768 blocks, 1,192 MiB, 61% of the file | +487 k slots (+554 k ids) | garbage | rebuild only | probe before upsert ([[#c1]]) |
| `entity_links` dead slots | 20.8 M slots, 2.19 M live (9.5x); 172 MiB | +0.69 M slots | garbage | rebuild only | write only a changed edge set ([[#c4]]) |
| orphan `linkage_evidence` | 1,912,593 of 2,192,643 rows (87.2%): 1,889,678 with no entity, 46,040 with no concept (overlap counted once); 65,202 dead entity ids over 1,768 files | +37.9 k rows | garbage | `vacuum` step 3, entity side, manual; concept side never | delete on every purge path ([[#c2]]) |
| orphan `pagerank` | 22,949 of 151,323 rows | with churn | garbage | `pagerank.py` rewrites the partition when it recomputes | delete with the entity |
| orphan Lance vectors | code 559 of 3,855 (14.5%), doc 1 | | garbage | none | reap in plan-17 17.1 |
| Lance version history | 11,309 manifests and as many transaction files, 22.6 k small files; 184 MiB apparent (manifests 175), 257 MiB of disk blocks; `concept.lance` has 387 fragments | about 200 manifests (peak 1,415 on 11-30) | garbage | none ([[#c7]]) | `cleanup_old_versions` and `compact_files` nightly, plan-17 17.1 |
| entities whose file is gone | 1,076 rows over 148 files (142 untracked), plus sessions 290; hub 2,870 | slow | garbage | `vacuum` sees only tracked paths (8 here) | purge by path existence on sync |
| bitmap cells (`bitmap_fragments`) | 44 fragments, 12.2 MB; 2,194,430 bits against 2,190,804 link rows (+3,626, 0.17%) | | derived | rebuilt by derive passes | none |
| `adjacency.cache.npz` | 50 MiB | rewritten when facts.log changes size | derived | the cache key includes the log byte size, so it is stale after any append ([[#c12]]) | key on a catalog generation, not log size |
| backups under `~/.refmatrix/backups` | 10.4 GiB: five catalog and `facts.log` sets (2.68, 2.60, 1.90, 1.65 and 1.53 GiB) | 0 | garbage after the release it guarded | none | a keep-last-N manifest per release ([[#c9]]) |
| backups under dev `.refmatrix/backups` | 1.87 GiB (`pre-086-live`), plus two 7 MB repair dumps | 0 | garbage | none | same |
| fleet store backups | cliquedb 234 MiB, viascope 300 MiB | 0 | garbage | none | same |
| `sessions/` | 559 MiB: 105 cards 8.2 MiB; `raw/` 50 transcripts, 204 MiB real copies (27 files), 374 MiB hard links shared with the Claude project dir | with sessions | archive (protects against the 30-day local transcript cleanup) | none | keep; count the 204 MiB as the real cost |
| `vectors/` | 521 MiB (Lance) | | derived plus garbage | none | see the rows above |
| memory dir and save-states | 2.8 MiB, 400 files, 57 save-states (0.64 MiB) | | SoT | folded into `MEMORY.md` | none |
| littlebig `refmatrix-*` | 132 entries, 34.8 GiB: 120 clones 12.45 GiB (mean 106 MiB; `refmatrix-green-i1d` is 1.6 GiB); 12 non-clone dirs 22.3 GiB (8 `refmatrix-backup-*` 15.3 GiB, archive, spike and measurement dirs 7.0 GiB) | | garbage after merge | none (the lead removes by hand after a live-agent check) | a post-merge sweep list from the POP |
| `/private/tmp/claude-501` | 24.4 GiB, 301 entries: session scratch 13.3 GiB (one 9.1 GiB), `rmxperf` 2.5 (this run), `prof` 2.5, `prof2` 1.9, `b267*` 3.4 | | garbage | none | clear a session's scratch at its end |
| lane homes `/Users/rmxtest1..7` | 8.1 GiB apparent (2.07, 2.01, 1.87, 0.55, 0.54, 0.53, 0.53) | | ops | slot cleanup per run | none |

### Fleet catalogs and orphans {#p2-fleet}

`fleet_bloat.py`, `fleet_orph.py`. Rebuild is a copy rebuilt through the real schema with
orphan evidence and pagerank dropped.

| store | file MiB | free MiB | rebuild MiB | saving MiB | evidence rows | orphan evidence | orphan pagerank | orphan links | tracked files gone |
|---|---|---|---|---|---|---|---|---|---|
| dev | 1,950.8 | 206.2 | 269.8 | 1,681.0 | 2,192,643 | 1,912,593 (87.2%) | 22,949 | 0 | 8 of 610 |
| hub | 240.5 | 45.5 | 30.5 | 210.0 | 330,106 | 119,645 (36.2%) | 0 | 0 | 0 of 0 |
| cliquedb | 458.3 | 61.8 | 148.5 | 309.8 | 172,984 | 115,105 (66.5%) | 7,078 | 5,299 | 1,381 of 3,195 |
| viascope | 394.0 | 90.5 | 208.3 | 185.7 | 906,638 | 5,330 (0.6%) | 35,113 | 19 | 1,591 of 3,916 |
| cliquet | 79.5 | 21.5 | 27.3 | 52.2 | 170,618 | 151,014 (88.5%) | 0 | 0 | 7 of 69 |
| atldb | 37.3 | 12.2 | 17.3 | 20.0 | 71,662 | 22,141 (30.9%) | 0 | 0 | 262 of 576 |
| orderly | 25.5 | 9.5 | 12.3 | 13.2 | 2,753 | 921 (33.5%) | 0 | 0 | 5 of 57 |
| atlftpd | 19.8 | 5.8 | 11.8 | 8.0 | 3,296 | 1 | 0 | 0 | 30 of 110 |
| total | 3,205.7 | 453.0 | 725.8 | 2,479.9 | | | | | |

The `seq_entities_id` high-water marks against live entities: dev 21.8 M against 211 k, viascope
7.0 M against 191 k, cliquedb 5.7 M against 102 k, hub 3.3 M against 69 k. At the dev rate
(554 k a day) the 32-bit sequence is about 3,800 days from its limit: not urgent.

### Catalog growth, from dated backups of the dev store {#p2-series}

`backups_series.py`, each backup opened read-only in place.

| snapshot | file MiB | entities live / slots | sequence | links live / slots | evidence orphan |
|---|---|---|---|---|---|
| 11-14 11:28 | 1,100 | 155,394 / 8.28 M | 11.88 M | 1.32 M / 8.39 M | 1,208,872 |
| 11-24 11:26 | 1,375 | 175,771 / 10.96 M | 14.94 M | 1.64 M / 12.13 M | 1,505,737 |
| 11-29 18:20 | 1,668 | 195,209 / 13.99 M | 18.48 M | 1.91 M / 15.86 M | 1,633,452 |
| 12-02 02:14 | 1,951 | 210,864 / 16.87 M | 21.66 M | 2.19 M / 20.61 M | 1,879,817 |
| 12-02 10:16 | 1,951 | 211,244 / 17.02 M | 21.83 M | 2.19 M / 20.79 M | 1,889,678 |

Live entities grew 3.1 k a day; slots grew 487 k a day. The file grew 47.4 MiB a day.

## Reclaim potential, measured on copies, nothing applied {#reclaim}

| lever (existing command) | reclaims | measured |
|---|---|---|
| rebuild the eight catalogs (`rmx compact`, or plan-18 18.3 in the daemon) | 2.42 GiB, and the same again in the read snapshots | `rebuild_exp2.py` |
| `rmx vacuum` on the stores with missing tracked paths | 3,284 tracked files whose path is gone, and their entities (viascope 1,591, cliquedb 1,381, atldb 262) | `fleet_orph.py` (count only) |
| drop the stale slots and legacy files | 0.6 GiB (viascope B 368.5 MiB with its `.wal`, cliquedb prefix-bak 175.3 MiB, dev A 13.8 MiB, 58 MB of legacy files) | `ls` |
| facts.log: stop no-op events | about 85% of the tail's bytes (an upper bound: 42 of 49.7 MB), and the same share of catalog slot growth | `tailchurn.py`, `weightchurn.py` |
| Lance: compact and clean | 184 MiB of version metadata in dev (257 MiB on disk), 46 MiB elsewhere, and the fragments of `concept.lance` | `lance_sizes.py` |
| backups under the hub home and dev | 12.3 GiB (fleet store backups 0.5 GiB more) | `du` |
| littlebig non-clone dirs | 22.3 GiB | `du` |
| `/private/tmp/claude-501` | 24.4 GiB | `du` |

## Candidate bug rows {#defects}

Ids are the lead's; each row has the registry family and the existing rows it extends. No
existing row names C1, C3, C4, C5, C6, C7, C8, C9, C10, C11, C12.

### C1: an unchanged entity upsert leaves a dead row and burns an id {#c1}

- **Family:** budget-latency. **Guard:** none.
- **Evidence:** on a scratch DuckDB 1.5.3 file with the real `entities` DDL and
  `_ENTITY_UPSERT_CONFLICT` (`store.py:263`): 100,000 rows, then three identical re-upserts, give
  100,000, 200,000, 300,000 and 400,000 row slots at 100,000 live, and the sequence 100,000 to
  400,000. An UPDATE of a non-indexed column added none; an UPDATE of the indexed `noise` column
  added one per touched row. Live: 17.0 M slots for 211,244 live rows, 1,192 MiB of the 1,951
  MiB file; 487 k slots and 554 k ids a day. plan-18 18.1 measured 789 MiB on 2026-10-15 and
  found the free-block proxy disagreeing everywhere: this is why (825 free blocks, 206 MiB,
  against 1,681 MiB reclaimable). A rebuild takes 4 s.
- **Fix direction:** write an entity only when its path, tldr or meta changed (the conflict clause
  already compares them, so the check is a read first); trigger plan-18's reclaim on
  `estimated_size / live rows`.

### C2: evidence and pagerank outlive the entities they describe (bug-219, bug-259) {#c2}

- **Family:** graph-consistency. **Existing:** bug-219 (open since 2026-11-13, then 36,121 `rel:`
  rows), bug-259 (the snapshot drops them silently), plan-31 31.2.
- **Evidence:** 1,912,593 of 2,192,643 evidence rows are orphans (87.2%); the dev set grew from
  1,208,872 to 1,889,678 entity-side orphans in 18 days. `purge_entity` and `_bulk_purge_ids`
  (`store.py:6724`, `:7285`) delete links, concepts, memory rows and tracked files but not evidence
  or pagerank; `store.py:5969` records it. `vacuum` step 3 (`store.py:8334`) checks the entity side
  only, so 46,040 concept-side orphans survive a vacuum. Fleet: cliquet 88.5%, cliquedb 66.5%,
  hub 36.2%, orderly 33.5%, atldb 30.9%. The compaction snapshot carries only evidence whose two
  ends exist (289,851 events at 03:15; 280,050 joinable now), so a replay rebuilds 13% of the
  catalog's evidence table.
- **Fix direction:** bug-219's: one helper on every purge path; then a one-time vacuum. Bump Seen
  on bug-219 and bug-259 with these counts.

### C3: the facts.log gate is unreachable, so compaction runs on the floor {#c3}

- **Family:** budget-latency. **Existing:** bug-115 (the floor).
- **Evidence:** [[#factslog]]: snapshot 600.3 MiB against a 256 MiB gate on dev, viascope and
  cliquedb; 28 compactions in 14 days, each a 17 s hold of `_store_lock` and 2.4 GiB peak RSS;
  14.6 GiB rewritten, 4.5 GiB reclaimed. 72.7% of the snapshot is `link` events at 209 B.
- **Fix direction:** the gate cannot be a constant: a ratio of the snapshot, or a smaller
  encoding (per-entity edge lists, or compression), and no compaction under writer load.

### C4: re-ingest writes net-zero events {#c4}

- **Family:** budget-latency. **Guard:** none.
- **Evidence:** the 6.7 h tail: 92% of unlink events re-linked, 99% of re-links at the same
  weight, 71.5% of entity events equal to the previous one; one registry doc is 26% of link bytes.
  The same writes make the dead slots of C1 and the 9.5x slot ratio of `entity_links`.
- **Fix direction:** diff the doc's edge set against the catalog and write only the difference,
  to the catalog and the log.

### C5: `rmxd.log` is 93% two repeated line classes and has no rotation {#c5}

- **Family:** budget-latency. **Existing:** the no-silent-failures rule is why the learn skip is
  logged; the line carries no new fact after the first.
- **Evidence:** of 201,563 lines (28.6 MiB): `ingest-progress pass1-skip` and `pass2-skip` 97,364
  lines, 20.2 MB, one per skipped file per bridge run; `learn drain: skipped (learning-disabled)
  ... 109 record(s) left queued` 86,447 lines, 7.6 MB, every tick since 2026-10-15 with the same
  depth. `Daemon._log` (`daemon.py:999`) opens the file `"a"` and never rotates.
- **Fix direction:** log a skip on a change of state or depth; one summary line per ingest; a
  size cap.

### C6: `cli.log`, `query.log` and `recall-events.jsonl` have no retention {#c6}

- **Family:** budget-latency. **Guard:** none.
- **Evidence:** 66.4, 5.8 and 156.4 MiB; recall-events grew 12.7 MiB a day over the last 7 days,
  against 5.0 over 30. 135,316 of its 152,709 rows come from the two prompt hooks, about 1.08 KB
  each; `block_sha`, `root`, `cwd` and `session` repeat per row (29 MB). The 4,476 `scan` rows of
  `query.log` hold the prompt text, kept with no limit (`body` is 1.1 MB of the file); `rmx
  telemetry` reads whole files.
- **Fix direction:** `jsonl_ledger` retention for all three; hash the body.

### C7: Lance version history is never cleaned and orphan vectors stay {#c7}

- **Family:** budget-latency. **Existing:** plan-17 17.1 (post-mod).
- **Evidence:** no `cleanup_old_versions` or `compact_files` in `src/`. Dev: 11,309 manifests
  (oldest 10-07), 387 fragments in `concept.lance`, 559 vectors (14.5%) of `code.lance` with no
  entity. Fleet: cliquet 5,126 manifests, cliquedb 2,806, atldb 1,537.

### C8: STM rings, `curator.spool` and `hook_failures.jsonl` have no age bound {#c8}

- **Family:** memory-session. **Existing:** bug-333 (`hook_failures.jsonl`).
- **Evidence:** 156 of 234 STM files are older than 30 days (24 MiB), the oldest from 09-06;
  92 of 183 spool files are older than 7 days, the oldest from 11-09 (drained only by an explicit
  `curator status --drain`).

### C9: backups and scratch have no retention {#c9}

- **Family:** docs-process. **Evidence:** 12.3 GiB of store backups under the hub home and the
  dev store, five of them whole-catalog copies of one store; 15.3 GiB of `refmatrix-backup-*`
  on littlebig; 24.4 GiB under the claude temp root. Nothing lists which backup guards which
  release, so none can be deleted safely by rule.

### C10: stale slots and legacy catalogs {#c10}

- **Family:** other. **Evidence:** viascope `catalog.B.duckdb` 368.5 MiB untouched since June 10
  with a 7.4 MiB `.wal` beside it; cliquedb `catalog.A.duckdb.prefix-bak` 175.3 MiB; legacy
  `catalog.duckdb` in every store (58 MB). The inactive slot is not kept in step (dev A is
  13.8 MiB, B 1,951 MiB).

### C11: a launchd relaunch loop is recorded in two stderr logs {#c11}

- **Family:** daemon-concurrency. **Evidence:** hub home `daemon.stderr.log`: 20,293 identical
  "daemon already running ... stop it before launching under a supervisor" lines (2.4 MiB);
  orderly 12,295 (1.8 MiB). Neither file changed after 02:14 to 02:15 today, so the loops are
  over, but the files hold days of them with no timestamp and no cap. The cause of each loop was
  not investigated (memory `project_cliquet_catastrophic_repair` records the orphan-holds-the-lock
  shape).

### C12: the snapshot copy and the adjacency cache scale with the bloat {#c12}

- **Family:** budget-latency. **Evidence:** the snapshot tick copies the whole catalog after each
  write burst (one 2 GB replacement in a 4 minute sample while `facts.log` took 47 appends and
  13 MB); the on-disk adjacency cache (51 MB) is keyed by the `facts.log` byte size
  (`pagerank.py:186`), so any append stales it. Both cost less after C1 and C4.

## Not measured {#not-measured}

- The Mac mini lane host and its slot homes (no ssh was made); `rmxtest1..7` sizes are apparent
  `du` of the local users, and what a lane run leaves behind per run is not counted.
- The real in-daemon hold time and RSS of a compaction under load: the 16.7 s and 2.4 GiB are a
  fresh process on a copy.
- The effect of a real `vacuum`, `compact` or Lance cleanup: only counts and copy rebuilds.
- Fleet growth per day for catalogs (one dated series exists, for dev; the others have the
  2026-10-15 plan-18 sizes only: cliquedb 230 to 458 MiB, viascope 292 to 394 MiB, hub flat).
- Bus topic readers, the hub UI's reads of any log, and whether anything reads
  `~/.refmatrix/curator.queue`.
- Idempotency-key tables (task 24.2): the deployed catalogs do not hold them yet.
- Vector stores of the fleet beyond file counts and sizes (only dev was opened).
- `~/.claude/projects` transcripts (366 MiB of top-level jsonl here) and other tools' state.
- The 11,497 dev entities with no link at either end: not judged garbage.

## Scripts {#scripts}

All in `workflow/measurements/consolidation-inventory-2026-12-02/`, run with `.venv-eval/bin/python
-I` on copies in a scratch dir `snap/`: `logsurvey.py` and `logtable.py` (sizes, rows, first and
last timestamps, 7 and 30 day bytes; outputs `logsurvey.json`, `logsurvey-table.txt`),
`perday.py`, `kinds.py`, `factscan.py` (bytes per op, split at the snapshot end), `tailchurn.py`,
`tailtop.py`, `weightchurn.py`, `compactions.py` (per-store compaction history),
`dump_time.py` (times `Store.dump_catalog_to_log` on a copy), `fleet_bloat.py`, `fleet_orph.py`,
`orph.py`, `orph2.py`, `paths2.py`, `storage.py`, `storage2.py`, `backups_series.py`,
`upsert_exp.py` (the C1 experiment), `rebuild_exp2.py` (the reclaim estimate), `lance_check.py`,
`lance_sizes.py`, `sample.py` (a 4 minute write-cadence sample). `littlebig-clones-du-kib.txt` is
the `du -sk` of every littlebig `refmatrix-*` entry.
