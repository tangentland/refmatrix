---
gmd: "0.1"
id: refmatrix/adr-0006-module-layout-and-layering
title: "ADR-0006: Module layout and import layering: a file-size split under one namespace per family, imports that point down, and a 3,000-line ceiling"
tags: [adr, module-layout, layering, cli, store, verbs, import-census, module-size, plan-29]
metadata:
  status: Accepted
  created: 2026-11-29
---

# ADR-0006: Module layout and import layering {#root}

**Status:** Accepted 2026-11-29 (Q124 = a, L348) · **Date:** 2026-11-29 ·
**Implementation:** plan-29 task 29.5 (POP row 7) builds the `cli` package, the import census, one
copy under `-m` and the ceiling for `cli/` members (the user, L355 (b)). Decided here and **not
built before the mod:** `Store` as mixins, the private-name census, and the ceiling with its
exception rows for every other module; they are re-evaluated after it. The two layering
exceptions close in 29.3 slice h; path citations and unit globs follow in 29.6

`cli.py` and `store.py` are split into several files each, and nothing else about them changes.
Each stays **one namespace**: the name tests patch, the name callers import, and the name moved
code reads late by attribute. Imports point **down** through three layers (adapters, `verbs`,
engine); an import census holds the top edge, with two declared exceptions that each name an
owner. A `python -m refmatrix.cli` process has **one** copy of the CLI. No file under
`src/refmatrix/` is over **3,000 lines**, except dated exceptions that have an owner and cannot
grow. This ADR records the layout rules. It does not hold the module map, the move tool or the
gates: those are the 29.5 spec's.

