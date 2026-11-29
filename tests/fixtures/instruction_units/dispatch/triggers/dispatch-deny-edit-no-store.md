---
gmd: "0.1"
id: dispatch-deny-edit-no-store
title: "Dispatch deny on a file tool (task-I1.c AC-10): a zapfile edited where no store is"
tags: [instruction-unit, dispatch, task-I1.c]
unit:
  kind: deny
  bind:
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: 'zapfile'
      prefilter: 'zapfile'
      where: no-store
  priority: 45
  census: [R913]
  fixtures:
    # A fixture's `file_path` is RELATIVE (task-I1.c D3, RED's trap): it names a file in the
    # fixture's state directory, the envelope's `cwd`, so `where` is judged where the file is.
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "zapfile.py", old_string: "a", new_string: "b"}
        store: absent
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "zapfile.py", old_string: "a", new_string: "b"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "keep.py", old_string: "a", new_string: "b"}
        store: absent
---

# Dispatch deny on a file tool {#root}

DISPATCH-EDIT-TEXT: a zapfile is edited only inside a project that has a store.

Instead: open the project with its store and edit the zapfile there.
