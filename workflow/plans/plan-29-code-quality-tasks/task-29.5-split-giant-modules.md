---
gmd: "0.1"
id: task-29.5-split-giant-modules
title: "Task 29.5: split the giant modules — build ADR 0006: cli.py becomes the package refmatrix/cli/, Store is filed by concern, by tool-made moves under equality gates, with a check for every structural bug class"
tags: [task, plan-29, refactor, cli, store, module-size, mechanical-move, census, code-quality, adr-0006, bug-classes]
metadata:
  node_type: task
  status: approved
  plan: plan-29-code-quality
  created: 2026-11-14
  updated: 2026-11-29
---

# Task 29.5: split the giant modules {#root}

> Plan: [[plan-29-code-quality]] ([[plan-29-code-quality#t5]]). Status: drafting (rewritten at
> entry, 2026-11-29).
> **Design:** [[refmatrix/adr-0006-module-layout-and-layering]], Accepted (Q124 = a, L348). This
> spec says how the task builds it; where the two differ, the ADR binds and this spec is revised.
> **Baseline:** POP row 4's clean run ([[task-t0-suite-trust-sweep#r7-4]]), compared by E line.
> **Runs alone and is released alone** ([[#r9]]). User gates: the window's start; each phase's
> merge into the dev tree, which is a store event ([[#r9-store-event]]); the release, which has
> its own go.

rel: part-of -> [[plan-29-code-quality]]
rel: implements -> [[plan-29-code-quality#t5]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering]]
rel: depends-on -> [[task-29.4-suite-health]]
rel: depends-on -> [[task-t0-suite-trust-sweep#r7-4]]
rel: depends-on -> [[tdd-governance]]
rel: depends-on -> [[bug_registry#registry]]
rel: derives-from -> [[spec-alignment-2026-11-26-reports#rows-6-8]]
rel: related-to -> [[task-29.1-registry-triage]]
rel: related-to -> [[velocity-2026-11-29]]
rel: reinforces -> [[feedback_converge_repeated_shapes]]
rel: reinforces -> [[feedback_clean_corpus_hides_a_dead_gate]]
rel: reinforces -> [[feedback_family_list_misses_generated_checks]]
rel: reinforces -> [[feedback_compare_failures_by_error_not_name]]
rel: reinforces -> [[feedback_commit_before_mutation_revert]]
rel: reinforces -> [[feedback_no_silent_failures]]
rel: depends-on -> [[plan-of-plans#decisions]] {row: "plan-29 · 29.5 R0"}

**History.** Written 2026-11-14 at `f3709d2` and revised nine times that day (rulings L105-L111,
L113, L115); ruled "rewrite at entry" by L244; checked row by row on 2026-11-26
([[spec-alignment-2026-11-26-reports#rows-6-8]]; L296 (8): ADR 0006 first; Q106 = a, Q107 = a);
rewritten here from ADR 0006 (L348). The nine revision notes are in git at `5ffd7826` and are not
repeated. {#amended-2026-11-26}

**Citing.** T0, the queue review, the store review and the memory review are cited as code
(`T0#r0-1`), as in [[task-29.4-suite-health#citing]]. {#citing}

## Why, and what the split does for bugs {#why}

`cli.py` is 16,488 lines and `store.py` 9,257. Since 2026-11-15, 24 of the 37 merges that touched
`src/` touched one of `cli.py`, `store.py`, `daemon.py`, `verbs.py`; 20 touched `cli.py`. Under
L337 (3), one task per shared file set, those tasks wait for each other. The split is for that:
smaller files, so that tasks stop sharing one. The diff is 25,000 lines meant to say nothing, so
nobody reviews it by reading: every move is made by a tool, and gates compare what the program
**is** before and after. {#why-body}

**The user, 2026-11-29: "the split work should reduce the bugs ongoing."** Measured on the
registry ([[#bugs]]), a move cannot do most of that, and this spec does not claim it:

- **Removed by the split's shape: 1 of the 70** open or recurring rows that name the four
  modules (bug-383, the two CLI copies under `-m`). No registry row is closed on the move alone
  except that one.
- **Held out from now on, by a check that can fail:** the structural classes of [[#checks]],
  nine of which have no guard today. They are surfaces that grow, not rows: 94 private names used
  across modules (76 fifteen days earlier), 11 imports that point up, `cli.py` 1,276 lines
  larger in the fifteen days a spec to split it sat approved.
- **Not touched: 69 of the 70 are logic.** A move with no behaviour change keeps every wrong
  branch. About 15 of them are the two classes plan-29 was written about (one site fixed and
  its sibling missed; a rule in the CLI that the verb or daemon route lacks). Those are 29.3's
  and 29.2's, and they land in the modules this task makes. R0 hands them their rows.

{#why-bugs}

## Measured {#baseline}

At `5ffd7826` (2026-11-29), static reads of the tree. Everything not listed is in
[[refmatrix/adr-0006-module-layout-and-layering#measured]] (at `baf932cf`); R0 re-measures all of
it at the base sha with [[plan-29-spec-census]]'s scripts.

| Measure | Value |
|---|---|
| over 3,000 lines | `cli.py` 16,488; `store.py` 9,257; `daemon.py` 7,603; `verbs.py` 3,976; `ingest.py` 3,307 (10% over) |
| nearest under | `telemetry.py` 2,941 (59 under, and growing); `instructions.py` 2,670; `ingest_gmd.py` 2,579 |
| private names used across `src` modules | 94 sites, 66 (module, name) pairs, 31 files (`private_census.py`) |
| imports that point up | engine → `cli`: 3 sites in 2 modules; engine → `verbs`: 8 sites in 5 modules |
| test patches on `refmatrix.cli` | 188 sites, 13 names; 157 on `_root` |
| merges touching `src/` since 2026-11-15 | 37; `cli.py` 20, `verbs.py` 13, `daemon.py` 10, `store.py` 8; any of the four 24 |
{#baseline-table}

### Four facts that decide the design {#baseline-facts}

1. **Tests patch the module, and the code reads the patch through that module's globals.** A
   moved command that bound `_root` by `from … import` would call the real one, silently. So one
   namespace is both what tests patch and what moved code reads. {#fact-patch}
2. **`cli.py` is run as a file.** The fork-safety re-exec passes `sys.argv`, whose first item
   after `-m` is the file path. As a package it runs `cli/__main__.py` as a script with
   `src/refmatrix/cli/` first on the import path, where a file named like a later import would
   shadow it. {#fact-argv}
3. **Derive passes are stamped by file content.** No stamp is compared with the union hash, so
   splitting `store.py` flips no pass. One changed byte in a `_DERIVE_PASS_MODULES` file flips
   its passes on every fleet store until 29.2's normalised hash ships: gate G12. {#fact-derive}
4. **Under `-m` the CLI is loaded twice today, and once as a package.** Commands run in
   `__main__`; `handoff`'s and `telemetry`'s import of `refmatrix.cli` loads a second copy with
   its own `_partition_override`. All four production spawn sites use `-m`. One copy afterwards
   is the single accepted behaviour change (plan-29 D24) and closes bug-383. Tests drive the
   CLI in-process, so the suite cannot see it. {#fact-identity}

## The bugs and the collisions: R0's two measurements {#bugs}

Both are run at the base sha before phase 0 and again at the final sha. The numbers below are a
first pass at `5ffd7826`, made to set the bands before R0 runs. {#bugs-lead}

### The registry census {#bugs-census}

Method: a row is counted for a module when its `File(s)` cell names it (the file name, not a
longer one such as `test_cli.py`); **not fixed** is any status that does not begin `fixed`,
`closed`, `remedied` or `duplicate`; **recurring** is `Seen` ≥ 2. Three rows have a cell count
that is not the header's (bug-081, bug-085, bug-088); they are read from the right until 29.1
repairs them. {#bugs-method}

| | rows | not fixed | recurring |
|---|---|---|---|
| registry | 366 | 139 | 35 |
| `cli.py` | 84 | 30 | 9 |
| `store.py` | 46 | 28 | 1 |
| `daemon.py` | 43 | 12 | 3 |
| `verbs.py` | 21 | 4 | 0 |
| any of the four | 159 | 64 | 12 |
{#bugs-by-module}

The **target set** is the 70 rows that name one of the four and are not fixed or recurring (64
+ 12, 6 in both). By `Family`: graph-consistency 22, daemon-concurrency 9, budget-latency 9,
silent-failure 8, retrieval-ranking 7, generated-config 5, memory-session 5, test-isolation 3,
other 2. {#bugs-target}

### The classes {#bugs-classes}

R0 reads each target row's root cause in full and gives it exactly one class. A row is
**structural** only when its cause is the module's shape and a check in [[#checks]] would have
failed on it. Anything else is logic, and logic rows are split three ways so that their owners
are named.

| Class | Rule | First pass | The split | Owner |
|---|---|---|---|---|
| **structural** | module state read across two copies; a private name used across families; an import that points up; one name defined twice in a family; a census blind to a moved file | 1: bug-383 | removes it, and a check holds it out | this task |
| logic: **sibling** | one rule at two or more sites, one of them fixed or one wrong | 8: bug-059, 100, 119, 120, 207, 260, 262, 316 | keeps it. For five of the eight both sites end in one member (the grep block, the replay module), so a reader covers 1,500 lines in place of 16,000; nothing checks it | 29.3 (one helper and a census per shape) |
| logic: **route** | a check or a shape the CLI has and the verb, the daemon op, the writer proxy or the in-process branch lacks | 7: bug-089, 136, 203, 226, 232, 235, 250 | keeps it. [[#r6]]'s logic-or-adapter column lists the `cli` helpers that decide something | 29.2 R5 (the writer `Protocol`), 29.3 slices b and f, 24.2a |
| logic: **other** | a wrong branch, a missing case, an unbounded wait, a missing write | 54 | keeps it | the row's own task (plan-31 for the 22 graph rows; bug-185 and plan-23 for the writer waits; plan-16 for the five grep rows) |
{#bugs-class-table}

- The summary holds one row per target row: id, class, the sentence of the root cause that
  decides it, and the owner (29.1's `scheduled → …` where it exists).
- **No logic row is closed, re-scoped or fixed by this task** ([[#out-of-scope]]). A move that
  makes a defect obvious logs it.
- **Bands, on the structural share of the target set** (first pass 1 of 70):
  - **5% or less:** as first measured. The release note and the POP row say that the split
    closes that many rows and that its effect on bugs is the checks; 29.3 ∥ 29.2 stay next.
  - **over 5%, up to 20%:** the same, and each structural row's `Guard` cell names its check
    before the row closes.
  - **over 20%:** the first pass was wrong by a factor of four. R0 stops before phase 1 and
    the lead reads the table.
- **A structural row closes only with its check green and its planted case shown failing.**

{#bugs-rules}

### The checks {#checks}

These are the split's contribution to fewer bugs. "Today" is `5ffd7826`. Every check has a
planted must-fail case in its own test file, and G10 re-plants it after each commit.

| Structural class | Check | Today | Planted must-fail | Size today |
|---|---|---|---|---|
| module state read across two copies | the one-copy probe in a child process ([[#ac-4]]); no member holds a `global` for a core name ([[#ac-3]]) | none | the package imported a second time under another name; a member with `global _partition_override` | bug-383; 4 `global` statements |
| an import that points up, L1 (anything → `cli`) | the import census, two entries keyed by module and names ([[#ac-13]]) | none | an engine module importing `refmatrix.cli`, at module level and inside a function; a third importer; a name the entry does not list | 3 sites |
| an import that points up, L2 (engine → `verbs`) | the same census, a shrink-only ratchet ([[#ac-18]]) | none | a count one higher; a sixth module | 8 sites |
| a private name used across families | the private-name census ([[#ac-6]]) | none | `from other import _x`; `other._x` through an alias; either inside a function | 94 sites, +18 in 15 days |
| one name defined twice in a family | the mixin census ([[#r5]] item 1); the family census ([[#ac-19]]) | none | a method in two mixins; a top-level name in a member and in the core | 0 (the class exists once there are members) |
| a patch that reaches nothing | the patch-surface census and one probe per patched name ([[#ac-3]]) | none | a member that binds a core name by `from … import`; a test that patches a re-export | 188 patch sites |
| a module that grows back | the size census with frozen exceptions ([[#ac-7]]) | none | a 3,001-line file; an excepted file one line larger | `cli.py` +1,276 lines in 15 days |
| a census blind to a moved file | G10: each census fails on its bypass planted in the **new** location ([[#ac-12]]) | each census has a bypass; one walk is blind already (`test_task21_1_agent_usage_report.py`, a non-recursive glob) | the bypass planted under the old file name only | 31 test files name the two files |
| a file whose name shadows an import in a spawned process | the naming census ([[#ac-4]]) | none | `cli/json.py` | 0 of 79 stems |
| a derive table naming a file that is not there | the derive-tables test ([[#ac-5]]) | none (a missing file is skipped silently) | one file removed from a tmp copy | 0 |
{#checks-table}

Not this task's: a line citation that rots. 29.5 publishes the symbol map ([[#r8]]); the census
that forbids a dead file citation is [[task-29.6-citation-and-pin-repoint]]'s. {#checks-not}

### The collisions {#velocity}

Method: every first-parent merge on `master` since 2026-11-15 (the lean reset, L165) whose diff
touches `cli.py` or `store.py`; each changed hunk is mapped to its top-level def at that merge, and the
def to its module by the symbol map. Two merges **share** when they touch one file. R0 reports
pairs that share before and after, and merges per module.

- **First pass** (20 `cli.py` merges since 2026-11-15, a static reading of the decorators, not
  the real click tree): all 190 pairs share `cli.py` today. With the 2026-11-14 map 114 still
  share a module (40% freed): `session_cmds` takes 12 of the 20. With `session_cmds` cut in
  four ([[#map-cli]]) 87 share (54% freed). The core is touched by 9 of the 20 in both.
- **Bands, on the share of pairs freed for `cli`:**
  - **50% or more:** the map stands.
  - **30% to 50%:** any member that takes more than a third of the merges is cut finer at a
    click-name seam, and the replay is run once more.
  - **under 30%, or the core touched by more than half:** stop before phase 1 and report: as
    mapped, the layout does not buy parallel work.
- `daemon.py` (10 merges) and `verbs.py` (13) are not split by default ([[#r7]]). Their counts
  go in their assessments, and the strict freeze sends new ops to sibling modules.
- **What can run in parallel afterwards** is stated in the summary as the list of queue rows
  whose specs name `cli.py` or `store.py`, each with the modules it would touch.

{#velocity-rules}

## The proposed map {#map}

R0 computes both maps from the base sha; [[#r7]]'s census and [[#velocity]]'s bands bind, not
these tables.

### `refmatrix/cli/` {#map-cli}

A callback goes to the module of its top-level click name. A helper goes with its only user; one
used by two or more members, by none, or named in the patch inventory stays in the core.

| Module | Top-level click names | Merges of 20 |
|---|---|---|
| `cli/__init__.py` (the core) | the `main` group, `cli_entry`, `_reexec_for_fork_safety`, `_root`, `_store`, `_DaemonWriter`, `console`, module state; imports the members last | 9 |
| `cli/__main__.py` | new: `from refmatrix.cli import cli_entry`, then `cli_entry()` | |
| `cli/memory_cmds.py` | `memory`, `taxonomy` | 7 |
| `cli/focus_cmds.py` | `focus` | 5 |
| `cli/state_cmds.py` | `save-state`, `recall-state`, `handoff` | 5 |
| `cli/scan_cmds.py` | `scan-prompt` | 4 |
| `cli/session_cmds.py` | `session`, `task`, `cctree` | 1 |
| `cli/grep_cmds.py` | `grep`, alone (16.5 rewrites it in one file) | 1 |
| `cli/catalog_cmds.py` | `partition`, `replica`, `derive`, `repair-index`, `compact`, `compact-log`, `rebuild`, `checkpoint`, `dump-log`, `merge-verb-aliases` | 2 |
| `cli/ingest_cmds.py` | `ingest`, `ingest-gmd`, `ingest-status`, `sync`, `reingest`, `tldr-warm`, `graphify-warm`, `init`, `import`, `export` | 3 |
| `cli/daemon_cmds.py` | `daemon`, `queue`, `watch`, `log`, `cli-log`, `telemetry`, `fingerprint` | 6 |
| `cli/hub_cmds.py` | `hub`, `bus`, `schedule`, `ui`, `projects`, `mcp`, `curator`, `refine` | 1 |
| `cli/query_cmds.py` | `query`, `describe`, `neighbors`, `top`, `co-occur`, `stats`, `info`, `list`, `run`, `save-query`, `primer`, `tools-primer`, `pagerank` | 0 |
| `cli/search_cmds.py` | `context`, `recall`, `locate` | 0 |
| `cli/graph_cmds.py` | `link`, `unlink`, `add`, `canon`, `concept`, `coref`, `pairs` | 0 |
| `cli/vectors_cmds.py` | `embed`, `search-dense` | 1 |
| `cli/removal_cmds.py` | `forget`, `untrack`, `vacuum`, `prune-noise`, `noise`, `unnoise`, `protect`, `unprotect`, `audit-same-as` | 1 |
| `cli/admin_cmds.py` | `install-hooks`, `upgrade`, `version`, `rules` | 6 |
| `cli/learn_cmds.py` | `learn` | 0 |
{#map-cli-table}

Changed from the 2026-11-14 map: `handoff` and `rules` are placed, `migrate-to-duckdb` is gone
(S1), and `session_cmds` is cut in four by change frequency. Largest member by def lines at
`5ffd7826`: `memory_cmds`, about 2,100. {#map-cli-notes}

### `store.py` and its concern modules {#map-store}

`Store` stays one class. The cut is by method, because the file's banners misplace its four
largest methods (plan-29 D21).

| Module | Holds |
|---|---|
| `store.py` (the core: catalog and slots) | everything before the class; `__init__`, `init`, `_connect`, `_active_slot_path`, the schema migrations, `with_partition`, `_ensure_partition`, `_read`, `close`, `transaction`, `_log_event(s)`, `rebuild_entities_indexes`, `repair_entity_links_index` |
| `store_entities.py` | upsert and resolve; `describe_entity`, `explain_entity`; flags; saved queries; stats; the coref sidecar and pair index |
| `store_links.py` | `link`, `unlink`, `bulk_link`, `link_many`, `deferred_links`, weights; evidence; the pending `rel:` references; `denotes` |
| `store_memory.py` | the memory layer; subjects; reinforcement; `_memory_compile_status`; the memory-block methods added since |
| `store_replay.py` | `dump_catalog_to_log`, `rebuild_index_from_log`, `apply_log_delta`, `_apply_event_body`, `_apply_one_event`, `_replay_concept` |
| `store_removal.py` | `purge_entity`, `purge_path`, `fold_concept_dups`, `_bulk_purge_ids`, `untrack_by_path`, `vacuum`, `prune_noise` |
| `store_rank.py` | `content_rank` and the BM25 statistics it reads |
| `store_derive.py` | tracked files and their stamps; `stamp_derive`, `derive_status`, `derive_history` |
| `store_fragments.py` | fragment load, flush and repair; `load_bitmap`, `save_bitmap`; linkage types |
| `store_partition.py` | `merge_partition`, `rename_partition`, `_merge_pending_refs`; canon |
| `store_vectors.py` | the Lance wrappers; pending embeddings |
{#map-store-table}

Eight methods added since `f3709d2` are placed by R0 (`add_memory_checked`, the four
`_memory_block_*` and `_purge_memory_blocks`, `purge_orphan_gmd_blocks`,
`_orphan_gmd_block_rows`, `_unread_fragment_dirs`). `apply_log_delta` and `_apply_event_body`
have no caller in `src/` and are 16.6's to delete (post-mod); they move verbatim.
{#map-store-notes}

## Requirements {#requirements}

| R | Requirement | Accepted by | Mutations |
|---|---|---|---|
| [[#r0]] | re-measure; the inventories; the bug classes and the collision replay | AC-10, AC-20, AC-21 | 23, 24 |
| [[#r1]] | ADR 0006 is the design | every census below | |
| [[#r2]] | the `cli` package: one namespace, the core read late | AC-3, AC-4, AC-19 | 1-6, 17, 20 |
| [[#r2b]] | imports point down: L1 with two exceptions, L2 as a ratchet, one move | AC-13, AC-18 | 14, 19 |
| [[#r3]] | every move is made by a tool | AC-1 (G8) | 7, 16 |
| [[#r4]] | one group per commit, behind the gates | AC-1, AC-2, AC-12 | 12, 13, 18 |
| [[#r5]] | `Store` filed by concern as method-only mixins | AC-5, AC-16 | 8, 9 |
| [[#r6]] | no private name crosses a family, except where declared | AC-6 | 10 |
| [[#r7]] | the 3,000-line ceiling, its frozen exceptions, the op family | AC-7, AC-22 | 11, 21, 22 |
| [[#r8]] | the symbol map and the citation tool; the pass is 29.6's | AC-8, AC-11 | 15 |
| [[#r9]] | the window, the store event, the release | AC-9, AC-15, AC-17 | |
| [[#r10]] | docs | AC-10, AC-14 | |
{#requirements-table}

### R0: re-measure, inventory, classify {#r0}

At the base sha. Item numbers are kept from the first spec, because the criteria cite them.

| # | Inventory | Decides |
|---|---|---|
| 1 | every count in [[#baseline]] and both maps | the summary's before column |
| 2 | **patch inventory:** every attribute of `refmatrix.cli` and `refmatrix.store` a test sets or patches, string targets included | what stays in the core ([[#r2]]) |
| 3 | **read inventory:** every name a test or `src` module reads through the two modules | the re-export block |
| 4 | **source readers:** every test that opens the two files by path, reads `__file__` or source, walks `src/refmatrix` without recursion, or keys an allow list on `cli:` / `store:` | the only test files a move commit may edit ([[#r4]]) |
| 5 | **argv and module identity:** the per-copy state under `-m`; every outcome that differs between `rmx <cmd>` and `python -m refmatrix.cli <cmd>`, with the spawn site that can reach it; every reader of `sys.argv[0]` and every text match on a command line (`discovery.pid_is_rmx`, `launchctl._rmx_path`, the sandbox's spawn parser, `ps` asserts); the naming census on the base tree | stop and raise if a production spawn site relies on a two-copy outcome; bug-383's closing evidence |
| 6 | every place a module is named as a file (`_DERIVE_CODE_MODULES`, `_DERIVE_PASS_MODULES`, package data, hook generators, `eval/`, `scripts/`, `docs/`) | the edits a rename needs |
| 7 | line citations in not-completed specs | 29.6's input |
| 8 | stamps whose pass name is not a key of `_DERIVE_PASS_MODULES`, per fleet store, read-only by the lead; whether a pass of that name still runs. Expected zero | whether [[#r9-restamp]] exists |
| 9 | code an approved spec deletes that is still present, with its owner | moved verbatim, or deleted first by its owner |
| 10 | (deleted: the `legs_ms` prerequisite went post-mod, L128) | |
| 11 | pins other specs hold: non-recursive walks, qualified names, checks keyed on the two files | 29.6's input |
| 12 | learned and protected rows keyed on the two paths, per live store, read-only by the lead, the query written out | [[#r9-store-event]] |
| 13 | (done: `.venv-eval` is on duckdb 1.5.3) | |
| 14 | the derive digest's golden, recorded on the `pre-split-29.5` tree ([[#r5-digest]]) | gate G11 |
| 15 | **the bug classes** ([[#bugs-classes]]) | the release note's claim; which rows close |
| 16 | **the collision replay** ([[#velocity]]) | the `cli` map |
| 17 | every census, generator or test that finds daemon ops by reading `daemon.py`'s source | [[#r7]]'s op family |
{#r0-table}

### R1: ADR 0006 is the design {#r1}

Nothing in this spec restates a rule the ADR holds. Where each is built:

| ADR 0006 | Built by |
|---|---|
| a file-size split, not a decomposition; mixins hold methods only ([[refmatrix/adr-0006-module-layout-and-layering#composition-guards]]) | [[#r5]] |
| **no lock is added or moved.** `Store` has none; `daemon._store_lock` at the op layer stays the only one ([[refmatrix/adr-0006-module-layout-and-layering#store-one-lock]]). The first spec's "one lock" was wrong | [[#r5]] item 1: a mixin has no `__init__` and no state, so none can bring a lock |
| three layers, imports point down; L1, L2, the census ([[refmatrix/adr-0006-module-layout-and-layering#census]]). The first spec's `cli` → `verbs` → engine did not hold: 8 engine sites import `verbs` | [[#r2b]] |
| one copy of the CLI under `-m` ([[refmatrix/adr-0006-module-layout-and-layering#one-copy]]) | [[#r2]] item 5, R0 item 5, [[#ac-4]] |
| the package rule: a core read late by attribute; what `_name` means ([[refmatrix/adr-0006-module-layout-and-layering#late-core-list]]) | [[#r2]], [[#r5]], [[#r6]] |
| the ceiling and its frozen exceptions ([[refmatrix/adr-0006-module-layout-and-layering#ceiling]]) | [[#r7]] |
{#r1-table}

### R2: the shape of `refmatrix/cli/` {#r2}

The six rules are the ADR's ([[refmatrix/adr-0006-module-layout-and-layering#late-core-list]]).
The build adds:

1. `_cli.<name>` covers every def, constant and piece of state in the core and every imported
   module the patch inventory names (`cli.time`). For other imports the member repeats the
   core's own import statement. This is the one textual change a move makes.
2. A patched name does not move, even with one user (four helpers at `f3709d2`:
   `_grep_stdin_addendum`, `_memory_intent`, `_memory_daemon_call`, `_global_recall_rows`).
3. A group and all its subcommands are in one member. A callback that invokes another member's
   callback (`queue_clear` → `sync`; `_reingest_embed` → `embed_cmd`; `reingest` →
   `session_ingest_cmd`) writes `_cli.<name>`, and the name joins the re-export block.
4. The substitution applies to **free** names only. A parameter or local named like a core def
   (`rebuild`, `partition`, `top`; 48 defs at `f3709d2`) is never rewritten.
5. `cli/__main__.py` imports by absolute name, so it also runs as a script after the re-exec,
   which is not changed. `refmatrix.cli:cli_entry` is unchanged.
6. **One definition per name in a family** (new): a top-level name is defined in exactly one
   file of the package, so a re-export never picks between two.

{#r2-list}

### R2b: imports point down {#r2b}

Whether a function can move down **now** is decided by what its **body** reads: one that reads a
name tests patch on `refmatrix.cli` stays where those patches land (L105).

| Engine function | Takes from `cli` | Its body reads (patched names in bold) | Here |
|---|---|---|---|
| `handoff` (the subject filing) | `_subject_upsert`, `_subject_link` | **`_root`**, **`_store`**, **`_memory_daemon_call`**, **`_resolve_partition`** | stays in the core; declared |
| `handoff` (the bridge call) | `_sync_memory_dir` | **`_resolve_partition`**, **`_memory_partition_default`**, **`_partition_override`**, **`_root`** | stays in the core; declared |
| `telemetry._command_groups` | `main` | `main.commands`; no test reaches it through a patch | stays; declared (the fix changes how the report is built, L107) |
| (26.5 needs it from the engine) | `_root_from_projects_slug` | no `cli` name | **moves down** in phase 0b, with bug-125 unchanged in it |
{#r2b-table}

1. **The three `handoff` names and `telemetry`'s read are not moved by this task.**
   {#r2b-stay}
2. **L1's census** (`tests/test_import_layering_census.py`) has exactly two entries, one per
   importing module (`handoff`, `telemetry`), each recording the names taken and an owner. It
   finds sites by symbol, not by line (Q124 (4)), and fails on: a third importing module; a
   name the entry does not list; an owner that does not resolve; an entry that matches no
   import. Owner of both: [[task-29.3-converge-shapes#slice-h]], which takes the list to empty.
3. **L2 is a ratchet in the same census** (Q124 (1)): `graphread` 1, `handoff` 1, `recall` 1,
   `search` 3, `telemetry` 2. A count may fall and may not rise; no module joins. This task
   moves none of them. Their owner is a new 29.3 slice beside slice h ([[#open-questions]] 4).
4. **`_root_from_projects_slug` moves down** in one ordinary commit, RED first (an engine module
   imports it without importing `refmatrix.cli`). Its home is not a pass module. `cli` keeps the
   name bound to the same object.

{#r2b-list}

### R3: every move is made by a tool {#r3}

`tools/split_module.py` reads a map file and writes the result. "Mechanical" means exactly: the
tool produced it.

- A def's lines, with the comments directly above, move verbatim; then [[#r2]]'s substitutions
  are applied from the syntax tree, and nothing else. A `Store` method moves into a mixin body
  and reads `store.py`'s module-level names as `_st.<name>`.
- **Scope analysis is the riskiest part.** The tool's tests cover a parameter, a local, an
  enclosing local and a comprehension variable that shadow a core name (not rewritten), and the
  same four free (rewritten). `tools/verify_split.py` checks every move without that logic, from
  the compiler's `symtable`.
- `--check <parent>` replays a commit and compares `src/` byte for byte; a hand edit fails it.
- The tool refuses, naming the def: a `global` or a free name it cannot resolve, a target over
  the ceiling, a name already defined in the family.

{#r3-list}

### R4: one group per commit, behind the gates {#r4}

| Phase | Commits |
|---|---|
| 0 | the tool and its tests; the gates and goldens, generated at the base sha; R0 |
| 0b | [[#r2b]]: the census with L1's two entries and L2's ratchet; `_root_from_projects_slug` |
| 1 | `git mv cli.py cli/__init__.py` with `cli/__main__.py`; then one commit per member, smallest first |
| 2 | one commit per concern module, smallest first; each adds its file to `_DERIVE_CODE_MODULES` |
| 3 | [[#r6]], one commit per target module |
{#r4-phases}

**The baseline** is POP row 4's clean run ([[task-t0-suite-trust-sweep#r7-4]]): its sha, its run
directory, compared by (node id, phase, E line). If `git diff --stat <that sha> <base> -- src
tests scripts` is empty it is G5's first run; otherwise that run is repeated at the base. A
phase does not start on a suite that is not clean. From phase 0 to the rename commit, clean
allows exactly one test that is not a pass: the one-copy probe, `xfail(strict=True)`.
{#r4-baseline}

| Gate | Compared, parent against commit | Must be |
|---|---|---|
| G1 the click tree | a sorted structural dump of `refmatrix.cli.main`: every command path, its help, flags, callback name and every parameter (`tools/dump_click_tree.py`; types by qualified name, never `repr`) | byte-identical |
| G2 help text | `--help` of every path at a fixed width; `rmx tools-primer` | byte-identical |
| G3 generated docs | `scripts/gen-cli-tree.py --check` | exit 0 |
| G4 the surfaces | for `refmatrix.cli` and `refmatrix.store`: every inventoried name still resolves; every name that left is in the map and resolves there; the names that appeared are exactly the expected ones | all three |
| G5 the suite | **four full suites** on `rmxtest7` through the full-suite runner mode (`LANE_GROUP=FULL`, `LANE_RUNNER=ptest`, which keeps `outcomes.jsonl`): at the base, after the rename commit, after phase 1, after phase 2 (Q106 = a). Then `--compare` and `--compare --outcomes` | failures equal by (node id, phase, E line); every node id has the same outcome. One exception, at the rename commit: `--expect '<the probe's node id>:call:xfailed->passed'` |
| G5v the verify set | every other commit: this task's tests, every test file that imports a changed module, the nine repo guards | green, same E lines as the last G5 run |
| G6 the dev tree | `scripts/ptest.sh --merge-gate` on the merged dev tree, the watcher out ([[#r9-store-event]]) | passes |
| G7 parity and censuses | verb parity, the catalog-opener census, the generated-docs tests, this task's censuses | green, same counts |
| G8 the tool | `--check <parent>` and `tools/verify_split.py <parent>` | both exit 0 |
| G9 size | [[#r7]]'s census | green |
| G10 the censuses still see | each census in the source-reader inventory fails on its bypass planted in the new location; its allow list names no dead site | every census fails on its bypass |
| G11 derived state | `scripts/derive-digest.py check` against R0's golden, after phase 1 and every phase-2 commit | four legs equal; exit 2 is red |
| G12 pass modules | `git hash-object` of every file in `_DERIVE_PASS_MODULES`, every commit of every phase | byte-identical |
{#r4-gates}

- A G5 failure at a phase boundary is found by bisect over that phase's commits.
- **The one-copy probe** is a strict xfail from phase 0. The rename commit deletes its marker,
  the one test edit outside the source-reader rule, and `--check` allows exactly that hunk.
  {#r4-probe}
- **Tests do not change in a move commit**, except source-reader files, and there only a path
  literal, a `module:qualname` key or a glob made recursive. Any other edit means the move
  changed behaviour.
- **A red gate stops the phase.** The tool is fixed with a test and the commit regenerated; no
  commit is amended by hand.
- **A census keyed on a file name passes when the file is gone.** G10 is why it cannot here.
  {#r4-reproof}
- Commits are made in a littlebig clone; the dev tree sees one merge per phase, after the tag
  `pre-split-29.5`.

{#r4-rules}

### R5: `store.py` by concern {#r5}

1. `class Store(<the ten mixins>)` in `store.py`. The mixin rules are the ADR's
   ([[refmatrix/adr-0006-module-layout-and-layering#composition-guards]]); a census takes the
   mixin set from `Store`'s bases at run time and checks them. `Store.__mro__` is fixed here.
   29.2's `TYPE_CHECKING`-only host is accepted as a mixin's base.
2. Every name importable from `refmatrix.store` still resolves there (G4). Mixin modules read
   its module-level names as `_st.<name>` (`time` and the derive tables included).
3. `_DERIVE_CODE_MODULES` gains each new file in its own commit; `_DERIVE_PASS_MODULES` is not
   changed. A new test fails by name when a file either table names is missing. The printed
   `code_hash` changes and nothing compares against it.
4. `__qualname__` changes for moved methods; the catalog-opener census is re-keyed in the commit
   that moves the method.
5. **The derived state is shown not to have moved.** `scripts/derive-digest.py`, its corpora and
   `tests/test_derive_digest_unchanged.py` are built in phase 0 to
   [[task-29.2-mypy-gate#derive-digest]]: four legs, a throwaway store, never a live one;
   `check` exits 0 equal, 1 a leg differs, 2 could not compare; `record` refuses when a pass
   left no stamp. 29.3's slice K re-records on the tree this task leaves and requires equality
   ([[task-29.3-converge-shapes#k-r6]]). {#r5-digest}

{#r5-list}

### R6: private names used across modules {#r6}

Every `src` → `src` use of another family's `_name` is listed and ends as **public** (the
underscore goes, with a docstring naming its users; `ch-test-engineer` re-points tests first, as
the RED), **moved** (its body reads no patched name), **removed**, or **declared** with an owner
that resolves. At `5ffd7826`: 94 sites, 66 pairs, 31 files. Nine sites added since `f3709d2`
touch the instruction modules (`instructions`, `composite`, `telemetry`, `verbs`), so phase 3
edits them. For a `cli` helper the table has one more column, **logic or adapter**: that column
is the inventory for moving logic down (24.2a) and for the route class of [[#bugs-classes]].
{#r6-body}

- **A row that touches a derive-pass module is resolved without editing that module, or it is
  declared** ([[#fact-derive]]). The rows at `f3709d2`, unchanged at `f39f0742`; R0 recounts:

  | Pass module | As | Sites | Names | Owner |
  |---|---|---|---|---|
  | `ingest.py` | target | 9 | `_bulk_add_concepts` ×3; `_ingest_adr_semantics`, `_ingest_markdown_semantics`, `_ingest_pseudo_semantics`, `_ingest_tldr`, `_is_adr_file`, `_build_python_semantic_record` | `#c-pass-rows` |
  | `ingest_gmd.py` | target | 1 | `_existing_hash_for` | `#c-pass-rows` |
  | `pagerank.py` | target | 3 | `_OPERATIONAL_RE` | `#c-pass-rows` |
  | `pagerank.py` | user | 2 | takes `store._CONCEPT_SHIFT`, `store._ENTITY_MASK` | `#c-pass-rows` |
  | `ingest.py` | user | 1 | takes `store._concept_variants` | `#c-pass-rows` |
  | `consolidate.py` | target | 2 | `_OPERATIONAL_RE`, `_memory_rows` | `#c-pass-rows-held` |
  | `consolidate.py` | user | 4 | takes `scan._PROMPT_STOPWORDS`, `scan._token_shape_score`, `store._CONCEPT_SHIFT`, `store._ENTITY_MASK` | `#c-pass-rows-held` |
  {#r6-pass-rows}

  Sixteen sites are [[task-29.3-converge-shapes#c-pass-rows]]'s and ship in deploy B of 29.2
  R7's release (plan-29 D27); the six on `consolidate.py` are held
  ([[task-29.3-converge-shapes#c-pass-rows-held]], L110). For the seven "user" rows this task
  adds the public name beside the private one in `store.py` and `scan.py`, where the private
  name is not patched, and moves the users that are not pass modules.
- The census walks `src/` recursively and fails on a use outside its allow list, an owner that
  does not resolve, and an entry that matches no use. Tests → `src` uses (761) are counted only.

{#r6-list}

### This task's censuses {#censuses}

29.3's slice K moves each census that walks `src/refmatrix` with `ast` onto one kit
([[task-29.3-converge-shapes#k-r7]]), keeping its allow list and bypass.

| Census | Test file | Onto the kit |
|---|---|---|
| import layering, L1 and L2 ([[#ac-13]], [[#ac-18]]) | `tests/test_import_layering_census.py` | yes, with both entries, the ratchet and the owner check |
| private names ([[#ac-6]]) | `tests/test_private_cross_module_census.py` | yes |
| patch surface and one definition per family ([[#ac-3]], [[#ac-19]]) | `tests/test_cli_patch_surface.py` | yes |
| mixins and derive tables ([[#ac-5]]) | `tests/test_derive_tables_name_real_files.py` | no (run-time introspection) |
| module names ([[#ac-4]]) | `tests/test_cli_entry_points.py` | no |
| module size and the op family ([[#ac-7]], [[#ac-22]]) | `tests/test_module_size_census.py` | no |
{#censuses-table}

### R7: the size ceiling {#r7}

`tests/test_module_size_census.py`: no `src/refmatrix/**/*.py` is over 3,000 lines, except rows
in `tools/module_size_exceptions.json` (file, lines when listed, date, reason, the assessment,
an owner that resolves).

1. No module the split produces is over the ceiling or holds an exception.
2. **Any other module over the ceiling at the census's base is assessed** by the ADR's six
   criteria ([[refmatrix/adr-0006-module-layout-and-layering#ceiling-criteria-list]]), on the
   tree the split leaves: today `daemon.py`, `verbs.py`, `ingest.py` (fails criterion 6), and
   `telemetry.py` if it has crossed. Each assessment records the seam, the patch surface, the
   approved specs that add to the module, and its merge count from [[#velocity]]. {#r7-assessed}
3. **The freeze is strict** (Q124 (2)): an excepted file may not grow past its listed size, a
   listed size rises only by a ruling, and a new file gets no exception.
4. **The op family.** `daemon.OPS` is a module-level dict, so a new op can live in
   `daemon_ops_<area>.py`, imported last by `daemon.py`. This task creates no such module. It
   makes every reader R0 item 17 lists find ops through `daemon.OPS` or `daemon*.py`, each
   proven on a planted sibling op.
5. **If `verbs.py` passes, a phase 2b splits it by [[#r2]] with the names changed** (`_vb`,
   `verbs_<area>.py`, registration by import; verb parity is the surface gate; `mcp.py` is not
   edited). If R0 shows something those rules do not cover, it gets its row. {#r7-verbs}

{#r7-list}

### R8: the symbol map, the citation tool, and the hand-off to 29.6 {#r8}

1. **The map:** `docs/architecture/module-split-map.md` (generated), the summary's table and
   `tools/split_maps/symbol_map.json`, one row per moved def and `Store` method. 29.2 and 29.3
   derive their module lists from it.
2. **The tool:** `tools/repoint_citations.py` rewrites `cli.py:NNNN` as `module.py::symbol`,
   resolved at the oldest commit that added the exact token (`git log -G` with a digit boundary;
   not the spec's last change, not `git blame`). What it cannot place is listed, never guessed;
   pins are listed, not rewritten. [[#ac-8]] holds the fixtures. It is run dry on the merged
   tree.
3. **29.6 owns the pass** ([[task-29.6-citation-and-pin-repoint]]). Until then citations, pins
   and the instruction units' path globs name a file that is not there; the announcement says
   so. History is not rewritten.

{#r8-list}

### R9: the window {#r9}

1. **Alone.** No unmerged branch and no `/Volumes/littlebig/refmatrix-*` clone (a one-level
   listing) edits `src/refmatrix/` while a phase runs. A branch whose diff from `master` touches
   one of the four modules is merged first or declared dead in the announcement (dead at
   `5ffd7826`: `feat/intuition-lance`, `bsd-264r1-mergesim`).
2. **Merges first:** POP row 4's clean run; 31.1 R1-R5 (in flight on `cli.py` and `daemon.py`);
   bug-384.
3. **Waits for this task's release** (the user, 2026-11-29): 31.6, bug-185, I1.g's GREEN and
   the rest of the instruction chain; then 29.2, 29.3 and 29.6 by plan-29's order. Spec, doc and
   measurement work continues ([[plan-of-plans#groups]]).
4. **The lead announces** the window in `handoff.md` and on the bus; every session on the dev
   tree reconnects `/mcp` after each phase's merge.
5. **Each phase's merge is a user-gated store event** ([[#r9-store-event]]).
6. **Released alone, with its own go:** it changes the store on disk, so the standing go for
   plan-29 releases does not cover it. The deploy note carries R0 item 8's answer, that
   `~/refmatrix/src/refmatrix/cli.py` is absent after the fast-forward, and the smoke checks
   (`rmx version -v`, `python -m refmatrix.cli version`, a daemon restart, an MCP reconnect).
   Nothing here may make `rmx install-hooks --check` report drift.

{#r9-list}

#### The store event {#r9-store-event}

Phase 1 deletes `cli.py` from a watched tree; phase 2 rewrites `store.py`. The daemon purges the
learned and protected rows keyed on those paths (bug-107, open). **plan-29 D23 = (a), the
user's, L115: export, count, record the loss**
([[measurement-learned-rows-cli-store-2026-11-14]]). All steps are the lead's.

1. **Count** (R0 item 12's query), per store and per path.
2. **Back up**, then **export** the rows in full from the **backup's** catalog, opened
   read-only; the export's row count equals the count.
3. **Take the watcher out**, then `git merge --no-commit`, then **G6**. Red: `git merge
   --abort`, and the store saw nothing. Green: the merge commit, whose sync is the store event.
4. **Restore the watcher, wait for the sync** (no job, an empty queue, read twice a minute
   apart), **then count again**. Both counts, the backup and the export path go in the summary.

{#r9-store-event-steps}

#### Stamps under an unmapped pass name (only if R0 item 8 counts any) {#r9-restamp}

With a count of zero, which is expected, this and [[#ac-17]] do not apply. Otherwise the task
stops before phase 2 merges and reports. No stamp is written through `stamp_derive`; the lead
chooses a user-gated re-derive of those passes or a release note that names them.
{#r9-restamp-steps}

### R10: docs {#r10}

`docs/ARCHITECTURE.md`, `docs/SYSTEM.md`, `.claude/PROJECT_PROFILE.md#layout`, `CLAUDE.md`,
`docs/INDEX.md`, `docs/architecture/ARCHITECTURE_INDEX.md`, as each stands at the merge, with no
new prose rule (I1.h and I1.f own those files' shape). The two instruction files' diff is quoted
in the summary. {#r10-body}

## Acceptance criteria {#acceptance}

AC-1 to AC-17 are carried over word for word from the first spec (L244, Q77). Where
[[#ac-amendments]] names one, the table binds. AC-18 to AC-22 are new.

- **AC-1: the gates can fail.** Before any move, each gate is run against a deliberate break
  made by hand on a scratch branch, and fails, naming it:
  - G1: one option's default changed; one command's help text changed; one hidden flag flipped;
    and, the other way round, two dumps of an unchanged tree from two processes are identical;
  - G2: a command registered under a second name;
  - G4: a name in the read inventory not re-exported; a moved name missing from the map; an
    attribute that appeared and is not on the expected list;
  - G5: one test made to fail with a different E line than at the parent;
  - G8: one moved function edited by hand (a renamed local variable);
  - G9: a file of 3,001 lines;
  - G10: a census whose bypass is planted in the old file name only (it must not count as seen).
  The scratch runs are logged. A gate that has only ever been run on an identical tree has not
  been shown to check anything ([[feedback_clean_corpus_hides_a_dead_gate]]). {#ac-1}
- **AC-2: every move commit passes G1-G5 and G7-G12** (G11 from phase 1's last commit on; G12
  on every commit of every phase, 0b and 3 included), and the summary has one row per commit:
  sha, the module moved, lines moved, each gate's result, and the two suite run names. G5's
  two runs for a commit are the commit and its parent, at the same shard count. {#ac-2}
- **AC-3: the patch still lands.** `tests/test_cli_patch_surface.py`:
  - for every name in the patch inventory: patching it on `refmatrix.cli` changes what a moved
    command sees (one generated probe per name: patch, invoke a command known to use it, assert
    the patched object was called);
  - **census, must-fail:** a synthetic command module that binds a core name with
    `from refmatrix.cli import _root` fails; one with `global _partition_override` fails;
  - **census, must-fail:** a synthetic test that patches a `refmatrix.cli` attribute that is a
    re-export (so the patch would reach nothing) fails, naming it;
  - the same three for `refmatrix.store` and the mixin modules.
  {#ac-3}
- **AC-4: the entry points work as processes.** In a child process:
  - `python -m refmatrix.cli version` exits 0 and reports this checkout; with
    `OBJC_DISABLE_INITIALIZE_FORK_SAFETY` unset it re-execs and still exits 0;
  - after the re-exec no module in `sys.modules` was loaded as a top-level name from
    `src/refmatrix/cli/`;
  - **one copy:** under `python -m refmatrix.cli`, a probe command sets module state the way
    `memory -p` does and then triggers the lazy import `handoff` makes; the lazily imported
    `refmatrix.cli` is the module the command ran in, and it sees that state. At base there are
    two copies ([[#fact-identity]]), so this test cannot pass there. It is committed in **phase
    0, marked `xfail(strict=True)`** with the reason "two copies of the CLI under -m until the
    package rename (task 29.5)". Its failing run at base is recorded first, without the marker,
    on a scratch branch. **The rename commit removes the marker**, and from that commit on the
    test passes as an ordinary test ([[#r4-probe]]);
  - the `rmx` console script resolves `refmatrix.cli:cli_entry`.

  The naming census fails on a synthetic `cli/json.py`. `tests/test_fork_safety_reexec.py` is
  unchanged and green. {#ac-4}
- **AC-5: the derive tables name real files.** The new test fails, by name, when a table entry
  is missing on disk (must-fail: a tmp copy with one file removed). Every module that
  **defines a `Store` mixin** is in `_DERIVE_CODE_MODULES`, and a second test fails when a
  module defines one and the tuple does not name it. The rule is keyed on the mixin, not on the
  file name: a `store_*.py` that holds only a `Protocol` or type declarations (29.2's leaf
  module) is not a derive module and is not required in the tuple. {#ac-5}
- **AC-6: no private name crosses a module, except where it is declared.** The census passes on
  the tree with an allow list that holds exactly [[#r6]]'s declared rows, each naming an owner
  that resolves: the three `handoff` names ([[task-29.3-converge-shapes#slice-h]]), the 16
  pass-module rows that ship in deploy B ([[task-29.3-converge-shapes#c-pass-rows]]), and the 6
  `consolidate.py` rows that are held ([[task-29.3-converge-shapes#c-pass-rows-held]]).
  It fails on: a synthetic module that imports `_x` from another `refmatrix` module; one that
  reads `other._x` through an alias; one that does it inside a function (a lazy import); an
  allow-list entry whose owner does not resolve; an entry that matches no use. It passes on
  `cli/x_cmds.py` reading `_cli._root`. The summary's table has one outcome for each of the
  rows R0 listed, and the count of each outcome. {#ac-6}
- **AC-7: no module produced by the split is over 3,000 lines.** The size census is green;
  `cli/*` and `store*.py` hold no exception; it fails on a 3,001-line file under `cli/` and on
  an excepted file that grew by one line. For `daemon.py`, `verbs.py` and `ingest.py`: the
  written assessment ([[#r7-assessed]]) is in the summary with each of the six criteria
  answered. **Every module named in `_DERIVE_PASS_MODULES` is byte-identical at the task's base
  sha and at its final sha** (the raw bytes: that is the hash scheme in force until 29.2 R7),
  and at every commit between (gate G12); and the table itself names the same files. The
  check is `git hash-object` per file, and it fails on a planted one-character edit to
  `pagerank.py`. Each of the three is under the
  ceiling or has an exception row with an owner task that exists. {#ac-7}
- **AC-8: the citation tool is ready, its dry run is recorded, and 29.6 exists to use it.** On a
  fixture repository the tool:
  - rewrites a line cite to the right symbol when the def moved;
  - **resolves at the commit that first wrote the citation:** a spec written at commit A cites
    `mod.py:10`, where line 10 held `def f` at A; the spec is edited at commit B on a
    **different** line, by which time line 10 holds `def g`; at `HEAD` it holds `def h`. The
    tool writes `::f`. Resolving at the spec's last-change sha would write `::g`, and at `HEAD`
    `::h`; both are wrong, and the fixture fails on either;
  - **follows a reflow:** at commit C the paragraph is re-wrapped so that the `mod.py:10` token
    sits on a different line of the spec, unchanged. The tool still writes `::f`. A tool that
    uses `git blame` on the line would resolve at C and write `::g`;
  - **does not confuse a token with a longer one:** the spec also cites `mod.py:100`, added at a
    later commit D, where line 100 holds `def k` and line 10 holds `def g`. `mod.py:10` is still
    resolved at A (`::f`), and `mod.py:100` at D (`::k`). A substring search (`-S'mod.py:10'`)
    would also hit D;
  - lists as unresolved a citation whose sentence names `f` while the resolved def is `g`;
  - lists as unresolved a token that was added at two commits where line 10 held different
    defs;
  - lists a module-level line as unresolved without guessing;
  - lists a qualified-name pin and a non-recursive glob as pins.

  The dry run over `workflow/plans/` is in the summary: per spec, resolved, unresolved, pins.
  No spec is rewritten by this task: the pass is [[task-29.6-citation-and-pin-repoint]], whose
  spec exists and names this dry run as its input. {#ac-8}
- **AC-9: the window was real.** The summary quotes the pre-phase checks of [[#r9]] item 1 with
  their output, the announcement, and the close. {#ac-9}
- **AC-15: the store event is on the record, and nothing was lost unseen.** For each phase's
  merge the summary holds: the count query; the learned and protected row counts per store and
  per path **before** and **after** (the after-count taken once the post-commit sync has
  finished, with the daemon's status line that shows it); the backup path and that `rows-on-cli-and-store.jsonl`
  holds as many rows as the before-count; plan-29 D23's answer, dated, **before** the merge
  commit's time; that the watcher was out during G6 (the daemon's own status line); and either
  "re-keyed: after = before" or "lost as recorded: N rows, listed in the export". A phase whose
  record lacks any of these is not merged. {#ac-15}
- **AC-16: the derived state did not move.** The derive digest's golden was committed by
  `ch-test-engineer` on the `pre-split-29.5` tree, before any move commit ([[#r5-digest]]). Its
  four legs equal the golden after phase 1's last commit and after every phase-2 commit (gate
  G11), and the summary gives each leg's digest at R0 and at the final sha. The check is shown
  able to fail as 29.2's section specifies: the changed corpus (`--corpus`) differs from the
  golden leg by leg, with exit 1 and the leg named; a corpus derived with one pass left out
  gives exit 2, and `record` on it leaves the golden untouched. {#ac-16}
- **AC-17 (only if R0 item 8's count is not zero): unmapped-pass stamps are on the record.** The
  summary holds R0 item 8's query and count per store. With a count of zero it says so and this
  AC is closed by that line. With a non-zero count it holds: the stores, pass names and counts
  as reported to the lead; the lead's choice of [[#r9-restamp]] step 4, announced and dated
  before the release; and that no stamp was written through `stamp_derive`. {#ac-17}
- **AC-10: before and after.** The [[#baseline]] tables, re-measured at the final sha, are in
  the summary beside R0's. `./scripts/lint-gmd.sh` exits 0. {#ac-10}
- **AC-11: the symbol map is published, and three names do not move.** {#ac-11}
  - The summary carries a table **symbol → old module → new module** for every moved top-level
    class and function (and every moved `Store` method). `docs/architecture/module-split-map.md`
    and `tools/split_maps/symbol_map.json` hold the same rows, and a test compares the three
    counts with the tool's.
  - `refmatrix.store.Store`, `refmatrix.query.QueryEngine` and `refmatrix.cli:cli_entry` stay
    importable under exactly those names, and a test imports each in a child process.
  - This is the AC that [[task-29.2-mypy-gate]] (its `#needs-295`) and
    [[task-29.3-converge-shapes]] cite: 29.2 derives its strict module set from the map (every
    module that now holds a symbol that lived in `verbs.py`, `query.py`, `store.py`, `handoff.py`
    or `mcp.py` at `f3709d2`), and 29.3 its memory-path module list and its `module:qualname`
    allow lists.
- **AC-12: every census still sees.** For each census in the source-reader inventory, the
  summary has a row: where its synthetic bypass was planted after the split, and the failing
  line it produced. The catalog-opener census in `tests/test_bug212_r4_red.py` is re-keyed by
  this task (`cli:_store_rw`, `cli:compact` and its `store:Store.<method>` entries get their new
  module names and nothing else), and its own "allow list names no dead site" test is green.
  29.3 relies on that test and does not re-key it. The non-recursive glob in
  `test_task21_1_agent_usage_report.py` is made recursive and shown to see a file under
  `cli/`. {#ac-12}
- **AC-13: the engine does not import the adapter, except where it is declared.** The layering
  census:
  - passes on the tree with its two-entry allow list ([[#r2b]]);
  - fails on a synthetic engine module that imports `refmatrix.cli` at module level, and on one
    that does it inside a function;
  - fails on an allow-list entry whose owner task id does not resolve, and on an entry that
    matches no import in the tree;
  - **the exceptions keep the patches:** for each patched name in [[#r2b-table]], a probe patches
    it on `refmatrix.cli`, drives the handoff path that reaches the helper, and asserts the
    patched object was called. These probes pass at base and after every phase; they are what
    would have gone silent had the helpers moved.
  {#ac-13}
- **AC-14: no hook drift.** `rmx install-hooks --check` semantics are unchanged: the generated
  hook config at the final sha equals the one at the base sha, byte for byte (the generator is
  run at both). {#ac-14}
- **AC-18: L2 does not grow.** The layering census passes on the tree with the five modules and
  their counts; it fails when a count rises by one, when a sixth engine module imports `verbs`,
  and when a listed module no longer imports it (a stale entry); it passes when a count falls
  and the list is lowered with it. {#ac-18}
- **AC-19: one definition per name in a family.** The family census fails on a top-level name
  defined in two members, and on one defined in a member and in the core; the core's re-export
  block equals the read inventory, and it fails on a line the inventory does not hold. The same
  for `store` and `store_*`. {#ac-19}
- **AC-20: the bug classes are on the record.** The summary holds [[#bugs-by-module]] at the base
  and the final sha, one row per target row with its class and deciding sentence, the band that
  applied, and [[#checks-table]] with each check's failing line on its planted case. bug-383 is
  closed with the one-copy probe as its `Guard`; every other structural row closes the same
  way; no logic row's status changes. The release note states the claim in those numbers.
  {#ac-20}
- **AC-21: the collisions are on the record.** The summary holds the replay's merges, the pairs
  that share before and after, merges per module, and the band that applied; a map cut finer
  under the middle band shows both replays. {#ac-21}
- **AC-22: the freeze holds and an op in a sibling is seen.** The size census fails on an
  excepted file one line over its listed size and on a row whose owner does not resolve. Each
  reader in R0 item 17 lists an op planted in `daemon_ops_x.py`. {#ac-22}

| Criterion | Amended to | By |
|---|---|---|
| AC-2 | every move commit passes G1-G4, G5v and G7-G12; G5 runs four times ([[#r4-gates]]); the summary's row per commit names the verify log, and the four suite run names are listed once | Q106 = a |
| AC-6 | counts are R0's (94 sites at `5ffd7826`); the allow list holds the declared rows as R0 finds them | re-measured |
| AC-7 | "`daemon.py`, `verbs.py` and `ingest.py`" reads "every module over the ceiling at the census's base"; the freeze is AC-22 | Q124 (2); alignment `#r7` |
| AC-12 | the catalog-opener census is cited by behaviour (T1 may rename its file) | alignment `#slice-k` |
| AC-13 | an entry is keyed by importing module and names, not by line; the census also fails on a name taken that the entry does not list | Q124 (4) |
| AC-17 | "step 4" reads "the lead's choice in [[#r9-restamp]]" | this rewrite (the section is shortened) |
| AC-14 | compares every artefact `install-hooks --check` covers (rules, skills, agents, commands, the compiled instruction file, the git hooks), not only the hook block | alignment `#ac-14` |
{#ac-amendments}

## Test strategy {#test-strategy}

- **A move has no RED, so the gates are what is test-driven.** Phase 0 is ordinary TDD: the
  tools' tests, the censuses' must-fail cases and the probes are written first and seen failing.
- **Characterisation tests are proven by mutation.** The patch probes and the process tests pass
  before and after the split by design; each is shown able to fail by its mutation.
- **The one-copy probe has a real RED**, recorded at base, then a strict xfail until the rename.
- **Tests extend the feature's file** (rule 1): the new files are named for the behaviour, and a
  census joins an existing census file where one covers the path.
- The carried list follows, then 19-24.

- **Mutations** (each turns a named test or gate RED within its deadline; each is reverted in
  its own command; the fix is committed before the loop; `__pycache__` is cleared after):
  1. the tool binds a core name at **module level** in one command module (`from refmatrix.cli
     import _root` at the top of `cli/query_cmds.py`, with the moved functions calling the bare
     name). An import inside the function body would not do: it reads the patched attribute at
     call time and the probes stay green (AC-3's probe for `_root` and the census are red);
  2. the tool leaves a `global _partition_override` in a moved command (AC-3);
  3. the tool drops one re-export line (G4);
  4. `cli/__main__.py` uses a relative import (AC-4's re-exec case);
  5. a command module is renamed `cli/select.py` (AC-4's naming census);
  6. `cli/__init__.py` skips importing one command module (G1: its commands are gone);
  7. one moved option's default is changed after the tool ran (G1 and G8);
  8. a `store_*.py` file is left out of `_DERIVE_CODE_MODULES` (AC-5);
  9. a mixin defines a method that another mixin also defines (R5's census);
  10. the private-name census skips function-level imports (AC-6);
  11. the size census reads only `src/refmatrix/*.py`, without recursion (G9: a 3,001-line file
      under `cli/` passes, so the test is red);
  12. `--compare` is given the same run twice (G5 is green whatever the commit did: the gate
      script must refuse two runs with one sha);
  13. the G10 script plants the bypass and does not check that the census failed (AC-12);
  14. a second module holds a copy of `_subject_upsert` that binds `_root` at **module level**
      (`from refmatrix.cli import _root` at the top of the file), and `handoff` is pointed at
      that copy: AC-13's probe for `_root` goes silent, so the probe test is red. And a third
      engine module gains a lazy `from refmatrix.cli import` (the census is red);
  15. the symbol map drops the moved `Store` methods (AC-11's count test);
  16. the tool rewrites a parameter that shadows a core name (the tool's shadow test is red,
      and `tools/verify_split.py` is red without the tool's help);
  17. `cli/__main__.py` runs the command from a second import of the package under another
      name (AC-4's one-copy probe is red);
  18. G4 treats a name missing from the map as fine (AC-1's planted break passes, so the gate's
      own test is red).
  19. the layering census counts module-level imports only (AC-18's function-level `verbs`
      import passes, so its test is red);
  20. the family census skips the core (AC-19: a name in a member and the core passes);
  21. the size census compares an excepted file with the ceiling, not with its listed size
      (AC-22);
  22. an op enumerator reads `daemon.py` only (AC-22's planted sibling op is not listed);
  23. the registry reader of [[#bugs-method]] counts a longer file name as the module
      (`test_cli.py` as `cli.py`): its fixture row is counted, so its test is red;
  24. the replay maps a hunk to the def at `HEAD`, not at the merge (AC-21's fixture merge lands
      in the wrong module).
- **G5 runs four times** (the 0.87.0 gate's three shards took 18 to 26 minutes each; the 0.86
  gate ran 1:24 serial); every other commit runs G5v. All output goes to files under
  `workflow/review-output/task-29.5/`.

{#test-strategy-list}

## Files {#files}

| File | Change |
|---|---|
| `tools/split_module.py`, `tools/verify_split.py`, `tools/dump_click_tree.py`, `tools/repoint_citations.py`, `tools/split_maps/*.json`, `tools/module_size_exceptions.json` | new |
| `scripts/derive-digest.py`, `tests/fixtures/derive_digest/`, `tests/test_derive_digest_unchanged.py` | new, to 29.2's contract |
| `scripts/registry-classes.py`, `scripts/merge-replay.py` | new: R0 items 15 and 16, each with a fixture test (Q74: counted as `src/` for mutations) |
| `src/refmatrix/cli.py` → `cli/__init__.py`, `cli/__main__.py`, `cli/*_cmds.py` | phase 1 |
| `src/refmatrix/store.py`, `store_*.py` (10) | phase 2 |
| the module R0 names as `_root_from_projects_slug`'s home; the modules on R6's list | phases 0b and 3 |
| `daemon.py`, `ingest.py`, `telemetry.py`, `verbs.py` | assessed; `verbs.py` split only in a phase 2b |
| the tests named in [[#censuses-table]], with `tests/test_split_module_tool.py`, `tests/test_click_tree_dump.py`, `tests/test_symbol_map.py`, `tests/test_repoint_citations.py` | new |
| the test files in the source-reader inventory | path literals, census keys, one recursive glob |
| `tests/tiering.py` | `ALWAYS_FILES` gains this task's censuses |
| `docs/architecture/module-split-map.md`, and the docs of [[#r10]] | the map; corrections |
| `workflow/bug_registry.md` | bug-383 closed; structural rows' `Guard` cells; any row the task opens |
| `workflow/implementation_summaries/task-29.5-split-giant-modules.md` | R0, the class table, the replay, the per-commit gate table, the symbol map, R6's table, the assessments, the citation dry run, the window record |
{#files-table}

## Out of scope {#out-of-scope}

- **Any behaviour change, and any bug fix**, including the ones the move makes obvious and every
  logic row of [[#bugs-classes]]. They are logged.
- Splitting `daemon.py`, `ingest.py` or `telemetry.py`; splitting `verbs.py` unless it passes.
- Decomposing `Store`; moving the core out of `cli/__init__.py`; moving the L2 primitives down.
- Rewriting any spec's citations or pins (29.6); typing anything (29.2); converging any shape
  (29.3).
- **The test regroup** (Q107 = a): its own small step after the last phase merges and before
  29.4f, `git mv` only, with an old-to-new node-id map.
- A formatter pass; changing the fork-safety re-exec; re-keying learned rows; fixing bug-107.

{#out-of-scope-list}

## Decisions {#decisions}

| Label | Decided | Recorded |
|---|---|---|
| plan-29 D16 | the core stays in `cli/__init__.py`; moved code reads `_cli.<name>` | ADR 0006 `#late-core-list` |
| plan-29 D17 | the user, L106: six criteria; no derive-pass module is split; dated exceptions | ADR 0006 `#ceiling`; [[#r7]] |
| plan-29 D18 | the click tree is compared as a sorted dump plus help output, not by insertion order | [[#r4-gates]] G1, G2 |
| plan-29 D19 | the user, L113: `store` stays a module; mixins in flat siblings | ADR 0006 `#store-one-class` |
| plan-29 D21 | the store is cut by method into ten concern modules | [[#map-store]] |
| plan-29 D22 | the citation pass is 29.6, after 29.2 and 29.3 | [[#r8]] |
| plan-29 D23 | the user, L115: (a) export, count, record the loss | [[#r9-store-event]] |
| plan-29 D24 | the lead, L107: one copy of the CLI under `-m` is accepted | ADR 0006 `#one-copy` |
| plan-29 D4, D27 | 29.2's: a normalised derive hash after this task; pass-file edits in deploy B | [[#fact-derive]], [[#r6]] |
| Q106, Q107 | four full suites; the test regroup is its own step | [[#r4-gates]], [[#out-of-scope]] |
| Q124 | ADR 0006 Accepted: L2 as a ratchet; the strict freeze; bug-383; entries by module and names | [[#r2b]], [[#r7]], [[#fact-identity]] |
{#decisions-table}

The user's among these: D17, D19, D23, Q106, Q107 and Q124. The others are the lead's or were
taken in the first spec. {#user-decisions}

## Risks {#risks}

| Question | For this change |
|---|---|
| SA-1 ran it for real | the entry points are run as processes ([[#ac-4]]); the deploy note's smoke checks run the deployed `-m` form |
| SA-2 the test reaches the wiring | every patched name has a probe through a moved command ([[#ac-3]], [[#ac-13]]) |
| SA-3 census of callers and siblings | the inventories are from the syntax tree, string targets and function-level imports included |
| SA-6 the guard can fire | AC-1 breaks each gate by hand; G10 re-plants every census's bypass in the new location |
| SA-8 nothing handed off on paper | L1's entries, L2's ratchet and every declared row name an owner the census resolves; [[#open-questions]] 4 and 5 are the two that do not resolve yet |
| SA-9 the number measures the claim | the bug claim is 1 row, not 70; the collision claim is the replay, not the line count |
| SA-10 the test can fail for its reason | mutations 1-24 |
{#risks-table}

The largest risk is not in the table: the release is read as "the bug work", and the 69 logic
rows are expected to fall. [[#why-bugs]] and [[#ac-20]] are there so that it is said in numbers
before the window opens. {#risks-largest}

## Open questions {#open-questions}

Each with the recommendation first; the lead allocates the Q ids.

1. **Is the measured bug claim accepted?** Recommended: **(a)** yes. The split closes one row and
   adds the checks; the order stays 29.5 → 29.3 ∥ 29.2, and R0's table gives 29.3 and 29.2 their
   sibling and route rows (about 15) as first inputs. (b) Put a converge slice inside this
   task's window: it breaks the no-behaviour-change rule and the equality gates with it. This is
   the user's, because the split was started on the expectation it would reduce bugs.
2. **Is `session_cmds` cut in four by change frequency** ([[#map-cli]])? Recommended: **(a)** yes,
   subject to R0's replay on the real symbol map: 54% of pairs freed against 40%. (b) The
   2026-11-14 map, by size only.
3. **Does 29.5 wait for 29.1** (POP row 7 depends on row 6)? Recommended: **(a)** no. R0 item 15
   needs the class, not the triage; 29.1 is docs only, runs inside the window, and takes R0's
   table as an input. (b) 29.1 first.
4. **L2's owner does not exist yet.** Recommended: **(a)** a one-paragraph slice is added to
   29.3 beside slice h before phase 0b (a planning dispatch), and the ratchet's entries name
   it; until then they name POP row 8 (L296 (1)). (b) The entries name POP row 8 for good.
5. **Who amends the approved specs that add ops to `daemon.py` or verbs to `verbs.py`,** now
   that the freeze is strict? Recommended: **(a)** 29.6, which revises those specs' pins anyway;
   a task that needs a sibling before 29.6 creates it under [[#r7]] item 4. (b) Each spec's own
   entry rewrite.
6. **Not-fixed registry rows whose `File(s)` cell names `cli.py` or `store.py`** (58 at
   `5ffd7826`) name a file that is gone after the merge. Recommended: **(a)** 29.6 re-points the
   not-fixed rows by the symbol map and leaves fixed rows as history. (b) Leave them; the map
   resolves them by hand.

**Answered 2026-11-29 (L350):** 1 = a, the user (Q126); 2-6 = a, the lead.

{#open-questions-list}
