---
gmd: "0.1"
id: ch-test-engineer-fixlang
title: "Fixture pack cell: ch-test-engineer x fixlang (task-H1.c1)"
tags: [instruction-unit, skill, fixture, task-H1.c, pack, pack-fixlang]
name: ch-test-engineer-fixlang
description: "Fixture cell: what the test engineer does differently on a fixlang project."
metadata:
  node_type: skill
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-test-engineer
  priority: 10
  census: [R934]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
---

# Fixture pack cell: ch-test-engineer x fixlang {#root}

CH-TEST-ENGINEER-FIXLANG-CELL-TEXT: preloaded for ch-test-engineer.

This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
