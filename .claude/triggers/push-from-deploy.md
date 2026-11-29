---
gmd: "0.1"
id: push-from-deploy
title: "refmatrix local ask (window 1, L351): never git push from the deploy tree (R010)"
tags: [instruction-unit, deny, local, deploy, git]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # L290 (2), M5: each simple command is judged on its own directory: `git -C <deploy>
    # push`, or a `git push` that a `cd <deploy>` earlier in the line moved into the deploy
    # tree (`where: path:`, `~` read with the dispatcher's HOME). A push after `cd` back to the
    # dev tree passes. One bind per spelling of the home. M4: `-C "$HOME/refmatrix"`,
    # `--git-dir=` / `--work-tree=` spellings, read from the call's text. The tree itself
    # only, not its subdirectories; a session started inside the deploy tree is not covered
    # (risk 3).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$)'
      prefilter: 'git'
      where: 'path:~/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$)'
      prefilter: 'git'
      where: 'path:/Users/tholley/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git\s+([^\s;&|]+\s+)*?(-C\s+|--git-dir=|--work-tree=)["'']?(\$HOME|\$\{HOME\}|~|/Users/tholley)/refmatrix(/\.git)?/?["'']?(\s+[^\s;&|]+)*?\s+push(?=\s|$)'
      prefilter: 'push'
  priority: 60
  census: [R010, "f:push_from_dev_not_deploy", "C#git-workflow", "r:github_remote"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix push origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd ~/refmatrix && git push origin master:main"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /Users/tholley/refmatrix push"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /Users/tholley/claude_tools/refmatrix push origin master:main"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd ~/refmatrix-old && git push"}
---

# Push from the dev tree only {#root}

GitHub is pushed from the dev repo only: the deploy tree's origin is the dev repo, so a push
from `~/refmatrix` goes to the wrong remote. The user pushes.

Instead: `git -C ~/claude_tools/refmatrix push origin master:main`, or leave the push to the
user.
