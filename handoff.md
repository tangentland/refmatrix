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

**Goal (verbatim, set 2026-12-05, re-issued 2026-12-06):** `finsih the mod/plugin development`.
Re-issue `/goal finsih the mod/plugin development` to resume. {#active-goal-body}

- **Scope:** plan-24's 24.5-24.8 and their releases 0.92.0 (deployed) and 0.93.0; 0.93.0 now
  also carries the bus wake, row 6d (L530). Its one release pass is plan-24's completion pass.
- **Done when:** 0.93.0 through the release procedure and deployed (the go / no-go is the
  user's), plan-24 `completed` after that pass (M3: its frontmatter and `#process`), POP row 6
  done, and the lead's push of `main` and the tags (L526).
- **Position:** [[plan-of-plans#queue]] rows 6 and 6d. 0.93.0's fix round is merged
  (green-0930w/r/f, fix-601; bug-597/598/600/601/332 fixed on master; S3, M2 done; 24.8's item 5
  recorded). Row 6d: spec approved (L529), R1 and R2 passed (batches 9, 10), red-6d running,
  green-6d's brief written (`workflow/agents/green-6d.md`). **Next:** red-6d's report → rule its
  issues → clone green-6d from red-6d's head with master merged (`scripts/merge-master.sh <clone>
  origin/master`: bug-602) → dispatch → review and merge → ONE release pass over `c4e2b034..HEAD`
  (the confirm on 0930-B1..B3, 6d's first build, plan-24's completion question; L530 fallback:
  revert 6d if NO-GO on 6d alone) → go / no-go → cut, full suite on rmxtest7, deploy, live checks
  (6d `#risk-real`, the L3 cleanup) → push (L526).
- **Agents running at save time:** red-6d · ch-builder (RED) · branch `red-6d` · clone
  `/Volumes/littlebig/refmatrix-red-6d` · base `4388e761` · artifact
  `workflow/implementation_summaries/6d-red-notes.md` + test commits · no DB prefix · brief
  `workflow/agents/red-6d.md`. Also: tri-6b · ch-builder (Sonnet, medium) · branch `tri-6b` · clone
  `/Volumes/littlebig/refmatrix-tri-6b` · base `25c4bc76` · artifact `workflow/plans/6b-triage.md`
  · brief `workflow/agents/tri-6b.md`; arch-295b · ch-architect · branch `arch-295b` · clone
  `/Volumes/littlebig/refmatrix-arch-295b` · base `25c4bc76` · artifact the revised task-29.5 spec ·
  brief `workflow/agents/arch-295b.md`. Done and idle: green-0930w/r/f, fix-601, arch-6d, red-0930.
- **Pending user decisions:** none open (Q256-Q262 answered: L531, 0.94.0's planning started
  read-only). Next Q is Q263.
- **Recorded this session:** L526-L530, Q250-Q255 ([[ledger-rulings]], [[ledger-questions]]).
- **The user's to-dos:** `claude auth login` before 2026-12-08 (the sign-in ends 12-08..12-11).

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
- The curator queue holds ~250 undrained changes; `MEMORY.md` at 23,880 of 24,000 chars.
- Due 2026-12-07: `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`.

## Resume {#resume}

1. `rmx recall-state`; read this file and [[plan-of-plans#queue]] rows 6 and 6c.
2. Take each row's **Next** in order.
3. The user pushes (commits ahead of `origin/main`; `git log origin/main..master`), and the tag
   after `claude plugin tag mod`.

{#resume-body}
