---
gmd: "0.1"
id: agent-brief-bsd-h1c3
title: "Brief: bsd-h1c3 (ch-bsd), the one pass on H1.c3 before its merge, after clean testing (L385)"
tags: [agent-brief, ch-bsd, h1c3, plan-32]
metadata:
  node_type: brief
  created: 2026-11-30
---

# bsd-h1c3: the pass on H1.c3 {#root}

rel: depends-on -> [[task-H1.c-composition-and-detection]]
rel: depends-on -> [[bsd-h1c3-early-da17caa4]]

You are bsd-h1c3, ch-bsd. H1.c3 (practice packs: the tdd practice composed into a checkout,
local packs, D14 wired into `cli/admin_cmds.py` after 29.5) is built and its testing is clean.
This is its one pass before the merge (hook runtime code). {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-bsd-h1c3`, branch `task-H1.c3-practice` at `850cbd81`;
  master merged into it at `5e248e9e` (master `4d9550a7`). Lane group A, at most 2 runs, never
  slot 7. Probe scripts on a branch of your own in this clone; never merged.
- Return the report as text; the lead persists it. Do not write `workflow/bullshit/` files.

{#where-body}

## Read first {#read}

- The spec `workflow/plans/plan-32-tasks/task-H1.c-composition-and-detection.md` (the c3 parts,
  `#early-look-c3`, AC-23..AC-41).
- The summary `workflow/implementation_summaries/task-H1.c3-practice.md` (every AC with its E
  line, `#wiring-after-295`, `#verify`, `#open`).
- The early look `workflow/bullshit/` report `bsd-h1c3-early-da17caa4` (1 BULLSHIT, 11 SKETCHY):
  its findings became ACs; check they hold, do not re-rate them.
- Your skill `bsd-pass` 3.0.0 (the ladder, L380-L383).

{#read-body}

## How (L385, L380) {#how}

- Testing is clean: the verify logs are `h1c3-verify-0395e106-A`, `-B`, `h1c3-verify-5e248e9e-iu`
  in the H1.c3 clone's `workflow/review-output/`. Read them; do not re-run the suite. Re-run a
  test only where you judge it wrong, insufficient, broken, or a regression.
- Code is rated by consequence; a repeated instruction breach is BULLSHIT; a re-find of an item
  already on record (an OPEN.md row, a bug row, the early look's finding) is counted once and
  never escalates.
- Known and on record, not findings: bug-297 (lane memory dir), bug-436 (mini python3.10),
  bug-438 (local pack skills not copied into `.claude/skills/`), bug-440 (merge-gate clone),
  the AC-22 text made stale by fix-0900 (the lead fixes the spec).
- If you find BULLSHIT, the fix round's confirm checks only those rows (each iteration narrows).

{#how-body}

## Hard rules {#rules}

Read-only against every live store (lookups via
`/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
filesystem search from `/`; tests only on a lane at a committed sha; throwaway stores under a
short `mkdtemp()` root.

## Orient first {#orient}

A memory recall on "H1.c3 practice packs composition", a context lookup on `compose.py` and
`cli/admin_cmds.py`, a bug-registry search on the composition area; name what you found.

## Time box {#time}

90 minutes. Report GO / NO-GO for the merge, each finding with its level, consequence, probe and
file:line, and the bug rows you propose for SKETCHY/MEH.

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~13:30 PST by the lead (ch-bsd, effort by its definition).

## Amendments {#amendments}

None yet.
