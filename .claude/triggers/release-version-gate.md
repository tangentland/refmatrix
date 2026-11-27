---
gmd: "0.1"
id: release-version-gate
title: "Gate: the main session's version edit of pyproject.toml in a store tree gets the release checklist"
tags: [instruction-unit, trigger, gate, release, local]
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Edit
      match:
        file_path: '(^|/)pyproject[.]toml$'
        new_string: '(^|\n)version *= *"'
      prefilter: 'pyproject.toml'
      who: main
      where: store
      mode: gate
  from: 'release-deploy#checklist-release'
  priority: 80
  census: [R163]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: 'version = "0.1.0"', new_string: 'version = "0.2.0"'}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: 'version = "0.1.0"', new_string: 'version = "0.2.0"'}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: 'version = "0.1.0"', new_string: 'version = "0.2.0"'}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: 'name = "a"', new_string: 'name = "b"'}
        store: present
---

# release version gate {#root}
