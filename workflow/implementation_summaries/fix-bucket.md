---
gmd: "0.1"
id: impl-fix-bucket
title: "fix-bucket: use_observations.bucket counts the mod's mcp__rmx__ read tools as search (L501 q3)"
tags: [implementation-summary, change, plan-24, use-observations]
metadata:
  node_type: implementation-summary
  date: 2026-12-06
---

# fix-bucket {#root}

rel: implements -> [[agent-brief-fix-bucket]]
rel: implements -> [[task-24.8-retire-mcp-and-retarget#rev-answers]]

kind: change

## What changed {#changed}

`src/refmatrix/use_observations.py`: a new `_MCP_TOOL_PREFIXES` maps each MCP client's tool
prefix to the verb name it stands for (`mcp__refmatrix__` keeps the verb's name, the mod's
`mcp__rmx__` drops its `rmx_`, L364). `bucket` walks that table: a tool under either prefix is
`search` exactly when its verb is in `_MCP_READ_TOOLS`, else `other`. The `mcp__refmatrix__`
rule is unchanged in effect; nothing else moved. Before, the mod's `mcp__rmx__context` (24.6's
`tool.call` observes it under that name) counted `other` ([[task-24.8-retire-mcp-and-retarget#rev-2026-12-06]] row 16, row 21).

## Test {#test}

`tests/test_use_observations.py::test_mode_buckets_a_refmatrix_mcp_tool_under_either_prefix`,
parametrized over `mcp__rmx__context` (search), `mcp__rmx__memory_add` (other),
`mcp__refmatrix__rmx_context` (search), `mcp__refmatrix__rmx_memory_add` (other). Each case
runs `rmx verb run rmx_focus_observe --session S` (a real child, `tool-pre` then `tool`, no
daemon: the in-process host path) on a throwaway sandbox store, then the reader the hook calls,
`use_observations.mode_counts(root, S, None)`, and asserts one ring event in the expected bucket.

Run once at `d4e6a7e2` on lane group B (slot rmxtest4):
`workflow/review-output/fix-bucket-d4e6a7e2.log`: `4 passed in 1.80s`, exit 0.

## Census {#census}

Sites that name a refmatrix MCP prefix (`rg -n "mcp__refmatrix__|mcp__rmx__|_MCP_READ_TOOLS"
src/ scripts/ .claude/hooks`): `use_observations.py` `bucket` (this change, the one rule both
prefixes now share); `hooks.py:142-144` `FOCUS_CAPTURE_MATCHER`; `scripts/score-injection-blocks.py:393`;
the eleven agent templates' `tools:` lists. The last three are 24.8's, by its spec's site list
([[task-24.8-retire-mcp-and-retarget#rev-2026-12-06]]); the brief scopes this change to
`bucket` ("nothing else"). The matcher needs no change here: the mod's tools reach the ring
through 24.6's `tool.call`, not the shell hook.

## Self-audit {#self-audit}

```
SA-1 real:     rmx verb run rmx_focus_observe --session S (child process, sandbox store) then
               mode_counts -> lane log fix-bucket-d4e6a7e2: "4 passed in 1.80s"; each case
               asserts mode == {<want>: 1, rest 0}, mode_n 1
SA-10 power:   N/A: kind change, no red run (L413-L415); the defect is 24.8 spec
               #rev-2026-12-06 row 16 (mcp__rmx__context fell to `other`)
SA-8 handoff:  hooks.FOCUS_CAPTURE_MATCHER, scripts/score-injection-blocks.py, agent templates
               -> task-24.8-retire-mcp-and-retarget#rev-2026-12-06 (R7's site list)
```
