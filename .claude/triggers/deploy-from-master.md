---
gmd: "0.1"
id: deploy-from-master
title: "refmatrix local deny: the deploy tree moves only by pull --ff-only origin master (R011)"
tags: [instruction-unit, deny, local, deploy, git]
metadata:
  node_type: unit
unit:
  kind: deny
  bind:
    # A ref- or tree-changing git verb in the deploy tree (`git -C <deploy>`, or `cd <deploy>`
    # earlier in the line), other than exactly `pull --ff-only origin master` (trap 12): a
    # `pull` followed by anything else (another branch, no `--ff-only`) fires. Read-only
    # verbs (`status`, `log`, `diff`) pass. One bind per spelling of the home (see
    # push-from-deploy for why).
    - event: PreToolUse
      tool: Bash
      match:
        command: '\bgit\s+([^\s;&|]+\s+)*?-C\s+~/refmatrix/?(?=\s)(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!\s+--ff-only\s+origin\s+master\s*($|[;&|)])))(?=\s|$|[;&|)])|(^|[;&|(\n])\s*cd\s+~/refmatrix/?(?=\s|$|[;&|)])[^\n]*?[;&|(]\s*git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!\s+--ff-only\s+origin\s+master\s*($|[;&|)])))(?=\s|$|[;&|)])'
      prefilter: '~/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '\bgit\s+([^\s;&|]+\s+)*?-C\s+/Users/tholley/refmatrix/?(?=\s)(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!\s+--ff-only\s+origin\s+master\s*($|[;&|)])))(?=\s|$|[;&|)])|(^|[;&|(\n])\s*cd\s+/Users/tholley/refmatrix/?(?=\s|$|[;&|)])[^\n]*?[;&|(]\s*git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(checkout|switch|merge|reset|rebase|cherry-pick|revert|commit|am|stash|restore|pull(?!\s+--ff-only\s+origin\s+master\s*($|[;&|)])))(?=\s|$|[;&|)])'
      prefilter: 'tholley/refmatrix'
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
