---
gmd: "0.1"
id: impl-build-1l
title: "POP row 1l: the packaged chain and the process texts follow process v2 and L413-L415"
tags: [implementation-summary, process-v2, templates, checks, roster]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
  author: build-1l
---

# Row 1l: the packaged chain follows process v2 (build-1l) {#root}

rel: implements -> [[agent-brief-build-1l#root]]
rel: depends-on -> [[process-v2#kinds]]

kind: change

Branch `build-1l` in `/Volumes/littlebig/refmatrix-build-1l`, base master `d315cb6c`, under the
brief `workflow/agents/build-1l.md`. One agent, a change (L415): no red run; the lead's tests were
run once each at a committed sha. {#where}

## What changed {#changed}

- **Packaged chain.** `/ch-specify` 1.1.0 (the spec ends with the RED test list), `/ch-tasks`
  1.1.0 (RED and GREEN tasks are separate; a change or a bug fix is one task), `/ch-implement`
  2.0.0 (dispatch to `ch-builder` by kind), `/ch-review` 2.0.0 (the tests and gaps phases go to
  `ch-code-reviewer`; ch-bsd is a release and plan-completion pass), `/ch-test-gen` 1.1.0.
- **Retired:** `ch-test-engineer`, `ch-implementer`, `ch-gap-master` (`git rm` of the three cores)
  and every packaged reference: the other agents' tables and `rel:` edges (nine agents, patch
  bumps), `self-audit` 2.0.1 (two binds and fixtures), `bsd-pass-gate`, `brief-gate`,
  `commit-before-mutation` 1.1.0 (the two ch-test-engineer binds go; ch-bsd's stay), the tdd
  triggers' fixtures and census, `practice.md`, `SETUP.md`, `docs/ONBOARDING.md`. The three
  `ch-test-engineer-<stack>` cells became `ch-builder-<stack>` (new files, 1.0.0), and the two
  `ch-performance-tuner-<stack>` cells' pass fixtures name `ch-architect` (1.0.1).
- **bug-456:** `dispatch-red-green` 2.1.0 and `mutation-loop` 1.1.0 bind `agent:ch-builder`.
- **bug-457:** `process-v2` `#review` and `bsd-pass` 4.0.1 `#checklist-lead` item 1 say the release
  pass runs before the cut (L401).
- **L413-L415:** `process-v2` `#kinds`, `#testing`, `#changes` item 7; `dispatch-red-green` (the
  dividing line, `#efficient`); `ch-builder` 1.2.0 (its role and one path per kind); `CLAUDE.md`
  `#task-completion-workflow` item 2, test-discipline rule 7 and the before-commit line;
  `ORCHESTRATION` `#task`; the profile's `#agents` line and the local `ch-builder` overlay. The
  tdd stance (`stance.md` 3.0.0, 600 B, the limit) carries it; `CLAUDE.md` and every agent copy
  were re-rendered, never hand-edited.
- **`checks.builtin_seen_failing`** (`seen-failing` 1.2.0): a merge message or summary declaring
  `kind: bug fix` or `kind: change` on a line of its own needs no E line; `kind: feature`, `kind:
  bug-fix group`, a mixed declaration or none keeps the check. This summary declares `kind:
  change` above.
- **Generated files:** `VERSIONS.json` by `scripts/template-versions.py --append` (33 rows); the
  installed copies, `-local` skills, the compiled table and its prefilter by
  `hooks.install_composition` with this clone's code under a throwaway HOME; `--check` reads clean
  (`hooks.check_artifacts` -> ok). `.claude/rmx-hooks.json` was left at its committed version.
- **bug registry:** bug-456 and bug-457 fix cells say what was built, with `Guard` named; their
  status stays `open` until the lead's merge writes `fixed <sha>`.

## Tests {#tests}

Extended, not added: one parametrized family and three tests in existing files, plus the pins the
change moves.

| file | test | what it shows |
|---|---|---|
| tests/test_instruction_checks.py | `test_builtin[seen-failing/kind-bug-fix-no-e-line]`, `[…kind-change-no-e-line]` | a bug fix or change with a new test and no E line: 0 problems |
| tests/test_instruction_checks.py | `test_builtin[seen-failing/kind-feature-no-e-line]`, `[…kind-bug-fix-group-no-e-line]`, `[…kind-bug-fix-and-feature-no-e-line]` | the check still stops a feature, a group and a mixed declaration (the must-fail twins) |
| tests/test_repo_hooks_in_sync.py | `test_no_packaged_file_names_a_retired_agent[None, agent, command, skill-bind, practice]` | no packaged file names a retired agent; four plants are each reported |
| tests/test_composition.py | `test_builder_preloads_the_tdd_practice_skills` | through `install-hooks --apply` with the real tdd practice: ch-builder's `skills:` names `dispatch-red-green` and `mutation-loop`, no other role's does |

Pins moved with their files: the tdd stance clauses, `_SKILL_VERSION`, `_UNIT_VERSION`,
`PACK_VERSIONS`, `_CHECK_VERSION` 1.2.0, `CORE_ROLES`, ch-builder's preload list, the agent
counts, `_CORE_EFFORT`, the dispatch plants and the composition fixtures (the fixture role is
`ch-builder` now).

| run (lane) | sha | files | tally |
|---|---|---|---|
| `1l-a` | `495496c1` | test_instruction_checks, test_repo_hooks_in_sync, test_hooks_reproducible, test_composition | 1 failed, 375 passed, 1 skipped, 1 xfailed |
| `1l-b` | `495496c1` | test_instruction_units, test_hooks | 10 failed, 557 passed |
| `1l-fix` | `5b67e66d` | the 11 failed nodes of the two runs above, by node id | 22 passed |
| `1l-new` | `5b67e66d` | the new and the stance and roster tests, by node id | 44 passed |

The 11 failures were my own pins, none a defect: the four gates' version pins (1.0.1), ch-builder's
preload list (the practice skills first, D3), the fifteen agents of `rmx init` (now twelve), and
the planted cycle's printed order. A failure is read by its E line, in `1l-a.log` and `1l-b.log`;
the one skip and one xfail of `1l-a` are the files' own. Four lane runs of the twelve.

## Self-audit {#self-audit}

```
SA-1 real:     hooks.check_artifacts(clone, HOME=throwaway) -> True, every generated artifact
               current; scripts/template-versions.py -> "66 file(s); each version and source_sha
               equals its last row"; ./scripts/lint-gmd.sh (RMX_DEV_PYTHON set) -> 0 errors,
               0 warnings; the seen-failing change through the generated commit-msg
               hook in a real git sandbox (test_builtin kind states, 1l-a.log)
SA-10 power:   N/A, a change (L415: no red run). The twins that must fail do: test_builtin[seen-failing/
               kind-feature-no-e-line] (and the group and mixed states) pass because the hook stops
               the merge; the retired-agent guard's four plants are each reported
SA-8 handoff:  the check on binds naming no rostered agent (bug-456) -> bug-456, built only for the
               three names; consumers' installed copies of the three retired agents are not removed
               by the render (no orphan rule) -> bug-447; brief skill and brief-gate fixtures: the
               skill keeps `ch-implementer` -> row 1m, the guard's one named exemption;
               commit-before-mutation no longer asks of a builder's mutation -> open item for the
               lead (a row id), the `mutation-loop` skill still carries the procedure
```

spec issues: none (a change: no spec).
