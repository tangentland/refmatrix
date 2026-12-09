---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 4.1.0
  practice: tdd
---

Practice: test-driven. A feature's first build and a class fix have RED and GREEN in separate hands: RED writes the tests with the spec (by its architect at 8 RED rows or fewer), seen failing for their reason; GREEN makes them pass, never changes them, runs them before it reports. A major ch-bsd finding is one agent: the probe's test seen failing, then the fix. A later bug fix or small change is one agent with no red run: the brief names any test; the lead reviews. Tests: the entry point, real states, faked process boundaries only. Never red: a known failure is a strict xfail naming its bug.
