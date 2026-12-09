---
gmd: "0.2"
id: bullshit/findings/i1c-c-b1
title: "ch-bsd finding i1c-c-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-c-B1 {#i1c-c-b1}

order: 1170
report: [[bsd-i1c-c-22c1a652]]
severity: BULLSHIT
question: SA-3, SA-1
prior: none
reach: n/a
class: novel
finding: test-output-to-file's per-call `unless` misses an enclosing group, subshell or loop redirect: `( pytest ) 2>&1 | tee log`, `{ …; pytest; } > log`, `for … done | tee log` denied (lane `1ea412df`); about 20 in the 30-day ring
outcome: upheld
evidence: fixed `67bd8bc0` (I1.c merge of `ae7be68e`): the four group forms pass; G1-G6 killed; ~22 group forms no longer live ([[bsd-i1c-c2-9a5de452#open-rows]])
closed: 2026-11-27
