---
gmd: "0.1"
id: dispatch-red-green
title: "dispatch-red-green: classify the work, then RED and GREEN in separate hands for a feature or a bug-fix group"
tags: [instruction-unit, skill, practice-tdd, dispatch, red, green]
metadata:
  node_type: skill
  version: 2.0.1
  installed_from: "0.90.1+a4cb64372e75"
  practice: tdd
  slot: dispatch
name: dispatch-red-green
description: "Dispatch test-first work: classify it as a feature, change, bug fix or bug-fix group; RED and GREEN in separate hands for a feature or a group, one agent otherwise; every new test seen failing first for its stated reason; what RED must cover; GREEN runs its own tests."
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

1. **Classify the work.** A **feature**: functionality a plan defines, with a one-page spec. A
   **change**: anything else small, one area, no new contract. A **bug fix**: one registry row.
   A **bug-fix group**: adjacent rows (one mechanism or area, a handful) whose fix needs review.
2. **A change or a bug fix:** one agent writes the test (when behaviour changes, or the bug
   needs one) and the fix, and shows the test failing before the fix by its E line. No spec,
   no mutations, no review pass. A bug fix that needs a review is the signal to group it.
3. **A feature or a group:** the RED agent writes the tests with the spec, then the GREEN
   agent makes them pass: two agents, in separate hands, even when the work is urgent (an
   author's tests only model the author's view). Which agent type fills each role is per the
   project's agent table.
4. **RED first:** GREEN starts only from RED's committed tests and notes, never from its own.

Then retry the call.

## For RED {#red}

- Every new test is seen failing first at base, for the reason it names: its E line, not an
  import or fixture error. A RED test that passes at HEAD is not a RED test.
- Be the second view: at least one test through the entry point users call, one busy or slow
  case on a real test daemon, and one census test over the callers and siblings.
- Hand GREEN a notes file: each test, its acceptance criterion, its E line at the RED sha.

## For GREEN {#green}

- Write the production code, and a test of your own only where RED's leave a gap; edit none
  of RED's. A test that looks wrong is reported to the lead with the reason, not changed.
- Start from RED's branch and its notes; RED's run is not repeated unless a test looks wrong,
  insufficient or broken.
- Before you report done, run RED's tests and any you added at your committed sha. Nothing
  else: verification is the release's full suite. Your summary's "spec issues:" line names an
  ambiguous, wrong or untestable acceptance criterion and how it was resolved, or says none.
