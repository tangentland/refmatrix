---
gmd: "0.1"
id: release-deploy-gate
title: "Gate: the main session's first pull of the deploy tree gets the deploy checklist"
tags: [instruction-unit, trigger, gate, deploy, local]
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: 'git +-C +~/refmatrix +pull'
      prefilter: '~/refmatrix pull'
      who: main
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
---

# release deploy gate {#root}
