---
gmd: "0.1"
id: agent-brief-green-1m
title: "Brief: green-1m (ch-builder, GREEN, Sonnet), POP row 1m: make red-1m's tests pass, never change them"
tags: [agent-brief, green, agents, limits]
metadata:
  node_type: brief
  created: 2026-11-30
---

# green-1m: the agent run limits, GREEN {#root}

rel: implements -> [[task-1m-agent-run-limits#acceptance]]

You are green-1m, `ch-builder` in the **GREEN** role for a feature (L386, L414). RED (red-1m)
wrote the tests; you write the code that makes them pass. **You never modify RED's tests**
(`tests/test_agent_limits.py`, RED's edits to `tests/test_hook_wiring.py` and
`tests/test_instruction_units.py`); a test you think is wrong is a report to the lead. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-1m`, branch `green-1m` at RED's head
  `dfa0b9f4`. Lane group B, at most 2 runs at a time, at most 12 runs, never slot 7.
- **Read:** the approved spec `workflow/plans/task-1m-agent-run-limits.md` whole; RED's notes
  `workflow/implementation_summaries/task-1m-red-notes.md` (each test's E line, open items);
  rulings L403, L409-L411 (active minutes; build lane runs 12; a re-run on the fix surface only).
- **The lead settles RED's open items:** (1) the sidecar's no-unit PreToolUse line (D8) is
  written only when the recorded `instructions` option lists PreToolUse, so
  `test_check_classes[sidecar-stale-removed]` and `tests/test_composition.py:1536` stand as they
  are; (2) D7's deny reason names the limit, its count and limit, the brief file, and that the
  agent may still report and `SendMessage`; (3) D6's row fields follow RED's seeding (booleans;
  `stop` is the limit's name). AC-11 is yours (the spec's text).
- **Build:** the spec's `#files` table: `agent_limits.py` (new), the step in `instructions.fire`,
  `delivery_events` / `render_sidecar` (D8), `agent_ledger.py` (D12 reap), `scripts/utilization.py`
  (D10, D13, `--store`, `--groups`; bug-452's row fixed at the merge), the brief skill's `limits:`
  line (local and packaged), one paragraph in `docs/INTEGRATION.md`. Generated config is
  re-rendered, never hand-edited.
- **Tests:** RED's tests and any you add, once at your committed sha on a lane; a re-run only on
  the fix surface (L411). Every RED test passes; quote the tally line. Then the files you touched
  in `tests/` (`test_hooks_reproducible.py`, `test_composition.py`, `test_hook_wiring.py`,
  `test_instruction_units.py`) once.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-1m-agent-run-limits.md`
  (self-audit answers, `spec issues:`, and `git diff --stat dfa0b9f4..HEAD -- <RED's test files>`
  showing only your additions or none). Report as text.
- **Hard rules:** read-only against every live store (`scripts/rmx-master` or the read-only MCP
  tools); no filesystem search from `/`; tests on a lane at a committed sha; throwaway stores and
  ledgers under a short `mkdtemp()` root; never `install-hooks --apply` in the dev tree.
- **Orient first:** a memory recall on "agent limits deny dispatcher"; context lookups on
  `instructions.fire`, `render_sidecar`, `agent_ledger.reap`; registry bug-452, bug-396, bug-333;
  name what you found.
- **Time box:** 180 active minutes; report when done or blocked.

## Amendments {#amendments}

None yet.
