---
gmd: "0.2"
id: bullshit/findings/i1d-r1-b1
title: "ch-bsd finding i1d-r1-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# i1d-r1-B1 {#i1d-r1-b1}

order: 1270
report: [[bsd-i1d-r1-cea912ae]]
severity: BULLSHIT
question: SA-1, SA-3
prior: instruction-replay#version-edit
reach: unknown-transcript
class: check-gap
finding: release-version-gate binds Edit only; every release bump is the lead's Bash `sed -i` (12 of 12, 0.80.2 to 0.86.0), which gets mutation-loop's checklist instead
outcome: upheld
evidence: fixed `09470b8b` (I1.d fold, merge of `0cfa86d3`): the transcript-form sed bump gets the release checklist, MultiEdit/Write too, a subagent's sed version-edit only ([[bsd-i1d-c-17d9d817#closed]]); F1, F2, F6, F7 killed
closed: 2026-11-29
