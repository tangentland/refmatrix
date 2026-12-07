---
gmd: "0.1"
id: agent-brief-rev-specs
title: "Brief: rev-specs (ch-architect): an independent completeness review of six specs written under the old one-page rule (L552)"
tags: [agent-brief, review, specs]
metadata:
  node_type: brief
  created: 2026-12-07
---

# rev-specs: what the specs leave out {#root}

rel: implements -> [[plan-of-plans#queue]]

You are rev-specs, `ch-architect`. **Kind of work:** a read-only review. You write no spec, no `src/`, no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-rev-specs`, branch `rev-specs`, base master `1d082075`. No test runs.
- **Why:** the user, 2026-12-07, fears that specs written under the one-page rule (now gone, L550) drop important details (L552). An author misses the same thing twice, so you review specs you did not write.
- **The task:** for each of [[task-35.0-gmd-0-2]], [[task-35.3-records-and-views]], [[task-35.4-section-verb]], [[task-cf2-generated-config-ahead-of-runtime]], task 33.1 and 33.2 (`workflow/plans/plan-33-consolidation-and-gc-tasks/`), and 29b's spec (29.5b), read the plan it serves, its rulings (`workflow/ledgers/rulings.md`, the L ids it cites), and the code at master it changes. List every detail a builder would need that the spec omits or leaves implicit: a decision or its reason, an AC or its test, an interface or format, a file or symbol, a caller or sibling, a failure mode, a bound, a migration step, an interaction with another 0.94.0 or 0.95.0 task. Say per item why a builder would go wrong without it. Report no style issues, and no length issues either way.
- **Artifact:** `workflow/review-output/spec-gaps-2026-12-07.md` (GMD), one section per spec, each item one line with its spec anchor; commit it on your branch; a summary by SendMessage. The authors finish a restore pass first, so read each spec as master holds it when you start it, and name the sha.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on spec reviews and missing details; context lookups on each spec's main symbols; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=450 commits=8 lane_runs=1 active_min=150

## Amendments {#amendments}

**A1 (L554, 2026-12-07):** add [[task-34.2-push-token-quick-win]] (`workflow/plans/plan-34-negation-tasks/`) to your list, reviewed the same way; it builds in 0.94.0 and had no restore pass. hist-specs compares 26.5, 29b, 10.4 and 1s with their longer versions in history at the same time; where your item and theirs meet, one is enough.

limits: tool_calls=520 active_min=180

**A2 (lead, 2026-12-07):** 34.2 has no live author, so you write your own `#t342` items into its spec (`workflow/plans/plan-34-negation-tasks/task-34.2-push-token-quick-win.md`), complete and concise (L550). A choice that changes approved behaviour (item 2: narrow the zero-`rel:` target to memory bodies or widen the strip; item 7: why it does not wait for row 7, L508) comes to the lead as a question with your recommendation, not decided in the spec.

limits: commits=12
