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
```

{#self-audit-body}
