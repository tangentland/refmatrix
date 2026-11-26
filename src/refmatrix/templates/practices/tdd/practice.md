---
gmd: "0.1"
id: practice-tdd
title: "Practice pack practice/tdd: the TDD stance, its slots and its units"
tags: [practice-pack, practice-tdd, instruction-units, manifest]
metadata:
  node_type: manifest
  version: 1.0.0
  practice: tdd
---

# practice/tdd {#root}

The pack that owns refmatrix's TDD stance: RED before GREEN, in separate hands; a new test is
seen failing first; tests go through the entry point; real states, faked boundaries only;
never red. Other units refer to a slot, never to a unit id, so changing the pack leaves
nothing dangling. The units sit in `triggers/` beside this file and compile into every
project (task-I1.c D2). {#lead}

rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-packs]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#practice-slots]]
rel: derives-from -> [[task-I1.c-first-denies#d2]]

## Slots {#slots}

| Slot | Filled by | State |
|---|---|---|
| `stance` (required) | the stance block | unfilled: H1.d (or the task that renders the stance) |
| `test-run` | [[#test-output-to-file]], [[#no-skipped-groups]] | filled (task-I1.c) |
| `test-authoring` | the test-discipline rule and its guard | unfilled: H1.d |
| `dispatch` | the `dispatch-red-green` skill | unfilled: H1.d |
| `proof` | the `mutation-loop` skill; [[#commit-before-mutation]] | deny filled (task-I1.c); skill unfilled: H1.d |
| `completion` | the never-red and seen-failing checks | unfilled: H1.d |

An unfilled slot is named here with the task that fills it; it is printed, never inferred.
Until a stack pack supplies the values these units need (`test-runner`, `test-paths`), they
carry the literals the hand-written hook used: the runner `pytest` (`python -m pytest`) and
the test paths `tests/`. H1.d moves them into the python stack pack. {#slots-body}

## Units {#units}

### test-output-to-file {#test-output-to-file}

Slot `test-run`, census R047. A deny on a Bash test run whose output reaches no file (no
`| tee <file>`, no redirect of stdout to a file); `--collect-only` passes. A test run is
`pytest` in command position, never the word inside a path (`/private/tmp/pytest-of-<u>/`).

### no-skipped-groups {#no-skipped-groups}

Slot `test-run`, census R048. A deny on a test run with `--ignore`, `--ignore-glob`,
`--deselect`, or a `-k` expression holding the word `not`.

### commit-before-mutation {#commit-before-mutation}

Slot `proof`, census R065. A deny on `ch-test-engineer` changing a file outside `tests/`
(Edit, Write, MultiEdit, or a Bash `sed -i` / `perl -i`) while a tracked file outside
`tests/` already differs from HEAD, read with top-anchored pathspecs where the change lands.
