---
gmd: "0.1"
id: hook-cost-baseline
title: "Hook-cost baseline: what each generated hook command costs, timed around its process, and how often it runs per prompt"
tags: [measurement, hooks, plan-24, baseline]
metadata:
  node_type: measurement
  updated: 2026-12-01
---

# Hook-cost baseline {#root}

rel: implements -> [[task-24.0-hook-cost-baseline]]

A baseline, not a gate (D0, d5): the cost the mod removes is the process itself, timed here by `eval/hook_cost/harness.py` around each generated command, and joined with how often the command ran per prompt in a copy of `cli.log`. Never a raw row, an argv value or a cwd. {#why}

## BEFORE {#before}

- sha: 8d17053a22dca3c8d02ef648ab663a9f7d43b67a
- Claude Code: 2.1.333 (Claude Code)
- machine: arm64 Darwin 24.6.0, 16 cpus
- load: 4.71, 5.36, 6.28
- window: 7 days to 2026-12-01T03:34:03 (the counts' window; one copy of `cli.log`)
- runs: 200 per command after 10 warm-ups discarded; floor = `bash -c 'exit 0'` timed the same way, median 2.24 ms, p95 2.65 ms; commands ran against a daemon of a throwaway store
- prompts counted: 778; rows read 252122, counted 65641

### Per command {#per-command}

Timed around the process, one fixture envelope per event and matcher. `key` is the `cli.log` key its rows land under (none: the entry leaves no row of its own, or only on a hit). Added = median minus the floor (below zero: under the floor's own noise).

| # | event | matcher | key | median ms | p95 ms | floor ms | added ms | failed runs | runs per prompt p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit | - | 3.83 | 7.17 | 2.24 | 1.59 | 0 | - |
| 2 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__refmatrix__.* | focus hook --event tool | 117.92 | 144.47 | 2.24 | 115.68 | 0 | 10 / 130 |
| 3 | PostToolUse | Read | - | 2.23 | 2.49 | 2.24 | -0.01 | 0 | - |
| 4 | PostToolUse | - | - | 105.38 | 126.97 | 2.24 | 103.14 | 0 | - |
| 5 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit | - | 40.64 | 55.09 | 2.24 | 38.4 | 0 | - |
| 6 | PostToolUse | Bash | - | 3.68 | 4.69 | 2.24 | 1.44 | 0 | - |
| 7 | PostToolUse | Agent | handoff agent --event launch | 111.59 | 141.08 | 2.24 | 109.35 | 0 | 0 / 0 |
| 8 | Stop | - | sync --flush-queue | 128.81 | 152.38 | 2.24 | 126.57 | 0 | 1 / 14 |
| 9 | Stop | - | focus hook --event say | 107.95 | 125.15 | 2.24 | 105.71 | 0 | 1 / 7 |
| 10 | Stop | - | focus summarize --promote | 146.27 | 162.9 | 2.24 | 144.03 | 0 | 1 / 6 |
| 11 | SubagentStop | - | sync --flush-queue | 122.59 | 136.45 | 2.24 | 120.35 | 0 | 1 / 14 |
| 12 | SubagentStop | - | handoff agent --event stop | 109.56 | 119.03 | 2.24 | 107.32 | 0 | 0 / 1 |
| 13 | SessionStart | startup\|resume | primer --out | 121.7 | 131.17 | 2.24 | 119.46 | 0 | 0 / 0 |
| 14 | SessionStart | startup\|resume | sync --flush-queue | 125.11 | 137.41 | 2.24 | 122.87 | 0 | 1 / 14 |
| 15 | SessionStart | startup\|resume\|clear\|compact | focus hook --event session-start | 130.31 | 139.79 | 2.24 | 128.07 | 0 | 0 / 0 |
| 16 | SessionStart | startup | memory recall --session-start | 166.99 | 177.08 | 2.24 | 164.75 | 0 | 0 / 0 |
| 17 | SessionStart | startup\|resume\|clear | ingest-gmd --as-memory | 105.82 | 113.93 | 2.24 | 103.58 | 200 | 0 / 0 |
| 18 | SessionStart | compact\|clear\|resume | recall-state --handoff | 306.97 | 334.35 | 2.24 | 304.73 | 0 | 0 / 0 |
| 19 | SessionStart | startup\|resume\|clear | - | 1224.97 | 1320.74 | 2.24 | 1222.73 | 0 | - |
| 20 | SessionStart | compact\|clear | focus hook --event compact-marker | 106.51 | 115.43 | 2.24 | 104.27 | 0 | 0 / 0 |
| 21 | SessionStart | - | - | 131.44 | 142.15 | 2.24 | 129.2 | 0 | - |
| 22 | UserPromptSubmit | - | scan-prompt --composite-every | 528.74 | 596.86 | 2.24 | 526.5 | 0 | 1 / 1 |
| 23 | UserPromptSubmit | - | focus hook --event input | 124.59 | 136.55 | 2.24 | 122.35 | 0 | 1 / 1 |
| 24 | UserPromptSubmit | - | - | 3.65 | 4.08 | 2.24 | 1.41 | 0 | - |
| 25 | UserPromptSubmit | - | - | 111.87 | 120.26 | 2.24 | 109.63 | 0 | - |
| 26 | UserPromptSubmit | - | memory recall --stdin-json | 850.38 | 1013.36 | 2.24 | 848.14 | 0 | 1 / 1 |
| 27 | PreToolUse | Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__refmatrix__.* | focus hook --event tool-pre | 150.66 | 255.13 | 2.24 | 148.42 | 0 | 10 / 132 |
| 28 | PreToolUse | - | - | 6.97 | 8.02 | 2.24 | 4.73 | 0 | - |
| 29 | PreToolUse | Bash | - | 41.25 | 64.95 | 2.24 | 39.01 | 0 | - |
| 30 | PreToolUse | Bash | - | 12.28 | 14.58 | 2.24 | 10.04 | 0 | - |
| 31 | PreToolUse | - | - | 3.94 | 4.3 | 2.24 | 1.7 | 0 | - |
| 32 | PreCompact | - | save-state --precompact | 267.92 | 436.73 | 2.24 | 265.68 | 0 | 0 / 0 |
| 33 | PreCompact | - | focus hook --event compact-marker | 123.88 | 184.56 | 2.24 | 121.64 | 0 | 0 / 0 |
| 34 | InstructionsLoaded | - | rules loaded | 133.58 | 207.8 | 2.24 | 131.34 | 0 | 0 / 0 |

### Per prompt {#per-prompt}

Each entry's median times its runs in the prompt. The wait is the sum over events of the event's longest command (hooks of one event run in parallel, d4); the sum adds every command (the upper bound). A matcher is not modelled: an entry with no row runs once per tool call.

| stat | wait ms | sum ms | tool calls per prompt |
|---|---|---|---|
| p50 | 3801.78 | 7035.84 | 10 |
| p95 | 38355.4 | 70972.1 | 132 |

### Unmeasured {#unmeasured}

Hooks that are not rendered by the generator, each with one wall-clock timing (not a distribution):

- grep-rewrite-guard.sh: 39.4 ms
- grep-tool-teach.sh: 56.72 ms

Logged commands with no timing of their own (their cost is in the entry that starts them, or they are not hook commands the generator renders): `rules builtin fixed-is-reachable`, `rules builtin handoff-ac`, `rules builtin never-red`, `rules builtin open-findings`, `rules builtin pop-in-commit`, `rules builtin registry-row`, `rules builtin seen-failing`, `rules builtin self-audit-section`.

### Excluded rows {#excluded}

Every non-blank line of the log copy is counted once: counted or under one of these.

- no cwd: 0
- unparseable: 0
- outside window: 130197
- before first prompt: 30
- not hook: 55241
- no prompt cwd: 1013

- Excluded, no prompt marker: 37 cwds, 1013 rows, 109 tool-pre calls (an agent's clone runs hooks and has no prompt).
- Limitation: two sessions at once in the same cwd merge into one stream of prompts; their rows are attributed by time alone.
- Fixture: one fresh session per command (no gate or nudge state from an earlier entry); the instruction dispatcher's compiled table and prefilter are a read-only copy of the project's, and the fixture tool call matches no prefilter pattern, so a `rules fire` entry is timed on the miss path most calls take; a session's own state files (a handoff point, a nudge marker) are absent.
- Limitation: counts come from `cli.log`, which a prefiltered entry that never starts `rmx` leaves no row in; those entries are timed by the harness and counted once per prompt or tool call.
