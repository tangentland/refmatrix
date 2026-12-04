---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-02, saved ~12:40 PST (session 2809b002, after a compaction; a full save, committed;
no deploy: the next release waits on 0904-CF1 and its go / no-go).
The previous handoff is archived as [[handoff-029-32c160d3-mod-start]].

rel: supersedes -> [[handoff-029-32c160d3-mod-start]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-of-plans#bug-groups]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**No active goal.** The mod-start goal was met and cleared by the user (L424); if it still shows
as set, a bare `/goal` clears it. {#active-goal-body}

**Position (2026-12-04 ~09:45, session 845fc540).** 0.91.0 deployed and pushed (tag `v0.91.0`).
**26.10 done** (map live L475, marker placed L373; MEMORY.md 23,872 chars, `--check` 0). **Order (L476):
plan-24 first, 24.5 -> 24.8; rows 1q-1x and row 3 wait.** The user is short on weekly usage: keep
the lead's context small (save-state + `/clear`) and agents cheap.
- **24.5:** spec revised and approved (arch-245 `75feec2c`, merged `f333ddec`, L477: q1-q7 as
  recommended); **RED PAUSED by the user ~09:50** (red-245, 42 tests; told to commit WIP, report
  its position and wait; resume only on the user's word); then GREEN. Before 24.5 merges the lead runs
  re-probe rows 17, 21, 23, 24, 30 (plan-24 `#reprobe`) and AC-9 / AC-8's headless half.
- **Row 1y (L478):** compact relational context: perf-relform measuring prose vs sparse rows vs a
  grid (cut to 3 Sonnet readers); its winner feeds 24.6's injection spec. Still running at the
  clear; its readers' hand-backs fail (bug-547), its limits line was invalid until `99fd314d`
  (bug-548).
- **Merged since the deploy:** fix-539 (bug-539, `e5fe51f8`; bsd-fix539 CLEAN, MEH-1 = bug-546);
  `pagerank.py` comment only in `src/`, so no deploy.
- Open bugs this stretch: bug-538, 540-543, 545-548. Rulings L467-L478; questions to Q221 answered,
  none open (next Q222).
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** none open (Q222 is next). {#pending}

**Agents at save time** (littlebig clones, briefs in `workflow/agents/<name>.md`, lane group B):
- **red-245** · ch-builder (Sonnet), RED for 24.5 · branch `red-245` · `/Volumes/littlebig/refmatrix-red-245` ·
  base `36b44479` · artifact: commits + `workflow/implementation_summaries/task-24.5-red-notes.md`, report as text.
- **perf-relform** · ch-performance-tuner, row 1y · branch `perf-relform` · `/Volumes/littlebig/refmatrix-perf-relform` ·
  base `a8630dab` (amendment `94deb3e0`) · artifact: `workflow/measurements/relational-context-form-2026-12.md`, report as text.
{#agents}

## This session {#did}

- After the compaction: B1's RED and GREEN merged; S3-S5 fixed; 0.91.0 cut, full suite, triage,
  the user's go (L472), the mod's full backup, the deploy. The user's mem0 question (Q214, then
  parked by L470) and the agent-memory post (Q216 -> L471, rows 1u-1x); the mechanism vs
  content/context-quality split of the queue (active queue 64/36, all planned work 55/45). {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file's `#agents`.
2. **red-245 reports:** read its notes and spec issues; rule the issues (an L-row), then dispatch
   GREEN (green-245, separate hands) from RED's sha.
3. **perf-relform reports:** read the table; record the winning form as a 24.6 spec input (row 1y).
4. Run re-probe rows 17, 21, 23, 24, 30 and AC-9 / AC-8 headless before 24.5 merges.
5. Then 24.6 -> 24.7 -> 24.8 (L476); rows 1q-1x and 3 after.
6. The user pushes (14+ commits ahead of origin/main at this save).

{#resume-body}
