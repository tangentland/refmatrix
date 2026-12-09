---
gmd: "0.1"
id: plan36-rows-ext-2026-12-08
title: "Plan 36's replay, extended: 46 held-out rows labelled by the M8 rubric, blind to every arm (14 from the brief's sources, 32 from relabelled check-gap and split rows)"
tags: [measurement, labelling, plan-36, injection, replay, m8]
metadata:
  node_type: measurement
  status: provisional
  created: 2026-12-08
---

# Plan 36's replay, extended to about 90 rows {#root}

rel: implements -> [[agent-brief-lbl-ext]]
rel: derives-from -> [[plan36-replay-2026-12-07#rows]]
rel: depends-on -> [[agent-brief-m8-registry-prior#rubric]]
rel: depends-on -> [[agent-brief-m7-prior-knowledge#labels]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: implements -> [[agent-brief-lbl-ext#amendments]]

**Question (L615).** The injection gate's 46 rows have too little power. This adds held-out
rows in the format of [[plan36-replay-2026-12-07]]'s `rows.tsv` and `prior_gists.tsv`, each a
subagent's retrieval or salience miss whose prior was in the pool at the author's cut. The
labeller read no arm's result, ran no arm and ranked nothing; [[plan36-replay-2026-12-07]] was
read at `#method`, `#rows`, `#cue` and `#deviations` only. {#question}

**Answer.** 46 rows, in `plan36-rows-ext-2026-12-08/rows-ext.tsv`, with 39 prior gists in
`prior_gists-ext.tsv` (12 copied verbatim from rep-365's file, 27 hand-built). The brief's two
sources hold only 14 such rows: source 2 is empty. The other 32 come from the wider sources
the lead's two rulings admitted ([[agent-brief-lbl-ext#amendments]]), each marked by source:
ch-bsd findings and registry rows recorded `check-gap` (or `pending (M7)`) whose defect a
subagent wrote, relabelled by M8 (`BSD-RL` 16, `FWD-RL` 8), and M7 rows its two labellers split
on, adjudicated (`M7-ADJ` 8). Of the 107 rows relabelled, 24 were kept and 44 stayed
`check-gap` ([[#relabel-tally]]). By class: 29 salience-miss, 17 retrieval-miss. The strict
set (no RL, no M7-ADJ) is 14 rows. {#answer}

## Sources {#sources}

| source | what | candidates read | kept |
|---|---|---|---|
| `CLOSED` | finding records (`workflow/bullshit/findings/`) recorded `retrieval-miss` or `salience-miss`, not in the 73 | 5 | 5 |
| `FWD` | registry rows whose Prior column reads retrieval or salience, not in the 73 | 51 | 9 |
| (source 2) | registry rows with no Prior label, authored in the kept window | 0 | 0 |
| `BSD-RL` | finding records recorded `check-gap` (47) or `pending (M7)` outside the 73 and M7-ADJ (19) | 66 | 16 |
| `FWD-RL` | registry rows opened 2026-11-26 on (or in the New-rows table) whose writer labelled `check-gap` | 77, 41 with a pool prior | 8 |
| `M7-ADJ` | M7 rows (`prior-knowledge-2026-11-25`) its labellers split on, one side retrieval or salience | 13 | 8 |

{#sources-table}

- **Source 2 is empty.** Every registry row with no Prior label is bug-137 or older, opened by
  2026-10-19. The transcripts start 2026-10-20 and `workflow/agents/` on 2026-11-11, so no
  author has a cue. The four New-rows table rows whose Prior cell is unreadable (bug-673, 676,
  677, 702, mis-columned) were read as unlabelled: none is kept ([[#dropped]]). {#source-2}
- **Why the wider sources.** M8 gives `check-gap` to the lead (R7) and to a generic rule (R3).
  M8's labellers gave a subagent author with a specific, reached prior `salience-miss` (bug-171,
  bug-245, bug-249, bug-260), and a subagent with no transcript R5's retrieval or salience. ch-bsd
  and the registry's writers use M7's wider `check-gap` ("prose no check enforces, and it was
  reached"). Under M8 a subagent's row with a specific prior is a salience or retrieval miss, and
  the lead ruled the relabel in, row by row on its own evidence, never to reach a count; a row
  the rubric keeps at `check-gap` stays out. {#why-wider}

## The join and the cut {#join}

- **Authors.** A name in the row, or the defect commit's subject and branch joined to an Agent
  call's `name` (as rep-365 did). The defect commit is the one the root cause names, or a fix
  that missed a sibling (R10). Every kept author has an Agent call in the transcripts. {#join-authors}
- **Cut.** The author's first Agent-call time, from a read-only scan of every `tool_use` named
  `Agent` or `Task` in the session and subagent transcripts (1,014 calls, 645 names, 2026-10-20
  to 2026-12-09), kept in the labeller's scratchpad and not committed. The cut commit is the last
  first-parent `master` commit before it, as `replay.py` `commit_at` computes. {#join-cut}
- **Pool check.** Each prior key was checked against the pool at each author's cut with
  `replay.py`'s own loaders (`load_memory_items` on a copy of the memory dir without
  save-states, `load_repo_items` at the cut commit); no arm, rank or reach was computed. All 58
  author-row pairs hold every listed pool prior. Cuts run 2026-11-15 to 2026-12-08. {#join-pool}
- **For rep-scope.** rep-365's `prompts.json` predates 2026-12-08. Nine kept authors were
  first dispatched that day (green-331, green-342, green-350, fix-634, chg-lc, chg-w1, fix-677,
  fix-g4, green-g11a): the arms need a fresh extract of Agent calls, or `author_info` marks them
  missing. {#join-rep-scope}

## Labelling {#labelling}

- **Rubric.** M8, R1 to R11. `prior` is the earliest pool or non-pool artifact that covered
  the defect before the author's dispatch (R2, R8); `reach` is that prior's; a prior made between
  the dispatch and the defect commit is out of the pool, so the row is dropped (L615). {#rubric-use}
- **Recorded labels first.** A finding's or registry row's recorded prior and reach stand unless
  the author's transcript or brief contradicts them, or M8 changes the class. Where this labeller
  named a different covering prior and both are pool items, both are listed, as the original
  lists either labeller's prior. Where the recorded prior is not a pool item and an earlier pool
  item covers the defect, both are listed, the recorded one as `NOPOOL:`. {#recorded-first}
- **Reach evidence.** Counts only, never text: the prior's id in the Agent prompt, the brief
  file at the cut, the agent definition and overlay at the cut, and the author's transcript, with
  the first transcript record naming it timed against the defect commit (a tool result before it
  is `read`; an `instructions` attachment is R1: `injected` only when the line states the
  lesson). {#reach-evidence}
- **R1 on the SA-10 index line.** `MEMORY.md`'s SA-10 line reads "pin every guard a remedy adds
  with a… (imp-remedy-guards-unpinned)", the lesson's verb phrase. ch-bsd labelled g4-B2 and
  680-B2 `injected` on it; 342-B1 and bug-670 are relabelled the same way. The daemon-signal-hang
  index line names the topic only, so bug-669 stays `not-reached`. {#r1-reading}
- **Gists.** One imperative line per prior, at most 160 B (max 145), trigger then action, as
  rep-365's: built from the item's text at the cut and the row's defect. They set bytes only.
  {#gists}

## Relabel tally {#relabel-tally}

Every candidate the rulings admitted, by what M8 gave it. "Miss, out" is a retrieval or salience
miss with no pool prior at the cut (R9's own spec or brief, a doc, a ruling, a definition, a
report finding, an always-on rule), or the defect of another row.

| outcome | BSD-RL findings (47 check-gap) | BSD-RL pending (M7) (19) | FWD-RL rows (41 with a pool prior) | total |
|---|---|---|---|---|
| kept | 16 | 0 | 8 | 24 |
| stayed `check-gap`, R7 (the lead, or no agent named: R6) | 8 | 1 | 20 | 29 |
| stayed `check-gap`, R3 (generic rule) | 3 | 12 | 0 | 15 |
| miss, out (no pool prior) | 19 | 2 | 1 | 22 |
| miss, out (the defect of a kept or original row) | 0 | 0 | 5 | 5 |
| out, prior none (R8) or after the defect | 0 | 4 | 6 | 10 |
| not joined | 1 | 0 | 1 | 2 |

{#relabel-tally-table}

- **Kept 24; stayed check-gap 44** (29 by R7, 15 by R3). {#tally-sum}
- **Findings.** R7: 0900-r1-B3, 0931-r1-B1, B2, B3, 267-B3, 267e-B5, h1c3e-B1, 0900-c-B1 (the
  verify set's hand list is the lead's brief). R3: 311-r1-G1, b325-c1-G2 (CLAUDE.md), fix499-B1
  (a self-audit question). Miss, out: R9 on the task's own spec or brief (0920-B1, 0920-B2,
  i1b3-r1-B1..B3, i1c-r1-B1, u1-r1-B3, i1g-early-B1, i1g-early-G1, 265-B1, 353-B1), another doc,
  ruling or definition read (i1c-c-B2, u1-r1-B4, h1c1-r1-B1, 267-B2, g11a-B1, i1d-r1-B1),
  `claude#no-silent-failures` named by R11 (350-B1), a report finding (267-B1). Not joined:
  0890-r1-B1. {#tally-findings}
- **Pending (M7).** Of 52, 20 are original rows and 13 are M7-ADJ. R3, both M7 labellers' generic
  before-commit or green-tests prior kept: b318-r1-G1, G2, i1b1-r1-g-1..g-4, s1-r1-b-1,
  scanorder-r1-S2, t02-r1-S1, S2, t03-r1-S1, S2, t05-r1-s-1, t08-r1-S1, and t05-c2-MB1d (no M7
  label; a mutant survivor like the rest). R7: scanorder-r1-S3 (its labeller a: "by the lead").
  Miss, out: b318-r1-B3, t05-r1-b-1 (`claude#no-silent-failures`, specific by R11, always-on).
  Prior none (both labellers): cah-r1-s-1, i1b1-r1-b-2, s1-r1-s-1, t04-r1-S1. {#tally-pending}
- **Forward rows.** R7 or R6: bug-342, 343, 344, 372, 374, 398, 400, 404, 410, 414, 418, 423,
  436, 440, 499, 574, 586, 614, 645, 650. Miss, out: bug-703 (R9: fix-634's brief). The defect of
  another row: bug-352, 598 (kept rows), 434, 435 (original rows), 388 (0890-r1-B1). R8, prior
  none: bug-437, 439, 441, 576, 596; after the defect: bug-700. Not joined: bug-382. The 36
  forward check-gap rows whose prior is no pool item (a spec, ADR, ruling, report, definition,
  CLAUDE.md or PROJECT_PROFILE anchor) were not relabelled: no class keeps them. {#tally-forward}
- **An R2 reading not applied.** Seven rows name `claude#no-silent-failures` for a silent drop:
  350-B1, b318-r1-B3, t05-r1-b-1, bug-258, 675, 684, and the original's i1e-r1-B3. R2's earliest
  covering artifact is `feedback_no_silent_failures` (2026-05-27), a pool item, as M8's labellers
  chose for bug-224 (an original row). The recorded prior is kept here, as the original kept
  i1e-r1-B3's; a ruling for R2 would add up to six rows (bug-258's, 675's and 684's authors not
  checked). {#tally-r2}

## The rule behind each RL row {#rl-rules}

All 24 are unsure. R7 means the author is a subagent, so `check-gap` is not the lead's; the
prior names the defect's mechanism, so R3 does not apply (R11); the reach then gives the class.

- **311r6-c-B1, 311r6-c-B2**: R7 (red-311r6, green-311r6), R11; ch-bsd's `brief` kept: salience. {#rl-311rc}
- **311r6-r1-B1**: R7, R11, `brief` kept: salience; the original's 311r6-r1-B2 (same report,
  prior, authors) reads `not-reached`. {#rl-311rb1}
- **0930-B2**: R7 (red-586, green-586), R11, `definition` kept: salience. {#rl-0930b2}
- **267e-B2**: R7 (build-267's test-first), R11, `injected` kept: salience. {#rl-267eb2}
- **g4-B1, g4-B2, 680-B2**: R7 (fix-g4; chg-lc), R1: the SA-10 and SA-10-class index lines in
  the attachment state the lesson: salience. {#rl-r1}
- **680-B1**: R7 if chg-lc wrote the unit (its A3 round); R1, OPEN.md's 0930-CF1 row in the
  attachment: salience. If the unit going live before the deploy is the lead's merge, R7 makes
  it check-gap and the row goes. {#rl-680b1}
- **0920-B3**: R7 (red-246, green-246); no hit for the PATTERN in either transcript, so
  `not-reached` (ch-bsd's `read` is the lead's merge note): retrieval. {#rl-0920b3}
- **0930-B1**: R7 (green-248), `read` (a record naming bug-492 before the defect commit), R8 close
  (hook commands vs agent tool names): salience. {#rl-0930b1}
- **634-B1**: R7 (fix-634); the first bug-498 record is after the defect commit: retrieval
  (ch-bsd: `read`). {#rl-634b1}
- **0904-B1, 267e-B3, 331-B2**: R7 (fix-hooknoise, build-267, green-331); ch-bsd's
  `unknown-transcript` (R5) replaced by the transcript, which names the prior only after the
  defect or not at all: retrieval. {#rl-r5}
- **g11a-B2**: R7 (green-g11a), its brief names bug-630: salience. {#rl-g11ab2}
- **bug-412**: R7 (green-i1e wrote `_table_rows`), R1 (the index line "prove a gate FAILS on…"):
  salience. {#rl-412}
- **bug-413**: R7 (fix-0900), R2 and R8 add guard-cannot-fire, `read` kept: salience. {#rl-413}
- **bug-577**: R7 (red-0920, green-0920o), red-0920's brief names the PATTERN: salience. {#rl-577}
- **bug-601**: R7 (green-246 moved capture into the daemon), R8 (bug-474's per-writer temp
  covers a shared process), `read` kept: salience. {#rl-601}
- **bug-619**: R7 (green-0930r); no hit for the PATTERN: retrieval (writer: `read`). {#rl-619}
- **bug-644**: R7 (fix-208), R2 and R8 add control-point-claim-without-census, no hit:
  retrieval. {#rl-644}
- **bug-646**: R7 (chg-limits), R5 replaced by the transcript, no hit: retrieval. {#rl-646}
- **bug-647**: R7 (fix-642), its brief names bug-642, whose root cause covers the uncomposed
  project too (as bug-626 covered fix-626's siblings): salience. {#rl-647}

## M7-ADJ: both earlier labels and this labeller's {#m7-adj}

All 13 are unsure. a and b are M7's labellers (`prior-knowledge-2026-11-25`).

| id | a | b | lbl-ext (M8) | kept |
|---|---|---|---|---|
| 31a-spec-r1-B3 | registry_row_deferral, not-reached, retrieval | registry_row_deferral, read, check-gap | registry_row_deferral, read, salience (R7: arch-31a) | yes |
| t04-r1-B1 | registry_row_deferral, brief, check-gap | registry_row_deferral, not-reached, retrieval | same prior, brief, salience (R7) | yes |
| s1-r1-b-2 | registry_row_deferral, brief, check-gap | registry_row_deferral, not-reached, retrieval | same prior, brief, salience (R7: arch-s1) | yes |
| cah-cl-s-3 | verb_bound_twin_bypass, definition, check-gap | verb_bound_twin_bypass, not-reached, retrieval | same prior, definition, salience (R7) | yes |
| 315-r1-S3 | arbiter_cannot_see_mechanism, not-reached, retrieval | clean_corpus_hides_a_dead_gate, read, salience | both priors, read, salience | yes |
| i1b1-r1-b-1 | json_format_drops_the_payload, definition, check-gap | faked_wire_field, not-reached, retrieval | both priors; R2 earliest faked_wire_field (2026-09-14), not-reached, retrieval | yes |
| c2-r1-g-1 | imp-unpinned-defensive-guard, not-reached, retrieval | claude#before-commit, injected, check-gap | the impression (R3 needs the generic rule to be the only prior), retrieval | yes |
| 315-r1-S2 | PATTERN sibling-render-path, not-reached, retrieval | none, novel | the PATTERN (R8: the fold reached the display, not the signature), retrieval | yes |
| b300-r1-b-1 | none, novel | check_the_sibling_condition, injected, salience | R9: the spec's own L199 requirement, brief, salience; no pool prior | no |
| b318-r1-B2 | none, novel | imp-fail-closed-covers-every-call, unknown-transcript, retrieval | R8: another mechanism, prior none, novel | no |
| t05-cl-b-1-r2 | spec 26.6 rm-one-corpus, read, salience | none, novel | a's spec prior (unverified), salience; no pool prior | no |
| cah-r1-b-3 | spec compaction-as-handoff r3b, brief, salience | none, novel | a's spec prior (unverified), salience; no pool prior | no |
| 315-r1-S1 | spec 31.5 r0-6-list, brief, salience | none, novel | a's spec prior (unverified), salience; no pool prior | no |

{#m7-adj-table}

## Kept rows {#kept}

Prior keys as in `rows-ext.tsv`; `+` joins a second listed prior. U marks a label in
[[#unsure]].

| id | source | authors | prior | reach | class | U |
|---|---|---|---|---|---|---|
| 331-B1 | CLOSED | green-331 | PATTERN sibling-render-path | not-reached | retrieval | |
| 342-B1 | CLOSED | green-342 | imp-remedy-guards-unpinned | injected | salience | U |
| 350-B2 | CLOSED | green-350 | bug-036 | brief | salience | |
| 634-B2 | CLOSED | fix-634 | bug-416 | not-reached | retrieval | |
| 634-B3 | CLOSED | fix-634 | report bsd-0910 b1 + PATTERN long-read-under-the-mirror-lock | not-reached | retrieval | U |
| bug-338 | FWD | red-h1c1 | bug-254 + lint_scope_is_checkout_derived | not-reached | retrieval | U |
| bug-496 | FWD | red-244 | feedback_never_search_from_root | brief | salience | |
| bug-497 | FWD | green-2610 | PATTERN scan-hook-stderr-not-a-surface | brief | salience | |
| bug-546 | FWD | fix-539 | PATTERN guard-cannot-fire + claude#test-discipline | brief | salience | U |
| bug-669 | FWD | green-331 | project_daemon_signal_hang | not-reached | retrieval | |
| bug-670 | FWD | green-331 | imp-remedy-guards-unpinned | injected | salience | U |
| bug-679 | FWD | chg-w1 | PATTERN template-edit-uncompiled + generated-config-ahead-of-runtime | injected | salience | U |
| bug-680 | FWD | chg-lc | bug-635 | not-reached | retrieval | |
| bug-681 | FWD | fix-677 | bug-677 | read | salience | U |
| 311r6-c-B1 | BSD-RL | red-311r6, green-311r6 | feedback_decay_never_loses_knowledge | brief | salience | |
| 311r6-c-B2 | BSD-RL | red-311r6, green-311r6 | imp-dropped-purge-drops-its-cleanup | brief | salience | |
| 311r6-r1-B1 | BSD-RL | red-311r6, green-311r6 | imp-dropped-purge-drops-its-cleanup | brief | salience | U |
| 0930-B2 | BSD-RL | red-586, green-586 | PATTERN test-sized-below-its-property | definition | salience | |
| 267e-B2 | BSD-RL | build-267 | PATTERN tests-prove-existence-not-wiring | injected | salience | |
| g4-B1 | BSD-RL | fix-g4 | imp-printed-count-needs-a-fixture | injected | salience | |
| g4-B2 | BSD-RL | fix-g4 | imp-remedy-guards-unpinned | injected | salience | |
| 680-B1 | BSD-RL | chg-lc | PATTERN generated-config-ahead-of-runtime | injected | salience | U |
| 680-B2 | BSD-RL | chg-lc | imp-remedy-guards-unpinned | injected | salience | |
| 0920-B3 | BSD-RL | red-246, green-246 | PATTERN test-sized-below-its-property | not-reached | retrieval | U |
| 0930-B1 | BSD-RL | green-248 | bug-492 | read | salience | U |
| 634-B1 | BSD-RL | fix-634 | bug-498 | not-reached | retrieval | U |
| 0904-B1 | BSD-RL | fix-hooknoise | bug-157 | not-reached | retrieval | |
| 267e-B3 | BSD-RL | build-267 | PATTERN partial-bound | not-reached | retrieval | |
| 331-B2 | BSD-RL | green-331 | imp-dropped-purge-drops-its-cleanup | not-reached | retrieval | |
| g11a-B2 | BSD-RL | green-g11a | bug-630 | brief | salience | |
| bug-412 | FWD-RL | green-i1e | feedback_clean_corpus_hides_a_dead_gate | injected | salience | |
| bug-413 | FWD-RL | fix-0900 | PATTERN guard-cannot-fire + write-outside-the-preflight | read | salience | U |
| bug-577 | FWD-RL | red-0920, green-0920o | PATTERN test-sized-below-its-property | brief | salience | |
| bug-601 | FWD-RL | green-246 | bug-474 | read | salience | |
| bug-619 | FWD-RL | green-0930r | PATTERN hint-route-not-followed | not-reached | retrieval | U |
| bug-644 | FWD-RL | fix-208 | PATTERN control-point-claim-without-census + bug-208 | not-reached | retrieval | U |
| bug-646 | FWD-RL | chg-limits | reference_skill_section_feeds_an_inject_cap | not-reached | retrieval | |
| bug-647 | FWD-RL | fix-642 | bug-642 | brief | salience | |
| 31a-spec-r1-B3 | M7-ADJ | arch-31a | impression_bsd_registry_row_deferral | read | salience | U |
| t04-r1-B1 | M7-ADJ | red-t04, green-t04 | impression_bsd_registry_row_deferral | brief | salience | U |
| s1-r1-b-2 | M7-ADJ | arch-s1 | impression_bsd_registry_row_deferral | brief | salience | U |
| cah-cl-s-3 | M7-ADJ | red-cah, green-cah | impression_bsd_verb_bound_twin_bypass | definition | salience | U |
| 315-r1-S3 | M7-ADJ | red-315, green-315 | arbiter_cannot_see_mechanism + clean_corpus_hides_a_dead_gate | read | salience | U |
| i1b1-r1-b-1 | M7-ADJ | red-i1b1, green-i1b1 | impression_bsd_faked_wire_field + json_format_drops_the_payload | not-reached | retrieval | U |
| c2-r1-g-1 | M7-ADJ | red-hwq, green-hwq | imp-unpinned-defensive-guard | not-reached | retrieval | U |
| 315-r1-S2 | M7-ADJ | red-315, green-315 | PATTERN sibling-render-path | not-reached | retrieval | U |

{#kept-table}

**Counts.** CLOSED 5 (3 retrieval, 2 salience), FWD 9 (3, 6), BSD-RL 16 (5, 11), FWD-RL 8
(3, 5), M7-ADJ 8 (3, 5): 46 rows, 17 retrieval-miss and 29 salience-miss, 42 distinct authors.
The brief's sources alone: 14 rows (6 retrieval, 8 salience). **Rows are not independent:**
green-331 has 4 rows, fix-634 3, chg-lc 3, the 311r6 pair 3, the 315 pair 2, green-246 2.
{#counts}

## Unsure labels {#unsure}

Every row marked U, with why; the lead spot-checks 10.

- **342-B1, bug-670** (`injected`, salience): R1 read on the SA-10 index line ([[#r1-reading]]);
  ch-bsd and the row's writer recorded `not-reached` / `unknown-transcript` and retrieval. {#u-sa10}
- **634-B3**: the earliest prior is a report finding (not a pool item); the PATTERN that later
  carried its lesson ("census every route, not `daemon.OPS`") is listed beside it, as the
  original did for h1c2-r1-B2. {#u-634b3}
- **bug-338**: the impression `lint_scope_is_checkout_derived` (2026-10-01) is added beside the
  recorded bug-254; red-h1c1's first bug-254 hit is after the defect commit, so `not-reached`
  replaces `unknown-transcript`. {#u-338}
- **bug-546**: by R2 the PATTERN guard-cannot-fire (2026-09-15, "pin a test that fails without
  it") is earlier than the recorded `CLAUDE.md#test-discipline`, which stays as `NOPOOL:`.
  `brief` is thin: the brief and the definition name a planted must-fail case only for an
  existing control, and the fixer disclosed the gap in its own SA-6. {#u-546}
- **bug-679**: the recorded PATTERN is about a runtime that lacks a command, the other direction;
  template-edit-uncompiled (a unit edit committed with no regenerate) is closer (R8). Both listed. {#u-679}
- **bug-681**: bug-677's fix named the edit hook; the explicit `rmx sync -f` route may be an
  operator's choice (the row waits for a second sighting). Possibly not a defect. {#u-681}
- **311r6-r1-B1**: ch-bsd recorded `brief`, while the original's 311r6-r1-B2 (same report, prior
  and authors) reads `not-reached`. {#u-311r6}
- **680-B1**: the check unit came from the lead's A3 round to chg-lc (L599), and it went live
  before the deploy at the lead's merge; the author may be the lead (R7, a drop). {#u-680b1}
- **0920-B3**: no hit for the PATTERN in either author's transcript; ch-bsd's `read` is the
  lead's merge note. {#u-0920b3}
- **0930-B1**: R8 is close (hook commands and agent tool names are one class, two mechanisms),
  and the merge into a session with no mod was the lead's. {#u-0930b1}
- **634-B1**: fix-634's first bug-498 hit is after the defect commit; ch-bsd recorded `read`. {#u-634b1}
- **bug-413**: guard-cannot-fire is earlier (R2) and closer (R8) than the recorded
  write-outside-the-preflight; both listed. {#u-413}
- **bug-619**: no hit for the PATTERN in green-0930r's transcript; the writer recorded `read`. {#u-619}
- **bug-644**: the recorded prior bug-208 is the task's own row and names no writer census;
  control-point-claim-without-census covers it (R8). Both listed. {#u-644}
- **Every BSD-RL and FWD-RL row** (24): rule and why in [[#rl-rules]]. {#u-rl}
- **Every M7-ADJ row** (13, 8 kept): both earlier labels and this labeller's in [[#m7-adj]]. {#u-m7adj}

## Dropped, and why {#dropped}

- **Lead-authored (R7, not a subagent miss):** bug-337, 346, 407, 476 (code from 2026-05),
  480, 487, 492, 495, 526, 531, 560, 573, 607, 635, 686 (code from 2026-09-14); 0900-r1-B3
  (bug-398's test-first came before any agent's dispatch); 0931-r1-B1, B2, B3 (L559's edits);
  267-B3, 267e-B5 and h1c3e-B1 (the spec's or the hand-off's defect: 26.7's spec was the lead's
  2026-11-08 draft; H1.c3's rows were the lead's); bug-398, 404, 410, 440, 574, 645, 650. {#d-lead}
- **The defect of an original row:** bug-307 (cah-r1-b-1/2), bug-353 (311r6-r1-B2), bug-391
  (h1c2-r1-B1), bug-392 (h1c2-r1-B2), bug-403 (0900-r1-B1), bug-406 (0900-r1-B2), bug-454
  (0902-r1-B1), bug-597 (0930-B3), bug-434 (267-B4), bug-435 (267-B5). {#d-dup-orig}
- **The defect of a kept row:** bug-673 (350-B2), bug-352 (311r6-r1-B1), bug-598 (0930-B2). {#d-dup-kept}
- **The only prior is not a pool item:** bug-330 (`CLAUDE.md#test-discipline`), bug-333 (spec
  I1.b2 D6), bug-387 (spec H1.a AC-2), bug-389 and bug-395 (`PROJECT_PROFILE`), bug-455
  (process-v2), bug-674 (spec 35.0), bug-703 (fix-634's brief by R9; bug-634's row at the cut
  says "move to the snapshot read, or bound its writer wait", which a refusing bound meets);
  b300-r1-b-1 (R9: the spec's own L199 requirement); t05-cl-b-1-r2, cah-r1-b-3, 315-r1-S1 (a
  spec); and 23 check-gap findings whose prior is a spec, brief, ruling, ADR or doc, a unit, a
  definition, a report finding or a generic CLAUDE.md rule (0920-B1, 0920-B2, i1b3-r1-B1..B3,
  i1c-c-B2, i1c-r1-B1, u1-r1-B3, u1-r1-B4, i1g-early-B1, i1g-early-G1, 265-B1, 353-B1,
  h1c1-r1-B1, 267-B2, g11a-B1, 311-r1-G1, b325-c1-G2, 350-B1, fix499-B1, 267-B1, 0900-c-B1,
  i1d-r1-B1; their classes, R3 and R7 among them, are in [[#tally-findings]]). {#d-nopool}
- **The prior came after the cut:** bug-456 (bug-447 was written 50 min after build-1j's
  dispatch), bug-474 (bug-332 after green-i1b3's; R10 makes the 2026-11-26 S2 fix the defect),
  bug-685 and bug-700 (bug-637 and bug-685 were opened after their defect commits). {#d-after}
- **The prior does not cover it (R8, prior none):** b318-r1-B2 (fail-closed failure rules are
  another mechanism than counting ref-moving calls), bug-437, bug-439, bug-441, bug-576,
  bug-596, bug-676, bug-702. {#d-r8}
- **No defect commit or author named:** bug-349, 460, 461, 540 (unmeasured or machine), 603
  (2026-09 code), 677, 687, 342, 343, 372, 400, 414, 418, 423, 499, 586 (older code or no
  introducing commit). Environment: bug-436, 614. Process with no code defect: bug-374. Closed as
  duplicates: bug-462 (bug-448), bug-464 (bug-440). {#d-none}

## Not joined {#not-joined}

- **0890-r1-B1** (and its registry row bug-388): bug-384's GREEN (`836a6809`) has no Agent call
  and no brief file. {#nj-0890}
- **bug-382**: the defect is "26.2 r2 GREEN" (`e47ddb8c`); no Agent call carries that round's
  name (green-262 and green-262r1 precede or differ). {#nj-382}
- **bug-532**: the root cause is not read, and the class-map commit's branch has no Agent call. {#nj-532}

## Limits {#limits}

- **One labeller.** Every BSD-RL, FWD-RL and M7-ADJ label, and every join, is this labeller's
  and unreviewed. {#l-one}
- **The cut is the first dispatch.** Some defects came in a later round the lead sent by
  message (680-B1 and 680-B2 in chg-lc's A3, the 331b round's bug-669 and bug-670); the pool and
  cue are still read at the first dispatch, as `replay.py` does. {#l-cut}
- **Reach from counts.** No transcript was read for meaning: an id's first record, its kind and
  time. A prior read under another name is missed. Class does not decide a keep (both classes
  are kept), so a reach error moves the class split, not the row set. {#l-reach}
- **Blind.** No arm was run, and the results, verdict and reach sections of the scope-baseline
  and lexical-graph docs were not read. {#l-blind}

## Orientation {#orientation}

`rmx-master memory recall` on the M7 and M8 labelling returned the 2026-11-25 association
measurements and ch-bsd ledger impressions, none about labelling practice. What served were
the M7 and M8 label files themselves: M8's `author` field and its labellers' salience calls for
subagents, and M7's split rows. {#orientation-body}

## The lead's spot-check {#lead-check}

The lead read every unsure label above (2026-12-08, at the merge). Three rows are dropped from
every analysis: **680-B1** and **0930-B1** (the author is likely the lead: the A3 round's merge
timing, and the merge into a session without the mod; the original dropped lead-authored rows,
since a lead is no agent start) and **bug-681** (possibly no defect, as `#u-681` says). The rest
stand: a reach label in doubt (342-B1, bug-670, 311r6-r1-B1, 634-B1, 0920-B3, bug-619) does not
change whether a row is in, and a prior listed beside another (634-B3, bug-338, bug-546,
bug-679, bug-413, bug-644) keeps both, as the original did. That leaves 43 new rows (89 in
all); the strict set (the original's sources plus CLOSED and FWD) holds 59. {#lead-check-body}

**R2 left as recorded** (lbl-ext's `#tally-r2` question, the lead, 2026-12-08): the 7
no-silent-failures rows keep their recorded prior, as the original kept i1e-r1-B3's; the
confirmation set is fixed. {#lead-check-r2}
