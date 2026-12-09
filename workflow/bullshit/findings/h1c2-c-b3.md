---
gmd: "0.2"
id: bullshit/findings/h1c2-c-b3
title: "ch-bsd finding h1c2-c-B3"
tags: [bsd-finding]
metadata:
  node_type: bsd-finding
---

# h1c2-c-B3 {#h1c2-c-b3}

order: 1540
report: [[bsd-h1c2-r1-cf013d9a]]
severity: BULLSHIT
question: SA-3
prior: bsd-h1c2-r1-cf013d9a#b3
reach: brief
class: salience-miss
finding: confirm on 5a68dac9 (`#confirm-2`): stale/local-edit hints fixed per kind; the user-level OUT_OF_SYNC hint still names install-hooks --apply, a no-op in an uncomposed project; the class test lists 2 of 4 classes by hand (3rd sighting, PATTERN hint-route-not-followed)
outcome: upheld
evidence: fixed `123b9f66` + `9c13fa66` (one `_user_route` for every user-level hint; the hint-following test over `USER_LEVEL_CLASSES`, 12 cases, seen failing at `e532a965`); the lead's re-run of bsd-h1c2's probes on `b94b7250`: 12/12 current; no further round (bsd-pass); merged with H1.c2
closed: 2026-11-30
