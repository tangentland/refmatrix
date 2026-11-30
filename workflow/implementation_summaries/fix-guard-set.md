---
gmd: "0.1"
id: impl-fix-guard-set
title: "fix-guard-set: every repo-wide guard carries the repo_guard mark, and every lane run carries every marked guard (bug-417)"
tags: [implementation-summary, release-fix, tests, lanes, verify-set, bsd-0900]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# fix-guard-set: the repo-wide guards by mark, not by list {#root}

rel: implements -> [[bsd-0900-r1-e01aaa82#confirm-fix0900-b1]]
rel: amends -> [[impl-fix-0900]]

Agent `fix-0900` (ch-builder), amendment 2. Clone `/Volumes/littlebig/refmatrix-fix-0900`, branch
`fix-guard-set` off master `fbc1ad46`. One path (L355): each test committed and seen failing
before its change. {#lead}

## Orient {#orient}

- Registry by mechanism (docs-process; a hand list of guards): bug-416 (the guard the list
  missed), bug-284, bug-292, bug-296 (earlier misses named in
  `feedback_verify_set_includes_repo_guards`), h1c2-r1-S3 (`test_template_versions`, fixed by
  adding one name). The memory's own "add a new guard to this list" is the hand step the class
  fix removes.
- Lanes: `lane-local.sh` and `lane-mini.sh` build the pytest args from the caller's list only;
  `tests/test_test_lanes.py` drives `lane-local.sh` with a fake `sudo` (process boundary).

{#orient-body}

## What changed {#changes}

- **The mark.** `@pytest.mark.repo_guard`, registered in `tests/conftest.py`. The nine files the
  skill named carry it as `pytestmark` (today's practice ran them whole); the 49 other tests the
  census finds carry it on the test, `test_plan7_10_remedy_r4`'s guard and
  `test_template_versions` among them (59 marked nodes).
- **The lanes.** `scripts/repo-guards.py <repo> <sha> <args>` lists the marked tests at the
  run's sha that the args do not already select (a node of a named file or directory is not
  added). `lane-local.sh` (groups A, B; FULL runs the whole suite) and `lane-mini.sh` append them,
  refuse to run (exit 2, "DID NOT RUN") when the list cannot be read, and write the count on the
  log's second line.
- **The census.** `scanner_nodes` reads tests/ (nested packages included): a test that lists a
  directory of the repo's tree (`glob`, `rglob`, `iterdir`, `walk`, `os.listdir`, `glob.glob`)
  whose path's root operand is the repo (`__file__` or a name assigned from it, a relative
  `src/`, `tests/`, `workflow/`, `docs/`, `scripts/`, `eval/`, `.claude/` path, or the package's
  resources), in its body or through a function it calls (its module or an imported tests/
  module; a path handed down as an argument or a default). Walks of `fixtures` and walks that
  copy a sandbox are not judged. A guard of another form (a file compared with its render, a
  registry read) is marked by its author.
- **The text.** lane-verify 1.1.0 names the mark, not nine names; the ch-builder and ch-runner
  overlays say the same (-local skills and the compiled instruction file regenerated).

{#changes-body}

## Tests and seen-failing {#tests}

| test | E line (sha, log) |
|---|---|
| `tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark` | `AssertionError: 64 test(s) read the repo's tree without @pytest.mark.repo_guard, so no lane run is sure to carry them (bug-417)` (`d8d61b43`, `guardset-red`) |
| `tests/test_test_lanes.py::test_a_slot_run_carries_every_marked_repo_guard[guard-not-named]` | `AssertionError: guard node missing from: <the slot's command>` (`d8d61b43`, `guardset-red`); `[guard-file-named]` (no node passed twice) passes at base by design |
| `tests/test_test_lanes.py::test_every_verify_lane_adds_the_marked_repo_guards` | `AssertionError: verify lanes that do not add the marked repo-wide guards: ['lane-local.sh', 'lane-mini.sh']` (`7e6d623d`, `guardset-red2`) |
| `tests/test_repo_guards.py::test_the_census_flags_a_planted_unmarked_scanner[7 cases]`, `::test_the_lane_helper_lists_the_marked_guards_a_run_does_not_name` | the census's must-fail and must-pass plants, and the helper at a commit; pass at base (they test the instrument) |

{#tests-body}

## Amendment 3: guards only in file-level runs {#amendment-3}

About 10 minutes of guards on every run would slow each red, mutant and seen-failing run (a
few seconds, naming node ids) about 50 times on contended slots. The rule (`d4cedd1c`): the
guards join every run that names a whole test file or directory (a verify set: files plus
importers); a run whose args are all node ids gets none. `repo-guards.py` prints the run's kind
first (`run_kind`: a positional arg without `::` that names a path at the sha makes it `file`;
an option's value names none). No flag: the args' shape decides, so a verify set cannot skip the
guards without also not being a verify set. Log line 2: `repo guards added: N by
scripts/repo-guards.py`, `0 (node-only run: not a verify run)`, or on FULL `0 (FULL: the whole
suite)`. lane-verify 1.2.0: verify evidence comes from a file-level run, whose log line 2 counts
the guards.

- Seen failing at `9dae1c0b` (log `guardset-red3`, 2 failed, 3 passed):
  `test_a_slot_run_carries_every_marked_repo_guard[node-only]` E `AssertionError: guard node
  added to: <the slot's command>`;
  `test_the_lane_helper_lists_the_marked_guards_a_run_does_not_name` E `AssertionError: assert
  ['tests/test_...::test_guard'] == ['file', 'tes...::test_guard']`.
- `guardset-nodeonly` (local, `d4cedd1c`, the two tests by node id: the 4 lane cases and the
  helper test): line 2 `# local-lane repo guards added: 0 (node-only run: not a verify run)`,
  5 passed in 4.39 s, 7 s wall.

{#amendment-3-body}

## What the guards cost on a file run {#guard-cost}

`guardset-cost` (mini rmxtest1, `d4cedd1c`, `--durations=0 tests/test_repo_guards.py`): line 2
`repo guards added: 59`, 820 passed in 626.8 s. Summed from the durations (setup + call +
teardown): 622 s, of which the named file is 28.9 s and the 59 guard nodes 593 s:

| file | s | share |
|---|---|---|
| `test_instruction_units.py` (18 marked tests: sandbox applies of this checkout's units) | 342.9 | 58 % |
| `test_bug212_r4_red.py` (pytestmark: the store-open census) | 113.9 | 19 % |
| `test_hooks_reproducible.py::test_check_classes` | 57.6 | 10 % |
| the other 39 nodes (eight guard files, 30 more census-found tests, the lane-script guard) | 78.6 | 13 % |

The nine files ran in every verify set before this change; the new cost is the 49 census
nodes, about 400 s of it `test_instruction_units.py` and `test_check_classes`. A node-only run
pays none of it.

{#guard-cost-body}

## The confirm's follow-up: fixed-path reads, filtered runs, the lane refusal {#confirm-followup}

rel: implements -> [[bsd-0900-r1-e01aaa82#confirm-bug417-b1]]
rel: implements -> [[bsd-0900-r1-e01aaa82#confirm-bug417-s1]]

bsd-0900's confirm by probe at `861bb287` left 0900-c-B1 open: a guard that reads one repo file
by a fixed path lists no directory, so neither the mark nor the census reached it (bug-399's own
test among them); and a file run with `-k` counted guards pytest then dropped (S1). Master
`49185ff4` merged first (`1fc098e9`, 29.5's `cli/` package with it). {#cf-lead}

- **The read census.** `scanner_nodes` also counts a rooted one-file read (`read_text`,
  `read_bytes`, `open`, so `json.load` of an opened file), in the test or through a helper, the
  path handed down like a walk's. It counts only a read of repo state; exempt, each for its
  reason: a path under `src/` or a code file outside tests/ (`.py`, `.sh`, `bin/`), and a read
  whose text goes to `ast.parse` / `compile` unless the path is a test file, are the module
  under test; a `fixtures` path is test data; the test's own file; `workflow/review-output/` is
  what a run writes (gitignored). A path part the census cannot resolve (`REPO / rel`) counts.
  Path segments resolve through names (the function's, the module's, an imported tests/
  module's), `.parent`, `.parents[k]`, `dirname`.
- **What it found (58, all marked on the test; 118 marked nodes now):** workflow ledgers,
  registries and records (`test_bsd_findings_ledger` 5, `test_gmd_body_anchors` 3,
  `test_task3_6_r9_remedy` 4, `test_plan5_remedy`, `test_t03_load_harness`, the replay records
  in `test_instruction_checks` and `test_instruction_units`); `.claude/` rules, profile, check
  units and the flags file (`test_registry_rule_waits_for_window_two`, the three bug170 tests of
  `test_repo_hooks_in_sync`, `test_builtin`, `test_first_checks_table`,
  `test_gmd_lint_in_a_clone`, `test_post_leg_fixed_on_task_branch`, the task 3.7 curator texts);
  docs, README and the eval artifact (`test_docs_hooks_target`, `test_plan2_remedy`,
  `test_bug179`'s SPEC parity, `test_eval_artifact_cited` 7); `pyproject.toml`
  (`test_declared_python_floor`, `test_version_single_source`, the norecursedirs test); the split
  map (`test_split_module`); other test files (`test_bug253_dev_bin` 4, `test_sandbox_refusal`'s
  conftest read, `test_suite_tiers`, `test_t03_flake_diagnostics`, `test_t0_skip_gate`); the
  `git ls-files` reader `test_single_backend`; and six walkers 29.5's merge brought in unmarked
  (`test_import_layering_census` 4, `test_module_size_census`, `test_task3_7_graph`'s `cli/`
  glob).
- **Seen but exempt (the census's reasons):** the 26 gmd-gate tests (`gmd_gate_tree` parses the
  gate's declared code files), `test_lint_gmd_memdir_fallback` and `test_plan7_10_remedy_r4`'s
  scope test (they read `scripts/lint-gmd.sh`, the script under test), the linter reads of
  `test_gmd_frontmatter_refusal` and `test_gmd_zero_warnings`, `bin/rmxgrep` in
  `test_learn_toggle_hook` and `test_rewriter_wrapper_resolution`, `test_sandbox_refusal`'s run
  log (4), `test_brief_real_daemon`'s own file, and the `src/` reads (templates, `hooks.py`,
  `VERSIONS.json`) of `test_save_state`, `test_task3_7_remedy_r2_meh`,
  `test_install_commands_user_level`, `test_hooks_reproducible`, `test_task3_6_r9_remedy`.
- **Filtered runs (S1).** `run_kind` returns `filtered` for a file run with `-k`, `-m`,
  `--deselect`, `--ignore` or `--ignore-glob` (also `-kexpr`, `--ignore=x`); the helper lists no
  guard and both lanes' line 2 says `repo guards added: 0 (filtered run: not a verify run)`. Node
  ids with `-k` stay `node-only`. lane-verify 1.3.0: verify evidence comes from an unfiltered
  file run.
- **The lane-level refusal.** The lane resolves the sha before the guard step (a bad ref stops
  at `local-lane: bad ref`), so the refusal is reached by a marked file that does not parse at
  the sha: the helper now names it (`repo-guards: <file> does not parse at <sha>`) and the lane
  exits 2 with DID NOT RUN, no slot started. Small; built.

| test | E line (sha, log) |
|---|---|
| `test_the_census_flags_a_planted_unmarked_scanner[unmarked-rooted-reads]` | `AssertionError: assert [] == ['tests/test_...er_test_file']` / `Right contains 4 more items` (`1f124da6`, `guardset-red4`); 5 with the parsed test-file plant (`f6a8b709`, `guardset-red5`) |
| `[unmarked-read-through-a-helper]` | `AssertionError: assert [] == ['tests/test_...tallies_open']` (`1f124da6`, `guardset-red4`; `f6a8b709`, `guardset-red5`) |
| `test_the_lane_helper_lists_the_marked_guards_a_run_does_not_name` | `AssertionError: assert ['file', 'tes...::test_guard'] == ['filtered']` (`1f124da6`, `guardset-red4`) |
| `test_a_slot_run_carries_every_marked_repo_guard[filtered]` | `AssertionError: guard node added to: <the slot's command, '-k nothing tests/test_guard_case.py::test_reads_the_tree'>` (`1f124da6`, `guardset-red4`) |
| `test_a_run_whose_repo_guards_cannot_be_listed_does_not_run` | `assert 'repo-guards: tests/test_broken_guard.py does not parse at' in 'Traceback (most recent call last): … DID NOT RUN'` (`1f124da6`, `guardset-red4`: exit 2 held, the file unnamed) |
| `test_every_repo_wide_scanner_carries_the_repo_guard_mark` | `AssertionError: 58 test(s) read the repo's tree without @pytest.mark.repo_guard` (`09a9ed66`, the change before the marks, `guardset-red6`; the 18 others pass there) |

The exempt plants (`module-under-test-fixture-and-own-file-reads`,
`code-parsed-and-run-output-reads`) are must-pass cases beside them. {#cf-tests}

Open: bug-431 (nothing checks that cited verify evidence comes from a file run) and bug-432
(module-level, fixture, `setup_method` and parametrize-list reads and walks; `WARN_CLASSES` in
`test_gmd_zero_warnings` is a module-level linter read, exempt as code anyway) are rows, not this
branch. Templates under `src/` are exempt by the lead's "outside the module under test": a
template-only change selects its content tests only through the task's own tests and the marked
template guards (`test_template_versions`, the drift tests). {#cf-open}

{#confirm-followup-body}

## Self-audit {#self-audit}

```
1 real:     the verify ran through this clone's own lane-local.sh and lane-mini.sh at 6ad438ac
            (logs guardset-verify-local, guardset-verify-mini): each log's second line counts the
            guards it added, and the guard tests ran beside the named files.
2 wiring:   test_a_slot_run_carries_every_marked_repo_guard runs scripts/lane-local.sh (fake sudo
            only) on a committed throwaway checkout and reads the slot's command and log.
3 census:   pytest runners in scripts/: lane-local.sh, lane-mini.sh (verify lanes, both changed),
            sandbox-proof.sh, test-lane-user.sh, test-lane-vm.sh (the 23.0 tier lanes and the
            sandbox proof, not verify lanes; left as they are). Guard references in live texts:
            lane-verify, ch-builder.local.md, ch-runner.local.md (changed); the packaged brief
            and ch-builder say "the project's repo-wide guards" (true as written). The memory
            feedback_verify_set_includes_repo_guards still lists names: the lead's to amend.
4 bound:    the helper reads git grep + one git show per marked file at the sha (under 1 s).
            The cost moves into the run: every verify run now also runs the 59 marked nodes.
5 busy:     N/A: no daemon on the lane-side path; the guards themselves run as before.
6 guard:    the census fires on an unmarked tree walk (planted: by name, by relative path,
            through a support module's default, through a parameter); the lane source guard
            fires on a lane that drops the helper call (planted).
7 loud:     an unreadable sha: the helper exits 1 naming it (tested), and the lane prints
            "the repo-wide guards at <sha> could not be listed ... DID NOT RUN", exit 2.
8 handoff:  the memory's guard list (lead); the tier lanes test-lane-user/vm.sh do not add
            guards (not verify lanes).
9 measure:  64 unmarked at base, 0 after; 59 marked nodes.
10 power:   the three E lines above at their shas; the census plants 7 cases.

The confirm's follow-up (#confirm-followup):
1 real:     the verify set ran through this clone's lane-mini.sh / lane-local.sh at the head,
            file-level, so the 118 marked nodes rode (#cf-verify); line 2 counts them.
2 wiring:   the filtered and refusal cases run scripts/lane-local.sh on a committed checkout
            (fake sudo only) and read the slot's command, the log's line 2, the exit and stderr.
3 census:   readers: read_text, read_bytes, Path.open, open(), io/os/gzip... .open; the same
            flow as walks (body, helper, argument, default, nested function). Lanes that build
            pytest args: lane-local.sh, lane-mini.sh (both changed: the `filtered` note).
            Filter options: -k, -m, --deselect, --ignore, --ignore-glob.
4 bound:    the helper adds one ast pass per tests/ file (census only); at lane time one
            git grep + git show per marked file, as before.
5 busy:     N/A: no daemon on the lane-side path.
6 guard:    each new rule has a planted case that fails without it (#cf-tests); the exempt rules
            have must-pass plants; the census over the live tree failed with 58 at 09a9ed66.
7 loud:     an unparsable marked file is named on stderr and the lane refuses (exit 2,
            DID NOT RUN); a filtered run says on line 2 that it is not a verify run.
8 handoff:  bug-431 and bug-432 are rows (the lead's); nothing else handed off.
9 measure:  58 unmarked readers at 09a9ed66, 0 at 72b259fa; 132 census-seen, 118 marked nodes.
10 power:   the six E lines in #cf-tests at 1f124da6, f6a8b709 and 09a9ed66.
```

{#self-audit-body}
