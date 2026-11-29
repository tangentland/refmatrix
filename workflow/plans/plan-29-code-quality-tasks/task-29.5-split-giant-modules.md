---
gmd: "0.1"
id: task-29.5-split-giant-modules
title: "Task 29.5: cli.py becomes the package refmatrix/cli/ — tool-made moves, the suite equal before and after, two guards"
tags: [task, plan-29, refactor, cli, mechanical-move, census, adr-0006]
metadata:
  node_type: task
  status: drafting
  plan: plan-29-code-quality
  created: 2026-11-14
  updated: 2026-11-29
---

# Task 29.5: `cli.py` becomes the package `refmatrix/cli/` {#root}

> Plan: [[plan-29-code-quality]] ([[plan-29-code-quality#t5]]). **Scope: the `cli.py` move only**
> (the user, L355 (b)). Design: [[refmatrix/adr-0006-module-layout-and-layering]], its layering,
> one-copy and package rules. Process: L355 (c). User gate: the release.

rel: part-of -> [[plan-29-code-quality]]
rel: implements -> [[plan-29-code-quality#t5]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#package-rule]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#census]]
rel: depends-on -> [[tdd-governance]]
rel: reinforces -> [[feedback_clean_corpus_hides_a_dead_gate]]
rel: reinforces -> [[feedback_compare_failures_by_error_not_name]]

**History.** First written 2026-11-14 (L105-L115), rewritten to ADR 0006 on 2026-11-29 (L348,
L350, 966 lines), then cut to this page by L355 (b). Earlier versions are in git at `126c407c`.
{#amended-2026-11-26}

## Why {#why}

`cli.py` is 16,502 lines, and 20 of the 37 merges that touched `src/` since 2026-11-15 touched
it. Every pair of those 20 shares one file, so the tasks wait for each other. Replayed through
the map below, 87 of the 190 pairs still share a file: **54% of past `cli.py` collisions are
freed**. The core is touched by 9 of the 20 and stays the shared part. That is the reason for the
task. It closes one bug row (bug-383) and is not a bug-fix task. {#why-body}

## The facts that decide the shape {#baseline-facts}

1. **Tests patch the module, and code reads the patch through that module's globals** (188
   sites, 157 on `_root`). A moved command that bound `_root` by `from … import` would call the
   real one, silently. {#fact-patch}
2. **`cli.py` is run as a file.** The fork-safety re-exec passes `sys.argv`; as a package it runs
   `cli/__main__.py` as a script with `src/refmatrix/cli/` first on the import path, where a file
   named like a later import would shadow it. {#fact-argv}
3. **Under `-m` the CLI is loaded twice today.** Commands run in `__main__`; `handoff`'s and
   `telemetry`'s import of `refmatrix.cli` loads a second copy with its own
   `_partition_override` (bug-383). The four production spawn sites use `-m`. One copy afterwards
   is the single accepted behaviour change (plan-29 D24). {#fact-identity}
4. `cli.py` is in neither derive table, so no pass flips; no other `src/` file is edited.
   {#fact-derive}

## The map {#map-cli}

A callback goes to the member of its top-level click name. A helper goes with its only user; one
used by two members, by none, or patched by a test stays in the core. The builder computes the
map from the base sha; `session_cmds` is cut in four by change frequency (it took 12 of the 20).

| Member | Top-level click names |
|---|---|
| `cli/__init__.py` (the core) | `main`, `cli_entry`, `_reexec_for_fork_safety`, `_root`, `_store`, `_DaemonWriter`, `console`, module state; imports the members last |
| `cli/__main__.py` | new: `from refmatrix.cli import cli_entry`, then `cli_entry()` |
| `memory_cmds` | `memory`, `taxonomy` |
| `focus_cmds` / `state_cmds` / `scan_cmds` / `session_cmds` | `focus` / `save-state`, `recall-state`, `handoff` / `scan-prompt` / `session`, `task`, `cctree` |
| `grep_cmds` | `grep`, alone |
| `catalog_cmds` | `partition`, `replica`, `derive`, `repair-index`, `compact`, `compact-log`, `rebuild`, `checkpoint`, `dump-log`, `merge-verb-aliases` |
| `ingest_cmds` | `ingest`, `ingest-gmd`, `ingest-status`, `sync`, `reingest`, `tldr-warm`, `graphify-warm`, `init`, `import`, `export` |
| `daemon_cmds` | `daemon`, `queue`, `watch`, `log`, `cli-log`, `telemetry`, `fingerprint` |
| `hub_cmds` | `hub`, `bus`, `schedule`, `ui`, `projects`, `mcp`, `curator`, `refine` |
| `query_cmds` | `query`, `describe`, `neighbors`, `top`, `co-occur`, `stats`, `info`, `list`, `run`, `save-query`, `primer`, `tools-primer`, `pagerank` |
| `search_cmds` / `graph_cmds` / `vectors_cmds` | `context`, `recall`, `locate` / `link`, `unlink`, `add`, `canon`, `concept`, `coref`, `pairs` / `embed`, `search-dense` |
| `removal_cmds` | `forget`, `untrack`, `vacuum`, `prune-noise`, `noise`, `unnoise`, `protect`, `unprotect`, `audit-same-as` |
| `admin_cmds` / `learn_cmds` | `install-hooks`, `upgrade`, `version`, `rules` / `learn` |
{#map-cli-table}

## Requirements {#requirements}

**R0, before any move** {#r0}: from the syntax tree at the base sha, (1) every `refmatrix.cli`
attribute a test patches, string targets included; (2) every name a test or `src` module reads
through `refmatrix.cli`; (3) every place `cli.py` is named as a file: test path literals,
`module:qualname` keys, non-recursive walks of `src/refmatrix`, unit globs, `scripts/`, `docs/`;
(4) every outcome that differs today between `rmx <cmd>` and `python -m refmatrix.cli <cmd>`,
with the spawn site that can reach it. If a production spawn site relies on two copies, stop and
report.

**R1** {#r1}: ADR 0006 is the design; this spec restates none of its rules.

**R2, the package** ([[refmatrix/adr-0006-module-layout-and-layering#late-core-list]]) {#r2}:

1. A moved function reads a core name as `_cli.<name>` (`from refmatrix import cli as _cli`),
   and assigns module state through it. That is the one textual change a move makes. It covers
   every def, constant and piece of state in the core and every imported module in inventory 1.
2. A patched name does not move, even with one user. A moved name in inventory 2 gets one
   generated re-export line in the core.
3. A group and its subcommands share one member. A member never imports a sibling: a callback
   that invokes another member's callback writes `_cli.<name>`.
4. The substitution applies to free names only; a parameter or local named like a core def is
   never rewritten. A top-level name is defined in exactly one file of the package.
5. `cli/__main__.py` imports by absolute name. `refmatrix.cli:cli_entry` and the re-exec are
   unchanged. `cli.py` does not exist once the package does. No member's stem equals a
   standard-library or installed top-level name.

**R2b, imports point down** {#r2b}. `handoff`'s three names and `telemetry`'s read of `main`
are not moved by this task: their bodies read names tests patch on `refmatrix.cli`. {#r2b-stay}

| Guard (`tests/test_import_layering_census.py`, `tests/test_module_size_census.py`) | Passes on | Planted must-fail |
|---|---|---|
| **nothing outside `refmatrix.cli` imports it**, at module level or inside a function. Two entries, keyed by module and names: `handoff` (`_sync_memory_dir`, `_subject_link`, `_subject_upsert`) and `telemetry` (`main`), owner [[task-29.3-converge-shapes#slice-h]] | the tree | a third importer; a listed module taking an unlisted name; an entry that matches no import |
| **the engine does not import `verbs`**: a shrink-only ratchet, `graphread` 1, `handoff` 1, `recall` 1, `search` 3, `telemetry` 2 | the tree, and a lowered count | a count one higher; a sixth module; an import inside a function |
| **no `src/refmatrix/cli/*.py` is over 3,000 lines** | the tree | a 3,001-line member |
{#censuses}

**R3, every move is made by a tool** {#r3}. `tools/split_module.py` reads
`tools/split_maps/cli.json` (def → member) and writes the result: a def's lines and the comments
above it verbatim, then R2's substitutions from the syntax tree, and nothing else. Its tests
cover a parameter, a local, an enclosing local and a comprehension variable that shadow a core
name (not rewritten) and the same four free (rewritten). `--check <parent>` replays a commit and
compares `src/` byte for byte, and re-checks each move from the compiler's `symtable`, without
the tool's own scope logic. It refuses a `global` or a free name it cannot resolve.

**R4, commits and gates** {#r4}. Commit 0: the tool, the gates and the guards, each seen failing
on its planted case. Then `git mv cli.py cli/__init__.py` with `cli/__main__.py`; then one commit
per member, smallest first, in a littlebig clone.

| Gate | When | Must be |
|---|---|---|
| the click tree: a sorted structural dump of `refmatrix.cli.main` (types by qualified name, never `repr`) | every commit, against its parent | byte-identical |
| help text: `--help` of every path at a fixed width; `rmx tools-primer`; `scripts/gen-cli-tree.py --check` | every commit | byte-identical; exit 0 |
| the surface: every name in inventories 1 and 2 resolves on `refmatrix.cli`; every name that left is in the map | every commit | holds |
| the tool: `--check <parent>` | every move commit | exit 0 |
| the verify set: this task's tests, every test file that imports `refmatrix.cli`, the nine repo guards | after the rename, the first member and the last | green, same E lines as at the base |
| **the full suite** on `rmxtest7` | at the base sha and at the final sha | failures equal by (node id, E line); every base node id has the same outcome; the new tests pass |
{#r4-gates}

- The base run is this task's own baseline: it need not be clean, it must be equal.
- **The one-copy probe** ([[#fact-identity]]) is seen failing at the base and lands in the
  rename commit, which makes it pass. {#r4-probe}
- A move commit edits no test, except a file in inventory 3, and there only the path, key or
  glob that names the file. Any other edit means the move changed behaviour.

**R9, the window and the release** {#r9}. No open branch or clone edits `cli.py` while the task
runs; the lead announces it, and sessions on the dev tree reconnect `/mcp` after the merge.
`PROJECT_PROFILE.md` `#layout`, `docs/ARCHITECTURE.md` and `docs/SYSTEM.md` are corrected where
they name the file. The merge is a release with its own user go; the deploy note says that
`~/refmatrix/src/refmatrix/cli.py` is absent after the fast-forward, with the smoke checks
`rmx version -v` and `python -m refmatrix.cli version`.

**The store event** {#r9-store-event}. `cli.py` holds no store state: no schema, no stamp, no
derive table names it, and a deploy changes no fleet store. The dev tree's own store does hold
rows keyed on its **path**, and deleting the file from the watched tree purges them: 3 attached
learned rows and 1 protected entity when counted on 2026-11-14
([[measurement-learned-rows-cli-store-2026-11-14]]). So plan-29 D23 = (a) stays in its short
form, the lead's: back up, count and export those rows from the backup, merge, count again
after the sync, and write both counts in the merge commit.

## Acceptance {#acceptance}

- **AC-1:** each gate and guard was run once on its planted break and failed, naming it. {#ac-1}
- **AC-2:** every commit passed its gates; the two full suites are equal as [[#r4-gates]] says;
  the summary lists the base failures and the same failures at the end. {#ac-2}
- **AC-3: the patch still lands.** For every name in inventory 1, a probe patches it on
  `refmatrix.cli`, invokes a moved command that uses it, and sees the patched object called. A
  census fails on a member that binds a core name by `from refmatrix.cli import` and on one
  with a `global` for a core name. {#ac-3}
- **AC-4: the entry points work as processes.** `python -m refmatrix.cli version` exits 0, with
  and without the re-exec; the one-copy probe passes; the `rmx` script resolves `cli_entry`; a
  planted `cli/json.py` fails the naming check. bug-383 closes with the probe as its guard.
  {#ac-4}
- **AC-7, AC-13:** the three guards of [[#censuses]] pass on the tree and fail on each planted
  case. {#ac-7}
- **AC-11:** `tools/split_maps/cli.json` is the published symbol map (symbol, new member), and
  `refmatrix.cli:cli_entry` imports under that name in a child process. {#ac-11}
- **AC-12: no check went blind.** Each test in inventory 3 is re-pointed in the commit that
  moves what it reads and fails on its own planted case in the **new** location; the
  non-recursive walk in `test_task21_1_agent_usage_report.py` is made recursive. {#ac-12}

## Out {#out-of-scope}

Each is decided in ADR 0006 or an earlier version of this spec, is not built here, and is
re-evaluated after the mod (L355 (a)).

- The `store.py` split into mixins. {#r5}
- The store's concern map. {#map-store}
- Its module table. {#map-store-table}
- The derive digest and its golden. {#r5-digest}
- The private-name census and making cross-module `_names` public. {#r6}
- The derive-pass rows of that census. {#r6-pass-rows}
- The ceiling and exception rows for every module but `cli/`; assessing `daemon.py`, `verbs.py`,
  `ingest.py`, `telemetry.py`. {#r7}
- The citation tool; re-pointing specs, registry rows and unit fixtures that name `cli.py`. The
  map resolves them by hand until then. {#r8}
- The citation fixtures. {#ac-8}
- The bug census, the collision replay as a script, and every other R0 script.
- Phase 4: the test regroup and T1's steps (L353 is undone by L355).
- Moving `_root_from_projects_slug`, `handoff`'s three names or `telemetry`'s read down; any
  behaviour change or bug fix; a formatter pass; the old AC-5, AC-6, AC-8 to AC-10, AC-14 to
  AC-22.

{#out-of-scope-list}

## Process and decisions {#decisions}

One agent builds it, tests and moves, each test seen failing first; the lead reads the diff. No
RED/GREEN split, no mutation loop, no ch-bsd: a mechanical move is neither hook-runtime nor
store-writing code (L355 (c)). Standing decisions: plan-29 D16 (the core stays in
`cli/__init__.py`), D18 (the tree is compared as a sorted dump, not by insertion order), D23
(short form above), D24 (one copy under `-m`); Q124 (the ratchet; entries keyed by module and
names); L350 (2) (`session_cmds` cut in four). {#decisions-body}

## Open questions {#open-questions}

1. **Does D23's count and export stay for `cli.py`?** Recommended: **(a)** yes, in the short form
   of [[#r9-store-event]]: about four rows, minutes of the lead's time, and removal without a
   record is what the user's rule forbids. (b) Skip it: the file holds no store state.
2. **Where does it run in the six-item queue?** Recommended: **(a)** as soon as no open branch
   edits `cli.py`: after H1.c3 merges and before I1.g's GREEN starts, so that later work adds
   its commands to a member. (b) After window 2, as the queue lists it: every task before it
   that registers a command lands in the 16,502-line file first.

{#open-questions-list}
