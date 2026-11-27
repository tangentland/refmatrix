---
gmd: "0.1"
id: task-27.5-cliquedb-at-session-boundary
title: "Task 27.5: cliquedb's memory dir is organised at its session boundary, announced on its bus channel"
tags: [task, plan-27, cliquedb, migration, bus, session-boundary]
metadata:
  node_type: task
  status: pending
  plan: plan-27-memory-fleet-rollout
  updated: 2026-11-15
---

# Task 27.5: cliquedb, staged {#root}

> Plan: [[plan-27-memory-fleet-rollout]]
> Status: Pending
> Depends on: [[task-27.1-fleet-inventory]], [[task-27.4-quiet-dir-migrations]]

rel: part-of -> [[plan-27-memory-fleet-rollout]]
rel: related-to -> [[task-26.4-savestate-mtype-normalisation]]
rel: depends-on -> [[task-26.5-memory-organise-verb#r-202b]]

## Requirements {#requirements}

cliquedb has 248 memories, 63 save-states (4 typed `project` by hand) and 6 non-GMD files, and
it has an ACTIVE session. Moving files under a running session could race its own memory
writes. It would also race its `rmx save-state`, which, once deployed, writes `savestates/`
itself.

1. **AC-1: stage.** Save the `organise` preview to `workflow/review-output/27.5-cliquedb.log`
   and post a bus message on `proj:cliquedb:*`. The message gives what will move, the 4
   type rewrites, the 6 non-GMD files left in place, the backup location, and the request to
   apply at the next session end.
2. **AC-2: apply only on an explicit acknowledgement (S8).**
   - Apply only after the cliquedb session acknowledges on `proj:cliquedb:*`, or the user confirms
     that no cliquedb session is live.
   - Verify it: no Claude process has its cwd under `~/github/atollogy/bdep/cliquedb`.
   - There is NO idle-timer fallback. A resumed session edits the paths it loaded from the old
     `MEMORY.md`, and a Write that recreates a top-level file with an existing id would trip
     26.2's duplicate refusal.
   - Back up first, with `--store-from-memdir` (B2). Then `--apply`. A bridge that reports
     `deferred` is re-run after the named job ends, before AC-3
     ([[task-26.5-memory-organise-verb#fresh-deferred]]).
   - cliquedb's 29 prose lines are carried (B4).
3. **AC-3: verify.**
   - `--check` is clean.
   - In cliquedb's root, `rmx memory recall "<phrase unique to savestate_7c4e19d2a8f3>"` returns
     it with `--include-session` and NOT in hook mode. This shows the type rewrite reached the
     store, which matters to bug-164. "Hook mode" is the generated SessionStart command as
     deployed (`rmx memory recall --session-start --k 12 --scope both --pack --timeout 10`,
     `hooks.py:396-397` at `b2f74b0`): run by hand in cliquedb's root, its output does not name
     the save-state (named 2026-11-15, [[#rev-note-fresh]]).
   - `rmx recall-state` resumes.
4. **AC-4: report back on the bus** with the counts and the tarball path.

5. **AC-5: bug-202's two anchor sets, live (rev 7, 2026-11-13).** Only if
   [[task-26.5-memory-organise-verb#r-202a]] found the files. If 26.5 took R-202c (not found),
   this AC records "not applicable" with the 26.5 log path, and nothing runs. {#r-202b-live}
   - **Why here.** The only `guardrail-*` memory files on disk are in cliquedb's memdir
     ([[task-26.5-memory-organise-verb#bug202-why]]). The restore therefore runs inside this
     task's session-boundary window, after AC-2's acknowledgement, never as a separate apply.
   - **Only the two named files, from the row's store root.** For each found file, run the
     single-file bridge that 26.5 built, `rmx ingest-gmd --as-memory --force-rebridge <file>`,
     with the cwd set to the root of the store R-202a recorded for the row (refmatrix's on
     2026-11-13). The bridge writes the caller's store, so the cwd is the target. The log records
     `rmx version -v` and the resolved store before the run. Never a full organise, and no other
     file (rev 8, bsd-spec-t2-r2 n6).
   - **Same store, or stop.** The restore must write the store that holds the row (R-202a
     recorded it; it was refmatrix's on 2026-11-13). If the file's memdir resolves to a different
     store from the row's, the restore does not run. Instead, log a bug row (a cross-store memory
     row) and report it to the user.
   - **Check, by name and count.** Read through the row's store's daemon: the memory's `x#…`
     anchor concepts equal the file's `{#anchor}` set, by name and count. Before the restore the
     set is empty. Record both reads.
   - **A surplus is bug-206, not a failure of this AC (2026-11-15).** bug-206 is open: a heading
     deleted in place leaves its `x#…` concept behind. If the store holds an anchor the file no
     longer has, the restore still passes when every anchor of the file is present by name; the
     surplus names are recorded against bug-206. A missing anchor fails, as before.
   - The bug-202 row's restore note is closed with the result and the log path.

## Files to Create / Modify {#files}

- Modify the live dir through the verb only.
- Create `workflow/implementation_summaries/task-27.5-cliquedb-at-session-boundary.md`.

## Test Strategy {#test-strategy}

Live verification through cliquedb's daemon only.

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]].

| finding | change | anchor |
|---|---|---|
| S8 (an idle timer is not a session boundary) | Explicit acknowledgement plus a process check only | AC-2 |
| B2, B4 | `--store-from-memdir`; prose carried | AC-2 |

## Lines that change under plan-review Q8 b (2026-11-13) {#q8-b}

**Closed 2026-11-13: Q8 = a, as amended by Q9 (D-Q1 is final,
[[plan-review-2026-11-13#d-q1]]).** AC-3 stands as written. {#q8-b-closed}

As written while Q8 was open ([[open-questions]]): this spec holds under Q8 a or c. Under Q8 b
(save-states kept out at ingest), AC-3's `rmx memory recall` of `savestate_7c4e19d2a8f3` cannot pass, and with it
goes its point that "the type rewrite reached the store". It is replaced by `rmx recall-state`
alone, plus a check that the file's `metadata.type` was rewritten. AC-1's 4 type rewrites (file
edits) stay.

rel: derives-from -> [[plan-27-memory-fleet-rollout#q8-b]]

## Revision round 7 (2026-11-13) {#rev-round-7}

Answers [[bsd-spec-t2-b5fe2d3#s4]] with the lead's ruling. 26.5's restore was a full organise
apply that could run out of order, or in another project's dir. It moves here, to AC-5: only the
two named files, through the single-file bridge, at this task's session boundary, checked by name
and count. Status is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-b5fe2d3]]

## Revision round 8 (2026-11-13) {#rev-round-8}

Answers [[bsd-spec-t2-r2-091dec9#n6]]. AC-5 pins the cwd: the root of the store holding the row,
recorded with `rmx version -v` and the resolved store. A cross-store row still stops it. Status
is unchanged (`pending`).

rel: derives-from -> [[bsd-spec-t2-r2-091dec9]]

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read at `master` `b2f74b0`. The memory review found this spec ready with edits. The plan-wide
tables are in [[plan-27-memory-fleet-rollout#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| source | change | where |
|---|---|---|
| memory review, readiness row 27.5 | AC-3 names the hook command it means | AC-3 |
| the same | AC-5 says what a surplus anchor is (bug-206) and that it does not fail the restore | AC-5 |
| memory review s7 | A deferred bridge is re-run before AC-3 | AC-2 |
| memory review n1 | Q8 is closed | [[#q8-b]] |

{#rev-note-fresh-fold-table}

| cited | at `b2f74b0` / on 2026-11-15 |
|---|---|
| "hook mode" | `hooks.py:396-397` (SessionStart), `:453` (per prompt), `:482` (PreCompact) |
| `rmx ingest-gmd --as-memory --force-rebridge <file>` | not built; 26.5 R-202b builds it only if R-202a finds the files |
| cliquedb: supervised, hooks installed | label `com.refmatrix.daemon.cliquedb-cdb249698cb7` present; in the 0.83.0 roster |
| 248 memories, 63 save-states, 6 non-GMD | not re-read; 27.1 AC-0 re-measures |

{#rev-note-fresh-cites-table}

**plan-29 and plan-31.** No code and no test. AC-5's anchor read is by name through the daemon
and does not depend on 31.6. If 31.2 lands first, the single-file bridge's purge of stale anchor
concepts follows 31.2's rule for protected rows, and AC-5 records what it kept.
{#rev-note-fresh-plans}
