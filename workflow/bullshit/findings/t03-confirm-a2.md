---
gmd: "0.2"
id: bullshit/findings/t03-confirm-a2
title: "ch-bsd finding t03-confirm-A2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# t03-confirm-A2 {#t03-confirm-a2}

order: 610
report: 2026-11-16 bsd-t03 confirm-lite (`4a0f4498`)
severity: GATE (rated by the lead under P1, L218)
question: -
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: mutation A2 (`retire()` never sets `_retired`) survived the t03 verify set
outcome: upheld
evidence: L181 fold `5f418cdb` added the B1-node assertion; `ff6dd09a` logs the mutant failing in 1.16 s; both on master
closed: 2026-11-24
