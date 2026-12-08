---
gmd: "0.1"
id: impl-red-331b
title: "red-331b: RED of fix round 331b (bsd-331 B1, B2, S1, S3, M2) at green-331's 8c40228d"
tags: [implementation-summary, red, task-33.1, fix-round, bsd-331, 0.94.0]
metadata:
  node_type: implementation-summary
  status: complete
  kind: feature
  role: red
  created: 2026-12-08
---

# red-331b: RED of fix round 331b {#root}

rel: implements -> [[agent-brief-red-331#amendments]]

Derives from bsd-331's report `workflow/bullshit/bsd-331-8c40228d.md` (on master `0904a690`,
not on this branch): `#b1`, `#b2`, `#s1`, `#s3`, `#m2`. Branch `red-331b` (clone
`refmatrix-red-331`), based on green-331's `8c40228d`. Tests only, no
`src/` change. Tests committed at `7373d2d1` and run there on the mini lane, log
`red-331b-7373d2d1`: 13 failed, 1 passed (S3, a guard by its nature). This note's commit also
drops evidence ops from B2's "unchanged writes nothing" check ([[#spec-issues]] 1): B2-1 and
B2-2 re-run at `0efd5df8`, log `red-331b-0efd5df8`: 5 failed, with the same E lines minus the
WidgetStore evidence part. A5 (the lead's ruling (b) with
L329 (2)): M2 now asserts path naming on every route; re-run at `93a612db`, log
`red-331b-93a612db`: 2 failed. Last run per case: B1, S1, S3 at `7373d2d1`; B2-1, B2-2 at
`0efd5df8`; M2 at `93a612db`. {#head}

**Orient.** bsd-331 `#b1`, `#b2`, `#s1`, `#s3`, `#m2` and its probes P1-P6 (`#runs-table`).
Prior: `bsd-pattern-sibling-render-path` (B1: two `adr_num_to_eid` builders),
`bsd-impressions#imp-dropped-purge-drops-its-cleanup` (B2, bug-353's class). {#orient}

## Tests and their E lines at 8c40228d {#tests}

| case | test (file) [params] | E (lane `red-331b-7373d2d1`) |
|---|---|---|
| B1 | `test_an_adr_cross_reference_survives_a_sync_of_its_citer` (`tests/test_reupsert_staleness.py`) [gmd-citer, plain-citer] x [first rmx-sync, first rmx-ingest] | first-ingest legs: `the rmx sync of the edited citer left 0 related-to(adr/0001) link(s) and 0 evidence row(s), not (1, 1) (its ADR cross-ref was unlinked)`; first-sync legs: `after the first rmx-sync the citer ... has 0 related-to(adr/0001) link(s) and 0 evidence row(s)` (sync's builder finds no GMD ADR at all) |
| B2-1 | `test_a_plain_docs_gone_sub_entity_is_removed_and_an_unchanged_one_writes_nothing` (`tests/test_gmd_edit_keeps_anchors.py`) [rmx-sync, rmx-ingest] x [renamed, removed] | `plans/feature.md::CacheLayer still exists after rmx sync, with 1 specifies edge(s); ... still exists after the next rmx ingest`; the ingest legs: `... still exists after rmx ingest` (pre-existing on ingest, P2 A) |
| B2-2 | `test_a_plain_docs_lenient_anchor_drops_an_edited_away_term_on_sync` (same file) | `after the edit's rmx sync, zoo.md's anchors keep {'docs/zoo.md#_h1': [('lead', 'tusks'), ('lead', 'walrus'), ('mentions', 'tusks'), ('mentions', 'walrus')]}` |
| S1 | `test_a_later_append_after_a_log_behind_error_appends_the_committed_spool_first` (`tests/test_rebuild_from_log.py`) [an-upsert-outside-a-transaction, the-next-transaction-commits] | `facts.log holds src/t1.py 0 time(s) and src/later.py 1 time(s) ...; spools at the next writer open: ['facts.log.txn.refused-…'] ([rmx] facts.log.txn.committed.393 refused (the 131 bytes past 393 are not its prefix) ...)`; next-transaction leg: `... src/t1.py 0 time(s) ...; a replay of facts.log does not hold the committed row src/t1.py` |
| S3 | `test_daemon_status_names_a_refused_spool` (same file) | passes at 8c40228d (P4: the line works; S3 is that no test read it). A guard: deleting the `daemon_status` block fails it |
| M2 | `test_an_id_only_doc_gets_no_relpath_twin_and_no_tombstone_on_any_route` (`tests/test_reupsert_staleness.py`) [first rmx-sync, first rmx-ingest] | after A5 (`red-331b-93a612db`): first-sync leg `0 doc row(s) docs/stance.md after rmx ingest, not 1; 1 id-named practice-walrus-stance row(s) after rmx ingest; 1 id-named practice-walrus-stance row(s) after edit and rmx sync; tombstone event(s) for ['docs/stance.md']`; first-ingest leg `0 doc row(s) docs/stance.md after rmx ingest, not 1; 1 id-named practice-walrus-stance row(s) after rmx ingest; ...`. Before A5 (`red-331b-7373d2d1`, the twin form): `a relpath twin docs/stance.md after rmx sync; a relpath twin docs/stance.md after edit and rmx sync; tombstone event(s) for ['docs/stance.md']` |

{#tests-table}

Each test lists its problems in one message, the first leading, so GREEN sees every half from
one run. All go through `rmx sync -f --semantic` and `rmx ingest` on throwaway stores
(`proj_inproc`), except S1, which is the Store's own append path (a daemon's writes after a
`LogBehindError`; R7's drain case is its entry-point sibling), and S3, through `rmx daemon
status`. {#notes}

## Mutants each case is meant to kill {#mutants}

B1: sync's builder resolving ADRs by relpath name only (the head code). B2-1: the keep path
without removing the record's previous `::` rows; a fix that purges and re-makes every sub-row
(the WidgetStore no-event check). B2-2: the keep path leaving `<doc>#*` anchors; a fix that
purges all anchors (the unchanged-anchor no-event check). S1: no pending-spool append before
`_append_log_text` outside a scope, or before `_txn_publish_spool`. S3: the `daemon_status`
block deleted. M2 (after A5): either route naming an `id:`-only file (no `gmd:`) by its id; a twin or a tombstone left between the routes. {#mutants-body}

## Spec issues {#spec-issues}

1. **"An unchanged sub-entity / anchor writes nothing" vs 33.1 D3.** At 8c40228d the unchanged
   `::WidgetStore` logs `evidence_delete` + `evidence`: D3 keeps evidence's clear-and-add for an
   edited doc (`#d3-scope`, 0.1% of the bytes). B2's no-event checks therefore leave evidence
   ops out and count every other op. If the lead wants evidence counted too, it is one line in
   `_events_naming`.
2. **S3 cannot fail at 8c40228d**: the finding is a missing test for working code (P4). It is a
   guard; its power is the mutant "delete the status block", for GREEN's or the mutation pass.
3. **B2-2's fix shape:** the unchanged-anchor check rules out option (a)'s "purge `<doc>#*`"
   variant (a purge unlinks the unchanged anchor's edges); it leaves "run the lenient GMD pass
   on sync" and (b). The brief's "an unchanged anchor writes nothing" asks for this.

{#spec-issues-body}

## Self-audit {#self-audit}

```
SA-1 real:     the cases run rmx sync -f --semantic, rmx ingest and rmx daemon status in-process
               on throwaway stores; lane log red-331b-7373d2d1 (workflow/review-output/).
SA-10 power:   each case's E line at 8c40228d is in #tests-table and names the bsd-331 defect;
               S3 passes by its nature (spec issue 2).
SA-8 handoff:  spec issues 1-3 -> the lead in the report; no row allocated by me.
```

{#self-audit-body}
