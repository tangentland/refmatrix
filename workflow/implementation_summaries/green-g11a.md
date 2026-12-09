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

## A2: GREEN of bsd-g11a's round {#a2}

rel: implements -> [[agent-brief-green-g11a#amendments]]
rel: depends-on -> [[red-g11a-notes#a1]]

bsd-g11a's NO-GO ([[bsd-g11a-92b08e4b]]: g11a-B1, g11a-B2; S1, S2 folded). red-g11a `24f57528`
merged (`2f2191ae`); none of its tests changed (`git diff 24f57528 HEAD -- tests/` adds only
this round's one case). It supersedes `#changes`' bug-454 rule (the `E` cell or a failure word)
and `#picks`' bug-469 time note: off the trunk nothing is judged as the branch's now.

- **B1** (`a3f9edca`): `_table_error` reads a row's error by its column, with
  `_table_headers` giving each line its table's header (`_lines_with_sections` returns it): the
  cell under a header naming `E` or `error` (`E at the RED sha (log)`, `E (lane …)`, `E line`;
  a leading `E ` dropped), an `E …` cell, or `E …` after the name in the name's own cell
  (`killed by <node> E …`, `` `test`: E `…` ``). The first that names an error is the row's;
  with none, an AC id or a description is no error. `_FAILURE_CELL_RE` and `_row_error` are
  gone; node-id and short-name rows share the one reader. `_table_row_with_e_line`'s docstring
  says which cell is the E line.
- **S1** (`a3f9edca`, `e9b6bc81`): a prose line's E follows the node, and `E line(s)` is the
  phrase, not an error (`_E_AFTER_RE`); a prose line with no E after the node gives no error.
  `renamed` / `xfail` count only with a reason (`renamed from`, `renamed:`, `renamed it`,
  `xfail(strict`), never after `not` / `no` / `never` (`_renamed_with_reason`). The first cut
  (`renamed from` only) stopped 33.1's merge on its own message line ("renamed: restated by A6
  (bug-669) …"), so the reason forms widened; my case `real-331-merge-renamed-with-reason` pins it.
- **S2** (`a3f9edca`): `_NO_ERROR_RE` strips `*` and `_` and reads bare `pass`.
- **B2** (`a3f9edca`): `_branch_sides` is `parents[1:]` on the trunk, else `[]`; `_trunk_refs`
  is gone.
- **Unit text** (`22400fb0`): seen-failing 1.4.1 (still unreleased; its VERSIONS row redone,
  `scripts/template-versions.py` exits 0) names the E column and `E` after the name, and that an
  AC id, a description or `pass` is no error (998 B); the compiled table regenerated
  (`hooks.check_artifacts` True). {#a2-changes}

**Replay, seen-failing** (each lead merge `C`, range `C^1..C^2`, its message, through
`rmx rules builtin`, the clone's code at each sha):

| merge | `6e4de1d6` (base) | `92b08e4b` (G11a) | `e9b6bc81` (A2) | what stays stopped |
|---|---|---|---|---|
| 33.1 `079865ea` | 0 | 12 | 1 | red-331's R5, `*pass* at 825664a2 (guards)` (bsd-g11a S2, real) |
| 35.4 `71b748ef` | 0 | 5 | 5 | bug-690's test (real, bsd-g11a); bug-691, bug-692 (2 tests), bug-693: green-354's fix table names each beside a description only, which 92b08e4b read as an error by its failure words (`BaseException`, `refused`) and base by its last cell: #open-0902's description class, now stopped |
| 34.2 `bd06cf73` | 0 | 3 | 2 | 342-B1's and bug-705's tests, beside their id cells (real, bsd-g11a) |
| 35.0 `076f19c6` | 8 | 0 | 0 | none (bug-685) |

bsd-g11a's 16 false stops pass again (33.1's 11, 35.4's red-354 E column and green-354's
same-cell `E`, 34.2's green-342 `killed by … E`); its 4 real stops hold. 35.4's four
description-only rows are new against base and against bsd-g11a's count: they name no E line,
so B1's column rule and 0902-r1-B1 stop them as intended. {#a2-replay}

**Replay, fixed-is-reachable**, bsd-g11a's four branch-internal merges, judged once made in a
throwaway `--shared` clone with `master` and `origin/master` at the lead merge's first parent:
`97ebeeaa` (bug-690..695), `66a55566`, `779d926a`, `fa7a84c3` (bug-669, 670, 679): exit 0 at
`6e4de1d6`, exit 1 at `92b08e4b` ("… newly read fixed in a commit that is not on master"),
exit 0 at `e9b6bc81`. {#a2-replay-fixed}

**Runs** (mini lane):

| run | sha | log | tally |
|---|---|---|---|
| the file, `LANE_GUARDS=0` | `22400fb0` | `green-g11a-a2-file` | 191 passed, 1 xfailed (RED's 27 cases pass; its 4 stops hold) |
| the file at the summary's commit, the clone's lane default | `00272737` | `green-g11a-a2-verify` | 192 passed, 1 xfailed; line 2: 0 repo guards (this clone's lane script predates L608/L609's default) |
| the final run, `LANE_GUARDS=1` (127 guards) | `00272737` | `green-g11a-a2-verify-guards` | 1 failed, 1001 passed, 1 xfailed; the failure is bug-701 (`test_no_stale_phase_language_in_src`, `handoff.py:1982`), outside this work |

{#a2-runs}

**Mutation table, A2** (each its own commit off `22400fb0`, `fb54b86a` off `8b37d366`; logs
`green-g11a-mut-a2-<id>`; every one killed, each case "failed on its passing state" or "M10 …
let through"):

| mutant | sha | mutation | killing test |
|---|---|---|---|
| mA | `0c6ea3ad` | the E column not read | `real-red-331-e-column`, `real-red-354-e-column` |
| mB | `de2423bb` | `E` after the name not read | `real-green-342-killed-by-in-name-cell`, `real-green-331-e-in-name-cell` |
| mC | `afda4c60` | the old no-error words (no bare `pass`, no emphasis) | `real-red-331-e-column-emphasised-pass`, `prose-e-bare-pass` |
| mD | `ac1d32bc` | `E line` read as an E | `prose-its-e-line-is-elsewhere` |
| mE | `09f93597` | a prose line with no E after the node given an error | `prose-e-before-the-node` |
| mF | `5f352474` | any `renamed` / `xfail` word exempts | `table-row-not-an-xfail`, `prose-not-renamed` |
| mG | `37e857cf` | off the trunk every parent a branch side | `red-into-green-after-green-merged-master`, `clone-of-clone-merges-dev-master-through-fetch-head` |
| mH | `6523d588` | a cell naming a failure word is the error | `description-raises-node`, `description-fails-a-row-short` |
| mI | `fb54b86a` | `renamed from` only | `real-331-merge-renamed-with-reason` |

All the killing tests are `tests/test_instruction_checks.py::test_builtin[seen-failing/…]` or
`[fixed-is-reachable/…]`. {#a2-mutants}

**Self-audit (A2).** SA-1: the two replays above, through `rmx rules builtin` at each sha.
SA-10: RED's 27 cases are red-g11a's (`red-g11a-notes#a1`, lane `red-g11a-a1`); my one case
is a guard on my own widening, shown able to fail by mI. SA-8: the registry rows for g11a-S1,
S2, M1, M2, M3 are the lead's to write (no ids allocated to me); M1 (two survive spellings no
record uses), M2 (a moved summary read whole) and M3 (an off-trunk merge judged later as the
lead's) are not changed here. bug-454 and bug-469 stay open until the merge (their cells
name A2). spec issues: none. {#a2-self-audit}

## A3: the short fix for g11a-B1 (L611) {#a3}

rel: implements -> [[agent-brief-green-g11a#amendments]]

bsd-g11a's pass 2 (`#confirm` of [[bsd-g11a-92b08e4b]], commit `e5572c56` on `bsd-g11a`) kept
g11a-B1 open: A2's reader refused 45 real E lines in two shapes base had read; g11a-B2 and
0902-r1-B1 closed with `a3f9edca`. The user's choice (L611): one short fix, bsd-g11a's patched
copy `checks_fix2.py`. {#a3-lead}

- **Cases** (`2a02e56f`, mine, before the fix; lane `green-g11a-a3-red`, 5 failed, 2 passed):
  `real-green-353-e-inside-result-cell` (green-353.md:131's row), `real-red-24-5-exact-at-base`
  (task-24.5-red-notes.md:110), `real-red-24-6-exact-at-base` (task-24.6-red-notes.md:91) each
  E AssertionError: seen-failing/<case>: seen-failing failed on its passing state;
  `xfail-not-strict` and `xfail-reason-only` each E AssertionError: M10: seen-failing/<case>
  was let through (exit 0). The guards `real-red-24-6-e-by-reference` (stop; task-24.6-red-notes.md:89,
  `the same`) and `xfail-strict-true` (pass) held at that sha.
- **Fix** (`28b5a304`): `_table_error` also takes a backticked `` `E <text>` `` inside any other
  cell and a cell that starts the way pytest's E line does (`_EXC_START_RE`:
  `[module.]<Name>Error|Exception|Exit|Interrupt|Warning|Failure|Timeout` then `:` or the end),
  as `checks_fix2.py` does. C-S1: `_RENAMED_RE` takes `xfail(strict=True` only. C-S2: the test
  comment that named the removed `_short_row_error` names `_table_error`.
- **Unit text** (`fd95100f`): seen-failing 1.4.1 (unreleased; VERSIONS row redone, the check
  exits 0) says the summary copies each E line, never by reference (`the same`); 989 B; the
  compiled table regenerated (`hooks.check_artifacts` True). {#a3-changes}

**Replay, 150 lead merges** (bsd-g11a's `replay_sf_fix2.py` pointed at this `checks.py`, in my
own `--shared` clone at master `b488b203`, bsd-g11a's tip; base `6e4de1d6`): 150 merges, 8
verdicts changed, 19 new stops, 8 gone (35.0's bug-685 rows), 0 flagged as an E line missed.
Each new stop, read from its rows:

| merge | tests | read |
|---|---|---|
| 34.2 `bd06cf73` | 2 (342-B1's, bug-705's) | true: named beside their id cells only |
| 35.4 `71b748ef` | 5 (bug-690 to bug-693) | true: green-354.md:169-172 name each beside a description only |
| 33.1 `079865ea` | 1 | true: `*pass* at 825664a2 (guards)` |
| 24.7 `054424f0` | 5 | true by L611: `the same as 6` / `the same as 13` (task-24.7-red-notes.md:64-68, 80) |
| 24.6 `e261da5e` | 4 | true by L611: `the same` (task-24.6-red-notes.md:87-89, 93) |
| 24.4 `85bdad24` | 1 | true: task-24.4-red-notes.md:71, "pass at base, by design of the spec … not REDs" |
| 26.10 `47a4bb64` | 1 | true: "none: green at base by design (spec R5)" |

0 false stops. The 45 false stops of pass 2 (24.5 `facb3dbd`, 24.6, 24.7, 24.8 `9c7662c4`,
35.3 `90fec929`) pass. {#a3-replay}

**Mutation table, A3** (each its own commit off `fd95100f`; logs `green-g11a-mut-a3-<id>`; all
killed):

| mutant | sha | mutation | killing test |
|---|---|---|---|
| mJ | `04c09e46` | the backticked `E` inside a cell not read | `real-green-353-e-inside-result-cell` |
| mK | `d29e14d1` | the pytest-shaped cell not read | `real-red-24-5-exact-at-base`, `real-red-24-6-exact-at-base` |
| mL | `bd2fe385` | any `xfail(` exempts | `xfail-not-strict`, `xfail-reason-only` |

The killing tests are `tests/test_instruction_checks.py::test_builtin[seen-failing/…]`. {#a3-mutants}

**Runs** (mini lane): the file, `LANE_GUARDS=0`, at `fd95100f`: 199 passed, 1 xfailed
(`green-g11a-a3-file`); the final run, `LANE_GUARDS=1`, at the commit carrying this section:
log `green-g11a-a3-verify-guards` (its tally is in the report). {#a3-runs}

**Self-audit (A3).** SA-1: the 150-merge replay above through the context builders `rmx rules
check` uses. SA-10: my five cases fail at `2a02e56f` on the E lines quoted. SA-8: C-M1 to C-M3
stay in bsd-g11a's report (L610); nothing else handed off. spec issues: none. {#a3-self-audit}

