---
gmd: "0.2"
id: bullshit/findings/i1c-r4-b1
title: "ch-bsd finding i1c-r4-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1c-r4-B1 {#i1c-r4-b1}

order: 1410
report: [[bsd-i1c-r4-a3dc8eca]]
severity: BULLSHIT
question: SA-3
prior: none
reach: n/a
class: novel
finding: test-output-to-file's first-stage `unless` (`^[^|]*…`) stops at a `|` inside an unquoted `$( … )` in the run's arguments: `pytest -q $(ls tests/test_a*.py | grep -v b) 2>&1 | tee x.log` denied (lane `24b056bf`); 3 in 30 days
outcome: upheld
evidence: fixed `4b45b47c` (bug-351, L324 (2)), merge `92386eaf`; verify `fix351-verify-merged` 1,085 passed + bug-297 only; M1-M4 killed
closed: 2026-11-29
