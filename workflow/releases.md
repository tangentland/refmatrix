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
