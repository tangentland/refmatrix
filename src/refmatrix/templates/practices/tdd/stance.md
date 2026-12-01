---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 3.0.0
  practice: tdd
---

Practice: test-driven. A feature's first build, a major ch-bsd finding and a pattern's class fix have RED and GREEN in separate hands: RED writes the tests with the spec, seen failing for the reason they name; GREEN makes them pass, never changes them, and runs them before it reports. A later bug fix or small change is one agent with no red run: the brief names any test, the agent runs it once, the lead reviews. Tests go through the entry point users call, with real states and only process boundaries faked. No test stays red or is skipped away: a known failure is a strict xfail naming its bug.
