---
gmd: "0.1"
id: stack-fixlang-web
title: "Fixture framework pack, rule half: fixlang-web on fixlang (task-H1.c1 AC-3)"
tags: [instruction-unit, rule, stack-pack, pack-fixlang-web, fixture, task-H1.c]
metadata:
  node_type: rule
  version: 1.0.0
  pack: fixlang-web
paths:
  - "**/*.fxl"
detect:
  requires: fixlang
  dependencies: ["fixweb"]
supplies: {test-runner: "fixtest --web"}
unit:
  kind: rule
  bind:
    - event: PreToolUse
      tool: 'Read|Edit|Write|MultiEdit'
      match:
        file_path: '/routes/[^/]+[.]fxl$'
  priority: 10
  census: [R931]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/routes/home.fxl", old_string: "a", new_string: "b"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/main.fxl", old_string: "a", new_string: "b"}
---

# fixlang-web framework {#root}

STACK-FIXLANG-WEB-RULE-TEXT: a fixweb route validates its input before it reads the store.
