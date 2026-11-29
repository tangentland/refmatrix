---
gmd: "0.1"
id: stack-fixlang
title: "Fixture stack pack, rule half: fixlang (task-H1.c1 AC-3, AC-5)"
tags: [instruction-unit, rule, stack-pack, pack-fixlang, fixture, task-H1.c]
metadata:
  node_type: rule
  version: 1.0.0
  pack: fixlang
paths:
  - "**/*.fxl"
  - "**/fixlang.toml"
detect:
  manifests: ["fixlang.toml"]
  extensions: [".fxl"]
supplies: {test-runner: "fixtest", test-paths: ["tests/**"], test-id: "fixcase "}
unit:
  kind: rule
  bind:
    - event: PreToolUse
      tool: 'Read|Edit|Write|MultiEdit'
      match:
        file_path: '[.]fxl$'
  priority: 10
  census: [R930]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/main.fxl", old_string: "a", new_string: "b"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/main.py", old_string: "a", new_string: "b"}
---

# fixlang stack {#root}

STACK-FIXLANG-RULE-TEXT: in a fixlang project every role runs `fixtest` on the files it changed.
