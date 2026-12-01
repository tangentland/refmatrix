---
gmd: "0.1"
id: impl-task-1m-agent-run-limits
title: "Task 1m (agent run limits), GREEN: what was built, the lane tallies, the mutants, AC-11, D11's band, spec issues"
tags: [implementation-summary, green, agents, limits, hooks, task-1m]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# green-1m: agent run limits {#root}

rel: implements -> [[agent-brief-green-1m#root]]
rel: implements -> [[task-1m-agent-run-limits#acceptance]]
rel: depends-on -> [[impl-task-1m-red-notes#root]]

Agent `green-1m` (ch-builder, GREEN), clone `/Volumes/littlebig/refmatrix-green-1m`, branch
`green-1m`, RED's head `dfa0b9f4`, code at `7f9abad1`, head `437ed6bc`. 9 of 12 lane runs used
(3 verify, 6 mutants, all on the mini, group B). No RED test was changed. {#lead}

## What was built {#built}

- `src/refmatrix/agent_limits.py` (new): classes and defaults (D4), the brief's `limits:` lines
  (first line anywhere, later ones only below `## Amendments`, fences skipped, each failure
  counted), D3's parse over `shell_calls.calls` (commit = `git_verb == "commit"`; lane run = a
  lane script behind `timeout [opts] <dur>` with an argument), the counts and active minutes
  (capped gaps, D2), `Step.begin` (D5 deny, `SendMessage` exempt and not counted, D7 own-brief
  deny, the first deny writes `stop`, later ones `denied`) and `Step.count` (D6), `reap_files`
  (D12).
- `instructions.fire`: the step first on PreToolUse (its deny is the whole output, no unit and
  no ledger row), the count after the units, unless the final outcome was deny or gate. The
  body stays in `fire` (a split into `_fire_units` moved a hint literal out of its census scope:
  `test_hint_census_ratchet` failed at `7f9abad1`, fixed at `437ed6bc`).
- D8: `render_sidecar(compiled, events)`: a PreToolUse line gains `agent_id` (a line that is ""
  stays ""); with no unit on PreToolUse the line exists only when the recorded option lists
  PreToolUse (lead ruling 1). `hooks._add_instruction_entries` renders the PreToolUse entry
  whenever it is listed. `hooks.sidecar_events`, `render_artifacts(…, option)`,
  `compose.render(…, option=)` and `check_sidecar` carry the option.
- D12: `agent_ledger.record` reaps the limits files by mtime inside the ledger's own reap.
- `scripts/utilization.py`: `--store`, `--groups`; STOP and ADVISORY alerts (D13, bug-452:
  load, Spotlight, hogs, per-repo cap, POP drift, past-150% box and an unreadable line are
  advisories, printed once, logged; a stop row after the start, a ledger agent waiting over 30
  min, memory floor and a lane waiting for a slot exit 3); D10's `limit <name>:` lines, a
  `limits:` count line and `limits off`.
- The brief skill's `limits:` line (template 2.1.0, VERSIONS row by `scripts/template-versions.py
  --append`, the local copy stamped by `instructions.stamp_bytes`, not `--apply`),
  `docs/INTEGRATION.md` `#agent-run-limits`.

## Tests {#tests}

| run | sha | files | tally | log |
|---|---|---|---|---|
| r1 | `7f9abad1` | `tests/test_agent_limits.py` | 45 passed | `green-1m-r1.log` |
| r2 | `7f9abad1` | `test_hook_wiring`, `test_instruction_units`, `test_hooks_reproducible`, `test_composition` | 2 failed, 772 passed | `green-1m-r2.log` |
| r3 | `437ed6bc` | `test_agent_limits.py` + the 2 failed tests | 57 passed | `green-1m-r3.log` |

r2's two failures, both mine: `test_first_skills_are_units[brief]` (`E assert '2.1.0' == '2.0.0'`:
the skill's version pin, `_SKILL_VERSION`, one line, the only change to a test file since RED)
and `test_hint_census_ratchet[ratchet]` (`E … instructions.py:_fire_units`). {#tallies}

## Mutants {#mutants}

Each is one commit on the fix (`437ed6bc`), run on `tests/test_agent_limits.py`, killed:

| mutant | killed by | log |
|---|---|---|
| no gap cap | `test_a_gap_over_ten_minutes_counts_ten`, `test_the_first_call_after_a_stalled_ask…` | `green-1m-mut-m1-no-gap-cap` |
| a raise line read outside the amendments | `test_a_later_line_outside_the_amendments_is_ignored_and_counted[2]` | `…m2-raise-anywhere` |
| `subagent_type` replaced by the name as class key | `test_the_class_comes_from_the_launch_subagent_type…`, `test_the_class_defaults_are_the_table_in_d4` | `…m3-class-by-name` |
| a gated call counted | `test_a_gated_call_is_not_counted_and_its_retry_is` | `…m4-count-gated` |
| `ask` for the deny | 20 failed (every deny test) | `…m5-ask` |
| no `agent_id` literal | 33 failed | `…m6-no-literal` |

Not run (spec `#mutants`): the step after the units and a regex in place of `shell_calls`; the
first has no cheap one-line form, and the second is pinned by AC-2's grep and heredoc cases.
{#mutant-table}

## AC-11: a real agent {#ac-11}

Scratch project under `/private/tmp/claude-501`, `install-hooks --apply --instructions` from this
clone, only the PreToolUse dispatcher and PostToolUse(`Agent`) launch entries kept, the command
`rmx` replaced by a shim over the dev venv with `PYTHONPATH=<clone>/src`, `claude -p
--setting-sources project --model claude-haiku-5-5`, brief `limits: tool_calls=3`.

- **Background agent** (`run_in_background`): three counted calls (the brief's Read and two
  files), the 4th Read denied, one `stop` row `{max: 3, n: 3, stop: tool_calls}`, no
  `hook_failures` row; its answer began `LIMIT tool_calls 3/3`, then the shas, what was not done
  and "Raising the limit needs an amendment to workflow/agents/ac11-probe.md".
- **Foreground agent**: the step counted all six calls and denied none. Its launch row is
  written by PostToolUse(`Agent`) AFTER it finished (status `completed`), so while it runs no row
  names its brief and only the class default applies. See spec issue 1.

## D11: the cost band {#d11}

200 `tool_use` records sampled (seed 1130) from this machine's subagent transcripts (Bash 169,
SendMessage 10, Edit 7, Write 6, Read 5), built into subagent envelopes and fired through the
generated PreToolUse command by `/bin/bash -c`, alternating limits off (master's code and its
sidecar) and on (this clone), throwaway roots, load 3-8:

- off: mean 75 ms, median 10 ms, 96 of 200 over 100 ms; on: mean 147 ms, median 148 ms, 200 of 200.
- **Added mean 73 ms: the 60-120 ms band: it ships, and a queue row moves the count into the
  shell** (the lead's). The sample is Bash-heavy, so 52% of calls were already prefiltered out
  and now start Python.

## Self-audit {#self-audit}

- **SA-1 Ran it for real:** `#ac-11` (a real `claude -p` background agent, the stop row and the
  `LIMIT` line) and `#d11` (the generated command on 200 real-shaped envelopes);
  `scripts/utilization.py snapshot --store /nonexistent` ran for real (`limits: 0 stopped, 0
  near a limit`, `ALERTS: none`).
- **SA-10 The test fails for the reason it names:** RED's E lines are in
  [[impl-task-1m-red-notes#test-table]]; the mutants above show each named defect fails a test.
  The two r2 failures were not RED's.
- **SA-8 Nothing handed off on paper:** the spec issues below are each stated; no deferral row.
  Open: the two mutants not run.
{#self-audit-body}

## spec issues: {#spec-issues}

1. **A foreground subagent has no launch row while it runs** (R0: PostToolUse(`Agent`) fires after
   it, status `completed`), so its brief's `limits:` never applies and AC-11's foreground form
   cannot hold; class defaults still do. Background and teammate agents (the dispatch norm) work.
   A fix needs a producer at PreToolUse(`Agent`) or SubagentStart carrying the prompt; neither
   envelope was probed for it.
2. The sidecar rule is two-part: a PreToolUse line with units always gains `agent_id`, a no-unit
   line only with the option (lead ruling 1); D8's text says one rule.
3. D7's reason names the rule, the brief and all four counts against their limits (ruling 2).
4. An unreadable brief or ledger allows the call and still counts it (D9: the call is allowed).
5. The version pin of the brief skill in `tests/test_instruction_units.py` and the hint-census
   ratchet are two guards a spec for a skill edit and a `fire` change should name.
6. `#open` Q-1m-2 prose still says "20 (recommended)" (RED's issue 12).

## Diff against RED's tests {#red-diff}

`git diff --stat dfa0b9f4..HEAD -- tests/test_agent_limits.py tests/test_hook_wiring.py
tests/test_instruction_units.py`: `tests/test_instruction_units.py | 2 +-` (the `_SKILL_VERSION`
brief pin, `2.0.0` to `2.1.0`); the other two files are unchanged.
