---
gmd: "0.1"
id: task-24.6-merge-notes
title: "Task 24.6 merge notes: the lead's review, the seen-failing record of the tests RED's notes and GREEN's summary give no E line, AC-7 and AC-9"
tags: [task, plan-24, merge, mod]
metadata:
  node_type: summary
  created: 2026-12-06
---

# Task 24.6 merge notes {#root}

rel: depends-on -> [[task-24.6-context-and-observation#red-rulings]]
rel: derives-from -> [[mod-probe-batch8-results]]

The merge of green-246 (`869471ba`: RED red-246 `caf0cab1`, GREEN, amendments A1-A3) and the
lead's test edit (lead-246: RED test #41 held each delivered span to its own item's row,
bug-561). The lead read the `src/` and `mod/src/` diff (37 files, +2,276 / -641): no masked
failure (the two bare `pass` lines are an "already said" branch and a missing state file). {#lead}

## Seen failing {#seen-failing}

RED's notes give each RED test's E line. Five tests the merge adds have none there: two of
RED's guards (green at base by design, each with an in-test plant) and three of GREEN's. The
guards and A1's two tests were run against one mutant commit, `0a244d75` on branch
`lead-246-mut` (never merged: M1 the shell twin writes the call log, M2 a textless call's text
rides in the ring, M3 the curator line is never suppressed, M4 no legend rebuild after a
hold-out), log `lead-246-mut.log` (lane, `rmxtest4`): 6 failed, each for its reason. {#seen-failing-lead}

- tests/test_stm.py::test_the_shell_twin_writes_no_call_log_and_a_prompt_only_word_reaches_no_digest_or_context E AssertionError: the shell twin wrote a call log: ['sess-guard-24-6.calls.log', 'sess-guard-24-6.calls.idx'] (mutant 0a244d75 M1, log lead-246-mut.log)
- tests/test_stm.py::test_capture_records_spawns_textless_through_the_verb E AssertionError: the text was written into the store (mutant 0a244d75 M2, log lead-246-mut.log; all three ids: Agent, SendMessage, mcp__refmatrix__rmx_context)
- tests/test_verb_host_http.py::test_a_mods_prompt_gets_the_curator_line_once_per_change E AssertionError: bug-476: the mod's push got an unchanged line twice (mutant 0a244d75 M3, log lead-246-mut.log)
- tests/test_use_observations.py::test_a_withheld_payload_has_the_legend_of_its_kept_rows E AssertionError: L298 (2): the rate-1 legend ['ct', 'an', 'gr', 'part'] is not its kept rows' codes [] (mutant 0a244d75 M4, log lead-246-mut.log)
- tests/test_scan_prompt_dedup.py::test_scan_prompt_capture_past_a_tier_one_cut_maps_the_other_symbols renamed from `test_scan_prompt_capture_past_a_tier_one_stop_maps_the_other_symbols` (C7: the token stop is a byte cut under R10's byte budget; its assertions moved, listed in GREEN's summary `#c7-list`)


A second mutant, `5e6c0d81` then `b4d40212` on branch `lead-246-mut2` (never merged: M5 no
row-id decode, M6 `--mod-guard` over a skipped write not refused, M7 the overflow line past
its cap, M8 `rmx context` takes one symbol, M9 an `allow` decision in `mod/src`, M10 the
scan's content past its byte budget), logs `lead-246-mut2.log` and `lead-246-mut2b.log`,
covers GREEN's A1-A3 tests and RED's `allow` guard; three C7 tests are renames.

- tests/test_injection_capture.py::test_sections_past_the_byte_fit_are_stored_as_dropped_bytes renamed from `test_bundles_past_the_token_stop_are_built_and_stored_as_dropped_tokens` (C7: the token stop is a byte cut under R10; `test_names_mode_records_later_bundles_as_not_built` folded in as its `names` mode)
- tests/test_injection_capture.py::test_content_after_a_tier_1_cut_is_stored_with_text renamed from `test_content_after_a_tier_1_token_stop_is_stored_with_text` (C7)
- tests/test_scan_prompt_dedup.py::test_scan_prompt_capture_past_the_byte_fit_carries_the_successor renamed from `test_scan_prompt_capture_past_the_token_stop_carries_the_successor` (C7)
- tests/test_context.py::test_rmx_context_resolves_the_percent_encoded_id_a_scan_row_prints E AssertionError: `rmx context tern%20colony` did not resolve 'tern colony' (mutant 5e6c0d81 M5, log lead-246-mut2.log; both ids)
- tests/test_context.py::test_every_row_id_escape_decodes_back E AssertionError: ("'\\t'", 'a%09b%09', 'a%09b%09') (mutant 5e6c0d81 M5, log lead-246-mut2.log)
- tests/test_hooks.py::test_mod_guard_on_a_project_that_already_has_rmx_hooks_records_nothing_without_force E AssertionError: bug-562: --mod-guard without --force exited 0 (mutant 5e6c0d81 M6, log lead-246-mut2.log)
- tests/test_scan_prompt_block_order.py::test_the_overflow_line_a_scan_printed_runs_as_printed E AssertionError: `rmx context doc-2#root doc-3#root …` exited 1: Error: MUTANT M8: one SYMBOL only (mutant 5e6c0d81 M8, log lead-246-mut2.log)
- tests/test_mod_gates.py::test_no_mod_source_builds_an_allow_decision_and_a_planted_one_is_flagged E AssertionError: ['rules.ts'] (mutant 5e6c0d81 M9, log lead-246-mut2.log)
- tests/test_scan_prompt_block_order.py::test_the_prompt_command_prints_at_most_its_budget_with_scan_overflow_and_curator E AssertionError: assert 10411 <= 8488 (mutant b4d40212 M10, the content past its byte budget, log lead-246-mut2b.log; M7, the overflow line past its cap, survived it: the fixture's overflow line is short)

{#seen-failing-list}

## AC-7 and AC-9 {#lead-acs}

- **AC-7:** re-probe rows 5, 6, 7, 20, N1 and N2 all hold (batch 5); the recorded `mod_guard`
  that allows exactly those classes is `prompt,tool,stop,rules`, written at the install window
  with the user's go (d9), where bug-562's refusal makes a skipped settings write loud. **Corrected 2026-12-06 (0920-B1):** not `rules` until the rules leg delivers its `context` answers (B1's fix); until then the recorded mod_guard is `prompt,tool,stop`.
- **AC-9:** holds (batch 8, run 3): one prompt, one tool call and one subagent tool call each
  left one ring event under the session id, from the mod alone. {#lead-acs-body}
