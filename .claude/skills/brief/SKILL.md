---
gmd: "0.1"
id: brief
title: "brief: what a dispatch brief names before an agent starts"
tags: [instruction-unit, skill, brief, dispatch]
metadata:
  node_type: skill
  version: 2.2.0
  installed_from: "0.90.2+b62c90eccc32"
name: brief
description: "Write an agent brief: a fixed template plus the task's delta, 40 lines or fewer; the kind of work, the clone, branch, base sha, what to read, the artifact, the hard rules, the orient-first step, and every ruling the agent needs."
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
dispatches: the project's fixed template plus the task's delta, 40 lines or fewer. `brief-gate`
delivers the checklist below at the first Agent call of a context.
{#lead}

## Checklist {#checklist}

Before dispatching, the brief names:

1. **The kind of work:** a feature (a plan's functionality, with its spec: RED and GREEN in
   separate hands), a change or a bug fix (one agent, no spec), or a bug-fix group (run as a
   feature).
2. **Where:** the agent's own clone and branch, and the base sha it starts from.
3. **What to read:** the spec or the registry row, the files, and the notes of the agent before
   it.
4. **The artifact:** what it returns, that it returns its report as text, and a one-page
   summary.
5. **The hard rules:** read-only against every live store; no filesystem search from `/`; it
   runs its own tests (and, for GREEN, RED's) on the project's test lane at its committed sha,
   no importer sweep and no re-run of a test already run.
6. **Orient first:** a memory recall on the task, a context lookup on each named file, and a
   bug-registry search on the area, with the findings named in the report.
7. **Every ruling it needs,** sent with the brief, not only written to the plan.
8. **A time box and the run limits,** and that it reports when done or when blocked. The
   limits are one column-0 line in the brief, `limits: tool_calls=N commits=N lane_runs=N
   active_min=N` (any subset; a key left out keeps its class default: build 400 / 30 / 12 /
   180, review 300 / 10 / 6 / 120). Near a limit (80%, or one below a small limit) the agent
   is told once and asks for a raise if it expects to need more: the shas done, what is left,
   the amount and why (L558). At a limit the hook denies every tool but SendMessage and the
   agent reports with the same request; the agent cannot edit its brief. The lead judges whether
   the agent is effective and grants a raise only on a request, as a `limits:` line below
   `## Amendments` that says why.
9. **The agent type and effort by role,** from the project's agent table (its profile or the
   brief overlay): a defined role for every dispatch; never a general-purpose agent where a
   role fits.

The fixed part is the template; write only the delta: the task, its files, its rulings.

If this call was held, retry it.

## Why {#why}

An agent knows only its brief. A missing clone, base sha or rule is the gap it fills with a
guess: a write to a live store, a test run on an uncommitted tree, a ruling it never saw. A long
brief buries the delta the agent needs.
