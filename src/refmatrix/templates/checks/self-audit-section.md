---
gmd: "0.1"
id: self-audit-section
title: "A merge carries the self-audit"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.0.0
unit:
  kind: check
  on: merge
  run: 'rmx rules builtin self-audit-section'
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
  census: [R144]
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

# A merge carries the self-audit {#root}

A merge's message, or a summary file the merged branch adds, holds the self-audit lines of `workflow/SELF_AUDIT.md` #form: `1 real:` through `10 power:`, each answered with evidence. An unanswered question blocks the merge.

Fix: answer the ten questions in the branch's summary (or the merge message) and merge again.
