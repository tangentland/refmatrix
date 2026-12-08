---
gmd: "0.2"
id: bullshit/findings/t05-cl-b-1-r2
title: "ch-bsd finding t05-cl-b-1-r2"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# t05-cl-b-1-r2 {#t05-cl-b-1-r2}

order: 290
report: [[bsd-t05-confirm-3f9ce2a3]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: after `--save` the next compiling brief counts its saved brief rows as unembedded (18 vs 3)
outcome: upheld
evidence: fixed `521f32b6` (merged `a22cdaa2`); confirmed [[bsd-t05-confirm2-521f32b6]]; L189
closed: 2026-11-19
