---
gmd: "0.2"
id: bullshit/findings/u1-c-s1
title: "ch-bsd finding u1-c-S1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# u1-c-S1 {#u1-c-s1}

order: 1110
report: [[bsd-u1-c-de8f9798]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: named-cue `informed` needs a concept named like the item; ~36% of live memory names have none (440/692), so a prompt naming them is classed `caused`
outcome: upheld
evidence: fixed `b645f260` (bug-348 merge, `cb76ac4a`): `cue_named` at write time (L316, L317); 5/5 mutants killed
closed: 2026-11-27
