---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 4.0.0
  practice: tdd
---

Practice: test-driven. A feature's first build and a pattern's class fix have RED and GREEN in separate hands: RED writes the tests with the spec, seen failing for their reason; GREEN makes them pass, never changes them, runs them before it reports. A major ch-bsd finding is one agent: a test from the probe, seen failing, then the fix. A later bug fix or small change is one agent with no red run: the brief names any test, run once, the lead reviews. Tests use the entry point, real states, only process boundaries faked. Never red, never skipped: a known failure is a strict xfail naming its bug.
