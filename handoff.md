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

**Status: MET (2026-12-01).** red-240 and red-241 were dispatched; 24.0 and 24.1 are merged. The
goal stays set until the user clears it with a bare `/goal` (the stop hook cannot). The next work
(24.2 and 24.2a REDs) is held by the user for a fresh session; re-issue the goal only if the user
wants it to cover that. {#goal-status}

**Position.**
- **Goal met** (2026-12-01): mod start began. red-240 and red-241 were dispatched; **24.1 merged**
  (`c09912d7`, store runtime identity) and **24.0 merged** (`5ae44cea`, the hook-cost harness and its
  BEFORE report: wait per prompt p50 3.8 s, p95 38 s). The user can clear `/goal`.
- **bug-467 + bug-470 merged** (`71dc8cdb`): the lead's Agent call is held until its brief states
  `limits:` (L416); live once the next release deploys. **bug-471 reopened**: the harness also
  overwrote this process's session pointer and created `~/.claude/projects/-private-*hc-*` dirs (HOME
  not isolated); all cleaned and backed up; the HOME fix is open. bug-472 logged.
- **Rulings this stretch:** L416 (limits stated and enforced), L417 (24.0: rows by cwd), L418 (the
  lead WRITES a bug fix's tests), L419 (24.1 spec issues). Bugs 467-471.
- **Next (held by the user):** RED for 24.2 and 24.2a (specs approved): brief red-242 and red-242a
  with a `limits:` line, ch-builder on Sonnet, clones on master; then GREENs.
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351 count) and `scripts/stats-limits-review.py`
  (1m bands); `snapshot` first if later.
- **Gate reading (bug-464):** read a gate's verdict line, never a pipeline's exit code. {#position}

**Pending user decisions:**
1. Dispatch red-242 and red-242a (24.2, 24.2a) — rec: yes, first thing next session.
2. Clear `/goal` (its done-when is met).
{#pending}

**Agents at save time:** none running; every teammate of this session is stopped. {#agents}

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
