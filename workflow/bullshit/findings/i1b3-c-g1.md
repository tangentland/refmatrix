---
gmd: "0.2"
id: bullshit/findings/i1b3-c-g1
title: "ch-bsd finding i1b3-c-G1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1b3-c-G1 {#i1b3-c-g1}

order: 980
report: [[bsd-i1b3-c-5e70b201]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: Y7 (`hit or calls` → `hit`) and Y8 (assignment text dropped) on S1's hit text, 607 passed
outcome: upheld
evidence: fixed `5bdb936d` (fold 2, merged `58649a55`): Y7 killed by `test_where_follows_the_matched_command[span-operator-into-store]`, Y8 by `[assignment-hits-its-command]` (red-i1b3 logs `cb50062c`)
closed: 2026-11-26
