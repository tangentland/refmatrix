---
gmd: "0.1"
id: ch-code-reviewer-python
title: "ch-code-reviewer, Python stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-python, ch-code-reviewer]
metadata:
  node_type: skill
  version: 1.0.0
  pack: python
name: ch-code-reviewer-python
description: "ch-code-reviewer on a Python project: formatter, linter, type checker, import fallbacks."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-code-reviewer
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-code-reviewer
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-security-auditor
---

# ch-code-reviewer on a Python stack {#root}

Preloaded when the project's stacks include `python`. The core's general standards apply too.

## Python (backend) standards {#python}

| Rule | Standard |
|------|----------|
| **Formatting** | Black, 100-char line length |
| **Linting** | ruff |
| **Type checking** | mypy strict mode |

- [ ] Type hints complete (mypy strict)

## Anti-patterns {#anti-patterns}

| Severity | Pattern | Why | Fix |
|----------|---------|-----|-----|
| High | `try/except ImportError` with fallback stub | Workaround pattern | Define the gap, install the dependency |
