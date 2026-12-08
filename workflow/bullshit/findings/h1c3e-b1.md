---
gmd: "0.2"
id: bullshit/findings/h1c3e-b1
title: "ch-bsd finding h1c3e-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1c3e-B1 {#h1c3e-b1}

order: 1730
report: [[bsd-h1c3-early-da17caa4]]
severity: BULLSHIT
question: SA-8
prior: bsd-pattern-handoff-without-sibling-ac#rule
reach: unknown-transcript
class: check-gap
finding: bug-400, bug-407 and bug-408 handed to H1.c3 by the lead's registry rows; its spec had no AC for any (PATTERN 6th)
outcome: upheld
evidence: fixed in H1.c3 (AC-23..27 hold at `850cbd81`, bsd-h1c3's partial read), merged with this commit; its class check (bug-410's handoff-ac) is retired by process v2
closed: 2026-11-30
