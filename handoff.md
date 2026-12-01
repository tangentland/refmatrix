---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-01, saved ~10:20 PST (session 99ebb612; a **triggered** save at 85% of the context:
this save committed nothing and deployed nothing; this file and the archive are uncommitted). The
previous handoff is archived as [[handoff-029-32c160d3-mod-start]].

rel: supersedes -> [[handoff-029-32c160d3-mod-start]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-of-plans#bug-groups]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**No active goal.** The mod-start goal was met and cleared by the user (L424); if it still shows
as set, a bare `/goal` clears it. {#active-goal-body}

**Position (2026-12-01, session cf34d853).**
- **Merged to master this session:** fix-hooknoise (bug-473..476, `a73abd04`); bug-481/482
  (`83b238fd`); 24.2a (`17e754ef`); the scan-prompt switch (`94a80b97`, L423 (1)); 24.2
  (`2863a2f9`, bug-478 fixed). Ruled L425 (24.6 AC-11/AC-12). Logged bug-480, 483, 484, 485, 486;
  bug-397 seen 2; bug-479 widened (handoff.py).
- **Release 0.90.4 in progress (the user: only fix-hooknoise + the switch, from 0.90.3):** branch
  `rel-0904` in `/Volumes/littlebig/refmatrix-rel-0904`, tip `4eccd37d` (fix-hooknoise and
  bug-481/482 cherry-picked; the switch's gate PORTED into `cli/scan_cmds.py`, since 24.2a's verb
  is not in 0.90.3). Targeted mini lane `rel-0904-targeted` was running at save time (log lands
  in that clone's `workflow/review-output/`). Next: if green, dispatch **bsd-0904** (brief
  `workflow/agents/bsd-0904.md`, clone `/Volumes/littlebig/refmatrix-bsd-0904`; the bsd-pass gate
  held the first dispatch until tests are clean) → the user's go / no-go → bump 0.90.4 on
  `rel-0904` → full suite on rmxtest7 → merge `rel-0904` into master → deploy tree
  `fetch origin rel-0904` + `merge --ff-only <sha>` (never `pull origin master`: master holds
  24.x). See [[project_release_0904_from_older_base]].
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`.
  Both run clean (2026-12-01). `stats-limits-review.py snapshot` taken 12-01 (868 rows): run it
  again by 12-06, and on 12-07 before `review`. Day 1: every limit `keep`. Window 1 at day 3:
  9 approved asks to judge, 0 declined. {#position}

**Pending user decisions:** the 0.90.4 go / no-go after bsd-0904's report. {#pending}

**Agents at save time:** none running (green-242, change-scan-switch, green-242a, fix-hooknoise
done and merged). bsd-0904 is briefed, not dispatched. {#agents}

## This session {#did}

- Recall-state; the four items (fix-hooknoise merge, green-242a merge, bug-480, the 12-07 stats
  smoke-run) and the scan-prompt switch; 24.2 GREEN dispatched and merged; the lead's test edits
  under L421 (7) (five for 24.2a, three for 24.2) and the launchd start-path test required of
  green-242; 0.90.4 cut started from 0.90.3 at the user's call. {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file; [[plan-of-plans#queue]] row R4.
2. Read `rel-0904-targeted.log` in `/Volumes/littlebig/refmatrix-rel-0904/workflow/review-output/`
   (verdict line). Green: dispatch bsd-0904 from its brief. Red: fix on `rel-0904` first.
3. bsd-0904's report: persist it to `workflow/bullshit/`, rows to OPEN.md; put one go / no-go
   list to the user (findings + bug rows since 0.90.3 that ship).
4. On go: bump, full suite (rmxtest7), merge back to master, deploy as in #position; live check.
5. Then: bug-479 (small fix), bug-480, bug-484 (small changes); 24.3's RED (row 6).

{#resume-body}
