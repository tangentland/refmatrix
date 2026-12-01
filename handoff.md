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

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z).
Restore by re-issuing `/goal finish the required work to get to the beginning of the mod work`.
{#active-goal-body}

**Scope (L407, L408, L412):** 0.90.2 and 0.90.3 deployed, then mod start (POP row 6, plan-24,
approved L365). {#scope}

**Done when** mod start (row 6) begins: the RED agents for 24.0 and 24.1 are dispatched. {#done-when}

**Status: MET; the user chose to clear it (L424).** Until the bare `/goal` lands, it shows as set.
Row 6 has moved on to 24.2a and 24.2. {#goal-status}

**Position.**
- **Bug registry triaged (L420, `ce50d6ff`):** 196 open to 134; then bug-103, 180, 332 reopened
  and bug-473..476 added: **141 open**, grouped A-M in [[plan-of-plans#bug-groups]]. bug-477 fixed
  (`6dea8d69`: `rmx-master grep`, `--no-learn` forced). 131 of the kept rows have no guard.
- **Row 6:** red-242 done (`02047353`, 62 failing, 8 spec issues in its notes); red-242a done
  (`bb48d18f`), its issues ruled **L421**; **green-242a in flight**; **ADR 0008 Accepted** (L424); red-242's issues ruled **L422**. 24.2's GREEN waits on 24.2a's merge, ADR 0008 accepted, and a ruling on red-242's 8
  issues with arch-242's proposals.
- **fix-hooknoise in flight** (bug-473..476, group M): the lead's tests at `c67d7bd5`, seen failing
  on the mini (`lead-hooknoise-red*.log`); no hook-generator change.
- **Outside the repo:** `~/.claude/statusline.sh` shows `Wk:<pct>% <tokens>` from
  `rate_limits.seven_day.used_percentage`.
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`.
  Both run clean on live data (2026-12-01, `.venv-eval`). `stats-limits-review.py snapshot` taken
  12-01 (868 rows, 14 limits files): run it again by 12-06, and on 12-07 before `review` (rows
  are reaped after 7 days). Day 1: every limit `keep`, 0 stops. Window 1 at day 3: 9 approved
  asks for the lead to judge on day 7, 0 declined, 1 unjoined (a synthetic live check).
  {#position}

**Pending user decisions:** none. Decided this session: L423 (the scan-prompt switch; the
rmx-pull goal in row 7), L424 (ADR 0008 Accepted, Q173-Q176 = a; the goal cleared).
{#pending}

**Agents at save time** (name · type · branch · clone · base · artifact · brief):
- **fix-hooknoise** · ch-builder, Sonnet · `fix-hooknoise` · `/Volumes/littlebig/refmatrix-fix-hooknoise`
  · `c67d7bd5` · commits + `workflow/implementation_summaries/fix-hooknoise.md` · `workflow/agents/fix-hooknoise.md` · running.
- **arch-242** · done (`b77e5828`, merged) · `workflow/agents/arch-242.md`.
- **green-242a** · ch-builder, Sonnet · `green-242a` · `/Volumes/littlebig/refmatrix-green-242a` ·
  `02d43ff4` · commits + `task-24.2a-hook-verbs-explicit-session.md` summary · `workflow/agents/green-242a.md` · running.
- **red-242**, **red-242a** · done (`02047353`, `bb48d18f`) · briefs `workflow/agents/red-242.md`, `red-242a.md`.
- A `scripts/utilization.py watch` runs in the background until ~11:57 PST
  (`workflow/review-output/utilization-red-242.log`). {#agents}

## This session {#did}

- L420 triage (62 closed), POP bug groups, L421; REDs 24.2a and 24.2 run; green-242a, arch-242
  and fix-hooknoise dispatched; `rmx-master grep`; the statusline's weekly percent.
- Findings: bug-180 was closed in error (an f-string split across lines); teammates' calls land in
  the lead's STM ring (bug-103 recurring); the session-start failure banner says each row once
  but names no newest time (bug-473). {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file; [[plan-of-plans#queue]].
2. fix-hooknoise reports: read the diff and the lane log's verdict line; merge `--no-ff`; mark
   bug-473..476 fixed with the merge sha.
3. Master's layering census is red (bug-478, bug-479, group N): 479 is a small fix; 478 goes with 24.2's GREEN.
4. After fix-hooknoise merges: the scan-prompt switch (L423), the lead's test first (L418).
5. green-242a reports: review, merge; then brief green-242 from red-242 `02047353` plus master.

{#resume-body}
