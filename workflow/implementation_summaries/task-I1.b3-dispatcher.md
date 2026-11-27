---
gmd: "0.1"
id: impl-task-I1.b3-dispatcher
title: "I1.b3 GREEN: the dispatcher (rules fire), its prefilter sidecar, once, the cap, counted failures, C13's hook half"
tags: [implementation-summary, plan-32, i1, instructions, dispatcher, hooks, once, budget]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
---

# I1.b3 GREEN: the dispatcher {#root}

rel: implements -> [[task-I1.b3-dispatcher]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#dispatcher]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#once]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#cap]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]
rel: derives-from -> [[i1b3-red-notes]]
rel: evidence-for -> [[instruction-probes-2026-11-25#dispatcher-cost]]
rel: derives-from -> [[bsd-i1b3-r1-7b6c8bef]]
rel: derives-from -> [[bsd-i1b3-c-5e70b201]]

GREEN for [[task-I1.b3-dispatcher]] on branch `task-I1.b3-dispatcher` (clone
`/Volumes/littlebig/refmatrix-i1b3-green`), on top of `5beefdd8` (RED `5ce65437` with I1.b2's
GREEN `c3df67a2` merged). Brief: `workflow/agents/green-i1b3.md` in the dev tree (untracked),
its `#rulings` on RED's 22 traps. Commits: `fa673178` (the build), `771204aa` (both tool entries rendered,
since reverted; the cost harness target), `ed5e0428` (CLI tree, `--instructions` help),
`fd87e50f` (AC-12), `8ee625d0` (telemetry producer map; channel order), `502637cd` (per-event
rendering, lead ruling [[#flag-trap1]]), `a1b3559c` (AC-12 on the final command); merges of
red-i1b3's follow-ups `ecee7d42` (`19a7f486`), `34c293dc` (`674bb373`), `a5ad7a30` (`a0a9b7ff`,
with `e958e960`), `b90e9ca1` (`208e465d`, RED notes), `95a6e30a` (master `5f1a93ce`: I1.b2
merged with its fold; one conflict, `tests/test_hook_wiring.py`'s import lines, resolved as
both `import os` and `import re`; `instructions.py`, `telemetry.py`, `jsonl_ledger.py`
auto-merged with the fold's changes and the dispatcher's intact). The r1 fold: [[#fold]]. Final sha: the commit
carrying this summary. `src/` plus the
regenerated CLI tree, the measurement and its harness; no test was written or edited. RED's 56
failing tests pass and RED's other 272 still pass; with RED's follow-ups merged, its 5 files
and `test_task25_1_recall_budget.py` are 471 passed, 1 xpassed at `a5ad7a30`. {#lead}

## What changed {#changes}

- **`src/refmatrix/shell_calls.py` (new; trap 21).** The tokenizer (`segments`,
  `strip_prefix`, `resolve_dir`) moved out of `cli.py` unchanged, plus ONE walk, `calls(cmd,
  cwd)`: every simple command with the directory its `cd`/`pushd` left it in, its leading
  `NAME=value` assignments, and for git the verb and the repo each `-C` moved it to.
  `cli._git_milestone_calls` is now that walk filtered to the milestone verbs (the filter stays
  on bug-318's side); 26 command lines gave identical output old vs new
  (`/private/tmp/claude-501/eqcheck.py`). {#c-shell}
- **`src/refmatrix/instructions.py`.** `effective_targets` (D3): one target per simple command,
  moved by `cd X &&`, `git -C X`, `--root X`, `REFMATRIX_ROOT=X` (a store root counts as its
  tree); `decide` judges `where`/`when` on any target, so the fixture runner and the dispatcher
  still share one decision. `_git` takes a `deadline`; `BudgetExceeded` names the budget.
  `delivery_event`/`delivery_prefilter`/`render_sidecar` (D2: `<event>\t<ERE>` per tool event
  a unit delivers on), `delivery_events` (the render's rule, trap 1).
  `once_dir`/`once_suppresses`/`write_once` (D5: one file per (context, unit, sha) under
  `stm/<session>.emitted/instructions/`, b2's `emitted_dir`; reset by the context's own
  `last_marker`; unreadable marker = now; no store → `$TMPDIR/rmx-instructions-once/`). `pack`
  (D6: by decision order, labelled, pointer line `id … read <file>#<anchor>`). `fire` (D3-D7):
  decides one unit at a time (an unreadable `when:` allows that unit and counts), deny > ask >
  gate > context > post, a gate delivered only after its once entry is written, D7 rows
  (`denied`, `asked`, `gated`, `injected`, `suppressed_once`, `dropped_bytes`, `error`; no
  command or path text). `failure_report` (D8, D9): the two report lines, once per count,
  state in `<store>/.hook_failures.reported.json`. No path prints `allow`. {#c-instructions}
- **`src/refmatrix/hooks.py`.** `INSTRUCTION_EVENTS` gains PreToolUse and PostToolUse. `_counted`
  (D8, the one wrapper): stdout passes through, stderr is captured and re-said, a non-zero exit
  appends ONE `hook_failures.jsonl` row (`ts`, `hook`, `kind`, `event`, `exit`, `stderr` = last
  line, JSON-escaped in bash 3.2), then `exit 0` always. `_capture_cmd` (D9): the four capture
  commands' one rendering site, byte-identical to base with the option off, `_counted` with it
  on. `_dispatch_cmd` (D2): `J=$(cat)`, the sidecar line read with `read` (builtins),
  `[[ $J =~ $P ]]` status 1 exits, anything else goes to `rmx rules fire` through
  `_counted`; `timeout` 10. `_report_cmd`: the SessionStart entry, its `rmx`-not-on-PATH line.
  The sidecar is a generated artifact: rendered, written, removed when stale, checked by
  `--check`. {#c-hooks}
- **`src/refmatrix/hook_budget.py`.** `instruction_pre` 6,000 B, `instruction_post` 4,000 B, each
  with its command row; both on `_NON_R0_EVENT_CHANNELS` (R0 did not probe the tool events).
  **`src/refmatrix/telemetry.py`**: `hook_producer` maps `rules fire --event
  PreToolUse|PostToolUse` to them, so `by_producer` reads the dispatcher's bytes. {#c-budget}
- **`src/refmatrix/cli.py`.** `rmx rules fire --event PreToolUse|PostToolUse|SessionStart`
  (prints the decision, then any problem as ONE `Error:` line, exit 1, for `_counted` to
  count); `_CLI_T0` (the budget counts the CLI's import). `focus hook`'s capture body: an
  `OSError` is one `Error: focus hook <e>: STM not written: …` line, exit 1.
  **`src/refmatrix/stm.py`**: `_write_inflight` raises (C13, trap 17). **`verbs.py`**:
  `("rules", "fire")` in `INTERNAL_CLI`. {#c-cli}

## Trap 1 against RED's AC-10 helper, ruled {#flag-trap1}

Trap 1 says a tool event's entry renders when a unit's outcome LANDS on it. RED's AC-10 helper
(`_through_the_command`) fired the PostToolUse entry for every PreToolUse fixture
(`sample-deny` alone), so under trap 1 it raised `D1: expected exactly one … got []` (seen at
`fa673178`, log `i1b3-green-r1`, 16 failures). `771204aa` rendered both tool entries whenever
any unit delivered, with a `:none` sidecar line for the idle one; flagged to the lead. **Lead
ruling: D1 and trap 1 win, the helper is wrong** (a deny-only project saves one bash spawn per
tool call). `502637cd` reverts to per-event rendering and drops the `:none` line (an entry now
exists only for an event with a sidecar line). red-i1b3 changes the helper and pins that a
deny-only project renders no PostToolUse entry; merged at `34c293dc` (`674bb373`) and
`a5ad7a30` (`a0a9b7ff`: M2's fixture compiles a unit for each tool event).

## Lane logs {#logs}

| log | sha | files | result |
|---|---|---|---|
| `i1b3-green-s0` | `5beefdd8` | RED's 5 files | 56 failed, 272 passed (step 0; E line in [[#step0]]) |
| `i1b3-green-r1` | `fa673178` | RED's 5 files | 16 failed (AC-10, [[#flag-trap1]]), 312 passed |
| `i1b3-green-r2` | `771204aa` | RED's 5 files | **328 passed** |
| `i1b3-green-verify-0/1/2` | `ed5e0428` | 194 files: every test importing a changed module or running `rmx`, the nine guards | 1035 passed; 3 failed, 1245 passed, 1 xpassed; 1305 passed, 1 skipped |
| `i1b3-green-final` | `34c293dc` | 67 files: [[#final-set]] | 1 failed, 1804 passed, 1 skipped, 1 xpassed: M2's fixture had only a Post-landing unit (red-i1b3 fixed it, `a0a9b7ff`) |
| `i1b3-green-final-m2` | `a5ad7a30` | RED's 5 files + `test_task25_1_recall_budget.py` | **471 passed, 1 xpassed** |
| `i1b3-fold-verify-0` / `-1` | `94c6c95e` (the r1 fold, H1.b merged) | 90 files ([[#fold-verify]]) | **1224 passed, 1 skipped** / **1140 passed, 1 xpassed** |
| `i1b3-green-postmaster` | `95a6e30a` (master `5f1a93ce` merged: I1.b2 with its fold) | RED's 5 files, `test_task25_1_recall_budget.py`, `test_context_cost.py`, `test_compaction_handoff.py`, the nine guards | **775 passed, 1 xpassed** |

Step 0: at `5beefdd8` 55 of the 56 failed with `ValueError: instructions: unknown event
'PreToolUse' (known: PreCompact, SessionStart, InstructionsLoaded)`, where RED's notes
(`i1b3-red-r2a`, before I1.b2's `src/`) read `D1: expected exactly one … dispatcher command
…; got []`: b2's option validation (`hooks.parse_instruction_events`) runs before RED's
assertion. The 56th (verb parity) read `AssertionError: [('rules', 'fire')]`, as RED wrote.
Reported before any code; the lead ruled it b3's own missing piece (D1: the option must know
the tool events). {#step0}

The 3 verify failures are `tests/test_task25_1_recall_budget.py`, all from D6's two channels:
`test_ma_…[no-event]` used `"recall_state": 9_000,\n}` as a source anchor (fixed src-side in
`8ee625d0`: the channels sit before it); `test_r1_hook_budget_table_names_every_channel_…` and
`test_m2_by_producer_counts_every_hook_producer` pin the old 8-channel set and need a test edit
(sent to the lead with the rows to add; red-i1b3 extended them at `7a74f065`, merged).
`./scripts/lint-gmd.sh`: 0 errors. {#verify-failures}

The final set at `34c293dc` covers what changed since `ed5e0428` (`git diff --stat ed5e0428
34c293dc -- src`: `hook_budget.py`, `hooks.py`, `instructions.py`, `telemetry.py`): every test
file from `grep -rlE "refmatrix\.(hooks|instructions|telemetry|hook_budget)\b|from refmatrix
import .*\b(hooks|instructions|telemetry|hook_budget)\b|from refmatrix\.(hooks|instructions|telemetry|hook_budget)
import|instruction_units_support" tests --include='test_*.py'`, the nine repo guards, the files
that drive them through a subprocess (`grep -rlE 'install-hooks|install_hooks|rules", "fire|telemetry",
"--context|"telemetry"'`, 6 more), and RED's 5 files with `test_task25_1_recall_budget.py`,
`test_repo_hooks_in_sync.py`, `test_docs_generated.py`: 67 files. The first list was 30 and
missed importers; the lead caught it before the run got a slot. {#final-set}

## Mutations {#mutations}

Each applied ALONE to `34c293dc` (the merged sha, per-event rendering) on its own `mut-M<n>`
branch in the clone, run on the lane against the tests RED named; the task branch's `src/` was
checked clean after each restore and `__pycache__` cleared after the batch. Logs
`i1b3-mut-M<n>`. **30 of 30 killed, none hung** (the slowest, M17, fails by `TimeoutExpired` at
the entry's own `timeout` in 24 s). M1 (first literal only) dies on `[hit]`, a delivered gate,
and on `[literal-only]`; the AC-10 projects hold one literal per event, so M1b (the other form
RED named: JSON-quoted literals) was added and dies on all six AC-10 `fire[0]` cases. M28
renamed the key instead of deleting it (a quoting slip in the mutant script); the E line names
`('rules', 'fire')` missing, the stated reason. M2 dies on `test_never_allows` only:
`test_probe_gated_modes`' Pre calls miss the prefilter and never reach Python.

| # | mutation | sha | result | killed by (first E line) |
|---|---|---|---|---|
| M1 | prefilter tests only the first literal of the event | `7d8cc0e6` | 2 failed, 29 passed | `test_prefilter_starts_no_process[hit]` +1: AssertionError: a matching call never reached 'rmx rules fire': '' |
| M2 | `permissionDecision: allow` printed when nothing is chosen | `b6793e62` | 1 failed, 1 passed | `test_never_allows`: AssertionError: D4: an allow in the output: b'{"hookSpecificOutput": {"hookEvent |
| M3 | `_counted` passes the exit through (`exit $s`) | `44bd6411` | 5 failed | `test_failures_allow_and_are_counted[no-table]` +4: AssertionError: ('no-table', 1, 'Error: rules fire PreToolUse: the compiled tabl |
| M4 | once key without the agent id (`_ctx` = main) | `f24d34f4` | 2 failed, 4 passed | `test_gate_once[subagent-own]` +1: AssertionError: no deny: stdout empty; stderr '' |
| M5 | marker ignored by once | `ff04ca55` | 3 failed, 3 passed | `test_gate_once[after-marker]` +2: AssertionError: no deny: stdout empty; stderr '' |
| M6 | a gate delivered although its once entry was not written | `2a46b533` | 2 failed, 1 passed | `test_gate_never_denies_twice[once-dir-read-only]` +1: AssertionError: first call, once entry unwritable: blocked: '{"hookSpecificOutpu |
| M7 | overflow printed whole (no cap) | `f8476289` | 1 failed | `test_overflow_becomes_a_pointer`: AssertionError: 6198 |
| M8 | `_counted` appends no row | `fbfe302f` | 8 failed, 2 passed | `test_failures_allow_and_are_counted[no-table]` +7: AssertionError: D8: want ONE counted failure; rows [] |
| M9 | `2>/dev/null || true` kept on the capture entries under the option | `8cfc9f5e` | 5 failed, 1 passed | `test_capture_failures_are_counted[input]` +4: AssertionError: D9: the input capture entry is still masked under the option: ex |
| M10 | envelope `cwd` as the only target | `05c9d272` | 5 failed, 4 passed | `test_deny_who_where[cd-mkdtemp]` +4: AssertionError: cd-mkdtemp: expected nothing, got b'{"hookSpecificOutput": {"hoo |
| M11 | `who: subagent` matches the main session | `0061b074` | 1 failed, 8 passed | `test_deny_who_where[main]`: AssertionError: main: expected nothing, got b'{"hookSpecificOutput": {"hookEvent |
| M12 | once key without the unit sha | `42457947` | 1 failed, 5 passed | `test_gate_once[changed-sha]`: AssertionError: no deny: stdout empty; stderr '' |
| M13 | unreadable marker read as no marker | `142970ca` | 1 failed, 5 passed | `test_gate_once[unreadable-marker]`: AssertionError: no deny: stdout empty; stderr 'rmx: compaction marker /private/t |
| M14 | a subagent's marker read as the session's | `68194b01` | 1 failed, 5 passed | `test_gate_once[subagent-marker]`: AssertionError: no deny: stdout empty; stderr '' |
| M15 | no store: once entry under the baked root (creates the store) | `79e5233e` | 1 failed, 2 passed | `test_gate_never_denies_twice[no-store]`: AssertionError: D5: the once entry did not land under the hook's TMPDIR /private |
| M16 | `RMX_RULES_FIRE_BUDGET_S` ignored | `43c96085` | 1 failed, 1 passed | `test_dispatch_is_bounded[knob]`: AssertionError: the dispatcher's budget did not stop it (took 2.15 s): {'ts': 17 |
| M17 | `when:` git call without a timeout | `f4412225` | 2 failed | `test_dispatch_is_bounded[knob]` +1: subprocess.TimeoutExpired: Command '['/bin/bash', '-c', 'export RMX_INVOCATION_S |
| M18 | report said on every SessionStart | `e46afcef` | 8 failed, 1 passed | `test_failures_allow_and_are_counted[no-table]` +7: AssertionError: D8: said twice for one count: 'unowned_in_root=2 (see rmx recall |
| M19 | report never said | `bd3f4372` | 8 failed, 1 passed | `test_failures_allow_and_are_counted[no-table]` +7: AssertionError: D8: want one dispatcher-failed line at SessionStart: 'unowned_in |
| M20 | the no-rmx preamble line removed | `815dec8f` | 1 failed, 4 passed | `test_failures_allow_and_are_counted[no-rmx]`: AssertionError: D8: want one SessionStart line saying rmx is not on PATH: [] |
| M21 | capture rows counted as dispatcher rows | `99f6772d` | 4 failed | `test_capture_failures_are_counted[input]` +3: AssertionError: D9: want one capture-failures line at SessionStart: "unowned_in_ |
| M22 | `_counted` capture rendering with the option absent | `1f0819ac` | 4 failed, 7 passed | `test_capture_failures_are_counted[input]` +3: AssertionError: ('input', [('UserPromptSubmit', 'export RMX_INVOCATION_SOURCE=ho |
| M23 | `_write_inflight` swallows OSError again | `26bf1bea` | 1 failed, 3 passed | `test_capture_failures_are_counted[tool-pre]`: AssertionError: D9: an unwritable stm/ was not counted once: []; stderr '' |
| M24 | no `post` delivery at PostToolUse | `5faeea75` | 2 failed, 24 passed | `test_probe_gated_modes` +1: AssertionError: fallback post: nothing at PostToolUse; b'' |
| M25 | `matcher: Bash` on the tool entries | `ea32ed94` | 6 failed | `test_prefilter_starts_no_process[bash-miss]` +5: AssertionError: D1: PreToolUse dispatcher has a matcher: {'matcher': 'Bash', 'ho |
| M26 | command text in a ledger row's `cause` | `e2f29d31` | 4 failed, 5 passed | `test_deny_who_where[subagent]` +3: AssertionError: D7: command or path text in the ledger |
| M27 | pointer line without its file | `9e563d15` | 1 failed | `test_overflow_becomes_a_pointer`: AssertionError: D6: want one pointer line naming cap-c and its file: 'capfill ca |
| M28 | `("rules", "fire")` key renamed out of `INTERNAL_CLI` | `48e67015` | 1 failed | `test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision`: AssertionError: [('rules', 'fire'), ('rules', 'zz-fire-dropped')] |
| M29 | the dispatcher opens the store (`Store(root).init()`) | `b28a271a` | 1 failed, 8 passed | `test_deny_who_where[subagent-beside-held-writer]`: AssertionError: no deny: stdout empty; stderr 'bpkF/src/refmatrix/backend.py", l |
| M1b | prefilter literals JSON-quoted (`"rmfoo"`) | `ad11cb78` | 8 failed, 23 passed | `test_packaged_unit_fixtures[sample-context/fire[0]]` +7: all six AC-10 `fire[0]` cases, `[hit]`, `[literal-only]` |


## The ch-bsd r1 fold {#fold}

[[bsd-i1b3-r1-7b6c8bef]] (DIRTY, 3B/7G/4S/5M at `7b6c8bef`). red-i1b3 wrote the killing tests
(`84725029`, `9e9ef883`, `fdbf3a37`, `39a84b84`; seen failing at `84725029`); the src fold is
`7512cb94` + `3dbf6742` (wrap), `c699ae8f` + `a25ff952` (S4's shape: the lead ruled the object
shape final). Merged in: master `68b3ad76` (H1.b) as `d084848c`, with no conflict in `src/`
(H1.b's pack gate, `not selected` line and D7 path are all present; the only master lines
dropped are those I1.b3 replaces: the four capture definitions, the events tuple, `rel !=
COMPILED_REL`); RED's fold as `c16003f0`, one test conflict in `tests/test_hooks_reproducible.py`
(H1.b's and RED's `test_check_classes` cases, both kept); `39a84b84` as `94c6c95e`, the sha
every fold run below used; RED's logs `36b21633` after them. Each docstring names its finding.
{#fold-lead}

- **B1** `instructions.once_suppresses`: an unreadable marker resets against the marker
  FILE's mtime, or against nothing when that cannot be read; never `now`, so a gate's retry
  passes. Real run with `marker.json` = `{`: call 1 gated, calls 2 and 3 nothing. {#fold-b1}
- **B2** `instructions.fire`: items sorted by (precedence, -priority, id) across entries before
  the outcome is chosen and packed. {#fold-b2}
- **B3** `hooks._add_instruction_entries`: the SessionStart report entry renders whenever the
  option lists any event (counting is on then), not only with SessionStart. {#fold-b3}
- **S1** `instructions.effective_targets(env, command_ere)`: only the simple commands the
  bind's `match.command` hits count (their assignments and words joined); none hit → all, as
  before. `(cd /n && zapstore --all) && ls` from `/s`: `['/n']`, was `['/n', '/s']`. {#fold-s1}
- **S2** `stm.Stm._write_inflight`: temp `.<name>.<pid>.tmp`; the read-modify-write race is
  bug-332. {#fold-s2}
- **S4** `telemetry.instructions_view`: `hook_failures` = `hook_failures_view` {rows,
  dispatcher, capture, unreadable_lines, last, last_cause}; the text gains `hook_failures: N
  (dispatcher D, capture C), U unreadable line(s), last <ts>: <cause>`. {#fold-s4}
- **M1** `instructions.CAUSE_MAX_CHARS` = 200 in `_row_cause` and in `hooks._counted`; the
  wrapper cuts BEFORE escaping, so a cut never splits an escaped pair (a 300-char line with `"`
  and `\` gave valid JSON, 200 chars). {#fold-m1}
- **M3** `instructions._validate_bind`: a prefilter holding any character below 0x20 is
  refused, the refusal names `prefilter`. {#fold-m3}
- **G1-G7**: no src change; RED's tests kill each reviewer mutant (table below). S3 is bug-333
  and M2, M4, M5 are noted in the report; none is folded here. {#fold-g}

Verify at `94c6c95e` (logs `i1b3-fold-verify-0`, `-1`): 90 files, every test importing
`hooks`, `instructions`, `telemetry`, `hook_budget`, `stm` or `shell_calls`, the subprocess
callers, the nine guards, RED's files, `test_task25_1_recall_budget`, `test_context_cost`,
`test_compaction_handoff`, `test_repo_hooks_in_sync`: **1224 passed, 1 skipped** and **1140
passed, 1 xpassed**, 0 failed. {#fold-verify}

Fold mutants, each alone on `mutf-<id>` off `94c6c95e` (checked: every mutant's parent is
`94c6c95e`), run on six files (`test_instruction_dispatch`, `test_instruction_units`,
`test_hook_wiring`, `test_hooks_reproducible`, `test_repo_hooks_in_sync`, `test_context_cost`); the task branch's `src/`
checked clean and `__pycache__` cleared after. **14 of 14 killed, each only by the test named
for it.** Logs `i1b3-fmut-<id>`. {#fold-mut-lead}

| mutant | change | sha | result | killed by |
|---|---|---|---|---|
| X1 | a `[[ =~ ]]` exit 2 read as a miss | `cd9d9057` | 1 failed, 298 passed | `test_sidecar_faults_still_decide[bad-pattern]` |
| X2 | a missing sidecar not counted | `38a63e94` | 1 failed, 298 passed | `test_sidecar_faults_still_decide[missing]` |
| X3 | a stale sidecar not removed at `--apply` | `05579c30` | 1 failed, 298 passed | `test_check_classes[sidecar-stale-removed]` |
| X4 | sidecar drift read as generated | `e319c67a` | 1 failed, 298 passed | `test_check_classes[sidecar-drift]` |
| X5 | `"` not escaped in the failure row | `91f37593` | 1 failed, 298 passed | `test_failures_allow_and_are_counted[quoted-stderr]` |
| X6 | unreadable lines never reported | `c6f9d610` | 1 failed, 298 passed | `test_failures_allow_and_are_counted[bad-row]` |
| X9 | the PostToolUse dedupe removed | `d0ea36ab` | 2 failed, 297 passed | `test_post_delivery_is_once[writable]`, `[once-dir-read-only]` |
| X10 | a missing sidecar passes `--check` | `e28414b3` | 1 failed, 298 passed | `test_check_classes[sidecar-missing]` |
| X11 | an unreadable once entry suppresses | `83350651` | 1 failed, 298 passed | `test_gate_once[corrupt-entry]` |
| X14 | `--root=X` not followed | `223a697b` | 1 failed, 298 passed | `test_deny_who_where[root-eq-flag-no-store]` |
| B1n | unreadable marker = `now` (the bug) | `ca89a2f6` | 1 failed, 298 passed | `test_gate_once[unreadable-marker]` |
| B2m | no cross-entry sort | `fde93af6` | 1 failed, 298 passed | `test_overflow_becomes_a_pointer[reversed]` |
| B3m | report only when SessionStart is listed | `7efd6591` | 1 failed, 298 passed | `test_capture_failures_are_counted[input-PreToolUse-only]` |
| S1m | every command's target counts | `bee58a2a` | 1 failed, 298 passed | `test_deny_who_where[subshell-cd-no-store-then-ls]` |

{#fold-mutations}

## Fold 2: the confirm-lite's M-b and M-c {#fold2}

[[bsd-i1b3-c-5e70b201]] (0 BULLSHIT, 2 GATE, 3 MEH at `5e70b201`). The GATEs (c-G1: Y7/Y8 on
S1's hit text; c-G2: Y15, a subagent's unreadable marker) are test gaps: red-i1b3's guards
(`5bdb936d`, logs `cb50062c`) pass at `5e70b201` and kill Y7, Y8 and Y15. M-a (a quoted `$(...)`
over-denies) is left for I1.c. src: `412edb52`, `7291cfe6`, `6ee931a8`; RED merged as
`266acb22`. {#fold2-lead}

- **M-b** `hooks._counted`: the cause is cut at 200 BYTES (`LC_ALL=C`, whatever the hook's
  locale), then a trailing partial UTF-8 sequence is dropped by a bash `case` on the lead and
  continuation byte ranges (no process), before the escaping. A 200-byte cut through `é`:
  the row parses under both `C` and `en_US.UTF-8` (stderr 199 chars, exit 4). {#fold2-mb}
- **M-c** `stm.last_marker`: an unreadable marker's ts is the file's mtime (0 when the stat
  fails: it resets nothing), and its message says so ("read as a compaction at its mtime N");
  `say=False` reads it without the line. `instructions.fire` reads the context's marker ONCE
  per call (`context_marker`, quietly), passes it to every `once_suppresses`, and counts an
  unreadable one as one failure (`_marker_problem`): it prints its decision, exits 1, and the
  wrapper passes the decision through, exits 0 and writes ONE row (path (b), kept by the lead:
  one writer for the failure ledger). The second read and its second stderr line are gone
  (the lead: a duplicated line is paid in tokens in every SessionStart report). {#fold2-mc}

Real run through the installed PreToolUse command, `marker.json` = `{`:

| call | exit | decision | new rows | stderr lines | marker mentions in the row |
|---|---|---|---|---|---|
| `rmfoo --all build/` | 0 | deny | 1 | 1 | 1 |
| `shipit --prod` | 0 | deny (gate) | 1 | 1 | 1 |
| `shipit --prod` again | 0 | nothing (the retry passes) | 1 | 1 | 1 |

The row: `Error: rules fire PreToolUse: the compaction marker <path>/marker.json is unreadable;
once entries reset on its mtime (the next compaction rewrites it)`. A prefilter miss (`ls -la`)
starts no Python and counts nothing. {#fold2-real}

Runs at `266acb22`: `i1b3-f2-green-a` (`test_instruction_dispatch.py`,
`test_task25_1_recall_budget.py`, `test_verb_parity.py`) **359 passed, 1 xpassed**;
`i1b3-f2-green-b` (`test_instruction_units.py`, `test_hooks_reproducible.py`,
`test_hook_wiring.py`) **192 passed**. Mutants, each reverting one fix, on
`test_instruction_dispatch.py` only:

| mutant | change | sha | result | killed by |
|---|---|---|---|---|
| Mb | the trailing-partial trim removed | `46172e5c` | 1 failed, 50 passed | `test_failures_allow_and_are_counted[multibyte-cut]` |
| Mc | `_marker_problem` never reports | `f7e83d10` | 1 failed, 50 passed | `test_gate_once[unreadable-marker-is-counted]` |

{#fold2-runs}

RED's M-c additions (`5977c27e`, logs `ec0aaf49`, merged as `ba340a23`): both M-c cases assert
the cause names the marker once and stderr has one line, plus
`test_gate_once[unreadable-marker-deny-still-denies]`; they fail on `7291cfe6` (2 stderr lines).
`i1b3-f2-green-c` (`test_instruction_dispatch.py` at `ba340a23`): **52 passed**. {#fold2-red2}

## AC-12 {#ac-12}

[[instruction-probes-2026-11-25#dispatcher-cost]]: the generated PreToolUse dispatcher's miss
path at `34c293dc`, 200 runs each: medians **4.47** and 5.28 ms (p95 5.59 / 6.05, floor 2.61 /
2.87), load 8.0-8.1; b0's gate hook in the same minutes 4.57 and 4.63 ms. **Band: at most
10 ms, the form stands with no `if`.** {#ac-12-band}

## The real run (risk 1) {#real}

A sandbox project under `/private/tmp/claude-501/rr.ycMC` (own `HOME`, `TMPDIR`, store dir; the
dev `rmx` by a `$HOME/bin` shim). `rmx install-hooks --no-git --no-briefing --no-agent-env
--no-search --apply --force --instructions PreCompact,SessionStart,InstructionsLoaded,PreToolUse,PostToolUse`
wrote `settings.json`, the table and `.claude/rmx-instructions.prefilter`
(`PreToolUse\trmfoo|shipit|zapstore`, `PostToolUse\tmigrations/`); `--check`: `hooks in sync`,
`generated .claude/rmx-instructions.prefilter`. Then the INSTALLED commands, by `/bin/bash -c`:

```
--- deny (sample-deny): exit 0
stdout: {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "[rmx rule: sample-deny]\nSAMPLE-DENY-TEXT: `rmfoo --all` removes every build directory, the shared cache included.\n\nInstead: `rmfoo build/` (one directory at a time)."}}
--- gate, first call (sample-gate): exit 0
stdout: {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "[rmx checklist: sample-gate]\n1. SKILL-CHECKLIST-SENTINEL: run `shipit --dry-run` and read its plan.\n2. Tag the release commit."}}
--- gate, the same call again: exit 0
stdout: (empty)
--- non-matching call: exit 0
stdout: (empty)   stderr: (empty)
--- subagent deny behind cd into the store: exit 0
stdout: {"hookSpecificOutput": {... "permissionDecision": "deny", "permissionDecisionReason": "[rmx rule: dispatch-deny-sub-store]\nDISPATCH-DENY-TEXT: ..."}}
--- subagent behind cd out of the store: exit 0
stdout: (empty)
--- old rmx (exit 2) on a deny call: exit 0
stdout: (empty)   stderr: Usage: rmx [OPTIONS] COMMAND [ARGS]... / Error: No such command 'rules'.
--- SessionStart report: exit 0
stdout: rmx rules: dispatcher failed 1 time since 2026-11-26T04:17:49-08:00 (last: Error: No such command 'rules'.)
--- SessionStart report, again: exit 0
stdout: (empty)
```

Ledger: `denied sample-deny` (agent null), `gated sample-gate`, `suppressed_once sample-gate`
(cause `once`), `denied dispatch-deny-sub-store` (agent `a1`/`ch-implementer`), each with its
compiled sha and no command or path text. `hook_failures.jsonl`: one row `{"hook": "rules fire
PreToolUse", "kind": "dispatcher", "exit": 2, "stderr": "Error: No such command 'rules'."}`. Once
entry: `stm/rr-sess-1.emitted/instructions/main.sample-gate.fdee7ea54e52b4c2.json`. {#real-run}

## Self-audit {#self-audit}

```
1 real:     rmx install-hooks --apply --instructions … in a sandbox, then the installed
            PreToolUse / SessionStart commands by /bin/bash -c → [[#real-run]] (deny, gate, gate
            suppressed, miss, cd moves, old rmx counted at exit 0, report once).
2 wiring:   every dispatch test fires the GENERATED command by /bin/bash -c
            (iu.fire_dispatch / run_entry); AC-10 sends each fixture envelope through it;
            AC-8 fires the generated capture commands; test_verb_parity reaches the click tree.
3 census:   PreToolUse producers: focus tool-pre (counted under the option), the handoff gate
            (_handoff_cmd, no matcher), enforce-test-to-file / enforce-rmx-grep (matcher Bash),
            this dispatcher. Two may deny one call (handoff gate + a unit); each runs its own
            entry and fails open alone (_counted / bug-308 mapping). Capture renderings:
            grep "focus hook --event" src → one site, hooks._capture_cmd. Milestone callers of
            the moved walk: cli.py:2095, 2426, 2480 (all through _git_milestone_calls). Envelope
            forms: main, subagent, teammate (AC-1/AC-3), no store (AC-4); tools Bash, Edit
            (AC-2, AC-5); Write and Agent are cwd-targeted (no `command`), not tested.
4 bound:    miss: no process but `cat`. Hit: one rmx; it reads the table, the sidecar, the once
            file and the marker; per `when:` clause at most one git per distinct target, each
            min(2 s, budget left); budget = 9 s from cli import (RMX_RULES_FIRE_BUDGET_S);
            entry timeout 10 s; no daemon call, no retry. Worst case 10 s (Claude Code kills
            it); measured AC-9 knob/default pass under the entry timeout.
5 busy:     the dispatcher never calls the daemon; test_deny_who_where[subagent-beside-held-
            writer] denies beside a held writer; AC-1/AC-3 run with no daemon up.
6 guard:    gate-without-entry → allowed: read-only once dir (test_gate_never_denies_twice
            [once-dir-read-only], [emitted-dir-read-only]); marker reset: real PreCompact entry
            (test_gate_once[after-marker], [subagent-marker]); unreadable marker: real `{` file
            ([unreadable-marker]); budget: real sleeping git ([knob], [default]).
7 loud:     forced old rmx → exit 0, stderr "Error: No such command 'rules'.", one row, one
            SessionStart line ([[#real-run]]); outside the caught class: a non-UTF-8 envelope
            through the installed command → exit 0, stderr "Error: rules fire PreToolUse: the
            hook envelope is not UTF-8 ('utf-8' codec can't decode byte 0xff …)", one row
            {"exit": 1, "stderr": "Error: rules fire PreToolUse: …"}; unwritable stm/ → "Error: focus
            hook tool-pre: STM not written: PermissionError…" (AC-8). No 2>/dev/null, no || true
            in any instruction or capture command under the option
            (test_no_memory_path_hook_is_silenced[instructions]).
8 handoff:  hook_failures.jsonl is never reaped (rows only on failures; the report says each
            once) → open item to the lead, no registry id allocated by me. The SessionStart
            report has no hook_budget channel (≤ 3 short lines) → open item. Trap 1 vs AC-10
            → ruled by the lead, [[#flag-trap1]]. Two test edits in test_task25_1_recall_budget.py → lead.
            Risk 8's I1.e/g/i and H1.c items are the spec's, unchanged.
9 measure:  4.04 ms median on the generated command, the user's path (bash -c, the real
            sidecar), load 8.5, 200 runs, control b0's gate 4.11 ms same minute; false would
            read > 10 ms or a printing miss (asserted by the harness's probe run).
10 power:   RED's 56 failed at 5beefdd8 (s0 log, E lines above); every mutation in
            [[#mutations]] fails a named test.
```
