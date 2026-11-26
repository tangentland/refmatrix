---
gmd: "0.1"
id: dispatch-deny-when
title: "Dispatch deny with a when state (task-I1.b3 AC-9): a commit while src/ is dirty"
tags: [instruction-unit, dispatch, task-I1.b3]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: 'git +commit'
      unless: '--dry-run'
      prefilter: 'git commit'
      when:
        git-dirty:
          repo: .
          paths: [src/]
  priority: 30
  census: [R912]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git commit -m wip"}
        repo:
          files: {README.md: "readme\n", src/app.py: "x = 1\n"}
          commits: 1
          dirty: [src/app.py]
          branch: main
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git commit -m wip"}
        repo:
          files: {README.md: "readme\n", src/app.py: "x = 1\n"}
          commits: 1
          dirty: []
          branch: main
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git commit --dry-run -m wip"}
        repo:
          files: {README.md: "readme\n", src/app.py: "x = 1\n"}
          commits: 1
          dirty: [src/app.py]
          branch: main
---

# Dispatch deny with a when state {#root}

DISPATCH-WHEN-TEXT: src/ has changes this commit leaves out.

Instead: `git add src/` (or `git stash -- src/`) first.
