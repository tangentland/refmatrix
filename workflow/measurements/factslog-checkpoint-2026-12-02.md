---
gmd: "0.1"
id: factslog-checkpoint-2026-12-02
title: "A facts.log checkpoint plus segments (L455): encoding, load, the verify, coverage, history and the rotation lock, measured on copies"
tags: [measurement, facts-log, checkpoint, plan-33, budget-latency, graph-consistency]
metadata:
  node_type: measurement
  created: 2026-12-02
---

# A facts.log checkpoint plus segments, measured 2026-12-02 {#root}

Read-only measurement by `perf-checkpoint` (`ch-performance-tuner`) for plan-33 33.4 (L455, the
user's "yes" to Q202). Base master `9aa95275`. Every catalog and log read is on a CoW copy
(`cp -c`) in `/private/tmp/claude-501/perf-checkpoint-20261202/`, taken 17:30:41 PST; nothing
under a live root was opened, no daemon op or `rmx` write verb ran, nothing was installed. The
spec for 33.4 is written from these numbers. {#lead}

rel: implements -> [[agent-brief-perf-checkpoint#root]]
rel: evidence-for -> [[plan-33-consolidation-and-gc#steps]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#factslog]]
rel: depends-on -> [[task-18.1-catalog-measurement#r1]]
rel: evidence-for -> [[bug_registry#bug-516]]

## Answer first {#answer}

1. **Encoding: Parquet with zstd, one file per table, from the read snapshot.** 35.0 MB for
   the whole dev catalog (2.10 GB snapshot, 212,316 entities, 2,203,733 links) in 0.73 s wall
   and 1.7 s CPU, against today's JSONL dump at 624.1 MB, 16.9 s and 2,458 MiB peak RSS (the
   daemon runs it under `_store_lock`). With DuckDB `memory_limit=256MB` and 4 threads: 0.80 s, 608 MiB peak. It
   holds every column, ids and times included; the load (`IMPORT DATABASE`, 5.0 s) passes the
   logical gate and eight of the nine strict legs (the ninth is a reporting artifact,
   [[#load]]). The DuckDB rewrite file (`COPY FROM DATABASE`) is the only encoding that passes
   all nine strict legs, but it is 399 MB raw and 90.5 MB with zstd-3. [[#encoding]]
2. **The checkpoint is exact; the segment replay is not.** Checkpoint + a 35,151-event segment
   written by production paths (`sync.sync_files`, `add_memory`, `upsert_entity`) does NOT
   reproduce the catalog: the logical gate fails on `entities` (3 rows: the GMD content hash
   is an unlogged write) and `linkage_evidence` (14 stale `rel:` rows: the in-order replay
   ignores `rel_evidence_clear` and six other ops the rebuild handles). Applying the two
   ignored ops of this segment in log order (a measurement shim) clears the evidence leg; the
   whole residue left is the 3 content-hash rows. [[#verify]]
3. **The gate can fail.** Four planted one-row differences (a link weight, a deleted evidence
   row, a memory body, a tracked mtime) each fail both gates and name the table. [[#plant]]
4. **Replay is slow per event; a fold pays per key.** The in-order replay ran at 133 events/s
   on the synthetic segment and 47 events/s on the first 20,000 events of the real live tail
   (21 ms each, 723 MiB, load average 19): the 5.5 h live tail (258,037 events) would take
   32-91 min in order. The rebuild's own fold rules collapse that tail to 67,234 keys (26%),
   the 4.6 h tail before it to 94,403 keys (13%). Today's whole-log rebuild (`rmx rebuild
   --from-log`'s primitive, 2,987,540 events) took 77 min wall, 4.2 h CPU and 5.1 GiB peak,
   against 5.0 s for a Parquet load, and it does not reproduce the catalog: the logical gate
   fails on six tables (1,941,092 orphan evidence rows absent, 3,416 evidence rows, 2,233
   links, 58 entities and 1 memory brought back). [[#load]]
5. **History is cheap.** Old segments compress 17.3-17.7x with zstd-3 (0.03 s for 42.8 MB),
   20.5-20.8x with zstd-9, 27-33x with zstd-19 `--long`. A day of dev tail (about 375 MB by
   the compaction lines) is about 21 MB at zstd-3 and 18 MB at zstd-9: 5.2-6.6 GB a year at
   zstd-9 today, about 1 GB after 33.1 removes the no-op churn. [[#history]]
6. **The offset tie is exact if the rotation and the snapshot share one `_store_lock` hold.**
   Every write op appends under `_store_lock` (66 of 91 `_op_*` take it in their own body;
   the other 25, read by name, are reads, job starters or callers of a function that takes
   it), and `_snapshot_catalog` already holds it for CHECKPOINT + copy. Rotating there costs a rename (93 us measured),
   so the new segment starts at offset 0 and the checkpoint covers every segment before it.
   A checkpoint built later from `catalog.read.duckdb` without a pin is NOT tied: the next
   snapshot can replace the file first. [[#consistency]]

## Method {#method}

- **Copies.** The dev store's `catalog.read.duckdb` (2,096,902,144 B, mtime 17:30:14) and
  `facts.log` (670,681,950 B, last append 17:30:13) were cloned back to back at 17:30:41, so
  the pair is consistent: no append after the snapshot. The tail starts at 627,871,792, the
  11:50:45 compaction's new size in `rmxd.log` (also `catalog.B.offset`), and is 42,810,158 B
  (5.48 h). A second pair is the 0.90.4 backup (`~/.refmatrix/backups/live-0904-20261202T021618`,
  catalog 02:14, log 22:11): its tail starts at the 2026-12-01 17:32:27 compaction's
  625,777,210 and is 119,221,788 B (4.63 h). Both offsets were checked to be line boundaries.
- **Encodings** run one per process (`encode.py`), the snapshot opened `read_only=True`
  (the JSONL dump runs the production `Store.dump_catalog_to_log` on a private writable copy).
  Peak RSS is the process's `ru_maxrss`; compressor RSS is `/usr/bin/time -l`.
- **The fingerprint** is plan-18 18.1's nine-leg `catalog_fingerprint`
  (`eval/catalog_maint/measure_catalogs.py`), imported, plus a **logical** fingerprint
  (`fp.py`): the same count and `sum(hash(row))` per table over a name-keyed projection with
  no surrogate id, no replay-clock column and JSON with sorted keys. Derived tables are counted,
  never gated.
- **The verify** (`verify_tail.py`): a private copy of the snapshot is opened once by `Store`
  (its migrations run), an empty `facts.log` starts the segment, the checkpoint is built from
  that file, then a workload runs through production entry points and writes the segment; the
  checkpoint is loaded into a fresh root, the segment replayed with `Store.apply_log_delta`,
  and both fingerprints compared with the catalog the workload left.
- **Load.** 16-core, 128 GiB workstation, load average 12-19 from other agents during the
  runs; the whole-log rebuild ran beside the other measurements.

## Orientation {#orient}

- **Memories.** `project_session_0710#rootcause`: the 0.7.6 memory-body loss came from an
  unlogged table replayed across a slot swap ("the log is the replication boundary").
  `project_factslog_audit_verdict`: compaction destroys history and link `ts` is a sort proxy;
  three unlogged paths (`merge_partition`, `merge_verb_alias`, `replica_merge`) force a
  compaction since 0.61.2.
- **Registry (graph-consistency, budget-latency).** bug-186 (a replay drops `bulk_link` weight
  updates), bug-247 (a rebuild resurrects purged evidence), bug-248 (a rolled-back transaction
  leaves its log events), bug-259 (the dump drops orphan evidence), bug-119 (an unparseable
  line is dropped uncounted), bug-516 (the gate under the snapshot), bug-517 (no-op re-ingest
  churn).
- **Code.** `Store.dump_catalog_to_log` (store.py:8576), `_compact_factslog_if_needed`
  (daemon.py:2731), `rebuild_index_from_log` (store.py:8989), `apply_log_delta` /
  `_apply_event_body` (store.py:8783, 8879), `_snapshot_catalog` (daemon.py:3080), 17.4's R6
  verify ([[task-17.4-factslog-backup-snapshot#r6-restore]]).

## 1. Checkpoint size and build time {#encoding}

From the 17:30 snapshot copy; each row one process. Times are wall, CPU is user + sys.

| encoding | bytes | wall s | CPU s | peak RSS MiB | holds |
|---|---|---|---|---|---|
| Parquet zstd-3, per table, 16 threads | 35,044,481 | 0.73 | 1.70 | 1,803 | every column |
| same, `memory_limit=256MB`, 4 threads | 35,044,481 | 0.80 | 1.34 | 608 | every column |
| same, 2 threads | 35,044,481 | 0.82 | 1.37 | 1,704 | every column |
| Parquet zstd-9, per table | 32,235,110 | 1.03 | 2.90 | 1,887 | every column |
| `EXPORT DATABASE` Parquet zstd-3 (+ schema.sql, load.sql) | 35,051,198 | 0.33 | 1.67 | 1,895 | every column, the schema |
| DuckDB rewrite (`COPY FROM DATABASE`) | 399,257,600 | 4.60 | 10.32 | 1,814 | the file itself |
| rewrite + zstd-3 / zstd-9 | 90,501,830 / 81,256,051 | +0.75 / +4.02 | | 44 / 88 | the file itself |
| today: JSONL dump (`dump_catalog_to_log`) | 624,133,064 | 16.93 | 18.66 | 2,458 | name-keyed events |
| JSONL + zstd-3 / zstd-9 | 33,344,832 / 26,177,057 | +0.44 / +2.38 | | 38 / 79 | name-keyed events |
| JSONL + xz-6 (`-T0`) / zstd-19 `--long` | 24,121,760 / 21,179,412 | +5.2 / +54.6 | 43.5 / 344.5 | 1,899 / 1,538 | name-keyed events |
| JSONL + gzip-6 / lz4-1 | 38,171,928 / 58,934,308 | +3.2 / +0.19 | | 1 / 151 | name-keyed events |

{#encoding-table}

Per table, Parquet zstd-3: `entities` 9.9 MB, `entity_links` 7.5 MB, `linkage_evidence`
5.9 MB, `bitmap_fragments` 5.4 MB, `memory_content` 3.3 MB, `concepts` 1.8 MB, `pagerank`
1.2 MB, the other nine under 15 KB each. The derived tables (`bitmap_fragments`, `pagerank`,
`pair_index`, `coref_resolutions`, `derive_history`) are 6.6 MB of the 35.0. A DuckDB
`memory_limit` of 128 MB fails (`OutOfMemoryException` pinning a 256 KiB block); 256 MB
works. Opening the snapshot alone is 45 MiB RSS. {#encoding-notes}

The JSONL dump compresses to the same size as Parquet, but it is built in 16.9 s at 2.4 GiB
by a Python scan, and it is lossy ([[#coverage]]). Parquet is 23x faster to build, carries ids,
and loads without a replay. {#encoding-why}

## 2. Load time {#load}

| load | wall s | CPU s | peak RSS MiB | gate against the source |
|---|---|---|---|---|
| `IMPORT DATABASE` of the Parquet export into a new file | 5.01 | 6.46 | 626 | logical PASS; strict 8 of 9 legs (`sequences` reports `last_value` NULL; `nextval` is 22,061,875 on both, no collision) |
| copy of the rewrite file (`/bin/cp`, no clone) | 0.25 | 0.0 | 15 | strict PASS, logical PASS |
| in-order segment replay (`apply_log_delta`), 35,151 events | 264.6 | 579.9 | 718 | [[#verify]] |
| in-order replay of the real live tail's first 20,000 events onto the 17:30 rewrite | 424.4 | 627.1 | 723 | 19,956 applied, 44 unresolved (timing only: the state already holds them) |
| today: `rebuild_index_from_log`, whole live log (627.9 MB dump of 11:50 + 42.8 MB tail, 2,987,540 events) | 4,635 | 15,178 | 5,081 | logical FAIL on 6 tables ([[#verify]]); 283 MB catalog; `evidence_skipped_dead` 4,037; derived tables empty |

{#load-table}

Projected tail cost: at 7.5-21 ms per event (133 and 47 events/s, both under a load average
of 12-19 from other agents) the 5.48 h live tail (258,037 events) replays in 32-91 min in
order. Folded with the rebuild's own rules (`tailfold.py`), it is 48,623 edge
keys (40,526 end linked) and 18,611 entity keys: 67,234 keys, 26% of the events; the 4.63 h
backup tail folds 704,668 events to 94,403 keys (13%). A replay that folds the segments first
and then writes only the surviving keys onto the loaded checkpoint does 4-7x fewer writes.
{#load-tail}

## 3. The verify {#verify}

Workload on a private copy (89 s): `sync.sync_files` on five files copied from the clone (four
GMD docs with their `id:` prefixed `pc-`, one `.py`), an edit of two of them and a re-sync, one
deleted and re-synced (a purge), two `add_memory` writes of one memory and one
`upsert_entity(protected=True)`. Segment: 5,910,501 B, 35,151 events (link 14,830, entity
14,028, unlink 6,228, evidence 38, track 7, `rel_evidence_clear` 6, `pending_refs_clear` 6,
tombstone 4, memory_content 2, untrack 1, protect 1).

| comparison | strict | logical | what differs |
|---|---|---|---|
| live snapshot vs its own Parquet load | 8 of 9 legs | PASS | sequence `last_value` reporting only |
| live snapshot vs its own rewrite file | PASS | PASS | nothing |
| live snapshot vs the same file after one `Store` open | FAIL | PASS | `idempotency_keys` created; 14 `seq_linkage_types_id` and 1 `seq_partitions_id` values burned, none logged |
| catalog after the workload vs checkpoint + segment (`apply_log_delta`) | FAIL (8) | FAIL (2) | `entities`: 3 doc rows lack `gmd_content_hash` / `gmd_pass2_done` in `meta`; `linkage_evidence`: 14 extra `rel:` rows; 12 events reported unresolved |
| same, plus the two ignored ops applied in log order (measurement shim, 293 s) | FAIL (6) | FAIL (1) | `entities` only: the same 3 rows, which differ by `gmd_content_hash` / `gmd_pass2_done` alone (`entdiff.py`); evidence equal |
| live snapshot vs today's rebuild of its own whole log | FAIL | FAIL (6) | `linkage_evidence` 1,941,092 rows absent (bug-259's orphans), 3,416 extra; `entity_links` 2,233 extra, 9 absent; `entities` 58 extra, 10 lack the content hash, 9 other `meta`, 2 `tldr`; `concepts` 57 extra; `memory_content` 1 absent, 2 extra (one memory the catalog no longer holds is back, one body differs); `linkage_types`: `related-to` is directed with the GMD description in the catalog, undirected with the default one after the replay (the dump skips default linkage types); `pagerank`, `derive_*` empty; partition ids 4 and 68 become 1 and 2 |

{#verify-table}

Before JSON key order was canonicalized, 48 more entities differed: the replay re-serializes
`meta` in another key order (same value, other bytes). The strict leg differences after the
workload are the replay's clock (`entities`, `tracked_files` times), unlogged derive
bookkeeping (`derive_history`, `derive_stamps`), ids two apart (`seq_entities_id` 22,075,903
live, 22,075,905 replayed) and the `concepts` rows keyed by those ids. A strict gate can never
pass a replay; the bridge verify must be the logical one. {#verify-notes}

### Planted differences {#plant}

On copies of the rewrite load (which passes both gates), one row edited each:

| planted | strict | logical |
|---|---|---|
| `entity_links` weight + 1 | FAIL: `content entity_links` | FAIL: `entity_links` |
| one `linkage_evidence` row deleted | FAIL: `rows` + `content linkage_evidence` | FAIL: `linkage_evidence` |
| one `memory_content` body + one space | FAIL: `content memory_content` | FAIL: `memory_content` |
| one `tracked_files` mtime + 1 | FAIL: `content tracked_files` | FAIL: `tracked_files` |

{#plant-table}

## 4. Coverage: what a checkpoint holds that replay cannot rebuild {#coverage}

| table (dev rows) | replay rebuilds | only a checkpoint holds |
|---|---|---|
| `entities` (212,316) | kind, name, path, tldr, meta, protected, noise | `id` (the key of every link, evidence row and Lance vector), `created_at`, `updated_at`, `vectors_updated_at`, `vectors_partition`, `meta.gmd_content_hash` / `gmd_pass2_done`; `canonical_name` is derived |
| `entity_links` (2,203,733) | by name; the dump writes 2,203,732 (one cross-partition link is out) | a weight set by `bulk_link(update_weight=True)` on a set bit (bug-186) |
| `linkage_evidence` (2,209,293) | 268,201 rows in the dump | 1,941,092 orphan rows (bug-259); evidence a purge dropped comes back on replay (bug-247) |
| `linkage_types` (34) | name, directed, description of the non-default types | `id`, `inverse_of`; a DEFAULT type's changed `directed` / description (`related-to` on dev) |
| `memory_content` (770) | content, mtype, tags, metadata, updated_at | `created_at` |
| `tracked_files` (692) | path, mtime | `last_synced` (the replay's clock) |
| `pending_refs` (76) | every field | `created_at` |
| `partitions` (2) | the name (auto-created) | `id` (4 and 68 on dev become 1 and 2), `root_path`, `kind`, `created_at`, `meta` (defaults on dev, so equal there) |
| `concepts` (197,704) | as a side effect of `upsert_entity` | the ids |
| `derive_stamps`, `derive_history` (8, 171) | nothing | the stamps: a replayed store re-derives every pass |
| `pagerank`, `bitmap_fragments`, `pair_index`, `coref_resolutions`, `saved_queries` | fragments from links; the rest nothing | everything (derived, or empty here) |
| `idempotency_keys` (absent in dev) | the dump's 7-day window | `record_idempotency` itself logs nothing |

{#coverage-table}

Write paths that skip the log (`writepaths.py`, a static census of SQL writes per function,
then read by hand). Each is a way a segment can fail the bridge verify:

- **Vectors bookkeeping:** `upsert_vector`, `gc_vectors`, `drop_vectors` (store.py:3672,
  3752, 3824) update `entities` with no event.
- **GMD content hash:** `ingest_gmd._write_content_hash` (ingest_gmd.py:67) and
  `_clear_gmd_content_hashes` (store.py:7922). Seen in the verify.
- **Opening a Store:** `init` / `_connect` / `_ensure_partition` (store.py:1332, 1372, 2046)
  insert default linkage types and partitions, burn sequence values and create tables; the
  migrations and backfills (`_backfill_canonical_name_if_needed`, `rebuild_entities_indexes`).
  Seen in the verify (the sequences).
- **Partitions:** `partition_add` / `partition_drop` / `rename_partition` / `link_canon`
  (daemon.py:5013, 5136; store.py:1558, 6660).
- **Restructuring:** `merge_partition`, `merge_verb_alias`, `replica_merge._merge_into`
  (force a compaction since 0.61.2), `vacuum`'s evidence delete (bug-107, bug-259).
- **Pending refs:** `add_pending_ref` / `delete_pending_ref` / `_merge_pending_refs` write
  without an event in their own body (their GMD callers log `pending_ref*`; the merge does not).
- **Tracking:** `bulk_mark_tracked` and `clear_tracked_stamps` (store.py:7382, 7876).
- **Idempotency:** `record_idempotency` and `prune_idempotency_keys` (store.py:2485, 2502).
- **Rolled-back transactions** leave their events in the log (bug-248).
- **`cli import_`** updates `entities` with no event (cli/ingest_cmds.py:267).

The in-order replay (`_apply_event_body`) handles 11 ops; the rebuild's fold handles 18. The
7 not in the in-order replay: `pending_ref`, `pending_ref_delete`, `pending_refs_clear`,
`rel_evidence_clear`, `evidence_delete`, `rel_evidence_delete`, `idempotency`. The live tail
holds 25 + 25 + 18 of them, the backup tail 68 + 68 + 30 + 18. {#coverage-ops}

## 5. History: compressing old segments {#history}

| segment | bytes | events | zstd-3 | zstd-9 | zstd-19 `--long` (`-T0`) | xz-6 (`-T0`) | gzip-6 |
|---|---|---|---|---|---|---|---|
| live tail, 5.48 h | 42,810,158 | 258,037 | 2,471,357 (17.3x, 0.03 s) | 2,085,773 (20.5x, 0.19 s) | 1,420,239 (30.1x, 15.4 s) | 1,668,412 (25.7x) | 2,478,265 (17.3x) |
| backup tail, 4.63 h | 119,221,788 | 704,668 | 6,752,326 (17.7x, 0.09 s) | 5,732,595 (20.8x, 0.51 s) | 3,587,281 (33.2x, 24.4 s) | 4,741,528 (25.1x) | 6,806,808 (17.5x) |
| both, 10.1 h | 162,031,946 | 962,705 | 9,224,824 (17.6x) | 7,819,747 (20.7x, 0.67 s) | 4,852,969 (33.4x, 27.4 s) | 6,367,604 (25.5x) | 9,286,280 (17.4x) |

{#history-table}

A day's tail on dev is about 375 MB (the three tails ending 2026-12-02 03:15, 11:50 and the
17:30 copy: 161.6 + 170.7 + 42.8 MB); the inventory's 14-day mean is 278.7 MiB a day. At
zstd-9 that is 14-18 MB a day, 5.2-6.6 GB a year; at zstd-19 `--long` about 11 MB a day at
25 s of CPU per 100 MB. 33.1 removes the roughly 85%
that is no-op churn, so about 1 GB a year at zstd-9. The compression runs off the lock on a
closed segment: zstd-9 is 0.2-0.7 s and under 80 MiB. {#history-notes}

## 6. Consistency: the offset and the rotation lock {#consistency}

Read from the code at `9aa95275`; nothing was run against a daemon.

- **Every append is under `_store_lock`.** Write ops take `d._store_lock`: 66 of 91 `_op_*`
  in their own body (an `ast` scan); the other 25, read by name, are reads, job starters, or
  callers of a function that takes it (the GMD ingest per batch in `_run_ingest_gmd_body`,
  the compaction, the snapshot); the flush and the hook-write drain take it too. `_log_event`
  and `_log_events` append after the catalog write (store.py:1275, 1291).
- **`_snapshot_catalog` already holds it** for `CHECKPOINT` plus a `cp -p` of the writer slot
  (daemon.py:3111). That copy took 0.68-1.10 s for the 2.10 GB file here; it is today's hold
  after every write burst.
- **So the tie is exact when the rotation is inside that hold:** `CHECKPOINT`, copy the slot
  to a pinned file, rename `facts.log` to the next segment name and start an empty one, then
  release. `stat` is 13 us, rename + create 93 us. The checkpoint built later from the pinned
  file covers exactly the segments before the new one: offset 0 of segment N, no arithmetic.
- **A checkpoint from `catalog.read.duckdb` without a pin is not tied.** The snapshot tick
  replaces that file by rename after every write burst, so a builder that opens it after the
  release can read a later state than the rotation; the pin (or the snapshot ident,
  `Store._snapshot_ident`) must be recorded with the segment number under the lock.
- **Lock order.** `_snapshot_catalog` takes `_snapshot_lock`, then `_store_lock`; today's
  compaction takes only `_store_lock`. A rollup that rotates inside the snapshot must take them
  in that order, or it can deadlock against the snapshot tick.
- **The copy stays in a child** (`_copy_out_of_process`, bug-110): a descriptor the daemon
  closes on a DuckDB file drops its lock on it.
- **Slot offsets.** The compaction resets `catalog.A/B.offset` to the new end of the log
  (daemon.py:2777); a rotation resets them to 0 of the new segment, or retires them:
  `_read_slot_offset` has no caller at `9aa95275`, as 17.4 `#why` found.
- **What still breaks the tie:** a rolled-back transaction's events (bug-248) and every
  unlogged write of [[#coverage]] land between two checkpoints without a matching event; the
  bridge verify sees them, which is what it is for. An in-process CLI write with the daemon
  down appends from another process; with no daemon there is no snapshot, but the CLI
  fallbacks that call `dump_catalog_to_log()` rewrite `facts.log` whole and invalidate every
  offset, so the segment needs an identity (number, inode) that a rewrite changes.
- **Readers that assume one monotone file:** `pagerank._adj_log_size` keys a writer's
  adjacency cache by `facts.log` size (a rotated segment can reach an old size again);
  `catalog.A/B.offset`, the `rmx daemon status` size lines (daemon.py:1623, 3397, 3452,
  6732), `rmx compact-log` / `dump-log` / `rebuild --from-log` (cli/catalog_cmds.py:1351-1430)
  and 17.4's backup copy.

## Recommendation {#recommendation}

- **Encoding:** Parquet, zstd level 3, one file per table, written from the pinned snapshot in
  a child process with `memory_limit=256MB` and 4 threads (0.8 s, 608 MiB, 35 MB), plus the
  `schema.sql` that `EXPORT DATABASE` writes, so a load is one `IMPORT DATABASE` (5 s). Keep
  the derived tables in it (6.6 MB) so a load needs no re-derive; mark them derived.
- **The checkpoint's own gate:** strict, against the pinned snapshot, with 18.3 R5's
  session-stable sequence leg (`nextval` equal), not `last_value`.
- **The bridge verify:** logical, `load(checkpoint N-1) + segments ≟ checkpoint N`, with JSON
  canonicalized. A failure never blocks the new checkpoint (the catalog is the authority): it
  marks the segment an unverified bridge, keeps it, and is counted and reported.
- **The tail replay:** the rebuild's fold seeded with the checkpoint, not `apply_log_delta`,
  which misses seven ops and pays per event (and bug-120's plan retires it). The fold is lossy
  over a whole log too (six tables differ above); seeded with a checkpoint it only ever spans
  the segments since the last one, so a defect is bounded to a segment and the bridge verify
  names it.
- **History:** zstd-9 per closed segment, off the lock.

## Risks for the spec {#risks}

1. **The bridge verify fails today on any real day.** The GMD content hash, the vectors
   bookkeeping, the Store-open writes and the restructuring ops are unlogged; the spec must
   either log them, exclude them from the logical projection by name, or accept "unverified"
   segments as the normal case. Seen on a 90 s workload.
2. **Replay throughput.** 47-133 events/s in order; a 5.5 h tail is 32-91 min. The verify must fold
   first, or it will hold a core for longer than the rollup's budget.
3. **Two replays exist and disagree** (11 ops against 18). The spec names one.
4. **Ids.** Replay renumbers entities; Lance vectors and every id-keyed table follow the ids
   (the reason the checkpoint must be a table copy, not a dump).
5. **Sequence reporting.** `IMPORT DATABASE` leaves `last_value` NULL; a strict nine-leg
   gate fails on it unless the sequence leg is `nextval`-based.
6. **Schema drift.** A checkpoint carries the schema it was taken under; a load into newer code
   runs that code's migrations after `IMPORT`, which are themselves unlogged writes.
7. **Memory.** Without a `memory_limit` the Parquet build peaks at 1.8 GiB; at 128 MB it
   fails. 256 MB is the measured floor here.
8. **Orphans ride along.** The checkpoint carries bug-259's 1.94 M orphan evidence rows the
   dump drops; that is faithful to the catalog, and 31.2 removes them.
9. **History volume.** 6.6 GB a year at zstd-9 before 33.1; L454's spirit keeps it all.

## Not measured {#not-measured}

- A rollup inside a running daemon, under writer load: the hold times are a copy and a rename
  measured on scratch files.
- A seeded fold (checkpoint + folded segments): it does not exist; only the key counts it
  would write were measured.
- A full day of contiguous segments: the 03:15-11:50 tail was compacted away before the copy;
  the day's figure is the sum of the compaction lines and the two tails' ratios.
- The fleet: dev only. viascope and cliquedb also have snapshots over the gate.
- Lance: the vectors are keyed by entity id; their consistency with a loaded checkpoint was
  not checked.
- The Parquet load into the current code's schema by `INSERT ... BY NAME` (only `IMPORT
  DATABASE`).

## Scripts {#scripts}

In `workflow/measurements/factslog-checkpoint-2026-12-02/`, run with `.venv-eval/bin/python -I`
on copies in `/private/tmp/claude-501/perf-checkpoint-20261202/`: `schema.py` (tables, rows,
slots, columns), `encode.py` (one encoding per process), `compress.sh` (each installed
compressor), `load.py` (`IMPORT`, copy, the sequence check), `fp.py` (strict and logical
fingerprints, the gate), `verify_tail.py` (the workload, the replays, the planted rows),
`rowdiff.py` and `entdiff.py` (the rows behind a failed gate), `tailcut.py` (cut a tail at a
compaction offset), `tailfold.py` (keys after a fold), `rebuild_time.py` (today's rebuild),
`writepaths.py` (the unlogged-write census). Raw outputs beside them: `results/`.
