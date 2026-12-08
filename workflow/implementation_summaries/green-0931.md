---
gmd: "0.1"
id: green-0931
title: "green-0931 GREEN: units-compile (0931-CF1) and release-row-shipped (0931-r1-B3) check units, one shared dev-interpreter helper, and S1's docstring"
tags: [green, class-fix, checks, release, instruction-units, generated-config]
metadata:
  node_type: summary
  kind: class fix GREEN
  created: 2026-12-07
---

# green-0931 GREEN notes {#root}

rel: implements -> [[agent-brief-green-0931]]
rel: depends-on -> [[red-0931]]
rel: evidence-for -> [[bsd-0931-933bfa91#b1]]
rel: evidence-for -> [[bsd-0931-933bfa91#b3]]
rel: evidence-for -> [[bsd-0931-933bfa91#s1]]
rel: evidence-for -> [[2026-12-07-pattern-template-edit-uncompiled#class-fix]]

kind: class fix GREEN

Branch `green-0931`, base `16349e92` (red-0931's tip `864bf526` plus the limits). The build is
`8114430c`, and A1's change is `669fe1ab`. Master `8d6bbe13` is merged at `68cce8a2`, which is the
verified sha. RED's tests are unchanged. {#summary}

## Orient {#orient}

- Memory recall (check units, the inject cap): `reference_skill_section_feeds_an_inject_cap`
  (a skill section that an inject unit takes with `from:` is capped at 2,000 B, and the commit
  checks stay green on an overrun: what this check closes). Also
  `feedback_lead_tests_count_the_rigs_units`.
- Context: `instructions.load_layers`, `compile_layers`, `CompileRefused`, `SIZE_LIMITS`
  (check text 1,000 B); `checks.run_checks` (exit 126 or 127 means `could not run`, and the
  report keeps the last 5 stderr lines); `hooks.render_artifacts` (the regeneration
  `merge-master.sh` uses); `_read_with_fallback` (`daemon.py:6034`).
- Registry, family `generated-config`: bug-646 (the third sighting), bug-253 (the walk),
  bug-649 (merge-master, out of scope, A4).

{#orient-body}

## What was built {#built}

- `scripts/checks/dev-python.sh`: the one dev-interpreter lookup (bug-253's order:
  `RMX_DEV_PYTHON`, then `./.venv-eval`, then the `origin` chain, at most 5 hops, local paths only, stopping on
  a cycle). It is sourced by its repo-relative path (A2). It sets `DEV_PYTHON`. When none is
  found it exits 127 and names the interpreter.
- `scripts/checks/gmd-lint.sh` sources the helper and no longer has its own copy of the walk.
  Its behaviour is unchanged.
- `.claude/checks/units-compile.md` and `scripts/checks/units-compile.sh`: `on: commit`, which
  covers merges too, with the binds of gmd-lint. The check fires on
  `src/refmatrix/templates/` and on `.claude/{skills,triggers,checks,rules,agents,practices}/`
  (`practices` is A1). It compiles what `rmx install-hooks` compiles. A composed project goes
  through `compose.render(".", comp, strict=False)`, which stops on its `compile_error`; a
  failed stack detection exits 127. An uncomposed project goes through
  `compile_layers(load_layers("."))` (question 2). Both run under the dev interpreter with
  `PYTHONPATH=$PWD/src`.
  It refuses with exit 127 if the module did not come from `./src`. A `CompileRefused` exits 1,
  with one `refused <where>: <rule>: <detail>` line per error. It compiles the working tree,
  and the unit and the script both say so.
- `.claude/checks/release-row-shipped.md` and `scripts/checks/release-row-shipped.sh` fire on
  `workflow/releases.md` or `workflow/plan-of-plans.md`. The script reads releases.md from the
  commit being judged (the index while the commit is being made). It takes the
  `| **X.Y.Z** |` rows under the `{#queue-releases}` heading, up to the next heading at the same
  level or above. A row fails when `refs/tags/rmx--vX.Y.Z` exists. The last line names every
  such version and the rule.
- `.claude/rmx-instructions.json` was regenerated with the clone's own code
  (`hooks.render_artifacts`, a throwaway HOME): it adds the two units and refreshes the brief
  skill's text from `d19f0623`. The compiled file and the prefilter match the render byte for
  byte (`green0931-compiled-proof.log`).
- S1: the recall op's docstring and its bug-626 comment (`daemon.py` `_op_memory_recall`) now
  name the unbounded writer fallback (no partition in the snapshot; no read store) and
  bug-633. No code change.
- Registry: bug-633's symptom adds the no-read-store branch (`:6126`). bug-626's Fix drops
  "never the writer" and gives the caveat instead. bug-646's Guard names `units-compile` and its test.

{#built-body}

## Tests and tallies {#tests}

- **`green0931-verify2`** (mini, `68cce8a2`, after the merge of master `8d6bbe13`; A2):
  `tests/test_instruction_checks.py` and `tests/test_hooks.py` give **266 passed, 1 xfailed**
  (bug-399), with no failures. bug-650 (`2d92cc9e`) fixed
  `test_packaged_templates_hold_no_project_specifics`. GREEN's own A1 case
  `test_units_compile_fires_on_a_practice_pack` is in this run. `scripts/merge-master.sh`
  proved that the compiled file and prefilter equal a fresh compile at `68cce8a2`. The merge's one
  conflict was the registry: master's new rows bug-647..651 sit beside this branch's bug-646
  Guard cell, and both are kept.
- Earlier, at `8114430c`:

- `green0931-verify` (mini, `8114430c`): `tests/test_instruction_checks.py`,
  `tests/test_hook_install_and_promote.py` and `tests/test_hooks.py`. Result: **1 failed, 292
  passed, 1 xfailed** (bug-399, strict). All 26 of RED's tests pass. The one failure is outside
  this diff: `tests/test_hooks.py::test_packaged_templates_hold_no_project_specifics` E
  `AssertionError: packaged files missing: []` (L-row ids in `agents/ch-bsd.md:355`,
  `skills/brief/SKILL.md:65` and `skills/bsd-pass/SKILL.md:47,56,137,150,153`). They came from
  `933bfa91`, `469d8ae1` and `d19f0623`, which are in the base. See open item 1.
- `scripts/check-generated.sh` (`green0931-check-generated.log`): the `modgen --check` leg is
  clean. The `install-hooks --check` leg exits 1 because, from a clone with no `.refmatrix/`, it
  resolves the global root and so compares `~/.claude`, not this checkout (open item 3). For
  this checkout, the compiled file was proven against the render instead
  (`green0931-compiled-proof.log`: both files equal, 42 units).
- `./scripts/lint-gmd.sh`: 0 errors, 0 warnings.

{#tests-body}

## Mutation table {#mutations}

Each batch held mutants whose killing tests do not overlap. Each batch was run on its own
side branch over `tests/test_instruction_checks.py`. Those branches are not for merge.

| mutant | script | mutation | sha | killed by (E line) | log |
|---|---|---|---|---|---|
| RRS-1 | release-row-shipped.sh | no section bound | `93c4a809` | `test_release_row_shipped[shipped-in-another-section]` E 0931-r1-B3: shipped-in-another-section: release-row-shipped failed | `green0931-mut1` |
| UC-1 | units-compile.sh | `templates/` dropped from the trigger | `93c4a809` | `test_units_compile_refuses_an_over_cap_inject[packaged-over-cap]` E 0931-CF1: packaged-over-cap was committed with its inject over the cap (and fires_on_unit_paths for both templates paths) | `green0931-mut1` |
| DP-1 | dev-python.sh | walks one hop only | `93c4a809` | `test_units_compile_in_a_clone[two-hop-origin]` E 0931-CF1: the origin's interpreter was not found, the compile did not run; `test_gmd_lint_in_a_clone[two-hop-origin]` E B2: with the origin's .venv-eval the lint did not run clean | `green0931-mut1` |
| RRS-2 | release-row-shipped.sh | `plan-of-plans.md` dropped from the trigger | `947f464a` | `test_release_row_shipped[shipped-row-pop-commit]` E 0931-r1-B3: shipped-row-pop-commit: a shipped release's row was let through | `green0931-mut2` |
| UC-2 | units-compile.sh | a refusal exits 0 | `947f464a` | `test_units_compile_refuses_an_over_cap_inject[local-over-cap]` E 0931-CF1: local-over-cap was committed with its inject over the cap (and 10 more units-compile cases) | `green0931-mut2` |
| DP-2 | dev-python.sh | no interpreter exits 1 | `947f464a` | `test_units_compile_in_a_clone[no-interpreter]` E 0931-CF1: a missing interpreter is not `could not run`; `test_gmd_lint_in_a_clone[no-interpreter]` E B2: a missing dev interpreter is not `could not run` | `green0931-mut2` |

All 6 mutants were killed, with no survivors. Batch 1: 6 failed and 115 passed. Batch 2: 14 failed and 107 passed. Every failure belongs to the mutant in its row. {#mutations-body}

## Census {#census}

- Sites that read the interpreter from `remote.origin.url` in `scripts/`: `checks/gmd-lint.sh` now
  uses the helper; `merge-master.sh` is bug-649 (A4). `gmd_memdir.py` walks for the memory
  dir, not for the interpreter.
- Unit sources that `load_layers` reads: the packaged `templates/`, the local
  `.claude/{triggers,checks,rules,skills}/` and `.claude/practices/<name>/`. The brief adds
  `.claude/agents/`. Every one is in the trigger set, `practices` included (question 1).

{#census-body}

## Questions asked (L562) {#questions}

1. Gap: the brief's trigger set leaves out `.claude/practices/`, which the loader reads.
   Answer: (a), include it, with one case of GREEN's own ([[agent-brief-green-0931#amendments]]
   A1).
2. Contradiction, following from 1: `load_layers(".")` with no `practices=` loads no local
   pack. Only a composed project's `compose.render` passes the active packs, so the brief's
   `compile_layers(load_layers("."))` could never refuse a practice unit. I checked this on a
   scratch composed project with an over-cap `fixp-gate`. `load_layers(".")` compiled clean,
   and the render refused `2,001 B`. My pick, (a): compile a composed project through
   `compose.render(strict=False)` and stop on its `compile_error`. That is what is built
   (`669fe1ab`). I asked the lead and had no explicit answer; A2 asked for the case, and the
   case can pass only with (a).

spec issues: the brief's compile form misses a composed project's practice packs (questions 1
and 2). No other issue: every acceptance criterion in RED's notes can be tested and is met.
{#questions-body}

## Self-audit {#self-audit}

```
SA-1 real:     release-row-shipped over this repo's history, as the runner runs it (RMX_CHECK_FILES=workflow/releases.md RMX_CHECK_COMMIT=<sha>): b5da93cd -> "shipped release row(s) 0.93.0: a release that ships moves to pop-finished and is deleted here, in one commit"; 7621e418 -> "0.92.0, 0.93.0"; HEAD -> exit 0. units-compile on this clone's tree (RMX_CHECK_FILES=.claude/checks/units-compile.md): exit 0 in 0.3 s; the over-cap stop through the real commit-msg hook and git commit / merge: lane green0931-verify
SA-10 power:   RED's: every test and its E line at ec281e51 in [[red-0931#tests]]; the mutants above each fail a named test (green0931-mut1, green0931-mut2)
SA-8 handoff:  merge-master one-hop lookup -> bug-649; the project-specifics failure -> bug-650 (fixed, merged); check-generated in a clone -> bug-651
```

{#self-audit-body}

## Open items {#open}

1. `test_packaged_templates_hold_no_project_specifics`: bug-650, fixed on master (`2d92cc9e`)
   and green after the merge.
2. POP row 6's "never the writer": the lead had already fixed it.
3. check-generated's `install-hooks --check` leg from a clone: bug-651.
4. A1's case was seen passing only. Its failing state was shown on a scratch project, not
   through a lane run: with `load_layers(".")` the practice unit compiles clean.

{#open-body}
