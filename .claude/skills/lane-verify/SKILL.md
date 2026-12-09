---
gmd: "0.1"
id: lane-verify
title: "lane-verify: run a task's own tests in an isolated lane on a committed sha, and read them by E line"
tags: [instruction-unit, skill, lane, verify, tests, local]
metadata:
  node_type: skill
  version: 5.2.0
name: lane-verify
description: "Run tests the way this repo does: an isolated lane slot (scripts/lane-mini.sh or scripts/lane-local.sh) on a committed sha; a task runs its own tests, no importer sweep; only its final run (the sha the lead merges) carries the repo guards the lanes add, those its diff can turn red by their code/process labels (LANE_GUARDS=all every guard: the nightly), every earlier run passes LANE_GUARDS=0; re-run only a test that is wrong, insufficient, broken or regressed; verification is the release's full suite; tallies read from the log, failures compared by E line."
unit:
  kind: skill
  bind:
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
gives the main session `#checklist` at its first test run or lane script; the builder, the runner
and ch-bsd preload the whole skill. Never shipped: it
names this repo's lanes.
{#lead}

## Checklist {#checklist}

1. **An isolated lane, on a committed sha:** `scripts/lane-mini.sh <repo> <ref> <log-name>
   <files...>` (the Mac mini first; busy past 2 min, it falls back to the local lane) or
   `scripts/lane-local.sh ...` (this machine). Each
   slot is its own macOS user; the log lands in `workflow/review-output/<log-name>.log`.
2. **A task runs its own tests, never a branch full suite:** the tests it added or changed
   (for GREEN, RED's and its own), at its committed sha. No importer sweep. Only the final
   run, whose sha the lead merges, takes the repo guards (L608, L609): those whose `code` /
   `process` label its diff touches (`scripts/repo-guards.py`, log line 2); `LANE_GUARDS=all`
   takes all (the nightly). Earlier runs (RED's, mutants) pass `LANE_GUARDS=0`. A test that
   reads the repo's tree carries the labelled mark (`tests/test_repo_guards.py`).
3. **No re-runs:** a test already run is run again only when it is judged wrong, insufficient
   or broken, or a regression appears. A test that fails and needs a code change is re-run after
   the change on the fix surface only: the tests that failed and the tests of the files the change
   touched (L411). **Verification is the release's:** the full suite once on
   merged `master`, failures by E line against the last release; after it, a fix re-runs only
   the tests that failed and its touched files' tests, never a second full suite (L404).
4. **Bounded:** at most 3 runs in flight per clone; a mutant runs on the file of its killing
   test only; a wait has a deadline, inside the turn ([[#foreground]]).
5. **Read the tally from the log,** never from streamed output.
6. **Compare failures by E line** with the last release's full-suite log: "also fails at
   master" means the same error, not the same test name.
7. **Never** `--ignore` or `-k` away a failing group; a known failure is
   `xfail(strict=True, reason="bug-NNN")` with a registry row.

If this call was held, retry it.

## In the background, watched in the turn {#foreground}

Every lane start is a Bash call with `run_in_background: true` (bug-719): a guarded task run
(a final run, L608, L609) takes ~14 min, past the Bash tool's 10-minute cap, and a foreground call killed at the
cap loses its run while the run still counts. Then watch the run inside the turn, never by
ending it: a bounded wait (Monitor, or a Bash loop of under 10 minutes on the run's output,
repeated) until the run ends, then the tally line read from
`workflow/review-output/<log-name>.log`. Claude Code starts no turn for an idle agent's
finished background run: its completion is only queued as a `task-notification`, and the agent
sits idle until someone messages it (bug-487: red-0904fix sat 2 h with its logs on disk).

## Where each run goes {#where}

- `lane-mini.sh`: users `rmxtest1..2` on the mini (`ssh mini`); `rmxtest3` there is the
  latest-versions canary. When both stay busy past `MINI_LANE_WAIT_S` (default 120 s), the run
  falls back to `lane-local.sh` with the same args, and the local log's head line says
  `fallback=mini` (bug-720); a run that names its slots (`MINI_LANE_SLOTS`, the nightly) does
  not fall back.
- `lane-local.sh`: users `rmxtest1..6` on this machine, in the clone's group of
  `scripts/lane-groups.conf`.
- The old single lane (`/usr/bin/lockf` on the lane lock) only for tests that need the dev
  tree's live `.refmatrix/` (the release gate's `devtree` leg among them).
- The release full suite runs on the `rmxtest7` slot, from one direct subagent, one run at a
  time.
- No document states the suite size; collect it with `pytest --collect-only -q`.
