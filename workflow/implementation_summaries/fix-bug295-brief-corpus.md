---
gmd: "0.1"
id: impl-fix-bug295-brief-corpus
title: "bug-295: corroborated reads the brief's own corpus; the op's plan exclusion is pinned (GATE t05-c2-MB1d)"
tags: [implementation-summary, bug-295, brief, one-corpus, caller-plan, corroborated, mutation]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
---

# bug-295: corroborated reads the brief's corpus {#root}

rel: implements -> [[bug_registry]]
rel: derives-from -> [[task-26.6-compile-subject-hygiene#rm-one-corpus]]

A small fix (CLAUDE.md `#task-completion-workflow` step 3), one agent (fix-295), branch
`fix-bug295-brief-corpus` in `/Volumes/littlebig/refmatrix-bug295`. It has two parts: the
detector fix, and a killing test for the open GATE t05-c2-MB1d. RED is `066d025c`, the fix
is `1df1ea5c`, and the merge of master `063a9fb8` (registry columns, L272) follows. {#lead}

## What changed {#changes}

- **`src/refmatrix/brief.py`.** `corroborated` now takes `corpus` (ids) as a required
  keyword. It drops every cluster member outside the corpus BEFORE `min_members` /
  `min_dates`, so the member count, the days, the finding and the evidence all describe the
  corpus `stats.memories` states. `compile_briefs` passes `rows`, the same set
  `_plan_unplaced` and `singleton` read. The keyword is required, not defaulted, because a
  detector that silently reads the whole plan is the bug. {#c-brief}
- **`src/refmatrix/daemon.py`.** Unchanged. `exclude_mtypes=brief_mod.EXCLUDE_MTYPES` in
  `_op_memory_brief` is now pinned (see [[#tests]]). {#c-daemon}
- **`tests/test_brief_detectors.py`.** The three unit cases pass `corpus=` (now
  required). {#c-unit}

## Tests {#tests}

Both are in `tests/test_brief_real_daemon.py` and run against a REAL spawned daemon
(`spawn`, short mkdtemp root). No fake is added: the embedded saved row is real store
state, written with `upsert_vector` the way the embedder writes it. {#tests-lead}

- `test_a_caller_plans_subject_counts_only_the_briefs_corpus[default-knobs |
  members-under-threshold-after-filter]`: this goes through the `rmx_memory` brief verb with
  a caller plan whose cluster holds the four SUBJECT rows plus two saved
  `brief/corroborated` rows. With default knobs the brief has 4 members and 4 corpus ids as
  evidence. With `min_members=5` no corroborated brief is emitted. {#t-caller-plan}
- `test_the_compiling_ops_own_plan_never_holds_an_embedded_saved_brief`: this calls the
  `memory_brief` op with `compile: true` over a store with one EMBEDDED `brief/singleton` row
  parallel to `lone-0`. A witness first checks the case can fail: a dry-run
  `memory_compile` at default exclusions DOES cluster `lone-0` with that row. The op's brief
  must still name all 14 loners as singletons. {#t-mb1d}

**Seen failing first** (`bug295-red.log`, `066d025c`, base src). The new tests: 2 failed,
1 passed. The MB1d test passes at base because base keeps the exclusion; it fails under
mutation a below. {#red}

- default-knobs: `E assert [1, 2, 3, 4, 22, 23] == [1, 2, 3, 4]` (`'6 memories across 4
  distinct days'`)
- members-under-threshold-after-filter: `E assert 1 == 0` (fired with `members: 6`)

## Mutations {#mutations}

Each mutant is a detached commit on top of `1df1ea5c`. Each was run on its own lane over
`tests/test_brief_real_daemon.py` and `tests/test_brief_detectors.py`. Afterwards the
sources were restored with `git checkout -- src/...` and `__pycache__` was cleared. Every
mutant FAILED a test; none hung. {#mut-lead}

| id | mutant sha | change | log | result | E line |
|---|---|---|---|---|---|
| a (MB1d) | `f1f897a2` | `exclude_mtypes=brief_mod.EXCLUDE_MTYPES` dropped from `_op_memory_brief` | `bug295-mut-a.log` | 1 failed, 42 passed | `assert ['lone-1', … ] == ['lone-0', … 'lone-13', …]` (`test_the_compiling_ops_own_plan_never_holds_an_embedded_saved_brief`) |
| b | `39b98641` | corpus filter removed (`members = listed`) | `bug295-mut-b.log` | 2 failed, 41 passed | `assert [1, 2, 3, 4, 22, 23] == [1, 2, 3, 4]`; `assert 1 == 0` |
| c | `2596eff8` | member threshold read on the unfiltered list (`len(listed)`) | `bug295-mut-c.log` | 1 failed, 42 passed | `assert 1 == 0` (`[members-under-threshold-after-filter]`, a 4-member brief emitted) |

{#mut-table}

## Lane logs {#lanes}

| log (`workflow/review-output/`) | sha | files | result |
|---|---|---|---|
| `bug295-red.log` | `066d025c` | the 3 new tests (`-k`, RED display only) | 2 failed, 1 passed |
| `bug295-verify.log` | `1df1ea5c` | the brief files, every test importer of `brief` or its seed helpers (`test_brief_{bsd_r1,detectors,gmd,real_daemon,surfaces}`, `test_bsd_findings_ledger`, `test_bug198_brief_compile_scope`, `test_bug200_brief_compile_real_daemon`, `test_memory_compile_remedy_r1`, `test_plan7_10_remedy_r4`, `test_read_path_partition_and_budget`) and the 9 repo guards | **539 passed in 270.62s** |

`daemon.py` and `cli.py` (the `src` importers of `brief`) are unchanged. Their brief paths
are covered by the files above. {#lanes-note}

## Left open {#open}

- **A corpus row clustered only with out-of-corpus rows disappears from the report.** In a
  caller plan, a cluster such as `{lone-0, brief-x}` is filtered to one corpus member. It
  then fails `min_members`, it is not in `unclustered` (so it is not a singleton), and
  `_plan_unplaced` treats it as placed (so it is not counted as a skip). That row is
  silently dropped, which breaks the module's rule 3 (counted skips). The op's own plan
  cannot reach this case, because its exclusion keeps `brief/*` out. Only a caller plan
  can. It needs a decision: treat the row as a singleton, or count it as a skip. Not built
  here. {#open-lone-survivor}
- The MB1d killing test observes the exclusion through this same `lone-0` effect. If the
  row above is later made a singleton, the test needs another observable (for example,
  the op returning the plan's `stats.candidates`). {#open-mb1d-observable}
- `workflow/bullshit/OPEN.md` row t05-c2-MB1d is left to the lead, who closes it with
  `fixed <sha>` once the sha is on `master`. {#open-ledger}
