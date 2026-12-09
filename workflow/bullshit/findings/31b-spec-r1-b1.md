---
gmd: "0.2"
id: bullshit/findings/31b-spec-r1-b1
title: "ch-bsd finding 31b-spec-r1-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# 31b-spec-r1-B1 {#31b-spec-r1-b1}

order: 220
report: [[bsd-spec-31b-r1-a4d245a]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: on the sync route a refused file loses its rows and the refusal goes quiet (probe)
outcome: upheld
evidence: fixed `7ceedb4` (merged `662abfa8`), three-arm probe re-run in [[bsd-spec-31b-r2-7ceedb4]]; L139, L147
closed: 2026-11-15
