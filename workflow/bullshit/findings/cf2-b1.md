---
gmd: "0.2"
id: bullshit/findings/cf2-b1
title: "ch-bsd finding cf2-B1"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# cf2-B1 {#cf2-b1}

order: 10
report: [[bsd-cf2-e93951db]]
severity: BULLSHIT
question: SA-3, SA-6
prior: 2026-12-07-pattern-generated-config-ahead-of-runtime#class-fix
reach: brief
class: check-gap
finding: the generated PostToolUse `sync --enqueue-only -f` runs `rmx` inside `python3 -c`, so CF2's judge never sees it, and R8's hand-listed floor cannot fail for it (mutant mc: 16 passed)
consequence: a skew in that call reaches the deploy window unnamed at `--check`, `--apply` and SessionStart's static leg (none today; raised by the recurrence of imp-class-fix-per-function-is-a-hand-list)
owner: green-cf2, before the merge: a call form `rmx_calls` reads (or it reads the list form); R8 enumerates every rmx-managed entry with a planted python-wrapped one; one confirm by probe
opened: 2026-12-08
outcome: upheld
evidence: fixed `81efefb7` (the guard `17f4f2c8`, merged `69b348ef`): the enqueue's rmx call is a shell word the judge reads; every rmx-managed entry names a call or a reason (bsd-cf2 `#confirm-b1`)
closed: 2026-12-08
