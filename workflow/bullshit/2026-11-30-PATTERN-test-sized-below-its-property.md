---
gmd: "0.1"
id: bsd-pattern-test-sized-below-its-property
title: "PATTERN: a guard's fixture or bound is coarser than the property it names, so the named mutant passes (3 sightings)"
tags: [ch-bsd, pattern, tests, mutation, guards]
metadata:
  node_type: bsd-pattern
  created: 2026-11-30
---

# PATTERN: a test sized below its property {#root}

rel: derives-from -> [[bsd-0900-r1-e01aaa82#b3]]
rel: derives-from -> [[bsd-267-early-82fb6fd8#b4]]
rel: derives-from -> [[bsd-267-257fe8f6#b4]]

**Shape.** The test names a property (a cap transition, a clock-free order, a deadline) but its
fixture or bound cannot reach the case that breaks it: a fixture that never crosses the old cap,
time-free scores, a 60 s hang guard around a 3 s deadline. The mutant the test is named for
passes it. {#shape}

**Sightings.**
1. 0900-r1-B3 (2026-11-30): bug-398's transition guard with a parser assuming 200.
2. 267e-B4 (2026-11-30): AC-5's fixture passed its clock mutant.
3. 267-B4 (2026-11-30): a 30 s deadline-ignoring mutant passes the B3 test under the 60 s guard.

{#sightings}

**Class fix.** The test discriminates by behaviour, not by size or clock: it plants the named
mutant and sees it fail before merge (its E line in the summary), and a bound is asserted
through an outcome that differs between respecting and ignoring it (release the hung peer after
the budget, then read which result was taken). {#class-fix}
