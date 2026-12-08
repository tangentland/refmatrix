---
gmd: "0.1"
id: green-g11a
title: "green-g11a GREEN summary: fix group G11a in seen-failing and fixed-is-reachable (bug-454 = 0902-r1-B1, bug-469, bug-685; bug-700 folded)"
tags: [implementation-summary, green, bug-fix-group, checks, seen-failing, fixed-is-reachable, g11a, 0.94.0]
metadata:
  node_type: implementation-summary
  kind: feature
  created: 2026-12-08
---

# green-g11a GREEN summary {#root}

rel: implements -> [[agent-brief-green-g11a]]
rel: depends-on -> [[red-g11a-notes]]
rel: evidence-for -> [[bug_registry#bug-454]]
rel: evidence-for -> [[bug_registry#bug-469]]

kind: feature

The major finding's RED/GREEN path (0902-r1-B1 is an open BULLSHIT). Branch `green-g11a`: RED
merged at `cbc1d5c3` (red-g11a `5bf64711`), bug-700's own cases `87421642`, the fix `b8ed1112`.
No RED test was changed: `git diff 5bf64711 b8ed1112 -- tests/` adds 17 lines (bug-700's two
cases, their fixture entries and the `named` keys) and removes none. {#lead}

## Orient {#orient}

- **Memory recall** ("seen-failing fixed-is-reachable check", k 5):
  `reference_merge_check_runs_deployed_rules` (the merge hook runs the deployed `rmx`, so a
  sighting can be the deployed build: bug-469's 2026-12-08 sightings are 0.93.2),
  `feedback_verify_fix_reachable_from_master`, `feedback_red_test_must_fail_at_head`.
- **Context** (read in the clone): `builtin_seen_failing` read every summary the range adds or
  changes whole (`_range_summaries`, `--diff-filter=AM`); `_error_text` / `_short_row_error`
  took the last other cell as the error; `builtin_fixed_is_reachable` judged only rows that
  differ from every parent (bug-630).
- **Registry**: bug-418 (no-error words; bug-454 is its mechanism again), bug-630 / bug-636
  (merge parents), bug-574 / bug-637 (the survivor scan), bug-685, bug-469, bug-700 as briefed.
  {#orient-body}

## The changes {#changes}

All in `src/refmatrix/checks.py`.

- **bug-454** (0902-r1-B1): `_row_error`, one function used by `_error_text` (full node id) and
  `_short_row_error` (short name): the `E …` cell, else the first cell naming an exception or a
  failure (`_FAILURE_CELL_RE`: a `…Error` / `…Exception` / `…Exit` class, `assert…`,
  `Traceback`, `fail…`, `timed out`, a non-zero `exit N`), else `""` (the row names no error,
  so the existing "names no error" stop fires). An AC id or a description is no error.
- **bug-469**: `_branch_sides` names the parents that carry the branch's side. A merge landing
  on the trunk (on `master` while made; an ancestor of `master` once made) takes master's side
  from its first parent; off the trunk, master's side is each parent a trunk ref reaches
  (`refs/heads/master` or `refs/remotes/<remote>/master`: a clone's own `master` is stale).
  A row is judged when the merge commit itself writes it (bug-630, kept) or a branch-side
  parent carries it changed since the merge base. Reach is read from every parent (an octopus
  included), not HEAD and the first MERGE_HEAD.
- **bug-685**: `_range_summaries` returns, per summary, `None` (added: read whole) or the line
  numbers the range adds (`_added` now takes paths). `recorded_survivors(text, only)` reads the
  whole text, so an added row keeps its table's header, and reports only the added lines; a
  survive word inside a `{#...}` anchor id is part of the name (A1: by bug-702's rule,
  [[#a1]]).
- **bug-700** (folded): `declared_kinds` reads the message, every file the range adds, and only
  the added lines of a summary it changes.
- **Unit text**: `seen-failing` 1.4.1 (patch, wording; 996 B of the 1,000 B check cap): the
  kind and the survivor are read from the message, a summary the branch adds or a line it adds
  to one; a row's error is no AC id. VERSIONS row appended (`scripts/template-versions.py
  --append`; its check exits 0 over 66 files); `.claude/rmx-instructions.json` regenerated with
  the clone's `hooks.render_artifacts` under a throwaway `HOME` (only that file changed;
  `hooks.check_artifacts` returns True). `fixed-is-reachable`'s text still holds ("a row that
  newly reads fixed"), unchanged. {#changes-body}

## Picks {#picks}

- **E-line entries still read a changed summary whole.** bug-700's row names the kind only; a
  changed summary's old E line naming a test the range adds is rare and is a claim about that
  exact test, not a blanket exemption. Narrowing it is a one-line change in
  `builtin_seen_failing` (`entries` from the added lines) if the lead wants it.
- **bug-469, time**: once a master-into-branch merge itself reaches `master` (the branch
  merged), a later `--head` judgment takes its first parent as master's side and judges
  master's rows; they are reachable from the commit, which is on `master`, so it passes. {#picks-body}

## Tests and runs {#tests}

| run | sha | log | tally |
|---|---|---|---|
| bug-700's cases, before the fix | `87421642` | `green-g11a-bug700-red` | 1 failed, 1 passed |
| verify, `tests/test_instruction_checks.py`, `LANE_GUARDS=1` (127 guards) | `b8ed1112` | `green-g11a-verify` | 1 failed, 969 passed, 1 xfailed |

The one failure is bug-701, outside this work:
`tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src` E AssertionError: stale
phase language in src/ … `src/refmatrix/handoff.py:1982: 'not yet'`. Every RED case and guard
passes, and bug-630's `test_merge_being_made` (4 cases). {#tests-body}

## Mutation table {#mutants}

Each mutant its own commit off `b8ed1112`, run on its killing nodes only (mini lane).

| mutant | sha | mutation | killing test | log | result |
|---|---|---|---|---|---|
| m1 | `bfd1dc34` | a row with an `AC-N` cell refused outright | `test_builtin[seen-failing/test-named-in-table-row-ac-and-e-cell]` | `green-g11a-mut-m1` | killed (2 failed: "failed on its passing state") |
| m2 | `aaabced6` | the error read from the last other cell only | `test_builtin[seen-failing/test-named-in-table-row-exception-cell-before-ac]` and the short form | `green-g11a-mut-m2` | killed (2 failed) |
| m3 | `9cacd519` | only an `E `-prefixed cell is an error | `test_builtin[seen-failing/test-named-in-table-row-plain-error-cell]` | `green-g11a-mut-m3` | killed (2 failed) |
| m4 | `7105e2bc` | changed summaries dropped (added only) | RED's added-row control ([[red-g11a-notes#guards]], row 5) | `green-g11a-mut-m4` | killed (M10 let through; and `changed-summary-added-kind-line`) |
| m5 | `b33d3c03` | added lines scanned without their table's header | RED's added-row control ([[red-g11a-notes#guards]], row 5) | `green-g11a-mut-m5` | killed (M10 let through) |
| m6 | `89a4ffa6` | rows judged against the merge base on both sides | `test_builtin[fixed-is-reachable/master-into-branch-stale-local-master]` | `green-g11a-mut-m6` | killed (2 failed; and bug-630's `test_merge_being_made[master-into-branch-fixed-by-master]`) |
| m7 | `b5104414` | reach read from the first parent only | `test_builtin[fixed-is-reachable/branch-into-master-sha-on-branch]` | `green-g11a-mut-m7` | killed |
| m8 (A1) | `d945dcec` | bug-702's old `\b` survive pattern back (off `394f3e61`) | `test_builtin[seen-failing/mutation-row-test-id-with-survive-word]` | `green-g11a-mut-m8` | killed (2 failed; and RED's `added-line-survive-word-in-anchor-id`) |

{#mutants-body}

## Self-audit {#self-audit}

```
SA-1 real:     `rmx rules builtin seen-failing` (the clone's code, throwaway HOME) on the 35.0
               merge 98cc2bc7 (range ^1..^2): at cbc1d5c3 60 lines, 8 of them the old
               resolved mutant rows (V5, C1, W1, B1, S3b, W1, H2, M8.1); at b8ed1112 52 lines, the 8
               gone, the other 52 identical (`diff`). `rmx rules builtin fixed-is-reachable`
               on 14 real merges (bug-469's 5 sightings, d5215241, 8 lead merges): exit 0 at
               both shas.
SA-10 power:   tests/test_instruction_checks.py::test_builtin[seen-failing/changed-old-bug-fix-summary-new-test-unnamed]
               fails at 87421642: E AssertionError: M10: seen-failing/changed-old-bug-fix-summary-new-test-unnamed
               was let through (exit 0). RED's 7 cases: red-g11a-notes#cases-red at 6910a1e2.
SA-8 handoff:  bug-701 (the one verify failure) is the lead's row; E-line entries left whole
               (#picks) -> the lead's call; a survive word inside a hyphenated test id in a
               mutation-table row reads as a record (#sighting) -> bug-702, fixed in #a1.
```

spec issues: none; RED's cases were read as written. {#self-audit-body}

## Sighting {#sighting}

This summary's first draft stopped its own merge: a mutation-table row naming RED's control
test by its id (`…-added-` + `survivor-row`) is read as a recorded survivor, since
`_SURVIVE_RE` matches inside a hyphenated identifier (the anchor id of bug-685 is one case of
it). Reworded here; logged as bug-702 and fixed in A1 ([[#a1]]). {#sighting-body}

## A1: bug-702 folded {#a1}

rel: implements -> [[agent-brief-green-g11a#amendments]]

The lead's A1 (brief `#amendments`, `50109387`): fold bug-702, the false stop of `#sighting`;
the E-line pick (a) stands. Master `6e4de1d6` merged first (`5f8b676f`, the bug-702 row).

- **Case** `18d10e91`: `test_builtin[seen-failing/mutation-row-test-id-with-survive-word]`, a
  `kind: bug fix` merge message whose mutation-table row names RED's hyphenated control id,
  its mutant killed. tests/test_instruction_checks.py::test_builtin[seen-failing/mutation-row-test-id-with-survive-word]
  fails at 18d10e91: E AssertionError: seen-failing/mutation-row-test-id-with-survive-word: seen-failing failed on its passing state (log `green-g11a-bug702-red`, 1 failed).
- **Fix** `394f3e61`: `_SURVIVE_RE` is `(?i)(?<![\w-])surviv(?:ed|es|ing|ors?)(?![\w-])`, so a
  survive word joined to a name by `-` or `_` is part of the name. The class: bug-685's
  anchor-id strip (`_ANCHOR_ID_RE`) was one site of it and is removed; the one pattern covers
  both. Census: `_SURVIVE_RE` is the only survive-word matcher in `src/` and `scripts/`
  (`_NO_SURVIVE_RE` only removes negated claims before it).
- **Mutant m8** `d945dcec` (the old `\b` pattern back): killed by the bug-702 case and RED's
  `added-line-survive-word-in-anchor-id` (log `green-g11a-mut-m8`, 2 failed, each "failed on
  its passing state").
- **Verify** at `394f3e61`, `LANE_GUARDS=1`: log `green-g11a-a1-verify`, tally 1 failed, 970 passed, 1 xfailed (127 guards); the one failure is bug-701
  (`test_no_stale_phase_language_in_src`, `handoff.py:1982`), as before; the new case and every RED case pass.
- **Registry**: bug-702's Fix, Status and Guard cells; bug-685's Fix cell names the new rule.
  {#a1-body}
