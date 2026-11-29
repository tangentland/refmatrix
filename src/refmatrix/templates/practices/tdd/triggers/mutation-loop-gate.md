---
gmd: "0.1"
id: mutation-loop-gate
title: "Gate: an in-place edit of a file outside the test paths gets the mutation-loop checklist"
tags: [instruction-unit, trigger, gate, practice-tdd, mutation]
metadata:
  node_type: trigger
  version: 1.0.0
  practice: tdd
unit:
  kind: inject
  bind:
    # `unless`: a test-path edit, or a version-line edit of `pyproject.toml` or a package's
    # `__init__.py` (a release bump, not a mutation: L329 (1), i1d-r1-B1; the release gate,
    # where a project has one, answers that call). Judged per call.
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(] *)sed +(-[^ ]* +)*(-[A-Za-z]*i|--in-place)'
      unless: '(^|[ /])tests/|version[^;&|\n]*\s([^\s;&|]*/)?(pyproject\.toml|__init__\.py)(\s|$)'
      prefilter: 'sed'
      mode: gate
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(] *)perl +(-[^ ]* +)*-[A-Za-z]*i'
      unless: '(^|[ /])tests/|version[^;&|\n]*\s([^\s;&|]*/)?(pyproject\.toml|__init__\.py)(\s|$)'
      prefilter: 'perl'
      mode: gate
  from: 'mutation-loop#checklist'
  priority: 40
  census: [R064, R066]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/A/B/' src/app/core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-test-engineer
          tool_name: Bash
          tool_input: {command: "perl -pi -e 's/A/B/' src/app/core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-notes
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"1\"/version = \"2\"/' docs/notes.md"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/A/B/' tests/test_core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -n 1,5p src/app/core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "perl -ne 'print' src/app/core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -i '' 's/^version = \"0.86.0\"/version = \"0.87.0\"/' pyproject.toml && sed -i '' 's/^__version__ = \"0.86.0\"/__version__ = \"0.87.0\"/' src/app/__init__.py"}
---

# mutation-loop gate {#root}
