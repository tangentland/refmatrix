---
gmd: "0.1"
id: question-cell
title: "The ch-bsd ledger's question cells are filled"
tags: [instruction-unit, check, task-I1.e]
metadata:
  node_type: check
unit:
  kind: check
  on: commit
  run: './scripts/checks/question-cell.sh'
  bind:
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\S+ +)?commit( |$)'}
      prefilter: ' commit'
    - event: PostToolUse
      tool: Bash
      match: {command: 'git +(-C +\S+ +)?merge( |$)'}
      unless: 'git +(-C +\S+ +)?merge +--(abort|quit)'
      prefilter: ' merge'
  priority: 20
  census: [L234, F4]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git -C /w/clone commit -m 'wip'"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --no-ff topic -m 'merge topic'"}
    pass:
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git status"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge-base HEAD master"}
      - envelope:
          hook_event_name: PostToolUse
          session_id: fixture-session
          tool_name: Bash
          tool_input: {command: "git merge --abort"}
---

# The ch-bsd ledger's question cells are filled {#root}

A commit that carries `workflow/bullshit/OPEN.md`, `CLOSED.md` or a finding record (`workflow/bullshit/findings/<id>.md`, the records those two render as views) passes `python3 scripts/bsd-tally.py`, which reads the records: every BULLSHIT-level finding names its self-audit question, and every BULLSHIT and GATE finding its prior, reach and class.

Fix: run `python3 scripts/bsd-tally.py`, set each attribute it names on the record it names (`tools/gmd/gmd attr set workflow/bullshit/findings/<id>.md#<id> question=...`), render (`./scripts/lint-gmd.sh`), and stage the record and the views.
