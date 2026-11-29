---
gmd: "0.1"
id: dispatch-red-green-gate
title: "Gate: the first Agent call of the main session gets the dispatch-red-green lead checklist"
tags: [instruction-unit, trigger, gate, practice-tdd, dispatch]
metadata:
  node_type: trigger
  version: 1.0.0
  practice: tdd
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Agent
      prefilter: 'Agent'
      who: main
      mode: gate
  from: 'dispatch-red-green#lead'
  priority: 60
  census: [R067, R068]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Write the RED tests.", subagent_type: ch-test-engineer}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Write the RED tests.", subagent_type: ch-test-engineer}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "echo Agent"}
---

# dispatch-red-green gate {#root}
