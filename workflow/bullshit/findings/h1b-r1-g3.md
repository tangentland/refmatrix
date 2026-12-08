---
gmd: "0.2"
id: bullshit/findings/h1b-r1-g3
title: "ch-bsd finding h1b-r1-G3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1b-r1-G3 {#h1b-r1-g3}

order: 860
report: [[bsd-h1b-r1-ab7c0b1a]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X4: `COPY_FREE_KEYS` widened by `model`, 220 passed
outcome: upheld
evidence: fixed `0daeb515` (merged `de9a610a`): `[agents-key:<k>]` over every core key + `test_every_core_frontmatter_key_is_planted`; X4 killed (confirm-lite [[bsd-h1b-c1-8c6e77da#g]])
closed: 2026-11-26
