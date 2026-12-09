---
gmd: "0.2"
id: bullshit/findings/i1b3-c-g2
title: "ch-bsd finding i1b3-c-G2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1b3-c-G2 {#i1b3-c-g2}

order: 990
report: [[bsd-i1b3-c-5e70b201]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: Y15: a subagent's unreadable marker stat'ed at the main session's path, 607 passed
outcome: upheld
evidence: fixed `5bdb936d` (fold 2, merged `58649a55`): Y15 killed by `test_gate_once[subagent-unreadable-marker]` (red-i1b3 logs `cb50062c`)
closed: 2026-11-26
