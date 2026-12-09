---
gmd: "0.2"
id: bullshit/findings/i1g-early-g1
title: "ch-bsd finding i1g-early-G1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1g-early-G1 {#i1g-early-g1}

order: 130
report: [[bsd-i1g-early-d1d33de8]]
severity: GATE
question: -
prior: task-agent-start-context#d7
reach: brief
class: check-gap
finding: AC-10 cannot see a recall-step failure that drops the call's own gate or deny (`_counted` exits 0 either way)
consequence: Agent gates fail open
owner: 36.5's GREEN (L617): AC-10 asserts the decision ([[task-agent-start-context#ac-10]]); closes `fixed <36.5 GREEN merge sha>`
opened: 2026-11-30
