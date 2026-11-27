---
gmd: "0.1"
id: no-local-mcp
title: "The workstation's MCP pointer stays uncommitted"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: './scripts/checks/no-local-mcp.sh'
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
  census: [R033]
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

# The workstation's MCP pointer stays uncommitted {#root}

A commit that carries `.mcp.json` does not point the refmatrix server at `.venv-eval`: that file is this workstation's dev wiring and stays uncommitted.

Fix: `git restore --staged .mcp.json` and amend.
