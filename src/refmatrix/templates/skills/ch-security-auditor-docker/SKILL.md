---
gmd: "0.1"
id: ch-security-auditor-docker
title: "ch-security-auditor, Docker stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-docker, ch-security-auditor]
metadata:
  node_type: skill
  version: 1.0.0
  pack: docker
name: ch-security-auditor-docker
description: "ch-security-auditor on a Docker project: container, compose and image hardening."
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

# ch-security-auditor on a Docker stack {#root}

Preloaded when the project's stacks include `docker`. Add these rows to the core's surfaces,
checklist, severities and compliance table.

## Container / infrastructure surface {#container-surface}

| Threat | Vector | Mitigation |
|--------|--------|------------|
| Container escape | Privileged mode, host mounts | Non-root container user, minimal capabilities |
| Secret exposure | Env vars committed or exposed | Use Docker secrets or external secret manager |
| Env var leak | Secrets in `docker-compose.yml` or CI logs | Use Docker secrets or external secrets manager |
| Network exposure | Unnecessary port bindings | Bind only required ports, use internal networks |
| Stale dependencies | Unpatched base images or packages | Regular base image updates, vulnerability scanning |

## Checklist additions {#checklist}

- [ ] No credentials in Docker Compose files (use `.env` or secrets)
- [ ] Docker containers run as non-root
- [ ] Minimal container capabilities (no `--privileged`)
- [ ] Base images regularly updated

## Severity additions {#severity}

| Level | Rule | Why |
|-------|------|-----|
| Medium | Overly broad container capabilities | Lateral movement risk on escape |

## Compliance row {#compliance}

| Requirement | Status | Notes |
|-------------|--------|-------|
| Container hardening | OK/FAIL | |
