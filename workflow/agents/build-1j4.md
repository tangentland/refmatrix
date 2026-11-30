---
gmd: "0.1"
id: agent-brief-build-1j4
title: "Brief: build-1j4 (ch-builder), POP row 1j part 4: fold the per-round test files and cut the process-only tests, toward a 45-minute full suite"
tags: [agent-brief, process-v2, tests, suite-budget]
metadata:
  node_type: brief
  created: 2026-11-30
---

# build-1j4: fold and cut the suite {#root}

rel: implements -> [[process-v2#testing]]

You are build-1j4, `ch-builder`, effort `high`. The full suite takes ~90 minutes on the full-suite
slot; process v2 sets a 45-minute budget (L386). The user: "we need to cull process only tests to
something rational". Get the suite under budget without losing a test of product behaviour. One
agent, a "change" under v2: no spec, no ch-bsd; the lead reads the diff. {#lead}

## Where {#where}

Clone `/Volumes/littlebig/refmatrix-1j4`, branch `test-fold-cull`, base master `e60d46e8`. Lane
group B, at most 2 runs, never slot 7 until the final measurement (below). Commit in batches by
area; return your report as text.

**Not yours** (build-1j is editing them, or they depend on its lane change): `tests/test_instruction_checks.py`,
`tests/test_instruction_units.py`, `tests/test_test_lanes.py`, `tests/test_repo_guards.py`,
`tests/test_hooks.py`, `tests/test_hooks_reproducible.py`, `tests/test_repo_hooks_in_sync.py`.
They are folded after build-1j merges.

## Read first {#read}

`CLAUDE.md` `#test-discipline` (rules 1-8); `workflow/measurements/test-suite-audit-2026-11-15.md`
(how the suite bloated); `workflow/plans/process-v2.md` `#testing`; the durations at the end of
`workflow/review-output/full-0900.log` (the slowest tests).

## What to do {#do}

1. **Fold** the per-round, per-bug, per-plan and per-task test files (names like `_r<n>`,
   `remedy`, `_red`, `bug<N>`, `plan<N>`, `task<N>`, `t0<N>`: about 115 files, 43k lines) into the
   feature file of the behaviour they test (CLAUDE.md rule 1, 2). Near-identical variants become one
   parametrized test. A test whose assertion another test already makes is removed; the summary
   names the surviving test.
2. **Cut process-only tests**: tests of this repo's own workflow rather than of `src/` behaviour
   (ledgers and registries, the findings ledger, the plan-of-plans, census tests over the suite
   itself, eval-artifact citations, GMD lint over the repo's own docs, which `scripts/lint-gmd.sh`
   already gates). Keep only the ones that guard: the live store (the sandbox refusal and
   live-touch guards), the generated config, the version single source, the declared Python floor,
   and one module-layering census (ADR 0006). Each cut file is listed in the summary with its
   lines and the reason.
3. **Time sinks**: the slowest tests in `full-0900.log` `--durations`; a real wait becomes a
   test-sized budget knob with one test kept at the real default (rule 6).
4. **Never** cut a test of `src/` behaviour to save time without naming the test that still covers
   it. Never `--ignore`, `-k` or skip a group to get green.

## Tests {#tests}

Run the files you touch, at your committed sha, on a lane. At the end, one full-suite run on the
full-suite slot (`LANE_GROUP=FULL scripts/lane-local.sh … tests/`, log `full-1j4`), after the 0.90.1
release run there has finished (`/Users/rmxtest7/lane/logs/full-0901.log` ends with `exit N`): its
wall time and tally against `full-0900.log`, failures compared by E line. That run is the next
release's baseline.

## Hard rules {#rules}

Read-only against every live store (lookups via
`/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` or the read-only MCP tools); no
filesystem search from `/`; tests only on a lane at a committed sha; throwaway stores under a short
`mkdtemp()` root.

## Orient first {#orient}

A memory recall on "test suite audit bloat"; a context lookup on `tests/conftest.py` and
`tests/tiering.py`; a bug-registry search for `test-isolation`; name what you found.

## Report {#report}

Time box 180 minutes (the final full run may land after it; report the run's sha and log name).
Report: branch head; lines and test count before and after; files folded, files cut (each with
reason); the full run's wall time and tally; anything left. A one-page summary
`workflow/implementation_summaries/test-fold-cull.md` with the three self-audit questions.

## Dispatch {#dispatch}

Dispatched 2026-11-30 ~13:50 PST by the lead (`ch-builder`, effort `high`).

## Amendments {#amendments}

None yet.
