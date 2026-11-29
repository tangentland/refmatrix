---
gmd: "0.1"
id: release-version-gate
title: "Gate: the main session's version edit of pyproject.toml in a store tree gets the release checklist"
tags: [instruction-unit, trigger, gate, release, local]
unit:
  kind: inject
  bind:
    # L329 (1), i1d-r1-B1: the bump as the lead types it. Every bump on record is a Bash
    # `sed -i` of both files, so the Bash bind reuses version-edit's in-place head (a `sed` /
    # `perl` in-place edit naming `version` and `pyproject.toml` or `src/refmatrix/__init__.py`,
    # judged per call); Edit, MultiEdit (each `edits[*].new_string`) and Write match the same
    # version line as version-edit does. Main session, store tree; a subagent's or a no-store
    # bump is version-edit's deny.
    - event: PreToolUse
      tool: 'Edit|MultiEdit'
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        new_string: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      who: main
      where: store
      mode: gate
    - event: PreToolUse
      tool: Write
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        content: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      who: main
      where: store
      mode: gate
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?(sed\s+([^\s;&|]+\s+)*?(-[A-Za-z]*i|--in-place)|perl\s+([^\s;&|]+\s+)*?-[A-Za-z]*i)[^;&|\n]*version[^;&|\n]*\s([^\s;&|]*/)?(pyproject\.toml|src/refmatrix/__init__\.py)(?=\s*$|\s*[;&|)]|\s+[0-9&]?>)'
      prefilter: 'version'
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
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-sed
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"0.86.0\"/version = \"0.87.0\"/' pyproject.toml && sed -i '' 's/^__version__ = \"0.86.0\"/__version__ = \"0.87.0\"/' src/refmatrix/__init__.py"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-multiedit
          tool_name: MultiEdit
          tool_input: {file_path: "pyproject.toml", edits: [{old_string: 'version = "0.1.0"', new_string: 'version = "0.2.0"'}]}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-write
          tool_name: Write
          tool_input: {file_path: "src/refmatrix/__init__.py", content: "__version__ = \"0.2.0\"\n"}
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
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-sed
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"0.86.0\"/version = \"0.87.0\"/' pyproject.toml && sed -i '' 's/^__version__ = \"0.86.0\"/__version__ = \"0.87.0\"/' src/refmatrix/__init__.py"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-sed
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"0.86.0\"/version = \"0.87.0\"/' pyproject.toml && sed -i '' 's/^__version__ = \"0.86.0\"/__version__ = \"0.87.0\"/' src/refmatrix/__init__.py"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"1\"/version = \"2\"/' docs/notes.md"}
        store: present
---

# release version gate {#root}
