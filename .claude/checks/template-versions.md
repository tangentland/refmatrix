---
gmd: "0.1"
id: template-versions
title: "A changed packaged template has its VERSIONS row"
tags: [instruction-unit, check, class-fix, bug-680]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: 'rmx rules builtin template-versions'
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
  census: [bug-635, bug-680]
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

# A changed packaged template has its VERSIONS row {#root}

A commit or merge that changes a packaged template under `src/refmatrix/templates/` leaves its `metadata.version` and body equal to its last row in `src/refmatrix/templates/VERSIONS.json`: a bump has its row, a body edit has its bump (L241). bug-635 and bug-680 each bumped a template with no row, and only the suite saw it (L599: the class guard at the second sighting).

Fix: run `scripts/template-versions.py --append` (after bumping `metadata.version` for a body edit) and stage `VERSIONS.json` with the template.
