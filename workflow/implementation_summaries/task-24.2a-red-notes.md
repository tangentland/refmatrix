---
gmd: "0.1"
id: impl-task-24.2a-red-notes
title: "RED notes, task 24.2a (hook verbs with an explicit session): each test, its AC, the E line it failed on, and the spec issues"
tags: [implementation-summary, red, mod, plan-24, task-24-2a, verbs, session]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
---

# red-242a: the hook-verbs-with-explicit-session tests {#root}

rel: implements -> [[agent-brief-red-242a#root]]
rel: implements -> [[task-24.2a-hook-verbs-explicit-session#acceptance]]

Agent `red-242a` (ch-builder, RED), clone `/Volumes/littlebig/refmatrix-red-242a`, branch `red-242a`,
base `d149e740`. No `src/` file changed. kind: feature RED (L415). Three lane runs of 12, all on
`scripts/lane-local.sh` (group B). The run that holds a test's E line is named in the table: `run1`
is `red-242a-run1` at `6b58c788` (eight files whole: 41 failed, 456 passed), `run2` is `red-242a-run2`
at `2b3dcf83` (6 nodes: 6 failed, 1 passed), `run3` is `red-242a-run3` at `8343f263` (3 nodes: 3
failed). Logs are `workflow/review-output/red-242a-run{1,2,3}.log`. {#head}

## Orient {#orient}

- Memory recall on the task's subject (hook verbs, explicit session, caller context, pid ladder): nothing.
- Context lookups (the clone has no store: read directly): `verbs.resolve_session_source`,
  `verbs.focus_note`, `verbs.memory_recall`, `verbs.context`, `telemetry.invocation_source`,
  `telemetry.recall_channel`, `cli/focus_cmds.py` `focus hook`, `cli/scan_cmds.py` `scan-prompt`,
  `cli/ingest_cmds.py` `sync`, `instructions.fire`, `use_observations.plan/observed`, and the parity file's
  five maps.
- Bug registry: bug-100 (scan-prompt's STM enrichment takes the newest ring: the explicit-session
  case) is the mechanism R2 closes; AC-4's `summarize` test is its shape on the promote path (B is the
  newest ring, A is named). The L21.1 D2 / bug-109 family (a write never routes to the newest ring) is the
  d2 rule.

## The tests {#tests}

All new tests fail at base for the reason they name; the controls named below pass at base on purpose.
The verb is reached through `verbs.VERBS["rmx_..."].run(root, args)` (the registry name is the contract;
the spec's Python function names are not pinned except where the parity twin recorder needs one).

| test (file) | AC / R | E line at base (run) |
|---|---|---|
| `test_a_caller_session_beats_the_envelope_the_env_and_the_pointer[read,write,event]` (`test_mcp_session_pointer.py`) | AC-1, R1, d1 | `AttributeError: module 'refmatrix.verbs' has no attribute 'caller'` (run1) |
| `test_caller_context_is_a_frozen_value_set_and_reset_by_caller` (same) | R1 | `AttributeError: module 'refmatrix.verbs' has no attribute 'Caller'` (run1) |
| `test_a_caller_outside_the_host_still_climbs_the_ladder_after_its_session` (same) | d2 | `AttributeError: ... no attribute 'caller'` (run1) |
| `test_in_host_with_no_session_never_runs_the_ladder_and_records_one_miss` (same) | AC-1, d2 | `AttributeError: ... no attribute 'caller'` (run1) |
| `test_invocation_source_is_the_callers_and_mod_is_a_source` (`test_telemetry_invocation.py`) | R1 | `assert 'mod' in ('hook', 'interactive', 'mcp', 'internal', 'agent', 'unknown')` (run1) |
| `test_the_recall_trigger_names_the_channel_before_any_inference[prompt, session_start]` (same) | R9 | `TypeError: recall_channel() got an unexpected keyword argument 'trigger'` (run1; two-line check below) |
| `test_a_mod_callers_context_call_carries_its_session_and_invocation[mod-caller]` (same) | AC-1, R1, R2 | `AttributeError: module 'refmatrix.verbs' has no attribute 'caller'` (run2) |
| `...[control-no-caller]` (same) | fixture proof | PASSES at base by design: a context row, a delivered item and a ladder session (not S1, not mod) |
| `test_observe_leaves_the_ring_the_shell_hook_leaves_and_drops_a_duplicate_tool_event` (`test_stm.py`) | AC-2, R3 | `KeyError: 'rmx_focus_observe'` at the verb's `tool-pre`, after the shell pair ran and produced a `git` milestone (run2) |
| `test_observe_say_records_the_turns_answer_and_session_is_required` (same) | AC-2, R3, d3 | `KeyError: 'rmx_focus_observe'` (run2) |
| `test_scan_prompt_verb_returns_the_bytes_the_cli_prints_and_pushes_only_as_a_push` (`test_use_observations.py`) | AC-3, R4, d7 | `KeyError: 'rmx_scan_prompt'` at the first verb call, after the shell hook control held an item out and wrote its capture record (run3) |
| `test_prompt_recall_under_a_mod_caller_emits_prompt_recall_events` (same) | AC-4, R9 | `AttributeError: ... no attribute 'caller'`, after the shell recall control delivered `prompt_recall` events (run2) |
| `test_sync_flush_against_a_held_writer_raises_busy_and_opens_no_catalog` (`test_sync_fails_loudly.py`) | AC-4, R6 | `KeyError: 'rmx_sync'` at the flush, after the real daemon was held (run3) |
| `test_summarize_with_an_explicit_session_promotes_that_sessions_digest` (`test_hook_install_and_promote.py`) | AC-4, R7 | `refmatrix.verbs.VerbArgsError: unknown focus action 'summarize'`, after the shell promote of a control session landed (run2) |
| `test_rules_fire_verb_returns_the_decision_the_cli_prints_for_every_fixture` (`test_instruction_dispatch.py`) | AC-5, R8 | `KeyError: 'rmx_rules_fire'`, after the CLI answered every dispatch fixture (run3) |
| `test_the_moved_hook_paths_are_twins_and_the_rest_stay_where_they_were` (`test_verb_parity.py`) | AC-6, R10 | `AssertionError: no 'rmx_focus_observe' verb` (run1) |
| `test_cli_twin_calls_its_verb[rmx_focus_observe, rmx_rules_fire, rmx_scan_prompt, rmx_sync]` | AC-6 | `KeyError: '<verb>'` (run1) |
| `test_cli_action_twin_calls_its_dispatcher_verb[focus-summarize]` | AC-6, R7 | `AssertionError: 'rmx focus summarize --promote -s S1 --timeout 7' never called verbs.focus` (run1) |
| `test_the_session_gate_fails_on_its_planted_verb_and_passes_on_the_tree` | AC-7, R12 a | `AssertionError: verbs that resolve a session and declare no 'session': ['context', 'memory', 'memory_recall']` (run1; the planted copy passed first) |
| `test_the_timeout_gate_fails_on_its_planted_literals_and_passes_on_the_tree` | AC-7, R13 | `AssertionError: canon -> _call: numeric timeout default on a reached helper` and 32 more lines (run1; planted copy passed first) |
| `test_the_surface_gate_fails_on_a_planted_tool_and_the_tools_are_the_model_verbs` | AC-7, R12 c, d6 | `AttributeError: 'Verb' object has no attribute 'surface'` (run1) |
| `test_the_verb_fields_have_their_defaults_and_the_engine_verbs_declare_theirs` | AC-7, R11 | `AttributeError: 'Verb' object has no attribute 'surface'` (run1) |
| `test_the_idempotency_gate_fails_on_a_planted_write_and_every_write_action_is_classified` | AC-7, R12 b, R14 | `AttributeError: 'Verb' object has no attribute 'writes'` (run1) |
| `test_a_declared_timeout_is_read_through_verb_timeout_and_joins_the_schema_hash` | AC-7, R13 | `KeyError: 'rmx_sync'` (run1) |

The recall-trigger test's second `E` line was not read apart in run1 (two parametrized cases of one
mechanism); both failed with the missing keyword in `recall_channel`. A test that fails at the first line
of its verb call proves only that the verb is absent; each such test therefore runs its fixture and its
shell-path control BEFORE that call, and the table says what ran first.

## Existing tests this RED edited (they pin the state the task changes) {#edited}

`tests/test_verb_parity.py` only. These now fail at base and pass when the task lands: the MCP
surface tests read the model verbs (`_model_verbs()`, d6), `PAIRING` gains four twins, `CLI_INVOKE` gains
four rows (and an optional stdin `_TWIN_STDIN` and an optional canary: a capture hook prints nothing),
`CLI_ACTION_INVOKE` / `ACTION_PAIRING` / `_ACTIONS_SEED` gain `focus summarize` (55 to 56), `_INTERNAL_SEED`
loses `rules fire`, `LEGACY_BASELINE` loses the four moved paths (90 to 86), and `rmx_focus`'s PAIRING row
lists `promote` and `global_` as params with no `focus context` option. The failures at base are those
tables' own: `test_pairing_covers_every_cli_twin`, `test_every_cli_twin_declares_its_wiring_class`,
`test_internal_cli_is_exactly_the_seeded_set_...`, `test_cli_actions_are_the_seeded_dispatcher_twins`,
`test_legacy_unpaired_carries_a_category_and_can_only_shrink`, `test_legacy_shrinks_by_exactly_the_batched_paths`,
`test_every_cli_action_has_a_wiring_row`, `test_every_cli_action_twin_has_an_action_pairing_row`,
`test_cli_action_click_defaults_equal_the_resolved_verb_default[focus-summarize]`,
`test_click_defaults_match_verb_defaults`, `test_tools_and_verbs_are_the_same_set`,
`test_tool_schemas_are_exactly_the_generated_ones` (run1). No other existing test file was touched; the hook suites are
unchanged (AC-6).

## Interface decisions this RED pins where the spec leaves a name open {#pins}

1. `rmx_scan_prompt`'s prompt parameter is `text` (the CLI's `--text`); `session` is required.
2. The twin recorder (`test_cli_twin_calls_its_verb`) patches `verbs.<function name>`: the functions are
   `focus_observe`, `scan_prompt`, `sync`, `rules_fire` (verb name without `rmx_`, as `rules_check`).
3. The `host-no-session` miss is a row in the pointer-error log (`stm.record_pointer_error`), read by
   `stm.read_pointer_errors`; a READ with no session in the host raises `SessionUnresolved`, as a write.
4. `rmx_sync(action="flush")` takes `timeout` (the test-sized budget); `enqueue` takes `files`; the daemon
   op's result dict (`added`, `updated`, `purged`, `touched`) is the verb's result, so the CLI keeps its
   `synced ... (touched=N)` line.
5. `rmx_focus` action `summarize` answers `{"name", "id", ...}` for a promote (the CLI prints both).
6. `rmx_rules_fire` also returns `failures` (a list) for the CLI's unchanged failure counting; the test
   builds the canned result with it, and compares only `decision`, `reason`, `context`, `units`.
7. The shell hook's `focus hook --event tool` envelope maps `tool_name`, `tool_input`, `tool_response`,
   `tool_use_id`, `cwd` to the verb's `tool`, `input`, `result`, `tool_use_id`, `cwd`.

## Spec issues {#spec-issues}

- **AC-3 / d7, the hold-out gate.** `use_observations.observed()` is true only for `invocation == "hook"`;
  the mod's invocation is `mod`. The spec says a caller with `hook_event == "UserPromptSubmit"` is the push
  but does not say `observed()` follows `hook_event`. The test runs a `mod` caller with `hook_event` and
  requires the hold-out; GREEN must change `observed` (or the plan), and the spec should say so.
- **AC-3, "the bytes ... prints".** The CLI echoes a trailing newline; the test compares with one trailing
  newline stripped. The spec should say whether `text` carries it.
- **AC-5, "one ledger row is written either way".** A pass fixture may write no row today; the test requires
  the verb to write the rows the CLI writes for the same envelope (equality), not "one".
- **R12 (b), "checked against the daemon ops its existing test reaches"** is not a mechanical check; the
  test pins the property set (a bool or a subset of the verb's actions, the new write verbs truthy, the
  reads falsy) and the planted copy of the idempotency gate. R14's classes are GREEN's to choose, as the
  spec says; the test pins only `tool_use_id` for observe and `natural` for sync (both from the spec text).
- **R13 gate scope.** The AST gate (as the spec words it) skips a verb's OWN `timeout=<number>` signature
  default; at base 33 other sites fail it (listed in the run1 log). Say whether a verb's own numeric
  default is also forbidden.
- **AC-2, "also after a daemon restart".** 24.2 serves the verbs; at this task the "restart" is a fresh
  process reading the ring, which is what the idempotency key must survive.
- **R10, "the hook suites pass unchanged".** True of the hook files; the parity tables above are edited
  (they count the surface), and GREEN will find other tests that enumerate verbs only by running the
  suite (the spec says so for `timeout`).
