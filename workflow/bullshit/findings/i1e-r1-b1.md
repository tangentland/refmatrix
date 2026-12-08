---
gmd: "0.2"
id: bullshit/findings/i1e-r1-b1
title: "ch-bsd finding i1e-r1-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-B1 {#i1e-r1-b1}

order: 1320
report: [[bsd-i1e-r1-a7e2bca5]]
severity: BULLSHIT
question: SA-1, SA-3
prior: none
reach: n/a
class: novel
finding: 7 commit/release units' Fix says "amend"; after a hook stop the commit was not made, so the printed fix folds the stopped change into the previous commit (probe: `feature b` rewritten, release never committed)
outcome: upheld
evidence: fixed `b1e19ed2`, `2504345a` (test fold `e84b7ccf`), merge of `e8e50569`; confirmed [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
