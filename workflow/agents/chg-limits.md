---
gmd: "0.1"
id: agent-brief-chg-limits
title: "Brief: chg-limits (ch-builder): agents ask the lead to raise their allocation, near and at a run limit (L558)"
tags: [agent-brief, change, agent-limits]
metadata:
  node_type: brief
  created: 2026-12-07
---

# chg-limits: a raise is asked for, with its reason {#root}

rel: implements -> [[plan-of-plans#queue]]

You are chg-limits, `ch-builder`. **Kind of work: a change** (one agent, no red run; your summary declares `kind: change`). {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-chg-limits`, branch `chg-limits`, base master (the dispatch names the sha). `scripts/lane-mini.sh` first, else `scripts/lane-local.sh` (group B); never slot 7.
- **Ruling (L558, the user):** "make agents ask you to up there allocations, this will allow you to make a call on if they are being effective". Today an agent learns of a limit only when it is denied, and twice this session it was then unable to commit finished work (after-240, fix-626).
- **Read:** `src/refmatrix/agent_limits.py` (its docstring, `_reason`, `Step.begin`), how `instructions.fire` returns a step's output and whether it can carry `additionalContext` on an allowed PreToolUse call; `tests/test_agent_limits.py`; the task-1m spec (`workflow/plans/task-1m-agent-run-limits.md`).
- **Build:** (1) **Near a limit:** when any count first reaches 80% of its limit, the allowed call carries one context line (once per limit and level, recorded in the agent's limits file so it is not repeated): the four counts against their limits, and "if you expect to need more, send the lead a raise request now: the shas done, what is left, the amount you need and why; the lead decides". (2) **At the limit:** `_reason` asks for the same request (keeping the `LIMIT <head>` first line). (3) The docstring says why (L558). A failure on this path follows the module's fail-open-and-count rule.
- **Test:** extend `tests/test_agent_limits.py` (no new file), through `instructions.fire` with a subagent envelope on a throwaway store under a short `mkdtemp()` root: the 80% line appears once and not on the next call; it appears again for a different limit; a raise (a `limits:` amendment) that drops the count below 80% re-arms it; the at-limit deny text names the four request items. Run that file once at your committed sha on a lane.
- **Artifact:** branch commits; `workflow/implementation_summaries/chg-limits.md` (`kind: change`, the tally and log name, the self-audit answers). Report as text and send it to the lead with SendMessage.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never export `REFMATRIX_ROOT`; no other change.
- **Orient first:** a memory recall on agent run limits (`every_dispatch_states_its_limits`, `limits_line_no_zero`); a context lookup on `agent_limits.Step`; a registry search on the term "limit"; name what you found.
- **Time box:** 75 active minutes. If you expect to need more than your limits allow, ask the lead with the shas done, what is left, the amount and why.

limits: tool_calls=200 commits=8 lane_runs=3 active_min=75

## Amendments {#amendments}
