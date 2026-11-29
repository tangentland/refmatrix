---
gmd: "0.1"
id: ch-bsd-node
title: "ch-bsd, Node / TypeScript UI stack: what this role does differently here"
tags: [instruction-unit, skill, stack-pack, pack-node, ch-bsd]
metadata:
  node_type: skill
  version: 1.1.0
  pack: node
name: ch-bsd-node
description: "ch-bsd on a Node/TypeScript UI: vi mocks, UI placeholders (rule 4), E2E verification (rule 11)."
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

# ch-bsd on a Node / TypeScript UI stack {#root}

Preloaded when the project's stacks include `node`. Rules 4 and 11 keep their numbers from the
core.

Each check below is rated by the `bsd-pass` table, by consequence; a heading names what to
look for, not its level.

## Rule 3, mock growth: Vitest forms {#mock-forms}

`vi.mock()`, `vi.fn()`, `vi.stubGlobal()` without a `workflow/test_mock_registry.md` entry →
**unregistered mock**.

## 4. Frontend Placeholder Detection {#frontend-placeholder-detection}

Does any new/changed component:
- Render hardcoded arrays or fake IDs
- Show a literal `{field}` interpolation stub pattern (label not resolved from data)
- Display hardcoded counts like "0 items · 0 alerts" instead of queried values
- Have no data-fetching call (`useQuery`/`useMutation` or equivalent) but displays domain data
→ **frontend placeholder**

A frontend renderer that is a stub showing literal `{label}` interpolation is the same finding.

## 11. E2E Test Verification (plan-completion audits) {#e2e-test-verification}

**You are the sole authority for verifying E2E test passage.** Implementing agents do not
self-certify E2E. At every plan-completion audit, BEFORE filing any findings:

1. Run all E2E tests (the exact command and log path come from the project overlay):
   `<project E2E command> 2>&1 | tee <test-output dir>/e2e-audit-{short_hash}.log`
2. Read the log. For each failing test: file a finding.
3. Check the project's functional-test inventory for every surface exercised by the plan. Update
   status: PASS (all tests pass, golden-path artifact exists), FAIL (test fails or relies on
   brittle selectors), PARTIAL (spec exists but incomplete workflow). Recalculate its totals.
4. Any `if (count > 0)` or `if (rows > 0)` conditional assertion in a new/changed spec =
   **vacuous E2E test**.
5. Every new E2E spec attaches a console-error guard and asserts no errors. Missing =
   **unguarded E2E spec**.
6. No E2E spec uses a fixed-data / mock client. Present = **mock client in E2E**.

A plan with failing E2E tests, missing E2E coverage for its stated surfaces, or vacuous
skip-on-empty tests is NOT COMPLETE regardless of what the implementing agent claimed.
