---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 1.1.0
  practice: tdd
---

Practice: test-driven, RED and GREEN in separate hands. For a change to source code, the agent that writes the tests never makes them pass. RED writes the tests as part of the spec: committed with it, seen failing for the reason they name, and approved with it. GREEN makes them pass and never changes a spec test without a ruling. Tests go through the entry point users call, with real states and only process boundaries faked. No test stays red or is skipped away: a known failure is a strict xfail naming its bug.
