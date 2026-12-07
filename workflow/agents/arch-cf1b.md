---
gmd: "0.1"
id: agent-brief-arch-cf1b
title: "Brief: arch-cf1b (ch-architect): the class-fix spec of PATTERN generated-config-ahead-of-runtime (0930-CF1, 0.94.0)"
tags: [agent-brief, spec, class-fix, generated-config]
metadata:
  node_type: brief
  created: 2026-12-07
---

# arch-cf1b: the 0930-CF1 class-fix spec {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-cf1b, `ch-architect`. **Kind of work:** a class-fix spec (process v2: RED and GREEN build it in separate hands, so the spec carries its RED list; one page, scaled). You write no `src/` or test code. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-cf1b`, branch `arch-cf1b`, base master `3bec9ab7`. No test runs.
- **Why now (the user 2026-12-07: "can we write the specs?"):** OPEN.md row 0930-CF1 holds 0.94.0 until its class fix merges (L382; L525 Q248 deferred it from 0.93.0); the 6b triage's addendum makes it its own task, with bug-492 folded in (G14 keeps 448, 592, 593, 599).
- **The task:** spec the class fix of `workflow/bullshit/2026-12-07-PATTERN-generated-config-ahead-of-runtime.md`: generated config (hook commands, agent tool lists, the mod's tools) never names a capability the runtime that executes it lacks (the deployed `rmx`, the running session). Its three sightings: bug-492 (dev-tree hooks calling verbs the deployed `rmx` lacked), 0930-B1 (agents listing `mcp__rmx__*` in a session without the mod), green-0930w's open item. One mechanism for the class, not one patch per site; name every generator in scope (`hooks.py`, `search_hooks.py`, compose and agent definitions, `modgen`) and what each checks against at generate time and at run time. Read fix-0930s's `agent_ledger.CHECK_LINES` and its test (merged `90e07f84`): your fix may replace that test's faked restart; say whether it does.
- **Read:** the PATTERN file; OPEN.md `0930-CF1`; bug-492 and G14's rows in `workflow/bug_registry.md`; [[6b-triage#addendum]]; L382, L525; [[bsd-0930-c4e2b034]] (0930-B1); `task-cf1-hook-report-surface.md` (an earlier class-fix spec's shape).
- **Artifact:** `workflow/plans/task-cf2-generated-config-ahead-of-runtime.md` on your branch (status `drafting`; the lead approves), its open questions one line each with your recommendation; a one-page summary sent to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; lookups through `scripts/rmx-master` or the read-only `mcp__rmx__*` tools.
- **Orient first:** a memory recall on generated config and the deploy tree; context lookups on `hooks.py`'s generator and `agent_ledger.check`; a registry search on Family `generated-config`; name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=200 commits=10 lane_runs=1 active_min=90

## Amendments {#amendments}

L550 redo (the user, 2026-12-07: "have them redo them. I'm afraid they are dropping important details"): redo the spec in full, complete and concise; the lead's message has the terms.

limits: tool_calls=450 commits=16 active_min=240
