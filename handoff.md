---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-07 (session 5228aee2, after its compaction; a full save before the user restarts
the session to load the 0.93.1 mod). The previous handoff is archived as
[[handoff-030-2809b002-0910-deployed]].

rel: supersedes -> [[handoff-030-2809b002-0910-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-34-negation]]

## Active goal {#active-goal}

**No active goal.** `finsih the mod/plugin development` was met 2026-12-07: plan-24 completed, 0.93.1
deployed, and `main` plus the tags `rmx--v0.92.0`, `rmx--v0.93.0`, `rmx--v0.93.1` pushed (the lead, on the
user's word, L590). {#active-goal-body}

- **Agents running** (2026-12-08, session 67d35b17; name · type · branch · clone · base · brief):
  - bsd-353 · ch-bsd (35.3's pass) · `bsd-353` · `/Volumes/littlebig/refmatrix-bsd-353` · `790f379a` (green-353 `fa41ef57` + brief) · `workflow/agents/bsd-353.md` (next bug id bug-696).
  - bsd-354 · ch-bsd (35.4's confirm of green-354 A4) · `bsd-354` · `/Volumes/littlebig/refmatrix-bsd-354` · green-354 `64b6af5d` · `workflow/agents/bsd-354.md`.
  - red-265 · ch-builder (RED of 26.5) · `red-265` · `/Volumes/littlebig/refmatrix-red-265` · `15af98d5` · `workflow/agents/red-265.md`.
  - red-342 · ch-builder (RED of 34.2) · `red-342` · `/Volumes/littlebig/refmatrix-red-342` · `15af98d5` · `workflow/agents/red-342.md`.
- **Idle, on call:** green-354 (35.4 built, `64b6af5d`), green-353 (35.3 built, merge `green-353~1` = `56c5cb72` under L605), red-353, red-354.
- **Next:** on bsd-354's GO merge 35.4 and correct 35.4 spec risk 3; on bsd-353's verdict merge 35.3 by L605 (one commit with the migration); then G11a (bug-469 seen 5, recurring; bug-685 folded); then 26.5's and 34.2's GREENs; CF2 after 26.5; 33.2's GREEN after CF2.
- **Today:** 0.93.2 deployed and pushed (L603, L604); L602, L605 ruled; bug-614 fixed (claude on the mini), bug-686..695 logged. Next L is L606; next bug bug-696 (bsd-353); next Q is Q351.

## This session {#did}

- 0.93.1: full-0931 (8 failed: 2 known, 6 the release's own drift: bug-654, 655, 656), the
  user's GO (Q340, L581), the deploy (daemon, hub, 7 stores, the fleet's hooks; live recall 2.25 s
  where 0.93.0 timed out at 5 s), the tag, fix-pins merged.
- rep-365's A5 ranking round merged (no single order clears 11/13 of 46; strength and BM25
  reach disjoint rows; split block 19/46 post hoc); the POP brought current (`7ca90500`).
- Rulings L578-L585: a bug's site as `<sha>:<path>:<line> (<qualname>)` with an uncapped unique
  locator (L578, L579, L582, L583), layered locators measured first (L584), lessons become
  checks at the action in 0.94.0 (L580), every memory and lesson carries a typed scope from a
  closed list with `applies-when` and write-time fingerprints (L581, L582, L585).
- bug-657 (a 35-minute embed-worker stall in one test), bug-658 (a teammate's mod tool call
  found no handler right after the deploy; reproduce or withdraw); bug-488 seen 4. {#did-body}

## Loose ends {#loose-ends}

- **0.94.0 can start now** (0.93.1 is deployed): fix-cc merges first (POP row cc); then the
  builds of 35.0, 35.3, 35.4, 33.1, 33.2, CF2, 26.5, 34.2, L580's checks (row lc) and
  `scripts/bug-site.py` (row wh), and the lead applies 6b's table to the fix groups.
- This session still runs the 0.93.0 mod (`rmx mod status`); the restart loads 0.93.1 and its
  10 s prompt-recall budget.
- The nightly suite's next run (02:00) is the first comparable baseline (POP row nt).
- `MEMORY.md` near its 24,000-char cap; the curator queue holds ~250 undrained changes.

## Resume {#resume}

1. `rmx recall-state`; read this file and [[plan-of-plans#queue]] rows 6, 36, wh and lc.
2. Take each row's **Next** in order.
3. The user pushes (commits ahead of `origin/main`; `git log origin/main..master`), and the tag
   after `claude plugin tag mod`.

{#resume-body}
