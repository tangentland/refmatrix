---
gmd: "0.1"
id: task-H1.c-composition-and-detection
title: "Task H1.c: composition and detection, in three parts: stacks and the composed agent render; per-file versions and replace-with-backup; practice selection, the stance and amendment"
tags: [task, plan-32, h1, composition, stack-detection, packs, practice-tdd, install-hooks, parity, versions]
metadata:
  node_type: task
  status: in-progress
  plan: plan-32-instruction-architecture
  created: 2026-11-26
  author: ch-architect (Fable 5.2)
---

# Task H1.c: composition and detection {#root}

> Status: drafted for the spec window (L232); the lead approves. Queue rows H1.c1, H1.c2
> and H1.c3 (the lead split the row, L271): one file, three parts, each with its own
> criteria, mutations, waits and release ([[#parts]]). Each part is **large** (`rmx init`
> and `install-hooks` are a shared path): RED and GREEN in separate hands, its mutations,
> one ch-bsd pass.

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#composition]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#stack-detection]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-select]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-visible]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#roster]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#h1-once]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#dist-version]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#layers]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#h1-once]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#roster]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#stack-detection]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#composition-rules]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#practice-stance]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#practice-select]]
rel: amends -> [[refmatrix/adr-0007-instruction-architecture#practice-slots]]
rel: part-of -> [[plan-32-instruction-architecture]]
rel: derives-from -> [[plan-32-retriage-2026-11-24#h1-tasks]]
rel: depends-on -> [[task-H1.b-stack-neutral-cores]]
rel: depends-on -> [[task-I1.b-substrate]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[bug_registry]]

## Goal {#goal}

`rmx init` and `rmx install-hooks --apply` are one engine that composes a project's agents:
each installed agent file is its core, the stance of the active practice, and a `skills:`
list generated from that practice, the stacks detected in the repository and the project's
overlay. `--check` proves every installed file equals that render, says which template
version a copy came from, and a file is never replaced without a way back. {#goal-body}

## The parts, and what each waits on {#parts}

| Part, row | Builds | Criteria | Mutations | Waits on |
|---|---|---|---|---|
| **c1** composition, H1.c1 | [[#d1]] to [[#d6]]: the recorded roster, detection, packs by selection, the composed agent, the overlay as a skill, the preload budget | [[#ac-1]] to [[#ac-10]] | M1 to M11 | I1.b1 (merged) and H1.b. Not I1.b2 or I1.b3: both edit `hooks.record_flags`, so the second to merge rebases |
| **c2** replace safely, H1.c2 | [[#d7]], [[#d8]]: per-file versions, the four classes as errors, backup before replace | [[#ac-11]] to [[#ac-15]] | M12 to M15 | c1 |
| **c3** practice, H1.c3 | [[#d9]] to [[#d14]]: the slot contract, selection, the stance, supersede and amend, parameters, never silent | [[#ac-16]] to [[#ac-22]] | M16 to M21 | c1, c2; I1.c (the manifest and three real units). I1.b2 and I1.b3 for [[#ac-22]] only; I1.e's runner for [[#ac-20]] only |

Also marked on its criterion: [[#ac-6]]'s last clause reads I1.d's test if I1.d has merged. {#parts-note}

**Release, per part.** Each part changes a shared path, so each is a major release: the
full suite on merged `master` ([[orchestration#release]]). A part may share a release with
the next; none is released before its own ch-bsd pass is clean or folded. c1's pass also
reads H1.b's two `src/` changes ([[task-H1.b-stack-neutral-cores#proof]]), and c1's
release is the first that ships them. No consumer's agents, commands, packs or practice
change at any of the three: a consumer has no `roster` until its H1.f window ([[#d1]]).
c2's release does reach the consumers in one way: the generated rules and skills they
already hold are re-stamped at release step 3, as after any template change
([[#d8]]). In the dev tree, c1's install is the
lead's `--apply --roster all`, c2's a plain `--apply`, c3's a plain `--apply` once
`practices` is set. {#parts-release}

## Measured at `ff16ad49` {#measured}

- `rmx init` installs agents and commands through `init_agents`, a loop apart from
  `hooks.install`; `install-hooks --apply` installs neither, and `--check` prints their
  drift without failing ([[task-I1.b1-units-and-check#agents-leg]]). {#m-two-engines}
- `--force` overwrites a project's agent, command, rule, skill or git hook with no backup;
  only the two user-level commands are backed up. {#m-no-backup}
- `hooks.record_flags` rewrites `.claude/rmx-hooks.json` whole from the CLI options, so a
  hand-set key does not survive an `--apply`. {#m-flags}
- The densest text measured here is 2.0 B per token (bug-318: 62,591 B, about 31k tokens).
  {#m-density}

## c1: composition {#c1}

- **D1 Composition is a recorded option, the roster.** `.claude/rmx-hooks.json` gains three
  top-level keys beside `flags`: {#d1}

  ```json
  {"roster":    {"agents": ["ch-architect"], "commands": ["ch-plan"]},
   "stacks":    {"include": [], "exclude": [],
                 "detected": {"python": {"by": "manifest pyproject.toml", "files": 412}},
                 "unmatched": {".rs": 12}},
   "practices": ["tdd"]}
  ```

  A file with no `roster` renders and checks exactly as I1.b1 left it, and `--check` says so
  in one line. `--apply --roster all|none|<names>` records it, the one new option. `rmx
  init` in a project with no flags file records `all` and `practices: ["tdd"]`. The
  project's own lines (`roster`, `include`, `exclude`, `practices`) are edited in the file
  and kept by every `--apply`; `detected` and `unmatched` are rewritten by it. An unknown
  name or a file that is not JSON is refused and nothing is written. The no-roster
  rendering gets a deferral row at c1's merge, closed when H1.f has enabled the last
  consumer (L271).
- **D2 Detection** (`stacks.py`). Each pack's rule declares it, in its frontmatter: {#d2}

  ```yaml
  detect:
    manifests: ["pyproject.toml", "requirements*.txt"]  # basename globs over tracked paths
    extensions: [".py"]                                  # at least MIN_FILES = 5 tracked files
    requires: node                                       # a framework pack names its stack
    dependencies: ["express"]                            # and is found only in a manifest's list
  supplies: {test-runner: "pytest", test-paths: ["tests/**"], test-id: "def test_"}
  ```

  One `git ls-files -z`, bounded by `LS_FILES_TIMEOUT_S` (10; a test knob). Files under a
  vendored segment are dropped and counted. Dependency names are read from `package.json`,
  `pyproject.toml` and `requirements*.txt`; another manifest is not read for them, and the
  line says so. Selected is detected plus `include`, minus `exclude`. An extension group of
  five or more files with no pack is printed and recorded. No tracked file: cores only,
  said. No `.git`: manifests at the project root only, said. `git` failing or over its
  bound: `--apply` exits non-zero and writes nothing; `--check` fails and names it.
  `--check` compares the names and what detected each, never the counts.
- **D3 One render.** `hooks.render_artifacts` returns every instruction artifact of a
  composed project: the rostered agents and commands, the selected packs' rules and their
  cells for rostered roles, the overlay skills, the compiled file. `rmx init` calls it; the
  copy loop in `init_agents` goes. An agent is its core plus one `skills:` line, in this
  order: the active practice's skills bound to the role; template skills whose
  `SubagentStart` bind names it; the cells of selected stacks; local skills bound to it;
  `<role>-local`. No skill, no line. A pack installed for a stack no longer selected, or
  selected and not installed, is out of sync and the line names `--apply`. {#d3}
- **D4 The overlay arrives by preload.** `.claude/agents/<role>.local.md` is rendered as
  `.claude/skills/<role>-local/SKILL.md`: generated frontmatter (a description of at most
  120 characters, "edit the overlay, not this file") and the overlay's body. An overlay
  edited without `--apply` is out of sync. In the same commit the one overlay sentence
  leaves every core and H1.b's guard becomes "no `.local.md` in a core"
  ([[task-H1.b-stack-neutral-cores#d5]]). The skill is kept out of the skill listing if a
  skill hidden from the listing can still be preloaded, which is not documented: risk 1's
  run observes it. If it cannot, the skill is listed, and the cost is that one description
  line per overlay, always on (L271). {#d4}
- **D5 The preload budget.** `PRELOAD_BUDGET_BYTES = 50,000` per agent: the 25k-token
  window at [[#m-density]]. The render sums each list and refuses a list over it, naming
  each skill and its bytes. A pack cell over 6,000 B is refused. A body over 10,000 B is
  printed: its tail may not survive compaction. {#d5}
- **D6 A local file named like a pack is refused.** `.claude/rules/stack-*.md`, or a skill
  directory `<role>-<x>` the render did not write: `--apply` refuses and `--check` fails,
  with "add the stack to the template". {#d6}

## c2: replace safely {#c2}

- **D7 Per-file versions** (L241). Every packaged agent, command, skill, rule and unit
  carries `metadata.version`. `instructions.source_sha(text)` is the sha256 of a file with
  its generated parts removed (the `id:`, `skills:` and `installed_from` lines; the stance
  between its markers). `templates/VERSIONS.json` maps each file to its `(version, sha)`
  rows, append-only, written by `scripts/template-versions.py`. The render stamps
  `metadata.installed_from: "<rmx version>+<sha, 12 hex>"`. {#d7}
- **D8 Four classes, one way to replace.** For every installed artifact, in every project
  for rules and skills and in a composed project for agents and commands: **current**;
  **out of sync** (the source is current, a generated part differs); **stale** (the source
  equals an older row); **local edit** (it equals no row; the diff is shown). `missing` and
  `local` stay as they are. Everything but current and local fails `--check`; a higher major
  prints `pending major`. `--apply` writes what is missing, out of sync or stale. A local
  edit is skipped unless `--force`, and then backed up first, to
  `<user home>/backups/instructions/<project>-<stamp>/<path>`; a failed backup replaces
  nothing and exits non-zero. One helper does it for agents, commands, rules, skills, a git
  hook with no marker, and `CLAUDE.md`. A copy whose `installed_from` names the current
  template sha is current, whichever rmx release wrote it: the stamp's rmx version is
  provenance, not a class input (H1.c2, 2026-11-29). The user-level `save-state` and
  `recall-state` are classed the same way and printed, never failed: one copy serves every
  project (H1.c2, 2026-11-29). In a composed project `install-hooks --apply` and `rmx init`
  write a missing, out-of-sync or stale pair, the stale copy (and an out-of-sync one whose
  rewrite drops a `skills:` entry) backed up, and either with `--force` replaces a local edit
  of it, backed up first to `<user home>/backups/commands/`; in an uncomposed project
  `install-hooks` writes no command, so `rmx init` (`--force` for a local edit) is the one
  route. Each user-level `--check` line names the route of its project kind, for every class
  it can print: not installed, out of sync, stale, local edit (bsd-h1c2 r1 S1, M2 and confirm
  B3, 2026-11-29; the out-of-sync and not-installed lines, confirm-2, 2026-11-30). A `skills:`
  entry a rewrite drops is named with the route of the copy's kind: a composed agent's is a
  SubagentStart bind; an uncomposed agent's or command's is re-adding the line from the backup
  (a copy differing from its core only in `id:` and `skills:` stays current); every other
  copy's (the user-level pair, a composed project's command, a packaged rule or skill) is the
  backup alone, since its render has no `skills:` line and no bind names a command (bsd-h1c2
  confirm-2 h1c2-c2-S1, 2026-11-30). {#d8}

## c3: practice {#c3}

- **D9 The manifest fills named slots.** `practice.md` frontmatter: {#d9}

  ```yaml
  practice:
    slots:
      stance: stance.md
      test-run: [test-output-to-file, no-skipped-groups]
      test-authoring: "none: H1.d"
      dispatch: [dispatch-red-green, dispatch-red-green-gate]
      proof: [mutation-loop, mutation-loop-gate, commit-before-mutation]
      completion: [never-red, seen-failing]
  ```

  (Corrected 2026-11-30, bsd-h1c3-early S4 / AC-31: the example now fills all six slots with
  tdd's real unit ids; tdd's `practice.md` is rewritten to this form, version bumped, with its
  and `stance.md`'s `VERSIONS.json` rows.)

  The slots are `stance`, `test-run`, `test-authoring`, `dispatch`, `proof`, `completion`.
  Refused, with the file and the rule named: a slot missing; a unit id the pack does not
  hold; a pack unit in no slot; a stance over 600 B, or holding a heading, a wikilink or a
  `rel:` line; two active packs filling one slot; a `practices` name with no pack; a local
  pack named like a packaged one. `practices/tdd/stance.md` is written here.
- **D10 Selection.** The loader reads active packs only: `templates/practices/<name>/`, or
  a project's `.claude/practices/<name>/` under the same contract, its fixtures run by
  `--check`. `practices` absent in a composed project is `["tdd"]`. `[]` compiles no
  practice unit and renders no stance. The compiled file records the active packs and
  where each comes from. {#d10}
- **D11 The stance has two generated copies, in a composed project** (an uncomposed project's
  `CLAUDE.md` is never touched: #parts-release, bsd-h1c3-early S1 / AC-28). In each rostered
  agent, at the core's marker. In `CLAUDE.md`, between `<!-- rmx:practice-stance:begin -->` and `:end -->`: the
  project places the pair; with no pair `--apply` inserts it under the first heading, after
  a backup, and with no file writes one. `--check` compares the region only. {#d11}
- **D12 Supersede and amend.** A local unit with `rel: supersedes` or `rel: amends` to
  `practice-<name>#<unit>`. **Supersedes:** the same kind; the pack's unit is not rendered
  and the local one takes its slot. **Amends,** by kind: text (rule, skill, inject) is
  appended, the sum inside the kind's size; a deny's amendment may hold only `unless`, more
  `match` pairs, `who`, `where` and `when`, merged into each bind of the target, and the
  merged unit must still fire on one of the target's own `fire` envelopes, or it is refused
  as a replacement; a check's amendment is an exception test: its `run` exiting 0 skips the
  packaged check, counted and printed. The local unit's fixtures run against the merged
  unit. A target that is not in an active pack is an error. Only practice units can be
  amended ([[#cross-task]]). {#d12}
- **D13 Parameters.** A practice unit lists `needs:` and writes `{{test-runner}}` in its
  patterns, paths or text; the compile fills it from the selected stacks' `supplies:`. A
  selected stack that supplies none is printed. With no supplier the unit is not compiled
  and is printed as inert. Real units gain `needs:` in H1.d. {#d13}
- **D14 Never silent.** `--check` prints the active practice and its source, each amended
  or superseded unit with the local unit that does it, each empty slot with its reason, or
  `practice: none`. With `practices: []` the dispatcher's SessionStart entry
  ([[task-I1.b3-dispatcher#d8]]) prints one line on `startup` and `resume`, read from the
  compiled file; where no rendered SessionStart command prints it, `--apply` and `--check` say
  the line is not announced. The condition is judged against the rendered config, not the
  option list; a compiled file with no `practices` key prints no line (a missing key is never
  `[]`) (bsd-h1c3-early S2 / AC-29). {#d14}

## Acceptance criteria {#acceptance}

Through `rmx install-hooks` and `rmx init` (the dev `rmx`) in a sandbox git project under a
short `mkdtemp()` root. The overlay site of `tests/instruction_units_support.py` ships two
fixture packs (a stack with extensions, a manifest and `supplies:`; a framework on it), a
fixture role with cells, and a fixture practice. Composition is a new feature, so one new
file named for it, `tests/test_composition.py`; class, parity and package-data cases
extend the existing files. {#acceptance-lead}

### c1: composition {#ac-c1}

- **AC-1 No roster, no change.** In a project installed at base, `--apply` without
  `--roster` leaves `settings.json`, every artifact and the `--check` text as they were,
  plus the one line; an edited agent is still printed and exit 0.
  `tests/test_hooks_reproducible.py::test_check_classes[no-roster]`. {#ac-1}
- **AC-2 The roster and the project's lines are kept.** `--apply --roster all` writes the
  three keys; a second `--apply` writes identical bytes; a hand-set `exclude` survives. An
  unknown agent, an unknown pin, an unknown practice and a file that is not JSON each exit
  non-zero, name the fault, and leave the file unchanged.
  `tests/test_composition.py::test_roster_and_choices[case]`. {#ac-2}
- **AC-3 Detection, branch by branch.** A manifest; five files; four files (not detected);
  untracked and ignored files (not counted); a vendored segment (dropped, counted); a
  framework with and without its dependency; `include`; `exclude` over a detection; an
  unmatched group; no tracked file; no `.git`. Each asserts the `stacks` key and the
  printed lines. `…::test_detection[case]`. {#ac-3}
- **AC-4 A detection that cannot run is loud.** In a repository whose index `git` cannot
  read, and with `git` held past the knob: `--apply` exits non-zero and writes nothing;
  `--check` exits 1 and names it. `…::test_detection_failures[case]`. {#ac-4}
- **AC-5 Packs follow the selection.** With the manifest tracked: the pack's rule and the
  rostered roles' cells are installed. Manifest removed and committed: `--check` exits 1,
  names `--apply`, and `--apply` removes them. One more file of the extension: `--check`
  exits 0. `…::test_packs_follow_selection[case]`. {#ac-5}
- **AC-6 The composed agent.** In a project with one skill of each source, the installed
  agent is its core plus the list in D3's order; a role with none has no `skills:` line; a
  hand-edited list is out of sync. If I1.d has merged, its
  `test_preload_lists_match_skill_binds` passes on the generated lists.
  `…::test_agent_render[case]`. {#ac-6}
- **AC-7 The overlay by preload, and the sentence gone.** An overlay renders its skill,
  last in the list; edited without `--apply`: exit 1 naming `--apply`; deleted: `--apply`
  removes the skill and the entry. `tests/test_hooks.py::test_core_preamble` now fails a
  planted `.local.md` line anywhere in a core. `…::test_overlay_skill[case]`. {#ac-7}
- **AC-8 The budget.** Over the knob-sized budget: `--apply` refuses, names each skill and
  its bytes, writes nothing. A 6,001 B cell: refused. At the real default, every rostered
  agent of this checkout fits (`tests/test_repo_hooks_in_sync.py`).
  `…::test_preload_budget[case]`. {#ac-8}
- **AC-9 A local pack-shaped name is refused.** A local `stack-x.md`, a local
  `<role>-x` skill, and a hand-written `<role>-local` with no overlay: `--apply` refuses
  and `--check` exits 1; a local skill of another name is listed.
  `test_hooks_reproducible.py::test_check_classes[local-pack-name]`. {#ac-9}
- **AC-10 One engine.** `rmx init` in one fresh project and `install-hooks --apply --roster
  all` in another write the same files, byte for byte; `rmx init --no-agents` records an
  empty roster. `tests/test_install_commands_user_level.py::test_init_and_install_hooks_render_the_same`.
  {#ac-10}
### c2: replace safely {#ac-c2}

- **AC-11 The version guard.** `tests/test_hooks.py::test_template_versions`: every packaged
  file's version and `source_sha` equal its last row, and stamping it does not change its
  `source_sha`. Planted: a body edit with no bump, a bump with no row, a lowered version.
  {#ac-11}
- **AC-12 The classes.** On an agent, a command, a rule and a skill: current; out of sync;
  stale (`stale 1.0.0 -> 1.1.0`, exit 1); local edit (the diff, exit 1); missing; a higher
  major prints `pending major`. `test_hooks_reproducible.py::test_check_classes[class-kind]`.
  {#ac-12}
- **AC-13 Replace, with a way back.** `--apply`: a stale copy is replaced and the line
  names both versions; a local edit is skipped, unchanged, with the `--force` line.
  `--apply --force`: the backup holds the old bytes, then the file is replaced. An
  unwritable backup directory: exit non-zero, the file unchanged. For an agent, a command,
  a rule, a skill and a git hook with no marker.
  `test_hooks_reproducible.py::test_replace_with_backup[kind-case]`. {#ac-13}
- **AC-14 The user-level commands behave as before.**
  `tests/test_install_commands_user_level.py` passes unchanged, and a stale user-level copy
  is `stale` in `--check`. {#ac-14}
- **AC-15 This checkout is composed and current.** `tests/test_repo_hooks_in_sync.py`
  compares every artifact of this checkout with its render, in a clone. {#ac-15}
### c3: practice {#ac-c3}

- **AC-16 The slot contract.** One case per refusal in D9: `--apply` exits non-zero,
  stderr names the file and the rule, nothing is written.
  `tests/test_instruction_units.py::test_apply_refuses[practice-case]`. {#ac-16}
- **AC-17 Selection.** The fixture practice selected: its units are compiled and `--check`
  prints it with its source. `[]`: no practice unit in the compiled file, no stance
  anywhere, `practice: none`. A local pack selected: printed as local, its fixtures run.
  `tests/test_composition.py::test_practice_selection[case]`. {#ac-17}
- **AC-18 The stance, twice, under the gate.** The same bytes in every rostered agent and
  in `CLAUDE.md`. With the marker pair: only the region changes. Without it: inserted under
  the first heading, the backup exists. No file: one is written. Either copy edited by
  hand: `--check` exits 1. `…::test_stance[case]`. {#ac-18}
- **AC-19 Supersede and amend.** Superseded: the pack's unit is absent from the compiled
  file, the local one is present, `--check` prints the pair. Amended text: appended.
  Amended deny: the excepted envelope passes and another still fires. Refused: an amendment
  that changes `event` or `tool`; one after which no packaged `fire` envelope fires; a
  superseding unit of another kind; a target the pack no longer holds.
  `tests/test_instruction_units.py::test_practice_amendments[case]`. {#ac-19}
- **AC-20 A check's exception** (needs I1.e). Through `rmx rules check --on commit`: the
  exception test exits 0, the packaged check is skipped, and the skip is counted and
  printed. `…::test_practice_amendments[check-exception]`. {#ac-20}
- **AC-21 Parameters.** A unit with `needs:` over two selected stacks: the compiled pattern
  holds both values. A stack that supplies none is printed. No supplier: the unit is not
  compiled, `--check` prints it as inert and exits 0.
  `…::test_practice_parameters[case]`. {#ac-21}
- **AC-22 `practice: none` at SessionStart** (needs I1.b2 and I1.b3). With `practices: []`
  and SessionStart enabled, the generated SessionStart commands print the line on `startup`
  and `resume`, and not on `compact` or `clear`; with a practice active, never. Without
  SessionStart enabled, `--check` says it is not announced.
  `tests/test_hook_wiring.py::test_practice_none_line[source]`. {#ac-22}

### `src/` mutations that must each fail a test {#mutations}

| # | Part | Mutation | Fails |
|---|---|---|---|
| M1 | c1 | a project with no `roster` rendered as composed | AC-1 |
| M2 | c1 | the project's lines dropped on a second `--apply` | AC-2 |
| M3 | c1 | `MIN_FILES` 5 → 4 | AC-3 |
| M4 | c1 | untracked files counted | AC-3 |
| M5 | c1 | a detection overriding `exclude` | AC-3 |
| M6 | c1 | a failed `git` read as "no stack" | AC-4 |
| M7 | c1 | `--check` comparing the counts | AC-5 |
| M8 | c1 | an unselected pack left installed by `--apply` | AC-5 |
| M9 | c1 | the list order changed, `<role>-local` not last | AC-6, AC-7 |
| M10 | c1 | the budget sum skipped | AC-8 |
| M11 | c1 | a local pack-shaped name classed `local` | AC-9 |
| M12 | c2 | `source_sha` hashing the stamp line | AC-11 |
| M13 | c2 | a stale copy classed as a local edit, and the reverse | AC-12 |
| M14 | c2 | a local edit replaced without `--force` | AC-13 |
| M15 | c2 | the replace made before the backup, or a failed backup ignored | AC-13 |
| M16 | c3 | an unfilled slot accepted | AC-16 |
| M17 | c3 | `practices: []` still compiling the pack | AC-17 |
| M18 | c3 | the stance rendered into the agents only | AC-18 |
| M19 | c3 | the "still fires on a packaged envelope" test dropped | AC-19 |
| M20 | c3 | a superseded pack unit still compiled | AC-19 |
| M21 | c3 | the `practice: none` line printed on `compact` | AC-22 |

## c3: early-look ACs (L369, bsd-h1c3-early, 2026-11-30) {#early-look-c3}

The early ch-bsd look at c3's spec and test-first commits `a91039ba..da17caa4`
([[bsd-h1c3-early-da17caa4]]). These ACs join `#ac-c3`; the build starts with them. bug-400,
bug-407 and bug-408 are H1.c3's by these ACs, not by their registry rows alone (B1, PATTERN
handoff-without-sibling-ac). {#early-look-c3-lead}

- **AC-23 (bug-408, render):** in a git sandbox of each kind (uncomposed; composed, empty roster;
  composed, `--roster all`) with a check compiled and `--instructions` on, `install-hooks --apply`
  writes `.git/hooks/commit-msg` == `COMMIT_MSG_HOOK`; with no check or the option off, none;
  `rmx init` then `--apply --instructions …` writes it too.
- **AC-24 (bug-408, check):** `--check` demands exactly what `--apply` renders in each kind; b2's
  `test_every_git_hook_hint_works[composed-missing]` passes with its strict xfail removed.
- **AC-25 (bug-408, class):** one function computes want-commit-msg from the kind's compiled bytes
  and the recorded option; `install`, the uncomposed and the composed `--check` legs all call it;
  a planted must-fail (the composed leg with no input) fails the guard. The summary's
  `#install-note` names the checks this repo's next `--apply` turns on; the lead announces first.
- **AC-26 (bug-407):** after c3's dev-tree install, this checkout's compiled dispatch units carry
  the one-path text (L355): by the packaged change if Q144 rules it, else by local units with
  `rel: supersedes -> [[practice-tdd#dispatch-red-green]]` and `…#dispatch-red-green-gate`;
  `test_repo_hooks_in_sync` asserts it, with a planted must-fail.
- **AC-27 (bug-400):** b2's derived test is bug-400's one test; H1.c3 drops its own copy.
- **AC-28 (S1):** in an uncomposed project `--apply` and `--apply --force` leave `CLAUDE.md`
  byte-identical (no pair, a pair with text, no file: absent stays absent), write no
  `backups/instructions/**/CLAUDE.md`, and `--check` prints no stance line; the compiled file
  records `practices` with `source: packaged`; the mutation "stance written in an uncomposed
  project" fails it.
- **AC-29 (S2):** `not-announced` (plus an option-off case) fires every rendered SessionStart
  command on `startup`: the line prints iff neither `--apply` nor `--check` says "not announced";
  `stale-flags` (apply with tdd, flags set to `[]` without `--apply`): no line; `no-key`: no line.
- **AC-30 (S3):** tdd's `stance.md` (≤ 600 B) holds the text Q144 rules; `test_repo_hooks_in_sync`
  asserts this checkout's `CLAUDE.md` region and every rostered agent region equal it.
- **AC-31 (S4):** D9's example as corrected above; `#formats` and `#files` match it.
- **AC-32 (S5):** `test_apply_refuses[practice-packaged-slot-missing | -unit-in-no-slot |
  -stance-over-size]` via `u.ship_pack`, stderr naming the packaged file; a repo guard runs the
  contract over every `templates/practices/*/` (one `{#<unit-id>}` anchor per unit; a planted broken
  pack must fail it); at GREEN each local case is shown failing at its own rule.
- **AC-33 (S6):** `check-exception-not-taken` asserts FIXP-CHECK-TEXT and no fixp-check skip line;
  the exception is never reported as a check of its own; M22 (the exception's exit status
  ignored) fails it.
- **AC-34 (S7):** (a) the amendment's pass envelope fires the merged unit, so `--check` exits 1
  naming the fixture; (b) a bind holding `prefilter` or `mode` is refused, naming it; (c) an
  appended sum over the kind's size is refused; (d) `rel: amends` to a non-practice unit is refused,
  naming "practice".
- **AC-35 (S8):** `test_practice_selection[fixture]` asserts one `--check` line per empty slot with
  its reason.
- **AC-36 (S9):** the fixture writes `{{test-runner}}` in its prefilter too; through
  `u.fire_dispatch`, `fixtest -q` and `fixtest --web -q` are denied and `pytest -q` is not; the
  prefilter sidecar holds no `{{`.
- **AC-37 (S10):** M23 (pair inserted with no backup) fails no-pair; M24 (`CLAUDE.md` rewritten
  outside the region) fails pair; with `<RMX_HOME>/backups` a file, `--apply` exits non-zero and
  `CLAUDE.md` is unchanged; `_project_files` adds the project's `CLAUDE.md`.
- **AC-38 (S11):** every c3 line naming `rmx …` prints through b2's `GIT_HOOK_LINES`-style table
  (AC-B2c) and is followed literally in both kinds until it turns current; a line printed around
  the table fails the source guard.
- **AC-39 (bug-413, from bsd-0900's B2 confirm):** `_CENSUS_CASES` gains an unpreflighted-orphan
  case: `compose.remove_orphans` called with no preflight raises `WriteOutsidePreflight` and the
  file stays; deleting the `_PREFLIGHTED` check fails it.
- **AC-40 (bug-414):** the PATTERN `#census` AST scan becomes a ratchet test: today's untabled
  hint-printing functions are allowlisted by name, any new one fails; the install-hooks / init
  hint functions it names next get their tables in this task.
- **AC-41 (bug-415):** `preflight_targets` records an orphan as preflighted only for the force it
  was checked under; a skipped edited orphan is not swept by a later forced call without its
  writability check (a planted two-force sequence fails today).
- **MEH (bug rows, the builder's):** M1 multibyte 600 B cases; M2 the amendment's own fire
  envelope; M3 active → `[]` empties the region; M4 gone/inactive targets, two binds, more match
  pairs; M5 drop the duplicate hint cases; M6 in AC-32's guard.
- **Stale on the master merge:** H1.c3's commit-msg-missing-hint cases and helpers (dropped, AC-27);
  b2's `[composed-missing]` xfail (removed by AC-24); `test_practice_none_line[not-announced]`
  under fix-0900's AC-B1a (AC-29); `_check_git_hooks` sites (rebase onto b2); `VERSIONS.json`
  (append-only, rebase, re-run `template-versions.py`); AC-15 re-applies the dev tree after both.

{#early-look-c3-body}

## Files {#files}

| File | Change |
|---|---|
| `src/refmatrix/stacks.py` (new) | c1: D2 |
| `src/refmatrix/compose.py` (new) | c1: D1 (the roster and the three keys), D3 to D6: the composed render, the overlay skill, the budget. c2: D7 and D8: the stamp, the classes, the replace helper |
| `src/refmatrix/practices.py` (new) | c3: D9 to D14 |
| `src/refmatrix/instructions.py` | c1: the loader takes the selected stacks. c2: `source_sha`. c3: the loader takes the active practices; `needs:`; amendments in the compile |
| `src/refmatrix/hooks.py` | c1: `render_artifacts`, `check_artifacts` and `record_flags` call `compose`. c2: `_install_artifacts` and `_install_git_hooks` replace through the helper. c3: the SessionStart line |
| `src/refmatrix/init_agents.py`, `src/refmatrix/cli.py` | c1: the copy loop goes; `--roster`, a thin registration, merged before queue row 4's sha or after 29.5 |
| `src/refmatrix/templates/` | c1: the overlay sentence leaves the cores. c2: `VERSIONS.json`. c3: `practices/tdd/stance.md` |
| `scripts/template-versions.py` (new) | c2: appends a row; counted as `src/` for mutations (Q74) |
| `.claude/` of this repo, `CLAUDE.md` | c1: the roster, the generated lists, five overlay skills. c2: the stamps. c3: the stance region |
| `tests/test_composition.py` (new), `test_hooks_reproducible.py`, `test_instruction_units.py`, `test_hooks.py`, `test_repo_hooks_in_sync.py`, `test_install_commands_user_level.py`, `test_hook_wiring.py`; `tests/fixtures/instruction_units/` | the ACs |

## ADR amendments this spec carries {#adr-amendments}

Written into ADR 0007 in the same pass as this spec, each as an edit of its section, and
listed in [[refmatrix/adr-0007-instruction-architecture#amend-9]] for the lead's read.
{#adr-amendments-lead}

- `#dist-version`: "template version = rmx version" becomes a semver per packaged file,
  released with rmx, with [[#d7]]'s rows and stamp (L241).
- `#layers` and `#h1-once`: `drift` is two classes, stale and local edit, and `out of sync`
  is named; a stale copy is replaced without a backup, a local edit only after one
  ([[#d8]]).
- `#roster`: composition is a recorded option, as an install window is; agent and command
  drift fails where it is recorded ([[#d1]]).
- `#stack-detection` 5: `--check` compares names and what detected them, not counts.
- `#composition-rules`: the overlay sentence leaves a core in the commit that installs its
  preload ([[#d4]]); the preload budget is 50,000 B per agent ([[#d5]]).
- `#practice-stance`: the `CLAUDE.md` copy sits between a marker pair the project places
  ([[#d11]]).
- `#practice-select`: what an amendment may hold, by kind; the packaged-envelope test; only
  practice units are amendable ([[#d12]]). `#practice-slots`: parameters are built here
  ([[#d13]]).

## Formats that bind other tasks {#formats}

Ruled by the lead (L271). `detect:` and `supplies:` ([[#d2]]) bind H1.b's `stack-docker`
and every pack of H1.d. The `practice:` slot map ([[#d9]]) binds I1.c, which writes
`practice.md` first and writes it in that form; the `stance` slot it leaves open is filled
in c3. The parameter mechanism ([[#d13]]) is built here, not in H1.d, so each pack after
this task is files and fixtures
([[refmatrix/adr-0007-instruction-architecture#implementation]]). {#formats-body}

## Cross-task note {#cross-task}

[[task-I1.e-first-checks#risks]] 8 says a project changes a packaged check's trunk name
through `amends`. `fixed-is-reachable` is not a practice unit, and only practice units are
amendable ([[#d12]]). Ruled (L271): the check reads the trunk from
`refs/remotes/origin/HEAD`, the route the handoff takes since bug-225, and that sentence
goes; the lead amends I1.e's text at its RED. {#cross-task-body}

## Risks (self-audit) {#risks}

1. **Real:** in a throwaway git project, `rmx init`, then a tracked manifest, an overlay
   and `practices: []`, each followed by `--apply` and `--check`, output pasted. Then P11's
   script ([[task-I1.b0-probes#verdicts]]) on one composed agent: the overlay text and a
   cell are in a spawned agent's context. The dev tree's own `--apply --roster all` is the
   lead's, after reading the plan lines and the backups.
2. **Wiring:** every AC enters through `rmx init` or `rmx install-hooks`; AC-20 through
   `rmx rules check` and AC-22 through the generated SessionStart command.
3. **Census:** callers of `render_artifacts`, `check_all`, `record_flags` and `install`:
   `rmx init`, `rmx install-hooks`, release step 3's fleet check,
   `tests/test_repo_hooks_in_sync.py`. Writers of `.claude/rmx-hooks.json`: `record_flags`
   and, after I1.b2, the `instructions` option. Both outputs of `--check`. The nine
   consumers have no `roster`, so AC-1 is their case. The agent forms: foreground,
   background, forked (a fork has no `skills:` list).
4. **Bound:** one `git ls-files` (10 s) and the stateful fixtures' `git` calls (2 s each);
   file reads and writes; no daemon call, no retry.
5. **Busy / down:** nothing here calls the daemon. RED runs AC-5 with no daemon up and once
   beside a held writer (`test_check_classes`' existing fixture).
6. **Guard:** each refusal and each class is reached with real files and real `git` through
   the CLI. The `git` hold in AC-4 is a real slow state or a shim registered in
   [[test_mock_registry]]; the timeout check itself is never patched.
7. **Loud:** AC-2, AC-4, AC-13 and AC-16 paste exit code and stderr. The failures outside
   the parser's class are the unwritable backup directory and the unreadable index.
8. **Handoff:** the packs' `detect:` and `supplies:`, and `needs:` on the real practice
   units → H1.d. The auditor's surfaces and its two units → H1.e. Each consumer's `--apply
   --roster` window → H1.f; the deferral row for the no-roster rendering is written at
   c1's merge and closes when H1.f has enabled the last one. A generated `<role>-local` skill is a second copy of its
   overlay in the tree: the one-node rule of [[task-I1.d-first-skills#ac-2]] gains that
   case. The review's listing of the practice and its amendments → I1.i.

## For the user {#for-the-user}

None. L219, L228, L229 and L241 decide every call here; each consumer's window is already
the user's, in H1.f. The lead ruled the six open points of the draft on 2026-11-26 (L271);
each is written into its place above ([[#parts]], [[#d1]], [[#formats]], [[#cross-task]],
[[#d4]]).
