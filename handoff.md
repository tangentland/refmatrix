---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-06 (session 14886357, the first with the mod; a triggered save at 85% context: nothing committed by it, no deploy).
The previous handoff is archived as [[handoff-030-2809b002-0910-deployed]].

rel: supersedes -> [[handoff-030-2809b002-0910-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-34-negation]]

## Active goal {#active-goal}

**Goal (verbatim, set 2026-12-05, re-issued 2026-12-07):** `finsih the mod/plugin development`.
Re-issue `/goal finsih the mod/plugin development` to resume. {#active-goal-body}

- **Scope:** plan-24's 24.5-24.8 and their releases 0.92.0 and 0.93.0 (both deployed); 0.93.0's
  release pass is plan-24's completion pass.
- **Done when:** plan-24 `completed` after 24.0's AFTER run (bug-607, after-240 running) and M3
  (its frontmatter, `#process`, `#tasks`); POP row 6 done; the user's push of `main` and the tags
  `rmx--v0.92.0`, `rmx--v0.93.0` (L526).
- **Position:** [[plan-of-plans#queue]] row 6. **0.93.0 deployed** 2026-12-07 at `3bec9ab7` (tag
  `rmx--v0.93.0`): full suite 12 failed (2 known, 10 new drift fixed first by fix-0930s, L544;
  bug-623 found and fixed); daemon, hub and 8 stores on 0.93.0; the fleet's hooks forced to its
  config (settings backed up). Live checks: 6d `#risk-real` (1), (2), (3) and the
  tool-call-during-a-wait check passed; bug-625 withdrawn (6d D7, as designed); L3's cleanup done
  (row 6c). **Next:** after-240's report → merge `#after` → M3 → plan-24 `completed` → POP row 6
  done; bsd-0930b `#live-check`'s `cli.log` row rate after an hour idle.
- **0.94.0 is specced** (pared by L549: 29b and 34.1 to 0.95.0): approved 35.0 (+ L546 amendment),
  35.3, 35.4, 33.1, 33.2, CF2 (L545, L547), 34.2; 26.5 drafting (L548, Q312-Q317 open). Builds
  start after the user's 6b-table approval.
- **Agents running at save time:**
  - after-240 · ch-performance-tuner · branch `after-240` · clone
    `/Volumes/littlebig/refmatrix-after-240` · base `9ffbb515` · artifact `#after` in
    `workflow/measurements/hook-cost-baseline.md` + its report · brief `workflow/agents/after-240.md`.
  Done today: fix-0930s, arch-353, arch-354, arch-cf1b, arch-265, full-0930.
- **Pending user decisions:** (1) Q312-Q317, 26.5's six questions (recommend (a) each; Q312 fixes
  bug-208, the live non-atomic save-state write, now); (2) the 6b table's one approval with window
  1's exit (19 asks) and the 1m limits review; (3) the littlebig cull's keep list (L532); (4) the
  push of `main` and both tags. Next Q is Q318; next L is L550; next bug is bug-626.
- **Recorded this session:** L538-L549, Q293-Q317 ([[ledger-rulings]], [[ledger-questions]]).

## This session {#did}

- 24.8's merge-notes item 5 recorded (R2's session, AC-4's `ch-architect` spawn offered the mod's
  tools); 0.93.0's fix round run and merged (red-0930, green-0930w B1, green-0930r B2, green-0930f
  B3 + S1 + A2, fix-601 for bug-601); S3 docs and M2 by the lead.
- The bus wake pulled forward (L527), probed (batches 9, 10), specced (task-6d), approved (L529),
  folded into 0.93.0 (L530); ADR 0008 gains `hub-wait`.
- Narrow allow rules for the littlebig clones added during a classifier outage
  (`reference_classifier_outage_and_clone_allow_rules`). {#did-body}

## Loose ends {#loose-ends}

- bug-599 (nudge on a fresh session's first prompt), bug-602 (`merge-master.sh` merges a stale
  local master), bug-603 (helix's swallowed OSErrors): 0.94.0's triage.
- The OPEN.md rows 0930-B1..B3 leave only after the release pass confirms them.
- **The littlebig cull resumes after 0.93.x ships** (L532): 60 clones archived and removed
  (`/Volumes/littlebig/refmatrix-archive-2026-12-07/`; the tool is `scripts/littlebig-clones.sh`);
  `arch-242` and `295` restored (the user: active). Keep list (L565, Q331): `arch-242`, `295` and this session's live agents.
- Window 1's ask count ran 2026-12-07 (`workflow/review-output/stats/window1/asks-2026-12-07.txt`:
  19 approved asks to judge, 0 declined, 1 unjoined) for L351's promotion; the 1m limits review is
  due after 2026-12-07 23:55 (`scripts/stats-limits-review.py review`; today's snapshot taken).
- The curator queue holds ~250 undrained changes; `MEMORY.md` at 23,880 of 24,000 chars.

## Resume {#resume}

1. `rmx recall-state`; read this file and [[plan-of-plans#queue]] rows 6 and 6c.
2. Take each row's **Next** in order.
3. The user pushes (commits ahead of `origin/main`; `git log origin/main..master`), and the tag
   after `claude plugin tag mod`.

{#resume-body}
