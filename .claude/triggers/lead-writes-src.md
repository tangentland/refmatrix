---
gmd: "0.1"
id: lead-writes-src
title: "refmatrix local gate: the lead's first src/ or tests/ edit in the store tree is held once (R134)"
tags: [instruction-unit, inject, gate, local, roles]
metadata:
  node_type: unit
unit:
  kind: inject
  bind:
    # L243: a gate, not a deny. The main session's (no `agent_id`) Edit / Write / MultiEdit of
    # a file under `src/` or `tests/`, judged in the directory of that file (task-I1.c D3): the
    # store tree, not a clone. The first call is held with the text; the retry passes (the
    # once entry), so a one-line literal the lead owns still goes through.
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)src/'
      prefilter: 'src/'
      who: main
      where: store
      mode: gate
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '(^|/)tests/'
      prefilter: 'tests/'
      who: main
      where: store
      mode: gate
  priority: 40
  census: [R134, "O#roles-lead"]
  fixtures:
    # `file_path` is relative: a file of the fixture state, the envelope's `cwd`. Each fire
    # envelope has its own session: a gate's once entry is per session and unit, so a second
    # fire in the same session would be the retry, which passes.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "src/refmatrix/cli.py", old_string: "a", new_string: "b"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-2
          tool_name: Write
          tool_input: {file_path: "tests/test_new.py", content: "x"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Edit
          tool_input: {file_path: "src/refmatrix/cli.py", old_string: "a", new_string: "b"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "src/refmatrix/cli.py", old_string: "a", new_string: "b"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "workflow/src-notes.md", old_string: "a", new_string: "b"}
        store: present
---

# The lead does not write src or tests {#root}

The lead dispatches, decides and merges; it writes no tests (L613) and no `src/` beyond a
one-line literal. This edit is held once: if it is that `src/` literal, retry it; otherwise hand
it off.

Instead: dispatch the change to an agent in its own littlebig clone (RED and GREEN in
separate hands), or retry this exact call if it is a one-line literal.
