---
gmd: "0.1"
id: task-24.0-hook-cost-baseline
title: "Task 24.0: the hook-cost baseline — what each generated hook command costs before and after the mod, timed around its process by one harness; a baseline, not a gate"
tags: [task, plan-24, hooks, telemetry, measurement, baseline]
metadata:
  node_type: task
  status: approved
  created: 2026-10-20
  updated: 2026-11-29
---

# Task 24.0: the hook-cost baseline {#root}

> Plan: [[plan-24-mod-transport]]
> Status: Approved by the user 2026-11-30 (L365); open items below are build-time gates. The user's answer is applied (L361: Q135 = a).
> Open: nothing. Re-specified 2026-11-29 ([[#cut]]); the r2 text (an entry module that stamps
> every `rmx` process, two 7-day windows) is at master `0044a4e3`.
> Depends on: window 2 installed (the hook set the mod replaces). Nothing waits on this task.
> Critical path (L357): no (`eval/` and a report; no `src/`).

rel: part-of -> [[plan-24-mod-transport]]
rel: part-of -> [[plan-24-mod-transport#goals-tail]]
rel: derives-from -> [[instruction-probes-2026-11-25#baseline]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#dispatcher-cost]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]
rel: related-to -> [[feedback_measure_the_path_users_run]]
rel: related-to -> [[feedback_no_raw_prompts_in_public_repo]]

## Why {#why}

Nothing in `cli.log` sees what a hook costs before refmatrix code runs: its `latency_ms` is
taken after the imports. The cost the mod removes is the process itself (interpreter start and
import, per hook, on every prompt and tool call). It decides nothing: plan-24 is built for
integration (D0). It exists so that cost is stated with a measured before and after. I1.b0
already built the instrument for the prefiltered entries, which never start `rmx` and so leave
no `cli.log` row at all: a timer around the generated command. One instrument times every
entry. {#why-lead}

## Decisions {#decisions}

| # | decision | reason |
|---|----------|--------|
| d1 | The instrument is I1.b0's: render the GENERATED command, run it by `/bin/bash -c` with a fixture envelope on stdin, 200 runs after 10 warm-ups, timed around the process, with `bash -c 'exit 0'` as the floor and the load average recorded | it runs the command a session runs; ADR 0007 `#dispatcher-cost` already calls it 24.0's instrument |
| d2 | Commands that reach the daemon run against a real test daemon on a throwaway store under a short `mkdtemp()` root | the benchmark path is the production path; never the live store |
| d3 | The per-prompt figure is computed: each command's median times how often it runs per prompt, the counts read from the hook rows `cli.log` already holds (a read-only copy, counts only) | no new field in any row, no entry-point change, no window to wait for |
| d4 | Hooks of one event run in parallel, so the wait per event is its LONGEST command; the plain sum is printed beside it as the upper bound | a sum overstates what the user waits |
| d5 | No bands | D0 removed the gate |

## Requirements {#requirements}

1. **R1, the harness.** `eval/hook_cost/harness.py` holds I1.b0's timing code, moved from
   `workflow/measurements/instruction-probes/cost/baseline.py` (which then calls it: one copy).
   It times every entry `hooks._claude_hook_block` renders for the recorded flags of
   `.claude/rmx-hooks.json`, per event, with one fixture envelope per event and matcher. {#r1}
2. **R2, the counts.** `eval/hook_cost/report.py` reads a copy of `cli.log` and prints, per
   prompt, how often each hook command ran (p50 and p95 over the prompts of the last 7 days),
   and the tool calls per prompt for the entries that leave no row. {#r2}
3. **R3, the report.** Per command: median, p95, floor, added. Per prompt: the wait (d4) and the
   sum, p50 and p95. Listed as unmeasured, each with one wall-clock timing: the hand-written
   hooks under `.claude/hooks/` and the user-global grep hooks that exist at the run. {#r3}
4. **R4, before and after.** BEFORE: one run after window 2 is installed, at mod start. AFTER:
   one run after 24.6 deploys, with `mod_guard` recorded and the marker set, so a stood-down
   entry is timed as it then runs; beside it, the mod's own cost per call from 24.2 R9's
   `wall_ms` rows (median per verb times the same counts). {#r4}
5. **R5, what is committed.** The scripts, the fixtures and
   `workflow/measurements/hook-cost-baseline.md` (GMD) with the sha, the Claude Code version,
   the machine, the load, the counts' window and both tables. Never a raw `cli.log` row or an
   argv ([[feedback_no_raw_prompts_in_public_repo]]). {#r5}

## Acceptance criteria {#acceptance}

1. **AC-1 (R1).** A planted entry whose command sleeps 50 ms is reported at a median of at
   least 50 ms, and the floor under 20 ms; the harness times every entry the render holds (a
   render with one more entry gives one more row). {#ac-1}
2. **AC-2 (R2, R3).** A synthetic `cli.log` fixture (no real argv) with two interleaved
   sessions gives exact counts, waits and sums; a row without a session is counted as
   excluded, never dropped silently. {#ac-2}
3. **AC-3 (R4, R5).** The report exists after the BEFORE run, lints clean and holds no argv;
   the AFTER section is added once 24.6 has deployed. {#ac-3}

## Tests and files {#files}

One test file for the harness and the report, under the eval tests. {#test-strategy}

| file | change |
|---|---|
| `eval/hook_cost/harness.py`, `eval/hook_cost/report.py`, fixtures | R1 to R3 |
| `workflow/measurements/instruction-probes/cost/baseline.py` | calls the harness (R1) |
| `workflow/measurements/hook-cost-baseline.md` | the result (R5) |

## Cut on 2026-11-29 {#cut}

| r2 item | why it left |
|---|---|
| `refmatrix/_entry.py`, the split into `interp_ms` / `reexec_ms` / `import_ms` (R1, R2) | it re-homes the console-script entry point and the fork-safety re-exec, which the lean 29.5 has just pinned (`cli/__main__.py`), to learn a figure that decides nothing; and it cannot see a prefiltered entry |
| `HOOK_ROW_FIELDS`, `RMX_HOOK_EVENT` / `RMX_HOOK_BLOCKING` on every invocation (R2, R3) | the mod's rows carry their own fields (24.2 R9); the harness knows each entry's event from the render |
| two windows of 7 days and 5 sessions (R9) | two harness runs; 24.6's deploy waits on nothing |
| the OBJC fork-safety prerequisite (R8) | met: `HOOK_ENV` exports it (`hooks.py`) |
| the unmeasured-hook list (R6 b) | stale: `enforce-test-to-file` is a unit now; R3 lists what exists at the run |

## Amendments {#amendments}

- **2026-12-01, L417** (red-240's spec issues): rows are attributed to a session by their `cwd` (d3 holds: no new field); a prompt runs from one `focus hook --event input` marker to the next in its cwd, and a UserPromptSubmit row goes with the nearest marker within 2 s; RED's `#interface` is the contract. {#amend-l417}

rel: amends -> [[#ac-2]]
