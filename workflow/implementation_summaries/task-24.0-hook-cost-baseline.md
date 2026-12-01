---
gmd: "0.1"
id: task-24.0-hook-cost-baseline-summary
title: "Task 24.0 GREEN summary: the hook-cost harness, the report, and the BEFORE baseline"
tags: [implementation-summary, plan-24, hooks, measurement]
metadata:
  node_type: implementation-summary
  kind: feature green
  created: 2026-12-01
---

# Task 24.0 GREEN summary {#root}

rel: implements -> [[task-24.0-hook-cost-baseline]]
rel: related-to -> [[task-24.0-red-notes]]
rel: related-to -> [[hook-cost-baseline]]

Branch `green-240`, GREEN on red-240's `a02ad985` (24 tests, none changed). Built to RED's `#interface`
([[task-24.0-red-notes#interface]]), nothing in `src/`. {#lead}

## What was built {#built}

- `eval/hook_cost/harness.py`: I1.b0's timer moved here (`run_series`, `stats`); `measure()` renders the
  recorded flags with `hooks._claude_hook_block` against a throwaway store and times every command by
  `/bin/bash -c` with one fixture envelope per event and matcher; `--daemon` runs a daemon of the throwaway
  store through the `rmx` on PATH. `argv_key` and `percentile` are the one copy the report imports.
  `workflow/measurements/instruction-probes/cost/baseline.py` loads it by path (no second timer).
- `eval/hook_cost/report.py`: attributes `cli.log` rows by `cwd` and by marker (L417), counts per prompt,
  joins the harness timings into wait and sum, writes the GMD report.
- `workflow/measurements/hook-cost-baseline.md`: the BEFORE run (200 runs after 10 warm-ups, 34 commands).

## Self-audit {#self-audit}

SA-1 real: `harness.py --project . --runs 200 --warmups 10 --daemon --out h.json` then `report.py
--cli-log <copy> --harness-json h.json --now 2026-12-01T03:34:03 --window-days 7 --out
workflow/measurements/hook-cost-baseline.md --stage before` -> "778 prompts, 65641 of 252122 rows
counted"; the lint gate reads 0 errors on the report. The real run found three defects the tests could
not see, all fixed in the harness (the commit bodies name them): (1) a `memory recall --scope both`
command wrote 178 fixture rows to the LIVE global `recall-events.jsonl` (found by diffing the live
store's file sizes before and after; `RMX_HOME` is now a throwaway, with the hub's model socket linked
in); (2) an earlier entry's gate file sent later gate entries down the rmx path (108 ms against 5 ms; a
fresh session per entry); (3) `rules fire` timed its missing-table error path (the compiled table and
prefilter are now staged). Live files re-checked unchanged after fix (1).

SA-10 power: GREEN writes no test. RED's E lines are in [[task-24.0-red-notes#tests]]; at
`5c398b6c` (the first code commit) the lane run `green240-run1` read "2 failed, 22 passed": the
unmeasured-hooks test (the harness took the user-global dir from `RMX_CLAUDE_HOOKS_DIR`, a lane sandbox
variable, not `$HOME/.claude/hooks`: fixed in code) and the committed-report test (the BEFORE run).

SA-8 handoff: the open items below are for the lead to row; none is deferred on paper by this summary.

## BEFORE figures {#before-figures}

Read from [[hook-cost-baseline]] (machine load 4.7 at the start, other agents running). The floor
(`bash -c 'exit 0'`) is 2.24 ms. A command that starts `rmx` costs about 105 to 130 ms each (interpreter
start and imports); `scan-prompt` 529 ms, `memory recall --stdin-json` 850 ms, the two prefiltered
miss paths 4 to 7 ms. Per prompt (778 prompts, 7 days): wait p50 3.8 s and p95 38 s, sum p50 7.0 s and
p95 71 s; tool calls per prompt p50 10, p95 132. The tool-call hooks (`tool-pre` 151 ms, `tool` 118 ms)
dominate because they run per tool call.

## Open items {#open}

1. `ingest-gmd --as-memory` (SessionStart) exits non-zero in all 200 timed runs: the throwaway root has
   no memory dir of its own; its row shows "failed runs 200" and its median is the error path. Not a
   bug in the harness; a gap in the fixture (no memory directory staged).
2. The throwaway global store is empty, so `memory recall` and `scan-prompt` do not pay a populated global
   store's search; their figures are a floor for those two commands. The process cost (the thing the mod
   removes) is unaffected.
3. A matcher is not modelled in the per-prompt join: an entry with no `cli.log` row runs once per tool call
   (an upper bound for entries scoped to a few tools).
4. Unmeasured by the harness: `rules fire` on a prefilter HIT, a handoff point and nudge state, the
   `claude` process's own hook dispatch. The report says so.
5. `report.py` counts an intent row (`phase: start`) as not-hook, a rule of mine (RED's `#interface` is
   silent on it): the copy holds 4908 intent rows, 800 of them `source: hook` inside the window. Counting
   them would double a hook command that logs both an intent and a finished row.
