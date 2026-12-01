---
gmd: "0.1"
id: agent-brief-red-242a
title: "Brief: red-242a (ch-builder, RED, Sonnet), POP row 6 mod start: task 24.2a's tests from its approved spec"
tags: [agent-brief, red, mod, plan-24]
metadata:
  node_type: brief
  created: 2026-12-01
---

# red-242a: task 24.2a, RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are red-242a, `ch-builder` in the **RED** role for a **feature** (initial development: RED and
GREEN in separate hands, L414/L415). You write the tests the spec lists; a separate GREEN makes
them pass. **You write no production code** (`src/`). {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-242a`, branch `red-242a`, base master (the
  dispatch names it). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the approved spec `workflow/plans/plan-24-mod-transport-tasks/task-24.2a-hook-verbs-explicit-session.md`
  whole (its `#census`, `#decisions`, `#requirements`, `#acceptance`, `#files`); the plan
  `workflow/plans/plan-24-mod-transport.md` (`#goals`, `#decisions`, `#breaks`) and 24.6's
  `#event-map` for context only; rulings L357, L361, L365 (plan-24 and its specs approved), L411
  (a re-run is on the fix surface only), L414/L415.
- **Write:** one case or more per AC (AC-1..AC-7) in the test files the spec's `#files` names
  (hook, STM, scan and parity files: extend them, no new per-task file), through the entry points
  users call (CLI twin and verb against one fixture store), real states; the busy daemon is a real
  test daemon held by the lock fixture, never a patched `call`; only process boundaries faked (a
  fake registered in `workflow/test_mock_registry.md`).
- **Seen failing:** run your tests once at your committed sha on a lane; each fails for the reason
  it names (its E line). The spec is read against master once more here (L165): an AC master
  already meets, or one that cannot fail, is a spec issue, not a test to bend.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.2a-red-notes.md`: each
  test, its AC, its E line; spec issues (one line each). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master` or the read-only MCP
  tools); no filesystem search from `/`; tests on a lane at a committed sha; daemon tests under a
  short `mkdtemp()` root, never the live store. red-242 (task 24.2) runs beside you on its own
  clone; you share no file but possibly `tests/test_verb_parity.py`: add cases, never reorder.
- **Orient first:** a memory recall on the task's subject; context lookups on the files the spec's
  `#files` names; a bug-registry search on the area (bug-100: scan-prompt's STM enrichment picks
  the newest ring, the explicit session's case); name what you found.
- **Time box:** 90 active minutes; report when done or blocked.

limits: tool_calls=400 commits=30 lane_runs=12 active_min=90

## Amendments {#amendments}
