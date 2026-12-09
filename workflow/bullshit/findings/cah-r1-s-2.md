---
gmd: "0.2"
id: bullshit/findings/cah-r1-s-2
title: "ch-bsd finding cah-r1-s-2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# cah-r1-s-2 {#cah-r1-s-2}

order: 490
report: [[bsd-cah-r1-cbbe9e3f]]
severity: SKETCHY → BULLSHIT (F8)
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: PreCompact save-state unbounded; the bound test asserted over an empty list
outcome: upheld
evidence: fixed `4784cdd5` (merged `641401c4`): 10 s bound; confirmed [[bsd-cah-confirm-4784cdd5]]; L202, L204
closed: 2026-11-24
