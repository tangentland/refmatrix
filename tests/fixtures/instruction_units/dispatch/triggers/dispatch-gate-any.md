---
gmd: "0.1"
id: dispatch-gate-any
title: "Dispatch gate (task-I1.b3 AC-4): launchit --now, anywhere, store or not"
tags: [instruction-unit, dispatch, task-I1.b3]
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: 'launchit +--now'
      prefilter: 'launchit'
      where: any
      mode: gate
  priority: 40
  census: [R911]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "launchit --now"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "launchit --later"}
---

# Dispatch gate {#root}

DISPATCH-GATE-TEXT: before a launch, 1. read the launch plan, 2. tell the lead, 3. retry.
