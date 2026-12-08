---
gmd: "0.1"
id: add-all-shared-tree
title: "refmatrix local ask (window 1, L351): no git add -A / commit -a in a store tree, the shared tree (R030)"
tags: [instruction-unit, ask, local, git, shared-tree]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # A bare `git add -A` / `--all` / `.` / `-u` (only options beside it) and `git commit -a`
    # (`-am`, `--all`), judged in the git
    # call's own tree (`cd X &&`, `git -C X`): a store tree is the shared dev tree, where other
    # sessions and agents have files in flight. `git add ./src/x`, `--amend`, and `add -A`
    # / `--all` / `.` FOLLOWED BY a pathspec (it stages only the paths named; L288 P3) pass.
    # L341: a `cd $S` / `git -C $S` whose `S` the same command assigned earlier resolves (P10),
    # and a store tree whose resolved path is under a temp root is a scratch store, no store
    # (P11: a `git init` + `git add -A` sandbox under `/private/tmp` passes).
    # bug-662 (A1 on L591): `where: store` reads a function body where it is called and a target
    # bound only to temp-root paths as dev-rmx-live-store says (its comment names the accepted
    # under-matches). An agent's own clone has no store, so it is no store tree already.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([^\s=;&|]*/)?git(\s+-[^\s;&|]*(\s+[^-\s;&|][^\s;&|]*)?)*?\s+(add(\s+-[^\s;&|]*)*?\s+(-A|--all|-u|--update|\.)(\s+-[^\s;&|]*)*(?=\s*$|\s*[;&|)]|\s+[0-9&]?>)|commit(\s+[^\s;&|]+)*?\s+(-[A-Za-z]*a[A-Za-z]*|--all)(?=\s|$|[;&|)]))'
      prefilter: 'git'
      where: store
  priority: 60
  census: [R030, "O#commits", "f:save_state_commit_adds_all", "f:shared_tree_no_branch_switch"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git add -A"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd . && git commit -am wip"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd .. && git add -A"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git add -A"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git add ./src/refmatrix/cli.py"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git commit --amend --no-edit"}
        store: present
      # bug-662 (A1 on L591, green-1m): an agent's own clone, a repo with no store
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git add -A && git commit -qm wip"}
        repo: {files: {README.md: x}, commits: 1}
        store: absent
---

# Stage your own paths {#root}

In the shared tree, commit your own paths by pathspec: `git add -A`, `git add .` and
`git commit -a` also take files other sessions and agents have in flight.

Instead: `git add <your paths>` then `git commit` (or `git commit -- <paths>`); a clone of
your own may use `-A`.
