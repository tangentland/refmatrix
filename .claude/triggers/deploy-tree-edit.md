---
gmd: "0.1"
id: deploy-tree-edit
title: "refmatrix local ask (window 1, L351): the deploy tree ~/refmatrix is never edited (R007)"
tags: [instruction-unit, deny, local, deploy]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # A file tool's `file_path` under the home-level `refmatrix/` (task-I1.c D1: the text, not
    # `where: path:`, tells it from `~/claude_tools/refmatrix`). Claude Code sends an absolute
    # path; the home is this user's (a local unit may be user-specific, trap 7). A Bash `cp`
    # into the deploy tree passes (Q57 = b): a copy under a user grant is the sanctioned route.
    - event: PreToolUse
      tool: 'Edit|Write|MultiEdit'
      match:
        file_path: '^/Users/tholley/refmatrix/'
      prefilter: 'tholley/refmatrix/'
  priority: 60
  census: [R007, "f:refmatrix_dev_deploy_split", "P#layout",
           "f:deploy_tree_copy_only_under_grant"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/Users/tholley/refmatrix/src/refmatrix/cli.py", old_string: "a", new_string: "b"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Write
          tool_input: {file_path: "/Users/tholley/refmatrix/pyproject.toml", content: "x"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/Users/tholley/claude_tools/refmatrix/src/refmatrix/cli.py", old_string: "a", new_string: "b"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Edit
          tool_input: {file_path: "/Users/tholley/refmatrix-old/src/refmatrix/cli.py", old_string: "a", new_string: "b"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cp src/refmatrix/cli.py /Users/tholley/refmatrix/src/refmatrix/cli.py"}
---

# The deploy tree is never edited {#root}

`~/refmatrix` is the deploy tree: it is never edited. Every change is made in the dev tree
`~/claude_tools/refmatrix`, committed on `master`, and reaches the deploy tree by
`git pull --ff-only`.

Instead: make the same edit under `~/claude_tools/refmatrix`, commit it, and deploy with
`git -C ~/refmatrix pull --ff-only origin master`.
