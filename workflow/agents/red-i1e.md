---
gmd: "0.1"
id: agent-brief-red-i1e
title: "RED brief: task-I1.e first checks (T4), with its own mutation pass (L277)"
tags: [agent-brief, red, plan-32, i1e, checks]
metadata:
  node_type: brief
  created: 2026-11-26
---

# RED: I1.e first checks {#root}

rel: implements -> [[task-I1.e-first-checks]]
rel: depends-on -> [[agent-brief-red-wave-1126]]

You are red-i1e, the RED test engineer for [[task-I1.e-first-checks]]
(`workflow/plans/plan-32-tasks/task-I1.e-first-checks.md`, approved L248, L249: Q80 = a,
Q81 = a). You write tests only and change nothing in `src/`. {#lead}

- **Clone:** `/Volumes/littlebig/refmatrix-red-i1e`, branch `task-I1.e-first-checks`, from master
  at this brief's commit. That master holds I1.b2, I1.b3 (`58649a55`) and 0.87.0 (`3d183f1b`).
- **The rules of [[agent-brief-red-wave-1126]] apply whole:** `#read`, `#tests`, `#mutations` (the
  L277 mutation pass before handing off), `#where` and `#report`. Write your notes to
  `workflow/review-output/i1e-red-notes.md`.
- **Lanes:** group A. Three agents share its three slots, so hold at most 2 runs at a time.
- **Rulings that bind I1.e since its approval:**
  - L295 (4): AC-9's replay of `gmd-lint` over 90 days runs each commit's own
    `scripts/lint-gmd.sh`, never today's. Once 31.4 adds `--strict`, today's wrapper fails every
    earlier commit on its standing warnings.
  - L296 (6): I1.e's `registry-row` / `fixed-is-reachable` checks and 29.1's
    `scripts/check-bug-registry.py` are one ancestor check, and the task that lands second
    registers with the first. I1.e lands first, so write the check's contract so that 29.1 can
    call it.
  - bug-345 (fixed on master `d4680cb3`): a test that reads a spec by path follows
    `workflow/finished/plans/` for finished plans.
- **Box:** 75 minutes from dispatch. Report to the lead by `SendMessage`, in the form of the wave
  brief's `#report`.

{#body}
