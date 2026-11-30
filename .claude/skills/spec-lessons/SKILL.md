---
gmd: "0.1"
id: skill-spec-lessons
title: "spec-lessons: the general lessons from earlier specs, preloaded by the architect"
tags: [instruction-unit, skill, spec-lessons, specs, local]
metadata:
  node_type: skill
  version: 1.0.0
name: spec-lessons
description: "Before writing a spec: the general lessons from earlier specs (each 'a spec that does X -> write Y'), and where the lessons for your spec's subjects are."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-architect
  priority: 10
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-architect
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-implementer
---

# spec-lessons {#root}

rel: derives-from -> [[spec-lessons#general]]

What earlier specs got wrong, folded by the lead at each release from GREEN's `spec issues:`
lines, the release ch-bsd findings whose cause is a spec, and `spec-gap:` bug rows
(`process-v2#spec-feedback`). Never shipped: it is this repo's history. The general lessons are
below, copied from `workflow/spec-lessons.md` `#general` (a test keeps the two equal).
{#lead}

## Your subjects {#subjects}

Your brief names your spec's subjects (the code areas of its files). Before you write, read
`workflow/spec-lessons.md` `#subject-<area>` for each: `memory`, `instructions` (instructions
and composition), `store-daemon`, `cli`, `lanes-tests`, `retrieval`. Name the lessons that apply
in the spec's risks.

## General {#general}

- **A spec written below a plan's feature level** (a mechanism for one review finding, a check
  for one breach) → specify at the feature level only, and choose the smallest mechanism that
  closes the gap; a smaller fix is a change or a bug fix, with no spec. Seen 1; example
  [[agent-brief-spec-1g]] (POP row 1g, dropped by L386 for the lead's merge read). {#g-level}
