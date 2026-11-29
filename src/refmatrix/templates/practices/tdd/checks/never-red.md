---
gmd: "0.1"
id: never-red
title: "No test stays red: an xfail is strict and names its bug"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.0.0
unit:
  kind: check
  on: merge
  run: 'rmx rules builtin never-red'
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
  census: [R058]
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

# No test stays red: an xfail is strict and names its bug {#root}

Every `xfail` the merged branch adds carries `strict=True` and a `reason` naming a `bug-NNN` that has a row in `workflow/bug_registry.md`. A failing test is fixed or marked so; nothing stays red across releases.

Fix: `@pytest.mark.xfail(strict=True, reason="bug-NNN: ...")` with the registry row.
