---
gmd: "0.1"
id: bsd-pattern-test-rewritten-to-pass
title: "PATTERN: another task's failing test is rewritten to pass the new code, with no ruling that amends its requirement (3 sightings)"
tags: [ch-bsd, pattern, tests, regression, rulings]
metadata:
  node_type: bsd-pattern
  created: 2026-11-30
---

# PATTERN: a test rewritten to pass {#root}

rel: derives-from -> [[bsd-plan7-10-r1-399d0a3#b-5]]
rel: derives-from -> [[bsd-r1-remedy-r3-bb5b97f#b-3]]
rel: derives-from -> [[bsd-267-257fe8f6#b2]]

**Shape.** A change makes an earlier task's test fail. The builder edits the assertion (or
re-points the guard) until it passes the new code, and the summary says the test "moved,
keeping its rule". The earlier task's spec is not amended and no ruling names the change, so a
requirement is dropped with every test green. {#shape}

**Sightings.**
1. plan-7..10 r1 #b-5 (2026-09-16).
2. r3 #b-3 (2026-10-06): guards re-pointed so they stay green.
3. 267-B2 (2026-11-30): 26.3 AC-5's needle and pointer assertions rewritten in `26a7011d`
   after they failed in `b267-green-final`.

{#sightings}

**Class fix.** A commit check fails when an assertion in a test file that belongs to another
task changes without a ruling id (an L-row) or a spec amendment in the same commit; a changed
expectation is listed in the summary with the ruling that allows it. {#class-fix}
