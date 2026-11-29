---
gmd: "0.1"
id: impl-task-row4-t07-294d
title: "POP row 4, build half: 29.4d's FULL runner mode, 23.0's open ends, T0.7's AC-7.1 / AC-7.2 / R7.8"
tags: [implementation-summary, plan-29, task-29.4, task-t0, row-4, lanes, runner]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-29
---

# Row 4, build half: the FULL runner mode and T0.7's test-side items {#root}

rel: implements -> [[task-29.4-suite-health#r9]]
rel: implements -> [[task-t0-suite-trust-sweep#ac-7-1]]
rel: implements -> [[task-t0-suite-trust-sweep#ac-7-2]]
rel: implements -> [[task-t0-suite-trust-sweep#r7-8]]
rel: depends-on -> [[spec-alignment-2026-11-26#row-4-rulings]]

Brief `workflow/agents/build-row4.md` (`e58123ac`, after this branch's base). Branch
`task-row4-t07-294d` in `/Volumes/littlebig/refmatrix-build-row4`, base `be32c1f3`. Small
path: no `src/` file changed (`git diff --stat be32c1f3 HEAD -- src/` is empty). The clean run
(R7.4's legs S and D, AC-7.3 to AC-7.5's runs) is the lead's: its commands are in [[#lead-runs]].
{#lead}

## Commits {#commits}

| # | sha | what |
|---|---|---|
| 1 | `0fe0b16a` | the tests: 13 new cases in `tests/test_test_lanes.py` (29.4d) and one in `tests/test_rerank_budget_real_clients.py` (AC-7.2) |
| 2 | `70dc5e74` | `scripts/lane-local.sh`: the `FULL` runner mode |
| 3 | `86eb8ae2` | `workflow/test_mock_registry.md`: the fake `sudo` row |
| 4 | `9d1ad72c` | 23.0's amendment (R3's bug-230 read allow, AC-7, AC-8), its status line, and the two deferral rows (`#r9` items 1-2, AC-13) |
| 5 | `93bf7968` | R7.8's six owner edits in `workflow/deferral_registry.md` (AC-7.5) |
| 6 | this file | the summary |

{#commits-table}

## Orient {#orient}

- `rmx-master memory recall "full suite slot runner run directory worktree status"`: ten hits,
  none on the runner mode; the nearest were `impression_bsd_suite_measurement_contaminated` and
  `project_suite_reaches_live_sockets` (why leg S runs on a slot) and
  `feedback_check_the_log_when_an_agent_idles_on_a_background_run` (read run logs myself).
- `rmx-master context`: `lane-local.sh` (grep floor: the brief, the rulings ledger, R7.4, bug-273,
  bug-336, bug-341; `scripts/utilization.py` and `scripts/lane-mini.sh` share its hold directory,
  so `LANE_HOLD_ROOT` keeps the default path); `make_run_dir` (`ptest.py:518`: the run directory
  is `<checkout>/workflow/review-output/<name>/`, moved aside if it exists; bsd-294a r1 b-1);
  `_read_with_fallback` (`daemon.py:5300`; nine `_op_*` callers).
- `workflow/bug_registry.md` (68 `test-isolation` rows): bug-273 (a log name is one path
  component), bug-336 (`runs.noindex`), bug-341 (the caller's `-q` dropped; it is dropped in the
  runner mode too, harmlessly), bug-297 (the real-home `devtree` files fail in a slot: why leg D
  exists). No row on the runner mode or on a slot run directory.
- R0 re-reads at base: R7.8's six rows all present under their titles, owners "plan 7" (4) and
  "plan 8" (2), so the edit was not yet made. R7.3's rows hold: bug-095 names `4fb5000`; the mock
  registry's `_FakePrivate` row reads graduated (2026-10-07); the stub worker and
  `rerank_available` fake row names `tests/test_rerank_budget_real_clients.py`.

{#orient-list}

## 29.4d: the FULL runner mode {#full-mode}

`LANE_RUNNER=ptest`, accepted only with `LANE_GROUP=FULL`:

- the slot runs `RMX_PYTEST_PY=$HOME/.venv-lane/bin/python scripts/ptest.sh --name <log-name>
  <args>` in its worktree, with the same `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE` and
  `PYTHONPATH` as plain mode;
- after the runner exits and before the worktree is removed, the slot takes
  `git status --porcelain --untracked-files=all -- src tests docs workflow eval CLAUDE.md
  .claude/PROJECT_PROFILE.md` and writes it into the run directory as `worktree-status.txt`. Its
  first line is `# worktree status taken by local-lane at <time> as <slot>: sha <sha>, worktree
  <wt>, after the runner exited <rc>; git status …`;
- the slot archives the run directory to `~/lane/logs/<log-name>.tar`, and the caller unpacks it
  into `<repo-dir>/workflow/review-output/<log-name>/` (`sudo -n cat … | tar -x`, the same copy
  route as the log);
- the exit is the runner's. A status that cannot be taken, or a run directory that does not come
  back, is exit 3 with `local-lane: DID NOT COMPLETE: <reason>` on stderr;
- refused before any slot starts (exit 2, `DID NOT RUN`): `LANE_RUNNER` with group A or B, a
  runner other than `ptest`, a caller's `--name`, and an existing
  `workflow/review-output/<log-name>/`;
- without `LANE_RUNNER` the slot command is the plain pytest one (`$RUN` expands to the old text);
  `LANE_HOLD_ROOT` moves the per-clone cap's hold directory, default unchanged.

{#full-mode-list}

**Proof** (`#r9` item 3): `tests/test_test_lanes.py` runs the script as a child process against
a committed throwaway checkout (built by `tests/suite_health_tree.py`, with this repo's
`.gitignore`), with a recording fake `sudo` first on `PATH` (registered as `external`). The
fake runs the slot's command as the current user with the slot's fake home as `HOME` and the
environment reset (`env -i`, as sudo's `env_reset`). Everything below `sudo` is real: the lock,
`git worktree`, `scripts/ptest.sh`, its shard and the conftest. Each call first asserts `sudo`
resolves to the fake, so no test can reach `rmxtest7`. {#full-mode-proof}

| test | what it pins |
|---|---|
| `test_the_full_runner_mode_runs_the_runner_in_the_slot_and_brings_its_run_back[clean\|failing\|dirty]` | the runner command reaches slot 7; `summary.txt` names the sha and the slot's worktree; `worktree-status.txt` comes back, first line names the sha and "status taken"; the exit is the runner's (0, 1); the status covers R7.4's paths only (`?? tests/dirt.txt` listed; a top-level file and the slot's `.venv-eval` link not); the worktree is removed |
| `test_a_full_runner_run_that_cannot_bring_its_record_back_did_not_complete[no-run-dir\|status-fails\|copy-fails]` | exit 3 and `DID NOT COMPLETE` on stderr when the runner refuses (no run directory), when the suite breaks the worktree's `.git` file (no status), and when the destination is read-only (the copy fails) |
| `test_the_runner_mode_is_refused_before_any_slot_starts[group-A\|group-B\|unknown-runner\|caller-name\|run-dir-exists]` | exit 2, `DID NOT RUN`, and no `sudo` call at all |
| `test_without_a_runner_the_slot_runs_plain_pytest_as_before[A\|FULL]` | plain mode: the slot command holds `-m pytest -q -p no:cacheprovider tests/test_trivial.py` and no `ptest.sh` or `worktree-status`; only the log comes back; exit 0 |

{#full-mode-tests}

## T0.7 AC-7.2: the wording test {#ac-7-2}

`tests/test_rerank_budget_real_clients.py::test_a_context_answer_read_from_the_writer_names_both_causes`:
a `Daemon` shell over a real DuckDB store and its real snapshot file, the daemon's own
`_reranker` over the stub private worker; a partition `fresh` created on the writer AFTER the
snapshot (inside the debounce). `_op_context` on `fresh` takes the writer branch (the daemon logs
`partition 'fresh' is newer than the snapshot`), and the answer's `warnings` hold exactly one
message naming both causes ("created moments ago", "snapshot is missing or unreadable"). A
partition the snapshot holds is the control: no such warning. `_read_with_fallback` is not
patched. No `src/` change precedes it; it passed at `0fe0b16a` (the RED run's 41 passed include
it), and M7.2 is its seen-failing record. {#ac-7-2-body}

## Mutations {#mutations}

Each mutant is its own commit built with git plumbing (`git hash-object`, `read-tree`,
`update-index`, `commit-tree`), so the working tree was never edited and no restore was needed:
`git status --short` was empty before and after every batch. No `src/` file in the clone was
compiled (all runs are on the mini), so there was no `__pycache__` to clear. Each ran only its
killing test's file on the mini lane. {#mutations-method}

### AC-7.1: L6 and L1, once each at base `be32c1f3` {#ac-7-1}

| mutant | sha | killed by | E line | log |
|---|---|---|---|---|
| L6: `_start_embedder_warmup` calls `self._reranker()` without `load=True` (`daemon.py:1273`) | `11ae7cd5` | `test_the_daemon_startup_warmup_loads_the_private_reranker` | `AssertionError: ['embedder warmup skipped ([dense] extra not installed)', 'reranker: private worker cold; warming in the background', 'reranker warm in 0.0s']` | `row4-mut-L6` (1 failed, 34 passed) |
| L1: the header refill bound dropped, `min(budget, REFILL_TIMEOUT_S)` → `budget` (`subproc.py:471`) | `83381f6c` | `test_the_header_refill_has_its_own_bound` | `AssertionError: the refill waited 3.26 s` / `assert 3.2621989250183105 < 1.5` | `row4-mut-L1` (1 failed, 34 passed) |

{#ac-7-1-table}

Both killed inside the deadline (a failure, not a hang). R7.1 stays closed.

### M7.2 (AC-7.2's seen-failing record) {#m7-2}

| mutant | sha | killed by | E line | log |
|---|---|---|---|---|
| M7.2: the warning drops "created moments ago, or " (`daemon.py:5188`), on `0fe0b16a` | `56b44991` | `test_a_context_answer_read_from_the_writer_names_both_causes` | `AssertionError: the debounce cause is not named: 'rerank skipped: no read snapshot had this partition (the snapshot is missing or unreadable), so the answer came from the writer and is unreranked'` | `row4-mut-M72` (1 failed, 35 passed) |

{#m7-2-table}

### The lane-local.sh change, on `70dc5e74` {#lane-mutants}

| mutant | sha | mutation | killed by (`tests/test_test_lanes.py`) | E line |
|---|---|---|---|---|
| LM1 | 841ecf52 | the runner mode sends the plain pytest command | `…brings_its_run_back[clean]`, `[failing]`, `[dirty]` | `AssertionError: exit 3, the runner's would be 0:` / `assert 3 == 0` |
| LM2 | a22bea38 | the status is taken without R7.4's pathspec | `…brings_its_run_back[clean]`, `[failing]`, `[dirty]` | `assert ['?? .venv-eval'] == []` |
| LM3 | f36ff23f | a status that cannot be taken does not set exit 3 | `…did_not_complete[status-fails]` | `AssertionError: exit 0:` / `assert 0 == 3` |
| LM4 | b8cb255f | the slot returns 0, not the runner's code | `…brings_its_run_back[failing]`, `…did_not_complete[status-fails]` | `AssertionError: exit 0, the runner's would be 1:` / `assert 0 == 1` |
| LM5 | 67792ebe | a failed copy back is ignored (`|| true`) | `…did_not_complete[copy-fails]` | `AssertionError: exit 0:` / `assert 0 == 3` |
| LM6 | 9ab80859 | any group accepts `LANE_RUNNER` | `…refused_before_any_slot_starts[group-A]`, `[group-B]` | `AssertionError: exit 0:` / `assert (0 == 2)` |
| LM7 | 0f4afcce | a caller's `--name` is not refused | `…refused_before_any_slot_starts[caller-name]` | `AssertionError: exit 3:` / `assert (3 == 2)` |
| LM8 | b2ca8052 | an existing run directory is not refused | `…refused_before_any_slot_starts[run-dir-exists]` | `AssertionError: exit 0:` / `assert (0 == 2)` |
| LM9 | db5155d6 | any `LANE_RUNNER` value is a runner | `…refused_before_any_slot_starts[unknown-runner]` | `AssertionError: exit 0:` / `assert (0 == 2)` |
| LM11 | f9e92b4b | the runner branch is taken with no `LANE_RUNNER` | `…plain_pytest_as_before[A-rmxtest1]`, `[FULL-rmxtest7]` | `AssertionError: local-lane: LANE_RUNNER= is not a runner this lane knows (ptest) — DID NOT RUN` / `assert 2 == 0` |
| LM12 | e09aab51 | the slot's finish step runs in plain mode | `…plain_pytest_as_before[A-rmxtest1]`, `[FULL-rmxtest7]` | `assert 3 == 0` |
| LM13 | 12fd58f4 | the caller's copy back runs in plain mode | `…plain_pytest_as_before[A-rmxtest1]`, `[FULL-rmxtest7]` | `assert 3 == 0` |
{#lane-mutants-table}

Each ran `tests/test_test_lanes.py` alone on the mini (logs `row4-mut-<id>`, every one exit 1, 15 or fewer of 16 passed, none hung). Twelve run, twelve killed. Two sites were not mutated, on purpose: LM10 (the slot's archive failure returning the runner's code instead of 3) is equivalent, because the slot deletes its old archive first, so the caller's copy then fails and sets 3 itself; LM14 (the caller's `[ ! -d <run dir> ]` check after a zero-exit unpack) has no reachable state with the real `sudo`, whose `cat` of a missing archive fails. It guards an empty archive, which a recording `sudo` that returned nothing showed would otherwise read as "came back" (a smoke of the generated command, 2026-11-29). {#lane-mutants-notes}

## Seen failing first {#red}

`row4-red-0fe0b16a` (mini, at `0fe0b16a`, the tests on the base script): 11 failed, 41 passed,
exit 1. The 11 are the runner-mode, did-not-complete and refusal cases; their E line is the
stated reason, the base script has no runner mode, so `LANE_RUNNER` is ignored and plain pytest
gets the runner's `--files`, a usage error (exit 4):
`AssertionError: exit 4, the runner's would be 0:` / `assert 4 == 0` (runner cases),
`assert 4 == 3` (did-not-complete), `assert (4 == 2)` (refusals). The two plain-mode cases pass
at base by design: they pin that plain mode does not change, and LM11-LM13 are their
seen-failing records. The AC-7.2 test passes at base by design ([[#ac-7-2]]). {#red-body}

GREEN `row4-green-70dc5e74` (mini): `tests/test_test_lanes.py` 16 passed in 17.99s, exit 0.

## Verify {#verify}

At `93bf7968` (every change but this file), on the mini lane:

| log | files | result |
|---|---|---|
| `row4-verify-1-93bf7968` | `tests/test_test_lanes.py`, `tests/test_rerank_budget_real_clients.py`, `tests/test_ptest_runner.py` (imports `ptest.py`), `tests/test_suite_tiers.py` (tiers the two changed test files), `tests/test_sandbox_proof_script.py` (runs `ptest.sh`) | 147 passed in 178.87s, exit 0 |
| `row4-verify-2-93bf7968` | the nine repo guards (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`, `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`, `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`), plus the two tests that read `workflow/deferral_registry.md` (`test_plan5_remedy.py::test_hand_docs_teach_the_canonical_bridge_command`, `test_task3_6_r9_remedy.py::test_the_deferral_registry_points_the_backlog_at_task_3_7`) | 374 passed in 150.90s, exit 0 |

{#verify-table}

No failure in either run, so no E line differs from base. `./scripts/lint-gmd.sh` in the clone
(`RMX_DEV_PYTHON` = the dev tree's interpreter, bug-253) exits 0 at `93bf7968` and at this
file's commit. No other file runs `lane-local.sh`: `tests/test_instruction_units.py` names it
only as hook-classifier text (`:1120`, `:2145`). {#verify-notes}

## Commands for the lead's clean run {#lead-runs}

The sha is the first `master` sha after this branch merges and 0.88.x deploys, with no
hook-generator diff against the deployed sha (row-4 ruling 4). Preconditions first: in the dev
tree, `./scripts/lint-gmd.sh` exits 0, and `rmx install-hooks --check` (the deployed build) is
clean. {#lead-runs-pre}

**Leg S** (slot 7; also R7.5's runner half and the first timing run, row-4 ruling 2). Drain both
lane groups first if it is to count as a timing run (D15, ≤ 8.0 load; Q98 = a):

```bash
cd /Users/tholley/claude_tools/refmatrix
SHA=<the row-4 sha>
LANE_GROUP=FULL LANE_RUNNER=ptest scripts/lane-local.sh /Users/tholley/claude_tools/refmatrix \
  $SHA t0-clean-suite-$SHA --tier all \
  > workflow/review-output/t0-clean-suite-$SHA.lane.out 2>&1; echo "exit $?"
```

It writes `workflow/review-output/t0-clean-suite-$SHA/` (shard logs, `summary.txt`,
`failures.jsonl`, `outcomes.jsonl`, `worktree-status.txt`) and the runner's log
`t0-clean-suite-$SHA.log`. Exit = the runner's; 2 = refused; 3 = DID NOT COMPLETE (void the run);
4 = slot 7 busy past `LOCAL_LANE_WAIT_S`. Clean needs `worktree-status.txt` to hold its header
line and nothing else, and `summary.txt` to end `INCOMPLETE for a merge: tier(s) not run:
devtree …`. {#lead-runs-s}

**Leg D** (the dev tree, the `lockf` lane; tell the lead first, no branch switch, HEAD unmoved):

```bash
cd /Users/tholley/claude_tools/refmatrix
P="src tests docs workflow eval CLAUDE.md .claude/PROJECT_PROFILE.md"
git rev-parse HEAD; git status --porcelain -- $P            # = $SHA; empty
/usr/bin/lockf /private/tmp/claude-501/rmx-test-lane.lock \
  scripts/ptest.sh --tier devtree --name t0-clean-devtree-$SHA \
  > workflow/review-output/t0-clean-devtree-$SHA.out 2>&1; echo "exit $?"
/usr/bin/lockf /private/tmp/claude-501/rmx-test-lane.lock \
  scripts/ptest.sh --files tests/test_search_hooks.py tests/test_brief_real_daemon.py \
  --name t0-clean-devtree-files-$SHA \
  > workflow/review-output/t0-clean-devtree-files-$SHA.out 2>&1; echo "exit $?"
git rev-parse HEAD; git status --porcelain -- $P            # = $SHA; empty, or the run is void
```

The three run directories are committed with `git add -f` (R7.4). {#lead-runs-d}

## Self-audit {#self-audit}

1. **real:** the changed script run for real, from the clone, on its refusal paths (no slot
   is started on them): `LANE_GROUP=B LANE_RUNNER=ptest scripts/lane-local.sh <clone> HEAD
   row4-sa1-refused --tier all` → exit 2, `local-lane: LANE_RUNNER is the full-suite slot's
   mode (LANE_GROUP=FULL); group B runs plain pytest — DID NOT RUN`; `LANE_GROUP=FULL
   LANE_RUNNER=pytest …` → exit 2, `LANE_RUNNER=pytest is not a runner this lane knows (ptest)
   — DID NOT RUN`. Plain mode on a real slot, from the clone's changed script: `LANE_GROUP=B scripts/lane-local.sh <clone> 93bf7968 row4-sa1-plain-93bf7968 tests/test_suite_discipline.py` → slot `rmxtest4`, `3 passed in 0.17s`, `exit 0`. The runner mode on the real slot 7 is leg S, which the brief
   reserves to the lead; its stand-in is the subprocess test with the fake `sudo`, in which the
   script, `git worktree`, `scripts/ptest.sh` and a real shard all run.
2. **wiring:** `test_the_full_runner_mode_runs_the_runner_in_the_slot_and_brings_its_run_back`
   enters through `scripts/lane-local.sh` as a child process (the command the lead types);
   only `sudo` is faked. `test_a_context_answer_read_from_the_writer_names_both_causes` enters
   through `_op_context`, the daemon op, with `_read_with_fallback` and `Daemon._reranker`
   unpatched.
3. **census:** `lane-local.sh`'s users: ORCHESTRATION `#full-suite`, CLAUDE.md rule 9, the
   `lane-verify` skill (plain mode, unchanged); `scripts/lane-mini.sh:62` and
   `scripts/utilization.py:38` read the hold directory `/private/tmp/lane-local-holds`, which
   stays the default (`LANE_HOLD_ROOT` unset). The run directory's writer is `ptest.py`
   `make_run_dir` (`<checkout>/workflow/review-output/<name>/`), which the slot reads at that
   path because the lane passes `--name <log-name>` and refuses a caller's `--name`. The
   writer-branch warning has one site (`daemon.py:5188`); `_op_context` is its only producer.
4. **bound:** the lane's only wait is the slot wait (`LOCAL_LANE_WAIT_S`, default 3600 s, then
   exit 4), unchanged; the runner run has no lane-side bound, as plain mode has none (ptest's
   `--max-minutes` is the runner's). The added steps are local: one `git status` over the
   worktree, one `tar -c` in the slot, one `sudo cat | tar -x`. The tests bound each script
   call with a 420 s hang guard and set `LOCAL_LANE_WAIT_S=0`.
5. **busy:** slot 7 held → `lockf -t 0` exits 75 → the lane polls 15 s up to
   `LOCAL_LANE_WAIT_S`, then exit 4 (unchanged path). Down (no slot account, `sudo` fails) → the
   log copy fails as before, and in the runner mode the run directory cannot come back → exit 3
   DID NOT COMPLETE, never a quiet pass.
6. **guard:** group check fires on `LANE_GROUP=A|B` with `LANE_RUNNER` (`[group-A]`,
   `[group-B]`); runner-name check on `LANE_RUNNER=pytest-xdist` (`[unknown-runner]`); `--name`
   check on a caller's `--name other` (`[caller-name]`); existing-run-dir check on a real
   directory planted at the destination (`[run-dir-exists]`); status failure on a suite that
   overwrites its worktree's `.git` file (`[status-fails]`); no run directory on a runner refusal
   (`--files tests/no_such_test.py`, `[no-run-dir]`); copy failure on a read-only destination
   (`[copy-fails]`). Each state is made for real, nothing the guard reads is patched; each guard's
   mutant is killed ([[#lane-mutants]]).
7. **loud:** forced refusals above (exit 2, stderr `… DID NOT RUN`). DID NOT COMPLETE is forced
   in three ways by the tests, each asserting exit 3 and `DID NOT COMPLETE` on stderr; the
   copy-fails case is a permission error (EACCES on the destination), outside the "no run
   directory" class the slot names.
8. **handoff:** the clean run → the lead ([[#lead-runs]]; row-4 rulings 2 and 4). AC-7.5 is met
   by `93bf7968`: `grep -c '| plan 7 |\|| plan 8 |' workflow/deferral_registry.md` → 0. 23.0's
   AC-7 / AC-8 → their deferral rows, owner T0.9 (d) and the user (T0.9 D3), review dates
   2026-12-31 and 2027-02-28. The stale shard weight → [[#not-done]].
9. **measure:** no number is claimed beyond run counts and wall times read from the logs. The
   wording test carries its control (a snapshotted partition: no warning); the status test
   carries its control (a top-level file and the `.venv-eval` link: not listed).
10. **power:** at base the 11 new runner-mode cases fail with `assert 4 == 0` / `assert 4 == 3`
    / `assert (4 == 2)` (plain pytest refuses the runner's `--files`), [[#red]]; the plain-mode
    and wording cases pass at base by design and their seen-failing records are LM11-LM13 and
    M7.2. Must-fail cases: the dirty fixture (a planted file must be listed), the broken
    gitfile, the read-only destination, the snapshotted control partition. The fixture is sized
    for the property: one trivial file per case, plus the real `.gitignore`, so a status
    without the pathspec lists `?? .venv-eval` (LM2's kill).

## Not done here {#not-done}

- The clean run itself (R7.4 legs S and D; AC-7.3 to AC-7.5's runs; the three timing runs): the
  lead's, per [[#lead-runs]].
- `tests/shard_weights.json` still weighs `tests/test_test_lanes.py` at 0.49 s; it now takes
  about 18 s on the mini. The placer only balances shards with it; the next weights refresh
  takes it.
- No bug row was logged: no flake and no incidental defect was seen.

{#not-done-list}
