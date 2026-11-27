---
gmd: "0.1"
id: seen-failing
title: "Every new test was seen failing"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.0.0
unit:
  kind: check
  on: merge
  run: 'rmx rules builtin seen-failing'
  bind:
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +commit'}
      prefilter: git commit
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +merge'}
      prefilter: git merge
  priority: 20
  census: [R057, L229, L230]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git commit -m 'wip'"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --no-ff topic -m 'merge topic'"}
    pass:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git status"}
---

# Every new test was seen failing {#root}

Each test the merged branch adds is named, with its E line, in the merge message or a summary the branch adds: `<file>::<test> E <error>` on one line (a renamed or strict-xfail test: with its reason). A test never seen failing may not be able to fail.

Fix: run the new test at the base, copy its E line into the summary, and merge again.
