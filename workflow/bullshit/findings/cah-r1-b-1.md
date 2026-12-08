---
gmd: "0.2"
id: bullshit/findings/cah-r1-b-1
title: "ch-bsd finding cah-r1-b-1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# cah-r1-b-1 {#cah-r1-b-1}

order: 350
report: [[bsd-cah-r1-cbbe9e3f]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: read gate keyed by `session_id` only: teammates denied, a teammate lifts the lead's gate (bug-307)
outcome: upheld
evidence: fixed `8daaa0aa` (fold to `4784cdd5`, merged `641401c4`); confirmed [[bsd-cah-confirm-4784cdd5]]; L202
closed: 2026-11-24
