---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 2.0.0
  practice: tdd
---

Practice: test-driven. A feature or a bug-fix group has RED and GREEN in separate hands: RED writes the tests with the spec, seen failing for the reason they name; GREEN makes them pass, never changes them, and runs them before it reports. A change or a single bug fix is one agent: a test it needs is seen failing before the fix. Tests go through the entry point users call, with real states and only process boundaries faked. No test stays red or is skipped away: a known failure is a strict xfail naming its bug.
