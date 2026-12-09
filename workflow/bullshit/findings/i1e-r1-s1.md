---
gmd: "0.2"
id: bullshit/findings/i1e-r1-s1
title: "ch-bsd finding i1e-r1-S1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-S1 {#i1e-r1-s1}

order: 1380
report: [[bsd-i1e-r1-a7e2bca5]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: the clone leg judges intra-clone merges as trunk merges: pop-in-commit fails all 6 RED→GREEN merges of this range
outcome: upheld
evidence: fixed `b1e19ed2` (L323 (1)); the task-branch merge judged as `commit` at L327 (`aa2a7531`), merge of `e8e50569`; [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
