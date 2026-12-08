---
gmd: "0.2"
id: bullshit/findings/t05-c2-mb1d
title: "ch-bsd finding t05-c2-MB1d"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# t05-c2-MB1d {#t05-c2-mb1d}

order: 710
report: 2026-11-19-1320-t05-confirm-lite2-521f32b6
severity: GATE (rated by the lead under P1, L218)
question: -
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: mutation MB1d (`62da64a6`: the memory_brief op's `exclude_mtypes=brief_mod.EXCLUDE_MTYPES` dropped) survives the verify set (53 passed)
outcome: upheld
evidence: fixed `3cd300f1` (merged `a0f2c72c`): `out_of_corpus_dropped` counted on the brief; MB1d killed (bug295-mut2-a: 1 failed); bug-295
closed: 2026-11-26
