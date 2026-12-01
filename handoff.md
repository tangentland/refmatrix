---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-01, saved ~00:10 PST (session 32c160d3, its fifth save). **The user's weekly
usage went in one day** ([[feedback_usage_budget_lead_context]]): this session's own context was
the biggest cost. **Next session: start fresh, keep turns few, dispatch builders and runners on
Sonnet (L405).** The user: "pull out the stops to get to the mod work - whatever breaks will be
picked up once the mod transition takes place" (L407). The previous handoff is archived as
[[handoff-028-9080ba4d-0891-window1]].

rel: supersedes -> [[handoff-028-9080ba4d-0891-window1]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z).
Restore by re-issuing `/goal finish the required work to get to the beginning of the mod work`.
{#active-goal-body}

**Scope (L407, L408, L412):** 0.90.2 and 0.90.3 deployed, then mod start (POP row 6, plan-24,
approved L365). **Both releases are deployed**; every pre-mod item is done. {#scope}

**Done when** mod start (row 6) begins: the RED agents for 24.0 and 24.1 are dispatched. {#done-when}

**Position.**
- **0.90.2 deployed** (`47119223`) and **0.90.3 deployed** 2026-11-30 ~23:55 (`ed83e448`: 1l, 1m;
  change-set tests 1055 passed, no bsd, no full suite, L412): 8 daemons + hub on 0.90.3, fleet hooks
  applied, 0 FatalException. Backups `/Volumes/littlebig/refmatrix-backup-0902-20261130-1804` (full)
  and `...-0903-20261130-2351` (settings, hooks, active).
- **Row 6 next:** briefs `workflow/agents/red-240.md` (24.0 hook-cost baseline) and
  `red-241.md` (24.1 store runtime identity) are committed (`464eaec2`); clones
  `/Volumes/littlebig/refmatrix-red-240` and `-red-241` on branches `red-240` / `red-241` at
  `464eaec2`. **Dispatched 2026-12-01** (the user: go) as `ch-builder`, `model: sonnet`, RED
  role; the red-241 clone's index was repaired first (an interrupted checkout). **The goal's
  done-when is met.** Next: read each RED report, then brief and dispatch the GREENs.
- **Process now (L413-L415):** RED/GREEN for initial development, major bsd findings and pattern
  class fixes; one-off bug fixes and small changes are one agent, no red run, the lead's brief
  names any test, the lead reviews diff and output. Limits: 12 lane runs per build agent (L411),
  active minutes (L410); a re-run on the fix surface only. Compaction at 55% (L408).
- **Gate reading (bug-464):** during a `--no-commit` merge the devtree tests clone the pre-merge
  HEAD; re-run `scripts/ptest.sh --tier devtree` after the merge commit, and after a template
  change re-render with `hooks.install_composition` (dev code, throwaway HOME). Read the gate's
  verdict line, never a pipeline's exit code.
- **Bug registry tidied** (`db0a35c2`, the user): `scripts/bug-registry-tidy.py` (re-runnable) moved
  257 fixed/closed rows to `workflow/finished/bugs.md`, repaired 33, left 192 + a one-line index per
  archived row (577 KB -> 228 KB). A per-bug-file layout was discussed as a post-mod feature.
- **Deferred-stats scripts** (`fb39a729`, the user): `scripts/stats-window1-asks.py` (L351's
  exit count, bug-390's join; day 3: 10 asks, 9 ran, 0 declined), `scripts/stats-limits-review.py`
  (1m's 7-day bands; `snapshot` first if run after 12-07, rows reap at 7 days),
  `scripts/stats-hook-bytes.py` (25.1's live check, Q86's growth: 12.7 MB/day, 1 GiB in ~72 days).
  **Due 2026-12-07:** run the first two and bring the window 1 count to the user. {#position}

**Pending user decisions:**
1. Dispatch red-240 and red-241 (mod start) — rec: yes, first thing next session.
{#pending}

**Agents at save time:** none running. fix-441, build-1l, red-1m, green-1m (merged) and bsd-0902
are done and idle; their briefs are in `workflow/agents/`. {#agents}

## This session {#did}

- **Released and deployed:** 0.90.1, 0.90.2 (26.7, H1.c3, process v2, 1k, bug-441), 0.90.3 (1l,
  1m agent run limits).
- **Rulings L393-L415** (L409-L415 since the fourth save: 1m approved, Q170 active minutes, Q171 12
  lane runs, fix-surface re-runs, 0.90.3 without bsd or full suite, no red run for bug fixes and
  small changes, red-green only for initial development and major findings).
- **Bugs:** 447-466; fixed 436, 441, 452, 456, 457. {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `/recall-state`; this file; [[plan-of-plans#queue]].
2. Dispatch red-240 and red-241 (row 6) from their briefs; then their GREENs.

{#resume-body}
