---
gmd: "0.1"
id: task-bug586-write-ops-bind-partition
title: "Task bug-586: every writer-lock hold binds its partition, and a yield hands the lock over bound to home"
tags: [task, class-fix, daemon, partition, binding, sessions, bug-586, bug-098]
metadata:
  node_type: task
  status: approved
  kind: class-fix
  pop_row: 6c
  created: 2026-12-06
  updated: 2026-12-06
---

# Task bug-586: every writer-lock hold binds its partition {#root}

> POP row 6c · kind: class fix, RED then GREEN (L516) · release 0.93.0 · read at `02cab87f` ·
> brief [[agent-brief-arch-586]].

rel: implements -> [[plan-of-plans#queue]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[cross-project-leak-audit-2026-12-06#l3]]
rel: derives-from -> [[bug_registry]]
rel: derives-from -> [[agent-brief-arch-586]]
rel: amends -> [[finished-bugs#bug-098]]
rel: depends-on -> [[refmatrix/adr-0003-canonical-partition-layout#shape]]
rel: related-to -> [[task-23.1-queue-and-drain#r1]]
rel: related-to -> [[exploration-storage-concurrency-redesign#option-a]]

**Why.** The daemon's one writer Store carries a mutable binding (`_partition_name`,
`_partition_id`, the cached vector store). bug-098's fix (0.77.1, `_partition_keeping_yield`)
made a cooperative job keep ITS binding across a yield, but the yield still releases
`_store_lock` with that binding installed. The session-card ingest binds `sessions-<project>` and
yields after every card; every hold that takes the lock in that window and binds nothing writes
there. The audit found refmatrix's partition 68 with 2,651 code, 12 doc and 211 `tracked_files`
rows (last written 2026-12-01 20:21), cliquedb's with 563 and 241, viascope's with 538
`tracked_files`. The census (D1) finds a wider window too: thirteen write ops and the ingest-gmd
job read their default partition from `d._st()._partition_name` before they take the lock, so
during a session ingest their default IS the sessions partition for the job's whole run, not
only its yields.
This mechanism has been found and fixed one site at a time before: r9 #b-1, r10 #s-1, bug-098,
bug-105, [[bsd-bug105-hotfix-r4-fb285cc#b4-1]], and [[bsd-fix499-e929ccac#s1]] (2026-12-02: the
same default read in `_open_read_store`, fixed in `_warm_adjacency` only). `_op_derive_unstamp`'s
docstring names the hazard. This spec fixes the class. {#why}

rel: evidence-for -> [[bsd-fix499-e929ccac#s1]]
rel: evidence-for -> [[bsd-bug105-hotfix-r4-fb285cc#b4-1]]

## D1. Census {#census}

Every `_store_lock` hold in `daemon.py` at `02cab87f` (79 functions reference the lock; 36 loads
and 14 stores of a binding attribute), by how it binds. Lock-free ops (`ping`, `enqueue`, the
`*_start` and `*_status` ops, `snapshot`, `compact_factslog`, `replica_refresh`, `_status`,
`stop`) hold nothing.

| shape | how it binds today | writes | reads |
|---|---|---|---|
| **U** unbound | nothing: it runs in whatever the last holder left bound | `sync_files`, `sync_since`, `flush_queue`, `flush_queue_async`; `ingest_path` with no `partition` (its own yields then keep the inherited binding for the whole run); `learn_from_grep`; `context`'s grep-learn writeback; `prune_noise`, `vacuum` (both act on the bound partition's rows); the watcher (`_sync_watch_batch`); the learn-queue drain | `grep_indexed`; `ann_search` with no `partition` (the bound vector store); `top_concepts` and `_read_with_fallback(None)` on the writer |
| **C** conditional | `_op_part_ctx`: binds only when the call names a partition | `upsert_entity`, `add_concept`, `link`, `unlink`, `link_canon`, `save_query` | `stats` |
| **D** default = the binding | `args.partition or d._st()._partition_name`; at most sites read before the lock is taken | `set_flag`, `forget`, `untrack`, `clear_tracked_stamps`, `derive_stamp`, `compile_pairs`, `coref_link`, `denotes_link`, `prestage_hashes`, `embed`, `embed_gc`, `promote_edges`, `pagerank_compute`; through `_memory_partition` (read inside the hold): `memory_add`, `_forget`, `_retag`, `_reclassify`, `_dedup`, `_bulk_forget`, `_link`, `_brief`, `_compile`, `subject_upsert`, `subject_link`; the ingest-gmd job's own default | `derive_status`, `derive_history`, `describe`, `query`, `context`, the memory and subject reads; "the active partition" of `partition_audit`, `partition_list`, `partition_drop`'s refusal, `_store_health`, `_open_read_store(None)` and the mirror's build |
| **E** explicit | a named partition, no default | `derive_unstamp`; the hook-writes drain (per entry) | |
| **Y** yield | keeps the holder's binding, releases the lock with it installed | `ingest_path`, the ingest-gmd job | |
| **K** catalog-wide | rows not keyed by partition, or every partition | `checkpoint`, `add_linkage_type`, `merge_verb_aliases`, `rebuild_index`, `repair_entities`, `repair_fragments`, `partition_add`/`_rename`/`_merge` (dry run)/`_drop`, `replica_relink`/`_audit`/`_merge`; the snapshot, flush (binding-safe since bug-105), index-repair, factslog and idempotency ticks | |

{#census-table}

## D2. The rule {#rule}

- **R1. Home is the Store's, and fixed.** `Store.home_partition` is the name `Store.__init__` was
  given or defaulted; only `rename_partition` changes it (when it renames home). Every default
  and every "active" or "own" partition in `daemon.py` reads it. Nothing in `daemon.py` touches
  `_partition_name`, `partition_name` or `_partition_id`; binding state is read and set only
  through the Store's API (R3). {#r1}
- **R2. Every hold binds.** `_daemon_bind(d, partition=None, *, wait_s=None)` is a context
  manager yielding the Store. It takes `_store_lock` (a bounded wait that expires raises
  `LookupError`, as `_writer_lock` does today), resolves `d._st()` inside the hold, and enters
  `with_partition(partition or st.home_partition)`. It unbinds, then releases. It replaces every
  `with d._store_lock`, `_op_part_ctx` and `_writer_lock` in `daemon.py`, the catalog-wide holds
  included (binding home costs them nothing, Q4). The two ingest bodies hold through it with
  their cooperative yield inside. Exempt, each for its reason: store open, swap and close
  (`Daemon.__init__`, `_reopen_writer`, `_run_pending_repair`, `_bootstrap_rotation_if_needed`,
  `_final_flush`), and sites that hand the lock to code that binds (`_drain_hook_writes`:
  `hook_writes.drain` binds each entry; the flush tick: `flush_fragments` writes each binding's
  bits under its own id; `_op_ann_search`: passes `args.partition or home` to
  `recall.ann_search`). {#r2}
- **R3. A yield hands the lock over bound to home.** `Store.binding()` returns the binding as
  one value (name, id, cached vector store); `Store.rebind(b)` installs one;
  `Store.home_binding()` is home's, with no vector store cached. `with_partition` saves and
  restores through them. `_partition_keeping_yield` keeps its name, its signature and its
  `between` (run while the lock is released): before the release it saves the holder's binding
  and installs home; after the reacquire it reinstalls the holder's. While `_store_lock` is
  free, the writer is bound to home. {#r3}

Why all three: R3 alone leaves D (the default is read while the job holds the lock); R1 alone
leaves U and C in the window; R2 alone leaves the hand-over for the exempt sites and every
unbound reader. `_daemon_bind` is 23.1 R1's `daemon_bind` without `create=False` and the handle
(Q2). {#rule-why}

## D3. The guard {#guard}

A checker over `daemon.py`'s AST in `tests/test_ingest_partition_yield_race.py` (test discipline
rule 5: a guard on a stated rule, with planted cases): (1) **holds:** every function that
references `_store_lock` is `_daemon_bind`, `_partition_keeping_yield` or on the exempt list
with its reason; an exempt name that no longer references the lock is reported stale. (2)
**binding access:** no load or store of `_partition_name`, `partition_name` or `_partition_id`
anywhere in `daemon.py`, and `.binding()` / `.rebind()` called only in `_partition_keeping_yield`
and `_read_with_fallback`. Planted must-fail cases: `def _op_planted(d, args):` holding
`with d._store_lock:` around an `upsert_entity` is named; `part = args.get("partition") or
d._st()._partition_name` is named; an exempt entry for a function with no lock reference is
named stale. A new op that holds the lock unbound, or defaults to the binding, fails the suite.
{#guard-body}

## RED tests {#red}

**Harness.** `tests/held_writer.py`'s child gains a yield gate (`HeldWriterDaemon(...,
yield_gate=True, watch_root=None)`). The child wraps `dm._partition_keeping_yield` (the ingest
bodies look it up at call time): the returned `_yield` parks on `ctl/park` BEFORE calling the
real one (lock held, the job's binding installed), writing `ctl/parked` with
`len(d._store_lock._waiters)` and refreshing `ctl/waiters` while parked; the wrapped `between`
appends the writer's bound name to `ctl/released`, then calls the original. The real yield,
dispatcher, ops, pools, ticks and Store run unchanged. Ticks are quiet (`RMX_DAEMON_FLUSH_S=3600`,
`RMX_FACTSLOG_COMPACT_INTERVAL_S=0`; index repair is off by default), so the op under test is the
only waiter (`parked` reads 0, asserted). GREEN keeps what the gate reads: the yield factory's
name, signature and `between`, and `_FairLock._waiters`. Row 272 of `workflow/test_mock_registry.md`
gains the gate. Short `mkdtemp()` root; project dir `p586` (home `p586`); three GMD cards outside it.
{#harness}

**Per case.** Start the daemon; `partition_add sessions-t`; set `park`; `ingest_gmd_start
{targets: [cards], partition: "sessions-t"}` (the op `rmx session ingest` sends, `as_memory`
off so no model loads); wait for `parked`; send the case's op from a client thread; wait for
`waiters >= 1`; clear `park`; join the op and wait for the job's `done`, bounded by
`HANG_GUARD_S`; stop the daemon; read the catalog read-only. {#per-case}

| # | test (`tests/test_ingest_partition_yield_race.py`) | case: op and args (no `partition`) | asserts | E at HEAD |
|---|---|---|---|---|
| T1 | `test_a_write_during_a_session_ingest_lands_in_its_own_partition` [10 cases] | `sync_files {files: [p586/a.md] (tracked, edited), project_root}`; `sync_since {git_ref: "HEAD~1", project_root}` after a commit adding `p586/b.md` (the post-commit hook's call); `flush_queue` after `enqueue`; the watcher (daemon watching `p586`, debounce 50 ms, write `p586/w.md`); `ingest_path {path: p586}` (`.md` only); `learn_from_grep {pattern: "r586", hits: [{file: p586/a.md, line: 1}], project_root}` (asserts learning is on first); `upsert_entity {kind: doc, name: r586-ent}`; `derive_stamp {pass_name: r586}`; `memory_add {name: r586-mem}`; `forget {names: [r586-target]}` on a home entity seeded first | the op's rows (entities by name or path, `tracked_files`, the stamp, the memory row) are in `p586` and none in `sessions-t`; `forget` removed `r586-target` from `p586`; every card row is in `sessions-t` | `AssertionError: <case>: N row(s) in sessions-t, want 0: [...]`; `derive_stamp`: `stamp 'r586' in sessions-t, want p586`; `forget`: `r586-target still in p586 (forget looked in sessions-t)` |
| T2 | `test_the_yield_hands_the_lock_over_bound_to_home` | the job alone, `park` never set | every line of `ctl/released` is `p586` | `AssertionError: bound while the yield released the lock: {'sessions-t'}, want {'p586'}` |
| T3 | `test_every_writer_lock_hold_binds_its_partition` [holds, binding-access, planted-hold, planted-default, stale-exempt] | `daemon.py`'s source; the planted sources | D3 | holds: `70 writer-lock hold(s) outside _daemon_bind: _op_sync_files, ...`; binding-access: `50 binding attribute access(es) in daemon.py, want 0`; the three planted cases are green at HEAD (they prove the checker fails) |

{#red-table}

What pins what: `derive_stamp` and `forget` read their default before the hold, so they fail
under R3 alone (R1's pin); T2 fails under R1 and R2 alone (R3's pin); T3 is R2's. Mutants GREEN
kills: a yield that installs home but never reinstalls the holder's (T1's card rows land in
`p586`); one default left on `_partition_name` (T3, and T1 if it is `derive_stamp` or `forget`).
MB, `_daemon_bind` binding the inherited binding when `partition` is None, is not killed: it is
equivalent under R3 (L525, 2026-12-06; this paragraph said T1's U cases kill it, bsd-0930
`#b2`). R3 leaves the writer bound to home whenever the lock is free, so the inherited binding
is home; the one state that told them apart, a writer swapped inside a yield (bsd-0930 `#s2`),
is refused while a cooperative ingest runs (bug-598). A yield that
swaps name and id but not the vector store has no test: `Store.vector_store` raises `ValueError`
on the mismatch, so it fails loudly. {#mutants}

## Cleanup: the lead's live step, after 0.93.0's deploy {#cleanup}

Never before the fix is live (the rows would recur). Per store: refmatrix, cliquedb, viascope.

1. Announce; back up the active slot and `vectors/sessions-<p>` (release-deploy `#checklist-deploy`).
2. On a copy of `catalog.read.duckdb`, read-only: per kind, code and doc rows in `sessions-<p>`,
   and its `tracked_files` paths, split by whether the path is under `<root>/.refmatrix/` (the
   cards live in `.refmatrix/sessions/`); and whether each row has a twin in `<p>`. Expect the
   audit's counts and none under `.refmatrix/`; a row with no twin is listed (a `rmx sync`
   restores it from disk).
3. `rmx -p sessions-<p> untrack <exact paths> --dry-run`, then `-y`, with step 2's paths not under
   `.refmatrix/`: it drops those `tracked_files` rows and the entities anchored at them, in that
   partition only. Exact paths, because `--like '<root>/%'` also matches the cards.
4. `rmx -p sessions-<p> forget --kind code -y`, then `--kind doc -y`, only if step 2 found no
   card-backed code or doc row (else by name).
5. `rmx -p sessions-<p> derive status`; an `ingest` or `semantic` stamp there goes with
   `rmx -p sessions-<p> derive unstamp <pass>`.
6. Re-count on a fresh copy: 0 project rows and 0 project `tracked_files` in `sessions-<p>`; its
   memory-row count unchanged from step 2; no `vector_delete_failed`. bug-423's 255 rows are in
   partition 68 and go with step 4 (Q6).

{#cleanup-steps}

## Files {#files}

`src/refmatrix/store.py` (`home_partition`, `binding()`, `rebind()`, `home_binding()`, a
`Binding` value, `with_partition` through them, `rename_partition` moves home, the mirror's id
resolution); `src/refmatrix/daemon.py` (`_daemon_bind`; R3 in `_partition_keeping_yield`; every
census hold through `_daemon_bind`; the D defaults to `home_partition`; `_op_part_ctx` and
`_writer_lock` removed; `_read_with_fallback` and `_MemMirror` through the Store API). Tests:
`tests/held_writer.py`, `tests/test_ingest_partition_yield_race.py`. `workflow/test_mock_registry.md`
row 272. `docs/ARCHITECTURE.md` `#daemon-concurrency-layer` gains `### Partition binding`
(R1-R3, GREEN). bug-586's Guard becomes T1-T3. No CLI, hook or wire change. {#files-body}

## Risks (the self-audit) {#risks}

- SA-1: T1 runs a real daemon, real job, real ops; the one difference from the live job is
  `as_memory` off (no model load); the yield path is the same `_run_ingest_gmd_body`.
- SA-2: entry points are the socket ops the CLI and hooks send, a file event for the watcher, and
  the job `rmx session ingest` starts.
- SA-3: callers and siblings are D1 (rg over `src/`, AST counts); outside `daemon.py` the lock
  reaches `hook_writes.drain`, `recall.ann_search` and `_periodic_flush` only through exempt sites.
- SA-4: `_daemon_bind` keeps `_writer_lock`'s bounded wait; the yield adds two binding swaps, no wait.
- SA-5: `ping` stays lock-free; `_store_health`'s own partition becomes `home_partition`.
- SA-6: each T1 case fails at HEAD by its E line; the watcher and learn cases assert the event and
  `learning_enabled` before they open the gate; the planted cases prove T3 can fail.
- SA-7: an unknown named partition is still created (Q3); a bounded wait still raises `LookupError`.
- SA-8: a live rename of a partition a job has bound (the job's saved binding goes stale) is not
  covered here (Q7); `create=False` and per-op handles stay 23.1 and 23.4's.
- SA-9: cleanup counts are taken on copies, before and after, with the memory-row count held.
- SA-10: T1 parks only with zero waiters, so the waiter it sees is the op under test.
- Spec lessons: `#g-level` (Q1 weighs the smallest mechanism); `#t-real-input` (`sync_since`
  takes the post-commit hook's args; the job takes `rmx session ingest`'s).

{#risks-body}

rel: depends-on -> [[spec-lessons#subject-lanes-tests]]

## Questions {#questions}

**Answered 2026-12-06 (L522, the user on Q246: "Approve all (Recommended)"):** Q1-Q8 each take (a).
{#questions-answered}

- **Q1. Scope.** **(a, rec)** R1 + R2 + R3, guard T3: the mechanism has been fixed per site six
  times; R2's helper is work 23.1 needs anyway. (b) R1 + R3 only (about 35 lines: with home on
  every free lock, an unbound hold is correct), guard = binding access plus "only the yield
  releases". (c) bind the three sync ops only (bug-586's row): leaves C, D and the hand-over.
  {#q1}
- **Q2. `_daemon_bind` is 23.1 R1's `daemon_bind`.** **(a, rec)** yes: 23.1 R1 is amended to
  name it, and adds only `create=False` and the handle. (b) separate helpers until 23.1 replaces
  this one (two ways to bind meanwhile). {#q2}
- **Q3. A named partition that does not exist.** **(a, rec)** still created, as today: this fix
  changes no partition set; ADR-0003 invariant 2's gap stays 23.1's `create=False`. (b) refused
  now: a behaviour change for first writes and first session ingests, inside a class fix. {#q3}
- **Q4. Catalog-wide holds.** **(a, rec)** through `_daemon_bind` too: the exempt list holds only
  store lifecycle and lock hand-offs, so the guard is one sentence. (b) exempt each with a reason
  (fewer edits, about 20 entries to keep current). {#q4}
- **Q5. The `tracked_files` lever.** **(a, rec)** `untrack <exact paths>` (D-cleanup step 3), which
  exists and is partition-scoped. (b) wait for plan-33's orphans step, as the audit placed it. {#q5}
- **Q6. bug-423.** **(a, rec)** closes with the cleanup: its rows are partition-68 project rows,
  and once none can enter a session partition no cross-partition purge is needed. (b) stays open
  for a purge that reaches every partition. {#q6}
- **Q7. A live rename of a bound partition during a job.** **(a, rec)** a registry row (the
  lead's id), no AC here. (b) an AC in this task. {#q7}
- **Q8. ADR.** **(a, rec)** none now: ARCHITECTURE.md `#partition-binding` records R1-R3; the
  ADR comes with 23.4's Option A decision. (b) an ADR now. {#q8}
