---
gmd: "0.2"
id: bullshit/findings/h1b-r1-g1
title: "ch-bsd finding h1b-r1-G1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1b-r1-G1 {#h1b-r1-g1}

order: 840
report: [[bsd-h1b-r1-ab7c0b1a]]
severity: GATE
question: -
prior: none
reach: n/a
class: novel
finding: X1: --check's `not selected N pack file(s)` line removed (`hooks.check_artifacts`), 220 passed
outcome: upheld
evidence: fixed `0daeb515` (merged `de9a610a`): `[pack-not-selected]`/`[init-then-check]` assert the line; X1 killed (confirm-lite [[bsd-h1b-c1-8c6e77da#g]])
closed: 2026-11-26
