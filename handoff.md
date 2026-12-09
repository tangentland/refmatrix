---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-09 (session 67d35b17, after a compaction; a full save by `/save-state`). The
previous handoff is archived as [[handoff-031-5228aee2-0931-deployed]].

rel: supersedes -> [[handoff-031-5228aee2-0931-deployed]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-34-negation]]

## Active goal {#active-goal}

**No active goal.** `finsih the mod/plugin development` was met 2026-12-07: plan-24 completed, 0.93.1
deployed, and `main` plus the tags `rmx--v0.92.0`, `rmx--v0.93.0`, `rmx--v0.93.1` pushed (the lead, on the
user's word, L590). {#active-goal-body}

- **Agents running:** none (2026-12-09, session 67d35b17). The background job is the lead's `rmx reingest --force --no-sessions` on this store, started 11:00; if the session ended before it finished, rerun it.
- **Idle, done today:** green-332, fix-667, fix-261, fix-541, txt-0940, bsd-0940, full-0940, fix-0940a, fix-0940b, fix-0940c, mrg-0940 (all merged or reported).
- **0.94.0 is deployed** (L624, `~/refmatrix` at `5f84891b`, fix-677 and fix-680 included); the deploy step's rest is in the 0.94.0 release row ([[releases]]) and POP row 6b ([[plan-of-plans#queue]]): the re-derive, 35.0's rebuild check, `claude plugin tag mod` at `5f84891b`.
- **Restart this session** (and every other session on the mod): it kept 0.93.2's verb hashes, so every rule fails open (bug-737, [[reference_restart_sessions_after_deploy]]).
- **Rulings this session:** L617-L624. Next L is L625; next bug bug-740 (bug-739: the littlebig cull orphaned bsd-350's worktrees).
- **Not this release:** plan-36 work and 0.95.0's fix groups start after the deploy step (L621, L622); `~/bin/claude-local`, `claude-qwen` and `claude-8888` run Claude Code on a local model ([[reference_local_model_launchers]]).

## This session {#did}

- Merged: CF2 (0930-CF1's class fix, `69b348ef`, bug-593 fixed) and bsd-cf2's report
  (`c45a7adf`; cf2-B1 and 0930-CF1 closed), 36.5's spec (approved, re-approved under L620:
  `9b75c133`, `e8d7cc76`), meas-struct's structure replay (`0923d3af`), chg-guards (bug-722,
  `f39797e8`, `7b81d73c`), fix-541 (bug-541, `cf5446f1`).
- Rulings L617-L622: 36.5 is the agent-start pack (L617); bug-541 fixed now, bug-677's fix
  merges at the deploy (L618); the start block measured at 4, 6 and 8 KB and the primer at the
  first tool call (L619, L620; B = 6 KB); bets, not verdicts, 36.9 and 36.10 back (L621);
  0.94.0 narrowed to ship this week (L622).
- meas-struct: neither structure block nor the relational form passes; SP-36.1 reaches 28, 32,
  37 of 89 at 4, 6, 8 KB against the unscoped block's 17, 27, 36.
- `~/bin/claude-local` written and tested (the local LM Studio model only). {#did-body}

## Loose ends {#loose-ends}

- 0.94.0's remaining steps are in [[plan-of-plans#queue]] row 6b's next and the releases row.
- bug-723 (the enqueue loop keeps the last exit status) waits for a second sighting (L599).
- The deploy runs the GMD re-derive for bug-667 (its command from fix-667) after `rmx ingest`.

## Resume {#resume}

1. `rmx recall-state`; read this file and [[plan-of-plans#queue]] rows 6b, 1o and 36.
2. Wait for green-332, fix-667 and fix-261; read each diff and merge; then the release pass.
3. The user pushes (commits ahead of `origin/main`; `git log origin/main..master`), and the tag
   after `claude plugin tag mod` at the release.

{#resume-body}
