---
gmd: "0.1"
id: no-skipped-groups
title: "practice/tdd, slot test-run: no test group is skipped or filtered away (R048)"
tags: [instruction-unit, deny, practice-tdd, test-run]
metadata:
  node_type: unit
  version: 2.0.0
  practice: tdd
  slot: test-run
unit:
  # L591 (the user, 2026-12-07, on window 1's review): promoted from window 1's `ask` (L351)
  # to `deny`; its window-1 fires were all right fires (window1-review-2026-12-07#asks)
  kind: deny
  bind:
    # A test run in command position (the same head as `test-output-to-file`), then, in the
    # same simple command, `--ignore` / `--ignore-glob` / `--deselect`, or a `-k` expression
    # holding the WORD `not` (`-k test_notify_on_save` selects one test and passes), or a
    # `-m` marker expression holding it (L290 (5), M3: `-m 'not slow'` deselects too).
    # Help reads no group: `--help` / `--version` anywhere in the run's own words, `-h` /
    # `-V` as its last own word, pass (bug-380 P8, test-output-to-file's head).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate|lockf)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?(pytest|python[0-9.]*(\s+-\S+)*?\s+-m\s+pytest)(?!(\s+[^\s;&|]+)*?\s+(--help|--version)(?=\s|$)|(\s+[^\s;&|]+)*?\s+(-h|-V)(?=(\s+[0-9]*(&>>?|>>?|<)(&[0-9]+|&-|\s*[^\s;&|<>]+))*(\s*$|\s+\|)))(?=\s|$)([^;&|\n]*?)\s(--ignore(-glob)?(=|\s)|--deselect(=|\s)|-[km]\s*("[^"]*|''[^'']*|\S*)\bnot\b)'
      prefilter: 'pytest'
  priority: 50
  census: [R048, "C#system-dependent-tests", "C#test-discipline", "a:ch-builder"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -q --ignore=tests/test_b.py 2>&1 | tee logs/x.log"
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "python -m pytest --deselect tests/test_a.py::test_a 2>&1 | tee logs/x.log"
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -k 'slow and not flaky' 2>&1 | tee logs/x.log"
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest --help --ignore=tests/test_b.py"
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest -k test_notify_on_save 2>&1 | tee logs/x.log"
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "pytest tests/test_a.py 2>&1 | tee logs/x.log"
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: "ls --ignore=x /private/tmp/pytest-of-u/pytest-3/"
---

# No test group is skipped away {#root}

Every test runs: a failing group is never left out with `--ignore`, `--deselect` or a `-k`
expression that holds `not`. A broken environment is fixed, not filtered.

Instead: run the whole set, and fix what fails, or mark it `xfail(strict=True)` with its bug
id and say so.
