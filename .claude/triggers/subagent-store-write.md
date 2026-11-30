---
gmd: "0.1"
id: subagent-store-write
title: "refmatrix local ask (window 1, L351): a subagent runs no rmx write or lifecycle verb on a live store (R003)"
tags: [instruction-unit, deny, local, store-safety, subagent]
metadata:
  node_type: unit
unit:
  # L351: ask in window 1; promoted to deny by an L-row after 7 days of no unapproved wrongful block
  kind: ask
  bind:
    # `rmx` (any path to it, `rmx-master` excluded: it must be the word `rmx`) in command
    # position, its global options skipped, then a write or lifecycle verb. `memory compile`
    # only with `--apply`; every `daemon` and `hub` subcommand (trap 10). A teammate (an
    # `agent_id`) is a subagent. Judged where the call acts (`cd X &&`, `--root X`).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?rmx(\s+--?[A-Za-z][A-Za-z0-9_-]*(=\S+|\s+[^-\s;&|]\S*)?)*?\s+(sync|ingest|ingest-gmd|reingest|memory\s+(add|forget|organise)|memory\s+compile(\s+[^\s;&|]+)*?\s+--apply|protect|noise|forget|partition|daemon|hub)(?=\s|$|[;&|)])'
      prefilter: 'rmx'
      who: subagent
      where: store
    # bug-389 (bsd-0890 r1 S2; the lead's ruling, 2026-11-29): the user-level stores, which
    # `where: store` leaves out (`store_tree` skips the home store). The same verbs with
    # `--global` (`memory add --global` writes `~/.refmatrix/global`) from any cwd; and any
    # call that opens a user-level store (`where: user-store`): one that names it (`--root
    # ~/.refmatrix`, `REFMATRIX_ROOT=~/.refmatrix`), or one that names no root where no
    # project store is at or above its target, so `rmx` falls back to the GLOBAL store
    # (`discovery.resolve_root`, `cli._root`'s resolver: `rmx sync` from a clone, `cd ~`). A
    # fresh mktemp dir is a sandbox (P5) and passes. A `$HOME/…` spelling is not resolved:
    # bind 0 holds on it, an unresolved target being unknown on `where: store` (L360).
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?rmx(\s+--?[A-Za-z][A-Za-z0-9_-]*(=\S+|\s+[^-\s;&|]\S*)?)*?\s+(sync|ingest|ingest-gmd|reingest|memory\s+(add|forget|organise)|memory\s+compile(\s+[^\s;&|]+)*?\s+--apply|protect|noise|forget|partition|daemon|hub)(?=\s|$|[;&|)])[^;&|]*?\s--global(?=\s|$|[;&|)])'
      prefilter: 'rmx'
      who: subagent
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?rmx(\s+--?[A-Za-z][A-Za-z0-9_-]*(=\S+|\s+[^-\s;&|]\S*)?)*?\s+(sync|ingest|ingest-gmd|reingest|memory\s+(add|forget|organise)|memory\s+compile(\s+[^\s;&|]+)*?\s+--apply|protect|noise|forget|partition|daemon|hub)(?=\s|$|[;&|)])'
      prefilter: 'rmx'
      who: subagent
      where: user-store
  priority: 60
  census: [R003, "P#corpus", "O#roles-agents", "f:subagents_read_only_on_live_stores"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a123
          agent_type: ch-bsd
          tool_name: Bash
          tool_input: {command: "cd . && rmx memory compile --apply"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx hub stop"}
        store: present
      # bug-389: the user-level stores, from a no-store cwd (a clone)
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx memory add --global x"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx --root ~/.refmatrix sync"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "cd ~ && rmx memory add x"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx --root ~/.refmatrix/global memory add x"}
        store: absent
      # the lead's ruling (bug-389): no project store at or above the target and no root
      # named, so `rmx` opens the global store; both were pass fixtures before
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "cd .. && rmx memory compile --apply"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx sync"}
        store: absent
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "cd .. && rmx memory compile"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx context x"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx --root /private/tmp/rmx-no-such-root sync"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "scripts/rmx-master context store_lock"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: "rmx memory compile"}
        store: present
---

# Subagents are read-only on a live store {#root}

Subagents are read-only on every live store: no `rmx` write or lifecycle verb (`sync`,
`ingest`, `memory add|forget|organise`, `memory compile --apply`, `protect`, `noise`,
`forget`, `partition`, `daemon`, `hub`). Writes to a live store are the lead's.

Instead: read with `scripts/rmx-master <verb>` or the read-only rmx MCP tools, run the verb
under a `mkdtemp()` root, or hand the write to the lead.
