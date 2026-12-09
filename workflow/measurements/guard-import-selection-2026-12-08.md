---
gmd: "0.1"
id: guard-import-selection-2026-12-08
title: "Guard selection by import closure: measured, saves nothing; do not build"
tags: [measurement, lanes, guards, chg-guards, 0.94.0]
metadata:
  node_type: measurement
  created: 2026-12-08
---

# Guard selection by import closure (chg-guards A1) {#root}

rel: implements -> [[agent-brief-chg-guards#amendments]]
rel: depends-on -> [[chg-guards#change]]

**Recommendation: do not build it.** A code guard could be added only when the diff touches a
`refmatrix` module in its import closure. Measured safely, that changes no selection on any of
23 merged branches and saves 0 minutes. Two facts decide it:
- 133 of the 144 guards run a subprocess, which reaches all of src/.
- `tests/conftest.py` imports `refmatrix.cli`, `daemon` and `launchctl` for every test, and
  their closure is 113 of the 124 src modules.

The time is in a few guards, not in the selection ([[#time]]). {#lead}

Script: `workflow/measurements/guard-import-selection-2026-12-08.py`, run as
`python3 <it> /Volumes/littlebig/refmatrix-chg-guards 1a4d5ce2 /Users/tholley/claude_tools/refmatrix <out.json>`.
It is read-only: git object reads and file reads. Guard set and labels are chg-guards at
`1a4d5ce2`, 144 guards. Durations come from the lane run `chg-guards-a1-durations` at
`1a4d5ce2`: every guard alone, `--durations=0`, mini `rmxtest2`, 977 passed, 1 xfailed in
998.54 s.

## 1. Each guard's code reach {#reach}

The closure is computed per test file, which over-approximates per test. It is the union of:
- every refmatrix module the file, its tests/ imports (transitive) and conftest.py import;
- the src import closure of those modules.

A file that uses `subprocess`, `sys.executable`, `os.system` or `runpy`, or loads a scripts/
file by path, itself or through a tests/ helper, reaches all of src.

| variant | src modules | reach all of src | narrow (< half of src) | median | min |
|---|---|---|---|---|---|
| `safe` (lazy imports inside functions count: src's calls are not traced) | 124 | 133 of 144 | 0 | 124 | 113 |
| `top` (module-level imports only; not safe) | 124 | 133 of 144 | 11 | 124 | 54 |

- **Why the subprocess cases:** they come through helpers: `instruction_units_support.py`
  (45 guards), `held_writer.py` (38), `gmd_gate_tree.py` (17), `test_mod_gates.py` (8) and
  `task21_1_support.py` (7).
- **The 11 other guards:** none falls below 113 modules under `safe`. Conftest's floor alone
  is 113.
- **Outside every safe closure:** `refmatrix.cli.__main__`, `embed_worker`, `modgen` and the
  eight `refmatrix.templates*` package `__init__`s. A diff that touches only these is the
  whole of what import-closure selection could ever skip. {#reach-body}

## 2. Selection counts {#counts}

Counts are guards added, out of 144, for each branch's own diff (merge base to the merged
tip). The rules compared:
- `built`: chg-guards as merged.
- `fixed`: built, with a changed src/ path also counting as code (the template hole, [[#hole]]).
- `safe`, `top`: `fixed` with the code rule narrowed to the closure. A src module change adds
  a code guard whose closure holds that module. A src/ data or template change adds the guards
  whose closure holds a module that reads packaged data. Other code paths are unchanged.

| branch (merge) | paths | src .py | built | fixed | safe | top | guard min (fixed = safe) |
|---|---|---|---|---|---|---|---|
| fix-719 (`9b4bd769`) | 51 | 0 | 142 | 142 | 142 | 142 | 16.5 |
| fix-g23 (`0a31cacf`) | 12 | 2 | 141 | 141 | 141 | 141 | 16.5 |
| chg-texts (`2db3faf3`) | 46 | 0 | 63 | 143 | 143 | 143 | 16.5 |
| bsd-cf2 (`c45a7adf`) | 7 | 0 | 23 | 23 | 23 | 23 | 4.2 |
| green-cf2 (`69b348ef`) | 27 | 11 | 144 | 144 | 144 | 144 | 16.5 |
| rep-scope (`21247643`) | 14 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| chg-guards (`af738c29`) | 54 | 0 | 144 | 144 | 144 | 144 | 16.5 |
| lbl-ext (`16e1c83c`) | 1 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| lbl-ext (`6ba0e5f4`) | 4 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| bsd-265 (`d581c7f9`) | 4 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| green-265 (`2cef755a`) | 47 | 11 | 142 | 142 | 142 | 142 | 16.5 |
| rep-scope (`84528f78`) | 9 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| chg-rounds (`826215b4`) | 6 | 1 | 140 | 140 | 140 | 140 | 16.5 |
| bsd-g11a (`a3cc04d2`) | 4 | 0 | 21 | 21 | 21 | 21 | 4.2 |
| green-g11a (`4eea323f`) | 12 | 1 | 142 | 142 | 142 | 142 | 16.5 |
| chg-l610-limits (`850df5ac`) | 11 | 2 | 141 | 141 | 141 | 141 | 16.5 |
| fix-g9 (`ffa97476`) | 5 | 0 | 140 | 140 | 140 | 140 | 16.5 |
| fix-719 (`d7abc65a`) | 12 | 0 | 39 | 39 | 39 | 39 | 10.7 |
| fix-g5 (`feb9b823`) | 8 | 4 | 140 | 140 | 140 | 140 | 16.5 |
| fix-g8 (`d8528c8b`) | 7 | 1 | 140 | 140 | 140 | 140 | 16.5 |
| arch-cf2a (`39b0a4b5`) | 2 | 0 | 23 | 23 | 23 | 23 | 4.2 |
| fix-g1 (`33712501`) | 6 | 3 | 140 | 140 | 140 | 140 | 16.5 |
| chg-sw (`23c23e7f`) | 4 | 2 | 140 | 140 | 140 | 140 | 16.5 |

The closure rules equal `fixed` on all 23 branches, even the unsafe `top`.

Branches with 0 src `.py` changes still get about 140 guards. Their diffs touch other code
paths: scripts/, a tests/ fixture, a conftest. Those add every code guard under every rule
here, and the closure changes nothing for them.

The counts use today's guard set and labels for every branch. {#counts-body}

## 3. Safety {#safety}

The input is every guarded lane log of the last 30 days (line 2 "repo guards added: N", N > 0)
under the dev tree's and the littlebig clones' `workflow/review-output/`. Each FAILED or ERROR
node that was a marked guard at the run's sha is one row: 83 rows, 60 distinct (sha, node), 12
distinct guards. For each row the script asks whether each rule adds that guard for that run's
diff: `git merge-base master <sha>`..`<sha>` in the log's own repo, judged with today's labels
and closures.
- 19 rows had no base or an empty diff (a run on master), so every rule adds every guard.
- 63 rows were judged.

| rule | misses |
|---|---|
| built | 1 |
| fixed | 1 |
| safe | 1 |
| top | 1 |

**The one miss, the same for every rule:** `red-g11a-red` at `6910a1e2`,
`tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src`. That branch changed one
path, `tests/test_instruction_checks.py`. The guard was already red on master: bug-701, "fails
at master", `src/refmatrix/handoff.py:1982`. No diff-based rule can add a guard for drift the
branch did not make. `LANE_GUARDS=all` on the nightly is what catches it.

Every other failing guard is added by every rule. Caveat: a clone's `master` is the one it was
dispatched from, so a stale base can widen a diff. That favours selection, and the one row a
narrow diff could miss is the bug-701 row above. {#safety-body}

## 4. Time {#time}

- **All guards:** 990 s of durations, 16.5 min serial on the mini.
- **A typical final run under `fixed`:** 12 of the 23 branches touch code outside tests/ and
  carry all 16.5 min. Text-only branches carry 4.2 min (21 to 23 guards); fix-719's first
  merge carried 10.7 min. Median 16.5 min, mean 11.9 min.
- **Import closure saves 0 min.** The median and mean are the same under `safe` and `top`.
- **Where the time is:** eight guards take 663 s, 67% of it:

| guard | duration |
|---|---|
| `test_instruction_checks.py::test_builtin` | 181 s |
| `test_instruction_units.py::test_this_checkouts_local_units` | 103 s |
| `test_instruction_units.py::test_first_denies_fire_and_pass` | 101 s |
| `test_instruction_units.py::test_packaged_unit_fixtures` | 77 s |
| `test_hooks_reproducible.py::test_check_classes` | 65 s |
| `test_gmd_attributes_sections_views.py::test_every_real_pop_section_round_trips` | 48 s |
| `test_instruction_units.py::test_first_skills_gate` | 46 s |
| `test_git_hooks_and_store_guard.py::test_a_hanging_git_raises_the_check_error_within_the_timeout` | 42 s |

Making those faster, or running the guards in parallel, is the lever. The selection is not.
{#time-body}

## The template hole in chg-guards as merged {#hole}

`af738c29` merged chg-guards with a hole: a template-only diff does not add the guards that
render templates through code. The `built` and `fixed` columns differ only on chg-texts, 63 vs
143, and the 80-guard drop there is that hole, not a saving. Examples:
- the three `test_repo_hooks_in_sync.py::test_bug170_*` comparisons;
- `test_this_checkouts_agents_reach_their_overlays`.

Cause: a changed path under src/refmatrix/templates/ counts as process only, and the census
does not count a read under src/. The fix: a changed src/ path also counts as code. Raised with
the lead on 2026-12-08; not fixed here, since A1 builds nothing. {#hole-body}
