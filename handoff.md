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

**Position (2026-12-03 ~15:20, session 845fc540; a triggered save, nothing committed by it).**
0.90.4 is deployed; master runs ahead of it. The user asked to release the memory/feedback work
(26.10); the release is cut from master (L456: it carries 24.0-24.4, 24.2a, 26.10, rows 1n, 1g, so
it is the mod's first release and takes L452's full backup). L456-L464 are this session's rulings;
Q203-Q212 answered (next Q213); L465 moves the code graph to tldr-code; L466 pulls in
row 1s (a GMD section verb; arch-1s writing its spec).
- **CF1 first (L456, POP row 1p):** spec approved and merged (L458, L460, `9069ec18`); RED
  red-cf1 done (`018e9218`, incl. the L462 fixture fixes); GREEN green-cf1 **merged** (`def8f700`; final run 184 passed, 1 = bug-493), ADR 0007
  `#amend-14` merged (`fb4ae5f9`); bsd-0910's pass done (`84d060c6`, [[bsd-0910-fb4ae5f9]]: DIRTY); **the user's go after
  0910-B1 is fixed (L467)**: next, B1's RED (a brief `workflow/agents/red-0910b1.md`) then GREEN, the
  lead fixes S3-S5's text, then bump 0.91.0, the full suite (`rmxtest7`), L452's full backup,
  the deploy, then 26.10's live steps.
- **Row 1q (nightly tldr refresh, a 17.2 slice):** spec approved and revised (L459, L461,
  `ff25a7c6`): `tldr warm` only, a new `ingest_call_graph_start` op; RED/GREEN after CF1.
- **Row 1r (bug-526):** llm-tldr's module-alias blind spot fixed by `scripts/patch-tldr.py`
  (merged `0630bc7b`), **applied live** and verified; store backed up to
  `/Volumes/littlebig/refmatrix-backup-tldr-20261203-1501`; patched warm 369 s and loaded (rmx
  `calls:say_hook_report` 0 → 1). Upstream archived: no PR; the fix is on `tangentland/llm-tldr`
  (gh now active as `tangentland`, L464).
- **33.4 measured** (perf-checkpoint merged `5e27ace2`: Parquet checkpoint 35 MB, 0.8 s, off
  the lock; replay over it fails today on unlogged writes).
- Bug rows this session: bug-526..533. bug-492 still holds.
- **Due 2026-12-07:** `scripts/stats-window1-asks.py` (L351) and `scripts/stats-limits-review.py`
  (snapshot again by 12-06; on 12-07 before `review`). {#position}

**Pending user decisions:** (1) Q212: where tldr comes from now (rec: keep the patched 1.5.2,
install from `tangentland/llm-tldr`; the user pointed at `parcadei/tldr-code`, the Rust rewrite:
running its checksum-verified binary at `/Volumes/littlebig/scratch-tldr-rs-bin` on a `src/` copy
needs the user's approval); (2) the user's question on `parcadei/ContinuousClaudeV4.7` is being
answered. {#pending}

**Agents at save time** (littlebig clones, briefs in `workflow/agents/<name>.md`): **bsd-0910** (ch-bsd, the release pass over `v0.90.4..fb4ae5f9`, clone `refmatrix-bsd-0910`, branch `bsd-0910` at `506c43a2`; artifact: its report as text, which the lead persists to `workflow/bullshit/`). CF1 merged after the save (`def8f700` code, `fb4ae5f9` ADR `#amend-14`); every other agent of this session is done and merged. {#agents}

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
