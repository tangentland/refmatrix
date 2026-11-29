---
gmd: "0.1"
id: impl-task-31-3-ledger-anchor-guard
title: "Task 31.3: the ledger anchor guard (a third lint-gate step) and one gate-tree helper"
tags: [implementation-summary, plan-31, task-31.3, lint, ledger, gmd, bug-242, bug-344]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-29
---

# Task 31.3: the ledger anchor guard {#root}

rel: implements -> [[task-31.3-ledger-anchor-guard]]

Small path (L295 (1)): one agent, build-313, wrote the tests and then the fix. Clone
`/Volumes/littlebig/refmatrix-build-313`, branch `task-31.3-ledger-anchor-guard`, base
`09f8ff2b`. {#lead}

## AC-11: the precondition, recorded before GREEN {#ac-11}

The lead's `plan-31 D7` edit (the 15 ids of [[task-31.3-ledger-anchor-guard#d7-ids]]) was
applied on 2026-11-15 (the POP and [[task-31.3-ledger-anchor-guard#r5-done]]). The six edited
ledgers' `updated:` read 2026-11-15 (`2026_10_07`, `2026_10_15_16`, `2026_11_09`,
`2026_11_09b`) and 2026-11-25 (`2026_10_06`, `2026_10_14`, edited again by the B1 F7 fold). All
15 ids are present, each in its own ledger; none was in `workflow/bullshit/IMPRESSION_ANCHORS.md`
at base (bug-344). {#ac-11-edit}

The census at base `09f8ff2b`, 2026-11-29, read-only over the memory dir
(`python3 -I workflow/measurements/task-31.3-ledger-census/ledger_census.py <memdir>/impressions
workflow/bullshit/IMPRESSIONS.md`; full output in
`workflow/review-output/task-31.3/census-base-09f8ff2b.log`). The ledger lines: {#ac-11-census}

```
impression_bsd_ledger_2026_09_14_16.md: dated=22 ok=22 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_09_20.md: dated=8 ok=8 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_01.md: dated=15 ok=15 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_06.md: dated=13 ok=13 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_07.md: dated=23 ok=23 none=0 multi=0 not_at_end=0 other_bullets=9 bad=[]
impression_bsd_ledger_2026_10_14.md: dated=56 ok=56 none=0 multi=0 not_at_end=0 other_bullets=10 bad=[]
impression_bsd_ledger_2026_10_15_16.md: dated=26 ok=26 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_19.md: dated=14 ok=14 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_10_20.md: dated=6 ok=6 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09.md: dated=10 ok=10 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09b.md: dated=7 ok=7 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09c.md: dated=2 ok=2 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09d.md: dated=3 ok=3 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_09e.md: dated=16 ok=16 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_10.md: dated=28 ok=28 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_11_13.md: dated=16 ok=16 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
impression_bsd_ledger_2026_11_14_15.md: dated=37 ok=37 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
IMPRESSIONS.md: dated=30 ok=30 none=0 multi=0 not_at_end=0 other_bullets=0 bad=[]
TOTAL dated=332 ok=332 none=0 multi=0 not_at_end=0 other=29
```

`none=0` on every ledger: 18 ledger docs (17 archives plus the window), 332 dated bullets, all
332 ending in exactly one `{#id}`, the count align-row5 read at `6aae8a2a`. The 29 `other`
bullets are 19 undated top-level ledger bullets (`2026_10_07`, `2026_10_14`) and 10 in four
non-ledger impression memories, which the checker does not select. {#ac-11-reading}

## What changed {#changes}

Commits on the branch, in order: `8b4e7b61` and `4cd84568` (RED: the two new test files and
this summary's AC-11 section; `4cd84568` narrowed the bypass scan, see [[#red]]), `61f69aec`
(this summary cited the brief, which is not on the branch: a `dangling-doc` at the repo-scope
gate), `69d1d817` (GREEN), `90bf7c06` (three test-side assertions, [[#green-fixes]]). {#commits}

- `scripts/check-ledger-anchors.py` (new). The rule of
  [[task-31.3-ledger-anchor-guard#r1]] with the three findings, the summary line and the exit
  codes of [[task-31.3-ledger-anchor-guard#r3]]. The root it checks for
  `workflow/bullshit/IMPRESSIONS.md` is the working directory; the wrapper runs it after
  `cd "$ROOT"`. A file it cannot read (bad encoding, permission) is a `[ledger-unreadable]`
  finding, never a skip. Python 3.9 compatible (the mini lane's `python3` is 3.9.6).
- `scripts/lint-gmd.sh`: `LEDGER=` and its `-f` precondition (exit 2, "not found at"), the
  third step `python3 "$LEDGER" workflow/ [memdir]`, the exit is the worst of the three
  statuses, and the `# gate-file:` block (five lines, the wrapper included).
- `tests/gmd_gate_tree.py` (new): `gate_files(wrapper)`, `undeclared_sibling_imports(checkout)`,
  `build(prefix, *, source, venv, overrides, ledger)` and `gate_env(dev_python=)`. `build`
  refuses an override for an undeclared file and a checkout with an undeclared sibling import.
- The three helpers are thin callers with unchanged names and signatures:
  `tests/test_bug179_anchor_parity.py::_gate_root` (`ledger=True`; `LINT_GMD_SH` removed, unused),
  `tests/test_bug216_rev4.py::_gate_root` (`venv=True, ledger=True`),
  `tests/test_bug216_scope_parity.py::_root` (no ledger, no venv, as before; its unused
  `PARITY`, `LINT`, `LINT_GMD_SH` removed). No test body changed.
- `workflow/bullshit/IMPRESSION_ANCHORS.md`: the 15 D7 ids as `[[<ledger>#<id>]]` pointers,
  each under its ledger's group, in the register's existing form (bug-344, L295 (3)).
- `workflow/ORCHESTRATION.md` `#reports`: R4's sentence, after "copy any new IMPRESSIONS bullet
  whole".
{#changes-list}

## Choices the lead should check {#choices}

- **Four linter names, not two.** The checker imports `ID_RE`, `strip_inline_code`,
  `CODE_FENCE_RE` and `parse_frontmatter` from `tools/gmd/lint.py`. R2 says "the vendored
  linter's two names"; I took the fence rule and the frontmatter reader from the linter too, so
  the checker cannot disagree with lint about what is fenced or what a doc's tags are (the
  bug-179 lesson R1 cites). Still no `refmatrix` and no regex of its own for anchors.
- **`ledger=True` in the helper.** The third step exits 2 on a tree with no ledger doc, so every
  gate tree that must pass the wrapper needs one. The helper writes one minimal window doc on
  request rather than each caller writing its own; the bug-179 and bug-216 rev4 callers ask for
  it. `_root` in `test_bug216_scope_parity` does not: its cases run the parity script directly,
  and a new doc under `workflow/` would change their scope. Its one wrapper case
  (`test_ac4_lint_gmd_sh_fails_on_the_excluded_doc`) asserts a non-zero exit and the excluded
  doc's name; it now also sees the ledger step's exit 2, and passes as before.
- **The bypass scan is a scoped taint walk of the syntax tree**, not a line regex, because
  `test_bug216_rev4` copied the wrapper through a loop variable (`for f in (…, "lint-gmd.sh")`)
  on a line that does not name it. A name carries the wrapper within its function only, and
  only through a path expression. A `symlink_to` / `os.symlink` of the wrapper or of `scripts/`
  or `tools/gmd/` is flagged like a copy.
- **Mutants as unreferenced commits.** Each mutant is a `git commit-tree` child of `90bf7c06`
  (one site changed, checked with `git diff --shortstat`), run on the mini lane by sha. No
  mutant touched the clone's working tree or the branch, so there was nothing to restore and no
  stale `__pycache__` in the clone.
- **`-q` dropped from the lane arguments** after the RED runs: `lane-mini.sh` passes `-q`
  itself, and a second `-q` drops pytest's tally line.
{#choices-list}

## RED, seen failing at base {#red}

Lane `313-red-8b4e7b61` (mini, rmxtest1, at RED `8b4e7b61`: base plus the two test files):
18 of 18 failed.
- AC-1 to AC-4 and AC-6 (11 nodes), each on its stated reason:
  `E AssertionError: the checker scripts/check-ledger-anchors.py does not exist: nothing checks
  that a dated ledger bullet ends with its id (bug-242; task 31.3 R2)`.
- AC-5 (2) and AC-9 (4): `E ModuleNotFoundError: No module named 'tests.gmd_gate_tree'`, "at base
  there is no helper and no declared list". That is an import error, so each also has a
  stated-reason failure after GREEN, as a named mutant ([[#mutations]]): M8 and M11 for AC-5,
  M12, M13 and M17 for AC-9, and the planted cases inside the tests.
- AC-10 failed with 9 hits, 6 of them false (a file-wide taint of short names such as `p`).
  `4cd84568` scoped the taint, and lane `313-red2` re-ran the file at that commit:
  `E AssertionError: gate trees built by hand; build them with tests/gmd_gate_tree.py:` naming
  exactly the three helpers, `tests/test_bug179_anchor_parity.py:548`,
  `tests/test_bug216_rev4.py:292` and `tests/test_bug216_scope_parity.py:50`.
{#red-list}

## GREEN fixes on the test side {#green-fixes}

The first GREEN lane run (`313-green-69d1d817`) failed three of my own assertions; `90bf7c06`
fixed them, with no change to the checker, the wrapper or the helper:
- `gmd parity:` is printed on stdout, not stderr. Two tests looked for it on stderr
  (`test_the_lint_gate_fails_on_a_cut_bullet`, `test_a_helper_tree_runs_every_step`).
- The filter for "the line that runs `"$LEDGER"`" also matched the wrapper's `-f` precondition
  test (`test_the_ledger_step_does_not_need_the_dev_interpreter`). It now takes the first token
  of each line where an interpreter precedes `"$LEDGER"`, and requires exactly `["python3"]`.
{#green-fixes-list}

## Mutations {#mutations}

Each mutant is one site of the change, as an unreferenced `git commit-tree` child of `90bf7c06`
(the driver and generator are in the scratchpad, not the repo), run on the mini lane on the
file of its named killing test only (`--timeout=300`); log `workflow/review-output/313-mut-<id>.log`.
Every mutant failed its named test; none hung (each file ran in 1.6 to 3.6 s). "Also failed"
lists the other nodes the same mutant failed. {#mutations-lead}

| Id | Sha | Mutation | Named test failed, E line | Also failed |
|---|---|---|---|---|
| M1 | `490670a9` | `_judge` reads only the bullet's first line | `test_whole_bullets_pass`: `AssertionError: exit 1` (`[ledger-no-anchor]` on the four-line and id-alone bullets) | `test_two_anchors_across_lines_fail`, `test_an_anchor_followed_by_text_fails[next-line]` |
| M2 | `7d572400` | no anchor returns no finding | `test_a_bullet_cut_to_its_first_line_fails`: `AssertionError: exit 0` | code-span, IMPRESSIONS-not-selected, both AC-5 tests |
| M3 | `a41db90c` | two or more anchors accepted (the last is judged) | `test_two_anchors_across_lines_fail`: `AssertionError: exit 0` | - |
| M4 | `5e5c2164` | the not-last check removed | `test_an_anchor_followed_by_text_fails[same-line]` and `[next-line]`: `AssertionError: exit 0` | - |
| M5 | `a402af8d` | every doc is a ledger doc | `test_non_ledger_docs_are_not_judged`: `AssertionError: exit 1` (`docs/CHANGELOG.md:10: … [ledger-no-anchor]`) | `test_no_ledger_doc_exits_2`, `test_impressions_md_that_is_not_selected_exits_2` |
| M6 | `a41dd7f3` | the id in a code span counts (no `strip_inline_code`) | `test_an_id_inside_a_code_span_is_not_the_anchor`: `AssertionError: exit 1` (`[ledger-anchor-not-last]` in place of `[ledger-no-anchor]`) | - |
| M7 | `25c92d39` | ledger docs selected by filename | `test_a_bullet_cut_to_its_first_line_fails`: exit 2, `ledger anchors: 0 ledger doc(s)` | 11 more (every fixture ledger has an arbitrary name) |
| M8a | `ddcff4bf` | the step dropped from the wrapper | `test_the_lint_gate_fails_on_a_cut_bullet`: `AssertionError: exit 0` | `test_the_ledger_step_does_not_need_the_dev_interpreter` (no line runs `"$LEDGER"`) |
| M8b | `2dddc7a0` | the step kept, its status discarded (`\|\| true`) | `test_the_lint_gate_fails_on_a_cut_bullet`: `AssertionError: exit 0` | - |
| M9 | `5914d0d1` | exit 0 with no ledger doc | `test_no_ledger_doc_exits_2`: `AssertionError: exit 0` | - |
| M10 | `6454a5f8` | exit 0 with `IMPRESSIONS.md` present and not selected | `test_impressions_md_that_is_not_selected_exits_2`: `AssertionError: exit 0` | - |
| M11 | `4dc4539f` | the checker imports `refmatrix.ingest_gmd` | `test_the_ledger_step_does_not_need_the_dev_interpreter`: `AssertionError: the step needs more than /usr/bin/python3:` (`ModuleNotFoundError: No module named 'pyroaring'`) | - |
| M12 | `0cba0cef` | the checker's `gate-file` line removed | `test_every_file_the_gate_runs_is_declared`: `AssertionError: the wrapper runs files it does not declare: ['scripts/check-ledger-anchors.py']`; `test_the_lint_gate_fails_on_a_cut_bullet`: `AssertionError: exit 2` (`gmd ledger-anchor check not found at …`) | `test_a_helper_tree_runs_every_step`, `test_the_ledger_step_does_not_need_the_dev_interpreter` |
| M13 | `00ac0437` | the helper hard-codes its file set | `test_the_helper_places_exactly_the_declared_files`: `assert {…} == {…}`, "Extra items in the right set" (`scripts/extra_gate_fixture.py` not placed) | - |
| M14 | `bf53d7df` | `test_bug216_rev4::_gate_root` copies `lint-gmd.sh` itself again | `test_no_test_builds_a_gate_tree_by_hand`: `AssertionError: gate trees built by hand; …` naming `tests/test_bug216_rev4.py:291` | - |
| M15 | `98f4bd3d` | the scan's wrapper pattern matches nothing | `test_no_test_builds_a_gate_tree_by_hand`: `AssertionError: the bypass scan does not see tests/gmd_gate_tree.py's own copy of the gate: it is broken` | - |
| M16a | `3944919d` | the scan reads only `tests/*.py` | `test_no_test_builds_a_gate_tree_by_hand`: `AssertionError: ['tests/test_ct_scripts.py', 'tests/test_ct_tools.py']` (the `sub/` case missed) | - |
| M16b | `0fd6b906` | the scan ignores `copytree` | `test_no_test_builds_a_gate_tree_by_hand`: `AssertionError: ['tests/sub/test_x.py']` (both `copytree` cases missed) | - |
| M17 | `9939b73a` | the sibling-import check removed (returns `[]`) | `test_every_sibling_import_of_a_declared_file_is_declared`: `AssertionError: []`, "Right contains one more item: 'scripts/gmd_memdir.py imports sibling_fixture …'" | - |
{#mutations-table}

## AC-8: the converted helpers change no test {#ac-8}

| File | Tier | Where run | Base | After |
|---|---|---|---|---|
| `test_bug179_anchor_parity` | `devtree` | clone, dev interpreter | 47 collected, 47 passed | 47 collected, 47 passed |
| `test_bug230_repo_scope_gate` | `devtree` | clone, dev interpreter | 25, 25 passed | 25, 25 passed |
| `test_lint_gmd_memdir_fallback` | `devtree` | clone, dev interpreter | 19, 19 passed | 19, 19 passed |
| `test_bug216_rev4` | `daemon` | mini lane | 24, 24 passed | 24, 24 passed |
| `test_bug216_scope_parity` | `daemon` | mini lane | 8, 8 passed | 8, 8 passed |
{#ac-8-table}

Base runs: lane `313-ac8-base-09f8ff2b` (mini, at `09f8ff2b`: 32 dots, exit 0; the doubled `-q`
dropped the tally line) and `workflow/review-output/task-31.3/devtree-base-61f69aec.log` (at
`61f69aec`, base plus test files and this summary only, every gate script as at base: 100 passed
with `test_gmd_lint_requires_version`). An earlier devtree base run at `4cd84568` failed the two
repo-scope tests on this summary's own `dangling-doc` (fixed in `61f69aec`). After: lane
`313-verify-90bf7c06` and the devtree run at the final head ([[#verify]]). Collected counts
are from `pytest --collect-only` at base and at `90bf7c06`. The tier of all five files is
unchanged (`tests/tiering.py::tier_of`). The lead re-runs the three `devtree` files on the
merged dev tree (L295 (5)). {#ac-8-runs}

## AC-7: the real corpus is clean {#ac-7}

In this clone, `RMX_DEV_PYTHON=<dev tree>/.venv-eval/bin/python bash scripts/lint-gmd.sh`
resolved the dev tree's memory dir through the origin and exited 0:

```
gmd lint: 1426 files, 1423 GMD docs, 0 errors, 93 warnings [phase 2 cross-doc]
gmd parity: 0 divergent doc(s), 0 parse failure(s), 0 doc(s) outside the ingest scope
ledger anchors: 18 ledger doc(s), 332 dated bullet(s), 0 finding(s), 19 undated bullet(s) not checked
```

The ledger line matches the census ([[#ac-11-census]]): 1 window plus 17 archives, 332 bullets,
0 findings, and the 19 undated ledger bullets. `test_the_repo_scope_is_clean_under_the_stricter_gate`
passed in the clone at the final head ([[#verify]]). AC-7 is proven on the merged dev tree by the
lead (L295 (5)); a lane slot sees 1 ledger doc. {#ac-7-reading}

## Verify {#verify}

- **Lane tier, mini, lane `313-verify-90bf7c06` at `90bf7c06`: 522 passed, 0 failed, exit 0.**
  Files: the two new ones, `test_bug216_rev4`, `test_bug216_scope_parity`, every other test that
  runs or reads `scripts/lint-gmd.sh` (`test_plan7_10_remedy_r4`, `test_ptest_runner`, which runs
  a literal stub wrapper), `test_suite_tiers`, and the nine repo guards (`test_tmp_root_census`,
  `test_suite_discipline`, `test_docs_generated`, `test_mock_registry_coverage`,
  `test_deferrals_clean`, `test_wallclock_census`, `test_budget_outcome_census`,
  `test_verb_parity`, `test_bug212_r4_red`).
- **`devtree` tier, in the clone with the dev tree's interpreter** (`PYTHONPATH=<clone>/src`,
  as `tests/conftest.py` requires): `test_bug179_anchor_parity`, `test_bug230_repo_scope_gate`,
  `test_lint_gmd_memdir_fallback`, `test_gmd_lint_requires_version`. At GREEN `69d1d817`: 100
  passed (`devtree-green-69d1d817.log`); the run at the final head is in [[#final-run]]. The lead
  re-runs these four on the merged dev tree (L295 (5)).
- No test failed after GREEN's test-side fixes, so there is no E line to compare with base.
  `test_the_repo_scope_is_clean_under_the_stricter_gate` (bug-297's lane failure) ran only in the
  clone, where it passes, at base and after.
{#verify-list}

## Self-audit {#self-audit}

```
1 real:     RMX_DEV_PYTHON=<dev>/.venv-eval/bin/python bash scripts/lint-gmd.sh (clone, real tree + the
            dev tree's memory dir) -> exit 0; "ledger anchors: 18 ledger doc(s), 332 dated bullet(s),
            0 finding(s), 19 undated bullet(s) not checked"; /usr/bin/python3 (3.9.6, the mini's)
            scripts/check-ledger-anchors.py workflow/ -> "1 ledger doc(s), 30 dated bullet(s)", exit 0
2 wiring:   test_the_lint_gate_fails_on_a_cut_bullet and test_a_helper_tree_runs_every_step enter via
            `bash scripts/lint-gmd.sh` in a helper tree; test_the_repo_scope_is_clean_under_the_
            stricter_gate runs ./scripts/lint-gmd.sh on the real tree (devtree)
3 census:   callers of lint-gmd.sh: CLAUDE.md #before-commit, ORCHESTRATION #reports,
            scripts/ptest.py:731 (--merge-gate; runs the new step, no edit), I1.e gmd-lint (not
            built); `grep -rln lint-gmd tests/` -> 12 files: the 3 hand-built helpers converted;
            suite_health_tree.py:74 and test_ptest_runner.py:792 write literal stubs (exempt, not
            named by the scan); test_plan7_10_remedy_r4 reads the SCOPE= line (unchanged);
            rmx_sandbox.py (a comment). Left: the memory hook (lint-memory-gmd.sh) and save-state's
            lint leg (handoff.py:769, upstream lint.py on one file) do not run the step (spec
            #risks 2). Gate files' sibling imports: none (undeclared_sibling_imports(REPO) == [])
4 bound:    the step is one python3 process reading files: 0.11 s real over workflow/ + the memory dir;
            the whole wrapper 2.33 s. Tests bound the checker at 60 s and the wrapper at 300 s
5 busy:     N/A: the step reads files only; no daemon, store, hub or socket on its path
6 guard:    "no ledger doc" fires on targets with no selected doc (test_no_ledger_doc_exits_2, a real
            tree; also reached by the wrapper in test_bug216_scope_parity's no-ledger root);
            "IMPRESSIONS.md not selected" fires on a renamed window id (planted); the `-f "$LEDGER"`
            precondition fired under M12 ("gmd ledger-anchor check not found at ...", exit 2)
7 loud:     forced: a missing target -> exit 2, "ledger anchors: target not found at nowhere/; exit 2";
            a Latin-1 byte -> "[ledger-unreadable] UnicodeDecodeError: 'utf-8' codec can't decode
            byte 0xe9 ..."; chmod 000 -> "[ledger-unreadable] PermissionError: [Errno 13] ...", exit 2
            ("no ledger doc ... nothing was checked")
8 handoff:  bug-242's and bug-344's status rows are the lead's (spec #files-table); AC-7 and the
            devtree runs of AC-8 on the merged dev tree are the lead's (L295 (5)); I1.e delivers the
            step at commit once built (spec #census-table)
9 measure:  "18 docs, 332 bullets, 0 findings" on the gate users run; control: the census script,
            an independent parser, read 332 and none=0 at base; false would read 1 doc (no memory
            dir) or findings > 0, as M2/M7 show the counts move when the rule breaks
10 power:   AC-1..AC-4, AC-6 fail at base: E "the checker scripts/check-ledger-anchors.py does not
            exist ..."; AC-10 at base: E "gate trees built by hand" naming the three helpers; AC-5 and
            AC-9 fail at base on the missing helper (an import), so their stated reasons are
            mutants M8, M11, M12, M13, M17; planted must-fail cases: a cut bullet, two anchors, a
            trailing id, a quoted id, a renamed window, three by-hand trees, a sibling import; and a
            must-pass stub
```
{#self-audit-block}

## Not done here {#not-done}

- bug-242's and bug-344's registry rows (status) are left to the lead, as the spec's files
  table says.
- AC-7 and the `devtree` files of AC-8 on the merged dev tree (L295 (5)).
{#not-done-list}

## Final run {#final-run}

The four `devtree` files at `2efa4e8c` (this summary's first full commit), in the clone with
the dev tree's interpreter: 100 passed in 20.19 s
(`workflow/review-output/task-31.3/devtree-final-2efa4e8c.log`), the same 100 as at base;
`test_the_repo_scope_is_clean_under_the_stricter_gate` lints this summary. The commit that
records this line changes only this section. {#final-run-body}
