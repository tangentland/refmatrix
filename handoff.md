---
gmd: "0.1"
id: handoff
title: "Session Handoff for refmatrix"
tags: [handoff, session]
metadata:
  node_type: handoff
---

# Session Handoff for refmatrix {#root}

Date: 2026-11-30, saved ~11:50 PST (session 32c160d3, its second save). **29.5 is merged**
(`d9a48a37`, follow-up `6ca2af2a`). **The process changed today:** RED and GREEN are in separate
hands for every `src/` change, with the RED tests part of the spec (L376-L379); the ch-bsd ladder
now rates code by consequence, never escalates a re-find, and makes a pattern's class fix its own
task due before the next release (L380-L383). Release 0.90.1 waits on bug-417 and bug-418.
The previous handoff is archived as [[handoff-028-9080ba4d-0891-window1]].

rel: supersedes -> [[handoff-028-9080ba4d-0891-window1]]
rel: depends-on -> [[plan-of-plans#queue]]
rel: depends-on -> [[orchestration]]

## Active goal {#active-goal}

**`/goal finish the required work to get to the beginning of the mod work`** (set 2026-11-30T07:53Z,
this session). Restore by re-issuing `/goal finish the required work to get to the beginning of the
mod work`. {#active-goal-body}

**Scope (L355, plus the riders the user added today):** the queue at the top of
[[plan-of-plans#queue]]: 1 window 1 in ask mode (installed); 2 H1.c2 (merged), then H1.c3;
3 I1.g's GREEN, then window 2 in ask mode; 4 29.5 (merged); 5 row 16, the plan-24 revision
(approved, L365); 6 mod start. Riders: 1b, 1c (merged), 1d bug-418 (in flight), 1e 26.7 (folding),
1f the feedback class map (L375), 1g the spec-test check (L377), 1h the re-find key (L380),
1i the ch-bsd ladder text (L380-L383), R release 0.90.1. Everything else is post-mod. {#scope}

**Done when** items 1-5 are merged, released and installed, and row 16's revision is approved
(it is). {#done-when}

**How work runs now:**
- **`src/` changes (L376, L377, L379):** a RED agent (`ch-test-engineer`, effort `xhigh` on the
  call) writes the tests at spec time, committed with the spec and seen failing; the spec is
  approved with them; a separate GREEN agent (`ch-implementer`) makes them pass and never changes
  a spec test without a ruling. Text, docs, unit data and test-only work: one `ch-builder` (L354).
  Builds already in flight finish on their one-agent path (L378).
- **ch-bsd (L380-L383, bsd-pass 3.0.0 once row 1i merges):** a repeated instruction breach is
  BULLSHIT whatever its consequence; code is rated by consequence; a re-find of an item on record
  never escalates; an independent recurrence raises one level; a confirm checks only the first
  pass's BULLSHIT; a pattern's class fix is its own task, opened at its PATTERN file, and its
  `CLASS-FIX` row holds the next release. Once per release, once on a critical-path task, plus
  the early look (L369). One builder per code area (L370). {#how}

**Position.**
- **Release 0.90.1:** holds on bug-418 (fix-bsdpass-l369, `fix-handoff-check`) and bug-417
  (fix-0900, `fix-guard-set`: the census extended to fixed-path repo reads + S1's line 2; bsd-0900's
  confirm `#confirm-bug417`). When both merge: the verify set on merged master, then deploy by
  `release-deploy` with 29.5's deploy note (L374, the user's go), fleet hooks, the dev-tree reingest
  (L371), then the live marker after row 1f (L373, L375).
- **Row 1i, the ladder text (the lead's):** `fix-bsd-rules` in `/Volumes/littlebig/refmatrix-bsdrules`
  at `e7f28782` (bsd-pass 3.0.0 9,677 B, ch-bsd 3.0.0, release-deploy step 2, the severity
  fixture). Lane `bsdrules-verify3` (mini) was running at save time; earlier runs caught the size
  limit, the ruling ids and the agent table. Next: read the log, `scripts/ptest.sh --merge-gate`
  on the dev tree, merge, then **walk the ladder through with the user** (L380).
- **Master `7034d489`:** the agent-table fix for L379 (it had turned
  `test_brief_checklist_names_effort_by_role[None]` red); lane `master-effort-table` (local) was
  running at save time. Read it.
- **Row 1e, 26.7 (build-267):** bsd-267's confirm NO-GO ([[bsd-267-257fe8f6#confirm]]); build-267
  folds B4 (mutant `8c633e3e`), B5 (`ast` guard), the 26.3 needle (removed, AC-5 amended) and
  bug-433. After L381's re-rate only **267-B2** holds the merge: an instruction breach (tests
  rewritten to pass) whose mechanism is row 1g. That is the walkthrough's first case.
- **Row 2, H1.c3 (build-h1c3):** built; final verify at `0395e106` running; then its one ch-bsd
  pass before the merge (hook runtime, L357), then merge. I1.g's GREEN follows (a separate
  `ch-implementer`, L379; RED `d1d33de8` exists).
- **Rows 1f, 1g, 1h:** to spec, each with its RED tests (L377).
- **Pending user decisions:** (1) Q156: the packaged spec chain (`/ch-tasks` dispatches RED,
  `/ch-implement` dispatches GREEN) as its own POP row, rec yes; (2) dispatch the read-only audit
  of the 14 existing PATTERN files against L380 (independent sightings only), rec yes; (3) the
  ladder walkthrough after row 1i merges. {#position}

**Agents at save time** (in-process teammates; a restart ends them; re-dispatch each from its
brief, whose `#dispatch` and `#amendments` hold its ids and every message sent):

| agent | type | work | clone / branch | base | expected artifact | brief |
|---|---|---|---|---|---|---|
| build-267 | ch-builder | 26.7's confirm folds: B4, B5, the 26.3 needle, bug-433 | `/Volumes/littlebig/refmatrix-267` / `task-26.7-memory-index` (head `8685a890`) | `87cd6504` | branch head, mutant and must-fail logs, summary, text report | `workflow/agents/build-267.md` |
| build-h1c3 | ch-builder | H1.c3 final verify, then its report | `/Volumes/littlebig/refmatrix-h1c3` / `task-H1.c3-practice` (head `0395e106`) | `a91039ba` | verify tallies + summary | `workflow/agents/build-h1c3.md` |
| fix-0900 | ch-builder | bug-417: the census over fixed-path reads, S1's line 2 | `/Volumes/littlebig/refmatrix-fix-0900` / `fix-guard-set` (verify at `9682d349`) | `4cb2d13a` | branch head, E lines, tallies | `workflow/agents/fix-0900.md` |
| fix-bsdpass-l369 | ch-builder | bug-410, bug-412, bug-418 | `/Volumes/littlebig/refmatrix-bsdpass-l369` / `fix-handoff-check` (head `92356b76`; lane at `18169d91`) | `a91039ba` | branch head + report after `handoff-check-green2` | `workflow/agents/fix-bsdpass-l369.md` |

Done and idle: build-295 (29.5 merged), bsd-267, bsd-267-early, bsd-0900, bsd-h1c3-early,
bsd-i1g-early, full-0900, and the earlier ones. No DB or role prefixes. {#agents}

## This session {#did}

- **29.5 merged** (`d9a48a37`; follow-up `6ca2af2a` with the five seen-failing E lines R057 asked
  for); D23 counted in the merge (the protected entity and its 3 learned rows kept; bug-423: 255
  stale rows in partition 68); bug-383 fixed; bug-422 accepted (the `-m` program name).
- **bsd-267** persisted (NO-GO 5B/3S/6M, `24ab2467`) and its confirm (NO-GO, `87e6ee74`); three
  PATTERN files; bug-424..435. bsd-0900's bug-417 confirm persisted (`49185ff4`).
- **Rulings L373-L383:** the marker after the deploy (L373); 29.5 deploys with 0.90.1 (L374);
  feedback memories get a class map like impressions (L375); the RED/GREEN split restored here
  (L376), RED tests part of the spec (L377), in-flight builds finish as they are (L378), scope =
  `src/` changes (L379); the ch-bsd ladder (L380); re-rate the open rows (L381); a pattern's class
  fix is its own task due before the next release (L382); applied from now on (L383).
- Process text: CLAUDE.md `#task-completion-workflow`, ORCHESTRATION `#task-one-path` and
  `#task-small`, PROJECT_PROFILE `#agents`, OPEN.md's `CLASS-FIX` level. Memories:
  `feedback_red_green_separate_for_src`, `feedback_bsd_ladder_code_by_consequence` (supersedes
  `feedback_bsd_r4_breaches_patterns_docs`).

## Open {#open}

- **Not pushed:** master is ~1,200 commits ahead of `origin/main` (the user pushes).
- The lead passed an unread sha (`9e9a9c96`) to `lane-local.sh`; the lane refused it ("bad ref"),
  nothing ran. Read every sha from `git` at write time (`feedback_read_identifiers_at_write_time`).
- `MEMORY.md` is over Claude Code's load limit until row 1f's class map and the live marker land.
- OPEN.md: the handed-off SKETCHY rows; 0890-r1-S1 / bug-396 and 0890-r1-S4 / bug-390 before
  window 1's day 7 (2026-12-07).

## Resume {#resume}

1. Read the compaction handoff file if one is named; `/recall-state`; this file;
   [[plan-of-plans#queue]].
2. `ListAgents`; for each `#agents` row not alive, check its clone and logs against its brief and
   re-dispatch from the brief file.
3. Read `workflow/review-output/master-effort-table.log` (master `7034d489`) and the clone's
   `workflow/review-output/bsdrules-verify3.log`; merge row 1i by the dev-tree merge gate; ask the
   user for the ladder walkthrough and for Q156 and the PATTERN audit.
4. Then `#position`'s order: fix-guard-set and fix-handoff-check → 0.90.1; H1.c3's pass and merge;
   26.7's folds; rows 1f-1h specced with RED tests.

{#resume-body}
