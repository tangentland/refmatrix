---
gmd: "0.1"
id: lane-verify
title: "lane-verify: run a task's own tests in an isolated lane on a committed sha, and read them by E line"
tags: [instruction-unit, skill, lane, verify, tests, local]
metadata:
  node_type: skill
  version: 2.0.0
name: lane-verify
description: "Run tests the way this repo does: an isolated lane slot (scripts/lane-mini.sh or scripts/lane-local.sh) on a committed sha; a task runs its own tests, no importer sweep and no repo guards (LANE_GUARDS=1 opts in); re-run only a test that is wrong, insufficient, broken or regressed; verification is the release's full suite; tallies read from the log, failures compared by E line."
unit:
  kind: skill
  bind:
    - event: SubagentStart
      who: agent:ch-test-engineer
    - event: SubagentStart
      who: agent:ch-implementer
    - event: SubagentStart
      who: agent:ch-bsd
    - event: SubagentStart
      who: agent:ch-builder
    - event: SubagentStart
      who: agent:ch-runner
  priority: 10
  census: [R059, R060, R061, R062, R194]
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
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-runner
    pass:
      - envelope:
          hook_event_name: SubagentStart
          session_id: fixture-session
          agent_id: fixture-agent
          agent_type: ch-architect
---

# lane-verify {#root}

The one home of how this repo runs tests (census R059 to R062, R194; C14). `lane-verify-gate`
gives the main session `#checklist` at its first test run or lane script; the test engineer,
the implementer, the builder, the runner and ch-bsd preload the whole skill. Never shipped: it
names this repo's lanes.
{#lead}

## Checklist {#checklist}

1. **An isolated lane, on a committed sha:** `scripts/lane-mini.sh <repo> <ref> <log-name>
   <files...>` (the Mac mini, preferred) or `scripts/lane-local.sh ...` (this machine). Each
   slot is its own macOS user; the log lands in `workflow/review-output/<log-name>.log`.
2. **A task runs its own tests, never a branch full suite:** the tests it added or changed
   (for GREEN, RED's and its own), at its committed sha. No importer sweep. The lanes add no
   repo guard to a task run (log line 2: `repo guards added: 0 (a task run: LANE_GUARDS=1 adds
   them)`); `LANE_GUARDS=1` opts in, for a release's verify-set run, and then every test marked
   `repo_guard` joins a run that names a whole test file (`scripts/repo-guards.py`). A new test
   that lists the repo's tree, or reads a file of it outside `src/` and code, still carries the
   mark; `tests/test_repo_guards.py` fails one that does not.
3. **No re-runs:** a test already run is run again only when it is judged wrong, insufficient
   or broken, or a regression appears. **Verification is the release's:** the full suite once on
   merged `master`, failures by E line against the last release.
4. **Bounded:** at most 3 runs in flight per clone; a mutant runs on the file of its killing
   test only; a wait has a deadline.
5. **Read the tally from the log,** never from streamed output.
6. **Compare failures by E line** with the last release's full-suite log: "also fails at
   master" means the same error, not the same test name.
7. **Never** `--ignore` or `-k` away a failing group; a known failure is
   `xfail(strict=True, reason="bug-NNN")` with a registry row.

If this call was held, retry it.

## Where each run goes {#where}

- `lane-mini.sh`: users `rmxtest1..2` on the mini (`ssh mini`); `rmxtest3` there is the
  latest-versions canary.
- `lane-local.sh`: users `rmxtest1..6` on this machine, in the clone's group of
  `scripts/lane-groups.conf`.
- The old single lane (`/usr/bin/lockf` on the lane lock) only for tests that need the dev
  tree's live `.refmatrix/` (the release gate's `devtree` leg among them).
- The release full suite runs on the `rmxtest7` slot, from one direct subagent, one run at a
  time.
- No document states the suite size; collect it with `pytest --collect-only -q`.
