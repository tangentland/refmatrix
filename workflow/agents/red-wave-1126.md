---
gmd: "0.1"
id: agent-brief-red-wave-1126
title: "RED brief, wave 2026-11-26 (L277): U1, I1.c, I1.d in parallel, each with its own mutation pass"
tags: [agent-brief, red, plan-32, i1, u1, l277]
metadata:
  node_type: brief
  created: 2026-11-26
---

# RED wave 2026-11-26: U1, I1.c, I1.d {#root}

rel: implements -> [[task-U1-use-observations]]
rel: implements -> [[task-I1.c-first-denies]]
rel: implements -> [[task-I1.d-first-skills]]
rel: implements -> [[task-H1.c-composition-and-detection]]

Three RED test engineers start at once (L277); red-h1c1 joins once H1.b has merged master. Each owns one task. You write tests only and
change nothing in `src/`. {#lead}

| agent | task spec | clone | branch | base |
|---|---|---|---|---|
| red-u1 | `workflow/plans/task-U1-use-observations.md` | `/Volumes/littlebig/refmatrix-red-u1` | `task-U1-use-observations` | master `51dc7c86` (I1.b2 merged) |
| red-i1c | `workflow/plans/plan-32-tasks/task-I1.c-first-denies.md` | `/Volumes/littlebig/refmatrix-red-i1c` | `task-I1.c-first-denies` | master + I1.b3 `7b6c8bef` (in review, not merged) |
| red-i1d | `workflow/plans/plan-32-tasks/task-I1.d-first-skills.md` | `/Volumes/littlebig/refmatrix-red-i1d` | `task-I1.d-first-skills` | master + I1.b3 `7b6c8bef` (in review, not merged) |
| red-h1c1 | `workflow/plans/plan-32-tasks/task-H1.c-composition-and-detection.md`, **H1.c1 only (AC-1 to AC-10)** | `/Volumes/littlebig/refmatrix-red-h1c1` | `task-H1.c1-composition` | master + H1.b `8c6e77da` (in confirm-lite, not merged), `eb151bd7` |

{#who}

## Read {#read}

- Your spec in full, with every anchor it cites.
- ADR 0007 (`docs/adr/0007-instruction-architecture.md`).
- `workflow/measurements/instruction-probes.md`.
- For I1.c and I1.d: the I1.b3 dispatcher, which your base holds, and
  [[agent-brief-green-i1b3#rulings]]. Your tests use its contracts: `rmx rules fire`, the
  compiled units, the prefilter sidecar, the ledger rows. If I1.b3's ch-bsd pass changes a
  contract, the lead rebases you before GREEN starts.
- `CLAUDE.md` `#test-discipline`.

{#read-body}

## Tests {#tests}

- Write the spec's ACs in the files and test names the spec gives. **Extend** existing files. A
  behaviour with 2+ variants is one parametrized test.
- **Through the entry point.** Hooks are fired the way Claude Code fires them: the generated
  command, through `/bin/bash -c`, with the envelope on stdin (`tests/task21_1_support.py`,
  `tests/instruction_units_support.py`), in a sandbox project. Verbs go through the CLI or MCP.
- **Real states only.** Fake process boundaries alone, and register any new fake in
  `workflow/test_mock_registry.md`. Never patch the function under test. Use no real waits; use
  test-sized knobs.
- **Seen failing** at your RED commit, on the lane: every new test fails for the reason it names,
  never because of a fixture error.
- **E lines are read from the log, never written from the expected reason** (bug-347). In the
  notes, name each test by its full node id with its E line, either on one line as
  `<file>::<test> E <error>` or as a table row carrying both. A `…::test` shorthand fails I1.e's
  seen-failing check (L314 (3)).

{#tests-body}

## Mutation pass before handing off (L277) {#mutations}

After your tests are committed, apply each mutation the spec lists, plus at least three of your
own, to the code your tests will exercise. Do this on a scratch branch in your clone, never on
your RED branch.

For a task whose `src/` does not exist yet, mutate the dependency code it builds on, or use the
spec's own mutation list as a contract: name the test that must kill each mutation once GREEN
exists. For each mutation, record the test that fails or "none". Every "none" gets a case before
you report. This catches the surviving-mutant GATEs the reviews kept finding (I1.b2 G1-G3, H1.b
G1-G4). Restore each mutation with `git checkout` in its own command, and clear `__pycache__`
after the batch.

{#mutations-body}

## Where and how {#where}

- Commit at natural points. Never push. Never touch the dev tree.
- Every live store is read-only to you. Use `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master`
  read verbs or the read-only MCP tools.
- Never `find /`. Never export `REFMATRIX_ROOT`.
- Tests run only through
  `/Users/tholley/claude_tools/refmatrix/scripts/lane-local.sh <your clone> <sha> <log-name> <files…>`
  on a committed sha. There are six slots, shared with three other agents. Put a deadline on
  every wait, and read the lane log yourself.
- `test_gmd_lint_requires_version` fails on every lane slot for environmental reasons (bug-297).
  Compare its E lines against master; do not fix it.

{#where-body}

## Notes and report {#report}

Write `workflow/review-output/<task>-red-notes.md` (GMD) with:
- the E-line table: test, AC, E line, what makes it pass;
- the mutation table: mutation, killing test;
- the traps: contracts your tests fix that the spec leaves open, for the lead to rule on.

Report to the lead as text: the RED sha, the lane log and its counts, the E lines by AC, the
mutation table, the traps, and anything you could not test.

{#report-body}
