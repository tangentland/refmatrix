---
gmd: "0.1"
id: stack-docker
title: "Docker stack: the container is the canonical environment"
tags: [instruction-unit, rule, stack-pack, pack-docker]
metadata:
  node_type: rule
  version: 1.0.0
  pack: docker
paths:
  - "**/Dockerfile*"
  - "**/*.Dockerfile"
  - "**/docker-compose*.yml"
  - "**/docker-compose*.yaml"
  - "**/compose*.yml"
  - "**/compose*.yaml"
detect:
  manifests: ["Dockerfile*", "*.Dockerfile", "docker-compose*.yml", "docker-compose*.yaml", "compose*.yml", "compose*.yaml"]
unit:
  kind: rule
  bind:
    - event: PreToolUse
      tool: 'Read|Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)(Dockerfile[^/]*|[^/]+[.]Dockerfile|(docker-)?compose[^/]*[.]ya?ml)$'
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/Dockerfile", old_string: "a", new_string: "b"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Read
          tool_input: {file_path: "/w/app/docker-compose.yml"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/src/app.py", old_string: "a", new_string: "b"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Read
          tool_input: {file_path: "/w/app/docs/compose-notes.md"}
---

# Docker stack: the container is the canonical environment {#root}

In a project that tracks a Dockerfile or a compose file, every role runs code where production
runs it: in the container.

- Tests, migrations, profilers and project commands run inside the dev container
  (`docker compose exec <service> …`), never on the host interpreter, a host venv or a host
  package manager. The service and the interpreter path inside it come from the project
  profile's `#commands`.
- Every run's output is captured to the container's mounted test-output directory and read from
  the host.
- A test that fails on an import or a missing system dependency means the container is broken:
  restart it (`docker compose restart <service>`), then rebuild it if needed. Never skip,
  `--ignore` or deselect the test to get past it.

Backstop: advisory
