---
gmd: "0.1"
id: dispatch-deny-sub-store
title: "Dispatch deny (task-I1.b3 AC-1): zapstore, by a subagent, in a store tree"
tags: [instruction-unit, dispatch, task-I1.b3]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        command: 'zapstore'
      prefilter: 'zapstore'
      who: subagent
      where: store
  priority: 50
  census: [R910]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "zapstore --all"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "zapstore --all"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "zapstore --all"}
        store: absent
---

# Dispatch deny {#root}

DISPATCH-DENY-TEXT: a subagent never wipes a store it does not own.

Instead: `zapstore --dry-run` and hand the list to the lead.
