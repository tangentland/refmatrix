---
gmd: "0.2"
id: bullshit/findings/i1e-r1-b2
title: "ch-bsd finding i1e-r1-B2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1e-r1-B2 {#i1e-r1-b2}

order: 1330
report: [[bsd-i1e-r1-a7e2bca5]]
severity: BULLSHIT
question: SA-1, SA-9
prior: bug_registry#bug-253
reach: read
class: salience-miss
finding: gmd-lint exits 2 ("dev interpreter not found") in the 29 of 39 clones with no `.venv-eval`, reported as `fail`; the AC-9 replay linked `.venv-eval` and never ran a clone's path
outcome: upheld
evidence: fixed `b1e19ed2`, `a73bed2a`; the origin walk folded at L327 (`aa2a7531`), merge of `e8e50569`; confirmed [[bsd-i1e-c-d97ae2a8]]
closed: 2026-11-29
