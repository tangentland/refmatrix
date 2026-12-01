---
gmd: "0.1"
id: impl-task-24.1-red-notes
title: "RED notes, task 24.1 (store runtime identity): each test, its AC, the E line it failed on, and the spec issues"
tags: [implementation-summary, red, mod, plan-24, task-24-1, identity]
metadata:
  node_type: implementation-summary
  status: complete
  created: 2026-12-01
---

# red-241: the store runtime identity tests {#root}

rel: implements -> [[agent-brief-red-241#root]]
rel: implements -> [[task-24.1-store-runtime-identity#acceptance]]

Agent `red-241` (ch-builder, RED), clone `/Volumes/littlebig/refmatrix-red-241`, branch `red-241`, base
`464eaec2`. No `src/` file changed. kind: feature RED (L415). Five lane runs of 12, all on the mini
(slot rmxtest1); the run seen-failing for every test is `red-241-run5` at `b12f2a43` (tally: 12 failed,
2 passed; the 2 passes are the control and the R7 guard, both by design, below). The parity file ran
once at `6e578696` (`red-241-run1`: 17 failed, 166 passed; its 5 reds are the twin's, below). {#head}

## Orient {#orient}

- Memory recall on the task's subject: nothing for the task; the nearest hit is the ch-bsd impression
  `impression_bsd_faked_wire_field` (a wire field that is hand-built instead of copied from
  `_process_identity()`): AC-6 reads the ping through `daemon.call`, never a built dict.
- Context lookups: `daemon._op_ping` / `_process_identity` / `serve_forever` / `_fast_exit_if_invalidated`,
  `launchctl._rmx_path`, `verbs.Verb` / `verb` / `CLI_MAP`, `tests/test_verb_parity.py` read directly (the
  clone has no store).
- Bug registry: bug-208 (a non-atomic `write_text` of a handoff file) is the same mechanism R3 closes
  with tmp + fsync + replace; bug-028 / task 4.6 (`which rmx`) is R7's. No registry row covers
  `identity.json` itself.

## The tests {#tests}

All in `tests/test_store_identity.py` unless named. "E line" is the first failure at base.

| test | AC / R | E line at base (`red-241-run5`) |
|---|---|---|
| `test_ac1_the_schema_export_is_the_spec_shape_and_its_hashes_are_the_spec_hashes` | AC-1, R1 | `AttributeError: module 'refmatrix.verbs' has no attribute 'verb_schema'` |
| `test_ac1_the_export_is_byte_identical_across_two_calls_and_two_interpreter_runs` | AC-1, R1 | `AttributeError: module 'refmatrix.verbs' has no attribute 'verb_schema'` |
| `test_ac1_changing_one_verbs_default_changes_its_hash_and_the_whole_hash_only` | AC-1, R1 | `AttributeError: module 'refmatrix.verbs' has no attribute 'verb_schema_hashes'` |
| `test_ac2_a_started_daemon_records_its_identity_beside_its_socket` | AC-2, R2, R3 | `AssertionError: timed out waiting for identity.json to be written beside rmxd.sock` |
| `test_ac2_without_rmx_bin_and_without_an_rmx_argv0_the_binary_is_null_with_its_error` | AC-2, d5 | same |
| `test_ac3_a_failed_identity_write_is_logged_once_and_the_daemon_keeps_serving` | AC-3, R3 | `AssertionError: timed out waiting for rmxd.log to name identity.json.tmp.<pid>` |
| `test_ac4_a_graceful_stop_adds_stopped_at_and_keeps_the_rest` | AC-4, R4 | same as AC-2 (no file to rewrite) |
| `test_ac4_a_fast_exit_leaves_no_stopped_at_and_the_next_daemon_replaces_the_file_whole` | AC-4, R4 | same |
| `test_ac5_the_verb_returns_the_file_with_the_live_state_and_the_twin_prints_the_same` | AC-5, R5 | same as AC-2 (the verb itself is also missing: `KeyError: 'rmx_store_identity'`) |
| `test_ac5_with_no_file_and_no_daemon_the_verb_is_absent` | AC-5, R5 | `KeyError: 'rmx_store_identity'` |
| `test_ac5_with_no_file_and_a_daemon_up_the_error_is_plain_and_names_the_path` | AC-5, R5 | `KeyError: 'rmx_store_identity'` |
| `test_ac6_ping_carries_the_same_schema_hash_as_the_file` | AC-6, R6 | same as AC-2 |
| `tests/test_verb_parity.py::test_pairing_covers_every_cli_twin` | R5 twin | `AssertionError: ['rmx_store_identity']` (set difference of `CLI_MAP` and `PAIRING`) |
| `tests/test_verb_parity.py::test_every_cli_twin_declares_its_wiring_class` | R5 twin | `AssertionError: ['rmx_store_identity']` |
| `tests/test_verb_parity.py::test_click_defaults_match_verb_defaults`, `::test_no_twin_exclusions_are_honest` | R5 twin | `KeyError: 'rmx_store_identity'` (`VERBS` has no such verb) |
| `tests/test_verb_parity.py::test_cli_twin_calls_its_verb[rmx_store_identity]` | R5 twin | `KeyError: 'rmx_store_identity'` |

Passing at base, by design (neither is a RED test; each is a guard that must stay true):

- `test_control_the_child_daemon_fast_exits_with_2_and_stops_through_the_cli`: the harness control. It
  proves the child daemon's two endings (the real fast-exit path exits 2; `rmx daemon stop` ends it)
  work before any identity file is involved, so a harness fault cannot read as the missing feature. It
  caught a real harness bug during RED (a shared control dir fired a second daemon's fast-exit).
- `test_r7_no_which_rmx_in_the_daemon_or_the_verbs`: R7's grep, with its planted must-fail case (the
  matcher is asserted to flag both `shutil.which("rmx")` and `which rmx`). `daemon.py` and `verbs.py` hold
  neither spelling today; the guard keeps it so.

What each test pins for GREEN (the choices the spec left open, read from the tests):

- The daemon under test is the shipped `Daemon(root).serve_forever()` on a child process's main thread
  (`IdentityDaemon`, mock-registry row added); AC-3's tmp-dir fixture is possible because the child's pid is
  known before the daemon opens (a start gate file).
- AC-2 lists R2's 22 fields as required keys; `project_root` is the store's parent, `store_name` is that
  directory's name (`proj`), `socket` is `daemon.socket_path(root)`, `python` is `sys.executable`,
  `started_at` matches `YYYY-MM-DDTHH:MM:SS.mmm`, `code_path` / `dev_tree` / `dev_reason` / `version`
  equal what ping returns.
- AC-3 needs ONE `rmxd.log` line containing `identity.json.tmp.<pid>` and `errno 21` / `Errno 21` /
  `EISDIR`; the daemon's stderr log carries a line naming the same path; no `identity.json` appears.
- AC-4: a running or crashed record has no truthy `stopped_at`; a graceful stop leaves `stopped_at` and
  `stopped_epoch` with the same pid and every other field unchanged; the next daemon's record replaces the
  file whole.
- AC-5: the verb result is the file's fields unchanged plus `live` (keys exactly `up`, `busy`, `pid`,
  `heartbeat_age_s`; the age is `None` or `>= 0`) and `consistent`; with no file and a daemon up the error
  is a plain `VerbError` (not `VerbAbsentError`) naming `identity.json`.
- Twin: `rmx daemon identity --json` calls the verb's function (looked up as `VERBS["rmx_store_identity"].fn.__name__` on `verbs`) with
  no parameters (the `PAIRING` row has an empty no-twin set and no renames); its `--json` output equals the
  verb's dict apart from `heartbeat_age_s`. The twin's function name is whatever `@verb` decorates; the
  recorder in `test_cli_twin_calls_its_verb` follows `VERBS[...].fn.__name__`.

## Spec issues (one line each) {#spec-issues}

1. AC-3 says "pre-creates `identity.json.tmp.<pid>` as a directory", but a daemon started by
   `rmx daemon start` double-forks and its pid is unknown beforehand; the test runs the daemon as a child
   process whose own pid is known (R3's behaviour, not the launcher's).
2. R3 / AC-3 say the line "names the path": the tmp path or `identity.json`? The test requires the tmp
   path's name (`identity.json.tmp.<pid>`), which contains `identity.json`; GREEN naming only the final path
   fails it.
3. AC-4 says "the existing fast-exit test fixture", which monkeypatches `os._exit` and cannot show a file
   unchanged by a real exit; the test drives the shipped `_fast_exit_if_invalidated` in a child so the real
   `os._exit(2)` runs.
4. R5's `heartbeat_age_s` is unspecified when no heartbeat file exists; the test accepts `None` or `>= 0`.
5. R2's `project_root` and `store_name` are not defined; the tests take them as the `.refmatrix` parent and
   its directory name (the `discovery.store_name` rule, as the fixture's `proj` shows).
6. R5 says `consistent` is `file.pid == live.pid` "while up"; its value when the daemon is down is
   unspecified, so no test asserts it.
7. The spec's `#files` names no `tests/test_surface_parity.py` / `tests/test_mcp_parity.py` change; if a tool
   count or surface list is pinned there, GREEN will find it (not run here).
