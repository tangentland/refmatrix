---
gmd: "0.1"
id: fixed-is-reachable
title: "A fixed row names a sha reachable from master"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin fixed-is-reachable'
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
  census: [R162]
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

# A fixed row names a sha reachable from master {#root}

A `workflow/bug_registry.md` row that newly reads `fixed` names a sha (Status `fixed <sha>` or the Fix cell) that is an ancestor of this commit, and the commit is on master. A fix recorded from a branch is a fix that may never ship.

Fix: record `fixed` on master after the merge, with a sha `git merge-base --is-ancestor <sha> master` accepts.
