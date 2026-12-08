---
gmd: "0.1"
id: green-0940cf
title: "green-0940cf: GREEN of class fix 0940-CF1 (L608): a task's lane run carries the repo guards; LANE_GUARDS=0 the one opt-out"
tags: [implementation-summary, green, class-fix, lane, repo-guard, 0.94.0]
metadata:
  node_type: summary
  created: 2026-12-08
---

# green-0940cf: GREEN of 0940-CF1 {#root}

rel: implements -> [[agent-brief-green-0940cf#tests]]
rel: implements -> [[2026-12-08-pattern-merge-turns-an-unrun-test-red#class-fix]]
rel: depends-on -> [[red-0940cf#green-notes]]

kind: feature

Branch `green-0940cf`, code sha `0252af4f` on red-0940cf's `be12e982` (merged at `c5a5a9ed`).
A class fix's RED/GREEN path: red-0940cf's four tests, unchanged, pass. {#lead}

## Orient {#orient}

- Recall (`--k 5`, lanes, repo guards, instruction units): `feedback_verify_set_includes_repo_guards`
  (every verify set carries the guards; the motive under L608); `feedback_runner_lane_limit_plus_one`
  (the 5th lane run locks the agent out, so 4 were used). Nothing contrary.
- Registry, mechanism "a guard not run by the task's run": bug-416, bug-699, bug-701, 634-B2
  (the PATTERN's sightings); bug-648 (the marker text), fixed here. No row to withdraw.
  {#orient-body}

## The change {#change}

- `scripts/lane-local.sh`, `scripts/lane-mini.sh`: the guards run unless
  `[ "${LANE_GUARDS:-}" = 0 ]` (local) / run when `!= 0` (mini): unset, `1` or any other value
  runs them. The opt-out's log line 2 is red-0940cf's text, `# <lane> repo guards added: 0
  (LANE_GUARDS=0: the run opted out)`. Node-only, filtered and FULL runs are unchanged.
- The texts follow (the brief's `#rulings`): `lane-verify` 3.0.0 (major: the contract flips)
  item 2 and its description; `.claude/agents/ch-builder.local.md` and its generated
  `ch-builder-local` skill; `.claude/rmx-instructions.json`; `tests/conftest.py`'s `repo_guard`
  marker text (bug-648: its Fix line names `0252af4f`; the lead records it fixed after the merge, `fixed-is-reachable`); CLAUDE.md `#test-discipline` rule 9.
- Regeneration: the clone's `hooks.render_artifacts` under a throwaway HOME. It renders 38
  files that differ, 36 of them stamp-only (`installed_from` 0.93.2) or id churn (bug-387);
  only `ch-builder-local/SKILL.md` and `rmx-instructions.json` were kept. `check_artifacts`
  returns `ok True` at `0252af4f`, with the same text as at the base `c5a5a9ed` (diffed: only a
  worktree's "no .git directory" line differs). The `units-compile` leg exits 0. The first
  render refused `lane-verify-gate` (checklist 2,213 B over the 2,000 B inject cap); item 2 was
  cut to fit. {#change-body}

## Tests and logs {#tests}

| run | sha | log | tally |
|---|---|---|---|
| verify (guards on by default: line 2 `added: 140 by scripts/repo-guards.py`) | `0252af4f` | `green-0940cf-verify` | 1 failed, 949 passed, 1 xfailed in 847 s |

Every `tests/test_test_lanes.py` test passes (red-0940cf's four among them). The one failure is
`tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src`, `E ... src/refmatrix/handoff.py:1982:
'not yet'`: bug-701's E line, red on master, not this change. The class fix caught it on its
first task run. {#tests-body}

**Cost:** a task run of one file now takes ~14 min (140 guard tests, ~950 tests), against 21 s
for red-0940cf's guard-less run of the same file. {#cost}

## Mutation table {#mutants}

Each mutant runs `tests/test_test_lanes.py` with `LANE_GUARDS=0` (the outer run's opt-out; the
tests' helper strips `LANE_GUARDS` from its own slot env).

| mutant | sha | killing test(s) (E line) | log |
|---|---|---|---|
| M1 lane-local old opt-in back (`!= 1`) | `6d76f845` | `[task-run]` (`guard node missing from`), `test_a_task_run_fails_on_a_failing_repo_guard` (`a task run passed over a failing repo guard: exit 0`), `test_every_verify_lane_runs_the_repo_guards_by_default` (`["lane-local.sh: LANE_GUARDS test != '1' (default '')"]`): 3 failed | `green-0940cf-mut-m1` |
| M2 lane-mini old opt-in back (`= 1`) | `37f61218` | `test_every_verify_lane_runs_the_repo_guards_by_default` (`["lane-mini.sh: LANE_GUARDS test = '1' (default '')"]`): 1 failed | `green-0940cf-mut-m2` |
| M3 opt-out note removed (both lanes) | `84df963a` | `[opt-out]` (`log line 2: '# local-lane repo guards added: 0'`), the guard naming each script's missing note separately: 2 failed | `green-0940cf-mut-m3` |

All killed. The mutants were committed in a scratch worktree, which was then removed; the
branch tree is clean. {#mutants-body}

## Open items {#open}

- Asked of the lead (L562), ruled: the packaged neutral `ch-builder.md` template `#one-path`
  step 5 ("no repo-wide guard set") stays as written (project-neutral; this repo's rule is in
  the overlay and `lane-verify`); `workflow/plans/process-v2.md` `#changes` item 1 keeps its
  sentence and gains the line "L608 (2026-12-08): task runs also carry the repo guards;
  LANE_GUARDS=0 is the one opt-out."
- spec issues: none. red-0940cf's choices (the note's text, the `= 0` form) were followed.
  {#open-body}

## Self-audit {#self-audit}

```
SA-1 real:     LANE_GUARDS unset: scripts/lane-local.sh <clone> 0252af4f green-0940cf-verify
               tests/test_test_lanes.py -> line 2 "# local-lane repo guards added: 140 by
               scripts/repo-guards.py"; bug-701's guard failed the run (exit 1).
               LANE_GUARDS=0: the three mutant runs -> line 2 "# local-lane repo guards added: 0
               (LANE_GUARDS=0: the run opted out)"
SA-10 power:   red-0940cf's four tests fail at 225a130e (red-0940cf #tests); M1-M3 each fail
               them again (#mutants)
SA-8 handoff:  the two texts the rulings did not name -> ruled by the lead (#open); bug-648's
               fixed status -> the lead, after the merge
```

{#self-audit-body}
