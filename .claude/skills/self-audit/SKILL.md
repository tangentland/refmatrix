---
gmd: "0.1"
id: skill-self-audit
title: "self-audit: the three questions every builder answers, with evidence, before saying done"
tags: [instruction-unit, skill, self-audit, review]
metadata:
  node_type: skill
  version: 2.0.0
  installed_from: "0.90.1+19521b640b45"
name: self-audit
description: "Answer the three self-audit questions with evidence in the summary before reporting done: SA-1 ran it for real, SA-10 the test fails for the reason it names, SA-8 nothing handed off on paper."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-implementer
    - event: SubagentStart
      who: agent:ch-test-engineer
    - event: SubagentStart
      who: agent:ch-architect
    - event: SubagentStart
      who: agent:ch-bsd
    - event: SubagentStart
      who: agent:ch-builder
  priority: 10
  census: [R145, R146, R147, R148, R149, R150, R151, R152]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-implementer
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-architect
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-bsd
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-builder
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-doc-writer
---

# self-audit {#root}

The one home of the self-audit questions (census R145 to R152). Every build agent answers the
three below in its one-page summary, with evidence: a command and its output, a test name and
its E line, a link. "N/A" needs a reason. ch-bsd names, for each BULLSHIT, the question that
should have caught it. {#lead}

## The questions {#questions}

Three questions, each keeping its id. SA-2 to SA-7 and SA-9 (the wiring, the census, the bound,
busy is not absent, the guard can fire, failures are loud, the number measures the claim) left
the summary; ch-bsd still names them as the classes of its findings, and their ids are not
reused.

1. **SA-1 Ran it for real.** Run the changed command or path once, the way a user or hook runs
   it (the real entry point, on a throwaway store or a read-only copy of real data), and paste
   the output. Green tests are not a working command. {#q-real}
2. **SA-10 The test fails for the reason it names.** Show each new test failing before the fix,
   at a commit that holds the test and not the fix, with the E line of its stated reason (not an
   import or fixture error). {#q-power}
3. **SA-8 Nothing handed off on paper.** Anything deferred is a registry row, or an acceptance
   criterion in the task that takes it, linked. A stated rule or count was run, and the run is
   cited. {#q-handoff}

## Summary form {#form}

```
## Self-audit
SA-1 real:     <command> -> <output excerpt>
SA-10 power:   <file>::<test> fails at <sha>: E <error>
SA-8 handoff:  <none> | <item> -> <bug-NNN / spec#ac>
```
