---
gmd: "0.1"
id: agent-brief-red-cf1
title: "Brief: red-cf1 (ch-builder, Sonnet): CF1's RED tests (POP row 1p, class fix 0904-CF1)"
tags: [agent-brief, red, class-fix, hooks, silent-failure]
metadata:
  node_type: brief
  created: 2026-12-02
---

# red-cf1: CF1, RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are red-cf1, `ch-builder` in the **RED** role for a **class fix** (POP row 1p; L429, L456,
L458): you write the spec's RED tests; a separate GREEN makes them pass and never changes them.
**You write no `src/` code.** {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-red-cf1`, branch `red-cf1`, base master (the
  dispatch names the sha). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/task-cf1-hook-report-surface.md` whole (D1-D6, `#red`
  R1-R6, `#mutants`, `#files`); L429, L445, L456, L458 in `workflow/ledgers/rulings.md` (L458:
  every stderr line is recorded, noise included; bug-528 is fixed inside CF1 under R4; the
  verb-host path is out); bug-497 and bug-528 in `workflow/bug_registry.md`; the helpers the
  spec names (`tests/task21_1_support.py` `generated_cmd`, `run_hook_bytes`;
  `instruction_units_support.session_report`; `_SAID_ONCE_CASES` in `tests/test_hook_wiring.py`).
- **Write:** R1-R6 as the `#red` table names them: new `tests/test_hook_reports.py`, cases added
  to `tests/test_hook_wiring.py` and `tests/test_memory_index.py`. Each goes through the entry
  point the table names (the generated hook command with its redirect, the SessionStart entry,
  `rmx telemetry --context`, `rmx memory index --check`), on stores under a short `mkdtemp()`
  root, real states only (a corrupt focus graph is a corrupt file, not a patch). R2 is a guard
  and passes at HEAD; R5 plants its must-fail cases. Existing tests stay green unchanged.
- **R1's recall case:** pick an exit-0 warning state you can show at HEAD and name it.
- **Spec against master (L165):** an AC master already meets, a changed name, or a test that
  cannot fail is a spec issue for the lead, one line each, not a test to bend.
- **Seen failing:** run your tests once at your committed sha on a lane
  (`scripts/lane-mini.sh` or `scripts/lane-local.sh`), in the foreground (Bash timeout 600000),
  never `run_in_background` (bug-487); each fails for the reason its E column names.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-cf1-red-notes.md`: each
  test's FULL node id, its R row and its E line; the spec issues. Report as text.
- **Hard rules:** read-only against every live store and the live memory dir (`scripts/rmx-master`,
  read-only MCP tools); no filesystem search from `/`; never export `REFMATRIX_ROOT`; commit any
  edit before switching branches. bug-526: take any caller list from `rg -n`, not from rmx.
- **Orient first:** a memory recall on hook failures, stderr and SessionStart reports; context
  lookups on `instructions.py` (`failure_report`, `_said_rows`, `FAILURE_KINDS`), `hooks.py`
  (`_counted`, `_add_failure_report_entry`), `memory_index.py` (`_map_findings`,
  `check_classes`); a registry search on the `silent-failure` family; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=400 commits=30 lane_runs=5 active_min=120

## Amendments {#amendments}

- 2026-12-02 (L460): amend R5 to D6 as written: every `rmx` command a rendered UserPromptSubmit entry runs is counted, REPORTED or exempt, masked or not. `handoff remind` is REPORTED (the spec's D2 tuple now names it), so it is not on the exempt list and R5 fails on it until GREEN marks it. Commit the amendment, run R5 once (it still fails with the ModuleNotFoundError at base), add the E line to your notes, and report. Spec issues 2 and 3 are bug-532 and bug-533, outside CF1; 4-7 are accepted as you wrote them.

- 2026-12-03 (L462): green-cf1 found R2's "healthy" store is not healthy, and three existing `tests/test_memory_index.py` tests encode what D5 changes. (1) Move R2 to a store with no bug-325 cycle pair and a served global store (no `global rows omitted` line), so it again proves a healthy call records nothing; it must still pass at base. (2) Edit `test_save_state_writes_the_index_from_the_daemons_graph`, `test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer]` and `test_the_daemon_down_bridge_renders_from_its_own_stores_graph`: each still fails on any other `- index note:` line, and either its fixture carries a feedback class map (preferred, if cheap) or it accepts exactly the missing-map finding. Run them at your commit against green-cf1's branch (`/Volumes/littlebig/refmatrix-green-cf1`, fetch `green-cf1`) to show they pass there, and against base to show R2 still passes. Report the sha.

limits: lane_runs=8
