---
gmd: "0.1"
id: impl-fix-g8
title: "fix-g8: bug-548 (a limits value of 0, a bad limits line said once) and bug-493 (the supersedes-mapper guard)"
tags: [implementation-summary, agent-limits, guard, bug-fix]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-08
---

# fix-g8 {#root}

rel: implements -> [[agent-brief-chg-lc#amendments]]

kind: bug fix

Fix group G8 (A6), two bug fixes, one agent, no red run (L413-L415); the registry symptoms are
the evidence. Branch `fix-g8` from master `08194d15`; fix `25905d66`, test fix `1769baf4`. {#lead}

## bug-548 {#bug-548}

- `agent_limits.parse_brief_limits` takes 0: none allowed for that key. `lane_runs=0` denies
  every lane start (bug-488's lane-only deny, `lane_runs 0/0`); `tool_calls`, `commits` or
  `active_min` at 0 stop the agent at its first call, as any limit at its count does.
- A malformed value is a problem; the key keeps its earlier value, and `Step.begin` says each
  problem ONCE per agent (a `{t, problem}` row in its limits file; `_is_count` skips it), so one
  bad line is one counted failure, not 276 in three hours. `scripts/utilization.py snapshot`
  still lists the brief's problems.
- What the line never did: stop the units. The dispatcher prints its decision and then exits
  1, which the wrapper counts and exits 0, so the agents' rules ran; the cost was the key
  falling to its class default (12 lane runs for `lane_runs=0`) and a failure on every call,
  which read as rules that never ran. The test asserts the units run in each case.
- **Should a later valid amendment line clear the dispatch line's problem? Yes, and it now
  does:** the last valid line per key decides the limit, so the earlier bad value decides
  nothing; reporting it on every call only buried real failures (arch-cf2a's amendment
  `lane_runs=1` left the dispatch line's `lane_runs=0` reported). A problem with no later
  valid line for its key, an unknown key and a stray word are still said (once).
- Test: `tests/test_agent_limits.py::test_a_limits_line_of_zero_or_a_bad_value_keeps_the_rules_running`
  (`lane-runs-zero`, `lane-runs-malformed`, `bad-then-amended`), through the PreToolUse rules
  dispatch with the `sample-context` unit installed; the fail-open test's `malformed-value`
  case now expects the line said once.

{#bug-548-body}

## bug-493 {#bug-493}

Allow-listed, not folded. `practices.py`'s three `supersedes` sites read a project instruction
unit's `rel: supersedes -> [[practice-<name>#<unit>]]` (task-H1.c D12: the unit replaces a
practice pack's unit in the compiled table) and print `install-hooks --check`'s `superseded`
line. No memory and no store edge is read, so it is outside the guard's scope (bug-325's one
memory mapping, `supersede.py`); a fold would mix the instruction-unit graph with the memory
graph. The reason is written beside `SUPERSEDES_ALLOWED` in `tests/test_memory_index.py`.
Neither row could have been withdrawn: bug-548 fails open on a limit (seen 3), bug-493 was a red
repo guard (rule 8). {#bug-493-body}

## Tests {#tests}

- `fix-g8-r1` at `25905d66` (`tests/test_agent_limits.py`, `tests/test_memory_index.py`): 177
  passed, 2 failed: `test_a_limits_line_of_zero_or_a_bad_value_keeps_the_rules_running[lane-runs-zero]`
  and `[bad-then-amended]`, E `the rules stopped after the lane deny`: the test's second Edit,
  since the sample inject is given once per context; fixed in the test at `1769baf4`.
- `fix-g8-r2` at `1769baf4` did not run (the mini's slots were held by other runs; the call was
  killed at the tool's 10-minute cap with no log).
- `fix-g8-r3` at `9ff41a22` on lane-local (the bug-548 test, 3 cases, and the fail-open test,
  3 cases): 6 passed.

{#tests-body}

- The guarded run (the lead, L608): `fix-g8-guards` (local, `LANE_GUARDS=1`, 142 guards) at `47dad8f0`,
  `tests/test_agent_limits.py` and `tests/test_memory_index.py`: 1 failed, 1099 passed, 1 xfailed in
  1,256 s; the one failure is bug-701's guard, red at this branch's base `08194d15` and fixed on
  master by `8896a0d0`. {#tests-guarded}

## Self-audit {#self-audit}

```
SA-1 real:     fix-g8-r1 drove the generated PreToolUse dispatcher on a sandbox project with a
               brief holding `limits: lane_runs=0`: the lane start denied, no failure counted
SA-10 power:   N/A: kind bug fix, no red run (L413-L415); the registry symptoms are the evidence
SA-8 handoff:  Status cells read `in fix` until the merge (R162: `fixed` is written on master)
```

{#self-audit-body}
