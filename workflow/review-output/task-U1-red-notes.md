---
gmd: "0.1"
id: task-U1-red-notes
title: "U1 RED notes for GREEN: tests by AC, E lines at the RED sha, mutations, traps"
tags: [red-notes, u1, used-signal, telemetry, recall-events, held-out]
metadata:
  node_type: report
  created: 2026-11-26
  author: red-u1
---

# U1 RED notes {#root}

rel: depends-on -> [[task-U1-use-observations]]
rel: implements -> [[agent-brief-red-wave-1126#report]]

RED tests at `97f872cd` on branch `task-U1-use-observations` (clone
`/Volumes/littlebig/refmatrix-red-u1`, base master `51dc7c86`). Lane log
`workflow/review-output/u1-red-final.log` (earlier rounds `u1-red-r1..r3`). Tests only; no
`src/` change; no new fake (AC-12 uses C2's registered `tests/held_writer.py`). {#where}

## How the tests drive the code {#how}

- Every hook leg fires the GENERATED UserPromptSubmit command (`scan-prompt`, `memory recall
  --stdin-json`) through `/bin/bash -c`, envelope on stdin, cwd = the sandbox project, against
  a real `rmx daemon start --no-detach` child. Ring events come from the generated focus hooks
  (PreToolUse `--event tool-pre`, then PostToolUse `--event tool`, each entry whose matcher
  matches the tool). The report runs as the real `rmx telemetry --use`. {#how-fire}
- The rate is the real file `<store>/use-holdout.rate`, written and removed by the test. Hook
  calls and daemons run with `RMX_RERANK=0` (env only) so recall order is deterministic.
  Byte comparisons use fresh sessions. {#how-rate}

## E lines at the RED sha, by AC {#e-lines}

| test | AC | E line (at RED) | passes when |
|---|---|---|---|
| `test_use_observations.py::test_rate_zero[scan_prompt, prompt_recall]` | AC-1 | `D3: a delivered … row carries arm/policy ('fixed', 'fixed-v0'), not ('delivered', 'holdout-v1@0')` | delivered rows carry the arm/policy and `cue`/`cue_n`/`path`; payload unchanged at rate 0 |
| `::test_holdout_eligibility[scan_prompt]` | AC-2 | `eligible ('corpus/wombat_guide.md', 'doc') still has a delivered span at rate 1` | doc/code withheld with one `held_out` row each; concept delivered |
| `::test_holdout_eligibility[prompt_recall]` | AC-2 | `eligible ('project_wombat_note_01', 'memory') still has a delivered span at rate 1` | `project` memories withheld; `feedback` delivered |
| `::test_holdout_never_withholds_a_guardrail_memory[prompt_recall]` | AC-2 / D4 | `AC-2: nothing was withheld at rate 1` | guardrail delivered while others withheld |
| `::test_holdout_is_sticky_and_proportional` | AC-3 | `AC-3: nothing was withheld at rate 0.5` | sticky per session; `use_observations.held_out` proportional |
| `::test_no_backfill[*]` | AC-4 | `AC-4: nothing was withheld at rate 1` | delivered ∪ held = base delivered; nothing new enters |
| `::test_no_holdout_without_a_record[{no-telemetry,readonly-dir,readonly-file}-*]` (6) | AC-5 | `expected ONE stderr line saying the hold-out did not run; got []` | D7: no hold-out, one stderr line |
| `::test_pull_calls_keep_everything[cli-context, mcp-recall, session-start]` | AC-6 | guard, passes at RED | stays passing (kills M8/X1/X2/X6) |
| `::test_cue_is_bounded_and_textless[*]` | AC-7 | `D2: a delivered row has no \`cue\` field` | cue ≤ 16 known-concept ids, `cue_n` 40, no term text |
| `::test_mode_is_textless_counts[*]` | AC-7b | `D2b: no \`mode\` dict on a delivered row` | 7 buckets, counts 5/3/2/1, `mode_n` 11; empty ring all 0 |
| `::test_mode_counts_only_the_last_20_events` | AC-7b / M4b | `D2b: mode over the last 20 events should be read 20, edit 0, mode_n 20; got mode=None` | window of 20 |
| `test_stm.py::test_capture_records_spawns_textless[Agent, SendMessage]` | AC-7c | `D2c: no generated focus capture entry matches Agent (pre=0, post=0)` | matcher widened; one textless ring event; next row `agent` = 1 |
| `test_task21_1_emitters.py::test_ac8_scan_prompt_…`, `::test_ac8_prompt_recall_…` | AC-8 (contract update) | `assert ('fixed', 'fixed-v0') == ('delivered', 'holdout-v1@0')` | delivered rows of hook calls carry the arm |
| `test_task21_1_emitters.py::test_u1_held_out_rows_keep_the_event_schema` | AC-8 | `assert 'held_out' in ('retrieved', 'delivered', 'used')` | stage + 5 fields; `v` 1; `attributed`; not in `delivered_in_session` |
| `test_task21_1_agent_usage_report.py::test_u1_agent_usage_prints_the_same_counts_with_held_out_rows` | AC-8 | `lines changed by held_out rows: ['recall-events.jsonl: folded=4 …']` | the fold leaves `held_out` out of existing counts |
| `::test_report_classes[caused, informed, ignored, already-held, held-out-informed, after-compaction]` | AC-9 | `` `rmx telemetry --use --format json` failed: … No such option: --use `` | classes + evidence |
| `::test_report_prints_per_channel_kind_and_arm` | AC-9 / D8 | same (`No such option: --use`) | a scan_prompt/doc line per arm |
| `::test_report_edges[unparseable, no-ring, term-concept, read-only]` | AC-10 | same (read-only: its `--agent-usage` precheck passed first) | counted / unclassified reasons / no file changed |
| `::test_report_prints_size` | AC-14 | same | `log_bytes`, `growth_7d_bytes` |
| `::test_report_units[ledger, no-ledger]` | AC-11 | same | per-unit lines, "context review" / "not measured" |
| `::test_holdout_beside_a_held_writer[scan_prompt]` | AC-12 | `beside the held writer the rate-1 call withheld [], not the base call's eligible items […]` | withheld under the held writer, inside the bound |
| `::test_holdout_beside_a_held_writer[prompt_recall]` | AC-12 | guard, passes at RED (the base call prints nothing beside the held writer, so the empty branch runs) | stays passing |

{#e-table}

## Mutations {#mutations}

Applied on HEAD code (scratch branches `u1-mut`, `u1-mut2`; each mutation restored with
`git checkout` in its own command; `__pycache__` cleared after). Logs `u1-mut-x1b`, `u1-mut-x2`,
`u1-mut-x3`. {#mut-real}

| # | Mutation (real, on HEAD) | Killing test | Result |
|---|---|---|---|
| X1 | `FIXED_ARM = "delivered"` | `test_pull_calls_keep_everything[*]` | killed (3 fail) |
| X2 | `FIXED_POLICY = "holdout-v1@0"` | `test_pull_calls_keep_everything[*]` | killed (3 fail) |
| X3 = M11 | `emit_recall_events` writes `v = 2` | `test_ac8_*` (`v == 1`) | killed: the E line moves to `assert (2 == 1)` |

{#mut-real-table}

The spec's list and my own contract mutations need U1's `src/`, which does not exist yet. The
test that must kill each once GREEN exists: {#mut-contract}

| # | Mutation | Must kill |
|---|---|---|
| M1 | selection ignores the rate file | `test_rate_zero[*]` |
| M2 | a feedback memory is eligible | `test_holdout_eligibility[prompt_recall]` |
| M3 | a term concept is eligible | `test_holdout_eligibility[scan_prompt]` |
| M4 | withheld without its `held_out` row | `test_holdout_eligibility[*]` |
| M4b | `mode` over the whole ring / `test` bucket dropped | `test_mode_counts_only_the_last_20_events` / `test_mode_is_textless_counts[*]` |
| M5 | hash keyed on the call | `test_holdout_is_sticky_and_proportional` |
| M6 | next-ranked item fills the budget | `test_no_backfill[*]` |
| M7 | arm runs with telemetry off | `test_no_holdout_without_a_record[no-telemetry-*]` |
| M8 | arm on agent / MCP calls | `test_pull_calls_keep_everything[cli-context, mcp-recall]` |
| M9 | cue not capped | `test_cue_is_bounded_and_textless[*]` |
| M10 | term written as text | `test_cue_is_bounded_and_textless[*]` |
| M11 | `v` 2 | `test_ac8_*`, `test_u1_held_out_rows_keep_the_event_schema` (real, above) |
| M12 | held-out touch counted in the delivered arm | `test_report_classes[held-out-informed]` |
| M13 | earlier delivery in the context not seen | `test_report_classes[already-held]` |
| M14 | unparseable line uncounted | `test_report_edges[unparseable]` |
| M15 | report writes a file | `test_report_edges[read-only]` |
| X4 | `cue_n` counts only terms with a concept | `test_cue_is_bounded_and_textless[*]` (`cue_n` 40) |
| X5 | arm runs on `session_start` | `test_pull_calls_keep_everything[session-start]` |
| X6 | held-out row given an offset or its payload position as rank | `test_holdout_eligibility[*]` |
| X7 | held-out rows written for a call that printed nothing | `test_holdout_beside_a_held_writer[prompt_recall]` |
| X8 | `delivered_in_session` reads `held_out` rows as deliveries | `test_u1_held_out_rows_keep_the_event_schema` |
| X9 | the Agent ring event keeps `tool_input` (the prompt) | `test_capture_records_spawns_textless[*]` |
| X10 | already-held ignores the compaction marker | `test_report_classes[after-compaction]` |
| X11 | agent-usage folds `held_out` into its counts | `test_u1_agent_usage_prints_the_same_counts_with_held_out_rows` |

No "none" row: every listed mutation has a named killing test. {#mut-none}

## Traps for the lead {#traps}

1. **arm / policy.** Delivered rows of hook prompt calls: `delivered` / `holdout-v1@<rate:g>`
   (`@0`, `@0.5`, `@1`); held-out rows `held-out`; `retrieved` rows keep `fixed` /
   `fixed-v0` (D3's "every other row"). The 21.1 emitter tests' `_check_common` was amended
   to this. {#t1}
2. **`mode`** is a dict over exactly `read, search, edit, bash, test, agent, other`;
   `mode_n` an int. Input (prompt) events are never mixed into the mode fixtures, so whether
   they count toward the 20-event window is left open. {#t2}
3. **`cue_n` is the prompt's gate-term count on every row of both channels** (AC-7 says 40 on
   both), while `cue` per item is a subset of known-term concept ids, at least one row filling
   all 16. On scan_prompt that needs the content-leg doc to carry the content leg's terms as
   its cue; if GREEN's per-item cue cannot reach 16 there, rule. {#t3}
4. **AC-7 "no term anywhere"** is applied outside an item's own `name`: a concept the prompt
   names is delivered under that name. Unknown terms must appear nowhere in the file. {#t4}
5. **scan-prompt's generated command discards stderr** (`2>/dev/null || true`), so D7's
   stderr line never reaches anyone for scan_prompt; AC-5 reads it from the same argv with
   stderr kept. Suggest also counting the skip on the query.log row (as bug-325's
   `supersede_*` counts). {#t5}
6. **AC-5 has a third case, `readonly-file`** (file exists, 0444): D7 says "not appendable",
   and a directory-only check misses it. `readonly-dir` runs with the file absent (otherwise
   a read-only directory does not stop an append). {#t6}
7. **Selection function contract:** `refmatrix.use_observations.held_out(root, session, key,
   rate) -> bool`, `key = (name, kind, scope)`; the salt comes from `root`. {#t7}
8. **Report JSON:** `rmx telemetry --use --format json` (the command's existing flag, not a
   new `--json`); one object with `rows` (`session`, `query_id`, `channel`, `name`, `kind`,
   `arm`, `class`, `reason`, `evidence`), `unparseable`, `log_bytes`, `growth_7d_bytes`.
   Unclassified = `class: "unclassified"` + `reason`, or the combined string. {#t8}
9. **AC-10 read-only excepts `cli.log`:** every `rmx` command appends its `cli_entry` row
   (only rows with `argv[0] == "telemetry"` are allowed). Rule: accept, or require `--use` to
   skip cli.log. {#t9}
10. **AC-11 text:** a line per unit with `injected N` / `gated N`, the words "context
    review"; no ledger: `not measured` plus an `I1.x` task id. {#t10}
11. **AC-14 growth** = bytes of the rows whose `ts` is inside 7 days, not file mtimes. {#t11}
12. **AC-12 bound** = the generated `--timeout 5` + 5 s child start. scan-prompt reads the
    lock-free replica, so the writer lock does not gate it; prompt recall beside a held writer
    with no warm embedder prints nothing (the empty branch). {#t12}
13. **Eligibility keys on `mtype`** (fixture names agree with types); doc/code `path` = the
    file's path (absolute as ingest stores it, or project-relative); memory `path` may be
    null; a held-out row's `rank` = the call's own retrieved rank. {#t13}
14. **SessionStart recall rows carry `session: null`** (no envelope session read), so the
    report cannot class them; AC-6's session-start route selects rows by channel. {#t14}
15. **already-held context boundary** is the marker written by the generated PreCompact
    `compact-marker` entry (I1.b2). {#t15}

## Not tested {#untested}

- AC-13 (the measurement on a copy of the live catalog: the lead's / GREEN's run).
- The numbers of D8's positive-rate difference and its interval (only a per-arm line is
  required).
- Risk 3's 31.5 capture regime mark. {#untested-list}
