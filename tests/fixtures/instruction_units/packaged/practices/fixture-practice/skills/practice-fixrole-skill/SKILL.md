---
gmd: "0.1"
id: practice-fixrole-skill
title: "Fixture practice skill: fixture-practice's skill for fixrole (task-H1.c1 AC-6)"
tags: [instruction-unit, skill, fixture, task-H1.c, practice, practice-fixture-practice]
name: practice-fixrole-skill
description: "Fixture practice skill: how fixrole works under the fixture practice."
metadata:
  node_type: skill
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:fixrole
  priority: 10
  census: [R936]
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

# Fixture practice skill: fixture-practice's skill for fixrole {#root}

PRACTICE-FIXROLE-SKILL-TEXT: preloaded for fixrole.

This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
