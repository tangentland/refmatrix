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

**Goal (verbatim, set 2026-12-05, re-issued 2026-12-07):** `finsih the mod/plugin development`.
Re-issue `/goal finsih the mod/plugin development` to resume. {#active-goal-body}

- **Scope:** plan-24's 24.5-24.8 and their releases 0.92.0 and 0.93.0, with the patch 0.93.1.
- **Done when:** plan-24 `completed`; POP row 6 done; the user's push of `main` and the tags
  `rmx--v0.92.0`, `rmx--v0.93.0`, `rmx--v0.93.1` (L526, L565).
- **Position:** all done but the push. plan-24 completed; **0.93.1 deployed** 2026-12-07 at
  `6eed8fd6` (tag `rmx--v0.93.1` created, unpushed), its suite's six new failures fixed (bug-654,
  bug-656 by fix-pins `4a0c4eb6`, merged; bug-655 at the deploy): [[plan-of-plans#queue]] row 6.
  When the user has pushed, the goal is met: clear this block.
- **Agents running at save time** (each stops when the session exits):
  - meas-loc · ch-architect · branch `meas-loc` · clone `/Volumes/littlebig/refmatrix-meas-loc` ·
    base `66ddc916` · artifact `workflow/measurements/locator-forms-2026-12-07.md` and its
    scripts, reported by SendMessage · brief `workflow/agents/meas-loc.md` (L584's measurement).
    On resume: `git -C <clone> log --oneline 66ddc916..meas-loc`; if it has commits and no
    report, re-dispatch from the brief with "resume from meas-loc@<tip>: inspect the clone first".
  - Queued: arch-0009a (brief `workflow/agents/arch-0009a.md`, ADR 0009's scope amendment,
    L581, L582, L584, L585), dispatched when meas-loc reports.
- **Pending user decisions:** (1) bug-488's fix (block only new lane starts at the limit, not
  every tool) into POP row lc with L580's checks; (2) the push of `main` (681 commits ahead of
  `origin/main`) and the three tags; (3) the littlebig cull, which resumes now 0.93.x shipped
  (L532; keep list `arch-242`, `295` and live agents, L565); (4) window 1's promotion to deny
  and the 1m limits review, when ready (L576). Next Q is Q342; next L is L586; next bug is
  bug-659.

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
