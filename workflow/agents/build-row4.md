---
gmd: "0.1"
id: agent-brief-build-row4
title: "Brief: build-row4, POP row 4 build half: 29.4d's FULL runner mode, 23.0's rows, and T0.7's AC-7.1 / AC-7.2 / R7.8 (small path)"
tags: [agent-brief, plan-29, task-29.4, task-t0, row-4, lanes, runner]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-row4: 29.4d and T0.7's build half {#root}

rel: implements -> [[task-29.4-suite-health#r9]]
rel: implements -> [[task-t0-suite-trust-sweep#t0-7]]
rel: depends-on -> [[spec-alignment-2026-11-26#row-4]]

POP row 4 is stage 5: T0.7 + 29.4d, on one branch. Your branch builds everything that must
exist before the clean run:

- 29.4d's `FULL` runner mode in `scripts/lane-local.sh`;
- 23.0's two deferral rows and its amends line;
- T0.7's two test-side items (AC-7.1's mutation record and AC-7.2's wording test);
- R7.8's deferral-registry edits.

The clean run itself (R7.4's two legs at one sha, AC-7.3 to AC-7.5) is the lead's. It needs the
first `master` sha after a deploy and install window with no generator diff (row-4 ruling 4),
so it runs after this branch merges and 0.88.x deploys.

Nothing here touches `src/`: R7.2 gets its test with no `daemon.py` edit (row-4 ruling 3). So
this is the small path: one agent writes test and fix, test first, each test seen failing
first. `lane-local.sh` is a gate script, so its change is mutated as `src/` is (Q74 = a, L244).
{#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-build-row4`, branch `task-row4-t07-294d`, base `be32c1f3`
  (master). It is registered in `scripts/lane-groups.conf` as group B.
- Commit on that branch only. Never write in the dev tree, in another clone, or in any slot
  account's home.
- To merge master in, use `scripts/merge-master.sh /Volumes/littlebig/refmatrix-build-row4
  origin/master` after `git fetch origin` (V1, L337 (4)).

{#where-body}

## Read first {#read}

- `workflow/plans/plan-29-code-quality-tasks/task-29.4-suite-health.md`:
  - `#r9` (items 1-3; item 3 is the `FULL` runner mode, its exact behaviour and its proof);
  - `#r10`;
  - `#ac-7`;
  - the stage table row 5.
- `workflow/plans/task-t0-suite-trust-sweep.md`:
  - `#t0-7` whole: `#t0-7-lead`, `#r7-1` to `#r7-8`, `#ac-7-1`, `#ac-7-2`;
  - `#r7-4`, for the paths leg S's status record covers;
  - `#amend-7` and `#amend-8`.
- `workflow/measurements/spec-alignment-2026-11-26.md` `#row-4`: the findings and the lead's
  five rulings.
- `scripts/lane-local.sh`, `scripts/ptest.sh`, `scripts/ptest.py` (the run directory, `--name`,
  `--tier`), `tests/test_test_lanes.py`, and `workflow/test_mock_registry.md` (the fake `tart`
  row is the model for a fake `sudo`).
- `tests/test_rerank_budget_real_clients.py` (the R7.1 tests at `:1073` and `:1108`), and
  `daemon.py`'s writer-branch warning (`_read_with_fallback`, about `:5177`).
- `workflow/deferral_registry.md` (the six rows R7.8 names, found by title), and
  `workflow/plans/plan-23-bounded-write-harness-tasks/task-23.0-test-sandbox.md` `#r3`.
- `workflow/ORCHESTRATION.md` `#full-suite`.

{#read-body}

## Rulings you need {#rulings}

The row-4 rulings (L-row in [[spec-alignment-2026-11-26#row-4-rulings]]):

1. 29.4d builds the `FULL` runner mode: `LANE_RUNNER=ptest`, accepted only with
   `LANE_GROUP=FULL`. In it, `lane-local.sh`:
   - runs `scripts/ptest.sh --name <log-name> …`;
   - copies the run directory back;
   - records the worktree's `git status --porcelain` as `worktree-status.txt`, whose first line
     names the sha and says the status was taken;
   - exits with the runner's code.

   A failed copy or status is `DID NOT COMPLETE` with a non-zero exit. Without `LANE_RUNNER`,
   nothing changes. With group A or B, `LANE_RUNNER` is refused.
2. One run serves R7.4's leg S, R7.5's runner half and the first timing run. That run is the
   lead's, not yours.
3. R7.2 gets the wording test with no `daemon.py` edit. Reach the writer branch with a real
   state (a partition created inside the snapshot debounce), never by patching
   `_read_with_fallback`. M7.2 (drop one cause from the message) is its seen-failing record.
4. Row 4's clean-run sha is the first `master` sha after a deploy and install window with no
   generator diff.
5. The POP's "closes plans 6, 7, 8 and 15" drops plan-6 (closed at `9848fb4a`).

Q98 = a: D15's load band (≤ 8.0) for the three timing runs stays, and it is the lead's concern
at the clean run. AC-7.1: L6 and L1 each run once at your base, and the summary records each
kill. A surviving mutant is raised to the lead; it reopens R7.1.

{#rulings-body}

## Hard rules {#hard-rules}

- Read-only against every live refmatrix store. These are forbidden from any shell: `rmx sync`,
  `ingest`, `ingest-gmd`, `memory add|forget`, `daemon …`, `hub …`. For lookups, use
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master <verb> …` (read verbs only) or the
  read-only refmatrix MCP tools. Never export `REFMATRIX_ROOT`.
- Never run `find /` or search from the filesystem root. Scope every search to the clone.
- Run tests only on a committed sha, mini lane first:
  `scripts/lane-mini.sh /Volumes/littlebig/refmatrix-build-row4 <sha> <log-name> --timeout=900
  <files…>`. Fall back to `scripts/lane-local.sh` (group B) only on "DID NOT RUN". Keep at most
  2 runs in flight, and run only on AC power.
- **Never use slot 7 (`rmxtest7`) or `LANE_GROUP=FULL` for a real run.** That slot runs the
  lead's release suite. Your `FULL`-mode proof is the subprocess test with a fake `sudo`
  (`#r9` item 3), registered in `workflow/test_mock_registry.md`.
- **The running lane script:** your edit lives in your clone only. Never edit the dev tree's
  `scripts/lane-local.sh`. Bash reads a running script as it goes; the merge replaces the file
  atomically.
- The verify set:
  - `tests/test_test_lanes.py`;
  - `tests/test_rerank_budget_real_clients.py`;
  - every test that runs `lane-local.sh` or imports `ptest.py` (`tests/test_ptest_runner.py`
    among them);
  - the nine repo guards (`test_tmp_root_census`, `test_suite_discipline`,
    `test_docs_generated`, `test_mock_registry_coverage`, `test_deferrals_clean`,
    `test_wallclock_census`, `test_budget_outcome_census`, `test_verb_parity`,
    `test_bug212_r4_red`).

  `test_deferrals_clean` must pass after your R7.8 and 23.0 rows.
- Run mutations as the `mutation-loop` skill says, on the `lane-local.sh` change and for M7.2,
  L6 and L1:
  - commit before mutating;
  - change one site at a time;
  - each mutant must FAIL its named test, not hang;
  - restore with `git checkout` in its own command;
  - clear `__pycache__` after the batch.
- Follow the test discipline in CLAUDE.md `#test-discipline`: extend `test_test_lanes.py`, never
  a new per-round file, and no real waits.

{#hard-rules-body}

## Orient first {#orient}

Before you write code, run these, and name what you found in the report:
- `rmx-master memory recall "full suite slot runner run directory worktree status"`;
- `rmx-master context` on `lane-local.sh`, `make_run_dir`, `_read_with_fallback`;
- a `workflow/bug_registry.md` search on the family (`test-isolation`) and on "lane", "slot",
  "run directory", "bug-297".

{#orient-body}

## Artifact and report {#artifact}

- **Commits on the branch:**
  1. the tests, each seen failing at base for its stated reason (quote the E line);
  2. the `FULL` runner mode;
  3. the fake-`sudo` registry row;
  4. 23.0's amends line and the two deferral rows (`#r9` items 1-2);
  5. R7.8's six owner edits;
  6. `workflow/implementation_summaries/task-row4-t07-294d.md`.
- **The summary holds:**
  - AC-7.1's two kills (sha, test, E line);
  - AC-7.2's test with M7.2's red run;
  - each `lane-local.sh` mutant and its killing test;
  - the verify tallies;
  - the exact commands the lead runs for leg S (`LANE_GROUP=FULL LANE_RUNNER=ptest
    scripts/lane-local.sh … --tier all`) and for leg D (the dev tree, under the `lockf` lane:
    `--tier devtree`, then `test_search_hooks.py` and `test_brief_real_daemon.py`);
  - the self-audit answers (the `self-audit` skill).
- **Bug rows:** you may log a flake or an incidental defect as bug-365 or bug-366 (L337 (6)).
- **Return your report as text.** It names the final head sha, the tallies, every E line that
  differs from base, and anything you could not do. Do not merge to master; the lead does.
- **Box: 120 minutes.** Report when done, or SendMessage the lead (`main`) as soon as you are
  blocked.

{#artifact-body}
