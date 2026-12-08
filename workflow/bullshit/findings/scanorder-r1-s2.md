---
gmd: "0.2"
id: bullshit/findings/scanorder-r1-s2
title: "ch-bsd finding scanorder-r1-S2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# scanorder-r1-S2 {#scanorder-r1-s2}

order: 390
report: [[bsd-scanorder-r1-ca22b79]]
severity: SKETCHY → BULLSHIT (F8)
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: named identifiers cut by PPR + `max_concepts` before the reorder; tier 1 empty on the real hook
outcome: upheld
evidence: fixed `5b38d71c` (merged `62cafc95`); real-hook re-probe and killed mutant A5-S2 in [[bsd-reprobe-c7550ad5]]; L120 (`workflow/archive/plan-review-2026-11-13.md`)
closed: 2026-11-24
