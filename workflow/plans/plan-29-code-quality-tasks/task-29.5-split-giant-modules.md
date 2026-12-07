---
gmd: "0.1"
id: task-29.5-split-giant-modules
title: "Task 29.5: split the giant modules. 29.5a (built): cli.py becomes the package refmatrix/cli/. 29.5b: store.py by concern, D17's assessment of daemon.py, verbs.py and ingest.py, the ceiling for every module"
tags: [task, plan-29, refactor, cli, store, daemon, verbs, mechanical-move, census, adr-0006]
metadata:
  node_type: task
  status: approved
  plan: plan-29-code-quality
  created: 2026-11-14
  updated: 2026-12-07
---

# Task 29.5: split the giant modules {#root}

> Plan: [[plan-29-code-quality]] ([[plan-29-code-quality#t5]]). Design:
> [[refmatrix/adr-0006-module-layout-and-layering]], with its amendment of 2026-12-07
> ([[refmatrix/adr-0006-module-layout-and-layering#amendment-2026-12-07]], in force, L532).
> **29.5a**, the `cli.py` package move, is built and merged ([[impl-task-29.5-cli-package]]).
> **29.5b** (POP row 29b; L355 (b), L509, L531, L532, L549): `store.py` split by concern; D17's
> assessment of `daemon.py`, `verbs.py` and `ingest.py`, splitting those that pass; the
> 3,000-line ceiling for every module. Approved (L532). It runs first in 0.95.0, alone, on
> 0.94.0's full suite (L549). User gate: the 0.95.0 release.

rel: part-of -> [[plan-29-code-quality]]
rel: implements -> [[plan-29-code-quality#t5]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#package-rule]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#census]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#ceiling]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#composition-guards]]
rel: derives-from -> [[impl-task-29.5-cli-package]]
rel: depends-on -> [[task-6d-bus-wake#files]]
rel: depends-on -> [[task-26.5-memory-organise-verb#files]]
rel: depends-on -> [[tdd-governance]]
rel: reinforces -> [[feedback_clean_corpus_hides_a_dead_gate]]
rel: reinforces -> [[feedback_compare_failures_by_error_not_name]]

**History.** First written 2026-11-14 (L105-L115), rewritten to ADR 0006 on 2026-11-29 (L348,
L350; that version, with the store map, R5-R8 and the derive digest, is in git at `126c407c`),
cut to the `cli.py` move by L355 (b) and built as 29.5a (merged 2026-11-30). Revised 2026-12-07
for 29.5b by arch-295b at `25c4bc76` (L509, L531). Where a section says "built", it records
29.5a and binds nothing new. {#amended-2026-11-26}

## Why {#why}

29.5a's reason was `cli.py`: 16,502 lines, touched by 20 of 37 merges. 29.5b's is the rest.
Since 29.5a's base (`a91039ba`, 2026-11-30) 50 merges touched `src/`: `verbs.py` 14,
`instructions.py` 13, `daemon.py` 9, `telemetry.py` 8, `handoff.py` 6, `store.py` 3,
`ingest.py` 0. In that week `verbs.py` grew 3,981 → 5,401 lines (+36%) and `daemon.py`
7,619 → 8,375. Seven modules are over D3's ~3,000 lines, and nothing holds the ceiling: the
census of every module but `cli/` was never built (L355 (b)), and 29.5a's census of `cli/` was
cut with the process-only tests on 2026-11-30 (`2c57b794`), so ADR 0006's "held by a census
test" is false today. {#why-body}

## Measured at `25c4bc76` {#baseline-b}

Static reads (`wc -l`, `ast`); nothing imported, no store opened. R0 re-measures at the base.

| Module | Lines | Merges since 11-30 | Seam the tool can cut | Names tests patch (sites) | Derive-pass |
|---|---|---|---|---|---|
| `store.py` | 9,426: class `Store` 8,298 (208 methods, 2 class constants), 1,128 before it | 3 | a per-method map of `Store` | 6 (15): `time`, `_DERIVE_SRC_DIR`, `derive_code_hash`, `_DERIVE_CODE_MODULES`, `__file__`, `is_memory_only_root` | no |
| `daemon.py` | 8,375: class `Daemon` 3,061 (81 methods, 4 class constants); 90 `_op_*` named in `OPS` (~3,680); the client and daemonize (~500) | 9 | the op tables, and a per-method map of `Daemon` | 24 (242): `ping` 74, `call` 68, `spawn_daemon` 11, `stop_daemon` 11, `read_pid` 10, `_op_embed` 9, ... | no |
| `verbs.py` | 5,401: 45 `@verb`s; `verbs_host.py` (885) is already a member | 14 | the `@verb` registry | 21 (65): `memory` 13, `_LONG_LIVED` 12, `_call` 7, `require_daemon` 7, ... | no |
| `ingest.py` | 3,327 | 0 | none | 2 (2) | **yes** (`ingest`, `semantic`) |
| `instructions.py` | 3,231 | 13 | none | R0 | no |
| `handoff.py` | 3,173 | 6 | none | R0 | no |
| `telemetry.py` | 3,026 | 8 | none | R0 | no |
{#baseline-b-table}

Nearest under: `hooks.py` 2,833, `memory_index.py` 2,729, `ingest_gmd.py` 2,648, `stm.py`
2,523, `cli/__init__.py` 2,388.

## The facts that decide the shape {#baseline-facts}

1. **Tests patch the module, and code reads the patch through that module's globals.** A moved
   unit that bound a core name by `from … import` would call the real one, silently. For the
   store that includes a module the core imports (`store.time`, patched twice). {#fact-patch}
2. **`cli.py` was run as a file** (the re-exec passes `sys.argv`); 29.5a settled it with
   `cli/__main__.py`. {#fact-argv}
3. **One copy under `-m`** (bug-383): built in 29.5a, probe green. {#fact-identity}
4. **Derive passes are stamped by file content.** One changed byte in a `_DERIVE_PASS_MODULES`
   file flips its passes on every fleet store until 29.2's normalised hash ships. No module this
   task splits is in that table; `ingest.py` is. {#fact-derive}
5. **A method moves like a def.** A method's free names are module globals (a class body is not
   an enclosing scope), so R2's substitution applies unchanged; `self.<x>` is never rewritten.
   `Store` has no zero-argument `super()`, no name-mangled attribute and no lock; `Daemon` reads
   `self.__dict__` (a dunder, not mangled). {#fact-class}
6. **A base class must exist when its `class` statement runs, and `OPS` names its handlers when
   `daemon.py` is imported.** So the members block cannot simply come last: in `store.py` it
   sits just before `class Store` (already the file's last statement); in `daemon.py`,
   `class Daemon` and the op tables follow it. {#fact-import-point}
7. **`verbs` registers by decorator when a member is imported**, so `VERBS`'s insertion order
   follows import order. `verb_schema` and `modgen` sort by name; `mcp.py:191` lists tools to
   other MCP clients in `VERBS` order. {#fact-registry-order}
8. **`verbs` evaluates annotations at registration** (`typing.get_type_hints`, `verbs.py:181`)
   in the defining module's globals, so a core name in a moved verb's annotation must resolve in
   its member. {#fact-annotations}
9. **A patch on the class does not pin a method.** Tests patch `Store.__init__` (4),
   `upsert_entity`, `close` and `_connect` on the class; that shadows the mixin's method, and
   pytest's and `mock`'s undo delete the class attribute, so the mixin's method returns. Only
   module attributes (inventory 1) pin a name to a core. {#fact-class-patch}
10. **What a reader can see change:** a moved unit's `__qualname__` and `__module__`
    (`Store.link` becomes `_LinksMixin.link` in `refmatrix.store_links`), so tracebacks and the
    `repr` of a bound method name the mixin; `VERBS`'s order ([[#fact-registry-order]]). No
    `src/` code reads a code location (`%(module)s`, `record.filename`, `co_filename`,
    `__qualname__`: 0 at `25c4bc76`); R0 5 re-checks. Nothing else a caller can observe may
    change. {#fact-visible}

## D17's assessment {#assessment}

The six criteria ([[refmatrix/adr-0006-module-layout-and-layering#ceiling-criteria-list]]), read
at the base. Criterion 4 is the tool's `plan` projection; criterion 5 is re-read against the
specs approved at the base.

| Module | 1 seam | 2 patched stay | 3 no test edit | 4 under 3,000 | 5 no spec rewrites the seam | 6 not a pass module | Outcome |
|---|---|---|---|---|---|---|---|
| `store.py` | yes | by rule | R0 | yes (core ~1,800 projected) | R0 | yes | split (L509) |
| `verbs.py` | yes | by rule | R0 | `plan`: about 3,000-3,400 with 29.5a's shared-helper rule, under it with Q1 (a) | R0 (row 7's specs are unapproved today) | yes | split if it passes |
| `daemon.py` | yes, two | by rule | R0 | `plan`: only with both seams cut (`Daemon` alone is 3,061) | R0 (0.93.0's green-0930r edits its ops first) | yes | split if it passes |
| `ingest.py` | no | | | | | **no** | exception row |
| `instructions.py`, `handoff.py`, `telemetry.py` | **no** | | | | | yes | exception rows |
{#assessment-table}

- **Criterion 1 is read as the ADR lists it:** a registry, or one class's methods. A module of
  plain functions has neither; cutting it by hand-chosen areas is the decomposition
  [[refmatrix/adr-0006-module-layout-and-layering#split-not-decomposition]] defers. (The ADR
  owner's reading; Q2.) {#assessment-c1}
- **Criterion 5, read today:** 34.1 (approved, built after the split, L549) adds to the forget
  path in all three cores and rewrites no seam; row 7's specs are unapproved. R0 re-reads it at
  the base. {#assessment-c5}
- A module that fails at R0 is not started and gets its exception row; it never holds another
  module (Q3). {#assessment-fail}

## The maps {#map}

The tool computes each map from the base and the area tables below (R3). A def added after
`25c4bc76` goes by its section's row, and the summary lists it. The rows below already name
the symbols the specs merged before the base add ([[#r9-inflight]]). A name in inventory 1
stays in its core whatever the table says.

### `cli` (built) {#map-cli}

As published in `tools/split_maps/cli.json`: 346 symbols to 17 members; the table is in git at
`25c4bc76`. 29.5b does not edit `cli/`.

### `store.py` and its concern modules {#map-store}

`Store` stays one class, `class Store(<the mixins, in this order>)`, cut by method (D21). Each
row is `store_<concern>.py` holding one method-only mixin `_<Concern>Mixin`.

| Module | Holds |
|---|---|
| `store.py` (the core) | everything before the class; `__init__`; the binding and partition properties (`_fragment_binding` .. `resolve_bound_id_readonly`, `partition_id`, `log_path`); `_log_event(s)`, `_names_of`; `init`, `_active_slot_path`, `_connect`, `_migrate_entities_kind_check_if_needed`, `with_partition`, `_ensure_partition`, `_read`, `close`, `transaction`, `_maybe_commit`; the class constants `_MEMORY_BLOCK_JOIN`, `DERIVE_HISTORY_MAX` |
| `store_entities.py` | upsert and resolve (`upsert_entity`, `bulk_upsert_entity`, `add_concept`, `get_entity*`, `resolve_*`, `_doc_at_path_ref`, `iter_entities`, `_name_of`, `_row_to_entity`, `_backfill_canonical_name_if_needed`, `entity_exists`, `find_entity_ids`); flags (`set_entity_flag`, `set_flag_by_selector`, `is_noise`, `noise_concept_ids`); describe (`describe_entity`, `explain_entity`, `find_describe_targets`); namespaces; `same_as_audit`; saved queries; `stats`; `append_sync_log` |
| `store_memory.py` | `add_memory`, `add_memory_checked`; the idempotency keys; `refresh_memory_source_path`, `get_memory`, `item_meta`, `find_memory_any_partition`, `_tag_filter_sql`, `iter_memories`, `search_memories`; subjects; `recent_memories`, `forget_memory`, `_memory_entity_id`, `_memory_block_rows`, `_purge_memory_blocks`, `memory_facets`, `reclassify_memories`, `retag_memory`, `bulk_forget_memories`; reinforcement |
| `store_links.py` | `deferred_links`, `link`, `unlink`, `unlink_many`, `derive_called_by`, `bulk_link`, `link_many`, weights; evidence (`add_evidence`, `clear_rel_evidence`, `take_rel_evidence_at`, `take_file_evidence`, `get_evidence`); the pending `rel:` references; `denotes`; canon; the coref sidecar and pair index |
| `store_rank.py` | `content_rank` and the BM25 statistics it reads (`_mentions_*`, `_namespaced_leaf_index`, `_memory_block_postings`, `_memory_block_doclen`, `concept_df`, `code_fraction`, `mentions_tf_tail`, `_invalidate_content_rank_caches`, `_document_priors`, `_null_tf`, `_tf_transform`); `grep_evidence` |
| `store_fragments.py` | linkage types and `merge_verb_alias`; fragment load, flush and repair; `load_bitmap`, `save_bitmap`, `_pack`; `rebuild_entities_indexes`, `repair_entity_links_index`, `iter_concept_ids_for_linkage` |
| `store_vectors.py` | the Lance wrappers; pending embeddings |
| `store_removal.py` | `purge_entity`, `fold_concept_dups`, `purge_orphan_gmd_blocks`, `_orphan_gmd_block_rows`, `purge_legacy_relpath_doc`, `purge_path`, `_memory_owned_anchor_ids`, `forget_by_selector`, `_clear_purged_bits`, `_bulk_purge_ids`, `untrack_by_path`, `_entities_for_paths`, `_purge_paths`, `vacuum`, `prune_noise` |
| `store_derive.py` | tracked files (`mark_tracked`, `bulk_mark_tracked`, `get_tracked_mtime`, `list_tracked`, `stale_files`); `stamp_derive`, `unstamp_derive`, `_has_table`, `derive_counts`, `derive_history`, `_write_derive_history`, `derive_status`, `_memory_compile_status`, `clear_tracked_stamps`, `_clear_gmd_content_hashes` (with 26.5's named-rows form) |
| `store_partition.py` | `rename_partition`, `_merge_pending_refs`, `merge_partition` |
| `store_replay.py` | `dump_catalog_to_log`, `apply_log_delta`, `_apply_one_event`, `_replay_concept`, `_apply_event_body`, `rebuild_index_from_log` |
{#map-store-table}

Projected, from the methods' sizes at `25c4bc76`: the core ~1,800 lines, the largest member
(`store_links`) ~1,200. `apply_log_delta` and `_apply_event_body` have no caller in `src/` (16.6
deletes them, post-mod); they move verbatim. {#map-store-notes}

### `verbs.py` and its areas {#map-verbs}

A `@verb` goes to its area's member; the members register into `VERBS` when the core imports
them.

| Module | Holds |
|---|---|
| `verbs.py` (the core) | the errors, `Verb`, `verb`, the schema builder; shared plumbing; store access; the queued outcome; payload builders; the schema export and hashes; the parity tables (`CLI_MAP` .. `TRANSPORT_CLI`); every patched name (`memory`, `memory_recall`, `focus`, `focus_note`, `matrix`, `session`, `queues`, `derive_denotes`, `snapshot_read`, ...); the import of `verbs_host`, which stays last |
| `verbs_recall.py` | `rmx_context`, `rmx_query`, `rmx_memory_add`; the prompt recall's push half |
| `verbs_session.py` | `rmx_ingest`, `rmx_save_state`, `rmx_recall_state`, `rmx_change_subject`, `rmx_projects`, `rmx_discover`, `rmx_where`, `rmx_search`, `rmx_locate`, `rmx_task`, `rmx_ingest_status` |
| `verbs_memory.py` | `rmx_memory_compile`, `rmx_memory_organise` (26.5), `rmx_rules_check`, the memory payload helpers |
| `verbs_hooks.py` | the hook paths the mod takes over: `rmx_focus_observe`, `rmx_scan_prompt`, `rmx_sync`, `rmx_rules_fire` |
| `verbs_bus.py` | `rmx_bus_*`, with 6d's `rmx_bus_wait` |
| `verbs_curation.py` | batch A: `rmx_curate`, `rmx_taxonomy`, `rmx_curator` |
| `verbs_graph.py` | batch B: `rmx_graph`, `rmx_canon`, the session-memory reads; `rmx_section` (35.4) |
| `verbs_matrix.py` | batch C less its patched verbs: `rmx_refine` |
| `verbs_identity.py` | `rmx_store_identity` |
{#map-verbs-table}

### `daemon.py` and its areas {#map-daemon}

| Module | Holds |
|---|---|
| `daemon.py` (the core) | everything before `class Daemon` that members share; `Daemon` with `__init__` .. `_start_embedder_warmup`, `dispatch`, `_inflight_pop`, `_dispatch`, `_handle` and its four class constants; the runtime identity (`global _PROCESS_IDENTITY`); every patched name (the client: `ping`, `call`, `spawn_daemon`, `stop_daemon`, `read_pid`, `socket_path`, ...; `_op_embed`, `_op_ingest_path`, `_read_with_fallback`, `_learn_grep_hits`); daemonize; after the members block, `class Daemon` and the op tables (`OPS`, `INPROC_OPS`, `CLI_WRITE_OPS`, `CLI_OPS`) |
| `daemon_serve.py` | `_ServeMixin`: the "option D" section (repair, heartbeat, writer lost, fast exit, final flush, `serve_forever`, the flush, hook-write, learn-queue and index-repair ticks) |
| `daemon_replica.py` | `_ReplicaMixin`: the facts.log rotation and read-replica sections, and the watcher |
| `daemon_ops_ingest.py` | `enqueue`, `flush_queue(_async)`, `sync_files`, `sync_since`, `ingest_path_start`, `ingest_gmd(_start, _status)`, `embed_start`, `mem_mirror_status`, `prestage_hashes`; `_run_ingest_gmd_body` (with 26.5's `marker_roots`) by R2.8 |
| `daemon_ops_read.py` | `context`, `describe`, `query`, `grep_indexed`, `learn_from_grep`, `top_concepts`, `stats`, `ann_search`, `graph_recall`, `pagerank_compute` |
| `daemon_ops_graph.py` | `upsert_entity`, `add_concept`, `add_linkage_type`, `link`, `unlink`, `link_canon`, `coref_link`, `denotes_link`, `compile_pairs`, `merge_verb_aliases`, `promote_edges`, `set_flag`, `forget`, `untrack`, `prune_noise`, `save_query` |
| `daemon_ops_catalog.py` | `partition_*`, `derive_*`, `clear_tracked_stamps`, 26.5's named-rows GMD-hash clear (a write op on the bg pool), `replica_*`, `rebuild_index`, `repair_entities`, `repair_fragments`, `vacuum`, `checkpoint`, `snapshot`, `compact_factslog`, `embed_gc` |
| `daemon_ops_memory.py` | `memory_*`, `subject_*`, `memory_index_graph` |
{#map-daemon-table}

## Requirements {#requirements}

**R0, before any move** {#r0}: at the base, from the syntax tree, per family (`store`,
`verbs`, `daemon`); the summary's before column. (29.5a's R0 is
[[impl-task-29.5-cli-package#r0]].)

1. **Patched:** every attribute of the core a test sets or patches, string targets included, and
   every module the core imports that a test patches on it.
2. **Read:** every name a test or `src` module reads through the core (the re-export inventory).
3. **Source readers:** every test that names a core's file; keys an allow list on `<core>:` or
   `<core>:<Class>.<method>` (`test_git_hooks_and_store_guard.py:1942`,
   `daemon:Daemon.serve_forever`); restricts a census to one module (`mod == "store"`, the same
   file's `:2091` helper); walks `src/refmatrix` non-recursively; reads `__file__` or source;
   and every source guard that matches a callee by `ast.Name` only, which an `_st.<name>(...)`
   call would blind ([[impl-task-29.5-cli-package#open-name-guards]]).
4. **Import-time reads across the members block:** core statements that read a moved name when
   the core is imported, and moved units whose decorators, defaults or class-level expressions
   read a core name.
5. Readers of `__qualname__`, `__module__`, `vars()` or `__dict__` of `Store` or `Daemon`,
   `inspect.getsource` of either, and any pickling of a moved callable (0 in `src/` at
   `25c4bc76`).
6. **The cost:** the moved units that read a core name inside a loop (each read gains one
   attribute lookup), handed to 0.95.0's profiling pass. Its baseline is 0.94.0 deployed
   (L511) and the split runs first in 0.95.0 (L549), so the split's cost falls inside the
   pass's before-and-after window; this list lets the pass attribute it.
7. **The assessment** ([[#assessment-table]]) with `plan`'s projected sizes and criterion 5's
   reading. A module that fails is not started.
8. The defs added since `25c4bc76` and the member each lands in ([[#r9-inflight]]).
9. Stamps whose pass name is not a key of `_DERIVE_PASS_MODULES`, per fleet store, read-only by
   the lead, and whether this rmx still runs a pass of that name. Expected zero; a non-zero
   count goes by [[#r9-restamp]] ([[#r5]] 3).
10. Learned and protected rows keyed on `store.py`, `daemon.py`, `verbs.py`, per live store,
    read-only by the lead ([[#r9-store-event]]).
11. **Named outside tests:** every place a core's file name, or a `module:qualname` of a moved
    unit, appears in `src/` (`_DERIVE_CODE_MODULES`, the generators), `pyproject.toml`'s
    package data, `scripts/`, `eval/`, `.claude/` (units, triggers, overlays), `mod/` and
    `docs/`. Each is re-pointed in the commit that moves what it names, or is R10's.
12. **Readers of `VERBS`'s order:** `mcp.py:191` (the tool list for other MCP clients) and any
    test that asserts an order. Q7's answer holds only if none needs it.
13. **Every module over 3,000 lines at the base** (`wc -l` over `src/refmatrix/**/*.py`) and
    what it gets: split, if it is one of the three this task splits and passes R0; otherwise
    assessed by the six criteria in [[#assessment-table]] and given an exception row at its
    base size. The seven of [[#baseline-b-table]] are known. Modules just under the ceiling that
    0.94.0 edits can cross before the base: `hooks.py` (2,833 at `b5124e2f`; CF2's
    `CheckReport` / `check_all` leg, 33.2's `_counted` form), `memory_index.py` (2,739),
    `ingest_gmd.py` (2,648; 35.0's attributes, 33.1's scope). One that crosses is assessed the
    same way; `ingest_gmd.py` fails criterion 6 as a pass module, and `hooks.py` and
    `memory_index.py`, plain functions, fail criterion 1. {#r0-over}
14. **Pins in unbuilt specs:** every pin a not-completed spec under `workflow/plans/` holds on
    a core: a qualified-name exemption (`store.Store.rebuild_entities_indexes`), an AST scope
    or allow list keyed on `store.py`, `daemon.py` or `verbs.py`, a `module:qualname` key, a
    non-recursive `src/refmatrix/*.py` walk. A pin that points nowhere passes, so each is
    listed per spec by the tool's dry run ([[#r8]]) and goes to 29.6 and to every spec built
    before it ([[#r9-after]]). {#r0-pins}

**R1** {#r1}: ADR 0006, as amended, is the design; this spec restates none of its rules.

**R2, a family** ([[refmatrix/adr-0006-module-layout-and-layering#late-core-list]]) {#r2}. The
families and aliases: `cli` (`_cli`, built), `store` (`_st`), `verbs` (`_verbs`, as
`verbs_host` already reads it), `daemon` (`_dm`).

1. A moved unit reads a core name as `<alias>.<name>` and assigns module state through it,
   annotations included ([[#fact-annotations]]). That is the one textual change a move makes.
2. A patched name does not move. A name in inventory 2 gets one generated re-export line.
3. A member never imports a sibling; it reads a sibling's def as `<alias>.<name>`, through the
   re-export.
4. Free names only. A top-level name is defined in one file of the family; a method name in one
   class of it.
5. No member's stem equals a standard-library or installed top-level name (29.5a's check).
6. **A class family** (`store`, `daemon`): a mixin holds methods only (no `__init__`, no class
   attribute, no method another mixin or the class defines;
   [[refmatrix/adr-0006-module-layout-and-layering#composition-guards]]); the class lists its
   mixins in the map's order; its class constants stay on it. {#r2-class}
7. **The import point** ([[#fact-import-point]]): the members block follows every core
   statement the members read when imported; a core statement that reads a member's name when
   the core is imported (a `class` over mixins, the op tables) follows the block, in its
   original order. Nothing else in a core moves. {#r2-import-point}
8. **A shared helper** (Q1 (a)): a helper used by two or more members, or by a member and the
   core at call time, goes to the member its area row names, else to its first user's member
   in map order; the others read it through the core alias. 29.5a's rule (it stayed in the core)
   remains `cli`'s. {#r2-shared}

**R2b, imports point down** {#r2b}. Built in 29.5a, unchanged: `handoff`'s three names and
`telemetry`'s read of `main` stay ([[task-29.3-converge-shapes#slice-h]]); L2's ratchet holds,
`verbs_*` counted as the capability layer. {#r2b-stay}

| Guard (`tests/test_import_layering_census.py` unless named) | Passes on | Planted must-fail |
|---|---|---|
| L1: nothing outside `refmatrix.cli` imports it (built) | the tree | a third importer; an unlisted name; an entry that matches no import |
| L2: the engine's imports of `verbs`, a shrink-only ratchet (built) | the tree | a count one higher; a module joining |
| **the member census**, today `cli/` only, read from every `tools/split_maps/*.json` | the tree | per family: `from refmatrix.<core> import <name>`; a sibling import; a `global`; the core under another alias; **a test that patches a `refmatrix.<core>` attribute that is a re-export** (bound on the core by the generated block, defined in a member: the patch reaches the readers through the alias and misses the member's own calls), named with its test, name and member. Inventory 1 keeps every name patched at the base in its core, so the case guards tests written after the split (34.1's, row 7's) |
| **the mixin census** | the tree | a mixin with `__init__`; with a class attribute; a method in two mixins, or in a mixin and the class; a mixin imported outside its family (`src` or tests); bases out of the map's order |
| **the ceiling**, every `src/refmatrix/**/*.py`, re-landed in this file (29.5a's `tests/test_module_size_census.py` was cut) | the tree | a 3,001-line new module in a subpackage (`src/refmatrix/cli/`), so a non-recursive census fails it; an excepted file one line over its listed size; a row whose owner resolves to no spec; a row for a file that is gone or under 3,000 |
| **the derive tables** (`tests/test_derive_pass_identity.py`) | the tree | a store member absent from `_DERIVE_CODE_MODULES`; a named file missing; `_DERIVE_PASS_MODULES` changed |
{#censuses}

**R3, every move is made by a tool** {#r3}. `tools/split_module.py` as 29.5a built it, extended
in phase 0, each extension with its tests ([[#red-list]]):

1. **One map per family; the kind is per member.** `store.json`, `verbs.json` and
   `daemon.json` each name one family. Each member's entry in `table` carries its `kind`:
   `defs` (top-level defs) or `methods` (methods of the named `class`, filed in the named
   `mixin`). So `store.json`'s ten members are all `methods` of `Store`, `verbs.json`'s are all
   `defs`, and `daemon.json` has both: `daemon_serve` and `daemon_replica` are `methods` of
   `Daemon`, the five `daemon_ops_*` are `defs`. A `defs` member in a class family is moved by
   29.5a's mode, unchanged. Member keys are full stems (`store_links`), so a member's path is
   the core's directory plus `<member>.py`, as 29.5a computes it. {#r3-kind}

   **The keys.** Every key of `cli.json` is set, with these values for the new maps.
   {#r3-keys}

   | Key | `cli.json` | `store.json`, `verbs.json`, `daemon.json` |
   |---|---|---|
   | `about` | the task and the meaning of each key | the same, for 29.5b and the family |
   | `package` | `refmatrix.cli` | the core's import name (`refmatrix.store`, `refmatrix.verbs`, `refmatrix.daemon`); the members are sibling modules, not a package |
   | `core` | `src/refmatrix/cli/__init__.py` | `src/refmatrix/store.py` (and so on) |
   | `core_before_rename` | `src/refmatrix/cli.py` | equal to `core`: there is no rename, and the tool reads the one file |
   | `alias`, `core_import` | `_cli`, `from refmatrix import cli as _cli` | `_st`, `_verbs`, `_dm` and their imports |
   | `member_doc` | the member's docstring template | the same template, naming the family, the core and ADR 0006's late-read rule |
   | `table` | member → top-level click names | member → its `kind`, its `class` and `mixin` for `methods`, and its rows of [[#map]] |
   | `order` | members, smallest first | the same; for `methods` members it is also the base order of the class |
   | `core_pinned` | names that stay whatever the rule (`main`, `_root`, ...) | the names in the map's core row ([[#map-store-table]], [[#map-verbs-table]], [[#map-daemon-table]]) |
   | `stay` | R2b's two importers of `refmatrix.cli` | `{}`: L1's allow list is `cli`'s alone; an outside module that imports a core name is inventory 2, kept reachable by the re-export |
   | `patched`, `read` | inventories 1 and 2 | the family's inventories 1 and 2 (R0) |
   | `absent_at_base` | inventory 2 names that do not resolve on the core at the base (`subprocess`) | the same rule; R0 fills it (expected empty) |
   | `reexport_extra` | names the core reads from a member | the same, including R2.8's shared helpers the core calls |
   | `symbols` | symbol → member | the same; a method is keyed `Class.method` (`Store.link`) |
   | `core_reasons`, `sizes` | why a name stays; each member's lines | the same |
   | `tail`, `shared` | (none) | computed: the core units placed after the members block (R2.7); helper → member (R2.8) |

   `cli.json` is not edited, and `check` still replays a 29.5a move commit.
2. **`methods` mode:** a method's lines and the comments above it, verbatim, into its member's
   `class _<Concern>Mixin:`, then R2's substitution. A member file starts with the map's
   `member_doc` (its family, its core, ADR 0006's late-read rule), `from __future__ import
   annotations` when the core has it, the imports its units need, and `from refmatrix import
   <core> as <alias>`. It refuses a zero-argument `super()`, a name-mangled attribute, a class
   attribute, a `global` and a free name it cannot resolve.
3. R2.7's import point and R2.8's shared helpers, computed from the syntax tree. It refuses a
   moved unit whose decorators or defaults read a core name bound after the members block.
4. `dump` and `gate` per family ([[#r4-gates]]); `check <parent>` replays byte for byte and
   re-checks each unit from `symtable` and the AST un-substitution, as built.

**R4, phases, commits and gates** {#r4}. One branch in a littlebig clone, from the base tagged
`pre-split-29.5b`; the dev tree sees one merge, at the start of 0.95.0 (L549).

| Phase | Commits |
|---|---|
| 0 | RED's tests ([[#red-list]]), seen failing; then the split tool's extensions, `tools/repoint_citations.py` and the guards (GREEN); R0 |
| 1 `store` | one commit per mixin, smallest first; then one commit adding the `store_*.py` files to `_DERIVE_CODE_MODULES` |
| 2 `verbs` | if it passed R0: one commit per member, smallest first |
| 3 `daemon` | if it passed R0: the two mixins, then the op members, smallest first |
| 4 | the ceiling census with its exception rows (after the last move, as 29.5a placed it: [[impl-task-29.5-cli-package#census-placement]]); `symbol_map.json` and `module-split-map.md` generated; the citation tool's dry run over the merged tree ([[#r8-dry-run]]); R10's docs |
{#r4-phases}

| Gate | When | Must be |
|---|---|---|
| **the family's surface**: `store`: for each name of `dir(Store)`, its kind, parameters (names, kinds, defaults; no annotation text) and docstring hash; `Store.__mro__` by name; every module-level name of `refmatrix.store` and its kind. `verbs`: `verb_schema()` and `verb_schema_hashes()`, the parity tables, `modgen --check`, CF2's manifest (`rmx version --json --cli`), the MCP tool list sorted (D18). `daemon`: each op table as an ordered (op, handler name) list; the `Daemon` surface as for `Store`. **Every dump is deterministic:** a default is written as a literal, or as its type's qualified name when it is not a literal, never a bare `repr` (which carries an object address), as 29.5a's click dump does (`tools/split_module.py` `val`); a mapping is sorted by key | every commit, against its parent | byte-identical |
| the surface: inventories 1 and 2 resolve on each core; every name that left is in the map; the names that appeared on a core are exactly its generated re-exports and mixin imports | every commit | all three hold |
| the tool: `check <parent>` | every move commit | exit 0 |
| **no pass flips:** `git hash-object` of every file in `_DERIVE_PASS_MODULES` | every commit | unchanged |
| the phase set: the family's guards, inventory 1's and 3's test files, `tests/test_split_module.py`, `tests/test_import_layering_census.py`, `tests/test_verb_parity.py`, `tests/test_fork_safety_reexec.py` | each phase's last commit | green, same E lines as the base run |
| generated config: `rmx install-hooks --check` at the phase's last commit and at the phase's base, in a throwaway HOME whose hook PATH resolves `rmx` to the branch's own console script (the interpreter that runs the gate, installed editable from the branch's checkout), so CF2's `runtime_manifest` answers in-process from the branch's click tree; never the deployed `~/bin/rmx` and never `rmx_bin_for`'s store binary. `scripts/gen-cli-tree.py --check` | each phase's last commit | `install-hooks --check`: the same exit code and the same lines at both shas (the throwaway HOME has no mod, so the agents' tool leg reports `mod-off` on both; equality, not a clean exit, is the claim: the split changes no generated config and no served command); `gen-cli-tree --check`: exit 0 |
| **the full suite** on `rmxtest7` | the base and the final sha | failures equal by (node id, E line); every base node id the same outcome; the new tests pass |
{#r4-gates}

- **The base run is 0.94.0's full suite** on merged `master` (L549, amending L510). If `git
  diff --stat <its sha> <base> -- src tests scripts` is not empty, the base is run again. A
  difference at the end is bisected by phase ends.
- A move commit edits no test except a file in inventory 3, and there only the path, key or
  glob that names the file (a census restricted to `store` reads the family). Any other edit
  means the move changed behaviour. {#r4-tests}
- **A census keyed on a file or a qualname passes when what it names is gone.** So each census
  in inventory 3 is re-pointed in the commit that moves what it reads, fails on its bypass
  planted in the new location, and its allow list names no dead site (a key such as
  `daemon:Daemon.serve_forever` whose unit moved). {#r4-reproof}
- **A red gate stops the phase.** The tool is fixed with a test and the commit regenerated; no
  commit is amended by hand. {#r4-red-stops}
- **A fix the move needs and the tool cannot make** (a coupling the map cannot express) is its
  own commit, before the move, with its own test, declared `kind: change`. It passes every gate
  against its parent, surfaces byte-identical included, and the summary lists it. A fix that
  would change a surface is not made: the phase drops ([[#r4-drop]]). {#r4-prep}
- **A phase that cannot be made equal is dropped whole:** its commits leave the branch, its
  module takes an exception row at its base size, and the summary says why. The other phases
  stand. {#r4-drop}
- 29.5a's one-copy probe stays green. {#r4-probe}

**R5, `store.py`** {#r5}

1. `class Store(<the ten mixins>)` in the map's order; 29.2's `TYPE_CHECKING`-only host is
   accepted as a mixin's base.
2. Every module-level name of `refmatrix.store` still resolves there; nothing before the class
   moves.
3. `_DERIVE_CODE_MODULES` gains the `store_*.py` files in one commit; `_DERIVE_PASS_MODULES` is
   not changed. The union hash changes once; only a stamp under an unmapped pass name compares
   against it (R0 9), and a non-zero count goes by [[#r9-restamp]] before this commit merges.
4. **The derive digest stays out** (L355 (b); L509 does not restore it): the byte-for-byte
   replay, the unchanged pass modules and the equal suite cover what it would show.
   {#r5-digest}

{#r5-list}

**R6, private names across families: out** (L355 (b)). The census waits for the ADR's
re-evaluation. {#r6}

Its derive-pass rows wait with it. {#r6-pass-rows}

**R7, the ceiling** {#r7}. The ceiling census ([[#censuses]]): no `src/refmatrix/**/*.py` over
3,000 lines, except rows in `tools/module_size_exceptions.json` (file, lines at the base, date,
reason, its [[#assessment-table]] row, owner). At the base the rows are every module R0 13
lists that is not split: today `ingest.py`, `instructions.py`, `handoff.py`, `telemetry.py`,
`verbs.py` or `daemon.py` if one failed R0, and any module that crossed during 0.94.0; each
owner is [[#exceptions]]. T8 runs on the base's real tree, so a module R0 13 missed fails it by
name. The freeze is strict (Q124 (2)): a change that needs lines in an
excepted file puts them in a sibling module or moves as many out. {#r7-list}

**Exceptions** {#exceptions}: what resolves each row. `ingest.py`: 29.2's normalised hash
removes criterion 6, and criterion 1 still fails, so its row ends with the composition decision
([[refmatrix/adr-0006-module-layout-and-layering#composition-later]]); `ingest_gmd.py`, if
it crossed, the same. `instructions.py`, `handoff.py`, `telemetry.py`, and `hooks.py` or
`memory_index.py` if one crossed: the same decision, or a registry they gain. A split module's
row: its failing criterion fixed, then a 29.5c spec.

**R8, the maps and the citation tool** {#r8}. This task builds the tool and runs it dry; the
pass that rewrites specs, registry rows and pins is [[task-29.6-citation-and-pin-repoint]]'s,
which consumes both (its header and step 4).

1. **The maps:** `tools/split_maps/store.json`, `verbs.json`, `daemon.json` (symbol, member,
   mixin), beside `cli.json`. `tools/split_maps/symbol_map.json` is generated from the four: one
   row per moved def and method (old file, symbol as cited, new module, mixin), the file 29.6's
   `--verify-map` reads; `docs/architecture/module-split-map.md` is generated from it.
   {#r8-maps}
2. **The tool:** `tools/repoint_citations.py`. It finds each `cli.py:NNNN`, `store.py:NNNN`,
   `daemon.py:NNNN` and `verbs.py:NNNN` in a not-completed spec under `workflow/plans/` and in
   `docs/`, resolves it at the oldest commit that added the exact token (`git log -G` with a
   digit boundary; not the spec's last change, not `git blame`), takes the def on that line at
   that commit, and writes it in [[#r8-citation-form]] through the maps. What it cannot place
   is listed, never guessed; pins (R0 14) are listed, never rewritten. `--dry-run` writes
   nothing; `--write` rewrites, and is 29.6's to run. {#r8-tool}
3. **Its fixtures are [[#ac-8]]** (T11).
4. **The dry run** over the merged tree is in the summary: per spec, what resolves (to which
   form), what does not and why, and the pins. No spec is rewritten by this task. {#r8-dry-run}
5. **29.6 owns the pass** and adds the tool's `--check`, `--check-diff` and `--verify-map`.
   Until it runs, a spec built after the split re-points its own citations and pins first
   ([[#r9-after]]); history is not rewritten. {#r8-pass}

{#r8-list}

**The citation form** (Q6): a symbol is cited as its callers reach it, through the core. A
method: `store.py::Store.link`, `daemon.py::Daemon.serve_forever`. A def the core still binds
(it stayed, or the generated re-export binds it, as every op is bound for the op tables):
`daemon.py::_op_link`, `verbs.py::memory_recall`. That form is true on both sides of the split:
a method still resolves on its class through the mixin, and the map's `symbols` key is exactly
that name (`Store.link`), giving its member and mixin (`store_links.py`, `_LinksMixin.link`, the
name `__qualname__` and rmx's code index show after the split). A def that left the core and is
not re-exported is cited where it is defined (`verbs_recall.py::context`); before the split its
core form (`verbs.py::context`) resolves through the map. A citation that names the defining
place of a method (`store_links.py::_LinksMixin.link`) also resolves, through the map's member
and mixin columns. A line citation (`store.py:NNNN`) resolves through the tool ([[#r8-tool]]),
which writes this form. {#r8-citation-form}

**R9, the window and the release** {#r9}

1. **Alone, first in 0.95.0** (L549, amending L510): after 0.94.0's release, on its full suite
   as the baseline; before 34.1 and the rest of 0.95.0; before row 7's build (L509). No open
   branch or clone edits `src/refmatrix/` while a phase runs; the lead announces it. A branch
   whose diff from `master` touches one of the three cores is merged first or named dead in the
   announcement, to be rebuilt on the split tree.
2. **What the work merged before the base changes**, taken as it stands there: {#r9-inflight}

   | File | Changed by | 29.5b |
   |---|---|---|
   | `verbs.py` | 6d (`rmx_bus_wait`, `bus_pub`'s origin); green-0930f (`writes_memory`, `MEMORY_WRITE_ACTIONS`, `refuse_storeless_verb_write`); 26.5 (`rmx_memory_organise`; `save_state`, whose result carries `organise`; the CLI-twin tables); 35.4 (`rmx_section`, its `CLI_MAP`, `CLI_ACTIONS`, `ACTION_DEFAULTS` rows) | split: `rmx_bus_wait` to `verbs_bus`, `rmx_memory_organise` to `verbs_memory`, `save_state` (the `rmx_save_state` verb) to `verbs_session` with 26.5's text, `rmx_section` to `verbs_graph`; the parity tables stay in the core; the store-less refusal goes by R2.8 and stays reachable on `refmatrix.verbs` (the CLI and `mcp.py` read it) |
   | `verbs_host.py` | 6d (`hub-wait`) | a member already; not moved, not edited |
   | `daemon.py` | green-0930r (writer-swapping ops refused during a cooperative ingest; the claims at `:4200`, `:7330`); fix-601 (`focus_observe`); 26.5 (`_run_ingest_gmd_body`'s `marker_roots`; one new write op on the bg pool, clearing named rows' GMD hashes) | split: each op carries its new text to its area member (26.5's op to `daemon_ops_catalog`); the shared refusal and `_run_ingest_gmd_body` go by R2.8 |
   | `store.py` | 26.5 (a named-rows form of `_clear_gmd_content_hashes`: `ids=`, memory rows only, the same `(cleared, skipped)` return) | to `store_derive` |
   | `memory_organise.py` (new, 26.5) | 26.5: the file work (plan, stage, moves, rollback, lock) | not split; under the ceiling census from the base (a new file gets no exception); it imports neither `cli` nor `verbs`, so L1 and L2 hold as they stand |
   | `handoff.py` (`finalize_save_state`), `discovery.py` (`discover_roots(include_caller=True)`, `root_from_projects_slug`), `memory_layout.py` (`memdir_of`, `MemdirRef`) | 26.5 | not split; `handoff.py`'s exception row takes its size at the base, after 26.5 |
   | `tests/test_global_memory.py` (`_STORELESS_EXEMPT`) | 26.5 (the verb's entry) | keyed by verb name, so a move needs no edit there; R0 3 checks whether the store-less guard reads `verbs.py`'s source |
   | `hub.py`, `bus.py`, `stm.py`, `hooks.py`, `hook_budget.py`, `mcp.py`, `cli/hub_cmds.py`, `cli/state_cmds.py`, `cli/removal_cmds.py`, `cli/memory_cmds.py`, `cli/ingest_cmds.py`, `cli/__init__.py` | 6d, fix-601, green-0930w, green-0930f, 26.5 | not split and not edited: they read the cores by attribute; under the ceiling census |
   | any of the four modules | 0.94.0's other items (6b's fix groups, CF2, 34.2, plan-35's 35.0 and 35.3, plan-33's 33.1 and 33.2) | taken as they stand; a def they add goes by its section's row and the summary lists it (R0 8) |

   **After the split:** 34.1 (moved to 0.95.0, L549) and row 7 are built on the split tree.
   Until 29.6 runs, a spec built after the split re-points its own line citations and its pins
   (R0 14; its rows in the dry run, [[#r8-dry-run]]) to the split tree in its first commit,
   before its RED, so a pin that points nowhere cannot pass silently; new citations use
   [[#r8-citation-form]] (Q6). {#r9-after}
3. **Released in 0.95.0** (L549): the full suite after the split is its gate ([[#r4-gates]]);
   0.95.0's release pass covers it; it deploys with 0.95.0. The deploy note: after
   the fast-forward the `store_*`, `verbs_*` and `daemon_*` files exist; restart every daemon,
   the hub and the model workers at once, by the `release-deploy` skill's steps (a process that
   imported an old core and then imports a new member fails); smoke checks `rmx version -v`,
   `rmx daemon status`, `rmx hub status`, `rmx verb run rmx_store_identity`,
   `python -m refmatrix.cli version`. The note also says that the union `code_hash` that
   `rmx derive status` prints (`cli/catalog_cmds.py:655`) changes once, because
   `_DERIVE_CODE_MODULES` gained the store's members, and that no pass verdict compares against
   it ([[#r5]] 3), so a changed value is not a stale store.

   **Stamps under an unmapped pass name (only if R0 9 counts any)** {#r9-restamp}. With a count
   of zero, which is expected, this and [[#ac-17]] do not apply. Otherwise the task stops before
   the store phase merges and reports the stores, the pass names and the counts. No stamp is
   rewritten, not through `stamp_derive` or the `derive_stamp` op (that writes a history row for
   a derive that never ran) and not by 29.2's rehash (which leaves an unmapped name untouched).
   The lead chooses a user-gated re-derive through `rmx reingest`, or a release whose note names
   the stamps that will read `behind_code`; R0 records whether this rmx still runs a pass of
   that name.

**The store event** {#r9-store-event}. Rewriting `store.py`, `daemon.py` and `verbs.py` in a
watched tree purges the dev tree's rows keyed on those paths (bug-107). plan-29 D23 = (a), in
29.5a's short form, the lead's: back up, count and export those rows from the backup, merge,
then count again once the sync is done: when the daemon reports no sync or ingest job and an
empty change queue, read twice a minute apart, with that status line recorded. Both counts and
the status line go in the merge commit. A deploy changes no fleet store.

**R10, docs** {#r10}: `PROJECT_PROFILE.md` `#layout`, `docs/ARCHITECTURE.md`,
`docs/SYSTEM.md`, `docs/INDEX.md`, `docs/architecture/ARCHITECTURE_INDEX.md`, and the `ch-bsd`
overlay and skill (`.claude/agents/ch-bsd.local.md`,
`.claude/skills/ch-bsd-local/SKILL.md`: "`verbs.py` (`@verb`)" becomes the `verbs` family), where
each names a moved concern.

## Files {#files}

| File | Change |
|---|---|
| `tools/split_module.py` | R3: the family map, `methods` mode, the import point, shared helpers, `dump` and `gate` per family |
| `tools/split_maps/store.json`, `verbs.json`, `daemon.json` | new: the published maps (R8) |
| `tools/split_maps/symbol_map.json`, `docs/architecture/module-split-map.md` | new, generated from the four maps (R8 1) |
| `tools/repoint_citations.py` | new: the citation tool, `--dry-run` and `--write` (R8 2) |
| `tests/test_repoint_citations.py` | new: [[#ac-8]]'s fixture repository, built by the test in a tmp git repo (T11) |
| `tools/module_size_exceptions.json` | new: R7's rows |
| `src/refmatrix/store.py` | the core; new `store_entities.py`, `store_memory.py`, `store_links.py`, `store_rank.py`, `store_fragments.py`, `store_vectors.py`, `store_removal.py`, `store_derive.py`, `store_partition.py`, `store_replay.py`; `_DERIVE_CODE_MODULES` gains them |
| `src/refmatrix/verbs.py` | if it passes R0: the core; new `verbs_recall.py`, `verbs_session.py`, `verbs_memory.py`, `verbs_hooks.py`, `verbs_bus.py`, `verbs_curation.py`, `verbs_graph.py`, `verbs_matrix.py`, `verbs_identity.py` |
| `src/refmatrix/daemon.py` | if it passes R0: the core; new `daemon_serve.py`, `daemon_replica.py`, `daemon_ops_ingest.py`, `daemon_ops_read.py`, `daemon_ops_graph.py`, `daemon_ops_catalog.py`, `daemon_ops_memory.py` |
| `tests/test_split_module.py`, `tests/test_import_layering_census.py`, `tests/test_derive_pass_identity.py`, `tests/test_fork_safety_reexec.py` | RED's T1-T10 (T11 is `tests/test_repoint_citations.py`, above) |
| inventory 3's test files | the path, key or glob that names a moved unit, nothing else ([[#r4-tests]]) |
| R0 11's places outside tests; R10's docs | re-pointed where they name a moved concern |
{#files-table}

**Not touched:** every `_DERIVE_PASS_MODULES` file (`ingest.py`, `ingest_gmd.py`,
`session_ingest.py`, `embedder.py`, `vectors.py`, `pagerank.py`, `consolidate.py`); `cli/`;
`mcp.py`; `hub.py`; `verbs_host.py`; `instructions.py`, `handoff.py`, `telemetry.py` (excepted,
not edited); the instruction units. {#files-not}

## Risks: the self-audit {#risks}

1. **SA-1 Ran it for real:** the full suite on `rmxtest7` at the base and the end; at deploy, the
   R9 smoke checks and a daemon restart on the new code (the lead's live check, backups
   first). {#risk-real}
2. **SA-2 Wiring:** T6 enters each family through what users call (a throwaway store, a real
   test daemon, `VERBS[name].run`); T10 imports the cores in a child process. {#risk-wiring}
3. **SA-3 Census:** R0's inventories 1-5, 11 and 12; inventory 3 includes the guards that read
   only `ast.Name` callees and the censuses restricted to one module, which a move would blind
   ([[#r4-reproof]]). {#risk-census}
4. **SA-4 Bounded:** no timeout, retry or budget changes. Each moved read of a core name costs
   one attribute lookup; R0 6 lists the ones inside loops for 0.95.0's profiling pass.
   {#risk-bound}
5. **SA-5 Busy is not absent:** no daemon path changes behaviour; the daemon's phase set runs
   inventory 1's files, which hold the real-daemon busy and held tests. {#risk-busy}
6. **SA-6 The guard can fire:** every guard has planted cases on a synthetic tree and in the
   real one (T7-T9); the ceiling census fires on an excepted file one line over its row.
   {#risk-guard}
7. **SA-7 Failures are loud:** a refused move exits 2 with one stderr line naming the unit and
   the reason; a gate names itself; a moved default that reads a later core name is refused,
   not left to fail at import (T2). The one silent failure mode is a process that imported an
   old core before the fast-forward and loads a new member after it: the deploy restarts every
   such process at once (R9 3). {#risk-loud}
8. **SA-8 Nothing handed off on paper:** each deferral has a home: the exception rows
   ([[#exceptions]]), the citation pass (29.6, with this task's tool and dry run, [[#r8]]), new
   citations' form (Q6), L2's shared primitives (ADR 0006 question 1), private names ([[#r6]]), the
   cost (0.95.0's profiling pass), the `VERBS` order (R0 12, Q7). {#risk-handoff}
9. **SA-9 The number measures the claim:** sizes are `wc -l` at the base and after each move;
   criterion 4 is the tool's `plan` projection, checked against the real file after the last
   move of its phase. {#risk-measure}
10. **SA-10 The test can fail for its reason:** RED's T1-T11 are seen failing at the base for
    the reasons in [[#red-list]]; T6 asserts the unit's `__module__`, so it cannot pass on an
    unmoved unit. {#risk-power}

{#risks-list}

## RED's list {#red}

RED writes these at the base, each seen failing for the reason it names; GREEN never changes
them. Tests extend `tests/test_split_module.py` and `tests/test_import_layering_census.py`
unless named.

| # | Test | Fails at the base because |
|---|---|---|
| T1 | `methods` mode on a synthetic core: a core name read as `<alias>.<name>` from a method; `self.<x>`, a parameter, a local and a comprehension variable named like a core def not rewritten; `@property`, `@staticmethod`, `@classmethod` kept; refusals of `super()`, `self.__x`, a class attribute, a method in two mixins | the tool has no `methods` mode |
| T2 | the import point, on a **mixed family**: a synthetic core with a class over one `methods` member and a table naming the defs of one `defs` member, both in one map; the tool moves each member by its own kind, places the class and the table after the block, and refuses a moved default that reads a later core name | no per-member kind, no such rule |
| T3 | a shared helper lands in one member; its sibling reads `<alias>.<name>`; the core re-exports it; the `symtable` re-check passes that and names a bare read | no such rule |
| T4 | `check` replays a 29.5a move commit (a regression case, passing), a `methods` move and T2's mixed-family moves, and names a hand edit planted in a moved method (`_st.` removed from one read) | no `methods` replay |
| T5 | `gate` per family names its surface on a planted change: a `Store` method's default, an op's handler, a verb's description, and on T2's mixed family both a mixin method's default and a table's handler; and the surface gate names an extra public name planted on a core. **Determinism:** each family's dump of an unchanged tree, made in two child processes, is byte-identical, with a default whose `repr` carries an address (an object instance) in the synthetic core | no dumps for the three families |
| T6 | **the patch still lands** (AC-3), per family, through the entry point users call: a Store method on a throwaway store; a verb through `VERBS[name].run`; an op through `daemon.call(root, op, ...)` to an **in-process** `Daemon(root)` served on a daemon thread (`threading.Thread(target=d.serve_forever, daemon=True)`, as `tests/fixtures/suite_health/case_inprocess_daemon.py` does), on a short `mkdtemp()` root, stopped through `OPS["stop"]` within `stop_grace_s()` (conftest's in-process registry checks it). The request crosses the real socket, `_handle` and the op table, and runs on the serve thread in the test's process, so a patch set in the test reaches it; a spawned daemon (`spawn_daemon_subprocess`) never sees the patch and is not used. For each name in inventory 1 that a moved unit reads: patch it on the core, invoke that unit, see the patched object, and the unit's `__module__` is its member. A name no moved unit reads has no probe; the summary lists it | the units are not in members |
| T7 | the member census per family, with a synthetic test that patches a re-export on the core (named with its test, name and member); the mixin census; the naming check over `src/refmatrix/` with a planted `select.py` | no such families or mixins |
| T8 | the ceiling census | seven modules over, no exceptions file |
| T9 | the derive tables | the store members are absent |
| T10 | `tests/test_fork_safety_reexec.py`, in a child process: `refmatrix.store:Store`, `refmatrix.daemon:OPS` and `refmatrix.verbs:VERBS` import under those names; `Store.__mro__` names the map's mixins; `python -m refmatrix.cli version` exits 0 | `Store` has no mixins |
| T11 | `tests/test_repoint_citations.py`: [[#ac-8]]'s cases on a fixture repository built in a tmp git repo: the first-writing commit, the reflow, the longer token, the three unresolved shapes, the pins, the citation form for a method and for a def that left the core, `--dry-run` writes nothing | no `tools/repoint_citations.py` |
{#red-list}

## Acceptance {#acceptance}

- **AC-1:** each gate and guard was run once on its planted break and failed, naming it (T1-T11's
  planted cases; T5 for the gates). Besides those, on scratch branches: a one-character edit to
  `pagerank.py` fails the pass-module gate; a test made to fail with a different E line fails
  the phase-set and the full-suite comparison; the ceiling's 3,001-line plant sits in a
  subpackage, so a non-recursive census would pass it and this one fails it. {#ac-1}
- **AC-2:** every commit passed its gates; the two full suites are equal as [[#r4-gates]] says;
  the summary lists the base failures and the same failures at the end (the runner's
  comparison by node id and E line). {#ac-2}
- **AC-3: the patch still lands** for every name in each family's inventory 1 (T6); the member
  census fails on a from-import and on a `global` (T7). {#ac-3}
- **AC-4** (29.5a, met): the entry points work as processes; bug-383's probe passes
  (`tests/test_fork_safety_reexec.py`). {#ac-4}
- **AC-5:** `Store` (and `Daemon` if split) are made of method-only mixins in the map's order;
  the mixin census passes on the tree and fails on each plant (T7, T10). {#ac-5}
- **AC-7, AC-13:** every guard of [[#censuses]] passes on the tree and fails on each planted
  case (T7, T8, T9). {#ac-7}
- **AC-8: the citation tool is ready and its dry run recorded** (T11, on a fixture repository
  the test builds in a tmp git repo). The tool:
  - rewrites a line citation to the right symbol, in [[#r8-citation-form]], when the def moved:
    a method to `<core>.py::<Class>.<method>`, a def the core no longer binds to its member;
  - **resolves at the commit that first wrote the citation:** a spec written at commit A cites
    `mod.py:10`, where line 10 held `def f` at A; the spec is edited at commit B on a different
    line, by which time line 10 holds `def g`; at `HEAD` it holds `def h`. The tool writes
    `::f`; resolving at B would write `::g` and at `HEAD` `::h`, and the fixture fails on either;
  - **follows a reflow:** at commit C the paragraph is re-wrapped so the token sits on another
    line of the spec, unchanged; the tool still writes `::f` (a `git blame` on the line would
    resolve at C);
  - **does not confuse a token with a longer one:** `mod.py:100`, added at a later commit D
    where line 100 holds `def k`, resolves at D (`::k`) and `mod.py:10` still at A (`::f`); a
    substring search (`-S'mod.py:10'`) would also hit D;
  - lists as unresolved a citation whose sentence names `f` while the resolved def is `g`; a
    token added at two commits where line 10 held different defs; a module-level line (no
    guess);
  - lists a qualified-name pin, an allow-list key on a core and a non-recursive glob as pins,
    never rewritten;
  - writes nothing under `--dry-run`.

  The dry run over `workflow/plans/` and `docs/` is in the summary ([[#r8-dry-run]]). No spec
  is rewritten by this task. {#ac-8}
- **AC-11:** the maps of [[#r8]] are published, and `refmatrix.store:Store`,
  `refmatrix.daemon:OPS` and `refmatrix.verbs:VERBS` import under those names in a child
  process (T10). {#ac-11}
- **AC-12: no check went blind.** Each test in inventory 3 is re-pointed in the commit that
  moves what it reads, fails on its own planted case in a member, and names no dead site
  ([[#r4-reproof]]; plant runs on scratch branches, as 29.5a's [[impl-task-29.5-cli-package#ac-1]]).
  {#ac-12}
- **AC-14:** the summary holds the assessment with `plan`'s projected sizes, criterion 5's
  reading, each exception row and its owner, the defs added since `25c4bc76` with their
  members, R0 6's loop reads and R0 12's order readers (the lead's read; no test). {#ac-14}
- **AC-15: no pass flips:** every `_DERIVE_PASS_MODULES` file byte-identical at every commit
  (the pass-module gate; T9's unchanged-table case); R0 9's count in the summary. {#ac-15}
- **AC-16: generated config holds:** at each phase's end, `rmx install-hooks --check` gives
  the same exit code and lines as at the phase's base, with the hook PATH's `rmx` being the
  branch's own console script, and `scripts/gen-cli-tree.py --check` exits 0 (the
  generated-config gate; its PATH rule is in [[#r4-gates]]). {#ac-16}
- **AC-17: stamps under an unmapped pass name** (only if R0 9 counts any): the task stopped
  before the store phase merged, the summary names the stores, pass names and counts, no stamp
  was rewritten, and the lead's choice ([[#r9-restamp]]) is recorded (the lead's read; no
  test). {#ac-17}

## Out {#out-of-scope}

- Splitting `ingest.py`, `instructions.py`, `handoff.py` or `telemetry.py`; any module that fails
  R0.
- `Store` or `Daemon` as composed objects
  ([[refmatrix/adr-0006-module-layout-and-layering#composition-later]]).
- The private-name census and its pass rows ([[#r6]]); the derive digest ([[#r5-digest]]).
- 29.6's pass over the specs, and the tool's `--check`, `--check-diff` and `--verify-map`
  modes ([[#r8-pass]]).
- Moving L2's shared primitives out of `verbs` (ADR 0006 question 1); the `handoff` and
  `telemetry` seam (29.3 slice h); the test regroup.
- Any behaviour change or bug fix; a formatter pass; editing `cli/`.

{#out-of-scope-list}

## Process and decisions {#decisions}

Phase 0 is a first build (the split tool's new modes, the citation tool and the guards), so RED and
GREEN are two `ch-builder` agents ([[#red-list]]; CLAUDE.md `#practice-stance`); GREEN then makes
every move. No mutation loop; 0.95.0's release pass covers it. Standing: plan-29 D16 (a core keeps
its module's name), D18 (sorted comparison, applied to `VERBS`), D19 (`refmatrix.store` stays a
module, `Store` one class), D21 (the store cut by method), D23 (short form), D24 (built); Q124; L350
(2); L532 (the eight questions below, each (a)); L549 (first in 0.95.0, alone). {#decisions-body}

## Open questions {#open-questions}

**Answered 2026-12-07 (L532, Q263-Q270): every one (a).** Kept for their reasons.

1. **A shared helper in `verbs` and `daemon`:** (a) it lives in one member and the others read
   it through the core alias (R2.8; ADR rule 6 allows it), so both cores can come in under
   3,000; (b) it stays in the core, as in `cli`, and both likely fail criterion 4. **Rec (a).**
   {#q1}
2. **`instructions.py`, `handoff.py`, `telemetry.py`, over the ceiling and not named by L509:**
   (a) assessed in this table, they fail criterion 1 and take exception rows (the freeze puts
   new code in sibling modules); (b) split by hand-chosen areas in 29.5b. **Rec (a).** {#q2}
3. **The phase order:** (a) `store`, then `verbs`, then `daemon` (L509's order; the module that
   needs both seams last), and a module failing R0 is not started without holding the rest;
   (b) by merge traffic (`verbs`, `daemon`, `store`). **Rec (a).** {#q3}
4. **Process:** (a) RED and GREEN for phase 0, GREEN alone for the moves; (b) one agent, as
   29.5a under L355 (c). **Rec (a)** (CLAUDE.md `#practice-stance`, a first build). {#q4}
5. **Re-land the ceiling census** cut by `2c57b794` (2026-11-30, process-only tests): (a) yes,
   for every module, as L509's "size guard"; (b) `cli/` only. **Rec (a).** {#q5}
6. **Row 7's specs, written during 6b:** (a) the lead's brief tells their authors to cite
   `module.py::symbol` (the form is [[#r8-citation-form]]), which the maps resolve after the split;
   (b) line citations, re-pointed by hand. **Rec (a).** {#q6}
7. **The `VERBS` order** ([[#fact-registry-order]]): (a) accept it, compared sorted (D18); other
   MCP clients see `tools/list` in a new order; (b) keep the order, which needs a code change.
   **Rec (a)**, if R0 finds no reader of the order. {#q7}
8. **The ADR 0006 amendment** proposed with this revision (the import point, the `daemon`
   family, the implementation line, the ceiling census's drift): (a) accept it with the spec;
   (b) send it to the user first. **Rec (a)**, since L509 already decided its substance. {#q8}

{#open-questions-list}
