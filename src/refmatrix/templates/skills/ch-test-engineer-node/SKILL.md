---
gmd: "0.1"
id: ch-test-engineer-node
title: "ch-test-engineer, Node / TypeScript UI stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-node, ch-test-engineer]
metadata:
  node_type: skill
  version: 1.0.0
  pack: node
name: ch-test-engineer-node
description: "ch-test-engineer on a Node/TypeScript UI: Vitest, browser mode, Playwright tiers."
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

# ch-test-engineer on a Node / TypeScript UI stack {#root}

Preloaded when the project's stacks include `node`.

## Stack {#stack}

| Layer | Technology | Test Infra |
|-------|-----------|------------|
| Frontend | React, TypeScript, Vite | Vitest (jsdom + Chromium) |
| E2E | Playwright | `ui/e2e/*.spec.ts` |

## Tiers {#tiers}

- **Tier 3: Playwright E2E** — real browser, real auth, real backend. `ui/e2e/*.spec.ts`.
  Budget: 30s. Run: `cd ui && npm run test:e2e`.
- **Tier 2: Vitest Browser Mode** — real Chromium DOM, mocked data layer. `*.browser.test.tsx`.
  Budget: 2–5s. Run: `cd ui && npx vitest run --project browser`.
- **Tier 1: Unit** — Vitest jsdom, `*.test.tsx` / `*.test.ts`. Budget: 500ms.
  Run: `cd ui && npx vitest run --project unit`.

**Browser-mode and Playwright are primary tiers.** JSDOM is for pure logic only. Every UI spec
cites browser-mode or Playwright tests; JSDOM-only tests are a Critical finding.

## Mock mechanisms and quality {#mechanisms}

Registry mechanism name: `vi-mock`. Real UI interactions, not `page.evaluate()` bypasses.
