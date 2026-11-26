---
gmd: "0.1"
id: ch-bsd-python
title: "ch-bsd, Python stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-python, ch-bsd]
metadata:
  node_type: skill
  version: 1.0.0
  pack: python
name: ch-bsd-python
description: "ch-bsd on a Python project: the mock forms rule 3 looks for."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-bsd
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-code-reviewer
---

# ch-bsd on a Python stack {#root}

Preloaded when the project's stacks include `python`.

## Rule 3, mock growth: Python forms {#mock-forms}

`Mock()`, `MagicMock()`, `AsyncMock()`, `@patch` (and `patch(...)` as a context manager), each
without a `workflow/test_mock_registry.md` entry → **SKETCHY: unregistered mock**.
