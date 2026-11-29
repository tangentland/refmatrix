---
gmd: "0.1"
id: agent-brief-spec-295
title: "Brief: spec-295 (ch-architect, Fable), rewrite task 29.5 to ADR 0006 as a lean spec that names the bug classes the split removes"
tags: [agent-brief, spec, plan-29, task-29.5, adr-0006]
metadata:
  node_type: brief
  created: 2026-11-29
---

# spec-295: rewrite 29.5 to ADR 0006 {#root}

rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering]]
rel: depends-on -> [[task-29.5-split-giant-modules]]

You are spec-295, ch-architect on Fable. ADR 0006 (module layout and layering) is Accepted
(Q124 = a, L348). The 29.5 spec predates it: it is 1,579 lines with nine revision notes, and its
census numbers are stale. The user, 2026-11-29: "stop bug fixing for now and get to the large
module split work", then "the split work should reduce the bugs ongoing". Rewrite the spec so
it builds ADR 0006 and states, with evidence, which bug classes the split removes by
construction and which it does not. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-spec-295`, branch `spec-29.5-rewrite`, base master
  `5ffd7826`. Docs only: the spec file, plus `plan-29-code-quality.md` `#t5` if it must change.
  No `src/`, no tests, no lane slot.
- Commit on your branch; the lead merges and approves.

{#where-body}

## Read first {#read}

- `docs/adr/0006-module-layout-and-layering.md` whole (Accepted; its `#open-questions` answers).
- The current spec `workflow/plans/plan-29-code-quality-tasks/task-29.5-split-giant-modules.md`:
  keep what still holds (`#r2`, `#r2b`, `#r5`, `#fact-identity`, R9's store event: plan-29 D23 =
  a, export, count, record the loss), drop what ADR 0006 settles.
- ADR 0006's census report of stale points (POP row 7 in `workflow/plan-of-plans.md`): R1's "one
  lock" (Store has no lock; the only lock is `daemon._store_lock`); the full `cli → verbs →
  engine` layering does not hold (8 engine → verbs sites, L2's ratchet); `#r6` is now 94/66/31;
  `#r7` `ingest.py` is 10% over the ceiling, `telemetry.py` 59 lines under and growing.
- `workflow/plans/plan-29-code-quality.md` (`#t5`, the order), 29.3 (`slice h`, and the new slice
  Q124 (1) adds beside it), 29.6 (citation re-point), 29.4 `#r6` (test regroup after the split).
- `workflow/bug_registry.md`: the `Files`, `Family`, `Status` and `Seen` columns.
- `CLAUDE.md` `#test-discipline` and `#no-silent-failures`; L165 (specs one page, just in time).

{#read-body}

## What the rewrite must do {#build}

1. **Lean.** Aim at two pages of prose plus tables. Fold the nine revision notes into one
   "history" line naming the rulings (L105-L113, L296, L348). Requirements are numbered,
   each with an acceptance line and a mutation where code is involved.
2. **ADR 0006 is the design.** The spec says how 29.5 builds it: the `cli` package and `Store`
   by concern under one namespace each, read late by attribute; imports point down; the 3,000-line
   ceiling and its listed exceptions with the strict freeze (Q124 (2)); L2's shrink-only ratchet
   over today's 8 engine → verbs sites; census entries keyed by module + names (Q124 (4)).
3. **The bugs the split removes (the user's ask).** An R0 measurement, run as part of the
   build, written now as the method and its bands:
   - From the registry, count rows by module in `Files` (today: `cli.py` 83, `store.py` 46,
     `daemon.py` 45, `verbs.py` 20 of 366), and by `Family`, open and recurring (`Seen` ≥ 2)
     separately.
   - Classify each open or recurring row that names one of the four modules: **structural**
     (its cause is the module's shape: module-level state read across copies, e.g. bug-383; a
     private name used across modules; an import cycle or engine → cli / verbs read; two copies
     of one helper; a line citation that rots) or **logic** (a wrong branch the move keeps).
   - For every structural class, a check that fails if the class comes back after the split (a
     ratchet, an import-direction test, a no-private-cross-module test, a single-definition
     census), each with a planted must-fail case. These checks are the split's contribution to
     "fewer bugs ongoing"; say which ones exist today and which the split adds.
   - Logic rows are not fixed by 29.5 (no behaviour change, plan-29 `#t5`); list them as owned
     elsewhere, so nobody expects the move to close them.
   - Also state the velocity effect the split is for: tasks that today collide on the four files
     (L337 (3), one task per shared file set) and could run in parallel after it.
4. **No behaviour change**, every move made by a tool, one group per commit behind the gates
   (keep R3/R4's intent, shortened); the suite at row 4's clean-run sha is the baseline, compared
   by E line.
5. **The window:** 29.5 runs alone (no branch open on the four modules), its merge is a store
   event, its release has its own user go. Name what waits for it: 31.6, bug-185, I1.g's GREEN
   and the rest of the instruction chain are paused until it is released (the user, 2026-11-29).
6. **Open questions** at the end, numbered, each with your recommendation first; the lead
   allocates their Q ids.

{#build-body}

## Rules and report {#rules}

- Read-only against every live store; lookups through
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs or the read-only MCP
  tools. Never export `REFMATRIX_ROOT`; never search from `/`. Counting the registry from the
  file in your clone is fine; a census of `src/` reads your clone's files.
- GMD: frontmatter, an anchor on every heading, `rel:` edges for citations. Run
  `RMX_DEV_PYTHON=/Users/tholley/claude_tools/refmatrix/.venv-eval/bin/python ./scripts/lint-gmd.sh`
  in the clone: 0 errors, 0 warnings.
- Status `drafting`; the lead approves.
- Report as text by SendMessage to `team-lead`: branch head, length, what the spec decides, the
  bug-class table's headline numbers, the open questions. Box: 90 minutes.

{#rules-body}
