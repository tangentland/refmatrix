---
gmd: "0.1"
id: red-0940cf
title: "red-0940cf: RED of class fix 0940-CF1 (L608): a task's lane run carries the repo guards by default"
tags: [implementation-summary, red, class-fix, lane, repo-guard, 0.94.0]
metadata:
  node_type: summary
  created: 2026-12-08
---

# red-0940cf: RED of 0940-CF1 {#root}

rel: implements -> [[agent-brief-red-0940cf#tests]]
rel: implements -> [[2026-12-08-pattern-merge-turns-an-unrun-test-red#class-fix]]

Branch `red-0940cf`, RED sha `225a130e` (tests only, `tests/test_test_lanes.py`). Lane log
`workflow/review-output/red-0940cf-red.log` (local lane, slot rmxtest4): **4 failed, 27
passed**, the 4 below, each for the reason it names. {#lead}

## Orient {#orient}

- Recall (`--k 5`): `feedback_verify_set_includes_repo_guards` (every verify set carries the
  guards; the motive under L608). Nothing contrary.
- Context on `lane-local.sh`: 29.4d's FULL runner mode history; nothing on the guard default.
- Registry, mechanism "a guard not run by the task's run": bug-416, bug-699, bug-701 (the
  PATTERN's sightings) and bug-648 (`tests/conftest.py`'s `repo_guard` marker text describes
  the lane's guard behaviour; a sibling text GREEN may touch). No row to withdraw. {#orient-body}

## Tests and E lines at 225a130e {#tests}

| test | AC (brief `#tests`) | E line at `225a130e` |
|---|---|---|
| `tests/test_test_lanes.py::test_a_slot_run_carries_every_marked_repo_guard[task-run]` | `LANE_GUARDS` unset: the guard is added, line 2 `# local-lane repo guards added: 1 by scripts/repo-guards.py`, `2 passed` (this case replaces the old "task run adds 0") | `E AssertionError: guard node missing from: <slot command running only tests/test_trivial.py, line 2 "added: 0 (a task run: LANE_GUARDS=1 adds them)">` |
| `tests/test_test_lanes.py::test_a_slot_run_carries_every_marked_repo_guard[opt-out]` | `LANE_GUARDS=0`: no guard, line 2 `# local-lane repo guards added: 0 (LANE_GUARDS=0: the run opted out)` | `E AssertionError: log line 2: '# local-lane repo guards added: 0 (a task run: LANE_GUARDS=1 adds them)', want '# local-lane repo guards added: 0 (LANE_GUARDS=0: the run opted out)'` |
| `tests/test_test_lanes.py::test_a_task_run_fails_on_a_failing_repo_guard` | a planted failing `repo_guard` test fails a task run (`LANE_GUARDS` unset), line 2 names 1 guard, the log names `FAILED tests/test_guard_fail.py::test_guard_fails`, `exit 1` | `E AssertionError: a task run passed over a failing repo guard: exit 0, line 2 '# local-lane repo guards added: 0 (a task run: LANE_GUARDS=1 adds them)'` |
| `tests/test_test_lanes.py::test_every_verify_lane_runs_the_repo_guards_by_default` (`repo_guard`) | `lane-mini.sh` makes the same default: both scripts' `LANE_GUARDS` tests compare only with `0`, none defaults to `0`, and both carry the opt-out note; planted must-fail copies (old `= 1` / `!= 1` opt-in added, every test removed, note removed) each fire | `E AssertionError: verify lanes that do not run the repo guards by default (LANE_GUARDS=0 the one opt-out): ["lane-local.sh: LANE_GUARDS test != '1' (default '')", "lane-local.sh: no line-2 opt-out note ' (LANE_GUARDS=0: the run opted out)'", "lane-mini.sh: LANE_GUARDS test = '1' (default '')", "lane-mini.sh: no line-2 opt-out note ' (LANE_GUARDS=0: the run opted out)'"]` |

{#tests-body}

## Notes for GREEN {#green-notes}

- The opt-out note is one text both lanes print after `repo guards added: 0`:
  ` (LANE_GUARDS=0: the run opted out)` (`_OPT_OUT_NOTE`). The ruling names no wording; RED
  chose it.
- The guard reads `[ ... ]` tests of `LANE_GUARDS` (`_LANE_GUARDS_TEST`): write the opt-out as
  `[ "${LANE_GUARDS:-}" = 0 ]` (or `!= 0`), not a `case`, and compare with no other value.
- Unchanged and still green: `LANE_GUARDS=1` cases, node-only, filtered, FULL, the unlistable
  refusal.
- Not pinned by RED (a gap GREEN or the lead decides): the instruction texts that still state
  the old opt-in (`.claude/skills/lane-verify/SKILL.md` item 2, `.claude/agents/ch-builder.local.md`
  and its generated `ch-builder-local` skill, `.claude/rmx-instructions.json`, the
  `tests/conftest.py` marker text of bug-648); and a `LANE_GUARDS` value other than unset, `0`
  or `1`. {#green-notes-body}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/lane-local.sh <clone> 225a130e red-0940cf-red tests/test_test_lanes.py
               -> log line 2 "# local-lane repo guards added: 0 (a task run: LANE_GUARDS=1 adds
               them)": today's task run adds no guard, the defect the tests name; 4 failed, 27 passed
SA-10 power:   the four tests above fail at 225a130e with the E lines in #tests (no import,
               fixture or collection error; the planted must-fail copies pass their "can fire"
               asserts and the real scripts fail the rule)
SA-8 handoff:  the instruction-text census -> #green-notes (GREEN or the lead); no row deferred
```

{#self-audit-body}
