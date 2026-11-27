---
gmd: "0.1"
id: agent-brief-green-i1d
title: "GREEN brief: task-I1.d first skills and triggers; the lead's rulings on RED's traps (L278)"
tags: [agent-brief, green, i1d, plan-32, skills]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: I1.d first skills {#root}

rel: implements -> [[task-I1.d-first-skills]]

You are the GREEN implementer for [[task-I1.d-first-skills]]
(`workflow/plans/plan-32-tasks/task-I1.d-first-skills.md`). RED is done: red-i1d's tests
`049e6119` and notes at `6f670c66`, on branch `task-I1.d-first-skills` in
`/Volumes/littlebig/refmatrix-red-i1d`. The lane run `i1d-red-r6` showed 48 failed and 89 passed;
14 mutants were killed. Change `src/` (and the packaged `src/refmatrix/templates/` files the spec
names) so that RED's failing tests pass. Write no tests and edit none of RED's. If a test looks
wrong, stop and report it, with the reason. {#role}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-green-i1d`, cut from the dev tree's `master` at this
  brief's commit. It holds I1.b3 (`58649a55`) and 0.87.0. Never write in `refmatrix-red-i1d`.
- **Start:** merge RED's branch into yours (`git fetch /Volumes/littlebig/refmatrix-red-i1d
  task-I1.d-first-skills`, then merge). L278 (1): GREEN starts on I1.b3's merge, never on
  `7b6c8bef`. Then re-run RED's files on your base and compare by E line with RED's notes
  (`workflow/review-output/i1d-red-notes.md` `#e-lines`). A test that now passes, or that fails
  for another reason, is reported before you build.
- **Rules:**
  - every live store is read-only to you; use `scripts/rmx-master` read verbs;
  - never `find /`, never export `REFMATRIX_ROOT`;
  - commit at natural points and never push.
- **Tests:** only `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (group A), on a
  committed sha, with at most 2 runs at a time and a deadline on every wait.
  - bug-297 fails on every slot for environmental reasons.
  - bug-345 (`test_task3_6_r9_remedy`'s spec path) is fixed on master `d4680cb3`.

{#where-body}

## Lead rulings on RED's traps (L278, binding) {#rulings}

1. Pack order is i1b3-r1-B2, folded upstream at `7512cb94`.
2. **Merge order: I1.c before I1.d.** The two `version-edit` cases stay red until I1.c merges.
   Your branch rebases onto I1.c's merge before its ch-bsd pass; the lead tells you when.
3. Shared test, at that rebase:
   - I1.d keeps I1.c's `test_this_checkouts_local_units`, `install_checkout_local` and
     `checkout_local_files`, and drops its own;
   - the rebase checks that each name is defined once;
   - every I1.d gate id is added to I1.c's table of checked first outcomes, each row seen failing
     before GREEN.
4. Both of RED's harness changes are accepted.
5. AC-2's two doc entities per GMD file are **bug-334**. AC-2 stays on I1.d's large path, as the
   spec says. **Measure first:** on a read-only copy of the live catalog (copy
   `/Users/tholley/claude_tools/refmatrix/.refmatrix/catalog.read.duckdb` to your clone's scratch
   space, open it with duckdb `read_only=True` under `.venv-eval`), check whether every GMD file in
   a walked tree is doubled. Report the count before you build AC-2.
6. M3: the compile refuses a root-pointed gate only over 2,000 B. RED's `from:` pin is the killer.
7. Every contract in RED's `#trap-open` is accepted as pinned.
8. I1.c D3 resolves a relative `file_path` against the envelope's `cwd`. I1.c GREEN owns that, so
   I1.d's packaged and local fixtures may use a relative `file_path` once I1.c merges.

{#rulings-body}

## Done when {#done}

- RED's failing tests pass on your final sha, except the two `version-edit` cases that wait for
  I1.c (L278 (2)).
- A mutant on each `src/` change fails a test. Logs go in `workflow/review-output/i1d-green-mut-*`.
  Commit before mutating; restore with `git checkout`; clear `__pycache__` after each batch.
- The I1.d verify set passes on the final sha: the I1.d test files, every importer of a changed
  module, and the nine repo guards. Compare E lines with master.
- A short summary on the branch (`workflow/implementation_summaries/task-I1.d-first-skills.md`),
  with the self-audit answers.
- You return a report as text by `SendMessage`: the sha, the logs, the mutant table, bug-334's
  count, and any flags.

Time box: 120 minutes from dispatch. The ch-bsd pass and the rebase onto I1.c come after you,
on the lead's word. {#done-body}
