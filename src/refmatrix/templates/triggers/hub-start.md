---
gmd: "0.1"
id: hub-start
title: "Template ask (window 1, L351): never rmx hub start; restart the hub through launchd (R037)"
tags: [instruction-unit, deny, template, hub]
metadata:
  node_type: unit
  version: 1.0.0
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # `rmx` in command position, its global options skipped, then `hub start`. `hub stop`,
    # `hub status`, `hub relaunch-fleet` and `launchctl kickstart` pass. D4: the second
    # pattern (a repeated `launchctl kickstart -k` of the hub) ships only if the replay shows
    # its hits are the orphan pile-up form; it is not in this unit.
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*([^\s=;&|]*/)?rmx(\s+--?[A-Za-z][A-Za-z0-9_-]*(=\S+|\s+[^-\s;&|]\S*)?)*?\s+hub\s+start(?=\s|$|[;&|)])'
      prefilter: 'hub'
  priority: 50
  census: [R037, "f:hub_restart_via_launchctl", "f:hub_kickstart_orphan_pileup", "O#release"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx hub start"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx hub stop && ~/bin/rmx hub start"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx hub stop"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx hub status"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "launchctl kickstart gui/501/com.refmatrix.hub"}
---

# Restart the hub through launchd {#root}

Never `rmx hub start`: it runs the hub outside launchd, and the old process keeps port 7777,
so orphans pile up.

Instead: `rmx hub stop`, then ONE `launchctl kickstart gui/$(id -u)/com.refmatrix.hub`, then
`rmx hub status`.
