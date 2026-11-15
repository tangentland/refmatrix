---
gmd: "0.1"
id: task-27.4-quiet-dir-migrations
title: "Task 27.4: organise every remaining memory dir, one at a time, backed up, with a recall check per store-backed dir"
tags: [task, plan-27, migration, memory-dir, rollback]
metadata:
  node_type: task
  status: pending
  plan: plan-27-memory-fleet-rollout
  updated: 2026-11-15
---

# Task 27.4: quiet-dir migrations {#root}

> Plan: [[plan-27-memory-fleet-rollout]]
> Status: Pending
> Depends on: [[task-27.1-fleet-inventory]]; for the thiquet dir, also
> [[task-27.3-thiquet-store-repoint]]

rel: part-of -> [[plan-27-memory-fleet-rollout]]
rel: reinforces -> [[feedback_verify_memory_by_recall_not_get]]

## Requirements {#requirements}

Scope: every non-empty dir in [[plan-27-memory-fleet-rollout#survey]] except refmatrix (26.8),
viascope and viascope2 (27.2) and cliquedb (27.5). Order: smallest first. The home dir
(`-Users-tholley`, global store) goes last (plan Q4).

0. **AC-0: the store's daemon is up first (freshness 2026-11-15, [[#fresh-daemon-first]]).**
   For each store-backed dir, before its preview: `rmx daemon status` in that project's root
   shows a running daemon at the deployed version. If none runs, start it (`rmx daemon start`
   in that root, announced like every live step) and record that it was started.
1. **AC-1: one dir at a time.** For each dir:
   1. announce it;
   2. run the `organise` preview and save it to `workflow/review-output/27.4-<slug>.log`;
   3. `--apply`, which takes the backup first. A bridge that reports `deferred` has bridged
      nothing: re-run it after the named job ends, before step 4
      ([[task-26.5-memory-organise-verb#fresh-deferred]]);
   4. `--check` must be clean;
   5. only then start the next dir.
   A failure stops the sequence. It does not get skipped.
2. **AC-2: store-backed dirs prove it by recall.** For cliquet, thiquet (after 27.3), atldb,
   orderly, cat-herder, atlftpd and home: `rmx memory recall "<phrase unique to one moved
   memory>"` in that project's root returns it. Where the dir has save-states,
   `rmx recall-state` shows the newest from `savestates/`.
3. **AC-3: no-store dirs are file-only, and the output says so.** For the no-store dirs
   (portal, intropretor, enduris-*, evolution, gmd, ble-sniffer-mqtt), the verb reports
   `no store` and the bridge is not run. `MEMORY.md` is regenerated (kind-grouped).
4. **AC-4: non-GMD and unplaceable files are left where they are and named.** For example the
   home dir's 1 non-GMD file stays at the top level, and it is listed in the summary with a
   proposed fix for the user.
5. **AC-5: rollback is per dir.** Name each tarball in the summary. If any AC-2 check fails, run
   `--rollback` for that dir only, log a bug row, and stop.

6. **AC-6: round-1 rules, per dir.**
   - **B2.** Every run passes `--store-from-memdir`. The preview's resolved store must equal the
     27.1 mapping for that dir, or the dir stops.
   - **B4.** Prose (cliquet: 8 lines) is carried, and hooks are kept by id. A refusal stops the
     sequence for a user decision.
   - **S1.** Tracked files (`~/.claude`) are staged with `git mv`, and the user commits before the
     next dir.
   - **S8.** A dir whose project has a live session waits for that session's acknowledgement.

## Files to Create / Modify {#files}

- Modify the live dirs through the verb only.
- Create `workflow/implementation_summaries/task-27.4-quiet-dir-migrations.md`.

## Test Strategy {#test-strategy}

Live verification. All store work goes through each project's daemon. Where a project has no
daemon, the bridge's `require_daemon` rule applies: in-process only when there is no daemon, and
never on a busy one. **Restated 2026-11-15:** AC-0 starts the daemon first, so the in-process
route is not taken here ([[#fresh-daemon-first]]).

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]].

| finding | change | anchor |
|---|---|---|
| B2 (wrong store) | `--store-from-memdir`; the preview must name the expected root | AC-6 |
| B4 (prose and hooks) | Carried prose and id-keyed hooks; refusal stops the sequence | AC-6 |
| S1 (tracked memdirs) | Staged in `~/.claude`; the user commits per dir | AC-6 |
| S8 (live sessions) | The project's acknowledgement first; no idle timer | AC-6 |

## Freshness folds (2026-11-15) {#fresh-folds}

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

### The daemon is started first (memory review s7, s8, s21) {#fresh-daemon-first}

Three shipped facts make "in-process when there is no daemon" the wrong route for this task:

- **The resolver cannot see an unregistered store.** From a refmatrix session, 26.5's verb
  reports `no store` for a memdir whose store is neither supervised nor in the registry, and
  skips the bridge with no error ([[task-26.5-memory-organise-verb#fresh-candidates]]). On
  2026-11-15 that is `bdep/cat-herder`, which AC-2 lists as store-backed, and `bdep/thiquet`
  until 27.3 supervises it. A recall check there can pass on rows that were never refreshed.
  Starting the daemon registers the root.
- **The in-process opener refuses a git-tracked catalog** (bug-212;
  [[task-26.5-memory-organise-verb#fresh-refusal]]). bug-214 found tracked store files in
  cliquet and atldb, still tracked on some of their branches. Both are supervised, so with
  their daemon up the bridge never reaches the opener.
- **A deferred bridge is not a bridge** ([[task-26.5-memory-organise-verb#fresh-deferred]]).

So:

- **AC-0** (new) puts a running daemon in front of every store-backed dir's preview.
- **AC-1 step 3** re-runs a deferred bridge before the check.
- **AC-6 B2 already stops a mismatch.** If the preview's resolved store differs from 27.1's
  mapping, `no store` included, the dir stops. AC-0 is what makes them agree.
- A daemon that this task started is left running or stopped as it was found, and the summary
  says which. Whether cat-herder is then supervised for good is the user's call; it is not this
  task's.

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read on 2026-11-15. The plan-wide tables are in
[[plan-27-memory-fleet-rollout#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| source | change | where |
|---|---|---|
| memory review s8, s21 | AC-0: the store's daemon is up before the preview | AC-0, [[#fresh-daemon-first]] |
| memory review s7 | A deferred bridge is re-run before `--check` | AC-1 |
| the test strategy's "in-process only when there is no daemon" | not taken: AC-0 comes first | [[#test-strategy]] |

{#rev-note-fresh-fold-table}

| cited | on 2026-11-15 |
|---|---|
| store-backed: cliquet, thiquet, atldb, orderly, cat-herder, atlftpd, home | all seven have a store on disk; cat-herder and bdep/thiquet are unsupervised and unregistered |
| no-store: portal, intropretor, enduris-*, evolution, gmd, ble-sniffer-mqtt | `~/claude_tools/gmd` has no `.refmatrix/`; the others are re-read by 27.1 |

{#rev-note-fresh-cites-table}

**plan-29 and plan-31.** No code and no test. After 31.1, a memory file whose frontmatter `id`
is not a string shows up in the preview's `unplaceable` list instead of failing the batch, which
AC-4 already handles (left in place and named). {#rev-note-fresh-plans}
