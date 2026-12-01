---
gmd: "0.1"
id: impl-task-24.2a-hook-verbs-explicit-session
title: "Task 24.2a GREEN: the hook paths the mod takes over are verbs with an explicit session (caller context, five verbs, @verb fields, declared timeouts)"
tags: [implementation-summary, green, mod, plan-24, task-24-2a, verbs, session]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
---

# green-242a: hook verbs with an explicit session {#root}

rel: implements -> [[agent-brief-green-242a#root]]
rel: implements -> [[task-24.2a-hook-verbs-explicit-session#acceptance]]
rel: derives-from -> [[impl-task-24.2a-red-notes]]

kind: feature GREEN (L415). Branch `green-242a`, base `02d43ff4` (red-242a's tests, master merged;
master merged again before the report, so fix-hooknoise's bug-473..476 are in). No test was written
or changed. Lane runs used: 4 of 12, all `scripts/lane-local.sh` group B; logs
`workflow/review-output/green-242a-run{1,2,3,4}.log`. {#head}

## Orient {#orient}

- Memory recall on "explicit session verbs caller": nothing.
- Context lookups (the clone has no store, so read from the files): `verbs.resolve_session_source`,
  `telemetry.resolve_event_session`, `stm.Stm.record`, `instructions.fire`. bug-100's mechanism
  (scan-prompt's STM seeds and composite take the newest ring) is closed for the scan verb by R2;
  bug-103 (a subagent's calls land in the parent ring) is not touched here.
- Registry (`memory-session`, bug-100, bug-103): no row covers the caller context. The mechanism
  "the pid ladder answers inside the host" is d2; the sibling mechanism "a helper picks the newest
  ring itself" is census item 2 below.

## What was built {#built}

- `refmatrix/caller.py` (new): `Caller`, `CALLER`, `caller()`, `push_caller()`. Below `telemetry` and
  `use_observations` so the engine reads the context without importing `verbs` (the L2 layering
  ratchet); `verbs` re-exports the same objects (`verbs.CALLER`, `verbs.caller`).
- `verbs.resolve_session_source`: explicit, then `CALLER.session` (source `caller`), then the
  envelope, then the ladder only when the caller is not `in_host`; `in_host` with nothing named
  records one `host-no-session` row, raises `SessionUnresolved` for a read or write and answers
  `(None, "none")` for an event (d2).
- `telemetry`: `INVOCATION_SOURCES` gains `mod`; `invocation_source()` answers the caller's
  `invocation` first; `resolve_event_session(..., session=)`; `recall_channel(trigger=)`.
- `session` on the verbs that resolve one: `rmx_context`, `rmx_memory_recall`, `rmx_memory`
  (forwarded to recall), and `--session` on `rmx context` and `rmx memory recall`; `scan.scan_prompt`
  takes `session` and uses it for the STM seeds and the composite (bug-100).
- `@verb(surface, writes, tier, deferred, timeouts, idempotent_by)` (R11, R13, R14) with
  `verbs.verb_timeout(name, action)`; the six fields join `verb_schema()` entries and so each verb's
  hash. `mcp._build_tools` keeps `surface == "model"`.
- Engine verbs (`surface="engine"`, not MCP tools): `rmx_focus_observe` (body in the new
  `stm_capture.observe`, the helpers moved out of `cli/focus_cmds.py` unchanged), `rmx_scan_prompt`
  (the CLI body incl. U1's hold-out and the capture record, behind the push rule), `rmx_sync`
  (`flush`, `enqueue`), `rmx_rules_fire` (`instructions.fire` returning data; `fire` gains `units`,
  `parse_envelope`, `decision_of`, `render_decision`). `rmx_focus` gains action `summarize`
  (`promote`, `global_`), the CLI's old body incl. the hook-writes queue and the subject filing.
- CLI twins (D7: output and exit codes unchanged): `focus hook` (the four moved events), `scan-prompt`,
  `sync --flush-queue` / `--enqueue-only`, `rules fire` (PreToolUse/PostToolUse), `focus summarize`
  now map their options to the verb and render its data. `session-start`, `compact-marker`,
  `SessionStart`, `primer`, `grep`, `ingest-gmd` stay CLI bodies. `CLI_MAP` / `CLI_ACTIONS` /
  `LEGACY_UNPAIRED` / `INTERNAL_CLI` moved as the parity tables RED edited expect.
- R13: `_call`, `global_recall_rows`, `attach_context`, `session_memories`, `session_memory_get`,
  `_memory_add_write`, `_memory_recall_rows` take a required `timeout`; the numeric literals in verb
  bodies are `verb_timeout(...)` reads. The module budget constants stay (a test patches
  `MEMORY_READ_BUDGET_S` as its test-sized knob); `@verb(timeouts=...)` names the same values.

## Decisions where the spec left a choice {#decisions}

- **The push.** `push_caller()` (`hook_event == "UserPromptSubmit"`) is the one definition. The scan
  verb writes the capture record when it holds; U1's hold-out follows `use_observations.observed`,
  true for `invocation == "hook"` or a push `in_host` (L421 (1)). The `scan-prompt` CLI sets
  `hook_event` for a text render so its capture record is written as before, but it is never
  `in_host`, so an agent's own CLI call is still not held out.
- **`rmx_scan_prompt.text`** has no trailing newline (L421 (2)); `blocks` is one entry:
  `{block_id: "scan-prompt", block_sha: sha256 of the bytes the CLI prints, text}`. `deliver=` is an
  internal callback so the CLI prints the payload before the call's rows are written, as before.
- **`rmx_sync.flush`** dials `flush_queue` once (`retries=0`), so a held writer is `VerbBusyError`
  (AC-4); a held writer does not make `flush_queue_async` raise, it acks at once. The CLI's `--async`
  form reaches the same verb through the internal `async_handoff=True` (declared bound `flush-async`).
- **Bug-475** (fix-hooknoise): the predicate is `stm.is_agent_message`; the scan and the recall
  (trigger `prompt`) verbs answer nothing for a subagent's report, as the CLI does.

## Tests {#tests}

RED's tests and the files of the code touched, at the shas named. Verdict lines from the logs.

| run | sha | files | tally |
|---|---|---|---|
| run1 | `5d2b9b95` | RED's 8 files, the hook suites (`test_hook_wiring`, `test_hooks`), `test_store_identity`, `test_hooks_reproducible`, `test_import_layering_census`, `test_split_module`, `test_save_state`, `test_composite` | `4 failed, 943 passed` |
| run2 | `fdcf495d` | the 34-file touched-code set | collection error, `tests/test_telemetry_outcomes.py`: `E ModuleNotFoundError: No module named 'run'` (master's bug-481/482 fix covers its imports) |
| run3 | `fdcf495d` | the same set without that file | `5 failed, 1580 passed, 1 xfailed` |
| run4 | `86d79ddb` (code as of `1c763125`) | RED's 8 files, `test_verb_daemon_states`, `test_verb_actions`, `test_store_identity`, the hook suites, `test_scan_prompt_dedup`, `test_telemetry_outcomes`, `test_compaction_handoff`, `test_injection_capture`, `test_hook_writes` | `5 failed, 1423 passed`: exactly the five spec-conflicting tests below; every RED test, `test_memory_get_verb_is_bounded_on_a_held_writer` and master's new tests pass |
| run5 | `28188135` (the lead's test edits merged, `bdac34e7`) | `test_store_identity`, `test_verb_actions`, `test_verb_daemon_states` | `469 passed`: the five conflicting tests pass |

Failures, by their E line (the five spec conflicts were edited by the lead and pass in run5):

- run1 `test_sync_flush_against_a_held_writer_raises_busy_and_opens_no_catalog` (RED's test):
  `Failed: DID NOT RAISE VerbBusyError`: `flush` had dialled the async op. Fixed in `fdcf495d`; passes
  in run3 (not in its FAILED list).
- run3 `test_memory_get_verb_is_bounded_on_a_held_writer`: `the timeouts that reached the transport
  sum to 10.00 s against a 2 s budget`: the body had read the declared bound instead of the patched
  `MEMORY_READ_BUDGET_S`. Fixed in `1c763125`; rerun in run4.
- Tests that conflict with the spec, left unchanged for the lead (L421 (7)), sent as a message:
  `test_store_identity::test_ac1_...` (`Extra items in the left set: writes, tier, idempotent_by,
  timeouts, deferred, surface`); `test_verb_actions::test_batch_a_verb_is_a_generated_mcp_tool_with_its_actions[rmx_focus]`
  (`Extra items in the left set: 'summarize'`); `test_verb_daemon_states::test_recall_schema_documents_its_knobs_and_carries_no_dead_session_prop`
  (`assert 'session' not in {...}`: R2/R9 put `session` on `rmx_memory_recall`);
  `test_verb_actions::test_global_recall_rows_keeps_an_answered_refusal_plain` and
  `test_verb_daemon_states::test_attach_context_names_busy` (`TypeError: ... missing 1 required
  keyword-only argument: 'timeout'`: R13).
- At base too (the three source files are unchanged against `02d43ff4`): `test_import_layering_census::test_l2_...`
  (`daemon.py: 1 imports of refmatrix.verbs, ratchet 0`; `handoff.py: 2 ..., ratchet 1`) and
  `::test_a_member_reads_the_core_late_and_holds_no_global` (`state_cmds.py:427: binds from the
  package`).

## Census of sites {#census}

1. **A session resolved by the pid ladder inside a verb.** Every verb whose body or a module-level
   helper calls `resolve_session_source` / `resolve_event_session` now declares `session`: the
   gate (RED's `_session_gate_failures`, run on the tree) lists none; at base it listed `context`,
   `memory`, `memory_recall`. The resolver is the one place that reads `CALLER`.
2. **A helper that picks the newest ring itself.** `scan._stm_seed_ids` and the composite
   (`build_topic_composite_pending`) take `session`; with none they still fall back to the newest
   ring (the CLI with an unresolved session). `composite.build_topic_composite` (the `rmx_focus`
   composite action) already carried `session`.
3. **A numeric timeout inside a verb body or on a reached helper.** The gate lists none (33 at base).
4. **A second copy of the capture body.** `focus hook`'s helpers lived in the CLI; they are in
   `stm_capture` once and imported back under their old names (`cli._last_assistant_text`,
   `cli._git_milestone_calls`, `cli._is_ambient_prompt`, which now calls `stm.is_ambient_text`).
5. **The scan emitters** (capture record, hold-out, events) moved to the verb layer once.

## R14: the class of every write action {#r14}

`natural` = a repeat leaves the state of one run; `None` = not confirmable; a field name = a ring or
JSONL record carries it and a duplicate is skipped. `transaction` is used by no action here: 24.2
decides which catalog writes it covers.

| verb | action | class | reason |
|---|---|---|---|
| `rmx_focus_observe` | all | `tool_use_id` | the ring's events carry it; a `tool` repeat answers `{"recorded": false, "replayed": true}` |
| `rmx_sync` | `flush`, `enqueue` | `natural` | the queue is a set; a second flush drains nothing |
| `rmx_rules_fire` | all | `None` | a repeat appends ledger rows and the once-ledger answers it differently |
| `rmx_focus` | `summarize` | `natural` | upsert by `focus_summary_<slug>` |
| `rmx_focus` | `clear`, `clear_subject` | `natural` | emptying and unsetting |
| `rmx_focus` | `detour`, `return` | `None` | each pushes or pops a mark |
| `rmx_memory` | `add`, `promote`, `forget`, `reclassify`, `retag`, `link`, `score`, `bulk_forget`, `dedup`, `brief` | `natural` | keyed by name or id, or set-valued |
| `rmx_memory_add`, `rmx_memory_compile`, `rmx_derive_denotes`, `rmx_ingest`, `rmx_change_subject` | all | `natural` | upsert by name; derived edges; re-ingest of one path |
| `rmx_curate`, `rmx_taxonomy`, `rmx_curator`, `rmx_canon`, `rmx_matrix` | each write action | `natural` | flags, set adds and removes, get-or-create |
| `rmx_task` | `push`, `pop`, `swap` | `None` | stack operations |
| `rmx_focus_note`, `rmx_save_state`, `rules_check` | all | `None` | each appends an event, a dated document or ledger rows |
| `rmx_bus_pub` | all | `None` | each publish is a new message |
| `rmx_bus_read` `mark_read` `delete` `archive` `unarchive` `purge` | all | `natural` | a cursor or a status |

## Open items {#open}

- **The recall verb is not the push yet (d7).** Under a push caller `rmx_memory_recall` emits the
  `prompt_recall` events with the caller's session and `invocation`, which AC-4 requires; the CLI's
  hold-out arm, `cue` and capture record for `prompt_recall` still live in `cli.memory_cmds._RecallCall`.
  Moving that class (about 300 lines, fifteen existing test files read its rows) is its own task;
  24.6 needs it before the mod calls the recall as the push. Not a registry row yet: the lead decides
  (a bug row or a 24.6 acceptance criterion).
- `cli._file_under_active_subject` is no longer called by `focus summarize` (the verb files under the
  subject itself); two tests and the hint census name it, so it stays until they are changed.
- `rmx_sync` has no schema-level async hand-off: the Stop hook's form is the internal `async_handoff`,
  which only the CLI passes. 24.6 decides how the mod does a fire-and-forget flush.
- `tools/split_maps/cli.json` still lists the eight helpers that moved to `stm_capture` under
  `focus_cmds` (the file records task 29.5's move; they are imported there).
- The merge of master into the branch trips the `fixed-is-reachable` commit check (bug-473..476,
  481, 482 "newly read fixed"): the rows are master's own.

## Self-audit {#self-audit}

```
SA-1 real:     PYTHONPATH=<clone>/src python -m refmatrix.cli focus hook --event input|tool-pre|tool|tool|say,
               throwaway store, HOME in a temp dir -> rc=0 each; `focus tail -s S-SA1` ->
               "input: fix the wombat registry / tool: Bash ls / say: done with the thing"
               (the second `tool` for toolu_9 recorded nothing). The lane runs drive the real CLI
               (`scan-prompt`, `rules fire`, `focus summarize`, `sync`) in subprocesses.
SA-10 power:   RED's tests fail at their base for the reasons `task-24.2a-red-notes.md#tests` lists
               (logs red-242a-run1..3); the held-writer test also failed at `5d2b9b95` with the E line above.
SA-8 handoff:  the recall push emitters, the async hand-off, the cli.json note above -> `#open`;
               six conflicting tests -> the lead (message).
```
