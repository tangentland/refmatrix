---
gmd: "0.1"
id: practice-tdd
title: "Practice pack practice/tdd: the TDD stance, its slots and its units"
tags: [practice-pack, practice-tdd, instruction-units, manifest]
metadata:
  node_type: manifest
  version: 1.5.0
  practice: tdd
practice:
  slots:
    stance: stance.md
    test-run: [test-output-to-file, no-skipped-groups]
    test-authoring: "none: H1.d (the test-discipline rule and its guard)"
    dispatch: [dispatch-red-green, dispatch-red-green-gate]
    proof: [mutation-loop, mutation-loop-gate, commit-before-mutation]
    completion: [seen-failing]
---

# practice/tdd {#root}

The pack that owns refmatrix's TDD stance: for initial development (a feature's first build) and
a pattern's class fix, RED before GREEN, in separate hands; a major ch-bsd finding is one agent,
the area's owner, its test written from ch-bsd's probe and seen failing before the fix (L610); every later
bug fix and small change is one agent with no red run (the lead's brief names any test, the lead
reviews the diff and the output, L413-L415); tests go through the entry point; real states,
faked boundaries only; never red. Other units refer to a slot, never to a unit id, so changing the pack leaves
nothing dangling. The units sit in `triggers/` and `skills/` beside this file and compile into
every project (task-I1.c D2, task-I1.d). The slot map is the frontmatter's `practice.slots`
(task-H1.c3 D9): `rmx install-hooks` refuses a pack whose map misses a slot, names a unit the
pack does not hold, or leaves a unit in no slot. {#lead}

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-packs]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-slots]]
rel: derives-from -> [[task-I1.c-first-denies#d2]]

## Slots {#slots}

| Slot | Filled by | State |
|---|---|---|
| `stance` (required) | `stance.md` | filled (task-H1.c3); rendered into every rostered agent and `CLAUDE.md` |
| `test-run` | [[#test-output-to-file]], [[#no-skipped-groups]] | filled (task-I1.c) |
| `test-authoring` | the test-discipline rule and its guard | empty: H1.d |
| `dispatch` | [[#dispatch-red-green]], [[#dispatch-red-green-gate]] | filled (task-I1.d) |
| `proof` | [[#mutation-loop]], [[#mutation-loop-gate]], [[#commit-before-mutation]] | filled (deny: task-I1.c; skill and gate: task-I1.d) |
| `completion` | [[#seen-failing]] | filled (task-I1.e; never-red retired by process v2) |

An empty slot is named in the slot map with its reason (`"none: <reason>"`) and printed by
`--check`; it is never inferred. Until a stack pack supplies the values these units need
(`test-runner`, `test-paths`), they carry the literals the hand-written hook used: the runner
`pytest` (`python -m pytest`) and the test paths `tests/`. H1.d moves them into the python stack
pack (`needs:`, task-H1.c3 D13). {#slots-body}

## Units {#units}

### test-output-to-file {#test-output-to-file}

Slot `test-run`, census R047. A deny on a Bash test run whose output reaches no file (no
`| tee <file>`, no redirect of stdout to a file); `--collect-only` passes. A test run is
`pytest` in command position, never the word inside a path (`/private/tmp/pytest-of-<u>/`).

### no-skipped-groups {#no-skipped-groups}

Slot `test-run`, census R048. A deny on a test run with `--ignore`, `--ignore-glob`,
`--deselect`, or a `-k` expression holding the word `not`.

### commit-before-mutation {#commit-before-mutation}

Slot `proof`, census R065. An ask on `ch-bsd` changing a `src/` file
(Edit, Write, MultiEdit, or a Bash `sed -i` / `perl -i`) while another tracked `src/` file
already differs from HEAD, read with top-anchored pathspecs where the change lands.

### dispatch-red-green {#dispatch-red-green}

Slot `dispatch`, census R057, R067 to R069. The skill `dispatch-red-green` fills the `dispatch`
slot (`skills/dispatch-red-green/SKILL.md`): classify the work (feature, change, bug fix,
bug-fix group, major ch-bsd finding), then RED and GREEN in separate hands for initial development or a class fix, one agent for a major finding (its test seen failing from ch-bsd's probe) and one agent with no red run otherwise. Preloaded by `ch-builder`; `triggers/dispatch-red-green-gate.md`
gives the lead its `#lead` section at the first Agent call of a context, packed after `brief`.

### mutation-loop {#mutation-loop}

Slot `proof`, census R064, R066. The skill `mutation-loop` fills the `proof` slot beside
[[#commit-before-mutation]] (`skills/mutation-loop/SKILL.md`): the mutation pass on the `src`
change. Preloaded by `ch-builder`; `triggers/mutation-loop-gate.md` gives its `#checklist`
at the first in-place edit (`sed -i`, `perl -pi`) of a file outside `tests/`, in any context.

### dispatch-red-green-gate {#dispatch-red-green-gate}

Slot `dispatch`. The inject that gives the lead the `dispatch-red-green` skill's `#lead` section
at the first Agent call of a context (`triggers/dispatch-red-green-gate.md`).

### mutation-loop-gate {#mutation-loop-gate}

Slot `proof`. The inject that gives the `mutation-loop` skill's `#checklist` at the first
in-place edit of a file outside `tests/` (`triggers/mutation-loop-gate.md`).

### seen-failing {#seen-failing}

Slot `completion`. The check that every new test was seen failing before its change
(`checks/seen-failing.md`, task-I1.e).
