---
gmd: "0.2"
id: bullshit/findings/h1b-r1-g2
title: "ch-bsd finding h1b-r1-G2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1b-r1-G2 {#h1b-r1-g2}

order: 850
report: [[bsd-h1b-r1-ab7c0b1a]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X3: `load_layers` `packaged_at` built from the unfiltered package, 220 passed
outcome: upheld
evidence: fixed `0daeb515` (merged `de9a610a`): `[pack-not-selected]` local pack-path unit compiled and listed `local`; X3 killed (confirm-lite [[bsd-h1b-c1-8c6e77da#g]])
closed: 2026-11-26
