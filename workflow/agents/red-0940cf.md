---
gmd: "0.1"
id: agent-brief-red-0940cf
title: "Brief: red-0940cf (ch-builder, RED of class fix 0940-CF1): task runs run the repo guards"
tags: [agent-brief, red, 0.94.0, class-fix]
metadata:
  node_type: brief
  created: 2026-12-08
---

# red-0940cf: RED of 0940-CF1 {#root}

rel: implements -> [[plan-of-plans#queue]]

You are red-0940cf, `ch-builder`. **Kind of work: RED of a pattern's class fix** (0940-CF1,
L608): you write the must-fail tests and see each fail at your sha; a GREEN agent changes the
lane scripts and texts later and never changes your tests. Named teammates get no preloaded
skills (bug-642): read `.claude/skills/dispatch-red-green/SKILL.md`, `self-audit`, `lane-verify`
and `ch-builder-local` first. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-red-0940cf`, branch `red-0940cf`, base master (this brief's
commit). Use `scripts/lane-local.sh` for `tests/test_test_lanes.py` (it drives lane-local with a fake
sudo), else `lane-mini.sh`; never slot 7.

## Read {#read}

- L608 (`workflow/ledgers/rulings.md`), the PATTERN file
  `workflow/bullshit/2026-12-08-pattern-merge-turns-an-unrun-test-red.md` and its
  `#class-fix`.
- `scripts/lane-local.sh` and `scripts/lane-mini.sh` (their `LANE_GUARDS` blocks, log line 2),
  `tests/test_test_lanes.py` (the fake-sudo harness `run(..., guards=)`), and how a
  `repo_guard`-marked test is selected.

## The tests {#tests}

Extend `tests/test_test_lanes.py` (no new file), through `scripts/lane-local.sh` with the fake sudo:

- A task run with `LANE_GUARDS` unset runs the repo guards: log line 2 names a non-zero guard
  count, and a planted `repo_guard` test that fails makes the run fail, naming it. Seen failing
  at your sha (today a task run adds 0 guards).
- `LANE_GUARDS=0` is the one opt-out: no guards, and log line 2 says the run opted out. Seen
  failing at your sha if today's line does not say so.
- `scripts/lane-mini.sh` makes the same default (it cannot run here): a guard on the stated rule
  that reads both scripts' `LANE_GUARDS` default, with a planted must-fail copy that keeps the
  old opt-in (CLAUDE.md `#test-discipline` rule 5).

## Artifact {#artifact}

Branch commits (tests only); `workflow/implementation_summaries/red-0940cf.md`: each test, its E
line at your sha (`<file>::<test>[<case>] E <line>`), the log name. Report by SendMessage.

## Hard rules {#hard-rules}

- Read-only against every live store; no filesystem search from `/`; never export
  `REFMATRIX_ROOT`; tests and fixtures only; never the real `sudo` (the harness asserts it).
- Run `tests/test_test_lanes.py` once on a lane at your committed sha; no importer sweep.
- Token-conservative: tallies on screen, full logs to files, targeted reads, memory recall at
  `--k 5`, no subagents, the report written once. Poll anything you run in the background inside
  your turn (bug-487).
- **Orient first:** a recall on lanes and repo guards (`--k 5`); `scripts/rmx-master context` on
  `lane-local.sh`; name what you found.
- **Ask (L562)** where the ruling is silent. **Time box:** as the limits say. Near a limit, ask
  the lead with the shas done, what is left, the amount and why.

limits: tool_calls=200 commits=6 lane_runs=3 active_min=120

## Amendments {#amendments}
