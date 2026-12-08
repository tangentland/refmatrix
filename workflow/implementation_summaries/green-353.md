---
gmd: "0.1"
id: task-353-green-summary
title: "Task 35.3 GREEN summary: records and generated views (POP, findings and release rows as records)"
tags: [task, feature, green, gmd, plan-35, bookkeeping]
metadata:
  node_type: summary
  kind: feature
  created: 2026-12-08
---

# Task 35.3 GREEN summary {#root}

rel: implements -> [[agent-brief-green-353]]
rel: evidence-for -> [[task-35.3-records-and-views#mutants]]
rel: depends-on -> [[task-353-red-notes]]

kind: feature

Branch `green-353`, base `b06b642c` (master `0652c171` with red-353 `7259c3ba`). Code
`7a5b1e30`; master `8450ae3e` merged at `df8596ba` (row 6c escaped there at `494128c4`, ask 1);
GREEN's gap test `5c7eb77c`; master `874c16e6` (amendment A1, L605) merged at `66ca03b3`;
red-353 `446af650` (A3, R6's fixture) merged at `edddd6da`; this summary; then the migration
alone, the last commit (`#d5-timing`). The final verify ran at `746b9fff`, the same migration on
`edddd6da`: the branch tip's tree differs from it only by this summary. No RED test was changed.
A2 (bsd-353's HOLD, `#fold-a2`): master `72ba2ec4` merged at `5be4fe80`, the fix `158fb3cd`,
red-353b `8cd09aae` merged at `31363567`, this summary updated, the migration re-applied last.
{#lead}

## Orient {#orient}

- Memory recall (`--k 5`, POP records, generated views, commit checks):
  `feedback_pop_is_source_of_truth`, `feedback_pop_one_line_per_item`,
  `feedback_bookkeeping_current_state_one_home` (the rule text keeps "the POP is the source of
  truth" with the record as the row), `impression_bsd_counter_stops_at_report` (nothing here).
- `rmx-master context builtin_pop_in_commit` / `contradicted`: the definitions only
  (`checks.py`, `brief.py`); read directly.
- Registry, Families `docs-process` and `generated-config`: no row on this mechanism. bug-680
  (a packaged template bumped without its VERSIONS row) is the reason the 1.2.0 row was appended
  with `scripts/template-versions.py --append` in the code commit. {#orient-body}

## Per RED row: the change and its test {#rows}

| RED | change | test |
|---|---|---|
| R1, R2 (D1, D2, D5) | `scripts/records-migrate.py`: per-table map; GFM cells (an unescaped pipe splits a cell, even in inline code; an escaped one is stored as a bare pipe); D1's keys, ids, anchors, titles, slug; `level` stored as `severity`; `[[#x]]` made absolute; `order` per directory; each view rendered in a scratch copy and compared, in order, with its table (findings by date, `moved:` lines by a longest increasing run); refusals exit 1 naming doc and row (cell count included); `already a view` re-run | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row`, `::test_migration_refuses_a_lossy_table` (6) |
| R3, A2 (7), G1 (D4) | `checks.pop_sources` (markers read without the toolkit, fences skipped, quoted `from` split on `,`), `_covered`, `_own_change` (`--no-renames`, `--cached` while being made, first parent once made); `_pop_rows_unchanged` reads the named row's record (`<source dir><row>.md`) at both sides and strips view regions before reading `#` tables; unit text 1.2.0, its VERSIONS row | `test_instruction_checks.py::test_builtin` (`pop-in-commit/*` record states) |
| R4 (D4) | `scripts/checks/question-cell.sh` matches `workflow/bullshit/findings/*.md`; `.claude/checks/question-cell.md` names the records | `test_builtin[question-cell/finding-record-without-question]` |
| R5, R7 (D4) | `scripts/bsd-tally.py` reads `lint.view_records` of each ledger doc (loaded by path): `id` from `@title`, `level` from `severity`, `_src` `findings/<id>.md:<line>`; a doc with no view is an error | `::test_bsd_tally_reads_the_records` (3), `::test_real_views_serve_their_readers` |
| R6 (D4) | `scripts/pop-drift.py` searches the POP and every file `lint.view_sources` lists; an unreadable source is one `POP drift: cannot read` line; a linter that cannot load is `cannot run`, exit 1 | `::test_pop_drift_counts_a_sha_in_a_record` (see `#spec-issues` 2) |
| R8, G3 (D4) | `brief._WORKFLOW_NODE_RE` gains `^(pop\|bullshit)/` | `test_memory_brief_cli.py` (R8 3 cases, G3 2) |
| R9 (D6) | `scripts/lint-gmd.sh`: `--check` and `--view DOC` taken off the arguments; `RMX_CHECK_ON` is check-only; by hand a render step (`section.py view render` over the scope that exists) runs before the three checks and its exit counts; `# gate-file: tools/gmd/section.py`; `scripts/checks/gmd-lint.sh` and `scripts/ptest.py`'s merge gate pass `--check` | `::test_lint_gmd_renders_by_hand_and_only_checks_at_the_gate` (6) |
| R10 (D4) | `checks.pop_sources` | `::test_pop_in_commit_reads_the_sources_lint_renders` (2) |
| gap (GREEN) | the `--head` path of `_own_change` | `test_instruction_checks.py::test_pop_in_commit_head_reads_a_record_moved_by_git_mv` |

D3's rule text: the POP lead paragraph, `#rule-current-state` (with `#rule-record-template`,
a fenced record template) and `#rule-one-home`; `OPEN.md` `#rules` and the `question-column`
paragraph; `CLOSED.md` `#purpose`; `releases.md` `#moved`; ORCHESTRATION `#pop-truth` and
`#reports`; release-deploy `#checklist-release` step 2 (its four literals kept; trimmed to fit
the 2,000 B inject limit of `release-version-gate`); `ch-bsd.local.md` (and `ch-bsd-local`
regenerated); `pop-finished.md` `#kinds` row. `.claude/rmx-instructions.json` and
`ch-bsd-local/SKILL.md` regenerated by the clone's `hooks.render_artifacts` under a throwaway
`HOME` (only those two written; the other installed copies' stamp churn left out, bug-387);
`hooks.check_artifacts` is OK. {#rows-body}

## Tests {#tests}

Mini lane, foreground (logs under `workflow/review-output/`):

- `green-353-red-8c51df11` (before A3): RED's four files (`test_bookkeeping_records.py`,
  `test_instruction_checks.py`, `test_memory_brief_cli.py`, `test_rule_docs_in_graph.py`) at
  `8c51df11` (the code with the migration; its tree is the final one less GREEN's gap test and
  this summary): **1 failed, 510 passed, 1 xfailed**. The failure is R6, for its fixture
  (`#spec-issues` 2): `E AssertionError: POP drift: cannot read workflow/pop/queue/b.md: …`
  at `assert [ln … startswith("POP behind agent-y:")]`, with agent-x's line correctly absent.
- `green-353-once-8c51df11`: `test_instruction_units.py`, `test_repo_hooks_in_sync.py`,
  `test_test_lanes.py` (the ptest tests; bsd-tally's literals are in `test_instruction_units`):
  **512 passed, 1 skipped** (the `-q` log does not name the skip).
- `RMX_DEV_PYTHON=… ./scripts/lint-gmd.sh --check` in the clone after the migration: `gmd lint:
  2209 files, 2206 GMD docs, 0 errors, 0 warnings`; parity `attributes: 266 sets compared, 0
  split(s)`; ledger anchors 0 findings.

- **Final verify** `green-353-final-746b9fff` (mini, RED's four files with GREEN's gap test and
  red-353's A3 fix): **512 passed, 1 xfailed**, exit 0. R6 passes there. {#tests-body}

## The migration and the live check {#live-check}

On a scratch clone of `7a5b1e30` (row 6c escaped there as master did) and on the branch after
merging master: `python3 scripts/records-migrate.py` prints

```
plan-of-plans.md#queue: 24 rows -> 24 records
plan-of-plans.md#plans: 26 rows -> 26 records
plan-of-plans.md#standalone: 9 rows -> 9 records
releases.md#queue-releases: 2 rows -> 2 records
releases.md#proposed-1-0: 7 rows -> 7 records
OPEN.md#root: 17 rows -> 17 records
CLOSED.md#root: 181 rows -> 181 records
moved: t04-r1-S1 (CLOSED.md#root: by closed, 2026-11-18)
moved: s1-r1-s-1 (CLOSED.md#root: by closed, 2026-11-19)
moved: 0930-B1 (CLOSED.md#root: by closed, 2026-12-07 (0.93.0))
moved: 0930-B2 (CLOSED.md#root: by closed, 2026-12-07 (0.93.0))
moved: 0930-B3 (CLOSED.md#root: by closed, 2026-12-07 (0.93.0))
```

266 records. The three 0930 rows move because `2026-12-07 (0.93.0)` sorts after `2026-12-07`
(natural order puts a value after its prefix); moving them keeps the other four 2026-12-07 rows
in place. Measured on the scratch clone:

| measure | before | after |
|---|---|---|
| `bsd-tally.py` output | `tally_old.py` (b06b642c's) on the tables | byte-identical on the records (`cmp`) |
| `pop-drift.py` lines | 0.26 s | identical lines, 0.28 s (the 3 s recall bound) |
| `lint-gmd.sh --check` | 2.69 s, 1940 docs | 2.71 s, 2206 docs, 0/0 |
| `lint-gmd.sh` by hand, one record edited | n/a | 7.2 s, one `rendered workflow/plan-of-plans.md#queue`, exit 0 |
| a POP row-6 state edit | Read of the POP (48,297 B at 7a5b1e30) and an exact-string Edit | `gmd attr set` on `pop/queue/6.md` (934 B), 449 B of diff printed; the render writes the POP, nothing read into context |
| a second run | n/a | `already a view` x7, exit 0, no byte changed |

{#live-check-body}

## Mutation table {#mutation}

Each mutant a scratch ref `mut353-<n>` built
with `git commit-tree` (no working-tree edit), its killing test run alone on the mini lane (A1: lane_runs 25); log
`workflow/review-output/g353-mut-<n>.log`. Mutants 1 and 4 on `967d8555`, the rest on `f7e65e45`;
both trees hold the same code (they differ by the master merge's workflow files). **20 of 20
killed by the named test, no survivor.**

| # | mutation | killing test | result |
|---|---|---|---|
| 1 | `_covered`: any `workflow/*.md` counts as the POP | `test_instruction_checks.py::test_builtin[pop-in-commit/plan-status-with-unread-md]` (G1) | killed, `g353-mut-1`: `E AssertionError: M10: pop-in-commit/plan-status-with-unread-md was let through (exit 0)` |
| 2 | `_covered`: `workflow/pop/` hardcoded | `test_instruction_checks.py::test_builtin[pop-in-commit/view-reads-another-dir]` | killed, `g353-mut-2`: `E AssertionError: pop-in-commit/view-reads-another-dir: pop-in-commit failed on its passing state` |
| 3 | the merge commit's own change ignored (the POP file compared only) | `test_instruction_checks.py::test_builtin[pop-in-commit/pop-record-in-merge-commit-itself]` | killed, `g353-mut-3`: `E … pop-record-in-merge-commit-itself: pop-in-commit failed on its passing state` |
| 4 | bsd-tally reads the rendered tables (b06b642c's reader) | `test_bookkeeping_records.py::test_bsd_tally_reads_the_records`, `test_instruction_checks.py::test_builtin[question-cell/finding-record-without-question]` | killed, `g353-mut-4` (4 failed): `E AssertionError: stale-region-shows-dash: exit 1, want 0` (`OPEN.md:16: BULLSHIT-level row has question '-'`); `record-lacks-its-question: exit 0, want 1` |
| 5 | bsd-tally ignores `where` (every source record in both views) | `test_bookkeeping_records.py::test_bsd_tally_reads_the_records[closed-record]` | killed, `g353-mut-5` (2 failed): `closed-record` (the record counted open and upheld) and `stale-region-shows-dash` (`E … exit 1, want 0`: the record read as both) |
| 6 | question-cell's match misses `findings/` | `test_instruction_checks.py::test_builtin[question-cell/finding-record-without-question]` | killed, `g353-mut-6`: `E AssertionError: M10: question-cell/finding-record-without-question was let through (exit 0)` |
| 7 | pop-drift searches the POP file only | `test_bookkeeping_records.py::test_pop_drift_counts_a_sha_in_a_record` (its agent-x assertion; R6's fixture, spec issue 2) | killed, `g353-mut-7`: `E AssertionError: agent-x's head is named in a record's refs` (the named assertion, not R6's fixture) |
| 8 | an escaped pipe stored escaped | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` | killed, `g353-mut-8`: `E AssertionError: closed row 'i1c-r1-B1': attributes differ from the cells` |
| 9 | the finding title lowercased | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` | killed, `g353-mut-9`: `E AssertionError: records-migrate.py --root: exit 1` (the migration's own compare refuses the lowercased `@title` before R1's title assertion is reached) |
| 10 | the cell-count refusal off (writes a lossy table) | `test_bookkeeping_records.py::test_migration_refuses_a_lossy_table` | killed, `g353-mut-10`: `[pipe-in-code-span]` `E … the refusal does not name '12'`; the other lossy cases are still refused by the row compare (a second guard) |
| 11 | `order` seeded per table | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` | killed, `g353-mut-11`: `E … pop/releases: order ['10', '20', '30', '10', '20', '30'], want [... '60'] (per directory, document order)` |
| 12 | the brief namespaces without their `/` | `test_memory_brief_cli.py::test_contradicted_keeps_a_genuine_corpus_disagreement` (G3) | killed, `g353-mut-12` (2 failed): `[popcorn-notes#x]`, `[bullshitless-notes#x]`, `E assert 0 == 1` |
| 13 | `lint-gmd.sh` renders under `RMX_CHECK_ON` | `test_bookkeeping_records.py::test_lint_gmd_renders_by_hand_and_only_checks_at_the_gate[rmx-check-on]` | killed, `g353-mut-13`: `[rmx-check-on]` `E AssertionError: rmx-check-on: exit 0, want 1` |
| 14 | `--check` passed on to lint | `test_bookkeeping_records.py::test_lint_gmd_renders_by_hand_and_only_checks_at_the_gate[check-flag]` | killed, `g353-mut-14`: `[check-flag]` `E AssertionError: --check reached lint as a path` |
| 15 | `pop_sources` reads fenced markers | `test_bookkeeping_records.py::test_pop_in_commit_reads_the_sources_lint_renders[fixture]` | killed, `g353-mut-15`: `E … workflow/fenced/x.md is read by no view and covered by [...]` |
| 15b | `pop_sources` splits a quoted `from` on its space | `test_bookkeeping_records.py::test_pop_in_commit_reads_the_sources_lint_renders[fixture]` | killed, `g353-mut-15b`: `E … workflow/rows/a.md is read by a view and not by pop_sources ['workflow/pop/queue/']` |
| 16 | `_own_change` without `--no-renames` (both sites) | `test_instruction_checks.py::test_builtin[pop-in-commit/pop-record-archived-by-git-mv]` | killed, `g353-mut-16`: `E … pop-record-archived-by-git-mv: pop-in-commit failed on its passing state` |
| 16h | the made-commit site only | `test_instruction_checks.py::test_pop_in_commit_head_reads_a_record_moved_by_git_mv` (GREEN) | killed, `g353-mut-16h`: `E AssertionError: --head: pop-in-commit failed on a merge whose own change moves a record` |
| 17 | `level` stored as `level` | `test_bookkeeping_records.py::test_migration_writes_one_record_per_row` | killed, `g353-mut-17`: `E AssertionError: open row 't02-r1-S4': attributes differ from the cells` (`level` where `severity` is wanted) |
| a2 | the row check counts any change to a source record | `test_instruction_checks.py::test_builtin[pop-in-commit/record-merge-names-row-unchanged]` (A2 (7)) | killed, `g353-mut-a2`: `E AssertionError: M10: pop-in-commit/record-merge-names-row-unchanged was let through (exit 0)` |

{#mutation-body}

## Spec issues {#spec-issues}

spec issues: (1) The real POP row 6c held `forget --kind code|doc` (6 cells against 5): the
migration refused it as designed; the lead escaped it on master (`494128c4`, ask 1 (a)).
(2) R6 was wrong (reported, not edited): `_clone()` gave clone-x and clone-y the same empty
commit, author and second, so both heads were one sha and agent-y's head was named in record a's
`refs` too. red-353 gave each clone its own commit (A3, `446af650`); R6 passes in the final
verify. (3) question-cell fails at `green-353~1` by design (bsd-tally reads only views; the code
commits carry the D3 rule text of `OPEN.md` and `CLOSED.md`): ask 2, ruled (1) as L605 (the
lead's merge carries the migration in one commit).
(4) The live numbers moved from the spec's (16/26/9/4+7/15/170, one `moved:`): 24/26/9/2+7/17/181
and five `moved:` lines at this sha. (5) Mutant 16 has two sites (`--cached` while a commit is
made, the first-parent diff once made); R3 reaches only the first, so GREEN added the `--head`
test (16h). (6) release-deploy `#checklist-release` is a 2,000 B inject unit: step 2's new
wording was cut to fit (2,004 B on the first try). (7) The by-hand run takes 7.2 s against 2.7 s
check-only: the render step parses the whole scope. {#spec-issues-body}

## Bugs seen {#bugs}

- R6's fixture (spec issue 2): `AssertionError: POP drift: cannot read workflow/pop/queue/b.md:
  [Errno 13] Permission denied: …` at the `POP behind agent-y:` assertion (both clone heads
  `82e9542b…` in the fixture run). A test bug, fixed by red-353 A3.
- The PostToolUse leg on my merge of master (`66ca03b3`): `fixed-is-reachable: bug-614 newly
  read fixed in a commit that is not on master: a fix is recorded on the trunk (R162)`. The row
  equals master's (the merge's second parent), so it is not newly fixed by bug-630's rule; the
  deployed check flagged a merge of master into a branch. Not 35.3's files; named here (L599).
- `scripts/lane-mini.sh` prints `claude plugin` usage text while it waits for a slot
  (`lockf: …/slot.lock: already locked`, then the usage), bug-614's "the mini has no claude"
  family; the run itself was fine.
- My own first lane call was killed by my `timeout 590` before the log came back (no slot was
  free for part of it); re-run in the background with a bounded wait. Not a product bug.
  {#bugs-body}

## Fold A2: bsd-353's 353-B1, S1, S2 {#fold-a2}

rel: evidence-for -> [[bsd-353-56c5cb72#b1]]

- **353-B1** (`158fb3cd`). A file in a view's `from` directory that yields no record was dropped
  uncounted by the renderer and every reader. `scripts/bsd-tally.py` now lists every `*.md`
  each view's `from` names (`lint.view_from`) and refuses one that cannot be read, has no `gmd:`,
  is not 0.2, or yields other than exactly one record, naming `findings/<id>.md`. A new fourth
  step of `scripts/lint-gmd.sh`, `scripts/check-view-sources.py` (a declared gate file, python3,
  both modes, after the render), refuses the same for every view source in the scope, the
  POP's included, naming the repo-relative path. `OPEN.md` gains `#finding-record-template`, a
  fenced 0.2 record with the attributes directly under the heading. Census: the record readers
  are the renderer (35.0's, not changed), `view_records` (bsd-tally), `view_sources`
  (pop-drift, which reads text and needs no record) and `checks.py` (reads records as text):
  the tally and the gate are the two that judge, and both now refuse.
- **S1**: `.claude/checks/release-row-shipped.md`'s statement and fix line,
  `scripts/checks/release-row-shipped.sh`'s message and header comment (the "interim" line
  gone) describe the record's `git mv` to `workflow/finished/pop/releases/`, the render and the
  `pop-finished` `#entries` line; `.claude/rmx-instructions.json` regenerated (render_artifacts,
  throwaway HOME; `check_artifacts` True).
- **S2**: the POP's `#status-lifecycle` `completed` item describes the record move (Q306).
- **Tests:** red-353b's `test_a_record_that_does_not_parse_is_refused` (5 cases) and RED's four
  files at `5398a359` (the migration on `31363567`; the tip's tree differs from it by this
  summary only): `green-353-a2v-5398a359` (mini): **517 passed, 1 xfailed**, exit 0 (the five B1
  cases among them).
- **Mutants** (each on `5398a359`, its killing test alone): `b1a` (bsd-tally skips the source
  check) killed, `g353-mut-b1a` (3 failed: `finding-at-gmd-0.1`, `finding-note-above-attributes`,
  `finding-unreadable`, `E AssertionError: finding-at-gmd-0.1: bsd-tally.py exit 0, want 1`);
  `b1b` (`check-view-sources.py` exits 0 on a problem) killed, `g353-mut-b1b` (3 failed:
  `finding-at-gmd-0.1`, `finding-note-above-attributes`, `pop-row-note-above-attributes`,
  `E AssertionError: finding-at-gmd-0.1: lint-gmd.sh --check exit 0, want 1`).
- **SA-1:** on a migrated scratch clone, the open BULLSHIT `680-b1.md` at `gmd: "0.1"`, with a
  note above its attributes and unreadable, and `pop/queue/35.md` with a note: `bsd-tally.py`
  exit 1 naming `findings/680-b1.md` (the three finding cases), `lint-gmd.sh --check` exit 1
  with `view sources: workflow/bullshit/findings/680-b1.md: …` (or `workflow/pop/queue/35.md`);
  untouched, `view sources: 4 view doc(s), 267 source file(s), 0 not exactly one record`.
- **The migration at this sha:** 24/26/9/2+7/18/181 = 267 records (353-B1's open row joined
  OPEN.md), the same five `moved:` lines.
- A lane named `tests/test_gmd_gate_tree.py`, which no longer exists (`lint-gmd.sh`'s comment
  still names it; the gate-file census is in `test_instruction_checks.py`): exit 4, no tests
  ran (`green-353-a2-5398a359`); re-run without it. {#fold-a2-body}

## Self-audit {#self-audit}

```
SA-1 real:     python3 scripts/records-migrate.py (scratch clone, then the branch) -> 266 records,
               the seven count lines, 5 moved: lines; lint-gmd.sh --check -> 0 errors, 0 warnings;
               bsd-tally byte-identical; pop-drift identical, 0.28 s
SA-10 power:   RED's E lines at 4d79ab3b / 1d2b4d10 (red-353 #tests-table); GREEN's gap test
               tests/test_instruction_checks.py::test_pop_in_commit_head_reads_a_record_moved_by_git_mv
               fails on mut353-16h: E AssertionError: --head: pop-in-commit failed on a merge
               whose own change moves a record (g353-mut-16h)
SA-8 handoff:  none open: R6's fixture -> red-353 A3 (fixed, 446af650); ask 2 -> L605;
               mutants: 20 of 20 killed (#mutation), b1a and b1b killed (#fold-a2);
               bsd-353's M1, M2 -> bug-696, bug-697 (the lead's)
```

{#self-audit-body}
