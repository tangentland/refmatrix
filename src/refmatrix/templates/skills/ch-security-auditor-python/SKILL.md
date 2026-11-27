---
gmd: "0.1"
id: ch-security-auditor-python
title: "ch-security-auditor, Python stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-python, ch-security-auditor]
metadata:
  node_type: skill
  version: 1.0.0
  pack: python
name: ch-security-auditor-python
description: "ch-security-auditor on a Python project: the dependency audit tool."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-security-auditor
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-security-auditor
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-code-reviewer
---

# ch-security-auditor on a Python stack {#root}

Preloaded when the project's stacks include `python`.

## Supply chain {#supply-chain}

Dependency compromise: pin dependencies and audit them with `pip-audit`.
