---
gmd: "0.1"
id: agent-brief-red-1m
title: "Brief: red-1m (ch-builder, RED, Sonnet), POP row 1m: the agent run limits tests from the approved spec"
tags: [agent-brief, red, agents, limits]
metadata:
  node_type: brief
  created: 2026-11-30
---

# red-1m: the agent run limits, RED {#root}

rel: implements -> [[task-1m-agent-run-limits#acceptance]]

You are red-1m, `ch-builder` in the **RED** role for a **feature** (L386, L414: a feature's first
build keeps RED and GREEN in separate hands). You write the tests the spec lists; a separate
GREEN makes them pass. **You write no `src/` code.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-1m`, branch `red-1m`, base master (the
  dispatch names it). Lane group B, at most 2 runs at a time, at most 12 runs, never slot 7.
- **Read:** the approved spec `workflow/plans/task-1m-agent-run-limits.md` (L409) whole, its
  evidence `workflow/measurements/1m-agent-limits-evidence.md`; rulings L403, L409-L411 (Q170 =
  active minutes; build lane runs 12; a re-run is on the fix surface only).
- **Write:** `tests/test_agent_limits.py` and the cases the spec's `#acceptance` puts in
  `tests/test_hook_wiring.py` and `tests/test_instruction_units.py`, AC-1..AC-10 and AC-12,
  through the entry points users call (`rmx rules fire` on a PreToolUse payload with a
  subagent `agent_id`, `scripts/utilization.py`), real states, only process boundaries faked.
  Use the build-class lane default **12** (L411), not the spec draft's 20.
- **Seen failing:** run your tests once at your committed sha on a lane; each fails for the reason
  it names (its E line), not on an import error alone where the spec names behaviour.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-1m-red-notes.md`: each
  test, its AC, its E line; spec issues (one line each). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master` or the read-only MCP
  tools); no filesystem search from `/`; tests on a lane at a committed sha; throwaway stores and
  ledgers under a short `mkdtemp()` root.
- **Orient first:** a memory recall on "agent time box limit deny"; context lookups on
  `instructions.fire`, `agent_ledger`, `utilization.py`; a registry search of `budget-latency`
  (bug-452); name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

## Amendments {#amendments}

None yet.
