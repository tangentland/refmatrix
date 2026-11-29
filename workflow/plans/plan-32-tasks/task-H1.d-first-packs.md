---
gmd: "0.1"
id: task-H1.d-first-packs
title: "Task H1.d: the first stack packs, python, shell, postgres, node with node-express: each pack's rule half, detection and cells, the practice parameters python supplies, and the stack-term guard per pack"
tags: [task, plan-32, h1, packs, stack-detection, composition, practice-tdd, templates, guard]
metadata:
  node_type: task
  status: drafting
  plan: plan-32-instruction-architecture
  created: 2026-11-29
  author: ch-architect (Fable 5.2)
---

# Task H1.d: the first packs {#root}

> Status: drafted 2026-11-29 for the spec window (L232), against `master` at `dbf3de26`. The
> lead approves, or takes [[#open]] to the user. Queue row H1.d. **Small each**: four steps
> in L228's order, each its own branch and merge ([[#size-waits]]). Nothing here is decided
> beyond L219, L228, L229 and L241: every other choice is a lettered option in [[#open]].

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#packs-first]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#stack-detection]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#composition-rules]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-slots]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#contract]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#dist-version]]
rel: part-of -> [[plan-32-instruction-architecture]]
rel: derives-from -> [[plan-32-retriage-2026-11-24#h1-tasks]]
rel: depends-on -> [[task-H1.b-stack-neutral-cores#d4]]
rel: depends-on -> [[task-H1.c-composition-and-detection#formats]]
rel: depends-on -> [[bsd-open-findings#open-table]]
rel: depends-on -> [[ledger-rulings]]
rel: depends-on -> [[plan-of-plans#queue]]

## Why {#why}

H1.b left ten role cells (five python, five node) that no project can select: a pack is found
through its rule half's `detect:`, and only `docker` has a rule half. Until the others ship, a
composed project gets cores and nothing of its stack, and the TDD practice's denies carry
`pytest` and `tests/` as literals where a stack pack should supply them. {#why-body}

## Measured at `dbf3de26` {#measured}

- **Cells:** python and node each have `ch-bsd`, `ch-code-reviewer`, `ch-performance-tuner`,
  `ch-security-auditor` and `ch-test-engineer` (1,079 to 3,016 B). Shell, postgres and
  node-express have none, and H1.b's summary names no source text for them. {#m-cells}
- **This checkout tracks** 708 `.py`, 52 `.sh`, 0 `.sql`, and 15 files of node's extensions
  (`eval/`, the hub UI) with no `package.json`. {#m-here}
- **`stacks.detect`** reads a base pack that lists `dependencies` by its dependencies only:
  its manifests and extensions are skipped. An extension is claimed only by a pack's
  `detect.extensions`. No packaged pack exercises either branch yet. {#m-detect}
- **The practice's python facts** are wider than three values: the runner word and
  `python … -m` in two denies, `tests/` in a third, pytest's own flags (`--ignore`,
  `--deselect`, `-k not`, `--collect-only`), and the test-file names read by the
  `seen-failing` and `never-red` builtins in `checks.py`. {#m-literals}
- **`shell`** as a whole word is on 4 lines of `gmd-curator.md` in its ordinary sense;
  `python`, `postgres` and `node-express` are on none. {#m-terms}

## Requirements {#requirements}

`adr#…` below is [[refmatrix/adr-0007-instruction-architecture]]. {#requirements-lead}

- **R1 Four packs, in order, one step each:** `python`, `shell`, `postgres`, `node` with
  `node-express`. `docker` is not touched. L228; `adr#packs-first`. {#r1}
- **R2 A pack is a rule half and the cells that have content.** The rule half is
  `templates/rules/stack-<x>.md`: `paths:`, `detect:`, `supplies:`, a rule unit with `fire`
  and `pass` fixtures, a named backstop or `advisory`, at most 4,000 B, and
  `metadata.version: 1.0.0`. A cell is written only where a source holds stack text for that
  role, and is at most 6,000 B. L219; `adr#composition-rules`; `adr#contract` T2; L241. {#r2}
- **R3 Each pack declares its own detection** ([[#packs]]), in the form
  [[task-H1.c-composition-and-detection#d2]] fixed. No second table: the hint table in
  `stacks.py` goes with the last pack. L228; `adr#stack-detection` 3. {#r3}
- **R4 Python supplies the practice's parameters first.** `stack-python` carries
  `supplies: {test-runner, test-paths, test-id}`; the practice units that hold those literals
  gain `needs:`, and each unit's own `fire` and `pass` fixtures pass unchanged. L229;
  `adr#practice-slots`; [[task-H1.c-composition-and-detection#d13]]. {#r4}
- **R5 Nothing is silent.** A selected stack that supplies no value is printed
  (`practice tdd: no test-runner for stack shell`); a unit with no supplier is printed as
  inert. `adr#practice-slots`. {#r5}
- **R6 Every pack joins the stack-term guard, with its own must-fail case.** A pack's name,
  or the forms it declares where its name is ordinary vocabulary, planted in a real core, is
  reported. `adr#composition-rules`; [[task-H1.b-stack-neutral-cores#ac-1]]. {#r6}
- **R7 This repo is an instance.** Each step's commit re-installs this checkout by `--apply`.
  Its packs follow its own tracked files, and no newly installed sentence contradicts
  `CLAUDE.md` (the lesson of `h1c1-r1-S1` in [[bsd-open-findings#open-table]]). Every rostered
  agent stays inside the 50,000 B preload budget. `adr#dist-generated`; L332 (3). {#r7}

## The packs {#packs}

Detection and paths are ADR 0007's table, row for row. {#packs-lead}

| # | Pack | `detect:` | Rule `paths:` | Cells | `supplies:` |
|---|---|---|---|---|---|
| 1 | `python` | manifests `pyproject.toml`, `setup.py`, `requirements*.txt`; extensions `.py` | `**/*.py` | the five that exist. No `ch-implementer` cell: no source | `test-runner: pytest`, `test-paths: tests/**`, `test-id: def test_` |
| 2 | `shell` | extensions `.sh`. A hook script with no extension is not counted: detection reads names, never content | `**/*.sh` | none exists; [[#q1]] | none, printed |
| 3 | `postgres` | extensions `.sql`; a Postgres driver in a manifest ([[#q4]]) | `**/*.sql` | none exists; [[#q1]] | none, printed |
| 4 | `node` | manifest `package.json` ([[#q5]]) | `**/*.{js,mjs,cjs,jsx,ts,tsx}` | the five that exist | none, printed ([[#q2]]) |
| 4b | `node-express` | `requires: node`; dependency `express` | as `node`, unless its source names narrower paths ([[#q1]]) | none exists; [[#q1]] | none |

The `ch-security-auditor` cells of shell, postgres and node-express are H1.e's, by its row.
{#packs-auditor}

## Acceptance criteria {#acceptance}

Through `rmx install-hooks --apply --roster all` and `--check` (the dev `rmx`) in sandbox git
projects under a short `mkdtemp()` root, on the real packaged packs. The cases extend
`tests/test_composition.py`, `test_instruction_units.py`, `test_hooks.py` and
`test_repo_hooks_in_sync.py`; no new test file. Each step shows its cases failing first.
{#acceptance-lead}

- **AC-1 Each pack is found by its own `detect:`.** Per pack: its manifest; five files of its
  extension; four files (not detected). The run installs `.claude/rules/stack-<x>.md` and the
  rostered roles' cells, and records what detected it.
  `test_composition.py::test_first_packs[pack-case]`. {#ac-1}
- **AC-2 The framework follows its stack.** `node-express` is installed only with `express`
  in a tracked `package.json` and `node` selected; `exclude: [node]` removes both, and the
  line says why. Same test. {#ac-2}
- **AC-3 The parameters.** In a project that selects python, the compiled denies hold
  python's values, and every existing fixture of those units passes unchanged
  (`test_instruction_units.py::test_packaged_unit_fixtures`). In a project that selects only
  shell, `--check` prints the missing-value line and each unit as inert, and exits 0.
  `…::test_practice_parameters[real-case]`. {#ac-3}
- **AC-4 Every pack file is well formed and proves its bind.** Each rule half and each new
  cell is a parameter of `test_packaged_unit_fixtures`, `fire` and `pass`.
  `…::test_pack_files_are_well_formed` runs per pack, and its planted cases (a 6,001 B cell,
  a rule with no `paths:` or no `detect:`, a cell named for no role) run on each pack, not on
  docker only. {#ac-4}
- **AC-5 The guard, per pack.**
  `test_hooks.py::test_stack_term_guard_fails_on_a_planted_line` gains one case per form of
  each new pack. For `shell` and `node-express`,
  `…::test_stack_term_guard_reads_a_pack_by_its_forms` gains a stack line that is reported
  and an ordinary-word line that is not. The packaged cores stay clean. {#ac-5}
- **AC-6 This checkout, after each step.** `test_repo_hooks_in_sync.py` passes in a clone:
  python and shell are installed here, postgres is not, and node is as [[#q5]] is answered;
  `--check` exits 0 and prints no inert practice unit; every rostered agent fits the budget
  at its real default. {#ac-6}
- **AC-7 Nothing installed here contradicts this repo.** The summary lists each sentence of
  each newly installed rule and cell that conflicts with `CLAUDE.md` `#development-commands`
  or `#test-discipline`, and how the template was reworded. The list is empty at the merge.
  {#ac-7}
- **AC-8 A project that selects nothing is as it was.** `--apply` and `--check` in a project
  with no roster give the output and the files they gave at base, but for what [[#q3]]
  decides. `test_hooks_reproducible.py::test_check_classes[no-roster]`. {#ac-8}
- **AC-9 Every passage has a source row.** The summary holds, per rule half and new cell,
  each passage with where it came from ([[#q1]]), and each `needs:` moved with its unit's
  fixture count before and after. {#ac-9}

## Mutations {#mutations}

A pack is package data: its fixtures and the planted cases above are its proof. These rows
apply only where an answer in [[#open]] changes `src/`. {#mutations-lead}

| # | Mutation on `src/` | Must fail | With |
|---|---|---|---|
| M1 | a base pack with `dependencies` skips its extensions again | AC-1, postgres by `.sql` | [[#q4]] (a) |
| M2 | a driver in a manifest no longer detects | AC-1, postgres by driver | [[#q4]] (a) |
| M3 | a detected pack's `paths:` extensions print as unmatched | AC-1, node | [[#q5]] (a) |
| M4 | node detected from five `.ts` files and no manifest | AC-1, node | [[#q5]] (a) |
| M5 | the guard ignores a rule half's declared forms | AC-5 | [[#q6]] (a) |

## Files {#files}

| File | Change |
|---|---|
| `src/refmatrix/templates/rules/stack-{python,shell,postgres,node,node-express}.md` (new) | the rule halves |
| `src/refmatrix/templates/skills/<role>-<stack>/SKILL.md` | new cells, only where [[#q1]] gives them a source |
| `src/refmatrix/templates/practices/tdd/triggers/*.md`, `practice.md` | step 1: `needs:`; the literals sentence of `#slots-body` goes; each edited file's version rises (L241) |
| `src/refmatrix/stacks.py` | the hint table and its branch go with step 4; the changes of [[#q4]] and [[#q5]], if chosen |
| `.claude/rules/`, `.claude/skills/`, `.claude/agents/`, `.claude/rmx-hooks.json`, `.claude/rmx-instructions.json` | R7: regenerated by `--apply`, never hand-merged (L337 (4)) |
| `tests/test_composition.py`, `test_instruction_units.py`, `test_hooks.py`, `test_repo_hooks_in_sync.py`, `test_hooks_reproducible.py` | the ACs; `test_detection[unmatched-python]` moves to a fixture stack that ships cells only |

## Size and waits {#size-waits}

- **Size: small each** ([[orchestration#task-small]]): files, fixtures and test cases, one
  agent per step, the cases seen failing first. If [[#q4]] or [[#q5]] is answered (a), the
  `stacks.py` change is one more small step before step 3, about 20 lines, with its
  mutations; it is on the `install-hooks` path, as H1.b's 30 lines were (L271). {#size}
- **Waits on:** H1.b and H1.c1 (merged). **Step 1 waits on H1.c3**, which builds `needs:`,
  and on H1.c2 for the version rows. Every step waits on **this checkout being composed**:
  the lead's `--apply --roster all` with `exclude: [docker]`, after the 0.88.0 deploy
  (L332 (3)). Steps 3 and 4 wait on the lead's fleet list if [[#q1]] is answered (a). {#waits}
- **Order:** L228's. Steps touch the same files, so they run one after another (L337 (3)).
  {#order}
- **Not here:** the auditor's cells and surfaces (H1.e); each consumer's window (H1.f).
  `practice.md`'s slot table names H1.d for `stance`, `test-authoring` and `completion`:
  those are H1.c3's, I1.f's and I1.e's (`adr#amend-6`), and H1.c3 rewrites the table. {#not-here}

## Open questions {#open}

The recommendation is option (a) in each. {#open-lead}

1. **What the shell, postgres and node-express packs say, and where it comes from.** No file
   here holds their text ([[#m-cells]]). **(a)** sourced text only, each passage with its
   source row: shell from this repo (its 52 scripts, the hook generators, the shell rows of
   the bug registry); postgres and node-express from the consumers that have them, read
   from the lead's fleet list; a pack with no sourced text waits, and the steps before it do
   not. (b) the builder writes general conventions and the lead reads them. (c) rule halves
   with detection only, and no text yet. {#q1}
2. **How far step 1 moves the practice's python facts** ([[#m-literals]]). **(a)** the three
   values ADR 0007 names, as words; pytest's own flags, the `python … -m` form and the
   builtins' file test stay literal, each listed as a residual; no other stack supplies a
   runner until a task widens the set. (b) widen the set now (skip flags, collect flags,
   test-file names), with a `checks.py` change. {#q2}
3. **A unit with `needs:` where no stack is selected.** By
   [[task-H1.c-composition-and-detection#d13]] it is inert, and a project with no roster
   selects none, so the two test-run denies would stop there. **(a)** as D13 reads, held by
   order: this checkout is composed before step 1 merges (AC-6 fails otherwise), and H1.f
   enables a consumer's instructions and its roster in one window. (b) a project with no
   roster compiles such a unit from every packaged stack's values, as it does today. {#q3}
4. **Postgres by `.sql` or by a driver** ([[#m-detect]]). **(a)** a base pack is detected by
   its manifest, else its extensions, else a dependency: the `stacks.py` change, M1 and M2.
   (b) `.sql` only for now, with no `src/` change. {#q4}
5. **How `node` is detected.** ADR 0007's table says `package.json` only; its contract says a
   manifest or five files. **(a)** the manifest only, and a detected pack claims its rule's
   `paths:` extensions so they do not print as unmatched: the `stacks.py` change, M3 and M4;
   node is then not selected here. (b) the manifest or five files, with no `src/` change;
   this checkout then detects node from 15 probe and UI files, and the lead pins
   `exclude: [node]` beside docker's. {#q5}
6. **Where a pack's term forms live.** The lead ruled (2026-11-26) that H1.d owns them.
   **(a)** `terms:` in the rule half's frontmatter, read by the guard, so adding a pack adds
   its terms as it adds its detection. (b) they stay in `test_hooks.py`'s table. {#q6}
