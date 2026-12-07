---
gmd: "0.1"
id: agent-brief-ctx-inv
title: "Brief: ctx-inv (ch-architect): inventory of every mechanism that exposes memories, feedback, impressions and other context to an agent, for POP row 36's plan (L557)"
tags: [agent-brief, review, context, memory]
metadata:
  node_type: brief
  created: 2026-12-07
---

# ctx-inv: how context reaches an agent today {#root}

rel: implements -> [[plan-of-plans#queue]]

You are ctx-inv, `ch-architect`. **Kind of work:** a read-only inventory and analysis; you write one report, no spec, no `src/`, no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-ctx-inv`, branch `ctx-inv`, base master (the dispatch names the sha). No test runs.
- **Why (L557, the user):** "we need a unified mechanism/pattern for exposing memories, feedback, impressions, etc at the right time, intelligently scoped content selected from the pool of applicable context, and with the ongoing content managed at write time". Today each kind of context has its own path and its own caps (IMPRESSIONS.md 50 lines, spec-lessons 10 + 8 per area, MEMORY.md folded per class, byte budgets on prompt recall and scan-prompt). The lead writes the plan from your report.
- **The task:** for each kind of context an agent or the lead can be given (memories by type, feedback rules and their class map, ch-bsd impressions and the SA classes, spec lessons, bug-registry history, rulings and questions, instruction units: rules, skills, checklists, gates, packs; save-states and STM; the primer; agent-start packs), record: where it is written and curated (and whether curation happens at write time); what triggers its exposure (event, hook, verb, skill load, by hand); how content is selected (ranking, scope, binding, recency); what caps or budgets cut it, where and why; who receives it (lead, subagent by role, both); and its measured misses (OPEN.md's `class` column: `salience-miss`, `retrieval-miss`; bug rows with `Prior` reach `read`/`injected` that still recurred). Then name what they share and where they diverge, and two or three candidate unifying shapes (one pool with typed items; one selection step by event + scope + relevance; write-time management: fold, supersede, dedupe, promote), each with what it would replace.
- **Read first:** ADR 0007 (instruction architecture), plan-32 and its I1/H1 specs, `task-agent-start-context`, `hooks.py` / `search_hooks.py` and `hook_budget`, `verbs.memory_recall` and `scan_prompt`, `memory_index.py` and the feedback and impression class maps (`reference_feedback_classes`, `reference_impression_classes`), `workflow/spec-lessons.md`, the ch-bsd overlay's impressions rules, plan-26, plan-34, plan-10, the memory `injection_presentation_rules`, `docs/architecture/explorations/meta-associations.md`.
- **Artifact:** `workflow/measurements/context-exposure-inventory-2026-12-07.md` (GMD): one table row per mechanism with the columns above, then the shared shape, the divergences and the candidate designs; commit it on your branch; report as text by SendMessage.
- **Hard rules:** read-only against every live store and memory dir; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on injection, salience and the mission charter (`project_refmatrix_mission_charter`); name what you found.
- **Time box:** 180 active minutes; report when done or blocked.

limits: tool_calls=450 commits=6 lane_runs=1 active_min=180

## Amendments {#amendments}
