---
gmd: "0.1"
id: seen-failing
title: "Every new test was seen failing"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.4.1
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

Each test the merged branch adds is named, with its E line, in the merge message or a summary the branch adds: `<file>::<test> E <error>` on one line (a renamed or strict-xfail test: its reason).

A bug fix or a change has no red run: the merge message, a summary the branch adds or a line it adds to one, declaring `kind: bug fix` or `kind: change` on its own line needs no E line; a feature, a group or no declaration does.

A recorded surviving mutant holds the merge: a mutation-table row, or a line naming a mutant's id (`M7`, `mutant <sha>`) beside `survived`/`survivor`, in the message, a file the branch adds or a line it adds to a summary, fails unless it says `killed by <file>::<test> E <error>`. No kind exempts it.

Fix: run the new test at the base and copy its E line into the summary: one line, or a table row (the node id, or the short name where the row or section names the file) with the E line under an E column or after the name. An AC id, a description or `pass` is no error.
