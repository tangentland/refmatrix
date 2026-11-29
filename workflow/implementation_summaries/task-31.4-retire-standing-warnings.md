---
gmd: "0.1"
id: impl-task-31-4-retire-standing-warnings
title: "Task 31.4: zero standing lint warnings: the gate runs lint --strict, the save-state type is known, 38 instances fixed"
tags: [implementation-summary, plan-31, task-31.4, lint, gmd, warnings]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-29
---

# Task 31.4: zero standing lint warnings {#root}

rel: implements -> [[task-31.4-retire-standing-warnings]]

Small path (L295 (1)): one agent, build-314, wrote the tests and then the fix. Clone
`/Volumes/littlebig/refmatrix-build-314`, branch `task-31.4-retire-standing-warnings`, base
`be32c1f3`. The brief is `workflow/agents/build-314.md` on `master` (`e58123ac`, after this
branch's base, so it is cited in prose). {#lead}

## Step 0: the recount at base {#baseline}

`RMX_DEV_PYTHON=<dev tree>/.venv-eval/bin/python bash scripts/lint-gmd.sh` in the clone at
`be32c1f3` (the resolver chose the dev tree's memory dir through the origin): `1438 files, 1435
GMD docs, 0 errors, 93 warnings [phase 2 cross-doc]`; parity 0 divergent; ledger anchors 18 docs,
332 bullets, 0 findings. Log `workflow/review-output/task-31.4/step0-base-be32c1f3.log`. {#baseline-run}

| Class | At `f3a508f` (spec) | At `be32c1f3` | At the tip, memory dir as of 2026-11-29 | At the tip, with the lead's D9 edit |
|---|---|---|---|---|
| `unknown-memory-type` | 47 | 50 (every `savestate_*.md`) | 0 | 0 |
| `rel-target-shape` | 28 in 19 files | 29 in 20 files | 0 | 0 |
| `ambiguous-stem` | 9 in 5 files | 9 in 5 files | 0 | 0 |
| `unknown-verb` | 5 | 5 (the memory dir) | 5 | 0 |
| **total** | **89** (37 repo, 52 memory) | **93** (38 repo, 55 memory) | **5** | **0** |
{#baseline-table}

What moved since `f3a508f`: three more save-states (`unknown-memory-type` 47 to 50), and one
new `rel-target-shape`, `workflow/bullshit/2026-11-27-0820-i1c-c-22c1a652.md:148`, whose target
was an escaped wikilink (`\[\[task-I1.c-first-denies#ac-7]]`). The tip columns are
[[#tip-run]]. {#baseline-moved}

**Buckets of [[task-31.4-retire-standing-warnings#r4-rel]] at base** (each target resolved with
the vendored linter's own parser over the gate's scope):

| Bucket | Spec, at `f3a508f` | At `be32c1f3` | Fix |
|---|---|---|---|
| doc and anchor on `master` | 7 | 21 | the code span becomes the wikilink |
| doc on `master`, anchor missing | 8 | 2 | `[[bug_registry#registry]]`, the row in the attributes |
| doc not on `master` | 7 | 0 | none (empty, as the 2026-11-26 amendment expected) |
| not a GMD doc | 6 | 6 | prose |
{#buckets-table}

Bucket 1 grew by the 7 lines of bucket 3 (both docs are on `master`), 6 of bucket 2's 8 (the
anchors `task-bug185-bulk-gmd-ingest#r10`, `#open-finish-stop` and
`plan-26-memory-organisation#user-gates` exist now) and the new i1c-c line. {#buckets-moved}

## The 29 `rel:` lines {#rel-lines}

All in `workflow/bullshit/` unless named; only the `rel:` line changed in each file.

| File:line | Was | Now | Bucket |
|---|---|---|---|
| `2026-11-13-1556-bug212-r2-r3-67f55cb.md:21` | `` `impl-task-bug212-worktree-hook-crashes` `` | wikilink, same id | 1 |
| `…bug212-r2-r3-67f55cb.md:22` | `` `bsd-bug212-r1-b024a95` `` | wikilink | 1 |
| `…bug212-r2-r3-67f55cb.md:95` | `` `INTEGRATION#sync-tracked-catalog` `` | wikilink to `refmatrix/INTEGRATION#sync-tracked-catalog` | 1 |
| `2026-11-13-1619-bug216-r1-df092ac.md:176` | `` `task-bug216-rule-docs-in-graph#rev-5-why` `` | wikilink | 1 |
| `2026-11-13-2300-spec-t2-r1-b5fe2d3.md:198` | `` `plan-26-memory-organisation#user-gates` `` | wikilink | 1 |
| `2026-11-13-2310-spec-t56-r1-fecda59.md:336` | `` `task-bug185-bulk-gmd-ingest#r10` `` | wikilink | 1 |
| `2026-11-13-2330-spec-t4-r1-db701e8.md:210` | `` `task-bug216-rule-docs-in-graph#r13` `` | wikilink | 1 |
| `…spec-t4-r1-db701e8.md:368` | `` `task-bug185-bulk-gmd-ingest#open-finish-stop` `` | wikilink | 1 |
| `2026-11-13-2355-spec-t56-r2-02eab43.md:257` | `` `task-bug185-bulk-gmd-ingest#r10` `` | wikilink | 1 |
| `2026-11-14-0020-spec-t4-r2-4133f35.md:319` | `` `task-bug185-bulk-gmd-ingest#r10` `` | wikilink | 1 |
| `2026-11-14-0040-spec-t56-r3-e4dc31b.md:365` | `` `task-dq1-operational-content-out-of-graph` `` | wikilink | 1 |
| `2026-11-14-0045-spec-t4-r3-e591c60.md:131` | `` `task-bug185-bulk-gmd-ingest#r10` `` | wikilink | 1 |
| `2026-11-14-0110-spec-t56-r4-5aef7f2.md:146` | `` `task-dq1-operational-content-out-of-graph` `` | wikilink | 1 |
| `2026-11-14-0115-task25.1-r8-f656f78.md:33` | `` `task-25.1-recall-hook-byte-budget#rev-round-7` `` | wikilink | 1 |
| `…task25.1-r8-f656f78.md:34` | `` `task-25.1b-hook-output-ladder-and-spill` `` | wikilink | 1 |
| `…task25.1-r8-f656f78.md:137` | `` `task-25.1b-hook-output-ladder-and-spill#r17` `` | wikilink | 1 |
| `…task25.1-r8-f656f78.md:214` | `` `task-25.1-recall-hook-byte-budget#j3-subjects-exempt` `` | wikilink | 1 |
| `2026-11-14-0120-spec-t56-r5-7b2aaf7.md:97` | `` `task-dq1-operational-content-out-of-graph` `` | wikilink | 1 |
| `2026-11-14-0130-spec-t56-r6-89b0207.md:81` | `` `task-dq1-operational-content-out-of-graph` `` | wikilink | 1 |
| `2026-11-14-0135-spec-t56-r7-eafd733.md:51` | `` `task-dq1-operational-content-out-of-graph` `` | wikilink | 1 |
| `2026-11-27-0820-i1c-c-22c1a652.md:148` | escaped `\[\[task-I1.c-first-denies#ac-7]]` | wikilink | 1 |
| `…bug212-r2-r3-67f55cb.md:20` | `` `bug_registry#bug-212` `` | `[[bug_registry#registry]] {row=bug-212}` | 2 |
| `…bug212-r2-r3-67f55cb.md:23` | `` `bug_registry#bug-214` `` | `[[bug_registry#registry]] {row=bug-214}` | 2 |
| `2026-11-09-0115-task-3.7-remedy-r3-b0cc89b.md:153` | `` `.claude/agents/ch-bsd.md#unanchored-deferral` `` | prose: "Contradicts `…` (an agent definition, not a GMD doc: cited in prose, not an edge)." | 4 |
| `2026-11-09-0224-task-3.7-remedy-r4-e4faf32.md:225` | `` `.claude/agents/ch-bsd.md#mock-growth` `` | prose, the same form | 4 |
| `2026-11-09-1058-task-3.7-remedy-r5-e285c1c.md:97` | `` `.claude/agents/ch-bsd.md#cheap-fix-detection` `` | prose | 4 |
| `…remedy-r5-e285c1c.md:137` | the same target | prose | 4 |
| `2026-11-09-1954-task-3.7-remedy-r6-dae0f9e.md:143` | the same target | prose | 4 |
| `docs/gmd-migration-guide.md:22` | `docs/` | prose: "This guide is part of `docs/` (a directory, not a GMD doc: …)." | 4 |
{#rel-lines-table}

Each line keeps its verb. 23 edges now exist that were written but never landed; 6 lines that
asserted an edge to a non-doc are prose. {#rel-lines-effect}

## The nine stem links {#stems}

Every `[[adr-template]]` sentence means the copy-paste ADR starter in `docs/templates/` (id
`refmatrix/adr-template`; the other holder, `workflow/templates/adr-template.md`, is id
`adr-NNNN-kebab-title`), and every `[[INDEX]]` sentence means the catalogue of `docs/` (id
`refmatrix/INDEX`; the other holders are `WORKFLOW_INDEX` and the id-less
`workflow/bullshit/INDEX.md`). {#stems-choice}

| File:line | Now |
|---|---|
| `docs/INDEX.md:71` (`rel: catalogs`) | `[[refmatrix/adr-template]]` |
| `docs/INDEX.md:77` | `[[refmatrix/adr-template]]` |
| `docs/adr-format.md:11` (`rel: related-to`) | `[[refmatrix/adr-template]]` |
| `docs/adr-format.md:245` | `[[refmatrix/adr-template]]` |
| `docs/agent-doc-primer.md:149` | `[[refmatrix/adr-template]]` |
| `docs/agent-doc-primer.md:661` | `[[refmatrix/adr-template]]` |
| `docs/architecture/ARCHITECTURE_INDEX.md:11` | `[[refmatrix/INDEX]]` |
| `docs/architecture/ARCHITECTURE_INDEX.md:62` (`rel: related-to`) | `[[refmatrix/INDEX]]` |
| `docs/architecture/README.md:12` | `[[refmatrix/INDEX]]` |
{#stems-table}

## What changed {#changes}

Commits on the branch, in order: `a754f618` (RED: the new test file and AC-1), `d01501be` (the
38 instance lines), `0cb48d0c` (R5's instruction text), `5731a5af` (RED: AC-6's upstream check),
`a9e11b40` (the re-vendored linter and the wrapper flag), `6e1eb471` (the shared gate verdict
names warnings), then this summary. {#commits}

- **Upstream** (the lead landed it as GMD `3e6a8e737f4a`, from
  `workflow/review-output/31.4-upstream-lint.patch`): `lint.py` gains `--strict` (any warning
  exits 1, and the summary line ends `(strict: warnings fail)` whenever the flag is on, so a
  clean strict run says it was strict) and `session/recall-state` in `KNOWN_MEMORY_TYPES`;
  `scripts/test-lint-gates.py` gains six `STRICT_CASES`, four of which fail at `efb514a`.
- `tools/gmd/lint.py`: re-vendored from that commit's blob `8380327e`, byte for byte.
- `scripts/lint-gmd.sh`: `python3 "$LINTER" --strict …`, and the header says the gate exits
  non-zero on warnings. Turned on last, in the commit that left the repository's count at zero.
- `tests/test_gmd_zero_warnings.py` (new, lane tier): AC-2 to AC-5 and AC-7, plus the AC-2
  control (a gate tree with no instance passes with zero warnings).
- `tests/test_gmd_lint_requires_version.py` (`devtree`): AC-1
  (`test_the_repo_gate_reports_zero_warnings`), AC-6's upstream check
  (`test_the_upstream_gate_test_proves_strict_and_the_save_state_type`), the decoy-home run
  shared by the two repo-scope tests (`_repo_gate_run`), and `assert_gate_ran_clean` naming
  warnings before the exit check (it called a strict failure "a step did not complete").
- The 29 `rel:` lines ([[#rel-lines]]) and the 9 links ([[#stems]]).
- The instruction text ([[#instruction-diffs]]).
{#changes-list}

## Choices the lead should check {#choices}

- **AC-3 runs each fixture.** "A must-fail fixture" is read literally: a class counts as covered
  only when its fixture, linted alone with `--strict`, exits 1 and its one warning is that class.
  So AC-3 was RED at base for its stated reason (no class had a fixture that fails) and not only
  through M6. It reads the class list with an AST walk of `Issue(…, "warn", "<id>", …)` calls,
  and first proves the reader sees a planted fifth class.
- **AC-2 is parametrised from the linter**, not from the fixture table, so when 31.6 makes
  `ambiguous-stem` an error the case leaves the list with no edit, as the spec's overlap section
  asks. A class with no fixture is an AC-2 failure as well as an AC-3 one.
- **AC-2 asserts which step failed:** `lint-gmd: lint exit 1, anchor parity exit 0, ledger
  anchors exit 0`, so a case cannot pass on a parity or ledger failure.
- **AC-6 gained a test** in the `devtree` file. The spec lists AC-6 as the bug-179 blob test
  staying green "and the upstream gate test carries a `--strict` case and the new type"; nothing
  checked the second half, so the new test reads the upstream gate test for the cases and runs
  it. It failed at upstream `efb514a`: `the upstream gate test lacks the 31.4 cases: ['"--strict"',
  '(strict: warnings fail)', 'session/recall-state', 'feedbak']`.
- **I1.e's `gmd-lint` check text** (`.claude/checks/gmd-lint.md`) is a statement of R097/R098
  (its `census:` line), and I1.e merged before the base, so `#r5-added`'s last clause applies:
  "fix each error it names" became "fix each error and warning it names", and
  `.claude/rmx-instructions.json` was re-rendered with the clone's own `hooks.render_artifacts`
  (only that unit's `text` and `sha` changed; the prefilter and the skills rendered unchanged).
- **The `bug_registry` row attribute** is written `{row=bug-212}`, in the `{key=value}` form of
  the upstream gate test's `{weight=0.5}` case. The parity step agrees (0 divergent).
{#choices-list}

## RED, seen failing at base {#red}

Lane `314-red-a754f618` (mini, rmxtest2, at `a754f618`: base plus the two test files): 8 failed,
3 passed, each failure on its stated reason. {#red-lead}

- AC-2, all four cases: `AssertionError: one `<class>` warning did not fail the gate:`; the
  gate printed `0 errors, 1 warnings`, parity and ledger clean, exit 0.
- AC-3: `AssertionError: fixtures that are not must-fail under `lint.py --strict`:` naming all
  four, each `exit 0`.
- AC-4 `test_strict_exits_1_on_a_warning_and_says_so`: `assert 0 == 1`, the run printing
  `gmd lint: not found: --strict` (the flag read as a target) and `0 errors, 1 warnings`.
- AC-5 `test_a_save_state_memory_type_is_known`: the output held `warn: [unknown-memory-type]
  metadata.type `session/recall-state` not in known memory-type enum`; `test_a_mistyped_memory_type_fails_strict`:
  exit 0 on `feedbak`.
- Passing at base, as designed: the AC-2 control, `test_without_strict_a_warning_still_exits_0`
  and AC-7 (characterizations of today's behaviour; M8 is what they kill).
- AC-1 (`devtree`, in the clone, `workflow/review-output/task-31.4/devtree-red-a754f618.log`;
  9 others passed): `AssertionError: the repo gate does not report zero warnings (memory dir:
  …/-Users-tholley-claude-tools-refmatrix/memory): gmd lint: 1438 files, 1435 GMD docs, 0 errors,
  93 warnings [phase 2 cross-doc]; by class {'ambiguous-stem': 9, 'rel-target-shape': 29,
  'unknown-memory-type': 50, 'unknown-verb': 5}`.
- AC-6 (`devtree`, at `5731a5af`, upstream still `efb514a`): the E line quoted in [[#choices]].
{#red-list}

## The lead's edits {#lead-edits}

**D9 (L125; Q103 = a), six lines in the memory dir**
`~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/`, line numbers as of
2026-11-29: {#d9-lead}

| File | Line | Edit |
|---|---|---|
| `feedback_refmatrix_dev_deploy_split.md` | 23 | delete `rel: amended-by -> [[feedback_deploy_tree_is_the_runtime]]` (forward: `amends` at `feedback_deploy_tree_is_the_runtime.md:46`) |
| `feedback_rmx_binary_is_deploy.md` | 47 | delete `rel: superseded-by -> [[feedback_deploy_tree_is_the_runtime]]` (forward: `supersedes` at `…is_the_runtime.md:45`) |
| `impressions/impression_bsd_worktree_path_collection_count.md` | 46 | delete `rel: superseded-by -> [[impression_bsd_pythonpath_overwrites_ambient]]` (forward: `supersedes` at `impression_bsd_pythonpath_overwrites_ambient.md:40`) |
| `project_daemon_ingest_hard_death_open.md` | 22 | delete `rel: superseded-by -> [[project_daemon_ingest_jetsam_diagnosed]]` (and one of the two blank lines it leaves) |
| `reference_editable_venv_distinfo_lag.md` | 46 | delete `rel: amended-by -> [[feedback_deploy_tree_is_the_runtime]]` (forward: `amends` at `…is_the_runtime.md:47`) |
| `project_daemon_ingest_jetsam_diagnosed.md` | after 23 | add `rel: supersedes -> [[project_daemon_ingest_hard_death_open]]` (line 23's `amends` stays; the spec adds the edge). A retrieval change, to announce: since bug-325 the push channels deliver `project_daemon_ingest_jetsam_diagnosed` in place of `project_daemon_ingest_hard_death_open` |
{#d9-table}

Expected result, measured on a scratch copy of the memory dir with exactly these six edits
(`HOME=<scratch>/home-d9`, the gate at `a9e11b40`): `gmd lint: 1438 files, 1435 GMD docs, 0
errors, 0 warnings [phase 2 cross-doc] (strict: warnings fail)`, parity 0 divergent, ledger
anchors 0 findings, exit 0 (`workflow/review-output/task-31.4/fix-instances-d9-simulated.log`).
Each edited memory's `updated:` is bumped per MEMORY-RULES. Until the edit is made, the gate is
red on these five lines alone, and so are AC-1, `test_the_repo_scope_is_clean_under_the_stricter_gate`
and `test_an_empty_own_slug_memory_dir_falls_back_through_the_real_script` in the dev tree. A
memory written between now and the merge with an undeclared verb or type would add to them
([[task-31.4-retire-standing-warnings#risks-list]] item 1). {#d9-expected}

**`~/.claude/MEMORY-RULES.md` (D10's line and Q104 = a's rewrite), one edit:** {#memory-rules}

- After line 29 (the end of the `#frontmatter` yaml block), add:
  `` `metadata.type: session/recall-state` is the type rmx writes on every save-state (`savestate_*.md`); never hand-author it. The GMD linter's enum knows it (refmatrix 31.4). ``
- Line 92, `Zero errors required. Custom-verb warnings OK.`, becomes:
  `` Zero errors required. A verb outside the standard vocabulary is declared in the project's `.gmd/config.yml` `extra_verbs`; an undeclared verb fails refmatrix's repo gate (`./scripts/lint-gmd.sh` runs lint `--strict`). ``
{#memory-rules-lines}

## The instruction diffs {#instruction-diffs}

Commit `0cb48d0c`, quoted (`#r5`, `#r5-added`; census R097, R098): {#instruction-diffs-lead}

```diff
--- a/CLAUDE.md  (#graph-markdown)
-tooling `tools/gmd/`. Validate before commit: `./scripts/lint-gmd.sh` — zero errors.
+tooling `tools/gmd/`. Validate before commit: `./scripts/lint-gmd.sh` — exit 0: zero errors and
+zero warnings.
--- a/CLAUDE.md  (#before-commit)
-- [ ] GMD lint zero errors (`./scripts/lint-gmd.sh`, memory files via `tools/gmd/lint.py`)
+- [ ] GMD lint exit 0: zero errors and zero warnings (`./scripts/lint-gmd.sh`, memory files via
+      `tools/gmd/lint.py`)
--- a/.claude/PROJECT_PROFILE.md  (#constraints)
-- GMD everywhere: memory files, docs, workflow. Zero lint errors before commit.
+- GMD everywhere: memory files, docs, workflow. Lint exit 0 before commit: zero errors and zero
+  warnings.
--- a/workflow/ORCHESTRATION.md  (#reports)
-(`./scripts/lint-gmd.sh`, 0 errors) before the commit.
+(`./scripts/lint-gmd.sh`, exit 0) before the commit.
--- a/docs/gmd/PRIMER.md  (#rel)
-`part-of`, `motivates`, `catalogs`, `specifies`, `specified-by`. Custom verbs are legal (lint
-warns, doesn't fail).
+`part-of`, `motivates`, `catalogs`, `specifies`, `specified-by`. A custom verb is declared in
+`.gmd/config.yml` `extra_verbs`; an undeclared verb fails this repository's gate
+(`./scripts/lint-gmd.sh` runs the linter with `--strict`).
--- a/.gmd/config.yml
-# Extra recommended verbs for this project. Added to lint's vocab without
-# triggering unknown-verb warnings.
+# Extra recommended verbs for this project, added to lint's vocab. A custom verb is declared
+# here or fails the gate: scripts/lint-gmd.sh runs lint with --strict, so an unknown-verb
+# warning fails it (task 31.4).
--- a/.claude/checks/gmd-lint.md  (I1.e's unit text; .claude/rmx-instructions.json re-rendered)
-Fix: run `./scripts/lint-gmd.sh`, fix each error it names, and stage the fixes.
+Fix: run `./scripts/lint-gmd.sh`, fix each error and warning it names, and stage the fixes.
```
{#instruction-diffs-block}

Not edited, and outside the spec's list: `docs/gmd/PRIMER.md:57` (the single-file
`tools/gmd/lint.py <path>` "zero errors", which stays true: a single-file lint keeps warnings);
the packaged `src/refmatrix/templates/agents/gmd-curator.md:697` and `:738` ("Custom verbs are
legal (lint warns, doesn't fail)", "Custom-verb warnings OK"), project-neutral text that is true
for a project whose gate does not pass `--strict`; and the user's `~/.claude/GMD.md` ("Custom
verbs legal (lint warns, doesn't fail)"). {#instruction-not-edited}

## Mutations {#mutations}

Each mutant is one site of the change, an unreferenced `git commit-tree` child of `a9e11b40`
(`git diff --shortstat`: one file, one or three lines). Lane mutants ran on the mini on
`tests/test_gmd_zero_warnings.py` only (`--timeout=300`; log
`workflow/review-output/314-mut-<id>.log`). M4's AC-1 leg and M7 are `devtree`: the mutant was
checked out in the clone, `test_the_repo_gate_reports_zero_warnings` ran under the dev
interpreter with `HOME=<scratch>/home-d9` (the D9-simulated memory dir, so the only warnings are
the mutant's), and `git checkout task-31.4-retire-standing-warnings` restored it in its own
command; the tree was clean, both fixes back, and `__pycache__` cleared after. Every mutant
failed its named test; none hung (each lane file ran in 2.7 to 3.0 s). {#mutations-lead}

| Id | Sha | Mutation | Named test failed, E line | Also failed |
|---|---|---|---|---|
| M1 | `17e872e0` | the wrapper drops `--strict` | AC-2, all four: `AssertionError: one `<class>` warning did not fail the gate:` (exit 0) | - |
| M2 | `1692eae6` | `--strict` returns 0 on warnings (`return 1 if errors else 0`) | `test_strict_exits_1_on_a_warning_and_says_so`: `assert 0 == 1` beside `0 errors, 1 warnings … (strict: warnings fail)`; AC-2, all four: `one `<class>` warning did not fail the gate` | AC-3, `test_a_mistyped_memory_type_fails_strict` |
| M3a | `d2cbbe76` | `--strict` exempts `unknown-memory-type` | `test_each_warning_class_fails_the_gate[unknown-memory-type]` only of AC-2: `one `unknown-memory-type` warning did not fail the gate:` | AC-3 (that class), `test_a_mistyped_memory_type_fails_strict` |
| M3b | `81c44359` | `--strict` exempts `unknown-verb` | `…[unknown-verb]` only of AC-2: `one `unknown-verb` warning did not fail the gate:` | AC-3, `test_strict_exits_1_on_a_warning_and_says_so` (its fixture is an unknown verb) |
| M3c | `a163f0a3` | `--strict` exempts `rel-target-shape` | `…[rel-target-shape]` only of AC-2: `one `rel-target-shape` warning did not fail the gate:` | AC-3 |
| M3d | `3a2e1137` | `--strict` exempts `ambiguous-stem` | `…[ambiguous-stem]` only of AC-2: `one `ambiguous-stem` warning did not fail the gate:` | AC-3 |
| M4 | `6c24ecbc` | the enum loses `session/recall-state` | `test_a_save_state_memory_type_is_known`: `assert 'unknown-memory-type' not in …` (`metadata.type `session/recall-state` not in known memory-type enum`); AC-1 (`devtree`, log `314-mut-M4-devtree.log`): `the repo gate does not report zero warnings (memory dir: <scratch>/home-d9/…): gmd lint: 1438 files, 1435 GMD docs, 0 errors, 50 warnings` | - |
| M5 | `91344bb2` | the memory-type check accepts any string | `test_a_mistyped_memory_type_fails_strict`: `assert 0 == 1` (`0 errors, 0 warnings`) | `…fails_the_gate[unknown-memory-type]`, AC-3 (`unknown-memory-type: exit 0, warnings []`) |
| M6 | `fafb5559` | a fifth literal warn rule (`fifth-class`), no fixture | `test_every_warn_class_has_a_must_fail_fixture`: `warn classes with no must-fail fixture in WARN_FIXTURES: ['fifth-class']` | `test_each_warning_class_fails_the_gate[fifth-class]`: `warn class 'fifth-class' has no fixture in WARN_FIXTURES (AC-3)` |
| M7 | `abdeb813` | one instance fix reverted (`2026-11-14-0040-spec-t56-r3-e4dc31b.md:365` back to a code span) | AC-1 (`devtree`, log `314-mut-M7-devtree.log`): `the repo gate does not report zero warnings (…): … 0 errors, 1 warnings`, naming `…e4dc31b.md:365: warn: [rel-target-shape]` | - |
| M8 | `13970253` | `--strict` is the default | AC-7 `test_the_memory_hook_lint_of_an_unknown_verb_exits_0_with_one_warning`: `assert 1 == 0`; AC-4 `test_without_strict_a_warning_still_exits_0`: `assert 1 == 0` | - |
{#mutations-table}

## Verify {#verify}

- **Lane tier, mini, lane `314-verify-a9e11b40` at `a9e11b40`: 1287 passed, 0 failed, exit 0**
  (14 min 26 s). Files: `test_gmd_zero_warnings`; every lane-tier test that runs
  `scripts/lint-gmd.sh` or runs or imports `tools/gmd/lint.py` (`test_bug216_rev4`,
  `test_bug216_scope_parity`, `test_gmd_gate_tree`, `test_instruction_checks`,
  `test_ledger_anchor_guard`, `test_plan7_10_remedy_r4`, `test_ptest_runner`, `test_brief_bsd_r1`,
  `test_brief_gmd`, `test_brief_real_daemon`, `test_gmd_body_anchors`, `test_hooks`,
  `test_instruction_units`, `test_longmemeval_prepare`, `test_onboard_huballd_curator`,
  `test_savestate_subfolder`, `test_task3_7_curator`); for the re-rendered instruction table
  `test_hooks_reproducible`, `test_merge_master_script`; `test_suite_tiers`; and the nine repo
  guards (`test_tmp_root_census`, `test_suite_discipline`, `test_docs_generated`,
  `test_mock_registry_coverage`, `test_deferrals_clean`, `test_wallclock_census`,
  `test_budget_outcome_census`, `test_verb_parity`, `test_bug212_r4_red`). No failure, so no E
  line to compare with base.
- **The caller census under the strict wrapper** (risk 6), before the re-vendor: lane
  `314-wip-callers-12c7811e` (an unreferenced commit holding the same `lint.py` and wrapper): the
  new file and the seven lane-tier wrapper callers, 203 passed. No fixture tree carries a warning.
- **`devtree` tier, in the clone, dev interpreter** (`PYTHONPATH=<clone>/src`):
  `test_gmd_lint_requires_version`, `test_bug179_anchor_parity`, `test_bug230_repo_scope_gate`,
  `test_lint_gmd_memdir_fallback`, `test_repo_hooks_in_sync`.
  - With `HOME=<scratch>/home-d9` (the memory dir with the D9 edit applied to a copy), at
    `a9e11b40`: 127 passed, 1 skipped (`test_repo_hooks_in_sync.py:68`, "hooks belong to another
    checkout of this commit": a clone). Log `task-31.4/devtree-a9e11b40-d9home.log`.
  - With the real home, at `6e1eb471`: 3 failed, 124 passed, 1 skipped, all three on the five
    D9 lines, which only the lead's edit removes: AC-1, `0 errors, 5 warnings …; by class
    {'unknown-verb': 5}`; `test_the_repo_scope_is_clean_under_the_stricter_gate` and
    `test_an_empty_own_slug_memory_dir_falls_back_through_the_real_script`, `in-scope GMD
    warnings (5; the gate runs lint --strict, task 31.4):`. At `a9e11b40` the two said
    `scripts/lint-gmd.sh exited 1 with no `: error` line: a step did not complete`, which
    `6e1eb471` corrected. At base, real home, all three passed (125 passed, 1 skipped:
    `task-31.4/devtree-base-be32c1f3-realhome.log`): they differ from base by design, until D9.
  - `test_the_repo_scope_is_clean_under_the_stricter_gate` (bug-297's lane failure) ran only here.
{#verify-list}

## Self-audit {#self-audit}

```
1 real:     the gate, in the clone at a9e11b40: RMX_DEV_PYTHON=<dev>/.venv-eval/bin/python bash
            scripts/lint-gmd.sh -> with the real memory dir, exit 1, "0 errors, 5 warnings ... (strict:
            warnings fail)", the five D9 lines named, "lint-gmd: lint exit 1, anchor parity exit 0,
            ledger anchors exit 0"; with HOME=<scratch>/home-d9 (the D9 edit applied to a copy),
            exit 0, "1438 files, 1435 GMD docs, 0 errors, 0 warnings". The memory hook's path,
            python3 ~/claude_tools/gmd/lint.py <copy of savestate_005c1cfc17f6.md>: 11 warnings at
            efb514a (one unknown-memory-type), 10 at 3e6a8e7, exit 0 both; a memory with
            superseded-by: exit 0 with the warning, exit 1 only with --strict
2 wiring:   test_each_warning_class_fails_the_gate[*] enters via `bash scripts/lint-gmd.sh` in a
            tests/gmd_gate_tree.py tree; test_the_repo_gate_reports_zero_warnings runs
            ./scripts/lint-gmd.sh on the real checkout (devtree); AC-4/5/7 run lint.py as the hook
            and the gate do (a subprocess, no import); nothing is patched
3 census:   wrapper callers: CLAUDE.md #before-commit, ORCHESTRATION #reports, scripts/ptest.py:731
            (--merge-gate), scripts/checks/gmd-lint.sh (I1.e's check: exec ./scripts/lint-gmd.sh),
            and 11 test files (test_bug179_anchor_parity, test_bug216_rev4, test_bug216_scope_parity,
            test_bug230_repo_scope_gate, test_gmd_gate_tree, test_gmd_lint_requires_version,
            test_instruction_checks, test_ledger_anchor_guard, test_lint_gmd_memdir_fallback,
            test_plan7_10_remedy_r4, test_ptest_runner); all now strict; no fixture tree carries a
            warning (risk 6: lane 314-wip-callers-12c7811e, 203 passed; devtree, 127 passed with the
            D9 home). Direct lint.py callers keep no --strict: 14 test files, handoff.py's save-state
            lint leg and gmd_curator.py (one warning fewer per save-state; bug-343 stays open), the
            user-level memory hook (unchanged, Q105 = a), tools/gmd/lint-memory.sh. Warn classes: all
            four literal ones (AST read, AC-3); dangling-doc/-anchor are errors at directory scope.
            R097/R098 statements: the seven edited (#instruction-diffs) and three left, with why
            (#instruction-not-edited)
4 bound:    the gate is three processes reading files: 2.36 s real on the real tree + memory dir; the
            tests bound lint.py at 60 s, the gate at 300 s, the upstream gate test at 120 s; AC-1's
            run inherits the repo-scope test's unbounded subprocess.run (unchanged); worst case 300 s
            per AC-2 case
5 busy:     N/A: no daemon, store, hub or socket on the path; the parity step parses files with the
            ingester's parser and opens no store
6 guard:    `strict and warns` fires on any warning in a --strict run; reached by every
            scripts/lint-gmd.sh run (the gate passes the flag); tests: AC-2 x4 (one real instance per
            class in a real tree), AC-4, AC-5 (feedbak); the AC-2 control shows a tree without the
            instance passes, so the instance is what fires it
7 loud:     forced: one warning at the gate -> exit 1, stderr "lint-gmd: lint exit 1, anchor parity exit
            0, ledger anchors exit 0" and the warn line on stdout; outside the class: a non-UTF-8 file
            under --strict -> exit 1, "bad.md:0: error: [parse-fail] UnicodeDecodeError: 'utf-8' codec
            can't decode byte 0xe9 ..."; --strict with no target -> exit 2, "gmd lint: at least one
            target file or directory required"
8 handoff:  D9's six memory lines and MEMORY-RULES' two lines -> the lead (#lead-edits; spec #d9,
            #d10, #files-table); the lane gmd mirror re-sync -> bug-297 (a)'s scripts/lane-gmd-sync.sh;
            save-state's warn lines -> bug-343 (open); I1.f's write-time clause -> spec #risks-list 1
9 measure:  "0 errors, 0 warnings" on the gate users run, over the real tree and a copy of the real
            memory dir with only the D9 edit applied; control: the same gate read 93 at be32c1f3 and
            reads 5 with today's memory dir; false would read > 0: M4 read 50, M7 read 1
10 power:   every new test but the AC-2 control and two characterizations failed at base on its stated reason
            (#red-list); AC-3 plants a fifth warn class in a copy of the linter's source and requires
            the reader to see it; each fixture holds exactly one instance of one class, and AC-3
            requires each to produce exactly one warning, of its class
```
{#self-audit-block}

## Not done here {#not-done}

- The D9 memory edits and the two `MEMORY-RULES.md` lines are the lead's ([[#lead-edits]]).
- The lane accounts' gmd mirror (`scripts/lane-gmd-sync.sh`, bug-297 (a)) does not hold upstream
  `3e6a8e7` until it is re-synced; the bug-179 blob test runs only in the dev tree (`devtree`).
- AC-1 and the four `devtree` files on the merged dev tree, after the D9 edit (L295 (5)).
{#not-done-list}

## The tip {#tip-run}

At `2b9abb3e` (this summary's first commit), which the gate now lints too: {#tip-lead}

- **The gate, `HOME=<scratch>/home-d9`:** exit 0, `gmd lint: 1439 files, 1436 GMD docs, 0
  errors, 0 warnings [phase 2 cross-doc] (strict: warnings fail)`; parity 0 divergent; ledger
  anchors 18 docs, 332 bullets, 0 findings (`task-31.4/gate-final-2b9abb3e-d9home.log`).
- **The gate, real home:** exit 1, `0 errors, 5 warnings`, all `unknown-verb`, the five D9 lines;
  `lint-gmd: lint exit 1, anchor parity exit 0, ledger anchors exit 0`
  (`task-31.4/gate-final-2b9abb3e-realhome.log`).
- **Lane `314-final-2b9abb3e`** (mini): `test_gmd_zero_warnings`, `test_gmd_gate_tree` (it
  imports the changed verdict) and the nine repo guards, 388 passed, exit 0.
- **`devtree`, the five files:** D9 home 127 passed, 1 skipped; real home 3 failed, 124 passed,
  1 skipped, the same three E lines as [[#verify-list]] (`task-31.4/devtree-final-2b9abb3e-*.log`).

The commit that records this section changes only this section. {#tip-body}

## Master merged in {#merge-master}

`scripts/merge-master.sh /Volumes/littlebig/refmatrix-build-314 origin/master` merged `dbf3de26`
(bug-351's merge `92386eaf` and the lead's dispatch commits) as `f20c11e7`. The one file both
sides touched, `.claude/rmx-instructions.json`, merged textually; the script re-rendered it and
the prefilter (41 units) and its proof passed. At `f20c11e7`: {#merge-master-lead}

- the gate, D9 home: `1444 files, 1441 GMD docs, 0 errors, 0 warnings`, exit 0 (the new master
  docs carry no warning); real home: the same five D9 lines, exit 1;
- lane `314-merged-f20c11e7` (mini): the new file, the gate-tree, ledger and bug-216 callers,
  the instruction tests (`test_instruction_checks`, `test_instruction_units`,
  `test_instruction_dispatch`, `test_hooks_reproducible`, `test_merge_master_script`),
  `test_plan7_10_remedy_r4`, `test_ptest_runner` and the nine repo guards: 1074 passed, exit 0;
- `devtree`, the five files: D9 home 127 passed, 1 skipped; real home 3 failed, 124 passed,
  1 skipped, the three D9 E lines of [[#verify-list]].
{#merge-master-body}
