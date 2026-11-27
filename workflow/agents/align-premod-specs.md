---
gmd: "0.1"
id: agent-brief-align-premod-specs
title: "Alignment brief: are the approved specs for POP rows 4-16 still true of master?"
tags: [agent-brief, ch-alignment, spec-freshness, plan-29, plan-31, t0]
metadata:
  node_type: brief
  created: 2026-11-26
---

# Alignment check: the specs behind POP rows 4-16 {#root}

rel: depends-on -> [[plan-of-plans#queue]]

The user, 2026-11-26, before rows 4 and 5 are dispatched: "those specs have sat for a while, we
should validate they are still aligned". The specs were approved between 2026-11-14 and
2026-11-19. Since then master has taken:
- plan-32 (ADR 0007, the instruction architecture): I1.a, I1.b1-b3 merged;
- I1.c, H1.c1 and U1 on branches;
- H1.b merged;
- the lean process (L165);
- the lane changes: isolated slots L275, groups L285, the full suite on `rmxtest7` through a
  direct subagent L286, the per-clone cap;
- rulings L150 to L288 (`workflow/ledgers/rulings.md`).

This is a read-only check. Change nothing and commit nothing, and return the report as text. {#why}

## Scope, by agent {#scope}

- **align-row4:** POP row 4, `29.4 stage 5: T0.7 + 29.4d`. That covers
  `workflow/plans/task-t0-suite-trust-sweep.md` `#t0-7` (R7.1-R7.6 and its ACs), and
  `workflow/plans/plan-29-code-quality-tasks/task-29.4-suite-health.md` stage 5, `#r8`, `#r9`,
  `#ac-7` and `#r10`.
- **align-row5:** POP row 5, the plan-31 items that do not wait for plan-29. Those are
  `workflow/plans/plan-31-pre-mod-loose-ends-tasks/`: task-31.3 (next), task-31.4, task-31.1 and
  task-31.6. Read 31.5's merged state (step 0) only for what they depend on.

The user's follow-up, the same day ("follow that up with 6-16"), adds four more scopes:
- **align-r6-8:** rows 6-8 (29.1 registry triage; 29.5 split giant modules, with ADR 0006;
  29.3 converge shapes; 29.2 mypy gate). The specs are in
  `workflow/plans/plan-29-code-quality-tasks/`, and `plan-29-code-quality.md` holds D1-D23.
  29.5 runs exclusive. Say what plan-32's merges since approval (`instructions.py`,
  `shell_calls.py`, `cli.py` registrations) change in its module split.
- **align-r9-10:** row 9 (`task-31.2-learned-evidence-agreement.md`) and row 10 (plan-30
  30.0-30.6 with G22 and G30: `workflow/plans/plan-30-*` and its tasks dir).
- **align-r11-13:** rows 11-13:
  - row 11, T2 memory organisation (26.5 with bug-208, 213 and 220; 26.7; the 26.6 R3 residual;
    26.8);
  - row 12, the hook-side items (25.3's STM half, 25.2, and the rest the row names);
  - row 13, T4 bounded writes (bug-185 → 23.2 → 23.1b → 23.1a → 23.1c, and 23.5 with R9).

  Their specs are under `workflow/plans/plan-26-*`, `plan-25-*` and `plan-23-*`, plus the
  bug-185 task spec. Check against the I1.b2/b3 hook changes and U1's capture changes.
- **align-r14-16:** row 14 (31.5 steps 1-3 and 21.4 R4, now in I1.h), row 15 (21.5 phase M, the
  R12 re-measure) and row 16 (the plan-24 freshness revision). Row 16 is a revision still to be
  written, so check its inputs: what in plan-24 (`workflow/plans/plan-24-*`) the changes since
  2026-11-10 have made stale. That covers the hooks plan-32 now generates, the dispatcher, the
  instruction units and U1's observations. List what the revision must cover.

Each of the six agents reports only on its own rows. {#scope-body}

## Check, for each requirement and AC {#check}

1. **Cited sites.** Every file, line, symbol, test name and sha the spec cites: re-read it at
   `master` today. For each, say whether it still holds, moved (give the new site), or is gone,
   and what replaced it.
2. **Superseded or contradicted by a later ruling or ADR.** Search the rulings ledger, ADR 0007,
   `workflow/ORCHESTRATION.md` and `CLAUDE.md` for anything after the spec's approval that
   changes what it says or how it is run. Lanes, full suites, mutation rules, verify sets and
   reports all count. Name the L-row or the anchor.
3. **Overlap with plan-32.** Does any requirement duplicate, conflict with, or now belong to an
   I1 or H1 task? Examples: a check that I1.e builds as a T4 unit, a rule that I1.f or I1.h
   moves, a warning that the dispatcher already replaces. Say which task owns it now.
4. **Already done.** Has anything the spec asks for been built since, by another task or a bug
   fix? Give the sha, checked with `git merge-base --is-ancestor`.
5. **Still needed.** Is each requirement still worth building at the freeze line, given what
   changed? Say so only where the evidence shows it. A requirement that is merely old is not
   stale.

{#check-body}

## Method and rules {#rules}

- Use `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs, the read-only MCP
  tools, `git -C /Users/tholley/claude_tools/refmatrix log/show/grep`, and Read.
- Every live store is read-only to you. Never run tests, never `find /`, never export
  `REFMATRIX_ROOT`.
- Quote each finding with the spec's own anchor (`task-31.3-…#r2`) and the evidence path:line or
  sha.

{#rules-body}

## Report {#report}

Return the report by `SendMessage` to the lead before going idle. It holds:
- a verdict per spec: **aligned**, **amend** or **re-spec**;
- a table with one row per requirement or AC: the anchor, its status (holds, moved, gone,
  superseded, overlaps, done, not needed), the evidence, and the amendment you propose;
- the questions only the user can decide, each with your recommendation first.

Keep the amendments minimal. The lead writes them into the specs. {#report-body}
