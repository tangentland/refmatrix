---
gmd: "0.1"
id: dispatch-red-green
title: "dispatch-red-green: classify the work, then RED and GREEN in separate hands for initial development or a class fix (a small feature's RED by its architect); one agent for a major finding and for the rest; at most 4 rounds per agent"
tags: [instruction-unit, skill, practice-tdd, dispatch, red, green]
metadata:
  node_type: skill
  version: 3.1.0
  installed_from: "0.93.2+3030e52d7d2b"
  practice: tdd
  slot: dispatch
name: dispatch-red-green
description: "Dispatch test-first work: classify it; RED and GREEN in separate hands for a feature's first build and a pattern's class fix; one agent, the area's owner, for a BULLSHIT or GATE finding (its test from ch-bsd's probe, seen failing, then the fix); one agent with no red run for every later bug fix and small change, the lead's brief naming any test and the lead reviewing diff and output; what RED must cover; GREEN runs its own tests."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-builder
  priority: 10
  census: [R057, R067, R068, R069]
  fixtures:
    fire:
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
          agent_type: ch-architect
---

# dispatch-red-green {#root}

The `dispatch` slot of `practice/tdd` (census R057, R067 to R069). The lead reads `#lead` at
its first Agent call of a context (`dispatch-red-green-gate`, packed after `brief`); RED and
GREEN preload the whole skill. {#lead-in}

## For the lead {#lead}

Before dispatching build work:

1. **Classify the work.** A **feature**: functionality a plan defines, with its spec. A
   **change**: anything else small, one area, no new contract. A **bug fix**: one registry row.
   A **bug-fix group**: adjacent rows (one mechanism or area, a handful).
2. **The dividing line.** **RED and GREEN in separate hands** for initial development (a
   feature's first build, with its spec) and a pattern-driven action (a pattern's class fix).
   **A major ch-bsd finding** (BULLSHIT or GATE) is **one agent**, the area's owner: it writes
   the test from ch-bsd's probe, sees it fail, fixes the code and runs it once ([[#finding]]).
   **The efficient path** for every later bug and small change, SKETCHY rows included: one
   agent, **no red run**.
3. **The efficient path:** the registry symptom (or the strict xfail, or the failing log) is the
   seen-failing evidence. Your brief names any test the work needs; the agent writes and fixes
   it, runs it **once** at its committed sha, and reports. You review the diff and the test
   output before the merge. The summary declares `kind: bug fix` or `kind: change`, which is
   what the `seen-failing` check reads.
4. **RED and GREEN:** separate hands, even when the work is urgent (an author's tests only
   model the author's view). RED writes the tests with the spec, each seen failing at a commit
   without the fix: for a spec of about 8 RED rows or fewer its architect, in the spec's run
   (L613); for a larger feature or a class fix a RED agent. GREEN is always its own agent,
   starting only from RED's committed tests and notes. The lead writes no tests. A bug-fix
   group takes RED and GREEN only when it holds a class fix.
5. **At most 4 rounds per agent** (L612; `brief` `#amendments`).

Then retry the call.

## For RED {#red}

RED is a separate RED agent, or, for a spec of about 8 RED rows or fewer, the architect who
writes the spec, in the same run: it commits spec and tests together (L613).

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

## For the one agent on a major finding {#finding}

- Write the test from ch-bsd's probe, through the entry point; commit it alone and see it fail
  for the reason the finding names (its E line).
- Then fix the code, commit, and run the test once at that sha. ch-bsd confirms the fix when it
  touches shared code (the daemon, the store, hooks, the mod); elsewhere the lead's read does.
- The summary quotes the E line and the sha it failed at (no `kind: bug fix` exemption).

## For the one agent (a change or a bug fix) {#efficient}

- There is no red run. Write the test the lead's brief names (and none it does not), make the
  fix, commit, and run that test once at the committed sha. A test already run is run again
  only when it is wrong, insufficient or broken, or a regression appears.
- Your summary declares `kind: bug fix` or `kind: change` on a line of its own, and quotes the
  run's tally and its log name; the lead reviews the diff and the output, and the merge reads
  the kind.
