---
gmd: "0.1"
id: brief
title: "brief: what a dispatch brief names before an agent starts"
tags: [instruction-unit, skill, brief, dispatch]
metadata:
  node_type: skill
  version: 3.0.0
  installed_from: "0.93.2+4a126f202ebc"
name: brief
description: "Write an agent brief: a fixed template plus the task's delta, as long as the task needs and concise; the kind of work, the clone, branch, base sha, what to read, the artifact, the hard rules, the orient-first step, and every ruling the agent needs; the agent reports once; an amendment is committed once, to the brief in the agent's clone; at most 4 rounds per agent."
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
dispatches: the project's fixed template plus the task's delta, as long as the task needs and
concise, with no line limit. `brief-gate`
delivers the checklist below at the first Agent call of a context.
{#lead}

## Checklist {#checklist}

Before dispatching, the brief names:

1. **The kind of work:** a feature (its spec; RED and GREEN in separate hands), a ch-bsd
   BULLSHIT (one agent, the area's owner: its test from the probe, seen failing, then the fix),
   a change or a bug fix (one agent, no spec), or a bug-fix group (RED and GREEN only for a
   class fix).
2. **Where:** the agent's own clone and branch, and the base sha it starts from.
3. **What to read:** the spec or the registry row, the files, and the notes of the agent before
   it.
4. **The artifact:** what it returns, a one-page summary, and its report, once, as text in its
   final message; SendMessage only to ask or to say it is blocked.
5. **The hard rules:** read-only against every live store; no filesystem search from `/`; it
   runs its own tests (and, for GREEN, RED's) on the project's test lane at its committed sha,
   no importer sweep and no re-run of a test already run.
6. **Orient first:** a memory recall on the task, a context lookup on each named file, and a
   bug-registry search on the area, with the findings named in the report.
7. **Every ruling it needs,** sent with the brief; it asks the lead where its sources are
   silent or disagree.
8. **A time box and the run limits:** one column-0 line, `limits: tool_calls=N active_min=N`,
   both keys stated (never the class default); commits and lane runs have no limit (such a key
   is ignored). A raise is [[#amendments]].
9. **The agent type and effort by role,** from the project's agent table (its profile or the
   brief overlay); never a general-purpose agent where a role fits.

10. **At most 4 rounds** per agent, and each amendment committed once, to the brief in its
    clone ([[#amendments]]).

The fixed part is the template; write only the delta: the task, its files, its rulings.

If this call was held, retry it.

## Amendments, raises and rounds {#amendments}

- **An amendment is committed once** (L610), to the brief in the agent's clone, under
  `## Amendments`: the agent's hooks read it there, and master gets it with the merge.
- **A raise.** Near a limit the agent is told once and asks for a raise it expects to need: the
  shas done, what is left, the amount and why. At a limit the hook denies all but SendMessage
  and the agent reports with that request; it cannot edit its brief. The lead judges whether it
  is effective and grants a raise only on a request: a `limits:` line below `## Amendments`
  saying why.
- **At most 4 rounds** (L612). The dispatch is round 1; each amendment or message that gives the
  agent new work is one more. A limits raise, a correction or a ruling on its current work is no
  round. Count the rounds in `## Amendments` before every new assignment: past round 4 the work
  goes to a fresh agent of the same type, briefed from the old brief's lineage and its summary.

{#amendments-body}

## Why {#why}

An agent knows only its brief. A missing clone, base sha or rule is the gap it fills with a
guess: a write to a live store, a test run on an uncommitted tree, a ruling it never saw. A brief
cut to a line count drops what the agent needs the same way; padding and restated context
bury the delta, so it stays concise.
