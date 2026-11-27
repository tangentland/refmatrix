---
gmd: "0.1"
id: plan-27-memory-fleet-rollout
title: "Plan 27: roll plan-26's memory organisation out to every project's memory dir, and fix the two dirs that point at the wrong project"
tags: [plan, memory, memory-dir, rollout, fleet, viascope, thiquet, cliquedb, migration]
metadata:
  node_type: plan
  status: approved
  created: 2026-11-08
  updated: 2026-11-15
---

# Plan 27: memory fleet rollout {#root}

**Date:** 2026-11-08
**Status:** Approved (2026-11-09, [[#approval]]). Revised 2026-11-09, rounds 1-5
([[#rev-round-5]]). ch-bsd r5 (0B/1S/6M) folded, including the user's 3ded49e decisions (Q2, Q6);
the r6-lite confirm closed r5 s1, m2 and m6 (MEH-only). Execution waits on plan-26 deployed.
**Location:** `workflow/plans/plan-27-memory-fleet-rollout.md`
**Depends on:** [[plan-26-memory-organisation]] merged, released AND deployed (26.8 green).
26.9 is NOT a dependency: plan-27 runs in parallel with it after 26.8
([[plan-26-memory-organisation#overlap-26-9-plan-27]], L10). Revised 2026-11-13 ([[#rev-round-6]]).
Plan 27 changes no behaviour of its own, apart from the merge mode in task 27.0. It applies the
deployed `rmx memory organise` verb dir by dir.
**Freshness, 2026-11-15 ([[#rev-note-fresh]]):** re-read against `master` `b2f74b0` (0.84.0) and
the fleet as it is. It runs under the pre-mod freeze as part of item 5
([[plan-of-plans#freeze]]), when its own preconditions hold (ruling L78).

rel: depends-on -> [[plan-26-memory-organisation]]
rel: depends-on -> [[constitution]]
rel: implements -> [[tdd-governance]]
rel: reinforces -> [[feedback_verify_memory_by_recall_not_get]]
rel: reinforces -> [[feedback_launchd_install_force_leaves_it_unloaded]]
rel: reinforces -> [[feedback_store_calls_via_daemon]]
rel: derives-from -> [[plan-review-2026-11-13#lead]]
rel: derives-from -> [[plan-review-2026-11-13#d-q5]]
rel: specifies -> [[task-27.0-organise-merge-from]]
rel: specifies -> [[task-27.1-fleet-inventory]]
rel: specifies -> [[task-27.2a-index-prose-to-memories]]
rel: specifies -> [[task-27.2-viascope2-fold-and-repoint]]
rel: specifies -> [[task-27.3-thiquet-store-repoint]]
rel: specifies -> [[task-27.4-quiet-dir-migrations]]
rel: specifies -> [[task-27.5-cliquedb-at-session-boundary]]
rel: specifies -> [[task-27.6-per-store-compile-and-landing]]

## Context {#context}

### Survey, 2026-11-08 (coordinator plus architect, corrected) {#survey}

**Refresh at 27.1's start (2026-11-13, L13).** This table is the 2026-11-08 survey. Its bridge
column has been stale since the 0.82.0 fleet hook re-install. [[task-27.1-fleet-inventory#ac-0]]
re-measures every column read-only and rewrites the table, with a dated note and each changed
cell marked, before any other 27.x step reads it. {#survey-refresh}

**Known to be stale on 2026-11-15, ahead of that refresh** (read-only; 27.1 AC-0 still measures
everything): {#survey-stale-1115}
- there are 30 `~/.claude/projects/*/memory` dirs, not the 21 listed;
- refmatrix's dir holds 328 top-level memory files (47 save-states) and 83 impressions;
- every one of the 8 roster repos has the SessionStart bridge since the 0.83.0 fleet step, so
  each "**no**" and "to inventory" in the bridge column for them is out of date;
- `~/enduris/thiquet` is no longer supervised (2026-11-14); bdep/thiquet and bdep/cat-herder
  have a store, no daemon and no registry entry; atlftpd is supervised.

Columns: memories, top-level, save-states, store and daemon, bridge hook. The store column says
which `.refmatrix/` the project's `default_memory_dir(repo)` slug maps from. The bridge column
says whether the project has the SessionStart `ingest-gmd --as-memory` hook.

| memory dir (`~/.claude/projects/…/memory`) | mem | top | ss | store / daemon | SessionStart bridge |
|---|---|---|---|---|---|
| `-claude-tools-refmatrix` | 357 | 290 | 40 | refmatrix, supervised | yes (plan-26 does it) |
| `-bdep-cliquedb` | 248 | 243 | 63 (4 mis-typed) | cliquedb, supervised | **no** (stale hooks, `2>/dev/null \|\| true`) |
| `-bdep-cliquet` | 55 | 54 | 3 | cliquet, supervised | to inventory |
| `-bdep-viascope` (symlink → `~/at/bdep/viascope/.claude/projects/…`) | 146 | 1 | 0 | viascope, supervised | **no** |
| `-bdep-viascope2` | 32 | 32 | 0 | **no store**; repo merged into viascope 2026-04-17 (`98df0696`) | n/a |
| `-bdep-thiquet` | 34 | 34 | 13 | bdep/thiquet store, **NOT supervised**; supervised `~/enduris/thiquet` store is empty and maps to no memory dir | to inventory |
| `-bdep-ble-sniffer-mqtt` | 21 | 21 | 1 | checkout is `~/github/atollogy/bdep/ble_sniffer_mqtt` (the slug turns `_` into `-`); **no store** (no `.refmatrix/`, confirmed by r5 probe) | n/a |
| `-bdep-portal` | 16 | 16 | 0 | no store | n/a |
| `-DataGripProjects-evolution` | 11 | 11 | 0 | no store | none |
| `-bdep-intropretor` 8, `-enduris-enduris` 8, `-enduris-shrub` 6, `-bdep-cat-herder` 6 (1 ss), `-claude-tools-gmd` 5 (1 ss), `-bdep-atlftpd` 4 (1 ss), `-bdep-atldb` 2 (2 ss), `-enduris-unified-tree-server` 2, `-bdep-orderly` 1 (1 ss) | small | | | cat-herder, atlftpd, atldb and orderly have stores; atldb and orderly are supervised | to inventory |
| `-Users-tholley` (home) | 6 | 6 | 4 (+1 non-GMD) | `~/.refmatrix`: the home daemon AND the hub's global store | to inventory |

Empty dirs (`-viascope-src-viascope`, `-viascope2-docs`) need nothing beyond being listed.

### Facts that shape the tasks {#facts}

- **A memory dir reaches a store only through the bridge.** The bridge runs inside
  `rmx save-state` (`finalize_save_state` → `_sync_memory_dir`) and from the SessionStart
  `ingest-gmd --as-memory --detach '<memdir>'` hook (`hooks.py:289-306` on 2026-11-08; `hooks.py:400-406`
  at `b2f74b0`). cliquedb and viascope
  have neither the hook nor (in viascope's case) any save-state. viascope's 146 memories may
  never have been bridged in full. 27.1 measures this.
  - **Stale since 0.82.0 (2026-11-13, L13; [[pop-2026-11-13-contra-a]] Ca-8).** The 2026-11-10 re-install put
    the SessionStart bridge into viascope's, cliquedb's and cliquet's `.claude/settings.json` (one
    `ingest-gmd` line each, read 2026-11-13). The re-install was driven from `rmx hub status`, so it
    missed `bdep/thiquet` and `bdep/atlftpd`, which still run the pre-26.2 silent bodies
    ([[project_fleet_hooks_found_by_marker_not_hub]]). 27.1 AC-0 rewrites this bullet from its
    own measurement. {#facts-hooks-0820}
  - **Superseded by the 0.83.0 fleet step (2026-11-15).** Ruling L77 re-installed the full hook
    layer in all 8 roster repos, found from the known candidate list
    ([[project_fleet_roster_1114#roster]]): refmatrix, cliquedb, viascope, orderly, cliquet,
    atldb, atlftpd and bdep/thiquet. So "cliquedb and viascope have neither the hook" above is
    history, and bdep/thiquet and atlftpd are no longer missed. What `install-hooks --check`
    cannot see has not changed (bug-209). {#facts-hooks-0830}
- **Future save-states land in `savestates/` automatically everywhere.** Every project runs the
  one deployed `~/bin/rmx`. A project with no rmx hooks only gets save-states from
  `rmx save-state` (deployed code) or from an agent writing a file by hand. The hand-written case
  is cliquedb's 4. plan-26's reader keeps reading the legacy top level and its bridge rule
  re-types them (26.3, 26.4).
- **A dir with no store still benefits from the move.** The human, and Claude Code's auto-memory
  index (`MEMORY.md`), read the layout. The organise verb runs file-only there (26.5 AC-1 reports
  `no store`).
- **viascope's layout is the precedent plan-26 adopted.** It needs `savestates/` only on first
  use, plus a `MEMORY.md` regeneration: 33 KB is over the 24 KB character budget. Its stray
  `.memory.db` (118 KB, 2026-05-01) is reported and backed up, never deleted.

## Proposed Approach {#approach}

1. **Inventory first (27.1).** Run a dry-run of `rmx memory organise` on every dir and build a
   mapping table: memdir → resolved path → store → partition → supervised? → bridge hook? Nothing
   changes in this step.
2. **Fix the two wrong mappings before migrating them.** viascope2 folds into viascope (27.2,
   using 27.0's merge mode). Supervision moves from `~/enduris/thiquet` to bdep/thiquet (27.3).
   The first half happened on 2026-11-14: the enduris daemon was dropped at the user's word
   ([[task-27.3-thiquet-store-repoint#half-done]]).
3. **Quiet dirs one at a time (27.4).** Smallest first. Back up, apply, run a recall check where
   a store exists, then move to the next dir. The home dir (global store) goes last of these.
4. **cliquedb last (27.5).** It has an active session. Stage the run, announce it on
   `proj:cliquedb:*`, and apply at its session boundary.
5. **Per STORE, not per dir (27.6).** Re-compile subjects once a store's memory dir is
   organised. Regenerate `MEMORY.md`. Report hook drift.

Every live change follows the same rules:
- **Announce and back up first.** The user hears about the change before it happens, and a backup
  lands in `~/.refmatrix/backups/memory-organise/`.
- **Daemon ops only.** Every store touch goes through daemon ops.
- **Rollback per dir.** `rmx memory organise --rollback <tarball>` is id-aware and never
  overwrites a later edit (26.5 AC-7).
- **Legacy rows counted (r5 s1).** Each apply's bridge reports `moved_legacy` (26.2 AC-1b): rows
  that share a moved file's old `source_path`, refreshed with it. It must equal the count 27.1
  recorded for that store from the preview, exact; a mismatch stops the dir and logs a bug row.
  The duplicates are left in place, not merged or forgotten.

Round 1 added these rules (see [[#rev-round-1]]):
- **The target store is resolved from the memdir (B2).** `--store-from-memdir` is THE default
  of every organise run (26.5 AC-1, r2 m3), and a resolved or relative memdir path is a hard
  error. The verb resolves the store from the memdir's projects slug, never from
  the session's cwd (26.5 AC-1). This matters because plan-27 is driven from a refmatrix session.
- **Hooks and prose survive regeneration (B4).** Every `MEMORY.md` regeneration carries
  hand-written prose and keeps hooks keyed by id (26.1 AC-4..AC-6). A dir whose prose would not
  fit is refused and reported. Nothing is dropped.
- **Git-tracked dirs (S1).** In a tracked memdir, the moves are staged `git mv`s in the owning
  repo, and the verb exits 3 with the exact commit command. The user commits. Today that means
  viascope's repo (147 files) and `~/.claude` (2 live refmatrix files; that repo also carries 93
  unrelated unstaged deletions, so the command is never `commit -a`).
- **The marker (r2 s2).** Plan-26's deploy leaves every un-organised dir on HEAD behaviour. The
  dir changes only when this plan's organise apply backs it up and writes `.memory-layout`. From
  then on, save-states land in `savestates/` and the new index renderer applies there.
  26.8 AC-0's pre-deploy fleet snapshot is the earliest backup of each dir's index.
  Un-organised dirs keep HEAD's compaction (r3 m4), so 27.1 orders near-cap dirs earlier and
  tells viascope's sessions not to save state until 27.2.
- **Live sessions (S8).** A dir whose project has a live session is changed only after that
  session's explicit acknowledgement (bus or user). There is no idle timer. This applies to
  cliquedb, and also to bdep/thiquet, whose store is written in-process by a daemonless session
  (S7).

### What this plan will NOT do {#non-goals}

- No deletion of any memory dir, checkout or store directory. Retirement means backup plus a
  tombstone README plus unsupervising, and the user decides on deletion.
- No hook regeneration in other repos. 27.6 REPORTS drift (`rmx install-hooks --check` per
  project). Regenerating is the user's call (Q3). **Amended 2026-11-13 (L13, D-Q5):** plan-24's D1
  is superseded, so its mod no longer hosts the regeneration. 27.6's drift report feeds the next
  marker-found `install-hooks` window instead ([[#q3-rehost]]). **Exception, user decision 2026-11-10:** the 0.82.0 deploy re-installs hooks in all 8
  fleet projects (`rmx install-hooks --apply --force`, each project's `.claude/settings*.json` and
  `.git/hooks` backed up first, the Claude block diffed, every `.git/hooks` file read back) so the
  26.2 loud-failure hook bodies reach the fleet ([[bsd-task-26.2-r2-remedy-9204814#s2-2]]).
  `--check` cannot see `.git/hooks` drift until bug-209 lands, so 27.1 / 27.6 must read the hook
  files themselves.
- No move or deletion of the viascope2 checkout. Archiving it IS in scope (Q2, decided by the
  user 2026-11-09): after 27.2 verifies the fold, 27.2 AC-8 writes a backup tarball plus a
  tombstone and leaves the checkout in place. Moving or deleting it needs a further explicit go.
- No commit in another repo. Tracked moves are staged, and the user commits.
- No compile or index design. 27.6 runs plan-26's 26.6 (which builds 19.4) and 26.7 (which builds
  19.3) per store.

## Task list {#tasks}

| task | what | depends on |
|------|------|------------|
| [[task-27.0-organise-merge-from]] | `rmx memory organise --merge-from <dir>`: id-reconciling fold | plan-26 deployed |
| [[task-27.1-fleet-inventory]] | dry-run every dir; memdir→store mapping; bridge coverage | plan-26 deployed |
| [[task-27.2a-index-prose-to-memories]] | convert viascope's 22,643 chars of `MEMORY.md` prose (94% of the budget), and any dir over 50%, into user-approved memories | 27.1 |
| [[task-27.2-viascope2-fold-and-repoint]] | fold viascope2 into viascope; repoint; retire the viascope2 dir; archive the viascope2 checkout (tarball + tombstone, nothing moved) | 27.0, 27.1, 27.2a |
| [[task-27.3-thiquet-store-repoint]] | supervise bdep/thiquet; retire the `~/enduris/thiquet` store | 27.1 |
| [[task-27.4-quiet-dir-migrations]] | organise each remaining dir, one at a time | 27.1 (27.3 before the thiquet dir) |
| [[task-27.5-cliquedb-at-session-boundary]] | staged, announced cliquedb migration | 27.1, 27.4 |
| [[task-27.6-per-store-compile-and-landing]] | per-store re-compile, `MEMORY.md`, hook-drift report | 27.2-27.5 |

## Acceptance for the plan {#acceptance}

- Every non-empty memory dir in [[#survey]] reads clean under `rmx memory organise --check`, or
  it is listed with a named, user-accepted reason.
- In every store-backed dir: a recall for a phrase unique to one migrated memory returns it from
  that project's store, and `rmx recall-state` resumes.
- Nothing resolves the viascope project's memory to viascope2. `rmx hub status` lists
  bdep/thiquet and not `~/enduris/thiquet`.
- A backup tarball exists for every dir touched, named in the implementation summary, and one
  for the viascope2 checkout (27.2 AC-8).
- Every apply's bridge reports `moved_legacy` equal to 27.1's projected count for that store,
  exact (r5 s1).
- `@ch-bsd` over the commit range (27.0 code plus the bookkeeping) is CLEAN.

## Open questions (phrased as decisions) {#open-questions}

- **Q1: if viascope2's one overlapping id (`reference_atleps01_deploy_target`) differs from
  viascope's copy, what happens?** DECIDED (orchestrator, r4; recommendation adopted): keep viascope's file under the id. Import
  viascope2's file as a NEW id, `reference_atleps01_deploy_target_viascope2`, with
  `rel: supersedes ->` or `rel: amends ->` pointing whichever way the newer `updated:` says
  (MEMORY-RULES amend/supersede tree). The user reads the diff before apply.
- **Q2: should the viascope2 checkout (`~/github/atollogy/bdep/viascope2`) be archived?**
  Recommend archiving it, since it was merged by subtree on 2026-04-17. **DECIDED (user,
  2026-11-09): okay** — archive it after 27.2 verifies the fold (backup first; never delete without
  a further explicit go).
- **Q3: should the stale hooks in cliquedb and viascope (no SessionStart bridge, silent
  `|| true`) be regenerated now?** DECIDED (r4): report only, and leave them to plan-24's mod.
  Save-state's own bridge covers the migration. Each `rmx install-hooks` in a foreign repo is a
  backup-and-diff operation ([[feedback_install_hooks_no_claude_reaps]]) that should not ride a
  memory rollout.
  **Re-hosted 2026-11-13 (L13; D-Q5 supersedes plan-24's D1, so "leave them to plan-24's mod" no
  longer has a host).** Plan-27 still only REPORTS hook drift (27.6 AC-3). The regeneration rides
  the marker-found `install-hooks` window: fleet repos are found by the installed hook marker,
  not by `rmx hub status`, and each is re-installed with `--force` behind a backup, then
  byte-compared. That window is the one queue item 1 opens for 0.83.0, and later ones are batched
  where install windows fall together. Each window is user-gated. A repo that 27.6 reports as
  drifted goes into the next window's list. Plan-27 runs no `install-hooks` itself. {#q3-rehost}
  **2026-11-15:** that first window ran with 0.83.0 (ruling L77), over the known candidate
  list. The marker is read over that list, never by a tree walk
  ([[task-27.1-fleet-inventory#fresh-known-list]]).
- **Q4: should the home dir (`-Users-tholley`) be bridged into the GLOBAL store's memory
  partition?** DECIDED (r4): organise its files, and do NOT change what it bridges into until 27.1
  shows which partition it lands in today. The global store is the hub's. **Also holds 26.5's
  bug-220 reroute for the home memdir (2026-11-13, rev 7):** a flagless walk that reaches it
  reports `rerouted_held` and dispatches nothing until 27.1's answer lifts the hold
  ([[task-26.5-memory-organise-verb#r-220c]]).
- **Q5: what happens to the empty `~/enduris/thiquet` store and its `.obsidian/` and
  `CLAUDE.md`?** DECIDED (r4): unsupervise it, back up `.refmatrix/`, leave a tombstone README, and
  leave the directory in place for the user to decide. **2026-11-15:** the unsupervise step is
  done (2026-11-14, with the plist backed up); the store backup and the tombstone are still
  27.3's.
- **Q6: what about `-bdep-ble-sniffer-mqtt`, whose checkout is not at the expected path?**
  **ANSWERED (user, 2026-11-09):** the repo is `~/github/atollogy/bdep/ble_sniffer_mqtt`
  (origin `bitbucket.org:at0l/ble_sniffer_mqtt`; the memory-dir slug turns `_` into `-`). It has
  no `.refmatrix/` store, so it stays organised file-only (`no store`), now with the checkout named.

## User gates, collected from the task specs (2026-11-13) {#user-gates}

The goal stops at every user step a spec names ([[plan-review-2026-11-13#goal-horizon]], L45):

| task | the goal stops for |
|---|---|
| 27.0, 27.2, 27.2a, 27.4 | the user's commit of staged moves in a tracked repo (viascope's repo, `~/.claude`); the verb exits 3 |
| 27.2a | the user's review and approval of the converted prose set, before anything leaves viascope's `MEMORY.md` (AC-3) |
| 27.2 | reading the Q1 overlap diff before apply; the viascope2 archive go (AC-8; delete or move needs a further go) |
| 27.3 | the explicit acknowledgement before the bdep/thiquet backup (S7) |
| 27.4 | a failed check or an index refusal, which stops the sequence for a user decision (AC-1, AC-5, AC-6 B4); a dir whose project has a live session waits for its acknowledgement (AC-6 S8); the announced start of a daemon in a project that has none (AC-0, added 2026-11-15) |
| 27.5 | cliquedb's session acknowledgement on `proj:cliquedb:*`, or the user's confirmation that no session is live; bug-202's restore (AC-5) rides that same window, and a cross-store row stops it for a report |
| 27.6 | none beyond the report; any hook regeneration waits for a user-gated install window ([[#q3-rehost]]) |

## Lines that change under plan-review Q8 b (2026-11-13) {#q8-b}

**Closed 2026-11-13: Q8 = a, as amended by Q9 (D-Q1 is final,
[[plan-review-2026-11-13#d-q1]]).** No line below changes; the list is kept as a record.
{#q8-b-closed}

As written while Q8 was open ([[open-questions]]): this plan holds under Q8 a or c. Under Q8 b
(save-states kept out at ingest), these lines change:
- the recall of a migrated save-state in [[task-27.5-cliquedb-at-session-boundary]] AC-3 (the
  `savestate_7c4e19d2a8f3` phrase) is replaced by `rmx recall-state`;
- 27.1's mis-typed save-state counts, and the per-store `refresh_pending` / `moved` terms, lose
  their store side.

The file moves, `savestates/` and `rmx recall-state` are unchanged.

## Revision round 1 (2026-11-09) {#rev-round-1}

This round answers [[bsd-plan26-27-spec-review-r1-96feccd]].

rel: derives-from -> [[bsd-plan26-27-spec-review-r1-96feccd]]

| finding | change | anchor |
|---|---|---|
| B2 (verb bridges into the cwd's store) | Every run passes `--store-from-memdir`; 27.0, 27.2 and 27.4 assert the resolved store | [[#approach]], [[task-27.0-organise-merge-from#rev-round-1]], [[task-27.4-quiet-dir-migrations#rev-round-1]] |
| B4 (regeneration drops prose and hooks) | Prose is carried and hooks are keyed by id in every dir; refusal instead of loss | [[#approach]], [[task-27.2-viascope2-fold-and-repoint#rev-round-1]], [[task-27.6-per-store-compile-and-landing#rev-round-1]] |
| S1 (git-tracked memdirs) | `git mv` staged and the user commits; 27.1 inventories tracking per dir | [[#approach]], [[#non-goals]], [[task-27.1-fleet-inventory#rev-round-1]] |
| S7 (bdep/thiquet written in-process) | Explicit acknowledgement gate before backup | [[task-27.3-thiquet-store-repoint#rev-round-1]] |
| S8 (an idle timer is not a session boundary) | Explicit acknowledgement only | [[#approach]], [[task-27.5-cliquedb-at-session-boundary#rev-round-1]] |
| B1 (compile/index ownership) | 27.6 runs 26.6 and 26.7 (19.4 and 19.3) | [[#non-goals]] |
| S5 (one-time refresh) | 27.1 records `refresh_pending` per store before any run | [[task-27.1-fleet-inventory#rev-round-1]] |
| 27 Q1-Q6 verdicts | Sound, taken as written. Q5 note: the enduris daemon is running (pid 82374), and the uninstall must verify it stopped (27.3) | [[#open-questions]] |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

rel: derives-from -> [[bsd-plan26-27-spec-review-r2-8af766a]]

| finding | change | anchor |
|---|---|---|
| s6 (viascope prose migration anchored to no task) | New task 27.2a, ahead of 27.2 and 27.6; user-approved conversion; lossless checker | [[#tasks]], [[task-27.2a-index-prose-to-memories]] |
| s2 (the deploy reaches dirs before this plan backs them up) | Marker gate stated; the pre-deploy fleet snapshot is named | [[#approach]] |
| m3 (`--store-from-memdir` semantics) | It is the default; bad paths are a hard error | [[#approach]] |
| m5 (`~/.claude` count; stop definition) | "2 live + 93 deleted"; exit 3 with the exact commit command | [[#approach]] |
| m6 (27.0 citations) | Fixed in 27.0 | [[task-27.0-organise-merge-from#rev-round-2]] |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan26-27-spec-review-r3-696c3cb]].

| finding | change | anchor |
|---|---|---|
| s2 (the refresh was measured on memdir copies) | Measured on the live path against a store-snapshot copy | [[task-27.1-fleet-inventory#rev-round-3]] |
| s3 (27.2a checker) | Artifact, RED cases, verifiable ADR branch, anchored headers | [[task-27.2a-index-prose-to-memories#rev-round-3]] |
| m1 (27.1 duplicates; 27.6 landing table) | Fixed | [[task-27.1-fleet-inventory#rev-round-3]], [[task-27.6-per-store-compile-and-landing#rev-round-3]] |
| m4 (no compaction until organised) | Headroom ordering; viascope notice | [[#approach]] |
| 27 Q1-Q6 r3 verdicts | All sound. Q6: ble-sniffer is `no store`, not exit 2 | [[#open-questions]] |

## Revision round 4 (2026-11-09) {#rev-round-4}

Answers [[bsd-plan26-27-spec-review-r4-f89e640]].

| finding | change | anchor |
|---|---|---|
| r4 verdicts on 27 Q1, Q3, Q4, Q5 | Recorded as DECIDED (recommendations adopted) | [[#open-questions]] |
| 27 Q2, Q6 | Open at r4; DECIDED by the user at 3ded49e (Q2: archive after 27.2 verifies, no delete; Q6: `~/github/atollogy/bdep/ble_sniffer_mqtt`, `no store`), carried into the text at r5 | [[#open-questions]], [[#rev-round-5]] |
| m2 (27.2a checker) | Whole-line multiset match per block | [[task-27.2a-index-prose-to-memories#rev-round-4]] |

## Revision round 5 (2026-11-09) {#rev-round-5}

Answers [[bsd-plan26-27-spec-review-r5-3ded49e]] (DIRTY 0B/1S/6M). No user decision remains:
the user's 3ded49e decisions (Q2, Q6) are carried into the text here.

rel: derives-from -> [[bsd-plan26-27-spec-review-r5-3ded49e]]

| finding | change | anchor |
|---|---|---|
| s1 (legacy rows in every pre-alias store go dead-path, uncounted) | 27.1 records projected `moved_legacy` and the legacy-duplicate count per store; every apply must match it, exact | [[#approach]], [[#acceptance]], [[task-27.1-fleet-inventory#rev-round-5]] |
| m6 (3ded49e not carried) | `#non-goals` viascope2 line flipped; 27.2 AC-6 and new AC-8 archive the checkout (tarball under `~/.refmatrix/backups/memory-organise/`, tombstone `RETIRED.md`, nothing moved or deleted); r4 table Q2/Q6 rows marked decided; survey and 27.1 AC-4 name `~/github/atollogy/bdep/ble_sniffer_mqtt`, `no store`; 27.1 "latent wipe" restated as prose loss (r4 s1) | [[#non-goals]], [[#survey]], [[#tasks]], [[#rev-round-4]], [[task-27.2-viascope2-fold-and-repoint#rev-round-5]], [[task-27.1-fleet-inventory#rev-round-5]] |
| s1, m1-m5 (plan-26 text) | Folded in plan-26 | [[plan-26-memory-organisation#rev-round-5]] |

## Approval (2026-11-09) {#approval}

Approved on the ch-bsd focused confirm r6-lite at `d396317`
([[bsd-plan26-27-spec-confirm-r6-lite-d396317]]): MEH-only, 0B/0S/2M. r5 m6 (the 3ded49e
decisions) is closed in text and buildable.

rel: derives-from -> [[bsd-plan26-27-spec-confirm-r6-lite-d396317]]

- **n1** and **n2** land in plan-26's task 26.2
  ([[task-26.2-bridge-move-safety#impl-notes-r6]]). n2 matters here: viascope's symlinked memdir
  is the case where an id row lands in `stale_before` and its legacy rows still count in
  `moved_legacy`. 27.1 AC-6 already counts every row on a planned move's from-path, so its
  wording needed no change.
- Every task in [[#tasks]] (27.0, 27.1, 27.2a, 27.2-27.6) has its spec under
  `workflow/plans/plan-27-memory-fleet-rollout-tasks/`.

## Revision round 6 (2026-11-13): plan-review folds {#rev-round-6}

Answers [[plan-review-2026-11-13#lead]] L10, L13 and L45, and user decision D-Q5
([[plan-review-2026-11-13#d-q5]]); spec gap G19. Evidence: [[pop-2026-11-13-contra-a]]
Ca-7 and Ca-8. Status is unchanged (`approved`). The revised task specs go through the lead's
ch-bsd round.

| row | change | anchor |
|---|---|---|
| L13 / Ca-8 (the survey's hook column is stale after 0.82.0) | 27.1 AC-0 refreshes `#survey` and `#facts` first; the stale facts bullet is marked | [[#survey-refresh]], [[#facts-hooks-0820]], [[task-27.1-fleet-inventory#ac-0]] |
| L13 + D-Q5 (Q3 rested on plan-24's mod) | Q3 re-hosted on the marker-found `install-hooks` window plus 27.6's report; the non-goal is amended | [[#q3-rehost]], [[#non-goals]], [[task-27.6-per-store-compile-and-landing#rev-round-4]] |
| L10 / Ca-7 | 26.9 is not a dependency; the two run in parallel after 26.8 | header |
| L45 | User gates collected | [[#user-gates]] |
| Q8 open (brief rule) | Lines named | [[#q8-b]] |

## Revision round 7 (2026-11-13): bsd-spec-t2 {#rev-round-7}

Answers [[bsd-spec-t2-b5fe2d3]] s4 and m7. Status is unchanged.

rel: derives-from -> [[bsd-spec-t2-b5fe2d3]]

| finding | change | anchor |
|---|---|---|
| s4 | 27.5 AC-5 hosts bug-202's live restore: only the two named files, single-file bridge, the same session window, a cross-store row stops it | [[task-27.5-cliquedb-at-session-boundary#r-202b-live]], [[#user-gates]] |
| m7 | Q4 also holds 26.5's home-memdir reroute until 27.1 reports | [[#open-questions]] |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `approved` |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

This revision makes the approved plan and its task specs ready to merge to `master`. They were
approved on 2026-11-14 on branch `spec-wave-t2` (`0fd8a2f`) and never merged. Everything they
cite was re-read at `master` `b2f74b0`, and the fleet facts were re-read on 2026-11-15 from the
LaunchAgents directory, the registry file and the roster memories, all read-only. The T2
findings of [[plan-review-fable-2026-11-14-memory]] are folded. No test was run, no `src/` or
test file was edited, and no store was opened. Status is unchanged (`approved`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: derives-from -> [[plan-review-fable-2026-11-14-queue]]
rel: depends-on -> [[plan-of-plans#freeze]]
rel: depends-on -> [[orchestration#planning]]

### What was folded {#rev-note-fresh-fold}

| source | change | where |
|---|---|---|
| memory review b3 (blocker) | 27.1 AC-0 reads the hook marker over the known candidate list; no tree walk | [[task-27.1-fleet-inventory#fresh-known-list]], [[#q3-rehost]] |
| memory review s30 | 27.1 AC-2 and 27.6 AC-3 compare the git hooks byte for byte, because `--check` cannot see them | [[task-27.1-fleet-inventory#fresh-hooks]], [[task-27.6-per-store-compile-and-landing#rev-note-fresh]] |
| memory review s13 | 27.3: the enduris uninstall is done; AC-4 and AC-6 verify | [[task-27.3-thiquet-store-repoint#half-done]] |
| memory review s8, s21 | 27.4 AC-0 starts a store's daemon before its preview; 27.1 records which roots are registered | [[task-27.4-quiet-dir-migrations#fresh-daemon-first]], [[task-27.1-fleet-inventory#fresh-registered]] |
| memory review s7 | Every apply's bridge: a `deferred` report is re-run before any check | 27.0, 27.2, 27.4, 27.5 revision notes |
| memory review s9 | 27.6 AC-1 asserts recall absence of stale subjects | [[task-27.6-per-store-compile-and-landing#rev-note-fresh]] |
| memory review, row 27.5 | AC-3 names the hook command; AC-5 says what a surplus anchor is (bug-206) | [[task-27.5-cliquedb-at-session-boundary#rev-note-fresh]] |
| memory review n1 | Q8 is closed: Q8 = a | [[#q8-b]] |
| 0.83.0 fleet step (L77) | The hook facts and the survey's bridge column are marked stale with what replaced them | [[#facts-hooks-0830]], [[#survey-stale-1115]] |

{#rev-note-fresh-fold-table}

### What was re-read, and what moved {#rev-note-fresh-cites}

Everything not listed holds as written: the shas, the open-question decisions Q1 to Q6, the
user gates, and the task list.

| cited | at `b2f74b0` / on 2026-11-15 |
|---|---|
| `hooks.py:289-306` (the SessionStart bridge) | `hooks.py:400-406` |
| "cliquedb and viascope have neither the hook" | both have it since 0.82.0 |
| "missed `bdep/thiquet` and `bdep/atlftpd`" | re-installed with 0.83.0 |
| "supervised `~/enduris/thiquet` store" | unsupervised since 2026-11-14; store dir on disk |
| survey: 21 dirs; refmatrix 357 / 290 / 40 | 30 dirs; refmatrix 328 top-level, 47 save-states, 83 impressions |
| "atldb and orderly are supervised" | so are atlftpd, cliquedb, cliquet, viascope, refmatrix and the home store (8 labels) |
| "That window is the one queue item 1 opens for 0.83.0" | it ran (L77) |
| `rmx install-hooks --check` as the drift check | still blind to `.git/hooks/` (bug-209, `recurring`) |

{#rev-note-fresh-cites-table}

### plan-29 and plan-31 {#rev-note-fresh-plans}

Only 27.0 and 27.2a have code or tests. The other six tasks are live steps run with the
deployed `rmx`.

- **29.5 and 29.6.** 27.0's command moves to `cli/memory_cmds.py`. No plan-27 spec cites a
  `cli.py` or `store.py` line, so 29.6 has nothing to rewrite here.
- **29.3.** 27.0 AC-7 and AC-8 make their git calls through `gitrun.run_git`.
- **29.4.** 27.0's and 27.2a's tests take their roots from `rmx_sandbox.short_root`. 27.0's is
  tier `daemon`; 27.2a's is tier `unit`, with its fixtures outside collection.
- **31.6.** 27.0 AC-1 and AC-4, and 27.2 AC-1, find and rewrite references. They use the one
  resolver 31.6 defines ([[task-27.0-organise-merge-from#rev-note-fresh-plans]]).
- **31.2.** No plan-27 AC reads a purge's effect on learned rows.
- **31.1.** A memory file with a non-string `id` shows up as `unplaceable` in a preview
  instead of failing a batch; 27.4 AC-4 already leaves such a file in place and names it.
- **The derive flip.** No plan-27 task edits a derive-pass module. But plan-27 runs after
  26.5's release, which leaves every fleet store behind code for four passes until it is
  re-derived ([[task-26.5-memory-organise-verb#fresh-derive]]). If the user's answer to that
  is "re-derive each store in its plan-27 window", the forced reingest joins 27.3 AC-2, 27.4,
  27.5 and 27.6 as a step, each with its own backup.

### Proposals for the lead {#rev-note-fresh-proposals}

None of these is decided. Each needs a ruling, or a decision entered in
[[plan-of-plans#decisions]], before a spec states it as a rule. The plan-26 items are in
[[plan-26-memory-organisation#rev-note-fresh-proposals]].

- **P27-1: who fixes bug-209.** The byte compare in 27.1 and 27.6 is a procedure. The fix
  (`--check` diffs each marked `.git/hooks/<name>`) has no owner task. Options: 27.0 carries
  it, as this plan's only code task; or it is deferred with a review date. Recommended: 27.0
  carries it, because plan-27's landing report is the first consumer and the change is a few
  lines beside code 27.0 already touches in the CLI. It needs the freeze's admission, since it
  is a bug that hides failures and not one that breaks something live. {#p27-1}
- **P27-2: a twin count in the inventory.** A new 27.1 AC-6 column: per store, the `kind=doc`
  rows under a memory dir, and how many carry inbound `rel:` edges
  ([[task-27.1-fleet-inventory#fresh-twins]]). Recommended: yes. It is a read, and it is the
  number that says whether a store's forced reingest after 26.5 does real work. {#p27-2}
- **P27-3: cat-herder after 27.4.** 27.4 AC-0 starts cat-herder's daemon so the resolver and
  the bridge work. Whether it is then supervised for good (`rmx daemon launchctl install`) is
  not this plan's to decide. Recommended: ask the user once, at 27.4's announcement, as with
  atlftpd on 2026-11-14. {#p27-3}
