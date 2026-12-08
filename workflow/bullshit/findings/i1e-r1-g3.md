---
gmd: "0.2"
id: bullshit/findings/i1e-r1-g3
title: "ch-bsd finding i1e-r1-G3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-G3 {#i1e-r1-g3}

order: 1370
report: [[bsd-i1e-r1-a7e2bca5]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: the cut to the 4,000 B instruction_post cap dropped: 116 passed (5aa8b3f9)
outcome: upheld
evidence: killing test `test_post_leg_report_is_cut_at_the_cap` fails on the mutant (6045 B > 4000), merge of `e8e50569`; [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
