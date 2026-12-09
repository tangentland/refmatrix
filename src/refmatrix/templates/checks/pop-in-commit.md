---
gmd: "0.1"
id: pop-in-commit
title: "The plan-of-plans changes with every state change"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
  version: 1.2.0
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin pop-in-commit'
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
  census: [R113]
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

# The plan-of-plans changes with every state change {#root}

A merge, a release, or a commit that changes the version line or a plan's `metadata.status` carries `workflow/plan-of-plans.md` in the same commit (for a merge: the merged branch changes it). When the plan-of-plans renders its tables as views over record files (`<!-- gmd:view from=... -->`), a record those views read counts as the plan-of-plans: a commit that carries the record it changed carries the plan-of-plans. A merge or a release whose message names `POP row <id>` (or `POP rows <id>, <id>`) changes that row, not only the file (L580): its table row, or its record when a view reads it. A row named and left as it was is a state change the plan-of-plans does not record. The plan-of-plans is the source of truth; a state change it does not record is lost.

Fix: update the plan-of-plans row (each row the message names) and stage the POP or the record you changed (`workflow/plan-of-plans.md`, or the record file its view reads) with this change; the check's last line says how to land it.
