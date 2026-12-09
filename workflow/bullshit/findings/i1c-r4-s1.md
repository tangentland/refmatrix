---
gmd: "0.2"
id: bullshit/findings/i1c-r4-s1
title: "ch-bsd finding i1c-r4-S1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r4-S1 {#i1c-r4-s1}

order: 1420
report: [[bsd-i1c-r4-a3dc8eca]]
severity: SKETCHY (handed off)
question: -
prior: -
reach: -
class: -
finding: c2-M2's fail-closed catches `$PWD`: `cd <clone> && REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync` denied (lane `824815d6`); 3 newly live in the ring
outcome: upheld
evidence: fixed `4b45b47c` (bug-351, L324 (2)), merge `92386eaf`; verify `fix351-verify-merged` 1,085 passed + bug-297 only; M1-M4 killed
closed: 2026-11-29
