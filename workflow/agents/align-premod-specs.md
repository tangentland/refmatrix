---
gmd: "0.1"
id: agent-brief-align-premod-specs
title: "Alignment brief: are the approved specs for POP rows 4 and 5 still true of master?"
tags: [agent-brief, ch-alignment, spec-freshness, plan-29, plan-31, t0]
metadata:
  node_type: brief
  created: 2026-11-26
---

# Alignment check: the specs behind POP rows 4 and 5 {#root}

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

{#scope-body}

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
