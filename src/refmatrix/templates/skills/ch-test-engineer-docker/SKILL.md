---
gmd: "0.1"
id: ch-test-engineer-docker
title: "ch-test-engineer, Docker stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-docker, ch-test-engineer]
metadata:
  node_type: skill
  version: 1.0.0
  pack: docker
name: ch-test-engineer-docker
description: "ch-test-engineer on a Docker project: tests run in the dev container, never on the host."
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

# ch-test-engineer on a Docker stack {#root}

Preloaded when the project's stacks include `docker`. The any-role half of the pack is the
`stack-docker` rule; this is what the test engineer does differently.

## Execution in the container {#container-execution}

**ALL backend tests run in the dev container.** Never use the host interpreter, a host venv, or
a host-side runner wrapper.

```bash
# Run all tests
docker compose exec <service> bash -c "<runner> 2>&1 | tee /test-output/<name>.log"

# Run a targeted subset
docker compose exec <service> bash -c "<runner> <test path> 2>&1 | tee /test-output/<name>-subset.log"

# Read results from the host, through the mounted output directory
tail -30 <mounted test-output dir>/<name>.log
```

The service name, the runner and its interpreter path inside the container, and the host path of
the mounted test-output directory come from the project profile's `#commands` and the project
overlay. **NEVER skip system-dependent tests** — if they fail with import errors, restart the
container (`docker compose restart <service>`), then rebuild it if needed.

## Tiers {#tiers}

Tier 1 backend unit tests run in the container (budget 5s per file, as the core says). A tier
whose runner the project keeps on the host (a browser runner, for example) is named so in the
project overlay.
