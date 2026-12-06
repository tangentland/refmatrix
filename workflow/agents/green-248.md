---
gmd: "0.1"
id: agent-brief-green-248
title: "Brief: green-248 (ch-builder, Sonnet): 24.8's GREEN, Claude Code leaves rmx mcp and the tool names are swept to mcp__rmx__<v> (make red-248's tests pass)"
tags: [agent-brief, green, plan-24, mod]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-248: GREEN for 24.8 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are green-248, `ch-builder` in the **GREEN** role for a **feature** (24.8, retire `rmx mcp`
on the Claude Code path and sweep the tool names; L476, L501, L502): make red-248's tests pass.
**Never change a test RED wrote** (its tests in `tests/test_hooks.py`, `test_composition.py`,
`test_stm.py`, `test_compaction_handoff.py`). A test you think is wrong goes to the lead with its
E line and the requirement; go on with the rest. `rmx mcp` stays for other MCP clients (d1).
Your summary declares `kind: feature GREEN`. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-248`, branch `green-248` at `b2480125`
  (red-248 `f5f803dc` with master `054424f0` merged: 24.7 in). Lane group B, at most 2 runs at a
  time, never slot 7.
- **Read:** the spec `workflow/plans/plan-24-mod-transport-tasks/task-24.8-retire-mcp-and-retarget.md`
  whole, above all `#rev-2026-12-06`, `#rev-names` (`mcp__refmatrix__rmx_<v>` becomes
  `mcp__rmx__<v>`), `#rev-census` (R7's 37 lines), `#rev-answers` (L501, L502; q5 no local dev
  MCP config) and **`#red-rulings` (the eight items govern where the spec was open)**; RED's
  notes `workflow/implementation_summaries/task-24.8-red-notes.md`; `#red-guards`;
  `eval/mod_probe/batch7/batch7-results.md`; 24.7's summary.
- **Build:** what the spec's `#files` names and nothing else: `.mcp.json` leaves the repo root
  and `install.sh`'s scaffold (bug-560); `rmx mcp --help` and `mcp.py`'s docstring say "other
  than Claude Code" (R3); the docs (`CLAUDE.md` `#mcp-servers`, `README.md`,
  `docs/INTEGRATION.md` with an `#other-mcp-clients` section); the templates, agent units and
  the generated hook entries swept to `mcp__rmx__<v>` (R7, both focus entries); the briefing
  names `mcp__rmx__focus_note` first. Re-render what the guards hold in the same commit:
  `.claude/settings.json`, `.claude/agents/`, `.claude/commands/`, the README hooks table, the
  CLI tree in `docs/ARCHITECTURE.md`, the compiled instructions file (under 10,000 B).
- **This machine:** the dev tree's `.mcp.json` and `.claude/` are the live session's config.
  Your edits land only in your clone; the lead applies them to the dev tree at the merge, after
  the deploy enables the mod. No `install-hooks --apply` outside your clone.
- **Run:** RED's tests and the tests of every file you touch, plus `#red-guards`, at your
  committed sha on the local lane (`scripts/lane-local.sh`), in the foreground (Bash timeout
  600000), never `run_in_background`. No test run on an uncommitted tree. Re-run only what a
  change touched. Tallies from the log's verdict line; failures compared by E line. A test you
  add for behaviour RED did not pin is listed in your summary with how it was seen failing.
- **Artifact:** branch commits; `workflow/implementation_summaries/task-24.8-retire-mcp-and-retarget.md`
  (what changed, each AC with its test and tally, the self-audit answers, `#open`). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; no plugin install or settings edit on this machine; caller lists from
  `rg -n` (bug-526); commit any edit before switching branches.
- **Orient first:** a memory recall on 24.8, the MCP retirement and the tool names; context
  lookups on `FOCUS_CAPTURE_MATCHER`, `CLAUDE_BRIEFING`, `mcp_cmd`; name what you found.
- **Time box:** 200 active minutes; report when done or blocked.

limits: tool_calls=500 commits=30 lane_runs=8 active_min=200

## Amendments {#amendments}
