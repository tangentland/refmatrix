---
gmd: "0.1"
id: agent-brief-arch-246
title: "Brief: arch-246 (ch-architect, Opus): 24.6's spec revision for build (L479's S form, bug-549..552, checked against 0.91.0 and 24.5, the RED list)"
tags: [agent-brief, spec, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-05
---

# arch-246: 24.6 ready for RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-246, `ch-architect`. 24.6 (context and observation) is a **feature** whose spec is
approved (L365); you revise it for build, as arch-245 did for 24.5 (L476). RED and GREEN follow
in separate hands. You write no `src/`, no `mod/` code and no test. 24.5's GREEN is in flight
(green-245); the lead re-checks your 24.5 names against its code at its merge. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-246`, branch `arch-246`: master with
  red-245's tests merged (`mod/tests/`, `tests/mod_fixtures.py`); the dispatch names the sha.
- **Read:** `workflow/plans/plan-24-mod-transport-tasks/task-24.6-context-and-observation.md`
  whole; L361, L365, L425, L476, L478, L479 in `workflow/ledgers/rulings.md`; bug-549 to bug-552
  in `workflow/bug_registry.md`; `workflow/measurements/relational-context-form-2026-12.md`
  (`#recommendation`); the 24.5 spec `task-24.5-mod-core.md` with its `#rev-2026-12-04` table
  (rows A1, A2 are the lead's, 2026-12-05) and the exports red-245's tests pin (`mod/tests/`);
  plan-24 `#reprobe` and `eval/mod_probe/batch4/batch4-results.md` (rows 17, 21, 23, 24, 30 on
  2.1.337: subagents and teammates get mod events and tools); what 0.91.0 built that 24.6
  touches (`hooks.py`, `search_hooks.py`, `stm_capture.py`, `recall_pack.py`, `context.py`,
  `verbs.py`, `mod/src/generated/*`).
- **Write:** the spec revised in place, one `#rev-2026-12-05` table: (1) L479's S form folded
  into the injection requirements (legend, labeled sparse rows, row totals, stable ids, prose
  out of the block, the byte cap), with bug-551 and bug-552 placed: fixed inside 24.6 or a
  prerequisite, one line why; bug-549 and bug-550 likewise; (2) L425's AC-11 and AC-12 checked
  as written; (3) every name, file, field and error the spec cites checked with `rg -n` against
  master and against 24.5's spec and RED's pins, each drift a row; (4) the RED list: each AC to
  its test file and name, with the E line it fails with at HEAD; (5) each re-probe row 24.6
  relies on that is still `to probe` (5, 6, 7, 18, 19, 20), one line on what its answer could
  change. A choice the spec or a ruling leaves open is a question, one line.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec sha, the drift rows, the RED list's
  size, the open questions.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; no tests
  run; caller lists from `rg -n` (bug-526); never export `REFMATRIX_ROOT`; never read or write
  another agent's clone.
- **Orient first:** a memory recall on 24.6, injection presentation and the relational form
  (`feedback_injection_presentation_rules`, `feedback_context_format_by_model_judgement`);
  context lookups on `prompt_recall`, `scan_prompt`, `stm_capture`; a bug-registry search on the
  `retrieval-ranking` and `generated-config` families; name what you found.
- **Time box:** 150 active minutes; report when done or blocked.

limits: tool_calls=300 commits=8 lane_runs=1 active_min=150

## Amendments {#amendments}
