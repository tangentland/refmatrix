---
gmd: "0.1"
id: skill-self-audit
title: "self-audit: the ten questions every builder answers, with evidence, before saying done"
tags: [instruction-unit, skill, self-audit, review]
metadata:
  node_type: skill
  version: 1.1.0
  installed_from: "0.89.1+762289646e4a"
name: self-audit
description: "Answer the ten self-audit questions (SA-1 to SA-10) with evidence in the summary before reporting a change done: real run, wiring, census, bound, busy, guard, loud, handoff, measure, power."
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

The one home of the self-audit questions (census R145 to R152). Every build agent answers them
in its summary, with evidence: a command and its output, a grep list, a test name. "N/A" needs a
reason; an unanswered question blocks the merge. The architect answers the same questions as
risks in the spec, one line each. ch-bsd names, for each BULLSHIT, the question below that
should have caught it. {#lead}

## The questions {#questions}

1. **SA-1 Ran it for real.** Run the changed command or path once, the way a user or hook runs
   it (the real entry point, on a throwaway store or a read-only copy of real data), and paste
   the output. Green tests are not a working command. {#q-real}
2. **SA-2 The test reaches the wiring.** Name the test that goes through the entry point users
   call (CLI, verb, daemon op, hook), not only the helper. A test that patches the function
   under test or the input a guard reads proves nothing about production. {#q-wiring}
3. **SA-3 Census of callers and siblings.** Grep every caller of what you changed, every other
   output of the same data (CLI and MCP, text and JSON, the other branch), every operand of a
   compound gate, and every construction of a resource you guard. List them. If the commit
   names a general cause, the fix covers the whole list or says which items it leaves and why.
   {#q-census}
4. **SA-4 The whole path is bounded.** For a timeout or budget, list every call on the path
   (each RPC, retry, leg, hook) and its bound; a client's default retries multiply its timeout.
   State the worst case, per resource class by name when the stage loops over several
   implementations. {#q-bound}
5. **SA-5 Busy is not absent.** What does the change do when the daemon or worker is busy,
   slow, or down? Try at least busy and down. A failed short ping does not mean it is gone.
   {#q-busy}
6. **SA-6 The guard can fire.** For each new guard or branch, name the real state that makes it
   fire and show the caller can reach that state. The test hands it that state without patching
   the value the guard reads. {#q-guard}
7. **SA-7 Failures are loud.** Force the failure once and paste what the console shows (exit
   code and stderr; a log line alone is not loud). No swallowed error on a memory path. Force
   one failure outside the class your handler names too (bad encoding, a permission error).
   {#q-loud}
8. **SA-8 Nothing handed off on paper.** Anything deferred has an acceptance criterion in the
   task that takes it, or a registry row, linked. A stated rule or count was run, and the run is
   cited. {#q-handoff}
9. **SA-9 The number measures the claim.** For any number a change or report rests on, say what
   it would read if the claim were false; take it on the path users run, under realistic load,
   with its interval and its control. A touch is proximity, not use. {#q-measure}
10. **SA-10 The test can fail for the reason it names.** Show the new test failing at base with
   the E line of its stated reason (not an import or fixture error), plant a must-fail case,
   and size the fixture for the property, not for existence. {#q-power}

## Summary form {#form}

```
## Self-audit
1 real:     <command> -> <output excerpt>
2 wiring:   <test node> enters via <entry point>
3 census:   <grep> -> N sites; covered: ...; left: ... (why)
4 bound:    <calls on the path, each bound>; worst case <s>
5 busy:     busy -> ...; down -> ...
6 guard:    <guard> fires on <state>; reached by <caller>; test <node>
7 loud:     forced <failure> -> exit <n>, stderr "<...>"
8 handoff:  <none> | <item> -> <spec#ac / bug-NNN>
9 measure:  <number> on <path>, <load>, interval <...>, control <...>; false would read <...>
10 power:   <test> fails at base: E "<...>"; must-fail case <...>; fixture sized for <property>
```
