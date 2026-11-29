---
gmd: "0.1"
id: fixrole-fixlang
title: "Fixture pack cell: fixrole x fixlang (task-H1.c1)"
tags: [instruction-unit, skill, fixture, task-H1.c, pack, pack-fixlang]
name: fixrole-fixlang
description: "Fixture cell: what fixrole does differently on a fixlang project."
metadata:
  node_type: skill
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:fixrole
  priority: 10
  census: [R932]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: fixrole
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
---

# Fixture pack cell: fixrole x fixlang {#root}

FIXROLE-FIXLANG-CELL-TEXT: preloaded for fixrole.

This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
