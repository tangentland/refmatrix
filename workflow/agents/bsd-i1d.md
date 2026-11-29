---
gmd: "0.1"
id: agent-brief-bsd-i1d
title: "Brief: ch-bsd r1 on task I1.d, the first skills and triggers (T3), after its rebase onto I1.c"
tags: [agent-brief, ch-bsd, plan-32, i1d, skills]
metadata:
  node_type: brief
  created: 2026-11-28
---

# bsd-i1d: one ch-bsd pass on I1.d {#root}

rel: implements -> [[task-I1.d-first-skills]]
rel: depends-on -> [[agent-brief-red-wave-1126]]

I1.d is a large change on a shared path (packaged skills, triggers and gates compiled into every
project's dispatcher), so it gets its one ch-bsd pass (ORCHESTRATION `#task` step 4) now that it
has merged I1.c (L278) and its verify set is green. {#lead}

## The range {#range}

- I1.d's own change is `8485195d..cea912ae`: `8485195d` is master with I1.c merged, so the diff is
  I1.d alone, conflict resolutions included (14 src files, +651 / -25). Clone
  `/Volumes/littlebig/refmatrix-bsd-i1d`, branch `bsd-i1d-r1` at `cea912ae`.
- Spec `workflow/plans/plan-32-tasks/task-I1.d-first-skills.md`; rulings L217, L226, L229, L278,
  L303, L311 (6), L324 in `workflow/ledgers/rulings.md` (read the dev tree's copy).
- green-i1d's summary `workflow/implementation_summaries/task-I1.d-first-skills.md` and its rebase
  report (the merge `1de6063a` commit body names every conflict and its resolution); RED's notes
  `workflow/review-output/i1d-red-notes.md`; the lane logs in green-i1d's clone
  (`i1d-rebase-final-0/1`, `i1d-rebase-units`, `i1d-rebase-sync`, `i1d-rebase-hookwiring*`) and
  the earlier mutant logs. Read the logs; spot-run at most 2.

{#range-body}

## Where to look first {#focus}

- The merge with I1.c: each of the six conflict resolutions in `1de6063a`. Did either side's
  behaviour drop out? `test_hook_wiring` keeps RED's no-unit leg (lead fold `338f1f85`, plant
  `3137d6d7`); `practice.md`'s manifest names I1.d's units as filling I1.c's slots.
- The compiled `.claude/rmx-instructions.json` and `.prefilter` were regenerated (30 units), not
  hand-merged: does `install-hooks --check` pass in a fresh sandbox project at `cea912ae`, and do
  I1.c's denies still fire with I1.d's gates installed (the same envelope through the generated
  command)?
- The gates (`brief`, `lane-verify`, `mutation-loop`, `release-deploy`): each through the real
  PreToolUse command, deny on the first envelope and pass when its condition holds (AC-10); the
  once-per-session entry (green-i1d's `cea912ae` fixture fix moved a fire fixture into its own
  session; is the once entry right in production, or did the fixture hide a defect?).
- The preloads (AC-8 is the lead's at the merge): the skill bytes each agent's list costs, and a
  preload whose file is missing fails loudly.
- Every failure path is loud (CLAUDE.md `#no-silent-failures`).

{#focus-body}

## Rules and report {#rules}

- The machine must be on AC power for lane runs (`pmset -g batt`); on battery, read and probe in a
  sandbox only (feedback_check_power_before_diagnosing_slow_lanes). Group A lanes, at most 2 runs
  at a time, `--timeout=900`.
- Probes in a throwaway sandbox under `/private/tmp/claude-501/`, never a live store. Never run
  `find /`; never export `REFMATRIX_ROOT`.
- Box: 75 minutes. Return the report as text in the ch-bsd form (verdict, findings by severity
  with SA questions and prior/reach/class for BULLSHIT and GATE, the OPEN rows to add); the lead
  persists it.

{#rules-body}
