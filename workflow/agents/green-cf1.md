---
gmd: "0.1"
id: agent-brief-green-cf1
title: "Brief: green-cf1 (ch-builder, Sonnet): CF1's GREEN (POP row 1p, class fix 0904-CF1)"
tags: [agent-brief, green, class-fix, hooks, silent-failure]
metadata:
  node_type: brief
  created: 2026-12-03
---

# green-cf1: CF1, GREEN {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-cf1, `ch-builder` in the **GREEN** role for a **class fix** (POP row 1p; L429,
L456, L458, L460): make red-cf1's tests pass. **Never change a test RED wrote.** An existing test
that encodes behaviour the spec changes is the lead's to edit: send the test, its E line and the
requirement, and go on. Your summary declares `kind: class fix GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-cf1`, branch `green-cf1`: red-cf1's tests
  (`a090d0e7`, master merged); the dispatch names the sha. Lane group B, at most 2 runs at a
  time, never slot 7.
- **Read:** the approved spec `workflow/plans/task-cf1-hook-report-surface.md` whole (D1-D6,
  `#red`, `#mutants`, `#files`); L458 and L460 in `workflow/ledgers/rulings.md` (every stderr line
  of the REPORTED commands is recorded, noise included; bug-528 is yours under R4; `REPORTED`
  is `scan-prompt`, `memory recall`, `handoff remind`; the verb-host path is out); RED's notes
  `workflow/implementation_summaries/task-cf1-red-notes.md`; bug-497, bug-528.
- **Build:** the spec's `#files`: new `src/refmatrix/hook_reports.py`; the decorator on the three
  commands; `instructions.py` (`FAILURE_KINDS`, `failure_report`, `_said_rows`); `hooks.py`
  (`_add_failure_report_entry`); `telemetry.py`; `memory_index.py` (`_map_findings`,
  `check_classes`); `switches.py` docstring. No ADR (the lead's), no plan edit. bug-532 and
  bug-533 are not yours.
- **Mutants:** the spec's `#mutants` list, per the `mutation-loop` skill (commit first, one
  `src` mutation at a time, the killing test's file under a timeout, restore in its own command,
  clear `__pycache__`), each in your summary's table.
- **The noise run (spec `#mutants`):** run the three commands once as hooks with a few real-shaped
  prompts against a store COPY under a short `mkdtemp()` root (copy the dev tree's
  `.refmatrix/catalog.read.duckdb`, `active` and what a read needs; `REFMATRIX_ROOT` set on that
  one command only, pointing at the copy), and name every line recorded. Never the live
  `.refmatrix/`; if a copy cannot serve the commands, say so and skip it.
- **Run:** RED's tests and the tests of every file you touch, at your committed sha, on a lane,
  in the foreground (Bash timeout 600000), never `run_in_background` (bug-487). Re-run only what a
  change touched. Tallies from the log's verdict line; failures compared by E line.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-cf1-hook-report-surface.md`
  (what changed, each R row with its test and tally, the mutants killed, the noise lines, the
  self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`,
  read-only MCP tools); no filesystem search from `/`; stores under a short `mkdtemp()` root;
  never export `REFMATRIX_ROOT`; commit any edit before switching branches. bug-526: take any
  caller list from `rg -n`, not from rmx.
- **Orient first:** a memory recall on hook failures, SessionStart reports and stderr; context
  lookups on `instructions.py`, `hooks.py` (`_counted`), `cli/scan_cmds.py`,
  `cli/memory_cmds.py`, `cli/state_cmds.py`, `memory_index.py`; a registry search on the
  `silent-failure` family; name what you found.
- **Time box:** 240 active minutes; report when done or blocked.

limits: tool_calls=500 commits=40 lane_runs=12 active_min=240

## Amendments {#amendments}
