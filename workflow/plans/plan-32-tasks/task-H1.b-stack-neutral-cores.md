---
gmd: "0.1"
id: task-H1.b-stack-neutral-cores
title: "Task H1.b: one stack-neutral core per role in the template, stack text extracted into the first pack cells, the stack-term guard, the preamble point, F2 and F6"
tags: [task, plan-32, h1, templates, agents, composition, packs, cat-herder, guard]
metadata:
  node_type: task
  status: completed
  plan: plan-32-instruction-architecture
  created: 2026-11-26
  author: ch-architect (Fable 5.2)
---

# Task H1.b: stack-neutral cores {#root}

> Status: drafted for the spec window (L232); the lead approves. Queue row H1.b. Size:
> **medium**: text, three package-data guards, and about 30 `src/` lines ([[#d6]], [[#d7]]).
> **Small path** (the lead, L271): one agent writes the text, in a littlebig clone, not an
> isolated `rmxtestN` user, since it reads the cat-herder checkout; the tests of D6 and D7
> are written by a second hand and seen failing; the four mutations run. No ch-bsd pass of
> its own ([[#proof]]). Waits on H1.a (merged).

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#composition-rules]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#layers]]
rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f2]]
rel: implements -> [[refmatrix/ch-bsd-assessment-2026-11-23#f6]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#amend-9]]
rel: part-of -> [[plan-32-instruction-architecture]]
rel: derives-from -> [[plan-32-retriage-2026-11-24#h1-tasks]]
rel: depends-on -> [[task-H1.a-reconcile-shipped-files]]
rel: depends-on -> [[task-I1.b1-units-and-check]]
rel: depends-on -> [[plan-of-plans#queue]]

## Goal {#goal}

After this task `src/refmatrix/templates/agents/` holds one core for each of the twelve
roles (beside the curator): the role's method, its consequence rubric and its outputs, with
no stack word and no project fact. The stack text those files carry today sits in pack
cells that no project installs yet. This repo's agent files equal the cores. F6's ten
checksums get one source, and ch-bsd's charter says what the agent does (F2). {#goal-body}

## Measured at `ff16ad49`, against cat-herder `3213343` {#measured}

- **Twelve role files in both trees** (eleven `ch-*` and `general-purpose`), and every one
  differs: 8 to 114 lines (`ch-bsd` 114, `ch-test-engineer` 46, `ch-performance-tuner` 34).
  The template holds `gmd-curator.md` only. {#m-roles}
- **65 stack-term lines in 10 of this repo's 13 agent files**, by a 19-pattern list (Docker,
  container, pytest, Vitest, Playwright, FastAPI, JWT, npm and the rest):
  `ch-security-auditor` 18, `ch-test-engineer` 18, `ch-bsd` 10, `ch-performance-tuner` 7. {#m-stack}
- **21 lines name `.local.md`, in 6 files.** Each file's `#project-profile` section holds the
  "read it FIRST" sentence. Five overlays exist here. {#m-overlay}
- **Project text in neutral files:** `ch-security-auditor.md:29` ("for refmatrix"),
  `ch-performance-tuner.md:102,105` (`.venv-eval/bin/python`). {#m-project}
- **The thirteen SDD commands** (`ch-*.md`) are in both trees and in no template: 11 are
  byte-identical, 2 differ (2 and 10 lines); 3 of them hold 21 stack-term lines. {#m-commands}
- **As built, a packaged rule or skill is installed everywhere.**
  `instructions.packaged_files` marks every file under `templates/rules/` and
  `templates/skills/` as installed, and `hooks.check_artifacts` fails on a missing one. A
  pack file added to the template today would be written into, and demanded of, every
  project at its next `--check`. {#m-installs}

## What is built {#design}

- **D1 Two sources, one rule per hunk** ([[task-H1.a-reconcile-shipped-files#d1]]): this
  repo's `.claude/agents/` at the base sha and cat-herder at `3213343`. The newer mechanism
  wins (I1.a's C1, C15 and C16 edits; B1's consequence table; the read-only refmatrix MCP
  tools; `effort:`); neutral wording wins over a project's; neutral text only one side has
  is kept; moot text is dropped. `ch-bsd`'s `#severity-levels` table is byte-identical to
  base: [[task-I1.d-first-skills#ac-3]] diffs against it. {#d1}
- **D2 What a core holds.** Method, consequence rubric, outputs. A passage that names a
  stack goes to a cell ([[#d4]]). A passage true of one project goes to that project's
  overlay: this repo's in the same commit, another repo's as a row for H1.f. The "if
  applicable" sections (a frontend, an E2E suite, assertion gates: `ch-bsd` 4, 11 and its
  assertion-gate memory) leave by the same two rules. An anchor that stays keeps its id.
  The security auditor gets the extraction only; its checklist by surface is H1.e's. {#d2}
- **D3 F2: `ch-bsd` is rechartered once.** `#why-you-exist`, `#what-you-check` and
  `#what-you-do-not-check` describe an adversarial runtime verifier: does the change do what
  it claims on the path production runs. Correctness, concurrency and security defects with
  a live consequence are in scope, rated by the unchanged table. The name stays. {#d3}
- **D4 The first pack cells.** A cell is `templates/skills/<role>-<stack>/SKILL.md`: at most
  6,000 B, a skill unit bound to `SubagentStart` for `agent:<role>`
  ([[task-I1.d-first-skills#skill-units]]). It is written only where a file above holds
  stack text for that role. The `docker` pack is complete here, because C1's any-role text
  is its rule half: `templates/rules/stack-docker.md`, a rule unit
  ([[task-I1.f-rules-and-nested#d1]]) with `paths:` and the `detect:` map of
  [[task-H1.c-composition-and-detection#d2]]. A cell of another stack is inert until H1.d
  writes that pack's rule half; the summary lists them. {#d4}
- **D5 One preamble, and the overlay sentence stays in it until H1.c.** Each core keeps
  `#project-profile` as its preamble: the marker line `<!-- rmx:practice-stance -->` (where
  H1.c renders the stance), the profile pointer, and the one sentence that says to read the
  overlay. Every other `.local.md` mention becomes "the project overlay". The sentence is
  the overlay's only delivery until H1.c installs it as a preloaded skill, so it leaves in
  that commit, not this one
  ([[refmatrix/adr-0007-instruction-architecture#removal-order]]). This corrects
  [[task-H1.a-reconcile-shipped-files#risks]] 8, which says the overlay section leaves in
  H1.b (L271). {#d5}
- **D6 A pack file reaches no project without a selection** (`src/`).
  `instructions.is_pack_file(rel)`: `rules/stack-*.md`, and `skills/<role>-<x>/` where
  `<role>` is the longest packaged agent name the directory starts with. `load_layers`
  leaves those files out of a project's render, compile and `--check` unless their stack is
  selected, and before H1.c nothing selects one. The package's own fixture run still reads
  them. {#d6}
- **D7 Two frontmatter lines may differ** (`src/`). `init_agents.template_copy_class`
  excepts `skills:` beside `id:`: [[task-I1.d-first-skills#preloads]] writes the lists by
  hand in installed files until H1.c compares with the render. {#d7}
- **D8 This repo is an instance.** Its twelve agent files are re-installed from the cores.
  What they lose that is true here goes to overlays (new: `ch-performance-tuner.local.md`).
  No pack is installed here. {#d8}
- **D9 The thirteen SDD commands ride along,** into `templates/commands/` by D1's rule and
  under the same guards (L271: the row is widened by them). {#d9}
- **D10 Nothing else moves.** The installer's behaviour, the consumers' copies (H1.f), the
  generated `skills:` lists and the stance text (H1.c), the packs' rule halves (H1.d). Every
  new packaged file carries `metadata.version: 1.0.0` (L241); the machinery is H1.c's. {#d10}

**The proof, and the release** (L271). D6 and D7 sit on the `install-hooks` path that
[[task-H1.c-composition-and-detection#c1]] changes, so H1.c1's one ch-bsd pass reads them
too, and no release ships this task's `src/` before that pass: H1.b merges, and its `src/`
is first released with H1.c1. {#proof}

## Acceptance criteria {#acceptance}

Package-data guards extend `tests/test_hooks.py`, beside H1.a's; each plants its failing
input. The installer criteria go through the dev `rmx` in a sandbox git project
(`tests/instruction_units_support.py`). {#acceptance-lead}

- **AC-1 No stack term, and the guard can fail.**
  `tests/test_hooks.py::test_packaged_agents_and_commands_hold_no_stack_term` reads every
  packaged agent and command for a term list: a seed list in the test plus every packaged
  pack name. `…::test_stack_term_guard_fails_on_a_planted_line[term]` plants each term in a
  real core. RED on the unedited copies: 86 lines. {#ac-1}
- **AC-2 No project fact.** `…::test_packaged_templates_hold_no_project_specifics` passes
  with its required set grown by the twelve cores and thirteen commands, and with one new
  pattern (a role line that names a project). RED: the three lines of [[#m-project]]. {#ac-2}
- **AC-3 One preamble.** `…::test_core_preamble[role]`: exactly one marker line, inside
  `#project-profile`; `.local.md` only there, once; no `skills:` key. Planted: a second
  `.local.md` line, a missing marker, a `skills:` line. {#ac-3}
- **AC-4 Every cell proves its bind and its shape.** The cells and `stack-docker` are in
  `tests/test_instruction_units.py::test_packaged_unit_fixtures`' parameters and pass.
  `…::test_pack_files_are_well_formed`: a cell is at most 6,000 B and named for a packaged
  role; `stack-docker` has `paths:` and `detect:`. Planted: a 6,001 B cell, a cell named for
  no role. {#ac-4}
- **AC-5 A pack file reaches no project.** After `install-hooks --apply` in a project that
  tracks a `Dockerfile`: no `.claude/rules/stack-docker.md`, no `*-docker` skill, no pack
  unit in the compiled file, and `--check` exits 0 with no `missing` line. A packaged skill
  that is not a pack file is still installed.
  `tests/test_hooks_reproducible.py::test_check_classes[pack-not-selected]`. RED at base
  through the overlay site, with a pack-shaped rule and cell shipped there. {#ac-5}
- **AC-6 `rmx init` installs the cores and `--check` classes them.** In a fresh project
  under a sandbox HOME: thirteen agents, nineteen project commands, two user-level ones;
  `--check` prints each as `generated` and exits 0.
  `tests/test_hooks_reproducible.py::test_check_classes[init-then-check]`. {#ac-6}
- **AC-7 This checkout equals the template.**
  `tests/test_repo_hooks_in_sync.py::test_installed_agents_and_commands_equal_the_packaged_templates`,
  its required set grown by the twelve. Its planted case gains two inputs: a differing
  `skills:` line is not drift; a differing `tools:` line is. {#ac-7}
- **AC-8 Every hunk and every moved passage has a row.** The summary holds, per file: each
  differing hunk and the rule of D1 that decided it; each passage that left, with its
  destination (a cell, this repo's overlay, "a consumer's overlay, H1.f", or dropped and
  why); each anchor that left, with its readers (`grep -rn "<role>#"` over `workflow/`,
  `docs/`, `.claude/`, `CLAUDE.md`); the `#severity-levels` diff, empty. {#ac-8}
- **AC-9 The gates.** `./scripts/lint-gmd.sh` exits 0. The verify set is the four test
  files above, every importer of `instructions.py` and `init_agents.py`, and the nine repo
  guards. {#ac-9}

### `src/` mutations that must each fail a test {#mutations}

| # | Mutation | Fails |
|---|---|---|
| M1 | D6's gate removed: a pack file is returned to a project | AC-5 |
| M2 | D6's match widened to any skill directory with a hyphen | AC-5 (the non-pack skill) |
| M3 | D7's `skills:` exception dropped | AC-7 |
| M4 | D7's exception widened to every frontmatter line | AC-7 (the `tools:` plant) |

## Files {#files}

| File | Change |
|---|---|
| `src/refmatrix/templates/agents/*.md` (twelve new; `gmd-curator.md`) | the cores; the curator gets the marker and D5's one sentence |
| `src/refmatrix/templates/commands/ch-*.md` (thirteen new) | D9 |
| `src/refmatrix/templates/rules/stack-docker.md`; `templates/skills/<role>-<stack>/SKILL.md` | D4 |
| `src/refmatrix/instructions.py` | `is_pack_file`; `load_layers` leaves unselected pack files out |
| `src/refmatrix/init_agents.py` | `template_copy_class` excepts `skills:` |
| `.claude/agents/*.md` (twelve), `.claude/agents/*.local.md`, `.claude/commands/ch-*.md` | D8: re-installed; overlays gain what the cores lose |
| `tests/test_hooks.py`, `test_instruction_units.py`, `test_hooks_reproducible.py`, `test_repo_hooks_in_sync.py` | the ACs |

## Risks (self-audit) {#risks}

1. **Real:** `rmx init` in a throwaway project under a sandbox HOME, the file list pasted;
   then `install-hooks --check` there. After the merge the lead spawns one agent from an
   installed core and reads its first calls: it reads its overlay.
2. **Wiring:** AC-5 and AC-6 enter through `rmx init` and `rmx install-hooks`. The guards of
   AC-1 to AC-4 read package data through `importlib.resources`, the route the installer uses.
3. **Census:** the copies of each role file: the template, this repo's `.claude/`,
   cat-herder, and the nine consumers (not edited; each `--check` there prints up to twelve
   more drift diffs, not failed, until H1.f). Callers of `packaged_files` and `load_layers`:
   `render_artifacts`, `check_artifacts`, the fixture test, `find_unit`. Callers of
   `template_copy_class`: `--check`'s agents leg and AC-7's test. Readers of the anchors: AC-8.
4. **Bound:** not applicable: no call is added.
5. **Busy / down:** nothing here calls the daemon; AC-5 runs with none up.
6. **Guard:** each of the three package-data guards and AC-7 plants its failing input.
   D6's branch is reached by a real packaged pack file in a real project (AC-5).
7. **Loud:** a method step lost in a rewrite is silent. AC-8's table is where the lead sees
   every passage that left, and the `#severity-levels` diff is pasted.
8. **Handoff:** the overlay sentence and its guard flip →
   [[task-H1.c-composition-and-detection#d4]]. The rule halves of the non-docker cells and
   the term list's pack names → H1.d. The auditor's surface checklist → H1.e. The consumers'
   copies and their own hunks → H1.f. After this merge an agent-file edit is a template
   edit and a re-install: I1.d's pointer edits and `skills:` lines follow that.
   [[task-I1.c-first-denies]] risk 8 asks whether the consumers' `CLAUDE.md` carry the
   `release`-branch rule: the summary answers it per repo, from the fleet list the lead
   supplies. {#handoff}
   - **A clause for H1.f** (L271): the three things cat-herder ships that no row moves
     before H1.g archives it, the workflow skeleton, `tune-project.py` and the
     `.local.md.example` files, go into the template and are installed in H1.f; the lead
     adds the clause to that row. {#handoff-h1f}
   - **cat-herder's `install.sh`** still ships these 25 files after this merge. Q70 = a
     (L236) is one cat-herder commit that removes every file refmatrix's templates now ship
     and has `install.sh` run `rmx init`; it covers these 25 too (the lead's read, L271).
     The lead makes that commit after H1.b merges. {#handoff-cat-herder}

## For the user {#for-the-user}

None. The lead ruled the five open points of the draft on 2026-11-26 (L271); each is
written into its decision above ([[#d5]], [[#proof]], [[#d7]], [[#d9]], [[#handoff]]).
