---
gmd: "0.2"
id: bullshit/findings/31a-spec-r1-b1
title: "ch-bsd finding 31a-spec-r1-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# 31a-spec-r1-B1 {#31a-spec-r1-b1}

order: 190
report: [[bsd-spec-31a-r1-c0de7dd]]
severity: BULLSHIT
question: unnamed
prior: pending (M7)
reach: pending (M7)
class: pending (M7)
finding: capture text would land in fleet repos' git status; D1 decided on a "sha256 only" POP row
outcome: upheld
evidence: fixed `3225a16` (merged `606c0c83`): capture dir writes its own `.gitignore`; confirmed [[bsd-spec-31a-r2-3225a16]]; L133, L140
closed: 2026-11-15
