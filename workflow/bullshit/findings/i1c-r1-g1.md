---
gmd: "0.2"
id: bullshit/findings/i1c-r1-g1
title: "ch-bsd finding i1c-r1-G1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r1-G1 {#i1c-r1-g1}

order: 1130
report: [[bsd-i1c-r1-6a2f837b]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X6: `file_target` without `expanduser`, verify set passed (combined `3f57aa0e`)
outcome: upheld
evidence: fixed `4760aeca` (I1.c merge of `ae7be68e`): X6 killed by `test_file_target_edges[home-expanded]` (b6618103)
closed: 2026-11-27
