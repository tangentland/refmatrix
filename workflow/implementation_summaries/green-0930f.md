---
gmd: "0.1"
id: impl-green-0930f
title: "green-0930f: GREEN for 0930-B3 (bug-597) with S1 (bug-600): curate's writes and the graph writes through the store-less refusal"
tags: [implementation-summary, green, ch-bsd-finding, memory, store-less, guard]
metadata:
  node_type: implementation-summary
  status: complete
  kind: feature GREEN
  created: 2026-12-06
---

# green-0930f {#root}

rel: implements -> [[agent-brief-green-0930f]]
rel: implements -> [[agent-brief-green-0930f#amendments]]
rel: evidence-for -> [[bsd-0930-c4e2b034#b3]]
rel: evidence-for -> [[bsd-0930-c4e2b034#s1]]
rel: depends-on -> [[0930-red-notes#tests-b3]]

kind: feature GREEN

Branch `green-0930f`, from `15223171` (red-0930's `e28ede97` with master `8e786ed1`). Head of
the code: `14bf8cc2`. {#summary}

## Orient {#orient}

- Memory recall (bug-584, the store-less refusal, `rmx forget`): the global store's memory-only
  guard (0.65.0) and the `$HOME` crawl drain, both background; nothing on curate's route.
- Context: read in the clone: `verbs.writes_memory`, `refuse_storeless_verb_write`, `curate`,
  `matrix`, `canon`, `derive_denotes`; `cli/removal_cmds.py`; `cli/__init__.py`
  `_memory_write_root`, `_root`, `_matrix_verb`; `mcp._resolve_root`, `_target_root`;
  `cli/verb_cmds.py` `verb_run`; `discovery.refuse_storeless_memory_write`, `_store_walk`.
- Registry: bug-584 and bug-594 (`memory-session`, fixed: the resolver and `writes_memory`,
  whose hand lists missed `rmx_curate`); bug-597 and bug-600 (allocated, open). {#orient-body}

## What changed {#changes}

- `186a9a1e` (S1, L525, bug-600): `tests/test_mcp_parity.py`'s five `_resolve_root` patches
  are `lambda a, *_: tmp_path`. A test changed by a ruling.
- `38c4a559` (A1, L528): `rmx_matrix`'s six write actions, `rmx_canon` link and
  `rmx_derive_denotes` leave `_STORELESS_EXEMPT` in `tests/test_global_memory.py`. A test
  changed by a ruling.
- `14bf8cc2` (B3, bug-597, L525, L528):
  - `verbs.writes_memory` refuses `rmx_curate` protect, unprotect, noise, unnoise, and a forget
    that is not a dry run (`CURATE_WRITE_ACTIONS`). It also refuses the graph writes
    (`STORELESS_GRAPH_WRITE_VERBS`: each action of their `Verb.writes`). The name stays
    fix-584's, because RED's census calls it. Its docstring says it now covers more than memory
    rows. `rmx verb run` and the MCP cwd fallback read it through
    `refuse_storeless_verb_write`, so neither needed a change of its own.
  - `cli/removal_cmds.py` `_curate(write=True)` resolves through `_memory_write_root`.
    `forget_cmd` passes `write=not dry_run` to its preview, so the refusal comes before any
    preview or prompt. `--dry-run` keeps `_root()` (A1 (7)).
  - `cli/__init__.py` `_matrix_verb`, `cli/graph_cmds.py` `_canon_verb` (link) and
    `cli/catalog_cmds.py` `derive_denotes_cmd` resolve their write through
    `_memory_write_root` (L528). The last two files are outside the brief's file list; A1 needs
    them.
  - `_memory_write_root`'s docstring names the new commands and the resource-keyed guard, and
    states its two residuals. {#changes-body}

## Census of sites {#census}

`rg -n "verbs\.(curate|matrix|canon|derive_denotes)\("` over `src/refmatrix/` finds four CLI
sites: `removal_cmds.py:81` (`_curate`), `__init__.py:1143` (`_matrix_verb`),
`graph_cmds.py:254` (`_canon_verb`) and `catalog_cmds.py:611` (`derive_denotes_cmd`). All four
now take the resolver for a write. `writes_memory` has one caller, `refuse_storeless_verb_write`.
That function has two callers: `cli/verb_cmds.py` `verb_run` and `mcp._target_root`. The hub
never calls the predicate: it runs global-tier verbs on the global store by design, and `canon
link` answers 404 there. Every write key of `VERBS` is now either refused or on the reviewed
exempt table; RED's `[census]` case checks this. {#census-body}

## RED's tests and tallies {#tallies}

Every RED B3 test is in `tests/test_global_memory.py`. Each passed at `14bf8cc2`. The verdict
line for the whole file run is below.

| test | at `14bf8cc2` |
|---|---|
| `test_storeless_memory_write_is_refused_loudly[nostore-curate-forget]`, `-forget-prompt`, `-forget-kind`, `-protect`, `-unprotect`, `-noise`, `-unnoise` | pass |
| `test_verb_run_refuses_a_storeless_memory_write_as_an_envelope[rmx_curate-args3]`, `[rmx_curate-args4]` | pass |
| `test_mcp_storeless_memory_write_is_refused_and_creates_no_store[rmx_curate-args4]` | pass |
| `test_every_memory_write_command_resolves_through_the_one_resolver` | pass |
| `test_every_write_verb_is_refused_storeless_or_exempt[census]`, `[planted-verb]`, `[stale-exempt]`, `[planted-command]` | pass |
| `test_memory_write_with_a_store_or_global_route_still_writes[curate-forget home]` | pass |

Logs. Both ran on `scripts/lane-local.sh` group B, slot `rmxtest4`, at `14bf8cc2`. The mini
was unreachable: one `DID NOT RUN`, so no run.

- `workflow/review-output/green-0930f-b3-14bf8cc2.log`: `tests/test_global_memory.py`,
  `tests/test_mcp_*.py` (7 files, `test_mcp_parity.py` among them) and
  `tests/test_verb_parity.py`. Verdict: `358 passed in 92.18s`.
- `workflow/review-output/green-0930f-callers-14bf8cc2.log`: the callers of the changed CLI
  sites. Files: `tests/test_flag_crud.py`, `tests/test_lance_drop_failures_loud.py`,
  `tests/test_verb_actions.py`. Nodes: `tests/test_rule_docs_in_graph.py::test_ac15_the_cli_prints_the_ops_counts`,
  `::test_ac15_daemon_down_the_cli_fails_loudly_and_writes_nothing`, and
  `tests/test_git_hooks_and_store_guard.py::test_every_cli_writer_outside_store_rw_refuses_a_git_tracked_catalog`.
  Verdict: `344 passed in 90.95s`. {#tallies-body}

## Self-audit {#self-audit}

SA-1 real: `scratchpad/sa1.sh` ran the clone's `python -m refmatrix.cli` under a throwaway
`HOME` and global store (`mktemp -d /tmp/g930f.XXXX`, one seeded row, `REFMATRIX_ROOT` unset).
From a store-less dir: `rmx forget global_seed -y`, `rmx forget global_seed`,
`rmx protect global_seed` and `rmx add-concept zz` each printed `Error: no store here: run rmx
init, or pass --global` and exited 1, with no preview and no prompt. `rmx forget global_seed
--dry-run` printed `would forget 1: global_seed` and exited 0. `rmx verb run rmx_curate`
(forget, `dry_run: false`) printed `{"error": {"message": "no store here: ...", "type":
"StorelessMemoryWrite"}, "ok": false}` and exited 5. From the home dir, `rmx forget global_seed
-y` printed `forgot 1 entities` and exited 0. {#sa-1}

SA-10 power: RED's E lines are at `e187b13e` (`0930-red-notes#tests-b3`). For example,
`test_storeless_memory_write_is_refused_loudly[nostore-curate-forget]` fails with `E
AssertionError: [curate-forget] a store-less memory write exited 0`, and
`test_every_write_verb_is_refused_storeless_or_exempt[census]` fails with `E AssertionError:
write verbs neither refused store-less nor exempt: ['rmx_curate:forget', ...]`. GREEN wrote no
new test. {#sa-10}

SA-8 handoff: the residuals are in bug-597's row: `_SINK_NAMES`, and the guard's `**kw` blind
spot (#open). The `--global` wording is open item 2, for the lead. {#sa-8}

## Open items {#open}

1. The AST guard (RED's test, unchanged) does not see a helper that passes the action through
   `**kw` as a sink by action. That covers `_matrix_verb` (`rmx_matrix`'s six writes) and
   `_canon_verb` (`link`). So `add-concept`, `link`, `canon link` and the rest are refused
   because their helper takes the resolver, not because the guard requires it. A helper that
   dropped the call would pass the guard. Named in bug-597's row and in
   `_memory_write_root`'s docstring. A guard fix (treat a call with `**kw` to an action-keyed
   write verb as a sink) is RED's file, for the lead to rule.
2. L516's refusal line says "or pass --global". `rmx forget`, `protect`, `unprotect`, `noise`,
   `unnoise`, the matrix commands, `canon link` and `derive denotes` have no `--global` flag.
   From a store-less dir, their routes are `rmx init`, `REFMATRIX_ROOT`, or the home dir. The
   line is pinned by RED's tests (`REFUSAL`), so it is unchanged here. This needs the lead's
   wording ruling.
3. `_SINK_NAMES` stays a hand list (A1 (8)); bug-597's row names it as the residual.
4. bug-600's guard is `prose-only` in family `test-isolation`. If this is the family's second
   `prose-only` row, a guard task opens (bug-registry rule). {#open-body}
