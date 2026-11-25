---
gmd: "0.1"
id: exploration-impression-routes
title: "Exploration: making ch-bsd impressions reachable, a class map and three routes replayed on M7's misses (M9, Q95 = a)"
tags: [exploration, measurement, m-lane, ch-bsd, impressions, reachability, injection]
metadata:
  node_type: exploration
  status: in-progress
  created: 2026-11-25
---

# Exploration: impression routes (M9) {#root}

**Date:** 2026-11-25
**Status:** Part A done (`62ff9e64`); Part B pre-registered below, committed alone before any
Part B result is computed.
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
