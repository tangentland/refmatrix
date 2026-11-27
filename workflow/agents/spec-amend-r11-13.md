---
gmd: "0.1"
id: agent-brief-spec-amend-r11-13
title: "Brief: merge the held T2 freshness revision, then write the rows 11-13 alignment amendments (L301, Q111-Q120)"
tags: [agent-brief, spec-amendment, alignment, plan-23, plan-25, plan-26, bug-185]
metadata:
  node_type: brief
  created: 2026-11-27
---

# Spec amendments, rows 11-13 {#root}

rel: implements -> [[spec-alignment-2026-11-26#rows-11-13]]
rel: depends-on -> [[agent-brief-spec-amend-1126]]

Same job as [[agent-brief-spec-amend-1126]], for rows 11-13. Its `#rules` apply whole: minimal
amendments, every one naming its L-row or Q-row, an "Amended 2026-11-27 (spec alignment)"
paragraph per spec, stable anchors, GMD lint at zero errors, docs only, no tests run. {#why}

## Step 1: merge the held revision first (L301) {#held}

Merge branch `spec-t2-fresh` (`3a4d4309`, the T2 freshness revision: 26.5-26.9, ADR-0005 and
plan-27, +3,004 lines) into your branch, and resolve any conflicts in favour of the revision's
text. ADR-0005 goes to Accepted with it (P8). The revision is itself behind on Q40 (L162), L286,
ADR 0007 and M9 R3. Your amendments in step 2 bring it current. {#held-body}

## Step 2: the amendments {#scope}

Work list: the anchor tables in
`workflow/measurements/spec-alignment-2026-11-26-reports.md#rows-11-13`, ruled by L301 (every
lead item adopted), L298 (3), and the user's answers Q111-Q120
(`workflow/ledgers/questions.md`):
- **Row 11:**
  - 26.5, split as Q113 rules: the verb with bug-208 and bug-213 first; the bug-220 reroute
    second, in Q40's window. Write the split as two parts of the one spec, R and AC lists
    divided, not as two new files. bug-202 follows Q114.
  - 26.7, with ADR 0007 `#memory-index`'s four delta rows and Q112. Also add a one-line
    amendment to `docs/adr/0007-instruction-architecture.md` `#memory-index`: the cap drops at
    I1.h, not with 26.7's render.
  - 26.8, with the Q40 reingest AC and Q115.
  - The 26.6 R3 residual is aligned; re-cite only.
- **Row 12:**
  - 25.3, both halves, with L301's row-12 items.
  - 25.2, its R0 per Q111. The first set is U1's `caused` / `informed` classes plus explicit
    `used` rows, pre-registered, plus the recovered pilot labels
    (`eval/spikes/task-21.5-r12-pilot/labels.tsv`;
    [[measurement-task-21.5-r12-pilot-2026-11-13#recovered]]). Keep the user's note that a new set
    may still be labelled depending on the result.
- **Row 13:**
  - bug-185 and 23.1c are "rewrite at entry" (L244). Add a header note to each, pointing at the
    reports table as the rewrite's checklist, with L301 and Q116-Q120. Also add bug-185's queue
    move (Q117: right after 31.6, before row 11's window).
  - 23.2, 23.1b / 23.1a and 23.5 are amended in place (L301, Q118-Q120).
  - The POP's row 13 gate column gains 23.1a's three catalog tables and bug-185's index build,
    and names an owning requirement for bug-194 and bug-207 (L301).
  - Re-point mock-registry row 265 and the docstring at `tests/held_writer.py:20-22` to T0.9 (c)'s
    `hold_writer()` (L301). That docstring is the only `tests/` edit.
  - Move bug-185 in the POP's queue (Q117), from row 13 to just after 31.6.

{#scope-body}

## Where and report {#where}

- Clone `/Volumes/littlebig/refmatrix-spec-amend2`, from the dev tree's `master` at this brief's
  commit; branch `spec-amend-r11-13`; commit per row group. Every live store is read-only to you.
- Box: 120 minutes. Report by `SendMessage`:
  - the head sha;
  - per spec, the anchors amended and their authority;
  - every report row not applied, and why;
  - the merge's conflicts and how you resolved them;
  - the lint result.

{#where-body}
