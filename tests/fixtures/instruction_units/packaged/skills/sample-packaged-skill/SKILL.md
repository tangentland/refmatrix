---
gmd: "0.1"
id: sample-packaged-skill
title: "Sample packaged skill: not a pack file, so every project installs it (task-H1.b AC-5)"
tags: [instruction-unit, packaged-sample, task-H1.b]
name: sample-packaged-skill
description: "Sample packaged skill: the checklist for editing a deploy manifest."
metadata:
  version: 1.0.0
unit:
  kind: skill
  bind:
    - event: PreToolUse
      tool: Edit
      match:
        file_path: '/deploy/[^/]+[.]ya?ml$'
      prefilter: 'deploy/'
  priority: 10
  census: [R910]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/deploy/prod.yaml", old_string: "a", new_string: "b"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/deploy.py", old_string: "a", new_string: "b"}
---

# Sample packaged skill {#root}

PACKAGED-SKILL-TEXT: a packaged skill with a hyphenated name that names no role is installed in
every project.
