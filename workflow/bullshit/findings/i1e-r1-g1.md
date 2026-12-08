---
gmd: "0.2"
id: bullshit/findings/i1e-r1-g1
title: "ch-bsd finding i1e-r1-G1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-G1 {#i1e-r1-g1}

order: 1350
report: [[bsd-i1e-r1-a7e2bca5]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: fixed-is-reachable's not-on-master clause dropped: test_builtin 2 passed (5dd2e4f7)
outcome: upheld
evidence: killing tests `test_builtin[fixed-is-reachable/sha-ancestor-on-task-branch]`, `test_post_leg_fixed_on_task_branch` fail on the mutant, merge of `e8e50569`; [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
