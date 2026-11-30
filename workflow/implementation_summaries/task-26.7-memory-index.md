---
gmd: "0.1"
id: impl-task-26.7-memory-index
title: "Task 26.7: MEMORY.md grouped by subject and folded by value, the no-line rule first (L372)"
tags: [implementation-summary, plan-26, memory-index, memory-path, l372, bsd-267-early, bsd-267]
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
rel: implements -> [[bsd-267-257fe8f6#findings]]

build-267 (ch-builder), branch `task-26.7-memory-index`, base `87cd6504`, master merged at
`aebde489` (the early look's ACs). One path (L355): every test committed before its change and
seen failing; the early ch-bsd look (L369, bsd-267-early, 6B/8S/4M) ran on the test-first
commit `82fb6fd8` and its ACs (spec `#early-look`) were built here. The one pass before
the merge (bsd-267, NO-GO 5B/3S/6M at `257fe8f6`) is answered in [[#bsd-267]]: B1 to B5, S2,
and M3, M4 and M6 folded (bug-424, bug-427, bug-428, bug-430, with bug-421); M1 (bug-425) is
answered by B2's result field; M2 and M5 stay rows (bug-426, bug-429); S1 is Q146, the
user's. {#lead}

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
  tiers, subjects, no_line, heads, inbound, type_counts, ids, mtypes, skipped_edges,
  max_chars}`. `render()`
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
  `memory_index_graph` op is a thin adapter that reads it over its own snapshot Store
  (`private=True`, bsd-267 B1): save-state's path, called by `handoff._ss_index_graph` once
  (`retries=0`) inside the deadline. `compose_save_state` passes `root` and `deadline` (B2),
  and `verbs.save_state` passes `verbs.memory_partition` down as `memory_partition(budget)`,
  so the engine does not import the capability layer (`456b987d`, the L2 ratchet).
  The bridge reads it over the WRITER store under `_store_lock` after its last write
  (`daemon._bridge_index_graph`, B1); the CLI's daemon-down bridge calls the same reader over
  its own store (bug-421). In an organised dir the render owns the index, so a refused render
  leaves the dir byte-identical (S4), and the save-state result says which save-state the index
  does not name (bsd-267 B2), judged again after the bridge renders. No line is written around
  the render, even where it cannot run: 26.3 AC-5 is amended to this, and the needle branch is
  removed (the lead's decision on bsd-267's confirm, `3a885178`). An unmarked dir keeps HEAD's
  write: no snapshot, no lock file, no daemon call (S7). {#graph}

## The bsd-267 fixes {#bsd-267}

The one pass before the merge, [[bsd-267-257fe8f6]] (NO-GO at `257fe8f6`). Tests first at
`3a8af35b` (log `b267-bsd-red`: 15 failed, 75 passed, each for its finding, E lines in
[[#seen-failing]]); the fixes at `dd152b25`, the docs at `c4801245`, the verb's docstring at
`1867283e`.

- **B1 (and S3, bug-424): the graph read is cheap, scoped and private.** `supersede.memory_edges`
  read the edges in one statement, then looked up their endpoints with one `IN` query per 500
  ids; it now joins both endpoints in the edge read and resolves an anchored endpoint from one
  read of the memory rows. `graph_from_store` reads the subjects and their members in one join
  (it ran `subject_leaves`, a `get_memory` per leaf, per subject). Measured on a copy of the
  live catalog, best of 3, same results:

  | read | before | after |
  |---|---|---|
  | `graph_from_store`, the `refmatrix` partition, on a `_MemMirror` loaded from the copy | 2,252 ms | 116 ms |
  | the same, file-backed (the `private` path: open the snapshot, read, close) | 2,504 ms | 153 ms |
  | `graph_from_store`, `sessions-refmatrix`, mirror | 1,932 ms | 18 ms |
  | `SupersedeView`, unscoped (the push channels' read), mirror | 99 ms | 13 ms (identical edges, names and skipped count) |

  The `refmatrix` partition's graph is identical before and after apart from the new
  `skipped_edges`; `sessions-refmatrix` loses 27 no-line entries that were another partition's
  (M3). `memory_index_graph`, `memory_brief` and `top_concepts` (with a partition) now read
  with `private=True`. The class check is a census, not a list:
  `tests/test_read_path_partition_and_budget.py` finds every daemon op that reads through
  `_read_with_fallback`, directly or through a daemon helper (16, `stats` via `_store_health`
  among them). Each op must appear in `LIVE_COPY_MS`, its read timed on the live copy. Every op
  at 250 ms or more, and every op that was private before, runs on a real daemon shell under a
  call-through observer that tries the mirror's use-lock without blocking. Planted must-fails:
  a helper-reached op the table does not know, and a non-private read seen holding the lock.
  {#b1}
- **M3 (bug-427).** `memory_edges(partition_id=)` reads ONE partition's memory edges: the source
  is a memory row of that partition or a node of one, and so is a memory target. `skipped`
  then counts only a memory's own rel lines whose target maps to no memory: 695 on the live
  copy, against 27,668 with the docs' edges counted. The graph carries it as `skipped_edges`,
  the score snapshot keeps it, and `rmx memory index --check-reach` prints it. The fixture's
  twin partition holds a same-named memory, superseded there and encoded there. {#m3}
- **B2 (26.3 AC-5 on the production path).** I took the lead's "report it in the result"
  route, because AC-S4 requires the dir to stay byte-identical when the save-state index step
  is refused. An organised save-state whose render did not land (refused, or failed) returns
  `index: {outcome, said, unnamed: <id>}`. `rmx save-state` prints one unwrapped line:
  `index: MEMORY.md does not name <id> (refused): <the refusal> -- the save-state is on disk
  and recall-state reads it`. When the render lands, the pointer names the new save-state
  (AC-5's one "newest"). The `_ss_update_index` docstring now describes this. The result's
  `said` carries the write's report and its note, so an MCP caller sees a refusal and the
  "no daemon graph" note (M1, bug-425). {#b2}
- **B3 (bug-421).** The CLI's daemon-down `ingest-gmd --as-memory` renders from the graph of
  its own store. `daemon._bridge_index_graph` runs inside the in-process daemon, the same
  reader the daemon's bridge uses. The test runs through the CLI with the daemon stopped. {#b3}
- **B4.** The `[hung]` case is a discriminator that reads no clock to judge. The daemon process
  is SIGSTOPped, and SIGCONTed when the save-state exits, or 20 s past its 3 s budget,
  whichever comes first. A save-state that keeps its deadline renders from the snapshot with
  the note. One that ignores the deadline gets the daemon's late answer and renders no note.
  bsd's mutant `0f317734`, re-cut onto the fix as `f7ff0041`, is in [[#mutants]]. {#b4}
- **B5.** `_write_organised`'s refusals are one table, `memory_index.REFUSALS`. A row's remedy
  is a whole command on its own line, with the memdir shell-quoted:
  `MEMORY.md: if that is on purpose, run once: rmx memory index <memdir> --allow-shrink`.
  The test triggers every row that has a command through `rmx memory index` and runs the
  printed command as printed: one write goes through, and the next plain run over the old
  index refuses (exit 1). The planted must-fail is a row with no trigger. {#b5}
- **M4 (bug-428).** `Reach.routed` lists the memories a route had to return (on disk, not
  named inline, not exempt), and `checked = len(routed)`; the test pins the set. {#m4}
- **M6 (bug-430).** `memory_index.run` returns `(exit code, refused)`. `rmx memory index` exits
  1 on any refused write, and `--allow-shrink` exits 1 when refused at either entry. A plain
  write at the module entry keeps exit 0, because 26.1 AC-5's tests pin it
  (`tests/test_memory_index_layout.py`). The bridge's line for a refusal is the refusal alone,
  with no "regenerated (0 line(s))". {#m6}
- **AC-B5.** `rmx memory index <memdir> [--check | --check-reach [--root <store>] |
  --allow-shrink]` is in `cli/memory_cmds.py`; the four strict xfails are now passing tests.
  It is classified `INTERNAL_CLI`: an operator command over files, with no store read, so
  it has no verb. Its seed is in `tests/test_verb_parity.py`, and the CLI tree is
  regenerated. {#ac-b5}
- **S2.** ADR 0007 `#memory-index` and `#removal-order` are amended, with
  [[refmatrix/adr-0007-instruction-architecture#amend-12]], and so is the spec's `#cap`: under
  L372, feedback folds at the cap before its unit exists, and its delivery is the type route.
  The order is left open for Q146. {#s2}

{#bsd-267-body}

### The bsd-267 confirm (NO-GO on `6d8cdb8c`), folded {#bsd-267-confirm}

Tests first at `d513c33f` (log `b267-confirm-red`: 3 failed, 57 passed, each for its finding);
the fixes at `3a885178` (log `b267-confirm-green`: `test_memory_index.py`,
`test_savestate_subfolder.py`, `test_save_state.py`, `test_memory_index_layout.py`,
`test_memory_hook_repair.py`, 269 passed).

- **267-B4.** The no-deadline default is now a knob, `RMX_SS_GRAPH_TIMEOUT_S` (10 s). The hung
  discriminator holds it at 6 × `GATE_MARGIN_S` (120 s). A read that ignores the deadline and
  falls back to the default is therefore still waiting when the daemon resumes. Evidence:
  - bsd's `8c633e3e`, re-cut onto the fix as `6caf3de0`, fails `[hung]`.
  - The same mutant at the RED sha, `4b3dd5b8`, passes 3 of 3: the knob is what kills it.
  - `0f317734`, re-cut as `ab802f62`, still fails `[hung]`.
  - Not covered: a mutant that hard-codes its own constant under the gate's ~23 s would still
    pass. The gate is not tightened, because it is sized for a loaded lane's CLI start. {#confirm-b4}
- **267-B5.** An `ast` census holds the index write (`write`, `_write_organised`) to the table.
  Neither function may `return 0` outside `return _refuse(...)` or hold a string literal that
  says a refusal or prints a remedy; docstrings are excepted.
  - Its planted must-fail is a free-form remedy printed around the table.
  - It fired on the real source at RED: `write`'s empty-dir refusal (`write:1882: return 0
    outside _refuse`). That refusal is now `REFUSALS["empty"]`.
  - `repair_cut_hooks`, a separate command with its own exit codes, is outside the census. {#confirm-b5}
- **267-B2 (the needle; the lead's decision).** 26.3 AC-5 is amended in its spec. In an
  organised dir the index is the render's alone. A refused, failed or impossible render
  leaves MEMORY.md byte-identical, and the result and the stdout line name the save-state the
  index does not name.
  - `_ss_update_index`'s organised needle branch is removed. The un-organised needle is HEAD's,
    unchanged.
  - `test_savestate_subfolder.py`'s needle test is re-pointed and renamed
    `test_ac5_an_organised_index_the_render_cannot_write_names_the_save_state_in_the_result`.
    At RED it failed with E AssertionError: assert '- [New Title….md) — keep\n' == '- [Old](save….md) — keep\n'.
  - The landed-render AC-5 test (`test_ac5_a_save_in_an_organised_dir_leaves_no_top_level_link`)
    also asserts the result names nothing as unnamed.
  - The pointer test (`test_ac5_the_pointer_line_and_recall_state_name_the_same_newest`)
    already matches the ruled route and is unchanged.
  - The changed-assertion commit check is not this task's (a process task the user is ruling
    on). {#confirm-b2}
- **MEH: the stale "does not name" line.** `_ss_index_names` is the one judge.
  `finalize_save_state` re-judges `index.unnamed` after its bridge renders the index; a
  bridge-written index sets `outcome: written by the bridge`.
  - The test runs `rmx save-state` with its bridge and the daemon down. Save-state's own render
    shrinks on the snapshot's stale no-line set, then the bridge renders from its store.
  - RED E line: AssertionError: (['index: MEMORY.md does not name savestate_b267989f91
    (refused): the render would keep 16 of 40 content lines …'.
  - Mutant `06f55d37` (no re-judge) fails it. {#confirm-meh}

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

At `3a8af35b` (log `b267-bsd-red`), the bsd-267 tests, before any fix: {#red-bsd267}

- `tests/test_read_path_partition_and_budget.py::test_a_long_read_op_holds_no_mirror_lock[memory_brief]`, `[memory_index_graph]`, `[top_concepts]` E AssertionError: ('memory_index_graph', [False]) (each with its op; B1). `[context]` and `[graph_recall]` passed: private before.
- `tests/test_memory_index.py::test_the_graph_op_reads_supersedes_through_supersede_py_and_marks_subjects` E AssertionError: {'feedback_encoded': …, 'project_r40': 'superseded by twin_successor', …} (M3); `test_check_reach_follows_every_printed_route_literally` and `test_save_state_writes_the_index_from_the_daemons_graph` fail on the same twin entries.
- `tests/test_memory_index.py::test_save_state_and_the_bridge_never_pass_the_allowance` E AssertionError: MEMORY.md regenerated in …/memory (0 line(s)) (M6).
- `tests/test_memory_index.py::test_rmx_memory_index_and_its_flags_run_through_the_cli[flags0..2]` and `test_rmx_memory_index_check_reach_runs_through_the_cli` E AssertionError: Usage: main memory [OPTIONS] COMMAND [ARGS]... Error: No such command 'index'. (AC-B5)
- `tests/test_memory_index.py::test_a_refused_save_state_render_says_which_save_state_the_index_does_not_name[shrink]`, `[prose]` E AssertionError: ('save-state …', '…; index left untouched') / assert [] (B2: nothing names the save-state).
- `tests/test_memory_index.py::test_the_daemon_down_bridge_renders_from_its_own_stores_graph` E AssertionError at `assert f"{target}.md" not in text`: the superseded `feedback_f06` keeps its line (B3, bug-421).
- `tests/test_memory_index.py::test_every_refusal_remedy_runs_as_printed` E AttributeError: module 'refmatrix.memory_index' has no attribute 'REFUSALS' (B5: no table, no runnable remedy).
- M4's assertion and B4's discriminator are not reached or pass at the RED sha (the twin fails the check-reach test first; the deadline is kept). Both are seen failing on their mutants in [[#mutants]].

The census guards (`test_no_src_module_passes_a_truthy_allowance_outside_the_module_entry`,
`test_no_second_supersedes_mapper_in_src`) each plant their must-fail inside the test. S8's
guard fired for real at `17935fd6` (log `b267-green1`, E AssertionError: {'memory_index.py':
1}): `REL_VERBS` named the supersede verb, and `82d1fe2b` removed it. {#red-later}

## Mutants {#mutants}

Each mutant is its own commit on a `mut/<name>` branch (never merged), cut from `ab939095`
(the bsd-267 four from `dd152b25`) with `git commit-tree`, so the work tree was never edited. Each ran on its killing test node,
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
| `bsd-ignores-deadline` | bsd's `0f317734` re-cut onto the fix: the graph read waits 30 s whatever the deadline (bsd-267 B4) | `f7ff0041` | `tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[hung]` (1 failed, 2 passed) | AssertionError: ("the graph read outlived save-state's deadline and took the daemon's late answer", … |
| `bridge-cli-no-graph` | the CLI's daemon-down bridge writes with no graph (bug-421) | `b19dcc75` | `tests/test_memory_index.py::test_the_daemon_down_bridge_renders_from_its_own_stores_graph` | AssertionError: - [Amendment](feedback/feedback_am_new.md) — the amendment |
| `reach-checked-is-disk` | `Reach.checked = len(disk)` (bsd-267 M4) | `b1d53157` | `tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally` | AssertionError: Reach(ok=True, … and 119 == 100) |
| `graph-unscoped` | `graph_from_store` reads every partition's edges (bsd-267 M3) | `13cce821` | `tests/test_memory_index.py::test_the_graph_op_reads_supersedes_through_supersede_py_and_marks_subjects` | AssertionError: {…, 'project_r40': 'superseded by twin_successor', …} |
| `b267c-default-10s` | bsd's `8c633e3e` re-cut onto `3a885178`: the deadline ignored, the no-deadline default kept (confirm B4) | `6caf3de0` | `tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[hung]` (1 failed, 2 passed) | AssertionError: ("the graph read outlived save-state's deadline and took the daemon's late answer", … |
| `b267c-ignores-deadline-30s` | `0f317734` re-cut onto `3a885178` | `ab802f62` | the same `[hung]` (1 failed, 2 passed) | the same |
| `b267c-default-10s-at-red` | `8c633e3e` at the RED sha, before the knob (control) | `4b3dd5b8` | the same node | SURVIVES, 3 passed: the knob is what kills it |
| `b267c-unnamed-not-rejudged` | `finalize_save_state` never re-judges `unnamed` (confirm MEH) | `06f55d37` | `tests/test_memory_index.py::test_a_save_state_whose_bridge_writes_the_index_does_not_say_it_is_unnamed` | AssertionError: (['index: MEMORY.md does not name savestate_b26790dfef (refused): … |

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
| `b267-bsd-red` | `3a8af35b` | `test_read_path_partition_and_budget.py`, `test_memory_index.py` | 15 failed (each for its finding, [[#red-bsd267]]), 75 passed |
| `b267-bsd-green1` | `dd152b25` | `test_read_path_partition_and_budget.py`, `test_memory_index.py`, `test_verb_parity.py`, `test_docs_generated.py` | 266 passed |
| `b267-bsd-green2` | `dd152b25` | `test_memory_index_layout.py`, `test_memory_hook_repair.py`, `test_savestate_subfolder.py`, `test_scan_prompt_dedup.py`, `test_verbs_memory_recall.py`, `test_memory_bridge.py`, `test_brief_detectors.py`, `test_brief_surfaces.py`, `test_memory_index_char_budget.py` | 307 passed |
| `b267-bsd-verify-A` | `1867283e` | 132 (half of the 263-file set below) | 6 failed (bug-297's 5, and the getsource guard on my census), 2259 passed, 1 skipped |
| `b267-bsd-verify-B` | `1867283e` | 131 | 1 failed (the L2 layering ratchet, mine), 3204 passed, 3 xfailed |
| `b267-bsd-final` | `409815aa` | `test_read_path_partition_and_budget.py`, `test_plan7_10_remedy_r4.py`, `test_memory_index.py` | 102 passed |
| `b267-bsd-final2` | `456b987d` | `test_import_layering_census.py`, `test_memory_index.py`, `test_verb_parity.py` | 255 passed |
| `b267-bsd-final3` | `456b987d` | `test_savestate_subfolder.py`, `test_save_state.py`, `test_bug225_handoff_trunk.py`, `test_memory_bridge.py`, `test_mcp_tools.py` | 144 passed |
| `b267-bsd-verify-A2` | `6aa96988` | the same 132 | 5 failed (bug-297 only, the same bug-254 E lines), 2260 passed, 1 skipped |
| `b267-bsd-verify-B2` | `6aa96988` | the same 131 | 3205 passed, 3 xfailed |
| `b267-confirm-red` | `d513c33f` | the confirm's three new or re-pointed tests, `[hung]`, `test_savestate_subfolder.py` | 3 failed (each for its finding, [[#bsd-267-confirm]]), 57 passed |
| `b267-confirm-green` | `3a885178` | `test_memory_index.py`, `test_savestate_subfolder.py`, `test_save_state.py`, `test_memory_index_layout.py`, `test_memory_hook_repair.py` | 269 passed |
| `b267-confirm-verify-A` | `a2f916ff` | the same 132 | 5 failed (bug-297 only, the same bug-254 E lines), 2262 passed, 1 skipped |
| `b267-confirm-verify-B` | `3a885178` (its lane read the head before the summary commit `a2f916ff` landed; the two differ in this file only) | the same 131 | 3205 passed, 2 xfailed, 1 xpassed (bug-312's `xfail(strict=False)` replica-on case, the set's only non-strict xfail) |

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

The bsd-267 verify set is every test file that imports or runs a changed module: `memory_index`, `supersede`,
`daemon`, `handoff`, `ingest_gmd`, `verbs`, and the `cli` package. That is 254 files by grep, plus the nine
repo guards: 263 files, run at `1867283e` on two group-B lanes. Its failures, by E line:

- `tests/test_bug179_anchor_parity.py` x5 (verify-A): bug-297, the same bug-254 E line as
  `b267-verify-A2` and `full-0900`, with only the slot path differing.
- `tests/test_plan7_10_remedy_r4.py::test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file`
  (verify-A), E AssertionError: ['test_read_path_partition_and_budget.py'] assert on
  inspect.getsource. This was mine: B1's census read daemon functions through
  `inspect.getsource`. Fixed at `409815aa` (an `ast` slice of the source snapshotted at
  import); `b267-bsd-final` passed 102.
- `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise`
  (verify-B), E AssertionError: … 'handoff.py: 2 imports of refmatrix.verbs, ratchet 1'. This
  was mine too. 29.5's ratchet (ADR 0006 `#census-verbs`) landed after 26.7's `_ss_index_graph`
  imported `verbs` for `memory_partition`. Fixed at `456b987d`: `verbs.save_state`, the one
  production caller of `compose_save_state`, passes `verbs.memory_partition` down. An engine
  call without it takes the snapshot path and says so.

At the head, `6aa96988`, the whole 263-file set is clean apart from bug-297
(`b267-bsd-verify-A2`, `b267-bsd-verify-B2`).
After the confirm's fold, the set is clean again apart from bug-297
(`b267-confirm-verify-A` at `a2f916ff`, `b267-confirm-verify-B` at `3a885178`, the same code).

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
| at `1867283e` (the bsd-267 fixes) | the render byte-identical to `b05c3d47`'s; `check_reach` ok: 326 memories judged by a route (M4's `routed`), 0 missing, 27 exempt, 61 routes run (22 s) |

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
            "chars 23997 bytes 24581 lines 155"; the same render byte for byte at 1867283e;
            check_reach "ok True checked 326 missing 0 exempt 27 failed 0 commands 61 22s".
            bsd-267 B1 on the same copy, old code vs new, best of 3: graph_from_store 2252 ->
            116 ms (mirror), 2504 -> 153 ms (file-backed, the private path), SupersedeView
            99 -> 13 ms, outputs identical but for skipped_edges and M3's 27 foreign entries.
            The real `rmx save-state`, `rmx ingest-gmd --as-memory` (daemon down) and
            `rmx memory index` ran in the suite over sandbox stores.
2 wiring:   rmx save-state: test_save_state_writes_the_index_from_the_daemons_graph,
            test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer|hung|down],
            test_a_refused_save_state_render_says_which_save_state_the_index_does_not_name
            [shrink|prose] (B2: the printed index line); with its bridge:
            test_the_bridge_renders_from_the_writers_graph_after_its_last_write; rmx ingest-gmd
            --as-memory, daemon stopped: test_the_daemon_down_bridge_renders_from_its_own_stores_graph
            (bug-421); rmx memory index and its three flags: the four former xfails and
            test_every_refusal_remedy_runs_as_printed (the printed remedy run as printed); the
            daemon ops on a real daemon shell: test_a_long_read_op_holds_no_mirror_lock[5 ops];
            rmx memory recall --pack: test_recall_pack_prints_each_curated_hook_after_the_regroup.
3 census:   daemon read ops: every OPS entry reaching _read_with_fallback, by a closure over
            daemon helpers (16; stats via _store_health), held to LIVE_COPY_MS by
            test_every_read_op_is_timed_on_the_live_catalog; the five at >= 250 ms or private
            before are probed. memory_edges callers: SupersedeView (scan, supersede.live_rows,
            graph_from_store), encoded_as / encoded_as_counted, graph_from_store's inbound;
            only graph_from_store scopes (partition_id). Writers of the index triple:
            _write_organised (the locked triple), repair_cut_hooks (same lock), the un-organised
            write and needle (HEAD's); the organised needle is removed (3a885178). Refusals of
            the write: write's empty-dir row and _write_organised's four, all REFUSALS rows,
            held by the ast census.
            Callers of write: handoff._ss_update_index (graph + deadline; its outcome in the
            result; its partition resolver passed down from verbs.save_state, the one
            production caller of compose_save_state), ingest_gmd.regenerate_memory_index (daemon: _bridge_index_graph over the
            writer; CLI daemon-down: the same reader over its own store, bug-421), memory_index
            .run (the module entry and rmx memory index). Refusals: the four rows of REFUSALS,
            one _refuse. The allowance: main and run only (census guard). Edge mapping:
            memory_edges only (census guard). The 26.1 tests of the organised render moved to
            the 19.3 shape at 82d1fe2b. 26.3's two AC-5 tests did NOT keep their rule at
            26a7011d: they were changed to pass the new code, the lead ruled it a regression,
            and 75fa9124 restored them as written (bsd-267 B2); B2's production path is above.
4 bound:    save-state's index step: verbs.memory_partition(timeout=budget) + daemon.call(
            memory_index_graph, timeout=max(0.5, left), retries=0) + the lock wait
            (max(0.5, remaining)); worst case deadline + 1.0 s. The daemon side: the graph op
            now reads its own snapshot Store (~150 ms on the live copy), so it holds no mirror
            lock (B1); the bridge holds _store_lock for the same ~120 ms read (was 2.3-3 s, S3).
            check_reach (an operator command): N routes x 120 s (61 in 22 s on the live copy).
5 busy:     held writer -> the graph read does not wait on the writer: it reads a private
            snapshot store (before bsd-267 B1 it held the mirror's ONE reader lock: "lock-free"
            was true only of the writer), the index takes the fresh graph ([held-writer]); a
            daemon that answers nothing (SIGSTOP) -> the snapshot + its note, and the
            discriminator proves the deadline, not the hang guard, ended the wait ([hung], B4);
            down -> the snapshot + its note ([down]); the CLI bridge with the daemon down reads
            its own store (bug-421). A held index lock -> the write refuses, the triple
            untouched, and save-state's result names the save-state it did not index.
6 guard:    the no-line drop fires on an inbound supersedes edge with a live head; the twin
            partition's same-named edges do not fire it (M3); the routable rule fires on the
            live data; the shrink guard fires on 25 of 40 superseded; the read-op census fires
            on a planted helper-reached op; the mirror probe fires on a planted non-private
            read; the remedy census fires on a planted row with no trigger.
7 loud:     a corrupt .memory_scores.json -> stderr "score snapshot unreadable (…)" and the note
            line; a held .memory_index.lock -> "could not take .memory_index.lock within …; index
            left untouched", exit 1 from rmx memory index; a shrink -> the refusal plus
            "MEMORY.md: if that is on purpose, run once: rmx memory index <memdir>
            --allow-shrink"; rmx save-state over a refused render -> "index: MEMORY.md does not
            name <id> (refused): <the refusal> -- the save-state is on disk and recall-state
            reads it"; the bridge's refusal line is the refusal alone (M6).
8 handoff:  AC-B5 and bug-421 are built here (no xfail left). Q146 (the feedback fold order)
            and Q145 (the live marker) are the user's. bug-426 (M2, the op's writer fallback
            unbounded server-side) and bug-429 (M5) stay rows. The module entry's plain refused
            write keeps exit 0 (26.1 AC-5's tests pin it): named in #open for a ruling.
9 measure:  23,997 chars on the live copy under 24,000 (false would read > 24,000); named 263 vs
            1.5 x 143 (HEAD's inline count, the control); reach ok, 326 judged by a route; the
            B1 timings against the old code on the same copy, best of 3, with output equality
            checked (a false speed-up would show a different graph). One copy, 2026-11-30.
10 power:   every new test failed at its base for its stated reason (#seen-failing: b267-red2..5,
            b267-b6b, b267-repair-red, b267-bsd-red); 35 mutations killed on their nodes, 2 after
            a re-cut (#mutants), bsd's 0f317734 among them (B4); must-fail plants in the B1, B5,
            S4, S8 and B6 checks.
```

{#self-audit-body}

## Open items {#open}

- **Q145, answered (L373).** The marker goes on the live dir after the deploy, as the lead's
  step. Until then nothing here changes the live `MEMORY.md`. AC-S1 above is the re-measure on
  the copy that bsd asked for before the live write.
- **Q146, with the user.** The fold order within the feedback tier (bsd-267 S1). The
  tie-break is unchanged, as the lead asked; ADR 0007 `#amend-12` keeps the order open.
- **Ruled by the lead (2026-11-30), on this report:** B2's route stands (AC-S4 holds; the
  save-state result and its stdout line name the save-state the index does not name; no
  needle on a refusal). The module entry's plain refused write keeps exit 0
  (`python3 -m refmatrix.memory_index <memdir>`, pinned by 26.1 AC-5's tests);
  `rmx memory index`, the user-facing route, exits 1, as does `--allow-shrink` at either
  entry (bug-430). `rmx memory index` stays `INTERNAL_CLI` (no verb, no MCP tool).
- **bug-426 (M2) and bug-429 (M5)** stay open rows: they were not folded.
- **B3's busy case.** The graph read takes a private snapshot store, not the writer, so a held
  writer does not stop it (the test asserts the fresh graph). The case that answers nothing is a real daemon
  under SIGSTOP. No separate busy-pool case was built.
- **The live data defects** in [[#s1-finding]], for the lead.

{#open-body}

## Every added test, seen failing (for the merge check) {#seen-failing-all}

build-267, after the merge (8982e089): each test the branch added, with the first E line seen,
its log and sha. Two source-scan guards were never seen failing on the real tree; their planted
case fails inside the test.

- tests/test_memory_hook_repair.py::test_an_organised_apply_waits_on_the_index_lock_and_refuses_when_it_is_held E AssertionError:   derived      feedback_derived  (log b267-repair-red, sha 126864c8)
- tests/test_memory_index.py::test_a_superseded_or_encoded_memory_has_no_line_and_a_plain_feedback_keeps_its_own E AssertionError: - [Encoded rule](feedback/feedback_encoded.md) — body  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_check_reach_names_each_no_line_memory_as_exempt_and_fails_on_one_with_neither_edge E AttributeError: module 'refmatrix.memory_index' has no attribute 'check_reach'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_named_memories_are_counted_over_those_that_keep_a_line E AttributeError: module 'refmatrix.memory_index' has no attribute 'named_ids'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_a_live_subject_renders_one_line_whose_command_returns_every_member E AssertionError: ['- [feedback_f0](feedback/feedback_f0.md) — feedback rule 0', '- [feedback_f1](feedback/feedback_f1.md) — feedback ru… (no subject line)  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_a_pattern_scope_or_stale_subject_renders_no_line_and_its_members_stay_reachable[pattern] E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_folding_takes_rest_then_curated_inbound_then_feedback_last E AssertionError: feedback never folded: {'project_c01': 1281, 'project_c02': 1281, 'project_c00': 1281, 'project_c03': 1201, 'project_r00': 1121, …  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_at_equal_score_the_newer_memory_folds_first E AssertionError: {'project_newer': 209, 'project_older': 209}  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_write_records_a_score_snapshot_and_check_ignores_the_clock E FileNotFoundError: [Errno 2] No such file or directory: '…/test_write_records_a_score_sna0/memory/.memory_scores.json'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_with_no_daemon_the_render_uses_snapshot_scores_never_mtime E AssertionError: - [project_p5](project/project_p5.md) — note 5 yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_two_concurrent_writers_leave_each_sidecar_one_writers_complete_output E AssertionError: no index lock file  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_a_writer_that_cannot_take_the_lock_says_so_and_leaves_the_triple E FileNotFoundError: [Errno 2] No such file or directory: '…/test_a_writer_that_cannot_take0/memory/.memory_scores.json'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_the_shrink_guard_refuses_unless_the_one_write_carries_the_allowance E AssertionError: MEMORY.md: 40 -> 40 lines, 2520 chars (caps 200 lines / 24000 chars; 40 memories on disk)  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_save_state_and_the_bridge_never_pass_the_allowance E AssertionError: assert {PosixPath('....ewest\n', ...} == {PosixPath('....ule\n\n', ...}  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_no_src_module_passes_a_truthy_allowance_outside_the_module_entry never seen failing (a census guard: its planted must-fail, a hard-wired allow_shrink=True call, fails inside the test; the real tree never failed it)
- tests/test_memory_index.py::test_no_second_supersedes_mapper_in_src E AssertionError: {'memory_index.py': 1}  (log b267-green1, sha 17935fd6; fired on the real tree: REL_VERBS named the supersede verb)
- tests/test_memory_index.py::test_a_subject_member_that_is_no_file_is_never_inlined_or_counted E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_a_superseded_memory_with_no_head_on_disk_keeps_its_line E AssertionError: - [feedback_kept](feedback/feedback_kept.md) — body  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_a_memory_written_after_the_snapshot_renders_and_counts_in_its_type_limit E AssertionError: - [Encoded rule](feedback/feedback_encoded.md) — body  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_a_memory_no_route_returns_keeps_its_line E AssertionError: - [reference_r4](reference/reference_r4.md) — ref 4 rrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrrr  (log b267-red5, sha 3f3f13d4)
- tests/test_memory_index.py::test_an_unmarked_dir_gets_heads_files_and_save_state_asks_no_daemon E TypeError: _ss_update_index() got an unexpected keyword argument 'root'  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_rmx_memory_index_and_its_flags_run_through_the_cli[flags0] E AssertionError: Usage: main memory [OPTIONS] COMMAND [ARGS]... Error: No such command 'index'.  (log b267-bsd-red, sha 3a8af35b; strict xfail "29.5 merge" before that)
- tests/test_memory_index.py::test_the_allowance_is_a_flag_of_the_module_entry_point E AssertionError: unknown flag --allow-shrink  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_the_19_3_render_runs_only_where_the_layout_marker_is E AssertionError: assert '- **daemon ops** (15 memories)' in '- [feedback_f0](feedback/feedback_f0.md) — feedback rule 0\n- [feedback_f1](feedback/feedback_f1.md) — feedback rule …'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_the_impression_class_lines_survive_the_regroup_and_count_against_the_budget E AssertionError: assert '- **daemon ops** (15 memories)' in '- [A](feedback_a.md) — body\n- [feedback_f0](feedback/feedback_f0.md) — feedback rule 0\n…'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_carried_prose_survives_the_19_3_render_and_counts_against_the_budget E AssertionError: assert '- **daemon ops** (15 memories)' in '<!-- carried from the hand-written index; edit freely -->\n# My memory index\nHand-written: read feedback first.\n…'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_a_moved_memorys_curated_hook_appears_on_its_subject_member_line E AssertionError: no subject line: ['- [feedback_f0](feedback/feedback_f0.md) — feedback rule 0', '- [feedback_f1](feedback/feedback_f1.md) — feedback rule 1', …]  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_curated_hooks_read_back_unchanged_after_the_regroup E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_the_graph_op_reads_supersedes_through_supersede_py_and_marks_subjects E AssertionError: {'error': "unknown op: 'memory_index_graph'", 'ok': False}  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_ac0_the_synthetic_dir_fits_and_names_half_again_heads_inline_count E AssertionError: {'error': "unknown op: 'memory_index_graph'", 'ok': False}  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_check_reach_follows_every_printed_route_literally E AssertionError: {'error': "unknown op: 'memory_index_graph'", 'ok': False}  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_recall_pack_prints_each_curated_hook_after_the_regroup E AssertionError: {'error': "unknown op: 'memory_index_graph'", 'ok': False}  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_save_state_writes_the_index_from_the_daemons_graph E TypeError: _ss_update_index() got an unexpected keyword argument 'root'  (log b267-red2, sha 023338de)
- tests/test_memory_index.py::test_the_bridge_renders_from_the_writers_graph_after_its_last_write E AssertionError: - [Amendment](feedback/feedback_am_new.md) — the amendment  (log b267-red3, sha 735ebe88)
- tests/test_memory_index.py::test_save_state_is_bounded_when_the_daemon_cannot_answer[held-writer] E AssertionError: - [feedback_f0](feedback/feedback_f0.md) — feedback rule 0  (log b267-red3, sha 735ebe88; the [hung] discriminator after B4 fails on mutants f7ff0041 and 6caf3de0 with E AssertionError: ("the graph read outlived save-state's deadline and took the daemon's late answer", …), logs b267-mut-bsd-ignores-deadline and b267c-mut-default-10s)
- tests/test_memory_index.py::test_rmx_memory_index_check_reach_runs_through_the_cli E AssertionError: Usage: main memory [OPTIONS] COMMAND [ARGS]... Error: No such command 'index'.  (log b267-bsd-red, sha 3a8af35b; strict xfail "29.5 merge" before that)
- tests/test_memory_index.py::test_a_refused_save_state_render_says_which_save_state_the_index_does_not_name[shrink] E AssertionError: ('save-state …; a shrink on purpose is one write with --allow-shrink; index left untouched') / E assert []  (log b267-bsd-red, sha 3a8af35b; [prose] the same with the prose refusal)
- tests/test_memory_index.py::test_the_daemon_down_bridge_renders_from_its_own_stores_graph E AssertionError: - [Amendment](feedback/feedback_am_new.md) — the amendment  (log b267-bsd-red, sha 3a8af35b)
- tests/test_memory_index.py::test_every_refusal_remedy_runs_as_printed E AttributeError: module 'refmatrix.memory_index' has no attribute 'REFUSALS'  (log b267-bsd-red, sha 3a8af35b)
- tests/test_memory_index.py::test_every_refusal_of_the_index_write_goes_through_the_table E assert ['write:1882:...t untouched'"] == []  (log b267-confirm-red, sha d513c33f)
- tests/test_memory_index.py::test_a_save_state_whose_bridge_writes_the_index_does_not_say_it_is_unnamed E AssertionError: (['index: MEMORY.md does not name savestate_b267989f91 (refused): the render would keep 16 of 40 content lines …'], …)  (log b267-confirm-red, sha d513c33f)
- tests/test_memory_index_char_budget.py::test_the_19_3_render_folds_feedback_last_to_fit_a_multibyte_char_budget E AssertionError: 9000  (log b267-red2, sha 023338de)
- tests/test_read_path_partition_and_budget.py::test_every_read_op_is_timed_on_the_live_catalog never seen failing (a census guard: its planted must-fail, a helper-reached op the timing table does not know, fails inside the test; the real tree never failed it)
- tests/test_read_path_partition_and_budget.py::test_a_long_read_op_holds_no_mirror_lock[memory_brief] E AssertionError: ('memory_brief', [False])  (log b267-bsd-red, sha 3a8af35b; [memory_index_graph] and [top_concepts] the same with their op names)
- tests/test_savestate_subfolder.py::test_ac5_an_organised_index_the_render_cannot_write_names_the_save_state_in_the_result E AssertionError: assert '- [New Title....md) — keep\n' == '- [Old](save....md) — keep\n'  (log b267-confirm-red, sha d513c33f; the re-pointed AC-5 needle test)

{#seen-failing-all-body}
