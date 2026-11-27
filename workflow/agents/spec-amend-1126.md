---
gmd: "0.1"
id: agent-brief-spec-amend-1126
title: "Brief: write the 2026-11-26 alignment amendments into the specs for POP rows 4, 5, 6-8, 9-10 and 14-16"
tags: [agent-brief, spec-amendment, alignment, plan-29, plan-30, plan-31, t0]
metadata:
  node_type: brief
  created: 2026-11-26
---

# Spec amendments from the 2026-11-26 alignment {#root}

rel: implements -> [[spec-alignment-2026-11-26]]
rel: depends-on -> [[spec-alignment-2026-11-26-reports]]

Six read-only alignment agents checked the approved specs for POP rows 4-16 against `master`. The
lead ruled on their reports (L295, L296, L297, and the rulings recorded in the alignment record)
and the user answered Q98-Q110. Your job is to write those amendments into the spec files, so that
each spec is again true of `master` and of the rulings when its row is dispatched. {#why}

## Inputs, read in this order {#inputs}

1. `workflow/measurements/spec-alignment-2026-11-26.md`: verdicts, the lead's rulings and the
   answers, per row.
2. `workflow/measurements/spec-alignment-2026-11-26-reports.md`: the agents' anchor tables, with
   the "minimal amendment" column for each anchor. These are your work list.
3. `workflow/ledgers/rulings.md`, rows L244, L286 and L292-L297, and `workflow/ledgers/questions.md`,
   rows Q98-Q110 with their answers. The answers override any recommendation they differ from.
   Q101 is the one answered against the recommendation.
4. Each spec file the row names (paths are in the reports).

{#inputs-body}

## Scope {#scope}

- **Row 4:** `workflow/plans/task-t0-suite-trust-sweep.md` `#t0-7`, and
  `workflow/plans/plan-29-code-quality-tasks/task-29.4-suite-health.md` stage 5 (`#r8`, `#r9`,
  `#ac-7`, `#r10`). The record's `#row-4-rulings` and Q98, Q99.
- **Row 5:** task-31.3, 31.4, 31.1 and 31.6 under `workflow/plans/plan-31-pre-mod-loose-ends-tasks/`.
  The record's `#row-5-rulings` (L295) and Q103-Q105. Also make 31.1's R6 a first, separate merge,
  as L295 (2) rules.
- **Rows 6-8:** task-29.1, 29.3 and 29.2. L296 and Q106, Q107.
  - **29.5 is "rewrite at entry" (L244).** Do not rewrite it. Add one header note at its top. The
    note points at `[[spec-alignment-2026-11-26-reports#rows-6-8]]` as the rewrite's checklist and
    names L296 (8), Q106 and Q107.
  - Correct POP row 7's parenthetical as L296 (5) rules.
- **Rows 9-10:** `task-31.2-learned-evidence-agreement.md`, and plan-30 with its tasks. The
  record's `#rows-9-10-rulings` and Q100-Q102.
- **Rows 14-16:**
  - 31.5 (S0b-S3), from L297 (2), (3) and Q108, Q109;
  - the 21.4 header note and the 21.2 / 21.4 frontmatter, from L297 (4);
  - 21.5 phase M, from L297 (5).
  - Plan-24 is NOT amended: row 16 is its own revision task. Add one note to the plan-24 plan file
    pointing at `[[spec-alignment-2026-11-26-reports#rows-14-16]]` as the revision's required
    input (L297 (6)).

Rows 11-13 are not in scope; a later brief covers them. {#scope-body}

## Rules {#rules}

- **Minimal amendments.** Change what the table says is moved, gone, superseded, overlapping or
  done. Leave text that holds. Re-cite moved sites by symbol rather than line where the report
  says so.
- **Every amendment carries its authority.** Each one names the L-row or Q-row that decides it,
  and each amended spec gains `rel: amends`-style evidence. Add one short "Amended 2026-11-26
  (spec alignment)" paragraph per spec, with an anchor and a
  `rel: derives-from -> [[spec-alignment-2026-11-26#<row anchor>]]` edge, listing what changed.
  Never rewrite history sections.
- **Anchors are stable.** Never rename or remove an existing `{#anchor}`; other docs and the
  census resolve them. A test file that a spec names and that the guard now forbids
  (`^test_bug\d`, `remedy`) is renamed in the spec only, for the behaviour.
- **Lint.** `./scripts/lint-gmd.sh` must show zero errors before each commit.
- **Where:**
  - clone `/Volumes/littlebig/refmatrix-spec-amend`, from the dev tree's `master` at the
    brief's commit; branch `spec-amend-1126`;
  - commit per row group, by pathspec; never push;
  - every live store is read-only to you; use `scripts/rmx-master` read verbs and Read;
  - never `find /`, and never export `REFMATRIX_ROOT`;
  - you run no tests; this is docs only.
- **Box:** 90 minutes from dispatch. Report by `SendMessage` to the lead at the end, or earlier if
  blocked.

{#rules-body}

## Report {#report}

Return as text:
- the branch head sha and one commit per row group;
- per spec, the anchors amended and the authority for each;
- every report row you did NOT apply, and why. Examples: it conflicts with a later answer, its
  target is gone, or it needs a decision only the lead or the user can make;
- the lint result.

{#report-body}
