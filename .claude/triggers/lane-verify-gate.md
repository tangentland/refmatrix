---
gmd: "0.1"
id: lane-verify-gate
title: "Context: the main session's first test run or lane script gets the lane-verify checklist beside it (a gate in a build with CONTEXT_VERIFIED off)"
tags: [instruction-unit, trigger, gate, lane, verify, local]
unit:
  kind: inject
  bind:
    - event: PreToolUse
      tool: Bash
      match:
        # bug-380 P13: the heads are anchored at the call's start (L290 (2), as the deny
        # heads): `pytest` / `python -m pytest` in command position, after assignments and an
        # env/time/nice/timeout/caffeinate/lockf wrapper; `-m pytest` as another command's
        # argument is not a run
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate|lockf)\s+([^\s;&|]+\s+)*?)?([^\s=;&|]*/)?(pytest|python[0-9.]*(\s+-\S+)*?\s+-m\s+pytest)(?=\s|$|[;&|)])'
      prefilter: 'pytest'
      who: main
      mode: context
      fallback: gate
    - event: PreToolUse
      tool: Bash
      match:
        # bug-380 P13: a lane script in command position (or run by `bash` / `sh` / `zsh`);
        # `cat`, `sed -n`, `grep`, `rg` or `git diff` naming one is a read, not a run.
        # bug-384 (e), L347 (2), P15: only the scripts that RUN tests, `lane-mini.sh` and
        # `lane-local.sh` here and `ptest.sh` below; `lane-status.sh` is a read and the other
        # lane scripts are admin steps
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate|lockf)\s+([^\s;&|]+\s+)*?)?(([^\s=;&|]*/)?(ba|z)?sh\s+)?([^\s=;&|]*/)?lane-(mini|local)[.]sh(?=\s|$|[;&|)])'
      prefilter: 'lane-'
      who: main
      mode: context
      fallback: gate
    - event: PreToolUse
      tool: Bash
      match:
        command: '^([A-Za-z_][A-Za-z0-9_]*=[^\s;&|]*\s+)*(([^\s=;&|]*/)?(env|time|nice|timeout|caffeinate|lockf)\s+([^\s;&|]+\s+)*?)?(([^\s=;&|]*/)?(ba|z)?sh\s+)?([^\s=;&|]*/)?ptest[.]sh(?=\s|$|[;&|)])'
      prefilter: 'ptest.sh'
      who: main
      mode: context
      fallback: gate
  from: 'lane-verify#checklist'
  priority: 45
  census: [R059, R060, R061, R062, R194]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: ".venv/bin/python -m pytest tests/test_core.py -q 2>&1 | tee out.log"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-lane
          tool_name: Bash
          tool_input: {command: "scripts/lane-local.sh /w/clone 0123abcd x tests/test_core.py"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session-ptest
          tool_name: Bash
          tool_input: {command: "scripts/ptest.sh --files tests/test_core.py"}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Bash
          tool_input: {command: ".venv/bin/python -m pytest tests/test_core.py -q 2>&1 | tee out.log"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "ls tests/ | head -5"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "cat scripts/lane-groups.conf"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "sed -n 1,60p scripts/lane-local.sh"}
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "scripts/lane-status.sh"}
---

# lane-verify gate {#root}
