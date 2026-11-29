---
gmd: "0.1"
id: guide-for-fixrole
title: "Fixture template skill bound to fixrole by SubagentStart; not a pack file (task-H1.c1)"
tags: [instruction-unit, skill, fixture, task-H1.c, template-skill]
name: guide-for-fixrole
description: "Fixture template skill: the fixrole guide, preloaded for fixrole in every project."
metadata:
  node_type: skill
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:fixrole
  priority: 10
  census: [R935]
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

# Fixture template skill bound to fixrole by SubagentStart; not a pack file {#root}

GUIDE-FOR-FIXROLE-TEXT: preloaded for fixrole.

This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
This fixture's body is padded with plain prose so that its size is near a real role cell's, which is what the preload budget sums. 
