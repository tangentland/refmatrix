---
gmd: "0.1"
id: brief-gate
title: "Context: the first Agent call of the main session gets the brief checklist beside it (a gate in a build with CONTEXT_VERIFIED off)"
tags: [instruction-unit, trigger, gate, brief]
metadata:
  node_type: trigger
  version: 1.0.0
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Agent
      prefilter: 'Agent'
      who: main
      mode: context
      fallback: gate
  from: 'brief#checklist'
  priority: 70
  census: [R136]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Implement the task.", subagent_type: ch-implementer}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Implement the task.", subagent_type: ch-implementer}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "echo Agent"}
---

# brief gate {#root}
