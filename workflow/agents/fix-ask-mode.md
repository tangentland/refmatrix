---
gmd: "0.1"
id: agent-brief-fix-ask-mode
title: "Brief: fix-ask-mode, flip I1.c's 15 deny units to ask for install window 1 (L351, small path L354)"
tags: [agent-brief, small-fix, i1c, window-1, ask-mode, instructions]
metadata:
  node_type: brief
  created: 2026-11-29
---

# fix-ask-mode: I1.c's denies go live as `ask` {#root}

rel: implements -> [[task-I1.c-first-denies]]

The user ruled (L351): window 1 opens now with I1.c's denies installed as `ask`, not `deny`; after
7 days with zero wrongful blocks the user did not approve, an L-row promotes them back. This is
unit data, so it takes the small path (L354): you write the tests and the change, the lead reads
the diff. No RED/GREEN split, no mutation run, no ch-bsd. {#lead}

## Where {#where}

- Clone `/Volumes/littlebig/refmatrix-fix-ask-mode`, branch `ask-mode-window1`, base master
  `ef49df45`. Commit only there. Merge master in with `scripts/merge-master.sh <clone>`.

{#where-body}

## The change {#build}

- The 15 `kind: deny` units: `.claude/triggers/{add-all-shared-tree,deploy-from-master,
  deploy-tree-edit,deploy-venv-editable,dev-rmx-live-store,no-store-export,push-from-deploy,
  release-branch-commit,subagent-store-write,version-edit}.md`,
  `src/refmatrix/templates/practices/tdd/triggers/{commit-before-mutation,no-skipped-groups,
  test-output-to-file}.md`, `src/refmatrix/templates/triggers/{find-from-root,hub-start}.md`.
  Each becomes `kind: ask`; binds, fixtures and reasons are unchanged (an `ask` unit also needs
  its "instead" clause, which a deny has). Add one comment line per unit naming L351 and the
  promotion rule. Gates (`lead-writes-src` and I1.d's) are not touched.
- Regenerate the compiled artifacts the way the repo does (`merge-master.sh` / the dev
  interpreter's `install-hooks --apply` in the clone only), never by hand.
- Tests: extend the existing ones. Every place that pins these units' outcome as `deny` (the
  generated PreToolUse command's `permissionDecision`, the ledger row's `denied`, the fixture
  runner's expectations, the replay classes) now pins `ask` / `asked`; quote each changed
  expectation's E line before and after (standing authority, L337). Add one entry-point case
  per directory (one local unit, one tdd-pack unit, one shipped unit) proving the hook returns
  `permissionDecision: ask` with the unit's reason, in the main session and in a subagent
  envelope. Report what a subagent's ask does if the tests can show it (L240's P2/P1b notes).
- Say in your notes whether `install-hooks --apply --instructions …` still emits the
  hand-written `enforce-test-to-file.sh` entry beside the `test-output-to-file` unit, and what it
  would take to drop it (report only; do not change `hooks.py`).

{#build-body}

## Rules and report {#rules}

- Read-only against every live store; lookups via
  `/Users/tholley/claude_tools/refmatrix/scripts/rmx-master` read verbs; never export
  `REFMATRIX_ROOT`; never search from `/`.
- Tests on a lane slot on committed shas: the mini first, at most 2 runs, never slot 7. Verify set:
  `tests/test_instruction_units.py`, `tests/test_instruction_dispatch.py`,
  `tests/test_hooks_reproducible.py`, `tests/test_repo_hooks_in_sync.py`, every other test file
  that names one of the 15 unit ids, and the nine repo guards. `./scripts/lint-gmd.sh` with
  `RMX_DEV_PYTHON` set: 0/0.
- Report as text by SendMessage to `team-lead`: head sha, verify tallies with log names, the
  changed expectations, the enforce-test-to-file answer, open items. Box: 60 minutes.

{#rules-body}
