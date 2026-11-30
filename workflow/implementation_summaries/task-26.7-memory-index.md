---
gmd: "0.1"
id: impl-task-26.7-memory-index
title: "Task 26.7: MEMORY.md grouped by subject and folded by value, the no-line rule first (L372)"
tags: [implementation-summary, plan-26, memory-index, memory-path, l372, bsd-267-early]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# Task 26.7: MEMORY.md bounded {#root}

rel: implements -> [[task-26.7-memory-index-by-subject]]
rel: realizes -> [[task-19.3-subject-tiered-index]]
rel: implements -> [[refmatrix/adr-0007-instruction-architecture#memory-index]]
rel: depends-on -> [[agent-brief-build-267]]
rel: evidence-for -> [[task-26.7-red-live-copy-2026-11-30]]

build-267 (ch-builder), branch `task-26.7-memory-index`, base `87cd6504`, master merged at
`aebde489` (the early look's ACs). One path (L355): every test committed before its change and
seen failing; the early ch-bsd look (L369, bsd-267-early, 6B/8S/4M) ran on the test-first
commit `82fb6fd8` and its ACs (spec `#early-look`) were built here. {#lead}

## What changed {#changed}

In a dir with the `.memory-layout` marker (AC-D) the index is the 19.3 render
(`memory_index._render_tiered`):

- **ADR 0007's no-line rule first (L372).** A memory with an inbound `supersedes` edge whose
  head is a memory on disk (M3), or with its own `rel: encoded-as`, has no line, is counted by
  no fold line, and `check_reach` exempts it with its reason. The edges come from
  `supersede.memory_edges`, THE edge-to-memory mapping, refactored out of `SupersedeView`
  (bug-325), which now also reads `pending_refs`, because a unit an `encoded-as` edge names is
  no ingested doc (bug-216 R10). {#no-line}
- **Subjects (R1, AC-A, AC-8, M2).** One block per live compiled subject (not stale, not
  pattern-scope): `- **<label>** (<n> memories): <top hooks …> — rmx memory recall --subject
  <slug> --k <n>`, n = the store's member count, then its members inline. A member that is no
  file is never inlined or counted. {#subjects}
- **Value order and the tiered fold (R2, R3, AC-3, AC-4).** Scores from the snapshot, virtual
  until 19.2 (19.2 R7's `base` 0.25 / `asserted_floor` 1.0). The fold takes the rest tier,
  then curated-inbound, then feedback LAST; within a tier the lower score, then the newer
  `created`. A memory folds only behind a route that returns it: a store member of its
  subject, or a memory the store holds under its type. Any other keeps its line; this was the
  live finding of AC-S1, see [[#s1]]. {#fold}
- **Routes (R4, B6).** One module table, `ROUTES`: subject lines, one type fold per type
  (`rmx memory list --type <t> --limit <n>`, n the larger of the files on disk and the store's
  count), and the impressions and save-states pointers. The save-states pointer is HEAD's line
  byte for byte (26.3 AC-5, the lead's ruling on `b267-green-final`): it links the newest, and
  the rest are reached by their type route. Class lines (M9 R3) are kept and counted.
  `check_reach(memdir, root=)` runs every route LITERALLY through `python -m refmatrix.cli`,
  and a memory counts as returned only when its full name or entity id fills a table cell
  (`route_returns`). {#routes}
- **The snapshot (R7, AC-5, AC-6).** `.memory_scores.json` records `{t_snap, source, scores,
  tiers, subjects, no_line, heads, inbound, type_counts, ids, mtypes, max_chars}`. `render()`
  and `check()` read it and never the clock. The no-daemon path reuses it with a dated note
  line (`- index note: …`); with no snapshot at all, virtual scores and their note. {#snapshot}
- **The triple (R8, S5).** `MEMORY.md`, `.memory_hooks.json` and `.memory_scores.json` are
  each written atomically under one `fcntl` lock on `.memory_index.lock`. The wait is bounded
  (`lock_timeout`; `RMX_MEMORY_INDEX_LOCK_S` is the test knob). bug-195's repair, a sibling
  writer, takes the same lock (SA-3). {#triple}
- **The allowance (spec #cap).** `write(allow_shrink=True)` (module flag `--allow-shrink`)
  lets ONE write past the content-shrink guard and prints the counts and every memory that
  lost its line, with the reason. A census test fails any truthy `allow_shrink` in `src/`
  outside the module entry. `named_ids` is the one counter: the shrink guard and AC-1 both
  use it, and `_named_count` is gone. {#allowance}
- **The graph (R5, B1-B3).** `memory_index.graph_from_store(store)`. The daemon's
  `memory_index_graph` op is a thin adapter that reads it over the replica: save-state's
  path, called by `handoff._ss_index_graph` once (`retries=0`) inside the deadline.
  `compose_save_state` passes `root` and `deadline` (B2). The bridge reads it over the WRITER
  store under `_store_lock` after its last write (`daemon._bridge_index_graph`, B1). In an
  organised dir the render owns the index, so a refused render leaves the dir byte-identical
  (S4). 26.3's line replace runs only where the render cannot run (no memory file on disk),
  under the index lock (`b05c3d47`). An unmarked dir keeps
  HEAD's write: no snapshot, no lock file, no daemon call (S7). {#graph}

## Seen failing first {#seen-failing}

Logs in `workflow/review-output/`. Each line is `<file>::<test> E <error>`, at the sha named.

At `023338de` (log `b267-red2`, the step-3 tests), every AC of 19.3 and the spec: see the
step-3 report. At `735ebe88` (log `b267-red3`) and `8e95ac88` (log `b267-red4`) for the
early-look tests: {#red-early}

- `tests/test_memory_index.py::test_save_state_writes_the_index_from_the_daemons_graph` E AssertionError: ('feedback_old', '- [Amendment](feedback/feedback_am_new.md) — the amendment … (B2)
- `tests/test_memory_index.py::test_the_bridge_renders_from_the_writers_graph_after_its_last_write` E AssertionError: - [Amendment](feedback/feedback_am_new.md) — the amendment … (B1: the superseded line is still there)
- `tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer]` and `[stopped]` E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0 (no snapshot note; B3)
- `tests/test_memory_index.py::test_write_records_a_score_snapshot_and_check_ignores_the_clock` E TypeError: render() got an unexpected keyword argument 'graph' (B4)
- `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` E AssertionError: {'error': "unknown op: 'memory_index_graph'", 'ok': False} (B6)
- `tests/test_memory_index.py::test_save_state_and_the_bridge_never_pass_the_allowance` E AssertionError: assert {PosixPath('....ewest\n', ...} == {PosixPath('....ule\n\n', ...} (S4: HEAD appends a line first)
- `tests/test_memory_index.py::test_a_subject_member_that_is_no_file_is_never_inlined_or_counted` E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0 (M2)
- `tests/test_memory_index.py::test_a_superseded_memory_with_no_head_on_disk_keeps_its_line` E AssertionError: - [feedback_kept](feedback/feedback_kept.md) — body (M3)
- `tests/test_memory_index.py::test_a_memory_written_after_the_snapshot_renders_and_counts_in_its_type_limit` E AssertionError: - [Encoded rule](feedback/feedback_encoded.md) — body (S2)
- `tests/test_memory_index.py::test_an_unmarked_dir_gets_heads_files_and_save_state_asks_no_daemon` E TypeError: _ss_update_index() got an unexpected keyword argument 'root' (S7)
- `tests/test_memory_index_char_budget.py::test_the_19_3_render_folds_feedback_last_to_fit_a_multibyte_char_budget` E AssertionError: 9000 (M1)
- `tests/test_memory_index.py::test_rmx_memory_index_and_its_flags_run_through_the_cli[...]` and `test_rmx_memory_index_check_reach_runs_through_the_cli`: xfailed strict ("29.5 merge", B5).

Later, each seen failing at its own sha:

- `tests/test_memory_index.py::test_a_memory_no_route_returns_keeps_its_line` E AssertionError: - [reference_r4](reference/reference_r4.md) — ref 4 rrrr… at `3f3f13d4` (log `b267-red5`).
- `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` E AssertionError: ('feedback_sec_new', [], [('rmx memory recall --subject daemon_ops --k 15', ['│ 1 │ 230 │ project_s14 │ … 17 158330 …'])]) at `7d89ff54` (log `b267-b6b`). This is the bare-token match the cell matcher `ab939095` fixed: the content number `17` read as an entity id.
- `tests/test_memory_hook_repair.py::test_an_organised_apply_waits_on_the_index_lock_and_refuses_when_it_is_held` at `126864c8` (log `b267-repair-red`): E AssertionError:   derived      feedback_derived (the repair applied with the lock held; rc 0).

The census guards (`test_no_src_module_passes_a_truthy_allowance_outside_the_module_entry`,
`test_no_second_supersedes_mapper_in_src`) each plant their must-fail inside the test. S8's
guard fired for real at `17935fd6` (log `b267-green1`, E AssertionError: {'memory_index.py':
1}): `REL_VERBS` named the supersede verb, and `82d1fe2b` removed it. {#red-later}

## Mutants {#mutants}

Each mutant is its own commit on a `mut/<name>` branch (never merged), cut from `ab939095`
with `git commit-tree`, so the work tree was never edited. Each ran on its killing test node,
log `b267-mut-<name>`:

| mutant | mutation | sha | killing test | E line |
|---|---|---|---|---|
| `superseded-gets-a-line` | a superseded memory renders a line | `bebc118a` | `tests/test_memory_index.py::test_a_superseded_or_encoded_memory_has_no_line_and_a_plain_feedback_keeps_its_own` | AssertionError: - [New rule](feedback/feedback_new.md) — body |
| `encoded-stays-in-tier` | an encoded-as feedback memory keeps its line in the feedback tier | `4a80d01a` | `tests/test_memory_index.py::test_a_superseded_or_encoded_memory_has_no_line_and_a_plain_feedback_keeps_its_own` | AssertionError: - [Encoded rule](feedback/feedback_encoded.md) — body |
| `reach-fails-on-no-line` | check_reach fails on a no-line memory | `16ea297c` | `tests/test_memory_index.py::test_check_reach_names_each_no_line_memory_as_exempt_and_fails_on_one_with_neither_edge` | AssertionError: Reach(ok=False, missing=['feedback_encoded', 'feedback_old'], exempt={'fee |
| `named-counts-no-line` | the named count includes no-line memories (AC-1) | `4540ba31` | `SURVIVED (re-cut, see r2)` | - |
| `k-dropped` | the printed --k is a fixed 10 | `9ffa5cbd` | `tests/test_memory_index.py::test_a_live_subject_renders_one_line_whose_command_returns_every_member` | AssertionError: ['- **daemon ops** (15 memories): member 0 of daemon ops, a hook long enou |
| `pattern-rendered` | a pattern-scope subject renders (AC-A) | `940c9db3` | `tests/test_memory_index.py::test_a_pattern_scope_or_stale_subject_renders_no_line_and_its_members_stay_reachable[pattern]` | AssertionError: - **jetsam** (3 memories): jetsam member; jetsam member — rmx memory recal |
| `tiers-collapsed` | the fold tiers collapsed into one (AC-3) | `64db947a` | `tests/test_memory_index.py::test_folding_takes_rest_then_curated_inbound_then_feedback_last` | AssertionError: ('rest after inbound', 'project_r00', 'project_c00', {'feedback_f00': 1281 |
| `mtime-order` | the fold by file mtime (AC-6) | `c1a11a12` | `tests/test_memory_index.py::test_with_no_daemon_the_render_uses_snapshot_scores_never_mtime` | AssertionError: - [project_p4](project/project_p4.md) — note 4 yyyyyyyyyyyyyyyyyyyyyyyyyyy |
| `older-folds-first` | at equal score the older folds first (AC-4) | `d65b5b1e` | `tests/test_memory_index.py::test_at_equal_score_the_newer_memory_folds_first` | AssertionError: {'project_newer': 174, 'project_older': 209} |
| `decay-from-now` | render decays scores from now() (B4) | `6121f27c` | `tests/test_memory_index.py::test_write_records_a_score_snapshot_and_check_ignores_the_clock` | AssertionError: check() went out of sync because time passed |
| `note-prints-age` | the no-daemon note prints the snapshot's age (B4) | `72a72298` | `tests/test_memory_index.py::test_write_records_a_score_snapshot_and_check_ignores_the_clock` | AssertionError: the no-daemon note moved with the clock |
| `sidecar-not-atomic` | the sidecar written half, flushed, 50 ms, the rest (S5) | `c8945353` | `tests/test_memory_index.py::test_two_concurrent_writers_leave_each_sidecar_one_writers_complete_output` | AssertionError: [('.memory_hooks.json', 22296, 'Unterminated string starting at: line 152  |
| `lock-released-early` | the lock released between MEMORY.md and the sidecars (S5) | `3f51b431` | `tests/test_memory_index.py::test_two_concurrent_writers_leave_each_sidecar_one_writers_complete_output` | AssertionError: MEMORY.md: 0 -> 40 lines, 5893 chars (caps 200 lines / 6000 chars; 300 mem |
| `allowance-persists` | the allowance outlives its one write (#cap) | `65aa5a5e` | `tests/test_memory_index.py::test_the_shrink_guard_refuses_unless_the_one_write_carries_the_allowance` | AssertionError: the allowance outlived its one write |
| `save-state-passes-allowance` | save-state passes allow_shrink=True (S4) | `4ff28b6e` | `tests/test_memory_index.py::test_save_state_and_the_bridge_never_pass_the_allowance` | AssertionError: assert {PosixPath('....0\n}\n}', ...} == {PosixPath('....ule\n\n', ...} |
| `reach-not-executed` | check_reach judges routes without running them (R4) | `3eee0b49` | `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` | AssertionError: Reach(ok=False, missing=['feedback_am_new', 'feedback_am_old', 'feedback_f |
| `reach-vacuous` | check_reach over an empty memory set (R4) | `af97766c` | `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` | AssertionError: Reach(ok=True, missing=[], exempt={}, checked=0, failed=[], commands=['rmx |
| `reach-trusts-snapshot-members` | check_reach takes the snapshot's subject members on trust (B6) | `d3c213f2` | `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` | AssertionError: Reach(ok=True, missing=[], exempt={'feedback_encoded': 'encoded as unit-r0 |
| `fold-unroutable` | a memory no route returns is folded (AC-S1) | `1d2842c9` | `tests/test_memory_index.py::test_a_memory_no_route_returns_keeps_its_line` | AssertionError: - [reference_r5](reference/reference_r5.md) — ref 5 rrrrrrrrrrrrrrrrrrrrrr |
| `bridge-no-graph` | the bridge writes with no graph (B1) | `ef65a9f8` | `tests/test_memory_index.py::test_the_bridge_renders_from_the_writers_graph_after_its_last_write` | AssertionError: - **daemon ops** (15 memories): syn curated one; 976dde 05dd68 afb8cd b9d2 |
| `bridge-reads-replica` | the bridge reads its graph through the replica (R5) | `6a0de950` | `tests/test_memory_index.py::test_the_bridge_renders_from_the_writers_graph_after_its_last_write` | AssertionError: - **daemon ops** (15 memories): syn curated one; 976dde 05dd68 afb8cd b9d2 |
| `compose-omits-root` | compose_save_state passes no root (B2) | `8ff3ea9e` | `tests/test_memory_index.py::test_save_state_writes_the_index_from_the_daemons_graph` | AssertionError: ('feedback_old', '- [Amendment](feedback/feedback_am_new.md) — the amendme |
| `default-daemon-call` | save-state's graph read with the default daemon.call (B3) | `ff585544` | `tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[hung]` | subprocess.TimeoutExpired: Command '['/Users/rmxtest5/.venv-lane/bin/rmx', 'save-state', ' |
| `class-lines-dropped` | the 19.3 render drops the class lines (AC-A2) | `cb80d50e` | `tests/test_memory_index.py::test_the_impression_class_lines_survive_the_regroup_and_count_against_the_budget` | assert ([]) |
| `class-lines-uncounted` | class lines left out of the char count (AC-A2) | `6d2a545a` | `tests/test_memory_index.py::test_the_impression_class_lines_survive_the_regroup_and_count_against_the_budget` | AssertionError: - **jetsam** (3 memories): jetsam member; jetsam member — rmx memory recal |
| `prose-uncounted` | carried prose left out of the char count (AC-B) | `64ed50e9` | `tests/test_memory_index.py::test_carried_prose_survives_the_19_3_render_and_counts_against_the_budget` | AssertionError: assert 2839 <= 2771 |
| `hooks-by-path` | the render's hooks keyed by path (AC-C, AC-E c) | `ba1ae0c8` | `tests/test_memory_index.py::test_a_moved_memorys_curated_hook_appears_on_its_subject_member_line` | AssertionError: ['- **daemon ops** (15 memories): member 0 of daemon ops, a hook long enou |
| `member-hook-shortened` | a subject member's line carries a shortened hook (AC-E a) | `b4c3101b` | `tests/test_memory_index.py::test_curated_hooks_read_back_unchanged_after_the_regroup` | assert {'project_j0'...ved by…', ...} == {'project_j0'...ld path', ...} |
| `folded-hooks-dropped` | folded entries dropped from the hook sidecar (AC-E a, c) | `28b89244` | `tests/test_memory_index.py::test_curated_hooks_read_back_unchanged_after_the_regroup` | AssertionError: assert {'project_j0'...ld path', ...} == {'project_j0'...ld path', ...} |
| `render-unmarked` | the 19.3 render runs in an unmarked dir (AC-D) | `8ec4be9d` | `tests/test_memory_index.py::test_the_19_3_render_runs_only_where_the_layout_marker_is` | AssertionError: assert '**daemon ops**' not in '- **jetsam*...est note 9\n' |
| `render-not-idempotent` | a second render differs (AC-E b) | `1fc88dda` | `tests/test_memory_index.py::test_curated_hooks_read_back_unchanged_after_the_regroup` | AssertionError: assert False |
| `named-counts-no-line-r2` | the same, on the strengthened test (`4bb4bc9d`: a subject line names the no-line memories) | `f4a19901` | `tests/test_memory_index.py::test_named_memories_are_counted_over_those_that_keep_a_line` | AssertionError: assert {'feedback_en...edback_plain'} == {'feedback_ne...edback_plain'} |
| `lock-released-early-r2` | the same, re-locking with a blocking wait so only a torn read can kill it | `0f3faa59` | `tests/test_memory_index.py::test_two_concurrent_writers_leave_each_sidecar_one_writers_complete_output` | AssertionError: a reader holding the lock saw MEMORY.md and its snapshot torn: [24000, 6000, 6000] |
| `default-daemon-call-r2` | the same, on the hang-guarded test (`f83c78b8`) | `861496b2` | `tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[hung]` | subprocess.TimeoutExpired: Command '['…/rmx', 'save-state', …] (the 60 s hang guard) |

`named-counts-no-line` SURVIVED on the first fixture, on its node and on its whole file
(`b267-mut-named-counts-no-line-file` at `4540ba31`: 62 passed, 4 xfailed): a no-line memory
has no line to be named by, so the count could not see it. Its run on the full verify set was
not made: the strengthened test settles it, and only the 9 `memory_index` importers reach
`named_ids`. `4bb4bc9d` strengthened the test; the re-cut `-r2` is killed. `lock-released-early` first failed by crashing the writer (its re-lock returned None), which was not the guarded property; the re-cut `-r2` re-locks with a blocking wait and is killed by the shared-lock reader. `default-daemon-call` is killed by the `[hung]` case only (`[held-writer]` and `[down]` pass under it, as designed): the save-state subprocess ran past its 60 s hang guard.

{#mutants-body}

## Verify set {#verify}

The verify set: every test file importing a changed module (`memory_index`, `supersede`,
`daemon`, `handoff`, `ingest_gmd`; 204 files by grep, `tests/test_hooks.py` among them for
`test_template_versions`), plus the nine repo guards, split across two lanes:

| log | sha | files | tally |
|---|---|---|---|
| `b267-verify-A` | `6c1b15d4` | 104 | 8 failed, 2251 passed, 5 xfailed, 1 xpassed |
| `b267-verify-B` | `26a7011d` | 103 | 2 failed, 2357 passed |
| `b267-focus-b05` | `b05c3d47` | `test_savestate_subfolder.py`, `test_memory_index.py`, `test_memory_index_layout.py`, `test_memory_index_char_budget.py`, `test_memory_hook_repair.py` | 263 passed, 4 xfailed |
| `b267-verify-A2` | `b05c3d47` | 104 | 5 failed (bug-297: the 5 `test_bug179_anchor_parity` cases, the same bug-254 E line as `full-0900`), 2254 passed, 5 xfailed, 1 xpassed |
| `b267-verify-B2` | `b05c3d47` | 103 | 2359 passed |
| `b267-green-final` | `4bb4bc9d` | the 9 `memory_index` importers | 2 failed, 447 passed, 4 xfailed, 1 xpassed |
| `b267-green-final2` | `26a7011d` | `test_savestate_subfolder.py`, `test_memory_hook_repair.py` | 79 passed |
| `b267-guards-final` | `f83c78b8` | the two guards, `test_memory_index.py` | 146 passed, 4 xfailed (the four strict "29.5 merge" cases) |

{#verify-table}

At the head, `b05c3d47`, the whole verify set is clean apart from bug-297 (`b267-verify-A2`, `b267-verify-B2`). Every failure across all the runs, by its E line:
- `tests/test_bug179_anchor_parity.py` x5 (verify-A): the same reason as the 0.90.0 baseline
  `full-0900`, "bug-254: the gate's resolver finds no memory dir for <the slot's run dir>",
  with only the slot path differing. Pre-existing, from the slot environment.
- `test_check_reach_follows_every_printed_route_literally` (verify-A, at `6c1b15d4`): the
  bare-token match, fixed at `ab939095` (`b267-b6c` passed; `b267-green-final` passed).
- `test_savestate_subfolder.py` x2 (verify-A, green-final): 26.3's AC-5 tests. The lead
  ruled them a regression in the save-states line class. Restored as written at `75fa9124`
  and fixed at `b05c3d47` (the pointer is HEAD's line, and the needle runs under the lock where
  the render cannot): `b267-focus-b05`, 263 passed. Seen failing at `4bb4bc9d`:
  `tests/test_savestate_subfolder.py::test_ac5_update_index_links_savestates_and_replaces_the_legacy_line`
  E AssertionError: - [Old](savestate_x.md) — old hook;
  `tests/test_savestate_subfolder.py::test_ac5_the_pointer_line_and_recall_state_name_the_same_newest`
  E AssertionError: ['- [Save-states (2), newest savestate_n](savestates/savestate_n.md) — rmx
  memory list --type session/recall-state --limit 2'].
- `test_mock_registry_coverage`, `test_wallclock_census` (verify-B): my own. B4's clock double
  had no registry row, and B3 asserted an elapsed-time upper bound. Both fixed at `f83c78b8`
  (`b267-guards-final`).
- The xpass: `test_task25_1_recall_budget.py`'s `replica-on` case,
  `xfail(strict=False, reason="bug-312 (flaky)")`. Pre-existing.

{#verify-failures}

{#verify-body}

## AC-S1: the live copy on the build {#s1}

A copy of the live memory dir with the marker placed on the copy, and the graph read from a
copy of `catalog.read.duckdb` by `graph_from_store` (read-only; `HOME` pointed at a scratch dir
so no child reached the live hub):

| what | value |
|---|---|
| render | 23,997 chars (24,581 bytes), 155 lines, under the 24,000 budget (`b05c3d47`) |
| the 7 superseded memories that had a line | none has one |
| named (inline or by a subject line) | 263, against 1.5 × HEAD's 143 = 214.5 |
| route lines | 56 subjects, 4 type folds (feedback, project, reference, and 52 save-states behind HEAD's pointer), the impressions pointer |
| `check_reach` | ok over all 455: 0 missing, 27 exempt, 61 routes run (26 s) |
| idempotence | a second write is byte-identical; `check()` reads in sync |

{#s1-table}

The first run found 2 of 455 memories folded behind routes that could not return them:
`impression_bsd_ledger_2026_11_25` was never bridged as a memory row, and
`reference_utilities_dir` is stored as `curated` while its file says `reference`. That gave
the routable rule ([[#fold]], `85520173`). Both are data defects in the live store for the lead
to look at; the index now keeps both on a line. {#s1-finding}

## Self-audit {#self-audit}

```
1 real:     graph_from_store over a copy of catalog.read.duckdb + memory_index.write over a copy
            of the live memory dir with the marker placed on the copy (HOME a scratch dir) ->
            "chars 23997 bytes 24581 lines 155" at b05c3d47; check_reach "ok True checked 455
            missing 0 exempt 27 failed 0 commands 61"; a second write byte-identical, check()
            True. The real `rmx save-state`
            ran in the suite (B1, B2, B3 cases) over sandbox stores.
2 wiring:   test_save_state_writes_the_index_from_the_daemons_graph and
            test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer|hung|down]
            enter via `rmx save-state` (CLI subprocess -> compose_save_state -> the daemon's
            memory_index_graph op); test_the_bridge_renders_from_the_writers_graph_after_its_last_write
            via `rmx save-state` with its bridge (the daemon's ingest_gmd op ->
            _bridge_index_graph); test_recall_pack_prints_each_curated_hook_after_the_regroup via
            `rmx memory recall --pack`; test_the_allowance_is_a_flag_of_the_module_entry_point
            and the 26.1 run_entry cases via `python -m refmatrix.memory_index`; check_reach runs
            every route through `python -m refmatrix.cli`. `rmx memory index` itself: strict
            xfail until 29.5 (B5).
3 census:   writers of MEMORY.md / the sidecar / the snapshot: _write_organised (the locked
            triple), repair_cut_hooks (now under the same lock in an organised dir: 126864c8 /
            47ca60b5), _ss_update_index's needle in an organised dir with no memory file (under
            the same lock, b05c3d47), the un-organised write, needle and save_hooks (HEAD's, no
            lock, S7). Callers of
            write: handoff._ss_update_index (graph + deadline), ingest_gmd.regenerate_memory_index
            (daemon: read_graph over the writer; cli.py:11546 in-process: none -> the snapshot
            path, left for 29.5, R9), memory_index.main. Edge-to-memory mapping:
            supersede.memory_edges, used by SupersedeView, encoded_as and graph_from_store's
            inbound; guard test_no_second_supersedes_mapper_in_src. The allowance: one site
            (main); guard test_no_src_module_passes_a_truthy_allowance_outside_the_module_entry.
            The named counter: named_ids only (_named_count removed; its layout test moved).
            Route match: route_returns only (check_reach and the B6 plant). The 26.1 and 26.3
            tests of the organised render moved to the 19.3 shape (82d1fe2b), each keeping
            its rule; 26.3's AC-5 tests restored as written and met in code (b05c3d47),
            keeping its rule.
4 bound:    save-state's index step: verbs.memory_partition(timeout=budget) + daemon.call(
            memory_index_graph, timeout=max(0.5, left), retries=0) + the lock wait
            (max(0.5, remaining)); worst case deadline + 1.0 s (with no deadline, 10 + 0.5 + 10 s).
            The bridge, in-daemon: _store_lock acquired as the ingest body acquires it, then the
            lock wait (10 s). check_reach (an operator command, not a hook): N routes x 120 s
            each (61 routes ran in 26 s on the live copy).
5 busy:     held writer -> the graph read is lock-free over the replica, the index takes the
            fresh graph ([held-writer]); a daemon that answers nothing (SIGSTOP) -> one bounded
            call, the snapshot + its note, rc 0 under the 60 s hang guard ([hung]); down -> the
            snapshot + its note ([down]). A held index lock -> the write refuses, the triple
            untouched (test_a_writer_that_cannot_take_the_lock_says_so_and_leaves_the_triple).
6 guard:    the no-line drop fires on an inbound supersedes edge with a live head (the syn store
            and the live copy: 7 lines gone); M3's head check fires when the head is no file;
            the routable rule fires on the live data (a memory stored as curated, a memory never
            bridged); the shrink guard fires on 25 of 40 superseded (_shrink_fixture), the
            allowance passes one write; every one handed its state by its test, none patched.
7 loud:     forced a corrupt .memory_scores.json -> exit 0, stderr "MEMORY.md: …/.memory_scores.json:
            score snapshot unreadable (JSONDecodeError: …); rendering with virtual scores" and the
            note line in the index; forced a held .memory_index.lock -> write returns 0, stderr
            "MEMORY.md: could not take .memory_index.lock within 0.2s (another index write holds
            it); .memory_hooks.json and .memory_scores.json also untouched; index left
            untouched"; no daemon on save-state -> stderr "MEMORY.md: no daemon graph (…); the
            index renders from the last snapshot". check_reach failure -> module exit 1, each
            unreachable memory and each command that could not run named.
8 handoff:  rmx memory index (plain, --check, --allow-shrink, --check-reach) -> spec
            #early-look AC-B5, strict xfail("29.5 merge") x4; the CLI in-process bridge's graph
            -> no AC yet: the lead's to place with 29.5 (named in #open); Q145 (the live marker)
            -> with the user. No other deferral.
9 measure:  23,997 chars on the live copy under the 24,000 budget (false would read > 24,000 or
            STILL OVER); named 263 vs 1.5 x 143 (HEAD's inline count on the same copy, the
            control); reach 455/455 (it read 453/455 before 85520173, so the number can fail);
            one read of a copy taken 2026-11-30, no interval (a snapshot measurement).
10 power:   every new test failed at its base for its stated reason (#seen-failing, logs
            b267-red2..5, b267-b6b, b267-repair-red); 31 mutations each killed on its node, 2 of them after a re-cut
            (#mutants); must-fail plants inside B6 (three), S4's and S8's censuses; fixtures
            sized for the property (the tier test forces feedback to fold, B4's orders disagree,
            the AC-0 dir holds 119 memories with six live subjects).
```

{#self-audit-body}

## Open items {#open}

- **Q145, with the user.** The live dir has no marker, so nothing here changes the live
  `MEMORY.md` until the lead places it (bsd's conditions: its own POP row after the deploy,
  backed up, the 26.5/26.8 amendments in the same change). AC-S1 above is the re-measure on
  the copy that it asks for before the live write.
- **29.5 (R9).** `rmx memory index <memdir>`, `--check`, `--allow-shrink` and `--check-reach`
  are strict xfails until 29.5 merges `cli/memory_cmds.py`. The CLI's in-process bridge path
  (`cli.py:11546`, daemon down) calls `regenerate_memory_index_reported` with no `read_graph`,
  so it takes the no-daemon snapshot path with its note. It gets the writer graph when the
  same 29.5 window lets `cli/` pass it.
- **B3's busy case.** The graph read is lock-free over the replica, so a held writer does not
  stop it (the test asserts the fresh graph). The case that answers nothing is a real daemon
  under SIGSTOP. No separate busy-pool case was built.
- **The live data defects** in [[#s1-finding]], for the lead.

{#open-body}
