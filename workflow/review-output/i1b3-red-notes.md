---
gmd: "0.1"
id: i1b3-red-notes
title: "I1.b3 RED notes for GREEN: tests by AC, E lines at the RED sha, mutations, traps"
tags: [red-notes, plan-32, i1, instructions, dispatcher, hooks]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-i1b3
---

# I1.b3 RED notes {#root}

rel: depends-on -> [[task-I1.b3-dispatcher]]
rel: depends-on -> [[i1b2-red-notes]]
rel: depends-on -> [[instruction-probes-2026-11-25#verdicts]]

RED tests at `ca7b44c2` (first commit `aeb98514`) on branch `task-I1.b3-dispatcher` (clone
`/Volumes/littlebig/refmatrix-i1b3-red`, base `d73aa094` = I1.b2 RED with master merged; I1.b2's
`src/` is not in the base). Lane logs: `workflow/review-output/i1b3-red-r2a.log`, `-r1b.log`,
`-r1c.log`. {#where}

## How the tests drive the code {#how}

- **The command.** `iu.dispatch_hooks(proj)` renders the managed block with
  `flags.instructions = [PreCompact, SessionStart, InstructionsLoaded, PreToolUse, PostToolUse]`
  (b2's recorded option, extended with the tool events). The dispatcher is every hook command
  containing `rules fire`. `iu.fire_dispatch` selects the one command the envelope's event
  runs for it (the entry's `matcher` against `tool_name`, and P4's `if` field when present,
  evaluated by `iu.if_matches`) and runs it by `/bin/bash -c`, envelope on stdin, cwd = the
  project. The envelope's `cwd` is where the agent is, and is set per case. {#how-fire}
- **The units.** A real `rmx install-hooks --apply` compiles the sample units of b1
  (`sample-deny`, `sample-gate`, `sample-context`, ...) and three new ones under
  `tests/fixtures/instruction_units/dispatch/triggers/`: `dispatch-deny-sub-store` (deny,
  `who: subagent`, `where: store`), `dispatch-gate-any` (gate, `where: any`) and
  `dispatch-deny-when` (deny with a `when: git-dirty` state). AC-6 writes three 2,000 B gate
  units (`cap-a/b/c`) in the test. Their fixtures pass b1's runner at HEAD
  (`test_packaged_unit_fixtures[dispatch-*]` runner half). {#how-units}
- **Real states, process boundaries only.** Read-only directories are real 0555 dirs; the
  missing / `{` / mode-000 table is the real compiled file; "no store" is a project whose
  `.refmatrix/` was removed, with no `REFMATRIX_ROOT` in the hook's env. The only doubles are
  PATH shims in a per-test `$HOME/bin` (the generated HOOK_ENV puts `$HOME/bin` first):
  recording `rmx` / `python3` / `python`, an older `rmx` (click exit 2), a sleeping `git`; and a
  bare HOME with a minimal PATH (no `rmx`). Registered in `workflow/test_mock_registry.md`. The
  probe constants are read, never set. No daemon is up; AC-1 has one case beside a held writer
  lock (risk 5). {#how-real}
- **Envelope forms.** Main session; subagent (`agent_id: a999`, `agent_type: ch-implementer`);
  teammate (`agent_id: a123`, `agent_type: ch-bsd`), each with the lead's `session_id`, as in
  b2's tests. Tools: Bash, Edit; the PostToolUse form adds `tool_response`. {#how-forms}

## Tests by AC {#tests}

Lane runs (`scripts/lane-local.sh`, local slots):

- `i1b3-red-r2a` at `ca7b44c2`: `test_instruction_dispatch.py`, **34 failed**.
- `i1b3-red-r1b` at `aeb98514`: `test_instruction_units.py` + `test_hooks_reproducible.py`,
  **18 failed, 78 passed**. 16 of the failures are AC-10, 1 is AC-8's silenced case, and 1 is
  b2's own RED `test_instructions_option_is_recorded_and_checked[on]`.
- `i1b3-red-r1c` at `aeb98514`: `test_hook_wiring.py`, `test_verb_parity.py` and the guards
  `test_mock_registry_coverage`, `test_wallclock_census`, `test_suite_discipline`,
  `test_tmp_root_census`: **25 failed, 276 passed**. 4 failures are AC-8 and 1 is the verb
  seed; 20 are b2's own RED (marker / option tests), with b2's E lines unchanged.

`r1a` (the first run at `aeb98514`) had 3 fixture errors: `TypeError` from `rmx_env`, which
cannot override `HOME` / `REFMATRIX_ROOT`. `ca7b44c2` adds `iu.hook_env` and r2a has none.
The guards pass, b2's `[off]` cases pass, and the runner half of every AC-10 case passes.
**Every new test fails on b3's own missing code**, so each one still fails once I1.b2 has
merged. {#e-summary}

| test | AC | E line at RED | passes when | fails after I1.b2? |
|---|---|---|---|---|
| `test_instruction_dispatch.py::test_deny_who_where[subagent]`, `[teammate]`, `[main]`, `[cd-mkdtemp]`, `[git-C-no-store]`, `[root-flag-no-store]`, `[env-root-no-store]`, `[cd-into-store]`, `[subagent-beside-held-writer]` | AC-1 | `D1: expected exactly one PreToolUse dispatcher command selecting Bash; got []` | the PreToolUse `rules fire` entry denies by `who` and by `where` on the effective target (D3) and writes a `denied` row (traps 3, 20, 21) | yes |
| `…::test_prefilter_starts_no_process[bash-miss]`, `[edit-miss]`, `[subagent-miss]`, `[post-miss]`, `[hit]`, `[literal-only]` | AC-2 | `D1: expected exactly one generated PreToolUse command containing 'rules fire'; got []` | Pre and Post entries with no matcher; a miss starts no `rmx` / Python and prints nothing (traps 1, 4, 6) | yes |
| `…::test_gate_once[repeat]`, `[after-marker]`, `[subagent-own]`, `[subagent-marker]`, `[changed-sha]`, `[unreadable-marker]` | AC-3 | `D1: expected exactly one PreToolUse dispatcher command selecting Bash; got []` | once keyed by (session, agent, unit, sha), reset by the context's own marker on the knob clock (trap 11) | yes |
| `…::test_gate_never_denies_twice[once-dir-read-only]`, `[emitted-dir-read-only]`, `[no-store]` | AC-4 | same | the gate denies only after its entry is written; an unwritable entry allows and counts; with no store the entry goes under `$TMPDIR` (traps 13, 14) | yes |
| `…::test_never_allows` | AC-5 | `no envelope reached a generated dispatcher command` | dispatchers exist; no `allow` / `approve` in any output | yes |
| `…::test_probe_gated_modes` | AC-5 | `D1: expected exactly one PreToolUse dispatcher command selecting Edit; got []` | context → fallback `post` at PostToolUse (trap 2); `dropdb` reaches nothing; `sample-ask` refused | yes |
| `…::test_overflow_becomes_a_pointer` | AC-6 | `D1: … selecting Bash; got []` | packing by priority under `instruction_pre`, a pointer line, a `dropped_bytes` row (trap 15) | yes |
| `…::test_failures_allow_and_are_counted[no-table]`, `[brace-table]`, `[unreadable-table]`, `[old-rmx]`, `[no-rmx]` | AC-7 | `D1: … selecting Bash; got []` | exit 0, unblocked, one `hook_failures.jsonl` row, the SessionStart line said once; the no-rmx preamble line (traps 7-9) | yes |
| `…::test_dispatch_is_bounded[knob]`, `[default]` | AC-9 | `D1: expected exactly one generated PreToolUse command containing 'rules fire'; got []` | an entry `timeout`; the dispatcher stops inside it; one row, which names the budget under the knob (trap 12) | yes |
| `test_hook_wiring.py::test_capture_failures_are_counted[input]`, `[tool]`, `[tool-pre]`, `[say]` | AC-8 | `D9: the input capture entry is still masked under the option: export RMX_INVOCATION_SOURCE=hook …` | under the option, the four capture entries go through D8's helper; one row each; the capture line said once (traps 10, 17) | yes |
| `test_hooks_reproducible.py::test_no_memory_path_hook_is_silenced[instructions]` | AC-8 | `PostToolUse: silenced memory path: export RMX_INVOCATION_SOURCE=hook …` | as above; `[base]` passes (guard) | yes |
| `test_instruction_units.py::test_packaged_unit_fixtures[sample-deny/*]`, `[sample-gate/*]`, `[sample-context/*]`, `[dispatch-deny-sub-store/*]`, `[dispatch-deny-when/*]`, `[dispatch-gate-any/*]` (16 cases) | AC-10 | `D1: expected exactly one PreToolUse dispatcher command selecting Bash; got []` (`Edit` for sample-context) | each envelope through the generated command gives the runner's outcome as Claude Code receives it; `pass` gives nothing at Pre and Post | yes |
| `…::test_packaged_unit_fixtures[sample-check/*]`, `[sample-rule/*]`, `[sample-skill/*]`, `[sample-ask/*]` | AC-10 | pass (runner only: not dispatched by b3; ask refused while P2 pends) | stay passing | n/a |
| `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` | D1 | `AssertionError: [('rules', 'fire'), ('rules', 'loaded')]` | `("rules", "fire")` in `verbs.INTERNAL_CLI` with the decision quote (`loaded` is b2's) | yes (on `fire`) |
| `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[*]` (b2's, edited, trap 18) | b2 AC-1 | b2's own E line, unchanged | b2 GREEN; and after b3, still equal modulo b3's own entries | b2's |

{#e-table}

## Mutations {#mutations}

AC-11's ten first (M1-M10), then RED's additions. Each must fail at least the named test.

| # | mutation (on the GREEN `src/` change) | must fail |
|---|---|---|
| M1 | the prefilter under-matches: only the event's FIRST literal is tested | `test_instruction_dispatch.py::test_prefilter_starts_no_process[hit]`, `[literal-only]` (several literals per event there). NOT the AC-10 fire cases: each AC-10 project compiles one unit, so its event has one literal (green-i1b3's mutation run at `34c293dc`) |
| M1b | the prefilter under-matches: the literals tested JSON-quoted (added by green-i1b3) | `test_instruction_units.py::test_packaged_unit_fixtures[sample-deny/fire[0]]`, `[sample-gate/fire[0]]`, `[sample-context/fire[0]]`, `[dispatch-*/fire[0]]` (all six AC-10 fire cases) |
| M2 | `allow` emitted (`permissionDecision: allow` on a delivered inject, or on "no match") | `test_never_allows`; `test_probe_gated_modes` |
| M3 | exit 2 passed through (the generated command's mapping removed) | `test_failures_allow_and_are_counted[old-rmx]` |
| M4 | the once key without the agent id | `test_gate_once[subagent-own]`, `[subagent-marker]` |
| M5 | the marker ignored by once | `test_gate_once[after-marker]`, `[unreadable-marker]`, `[subagent-marker]` |
| M6 | a gate's deny returned before (or without) its once entry being written | `test_gate_never_denies_twice[once-dir-read-only]`, `[emitted-dir-read-only]` |
| M7 | an overflow printed whole (no packing) | `test_overflow_becomes_a_pointer` |
| M8 | a failure not counted (the helper's row append removed, or Python's caught failure not recorded) | `test_failures_allow_and_are_counted[no-table]`, `[brace-table]`, `[unreadable-table]`, `[old-rmx]`; `test_gate_never_denies_twice[*-read-only]`; `test_dispatch_is_bounded[*]` |
| M9 | `|| true` (or `2>/dev/null`) left on a focus entry under the option | `test_hook_wiring.py::test_capture_failures_are_counted[*]`; `test_hooks_reproducible.py::test_no_memory_path_hook_is_silenced[instructions]` |
| M10 | the envelope `cwd` used as the target (no effective-target helper) | `test_deny_who_where[cd-mkdtemp]`, `[git-C-no-store]`, `[root-flag-no-store]`, `[env-root-no-store]`, `[cd-into-store]` |
| M11 | `who` ignored (a main-session call denied) | `test_deny_who_where[main]` |
| M12 | the once entry keyed by session only, so a changed unit sha still suppresses | `test_gate_once[changed-sha]` |
| M13 | an unreadable marker read as "no marker" (suppresses) | `test_gate_once[unreadable-marker]` |
| M14 | a subagent's own marker written / read as the session's (b2's per-context marker not used) | `test_gate_once[subagent-marker]` |
| M15 | no store: the once entry written to the global store (or a store created) | `test_gate_never_denies_twice[no-store]` |
| M16 | the dispatcher's own time budget not enforced (knob ignored) | `test_dispatch_is_bounded[knob]` |
| M17 | a `when:` git call without a timeout | `test_dispatch_is_bounded[default]` (TimeoutExpired at the entry's `timeout`) |
| M18 | the SessionStart report printed on every SessionStart (not once per count) | `test_failures_allow_and_are_counted[*-table]`, `[old-rmx]`; `test_capture_failures_are_counted[*]` |
| M19 | the SessionStart report never printed | same as M18 |
| M20 | the `rmx` preamble line missing | `test_failures_allow_and_are_counted[no-rmx]` |
| M21 | capture failures counted as dispatcher failures (one counter) | `test_capture_failures_are_counted[*]` |
| M22 | the D9 helper applied with the option absent | `test_capture_failures_are_counted[*]` (base equality); `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[off]` |
| M23 | `Stm._write_inflight` still swallows OSError | `test_capture_failures_are_counted[tool-pre]` |
| M24 | a `context` unit's `post` fallback not delivered at PostToolUse (or delivered at PreToolUse while CONTEXT_VERIFIED is off) | `test_probe_gated_modes`; `test_packaged_unit_fixtures[sample-context/fire[0]]` |
| M25 | a matcher put on the tool events' dispatcher entries | `test_prefilter_starts_no_process[*]` |
| M26 | the `denied` row missing a D7 key, or carrying command / path text | `test_deny_who_where[subagent]`, `[teammate]`, `[cd-into-store]` |
| M27 | a pointer line that omits the unit's file, or no `dropped_bytes` row | `test_overflow_becomes_a_pointer` |
| M28 | `("rules", "fire")` left out of `verbs.INTERNAL_CLI` | `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` |
| M29 | the dispatcher opens the store or calls the daemon | `test_deny_who_where[subagent-beside-held-writer]` (with the writer lock held and no daemon up, the open fails, the failure allows, and the expected deny is missing; a wait hits the 60 s harness timeout) |

{#mutation-table}

## Traps for the lead's ruling {#traps}

Contracts the tests fix that the spec leaves open. GREEN does not start until these are ruled.

1. **Which entries the option renders.** The dispatcher hangs on b2's recorded option: the
   tests list `PreCompact, SessionStart, InstructionsLoaded, PreToolUse, PostToolUse`. A
   tool event's entry renders when the event is listed AND a compiled unit's outcome lands
   on it. The **PostToolUse** entry also renders for a unit bound on PreToolUse whose outcome
   is `post` (a `context` unit's `fallback: post`). The **SessionStart** entry (the D8 / D9
   report) renders whenever `SessionStart` is listed, units or not (AC-8 compiles the samples
   anyway). {#trap-option}
2. **A `post` delivery rides the PostToolUse dispatcher of the same tool call.** The
   envelope has the same `tool_name` and `tool_input`, with `hook_event_name: PostToolUse` and a
   `tool_response`. Output: `hookSpecificOutput.hookEventName == "PostToolUse"` with
   `additionalContext` holding the text, and no `permissionDecision`. Its PreToolUse call
   prints nothing while CONTEXT_VERIFIED is off. A ledger `injected` row is written.
   (`decide()` matches on `hook_event_name`, so GREEN has to map the PostToolUse envelope
   onto the PreToolUse bind.) {#trap-post}
3. **Output shapes.**
   - deny and gate:
     `{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
     "permissionDecisionReason": <text>}}`;
   - context and post: `{"hookSpecificOutput": {"hookEventName": E, "additionalContext": <text>}}`;
   - **"nothing"** is exit 0 with stdout empty after strip. For AC-2's misses, stderr must be
     empty too.
   The reason for one unit holds the first line of its text and its `Instead:` line. No
   `"allow"` and no `"approve"` appear anywhere in stdout. {#trap-shapes}
4. **Process starts on a miss.** `rmx` is called by name on PATH, so the recording shim sees
   it. On a miss, neither `rmx` nor `python3` / `python` starts, which is more than the spec's
   "no rmx". The `cat` process is not checked, because b0's measured form uses `$(cat)`.
   {#trap-process}
5. **P4's `if`.** The spec says the entry uses P4's `if` too. The harness evaluates `Tool`
   or `Tool(spec)`:
   - for Bash, the spec is a glob over each `&&` / `||` / `;` / `|` segment of the command,
     and `x:*` means prefix `x`;
   - for other tools, the spec is a glob over `file_path`.
   An `if` the harness cannot read fails the test. One `if` per entry cannot OR several
   units' patterns across tools. The lead rules whether b3 emits `if` at all (b0's
   shell-only median, 3.68 ms, is already inside the band). Whatever is emitted must still
   reach `cd <store> && zapstore` (AC-1 `cd-into-store`). {#trap-if}
6. **No `matcher`** on the PreToolUse / PostToolUse dispatcher entries (`None`, `""` or `*`;
   D1). {#trap-matcher}
7. **The failure row.** `<store>/hook_failures.jsonl` has one JSON object per failure with at
   least these keys:
   - `hook`: a non-empty string;
   - `exit`: an int, which is 2 for the old `rmx`;
   - `stderr`: the last stderr line verbatim (`Error: No such command 'rules'.`).
   Exactly ONE row per failure: a caught Python failure must not be counted by both Python
   and the shell helper. The generated command ends at **exit 0** for every failure (D8
   "all end at exit 0"), not 1. {#trap-row}
8. **No `rmx` on PATH.** No row is required. The PreToolUse call exits 0 unblocked. The
   SessionStart dispatcher entry's preamble prints exactly one non-empty stdout line
   containing `rmx`; the wording is not pinned. {#trap-no-rmx}
9. **The dispatcher report line.**
   - It goes to stdout, from the SessionStart `rules fire` entry or the session-start focus
     entry (the tests read both).
   - It matches `rmx rules: dispatcher failed (\d+) times? since (.+?) \(last: (.+)\)`, with
     N = 1 after one failure.
   - Fired again with no new failure, it is not printed.
   - The tests fire `source=startup`.
   - Whether N is cumulative after a second failure is not pinned. {#trap-report}
10. **The capture report line.** It matches
    `rmx focus hook: (\d+) capture failures? since (.+?) \(last: ([^:]+): (.+)\)`. `<event>`
    is the capture event name (`tool-pre`) or its hook event (`PreToolUse`). Capture failures
    are counted apart from dispatcher failures: a capture failure prints no dispatcher line.
    {#trap-capture}
11. **The clock.**
    - The dispatcher's "now" (a once entry's ts, and every comparison) is
      `RMX_INSTRUCTIONS_NOW` when it is set (b2 trap 1's knob).
    - A once entry resets when its ts is earlier than the marker's ts. The marker is written
      at the wall clock by b2's entry.
    - An unreadable marker counts as now.
    - Once entries are written at T-100 and the call that follows the marker runs at T+100,
      so second-resolution timestamps cannot tie. {#trap-clock}
12. **The budget.**
    - The knob is `RMX_RULES_FIRE_BUDGET_S` (float seconds).
    - The failure row of a run the budget stopped names it: the word `budget` appears in the
      row.
    - The PreToolUse dispatcher entry carries an integer `timeout` > 1. By default the budget
      is that value minus one second.
    - AC-9 asserts no elapsed time: AC-9's text has no numeric clause, so the wall-clock
      census has no `feature-bound` slot for it. The harness runs the command under the
      entry's own `timeout` instead, and an overrun is a `TimeoutExpired` failure. {#trap-budget}
13. **Once with no store.** The entry goes under the hook process's `$TMPDIR`
    (`tempfile.gettempdir()`); the layout is free. No store is created at the baked root, and
    no ledger row is written. {#trap-tmp}
14. **AC-4's "failure row"** is a `hook_failures.jsonl` row. A ledger `error` row alone does
    not pass. {#trap-ac4-row}
15. **AC-6.** Three units at the 2,000 B inject limit make 6,000 B of text, not "over 6,000".
    The output is over the channel only with labels and JSON. The rules:
    - stdout (stripped) is at most `instruction_pre`;
    - the pointer line holds the unit id and its file name (`cap-c.md`); the anchor and the
      label format are not pinned;
    - B (priority 80) may be whole or a pointer;
    - whether a pointer-dropped unit's once entry is written is not pinned;
    - `hook_budget` values are pinned at 6,000 and 4,000. {#trap-cap}
16. **AC-7's "no table"** removes the compiled file only. Whatever sidecar the compiler writes
    (location not pinned) is left in place, and a count is required either way. {#trap-sidecar}
17. **AC-8.**
    - `Stm._write_inflight` swallows `OSError` today (`stm.py`, `except OSError: pass`), so
      `tool-pre` with an unwritable `stm/` exits 0 uncounted. GREEN must surface it (C13).
    - With the option absent, the four commands are byte-identical to HEAD's literal
      `<HOOK_ENV>rmx focus hook --event <e> 2>/dev/null || true`.
    - `test_no_memory_path_hook_is_silenced[instructions]` adds `rules fire`, `rules loaded`
      and `compact-marker` to the markers: all unmasked. {#trap-ac8}
18. **b2's AC-1 test was edited here.** In `test_hook_wiring.py`,
    `_strip_instruction_entries` now also drops `rules fire` commands and reduces the four
    capture commands to `capture:<event>`, and the render is compared with the base normalized
    the same way. Without that, D9 and the SessionStart report entry break b2's `[on]` cases.
    `[off]` still compares exact equality. Expect a textual conflict when the lead rebases
    onto I1.b2's merge. {#trap-b2-edit}
19. **Teammate = subagent** (P3's safe default): the teammate is denied by `who: subagent` and
    keyed by its own `agent_id`. {#trap-teammate}
20. **Ledger rows.**
    - `agent_id` / `agent_type` are `null` for the main session (b2 trap 3).
    - A suppressed call writes `suppressed_once`; a gate deny writes `gated`.
    - The `denied` row has exactly D7's 13 keys and the compiled `sha`, with no command or
      path text. {#trap-ledger}
21. **AC-1's movers.**
    - `REFMATRIX_ROOT=<dir>/.refmatrix` (a nonexistent store path) and `rmx --root <dir>`
      move the target to a no-store place; either reading of `X` passes.
    - `git -C <dir> zapstore`: the `-C` move applies to any git verb, not only bug-318's
      milestone verbs (`cli._git_milestone_calls` filters to those, so reusing it as-is
      fails this case). {#trap-movers}
22. **P5 showed** that a subagent's compaction fires its own PreCompact with `agent_id`, so
    `ONCE_SUBAGENT_TTL_S` is not built. No test pins its absence, and a TTL would only
    deliver again. {#trap-ttl}

## Not tested {#gaps}

- **AC-12 is GREEN's measurement**, not a test. Before window 1, time the generated
  PreToolUse dispatcher command with b0's harness (`workflow/measurements/
  instruction-probes/run.sh cost`, pointed at the dispatcher command) on non-matching
  envelopes. Record the median, p95, floor, load and band in
  `workflow/measurements/instruction-probes.md`. Over 10 ms with P4's `if` unused goes to the
  user (spec #for-the-user). {#gap-ac12}
- **Risk 1** (a hand run in a sandbox, pasting the outputs and the ledger) is GREEN's. The real
  deny provoked in the dev tree is the lead's, at window 1. {#gap-real}
- **Risk 3's census** (two PreToolUse producers denying one call, e.g. the handoff gate and the
  dispatcher, each failing open on its own) is not a test. The tests fire the dispatcher
  command alone. {#gap-census}
- **The probe-gated branches.** The `ask` branch of `test_probe_gated_modes` and the
  `context`-verified branch are written but not exercised: ASK_VERIFIED and CONTEXT_VERIFIED
  are off until P2 / P1b. The commit that flips one runs them. {#gap-probes}
- **Not reached by a test:**
  - the `instruction_post` cap (4,000 B) is only checked as a constant;
  - no sample unit has `mode: post` directly;
  - `who: agent:<type>` bare vs namespaced goes through b1's `decide` only, not the command;
  - the teammate form is not observable (P3). {#gap-misc}
- **b2's** `test_marker_by_event[precompact-beside-held-writer]` asserts `t1 - t0 < 20`. The
  wall-clock census passed in r1c at this base, so it is not flagged today. Noted only. {#gap-b2-bound}

## Follow-up: the two budget channels in test_task25_1_recall_budget.py {#followup-m2}

The lead's follow-up after green-i1b3's verify shard: D6's `instruction_pre` / `instruction_post`
were pinned nowhere in `tests/test_task25_1_recall_budget.py`, which the spec's Files table
missed. Commit `7a74f065`:
- R1's `CHANNELS` gains both channels.
- M2's `_PRODUCER_OF` gains the PreToolUse and PostToolUse `rules fire` rows. `h.hook_entries`
  renders with no `instructions` option, so for those two rows only, `_generated_argv` reads
  the render under the option. That render is of the per-test sandbox project, after a real
  `install-hooks --apply` compiled `sample-context`, which delivers on both tool events.
{#followup-m2-what}

| run (whole file) | sha | result | E lines |
|---|---|---|---|
| `i1b3-m2-red` (RED base) | `7a74f065` | 3 failed, 138 passed, 1 xpassed | R1 `assert {…} == {…ion_pre, …}`; `test_r1_env_override_and_non_integer` `ValueError: hook_budget: unknown channel 'instruction_post'` (it iterates `CHANNELS`); M2 `no generated PreToolUse segment runs 'rmx rules fire --event PreToolUse'` |
| `i1b3-m2-pre8ee` (RED + `fd87e50f`, green without `8ee625d0`) | `d64fc9ae` | 2 failed, 139 passed, 1 xpassed | M2 `('instruction_pre', {'budget': 6000, 'max_bytes': 0, 'n': 0, …}, [108])`: telemetry does not map `rules fire`; `test_ma_hook_budget_import_checks_fire_on_a_bad_table[no-event]` `fixture: the no-event edit's anchor is not unique in the source` (not RED's test; `8ee625d0`'s reorder fixes it) |
| `i1b3-m2-green` (RED + `8ee625d0`) | `4c5200af` | **141 passed, 1 xpassed**, exit 0 | none |

{#followup-m2-runs}
