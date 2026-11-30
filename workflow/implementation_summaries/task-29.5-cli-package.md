---
gmd: "0.1"
id: impl-task-29.5-cli-package
title: "Task 29.5 lean: cli.py becomes the package refmatrix/cli/, every move made by tools/split_module.py"
tags: [implementation-summary, plan-29, cli, module-split, adr-0006, task-29.5]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-11-30
---

# Task 29.5 lean: the `cli.py` package move {#root}

rel: implements -> [[task-29.5-split-giant-modules]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#package-rule]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#census]]
rel: implements -> [[refmatrix/adr-0006-module-layout-and-layering#one-copy]]
rel: reinforces -> [[feedback_clean_corpus_hides_a_dead_gate]]
rel: reinforces -> [[feedback_compare_failures_by_error_not_name]]

Builder `build-295`, clone `/Volumes/littlebig/refmatrix-295`, branch `task-29.5-cli-package`,
base master `a91039ba`. The shas, lane logs and tallies are in [[#commits]] and
[[#suites]]. {#lead}

## What shipped {#shipped}

| Where | What |
|---|---|
| `src/refmatrix/cli/__init__.py` | the core (D16): `main`, `cli_entry`, the re-exec, `_root`, `_store`, `_DaemonWriter`, `console`, module state, every patched name and every name two members share; 2,324 lines |
| `src/refmatrix/cli/__main__.py` | `from refmatrix.cli import cli_entry`, then `cli_entry()` (D24: one copy under `-m`) |
| `src/refmatrix/cli/<area>_cmds.py` | 17 members, smallest 121 lines (`learn_cmds`), largest 2,272 (`memory_cmds`) |
| `tools/split_module.py` | `plan`, `move`, `check <parent>`, `gate <parent>`, `dump`, `naming` |
| `tools/split_maps/cli.json` | the published symbol map: 346 symbols to 17 members, the order, inventories 1 and 2, and why each of 84 names stays in the core |
| `tests/test_split_module.py` | the tool's scope cases, refusals, `--check`, the naming rule, and AC-3's patch probes |
| `tests/test_import_layering_census.py` | L1 census, L2 ratchet, the member census (AC-3), each with planted cases |
| `tests/test_module_size_census.py` | no `cli/*.py` over 3,000 lines, with a planted 3,001-line member; lands after the last move ([[#census-placement]]) |
| `tests/test_fork_safety_reexec.py` | AC-4: `python -m refmatrix.cli version` with and without the re-exec, the console scripts in a child, the one-copy probe |

{#shipped-table}

## R0: the four inventories, from the syntax tree at `a91039ba` {#r0}

1. **Patched on `refmatrix.cli`** (tests, string targets included): 13 names, 189 sites in 66
   files: `_root` 157; `_partition_override` 8; `_resolve_partition` 6;
   `_reexec_for_fork_safety` 3; `_store` 3; `main` 3; `_grep_stdin_addendum` 2;
   `_memory_partition_default` 2; `_global_recall_rows`, `_memory_daemon_call`,
   `_memory_intent`, `_reader_store`, `_should_via_replica` 1 each. None moves (R2.2). No patch
   site used a dynamic name (0 unresolved). {#r0-1}
2. **Read through `refmatrix.cli`** (tests and `src`): 70 names, 522 sites in 142 files. `src`
   reads: `handoff` (`_sync_memory_dir`, `_subject_link`, `_subject_upsert`), `telemetry`
   (`main`). `subprocess` does not resolve on `refmatrix.cli` at the base either (one test
   string), so the surface gate skips it (`absent_at_base`). The full list is the map's
   `read`. {#r0-2}
3. **`cli.py` named as a file:** `test_task21_1_agent_usage_report` (non-recursive walk of
   `src/refmatrix`, made recursive at the rename, AC-12); `test_task21_1_pointer_lifecycle`,
   `test_task3_7_graph` (read `cli.py`; a package glob at the rename);
   `test_task3_7_remedy_r1` (reads `_resolve_partition`, which stays: `cli/__init__.py` at the
   rename); `test_deferrals_clean` (two allow rows keyed by path: `cli/__init__.py` at the rename,
   `cli/focus_cmds.py` and `cli/grep_cmds.py` at those moves); `test_grep_output_shape`
   (reads `cli.__file__`; the package's files at the `grep_cmds` move);
   `test_bug212_r4_red` (`module:qualname` keys `cli:_store_rw`, `cli:compact`:
   `cli.__init__:` at the rename, `cli.catalog_cmds:compact` at that move);
   `test_brief_surfaces` (`conftest.source_of(cli_mod, "memory_brief")` slices the module's
   file: `cli_mod.memory_cmds` at that move, then a glob over the package's files at `0a4eee00`,
   so a later move cannot blind it). The last two were missed by the first grep (a
   `cli:` key and a module object, not `cli.py`) and found by verify shards (`295-rename-v0`, E
   `FileNotFoundError: ... src/refmatrix/cli.py`; `295b-last-v0`, E "no top-level def
   memory_brief in .../cli/__init__.py"); the branch was rebuilt each time so every re-point
   sits in the commit that moves what it reads. Unit fixtures that
   name `cli.py` (`test_instruction_units`, `.claude/triggers/*`) and prose mentions are R8's,
   out of scope. `scripts/` names no `cli.py` path (one docstring); `docs/` is R9. {#r0-3}
4. **Outcomes that differ today between `rmx <cmd>` and `python -m refmatrix.cli <cmd>`**, with
   the spawn sites: {#r0-4}
   - two copies: under `-m -p X`, `handoff.finalize_save_state` (reached only by
     `verbs.save_state`: `rmx save-state` and the PreCompact path) imports a second CLI copy,
     whose `_sync_memory_dir` / `_subject_*` resolve the partition without X (bug-383).
     `telemetry._command_groups` (`telemetry --context`) reads only the tree's shape: same
     result from either copy.
   - the four production `-m` spawn sites run: `daemon.py:7323` `[-p P] daemon start`;
     `scheduler.py:131` one of `sync`, `embed`, `vacuum`, `checkpoint`, `ingest .`,
     `curator scan` (`ALLOWED_OPS`); `ui/server.py:191` `init`, `install-hooks --apply`,
     `daemon launchctl install`; `ui/server.py:578` `ingest`, `embed`, `sync`, `vacuum`,
     `checkpoint`, `reingest` (group flags cannot follow the op). None reaches
     `finalize_save_state`; the daemon does not call it (no `save_state` in `daemon.py`).
     **No production spawn site relies on two copies: R0 does not stop.**
   - `sys.argv[0]` is `cli.py` under `-m` (after the re-exec, a script); `launchctl._rmx_path`
     refuses it, before and after (`__main__.py` is not `rmx` either).

## The map and what stays {#map}

The tool computes the map from the tree (`split_module.py plan`, reproduced byte for byte from a
fresh read of the click tree): a callback goes to the member of its top-level click name, a
helper to its only user transitively, and a name used by two members, by none, by the core, or
patched stays. 84 names stay; their reasons are the map's `core_reasons`: used by the core 33,
the core table 12, patched 12, used by 2 to 7 members 20, R2b 3, a `global` statement 4. {#map-body}

- **`reingest` stays in the core**, though the table lists it in `ingest_cmds`: its nested
  `_clear` holds `global _partition_override`, and the tool refuses a def with a `global`
  (R3). The same holds `_reingest_embed`, `_apply_memory_partition_default` and `main`. {#map-reingest}
- The re-export block carries inventory 2 plus five names the core reads from a member
  (`embed_cmd`, `ingest`, `ingest_gmd`, `session_ingest_cmd`, `sync`, all called by the core's
  `reingest`). No member reads a sibling's name. {#map-reexport}

## Commits {#commits}

| sha | commit | gates (`split_module.py gate <parent>`) | `check <parent>` |
|---|---|---|---|
| `a4d40c2d` | commit 0 RED: tool tests, map, layering census, entry tests; the tool without its scope logic | equal to `a91039ba` | n/a |
| `aeca1865` | commit 0: the tool's scope logic and `global` refusal | equal | n/a |
| `21c7b57f` | the generated block's marker fits 100 columns | equal | n/a |
| `7a506bb7` | rename + `__main__.py` + one-copy probe + inventory 3 re-points | equal | n/a (not a move) |
| `42ea2163` .. `336803d8` | moves 1-17, smallest first: `learn_cmds`, `removal_cmds`, `graph_cmds`, `scan_cmds`, `vectors_cmds`, `admin_cmds`, `search_cmds`, `state_cmds`, `session_cmds`, `query_cmds`, `hub_cmds`, `focus_cmds`, `ingest_cmds`, `catalog_cmds`, `daemon_cmds`, `grep_cmds`, `memory_cmds` | each equal to its parent | each: "HEAD equals the replay of its move on HEAD~1; symtable clean" |
| `d880e854` | the 3,000-line census of `cli/` | equal | n/a |
| `0b56de1b` | R9 docs | equal | n/a |
| `dbc8750d`, `6498cf15` | the gate reads the pre-rename core and takes `--head`; a refusal is one stderr line, exit 2 | (tools only) | n/a |
| `890bf8b3`, `508b7033` | this summary; the full-suite comparison | (docs only) | n/a |
| `0a4eee00` | `test_brief_surfaces` reads `memory_brief` from whichever `cli/` file defines it (the lead) | (tests only) | n/a |

The gate also holds end to end: `gate a91039ba --head` the R9 commit reads "equal" (click
tree, help text of all 231 paths at width 100, `tools-primer` markdown and JSON, the surface,
`gen-cli-tree --check`). A move commit edits no test but the inventory 3 re-point its message
names (`focus_cmds`, `catalog_cmds`, `grep_cmds`, `memory_cmds`). {#commits-gates}

**Three earlier builds are kept** (never deleted); the lane evidence on them carries over by
tree identity, checked with `git diff --stat`. `task-29.5-cli-package-v1` lacked
`test_bug212_r4_red`'s re-point (found by the rename's verify shard, `295-rename-v0`, E
`FileNotFoundError: ... src/refmatrix/cli.py`). `-v2` held the size census in commit 0, where it
failed every verify set until the last move ([[#census-placement]]). `-v3` lacked
`test_brief_surfaces`'s re-point (found by the last member's verify shard, `295b-last-v0`, E
"no top-level def memory_brief in .../cli/__init__.py": `conftest.source_of` reads the module's
file). Each rebuilt commit's tree equals its earlier twin less the census file (before
`d880e854`) and, from move 17 on, plus the one-line `test_brief_surfaces` re-point. Scratch
branches (not for merge): `scratch-295-onecopy-red`, `scratch-295-plant-l1l2`,
`scratch-295-plant-check`, `scratch-295-plant-gates`, `scratch-295-plant-members`,
`scratch-295-plant-bug212`, `scratch-295-plant-brief`. {#commits-builds}

**Where the size census lands (a departure from R4's commit 0).** The core is over 3,000 lines
from the rename until the last member leaves it (16,503 at the rename, 4,596 before
`memory_cmds`, 2,324 after). In commit 0 the census failed the rename's verify set
(`295-rename-v2` at `cb88d71b`: `test_no_cli_member_is_over_the_ceiling`), so it lands in
`d880e854`, right after move 17, where it passes on the tree. Its planted 3,001-line member and
the planted member in the tree ([[#ac-1]]) show it can fail. {#census-placement}

## Gates and guards: each run once on its planted break (AC-1, AC-7, AC-13) {#ac-1}

| Gate or guard | Planted break (scratch sha) | What it said |
|---|---|---|
| the tool's scope logic (R3) | the tool without it, `a4d40c2d` (lane `295b-red`; first seen at its `-v1` twin `d5fcbb74`, lane `295-c0-red`: 10 failed, 17 passed) | `assert ('return helper(1)' in '...def f(helper):\n    return _cli.helper(1)\n')` (a parameter rewritten); `DID NOT RAISE` for the `global` case |
| `check <parent>` | `_cli._root()` hand-edited to `_root()` in `learn_cmds`, `f8fd9569` | `learn_cmds.py: HEAD differs from the replay`; `global _root left bare`; `core name _root read bare` |
| the click tree, help text, `tools-primer`, `gen-cli-tree --check` | one help string changed, `0ed5b88e` | `GATE the click tree: not byte-identical`; `GATE help text`; `GATE rmx tools-primer`; `GATE scripts/gen-cli-tree.py --check: exit 1` |
| the surface | `_DaemonWriter` renamed in the core, `0ed5b88e` | `inventory names no longer on refmatrix.cli: ['_DaemonWriter']`; `names left the core outside the map: ['_DaemonWriter']` |
| L1 census | `from refmatrix import cli` in `hub.py`, `080c4d48` (lane `295-plant-l1l2`) | `hub.py:1478: imports refmatrix.cli (an importer not on the allow list)` |
| L2 ratchet | `from refmatrix import verbs` inside a function in `store.py`, `080c4d48` | `store.py: 1 imports of refmatrix.verbs, ratchet 0 (a module joining the list)` |
| member census (AC-3) | `from refmatrix.cli import _root` and `global _partition_override` in `learn_cmds`, `9f49bb66` (lane `295-plant-members`) | `learn_cmds.py:11: binds from the package (refmatrix.cli import _root)` |
| size census (AC-13) | a 3,001-line `cli/big_cmds.py`, `9f49bb66` | `big_cmds.py: 3001 lines, over the 3000-line ceiling` |
| naming (AC-4) | `cli/json.py`, `9f49bb66` | `.../src/refmatrix/cli/json.py: stem 'json' is a standard-library or installed name` |
| the one-copy probe (AC-4) | the base tree, `a1a081f9` (lane `295-onecopy-red`) | `two copies of the CLI in a -m process: refmatrix.cli._partition_override is None after -p probe-part (.../src/refmatrix/cli.py ran as __main__)` |

Each test of the guards also plants its cases on a synthetic tree in the test itself (3 L1,
2 more L1, 3 L2, a lowered count passing, 4 member cases, the 3,001-line member).

**AC-12, inventory 3 in its new location** (`9f49bb66`, lane `295-plant-members`, 15 failed of
217; the `task3_7_remedy_r1` and two `task3_7_graph` behaviour failures are the resolver
plant's collateral): `test_grep_output_shape` `a second rg/grep command builder reappeared`
(`assert 2 == 1`); `test_task21_1_pointer_lifecycle` `('learn_cmds.py', '_plant_prompt')`;
`test_task3_7_graph` `learn_cmds.py:_plant_timeline:140 except: pass`;
`test_task3_7_remedy_r1` `cli._resolve_partition and verbs.project_partition share no
resolver`; `test_task21_1_agent_usage_report` `learn_cmds.py: reads the logs but never calls
row_provenance` (the walk is recursive); `test_deferrals_clean`
`src/refmatrix/cli/learn_cmds.py:145: 'TODO without a plan id'`; `test_bug212_r4_red` (a raw
`duckdb.connect` planted in `learn_cmds`, `036f31a2`, lane `295-plant-ac3-bug212`):
`cli.learn_cmds:_plant_open [raw] (line 126)`; `test_brief_surfaces` (`Store(` planted in the
moved `memory_brief`, `13c14da8`, lane `295-plant-brief`): `the CLI must not construct a Store`. {#ac-1-body}

## Seen failing: the five tests the merge check (R057) named {#seen-failing}

One line per test, full node id, its E line, the sha it failed at and the lane log. The first
three were seen failing after the merge, each on one mutant on a throwaway branch of the head
`940f0626`, with only `tests/test_split_module.py` run (the lead, 2026-11-30); the last two are
copied from the plant runs in [[#ac-1]]. {#seen-failing-lead}

- `tests/test_split_module.py::test_the_symtable_recheck_names_a_wrong_rewrite` E `AssertionError: []` (all 3 cases; `symtable_check` always returns `[]`, `19bcdfc4` on `scratch-295-mut-recheck-pass`, lane `295-mut-recheck-pass`: 3 failed, 24 passed) {#sf-names-wrong}
- `tests/test_split_module.py::test_the_symtable_recheck_passes_a_right_rewrite` E `AssertionError: assert ['MUTANT: the...always flags'] == []` (both cases; `symtable_check` always flags, `6efb9c90` on `scratch-295-mut-recheck-flag`, lane `295-mut-recheck-flag`: 6 failed, 21 passed, `test_check_passes_a_tool_made_move_and_names_a_hand_edit` among them) {#sf-passes-right}
- `tests/test_split_module.py::test_a_partition_flag_reaches_the_moved_command` E `assert (True and (None,) == ('probe-part',)` (the moved `derive denotes` reads `RMX_PARTITION` instead of `_cli._partition_override`, `88344d69` on `scratch-295-mut-partition-default`, lane `295-mut-partition-default`: 1 failed, 26 passed) {#sf-partition-flag}
- `tests/test_split_module.py::test_the_naming_check_names_a_stdlib_stem` E `assert ['/Users/rmxt...stalled name'] == []` ("Left contains one more item: \".../src/refmatrix/cli/json.py: stem 'json' is a standard-library or installed name\""; a planted `cli/json.py`, `9f49bb66`, lane `295-plant-members`) {#sf-naming}
- `tests/test_split_module.py::test_a_patch_on_refmatrix_cli_reaches_the_moved_command[_root]` E `assert False` / `where False = isinstance(None, _Hit)` (`from refmatrix.cli import _root` and a bare `_root()` in `handoff_precompact`: the command ran the real `_root`, `036f31a2`, lane `295-plant-ac3-bug212`) {#sf-patch-root}

## The suites {#suites}

The verify set is this task's tests, the 150 test files that import `refmatrix.cli`, the nine
repo guards and `test_hooks.py::test_template_versions`: 156 files in three shards by size
(`shard0` holds `test_split_module`, `test_bug212_r4_red`, `test_deferrals_clean`,
`test_docs_generated`; `shard1` `test_import_layering_census`; `shard2`
`test_fork_safety_reexec`, `test_module_size_census`, `test_verb_parity`). Commit 0's own set
is its three task files (the census lands later) and the guards. {#suites-verify}

| Verify set at | shard 0 | shard 1 | shard 2 |
|---|---|---|---|
| commit 0 `aeca1865` (task files + guards) | `295b-c0-verify`: 430 passed | | |
| the rename `7a506bb7` | `295-rename-v0b` at its `-v2` twin `cb88d71b`: 1060 passed, 1 xpassed | `295-rename-v1` at `2861c63a` (`-v1`; differs only in shard 0's `test_bug212_r4_red` and the census): 1031 passed | `295b-rename-v2b`: 1080 passed |
| the first member `42ea2163` | `295-first-v0` at its `-v2` twin `633b0e31`: 1060 passed, 1 xpassed | `295-first-v1` at `633b0e31`: 1031 passed | `295b-first-v2b`: 1080 passed |
| the last member `336803d8` | `295c-last-v0`: 1060 passed, 1 xpassed | `295-pre-v1` at `86e7ee29` (`-v1` with the R9 docs; differs in shard 0's two files and the census): 1031 passed | `295b-last-v2b` at its `-v3` twin `a5d26bf7` (differs only in shard 0's `test_brief_surfaces`): 1080 passed |

The failures on the way, each fixed in the commit that moves what the test reads: at the
`-v1` rename, `test_bug212_r4_red` 4 failed (E `FileNotFoundError: [Errno 2] No such file or
directory: '.../src/refmatrix/cli.py'`, `295-rename-v0`); at the `-v2` rename, the size census
(`test_no_cli_member_is_over_the_ceiling`, `295-rename-v2`); at the `-v3` last member,
`test_brief_surfaces::test_the_cli_never_opens_a_write_store_directly` (E `no top-level def
memory_brief in .../cli/__init__.py`, `295b-last-v0`). The xpassed test is in shard 0 at the
base as well (the full suite's tally below). {#suites-table}

The full suite on `rmxtest7` ran at the base `a91039ba` (`full-295-base`) and at the final sha
(`full-295-final`), compared by (node id, E line). The final run is on `890bf8b3`, the commit
that adds this summary; the next commit edits this section only. Each run's progress marks
were mapped to node ids through a `--collect-only` of the same sha (`295-collect-base`, 6,936
ids; `295-collect-final`, 6,985). {#suites-full}

| | base `a91039ba` (`full-295-base`) | final `890bf8b3` (`full-295-final`) |
|---|---|---|
| tally | 9 failed, 6,922 passed, 2 skipped, 2 xfailed, 1 xpassed (1:33:00) | 9 failed, 6,971 passed, 2 skipped, 1 xfailed, 2 xpassed (1:31:24) |
| node ids | 6,936 | 6,985: every base id, plus the 49 new tests, all passed |

{#suites-full-table}

- **The nine failures are the same node ids with the same E lines** (the worktree path and the
  GMD lint's file and error counts aside: the summary is one more doc). All are the slot's
  environment, none touches the CLI: `test_bug179_anchor_parity` x5 (bug-254: "the gate's
  resolver finds no memory dir for .../runs.noindex/<wt> under /Users/rmxtest7"),
  `test_gmd_body_anchors::test_impressions_window_is_under_its_cap` ("IMPRESSIONS.md is 52
  lines"), `test_gmd_lint_requires_version` x2 ("the repo gate does not report zero
  warnings (memory dir: None)", "in-scope GMD errors:"), and
  `test_lint_gmd_memdir_fallback::test_an_empty_own_slug_memory_dir_falls_back_through_the_real_script`
  ("in-scope GMD errors:"). {#suites-full-failures}
- **Every base node id has the same outcome but one:**
  `test_task25_1_recall_budget.py::test_ac4d_rows_parity_replica_on_and_off[replica-on]`,
  marked `xfail(strict=False, reason="bug-312 (flaky)")`, xfailed at the base and xpassed at
  the final. Run alone it xfails at both shas (`295-bug312-base`, `295-bug312-final`: "XFAIL
  ... bug-312 (flaky)"), and it xpassed in every shard-0 verify run (the "1 xpassed" above), so
  its outcome follows the run, not the tree. The move touches neither `recall.py` nor its
  fixture. {#suites-full-flaky}
- **The head after the full suite:** `0a4eee00` and the summary commits differ from `890bf8b3`
  only in `tests/test_brief_surfaces.py` and this file. At `0a4eee00`, `test_brief_surfaces` and
  `test_split_module`: 38 passed (`295-head-brief`); the glob version fails on a `Store(`
  planted in `memory_brief` (`9f242df2`, `295-plant-brief-glob`: "the CLI must not construct a
  Store"). {#suites-head}
- The other non-passes match: `test_instruction_checks::test_registry_rule_waits_for_window_two`
  xfailed, `test_models_offline::test_the_hub_constant_is_restored_after_the_offline_tests`
  xpassed, two skips (`test_the_coderankembed_retriever_makes_no_call`,
  `test_installed_hooks_match_generated`), at both. {#suites-full-rest}

{#suites-body}

## The one visible change besides one copy (the lead's ruling: accepted) {#behaviour}

Click names the program from `sys.argv[0]` in usage and error lines. The fork-safety re-exec
re-runs `sys.argv[0]` as a script, and under `-m` that file is now `cli/__main__.py`:

| Invocation | Base `a91039ba` | After |
|---|---|---|
| `python -m refmatrix.cli daemon start --bogus`, macOS, `OBJC_DISABLE_INITIALIZE_FORK_SAFETY` unset (the re-exec runs) | `Usage: cli.py daemon start [OPTIONS]` / `Try 'cli.py daemon start -h' for help.` | `Usage: __main__.py daemon start [OPTIONS]` / `Try '__main__.py daemon start -h' for help.` |
| the same with the variable set (no re-exec), or off macOS | `Usage: python -m refmatrix.cli daemon start [OPTIONS]` | unchanged |
| `rmx ...` / `refmatrix ...` (the console scripts) | `Usage: rmx ...` | unchanged |
| `--version` (`version_option(prog_name="refmatrix")`) | `refmatrix, version ...` | unchanged |

{#behaviour-table}

- **Who meets it:** only a `python -m refmatrix.cli` started on macOS from an environment
  without the variable, by hand. The four production spawn sites inherit it: launchd plists
  set it (`launchctl.py:368`, `:441`), the generated hooks export it (`hooks.py:64`), an `rmx`
  process sets it in its own environment before it re-execs, and `daemon.spawn_daemon` passes
  `dict(os.environ, ...)` after `_harden_fork_safety()`. {#behaviour-who}
- **Nothing reads it:** a grep of `src/`, `tests/`, `scripts/`, `.claude/hooks/`, `bin/` and the
  templates for `Usage: cli.py`, `Try 'cli.py`, `__main__.py [OPTIONS]`, `prog_name` and
  `info_name` finds no reader outside the package; the `Usage:` strings in tests are fake-`rmx`
  stubs and one absence check (`test_grep_output_shape.py:160`). So no `prog_name` was added
  (the lead's case 1). {#behaviour-readers}
- **What the R4 help gate covers:** it renders every command path's help from a click context
  named `rmx` (the console script's name) at width 100, so it holds the text users see through
  `rmx`, and `tools-primer` likewise; it does not cover the program name click derives from
  `sys.argv[0]` in a `python -m` process, which is this table. {#behaviour-gate}

## Open items {#open}

1. **The program name under `-m` with the re-exec:** ruled by the lead (accepted, nothing
   parses it); recorded in [[#behaviour]]. {#open-prog-name}
2. **The store event (D23, the lead's at the merge).** Back up, count and export the dev-tree
   rows keyed on `src/refmatrix/cli.py`, merge, count again after the sync, both counts in the
   merge commit ([[task-29.5-split-giant-modules#r9-store-event]]). I touched no store.
   {#open-d23}
3. **Source guards that match a callee by `ast.Name` only (checked, nothing found).** A moved
   call to a core helper is `_cli.<name>(...)`, an attribute call, which such a guard would
   stop seeing and pass. Of the src-reading tests, ten match a callee by `.id`
   (`budget_outcome_census`, `wallclock_census`, `test_bug212_r4_red`,
   `test_bug216_ignore_reinclude`, `test_bug253_dev_bin`, `test_hooks_reproducible`,
   `test_savestate_mtype`, `test_task21_1_pointer_lifecycle`, `test_task3_7_graph`,
   `test_tmp_root_census`); seven read `.attr` too, and the three that do not look for names
   the tool never rewrites (`ingest_gmd_paths`, a function-level import; `Store`, which a
   member imports itself; `mkdtemp`). A guard written later must read `.attr` as well.
   {#open-name-guards}
4. **bug-383** closes at the merge sha with the one-copy probe as its guard
   (`tests/test_fork_safety_reexec.py::test_a_python_m_process_holds_one_copy_of_the_cli`).
   I did not write the row: the fix is not on `master` yet. {#open-bug-383}
5. **The deploy note (R9):** after the fast-forward `~/refmatrix/src/refmatrix/cli.py` is
   absent and `cli/` holds the package; smoke checks `rmx version -v` and
   `python -m refmatrix.cli version`; restart the daemons (they serve the code they imported)
   and reconnect `/mcp` in sessions on the dev tree. {#open-deploy}
6. **The map's one departure from the spec's table:** `reingest` stays in the core (its nested
   `_clear` holds a `global`, which the tool refuses), with `_reingest_embed` and
   `_apply_memory_partition_default`. {#open-reingest}

{#open-body}

## Self-audit {#self-audit}

```
1 real:     python -m refmatrix.cli version -> "refmatrix 0.90.0", exit 0 (the re-exec ran:
            OBJC var unset); python -m refmatrix.cli -p probe-part info -> "partition:
            probe-part", exit 0; --help exit 0; HOME and REFMATRIX_ROOT under a mkdtemp, which
            then held only cli.log. refmatrix.cli.__file__ = .../cli/__init__.py, 91 top-level
            commands.
2 wiring:   test_split_module::test_a_patch_on_refmatrix_cli_reaches_the_moved_command[6 names]
            and ::test_a_partition_flag_reaches_the_moved_command enter through `main` (CliRunner);
            test_fork_safety_reexec::test_python_m_refmatrix_cli_version_exits_0[with-reexec,
            without-reexec] runs the real `-m` process; ::test_a_python_m_process_holds_one_copy...
            runs runpy._run_module_as_main, the function `-m` calls; ::test_the_console_scripts_
            resolve_cli_entry_in_a_child loads pyproject's [project.scripts] in a child.
3 census:   R0 inventories 1-4 ([[#r0]]): 13 patched names / 189 sites (none moved); 70 read
            names / 522 sites (all resolve on refmatrix.cli at the end, the surface gate);
            3 engine import sites in 2 modules (the L1 allow list); 4 -m spawn sites (none
            reaches two copies); 9 tests naming the file, its module key or its module object (re-pointed in
            the commit that moves what they read; 7 found by the first grep, test_bug212_r4_red
            and test_brief_surfaces by verify shards). Every free core name in each of 346 moved symbols is
            read through `_cli.` (the tool), re-derived per move by symtable (17/17 clean).
            Source guards matching a callee by `ast.Name`: 10 files, none looks for a name
            the tool rewrites ([[#open]] 3).
4 bound:    N/A: no timeout, retry or budget changed; a moved read is one module attribute
            lookup more.
5 busy:     N/A: no daemon path changed; a moved command's daemon calls are its old text with
            `_cli.` before core names (the symtable re-check and the AST un-substitution).
6 guard:    L1 fires on a third importer (hub.py plant, 080c4d48), reached by any engine
            module that adds an import; L2 on a sixth module (store.py plant); the member census
            on a from-import or a `global` in a member (9f49bb66); the size census on a 3,001-line
            member; naming on cli/json.py; the one-copy probe on the base tree (a1a081f9). Each
            test's synthetic plants as well. Nothing patches the value a guard reads.
7 loud:     forced a refused move: `split_module.py move ... learn_cmds` on the final tree ->
            "split_module: refused: learn_cmds: already moved", exit 2; outside the class, a
            malformed map -> JSONDecodeError traceback, exit 1. A gate or check failure prints
            each failing gate by name and exits 1 (the planted runs in [[#ac-1]]).
8 handoff:  D23's store step -> the lead at the merge ([[task-29.5-split-giant-modules#r9-store-event]]);
            bug-383's row (fixed at the merge sha, guard = the one-copy probe) -> the lead;
            the `-m` program name -> ruled by the lead, accepted ([[#behaviour]]); unit fixtures and
            citations naming cli.py -> 29.6 ([[task-29.5-split-giant-modules#r8]]).
9 measure:  the numbers are counts on the tree (wc -l, the map, the AST inventories). If a move
            changed the surface, the gate would read a diff (planted: it does, 0ed5b88e); if the
            suite changed, the full-suite comparison by (node id, E line) would show it
            ([[#suites]]). The spec's 54% collision figure is not re-measured here.
10 power:   the tool tests fail at a4d40c2d (and d5fcbb74) (E "assert ('return helper(1)' in ...return
            _cli.helper(1)...)"); the one-copy probe at a1a081f9 (E "...
            _partition_override is None after -p probe-part"); the AC-3 probe on an early
            binding: `from refmatrix.cli import _root` in `state_cmds` with a bare `_root()` in
            `handoff_precompact` (036f31a2) -> `[_root]` fails, `isinstance(None, _Hit)`: the
            command ran the real `_root`; every guard on its plant ([[#ac-1]]). Fixtures: the synthetic
            core holds a def of each kind the substitution touches (def, assign, decorator,
            import), sized for the scope property, not for size.
```

{#self-audit-body}
