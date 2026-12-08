---
gmd: "0.2"
id: bullshit/findings/31a-spec-r1-b2
title: "ch-bsd finding 31a-spec-r1-B2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# 31a-spec-r1-B2 {#31a-spec-r1-b2}

order: 200
report: [[bsd-spec-31a-r1-c0de7dd]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: shared gate-tree helper deferred to 29.3, which has no slice for it
outcome: upheld
evidence: fixed `3225a16` (merged `606c0c83`): 31.3 builds the helper; confirmed [[bsd-spec-31a-r2-3225a16]]; L133
closed: 2026-11-15
