---
gmd: "0.1"
id: release-deploy-gate
title: "Gate: the main session's first pull of the deploy tree gets the deploy checklist"
tags: [instruction-unit, trigger, gate, deploy, local]
unit:
  kind: inject
  bind:
    # L329 (4), i1d-r1-M1: a `git pull` whose call runs in the deploy tree, in every spelling
    # deploy-from-master covers: `git -C ~/refmatrix`, the absolute home path, or a `cd` into
    # the tree earlier in the line (the call's own directory, judged per call). One bind per
    # spelling of the home, as deploy-from-master has; the tree itself only.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+pull(?=\s|$)'
      prefilter: 'pull'
      who: main
      where: 'path:~/refmatrix'
      mode: gate
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+pull(?=\s|$)'
      prefilter: 'pull'
      who: main
      where: 'path:/Users/tholley/refmatrix'
      mode: gate
  from: 'release-deploy#checklist-deploy'
  priority: 80
  census: [R163, R036, R037, R038, R039, R045, R196]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-abs
          tool_name: Bash
          tool_input: {command: "git -C /Users/tholley/refmatrix pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-cd
          tool_name: Bash
          tool_input: {command: "cd ~/refmatrix && git pull --ff-only origin master"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix pull --ff-only origin master"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C ~/refmatrix status --short"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /w/clone pull --ff-only origin master"}
---

# release deploy gate {#root}
