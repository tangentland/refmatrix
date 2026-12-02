---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-01, saved ~20:15 PST (session 40f5047c, after a /clear of cf34d853; a **triggered** save
at 85% of the context: nothing committed or deployed by the save itself; this file is uncommitted).
The previous handoff is archived as [[handoff-029-32c160d3-mod-start]].

rel: supersedes -> [[handoff-029-32c160d3-mod-start]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-of-plans#bug-groups]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**No active goal.** The mod-start goal was met and cleared by the user (L424); if it still shows
as set, a bare `/goal` clears it. {#active-goal-body}

**Position (2026-12-01, session 40f5047c).** [[plan-of-plans#queue]] row R4 holds the release's
state cell by cell; rows 1g and 7a are new (L427).
- **0.90.4 (cut from 0.90.3 on `rel-0904`, clone `/Volumes/littlebig/refmatrix-rel-0904`):**
  - The fix round is done: red-0904fix, then green-0904fix (`70018e09`), then confirm-0904fix
    NO-GO ([[bsd-0904-confirm-a9453124]]: B1 fixed, B2 open at global scope), then the L430
    fold (`12fab8f1`).
  - Merged into `rel-0904` as `070c35f1`; the GMD links fixed in `aed86ff1`; **cut `6346b38a`**.
  - No full suite (L431). The change set at `6346b38a` (`workflow/review-output/rel-0904-changeset.log`)
    gave 9 failed and 2285 passed:
    - 3 new from the switch: `test_docs_generated` x2 (the cli tree has no `rmx switch`) and
      `test_hint_census_ratchet[ratchet]` (switch hints outside a class table). Master has the
      same 3.
    - 6 already in 0.90.3: bug-479 x2, bug-282 x2 (mini only), bug-489, bug-490.
  - **L432 (Q185 = a, "then deploy"):** green-0904fix folds the 3, on branch `fold-0904b` from
    `6346b38a` and on `green-0904fix-master`, then re-tests the failed tests and the touched
    files' tests. **The user's go to deploy is given** (L428, L432).
  - CLASS-FIX 0904-CF1 is deferred to the next release (L429).
- **Master** `42f4e479`:
  - Merged fix-487 (bug-487 fixed, `9879f7c4`: the stall is the parent transcript's unremoved
    `queue-operation` enqueue).
  - Logged bug-487..491 and Q180-Q185 / L427-L432.
  - `green-0904fix-master` (`a3cd3a9d`, plus the coming fold) is NOT merged yet.
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** none; the deploy has the user's go (L432). {#pending}

**Agents at save time** (name · type · branch · clone · base · artifact · brief):
- **green-0904fix** · ch-builder (GREEN, then the area owner's folds), Sonnet · `fold-0904b`
  (from `rel-0904` `6346b38a`) and `green-0904fix-master` (`a3cd3a9d`) ·
  `/Volumes/littlebig/refmatrix-green-0904fix` · fold commits, a SendMessage report, and the
  `_HINT_TABLES` entry for the lead to commit (the lead edits tests) · `workflow/agents/green-0904fix.md`
  (`#amend-l432`, limits lane_runs=10) · running. {#agents}

## This session {#did}

- Recall-state; RED/GREEN fix round for bsd-0904 and its confirm; folds L430 and L432; the 0.90.4
  cut; the change set gate instead of a full suite (L431); bug-487 found, measured (corrected by
  fix-487) and fixed; bug-488 (lane limit lockout), bug-491 (an undelivered report). {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file; POP row R4.
2. green-0904fix tabled the switch hints as `switches.SWITCH_LINES` (via `switch_line`) and asked for:
   the `_HINT_TABLES` entry `"switches.py:SWITCH_LINES": "test_scan_prompt_dedup.py::test_every_switch_hint_works"`
   and that test, which the LEAD writes (L418): cases derived from `switches.SWITCH_CLASSES`
   (`pauses-scan-prompt`, `marker-body`, `flip-unrecorded`), each route followed literally. Commit
   it on `fold-0904b` and `green-0904fix-master`, send green the shas; it re-tests; read both
   lane logs (verdict lines).
3. Merge `fold-0904b` into `rel-0904` (`--no-ff`). That gives a new release head; the version
   is already 0.90.4. Then merge `rel-0904` into master: master's copies win for the registry,
   the plan-of-plans and the fix-hooknoise brief. Then merge `green-0904fix-master` into master.
   Close 0904-B1 and B2 in OPEN.md once their shas are reachable from master.
4. Deploy (`release-deploy` `#checklist-deploy`):
   - `git -C ~/refmatrix status --short`;
   - `fetch origin rel-0904` + `merge --ff-only <head>` (never `pull origin master`);
   - `rmx daemon restart --relaunch`, `rmx version -v`, `rmx hub relaunch-fleet`;
   - install-hooks per fleet repo: the dev tree's `.claude/rmx-instructions.prefilter` drift was
     there before this session;
   - `/mcp` reconnect (mcp.py changed);
   - read the stderr log, back up, then the live check.
5. Then: CF1's spec (holds the next release); bug-488/489/490/491; bug-479, bug-480, bug-484;
   24.3's RED (row 6). Leftover: `/Users/rmxtest7/lane/runs.noindex/full-0904.9V1f`.

{#resume-body}
