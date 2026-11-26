---
gmd: "0.1"
id: gmd-curator-docker
title: "Fixture pack cell: gmd-curator x docker (task-H1.b AC-5)"
tags: [instruction-unit, packaged-sample, pack, task-H1.b]
name: gmd-curator-docker
description: "Fixture cell: what gmd-curator does differently on a docker project."
metadata:
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:gmd-curator
  priority: 10
  census: [R909]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: gmd-curator
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
---

# Fixture cell {#root}

PACK-CELL-FIXTURE-TEXT: a role half is preloaded only for a selected stack.
