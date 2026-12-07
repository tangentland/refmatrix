---
gmd: "0.1"
id: 586-red-notes
title: "bug-586 RED notes: T1 (10 cases), T2, T3 seen failing at a6a7e742, the E line each names, the spec issues"
tags: [task, class-fix, red, daemon, partition, binding, bug-586]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# bug-586 RED notes {#root}

rel: implements -> [[agent-brief-red-586]]
rel: evidence-for -> [[task-bug586-write-ops-bind-partition#red]]
rel: related-to -> [[bug_registry]]

Branch `red-586`, base `3f024293` (brief at `bc894e87`). Test head `a6a7e742`. No `src/` code.
Files: `tests/held_writer.py` (the yield gate), `tests/test_ingest_partition_yield_race.py` (T1, T2,
T3), `workflow/test_mock_registry.md` row 272 (the gate). Run: `scripts/lane-local.sh` slot
`rmxtest4` (the mini was unreachable: `mini-lane: mini unreachable — DID NOT RUN`), log
`workflow/review-output/red-586-r1.log`: **13 failed, 3 passed in 20.22s**, the 13 being every
RED case and the 3 the planted cases. {#summary}

## Orient {#orient}

- Memory recall (bug-098, the yield, the harness): `project_bug098_writer_partition_race`: whoever
  holds the lock owns the binding; the third bug from one mechanism in a week; sweep every way the
  binding can change. Nothing on the held-writer harness beyond registry row 272.
- Context: `_partition_keeping_yield` (`daemon.py:4181`, saves and restores the holder's binding but
  releases with it installed), `_FairLock` (`:266`, FIFO hand-off, `_waiters` deque),
  `HeldWriterDaemon` (`tests/held_writer.py`), read in the clone.
- Registry, by mechanism (`daemon-concurrency` / `graph-consistency`, "binding"): bug-098 (fixed
  0.77.1), bug-423 (its stated cause stale, per the leak audit), bug-586 (recurring), bug-509 (an
  unbound `top_concepts` read), bug-595 (a live rename of a bound partition, out of scope).

## The harness {#harness}

`HeldWriterDaemon(root, yield_gate=True, watch_root=None)`, as `#harness` says: the child wraps
`dm._partition_keeping_yield`; `_yield` parks on `ctl/park` before the real one, writing
`ctl/parked` (waiter count at park) and refreshing `ctl/waiters`; the wrapped `between` appends
`Store.partition_name` to `ctl/released`, then calls the original. Helpers `park()`, `unpark()`,
`parked()`, `waiters()`, `released()`; `stop()` clears `park` so a parked job cannot hold the
shutdown. `watch_root` starts the daemon's watcher with a 50 ms debounce. {#harness-body}

## Tests, predicted and actual E lines {#tests}

All at `a6a7e742`, log `red-586-r1`. Node prefix `tests/test_ingest_partition_yield_race.py::`.

| node | predicted (spec) | actual E line | pins |
|---|---|---|---|
| `test_a_write_during_a_session_ingest_lands_in_its_own_partition[sync_files]` | `<case>: N row(s) in sessions-t, want 0` | `sync_files: 2 row(s) in sessions-t, want 0: [('doc', 'a.md'), ('tracked_files', '…/p586/a.md')]` | `_daemon_bind` binding the inherited binding (U) |
| `…[sync_since]` | same | `sync_since: 2 row(s) in sessions-t, want 0: [('doc', 'b.md'), ('tracked_files', '…/p586/b.md')]` | U |
| `…[flush_queue]` | same | `flush_queue: 2 row(s) in sessions-t, want 0: [('doc', 'q.md'), ('tracked_files', '…/p586/q.md')]` | U |
| `…[watcher]` | same | `watcher: 2 row(s) in sessions-t, want 0: [('doc', 'w.md'), ('tracked_files', '…/p586/w.md')]` | U (`_sync_watch_batch`) |
| `…[ingest_path]` | same | `ingest_path: 8 row(s) in sessions-t, want 0: [('concept', 'a.md#_h1'), ('concept', 'c.md#_h1'), ('concept', 'r586'), ('doc', 'a.md'), ('doc', 'c.md'), ('tracked_files', …a.md), ('tracked_files', …c.md), ('derive_stamp', 'ingest')]` | U, Y (its own yields keep the inherited binding) |
| `…[learn_from_grep]` | same | `learn_from_grep: 2 row(s) in sessions-t, want 0: [('concept', 'query/r586'), ('doc', 'a.md')]` | U |
| `…[upsert_entity]` | same | `upsert_entity: 1 row(s) in sessions-t, want 0: [('doc', 'r586-ent')]` | C (`_op_part_ctx`) |
| `…[derive_stamp]` | `stamp 'r586' in sessions-t, want p586` | `stamp 'r586' in sessions-t, want p586` | D read before the lock: R1 (fails under R3 alone) |
| `…[memory_add]` | `<case>: N row(s) in sessions-t, want 0` | `memory_add: 1 row(s) in sessions-t, want 0: [('memory', 'r586-mem')]` | D read inside the hold (`_memory_partition`) |
| `…[forget]` | `r586-target still in p586 (forget looked in sessions-t)` | `r586-target still in p586 (forget looked in sessions-t)` | D read before the lock: R1 |
| `test_the_yield_hands_the_lock_over_bound_to_home` | `bound while the yield released the lock: {'sessions-t'}, want {'p586'}` | identical | R3 (fails under R1 + R2 alone) |
| `test_every_writer_lock_hold_binds_its_partition[holds]` | `70 writer-lock hold(s) outside _daemon_bind: _op_sync_files, ...` | `70 writer-lock hold(s) outside _daemon_bind: Daemon._drain_learn_queue, Daemon._start_index_repair_tick, …` (source order) | R2 |
| `…[binding-access]` | `50 binding attribute access(es) in daemon.py, want 0` | identical (sites listed on the next line) | R1, R3 |
| `…[planted-hold]` | green | passed | the checker names `_op_planted` |
| `…[planted-default]` | green | passed | the checker names `_op_planted_default` |
| `…[stale-exempt]` | green | passed | the checker names `_op_gone` stale |

{#tests-table}

Census counts match the spec: 79 functions reference `_store_lock`, minus 8 exempt and the yield = 70;
36 loads + 14 stores = 50. Every T1 case also asserts, after the stray check, that the op's own rows
are in `p586` (a sync's `tracked_files` row, `c.md` for `ingest_path`, `query/r586`, `r586-ent`,
`r586-mem`) and that every card row is in `sessions-t` and none in `p586`; at HEAD those are not
reached. The card check counts doc entities whose path is under `cards/` (`ingest_gmd` writes
`path=str(path)` for the doc-level row), so GREEN meets a check that holds when the binding is
right. {#tests-notes}

## Spec issues {#issues}

1. **The snapshot tick is not quiet under the spec's env.** `#harness` names the flush and facts.log
   ticks; the snapshot tick also takes `_store_lock` (`_snapshot_catalog`) 250 ms after any write
   requests one, which the setup ops do, so it could be a second waiter when the job parks. The
   tests set `RMX_SNAPSHOT_DEBOUNCE_MS=0` (the tick's documented off switch); `parked` reads 0, as
   asserted. Learning is forced on with `RMX_LEARN=1` (the env wins over a global `learn.off`), and
   the learn case still proves it before the gate with a probe teach (`added >= 1`). {#i1}
2. **GREEN must keep `Store.partition_name`.** The gate records the bound name through that
   property; the spec's keep list names only the yield factory and `_FairLock._waiters`. R1 forbids
   the attribute in `daemon.py`, not in the Store, so this is a note for GREEN, not a conflict. {#i2}
3. **T3's name list.** Methods are named `Class.method` (the exempt list reads `Daemon.__init__`,
   `Daemon._reopen_writer`, ..., `Daemon._start_periodic_flush` for the flush tick); the holds line
   lists in source order, so it starts at `Daemon._drain_learn_queue`, not `_op_sync_files`. The count
   matches. A nested function counts as its enclosing def (`_yield` as `_partition_keeping_yield`,
   `_runner` as `_op_flush_queue_async`). {#i3}
4. **The forget line's partition is fixed text.** `forget_by_selector`'s reply names no partition, so
   the message says `sessions-t` as the spec predicts; the assertion itself is only that
   `r586-target` is gone from `p586`. {#i4}
5. **The ctl dir sits in the project.** `HeldWriterDaemon` keeps `held-writer.ctl/` and its stderr log
   in `root.parent`, here the watched and ingested `p586`; neither has a supported extension, so
   neither the watcher nor `ingest_path` takes them (none appears in any stray list above). {#i5}

## Self-audit {#self-audit}

- SA-1 (ran it for real): a real daemon child, the real job (`ingest_gmd_start` with `partition`),
  real ops over the socket, a real file event; log `red-586-r1`.
- SA-2 (entry point): socket ops as the CLI and hooks send them; `sync_since` with the post-commit
  hook's args; the watcher through a file write.
- SA-3 (census): T3 counts every lock-referencing function by AST (79) and every binding attribute
  (50); both match D1.
- SA-4 (bounded): every wait is `wait_for` or a join under `HANG_GUARD_S`; the gate's park loop ends
  when `stop()` clears `park`.
- SA-5 (busy is not absent): N/A, no daemon-state probe.
- SA-6 (the guard can fire): three planted cases pass at HEAD.
- SA-7 (loud failures): an op or job failure fails the test with its reply; the child's stderr tail
  prints on any failure.
- SA-8 (nothing on paper): the five spec issues are listed above for the lead.
- SA-9 (the number measures the claim): the stray lists name each row; the counts are from the
  catalog, read read-only after the daemon stopped.
- SA-10 (fails for the reason it names): each E line above names the partition defect, not a setup
  error; `parked == 0` is asserted before the op is sent.

{#self-audit-body}
