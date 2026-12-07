---
gmd: "0.1"
id: task-cf1-hook-report-surface
title: "Task CF1 (0904-CF1): a report on the prompt hook path reaches a surface someone reads"
tags: [task, class-fix, hooks, scan-prompt, recall, silent-failure, memory-index]
metadata:
  node_type: task
  status: approved
  kind: class-fix
  pop_row: 1p
  created: 2026-12-02
  updated: 2026-12-02
---

# Task CF1: a prompt-hook report reaches a surface {#root}

> POP row 1p · kind: class fix, RED and GREEN apart · rulings L429, L445, L456, L458 (approved; Q205-Q207 = a) · folds bug-497, bug-528 ·
> release: the one after 0.90.4, before its pass · read at `f149db09`.

rel: implements -> [[2026-12-01-pattern-scan-hook-stderr-not-a-surface#class-fix]]
rel: implements -> [[bsd-open-findings#open-table]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[finished-bugs#bug-497]]
rel: derives-from -> [[agent-brief-arch-cf1]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]
rel: amends -> [[task-26.10-feedback-class-map#d4-check]]

**Why.** The generated `rmx scan-prompt … 2>/dev/null || true` discards stderr, and at exit 0
Claude Code keeps a hook's stderr out of the model's context (`instructions.py` `_marker_problem`,
confirm-lite M-c), so the unmasked `rmx memory recall --stdin-json … --pack` loses its exit-0
warnings too. Three sightings (bug-256, bug-268, 0904-B2); each fix moved one
line to a record that only `rmx telemetry --context` or `rmx switch` prints, and the next author
wrote `err=True` again. The census (D1) finds 31 report sites on the two commands, plus bug-497's two; no twin reaches
a surface read without asking. {#why}

rel: derives-from -> [[finished-bugs#bug-256]]
rel: derives-from -> [[finished-bugs#bug-268]]

## D1. Census {#census}

Every stderr report the two generated UserPromptSubmit commands can print, at `f149db09`. Sites
and their callers come from `rg -n` over `src/`, none from the store's caller graph, whose
`calls` / `called_by` edges are stale (bug-526); re-checked by rg after the amendment. Twin =
where it is recorded today. A row: on demand only (`rmx telemetry --context` reads `query.log`
and the capture records).

| site (file:line) | says | twin today |
|---|---|---|
| `cli/scan_cmds.py:154` | `ClickException` from a `VerbError` (bad `RMX_HOOK_BUDGET_BYTES`), exit 1 | none |
| `cli/scan_cmds.py` (any uncaught) | traceback, exit 1 (bug-268's class) | none |
| `switches.py:276` (from `verbs.py:3228`) | switch marker UNREADABLE | switch log, `rmx switch` (L430) |
| `scan.py:1002` | STM composite build failed | `composite_error`, capture record (capture on) |
| `scan.py:1115` | supersede cycle | `supersede_cycles` on the row |
| `context.py:623`, `:850` | rerank skipped / failed | the bundle's `warnings` |
| `context.py:976` | grep backstop timed out (bug-337) | none |
| `stm.py:2016` | focus graph corrupt | `stm_error`, capture record |
| `stm.py:592` | pointer-error row not recorded | none |
| `use_observations.py:178` | hold-out skipped / rate unusable | `holdout_skipped` on the row |
| `use_observations.py:616`, `:883` | cue knob unparsable; ring unreadable | none |
| `telemetry.py:535` | event session not resolved | none |
| `telemetry.py:1619`, `:1654`, `:1657`, `:1662`, `:1668`, `:1677` | recall events not appended | none |
| `telemetry.py:1753`, `:1793` | delivered unspanned; held out unrecorded | none |
| `telemetry.py:2506` (`_capture_say`) | every capture failure | `errors.jsonl`, `capture:` line (dir writable) |
| `telemetry.py:2693` | capture_failed not counted | none |
| `recall.py:751`, `verbs.py:562` | logging WARNING, Python's lastResort handler | none |
| `cli/memory_cmds.py:987` | recall skipped (degrade, exit 0) | row outcome `skipped_budget` / `error` |
| `cli/memory_cmds.py:1001` (`_warn`, from `:1013`, `:1033`, `:1051`, `:1063`, `:1141`, `:1167`) | verb warnings, global rows omitted, context failed | `:1063` on the row; rest none |
| `cli/memory_cmds.py:1117` | reading the replica | none |
| `cli/memory_cmds.py:1543` | cue not recorded | `cue_error` on the row |
| `cli/__init__.py:1972` | memory-partition probe failed | none |
| `memory_index.py:852` (bug-497) | impression lesson names no memory file | none: stderr only |
| `memory_index.py:2192` (bug-497) | marked dir has no feedback map | `--check` only |

{#census-table}

Not reports in hook mode: `cli/memory_cmds.py:1011` (`--verbose` only), `:1173` (`--session-start`
only). Off these two commands (focus hook, save-state; `_counted` since I1.b3 or not reached):
`stm.py:326`, `:1150`, `:1192`, `:1384`, `:2203`, `:2210`, `stm_capture.py:323`,
`composite.py:208`, `telemetry.py:1995`. No site writes fd 2 directly. {#census-rest}

## D2. The reporter: one helper, held at the command {#reporter}

New engine module `src/refmatrix/hook_reports.py` (stdlib, `telemetry.invocation_source`,
`envknob`, `instructions` constants; no `verbs`, no `cli`: ADR 0006 L1, L2).

- `REPORTED = ("scan-prompt", "memory recall", "handoff remind")`: the generated prompt commands it covers (`handoff remind` added by L460: its one stderr source, the envelope parser, records a pointer-error row no surface prints).
- `@reported(command, root=<callable>)` wraps the click callback. Inactive unless
  `invocation_source() == "hook"`. Active: for the call `sys.stderr` is a tee (each write passes
  to the real stderr unchanged and is kept, the last 64 KiB). An exception leaving the callback
  is kept as one line (`Error: <message>` for a `ClickException`, as click prints it, else
  `<Type>: <message>`; a `SystemExit` with code 0 is none) and re-raised. At the end `record` runs; a
  failure inside the reporter is said on the real stderr and never changes stdout or the exit.
  The wrapper marks the callback (`__rmx_hook_reports__ = command`, for D6).
- `record(root, command, lines, *, exit)` is THE writer of `report` rows into
  `<store>/hook_failures.jsonl` (`instructions.HOOK_FAILURES_REL`): one row per distinct
  normalised line (digit runs and hex ids of 8+ to `#`, whitespace collapsed), `{ts, hook:
  command, kind: "report", event: "UserPromptSubmit", exit, stderr: <line cut at
  CAUSE_MAX_CHARS>, key: <normalised>}`, at most 3 per call (`more: N` on the third). Skipped
  when the file's last 64 KiB hold a row with the same `hook` and `key` within `EVERY_S` = 3600 s
  (`RMX_HOOK_REPORT_EVERY_S`, `envknob.env_float`). No store dir: nothing written, as `_counted`.

Why a tee and not a call per site: a line added later anywhere under the command is recorded too
(the class, not the site); 31 sites sit in 11 modules, most shared with CLI and MCP callers whose
stderr is a surface; every line stays byte-identical, so tests that pin one (e.g.
`test_a_lesson_id_that_names_no_memory_is_said_once_on_stderr`) stay green.
`switches.say_hook_report` keeps its log (L430's `rmx switch` surface); its line is now also
recorded. Rows hold stderr text as the wrapper's rows do (`.refmatrix/`, like `query.log`). {#reporter-body}

## D3. The surface and its cost {#surface}

- **SessionStart** (the report entry `rmx rules fire --event SessionStart` already renders in
  every managed render): `instructions.FAILURE_KINDS` gains `report`; `failure_report` says new
  report rows once, in ONE line: `rmx hook reports: N report(s) since <ts> (last: <command>:
  <line>), newest <ts>`. At most about 330 B, and only when a new row exists.
- **`rmx telemetry --context`**: the `hook_failures:` line adds `report N` (every row).
- **Said once.** `_said_rows` sums every kind this release knows. Found here: it ignores
  `handoff` (task 1k), so on the live state (258 rows, 70 `handoff`) it answers 83 and each
  SessionStart says 175 rows again. CF1 adds a kind, so it fixes the sum (R4).
- `hooks._add_failure_report_entry` also counts a REPORTED command as a producer. The render
  stays byte-identical (the agent ledger already renders the entry): no install drift.
- **No duplicate line.** The masked scan command is not `_counted`, so no `dispatcher` row for the
  same exit. The recall command is neither masked nor counted: its non-zero exit is Claude Code's
  hook error to the user; the row is what reaches the model. {#surface-body}

## D4. bug-333 {#bug-333}

The reporter never rewrites the file: one `O_APPEND` write per row, the wrapper's own discipline,
so it adds no lock race. The rate limit bounds it (at most 24 rows a day per distinct line). The
reap, the lock and an offset report state stay plan-33 33.2's (bug-333), which moves both writers
and the state onto `jsonl_ledger` together. {#bug-333-body}

rel: depends-on -> [[plan-33-consolidation-and-gc#steps]]
rel: related-to -> [[bug_registry#bug-333]]

## D5. bug-497: the index note {#bug-497}

`_map_findings` becomes the one judge both surfaces read (26.10 D4): (1) the impression map's
stale lessons are findings (`<id> names no memory`): `--check` exits 1 naming them and the note
line names them; `_say_stale_lessons`' one stderr line stays. (2) The missing feedback map in a
marked dir moves from `check_classes`' own branch into `_map_findings`, so the note says
`missing (N feedback memories)`. Effect: a marked dir with feedback and no map carries one note
line, at most `CLASS_LINE_CHARS`, until its map exists; flat dirs are unchanged. Not through the
reporter: the index is that path's surface, and save-state and the bridge are not REPORTED. {#bug-497-body}

## D6. The check {#check}

Rule: every `rmx` command a rendered UserPromptSubmit entry runs is `_counted` (its sink in the
command), REPORTED (its callback carries the mark), or on the test's named exempt list (`focus
hook --event input`: I1.b3's counted capture; `curator status`: its signal is stdout) (L460: the rule covers every command, masked or not, since Claude Code keeps a hook's exit-0 stderr from the model either way; `handoff remind` is REPORTED, not exempt); and a
render with a REPORTED command renders the SessionStart report entry. The walk covers every option
setting (the producer census's sweep). Planted must-fail: the render plus `rmx planted
2>/dev/null || true`; a REPORTED name whose callback has no mark. The pattern asked for a static
twin per `err=True` line; the rule is held at the command instead, which a new line cannot dodge. {#check-body}

## RED tests {#red}

Stores under a short `mkdtemp()` root; generated commands from `rmx install-hooks` with their
redirect (`tests/task21_1_support.py` `generated_cmd`, `run_hook_bytes`), SessionStart through its
generated entry (`instruction_units_support.session_report`). Real states only.

| # | test (file) | entry point | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_prompt_hook_report_reaches_session_start` [scan: corrupt focus graph; scan: unreadable store switch marker; scan: unwritable `injection-capture/`; scan: non-integer `RMX_HOOK_BUDGET_BYTES`, exit 1; recall: an exit-0 warning state RED shows at HEAD, e.g. `:1033`] (`tests/test_hook_reports.py`) | generated UserPromptSubmit command, then the SessionStart entry, then `rmx telemetry --context` | stdout and exit as at HEAD; one `report` row with the command and the line; one `rmx hook reports: 1 report` line naming it; `report 1` in telemetry; a second SessionStart says nothing | no `report` row in `hook_failures.jsonl` |
| R2 | `test_a_healthy_prompt_records_no_report` [scan, recall] (same file) | the generated commands, healthy store | no row, no SessionStart line | guard case, green at HEAD (no-noise) |
| R3 | `test_a_repeated_report_is_one_row_per_hour` [default, `RMX_HOOK_REPORT_EVERY_S=0`] (same file) | 3 generated scan calls, unwritable capture dir (its line names a new query id each call) | default 1 row; knob 0: 3 rows | 0 rows |
| R4 | `_SAID_ONCE_CASES["every-kind"]` in `test_a_failure_row_is_said_once_across_releases` (`tests/test_hook_wiring.py`) | the SessionStart entry | rows of all five kinds and this release's state: nothing said; one new `report` row said once as `report` | `every-kind: rows said again` |
| R5 | `test_every_prompt_hook_command_keeps_its_stderr` [each option setting, planted-masked, planted-unmarked] (`tests/test_hook_wiring.py`) | the rendered hook block | D6 | `ModuleNotFoundError: No module named 'refmatrix.hook_reports'` |
| R6 | `test_every_class_map_finding_is_on_the_note_line` [stale impression lesson × (save-state flat, bridge marked); missing feedback map × bridge marked] (`tests/test_memory_index.py`) | as named, then `rmx memory index <memdir> --check` | one `- index note:` line naming it; `--check` exit 1 naming it; one stale-lesson stderr line | stale: `--check` exit 0, `in sync`; missing map: no note line naming the map |

{#red-table}

Mutants GREEN kills: record only on a non-zero exit (R1); dedupe on the raw line (R3); a
`_said_rows` without `handoff` or `report` (R4); `failure_report` skipping `report` (R1); the walk
accepting a masked command (R5); the stale finding on stderr only (R6). GREEN also runs the two
generated commands once on a copy of the live catalog with a few real prompts and names every
line recorded: the noise R2 cannot see. {#mutants}

## Files {#files}

`src/refmatrix/hook_reports.py` (new); `cli/scan_cmds.py`, `cli/memory_cmds.py` (the decorator);
`instructions.py` (`FAILURE_KINDS`, `failure_report`, `_said_rows`); `hooks.py`
(`_add_failure_report_entry`); `telemetry.py` (`instructions_lines`); `switches.py` (docstring);
`memory_index.py` (`_map_findings`, `_class_sets`, `check_classes`). Tests: new
`tests/test_hook_reports.py`; `tests/test_hook_wiring.py`; `tests/test_memory_index.py`. No
`daemon.py`, `store.py` or hook command change. On approval ch-architect amends ADR 0007
`#dispatcher-failure` (hook reports share the file and the line). Registry: bug-497 fixed; a row
for the `_said_rows` defect (the lead's id); bug-256 and bug-268's Guard becomes R1, R5. {#files-body}

## Specs this changes {#specs-changed}

26.10 D4: the impression map's stale lesson is a finding, and the missing-map note prints in a
marked dir. Plan-33 33.2: `hook_reports.record` is a second writer to move onto `jsonl_ledger`,
with the `report` kind in its state. {#specs-changed-body}

## Questions {#questions}

Answered by L458 (the user, 2026-12-02): Q-a = Q205 (a), Q-b = Q206 (a), Q-c = Q207 (a); the `_said_rows` defect is bug-528. {#answers}

- Q-a: record every stderr line of the two commands, library noise included? **(a, rec)** yes: a
  line on a hook's stderr is a report or noise that should not print; (b) only lines starting
  `rmx`, `# rmx` or `Error:` (misses `context.py`'s rerank lines). {#q-a}
- Q-b: the `_said_rows` defect (175 live rows said again each SessionStart): **(a, rec)** fixed in
  CF1 (R4), which adds a kind; (b) a bug fix ahead of CF1. {#q-b}
- Q-c: the mod's push (verb host, `invocation=mod`; no `prompt.submit` caller in src at
  `f149db09`): **(a, rec)** out of CF1, its surface is the verb's `warnings`, plan-24's to carry;
  (b) a context-routed stderr tee in the host now. {#q-c}
