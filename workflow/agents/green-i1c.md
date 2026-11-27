---
gmd: "0.1"
id: agent-brief-green-i1c
title: "GREEN brief: task-I1.c first denies; the lead's rulings on RED's traps (L279)"
tags: [agent-brief, green, i1c, instructions, denies]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: I1.c first denies {#root}

rel: implements -> [[task-I1.c-first-denies]]
rel: depends-on -> [[agent-brief-red-wave-1126]]
rel: depends-on -> [[agent-brief-green-i1b3#rulings]]

You are the GREEN implementer for [[task-I1.c-first-denies]]. Read the spec, then RED's tests
at the rebased RED sha `84a37478` (on I1.b3's fold head `94c6c95e`; notes at `e05a0121`), and RED's notes
`workflow/review-output/i1c-red-notes.md` (`#e-lines`, `#traps`, `#mutations`). Both are in
the clone. Write the units, the practice pack and D3's `src/` clause so that RED's failing
tests pass. Write no tests, and edit none of RED's. If a test looks wrong, stop and report it,
with the reason. {#role}

## Where {#where}

- **Clone:** `/Volumes/littlebig/refmatrix-green-i1c`, cloned from `refmatrix-red-i1c`. Never
  write in the RED clone. Use branch `task-I1.c-first-denies` at the rebased RED sha, which
  sits on I1.b3's fold head. Commit at natural points. Never push.
- **Rules:** every live store is read-only to you; use the `scripts/rmx-master` read verbs.
  Never `find /`. Never export `REFMATRIX_ROOT`.
- **Tests:** only `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh` (six slots),
  on a committed sha, with a deadline on every wait. Read the lane log yourself.
- **bug-297:** `test_gmd_lint_requires_version` fails on every lane slot for environmental
  reasons. Compare its E lines against master.
- **The replay record (AC-7, AC-11) is the lead's.** It reads live STM rings, so it is not
  yours to write. `test_replay_record_covers_first_denies[record]` stays red on your branch
  until the lead commits the record. The three planted cases must pass.

{#where-body}

## Lead rulings on RED's traps (L279, binding) {#rulings}

- **T1-T18:** accepted as RED pinned them. The ones that shape `src/`:
  - **T3:** D3 resolves a relative `file_path` against the envelope's `cwd` before judging its
    directory. Never resolve against the process cwd: mutant O4 must fail.
  - **T4:** a directory that does not exist yet is judged at its nearest existing ancestor.
  - **T6:** `commit-before-mutation`'s `when` uses top-anchored pathspecs (`:(top)`,
    `:(top,exclude)tests/`).
  - **T8:** every bind carries a prefilter.
  - **T9:** `pytest` inside a path (`/private/tmp/pytest-of-…`) never fires R047 or R048.
  - **T14:** `lead-writes-src` is held to 600 B and has an `Instead:` line.
  - **T18:** a counted failure is never a pass.
- **T19, amended:** `version-edit` also covers MultiEdit, checking each `edits[*].new_string`.
  Today `decide` reads a match key only at the top level of `tool_input`, so it must also look
  inside `edits[*]` (RED's fire[9], mutants M3 and O10).
- **The relative cases stay** (`relative-into-store`, `relative-out-of-store`): the joined
  `cwd` + `file_path` is normalised before `store_tree` walks it (mutant O9).
- **Six existing tests were changed by RED** for packaged units (notes `#changed`), and these
  stand.
- **D5:** `enforce-test-to-file.sh` is not deleted on this branch; it is deleted in the
  window-1 commit.

{#rulings-body}

## Verify, mutations, summary {#verify}

1. **Verify set:**
   - RED's 5 files;
   - every test file that imports a module you change (list them by grep);
   - the nine repo guards;
   - `rmx install-hooks --check` from the dev venv in a sandbox;
   - `./scripts/lint-gmd.sh`, at 0 errors.
   Regenerate `.claude/rmx-instructions.json` and the prefilter sidecar, so that
   `test_repo_hooks_in_sync` passes.
2. **Mutations:** RED's M1, M2a-M2i and O1-O8, plus RED's MultiEdit mutant, each applied alone
   to your change. Each must FAIL its named test, not hang. Restore with `git checkout` in its
   own command, and clear `__pycache__` after the batch.
3. **Real run:** in a sandbox project with the real generated hooks, fire one deny for each of
   `dev-rmx-live-store`, `version-edit` (Edit and MultiEdit) and `test-output-to-file`, and show
   the `lead-writes-src` gate passing on the retry. Paste the stdout and the ledger rows.
4. **Summary:** write `workflow/implementation_summaries/task-I1.c-first-denies.md` (GMD): the
   changes, the lanes, the mutation table, the real run and the self-audit. Report the shas and
   the counts to the lead as text.

{#verify-body}
