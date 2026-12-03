---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-12-02, saved ~12:40 PST (session 2809b002, after a compaction; a full save, committed;
no deploy: the next release waits on 0904-CF1 and its go / no-go).
The previous handoff is archived as [[handoff-029-32c160d3-mod-start]].

rel: supersedes -> [[handoff-029-32c160d3-mod-start]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[plan-of-plans#bug-groups]]
rel: depends-on -> [[process-v2]]

## Active goal {#active-goal}

**No active goal.** The mod-start goal was met and cleared by the user (L424); if it still shows
as set, a bare `/goal` clears it. {#active-goal-body}

**Position (2026-12-02 ~12:40, session 2809b002; a full save, committed).** 0.90.4 is deployed;
master runs ahead of it. [[plan-of-plans#queue]] holds the rows; L437-L455 are this session's
rulings; Q188-Q202 answered, none open (next Q203).
- **Merged this session:** 24.3 (`beb27afa`), 26.10 (`47a4bb64`), ADR 0007 `#amend-13`, fix-499
  (`6abd3d89`, bug-499), **24.4** (`85bdad24`: the generated mod surface; 24.5 next), **fix-498**
  (`d927711a`: bug-498, bug-500; bsd-fix498 no BULLSHIT, S1 and S3 folded as code `2e05dfc6`).
  26.10 still needs the release after 0.90.4, the live map (backup first, D6 step 4), the Q193
  line in `~/.claude/MEMORY-RULES.md`, then L373's marker.
- **The next release** (after 0.90.4) holds 0904-CF1 (bug-497 folded in, L445), row 1n (done:
  bug-498, bug-499, bug-500), 24.4 and 26.10. fix-498 and fix-499 both changed `daemon.py`; the
  combined code is first run by the release's full suite.
- **Row 1o / plan-33** ([[plan-33-consolidation-and-gc]], `drafting`; L444, L449-L455): 33.1
  (stop no-op writes, bug-515 + bug-517) first, pre-mod after the next release; telemetry 60
  days with rollups (L450), **every STM ring kept** (L454); the catalog backlog by a hand
  `rmx compact` after 33.1 (L449); 33.4 is a `facts.log` checkpoint + segments (L455),
  **perf-checkpoint measuring**. Backups pruned to 0.90.4 + 0.90.3 (L453, 24.9 GiB freed); the
  mod's first release takes a full backup, kept until the user releases it (L452,
  `release-deploy` step 0a).
- Bug rows this session: bug-493..525 (bug-505..511 from bsd-fix498, bug-512..514 from 24.4,
  bug-515..525 from the inventory). bug-492 still holds (do not `install-hooks --apply` the dev
  tree with the deploy build).
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** none. The user starts 33.1 after the `/clear`. {#pending}

**Agents at save time** (littlebig clones, briefs in `workflow/agents/<name>.md`): perf-checkpoint
(ch-performance-tuner, read-only measurement for 33.4, clone `refmatrix-perf-checkpoint`, branch
`perf-checkpoint`, base `9aa95275`; artifact `workflow/measurements/factslog-checkpoint-2026-12-02.md`
on its branch). Every other agent of this session is done and merged or done with nothing to
merge. {#agents}

## This session {#did}

- Recall-state; 26.10 and 24.3 built and merged; 24.4 RED, rulings, GREEN, merged; the user's "why
  are they slow" led to perf-slowverbs and fix-498/499 (L447), each reviewed by a changeset
  ch-bsd (L448) and merged; the user opened log/event consolidation and GC (L444): the
  inventory, plan-33 and its answers (L449-L455), the backup prune, perf-checkpoint. {#did-body}

## Resume {#resume}

1. Read the compaction handoff file if named; `ListAgents`; this file's `#agents`.
2. **Plan-33 33.1** (the user, 2026-12-02: "we'll start 33.1 after a clear"): stop no-op writes
   (bug-515, bug-517; inventory `#c1`, `#c4`). Write its one-page spec with its RED test list
   (ch-architect, Opus), then RED and GREEN in separate hands; it ships pre-mod after the next
   release (L449).
3. perf-checkpoint reports: read the measurement, merge it, then 33.4's spec from its numbers.
4. Then: 0904-CF1's spec (holds the next release; bug-497 is in it), the next release, the live
   feedback map and marker (26.10 D6 step 4, L373); after 33.1 deploys, the hand `rmx compact`
   per store that pays (L449; announced, backed up first).

{#resume-body}
