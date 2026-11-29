---
gmd: "0.1"
id: no-store-export
title: "refmatrix local ask (window 1, L351): no exported REFMATRIX_ROOT, no linked or copied .refmatrix/ (R004)"
tags: [instruction-unit, deny, local, store-safety]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # `export REFMATRIX_ROOT=<value>` (L288 P4) where the value is a literal path outside a
    # temp root, or starts with `$(pwd)`, `$HOME` or `~` (`$PWD`: the next bind): the shell, and every test
    # or dev process it starts, then points at a live store. A value under `/private/tmp/`,
    # `/tmp/`, `/var/folders/` or another `$VAR` (a sandbox) passes, and so does a
    # one-process `REFMATRIX_ROOT=X cmd` (rmx-master's form). A quoted value is read as a
    # value. Accepted under-match (L289 (4)): a variable that holds the live path passes.
    # A bare `export REFMATRIX_ROOT` (no value) passes too.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^export\s+([^\s;&|]+\s+)*?REFMATRIX_ROOT=["'']?(?!/private/tmp/|/tmp/|/var/folders/)(/|~|\$\(\s*pwd\s*\)|\$HOME\b|\$\{HOME\})'
      prefilter: 'REFMATRIX_ROOT'
    # bug-380 P12: a `$PWD` / `${PWD}` value is the call's own directory (r4-S1's expansion),
    # so the exported root is judged by `where: store` like any other root
    # (`instructions._call_target` reads an `export`'s root): it fires when the root names a
    # store tree, passes in a no-store directory and at a scratch store under a temp root
    # (L341 (2)). After an unfollowed `cd $X` the root is unknown and the bind fires from any
    # cwd (bug-384 (b), L345 (3): `instructions.UNKNOWN_ROOT`, fail closed).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^export\s+([^\s;&|]+\s+)*?REFMATRIX_ROOT=["'']?(\$PWD\b|\$\{PWD\})'
      prefilter: 'REFMATRIX_ROOT'
      where: store
    # L290 (3), bsd-i1c S3 (replaces P4's temp-root rule here): `ln -s`, a recursive `cp`
    # (`-r`, `-R`, `-a`) or `rsync` of a `.refmatrix` directory whose destination (the last
    # word, judged at its nearest existing ancestor, L294 (3)) lies inside a git work tree
    # other than the source's: a store copied or linked into a clone. Into a directory that is
    # not a work tree (a backup, a scratch store) it passes. Accepted under-match (L294 (4)): a
    # destination that is a variable (`$R/.refmatrix/`) is not resolved, and passes; so does
    # a variable that holds the live path (L289 (4)).
    # `cp .refmatrix/catalog.read.duckdb <scratch>` (R005's read-only copy) passes.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(ln\s+([^\s;&|]+\s+)*?-[A-Za-z]*s[A-Za-z]*|cp\s+([^\s;&|]+\s+)*?-[A-Za-z]*[rRa][A-Za-z]*|rsync)\s(.*\s)?[^\s;&|]*\.refmatrix'
      prefilter: '.refmatrix'
      when:
        copy-into-worktree: {}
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
          tool_input: {command: "ln -sf /private/tmp/rmx-no-such-src/.refmatrix .refmatrix"}
        repo: {files: {"README.md": "r\n"}, commits: 1}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rsync -a /private/tmp/rmx-no-such-src/.refmatrix/ ./copy/"}
        repo: {files: {"README.md": "r\n"}, commits: 1}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "export REFMATRIX_ROOT=$PWD/.refmatrix"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rsync -a /private/tmp/rmx-no-such-src/.refmatrix/ ./copy/"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "export REFMATRIX_ROOT=${PWD}/.refmatrix"}
        store: absent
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
