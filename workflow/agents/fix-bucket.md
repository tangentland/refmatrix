---
gmd: "0.1"
id: agent-brief-fix-bucket
title: "Brief: fix-bucket (ch-builder, Sonnet): use_observations.bucket counts the mod's mcp__rmx__ read tools as search (L501 q3)"
tags: [agent-brief, change, plan-24, use-observations]
metadata:
  node_type: brief
  created: 2026-12-06
---

# fix-bucket: the mod's read tools are searches {#root}

rel: implements -> [[plan-of-plans#queue]]

You are fix-bucket, `ch-builder`. **Kind: change** (L501 q3, L413-L415): one agent, no red
run; the lead reviews the diff and the test output. Your summary declares `kind: change` on a
line of its own. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-fix-bucket`, branch `fix-bucket`, base master
  (the dispatch names the sha: 24.6 merged). Lane group B, at most 2 runs at a time, never slot 7.
- **Read:** `src/refmatrix/use_observations.py` `bucket` (near `:844`) and `_MCP_READ_TOOLS`
  (near `:55`); 24.8's spec `#rev-2026-12-06` row 16 and `#rev-answers` (L501 q3); the mod's
  tool names (`mcp__rmx__<verb>` with the verb's `rmx_` prefix dropped, L364).
- **Change:** `bucket` counts `mcp__rmx__<v>` as `search` exactly when `rmx_<v>` is in
  `_MCP_READ_TOOLS`, beside the `mcp__refmatrix__` rule it keeps (other MCP clients). One rule,
  both prefixes; nothing else.
- **Test (the lead names it):** in `tests/test_use_observations.py`, extend the existing bucket
  test, or add one parametrized over both prefixes, read and write verbs, through the entry
  point (`rmx verb run rmx_focus_observe` writing the ring, then the reader that buckets it):
  `mcp__rmx__context` is `search`, `mcp__rmx__memory_add` is `other`, the `mcp__refmatrix__`
  twins the same. Run it once at your committed sha on the local lane.
- **Artifact:** branch commits; `workflow/implementation_summaries/fix-bucket.md` (what
  changed, the test and its tally, the self-audit answers). Report as text.
- **Hard rules:** read-only against every live store; no filesystem search from `/`; never
  export `REFMATRIX_ROOT`; caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on use observations and the D2b buckets; a context lookup
  on `bucket`; name what you found.
- **Time box:** 45 active minutes; report when done or blocked.

limits: tool_calls=120 commits=6 lane_runs=3 active_min=45

## Amendments {#amendments}
