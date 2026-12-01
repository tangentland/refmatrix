---
gmd: "0.1"
id: impl-fix-hooknoise
title: "fix-hooknoise: bug-473 to bug-476, hook text and capture noise (kind: bug fix)"
tags: [implementation-summary, bug-fix, hooks, stm]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-01
  author: fix-hooknoise
---

# fix-hooknoise {#root}

rel: implements -> [[agent-brief-fix-hooknoise]]
rel: related-to -> [[finished-bugs#bug-473]]
rel: related-to -> [[finished-bugs#bug-474]]
rel: related-to -> [[finished-bugs#bug-475]]
rel: related-to -> [[finished-bugs#bug-476]]

kind: bug fix. Branch `fix-hooknoise` in `/Volumes/littlebig/refmatrix-fix-hooknoise`, base
`c67d7bd5`, under the brief `workflow/agents/fix-hooknoise.md`. The tests are the lead's (L418)
and were not changed. No change to the hook generator or `.claude/settings.json`. {#where}

## What changed {#changes}

- **bug-473** `instructions.failure_report`: every failure line (dispatcher, capture, agents,
  handoff) ends `, newest <ts of the newest row it counts>`, built once (`newest`) and appended
  by all four branches; the report regexes still match (`since (\S+) ` and the counts are
  unchanged).
- **bug-474** `stm.py`: one `_tmp_for(path)` returns `.<name>.<pid>.tmp`; all 11 temp writes in
  the module take their name from it (focus graph, pre-snapshot, tasks, marks, subject pointer,
  in-flight sidecar, compaction marker, errors-truncated rewrite, pointer, pointer-error
  watermark, consumed-rows file). Census: `grep -n '\.tmp' src/refmatrix/stm.py` shows no other
  temp name. The hidden name matches no `*.json` / `*.jsonl` glob. The lost update under the
  read-modify-write stays bug-332.
- **bug-475** one predicate, `stm.is_agent_message` (prompt starts `<agent-message ` after
  leading whitespace), read through `HookEnvelope.is_agent_message`. `cli._resolve_query_env`
  (the one reader of the hook's prompt: scan-prompt, memory recall and context) resolves such a
  prompt to `""`, so `scan-prompt` prints nothing and logs no row. `memory recall --stdin-json`
  also sets `log_query.suppress` (new: a call that was never a query writes no `query.log` row)
  and `emit` returns before the recall events and the capture record. Positional, `--text` and
  `--prompt` queries are the user's own and are not tested.
- **bug-476** `cli/hub_cmds.py` `_curator_line_already_said`: with `CLAUDE_CODE_SESSION_ID` set
  the line prints once per session and again only when its sha changes (one file per session,
  `<store>/curator_said/<session>.sha`, per-process temp name); a state that cannot be read or
  written is said on stderr and the line prints. Unset: prints every call, as before.

## Tests {#tests}

The lead's seven tests (bug-473 x4 kinds, bug-474 x4 events, bug-475 x2, bug-476 x1) pass.

- `fix-hooknoise-r1.log` at `03ad49cf`, 12 files: 3 failed, 1006 passed, 1 xpassed. The bug-475
  `memory recall` case failed (`E AssertionError: bug-475: memory recall searched (1 query
  row(s)) ...`: the recall wrapper writes one `query.log` row on every exit), fixed in
  `94ab77ad`. The other two, `test_compaction_handoff.py::test_a_refused_bridge_start_is_loud_counted_and_pointed_at[writer-held]`
  and `::test_versions_and_bridge_blocks_say_state_version_and_lag[behind]`, fail with `E
  ModuleNotFoundError: No module named 'tests.test_plan2_remedy'`: the module is absent at
  base `3bcffce6` (`git ls-tree`), so they are not this change's; no registry row names them.
- `fix-hooknoise-r3.log` at `94ab77ad`: 364 passed, 1 xfailed
  (`test_scan_prompt_dedup`, `test_recall_hook_budget`, `test_injection_capture`,
  `test_telemetry_adoption`, `test_memory_recall_exclude_mtype`, `test_hook_wiring`).
- `fix-hooknoise-r2.log` is a collection error (`tests/test_telemetry_outcomes.py` imports
  `run` from `eval/`), not a result.

## Self-audit {#self-audit}

```
SA-1 real:     the lead's tests run the generated hook commands and `rmx curator status`
               as a subprocess on a throwaway store (tests/test_hook_wiring.py,
               tests/test_scan_prompt_dedup.py); log workflow/review-output/fix-hooknoise-r3.log
SA-10 power:   the lead's RED logs workflow/review-output/lead-hooknoise-red{,2,3}.log show each
               failing at base for its reason, e.g. bug-473 "the dispatcher line does not end
               with its newest row's time", bug-474 "a input capture wrote through a fixed temp
               name ... IsADirectoryError ... i1b3cap01.pre.json.tmp"
SA-8 handoff:  none new; bug-332 (lost update) stays open under its row
```
