---
gmd: "0.1"
id: stack-docker
title: "Fixture pack rule: docker (task-H1.b AC-5; a pack-shaped rule the overlay site ships)"
tags: [instruction-unit, packaged-sample, pack, task-H1.b]
metadata:
  version: 1.0.0
paths: ["**/Dockerfile*", "**/docker-compose*.yml", "**/compose*.yaml"]
detect:
  manifests: ["Dockerfile*", "docker-compose*.yml", "compose*.yaml"]
unit:
  kind: rule
  bind:
    - event: PreToolUse
      tool: 'Read|Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)Dockerfile[^/]*$'
      prefilter: 'Dockerfile'
  priority: 10
  census: [R908]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/Dockerfile", old_string: "a", new_string: "b"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/main.py", old_string: "a", new_string: "b"}
---

# Fixture docker rule {#root}

PACK-RULE-FIXTURE-TEXT: a pack file reaches a project only when its stack is selected.
