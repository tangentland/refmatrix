---
gmd: "0.1"
id: agent-brief-arch-130
title: "Brief: arch-130 (ch-architect, Opus): re-spec plan-13's task 13.0 for today's tree"
tags: [agent-brief, spec, measurement]
metadata:
  node_type: brief
  created: 2026-12-06
---

# arch-130: re-spec 13.0 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-130, `ch-architect`. **Kind: a measurement task's spec** (plan-13 reinstated measure-first, L513, L517).
You revise task 13.0; no `src/`, no measurement run. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-130`, branch `arch-130`, base master (the dispatch names the sha).
- **Read:** `workflow/plans/plan-13-cross-partition-sweep.md` whole, above all `#rereview-2026-12-06`;
  `workflow/plans/plan-13-cross-partition-sweep-tasks/task-13.0-two-partition-kill-shot.md`; the memory
  `feedback_measure_rmx_on_its_own_problem`; [[task-dq1-operational-content-out-of-graph]] (G22).
- **Rulings:** no MemAware framing (rmx is measured on its own problem); 13.6 is dropped (row 7 may retire scan-prompt,
  L423); a GO adds a verb, a surface, built with row 7 in 0.96.0 (L515); a STOP closes the plan for one report.
- **The revision:** the question set mined from this repo's own history (`query.log`'s 4,476 scan prompts, `helix.log`,
  cross-partition `rel:` pairs), 60 or fewer known-item questions whose answers are memories or ADRs, and who judges them;
  the conditions (`rmx context` control, `--include-sessions`, `rmx session recall`, the oracle union); what save-states,
  digests and compaction handoffs now carry from sessions, and how the set tells that apart; the four gates that hide
  session rows; the GO/STOP bar with its interval; the cost; the run on a copy of the store (read-only).
- **Questions:** numbered in the spec, each with options and your recommendation first.
- **Hard rules:** read-only against every live store (a measurement plan reads copies); no filesystem search from `/`;
  never export `REFMATRIX_ROOT`.
- **Orient first:** a memory recall on plan-13, the session partition and MemAware; `rmx-master context` on
  `include_sessions` and `_is_session_card`; name what you found.
- **Artifact:** the revised 13.0 spec committed on your branch (GMD, linted); report as text.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=250 commits=6 lane_runs=0 active_min=90

## Amendments {#amendments}
