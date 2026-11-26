---
gmd: "0.1"
id: ch-security-auditor-node
title: "ch-security-auditor, Node / TypeScript UI stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-node, ch-security-auditor]
metadata:
  node_type: skill
  version: 1.0.0
  pack: node
name: ch-security-auditor-node
description: "ch-security-auditor on a Node/TypeScript UI: real-browser auth tests, npm audit."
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

# ch-security-auditor on a Node / TypeScript UI stack {#root}

Preloaded when the project's stacks include `node`.

## Auth tests in a real browser {#auth-browser}

**Auth E2E tests MUST use a real browser context (Playwright/Chromium), not JSDOM.** JSDOM cannot
execute `crypto.subtle`, real WebSockets, or browser-only token flows — JSDOM-only auth tests will
pass while production fails. Flag any auth/security test using JSDOM as a Critical finding.

## Supply chain {#supply-chain}

Dependency compromise: pin dependencies and audit them with `npm audit`.
