---
gmd: "0.2"
id: bullshit/findings/i1c-c2-s1
title: "ch-bsd finding i1c-c2-S1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-c2-S1 {#i1c-c2-s1}

order: 1200
report: [[bsd-i1c-c2-9a5de452]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: dev-rmx-live-store passes `-h` anywhere, but `rmx grep -h` is grep's no-filename flag: `.venv-eval/bin/rmx grep -h store_lock src/` not denied (lane `75109b97`)
outcome: upheld
evidence: fixed `72aeda24` (fold 4 `a3dc8eca`, I1.c merge of `ae7be68e`): `grep -h` denied, last-word help passes; M4b killed by fire[30] ([[bsd-i1c-r4-a3dc8eca#closing]])
closed: 2026-11-27
