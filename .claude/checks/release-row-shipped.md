---
gmd: "0.1"
id: release-row-shipped
title: "A shipped release has no row in the release plan's queue"
tags: [instruction-unit, check, release, bsd-0931]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: './scripts/checks/release-row-shipped.sh'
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
  census: [0931-r1-B3]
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

# A shipped release has no row in the release plan's queue {#root}

A commit that changes `workflow/releases.md` or `workflow/plan-of-plans.md` leaves no `| **X.Y.Z** |` row in releases.md's `#queue-releases` table whose tag `rmx--vX.Y.Z` exists. A release that ships moves to pop-finished and is deleted here, in one commit: a row left behind restates a state that is no longer true (bsd-0931 B3, the one-home rule).

Fix: move each named row to pop-finished, delete it from `#queue-releases`, and stage both files.
