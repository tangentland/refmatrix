---
gmd: "0.1"
id: impressions-cap
title: "IMPRESSIONS.md stays within 80 lines between releases"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: './scripts/checks/impressions-cap.sh'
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
  census: [L234, F7, L610]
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

# IMPRESSIONS.md stays within 80 lines between releases {#root}

A commit that carries `workflow/bullshit/IMPRESSIONS.md` keeps it at 80 lines or fewer: it is injected, and every line over the cap is paid on every load. The window is folded once per release, in the release commit (L610).

Fix: fold the oldest impressions (the ch-bsd overlay's fold procedure) until the file is at most 80 lines, and stage it.
