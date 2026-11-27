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

## Row 5: plan-31 31.3, 31.4, 31.1, 31.6 (align-row5, at `6aae8a2a`) {#row-5}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#row-5]]

**Verdict: all four amend; none re-spec, nothing built since.** The files the four specs cite
(`ingest_gmd.py`, `sync.py`, `ingest.py`, `tools/gmd/*`, the parity script) have had no commits
since `f3a508f`, and no plan-32 merge or in-flight clone touches them. What changed is how they
run: the lean process (L165, L244), RED's mutation pass (L277 (2)), and the `devtree` tier (L192,
L197), which runs only in the dev tree. {#row-5-verdict}

| spec | verdict | main reasons |
|---|---|---|
| 31.3 ledger anchor guard | amend | baseline recount (18 ledger docs, 332 bullets); R4's ORCHESTRATION site moved; `#r6-bypass` meets two later stub writers (29.4a); AC-7 / AC-8 are `devtree`-tier; `#why-body` overstated (287 of 302 archive bullets already guarded by the register; the window's 30 are not) |
| 31.4 retire standing warnings | amend | bucket 3 is empty at base; R5's statement list is incomplete (`PROJECT_PROFILE.md:144`, `docs/gmd/PRIMER.md:35`, `MEMORY-RULES.md:92`); AC-1 belongs in the `devtree` file; risk 1 is false (the memory hook is silent on warnings); D9's edge now changes retrieval (bug-325) |
| 31.1 frontmatter type refusal | amend (small) | line moves only; the test file name fails `test_suite_discipline.py`; R4's child daemon goes through `register_spawn` |
| 31.6 one wikilink resolver | amend | a fourth `link_part_of` caller (`hook_writes.py:325`); bug-325's `SupersedeView` reads bound edges; Q40 is answered (L162); the test file name fails the same guard |

