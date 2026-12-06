---
gmd: "0.1"
id: task-24.6-red-notes
title: "Task 24.6 RED notes: context and observation, the tests, the E line each fails on at base, the guards, the spec issues"
tags: [task, plan-24, red, mod, typescript, context, observation]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# Task 24.6 RED notes {#root}

rel: implements -> [[agent-brief-red-246]]
rel: evidence-for -> [[task-24.6-context-and-observation#red-list]]
rel: depends-on -> [[task-24.5-red-notes#kit]]

Branch `red-246`, base `fcb2d792`; the tests' head is `f8143e01` (this file is committed after it). No
`src/` and no `mod/src/` code. Written: `mod/tests/{context,observe,stop,rules,standdown}.test.ts`;
`mod/tests/support.ts` (the harness's additions, `modReady`, `beneathOf`); tests added to
`tests/test_stm.py`, `test_use_observations.py`, `test_verb_host_http.py`, `test_sync_fails_loudly.py`,
`test_modgen.py`, `test_hooks.py`, `test_hook_wiring.py`, `test_verb_actions.py`,
`test_scan_prompt_block_order.py`, `test_mod_gates.py` (`TS_TEST_FILES` + 5, one guard); two rows in
`workflow/test_mock_registry.md`. One existing test is edited (`test_hook_wiring.py::
test_every_prompt_hook_command_keeps_its_stderr`: `curator status` is REPORTED and no longer exempt, R8). {#summary}

## Orient {#orient}

- Memory recall: `reference_claude_code_mod_probe_facts` (2.1.304) and its 2.1.332 amendment (the loader's
  form rule, `agent.spawn` answers `{model, agentId}`, tool events carry no agent type, `tool.check` events
  carry `input` nested); the recall on 24.6, injection and the relational form returned nothing.
- Context: `rmx-master context scan_prompt` and `tool_event_fields` answer from the deployed store (they
  still show `cli.py::_tool_event_fields`: they know nothing of 24.2a's move); the clone's own files were
  read instead: `scan.py` (`scan_prompt` anchors on CONCEPTS only: `match_concepts`), `stm_capture.py`
  (`observe`, `_tool_event_fields`, `recorded_tool_use`), `stm.py` (`inflight_begin`, `inflight_sweep`,
  `events_n`, `clear`), `hooks.py` (`_claude_hook_block`, `_counted`, `_capture_cmd`), `context.py`
  (`direction_from_anchor`, `render_text_spans`), `hook_reports.py`.
- Bug registry: no row on the mechanism of a TS test kit or a guard census; the guard census follows the
  `test_every_prompt_hook_command_keeps_its_stderr` pattern (a census that plants its own bypass). {#orient-body}

## Tests, the predicted and the exact E line at base {#tests}

TS run: `workflow/review-output/red-246-ts-84c6a545.log` (`claude plugin test` on a `git archive` of
`84c6a545`: 110 tests in 18 files, 95 pass, 15 fail; the 95 are 24.4's and 24.5's and one guard).
Python run: `workflow/review-output/red-246-final2-f8143e01.log` (lane B, `rmxtest4`, 43 nodes: 38 failed,
5 passed; the five are guards) and `red-246-final-84c6a545.log` (the same 38 failures at the tests' head).
Earlier runs at earlier shas: `red-246-a-fcbda09e.log`, `red-246-b1-b0ed3f58.log`,
`red-246-b2-e1c22286.log`. The brief says 37 tests; `#red-table` has 42 rows (issue 1), which are the
16 TS tests and the 43 pytest nodes below (53 REDs, 6 guards). A TS custom message is cut by `claude plugin
test` (bug-559): a few lines read `expect(received).toBe()` there and the message is the one in the file.
{#tests-lead}

| # | node | predicted | exact at base |
|---|---|---|---|
| 1 | `context.test.ts` › the `input` observe resolves before scan, recall or curator is requested | `expected rmx_focus_observe(input) first, received no http.fetch op` | `AssertionError: expected rmx_focus_observe(input) first, received no http.fetch op` |
| 2 | › the three texts are added in order, an empty one omitted, the prompt read from `e.text` | `expected 3 added texts, received the event unchanged` | `AssertionError: expected 3 added texts (EARLIER, SCAN-T, RECALL-T), received ["EARLIER"]` |
| 3 | › each call carries `caller.hook_event` and `prompt_id`, `n` restarting after `/clear` | `no http.fetch op` | `AssertionError: rmx_scan_prompt: no http.fetch op or no caller.hook_event` |
| 4 | › a failed scan leaves the other texts and one line `rmx: prompt.submit: scan unavailable: …` | `expected a ui.log op naming scan, received none` | `AssertionError: expected a ui.log op naming scan, received none` |
| 5 | `tests/test_verb_host_http.py::test_a_push_over_http_writes_one_capture_row_per_verb_and_withholds_a_held_out_item` | `AssertionError: rmx_memory_recall: expected 1 capture row, received 0` | `AssertionError: rmx_memory_recall: expected 1 capture row, received 0` |
| 6 | `tests/test_use_observations.py::test_prompt_recall_under_a_mod_caller_writes_the_rows_the_cli_writes` | `AssertionError: hold-out, cue and capture rows differ: cli 1, verb 0` | `AssertionError: hold-out, cue and capture rows differ: cli 1 capture, verb 0; stages cli {'retrieved': 21, 'delivered': 6, 'held_out': 6} verb {'retrieved': 21, 'delivered': 12, 'held_out': 0}` |
| 7 | `tests/test_stm.py::test_a_ring_tool_event_carries_the_builders_fields` (4 ids: shell-read, verb-read, shell-git, verb-git) | `AssertionError: ring event has no 'origin'` | `AssertionError: ring event has no ['tool', 'cwd', 'origin']: {…}` (each of the four) |
| 8 | `::test_a_subagents_call_carries_origin_agent_on_both_transports` (shell, verb) | `AssertionError: origin: expected 'agent:a1', received None` | `AssertionError: origin: expected 'agent:a1', received None` (both) |
| 9 | `::test_an_abandoned_line_carries_the_park_records_fields` | `AssertionError: abandoned event has no 'tool_use_id'` | `AssertionError: abandoned event has no ['tool', 'cwd', 'tool_use_id', 'origin']: {…}` |
| 10 | `::test_tool_event_fields_is_one_public_builder_with_no_shim` | `AttributeError: module 'refmatrix.stm_capture' has no attribute 'tool_event_fields'` | the same |
| 11 | `::test_a_refused_call_is_compared_on_both_transports` | `AssertionError: the verb's tool event does not hold the refusal` | `AssertionError: the verb's tool event does not hold the refusal: {…}` |
| 12 | `observe.test.ts` › every call: `tool-pre` before `next`, `tool` after it … | `expected rmx_focus_observe(tool-pre) before next, received no http.fetch op` | the same |
| 13 | › a call to `mcp__rmx__context` is observed around the mod's answer | `expected rmx_focus_observe(tool) for mcp__rmx__context, received none` | the same |
| 14 | › an Edit enqueues its path with `rmx_sync(enqueue)`; a Read does not | `expected an rmx_sync request, received none` | `AssertionError: Edit: expected an rmx_sync request, received none` |
| 15 | › each hook returns `next`'s answer while observing it, and a failed observe is queued | `expected rmx_focus_observe around the call, received no http.fetch op` | `expect(received).toBe()` Expected 2 Received 0 (the message is cut, bug-559); the file's message is that line |
| 16 | `stop.test.ts` › main loop: one `say` with `e.answer`, summarize with deadline 8, then the flush | `expected rmx_focus_observe(say), received no http.fetch op` | the same |
| 17 | › with `agentId`: the flush only | `expected 1 rmx_sync request, received 0` | `AssertionError: expected 1 rmx_sync request, received 0` |
| 18 | › the flush sends `handoff: true` synchronously, returns on the ack, `sync_errors` become a line and a status | `expected rmx_sync with handoff, received no request` | the same |
| 19 | `tests/test_sync_fails_loudly.py::test_the_sync_verbs_handoff_acks_and_carries_the_recorded_error` | `AssertionError: expected {'queued': True, …}, received the flush's counts` | `AssertionError: expected {'queued': True, …}, received the waiting flush's error: 1 path(s) refused, their entities kept: …/x.md` (the waiting flush RAISES over the broken memory x) |
| 20 | `tests/test_modgen.py::test_the_sync_handoff_routes_sync` | `KeyError: 'handoff'` | `KeyError: 'handoff'` |
| 21 | `rules.test.ts` › with `rules` recorded, a sidecar hit calls `rmx_rules_fire` with R6's envelope; a miss calls nothing | `expected an rmx_rules_fire request, received none` | the same |
| 22 | › a deny answers `{decision: "deny", reason}`; a pass returns `next`'s verdict | `expected decision deny, received ENGINE-ANSWERED` | `AssertionError: expected decision deny, received allow` |
| 23 | › a held daemon, a verb error and an abort each give `next(e)`, `failures` + 1 … | `expected rmx.health.failures 1, received undefined` | `AssertionError: expected rmx.health.failures 1, received 0` |
| 24 | `tests/test_hooks.py::test_mod_guard_prefixes_exactly_the_moved_entries_of_the_listed_classes` (prompt, prompt-tool-stop, rules) | `Error: No such option: --mod-guard` | `AssertionError: fixture: --apply --mod-guard failed: Usage: rmx install-hooks … Error: No such option: --mod-guard` (all three) |
| 25 | `::test_a_guarded_entry_exits_0_on_a_fresh_marker_and_runs_on_a_60s_old_one` (prompt, tool, stop) | `Error: No such option: --mod-guard` | the same as 24 (all three) |
| 26 | `::test_check_is_clean_after_apply_with_the_mod_guard` | `Error: No such option: --mod-guard` | the same as 24 |
| 27 | `standdown.test.ts` › `RMX_MOD_EVENTS` is the recorded `mod_guard` list … | `expected RMX_MOD_EVENTS "prompt,tool,stop", received no env.set op` | `AssertionError: expected RMX_MOD_EVENTS "prompt,tool,stop", received ""` (24.5 sets it empty) |
| 28 | `tests/test_hook_wiring.py::test_no_generated_rmx_command_masks_outside_counted` | `masked outside _counted: scan-prompt, curator status (2), primer, sync --enqueue-only` | `AssertionError: masked outside _counted: {'off': ['PostToolUse: sync --enqueue-only', 'SessionStart: curator status', 'SessionStart: primer', 'UserPromptSubmit: curator status', 'UserPromptSubmit: scan-prompt'], 'off-no-memory-hooks': …, 'all': …}` |
| 29 | `::test_curator_status_is_reported` | `AssertionError: 'curator status' not in hook_reports.REPORTED` | `AssertionError: ('scan-prompt', 'memory recall', 'handoff remind')` (the message prints `REPORTED`) |
| 29b | `::test_every_prompt_hook_command_keeps_its_stderr` (the existing test, edited) | not listed | `AssertionError: ('scan-prompt', 'memory recall', 'handoff remind')` on its first line |
| 30 | `tests/test_verb_actions.py::test_curator_status_answers_the_line_the_hook_prints` | `KeyError: 'text'` | `KeyError: 'text'` |
| 31 | `tests/test_stm.py::test_an_agent_call_under_a_mod_caller_keeps_its_text_in_the_call_log_only` (Agent, SendMessage, mcp) | `AttributeError: module 'refmatrix.stm' has no attribute 'call_log_get'` | the same (all three) |
| 32 | `::test_a_70000_byte_prompt_is_cut_to_65536_with_truncated_and_its_length` | the same | the same |
| 33 | `::test_a_second_tool_pre_for_the_id_appends_nothing` | the same | the same |
| 34 | `::test_the_get_seeks_by_the_index_past_overwritten_records` | the same | the same |
| 35 | `::test_call_text_answers_through_the_verb_and_the_cli` | `VerbArgsError: unknown focus action 'call_text'` | `refmatrix.verbs.VerbArgsError: unknown focus action 'call_text'` |
| 36 | `::test_the_call_log_reader_has_one_caller_and_a_planted_second_fails` | `AssertionError: stm.call_log_get: 0 callers in src/, expected 1` | `AssertionError: stm.call_log_get: 0 callers in src/, expected 1: []` |
| 37 | `tests/test_scan_prompt_block_order.py::test_a_symbol_section_is_a_legend_and_labeled_sparse_rows` | `AssertionError: no '# legend' line in the scan text` | the same |
| 38 | `::test_the_legend_reads_each_relation_from_the_anchor[concept]` (the `code` leg: issue 5) | the same | the same |
| 39 | `::test_prose_stays_out_of_the_rows_in_a_block_labelled_by_kind` | `AssertionError: no block labelled 'memory', 'doc' or 'code'` | the same (it prints the prose scan text) |
| 40 | `::test_the_stops_count_bytes_and_rows_past_the_budget_are_named_by_id` | `AssertionError: no '+N more' line naming the cut rows` | `AssertionError: no '+N more' line naming the cut rows; the last line is '# [+3 block(s) omitted by --max-bytes 2783]'` |
| 41 | `::test_a_held_out_row_is_withheld_and_the_capture_names_its_span` | `AssertionError: no S row for the held-out item` | `AssertionError: no S row for the held-out item in the rate-0 text: …` |
| 42 | `tests/test_mod_gates.py::test_claude_plugin_test_passes_every_ts_test_file` (`TS_TEST_FILES` + 5) | `AssertionError: claude plugin test ran no context.test.ts` | `AssertionError: claude plugin test mod: exit 1` (the files exist and fail, so the run exits 1 first) |

{#tests-table}

### Guards, green at HEAD by design {#guards}

Run `red-246-final2-f8143e01.log` and the TS log: each passes at base and plants its must-fail case.

- `tests/test_mod_gates.py::test_no_mod_source_builds_an_allow_decision_and_a_planted_one_is_flagged`
  (AC-5, no `allow`): a copy of `mod/src` with `decision: 'allow'` in a planted file is flagged by name; an
  `allow` in a comment is not.
- `tests/test_stm.py::test_the_shell_twin_writes_no_call_log_and_a_prompt_only_word_reaches_no_digest_or_context`
  (AC-10, paired with rows 31 to 34): the shell twin writes no `*.calls.*`; a word only in a spawn prompt is in
  no file but the log pair, the digest or the topic composite. Its must-fail case plants the word in a ring
  line and the same checker reports `stm/<session>.jsonl`.
- `rules.test.ts` › with `rules` not recorded no `rmx_rules_fire` request is made (R6's off state; green at
  base because no `tool.check` hook exists). Its must-fail case is test 21, which makes the request once the
  class is recorded.
- Planted inside the REDs, so each census is seen to pass a right render and fail a wrong one BEFORE the new
  option exists: test 24 runs `_guard_problems` on a hand-prefixed render (R7's text put in front of the moved
  entries) and on the unprefixed one; test 25 runs its five marker states on that hand-prefixed render; test 28
  plants an `rmx planted 2>/dev/null || true`, a `_counted` command and the option-off captures; test 36 plants
  a second reader; test 11 reads both transports.
- Not changed and still green: `tests/test_stm.py::test_observe_leaves_the_ring_the_shell_hook_leaves_and_drops_a_duplicate_tool_event`,
  `::test_capture_records_spawns_textless`; `tests/test_instruction_dispatch.py::test_rules_fire_verb_returns_the_decision_the_cli_prints_for_every_fixture`;
  `tests/test_modgen.py::test_prefilter_table_is_the_bash_sidecars_and_its_cases_agree_with_bash`;
  `mod/tests/prefilter.test.ts`, `sidecar.test.ts`; `tests/test_use_observations.py::test_scan_prompt_verb_returns_the_bytes_the_cli_prints_and_pushes_only_as_a_push`.
- `tests/test_stm.py::test_capture_records_spawns_textless_through_the_verb` (3 ids: Agent, SendMessage, mcp):
  the verb's half of `test_capture_records_spawns_textless` (U1 AC-7c, which the spec says RED adds): one ring
  event with the tool name, the text in no file; it plants a ring line holding the word and the checker
  reports it. Passes at base. {#guards-body}

A throwaway sketch of the mod's hooks (scratchpad, not committed: `prompt.submit`, `tool.call` observe,
`turn.complete`, `tool.check`, the `handoff` route, `RMX_MOD_EVENTS`) made 109 of the 110 TS tests pass on
`84c6a545`'s tree; the one left is the post half of test 21, which the sketch did not write. So the world and
the harness can go green. {#sketch}

## Spec issues for the lead {#issues}

1. **The count.** `#red-table` has 42 rows, the brief says 37. Row 38's `code` leg has no test (issue 5);
   parametrised rows expand: 16 TS tests (15 REDs, 1 guard) and 43 pytest nodes (38 REDs, 5 guard nodes).
2. **R4's return form.** Today `_tool_event_fields` returns a tuple; the spec says it returns `terse`, `refs`
   and `detail` "plus" four. Pinned: a DICT with those seven keys.
3. **R9's names.** The spec writes `stm.call_log_get(session, tool_use_id)`: there is no root. Pinned
   `call_log_get(root, session, tool_use_id)` and `call_log_append(root, session, tool_use_id, text)` (the
   module's helpers take the store root), the answer `{"text", "truncated", "length"}` (`length` = the full UTF-8
   byte length; `text` is the 65,536-byte cut), the index line `tool_use_id offset length`, the files
   `stm/<session>.calls.log` and `.calls.idx`, the verb call `rmx_focus(action="call_text", session,
   tool_use_id)` and `rmx focus call-text --session S <tool_use_id>` printing the text. An MCP call's text is
   not pinned beyond "holds the string argument". `tests/test_verb_parity.py`'s seeds (`_ACTIONS_SEED`,
   `CLI_ACTION_INVOKE`) need the `focus call-text` row from GREEN; they are not mine.
4. **A refused call (row 11).** The spec says the call "is recorded as a `tool` event holding the refusal" and
   the shell's difference "is read at build time". Pinned: the mod passes `next`'s whole answer as `result`
   (`{isError: true, result: "<reason>"}`); the ring's `tool` event carries `refused` holding the reason; the
   shell path leaves the abandoned park (matched by `tool_use_id`, which row 9 adds). A ruling is wanted on the
   field name and on whether `refused` is stored whole.
5. **R10's form, and its `code` anchor.** Pinned from the spec's examples: a `# legend` line, then
   `<code> = <text>` lines (the caller code's text holds "caller", the callee's "callee"); a row is one line
   `#<rank> <id> [<kind>] [@<path>] <cell>... n=<cells>` with `code` or `code:L12` / `code:w0.5` cells; a kind
   block is `# memory` / `# doc` / `# code` and its prose; the overflow is the LAST line `+N more: rmx context
   <id> ...`, outside `max_bytes`, under `OVERFLOW_LINE_BYTES` = 512 (a value the spec gives no number for:
   "its own small cap", q3). AC-13 and row 38 name a "code anchor": a scan prompt resolves its symbols to
   CONCEPTS only (`scan.match_concepts`), so a code unit is a row of a concept section and never an anchor; no
   entry point reaches the second leg, so only `concept` is tested. Drop the leg or say how a code anchor arises.
6. **Existing tests that pin the P render.** R10 changes the scan's text, so these read it and will break at
   GREEN: `tests/test_scan_prompt_block_order.py` (the order tests above mine), `test_scan_prompt_content_fusion.py`,
   `test_scan_prompt_dedup.py`, `test_injection_capture.py`, `test_score_injection_blocks.py`,
   `test_hook_reports.py`, `test_use_observations.py` (the U1 fold tests: `=== context for`, the footer
   `[~N tokens …]`) and the `tests/fixtures/injection_score` files. The spec names none; they are GREEN's or
   the lead's to move to S, not mine.
7. **`mod_guard`.** Pinned: `.claude/rmx-hooks.json` `flags.mod_guard`, a list of `prompt`, `tool`, `stop`,
   `rules` in the order given; `rmx install-hooks --apply --mod-guard a,b` (a plain `--apply` keeps it); the
   guard is R7's text in front of the moved entries (the census does not pin where, only before the first
   process); the moved entries per class are in `tests/test_hooks.py::_MOVED`. `--mod-guard none` is not
   tested. With none recorded the mod works NO class (q7): every TS test of a class records it (`modReady`).
8. **TS forms pinned.** `prompt.submit`: `next({...e, context: [...(e.context ?? []), ...texts]})`, texts in the
   order scan, recall, curator, an empty one omitted; recall `k`, `scope`, `pack` from `HOOK_ARGS`, `trigger`
   `"prompt"`; the scan's `text` and the recall's `query` are `e.text`; `caller` = `{hook_event, prompt_id}`;
   `n` restarts at 1 for a new session id even when `rmx.focus` still names the old one. `tool.call` observe:
   `args` `{event, tool, input, tool_use_id, cwd, agent_id?, result?}`, `result` the whole answer. `turn.complete`:
   `rmx_focus` `{action: summarize, promote: true}` a submit with `deadline_s` 8; the flush `{action: flush,
   handoff: true}` with no `mode` and `deadline_s` ≤ 25; a `sync_errors` entry is one `ui.log` line holding it
   and the word "sync" and the status line holds it. `tool.check` (batch 3: `input` nested): the envelope is
   `{hook_event_name, tool_name, tool_input, session_id, cwd}` + `agent_id`/`agent_type` for a subagent; the
   post half is `tool.call` after `next`, `PostToolUse` with `tool_response`; a failure is one transcript line
   and a status that name `rules` and `rmx.health.failures` + 1 (`$.state` key `rmx.health`). The `context`
   answer of `tool.check` and of the post half (rows 6 and 7) has no test: the spec's own forms are open.
9. **q3's overflow cap.** The user's amendment (L497) asks for "its own small cap" and says the hook's clamp is
   the budget plus that cap; the number is not stated. 512 B is mine.
10. **AC-12's real-daemon test is heavy** (`gitproj`, a daemon, a broken memory): at base the waiting flush
    raises, so the E line is the test's own re-wording of that raise, not the spec's "received the flush's counts".
11. **AC-11 and AC-1's push tests share the U1 fixture store** (`uo`: a real daemon, a corpus, memories): the HTTP
    test imports the fixture from `tests/test_use_observations.py`, so a run of both files builds it twice.
12. **A row's wording kept from 24.5:** the observe hook is registered before 24.5's per-tool hooks (R2); test 13
    reads it on `mcp__rmx__context` through the harness (the beneath op is never reached).
13. AC-7 and AC-9 are the lead's (probe records, the engine run); R7's two timings are GREEN's. `tests/test_mod_gates.py`
    ran on the lane slot with `claude` at `~/.local/bin/claude`, so the gate test fails for the TS list, not for a
    missing binary. {#issues-body}

## Self-audit {#self-audit}

- Ran it for real (SA-1): the TS tests on a `git archive` of the committed sha with `claude plugin test` (the
  log above); the Python tests on lane B at four shas, the last `f8143e01`; every E line is quoted from a log.
- The test reaches the wiring (SA-2): the TS tests run the real `register` through the harness, the hooks
  tests run the real `rmx install-hooks` and the generated commands under `bash -c`, the stop and prompt
  tests send the mod's own request bodies, the push tests go through a real daemon (over `rmxd-http.sock` for
  row 5); the stm tests use the shell hook and the verb.
- Census of siblings (SA-3): the masks (rows 28, 29) are a census over every option setting of the census
  table with the existing `_CENSUS_OPTIONS`; the guard classes are a census over the render; the P-render
  tests that will break are listed (issue 6).
- The guard can fire (SA-6): each new guard and census plants its must-fail case, and the census of rows 24 and
  25 is seen on a hand-built right render before the option exists.
- Each test fails for the reason it names (SA-10): the table; the differences from the predicted lines are
  rows 7, 9, 19, 22, 23, 24, 25, 27, 42, and each is named above.
- Slips. (1) Before the first commit of a test I ran throwaway probes of the generated hook block (a Python
  render of `hooks.render_managed` into a temp directory, under the dev tree's venv with `PYTHONPATH` on the
  clone) to read what the masks look like; no test and no live store was touched. (2) I ran a sketch of the
  mod's hooks in a scratchpad copy of `84c6a545`'s archive (uncommitted, `src/sketch.ts` and edits of three
  files there), as red-245 did; the committed files are only the tests. (3) `claude plugin test` ran twice on
  archives of `c29bb0d0` and `84c6a545`; lane runs: 5 of 6. {#self-audit-body}
