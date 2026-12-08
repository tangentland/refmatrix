---
gmd: "0.1"
id: find-from-root
title: "Template deny (L591): find, fd or bfs never searches from / (R021)"
tags: [instruction-unit, deny, template, search]
metadata:
  node_type: unit
  version: 2.0.0
unit:
  # L591 (the user, 2026-12-07, on window 1's review): promoted from window 1's `ask` (L351)
  # to `deny`; its window-1 fires were all right fires (window1-review-2026-12-07#asks)
  kind: deny
  bind:
    # `find` / `bfs` in command position whose roots (the arguments before the first
    # expression, after -H/-L/-P) include `/` itself. `/Volumes/x`, `.`, `src/` pass.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(sudo\s+)?([^\s=;&|]*/)?find\s+(-[HLP]\s+)*([^-\s;&|][^\s;&|]*\s+)*?/(?=\s|$|[;&|)])'
      prefilter: 'find'
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(sudo\s+)?([^\s=;&|]*/)?bfs\s+(-[HLP]\s+)*([^-\s;&|][^\s;&|]*\s+)*?/(?=\s|$|[;&|)])'
      prefilter: 'bfs'
    # `fd [options] [pattern] [path...]` with `/` as a path argument. The prefilter carries
    # the space: `fd` alone is in the hex of every session and tool-use id.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(sudo\s+)?([^\s=;&|]*/)?fd\s+([^\s;&|]+\s+)*?/(?=\s|$|[;&|)])'
      prefilter: 'fd '
  priority: 50
  census: [R021, "f:never_search_from_root", "brief:census-rules"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "find / -name pyvenv.cfg"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd /tmp && find / -type d -name .git 2>/dev/null | head"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "bfs / -name pyvenv.cfg"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "fd pyvenv.cfg /"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "find /Volumes/x -name '*.py'"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "find . -name '*.md' 2>/dev/null"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "fd -e py . src/"}
---

# Never search from the filesystem root {#root}

Never search the filesystem from `/`: a `find /` walks every mount and can hang for an hour
on a stuck one.

Instead: scope the search to the repo or a named directory, for example
`find . -name <pattern>` or `find ~/github/<repo> -name <pattern>`.
