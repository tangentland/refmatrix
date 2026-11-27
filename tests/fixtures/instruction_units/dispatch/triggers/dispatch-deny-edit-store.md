---
gmd: "0.1"
id: dispatch-deny-edit-store
title: "Dispatch deny on a file tool (task-I1.c D3, L278 (8)): pyproject.toml edited in a store tree"
tags: [instruction-unit, dispatch, task-I1.c]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: 'pyproject\.toml$'
      prefilter: 'pyproject'
      where: store
  priority: 45
  census: [R914]
  fixtures:
    # Relative `file_path` (L278 (8)): resolved against the envelope's `cwd`, the fixture's
    # state directory, before its directory is judged.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: "a", new_string: "b"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: "a", new_string: "b"}
        store: absent
---

# Dispatch deny on a file tool in a store {#root}

DISPATCH-STORE-EDIT-TEXT: pyproject.toml in a store tree is edited by the lead's release commit.

Instead: leave pyproject.toml to the release commit on master.
