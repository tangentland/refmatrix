---
gmd: "0.1"
id: agent-brief-green-240
title: "Brief: green-240 (ch-builder, GREEN, Sonnet), POP row 6 mod start: task 24.0's hook-cost baseline to red-240's tests"
tags: [agent-brief, green, plan-24, hooks, measurement]
metadata:
  node_type: brief
  created: 2026-12-01
---

# green-240: 24.0 GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-240, `ch-builder` in the **GREEN** role (a feature's first build, L415: RED and GREEN
in separate hands). Make red-240's committed tests pass with concrete code. **You write no test and
change none** (separation of duties); a test you think is wrong goes to the lead, by message. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-240`, branch `green-240`, base `a02ad985`
  (red-240's head: its tests, its notes, master `60a2e6cb` merged). Commit on `green-240`.
- **Read first:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.0-hook-cost-baseline.md`
  (with `#amend-l417`); RED's notes `workflow/implementation_summaries/task-24.0-red-notes.md`
  (`#interface` is your contract: the `measure()` signature, the CLI flags, the JSON keys, the key
  rule, the prompt events, the boundary, the percentiles); the tests
  `tests/test_hook_cost_baseline.py`; I1.b0's `workflow/measurements/instruction-probes/cost/baseline.py`.
- **Build:** `eval/hook_cost/harness.py` (I1.b0's timing code moved; `baseline.py` then calls it:
  one copy), `eval/hook_cost/report.py` (R2, R3), and the BEFORE run committed at
  `workflow/measurements/hook-cost-baseline.md` (GMD, lints clean, no argv, command text or cwd
  path). The BEFORE run reads a COPY of `/Users/tholley/claude_tools/refmatrix/.refmatrix/cli.log`
  (copy it to your clone's scratch dir first) and times the real render of the recorded flags of
  `.claude/rmx-hooks.json` against a throwaway store (d2): no command runs in a live store.
- **Rulings:** L417 (rows are attributed by `cwd`, d3 holds; the prompt boundary; RED's
  `#interface` is the contract); L405 (Sonnet); L415; L416 (your limits below).
- **Tests:** run red-240's file once at your committed sha:
  `LANE_GROUP=A scripts/lane-local.sh <clone> <sha> green240-run1 tests/test_hook_cost_baseline.py`
  (or `lane-mini.sh`); read the verdict line in the log. Re-run only for a test you fixed code for.
- **Hard rules:** read-only against every live store (lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
  filesystem search from `/`; tests only on a lane at a committed sha; never a dev-venv `rmx`
  against a live store.
- **Orient first:** a memory recall on "hook cost baseline harness"; context lookups on
  `hooks._claude_hook_block`, `telemetry.log_cli`, `baseline.py`; a bug-registry search on the
  `budget-latency` family; name what you found.
- **Artifact:** the code, the BEFORE report, and `workflow/implementation_summaries/task-24.0-hook-cost-baseline.md`
  (one page: the self-audit answers, the BEFORE figures, what is unmeasured). Report as text when
  done or blocked. Time box 120 active minutes.

limits: tool_calls=400 commits=30 lane_runs=12 active_min=120

## Amendments {#amendments}

None yet.
