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
Head `e1f142b3` (src final at `276a87ad`). Commits: `d10a0079` (D1-D4), `36624be7` (the GMD
content-hash write logs its `entity` event; AC-6 script), `e470a55c` (a rollback drops the read
caches; the script ingests in a child), `87220f4a` (A2's test, before its fix), `276a87ad` (A2's
fix; bug-665), `e1f142b3` (the test mutant m02 asked for). Tallies (all mini lanes):
`green-331-276a87ad`: RED's four files whole + `test_ingest_adr.py` + `test_rank_modifiers.py` +
`test_instruction_units.py::test_a_plain_markdown_file_keeps_its_path_name` (the files A2 touched)
**115 passed, 1 xfailed** (R5 `apply_log_delta-onto-a-copy`, strict xfail bug-247);
`green-331-e1f142b3`: `test_reupsert_staleness.py` **23 passed** (`e1f142b3` adds one test and no
`src`). Earlier: `green-331-d10a0079` 95 passed, 1 failed (R3 `bridge-memory-coref`, below), 1
xfailed; `green-331-36624be7` 96 passed, 1 xfailed. {#head}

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
- **A2 (AC-6 (a)'s residue 2 and 3).** The ADR pass (`ingest.py`, "code+docs: markdown/adr")
  takes the GMD pass's doc row, named by `markdown_doc_name(..., lenient=True)`, and upserts a row
  only when there is none; `_build_adr_record` writes onto that name with no meta (its evidence
  keyed by the relpath). `markdown_doc_name(lenient=True)` (the `rmx ingest` route, where the GMD
  pass ran leniently) names a file with `id:` and no `gmd:` by its id, as the lenient parse does;
  `rmx sync` keeps the strict rule (superseded: [[#fix-331b]], one rule, A5). Test (mine): `test_a_reingest_remakes_no_relpath_twin`
  [`adr-doc`, `lenient-id-doc`] in `test_reupsert_staleness.py`, seen failing at `87220f4a`
  (`green-331-87220f4a`): E `adr-doc: an unchanged re-ingest logged 6 event(s) [('entity',
  'docs/adr/0001-walrus-store.md'), ..., ('tombstone', ...), ('unlink', ...)]; relpath rows left:
  [...]` and E `lenient-id-doc: an unchanged re-ingest logged 1 event(s) [('tombstone',
  'docs/stance.md')]`. (1), the duplicate id, is bug-665 (registry `#new`).
- **AC-6.** [[#ac-6]].

{#per-ac-body}

## AC-6 measurement {#ac-6}

`workflow/measurements/noop-writes-33.1/measure.py`, run with `.venv-eval/bin/python -I` on a
copy of the dev store's `catalog.read.duckdb` and `facts.log` (2.7 GB, 775 MB) under a
`mkdtemp()` root, `HOME` / `RMX_HOME` scratch, no daemon, no hub, `HF_HUB_OFFLINE=1`; the corpus
is `git archive 3fdab570` (the same tree for every code sha), warmed by one `rmx ingest`; each
ingest runs the CLI's in-process leg in a child `python -I`. Outputs beside it:
`base-3fdab570.json`, `green-e470a55c.json` (before A2), `green-276a87ad.json` (final), and (a)'s
residual events at the final sha, `green-276a87ad-a-residue.jsonl`.

| | base `3fdab570` | `e470a55c` | final `276a87ad` |
|---|---|---|---|
| (a) unchanged: facts.log bytes | 431,523 | 44,495 | 37,544 |
| (a) slots: entities / entity_links / others | +1,082 / +36 / 0 | +12 / +27 / 0 | +2 / +27 / 0 |
| (a) `seq_entities_id` | +1,092 | +10 | 0 |
| (b) registry edit (bug-055 `open` -> `fixed`): bytes | 9,108,754 | 51,804 | 48,716 (0.53%) |
| (c) `link()` present key, non-NULL weight, mean | 2.07 ms | 0.81 ms | 0.79 ms |
| (c) `link()` new key, mean | 2.06 ms | 1.79 ms | 1.69 ms |

**331b re-measure (S2), with the sync legs** (`base-3fdab570-with-sync.json`,
`green-970aa482.json`; same copy, corpus and method; (d) `rmx sync -f` of the tree's 2,333
`.md` / `.py` files unchanged, (e) a second registry row, bug-075, `open` -> `fixed` through
`rmx sync -f` of that file):

| | base `3fdab570` | GREEN `970aa482` |
|---|---|---|
| (a) unchanged ingest: bytes / entities slots / seq | 431,679 / +1,082 / +1,092 | 37,518 / +2 / 0 (bug-665's 234 events, again read) |
| (b) registry edit via ingest: bytes | 9,084,705 | 48,738 (0.54%) |
| (d) unchanged sync: bytes / events | 10,301 / untrack 82 | **0 / none** |
| (e) registry edit via sync: bytes | 8,648,188 (entity 5,397, link 24,404, unlink 24,404) | 7,322 (0.08%: entity 20, link 2, evidence 7 + 4 deletes, 0 unlink) |
| (c) `link()` present / new key, mean | 2.54 / 2.50 ms | 0.95 / 1.93 ms |

(d) found one more no-op write, fixed at `970aa482` ([[#fix-331b]]): `purge_path` logged an
`untrack` for each ignored or unsupported file a sync purged though no row was tracked (82 at
`0bf2d179`, as at the base). (c) ran beside two other measurements and two lanes, so its
absolute numbers are higher than the first run's; the ratio holds.

(b) passes (at most 5%). (c): no rise; the present-key call no longer writes. **(a) is 0
outside bug-665**: every one of the 234 residual events at `276a87ad` (read one by one) belongs
to the two files holding the GMD id `stack-docker`: 221 of their own (35.5 KB) and 13 bug-615
concept-description flips written by their re-derive (2.0 KB); their 27 `entity_links` slots and 2
entity slots are the same re-derive. The other two residues of `e470a55c` (ADR relpath rows,
`stance.md` rows) are gone (A2).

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
  AC-6 (a)'s second residue, fixed by A2.
- **`transaction()` callers** (8 at HEAD): unchanged; `hook_writes.drain` gains the
  `LogBehindError` branch.

{#census-body}

## Mutation table {#mutations}

Per A1: each mutant a scratch commit on `276a87ad` (refs `g331-mut-<id>`, git plumbing, the tree
untouched), its killing test run on its own ref on the mini, one after another; log
`workflow/review-output/g331-mut-<id>.log`. 20 mutants (the spec's list, m02 split by function,
plus m19 for A2's fix): 19 killed, 1 survivor (m02) re-run on the verify set, then killed by a test (killed by tests/test_reupsert_staleness.py::test_a_changed_bulk_upsert_logs_only_its_changed_row E a changed bulk upsert logged [], not one entity event for two.py)
added for it.

| id | mutation (`store.py` unless named) | killing test: failed cases |
|---|---|---|
| m01 | the probe compares `path` only | R4 [tldr-only, meta-only] |
| m02 | `bulk_upsert_entity`'s changed rows not logged | **survived** its test (R5) and the verify set (`g331-mut-m02-changed-not-logged-verify`: 98 passed, 1 xfailed); killed by `tests/test_reupsert_staleness.py::test_a_changed_bulk_upsert_logs_only_its_changed_row` (`g331-mut-m02-changed-not-logged-2`, mutant on `e1f142b3`): E `a changed bulk upsert logged [], not one entity event for two.py` |
| m02b | `upsert_entity`'s changed row not logged | R5 [after-edits, compact-log-then-edit] |
| m03 | a weight change at scope exit not logged | R3 [registry-row-edited, term-weight-changed] |
| m04 | the scope unlinks nothing at exit | R3 [6 cases, incl. body-term-within-a-line, rel-line-removed] |
| m05 | the scope unlinks every key, kept ones too | R3 [7 cases] |
| m06 | first-wins applied to every kept key | R3 [registry-row-edited] |
| m07 | the probe keyed without `partition_id` | R2 [other-partition-new-row] |
| m08 | `mark_tracked` skips any stored path | R6 [new-mtime] |
| m09 | events written to facts.log inside the scope | R7 [7 cases] |
| m10 | the inner scope flushes the spool | R7 [nested-scopes] |
| m11 | a rollback reloads instead of restoring the copy | R7 [fragment-dirty-before-the-scope] |
| m12 | no eviction of a fragment first loaded inside | R7 [fragment-first-loaded-inside-the-scope] |
| m13 | a `.committed` spool appended without the cut | R7 [leftover-committed-spool-half-appended] |
| m14 | the cut made before the tail check | R7 [committed-spool-tail-not-its-prefix] |
| m15 | a post-COMMIT failure returned as a plain `OSError` | R7 [append-after-commit-fails-read-only, drain-counts-a-log-behind-entry-applied] |
| m16 | scope keys caught at the `deferred_links` flush, not at `link()` | R3 [body-term-within-a-line, term-weight-changed] (not the two records cases the spec names: their edit keeps no key, so the flush order is invisible there; the GMD pass's `link()` calls inside sync's outer buffer catch it) |
| m17 | `link()` skips a changed weight | R8 [link-at-a-null-or-equal-weight] |
| m18 | `bulk_link`'s weight change written, not logged | R8 [bulk_link-update_weight-weight-change] |
| m19 | `ingest.py`: the ADR pass upserts its relpath row again | `test_a_reingest_remakes_no_relpath_twin` [adr-doc] |

## Fix round 331b (bsd-331 pass 1; A3-A5) {#fix-331b}

rel: implements -> [[agent-brief-green-331#amendments]]
rel: depends-on -> [[impl-red-331b]]

red-331b merged at `2984c6bc`, then at `b295e186` (M2's assertion changed by A5); its tests
unchanged by me. Commits: `d69e0976` (B1, B2, S1, M2), `ec53cd18` (the S1 list renamed off a
Store method it shadowed, `_log_pending`; a cancelled sync ingests the markdown it gathered;
AC-6 legs (d), (e)), `0bf2d179` (A5's naming rule; my A2 test's id-only case to it). Tallies at
`0bf2d179` (mini): `green-331-0bf2d179` (RED's 33.1 and 331b files whole): **113 passed, 1
xfailed** (R5, bug-247); `green-331-0bf2d179-touched` (`test_ingest_adr`, `test_rank_modifiers`,
`test_sync_gmd_routing`, `test_sync_and_extras`, `test_sync_semantic_bulk`,
`test_sync_fails_loudly`, `test_ingest_markdown`, `test_gmd_frontmatter_refusal`,
`test_hook_writes`, `test_instruction_units::test_a_plain_markdown_file_keeps_its_path_name`):
**229 passed**. After the S2 fix, at `e6c4079e` (src as `970aa482`): `green-331-e6c4079e`
(`test_reupsert_staleness`, `test_gmd_edit_keeps_anchors`, `test_purge_path_batched_lance`,
`test_lance_drop_failures_loud`, `test_sync_and_extras`: the files of the touched
`purge_path`) **120 passed**. An earlier pair at `d69e0976`: 10 failed (the `_log_pending` shadow), and 2
(cooperative cancel; the README guard, A5's question). {#fix-331b-head}

- **B1.** `ingest.adr_doc_ids(s, files)`: THE ADR lookup, used by the ingest ADR pass and by
  `sync._sync_paths`. A walked or touched ADR file is found by the name the GMD pass gives its
  doc (a row made only when there is none); every other ADR of the partition by its doc-level
  row's PATH (`_is_adr_file`), a GMD row first, never a `::` row. The name scan
  (`name LIKE '%/adr/%'`) and the relpath lookup are gone. Test: red-331b B1 [4 legs].
- **B2 (A4 (3)).** `sync._sync_one` sends every `.md` and `.gmd` file to the GMD dispatch, and
  `_sync_paths` calls `ingest_gmd_paths(..., lenient=True, project_root=...)`: the same lenient
  pass `rmx ingest` runs, so a plain doc's anchors are re-derived under `replacing_links` (a
  changed anchor's edges replaced, an unchanged one writes nothing). The plain-doc
  keep-in-place branch is gone (markdown no longer reaches the purge branch).
  `ingest_records._purge_gone_subs`, called by `clear_record_output` on both routes: the
  record's previous `<rel>::*` rows it no longer produces are purged; unchanged ones are kept
  and write nothing (evidence's clear-and-add stays, A4 (1)). A cancelled sync now ingests the
  markdown it gathered (`sync_files`' contract; each plain doc took its own write before).
  Tests: red-331b B2-1 [4 legs], B2-2; `test_sync_files_cooperative_cancel` holds.
- **S1.** A Store keeps `_log_behind`, its `.committed` spools from a failed post-COMMIT
  append. `_catch_up_log` appends them in order (`_publish_committed_spool`, the writer
  open's own per-spool rule) before the next facts.log append outside a scope and before a
  transaction's publish; still failing, the new lines queue behind them as one more
  `.committed` spool (its recorded size past theirs) and `LogBehindError` is raised, so no
  append ever puts the log past a recorded size. The three texts (`LogBehindError`'s
  docstring and message, the publish failure's stderr line, `hook_writes.drain`'s log line) now
  say "the next facts.log append or writer open", which the code does. Tests: red-331b S1
  [2 legs]; R7's read-only and drain cases.
- **S3.** No change (the status line worked); red-331b's guard passes.
- **M2 (A5).** `ingest_gmd.frontmatter_doc_id(fm)`: THE naming rule, shared by `parse_gmd`
  (strict and lenient) and `ingest.markdown_doc_name`: a GMD file (`gmd:` key) by its string
  `id:`, every other markdown file by its path. A5 reverses A2's id naming on the ingest
  route; L329 (2)'s guard stands. Tests: red-331b M2 [2 legs]; my
  `test_a_reingest_remakes_no_relpath_twin[lenient-id-doc]` now asserts one `docs/stance.md`
  row.
- **S2.** AC-6 legs (d), (e): [[#ac-6]]. (d) caught `purge_path` logging `untrack` with
  nothing tracked; `970aa482` logs it only for a tracked row it deleted. Test (mine):
  `test_purge_path_logs_untrack_only_for_a_tracked_row` (`test_reupsert_staleness.py`).

Mutants (A1's queue on `0bf2d179`, refs `g331-mut-<id>`, logs `g331-mut-<id>.log`), one per
fix site, all killed:

| id | mutation | killing test: failed cases |
|---|---|---|
| b1 | `adr_doc_ids` finds the partition's ADRs by name, not path | B1 [all 4]: E `the rmx sync of the edited citer left 0 related-to(adr/0001) link(s) and 0 evidence row(s), not (1, 1)` |
| b2a | sync routes only GMD-fronted `.md` to the GMD pass | B2-2: E `the unchanged anchor(s) ['docs/zoo.md#_h2'] logged [('unlink', ...)...]` |
| b2b | `_purge_gone_subs` purges nothing | B2-1 [all 4] |
| b2c | `_purge_gone_subs` purges every sub-row | B2-1 [all 4], at its fixture line (the first ingest's subs purged right after their upsert) |
| s1a | no catch-up before an append outside a scope | S1 [an-upsert-outside-a-transaction] |
| s1b | no catch-up before a transaction's publish | S1 [the-next-transaction-commits] |
| m2 | `frontmatter_doc_id` takes any `id:` | M2 [both legs]: E `0 doc row(s) docs/stance.md after rmx sync, not 1; 1 id-named practice-walrus-stance row(s)` |
| s3 | `rmx daemon status` lists no refused spool | S3 |
| u1 | `purge_path` logs `untrack` unconditionally (the code at `0bf2d179`; commit `274b1a8b`) | `test_purge_path_logs_untrack_only_for_a_tracked_row`: E `a sync of an untracked unsupported file logged [('untrack', .../notes/scratch.xyz), ...]` (its seen-failing run) |

{#fix-331b-body}

## A6: bsd-331 pass 2's P2-S1 and P2-S2 {#a6}

rel: implements -> [[agent-brief-green-331#amendments]]

- **bug-669 (P2-S1).** `ingest_gmd_paths(cancel_check=...)` asks before each doc's pass 1; a
  cancel stops the batch between docs, the docs begun take pass 2, the rest are listed in
  `IngestStats.cancelled_unstarted` (nothing written, no hash). `_sync_paths` passes its
  cancel in; the report carries `unstarted` (never reached by the walk, or gathered and not
  begun by the batch) and `unfinished` (touched, but a cancel stopped the pass that stamps
  them); both are counted in the sync log line, and `flush_queue` re-queues both with the
  refusals, so a cancel loses no path. The `sync.py` comment now says this.
  `test_sync_files_cooperative_cancel` is restated to the contract, through `flush_queue`,
  [in-the-walk, in-the-markdown-batch]: the begun docs ingested, nothing stamped, every
  unstarted and unfinished path back on the queue.
- **bug-670 (P2-S2).** `test_purge_path_logs_untrack_only_for_a_tracked_row`
  [untracked-unsupported-file, tracked-file-deleted]: the second case (a tracked file deleted
  and synced logs exactly its `untrack`) fails a never-log `purge_path`, the first an
  always-log one (u1).

Run once at `8dc919af` (one lane start, `green-331-8dc919af`): `test_sync_and_extras.py`
(the cancel test's two legs with it), the bug-670 test's two cases, `test_sync_gmd_routing.py`,
`test_sync_fails_loudly.py`: **56 passed**. Rows bug-669 and bug-670 are in the registry's
`#new` table, `open` until the merge records them fixed on master (R162). {#a6-body}

## Spec issues {#spec-issues}

spec issues: (1) R3 `bridge-memory-coref` needs the content-hash meta write logged (above);
resolved in `src`, the test unchanged. (2) AC-6 (a) could not reach 0 on the real tree: three
pre-existing mechanisms; A2 fixed two here and made the third bug-665. (3) A sync of an edited
plain `.md` no longer purged its record sub-entities: bsd-331 B2, fixed in [[#fix-331b]] on both
routes. (4) The spec's mutant
list names R5 for "a changed row not logged"; on the bulk path no RED fixture changes a row, so
m02 survived until GREEN's own test (killed by tests/test_reupsert_staleness.py::test_a_changed_bulk_upsert_logs_only_its_changed_row E a changed bulk upsert logged [], not one entity event for two.py). (5) R3's two records cases cannot see m16 (killed by tests/test_gmd_edit_keeps_anchors.py::test_an_edited_doc_writes_only_its_edge_delta E body-term-within-a-line: 4 unlink events for an edit that removed 2 link(s), mutant eff99f93) (the spec names
them); R3's GMD cases kill it. (6) Fragment copies are taken at first access inside a
transaction, so the daemon's per-doc commit windows copy a touched fragment once per window; not
measured separately (AC-6 runs the CLI's one-transaction route): bsd-331 M1 (60 ms `mentions`,
20 ms `lead` per transaction), not in fix round 331b's scope. (7) 331b: a plain `.md` file
stamped by an older sync's plain-doc branch and unchanged since is skipped by sync's mtime gate
(`_gmd_route_pending` sniffs for `gmd:` only), so it reaches the lenient pass at its next edit
or `rmx ingest`, not at the next sync. {#spec-issues-body}

## Open {#open}

- bug-665 (duplicate corpus id), opened here; the class fix is its row's.
- bug-616 (Lance deletes in a rolled-back transaction): the sites are in [[#census]].
- bsd-331 M1 (fragment copy at first access): the lead's.
- Nothing else open.

## Self-audit {#self-audit}

```
SA-1 real:     measure.py on a copy of the dev store: `rmx ingest <tree>` unchanged 431,679 ->
               37,518 bytes, all of them bug-665's; a registry edit via ingest 9,084,705 ->
               48,738; an unchanged `rmx sync -f` of 2,333 files 10,301 -> 0; a registry edit
               via sync 8,648,188 -> 7,322 (base-3fdab570-with-sync.json, green-970aa482.json). Rollback / spool / LogBehindError on a throwaway store
               (scratch diag): log byte-identical, fragment equal and still dirty; a read-only
               facts.log raised LogBehindError(committed=True) and left
               facts.log.txn.committed.954, appended at the next writer open (stderr line).
SA-10 power:   RED's E lines at 2f4375c0 / 85cdcf16 / 825664a2 ([[impl-red-331#tests-table]]).
               test_reupsert_staleness.py::test_a_reingest_remakes_no_relpath_twin fails at
               87220f4a: E adr-doc: an unchanged re-ingest logged 6 event(s) [...] (and
               lenient-id-doc: 1 tombstone). test_a_changed_bulk_upsert_logs_only_its_changed_row
               fails on mutant m02 (b9b48caf): E a changed bulk upsert logged [], not one entity
               event for two.py.
SA-8 handoff:  Lance deletes in a rolled-back transaction -> bug-616 (sites listed in #census);
               bug-247 -> R5's xfail (31.2); AC-6 (a)'s duplicate-id residue -> bug-665.
```

{#self-audit-body}
