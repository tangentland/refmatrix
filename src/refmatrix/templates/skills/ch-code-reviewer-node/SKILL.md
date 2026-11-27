---
gmd: "0.1"
id: ch-code-reviewer-node
title: "ch-code-reviewer, Node / TypeScript UI stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-node, ch-code-reviewer]
metadata:
  node_type: skill
  version: 1.0.0
  pack: node
name: ch-code-reviewer-node
description: "ch-code-reviewer on a Node/TypeScript UI: TypeScript, React and E2E review rules."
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

# ch-code-reviewer on a Node / TypeScript UI stack {#root}

Preloaded when the project's stacks include `node`.

## TypeScript (frontend) standards {#typescript}

| Rule | Standard |
|------|----------|
| **Formatting** | Prettier defaults |
| **Components** | Functional components with hooks, no class components |
| **Type safety** | Strict TypeScript, no `any` without justification |
| **Testing** | Browser-mode integration tests for navigable surfaces and golden-path workflows; Vitest (JSDOM) for pure-logic unit only |

- [ ] React components: no unnecessary re-renders, proper memoization for expensive renders
- [ ] Type hints complete (TypeScript: no `any`)

## Anti-patterns {#anti-patterns}

| Severity | Pattern | Why | Fix |
|----------|---------|-----|-----|
| High | `page.evaluate()` in E2E tests | Bypasses real UI | Use locators |
| Medium | `any` type in TypeScript | Type safety | Define proper type |
