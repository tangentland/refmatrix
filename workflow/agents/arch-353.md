---
gmd: "0.1"
id: agent-brief-arch-353
title: "Brief: arch-353 (ch-architect): the 35.3 spec, records and generated views (0.94.0, first)"
tags: [agent-brief, spec, plan-35]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-353: the 35.3 spec, records and generated views {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-353, `ch-architect`. **Kind of work:** a task spec (process v2: one page, scaled, with its RED list). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-353`, branch `arch-353`, base master `3bec9ab7`. No test runs.
- **Why now (L534, the user 2026-12-07: "can we write the specs?"):** plan-35's 35.0, 35.3 and 35.4 are built first in 0.94.0 to cut the tokens of every bookkeeping edit; 35.0's spec is approved (L536).
- **The task:** spec [[plan-35-lean-bookkeeping]]'s 35.3 on 35.0's GMD 0.2: POP rows, `workflow/bullshit/OPEN.md` rows and release rows (`workflow/releases.md`) become small record files with node attributes; the tables are generated views rendered from them, checked by `scripts/lint-gmd.sh` (the generated `MEMORY.md` pattern, `memory_index.py`); the five POP readers (`handoff.py`, `context.py`, `brief.py`, `checks.py`, `scripts/pop-drift.py`) and `scripts/bsd-tally.py` read the records. Say what moves, what the lead's edit of one row becomes, and how the rules-check hooks (`pop-in-commit`, `registry-row`, `fixed-is-reachable`) see a record change. The bug registry is out of scope unless the plan says otherwise; say so.
- **Read:** plan-35 (`#rules`, `#tasks`); `task-35.0-gmd-0-2.md` (approved; its `#found-1s` and what it says 35.3 needs); L523, L524, L534, L536; the POP as it is today (L539-L543 rewrote its head); `OPEN.md`; `releases.md`; the readers' parsing code.
- **Artifact:** `workflow/plans/plan-35-lean-bookkeeping-tasks/task-35.3-records-and-views.md` on your branch (status `drafting`; the lead approves), its open questions one line each with your recommendation; do not edit the plan file; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools. arch-354 specs 35.4 beside you: share nothing but 35.0.
- **Orient first:** a memory recall on plan-35 and lean bookkeeping; context lookups on `memory_index.py` and `checks.py`'s POP readers; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=10 lane_runs=1 active_min=90

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
