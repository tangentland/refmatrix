---
gmd: "0.1"
id: finished-pop-rewrites
title: "Finished: POP wording and sections replaced"
tags: [workflow, planning, pop, history, finished]
metadata:
  node_type: ledger
  created: 2026-11-26
---

# Finished: POP wording and sections replaced {#root}

rel: part-of -> [[pop-finished]]

POP sections and wording replaced by a rewrite, kept as they stood, with the bookkeeping notes that did it. Append-only history, not state: nothing here decides what is next. Split out of [[pop-finished]] on 2026-11-26 (the user, 2026-11-26: "we need a similar organization applied to the pop-finished.md - its too cluttered. Put the \"finished\" docs in a finished folder"); each entry is unedited apart from its heading level. {#lead}

## POP header wording replaced on 2026-11-15 {#pop-header-2026-11-15}

Replaced because it said the table mirrors the files; the files now follow the POP
([[orchestration#pop-truth]]).

> **Single source of truth for what to implement next, and the status of every plan** (the user, 2026-11-15: "the source of truth must be the POP"; every state change updates this file in the same commit, [[orchestration#pop-truth]]). All plans
> live in `workflow/plans/` and never move — a plan's lifecycle is tracked by the `status` field in
> its GMD frontmatter (`metadata.status`), mirrored in the table below. `@ch-gap-master` keeps this
> current.

## `#plans` intro and rows replaced by the 2026-11-15 rewrite {#plans-replaced-2026-11-15}

The rows of the plans that stay live, as they stood before the rewrite replaced them with
current state.

Rows corrected 2026-10-19 (W1-d bookkeeping sweep). Where a row names a W-item, that
plan's remaining work is scheduled in the folded wave list [[plan-review-2026-10-14#t11-folded-waves]].

| # | Plan | Status | Tasks specced? | File | Depends on |
|---|------|--------|----------------|------|------------|
| 2 | plan-2-hooks-reproducible | in-progress (ch-bsd r9 DIRTY; #b-1 closed by bug-025, #m-5 registered; #s-2 + #s-3 + #m-4 OPEN, re-verified 2026-10-01; remaining work is W1-c: #s-3 rides 23.5, #s-2/#m-4 ride 19.1, the scan-prompt rerank observation is measured by 19.5) | yes (3) | `workflow/plans/plan-2-hooks-reproducible.md` | plan 1 (deploy path) |
| 6 | plan-6-deferrals-docs-benchmark | in-progress (ch-bsd r1 DIRTY at e0b7df6, may NOT flip; remedy #b-1, #b-2, #s-1, #s-3, #m-1..#m-5 + todo G7/G8 = W2-a; r1 #m-4 docstring also listed under W1-d) | yes (5) | `workflow/finished/plans/plan-6-deferrals-docs-benchmark.md` | — |
| 7 | plan-7-longmemeval | in-progress (symbolic reported; bug-030 fixed 2026-09-16, dense/fused re-run is W2-c; deferrals W4-a) | yes (4) | `workflow/plans/plan-7-longmemeval.md` | — |
| 8 | plan-8-derived-coverage-notes | in-progress (ch-bsd r5 may NOT flip; remedy W2-b, deferrals W3-b) | yes (4) | `workflow/plans/plan-8-derived-coverage-notes.md` | plan 7 (measures it) |
| 10 | plan-10-injection-dedup | drafting (reopened 2026-11-13: 48.0% of delivered items already held; names-only dedupe of the per-prompt payloads, Q13; no non-human gate, Q10; 10.4 predicate + curator silent, Q9; 10.3 builds 19.6 R8a's marker; 10.5 replay PASSED, read-back probe to run; 19.6 block diff not used for these payloads, Q11; ch-bsd spec review next. 10.1's 2026-09 negative result is history) | yes (3) | `workflow/plans/plan-10-injection-dedup.md` | plan 9 (its instrument); 25.1 (10.2, 10.4); 19.6 R8a ([[task-19.6-phased-context-and-topic-cache#split-plan-10]]) |
| 13 | plan-13-cross-partition-sweep | DORMANT (C9 re-scope corrected by d4b 2026-10-14: 21.4's gold set is code+docs only; the sessions question waits for its own gold set) | yes | `workflow/plans/plan-13-cross-partition-sweep.md` | 21.4 |
| 15 | plan-15-derive-impact-tracking | in-progress (15.1-15.4 all built + deployed at 0.76.0; flipped `completed` before the @ch-bsd gate, which found 15.1's test writing `src/refmatrix/store.py` — ch-bsd r1 #b-3, fixed on `bsd-r1-remedy`; returns to completed after a clean full suite on the main tree, with r13 #s-1/#m-1/#m-2 = W1-e) | yes (4) | `workflow/plans/plan-15-derive-impact-tracking.md` | plan 14 (same instrument-first shape); bug-039's stamp |
| 16 | plan-16-invisible-grep-shim | APPROVED 2026-10-15 (d9ck; ch-bsd r13 `be965bb`; 16.1-16.6; no `rmx learn on` before 16.3 deploys) | yes (6) | `workflow/plans/plan-16-invisible-grep-shim.md` | plan 15 (bsd-r1-remedy merged); plan-23 (23.1) for the 16.6 Wave-1 slice |
| 17 | plan-17-nightly-store-maintenance | APPROVED 2026-10-15 (d9cn; ch-bsd r10 approval-ready)
| 18 | plan-18-duckdb-store-maintenance | APPROVED specs 2026-10-15 (d9co; 18.1 completed; Wave 4)
| 19 | plan-19-adaptive-memory-budget | APPROVED 2026-10-15 (d9ce; ch-bsd r13 CLEAN `a0c0060`; 19.0-19.6 approval-ready; helix substrate per d9bi; execution of 19.0 AC-6f waits on 23.0 merge)
| 20 | plan-20-concept-similarity-eval | drafting (plan + task specs 20.1-20.3 written 2026-10-07: frozen labelled pairs, signals scored across 6 stores, conditional dense synonyms; read-only; merges target ADR-0004's alias map) |
| 21 | plan-21-agent-context-usage | in-progress (APPROVED 2026-10-15, d9ce; 21.1 built through ch-bsd r3 at cf7e4bb and released in 0.80.0, its AC-6 frozen fixture BLOCKED on the user's cut (deferral registry); 21.2-21.4 approval-ready; 21.3 AC-5 execution waits on 23.0 merge) | yes (4) | `workflow/plans/plan-21-agent-context-usage.md` | 16 (21.3), 23 |
| 22 | plan-22-audited-removal-and-repair | APPROVED 2026-10-15 (d9cm; ch-bsd r15 CLEAN `8fbfb0c`) | yes (7) | `workflow/plans/plan-22-audited-removal-and-repair.md` | 16.6, 23 |
| 23 | plan-23-bounded-write-harness | in-progress (APPROVED 2026-10-15, d9cn; 23.0 completed in 0.79.1, master d4bf001; 23.1 + 23.2 freshness fold 2026-11-09: 23.1 R11 `hook_writes` queue closes bug-177; freshness confirm folded 2026-11-09: 23.1 + 23.2 BUILD-READY, `memory_compile` apply bounded in 23.5 R9; 23.5's bug-112 gate met at 74f8f98; 23.3 + 23.5 freshness fold 2026-11-09 ([[bsd-plan23-3-5-freshness-62a2465]]): the measured bug-177 holder is the GMD re-ingest (bug-185, `workflow/plans/task-bug185-bulk-gmd-ingest.md`), 23.3 steps one GMD document at a time over all five daemon sync sites, 23.5 re-walks the op set after 3.7; build order 3.7 → bug-178 → plan-26 → bug-185 → 23.2 → 23.1 → 23.3 ∥ 23.5, with 23.5 R9 after 26.6) | yes (6) | `workflow/plans/plan-23-bounded-write-harness.md` | — |
| 24 | plan-24-mod-transport | drafting 2026-10-20 (DECIDED for tighter integration; 24.0 baseline specified, 24.1-24.8 next; the hook-shaped Wave 2-3 work retargets to it) | partial (1) | `workflow/plans/plan-24-mod-transport.md` | — (24.0/24.1 independent; 24.4 depends on task 3.7) |
| 25 | plan-25-cliquedb-field-report | approved 2026-11-09 (bug-181 folded into 25.1 R10 by the user, revision round 5; not started) (plan + task specs 25.1-25.4 written 2026-11-08, session 8d9a255f: bug-164 recall byte budget (builds 19.1 + 19.5 R1), bug-165 thin-prompt gate, bug-166 STM ref admission (builds 19.0 R1) + helix once-per-session, bug-167 BRE translation; task 25.5 added 2026-11-09 in revision round 2 (`cba1745`): bug-174 substring-mode `a.b` read as BRE via 25.4's translator, follows 25.4; spec reviews r1+r2+r3 folded (r3 DIRTY 0B/4S/9M: bug-id collision renumbered bug-173 → bug-180 in `9bcf464`, MCP silent cwd fallback logged as bug-181); r4-lite confirm (DIRTY 0B/1S/5M) folded in revision round 4; bug-181 folded into 25.1 per [[#goal-2026-11-09-scope]] in revision round 5, then `approved` ([[plan-25-cliquedb-field-report#approval]]); bug-174 re-measure queued at M ≥ 30 or 2026-12-31; after plan-26/27 and before plan-24 per [[#override-2026-11-08b]]) | yes (5) | `workflow/plans/plan-25-cliquedb-field-report.md` | 3.7 merged; plan-26 (26.4, 26.7); plan-27; 23.0; 21.1 |
| 26 | plan-26-memory-organisation | approved 2026-11-09 (ch-bsd r1-r5 folded; r6-lite confirm at `d396317` MEH-only 0B/0S/2M, n1/n2 folded into 26.2; earlier: r1 `8af766a`, r2 `696c3cb`; 10 task specs 26.0-26.9; 26.6/26.7 BUILD approved 19.4/19.3; 19.4 AC-4 recall leg → 25.1) | yes (10) | `workflow/plans/plan-26-memory-organisation.md` | 3.7 |
| 27 | plan-27-memory-fleet-rollout | approved 2026-11-09 (ch-bsd r1-r5 folded; r6-lite confirm at `d396317` MEH-only; r1 `8af766a`, r2 `696c3cb`; 8 task specs 27.0-27.6 + 27.2a) | yes (8) | `workflow/plans/plan-27-memory-fleet-rollout.md` | plan-26 deployed |
| 29 | plan-29-code-quality | in-progress 2026-11-15: 29.4 runs first (L118, Q29 a). Stage 0 (R0 durations) merged `3b930e4` (L121: 8 shards, tier (d) breach → R3). T0 spec merged `0e55687` (L122, L123). **Stage 1 T0.1' merged at this commit** (skip gate exact-reason + one memory-dir resolver; bug-155 residual, bug-254, bug-215 R1.5; ch-bsd r1 MEH-only GO, 12 mutations killed, L124, L126). Next: stage 2 (T0.2 + 29.4b ∥ T0.3 + 29.4c ∥ T0.8; bug-253 helper), then stage 3 T0.4 → T0.5, stage 4 29.4a, stage 5 T0.7 + 29.4d; then 29.1 → 29.5 → 29.2 ∥ 29.3 → 29.6. Ships in the next major release (0.N.0) with its full-suite gate | yes (6) | `workflow/plans/plan-29-code-quality.md` | 0.83.1 deployed (bug-241 + bug-240); `.venv-eval` duckdb 1.5.3 before any 29.4/29.5 baseline (L106) |
| 30 | plan-30-materialisation | approved 2026-11-15 (L117; D1-D3 user-decided) 2026-11-14 (plan + 6 task specs 30.0-30.5 written by ch-architect on Fable 5.2 from the bitmap-materialisation measurement report; ch-bsd spec r1 at `a169c17` DIRTY 0B/3S/5M NO-GO, all eight folded in revision round 2 per ruling L116; confirm-lite r2 at `5914997` MEH-only 0B/0S/4M GO, its four folded; plan-30 D12 accepted; fixes bug-243; plan-30 D1-D3 open for the user; three releases, release B re-derives the `pagerank` pass fleet-wide) | yes (6), in review | `workflow/plans/plan-30-materialisation.md` | plan-29 released (module split, census kit, derive digest); 30.4 also 23.0's sandbox |
| 31 | plan-31-pre-mod-loose-ends | drafting 2026-11-15 (admitted under the pre-mod freeze, [[plan-of-plans#freeze]]); six items — 31.1 bug-244 + bug-255 (lint/ingest parity on frontmatter types), 31.2 bug-107 + bug-247 (+ 22.6 R4), 31.3 bug-242 guard, 31.4 retire standing lint warnings, 31.5 scan-prompt per-block measure + cut (Q27 = b), 31.6 bug-251 one wikilink resolver (Q30 = a); task specs in flight on Fable: 31.5/31.3/31.4 (branch `spec-plan31a`, decisions D1-D10), 31.1/31.6/31.2 (branch `spec-plan31b`, D11+); then ch-bsd spec review; approved on bsd MEH-only GO (L125) | specs in flight | `workflow/plans/plan-31-pre-mod-loose-ends.md` | 31.1 after 0.84.0; 31.2 after 29.5 |
{#plans-replaced-table}

## Freeze list as it stood before the rewrite {#freeze-2026-11-15}

Item 1 is finished: 0.84.0 replaced 0.83.1 (L119), released `cab0a7d`, deployed `fb6e339`, live
AC-6 recount 0 at `4c6a0c6`. Item 2's order was replaced by L118, and its duckdb step is done.
Item 4 gained bug-255 and 31.6 (Q30 = a). Item 5 was amended by L128 (plan-10's dedupe moved
post-mod; G22, G30, G32 and the `rel:` probe admitted; the plan-24 freshness revision added as
the last step). Item 3 is shown for context.

1. **0.83.1** (bug-241 + bug-240 + L112/L114) — ship, deploy, live AC-6 recount.
2. **Plan-29** code quality (29.1 → 29.4 → 29.5 → 29.2 ∥ 29.3 → 29.6), then `.venv-eval` duckdb 1.5.3.
3. **Plan-30** adjacency + bitmap materialisation (30.0-30.5), plus **30.6** edge-type value
   measurement ([[plan-30-materialisation#t6]]).
4. **Plan-31** pre-mod loose ends ([[plan-31-pre-mod-loose-ends]]): 31.1 bug-244, 31.2 bug-107 +
   bug-247, 31.3 the bug-242 ledger-anchor guard, 31.4 retire the standing lint warnings, 31.5 the
   scan-prompt injection measured per block, then cut and tightened (Q27 = b).
5. **From the L106 queue** (the user, Q28 = a, 2026-11-15; [[freeze-triage-2026-11-15]]):
   T2 memory organisation (26.5 → 26.7 → 26.6 R3 → 26.8 → 26.9 ∥ plan-27); bug-218; 25.2, 25.3,
   10.3; T4 bounded writes (bug-185 → 23.2 → 23.1 → 23.3 ∥ 23.5); T3 injection dedup (10.5 → 10.6
   → 10.4 → 10.2; 21.2 → 21.4), after 31.5; 21.5 phase M; 22.6 R4 folded into 31.2.

## Sequence rationale (the whole `#sequence` section) {#sequence}

Removed whole: the order now lives in the POP's `#queue`.

**Override (user, 2026-11-08, session 8d9a255f): cliquedb's field-report bugs land BEFORE the mod transition.** Order: (1) close task 3.7 (merge + release); (2) bug-164 (recall hook overflow), bug-165 (bare-ack prompt noise), bug-166 (STM junk topics + stale helix line), bug-167 (BRE `\|`) — the consumer-visible defects in [[bug_registry#registry]], cliquedb's priority order; (3) only then plan-24 (spec r7 → approval → 24.0/24.1). Why: the shell-hook surface is what every project runs today, and the mod is weeks out; fixing what the consumer sees now is not throwaway, since recall budgeting and prompt gating are verb-side logic the mod reuses. {#override-2026-11-08}

**Amended (user, 2026-11-08, same session): the memory-layer fixes land BEFORE the cliquedb bugs.** Order: (1) task 3.7; (2) plan-26 memory-layer organisation (save-states into a `savestates/` subfolder — writer + reader + migration, since `handoff.py` writes and globs the top level; compile subject-label quality; MEMORY.md grouped by subject; organisation by TYPE/lifecycle in folders, topic by derived subjects, never topic folders); (3) plan-27 roll plan-26 out to every other project's memory dir (18 non-empty dirs, 130 save-states; cliquedb last, at its session boundary); (4) plan-25 cliquedb bugs 164-167; (5) plan-24. {#override-2026-11-08b}

**Goal set (user, 2026-11-09, session 7aea273d): finish every item ahead of plan-24, and bug-177 + bug-179 join the queue.** Before plan-24 starts: (1) task 3.7 merged + released; (2) bug-178 (one bulk-write helper) merged + released, one version bump per merge, serialised with 3.7; (3) plan-26 built + deployed + 26.8 rollout; (4) plan-27; (5) plan-25 (spec review r3 started now, in parallel, because it is the critical path); (6) **bug-177** (hook writes blocked behind a long writer) — owned by plan-23 task 23.1, so 23.1 is pulled forward into this queue, with **bug-182** (the scan-prompt overrun; measure first) as part of bug-177's original scope; (7) **bug-179** (lint accepts several anchors per line, the store ingester registers only the first) — needs a short task spec: make lint and ingester agree. Steps the plans gate on the user stay gated: 26.8 MEMORY-RULES apply, 27.2a conversions, every announced live step, cliquedb at its acknowledged session boundary. {#goal-2026-11-09}

**Progress 2026-11-09 (evening):** (1) task 3.7 merged `91ddbe0` (ch-bsd r7 GO), released + deployed 0.81.0; (2) bug-178 merged `76ec748`, released + deployed 0.81.1 (hub + 8 daemons on 0.81.1, hooks in sync). bug-183 fixed (memory lint hook wired, user-level). bug-179 approved `26d36f4` (viascope consent) and GREEN in littlebig clones (gmd `efb514a`, refmatrix `44c6196`); landing (viascope split → upstream → merge) waits on its ch-bsd audit. New rows: bug-187 (fixed), bug-188 (float knobs), bug-189 (streak-end test). Next: plan-26 → bug-185 → 23.2 → 23.1 → 23.3 ∥ 23.5; plan-25 and plan-27 after their dependencies. {#goal-2026-11-09-progress}

**Decisions + progress 2026-11-10 (user, session 7aea273d):** (a) AC-6 fixture: merge now — `ac6-fixture` merged `69ecb21`, bug-156 fixed, AC-6 now RED only on bug-196 (renumbered from the branch's colliding bug-137); (b) `rmx_bus_pub`: split the field — new `about` message field, `project` transport-only under 25.1 R10 (`d6e0ec1`); (c) bug-191: merge the branch — `wave0-spec-reviews` merged `9eaf00b`, lint gate exit 0; (d) littlebig: the 23 merged clones go (user runs the script), store-copy scratch kept. 26.1 follow-up merged `25af9ca` (ch-bsd r4 GO); bug-193 fixed, its restore is bug-195 (in build); 26.6 r1 remedy in build. {#goal-2026-11-10-progress}

**Scope decisions (user, 2026-11-09, session 7aea273d):** (a) plan-23 tasks **23.3** (sync yields between files) and **23.5** (read-path and holder bounds, incl. the `memory_compile` hold item R9) join the pre-plan-24 goal — they bound the lock holders bug-177's queue only works around, together with **bug-185's bulk GMD ingest** (the measured holder; added 2026-11-09 by [[bsd-plan23-3-5-freshness-62a2465#b1]]); (b) **bug-181** (MCP `project=` that resolves nothing silently reads the cwd store) is folded into plan-25 task **25.1**, which removes plan-25's last approval blocker. {#goal-2026-11-09-scope}

**Queued re-measure (plan-25 r4, 2026-11-09):** bug-174 / task 25.5 R3 re-runs when `rmx telemetry --agent-usage` shows ≥ 30 `bre_meta_literal` grep rows (M ≥ 30) or on 2026-12-31, whichever comes first; the 25.5 R4 bands decide again, unchanged ([[plan-25-cliquedb-field-report#rev-round-4]]). {#queue-bug174-remeasure}

**Queued exploration (user, 2026-11-13, session f0521bff): the handhold outcome experiment** ([[exploration-handhold-outcome-experiment]]) runs after the user's decision on task 21.5. The 21.5 measurements (R12 pilot, term/clique, relation gaps; all provisional, ch-bsd pending) showed ambient push injection is mostly unused and topical overlap is not use; the experiment tests the charter itself — push / boundary / pull arms against pre-registered orientation-cost, churn, re-derivation and repeated-mistake outcomes. bug-216 (GMD `rel:` edges missing from `entity_links`) lands before its arm-A baseline. {#queue-handhold-outcome-experiment}

**Current order (2026-10-19, user-requested fold of plans 1-15): [[plan-review-2026-10-14#t11-folded-waves]], amending [[plan-review-2026-10-14#t10-waves]] for EVERY wave** (bug-105 hotfix first; Wave 1 starts with 23.0 ∥ 23.4). Superseded: (2026-10-07) [[plan-review-2026-10-07#order]]. The numbered rationale below is historical.


1. **deploy-runtime** first — until `rmx` runs the deploy tree, every later "deploy + verify" step is fiction.
2. **hooks-reproducible** — the user's first irritation; also decides how PreCompact calls save-state (feeds plan 5).
3. **verbs-parity** — the user's second irritation; moves recall semantics where both surfaces reach them.
4. **daemon-resilience** — a read must never kill the daemon; in-band index repair; watchdog grace; orderly loop.
5. **memory-bridge-complete** — coverage, overlap, real tests (depends on plan 2's PreCompact decision).
6. **deferrals-docs-benchmark** — cleanup chunk: stale prose, generated docs, artifact, registries, perma-red test.
7. **longmemeval** — an outside-comparable memory-retrieval number on the production path; also the
   measuring stick for plan 8, which is otherwise unfalsifiable.
8. **derived-coverage-notes** (briefs) — the store says what it has; nothing says what it lacks. Depends on 7 for
   evidence that a coverage note predicts a retrieval miss.
9. **context-cost-telemetry** — rmx measured its own retrieval quality and never its own cost. Three hooks fire
   every prompt and nothing said whether they spent 400 bytes or 40 KB of the window they were enriching.
10. **injection-dedup** — scan-prompt re-pays for context the turn may already hold. Task 10.1 is a
    PRE-REGISTERED measurement that decides whether 10.2/10.3 are built at all; a result under the
    threshold ships as a negative finding, not as a lowered bar.

11. **grep-learning-measurement** — the grep→graph teach has run for weeks with its COST measured and
    its BENEFIT uninstrumented: `query.log` never recorded whether the index or the tool floor answered a
    call. Task 14.1 ships that field, 14.2/14.3 give the loop an off switch the hook also obeys, and 14.4
    replays the real workload against both arms against a PRE-REGISTERED threshold.

12. **derive-impact-tracking** — bug-039's stamp says WHICH CODE built the graph; it cannot say what a
    change DID. One hash over three whole modules flagged this store because a READ method was added to
    `store.py`, the stamp upserts so there is no history to compare against, and nothing records what a
    derive produced. Per-pass hashes, an append-only history with the counts, and `rmx derive log/diff`.

Each plan ends with `@ch-bsd` over its commit range; remedy → re-review until CLEAN before the next plan starts.

## Status lifecycle wording replaced on 2026-11-15 {#status-lifecycle-2026-10}

```
drafting → approved → in-progress → completed
```

- **drafting** — being designed; no task specs yet.
- **approved** — every task has a written spec under `workflow/plans/<plan>-tasks/`; ready to build.
- **in-progress** — implementation underway.
- **completed** — done; kept in place with `status: completed` (not moved to an archive dir).

Set the stage by editing `metadata.status` in the plan's frontmatter **and** the Status column
above. Files stay put; links never rot.

## Bookkeeping done: POP rewrite and archive (2026-11-15) {#archive-2026-11-15}

The user, 2026-11-15: "the source of truth must be the POP" and "archive any other doc that acts
as an alternate source of truth". In flight: the POP rewrite (corrected `#plans` rows; one
`plan-of-plans#queue` to mod start), compiled by arch-triage from the agreed decisions. When it lands, in the
same commit: `plan-review-2026-10-07`, `plan-review-2026-10-14`, [[plan-review-2026-11-13]], the
three `plan-review-fable-2026-11-14-*` reviews, both freeze triages, triage-3 and
`workflow-practice-review-2026-11-15` move to `workflow/archive/` with an ARCHIVED banner and
`status: archived` (ids unchanged, so links hold); `handoff.md`'s queue becomes a pointer to
`plan-of-plans#queue`. [[open-questions]] (Q1-Q22, history) is archived with them. Rulings, decisions and questions live in [[plan-of-plans#ledgers]]. {#archive-2026-11-15-body}

Done in one commit: the POP body replaced by arch-triage's draft (`triage-3` `d3550c9`, against `8b80f1d`), the removed content appended above, 16 files' links to the removed `#sequence` anchors repointed here, the eleven docs moved to `workflow/archive/` with a banner and `status: archived`, and `handoff.md`'s queue replaced by a pointer.

## POP bookkeeping by L231, 2026-11-24 {#l231-bookkeeping-2026-11-24}

L231 (3) ordered one POP commit: L226's queue rewrite, finished rows moved here, Q54-Q64
(and Q65, answered by L232) archived, `approved` reworded to Q55 = a, `#freeze-specs` made current, "merged" said as
"specs merged" where only specs merged, R1 trimmed to what has not shipped, row 4 with 29.4d,
row 16 without ch-bsd rounds, and route rows for bug-317 and the MB1d GATE. Every merge sha
named below was checked with `git merge-base --is-ancestor <sha> master` at `44897cfa`.
Local POP links in the moved rows are written as `plan-of-plans#…` so they resolve here.
{#l231-bookkeeping-lead}

rel: derives-from -> [[admitted-audit-2026-11-24#contradictions]]
rel: derives-from -> [[plan-32-retriage-2026-11-24#rows]]

## Queue and release rows replaced by the L226 rewrite, as they stood {#queue-replaced-l226}

Rows I1, H1, 12, 14 and 16 were rewritten to the accepted re-triage (L226); rows A1, 4, 5 and 9
had text replaced (A1's user gate; row 4's title; rows 5 and 9 "merged" → "specs merged").
The other rows gained a note and L226 in place; nothing in them was removed. Before:

| # | work, in order | lane | waits on | user gate | state | evidence |
|---|---|---|---|---|---|---|
| I1 | **Plan-32 instruction architecture** (L214): census of every rule → type T1-T10 and target mechanism; ADR on Fable with the pre-mod queue re-triage (rows 12, 14, 15, plan-19); then builds in value order (T1 enforcement, T3 skills + trigger injection, T4 checks, T2 path rules, usage telemetry, shrink always-on) | P, then T | B1 for the agent-file edits | the re-triage decisions are the user's, row by row | approved; **census merged** `c5051951` (205 rules: 28 delivered automatically, 85 recall-only, 105 stated twice+, 19 contradictions, always-on 62 KB); **ADR 0007 (Proposed) + re-triage merged** `6ca154f6` (arch-instr `354a9583`): enforce > inject at trigger > one always-on line, recall never a rule's only delivery; one generated dispatcher per event, no `allow` from a hook (a `gate` mode instead), inject-once on 10.3's marker, always-on 62 KB → ≤ 10 KB; builds I1.a-I1.h (contradiction edits, substrate + probes P1-P10, T1 denies, T3 skills, T4 checks, T7 agent-start, T2 rules, shrink last). Q55-Q58 answered (L221); ADR amended for L219 (composition, H1.a-H1.g, doc-checked facts: no hook `allow`, P1/P6 gate inject and path-keyed skills, plugins cannot carry rules); **ADR 0007 Accepted** (L226); every user call decided (L221-L228); next: I1.a (contradiction edits, docs) and I1.b spec (substrate + probes P1-P10 + 10.3) | L214, L220, L221 |
| H1 | **cat-herder into `src/refmatrix/templates/`** (L214, merge ruled): reconcile the 9 doubly-shipped files, grow templates + parity gate, `rmx template diff\|upgrade`, roll out to the 9 consumers, archive cat-herder; F6, F2 folded; distribution re-checked against the plugin in I1's ADR | P, then T | B1; I1's ADR | — | admitted | L214; [[refmatrix/cat-herder-merge-2026-11-24]] |
| A1 | **Agent messaging** (L179): (a) diagnose bug-275 (the hub-bus channel push on Claude Code 2.1.325); (b) the agent→lead post for isolated agents (unix-socket HTTP, group `rmxagents`, per-agent token, `agent:<label>` only), replacing the `REPORT.md` poll; (c) the lead→agent subscribe only if (a) revives the push | lead (a); T (b, c) | — | (c) waits on (a) | admitted (L179); **(a) diagnosed 2026-11-18 (docs, not yet re-probed):** the 2026-11-15 probe passed BOTH `--channels server:refmatrix` and `--dangerously-load-development-channels server:refmatrix`; the docs: the bypass is per-entry, a bare `server:` entry is accepted only by the dev flag, so the `--channels` entry was refused (the startup panel's 'server: entries need --dangerously-load-development-channels'); and `-p` ignores the dev flag, so the headless half could never register. The v2 runtime's refusal of servers negotiating MCP revision 2026-07-28 does not apply (`mcp.py` answers `2024-11-05`). **Re-probed 2026-11-18: the push works on 2.1.327** with the dev flag alone, interactive, the project MCP server approved (its prompt defaults to 'Continue without'); bug-275 fixed by procedure. So (c) is live again: isolated agents can be pushed to once their MCP server can reach the hub bus (`rmxtestN` cannot open `hub.sock`, 0600), which is what (b)'s restricted socket would give; bug-288 (the bridge echoes a session's own publications) goes with it | Q50; L179; bug-275 |
| 4 | **29.4 stage 5: T0.7** — the clean run on the runner. It is 29.5's baseline and it closes plans 6, 7, 8 and 15. One release point follows | T | 2, 3, M1 | none of its own; a hook-drift stop is cleared only by an install window | approved | [[task-t0-suite-trust-sweep#r7-4]]; [[task-29.4-suite-health#r10]] |
| 5 | **Plan-31, the items that do not wait for plan-29:** 31.5 step 0 first (the full-payload capture runs to 400 prompts, plan-31 D2), then 31.3, 31.4, 31.1 (bug-244, bug-255, bug-258) and then 31.6 (bug-251, bug-257; after 31.1, both edit `ingest_gmd.py`) | T, beside 1-4 | its specs approved (L125) | 31.4 changes the upstream GMD linter and one MEMORY-RULES line (plan-31 D10, decided). Any fleet re-derive or reingest 31.6 needs goes to the user (L125) | **31.5 / 31.3 / 31.4 approved and merged** (bsd r1 DIRTY → L133, r2 MEH-only GO → L140; D1-D10 decided; D7 applied); 31.1 / 31.6 approved and merged (bsd r1 → L139, r2 → L147, r3 MEH-only GO → L149); **31.5 release A merged `655fad9f` + `ba74fe5f`** (bsd-315 r1 DIRTY 0B/4S/6M, [[bsd-315-r1-51bbdfb]] → L178 fold; 11/11 mutations killed; merged-master verify on the mini, 182 files: 3143 passed, 5 failed = bug-281/282 mini-only ×3 + bug-284's stale README hooks table ×2, fixed `10dff1fa`); for R1, not deployed | L125, L132, L133, L140; [[plan-of-plans#decisions]]; [[plan-31-pre-mod-loose-ends#order]] |
| 9 | **31.2** purge, vacuum and replay agree about learned evidence (bug-107, bug-247, bug-259, bug-260), with 22.6 R4 | T | 7 | the store write for the existing orphaned rows (plan-31 D14) is the lead's, announced and backed up | **approved and merged** (L149; D14's reading conditional on Q38) | L132; [[plan-of-plans#decisions]]; [[plan-of-plans#flags]] F5 |
| 12 | **Hook-side items kept before the mod:** 10.3 (the compaction marker); 25.3's STM half (no dependency); 25.2 (built only if its R0 replay passes L34's bands, else not built, L43) → 25.3's helix half (after 25.2 and 10.3) | T | 8; 25.2's R0 waits on M3 | 10.3's new PreCompact entry reaches live stores only through an install window of its own (25.1b's window is post-mod) | approved | L16, L19, L30, L34, L41, L43, L54; [[task-25.2-thin-prompt-gate#r0]] |
| 14 | **T3, after 31.5:** 31.5 steps 1-3 (measure each block's use, then cut and tighten) → 21.2 → 21.4 | T | 5's capture; 12 | an install window for 21.4 R4 (the windows its spec names, 10.4's and 16.3's, are post-mod); the user approves 21.4's drafted question set | approved | Q27 = b; L51; [[plan-31-pre-mod-loose-ends#t5]] |
| 16 | **The plan-24 freshness revision, to approval** — the last pre-mod step. Its evidence is 31.5, 21.5 phase M and 30.6. It records D1 as superseded (D-Q5), moves the tool-event builder into 24.6, adds the 24.8 R5 rows, and re-probes on the current Claude Code | P, then ch-bsd spec rounds | 10, 14, 15; and the tree is final (8, 10) | the user's decisions on what the rounds leave open | not started; plan-24 is `drafting` | L128, L129; [[plan-of-plans#flags]]; [[plan-24-mod-transport]] |
{#queue-replaced-l226-table}

| release | holds | fixed by |
|---|---|---|
| R1 | 29.4 stages 2-5 (T0.2 to T0.8), with plan-31's early items: 31.5 step 0, 31.3, 31.4, 31.1, 31.6; **the Stop-hook promote bound 5 s → 8 s** (`e2c26ee`, already on master; the user: "the timeout change can ship with r1"), which changes a hook command, so the deploy re-installs hooks across the fleet (`rmx install-hooks --apply` per repo, then `--check`); **the storage caps** in `pyproject.toml` (L172) | 29.4 has one release point, after stage 5 ([[task-29.4-suite-health#r10]]). 31.5's capture count starts at this deploy |
| R6 | plan-30 release C (30.4), with 10.3, 25.2, 25.3 and 26.9 | one install window for 10.3's PreCompact entry; bug-182's overruns are re-counted after C (L128) |
| R8 | bug-218 R1-R7, with 31.5's cut, 21.2 and 21.4 | bug-218 needs bug-185 merged; one install window for 21.4 R4; bug-218's re-orientation has its own go |
{#releases-replaced-l226-table}

| task | status | what it is | where | evidence |
|---|---|---|---|---|
| [[task-agent-start-context]] | drafting | A generated agent-start hook (Q15) | post-mod ([[plan-of-plans#post-mod]]) | L85 |
{#standalone-replaced-l226-table}

## Wording replaced by L231 (3) {#wording-replaced-l231}

`#status-lifecycle`, before:

- **approved** — every task has a written spec under `workflow/plans/<plan>-tasks/`; ready to build.

`#notes`, before:

- A plan is **approved** only when every task in it has a written spec under
  `workflow/plans/<plan>-tasks/`.

`#freeze-specs`, the sentence replaced: Every freeze item except 30.6 and plan-31 now has an approved spec on master.

`#queue-notes`, the install-window bullet before:

- **Install windows are user-gated and batched** where they fall together: 10.3's PreCompact
  entry and 21.4 R4.

`#post-mod`, the bullet removed (the work moved into I1, L226) and the L106 bullet's head
before:

- **Injection presentation work beyond plan-31 31.5** — the mod changes how context is delivered;
  tool-keyed rules are its design input ([[design-note-tool-keyed-context-2026-11-15]]).
- **From the L106 queue (Q28 = a):** compaction-as-handoff, agent-start context, 25.1b (new hook
  features; the mod replaces the hook surface); …

{#wording-replaced-l231-body}
