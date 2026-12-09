---
gmd: "0.2"
id: bullshit/findings/i1g-early-b1
title: "ch-bsd finding i1g-early-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1g-early-B1 {#i1g-early-b1}

order: 120
report: [[bsd-i1g-early-d1d33de8]]
severity: BULLSHIT
question: SA-3, SA-1
prior: task-agent-start-context#risks
reach: brief
class: check-gap
finding: the RED fires a gated (denied) Agent call and requires its pack be delivered; D4 oldest-first contradicted risk 3 "retry replaces"
consequence: an off-by-one recall to the next same-type spawn in every context
owner: the I1.g GREEN builder: AC-6b, AC-6c, the RED edit (spec settled `#d4`, ACs in `#early-look`); row 3 is re-evaluated in row 6b's triage (L507)
opened: 2026-11-30
