---
gmd: "0.2"
id: bullshit/findings/i1e-r1-s2
title: "ch-bsd finding i1e-r1-S2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-S2 {#i1e-r1-s2}

order: 1390
report: [[bsd-i1e-r1-a7e2bca5]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: the bind matches `git merge-base` (17% of matching calls), failed commits and `git log --grep`; each repeats an unchanged HEAD's report
outcome: upheld
evidence: fixed `b1e19ed2`, `2504345a` (L323 (1)), merge of `e8e50569`; [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
