---
gmd: "0.1"
id: agent-brief-build-291
title: "Brief: build-291, task 29.1 (registry triage: one status grammar, a checker that fails on a bare open), POP row 6, small path"
tags: [agent-brief, plan-29, task-29.1, registry, bugs, triage, row-6]
metadata:
  node_type: brief
  created: 2026-11-29
---

# build-291: task 29.1, the registry triage {#root}

rel: implements -> [[task-29.1-registry-triage#requirements]]
rel: depends-on -> [[spec-alignment-2026-11-26#rows-6-8]]
rel: depends-on -> [[plan-review-2026-11-13#p1]]

You are build-291, on POP row 6. 29.1 gives the open bug registry one status grammar, triages every
not-fixed row to `scheduled → <owner>`, `deferred: …; review <date>` or `closed: …`, and adds
`scripts/check-bug-registry.py`, which fails on a bare `open`. It starts after row 4's clean run.
{#lead}

## Size {#size}

**Small** (ORCHESTRATION `#task-small`), on the reading in [[#rulings]] item L296 (6): no `src/`
change. The deliverables are a new gate script, its tests and fixture, registry status cells, and
three doc or rule edits. You write the test first, see it fail, then write the checker and do the
triage. The 26 checker mutations stand: a gate script outside `src/` counts as `src/` for the
mutation rule (Q74 = a, L244; L296 (4)). There is no ch-bsd pass; the lead reads the diff. If the
lead rules instead that I1.e's `fixed-is-reachable` builtin in `src/refmatrix/checks.py` changes,
the task becomes large and this brief is re-cut. {#size-body}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-build-291`, branch `task-29.1-registry-triage`, base
  `<BASE>` (master after row 4's clean run). The clone takes lane group B from its name.
- **Commits:** on that branch only. Use three commits, as R7 requires: the checker and its tests;
  the registry's status cells and repaired rows; the docs.
- **Merging master in:** `workflow/bug_registry.md` keeps growing while you work, because every
  agent may log rows (L337 (6)). Merge master in with `scripts/merge-master.sh` immediately before
  the triage commit, and re-count then.

{#where-body}

## Read first {#read}

- The spec, whole: `workflow/plans/plan-29-code-quality-tasks/task-29.1-registry-triage.md`. Its
  `#amended-2026-11-26` list is binding; the revision notes are history.
- `workflow/measurements/spec-alignment-2026-11-26.md` `#rows-6-8` and `#rows-6-8-rulings`.
- `workflow/bug_registry.md` (`#status`, `#registry`) and `.claude/rules/bug-registry.md`, as they
  stand at base.
- I1.e's check runner, which shares this task's ground (L296 (6)):
  - `src/refmatrix/checks.py`'s `fixed-is-reachable` and `registry-row` builtins;
  - `.claude/checks/fixed-is-reachable.md`;
  - `src/refmatrix/templates/checks/registry-row.md`.
- The track table: `workflow/archive/plan-review-2026-11-13.md` `#p1`.

{#read-body}

## Rulings you need {#rulings}

- **L296 (1):** a POP queue row with no spec file is a valid owner, written
  `scheduled → plan-of-plans#<row>`.
- **L296 (4) and L244 (Q74 = a):** the 26 checker mutations stand.
- **L296 (6):** 29.1, 29.2 and I1.e get one ancestor check and one commit gate, and the task that
  lands second registers with the first. I1.e landed first (merged `98d4b9cc`), so the spec's "if
  I1.e's runner is merged at base" branch applies:
  - the checker registers there as a check unit, `--overdue` included;
  - `CLAUDE.md` gains no `#before-commit` or `#cleanup-phase` line.

  How the single ancestor test is shared is [[#open]] item 1, for the lead. Do not build it before
  that ruling arrives.
- **L296 (7):** R5 edits `.claude/rules/bug-registry.md` as it stands at base, with the M8 columns
  kept. I1.f is not merged at master `c4b066d6`, so this is the plain-file branch; if I1.f merges
  first, the general rule goes in the template and the refmatrix grammar in the project layer.
- **L272:** the registry header has 11 cells. The checker reads the count from the header.
- **L128:** the `legs_ms` item is gone from `#homes-new-work`.
- **L165 and L337:**
  - one page, lean;
  - only BULLSHIT and GATE hold the merge;
  - you may log a flake or an incidental defect as `<IDS>`.

{#rulings-body}

## Open, for the lead {#open}

1. **One ancestor test.** The spec says I1.e's `fixed-is-reachable` "calls this script's ancestor
   rule". L296 (6) says the second task registers with the first. Options:
   - **(a, rec)** I1.e's builtin stays the one implementation; the checker's
     `fixed-ancestor`/`fixed-git` rules call it through `rmx rules builtin`, or import
     `refmatrix.checks` under the wrapper's dev interpreter. No `src/` change, so small.
   - **(b)** the builtin delegates to the script: a `src/` change on a shared path, so large.
2. **Precondition (step 0, the lead's).** The triage does not start while any spec that has an
   implementation summary still reads other than `completed`. The lead corrects that frontmatter
   first.

{#open-body}

## Hard rules {#hard-rules}

- **Shared files:**
  - `workflow/bug_registry.md`: every agent appends to it;
  - `.claude/rules/bug-registry.md`: I1.f's packaged rule;
  - the check unit you add, and so the generated `.claude/rmx-instructions.json`, which the
    instruction chain also owns;
  - `README.md` (R6).

  So 29.1 does not run beside I1.f, nor beside another instruction task's artifact change (I1.g).
  Its check-unit commit lands after any such task merges.
- **History:** a row's non-Status cells stay byte-identical; text is appended to Status, never
  removed (AC-6, `--history-against <triage commit>^`).
- **Read-only against every live store:** never export `REFMATRIX_ROOT`, and never search from `/`.
- **Lanes:**
  - the mini first, then local group B;
  - at most 2 runs at a time, on AC power, committed shas only;
  - output to `workflow/review-output/task-29.1-*.log`.
- **Verify set:**
  - the new file: `tests/test_bug_registry_triage.py`, with `tests/fixtures/bug_registry_mustfail.md`;
  - tests that read the registry or the check runner: `tests/test_instruction_checks.py`,
    `tests/test_instruction_dispatch.py`, `tests/test_bug225_handoff_trunk.py`,
    `tests/test_bug230_repo_scope_gate.py`, `tests/test_task3_6_r9_remedy.py`;
  - tests of the compiled artifacts, needed once a check unit is added:
    `tests/test_instruction_units.py`, `tests/test_hooks_reproducible.py`;
  - the nine repo guards.
  - The lead runs `tests/test_repo_hooks_in_sync.py` and `tests/test_gmd_lint_requires_version.py`
    on the merged dev tree; they are devtree tier.

{#hard-rules-body}

## Orient first {#orient}

- `rmx-master memory recall "registry triage status grammar bare open"`.
- `rmx-master context` on `fixed-is-reachable`, `registry-row` and `bsd-tally`.
- Search the registry on the family `docs-process`, and on "status", "malformed row" and "cell
  count".

Name the findings in the summary. {#orient-body}

## Artifact and report {#artifact}

- **Re-count first.** The spec's `f3709d2` counts are stale. At `c4b066d6` the table has 362 rows;
  about 130 are not fixed (114 `open`, 7 `recurring`, 1 `suspected`), and several cells split
  wrongly on a naive `|`. Re-count at your base and at the triage commit's parent.
- **The summary:** `workflow/implementation_summaries/task-29.1-registry-triage.md` holds:
  - the triage table and the counts (AC-5);
  - the RED E line;
  - each of the 26 mutants with its failing rule;
  - the `--history-against` output;
  - the README diff;
  - the self-audit answers.
- **Report** to the lead as text: head sha, tallies, open items. Do not merge to master.
- **Box:** 180 minutes (the triage is ~130 rows). Report when blocked.

{#artifact-body}
