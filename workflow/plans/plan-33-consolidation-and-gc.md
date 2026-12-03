---
gmd: "0.1"
id: plan-33-consolidation-and-gc
title: "Plan 33: log, event and storage consolidation and garbage collection (POP row 1o, L444)"
tags: [plan, retention, gc, facts-log, catalog, telemetry, backups, row-1o]
metadata:
  node_type: plan
  status: drafting
  created: 2026-12-02
---

# Plan 33: consolidation and garbage collection {#root}

The lead's plan for POP row 1o (L444): a policy per class of data, one scheduler, every drop or
reclaim counted and reported, decay that never loses knowledge. The build slot follows the
numbers of the inventory. The user answered Q198-Q201 on 2026-12-02 (L449-L451); the plan stays `drafting` until 33.1's one-page spec is approved. {#lead}

rel: implements -> [[ledger-rulings#rulings]]
rel: derives-from -> [[consolidation-inventory-2026-12-02]]
rel: related-to -> [[plan-17-nightly-store-maintenance]]
rel: related-to -> [[plan-18-duckdb-store-maintenance]]
rel: depends-on -> [[feedback_decay_never_loses_knowledge]]

## What the numbers say {#numbers}

From `workflow/measurements/consolidation-inventory-2026-12-02.md` (perf-consolidate
`0c538918`, read-only, on copies). Rows bug-515..525; C2 is bug-219 and bug-259. {#numbers-source}

1. **One defect makes most of the growth.** A re-ingest of an unchanged doc unlinks and relinks
   its whole edge set (bug-517, C4), and an unchanged entity upsert leaves a dead DuckDB row
   (bug-515, C1). About 85% of the `facts.log` tail is such rewrites. The catalog holds
   17.0 M row slots for 211,244 live rows: 1,951 MiB against a 270 MiB rebuild.
2. **The `facts.log` gate is dead.** The smallest log the catalog can produce, its snapshot, is
   600 MiB against a 256 MiB gate, so compaction runs on bug-115's floor: twice a day, a 17 s
   `_store_lock` hold at 2.4 GiB RSS (bug-516, C3). The snapshot copy and the adjacency build
   scale with the same bloat (bug-525, C12).
3. **Garbage is GiB, logs are MiB.** Reclaimable: catalogs 2.42 GiB (twice that with the read
   copies), backups 12.3 GiB, littlebig backup copies 15.3 GiB, the claude temp root 24.4 GiB,
   Lance versions 184 MiB in dev. Telemetry logs that grow forever: about 230 MiB in dev.
4. **Retention exists piecemeal** (the facts.log tick, three `jsonl_ledger` ledgers, handoff
   reap, STM pointer prune) and is missing for `cli.log`, `query.log`, `recall-events.jsonl`,
   `rmxd.log`, `sync.log`, `helix.log`, the launchd logs, STM rings, `curator.spool`, Lance
   versions, backups and scratch.

So the first lever is at the source: stop writing what did not change. Every reclaim before
that returns at 487 k dead slots a day. {#numbers-conclusion}

## Policy per class {#policy}

| class | members | rule | what survives a drop |
|---|---|---|---|
| source of truth | `facts.log`, the catalog, Lance datasets, memory files, save-states | never dropped; only rewritten losslessly (compaction, reclaim), behind a gate that compares before and after and a backup | everything |
| derived | evidence, pagerank, adjacency cache, read snapshot, read copies | rebuildable; orphans reaped, caches regenerated | the source it derives from |
| telemetry | `cli.log`, `query.log`, `recall-events.jsonl`, `rmxd.log`, `sync.log`, `helix.log`, `hook_failures.jsonl`, launchd stdout and stderr | age or size retention through `jsonl_ledger` (plain logs: a size cap and one rotation); before a row is dropped its counts roll up into a daily summary row | lifetime counts, exact, in the rollup |
| working state and queues | STM rings, `curator.spool`, the learn queue | STM rings are never dropped (L454: 77 MiB in dev, they may come in handy); the spool and the learn queue drop a row only after it has graduated (drained); an aged row that has not is reported, never dropped | every STM ring; the graduated memory |
| backups and scratch | store backups, `refmatrix-backup-*` on littlebig, the claude temp root, lane homes, agent clones | a manifest names what each backup guards (store, release, date); a keep rule per store; the first deletion of each kind is confirmed by the user | the backups the keep rule names |
| garbage | dead row slots, stale slots, legacy catalogs, orphan vectors, old Lance versions | reclaimed by plan-18 18.3 and plan-17 17.1, as specified there | nothing: it held no information |

{#policy-table}

**Counted and reported.** Every step writes one ledger line per run: class, target, rows or
bytes dropped, kept, reclaimed, the reason, and errors. A failed step is loud and counted; the
next step still runs. The hub's maintenance summary (17.2, to `global:queues`) carries the
totals; before 17.2 exists, `rmx daemon status` shows the last run per step. {#counted}

## One scheduler {#scheduler}

Plan-17's 17.2 hub `maintenance_steps` is the one scheduler: every retention, reclaim and reap
step of this plan registers there, with 17.2's arming, single-flight, budget and `stuck` rules.
No step gets its own thread. Until 17.2 is built (post-mod), the pre-mod steps of this plan run
where a reap runs today: `jsonl_ledger`'s daily stamp on the write path, and the daemon's
existing tick for `facts.log`. They move onto `maintenance_steps` when 17.2 lands, as a
registration, not a rewrite. {#scheduler-body}

## Steps {#steps}

| step | what | rows | kind | slot (proposed) |
|---|---|---|---|---|
| 33.1 | **Stop no-op writes.** An entity upsert whose path, tldr and meta are unchanged writes nothing; a re-ingest writes the difference of a doc's edge set, to the catalog and to `facts.log`. Acceptance: re-ingesting an unchanged tree appends 0 bytes to `facts.log` and 0 row slots; an edited doc appends only its delta; a replay of the log equals the catalog. Measured before and after on a copy of the dev store. | bug-515, bug-517 | feature (RED, GREEN) | pre-mod, after the next release |
| 33.2 | **Telemetry retention.** `cli.log`, `query.log` (body hashed, not kept) and `recall-events.jsonl` move onto `jsonl_ledger` with a daily rollup row; `rmxd.log` logs a skip on a change of state, one summary line per ingest, and rotates at a size cap; `hook_failures.jsonl` on `jsonl_ledger` (bug-333), both its writers: the dispatcher's and `hook_reports.record` (CF1, the `report` kind; [[task-cf1-hook-report-surface#specs-changed]]); the launchd stderr logs get a cap. | bug-518, bug-519, bug-333, part of bug-524 | feature | pre-mod, with 33.1 |
| 33.3 | **Working state.** STM rings are kept, all of them (L454). `curator.spool` entries past 7 days are reported on `rmx curator status`, never dropped. | bug-521 | change | pre-mod, with 33.2 |
| 33.4 | **A `facts.log` checkpoint plus segments** (L455): a compact checkpoint file tagged with the log offset it covers, built from the read snapshot off `_store_lock`; `facts.log` as the segments since it; a rollup rotates the segment, builds the checkpoint, verifies that checkpoint + tail replays to the catalog's fingerprint, then compresses the old segments and keeps them as history; the trigger reads the tail only. Measured first on a copy (perf-checkpoint: size, build and load time, the verify, unlogged tables), then a spec. | bug-516 | feature | measurement now; build after 33.1 |
| 33.5 | **One-time reclaim** of the catalogs that pay (Q199), then plan-18's 18.2 bands and 18.3's armed step keep them lean. Stale slots and legacy catalogs removed by hand, backed up first. | bug-515 (the backlog), bug-523, bug-525 | lead's surgery, announced | Q199 |
| 33.6 | **Derived orphans.** bug-219's one purge helper and a one-time vacuum (plan-31 31.2, already scheduled); Lance cleanup is plan-17 17.1. | bug-219, bug-259, bug-520 | as scheduled there | unchanged |
| 33.7 | **Backups and scratch.** A backup manifest written by every backup the procedures take; a keep rule per store; a reap step on 17.2 whose first run per kind is a dry run the user confirms. The mod release's full backup (L452) is outside the keep rule until the user releases it. Littlebig clones: branches are never deleted, so a clone whose branch is merged and whose agent is gone is listed for the user, not removed. | bug-522 | feature | post-mod, on 17.2 |
| 33.8 | **The launchd relaunch loops** (hub home, orderly): find the cause before capping their logs. | bug-524 | bug fix | any release |

{#steps-table}

33.1 is first because it is the cause of C1, C3, C4 and C12 and the cheapest of them: one write
path. 33.4 and 33.5 are measured after it, because their numbers change with it. {#order}

## Questions {#questions}

Answered 2026-12-02: Q198 = a and Q199 = a (L449); Q200 = 60 days, not 30 (L450; STM rings kept, L454); Q201 = keep the backups of the two prior releases (L451). {#answers}

- **Q198** (slot): (a) 33.1-33.3 pre-mod, as one POP row after the next release; 33.4-33.5 after
  33.1's numbers; 33.6-33.7 on plans 31, 17 and 18 as scheduled; 33.8 in any release
  (recommended). (b) All of it post-mod with plans 17 and 18. (c) All of it now, ahead of the mod.
- **Q199** (the catalog backlog): (a) after 33.1 deploys, one hand `rmx compact` per store that
  pays (dev, viascope, cliquedb, global: 2.42 GiB), announced and backed up first, then 18.3's
  armed step keeps them (recommended). (b) Wait for 18.3.
- **Q200** (telemetry windows): (a) 30 days per row with a daily rollup kept forever; `rmxd.log`
  rotates at 32 MiB, one old file kept; STM rings 30 days after their digest is promoted
  (recommended). (b) Other windows.
- **Q201** (backups and scratch now): (a) the lead prints the list (backups by store and date,
  littlebig copies, the temp root's largest dirs) and the user deletes what they choose now;
  33.7 builds the rule post-mod (recommended). (b) Nothing until 33.7.

{#questions-list}

## Not in this plan {#not-in-plan}

The snapshot copy's own design (an incremental snapshot) is decided only if bug-525's cost
stays high after 33.1 and the reclaim. The learn queue's backlog is held on purpose while grep
learning is off (plan-16). {#not-in-plan-body}
