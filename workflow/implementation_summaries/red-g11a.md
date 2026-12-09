---
gmd: "0.1"
id: red-g11a-notes
title: "G11a RED notes: seen-failing and fixed-is-reachable (bug-454 = 0902-r1-B1, bug-469, bug-685), each case and its E line at the RED sha"
tags: [red, bug-fix-group, checks, seen-failing, fixed-is-reachable, g11a]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-08
---

# G11a RED notes {#root}

rel: implements -> [[agent-brief-red-g11a]]
rel: evidence-for -> [[bug_registry#bug-454]]
rel: evidence-for -> [[bug_registry#bug-469]]

Branch `red-g11a`, base `74f1ff34`. Tests at `6910a1e2`: 13 new `test_builtin` cases in
`tests/test_instruction_checks.py` (`_AC7`, the fixtures `_OLD_SUMMARY*`, two fixed-is-reachable
merge branches). No `src/`, `scripts/` or unit change; no new test function. Lane run
`red-g11a-red` (mini, `rmxtest1`, `LANE_GUARDS=1`): `8 failed, 960 passed, 1 xfailed in
1033.14s`. 7 failures are the RED cases below; the 8th is a repo guard outside this work
([[#outside]]). {#summary}

## Orient {#orient}

- Memory recall: the mod's `memory_recall` timed out (daemon busy, 25 s); nothing read from it.
- Context (code read in the clone): `builtin_seen_failing` reads every summary the range adds
  or changes whole (`checks.py:1446`); `_short_row_error` / `_error_text` take the last other
  cell as the error when no cell starts with `E`; `builtin_fixed_is_reachable` counts a row
  newly fixed only when it differs from every parent (bug-630, `215cd81f`).
- Registry: bug-418 (the no-error words; bug-454 repeats its mechanism), bug-630 and bug-636
  (merge parents), bug-574 and bug-637 (the survivor scan), bug-685 and bug-469 as briefed.
  {#orient-body}

## The cases and their E lines at 6910a1e2 {#cases}

Must stop, failing at the RED sha for the reason named:

- bug-454: `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-short-in-table-row-ac-cell] E AssertionError: M10: seen-failing/test-named-short-in-table-row-ac-cell was let through (exit 0)`
- bug-454: `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-in-table-row-ac-cell] E AssertionError: M10: seen-failing/test-named-in-table-row-ac-cell was let through (exit 0)`
- bug-454: `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-in-table-row-description-cell] E AssertionError: M10: seen-failing/test-named-in-table-row-description-cell was let through (exit 0)`
- bug-454: `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-short-in-table-row-description-cell] E AssertionError: M10: seen-failing/test-named-short-in-table-row-description-cell was let through (exit 0)`
- bug-469: `tests/test_instruction_checks.py::test_builtin[fixed-is-reachable/branch-into-master-sha-off-history] E AssertionError: M10: fixed-is-reachable/branch-into-master-sha-off-history was let through (exit 0)`

Must pass, failing at the RED sha for the reason named:

- bug-685: `tests/test_instruction_checks.py::test_builtin[seen-failing/changed-summary-old-resolved-survivor] E AssertionError: seen-failing/changed-summary-old-resolved-survivor: seen-failing failed on its passing state` (the stop names the old `| V5 … | **survived** (203 passed)` row; the branch changed only the `rel:` line)
- bug-685: `tests/test_instruction_checks.py::test_builtin[seen-failing/added-line-survive-word-in-anchor-id] E AssertionError: seen-failing/added-line-survive-word-in-anchor-id: seen-failing failed on its passing state` (the stop names the added M3/M5 line, whose only survive word is in its anchor id)

{#cases-red}

## Guards that pass at 6910a1e2, and their mutants for GREEN {#guards}

| case | row | passes at RED sha | the over-wide fix it catches |
|---|---|---|---|
| `seen-failing/test-named-in-table-row-ac-and-e-cell` (pass) | bug-454 | yes | a row naming an AC id (`AC-\d+`) refused outright |
| `seen-failing/test-named-in-table-row-exception-cell-before-ac` (pass) | bug-454 | yes | the error read from the last other cell only (the AC id), or only an `E `-prefixed cell |
| `seen-failing/test-named-short-in-table-row-exception-cell-before-ac` (pass) | bug-454 | yes | the same mutants, in `_short_row_error` |
| `seen-failing/test-named-in-table-row-plain-error-cell` (existing, pass) | bug-454 | yes | only an `E `-prefixed cell is an error |
| `seen-failing/changed-summary-added-survivor-row` (stop, naming the added row) | bug-685 | yes | (a) `_range_summaries` drops changed summaries (`--diff-filter=A`); (b) only the added lines scanned without their table's header, so the added row reads as a header |
| `fixed-is-reachable/master-into-branch-stale-local-master` (pass) | bug-469 | yes | rows judged against the merge base on both sides (master's side judged as the branch's), or bug-630 reverted (`parent_rows[:1]`) |
| `fixed-is-reachable/branch-into-master-sha-on-branch` (pass) | bug-469 | yes | reach judged from the first parent (master's pre-merge head) only |

The plain commit writing such a row is held by the existing `fixed-is-reachable/sha-not-ancestor`
(on master) and `fixed-is-reachable/sha-ancestor-on-task-branch` (on a task branch); no new case.
The mutants are not run here: they are the mutation loop's, after GREEN. {#guards-body}

## Findings for the lead {#findings}

- **bug-469's sightings are the deployed build.** bug-630's fix `215cd81f` (master, 2026-12-07)
  makes a master-side fixed row pass; the deployed `~/refmatrix` is 0.93.2 at `c7977350`, which
  does not hold it (`git merge-base --is-ancestor 215cd81f c7977350` exits 1). Run through the
  clone's `checks.py`, `builtin_fixed_is_reachable` on the seen merges `b9f3130a`, `5be4fe80`,
  `1b97c3f2`, `66ca03b3`, `f960b5d3` returns `[]`. The dev tree's defect left is the reverse:
  bug-630's rule means the lead's merge never judges a row the branch wrote (the off-history
  case above). {#f-469}
- **bug-685's quoted lines do not trip at HEAD.** `recorded_survivors` returns `[]` for
  `- 19 mutants were run: 16 killed, 3 survived.` and for `All 19 batch-2 mutants are now
  killed. {#fold2-survivors-body}` (neither names a mutant id). Re-run on the 35.0 merge range
  (`98cc2bc7^1..98cc2bc7^2`), the scan reports 7 mutation-table rows of
  `task-I1.c-first-denies.md` (V5, C1, W1, B1, S3b, W1, H2) and `task-t0.8-bug196.md:109`
  (the M8.1 line). The anchor case therefore adds a mutant id beside the anchor. {#f-685}
- **A sibling of bug-685, not tested:** `declared_kinds` and the E-line entries read the same
  whole changed summaries (`checks.py:1446-1449`), so an old summary declaring `kind: bug fix`,
  touched by a feature merge, would exempt that merge's new tests. Read from the code, not run.
  My pick: a row for the lead, not this group's tests. {#f-sibling}

{#findings-body}

## Outside this work {#outside}

`tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src` (a repo guard joined by
`LANE_GUARDS=1`): `E AssertionError: stale phase language in src/: … src/refmatrix/handoff.py:1982:
'not yet': # append (an alert not yet said keeps its ALERTS: line), fresh past the cap`. The line
came in with `8540473f`; logged nothing (L599). {#outside-body}

## Self-audit {#self-audit}

```
SA-1 real:     tests drive the generated commit-msg hook (`rmx rules check`) through real
               `git merge` / `git commit` in a sandbox repo; lane log red-g11a-red
SA-10 power:   the 7 cases in #cases fail at 6910a1e2 on their M10 / passing-state E lines
SA-8 handoff:  the declared-kind sibling -> the lead (#f-sibling); mutants -> GREEN (#guards)
```

{#self-audit-body}

## A1: RED of bsd-g11a's round {#a1}

rel: implements -> [[agent-brief-red-g11a#amendments]]
rel: evidence-for -> [[bsd-g11a-92b08e4b#b1]]
rel: evidence-for -> [[bsd-g11a-92b08e4b#b2]]

`red-g11a` merged green-g11a's head `92b08e4b` (`4ab124f2`); `af854fab` brings the report and
its brief from master so the A1 edge resolves; the 30 cases are at `cc893331`, beside the first
wave in `tests/test_instruction_checks.py` (`_AC7`, `_DESCRIPTIONS`, `test_builtin`). Lane run
`red-g11a-a1` (mini, `rmxtest1`, `LANE_GUARDS=1`): `28 failed, 973 passed, 1 xfailed in
1079.64s`. 27 failures are the cases below; the 28th is the same repo guard as the first
wave (`handoff.py:1982`, [[#outside]]). Every case's stop or pass was read from its block in
the log: each B1 pass case is stopped with "is named with an E line that names no error"
quoting its own row, each B2 pass case with "bug-001 newly read fixed in a commit that is not
on master". The run carried the repo guards (`LANE_GUARDS=1`, as A1's dispatch asked): it
started at 16:11 and finished before L609 ("a RED run passes `LANE_GUARDS=0`") reached this
agent, so it was not re-run; the guards' one failure is outside this work. {#a1-lead}

Seen failing at the merge, `tests/test_instruction_checks.py::test_builtin[<case>]`:

- B1, real notes rows that must pass, each `E AssertionError: seen-failing/<case>: seen-failing failed on its passing state`:
  `seen-failing/real-red-331-e-column` (red-331.md:39), `seen-failing/real-red-331b-e-lane-column`
  (red-331b.md:38), `seen-failing/real-red-354-e-column` (red-354.md:61),
  `seen-failing/real-green-342-killed-by-in-name-cell` (green-342.md:108, the lead's
  `536f1731` text), `seen-failing/real-green-331-e-in-name-cell` (green-331.md:272),
  `seen-failing/real-green-354-e-in-name-cell` (green-354.md:122).
- 0902-r1-B1's description plants that must stop (a table with no E column), each
  `E AssertionError: M10: seen-failing/<case> was let through (exit 0)`:
  `seen-failing/description-{fails-a-row,asserts,must-fail,failing-state,raises}-{node,short}`
  (10 cases; the AC-id forms are the first wave's).
- S1, each `E AssertionError: M10: seen-failing/<case> was let through (exit 0)`:
  `seen-failing/prose-its-e-line-is-elsewhere`, `seen-failing/prose-e-before-the-node`,
  `seen-failing/table-row-not-an-xfail`, `seen-failing/prose-not-renamed`.
- S2, each `E AssertionError: M10: seen-failing/<case> was let through (exit 0)`:
  `seen-failing/prose-e-bare-pass`, `seen-failing/prose-e-emphasised-pass`.
- B2, merges that must pass, each `E AssertionError: fixed-is-reachable/<case>: fixed-is-reachable failed on its passing state`:
  `fixed-is-reachable/red-into-green-after-green-merged-master` (S3),
  `fixed-is-reachable/green-into-red-after-green-merged-master` (S3b),
  `fixed-is-reachable/red-into-green-after-red-merged-master`,
  `fixed-is-reachable/green-into-red-after-red-merged-master`,
  `fixed-is-reachable/clone-of-clone-merges-dev-master-through-fetch-head` (S2: a second
  real clone made with `git clone` under the sandbox's `mkdtemp()`, fetched into FETCH_HEAD).

{#a1-red}

Guards that hold at the merge, for GREEN's fix to keep:

| case | holds at `cc893331` | the over-wide fix it catches |
|---|---|---|
| `seen-failing/real-red-331-e-column-emphasised-pass` (stop; red-331.md:54) | stopped | a column read that takes `*pass* at 825664a2` as the error, the no-error words not taught bare `pass` and emphasis |
| `fixed-is-reachable/octopus-one-branch-sha-off-history` (stop, S5) | stopped | only the second parent judged on the trunk |
| `fixed-is-reachable/red-through-green-sha-off-history` (stop, S6) | stopped | no branch side at the lead's merge either (bug-630's rule alone) |
| `fixed-is-reachable/branch-into-master-sha-off-history` (stop, S4; first wave) | stopped | the same |

{#a1-guards}
