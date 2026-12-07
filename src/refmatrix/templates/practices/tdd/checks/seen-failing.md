---
gmd: "0.1"
id: seen-failing
title: "Every new test was seen failing"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.4.0
unit:
  kind: check
  on: merge
  run: 'rmx rules builtin seen-failing'
  bind:
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\S+ +)?commit( |$)'}
      prefilter: ' commit'
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\S+ +)?merge( |$)'}
      unless: 'git +(-C +\S+ +)?merge +--(abort|quit)'
      prefilter: ' merge'
  priority: 20
  census: [R057, L229, L230]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /w/clone commit -m 'wip'"}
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
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge-base HEAD master"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --abort"}
---

# Every new test was seen failing {#root}

Each test the merged branch adds is named, with its E line, in the merge message or a summary the branch adds: `<file>::<test> E <error>` on one line (a renamed or strict-xfail test: with its reason). A test never seen failing may not be able to fail.

A bug fix or a change has no red run (the registry symptom is its evidence): a summary or merge message that declares `kind: bug fix` or `kind: change` on a line of its own needs no E line; a feature (and a group, or no declaration) does.

A surviving mutant holds the merge (bug-574): a recorded survivor in the message or a summary or notes file the branch adds or changes fails unless its line says `killed by <file>::<test> E <error>`. Recorded means a mutation table's row (a table with a `mutant` or `mutation` column) or a line naming a mutant by its id (`M7`, `mutant b4d40212`), beside `survived`, `survives` or `survivor`; prose about mutants that names none records none (bug-637). No kind exempts it.

Fix: run the new test at the base and copy its E line into the summary (one line, or a table row with the node id or its short name where the row or section names the file).
