---
gmd: "0.1"
id: impl-task-24.4-generated-mod-surface
title: "Task 24.4 GREEN: the generated mod surface (modgen, mod/src/generated/*, the TypeScript twin of classify_transport_error, every verb's declared timeouts, rmx_rules_check)"
tags: [implementation-summary, green, mod, plan-24, task-24-4, codegen, typescript]
metadata:
  node_type: implementation-summary
  status: complete-with-open-items
  kind: feature GREEN
  created: 2026-12-02
---

# green-244: the generated mod surface {#root}

rel: implements -> [[agent-brief-green-244#root]]
rel: implements -> [[task-24.4-generated-mod-surface#acceptance]]
rel: derives-from -> [[task-24.4-red-notes]]
rel: related-to -> [[refmatrix/adr-0008-two-tier-verb-host]]

kind: feature GREEN (L415). Branch `green-244`, base `3426a12f` (red-244's tests `5c5233db` merged with
master `bec76042`). Head `6447fda9`; `src/` and `mod/` are those of `6f52f650` (the later two
commits add one test, `tests/test_hooks.py::test_hook_args_has_a_row_for_exactly_the_commands_render_managed_renders`,
and restore a mutant). No test RED wrote was changed. Lane runs used: 6 of 12, all
`scripts/lane-local.sh` (group B, slots rmxtest4-6); logs `workflow/review-output/green-244-{a,b,c,mut,base-docs,final}.log`.
{#head}

## Orient {#orient}

- Memory recall on the mod transport and the generated surface: `project_plan24_mod_transport`,
  `reference_claude_code_mod_probe_facts` (the loader's literal-event rule). Nothing on `modgen`.
- Context: `verbs.py` (`Verb`, `@verb`, `verb_schema`, `verb_timeout`, `ACTION_DEFAULTS`),
  `verbs_host.py` (`_declared_timeout`, `_hub_refusal`, `parse`, the job body), `hooks.py`
  (`_claude_hook_block`, `render_managed`), `instructions.py` (`render_sidecar`, `delivery_prefilter`).
- Registry: 34 rows in the `generated-config` family (`install-hooks --check`, the pattern `--check`
  copies); none on declared timeouts or a TS surface. Bug-487 (foreground lane runs): the two
  large runs outlived the 10-minute Bash cap and were read from their output files.

## What was built {#built}

- **`src/refmatrix/modgen.py`** (R1, R2, R6): `render(registry)` -> `{path: text}`, `write`, `check`
  (a unified diff per stale file, exit 1), `parity_problems(mod_dir, registry)` (one line per
  problem naming the verb, stale files included), `discovery_cases()`, and the CLI
  `--write | --check | --discovery-cases [--mod-dir]`. Every file is rendered from the export
  (`verb_schema(registry)`), not from `VERBS` a second time (d3). A verb without `rmx_` and a tool
  description over 2,048 characters fail generation naming the verb.
- **`mod/src/generated/*`** (committed): `verb-schema.json`, `verbs.ts` (`SCHEMA_HASH`, `VERB_HASHES`,
  `SYNC_DEADLINE_S`, `TOOLS`, `ROUTES` with `modes`, `hubActions`, `hubClamped`), `errors.ts` (the 16
  classes and `ERROR_BY_TYPE`), `client.ts` (`callVerb`), `hookargs.ts`, `prefilter.ts`
  (`PREFILTER`, `PREFILTER_CASES`, `prefilterFires(event, raw, table = PREFILTER)`),
  `transport_cases.ts`, `discovery_cases.ts`.
- **`mod/`**: `.claude-plugin/plugin.json` (name `rmx`), `hooks/hooks.json` naming
  `../src/index.ts` (accepted by `claude plugin validate`), `src/index.ts` (imports the generated
  modules, registers nothing), `src/transport.ts` (the twin: parses `failed: (E[A-Z]+):` and
  `aborted: no complete answer within (\d+)ms`; seconds come from the message).
- **L443:** B2 the client sends the JOB deadline on a submit (`args.timeout`, else the declared bound,
  omitted when unbounded) and at most 25 on a sync request and every poll; B3 `eval/mod_probe/
  fetch_rejections.json` written from batch 2's `c5` log (version 2.1.304); B4 `SYNC_DEADLINE_S`
  (25.0) lives in `verbs.py`, `verbs_host` and `cli/verb_cmds.py` read it, and `rmx_focus` `*`,
  `rmx_focus_observe`, `rmx_sync` enqueue declare it; B6 `rules_check` is `rmx_rules_check`;
  a3 `hub_actions` and `hub_clamped` are in `verb_schema()` and so in the hashes; a5 the prefilter
  is `instructions.sidecar_table` (`render_sidecar` formats the same table); a6 `hooks.hook_args`
  (the numbers are module constants `_claude_hook_block` formats its commands from, and the
  session-start pack's come from `handoff.SESSION_START_PACK_ARGV`); a7 `callVerb` hands `warnings`
  and `replayed` to `opts.onMeta`; a9 the response is read as `{status, text, headers}`, Retry-After
  as `headers.get('retry-after') ?? headers['retry-after']`, 2 s when unreadable; a12 a 425 waits
  `Retry-After` (at most 5 s) once, a second throws `InFlight`; the poll loop is bounded by
  `ceil(deadline / 20) + 1` polls and then throws `HostError` naming the job.
- **L446:** no `store_clamped`. `rmx_context`, `rmx_query`, `rmx_memory_recall` declare
  `SYNC_DEADLINE_S`, `rmx_ingest` 10 s; every other verb declares arch-244's `#a2` values (graph,
  canon, curate, save-state, rules-check, focus, the 23 formerly undeclared at `SYNC_DEADLINE_S`).
  The defaults held outside `@verb` moved into it: `rmx_curate`'s inline 60/600, and the
  `ACTION_DEFAULTS` timeout keys of `rmx_graph`, `rmx_canon`, `rmx_focus`, which are now filled
  from the declaration (they stay in the dict: the CLI twins' click defaults are compared with them).
- `scripts/check-generated.sh` (R2), `workflow/development_resources.md` (the `claude` dependency and
  where the gates run, a10).

## Acceptance criteria {#acceptance}

Tallies are from the log's verdict line. Lane `a` and `final`: `tests/test_modgen.py`,
`tests/test_mod_gates.py`, `tests/test_verb_parity.py`, `tests/test_store_identity.py` (`final` adds
`tests/test_hooks.py`).

| AC | tests | result |
|---|---|---|
| AC-1 (R1, R2) | `test_modgen.py::test_check_exits_0_on_the_committed_tree`, `::test_write_then_check_round_trips_and_is_deterministic`, `::test_check_fails_with_a_unified_diff_for_a_stale_file`, `::test_the_committed_tree_equals_a_fresh_render`, `::test_a_new_model_verb_changes_the_render_and_an_engine_verb_adds_no_tool` | pass |
| AC-2 (R1) | `test_modgen.py` (tools, routes, modes, `test_every_verb_declares_a_timeout...`, `test_the_declared_values_are_arch_244s_a2_table`, hub tier, errors, hookargs, prefilter); `mod/tests/client.test.ts` 32, `prefilter.test.ts` 3, `hookargs.test.ts` 1 under `test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` | pass |
| AC-3 (R3, R4, R5) | `test_modgen.py::test_classify_transport_error_follows_the_case_table[*]`, `::test_the_probe_record_holds_every_table_rejection_taken_from_a_probe`; `mod/tests/transport.test.ts` 10; `test_mod_gates.py::test_a_mutated_transport_twin_fails_the_ts_half_for_the_case_it_breaks[3]` and `::test_the_unmutated_copy_passes_the_transport_tests` | pass |
| AC-4 (R6) | `test_modgen.py::test_dropping_a_tool_entry_from_a_copy_fails_the_parity_gate_naming_the_verb`, `test_verb_parity.py::test_ac4_the_generated_mod_surface_has_no_parity_problem` | pass |
| AC-5 (R7) | `test_mod_gates.py::test_claude_plugin_validate_exits_0_on_the_generated_surface`, `::test_the_plugin_is_named_rmx_and_has_a_hooks_module`, `::test_every_on_call_in_the_mods_source_names_a_literal_event`, `::test_check_generated_script_runs_modgen_check_and_install_hooks_check` | pass |

- `green-244-a.log` (sha `6f52f650`): 246 passed in 32 s. `green-244-final.log` (sha `6447fda9`, the same
  files plus `tests/test_hooks.py`): 374 passed in 41 s.
- Touched-module sweep at `6f52f650`, run once: `green-244-b.log` (verbs side: `test_verb_actions`,
  `test_verb_host_http`, `test_verb_daemon_states`, `test_verbs_migrated`, `test_hub_http`,
  `test_mcp_tools`, `test_mcp_parity`, `test_rule_docs_in_graph`, `test_verbs_memory_recall`,
  `test_verb_alias`, `test_verb_actions_live_daemon`, `test_brief_surfaces`,
  `test_memory_compile_scope`): 968 passed in 18:38. `green-244-c.log` (hooks side:
  `test_instruction_units`, `test_instruction_dispatch`, `test_hooks`, `test_hooks_reproducible`,
  `test_repo_hooks_in_sync`, `test_hook_wiring`, `test_docs_generated`, `test_hook_cost_baseline`,
  `test_compaction_handoff`, `test_hook_install_and_promote`, `test_recall_hook_budget`,
  `test_composition`, `test_agent_limits`): 1416 passed, 1 skipped, 1 xpassed, **2 failed**:
  `test_docs_generated.py::test_cli_tree_section_equals_its_render` and
  `::test_check_mode_reports_drift_and_apply_fixes_it`, E line `- .main` (231 visible commands)`
  against `+ .main` (230 visible commands)`. Both fail with the same E lines at base `3426a12f`
  (`green-244-base-docs.log`: 2 failed, 5 passed): not caused by this branch ([[#open]]).

## Census of sites (the mechanisms) {#census}

- **A default bound outside `@verb`:** `rmx_curate` (two inline numbers), the `ACTION_DEFAULTS` timeout
  keys (graph x5, canon link, focus x2). All now read `verb_timeout`. Left: `_MATRIX_WRITE_BUDGET_S`
  and `DERIVE_DENOTES_TIMEOUT_S` (module constants the declarations also use: one number each, not a
  second source) and `hub.rpc(timeout=30.0)` ([[#open]]).
- **The sync deadline:** one definition (`verbs.SYNC_DEADLINE_S`); readers `verbs_host`
  (`parse`, `_hub_refusal`), `cli/verb_cmds.py`, `modgen` (threshold of `modes`, emitted into
  `verbs.ts`), `client.ts` (the cap).
- **The verb's name:** `rules_check` was the one `VERBS` key without the prefix (`VERBS`, `CLI_MAP`);
  the CLI function and its click command keep their names.
- **A hook argument:** the five commands that carry `--k`, `--scope`, `--pack`, `--max-tokens` or
  `--timeout` (Stop summarize, SessionStart pack, the UserPromptSubmit scan and recall, the PreCompact
  save-state); `hook_args` is checked against what `render_managed` renders.

## Self-audit {#self-audit}

SA-1 real:     `python -m refmatrix.modgen --check` on the clone -> exit 0, no output;
               `python -m refmatrix.modgen --discovery-cases` -> six rows
               (`store_at_cwd` ... `env_root_wins`); `claude plugin validate mod` -> `Validation passed with
               warnings` (the icon); `claude plugin test mod` (a scratch copy, then `green-244-a`) -> `46 pass 0 fail
               Ran 46 tests across 4 files`. The client has not been run against a real daemon socket
               ([[#open]], item 1).
SA-10 power:   the Python and TS tests are RED's, seen failing by red-244 ([[task-24.4-red-notes#tests]],
               `#l443-edits`, `#l446-edits`: setup `ImportError: cannot import name 'modgen' from 'refmatrix'`,
               `AttributeError: module 'refmatrix.verbs' has no attribute 'SYNC_DEADLINE_S'`, `cannot import
               "../src/generated/errors.ts": no such file`). The one test this branch adds,
               `tests/test_hooks.py::test_hook_args_has_a_row_for_exactly_the_commands_render_managed_renders`,
               fails at `c8b01450` (a commit holding the test and a `hook_args` that ignores the flags;
               `green-244-mut.log`: 5 failed, 1 passed): `AssertionError: ('rmx_scan_prompt',
               {'scan_prompt': False})` and the four siblings, E line `assert ('rmx scan-prompt ' in
               '<the rendered commands>') == True`; it passes at `6447fda9` (`green-244-final.log`).
SA-8 handoff:  see [[#open]]: every item is stated with its owner; a bug row id needs the lead (agents allocate none).

## Spec issues {#spec-issues}

spec issues: three.

1. **`modes` and a verb's other actions.** RED's `test_route_modes_match_24_5_r3s_table` wants
   `ROUTES.rmx_graph.modes.describe == "sync"` while `rmx_graph` declares no `describe` (arch-244's `#a2`,
   pinned by `test_the_declared_values_are_arch_244s_a2_table`), and `modes["rmx_curate"] == {"*":
   "submit", "forget": "submit"}` exactly. The one rule that meets both: `modes` holds every declared
   action, plus every action of the verb's `action` enum that resolves `sync` through `"*"`
   (`rmx_graph`: neighbors, co_occur, top, describe, stats; `rmx_curate`: none, its `*` is submit).
   The client's lookup falls back to `"*"`, so an unnamed action behaves the same. Spec R1's `modes`
   sentence should say so.
2. **`mod/src/index.ts` is a loadable hooks module** (arch-244's note `#a7-notes`): `hooks/hooks.json`
   `{"modules": ["../src/index.ts"]}` passes `claude plugin validate` and `claude plugin test`, so no
   `mod/hooks/register.ts` is needed.
3. **The gate's log does not record `claude --version`** (arch-244 a10): `scripts/lane-local.sh` writes no
   such line. The dependency entry names 2.1.333; a run's version is not in its log.

## Open {#open}

1. **No real-socket run of `callVerb`.** The client is tested against a scripted `$.http.fetch` (RED's
   boundary, `workflow/test_mock_registry.md`); the response shape (`{status, ok, text, headers}`),
   the header read and the rejection strings of the 124-byte path are the probe's (2.1.304). The
   re-probe on the engine in use (re-probe row 21; a regular file, a reset, 101 / 104 byte paths) is
   24.5's gate (R12, a8) and replaces `eval/mod_probe/fetch_rejections.json`.
2. **Two `test_docs_generated.py` failures at base** (above): the cli-tree section says 231 visible
   commands and the render at the lane says 230, at `3426a12f` as well. Not touched here; needs a
   bug row (the lead allocates the id).
3. **Default bounds still outside `@verb`:** `hub.rpc(timeout=30.0)` and the two module constants
   (a2 (a)): R13's code-scan check catches none of these forms; arch-244 proposed one bug row
   (family generated-config) for widening the check. Not built here.
4. **Mode lookup for an omitted `action`.** `callVerb` reads `args.action`; a call that omits it gets
   the `"*"` entry, where the host takes the verb's default action (`_action_of`). No verb is
   affected today (`rmx_focus` is the one verb with a default action, `context`, which resolves
   through `"*"`; the other per-action verbs require `action`); a generated `defaultAction` per route would close it. Not in the spec.
5. **The project's own prefilter sidecar** (a5): `prefilterFires` takes the table as its third
   argument and the generated `PREFILTER` is the packaged default; reading
   `.claude/rmx-instructions.prefilter` at the handshake is 24.5 R2 step (i) / 24.6 R6.
6. **Spec edits the answers name** (24.4 R1 `modes`, R4's edit list, AC-3's commit-order wording,
   d9; 24.5 d16 and AC-14; 24.2a R13's meaning of `None`) are the lead's and arch-244's, not made here.
7. **Lane notes:** `lane-local.sh` printed `lockf: ... already locked` for busy slots before taking a
   free one (normal). Two runs exceeded the 600 s Bash cap (18 and 23 minutes) and were read from
   their output files, not by ending the turn.
