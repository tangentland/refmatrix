---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-30, saved ~18:10 PST (session 32c160d3, its fourth save). **The user's weekly
usage went in one day** ([[feedback_usage_budget_lead_context]]): this session's own context was
the biggest cost. **Next session: start fresh, keep turns few, dispatch builders and runners on
Sonnet (L405).** The user: "pull out the stops to get to the mod work - whatever breaks will be
picked up once the mod transition takes place" (L407). The previous handoff is archived as
[[handoff-028-9080ba4d-0891-window1]].

rel: supersedes -> [[handoff-028-9080ba4d-0891-window1]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z).
Restore by re-issuing `/goal finish the required work to get to the beginning of the mod work`.
{#active-goal-body}

**Scope, as cut today (L407):** release 0.90.2 (now holding 26.7, H1.c3, process v2 with the test
fold, and 1k), deploy it, then mod start (POP row 6, plan-24 approved, L365). 0.90.3 then
carries 1l (packaged chain) and 1m (agent run limits) with only the change set's tests (no bsd, no full suite, L412); 1f and 3 (I1.g
GREEN + window 2) are post-mod (L407, L408). {#scope}

**Done when** 0.90.2 is deployed and mod start (row 6) begins. {#done-when}

**Position.**
- **0.90.1 deployed** 14:39-14:50 over 0.89.1 (L397); fleet hooks applied; backups at
  `/Volumes/littlebig/refmatrix-backup-0901-20261130-1438`.
- **0.90.2: next is the cut.** master `610ac968` holds its scope. The version bump was held by the
  version gate (its checklist shown) and never retried: retry `sed` on `pyproject.toml` and
  `src/refmatrix/__init__.py` (0.90.1 → 0.90.2), step 1b (OPEN.md walk; 0902-r1-B1 does not hold,
  L406), counts and `bsd-tally` in the body, a short flow line. **No full suite for 0.90.2** (L408; none before the mod, L412). Then deploy by `release-deploy`, but do
  **not** `install-hooks --apply` in the dev tree (bug-441's blocking commit-msg, L406). No bsd
  pass (L406, L407).
- **Hooks in this dev tree** now render 1k's `rmx handoff nudge` and `--focus-top`, which deployed
  0.90.1 lacks: hook errors until 0.90.2 deploys (accepted, L407).
- **Reingests** (the user asked): 6 of 7 stores done (atlftpd, orderly, atldb clean; cliquet,
  viascope, cliquedb main clean, their sessions partitions still flagged: one bug row owed); the
  dev-tree store was still running at save (started 15:27, log
  `workflow/review-output/reingest-0901/refmatrix.log`); global store skipped (bug-449).
- **bsd-0902** ran anyway (persisted [[bsd-0902-c4e81660]]): NO-GO, bug-454..459; under L406 none
  is pulled in. {#position}

**Pending user decisions:**
1. Row 1m's spec (spec-1m `102ded92`) for approval; Q170 (active minutes, rec) and Q171 (build lane
   runs 20, rec). It is in 0.90.3 (L408).
2. Effort lower for builders and reviewers (not yet answered). Compaction is now at 55% (L408).
{#pending}

**Agents at save time:** none running. bsd-0902, green-1k, red-1k, spec-1m, spec-1k are done and
idle; build-1j4 was stopped (its work merged). Their briefs are in `workflow/agents/`. The reingest
is a shell job, not an agent. {#agents}

## This session {#did}

- **Merged:** process v2 texts and checks (build-1j, `ca2d2d1d`), the test fold and cut (build-1j4,
  `831a59b6`), the 1k spec, 1k (green-1k, `610ac968`).
- **Released and deployed:** 0.90.1.
- **Rulings L393-L407:** compaction gets the whole save-state and recall-state; POP bookkeeping
  (bugs-only and deployed rows archived, a `release` column); go / no-go before the cut; agent
  run limits; one full suite then targeted re-tests; Sonnet builders and runners; no bsd for
  0.90.2/0.90.3; straight to the mod.
- **Bugs:** 447-459. **Fixed:** bug-436 (python310 on the mini). {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `/recall-state`; this file; [[plan-of-plans#queue]].
2. Cut 0.90.2 as in `#position` (no full suite, L408); deploy on the user's go.
3. Then mod start (row 6).

{#resume-body}
