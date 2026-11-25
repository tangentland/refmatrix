---
gmd: "0.1"
id: exploration-impression-routes
title: "Exploration: making ch-bsd impressions reachable, a class map and three routes replayed on M7's misses (M9, Q95 = a)"
tags: [exploration, measurement, m-lane, ch-bsd, impressions, reachability, injection]
metadata:
  node_type: exploration
  status: provisional
  created: 2026-11-25
---

# Exploration: impression routes (M9) {#root}

**Date:** 2026-11-25
**Status:** Measured, provisional until reviewed. Part A `62ff9e64`; Part B's pre-registration
`10346d83` was committed before any Part B number was computed.
**Motivation:** The user (Q95 = a): impressions should reach authors. M7 found they do not
([[exploration-prior-knowledge#recall]]). Brief: [[agent-brief-m9-impression-routes]].

rel: implements -> [[agent-brief-m9-impression-routes]]
rel: derives-from -> [[exploration-prior-knowledge]]
rel: depends-on -> [[self-audit#questions]]

## Part A: the class map {#part-a}

Every standalone impression (67) and every ledger bullet (309, in 17 ledgers) under the memory
dir's `impressions/` is labelled with the self-audit question it would have answered (SA-1 …
SA-8) or `other:<label>`, by one labeller (the measurer). A ledger counts once, by its dominant
bullet class; 5 ties were broken by the bullets' citations. Citations are lines in
`workflow/bullshit/*.md` naming the id or one of its `imp-` anchors. Output:
`workflow/measurements/impression-routes-2026-11-25/classes.jsonl`. Results are in
[[#part-a-results]]. {#part-a-method}

## Part B: pre-registration {#prereg}

Written before any Part B number was computed. Known before writing: Part A's classes, M7's
agreed rows and their priors, and that the reports state their commit range in no common form.
{#prereg-note}

### Rows {#prereg-rows}

The 13 agreed retrieval misses and the 7 agreed salience misses of
[[exploration-prior-knowledge]]. A row is reached by a route when the route reaches **either**
labeller's prior (as M7's recall test). **Primary denominator: the 13 retrieval misses.** Salience
misses are reported apart (their priors are bug rows, memories and a report; none is an
impression). Priors that are not impression files (bug rows, memories, `CLAUDE.md`, rules, the
`bsd-pattern-*` docs, reports) are reported separately; R1 reaches bug rows through their
`File(s)` column, and R2 and R3 cannot reach them by construction.

### Per-row inputs {#prereg-inputs}

- **Authors and roles.** M7's author list per row. Role: `red-*` = test engineer; `green-*`,
  `fix-*` = implementer; `arch-*` = architect; a fold or run agent = implementer. A row with two
  authors is reached if a route reaches either author.
- **Brief files.** Repo paths (any file in `git log --all` history) named in the author's brief:
  the lead's Agent-call prompt, read from a copy of the transcripts, or `workflow/agents/<name>.md`.
- **Base and branch files.** Head = the sha in the report's file name. Base = the earliest-dated
  commit among the backticked shas in the report's first 25 lines that resolves and is not the
  head; branch files = `git diff --name-only base head`. If no base resolves, the branch files
  are empty (counted) and the base date is the report's file-name date.
- **Impressions available at the base date:** files whose `created:` is before the base date.
  Citations used for ranking: reports whose file-name date is before the base date.

{#prereg-inputs-list}

### The routes {#prereg-routes}

- **R1 file-keyed.** Each impression and each ledger bullet gets `found-in` files: the repo paths
  named in its originating report, the earliest report citing its id (or the bullet's anchor)
  dated before the base date; if no report cites it, the paths named in its own text. A bug row's
  files are its `File(s)` column. Reached: the prior's files meet the author's brief files or
  branch files. **Placebo:** the same prior against each of the other 12 rows' file sets; the
  placebo rate is the share of those pairs that match. Bytes: the id and title (bullet: id#anchor
  and its first sentence) of every impression or bullet R1 would surface for that author, summed.
- **R2 class-keyed.** At agent start, the titles of every impression available at the base date
  whose Part A class is in the role's set (implementer SA-2, SA-3, SA-7; test engineer SA-1,
  SA-6; architect SA-8, SA-3). Reached: the prior's impression is among them (a ledger bullet
  prior counts through its ledger; the stricter bullet-class reading is reported beside it).
  Bytes: the titles plus ids, summed.
- **R3 index.** Eight lines, SA-1 … SA-8, each naming the top five available impressions of that
  class by citations before the base date (`SA-n: id; id; …`, ids without the `impression_bsd_`
  prefix). Reached: the prior's impression is named. Bytes: the eight lines. Sensitivity: lines
  for the `other:*` classes too.
- **Union:** reached by any route.

{#prereg-routes-list}

### Bands {#prereg-bands}

On the 13 retrieval misses, per route:

| reach (k of 13) and Wilson 95% | bytes at agent start (median over authors) | verdict |
|---|---|---|
| k ≥ 5, lower bound ≥ 0.15, and for R1 the placebo rate ≤ half the reach rate | ≤ 4,000 B | **build** |
| k ≥ 5 as above | > 4,000 B | **measure more** (build only in a trimmed form, re-measured) |
| k ≤ 1, or upper bound < 0.25 | any | **drop** |
| otherwise | any | **measure more** |

The route to build first is the one with the highest k among those that band **build**; ties go
to fewer bytes. The misses no route reaches are listed by id. {#prereg-bands-note}

Script: `workflow/measurements/impression-routes-2026-11-25/routes.py`. Nothing raw: briefs are
read only to extract repo paths, and only ids, counts and impression titles are committed.

## Part A: results {#part-a-results}

Counts are impressions (a ledger once, by its dominant class) | bullets. Top five by citations,
ids without the `impression_bsd_` prefix; the full map is `classes.jsonl`.

| class | impressions / bullets | top five (citations) |
|---|---|---|
| SA-1 ran it for real | 11 / 31 | ledger_2026_11_09 (18); my_fix_needs_measuring (3); acceptance_in_the_quiet_window (1); gate_firing_rate (1); whole_function_diff (1) |
| SA-2 test reaches the wiring | 3 / 11 | tests_bypass_wiring (14); existence_check_tests (10); renderer_destroys_payload (1) |
| SA-3 census | 14 / 53 | ledger_2026_10_14 (107); ledger_2026_11_14_15 (71); ledger_2026_09_14_16 (60); ledger_2026_11_11_13 (44); ledger_2026_10_15_16 (31) |
| SA-4 bounded | 9 / 11 | ledger_2026_10_07 (33); partial_bound_guard (6); probe_timeout_leak (2); grace_spent_before_signal (1); partial_bound_guard_2 (1) |
| SA-5 busy is not absent | 5 / 6 | cost_measured_idle (16); busy_absent_call_tree (1); boot_window_absent (0); bridge_direct_writer_under_busy_daemon (0); liveness_tick_on_the_busy_queue (0) |
| SA-6 the guard can fire | 7 / 16 | guard_cannot_fire (20); same_input_guard (3); dead_flag_surface (2); faked_wire_field (1); guard_after_irreversible_step (1) |
| SA-7 failures are loud | 4 / 20 | ledger_2026_11_10 (38); unread_diagnostic_field (5); silent_memory_paths (2); whose_stdout_is_it (0) |
| SA-8 nothing handed off on paper | 4 / 17 | registry_row_deferral (9); docstring_is_the_lie (1); identifier_recalled_not_read (1); complete_without_summary (0) |
| other: measurement validity | 17 / 41 | ledger_2026_10_01 (16); ledger_2026_09_20 (11); ledger_2026_10_06 (11); ledger_2026_11_09c (4); counter_read_at_completion (2) |
| other: test power | 3 / 28 | ledger_2026_11_09e (27); count_cannot_see_order (0); guard_list_by_length (0) |
| other: identity keys | 4 / 21 | ledger_2026_11_09d (6); substring_signature_widens (2); offset_paging_needs_a_total_order (1); resolve_is_not_an_identity (1) |
| other: state lifecycle | 0 / 17 | — |
| other: spec consistency | 1 / 16 | correction_reverses_decision (0) |
| other: premise check | 1 / 13 | partition_exists_but_is_not_a_peer (0) |
| other: deploy reach | 1 / 4 | gate_in_an_artifact_no_deploy_step_rerenders (3) |
| other: auditor practice | 0 / 4 | — |

{#part-a-table}

- Ledgers take the top of the citation ranking because one ledger holds many cited bullets; all
  five SA-3 slots are ledgers, so an SA-3 index line names five ledgers, not five lessons.
- 144 of 309 bullets and 27 of 84 impressions fit no SA question. Measurement validity and test
  power are the largest of those, and no self-audit question asks about either.
- One labeller; no agreement measure.

{#part-a-notes}

## Part B: results {#part-b-results}

Script `routes.py`, output `run-output-routes.txt`; run 2026-11-25 on copies (deleted after).
All 15 authors' briefs were found. The base resolved from a commit for 19 of 20 rows; the
unlinked `t03-confirm-A2` uses its report date. {#part-b-note}

| route | reach, 13 retrieval misses (Wilson 95%) | bytes at agent start (median per author) | band | action |
|---|---|---|---|---|
| R1 file-keyed | 9/13 = 0.692 [0.424, 0.873]; placebo 108/228 = 0.474 | 11,588 B (9,420-14,628) | measure more (the placebo is above half the reach; bytes above 4,000) | do not build as specified; its matches are mostly the shared files every brief names |
| R2 class-keyed | 4/13 = 0.308 [0.127, 0.576]; bullet-class reading 5/13 | 2,408 B (2,281-2,753) | measure more (k < 5) | not first |
| **R3 index** | **8/13 = 0.615 [0.355, 0.823]**; with `other:*` lines 9/13 | **869 B** | **build** | **build first** |
| union R1, R2, R3 | 11/13 = 0.846 [0.578, 0.957] | — | — | — |

{#part-b-table}

- **R3's hits.** Of the eight, four name a ledger whose bullet is the prior (`ledger_2026_11_09`,
  `ledger_2026_11_10`, `ledger_2026_10_07`, `ledger_2026_11_11_13`). The author would still have
  to open the ledger and find the bullet among 10 to 28. The other four name a standalone
  impression, and three of those four are the same one (`registry_row_deferral`, on `31a-spec-r1-B2`,
  `31b-spec-r1-B2` and `t02-r1-B2`; plus `quoted_line_sibling` on `315-r1-S4`). Read strictly
  (the line names the lesson itself), R3 reaches 4/13.
- **R1.** It reaches nine rows, but 47% of the prior × other-row placebo pairs match as well.
  Briefs and diffs share hub files (the plan-of-plans, the handoff, the bug registry), so the
  found-in edge does not discriminate as specified. The three bug-row hits (`b318-r1-B1`,
  `cah-r1-b-1`, `cah-r1-b-2`, all via bug-103's or bug-307's files) are R1's only reach on
  non-impression priors.
- **By prior kind.** Nine retrieval misses have an impression prior: R3 reaches 8/9, R2 4/9, R1
  6/9, and all nine with the `other:*` lines. Four have none (bug rows, a memory, a pattern doc):
  only R1 reaches any (3/4).
- **Reached by no route:** `294a-r1-b-1` (prior `ledger_2026_11_09e#imp-carry-rule-eats-own-output`;
  the ledger ranks in `other:test-power`, which R3's SA lines do not carry; its bullet is SA-1,
  so R2's bullet-class reading reaches it for the RED author) and `t02-r1-B1` (prior `bsd-pattern-guard-cannot-fire`, a pattern doc that is not an
  impression).
- **Salience misses (7).** Their priors are bug rows, memories and a report, so R2 and R3 cannot
  reach them. R1 reaches 1/7 (`t02-r1-S3`, bug-051). These rows were already reached, so their
  cause is not reach.

{#part-b-list}

## Limits {#limits}

- One labeller for Part A; the classes decide R2 and R3.
- The ledgers' `created:` dates are when the ledger file was written (2026-11-09 or later), not
  each bullet's date. Bullets inside a ledger created after a finding's base are unavailable to
  that finding even if the bullet is older.
- Reach is not use. A named id in an index line is a pointer the author still has to follow.
- 13 rows: every interval is wide.

{#limits-list}

## Lesson-level map and R3 at lesson level (the lead's addition) {#lessons}

Added at the lead's request after Part B, and not pre-registered: the index lines will name
lessons, not ledger titles. Each standalone impression and each ledger bullet is one lesson
(`<impression-id>` or `<ledger-id>#<imp-anchor>`), carrying its own Part A label and its own
citation count. `lessons-all.jsonl` holds all 376 (67 standalone, 309 bullets; 47 uncited) with
the headline as gist. `classes-lessons.jsonl` is the map for the renderer: per class, `other:*`
included, the top five (79 rows: some classes have fewer than five lessons), each with its
citation count and an imperative gist of at most 80 characters written by the measurer
(`lesson_gists.tsv`). Script `lessons.py`; per-class lists in `run-output-lessons.txt`. SA-3's top five are now
`quoted_line_sibling` (21), then four bullets on caches, census claims, helper walks and
defaults (4-6 each), not five ledgers. {#lessons-map}

**R3 replayed at lesson level** (`r3_lessons.py`; same rows, base dates and availability as
R3). A ledger-bullet prior counts only when its own bullet is named.

| R3 form | 13 retrieval misses | bytes (8 SA lines) |
|---|---|---|
| impression level (pre-registered) | 8/13 = 0.615 [0.355, 0.823]; 4/13 name the lesson itself | 869 B |
| lesson level, ids only | 5/13 = 0.385 [0.177, 0.645] | 1,547 B |
| lesson level, id + headline gist per lesson | 5/13 (same) | 5,183 B |
| the curated map's SA lines (full-history top five): ids / gists only / id + gist | 5/13 strict (same lessons) | 1,681 / 2,585 / 4,274 B |

{#lessons-table}

- **Hits:** `315-r1-S4`, `31a-spec-r1-B2`, `31b-spec-r1-B2`, `t02-r1-B2` (standalone priors), and
  `t03-r1-B1` (B's prior `ledger_2026_10_07#imp-budget-view-shares-the-lock`, in SA-4's top five).
- **Lost against the impression level:** `294a-r1-s-1`, `31b-spec-r1-B1` and `t08-r1-S2`. Their
  ledger was named, but their bullet is not in its class's top five, or (`t08-r1-S2`,
  `printed-count-needs-a-fixture`) its class is `other:test-power`, which has no SA line.
- **Strict reach** (the line names the prior lesson itself): 5/13 = 0.385 [0.177, 0.645].
- **Read against the pre-registered bands:** ids only (1,547 B) or the curated gists alone
  (2,585 B) would band build. Id plus imperative gist (4,274 B) is just over the 4,000 B bar.
  This is a post-hoc reading, not a pre-registered result.
- Salience misses: 0/7, as at impression level.

{#lessons-list}
