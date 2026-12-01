---
gmd: "0.1"
id: impl-task-1m-red-notes
title: "RED notes, task 1m (agent run limits): each test, its AC, the E line it failed on, and the spec issues"
tags: [implementation-summary, red, agents, limits, hooks, task-1m]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# red-1m: the agent run limits tests {#root}

rel: implements -> [[agent-brief-red-1m#root]]
rel: implements -> [[task-1m-agent-run-limits#acceptance]]
rel: derives-from -> [[1m-agent-limits-evidence#root]]

Agent `red-1m` (ch-builder, RED), clone `/Volumes/littlebig/refmatrix-red-1m`, branch `red-1m`,
base master `d315cb6c`, tests at `d252c18e`. No `src/` file changed. One lane run used of 12:
`red-1m-r1` on the mini (slot rmxtest1, group B by `LANE_GROUP=B`: the clone is not in
`scripts/lane-groups.conf`), log `workflow/review-output/red-1m-r1.log`: **43 failed, 10 passed**
in 38.5 s. The 10 passing are the 7 other cases of
`test_instruction_entries_follow_the_recorded_option`, the 2 main-session guards and the
stalled-ask guard below. {#lead}

## Orient {#orient}

- **Memory recall** ("agent time box limit deny"): nothing.
- **Context lookups:** `instructions.fire` (decides per entry, then `append_ledger_row`; the step
  goes before `_decide_each` on PreToolUse), `agent_ledger` (`launch_row` stores the brief as the
  prompt names it; `now()` / `RMX_AGENTS_NOW`; `jsonl_ledger.append` reaps by `KEEP_S`),
  `utilization.py` (`main`: `if s["alerts"]: return 3`; no `--store` or `--groups`).
- **Registry by mechanism** (`budget-latency`, `silent-failure`): bug-452 (the watch, folded into
  1m by D13), bug-396 (a stalled hook ask, the ledger's waiting alert), bug-333 (a ledger file with
  no reap; D12 reuses `jsonl_ledger`'s). {#orient-body}

## The tests {#tests}

All in `tests/test_agent_limits.py` unless named. Each fires the generated dispatcher by
`/bin/bash -c` (`iu.fire_dispatch`) after a real `install-hooks --apply`; launch rows come from the
generated PostToolUse(`Agent`) command on the R0 fixtures; counts are seeded rows. E line = the
first `E` of the failure in `red-1m-r1.log`, sha `d252c18e`.

| test | AC | E line (shortened) |
|---|---|---|
| `test_pretooluse_entry_renders_with_no_pretooluse_unit_and_the_sidecar_holds_agent_id` | 1 | `D8: want one PreToolUse and no PostToolUse dispatcher entry with no unit; got 0 / 0` |
| `test_pretooluse_sidecar_line_is_the_units_ere_plus_agent_id` | 1 | `D8: the PreToolUse line is the units' ERE plus agent_id; got 'Agent\|bfs\|ch-bsd\|fd \|find\|hub\|perl\|pytest\|rmfoo\|sed\|shipit\|test-engineer'` (no `agent_id`) |
| `test_pretooluse_line_that_reads_every_call_stays_empty` | 1 | `D6: the call was not counted: []` (its first half, line == "", passes at base by design: the guard for "stays empty") |
| `test_a_subagent_call_counts_what_the_parse_reads[<10 cases>]` | 2 | `<case>: want ONE count row in …/agents/limits/<id>.jsonl, got []` (the `read` case too) |
| `test_the_main_session_is_never_counted_or_limited[plain, mentions-agent_id]` | 2 | passes at base: a guard (a main-session call is never counted or limited); mutant: a step that counts or denies without `agent_id` |
| `test_at_a_limit_every_call_but_sendmessage_is_denied[tool_calls, commits, lane_runs, active_min]` | 3 | `no deny: stdout empty; stderr ''` |
| `test_the_first_call_after_a_stalled_ask_is_not_denied_for_the_wait` | 3 / D2 | passes at base (a 277 min wait is never denied); the guard against wall-clock time. Mutant: no gap cap |
| `test_the_limit_deny_is_the_whole_output_and_comes_before_the_units` | 3 / D6 | `the reason does not carry 'SendMessage': '[rmx checklist: dispatch-gate-any]\nDISPATCH-GATE-TEXT: …'` |
| `test_the_deny_does_not_depend_on_another_units_prefilter` | 3 | `no deny: stdout empty; stderr ''` (its precondition, no other literal in the envelope, held) |
| `test_a_gap_over_ten_minutes_counts_ten` | 4 | `no deny: stdout empty; stderr ''` (the 6th call) |
| `test_with_no_launch_row_the_build_defaults_apply` | 5 a | `assert 399 == 400` (the allowed 400th call was not counted) |
| `test_the_class_comes_from_the_launch_subagent_type_not_the_teammates_name` | 5 b | `ch-bsd: a review type at 10 commits was not denied: None` (all ten review types) |
| `test_the_class_defaults_are_the_table_in_d4` | 5 / D4 | `d-build-lanes-at (ch-builder, lane_runs 12): want a deny, got None` (six "at" cases) |
| `test_the_briefs_first_limits_line_overrides_the_class_default[absolute, relative, mid-brief, other-keys-keep]` | 5 c | `no deny: stdout empty; stderr ''` |
| `test_a_line_below_amendments_raises_a_limit_and_the_last_line_wins` | 5 d | `no deny: stdout empty; stderr ''` (its first call) |
| `test_a_later_line_outside_the_amendments_is_ignored_and_counted[no-amendments-section, above-the-section]` | 5 e | `no deny: stdout empty; stderr ''` |
| `test_a_subagent_cannot_edit_its_own_brief` | 6 | `Edit …/lim-ownbrief.md: not denied with the rule named: None` (six forms) |
| `test_a_gated_call_is_not_counted_and_its_retry_is` | 7 | `the retry must count once: []` (the gate half passes at base) |
| `test_a_limits_failure_allows_the_call_and_is_counted[limits-dir-unwritable, malformed-value, unreadable-brief]` | 8 | `<case>: want ONE dispatcher failure row, got []` |
| `test_the_off_file_switches_counting_and_denying_off` | 9 | `no deny: stdout empty; stderr ''` (after the off file is removed) |
| `test_the_launch_ledgers_reap_removes_an_old_limits_file` | D12 | `a limits file older than KEEP_S survived the ledger's reap` |
| `test_snapshot_prints_a_limit_line_per_agent_near_or_at_a_limit` | 10 | `utilization.py: error: unrecognized arguments: --store …` |
| `test_watch_exits_on_a_stop_row_written_after_it_started_not_on_an_old_one` | 10 | `a stop row present before the watch started ended it: exit 2 … unrecognized arguments: --store … --groups …` |
| `test_watch_keeps_going_on_a_stale_lane_group_registration` | 12 | `an advisory alert ended the watch: exit 2 … unrecognized arguments: --store … --groups …` |
| `test_watch_stops_on_an_agent_waiting_over_thirty_minutes[31-3, 29-0]` | 12 | `an agent waiting 31 min: want exit 3, got 2 … unrecognized arguments` |
| `tests/test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[tool-units-post-fallback]` | 1 | `D1/trap 1 (tool-units-post-fallback): PreToolUse / PostToolUse dispatcher entries 0 / 1, want 1 / 1` |

{#test-table}

Edits to old tests (AC-1's trap-1 cases): `tests/test_hook_wiring.py` `_tool_entries_follow_the_units`
(the post-fallback release now wants 1 / 1; docstring and the `_AC1_OPTIONS` comment say D8);
`tests/test_instruction_units.py` `_through_the_command` (docstring and `every_entry`'s docstring
say a PreToolUse entry always renders; no assertion changed, the PreToolUse entry prints nothing for
a main-session call). `tests/test_instruction_units.py` was not run (comments only; it imports).

**Mutants the set is built to kill** (the spec's `#mutants`): step after the units: AC-3 whole
output, AC-7; `ask`: AC-3's `"ask"` scan; regex for `shell_calls`: the grep, heredoc and lane
cases of AC-2; no gap cap: AC-4 and the stalled-ask test; `agent_type` as the class key: the ten
review types under builder-looking names, and a build launch under the name `ch-bsd`; a raise line
read outside the amendments: AC-5 e; a failure that denies: AC-8; no `agent_id` literal: AC-1 and
the prefilter test (its precondition asserts the Read carries no other literal); every alert exits
the watch: AC-12. Mutants were not run (RED writes no `src/`); GREEN runs them.

## Spec issues {#spec-issues}

One line each, for the lead and GREEN.

1. **The sidecar render has no option.** `hooks.render_artifacts(project_root)` and
   `instructions.render_sidecar(compiled)` do not see the recorded `instructions` option, yet D8's
   no-unit PreToolUse line exists only when PreToolUse is in it. Existing
   `tests/test_hooks_reproducible.py::test_check_classes[sidecar-stale-removed]` (and
   `tests/test_composition.py`'s "release with no unit wrote a sidecar" assertion) require NO sidecar
   for a no-unit release applied with no option: the line must be written for the option only, or
   those two cases are amended by the lead. AC-1's tests apply with `--instructions` throughout.
2. **D7's reason text is unspecified.** AC-6 asserts only `permissionDecision: deny` and that the
   reason says `limit` and `brief` (any case).
3. **Row field types are unspecified.** D6's `{t, commit, lane}`: seeded as JSON booleans and read
   by the tests by truthiness. `stop` in `{t, stop, n, max}` is read as the limit's name
   (`tool_calls`, `commits`, `lane_runs`, `active_min`), as D5's `LIMIT <limit>` and AC-11 use it.
4. **D10 "counts the stopped agents" has no format**, so it is not asserted; `since <ts>`'s format
   is not either (`\S+`). The `limit <name>:` line is matched whole against D10's text.
5. **AC-12 "printed once"**: the deadline's closing `last sample:` render may print the advisory
   again, so the test accepts one or two lines naming the agent over a 10 s watch; a watch that
   prints it every sample (about 4-5 samples at ~2 s each) fails it.
6. **Watch timings**: the spec's `--until 5` fits one or two samples (a sample is ~2 s: `ps`,
   `memory_pressure`, `pop-drift.py`); the tests use 6-10 s (60 s for the stop-row case, which
   returns at the first alert).
7. **Environment sensitivity**: `--groups` makes the registration deterministic, but `memory free`
   below its floor and a lane run waiting for a slot are machine state and stay STOP alerts (D13),
   so a loaded host can fail the "exits 0 at the deadline" cases (stale registration, 29 min,
   baseline row).
8. **bug-452 itself is not seen at base**: its three watch tests fail on the new `--store` and
   `--groups` options first (argparse exit 2), because no registration can be planted without
   `--groups`. After GREEN adds them, the stale-registration test is the one that fails if an
   advisory alert still exits.
9. **Lane registration**: `scripts/lane-groups.conf` has no line for `refmatrix-red-1m`; the run
   used `LANE_GROUP=B`.
10. **AC-11** (a real `claude -p` agent) and D11's cost measure are GREEN's and the lead's, not
    tests.
11. **Passes at base by design** (guards against GREEN's own regressions): the main-session pair,
    the stalled-ask case, the first half of the empty-line test. Each is a spec negative (D2, D5, D8)
    with a named mutant; none is a RED for a missing behaviour.
12. The brief's lane default (12, L411) is the spec's D4 table; the spec's `#open` Q-1m-2 prose
    still says "20 (recommended)".

{#spec-issues-body}

## Self-audit {#self-audit}

- **Seen failing, for the reason:** 43 of 53 run failed at `d252c18e`; each E line is in
  `#test-table`; no failure is an import, collection or typo error (`red-1m-r1.log`, tally line
  `43 failed, 10 passed in 38.51s`, exit 1).
- **Through the entry point:** the generated PreToolUse command (`iu.fire_dispatch`), the generated
  PostToolUse(`Agent`) command, `rmx install-hooks --apply` / `--check`, and `scripts/utilization.py`
  as a child process. The only patched thing is the clock knob (`RMX_AGENTS_NOW`, the ledger's own
  test knob). No mock is added: nothing to register in `workflow/test_mock_registry.md`.
- **No `src/` change:** `git diff --stat d315cb6c..HEAD -- src` is empty.
{#self-audit-body}
