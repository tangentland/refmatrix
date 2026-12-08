---
gmd: "0.2"
id: bullshit/findings/h1b-r1-s3
title: "ch-bsd finding h1b-r1-S3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1b-r1-S3 {#h1b-r1-s3}

order: 30
report: [[bsd-h1b-r1-ab7c0b1a]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: ch-bsd's assertion-gate sections, memory layers 3-4 and rules 4/11 move to a consumer's overlay or the node cell, recorded only in the H1.b summary
consequence: a consumer running assertion gates loses the procedure at H1.f if the summary is not read
owner: H1.f (clause entered on its POP row 2026-11-26)
opened: 2026-11-26
