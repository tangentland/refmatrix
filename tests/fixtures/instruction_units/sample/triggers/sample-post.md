---
gmd: "0.1"
id: sample-post
title: "Sample post inject: a note after an edit under postdir/"
tags: [instruction-unit, sample, task-I1.v]
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Edit
      match:
        file_path: 'postdir/[^/]+[.]txt$'
      prefilter: 'postdir/'
      mode: post
  priority: 25
  census: [R920]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/postdir/notes.txt", old_string: "a", new_string: "b"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/w/app/postdir/README.md", old_string: "a", new_string: "b"}
---

# Sample post {#root}

SAMPLE-POST-TEXT: an edit under postdir/ is followed by this note, after the call.
