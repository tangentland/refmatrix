---
gmd: "0.1"
id: agent-brief-arch-247
title: "Brief: arch-247 (ch-architect, Opus): 24.7's spec revision for build (checked against 24.5 as merged and 2.1.337's facts, B3's generated version, the RED list)"
tags: [agent-brief, spec, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-05
---

# arch-247: 24.7 ready for RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-247, `ch-architect`. 24.7 (distribution) is a **feature** whose spec is approved
(L365); you revise it for build, as arch-245 and arch-246 did (L476). RED and GREEN follow in
separate hands. You write no `src/`, no `mod/` code and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-247`, branch `arch-247`, base master (the
  dispatch names the sha).
- **Read:** `workflow/plans/plan-24-mod-transport-tasks/task-24.7-distribution.md` whole; L361,
  L365, L476, L497 in `workflow/ledgers/rulings.md`; the 24.5 spec's `#rev-2026-12-04` rows A1,
  A2, B1-B4 (B3: generate `mod/src/version.ts` from `pyproject.toml` in `modgen`, carried here);
  `workflow/implementation_summaries/task-24.5-mod-core.md`; plan-24 `#reprobe` rows 9, 10, 22,
  26, 29-32 and `eval/mod_probe/batch4/`, `batch5/` results; the memory
  `reference_claude_code_mod_probe_facts_2_1_337` (plugin options are never read from project
  settings: `pluginConfigs["rmx@inline"].options` lives in user, `--settings` or managed
  settings); `mod/` as merged; the `release-deploy` skill's deploy steps; `modgen.py`.
- **Write:** the spec revised in place, one `#rev-2026-12-05` table: (1) every name, file,
  field and command the spec cites checked with `rg -n` against master (24.5 merged), each drift
  a row; (2) B3 folded (the release bump touches `pyproject.toml` only); (3) what 2.1.337's facts
  change (options from settings, the `--plugin-dir` and `CLAUDE_CODE_PLUGIN_DIRS` load, an
  installed copy against a dev copy, row 22 still to probe: the lead's); (4) the RED list: each
  AC to its test file and name, with the E line it fails with at HEAD; (5) open choices as
  questions, one line each.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0).
- **Artifact:** branch commits; report as text: the spec sha, the drift rows, the RED list's
  size, the open questions.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; no tests
  run; no plugin install or marketplace add on this machine; caller lists from `rg -n`
  (bug-526); never export `REFMATRIX_ROOT`; never read or write another agent's clone.
- **Orient first:** a memory recall on 24.7, the marketplace and plugin distribution; context
  lookups on `modgen.py` and the release skill; a bug-registry search on the
  `generated-config` family; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=250 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}
