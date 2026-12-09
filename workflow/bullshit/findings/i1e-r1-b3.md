---
gmd: "0.2"
id: bullshit/findings/i1e-r1-b3
title: "ch-bsd finding i1e-r1-B3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-B3 {#i1e-r1-b3}

order: 1340
report: [[bsd-i1e-r1-a7e2bca5]]
severity: BULLSHIT
question: SA-3, SA-7
prior: claude#no-silent-failures
reach: read
class: salience-miss
finding: `save-state --commit` commits through `_ss_sh` (exit code ignored, stderr discarded, 20 s bound): a hook stop prints "committed (nothing to commit)", exit 0
outcome: upheld
evidence: fixed `b1e19ed2`, merge of `e8e50569`; confirmed [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
