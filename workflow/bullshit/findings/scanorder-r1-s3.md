---
gmd: "0.2"
id: bullshit/findings/scanorder-r1-s3
title: "ch-bsd finding scanorder-r1-S3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# scanorder-r1-S3 {#scanorder-r1-s3}

order: 400
report: [[bsd-scanorder-r1-ca22b79]]
severity: SKETCHY → BULLSHIT (F8)
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: composite marked sent when `fit_blocks` dropped it, then suppressed as unchanged
outcome: upheld
evidence: fixed `5b38d71c` (merged `62cafc95`); re-probed in [[bsd-reprobe-c7550ad5]]; L120
closed: 2026-11-24
