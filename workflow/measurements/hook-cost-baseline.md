---
gmd: "0.1"
id: hook-cost-baseline
title: "Hook-cost baseline: what each generated hook command costs, timed around its process, and how often it runs per prompt"
tags: [measurement, hooks, plan-24, baseline]
metadata:
  node_type: measurement
  updated: 2026-12-07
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

## AFTER {#after}

R4's AFTER run on the deployed 0.93.0 (bug-607): the same harness, the render `install-hooks` writes today (the recorded `mod_guard`), with the mod's marker fresh before every run, so a stood-down entry is timed the way it runs in a session with the mod. Beside it, the mod's own cost per call from the `source: mod` rows (24.2 R9) of the same `cli.log` copy. Both are joined to `#before`'s counts (the same 7-day window, re-read from the new copy), so the per-prompt change is the cost per call alone. Driver: `eval/hook_cost/after.py`. {#after-lead}

rel: depends-on -> [[#before]]

- sha: 9ffbb51504a8d33cf1ddb5c5ba8290bef834efef
- Claude Code: 2.1.337 (Claude Code)
- machine: arm64 Darwin 24.6.0, 16 cpus
- load: 3.72, 3.87, 3.98 (at the end of the timing; at the start 2.79, 3.34, 3.81; timed 11:12 to 11:25 local)
- window: 7 days to 2026-12-01T03:34:03 (`#before`'s counts window), re-read from a copy of `cli.log` taken 2026-12-07T11:10:29; the mod's rows from 2026-12-06T16:23:00 (0.92.0's deploy) to the copy
- runs: 200 per command after 10 warm-ups discarded; floor = `bash -c 'exit 0'`, median 2.15 ms, p95 2.56 ms; commands ran against a daemon of a throwaway store
- mod_guard: prompt, tool, stop, rules; marker: `RMX_MOD_LIVE` set to the current epoch second before every run (outside the timed span), `RMX_MOD_EVENTS` = the recorded classes
- prompts counted: 778; rows read 307224, counted 66077

### Per command, before and after {#after-per-command}

`key` is the entry's key with its stand-down prefix removed: the rows it left before the guard, so it joins the same counts. `stood down`: the class whose guard now fronts it (`agent-check`: 0930-B1's stand-down). `before` is `#before`'s median for the same event and key (`new`: not in that render). Change = after minus before.

| # | event | matcher | key | stood down | before ms | after median ms | after p95 ms | added ms | change ms | failed runs | runs per prompt p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit | - | tool | 3.83 | 3.98 | 4.46 | 1.83 | 0.15 | 0 | - |
| 2 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__rmx__.* | focus hook --event tool | tool | 117.92 | 3.92 | 4.35 | 1.77 | -114 | 0 | 10 / 130 |
| 3 | PostToolUse | Read | - | - | 2.23 | 2.01 | 2.26 | -0.14 | -0.22 | 0 | - |
| 4 | PostToolUse | - | - | - | 105.38 | 118.69 | 123.1 | 116.54 | 13.31 | 0 | - |
| 5 | PostToolUse | Edit\|Write\|MultiEdit\|NotebookEdit | - | - | 40.64 | 45.37 | 54.11 | 43.22 | 4.73 | 0 | - |
| 6 | PostToolUse | Bash | - | rules | 3.68 | 4.61 | 5.36 | 2.46 | 0.93 | 0 | - |
| 7 | PostToolUse | Agent | handoff agent --event launch | - | 111.59 | 115.44 | 123.03 | 113.29 | 3.85 | 0 | 0 / 0 |
| 8 | Stop | - | sync --flush-queue | stop | 128.81 | 3.73 | 4.12 | 1.58 | -125.08 | 0 | 1 / 14 |
| 9 | Stop | - | focus hook --event say | stop | 107.95 | 3.82 | 4.94 | 1.67 | -104.13 | 0 | 1 / 7 |
| 10 | Stop | - | focus summarize --promote | stop | 146.27 | 3.76 | 4.22 | 1.61 | -142.51 | 0 | 1 / 7 |
| 11 | SubagentStop | - | sync --flush-queue | stop | 122.59 | 3.75 | 3.95 | 1.6 | -118.84 | 0 | 1 / 14 |
| 12 | SubagentStop | - | handoff agent --event stop | - | 109.56 | 115.6 | 123.89 | 113.45 | 6.04 | 0 | 0 / 1 |
| 13 | SessionStart | startup\|resume | primer --out | - | 121.7 | 135.82 | 141.01 | 133.67 | 14.12 | 0 | 0 / 0 |
| 14 | SessionStart | startup\|resume | sync --flush-queue | - | 125.11 | 153.04 | 163.79 | 150.89 | 27.93 | 0 | 1 / 14 |
| 15 | SessionStart | startup\|resume\|clear\|compact | focus hook --event session-start | - | 130.31 | 136.45 | 144.25 | 134.3 | 6.14 | 0 | 0 / 0 |
| 16 | SessionStart | startup | memory recall --session-start | - | 166.99 | 185.02 | 207.33 | 182.87 | 18.03 | 0 | 0 / 0 |
| 17 | SessionStart | startup\|resume\|clear | ingest-gmd --as-memory | - | 105.82 | 122.88 | 137.45 | 120.73 | 17.06 | 200 | 0 / 0 |
| 18 | SessionStart | compact\|clear\|resume | recall-state --handoff | - | 306.97 | 345.12 | 392.04 | 342.97 | 38.15 | 0 | 0 / 0 |
| 19 | SessionStart | startup\|resume\|clear | - | - | 1224.97 | 1358.84 | 1455.7 | 1356.69 | 133.87 | 0 | - |
| 20 | SessionStart | compact\|clear | focus hook --event compact-marker | - | 106.51 | 111.47 | 118.62 | 109.32 | 4.96 | 0 | 0 / 0 |
| 21 | SessionStart | - | - | - | 131.44 | 119.94 | 126.17 | 117.79 | -11.5 | 0 | - |
| 22 | UserPromptSubmit | - | scan-prompt --composite-every | prompt | 528.74 | 3.83 | 4.11 | 1.68 | -524.91 | 0 | 1 / 1 |
| 23 | UserPromptSubmit | - | focus hook --event input | prompt | 124.59 | 3.76 | 3.89 | 1.61 | -120.83 | 0 | 1 / 1 |
| 24 | UserPromptSubmit | - | - | - | 3.65 | 3.56 | 3.66 | 1.41 | -0.09 | 0 | - |
| 25 | UserPromptSubmit | - | - | - | 111.87 | 113.71 | 118.17 | 111.56 | 1.84 | 0 | - |
| 26 | UserPromptSubmit | - | memory recall --stdin-json | prompt | 850.38 | 3.73 | 4.01 | 1.58 | -846.65 | 0 | 1 / 1 |
| 27 | PreToolUse | Edit\|Write\|MultiEdit\|NotebookEdit\|Read\|Bash\|Grep\|Glob\|Agent\|SendMessage\|mcp__rmx__.* | focus hook --event tool-pre | tool | 150.66 | 3.75 | 3.87 | 1.6 | -146.91 | 0 | 10 / 132 |
| 28 | PreToolUse | - | - | - | 6.97 | 3.58 | 4.1 | 1.43 | -3.39 | 0 | - |
| 29 | PreToolUse | Bash | - | - | 41.25 | 40.33 | 43.56 | 38.18 | -0.92 | 0 | - |
| 30 | PreToolUse | Bash | - | - | 12.28 | 12.75 | 13.49 | 10.6 | 0.47 | 0 | - |
| 31 | PreToolUse | - | - | rules | 3.94 | 3.92 | 4.22 | 1.77 | -0.02 | 0 | - |
| 32 | PreToolUse | Agent | handoff agent --event check | agent-check | new | 3.75 | 3.94 | 1.6 | - | 0 | - |
| 33 | PreCompact | - | save-state --precompact | - | 267.92 | 227.55 | 244.69 | 225.4 | -40.37 | 0 | 0 / 0 |
| 34 | PreCompact | - | focus hook --event compact-marker | - | 123.88 | 117.61 | 123.57 | 115.46 | -6.27 | 0 | 0 / 0 |
| 35 | InstructionsLoaded | - | rules loaded | - | 133.58 | 124.47 | 131.67 | 122.32 | -9.11 | 0 | 0 / 0 |

### The mod's cost per call {#after-mod}

`wall_ms` of the `source: mod` rows with status 200, 2026-12-06T16:27:13 to 2026-12-07T11:10:29 (18.72 h): the daemon's time from the request to the answer, which is what a call costs the store; the engine's side of the socket is not in a row. A row names its verb only, so one verb's median covers every key it serves. 0.93.0's own rows are shown beside (the mod's version header).

| verb | serves | rows | median ms | p95 ms | 0.93.0 rows / median ms | not 200 | calls per hour |
|---|---|---|---|---|---|---|---|
| rmx_context | none (not a hook's work) | 5 | 899 | 5369 | 1 / 899 | 1 | 0.3 |
| rmx_curator | `curator status` | 88 | 37 | 1212 | 10 / 30 | 0 | 4.7 |
| rmx_focus | `focus summarize --promote` | 91 | 3291 | 7077 | 9 / 7076 | 0 | 4.9 |
| rmx_focus_observe | `focus hook --event input`, `focus hook --event tool-pre`, `focus hook --event tool`, `focus hook --event say` | 5172 | 4 | 399 | 623 / 4 | 25 | 276.3 |
| rmx_job | none (not a hook's work) | 83 | 7018 | 7075 | 7 / 7074 | 0 | 4.4 |
| rmx_memory_recall | `memory recall --stdin-json` | 82 | 2083 | 4676 | 6 / 2081.5 | 32 | 4.4 |
| rmx_rules_fire | `rules fire --event PreToolUse`, `rules fire --event PostToolUse` | 3337 | 15 | 1949 | 408 / 13 | 0 | 178.2 |
| rmx_scan_prompt | `scan-prompt --composite-every` | 88 | 1 | 5 | 10 / 1 | 0 | 4.7 |
| rmx_store_identity | none (not a hook's work) | 2503 | 178 | 232 | 277 / 158 | 0 | 133.7 |
| rmx_sync | `sync --flush-queue`, the edit enqueue | 324 | 1 | 3 | 30 / 1 | 0 | 17.3 |

The same keys' work on the live store before the mod: the `latency_ms` of their shell rows in the counts window (taken after the imports, so it is the work, not the process). The mod's `wall_ms` is that work's in-daemon twin; the harness rows above time the process around a throwaway store, whose recall and summarize have little to do.

| key | verb | shell rows | shell latency median ms | p95 ms | mod median ms |
|---|---|---|---|---|---|
| focus hook --event input | rmx_focus_observe | 778 | 26 | 46 | 4 |
| scan-prompt --composite-every | rmx_scan_prompt | 764 | 4892 | 11247 | 1 |
| curator status | rmx_curator | 766 | 27 | 42 | 37 |
| memory recall --stdin-json | rmx_memory_recall | 774 | 2872 | 5082 | 2083 |
| focus hook --event tool-pre | rmx_focus_observe | 24545 | 2 | 31 | 4 |
| focus hook --event tool | rmx_focus_observe | 24108 | 6 | 59 | 4 |
| sync --flush-queue | rmx_sync | 2668 | 17 | 35 | 1 |
| focus hook --event say | rmx_focus_observe | 1265 | 44 | 107 | 4 |
| focus summarize --promote | rmx_focus | 1264 | 157.5 | 7009 | 3291 |
| rules fire --event PreToolUse | rmx_rules_fire | 5807 | 20 | 26 | 15 |
| rules fire --event PostToolUse | rmx_rules_fire | 2189 | 24 | 2621 | 15 |

Not 200, by verb and status: rmx_context 503 x1, rmx_focus_observe 422 x25, rmx_memory_recall 503 x32. The prompt's recall (`rmx_memory_recall` on UserPromptSubmit), not 200 of all, by the mod's version: 0.92.0 17 of 78, 0.93.0 7 of 10.

### Per prompt, before and after {#after-per-prompt}

`#before`'s rule (d4): per prompt each entry's median times its runs, an event's wait is its longest entry, the sum adds them all. `before` is recomputed from `#before`'s medians on the re-read counts (it equals `#before`'s table when the counts are the same). `shell` is the AFTER entries; `mod` joins each moved key's verb median to that key's counts (a rules hit is a `rules fire` row; the edit enqueue runs once per tool call, as its shell entry is counted); `total` joins both.

| stat | before wait ms | after shell wait ms | mod wait ms | after total wait ms | before sum ms | after total sum ms |
|---|---|---|---|---|---|---|
| p50 | 3801.78 | 1711.37 | 5447.5 | 6805.18 | 7035.84 | 8008.09 |
| p95 | 38355.4 | 21156.6 | 25784 | 43310.5 | 70972.1 | 55316.1 |

The process against the live work, per prompt, by the same rule. `process` is the harness (throwaway store) before and after; `live work` is the moved keys' shell `latency_ms` before and the same keys' mod `wall_ms` after (the edit enqueue has no shell row and is left out of both).

| stat | process before wait ms | process after wait ms | live work before wait ms | live work after (mod) wait ms | live work before sum ms | live work after (mod) sum ms |
|---|---|---|---|---|---|---|
| p50 | 3801.78 | 1711.37 | 5216.25 | 5447.5 | 8223.25 | 5501 |
| p95 | 38355.4 | 21156.6 | 8274 | 25784 | 12270.5 | 25870 |

### Method notes and limits {#after-limits}

- Counts: 778 prompts, rows counted 66077 (`#before`: 65641 from its copy). `#before`'s per-prompt figures recomputed from its medians on these counts: equal to its table.
- Runs per prompt that differ from `#before`'s column (the extra rows' keys): `focus summarize --promote` 1 / 6 -> 1 / 7.
- Excluded rows: no cwd 0, unparseable 11833, outside window 169992, before first prompt 30, not hook 58249, no prompt cwd 1043. The unparseable rows are the mod's (11833 `source: mod` rows in the copy carry no argv); they are read by the mod's table instead.
- The stood-down shell entries leave no row (they exit before `rmx` starts); they are joined by the key their rows had before the guard. Every per-prompt figure uses `#before`'s window, so no stood-down count is read from after the mod.
- `rmx_scan_prompt` is the paused path: the global `scan-prompt` switch has been off since 2026-12-02T10:20Z (L423 (1), `~/.refmatrix/switches/flips.jsonl`), after `#before`'s window and before the mod, so its rows are not a scan's cost, and `scan-prompt --composite-every`'s live-work row is the scan when it was on.
- `rmx_focus` serves the turn-end `summarize --promote` and the health tick's `subject` and `context`; a row names no action, so its median (3291 ms, n 91; 0.93.0: 7076 ms, n 9) is the mix. The shell's own summarize had the same ~7 s tail at p95 (the live-work table); the rendered command's `--timeout` is 8 s.
- What the AFTER shell wait still holds: the entries no class moves, on the events that run per prompt or per tool call: #4 PostToolUse `handoff nudge` 118.69 ms per tool call, #5 PostToolUse `-` 45.37 ms per tool call, #7 PostToolUse `handoff agent --event launch` 115.44 ms per row, #25 UserPromptSubmit `handoff nudge` 113.71 ms per prompt, #29 PreToolUse `-` 40.33 ms per tool call, #30 PreToolUse `-` 12.75 ms per tool call. The fixture has no nudge marker or handoff point, so a `handoff` entry may take a longer path here than in a session (`#before`'s fixture note).
- Calls joined to no key: `rmx_store_identity` (the health tick), `rmx_job` (a poll on a submitted job, a wait of up to 20 s each), `rmx_context` (an agent's tool). Their rate and daemon time per hour are in the mod's table (`calls per hour`; rmx_store_identity 24.2 s of daemon wall per hour, rmx_job 17.4 s of daemon wall per hour).
- 6236 of the 11831 mod rows in range are a subagent's calls (they carry an agent id). `#before`'s counts excluded a subagent's hook rows (its clone has no prompt marker), so neither side's per-prompt figure holds them.
- `wall_ms` is the daemon's side of a call; the mod's side (the socket round trip and the JSON) is in no row and is not here.
- The harness runs against a throwaway store, as `#before` did: its process figures are comparable before and after; its recall and summarize work is not the live store's (the live-work table is).
