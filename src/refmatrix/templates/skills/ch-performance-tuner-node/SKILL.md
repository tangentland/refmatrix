---
gmd: "0.1"
id: ch-performance-tuner-node
title: "ch-performance-tuner, Node / TypeScript UI stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-node, ch-performance-tuner]
metadata:
  node_type: skill
  version: 1.0.0
  pack: node
name: ch-performance-tuner-node
description: "ch-performance-tuner on a Node/TypeScript UI: jsdom, Chromium and Playwright budgets."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-performance-tuner
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-performance-tuner
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
---

# ch-performance-tuner on a Node / TypeScript UI stack {#root}

Preloaded when the project's stacks include `node`.

## Test duration budgets {#budgets}

| Tier | Budget (per file) | Action on Breach |
|------|-------------------|------------------|
| UI unit (jsdom) | 500ms | Check unnecessary re-renders |
| UI browser (Chromium) | 2s (5s for debounce) | Check DOM layout thrash |
| E2E (Playwright) | 30s | Check missing `waitFor`, network stalls |
