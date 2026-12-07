---
gmd: "0.1"
id: units-compile
title: "The instruction units compile when a unit's source changes"
tags: [instruction-unit, check, class-fix, bsd-0931]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: './scripts/checks/units-compile.sh'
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
  census: [0931-CF1, bug-646]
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

# The instruction units compile when a unit's source changes {#root}

A commit that changes a file under `src/refmatrix/templates/` or `.claude/{skills,triggers,checks,rules,agents,practices}/` compiles the instruction units of this checkout as `rmx install-hooks` does (a composed project's render, with its practice packs), with this checkout's own `src/`. A refused unit (an inject unit's text over its 2,000 B cap, a bad `from:`, a duplicate id) stops it: a refusal that lands is a gate that silently stops delivering (bsd-0931 B1, bug-646). It compiles the working tree, as gmd-lint lints it.

Fix: shorten or move the text each refusal names (keep detail in its own skill section and point to it from the one the gate takes), then stage the files.
