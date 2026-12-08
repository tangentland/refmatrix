---
gmd: "0.1"
id: finished-work
title: "Finished: plans, tasks, queue rows and bug fixes"
tags: [workflow, planning, pop, history, finished]
metadata:
  node_type: ledger
  created: 2026-11-26
---

# Finished: plans, tasks, queue rows and bug fixes {#root}

rel: part-of -> [[pop-finished]]

Plans, tasks, queue rows, bug fixes and pending-status rows that finished, moved whole from [[plan-of-plans]]. Append-only history, not state: nothing here decides what is next. Split out of [[pop-finished]] on 2026-11-26 (the user, 2026-11-26: "we need a similar organization applied to the pop-finished.md - its too cluttered. Put the \"finished\" docs in a finished folder"); each entry is unedited apart from its heading level. {#lead}

## Plans finished: rows removed from `#plans` {#plans-finished-2026-11-15}

Plans 1, 4, 5, 12 and 14 were `completed`; plan 11 was `superseded`. Plans 3 and 9 were closed by
the user's D-Q6 on 2026-11-13 ([[plan-review-2026-11-13#d-q6]]): 3.7 merged `91ddbe0` and
released in 0.81.0, and 21.1's summary records plan-9's riders. Their rows still read
`in-progress` and are kept as they stood.

| # | Plan | Status | Tasks specced? | File | Depends on |
|---|------|--------|----------------|------|------------|
| 1 | plan-1-deploy-runtime | completed | yes (3) | `workflow/finished/plans/plan-1-deploy-runtime.md` | — |
| 3 | plan-3-verbs-parity | in-progress (3.1-3.3 completed: 82bbc2b, merged 8ba4799; tasks 3.4-3.6 built (W1-b) and released in 0.80.1; ch-bsd r12 at b18d7e8 MEH-only (0B/0S/3M: #m-1/#m-2 registered as deferrals riding 3.7, #m-3 = 3.7 itself); task 3.7 verb-it backlog = W2-d; plan-3 closes with 3.7 per AC-G4) | yes (7) | `workflow/finished/plans/plan-3-verbs-parity.md` | plan 2 (deploy path) |
| 4 | plan-4-daemon-resilience | completed (W1-a: task 4.5 r4 remedy + task 4.6 r5 remedy and r6 amendment; ch-bsd r7 at 10d45e1 0 blocking, 1 MEH registered; todo G9 closed; released in 0.80.0) | yes (4) | `workflow/finished/plans/plan-4-daemon-resilience.md` | — |
| 5 | plan-5-memory-bridge-complete | completed | yes (3) | `workflow/finished/plans/plan-5-memory-bridge-complete.md` | — |
| 9 | plan-9-context-cost-telemetry | in-progress (built; ch-bsd r5 at e0b7df6: paperwork only — 9.2/9.3 summaries written in W1-d; r5 #m-11 and #s-5 ride 21.1's close-out = W1-c) | yes (3) | `workflow/finished/plans/plan-9-context-cost-telemetry.md` | — |
| 11 | plan-11-helix-phase2-versioned-graph | superseded (user 2026-10-07: "helix's design supersedes plan 11's" — ADR-0004's helix half replaces the prolly store; never built) |
| 12 | plan-12-open-bug-remediation | completed (@ch-bsd CLEAN; deployed 0.72.0; bug-025 acceptance 20/20 reranked) | yes (6) | `workflow/finished/plans/plan-12-open-bug-remediation.md` | — |
| 14 | plan-14-grep-learning-measurement | completed (plan review C10: re-measure lives in task 16.4) | yes (4) | `workflow/finished/plans/plan-14-grep-learning-measurement.md` | — |
{#plans-finished-table}

## Finished work the POP never recorded (compiled 2026-11-15) {#finished-compiled-2026-11-15}

Compiled from `git log master` and rulings L1-L126, not removed text: the tasks of live plans,
and the standalone tasks and releases, that finished between 2026-11-09 and 2026-11-15. Each sha
is an ancestor of `master`.

| item | finished | evidence |
|---|---|---|
| task 3.7, the verb-it backlog | merged, released 0.81.0 | `91ddbe0`, `021f3af` |
| bug-178, one bulk-write helper | merged, released 0.81.1 | `76ec748` |
| bug-179, lint and ingester agree on anchors | merged, released 0.81.2 | `aea4098` |
| 26.0 ADR-0005; 26.1; 26.2; 26.3; 26.4 | merged | `61b3bde`; `9b2c4ac` + `25af9ca`; `05164ce` + `078c951`; `fdc6359`; `0c74872` |
| 26.6 compile subject hygiene, less its R3 residual | merged | `8a867bc` |
| bug-195, the cut-hook repair | merged | `102524d` |
| release 0.82.0 | plan-26's 26.1-26.3 and 26.6; bug-195, 197-200; user-level `/save-state` and `/recall-state` | `9432b83` |
| 21.1's AC-6 fixture | merged | `69ecb21` |
| 25.1, the recall-hook byte budget (it realizes 19.1 and 19.5 R1; closes bug-164 and bug-181) | merged | `d44e359`, `d1be40a` |
| bug-212, worktree hooks and the tracked-catalog guard | merged | `cc061f4` |
| bug-216, GMD rule docs in the graph, with bug-227 | merged | `7aed8df` |
| bug-225, the handoff trunk from `origin/HEAD` | merged | `3e37fb3` |
| release 0.83.0 | deployed fleet-wide (L77) | `af83867` |
| bug-241 and bug-240, with L112 and L114; the scan-prompt order, 9.5k budget and STM gate (L120) | merged | `b11e5e5`, `62cafc9` |
| release 0.84.0 (it replaced the undeployed 0.83.1, L119) | released, deployed; the live AC-6 recount is 0 | `cab0a7d`, `fb6e339`, `4c6a0c6` |
| `.venv-eval` duckdb 1.5.3 (store review D5) | done; the venv imports 1.5.3 | L106 |
| plan-29's specs; plan-30's specs | merged, approved | `33d85bb` + `d227cc6`, `b12724d`; `df75516` |
| 29.4 stage 0, the serial durations run | merged | `3b930e4`; L121 |
| the T0 spec with its 29.4 fold | merged | `0e55687`; L122, L123 |
| 29.4 stage 1, T0.1': the skip gate and the one memdir resolver (bug-215 R1.5, bug-155's residual, bug-254) | merged | `a0c7560`; L124, L126 |
| 29.4 stage 2: T0.8 (bug-196) ∥ T0.2 (reaper, sandbox roots, bug-170/168/127/229, bug-253's helper, bug-267/274) ∥ T0.3 + 29.4c (bug-269, 272, 278 by L180's per-call client, 190, 228, 231; the wall-clock census) | merged, for R1, not deployed; T0.3's merged-master verify on the mini 2865 passed, 1 failed (bug-281, mini-only) | `e997154`, `b0d5eabf`, `c42a2b04`; L169, L177, L180, L181 |
| 29.4 stage 3: T0.4 (plan-6's gate) → T0.5 (plan-8's gate; brief verb-first, `parse_gmd` deleted, unplaced rows counted over the brief's own corpus) | merged, for R1, not deployed (T0.5 changes `rmx_memory`: deploy + `/mcp` reconnect at R1); T0.5 merged-master verify 1486 passed, 2 = bug-282; plan-6 closed; plan-8 closes when T0.7 lands R5.6 | `21728dac`, `a22cdaa2`; L186, L188, L189 |
| S1: drop the SQLite catalog backend; a legacy `catalog.db` is refused with one line (CLI, verb/MCP, `Store`) | merged, for R1, not store-changing (D1 = b; the held pass-module lines are 29.2 AC-30's); merged-master full suite 5343 passed, 17 = known env rows (bug-281, -282, -297, -298) | `72b07b6d`; L182, L187, L190, L191 |
| the six frozen spec branches | merged as they stand | `3be7676`, `327703d`, `e2010bd`, `b1be2e4`, `0a40f4b`, `88c2900` |
| task 29.7, the learned-row re-key | dropped (L115); branch `spec-29-7-learned-rekey` at `a63d120` stays unmerged | L115 |
| 25.4 and 25.5 | closed as superseded by 16.5 | L32, L42 |
{#finished-compiled-table}

## Pending-status rows applied by the bookkeeping pass (2026-11-15) {#pending-status-applied-2026-11-15}

Rows of the POP's `#pending-status` table whose edit is made (branch `bookkeeping-1115`), as they
stood. Two more rows were applied in part and stay in the POP for the part that is left: plan-31's
wording (its status waits for its spec merge), and the decision-row citations (eleven files cite
their row; plan-24's and 26.5's wait).

| file | edit | evidence |
|---|---|---|
| `plan-3-verbs-parity.md`; `task-3.7-verb-it-backlog.md` | `status: in-progress` → `completed` | D-Q6; `91ddbe0` |
| `plan-9-context-cost-telemetry.md` | `status: in-progress` → `completed` | D-Q6 |
| `task-25.1-recall-hook-byte-budget.md` | `status: pending` → `completed` | `d44e359`, `d1be40a`; 0.83.0 `af83867` |
| `task-26.1-…`, `task-26.4-…` | `status: pending` → `completed` | `9b2c4ac` + `25af9ca`; `0c74872` |
| `task-19.1-pack-recall-under-budget.md` | `status: pending` → `completed` (its own text: "nothing left to build here") | L14; `d44e359` |
| `plan-21-…`, `plan-25-…`, `plan-26-…`, `plan-29-…` | `status: approved` → `in-progress`; plan-21's body "Drafting" and plan-25's "not started" removed | `535231e`; `d44e359`; `9432b83`; `3b930e4` |
| `task-29.4-suite-health.md`; `task-t0-suite-trust-sweep.md` | `status` → `in-progress`; plan-29 `#decisions-next` "Next: 29.1" → "Next: 29.4 stage 2" | `3b930e4`, `a0c7560`; L118 |
| `task-bug178-…`, `task-bug179-…`, `task-bug195-…`, `task-bug216-rule-docs-in-graph.md` | `status: approved` → `completed` | `76ec748`, `aea4098`, `102524d`, `7aed8df` |
| `task-bug216-rule-docs-in-graph.md` | add the order edge to bug-185 and L50's wording, owed at the bug-216 merge | L57 M6, L62 M4 |
| `task-bug218-…`, `task-dq1-…` | body "Status: Drafting" → "Approved" (frontmatter already says so); the dq1 spec's queue slot: after plan-30 release C | L69, L74, L128 |
| `task-7.4-plan-7-longmemeval.md` | status note "dense blocked on bug-030" → "the dense re-run is T0.6" | bug-030 fixed 2026-09-16 |
| `task-compaction-as-handoff.md`, `task-agent-start-context.md`, `task-linked-readonly-store.md` | "queued right after 0.83.0" → "post-mod" | Q28 = a; L128 |
| `task-10.2-…`, `task-10.4-…`, `task-10.5-…`, `task-10.6-…` | header line: post-mod with 25.1b | L128 |
{#pending-status-applied-table}

## Pending status applied by the lead (2026-11-15) {#pending-status-lead-2026-11-15}

| file | edit | evidence | why it stayed |
|---|---|---|---|
| `.claude/PROJECT_PROFILE.md` `#corpus` | "unverified until a Claude Code restart" → verified: spawned agents are offered the read-only MCP tools | **stays:** an agent-instruction file that `CLAUDE.md` imports; left for the lead or the user to edit, not a subagent | [[plan-review-fable-2026-11-14-queue#st-3]] |
{#pending-status-lead-2026-11-15-table}

Applied: `.claude/PROJECT_PROFILE.md` `#corpus` now states the read-only MCP tools are offered to spawned agents (verified 2026-11-14, L85).

## Withdrawn queue note (R1.1 contingency, L140) {#r1-1-withdrawn}

**Contingent:** if 31.5's live cost check (AC-0.17) fails after R1, the cheaper capture path ships as **R1.1**, a major (it changes a hook's output), before R2 opens. {#r1-1-withdrawn-body}

## Plan finished: plan-6 (2026-11-18) {#plan-6-finished-2026-11-18}

Plan-6 closed with T0.4 (merged `21728dac`, follow-up `c073a9e3`): bsd-t04 r1 DIRTY 1B/2S/2M → L186 fold → confirm-lite GO ([[bsd-t04-r1-5eae7916]]), per [[task-t0-suite-trust-sweep#ac-4-close]]; the two pass-module lines stay allow-listed, owned by [[task-29.2-mypy-gate#ac-29]] (L122). The row as it stood:

| # | plan | status | what remains | where | evidence |
|---|---|---|---|---|---|
| 6 | [[plan-6-deferrals-docs-benchmark]] | in-progress | Tasks built. Closes when T0.4 lands (the ch-bsd r1 remedy), with two named, self-expiring exceptions | step 2 | D-Q6, L122; [[task-t0-suite-trust-sweep#t0-4]] |

## Queue rows finished on 2026-11-19, as they stood {#queue-finished-2026-11-19}

| 2 | **29.4 stage 3:** T0.4 (plan-6's gate) → T0.5 (plan-8's gate; it changes an MCP tool, so `/mcp` reconnect at its release) | T | — (stage 2 merged `c42a2b04`) | none | **T0.4 merged `21728dac`** (+ `c073a9e3`): bsd-t04 r1 DIRTY 1B/2S/2M ([[bsd-t04-r1-5eae7916]]) → L186 fold → confirm-lite GO; red-t04's independent src mutations 7/7 killed; full verify at `5eae7916` (src unchanged to the tip) 4456 passed, 3 failed = bug-281/282 mini-only (same E lines); merged-master focused verify 363 passed, 1 failed = bug-292 (31.5's /tmp roots, pre-existing on master; fix with red-t04); plan-6 closes on this round (#ac-4-close, the two L122 pass-module lines accepted). **T0.5 RED done `f3443130`** (red-t05; tests only, existing files extended; R0 holds; verify 7 failed = the 7 RED tests, 628 passed; C1-C4 and M7 each red; lead accepted its 4 spec deviations: a `compiled` fixture on top of `store`, the dead-export guard in `test_brief_detectors.py` over every module-level function, AC-5.4 through `test_brief_surfaces` + the CLI_ACTION_INVOKE row, the CLI's RED = the verb-parity row); **GREEN done `95935905`** (green-t05; src `brief.py` −`parse_gmd`/`_parse_evidence`/2 regexes, `verbs.memory(compile=)` with a 600 s single-attempt budget when compiling, `_op_memory_brief` builds the plan in its `_derive` closure on a private snapshot, CLI `--compile` a pass-through; MCP from the verb schema; no test changed): the 7 RED tests green, verify 1044 passed, 2 failed = bug-282 (mini-only; local 62 passed); plan+compile refused by the verb (`VerbArgsError`) and by the op (`ValueError`); release needs a deploy + `/mcp` reconnect (AC-5.5); **RED post-GREEN `61b0666c`** (red-t05): 4 tests in `test_brief_real_daemon.py` (refusal through verb, MCP and the op on a real daemon; compile budget 10 s < t ≤ 600 s, retries 0, via `record_transport`); independent src mutations G1-G8: 8 of 9 killed (G3 split a/b), **G7 survived** (`private=True` dropped: only lock contention is observable; a kill needs a new in-process double; lead accepts it as a documented survivor pending bsd); verify 1165 passed, 2 failed = bug-282 (mini-only); **bsd-t05 r1 DIRTY 1B/1S/4M** ([[bsd-t05-r1-61b0666c]]): b-1 a compiling brief drops unembedded memories with `skipped: 0` (verb/MCP newly reach it); s-1 G7 killable with the existing `_daemon()` real-mirror harness (lead's survivor acceptance withdrawn); m-1 `test_brief_surfaces`' `_read_with_fallback` fake shaped GREEN's split call; m-2 stale hint/comment; m-3 dead-export guard blind spots; m-4 `superseded-by` verb; plan-8 does not close on T0.5 alone (R5.6 is T0.7's edit) → **L188 fold: RED done `f97977b8`** (b-1 REDs through verb/CLI/MCP/caller plan + unit; P3 adopted, observer row 130, G7 now red; the three op tests graduated onto `_daemon()`, registry rows 75/76/78/79 retired; m-2 hint RED; m-3 guard walks methods and reached bindings, old guard fails the new plants; verify 8 failed = 6 RED-for-GREEN + 2 bug-282, 1175 passed); **GREEN fold done `3f9ce2a3`** (green-t05: `brief._plan_unembedded` counts each unplaced unembedded row once, in `compile_briefs` for any plan; the op deliberately does not add it again (lead accepted: it would double count); one `private=compiling` call; hint reworded; `supersedes` on the summary): the 6 fold REDs green, verify at `468885f7` 1793 passed, 2 failed = bug-282; **bsd-t05 confirm-lite NO-GO** ([[bsd-t05-confirm-3f9ce2a3]]): s-1 closed (G7 red on the adopted test); b-1 exact on fresh corpora but **b-1-r2**: after `--save` the next compiling brief counts its own saved brief rows as unembedded (18 vs 3), since `_plan_unembedded` reads the plan's corpus, not the brief's → **L189**: RED adds save-then-brief, GREEN counts by set difference over the brief's own rows and the op's plan excludes `brief.EXCLUDE_MTYPES`; bsd confirms C4 + MB1 only; **L189 RED done `8f574e20`** (after-save × 4 surfaces `18 == 3`; caller-plan unit cases: brief/* rows outside the corpus also surfaced as `singleton_unresolved`, a stale plan's missing row uncounted); **L189 GREEN done `521f32b6`** (`_plan_unplaced` counts the brief's own unplaced rows; `singleton` ignores in-store rows outside the corpus; the op plans with `exclude_mtypes=brief.EXCLUDE_MTYPES`; lead accepted the reason split `unembedded` = min(unplaced, candidates − embedded), rest `not_in_plan`, total exact): the 6 REDs green, verify 1187 passed, 2 failed = bug-282; out-of-corpus cluster members in `corroborated` on a caller plan logged as bug-295 (latent, not a blocker); bsd-t05 confirm-lite 2 **GO, CLEAN** ([[bsd-t05-confirm2-521f32b6]]: C4 = 3 through the op plan and a caller dry-run plan; MB1a/b killed; the op's exclusion unpinned, folded into bug-295). **T0.5 merged `a22cdaa2`**; merged-master verify (67 files: every brief/MCP/memory-verb test + the 5 guards) on the mini at `a22cdaa2`: 1486 passed, 2 failed = bug-282 (same `assert 0 == 2`), 0 leaks (`t05-merged-master-verify.log`). Plan-8's T0.5 part is CLEAN; plan-8 closes when T0.7 lands R5.6 (deferral rows 45/46). Release: `rmx_memory` gains `compile` → deploy + `/mcp` reconnect at R1. **S1 next** (S1 D1 = b) | L122: two self-expiring allow-list entries, removed by 29.2 R7; [[task-t0-suite-trust-sweep#t0-4]] |
| S1 | **Drop the SQLite catalog backend** (L182, Q52 = a): `SQLiteBackend`, the `catalog.db` autodetect and `RMX_BACKEND`, `migrate.py` and its command, every SQLite branch in `store.py` / `daemon.py` / `pagerank.py` / `ingest.py` / `vectors.py`, the SQLite-only tests; a legacy `catalog.db` is refused with one line; the hub bus stays on SQLite. Before 29.5, so `store.py` is smaller before the split | T | 2 (T0.4, which deletes `duckdb_view.py`) | none | admitted (L182); spec just in time; **spec merged** (arch-s1, Fable, `e4ebeba6`; [[task-s1-drop-sqlite-backend]], 135 lines): census at `a9ed8a93`: 31 backend branches (4 spelled `== "sqlite"`, 27 as `== / != "duckdb"`), `SQLiteBackend` itself 30 lines (the Q52 figure 326 was the lead's miscount: class to next class), store.py's 237-line SQLite `CATALOG_DDL`; **15 test files (196 functions) test features on SQLite only and are re-pointed to DuckDB, not deleted** (the main risk: never run on the production backend; > ~10 failures come back to the user before GREEN); **S1 D1 = (b)** (L187): pass modules byte-identical, `bulk_write` keeps `sqlite_sql` accepted and unused, the 7 lines allow-listed with owner 29.2 R7 deploy B; spec `approved` (`1fadfb61`); **RED dispatched** 2026-11-19 (red-s1, `/Volumes/littlebig/refmatrix-s1-red`, branch `task-s1-drop-sqlite-backend` at `1fadfb61`): re-census, node table first, `test_single_backend.py` (AC-1..AC-3), the 15 pinned files re-pointed to DuckDB (> ~10 failures come back to the lead); **RED done `6b4e7e1a`** (7 commits, src untouched): re-census (line moves only, no fate change; one new test-side site); node table: 48 deleted, 26 de-parametrized, 157 re-pointed, 8 keep with a SQLite leg dropped, collected 5392 → 5360 (checked as node-id sets); **re-pointed feature tests: 0 failures on DuckDB** (205 passed at base src, no bug rows); AC-1/AC-2/AC-3 RED (base opens the legacy file, crashes or spawns; AC-3 169 sites, all src/scripts/eval); lead accepted RED's spec points (L190); **GREEN done `be1c6b6c`** (green-s1: `refuse_legacy_catalog` / `LegacyCatalogError` in `Store.__init__`, the CLI group callback (mid-command refusals → one `Error:` line) and `mcp._resolve_root`; the backend, `migrate.py`, `CATALOG_DDL`, the `sqlite_sql=` sites and fragment-file arms deleted; pass modules and hook text byte-identical; RED's M2 backstop `89ffc465` and verb-parity S1 batch `68653aeb` cherry-picked): full-suite shards 1801/1530/2006 passed, every other failure = base (bug-282, -296, -297, -298); tip set 235 passed; **red-s1 mutations: 8 of 8 killed, none hangs** (M1 refusal returns → 16 failed; M2 Store backstop → 6; M3 slots ignored → AC-2 slot case; M4 CLI check → only RED's added `daemon start` entry catches it; M5 MCP check → 2; M6 cli.log on refusal → 10; M7 `sqlite_sql` used → 5 bug178/v2 pagerank tests; M8 owner-less allow entry → the fields test + census); RED verify at `be1c6b6c` 391 passed, 1 = bug-296 (base); **bsd-s1 r1 DIRTY 2B/1S/3M** ([[bsd-s1-r1-be1c6b6c]]): the refusal holds on every entry probed (13 hook commands, the launchd `daemon start` form, MCP with an explicit root), live-shaped open loses nothing; b-1 the kept fragment-file moves and new `_unread_fragment_dirs` have no test (RED had deleted their only tests; MX4/MX5 survive); b-2 D1=b's deferral had no 29.2 requirement (lead fixed: 29.2 `#r7-s1-sqlite` + AC-30); s-1 the moves are dead in effect on DuckDB → **L191 fold**: b-2 confirmed closed by bsd-s1 at `f7737a5e`; **RED done `59dfea5a`** (`test_the_repair_names_and_keeps_every_unread_file_layout_dir` cli|store × dry-run|applied, RED at `be1c6b6c`, kills MX4 on a simulated fix; m-1 entry pinned to two exact lines, the re-added arm now fails AC-3); **GREEN fold done `0d0655a0`** (both `_migrate_*` moves, `_fragment_path`, `_partition_fragments_dir`, `bitmaps_dir`, `fragments_dir` and the rename/merge/rebuild fragment arms deleted, each caller listed; `_unread_fragment_dirs` names `fragments/` and `bitmaps/`, leaves them in place; ARCHITECTURE gains the `rmx mcp` exemption): RED's test green, verify 616 passed, 1 = bug-296 (base); bsd-s1 confirm-lite **GO** ([[bsd-s1-confirm-0d0655a0]]: MX4, MX7, MX6 killed; no caller of a deleted helper remains). **S1 merged `72b07b6d`** (pass modules byte-identical to base; lint 0 errors); merged-master full suite (all 379 test files, 2 mini shards at `72b07b6d`): **5343 passed, 17 failed, 10 skipped, 0 leaks**; every failure is a known environment row: 13 bug-297 (mini: gmd tree / memory dir), 1 bug-281 (symlink row), 2 bug-282 (session pointer), 1 bug-298 (models_offline hub constant) (`s1-merged-shardA.log`, `s1-merged-shardB.log`). **S1 done.** Not store-changing (D1 = b); the held lines are 29.2 AC-30's | Q52; L182 |

## Queue rows finished on 2026-11-24, as they stood {#queue-finished-2026-11-24}

| M1 | **T0.6:** plan-7's dense and fused re-run | M | — | none | approved; **running** 2026-11-23 (t06-run, `/Volumes/littlebig/refmatrix-t06`, branch `task-t0.6-plan7-dense-rerun` at `33825985`; deployed 0.84.0 on the backed-up eval store): store opened (DuckDB), embed past 0.69.1's failure point (batch 62 of ~78 at 2026-11-24 01:14, hub shared embed worker), run done 2026-11-24 01:43Z (embed 997.4 s; 120 questions, depth 50; no daemon; backup `/Volumes/littlebig/longmemeval-store-backup-2026-11-23/`, 9.5 GB); `context`/`scan` reproduce 0.69.1 exactly; dense first rows: recall union R@5 0.239, recall-rr 0.266, recall-fuse = recall (bug-300); write-up done (`371d0677`, `982c3d36`; artifact test RED then green, M6.1 killed, verify 376 passed); bsd-t06 r1 DIRTY 2B/0S/2M (L196: the `-rr` rows mostly unreranked, bug-303; the ‡ mechanism false); fold-t06: RED `7d15df07`, bug-303 fixed `cc6ea811` (skips read from stderr, `_meta.n_reranked`); r2 re-run at `--workers 1`: recall-rr 120/120 reranked, recall-fuse-rr 118/120 (2 probe timeouts, bug-306); new rows recall-rr restricted R@5 0.541 / MRR 0.637, union R@5 0.327 / MRR 0.348, `recall-rr` = `recall-fuse-rr` (bug-300); ruled (a) then (b); r3 fuse-rr 119/120 (1 skip, bug-306 seen 2), so (b): the row labelled `reranked 119/120`, a label-checking test with planted must-fails; fold done `9d574536` (artifact: recall-rr from r2, recall-fuse-rr from r3, 8 entries byte-identical; b-2/m-1/m-2 text fixed; lane 444 passed, lint 0 errors); bsd-t06 confirm-lite GO 0B/0S/2M ([[bsd-t06-confirm-9d574536]]; both MEHs folded by the lead, `7e2cd5bc`); **merged `c222c1c3`**; merged-master verify 444 passed (local lane, `t06-merged.log`, the 9 guards included); plan-7 closes on T0.7's deferral-owner edit) | [[task-t0-suite-trust-sweep#t0-6]] |
| 3 | **29.4 stage 4:** the test tiers and the sharded runner, 8 shards | T | — (stage 2 merged, the reaper with it) | none | approved; **RED done `a5ff9293`** (red-294a: 57 new tests RED at base, 9 guards green; local lane, the mini down); L192 rulings; L192 follow-up RED `e6a1d394` (12 more: the sandbox self-test list, the pytest-timeout refusal, the cpu-derived shard default; 69 RED total, 9 guards green); **GREEN done `1bb14a5b`** (green-294a: `tests/tiering.py` (unit 213, daemon 145, devtree 6, timing 17), conftest markers and `failures.jsonl`/`outcomes.jsonl`, `scripts/ptest.py` (`--tier/--shards/--compare/--merge-gate`, refuses without pytest-timeout), `norecursedirs`, bug-299 fixed by the fixture rename; 69 RED green, verify 457 passed, 12 mutations killed; L194); bsd-294a r1 DIRTY 1B/2S/4M (L197: a failed merge gate passes on re-run, bug-304; s-2 → T1, bug-305); fold RED done `6cf74d6c` (L207); fold GREEN done `54747fce` (green-294a: 87 RED green, lane 475 passed, MX1 killed; 3 single-condition mutations of the bug-304 baseline rule survive: passed / exact dir / ancestor); red-294a-fold adds one test per condition; bsd-294a confirm-lite **CLEAN** ([[bsd-294a-confirm-54747fce]]; n-1 ruled intended, `#r7-baseline`); red-294a-fold r2 `5c14d2b3` (one test per baseline condition: 423 passed at the tip, 4 failed pre-fold, b-1a/b-1c/b-1d each killed); **merged `bfc34358`**; rides R0 (its full suite is the merged-master verify) | L121; the first AC is the live-touch proof ([[task-29.4-suite-health#ac-12]]) |

## Queue row finished: C1 {#c1-finished-2026-11-24}

Merged `641401c4`, released in 0.85.0 (`0a9896eb`), deployed 2026-11-24 (L201, L208); both
shas reachable from master. Its live defect is bug-318, a queue row of its own (L231 (1)). The
fleet `CLAUDE.md` line the row kept as a deferral is dropped by L226. Left open in the row at
the move: the `/mcp` reconnect and the live `/goal` record shapes. The row as it stood:

| # | work, in order | lane | waits on | user gate | state | evidence |
|---|---|---|---|---|---|---|
| C1 | **Compaction as a handoff** (L195, Q54 = b): PreCompact saves state then prints a one-line summary instruction; SessionStart `compact\|clear` writes the full recall-state to a per-session file and injects a pointer; the PreToolUse read-gate until that file is read, with telemetry; manual `/compact <text>` keeps the user's text; the active `/goal` text rides the handoff (R6, L198) | T | — | an install window at release (fleet `install-hooks --apply`), user-gated | approved 2026-11-24; RED done `f6c1ae68` (L200); final verify at `76b6cf5e` (merged with master) exit 0 on both batches; **merged `641401c4`** (summary `0c624cb0`); docs merged (README + SYSTEM.md, plus `3492b893`); bug-307/308 fixed; **released 0.85.0 `0a9896eb`, deployed 2026-11-24**: fleet of 8 daemons + hub on 0.85.0, `install-hooks --apply --force` on 7 repos all `in sync` (backups `~/.refmatrix/backups/settings-085-20261124-041626`), 6 indexer plists re-rendered (`release-085-*.log`); AC-3 live record [[c1-ac3-live-compaction-2026-11-24]] (summary 18 lines vs 169/238 pre-C1); open: `/mcp` reconnect, the live `/goal` record shapes, the fleet CLAUDE.md line (deferral row); GREEN `e671f36c` + `cbbe9e3f` (34/34 RED green on the local lane; verify batches and mutations queued); bsd-cah r1 DIRTY 3B/2S/4M (L202: subagent envelopes trapped by the lead's gate, bug-307; the gate can trap on an unwritable dir or a rollback rmx, bug-308); **release held**; red-cah's five post-GREEN mutations on `cbbe9e3f` all killed (gate removed 7 failed, gate holds 2, first goal 2, clear ignored 6, pointer dropped 3; control 34/34); fold done: RED `feeb18bf`/`54b34efe`/`3b08a897`, GREEN `8daaa0aa`..`4784cdd5`; bsd-cah confirm-lite **GO** 0B/1S/1M (L208); s-3 + m-5 small fold (green-cah), then merge, full suite, release R0 | [[task-compaction-as-handoff]]; L195 |
{#c1-finished-2026-11-24-table}

## Standalone task finished: compaction as a handoff {#task-cah-finished-2026-11-24}

The task shipped as C1 (above). Its file's `metadata.status` still reads `approved`: this
bookkeeping commit edits no plan or spec file (L231 (3)). The row as it stood:

| task | status | what it is | where | evidence |
|---|---|---|---|---|
| [[task-compaction-as-handoff]] | approved | Compaction as save-state, then a pulled recall-state (Q17 a) | **pulled in: queue row C1** (L195, Q54 = b) | L90-L93, L195 |
{#task-cah-finished-2026-11-24-table}

## Bug fixes finished: bug-300, bug-301, bug-302 {#bugs-300-302-finished-2026-11-24}

bug-301 merged `334da62f` and shipped in 0.85.0 (`0a9896eb`). bug-300 merged `09175133` and
bug-302 merged `6c6aa048`, both shipped in 0.85.1 (`69e10ffd`, L210), whose deploy ran the
3-orphan repair live, backed up first. All four shas are reachable from master. The text as it
stood in queue row T1's state cell:

> bug-301 (`content_terms` punctuation) **merged `334da62f`** (isolated agent b301: `2c337775` + registry `93783619`; 11 surface-parity cases + 1 context test, RED at base, 150 passed, mutation 6 failed; `--` kept literal; its report also found `content_rank` already tolerated a trailing `?`, the visible defect was the grep backstop); merged-master verify 499 passed (local lane, `b301-merged.log`: the two `terms` importers, every `test_context*`, `test_hybrid_recall`, the 9 guards); bug-300 (a) RED done `d14d6793` (red-b300: 15 RED, 556 passed on the local lane, 9 guards and the AC-3 / L199 pins green; L199), GREEN done (green-b300 `a5887fd8`, merged with master `5d28d2a5`; 15 RED green; mutations 11/11 killed incl. M5b; R4 worst term 120→201 ms warm, 189→518 ms cold; verify 4 batches at `5d28d2a5`: 1112 + 1166 + 956 + 1088 passed, 0 failed); bsd-b300 r1 DIRTY 1B/1S/2M (L209); b-1 fold: RED `5d968e6d`, GREEN `8cd15f00` + summary `9312ef1d` (MB1 killed, 12/12); bsd-b300 confirm-lite **GO** ([[bsd-b300-confirm-9312ef1d]]); bug-302 **merged `6c6aa048`** (fix-302 `26517eab`: every forget path purges the memory's GMD block nodes and reports `blocks_purged`; `rmx memory dedup --orphan-blocks`, dry run by default, repairs the 3 live orphans at the deploy that ships it; the lead's read-only-copy check: 17,402 block nodes, exactly 3 orphans by the rule); merged-master verify on the local lane 442 passed + `test_bridge_move_safety_r1` alone 14 passed, 0 leaks (`bug302-merged-A/B.log`); **bug-300 merged `09175133`** (merged-master verify on the local lane, 38 files incl. the 9 guards and every `recall` importer: 968 passed, 1 xfailed, 0 leaks, `b300-merged.log`); both ride the next release, whose deploy runs the 3-orphan repair (announced, backed up); not in R0 ([[task-bug300-memory-body-bm25]])

{#bugs-300-302-finished-2026-11-24-text}

## Pending-status row applied: plan-31 {#pending-plan31-applied-2026-11-24}

`plan-31-pre-mod-loose-ends.md` reads `status: approved`, set by `59915414` and merged with the
specs at `662abfa8`. The row as it stood:

| file | edit | why it is still here | evidence |
|---|---|---|---|
| `plan-31-pre-mod-loose-ends.md` | `status: drafting` → `approved` | **stays:** set in the commit that merges its specs after a ch-bsd MEH-only GO | L125 |
{#pending-plan31-applied-2026-11-24-table}

## Queue rows finished on 2026-11-25, as they stood {#queue-finished-2026-11-25}

Released in 0.86.0 and deployed 2026-11-25 (L246); moved by L247.

| C2 | **Hook writes enqueue and return** (L212, [[task-hook-writes-queue]]; bug-309, bug-177): 23.1 R11 on an interim spool | T | — | none (a hook-command change rides the next install window) | RED done `fbb9fd9d` (28 RED at base; real held-writer fixture `tests/held_writer.py`; 11 open details decided and accepted; 2 tests contradicting D6 retired); GREEN running (green-hwq, `/Volumes/littlebig/refmatrix-hwq-green`); RED sweep `c34c39fb` converted 3 more busy-means-error tests (L215); **GREEN done** `b0b05bd8` (hwq-green: RED's 28 pass; verify set 308 files 4601 passed, 2 = old-contract tests); RED converting those 2 + the mutation pass, then one ch-bsd pass; **ch-bsd r1** [[bsd-c2-r1-9afff800]] (1 GATE, 2 SKETCHY, 4 MEH; no BULLSHIT); **fold** RED `e1421d17` (g-1 killed on mutant `c819b066`) + GREEN `d6dcbe44` (s-1 types + one transaction per winner, s-2 D5 row; lane 576 passed; 8 mutations killed, M8 ruled L245); **merged `6b27f219`**; **released 0.86.0** (`89e05d4c`; gate 5657 passed, 0 failed), **deployed 2026-11-25** (L246) | L211, L212, L215, L226 |
| H1.a | **Reconcile:** the nine files both installers ship, to one copy each in the template | T; package data, small | — | none | **merged `ec537111`** (branch `bf9d350d`; verify 630 passed, 1 skipped, lane rmxtest1; AC-5 `rmx init` in a fresh project writes 9 files cmp-equal to the package); 6 non-neutral sites, not the spec's 5 (`save-state.md:66` was missed). Shipped in 0.86.0 (deployed 2026-11-25); the curator rollout (L240), Q70 (cat-herder `6b8dfaa`) and Q71 are done (L246). Rollout notes: the user-level `save-state`/`recall-state` now differ from the package (3 and 2 hunks), so `rmx init` prints "skip … differs" until `--force` (backs up); the curator's lint line names `tools/gmd/lint.py`, absent in a repo that is not cat-herder-scaffolded (fails loudly there); I1.d AC-2 "and packaged agents" stays noted (L235); bug-319 | L226 |
| I1.a | **Contradiction edits** (docs): the doc and overlay edits of ADR 0007 `#contradictions` (C1 to C3, C5 to C11, C14 to C16, C18, C19); `bug-registry.md` gets `paths:`; C4's rewording of `#plans-pre-written` and `PLAN_GOVERNANCE` (Q55 = a); C13's doc half (Q56 = a); no settings edit: the contradicting rules are reworded to the settings (Q57 = b; those memory-file edits are the lead's); C5 as a `gmd-curator.local.md` overlay, the packaged curator untouched (Q58 = b). The edits inside neutral agent files (C1, C5, C15, C16) ride H1.b's core rewrite if it is next | P; one agent, the lead reads the diff | — | none | **merged `2b35b72b`** (docs and overlays; lane failures environmental, 47 passed on host; merged-master check 81 passed, lint 0 errors); the lead's memory edits applied (4 amend files, 3 overwrites, 5 superseded index lines removed); bug-322 logged (C8). Left: `.claude/commands/ch-test-gen.md` still says Docker-only and `ch-bsd.md:530` still says findings persist in `workflow/bullshit/` (both outside I1.a's list: ride H1.b); `paths:` on `bug-registry.md` goes to I1.e; **released 0.86.0, deployed 2026-11-25** (L246) | L221, L226; [[plan-32-retriage-2026-11-24#i1-tasks]] |

## Queue rows finished on 2026-11-30, as they stood {#queue-finished-2026-11-30}

Archived under L398 (only bugs left, or nothing left). Their open bugs went to row R2 (release 0.90.2): bug-438, bug-441..bug-446 from row 2, bug-450 from row 4b, bug-423 (a live step at 0.90.2's deploy) from row 4; bug-398's class from row 1b went to row 1f. Rows 1g and 1h were dropped (L386).

| # | item | state | refs |
|---|---|---|---|
| 1b | **bug-398: `MEMORY.md` fits Claude Code's 25KB load limit** | **deployed** in 0.90.1 (`89078c41`, fixtures `0ab6ca31`; 0.90.0 never deployed); the class (feedback never folds) stays open | L366 |
| 1c | **Subagent launch record** (hook → `.refmatrix/agents/launches.jsonl`, read by recall-state) | **deployed** in 0.90.1 (`375d09bb`): live since 2026-11-30 14:40 (the PostToolUse/Agent and SubagentStop entries; 0 hook failures after) | L367 |
| 1d | **bsd-pass states the early look and the area owners** (L369, L370; small text) | **merged** (bsd-pass 2.1.0); bug-410/412/418 **merged** (`fix-handoff-check`, head `ca6d02f7`, the B3 fold after bsd-0900's confirm NO-GO; lead read the diff, dev-tree merge gate) | L369, L370 |
| 1g | **A spec's tests are GREEN's to pass, not to change** (L377): a commit check fails a change to a spec test's assertion without a ruling id; closes 267-B2's class ([[bsd-pattern-test-rewritten-to-pass]]) | **dropped** (L386): the lead's merge read checks GREEN left RED's tests unchanged (`git diff --stat`); spec-1g's draft `ec6dc7c3` is not merged | L377, L379 |
| 1h | **One sighting per defect, by a key** (L380, Q152): every finding and bug row carries a mechanism tag (a fixed list) and its anchored symbol (`module::function`); a tool marks a re-find of the same id + symbol "already on record" so it never escalates | **dropped** (L386): each ch-bsd iteration narrows, so a re-find key is moot | L380 |
| 2 | **H1.c2, then H1.c3** (composition; owner = the H1.c builder, L370) | H1.c2 **merged** `396c0afd`. H1.c3 **merged** (`task-H1.c3-practice`, head `850cbd81`: tests clean, the lead read the diff, dev-tree merge gate; no per-feature ch-bsd, L387); bug-408, bug-413..415 fixed; bug-438, bug-441..446 open; the stance (bsd-h1c3 S1) to row 1j | L355, L369, L370 |
| 4 | **29.5, lean:** the `cli.py` package move | **deployed** in 0.90.1; **merged** `d9a48a37` (branch head `890bf8b3`; full suites equal at base and end; dev-tree merge gate passed), follow-up `fa71d708` (R057's five E lines); `cli.py` window released: H1.c3's D14 change and 26.7's `rmx memory index` go into `cli/`; D23 counted in the merge commit (the 3 learned rows and the protected entity kept); bug-423 open, bug-422 accepted; ships in the next release (its deploy note: summary `#open-deploy`) | L355 (b), L363 |
| 4b | **Builder and runner agent definitions** (L363) | **deployed** in 0.90.1 (`154edf70`); `ch-builder` / `ch-runner` loaded without a restart (first used by full-0900); `agent-isolated.sh --agent ch-builder` unprobed | L362, L363 |

Also archived the same day under L400 (the release deployed): row R (0.90.1, deployed 14:39-14:50; its reingest run is the lead's live step in `handoff.md`, any leftover a bug row slated to 0.90.2) and row 1i (deployed in 0.90.1; the walkthrough is Q167). These two carry the `release` column (L399).

| # | item | state | release | refs |
|---|---|---|---|---|
| 1i | **The ch-bsd ladder text** (L380-L383): bsd-pass 3.0.0 + ch-bsd 3.0.0 (code by consequence; a re-find never escalates; one level per independent recurrence; the confirm checks only the first pass's BULLSHIT; a pattern's class fix is its own task due before the next release, a `CLASS-FIX` row) | **merged** (`fix-bsd-rules`, head `038976b1`: bsdrules-verify3 985 passed + 1 version pin fixed, bsdrules-verify4 407 passed; dev-tree merge gate); **deployed** in 0.90.1; the user walks the ladder through next (L380) | 0.90.1 ✓ (the walkthrough is a user decision, no release) | L380-L383 |
| R | **Release 0.90.0 → 0.90.1** (major: 1b, 1c, 2's H1.c2, 4b, bug-399, bug-401) | **deployed** 2026-11-30 14:39-14:50 (L397): `c3e00d42` over 0.89.1; full-0901 8 failed / 7057 passed, all 8 = 0.90.0's E lines (bug-297 (b)); daemon, hub and 8 daemons on 0.90.1; fleet hooks applied (6 repos, +3 hooks each, none removed; backups `/Volumes/littlebig/refmatrix-backup-0901-20261130-1438`); 0 hook failures after; the dev tree's config stays master's render; a `reingest --force` notice open; the flagged reingests (the user): 7 project stores serially, each backed up first, **in flight**; the global store skipped (bug-449) | 0.90.1 ✓ (clears when the reingests end) | L356, L370, L371 |
| 1e | **MEMORY.md bounded: 26.7 pulled ahead of the mod** (superseded memories get no line, then the tiered fold, feedback last) | **merged** `8982e089` (26.7; dev-tree merge gate 835 passed; its 11 OPEN rows closed upheld); ships in 0.90.2 (row R2); the marker after the deploy (L373), after row 1f (L375) | 0.90.2 | L372 |
| 1j | **Process v2** ([[process-v2]], L385-L387): the texts (CLAUDE.md, ORCHESTRATION, PROJECT_PROFILE) amended; the skills (`bsd-pass`, `brief`, `self-audit`, `lane-verify`, `dispatch-red-green`) next, one `ch-builder`; then the test fold and cull and the archive | texts **amended**; parts 1-3 and amendments 1-9 **merged** (build-1j, `process-v2-texts` head `d87c8545`: the skills, the tdd stance and lanes to v2; handoff-ac, never-red and self-audit-section retired; spec-lessons; every agent's effort; one build agent type); part 4 **merged** (build-1j4, `test-fold-cull` head `2fc69672`: 22 process-only files and 42 tests cut, 100 round/bug/plan/task files folded into 37; full-1j4 1:36:47, the fold does not move wall time, bug-451; merged without the dev-tree gate at the user's word); part 5 the lead's | 0.90.2 (part 5, the archive, needs none) | L385, L386, L387 |
| 1k | **Compaction gets the whole save-state and the whole recall-state** (L393-L395): PreCompact runs the memory bridge too; SessionStart on compact, clear and resume writes the full recall-state handoff; a context-use trigger at 85% of the auto-compact point tells the lead to run `/save-state` (no commits) while it still can | **merged** (green-1k `71033e49` over RED `b233db04`: RED's 28 pass, RED's files unchanged; no bsd, L406); pulled into 0.90.2 (the user: "pull out the stops", L407) | 0.90.2 | L195, L393, L394, L395 |
| R2 | **Release 0.90.2** (major: 1e's 26.7, 2's H1.c3, 1j's process v2 and part 4's test fold) | **deployed** 2026-11-30 ~18:15 PST (`47119223`; 8 daemons + hub on 0.90.2, fleet hooks applied, 0 FatalException; backups `/Volumes/littlebig/refmatrix-backup-0902-20261130-1804`). **cut** (release 0.90.2, no full suite, L408; bug-441 pulled in, L409); deploy next. **next: the cut** (the bump was held by the version gate and not yet retried; 1k now merged into it, L407), bug-441's fix pulled in (L409, fix-441); **no full suite** (L408), deploy (dev-tree hooks not re-applied, L406); **bugs slated** (L398): bug-390 and bug-396 (row 1, before window 1's day 7), bug-438, bug-441..bug-446 (H1.c3, from archived row 2), bug-447 (row 1j), bug-450 (archived row 4b's probe); **a live step at its deploy:** bug-423 (partition 68's stale `cli.py` rows, from archived row 4; backed up, announced); **the review also carries** (L402): the ladder walkthrough on the pass's real findings (Q167) and the re-check of the 14 PATTERN files against L380 (L383, Q169) | 0.90.2 | L386-L388 |
| 1l | **The packaged spec chain follows process v2** (L402, Q156): `/ch-specify`, `/ch-tasks` and `/ch-implement` for consumers: a spec only for a feature; RED and GREEN two `ch-builder` instances; a change or a bug fix one `ch-builder`; the packaged `ch-test-engineer`, `ch-implementer` and `ch-gap-master` retire; `bsd-pass`'s release pass runs before the cut, not beside the full suite (L401) | **merged** (build-1l `d9ecb747`, a change, L415: no red run; its tests pass, 4 lane runs); bug-456/457 fixed | 0.90.3 (planned) | L386, L392, L402 |
| 1m | **Agent run limits** (L403): per-agent bounds on commits, wall time, lane runs and the like, enforced by a hook from the launch ledger; at a limit the agent stops and reports; a limit is raised only by a recorded amendment | **merged** (RED red-1m `dfa0b9f4`, GREEN green-1m `16644e9d`: RED's tests pass, 6 mutants killed, AC-11 met for background agents; bug-465 foreground gap, bug-466 shell count) | 0.90.3 | L401, L403 |
| R3 | **Release 0.90.3** (1l's packaged chain, 1m's agent run limits; no bsd, no full suite: the change set's tests on merged master, L412) | **deployed** 2026-11-30 ~23:55 PST (`ed83e448`; 8 daemons + hub on 0.90.3, fleet hooks applied, 0 FatalException). **cut** (release 0.90.3: 1l, 1m; change-set tests 1055 passed at `7aab8140`, no bsd, no full suite, L412); deploy next. **planned**: cut when 1l and 1m merge; the same order as R2 (L401: the release pass and the go / no-go review before the cut, then the full suite); window 2 installs at its deploy | 0.90.3 | L386-L388 |
| R4 | **Release 0.90.4** (the user, 2026-12-01: only fix-hooknoise and the scan-prompt switch, cut from 0.90.3, not master) | **deployed** 2026-12-02 (`cd330a51`, deploy tree ff from `ed83e448`; daemon, 8 fleet daemons and hub on 0.90.4, fleet hooks in sync, 0 FatalException; backups `~/.refmatrix/backups/live-0904-20261202T021618`; live: `rmx switch scan-prompt` status, in-session `rmx curator status` prints twice (B1), 0 hook failures after the deploy); the dev tree's hooks stay master's (bug-492); bug-448 seen 3. **pushed** (L433): master to `origin/main` `2411eb3a..32497ba5`, tag `v0.90.4` on `cd330a51` (secret scan of the range clean). branch `rel-0904` from `ed83e448` (clone `/Volumes/littlebig/refmatrix-rel-0904`, tip `4eccd37d`): fix-hooknoise and bug-481/482 cherry-picked, the switch's gate PORTED into `cli/scan_cmds.py` (24.2a's verb is not in 0.90.3); targeted mini lane `rel-0904-targeted` at `4eccd37d`: 445 passed; bsd-0904: **NO-GO** (2B/0G/3S/5M, [[bsd-0904-4eccd37d]]); L426: one RED/GREEN round (B1, B2, S1, S2, S3), red-0904fix done (`79f1977d`: 8 failed at `3345bcbb` by E line, S3 on mutant `de1ec9fd`), green-0904fix done (`a9453124`, fix `70018e09`; master port `855b11c9`, merge `bdc6129a`; 66 passed on each by lane), confirm-0904fix **NO-GO** ([[bsd-0904-confirm-a9453124]]: B1 fixed; B2 open at global scope); L428 (go if GO), L429 (CF1 deferred), L430 (Q182 = a: B2's global scope as one fold, the lead's test `1f381df8` / `b6ce1418`, green-0904fix moves the log; no further confirm): fold done (`12fab8f1` / `2b980e7d`, 43 passed each); merged into `rel-0904` (`070c35f1`), GMD links (`aed86ff1`); **cut `6346b38a`** (0.90.4); full-0904 stopped (L431); change set at `6346b38a`: 9 failed / 2285 passed, 3 new from the switch (docs cli tree x2, hint census), 6 already in 0.90.3 (bug-479, 282, 489, 490); **L432 fold**: src+docs `f2e43274` / `10d2da92`, the lead's test `2f1152e1` / `123d1d8b`; re-test 234 passed on each (mini, `fold-0904b-l432`, `green-0904fix-master-l432`); the lead's test seen failing at its base (`l432-test-at-base`, `fb25f859`); `fold-0904b` merged into `rel-0904`: **release sha `cd330a51`**; `green-0904fix-master` merged into master (`6f99e67f`); `rel-0904` merged into master (master's version line now 0.90.4, its tree otherwise master's) → deploy tree ff to the release sha (not `origin master`: master holds 24.x) → L433: push master to `origin/main` + tag `v0.90.4` (secret scan first) |  | |

## Queue rows finished on 2026-12-06, as they stood {#queue-finished-2026-12-06}

Both shipped in 0.91.0 (deployed 2026-12-03; 26.10 `f0b89c34` and CF1 `db239847` are ancestors of `v0.91.0`); 26.10's live steps were done 2026-12-04 (L373, L475). Archived on the user's question "are 1f and 1p done?" (2026-12-06). Follow-ons stay where they are: bug-539's fix (`e5fe51f8`) ships in the next release; 26.8 (`rmx memory organise` for the other top-level files) is its own task; `MEMORY.md` near its 24,000-character cap is bug-535's class.

| # | item | state | release | refs |
|---|---|---|---|---|
| 1f | **Feedback class map** (L375): feedback memories rendered one line per class, like ch-bsd impressions, through `CLASS_MAP_REL`; a check fails on an unclassified feedback memory | **pulled in (L437); spec and RED approved** (task 26.10, arch-1f `26452aee`, red-2610 `7ccf63db`, L440-L442); **26.10 merged** (GREEN green-2610 `f0b89c34`: final run 218 passed, 1 failed = bug-493; mutants m1-m6 and m3b killed; L445; bug-497 to 0904-CF1); ADR 0007 `#amend-13` merged (arch-1f-adr `0e12eafd`); then 26.7's live marker (L373), never before 1f merges (267-S1); also closes bug-398's class (feedback never folds; from archived row 1b, L398); **D6 steps 1-2 done** (draft-2610 `4a0bc7a2`: 12 classes over 129; copies: flat 23,088 chars, marked 23,895, `--check` 0; bug-542..544); **D6 step 4 live** 2026-12-04 (L475: map written, MEMORY.md 23,088 chars, `--check` 0, Q193's line in MEMORY-RULES.md; bug-535, bug-544 fixed); **marker placed** 2026-12-04 (L373; check on a copy draft-2610 `6ec53ed3`; backup `refmatrix-backup-memdir-marker-20261204-0903`; live: MEMORY.md 23,906 chars, `--check` 0 with ranking over 136 successors, `--check-reach` ok 333/0 missing; this session's save-state moved into `savestates/`); **26.10 done**; the other top-level files move with `rmx memory organise` (26.8) | the release after 0.90.4 | L373, L375, L377, L379, L437 |
| 1p | **0904-CF1: a hook-path report reaches a surface** (the class fix of [[2026-12-01-pattern-scan-hook-stderr-not-a-surface]]; bug-497 and bug-528 folded in, L445, L458) | **spec approved** ([[task-cf1-hook-report-surface]], arch-cf1 `6e0ad523`; L458: Q205-Q207 = a); **RED done** (red-cf1 `a090d0e7`: R1-R6 seen failing, R2 a guard; spec issues ruled L460); **merged** (green-cf1 `db239847`, final run `green-cf1-run3` at `6e710239`: R1-R6 pass, 1 failed = bug-493 as at master; mutants M1-M6 killed; noise run on a live-snapshot copy: 0 scan lines; bugs 497, 528 fixed); ADR 0007 `#amend-14` (arch-cf1 `e4bfb116`) merged after it; **release pass done** ([[bsd-0910-fb4ae5f9]]: DIRTY, 0910-B1 holds the release; S3-S5 docs fixed before the cut; S1, S2, M1, M2 = bug-534..537); **go after B1** (L467): B1's RED done (red-0910b1 `1bc6b2b4`: 2 tests seen failing for B1's reason, the census over `INPROC_OPS` with a planted case); **B1 fixed and merged** (green-0910b1 `6cf3ce92`: `private=True` in `_op_snapshot_read`; RED's two files 85 passed; a private open 6.7 ms median; bug-538 opened, a silent close); S3-S5 text fixed (`3d098951`); **cut 0.91.0** (step 1b: 5 closed, 17 open); **full suite done** (full-0910 at `e6626eeb`: 18 failed, 7,185 passed, 1:44:31; 0.90.1's 8 failures all pass; 5 known at master, 3 with registry rows, 10 new: triage running); **go** (L472: none is a `src/` regression; bug-539, bug-540); **0.91.0 deployed** 2026-12-03 (tag `v0.91.0` = `e6626eeb`; deploy tree `74c01340`; L452's full backup `/Volumes/littlebig/refmatrix-backup-mod-20261203-1751`, 80,750 files, 12 GB; fleet of 8 and the hub on 0.91.0; hooks applied in 7 repos; no new FatalException; live: `rmx verb run rmx_memory_recall` through `rmxd-http.sock` 1.3 s); `/mcp` reconnected; bug-539 fixed (fix-539 `4ec400e0`, 231 passed); 26.10's live steps done (row 1f); holds the release pass (L456) | the release after 0.90.4 (holds it, L429) | L429, L445, L456, L458 |

## Queue rows archived on 2026-12-06, second pass {#queue-finished-2026-12-06b}

Archived on the user's "what else is not updated in the pop?" (2026-12-06). 1g and 1n shipped in
0.91.0 (`9879f7c4`, `199dc57c` and `8a24074c` are ancestors of `v0.91.0`), so only their bug rows
are left (L398, L400). 1y is done: a measurement, merged (`1e5b2bc3`), its winner S taken into
24.6 (L479). 5 is done: plan-24's revision approved (L365); rows 6 and 7 build it. 1u-1x are not
finished: L498 folds them into [[plan-34-negation]] as G11-G14, and they stand here as they were.

| # | item | state | release | refs |
|---|---|---|---|---|
| 1g | **bug-487: wake an agent idle on a finished background run** (L427 (1)) | **merged** 2026-12-01 (fix-487 `9879f7c4`, the lead's tests `54b516d8` rewritten on fix-487's measurement: the stall is the parent transcript's unremoved enqueue; 174 + 75 passed; SA-1 replay alerts at 6 min) | 0.91.0 (deployed 2026-12-03) | L427, bug-487 |
| 1n | **Latency defects from the slow-verbs measurement** (L446, L447): bug-498 + bug-500 (`rmx_query` off `_store_lock`; a flush yields the lock between files) and bug-499 (`rmx_context`'s adjacency warm after a write) | **fix-499 merged** (bug-499 fixed `199dc57c`; bsd-fix499 B1 closed in pass 2 `a26067c8`; S1-S5 folded; bug-502..504; plan-30 notes); **fix-498 merged** (bug-498, bug-500 fixed `8a24074c`; bsd-fix498 `1078f3df`: no BULLSHIT, S1 and S3 folded as code `2e05dfc6`, S1's mutant `653147d3` failing; bug-505..511); measurement merged (`slow-verbs-2026-12-02.md`) | 0.91.0 (deployed 2026-12-03) | L446, L447 |
| 1y | **Compact relational context** (L478): a subgraph as labeled sparse rows with purpose-named cell codes instead of prose | **done, merged (perf-relform `1e5b2bc3`): S wins (L479)** (perf-relform: 5 subgraphs, 30 Opus and Sonnet readers, the usage cut arrived after the run; S 79, grid 79, prose 73 of 80; S 39% of prose's bytes); built as 24.6 R10 (the scan's sections as S in the verb; `rmx context`'s CLI stays prose), merged `e261da5e`, ships in 0.92.0; bug-549..551 fixed `07c603b5`; renderer defects bug-549 to bug-552 | none (a measurement) | L478, L479 |
| 5 | **Row 16: the plan-24 revision**, on the inputs that exist now | **approved** (L365): plan-24 and its ten specs; re-probe rows are build-time gates; Q140 = `mcp__rmx__<verb>` (L364) | none (a plan; rows 6-7 build it) | L355, L361, L364, L365 |
| 1u | **Recall truncation names what it dropped** (L471, R3): the `+M more` trailer lists the dropped ids before its command; focus context and the index fold name theirs | **folded into plan-34 (L498)** as slice 2b, honest truncation (G11) | plan-34 (row 1z) | L471, L498 |
| 1v | **Commit-stamped memories** (L471, R1): HEAD stored at write; a hit says how many commits since touched the files it mentions; `history rewritten` when the sha is gone; silent under a floor; only in its own project | **folded into plan-34 (L498)** as slice 7, commit stamps (G13, one field with G10 (c)'s commit evidence) | plan-34 (row 1z) | L471, L498 |
| 1w | **Constraints never pruned from recall** (L471, R4): feedback and guardrail hits kept at any budget; the overrun said in the header, bounded under the 10,000-char hook cap | **folded into plan-34 (L498)** as slice 2c, constraints kept (G12); its pruning measurement comes first | plan-34 (row 1z) | L471, L498 |
| 1x | **Fail-closed redaction** (L471, R2): secrets scrubbed on the STM capture and memory write paths before any write; unscannable input aborts the write; no bypass flag | **folded into plan-34 (L498)** as slice 1c, fail-closed redaction (G14, one scanner with 34.1b) | plan-34 (row 1z) | L471, L498 |

## Plan retired: plan-13 (2026-12-06) {#plan-13-retired-2026-12-06}

Retired by L512 (the user, on Q238: "20 in, 13 retired (Rec)"). Its rows as they stood: the
plans table, `| 13 | plan-13-cross-partition-sweep | drafting | **Dormant.** Its sessions
question waits for a sessions gold set; 21.4's gold set covers code and docs only | #dormant |
the user, 2026-10-07 (C9); d4b |`; the dormant table, `plan-13 (13.0-13.6) | dormant | a
sessions gold set exists`. The plan and its tasks moved whole to `workflow/finished/plans/`; it
reopens only if a sessions gold set is built. **Reinstated the same day by L513** (the re-review found 13.0 builds that set);
it moved back to `workflow/plans/`. {#plan-13-retired-body}

## Release 0.92.0 deployed (2026-12-06) {#release-0920-deployed}

Moved from [[release-plan#queue-releases]] when it shipped. Deployed 16:23-16:27 at `84cecc21`
(tag `rmx--v0.92.0`); the post-release leak cleanups L2, L1 and L4 ran the same evening (L516).
The row as it stood: {#release-0920-lead}

| release | holds | state | fixed by |
|---|---|---|---|
| **0.92.0** | plan-24's 24.5 (the mod core), 24.6 (context and observation), 24.7 (distribution), with everything merged since 0.91.0 ([[plan-of-plans#queue-state]]); the release pass's fixes 0920-B1..B3 (L503: B1 with bug-564, B2 with bug-567, B3's enforcing check bug-574) and its pull-ins bug-489, bug-565, bug-566, bug-569 to bug-572 | **deployed 2026-12-06 16:23-16:27** at `84cecc21` (tag `rmx--v0.92.0`; the gate's 8 test-side failures fixed by fix-0920d, L517, L518; live check passed). Was: **cut** on `master` `725b7abc` (go by L503 once B1-B3 were fixed; confirm-0920 GO; step 1b: 5 closed, 14 open). L452's full backup taken (`/Volumes/littlebig/refmatrix-backup-mod-20261206-1123`: 81,616 files, 13 GB, 0 failed). **Gate running:** full-0920 on `rmxtest7` at `725b7abc`, compared by E line with `full-0910` (18 failed, 7,185 passed). **Next:** a second short go / no-go only on what the suite finds that the first list did not (L401), the tag, the deploy (`rmx mod enable`, `rmx mod status`; per fleet repo `install-hooks --apply --mod-guard prompt,tool,stop,rules`, `--force` where bug-562's refusal names it, backups first) | L476, L503; POP row 6 |

{#release-0920-body}

## Release 0.93.0 deployed (2026-12-07) {#release-0930-deployed}

Moved from [[release-plan#queue-releases]] when it shipped (late: bsd-0931 B3). Deployed
2026-12-07 at `3bec9ab7` (tag `rmx--v0.93.0`); its live checks and the AFTER run are in
[[plan-of-plans#queue]] row 6. The row as it stood: {#release-0930-lead}

| release | holds | state | fixed by |
|---|---|---|---|
| **0.93.0** | 24.8 (retire MCP and retarget: Claude Code takes rmx through the mod and `.mcp.json` goes; `rmx mcp` stays for other MCP clients); **pull-ins (L516):** bug-584 with bug-594, and bug-586, the leak routes the audit found live; **with the bus wake** (row 6d, L530) and the fix round of its release pass (0930-B1..B3, bug-601) | **cut** (release pass [[bsd-0930b-0586298c]] GO, the user's GO L533); next: the full suite on rmxtest7, then the deploy. **At its deploy:** `~/.claude/hooks` (left by 24.8's project-only render), `/mcp` reconnect for other MCP clients, the wake's live check (6d `#risk-real` plus bsd-0930b's four), L3's cleanup, 24.0's AFTER run (bug-607), then plan-24 `completed` (L533) | L501, L502, L510; POP row 6 |

{#release-0930-body}

## Queue row finished on 2026-12-07: 6d, the bus wake {#queue-finished-2026-12-07}

Moved from [[plan-of-plans#queue]] when 0.93.0 deployed (2026-12-07, `3bec9ab7`) and its live
check ([[task-6d-bus-wake]] `#risk-real` (1)-(3) and the tool-call-during-a-wait check) passed.
The row as it stood: {#queue-finished-2026-12-07-lead}

| # | item | state | release | refs |
|---|---|---|---|---|
| 6d | **The bus wake** (L527, Q250; Q137's part of A1 (c)): the mod delivers a bus message into the session it is addressed to: the `prompt.submit` wake of an idle session and `rmx_bus_wait`, so a lead or agent is interrupted back instead of polling `mcp__rmx__bus_read` | **merged** (green-6d `acc539d2`; bug-605/606 by fix-605 `458e0924`) and in 0.93.0 (cut); release pass GO ([[bsd-0930b-0586298c]]); **next:** its live check ([[task-6d-bus-wake]] `#risk-real`) after the deploy | 0.93.0 (L530) | L527, L529, L530, Q137, L502 |

{#queue-finished-2026-12-07-body}

## Release 0.93.1 deployed (2026-12-07) {#release-0931-deployed}

Moved from [[release-plan#queue-releases]] when it shipped. Deployed 2026-12-07 at `6eed8fd6`
(tag `rmx--v0.93.1`; the release commit `822fe07e`); its suite, go / no-go (Q340, L581) and live
check are in [[plan-of-plans#queue]] row 6. The row as it stood: {#release-0931-lead}

| release | holds | state | fixed by |
|---|---|---|---|
| **0.93.1** | the patch release (L559): bug-626 (the prompt recall off the writer lock, 10 s), bug-208 (atomic save-state writes), bug-635, and the fix round of its release pass ([[bsd-0931-933bfa91]]) | [[plan-of-plans#queue]] row 6 | L559; POP row 6 |

{#release-0931-body}

## Release 0.93.2 deployed (2026-12-08) {#release-0932-deployed}

Moved from [[release-plan#queue-releases]] when it shipped. Deployed 2026-12-08 at `c7977350`
(tag `rmx--v0.93.2`; the release commit `18c328b4` on `rel-0932`, merged into master at
`beb2aa55`); its go (L603), the stopped suite (L604) and the live check are in
[[plan-of-plans#queue]] row 6. The row as it stood: {#release-0932-lead}

| release | holds | state | fixed by |
|---|---|---|---|
| **0.93.2** | the patch (L603): chg-sw's `prompt-recall` and `curator` pause switches (L600) alone, from `rmx--v0.93.1` on `rel-0932` | **deployed** 2026-12-08 at `c7977350` (tag `rmx--v0.93.2`): daemon, hub and 8 stores on 0.93.2; `prompt-recall` and `curator` off globally; no full suite (L604) | L600, L603, L604 |

{#release-0932-body}
