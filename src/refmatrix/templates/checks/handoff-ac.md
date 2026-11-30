---
gmd: "0.1"
id: handoff-ac
title: "A hand-off names the receiving acceptance criterion"
tags: [instruction-unit, check, hand-off, bug-410]
metadata:
  node_type: check
  version: 1.0.0
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin handoff-ac'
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

# A hand-off names the receiving acceptance criterion {#root}

An open row this commit adds or changes in `workflow/bug_registry.md` or `workflow/bullshit/OPEN.md` that hands its work to another task names the receiving acceptance criterion as `[[<spec-id>#<ac-anchor>]]`: in the registry's Status cell (`open → [[spec#ac]]`), in OPEN.md's `owner / next` cell. The section that anchor labels names the row's id. A registry row hands off when its Status or Fix cell says owner, fold into, handed to or another task's area; an OPEN.md row when its level reads `handed off`. A hand-off with no AC in the receiving spec has an owner on paper and no test anywhere.

Fix: write the AC in the receiving spec, naming the row's id, and link it from the row; or keep the work in the row's own task and drop the hand-off wording.
