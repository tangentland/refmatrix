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

**Position (2026-12-02, session 57db795b).** 0.90.4 is deployed and pushed; its row R4 is in
`workflow/finished/work.md`. [[plan-of-plans#queue]] holds what is next.
- **0.90.4 deployed** (`cd330a51`, cut from 0.90.3 on `rel-0904`): the L432 fold passed 234 on
  each branch; the deploy tree fast-forwarded from `ed83e448`; the daemon, the 8 fleet daemons and
  the hub run 0.90.4; fleet hooks in sync; 0 FatalException; backups
  `~/.refmatrix/backups/live-0904-20261202T021618`. Each client needs a `/mcp` reconnect
  (`mcp.py` changed).
- **Master** `9040beb0` merged `rel-0904` (version line 0.90.4, tree otherwise master's) after
  `6f99e67f` (`green-0904fix-master`). **Pushed** to `origin/main` with tag `v0.90.4` (L433).
- **bug-492:** the dev tree's hooks are generated from master and call `rmx handoff nudge` /
  `rmx handoff agent`, which 0.90.4 lacks; they fail until the next release from master. Do not
  `install-hooks --apply` the dev tree with the deploy build. bug-448 (deploy-tree checks on the
  ff) is `recurring`, seen 3.
- CLASS-FIX 0904-CF1 holds the next release (L429).
- **Caveman A/B (L435):** after 3 lead sessions with 20+ API messages, run
  `python3 workflow/measurements/caveman-2026-12-02/token_mix.py` and put k and the cost change
  to the user with `#bands`; ask how the rule's replies read.
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** none. {#pending}

**Agents at save time:** none running; green-0904fix reported done (L432). {#agents}

## This session {#did}

- Recall-state; RED/GREEN fix round for bsd-0904 and its confirm; folds L430 and L432; the 0.90.4
  cut; the change set gate instead of a full suite (L431); bug-487 found, measured (corrected by
  fix-487) and fixed; bug-488 (lane limit lockout), bug-491 (an undelivered report). {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file; POP row R4.
2. L432 fold state: green-0904fix's src + docs `f2e43274` (`fold-0904b`) / `10d2da92` (master port);
   the lead's test `test_every_switch_hint_works` + `_HINT_TABLES` entry `2f1152e1` (`fold-0904b`) /
   `123d1d8b` (`green-0904fix-master`). green-0904fix re-tests 4 files once per branch
   (test_docs_generated, test_hooks_reproducible, test_scan_prompt_dedup, test_learn_switch);
   read both lane logs (verdict lines).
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
