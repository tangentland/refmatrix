---
gmd: "0.1"
id: mutation-loop
title: "mutation-loop: mutate the src change one site at a time; each mutant must fail a test"
tags: [instruction-unit, skill, practice-tdd, mutation, proof]
metadata:
  node_type: skill
  version: 1.0.0
  installed_from: "0.89.0+7ceb4636af59"
  practice: tdd
  slot: proof
name: mutation-loop
description: "Run a mutation pass: commit first, mutate only the src change one site at a time, run the targeted test with a bound, each mutant must FAIL (not hang), restore with git checkout in its own command, clear compiled caches after the batch."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-test-engineer
  priority: 10
  census: [R064, R066]
  fixtures:
    fire:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-test-engineer
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-implementer
---

# mutation-loop {#root}

The `proof` slot of `practice/tdd` (census R064, R066). `mutation-loop-gate` delivers
`#checklist` at the first in-place edit (`sed -i`, `perl -pi`) of a file outside the test
paths, in any context. {#lead}

## Checklist {#checklist}

Before an in-place edit of a tracked file:

1. **Commit first.** The commit holds the fix and the tests; the restore is `git checkout`.
   Check the source is clean before mutating and that the fix is back after each restore.
2. **Only the `src` change,** one mutation at a time, each its own commit or patch.
3. **Run the file that holds the named killing test,** not the whole verify set, under a
   timeout: a mutant must FAIL a test, never hang it. A mutant that survives its file is
   re-run once on the full verify set before it is reported as a survivor.
4. **Restore in its own command** (`git checkout -- <file>`), never chained after the run, and
   show the tree is clean.
5. **Clear compiled caches** (for example `__pycache__`) after each batch: a same-length edit
   leaves a stale cache that shadows the source.
6. **Log every mutant** (file, mutation, killing test, log name) in the mutation table.

Then retry the call.
