---
gmd: "0.1"
id: no-store-export
title: "refmatrix local deny: no exported REFMATRIX_ROOT, no linked or copied .refmatrix/ (R004)"
tags: [instruction-unit, deny, local, store-safety]
metadata:
  node_type: unit
unit:
  kind: deny
  bind:
    # `export REFMATRIX_ROOT`: the shell, and every test or dev process it starts, then points
    # at that store. A one-process `REFMATRIX_ROOT=X cmd` (rmx-master's form) passes.
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(\n])\s*export\s+([^\s;&|]+\s+)*?REFMATRIX_ROOT(?=[=\s;&|)]|$)'
      prefilter: 'REFMATRIX_ROOT'
    # `ln -s` or a recursive `cp` (`-r`, `-R`, `-a`) naming a `.refmatrix` directory.
    # `cp .refmatrix/catalog.read.duckdb <scratch>` (R005's read-only copy) passes.
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(\n])\s*(ln\s+([^\s;&|]+\s+)*?-[A-Za-z]*s|cp\s+([^\s;&|]+\s+)*?-[A-Za-z]*[rRa])[A-Za-z]*\s+([^\s;&|]+\s+)*?[^\s;&|]*\.refmatrix/?(?=\s|$|[;&|)])'
      prefilter: '.refmatrix'
  priority: 60
  census: [R004, "P#corpus", "O#roles-agents"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "export REFMATRIX_ROOT=/Users/x/proj/.refmatrix"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "ln -sf /Users/x/proj/.refmatrix .refmatrix"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "cp -R /Users/x/proj/.refmatrix /Volumes/littlebig/x/"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cp .refmatrix/catalog.read.duckdb /private/tmp/x/catalog.read.duckdb"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "REFMATRIX_ROOT=/Users/x/proj/.refmatrix rmx context store_lock"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "unset REFMATRIX_ROOT"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "ls -la .refmatrix"}
---

# No exported store root, no copied store {#root}

`REFMATRIX_ROOT` is never exported, and a `.refmatrix/` is never linked or copied into a
clone: both point dev code and test runs at a live store.

Instead: set `REFMATRIX_ROOT=<store>` for the one process (`scripts/rmx-master <verb>` does),
or copy `.refmatrix/catalog.read.duckdb` to a scratch dir and open the copy read-only.
