---
gmd: "0.1"
id: impl-curate-351
title: "curate-351: plan-35's 35.1 (state cells trimmed to current state) and 35.2 (rules 1-2 in the instructions)"
tags: [implementation-summary, change, bookkeeping, plan-35]
metadata:
  node_type: implementation-summary
  date: 2026-12-06
---

# curate-351 {#root}

rel: implements -> [[agent-brief-curate-351]]
rel: implements -> [[plan-35-lean-bookkeeping#tasks]]

kind: change

Commits on `curate-351` (base `46d134e5`): `523005d0` (35.1, with the POP's two rule
paragraphs), `f1cf56df` (35.2, the templates). {#commits}

## Byte counts {#bytes}

| file | before | after |
|---|---|---|
| `workflow/plan-of-plans.md` | 61,130 | 53,775 |
| `handoff.md` | 5,082 | 3,393 |
| `workflow/releases.md` | 14,795 | 13,788 |
| `src/refmatrix/templates/commands/save-state.md` | 6,301 | 6,731 |
| `src/refmatrix/templates/commands/ch-handoff.md` | 2,211 | 2,663 |
| `.claude/commands/ch-handoff.md` | 2,251 | 2,703 |

{#bytes-table}

The queue table's state cells are now 82-351 characters, except rows 6 (526) and 6c (525): each
keeps rollback or cleanup backup paths still needed, which the brief says not to drop. The POP
stays above plan-35's 15 KB target: the rest is prose sections (freeze, post-mod, queue notes,
queue-stale), not state cells, and 35.3's generated views are what take it under. {#bytes-notes}

## What changed {#changed}

- **POP.** The queue table's state cells for rows 1, 1q, 1o, 3, 6, 6c and 35 hold where each
  item stands, its next step and that step's refs. The plans table's rows 8, 13, 15, 24, 29 and 31
  lose their history (row 31's status cell is now the value `approved`). History paragraphs
  shortened to current state or a link: `#queue-state`, `#queue-quiet-lead`, the
  `#queue-releases` pointer, the bug-groups lead, `#freeze-specs`'s stale "31.1-31.6 unbuilt"
  clause, the status lifecycle's 2026-11-24 window note, the `#p-notes` flag (resolved). Bug
  groups: bug-398 (fixed) out of group E, row M's fixed ids out, rows N (bug-479 fixed) and the
  scan-prompt switch (shipped in 0.91.0) deleted. The pending-status row for plan-24 (done)
  deleted. Two new paragraphs after `#evidence`: `#rule-current-state` and `#rule-one-home`.
- **`handoff.md`.** The goal block's Position bullet and the `#position` paragraph link to POP
  rows 6 and 6c and [[release-plan#queue-releases]]; Resume step 2 (stale: full-0920 and the
  0.92.0 deploy) became "take each row's Next"; the session-record bullet points at the ledger and
  [[release-plan#proposed-1-0]]. The running-agent row keeps every field save-state step 3a asks.
- **`releases.md`.** 0.93.0, 0.94.0 and row 7's state cells link to their POP rows. 0.93.0's
  deploy steps (`~/.claude/hooks` left by 24.8's project-only render, `/mcp` reconnect, the lost
  `claude/channel` pushes) moved there from the handoff, their one home.
- **Templates (35.2).** `save-state.md` 1.1.0 → 1.2.0: rules 1-2 as two paragraphs in step 1a;
  step 3a's "current position" is a link to each index row, not a copy. `ch-handoff.md` 1.0.0 →
  1.1.0: the same two rules in step 3. `scripts/template-versions.py --append` wrote their
  VERSIONS rows; the check passes (66 files). {#changed-list}

## Readers and how each parse was kept {#readers}

- **`scripts/pop-drift.py`** reads the whole POP text for each agent clone head's 7-12 char sha
  prefix. Run before and after on this clone: the same 24 "POP behind" lines. The trim first
  dropped green-248's head `bc4ac780` (a 25th line), so row 6 keeps it beside 24.8's merge sha.
  In-flight refs kept: green-586's brief `3227f024`, base `45893e6f`, spec `008a3219`.
- **`checks.py`** (`pop-in-commit`) checks only that the POP is in a commit that changes a plan
  status; the path is unchanged.
- **`handoff.py`** runs `pop-drift` as a recall check (above); it does not parse the POP itself.
- **`brief.py`** matches the node name `plan-of-plans` in a regex; no table read.
- **`context.py`** names `[[plan-of-plans#queue]]` in a docstring only.
- The queue table keeps its five columns, its row ids and their order; no anchor was removed.
  {#readers-list}

## Tests and lint {#tests}

`./scripts/lint-gmd.sh` (with `RMX_DEV_PYTHON` set to the dev tree's `.venv-eval` interpreter, as
a clone needs): exit 0, 0 errors, 0 warnings, parity 0 divergent. The lane: the mini was
unreachable ("DID NOT RUN", exit 3), so `scripts/lane-local.sh` at `f1cf56df` (slot rmxtest5):
`tests/test_repo_hooks_in_sync.py`, `tests/test_install_commands_user_level.py`,
`tests/test_instruction_checks.py`, `test_hooks.py::test_template_versions`,
`test_save_state.py::test_save_state_templates_never_install_the_dev_tree_into_deploy`,
`test_compaction_handoff.py::test_the_nudge_says_no_commit_no_deploy_and_the_template_says_how`:
**168 passed, 1 skipped, 1 xfailed** (`workflow/review-output/curate-351.log`). The xfail is
`test_instruction_checks.py`'s strict bug-399; the skip is `test_repo_hooks_in_sync.py`'s
`rmx-hooks.json` skipif. No test reads the real POP, `handoff.md` or `releases.md`. {#tests-body}

## Steps left for the lead {#lead-steps}

- The user-level copy `~/.claude/commands/save-state.md` is installed by
  `rmx install-hooks --apply` after the deploy that carries 1.2.0; this repo has no project copy.
- POP row 35 says "built on branch `curate-351`": overwrite it at the merge.
  {#lead-steps-list}

## Cut, and unsure {#unsure}

- Row 1q: arch-1q's first spec sha `d17d9ccb`, Q210, Q211 and the manual refresh's split (warm 8,
  semantic 13, ingest 33 min; the 54 min total is kept).
- Row 1o: plan-33's findings (catalog 1,951 vs 270 MiB, the checkpoint measure's numbers,
  backups pruned under L453, STM rings kept under L454). They are in the two measurement files
  the row names and in L449-L455.
- Row 6: 0.92.0's gate and fix-round history; L452's backup is kept only as a rollback path.
- Row 6c: the per-leak counts of what was cleaned (211 rows, 4,739 rows, 645 concepts) and the
  L516 ruling's text; the audit doc and L516 hold them.
- Releases row 7: "one slice per track at a time (L499)" (L499 and plan-34 hold it).
- Bug groups: the 143 count (stale; 6b's triage recounts). Rows N and the scan-prompt switch were
  deleted rather than moved to [[pop-finished]]: the POP's own rule asks for the move; under
  plan-35 rule 1, git holds them. Restore them through `finished/work.md` if the lead prefers.
- Not trimmed, and stale: the bug-groups ids beyond 398 and 479 (6b's triage), the freeze and
  post-mod sections, `#queue-notes` (e.g. "no task touching `cli.py` during step 7"). These are
  prose sections, not state cells. {#unsure-list}
