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
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(] *)sed +(-[^ ]* +)*(-[A-Za-z]*i|--in-place)'
      unless: '(^|[ /])tests/'
      prefilter: 'sed'
      mode: gate
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(] *)perl +(-[^ ]* +)*-[A-Za-z]*i'
      unless: '(^|[ /])tests/'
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
---

# mutation-loop gate {#root}
