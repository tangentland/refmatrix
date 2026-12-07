---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-05 (session a49d909e; a full save, committed; no deploy: no `src/` change landed).
The previous handoff is archived as [[handoff-030-2809b002-0910-deployed]].

rel: supersedes -> [[handoff-030-2809b002-0910-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-34-negation]]

## Active goal {#active-goal}

**Goal (verbatim, set 2026-12-05):** `finsih the mod/plugin development`. Re-issue
`/goal finsih the mod/plugin development` to resume. {#active-goal-body}

- **Scope:** plan-24's remaining tasks (L476), 24.5-24.8, and the releases carrying them, 0.92.0 and
  0.93.0 (its release pass is plan-24's completion pass, L510).
- **Done when:** 24.5-24.8 merged `--no-ff` with their task tests passing; 0.92.0 and 0.93.0
  through the release procedure and deployed (the go / no-go is the user's); plan-24
  `completed` after its completion pass; POP row 6 done.
- **Position:** [[plan-of-plans#queue]] row 6 (plan-24: 0.92.0 deployed, 0.93.0 next) and row 6c
  (bug-586 merged `c4e2b034`; 0.93.0's scope is all merged); what 0.93.0 holds and its deploy steps:
  [[release-plan#queue-releases]].
- **Agents running at save time:** bsd-0930 (ch-bsd: 0.93.0's release pass and plan-24's completion
  pass, clone `/Volumes/littlebig/refmatrix-bsd-0930` at `c4e2b034`, brief `workflow/agents/bsd-0930.md`;
  the report as text). Next: its findings and the bug rows since 0.92.0 to the user as one go / no-go list.
- **Pending user decisions:** none open (Q237-Q246 answered: L511-L524; next Q247).
- **Recorded this session:** L511-L522 ([[ledger-rulings]]); the order to 1.0.0 is
  [[release-plan#proposed-1-0]].
- **The user's to-dos:** `claude auth login` before 2026-12-08; `/mcp` reconnect in open clients;
  push `main` and `refs/tags/rmx--v0.92.0`.
- **After the goal (L504-L510):** 0.94.0 = rows 6b and 29b; then 0.95.0 onward as above.

**Position.** [[plan-of-plans#queue]] rows 6, 6c, 6b, 29b, 7 and plan-13's row. {#position}

**Pending user decisions:** none open (next Q247). {#pending}

**Agents at save time:** bsd-0930 (0.93.0's release pass). {#agents}

## This session {#did}

- 24.6 and 24.7 merged (green-246, green-247); fix-bucket, fix-census merged; 24.8 RED and GREEN
  done (merge after the deploy).
- 0.92.0's release pass bsd-0920: DIRTY, 3 BULLSHIT (rules context dropped, cross-project
  outbox replay, an untestable cap); fixed by red-0920 + green-0920r + green-0920o, with
  fix-0920a/b/c (bug-565..572, bug-574) and the lead's test edit (bug-575); confirm-0920 GO.
- Rulings L503-L510 (the go, the release order, row 6b's triage scope, plan-34's split, 29b).
- Teammate reports arrive only between the lead's turns (bug-573; memory
  `reference_teammate_report_can_go_missing`). {#did-body}

## Loose ends {#loose-ends}

- bug-576..581 (confirm-0920's findings) and bug-489's last two marks (24.8's merge).
- The curator queue holds undrained changes; `MEMORY.md` 23,872 of 24,000 chars.
- Due 2026-12-07: `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`.

## Resume {#resume}

1. `rmx recall-state`; read this file and [[plan-of-plans#queue]] rows 6 and 6c.
2. Take each row's **Next** in order.
3. The user pushes (commits ahead of `origin/main`; `git log origin/main..master`), and the tag
   after `claude plugin tag mod`.

{#resume-body}
