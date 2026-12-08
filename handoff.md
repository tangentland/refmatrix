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

- **Agents running** (0.94.0's first wave, base `119ea8c9`, ch-builder RED, briefs `workflow/agents/red-<id>.md`,
  clones `/Volumes/littlebig/refmatrix-red-<id>`): red-350 (35.0), red-332 (33.2); red-331 done (`2f4375c0`), green-331 (33.1's GREEN, clone
  `/Volumes/littlebig/refmatrix-green-331`, base `3fdab570`, brief `workflow/agents/green-331.md`). On resume:
  `git -C <clone> log --oneline 119ea8c9..red-<id>`.
  Beside them (L592, base `7f21020c`, briefs `workflow/agents/<id>.md`, clones `/Volumes/littlebig/refmatrix-<id>`):
  arch-wh (ch-architect: row wh's, 36.9's and 36.10's specs), chg-lc (row lc: bug-488 + L580),
  chg-w1 (row 1: two guards to deny, bug-660 to bug-663). fix-cc merged 2026-12-08 (POP row cc).
- **Done (L590, L591):** the littlebig cull (153 archived and removed, archive
  `/Volumes/littlebig/refmatrix-archive-2026-12-07`); window 1 judged ([[window1-review-2026-12-07]]): two
  guards to `deny` and bug-660-663 in 0.94.0; the limits keep their defaults.
- **0.94.0:** bug-488's fix in row lc (deny only a further lane start at the limit, L590); fix-cc first,
  then the first wave (33.1, 33.2, 35.0, 35.3, 35.4, 6b's groups). Next Q is Q347; next L is L594; next
  bug is bug-667 (bug-665 allocated to green-331, A2).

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
