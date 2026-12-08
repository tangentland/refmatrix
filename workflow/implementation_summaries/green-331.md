---
gmd: "0.1"
id: impl-green-331
title: "green-331: GREEN of task 33.1 (stop no-op writes): an unchanged write writes nothing, a re-derive writes its delta, a rollback leaves no event and no bit"
tags: [implementation-summary, green, task-33.1, plan-33, facts-log, 0.94.0]
metadata:
  node_type: implementation-summary
  status: complete
  kind: feature
  role: green
  created: 2026-12-08
---

# green-331: GREEN of 33.1 {#root}

rel: implements -> [[task-33.1-stop-no-op-writes]]
rel: derives-from -> [[agent-brief-green-331]]
rel: depends-on -> [[impl-red-331]]

kind: feature

Branch `green-331`, from `3fdab570` (master with red-331 `2f4375c0`). RED's tests unchanged.
Commits: `d10a0079` (D1-D4), `36624be7` (the GMD content-hash write logs its `entity` event;
AC-6 script), `e470a55c` (a rollback drops the read caches; the script ingests in a child), and
this summary's commit. Tests: lane `green-331-36624be7` (mini, RED's four files whole): **96
passed, 1 xfailed** (R5 `apply_log_delta-onto-a-copy`, strict xfail bug-247); the first run,
`green-331-d10a0079`, had 95 passed, 1 failed (R3 `bridge-memory-coref`, below), 1 xfailed.
`e470a55c` changes only the rollback path (cache drop) and the script after that run. {#head}

**Orient.** Recall: the 0.25.11 memory re-embed regression of the first no-op gate (an unchanged
upsert must not hide a real change: AC-3's `updated_at` rule) and the facts.log audit verdict (the
log is the replication boundary; unlogged writes make replays diverge). Registry
(`graph-consistency`): bug-248, 515, 517 open, folded here; bug-247 (evidence-drop events, R5's
xfail), bug-615 / 616 hand-offs; no earlier fix of the same mechanism. {#orient}

## Per AC: the change and its test {#per-ac}

- **AC-1 / AC-2 / AC-3 (D1).** `store._classify_entity_rows(con, pid, rows)` (beside
  `_ENTITY_UPSERT_CONFLICT`, whose rules stay the definition): one keyed read (a point read for
  one row) sorts rows into new / changed (with its column set) / unchanged. `upsert_entity` and
  `bulk_upsert_entity` both call it: unchanged writes no statement, no sequence draw, no event;
  changed runs one UPDATE of only its columns (`_write_changed_entities`, plus `updated_at` on a
  content change, today's rule); new keeps the INSERT with the conflict clause as guard. A
  `concepts` row is inserted only for a new concept or a stored one missing it (read in the same
  probe). `protect` is logged only on a rise. bug-178's collapse runs first, its touch rows kept.
  Tests: R1 `ingest`, `daemon-ingest_path`; R2 all six; R4 all four
  (`test_reupsert_staleness.py`, incl. the pre-existing `updated_at` tests).
- **D2.** `mark_tracked` reads the stored mtime; equal: nothing. Test: R6 all three.
- **AC-4 (D3).** `Store.replacing_links(keys)` (`_ReplaceScope`): a link write whose key the
  innermost open scope holds is judged at the call (`link` before the buffer append, `bulk_link`
  and `link_many` at entry) and recorded under its mode's rule; at exit the recorded keys whose
  weight differs are UPDATEd (`weight` only) and logged, missing rows inserted, and the unwritten
  keys go in one `unlink_many` (`cleared`). `_clear_previous_links` and `clear_record_output`
  return the scope (selection unchanged); pass 2 holds it per doc, the coref step around its
  `bulk_link`, `apply_record` and `bulk_apply_records` per record. `sync._sync_one` keeps an
  edited plain `.md` doc in place (A2; an ADR doc keeps the purge: its pass does not replace its
  output). `_write_content_hash` now logs the row's `entity` event: under D1 it is the one write
  that changes a re-derived memory row's meta, so R3 `bridge-memory-coref` expected an event the
  first run did not log (and a replay now holds the gate markers too). Test: R3 all eight.
- **AC-8 (D3b).** `link()`: a present bit at a NULL weight, or at the stored weight (one point
  read), writes nothing; `protect=True` pins and logs only an end whose flag rises
  (`_pin_ends`). `bulk_link(update_weight=True)`: a present key is written only when its weight
  changes, and is then logged. Test: R8 all five.
- **AC-5.** R5's three cases pass (guards); `apply_log_delta-onto-a-copy` stays xfailed (bug-247).
- **AC-7 (D4).** `transaction()`'s outermost scope: events go to `facts.log.txn`
  (`_append_log_text`, the one writer); COMMIT renames it `facts.log.txn.committed.<size>`,
  appends, removes; ROLLBACK removes it. A failed append returns `LogBehindError` (an `OSError`,
  `committed = True`), raised after the fragment flush, the `.committed` spool left.
  `_recover_log_spools` at the writer's `_connect`: plain spool removed; `.committed` appended
  at the recorded size, tail compared before any cut, refused (`.refused-<ts>`, stderr, and a
  line in `rmx daemon status`) when not a prefix or smaller. Fragments: copied (or an evict
  marker) at first access in `_load_fragment`, restored with their dirty flags on ROLLBACK.
  `hook_writes.drain` counts a `LogBehindError` entry applied. Test: R7 all twelve.
- **AC-6.** [[#ac-6]].

{#per-ac-body}

## AC-6 measurement {#ac-6}

`workflow/measurements/noop-writes-33.1/measure.py`, run with `.venv-eval/bin/python -I` on a
copy of the dev store's `catalog.read.duckdb` and `facts.log` (2.7 GB, 775 MB) under a
`mkdtemp()` root, `HOME` / `RMX_HOME` scratch, no daemon, no hub, `HF_HUB_OFFLINE=1`; the corpus
is `git archive 3fdab570` (the same tree for both code shas), warmed by one `rmx ingest`.
Outputs beside it: `base-3fdab570.json`, `green-e470a55c.json`, and (a)'s residual events
`green-e470a55c-a-residue.jsonl`.

| | base `3fdab570` | GREEN `e470a55c` |
|---|---|---|
| (a) unchanged: facts.log bytes | 431,523 | 44,495 |
| (a) slots: entities / entity_links / others | +1,082 / +36 / 0 | +12 / +27 / 0 |
| (a) `seq_entities_id` | +1,092 | +10 |
| (b) registry edit (bug-055 `open` -> `fixed`): bytes | 9,108,754 | 51,804 (0.57%) |
| (b) events | entity 6,489, link 24,573, unlink 24,525, track 979 | entity 61, link 115, unlink 103, track 1 |
| (c) `link()` present key, NULL-free weight, mean | 2.07 ms | 0.81 ms |
| (c) `link()` new key, mean | 2.06 ms | 1.79 ms |

(b) passes (at most 5%). (c): no rise (the present-key call no longer writes). **(a) is not 0**:
all 274 residual events (read one by one) come from three mechanisms outside D1-D4, present at
the base too: the GMD id `stack-docker` held by two files (both re-derive every ingest: 35.5 KB,
plus 1.9 KB of bug-615 description flips); the ADR pass's relpath `doc` rows, upserted each
ingest and tombstoned by `_ingest_markdown_gmd`'s `purge_legacy_relpath_doc` (6.8 KB); two
`stance.md` relpath rows tombstoned each ingest (269 B). Asked of the lead [[#open]].

## Census (SA-3) {#census}

- **`entities` writes** (`INSERT INTO entities|UPDATE entities`, 32 hits): through the classifier,
  `upsert_entity` / `bulk_upsert_entity` (the INSERT, `_write_changed_entities`, the touch rows).
  Out of scope, not upserts: `_pin_ends` and the deferred protect flush (flag only), vectors
  (`upsert_vector`, `gc_vectors`, `drop_vectors`), flags (`set_entity_flag`, `prune_noise`,
  replay's protect / noise), migrations (`_migrate_entities_kind_check_if_needed`,
  `rebuild_entities_indexes`, `_backfill_canonical_name_if_needed`, `duckdb_catalog`),
  `merge_partition`, `replica_merge` (5), `add_memory_checked` and `link_cross_doc_coref`
  (`updated_at` clock), `_clear_gmd_content_hashes`, `ingest_gmd._write_content_hash` (now
  logged), `cli/ingest_cmds.py:292` (noise flag).
- **`entity_links` reads inside a scope**: the clear sites' selections (`kept_other_end_sql`,
  `clear_record_output`'s queries) run before the scope opens. Inside it: `link()`'s point read
  and `bulk_link`'s `_stored_weights` read only keys the scope does not hold; `_bulk_add_concepts`
  writes `same_as` links (not a scope key). Pending-ref binding (`resolve_pending_refs`) runs
  after the doc loop, outside every scope. No read inside a scope sees a kept key's old weight or
  a removed key before exit.
- **Fragment mutations**: every one (`link`, `unlink`, `unlink_many`, `bulk_link`, `link_many`,
  `save_bitmap`, `_clear_purged_bits`, `_merge_fragment_all_partitions` via `merge_verb_alias`,
  `repair_fragments`, the scope exit) takes its fragment from `_load_fragment`, where the copy is
  kept; bindings are keyed, so a partition switch inside a scope is covered.
  `_drop_legacy_fragment_raw` pops a raw key (reloaded from the rolled-back catalog).
- **Other in-process state a rolled-back body leaves**: the content-rank read caches are now
  dropped on ROLLBACK; the counters `memory_anchors_kept`, `vector_delete_failures`,
  `gmd_pass_failures`, `gmd_anchors_removed` keep the attempt's count (callers read deltas of an
  attempt). Lance deletes are not undone (Q-d, bug-616): `bulk_forget_memories`,
  `purge_entity`, `fold_concept_dups`, `purge_path`, `_bulk_purge_ids`, `prune_noise`.
- **Re-deriving passes and their gates** (`#d3-scope`): the markdown records pass is gated by
  `_md_file_changed` (`ingest.py:730`), the semantic passes by `pysem:` / `pssem:` / `sqlsem:`,
  the GMD pass by `gmd_content_hash`; no marker added. The ADR pass's ungated relpath upsert is
  AC-6 (a)'s second residue.
- **`transaction()` callers** (8 at HEAD): unchanged; `hook_writes.drain` gains the
  `LogBehindError` branch.

{#census-body}

## Mutation table {#mutations}

(Pending the lead's answer on the run budget.)

## Spec issues {#spec-issues}

spec issues: (1) R3 `bridge-memory-coref` needs the content-hash meta write logged (above);
resolved in `src`, the test unchanged. (2) AC-6 (a) cannot reach 0 on the real tree while the
three pre-existing mechanisms in [[#ac-6]] stand; asked. (3) A sync of an edited plain `.md` no
longer purges its record sub-entities (as `rmx ingest` never did): a fenced class spec removed
from a plain doc leaves its sub-row, as on the ingest route. {#spec-issues-body}

## Open {#open}

- AC-6 (a) residue: the lead's ruling (bug rows, or a fix here).
- Mutation pass: budget asked.

## Self-audit {#self-audit}

```
SA-1 real:     measure.py on a copy of the dev store: `rmx ingest <tree>` unchanged 431,523 ->
               44,495 bytes; a real registry edit 9,108,754 -> 51,804 bytes (base-3fdab570.json,
               green-e470a55c.json). Rollback / spool / LogBehindError on a throwaway store
               (scratch diag): log byte-identical, fragment equal and still dirty; a read-only
               facts.log raised LogBehindError(committed=True) and left
               facts.log.txn.committed.954, appended at the next writer open (stderr line).
SA-10 power:   RED's E lines at 2f4375c0 / 85cdcf16 / 825664a2 ([[impl-red-331#tests-table]]);
               GREEN adds no test.
SA-8 handoff:  Lance deletes in a rolled-back transaction -> bug-616 (sites listed in #census);
               bug-247 -> R5's xfail (31.2); AC-6 (a) residue -> asked of the lead (#open).
```

{#self-audit-body}
