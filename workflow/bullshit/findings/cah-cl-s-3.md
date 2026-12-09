---
gmd: "0.2"
id: bullshit/findings/cah-cl-s-3
title: "ch-bsd finding cah-cl-s-3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# cah-cl-s-3 {#cah-cl-s-3}

order: 500
report: [[bsd-cah-confirm-4784cdd5]]
severity: SKETCHY → BULLSHIT (F8)
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: MCP `rmx_memory_recall(recent, pack)` raised `VerbArgsError` (map sends `recent` to retired `precompact`)
outcome: upheld
evidence: fixed `a1e4a6a0` (merged `641401c4`); real `rmx mcp` stdio call and killed mutant in [[bsd-reprobe-c7550ad5]]; L208
closed: 2026-11-24
