---
gmd: "0.1"
id: impl-task-24.2-daemon-verb-host-http
title: "Task 24.2 GREEN: the daemon's verb host over rmxd-http.sock (httpsock, verbs_host, Daemon.dispatch, the in-host cut, idempotency keys, rmx verb run)"
tags: [implementation-summary, green, mod, plan-24, task-24-2, verbs, daemon, http]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
---

# green-242: the daemon's verb host over HTTP {#root}

rel: implements -> [[agent-brief-green-242#root]]
rel: implements -> [[task-24.2-daemon-verb-host-http#acceptance]]
rel: implements -> [[refmatrix/adr-0008-two-tier-verb-host#decision]]
rel: derives-from -> [[task-24.2-red-notes]]

kind: feature GREEN (L415). Branch `green-242`, base `0671c781` (red-242's tests `02047353` with
master `17e754ef`, 24.2a merged). RED's tests are unchanged; the one test edit is L422 (6)'s
helper fold. Lane runs: 6 of 12, `scripts/lane-local.sh` group B, logs
`workflow/review-output/green-242-run{1..6}*.log`. {#head}

## Orient {#orient}

- Memory recall "daemon verb host HTTP lanes pools dispatch in-process self-dial": nothing.
- Context (read from the clone's files; a clone has no store): `Daemon._handle`, `serve_forever`'s
  pools and stop, `daemon.call` / `ping`, `verbs._call` / `_dial` / `require_daemon` /
  `snapshot_read` / `local_write` / `memory_partition`, `search.cached_replica`,
  `Store.add_memory` / `transaction` / `dump_catalog_to_log` / `rebuild_index_from_log`,
  `replica_merge.merge_slots`, `caller.py`, `telemetry.log_cli_invocation`.
- Registry: bug-478 (this task's to fix: `daemon._verb_schema_hashes` imported `verbs`), bug-479
  (the census's other two failures, pre-existing), bug-135 (a second snapshot attach: the in-host
  file helpers), bug-116 (the read deadline drop), bug-041 (an idle connection pinning a
  thread), bug-053 (the in-flight token). bug-194 and bug-426 are not this mechanism.

## What was built {#built}

- `refmatrix/httpsock.py` (new, engine, knows no verb): the host SLOT (`register_host`,
  `registered_host`), the in-host MARKER (`InHost`, a thread-local, `in_host_for(root)`), the
  selector server (`HttpServer`: one thread, non-blocking reads, the 8 MiB body cap with 413, the
  30 s arrival deadline closing with a log line, only a whole request goes to a lane), `Lane`
  (bounded, the wait lane rejects when full) and a small client (`request`) for `rmx verb run`.
- `refmatrix/verbs_host.py` (new, a `verbs` family member, imported last by the core, registers
  itself in the slot at import): the routes from `VERBS` by tier, `parse` (session required,
  foreign root/project 400, schema 409, deadline clamp 25 / 600, key length, args.session
  conflict 400, `timeout` injected when unset, a stored-field class filled from the key), the
  lanes from L422 (1)'s five knobs, the caller context and the marker seeded in the lane thread,
  the error map (R6), the job registry and `rmx_job` (engine verb), the key reservation (425),
  the class-`None` pending file (`.refmatrix/idempotency-pending.jsonl`, fsynced `pending`, then
  `done` or `released`), the `cli.log` row, `handle_in_process` for the twin.
- `daemon.py`: `Daemon.dispatch(op, args, deadline_s)` over ONE body `_dispatch` that `_handle`
  calls with its pools (R1); the in-host cut at `call` and `ping` (Q174); `_inproc_call` (the
  request deadline bounds each dispatch, args and reply through JSON, `<key>#<index>` for
  `KEYED_OPS`); `INPROC_OPS["snapshot_read"]` (d8); `_keyed_write` (R8: lookup, effect and key
  in one transaction, the `idempotency` event after the commit); `_start_http` (R3, R4, d11:
  bind after `rmxd.sock`, a stale file unlinked after the reap, every reason for no socket in
  `http_error` and one `rmxd.log` line); lane sizes on the pools line; the identity record
  written after both sockets with `http_socket`, `http_socket_bytes`, `http_error`; the selector
  stopped and the five lanes drained by `_drain_pool` before the op pools (R10); the key and
  marker prune on the facts.log maintenance tick; `_verb_schema_hashes` reads the slot (bug-478).
- Store family: `idempotency_keys` in `CATALOG_DDL`; `Store.recorded_idempotency`,
  `record_idempotency` (returns the log record), `prune_idempotency_keys`; dump emits keys inside
  7 days; rebuild restores them; `replica_merge` keeps one row per key (earliest `key_ts`).
- `verbs.py`: `VerbNotConfirmedError(VerbBusyError)` (a write's transport timeout);
  `require_daemon`, `snapshot_read`, `local_write` and `memory_partition` in-host branches;
  `rmx_memory_add` is `"transaction"`; `TRANSPORT_CLI`; `CLI_MAP["rmx_job"] = None` with its
  `MCP_ONLY` reason; the core imports `verbs_host` last.
- `search.cached_replica` refuses inside the host (FileNotFoundError, which its callers already
  route to the daemon op). `telemetry`: `log_mod_verb` and `_append_cli_row`, the one append
  the shell rows use too. CLI: `cli/verb_cmds.py` (`rmx verb run`), and the six daemon-start
  sites in `daemon_cmds` / `catalog_cmds` import the host first.
- Test edit (L422 (6)): `tests/test_verb_parity.py`'s two idempotency gates are ONE helper
  (`_write_actions`, `_idempotency_gaps`); red-242a's planted case reads `["x.b"]` through it.

## Decisions where the spec left a choice {#decisions}

- **A write past its deadline is decided by the host** (`map_for`): a write verb that met a busy
  daemon after its deadline is 503 `NotConfirmed`, whatever its `_call` site's `write=` flag
  said. Run 1 showed `rmx_memory_add` dialled without `write=True` (fixed too).
- **`replayed` is top-level on every 200** (false when not), L422 (3); for a job it sits in
  `rmx_job`'s result. `error.subject` is set on `SchemaMismatch` (the verb) and on a prior
  pending key's `NotConfirmed` (the key).
- **The memory partition in host** reads the daemon's own read path (`snapshot_read` in host),
  never `partition_list`, which waits on the writer: with `cached_replica` refused it was the
  probe that made AC-6's held write time out before its op was sent.
- **Keyed ops are counted only over `KEYED_OPS`** (`memory_add`), so a re-run whose read ops
  differ still lands on `<key>#0`. A `"transaction"` request whose verb settled no key answers
  with a `warnings` entry and a `rmxd.log` line.

## Tests {#tests}

| run | sha | files | tally |
|---|---|---|---|
| run1 | `af25e60b` | `test_verb_host_http`, `test_verb_parity`, `test_import_layering_census` | `5 failed, 256 passed` |
| run2 | `219cbcea` | the same + `test_store_identity` | `6 failed, 269 passed` |
| run3 | `219cbcea` | `test_daemon_*.py` (14 files, AC-1's regression leg), `test_fragment_partition_scope`, `test_shared_worker_readoption`, `test_ingest_async`, `test_hook_writes` | `2 failed, 228 passed` |
| run4 | `abe70144` | `test_daemon_shutdown_drain` (rerun), `test_rebuild_from_log`, `test_factslog_compaction`, `test_replica_merge`, `test_replica_merge_recovery`, `test_telemetry_{adoption,invocation,outcomes}`, `test_verb_actions`, `test_verb_daemon_states`, `test_verb_actions_live_daemon`, `test_verb_alias`, `test_catalog_measure` | `615 passed` |
| run5 | `abe70144` | the registry readers: `test_brief_surfaces`, `test_hook_install_and_promote`, `test_handoff_trunk`, `test_instruction_dispatch`, `test_memory_compile_scope`, `test_memory_brief_cli`, `test_rule_docs_in_graph`, `test_savestate_subfolder`, `test_stm`, `test_sync_fails_loudly` | `662 passed` |
| run6 | `abe70144` | `test_use_observations`, `test_verbs_migrated`, `test_mcp_{tools,parity,write,memory_recall_routing}`, `test_hooks_reproducible`, `test_split_module`, `test_duckdb_reopen`, `test_hybrid_recall` | `332 passed` |
| run7 | `396e0434` (the lead's `lead-242-tests` `ed9cd371` merged, the launchd-path test added) | `test_verb_parity`, `test_store_identity`, `test_verb_host_http` | `1 failed, 259 passed` |
| mutant | `f72dbc85` (branch `green-242-mut-host`, not for merge) | the launchd-path test alone | `1 failed` (below) |

{#runs}

Failures by E line:

- run1 `test_ac6_a_write_held_in_its_op_past_the_deadline_answers_503_not_confirmed_and_lands`:
  `assert (503 == 503 and 'VerbBusyError' == 'NotConfirmed'`. Fixed in `219cbcea` (`map_for`);
  passes in run2.
- run3 `test_daemon_shutdown_drain::test_a_normal_request_still_works` and
  `::test_a_request_split_across_poll_slices_is_not_lost`: `'_F' object has no attribute
  'add_done_callback'` (the tests' fake pool; `_dispatch` had moved the in-flight pop to a done
  callback on the line-JSON path). Fixed in `abe70144` (R1: the pop is in the `finally` again;
  only the bounded in-process wait pops at the op's end); both pass in run4.
- Conflicts with the spec, left for the lead (L421 (7), sent by message):
  `test_verb_parity::test_every_invocable_cli_path_is_classified_exactly_once` and
  `::test_a_new_command_in_no_class_fails_naming_it_and_both_remedies` (`rmx verb run:
  unclassified`: `_classes()` has no `TRANSPORT_CLI`, R11);
  `test_store_identity::test_ac2_a_started_daemon_records_its_identity_beside_its_socket`
  (`assert None == '47d877…'`) and `::test_ac6_ping_carries_the_same_schema_hash_as_the_file`
  (`KeyError: 'verb_schema_hash'`): the child imports only `refmatrix.daemon`, so no host is
  registered (ADR 0008 #engine-no-verbs). The lead's edits (`ed9cd371`) are merged at
  `8526e39a`; in run7 the two parity tests and `test_ac6_ping_...` pass.
- run7, a third conflict the edit unmasked (sent to the lead):
  `test_store_identity::test_ac2_a_started_daemon_records_its_identity_beside_its_socket`
  line 334, `AssertionError: 24.2 fills the http fields` / `assert ('/private/tmp/.../proj/.refmatrix/rmxd-http.sock' is None)`:
  24.1's line pins `http_socket` and `http_error` to null, which 24.2 R3 fills. Before the edit
  the test stopped earlier, on the missing verb hashes.
- Pre-existing, bug-479: `test_import_layering_census::test_l2_...` (`handoff.py: 2 imports of
  refmatrix.verbs, ratchet 1`; `daemon.py` is no longer listed: bug-478 fixed) and
  `::test_a_member_reads_the_core_late_and_holds_no_global` (`state_cmds.py:427`).

### Each AC {#acs}

Every case of RED's `tests/test_verb_host_http.py` (58) passes in run2 (none in its FAILED list).

| AC | RED's test(s) | result |
|---|---|---|
| AC-1 | `test_ac1_dispatch_is_one_method_taking_op_args_and_deadline`; regression leg: the `test_daemon_*.py` files | pass (run2); run3 + run4 green after `abe70144` |
| AC-2 | `test_ac2_four_concurrent_verbs_answer_200_with_one_cli_worker_and_no_self_dial` | pass (run2) |
| AC-3 | `test_ac3_a_snapshot_read_verb_answers_in_host_without_a_second_attach`, `test_ac3_local_write_inside_the_host_raises_verb_error` | pass (run2) |
| AC-4 | `test_ac4_each_error_row_has_its_status_and_a_typed_body` (8), `..._foreign_root_...`, `..._unknown_route_404_and_wrong_method_405` (4), `..._schema_mismatch_...409...`, `..._unknown_job_...410...`, `..._425_and_runs_nothing`, `..._500_logged_with_its_traceback`, `..._duckdb_invalidation_..._fast_exits_the_daemon` | pass (run2) |
| AC-5 | `test_ac5_a_too_long_http_socket_path_fails_loudly_and_line_json_keeps_serving`; R3: `test_r3_the_http_socket_is_bound_mode_600_and_recorded`, `test_r3_rmx_daemon_http_0_disables_the_socket_and_records_why` | pass (run2) |
| AC-6 | `test_ac6_..._504_and_never_runs`, `..._503_not_confirmed_and_lands`, `..._write_lane_saturated_a_read_still_answers_200`, `..._clamped_to_25` (4) | pass (run2) |
| AC-7 | `test_ac7_a_ring_write_keyed_by_tool_use_id_...`, `..._catalog_write_leaves_one_row_and_one_key_...`, `..._425_then_replayed_after_release`, `test_r8_..._over_128_characters_...` | pass (run2) |
| AC-8 | `test_ac8_each_request_leaves_one_mod_row_in_cli_log`, `test_ac8_a_hook_event_is_kept_when_known_else_other_...` (3) | pass (run2) |
| AC-9 | `test_ac9_a_fast_exit_mid_request_resets_the_client_and_the_respawn_serves_again` | pass (run2) |
| AC-10 | `test_ac10_verb_run_leaves_the_same_note_and_body_...`, `test_ac10_verb_run_against_a_busy_daemon_exits_3_...` | pass (run2) |
| AC-11 | `test_ac11_idle_and_half_sent_connections_hold_no_lane_thread` | pass (run2) |
| AC-12 | `test_ac12_a_verb_reading_caller_inside_the_lane_sees_the_requests_session` | pass (run2) |
| AC-13 | `test_ac13_...202_at_once_then_polls_running_then_done`, `..._unknown_job`, `..._three_waiting_polls_...`, `..._write_job_starts_while_two_read_jobs_...`, `..._write_submit_without_a_key_answers_400_...`, `..._full_wait_lane_answers_503_at_once`, `..._read_job_past_its_deadline_is_abandoned_...` | pass (run2) |
| AC-14 | `test_ac14_killed_before_the_commit_...`, `..._killed_after_the_commit_...`, `..._a_not_confirmable_write_killed_mid_run_...` | pass (run2) |
| AC-15 | `test_ac15_a_rebuild_from_the_log_restores_keys_...`, `..._dump_catalog_to_log_emits_only_the_keys_inside_retention`, `..._a_replica_merge_of_two_slots_holding_one_key_keeps_one_row` | pass (run2) |
| host registration (ADR 0008, the lead's condition) | GREEN's `test_the_launchd_start_registers_the_host_so_identity_and_ping_carry_the_verb_hashes` | pass (run7); fails on the planted mutant |
| AC-16 | `test_verb_parity::test_ac16_*` (4; the folded gate) and red-242a's `test_the_idempotency_gate_fails_on_a_planted_write_...` | pass (run2) |

{#acs-table}

## Census of sites {#census}

1. **A route from a verb to its own daemon** (ADR 0008 #short-circuit). One cut, in `daemon.call`
   and `daemon.ping`: `_call`, `_dial`, `memory_partition`'s `partition_list`, and the engine
   helpers ADR 0008 lists all pass there. `require_daemon` answers in host without `discovery`'s
   `ps`. A thread a verb spawns carries no marker (thread-locals and context variables are not
   copied), so its call to the own root takes the socket: a self-dial, not a deadlock (the verb
   lanes are not the op pools). The only verb-path pools are `search.py:255` and `:460`
   (`rmx_where`, `rmx_locate`), both `tier="hub"`, which this host does not serve.
2. **A verb path that opens a store file in process.** `snapshot_read` (dispatch, d8),
   `local_write` (refused, d8), `search.cached_replica` (refused; its four callers route to the
   daemon), `memory_partition` (the in-host read). `legacy_memory_partition_exists` is the
   absent branch, which `require_daemon` never takes in host.
3. **A write op dialled without `write=True`** (the R6 wording). Fixed for `memory_add`; the host
   decides `NotConfirmed` for every write verb (`map_for`), so the others (`embed_start`,
   `ingest_path_start`, `subject_upsert`, the `rmx_memory` write actions, `memory_compile`,
   `denotes_link`, `rmx_matrix` writes) are covered on this socket; their CLI/MCP wording is
   `#open`.
4. **A catalog write that settles a key**: `KEYED_OPS = {"memory_add"}`, one helper
   (`_keyed_write`); `rmx_memory_add` is the one `"transaction"` verb (24.2a R14 left the choice
   to 24.2).
5. **A process that serves without the host**: the six CLI daemon-start sites import it; a
   process with none binds nothing and records `http_error` ("no verb host registered").

## Open items {#open}

- The two test conflicts above are the lead's to edit (message sent); after the edit, the four
  tests are re-run (`test_verb_parity`, `test_store_identity`).
- bug-478 is fixed by this branch (`daemon.py` leaves the L2 census, `L2_RATCHET` unchanged): its
  row closes when the merge is on master. bug-479 (handoff.py, state_cmds.py) is untouched.
- Proposed bug row (the lead allocates): the write ops in census item 3 dial without
  `write=True`, so a CLI/MCP timeout on them says "busy" instead of "not confirmed, may still
  complete" (family `silent-failure`).
- Not covered by a test (RED's `#limits`): R5's 30 s arrival close and 8 MiB cap (built:
  `ARRIVAL_DEADLINE_S`, `MAX_BODY_BYTES`, 413), d11 (built on `Daemon.memory_only`), R10's drain
  bound, R8's 7-day prune of rows and markers and the `done` / `released` records, R8's
  record-failure `warnings` entry.
- 24.3 reuses `httpsock` and `InHost`; its hub host needs its own `serve` and `rmx_job` stays
  store-tier.

spec issues: none beyond RED's eight (settled by L422); the two existing-test conflicts are
listed above.

## Self-audit {#self-audit}

```
SA-1 real:     a dev daemon (`Daemon(root).serve_forever()` after `import refmatrix.verbs`) on a
               throwaway store /private/tmp/claude-501/g242sa1/sUOvY/proj/.refmatrix:
               identity -> {'http_socket': '.../rmxd-http.sock', 'http_socket_bytes': 68,
               'http_error': None, 'verb_count': 45}; socket srw------- ;
               rmxd.log "pools cli=4 bg=12 disp=20 verb_read=4 verb_write=4 verb_job_read=2
               verb_job_write=2 verb_wait=16";
               curl --unix-socket POST /v1/verbs/rmx_memory_add (key k-sa1) twice ->
               {"ok": true, "result": {"id": 1}, "replayed": false} then
               {"ok": true, "result": {"id": 1, "replayed": true}, "replayed": true};
               no session -> 400 {"type": "SessionRequired"}; rmx_graph stats submitted ->
               202 job_id, rmx_job -> {"status": "done", ...};
               `rmx verb run rmx_focus_note --session S-sa1 --json` up -> rc 0 and
               {"ok": true, "replayed": false, "result": {"noted": true, "refs": ["sa1"],
               "session": "S-sa1", "session_source": "explicit"}}; cli.log row
               {"invocation": "mod", "cmd": "verb rmx_focus_note", "session": "S-sa1",
               "queue_ms": 0, "wall_ms": 7, "status": 200}; SIGTERM -> "daemon stopped", no
               sockets left; absent -> the same body, rc 0; no --session -> rc 2 SessionRequired.
SA-10 power:   GREEN: RED's E lines at base are in task-24.2-red-notes.md#tests (62 failed at
               69f63042). The one test edit (the fold) keeps both planted cases:
               test_ac16_the_gate_fails_on_a_copied_registry_... names rmx_memory_add.* and
               red-242a's planted x.b is named, both in run2.
               GREEN's own test, tests/test_verb_host_http.py::test_the_launchd_start_registers_
               the_host_so_identity_and_ping_carry_the_verb_hashes (argv `rmx daemon start
               --no-detach`, RMX_SUPERVISED=1): planted mutant f72dbc85 (branch
               green-242-mut-host) drops the host import from the --no-detach path ->
               E AssertionError: identity.json carries 0 verb hashes (http_error='no verb host
               registered: ...'): the start path did not import the host
               (log green-242-mut-host); restored by `git checkout -q green-242` in its own
               command (tree clean, line 89 back, __pycache__ cleared); passes at 396e0434 (run7).
SA-8 handoff:  the two lead-owned test edits -> message to the lead (L421 (7));
               the write= wording -> a proposed bug row (#open); bug-478 -> fixed here.
```