rel: part-of -> [[refmatrix/adr-0000-adr-overview]]
rel: derives-from -> [[task-29.5-split-giant-modules#r1]]
rel: derives-from -> [[plan-29-code-quality#decisions]]
rel: specifies -> [[task-29.5-split-giant-modules]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#implementation]]
rel: depends-on -> [[project-profile#primitives]]
rel: derives-from -> [[spec-alignment-2026-11-26#rows-6-8-rulings]]
rel: related-to -> [[task-29.3-converge-shapes#slice-h]]
rel: related-to -> [[task-29.2-mypy-gate#r5]]
rel: related-to -> [[task-29.6-citation-and-pin-repoint]]

## Context {#context}

Two modules hold 29% of the package, and every 0.83.0 merge conflicted in one of them
([[plan-29-code-quality#why]]). The user set the target at about 3,000 lines per module
(plan-29 D3) and ruled how the three other large modules are treated (plan-29 D17, L106). The
29.5 spec was written at `f3709d2` on 2026-11-14; ruling L296 (8) makes this ADR the first step
of its rewrite ([[task-29.5-split-giant-modules#amended-2026-11-26]]). {#context-why}

### Measured at `baf932cf` (2026-11-29) {#measured}

Read from the tree's files with `ast`; nothing was imported and no store was opened. The
private-name and patch rows are the spec's own script
([[plan-29-spec-census]], `private_census.py`) run on this tree.

| Measure | Value |
|---|---|
| `src/refmatrix/*.py` | 80 files, 89,302 lines (90 files and 90,057 lines with `templates/` and `ui/`) |
| over 3,000 lines | `cli.py` 16,488; `store.py` 9,257; `daemon.py` 7,603; `verbs.py` 3,976; `ingest.py` 3,307 |
| nearest under it | `telemetry.py` 2,941 (59 lines under); `instructions.py` 2,593; `ingest_gmd.py` 2,579 |
| `cli.py` | 397 top-level defs; 4 `global` statements, all `_partition_override` |
| `store.py` | the class `Store`, with no base: 199 methods (65 private), 8,173 lines; 1,084 lines before it; 0 `super()`; 0 name-mangled attributes; no lock attribute |
| imports of `refmatrix.cli` from outside it | **3 sites in 2 modules**, all inside a function: `handoff.py:757`, `handoff.py:788`, `telemetry.py:1012` |
| imports of `refmatrix.verbs` from the engine | **8 sites in 5 modules**, all inside a function: `graphread.py:166`; `handoff.py:552`; `recall.py:1027`; `search.py:192`, `:226`, `:336`; `telemetry.py:127`, `:474` (9 sites in the same five modules at `f3709d2`) |
| `verbs` → `cli`, `verbs` → `mcp`, engine → `mcp` | 0, 0, 0 |
| `cli.py`'s own imports of `refmatrix` modules | 303 sites (290 inside a function): 66 to `verbs`, 1 to `mcp`, 233 to 47 engine modules (191 at `f3709d2`), 3 to the package |
| `-m refmatrix.cli` spawn sites in `src/` | 4 in 3 files: `daemon.py:7307`, `scheduler.py:131`, `ui/server.py:191`, `:578` |
| test patches on `refmatrix.cli` attributes | 188 sites, 13 names; 157 on `_root` |
| private names used across `src` modules | 94 sites, 66 (module, name) pairs, 31 files (76 / 55 / 24 at `f3709d2`) |
| top-level file stems equal to a standard-library module or to a top-level name installed in `.venv-eval` | 0 of 79 |
| `_DERIVE_PASS_MODULES` (`store.py:695`) | `ingest.py`, `ingest_gmd.py`, `session_ingest.py`, `embedder.py`, `vectors.py`, `pagerank.py`, `consolidate.py` |
{#measured-table}

### What forces the shape {#forces}

- **Tests patch a module, and the code reads the patch through that module's globals.** 157
  patch sites set `cli._root` before a command is called. A command moved to another file that bound
  `_root` by `from … import` would call the real one, with no error
  ([[task-29.5-split-giant-modules#fact-patch]]). {#force-patch}
- **Derive passes are stamped by file content.** One changed byte in a file named in
  `_DERIVE_PASS_MODULES` flips its passes to `behind_code` on every fleet store until 29.2's
  normalised hash ships ([[task-29.5-split-giant-modules#fact-derive]]). {#force-derive}
- **The CLI is loaded twice in a `-m` process today**
  ([[task-29.5-split-giant-modules#fact-identity]]). {#force-identity}
- **The engine already reaches upward**, at the 11 function-level imports in the table. Each is
  one half of an import cycle, broken by importing inside a function. {#force-upward}

## Decision {#decision}

### 1. A file-size split, not a decomposition {#split-not-decomposition}

The split changes which file a function's lines are in. It does not change what a module is.

- **`Store` stays one class**: one name, one import path (`refmatrix.store.Store`), one
  namespace (a method calls `self.<other>` whichever file either is in). Its methods are filed
  in sibling modules as method-only mixins; `refmatrix.store` stays a module (plan-29 D19,
  confirmed by the user, L113). {#store-one-class}
- **The split adds no lock and moves none.** `Store` holds no lock of its own today. One writer
  owns it, and the daemon serialises that writer with `_store_lock` at the op layer
  ([[project-profile#primitives]]). That stays the only lock. {#store-one-lock}
- **`refmatrix.cli` stays one namespace**: a package whose `__init__.py` is the core, with one
  module per command area beside it ([[#package-rule]]). {#cli-one-namespace}
- **Composition is a later decision.** A `Store` made of collaborating objects, each with its
  own state and interface, is not decided here. 29.2's writer `Protocol`
  ([[task-29.2-mypy-gate#r5]]) informs it. The split must not be read as that decision, and
  must not make it harder. So: {#composition-later}
  - a mixin holds methods only: no `__init__`, no state, no class attribute `Store` also
    defines, and no method name defined in two mixins;
  - a mixin is a filing unit, not an interface. Nothing outside the store family imports one,
    types against one, or instantiates one. The `Protocol` is stated against `Store`;
  - the concern map is published with the split (the spec's symbol map), so a later
    composition decision starts from an inventory and can regroup methods freely.

  {#composition-guards}

### 2. The layering {#layering}

Three layers, ordered by the direction an import may point:

| Layer | Modules | Role |
|---|---|---|
| adapters | `refmatrix.cli` (the package), `refmatrix.mcp` | parse, call down, print. A surface, never an implementation ([[project-profile#constraints]]) |
| capability | `refmatrix.verbs` (and `verbs_*`, if it is split) | one typed function per agent-facing capability |
| engine | every other file under `src/refmatrix/`: `store`, `daemon`, `hub`, `handoff`, `telemetry`, `instructions` and the rest, with `ui/` | what the program does |
{#layers}

- **L1: nothing outside `refmatrix.cli` imports `refmatrix.cli`.** Not `verbs`, not `mcp`, not
  the engine; not at module level and not inside a function. This is the rule R1 names ("the
  engine never imports `cli`"), stated for every layer below the adapter. {#rule-l1}
- **L2: the engine does not import `verbs`.** {#rule-l2}
- **An import may skip a layer downward.** `cli` importing an engine module is legal (233 sites
  today). The verb-first rule is the profile's constraint on where a capability is
  implemented; this ADR does not turn it into an import rule. The spec's private-name table
  marks each `cli` helper as logic or adapter, and that column is the inventory for moving logic
  down ([[task-29.5-split-giant-modules#r6]]). {#rule-skip}
- **A subprocess is not an import.** The four `-m refmatrix.cli` spawn sites in the engine are
  process boundaries and break no rule here. {#rule-subprocess}
- **A lazy import counts.** A function-level import is how every upward edge was added, so the
  census reads the whole syntax tree. {#rule-lazy}

#### The import census {#census}

One test walks every file under `src/refmatrix/` (recursively) and fails on a breach of L1 that
is not in its allow list. The list has exactly two entries, one per importing module:

| Importing module | Sites at `baf932cf` | Takes | Why it cannot move now | Owner |
|---|---|---|---|---|
| `handoff.py` | `:757`, `:788` | `_sync_memory_dir`; `_subject_link`, `_subject_upsert` | their bodies read names that tests patch on `refmatrix.cli` (`_root`, `_store`, `_memory_daemon_call`, `_resolve_partition`, `_memory_partition_default`, `_partition_override`), so they stay where those patches land | [[task-29.3-converge-shapes#slice-h]] |
| `telemetry.py` | `:1012` (`_command_groups`) | `main` | the fix hands the group names in from the CLI, which is a change to how the report is built, not a move; it goes with the handoff seam (L107) | [[task-29.3-converge-shapes#slice-h]] |
{#census-exceptions}

- An entry records the importing module, the names taken and an owner task id. Sites are found
  by symbol, not by line. {#census-entry}
- The census fails on: a third importing module; a name taken that the entry does not list; an
  entry whose owner does not resolve to a spec under `workflow/plans/`; an entry that matches
  no import in the tree. {#census-fails}
- The list only shrinks. Slice h takes it to empty; after that L1 has no exception.
  {#census-shrinks}
- **L2 is recorded in the same census as a ratchet.** The eight engine imports of `verbs` are
  listed per module with their count (`graphread` 1, `handoff` 1, `recall` 1, `search` 3,
  `telemetry` 2). A count may fall and may not rise, and no module joins the list. They take
  shared primitives that live in `verbs` for history's sake (`VerbError` and `VerbBusyError`,
  `parse_duration`, `classify_transport_error`, `resolve_session_source`, the hook-write
  helpers). The fix is to move those down to an engine module and re-export them from `verbs`.
  That is not 29.5's work and no spec owns it yet ([[#open-questions]] 1). {#census-verbs}

rel: specifies -> [[task-29.5-split-giant-modules#r2b]]

### 3. One copy of the CLI in a `-m` process {#one-copy}

- **Today:** `python -m refmatrix.cli` runs `cli.py` as the module `__main__`. When `handoff`
  or `telemetry` then imports `refmatrix.cli`, Python loads the file again as a second module
  with its own state (`_partition_override`, the caches). The `rmx` console script imports
  `refmatrix.cli` and has one copy. {#one-copy-today}
- **After the split:** `cli/__main__.py` imports `refmatrix.cli` by absolute name and calls
  `cli_entry`. A `-m` process has one copy, as every `rmx` process already has.
  {#one-copy-after}
- **This is an accepted behaviour change** (plan-29 D24, the lead, L107), and the only one in a
  task whose rule is none. Keeping two copies would mean importing the package a second time
  under another name on purpose. {#one-copy-accepted}
- **Guard:** before the first move, the spec's inventory lists every outcome that differs today
  between `rmx <cmd>` and `python -m refmatrix.cli <cmd>`, each with the spawn site that can
  reach it. If a production spawn site relies on a two-copy outcome, the task stops and raises
  it. A probe in a child process shows one copy after the rename. {#one-copy-guard}
- `refmatrix.cli:cli_entry` in `pyproject.toml` is unchanged, for both console scripts. The
  fork-safety re-exec is unchanged. {#one-copy-entry}

### 4. The package rule {#package-rule}

A **family** is a set of files that share one namespace: the package `refmatrix.cli`; the
module `store` with its `store_*` siblings; `verbs` with `verbs_*`, if it is split. Each family
has one **core**: the module whose name tests patch and callers import (`cli/__init__.py`,
`store.py`, `verbs.py`). {#family}

**The core is read late, by attribute:** {#late-core}

1. A member reads a core name as `<alias>.<name>` (`from refmatrix import cli as _cli`; `_st`
   for `store`). It never binds one with `from refmatrix.cli import <name>`. This covers every
   function, class, constant and piece of state the core defines, and every imported module
   that a test patches on the core.
2. Module state is assigned through the core (`_cli._partition_override = …`). No member holds
   a `global` statement for a core name.
3. A name that tests patch does not leave the core, even when one member is its only user.
4. A name that a test, another `src` module or another member reads stays reachable on the
   core, through one generated re-export block that equals the inventory.
5. The core imports its members last, in a fixed order. Registration is by that import.
6. A member never imports a sibling. A reference to a sibling's def goes through the core
   alias, resolved when the code runs.

{#late-core-list}

**What `_name` means:** {#private-names}

- **Inside a family** it means private to the family. A member reading `_cli._root`, or
  `_st._CONCEPT_SHIFT`, is using the underscore as intended. {#private-inside}
- **Across families** it means not importable. Every `src` → `src` use of another family's
  `_name` is listed by a census (recursive) and ends as one of: **public** (the name loses its
  underscore and gets a docstring that names its users), **moved** (to the user's layer or to a
  module both can import, when its body reads no patched name), **removed**, or **declared**
  with an owner task that must resolve. The list only shrinks. It stands at 94 sites at
  `baf932cf` and grew by 18 in fifteen days with nothing holding it. {#private-across}
- **A row that touches a derive-pass module is resolved without editing that module, or it is
  declared** ([[#force-derive]]). Its owners are
  [[task-29.3-converge-shapes#c-pass-rows]] and
  [[task-29.3-converge-shapes#c-pass-rows-held]]. {#private-pass-rows}
- Tests reading `src` privates are out of scope: they are counted, not resolved.
  {#private-tests}

**Names:** {#names}

- Members are named for their area: `cli/<area>_cmds.py`, `store_<concern>.py`,
  `verbs_<area>.py`.
- No file under `src/refmatrix/` or `src/refmatrix/cli/` has a stem equal to a
  standard-library module or to an installed top-level import name. After the re-exec, a
  spawned process runs with the entry file's directory first on its import path: that is
  `src/refmatrix/` today and `src/refmatrix/cli/` after the split
  ([[task-29.5-split-giant-modules#fact-argv]]).
- `src/refmatrix/cli.py` does not exist once the package does. A package and a module of one
  name resolve to the package, silently.

{#names-list}

rel: specifies -> [[task-29.5-split-giant-modules#r2]]
rel: specifies -> [[task-29.5-split-giant-modules#r6]]

### 5. The ceiling and its exceptions {#ceiling}

- **The ceiling is 3,000 lines** for every `src/refmatrix/**/*.py`, held by a census test.
  {#ceiling-rule}
- **No module the split produces is over it or holds an exception.** {#ceiling-split}
- **Any other module over the ceiling at the census's base commit is assessed** by six
  criteria, and then either split by the same tool and gates or given an exception row
  (plan-29 D17, the user, L106). All six must hold to split: {#ceiling-criteria}
  1. a seam exists that the tool can cut (registered functions, or a per-method map of one
     class);
  2. every name tests patch on the module stays in the origin module;
  3. no move commit needs a test edit beyond a path, key or glob that names the file;
  4. the result is under the ceiling;
  5. no approved, unbuilt spec is about to rewrite the seam;
  6. **the module is not named in `_DERIVE_PASS_MODULES`.** No derive-pass module is split in
     29.5.

  {#ceiling-criteria-list}
- **What the criteria settle at `baf932cf`:** `ingest.py` (3,307) fails criterion 6 and is not
  split. `daemon.py` (7,603) and `verbs.py` (3,976) are assessed on the tree the split leaves;
  the spec's rewrite re-reads criterion 5 against today's queue. `telemetry.py` is 59 lines
  under the ceiling and grew 115 in the three days since `f39f0742`: if it is over at the
  census's base, it is assessed like the others. {#ceiling-today}
- **An exception row** names the file, its line count when listed, the date, the reason, the
  assessment and an owner task that resolves. {#ceiling-exception}
  - An excepted file may not grow past its listed size. A change that needs lines there puts
    the new code in a sibling module, or moves at least as many lines out in the same change.
  - A listed size is raised only by a ruling, cited in the row.
  - A new file gets no exception.

  {#ceiling-exception-rules}

rel: specifies -> [[task-29.5-split-giant-modules#r7]]

## Consequences {#consequences}

- **Where new code goes after the split.** ADR 0007 binds "new code goes in new modules;
  `cli.py` gains only a thin registration" ([[refmatrix/adr-0007-instruction-architecture#implementation]]).
  Under this layout that reads: a new command is a callback in its area's `_cmds` module that
  parses, calls down and prints; its logic is a verb or an engine module; the core gains a name
  only when two members share it or a test patches it. `cli.py` grew 1,276 lines between
  `f3709d2` and `baf932cf` under the old reading. {#consequence-new-code}
- **29.6 re-points what names the old files.** Line citations in unbuilt specs, pins on
  qualified names, and the instruction units' path globs and fixtures name `cli.py` and
  `store.py` (four trigger units name `cli.py` in their fixtures at `baf932cf`). Between the
  split's merge and 29.6 they name a file that is not there; the window's announcement says so
  ([[task-29.5-split-giant-modules#r8]]). {#consequence-296}
- **Each phase's merge is a store event** (plan-29 D23 = a, the user, L115). Deleting `cli.py`
  from a watched tree and rewriting `store.py` purges the learned and protected rows keyed on
  those paths. They are counted, exported in full from a backup, and the loss is recorded
  ([[task-29.5-split-giant-modules#r9-store-event]]). This ADR adds nothing to that procedure.
  {#consequence-store-event}
- **The equality gate stays checkable.** 29.5 keeps its suite-equality gate (L244, Q73 = a);
  the spec decides its route. The layout's part is that no test has to change for a move: every
  patch target, import path and entry point keeps its name, so node ids are the same on both
  sides of every comparison. A layout rule that forced a patch-target rename would break that.
  {#consequence-g5}
- **No derive pass flips.** No file named in `_DERIVE_PASS_MODULES` is split, renamed into or
  edited for a public name in 29.5. {#consequence-derive}
- **The spawn shadow surface shrinks.** A spawned `-m` process puts `src/refmatrix/cli/` first
  on its import path in place of `src/refmatrix/` and its 79 stems. {#consequence-shadow}
- **Costs.** Moved code carries `_cli.` or `_st.` in front of core names. The `cli` core stays
  large, because every patched and shared name lives there. `Store`'s method resolution order
  becomes part of the design, and a census has to keep the mixins from overlapping. The
  profile's and the docs' `cli.py` references go stale at the merge and are corrected by the
  spec's doc step. {#consequence-costs}

## Alternatives considered {#alternatives-considered}

1. **Composition now** (`Store` as collaborating objects; the CLI as independent command
   packages). Rejected for 29.5: it changes behaviour surfaces (state ownership, the writer
   interface, 188 patch targets) inside a diff that is meant to say nothing, so no equality
   gate could check it. It also needs 29.2's `Protocol`, which is built after the split. The
   mixin rules keep it open. {#alt-composition}
2. **No ceiling** (split the two files and stop). Rejected: `cli.py` grew 8% in fifteen days
   while a spec to split it was approved. Without a census the split is undone one merge at a
   time, and `telemetry.py` is 59 lines from crossing. {#alt-no-ceiling}
3. **A ceiling with no exceptions** (split `daemon.py`, `verbs.py` and `ingest.py` in 29.5
   whatever the criteria say). Rejected by the user's D17: splitting `ingest.py` flips two
   passes on every fleet store in a release that has no rehash. {#alt-no-exceptions}
4. **A separate `_core.py` that tests are re-pointed to, or core names imported into each
   member.** Rejected (plan-29 D16): the first edits 188 test sites in the same commit as the
   code they check; the second makes the patches miss silently. {#alt-core-module}
5. **`store` as a package.** Rejected (plan-29 D19): `refmatrix.store` keeps its `__file__`, so
   the module-level patches, the path literals and the derive hash's "beside `store.__file__`"
   rule keep working. {#alt-store-package}
6. **Strict adjacency** (`cli` may import only `verbs`). Rejected as a rule for now: 233 import
   sites break it today. The direction rule is the one a census can hold from the first day.
   {#alt-strict}
7. **Keep two CLI copies under `-m`.** Rejected (plan-29 D24): see [[#one-copy-accepted]].
   {#alt-two-copies}

## Not decided here {#not-decided}

The module maps and line counts; the move tool and its checks; the gates and the route of the
suite runs (Q106); the test regroup (Q107, its own step); the citation pass (29.6); whether
`verbs.py` passes its assessment. Each is the 29.5 spec's or its named task's.
{#not-decided-list}

## Open questions {#open-questions}

1. **Who owns L2's eight sites?** L2 and its ratchet go beyond the list R1 gave this ADR; they
   are here because "`cli` → `verbs` → engine" is not true of the tree without them.
   Recommended: the ratchet in [[#census-verbs]] lands with 29.5's census, and a new 29.3 slice
   (beside slice h) moves the shared primitives down and takes the list to empty. The count is
   not rising (9 at `f3709d2`, 8 now), so the owner is not urgent; without the ratchet the rule
   in [[#rule-l2]] is prose. The alternative is to strike L2 and state the layering as the
   `cli` edge only.
2. **The exception freeze against specs that add to `daemon.py`.** [[#ceiling-exception-rules]]
   reads D17's "holds them at their current size" strictly. Recommended: keep it strict, so
   that specs adding daemon ops put them in a sibling module that registers into the op table;
   the spec's rewrite confirms the op table allows that, or the lead rules a listed size.

**Answered 2026-11-29 (Q124 = a, L348):** both as recommended, with questions 3 (bug-383 logged) and 4
(census keyed by module + names) from the authoring report also as recommended.

{#open-questions-list}

## Amendment 2026-12-07: the remainder of 29.5 {#amendment-2026-12-07}

**In force** since 2026-12-07 (L532, Q270 = a); proposed by the ADR's owner with the 29.5b revision of the spec (L509, L531), in force from
the approval of that spec ([[task-29.5-split-giant-modules#q8]]). The decision above stands;
this changes when it is built and makes five points precise. {#amend-status}

rel: amends -> [[#late-core-list]]
rel: amends -> [[#family]]
rel: amends -> [[#ceiling-today]]
rel: derives-from -> [[task-29.5-split-giant-modules#assessment]]
rel: specifies -> [[task-29.5-split-giant-modules#r2-import-point]]

1. **Implementation.** L509 builds what the status line held for after the mod: `Store` as
   mixins, the ceiling with its exception rows for every module, and D17's assessment, in
   29.5b, released in 0.94.0 before row 7's build. The private-name census stays unbuilt.
   {#amend-implementation}
2. **The import point** (rule 5 of [[#late-core-list]]). The core imports its members after
   every core statement they read when imported, and before every core statement that reads a
   member's name when the core is imported: a `class` whose bases are mixins, a table that
   names moved functions. Those statements follow the members block in their original order;
   nothing else in a core moves. In `store.py` the block sits just before `class Store`, the
   file's last statement. {#amend-import-point}
3. **`daemon` is a family** ([[#family]]) if it passes its assessment: `daemon.py` and its
   `daemon_*` siblings, alias `_dm`. `Daemon`'s mixins follow [[#composition-guards]] as
   `Store`'s do; those rules hold for every class a family files by method. {#amend-daemon}
4. **Criterion 1** ([[#ceiling-criteria-list]]) lists the seams: a registry, or one class's
   methods. A module of plain functions has neither and takes an exception row; cutting it by
   chosen areas would be the decomposition [[#split-not-decomposition]] defers.
   {#amend-criterion-1}
5. **Drift.** [[#ceiling-rule]] says a census holds the ceiling. None does at `25c4bc76`: the
   `cli/` census was cut with the process-only tests on 2026-11-30 (`2c57b794`), and the one
   for every module was never built. 29.5b re-lands it. [[#ceiling-today]] is out of date:
   seven modules are over at `25c4bc76` (`store.py`, `daemon.py`, `verbs.py`, `ingest.py`,
   `instructions.py`, `handoff.py`, `telemetry.py`); the spec's assessment replaces it.
   {#amend-drift}

{#amend-list}
