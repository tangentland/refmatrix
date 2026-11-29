---
gmd: "0.1"
id: impl-task-31-1-r6-anchor-keep
title: "31.1 R6 GREEN: an edit of a GMD doc keeps its anchors and inbound edges, and removes only what the new text no longer names (bug-264, bug-206)"
tags: [implementation-summary, plan-31, task-31.1, bug-264, bug-206, gmd, anchors]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-27
---

# 31.1 R6 GREEN: anchors and their inbound edges survive an edit {#root}

rel: implements -> [[task-31.1-frontmatter-type-refusal#r6]]
rel: implements -> [[task-31.1-frontmatter-type-refusal#r6-removed]]
rel: implements -> [[task-31.1-frontmatter-type-refusal#ac-11]]
rel: depends-on -> [[agent-brief-green-311r6]]

green-311r6, clone `/Volumes/littlebig/refmatrix-green-311r6`, branch `task-31.1-r6-anchor-keep`,
cut from master `7446afae`, RED `4abf9c0f` merged (`94b3cee7`). RED's notes are
`workflow/review-output/311r6-red-notes.md` in red-311r6's clone; they are not committed. GREEN wrote no test and edited
none of RED's. Rulings: L305 (RED's seven traps), L303 (5) (the overlap with I1.d's AC-2).
{#lead}

## What changed {#changes}

- **The narrow purge** (`#r6-body`). `Store.purge_legacy_relpath_doc(rel: str, abs_path: str)
  -> int` (`store.py`) removes only the `doc` row named by the file's relpath, with one
  `purge_entity`, and only when that row's `path` is this file (literal or resolved), as the old
  `purge_path(abs)` selected it. It deletes no `tracked_files` row and logs no `untrack`. Both GMD
  dispatches call it, `sync._sync_one` and `ingest._ingest_markdown_gmd`. That is one helper, so
  I1.d's AC-2 rebase is one site (L303 (5)). {#c-narrow}
- **What the edit removed** (`#r6-removed`). After the whole of pass 1 and before pass 2,
  `ingest_gmd_paths` calls two helpers for every file it (re)wrote:
  - `_stale_gmd_rows(store, path, resolved, doc, *, as_memory) -> list[(id, kind, name)]` selects
    the rows to remove (`#r6-removed-rows`, `#r6-removed-bridge`):
    - every `gmd_node` concept at the path whose name the new parse does not produce. On the
      bridge, only `<id>#…` anchors of the file's own id count, and the memory keep is not
      consulted. On other routes, an anchor a bridged memory owns is excluded
      (`Store._memory_owned_anchor_ids`);
    - on non-memory routes, any GMD `doc` row (its meta has `gmd_version`) whose name is not
      the new id;
    - never a `memory` row.
  - `_remove_stale_gmd_rows(store, rows, stats) -> None` then removes them. For each row:
    1. `Store.take_rel_evidence_at(entity_id) -> list[dict]` deletes every `rel:` evidence row at
       either end and returns them, each with the edge weight read before the delete. Each
       delete is logged as `rel_evidence_delete`.
    2. Each inbound row whose citer is not also being removed becomes one `add_pending_ref` with
       the `#r6-removed-fields` fields:
       - `target_name` is the removed row's own name;
       - `ref` is the link as written, with ` (root-mirror)` stripped;
       - `detail` is the evidence row's own, so a root-level line gets two rows.
    3. Then one `purge_entity` per row, with one batched Lance delete.
  {#c-removed}
- **Counted and printed on every route** (`#r6-removed-how`, L305). `IngestStats` gains
  `anchors_removed: int` and `anchors_removed_names: list[str]`, in `as_dict()` and `report()`.
  `anchors_removed_lines(n, names)` is the one wording, with names capped at 20 and the rest
  counted. The routes that print it:
  - `ingest-gmd` and the bridge print it through `report()`;
  - `rmx sync` prints it on both the daemon and in-process legs through `_say_anchors_removed`,
    from the `_sync_paths` report, which also adds it to the sync-log line;
  - `rmx ingest` prints it through `_ingest`. The list rides on the store
    (`s.gmd_anchors_removed`), as `gmd_pass_failures` does, and is reset per ingest. The daemon's
    `ingest_path` op returns it.
  {#c-report}
- **bug-316 root fix (ruling L308).** `cli._inproc_daemon(root, store)` is a context manager
  that yields a bare `Daemon(root)` with `store` and calls `_close_workers()` in `finally`.
  Before it, the daemon-down `ingest-gmd --as-memory` drain cached a private embed
  `WorkerClient` on `d._embed_worker`, and nothing closed it, which left an `embed_worker` child
  running (F1). Every in-process `Daemon(root)` in `cli.py` now goes through the helper. The
  census is `rg "Daemon\(root\)" src/refmatrix/cli.py`, which finds 6 sites and nothing outside
  `cli.py` but the real daemon:
  - `derive_unstamp_cmd` (`_op_derive_unstamp`);
  - the `ingest-gmd` in-process drain (`_op_embed` via `drain_memory_vectors`);
  - `_run_pagerank` (`_op_pagerank`);
  - `_stamp_derive_pass` (`_op_derive_stamp`, its store close kept inside);
  - `embed --gc` (`_op_embed_gc`);
  - the `embed` batch loop (`_op_embed`).
  {#c-bug316}
- **Replay.** `rebuild_index_from_log` drops the matching `evidence` events at a
  `rel_evidence_delete`, in log order. Without that, a replay would re-add an evidence row the
  removal deleted. {#c-replay}

## Tests and mutants {#tests}

| log | sha | result |
|---|---|---|
| `311r6-green-1` | `8d089cef` | 9 passed; the session exits 1 on an embed-worker leak from RED's two bridge tests (in RED's own logs too: [[#flags]] F1) |
| `311r6-green-mut-<n>` | `mut-311r6g-<n>`, off `bd047816` | table below |

{#tests-runs}

| # | mutation | result (killing tests) |
|---|---|---|
| 19 | sync site calls `purge_path` | killed: `edit_keeps[sync]`, watch leg, `removed_heading[sync]`, `changed_id[sync]` (4 failed) |
| 20 | ingest site calls `purge_path` | killed: the three `[ingest]` legs (3 failed) |
| 21 | narrow purge also purges rows at the path | killed (7 failed) |
| 22 | narrow purge leaves the relpath row | killed: `edit_keeps[sync,ingest]` (2 failed) |
| 23 | not a case (L305) | not run |
| 24 | removal step skipped | killed (5 failed), the bridge leg included |
| 25 | the step removes kept anchors too | killed (8 failed) |
| 26 | no pending row for an inbound edge | killed (5 failed) |
| 27 | stale `doc` row of a changed `id:` kept | killed: `changed_id[sync,ingest]` |
| 28 | step skipped on the bridge | killed: `bridge_a_heading…` |
| 29 | bridge step filtered through the memory keep | killed: `bridge_a_heading…` |
| 30 | bridge removes the memory row of a left id | killed: `bridge_a_changed_id…` |
| 31 | moved to 31.6 (L305) | not run |
| 32 | a removed `doc` row's citers get no pending row | killed: `changed_id[sync,ingest]` |
| 33 | root-mirror row gets no pending row | killed (5 failed) |
| g1 | `take_rel_evidence_at` deletes nothing | killed (5 failed) |
| g2 | the pending row's weight is always `None` | survived on `bd047816`; killed by RED's L313 add (`66c5d6ae`, lane `311r6-l313-g2`: `removed_heading[sync-adr,ingest-adr]`) |
| g3 | `rmx sync` in-process does not print `anchors_removed` | killed: `removed_heading[sync]` |
| g4 | `rmx ingest` does not print it | killed: `removed_heading[ingest]` |
| g5 | bridge judges anchors of any id at the path | survived on `bd047816`; killed by RED's L313 add (`311r6-l313-g5`: `bridge_a_changed_id…`) |
| g6 | `ref` keeps the ` (root-mirror)` marker | killed (5 failed) |
| g7 | non-`gmd_node` concepts at the path judged too | survived on `bd047816`; killed by RED's L313 add (`311r6-l313-g7`: `edit_keeps[sync,ingest]`) |
| r1 | the removal step re-raises `MemoryOwnershipError` for the batch (L322) | killed: both `test_sync_fails_loudly_r2.py::test_s21_removal_step_*` (`311r6-green-mut-r1`) |
| w1 | `_inproc_daemon` closes no workers (bug-316) | killed: `test_memory_bridge.py::test_in_process_bridge_leaves_no_embed_worker_running` (`311r6-green-mut-w1`) |

{#tests-mutants}

## Flags for the lead and the review lenses {#flags}

- **F1, RED fixture leak.** `test_ac11_bridge_*` leak one embed worker each, spawned by the
  in-process `ingest-gmd --as-memory` vector drain. The sandbox reaper fails the session (exit 1)
  even though all 9 pass. The leak is in RED's `311r6-red-2` and `311r6-sim-1` too. That makes it
  a fixture fold for RED, not `src/`. {#f1}
- **F2, the weight is not pinned.** In every fixture the edge weight equals what `None` produces,
  so the weight field of `#r6-removed-fields` is unchecked. A RED add: a citer whose authority
  weight is not 1.0. {#f2}
- **F3, a bridge memory whose `id:` changed.** Only `<new-id>#…` anchors are judged. The old id's
  anchors stay with the old memory row, which is never removed here (`#r6-removed-bridge`).
  Nothing pins that, either way. {#f3}
- **F4, the `gmd_node` filter is defensive.** No non-GMD concept carries a GMD file's path today,
  so dropping the filter is not observable. {#f4}
- **F5, unpinned additions; no mutant was run, because no test reaches them:**
  - the `rel_evidence_delete` replay handler;
  - the `ingest_path` daemon op's `anchors_removed` fields (there is no daemon `rmx ingest` leg);
  - the path guard in `purge_legacy_relpath_doc`;
  - on non-memory routes, the exclusion of a memory-owned anchor.

  Each needs a RED case if it is to be held. **Closed by L321:** red-311r6's `048d5260` pins
  all four. Its mutants were killed on red's lanes, read from the logs and not re-run:
  - a (`6e6fb928`, `311r6-l321-mut-a`): the log rebuild differs from the catalog;
  - b1, b2, b3 (`313e9035`, `5e443b7f`, `14711c9b`): the `ingest_path` op result's count, its
    names, and its per-op reset;
  - c (`1a50d677`): "B's sync purged the relpath row A's file owns";
  - d (`8ed5b4e7`): "a non-memory ingest removed x#two, which memory x owns".
  {#f5}
- **F6, `purge_entity`'s `tracked_files` delete is dead code.** It runs after the `entities`
  row is deleted, so its sub-select finds no path. That is why mutation 23 (L305) cannot be
  seen, and why `#r6-tracked` holds today. A fix to that clause would make every narrow purge and
  every removal delete the file's tracked row. Registered as bug-350 (L321); it is not this
  task's. {#f6}
- **F7, a batch-wide refusal.** On non-memory routes the removal step can raise
  `MemoryOwnershipError`, when a memory owning a candidate anchor has unreadable metadata. In
  `_sync_paths` that fails the whole batch, not just the path, which is not 26.2 r2 #s2-1's
  per-path refusal. It is rare (no live case is known), and loud. **Fixed under L322**
  (`6bda9a57`). `ingest_gmd_paths` catches the error per file, so that file's removal is
  skipped, its anchors are kept, and pass 2 and the content hash skip it. The file is named in
  `IngestStats.memory_ownership_refused` (`[path, message]`) and printed in `report()`.
  - `_sync_paths` adds it to `memory_ownership_errors` and does not touch it. `raise_if_refused`,
    the daemon's recorded error and the flush's requeue therefore treat it exactly as
    `_sync_one`'s refusals.
  - `_ingest_markdown_gmd` raises it through `raise_if_refused` after the batch.

  The twins are red-311r6's `ea46531c` (`test_s21_removal_step_*`). Mutant r1, which re-raises
  for the batch, fails both twins (`311r6-green-mut-r1`): "docs/y.md was not synced: x's
  refusal took the batch". The error's text names the step that raised it ("the GMD removal step
  for '<path>'"), not `purge_path(...)`, which never ran (lead's ruling on red's nit). It goes
  through `Store._memory_owned_anchor_ids(..., caller=)`; `purge_path` keeps its old text. {#f7}
- **F8, plain markdown on `rmx ingest`.** A lenient doc's id is its relpath, so the narrow purge
  removed that doc row on every re-ingest, and its inbound edges went with it.
  - **Correction (bsd-311r6 r1 B2, L325 (2)).** This summary first called that "strictly less than
    today's whole-path purge". That was wrong. At base the citer was re-derived on the same
    ingest and its edge came back. Under R6 the citer is resume-skipped, so the edge was lost for
    good (bug-353).
  - **Fixed** in the L325 fold ([[#fold-l325]]): the narrow purge skips a row whose meta carries
    `gmd_version`.
  {#f8}

{#flags-body}

## The L325 fold (bsd-311r6 r1, DIRTY 2B/2G/4M) {#fold-l325}

Red-311r6's RED is `cf0d6b7d`, fast-forwarded. GREEN is `af642394`, then `4e290ca0`.

- **B1, bug-352.** Before pass 2 of each re-derived (not skipped, not refused) doc,
  `_clear_previous_links(store, row_ids, file)` unlinks the previous version's GMD links on the
  kept rows (the doc row and its anchors):
  - `mentions`, `titles`, `aliases` and `lead` into the row;
  - `part-of` and `imports` out of it;
  - its own outgoing `rel:` edges, found by the file's `rel:` evidence before
    `clear_rel_evidence`.

  `coref` is cleared in pass 1, just before it is rewritten.

  `same_as` is not cleared. The ADR alias is a function of the doc id, so an in-place re-derive
  cannot leave a stale one, and canon `same_as` links on the row are not the GMD pass's.

  What is kept:
  - inbound edges (their linkages are not on the list);
  - every link whose other end is a learned `query/…` concept;
  - on the into-linkages, a link whose concept is pinned. That includes a concept pinned through
    the canonical its `same_as` names: `rmx add concept note-manual` pins `note_manual`, and
    `rmx link note-manual X` links the unpinned variant `note-manual`. RED's plant has exactly
    that shape, and so would a real user's manual link.

  The deletes go through the new `Store.unlink_many(rows) -> int`: one set-based `DELETE …
  USING`, the bits cleared in the bound partition's fragments, and one batched `unlink` log
  write. They are counted on `IngestStats.links_cleared`, which `report()` prints.
- **B2, bug-353.** `purge_legacy_relpath_doc` returns 0 for a row whose meta carries
  `gmd_version`. That is a lenient doc's own doc-id row, and the GMD pass updates it in place.
- **G1 and M2.** `_ingest_markdown_gmd` no longer raises. A raise inside `ingest_path`'s
  transaction rolled back the healthy docs and aborted the passes after it. Instead:
  - the per-path refusals ride on `s.gmd_memory_ownership_refused`, reset per op like
    `gmd_anchors_removed`, and on the daemon `ingest_path` op's `memory_ownership_errors`;
  - `cli._ingest` raises `Error: ingest failed: <refusal_summary>` (exit 1) after the whole
    ingest committed.
- **M3.** The `ingest-gmd` command takes its stats from `_ingest_gmd_sync(with_stats=True)` and
  raises `Error: ingest-gmd failed: …` after printing the report.
- **M1.** `rmx watch`'s `on_batch` prints `anchors_removed`.
- **G2.** RED's case kills `5b49d06d`; no src change was needed.
- **M4.** As ruled: a stated under-match, report only.

| # | mutation (off `4e290ca0`) | result |
|---|---|---|
| b1a | the pass-2 clear skipped | killed: "the old version's links survived the edit" (all four kinds) |
| b1b | the `rel:` evidence-key part dropped | killed: `depends-on adoc->cdoc` survived |
| b1c | the protected / `query/` exemption dropped | killed: `learned query/zanzibar` lost |
| b1d | `part-of` not cleared | killed: `part-of child->#sec` survived |
| b1e | `mentions` not cleared | killed: zanzibar and zebrafish survived |
| b1f | the canonical-pin clause dropped | killed: `manual note-manual` lost |
| u1 | `unlink_many` deletes no row | killed (b1a's E line) |
| b2 | the `gmd_version` skip dropped | killed: `[('ingest 1', 2), ('ingest 2 (no edit)', 0), …]` |
| g1 | `_ingest` ignores the refusals | killed: "`rmx ingest` exited 0 over a refused path" |
| m3 | `ingest-gmd` ignores the refusals | killed: "exited 0 over a refused doc" |
| m1 | the watch print dropped | killed: no `anchors_removed` in the batch line |

{#fold-mutants}

Focused set on `4e290ca0` (`311r6-fold-focused`): **567 passed, exit 0, no leak line**. It covered:
- L318's set (the R6 file, `test_bug216_remedy_r1` / `_l86`, `test_memory_bridge`, bug-316's three
  files, `test_sync_gmd_routing`);
- `test_sync_fails_loudly_r1` and `_r2`;
- `test_coref`, `test_watch`, `test_memory_compile_remedy_r1` and `test_save_state_embeds_memories`,
  the other files that reach the changed paths;
- the nine repo guards.

Each mutant was run on its killing test; the logs are `311r6-fold-mut-<n>`. RED's two files on
`4e290ca0` (`311r6-fold-green-2`) gave 35 passed, exit 0, no leak line.

Nothing on the fold's delete path is unpinned now:
- **The `coref` clear** is pinned by RED's
  `test_b1_bridge_coref_links_of_the_old_version_go_and_another_memorys_stay`
  (`RMX_INGEST_COREF=1`; `a429d85e` / `4a3cda81`).
- **`unlink_many`'s fragment-bit discard** is pinned by RED's `b780f4a4`,
  `test_b1_query_path_drops_the_old_body_term_after_an_edit[in-process|daemon]`. Through
  `rmx query --explain`, `mentions:zanzibar` no longer returns `adoc#sec` after the edit, and
  `mentions:quokka` does. RED's discard-off mutant `38903037` fails both legs
  (`311r6-query-mut`).

{#fold-unpinned}

**L326 and L328 (the delete's key).** L326 asked for the delete to be keyed on a link's
provenance, never on the row's `protected` flag.
- **Rows keep their pin.** The clear never reads the kept row's own pin. A pinned anchor keeps its
  pin and its row and loses its stale GMD links. That is RED's `b8f32cf1` case `[sync-True]`
  (`rmx protect adoc#sec` before the edit).
- **What the catalog records.** For the body-link types (`mentions`, `titles`, `aliases`, `lead`,
  `coref`, `part-of`, `imports`) it keeps no provenance: `rmx link` writes no evidence row, and
  the GMD pass writes none for these either. Only `rel:` edges carry evidence (`rel: …` detail
  rows), so those are the only ones keyed on evidence.
- **The ruling.** L328 (amending L326) rules that for those types the pin is the provenance, per
  the documented `rmx link` / `--no-protect` contract:
  - a default `rmx link` pins its ends and survives;
  - a `--no-protect` link is indistinguishable from a GMD one and is cleared;
  - a learned `query/…` concept's link survives.
  RED's `4bfd50ea` pins that contract.
- **The coref clear** is pinned by RED's `a429d85e` / `4a3cda81`
  (`test_b1_bridge_coref_links_of_the_old_version_go_and_another_memorys_stay`,
  `RMX_INGEST_COREF=1`).

RED's two files on the merged head `7fb2924c` (`311r6-l328-green`, source unchanged from
`4e290ca0`): **37 passed, exit 0, no leak line**. On the merged head `d1e0928d` (RED's
`b780f4a4` merged; source still `4e290ca0`), the same two files (`311r6-b780-green`): **39 passed,
exit 0, no leak line**. {#fold-l326-l328}

## R6 fold 2 (L330; bsd-311r6 confirm-lite on `b780f4a4`, DIRTY 2B) {#fold-l330}

RED is red-311r6's `69c0a35a` (test-only on `55570de7`). GREEN's source is `21bf851f`; the merged
head is `9e6d42cc`.

- **c-B1: one keep rule for both directions of the clear.** `ingest_gmd.kept_other_end_sql`
  decides it, judged on the link's OTHER end. The link is kept when that end is either:
  - a learned `query/…` concept; or
  - pinned (directly, or through its `same_as` canonical) and NOT one of the re-derived doc's own
    rows.

  So the doc's own `part-of child -> parent` is cleared whatever either row's pin (L326, the
  `[sync-True]` case). A default `rmx link --type part-of|imports <d>#sec <other>` survives every
  route. The comment that said the `out_of` leg's other-end pin "says nothing about who made the
  link" is gone. **Stated under-match:** a default manual link between two rows of the same doc
  is cleared (the catalog has no provenance for it).
- **c-B2: the record clears its own old output first.** `ingest_records.clear_record_output`
  runs in `apply_record` and in `bulk_apply_records`, for `doc_kind == "doc"` records only.
  Before the record's links are replayed, the rows it rewrites (the doc row and its
  sub-entities) lose that record's previous output:
  - its relpath-keyed evidence, removed by the new `Store.take_file_evidence(file, entity_ids)`.
    That logs `evidence_delete`, which `rebuild_index_from_log` applies like
    `rel_evidence_delete`;
  - the links that evidence names;
  - the evidence-less `mentions` on its sub-entities.

  The same keep rule applies, on the concept end.
- **c-M1: only links that were there are counted and logged.** `unlink_many` deletes every item
  but counts and logs only the links whose bit was set.
- **Handed off and ruled:**
  - c-S1 is bug-354 (`memory link` pins), after the merge.
  - c-M2 is a stated under-match.
  - c-M3 goes to 31.6 R5.

RED's two files on `9e6d42cc` (`311r6-f2-green`): **41 passed, exit 0, no leak line**.

| # | mutation (off `9e6d42cc`) | result |
|---|---|---|
| k1 | the `out_of` leg keeps nothing | killed: `default part-of #sec->other` and `default imports #sec->other` lost |
| k2 | the outside-the-doc's-rows clause always true | killed (`[sync-True]`): `part-of child->#sec` survived on the pinned anchor |
| k3 | the `into` leg keeps nothing | killed: the manual, learned and default links lost |
| r1 | `clear_record_output` does nothing | killed: "related-to links are [ref/x.md, ref/y.md], not y.md only" |
| r2 | the bulk applier skips the clear | killed (the same E line; `rmx ingest` uses the bulk applier) |
| r3 | `apply_record` skips the clear | **survived**: equivalent on today's routes (below) |
| m1 | `unlink_many` counts and logs every item | killed: "logged 1 `unlink` event(s) for the … link that was already gone" |
| e1 | `take_file_evidence` deletes no row | **survived**: no test asserts the evidence rows |
| s1 | the sub-row `mentions` clear dropped | **survived**: no test asserts it; the whole R6 file passed |

{#fold-l330-mutants}

**r3 is equivalent today.** `apply_record` (through `_ingest_markdown_semantics`) runs only on
`rmx sync` and the watch flush. There every row it rewrites is fresh:
- a plain `.md` goes through `_sync_one`'s whole-path purge;
- a GMD doc's relpath row goes through the narrow purge.

The lenient kept row exists only on `rmx ingest`, which uses the bulk applier (r2). The clear in
`apply_record` stays for parity, so the two appliers cannot drift.

**e1 and s1 are unpinned paths.** red-311r6 adds cases for them only if the lead rules it.

{#fold-l330-unpinned}

Focused set on `9e6d42cc` (`311r6-f2-focused`): **588 passed, exit 0, no leak line**. It ran the
fold-1 set plus the record-applier tests:
- `test_bug117_rebuild_non_concept`
- `test_ingest_sql`
- `test_ingest_pseudo`
- `test_sync_semantic_bulk`

{#fold-l330-verify}

**The three pins (red-311r6's `8ed6009d`, test-only on `21bf851f`, carrying `69c0a35a`).** They
cover e1, s1 and the c-M1 count:
- `test_pin_an_edit_deletes_the_old_versions_evidence_rows_and_leaves_none_dangling` (e1);
- `test_pin_an_edit_clears_a_sub_rows_old_mentions_and_keeps_its_siblings` (s1);
- `test_pin_links_cleared_counts_only_the_links_that_existed` (`links_cleared` == the logged
  unlink events).

Each kills its mutant on red's lane. `8ed6009d` does not hold this summary's commits, so it was
merged at `c5b0adeb`, not fast-forwarded; the source is still `21bf851f`.

On `c5b0adeb`:
- **RED's two files** (`311r6-pins-green`): 44 passed, exit 0, no leak line.
- **One mutant per L330 item** (`311r6-pins-mut-*`), each killed:
  - k1 (c-B1 keep rule): `default part-of / imports #sec->other` lost;
  - r1 (c-B2 record clear): "related-to links are [ref/x.md, ref/y.md], not y.md only";
  - m1 (c-M1 count): "logged 1 `unlink` event(s) for the … link that was already gone".

My own e1 and s1, rebuilt on `b135ae15` and run against red's pins (`311r6-pins-mut-e1` / `-s1`),
are both killed:
- e1 (`2f42a3c1`, `take_file_evidence` deletes no row): "p.md's old `Related: x.md` evidence row
  survived the edit";
- s1 (`7d02ca8d`, the sub-row mentions clear off): "Walrus's old mentions survived the edit:
  ['Lagoon', 'Ocean', 'paddle', 'swim']".

**r3 is accepted by the lead as an equivalent mutant.** r3 drops the clear from `apply_record`.
That applier runs only through `_ingest_markdown_semantics`, on `rmx sync` and the watch flush,
and every row it rewrites there is fresh:
- a plain `.md` is purged whole by `_sync_one`;
- a GMD doc's relpath row is taken by the narrow purge.

The one kept row, a lenient doc's, exists only on `rmx ingest`, which applies records through
`bulk_apply_records` (pinned by r2). The clear stays in `apply_record` so that the two appliers
cannot drift.
{#fold-l330-pins}

## L333: the small fix before the merge {#fix-l333}

bsd-311r6's probe-only confirm on `b135ae15` is GO. GREEN's source is `802a40c4`; red-311r6's RED
is `1437a285`, test-only on `1ef7d7b8`; the merged head is `5abeb24d`.

- **(1) f2-S1: evidence that belongs to someone else stays.** `Store.take_file_evidence(file,
  entity_ids, *, keep_concepts=())` never takes:
  - a row whose concept side is in `keep_concepts`, the concepts the keep rule keeps (so a kept
    link keeps its evidence);
  - a row whose `detail` starts `learned from grep`. `learn_grep_hits` writes those rows under the
    same file relpath.

  `clear_record_output` works out which concepts are kept before it takes any evidence. It never
  unlinks a link that also carries a learned evidence row.
- **(2) f2-M1: count and log what the delete took.** `unlink_many` reads the `entity_links` rows
  that match its items, deletes them, and logs one `unlink` for each of exactly those rows.
  It returns that count, so `links_cleared` counts the same rows. A row whose fragment bit had
  drifted away is logged too, so a replay drops it; the fragment bits no longer decide the
  count.

Results on `5abeb24d`:
- **RED's two files** (`311r6-l333-green`): 45 passed, exit 0, no leak line.
- **One mutant per clause** (`311r6-l333-mut-*`), each killed:
  - s (`83940086`, `take_file_evidence` takes learned rows): "the grep-learned (link, evidence)
    on docs/p.md changed across the edit: (1, 1) -> (1, 0)";
  - m (`a712af0f`, `unlink_many` logs from the fragment bit again): "the drifted row was deleted
    with 0 `unlink` event(s), not 1".

{#fix-l333-body}

## Verify set {#verify}

Importers of `sync`, `ingest`, `ingest_gmd`, `store`, `cli` and `daemon` (304 files, the nine
repo guards and the R6 file included), on `bd047816`, as two shards: `311r6-green-verify-1` and
`311r6-green-verify-2`. The baseline is master's full suite, `full-0870-85b53d9d` (15 failed: 11 in
`test_bug179_anchor_parity`, plus `test_gmd_lint_requires_version`, `test_lint_gmd_memdir_fallback`
and 2 in `test_task3_6_r9_remedy`, which `d4680cb3` fixes). {#verify-body}

| shard | result | new against the baseline |
|---|---|---|
| `311r6-green-verify-1` | 2 failed, 2084 passed, 1 xpassed (26 min) | **2**: [[#f9]] |
| `311r6-green-verify-2` | 12 failed, 2634 passed (47 min, load 16) | **1**: [[#f10]]; the other 11 are bug-297's `test_bug179_anchor_parity` cases |

| `311r6-green-focused` | **483 passed, exit 0, no leak line** on `814b0bb7` (the final src); the L318 focused set: `test_gmd_edit_keeps_anchors`, `test_bug216_remedy_r1` (L315 rewrite), `test_bug216_remedy_l86`, `test_memory_bridge` (bug-316's test included), bug-316's three files, `test_sync_gmd_routing` and the nine guards | none |
| `311r6-green-focused-2` | **506 passed, exit 0, no leak line** on `6bda9a57` (the final src, L322 included): the set above plus `test_sync_fails_loudly_r1` (F10's moved trigger) and `test_sync_fails_loudly_r2` (the L322 twins) | none |
| `311r6-green-wording` | **19 passed, exit 0, no leak line** on `b3cd4f45` (the wording-only change on top of `6bda9a57`): `test_sync_fails_loudly_r1` and `_r2` | none |

Ruling L318 put R6 into the 0.88.0 batch. The batch's full suite on merged master is the
importer gate, so the two shards above ran on `bd047816` only, to find conflicts like F9 and
F10. {#verify-results}

- **F9, R6 against a pinned test (BLOCKING; a ruling was asked of the lead).** The failing pair
  is `tests/test_bug216_remedy_r1.py::test_s1_on_an_old_code_store_the_r4_edit_then_ingest_dot_binds_the_citers[ingest]`
  and `[sync]`, with E `citers did not bind after rmx ingest .: {'claude#no-silent-failures': 0,
  'project-profile#constraints': 0}`.
  - **The pin.** It holds that `rmx ingest .`'s whole-path purge of a citer's relpath row also
    takes the doc-id row that carries the content hash, so the citer is re-derived and binds.
  - **What R6 does.** R6 never touches the doc-id row (`#r6-not-touched`). The unchanged citer is
    skipped, and an old build left no pending rows, so nothing binds. On `rmx ingest`, the resume
    skip now works for an unchanged GMD doc.
  - **Options.** (a) RED rewrites the pin to that behaviour: L86's live procedure is already
    `reingest --force`, pinned in `test_bug216_remedy_l86.py`. (b) GREEN clears the doc-id row's
    content hash in the narrow purge, against `#r6-not-touched`.

  **Ruled L315 = (a)**: the src keeps `#r6-not-touched`; red-311r6 rewrote the S1 cases (`933a5fd0`,
  `0be1cd64`). The side effect, stated: **`rmx ingest` now resume-skips an unchanged GMD doc**;
  before R6 the guard fired on every one and every GMD doc was re-derived on every ingest.
  {#f9}
- **F10, R6 removes a test's trigger (BLOCKING; reported to the lead).** The failing test is
  `tests/test_sync_fails_loudly_r1.py::test_failed_watch_flush_is_printed_by_daemon_status_until_a_good_flush`,
  with E `no matching rmxd.log line in 120.0s (39 touches)`: every watch flush succeeded.
  - **The old trigger.** The test triggers a failed flush through the GMD dispatch's
    `purge_path`: doc `docs/x.md` reuses memory `x`'s id, x's metadata is made unreadable, and an
    edit made the guard raise `MemoryOwnershipError`. R6 removed that `purge_path`.
  - **The new trigger.** An edit that keeps `x`'s anchors now writes in place and raises nothing.
    The removal step still raises on an edit that *deletes* an anchor x owns, through
    `_memory_owned_anchor_ids` (F7).
  - **What it needs.** The test needs a trigger that still reaches a failure (for example, an
    edit of `docs/x.md` that drops a heading), or a ruling. It is a test-side change, so it is
    RED's.
  - **Closed by L321.** red-311r6's `048d5260` moved the trigger to an edit that deletes
    `docs/x.md`'s `#two` heading. Its mutant f10 (`bd3e058a`: `_stale_gmd_rows` swallows the
    error) fails the test (`311r6-l321-mut-f10`). Under L322 the failure reaches the watch flush
    as a per-path refusal.
  {#f10}

## Self-audit {#self-audit}

```
1 real:     the R6 legs run the real CLI (`rmx sync -f … --semantic`, `rmx ingest <tree>`,
            `rmx ingest-gmd --as-memory`) through CliRunner on a throwaway sandbox store, plus a
            real watching daemon's flush → 311r6-green-1: 9 passed; the output carries
            "anchors_removed: 1 …" and "  adoc#sec". There was no host run: a dev-tree rmx on this
            machine would reach the hub, so the lane is the real run.
2 wiring:   test_ac11_a_removed_heading…[sync] enters via `rmx sync` (cli → _sync_in_process →
            _sync_paths → _sync_one → ingest_gmd_paths); [ingest] via `rmx ingest` (cli._ingest →
            ingest_path → _ingest_markdown_gmd); the bridge via `rmx ingest-gmd --as-memory`; the
            watch leg via the daemon watcher's sync_files.
3 census:   rg "ingest_gmd_paths(" src → 5 callers (sync, ingest, cli ingest-gmd, cli sessions
            index, daemon ingest_gmd job); all get the removal step, because it is inside
            ingest_gmd_paths. rg "purge_path(" src → 7; the 2 GMD-dispatch guards changed. The rest
            (ignored path, missing/unsupported file, non-GMD re-add, `-i`) are left as they were:
            for those, removing the whole path is what they mean.
4 bound:    no timeout or budget changed; the step is O(rows at the path) SQL plus one batched
            Lance delete per file.
5 busy:     N/A. No daemon/worker call was added; the daemon op only returns one more field.
6 guard:    purge_legacy_relpath_doc's row check fires on every edit of a synced GMD doc
            (edit_keeps[sync]); _stale_gmd_rows' keep fires on every kept anchor (mutant 25);
            the doc-row branch fires on a changed id (mutant 27); the bridge-prefix guard (g5)
            and the gmd_node guard (g7) have no reaching test: F3, F4.
7 loud:     a MemoryOwnershipError in the removal step is refused per path (L322) and named:
            `rmx sync` exits non-zero with an `Error:` line naming memory x, and the async
            flush records it and re-queues the path (test_s21_removal_step_*; r1 killed); the
            removed rows are printed on every route (g3, g4 killed).
8 handoff:  mutation 31 → task-31.6#ac-4 (L305); F9, F10 → the lead's ruling; F1 → RED fold; F2/F3/F5 → RED adds, the lead's
            call; F6 → candidate bug row; F8 → I1.d AC-2 / bug-334.
9 measure:  N/A. No number is claimed beyond the test counts in the logs.
10 power:   RED at base 8 failed (311r6-red-2), e.g. "edit 1 via sync: the doc row or an anchor
            has a new id"; 17 of 20 mutants failed the file (table above).
```
