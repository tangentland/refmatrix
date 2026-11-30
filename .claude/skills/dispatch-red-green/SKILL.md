---
gmd: "0.1"
id: dispatch-red-green
title: "dispatch-red-green: classify the task, then RED and GREEN in separate hands"
tags: [instruction-unit, skill, practice-tdd, dispatch, red, green]
metadata:
  node_type: skill
  version: 1.0.0
  installed_from: "0.89.0+4b0ee891faf0"
  practice: tdd
  slot: dispatch
name: dispatch-red-green
description: "Dispatch test-first work: classify small or large, keep RED and GREEN in separate hands, see every new test fail first for its stated reason, and what RED must cover."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-test-engineer
    - event: SubagentStart
      who: agent:ch-implementer
  priority: 10
  census: [R057, R067, R068, R069]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-implementer
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-architect
---

# dispatch-red-green {#root}

The `dispatch` slot of `practice/tdd` (census R057, R067 to R069). The lead reads `#lead` at
its first Agent call of a context (`dispatch-red-green-gate`, packed after `brief`); RED and
GREEN preload the whole skill. {#lead-in}

## For the lead {#lead}

Before dispatching build work:

1. **Classify the task.** Small: one module, a test-side fix, or a small `src` change on no
   shared path. Large: a shared path (ingest, the store, daemon ops, hook output, the CLI
   contract) or several modules.
2. **Small:** one isolated agent writes the test and the fix and shows the test failing before
   the fix by its E line. No mutations, no ch-bsd pass.
3. **Large:** RED (the test engineer) and GREEN (the implementer) in separate hands, even when
   the work is urgent: an author's tests only model the author's view.
4. **RED first:** GREEN starts only from RED's committed tests and notes, never from its own.

Then retry the call.

## For RED {#red}

- Every new test is seen failing first at base, for the reason it names: its E line, not an
  import or fixture error. A RED test that passes at HEAD is not a RED test.
- Be the second view: at least one test through the entry point users call, one busy or slow
  case on a real test daemon, and one census test over the callers and siblings.
- Hand GREEN a notes file: each test, its acceptance criterion, its E line at the RED sha.

## For GREEN {#green}

- Write production code only; write no tests and edit none of RED's. A test that looks wrong
  is reported to the lead with the reason, not changed.
- Start from RED's branch, re-run its files on your base and compare by E line with its notes
  before you build.
- Done when RED's tests pass on your final sha and the verify set is unregressed.
