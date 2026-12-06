---
gmd: "0.1"
id: agent-brief-arch-248
title: "Brief: arch-248 (ch-architect, Opus): 24.8's spec revision for build (checked against 24.5 as merged, 24.6 and 24.7 as approved, 2.1.337's facts, the RED list)"
tags: [agent-brief, spec, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# arch-248: 24.8 ready for RED {#root}

rel: implements -> [[plan-of-plans#queue]]

You are arch-248, `ch-architect`. 24.8 (retire `rmx mcp` on the Claude Code path, sweep the
tool names) is a **feature** whose spec is approved (L365); you revise it for build, as
arch-245, arch-246 and arch-247 did (L476). RED and GREEN follow in separate hands. You write
no `src/`, no `mod/` code and no test. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-arch-248`, branch `arch-248`, base master (the
  dispatch names the sha).
- **Read:** `workflow/plans/plan-24-mod-transport-tasks/task-24.8-retire-mcp-and-retarget.md`
  whole; L361, L364 (Q140: the tool names), L365, L476, L497, L500 in
  `workflow/ledgers/rulings.md`; plan-24 `#reprobe` rows 12, 17, 23, 24 and their records in
  `eval/mod_probe/batch4/`, `batch5/`; `task-24.5-mod-core.md` (summary in
  `workflow/implementation_summaries/`); 24.6's spec `#rev-2026-12-05` and `#rev-answers`;
  24.7's spec `#rev-2026-12-05` and `#rev-answers` (d4: the deploy copy loads in every
  session); `mod/` as merged; the memories `reference_claude_code_mod_probe_facts_2_1_337`
  and `feedback_mcp_server_reload_and_orphans`; `CLAUDE.md` `#mcp-servers`.
- **Write:** the spec revised in place, one `#rev-2026-12-06` table: (1) every name, file,
  field and command the spec cites checked with `rg -n` against master, each drift a row
  (note: `.mcp.json` is tracked, and on this workstation it is edited, uncommitted, to point at
  `.venv-eval`); (2) the mod's tool names as 24.5 registers them and 2.1.337 shows them,
  against L364's `mcp__rmx__<verb>`: what R7 sweeps to, with its evidence; (3) R1's gate: each
  of rows 12, 17, 23, 24 answered by a record (cite it) or still to probe (the lead's, a
  proposed row); (4) R7's sweep as a census from `rg -n "mcp__refmatrix__"` over the tree,
  grouped by owner (templates, units, hooks, docs, skills, memories: the lead's); (5) the RED
  list: each AC to its test file and name, with the E line it fails with at HEAD; (6) open
  choices as questions, one line each, with a recommendation.
- **Lint:** `python3 tools/gmd/lint.py <file>`, then `./scripts/lint-gmd.sh` (exit 0; set
  `RMX_DEV_PYTHON` to the dev tree's `.venv-eval/bin/python` if the clone has no venv).
- **Artifact:** branch commits; report as text: the spec sha, the drift rows, the census size,
  the RED list's size, the open questions.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; no tests
  run; no plugin install, marketplace add or settings edit on this machine; caller lists from
  `rg -n` (bug-526); never export `REFMATRIX_ROOT`; never read or write another agent's clone.
- **Orient first:** a memory recall on 24.8, the MCP retirement and the tool names; context
  lookups on `FOCUS_CAPTURE_MATCHER` and `mcp.py`; a bug-registry search on the
  `generated-config` family; name what you found.
- **Time box:** 120 active minutes; report when done or blocked.

limits: tool_calls=250 commits=8 lane_runs=1 active_min=120

## Amendments {#amendments}
