---
gmd: "0.1"
id: brief
title: "brief: what a dispatch brief names before an agent starts"
tags: [instruction-unit, skill, brief, dispatch]
metadata:
  node_type: skill
  version: 3.2.1
  installed_from: "0.93.2+b88178704df2"
name: brief
description: "Write an agent brief: a fixed template plus the task's delta, as long as the task needs and concise; the kind of work, the clone, branch, base sha, what to read, the artifact, the hard rules, the orient-first step, and every ruling the agent needs."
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

1. **The kind of work:** a feature (a plan's functionality, with its spec: RED and GREEN in
   separate hands; at about 8 RED rows or fewer the architect writes RED with the spec), a
   ch-bsd finding (one agent), a change or a bug fix (one agent, no spec), or a bug-fix group
   (run as a feature).
2. **Where:** the agent's own clone and branch, and the base sha it starts from; amendments go
   to the clone only.
3. **What to read:** the spec or the registry row, the files, and the notes of the agent before
   it.
4. **The artifact:** what it returns, its report once, as its final text, and a one-page
   summary.
5. **The hard rules:** read-only against every live store; no filesystem search from `/`; it
   runs its own tests (and, for GREEN, RED's) on the project's test lane at its committed sha,
   no importer sweep, no re-run.
6. **Orient first:** a memory recall, a context lookup per named file, and a registry search
   on the area, named in the report.
7. **Every ruling it needs,** sent with the brief; it asks the lead where its sources are
   silent or disagree.
8. **A time box and the run limits:** one column-0 line, `limits: tool_calls=N active_min=N`,
   both keys stated (never the class default); commits and lane runs have no limit (such a key
   is ignored). A raise is [[#amendments]]'s.
9. **The agent type and effort by role,** from the project's agent table (its profile or the
   brief overlay); never a general-purpose agent where a role fits.
10. **At most 4 rounds** per agent, each amendment labelled ([[#amendments]]).

The fixed part is the template; write only the delta: the task, its files, its rulings.

If this call was held, retry it.

## Amendments, raises and rounds {#amendments}

- **Where:** an amendment is committed once, to the brief in the agent's clone, under
  `## Amendments`; master gets it with the merge.
- **The label decides the round.** Every amendment is one entry, a column-0 list line below
  `## Amendments`, outside a code fence. Work for the agent is `- **A<n> …` (A1, A2, …) and
  counts as a round; the dispatch is round 1. Any other entry uses one of three labels and is no
  round: `- **Raise …` (a limits raise), `- **Ruling …` (a ruling on its current work, an
  answer to its question included) and `- **Correction …`. Count the `A<n>` entries before
  every new assignment: past round 4 the work goes to a fresh agent of the same type, briefed
  from the old brief's lineage and its summary. The limits hook counts the same entries, and
  reads a raise, in the brief at the path the dispatch names: a relative path is read from the
  project root, which holds no clone amendment until the merge, so the dispatch names the
  clone's brief by its absolute path. At a 5th round it denies every tool but SendMessage; no
  `limits:` line lifts it.
- **A raise.** Near a limit the agent is told once and asks for a raise it expects to need: the
  shas done, what is left, the amount and why. At a limit the hook denies all but SendMessage
  and the agent reports with that request; it cannot edit its brief. The lead judges whether it
  is effective and grants a raise only on a request: a `Raise` amendment saying why, with its
  `limits:` line at column 0.

{#amendments-body}

## Why {#why}

An agent knows only its brief. A missing clone, base sha or rule is the gap it fills with a
guess: a write to a live store, a test run on an uncommitted tree, a ruling it never saw. A brief
cut to a line count drops what the agent needs the same way; padding and restated context
bury the delta, so it stays concise.
