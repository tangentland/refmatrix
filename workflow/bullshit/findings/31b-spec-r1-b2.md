---
gmd: "0.2"
id: bullshit/findings/31b-spec-r1-b2
title: "ch-bsd finding 31b-spec-r1-B2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# 31b-spec-r1-B2 {#31b-spec-r1-b2}

order: 230
report: [[bsd-spec-31b-r1-a4d245a]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: 31.2 "nothing prunes them here" is a deferral with no anchor
outcome: upheld
evidence: fixed `7ceedb4` (merged `662abfa8`): one manifest per batch, bug-263 the retention anchor; confirmed [[bsd-spec-31b-r2-7ceedb4]]; L139
closed: 2026-11-15
