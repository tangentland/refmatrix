---
gmd: "0.1"
id: impressions-cap
title: "IMPRESSIONS.md stays within 50 lines"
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
      match: {command: 'git +commit'}
      prefilter: git commit
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +merge'}
      prefilter: git merge
  priority: 20
  census: [L234, F7]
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

# IMPRESSIONS.md stays within 50 lines {#root}

A commit that carries `workflow/bullshit/IMPRESSIONS.md` keeps it at 50 lines or fewer: it is injected, and every line over the cap is paid on every load.

Fix: fold or retire impressions until the file is at most 50 lines, and amend.
