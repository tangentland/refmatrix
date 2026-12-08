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

A commit that changes `workflow/releases.md` or `workflow/plan-of-plans.md` leaves no `| **X.Y.Z** |` row in releases.md's `#queue-releases` view whose tag `rmx--vX.Y.Z` exists. Each row is a release record (`workflow/pop/releases/<version>.md`, task 35.3) rendered into that view. A release that ships has its record moved whole by `git mv` to `workflow/finished/pop/releases/`, in one commit with the render and its `pop-finished` `#entries` line: a row left behind restates a state that is no longer true (bsd-0931 B3, the one-home rule).

Fix: for each named release, `git mv workflow/pop/releases/<v>.md workflow/finished/pop/releases/<v>.md`, render (`./scripts/lint-gmd.sh` by hand), append its `- [[pop/releases/<v>]] — <title>, shipped <YYYY-MM-DD>` line to `workflow/finished/pop-finished.md` `#entries`, and stage all three. A view row is never deleted by hand: the next render puts it back.
