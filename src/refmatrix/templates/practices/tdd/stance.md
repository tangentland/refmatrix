---
id: practice-tdd-stance
title: "practice/tdd: the stance rendered into every rostered agent and CLAUDE.md"
metadata:
  version: 1.0.0
  practice: tdd
---

Practice: test-driven. A new test is seen failing first, for the reason it names, before the change that passes it exists. Tests go through the entry point users call, with real states and only process boundaries faked. No test stays red or is skipped away: a known failure is a strict xfail naming its bug.
