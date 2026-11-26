---
gmd: "0.1"
id: i1b2-red-notes
title: "I1.b2 RED notes for GREEN: tests by AC, E lines at HEAD, mutations, traps"
tags: [red-notes, plan-32, i1, instructions, ledger, compaction]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-i1b2
---

# I1.b2 RED notes {#root}

rel: depends-on -> [[task-I1.b2-marker-and-ledger]]
rel: depends-on -> [[task-10.3-plan-10-injection-dedup#requirements]]

RED tests at `0632d3e0` (this notes file in the commit after it) on branch `task-I1.b2-marker-and-ledger` (clone
`/Volumes/littlebig/refmatrix-i1b2-red`). Lane log: `workflow/review-output/i1b2-red-r1.log`.
{#where}

## How the tests drive the code {#how}

- Every event is fired as Claude Code fires it: each command of the generated block whose
  matcher matches the event's value (PreCompact: `trigger`; SessionStart: `source`;
  InstructionsLoaded: `load_reason`), run by `/bin/bash -c` with the envelope as JSON on
  stdin, cwd = the sandbox project (`tests/instruction_units_support.py`, section
  "task-I1.b2"). {#how-fire}
- The block is rendered by `hooks.render_managed(proj, flags)` with
  `flags = {"search": False, "primer": False, "instructions": [...]}`: the recorded option
  of [[task-I1.b-substrate#c-flag]] is read from the flags dict, the same path
  `install-hooks --check` takes. AC-1's CLI half runs the real
  `rmx install-hooks --apply --instructions PreCompact,SessionStart,InstructionsLoaded`. {#how-render}
- `stm.last_marker` is called in-process only in addition to a fired entry. The rule is the
  real local unit `sample-rule`, compiled by a real `rmx install-hooks --apply`. No daemon is
  up; AC-2 and AC-5 each have one case beside a held writer lock (risk 5). {#how-real}
- Envelope forms: main session; subagent (`agent_id: a999`, `agent_type: ch-implementer`);
  teammate (`agent_id: a123`, `agent_type: ch-bsd`), each with the lead's `session_id`. {#how-forms}

## Tests by AC {#tests}

Lane run `i1b2-red-r1` at `0632d3e0` (scripts/lane-local.sh, slot rmxtest3): **31 failed,
281 passed** in 96 s over `test_hook_wiring.py`, `test_hooks_reproducible.py`,
`test_context_cost.py`, `test_verb_parity.py` and `test_compaction_handoff.py` (all of
`test_compaction_handoff.py` passes, unchanged). Every new test fails on a missing command,
option, function or row, never in a fixture. Two cases pass at HEAD by design: the `off` case
of each AC-1 test, which guards that the option stays opt-in (HEAD renders no instruction
entry; the mutation M14 fails them). {#e-summary}

| test (file::name[case]) | AC | E line at HEAD (`0632d3e0`) | passes when |
|---|---|---|---|
| `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[on]`, `[on-checkpoint-off]`, `[on-no-memory-hooks]`, `[only-precompact]` | AC-1 | `AC-1: want exactly one PreCompact marker command; got []` | `render_managed` reads `flags["instructions"]` and renders, per listed event, the PreCompact marker entry, the SessionStart(`compact\|clear`) marker entry and the InstructionsLoaded `rmx rules loaded` entry, each its own entry, nothing else changed |
| `…::test_instruction_entries_follow_the_recorded_option[off]` | AC-1 | passes (HEAD behaviour; guard) | stays passing |
| `test_hooks_reproducible.py::test_instructions_option_is_recorded_and_checked[on]` | AC-1 | `Error: No such option: --instructions` (exit 2) | `install-hooks --instructions a,b,c` records `flags.instructions`, a plain `--apply` keeps it, `--check` clean |
| `…::test_instructions_option_is_recorded_and_checked[off]` | AC-1 | passes (HEAD behaviour; guard) | stays passing |
| `test_hook_wiring.py::test_marker_by_event[precompact]`, `[compact]`, `[clear]`, `[precompact-beside-held-writer]` | AC-2 | `the fan-out ran 0 commands containing 'focus hook --event compact-marker'` | the entry exists; `rmx focus hook --event compact-marker` writes `stm/<s>.emitted/marker.json` by temp+replace, stdout empty, exit 0; `stm.last_marker` returns `Marker(ts, source)` |
| `…::test_marker_by_event[resume]`, `[startup]` | AC-2 | `expected exactly one generated PreCompact command containing 'focus hook --event compact-marker'; got []` | as above, and the command writes nothing for any other `source` |
| `…::test_marker_by_event[compact-option-off]` | AC-2 / D1 | `AttributeError: module 'refmatrix.stm' has no attribute 'last_marker'` | `last_marker` exists; `--event session-start` dispatches no marker |
| `…::test_marker_failures[nothing-else-moves]` | AC-3 | `AssertionError: ('PreCompact', [])` (no marker entry to fire) | the marker entries write only under `.emitted/` |
| `…::test_marker_failures[unreadable]` | AC-3 | `AttributeError: module 'refmatrix.stm' has no attribute 'last_marker'` | `last_marker` on `{` returns `source="unreadable"`, ts now, one stderr line |
| `…::test_marker_failures[unwritable-precompact]`, `[unwritable-compact]` | AC-3 | `the fan-out ran 0 commands containing 'focus hook --event compact-marker'` | a failed write: exit 1, one `Error: compaction marker not written: …` line, no traceback, no stdout |
| `…::test_marker_failures[exit-2-never-passed]` | AC-3 / D2 | `expected exactly one generated PreCompact command containing 'focus hook --event compact-marker'; got []` | the generated command maps an `rmx` exit 2 to 1 (as `_handoff_cmd` does) |
| `…::test_marker_is_per_context[subagent-PreCompact]`, `[subagent-compact]`, `[teammate-PreCompact]`, `[teammate-compact]` | AC-4 | `expected exactly one generated PreCompact command containing 'focus hook --event compact-marker'; got []` | an envelope with `agent_id` writes `marker.<agent_id>.json`; `last_marker(root, s, agent_id=…)` reads only it |
| `test_context_cost.py::test_loaded_rows[no-daemon]`, `[beside-held-writer]` | AC-5 | `the fan-out ran 0 commands containing 'rules loaded': []` | `rmx rules loaded` appends one D7 row per load to `<store>/instructions/ledger.jsonl`, no path text |
| `…::test_ledgers_share_one_helper[handoff]` | AC-6 | `D6/D7: an append at now did not reap rows past 7 days: [{… 'event': 'precompact', … 'ts': '2026-11-18T01:21:59'}]` | the handoff ledger's appends go through the shared helper, which reaps (at most daily) and keeps unreadable lines |
| `…::test_ledgers_share_one_helper[instructions]`, `[instructions-at-most-daily]` | AC-6 / D7 | `the fan-out ran 0 commands containing 'rules loaded': []` | as AC-5, through the same helper, 90-day keep, reap at most once a day on the knob clock; the view counts the `{` line |
| `…::test_loaded_failures[unwritable-ledger-dir]`, `[no-store]` | AC-7 | `expected exactly one generated InstructionsLoaded command containing 'rules loaded'; got []` | exit 1 + one line naming `<store>/instructions`; no project store → exit 0, no row, no store created, nothing in the global store |
| `…::test_instructions_view[text]`, `[json]` | AC-8 | `the fan-out ran 0 commands containing 'rules loaded': []` | `rmx telemetry --context` gains the `instructions` view (traps 5, 6) |
| `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` | D8 | `AssertionError: [('rules', 'loaded')]` | `("rules", "loaded")` in `verbs.INTERNAL_CLI` with the decision quote |

{#e-table}

## Mutations {#mutations}

Spec AC-9's eight, then RED's additions. Each must fail at least the named test.

| # | mutation (on the GREEN `src/` change) | must fail |
|---|---|---|
| M1 | the marker chained into the PreCompact save command | `test_hook_wiring.py::test_instruction_entries_follow_the_recorded_option[on]`, `[on-checkpoint-off]` |
| M2 | a marker written on `resume` (command accepts it; or matcher widened and command accepts it) | `test_hook_wiring.py::test_marker_by_event[resume]` |
| M3 | output on the marker entry's stdout | `test_marker_by_event[precompact]`, `[compact]`, `[clear]`; `test_marker_is_per_context[*]` |
| M4 | exit 2 passed through by the marker command | `test_marker_failures[exit-2-never-passed]` |
| M5 | `agent_id` ignored by the marker writer | `test_marker_is_per_context[*]` |
| M6 | path text written to a ledger row | `test_context_cost.py::test_loaded_rows[*]` |
| M7 | an unreadable ledger line skipped uncounted | `test_ledgers_share_one_helper[handoff]`, `[instructions]`, `[instructions-at-most-daily]` |
| M8 | the reap never run | `test_ledgers_share_one_helper[handoff]`, `[instructions]`, `[instructions-at-most-daily]` |
| M9 | a marker dispatch built inside `--event session-start` (D1) | `test_marker_by_event[compact-option-off]` |
| M10 | `clear` left out (matcher `compact` only, or the command ignores `clear`) | `test_marker_by_event[clear]`; `test_instruction_entries_follow_the_recorded_option[on]` |
| M11 | an unreadable marker read as None (not `unreadable`), or no stderr line | `test_marker_failures[unreadable]` |
| M12 | the marker also written as a ring event / into `focus.json` | `test_marker_failures[nothing-else-moves]` |
| M13 | a failed marker write exits 0, or prints a traceback | `test_marker_failures[unwritable-precompact]`, `[unwritable-compact]` |
| M14 | the instruction entries rendered whatever the option says | `test_instruction_entries_follow_the_recorded_option[off]`, `test_hooks_reproducible.py::test_instructions_option_is_recorded_and_checked[off]` |
| M15 | the per-event list ignored (every entry rendered when any event is listed) | `test_instruction_entries_follow_the_recorded_option[only-precompact]` |
| M16 | a plain `--apply` drops the recorded `instructions` | `test_instructions_option_is_recorded_and_checked[on]` |
| M17 | the reap runs on every append (no once-a-day bound) | `test_ledgers_share_one_helper[instructions-at-most-daily]` |
| M18 | the ledger row's `ts` from the wall clock, not the knob | `test_ledgers_share_one_helper[instructions]` |
| M19 | the loaded writer falls back to the global store (`_root()`), or creates a store, with no project store | `test_loaded_failures[no-store]` |
| M20 | an unwritable ledger directory exits 0 (or 2), or prints no line | `test_loaded_failures[unwritable-ledger-dir]` |
| M21 | a subagent's `last_marker` falls back to the session's marker | `test_marker_is_per_context[*]` |
| M22 | `agent_id` / `agent_type` dropped from a `loaded` row | `test_loaded_rows[*]`, `test_instructions_view[json]` |
| M23 | `("rules", "loaded")` left out of `verbs.INTERNAL_CLI` | `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` |
| M24 | the CLAUDE.md hash shown as a hash only (no name) | `test_instructions_view[json]`, `[text]` |

{#mutation-table}

## Traps for the lead's ruling {#traps}

Contracts the tests fix that the spec leaves open. GREEN does not start until these are ruled.

1. **The instruction ledger's clock knob** is `RMX_INSTRUCTIONS_NOW` (epoch seconds), beside
   the handoff ledger's `RMX_HANDOFF_NOW`. The tests set BOTH on every timed call, so a ruling
   for one shared knob would also pass; the lead names one. {#trap-knob}
2. **The handoff ledger gains reap-on-append** (at most once a day) through the shared
   helper. AC-6 says "an append reaps old rows from each (7 days, 90 days)"; D6 says the
   handoff ledger's behaviour does not change. Today its rows are reaped only when a handoff
   is written. `test_ledgers_share_one_helper[handoff]` follows AC-6: the PreCompact save's
   `precompact` row appended at now reaps an 8-day-old row. The reap at a handoff write stays. {#trap-handoff-reap}
3. **Row values.** Exactly D7's 13 keys, `null` where not applicable (`tool`; `agent_id` and
   `agent_type` in the main session); `event` = `"InstructionsLoaded"`; `outcome` =
   `"loaded"`; `type` = `memory_type` verbatim (`"Project"`); `cause` = `load_reason`
   verbatim; `v` an int; `ts` an ISO-8601 string (naive local like `handoff._now_ts`, or with
   an offset: both parse), taken from the knob clock; a unit's `unit_sha` is its entry's `sha`
   in `.claude/rmx-instructions.json`. A file row's `unit_sha` is not asserted. {#trap-row}
4. **The file hash** is `"file:" + sha256(file_path as the envelope spells it, UTF-8)` in full
   hex. The tests give resolved paths, so a writer that resolves first also passes; the view
   must match known files by hashing the resolved project path. {#trap-hash}
5. **JSON view shape**: `instructions = {"units": [{"unit", "name", "agent_type", "outcomes",
   "bytes", "last"}], "unreadable_lines": N}`, one entry per (unit, agent type);
   `agent_type` is `null` or `"main"` for the main session; `outcomes` maps outcome to
   count; `bytes` sums; `last` is the newest row's `ts` verbatim; `name` holds `CLAUDE.md` for
   the project CLAUDE.md hash (the unit id for a unit). {#trap-json}
6. **Text view**: one plain line per entry (`click.echo`, not a rich table that wraps) with
   the name, the outcome word, the bytes (plain integer; `1,234` also accepted), the last use
   to the minute (`T` or a space) and the agent type when not main. The tests set
   `COLUMNS=250`. {#trap-text}
7. **The marker command's event** comes from `hook_event_name`: PreCompact writes
   `precompact`; SessionStart writes `source` when it is `compact` or `clear`; anything else
   writes nothing, prints nothing, exits 0. The resume/startup cases hand the marker command
   that envelope directly (outside its matcher) to pin it. {#trap-event}
8. **The write-failure line** is 10.3 R4's wording, `Error: compaction marker not written: …`,
   exactly one non-empty stderr line. {#trap-error}
9. **"No store"** is a project with no `.refmatrix/` and no `REFMATRIX_ROOT` in the hook's env
   (cwd = the project). The writer must not fall back to the global store, where `_root()`
   lands, and must not create a store. Baking `REFMATRIX_ROOT='<root>'` into the command, as
   `_handoff_cmd` does, satisfies it. {#trap-nostore}
10. **The InstructionsLoaded matcher** is matched against `load_reason`: no matcher, or one
    that covers `path_glob_match`, `compact` and `session_start`. {#trap-matcher}
11. **`--instructions`** takes a comma-separated list and is recorded as a JSON list in
    `flags.instructions` (order not pinned); a plain `--apply` keeps it. {#trap-cli}
12. **The marker's `ts`**: an epoch number or an ISO-8601 string; both parse. The per-agent
    file is `marker.<agent_id>.json` with the id verbatim. {#trap-marker}
13. **No inheritance**: `last_marker(root, session, agent_id=X)` is None while only the
    session's `marker.json` exists. {#trap-inherit}
14. **The unwritable-ledger line** names `<store>/instructions` (either spelling); a line
    naming `.../instructions/ledger.jsonl` passes. {#trap-ledger-line}

## Not tested, and where P3 is silent {#gaps}

- **`load_reason: compact` was never observed.** P3's evidence holds only `session_start`,
  `include` and `path_glob_match`, and a subagent's CLAUDE.md-family loads carried no
  `agent_id` (only its path-rule loads did). AC-5's subagent CLAUDE.md `compact` envelope is
  built from the documented field set, not from a probe record
  ([[instruction-probes-2026-11-25#ac5]]). `memory_type` was observed only as `User` and `Project`. {#gap-p3}
- **Teammate form**: not observable in P3; built as the parent's `session_id` plus its own
  `agent_id` (bug-307's shape). {#gap-teammate}
- **Risk 1** (a hand run in a sandbox, pasting the marker file, the rows and the view) and
  **risk 8** (the deferral row at the merge) are the lead's and GREEN's, not tests. {#gap-risks}
- **D9's other known files** (a nested `CLAUDE.md`, the user-level files) are not exercised;
  only the project `CLAUDE.md` is shown by name. The reap's bound by the ledger's size is not
  measured. {#gap-d9}

## Fold RED for bsd-i1b2 r1 (c3df67a2) {#fold-r1}

rel: depends-on -> [[bsd-i1b2-r1-c3df67a2]]

Tests at `f5c0f85d` (on GREEN's `c3df67a2`, merged fast-forward). Lane `i1b2-fold-red`
(`test_hook_wiring.py`, `test_hooks_reproducible.py`, `test_context_cost.py`,
`test_compaction_handoff.py`): **4 failed, 150 passed**. The bsd's mutants were re-applied on
top of `f5c0f85d` (branches `fold-mut-A`/`B`/`C` in this clone) and run on the lane. {#fold-run}

| finding | test | at c3df67a2 | E line / kill |
|---|---|---|---|
| B1 | `test_context_cost.py::test_ledgers_share_one_helper[handoff-bad-ts]` | fails | `B1: the PreCompact save exits 1: … OverflowError: mktime argument out of range` (`handoff._row_epoch`) |
| B1 | `…[instructions-bad-ts]` | fails | ``B1: `rules loaded` failed on a planted row: 1 … OverflowError`` (`instructions.ledger_row_epoch`); the view half runs once the append survives |
| B1 (helper) | `…[helper-row-epoch-raises]` (added at `fb7e6291`, lane `i1b2-fold-red-helper`) | fails | `OverflowError: planted: mktime argument out of range` escapes `jsonl_ledger.append`; passes when the reap keeps that row, still reaps the past-keep row, writes the append and the stamp at `now` |
| G1 | `test_hook_wiring.py::test_marker_failures[no-store]` | passes | kills mutant A (lane `i1b2-fold-mutA`): `G1: the marker created a store: [… .refmatrix/stm/i1b2sess01.emitted …]` |
| G2 | `test_context_cost.py::test_ledgers_share_one_helper[append-waits-for-the-lock]` | passes | kills mutant B (lane `i1b2-fold-mutB`): `G2: the append did not wait for the held ledger lock (reached=False, exit=None, rows=[…])` |
| G3 | `…[handoff]` (the `reap` row assertion) | passes | kills mutant C (lane `i1b2-fold-mutC`): ``G3: want one `reap` row (rows >= 1) after the append-reap: []`` |
| S1 | `…[handoff-lone-surrogate]` | fails | `UnicodeEncodeError: 'utf-8' codec can't encode character '\udc80' … surrogates not allowed` (`jsonl_ledger.py:160`) |
| S3 | `test_hooks_reproducible.py::test_instruction_guards[check-recorded-unknown-event]`, `[apply-unknown-event]`, `[loaded-unreadable-file]` | pass | pin existing behaviour (no kill claimed) |
| M2 | `test_context_cost.py::test_instructions_view[unreadable-import]` | fails | `M2: an unreadable imported file is skipped uncounted; notes=[]` |

{#fold-table}

Contracts these add, for GREEN: G2 reads the lock file from `jsonl_ledger.lock_path` and
detects the child at the lock with `/usr/sbin/lsof -t`; M2 wants a note in
`instructions.notes` naming `extra.md` (and a text `note:` line naming it); B1's handoff case
wants the save's stdout to still hold "authoritative" and the planted row kept. {#fold-contracts}

### The reap stamp after a reap over a bad row (lead, B1ab) {#fold-stamp}

Test commit `bb2457e6`: both `*-bad-ts` cases now also assert that, after the append that
reaps over the planted row, `jsonl_ledger.stamp_path` holds `now` (so the next append does not
reap again) and the command's stderr says no reap error. Scratch commits in this clone, each
run on the lane over the whole `test_ledgers_share_one_helper`: {#fold-stamp-lead}

| scratch | what it is | result | E line |
|---|---|---|---|
| `2d8d86c6` (`fold-b1-base`) | `bb2457e6` + green's fix `ff7f8d18` | 8 passed | - |
| `9694aedb` (`fold-b1-base` + B1a) | the helper's catch-all around `row_epoch` removed | 1 failed | `[helper-row-epoch-raises]`: `the reap stopped at the raising row: ['raises', 'old', 'new'] reaped=0` (the bad-ts cases pass: both epoch functions still catch) |
| `e7133a0e` (`fold-b1ab`) | B1a + `handoff._row_epoch`'s `OverflowError` catch removed (green's B1ab) | 2 failed | `[handoff-bad-ts]`: `B1: the reap over the planted row left no stamp at 1795708795: absent`; `[helper-row-epoch-raises]` as above |

Logs: `i1b2-fold-b1-base.log`, `i1b2-fold-b1-B1a.log`, `i1b2-fold-b1-B1ab.log`. On
`c3df67a2` the bad-ts E lines are unchanged in reason (the handoff save exits 1; `rules
loaded` now fails first on its `Traceback` check). {#fold-stamp-result}

### Confirm-lite b2-c1-S1: a line nested past the recursion limit {#fold-deep-nest}

Tests at `4cc63a42` (docstring `f15be289`), on `18c5c149`, whose `src/` equals `aec4ccc1`'s.
`test_ledgers_share_one_helper[handoff-deep-nest]` and `[instructions-deep-nest]` plant one
line of 200,000 `[` and 200,000 `]` in a ledger with no reap stamp. To pass: the line is kept
in the file and counted as one unreadable line, by the ledger and by the view; the append
writes its row; the stamp is written at `now`, and no reap error is said; the PreCompact save
exits 0 and prints its instruction (handoff), `rules loaded` exits 0 (instructions); both views
render. The tests' own reader (`iu.ledger_rows`) counts a `RecursionError` as unreadable. {#fold-deep-nest-lead}

Lane `i1b2-fold-deep-nest` at `f15be289`, that test only: **2 failed, 8 passed**.
- `[handoff-deep-nest]`: `S1(c1): the PreCompact save exits 1: … jsonl_ledger.py, line 107, in _parse … RecursionError: Stack overflow (used 16352 kB) while decoding a JSON array from a unicode string`.
- `[instructions-deep-nest]`: ``S1(c1): `rules loaded` crashed on a planted line: … line 107, in _parse … RecursionError: …``.
{#fold-deep-nest-result}
