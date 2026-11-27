---
gmd: "0.1"
id: task-27.3-thiquet-store-repoint
title: "Task 27.3: supervise the real thiquet store (bdep/thiquet), retire the empty ~/enduris/thiquet one"
tags: [task, plan-27, thiquet, supervision, launchd, hub, repoint, retire]
metadata:
  node_type: task
  status: pending
  plan: plan-27-memory-fleet-rollout
  updated: 2026-11-15
---

# Task 27.3: thiquet supervision repoint {#root}

> Plan: [[plan-27-memory-fleet-rollout]]
> Status: Pending
> Depends on: [[task-27.1-fleet-inventory]]

rel: part-of -> [[plan-27-memory-fleet-rollout]]
rel: reinforces -> [[feedback_launchd_install_force_leaves_it_unloaded]]
rel: reinforces -> [[feedback_hub_restart_via_launchctl]]
rel: depends-on -> [[plan-of-plans#decisions]] {row: "plan-27 · 27.3"}

## Requirements {#requirements}

User (2026-11-08): "bdep-thiquet is correct." `~/github/atollogy/bdep/thiquet` is the real repo
(origin `git@github.com:tangentland/thiquet.git`, last commit `234a972` on 2026-11-08). It has
its own `.refmatrix/`, which is NOT supervised. `~/enduris/thiquet` is not a git repo. It holds
`.obsidian/`, `CLAUDE.md` (215 B, a primer include) and `.refmatrix/` (25 MB). That store IS
supervised (`com.refmatrix.daemon.thiquet-369d4c5eeb65`, plist WorkingDirectory
`~/enduris/thiquet`), and an earlier check found it empty. The memdir `-bdep-thiquet` (34
memories, 13 save-states) is correct and stays.

**Half of this is done (freshness 2026-11-15, [[#rev-note-fresh]]).** On 2026-11-14 the user said
"drop the enduris/thiquet daemon". Its LaunchAgent was uninstalled and the plist backed up to
`~/.refmatrix/backups/enduris-thiquet-daemon-2026-11-14/`; the store dir stays on disk (ruling
L77; [[project_fleet_roster_1114#enduris-thiquet]]). On 2026-11-15 no `thiquet` label is
installed. bdep/thiquet got the full hook layer in the 0.83.0 fleet step and still has no
daemon. AC-4 and AC-6 are restated below; AC-1, AC-2, AC-3 and AC-5 stand. {#half-done}

1. **AC-1: inventory what points at `~/enduris/thiquet`.**
   - the launchd plist and label;
   - the `rmx hub status` entry and `~/.refmatrix/registry.json` (it did not list thiquet on
     2026-11-08; record what the hub learns from);
   - any hook or settings file in either tree;
   - any `source_path` under it in any store (a global-store daemon read);
   - session-indexer labels.
   Record each with its action.
2. **AC-2: bdep/thiquet's store state, announced, quiesced, then backed up (S7).**
   - bdep/thiquet has NO daemon, and a live session writes its catalog in-process: `cli.log`
     shows agent `sync` writes at 2026-11-08T23:25, and `catalog.A.duckdb` has mtime 23:25. So
     "daemon stopped" holds no writer. Since the 0.83.0 fleet step its generated hooks write
     in-process too: each SessionStart bridges the memdir, and each commit syncs.
   - Before the backup, get an explicit acknowledgement (from the user, or on the bus channel of
     thiquet's session) that every thiquet session is ended, and verify that no process has its
     cwd under `~/github/atollogy/bdep/thiquet` (`lsof +D` on `.refmatrix/`, which must be empty).
     There is no idle timer.
   - Then `tar` `.refmatrix/`. Then:
   - run `rmx derive` / `rmx daemon status` in that root, plus entity and memory counts;
   - if the derive is stale or the store is empty, `rmx reingest --force` through its own daemon
     after supervision, and record the before and after counts.
3. **AC-3: supervise bdep/thiquet.** Run `rmx daemon launchctl install` in
   `~/github/atollogy/bdep/thiquet`. Then `launchctl print gui/$UID/<label>` must show it loaded
   and running (install `--force` can leave it unloaded, so verify, never assume). `rmx hub
   status` must list `/Users/tholley/github/atollogy/bdep/thiquet/.refmatrix` at the deployed
   version. This is also what puts the root in 26.5's resolver's candidate set, so 27.4 can
   organise the thiquet memdir from a refmatrix session
   ([[task-26.5-memory-organise-verb#fresh-candidates]]).
4. **AC-4: unsupervise and retire `~/enduris/thiquet`'s store.**
   - The uninstall ran on 2026-11-14, so this step verifies and does not uninstall: the label
     is absent from `launchctl list`, and no `com.refmatrix.daemon.thiquet-*` plist is in
     `~/Library/LaunchAgents/`. If either is present, stop and report: something re-installed
     it.
   - Back up its `.refmatrix/` to `~/.refmatrix/backups/thiquet-enduris-<ts>.tar.gz`.
   - Leave a tombstone `README.md` naming bdep/thiquet.
   - Do NOT delete the directory or its `.obsidian/`/`CLAUDE.md` (plan Q5).
   - `rmx hub status` no longer lists it. A hub that was running on 2026-11-14 kept a stale
     line until its next restart; a line that is still there after a restart is a bug row.
5. **AC-5: memory reaches the right store.** In bdep/thiquet, after 27.4 organises its memdir:
   `rmx memory recall "<phrase unique to a thiquet memory>"` returns it, and `rmx recall-state`
   resumes from the newest of its 13 save-states.

6. **AC-6: the enduris daemon is really stopped (Q5 note).** `ps` shows no process for
   `thiquet-369d4c5eeb65`, and no process holds `~/enduris/thiquet/.refmatrix/` open
   (`lsof +D`, empty). pid 82374 was observed at the 2026-11-09 review; the uninstall of
   2026-11-14 should have ended it, and this AC is what checks that.

## Files to Create / Modify {#files}

- Use only the `launchctl`/hub commands, and touch store data only through daemon ops.
- Create `workflow/implementation_summaries/task-27.3-thiquet-store-repoint.md`.

## Test Strategy {#test-strategy}

Live verification. Every step is announced to the user and backed up first. Restart the hub, if
needed, with `rmx hub stop` plus ONE `launchctl kickstart`.

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]].

| finding | change | anchor |
|---|---|---|
| S7 (backs up a store being written in-process) | Explicit acknowledgement plus an empty `lsof` before the tar; no idle timer | AC-2 |
| 27 Q5 note (the enduris daemon is running, pid 82374) | AC-4 verifies the process is gone, not only the label | AC-4 |

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read on 2026-11-15 against the fleet as it is (read-only: the LaunchAgents directory, the
registry file, the roster memory). The plan-wide tables are in
[[plan-27-memory-fleet-rollout#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]
rel: depends-on -> [[project_fleet_roster_1114]]

| source | change | where |
|---|---|---|
| memory review s13 | The enduris uninstall is done; AC-4 verifies it, backs up the store and writes the tombstone | [[#half-done]], AC-4 |
| the same | AC-6 checks the process and open files, not only the label | AC-6 |
| 0.83.0 fleet step | bdep/thiquet's hooks now write its store in-process as well | AC-2 |
| memory review s21 | Supervising bdep/thiquet is what lets 26.5's resolver find it | AC-3 |

{#rev-note-fresh-fold-table}

| cited | on 2026-11-15 |
|---|---|
| "That store IS supervised (`com.refmatrix.daemon.thiquet-369d4c5eeb65`)" | no `thiquet` label installed; the plist is in `~/.refmatrix/backups/enduris-thiquet-daemon-2026-11-14/` |
| `~/enduris/thiquet/.refmatrix/` | still on disk |
| `~/github/atollogy/bdep/thiquet/.refmatrix/` | on disk; not supervised; not in the registry |
| "Run `rmx daemon launchctl uninstall` in `~/enduris/thiquet`" | done on 2026-11-14 |

{#rev-note-fresh-cites-table}

**plan-29 and plan-31.** This task has no code and no test. `rmx reingest --force` in AC-2 is
the same re-derive that 26.5's release asks of every store
([[task-26.5-memory-organise-verb#fresh-derive]]); if AC-2 runs after that release, one forced
reingest serves both. {#rev-note-fresh-plans}
