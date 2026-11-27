---
gmd: "0.1"
id: agent-brief-green-i1e
title: "GREEN brief: task-I1.e first checks (T4); the lead's rulings on RED's traps (L304)"
tags: [agent-brief, green, i1e, plan-32, checks]
metadata:
  node_type: brief
  created: 2026-11-27
---

# GREEN: I1.e first checks {#root}

rel: implements -> [[task-I1.e-first-checks]]
rel: depends-on -> [[agent-brief-green-i1d]]

You are green-i1e, the GREEN implementer for [[task-I1.e-first-checks]]
(`workflow/plans/plan-32-tasks/task-I1.e-first-checks.md`). red-i1e's tests and notes are on
branch `task-I1.e-first-checks` in `/Volumes/littlebig/refmatrix-red-i1e`, head `3e3a5cb4`; the
notes are `workflow/review-output/i1e-red-notes.md` (`#e-lines`, `#mutations`, `#traps`). Make
RED's failing tests pass. Write no tests and edit none of RED's; a test that looks wrong is
reported with its reason. {#role}

- **Clone:** `/Volumes/littlebig/refmatrix-green-i1e`, cut from master at this brief's commit.
  Merge RED's branch first, re-run RED's files on your base, and compare the E lines with RED's
  notes before you build.
- **Rulings:** L304 (binding). Traps 1-4, 6-9 and 11-13 are as RED pinned them.
  - (5) Packaged checks compile into every project. Say how a project opts out of
    `practice/tdd`'s checks, if it can.
  - (10) The hook calls `rmx` through the generated hooks' PATH. A missing `rmx` is
    `could not run`: a loud failure, never a pass.
- **Order:** I1.c and I1.d merge before you (group A). You rebase onto them when the lead says.
  Build on today's master.
- **Rules, tests and done:** as [[agent-brief-green-i1d]] `#where` and `#done`. That means:
  - group A lanes, at most 2 runs;
  - mutants on each `src/` change, committed first, with `__pycache__` cleared;
  - the verify set on the final sha;
  - a summary at `workflow/implementation_summaries/task-I1.e-first-checks.md`;
  - a text report by `SendMessage`.
- **Box:** 120 minutes from dispatch.

{#body}
