---
gmd: "0.1"
id: h1b-red-notes
title: "H1.b RED notes: E lines, the mutation list and the contracts the spec left open"
tags: [task, plan-32, h1, templates, packs, red, mutations, task-H1.b]
metadata:
  node_type: review-notes
  author: red-h1b (ch-test-engineer)
  created: 2026-11-26
  red_sha: 5cfc9fa4
---

# H1.b RED notes {#root}

The RED tests for [[task-H1.b-stack-neutral-cores]] are at `bbaa6a4d` on branch
`task-H1.b-stack-neutral-cores` (clone `/Volumes/littlebig/refmatrix-h1b-red`), on master
`71e343df`. Lane `rmxtest3`, log `workflow/review-output/h1b-red-r2.log`, files
`tests/test_hooks.py`, `tests/test_hooks_reproducible.py`, `tests/test_repo_hooks_in_sync.py`
and `tests/test_instruction_units.py`: **64 failed, 111 passed, 1 skipped**. Re-run at `5cfc9fa4` (the node ruling, log `h1b-red-r3.log`, rmxtest3): **64 failed, 118 passed, 1 skipped**, the same 64 failures; the 7 new passes are `test_stack_term_guard_reads_a_pack_by_its_forms`. The run used
`-rfE`, which prints no skip reason. The skip is most likely the clone-only
`test_installed_hooks_match_generated`, the same as I1.b1's RED run, but this log does not show
it. Nothing in `src/` was touched. {#lead}

rel: derives-from -> [[task-H1.b-stack-neutral-cores#acceptance]]
rel: depends-on -> [[task-I1.b1-units-and-check#agents-leg]]

## E lines, by AC {#e-lines}

Each failure is for the reason its test names: the cores, commands, pack files and
`is_pack_file` do not exist yet, and D6 and D7 are not built. {#e-lines-lead}

| AC | Test (`tests/…`) | n | E line at `bbaa6a4d` |
|---|---|---|---|
| AC-1 | `test_hooks.py::test_packaged_agents_and_commands_hold_no_stack_term` | 1 | `packaged cores/commands missing: ['agents/ch-alignment.md', …]` + `2 stack-term line(s)`: `agents/gmd-curator.md:210: \.venv`, `commands/recall-state.md:55: [Pp]ostgres` |
| AC-1 | `test_hooks.py::test_stack_term_guard_fails_on_a_planted_line[<term>]` (19 seed terms; `pack:<name>` params appear once packs ship) | 19 | `agents/ch-test-engineer.md is not packaged` |
| AC-2 | `test_hooks.py::test_packaged_templates_hold_no_project_specifics` | 1 | `packaged files missing: ['agents/ch-alignment.md', …]` (no hits: the package holds no core yet) |
| AC-2 | `test_hooks.py::test_project_specifics_guard_fails_on_a_planted_line[…]` (7 H1.a forms + 3 role-line shapes + 2 must-not-report lines) | 0 | all 12 pass at base, as a must-fail guard should |
| AC-3 | `test_hooks.py::test_core_preamble[gmd-curator]` | 1 | `0 practice-stance marker line(s)…; .local.md named 2 time(s); want once` |
| AC-3 | `test_hooks.py::test_core_preamble[<role>]` (12 roles) | 12 | `agents/<role>.md is not packaged` |
| AC-3 | `test_hooks.py::test_core_preamble_fails_on_a_planted_input[marker-outside, missing-marker, second-local-md, skills-line]` | 4 | `agents/ch-test-engineer.md is not packaged` |
| AC-4 | `test_instruction_units.py::test_pack_files_are_well_formed` | 1 | `the docker pack's rule half is not packaged; pack files: []` |
| AC-4 | `test_instruction_units.py::test_pack_files_guard_fails_on_a_planted_input[cell-6000, cell-6001, cell-no-role]` | 3 | `no packaged docker cell to plant in; packaged: []` |
| AC-4 | `…[rule-no-detect, rule-no-paths]` | 2 | `no packaged rules/stack-docker.md to plant in; packaged: []` |
| D6 | `test_instruction_units.py::test_is_pack_file[<rel>]` (15) | 15 | 13: `AttributeError: module 'refmatrix.instructions' has no attribute 'is_pack_file'`; 2 (`ch-test-engineer-docker`, `ch-security-auditor-python`): `Failed: <role> is not a packaged agent; packaged: ['gmd-curator']` |
| AC-5 | `test_hooks_reproducible.py::test_check_classes[pack-not-selected]` | 1 | `pack files reached a project that selected no stack: ['rules/stack-docker.md', 'skills/gmd-curator-docker/SKILL.md'] ['gmd-curator-docker']` (the `--apply` output shows both written) |
| AC-6 | `test_hooks_reproducible.py::test_check_classes[init-then-check]` | 1 | `agents missing ['ch-alignment.md', …]`; the message carries `--check (exit 0)` with all 9 of base's files `generated`, so the case fails only on the counts |
| D7 | `test_hooks_reproducible.py::test_check_classes[agent-skills-line]` | 1 | `an installed agent whose only change is a skills: line is not generated:` (the drift diff shows `+skills: [self-audit, lane-verify]`) |
| AC-7 | `test_repo_hooks_in_sync.py::test_installed_agents_and_commands_equal_the_packaged_templates` | 1 | `the installer did not write ['agents/ch-alignment.md', …]` |
| AC-7 | `test_repo_hooks_in_sync.py::test_installed_template_drift_fails_on_a_planted_one_line_edit[agents-skills-line]` | 1 | `a differing frontmatter skills: line was counted: ['.claude/agents/gmd-curator.md differs from the packaged copy (first at line 3)']` |
| AC-7 | `…[agents-body-line, commands-body-line, agents-tools-line, agents-skills-in-body]` | 0 | pass at base (must-fail guards) |

The total is 64. AC-1's 86 is a measurement, not an E line: the test's own
`stack_term_hits`, run read-only over this repo's unedited `.claude/agents/*.md` (no
`.local.md`) and `.claude/commands/ch-*.md`, returns **86 lines** (110 hits). That reproduces
[[task-H1.b-stack-neutral-cores#m-stack]] (65 + 21). {#e-lines-86}

## Mutations, each with the test that must kill it {#mutations}

`hr` = `test_hooks_reproducible.py`, `rs` = `test_repo_hooks_in_sync.py`,
`iu` = `test_instruction_units.py`, `th` = `test_hooks.py`. {#mutations-lead}

| # | Mutant (`src/`) | Killing test(s) |
|---|---|---|
| M1 | D6's gate removed: `load_layers` returns pack files to a project | `hr::test_check_classes[pack-not-selected]` (rule installed); `[init-then-check]` (stray pack files); `rs::test_repo_instruction_artifacts_match_their_render` (`missing .claude/rules/stack-docker.md` in this checkout) |
| M2 | D6's match widened to any skill directory with a hyphen | `hr::test_check_classes[pack-not-selected]` (`sample-packaged-skill` not installed); `iu::test_is_pack_file[skills/sample-packaged-skill/SKILL.md]`, `[skills/self-audit/SKILL.md]` |
| M3 | D7's `skills:` exception dropped | `rs::test_installed_template_drift_fails_on_a_planted_one_line_edit[agents-skills-line]`; `hr::test_check_classes[agent-skills-line]` (first step) |
| M4 | D7's exception widened to every frontmatter line | `rs::…[agents-tools-line]`; `hr::test_check_classes[agent-skills-line]` (`tools:` step) |
| M5 | `is_pack_file` drops the `-` after the role (`d.startswith(role)`) | `iu::test_is_pack_file[skills/gmd-curatorial/SKILL.md]`, `[skills/gmd-curator/SKILL.md]` |
| M6 | `is_pack_file` matches only `SKILL.md` in a cell directory | `iu::test_is_pack_file[skills/gmd-curator-docker/notes.md]` |
| M7 | `is_pack_file` takes `rules/stack*` without the hyphen, or any directory's `stack-*.md` | `iu::test_is_pack_file[rules/stackdocker.md]`, `[triggers/stack-docker.md]` |
| M8 | D7's exception applied to any `skills:` line, frontmatter or body | `rs::…[agents-skills-in-body]` |
| M9 | D6 applied to the render (install) only, not the compile | `hr::test_check_classes[pack-not-selected]` (`pack units in the compiled file`) |
| M10 | D6 applied to render and compile but `check_artifacts` still walks pack files | `hr::test_check_classes[pack-not-selected]` (`--check` exit 1 / a `missing` line) |

Guard mutations (test side; each guard has a plant that must fail): {#guard-mutations}

| # | Mutant (test helper) | Killing test |
|---|---|---|
| G1 | a seed term removed from `STACK_TERM_SEED` | `th::test_stack_term_guard_fails_on_a_planted_line[<that term>]` (the plant is not reported) |
| G2 | pack names left out of `stack_terms()` | `th::…[pack:<name>]` (once packs ship) |
| G3 | the role-line check removed from `project_specifics` | `th::test_project_specifics_guard_fails_on_a_planted_line[role-for-project, role-bold-project, role-code-project]` |
| G4 | the role-line check applied to every line | `th::…[mcp-tools-line]` |
| G5 | the project-name test dropped (any role line reported) | `th::…[role-neutral]` |
| G6 | each `preamble_problems` check removed in turn | `th::test_core_preamble_fails_on_a_planted_input[second-local-md / missing-marker / marker-outside / skills-line]` |
| G7 | the cell limit off by one (`>=`, or 6,001) | `iu::test_pack_files_guard_fails_on_a_planted_input[cell-6000]` / `[cell-6001]` |
| G8 | the no-role cell check removed | `iu::…[cell-no-role]` |
| G9 | the `paths:` / `detect:` checks removed | `iu::…[rule-no-paths]` / `[rule-no-detect]` |
| G10 | `installed_template_drift` back to a local `id:`-only comparison (no `template_copy_class`) | `rs::…[agents-skills-line]` stays red after GREEN |

## Traps: contracts the tests fix that the spec leaves open {#traps}

1. **The seed list is the spec author's 19 patterns** (Docker, container, pytest, Vitest,
   Playwright, jsdom, FastAPI, JWT|jwt_, npm, pip-audit, `\bPython\b`, Postgres, `.tsx`,
   monkeypatch, unittest, cProfile, `.venv`, useQuery, GraphQL|resolver). It reproduces the 86.
   The guard reads **every** packaged agent and command, so it also fails on two of H1.a's
   files that the 86 does not count: `commands/recall-state.md:55` ("e.g. Postgres
   `pg_database`"; a user-level command, so it is not in `.claude/commands/`) and
   `agents/gmd-curator.md:210` (`-E .venv` in an `fd` exclusion line). GREEN has to neutralize
   both. {#t-seed}
2. **A pack name is a stack term as a whole word, in any case**
   (`(?i)(?<![\w-])<name>(?![\w-])`). The name is `<x>` from `rules/stack-<x>.md` and from
   `skills/<role>-<x>/`. So the names of the cells limit what a core may say: a cell
   `<role>-node` makes "node" a term, and every core's GMD preamble ("Node ID") fails. The
   same goes for any common word used as a stack name. H1.d owns the term list's pack names
   ([[task-H1.b-stack-neutral-cores#handoff]]). This was sent to build-h1b. {#t-pack-names}
   - **Lead ruling (2026-11-26, on build-h1b's report of 34 GMD "node" hits):** a pack name
     that is also ordinary vocabulary is not itself a term. Each pack has a term list, its
     name by default or the forms it declares; `node`'s forms are `Node.js`,
     `node_modules`, `package.json` and `npm` (`PACK_TERM_FORMS` in `tests/test_hooks.py`).
     The planted case plants each form (`[pack:<name>=<form>]`), and
     `test_stack_term_guard_reads_a_pack_by_its_forms` pins the ruling with the docker and
     node packs given explicitly: `node_modules`, `Node.js`, `package.json` and `docker` are
     reported; "Node ID", "a new GMD node" and "pseudocode/ node" are not. It passes at
     base (7 cases). {#t-node-ruling}
3. **The role-line pattern** is a line starting with `You are` (after optional `>*_-` markup)
   that names `refmatrix` or `cat-herder` as a word. At base it hits **4** lines, not 1:
   `ch-security-auditor:29`, `ch-test-engineer:30`, `ch-work-summary:29` and
   `ch-gap-master:29`. `.venv-eval` is on **6** lines, not 2:
   `ch-performance-tuner:102,105,108,118` and `ch-test-gen:22,27`. So
   [[task-H1.b-stack-neutral-cores#m-project]]'s "three lines" is 10 under the guard. A
   non-role line that names the refmatrix MCP tools is not reported. {#t-role-line}
4. **The preamble (AC-3), on all 13 agents (the curator included):**
   - exactly one line whose stripped text is `<!-- rmx:practice-stance -->`, inside the
     heading section `{#project-profile}` (headings inside fenced code are skipped);
   - `.local.md` occurs exactly once in the whole file, frontmatter included, inside that
     section, as `.claude/agents/<role>.local.md`;
   - the section names `PROJECT_PROFILE.md`;
   - there is no `skills:` frontmatter key.
   Eight of the twelve repo files have no `#project-profile` today, but cat-herder's copies at
   `3213343` all have one, so D1 can supply it. {#t-preamble}
5. **A cell is well formed (AC-4)** when:
   - it is a file under `skills/<role>-<x>/`, read by the test's own `pack_of`, not by
     `src/`;
   - its `SKILL.md` is at most 6,000 B as a whole file;
   - it is a `skill` unit with at least one `{event: SubagentStart, who: agent:<role>}` bind
     and no `agent:` bind for another role;
   - it carries `metadata.version: 1.0.0`.

   A cell is "named for no role" when its skill directory ends in `-<stack>` (one of the ADR's
   first-pack stacks or a packaged pack name) and starts with no packaged role.

   A rule half is a `rule` unit with a non-empty `paths:` list, a `detect:` map whose keys are a
   subset of H1.c's `manifests` / `extensions` / `requires` / `dependencies`, and
   `metadata.version: 1.0.0`. For docker, a `manifests` glob must match `Dockerfile`.

   "The docker pack is complete" is read as the rule half plus at least one `<role>-docker`
   cell. Every pack unit must be a fire and a pass case of `test_packaged_unit_fixtures`.
   {#t-pack-shape}
6. **`instructions.is_pack_file(rel)`.** `rel` takes the `PackagedFile.rel` form (a path under
   `templates/`), and the result is compared as a bool:
   - every file under a cell directory counts;
   - `skills/<role>/` and `skills/<role>ial/` do not;
   - `triggers/stack-*.md` does not.

   Practice-pack paths (`practices/<n>/rules/stack-*.md`) are not specified and not tested.
   "Longest role" cannot be tested today: no packaged role is another's `<role>-` prefix.
   {#t-is-pack-file}
7. **D7 excepts only the frontmatter `skills:` key.** A `skills:` line in the body is drift,
   and so is a differing `tools:` line. A frontmatter block-list `skills:` (continuation
   `  - x` lines) is NOT drift: `[agents-skills-block-list]`, added at build-h1b's request to
   pin its `without_free_keys` continuation handling. The body plant sits before the last
   `## ` heading, not above `- ` list items: there, M8's continuation drop swallowed two real
   body lines and the copy still read as drift, so M8 survived (build-h1b, `h1b-mut-M8`,
   147 passed). {#t-d7}
8. **AC-5's fixture cell is `gmd-curator-docker`**, because the curator is the only role
   packaged at base. The overlay site ships it with a fixture `stack-docker.md` and a non-pack
   `sample-packaged-skill` (under `tests/fixtures/instruction_units/packaged/`). After GREEN the
   fixture rule overwrites the real `stack-docker.md` in the overlay only. "No pack unit in the
   compiled file" is checked by id and by `source`. {#t-ac5}
9. **AC-6 runs `rmx init` in a `git init` project under a fresh HOME**, set with
   `monkeypatch.setenv("HOME")`, which `run_rmx` passes on; `RMX_HOME` stays the sandbox's. It
   also asserts that `rmx init` installs no pack file. {#t-ac6}
10. **AC-7 now classes through `init_agents.template_copy_class`.** The test-local `id:`-only
    helper was removed, so M3 and M4 reach the test. Its required set holds the 13 SDD commands
    as well as the 12 cores (D9: "under the same guards"). {#t-ac7}
11. **Not specified, not tested:** with D6 in `load_layers`, `find_unit` (used by
    `rmx rules replay <id>`) cannot resolve a pack unit; and the cores' and commands'
    `metadata.version` (D10) has no test. Only the pack files' version is checked.
    {#t-open}

## RED defect found by GREEN {#red-defect}

`test_packaged_agents_and_commands_hold_no_stack_term` built its missing set as
`{agents} | {commands} - names`, which Python parses as `agents | (commands - names)`, so
the twelve cores always read as missing, even when they were packaged. build-h1b found it at
its lane `h1b-green-r2` (`59ddf362`). It is parenthesised in this commit. The RED E line at base
was the same text for the right reason (the cores were absent), which is why the run did not
show it. The sibling set expressions in the four files were checked and are correct. The
lead asked for a must-fail case on the missing-file half:
`test_missing_core_guard_fails_on_a_planted_omission[<one core or command>]` copies the real
templates dir to a tmp dir, reads it complete, deletes ONE core or command file from the
copy, and expects exactly that file named missing (a real absent file, not a subtracted
name; RED at base: the unplanted package is incomplete). Registered as bug-330 (the lead's
row, `9f673c5e` on master; its Guard is this test).
{#red-defect-body}

## ch-bsd r1 fold (bsd-h1b-r1-ab7c0b1a) {#bsd-r1-fold}

Killing cases for the four surviving reviewer mutants, extending existing tests only. RED is at
`ad258c99`. Each mutant (`mut-X1`..`X5` from `/Volumes/littlebig/refmatrix-bsd-h1b`, built on
build `ab7c0b1a`) was merged with it and run on the lane: {#bsd-r1-lead}

| Gate | Mutant | Killing case | Lane (merge sha) | E line |
|---|---|---|---|---|
| G1 | X1: `--check`'s `not selected` line removed | `hr::test_check_classes[pack-not-selected]`, `[init-then-check]` | `3e4c11f0`: 2 failed, 31 passed | `no 'not selected 14 pack file(s)' line in --check` (13 in init-then-check) |
| G2 | X3: `packaged_at` from the unfiltered package | `hr::test_check_classes[pack-not-selected]` (a local unit at `.claude/skills/gmd-curator-docker/SKILL.md` is compiled and listed `local`) | `8f1c600d`: 1 failed, 32 passed | `a local unit at a pack path was dropped from the compile: ['sample-packaged-skill']` |
| G3 | X4: `model` added to `COPY_FREE_KEYS` | `rs::…[agents-key:model]` (one case per core key: gmd, title, tags, metadata, name, description, tools, model, effort, enabled; `test_every_core_frontmatter_key_is_planted` fails on a new unplanted key) | `e75ebfa6`: 1 failed, 22 passed | `assert (0 == 1)` (no drift reported) |
| G4 | X5: continuation no longer drops column-0 `- ` items | `rs::…[agents-skills-block-list-col0]` | `31369254`: 1 failed, 22 passed | `a differing frontmatter skills: key was counted` |

Unmutated build `ab7c0b1a` + `ad258c99` (merge `8a1e57d7`, all four files): 2 failed, 237
passed, 1 skipped. The two failures are the folds' guard halves, waiting for build-h1b's text:
AC-1 `agents/ch-gap-master.md:140` (`@patch`, `MagicMock`, `dependency_overrides`, `vi\.mock`,
S-1's four forms now in `STACK_TERM_SEED`); AC-2 `agents/ch-bsd.md:97,319,380,419` (S-2's new
pattern: a standalone `L`/`Q` + 2-4 digits, planted as `[l-row]`, `[q-row]`, with
`[lq-lookalikes]` `L2`, `Q1`, `HL216` not reported). With the four seed forms the unedited-copy
count is 89 lines, not 86. G2's case is the lead's ruling to fold now: a local file at a pack
path is the project's own unit until H1.c #d6 refuses such a name.

A test defect found on the way: the first G3 run read every `key:` plant as drift because the
planted copy replaced EVERY `id: ` line, and ch-bsd's body has an `id: bsd-<plan>-…` template
line. The planted copy now replaces the frontmatter `id:` only. {#bsd-r1-body}

**Lead ruling after the fold:** `ch-bsd.md`'s `(consequence package, L213, 2026-11-24)` stays,
because it sits inside `#severity-levels`, which D1 and I1.d AC-3 hold byte-identical to base.
The L/Q-row check skips that section of that file only (`_LQ_EXEMPT_SECTIONS`; the reason is
named in the test). `test_lq_row_exemption_covers_only_ch_bsds_severity_table[before-the-section,
inside-the-section, after-the-section]` plants an L-row just before the heading and just after
the next heading (both reported) and inside the section (not reported). {#bsd-r1-exemption}

## Not tested here {#not-tested}

D3 (F2's recharter prose), AC-8's hunk and passage rows, D8's overlay content, AC-9's lint and
verify-set gates (the lead's), and risk 1's real agent spawn. These are read, not asserted.
{#not-tested-body}
