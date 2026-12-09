---
gmd: "0.2"
id: pop/queue/cc
title: "POP row cc: The commit-check bug group"
tags: [pop-row]
metadata:
  node_type: pop-row
---

# The commit-check bug group {#cc}

order: 150
item: **The commit-check bug group** (L560): bug-630, 631 (F2, F6), 636-641
state: **done** in its clone (fix-cc at `863fc73a`, master `bf8a5f75` merged in; kind: bug fix; fix-cc-r1 436 passed, 1 xfailed bug-399; gmd-lint 2.67 → 1.82 s, the checks 2.82 → 1.82 s, the pre-check wait under load 24-28 → 8.7 s); its `Verb.lane` field accepted, ADR 0008 `#lanes-five` names it before the merge; **merged** 2026-12-08 after fix-cc-m's re-merge of master (A1; 223 passed, 1 xfailed bug-399, lane fix-cc-m-9f4fa0e4); bug-630, 636-641 fixed `215cd81f`, bug-631 F2 and F6 (F1 with 35.0)
release: 0.94.0, first (L560)
refs: L555, L557, L560
