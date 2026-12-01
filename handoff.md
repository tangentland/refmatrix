---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-01, saved ~10:20 PST (session 99ebb612; a **triggered** save at 85% of the context:
this save committed nothing and deployed nothing; this file and the archive are uncommitted). The
previous handoff is archived as [[handoff-029-32c160d3-mod-start]].

rel: supersedes -> [[handoff-029-32c160d3-mod-start]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-of-plans#bug-groups]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**No active goal.** The mod-start goal was met and cleared by the user (L424); if it still shows
as set, a bare `/goal` clears it. {#active-goal-body}

**Position (2026-12-01, session cf34d853).**
- **Merged to master this session:** fix-hooknoise (bug-473..476, `a73abd04`); bug-481/482
  (`83b238fd`); 24.2a (`17e754ef`); the scan-prompt switch (`94a80b97`, L423 (1)); 24.2
  (`2863a2f9`, bug-478 fixed). Ruled L425 (24.6 AC-11/AC-12). Logged bug-480, 483, 484, 485, 486;
  bug-397 seen 2; bug-479 widened (handoff.py).
- **Release 0.90.4 in progress (the user: only fix-hooknoise + the switch, from 0.90.3):** branch
  `rel-0904` in `/Volumes/littlebig/refmatrix-rel-0904`, tip `4eccd37d` (fix-hooknoise and
  bug-481/482 cherry-picked; the switch's gate PORTED into `cli/scan_cmds.py`). Targeted mini lane
  `rel-0904-targeted`: 445 passed. **bsd-0904: NO-GO** (2B/0G/3S/5M,
  [[bsd-0904-4eccd37d]]): 0904-B1 the curator dedupe drains unseen entries in-session; 0904-B2 the
  switch's unreadable-marker report goes to the hook's `/dev/null` (3rd sighting: PATTERN +
  CLASS-FIX row 0904-CF1). **L426** (Q177 confirmed, Q178 = a, Q179 = b): one RED/GREEN round on
  `rel-0904` for B1, B2, S1 (skip `<agent-message`, `<task-notification>`,
  `<cross-session-message` prompts), S2 (two false comments), S3 (pin "paused: nothing written");
  GREEN then ports it to master (with `verbs.scan_prompt`'s B2 twin). **red-0904fix in flight.**
  Then: green-0904fix (brief to write from RED's notes) → confirm on B1/B2 → the user's go →
  bump 0.90.4 on `rel-0904` → full suite (rmxtest7) → merge `rel-0904` into master → deploy tree
  `fetch origin rel-0904` + `merge --ff-only <sha>` (never `pull origin master`: master holds
  24.x). See [[project_release_0904_from_older_base]].
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`.
  Both run clean (2026-12-01). `stats-limits-review.py snapshot` taken 12-01 (868 rows): run it
  again by 12-06, and on 12-07 before `review`. Day 1: every limit `keep`. Window 1 at day 3:
  9 approved asks to judge, 0 declined. {#position}

**Pending user decisions:** none now; the 0.90.4 go comes after the fix round's confirm.
{#pending}

**Agents at save time** (name · type · branch · clone · base · artifact · brief):
- **red-0904fix** · ch-builder (RED), Sonnet · `red-0904fix` · `/Volumes/littlebig/refmatrix-red-0904fix`
  · `4eccd37d` · test commits + `workflow/implementation_summaries/red-0904fix-notes.md` ·
  `workflow/agents/red-0904fix.md` · running. {#agents}

## This session {#did}

- Recall-state; the four items (fix-hooknoise merge, green-242a merge, bug-480, the 12-07 stats
  smoke-run) and the scan-prompt switch; 24.2 GREEN dispatched and merged; the lead's test edits
  under L421 (7) (five for 24.2a, three for 24.2) and the launchd start-path test required of
  green-242; 0.90.4 cut started from 0.90.3 at the user's call. {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file; [[plan-of-plans#queue]] row R4.
2. red-0904fix reports: read its notes (full node ids + E lines) and lane log; brief
   green-0904fix (RED's tests unchanged; build on `rel-0904`, then a master branch with the port
   and `verbs.scan_prompt`'s B2 twin; S2's comments).
3. GREEN merged on `rel-0904`: confirm pass on 0904-B1/B2 only (bsd-pass `#confirm`), then the
   user's go / no-go.
4. On go: bump, full suite (rmxtest7), merge `rel-0904` into master, deploy as in #position;
   live check; close 0904-B1/B2 in OPEN.md with the fix shas.
5. Then: bug-479 (small fix), bug-480, bug-484 (small changes); 24.3's RED (row 6).

{#resume-body}
