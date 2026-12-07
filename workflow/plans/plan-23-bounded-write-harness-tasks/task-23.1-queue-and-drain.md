---
gmd: "0.1"
id: task-23.1-queue-and-drain
title: "Task 23.1: one bind/recorder core with three front-ends (durable queue drain, non-consuming tail, bounded steps), offsets committed in the batch transaction, and one tick registry; learn_queue re-based on it"
tags: [task, queue, drain, tail, lock, partition, exactly-once, tick, bug-098, bug-099, wave-1]
metadata:
  node_type: task
  status: pending
  created: 2026-10-07
  updated: 2026-11-27
---

# Task 23.1: queue, tail, bounded steps, and the tick registry {#root}

> Plan: [plan-23-bounded-write-harness](../plan-23-bounded-write-harness.md)
> Status: **BUILD-READY** (revision round 15, 2026-11-13: [[#merge-order]] only: the
> "plan-26" gate narrowed to 26.1 + 26.2, bug-216 placed before bug-185, 23.5 R9 after the
> 26.6 R3 residual (plan review L1, L3, L4); no requirement changed; see [[#rev-round-15]].
> Earlier: revision round 14, 2026-11-09: wording-only fold of
> [[bsd-plan23-3-5-freshness-62a2465]]. The bug-177 holder named in [[#facts]] round 11 is
> corrected, and [[#merge-order]] gains bug-185 and 23.3 ∥ 23.5. No requirement changed; see
> [[#rev-round-14]]. Earlier: revision round 13, 2026-11-09: narrow confirm
> [[bsd-plan23-fold-additions-a9147d5]] folded, all 6 findings (s1, s2, s3, m1-m3): the
> authoring time survives facts.log replay (the `memory_content` event carries `updated_at`;
> both replay paths pass it and order by it); the in-window merge is `newest_by_ts`, with the
> subject labels unioned; R11.2 names the wall-clock residual; the m2 rationale reworded; see
> [[#rev-round-13]]. Build order unchanged: 3.7 → bug-178 → plan-26 → 23.2 → 23.1.) Earlier:
> (revision round 12, 2026-11-09: freshness confirm
> [[bsd-plan23-1-2-freshness-confirm-1c0b66a]] folded, all 10 findings (b-n1, s-n1, s-n2,
> m1-m7): the `memory_compile` apply is bounded in [[task-23.5-read-path-and-holder-bounds#r9-compile-apply]];
> R11's queued apply never overwrites a newer digest; the queue tables' DDL is in
> `init_catalog`; see [[#rev-round-12]]. Build order unchanged: 3.7 → bug-178 → plan-26 → 23.2
> → 23.1.) Earlier: (**revision round 11, 2026-11-09: freshness fold of
> [[bsd-plan23-1-2-freshness-9bcf464]]** (b1, b2, s1, s2, m1, m4, m5, m6), re-cited against HEAD
> `9901589` (`src/` identical to `9bcf464`); new [[#r11]] (the `hook_writes` queue that closes
> bug-177) and [[#ac-21]]; R1.6 item 2 and AC-20 rewritten against HEAD's
> `_install_writer_store(st, slot)`; R8 / AC-13 un-retired narrowly; [[#non-goals]] and
> [[#merge-order]] added; see [[#rev-round-11]]. Revision round 8, 2026-10-15: re-review [[bsd-plan23-17-spec-rereview-r8-23ad703]]
> (ns23-r8-4, nm23-r8-4); see [[#rev-round-8]]. Revision round 7, 2026-10-15: re-review [[bsd-plan23-17-spec-rereview-r7-331b414]]
> (nb23-r7-1, ns23-r7-1, nm23-r7-1, nm23-r7-2, nm23-r7-3); see [[#rev-round-7]]. The non-harness
> lock holders d9az gives plan-23 are task 23.5's, not this task's. Revision round 6,
> 2026-10-15: re-review [[bsd-plan23-17-spec-rereview-r6-0e77da3]]
> (ns23-r6-1, ns23-r6-2, ns23-r6-3, nm23-r6-1, nm23-r6-2) with d9ag and d9ao; see
> [[#rev-round-6]]. Round 5, 2026-10-14: re-review [[bsd-plan23-17-spec-rereview-r4-878647c]]
> (nb23-r4-1, ns23-r4-1, ns23-r4-2, nm23-r4-1, nm23-r4-2) and the user's writer-handle idea
> (R1.6, ADOPTED (d9ag)); see [[#rev-round-5]]. Revision round 10, 2026-10-15: R1.6 item 1 and
its mutation synced to 23.5 R4's owner order (nm23-r10-5); see [[#rev-round-10]]. **Installer signature (d9cd):** R1.6's one installer is the bug-batch branch's `Daemon._install_writer_store(st, slot)` (init then install); set `st.writer_lock` inside it. **Owner hand-off amended by 23.5 R4 (round 9):** `_FairLock` sets `_owner` under `_mu` in `_pass_or_release_locked`; the woken waiter does not write it — build R1.6 item 1 to that order ([[task-23.5-read-path-and-holder-bounds#r4]]). Round 3: [[#rev-round-3]]. Round 2: [[#rev-round-2]])
> Depends on: 23.0 (test sandbox), 23.2 (hold + write-count recorder), and **the bug-105 hotfix
> MERGED TO `master`** (branch `bug-105-fragment-partition`, at whatever sha its last clean
> ch-bsd audit closes on, with its five test files; merged in 0.78.0, [[#facts]] round 6). 23.1 does not start before that merge, and
> it never carries hotfix commits itself (nb23-r4-1). **Round 11 (m6):** also task 3.7 MERGED
> (R11 builds on its `verbs.py::_write_or_local` and `classify_transport_error`; m5 on its
> `INTERNAL_CLI`) and plan-26 task 26.2 MERGED (its `#impl-notes-r6` n1 switch of
> `Store.add_memory`'s bare `con.commit()` to `_maybe_commit`; R11's batch calls `add_memory`
> inside `batch_transaction`, where a bare commit splits the batch). Merge order:
> [[#merge-order]].
> Blocks: 23.3; 16.6's Wave 1 slice; 22.2 (and so 22.5, 22.3); 17.1; 19.2; **bug-177's close
> (R11, AC-21; pulled into the pre-plan-24 queue by [[finished-pop-rewrites#goal-2026-11-09]])**
> Not gated on 23.4: the `bind` seam serves either verdict (decision-log #s-2).
> bug-113 is FIXED (0.79.0, merged `74f8f98`), so `replica_merge` runs live through
> `_op_replica_merge`; R8 / AC-13 are UN-RETIRED narrowly in round 11 (s2): `merge_slots` carries
> the three queue tables. Round 6's "Not gated on bug-113 … nothing in 23.1 runs
> `replica_merge`" is superseded.

rel: part-of -> [[plan-23-bounded-write-harness]]
rel: depends-on -> [[task-23.0-test-sandbox]]
rel: depends-on -> [[task-23.2-lock-hold-fixture]]
rel: implements -> [[plan-review-2026-10-14#t2-fixes]]
rel: implements -> [[plan-review-2026-10-14#t8-amendments-body]]
rel: derives-from -> [[bsd-plan23-spec-review-3104a81#findings]]
rel: derives-from -> [[bsd-decision-log-review-a192ba2#s-1]]
rel: derives-from -> [[bsd-decision-log-review-a192ba2#s-3]]
rel: related-to -> [[project_bug098_writer_partition_race]]
rel: related-to -> [[exploration-storage-concurrency-redesign#option-a]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-32dde06#nb23-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-32dde06#nb23-2]]
rel: implements -> [[plan-review-2026-10-14#t9]]
rel: implements -> [[plan-review-2026-10-14#t9-fixes]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r3-6091648#nb23-r3-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r3-6091648#ns23-r3-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r3-6091648#ns23-r3-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r3-6091648#nm23-r3-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#nb23-r4-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#ns23-r4-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#ns23-r4-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#nm23-r4-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#nm23-r4-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r4-878647c#writer-handle]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r6-0e77da3#ns23-r6-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r6-0e77da3#ns23-r6-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r6-0e77da3#ns23-r6-3]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r6-0e77da3#nm23-r6-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r6-0e77da3#nm23-r6-2]]
rel: implements -> [[plan-review-2026-10-14#t12-approvals]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r7-331b414#nb23-r7-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r7-331b414#ns23-r7-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r7-331b414#nm23-r7-1]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r7-331b414#nm23-r7-2]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r7-331b414#nm23-r7-3]]
rel: depends-on -> [[plan-of-plans#decisions]] {row: "plan-23 · 23.1 split"}

## Amended 2026-11-27 (spec alignment): 23.1b and 23.1a in place; 23.1c is rewritten at entry {#amended-2026-11-27}

rel: derives-from -> [[spec-alignment-2026-11-26#rows-11-13]]
rel: depends-on -> [[task-hook-writes-queue]]

align-r11-13 read this spec against `master` `34607998`. The lead ruled in L301, and the user
answered Q118 to Q120. This file holds three tasks ([[plan-of-plans#decisions]], "plan-23 · 23.1
split"), and they fare differently:
- **23.1b** (R1.6, AC-20) and **23.1a** (R1.1 to R1.5, R2 to R10) are amended in place:
  [[#amended-23-1ba]]. Where a row of that table and a line below differ, the table governs.
- **23.1c** (R11, AC-21) is **rewritten at entry** (L244) and is not amended here:
  [[#header-note-23-1c]].

The revision rounds below are history and are not edited. {#amended-2026-11-27-lead}

### 23.1b and 23.1a: what changed {#amended-23-1ba}

| anchor | change | authority |
|---|---|---|
| 23.1b [[#r1]] item 6, [[#ac-20]] | Holds, unbuilt. Cites are read by symbol: `daemon._FairLock` has no owner yet, and four direct `self.store = Store(…)` sites remain. AC-20's two-run WARN census rides the release's one full suite on `rmxtest7`. AC-20's spies give way to 23.2's recorder: a busy or held state is a real one (`#test-discipline` rule 4) | L301; L286 |
| 23.1a [[#r1]] item 3, "The harness refuses the SQLite backend" | Deleted. The SQLite backend went with S1 (`72b07b6d`), so there is nothing to refuse | L301 |
| 23.1a [[#r8]] item 2, last sentence ("The SQLite backend gets no DDL for them") | Deleted, for the same reason | L301 |
| 23.1a [[#r8]], "an explicit 10-table list" | It is 11 tables now (`pending_refs` joined), in three copies in `replica_merge.py`. Cite the tuple by symbol, never by count | L301 |
| 23.1a [[#r6]] items 1 and 4 | The flush tick already runs `Daemon._drain_hook_writes()`, and a boot drain exists (C2). The tick registry replaces both: `hook_writes` becomes a registrant, and neither call survives beside the registry | L301; L212 |
| 23.1a [[#r3]] | Three additions that 23.1c's re-base needs: a per-entry error policy (a rejected entry rolls back alone and goes to `bad/`, as C2's fold `d6dcbe44` does, L245); a durable-append option (one fsync'd file per entry); and a refusing overflow mode (a full queue refuses the append with an error, and never drops an acknowledged write, Q119 = a) | L301; L245; Q119 |
| 23.1a [[#r6]], [[#r2]] | R6 gains a nudge (a fire-and-forget wake so an idle daemon drains at once, L183 (3)) and a pending count read from the queue files with no socket (L184) | L183, L184 |
| 23.1a `queue_status` (R3 items 5 and 6) | One status lists every queue by name. `rmx queue status` is that listing; it sits in the existing dirty-queue group (`cli.queue_cmd`), and `rmx queue clear` stays dirty-only | L301; L183 (4) |
| 23.1a [[#test-strategy]], [[#ac-15]] | Tests extend the feature's files (`tests/test_learn_queue.py`, and `tests/test_hook_writes.py` for 23.1c). No per-task log name or file. AC-15's source-text check plants a must-fail case. No spy on `discovery.daemon_status`. Waits become gates (`#test-discipline` rules 1, 4, 5, 6, 9) | L301 |
| 23.1a [[#r1]] items 1 to 5, [[#r2]] to [[#r7]], [[#r9]], [[#r10-contract]], AC-1 to AC-19 | Hold, unbuilt: there is no `bounded.py`, and bugs 099 and 106 are open. 29.6 re-points the cites after 29.5 | L301 |

{#amended-23-1ba-table}

### Header note, 23.1c (R11, AC-21): rewritten at entry {#header-note-23-1c}

**This part is rewritten at entry (L244) and is not amended here.** Nothing in [[#r11]],
[[#ac-21]] or [[#non-goals]] was changed on 2026-11-27. C2 (`f76db480`, `d6dcbe44`) built most
of R11 on an interim spool, L183 reverses R11.4 and R11.5, and L184 adds a read side. The
rewrite works from:
- **the checklist:** [[spec-alignment-2026-11-26-reports#rows-11-13]], the 23.1 table's rows from
  "23.1c `#facts`" to "R11.8", row by row;
- **L301:** 23.1c keeps C2's one-file-per-entry storage, under `BoundedQueue`. The re-base
  is: the storage under `BoundedQueue`; the registrant under the shared budget;
  `bind(create=False)` with `batch_transaction`; `bad/` as the dead-letter policy; and the
  adoption of leftover spool files at the first boot. One `rmx queue status` covers every
  queue, and `queue clear` stays dirty-only;
- **L183 and L184:** every `memory_add` is enqueue-and-return, and reads consult the pending
  queue. R11.4's dial-then-enqueue is gone, with its probe, `deadline=`, `ENQUEUE_RESERVE_S`,
  `MIN_DIAL_S` and the "daemon busy:" wording. `queue=` and a receipt (name, queue file, `ts`)
  stay. R11.5 and [[#non-goals]] bullet 3 ("the global store's promote legs") are rewritten.
  R11.8 is new: `memory get` on a miss returns the newest pending entry marked `pending`, and
  `memory recall` merges lexical matches after the applied hits. Both are file reads with no
  socket. U1 merges first, because it edits the same recall legs;
- **Q118 = a (L183's reach):** it covers the `memory_add` verb (CLI and MCP), the digests and
  their global legs. The id-consuming internal writers stay dials, and the rewrite names
  them: `_store(write)`'s `add_memory`, `bus._write_memory` and `memory promote`;
- **Q119 = a (the absent daemon):** enqueue anyway, and say so on stderr. The boot drain
  applies the entry and L184 makes it readable. This ends PreCompact's in-process store open
  (`handoff._promote_digest`'s absent-daemon branch) and gives way on L212's "absent stays
  loud". A full queue refuses the enqueue with an error, and never drops an acknowledged
  write;
- **Q120 = a (23.5's w1c rider):** the drain re-checks a queued write's partition on the
  writer, and a mismatch is a failed entry, counted. "Fails loudly" stays for writes that are
  not queued ([[task-23.5-read-path-and-holder-bounds#w1c-rider-req]]);
- **the producers, restated:** Stop runs `focus summarize --promote --timeout 8`, and PreCompact
  runs `rmx save-state --precompact --no-sync --timeout 10`. So [[#facts]] round 11's "no
  generated hook reaches `_promote_digest`" is false today;
- **tests:** extend `tests/test_hook_writes.py` on the real held-writer harness (T0.9 (c)'s
  `hold_writer()`); no 70 s wait, no spy on `discovery.daemon_status`.

rel: depends-on -> [[spec-alignment-2026-11-26-reports#rows-11-13]]

## Facts at HEAD `b1c4324` this spec builds on {#facts}

- `daemon._drain_learn_queue` (`daemon.py:2079`) takes `_store_lock` ONCE PER coalesced entry
  (`test_the_drain_yields_the_writer_lock_between_entries` pins it), with a whole-tick deadline
  `LEARN_DRAIN_BUDGET_S` (5 s, `:647`), a shutdown stop, fatal-invalidation handling (mark repair,
  arm deferred exit, stop) and a re-append `requeue` of the remainder.
- `learn_queue.read_rotated` (`learn_queue.py:92`) parses, coalesces (UNION of hits per pattern),
  bounds (newest `MAX_QUEUE_LINES` win, overflow counted) and UNLINKS the rotated file BEFORE any
  entry is applied. Nothing reads an orphaned `*.draining` file. bug-099 is this silent loss.
- `_runner` (`daemon.py:2035`) drains only learn, then flushes fragments under the lock.
- `Store.with_partition` (`store.py:1911`) mutates the ONE writer Store's binding;
  `_partition_keeping_yield` (`daemon.py:3313`) is the only yield that restores it (bug-098).
  `_learn_grep_hits` (`daemon.py:4295`) writes into whatever is bound at rest.
- `Store.transaction` (`store.py:4233`) flushes dirty fragments AFTER `COMMIT` and only prints a
  failure. On the DuckDB backend fragments are rows of the `bitmap_fragments` table
  (`_flush_fragments_duckdb`), keyed by the BOUND `partition_id`, so they can be written inside the
  batch's own transaction.
- `replica_merge` keeps the A-side row on conflict for tables without `updated_at`.
- `rmx learn status` (`cli.py:7292`) runs in the CLI and shows the queue depth only when learning is
  OFF; the overflow reaches only the daemon's `rmxd.log` line.

Added in revision round 2, each re-read at HEAD `3357c44`:
- **The fragment cache is partition-agnostic (bug-105).** `Store._fragments: dict[str, BitMap64]`
  and `_dirty_fragments: set[str]` are keyed by LINKAGE only (`store.py:1055-1056`; the comment
  above them still says the Store is bound to one partition for its lifetime). `with_partition`
  (`store.py:1911-1952`) swaps `_partition_id`, `_partition_name` and `_vs`, and never touches the
  fragment cache. `_load_fragment` (`store.py:4080`) and `_flush_fragments_duckdb`
  (`store.py:4156`) use whatever partition is bound at the moment they run.
- **`with_partition` auto-creates.** It runs `INSERT OR IGNORE INTO partitions(name, kind,
  created_at)` for any name it is given (`store.py:1911-1952`), so a typo creates a partition.
- **`Store.transaction` nests silently** (`if self._in_transaction: yield`, `store.py:4245`) and
  flushes fragments only AFTER `COMMIT` (`store.py:4256-4269`).
- **Learn evidence is not idempotent (bug-106).** `_learn_grep_hits` (`daemon.py:4295`) calls
  `store.link("mentions", …)` and `store.add_evidence(…)` per `(file, line)`. `add_evidence`
  (`store.py:5267`) is a plain `INSERT INTO linkage_evidence`, and `linkage_evidence` has no
  primary key or unique constraint (`duckdb_catalog.py:162`). Two identical learns give two sets of
  evidence rows (the re-review's probe 2: 4 rows from 2 learns). The `link` half IS idempotent (a
  set bit).
- **The live store is already contaminated.** The re-review's census of a tmp copy of this repo's
  read snapshot found fragment bits under the wrong partition (`sessions-refmatrix mentions`
  195,003 of 422,811). The repair is bug-105's hotfix (d9a), not this task.

Added in revision round 3, read read-only in the hotfix clone `/Volumes/littlebig/refmatrix-bug105`
(branch `bug-105-fragment-partition`, commits `0d05525`, `20c5ab4`, `4fb803b`; line numbers are the
clone's at `4fb803b`), and at HEAD `5a8bf29` for the rest:
- **The hotfix's cache.** `Store._fragment_cache: dict[(partition_id, partition_name), dict[str,
  BitMap64]]` and `_dirty_by_binding: dict[(partition_id, partition_name), set[str]]`
  (`store.py:1063-1064`). `_fragments` and `_dirty_fragments` are PROPERTIES that return the
  CURRENT binding's view (`store.py:1076-1082`). `flush_fragments` (`:4174`) iterates
  `_dirty_bindings()` and writes each binding's dirty set under its own partition, then restores
  the caller's binding.
- **The guards read every binding** (`4fb803b`, audit #b-1). `Store.has_dirty_fragments()` and
  `Store.dirty_fragment_count()` (`store.py:1091-1097`) span every binding; `_runner`'s periodic
  flush (`daemon.py:2066`) and `Store.transaction`'s post-commit flush (`store.py:4502`) call them.
  No caller outside `store.py` reads `_dirty_fragments` any more.
- **Rename and merge keep their bits** (`4fb803b`, audit #b-2/#s-1). `rename_partition`
  (`store.py:1599`) calls `flush_fragments()` then `_clear_fragment_caches()` BEFORE it renames,
  so the name in the key can never split one partition into two caches. `merge_partition`
  (`store.py:1648`, real runs only) flushes every binding and clears the cache before it remaps
  entity ids and drops SRC (`:1692`), and at the end clears the cache again and calls
  `repair_fragments(dry_run=False, manifest_dir=root / "backups")` (`:1949-1954`), which re-homes
  every bit of the dropped SRC id to its entity's partition.
- **The repair is a union with a manifest, not a rebuild** (`20c5ab4` + `4fb803b`;
  `store.py:4308`). Each partition's fragment becomes the UNION of the `entity_links` bits of its
  entities and every existing fragment bit whose entity lives in it (moved there if it sat under
  another partition). Only two kinds of bit are dropped: a bit whose ENTITY is gone
  (`dropped_dead`) and a bit whose CONCEPT is gone (`dropped_dead_concept`); both go to a JSONL
  manifest under `backups/fragments-repair-<stamp>-{dryrun|applied}.jsonl`, written before any
  change. Dry run is the default and writes nothing (it overlays unflushed cache bits instead of
  flushing). Skipped `entity_links` rows are counted (`links_skipped`); fragment directories of
  unknown partitions are left on disk and reported (`unread_dirs`). Its docstring records why a
  pure rebuild from `entity_links` was rejected: on the census copy it would have lost 74
  own-partition bits and 442 foreign bits that existed only in fragment rows (nm23-r3-2).
- **`facts.log` events are appended at once, inside any open transaction.** `Store._log_event`
  (`store.py:1080`) opens the log and appends; `link` logs its `link` event (`:4366`) and
  `add_evidence` its `evidence` event (`:5293`) right after their statements, whether or not a
  transaction is open. `rebuild_index_from_log` replays `link` / `unlink` / `evidence` events
  (`store.py:7648`, `:7676-7681`). A batch that rolls back therefore leaves events for rows the
  catalog never committed (ns23-r3-2). (Round 3 also said "the A/B slots delta-replay from byte
  offsets into the same file"; that is FALSE at HEAD, see round 5 below.)

Added in revision round 5. The round-3 bullets above describe the hotfix at `4fb803b`, which later
audit rounds superseded; where they differ, these win. Hotfix facts were read read-only in the
clone at `fb285cc` (2026-10-14 14:20, r3 remedies; an r4 audit is running), and are cited as
the shape of the EXISTING code 23.1 builds on once it merges, not as a pin (nb23-r4-1):
- **Merge's store-wide fragment work runs under the writer lock it was given**
  (`27b3653` r2 #b2-1, `fc4c8d1` r3 #b3-1). `merge_partition` (`store.py:1648` at `fb285cc`)
  runs its pre-flush + `_clear_fragment_caches()` inside `with _lk:` (`:1698-1701`), and its end
  block, also inside one `with _lk:` (`:1962-1969`), (1) moves the home binding SRC → DST,
  (2) FLUSHES (never clears; a clear discarded an unlink made in a lock-yield gap and the union
  repair then wrote the bit back from the stale row), and (3) calls
  `repair_fragments(dry_run=False, manifest_dir=root / "backups", id_map={src: dst for every
  collision})`.
- **A concept is alive if its id is in `entities` OR `concepts`** (`27b3653` r2 #b2-2;
  `store.py:4360-4364`). A typed edge or `has-part` uses a doc / memory / code entity as the
  concept, and only `kind='concept'` entities have a `concepts` row; the code comment records
  that the concepts-only test called 4,025 live bits dead on a copy.
- **`repair_fragments(*, dry_run=True, manifest_dir=None, id_map=None)`** (`store.py:4325`,
  `fc4c8d1` r3 #s3-1): `id_map` (old entity id → new id) is applied to BOTH halves of every bit
  before it is classified, so a merge's colliding SRC ids move instead of being dropped as dead.
  Its docstring: "Caller holds the writer lock (the daemon op does)."
- **The hotfix's own regression suite**, as of `fb285cc`: `tests/test_fragment_partition_scope.py`,
  `tests/test_fragment_repair_audit.py`, `tests/test_fragment_repair_audit_r2.py` (among them
  `test_merge_store_wide_flush_and_repair_run_under_the_writer_lock`,
  `test_merge_interleaved_unlink_is_not_resurrected`,
  `test_repair_keeps_a_fragment_only_bit_whose_concept_is_a_live_doc`) and
  `tests/test_fragment_repair_audit_r3.py` (among them
  `test_p3_home_binding_rebind_happens_under_the_writer_lock`,
  `test_p7_merge_collision_bits_are_remapped_not_reported_dropped`). Each reads
  `bitmap_fragments` rows by SQL.
- **Decisions on the binding-local views** at `fb285cc` (nm23-r4-1): the only `if` / `for` /
  `in` tests on `_dirty_fragments` / `_fragments` in `src/` are inside `_load_fragment`
  (`store.py:4163`), `_flush_current_binding` (`:4219`, `:4225`) and `_flush_fragments_duckdb`
  (`:4247`). Many other methods MENTION the views (`save_bitmap`, `bulk_link`, `link_many`,
  `purge_entity`, `_bulk_purge_ids`, `_merge_fragment_all_partitions`,
  `_drop_legacy_fragment_raw`), to set or discard bits, not to decide a flush.
- **Nothing reads the A/B slot offsets** (nm23-r4-2), at HEAD `39dffbb`: `_read_slot_offset`
  (`daemon.py:2796`) has no caller in `src/`; `_refresh_replica_now` is a no-op ("writer rotation
  is DROPPED … the refresh thread is no longer started", `daemon.py:2812-2826`). Offsets are only
  WRITTEN (compaction, `daemon.py:2318-2321`; the rotation bootstrap seed, `:2841-2846`).
- **Compaction is size-gated with a floor** (ns23-r4-2): `_compact_factslog_if_needed`
  (`daemon.py:2274`) skips while `size < max(threshold, floor)` unless `force=True`
  (`:2309-2312`), and the floor holds a big store off "until it grows past" its compacted size
  times 1.25. `rmx compact-log --force` and the daemon op `compact_factslog` (`daemon.py:4020`)
  are the forced paths.
- **`_FairLock` records no owner** (`daemon.py:200`): its state is `_mu`, `_held` and
  `_waiters`; `locked()` says whether SOME thread holds it, never which. A held-lock assert needs
  an owner field (R1.6).

Added in revision round 6, read at HEAD `3d3c798` (0.78.1; `src/` identical to `0e77da3`). The
hotfix is merged; these bullets correct the round-5 ones where they differ (R1.1 item 7's
correction pass, nm23-r6-1):
- **Live merge is fenced (d9ae).** `_op_partition_merge` (`daemon.py:4051`) answers a dry run
  and REFUSES a live merge ("live partition merge is disabled (bug-105 #b4-1/#s4-1)"); merge runs
  only OFFLINE, with the daemon down, as `Store.merge_partition(…, lock=None)`. The
  `merge_partition` docstring (`store.py:1682`) says "no production caller since bug-105 r4
  fenced the live merge". The merge redesign is the helix plan's (d9ac). Round 5's "an r4 audit
  is running" is superseded: r4 ran, and its outcome is this fence.
- **The hotfix's suite is FIVE files.** `tests/test_fragment_partition_scope.py`,
  `tests/test_fragment_repair_audit.py`, `_r2.py`, `_r3.py`, and `_r4.py` (the fence, the M1
  periodic-flush guard, M11 `links_skipped`, M14 the canonical verb, the r5 remap pins). `_r4.py`'s
  `test_periodic_flush_persists_another_bindings_dirty_bits` (`:117`) pins `_periodic_flush`
  (`daemon.py:228`), the function R6.1 re-plumbs into the tick: it is AC-3d case (i)'s pre-image.
- **The repair's links half has the liveness gate (bug-111, 0.78.1).** In `repair_fragments`
  (`store.py:4326`), an `entity_links` row whose entity has no partition is skipped and counted in
  `links_skipped` and `links_dead_entity`; a row whose concept id is in neither `entities` nor
  `concepts` is skipped and counted in `links_dead_concept` (`store.py:4379-4395`). Those rows are
  LEFT in `entity_links` for plan-22's `dangling-link` class (d9an). So "the bitmap rebuilt from
  `entity_links`" is the bitmap of the ALIVE rows only.
- **Purge rebinds directly (bug-111 r2).** `_clear_purged_bits` (`store.py:6315`), called by
  `purge_entity` (`:6059`) and `_bulk_purge_ids` (`:6400`), visits every partition by assigning
  `_partition_id` / `_partition_name` directly from one read of `partitions`, not through
  `with_partition`, and restores the caller's binding in a `finally`. Its docstring: "Caller
  holds the writer lock."
- **The daemon assigns its writer Store at 8 sites** (ns23-r6-2): `serve_forever` (`daemon.py:1665`
  boot open, `:1734` init slot rebind, `:1757` its legacy fallback), `_bootstrap_rotation_if_needed`
  (`:2888` asymmetric slot repair, `:2924` legacy bootstrap), `_op_replica_merge` (`:5490` reopen
  after a failed merge build, `:5508` dry-run reopen, `:5557` reopen after the swap). Each is
  `self.store = Store(…)` / `d.store = Store(…)` followed by `db_path` and `init()`.
- **`replica_merge` is broken on real stores and has no producer of diverged slots** (bug-113,
  open; `bug_registry.md:166`): `merge_slots` builds its target with `duckdb_catalog.init_catalog`,
  which lacks `entities.vectors_partition`, and merges an explicit table list. Writer rotation is
  dropped (`_refresh_replica_now`, `daemon.py:2814`, a no-op). R8 / AC-13 are RETIRED (d9ao).
- **`_compact_factslog_if_needed` (`daemon.py:2307`) takes the lock itself**: its size gate runs
  unlocked, then `with self._store_lock:` (`:2346`) wraps `dump_catalog_to_log()` and the slot
  offset reset; the floor bookkeeping and log lines run after the release. `_FairLock`
  (`daemon.py:242`) is NOT re-entrant: a thread that holds it and calls `acquire` again queues
  behind itself (nm23-r6-2).
- Line moves since round 5: `_FairLock` `daemon.py:242` (was 200), `_read_slot_offset` `:2798`,
  `_refresh_replica_now` `:2814`, `_load_fragment` `store.py:4152` (its decision at `:4164`),
  `_flush_current_binding` `:4218` (decision at `:4220`).

Added in revision round 7, read at HEAD `77ac38f` (`src/` unchanged since `0e77da3`):
- **The shutdown close takes no lock and its flush failure is swallowed (nb23-r7-1).**
  `serve_forever`'s finally closes the writer on a new thread `rmxd-close`: `_do_close` runs
  `self._st().close()` (`daemon.py:2018-2020`) with no `_store_lock`, bounded by
  `close_budget`; a captured error is logged as "store close failed" (`:2037-2038`).
  `Store.close()` runs `try: self.flush_fragments() except Exception: pass`
  (`store.py:2173-2176`) before it closes the read view and the connection, each in its own
  bare `except: pass` (`:2177-2188`). So a `WriterLockNotHeld` raised by the flush never
  reaches `close_err`, and the bits dirtied since the last periodic tick are dropped unsaid.
- **The init slot rebind runs unlocked (nb23-r7-1).** `serve_forever`'s rebind
  (`daemon.py:1727-1732`) runs `CHECKPOINT`, `flush_fragments()` and `close()` in one `try`
  whose `except` logs "init slot rebind: close failed" and so skips `close()` when the flush
  raises; it is under no lock. Both `_bootstrap_rotation_if_needed` branches already wrap
  the same sequence in `with self._store_lock:` (`:2871`, `:2911`).
- **Purge writes Lance before it reaches the rebind (ns23-r7-1).** `purge_entity`
  (`store.py:5990`) calls `_drop_lance_for_purge` at `:6015` and `_clear_purged_bits` only at
  `:6059`; `_bulk_purge_ids` (`:6363`) drops Lance at `:6385` and clears bits at `:6400`;
  `purge_path` (`:6188`) calls `_drop_lance_for_purge_batch` at `:6207` and then
  `purge_entity(…, _skip_lance=True)` per id. A Lance delete commits a version even with no
  match (Lance 6.0.1, the r7 re-review's run).
- **Every `store` attribute assignment in `daemon.py` (nm23-r7-1):** the 8 `Store(…)` sites of
  round 6 and one annotated declaration, `self.store: Store | None = None` in
  `Daemon.__init__` (`daemon.py:728`, an `ast.AnnAssign`, not an `ast.Assign`). `cli.py` sets
  `d.store` on in-process `Daemon` objects at 7 sites (`cli.py:7201`, `:10170`, `:10412`,
  `:10476`, `:10592`, `:10694`, `:10770`); those daemons never serve a socket and never get a
  `writer_lock`, so they are outside R1.6's rule (item 2's "no `writer_lock`" case).
- **23.2's `HoldRecorder` surface is closed (nm23-r7-2).** [[task-23.2-lock-hold-fixture#r2]]
  lists `acquire`, `release`, `locked`, `__enter__`, `__exit__`; it was approved (d9at)
  before `_FairLock.held_by_current_thread` existed, so a recorded daemon would answer R1.6's
  check with `AttributeError`.
- **A concept entity has a `concepts` row (nm23-r7-3).** The `concepts` DDL
  (`store.py:282`: id "equals entities.id where kind='concept'"), with inserts at `:1860`,
  `:2246`, `:2421-2429`; the 0.78.1 gate (`store.py:4388`) calls a concept dead only if its id
  is in neither `entities` nor `concepts`.

Added in revision round 8, read at HEAD `23ad703` (0.78.3; bug-115/116 and bug-117 merged):
- **Shutdown flushes BEFORE it closes (ns23-r8-4).** `serve_forever`'s stop path calls
  `Daemon._final_flush` (`daemon.py:1478`, called at `:2033`), which takes `_store_lock` under
  a bounded acquire and flushes the dirty fragments; only then does the `finally` start
  `_do_close` on `rmxd-close` (`:2052`). On a contended lock `_final_flush` logs `final flush
  skipped: _store_lock contended …; in flight: <ops from _inflight_ops>` (`:1520-1541`). So
  at HEAD a bit dirtied before the stop is normally already in `bitmap_fragments` when
  `Store.close()` runs, and round 7's "the bits dirtied since the last periodic tick are
  dropped unsaid" overstated the impact: the silent swallow in `Store.close()`
  (`store.py`, `Store.close`, its first `try: self.flush_fragments() except Exception: pass`)
  is real, its loss is the residue `_final_flush` did not cover. AC-20's shutdown case
  therefore asserts the MECHANISM (who flushes, under which lock), not the outcome.
- **Line moves since round 7** (src moved under the spec, `77ac38f` → `23ad703`; this spec now
  cites by symbol, and these are the HEAD lines): `_do_close` `:2018` → `:2052`; the init slot
  rebind `:1727-1732` → `:1757-1766`; `srv.bind` `:1807` → `:1841`; the 8 writer-Store sites
  1665/1734/1757/2888/2924/5490/5508/5557 → 1699/1768/1791/2936/2972/5575/5593/5642; the
  `self.store: Store | None = None` declaration `:728` → `:746`; `_compact_factslog_if_needed`'s
  `with self._store_lock:` `:2346` → `:2380`. Round 6/7 text above keeps its `77ac38f` numbers
  as history.

Added in revision round 11, read at HEAD `9901589` (`src/` identical to `9bcf464`), and read-only
in the task-3.7 clone (`task-3.7-verb-it-backlog` at `d093f65`) and the bug-178 clone
(`fix-bug178-bulk-write` at `d13c4d7`). From this round on the spec cites `file::symbol`; a line
number appears only as "at <sha>" (m1). Every earlier round's numbers above are history at their
own sha; the drift table is [[bsd-plan23-1-2-freshness-9bcf464#drift]].
- **The writer installer exists (s1, `ceaecf7`, 0.79.0).** `daemon.py::Daemon._install_writer_store(st,
  slot)` is init-then-install: it sets `self.store`, `self._active_slot` and calls
  `_refresh_read_only_link()`. `daemon.py::Daemon._reopen_writer(slot=None)` opens a Store on the
  slot, runs `init()` + `_connect()`, force-closes on failure, then calls the installer; it guards
  with `assert self._store_lock.locked()`, which `python -O` strips and which proves only that SOME
  thread holds the lock. `_reopen_writer` is reached from `_repair_missing_slot_locked` (the slot
  repair) and `_reopen_writer_after_merge` (`_op_replica_merge`). Four DIRECT
  `self.store = Store(…)` sites remain: `serve_forever`'s boot open, its init slot rebind, the
  rebind's legacy fallback, and `_bootstrap_rotation_if_needed`'s legacy bootstrap (inside its
  `with self._store_lock:`). The boot open and the legacy fallback bind no slot (`catalog.duckdb`).
  Rounds 6-8's "8 sites" are history.
- **bug-113 is fixed (s2; 0.79.0, merged at `74f8f98`).** `replica_merge.py::merge_slots` builds a
  Store-schema target and is reachable live through `daemon.py::_op_replica_merge`, which reopens
  the writer on the merged slot. Its `tables` tuple is an explicit 10-table list (`partitions`,
  `linkage_types`, `entities`, `concepts`, `memory_content`, `entity_links`, `tracked_files`,
  `linkage_evidence`, `saved_queries`, `bitmap_fragments`); a table outside it comes out of the
  merge EMPTY (bug-124, open). bug-178's branch edits `replica_merge.py` too (`_fill_remap`, used
  by `_merge_linkage_types` and `_merge_into`'s remap fill), not the `tables` tuple.
- **The dispatcher never drops a write (b1).** `daemon.py::Daemon.serve_forever`'s request
  dispatch sets `expires` only for a cli READ (`op not in CLI_WRITE_OPS`): "Writes are never
  dropped — a client that timed out on a write has not withdrawn the write." `_op_memory_add`
  runs on the bg pool under `with d._store_lock, d._st().with_partition(…)` and completes once
  the holder releases. So a Stop-hook promote that exits 1 at its 5 s timeout loses the
  CONFIRMATION and the subject filing (`cli.py::_file_under_active_subject` runs only after a
  confirmed `memory_add`), not the digest ([[bsd-plan23-1-2-freshness-9bcf464#p-not-dropped]]):
  10 of 83 Stop promotes on 2026-11-08/09 exited 1 at 5,028-5,087 ms
  ([[bsd-plan23-1-2-freshness-9bcf464#p-promote]]).
- **The three hook-path digest writes each dial `memory_add` themselves** (3.7 at `d093f65`):
  `cli.py::focus_summarize`'s project branch (`_memory_daemon_call("memory_add", …,
  retries=0)`, refusing an absent daemon), `handoff.py::_promote_digest` (save-state's promote;
  `_call(…, timeout=30.0, retries=0)`, in-process Store only when the daemon is ABSENT), and
  `verbs.py::_memory_add_write` (`rmx memory add` / MCP). None goes through
  `verbs.py::_write_or_local`, whose three outcomes are: the daemon's answer; `local_write` on
  `VerbAbsentError`; a raise for busy / refused / undiallable (`classify_transport_error`).
  No generated hook runs `rmx memory add` (`hooks.py` at `9901589`): the Stop hook runs
  `rmx focus summarize --promote --timeout 5`, and PreCompact runs it with `--timeout 30`.
- **Learning is off on this store** (`rmxd.log`: `learn drain: skipped (learning-disabled); 109
  record(s) left queued` every tick; [[bsd-plan23-1-2-freshness-9bcf464#p-learn-off]]).
  `daemon.py::Daemon._drain_learn_queue` resolves `learn_switch.learning_enabled` per tick and
  returns `{"skipped": "learning-disabled", "pending": …}` without draining;
  `tests/test_learn_toggle_sites.py` pins `report["skipped"]` / `["pending"]` and
  `tests/test_learn_queue.py` pins `patterns` / `applied` on the method's dict (m4).
- **The live holders behind bug-177 are not 23.1's code**: the GMD re-ingest that a watch flush
  or a window's first `sync --since` runs (19-40 s for ONE document, 854 single-row upserts for
  `IMPRESSIONS.md`; bug-185, [[task-bug185-bulk-gmd-ingest]] makes it bulk and 23.3 R1 makes each
  document its own step) and the periodic facts.log compaction (~12 s hold at 00:51:08-20; 23.5
  R5 moves it off the lock). R11 makes the HOOK not wait on them; it does not shorten them.
  **Corrected 2026-11-09** ([[bsd-plan23-3-5-freshness-62a2465#p-holder]]): this note first named
  "an agent `sync` (30.6-94.2 s)" as the holder; those `sync --since` runs logged `touched=0`
  and were WAITERS behind the GMD re-ingest.

Added in revision round 12, read at HEAD `77c9f04` (`src/` unchanged since `9bcf464`), and
read-only in the 3.7 clone (`task-3.7-verb-it-backlog` at `e4faf32`) and the bug-178 clone
(`fix-bug178-bulk-write` at `ae7c0c7`):
- **One schema builder (s-n2).** `duckdb_catalog.py::init_catalog` is BOTH the Store's DuckDB
  schema (`store.py::Store.init` → `backend.py::DuckDBBackend.init_catalog` →
  `init_duckdb_catalog(con._duck)`) and the merge target's (`replica_merge.py::_merge_into`
  calls `init_catalog(con, sequence_starts=…)`, bug-113's fix). A table whose DDL is not in it
  exists in neither. `merge_slots(a_path, b_path, target_path, *, dry_run)` cannot tell which
  slot is the writer; only `daemon.py::_op_replica_merge` knows (`prev_writer =
  d._writer_slot_from_store() or d._active_slot or "A"`).
- **`memory_content.updated_at` is the apply time (s-n1).** `store.py::Store.add_memory` sets
  `created_at` / `updated_at` to `time.time()` at the call and logs one `memory_content` event per
  call, after its `con.commit()`. A digest name (`focus_summary_<slug>`) is one row per session,
  re-promoted every turn, by two writers once R11 lands (the dial and the queue).
- **Every write op requests a snapshot (m4).** `_op_memory_add`, `_op_subject_upsert`,
  `_op_subject_link` and `_op_memory_compile_apply` (since 26.6: `_op_memory_compile`, which
  ends its hold block in `d._request_snapshot()` at `1cf3b9f`; round 15, r1 M3) end in
  `d._request_snapshot()`, and so does
  `_drain_learn_queue` after a drain that applied rows. A write that does not request one is
  invisible to every replica reader (`memory recall`, `recall-state`, scan-prompt) until an
  unrelated write does.
- **The promote's time before the dial (m5).** `cli.py::focus_summarize` (3.7) probes
  `discovery.daemon_status(root, retries=0)` itself, THEN computes `deadline = monotonic() +
  timeout`, then dials through `_memory_daemon_call`; R11's `_write_or_local` → `_call` →
  `require_daemon` would probe a second time. Each probe is capped at 0.5 s.
- **Two partition resolvers (m6).** `focus_summarize` reaches `cli.py::_resolve_partition()`,
  which is `discovery.resolve_partition(root, override=<-p>)` (3.7's ONE project-partition
  resolver: `-p` → `$RMX_PARTITION` → `.refmatrix/partition` marker → `store_name(root)`; env and
  file reads only, no socket, no lock); `handoff.py::_promote_digest` passes
  `discovery.store_name(root)`, the resolver's last fallback only. On a store with a marker or
  `RMX_PARTITION` the two producers name different partitions for one digest.
  `verbs.memory_partition` is not lock-free (its `partition_list` fallback can reach the writer).
- **The save-state promote is not on a hook path (m6).** No generated hook reaches
  `_promote_digest`: PreCompact runs `save-state --no-promote --no-sync`; only a user-run
  `rmx save-state` or MCP save-state promotes. `_promote_digest` keeps an in-process `Store`
  fallback for an ABSENT daemon and never raises (it returns `{"error": …}`), and
  `finalize_save_state` files the subject only when `promoted` carries an `id`.
- **The installer refreshes the read link (m2).** `_install_writer_store(st, slot)` always calls
  `_refresh_read_only_link()`. `serve_forever`'s init sequence already ends in one unconditional
  `_refresh_read_only_link()` after the init slot rebind and the marker reconcile, derived from the
  writer it really opened.

Added in revision round 13, read at HEAD `5c7d6bf` (`src/` unchanged since `77c9f04`):
- **The `memory_content` event carries no time of its own (s1).** `Store.add_memory` logs
  `memory_content` with `name, content, mtype, tags, metadata` only; so do the re-logs in
  `Store.reclassify_memories` and `Store.retag_memory`. `Store.dump_catalog_to_log` emits
  `ts = mc.updated_at` and no `updated_at` field. Both replay paths, `Store._apply_one_event`'s
  `memory_content` branch and `Store.rebuild_index_from_log`'s memory-bodies pass, call
  `add_memory` with no time; the rebuild's first pass picks the per-name winner by `ts > prev`.
- **`_bootstrap_rotation_if_needed` runs before the end-of-init refresh (m3).**
  `serve_forever` calls it before the init slot rebind, and its one unconditional
  `_refresh_read_only_link()` comes after both.
{#facts-body}

## Requirements {#requirements}

### R1 One core: `bind`, the batch transaction, the recorder hook {#r1}

`src/refmatrix/bounded.py` holds one core that all three front-ends (R3, R4, R5) run through.

1. **`bind(partition_name) -> ContextManager[Handle]`** is supplied by the store's owner, never
   **Amended 2026-12-06 (L522, Q246 q2):** `daemon_bind` is bug-586's `_daemon_bind`, built first in 0.93.0
   ([[task-bug586-write-ops-bind-partition]]); 23.1 adds only `create=False` and the handle.
   built by a consumer (23 #b-1, d2b). The daemon's implementation, `daemon_bind(d)`:
   `with d._store_lock:` then, INSIDE that hold, `with st.with_partition(name, create=False):`
   and yield the store. The binding is entered after the lock is taken and exited before it is
   released, in one `with`; no binding is ever held across a release. Under Option A (23.4 GO)
   `bind` returns a per-op cursor handle and no consumer's `apply` changes.
   - `with_partition` gains a keyword `create: bool = True`. Existing callers keep today's
     auto-create. `bind` always passes `create=False`: an unknown name raises
     `UnknownPartition(name)` BEFORE any row is written, and the `partitions` table is unchanged
     (nb23-1).
   - **The binding is every piece of state keyed by the partition, not only the id** (nb23-1,
     nb23-r3-1, bug-105, d9a). That includes the state that DECIDES whether to flush, and every op
     that changes a partition's name or id. The mechanism is bug-105's hotfix AS MERGED TO
     `master` ([[#facts]] rounds 3 and 5; nb23-r4-1), ADOPTED with AC-3b and AC-3d as the
     regression tests it must pass (no longer "unchanged"; nb23-r3-1). Its contract, which 23.1 owns from then on, inside
     `store.py` and never in a consumer:
     1. **Per-binding cache.** `_fragment_cache` and `_dirty_by_binding` are keyed by the binding
        `(partition_id, partition_name)`; `_fragments` / `_dirty_fragments` are views of the
        CURRENT binding only, so any rebind switches caches however it is done. Every load reads
        the bound partition's row.
     2. **Every flush writes each binding's dirty set under ITS OWN `partition_id`**
        (`flush_fragments` over `_dirty_bindings()`), never under the id bound at flush time, and
        restores the caller's binding.
     3. **Every "is anything dirty" test spans every binding.** `has_dirty_fragments()` and
        `dirty_fragment_count()` are the only such tests: `_runner`'s periodic flush,
        `Store.transaction`'s post-commit flush, R1.3's pre-flush, R6's tick and R7 use them. No
        code outside `store.py`'s cache internals reads `_dirty_fragments` or `_fragments` (a
        binding-local view) to decide a flush; AC-3d (v) checks it by search.
     4. **An op that changes a partition's name or id first flushes every binding, then clears the
        cache; at its end it FLUSHES, never clears** (nb23-r4-1, following the hotfix's r2/r3
        remedies). The name is part of the key, which is sound only under this rule:
        `rename_partition` flushes and clears before it renames. `merge_partition` (real runs)
        flushes and clears before it remaps entity ids and drops SRC. At its end, in ONE hold of
        the writer lock it was given, it moves the home binding SRC → DST, FLUSHES, and runs
        `repair_fragments(dry_run=False, manifest_dir=root / "backups", id_map={src_id: dst_id
        for every collision})`, so no bit stays under the dropped id, every remapped entity's bit
        is re-homed, and an unlink made in a lock-yield gap (the progress callback between
        chunks) is not resurrected from a stale row. Any future op that renames, merges, drops or
        renumbers a partition follows the same rule.
     5. **Every store-wide fragment step runs under the writer lock** (nb23-r4-1; r2 #b2-1, r3
        #b3-1). `flush_fragments` rebinds `_partition_id` while it writes, so a flush, a cache
        clear, a repair or a rebind that runs while another op holds the lock is the bug-098
        shape. An op that yields the lock (merge's per-chunk `with _lk:`) takes it again around
        each of these steps; an op that takes the lock as an optional argument never runs them
        under `nullcontext()` when a lock exists. R1.6 (ADOPTED (d9ag)) turns this rule into a
        check. Since the d9ae fence, merge's per-chunk yield runs only OFFLINE with `lock=None`
        ([[#facts]] round 6); the rule binds every live writer, and the helix plan's merge
        redesign (d9ac) when it lands.
     6. **A bit is dead only if its entity is gone, or its concept id is in neither `entities`
        nor `concepts`** (nb23-r4-1; r2 #b2-2). A concept id can be any entity id (typed edges,
        `has-part`), so "absent from `concepts`" alone is never "dead".
     7. **Where the code lives (nb23-r4-1; the brief's merge rule).** All of the above is the
        bug-105 hotfix's code, adopted as EXISTING code once it is merged to `master` (the
        header's `Depends on:`). 23.1 does not re-implement it, does not cherry-pick it, and
        names no sha as its source: the contract is whatever the merged, audited branch holds,
        and its FIVE test files ([[#facts]] round 6, correcting round 5's four) are the
        contract's regression suite, kept green by every 23.1 commit (AC-3d). If a later hotfix
        audit changes the code, this list is corrected to match the merged code, not the other
        way round. **Round-6 correction pass (nm23-r6-1), at 0.78.1:** the live merge is fenced
        (d9ae; item 4's merge text describes the OFFLINE merge, still under this rule); the fifth
        file is `tests/test_fragment_repair_audit_r4.py`; bug-111 added the links-half liveness
        gate (item 6 applies to `entity_links` rows too: a dangling row contributes no bit and is
        counted, never removed by the repair) and `_clear_purged_bits`' direct rebind (R1.6
        item 3 names it). The four contract points (per-binding cache, flush-not-clear, lock rule,
        alive predicate) are unchanged.
   - **The live store's existing cross-partition bits** are repaired by the hotfix's
     `rmx repair-index --fragments` (`Store.repair_fragments`), announced and backed up first
     (d9a). It is NOT "a rebuild from `entity_links`" (nm23-r3-2, correcting this spec's round-2
     text and d9a's wording): it is the UNION of the `entity_links` bits and every existing
     fragment bit, each moved to its entity's partition, and it drops only bits whose entity or
     concept is gone (item 6), into a manifest written first. Its `entity_links` half takes only
     ALIVE rows (bug-111): a dangling row is counted (`links_dead_entity`, `links_dead_concept`)
     and left for plan-22's `dangling-link` class (d9an). That is derived-index cleanup with a manifest
     under ADR-0004 `#rule-no-delete` (d9k). No later task may "simplify" it into the lossy
     rebuild; a pure `entity_links` rebuild would have lost 516 bits on the census copy. 23.1 ships
     no repair of its own.
2. **Batches carry partition NAMES, never ids** (r10 #s-1's id-1 fallback). `bind` resolves the
   name and raises on an unknown one; there is no fallback to partition 1. A batch never spans two
   partitions: the front-end cuts a batch at every partition change.
3. **One transaction per hold.** Inside the bound handle the core runs
   `with handle.batch_transaction():` → `apply(handle, batch)` → the dirty fragments are flushed
   INSIDE the transaction (DuckDB `bitmap_fragments`) → the front-end's offset row is written (R3,
   R4) → `COMMIT`.
   - `Store.batch_transaction()` is a NEW primitive (nm23-4), not a change to
     `Store.transaction`. Its steps, in order:
     1. **Pre-flush (ns23-r3-1).** If `has_dirty_fragments()`, flush EVERY binding's dirty set
        in its own commit (the ordinary `flush_fragments`), under the same hold, BEFORE `BEGIN`.
        Those bits came from earlier committed writes (a `link()` outside the harness leaves its
        fragment for `_runner`'s periodic flush). A pre-flush failure raises before `BEGIN`: the
        batch is not applied, `fragment_flush_failures` is incremented, the entries stay dirty,
        and the run takes the `on_error` path (R2). After it, `has_dirty_fragments()` is False;
        the core asserts that at `BEGIN`.
     2. `BEGIN`; yield to `apply`.
     3. Flush every dirty entry, each under its own `partition_id` (R1.1). Because the dirty set
        was empty at `BEGIN`, every entry flushed here is the batch's own.
     4. The caller's offset write; `COMMIT`.
     5. **Events after `COMMIT` (ns23-r3-2).** While `batch_transaction` is open, `_log_event` and
        `_log_events` append to an in-memory buffer instead of `facts.log`. After `COMMIT` the
        buffer is appended in ONE write (`_log_events`). On rollback it is discarded. So no
        `facts.log` event exists for a row that a rollback removed, and a retry emits each
        event once.

     It RAISES `NestedTransaction` if `_in_transaction` is already true, so it can never silently
     fall into `Store.transaction`'s nested no-op and move the flush back after `COMMIT`.
     `Store.transaction` keeps its post-`COMMIT` flush outside the harness (R7). Relational rows,
     bitmap fragments and the offset are atomic (d2a + its amendment). If anything raises after
     `BEGIN`, the transaction rolls back, the event buffer is discarded, AND the fragment cache
     is dropped so it reloads from the database (a rolled-back batch must not leave bits in the
     cache that the catalog does not hold).
     - **How the drop is done (ns23-r4-1): `_clear_fragment_caches()`, EVERY binding, every
       entry.** Step 3's in-transaction flush has already cleared the dirty marks, so "the
       entries the batch dirtied" can no longer be found by their marks; the batch's bits sit in
       the cache as CLEAN entries that a later link to the same `(partition, linkage)` would
       flush. Clearing the whole cache is exact because step 1 left nothing dirty at `BEGIN` and
       nothing outside the batch can have dirtied an entry since (the hold is the batch's): every
       cached entry is either an unchanged copy of a committed row (it reloads identical) or
       carries the batch's rolled-back bits (it must go). No earlier committed bit is lost, and
       no other binding's entry is un-dirtied by a flush that the rollback then un-writes
       (ns23-r3-1). An implementation that looks for dirty marks here is wrong by construction.
     - ~~The harness refuses the SQLite backend with an error naming it.~~ Deleted 2026-11-27:
       the SQLite backend went with S1 ([[#amended-23-1ba]]).
4. **`prepare(batch)`** (optional) runs OFF the lock before each hold: re-stats, file reads, record
   building (16.6 R4's pre-step; 23.3's semantic records). It must not touch the writer
   connection.
5. **Every run returns** `RunResult{applied, batches, holds, max_hold_s, hold_s, finalize_ran,
   alarms, stopped, failed, dead_lettered, overflow, malformed, pending,
   fragment_flush_failures}`, where `stopped ∈ {"", "budget", "shutdown", "store-invalid",
   "error"}`.
   - `hold_s: list[float]` is the duration of every hold IN ORDER, one entry per batch, plus one
     final entry for `finalize` when `finalize_ran` is true (ns17-2: 17.1 reports hold seconds per
     dataset and 17.3 reads them; with `batch=1` in `bounded_steps`, `hold_s[i]` is step `i`'s
     hold). The core measures it around the `bind` hold, in production code, not through 23.2's
     test-only recorder. `holds == len(hold_s)` and `max_hold_s == max(hold_s, default=0)`.
6. **ADOPTED (d9ag): a held-writer-lock check in the Store's writers** (the user's
   writer-handle idea, 2026-10-14; [[bsd-plan23-17-spec-rereview-r4-878647c#writer-handle]];
   adopted as written by d9ag, with round 6's reopen wiring in item 2 and the purge rebind in
   item 3).
   `bind` (R1.1) already is the writer handle for harness consumers: it takes the lock, binds
   inside the hold, exits both in one `with`, and holds no binding across a release, so nothing
   needs re-binding "after a yield". What it does NOT give is a check that fires when a store-wide
   fragment step or a rebind runs WITHOUT the lock, the hotfix's r2 #b2-1 / r3 #b3-1 shape, in
   harness and non-harness writers alike (every writing `_op_*`, `_partition_keeping_yield`,
   purge's `_clear_purged_bits`, `Store.transaction` callers). Merge is not on this list: since
   the d9ae fence its chunked yield runs only offline with `lock=None` (a Store with no
   `writer_lock`), and the live merge belongs to the helix plan (d9ac), which inherits this
   check (nm23-r6-1). The requirement:
   1. **`_FairLock` gains an owner.** `_owner: int | None` is the ident of the thread that holds
      the lock. It is set by the fast path in `acquire` (`threading.get_ident()`), and by
      `_pass_or_release_locked` under `_mu` to the chosen waiter's ident before `ev.set()`
      (`_waiters` holds `(ev, ident)` pairs; 23.5 R4, [[task-23.5-read-path-and-holder-bounds#r4]]);
      the woken waiter does not write it. It is cleared in `_pass_or_release_locked` on a plain
      release (no waiter), and read by a new `held_by_current_thread() -> bool`. The timeout-race branch (handed the lock, then passes
      it on) never leaves `_owner` set to itself. **23.1 itself edits 23.2's `HoldRecorder`
      (nm23-r7-2):** 23.2's approved surface (d9at) is closed and lacks the method, so 23.1 adds
      one explicit pass-through, `HoldRecorder.held_by_current_thread()` returning the wrapped
      lock's answer, in `tests/lockhold.py` ([[#files]]). It is an explicit method, not a
      `__getattr__` catch-all, so the recorder's surface stays a list a reader can check, and an
      attribute the wrapped lock lacks still raises.
   2. **The Store knows the lock, on EVERY writer Store, resolved at check time (ns23-r6-2).**
      - `Store.writer_lock: Callable[[], Lock] | None` (default `None`) is a zero-argument
        callable that returns the lock to check, not a lock captured at open time. The Daemon
        installs `lambda: self._store_lock`, so a recorder that 23.2's `recorded_daemon`
        installs as `_store_lock` after the Store opened is the lock checked.
      - **ONE installer, the one HEAD already has (rewritten in round 11 against `9901589`,
        s1).** `daemon.py::Daemon._install_writer_store(st, slot: str | None) -> None` stays
        init-then-install: the caller constructs the Store, sets `db_path` and runs `init()`
        (and `_connect()` where it does today); the installer then sets `self.store = st`,
        `self._active_slot = slot` when `slot` is not `None`, calls `_refresh_read_only_link()`,
        and, NEW in 23.1, sets `st.writer_lock = lambda: self._store_lock`. `slot` widens to
        `str | None` because the boot open and the legacy fallback open `catalog.duckdb` and
        bind no slot; with `None` the installer leaves `_active_slot` as it is (today's
        behaviour at those two sites).
      - **`slot=None` also SKIPS `_refresh_read_only_link()` (round 12, m2; decided).** The
        installer refreshes the read link only when it installs a slot. Why: at both `None`
        sites the writer sits on the legacy `catalog.duckdb`, so `_reader_slot()` cannot derive
        "the slot the writer is NOT on" from the writer and falls to the `active` marker (at
        the boot open, before `_bootstrap_rotation_if_needed` and the marker reconcile have
        run). A refresh there would aim `read_only.duckdb`, which out-of-process CLI
        readers follow with no daemon in between, by a marker the writer is not on. On a store
        that has a snapshot file this is moot, because `_refresh_read_only_link` prefers
        `catalog.read.duckdb` whenever it exists; the risk of pointing readers at a slot file
        that does not exist yet applies ONLY to a store that has never been snapshotted (round
        13, m3: the round-12 wording overstated it; the decision stands). Today neither site
        refreshes, and `serve_forever` ends its init in one refresh derived from the writer it
        really opened ([[#facts]] round 12); that refresh covers both `None` sites. So `None`
        keeps today's link behaviour as well as today's `_active_slot` AT THE TWO `None` SITES,
        and [[#ac-20]]'s boot case checks it. **The other direct sites (round 13, m3).** The
        init slot rebind and `daemon.py::Daemon._bootstrap_rotation_if_needed`'s reopen on slot
        `A` (`daemon.py:~3077` at `a9147d5`) pass a slot, so each GAINS a refresh it does not
        have today. That refresh is derived from the writer just installed and is harmless (the
        end-of-init refresh runs after it and re-derives the same link); it is stated here so it
        is not mistaken for a behaviour change, and [[#ac-20]]'s spy names the fixture that
        decides which of the two records the call. There is no second installer and no
        `(st) -> Store` construct-then-install form: round 6's body text describing one is
        withdrawn.
      - **Its callers.** `_reopen_writer` already calls it (and so do its callers,
        `_repair_missing_slot_locked` and `_reopen_writer_after_merge` from
        `_op_replica_merge`). The FOUR direct sites ([[#facts]] round 11) replace their
        `self.store = Store(…)` with a local `st = Store(…)`, keep their `db_path` / `init()`
        steps on `st` in the same order, and end with `self._install_writer_store(st, <slot>)`:
        `serve_forever`'s boot open (`slot=None`), its init slot rebind (the active slot), the
        rebind's legacy fallback (`slot=None`), and `_bootstrap_rotation_if_needed`'s legacy
        bootstrap (`"A"`; the installer's `_active_slot` write replaces the site's own
        `self._active_slot = "A"`). A site whose `init()` raises installs nothing, which is
        today's failure behaviour at the init rebind (it falls to the legacy fallback). Any
        future writer-Store site uses the installer too.
      - **`_reopen_writer`'s guard becomes a real check.** Its
        `assert self._store_lock.locked()` is replaced by
        `if not self._store_lock.held_by_current_thread(): raise WriterLockNotHeld("reopen_writer")`
        (R1.6 item 1's method; a raise, not an `assert`, so it survives `python -O`, and it
        proves the CALLING thread holds the lock, not merely that some thread does).
      - An AST test over `daemon.py` asserts that no assignment to an attribute named `store`
        exists outside `_install_writer_store`, WHATEVER its value (nm23-r7-1): any
        `ast.Assign` or `ast.AugAssign` target, any `ast.AnnAssign` target with a value, any
        tuple-unpacking element, and any `setattr(<x>, "store", …)` call. Round 6's rule
        matched only `x.store = Store(…)`, so `st = Store(…); …; self.store = st` passed it.
        Exactly one exemption, by location AND shape: the declaration
        `self.store: Store | None = None` in `Daemon.__init__` ([[#facts]] round 7; an
        `AnnAssign` whose value is the constant `None`). `cli.py`'s in-process `d.store = …`
        sites are outside the rule (no `writer_lock`; [[#facts]] round 7) (AC-20).
      - A Store with no `writer_lock` (in-process CLI, offline merge, `serial_bind`, a test
        `Store`) skips the check: it has no lock to hold.
   3. **The check.** `Store._require_writer_lock(site: str)` raises `WriterLockNotHeld(site)`
      (a real exception, not an `assert` statement, which `python -O` strips) when
      `writer_lock` is set and `not writer_lock().held_by_current_thread()`. It is called at the
      top of `flush_fragments`, `repair_fragments` (when `dry_run=False`), `transaction`,
      `batch_transaction`, `with_partition` (entry and exit), `_clear_fragment_caches`, and at
      every direct rebind of `_partition_id` / `_partition_name` outside `with_partition`:
      `store.py::Store._clear_purged_bits` (reached by `purge_entity` and `_bulk_purge_ids`;
      bug-111 r2 moved purge off `with_partition`, nm23-r6-1), `_partition_keeping_yield`'s
      restore (which runs right after its `acquire`), and the offline merge end block's
      SRC → DST move (in `store.py::Store.merge_partition`; a no-op check there today, since an
      offline Store has no `writer_lock`, but it binds the helix plan's live merge).
      - **Purge checks FIRST, before any write (ns23-r7-1).** `purge_entity`, `_bulk_purge_ids`
        and `purge_path` call `_require_writer_lock("purge")` as their first statement, before
        any Lance delete or SQL statement. The rebind check in `_clear_purged_bits` stays. A
        check only at the rebind fires AFTER the Lance delete ([[#facts]] round 7): the entity
        keeps its row and its non-NULL `vectors_updated_at`, so `pending_embeddings` never
        re-queues it and its vector is gone.
   4. **First run = census; every site it finds is MOVED UNDER THE LOCK (nb23-r7-1).** Before
      the check is switched on, one full-suite run with the check in WARN mode (log the site and
      the stack, do not raise) lists every call site that reaches these methods unlocked. Every
      site is moved under the lock. There is no "named safe" route: a site left unlocked still
      raises once the check is on, and at the two sites round 6 offered as "safe" that raise
      lands inside an `except` that hides it. Only then does the check raise. Round 6's text
      ("each is either moved under the lock or named in the implementation summary with why it
      is safe (for example `Store.close()` at daemon shutdown …, or `serve_forever`'s init slot
      rebind flush at `:1729` …)") is withdrawn. The two known sites, specified:
      - **Shutdown close.** `_do_close` (the nested function in `serve_forever`'s shutdown
        `finally`, run on thread `rmxd-close`; `daemon.py:2052` at `23ad703`) runs
        `self._store_lock.acquire(timeout=<close_budget minus 0.5 s, floor 0>)` around
        `self._st().close()` and releases in a `finally`. On a timeout it does NOT call
        `close()` (the process exit releases the file locks, as the existing close-timeout
        path already relies on) and logs one line, `store close: writer lock not acquired in
        <s>s; <n> dirty fragment(s) NOT flushed`, with `n = dirty_fragment_count()`; it never
        skips silently.
      - **Init slot rebind.** The `CHECKPOINT` + `flush_fragments()` + `close()` sequence in
        `serve_forever`'s init slot rebind (`daemon.py:1757-1766` at `23ad703`) and the reopen through `_install_writer_store` run inside
        `with self._store_lock:`, as `_bootstrap_rotation_if_needed`'s legacy bootstrap and
        `_repair_missing_slot_locked` already do. `close()` moves to its own `finally` inside
        that hold (the bug-110 r1 #m-3 shape), so a failed flush no longer skips the close.
      - **Round 11 (m6): plan-26's bridge transaction joins the census.** 26.2
        ([[task-26.2-bridge-move-safety#impl-notes-r6]] n1) wraps the bridge's id-row
        `add_memory` and legacy-row refresh in ONE `store.transaction()`. When the bridge runs
        in the daemon (`ingest_gmd` through an `_op_*`), that `transaction()` is a checked site:
        if the census lists it outside a `_store_lock` hold, it is moved under the lock like any
        other site (the merge order puts 26.2 before 23.1, so the census sees it). An
        in-process bridge Store with no `writer_lock` skips the check (item 2).
      - **`Store.close()` stops swallowing the check (nb23-r7-1).** Its flush step catches
        `WriterLockNotHeld` separately: it runs the read-view and connection closes (the file
        lock must still be released), then RE-RAISES the `WriterLockNotHeld`, which
        `_do_close`'s `close_err` path logs as "store close failed". Any OTHER exception from
        that flush is no longer `pass`: it is appended to a new `Store.close_errors: list[str]`
        and the read-view and connection closes still run; `_do_close` logs each entry. The
        connection-close steps keep their own isolation (their comment's reason, a
        FatalException-invalidated catalog, is unchanged).
   5. **Scope: the THREAD lock only (ns23-r6-2, bug-110).** The check proves which thread holds
      `_store_lock`. It is blind to DuckDB's `fcntl` lock on the slot file, which belongs to the
      (process, file) pair and is dropped by ANY in-process `close()` of a descriptor for that
      file (bug-110). That lock is covered by a separate rule, not by this check: the daemon
      process never opens a descriptor of the writer slot or its `.wal` in-process
      (`daemon.py::_copy_out_of_process`). A clean WARN-mode census is therefore never
      cited as evidence against bug-110's class.
   6. **Not in scope:** migrating every `_op_*` writer onto a `d.writer(partition)` handle.
      The check makes an unlocked write fail loudly wherever it happens; moving the ops onto
      one handle is separate scope for its own plan if the user wants it. {#r1-6-proposed}

### R2 Stop paths, error policy, and the hold alarm (23 #s-1) {#r2}

Every front-end takes the same keyword set, all named:
- `batch` (default **1** event per hold; a consumer raises it explicitly);
- `budget_s` (whole-run budget, checked before each hold; the remainder stays pending);
- `cancel()` (checked before each hold; the daemon passes `d._shutdown_event.is_set`);
- `on_error(exc, batch) -> "dead-letter" | "stop" | "fatal"`. `fatal` is the daemon's classifier
  for `Daemon._is_fatal_invalidation`: mark repair, arm the deferred exit, stop; the failed batch's
  transaction is rolled back and its offset NOT advanced. `dead-letter` appends the batch's raw
  lines and the error to `<queue>.deadletter.jsonl`, counts it (`dead_lettered`, persisted in R6),
  and advances the offset in its own transaction: no batch is silently skipped and none blocks the
  queue forever. The dead-letter file is kept forever (no rotation, no unlink) and is re-drivable
  (R6.7, nm23-1). `stop` leaves the batch pending. Default: `stop`;
- `hold_alarm_s`: a hold longer than this logs a warning with the batch size and the R3 counts of
  23.2's recorder when installed. It is an ALARM, never a stop and never a guarantee (23 #s-5);
  consumers assert write counts through 23.2;
- `finalize(handle, summary)` (optional): run ONCE after the last batch, under its own hold through
  `bind`, inside its own transaction (23 #b-3: 22.2's one Lance delete per kind, not per batch). For
  R3/R4, every batch transaction sets `finalize_pending=true` on its offset row and finalize's
  transaction clears it; a run that starts with the flag set runs finalize FIRST. For R5 (no
  durability), finalize runs in a `finally` after any stop.
- **Requeue is resume-from-offset.** The remainder of a stopped run stays in its segment past the
  committed offset; nothing is re-appended (a re-append doubles the remainder on a crash between the
  append and the unlink).

### R3 `BoundedQueue` + `drain(queue, …)`: the durable, coalescing, consuming front-end {#r3}

1. `BoundedQueue(path, *, key_fn, merge_fn, max_lines)`: `key_fn` and `merge_fn` are REQUIRED
   (23 #s-2). `merge_fn(acc, ev) -> acc` states the merge: UNION (learn), SUM (counts), MAX (times).
   There is no last-wins default. The key always includes the event's partition name.
2. **Append** is one `O_APPEND` JSON line with no lock and no socket (today's `enqueue`).
3. **Segments.** A drain rotates the live file to a NEW segment `<name>.<seq>.seg` (never
   overwritten) and keeps it until its LAST offset commits; only then is it unlinked. At daemon boot
   every segment, and any legacy `*.draining` file left by pre-23.1 code, is adopted and resumed
   from its committed offset (bug-099, d2d).
   - **Unlink only a fully consumed segment, measured at unlink time (round 12, m7).** An
     appender opens the queue path and then writes; a rotate (rename) between the two lands
     the line in the just-rotated segment, possibly after the drain read it. So "its last offset
     commits" is not measured at read time: the drain unlinks a segment only when its committed
     `offset_bytes` equals `os.stat(segment).st_size` taken immediately before the unlink, after
     the commit. If the size is larger, the segment is kept and its tail (from the committed
     offset) is read at the next tick like any other segment past its offset; the unlink is
     retried then. A segment is never unlinked in the tick that rotated it: the open-then-write
     gap of an appender that opened the path before the rename is one `write` call, and a tick
     (`RMX_DAEMON_FLUSH_S`) later that gap has closed; the residual, stated, is an appender
     process stopped (SIGSTOP, swap) between its `open` and its `write` for longer than a tick.
     This binds every `BoundedQueue` (learn tolerated a lost line; a lost
     `hook_writes` line is a digest and a filing that never land). [[#ac-21]] step 7.
4. **Offsets (d2a).** A catalog table `queue_offsets(queue, segment, offset_bytes,
   finalize_pending, events_pending, PRIMARY KEY(queue, segment))` (`events_pending`: R3.7,
   ns23-r4-2); each batch writes its row inside R1's
   transaction. The committed offset is the byte position after the last raw line the committed
   batches fully cover.
5. **Coalesce scope.**
   - `scope="window"` (default): a batch coalesces only the raw lines in its own window; the offset
     after the window commits with it. Effects are exactly-once: required for any non-idempotent
     merge (SUM, MAX-with-count).
   - `scope="segment"`: the whole segment is coalesced first (today's learn shape: N greps → M
     patterns), entries are applied per hold, and each hold commits the covered prefix. A crash can
     re-apply an entry whose lines lie past the prefix, so the harness REFUSES `scope="segment"`
     unless the queue is declared `idempotent=True`.
   - `idempotent=True` is a CLAIM, and a claim is checked, not trusted (nb23-2). A queue may
     declare it only if its task carries a crash-replay AC of the AC-16 shape (a child exits after
     hold 1 of 3; after the restart every effect is counted and equals its distinct-key count),
     with the non-idempotent write as a pre-registered mutation that FAILS it. The plan's consumer
     table names that AC beside the declaration. Learn declares it after R9.5 makes its evidence
     write insert-if-absent; AC-16 is its check.
6. **Overflow** past `max_lines` drops the OLDEST lines (newest win, today's rule), counts them in
   the run result and in the persisted counter of R6. Never silent.
7. **Exactly-once boundary, stated** (#t8-amendments d2a): it covers what commits in the one DuckDB
   transaction: relational rows, `bitmap_fragments` rows, the offset. Lance writes are not in it;
   a consumer that writes Lance does it in `finalize`, which is re-run while `finalize_pending` is
   set and must be idempotent.
   - **`facts.log` is post-commit (ns23-r3-2).** A batch's events are written only after its
     `COMMIT` (R1.3 step 5), never for a rolled-back batch, so `rebuild_index_from_log` cannot
     resurrect a rolled-back link or duplicate a rolled-back evidence row. (Round 3 also named
     "the A/B slot delta-replay" here; nothing reads the slot offsets at HEAD, nm23-r4-2, so
     `rebuild_index_from_log` and 17.4's restore are the log's only replay readers.) The
     residual, stated: a SIGKILL in the one `write` between `COMMIT` and the append loses that
     batch's events (at most once; never a phantom). The catalog is the authority (the
     `_log_event` docstring), and a compaction (`dump_catalog_to_log`) re-derives the log from
     the catalog.
   - **The residual is detected and closed at the next boot, not "at the next compaction"
     (ns23-r4-2).** Compaction is size-gated with a floor ([[#facts]] round 5), so on a big
     store the next one can be weeks away, while the lost events are learn rows, which exist
     only in the catalog and the log, and 17.4's daily copy would back up a log without them.
     So:
     1. Inside every batch transaction, before `COMMIT`, the core sets `events_pending = true`
        on the batch's `queue_offsets` row (for `bounded_steps`, which has no offset row, on a
        one-row-per-run `bounded_runs(run_key, events_pending)` marker table). It commits with
        the batch.
     2. After the post-commit append (R1.3 step 5) returns, the core clears the flag in a
        one-statement follow-up write under the same hold. A batch with no buffered events
        never sets it.
     3. At daemon boot (before the first tick), if any `queue_offsets` or `bounded_runs` row has
        `events_pending = true`, the daemon compacts and clears in ONE hold (nm23-r6-2).
        `_compact_factslog_if_needed` takes `_store_lock` itself and `_FairLock` is not
        re-entrant ([[#facts]] round 6), so the boot check does NOT call it inside a hold.
        Instead its locked body is factored out: `Daemon._compact_factslog_locked() -> dict`
        runs `dump_catalog_to_log()` and the A/B slot-offset reset, and REQUIRES the caller to
        hold `_store_lock` (it raises if `not self._store_lock.held_by_current_thread()`,
        R1.6 item 1). `_compact_factslog_if_needed` keeps its size gate, its floor bookkeeping
        and its log lines, and calls the helper inside its own `with self._store_lock:`, so its
        behaviour is unchanged. The boot check is: `with self._store_lock:` read the flagged
        rows, call `_compact_factslog_locked()`, clear exactly those rows' flags; then log one
        `rmxd.log` line naming them. No batch can set a flag between the read and the clear,
        because both are in the one hold. A failed compaction raises before the clear, so it
        leaves the flags set, logs the error, and is retried at the next boot; it is reported by
        `queue_status` as `events_pending: [<queue/run>]`.
     4. The flag is set and cleared in the catalog, so a crash between `COMMIT` and the clear is
        exactly the case it records; a crash after the clear has no residual to close.

### R4 `TailLog` + `tail(log, …)`: the non-consuming reader (d4a) {#r4}

1. `TailLog(path, *, key_fn, merge_fn)` reads by `(file, offset_bytes)` from the committed offset
   to the LAST COMPLETE NEWLINE; a torn tail from a lock-free appender is left for the next run.
2. It NEVER rotates, unlinks, truncates or rewrites the file (the file is shared with plan-21's
   measurement and is the retained replay source, #t8-amendments d2a). Its offset is a
   `queue_offsets` row (segment = the file name) committed in the batch transaction (R1.3).
3. There is no overflow: a backlog is read in `batch`-line windows until the budget ends.
4. Any future rotation of a tailed log must be segment-aware `(segment, offset)` and must retain
   every segment past the lowest committed offset; plan-23 rotates none.
5. Rows are returned raw. Filtering (for example d8d's pytest-temp-dir predicate) is the
   consumer's `prepare`/`apply`.

### R5 `bounded_steps(items, …)`: in-memory steps with no durability claim {#r5}

For loops over an in-memory list that are not queues (23 #s-3): 17.1's datasets, 22.2's apply plan,
23.3's file chunks. Each step goes through R1 (`bind` per step with the step's partition name, one
transaction, the recorder hook) and R2 (budget, cancel, error policy, alarm, finalize in a
`finally`). Crash recovery is the consumer's (22.2's manifest, 23.3's mtime gate); the docstring
says so.

### R6 The tick registry: one registry, one shared budget (d4a, 23 #s-3) {#r6}

1. `Daemon.tick_registry.register(name, runner, *, kind, enabled=None)`, `kind ∈ {"drain",
   "tail", "bounded_steps"}`, in a fixed registration order. `_runner` calls `tick_registry.run()` where it
   calls `_drain_learn_queue()` today; the periodic fragment flush stays after it, every tick, as
   today's `daemon.py::_periodic_flush(store, lock, log)` (signature unchanged, so the
   hotfix's M1 pin passes unchanged; AC-3d (x)), guarded by `has_dirty_fragments()` (every binding), never by the binding-local
   `_dirty_fragments` (nb23-r3-1, R1.1 item 3).
   - **Per-registrant `enabled()` (round 11, m4).** `enabled: Callable[[], bool] | None` is
     evaluated by `run()` at EVERY tick, before the registrant's turn. False → the registrant is
     skipped without draining or rotating anything, its pending count is read and reported, and
     the skip consumes no budget. Learn registers `enabled=lambda: learn_switch.learning_enabled(d.root)`,
     the per-tick resolution `_drain_learn_queue` does today, so a learn-off store (this one,
     [[#facts]] round 11) keeps its queue intact and keeps logging its depth.
   - **A registrant that wrote requests a snapshot (round 12, m4).** After a registrant's turn
     in which at least one batch COMMITTED with `applied > 0`, `run()` calls
     `d._request_snapshot()` once (it is debounced; one call per turn, not per batch), exactly
     as `_op_memory_add` and today's `_drain_learn_queue` do ([[#facts]] round 12). A turn that
     committed nothing (empty queue, skipped by `enabled()`, stopped before the first commit)
     requests none. One place, `tick_registry.run()`, so no registrant can forget it; learn and
     `hook_writes` both get it. [[#ac-21]] step 3 reads the digest through the replica path.
2. ONE budget for all registrants together: `LEARN_DRAIN_BUDGET_S` (default 5 s) keeps its name so
   existing tests that patch it still work; each registrant gets what the ones before it left.
3. Start rotates round-robin: a tick starts at the registrant after the one that exhausted the
   previous tick's budget, so no registrant starves.
4. Registrants at the end of 23.1: `learn` (drain) and `hook_writes` (drain, R11; no `enabled`
   predicate: a hook write is never switched off). Later: 19.2's fold (tail), 16.6's marks
   (drain). 17.1, 22.2 and 23.3 use `bounded_steps` from their own ops, not the tick.
5. **Persisted counters + a daemon op (23 #s-6).** A catalog table
   `queue_counters(queue, overflow_total, malformed_total, dead_lettered_total, failed_total)` is
   updated in the batch transaction. Daemon op `queue_status` returns, per registrant: pending lines
   (live file + every segment past its committed offset), the four totals, `last_run_at`,
   `last_stopped`, and the store's `fragment_flush_failures` total. `_store_health` keeps
   `learn_queue_pending` and adds `learn_queue_overflow_total`.
6. `rmx learn status` calls `queue_status` through the daemon UNCONDITIONALLY (learning on or off)
   and prints `queued: N`, `overflow (dropped, total): N`, `dead-lettered: N`. With the daemon
   unreachable it prints `queue counters unknown (daemon unreachable)`, never `0`.
7. **Re-drive (nm23-1, #t9-fixes).** Daemon op `queue_redrive(queue)`, CLI `rmx learn redrive`.
   **No verb and no MCP tool (round 11, m5):** `rmx learn redrive` joins `rmx learn status` in 3.7's
   `verbs.py::INTERNAL_CLI` (CLI-only by the user's decision of 2026-10-06, deferral registry row
   47, quoted by 3.7's `_INTERNAL_DECISION`), so the verb-parity test accepts it as internal;
   `queue_status` likewise stays a daemon op with no verb (a hub-level `queues` verb already
   exists and is a different surface). This edit lands after 3.7 merges. Under the queue's own append
   path it re-appends every line of `<queue>.deadletter.jsonl` to the live queue file, then renames
   the dead-letter file to `<queue>.deadletter.<ts>.redriven.jsonl`, which is kept forever (the
   history of what failed). It returns the line count. A re-driven line that fails again is
   dead-lettered again and counted again. `queue_status` reports the dead-letter file's current
   line count beside `dead_lettered_total`.

### R7 Fragment flush failures are surfaced and retried (#t8-amendments d2a) {#r7}

Inside the harness a fragment flush failure rolls the batch back (R1.3) and is retried with it.
Outside the harness, `Store.transaction`'s post-`COMMIT` flush failure stops being a bare `print`:
it increments `Store.fragment_flush_failures`, keeps the fragments dirty for the periodic flush to
retry, logs to `rmxd.log`, and is reported by `queue_status` and `_store_health`.

### R8 `replica_merge` carries the queue tables: UN-RETIRED narrowly (round 11, s2) {#r8}

**Round 11 (s2): the retirement's premise is gone.** bug-113 is fixed (0.79.0, `74f8f98`):
`replica_merge.py::merge_slots` runs live through `daemon.py::_op_replica_merge`, which reopens
the writer on the merged slot, and it copies an explicit 10-table list; a table outside it comes
out EMPTY (bug-124, open) ([[#facts]] round 11). After 23.1 ships, ONE such merge would reset every
`queue_offsets` row to nothing (segments re-apply from byte 0: learn is idempotent, a SUM or a
`hook_writes` queue is not safe to rely on that), drop `events_pending` (the at-most-once residual
is never closed), and zero the `queue_counters` that `queue_status` reports. "Never loses" decides
it:
1. `merge_slots` CARRIES `queue_offsets`, `queue_counters` and `bounded_runs` FROM THE ACTIVE
   (WRITER) SLOT into the merged target, row for row. No per-row merge rule: the frozen inactive
   slots predate these tables, so the writer slot is their only source; if the inactive slot has
   them (a slot written by 23.1 code), the writer slot's rows still win, because only the writer
   slot's offsets describe segments that exist on disk.
   - **The merge is told which slot is the writer (round 12, s-n2).** `merge_slots` gains a
     REQUIRED keyword `writer_side: Literal["A", "B"]`; `_op_replica_merge` passes its
     `prev_writer` ([[#facts]] round 12). The three tables are copied `INSERT INTO <t> BY NAME
     SELECT * FROM <writer alias>.<t>` from that side only (the alias `a` or `b` that
     `_merge_into` attaches), and are NOT in the 10-table tuple `_probe` counts on both sides
     (a pre-23.1 inactive slot lacks them, and `_probe` would fail on it). An invalid
     `writer_side` raises `ValueError` before any connection opens. No default: a caller that
     does not know the writer cannot carry offsets correctly, so it must say.
2. **The DDL goes IN `duckdb_catalog.init_catalog` (round 12, s-n2; round 11's "not in
   `init_catalog`" premise was false and is struck).** `init_catalog` is both the Store's schema
   and the merge target's ([[#facts]] round 12), so declaring `queue_offsets`, `queue_counters`
   and `bounded_runs` there (`CREATE TABLE IF NOT EXISTS`, the file's existing form) is what
   makes them exist in every new slot, in every existing slot at its next `Store.init()` (the
   `IF NOT EXISTS` re-run), and in the merged target before the carry's `INSERT` runs. They are
   created nowhere else: not lazily in `bounded.py`, not by the merge. ~~The SQLite backend gets
   no DDL for them (the harness refuses SQLite, R1.3).~~ Deleted 2026-11-27 ([[#amended-23-1ba]]).
3. AC: [[#ac-13]] (through `_op_replica_merge` on `Store.init()` slots).
4. **bug-124's general fix supersedes this** when it lands (refuse a merge with an unlisted table,
   or copy every Store table); R8's explicit carry is then deleted in favour of it, and AC-13
   stays as its regression test.
5. **Order against bug-178:** bug-178 edits `replica_merge.py` in `_fill_remap` /
   `_merge_linkage_types` / `_merge_into`'s remap fill, not the `tables` tuple; it merges FIRST
   ([[#merge-order]]), and 23.1's R8 edit is written on top of it. No textual overlap is expected.

`replica_merge.py` joins [[#files]]. The round-6 text below is history.

**RETIRED (d9ao, round 6; ns23-r6-3 option (b)); superseded by round 11 above.** Nothing in 23.1 implements or tests this
requirement, and `replica_merge.py` / `duckdb_catalog.py` are not in 23.1's file list. Reason:
writer rotation is dropped (`Daemon._refresh_replica_now`, `daemon.py:2814` at `3d3c798`, is a no-op and the
refresh thread is not started), so no live path produces two diverged slots; and the frozen
inactive slots predate the queue tables (`queue_offsets`, `queue_counters`, `bounded_runs`), so
no slot pair can hold diverged rows of them. `replica_merge` itself is broken on every real store
(bug-113, open: an `init_catalog` target that lacks `entities.vectors_partition`, an explicit
table list), and an AC built on `init_catalog` slots would have passed while the production
command fails.
- **The frozen slots are a separate item (d9ao).** `rmx replica audit` (2026-10-15) found rows
  present only in the inactive slot on atldb, refmatrix and viascope (by id); a by-name census
  decides recover (after bug-113's fix) or discard. That item is not 23.1's.
- **bug-113 is not a 23.1 dependency.** If a later plan revives slot merging, it adds the queue
  tables to both `init_catalog` and `merge_slots`' table list and writes its own AC through
  `_op_replica_merge` on `Store.init()` slots.
- Original text, kept as history: "`replica_merge` merges `queue_offsets` by taking, per
  `(queue, segment)`, the larger `offset_bytes` (and `finalize_pending` and `events_pending`
  from that row), and `queue_counters` by elementwise max. Folded tables carry their own
  monotone rule (19.2 R6 `memory_usage`, 16.6 R1c sidecar); 23.1 does not edit them."

### R9 Re-base `learn_queue` on R3, and correct its docstrings {#r9}

1. Learn becomes `BoundedQueue(…, key_fn=pattern+partition, merge_fn=UNION by (file, line),
   max_lines=MAX_QUEUE_LINES, idempotent=True)` (true only through R9.5, checked by AC-16) drained with `scope="segment"`, `batch=1` (one
   coalesced pattern per hold, the contract `test_the_drain_yields_the_writer_lock_between_entries`
   pins), `budget_s=LEARN_DRAIN_BUDGET_S`, the daemon's fatal classifier, registered as `learn` in
   R6. Its partition is the store's project partition, bound explicitly through `bind`, not
   "whatever is bound at rest".
2. Behaviour that changes, each with its own RED test: the bug-099 loss (R3.3); the remainder is
   left in its segment instead of re-appended (R2); a non-fatal failure is dead-lettered instead of
   dropped after a log line (R2).
3. Every other existing test in `tests/test_learn_queue.py`, `tests/test_learn_broker_bounded.py`
   and `tests/test_learn_toggle_sites.py` passes unchanged. A test whose assertion encodes the old
   behaviour is listed in the implementation summary with its old and new assertion (known:
   `test_the_drain_stops_at_its_budget_and_requeues_the_rest` asserts the log word `requeued`; its
   `pending_lines == 10` assertion stays).
   - **The old return shape is kept by an adapter (round 11, m4).** `Daemon._drain_learn_queue()`
     stays, as a thin adapter over the `learn` registrant: with learning off (R6.1's `enabled()`
     False) it returns `{"skipped": "learning-disabled", "pending": <n>}` without draining
     (`tests/test_learn_toggle_sites.py` pins those keys); otherwise it runs the registrant and
     maps its `RunResult` onto the keys `tests/test_learn_queue.py` pins (`patterns`, `applied`,
     and any other key those tests read, listed in the implementation summary). The tick calls
     the registrant through `tick_registry`, not through the adapter; the adapter is the
     tests' and the operator surface's entry point. Without it R9.3's "passes unchanged" cannot
     hold, since R6 / R9.1 describe a registrant that returns `RunResult`.
4. The superseded "ONE lock acquisition" text is corrected in the `learn_queue.py` module
   docstring, the `_drain_learn_queue` docstring, the `_runner` comment, and the
   `tests/test_learn_queue.py` module docstring and section header (23 #m-3).
5. **Learn's evidence write is insert-if-absent (nb23-2, bug-106, #t9-fixes).** A new
   `Store.add_evidence_if_absent(linkage, concept_id, entity_id, *, file, line, span_end=None,
   detail=None) -> bool` inserts the row only when no `linkage_evidence` row has the same
   `(entity_id, linkage_id, concept_id, file, line)` (one `INSERT … SELECT … WHERE NOT EXISTS`;
   no schema change, because the table already holds duplicates and a unique index would fail to
   build). It returns whether it inserted, and emits the `facts.log` `evidence` event ONLY when it
   did (inside the harness, into R1.3's post-commit buffer, so a rolled-back insert leaves no
   event). `_learn_grep_hits` uses it for every `(file, line)`. `add_evidence` itself is unchanged
   for its other callers. This also stops today's duplication when the same pattern is learned
   twice with no crash. The duplicates already in live stores are plan-22's to audit (bug-106
   row). Plan-16's 16.1 R4 ("write only the missing evidence rows") builds on this method.
   - What a replay may still repeat, stated: `upsert_entity` is `INSERT … ON CONFLICT` and `link`
     sets a bit, so the CATALOG state is idempotent. A re-applied entry can append a second
     `entity` event to `facts.log`; replaying it re-upserts the same row, so a rebuild from the
     log is unchanged. AC-16 counts evidence rows and `evidence` events, which must not repeat.

### R10 The consumer contract, by exact name (ns17-2) {#r10-contract}

Every consumer task (16.6, 17.1, 19.2, 22.2, 23.3) names these, and only these:

| name | signature | notes |
|---|---|---|
| `bind` | `bind(partition_name: str) -> ContextManager[Handle]` | supplied by the owner: `daemon_bind(d)` (daemon), `serial_bind(store)` (non-daemon, 23.3 R3); names, never ids; raises `UnknownPartition`; never creates a partition |
| `drain` | `drain(queue: BoundedQueue, *, bind, apply, batch=1, budget_s, cancel, on_error, hold_alarm_s, finalize=None, prepare=None, scope="window") -> RunResult` | R3 |
| `tail` | `tail(log: TailLog, *, bind, apply, batch=1, budget_s, cancel, on_error, hold_alarm_s, finalize=None, prepare=None) -> RunResult` | R4 |
| `bounded_steps` | `bounded_steps(items: list, *, bind, partition_of: Callable[[Any], str], apply, batch=1, budget_s, cancel, on_error, hold_alarm_s, finalize=None, prepare=None) -> RunResult` | R5; `partition_of` gives each step's partition NAME |
| `RunResult` | R1.5, including `hold_s` and `finalize_ran` | |
| `Daemon.tick_registry` | `register(name, runner, *, kind)` | the DAEMON tick only (R6). The hub's nightly steps are a different registry, plan-17's `maintenance_steps` |
| `queue_status`, `queue_redrive` | daemon ops; CLI `rmx learn status` / `rmx learn redrive`, both in `INTERNAL_CLI`; NO verb, NO MCP tool (round 11, m5; round 2's "+ verbs" struck) | R6.5, R6.7 |
| `hook_writes` | the R11 `BoundedQueue` (`hook_writes.queue.jsonl` beside `learn_queue.py::queue_path`), key `(op, partition, name)`, explicit `newest_by_ts` `merge_fn` (subject labels unioned; round 13, s2), `scope="window"`, `idempotent=True` (checked by AC-21), tick registrant | R11; the producers are the digest writes `focus summarize --promote` (hook path: Stop, PreCompact) and the save-state promote (user-run; round 12, m6), through `_write_or_local(…, queue="hook_writes", deadline=…)`; partition from `discovery.resolve_partition` |
| `Store.batch_transaction` | `batch_transaction() -> ContextManager[None]`; raises `NestedTransaction` | R1.3: pre-flush, `BEGIN`, in-transaction flush, offset, `COMMIT`, post-commit events |
| `Store.has_dirty_fragments`, `Store.dirty_fragment_count` | `has_dirty_fragments() -> bool`, `dirty_fragment_count() -> int` | every binding (R1.1 item 3); the only "anything dirty" tests |
| `Store.add_evidence_if_absent` | `add_evidence_if_absent(linkage, concept_id, entity_id, *, file, line, span_end=None, detail=None) -> bool` | R9.5; also used by 23.3's semantic writes ([[task-23.3-sync-between-file-yield#r8]]) and 16.1 R4 |
| `Store.repair_fragments` | `repair_fragments(*, dry_run=True, manifest_dir=None, id_map=None) -> dict` | the hotfix's union-with-manifest repair as merged (R1.1 items 4-7; `id_map` is merge's collision map); not re-implemented by 23.1. Not to be confused with 17.1's `vectors_restore(id_map=…)`, a different parameter on a different op |

Where an earlier spec says "`bind(batch)`", it means `bind(partition_name)` entered once per batch.

### R11 The hook-write front-end: `hook_writes` closes bug-177 (round 11, b1) {#r11}

**Header note, 2026-11-27: R11 and AC-21 are rewritten at entry (L244). Read
[[#header-note-23-1c]] first.** The text below is the approved round-13 text, kept as the
rewrite's starting point. C2, L183, L184 and Q118 to Q120 change it.

**Why.** [[finished-pop-rewrites#goal-2026-11-09]] pulls 23.1 forward on the premise that it closes
bug-177, and the registry row says "hook writes enqueue and return"; R1-R10 had no requirement
that does it (the only registrant was `learn`). The defect, corrected by
[[bsd-plan23-1-2-freshness-9bcf464#p-not-dropped]]: the digest write is NOT lost (the dispatcher
never drops a write; [[#facts]] round 11). What the Stop hook loses when a long holder keeps
`_store_lock` past its 5 s budget is the CONFIRMATION (a false exit 1, 10 of 83 promotes on
2026-11-08/09) and the SUBJECT FILING (`_file_under_active_subject` runs only after a confirmed
write) until the next promote that succeeds. R11 removes the hook's wait on the writer; it does
not shorten the holders (23.3 and 23.5 do).

1. **The queue.** `hook_writes = BoundedQueue(<the directory of learn_queue.py::queue_path>/hook_writes.queue.jsonl,
   key_fn=lambda ev: (ev["op"], ev["partition"], ev["name"]), merge_fn=newest_by_ts,
   max_lines=HOOK_WRITES_MAX_LINES)` (default 1,000), drained `scope="window"`, declared
   `idempotent=True`, registered on the tick as `hook_writes` (R6.4) with the daemon's fatal
   classifier and the default `on_error` (R2).
   - **`newest_by_ts` (round 13, s2; replaces round 11's `last_wins_by_name`).** An EXPLICIT
     merge, named in `bounded.py` and documented as such: `newest_by_ts(acc, ev)` keeps
     `ev` when `ev["ts"] >= acc["ts"]` and `acc` otherwise (a tie goes to the later line), and
     the kept entry carries `subjects`, the ordered, de-duplicated union of both entries'
     subject labels (`acc.get("subjects")` or `[acc["subject"]]`, then `ev`'s; `null` dropped).
     A digest is an upsert by name (`Store.add_memory` upserts on `memory_content.entity_id`),
     so within one window the entry with the newest AUTHORING time is the whole content truth.
     Why not the last LINE: a line's position is its APPEND time, and each producer stamps `ts`
     before its dial and appends only after the dial fails, so the save-state promote (30 s
     deadline) can append up to ~29 s after its `ts` while the Stop hook appends within ~4 s
     of its own: a save-state entry stamped T=100 can land after a Stop-hook entry stamped
     T=110 in the same window. A position merge would drop the T=110 line before
     `add_memory`'s guard (R11.3) ever sees it and apply the older content: the same overwrite
     the guard closes, recreated inside the queue. Ordering by `ts` at the merge makes the
     merge and the guard order the same way.
   - **Subject labels are UNIONED (round 13, s2; decided).** Why: today, with no queue, both
     promotes of turns N and N+1 file synchronously, and `link_part_of` only sets bits, so a
     digest whose session's active subject changed between turns ends filed under BOTH
     labels. Keeping only the newer entry's label would make the queued path lose a filing the
     synchronous path keeps, and the filing is exactly what R11 exists to stop losing
     ([[#r11]] why). A bit is order-free, so the union is correct whichever entry's content
     wins, and it costs one more `upsert_subject` + `link_part_of` per extra label. The apply
     (item 3) files under every label in `subjects` (an unmerged single entry is
     `[subject]`, or none when `subject` is `null`).
   - R3.1's rule ("no last-wins default") stands; this is a declaration, not a default.
   - `idempotent=True` is a claim checked by [[#ac-21]] (the AC-16-shaped crash replay, with the
     non-idempotent write as a pre-registered mutation), as R3.5 requires.
   - Append is R3.2's: one `O_APPEND` JSON line, no lock, no socket. Overflow is R3.6's (newest
     win, counted in `queue_counters`, printed by `queue_status`).
2. **The entry.** One line: `{"op": "memory_add", "partition": <partition NAME>, "name":
   <digest name>, "args": <the exact memory_add payload>, "subject": <label> | null, "origin":
   "stop-hook" | "precompact" | "save-state", "ts": <epoch s>}`. Subject filing rides IN the
   same entry (the label the session's active subject had at enqueue time), never as a second
   queued write. `ts` is `time.time()` taken when the producer builds the entry, the same clock
   `Store.add_memory` uses (one host).
   - **Why a wall clock (round 13, m2).** The queue file outlives the producer's process, a
     daemon restart and a reboot (R3.3's boot adoption), and the stored `updated_at` outlives
     all three too; `time.monotonic()` does not compare across processes started after a
     reboot, so it cannot order an entry against a row. **Residual, accepted:** a backward
     wall-clock step (NTP) between two turns makes the newer promote's `ts` compare older than
     the row, so it is skipped and counted `superseded` until the next turn re-promotes the
     digest (every turn does). No mechanism is added for it.
   - **ONE partition resolver for both producers (round 12, m6; decided):
     `discovery.resolve_partition`.** `focus_summarize` passes `_resolve_partition()` (which IS
     `discovery.resolve_partition(root, override=<-p>)`), and `_promote_digest` switches from
     `discovery.store_name(root)` to `discovery.resolve_partition(root)` (no override; it is
     called from save-state, which has no `-p` of its own beyond the group's, passed through
     when present). Why this one and not `store_name`: `store_name` is the resolver's LAST
     fallback, so on a store with `RMX_PARTITION` or a `.refmatrix/partition` marker the two
     producers would write one digest name under two `(op, partition, name)` keys, two rows,
     and last-wins could not converge them. `resolve_partition` is 3.7's one project-partition
     resolver (`verbs.project_partition` calls it too), and it is lock-free: env and file reads,
     no socket, no store open ([[#facts]] round 12). `verbs.memory_partition` is NOT used: its
     `partition_list` fallback can reach the writer, which is exactly what the queue avoids.
3. **The apply.** Per batch, inside `bind(partition)` and R1.3's `batch_transaction`: for each
   coalesced entry, `Store.add_memory(**args)`, then, for each label in the entry's `subjects`
   (item 1; round 13, s2),
   `Store.upsert_subject(label)` and `Store.link_part_of(leaf_id, subject_id)`: the SAME store
   methods `_op_memory_add`, `_op_subject_upsert` and `_op_subject_link` call, so there is one
   implementation of each write. The digest row and its `part-of` edge commit in the one
   transaction, with the queue offset.
   - **A queued apply never overwrites a newer digest (round 12, s-n1).** The queue is not the
     name's only writer: a later synchronous promote (turn N+1's dial, after the holder
     released and before the tick) writes the same name. The rule: skip the content upsert when
     the stored `memory_content.updated_at >= entry["ts"]`; still file the `part-of` edge
     (`upsert_subject` + `link_part_of` on the existing row's id: a bit is order-free, and the
     filing is what the hook lost); emit no `memory_content` facts.log event for a skipped
     upsert; count it in the run result as `superseded`. It is built so that BOTH writers obey
     it, in ONE place:
     1. `Store.add_memory` gains a keyword `updated_at: float | None = None`, the content's
        AUTHORING time. When it is `None` (every existing caller: the bridge, `memory add`,
        MCP, compile's `upsert_subject`), behaviour is today's exactly. When given: inside the
        method, if a `memory_content` row exists for the entity and its `updated_at >=` the
        given value, the method writes nothing, logs no event, and returns the existing id;
        otherwise it upserts with `memory_content.updated_at` (and `created_at` on an INSERT)
        set to the given value. `entities.updated_at`'s embedding ratchet keeps `time.time()`.
     2. Both R11 producers stamp `"updated_at": ts` into the ONE `memory_add` payload (`args`),
        so the dial and the queued entry carry the same authoring time, and
        `_op_memory_add` passes `args.get("updated_at")` through. R11.3's apply calls
        `add_memory(**args)` as before; the guard is the method's, not the drain's.
     3. **The authoring time survives facts.log replay (round 13, s1).** A skipped write emits
        no event, so replay never sees it; but the STORED time must survive replay too, or
        `rebuild --from-log` restamps every memory row with the replay's wall time, every
        queued entry authored before the rebuild then compares older than its row and is
        counted `superseded`, and a digest queued but not yet drained when the store needed
        repair is lost for good (the `hook_writes` segments and offsets are outside
        facts.log). Three edits, all in `store.py`:
        - (a) **The event carries it.** `Store.add_memory`'s `memory_content` event gains
          `updated_at=<the value it stored>` (the given authoring time, or its `now` when
          `None`). The two re-log sites that write the same event, `Store.reclassify_memories`
          and `Store.retag_memory`, carry the `updated_at` they store too, and
          `Store.dump_catalog_to_log`'s `memory_content` emit adds `"updated_at":
          mc.updated_at` beside the `ts` it already sets from that column, so a compacted log
          keeps the value its docstring promises to keep.
        - (b) **Both replay paths pass it.** `Store._apply_one_event`'s `memory_content`
          branch and `Store.rebuild_index_from_log`'s memory-bodies pass (the
          `memory_content_lww` loop that calls `add_memory` after the entity/link passes) call
          `add_memory(..., updated_at=ev.get("updated_at"))`. A legacy event without the field
          passes `None`, which is today's behaviour exactly.
        - (c) **The rebuild orders by it.** `rebuild_index_from_log`'s first pass, which fills
          `memory_content_lww[(partition, name)]`, compares `ev.get("updated_at", ts)` instead
          of `ts` when it picks the winner (the comparison operator is unchanged), so a log
          that holds a later-appended event with an OLDER authoring time keeps the newer
          content. Legacy events (no field) keep today's `ts` ordering. In `_apply_one_event`
          the order comes from `add_memory`'s own guard, since the field is passed.
        - Plan-26 26.2's legacy-row refresh event (a `memory_content` event,
          [[task-26.2-bridge-move-safety#impl-notes-r6]] n1) carries the same field; 26.2
          merges first, and its note says so ([[task-26.2-bridge-move-safety#rev-round-6]]).
        - [[#ac-21]] step 8 checks it, with the mutation "drop the field from the event".
     - Why the authoring time and not "the stored time vs. now": with the apply time stored, a
       queued `v1` applied at time A would make a NEWER queued `v2` (enqueued before A, drained
       a window later) look older than the row and be skipped; and a turn-N+1 dial held by the
       dispatcher behind the holder could land AFTER a queued turn-N+2 entry was applied and
       overwrite it. Comparing authoring times orders every pair the right way whichever path
       lands first.
   - Consequence for the dual case (R11.4's timed-out dial that lands after the release): the
     dial and the entry carry the same `updated_at`, so whichever applies second is skipped:
     ONE row write and ONE `memory_content` event, not two.
   - **Snapshot.** The `hook_writes` turn requests a snapshot after it commits (R6.1, round 12,
     m4), so the digest is visible to replica readers without an unrelated write.
   - **Precondition (m6): no bare commit on this path.** `Store.add_memory` ends in a bare
     `con.commit()` at `9901589`; inside `batch_transaction` it would commit half a batch.
     Plan-26 26.2 ([[task-26.2-bridge-move-safety#impl-notes-r6]] n1) switches it to
     `_maybe_commit`; 23.1 is merged after 26.2 ([[#merge-order]]). If 26.2 lands with its
     alternative (a dedicated method) instead, 23.1 makes the `_maybe_commit` switch itself.
     The implementer lists every store method `apply` reaches (`add_memory`,
     `upsert_subject` and what it calls, `link_part_of` → `link`) with its commit call in the
     implementation summary; each commits through `_maybe_commit` or not at all.
4. **The producers: a FOURTH outcome of 3.7's `verbs.py::_write_or_local`.** At `d093f65` it has
   three: the daemon's answer, `local_write` on `VerbAbsentError`, and a raise for busy / refused
   / undiallable. 23.1 adds a keyword `queue: str | None = None`. With `queue="hook_writes"`, a
   BUSY daemon (the bounded dial raised `VerbBusyError`, or a `daemon_status` probe reports
   `busy`) appends the entry and returns `{"queued": <name>, "queue": "hook_writes", "source":
   "queue"}` instead of raising. Every other outcome is unchanged: absent still means
   `local_write` where the caller passes `local=`, and a caller that passes `local=None`
   (new, allowed only with `queue=`) still raises on an absent daemon, so the Stop hook keeps its
   "refuse when no daemon" rule (constitution VII; no Store opened from a hook). Refused and
   undiallable still raise (they prove nothing about a daemon that will drain the queue).
   - **The dial's budget is derived from the caller's deadline, and there is ONE probe (round
     12, m5; replaces round 11's flat `max(0.5, timeout - 1.0)`).** `_write_or_local` gains a
     keyword `deadline: float | None` (a `time.monotonic()` value; with `queue=` it is
     required). `focus_summarize` computes its deadline FIRST, at function entry, before any
     probe (`deadline = monotonic() + timeout`; today it is computed after its own probe,
     [[#facts]] round 12), and DROPS its own `discovery.daemon_status` probe on the project
     branch: `_write_or_local` → `_call` → `require_daemon(root, retries=0)` is the only probe,
     and its up / busy / absent answer drives the outcome. The dial then gets
     `left = deadline - monotonic() - ENQUEUE_RESERVE_S` seconds; when `left < MIN_DIAL_S`
     (0.5 s), there is no dial and the entry is appended directly. `ENQUEUE_RESERVE_S = 1.0`
     and `MIN_DIAL_S = 0.5` are module constants in `verbs.py`. A probe that answers `busy` also
     enqueues without a dial. So the queued path's whole cost after interpreter start is one
     probe (≤ 0.5 s) + at most `left` + one `O_APPEND`, inside `--timeout`. `_promote_digest`
     passes `deadline = monotonic() + 30.0` (its existing budget).
   - **A timed-out dial may still land, and that is safe.** The dispatcher never drops a write,
     so the dialed `memory_add` can complete AND the queued entry later be drained. Both carry the
     same `updated_at` (R11.3), so the second to apply is skipped by `add_memory`'s guard, and
     `link_part_of` sets a bit: the end state is one row, one edge and one `memory_content`
     event ([[#ac-21]] step 3 checks exactly that).
   - **`local=` per producer (round 12, m6; decided).** `focus_summarize` passes `local=None`:
     on an ABSENT daemon `_write_or_local` raises `VerbAbsentError`, writes NO queue line (an
     absent daemon will not drain it, and constitution VII forbids the hook's Store open), and
     `focus_summarize` turns it into its EXISTING refusal, unchanged: `daemon not running for
     <root> — \`focus summarize --promote\` writes durable memory through the daemon; start it
     …`, exit 1. `_promote_digest` passes `local=` its EXISTING in-process closure (the
     `Store(root)` + `with_partition` + `add_memory` it runs today when the daemon is absent;
     user-run, not a hook, so today's bootstrap stays). [[#ac-21]] step 6 checks the absent case.
   - **Where the queued wording lives (round 12, m6).** NOT inside `classify_transport_error`:
     that function returns errors, and a queued promote is a success. One constant beside it in
     `verbs.py`, `QUEUED_WRITE_MSG = "daemon busy: queued {name} for the next drain; it is applied
     when the writer frees"`, is the only text: `focus_summarize` prints it (formatted) after
     `queued: <name>`, and `_promote_digest`'s result carries it as `{"queued": <name>, "name":
     <name>, "note": QUEUED_WRITE_MSG.format(name=…)}`, which the save-state renderer prints in
     place of `promoted … (id=…)`. Round 11's "`classify_transport_error` gains the queued
     wording" is withdrawn.
5. **The producers, converged** ([[#facts]] round 11: each dials `memory_add` itself today):
   `cli.py::focus_summarize`'s project branch (the Stop hook's and PreCompact's promote: the
   HOOK-PATH producer) and `handoff.py::_promote_digest` (the save-state promote: a USER-RUN
   producer, `rmx save-state` or MCP save-state; no generated hook reaches it, [[#facts]] round
   12) route their `memory_add` through `_write_or_local(…, queue="hook_writes")`. No generated
   hook runs `rmx memory add` ([[#facts]] round 11).
   - **Why the user-run save-state promote is queued (round 12, m6; relabelled, not "hook
     path").** It is queued on its OWN grounds, which are not "a hook must not wait": it is
     best-effort by contract (it never raises; a failure is `{"error": …}`); its primary
     artifact is the GMD handoff file, already written before the promote runs; and the only
     consumer of its returned `id` is `finalize_save_state`'s subject filing, which rides in the
     entry. So a held writer today turns it into a `promote skipped: … busy` line with no digest
     confirmation and no filing; queued, the digest and the filing both land at the next drain.
   - **Why `verbs.py::_memory_add_write` stays synchronous** (a user-run `rmx memory add`, MCP
     `rmx_memory_add`): its caller WAITS FOR AN ID it prints or returns, and it is not
     best-effort: a queued add would hand back no id and turn a failure the user must see into
     a deferred one. That, not "not a hook", is the line (round 11's reason contradicted the
     save-state promote's treatment and is replaced). It gains no unused flag. A future writer
     that is best-effort and whose id has no consumer outside the entry routes through the same
     keyword.
   - On `queued` the producers exit 0 and print `queued: <name>` plus `QUEUED_WRITE_MSG` (the
     CLI) or return the queued result above (save-state, rendered as such), and they do NOT
     call `_file_under_active_subject` / file in `finalize_save_state` (it sees no `id`): the
     filing is in the entry. The `--global` legs (the hub's global store) are out of R11's
     scope.
6. **Status.** `queue_status` (R6.5) reports `hook_writes` like any registrant: pending, the
   four totals, `last_run_at`. `rmx learn status` is learn's; `hook_writes` is reported by
   `queue_status` and `_store_health` (`hook_writes_pending`), so a queue that stops draining is
   visible on the health surface, not only in `rmxd.log`.
7. **Boot.** R3.3's boot adoption applies: a `hook_writes` segment or live file present at boot
   is drained by the first tick, so an entry enqueued before a crash or a daemon restart is
   applied after it ([[#ac-21]] step 4).

## Non-goals {#non-goals}

Added in round 11 (b2), so the scope a reader might assume 23.1 owns is stated:
- **The scan-prompt overrun is not 23.x's.** On 2026-11-08/09, 36 of 101 `scan-prompt --timeout 5`
  runs took over 5 s (p50 3.3 s, p95 13.9 s; 24 over 10 s), most outside any writer contention
  ([[bsd-plan23-1-2-freshness-9bcf464#p-scan]]). scan-prompt reads the lock-free replica
  (`_replica_read`), not the writer, so it never waits on `_store_lock`, and its `--timeout` is
  documented and passed as the RERANK budget only (`cli.py::scan_prompt_cmd`'s `--timeout`
  option help; passed as `rerank_timeout=`; `:9391` / `:9449` at `9901589`). Neither 23.1 (the
  harness) nor 23.5 (cli-pool ops that wait on the writer lock) bounds it. It is its own bug row,
  **bug-182** (logged with this round; first step a per-leg timing in `query.log`, then a
  whole-command wall bound or a rename to `--rerank-timeout`), in the pre-plan-24 queue as the
  half of bug-177's original scope that R11 does not cover.
- **Shortening the long holders.** The `sync` (23.3), the facts.log compaction (23.5 R5) and
  26.6's `memory_compile` apply (a named holder with a write bound,
  [[task-23.5-read-path-and-holder-bounds#r9-compile-apply]]) are other tasks'; R11 only stops
  the hook from waiting on them.
- **The global store's promote legs** (`--global`, the hub's global daemon).
- **Migrating every `_op_*` writer onto a handle** (R1.6 item 6, unchanged).

## Merge order and overlap {#merge-order}

Added in round 11 (m6), from [[bsd-plan23-1-2-freshness-9bcf464#overlap]]:
1. **3.7** (`task-3.7-verb-it-backlog`): R11 extends its `_write_or_local` and
   `classify_transport_error`; m5 puts `rmx learn redrive` in its `INTERNAL_CLI`. Textual
   overlap in `daemon.py` (`OPS` / `CLI_OPS`, the Daemon class near `_runner`), `cli.py`,
   `verbs.py`; 3.7's curator spool is a file-level hand-off, not a store write, and out of scope.
2. **bug-178** (`fix-bug178-bulk-write`): `store.py` bulk paths (no function 23.1 edits) and
   `replica_merge.py`'s remap fill (R8 builds on top); 23.2 R3 is written against its
   `bulk_write`.
3. **26.1 + 26.2** (round 15, L4: narrowed from "plan-26"; both merged, `9b2c4ac`, `05164ce`;
   26.6's `memory_compile` op is merged too, `8a867bc`): 26.2's `add_memory` → `_maybe_commit`
   (R11.3's precondition) and its bridge `store.transaction()` (R1.6 item 4's census); 26.6's
   `memory_compile` apply. The plan-26 tasks still to come (26.5, 26.7-26.9) do not gate 23.1.
4. **bug-216** then **bug-185** ([[task-bug185-bulk-gmd-ingest]], round 14; bug-216 placed
   ahead of it in round 15, L3): `ingest_gmd_paths` writes nodes and anchor concepts in bulk,
   on bug-216's resolver. It touches `ingest_gmd.py` and no 23.1 function. It is the largest
   single cut in live hold time, so the hook writes R11 queues wait on shorter holds.
5. **23.2** (the recorder 23.1's ACs count with).
6. **23.1** with R11.
7. **23.3 ∥ 23.5** after 23.1 ([[plan-23-bounded-write-harness#merge-order]]; 23.5 R9/AC-9
   after the 26.6 R3 residual, which follows 26.7, round 15, L1).

**Holder census addition (m6; owner fixed in round 12, b-n1; symbol updated in round 15, r1
M3: 26.6 replaced it with `_op_memory_compile`, which holds the same block at `1cf3b9f`).**
`daemon.py::_op_memory_compile_apply`
(the same symbol at `77c9f04`, on 3.7 at `e4faf32` and on bug-178 at `ae7c0c7`) holds
`_store_lock` with the memory partition bound for the WHOLE `consolidate.apply_plan(…)`, and 26.6
adds scope-filtered stale-marking to that apply. It is OWNED by 23.5 as a NAMED HOLDER with a
pre-registered `max_writes_per_hold` bound under 23.2's recorder:
[[task-23.5-read-path-and-holder-bounds#r9-compile-apply]] (requirement and why not
`bounded_steps`) and [[task-23.5-read-path-and-holder-bounds#ac-9]] (its AC). Since 23.5's
round 12 (s3) the owned thing is the compile HOLD in every op that runs it, including 26.6's new
`memory_compile` op; the list is read from 26.6's merged code at 23.5's RED. It is not a 23.1
consumer. A hook write that arrives during it is queued by R11 instead of failing.
**26.2 and R11.3 both edit `Store.add_memory`** (26.2: `con.commit()` → `_maybe_commit`; R11.3:
the `updated_at=` guard). 26.2 merges first; R11.3's edit is written on top of it. Round 13
(s1): 26.2's legacy-row `memory_content` event carries `updated_at` too; R11.3 item 3 makes
replay read it.

## Acceptance criteria {#acceptance}

Holds and writes are counted by 23.2's `HoldRecorder` on a REAL `_FairLock` installed through
`recorded_daemon`, never by the drain's own return value (23 #s-4).

**The alive-links oracle (nm23-r6-1, bug-111).** Wherever an AC below compares a fragment row to
"the bitmap rebuilt from `entity_links`", it means the bitmap of that partition's `entity_links`
rows for that linkage whose entity exists AND whose concept id is in `entities` or `concepts`
(R1.1 item 6, the same gate `repair_fragments`' links half applies at 0.78.1). A dangling row
contributes no bit and is never deleted by 23.1's code.

1. **Holds and yields.** 1,000 events with 1,000 DISTINCT keys, `batch=200`: the recorder counts
   exactly 5 holds, and a competitor queued on the lock before each release wins between EVERY
   consecutive pair (4 ordered wins recorded by the recorder's thread names). Mutation: one hold
   around all batches FAILS. {#ac-1}
2. **SUM coalesce.** 1,000 events over 10 keys with a SUM `merge_fn`, `scope="window"`: the 10
   totals equal the per-key event counts. Constructing a `BoundedQueue` or `TailLog` without
   `merge_fn` raises `TypeError`. Mutation: a last-wins merge FAILS. {#ac-2}
3. **Partition binding (23 #b-1).** Two batches for partition `pa`. Between them a competitor takes
   the lock, enters `with_partition("pb")`, writes one row, and releases WHILE STILL BOUND (the
   bug-098 shape). After the drain, 0 rows of the drain's batches are in `pb` and all are in `pa`.
   An event naming an unknown partition raises; nothing is written to partition 1. Mutation: hoist
   the bind outside the batch loop FAILS. {#ac-3}
   - **AC-3b fragment rows (nb23-1, bug-105).** In the same run, both the drain's batches and the
     competitor write `mentions` links (the competitor links one `pb` entity and releases while
     bound, leaving a dirty `pb` fragment in the cache). After the drain, and after a fresh `Store`
     reopens the catalog: `pa`'s `bitmap_fragments` row for `mentions` holds no bit whose entity's
     `partition_id` is `pb`'s, `pb`'s row holds none of `pa`'s, and each row equals the bitmap
     rebuilt from that partition's ALIVE `entity_links` rows (the alive-links oracle). The
     fixture carries one dangling `(pa, mentions)` row whose concept is dead under item 6: before
     the drain, by SQL that bypasses purge, the concept's `concepts` row AND its `entities` row
     are both deleted (nm23-r7-3: deleting only the `entities` row leaves the id in `concepts`,
     which keeps the concept ALIVE under item 6 and the 0.78.1 gate, so "its bit is in no row"
     would fail against correct code). After the drain the row is still in `entity_links` and
     its bit is in no row. The check is a SQL + pyroaring census over the
     ROWS, not the cache. Mutations, each must FAIL: the cache keyed by linkage only (HEAD's
     shape); a flush that writes every dirty entry under the id bound at flush time.
   - **AC-3c no auto-create.** `bind("no-such-partition")` raises `UnknownPartition`, and
     `SELECT count(*) FROM partitions` is the same before and after. Mutation: `bind` calling
     `with_partition(name)` with the default `create=True` FAILS (the count rises).
   - **AC-3d the binding leaks AC-3b cannot see (nb23-r3-1, nb23-r4-1).** Every case reads the
     `bitmap_fragments` ROW by SQL (a fresh cursor on the store's connection, decoded with
     pyroaring) BEFORE any close, never through the cache, because `close()` flushes every
     binding. Partitions `home` (the at-rest binding) and `pb`.
     - **The hotfix's suite, as merged, is part of this AC and is not rewritten.** At 23.1's
       FIRST commit and at its last, the FIVE files `tests/test_fragment_partition_scope.py`,
       `tests/test_fragment_repair_audit.py`, `tests/test_fragment_repair_audit_r2.py`,
       `tests/test_fragment_repair_audit_r3.py` and `tests/test_fragment_repair_audit_r4.py`
       (nm23-r6-1; round 5 named four) pass unchanged on `master` (the first run also
       proves the `Depends on:` merge happened: the files exist). They pin, by their merged
       names:
       - (ii) rename keeps both bits: `test_rename_with_dirty_cache_keeps_both_bits`;
       - (iii) merge re-homes persisted rows: `test_merge_moves_persisted_fragment_rows`;
       - (iv) transaction exit flushes the other binding:
         `test_transaction_exit_flushes_other_binding`;
       - (vi) an unlink made in merge's lock-yield gap is NOT resurrected:
         `test_merge_interleaved_unlink_is_not_resurrected`;
       - (vii) a fragment-only bit whose concept is a live doc entity survives
         `repair_fragments`: `test_repair_keeps_a_fragment_only_bit_whose_concept_is_a_live_doc`;
       - (viii) merge's colliding ids are remapped, not dropped:
         `test_p7_merge_collision_bits_are_remapped_not_reported_dropped`;
       - (ix) the lock rule (R1.1 item 5): a recorder asserts the writer lock is held at every
         `flush_fragments` / `repair_fragments` call in merge and at the home-binding rebind:
         `test_merge_store_wide_flush_and_repair_run_under_the_writer_lock`,
         `test_p3_home_binding_rebind_happens_under_the_writer_lock`;
       - (x) the d9ae fence and the r2 survivor pins, in `_r4.py`: the live merge is refused
         (`test_daemon_refuses_a_live_merge_sync_and_async`); `_periodic_flush` flushes another
         binding's dirty bits (`test_periodic_flush_persists_another_bindings_dirty_bits`, M1,
         the pre-image of 23.1's case (i)); `links_skipped` counts a dangling link
         (`test_links_skipped_counts_a_link_to_a_missing_entity`, M11); the canonical verb on
         the links side (`test_repair_files_a_legacy_snake_verb_link_under_the_canonical_kebab_name`,
         M14). R6.1 keeps `daemon.py::_periodic_flush(store, lock, log)` as the tick's
         flush body with its signature unchanged, so the M1 test needs no rewrite.
       If the merged branch names a test differently, the implementation summary maps each case
       to the merged name; a case with no merged test is written by 23.1 in this shape.
     - **23.1's own cases** (the code 23.1 changes):
       - (i) **Other binding dirty at the tick.** Link one `pb` entity under
         `with_partition("pb")` outside any transaction and return to `home`, which is clean.
         One `_runner` tick, now through `tick_registry` (R6.1). `pb`'s `mentions` row holds
         the bit.
       - (v) **No binding-local DECISION** (nm23-r4-1). A search of `src/` for a decision on a
         binding-local view, `rmx grep -nE '\b(if|while|and|or|not)\b .*\._(dirty_)?fragments\b|\b(len|bool)\(.*\._(dirty_)?fragments\b' src/`
         (at `fb285cc` it hit `store.py:4163` and `:4219` only; at `9bcf464`, and on bug-178's `store.py`, it hits the same two decisions, inside `_load_fragment` and `_flush_current_binding`; [[bsd-plan23-1-2-freshness-9bcf464#p-ac3dv]]),
         returns hits only inside `_load_fragment`, `_flush_current_binding` and
         `_flush_fragments_duckdb` (each hit's enclosing `def` is read by the test with `ast`).
         A mere mention (setting or discarding a bit, as `save_bitmap`, `bulk_link`,
         `link_many`, `purge_entity`, `_bulk_purge_ids` and the merge helpers do) is not a
         decision and is not searched for, so the case passes on the merged code without an
         allow-list of mentioning methods, and it covers `store.py` itself.
     - **Mutations, each must FAIL the named case.** 23.1's own: `_runner`'s / the tick's guard
       back on `_dirty_fragments` → (i); a new `if self.store._dirty_fragments:` in `daemon.py`
       → (v); a new `if self._dirty_fragments:` added to `Store.transaction` → (v). The hotfix's
       code, killed by its merged suite (re-run, not re-written, by 23.1's mutation pass): the
       merge's END block clearing instead of flushing → (vi); the concepts-table-only alive
       predicate → (vii); `id_map` not passed by merge → (viii); merge's pre-flush, or its end
       flush + repair, outside `lock` → (ix); the home-binding rebind outside `lock` → (ix);
       `rename_partition` without its pre-flush and cache clear → (ii); merge without its
       closing `repair_fragments` → (iii). Round 3's "`merge_partition` without its pre-flush
       → (iii)" is DROPPED: on the merged code the end flush + repair re-home a bit that skipped
       the pre-flush, so that mutant passes (iii) and was never a valid kill (nb23-r4-1; the
       clone's r2 audit reported it, M5, as surviving). Its lock-rule replacement is (ix).
4. **Exactly-once across the windows (d2a, 23 #b-2).** A COUNTING AND LINKING `apply`
   (ns23-r4-1): per batch it adds the event count to one counter row AND links one fresh entity
   per event into `(pa, mentions)` under one concept, so every batch dirties a fragment and the
   in-transaction flush (R1.3 step 3) has bits to write. 600 events, `batch=100`. A fault is
   injected at each of: (a) after `apply`, before the offset write; (b) after the offset write,
   before `COMMIT`; (c) after `COMMIT`, before the segment bookkeeping; (d) inside the
   in-transaction fragment flush; (e) a SIGKILL-shaped `os._exit(137)` mid-`apply`. (a), (b),
   (d) raise in-process; (c) and (e) run the drain in a spawned child process (not `rmx`, not a
   fork of a process holding DuckDB) on the same tmp root.
   - **The check, after each fault.** (a), (b), (d): in the SAME process and on the SAME
     `Store` (no close, no reopen), the drain resumes to completion; then ONE more `link` into
     `(pa, mentions)` outside the harness and one `flush_fragments()`; then: the counter equals
     600; `entity_links` holds exactly 600 + 1 `mentions` links under the concept; and the
     `(pa, mentions)` `bitmap_fragments` row, read by SQL, equals the bitmap rebuilt from
     `pa`'s alive `entity_links` rows (the alive-links oracle). The extra link-and-flush is what makes a phantom visible: a
     rolled-back bit left in the cache as a CLEAN entry is written back only when a later link
     dirties that entry. (c), (e): the child is dead, so a fresh `Daemon` + `Store` drains to
     completion and the same three equalities hold after the same extra link-and-flush.
   - **Mutations, each must FAIL:** the offset written in its own autocommit after `COMMIT`
     (double count at (c)); the offset written before the batch (loss at (a)); fragments
     flushed after `COMMIT` (at (d) the fault fires after the batch's links and offset have
     committed; the error path's cache drop then discards their only copy of the bits, and the
     resumed drain starts past that batch, so the row lacks bits that `entity_links` holds); the
     cache NOT dropped on rollback (at (b) the rolled-back links' bits stay as clean cache
     entries and the extra link-and-flush writes them: the row holds bits with no
     `entity_links` row); the drop done by dirty marks instead of `_clear_fragment_caches()`
     (same failure as "not dropped", because step 3 already cleared the marks).
   - **(f) Pre-existing dirty bits survive a rollback (ns23-r3-1).** Before the batch, one
     committed but unflushed `link` in `(pa, mentions)` and one in `(pb, mentions)` (outside the
     harness, so they wait for the periodic flush). The batch also links into `(pa, mentions)` and
     faults at (b). After recovery (no close in between), both rows read by SQL contain their
     pre-existing bit, and each equals the bitmap rebuilt from its partition's alive
     `entity_links` rows.
     Mutation: `batch_transaction` without the pre-flush FAILS (the `pa` bit is dropped with the
     batch's entry, and the `pb` entry was flushed inside the rolled-back transaction and
     un-dirtied). {#ac-4}
5. **bug-099 (RED at HEAD).** Enqueue 3 learn records; drain in a spawned child that `os._exit`s
   after the rotate, before any apply; restart. At HEAD: 0 learned rows and 0 pending (the loss).
   After 23.1: 3 patterns applied, 0 pending, no pattern applied twice. A legacy `*.draining` file
   present at boot is adopted and applied. {#ac-5}
6. **Segment scope is refused for non-idempotent queues.** `scope="segment"` on a queue without
   `idempotent=True` raises at construction. {#ac-6}
7. **Stop paths.** Budget: remainder pending, `stopped="budget"`. Shutdown: `cancel()` true →
   nothing applied, all pending. Fatal invalidation: repair marked, deferred exit armed, the failed
   batch not applied and still pending. Non-fatal error: the batch is in the dead-letter file,
   `dead_lettered_total` is 1, the queue moves on. Hold alarm: a hold over `hold_alarm_s` logs the
   alarm with its counts and the run continues. {#ac-7}
8. **Finalize once (23 #b-3).** A 22.2-shaped apply over 5 batches that collects Lance deletes and
   issues them in `finalize`: 23.2's `max_writes_per_run(lance_versions=<kinds>)` passes. A crash
   after the last batch and before finalize: the next run runs finalize first, once. Mutation: the
   delete issued per batch FAILS the per-run count. {#ac-8}
9. **O(1) statements per batch.** A batch of 10 and a batch of 100 events through a bulk `apply`
   execute the same number of statements per hold (± 2, 23.2 R3). A consumer `apply` that loops one
   upsert per event FAILS `max_writes_per_hold`. {#ac-9}
10. **Tail.** A concurrent appender writes 1,000 lines, the last one torn (no newline). The fold
    reads exactly the complete lines; the file's inode, size and bytes are unchanged afterwards;
    the next run picks up the torn line once it is completed. Drop the folded table and reset the
    offset: a re-fold yields identical rows (the drop-and-replay property 19.2 relies on). {#ac-10}
11. **Tick registry.** Three registrants (a drain, a tail, a `bounded_steps` runner), each able to
    use the whole budget: one tick's total registrant time ≤ `LEARN_DRAIN_BUDGET_S` + one hold;
    over 3 ticks every registrant runs at least once; the fragment flush runs every tick. Mutation:
    a per-registrant budget FAILS (the tick takes ~3× the budget).
    - **Round 11 (m4): the `enabled()` gate.** With learning OFF and 5 learn records queued, 3
      ticks: the learn segment is never rotated, `queue_status` reports 5 pending for `learn`,
      the other registrants run, and `_drain_learn_queue()` returns `{"skipped":
      "learning-disabled", "pending": 5}`. Mutation: `enabled()` checked once at registration
      instead of per tick FAILS (learning switched off after registration still drains).
    {#ac-11}
12. **Overflow surface.** On a sandboxed daemon (23.0) serving a short tmp socket, overflow the
    learn queue by 7 with learning ON: `rmx learn status` prints `overflow (dropped, total): 7`.
    With the daemon stopped it prints `queue counters unknown (daemon unreachable)`. Mutation:
    print only when learning is off FAILS. {#ac-12}
13. **`replica_merge` keeps the queue tables (UN-RETIRED in round 11, s2; [[#r8]]).** Two slots
    built through `Store.init()` (the Store schema, as bug-113's fix requires; never
    `init_catalog`) on a short tmp root, under a recorded daemon. The writer slot holds a
    `queue_offsets` row (`learn`, a segment, `offset_bytes=4096`, `events_pending=true`), a
    `queue_counters` row (`overflow_total=7`) and a `bounded_runs` row; the inactive slot has
    none. Run the merge through `daemon.py::_op_replica_merge` (not by calling `merge_slots`
    directly), which reopens the writer on the merged slot. Then, read by SQL on the reopened
    writer: the three rows are present and equal to the writer slot's; `queue_status` reports
    `overflow (dropped, total): 7` and `events_pending: [learn/<segment>]`; and a following
    drain resumes at byte 4096, not 0. Mutation: `merge_slots`' table handling without the three
    tables FAILS (the rows are absent, the counter reads 0, the drain re-applies from 0).
    **Round 12 (s-n2):** the case runs TWICE, once with the writer on slot A and once on slot B
    (the other slot holding a DIFFERENT `queue_offsets` row for the same key, `offset_bytes=8`,
    so a wrong side is visible); both slots come from `Store.init()` with no table created by
    the test (the tables exist because their DDL is in `init_catalog`). Mutations, each must
    FAIL: `writer_side` ignored and the carry always read from `a` (the B-writer run reads
    offset 8); the three tables' DDL moved out of `init_catalog` into a lazy create in
    `bounded.py` (the merged target lacks them and the carry's `INSERT` fails, or the
    `Store.init()` slot has no table to seed). A `merge_slots` call with no `writer_side`, or
    `writer_side="C"`, raises before any connection opens.
    Round 6's retirement text, kept as history: "**RETIRED (d9ao) with R8.** No test is written
    for it, and it is not in the test list. Reason: [[#r8]] (rotation dropped, no producer of
    diverged slots; the frozen-slot census is a separate d9ao item; bug-113 is not a 23.1
    dependency)." Original text, kept as history:
    "**`replica_merge`.** Two slots whose `queue_offsets` rows differ: the merged row carries the
    larger offset; `queue_counters` carries the elementwise max. Mutation: keep the A-side row
    FAILS when A is older." {#ac-13}
14. **Fragment flush failure is surfaced.** A failing post-`COMMIT` flush in `Store.transaction`
    increments `fragment_flush_failures`, keeps the fragment dirty, and the next periodic flush
    writes it; `queue_status` reports the count. {#ac-14}
15. **Learn tests.** The R9.3 test files pass; the docstrings named in R9.4 no longer say "ONE lock
    acquisition" (`rmx grep -n 'ONE lock acquisition'` on those files returns nothing). {#ac-15}
16. **Learn replay is idempotent, checked (nb23-2, bug-106).** Three learn patterns whose hits
    total D distinct `(pattern, file, line)` triples, `scope="segment"`, `batch=1`. A spawned child
    drains and `os._exit(137)`s after hold 1 of 3 commits; a fresh `Daemon` + `Store` drains to
    completion. Then: `linkage_evidence` holds exactly D learn rows, the store's `facts.log` holds
    exactly D `evidence` events for them, and the `mentions` fragment row equals the bitmap rebuilt
    from the alive `entity_links` rows. A second, crash-free learn of the same three patterns adds 0 evidence
    rows and 0 `evidence` events. Mutation: `_learn_grep_hits` back on the plain `add_evidence`
    INSERT FAILS (rows > D). {#ac-16}
    - **AC-16b a kill INSIDE a hold (ns23-r3-2).** The same three patterns. The spawned child
      `os._exit(137)`s inside hold 2, after its first `add_evidence_if_absent` and its first `link`
      and before `COMMIT`. A fresh `Daemon` + `Store` drains to completion. Then `facts.log`
      holds exactly D `evidence` events for the learn rows (none from the killed hold twice), and
      every `link` event in it names a link present in `entity_links` (no event for a link the
      rollback removed). A second case kills after `COMMIT` and before the event append: the
      catalog holds hold 2's rows and its `queue_offsets` row has `events_pending = true`;
      `facts.log` lacks hold 2's events (the stated at-most-once residual, R3.7). Then a plain
      RESTART of the daemon, with no manual force and with the log far below the compaction
      threshold: the boot check compacts, `rmxd.log` has one line naming the queue, the flag is
      false, and the log's `evidence` count is D (ns23-r4-2). Mutations, each must FAIL:
      `_log_event` appending to `facts.log` at once inside `batch_transaction` (no buffer) → the
      first case (D + hold 2's events); no boot check → the second case (evidence count < D);
      the flag cleared inside the transaction instead of after the append → the second case
      (the flag is false after the kill and the boot does nothing); the boot check calling
      `_compact_factslog_if_needed(force=True)` inside its own `with self._store_lock:` (the
      non-re-entrant self-deadlock, nm23-r6-2) → the second case, whose restart must answer
      `ping` within 10 s and does not.
17. **Dead-letter re-drive.** One learn batch fails non-fatally (dead-lettered, AC-7); the fault is
    removed; `rmx learn redrive` reports 1 line; the next drain applies it; the dead-letter file is
    gone and its `*.redriven.jsonl` copy holds the line. Mutation: a redrive that unlinks the
    dead-letter file instead of renaming it FAILS (the kept copy is missing). {#ac-17}
18. **`batch_transaction` refuses to nest (nm23-4).** Entering `batch_transaction()` inside an open
    `Store.transaction()` raises `NestedTransaction`, and no row is written. Mutation: let it fall
    through to the nested no-op FAILS this case. Secondary claim, against AC-4's LINKING `apply`
    (ns23-r4-1): with the fall-through, AC-4 run inside an outer `Store.transaction()` puts the
    fragment flush after the outer `COMMIT`, so fault (d) no longer rolls the batch's links back
    and AC-4's fragment-row equality FAILS. {#ac-18}
19. **`hold_s` is production data.** A `bounded_steps` run over 3 items with `batch=1` and a
    finalize returns `len(hold_s) == 4`, `finalize_ran` true, each entry within 50 ms of the hold
    23.2's recorder measured for the same hold, and `max_hold_s == max(hold_s)`. Mutation: return
    only `max_hold_s` (an empty `hold_s`) FAILS. {#ac-19}
20. **ADOPTED (d9ag) with R1.6: the writer-lock check fires.**
    - `_FairLock`: after `acquire` (fast path, and as a woken waiter) `held_by_current_thread()`
      is True in the holder and False in every other thread; after `release` it is False
      everywhere; a waiter whose `acquire` timed out in the hand-off race never reports True.
    - On a recorded daemon whose writer Store was installed by `_install_writer_store`:
      `flush_fragments()`, `repair_fragments(dry_run=False)`, `with_partition("pb")`,
      `Store.transaction()`, `batch_transaction()` and `purge_entity(<id>)` each raise
      `WriterLockNotHeld` when called from a thread without the lock, and write nothing (the
      `bitmap_fragments`, `partitions` and `entities` rows are unchanged). Each succeeds under
      `with d._store_lock:`. A Store with no `writer_lock` runs all six unlocked (the in-process
      path).
    - **Purge writes NOTHING, Lance included (ns23-r7-1).** The purge case is run three times,
      once each through `purge_entity(<id>)`, `_bulk_purge_ids([<id>…])` and
      `purge_path(<abs>)`, on an entity WITH a stored vector. Each raises from its first-line
      check (R1.6 item 3), and after the raise: the entity's Lance dataset `version` is
      unchanged, `ann_search` / a direct Lance read still returns that id's vector, its
      `vectors_updated_at` is unchanged, and the three catalog tables are unchanged.
    - **Shutdown closes under the lock: the mechanism, not the outcome (nb23-r7-1,
      ns23-r8-4).** `_final_flush` already flushes under a bounded acquire before `_do_close`
      ([[#facts]] round 8), so "the bit is in the row after the stop" holds with or without
      this task and is not the assertion. A recorded daemon serves on a short tmp socket with
      the periodic flush tick disabled. The test wraps `Store.flush_fragments` with a spy that
      records `(threading.current_thread().name, d._store_lock.held_by_current_thread())` and
      then calls the real method. One `link` leaves a dirty fragment; then `d.stop`. The spy's
      record for the flush that `Store.close()` runs is `("rmxd-close", True)`, and `rmxd.log`
      has no "store close failed" line. A second case holds `_store_lock` from a test thread
      across the whole stop: `_final_flush` logs its "final flush skipped" line, `close()` is
      never called (the spy records no `rmxd-close` entry), and `rmxd.log` has `store close:
      writer lock not acquired in …; 1 dirty fragment(s) NOT flushed`.
    - **`Store.close()` re-raises after it closes (ns23-r8-4).** A Store-level case, no daemon:
      a tmp `Store` with `writer_lock` installed (a `_FairLock` the test owns) and one dirty
      fragment. `close()` called from a thread that does NOT hold that lock raises
      `WriterLockNotHeld`; after the raise `st._conn is None` (the connection was closed) and
      the fragment's `bitmap_fragments` row, read by a fresh `Store`, is unchanged from before
      the call.
    - **Init rebind under the lock.** A recorded daemon booted, check ON, on a store whose
      active slot file exists while its Store opened `catalog.duckdb` (the guard of
      `serve_forever`'s init slot rebind: DuckDB backend, active slot file exists, `db_path`
      differs) takes the rebind: `rmxd.log` has `init slot rebind: db_path -> …`
      and NO `init slot rebind: close failed` line, and the recorder shows the rebind's
      flush and close inside one hold by the booting thread.
    - **`slot=None` does not touch the read link (round 12, m2).** On the same boot, a spy on
      `Daemon._refresh_read_only_link` records its caller: the boot open's
      `_install_writer_store(st, None)` records NO call, the init slot rebind's install (a
      slot) records one, and `serve_forever`'s end-of-init refresh records one. **Fixture
      (round 13, m3):** this boot is the rebind fixture above (the active slot file exists and
      the Store opened `catalog.duckdb`), so the slotted install that records is the REBIND. On
      a legacy-only store (no slot files) `_bootstrap_rotation_if_needed` installs `A`,
      `db_path == active_path`, the rebind is skipped, and the recorded slotted caller is the
      BOOTSTRAP reopen, not the rebind; the test runs that fixture too and asserts the
      bootstrap as the caller there; after boot
      `read_only.duckdb` points where HEAD's code points it for the same fixture (the snapshot
      file when it exists, else the reader slot derived from the opened writer). A second boot
      forces the rebind's `init()` to fail (the legacy-fallback site, `slot=None`): again no
      call from that install, and the end-of-init refresh still runs once. Mutation: the
      installer refreshing unconditionally FAILS (the spy records a call from a `None`
      install).
    - **The check survives a reopen (ns23-r6-2; rewritten by symbol against `9901589` in round
      11, s1).** On the same recorded daemon, three reopens, each through a different path to
      the installer:
      1. with no slot files, `d._bootstrap_rotation_if_needed()` closes the writer and reopens it
         on slot A (the legacy-bootstrap direct site, now ending in
         `_install_writer_store(st, "A")`);
      2. with one slot file removed, the slot repair (`_repair_missing_slot_locked` →
         `_reopen_writer`) clones the survivor and reopens;
      3. a live `_op_replica_merge` on two `Store.init()` slots (buildable since bug-113's fix)
         reopens through `_reopen_writer_after_merge` → `_reopen_writer`.

      After each, `d.store` is a different object from before (a reopen really happened),
      `d._active_slot` names the slot it opened, and `flush_fragments()` from an unlocked thread
      still raises `WriterLockNotHeld`.
    - **`_reopen_writer` checks the CALLING thread (round 11, s1).** While a test thread holds
      `d._store_lock`, a second thread calls `d._reopen_writer()`: it raises
      `WriterLockNotHeld("reopen_writer")` and `d.store` is unchanged. The same case passes
      under `python -O` (run in a spawned child with `-O`).
    - **One installer, by AST (nm23-r7-1).** A test parses `daemon.py` and finds no assignment
      to an `Attribute` named `store` (`Assign`, `AugAssign`, `AnnAssign` with a value, a
      tuple-unpacking element, or `setattr(…, "store", …)`), whatever its value, outside
      `Daemon._install_writer_store`, except the one `AnnAssign` of `None` in
      `Daemon.__init__`. The test also asserts that exemption matches exactly one node, so a
      second `None` declaration elsewhere fails it.
    - **A lock replaced after install is the lock checked.** After the writer Store is
      installed, the test assigns a fresh 23.2 `HoldRecorder` to `d._store_lock` (the shape of a
      recorder installed after the Store opened): an op under `with d._store_lock:` (the new
      recorder) succeeds, and an unlocked `flush_fragments()` raises.
    - The WARN-mode census run's site list is in the implementation summary, and every site on
      it is MOVED UNDER THE LOCK (nb23-r7-1; no site is resolved by naming it safe). A second
      WARN-mode run after the moves lists zero sites; its log is captured beside the first.
    - Mutations, each must FAIL: the check removed from `flush_fragments`; `_owner` not set at
      hand-off in `_pass_or_release_locked` (the woken waiter holds the lock but reports False,
      and every op under the lock raises); **round 11 (s1):** any one of the FOUR direct sites
      (`serve_forever`'s boot open, its init slot rebind, the rebind's legacy fallback,
      `_bootstrap_rotation_if_needed`'s legacy bootstrap) left assigning
      `self.store = Store(…)` instead of ending in `_install_writer_store` (FAILS the AST case,
      and, at the legacy bootstrap, the reopen case's step 1: the unlocked flush does not raise);
      `_reopen_writer` keeping `assert self._store_lock.locked()` (FAILS the calling-thread case:
      another thread holds the lock, so the assert passes and the reopen runs); `writer_lock` captured
      as the lock object at install time instead of a callable (FAILS the replaced-lock case:
      the op under the new recorder raises); the check removed from `_clear_purged_bits` (FAILS the
      `purge_entity` case: the purge writes unlocked); **round 7 (nm23-r7-1, ns23-r7-1,
      nb23-r7-1, nm23-r7-2):** a direct site rewritten as the two-statement
      `st = Store(…); …; self.store = st` (FAILS the AST case; round 6's rule passed it; round 7
      named `_op_replica_merge`'s third reopen, `:5642` at `23ad703`, which `ceaecf7` replaced by
      `_reopen_writer_after_merge`); the purge
      check kept ONLY in `_clear_purged_bits` (FAILS the purge case: the Lance `version` is
      +1 and the vector is gone, for each of the three entry points); `_do_close` calling
      `close()` without taking the lock (FAILS the shutdown case: the spy records
      `("rmxd-close", False)` and `rmxd.log` has a "store close failed" line);
      **round 8 (ns23-r8-4):** `Store.close()` swallowing `WriterLockNotHeld` as before (FAILS
      the Store-level case: no raise); `Store.close()` re-raising BEFORE its read-view and
      connection closes (FAILS the Store-level case: `st._conn` is still open); the init rebind left outside `with self._store_lock:`
      (FAILS the init-rebind case: a "close failed" line); `HoldRecorder` without
      `held_by_current_thread` (FAILS the replaced-lock case with `AttributeError` instead of
      the expected results). Round 5's "merge's end block taken out of
      its `with _lk:`" is DROPPED: since the d9ae fence that path runs only offline with no
      `writer_lock`, so the check cannot see it; the hotfix suite's (ix) still pins the offline
      merge's lock rule (nm23-r6-1). {#ac-20}
21. **A hook write never waits on the writer, and lands exactly once (round 11, b1, bug-177).**
    A sandboxed daemon (23.0) on a short tmp socket, built through 23.2's `recorded_daemon`; an
    STM session with an active subject `s-21`. All checks read rows by SQL on the writer after
    the steps, never the command's own output alone.
    1. **The competitor.** A 23.2 recorder competitor thread takes `_store_lock` and holds it 70 s
       (the 2026-11-08 sync's shape).
    2. **The hook returns.** `rmx focus summarize --promote --timeout 5` (the Stop hook's exact
       command, through the generated hook's environment) exits 0 in under 5 s wall clock and
       prints `queued: focus_summary_<slug>` and `QUEUED_WRITE_MSG`'s text; `hook_writes`' file
       holds one line whose `subject` is `s-21` and whose `args.updated_at` equals its `ts`.
       **Round 12 (m5):** the command's own `cli.log` line (the telemetry record every `rmx`
       run appends: `ts, argv, cwd, exit_code, latency_ms, …`) has `exit_code` 0 and
       `latency_ms < 5000`, and the measured wall clock (spawn to exit) is below 5.0 s. An
       in-process variant (click's `CliRunner`) with a spy on `discovery.daemon_status` counts
       exactly ONE probe on the queued path. The save-state promote, run the same way, returns
       `{"queued": <name>, "name": <name>, "note": …}` and its rendered result prints the note,
       not `promoted … (id=…)`.
    3. **After release, exactly once.** The competitor releases; within two ticks: the digest
       row exists ONCE (`memory_content` has one row for the name, `entities` one entity), its
       `part-of` edge to `s-21`'s subject exists ONCE (`entity_links` one row; the subject's
       fragment row holds the bit), the `hook_writes` offset row covers the line, and
       `queue_status` reports 0 pending. Run twice: once where the timed-out dial's
       `memory_add` also completes after the release (the dispatcher kept it), once where the
       dial never reached the socket; both end in the same single row and single edge, and
       facts.log holds exactly ONE `memory_content` event for the name from this step (round
       12, s-n1: the second apply is skipped by the `updated_at` guard). **Round 12 (m4):** with
       no other write after the release, `rmx memory get focus_summary_<slug>` (the replica
       path, served from the snapshot) returns the digest within `RMX_SNAPSHOT_DEBOUNCE_MS` +
       1 s of the drain's commit, not only a SQL read on the writer.
    4. **Crash between enqueue and drain.** Repeat steps 1-2, then kill the daemon (`os._exit(137)`
       in a spawned child serving the store) before the competitor releases; boot a fresh daemon:
       the first tick applies the entry, and step 3's checks hold.
    5. **Crash replay (R3.5's idempotency check, AC-16 shape).** Three queued digests for three
       sessions; a spawned child drains and `os._exit(137)`s after hold 1 of 3 commits; a fresh
       daemon drains to completion: three digest rows, three `part-of` edges, each once.
    5a. **Two writers, the queue never wins over newer (round 12, s-n1).** The competitor holds
       the lock; turn N's promote queues `vN` (content `"vN"`). The competitor releases BEFORE
       the next tick (the test sets `RMX_DAEMON_FLUSH_S=3600` and drives the tick by hand);
       turn N+1's promote (content `"vN+1"`) finds the daemon free and its dial writes `vN+1`
       synchronously. Then the test runs one tick, which drains `vN`. Assert: the row holds
       `vN+1`; facts.log has no `memory_content` event with content `vN` after the `vN+1`
       event; the `part-of` edge to `s-21` exists once; the run result counts `superseded: 1`.
       A second sub-case drives the reverse order through the dispatcher: turn N+1's dial is
       HELD behind the competitor (it times out client-side and its entry `vN+1` is queued),
       turn N+2 queues `vN+2`; on release the held dial lands first, then the tick drains:
       the row holds `vN+2`. A third sub-case: two queued entries for one name in successive
       windows (`batch=1`), `v1` then `v2`, drained by one tick: the row holds `v2`. **A fourth
       sub-case (round 13, s2): `ts` order opposite to append order, ONE window.** Two
       producers append into one window for one name: first the Stop-hook-shaped entry `vB`
       (`ts = T+10`, `subject` `s-21`), then the save-state-shaped entry `vA` (`ts = T`,
       `subject` `s-21b`), written directly to the queue file in that order so the line
       order is the opposite of the `ts` order. One tick drains them in one batch. Assert: the
       row holds `vB`; facts.log holds ONE `memory_content` event for the name from that
       batch, with content `vB`; the digest has a `part-of` edge to BOTH `s-21` and `s-21b`
       (the union). Mutations: a position-based last-wins merge (round 11's
       `last_wins_by_name`) FAILS (the row holds `vA`); the newer entry's label only, no union,
       FAILS (no edge to `s-21b`).
    6. **Absent daemon, no queue line (round 12, m6).** With no daemon for the store,
       `rmx focus summarize --promote --timeout 5` exits 1 with its existing message (`daemon not
       running for <root> — \`focus summarize --promote\` writes durable memory through the
       daemon; start it …`), `hook_writes.queue.jsonl` does not exist (or its size is unchanged),
       and no `Store` is opened by the CLI process (a spy on `Store.__init__` in an in-process
       variant records none).
    7. **An append racing a rotate (round 12, m7).** A test seam in `drain` pauses after the
       rotate (`hook_writes.queue.jsonl` renamed to its segment) and after its read of that
       segment; while paused, the test appends one entry through a file object it OPENED on the
       queue path BEFORE the rename (the open-then-write gap of a lock-free appender), so the
       line lands in the rotated segment past the read. The seam releases and the batch commits.
       Assert: the segment is NOT unlinked in that tick (its size exceeds its committed
       offset); the next tick applies the late line and only then unlinks the segment; the
       late entry's row exists once. Mutation: unlink when the read-time offset commits (round
       11's text) FAILS (the late line's digest never lands).
    8. **The authoring time survives `rebuild --from-log` (round 13, s1).** On a throwaway
       store: a guarded write (`memory_add` with `updated_at = T`, content `v1`) through the
       daemon op; then the daemon is stopped and `rmx rebuild --from-log --yes` runs (the real
       CLI: it deletes the catalog and fragments and replays that store's facts.log into a
       FRESH catalog through `Store.rebuild_index_from_log`); a daemon is booted on the
       result. Assert on the fresh catalog: the row's `memory_content.updated_at ==
       T` exactly (not the replay's wall time). Then, through that daemon's queue, apply two queued
       entries for the name: one authored at `T - 1` (content `v0`) is skipped and counted
       `superseded`, one authored at `T + 1` (content `v2`) applies; the row holds `v2`. A
       second fixture writes two `memory_content` events for one name into facts.log whose
       append order is opposite to their `updated_at` order (`v-new` at `T + 5` first, then
       `v-old` at `T`): the rebuild leaves `v-new`. The same steps through
       `_apply_one_event` (catch-up replay of the two events onto a store) also leave `v-new`.
       A log written by `dump_catalog_to_log` (compaction) and rebuilt keeps `T` too.
       Mutations, each must FAIL: drop the field from the event (the fresh row carries the
       replay's time and `v0` applies); the replay paths not passing `ev.get("updated_at")`
       (same); the rebuild's first pass ordering by `ts` alone (the second fixture leaves
       `v-old`); `dump_catalog_to_log` not emitting the field (the compacted rebuild loses
       `T`).
    - **Mutations, each must FAIL:**
      - the synchronous call (HEAD's `focus_summarize` dialing `memory_add` with no `queue=`)
        → step 2 (exit 1 at ~5 s, "not confirmed");
      - the dial given the whole `--timeout` instead of `deadline - now - ENQUEUE_RESERVE_S`
        → step 2 (wall ≥ 5 s, `latency_ms` ≥ 5000);
      - `focus_summarize` keeping its own `daemon_status` probe before `_write_or_local` →
        step 2's in-process variant (two probes counted);
      - the unguarded apply (`add_memory` ignoring `updated_at`, or R11.3's apply not passing
        it) → step 5a (the row holds `vN`, a `vN` event follows `vN+1`) and step 3's
        one-event count;
      - the queued apply storing the APPLY time instead of the authoring time → step 5a's
        third sub-case (`v2` is skipped as older than `v1`'s apply time);
      - no `_request_snapshot()` after a committing registrant turn → step 3's replica read
        (the digest is absent from `memory get` until an unrelated write);
      - a queue line appended before the absent check (or `local=None` falling back to a
        Store) → step 6;
      - the subject filing done by a separate daemon call after the enqueue instead of riding in
        the entry → step 3 (no edge after release, or the hook blocks on `subject_upsert`);
      - `add_memory` left on its bare `con.commit()` inside `batch_transaction` (R11.3's
        precondition): an added case injects a fault after `add_memory` and before the offset
        write (AC-4's fault (a)) and asserts, before any resume, that NO digest row exists; with
        the bare commit the row is already committed while the offset and the edge are not, so
        the case FAILS;
      - a `merge_fn` that keeps every line instead of the last per key → an added case enqueues
        two lines for one name in one window (content `v1`, then `v2`): after the drain the row
        holds `v2` and facts.log holds ONE `memory_content` event for the name in that batch; the
        mutant applies both and logs two;
      - no boot adoption of `hook_writes` → step 4 (the entry is never applied);
      - a position-based last-wins `merge_fn` instead of `newest_by_ts` → step 5a's fourth
        sub-case (round 13, s2);
      - the `memory_content` event without `updated_at` → step 8 (round 13, s1).
    - Logs: `workflow/review-output/pytest-bounded-hook-writes.log`. {#ac-21}

## Files to modify {#files}

Added in revision round 7 (nb23-r7-1, nm23-r7-2), so the edits the round-6 text implied have an
owner. Not exhaustive for R1-R9's new modules; it names every EXISTING file 23.1 changes.

| file | change |
|---|---|
| `src/refmatrix/bounded.py` (new) | R1-R6's core, front-ends and tick registry; R11.1's `newest_by_ts` merge with the subject-label union (round 13, s2) |
| `src/refmatrix/duckdb_catalog.py` | `init_catalog` declares `queue_offsets`, `queue_counters`, `bounded_runs` (`CREATE TABLE IF NOT EXISTS`): the Store schema and the merge target's (R8.2, round 12, s-n2) |
| `src/refmatrix/store.py` | `add_memory(…, updated_at=None)`: the authoring-time guard (R11.3, round 12, s-n1); round 13 (s1): the `memory_content` event carries `updated_at` (in `add_memory`, `reclassify_memories`, `retag_memory`, and `dump_catalog_to_log`'s emit), `_apply_one_event` and `rebuild_index_from_log`'s memory-bodies pass pass `updated_at=ev.get("updated_at")`, and the rebuild's per-name winner is picked by `ev.get("updated_at", ts)`; `with_partition(create=)`; `batch_transaction`; the event buffer; `writer_lock` + `_require_writer_lock` at R1.6 item 3's sites, purge's three first-line checks included; `Store.close()`'s flush step no longer swallows `WriterLockNotHeld` and records other errors in `close_errors` (R1.6 item 4); `add_evidence_if_absent`; `fragment_flush_failures` |
| `src/refmatrix/daemon.py` | `_FairLock` owner + `held_by_current_thread`; `_install_writer_store(st, slot: str \| None)` sets `writer_lock` and is called by the 4 direct sites (round 11, s1); `_reopen_writer`'s `assert` → `WriterLockNotHeld`; `_do_close` under a bounded `_store_lock` acquire; the init slot rebind inside `with self._store_lock:`; `_compact_factslog_locked`; the boot `events_pending` check; `tick_registry` (with per-registrant `enabled()`, m4); `queue_status` / `queue_redrive` (daemon ops only, m5); learn re-based with the `_drain_learn_queue()` adapter; the `hook_writes` registrant and `_store_health`'s `hook_writes_pending` (R11); round 12: `_install_writer_store(st, None)` skips `_refresh_read_only_link()` (m2), `tick_registry.run()` requests a snapshot after a committing turn (m4), `_op_memory_add` passes `args.get("updated_at")` (s-n1), `_op_replica_merge` passes `writer_side=prev_writer` (s-n2) |
| `src/refmatrix/learn_queue.py`, `cli.py` | R9; `rmx learn status` / `rmx learn redrive` (CLI-only, no verb, no MCP tool; round 11, m5); R11's `focus_summarize` producer (round 12: deadline computed first, its own probe dropped, `local=None`, `queued:` + `QUEUED_WRITE_MSG` printed, m5/m6); the save-state renderer prints a queued result's note |
| `src/refmatrix/verbs.py` | `rmx learn redrive` added to `INTERNAL_CLI` (m5); `_write_or_local(…, queue=, local=None, deadline=)`; `ENQUEUE_RESERVE_S`, `MIN_DIAL_S`, `QUEUED_WRITE_MSG` beside `classify_transport_error` (which is unchanged; R11.4, round 12, m5/m6) |
| `src/refmatrix/handoff.py` | `_promote_digest` through `_write_or_local(…, queue="hook_writes", local=<its in-process closure>, deadline=…)`, partition from `discovery.resolve_partition(root)`, the queued result rendered (R11.2, R11.4, R11.5; round 12, m6) |
| `src/refmatrix/replica_merge.py` | `merge_slots(…, writer_side=)` carries `queue_offsets`, `queue_counters`, `bounded_runs` from the writer slot (R8, round 11, s2; `writer_side` round 12, s-n2); on top of bug-178's edits |
| `tests/lockhold.py` | `HoldRecorder.held_by_current_thread()`, one explicit pass-through (R1.6 item 1; nm23-r7-2). 23.2's other surface is unchanged |

## Test strategy {#test-strategy}

- Every test runs inside task 23.0's sandbox (d1a/d1b): redirected `$HOME`, global root and
  registry, injected store roots, the refuse guard on, children refused outside the tmp dir.
- In-process `Daemon(root)` + real `Store` on a short `mkdtemp` root (the `test_learn_queue.py`
  `_daemon_with_store` shape), built through 23.2's `recorded_daemon` so the recorder IS
  `_store_lock` from the first op; `daemon.ping` False.
- Faults (c) and (e) run in a spawned Python child that opens its own `Store` after the parent has
  closed its handle; the parent never forks while holding a DuckDB connection.
- Only AC-12 and AC-21 (round 12: its hook command, `memory get` and the absent-daemon case) run `rmx`, against a daemon on the sandbox's tmp socket.
- The 23.0 touches log gains 0 lines for this task's files.
- Logs: `workflow/review-output/pytest-bounded.log`.

## Revision (2026-10-14 decision log) {#rev-2026-10-14}

| finding / decision | answered at |
|---|---|
| 23 #b-1 (no partition rule across yields; bug-098) | [[#r1]] 1-2, [[#ac-3]] |
| 23 #b-2 (marker outside the transaction; AC kills at a boundary) | [[#r3]] 3-5, [[#ac-4]], [[#ac-5]] |
| 23 #b-3 (per-row writes invisible; no finalize) | [[#r2]] finalize, [[#ac-8]], [[#ac-9]]; 23.2 R3 |
| 23 #s-1 (N per hold vs learn's contract; four stop paths) | [[#r2]], [[#r9]] 1, [[#ac-7]] |
| 23 #s-2 (key-only coalesce) | [[#r3]] 1, [[#ac-2]] |
| 23 #s-3 (not queue-shaped consumers; tick registry; plan-21) | [[#r4]], [[#r5]], [[#r6]], [[#ac-11]]; plan [[plan-23-bounded-write-harness#consumers]] |
| 23 #s-4 (holds counted by the drain; `_FairLock`; 23.2 first) | [[#acceptance]] preamble, [[#ac-1]] |
| 23 #s-5 (bound is a warning) | [[#r2]] `hold_alarm_s` |
| 23 #s-6 (overflow has no route to `learn status`) | [[#r6]] 5-6, [[#ac-12]] |
| 23 #s-7 (kill / sandbox undefined) | [[#test-strategy]], [[#ac-4]] |
| 23 #m-3 (stale ONE-acquisition docstrings) | [[#r9]] 4, [[#ac-15]] |
| d2a (offset in the batch's DuckDB transaction) | [[#r1]] 3, [[#r3]] 4, [[#ac-4]] |
| #t8-amendments d2a (fragments; `replica_merge`; retained replay source) | [[#r7]], [[#r8]], [[#r4]] 2 and 4, [[#ac-13]], [[#ac-14]] |
| d2b (`bind` seam, Option A not folded in) | [[#r1]] 1 |
| d2d (bug-099 fixed by 23.1) | [[#r3]] 3, [[#ac-5]] |
| d4a + #t8-amendments d4a (non-consuming tail reader; tick registry; one budget) | [[#r4]], [[#r6]], [[#ac-10]], [[#ac-11]] |
| #t2-fixes (`bind` per batch inside the hold + two-partition AC; recorder + finalize; one event per hold, budget/shutdown/error/requeue; required `merge_fn`; real `_FairLock`; every batch released; overflow through a daemon op) | [[#r1]], [[#r2]], [[#r3]], [[#r6]], [[#ac-1]], [[#ac-3]] |
| decision-log #s-1 (exactly-once boundary, fragments, `replica_merge`, retention) | [[#r3]] 7, [[#r7]], [[#r8]], [[#r4]] |
| decision-log #s-3 (tail mode, tick registry, 23.3 on `bounded_steps`) | [[#r4]], [[#r5]], [[#r6]] |
| decision-log #m-3 (16.6 rides the overflow-dropping queue) | [[#r3]] 6 (counted, persisted, printed); 16.6's lower-bound reading is 16.6's |
| d1a/d1b (sandboxed tests) | [[#test-strategy]] |

## Revision round 2 (2026-10-14) {#rev-round-2}

| finding / decision | answered at |
|---|---|
| nb23-1 (fragment cache unbound; `with_partition` auto-creates) | [[#facts]], [[#r1]] 1 and 3, [[#ac-3]] (AC-3b, AC-3c) |
| d9a (bug-105 hotfixed now; 23.1 owns the contract going forward) | [[#r1]] 1 (mechanism (a) or (b); the live repair is the hotfix's) |
| nb23-2 (learn not idempotent), bug-106, #t9-fixes "learn evidence insert-if-absent" | [[#r3]] 5, [[#r9]] 1 and 5, [[#ac-16]] |
| nm23-1 (dead-letter retention, re-drive), #t9-fixes "dead-letter kept with a re-drive" | [[#r2]] `on_error`, [[#r6]] 7, [[#ac-17]] |
| nm23-4 (name the batch primitive; no silent nesting) | [[#r1]] 3, [[#ac-18]] |
| ns17-2 (17.1's names; per-hold seconds) | [[#r1]] 5 (`hold_s`), [[#r10-contract]], [[#ac-19]] |
| ns17-1 (daemon tick registry vs hub step registry) | [[#r10-contract]] (`Daemon.tick_registry` is daemon-only) |

## Revision round 3 (2026-10-14) {#rev-round-3}

Source: [[bsd-plan23-17-spec-rereview-r3-6091648]] and the bug-105 hotfix's audit remedies
(`4fb803b`, read read-only in the clone).

| finding / decision | answered at |
|---|---|
| nb23-r3-1 (hotfix adopted "unchanged" but leaks: binding-local guards, name in the key, merge under a dropped id; AC-3b blind) | [[#facts]] (round 3), [[#r1]] 1 (the five-point contract; "adopted, with AC-3d"), [[#r6]] 1, [[#r10-contract]], [[#ac-3]] AC-3d (i)-(v) with six mutations |
| ns23-r3-1 (rollback drops pre-batch dirty bits and un-dirties other bindings) | [[#r1]] 3 (step 1 pre-flush before `BEGIN`; exact drop), [[#ac-4]] (f) |
| ns23-r3-2 (`facts.log` events inside holds that roll back) | [[#facts]] (round 3), [[#r1]] 3 (step 5 post-commit buffer), [[#r3]] 7 (event log post-commit; residual stated), [[#r9]] 5, [[#ac-16]] AC-16b |
| nm23-r3-2 (repair described as "rebuilt from `entity_links`") | [[#facts]] (round 3), [[#r1]] 1 (union with manifest; d9a's wording corrected) |
| d9a (bug-105 hotfix now; 23.1 owns the contract) | [[#r1]] 1 item 5 (built on, or carried as the first commit) |
| d9k (ADR-0004 `#rule-no-delete`: manifest-backed derived cleanup) | [[#r1]] 1 (the repair's classification) |
| ns23-r3-3 (23.3 uses `add_evidence_if_absent`) | [[#r10-contract]] (`Store.add_evidence_if_absent` row); [[task-23.3-sync-between-file-yield#r8]] |

## Revision round 5 (2026-10-14) {#rev-round-5}

Source: [[bsd-plan23-17-spec-rereview-r4-878647c]], the user's writer-handle idea (its
`#writer-handle` section), and the shared round-5 rule that a spec adopting a hotfix depends on
the hotfix MERGED TO `master`, never on a sha list.

| finding / decision | answered at |
|---|---|
| nb23-r4-1 (contract described `4fb803b`; "clears again"; no lock rule; concept-alive undefined; cherry-pick fallback; unkillable AC-3d (iii) mutant) | header `Depends on:` (hotfix merged to `master`), [[#facts]] round 5, [[#r1]] 1 items 4-7, [[#r10-contract]] (`repair_fragments(id_map=)`), [[#ac-3]] AC-3d (the merged suite as cases (ii)-(ix); mutations reassigned; the (iii) no-pre-flush mutant dropped, replaced by (ix)) |
| nb23-r3-1 (partial in r4: the spec trailed the code) | the nb23-r4-1 row: the contract now follows the merged code, not a sha |
| ns23-r4-1 (counting `apply` dirties no fragment; fresh-Store check tautological; rollback drop undefined; AC-18 claim) | [[#r1]] 3 ("How the drop is done": `_clear_fragment_caches()`), [[#ac-4]] (linking `apply`; same-process check after one more link and flush), [[#ac-18]] |
| ns23-r4-2 (at-most-once event residual closed only by a never-forced compaction) | [[#facts]] round 5 (size gate + floor), [[#r3]] 4 (`events_pending` column) and 7 (flag set in the transaction, cleared after the append, boot-time forced compaction), [[#r8]], [[#ac-16]] AC-16b second case (plain restart; two new mutations) |
| nm23-r4-1 (AC-3d (v) allow-list fails on the merged code) | [[#facts]] round 5 (decisions vs mentions), [[#ac-3]] AC-3d (v) (search for a decision, not a mention) |
| nm23-r4-2 item 1 (slot offsets have no reader) | [[#facts]] round 3 note + round 5, [[#r3]] 7 |
| writer-handle idea (held-lock assert; non-harness writers) | [[#r1-6-proposed]] (PROPOSED: `_FairLock` owner, `Store.writer_lock`, `WriterLockNotHeld` at five methods + the rebind sites, WARN-mode census first), [[#ac-20]] (PROPOSED). Needs the user. |

## Revision round 6 (2026-10-15) {#rev-round-6}

Source: [[bsd-plan23-17-spec-rereview-r6-0e77da3]] and [[plan-review-2026-10-14#t12-approvals]]
(d9ao), with d9ag (R1.6 ADOPTED as written) and d9aj (older revision tables keep PROPOSED as
history; only live labels change) applied. Code facts re-read at HEAD `3d3c798`. The round-5
table above is unchanged history.

| finding / decision | answered at |
|---|---|
| ns23-r6-1 (R1.6 / AC-20 still PROPOSED, with a removal clause, after d9ag) | header status, [[#r1]] 1 item 5, [[#r1-6-proposed]] ("ADOPTED (d9ag)"; the "if the user declines" sentence deleted), [[#ac-20]] ("(removed if the user declines)" deleted); plan [[plan-23-bounded-write-harness#open-after-revision]] 7 SETTLED |
| ns23-r6-2 (`writer_lock` set at one of 8 writer-Store sites; captured lock goes stale; bug-110 scope) | [[#facts]] round 6 (the 8 sites), [[#r1-6-proposed]] item 2 (`writer_lock` a callable; ONE installer `Daemon._install_writer_store`; AST rule) and item 5 (thread lock only; DuckDB `fcntl` lock is `_copy_out_of_process`'s rule), [[#ac-20]] (reopen case at `:2924` / `:2888`, AST case, replaced-lock case; three new mutations) |
| ns23-r6-3 (R8 / AC-13 on a `replica_merge` bug-113 breaks), d9ao option (b) | header (`Not gated on bug-113`), [[#facts]] round 6, [[#r8]] RETIRED (reason; frozen-slot census is a separate d9ao item; bug-113 not a dependency), [[#ac-13]] RETIRED |
| nm23-r6-1 (hotfix moved: d9ae fence, fifth test file, bug-111's links gate and direct purge rebind; item 7 correction not done) | [[#facts]] round 6, [[#r1]] 1 items 5 and 7 (correction pass) and the repair bullet, [[#r1-6-proposed]] (merge dropped from the live-writer list; `_clear_purged_bits` added to item 3), [[#r6]] 1 (`_periodic_flush` kept), [[#acceptance]] preamble (alive-links oracle), [[#ac-3]] (AC-3b dangling fixture row; AC-3d five files, case (x)), [[#ac-4]], [[#ac-16]], [[#ac-20]] (`purge_entity` case; the fenced-merge mutant dropped) |
| nm23-r6-2 (boot compaction "in the same hold" vs the non-re-entrant lock) | [[#facts]] round 6, [[#r3]] 7 step 3 (`_compact_factslog_locked()` factored out; read, compact and clear in ONE hold), [[#ac-16]] AC-16b (self-deadlock mutation) |


## Revision round 7 (2026-10-15) {#rev-round-7}

Source: [[bsd-plan23-17-spec-rereview-r7-331b414]]. Code facts re-read at HEAD `77ac38f`
(`src/` unchanged since `0e77da3`). d9az (plan-23 owns the non-harness `_store_lock` holders and
the heartbeat's coupling to the cli pool) is answered by a NEW task,
[[task-23.5-read-path-and-holder-bounds]], not here: 23.1 stays the harness. The round-6 table
above is unchanged history.

| finding / decision | answered at |
|---|---|
| nb23-r7-1 (the "named safe" census route; the check raises inside `Store.close()`'s bare `except` at shutdown and inside the init rebind's `try`) | [[#facts]] round 7, [[#r1-6-proposed]] item 4 (route withdrawn; every site moved under the lock; `_do_close` under a bounded acquire with a logged dirty count on timeout; the init rebind in `with self._store_lock:` with `close()` in a `finally`; `Store.close()` re-raises `WriterLockNotHeld` after closing and records other flush errors), [[#ac-20]] (shutdown case, its lock-held variant, init-rebind case, second census run with zero sites; three mutations), [[#files]] |
| ns23-r7-1 (purge's check fires after its Lance delete; the AC cannot see Lance) | [[#facts]] round 7, [[#r1-6-proposed]] item 3 (first-line checks in `purge_entity`, `_bulk_purge_ids`, `purge_path`; the rebind check kept), [[#ac-20]] (purge case ×3 entry points asserts the Lance `version`, the vector and `vectors_updated_at`; mutation "check only at the rebind") |
| nm23-r7-1 (the AST rule matches only `x.store = Store(…)`) | [[#facts]] round 7 (the `AnnAssign` at `daemon.py:728`; `cli.py`'s in-process sites out of scope), [[#r1-6-proposed]] item 2 (any assignment form, any value; one exemption by location and shape), [[#ac-20]] (AST case; mutation: the two-statement form at `:5557`) |
| nm23-r7-2 (`HoldRecorder`'s approved surface lacks `held_by_current_thread`) | [[#facts]] round 7, [[#r1-6-proposed]] item 1 (23.1 adds one explicit pass-through in `tests/lockhold.py`; 23.2's approved spec is not reopened), [[#files]], [[#ac-20]] (mutation) |
| nm23-r7-3 (AC-3b's dangling fixture row is alive by its `concepts` row) | [[#facts]] round 7, [[#ac-3]] AC-3b (delete the concept from `concepts` AND `entities`) |
| ns-x-r7-1 (19.2 R6/AC-10 and 16.6 R1c still build on `replica_merge` after d9ao) | not owned here: plans 19 and 16 own it ([[bsd-plan23-17-spec-rereview-r7-331b414#ns-x-r7-1]]). 23.1's side is unchanged: [[#r8]] stays RETIRED and names no consumer rule as live |
| d9az (non-harness holders; heartbeat coupling) | [[task-23.5-read-path-and-holder-bounds]]; plan [[plan-23-bounded-write-harness#scope-d9az]] |

## Revision round 8 (2026-10-15) {#rev-round-8}

Source: [[bsd-plan23-17-spec-rereview-r8-23ad703]]. Code facts re-read at HEAD `23ad703`
(0.78.3). The round-7 table above is unchanged history; d9bn's read-path rulings are 23.5's
([[task-23.5-read-path-and-holder-bounds#rev-round-8]]), not this task's.

| finding / decision | answered at |
|---|---|
| ns23-r8-4 (AC-20's shutdown case passes on the pre-existing `_final_flush`; the "close() swallows" mutation is exercised by neither case) | [[#facts]] round 8 (`_final_flush` named; round 7's impact claim corrected), [[#ac-20]] (shutdown case asserts the mechanism: a `flush_fragments` spy reads `("rmxd-close", True)`; a Store-level case: `close()` from a thread without the lock raises `WriterLockNotHeld`, `_conn is None`, the row unchanged; two round-8 mutations, swallow and re-raise-before-close; "bit missing" dropped as a stated failure) |
| nm23-r8-4 (line drift `77ac38f` → `23ad703`; AC-20 cites the `:5557` site by number) | [[#facts]] round 8 (the HEAD line map), [[#r1-6-proposed]] item 4 (`_do_close`, the init rebind cited by symbol), [[#ac-20]] (the replica-merge site named by symbol; the bootstrap sites' HEAD lines) |

rel: derives-from -> [[bsd-plan23-17-spec-rereview-r8-23ad703#ns23-r8-4]]
rel: derives-from -> [[bsd-plan23-17-spec-rereview-r8-23ad703#nm23-r8-4]]

## Revision round 10 (2026-10-15) {#rev-round-10}

Source: [[bsd-plan23-17-spec-diffcheck-r10-0dc2da3#nm23-r10-5]] (pointer finding against 23.1;
23.1 READY, unchanged design). The round-8 table above is unchanged history.

| finding | answered at |
|---|---|
| nm23-r10-5 (R1.6 item 1 and its mutation still state the old owner order: the woken waiter sets `_owner` after `ev.wait`) | [[#r1-6-proposed]] item 1 (set by the fast path in `acquire` and by `_pass_or_release_locked` under `_mu` to the chosen waiter's ident before `ev.set()`; the woken waiter does not write it), [[#ac-20]] (mutation: "`_owner` not set at hand-off in `_pass_or_release_locked`"); matches [[task-23.5-read-path-and-holder-bounds#r4]] |

rel: derives-from -> [[bsd-plan23-17-spec-diffcheck-r10-0dc2da3#nm23-r10-5]]
rel: derives-from -> [[task-23.5-read-path-and-holder-bounds#r4]] {sync: "owner order"}

## Revision round 11 (2026-11-09) {#rev-round-11}

Source: [[bsd-plan23-1-2-freshness-9bcf464]], the pre-implementation freshness review at
`9bcf464` (DIRTY 2B/3S/6M), run because [[finished-pop-rewrites#goal-2026-11-09]] pulled 23.1 forward
to close bug-177. Code facts re-read at `9901589` (`src/` identical to `9bcf464`) and, read-only,
in the 3.7 clone (`d093f65`) and the bug-178 clone (`d13c4d7`). No user decision remained: the
report's decisions are adopted as the user would decide them (the registry already said "enqueue
and return"; b2 follows "measure before naming the mechanism"). Round 9 was 23.5's; this spec's
last round was 10. The round-10 table above is unchanged history.

| finding | answered at | rationale |
|---|---|---|
| b1 (bug-177 routed to 23.1; no requirement covers it) | header (Depends on / Blocks), [[#facts]] round 11, [[#r6]] 4, [[#r10-contract]] (`hook_writes` row), [[#r11]], [[#ac-21]], [[#files]]; plan [[plan-23-bounded-write-harness#consumers]] | the write is never dropped, so what is lost is the confirmation and the filing; a queue entry carrying both, drained exactly once, removes the hook's wait without a second write path |
| b2 (the scan-prompt half has no owner) | [[#non-goals]] (bug-182) | scan-prompt reads the replica and `--timeout` bounds only the rerank: not a writer-lock wait, so no 23.x task owns it |
| s1 (R1.6's installer contract and AC-20 describe pre-0.79.0 code) | [[#facts]] round 11, [[#r1-6-proposed]] item 2, [[#ac-20]] (reopen case by symbol, calling-thread case, four-site mutation), [[#files]] | HEAD's `_install_writer_store(st, slot)` is the one installer; the `assert … locked()` is stripped by `-O` and proves only that some thread holds the lock |
| s2 (R8's retirement premise is gone; queue tables fall into bug-124) | header, [[#facts]] round 11, [[#r8]], [[#ac-13]], [[#files]] | "never loses": one live merge would zero every offset and counter |
| m1 (line drift) | [[#facts]] round 11 (symbol-only rule; earlier rounds' numbers are history at their sha), [[#r1-6-proposed]] items 2-5, [[#r6]] 1, [[#r8]], [[#ac-20]], [[#non-goals]] | cite `file::symbol`; a number only as "at <sha>" |
| m4 (learn-off gate and old return shape unstated) | [[#facts]] round 11, [[#r6]] 1 (`enabled()`), [[#r9]] 3 (the adapter), [[#ac-11]] | R9.3's "passes unchanged" needs both |
| m5 (23.1's verbs vs 3.7's classification) | [[#r6]] 7, [[#r10-contract]], [[#files]] | follow deferral row 47: internal surfaces are CLI-only |
| m6 (plan-26 touches the paths a bug-177 queue drains) | header, [[#r1-6-proposed]] item 4 (the bridge's transaction in the census), [[#r11]] 3 (`_maybe_commit` precondition), [[#merge-order]] (order; `memory_compile` apply named as a long holder) | 3.7 → bug-178 → plan-26 → 23.2 → 23.1 |
| s3, m2, m3 | 23.2's [[task-23.2-lock-hold-fixture#rev-round-2]] | 23.2's findings |

rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#b1]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#b2]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#s1]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#s2]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#m1]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#m4]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#m5]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-9bcf464#m6]]
rel: depends-on -> [[task-3.7-verb-it-backlog]]
rel: depends-on -> [[task-26.2-bridge-move-safety#impl-notes-r6]]
rel: related-to -> [[task-bug178-bulk-write-helper]]
rel: implements -> [[finished-pop-rewrites#goal-2026-11-09]]

## Revision round 12 (2026-11-09) {#rev-round-12}

Source: [[bsd-plan23-1-2-freshness-confirm-1c0b66a]], the focused confirm of round 11's fold at
`1c0b66a` (DIRTY 1B/2S/7M; all 11 prior findings closed in text). Code facts re-read at HEAD
`77c9f04` (`src/` unchanged since `9bcf464`) and, read-only, in the 3.7 clone (`e4faf32`) and the
bug-178 clone (`ae7c0c7`). No user decision remained: the report's fixes are adopted as the user
would decide them, and each choice the report left open is decided below with its reason. Every
finding is folded, so the status is BUILD-READY. The round-11 table above is unchanged history.

| finding | answered at | rationale |
|---|---|---|
| b-n1 (the `memory_compile` apply's bounding deferred to a 23.5 revision that did not exist) | [[#merge-order]] (holder census addition points at the owner), [[#non-goals]]; [[task-23.5-read-path-and-holder-bounds#r9-compile-apply]] and [[task-23.5-read-path-and-holder-bounds#ac-9]]; plan [[plan-23-bounded-write-harness#consumers]] | 23.5 owns the non-harness holders, so the apply is a NAMED HOLDER there with a pre-registered `max_writes_per_hold` AC; not `bounded_steps`, because a step boundary between prune and re-file publishes an unfiled subject graph to the snapshot |
| s-n1 (a queued older digest can overwrite a newer synchronous promote) | [[#facts]] round 12, [[#r11]] 2 (`ts`) and 3 (the guard in `Store.add_memory(updated_at=)`; both producers stamp the authoring time), [[#ac-21]] steps 3 and 5a, mutations, [[#files]] | compare AUTHORING times, in one method both paths call: an apply-time comparison skips a newer queued entry drained a window later, and lets a dispatcher-held dial overwrite a newer queued one |
| s-n2 (R8.2 forbade the one place the queue tables must be declared) | [[#facts]] round 12, [[#r8]] 1 (`writer_side`) and 2 (DDL in `init_catalog`; the false premise struck), [[#ac-13]] (A-writer and B-writer runs; two mutations), [[#files]] (`duckdb_catalog.py`) | `init_catalog` is both the Store schema and the merge target's; only `_op_replica_merge` knows the writer, so it says |
| m1 (23.2's census and error text) | [[task-23.2-lock-hold-fixture#rev-round-3]] | 23.2's finding |
| m2 (`_install_writer_store(st, None)` and the link refresh) | [[#facts]] round 12, [[#r1-6-proposed]] item 2 (`None` skips the refresh; decided), [[#ac-20]] (spy case; mutation), [[#files]] | at both `None` sites the writer is on the legacy file, so a refresh would point readers by a marker the writer is not on; the end-of-init refresh already covers both |
| m3 (bug-182 not in the goal queue) | [[finished-pop-rewrites#goal-2026-11-09]] (item 6 names bug-182 as part of bug-177's original scope) | the row's claim is made true, not dropped: bug-182 is the half of bug-177's scope R11 does not cover ([[#non-goals]]) |
| m4 (the queued apply never requests a snapshot) | [[#facts]] round 12, [[#r6]] 1 (one call in `tick_registry.run()` after a committing turn), [[#r11]] 3, [[#ac-21]] step 3 (replica read), mutation | one place, so learn and `hook_writes` both get it and no future registrant can forget it |
| m5 (the queued path's budget not derived) | [[#facts]] round 12, [[#r11]] 4 (`deadline=`; `ENQUEUE_RESERVE_S`, `MIN_DIAL_S`; one probe), [[#ac-21]] step 2 (`cli.log` `latency_ms < 5000`, wall < 5 s, one probe counted), mutations | the deadline `focus_summarize` already computes, moved before the probe, is the budget; `_write_or_local`'s probe is the only one |
| m6 (producer details) | [[#facts]] round 12, [[#r11]] 2 (ONE resolver: `discovery.resolve_partition`), 4 (`local=None` for the hook, the existing closure for save-state; `QUEUED_WRITE_MSG` beside the classifier, not in it), 5 (save-state relabelled user-run and queued on its own grounds; `memory add` sync because its caller waits for an id), [[#r10-contract]], [[#ac-21]] steps 2 and 6, [[#files]] | `store_name` is the resolver's last fallback and splits the key on a marked store; `resolve_partition` is 3.7's one lock-free resolver |
| m7 (rotate/append race loses a `hook_writes` line) | [[#r3]] 3 (unlink only when committed offset == size at unlink time, never in the rotating tick), [[#ac-21]] step 7, mutation | a lost learn line was tolerable; a lost hook line is a digest and a filing |

rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#b-n1]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#n1]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#n2]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m2]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m3]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m4]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m5]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m6]]
rel: derives-from -> [[bsd-plan23-1-2-freshness-confirm-1c0b66a#m7]]
rel: related-to -> [[task-23.5-read-path-and-holder-bounds#r9-compile-apply]] {owner: "memory_compile apply bound"}

## Revision round 13 (2026-11-09) {#rev-round-13}

Source: [[bsd-plan23-fold-additions-a9147d5]], the narrow confirm of what round 12 added (DIRTY
0B/3S/3M). Code facts re-read at HEAD `5c7d6bf` (`src/` unchanged since `77c9f04`). No user
decision remained: the report's fixes are adopted, and the one choice it left open (whether to
union the subject labels) is decided below with its reason. s1 and s2 were the two findings that
held 23.1 back; with both folded the status is BUILD-READY. The round-12 table above is unchanged
history.

| finding | answered at | rationale |
|---|---|---|
| s1 (the authoring time does not survive facts.log replay) | [[#facts]] round 13, [[#r11]] 3 item 3 ((a) the event carries `updated_at`, incl. the two re-log sites and `dump_catalog_to_log`; (b) `_apply_one_event` and the rebuild's memory-bodies pass pass `ev.get("updated_at")`; (c) the rebuild's winner ordered by it, legacy events by `ts`), [[#ac-21]] step 8 and its mutations, [[#files]], [[#merge-order]]; cross-plan note in [[task-26.2-bridge-move-safety#rev-round-6]] | the guard compares stored times, so the stored time is state replay must reproduce; otherwise a rebuild turns every queued entry into `superseded` and loses an undrained digest |
| s2 (`last_wins_by_name` orders by arrival) | [[#r11]] 1 (`newest_by_ts`, tie to the later line; subject labels unioned, decided), [[#r11]] 3 (apply files under every label), [[#r10-contract]], [[#ac-21]] step 5a fourth sub-case, mutations, [[#files]]; plan [[plan-23-bounded-write-harness#consumers]] | a line's position is its append time, which lags `ts` by up to ~29 s on the save-state path; the merge must order the way the guard does. Union: the synchronous path files both labels today, and a bit is order-free |
| s3 (23.5 R9 / AC-9 bound the op 26.6 replaces) | [[task-23.5-read-path-and-holder-bounds#rev-round-12]]; [[#merge-order]] (the census pointer names the hold, incl. 26.6's `memory_compile`) | 23.5's finding |
| m1 (AC-9's K clause is a ratchet) | [[task-23.5-read-path-and-holder-bounds#rev-round-12]] | 23.5's finding |
| m2 (the wall-clock residual unstated) | [[#r11]] 2 (why a wall clock; the backward-NTP-step residual) | the queue and the row outlive the process and the boot; a skipped turn is re-promoted by the next |
| m3 (round 12's m2 rationale overstated) | [[#r1-6-proposed]] item 2 (stale-slot risk only on a never-snapshotted store; the slotted sites, incl. `_bootstrap_rotation_if_needed`'s reopen, gain a harmless refresh), [[#facts]] round 13, [[#ac-20]] (the spy's two fixtures: rebind vs. bootstrap as the recorded caller) | the decision stands; its reason and its test fixture are stated exactly |

rel: derives-from -> [[bsd-plan23-fold-additions-a9147d5]]
rel: derives-from -> [[bsd-plan23-fold-additions-a9147d5#s1]]
rel: derives-from -> [[bsd-plan23-fold-additions-a9147d5#s2]]
rel: derives-from -> [[bsd-plan23-fold-additions-a9147d5#m2]]
rel: derives-from -> [[bsd-plan23-fold-additions-a9147d5#m3]]
rel: related-to -> [[task-26.2-bridge-move-safety#rev-round-6]] {owner: "legacy-row event carries updated_at"}

## Revision round 14 (2026-11-09) {#rev-round-14}

Source: [[bsd-plan23-3-5-freshness-62a2465]] (the 23.3 + 23.5 freshness review, DIRTY 1B/2S/4M).
None of its findings is 23.1's. Two edits here follow from b1. No requirement or AC changed, so
23.1 stays BUILD-READY. The round-13 table above is unchanged history.

| finding | answered at | rationale |
|---|---|---|
| b1 (attribution: the holder was the GMD re-ingest; the agent `sync` runs waited) | [[#facts]] round-11 note (corrected in `2a4448b`) | the earlier note named the waiter; bug-185 names the holder |
| b1 / order (the bulk GMD task lands after plan-26) | [[#merge-order]] (bug-185 as step 4; 23.3 ∥ 23.5 as step 7) | one build order across plan-23 ([[plan-23-bounded-write-harness#merge-order]]) |

rel: derives-from -> [[bsd-plan23-3-5-freshness-62a2465]]
rel: derives-from -> [[bsd-plan23-3-5-freshness-62a2465#b1]]

## Revision round 15 (2026-11-13) {#rev-round-15}

Source: [[plan-review-2026-11-13#lead]] L1, L3, L4 (contra-c Cc-2, Cc-1, Cc-7). Only
[[#merge-order]] changed; no requirement, AC or file changed. 23.1's own Depends-on line already
named the narrow gate ("plan-26 task 26.2 MERGED"), which L4 adopts for the build order.

rel: derives-from -> [[plan-review-2026-11-13#lead]]

| finding | answered at |
|---|---|
| L4 / Cc-7 ("plan-26 merged" read literally blocks 23.x until 26.9) | [[#merge-order]] item 3 |
| L3 / Cc-1 (bug-185 follows bug-216) | [[#merge-order]] item 4 |
| L1 / Cc-2 (23.5 R9 needs the 26.6 R3 residual) | [[#merge-order]] item 7; [[task-23.5-read-path-and-holder-bounds#rev-round-14]] |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t4 r3 MEH-only (0B/0S/4M) and r4-lite MEH-only (0B/0S/1M, the lead's bug-216 order edge), L62 | `workflow/bullshit/2026-11-14-0045-spec-t4-r3-e591c60.md`, `workflow/bullshit/2026-11-14-0055-spec-t4-r4-lite-ff44120.md` (over `spec-wave-t4` up to `ff44120`; `6a87bfb` finishes M2 wording only) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t4-r4-lite-ff44120]]
