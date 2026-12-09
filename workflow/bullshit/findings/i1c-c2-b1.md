---
gmd: "0.2"
id: bullshit/findings/i1c-c2-b1
title: "ch-bsd finding i1c-c2-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-c2-B1 {#i1c-c2-b1}

order: 1190
report: [[bsd-i1c-c2-9a5de452]]
severity: BULLSHIT
question: SA-3, SA-6
prior: none
reach: n/a
class: novel
finding: since fold 3, a one-line shell function body is not parsed as calls: `f() { find / -name x; }; f`, `g() { git add -A; }; g`, `RX() { .venv-eval/bin/rmx sync; }; RX` not denied (lane `6ea5a5d1`); fired at `4760aeca`
outcome: upheld
evidence: fixed `72aeda24` (fold 4 `a3dc8eca`, I1.c merge of `ae7be68e`): 5 function forms denied (lane 824815d6); M4a killed by fire[29] ([[bsd-i1c-r4-a3dc8eca#closing]])
closed: 2026-11-27
