---
gmd: "0.1"
id: spec-alignment-2026-11-26
title: "Spec alignment, POP rows 4-16 (2026-11-26): are the approved specs still true of master?"
tags: [measurement, spec-freshness, alignment, plan-29, plan-31, t0]
metadata:
  node_type: measurement
  created: 2026-11-26
---

# Spec alignment, rows 4-16 {#root}

rel: derives-from -> [[agent-brief-align-premod-specs]]
rel: evidence-for -> [[plan-of-plans#queue]]

The user, 2026-11-26: "those specs have sat for a while, we should validate they are still
aligned", then "follow that up with 6-16". Six read-only ch-alignment agents on Fable checked each
spec against `master`. The lead persists their reports here as they arrive, rules on what
belongs to the lead, and then writes the amendments into the specs. {#purpose}

## Row 4: T0.7 + 29.4d (align-row4, at `6aae8a2a`) {#row-4}

**Verdict: amend, both specs. No re-spec.** {#row-4-verdict}

- **Which rule holds for plan-15's gate: L286, with ORCHESTRATION `#full-suite`.**
  - CLAUDE.md `#test-discipline` rule 9's clause "and for the release gate's full suite" is stale
    (`e370c61d`, 2026-11-15, untouched by `ebf9754e`).
  - The same clause is in census row R059 (`instruction-census-2026-11-24.md:95`), which I1.d's
    `lane-verify` carries.
  - T0.9 `#lanes` (L171) already splits the gate into the slot run plus `devtree` in the dev tree.
  - A slot run checks out the exact sha in a fresh worktree as another user, which is plan-15's
    own guard: plan-15 reopened because the suite rewrote the checkout.
- **L286's literal command cannot meet R7.4.** `lane-local.sh` runs plain pytest and copies back
  one log (`:87`, `:96`). The runner's run directory is written inside the worktree
  (`ptest.py:519`) and is removed with it (`:90`). The five real-home `devtree` files fail in a
  slot (bug-297, 13 failures at the 0.87.0 baseline).
- **R7.4 becomes two legs at one sha:**
  - **leg S** on `rmxtest7`: `scripts/ptest.sh --tier all` (unit, daemon and timing tiers), with
    the runner printing `tier devtree: NOT RUN here`;
  - **leg D** in the main tree under the `lockf` lane: `--tier devtree`, then
    `test_search_hooks.py` and `test_brief_real_daemon.py`.
- **Preconditions:**
  - The clean tree, HEAD unmoved, the lead told and no branch switch bind leg D only.
  - Leg S records the slot worktree's `git status --porcelain` at its end, before the worktree is
    removed, or the run is void.
  - Hooks in sync binds leg D, and its generator list gains `instructions.py`.
  - Deployed and master differ by 47 files, `hooks.py` +621 lines and `instructions.py` +2,146
    among them. So row 4's sha is the first one after a deploy and install window with no
    generator diff.
- **Already done before the spec was written, by `536e8240` (2026-10-07), an ancestor of both
  shas the R0 read at:** R7.1's two tests (`test_rerank_budget_real_clients.py:1073`, `:1108`),
  R7.3's registry rows (bug-095 names `4fb5000`; `_FakePrivate` graduated), and R7.2's reworded
  warning (`daemon.py:5177`, unpinned). What remains:
  - the L6/L1 mutation record;
  - one wording test for R7.2.
- **Stale text in the specs:**
  - The L244 edits to T0 R0.8, R7.7, `#done` and 29.4 R10 were never applied.
  - 29.4 `#r8`'s CLAUDE.md and profile edits belong to I1.d's `lane-verify` (ADR 0007
    `#always-on`).
  - `#r8`'s "29.1 has already replaced…" is false: 29.1 is pending.
  - `#r9`'s lane-setup premise is stale (L275, L286).
  - `#r10`'s single release point was overtaken by 0.85.0 (L201) and L270.
  - Plan-6 is already closed (`9848fb4a`).

{#row-4-findings}

**The lead's rulings on align-row4's scope items:**
1. 29.4d builds the `FULL` runner mode. `lane-local.sh` runs `scripts/ptest.sh`, copies the run
   directory back, and records the worktree's `git status`. Waiting for T0.9 (d) was the
   alternative.
2. One run serves R7.4's leg S, R7.5's runner half and the first timing run.
3. R7.2 gets the wording test with no `daemon.py` edit, so T0.7 changes no `src/`.
4. Row 4's sha is the first `master` sha after a deploy and install window with no generator
   diff.
5. The POP's "closes plans 6, 7, 8 and 15" drops plan-6.

{#row-4-rulings}

**For the user (Q ids at the end of the full record):** whether to keep D15's load band (≤ 8.0,
drain both lane groups for about an hour for the three timing runs), and whether `ptest.sh
--merge-gate` joins the merge procedure. {#row-4-questions}

## Rows 9-10: 31.2 and plan-30 (align-r9-10, at `9e6204f9`) {#rows-9-10}

**Verdicts: amend; no re-spec. Nothing in either row has been built, and every requirement is
still needed.**

| spec | verdict | main reason |
|---|---|---|
| 31.2 | amend | Q38 = a (L162) is not written in; bug-302 added purge callers; the test file name breaks `#test-discipline` rule 1 |
| plan-30 | amend | `#order` and `#t6` lack G22 and G30; `#t6` orders a bsd round on the 30.6 spec |
| 30.0 | aligned | every cited site holds |
| 30.1 | amend (one line) | AC-7 orders a full suite on the branch |
| 30.2 | amend | R1's SQLite leg is dead (S1); R5's warning line has no block kind in 31.5's capture |
| 30.3 | aligned | |
| 30.4 | amend | R6's warning line (block kind, repeated per prompt); three private read-store sites, not two; daemon fixtures against T0.9 (c); release C is a regime mark for 31.5 and U1 |
| 30.5 | amend (minor) | S1 removed two of R0's `len()` sites and `tests/test_duckdb_migrate.py` |

{#rows-9-10-verdict}

Specific amendments:
- **31.2:**
  - Strike reading (b) and "Open with the user: Q38". R7, AC-7 and AC-9 stand for (a).
  - Add bug-302's purge routes (`forget_memory` and `bulk_forget_memories` through
    `_purge_memory_blocks`, and `purge_orphan_gmd_blocks`) to the callers table and AC-5.
  - Name `_purge_paths` as vacuum step 2's site.
  - The probe now lives on branch `spec-29-7-learned-rekey`; its clone is gone.
  - AC-11 gains a planted must-fail case. AC-7 says how the delete is made to fail without
    patching the function under test.
  - The test file is named for the behaviour, extending `test_grep_learning_replay.py`,
    `test_untrack.py` and `test_purge_path_batched_lance.py`.
- **Line cites** throughout moved, and they re-read after 29.5. No amendment.
- **G30's `#done`:** L244's edit (the lead's read replaces the bsd round, Q75) never landed.

{#rows-9-10-findings}

**The lead's rulings:**
1. The specs' in-process spies and faults stand under `#test-discipline` rule 4. Each acts on a
   collaborator, is in the mock registry, and none patches the function under test. They are
   30.0 R3's `_adj_log_size`, 30.5 AC-2's `BitMap64` counter, 30.2 AC-5 and AC-6, and 30.4's
   `os.replace` fault and connection counter.
2. 30.4 does not wait on T0.9 (c). It adds its held-writer and full-pool fixtures to the kit's
   file (`tests/daemons.py`), so T0.9 (c) adopts them.
3. Release C is a regime mark for 31.5's capture and for U1. It changes the rerank path.

{#rows-9-10-rulings}

**For the user:**
1. 31.2 R9: after deploy, any `rmx vacuum` runs D14's re-attach and delete. Recommended: keep it,
   name I1.d's `live-surgery` unit as the guard, and check before deploy that no store schedules
   `vacuum`.
2. The 30.2 R5 / 30.4 R6 warning prints on every prompt. Recommended: once per context per reason,
   through I1.b2's once ledger, and counted on every `query.log` row.
3. The full-suite ACs in 30.1, 30.2 and 30.5. Recommended: as Q73 ruled, the verify set on the
   branch, and the release gate's full suite on merged master as the AC's run.

{#rows-9-10-questions}

## Answers {#answers}

The user answered one by one, on 2026-11-26:
- Q98 = a: keep D15's load ≤ 8.0 for the three timing runs, draining both lane groups for about an hour.
- Q99 = a: `ptest.sh --merge-gate` becomes a dev-tree step in ORCHESTRATION `#task` step 6.
- Q100 = a: keep 31.2 R9, with I1.d's `live-surgery` as the guard and a pre-deploy check for scheduled `vacuum`.
- **Q101 = b, against the lead's recommendation:** the 30.2 R5 / 30.4 R6 warning prints on every prompt while its condition lasts.
- Q102 = a: the verify set on the branch, and the release gate's full suite as the AC's run.

{#answers-body}
