---
gmd: "0.1"
id: task-24.2-red-notes
title: "Task 24.2 RED notes: the tests per AC, the E line each fails on at base, the spec issues"
tags: [task, plan-24, red, daemon, http, verbs, mod]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-01
---

# Task 24.2 RED notes {#root}

rel: implements -> [[agent-brief-red-242]]
rel: evidence-for -> [[task-24.2-daemon-verb-host-http#acceptance]]
rel: related-to -> [[task-24.2a-hook-verbs-explicit-session]]

Branch `red-242`, base `d149e740` (master). Tests `tests/test_verb_host_http.py` (58 cases) and four
cases appended to `tests/test_verb_parity.py` (AC-16, R11); the client and daemon harness
`tests/http_unix_support.py`; one row in `workflow/test_mock_registry.md`. No `src/` code, no ADR
(R12's is ch-architect's, d12). {#summary}

## Orient {#orient}

- Memory recall on the host, lanes and idempotency: nothing.
- Context (read from the clone's files; `Daemon._handle`, `serve_forever`'s pool sizing and
  `RMX_DAEMON_CLI_WORKERS`, `verbs._call` / `snapshot_read` / `local_write`, `Store.dump_catalog_to_log`,
  `replica_merge.merge_slots`, `tests/held_writer.py`, `tests/test_store_identity.py`): the harness
  follows `IdentityDaemon` and `HeldWriterDaemon` (a real `Daemon` in a child, one test thread as seam).
- Registry: bug-135 (a second attach of the read snapshot: AC-3), bug-116 (a read past its deadline is
  never run: AC-6), bug-041 (an idle connection pinning a dispatcher: AC-11). bug-194 and bug-426 (open)
  are not this mechanism.

## The run {#run}

Lane `scripts/lane-local.sh`, slot rmxtest5, log `workflow/review-output/red-242-base-2.log`, sha
`69f63042acb87e8c8742aeaa74f1e9155c65642d` (the sha this file's tests are committed at; this notes file
is committed after it and changes no test): **62 failed in 24.95 s**, none for a harness reason (every
daemon child started and answered ping; the first run, `red-242-base-1.log` at `29b95bb3`, was 61
failed, the extra case being the R8 key-length test added since). {#run-tally}

## Tests, ACs and E lines at base {#tests}

`E1` = `AssertionError: identity.json http_socket is None (http_error=None): rmxd-http.sock was never
bound under <root>` (the host's client fixture; base binds no HTTP socket). 50 of the 62 fail on E1,
the first step after the daemon starts; everything a test asserts past that step is NOT seen at base,
only desk-checked (see [[#limits]]).

| AC / R | tests | E line at base |
|---|---|---|
| AC-1 R1 | `test_ac1_dispatch_is_one_method_taking_op_args_and_deadline` | `AssertionError: Daemon.dispatch does not exist (R1, d2)` |
| R3 | `test_r3_the_http_socket_is_bound_mode_600_and_recorded` | `assert None == '<root>/rmxd-http.sock'` (`http_socket`) |
| R3 | `test_r3_rmx_daemon_http_0_disables_the_socket_and_records_why` | `AssertionError: the identity record does not say why there is no HTTP socket` |
| AC-5 R4 | `test_ac5_a_too_long_http_socket_path_fails_loudly_and_line_json_keeps_serving` | `AssertionError: identity.json has no http_error for the too-long path` |
| AC-2 R2 | `test_ac2_four_concurrent_verbs_answer_200_with_one_cli_worker_and_no_self_dial` | E1 |
| AC-3 d8 | `test_ac3_a_snapshot_read_verb_answers_in_host_without_a_second_attach`, `test_ac3_local_write_inside_the_host_raises_verb_error` | E1 |
| AC-4 R5 R6 | `test_ac4_each_error_row_has_its_status_and_a_typed_body` (8 rows), `test_ac4_a_foreign_root_is_refused_with_the_stores_own_socket_named`, `test_ac4_unknown_route_404_and_wrong_method_405` (4), `test_ac4_a_schema_mismatch_answers_409_names_both_hashes_and_runs_nothing`, `test_ac4_an_unknown_job_answers_410_unknown_job`, `test_ac4_a_second_request_with_a_running_requests_key_answers_425_and_runs_nothing`, `test_ac4_an_unexpected_exception_is_a_500_logged_with_its_traceback`, `test_ac4_a_duckdb_invalidation_in_a_verb_fast_exits_the_daemon` | E1 |
| AC-6 R6 R7 d3 | `test_ac6_a_read_queued_behind_a_held_read_lane_answers_504_and_never_runs`, `test_ac6_a_write_held_in_its_op_past_the_deadline_answers_503_not_confirmed_and_lands`, `test_ac6_with_the_write_lane_saturated_a_read_still_answers_200`, `test_ac6_a_synchronous_deadline_is_clamped_to_25` (4) | E1 |
| AC-7 R8 d10 | `test_ac7_a_ring_write_keyed_by_tool_use_id_lands_once_also_across_a_restart`, `test_ac7_a_catalog_write_leaves_one_row_and_one_key_and_the_repeat_is_replayed`, `test_ac7_a_repeat_while_the_first_is_held_answers_425_then_replayed_after_release`, `test_r8_an_idempotency_key_over_128_characters_is_refused_400_and_runs_nothing` | E1 |
| AC-8 R9 | `test_ac8_each_request_leaves_one_mod_row_in_cli_log`, `test_ac8_a_hook_event_is_kept_when_known_else_other_with_the_raw_value_beside` (3) | E1 |
| AC-9 R10 | `test_ac9_a_fast_exit_mid_request_resets_the_client_and_the_respawn_serves_again` | E1 |
| AC-10 R11 | `test_ac10_verb_run_leaves_the_same_note_and_body_with_the_daemon_up_and_absent`, `test_ac10_verb_run_against_a_busy_daemon_exits_3_and_opens_no_catalog` | `AssertionError: (2, '', "Usage: rmx ... Error: No such command 'verb'.` |
| AC-11 d4 | `test_ac11_idle_and_half_sent_connections_hold_no_lane_thread` | E1 |
| AC-12 d6 | `test_ac12_a_verb_reading_caller_inside_the_lane_sees_the_requests_session` | E1 |
| AC-13 R13 d3 | `test_ac13_a_submitted_verb_answers_202_at_once_then_polls_running_then_done`, `..._after_a_daemon_restart_a_job_id_answers_unknown_job`, `..._three_waiting_polls_and_a_long_read_job_leave_a_synchronous_verb_answering`, `..._a_write_job_starts_while_two_read_jobs_hold_the_read_job_lane`, `..._a_write_submit_without_a_key_answers_400_and_runs_nothing`, `..._a_full_wait_lane_answers_503_at_once`, `..._a_read_job_past_its_deadline_is_abandoned_and_a_write_job_is_not_confirmed` | E1 |
| AC-14 d10 d10c | `test_ac14_killed_before_the_commit_the_resubmit_runs_the_write_exactly_once`, `..._killed_after_the_commit_the_resubmit_is_replayed_and_there_is_one_effect`, `..._a_not_confirmable_write_killed_mid_run_answers_not_confirmed_and_does_not_run` | E1 |
| AC-15 d10b | `test_ac15_a_rebuild_from_the_log_restores_keys_so_a_resubmit_is_replayed` | E1 |
| AC-15 d10b | `test_ac15_dump_catalog_to_log_emits_only_the_keys_inside_retention`, `test_ac15_a_replica_merge_of_two_slots_holding_one_key_keeps_one_row` | `AssertionError: the catalog has no idempotency_keys.key_ts (d10b: its DDL is missing)` |
| AC-16 (parity file) | `test_ac16_every_writes_action_declares_how_its_key_is_settled`, `..._the_gate_fails_on_a_copied_registry_...`, `..._the_not_confirmable_actions_are_listed_exactly_and_include_save_state` | `AttributeError: 'Verb' object has no attribute 'writes'` |
| R11 (parity file) | `test_ac16_rmx_verb_run_is_the_one_transport_cli_entry` | `AssertionError: verbs.TRANSPORT_CLI does not exist (R11)` |

AC-1's regression leg ("the line-JSON daemon suites pass unchanged") is not a new test: GREEN runs the
existing `tests/test_daemon_*.py` files and names them in its summary. {#table}

## Limits of what was seen failing {#limits}

- 50 tests stop at the HTTP socket, so a base run cannot show the rest of their assertions can fail.
  Their later steps rest on the harness (started, answered ping, registered its fixture verbs
  through the pre-24.2a fallback path) and on a desk check. GREEN is the first run of those steps; a
  harness fault found then is the lead's to rule on, not GREEN's to edit around.
- Not covered: R5's 30 s request-arrival closure and 8 MiB cap (the first needs a production wait or a
  knob the spec does not name), d11 (the global store's daemon does not bind: no way to name that
  daemon in a sandbox is given), R10's drain bound, R8's 7-day prune and the `done` / `released`
  marker records, R8's record-failure `warnings` entry.

## Spec issues {#spec-issues}

1. The five lanes (d3) have no named size knobs, so AC-11's "one read worker" is tested as "more idle
   connections (40) than every lane has threads (28)"; AC-6 saturates the default 4 read or write workers.
2. AC-2's "a self-dial would deadlock" does not follow from d3 (verb lanes are not cli workers); the test
   counts the daemon's own connects to `rmxd.sock` instead (a recording wrapper of `socket.socket.connect`).
3. Wire shapes the spec does not pin, each assumed once in the test it affects: `rmx_job`'s result is
   `{"status": "running" | "done" | "error", "result"?}`; where `replayed` sits for a submitted job (tests
   search the body; a synchronous keyed catalog write asserts R8's top-level `replayed`, a stored-field
   verb asserts 24.2a R14's `result.replayed`); `error.subject` is never asserted (no row says which
   errors carry one); the raw value of an unknown `hook_event` only has to appear in the row; the facts.log
   event is `op == "idempotency"`; `idempotency_keys.key_ts` may be DOUBLE or TIMESTAMP (the test reads
   its type); a submit whose key is settled `NotConfirmed` may answer 503 at submit or an error on the poll.
4. 24.2a's shapes are assumed: `writes` a bool or a set of write actions, `idempotent_by` a dict keyed by
   action (`"*"`); the harness passes them to `verbs.verb(...)` when it accepts them and sets them on the
   `Verb` otherwise. Both specs say `rmx_focus_observe` takes a REQUIRED `session` (24.2a R3) while 24.2 d6
   has the host seed `CALLER`: the AC-7 test sends `session` in the request AND in `args`.
5. AC-14's third case uses a fixture write that parks on a gate (`rmx_fx_unconfirmable`, class `None`),
   not `rmx_save_state`, so the kill lands mid-run deterministically; it asserts the pending marker
   `idempotency-pending.jsonl` holds the key before the kill.
6. AC-16 says the parity test "lists exactly the declared `None` actions" but no list is given and 24.2a
   settles the classes at its build. The gate helpers (`_idempotency_gaps`, `_not_confirmable`) live in
   `tests/test_verb_parity.py` beside the tests; the pin is "`rmx_save_state.*` is listed, and the list is
   exactly the registry's declared `None` actions". red-242a may add its own gate for 24.2a R12 (b): the
   lead reconciles the two before GREEN.
7. AC-10's busy case needs a daemon "alive and not answering": the test freezes the child with SIGSTOP
   (a real busy daemon) and asserts exit 3 plus zero `duckdb.connect` calls in the CLI child (a recording
   wrapper). The spec names no client budget for `rmx verb run`, so the test bounds the CLI by the hang
   guard only.
8. 24.2 builds only after 24.2a merges (the `Caller`, `rmx_focus_observe`, `idempotent_by`): AC-7 (ring),
   AC-8, AC-10 and AC-12 cannot pass before.
