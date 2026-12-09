---
gmd: "0.2"
id: bullshit/findings/i1c-c-b2
title: "ch-bsd finding i1c-c-B2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-c-B2 {#i1c-c-b2}

order: 1180
report: [[bsd-i1c-c-22c1a652]]
severity: BULLSHIT
question: SA-6, SA-10
prior: instruction-replay#pattern-bugs
reach: brief
class: check-gap
finding: P7 built only for top-level help: `rmx install-hooks --help` and `python -m refmatrix.cli install-hooks --help` denied; the first replay's 3 P7 hashes still fire
outcome: upheld
evidence: fixed `67bd8bc0` (I1.c merge of `ae7be68e`): subcommand help passes; H1, H2 killed; the 3 P7 hashes no longer live ([[bsd-i1c-c2-9a5de452#open-rows]])
closed: 2026-11-27
