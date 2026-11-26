---
gmd: "0.1"
id: impl-task-I1.b2-marker-and-ledger
title: "I1.b2 GREEN: the compaction marker, the instruction ledger on a shared helper, the loaded writer, the instructions view"
tags: [implementation-summary, plan-32, i1, instructions, ledger, compaction, hooks]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
---

# I1.b2 GREEN: marker and ledger {#root}

rel: implements -> [[task-I1.b2-marker-and-ledger]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#once]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#ledger]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#ledger-row]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#ledger-writers]]
rel: derives-from -> [[i1b2-red-notes]]

GREEN for [[task-I1.b2-marker-and-ledger]] on branch `task-I1.b2-marker-and-ledger`:
`4fa437fe` (the build) and `c0e85033` (the two hook commands decode stdin as strict UTF-8, found
while forcing failures for the real run, [[#loud-fix]]). `src/` plus the regenerated CLI tree in
`docs/ARCHITECTURE.md`; no test was written or edited (brief: `workflow/agents/green-i1b2.md` in the dev tree,
untracked). RED's 31 failing tests pass, and RED's
other 281 still pass. {#lead}

## What changed {#changes}

- **`src/refmatrix/jsonl_ledger.py` (new, D6).** One helper for both store ledgers: `append`
  (one JSON line; first a reap when one is due), `reap` (drops rows past the keep time, keeps
  every unreadable line, stamps the reap) and `read` (rows plus the count of lines that are not
  UTF-8 JSON objects). A reap is due at most once per `REAP_EVERY_S` (a day) on the ledger's own
  clock; the last reap's time is `.ledger.jsonl.reaped` beside the ledger. Append and reap hold
  an exclusive `flock` on `.ledger.jsonl.lock`, so a parallel hook's append cannot land between
  a reap's read and its `os.replace` and be lost. A failed reap inside an append is returned,
  not raised: the row is still written. {#c-ledger}
- **`src/refmatrix/handoff.py`.** `_record_event` appends through the helper (with
  `RMX_HANDOFF_NOW`, 7-day keep), so the handoff ledger now also reaps on an append, at most
  daily (AC-6; the lead's ruling on RED's trap 2). Rows an append-reap drops are recorded as one
  `reap` row, as `reap_handoffs` records its own. `reap_handoffs`' row leg is `jsonl_ledger.reap`;
  its gate and file legs are unchanged, and it still runs at every handoff write.
  `handoff_events` reads through `jsonl_ledger.read` and still counts a row of an unknown event
  as unreadable. {#c-handoff}
- **`src/refmatrix/stm.py` (10.3 R1-R4, D3).** `Marker(ts, source)`, `emitted_dir`,
  `marker_path` (`marker.json`, or `marker.<agent_id>.json` for a subagent's or teammate's own
  compaction), `mark_compaction` (`{schema, ts, source, writer}` by temp + replace; `OSError`
  on failure) and `last_marker` (None when absent; never falls back from an agent's file to the
  session's; a file that cannot be read or parsed is `Marker(now, "unreadable")` plus one
  stderr line). {#c-stm}
- **`src/refmatrix/hooks.py` (D1, D8, D10).** The recorded option `instructions`
  (`INSTRUCTION_EVENTS`, `parse_instruction_events`, `recorded_instructions`). `install` keeps
  the recorded list when no value is given and records the key only when the list is non-empty,
  so a project that never enabled it keeps a flags file without the key and renders as before.
  `_add_instruction_entries` appends, per listed event, its own entry: PreCompact and
  SessionStart(`compact|clear`) run `rmx focus hook --event compact-marker`; InstructionsLoaded
  (no matcher) runs `rmx rules loaded`. Each command goes through `_baked_rmx` (the store baked
  in as `REFMATRIX_ROOT`, exit 2 mapped to 1), which `_handoff_cmd` now shares (its bytes are
  unchanged). `check` reports an unknown recorded event as drift instead of raising. {#c-hooks}
- **`src/refmatrix/instructions.py` (D7, D8, D9).** `LEDGER_REL`, `LEDGER_KEEP_S` (90 days),
  `INSTRUCTIONS_NOW_ENV` (`RMX_INSTRUCTIONS_NOW`, trap 1 as RED wrote it), `LEDGER_KEYS`;
  `append_ledger_row` (exactly D7's 13 keys, `ts` ISO-8601 with the local offset, from the knob
  clock); `record_loaded` (the unit id and compiled sha when the file is a compiled unit's
  installed file, else `file:<sha256 of the path as the envelope spells it>` with the sha256 of
  the file's bytes as `unit_sha`; `type` = `memory_type`, `cause` = `load_reason`, `bytes` the
  file's size, `agent_id` / `agent_type` from the envelope); `known_files` for D9's names (the
  project and user `CLAUDE.md` family, git-tracked nested `CLAUDE.md`, `.claude/rules/**`, and
  their `@path` imports to five hops; each hashed absolute and resolved, the lead's ruling on
  trap 4, P3: every `file_path` observed was absolute). {#c-instructions}
- **`src/refmatrix/telemetry.py` (D9).** `instructions_view` (trap 5's JSON shape, one entry per
  unit and agent type, `name` from `known_files` for a file row) inside `summarize_context`, and
  `instructions_lines` (trap 6's plain lines). {#c-telemetry}
- **`src/refmatrix/cli.py`.** `focus hook --event compact-marker` (`_focus_hook_compact_marker`:
  the event from `hook_event_name`, trap 7; nothing on stdout; `Error: compaction marker not
  written: …` and exit 1 on a failed write; no store root, no write); `rules loaded` (no store
  root, exit 0 and no row; a row not written or a load it could not fully record, one `Error:`
  line and exit 1); `install-hooks --instructions EVENTS` (`""` or `none` turns it off; an
  unknown event is exit 1); the text `telemetry --context` prints the instructions lines.
  `_hook_stdin_text` decodes both hook commands' stdin. {#c-cli}
- **`src/refmatrix/verbs.py`.** `("rules", "loaded")` in `INTERNAL_CLI` with the decision
  quote. {#c-verbs}
- **`docs/ARCHITECTURE.md`.** The cli-tree section regenerated (`scripts/gen-cli-tree.py`; 220
  visible commands, `rules loaded` added). {#c-docs}

### The stdin fix after the build {#loud-fix}

Forcing failures for the self-audit, an envelope that is not UTF-8, under a UTF-8 locale, gave
a `UnicodeDecodeError` traceback from `sys.stdin.read()` in both new commands. That failure is
outside the class the handlers name (L178). `c0e85033` reads the bytes and says it in one line:

```
Error: rules loaded: the hook envelope is not UTF-8 ('utf-8' codec can't decode byte 0xff in position 68: invalid start byte)
exit=1
Error: compaction marker not written: the hook envelope is not UTF-8 ('utf-8' codec can't decode byte 0xff in position 68: invalid start byte)
exit=1
```

The other `focus hook` events and `scan-prompt` still read stdin with `sys.stdin.read()`. That
is the same shape on paths this task does not own: noted for the lead in [[#for-the-lead]],
not changed here. {#loud-fix-body}

## Lane logs {#lanes}

All runs on `scripts/lane-local.sh` (local slots; the Mac mini is offline). Logs under
`workflow/review-output/`. {#lanes-lead}

| log | sha | files | result |
|---|---|---|---|
| `i1b2-green-r1` | `4fa437fe` | RED's five files | 312 passed in 106 s |
| `i1b2-green-r2` | `c0e85033` | RED's five files + `test_docs_generated.py` | 319 passed in 104 s |
| `i1b2-verify-r1-p1` | `4fa437fe` | verify set, part 1 of 3 | 1146 passed, 1 skipped |
| `i1b2-verify-r1-p2` | `4fa437fe` | verify set, part 2 of 3 | 1375 passed |
| `i1b2-verify-r1-p3` | `4fa437fe` | verify set, part 3 of 3 | 12 failed, 1313 passed, 1 xpassed |
| `i1b2-master-env-r1` | `29b877fb` (master) | the two files that failed in p3 | 12 failed, 44 passed (the same 12) |

{#lane-table}

The verify set is 206 files: every test file that imports `cli`, `handoff`, `hooks`,
`instructions`, `stm`, `telemetry` or `verbs` (grep of `from refmatrix import …` and
`refmatrix.<module>`), every test that runs the dev `rmx` through `task21_1_support`,
`instruction_units_support` or `devbin`, and the nine repo guards. {#verify-set}

The 12 failures in p3 are the lane slot's environment, not this change: 11 in
`test_bug179_anchor_parity.py` (`upstream GMD repo not found at /Users/rmxtest1/claude_tools/gmd
— set GMD_UPSTREAM`; `(PosixPath('/Users/rmxtest1/claude_tools/gmd') / 'lint.py').is_file`;
`the gate itself has no memory dir here`) and
`test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate`
(bug-297: dangling memory ids, as the brief says). Neither file imports a module this change
touched. At master `29b877fb` (`i1b2-master-env-r1`) the same 12 fail, and the E lines of the
two runs are identical once the slot user and the run directory are normalised (28 distinct
lines, `diff` empty). {#env-failures}

`./scripts/lint-gmd.sh` in the clone: `gmd lint: 1342 files, 1339 GMD docs, 0 errors, 92
warnings`, `gmd parity: 0 divergent doc(s)`. {#lint}

## Mutations {#mutations}

Each mutant is a commit on `4fa437fe` built with git plumbing on a scratch index (the working
tree was never mutated, so there was nothing to restore and no `__pycache__` to clear; the
lane checks out each mutant sha into a fresh worktree). Each ran its named tests from RED's
mutation table on a lane slot; logs `workflow/review-output/i1b2-mut-<M>.log`. {#mut-method}

| # | mutation | named test(s) | result | E line (first) |
|---|---|---|---|---|
| M1 | marker chained into the PreCompact save command | `test_instruction_entries_follow_the_recorded_option[on]`, `[on-checkpoint-off]` | killed (2 failed) | `AssertionError: AC-1: marker chained to save: export RMX_INVOCATION_SOURCE=hook …` |
| M2 | `resume` accepted by the marker command (written as `compact`) | `test_marker_by_event[resume]` | killed | `AssertionError: AC-2: SessionStart(resume) moved the marker` |
| M3 | a line on the marker command's stdout | `test_marker_by_event[precompact]`, `[compact]`, `[clear]`; `test_marker_is_per_context[*]` | killed (7 failed) | `AssertionError: D2: the marker entry printed on stdout: b'compaction marker written: precompact\n'` |
| M4 | exit 2 passed through (no `_baked_rmx` on the marker) | `test_marker_failures[exit-2-never-passed]` | killed | `AssertionError: bug-308: the marker command passed click's exit 2 through` |
| M5 | `agent_id` ignored by the marker writer | `test_marker_is_per_context[*]` | killed (4 failed) | `AssertionError: D3: no marker.a999.json; .emitted holds ['marker.json']` |
| M6 | path text as a file row's `unit` | `test_loaded_rows[*]` | killed (2 failed) | `assert '/private/tmp...r/1/CLAUDE.md' == 'file:61d2d75...1151400def523'` |
| M7 | an unreadable ledger line skipped uncounted (`jsonl_ledger.read`) | `test_ledgers_share_one_helper[handoff]`, `[instructions]`, `[instructions-at-most-daily]` | killed (2 failed, 1 passed) | `AssertionError: D6: the handoff view must count the unreadable line: 0` |
| M8 | the reap on append never run | `test_ledgers_share_one_helper[*]` | killed (3 failed) | `AssertionError: D6/D7: an append at now did not reap rows past 7 days: [{… 'event': 'precompact', …}]` |
| M9 | a marker dispatch inside `--event session-start` | `test_marker_by_event[compact-option-off]` | killed | `AssertionError: D1: a marker was written with the option off: […/stm/i1b2sess01.emitted/marker.json]` |
| M10 | SessionStart matcher `compact` only | `test_marker_by_event[clear]`; `test_instruction_entries_follow_the_recorded_option[on]` | killed (2 failed) | `AssertionError: the fan-out ran 0 commands containing 'focus hook --event compact-marker': …` |
| M11 | an unreadable marker read as None, no stderr line | `test_marker_failures[unreadable]` | killed | `AssertionError: None` |
| M12 | the marker also recorded as a ring event | `test_marker_failures[nothing-else-moves]` | killed | `AssertionError: R3: the marker moved the ring or focus graph` |
| M13 | a failed marker write exits 0 | `test_marker_failures[unwritable-precompact]`, `[unwritable-compact]` | killed (2 failed) | `AssertionError: R4/D2: want exit 1 on a failed write, got 0: Error: compaction marker not written: PermissionError: …` |
| M14 | the entries rendered whatever the option says | `test_instruction_entries_follow_the_recorded_option[off]`; `test_instructions_option_is_recorded_and_checked[off]` | killed (2 failed) | `AssertionError: ['export RMX_INVOCATION_SOURCE=hook …` (the instruction commands rendered with the option off) |
| M15 | the per-event list ignored | `test_instruction_entries_follow_the_recorded_option[only-precompact]` | killed | `AssertionError: #c-flag: an event not in the option rendered its entry: …` |
| M16 | a plain `--apply` drops the recorded list | `test_instructions_option_is_recorded_and_checked[on]` | killed | `AssertionError: #c-flag: a plain --apply dropped the recorded option: {…}` |
| M17 | the reap runs on every append | `test_ledgers_share_one_helper[instructions-at-most-daily]` | killed | `AssertionError: D7: a second reap ran within a day of the last one: […]` |
| M18 | the row's `ts` from the wall clock, not the knob | `test_ledgers_share_one_helper[instructions]` | killed | `AssertionError: precondition: no 100-day-old row (ts from the clock knob): […]` |
| M19a | the loaded command not baked (`rmx rules loaded` resolves `_root()`: the global store) | `test_loaded_failures[no-store]` | killed | `AssertionError: AC-7: a row went to the global store` |
| M19b | no store-root check in `rules loaded` (the append creates the store dir) | `test_loaded_failures[no-store]` | killed | `AssertionError: AC-7: the loaded writer created a store` |
| M20 | an unwritable ledger dir exits 0 | `test_loaded_failures[unwritable-ledger-dir]` | killed | `AssertionError: AC-7: want exit 1, got 0: rules loaded: could not append to …/instructions/ledger.jsonl: PermissionError…` |
| M21 | a subagent's `last_marker` falls back to the session's | `test_marker_is_per_context[*]` | killed (4 failed) | `AssertionError: D3: a subagent inherited the lead's marker` |
| M22 | `agent_id` / `agent_type` dropped from a row | `test_loaded_rows[*]`, `test_instructions_view[json]` | killed (3 failed) | `assert None == 'a999'` |
| M23 | `("rules", "loaded")` left out of `INTERNAL_CLI` | `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` | killed | `AssertionError: [('rules', 'loaded')]` |
| M24 | the CLAUDE.md hash shown without a name | `test_instructions_view[json]`, `[text]` | killed (2 failed) | `AssertionError: D9: the CLAUDE.md hash is not shown by name: {… 'name': None, …}` |

{#mut-table}

All 25 killed; none hung (the longest run took 4.75 s of test time). M1's first run was killed by
the runner's own 1800 s deadline while it waited for a free slot (other agents held all three);
its re-run is the result above. M7 kills through two of its three named cases: the
`instructions-at-most-daily` case counts the `{` line with the test's own reader, not through the
view, so a mutation of the helper's count cannot reach it. {#mut-notes}

## Real run (risk 1) {#real}

A throwaway git project under `mkdtemp(prefix="i1b2r", dir="/private/tmp/claude-501")`, a fresh
`HOME`, the dev `rmx` (`tests/devbin.py`'s `dev_rmx()`, the clone's `src` first on
`PYTHONPATH`) as `$HOME/bin/rmx`, a `launchctl` stub on the `PATH` that refuses, and
`RMX_HUB_MODELS=0`. `rmx init --no-hooks --no-agents`, then `rmx install-hooks --no-git
--no-briefing --no-agent-env --no-search --apply --force --instructions
PreCompact,SessionStart,InstructionsLoaded`, then `--check`; then the generated commands fired
by hand with `/bin/bash -c` and the envelope on stdin. Script:
`/private/tmp/claude-501/i1b2-real/realrun.py`. {#real-setup}

```
### install-hooks --check
$ exit 0
hooks in sync /private/tmp/claude-501/i1b2rf57x4co0/p/.claude/settings.json
recorded flags.instructions: ['PreCompact', 'SessionStart', 'InstructionsLoaded']

generated PreCompact matcher=None:
  export RMX_INVOCATION_SOURCE=hook PATH="$HOME/bin:$HOME/.local/bin:$PATH"; export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES; export TOKENIZERS_PARALLELISM=false; REFMATRIX_ROOT='/private/tmp/claude-501/i1b2rf57x4co0/p/.refmatrix' rmx focus hook --event compact-marker; s=$?; if [ $s -eq 2 ]; then exit 1; fi; exit $s
generated SessionStart matcher='compact|clear':  (the same command)
generated InstructionsLoaded matcher=None:
  … REFMATRIX_ROOT='/private/tmp/claude-501/i1b2rf57x4co0/p/.refmatrix' rmx rules loaded; s=$?; if [ $s -eq 2 ]; then exit 1; fi; exit $s

fire PreCompact (main)                                     exit 0, no stdout, no stderr
fire PreCompact (subagent, agent_id a7f3)                  exit 0, no stdout, no stderr
fire SessionStart(compact)                                 exit 0, no stdout, no stderr
fire SessionStart(resume) handed to the marker             exit 0, no stdout, no stderr
fire InstructionsLoaded CLAUDE.md session_start            exit 0
fire InstructionsLoaded native rule path_glob_match (sub)  exit 0

--- p/.refmatrix/stm/5f0c2b7e-real-run-0001.emitted/marker.a7f3.json
{"schema": 1, "source": "precompact", "ts": 1795686015.9823658, "writer": "rmx focus hook"}
--- p/.refmatrix/stm/5f0c2b7e-real-run-0001.emitted/marker.json
{"schema": 1, "source": "compact", "ts": 1795686016.14554, "writer": "rmx focus hook"}

--- p/.refmatrix/instructions/ledger.jsonl
{"agent_id": null, "agent_type": null, "bytes": 58, "cause": "session_start", "event": "InstructionsLoaded", "outcome": "loaded", "session": "5f0c2b7e-real-run-0001", "tool": null, "ts": "2026-11-26T01:40:16-08:00", "type": "Project", "unit": "file:df995aba572a64be9b0c5445bf2e897b6e5e90772f30fbd6ae058f37ac7508b3", "unit_sha": "c80ea5ff6cf6b352234de40267e59e72532ff0f884034c188bb9e12d9825b244", "v": 1}
{"agent_id": "a7f3", "agent_type": "ch-implementer", "bytes": 64, "cause": "path_glob_match", "event": "InstructionsLoaded", "outcome": "loaded", "session": "5f0c2b7e-real-run-0001", "tool": null, "ts": "2026-11-26T01:40:16-08:00", "type": "Project", "unit": "file:5782a45fd22d969d9d42a5ebab2deafcefae26863ab624b1fdc826be96085c9a", "unit_sha": "07a5c8f132372dda783d44fe4695553bf4952effb49f0c6f0b64d5eb001d85dd", "v": 1}

path text in the ledger: []

### rmx telemetry --context (text, the last lines)
handoff: 0 written, 0 pulled, 0 stood down; PreCompact saves 0 (0 failed), store commits deferred 0 (0 by the bound)
capture: on (mode names) · 0 day file(s), 0 B, newest none · 0 captured of 0 hook calls (0 record(s)) · errors none · composite_errors=0 · stm_errors=0 · malformed=0
instructions: 2 unit/agent entries, 0 unreadable line(s)
  .claude/rules/native-rule.md  loaded 1  64 B  last 2026-11-26 01:40  agent ch-implementer
  CLAUDE.md  loaded 1  58 B  last 2026-11-26 01:40

### rmx telemetry --context --format json: instructions
{"units": [{"unit": "file:5782a45f…", "name": ".claude/rules/native-rule.md", "agent_type": "ch-implementer", "outcomes": {"loaded": 1}, "bytes": 64, "last": "2026-11-26T01:40:16-08:00"},
           {"unit": "file:df995aba…", "name": "CLAUDE.md", "agent_type": null, "outcomes": {"loaded": 1}, "bytes": 58, "last": "2026-11-26T01:40:16-08:00"}],
 "unreadable_lines": 0}
```

The subagent's PreCompact wrote `marker.a7f3.json` and left the session's marker alone; the
SessionStart(compact) then replaced the session's `marker.json`; `resume` wrote nothing. Both
files are named in the view by hash match. {#real-read}

## Self-audit {#self-audit}

```
1 real:     realrun.py ([[#real]]): install-hooks --apply --instructions → check "hooks in sync";
            PreCompact / subagent PreCompact / SessionStart(compact) / resume / two
            InstructionsLoaded fired → marker.json "compact", marker.a7f3.json "precompact",
            2 ledger rows, no path text, view names both files.
2 wiring:   test_hook_wiring.py::test_marker_by_event[*], test_marker_failures[*],
            test_marker_is_per_context[*] and test_context_cost.py::test_loaded_rows[*],
            test_ledgers_share_one_helper[*], test_loaded_failures[*], test_instructions_view[*]
            all enter through the GENERATED command (render_managed under the flags, /bin/bash -c,
            envelope on stdin); test_hooks_reproducible.py::test_instructions_option_is_recorded_
            and_checked through `rmx install-hooks`. Nothing in src/ is patched.
3 census:   handoff ledger writers: grep "_record_event(" → 6 callers (write, reap, 2× stand_down,
            pull, precompact) + the new append-reap row, all through jsonl_ledger.append;
            readers: handoff_events (telemetry.summarize_context:1204) and reap_handoffs' row leg
            → jsonl_ledger.read / .reap; the instruction ledger: instructions.append_ledger_row
            (writer), telemetry.instructions_view (reader). Outputs of the view: text
            (instructions_lines) and --format json; no MCP/hub/UI surface reads summarize_context
            (grep of mcp.py, verbs.py, hub.py, ui/ empty). Envelope forms: main, subagent,
            teammate (test_marker_is_per_context, test_loaded_rows). mark_compaction has one
            caller (cli._focus_hook_compact_marker); last_marker has no production reader yet
            (D5: the first is I1.b3's once-ledger, [[task-I1.b3-dispatcher#d5]]). The save
            entry's command bytes are unchanged (test_instruction_entries_follow_the_recorded_
            option strips the three entries and compares with the base render).
4 bound:    marker: one temp write + replace, no daemon, no retry. loaded: one flock + one append;
            a due reap is one pass over a ledger bounded by its 90-day keep, at most once a day;
            the flock wait is bounded by another hook's reap of the same file. The view's
            known_files runs one `git ls-files` bounded by GIT_TIMEOUT_S (2 s). Worst case per
            hook: interpreter start + one reap pass.
5 busy:     no daemon call on any of these paths. Busy: test_marker_by_event[precompact-beside-
            held-writer] (< 20 s asserted) and test_loaded_rows[beside-held-writer] (< 30 s) pass
            with a real writer lock held. Down: every other case runs with no daemon up.
6 guard:    unreadable marker → test_marker_failures[unreadable] (a real `{` file);
            per-agent marker → test_marker_is_per_context (real envelopes with agent_id);
            no-store → test_loaded_failures[no-store] (the store dir renamed away);
            reap at most daily → test_ledgers_share_one_helper[instructions-at-most-daily] (knob
            clock across the day boundary); unknown recorded event → check() reports drift
            (reached by a hand-edited rmx-hooks.json; no test, see #for-the-lead).
7 loud:     forced in the real-run sandbox (exit, stderr):
            .emitted 0555 → exit 1 "Error: compaction marker not written: PermissionError:
              [Errno 13] Permission denied: '…/5f0c2b7e-real-run-0001.emitted/.marker.json.32595.tmp'"
            ledger 0444 → exit 1 "Error: rules loaded: could not append to …/instructions/
              ledger.jsonl: PermissionError: [Errno 13] Permission denied: …"
            loaded file gone → row written with bytes null, exit 1 "Error: rules loaded: the
              loaded file could not be read (FileNotFoundError); its bytes are not recorded"
            outside the class: a non-UTF-8 envelope under a UTF-8 locale was a traceback; fixed
              in c0e85033, now one Error line, exit 1 ([[#loud-fix]]).
            no session_id → exit 1, read_hook_envelope's line (plus its own pointer-error line).
8 handoff:  the `spawned` row → I1.g; the `invoked` row → [[task-I1.d-first-skills#second-batch]];
            last_marker's first reader → [[task-I1.b3-dispatcher#d5]]; the option-off path →
            the deferral row in [[#deferral]] (for the lead to enter at the merge).
9 measure:  N/A: this change rests on no measured number (no cost or rate claim); the 90-day
            and once-a-day figures are the spec's (D7), pinned by the knob tests.
10 power:   RED's E lines at 0632d3e0 (i1b2-red-r1: 31 failed) are the seen-failing evidence;
            every mutation in [[#mutations]] fails its named test with the E line shown.
```

## Deferral row (risk 8) {#deferral}

For the lead to enter in `workflow/deferral_registry.md` `#registry` at the merge: {#deferral-lead}

| Item | Location | Classification | Graduation Trigger | Owner |
|------|----------|----------------|--------------------|-------|
| The instruction entries are off unless a repo's recorded `instructions` option lists their events (task-I1.b #c-flag): with the key absent, the generator renders the pre-I1.b2 block, so no compaction marker is written and no `loaded` row is recorded | `src/refmatrix/hooks.py` `_add_instruction_entries` / `render_managed` (`flags.get("instructions")`); `.claude/rmx-hooks.json` of each repo | `live-unrouted` (the option-off path runs as before; the decided path, ADR 0007 #ledger and #once, waits on the install window) | H1.f has run `rmx install-hooks --apply --instructions …` in the last fleet repo and `install-hooks --check` is clean there; then the option-off rendering is removed or made the error it should be | lead (install window 1, task-I1.b #c-flag; H1.f) |

{#deferral-row}

## Fold: ch-bsd r1 on `c3df67a2` {#fold-r1}


ch-bsd r1 was DIRTY (1B/3G/3S/2M); its report is
`workflow/bullshit/2026-11-26-0507-i1b2-r1-c3df67a2.md` on master `742eae71`. The lead split
the fold: red-i1b2 wrote the killing tests (`f5c0f85d`, then `fb7e6291` and `bb2457e6`), GREEN
folded `src/` (`ff7f8d18`, then ruling (b) at `13c98896`). The final sha is `aec4ccc1`, the merge
of red's head `ccdfd263`. Both clones had written `review-output/i1b2-fold-red.log`: GREEN's
run keeps the name, and red's run is kept as `i1b2-fold-red-f5c0f85d.log` (red's notes cite it
as lane `i1b2-fold-red`).
{#fold-lead}

- **B1, a row whose time cannot be read broke every append.** `{"ts": "0001-01-01T00:00:00"}`
  made `time.mktime` raise `OverflowError` out of the reap, which `append` did not catch: every
  later `rules loaded` lost its row, the PreCompact save lost its instruction, the reap stamp
  was never written, and `telemetry --context` died. After the lead's ruling (b)
  ([[#fold-ruling-b]]), the reap in `jsonl_ledger` treats any exception from `row_epoch` as
  "no readable time": the row is kept like an unreadable line and the stamp is still written.
  `instructions.ledger_row_epoch` also catches `OverflowError` and `OSError`, for the view.
  An append's reap leg returns an `OSError` as `reap_error`, and the row is still written.
{#fold-b1}
- **S1.** The helper writes with `ensure_ascii=True` again: a lone surrogate in a handoff row is
  escaped, as before the helper, instead of raising `UnicodeEncodeError`. {#fold-s1}
- **M2.** `known_files` adds a note (`imports of <name> not followed: <error>`) for an import
  file it cannot read, instead of an uncounted `continue`. {#fold-m2}
- **G1, G2, G3 and S3** needed only red's tests. **S2** (the deferral row and the H1.f clause) is
  the lead's at the merge; the draft row in [[#deferral]] carries ch-bsd's correction below.
  {#fold-tests}

ch-bsd's S2 correction to the draft deferral row: the masked focus entries are masked with the
option ON too, and unmasking them is I1.b3's job, so the row's clause "and the session-start,
input, tool and say focus entries keep their masked rendering" is wrong and is struck. The
trigger also needs a clause in the H1.f POP row. {#fold-s2}

### Fold lanes {#fold-lanes}

| log | sha | files | result |
|---|---|---|---|
| `i1b2-fold-red` | `a0d85e8c` | RED's five files (with red's fold tests) + `test_docs_generated.py` | 328 passed |
| `i1b2-fold-verify-p1` | `a0d85e8c` | verify set, part 1 of 3 | 1149 passed, 1 skipped |
| `i1b2-fold-verify-p2` | `a0d85e8c` | verify set, part 2 of 3 | 1381 passed |
| `i1b2-fold-verify-p3` | `a0d85e8c` | verify set, part 3 of 3 | 12 failed, 1313 passed, 1 xpassed |
| `i1b2-fold2-red` | `aec4ccc1` (final) | RED's five files (with every fold case) + `test_docs_generated.py` | 329 passed |
| `i1b2-fold2-verify-p1` | `aec4ccc1` | verify set, part 1 of 3 | 1149 passed, 1 skipped |
| `i1b2-fold2-verify-p2` | `aec4ccc1` | verify set, part 2 of 3 | 1382 passed |
| `i1b2-fold2-verify-p3` | `aec4ccc1` | verify set, part 3 of 3 | 12 failed, 1313 passed, 1 xfailed |

{#fold-lane-table}

Both p3 runs fail the same 12 tests as `i1b2-verify-r1-p3`, and their normalised E lines equal
master's (`i1b2-master-env-r1`): the slot's environment, as in [[#env-failures]]. Same 206-file
verify set as before. The
`a0d85e8c` rows are before ruling (b); the `aec4ccc1` rows are the final sha. p3's one
non-strict xfail case (`test_task25_1_recall_budget.py` `replica-on`, bug-312, flaky) passed on one run and
failed on the other. {#fold-lane-notes}

### Fold mutations {#fold-mutations}

Built as before (plumbing commits on the merge `a0d85e8c`). A, B and C are ch-bsd's surviving
mutants, rebuilt on the fold; B1a-B1e are one per B1 catch site; S1 and M2 the other two folds.
{#fold-mut-lead}

| # | mutation (on `a0d85e8c`) | named test | result | E line |
|---|---|---|---|---|
| A | the marker's no-store guard deleted (ch-bsd mutant A) | `test_marker_failures[no-store]` | killed | `AssertionError: G1: the marker created a store: […/.refmatrix/cli.log, …/stm, …]` |
| B | the ledger `flock` removed (ch-bsd mutant B) | `test_ledgers_share_one_helper[append-waits-for-the-lock]` | killed | `AssertionError: G2: the append did not wait for the held ledger lock (reached=False, exit=0, …)` |
| C | the append-reap's `reap` row dropped (ch-bsd mutant C) | `test_ledgers_share_one_helper[handoff]` | killed | ``AssertionError: G3: want one `reap` row (rows >= 1) after the append-reap: []`` |
| S1 | `ensure_ascii=False` again | `[handoff-lone-surrogate]` | killed | `UnicodeEncodeError: 'utf-8' codec can't encode character '\udc80' …` |
| M2 | the unreadable-import note removed | `test_instructions_view[unreadable-import]` | killed | `AssertionError: M2: an unreadable imported file is skipped uncounted; notes=[]` |
| B1a | the reap's any-exception catch around `row_epoch` removed | `[handoff-bad-ts]`, `[instructions-bad-ts]` | **survived** (2 passed) | - |
| B1b | `handoff._row_epoch` catches only `TypeError`, `ValueError` | same | **survived** | - |
| B1c | `instructions.ledger_row_epoch` catches only `ValueError` | same | **survived** | - |
| B1d | `telemetry._iso_epoch`'s catch removed | same | **survived** | - |
| B1e | an append's reap leg catches only `OSError` | same | **survived** | - |
| B1all | B1a-B1e together (the `c3df67a2` state) | same | killed (2 failed) | `AssertionError: B1: the PreCompact save exits 1: …` |
| B1ab | B1a + B1b | same | **survived** | - |
| B1ac | B1a + B1c | same | killed (`instructions-bad-ts`) | ``AssertionError: B1: `rules loaded` failed on a planted row: 1 Error: rules loaded: the row was written; the reap of … failed`` |
| B1cd | B1c + B1d | same | killed (`instructions-bad-ts`) | `AssertionError: B1: the text view died: 1 …` |

{#fold-mut-table}

**The five B1 catch sites were layers that covered each other, so none was pinned alone.**
The handoff reap was guarded three times (B1b in `_row_epoch`, B1a in the reap, B1e in the
append), the instruction reap three times (B1c, B1a, B1e) and the view twice (B1c, B1d).
Removing every layer was killed, as were B1ac and B1cd; B1ab survived because B1e still caught
the reap's `OverflowError`, which left the stamp unwritten so every handoff append re-reaped.
{#fold-mut-notes}

### Lead ruling (b) on the B1 layers {#fold-ruling-b}

The lead chose option (b), which supersedes the earlier fold note to catch in all three epoch
functions: one guard per path, each pinned. Applied at `13c98896`. {#ruling-b-lead}

- **Kept B1a**, the helper's catch-all around `row_epoch` in the reap. It is the helper's
  contract: never trust a caller's `row_epoch`, since a future ledger brings its own. Pinned by
  red's `[helper-row-epoch-raises]` (`fb7e6291`), which calls `jsonl_ledger.append` with a
  `row_epoch` that raises. {#ruling-b-b1a}
- **Kept B1c**, `instructions.ledger_row_epoch`'s `OverflowError` / `OSError`: the view reaches
  it directly through `telemetry._iso_epoch`. {#ruling-b-b1c}
- **Dropped B1b**: `handoff._row_epoch` is only ever passed as `row_epoch` to the helper
  (`handoff.py` `_record_event` and `reap_handoffs`), so B1a covers it. {#ruling-b-b1b}
- **Dropped B1d**: `telemetry._iso_epoch`'s only call is `ledger_row_epoch`, which already
  returns None for a `ts` it cannot convert. {#ruling-b-b1d}
- **B1e back to `OSError`**: with B1a in place, any other exception from the reap is a bug in
  this module and crashes loudly instead of being logged as a reap error. {#ruling-b-b1e}

red-i1b2 also made both `*-bad-ts` cases assert that the stamp holds `now` and that stderr
carries no `reap` (`bb2457e6`, head `ccdfd263`, which contains `fb7e6291`); merged at
`aec4ccc1`. B1ab dies on `[handoff-bad-ts]` under it (red's lane log
`i1b2-fold-b1-B1ab.log`). {#ruling-b-tests}

### Mutations on the final sha `aec4ccc1` {#fold-mut-final}

| # | mutation | named test(s) | result | E line |
|---|---|---|---|---|
| B1a | the reap's catch around `row_epoch` narrowed to `KeyboardInterrupt` | `[helper-row-epoch-raises]`, `[handoff-bad-ts]` | killed (2 failed) | `OverflowError: planted: mktime argument out of range`; `AssertionError: B1: the PreCompact save exits 1: …` |
| B1c | `ledger_row_epoch` catches only `ValueError` | `[instructions-bad-ts]` | killed | `AssertionError: B1: the text view died: 1 …` |
| A | the marker's no-store guard deleted | `test_marker_failures[no-store]` | killed | `AssertionError: G1: the marker created a store: […/.refmatrix/cli.log, …/stm, …]` |
| B | the ledger `flock` removed | `[append-waits-for-the-lock]` | killed | `AssertionError: G2: the append did not wait for the held ledger lock (reached=False, …)` |
| C | the append-reap's `reap` row dropped | `[handoff]` | killed | ``AssertionError: G3: want one `reap` row (rows >= 1) after the append-reap: []`` |
| S1 | `ensure_ascii=False` again | `[handoff-lone-surrogate]` | killed | `UnicodeEncodeError: 'utf-8' codec can't encode character '\udc80' …` |
| M2 | the unreadable-import note removed | `test_instructions_view[unreadable-import]` | killed | `AssertionError: M2: an unreadable imported file is skipped uncounted; notes=[]` |

{#fold-mut-final-table}

Logs: `workflow/review-output/i1b2-fold2-mut-<M>.log`. B1b, B1d and B1e have no mutant now: the
code they named is gone or back to its pre-fold form. {#fold-mut-final-notes}

### Confirm-lite fold: a too-deeply nested line {#fold-c1}

The confirm-lite (`bsd-i1b2-c1-18c5c149`, GO, 0B/0G/1S/1M) found b2-c1-S1: `jsonl_ledger._parse`
caught only `ValueError`, so a line nested past the recursion limit raised `RecursionError` out
of the reap and `read`. `e4011c80` maps it to an unreadable line (kept by the reap, counted by
`read`), as a `ValueError` line is; nothing else changed. red-i1b2's `[handoff-deep-nest]` and
`[instructions-deep-nest]` cases (`4cc63a42`) are merged at `1c401dce`. On `1c401dce`:
`i1b2-fold3-red` (RED's five files + `test_docs_generated.py`, which include
`test_context_cost.py`, the only test file importing `jsonl_ledger`) 331 passed; the mutant
with the `RecursionError` catch removed (`9f2d6f7a`) fails both cases, 2 failed,
`AssertionError: S1(c1): the PreCompact save exits 1: … in _parse … json.loads(…)`
(`i1b2-fold3-mut-DN.log`). {#fold-c1-body}

## For the lead {#for-the-lead}

- **No RED test is wrong.** All 31 RED tests pass unchanged; RED's 281 others still pass.
  {#lead-tests}
- **The handoff ledger gains two files** beside it, `.ledger.jsonl.lock` and
  `.ledger.jsonl.reaped` (the same pair beside the instruction ledger). Nothing globs them.
  {#lead-files}
- **Not built, by the spec:** D9's "unit by agent, skill and command" breakdown has only the
  agent-type axis today (no skill or command rows exist before I1.d). The `#c-flag` line "a unit
  bound to an event that is not enabled is compiled, inert, and printed by `--check` as inert"
  is not built here: no unit binds PreCompact, SessionStart or InstructionsLoaded until I1.b3's
  dispatcher, so there is nothing to print. {#lead-not-built}
- **Same shape elsewhere:** the other `focus hook` events and `scan-prompt` read stdin with
  `sys.stdin.read()`, so a non-UTF-8 envelope is a traceback there too (their entries end
  `2>/dev/null || true`, so it is also silent). Not changed here; worth a bug row. {#lead-stdin}
- **Unpinned guard:** `hooks.check` turning a recorded unknown event into drift has no test
  (RED did not cover a hand-edited flags file). {#lead-unpinned}
