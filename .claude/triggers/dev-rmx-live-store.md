---
gmd: "0.1"
id: dev-rmx-live-store
title: "refmatrix local deny: the dev-venv rmx never runs against a live store (R001)"
tags: [instruction-unit, deny, local, store-safety]
metadata:
  node_type: unit
unit:
  kind: deny
  bind:
    # `.venv-eval/bin/rmx` (or `python -m refmatrix.cli`) in command position, judged where the
    # call acts: `cd X &&`, `--root X` and `REFMATRIX_ROOT=X` move it (task-I1.b3 D3). Bumped
    # or not (L243): the version handshake is not readable from the call. Who: anyone.
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(\n])\s*([A-Za-z_][A-Za-z0-9_]*=\S*\s+)*((\S*/)?(env|time|nice|timeout|caffeinate)\s+(\S+\s+)*?)?(\S*/)?\.venv-eval/bin/rmx(?=\s|$|[;&|)])'
      prefilter: 'venv-eval/bin/rmx'
      where: store
    - event: PreToolUse
      tool: Bash
      match:
        command: '(^|[;&|(\n])\s*([A-Za-z_][A-Za-z0-9_]*=\S*\s+)*((\S*/)?(env|time|nice|timeout|caffeinate)\s+(\S+\s+)*?)?(\S*/)?python[0-9.]*(\s+-\S+)*?\s+-m\s+refmatrix\.cli(?=\s|$|[;&|)])'
      prefilter: 'refmatrix.cli'
      where: store
  priority: 60
  census: [R001, "C#development-commands", "P#commands", "a:ch-bsd.local",
           "a:ch-implementer.local", "handoff#resume"]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/python -m refmatrix.cli context store_lock"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cd . && .venv-eval/bin/rmx memory recall daemon"}
        store: present
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx sync"}
        store: absent
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/rmx --root /private/tmp/rmx-scratch-x sync"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv-eval/bin/python -m pytest tests/test_a.py -q 2>&1 | tee x.log"}
        store: present
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "rmx sync"}
        store: present
---

# The dev-venv rmx never meets a live store {#root}

The dev-venv `rmx` never runs against a live store: a bumped version trips the hub
handshake and restarts the fleet, and dev code writing beside the daemon crashes DuckDB.

Instead: verify dev code with pytest through `scripts/lane-local.sh`, or run the dev `rmx`
with `--root <a mkdtemp() store>`; the deployed `rmx` reads the live store.
