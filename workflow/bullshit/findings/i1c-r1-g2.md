---
gmd: "0.2"
id: bullshit/findings/i1c-r1-g2
title: "ch-bsd finding i1c-r1-G2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r1-G2 {#i1c-r1-g2}

order: 1140
report: [[bsd-i1c-r1-6a2f837b]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X11: relative file_path with no cwd judged at the process cwd, verify set passed
outcome: upheld
evidence: fixed `4760aeca` (I1.c merge of `ae7be68e`): X11 killed by `test_file_target_edges[relative-no-cwd]` (8418e94d)
closed: 2026-11-27
