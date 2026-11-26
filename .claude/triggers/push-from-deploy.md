---
gmd: "0.1"
id: push-from-deploy
title: "refmatrix local deny: never git push from the deploy tree (R010)"
tags: [instruction-unit, deny, local, deploy, git]
metadata:
  node_type: unit
unit:
  kind: deny
  bind:
    # A `git push` in a command that names the deploy tree: `git -C <deploy> push`, or a
    # `cd <deploy>` earlier in the line. One bind per spelling of the home, so each has a
    # prefilter that the dev tree's own paths never carry (`refmatrix` alone is in every cwd
    # here). The tree name ends at a space, a slash or an operator: `~/refmatrix-old` passes.
    # A session started inside the deploy tree is not covered (risk 3).
    - event: PreToolUse
      tool: Bash
      match:
        command: '\bgit\s+([^\s;&|]+\s+)*?-C\s+~/refmatrix/?(?=\s)(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$|[;&|)])|(^|[;&|(\n])\s*cd\s+~/refmatrix/?(?=\s|$|[;&|)])[^\n]*?[;&|(]\s*git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$|[;&|)])'
      prefilter: '~/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '\bgit\s+([^\s;&|]+\s+)*?-C\s+/Users/tholley/refmatrix/?(?=\s)(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$|[;&|)])|(^|[;&|(\n])\s*cd\s+/Users/tholley/refmatrix/?(?=\s|$|[;&|)])[^\n]*?[;&|(]\s*git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+push(?=\s|$|[;&|)])'
      prefilter: 'tholley/refmatrix'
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
