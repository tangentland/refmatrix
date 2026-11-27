---
gmd: "0.1"
id: impl-task-U1-fold-l291
title: "U1 fold GREEN (L291): the held-out arm by file, held-out used events, name_cid, ring compaction marks"
tags: [implementation-summary, u1, held-out, telemetry, fold]
metadata:
  node_type: implementation-summary
  status: green
  created: 2026-11-26
  author: green-u1
---

# U1 fold GREEN under L291 {#root}

rel: amends -> [[impl-task-U1-use-observations]]
rel: implements -> [[task-U1-use-observations]]
rel: derives-from -> [[bsd-u1-r1-7d40e30c]]

Branch `task-U1-use-observations` in `/Volumes/littlebig/refmatrix-green-u1`, on RED's fold tests
`2168cec7`, with RED's `7159e89c` merged at `9671b167`. GREEN wrote no test and edited none.
{#where}

| sha | what |
|---|---|
| `50e9bdd9` | every L291 item except B1's payload headers |
| `47c5d53a` | B1: a fully withheld scan section leaves whole; the tier header drops its name; footers in one edit pass |
| `6a5ff9ce` | B1: the sibling pass in `Plan.select` removed (mutants fg03/fg04 showed it duplicated eligibility and could only add items D4/S1 protect) |
| `9671b167` | merge of RED `7159e89c` (AC-2, AC-12 and term-concept follow L291 (1)) |

| `38eda1eb` | merge of RED `0f351ad4` (L298 cases) |
| `ecbc2bca` | merge of master `d80ef465` (bug-345's fix `d4680cb3`) |
| `99fdba2c` | L298 (2) a fully withheld scan group drops its label; L298 (3) the cue helper never touches `_store_lock` |

{#commits}

## Per ruling {#rulings}

- **(1) B1.** `use_observations.arm_key` hashes `("path", file)` when the item has a path.
  `eligible` admits a concept with a path, and `report._classify` classes it by that path. To
  make that possible, `set_paths` runs before `Plan.select` in all three callers: the scan, the
  pack and `_observe`.
  - `scan._finish` gives each symbol section's items a `section_cut`, plus the tier header and
    names it listed.
  - `withhold(extra=, applied=)` removes a whole section only when none of its items stays.
  - `header_edits` drops the removed section's name from the tier header.
  - `apply_edits` moves the kept offsets.

  {#r1}
- **(2) B2.** In `report`, the lookup of earlier rows per session holds `held_out` rows too.
  {#r2}
- **(3) B3.** `name_cid` is a new additive event field (`telemetry.RECALL_EVENT_FIELDS_V1`; `v`
  stays 1). It is the concept id of the item's own canonical name when a prompt term resolved to
  it, recorded at write time by `annotate(names=name_map(...))`. On the scan it comes from
  `match_concepts`'s resolution; on the recall, from the leg's new `cue_by_term`. `_classify`
  sets `named = name_cid in cue`. {#r3}
- **(4) B4.** `used_events` looks up `delivered_in_session(include_held=True)`, so a fetch of a
  withheld item writes one `used` event whose `ref_query_id` is the held_out row's.
  `agent_usage_report` keeps used events of held_out rows out of the fold and prints their count
  on its own line. The default `delivered_in_session` is unchanged. {#r4}
- **(6) S1.** `eligible` returns False for scope `global`. The global events file's
  appendability check is gone, since no global row is ever held. {#r6}
- **(7) S2.** `focus hook --event session-start` with source `compact` or `clear` (and no
  `agent_id`) writes a ring event `kind=mark` with `compaction` and a sub-second `t`.
  `_context_start` takes the latest of these at or before the row. A ring with none falls back
  to the newest marker file. {#r7}
- **(8) S3.** `use_observations.cue_lookup_timeout(left_s)` returns
  `min(CUE_LOOKUP_TIMEOUT_S or RMX_CUE_LOOKUP_TIMEOUT_S, left_s)`. The daemon op reads it
  in-process with the caller's `cue_timeout_s`, which `verbs._dense_legs` sends as
  `left(CUE_LOOKUP_TIMEOUT_S)`. The replica leg reads it with `left(5.0)`. `CueLookup.reply`
  bounds the lookup's own duration, so a knob of 0 errors every time. {#r8}
- **(9) M1, M2.** `footer_edits` rewrites each scan section footer's token and neighbour counts
  after a withhold. `_echo_pack` calls `plan._stop` when the spans and the named rows disagree:
  one stderr line, counted in `holdout_skipped`, policy @0. {#r9}

## L298 {#l298}

- **(1) G3:** the guard stays (`#g3`). red-u1's `test_attached_memory_keeps_its_withheld_anchor`
  pins it: Y4 fails it.
- **(2):** `context.render_text_spans` gives each group entry a `group_cut`: the blank line,
  the label, its entries and its completeness note. `_scan_holdout` passes these to
  `withhold(extra=)` with the section cuts, so a group goes only when none of its entries stays.
- **(3):** `daemon._read_with_fallback(writer=False)` reads the mirror or the snapshot only. A
  partition the snapshot lacks, or no read store, raises `LookupError`, which `CueLookup` returns
  as `cue_error`. The `memory_recall` op's cue thread uses it, so the thread never waits on
  `_store_lock`.
  - The replica leg's thread takes the replica's own lock, never `_store_lock`.
- **(4):** no change.

{#l298-body}

## Lanes {#lanes}

| run | sha | files | result |
|---|---|---|---|
| r2 | `50e9bdd9` | RED's 3 fold files | 121 passed, 4 failed: B1's headers, plus 3 that conflicted with L291 (1) |
| r3 | `47c5d53a` | `test_use_observations.py` | 48 passed, 3 failed (the same 3 conflicts) |
| r4 | `6a5ff9ce` | RED's 3 fold files | 122 passed, 3 failed (the same 3; RED fixed them in `7159e89c`) |
| verify s0 | `9671b167` | shard 0 of the 325-file U1 verify (`u1-fold-verify-s0`) | **1,588 passed** |
| verify s2 | `9671b167` | shard 2 (`u1-fold-verify-s2`) | **1,676 passed, 1 skipped, 1 xpassed** |
| verify s1 | `9671b167` | shard 1 (`u1-fold-verify-s1`) | cancelled at 20% to keep to the 2-run cap; rerun on this summary's sha as `u1-fold-verify-s1a`/`-s1b` |

{#lanes-table}

**Final verify, `6cf6e4a0` (src = `99fdba2c`):**
- `u1-final-vA`: 2,363 passed, 1 failed. The failure is bug-297, and none of its E lines is
  new against master's `full-0870-85b53d9d`.
- `u1-final-vB`: 2,746 passed, 1 skipped, 1 xpassed, 1 failed. The failure is
  `test_mode_is_textless_counts[scan_prompt]`.

The cause was the fixture's premise, not src. The shared `uo` store drifts as earlier scans
teach it: the `_h1` section comes first and no `wombatize` section is built. The rate-0 base
then delivers only eligible items, so at rate 1 nothing stays delivered, which is correct under
L291 (1). The probe branch `u1-probe-mode` (never merged) has the logs `u1-probe-mode-order`
and `-base`.

RED fixed it in `6ac10481`, merged at `20145d4d`. `test_use_observations.py` on `20145d4d`
gave 54 passed in each of two runs (`u1-final-uo-r1`, `-r2`). {#final-verify}

## Mutations {#mutations}

Each mutant was a scratch commit on `47c5d53a` (`fg04b` on `6a5ff9ce`). Each ran alone, in a
3-wide queue, against its killing test's file. Logs are `u1-mut-fg*.log`.

| id | mutation | result |
|---|---|---|
| fg01 | globals eligible | killed: `test_global_items_are_never_held_out` |
| fg02 | `arm_key` ignores the path | killed: `test_held_out_arm_is_chosen_by_file` |
| fg03 | sibling pass off | survived, so the pass was removed in `6a5ff9ce` |
| fg04 | path concepts ineligible (with the sibling pass) | survived (the sibling pass covered it) |
| fg04b | path concepts ineligible, on `6a5ff9ce` | killed: B1 payload + `arm_is_chosen_by_file` |
| fg05 | whole-section cut off | killed: B1 payload |
| fg06 | tier header edit off | killed: B1 payload |
| fg07 | B2 lookup delivered only | killed: `test_held_out_repeat_is_already_held` |
| fg08 | `named = False` (Y1) | killed: `test_report_classes[named-cue-informed]` |
| fg09 | `include_held=False` | killed: `[held-out-caused]` |
| fg10 | the fold keeps held used events | killed: `test_u1_agent_usage_folds_out_used_events_of_held_out_rows` |
| fg11 | ring compaction marks not read | killed: `[after-compaction]` |
| fg12 | the ring mark not written | killed: `[after-compaction]` |
| fg13 | knob not read | killed: `test_cue_failure_is_counted_on_the_row` |
| fg14 | the lookup's own-duration bound off | killed: the same test |
| fg15 | path concepts are `no evidence route` | killed: B1's report part |
| fg16 | `name_cid` never set | killed: `[named-cue-informed]` |
| fg17 | footer edits off (M1) | **survived**: no test pins M1 |
| fg18 | the M2 count off | **survived**: no test pins M2 |
| fg19 | no name map on the recall | killed: `[named-cue-informed]` |
| fh01 | the cue read with the writer (L298 (3)) | killed: `test_cue_helper_never_waits_on_the_writer` |
| fh02 | group cuts not passed (L298 (2)) | killed: `test_withheld_group_drops_its_label` |
| fh03 | missing-partition raise off | killed: `test_cue_helper_never_waits_on_the_writer` |

`test_mode_is_textless_counts[scan_prompt]` failed in fg14-fg18 with "fixture: no delivered row
on scan_prompt", at load 13-14. It passed in every run at lower load, so it is not a kill. It is
reported as a possible load flake. {#mutations-body}

## G3: where a withheld cut overlaps an item that stays (L293 (4)) {#g3}

The overlap guard in `withhold` is KEPT, because a render exists where it fires:
- The render is a doc, code or section-anchor-concept anchor (eligible) with a same-named
  memory attached (`context.build_context` attaches `find_memory_any_partition(e.name)` to any
  non-memory anchor).
- In `context._spans` the attached memory's naming span is the anchor's own line. Its cut is
  only the body block.
- When the anchor is withheld and the memory stays, the anchor's cut covers a kept span, and
  the guard keeps both delivered. The memory stays when it is feedback, guardrail, untyped or
  global, or when, at a rate below 1, its own file's arm says deliver.

On a read-only copy of the live catalog (2026-11-26) the render has no instance:
- every path-bearing concept is a `file#anchor` section (0 without `#`);
- the 753 non-memory entities that share a memory's name are all path-less term concepts,
  which are never eligible;
- no doc or code entity (named by its path) shares a memory's name.

It needs a memory named like a doc path or a section anchor (`rmx memory add notes.md` beside a
root `notes.md`). That case is red-u1's to write if the lead wants it.

The same overlap test is also live for B1's whole-section cut (`withhold(extra=)`): a section
that keeps any item is not removed. {#g3-body}

## For the review {#flags}

- M1 and M2 have no test (fg17, fg18). They are MEH in the report.
- bug-345: master merged at `ecbc2bca` (`d4680cb3` included).
- The tier header can still list a name whose section was never built (budget, no groups). That
  was true before U1 too.
- A subagent's SessionStart(compact) writes no ring mark (`agent_id`), so it does not bound the
  lead's context.

{#flags-body}
