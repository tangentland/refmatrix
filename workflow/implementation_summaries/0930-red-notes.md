---
gmd: "0.1"
id: 0930-red-notes
title: "0930 RED notes: B1, B2 and B3's tests, the E line each fails on at base, B2's op census, B3's exempt table, the spec issues"
tags: [red, ch-bsd-finding, mod, daemon-concurrency, memory-session, generated-config]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-06
---

# 0930 RED notes {#root}

rel: implements -> [[agent-brief-red-0930]]
rel: evidence-for -> [[bsd-0930-c4e2b034#b1]]
rel: evidence-for -> [[bsd-0930-c4e2b034#b2]]
rel: evidence-for -> [[bsd-0930-c4e2b034#b3]]
rel: related-to -> [[bug_registry#bug-492]]

Branch `red-0930`, base `44f13f38`. Tests only, no `src/` code: B1 in `tests/test_hook_wiring.py`,
B2 in `tests/test_ingest_partition_yield_race.py` (plus two read-outs in the `tests/held_writer.py`
yield gate), B3 in `tests/test_global_memory.py`. Test head `0eac6815`. {#summary}

## Orient {#orient}

- Memory recall (bug-492, the store-less refusal, the replica merge): nothing on these three
  mechanisms; the hits were older release and slot-drift memories.
- Context: the files the brief names were read in the clone (`hooks.py` `_add_agent_ledger_entries`,
  `MOD_GUARD`, `_counted`; `state_cmds.py` `handoff_agent`; `daemon.py` `_op_replica_merge`,
  `_partition_keeping_yield`, `_register_ingest_job`, `_daemon_bind`; `tests/held_writer.py`;
  `verbs.py` `writes_memory`, `refuse_storeless_verb_write`, `VERBS`, `curate`;
  `cli/removal_cmds.py`; `tests/test_global_memory.py`). Callers from `rg -n` (bug-526); no
  `scripts/rmx-master context` call was made.
- Registry: bug-492 (`generated-config`, open, `prose-only`: B1 is its third sighting); bug-584 /
  bug-594 (`memory-session`, fixed: the resolver and `writes_memory`, whose hand lists missed
  `rmx_curate`); bug-586 (`daemon-concurrency`, recurring: T1-T3, the yield gate reused here);
  bug-124 (open: `replica merge` copies no derived tables; B2's post-job merge checks entities
  only, so it does not touch it). {#orient-body}

## Tests, their E lines and their GREEN {#tests}

Logs: `workflow/review-output/red-0930-b1b3-e187b13e.log` (B3, and B1's first run, which failed
on a test bug: `rmx_env` already sets `HOME`, a `TypeError`; fixed in `0eac6815`),
`red-0930-b1-0eac6815.log` (B1), `red-0930-b2-e187b13e.log` (B2). All on `scripts/lane-local.sh`
group B (the mini was unreachable: two `DID NOT RUN` attempts, no run).

### B1, green-0930w (`tests/test_hook_wiring.py`) {#tests-b1}

| test | E line at base (`0eac6815`) | predicted |
|---|---|---|
| `test_agent_check_entry_is_always_rendered` | `AssertionError: the agent check entry, by option: {'off': 'want one PreToolUse(Agent) `rmx handoff agent --event check` entry, got 0: []` ... (every option) | no entry |
| `test_agent_check_warns_when_no_mod_serves_the_agents_rmx_tools[mcp-unset]`, `[mcp-stale]`, `[mcp-fresh]`, `[mcp-csv-unset]`, `[no-mcp-unset]`, `[home-mcp-unset]`, `[project-wins-unset]`, `[unknown-type-unset]` | `AssertionError: [<case>] `rmx handoff agent --event check` exited 2: Usage: rmx handoff agent [OPTIONS]` ... `Error: Invalid value for '--event': 'check' is not one of 'launch', 'stop'.` | usage error (exit 2) |
| `test_agent_check_unreadable_definition_is_counted` | `AssertionError: want one PreToolUse(Agent) `rmx handoff agent --event check` entry, got 0: []` (the bare command exited 2 before it) | no entry |
| `test_agent_check_prefix_stands_down_before_rmx_starts[fresh]`, `[unset]` | `AssertionError: want one PreToolUse(Agent) `rmx handoff agent --event check` entry, got 0: []` | no entry |

`[unset]` of the prefix test is the control that `rmx` really is absent on that PATH (one
exit-127 row); it fails at base only because the entry is missing.

### B2, green-0930r (`tests/test_ingest_partition_yield_race.py`) {#tests-b2}

| test | E line at base (`e187b13e`) | predicted |
|---|---|---|
| `test_a_writer_swap_is_refused_while_an_ingest_job_runs[replica_merge]` | `AssertionError: replica_merge was not refused while ingest job 49a82ef484ab ran: {'ok': True, 'result': {'a_counts': ...` | the merge waits on the parked job, runs in its yield (#m1) |
| `...[replica_merge-dry-run]` | `AssertionError: replica_merge-dry-run was not refused while ingest job e660fbecdf53 ran: {'ok': True, ...` | same |
| `...[rmx replica merge]` | ``AssertionError: `rmx replica merge --yes` exited 0 while ingest job d2ed7302df28 ran:`` | same |
| `...[no-job]` | passes at base (control: no job, the merge runs; an always-on refusal fails it) | passes |

T1 and T2 ran in the same log on the extended harness: 12 passed (T1's 10, T2, `no-job`). T1's
docstring no longer claims it kills MB (L525: MB equivalent under R3).

### B3, green-0930f (`tests/test_global_memory.py`) {#tests-b3}

| test | E line at base (`e187b13e`) | predicted |
|---|---|---|
| `test_storeless_memory_write_is_refused_loudly[nostore-curate-forget]`, `[nostore-curate-forget-kind]`, `[nostore-curate-protect]`, `[nostore-curate-unprotect]`, `[nostore-curate-noise]`, `[nostore-curate-unnoise]` | `AssertionError: [<case>] a store-less memory write exited 0` | runs on global, exit 0 |
| `...[nostore-curate-forget-prompt]` | `AssertionError: [curate-forget-prompt] previewed or prompted before a refusal (['proceed', 'entity?'])` | preview and prompt |
| `test_verb_run_refuses_a_storeless_memory_write_as_an_envelope[rmx_curate-args3]` (forget), `[rmx_curate-args4]` (protect) | `AssertionError: [rmx_curate] exited 0` | runs on global |
| `test_mcp_storeless_memory_write_is_refused_and_creates_no_store[rmx_curate-args4]` | `AssertionError: [rmx_curate] {"error": "no refmatrix catalog at .../w/.refmatrix (catalog.duckdb missing) — run `rmx init` first"}` | an error, not L516's line |
| `test_every_memory_write_command_resolves_through_the_one_resolver` | `AssertionError: memory-write commands that bypass `_memory_write_root`: ['forget_cmd', 'noise_cmd', 'protect_cmd', 'unnoise_cmd', 'unprotect_cmd']` | the five curate commands |
| `test_every_write_verb_is_refused_storeless_or_exempt[census]` | `AssertionError: write verbs neither refused store-less nor exempt: ['rmx_curate:forget', 'rmx_curate:noise', 'rmx_curate:protect', 'rmx_curate:unnoise', 'rmx_curate:unprotect']` | rmx_curate's five |
| `...[planted-verb]`, `[stale-exempt]`, `[planted-command]`; `test_memory_write_with_a_store_or_global_route_still_writes[curate-forget home]` | pass at base (planted cases; the `$HOME` route acts on global, L519 (2)) | pass |

## B2's op census {#b2-census}

`rg -n '_install_writer_store|_reopen_writer|_repair_missing_slot_locked|_bootstrap_rotation_if_needed|d\.store\s*=|self\.store\s*='`
over `src/` at `44f13f38`: the writer Store object is replaced by `Daemon._install_writer_store`
(only via `_reopen_writer`, `daemon.py:1651`), by `serve_forever`'s open and defensive rebind
(`:2007`, `:2074`, `:2097`) and by `_bootstrap_rotation_if_needed` (`:3441`; and
`_repair_missing_slot_locked`, `:3419`). The last three run at startup, before anything is
served; `cli/__init__.py:558` sets `d.store` on a bare in-process `Daemon`. Among `OPS` handlers
only `replica_merge` reaches a reopen: `_reopen_writer_after_merge` (`:6821` build failed,
`:6828` dry run, `:6898` swap failed, `:6917`, `:6926` post-merge) and
`_repair_missing_slot_locked` (`:6905`). So both of its paths swap the writer, the dry run
included. `replica_refresh` is a no-op (`_refresh_replica_now`, rotation dropped);
`replica_relink`, `replica_audit`, `repair_entities`, `repair_fragments`, `vacuum`,
`compact_factslog`, `rebuild_index` keep the writer object. Cases: the op's real and dry-run
paths and `rmx replica merge --yes`. {#b2-census-body}

## B3's exempt table (proposed; the lead rules) {#exempt}

Every write key of `verbs.VERBS` (each action of a `writes` set; for `writes=True`, each value of
its `action` `Literal`, else the verb) is either refused store-less (`verbs.writes_memory` with
the key's write args, `_WRITE_FLAGS`: compile `apply`, memory brief `save`, focus summarize
`promote`, curate forget `dry_run=False`) or listed here. Refused at base: `rmx_change_subject`,
`rmx_memory` add/bulk_forget/dedup/forget/link/reclassify/retag/brief, `rmx_memory_add`,
`rmx_memory_compile`, `rmx_save_state`, `rmx_focus` summarize. To be refused (B3):
`rmx_curate` forget/noise/protect/unnoise/unprotect.

| key | proposed reason |
|---|---|
| `rmx_bus_archive`, `_delete`, `_mark_read`, `_pub`, `_purge`, `_read`, `_unarchive` | the bus lives in the global store by design (tier hub); no project memory row |
| `rmx_canon` link | wires a concept to a canon hub concept; no memory row (issue 6) |
| `rmx_curator` drain | deletes the curator spool files its token names; no store row |
| `rmx_derive_denotes` | adds `denotes` edges between rows already in the store; no memory row added or removed (issue 6) |
| `rmx_focus` clear, clear_subject, detour, return; `rmx_focus_note`; `rmx_focus_observe`; `rmx_task` push, pop, swap | the session's short-term state; it reaches memory rows only through save-state or summarize --promote, which are refused |
| `rmx_ingest`; `rmx_sync` flush, enqueue | file ingest: the global store refuses it on its own (`store.is_memory_only_root`) |
| `rmx_matrix` add_concept, add_entity, add_linkage_type, link, save_query, unlink | low-level graph edits on the named store, not memory rows (issue 6) |
| `rmx_memory` promote | writes the global store by name: its explicit global route |
| `rmx_memory` score | updates recall scores of rows already in the store; adds or removes no row |
| `rmx_rules_check`, `rmx_rules_fire` | write the rules ledger file, no store row |
| `rmx_taxonomy` add, remove | the user-level `~/.refmatrix/taxonomy.json`; `root` is unused |

The table is `_STORELESS_EXEMPT` in the test file; the CLI guard's verb sinks derive from the same
table (`_verb_sinks`), so a ruling that moves a key off it makes that verb a sink too. {#exempt-body}

## Spec issues {#issues}

1. B1: the ruling does not say what an unknown type does (no definition in the project or
   `$HOME`: every built-in, `general-purpose`, `Explore`). The test predicts silence, exit 0, no
   counted row (`[unknown-type-unset]`).
2. B1: the warning is asserted with `hookSpecificOutput.hookEventName == "PreToolUse"` (Claude
   Code reads `additionalContext` only with it); the ruling names only the two fields.
3. B1: no Claude Code `timeout` is asserted on the check entry; the ledger's two carry 10 s
   (bsd-0900 M1). The lead may want one.
4. B1: "the project's `.claude/agents`" is not pinned to a source (the store root's parent, the
   envelope `cwd`, or the process cwd); the tests make all three the same dir.
5. B2: the refusal shape is open: the op may raise (`ok: false`) or answer `{ok: false, error}`;
   the test accepts both, and a refusal decided before the lock or inside the yield window (the
   fair lock hands the merge the lock in the job's yield, with the job still registered).
6. B3: `rmx_matrix` (6 actions), `rmx_canon` link and `rmx_derive_denotes` write graph rows,
   not memory rows; from a store-less `rmx verb run` (`_root()` = global) they reach the global
   store. Proposed exempt; if the lead rules them refused, `writes_memory` (or a sibling the
   refusal reads) grows, and the lead moves them off `_STORELESS_EXEMPT`.
7. B3: `rmx forget --dry-run` from a store-less dir is not tested; "before any preview" reads as
   refused, the census asks only the write form (`dry_run=False`), and `rmx_curate`'s default
   dry-run preview through `verb run` / MCP is GREEN's call.
8. B3: `_SINK_NAMES` (the CLI's own funnels: `_ingest_gmd_sync`, `start_bridge_job`,
   `_sync_memory_dir`, `_session_ingest_locked`, `_memory_write`) stays a hand list: they are not
   verbs, so they cannot derive from `VERBS`. The verb sinks (the hand `_SINK_VERB_ATTRS` and
   `_SINK_MEMORY_ACTIONS`, and the `focus` + `promote` rule) are now derived.
9. S3's false T3 exempt reason (`_op_ann_search`: "passes args.partition or home") is left for the
   lead (S3 is the lead's); T1's docstring was corrected here, as B2's fix names it.
10. `tests/held_writer.py`'s yield gate gained two read-outs (`writer`, `writers`); its row in
    `workflow/test_mock_registry.md` says so.

## Self-audit {#self-audit}

- SA-1 / SA-2: every test runs the entry point users call: the generated hook command under
  `/bin/bash` and `/bin/sh` and the bare `rmx` (B1); a real daemon child, the op over its socket
  and the `rmx` CLI (B2); `python -m refmatrix.cli`, `rmx verb run`, `mcp.handle_message` (B3).
- SA-3: B2's census above (`rg -n`); B3's census is the test itself (every write key of `VERBS`).
- SA-6 / SA-10: each new test failed at base by its E line above; the planted cases
  (`planted-verb`, `stale-exempt`, `planted-command`, the prefix `[unset]` control, B2 `no-job`)
  pass at base and show the checks can tell.
- SA-4 / SA-5: no real waits: B2 bounds every wait by `HANG_GUARD_S` and holds the job with the
  gate; nothing patches a guard value.
- SA-7, SA-8, SA-9: N/A, RED writes no production code; the open points are numbered above.
