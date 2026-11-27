---
gmd: "0.1"
id: dispatch-deny-multiedit-unless
title: "Dispatch deny on MultiEdit with unless (L290 (4), bsd-i1c r1 G3)"
tags: [instruction-unit, dispatch, task-I1.c]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: MultiEdit
      match:
        new_string: 'zapline'
      unless: 'keep-me'
      prefilter: 'zapline'
  priority: 45
  census: [R915]
  fixtures:
    # `unless` reads the values that MATCHED (T19): the second edit's `keep-me` is not one, so
    # the first fires (kills X2, `unless` over every value of the key); one edit holding both
    # passes.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: MultiEdit
          tool_input:
            file_path: "a.py"
            edits:
              - {old_string: "a", new_string: "zapline"}
              - {old_string: "b", new_string: "keep-me"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: MultiEdit
          tool_input:
            file_path: "a.py"
            edits:
              - {old_string: "a", new_string: "zapline keep-me"}
---

# Dispatch deny on MultiEdit with unless {#root}

DISPATCH-MULTIEDIT-TEXT: a zapline edit is denied unless that edit keeps the line.

Instead: write the edit with `keep-me` in it.
