---
gmd: "0.1"
id: 586-green
title: "bug-586 GREEN summary: home partition, every writer hold through _daemon_bind, the yield hands over bound to home"
tags: [implementation-summary, green, class-fix, daemon, partition, binding, bug-586]
metadata:
  node_type: implementation-summary
  kind: "class fix GREEN"
  status: green-complete
  created: 2026-12-06
---

# bug-586 GREEN summary {#root}

rel: implements -> [[agent-brief-green-586]]
rel: implements -> [[task-bug586-write-ops-bind-partition#rule]]
rel: depends-on -> [[586-red-notes]]
rel: related-to -> [[bug_registry]]

- **kind:** class fix GREEN (L516, L522).
- **Branch:** `green-586`; base `45893e6f` (red-586's head; brief `7b167ca0`); fix commit
  `fc835add`. RED's tests are unchanged: `git diff --quiet 45893e6f HEAD --
  tests/test_ingest_partition_yield_race.py tests/held_writer.py` exits 0. {#lead}

## Orient {#orient}

- Memory recall ("bug-098 writer partition binding yield"): `project_bug098_writer_partition_race`
  (whoever holds the lock owns the binding; sweep every way the binding can change),
  `project_bug105_fragment_cache_partition` (the fragment cache is keyed on the binding, so a
  rebind switches caches; `flush_fragments` writes each binding under its own id).
- Context, read in the clone: `_partition_keeping_yield` (restored name and id after the
  reacquire, released with the job's binding installed, never touched the vector store),
  `with_partition` (moved name, id and `_vs` by hand), `_op_part_ctx` (bound only when the call
  named a partition), `_writer_lock` (the bounded wait `_daemon_bind` keeps).
- Registry, Family `daemon-concurrency`, "binding": bug-098 (fixed 0.77.1), bug-586 (this),
  bug-595 (a live rename of a bound partition, out of scope, L522 q7), bug-509 (an unbound
  `top_concepts` read: its writer branch now binds home). {#orient-body}

## What changed {#changes}

- **`store.py`.** `Binding(name, id, vectors=None)`, a frozen value. `Store.home_partition`
  (fixed at `__init__`; `rename_partition` moves it when it renames home, and drops the bound
  vector handle of a renamed binding). `binding()`, `rebind(b)`, `home_binding()`, and
  `_resolve_binding(name)` (looks the row up first; creates it only when missing on a
  read-write Store; -1 on a read-only one). `with_partition` saves and restores through
  `binding()` / `rebind()`. `resolve_bound_id_readonly()` is the read-only open's id rule,
  shared by `_connect` and the daemon's mirror. `partition_name` stays a read property (lead
  ruling 2). {#store}
- **`daemon.py`.** `_daemon_bind(d, partition=None, *, wait_s=None)`: takes `_store_lock`
  (`with` for an unbounded wait, so lock fakes with only `__enter__` keep working; a bounded
  wait that expires raises `LookupError`), resolves `d._st()` inside the hold, enters
  `with_partition(partition or st.home_partition)`, yields the Store; unbinds, then releases.
  R3 in `_partition_keeping_yield`: save the holder's binding, install home, release; sleep and
  `between` in a `try`, the reacquire and the reinstall in its `finally` (a raising `between`
  no longer leaves the lock unheld for the outer release); a writer swapped meanwhile gets the
  holder's name and id without the old Store's vector handle. Every D default reads
  `home_partition` (21 sites, plus `_store_health`'s own partition, `_open_read_store(None)`,
  the mirror's build, `partition_audit`'s active, `partition_drop`'s refusal,
  `partition_list`'s `daemon_partition`). `_op_part_ctx` and `_writer_lock` are removed;
  `_read_with_fallback` and the mirror go through the Store API (`binding()`, `rebind(Binding(
  partition, id))`). `_concept_id_by_name` / `_entity_id_by_name` take the partition name for
  their error instead of reading it off the Store; `_op_embed_locked` reads the public
  `partition_id`. {#daemon}
- **Docs.** `docs/ARCHITECTURE.md` `#daemon-concurrency-layer` gains `### Partition binding
  {#partition-binding}` (R1-R3, the guard). bug-586's Fix and Guard cells name R1-R3 and T1-T3.
  No CLI, hook or wire change. {#docs}

## Census of holds (D1, SA-3) {#census}

70 functions now hold `_store_lock` only through `_daemon_bind` (AST count on `fc835add`):
the Daemon ticks `_drain_learn_queue`, `_start_index_repair_tick`, `_compact_factslog_if_needed`,
`_prune_idempotency`, `_snapshot_catalog`, `_sync_watch_batch`; the U ops `flush_queue`,
`flush_queue_async`, `sync_files`, `sync_since`, `ingest_path`, `learn_from_grep`, `context`'s
grep-learn, `prune_noise`, `vacuum`, `grep_indexed`, `top_concepts`; the C ops `upsert_entity`,
`add_concept`, `link`, `unlink`, `link_canon`, `save_query`, `stats`; the D ops `set_flag`,
`forget`, `untrack`, `clear_tracked_stamps`, `derive_stamp`, `derive_status`, `derive_history`,
`compile_pairs`, `coref_link`, `denotes_link`, `prestage_hashes`, `embed` (`_op_embed_locked`),
`embed_gc`, `promote_edges`, `pagerank`, `query`, every memory and subject write, `memory_compile`,
`memory_brief`, `memory_recall`, `_bridge_index_graph`; the E op `derive_unstamp`; the Y bodies
`_op_ingest_path` and `_run_ingest_gmd_body`; the K ops `checkpoint`, `add_linkage_type`,
`merge_verb_aliases`, `rebuild_index`, `repair_entities`, `repair_fragments`, `partition_add`,
`partition_rename`, `partition_merge` (dry run), `partition_audit`, `partition_drop`,
`partition_list`, `replica_audit`, `replica_merge`; and `_read_with_fallback` (was `_writer_lock`).
Binding attribute accesses in `daemon.py`: 50 at RED's head, 0 now. {#census-body}

**Exempt, with the reason each holds** (T3's `_HOLD_EXEMPT`, unchanged): {#exempt}

| site | reason |
|---|---|
| `Daemon.__init__` | store open: creates the lock |
| `Daemon._reopen_writer` | store swap (asserts the caller holds the lock) |
| `Daemon._run_pending_repair` | store open: boot repair before anything is served |
| `Daemon._bootstrap_rotation_if_needed` | store open: slot bootstrap |
| `Daemon._final_flush` | store close |
| `Daemon._drain_hook_writes` | hands the lock to `hook_writes.drain`, which binds each entry with `with_partition` (read: `hook_writes.py` ~317) |
| `Daemon._start_periodic_flush` | `flush_fragments` writes each binding's bits under its own id and restores the caller's |
| `_op_ann_search` | hands the lock to `recall.ann_search`, which embeds and reranks outside it; see issue 1 |

## Mutants (spec `#mutants`) {#mutants}

| mutant | killed by |
|---|---|
| the yield installs home but never reinstalls the holder's binding | T1 (every case: `_assert_cards_in_sessions`, the card rows land in `p586`) and T2's card check |
| `_daemon_bind` binds the inherited binding when `partition` is None (MB) | none: equivalent under R3 (L525). Corrected 2026-12-06 (bsd-0930 `#b2`, bug-598): this row said T1's U cases kill it, with no log and no E line, and MB survived them. R3 leaves the writer bound to home whenever the lock is free, so binding the inherited binding binds home. The one state that told them apart, a writer swapped inside a yield (bsd-0930 `#s2`), is refused (`_writer_swap_refusal`, green-0930r) |
| one default left on `_partition_name` | T3 `binding-access`; T1 too when it is `derive_stamp` or `forget` (read before the lock) |
| the yield swaps name and id but not the vector store | no test (spec): `Store.vector_store` raises `ValueError` on the mismatch. Moot here: the yield moves the whole `Binding` through `rebind()` |

{#mutants-body}

## Tests {#tests}

One run, `scripts/lane-local.sh` slot `rmxtest4` at `fc835add` (the mini was unreachable:
`mini-lane: mini unreachable — DID NOT RUN`), log `workflow/review-output/green-586-r1.log`:
**273 passed in 84.98s, exit 0**, no failure, skip or xfail. Files: RED's
`tests/test_ingest_partition_yield_race.py` (T1 x10, T2, T3 x5, and the older bug-098 tests in
it), and the existing tests over the binding code changed here: `test_read_path_partition_and_budget.py`,
`test_store_health_probe.py`, `test_partitions.py`, `test_partition_audit.py`,
`test_fragment_partition_scope.py`, `test_fragment_repair_audit.py`, `test_derive_stamp.py`,
`test_ingest_concurrency.py`, `test_learn_queue.py`, `test_embed_partition_routing.py`,
`test_memory.py`, `test_brief_surfaces.py`, and the node
`test_verb_actions.py::test_ann_search_resolves_the_store_inside_the_lock` (issue 1). No test
file was changed. GMD gate (`./scripts/lint-gmd.sh` with `RMX_DEV_PYTHON` set to the dev
venv): 0 errors, 0 warnings. {#tests-body}

## Issues for the lead {#issues}

1. **`_op_ann_search` passes `args.partition`, not `args.partition or home`.** The spec's R2
   says the exempt site passes `args.partition or home`. Reading home there would touch the
   Store before `recall.ann_search` takes the lock, which `test_verb_actions.py::
   test_ann_search_resolves_the_store_inside_the_lock` forbids (its sentinel store raises on any
   attribute read outside the lock; remedy r1 R-RM1). With no partition the read is still home's:
   `Store.ann_search(partition=None)` reads the bound partition, and under R2 and R3 the writer is
   bound to home whenever the lock is free. A comment at the call says so. Making it explicit
   needs `recall.ann_search` to resolve the default inside its lock (a one-line change in
   `recall.py`, outside `#files`); not done without a ruling. {#i1}
2. **`_resolve_binding` looks the row up before inserting it.** `with_partition` used to run
   `INSERT OR IGNORE` and `commit()` on every call; the yield now resolves home on every unit,
   so the lookup comes first and the insert runs only for a missing row. `commit()` is a no-op
   on the DuckDB wrapper, so nothing else changes. {#i2}

## Self-audit {#self-audit}

- **SA-1 (ran it for real).** RED's T1 and T2 run a real daemon child (`HeldWriterDaemon`),
  the real session-ingest job and real ops over the socket, run at `fc835add` on the lane
  (`#tests`). The T3 checker was also run over the edited `daemon.py` before the commit:
  `{'holds': [], 'stale': [], 'access': [], 'calls': []}`.
- **SA-8 (nothing handed off on paper).** Not built here, each with its owner: the live cleanup
  of the leaked rows (spec `#cleanup`, the lead, after 0.93.0's deploy); a live rename of a
  bound partition (bug-595, L522 q7); `create=False` and per-op handles (23.1, 23.4); issue 1
  above (a ruling).
- **SA-10 (the test can fail for the reason it names).** RED saw each T1 case, T2 and T3
  fail at `a6a7e742` by the E line that names the defect (`586-red-notes#tests-table`); the
  three planted T3 cases pass, so the checker can fire. GREEN changed no test.

{#self-audit-body}
