---
gmd: "0.1"
id: bsd-pass-gate
title: "Gate: the first ch-bsd dispatch of the main session gets the bsd-pass lead checklist"
tags: [instruction-unit, trigger, gate, bsd-pass, ch-bsd]
metadata:
  node_type: trigger
  version: 1.0.0
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Agent
      match:
        subagent_type: '^([A-Za-z0-9_.-]+:)?ch-bsd$'
      prefilter: 'ch-bsd'
      who: main
      mode: gate
  from: 'bsd-pass#checklist-lead'
  priority: 50
  census: [R140, R141]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Review the range.", subagent_type: ch-bsd}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Review the range.", subagent_type: "refmatrix:ch-bsd"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Review the range.", subagent_type: ch-bsd}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Review the range.", subagent_type: ch-bsd-helper}
---

# bsd-pass gate {#root}
