---
gmd: "0.2"
id: bullshit/findings/i1c-r1-g3
title: "ch-bsd finding i1c-r1-G3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r1-G3 {#i1c-r1-g3}

order: 1150
report: [[bsd-i1c-r1-6a2f837b]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X2: `unless` reads every key value, not the matched ones, verify set passed
outcome: upheld
evidence: fixed `4760aeca` (I1.c merge of `ae7be68e`): X2 killed by `test_packaged_unit_fixtures[dispatch-deny-multiedit-unless/fire[0]]` (4b3f7d02)
closed: 2026-11-27
