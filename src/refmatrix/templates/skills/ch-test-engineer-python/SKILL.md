---
gmd: "0.1"
id: ch-test-engineer-python
title: "ch-test-engineer, Python stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-python, ch-test-engineer]
metadata:
  node_type: skill
  version: 1.0.0
  pack: python
name: ch-test-engineer-python
description: "ch-test-engineer on a Python project: pytest tiers, markers, auth fixtures, mock mechanisms."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-test-engineer
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-implementer
---

# ch-test-engineer on a Python stack {#root}

Preloaded when the project's stacks include `python` (pytest folded in).

## Stack and tiers {#stack}

| Layer | Technology | Test Infra |
|-------|-----------|------------|
| Backend | Python, FastAPI (or equivalent) | pytest |

- **Tier 1: Unit** — pytest. Budget: 5s per file.
- Tests go in `tests/`, mirroring the package under `src/`. Shared setup lives in `conftest.py`
  fixtures.

## Mock mechanisms {#mechanisms}

Registry mechanism names for this stack: `fastapi-override` (a FastAPI dependency override),
`unittest-mock`, `monkeypatch`.

## pytest markers {#pytest-markers}

| Marker | Purpose | Typical fixture |
|--------|---------|----------------|
| `@pytest.mark.scenario` | E2E workflows | authenticated client with rate limiting |
| `@pytest.mark.contract` | UI-backend response shape | JWT client |
| `@pytest.mark.functional` | Seeded demo data | client + seed fixture |
| `@pytest.mark.benchmark` | Perf (disabled by default) | `--benchmark-enable` |

No custom markers without registering them in `pyproject.toml`.

Auth tiers: `client` (unauthenticated), `jwt_client` (standard user), `jwt_admin_client` (admin),
`expired_jwt_client` (negative path). The core's real-auth rule means no dependency override that
bypasses the auth layer; the core's contract rule is a `@pytest.mark.contract` test.
