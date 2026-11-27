---
gmd: "0.1"
id: pop-in-commit
title: "The plan-of-plans changes with every state change"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.0.0
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin pop-in-commit'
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
  census: [R113]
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

# The plan-of-plans changes with every state change {#root}

A merge, a release, or a commit that changes the version line or a plan's `metadata.status` carries `workflow/plan-of-plans.md` in the same commit (for a merge: the merged branch changes it). The plan-of-plans is the source of truth; a state change it does not record is lost.

Fix: update the plan-of-plans row, stage it, and amend (`git add workflow/plan-of-plans.md && git commit --amend --no-edit`).
