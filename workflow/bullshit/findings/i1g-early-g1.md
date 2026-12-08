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
owner: the I1.g GREEN builder: AC-10 asserts the decision (`#early-look`); row 3 is re-evaluated in row 6b's triage (L507)
opened: 2026-11-30
