---
gmd: "0.2"
id: bullshit/findings/i1e-r1-g2
title: "ch-bsd finding i1e-r1-G2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-G2 {#i1e-r1-g2}

order: 1360
report: [[bsd-i1e-r1-a7e2bca5]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: the leg's `deadline=` dropped: dispatch + checks 116 passed (5aa8b3f9)
outcome: upheld
evidence: killing test `test_post_leg_budget_reports_what_did_not_run` fails on the mutant (TimeoutExpired at the 30 s guard), merge of `e8e50569`; [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
