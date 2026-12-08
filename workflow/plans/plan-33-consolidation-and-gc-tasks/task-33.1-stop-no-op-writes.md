---
gmd: "0.1"
id: task-33.1-stop-no-op-writes
title: "Task 33.1: stop no-op writes: an unchanged entity upsert writes nothing, a re-derive writes only the difference of a doc's edge set, and a rolled-back transaction leaves no event and no bit (bug-248)"
tags: [task, plan-33, facts-log, catalog, upsert, re-derive, transaction, row-1o]
metadata:
  node_type: task
  status: approved
  plan: plan-33-consolidation-and-gc
  kind: feature
  pop_row: 1o
  created: 2026-12-07
---

# Task 33.1: stop no-op writes {#root}

> Plan: [[plan-33-consolidation-and-gc]] step 33.1 · POP row 1o · kind: feature (RED and GREEN
> apart) · rulings L444, L449, L535, L536, L537 · bug-515, bug-517, bug-248 · read at
> `f34e32e7`; every line cited was checked there. 33.4 and 33.5 are measured after this task
> ([[plan-33-consolidation-and-gc#order]]). Approved by L537 with bug-248 folded (L536).

rel: part-of -> [[plan-33-consolidation-and-gc]]
rel: implements -> [[plan-33-consolidation-and-gc#steps-table]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c1]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c4]]
rel: derives-from -> [[bug_registry#bug-515]]
rel: derives-from -> [[bug_registry#bug-517]]
rel: derives-from -> [[bug_registry#bug-248]]
rel: derives-from -> [[agent-brief-arch-331]]
rel: related-to -> [[task-33.2-telemetry-retention]]
rel: related-to -> [[spec-lessons#t-real-input]]
rel: related-to -> [[spec-lessons#m-contradicting-specs]]

**Why.** Two write paths rewrite what did not change. (1) `_ENTITY_UPSERT_CONFLICT`
(`store.py:263`) and `upsert_entity`'s own copy (`:2189`) run `DO UPDATE SET path, protected,
canonical_name, ...` on every conflict; those columns are indexed, so DuckDB deletes and
re-inserts the row even when every value is equal, and the INSERT draws a sequence id first
(bug-515: 17.0 M row slots for 211,244 live rows). Both log an `entity` event per row
unconditionally (`:2246`, `:2365`). (2) A re-derive unlinks the previous version's whole edge
set (`ingest_gmd._clear_previous_links`, `ingest_gmd.py:799`, called at `:1863` and `:2042`;
`ingest_records.clear_record_output`, `ingest_records.py:227`) and then links it again
(bug-517). A read of the last 80 MB of the dev `facts.log` (copied to scratch, 2026-12-07,
00:52 to 01:08) shows the shape today: `entity` 52.6% of bytes (181,978 events, 69% equal to
the previous event of the same key), `link` 24.0% and `unlink` 22.8% (59,552 re-links at the
weight they had, 233 at another), evidence 0.1%. (3) On the same write path, `transaction()`
(`store.py:4764`) rolls back the catalog only: the events `_log_event(s)` appended inside it and
the bits `link` set in the cached fragments stay, so a log replay brings back rows the catalog
never committed (bug-248; seen live by the C2 hook-writes drain, which retried a rolled-back
entry each tick and logged its `memory_content` each time). L536 folds it in here. {#why}

## D1. The entity upsert probes before it writes {#d1-probe}

`upsert_entity` and `bulk_upsert_entity` share one classifier. It reads the stored `(id, path,
tldr, meta, protected, canonical_name)` of the batch's keys `(partition_id, kind, name)` in one
keyed read (the Arrow join `bulk_upsert_entity` already runs for ids, `:2334`, moved before the
write), and sorts each row by the conflict clause's own rules, which stay the definition:
{#d1-lead}

- **unchanged**: every non-NULL input of `path`, `tldr`, `meta` (its `json.dumps` text) equals
  the stored value, `protected` does not rise, and `canonical_name` does not fill a NULL. No
  statement, no sequence draw, no `entity` or `protect` event; the stored id is returned.
- **changed**: one UPDATE that sets only the columns that change, plus `updated_at` when `path`,
  `tldr`, `meta` or `canonical_name` change (today's rule), so a `tldr` or `meta` change touches
  no indexed column. One `entity` event, as today (the input values); a `protect` event only
  when `protected` rises.
- **new**: today's INSERT (the conflict clause stays as a guard). Its events as today.

bug-178's in-batch collapse (`_collapse_entity_payload`) runs first, unchanged; its `touch`
rows are still written. The `concepts` row insert (`:2242`, `:2356`) stays for every concept
row only if R1 measures `concepts` slot-free under `DO NOTHING`; else it runs for new rows and
the measurement (AC-6) counts concept entities with no `concepts` row. The slot catch-up
(`apply_log_delta`) applies `entity` events through the same `upsert_entity` (`:8946`), so it
writes no dead slot either; a rebuild folds the events and writes a fresh catalog (`:9149`).
The classifier is one function, `_classify_entity_rows(con, pid, rows)`, returning the new,
changed (each with its set of changed columns) and unchanged rows with their stored ids; both
upserts call it, so the rules live in one place beside `_ENTITY_UPSERT_CONFLICT`. {#d1-rules}

## D2. `mark_tracked` with an unchanged mtime writes nothing {#d2-track}

`mark_tracked` (`:7429`) writes and logs `track` when the stored mtime differs or the path is
new; equal mtime: nothing (`last_synced` stays; `stats --stale` reads `mtime > last_synced`,
which an unchanged mtime never meets). `bulk_mark_tracked` already logs nothing; unchanged.
{#d2-body}

## D3. A re-derive writes the difference of the doc's edge set {#d3-diff}

A new `Store` scope, `replacing_links(keys)`, replaces the `unlink_many(keys)` at the three
clear sites (`_clear_previous_links`' two calls, `clear_record_output`'s). `keys` is exactly
the `(linkage, concept_id, entity_id)` set those sites select today (pins, learned links and
inbound edges are already excluded by `kept_other_end_sql`). The selection code is unchanged.
{#d3-lead}

1. **Inside the scope** nothing in `keys` is removed. Every link write (`link`,
   `weighted_link`, `link_many`, `bulk_link` in both modes) whose key is in `keys` is not
   written ([[#d3-scope]] says where it is caught); the scope records the weight the write sequence would leave
   on a row that did not exist (first write inserts its weight; each later one applies its own
   mode's rule: last non-NULL for `link` and `update_weight=True`, first for `bulk_link`'s
   default); a `protect=True` write still pins both ends at once, as today. A key not in
   `keys` takes today's path.
2. **At exit** (normal or exception): a recorded key whose weight differs from the stored one
   is updated (the non-indexed `weight` column only) and logged as one `link` event with the
   new weight; the keys never written are removed by one `unlink_many` (one DELETE, one log
   write). Its return is `links_cleared`, which keeps the meaning
   `test_pin_links_cleared_counts_only_the_links_that_existed` pins: unlink events logged.
3. **The result equals clear-and-rewrite** for the doc's own edges: the same set, the same
   weights, the same bits. On an exception the state equals today's after a failed pass (old
   links not re-written are gone, re-written ones present).

The scope opens per doc and per record and never spans two (pass 2 closes it before the next
doc; the coref scope wraps the coref `bulk_link`; the record scope wraps `apply_record`'s link
writes). **Where it intercepts.** The records applier opens ONE outer `deferred_links()` for all
records (`ingest_records.py:484`) and clears each record inside it, and `rmx sync` wraps its
batch in another (`sync.py:407`), so a record's re-writes would still sit in `_link_buffer` when
its scope exits. The scope therefore judges a write at the call: in `link()` before the buffer
append, and at the entry of `bulk_link` and `link_many`. A key in the open scope's `keys` is
recorded there and never reaches the buffer; a protect pair still goes to
`_link_protect_buffer` (or is applied at once with no buffer), so the pin is as today. The
`deferred_links` flush is never intercepted: each item in it was judged at its own `link()`
call, under the scope that was open then. Evidence is out of the diff for an edited doc: `clear_rel_evidence`,
`clear_pending_refs_for_file` and `take_file_evidence` keep their clear-and-add (0.1% of the
bytes). An unchanged doc never reaches a clear: each pass that re-derives a doc is gated on its
content or mtime (the GMD pass on `gmd_content_hash`, the semantic passes on their `pysem:`,
`pssem:`, `sqlsem:` markers, `ingest.py:559`); a pass R1 finds ungated (the markdown records
pass, `_ingest_markdown_semantics`, `ingest.py:3006`, is the one to check) gets a marker of the
same kind. {#d3-scope}

## D3b. A link write outside a scope that changes nothing writes nothing {#d3b-link}

Outside a `replacing_links` scope the same rule holds per call, because `link()` (`:4853`)
logs a `link` event on every call, existing edge or not, and its callers re-link edges that
exist: `add_concept`'s variants (`:2391`), `link_part_of` (`:2842`, each hook-writes drain of
a memory with subjects), `weighted_link` (`:5202`), the `denotes` and canon `same_as` links
(`:6411`, `:6759`), `rmx link`. {#d3b-lead}

- `link()`: an existing key whose input weight is NULL or equal to the stored one writes no
  statement and no event (`protect=True` still pins and logs `protect` only when a flag
  rises); a new key or a changed weight writes and logs as today. The cost: `link()` already
  tests the bit (`already`); only a present bit with a non-NULL input weight adds one point
  read of the stored weight by the `entity_links` key. A new bit or a NULL weight reads
  nothing new. AC-6 (c) measures it.
- `bulk_link(update_weight=True)`: a present key whose weight changes is written AND logged as
  a `link` event with the new weight (today it is written and not logged, because the log
  list holds only new bits: a replay then disagrees with the catalog); a present key with a
  NULL or equal weight is left out of the statement.
- `link_many` and `bulk_link`'s first-wins mode already log only new bits; unchanged.

{#d3b-body}

## D4. A rolled-back transaction leaves no event and no bit (bug-248) {#d4-rollback}

The outermost `transaction()` scope owns two things the catalog's ROLLBACK cannot reach:
{#d4-lead}

1. **Events.** Inside a scope, `_log_event` and `_log_events` append to a spool beside the log
   (`facts.log.txn`), not to `facts.log`: a whole-tree ingest is one scope (`ingest.py:421`)
   and its millions of events must not sit in the daemon's memory (the jetsam history). After
   COMMIT the spool is renamed `facts.log.txn.committed.<size>`, `<size>` the log's size before
   the append (in the name, so the one rename commits it, and the spool's bytes stay exactly the
   event lines that are appended; red-331 A1), then appended to `facts.log` and removed (then the fragment flush, as today); on
   ROLLBACK it is removed. At a writer's open (never a read-only or snapshot open), a leftover
   spool is removed (its transaction never committed) and a leftover `.committed` one is
   recovered, so a crash at any point leaves each committed event in the log once:
   - `facts.log` at the recorded size: the spool is appended whole.
   - Larger: the bytes past the recorded size are compared with the spool's first bytes
     BEFORE anything is cut. A prefix (a partial append of this spool) is cut back to the
     recorded size and the spool appended whole. Not a prefix (a `compact-log` rewrote the log
     after the spool was left, or a wrong size): nothing is cut or appended; the spool is
     renamed `facts.log.txn.refused-<ts>`, and the open says so on stderr and in
     `rmx daemon status` (the lead decides; the catalog already holds the rows, and the next
     compaction writes their events).
   - Smaller: refused the same way.
   Each recovery is one stderr line. Outside a scope nothing changes. A spool write that fails
   inside the scope raises there, so the transaction rolls back and nothing is half logged.
   **A failed append after COMMIT** raises `LogBehindError` (a subclass of `OSError`, with
   `committed = True`) after the fragment flush, and leaves the `.committed` spool for the next
   writer open. Its contract: the transaction committed, so the caller must not retry or
   reject what it applied. The one caller that handles an apply's exception, the hook-writes
   drain (`hook_writes.py:321`), checks for it first: the entry counts as applied, its pending
   file is removed as applied, and one line says the log is behind until the next writer open.
   Every other caller lets it raise, as today.
2. **Bits.** The first time a cached fragment (`_fragments`, `store.py:4430`) is mutated inside
   a scope, a copy of it and its dirty flag are kept, keyed by partition and linkage; a
   fragment first loaded inside the scope keeps an empty-marker so a rollback evicts it. On
   ROLLBACK every kept copy and dirty flag is restored and the evicted ones dropped (the next
   access reloads the committed blob); on COMMIT the copies are dropped. A copy, not a reload,
   because a fragment can carry bits that are dirty from before the scope.

Nested scopes share the outermost buffer and copies, as they share its transaction. D3's
scope inside a rolled-back transaction needs nothing more: its exit writes go to the same
buffer and fragments. In-process state other than these two is the census of SA-3; a Lance
delete inside a scope is Q-d. {#d4-body}

## Acceptance {#acceptance}

- **AC-1** An unchanged re-ingest writes nothing: `rmx ingest <proj>` run twice on the same
  tree (code, plain markdown, GMD), `rmx ingest-gmd <docs>` twice, and the memory bridge twice
  append 0 bytes to `facts.log`, add 0 row slots (`duckdb_tables().estimated_size`) to
  `entities`, `entity_links`, `concepts`, `tracked_files`, `linkage_evidence`, and leave
  `seq_entities_id` where it was. {#ac-1}
- **AC-2** An unchanged upsert returns the stored id and writes no statement, no event and no
  sequence draw, in both functions and through replay; a key held in another partition is not
  a match. {#ac-2}
- **AC-3** A changed upsert writes one event; a change of `tldr` or `meta` only adds 0 row
  slots; a `protected` rise writes one `protect` event; `updated_at` moves exactly as today
  (`tests/test_reupsert_staleness.py` keeps passing unchanged). {#ac-3}
- **AC-4** An edited doc writes only its delta: the `unlink` events are the keys the edit
  removed, the `link` events the keys it added plus those whose weight changed, and
  `entity_links` grows by at most the added keys' slots. The `entity` events are exactly the
  rows whose stored `(path, tldr, meta)` differ between the two versions. A GMD node's meta
  carries its `line` and `level` (`ingest_gmd.py:1930`), so an edit that adds or removes a line
  changes every node below it, one event each, by design; an edit within a line changes only
  its own node (its `tldr`). The test computes the expected set from a fresh store's ingest of
  each version, never a fixed zero. {#ac-4}
- **AC-5** A replay of the log equals the catalog after AC-1's and AC-4's runs, after a
  `compact-log` followed by an edit, and through `apply_log_delta` onto a copy: entities
  (key, path, tldr, meta, protected), links with weights, evidence. {#ac-5}
- **AC-6** Measured on a copy of the dev store, at the base sha and at GREEN's sha, by a
  committed script under `workflow/measurements/` run with `.venv-eval/bin/python -I` on a
  copy of `catalog.read.duckdb` and `facts.log` under a short `mkdtemp()` root, `RMX_HOME`
  pointed at a scratch dir, in-process, no daemon, no embedding, no hub. A frozen tree (a git
  worktree at one sha) is ingested once to warm the copy, then: (a) re-ingested unchanged:
  `facts.log` bytes and row slots per table appended; (b) one real edit of
  `workflow/bug_registry.md` (a row's status cell, as the lead edits it), re-ingested: bytes,
  events by op, slots; (c) D3b's added read: the mean time of 10,000 `link()` calls on present
  keys with a non-NULL weight, and of 10,000 on new keys, at both shas. Pass: (a) 0 and 0; (b)
  GREEN's bytes at most 5% of the base's; (c) printed, with any rise over 10% per present-key
  call named in the summary for the lead. Printed with both shas. {#ac-6}
- **AC-7** A transaction that raises after writing an entity, a link and a memory leaves
  `facts.log` byte-identical, the bound partition's fragments bit-identical (in memory and,
  after `flush_fragments` and a fresh `Store`, on disk), and a replay of the log free of its
  rows; bits dirty before the scope are still dirty after it; a committed transaction's events
  are in the log in their order, after its rows; a leftover spool and a leftover `.committed`
  spool (each left on disk by the test, as a crash would) are recovered at the next open as
  D4 point 1 says; a `.committed` spool whose recorded size no longer matches (a log
  rewritten after it, a tail that is not its prefix) cuts nothing, appends nothing and is
  refused and said; an append that fails after COMMIT raises `LogBehindError`, and the drain
  then counts its entry applied, never rejected. {#ac-7}
- **AC-8** Outside a scope, a re-link of an existing edge at an equal or NULL weight writes no
  statement and no event (`rmx link` twice, `add_concept` twice, the drain's `link_part_of`
  twice); a weight change through `bulk_link(update_weight=True)` writes one `link` event, and
  a replay then holds the new weight. {#ac-8}

## RED tests {#red}

Through what users call (`rmx ingest`, `rmx ingest-gmd`, `rmx sync`, the bridge, the daemon's
`ingest_path` op on a real sandbox daemon), on throwaway stores under `rmx_sandbox.short_root`,
using `test_gmd_edit_keeps_anchors.py`'s fixtures (`proj_inproc`, `proj_daemon`, `memdir`).
R3's registry case edits a copy of a real `bug_registry.md` row block (lesson
[[spec-lessons#t-real-input]]). A case that already writes nothing at HEAD is marked (pass) and
stays as a guard. {#red-lead}

| # | test [cases] | file | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_an_unchanged_reingest_writes_nothing` [`rmx ingest`; `ingest-gmd` (pass); bridge (pass); daemon `ingest_path`] | `tests/test_reupsert_staleness.py` | AC-1 | `AssertionError: facts.log grew by <n> bytes on an unchanged re-ingest` |
| R2 | `test_an_unchanged_upsert_writes_no_row_and_no_event` [single; bulk; concept with variants; protect on a protected row; replayed event; other partition (new row)] | `tests/test_reupsert_staleness.py` | AC-2, slots and sequence read from the catalog | `AssertionError: entities slots 4 -> 5 on an unchanged upsert` |
| R3 | `test_an_edited_doc_writes_only_its_edge_delta` [body term added and removed within a line (one `entity` event, its node's); a line added above three nodes (an event for each shifted node, none else); a term's weight changed; `rel:` line removed; registry row edited; plain doc `**Related:**` edit through `rmx ingest` (the applier's outer `deferred_links`) and through `rmx sync` (its batch's); bridge memory edit (coref)] | `tests/test_gmd_edit_keeps_anchors.py` | AC-4; the doc's edges and weights equal a fresh store's ingest of the edited version; the expected `entity` events come from the two fresh ingests | `AssertionError: <n> unlink events for an edit that removed 1 link` |
| R4 | `test_a_changed_upsert_writes_only_what_changed` [tldr only; meta only; path; protect rise] | `tests/test_reupsert_staleness.py` | AC-3 | `AssertionError: entities slots 4 -> 5 on a tldr-only change` |
| R5 | `test_a_replay_of_the_log_equals_the_catalog` [after R1; after R3's edits; compact-log then edit; `apply_log_delta` onto a copy] | `tests/test_rebuild_from_log.py` | AC-5 | (pass) at HEAD: a guard for D3's weight-change events |
| R6 | `test_mark_tracked_writes_only_a_changed_mtime` [same mtime; new mtime; new path] | `tests/test_reupsert_staleness.py` | D2 through `rmx sync -f` | `AssertionError: track event for an unchanged mtime` |
| R7 | `test_a_rolled_back_transaction_writes_no_event_and_no_bit` [the hook-writes drain with an entry whose apply raises after its first write; an entity, a link and a memory then a raise; nested scopes; a fragment dirty before the scope; a fragment first loaded inside it; a leftover spool; a leftover `.committed` spool, half appended; a `.committed` spool whose tail does not match (refused, nothing cut); one whose recorded size is past the log's end (refused); an append after COMMIT that fails because the test made `facts.log` read-only inside the transaction (`LogBehindError`; the drain counts the entry applied); a committed scope (pass)] | `tests/test_rebuild_from_log.py` | AC-7; the drain case reproduces the C2 probe ([[bsd-c2-r1-9afff800#s-1]]) on a real store | `AssertionError: facts.log grew by <n> bytes in a rolled-back transaction` |

| R8 | `test_a_relink_that_changes_nothing_writes_nothing` [`rmx link` twice; at a NULL weight; `rmx add concept` with variants twice; a memory with a subject drained twice; `bulk_link(update_weight=True)` weight change (logged)] | `tests/test_log.py`, beside `test_log_writes_link_events` | AC-8 | `AssertionError: a link event for an unchanged re-link` |

{#red-table}

R7's drain case needs an entry `hook_writes.validate` admits and the apply refuses; RED finds one
at HEAD (C2's own fold closed the `updated_at` one). If none exists, the case is dropped, the
direct cases stay, and RED says so in its summary: no patched apply. {#red-r7}

**Mutants, each must fail the named test:** the probe compares `path` only → R4 tldr case; a
changed row not logged → R5; a weight change inside the scope not logged → R3 weight case, R5;
the scope unlinks nothing at exit → R3 removed-term case; the scope unlinks a re-written key →
R3 (an `unlink` of a kept key); `bulk_link`'s first-wins applied to a kept key instead of the
clear-and-rewrite weight → R3's fresh-store equality; the probe keyed without `partition_id` →
R2 other-partition case; `mark_tracked` skipping a changed mtime → R6; the buffer written before
COMMIT or on ROLLBACK → R7; the inner scope flushing the buffer → R7 nested; a rollback that
reloads the fragment instead of restoring the copy → R7 dirty-before case; no eviction of a
fragment loaded inside the scope → R7 first-loaded case; a `.committed` spool appended without
the cut → R7 half-appended case; a cut made before the tail check → R7 mismatched-tail case; a
post-COMMIT failure raised as a plain `OSError` (the drain rejects a committed entry) → R7
read-only case; the scope catching writes at the `deferred_links` flush instead of at the
call → R3's two records cases; `link()` skipping a changed weight → R8; `bulk_link`'s weight
change written but not logged → R8 and R5. {#mutants}

## Files {#files}

`store.py` (`_classify_entity_rows`, `upsert_entity`, `bulk_upsert_entity`, `mark_tracked`;
the `replacing_links` scope and its catch points in `link` (before the buffer append),
`link_many` and `bulk_link`; D3b's no-op and weight-change rules in `link` and `bulk_link`;
`transaction`, `_log_event`, `_log_events`, `LogBehindError`, the spool recovery and its tail
check at the writer's open, the fragment copies at each mutation of `_fragments`),
`ingest_gmd.py` (`_clear_previous_links` returns through the scope; pass 2 and the coref step
hold it), `ingest_records.py` (`clear_record_output`, `apply_record`, the applier at `:484`),
`hook_writes.py` (the drain counts a `LogBehindError` entry applied), `sync.py` (`_sync_one`'s
non-GMD branch keeps an edited plain doc in place through the same path as ingest's keep,
bug-353, never a second copy: today it purges every edge and re-adds, so R3's sync case logs an
`unlink` per link; red-331 A2), `ingest.py` (a content or mtime marker for any
re-deriving pass R1 finds ungated, `#d3-scope`), the AC-6 script
`workflow/measurements/noop-writes-33.1/measure.py` with its output beside it,
`docs/SYSTEM.md` (facts.log: no event for a no-op; events of a transaction land at its
COMMIT). Tests above. {#files-body}

## Specs this changes {#specs-changed}

Task 31.1 R6's re-derive (bug-352, L325 (1)) cleared then rewrote; its tests in
`test_gmd_edit_keeps_anchors.py` pin the final state and `links_cleared` = unlink events, both
kept. `bulk_link`'s docstring ("re-links carry no weight") and `upsert_entity`'s comment are
reworded. No test pins one `link` event per `link()` call (at HEAD `test_log.py:99` and
`test_ingest_sql.py` look for an edge's event, not a count), so D3b changes no existing test.
bug-248's row (deferred post-mod under the pre-mod freeze) is folded here by L536;
its status changes at the merge. In flight on the same files in 0.94.0: 6b's G22 (`daemon.py` watch flush) and G1
(sync ops) touch callers, not these functions; re-read against master at the merge. {#specs-changed-body}

## Risks {#risks}

- SA-1: R1 runs the real `rmx ingest` passes; AC-6 runs the dev store's own data.
- SA-2: R1, R3, R6 and R8 go through `rmx` commands and the daemon's `ingest_path` op; R2,
  R4 and R7's direct cases sit beside them, never alone.
- SA-3: census, done by GREEN and listed in its summary: every `entities` write site
  (`rg -n "INSERT INTO entities|UPDATE entities"`) goes through the classifier or is named as
  out of scope; every read of `entity_links` between a scope's open and its exit (pass 2's
  link resolution, `kept_other_end_sql`, pending-ref binding) is listed with whether it may
  see a kept key's old weight or a removed key before exit; every mutation of `_fragments`
  and `_dirty_fragments` (`link`, `unlink`, `unlink_many`, `bulk_link`, `link_many`,
  `merge_verb_alias`, the partition switch) takes D4's copy, and every other in-process state a
  `transaction()` body writes (counters such as `memory_anchors_kept`, caches, Lance deletes)
  is listed with what a rollback leaves of it. The 8 `transaction()` callers at HEAD
  (`daemon.py:5345`, `:6009`, `hook_writes.py:321`, `ingest_gmd.py:1848`, `ingest.py:421`,
  `:816`, `store.py:4701`, `sync.py:407`) need no change.
- SA-4: D1 adds one keyed read per batch (the id read that already runs, moved first); D3
  reads each kept key's stored weight once, at scope exit, in one query; D4 copies a fragment
  once per transaction at its first change (the dev `mentions` fragment holds about 2 M bits:
  a roaring copy of a few MiB); the spool is a file, so a whole-tree transaction holds no
  events in memory; D3b adds one point read per `link()` on a present key with a non-NULL
  weight, on the per-call path (`rmx link`, `add_concept`'s variants, `link_part_of` in each
  drain, the `denotes` and `same_as` links), measured by AC-6 (c).
- SA-5: no new lock and no new daemon call; every write still runs under `_store_lock`.
- SA-6: each D1 branch has a real state in R2 and R4; D3's exception path is pinned by the
  equality in point 3 and the mutant list; each D4 recovery branch has an on-disk state in R7.
- SA-7: a spool recovery, a failed spool append and a census site a rollback cannot undo are
  each said (stderr line, raised error, GREEN's summary); nothing is skipped uncounted.
- SA-8: handed off with owners: concept descriptions to bug-615, Lance deletes in a rolled-back
  transaction to the lead's row (Q-d), evidence's clear-and-add for an edited doc stays as it
  is (0.1% of bytes).
- SA-9: AC-1 reads byte sizes and `estimated_size`, the measures bug-515 and C4 were found by.
- SA-10: each E line names the defect (bytes grown, slots added, events for a removed link, an
  event in a rolled-back transaction), so a RED that fails for another reason is visible.
- [[spec-lessons#i-decision-against-risks]]: D3 point 1 defers kept keys' weights to exit,
  which is what makes point 3 hold under `bulk_link`'s first-wins mode; D3 leaves evidence's
  clear-and-add, which AC-1 can afford only because an unchanged doc is gated before any clear
  (`#d3-scope`'s last sentence).

## Questions {#questions}

Q-a to Q-c answered by the user on 2026-12-07 (L537); Q-d by the lead's revision brief
("every other question is (a)"), not in L537's list. {#q-lead}

- Q-a (Q283): AC-6's bar for an edit: **(a)** at most 5% of the base's bytes; (b) an exact
  count of the edit's true delta. Answered (a): AC-6. {#q-a}
- Q-b (Q284): the measurement is run by **(a)** GREEN at its sha, committed with the build; (b)
  a `ch-performance-tuner` after the merge. Answered (a): AC-6. {#q-b}
- Q-c (Q285): concept descriptions are last-writer-wins across docs (`COALESCE(excluded.meta,
  ...)`), though `_bulk_add_concepts` says first-wins; 4.4% of repeated concept events in the
  sample flip a description, which D1 still writes: **(a)** a bug row now, decided after AC-6;
  (b) first-wins here. Answered (a): bug-615, outside this task. {#q-c}
- Q-d: a Lance vector delete inside a rolled-back transaction (the batched drops at
  `store.py:3254`, `:7140`, `:7392`) is not undone, and bug-248's row names only the log and
  the bits: **(a)** GREEN's census lists each such site and the lead opens one bug row for
  them; (b) defer Lance deletes to COMMIT here. Answered (a): outside this task. {#q-d}
