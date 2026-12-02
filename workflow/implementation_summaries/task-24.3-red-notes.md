---
gmd: "0.1"
id: task-24.3-red-notes
title: "Task 24.3 RED notes: the tests per AC, the E line each fails on at base, the spec issues"
tags: [task, plan-24, red, hub, http, discovery, mod]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-02
---

# Task 24.3 RED notes {#root}

rel: implements -> [[agent-brief-red-243]]
rel: evidence-for -> [[task-24.3-hub-http-discovery#acceptance]]
rel: related-to -> [[task-24.2-red-notes]]

Branch `red-243`, base `c200125f` (master). Tests `tests/test_hub_http.py` (44 cases: 34, then 10 for L438), one row in
`workflow/test_mock_registry.md`. No `src/` code. {#summary}

## Orient {#orient}

- Memory recall on the hub HTTP tier and discovery: nothing.
- Context: `hub.py` (`Hub.run`, `serve_sock`, `OPS`, `hub_info`, `status`, `ensure_global_daemon`,
  `global_call`), `httpsock` (the server, `Lane`, the host slot), `verbs_host` (`parse`, `Handler`,
  `map_for`, `handle_in_process`), `verbs.py` (`global_write`, `_hub_rpc`, the memory verbs' declared
  timeouts and tiers), `discovery.py` (`resolve_root`, `root_from_projects_slug`, `daemon_status`),
  `mcp._target_root`, `cli._root`, 24.2's `tests/http_unix_support.py` and `tests/held_writer.py`.
- Registry: bug-471 (a harness writing into live state: every root here is under `short_root`, HOME and
  `RMX_HOME` are redirected, no live socket is dialled), bug-485 (a write dialled without `write=True`
  answers busy, not not-confirmed: AC-7's `NotConfirmed` comes from the host's own deadline rule,
  `map_for`, which does not read that flag). No earlier row has this mechanism.

## The run {#run}

Lane `scripts/lane-local.sh` group B, slot rmxtest4, log `workflow/review-output/red-243-base-4.log`, sha
`b5357135a8e8b88a382604798fbc41a4446a03cd` (the sha the tests are committed at; this notes file is
committed after it and changes no test): **33 failed, 1 passed in 162.41 s**, no leaked process. Runs:
`red-243-base-1` (a `-x` probe), `-2` (10 errors: the fixture dir lacked `parents=True`), `-3` (one leaked
global daemon: a test removed its tree before the fixture stopped the daemon), `-4` (clean). {#run-tally}

## Tests, ACs and E lines at base {#tests}

`E1` = `AssertionError: timed out waiting for hub-http.sock to be bound under <hub home>: elapsed 5.00 s
(hang guard 5 s); last value False` (`hub_client`, the first step after the hub answers ping; base binds
no such socket). 29 of the 34 fail on E1; what a test asserts past that step is NOT seen at base, only
desk-checked ([[#limits]]). Every node id below is `tests/test_hub_http.py::<name>`.

| AC / R | node id (after `tests/test_hub_http.py::`) | E line at base |
|---|---|---|
| AC-1 R1 | `test_ac1_the_hub_binds_hub_http_sock_0600_with_no_ui_extra` | E1 |
| AC-1 R1 | `test_ac1_rmx_hub_status_json_names_the_socket` | E1 (its own `--json` step is past E1) |
| R1 | `test_r1_a_stopped_hub_removes_its_http_socket` | E1 |
| R1 | `test_r1_rmx_hub_http_0_disables_the_socket_and_says_so` | `assert 'RMX_HUB_HTTP' in 'None'` (`http_error`) |
| R1 | `test_r1_an_overlong_socket_path_is_a_hub_log_line_and_an_http_error` | `assert 'sun_path' in 'None'` (`http_error`) |
| AC-2 R2 R3 | `test_ac2_discover_agrees_with_the_one_cwd_walk[store-dir]`, `[nested]`, `[unrelated]`, `[home-only]`, `[env-root]` | E1 |
| AC-2 R3 | `test_ac2_a_projects_slug_cwd_resolves_to_that_projects_store` | E1 |
| AC-2 R2 | `test_ac2_state_is_up_busy_or_absent_and_nothing_is_spawned` | E1 |
| AC-2 R2 | `test_ac2_no_store_for_the_cwd_is_200_with_a_null_store_root` | E1 |
| AC-2 R2 R3 | `test_ac2_exactly_one_of_cwd_or_project_and_a_project_name_resolves` | E1 |
| AC-3 R4 | `test_ac3_memory_add_over_the_hub_socket_lands_in_the_global_store`, `test_ac3_the_rmx_memory_add_action_and_a_global_recall_run_on_the_hub` | E1 |
| AC-3 R4 | `test_ac3_a_project_scope_request_on_the_hub_is_a_400[recall]`, `[memory-recall]`, `[memory-add]` | E1 |
| AC-4 R5 d7 | `test_ac4_bus_round_trips_in_process_and_a_store_verb_is_404` | E1 |
| R4 R5 | `test_r4_r5_the_tiers_match_the_spec` | `AssertionError: verbs on the wrong tier (name -> tier): {'rmx_memory': 'store', 'rmx_memory_add': 'store', 'rmx_memory_recall': 'store', 'rmx_refine': 'store', 'rmx_discover': None}` |
| R5 | `test_r5_the_federated_and_hub_verbs_are_served_on_the_hub_socket[rmx_projects-args0]`, `[rmx_queues-args1]`, `[rmx_refine-args2]`, `[rmx_canon-args3]`, `[rmx_search-args4]`, `[rmx_locate-args5]` | E1 |
| R5 | `test_r5_rmx_projects_names_the_global_store` | E1 |
| R8 | `test_r8_a_hub_request_leaves_one_mod_row_in_the_hub_homes_cli_log` | E1 |
| AC-7 R9 d14 | `test_ac7_a_global_promote_on_a_held_daemon_is_not_confirmed_within_the_deadline`, `test_ac7_a_global_promote_on_a_held_daemon_is_clamped_to_25s_at_the_default_budget`, `test_ac7_an_action_declared_over_25s_is_refused_on_the_hub_without_running`, `test_ac7_a_submit_request_is_refused_on_the_hub` | E1 (under the held child hub's home) |
| AC-6 d13 | `test_ac6_the_global_daemon_has_no_http_socket_and_a_project_daemon_has` | **a regression guard, not a RED (L438 (1)): passes at base** ([[#spec-issues]] 1) |

AC-5 moved to the mod work with R6 (L361, Q137): no test. R7 (the `hub-verb` pool) has no AC and no
test: a thread name is visible only to a verb registered in the hub's own process, and a fixture verb
there would change the process-wide registry and schema hash. {#table}

## L438 cases {#l438}

Added after the lead's rulings (L438, master `1962061e`), at sha `4b3c32c982b1b17cfdb7fc416e063ec84aee1280`, log
`workflow/review-output/red-243-base-5.log`: **43 failed, 1 passed in 213.40 s** (the 1 is AC-6), no leaked
process. Every new case fails on E1 (the hub-http.sock bind), so its later steps are desk-checked only. Node
ids are `tests/test_hub_http.py::<name>`. Two cases the lead named are covered by existing ones: "no scope
means global" for `rmx_memory_add` is `test_ac3_memory_add_over_the_hub_socket_lands_in_the_global_store`
(it sends no `scope`); the new `test_ac3_no_scope_means_global_for_add_and_for_recall` adds the recall side,
whose own default is `project`.

| ruling | node id | E line at base |
|---|---|---|
| (2) | `test_ac7_the_global_actions_the_mod_sends_are_served_on_the_hub[forget]`, `[retag]`, `[link]` | E1 |
| (3) | `test_ac3_a_project_scope_request_on_the_hub_is_a_400[recall-both]`, `[memory-recall-both]`, `[memory-add-both]` | E1 |
| (3) | `test_ac3_no_scope_means_global_for_add_and_for_recall` | E1 |
| (4) | `test_r5_rmx_canon_link_and_siblings_are_store_tier_and_404_on_the_hub[link]`, `[siblings]` | E1 |
| (7) | `test_ac2_no_store_for_the_cwd_is_200_with_a_null_store_root_and_null_state` (renamed; also asserts null `state` and `rmx_bin` null) | E1 |
| (7) | `test_ac2_an_unknown_project_name_is_200_with_a_null_store_root_and_null_state` | E1 |
| (7) | `rmx_bin` present in every state: asserted inside `test_ac2_state_is_up_busy_or_absent_and_nothing_is_spawned` (up: str or null, busy: present, absent: null) | E1 |

E1 is `AssertionError: timed out waiting for hub-http.sock to be bound under <hub home>: elapsed 5.00 s
(hang guard 5 s); last value False`. The value of `rmx_bin` for an up or busy store is not pinned (the
ruling says the hub registry's row, else null; the registry holds roots only), so only its presence is
asserted there. {#l438-table}

## Limits of what was seen failing {#limits}

- 29 tests stop at the HTTP socket, so a base run cannot show the rest of their assertions can fail.
  Their later steps rest on the fixtures (all of which started: the in-process hub, the child hubs, the
  held global daemon, the real up / SIGSTOPped / absent project stores, none leaking) and on a desk check.
  GREEN is the first run of those steps; a harness fault found then is the lead's to rule on.
- `rmx hub status --json` (AC-1) is past E1: master's `hub status` has no `--json` option, so its first
  failure after GREEN binds the socket is `No such option: --json` until GREEN adds it.
- Unseen: AC-7's 25 s clamp (the one real-default test); whether the promote path on the hub answers
  "not confirmed within 25s" from the host deadline or from an inner leg's own words (the test asserts
  `NotConfirmed`, the phrase "not confirmed" and `25s`).

## Spec issues {#spec-issues}

1. AC-6 / d13 is already met at master: `daemon.py:1866` records `_http_error = "the global store's
   daemon binds no HTTP socket: ..."`, and the test passes at base. It stays as a regression guard with
   its must-fail contrast (a project daemon does bind), not a RED.
2. R9 as written refuses what AC-3 and R9's own text need: `rmx_memory_add` and `rmx_memory_recall` declare
   30 s, and `rmx_memory`'s `add` / `forget` / `retag` / `link` fall under `"*": 120`. "Declared over 25 s
   is `HubJobUnsupported`" would refuse them. The tests expect `rmx_memory_add` and `rmx_memory(action="add")`
   to answer 200 on the hub and only `dedup` (120, named by AC-7) and `mode: "submit"` to answer 422; GREEN
   and the lead settle the rule (per-action declared bounds at 25 or under, or an exempt list).
3. R4: `rmx_memory_add` has no `scope` parameter and `Verb.run` ignores unknown keys, so the refusal of
   `scope: "project"` on the hub must be a check the hub makes on every `tier="both"` request, not the
   verb's. `scope: "both"` on the hub is unspecified; not tested.
4. R5: `rmx_canon` mixes a federated `find` with `siblings` / `link`, which need a project root; as a
   `tier="hub"` verb its `link` has no project store and would answer 404 on a store socket. The test only
   requires `action=find` to be served on the hub; whether the whole verb moves is the lead's.
5. R3: `discovery.resolve_root(cwd)` (bug-389) is already the CLI's and the instruction dispatcher's walk;
   `store_for_cwd` is its sibling with `$REFMATRIX_ROOT` first, the global-store exclusion and `None`. The
   "one function" rule means `resolve_root` should call it (the CLI keeps the global fallback). For "no
   store", `mcp._target_root` returns `<cwd>/.refmatrix` (not a store); the spec gives no answer, so the
   test only requires it is not the home store.
6. AC-3 names `rmx memory get --global`; master's flag is `--scope global`. The test uses the real flag.
7. AC-1 names `rmx hub status --json`; master has no `--json` (above).
8. R2 lists no `rmx_bin` field but d12 says an absent store's answer "names `rmx_bin` from the hub's own
   registry row": not tested. Also unspecified and not tested: `state` for a cwd with no store, and an
   unknown `project` name (error or `store_root: null`).
9. AC-7's "held global daemon": the test holds the daemon's single writer (`HeldWriterDaemon`, alive,
   answers ping), the case where `global_write` waits its budget out. A SIGSTOPped global daemon answers
   `VerbBusyError` at once ("global store daemon busy"), which is a different, immediate row of the same
   rule; the spec's "at ~25 s" fits the held writer.
10. Tests use `deadline_s: 2` to exercise the clamp's `min(caller deadline_s, 25)` and sit out 25 s once,
    at the default (rule 6); `SYNC_DEADLINE_S` is already 25 s at master, so the default-budget test
    shows the hub does not lengthen it, and the 2 s test shows it does not ignore a shorter one.
