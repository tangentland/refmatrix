---
gmd: "0.1"
id: impl-test-fold-cull
title: "POP row 1j part 4: the per-round test files folded, the process-only tests cut"
tags: [implementation-summary, process-v2, tests, suite-budget]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
  author: build-1j4
---

# Test fold and cull (build-1j4) {#root}

rel: implements -> [[process-v2#testing]]
rel: derives-from -> [[test-suite-audit-2026-11-15]]
rel: depends-on -> [[claude#test-discipline]]

Branch `test-fold-cull` in `/Volumes/littlebig/refmatrix-1j4`, base `e60d46e8`, tests at
`4a278af8`, under the brief `workflow/agents/build-1j4.md` (on master at `3d0ef5be`). One agent,
a v2 "change": no spec, no ch-bsd. {#where}

## Numbers {#numbers}

| | base `e60d46e8` | head `4a278af8` |
|---|---|---|
| `tests/test_*.py` files | 400 | 291 |
| lines under `tests/*.py` | 140,033 | 128,837 |
| `def test_*` | 4,807 | 4,541 |
| collected (`--collect-only tests/`) | 7,250 | 6,796 |
| per-round / bug / plan / task files | 116 | 1 (below) |

The name diff over every `def test_*` (base vs head, fold suffixes mapped back) shows 266 gone:
the 224 tests of the 22 cut files and the 42 named partial cuts below. No folded test was lost.
{#numbers-check}

## Cut: process-only files {#cut-files}

Lines and tests at base. Each tests this repo's own workflow, not `src/`:

- Suite censuses: `test_wallclock_census.py` (511 lines, 48 tests), `test_budget_outcome_census.py`
  (304, 27), `test_tmp_root_census.py` (264, 9), `test_suite_discipline.py` (59, 3),
  `test_bug253_dev_bin.py` (386, 9), `test_module_size_census.py` (39, 2),
  `test_suite_tiers.py` (377, 11), `test_t0_skip_gate.py` (308, 14). Their helpers and allow
  lists went with them (`tests/wallclock_census.py`, `tests/budget_outcome_census.py`,
  `tmp_root_allow.json`, `round_named_allow.json`, `wallclock_legacy_baseline.json`).
- Ledgers and registries: `test_bsd_findings_ledger.py` (229, 7), `test_ledger_anchor_guard.py`
  (289, 11), `test_mock_registry_coverage.py` (401, 10).
- Eval citations: `test_eval_artifact_cited.py` (222, 7).
- The repo GMD gate and its scripts (`scripts/lint-gmd.sh` gates the docs before each commit):
  `test_bug230_repo_scope_gate.py` (205, 8), `test_lint_gmd_memdir_fallback.py` (471, 17),
  `test_gmd_gate_tree.py` (308, 5), `test_bug216_scope_parity.py` (252, 8),
  `test_docs_hooks_target.py` (20, 1).
- Workflow scripts: `test_ptest_runner.py` (954, 24), `test_merge_master_script.py` (269, 3),
  `test_t03_load_harness.py` (171, 17), `test_t03_flake_diagnostics.py` (178, 4),
  `test_bug216_rel_landing.py` (332, 7, a measurement script).

Kept as the brief names: the sandbox refusal and live-touch tests (`test_sandbox_*`,
`test_live_log_guard.py`), the generated config (`test_docs_generated.py`,
`test_repo_hooks_in_sync.py`, `test_hooks_reproducible.py`), `test_version_single_source.py`,
`test_declared_python_floor.py`, and `test_import_layering_census.py` (ADR 0006). {#cut-files-body}

## Cut: process-only tests in mixed files (42) {#cut-tests}

- `test_bug179_anchor_parity` (now `test_gmd_anchor_parity`): 24, the real-corpus and repo-scope
  parity runs, the vendored-blob and upstream checks, the gate and parity-script tests (ac4,
  ac5-real, ac5b, ac6-base, ac8, ac10, ac11, bug253, bug254, s3, m5). The linter-vs-ingester
  behaviour on fixtures (ac1-ac3b, ac5 synthetic, ac6) stays.
- `test_gmd_body_anchors`: 3 (the ledger, the impressions cap, the register lines).
- `test_gmd_lint_requires_version`: 3 (repo scope clean, repo gate zero warnings, upstream gate).
- `test_gmd_zero_warnings`: 3 (the gate tree and the user-level memory hook); `--strict` and the
  memory-type tests stay. `test_gmd_frontmatter_refusal`: 1 (repo-scope parity).
- `test_plan7_10_remedy_r4`: 3 (committed eval doc fences, a REPORT.md anchor, the lint scope).
- `test_plan2_remedy`, `test_plan5_remedy`: 1 each (doc text). `test_task3_6_r9_remedy`: 3 (the
  task-3.7 spec anchors, the deferral registry, a bug-registry row).

All 9 failures of `full-0900` were in tests cut here (repo-gate runs that fail in a lane clone).

## Folded {#folded}

100 files into 37 feature files; a section per source file, headed `# ---- folded from <file>`;
a helper identical in both files kept once, a clashing name suffixed with its source file. Node
ids are retargeted in `wallclock_allow.json`, `shard_weights.json`, `tiering.py` and
`workflow/test_mock_registry.md`.

| feature file | from |
|---|---|
| `test_rule_docs_in_graph.py` | 16 `bug216_*`, 3 `bug241_*` |
| `test_verb_actions.py` (+ `_live_daemon`) | 19 `task3_7_*` |
| `test_agent_context_usage.py` (+ `test_pointer_error_surfacing.py`, `test_live_log_guard.py`) | 9 `task21_1_*` |
| `test_verb_daemon_states.py` | `plan3_remedy` r1-r7, `task3_5_r8`, `task3_6_r9` |
| `test_git_hooks_and_store_guard.py` | 7 `bug212_*` |
| `test_daemon_resilience.py` / `test_deploy_binary_identity.py` | `plan4_remedy` r1-r3, `plan5_remedy` / `task4_5`, `task4_6` |
| `test_recall_hook_budget.py` | `task25_1`, `plan2_remedy_r6`, `_r7` |
| `test_memory_brief_cli.py` | `bug198`, `brief_bsd_r1`, `plan7_10_remedy_r4` |
| `test_memory_compile_scope.py`, `test_memory_hook_repair.py`, `test_bulk_write.py`, `test_gmd_anchor_parity.py`, `test_fragment_repair_audit.py`, `test_bridge_move_safety.py`, `test_sync_fails_loudly.py`, `test_daemon_liveness.py` | `bug197/200`, `memory_compile_remedy_r1`; `bug199` x2; `bug178` x2; `bug179`, `gmd_body_anchors`; `fragment_repair_audit_r2-r4`, `bug111`; `bridge_move_safety_r1`, `_ac4c`; `sync_fails_loudly_r1/r2`; `bug015`, `bug115` |
| existing files | `bug110` → snapshot_policy, `bug118` → hook_wiring, `bug129` → hub, `bug267` → daemon_shutdown, `scanorder_r2` → scan_prompt_block_order, `t03_outcome_mechanisms` → timing_helpers, `bsd_r1_telemetry_eval` → telemetry_outcomes, `plan1_remedy` → runtime_identity_surface, `plan12_remedy` → store_health_probe |
| renamed | `bug112` → duckdb_reopen, `bug113` → replica_merge_recovery, `bug117` → rebuild_from_log, `bug162_163` → worker_qos_and_hook_path, `bug225` → handoff_trunk, `bug240` x2 → ingest_refuses_a_file, `embed_phases_r10` → embed_phases, `plan2_remedy` → hook_install_and_promote |

The fold was done by a script (`fold <dst> <src>`): imports merged, identical helpers kept once,
clashes renamed. Its first renamer worked on tokens and broke two things the lanes caught: a
keyword argument on a continuation line renamed with its fixture (`log_query(root_task21_1_...=`,
full-1j4) and a class attribute `root = tmp_path` in a stub daemon (`1j4-renamed`). The rename is
now on the syntax tree (a test or fixture parameter renames with the fixture; a helper's own
parameters, locals and class-body names shadow it; keywords are never touched). Both renamers
were replayed from base and the difference applied (`70460920`, `4a278af8`): 5 files.

Fixtures that differed only in spelling became one: the five task-21.1 live-log guards (now
also on the MCP-route and plan-2 r6/r7 tests), the bug-198 / plans 7-10 CLI-log stub, the
bug-178 `_quiet_log`. Parametrized: 8 grep stdin filter variants, and 4 pairs in the folded
files. No two tests had an identical body, so no duplicate was removed. {#folded-body}

## Time {#time}

A `--durations` profile of the base suite (`1j4-prof-a.log` 57:33, `1j4-prof-b.log` 53:43, two
group-B halves) puts 5,018 s in tests over 0.5 s: 1,595 tests of 0.5-5 s (2,506 s, mostly a
real daemon spawned per test), 226 tests over 5 s (2,512 s). The cut files cost 157 s. The
files build-1j owns cost 1,373 s (`test_instruction_units.py` alone 820 s). The one real wait
fixed: held-writer tests that sat out `MEMORY_READ_BUDGET_S` (10 s) take a 2 s budget
(`short_read_budget`, 10 tests; one keeps 10 s; the `elapsed < budget + 3` tests keep 10 s
because a smaller budget would hide their defect, and so does the read-twins test, whose probe
cap plus read floor overran a 2 s budget by design in full-1j4). {#time-body}

## Full runs {#full-runs}

| run | sha | wall | tally |
|---|---|---|---|
| `full-0900` (the last baseline) | master, 0.90.0 | 1:35:21 | 9 failed, 6,922 passed, 2 skipped, 1 xfailed, 2 xpassed |
| `full-0901` (0.90.1) | release | 1:34:29 | 8 failed, 7,057 passed, 2 skipped, 2 xfailed, 2 xpassed |
| `full-1j4` (slot 7, plain) | `bc836078` | 1:36:47 | 9 failed, 6,782 passed, 2 skipped, 1 xfailed, 2 xpassed |
| `full-1j4b` (slot 7, plain) | `9d233582` | in flight at the report | |

By E line, `full-1j4` against `full-0900`: all 9 of `full-0900`'s failures are gone (each was in
a test cut here). Of `full-1j4`'s 9, 6 were this branch's and are fixed: the two renamer
defects and a third the replay fixed with them (`test_a_real_daemon_watcher_...`: a tuple store
`base, root =` kept its name while its loads were renamed), and the read-twins test's three
params under the 2 s budget (`9d233582`). The 3 others fail at base `e60d46e8` with the same E
line (`1j4-prof-a.log`) and are not this branch's: `test_memory_index.py::
test_no_second_supersedes_mapper_in_src` (`{'practices.py': 3}`), `test_repo_guards.py::
test_every_repo_wide_scanner_carries_the_repo_guard_mark` (3 unmarked tree readers in
`test_hooks_reproducible`, `test_instruction_units`, `test_repo_hooks_in_sync`), and
`test_repo_hooks_in_sync.py::test_repo_instruction_artifacts_match_their_render`
(`[XPASS(strict)] bug-441`). The wall time did not move: the ~5 minutes the cuts and the budget
remove are inside the run-to-run spread under a load of 7-8. {#full-runs-body}

## Open items {#open}

- Folding cannot reach 45 minutes serially (1:36:47 measured). The levers left: the release suite on the sharded runner (`LANE_RUNNER=ptest`, built in
  29.4d), build-1j's `test_instruction_units.py`, and one shared model worker per sandbox
  session for the daemon-per-test end-to-end tests.
- `tests/test_plan7_10_remedy_r4.py` keeps one test: build-1j's `test_repo_guards.py` names its
  node id. Fold it when build-1j merges.
- Clashing helper names carry their source file as a suffix (`_gmd_bug216_remedy_r1`); converging
  the near-copies into one helper each is the next pass.
- Stale names in prose: `docs/PERFORMANCE.md`, `docs/architecture/todo.md`,
  `docs/adr/0007-instruction-architecture.md`, `scripts/lint-gmd.sh` and
  `scripts/t03_load_harness.py` cite cut files.

## Self-audit {#self-audit}

1. **Ran it for real.** The whole suite ran on the full-suite slot at `bc836078` (`full-1j4`,
   above); the files changed after it ran on group B at their fixing sha (`1j4-renamed` at
   `70460920`: 831 passed, 1 failed, fixed in `4a278af8`; `1j4-binid` at `4a278af8`: 79 passed;
   `1j4-verbs` at `9d233582`: 455 passed), and `full-1j4b` runs the head. Collection at `bc836078`:
   `6796 tests collected` (`1j4-collect`); at base `7250` (`1j4-collect-base`).
2. **The test fails for its reason.** N/A: no new test. The folds move tests unchanged; the name
   diff above shows no test lost; the parametrized cases keep each variant's input and output
   (one, `ignore-case`, now asserts the three lines rather than their count).
3. **Nothing handed off on paper.** The open items above are named for the lead; none is a
   registry row, and none claims an acceptance criterion elsewhere.
