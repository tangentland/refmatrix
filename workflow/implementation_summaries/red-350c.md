---
gmd: "0.1"
id: task-350c-red-notes
title: "35.0 fix round 3 RED notes (bsd-350 pass 2, 350-B1 narrowed): the background flushes and the daemon-leg pins"
tags: [task, feature, red, gmd, plan-35, silent-failure]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-08
---

# 35.0 fix round 3 RED notes: the background flushes {#root}

rel: implements -> [[agent-brief-red-350]]
rel: related-to -> [[task-350b-red-notes]]

Branch `red-350c`, cut by the lead from green-350's `5884dc12`; brief amendment A5 at
`08c69ec9`; test head `6b823fad`. No `src/` change (`git diff --stat 5884dc12 6b823fad -- src
scripts tools` is empty). The finding is bsd-350 pass 2's narrowed 350-B1: the watch flush
(`_sync_watch_batch`, `_watch_flush_line`) and the async flush (`_op_flush_queue_async`) drop
`gmd_report` and `gmd_stats`, so their `sync.log` line says `paths=1 +1 ~0 -0 touched=1
semantic=False` for a doc with an unresolved commit ref. The ruling (A5): each nonzero counter is
a ` <name>=<n>` token on the shared `_sync_paths` `sync.log` line. {#summary}

## Orient {#orient}

- Read: `sync_files`, `_sync_paths`' report dict and its `append_sync_log` line,
  `raise_if_refused` (`sync.py`); `_sync_watch_batch`, `_op_flush_queue_async`,
  `_op_ingest_path`'s `gmd_reports` reset and result (`daemon.py:4407`, `:4428`); `rmx watch`'s
  `on_batch` (`daemon_cmds.py:1255`); `_say_gmd_report`.
- Survivor bundle `f84d4c3e` (ref `bsd-350-p2-surv`): MUT-D1, MUT-D2, MUT-R1, MUT-X6, one line
  each, all four in one commit.
- Models: `test_b1_watch_flush_an_in_place_edit_drops_the_old_versions_links` (the watching
  daemon), `test_gmd_frontmatter_refusal`'s `_queue_async_flush` (the async op),
  `test_m1_foreground_watch_prints_anchors_removed` (the foreground watcher). {#orient-body}

## The tests {#tests}

- `test_every_report_counter_reaches_every_route` (extended): a third route, `background`, runs
  `sync_files` in process on the short-root store with `--semantic`'s value (so each plant does
  what it does on `rmx sync`) and reads the `sync.log` lines that call appended. Each counter's
  count must appear as ` <name>=<n>`, n the count (a list's or set's length). `skipped_unparseable`
  and `skipped_non_gmd` take the sync route's exemptions there (same `_sync_paths`).
- `test_a5_a_watch_flush_writes_the_counters_on_its_sync_log_line`: a real watching daemon
  (`spawn_daemon_subprocess(root, watch_root=[proj])`, short mkdtemp root) flushes a 0.2 doc
  citing `[[commit:deadbeefcafe]]`; a new `sync.log` line carries `commit_unresolved=1`.
- `test_a5_an_async_flush_writes_the_counters_on_its_sync_log_line`: the same doc enqueued and
  flushed by the `flush_queue_async` op on a real test daemon; its `paths=1` line carries
  `commit_unresolved=1`.
- Pins (pass at `5884dc12`): `test_a5_pin_daemon_up_ingest_prints_this_ops_report_once`
  (D1, D2: the second daemon-up `rmx ingest` after an edit prints exactly one report and one
  commit line), `test_a5_pin_a_refused_daemon_sync_error_carries_the_report` (R1: a list-title doc
  and the commit doc; exit 1 and the error carries `commit refs unresolved: 1`),
  `test_a5_pin_foreground_watch_prints_the_report` (X6: `rmx watch` as a child prints it).
  {#tests-body}

## Runs {#runs}

- Run 1, `red-350c-a5` at `6b823fad` (mini, rmxtest1): 14 failed, 19 passed in 41.41s. Failed:
  12 census cases on the background route, the watching daemon and the async flush. Passed: the
  derivation, the census cases whose token the line already has (`anchors_removed`,
  `memory_ownership_refused`) or which are exempt, and the three pins.
- Run 2, `red-350c-a5-surv` at scratch merge `d03094ae` (branch `red-350c-on-f84d4c3e`: red-350c
  merged onto `f84d4c3e`): the three pins, 3 failed in 11.59s. {#runs-body}

## E table {#e-table}

| test | sha | E line |
|---|---|---|
| census `[docs]` | `6b823fad` | `background sync_files (plant basic): no ' docs=<n>' token on the sync.log line(s): … paths=2 +2 ~0 -0 touched=2 semantic=True` |
| census `[nodes]`, `[rels]`, `[mentions]`, `[unresolved]`, `[pending_recorded]`, `[denotes_added]` | `6b823fad` | the same, each naming its own token, plant basic |
| census `[linkage_types_added]` | `6b823fad` | `… (plant linkage): no ' linkage_types_added=<n>' token … paths=1 +1 ~0 -0 touched=1 semantic=True` |
| census `[pending_resolved]` | `6b823fad` | `… (plant pending): no ' pending_resolved=<n>' token …` |
| census `[commit_unresolved]` | `6b823fad` | `… (plant commit): no ' commit_unresolved=<n>' token … paths=1 +1 ~0 -0 touched=1 semantic=True` |
| census `[anchors_removed_names]` | `6b823fad` | `… (plant removed): no ' anchors_removed_names=<n>' token … semantic=True anchors_removed=1` (withdrawn: exempt on background, the lead's ruling) |
| census `[links_cleared]` | `6b823fad` | `… (plant rel-dropped): no ' links_cleared=<n>' token …` |
| `test_a5_a_watch_flush_…` | `6b823fad` | `the watch flush's sync.log line does not carry commit_unresolved=1: … paths=1 +1 ~0 -0 touched=1 semantic=True` |
| `test_a5_an_async_flush_…` | `6b823fad` | `the async flush's sync.log line does not carry commit_unresolved=1: … paths=1 +1 ~0 -0 touched=1 semantic=False` |
| `test_a5_pin_daemon_up_ingest_…` | `d03094ae` | `the second daemon-up 'rmx ingest' printed 0 report(s) and 0 commit_unresolved line(s), want 1 and 1` (MUT-D1) |
| `test_a5_pin_a_refused_daemon_sync_…` | `d03094ae` | `the refused daemon sync's error does not carry the GMD report: Error: daemon sync_files failed: 1 path(s) refused, … title must be a string, got a list` (MUT-R1) |
| `test_a5_pin_foreground_watch_…` | `d03094ae` | `the foreground watcher's batch does not print the GMD report: … synced 1 path(s) +1 ~0 -0 watcher stopped` (MUT-X6) |

{#e-table-body}

## Open items {#open}

- MUT-D2 is masked by MUT-D1 in the bundle: with the key gone the pin sees 0 reports, not 2. The
  pin fails on a D2-only mutant by its assertion (two `ingested … doc(s)` heads), but that was not
  run: the brief named one run on the bundle.
- `anchors_removed_names` is exempt on the background route (the lead's ruling after A5): its
  count is `anchors_removed`'s, already a `sync.log` token. Its row in the E table is withdrawn;
  no lane run, as the exemption cannot fail. bsd-350 runs a D2-only mutant in its confirm.
  {#open-body}

## Self-audit {#self-audit}

```
SA-1 real:     lane red-350c-a5 at 6b823fad (14 failed, 19 passed); red-350c-a5-surv at d03094ae
               (3 failed); a real watching daemon, a real test daemon, rmx watch as a child
SA-2 wiring:   watch flush through the fs watcher; async flush through the daemon op; pins
               through rmx ingest, rmx sync and rmx watch
SA-10 power:   every new test's E line above names the missing token or report line
SA-8 handoff:  D2 masked (bsd-350's confirm), anchors_removed_names exempt -> Open items
```

{#self-audit-body}
