---
gmd: "0.1"
id: brief
title: "brief: what a dispatch brief names before an agent starts"
tags: [instruction-unit, skill, brief, dispatch]
metadata:
  node_type: skill
  version: 1.1.0
name: brief
description: "Write an agent brief: the clone, branch, base sha, what to read, the artifact, the hard rules, the orient-first step, and every ruling the agent needs."
unit:
  kind: skill
  bind:
    - event: PreToolUse
      tool: Agent
      prefilter: 'Agent'
      who: main
  priority: 10
  census: [R136]
  fixtures:
    fire:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Implement the task.", subagent_type: ch-implementer}
    pass:
      - envelope:
          hook_event_name: PreToolUse
          session_id: fixture-session
          agent_id: a999
          agent_type: ch-implementer
          tool_name: Agent
          tool_input: {description: "fixture", prompt: "Implement the task.", subagent_type: ch-implementer}
---

# brief {#root}

The one home of the brief rule (census R136). The lead writes a brief for every agent it
dispatches; `brief-gate` delivers the checklist below at the first Agent call of a context.
{#lead}

## Checklist {#checklist}

Before dispatching, the brief names:

1. **Where:** the agent's own clone and branch, and the base sha it starts from.
2. **What to read:** the spec or task, the files, and the notes of the agent before it.
3. **The artifact:** what it returns, and that it returns its report as text.
4. **The hard rules:** read-only against every live store; no filesystem search from `/`; tests
   only as the project's test lane says, on a committed sha; the verify set carries the
   repo-wide guards.
5. **Orient first:** a memory recall on the task, a context lookup on each named file, and a
   bug-registry search on the area, with the findings named in the report.
6. **Every ruling it needs,** sent with the brief, not only written to the plan.
7. **A time box,** and that it reports when done or when blocked.
8. **The agent type and effort by role (L362):** ch-bsd `xhigh`; `ch-builder` `xhigh` for
   `src/` code, with effort `high` passed on the call for text, unit data and mechanical edits;
   ch-architect on Fable, `high`; `ch-runner` `medium`; a read-only lookup `low` to `medium`.
   Never `general-purpose` for rmx work.

If this call was held, retry it.

## Why {#why}

An agent knows only its brief. A missing clone, base sha or rule is the gap it fills with a
guess: a write to a live store, a test run on an uncommitted tree, a ruling it never saw.
