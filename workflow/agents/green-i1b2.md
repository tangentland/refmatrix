---
gmd: "0.1"
id: agent-brief-green-i1b2
title: "GREEN brief: task-I1.b2 compaction marker, instruction ledger, loaded writer, instructions view"
tags: [agent-brief, green, plan-32, i1, instructions, ledger, compaction]
metadata:
  node_type: brief
  created: 2026-11-26
---

# GREEN: I1.b2 marker and ledger {#root}

rel: implements -> [[task-I1.b2-marker-and-ledger]]

You are the GREEN implementer for [[task-I1.b2-marker-and-ledger]]. Read the spec (D1-D10,
AC-1 to AC-9, risks), [[task-10.3-plan-10-injection-dedup#requirements]] as the spec amends
it, ADR 0007 `#once`, `#ledger`, `#ledger-row` and `#ledger-writers`, then RED's tests at
`0632d3e0` and RED's notes `workflow/review-output/i1b2-red-notes.md` (`#e-table`, `#traps`,
the mutation list). Your job is to change `src/` (and any docs the change requires) so that
RED's 31 failing tests pass. You write NO tests and edit none of RED's. If a test looks wrong,
stop and report it to the lead with the reason. {#role}

## Where {#where}

- Your clone is `/Volumes/littlebig/refmatrix-i1b2-green`, on branch
  `task-I1.b2-marker-and-ledger` at `d73aa094`, which is RED `8ae277c2` with master `29b877fb`
  merged in. Commit at natural points. Never push, and never touch the dev tree.
- Every live store is read-only to you. Look things up with
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master …` or the read-only refmatrix MCP
  tools. Never `find /`, and never export `REFMATRIX_ROOT`.
- Run tests only through `scripts/lane-local.sh /Volumes/littlebig/refmatrix-i1b2-green <sha>
  <log-name> <files…>`, on a committed sha. The Mac mini is offline. All three local slots
  may run at once (L270).
- Every background wait has a deadline, and its match pattern cannot match itself. Read the
  lane log yourself once the run's expected time has passed.

## Lead rulings on RED's traps {#rulings}

All fourteen traps are accepted as RED wrote them, and are binding. Notes on three:

- **Trap 2 (AC-6 against D6):** AC-6 wins. The handoff ledger also reaps on an append, at most
  once a day, through the shared helper. The existing reap at a handoff write stays.
  `tests/test_compaction_handoff.py` must still pass unchanged. That makes D6's "behaviour
  does not change" true for every existing caller.
- **Trap 4 (the file hash):** hash the path exactly as the envelope gives it. For D9's
  by-name display, the view hashes each known instruction file in the same form Claude Code
  sends (absolute and resolved) and matches against that. Docstring the assumption, and cite
  P3.
- **Trap 9 (no store):** no global-store fallback, and no store is ever created. Baking
  `REFMATRIX_ROOT` into the generated command (the `_handoff_cmd` pattern) is the intended
  route.

## Build {#build}

Build the spec's Files table:
- `stm.py`: `mark_compaction`, `last_marker`, `Marker` and the `.emitted` helper.
- `hooks.py`: the three entries and the recorded `instructions` option.
- A new ledger-helper module, which `handoff.py` calls.
- `instructions.py`: the row writer. `telemetry.py`: the view.
- `cli.py` and `verbs.py`: the `compact-marker` choice, `rules loaded`, and `INTERNAL_CLI`.

Every capability is a verb first; the CLI only exposes it. `src/` must be fully concrete.
Every failure is loud: an exit code plus one stderr line, and never exit 2 (bug-308).
Docstrings say WHY and name I1.b2, ADR 0007 and bug-307/308. No daemon call and no retry on
any of these paths.

## Verify {#verify}

Run RED's five files, every test file that imports a module you changed (list them by grep),
and the nine repo guards: `test_tmp_root_census`, `test_suite_discipline`,
`test_docs_generated`, `test_mock_registry_coverage`, `test_deferrals_clean`,
`test_wallclock_census`, `test_budget_outcome_census`, `test_verb_parity` and
`test_bug212_r4_red`. If the CLI tree changes, regenerate what `test_docs_generated` checks.
Then run `./scripts/lint-gmd.sh` and reach 0 errors.

`test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate`
fails on every local lane slot because of the slot's environment (bug-297: 1,378 dangling
memory ids). Compare its E lines against master, and don't try to fix it.

## Mutations {#mutations}

Once GREEN is committed, run every mutation in RED's notes, one at a time on the `src/`
change: AC-9's eight plus M9-M24. Each must FAIL its named test, not hang. Commit before you
mutate. Restore each with `git checkout -- src/…` in its own command, and clear
`__pycache__` afterwards. Commit a mutant as a detached sha if the lane needs one. Report a
table with the mutation, the test, its E line and whether it was killed.

## Real run (risk 1) {#real}

In a throwaway git project under a short `mkdtemp()` root, with a fresh HOME and the dev
`rmx` as `tests/devbin.py` builds it:
1. Run `install-hooks --apply --instructions …`.
2. Fire the generated PreCompact, SessionStart(compact) and InstructionsLoaded commands by
   hand with real envelope shapes.
3. Paste the marker file, the ledger rows and `rmx telemetry --context` into the summary.

## Summary and report {#report}

Write `workflow/implementation_summaries/task-I1.b2-marker-and-ledger.md` (GMD), with:
- what changed;
- the lane logs;
- the mutation table;
- the real run;
- a self-audit following `workflow/SELF_AUDIT.md`;
- the deferral row that risk 8 names.

Report to the lead as text: the shas, the lane log names with their pass/fail counts, the
mutation table, any test you believe is wrong (left unchanged, with the reason), and anything
in the spec you could not satisfy.
