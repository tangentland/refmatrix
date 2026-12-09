---
gmd: "0.1"
id: chg-guards
title: "chg-guards: label the repo guards code / process and add them to a final run by what the branch's diff changed"
tags: [implementation-summary, change, lanes, guards, 0.94.0]
metadata:
  node_type: summary
  created: 2026-12-08
---

# chg-guards: the repo guards run by what changed {#root}

rel: implements -> [[agent-brief-chg-guards#root]]

kind: change

Branch `chg-guards`, from master `2db3faf3`. The brief is green-0940cf's A5, which was never
started. The lanes as fix-719 left them: L608 put every guard on a task's run, and L609 kept
them to the final run, at 14-19 min a run. {#lead}

## Orient {#orient}

- Memory recall: `feedback_verify_set_includes_repo_guards` and `reference_isolated_test_lanes`.
  Both are consistent with L608 and L609.
- Context lookup: `scanner_nodes` is in `scripts/repo-guards.py`, named in `fix-guard-set` and
  green-0940cf `#amendments`.
- Registry: bug-417 (the mark), bug-648 (the marker text), bug-701 and bug-720 (the lanes). No
  row on guard selection by diff. {#orient-body}

## The change {#change}

1. **Labels.** `@pytest.mark.repo_guard("code")`, `("process")` or `("code", "process")`.
   `areas` gives the area of a path:
   - `code`: src/, tests/, scripts/, bin/, eval/, tools/, mod/, .claude-plugin/ and
     pyproject.toml.
   - `process`: workflow/, .claude/, docs/, .gmd/, a top-level `.md`, and the template texts
     under src/refmatrix/templates/ (its `.py` files are code).
   - Both: a path in neither area, and a read the census cannot resolve.

   All 144 marks in 37 files were relabelled from the census: 72 `code`, 4 `process`, 68 both.
   Four of the `code` guards are ones the census cannot see; they were labelled by hand after
   reading them: the two
   synthetic census-scanner tests, the bug-208 atomic-write guard, and the mini wait default.

   `tests/test_repo_guards.py`'s census now also runs `label_gaps`, which fails:
   - a mark with no label, or with a label not in `LABELS`;
   - a seen read whose area its labels lack (`scanner_reads`, which records each read's path
     as a prefix and suffix);
   - a guard that runs repo code (`exercisers`: it uses an import of refmatrix, tests,
     subprocess or importlib, or takes a fixture) and lacks `code`. A code change can turn
     such a guard red whatever it reads: a generated-file comparison, a lint over the docs.

   10 planted cases cover both directions: 9 flagged, 1 clean.
2. **By the diff.** `repo-guards.py` reads `git merge-base master <sha>`..`<sha>` and takes a
   guard (`select`) when the diff changes:
   - its own file, a tests/ module its file imports, or a `conftest.py`;
   - for a `code` guard, any code path outside tests/, or a tests/ file that is not a module.
     The code a guard runs is not traced, so that part fails closed.
   - for a `process` guard, a process path under one of its seen process reads. When the
     census sees none of its reads, any process path counts.

   `--all` takes every guard. So do a branch with no merge base with master and a run of
   master itself (an empty diff). Line 2 names the base, the count and why, for example
   `# local-lane repo guards added: N by scripts/repo-guards.py (diff 2db3faf3..605b7d96: 53
   paths changed (code+process); 144 of 144 marked guards, 4 already named)`. `--explain`
   lists the path that added each guard. The census is scoped to the guards' files and what
   they import, and runs only when a process path changed: 0 s for a code-only diff, about
   11 s otherwise.
3. **Modes.** `LANE_GUARDS` unset means by the diff, `all` means every guard, `0` means none.
   Any other value, the old `1` among them, is refused before a slot or the mini is reached:
   exit 2, DID NOT RUN. Both lanes pass `--all` for `all` and parse the helper's lines. The
   why text is filtered to plain characters, since it lands in the slot's command and in the
   mini's heredoc.
4. **Nightly.** `scripts/nightly-suite.sh` runs lane-mini with `LANE_GUARDS=all`. Its `tests/`
   argument already selects every guard, so the mode does not change which tests run. It makes
   line 2 say `every guard` where it would otherwise say "no change against master".
5. **Texts.**
   - `lane-verify` 5.1.0 → 5.2.0: the description and item 2. The checklist first compiled to
     2,069 B against the 2,000 B inject cap, so item 2 was cut until it compiled.
   - CLAUDE.md rule 9, operating-rules `#lanes`, and a process-v2 line after L609.
   - The conftest marker text, and the ch-builder and ch-runner overlays.
   - Generated with the clone's `hooks.render_artifacts` under a throwaway HOME: their
     `-local` skills and `rmx-instructions.json`. Only those three files were kept; the other
     29 differing files are stamp churn. `check_artifacts` returns `ok True`.
   - The fake ssh's mock-registry row: it now keeps the slot script it is sent.

   No packaged template names the guards, so no VERSIONS row applies. {#change-body}

## Census of sites {#census}

- Readers of the mark: `repo-guards.py` (`marked_labels`, `select`, `main`), `lane-local.sh`,
  `lane-mini.sh`, `nightly-suite.sh`, `tests/test_repo_guards.py` and
  `tests/test_test_lanes.py`.
- Texts that name `LANE_GUARDS`, from a grep over CLAUDE.md, `.claude/`,
  `src/refmatrix/templates/`, operating-rules, ORCHESTRATION, process-v2 and docs/. Each one
  was changed above except:
  - the ch-architect overlay (RED with `LANE_GUARDS=0`, unchanged);
  - ADR 0007 (it names the guards as project facts only).
- The `_LANE_GUARDS_TEST` guard now allows `0` and `all`. Its planted `= 1` case still fires.
  {#census-body}

## Before and after {#before-after}

Before: line 2 of each run of record. After: `select` with the labels at this branch, on each
branch's own diff against its merge base:

| branch | paths changed | before (added) | after (of 144) | what adds them |
|---|---|---|---|---|
| fix-719 (`2cad01cf`) | 51 | 116 | 142 | `scripts/checks/impressions-cap.sh` (code) 102, `.claude/PROJECT_PROFILE.md` 36 |
| fix-g23 (`b84c1c28`) | 12 | 144 | 141 | `src/refmatrix/cli/state_cmds.py` (code) 119, `docs/INTEGRATION.md` 21 |
| chg-texts (`09f613cf`) | 46 | 88 | 63 | `.claude/PROJECT_PROFILE.md` 36, `VERSIONS.json` 14, own files 3 |

"Before" counts exclude guards whose file the run already named; "after" counts every chosen
guard, so the columns are not exact twins. A branch with any code change outside tests/ still
gets about all of them, because 140 of 144 guards carry `code`. The saving is on text-only
branches: chg-texts would have run 63 guards, not 144. Label-level overlap alone, as briefed,
saves nothing on these three: each touches tests/ or src/ and workflow/. This was asked as
L562 (scope), with options (a), (b) and (c). There was no answer by the report. Option (b) is
what is built. {#before-after-body}

## The lead's ruling {#ruling}

The lead's answer to the ask (brief `420f6321`) is option (b), not (c). A branch's own summary
or brief counts as a changed path. The table above is (b), as built.

**Text paths:** built as ruled. A guard is added when the diff touches one of its seen reads,
and when the census sees none of its reads, any text path adds it.

**Code paths:** stricter than the ruling, so it fails closed. The ruling adds a guard when the
diff touches one of its seen code reads. As built, any code path outside tests/ adds every
`code` guard, whatever reads the census sees. A `code` guard runs repo code that the census does
not trace: a src/ change can break a guard that only walks tests/.

**The two guards with no seen read** carry `code` and are added the same way:
`test_savestate_subfolder.py::test_bug208_guard_every_save_state_write_goes_through_the_atomic_helper`
and the file-marked `test_verb_parity.py`. Checked with `select` at `e831b2ad`:

| changed path | either guard added? |
|---|---|
| `src/refmatrix/verbs.py` | yes, (code) |
| its own file | yes |
| `tests/conftest.py` | yes |
| `docs/INDEX.md` | no |
| `tests/test_other.py` | no |

{#ruling-body}

## A1 and bug-722 {#a1}

- **A1:** guard selection by import closure was measured, and the result is do not build. It
  changes no selection on 23 merged branches and saves 0 min. The one miss in 30 days of guard
  failures is bug-701's master drift, which every diff rule misses. See
  [[guard-import-selection-2026-12-08]].
- **bug-722 (the lead's Correction):** a template-only diff added no guard that renders the
  templates. `changed_areas` now counts a changed path under `src/` for code too.
  - The new case is `test_a_run_takes_the_guards_its_branch_diff_can_turn_red[template-text-only]`.
    It failed first at `e67f82b0` (`chg-guards-722-red`, `LANE_GUARDS=0`) with
    `E AssertionError: ('# diff 359962b9..7eaa1728: 1 paths changed (process); 1 of 5 marked
    guards, 0 already named', ['tests/test_g.py::test_unseen_process_guard'])`.
  - Fixed in `2363f6f6`. On master's guards, `select` on a diff of
    `src/refmatrix/templates/skills/brief/SKILL.md` now adds 141 guards, the three
    `test_bug170_*` and `test_this_checkouts_agents_reach_their_overlays` among them (39
    before).
  - The run of record is [[#a1-run]].

{#a1-body}

## bug-722 run {#a1-run}

- **`chg-guards-722-final` at `218e4fbb`**, with the default guards. Line 2: `140 by
  scripts/repo-guards.py (diff 2db3faf3..218e4fbb: 57 paths changed (code+process); 144 of 144
  marked guards, 4 already named)`. Tally: **1 failed, 1044 passed, 1 xfailed in 1071 s**.
  - The one failure was my new expectation, not the fix: `[code-only]` E `AssertionError: #
    diff ...: 1 paths changed (code); ...`. The test expected `code+process` for any `src/`
    path, but a src module reads `code`.
  - Corrected in `12b18c3e`, a one-line test change.
- **`chg-guards-722-final2` at `12b18c3e`**, the fix surface: `tests/test_repo_guards.py` with
  `LANE_GUARDS=0`: **33 passed**, `exit 0`. The 140 guards passed at `218e4fbb`, and the only
  change since is that test line.
- **Run of record: `chg-guards-722-guarded` at `779decdd`**, the fix surface
  (`tests/test_repo_guards.py`) with the default guards, on a local slot (the mini fell back,
  bug-720): **1009 passed, 1 xfailed in 875 s**, `exit 0`.

{#a1-run-body}

## Tests and runs {#tests}

- `chg-guards-dev1` at `3521a623`, `LANE_GUARDS=0`, `test_repo_guards.py` and
  `test_test_lanes.py`: **1 failed, 69 passed**. E `subprocess.CalledProcessError: ... 'commit',
  '-q', '-m', "the task's change"]' returned non-zero exit status 1`. The failing-guard case
  changed `src/touch.py`, but the fixture's `src` is a link to the checkout's (`sht.build`), so
  nothing was committed. `605b7d96` moves the change to `scripts/touch.sh`, and `_branch_repo`
  refuses a `src/` change.
- `chg-guards-dev2` at `605b7d96` (the fix surface, that node): **1 passed**.
- Final run: [[#final-run]]. {#tests-body}

## Final run {#final-run}

**Run of record:** `chg-guards-final` at `918d13be` on the mini (`rmxtest1`), with the
default guards: `test_repo_guards.py` and `test_test_lanes.py`. Line 2 reads `# mini-lane repo
guards added: 140 by scripts/repo-guards.py (diff 2db3faf3..918d13be: 54 paths changed
(code+process); 144 of 144 marked guards, 4 already named)`. Tally: **1044 passed, 1 xfailed
in 1071.06s**, `exit 0`. The run was started in the background and watched in the turn.
{#final-run-body}

## Self-audit {#self-audit}

```
SA-1 real:     scripts/repo-guards.py --explain . HEAD tests/test_repo_guards.py tests/test_test_lanes.py
               -> "# diff 2db3faf3..605b7d96: 53 paths changed (code+process); 144 of 144 marked
               guards, 4 already named", each node followed by the path that added it
               (scripts/lane-local.sh (code)); at master 2db3faf3 -> "# no change against master
               at 2db3faf3 (a run of master): every guard, 144 of 144 ..."; the lane's own line 2
               in chg-guards-final's log, "(diff 2db3faf3..918d13be: 54 paths changed ...)"
SA-10 power:   N/A: a change, no red run (L413-L415). The guards it adds plant their must-fail
               cases: test_the_label_census_flags_a_planted_label_that_does_not_cover_the_guard
               (9 flagged plants, 1 clean), the _LANE_GUARDS_TEST guard's planted = 1 opt-in
SA-8 handoff:  the L562 ask on the selection granularity (#before-after) is open for the lead;
               the code a guard runs is not traced (a code change outside tests/ takes every
               code guard), defined in select's docstring; the nightly's `tests/` already ran
               every guard (#change item 4)
```

{#self-audit-body}
