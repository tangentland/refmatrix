---
gmd: "0.1"
id: deploy-from-master
title: "refmatrix local ask (window 1, L351): the deploy tree moves only by pull --ff-only origin master (R011)"
tags: [instruction-unit, deny, local, deploy, git]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # A ref- or tree-changing git verb in the deploy tree (the call's own directory: `git -C
    # <deploy>`, or a `cd <deploy>` earlier in the line; L290 (2) M5), other than `pull
    # --ff-only origin master` with `-q` / `--quiet` anywhere among its flags and any redirect
    # or pipe after `master` (L288 P2, L290 (1) B1: the deploy as the lead types it). A pull
    # without `--ff-only` or to another branch fires; read-only verbs (`status`, `log`) pass.
    # One bind per spelling of the home; the tree itself only, not its subdirectories.
    # The prefilter is `git`: under this user's HOME the two spellings are one path, so
    # either bind may be the one that fires.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!(\s+(-q|--quiet))*\s+--ff-only(\s+(-q|--quiet))*\s+origin\s+master(?=\s*$|\s*[;&|)]|\s+[0-9&]?>)))(?=\s|$)'
      prefilter: 'git'
      where: 'path:~/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!(\s+(-q|--quiet))*\s+--ff-only(\s+(-q|--quiet))*\s+origin\s+master(?=\s*$|\s*[;&|)]|\s+[0-9&]?>)))(?=\s|$)'
      prefilter: 'git'
      where: 'path:/Users/tholley/refmatrix'
  priority: 60
  census: [R011, "C#git-workflow", "P#commands", "O#release"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix checkout task-x"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd ~/refmatrix && git merge task-x"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /Users/tholley/refmatrix pull --ff-only origin task-x"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd /Users/tholley/refmatrix && git pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix status"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/claude_tools/refmatrix checkout master"}
---

# Deploy only from master {#root}

The deploy tree moves only to a committed `master` sha: by `git pull --ff-only origin master`
and no other git verb that changes its refs or files.

Instead: commit and merge on `master` in `~/claude_tools/refmatrix`, then
`git -C ~/refmatrix pull --ff-only origin master` and `rmx daemon restart --relaunch`.
