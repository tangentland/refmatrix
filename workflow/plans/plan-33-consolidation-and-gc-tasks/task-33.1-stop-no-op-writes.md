---
gmd: "0.1"
id: task-33.1-stop-no-op-writes
title: "Task 33.1: stop no-op writes: an unchanged entity upsert writes nothing, and a re-derive writes only the difference of a doc's edge set, to the catalog and facts.log"
tags: [task, plan-33, facts-log, catalog, upsert, re-derive, row-1o]
metadata:
  node_type: task
  status: drafting
  plan: plan-33-consolidation-and-gc
  kind: feature
  pop_row: 1o
  created: 2026-12-07
---

# Task 33.1: stop no-op writes {#root}

> Plan: [[plan-33-consolidation-and-gc]] step 33.1 · POP row 1o · kind: feature (RED and GREEN
> apart) · rulings L444, L449, L535 · bug-515, bug-517 · read at `f34e32e7`; every line cited
> was checked there. 33.4 and 33.5 are measured after this task ([[plan-33-consolidation-and-gc#order]]).

rel: part-of -> [[plan-33-consolidation-and-gc]]
rel: implements -> [[plan-33-consolidation-and-gc#steps-table]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c1]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c4]]
rel: derives-from -> [[bug_registry#bug-515]]
rel: derives-from -> [[bug_registry#bug-517]]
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
weight they had, 233 at another), evidence 0.1%. {#why}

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
writes no dead slot either; a rebuild folds the events and writes a fresh catalog (`:9149`). {#d1-rules}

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
   `weighted_link`, `link_many`, `bulk_link` in both modes, the `deferred_links` flush) whose
   key is in `keys` is not written; the scope records the weight the write sequence would leave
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
writes). Evidence is out of the diff for an edited doc: `clear_rel_evidence`,
`clear_pending_refs_for_file` and `take_file_evidence` keep their clear-and-add (0.1% of the
bytes). An unchanged doc never reaches a clear: each pass that re-derives a doc is gated on its
content or mtime (the GMD pass on `gmd_content_hash`, the semantic passes on their `pysem:`,
`pssem:`, `sqlsem:` markers, `ingest.py:559`); a pass R1 finds ungated (the markdown records
pass, `_ingest_markdown_semantics`, `ingest.py:3006`, is the one to check) gets a marker of the
same kind. {#d3-scope}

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
  removed, the `link` events the keys it added plus those whose weight changed, no `entity`
  event for an unchanged row, and `entity_links` grows by at most the added keys' slots. {#ac-4}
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
  events by op, slots. Pass: (a) 0 and 0; (b) GREEN's bytes at most 5% of the base's. Printed
  with both shas. {#ac-6}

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
| R3 | `test_an_edited_doc_writes_only_its_edge_delta` [body term added and removed; a term's weight changed; `rel:` line removed; registry row edited; plain doc `**Related:**` edit (records path); bridge memory edit (coref)] | `tests/test_gmd_edit_keeps_anchors.py` | AC-4; the doc's edges and weights equal a fresh store's ingest of the edited version | `AssertionError: <n> unlink events for an edit that removed 1 link` |
| R4 | `test_a_changed_upsert_writes_only_what_changed` [tldr only; meta only; path; protect rise] | `tests/test_reupsert_staleness.py` | AC-3 | `AssertionError: entities slots 4 -> 5 on a tldr-only change` |
| R5 | `test_a_replay_of_the_log_equals_the_catalog` [after R1; after R3's edits; compact-log then edit; `apply_log_delta` onto a copy] | `tests/test_rebuild_from_log.py` | AC-5 | (pass) at HEAD: a guard for D3's weight-change events |
| R6 | `test_mark_tracked_writes_only_a_changed_mtime` [same mtime; new mtime; new path] | `tests/test_reupsert_staleness.py` | D2 through `rmx sync -f` | `AssertionError: track event for an unchanged mtime` |

{#red-table}

**Mutants, each must fail the named test:** the probe compares `path` only → R4 tldr case; a
changed row not logged → R5; a weight change inside the scope not logged → R3 weight case, R5;
the scope unlinks nothing at exit → R3 removed-term case; the scope unlinks a re-written key →
R3 (an `unlink` of a kept key); `bulk_link`'s first-wins applied to a kept key instead of the
clear-and-rewrite weight → R3's fresh-store equality; the probe keyed without `partition_id` →
R2 other-partition case; `mark_tracked` skipping a changed mtime → R6. {#mutants}

## Files {#files}

`store.py` (the classifier, `upsert_entity`, `bulk_upsert_entity`, `mark_tracked`, the
`replacing_links` scope and its hooks in `link`, `weighted_link`, `link_many`, `bulk_link`,
`deferred_links`), `ingest_gmd.py` (`_clear_previous_links` returns through the scope; pass 2
and the coref step hold it), `ingest_records.py` (`clear_record_output`, `apply_record`), the
measurement script, `docs/SYSTEM.md` (facts.log: no event for a no-op). Tests above. {#files-body}

## Specs this changes {#specs-changed}

Task 31.1 R6's re-derive (bug-352, L325 (1)) cleared then rewrote; its tests in
`test_gmd_edit_keeps_anchors.py` pin the final state and `links_cleared` = unlink events, both
kept. `bulk_link`'s docstring ("re-links carry no weight") and `upsert_entity`'s comment are
reworded. In flight on the same files in 0.94.0: 6b's G22 (`daemon.py` watch flush) and G1
(sync ops) touch callers, not these functions; re-read against master at the merge. {#specs-changed-body}

## Risks {#risks}

- SA-1: R1 runs the real `rmx ingest` passes; AC-6 runs the dev store's own data.
- SA-3: census, done by GREEN and listed in its summary: every `entities` write site
  (`rg -n "INSERT INTO entities|UPDATE entities"`) goes through the classifier or is named as
  out of scope; every read of `entity_links` between a scope's open and its exit (pass 2's
  link resolution, `kept_other_end_sql`, pending-ref binding) is listed with whether it may
  see a kept key's old weight or a removed key before exit.
- SA-6: each D1 branch has a real state in R2 and R4; D3's exception path is pinned by the
  equality in point 3 and the mutant list.
- SA-9: AC-1 reads byte sizes and `estimated_size`, the measures bug-515 and C4 were found by.
- [[spec-lessons#i-decision-against-risks]]: D3 point 1 defers kept keys' weights to exit,
  which is what makes point 3 hold under `bulk_link`'s first-wins mode; D3 leaves evidence's
  clear-and-add, which AC-1 can afford only because an unchanged doc is gated before any clear
  (`#d3-scope`'s last sentence).

## Questions {#questions}

- Q-a: AC-6's bar for an edit: **(a, rec)** at most 5% of the base's bytes; (b) an exact count
  of the edit's true delta (needs a reference diff tool). {#q-a}
- Q-b: the measurement is run by **(a, rec)** GREEN at its sha, committed with the build; (b) a
  `ch-performance-tuner` after the merge. {#q-b}
- Q-c: concept descriptions are last-writer-wins across docs (`COALESCE(excluded.meta, ...)`),
  though `_bulk_add_concepts` says first-wins; 4.4% of repeated concept events in the sample
  flip a description, which D1 still writes: **(a, rec)** a bug row now, decided after AC-6;
  (b) first-wins here. {#q-c}
