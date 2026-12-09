---
gmd: "0.2"
id: bullshit/findings/i1c-r1-b1
title: "ch-bsd finding i1c-r1-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r1-B1 {#i1c-r1-b1}

order: 1120
report: [[bsd-i1c-r1-6a2f837b]]
severity: BULLSHIT
question: SA-1, SA-3
prior: task-I1.c-first-denies#risks
reach: brief
class: check-gap
finding: deploy-from-master denies the sanctioned pull as typed (`-q`, `2>&1 | tail -3`): 20 of 20 real deploy pulls in 13 transcripts
outcome: upheld
evidence: fixed `4760aeca` (I1.c merge of `ae7be68e`): 13 deploy lines pass, 5 wrong-ref/suffix forms fire; mutant B1 killed by fire[17] (961bedc6); replay 0 live ([[bsd-i1c-c-22c1a652]])
closed: 2026-11-27
