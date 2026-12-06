---
gmd: "0.1"
id: release-plan
title: "Release plan: the releases ahead"
tags: [planning, releases]
metadata:
  node_type: index
  created: 2026-11-26
  updated: 2026-12-06
---

# Release plan: the releases ahead {#root}

rel: part-of -> [[plan-of-plans]]
rel: depends-on -> [[orchestration#release]]
rel: depends-on -> [[ledger-rulings]]

Moved out of [[plan-of-plans#queue]] on 2026-11-26 (the user, 2026-11-26: "move the releases out as well"). The queue rows in [[plan-of-plans]] name the release each task ships in; this file holds the order, what each release holds, its gate and its state. A release that ships moves to [[pop-finished]] and is deleted here, in one commit. {#moved}

## Releases {#queue-releases}

**The order (L510, the user, 2026-12-06):** plan-24 completes first (0.92.0, then 0.93.0; L504),
then the bug-fix release with 29.5b (0.94.0), then row 7's releases. Nothing of 0.94.0 starts
before plan-24 completes (L504, L505). Every release here changes a shared path, so each is major
(`0.N.0`) and runs the `release-deploy` skill's `#checklist-release`: the go / no-go before the cut (L401),
step 1b's walk of [[bsd-open-findings]], the full suite once on merged `master` on `rmxtest7`,
compared by E line with the last release's log (L404), the tag `rmx--v<version>` by
`claude plugin tag mod` (L500 q4), then its `#checklist-deploy`. {#queue-releases-lead}

| release | holds | state | fixed by |
|---|---|---|---|
| **0.92.0** | plan-24's 24.5 (the mod core), 24.6 (context and observation), 24.7 (distribution), with everything merged since 0.91.0 ([[plan-of-plans#queue-state]]); the release pass's fixes 0920-B1..B3 (L503: B1 with bug-564, B2 with bug-567, B3's enforcing check bug-574) and its pull-ins bug-489, bug-565, bug-566, bug-569 to bug-572 | **cut** on `master` `725b7abc` (go by L503 once B1-B3 were fixed; confirm-0920 GO; step 1b: 5 closed, 14 open). L452's full backup taken (`/Volumes/littlebig/refmatrix-backup-mod-20261206-1123`: 81,616 files, 13 GB, 0 failed). **Gate running:** full-0920 on `rmxtest7` at `725b7abc`, compared by E line with `full-0910` (18 failed, 7,185 passed). **Next:** a second short go / no-go only on what the suite finds that the first list did not (L401), the tag, the deploy (`rmx mod enable`, `rmx mod status`; per fleet repo `install-hooks --apply --mod-guard prompt,tool,stop,rules`, `--force` where bug-562's refusal names it, backups first) | L476, L503; POP row 6 |
| **0.93.0** | 24.8 (retire MCP and retarget: Claude Code takes rmx through the mod and `.mcp.json` goes; `rmx mcp` stays for other MCP clients); its merge list is `workflow/implementation_summaries/task-24.8-merge-notes.md` (red-248's two `repo_guard` marks, the dev tree's re-render, two docs, two memories) | GREEN done (green-248 `bc4ac780`); **merges after 0.92.0's deploy** shows a mod row in `rmx mod status`. At the merge Claude Code sessions lose `claude/channel` bus pushes (the bus stays readable through `mcp__rmx__bus_read`); the wake comes with row 7 (L502). Its release pass is **plan-24's completion pass**; plan-24 goes `completed` after it | L501, L502, L510; POP row 6 |
| **0.94.0** | **row 6b, the bug-fix release (L504):** the triage of every open registry row (189 on 2026-12-06): a row a scheduled item can own is folded into it, a row in code row 7 rewrites is routed to row 7's specs (L505), the rest are grouped by code area into fix groups, one owner per area; plan-33 (row 1o) first, to cut overhead; [[plan-of-plans#queue-stale]] and [[plan-of-plans#queue-quiet]] (L506); row 3, I1.g's GREEN (L507); plan-34's 34.1 and 34.2 (L508); and one placement table for every waiting plan task (fold into row 7, its own release after row 7, or retire). **With row 29b (L509):** 29.5b, the `store.py` split by concern and D17's assessment of `daemon.py`, `verbs.py` and `ingest.py`, splitting those that pass | **queued:** starts when plan-24 completes; its scope is fixed at the triage. Row 7 and 29.5b are specced while 6b is built (L505, L509). Inside the release: 6b's fixes merge, then the full suite on merged `master` (6b's verification and 29b's baseline), then 29b's tool-made moves, then the full suite once more as the gate; one release pass, one deploy (L510) | L504-L510; POP rows 6b, 29b |
| **Row 7's releases** | the mod work (row 7, L361), fully specced before any of it is built; plan-34's slices 1b, 1c, 2b, 2c and 3-7 beside it, one slice per track at a time (L499, L508); the plan tasks 6b's triage places after row 7 | specced while 0.94.0 is built; built after it; grouped into releases when row 7's specs are approved | L361, L505, L508, L509 |

**Shipped:** 0.85.0 (R0) to 0.88.0 as they stood in
[[finished-pop-rewrites#release-plan-pre-mod]]; 0.90.1 to 0.90.4 in
[[finished-work#queue-finished-2026-11-30]] (R2, 29.5's lean move, shipped in 0.90.4); 0.91.0,
the mod's first release (tag `v0.91.0` = `e6626eeb`), deployed 2026-12-03. The pre-mod grouping
of post-mod tasks (R1, R3-R8) is replaced: row 6b's triage places each of those tasks again
(L127, L129), and the grouping as it stood is in the same finished section. {#queue-releases-shipped}

31.5's capture fallback (AC-0.17) is a setting, not a release (L140); its task is placed by row
6b's triage with the rest of plan-31. {#queue-releases-contingent}

A store-changing step runs one at a time, announced and backed up, after its release deploys
([[orchestration#release]]). {#queue-releases-body}

## 0.95.0 to 0.99.x and the 1.0.0 cut (L511; the table is Q238) {#proposed-1-0}

The lead's draft of 2026-12-06 (Q237), answered by L511. The release table below is built
from those answers and is not approved until Q238 is answered; row 6b's placement table fills
each release. {#proposed-1-0-lead}

**What 1.0.0 promises (L511 q1).** From 1.0.0 on, the mod's tools and events, the verbs, the CLI
and the store's on-disk format change only with a migration and a new major version. Until then
the move to the mod is one-way and may break both (row 7). The cut needs: every fleet repo on
the mod, with no shell hooks and no `.mcp.json` left; a fresh install from the marketplace
working for a clean user (a new `rmxtest` user on the mini); row 7's measured goal met (L423:
the agent pulls from rmx); **a performance optimization release shipped; every
measurement-dependent plan and task completed;** no open BULLSHIT, GATE or CLASS-FIX row and no
registry row without an owner; the README and `docs/` current; the full suite with 0 failed
outside strict xfails that name a bug. {#proposed-1-0-promise}

**What goes before 1.0.0 (L511 q2).** Whatever changes a surface or the on-disk format, since
1.0.0 freezes both; what only adds may follow it. Efficiency and the store come first, before
row 7's build, so rmx's own development gets the faster operations soonest. {#proposed-1-0-rule}

| release | theme | holds |
|---|---|---|
| **0.95.0** | efficiency: the performance release and the store's format | a profiling pass over rmx's hot paths on the product path (the mod's calls and hooks, recall, context, sync and ingest, daemon ops), measured before and after, and the fixes it finds; plan-30's materialisation (30.0-30.6 with G30); plan-23's bounded writes (23.4's measurement first); plan-18 and plan-17 if Q238 brings them in |
| **0.96.0** | graph integrity | G22 (after plan-30's release C, L128), bug-185, bug-218, 31.2 with 22.6 R4, 31.6; 29.2, 29.3; plan-22 if Q238 brings it in; plan-34 slices 4 and 7 |
| **0.97.0** | the mod work (row 7) | agents and the bus (agent definitions for every role, mod-registered agents and the `ch-` → `rmx-` rename, A1 (c)'s pane, `rmx_bus_wait` and the wake, row 7a's monitor); context delivery (the held hook-shaped specs, the handoff forms, I1.g or its row-7 form, L423's goal with scan-prompt retired if a candidate beats it); plan-34 slices 1b, 1c, 2b, 2c and 3 |
| **0.98.0** | memory, the fleet and the measurements | T2 (26.5, the 26.6 R3 residual, 26.8, 26.9) and plan-27's fleet rollout; plan-32's I1.f, I1.h, I1.i and H1.d-H1.g (H1.f takes the nine consumers to the mod); the measurement-dependent work (L511 q1): plan-7's closing runs (T0.6, T0.7), 21.5 phase M, G32, plan-28's paired series and the charter decision it feeds (G18), and plan-20 and plan-13 as Q238 decides; plan-34 slices 5 and 6 |
| **0.99.0** | the release candidate | no new feature: the registry drained to the cut's bar; the README and `docs/`; the fresh install from the marketplace; one ch-bsd pass over `v0.91.0..0.99.0`; the upgrade from every fleet store's version tested |
| **0.99.1-0.99.3** | the mop-up and the proving group (L511 q4) | fixes only, each deployed to the fleet; the soak is these releases, not a day count |
| **1.0.0** | the cut | the last 0.99.x, once it found no new BULLSHIT, GATE or data-loss bug; the tag `rmx--v1.0.0`; the user pushes |

Row 7 and 0.95.0 are the likeliest to need two releases. With four numbers for four themes, a
split means two themes share a release; the triage sizes each one to fit. {#proposed-1-0-table}

**The review for Q238 (L511 q3).** Each item the draft put after 1.0.0, with the lead's
recommendation. {#proposed-1-0-review}

| item | what it is and what it needs | recommendation |
|---|---|---|
| plan-7 (LongMemEval) | an outside benchmark number; tasks built, symbolic results reported; closes on T0.6's dense and fused re-run and T0.7 | before 1.0.0 by L511 q1 (0.98.0) |
| plan-28 (handhold outcome experiment) | the paired re-entry series; needs 10.2 (row 7), 21.5 phase M, G32 and bug-216 live; its report feeds the charter decision G18 | before 1.0.0 by L511 q1 (0.98.0) |
| plan-20 (concept similarity eval) | a read-only labelled evaluation of which signal may merge two concepts; 20.1 needs the user to review a 50-pair label sample; 20.2 runs after G22 | before 1.0.0 (0.98.0), with the user's label review |
| plan-13 (cross-partition sweep) | dormant since 2026-10-07; its question (should sessions join the sweep) needs a sessions gold set that does not exist | retire it; reopen it if a sessions gold set is ever built |
| plan-17 (nightly store maintenance) | 23.4, then 17.1 → 17.2 → 17.4 → 17.3 (user-gated); 17.2a, the nightly code-graph refresh, has an approved spec | before 1.0.0, in 0.95.0: it keeps stores lean and fresh without hand runs |
| plan-18 (DuckDB maintenance) | 18.2 and 18.3, the catalog reclaim (refused on a git-tracked catalog); 18.1's measurement is re-taken first | before 1.0.0, in 0.95.0 |
| plan-22 (audited removal and repair) | 22.1a → 22.2 → 22.5 ∥ 22.6 → 22.3, then 22.1 after 16.1; 22.6 R4 is built in 31.2; the plan names no schema change | before 1.0.0, in 0.96.0 with graph integrity |
| 22.4 and the two merge entry points | deferral rows waiting on plan-20's merge signal | follow plan-20's report |
| the ideas in [[plan-of-plans#post-mod-earlier]] | branch-aware GMD lint, generated frontmatter and anchors, a before/after node check on GMD edits, pre-split rows (plan-30's trigger), inline term introspection (`term...`); bug-248 and bug-250 are registry rows for 6b's triage | after 1.0.0: each only adds; pre-split rows keeps its plan-30 trigger |

{#proposed-1-0-review-body}