{#row-5-table}

The full anchor tables are in [[spec-alignment-2026-11-26-reports#row-5]]. {#row-5-pointer}

**The lead's rulings (L295):**
1. 31.3 and 31.4 are small, because they touch no `src/`: one agent writes the test and the fix.
   Their mutation rows stand (Q74 = a). 31.1 and 31.6 are large.
2. 31.1's R6 (bug-264, bug-206, AC-11, mutations 19-33) is built first, as its own merge, before
   R1-R5. bug-264 is live: it has dropped inbound edges on every edit of a synced GMD doc since
   2026-11-15.
3. Two bug rows are allocated: bug-343 (save-state's lint leg hands the agent every standing
   warning, 2,639 B on one save) and bug-344 (the impression register lacks D7's 15 ids).
4. I1.e's AC-9 replay of `gmd-lint` over 90 days names the wrapper it runs: each commit's own
   wrapper. Today's `--strict` wrapper would fail every earlier commit.
5. align-row5's amendments are adopted as written, the table rows marked "none" excepted:
   - the literal-stub exemption, with a planted stub case;
   - the behaviour-named test files;
   - the census rows;
   - the corrected `#risks-list`, `#census-table` and `#why-body`;
   - the cap on `anchors_removed`.

{#row-5-rulings}

**For the user:** 31.4 D9's forward edge; the second line of `MEMORY-RULES.md`; the write-time
signal for a memory that fails the strict gate (Q103-Q105). {#row-5-questions}

## Rows 6-8: plan-29 29.1, 29.5, 29.3, 29.2 (align-r6-8, at `f39f0742`) {#rows-6-8}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-6-8]]

align-r6-8 re-ran the specs' own census scripts and mypy on `f3709d2`. That run reproduced every
number in the specs, so the differences it found come from the tree, not the method. Since then:
- 1,319 commits;
- `src/` +15,009 / -2,321 lines, 76 modules;
- the click tree has 227 paths (`handoff` and `rules` added, `migrate-to-duckdb` gone);
- mypy under the gate config reports 843 errors (602 in the strict set);
- the registry has 339 rows in 11 columns.

{#rows-6-8-measured}

| spec | verdict | main reasons |
|---|---|---|
| 29.1 registry triage | amend | the checker's 8-cell rule is false of the 11-column registry (L272); `fixed-ancestor` / `fixed-git` overlap I1.e; R5 overlaps I1.f's packaged rule; R6 is two-thirds done (I1.a `23a02b35`) |
| 29.5 split giant modules | **re-spec** (already "rewrite at entry", L244) | ADR 0006 is unwritten; the map misses `handoff`, `rules` and 8 `Store` methods; the `legs_ms` prerequisite is superseded (L128); G5's route conflicts with L286; the test regroup L168 attached to it has no requirement |
| 29.3 converge shapes | amend | a-R5 was built differently by bug-318 (`4ae4ecef`); a-R6 contradicts `ptest.py`'s stdlib contract; slice f lost `migrate-to-duckdb`; two new test file names fail the guard; L244's edits were not applied |
| 29.2 mypy gate | amend | counts grew; the `Store._connect` cast went with S1; L244's AC-14 and test-strategy edits were not applied; a test file name fails the guard |

{#rows-6-8-table}

Every proposed 29.5 module is still under 3,000 lines when re-cut by the spec's own rule. The
largest is `session_cmds`, at 2,554 with `handoff`. `telemetry.py` is 174 lines under the ceiling,
and U1 and I1.c both edit it. {#rows-6-8-split}

**The lead's rulings (L296):**
1. 29.1: `scheduled → plan-of-plans#<row>` is a valid owner for an item that is a POP row with no
   spec file. Without it, those rows read `deferred` ("nobody owns it"), which is false.
2. 29.3 a-R5 is reduced to: adopt `run_git` at the six milestone spawns and surface their
   failures. bug-318's rule stands: the sha and label are read from git, never from a command's
   output. bug-233 closes on `4ae4ecef` if AC-a7's cases pass at master.
3. 29.3 a-R6: `scripts/ptest.py` and the lead tools (`pop-drift.py`, `utilization.py`) are
   allow-listed with a reason. The census requires an explicit `timeout` on their git spawns.
4. L244's pending edits are applied to 29.2 (AC-14, test strategy) and 29.3 (AC-c7, test
   strategy). Q74 = a covers 29.1's 26 checker mutations, as it does 31.3's and 31.4's.
5. POP row 7's parenthetical ("I1 work in flight in its window touches none of the four modules")
   is replaced with the `#groups` rule: no group-A branch is open across 29.5's window.
6. 29.1 and 29.2 against I1.e: there is one ancestor check and one commit gate. Whichever task
   lands second registers with the first. If I1.e's runner is merged when either starts, the gate
   is a check unit there, and `CLAUDE.md` gains no line.
7. 29.1 R5 against I1.f: the rule file is edited as it stands at base, with the M8 columns kept.
   The refmatrix grammar (tracks, plan ids) goes in the project layer, not the packaged template.
8. 29.5 at entry: ADR 0006 is written first. It takes ADR 0007 lines 876-878 as an input, and
   align-r6-8's `#r0` to `#ac-14` table is the rewrite's checklist.

{#rows-6-8-rulings}

**For the user:** how 29.5's G5 runs execute under L286, and who does the test regroup
(Q106-Q107). {#rows-6-8-questions}

## Rows 14-16: 31.5, 21.4 R4, 21.5 phase M, plan-24 (align-r14-16) {#rows-14-16}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-14-16]]

The dev store's capture since 2026-11-24 holds:
- 223 hook scan prompts in **2 sessions** (153 and 70), across three versions (0.85.0, 0.85.1,
  0.86.0);
- mode `names` on all of them;
- the composite delivered on 58 of the 223.

`.claude/rmx-hooks.json` is still at 0.85.0, so I1's window 1 has not happened. The window was
sized at 7 sessions a week. At about 75 prompts a day it fills by about 2026-11-29, short of the 6
sessions of 20+ prompts that D2 requires. {#rows-14-16-measured}

| spec | verdict | main reasons |
|---|---|---|
| 31.5 S0b-S3 | amend | the session count cannot be met (Q108); regimes are incomplete (bug-325, I1 windows, U1); `not_built` blocks are uncounted under L158's `names` default; recall's band waits for I1.h (L226); S0b's scorer does not exist and I1.h needs it; the transcripts it reads expire (Q110); U1's held-out items would score `uncovered` (Q109) |
| 21.4 R4 | amend | the text still places R4 at a post-mod window; R4 and its AC moved to I1.h (L226); 21.2 and 21.4 frontmatter say `pending` |
| 21.5 phase M | amend | R14's segment boundary is gone (since C1 a compaction writes no recall row); use the transcript's `compact_boundary`; segment with `shell_calls`; U1's `held_out` rows as a second control |
| plan-24 (row 16 input) | 24.6, 24.7, 24.8, 24.2a re-spec; 24.0, 24.2-24.5 amend; 24.1 aligned | nothing in plan-24 is built. The hooks plan-32 now generates, the dispatcher, ADR 0007's once-ledger and U1's capture each overtake a 24.x decision (the list is in the report) |

{#rows-14-16-table}

**The lead's rulings (L297):**
1. S0b's scorer (`scripts/score-injection-blocks.py` and its tests, no `src/`) is built now as
   its own small group-B task, ahead of row 14. ADR 0007 `#primer` and I1.h's PRIMER read both
   need it. POP `#groups` gains the meet point.
2. AC-0-17's reading is recorded: scan `capture_ms` p95 0.6 ms over the first 100 hook prompts,
   mode `names`. The window start stays at the 0.85.0 deploy.
3. 31.5's amendments are adopted as written:
   - regimes by `rmx_version` plus each install-window and rate instant;
   - `nx` counts dropped-with-text, with `avoidable_unverified` beside `A`;
   - recall's band is read on a window that opens at I1.h's install;
   - S2 re-reads its bands from the latest 400 prompts before release B;
   - `uncovered` splits into `primer_only` and `nowhere`;
   - Bash targets come from `shell_calls.calls`, and out-of-project paths are counted in no rate;
   - `compact_boundary` is named as the source;
   - L255's hashed fixtures;
   - each knob is a recorded flag;
   - the lead's read replaces S3's ch-bsd review;
   - I1.i's review re-reads an `insufficient` kind;
   - `#ac-2-0` is marked done (`655fad9f`).
4. 21.4 gains a header note: R4 and its AC move to I1.h (L226), and row 14 builds R1-R3. 21.2's
   and 21.4's frontmatter is set to the POP's `approved`.
5. 21.5 phase M's amendments are adopted as written:
   - the boundary is `compact_boundary`, cross-checked with the handoff ledger;
   - the prototype segments with `shell_calls`;
   - only `stage=delivered` is counted, with `held_out` as a second control;
   - the path stratum's precision is reported as the precision of U1's `informed` class;
   - L255's labels;
   - a block-kind split joined by `query_id`;
   - "queue item 7" becomes row 15.
6. Row 16: align-r14-16's stale list and its 2.1.332 re-probe list are the plan-24 revision's
   required inputs. The revision puts its own design choices to the user when it is written.
   align-r14-16's four leanings are recorded there, not asked now.

{#rows-14-16-rulings}

**For the user:** 31.5's window unit; when U1's rate is set; the transcript archive
(Q108-Q110). {#rows-14-16-questions}

## Rows 11-13: T2 memory, hook-side, T4 bounded writes (align-r11-13, at `34607998`) {#rows-11-13}

rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-11-13]]

**Every spec is still needed and nothing in them is built, but none dispatches as written.** Row
11's approved text on master predates the freshness revision. The held revision `spec-t2-fresh`
`3a4d4309` (L138) merges first, and it is itself behind on Q40 (L162), L286, ADR 0007 and M9 R3.
align-r11-13 read 26.5, 23.1 and bug-185 / 23.2 / 23.5 through three read-only sub-agents and
spot-checked 14 of their claims. {#rows-11-13-verdict}

| spec | verdict | main reasons |
|---|---|---|
| 26.5 (verb, bug-208, 213, 220, 202) | amend | the held revision merges first; C1 contradicts AC-8's check line; bug-202's premise is false today; R-220d has no failure surface on the hook-driven routes |
| 26.7 | amend | ADR 0007 `#memory-index` changes four of 19.3's rules; the cap and the shrink guard need an announced allowance; M9 R3's class lines |
| 26.6 R3 residual | aligned | |
| 26.8 | amend | Q40's one forced reingest is an AC; L286's gate; AC-8 overlaps I1.f's `memory-files` skill |
| 25.3 STM half | amend (small) | built on `shell_calls.calls` after the I1.c fold |
| 25.3 helix half | amend | the marker is per context and an unreadable one reads as its mtime (I1.b2, I1.b3) |
| 25.2 | amend; **R0 re-spec** | R0's first input set (the pilot's labels) no longer exists (L255) |
| bug-185 | **re-spec** | SQLite legs gone (S1); R10 and AC-11/14/15 are 31.6's (L136, L145); AC-4's baseline moved |
| 23.2 | amend | the wall-clock rule (29.4 `#r3-rule`); `recorded_daemon` through `register_spawn` |
| 23.1b / 23.1a | amend | SQLite clauses dead; the tick has a second drain; C2, L183 and L184 options |
| 23.1c (R11) | **re-spec** | C2 built most of R11 on a spool; L183 reverses R11.4 and R11.5; L184 adds a read side |
| 23.5 | amend | time clauses become ordering outcomes; R8's full suite (L286); the w1c rider against L183 |

{#rows-11-13-table}

**The lead's rulings:** L301 adopts align-r11-13's 20 lead-level items. The U1 helper-thread item
is L298 (3). {#rows-11-13-rulings}

**For the user:** Q111-Q120. These cover:
- 25.2 R0's first set;
- when `MEMORY.md`'s cap drops;
- the 26.5 split;
- bug-202's rows;
- 26.8 AC-8's one approval;
- bug-185's bar and its place in the queue;
- L183's reach;
- the absent daemon under L183;
- 23.5's w1c rider.

{#rows-11-13-questions}

## Answers {#answers}

The user answered one by one, on 2026-11-26:
- Q98 = a: keep D15's load ≤ 8.0 for the three timing runs, draining both lane groups for about an hour.
- Q99 = a: `ptest.sh --merge-gate` becomes a dev-tree step in ORCHESTRATION `#task` step 6.
- Q100 = a: keep 31.2 R9, with I1.d's `live-surgery` as the guard and a pre-deploy check for scheduled `vacuum`.
- **Q101 = b, against the lead's recommendation:** the 30.2 R5 / 30.4 R6 warning prints on every prompt while its condition lasts.
- Q102 = a: the verify set on the branch, and the release gate's full suite as the AC's run.

- Q103-Q110 = a, all as recommended (the user, 2026-11-26, one by one): D9's `supersedes` edge,
  announced; `MEMORY-RULES.md:92` rewritten with D10's line; the memory hook unchanged, with I1.f's
  `#write` clause; G5 as four full suites plus bisect; the test regroup as its own step after 29.5;
  31.5's window counted in context segments; U1's rate set when 31.5's window closes; the transcript
  archive started now.
- **Transcript archive, announced and started 2026-11-26** (Q110, L53, 21.5 `#r14-archive`):
  `/Volumes/littlebig/refmatrix-measurement-archive/transcripts/` (0700, never committed), filled by
  `scripts/archive-transcripts.sh`. The first copy holds 405 refmatrix, 223 cliquedb and 60 rmxtest1-3
  transcripts. A user-level PostCompact hook (`~/.claude/hooks/archive-transcripts-hook.sh`) re-runs
  it after every compaction, silent on success.

- Q111-Q120 = a, all as recommended (the user, 2026-11-26/27, one by one). Q111 carries the
  user's note "depending on the result, we may still re-label a new set". Its premise changed on
  2026-11-27: the pilot's labels were recovered
  ([[measurement-task-21.5-r12-pilot-2026-11-13#recovered]]), so R0's original first set exists
  again beside U1's classes.

{#answers-body}
