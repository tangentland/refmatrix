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

**Position (2026-12-04 ~11:00, session cd1dc33d).** 0.91.0 deployed; `master` pushed to
`origin/main` at `fdfc9778`. **Usage: about 3% of the week left; nothing runs until it resets.**
Order (L476): plan-24 first, 24.5 -> 24.8; rows 1q-1x and row 3 wait.
- **24.5:** RED done (red-245 `38bd82f4`, 42 tests + 4b seen failing at `af5b39c2`); its 14
  issues ruled (L480). **GREEN paused by the user before dispatch**: brief
  `workflow/agents/green-245.md`, clone `/Volumes/littlebig/refmatrix-green-245` at `1dcc5c34`
  (red-245 + master `acc188d1`), lane group B. Dispatch it on the user's word; it is a full build
  (limits 400 calls / 180 min), so not on a low budget. Before 24.5 merges the lead runs re-probe
  rows 17, 21, 23, 24, 30 (plan-24 `#reprobe`) and AC-9 / AC-8's headless half.
- **Row 1y done (L479):** perf-relform merged (`c405ede1`): S (labeled sparse rows) for 24.6's
  relational block. `data.tar.gz` (memory bodies) is off the public repo, on the clone's branch
  `perf-relform-data`. Its renderer defects: bug-549 (`calls` labels backwards, PRIMER too),
  bug-550, bug-551 (a section's inbound edges missing; bears on 24.6), bug-552 (`estimate_tokens`
  1.7x-2x under). bug-553: `rmx_context` answers `VerbAbsentError` with the daemon down.
- Open bugs this stretch: bug-538, 540-543, 545-553. Rulings to L480; questions to Q221, none
  open (next Q222).
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** none open (Q222 is next). {#pending}

**Agents at save time:** none running. green-245 (ch-builder, Sonnet, GREEN for 24.5) is briefed
and cloned but not dispatched (`workflow/agents/green-245.md`, `/Volumes/littlebig/refmatrix-green-245`,
base `1dcc5c34`; artifact: commits + `workflow/implementation_summaries/task-24.5-mod-core.md`, report
as text). red-245 and perf-relform are done. {#agents}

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
