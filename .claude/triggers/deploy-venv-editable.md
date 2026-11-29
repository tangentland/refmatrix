---
gmd: "0.1"
id: deploy-venv-editable
title: "refmatrix local ask (window 1, L351): the deploy venv never pip-installs the dev tree (R008)"
tags: [instruction-unit, deny, local, deploy]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # The deploy venv's `pip install` (or `python -m pip install`) whose arguments name the
    # dev tree `claude_tools/refmatrix` (`-e`, an extra in brackets, quoted or not).
    # `pip install -e ~/refmatrix` and any other package pass.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(~|/Users/tholley)/refmatrix/\.venv/bin/(pip[0-9.]*|python[0-9.]*(\s+-\S+)*?\s+-m\s+pip)\s+install\s[^;&|\n]*(~|/Users/tholley)/claude_tools/refmatrix(?=[\s/\[\]\"'']|$)'
      prefilter: 'refmatrix/.venv/'
    # L290 (5), M4: the same reached by `cd <deploy> && .venv/bin/pip …` (the call's own
    # directory), one bind per spelling of the home.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(\./)?\.venv/bin/(pip[0-9.]*|python[0-9.]*(\s+-\S+)*?\s+-m\s+pip)\s+install\s[^;&|\n]*(~|/Users/tholley)/claude_tools/refmatrix(?=[\s/\[\]\"'']|$)'
      prefilter: '.venv/bin/'
      where: 'path:~/refmatrix'
    - event: PreToolUse
      tool: Bash
      match:
        command: '^(\./)?\.venv/bin/(pip[0-9.]*|python[0-9.]*(\s+-\S+)*?\s+-m\s+pip)\s+install\s[^;&|\n]*(~|/Users/tholley)/claude_tools/refmatrix(?=[\s/\[\]\"'']|$)'
      prefilter: '.venv/bin/'
      where: 'path:/Users/tholley/refmatrix'
  priority: 60
  census: [R008, "P#layout", "f:deploy_tree_is_the_runtime", "f:rmx_binary_is_deploy",
           "r:editable_venv_distinfo_lag"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "~/refmatrix/.venv/bin/pip install -e ~/claude_tools/refmatrix"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input:
            command: '/Users/tholley/refmatrix/.venv/bin/python -m pip install -e "/Users/tholley/claude_tools/refmatrix[ui]"'
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "~/refmatrix/.venv/bin/pip install -e ~/refmatrix"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/pip install -e /Users/tholley/claude_tools/refmatrix"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "~/refmatrix/.venv/bin/pip install duckdb==1.4.2"}
---

# The deploy venv imports the deploy tree {#root}

The deploy venv never installs the dev tree: an editable install of `~/claude_tools/refmatrix`
makes `rmx`, every daemon and the hub run uncommitted dev code.

Instead: `~/refmatrix/.venv/bin/pip install -e ~/refmatrix`, then check that
`rmx version -v` shows `~/refmatrix/src`.
