---
gmd: "0.1"
id: impl-chg-lc
title: "chg-lc: bug-488 (only a lane start is denied at the lane limit) and L580's three checks at the action"
tags: [implementation-summary, agent-limits, hooks, checks, l580, change]
metadata:
  node_type: implementation-summary
  status: complete
  kind: change
  created: 2026-12-08
---

# chg-lc {#root}

rel: implements -> [[agent-brief-chg-lc]]

kind: change

One agent, no red run (L413-L415). Branch `chg-lc`, base `7f21020c`; commits `2eb6b3b2`
(items 1, 2, 4), `df134445` (bug-488's cells), `6a3cf3a8` (item 3), `8540473f` (A1). {#lead}

## Items {#items}

1. **bug-488 (L590).** `agent_limits.Step.begin`: at `lane_runs` only a call that starts a
   lane run is denied (`_lane_reason`: the limit, `n/max`, the brief, the raise request); polls,
   reads, kills, edits and commits pass and are counted. The call's count row is read once
   (`Step._read_row`). Brief skill item 8 (2.3.2) and `docs/INTEGRATION.md` say so. Test:
   `tests/test_agent_limits.py::test_at_the_lane_limit_only_a_further_lane_start_is_denied`;
   the lane cases of three existing tests now start a lane run. The runs + 1 rule lived only in
   the lead memory `feedback_runner_lane_limit_plus_one`; the lead supersedes it at deploy.
2. **L580 (1), bug-487 prevented.** `agent_ledger.stop_check` / `background_runs`: `rmx handoff
   agent --event stop` (the SubagentStop entry) prints `{"decision": "block"}` ("Poll the run
   inside your turn") and writes no stop row while a background run the agent started runs (a
   `run_in_background` tool_use with a task id, no `<task-notification>` for it, not killed,
   not queued in the parent, not `background_tasks`-completed). An unreadable transcript allows
   the stop, counted. Test: `tests/test_agent_limits.py::test_a_teammate_cannot_stop_while_its_background_run_is_running`
   (8 cases).
3. **L580 (2) and A1.** `handoff.arm_watch`: `rmx recall-state --handoff` starts
   `scripts/utilization.py watch --interval 300 --until 7200 --store <store>` detached when the
   script exists and an open ledger agent is listed, one at a time (`agents/watch.json`); the
   section says "watch started|running, pid N, log L". On exit 3 the wrapper creates
   `agents/watch.alert`; the lead's remind entry (bash fast path plus Python) says the last
   `ALERTS:` line once and removes the marker (`watch_alert_line`). `.claude/settings.json`'s
   remind entry re-rendered by the generator (one hunk). Test:
   `tests/test_compaction_handoff.py::test_the_post_compaction_hook_arms_the_watch_itself`
   (a stand-in watch script, registered in [[test_mock_registry]]).
4. **L580 (3).** `checks._pop_rows_unchanged`: a merge or release naming `POP row <id>` /
   `POP rows a, b` fails when that row of the plan-of-plans is unchanged against the first
   parent; a list word that is no row is prose. Template `pop-in-commit` 1.1.0. Test: four new
   states of `tests/test_instruction_checks.py::test_builtin`.

{#items-body}

## Tests {#tests}

- `chg-lc-run1` at `df134445`: 72 passed (items 1, 2, 4; the two ledger stop tests).
- `chg-lc-run2` at `6a3cf3a8`: 12 passed (item 3; the agents-section and handoff tests).
- `chg-lc-run3` at `8540473f`: 40 passed, 1 skipped (A1; the remind and gate tests; the remind
  budget test; `test_repo_hooks_in_sync.py`, whose `test_installed_hooks_match_generated` skips
  outside the dev tree: the lead's merge gate runs it).

{#tests-body}

## Census {#census}

- Limit deny sites: `Step.begin` is the one deny path; the other three keys keep the stop.
- Stop producers: the SubagentStop ledger entry is the only one; the main session's Stop is
  out of scope (L580 names teammates).
- Watch arming: only the `--handoff` path passes `arm=True`; a plain recall-state and the MCP
  verb do not start processes.
- POP row reads: `builtin_pop_in_commit` alone; merge and release only.

{#census-body}

## Self-audit {#self-audit}

```
SA-1 real:     stop_check on rep-365's real transcript cut before its notification -> block
               "a background run you started is still running (Bash task b5mzhjq5b: ...)";
               on the whole transcript and two others -> (None, [])
SA-10 power:   N/A: kind change, no red run (L413-L415); each test's failing state asserts the
               new reason (lane deny text, block decision, "names POP row lc", alert line)
SA-8 handoff:  the runs + 1 memory -> the lead at 0.94.0's deploy; item 2 and A1 act only once
               the deployed rmx carries them (bug-492's class)
```

{#self-audit-body}

## A4: bsd-680's check review folded {#a4}

kind: change

Branch `fix-680`, code at `d7b17d95` (from `fc495c90`; bug-680's part merged in `4e0ab94c`).
The fold of bsd-350's review `workflow/bullshit/bsd-680-fc495c90.md` (on master): B2's states, M1 (a template whose `VERSIONS.json` rows differ
from a parent's is judged), M2 (the comment above `BUILTINS` rejoined; `rules builtin --help`
names `template-versions`), M3 (`template_versions.parse`, the one reader `load` and the
builtin call). 680-B1 (the deploy skew) is the lead's.

Lane `fix-680-a4` at `d7b17d95` (`tests/test_instruction_checks.py`,
`tests/test_hooks.py::test_template_versions`): 153 passed, 1 xfailed.

SA-10, per new `test_builtin` state, the gate it pins (mutant A dropped the first three):

- `template-versions/row-unstaged` (fails): the read at the commit, `env.new`; a work-tree read
  sees the unstaged row and passes.
- `template-versions/template-removed` (passes): `if text is not None`; without it the removed
  template's `None` reaches `problems` and the check cannot run.
- `template-versions/init-py-changed` (passes): the `.md` filter; without it the `__init__.py`
  is judged ("no semver `metadata.version`").
- `template-versions/notes-md-changed` (passes): the top-dir filter (`_TOP`).
- `template-versions/merge-bumped-without-row` (fails) / `-with-row` (passes): the merge
  route, judged over its range.
- `template-versions/versions-row-dropped` (fails): M1's row diff; before A4 it passed.

{#a4-body}

## A5: bsd-680 M4 folded {#a5}

kind: change

`c5f8994a`: a template's `VERSIONS.json` rows count as changed only when they differ from every parent's (bug-630's rule), and a new state, `template-versions/merge-unrelated-over-changed-trunk-rows`, passes. Lane `fix-680-a5` at `c5f8994a` (the 12 template-versions states of `test_builtin`): 12 passed. {#a5-body}
