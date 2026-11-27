---
gmd: "0.1"
id: task-27.6-per-store-compile-and-landing
title: "Task 27.6: re-compile subjects per store, regenerate each MEMORY.md, and report how future save-states land"
tags: [task, plan-27, compile, subjects, memory-index, hooks, drift]
metadata:
  node_type: task
  status: pending
  plan: plan-27-memory-fleet-rollout
  updated: 2026-11-15
---

# Task 27.6: per-store compile, index and landing {#root}

> Plan: [[plan-27-memory-fleet-rollout]]
> Status: Pending
> Depends on: [[task-27.2-viascope2-fold-and-repoint]], [[task-27.3-thiquet-store-repoint]],
> [[task-27.4-quiet-dir-migrations]], [[task-27.5-cliquedb-at-session-boundary]]

rel: part-of -> [[plan-27-memory-fleet-rollout]]
rel: depends-on -> [[task-26.6-compile-subject-hygiene]]
rel: depends-on -> [[task-26.7-memory-index-by-subject]]

## Requirements {#requirements}

1. **AC-1: compile once per store, not per dir.** For each store whose memory partition was
   touched (cliquedb, cliquet, viascope, bdep/thiquet, atldb, orderly, cat-herder, atlftpd, and
   the home/global store only if plan Q4 says so), run the `memory_compile` verb with
   `--apply`, scope `memory`, through that store's daemon. This is 26.6, which builds 19.4.
   Record:
   - the subjects marked `stale` (19.4 R5), with their `stale_new`/`stale_total`;
   - that `rmx daemon status` shows no stale `memory-compile` line;
   - the label grade band, or "not graded" with a reason;
   - recall absence of the stale subjects, with and without `--include-subjects`, and the
     control, as [[task-26.8-refmatrix-live-rollout#fresh-recall]] runs it (2026-11-15: 25.1
     AC-6 shipped in 0.83.0).
2. **AC-2: regenerate `MEMORY.md` per 19.3, as built by 26.7,** in each store-backed dir:
   - live-subject blocks;
   - `rmx memory index --check-reach` passes;
   - carried prose and id-keyed hooks are preserved (B4);
   - under budget, with `--check` in sync. viascope's index goes from 33 KB to under 24,000 chars. That is reachable only
   because 27.2a converted its 22,643 chars of prose: carried prose is at most 6,000 chars, and
   the rest is entries and 19.3 blocks. The fold count is stated (r2 s6).
3. **AC-3: landing report.** One table, one row per project:
   - `organised`: is `.memory-layout` present? (r3 m1)
   - Does `rmx save-state` write `savestates/`? Only where `organised` is true. The deployed
     binary is the same everywhere, but the MARKER decides (26.3 AC-1). Verify with
     `rmx save-state --dry-run` in one organised and one un-organised project: the target is
     `savestates/` in the first and the top level in the second.
   - Does a SessionStart bridge hook exist?
   - `rmx install-hooks --check` drift, AND the git hooks compared byte for byte with the
     generated scripts, because `--check` does not read `.git/hooks/` (bug-209, `recurring`).
     The method is [[task-27.1-fleet-inventory#fresh-hooks]]; the repos are the roster's.
   - Recommended action, per plan Q3 as re-hosted on 2026-11-13
     ([[plan-27-memory-fleet-rollout#q3-rehost]]): report only. Each drifted repo is listed as
     input to the next marker-found `install-hooks` window, which is user-gated. Plan-24 no
     longer hosts the regeneration (D-Q5).
4. **AC-4: close-out.** Bring `workflow/plan-of-plans.md`'s plan-27 row up to date (by the plan
   owner), bring `handoff.md` up to date, and get `@ch-bsd` over the range to CLEAN.

## Files to Create / Modify {#files}

- Create `workflow/implementation_summaries/task-27.6-per-store-compile-and-landing.md`.
- Create `workflow/review-output/27.6-*.log`.

## Test Strategy {#test-strategy}

Live verification through each store's daemon.

## Revision round 1 (2026-11-09) {#rev-round-1}

Answers [[bsd-plan26-27-spec-review-r1-96feccd]].

| finding | change | anchor |
|---|---|---|
| B1 (compile/index ownership) | Runs 26.6 (19.4) and 26.7 (19.3); the mark is `stale` | AC-1, AC-2 |
| B4 (prose and hooks) | Carried and preserved | AC-2 |

## Revision round 2 (2026-11-09) {#rev-round-2}

Answers [[bsd-plan26-27-spec-review-r2-8af766a]].

| finding | change | anchor |
|---|---|---|
| s6 (unreachable expected number) | The 24,000-char target is tied to 27.2a's at-most-6,000-char carried prose | AC-2 |

## Revision round 3 (2026-11-09) {#rev-round-3}

Answers [[bsd-plan26-27-spec-review-r3-696c3cb]].

| finding | change | anchor |
|---|---|---|
| m1 (the landing table attributed `savestates/` to the binary, not the marker) | `organised` column; dry-run in one organised and one un-organised project | AC-3 |

## Revision round 4 (2026-11-13) {#rev-round-4}

Answers [[plan-review-2026-11-13#lead]] L13 and [[plan-review-2026-11-13#d-q5]]. Status is
unchanged (`pending`).

rel: derives-from -> [[plan-review-2026-11-13#d-q5]]

| finding | change | anchor |
|---|---|---|
| L13 + D-Q5 (Q3's "rides plan-24" has no host once plan-24 D1 is superseded) | AC-3's recommended action points at the marker-found `install-hooks` window | AC-3 |

## Approval (2026-11-14, d9co) {#approval-2026-11-14}

| decision | basis | status |
|---|---|---|
| The spec-wave revisions in this file are approved by the lead on the user's pattern (d9co) after ch-bsd bsd-spec-t2 r8 MEH-only (0B/0S/2M), folded at `8ea3230` per L66 with no further round | [[bsd-spec-t2-r8-e3cd4c7]] (over `spec-wave-t2` up to `e3cd4c7`; r1-r7 in the same ledger) | `metadata.status` stays `pending`, which means approved to build within the records above |

rel: derives-from -> [[bsd-spec-t2-r8-e3cd4c7]]

## Revision note (2026-11-15, freshness) {#rev-note-fresh}

Re-read at `master` `b2f74b0`. The plan-wide tables are in
[[plan-27-memory-fleet-rollout#rev-note-fresh]]. Status is unchanged (`pending`).

rel: derives-from -> [[plan-review-fable-2026-11-14-memory]]

| source | change | where |
|---|---|---|
| memory review s9 | AC-1 asserts recall absence of stale subjects per store, with the control | AC-1 |
| memory review s30 | AC-3's drift column also compares the git hooks byte for byte | AC-3 |

{#rev-note-fresh-fold-table}

| cited | at `b2f74b0` |
|---|---|
| the `memory_compile` verb with `--apply`, scope `memory` | `rmx memory compile --apply` (`cli.py:13638`); built by 26.6, live since 0.82.0 |
| `stale_new` / `stale_total` | `consolidate.py:802-824` |
| `rmx save-state --dry-run` | exists |
| `rmx memory index --check-reach` | built by 26.7, not yet on `master` |
| the store list in AC-1 | bdep/thiquet is unsupervised until 27.3; cat-herder's daemon is started by 27.4 AC-0 |

{#rev-note-fresh-cites-table}

**plan-29 and plan-31.** No code and no test. AC-4's close-out follows [[orchestration#pop-truth]]:
the plan-of-plans row changes in the same commit as the state it records. {#rev-note-fresh-plans}
