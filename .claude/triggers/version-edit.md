---
gmd: "0.1"
id: version-edit
title: "refmatrix local ask (window 1, L351): the version line is edited only by the lead's release commit (C7)"
tags: [instruction-unit, deny, local, release]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # A `version` / `__version__` assignment written into `pyproject.toml` or
    # `src/refmatrix/__init__.py`: an Edit's `new_string`, each MultiEdit `edits[*].new_string`
    # (L279, T19 amended), a Write's `content`. Line-anchored, so `target-version` and
    # `requires-python` pass. From a subagent anywhere, or from anyone where the FILE has no
    # store (task-I1.c D3: a clone). The main session in the store tree passes (the release
    # commit). The ring stores none of these keys: replay names them unmeasurable (AC-11).
    - event: PreToolUse
      tool: 'Edit|MultiEdit'
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        new_string: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      who: subagent
    - event: PreToolUse
      tool: 'Edit|MultiEdit'
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        new_string: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      where: no-store
    - event: PreToolUse
      tool: Write
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        content: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      who: subagent
    - event: PreToolUse
      tool: Write
      match:
        file_path: '(^|/)(pyproject\.toml|src/refmatrix/__init__\.py)$'
        content: '(?m)^\s*(__version__|version)\s*='
      prefilter: 'version'
      where: no-store
    # L288 P9, L289 (6): a subagent's Bash in-place edit (`sed -i`, `perl -i` / `-pi`) that
    # names `version` and one of the two files, in any tree: a version bump is the lead's
    # release step. The lead's own release-time `sed -i` (the main session) passes.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?(sed\s+([^\s;&|]+\s+)*?(-[A-Za-z]*i|--in-place)|perl\s+([^\s;&|]+\s+)*?-[A-Za-z]*i)[^;&|\n]*version[^;&|\n]*\s([^\s;&|]*/)?(pyproject\.toml|src/refmatrix/__init__\.py)(?=\s*$|\s*[;&|)]|\s+[0-9&]?>)'
      prefilter: 'version'
      who: subagent
  priority: 60
  census: [C7, "a:ch-implementer.local", "O#release"]
  fixtures:
    # `file_path` is relative: a file of the fixture state, the envelope's `cwd`.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: "version = \"0.85.0\"", new_string: "version = \"0.86.0\""}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "src/refmatrix/__init__.py", old_string: "__version__ = \"0.85.0\"", new_string: "__version__ = \"0.86.0\""}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: MultiEdit
          tool_input:
            file_path: "pyproject.toml"
            edits: [{old_string: "version = \"0.85.0\"", new_string: "version = \"0.86.0\""}]
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Write
          tool_input: {file_path: "pyproject.toml", content: "[project]\nversion = \"0.86.0\"\n"}
        store: absent
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: "version = \"0.85.0\"", new_string: "version = \"0.86.0\""}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "pyproject.toml", old_string: "target-version = \"py310\"", new_string: "target-version = \"py311\""}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: MultiEdit
          tool_input:
            file_path: "pyproject.toml"
            edits: [{old_string: "requires-python = \">=3.10\"", new_string: "requires-python = \">=3.11\""}]
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "src/refmatrix/cli.py", old_string: "x = 1", new_string: "version = \"0.86.0\""}
        store: present
---

# The version line is the release commit's {#root}

The version line in `pyproject.toml` and `src/refmatrix/__init__.py` is bumped only by the
lead's release commit on `master`, never on a task branch or by an agent.

Instead: leave the version as it is and name the bump the release needs in your report; if
the edit only touches lines near it, keep the `version` line out of the edit.
