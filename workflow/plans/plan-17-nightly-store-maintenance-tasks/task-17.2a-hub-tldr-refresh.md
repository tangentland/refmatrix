---
gmd: "0.1"
id: task-17.2a-hub-tldr-refresh
title: "Task 17.2a: the hub refreshes each store's tldr cache nightly, one store at a time, single-flight and loud (a slice of 17.2 pulled forward, POP row 1q)"
tags: [task, hub, schedule, tldr, maintenance, silent-failure, row-1q]
metadata:
  node_type: task
  status: approved
  kind: feature
  pop_row: 1q
  created: 2026-12-02
  updated: 2026-12-03
---

# Task 17.2a: the nightly tldr refresh from the hub {#root}

> POP row 1q · kind: feature, RED and GREEN apart, built after CF1 (row 1p) merges · rulings
> L457 (Q204 = a), L459, L461 (Q210 = a) · rows bug-526, bug-527 · ships in the release after
> the next one · read at `369edff7`, revised at `59865f22` ([[#revision-l461]]); caller lists from
> `rg -n` over `src/` (bug-526: the store's call graph is stale).

rel: part-of -> [[plan-17-nightly-store-maintenance]]
rel: derives-from -> [[task-17.2-hub-nightly-tick]]
rel: amends -> [[task-17.2-hub-nightly-tick#r2-registry]]
rel: derives-from -> [[ledger-rulings#rulings]]
rel: derives-from -> [[bug_registry#bug-526]]
rel: derives-from -> [[bug_registry#bug-527]]
rel: derives-from -> [[agent-brief-arch-1q]]
rel: depends-on -> [[refmatrix/adr-0006-module-layout-and-layering#rule-l2]]
rel: depends-on -> [[plan-17-nightly-store-maintenance#d-1]]
rel: depends-on -> [[feedback_external_calls_policy]]
rel: related-to -> [[plan-33-consolidation-and-gc#scheduler]]
rel: related-to -> [[refmatrix/adr-0007-instruction-architecture#dispatcher-failure]]

**Why.** Nothing rebuilds a store's tldr cache. This store's `call_graph.json` and
`semantic/metadata.json` date from 2026-08-28, so every function since then has no `calls` /
`called_by` edge (bug-526). The hub's only scheduler, `scheduler.py` (2026-06-20), starts each job
with `Popen` to `/dev/null`, never waits, and `_loop` drops every exception (bug-527). The user
(L457): run the refresh from the hub, "we can control the concurrency". Of the 8 launchd roots
today, 2 have a cache (this store; viascope, call graph 2026-10-02, metadata 2026-04-25); the global
store's project dir is `~`. {#why}

## D1. The slice {#d1-slice}

| comes now (from 17.2) | waits for 17.2 proper (post-mod) |
|---|---|
| R1's own thread `_maintain_loop` in a new `maintain.py`, `RMX_HUB_MAINTAIN_AT` (default `03:30`, `off`), `RMX_HUB_MAINTAIN_TICK_S` (300), the due rule with one catch-up, stamps per (store, step) in `<hub home>/maintain.json` under an `fcntl` lock, atomic | R7 arming, `hub_maintain_arm`, `runs.jsonl` (the step needs no arming: it deletes nothing; it rebuilds a derived cache and runs the call-graph ingest sync already runs) |
| R2's `maintenance_steps`, one step `tldr_refresh` (`requires_arming=False` with its reason; a step without both fails registration) | the op steps of 17.1, 17.4, 19.4, plan-18; R5's alert after 3 failures; R8 |
| R3's roster, R4's serial run, per-store budget, `retries=0`, `still_running`, `stuck` after 2 budgets, `deferred` | |
| R6's summary: one `global:queues` message (mtype `maintain`) per run that attempted a store | |

**The scheduler is replaced, not wrapped.** `Hub` starts the `Maintainer` thread
(`rmx-hub-maintain`) instead of `Scheduler`'s. `Scheduler` keeps `schedule.json` and `due()` and
loses `start`, `stop` and `_loop`; on each wake, after the nightly steps, the maintainer runs its
due jobs through the same bounded runner (D3), one at a time (bug-527; plan-33 `#scheduler`: one
scheduler). `RMX_SCHED_TICK` is retired; an interval job is due at the next wake (5 min). An
unreadable `schedule.json` is said (one `hub.log` line per change; `rmx hub schedule list` prints
it), and `add_job` / `remove_job` refuse it (today they overwrite it with the one new job).
{#d1-scheduler}

**The step kind (amends 17.2 R2).** A step is `MaintenanceStep(name, run, requires_arming,
reason)`, `run(ctx) -> StepResult` in the hub. 17.2's daemon-op steps become one adapter,
`op_step(op, args)`, when 17.2 builds; `tldr_refresh` registers LAST (the longest, the least
critical; 17.2 R2's backup stays first). {#d1-kind}

## D2. The step {#d2-step}

Per store `root`, project `root.parent`, in order; the first rule that answers ends the step.

1. `root` missing → `skipped:missing`. Global or memory-only (`discovery.is_global_root`,
   `store.is_memory_only_root`) → `skipped:memory_only`. No `project/.tldr/cache/call_graph.json`
   → `skipped:not_warmed`: a by-hand `rmx tldr-warm` is the opt-in, so the step never starts
   tldr's footprint (`.tldr/`, `.tldrignore`) in a tree.
2. A stamped `job_id` → step 8. Fresh → `skipped:fresh`: `call_graph.json`'s mtime ≥ the
   newest mtime of a `.py` under the project that `ingest.should_ignore(p, project)` keeps (an
   `os.walk` pruning ignored dirs); `metadata.json` is not the step's (L461), so its age never
   counts. The check runs before any daemon state, so the two
   mtimes and `behind_since` (the first check that found the cache behind) go on the stamp on
   every tick that reaches it, busy or not (D4).
3. Paused (`Watchdog.is_paused`, `rmx hub pause`) → `skipped:paused`. `discovery.daemon_status`:
   absent → `skipped:not_running`; alive and not answering → `busy`.
4. `<root>/tldr-refresh.lock` (`fcntl`, non-blocking; `rmx tldr-warm` takes it too) held, or the
   daemon lists a `running` ingest job (`ingest_gmd_status`, no id) → `busy`.
5. The binary: `REFMATRIX_TLDR_BIN`, else `shutil.which("tldr")` on the hub's PATH (the launchd
   PATH has `~/bin`, `launchctl._LAUNCHD_PATH_DIRS`; a shell alias is never seen). None →
   `failed`, naming the variable and the PATH searched.
6. `tldr warm <project>` only (no `--lang`, as `tldr-warm`; no `tldr semantic index`, L461),
   through `run_bounded`: argv prefix `/usr/bin/nice -n $RMX_TLDR_NICE` (10), `cwd=project`,
   `start_new_session=True`, no `preexec_fn` (the hub is multi-threaded), the offline env (D5),
   stdout and stderr to `<hub home>/maintain-logs/<store>-<8 hex of root>.tldr_refresh.log` (the
   last run; the one before as `.prev`), `RMX_TLDR_TIMEOUT_S` (1800, D3), the process group
   SIGTERM then SIGKILL on timeout. rc ≠ 0, a timeout, or a `call_graph.json` mtime that did not
   advance ("is <bin> llm-tldr?", as `tldr-warm` warns) → `failed`.
7. The call-graph ingest, the narrow path sync runs on a `.py` touch (`sync.py` → `_ingest_tldr`),
   through the store's daemon only. No op runs it alone today: `sync_files` reaches it only
   through a file list and holds `_store_lock` for the whole pass, and `ingest_path_start` is the
   whole tree (1,983 s and 62,068 entities on the manual run, markdown included). So the smallest
   new op: **`ingest_call_graph_start`** (`{path, partition}`), dispatched on the bg pool like
   `ingest_path_start` (not in `CLI_OPS`). It refuses a memory-only store, a file target and a
   missing `call_graph.json` before a job exists (bug-240's order), takes the single-active ingest
   slot (`_register_ingest_job`) and runs, through `_run_detached_job`, a new `ingest.py`
   `ingest_call_graph(s, project, *, yield_lock, yield_every, progress_cb)`: `_ingest_tldr` alone
   on `ingest_path`'s cooperative path (`_CommitWindow`, a lock hand-off every
   `RMX_INGEST_YIELD_EVERY_UNITS` (200), `_partition_keeping_yield`, `ingest-progress` lines), then
   a snapshot request. No markdown, tree walk, Python semantic pass, `derive_called_by` (the call
   graph writes `called_by` itself) or `ingest` derive stamp (it is not a whole ingest). It adds
   and updates and removes nothing, as sync's path. The hub calls `daemon.call(root,
   "ingest_call_graph_start", {path: project, partition: discovery.resolve_partition(root,
   cwd=project)}, timeout=30, retries=0)`; no in-process fallback. The `job_id` is stamped before
   the first poll. A start that errors or times out → `failed` ("start not confirmed"), never
   re-sent.
8. Poll `ingest_gmd_status(job_id)` (generic over ingest jobs) every `RMX_MAINTAIN_POLL_S` (10)
   until `done` → `ok`, `error` → `failed` (the job's error), an unknown id → `failed` ("job lost;
   the daemon restarted?"), or `RMX_MAINTAIN_STORE_BUDGET_S` (1800, 17.2's knob) →
   `still_running`. A stamped job is polled on later ticks, never re-sent; after
   `RMX_MAINTAIN_STUCK_AFTER` (2) budgets it is `stuck` and stops blocking (17.2 R4).

Stamped as done for the day (`last_attempt`): `ok`, `failed`, `skipped:fresh|
not_warmed|memory_only|missing`. Due again next tick: `busy`, `deferred`, `skipped:paused|
not_running`, `interrupted` (the hub stopped mid-step: its children killed, one `hub.log` line).
{#d2-stamped}

## D3. The stores and the bounds {#d3-bounds}

- **Roster:** `discovery._roots_from_launchd()`, resolved, sorted (17.2 R3). Never
  `registry.json`, the cwd or a tree walk.
- **One store at a time:** a tick runs synchronously on the one thread; the next store starts only
  after this one leaves its step. `still_running` stops the run: the rest are `deferred`.
  `stuck` does not.
- **Single-flight:** the one thread; `hub.lock` (one hub); the refresh lock against a by-hand
  `rmx tldr-warm`; the daemon's single-active ingest guard (`_register_ingest_job`).
- **Busy is not down:** `busy` is never `skipped:not_running` and never `failed`.
- **Window:** the run starts at `RMX_HUB_MAINTAIN_AT`; a night missed asleep runs at the next
  wake (d-1), possibly in the working day, where the nice level keeps it out of the way.
- **Defaults, from the manual run** (`workflow/review-output/tldr-warm-timing-2026-12-02.log`,
  this tree): `tldr warm` took 480 s, so `RMX_TLDR_TIMEOUT_S` is 1800 (3.75×). The narrow ingest
  is not measured alone, and `.refmatrix/sync.log` records no durations. The nearest number: the
  manual ingest's `code+docs: tldr/tree` phase (`rmxd.log`, job `ingest-339978`, elapsed 11 s →
  22 s) took 11 s for the metadata or the call-graph reader (the run's source is not logged)
  over a 4.1 MB `call_graph.json` of 20,297 edges, so tens of seconds is the estimate, and 17.2's
  1800 s budget is a ceiling. viascope's warm is unmeasured: its first nightly log times it, and a
  timeout there is a loud `failed` naming the knob.
- **A tick that raises** is one `hub.log` line and the in-flight (store, step) is `failed`; the
  thread lives on. Never `except: pass`.

## D4. Where it is seen {#d4-seen}

- **Stamp** (`maintain.json`, per (root, step)): `last_attempt`, `last_success`, `last_outcome`,
  `consecutive_failures`, `last_error` (≤ `CAUSE_MAX_CHARS`: rc, the stderr tail, the log path),
  `log`, `job_id`, `budgets`, `checked_at`, `cache_mtime`, `newest_py_mtime`, `behind_since`
  (cleared by a fresh check or an `ok`). Unreadable: no step
  runs, the file is never rewritten, one `hub.log` line per change, `rmx hub status` says it.
- **`hub.log`:** one line per change of a (store, step)'s outcome, and every `failed` or
  `stuck`, naming the store, the cause and the log. A malformed
  `RMX_HUB_MAINTAIN_AT` disables the steps with one line naming the value; `off` writes
  `maintenance disabled (RMX_HUB_MAINTAIN_AT=off)`.
- **SessionStart** (in the failing store's project): a `failed` or `stuck` outcome,
  and a cache behind its newest `.py` since `behind_since` for more than `RMX_TLDR_STALE_H` (48)
  (once, until an `ok` clears it with one `hub.log` line), each append ONE row `{ts, kind:
  "maintain", hook: "hub maintain", event: "tldr_refresh", outcome, cause}` to
  `<root>/hook_failures.jsonl` (one `O_APPEND` write, CF1's D4 discipline). `FAILURE_KINDS` gains
  `maintain`; `failure_report` says new rows once, one line: `rmx maintain: N tldr_refresh
  problem(s) since <ts> (last: <outcome>: <cause>), newest <ts>`. `rmx telemetry --context` counts
  `maintain N`. A failed scheduled job (D1) writes the same row with `event: <op>`.
- **`rmx hub status`** (and `--json` key `maintain`), read from the file, so it prints with the
  hub down too ("hub not running: no refresh is scheduled"): per (store, step) the outcome and its
  time, the last `ok`, the failure count, the cause and log, and the cache's lag behind its newest
  `.py` as of `checked_at`, flagged `STALE` past `RMX_TLDR_STALE_H`. This is bug-526's cache-age
  report.
- **Not seen, stated:** with the hub down nothing checks and no row is written; `rmx hub status`
  says the hub is down.

## D5. External calls {#d5-offline}

The nightly step runs no model (warm only, L461). D5 stands for `rmx tldr-warm` by hand: its
`--semantic` still runs `tldr semantic index`, which loads `BAAI/bge-large-en-v1.5` (1.3 GB) and,
with stdin not a TTY, downloads it when uncached (`tldr/semantic.py` `_confirm_download`;
bug-531). Every tldr run `run_bounded` starts, both of `tldr-warm`'s and the nightly warm, gets
`HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` in its starting env, with `TLDR_AUTO_DOWNLOAD`
removed (one runner, one env): an uncached model fails the run, loudly, naming `hf download
BAAI/bge-large-en-v1.5`. It is cached on this machine today.

## RED tests {#red}

A real hub child (`rmx hub start --no-detach --no-http`, `RMX_HUB_MODELS=0`,
`RMX_HUB_QUEUE_ALERT_INTERVAL=0`, `RMX_HUB_MAINTAIN_AT=00:00`, tick 0.2 s) in the 23.0 sandbox; real
test daemons under a short `mkdtemp()` root, listed by plists in the sandbox's LaunchAgents dir;
SessionStart through its generated entry (`instruction_units_support.session_report`). The one
fake is the `tldr` process: `tests/fake_tldr.py` at `REFMATRIX_TLDR_BIN` records argv, env,
priority, pgid and start/end times, and writes the cache files a spec file names (or exits N with
stderr, sleeps, writes nothing); RED registers it in [[test_mock_registry]]. Busy states are real:
a SIGSTOPped daemon, `tests/held_writer.py`'s held lock, a held refresh lock. File
`tests/test_hub_maintain.py` unless named. "No stamp" is `AssertionError: no tldr_refresh stamp for
<root> within 15.0 s`.

| # | test [cases] | entry point | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_stale_cache_is_refreshed_and_ingested_by_the_hub` | hub tick (the daemon `--no-watch`), `rmx query`, `rmx hub status --json` | `warm` once and no `semantic` run, nice ≥ 10, offline env; `calls:<new callee>` answers through the daemon (one `done` `ingest_call_graph_start` job); a `.md` written after the daemon started is still absent (call graph only); stamp and status `ok`; one `maintain` bus message; no second run | no stamp |
| R2 | `test_a_store_the_step_must_not_touch_is_skipped` [fresh: call graph newer than every `.py`, `metadata.json` older; not_warmed; global store with a planted `.tldr/cache` beside it; plist root gone] | hub tick | the fake never runs for it; `skipped:<reason>` stamped and shown | no stamp |
| R3 | `test_due_is_once_a_scheduled_day_with_one_catch_up` [before AT; after AT; stamped today; asleep 2 days; off; malformed] + a hub case (stamp 3 days old: one run over 5 ticks) | `maintain.due`, hub tick | per case | `ModuleNotFoundError: No module named 'refmatrix.maintain'` |
| R4 | `test_a_failed_refresh_is_said_once_on_every_surface` [warm rc 3; warm timeout; no cache written; no binary; warm writes an unparseable `call_graph.json`] | hub tick, SessionStart twice, status, telemetry | `failed` and the cause per case (the last: the job's `error`); the stderr in the log; the timed-out group gone; no ingest job for the first four, one ended `error` for the last; one `hub.log` line; one row; one `rmx maintain:` line, then none | no stamp |
| R5 | `test_a_busy_daemon_is_not_a_down_one` [SIGSTOP; running ingest job; refresh lock held; daemon stopped] | hub tick | `busy` (stopped: `skipped:not_running`), still due; refreshed once released; with `RMX_TLDR_STALE_H` tiny, one stale row, cleared by the `ok` | no stamp |
| R6 | `test_a_long_ingest_is_polled_never_resent_and_stuck_stops_blocking` | 2 stores, A held, budget 1 s | tick 1: A `still_running`, B `deferred`; tick 2: A `stuck` (one row), B `ok`; A's daemon lists ONE job; released: A `ok`, stuck cleared in `hub.log` | no stamp |
| R7 | `test_stores_run_one_at_a_time_from_the_launchd_roster` | 2 plist stores, 1 registry-only, a cwd store | no overlap, path order; the other two never run | no stamp |
| R8 | `test_pause_and_off_stop_the_step` [`rmx hub pause` then `resume`; `AT=off`] | CLI, hub tick | paused: skipped, then runs after resume; off: no run, the disable line | no stamp; off: `'maintenance disabled' not in hub.log` |
| R9 | `test_scheduled_jobs_run_one_at_a_time_waited_and_logged` [`checkpoint` and `vacuum`; `ingest` on the global store (exit 1); unreadable `schedule.json`; `rmx hub schedule add` on it] | hub wake, CLI | job logs with exit codes; job 2 starts after job 1 ends; exit 1 and its stderr in `hub.log` and a row; one unreadable line, the step still runs; `add` exits 1, file byte-identical | `no job log for checkpoint under <home>/maintain-logs`; add: file rewritten |
| R10 | `test_hub_status_names_each_refresh_and_cache_age` [hub up; hub stopped] | `rmx hub status`, `--json` | rows from R4's and R1's ticks: outcome, lag hours, `STALE`, log path, in both states | `KeyError: 'maintain'` |
| R11 | `test_tldr_warm_runs_offline_and_yields_to_a_refresh` [`--semantic` env; lock held] (`tests/test_sync_and_extras.py`) | `rmx tldr-warm` | offline env on both runs; exits 1 naming the lock and its holder | `HF_HUB_OFFLINE not '1' in the semantic run's env (None)`; `exited 0 while a refresh held the lock` |
| R12 | `test_the_hub_plist_passes_maintenance_knobs` [`RMX_HUB_MAINTAIN_AT`; `REFMATRIX_TLDR_BIN`] (the file holding `render_hub_plist`'s env tests) | `render_hub_plist` | passed through when set, absent when not | `KeyError: 'RMX_HUB_MAINTAIN_AT'` |
| R13 | the op's refusals, by extension: `ingest_call_graph_start` joins the op lists of `test_the_daemon_op_refuses_a_file_naming_sync` (`tests/test_ingest_refuses_a_file.py`) and `test_daemon_ingest_ops_refuse_before_registering_a_job` (`tests/test_memory_only_guard.py`); a case beside the first for a project with no `call_graph.json` | `daemon.call` on a real test daemon | refused, named, and no job registered (`ingest_gmd_status` lists none) | the assertion message carries `unknown op: 'ingest_call_graph_start'` |

{#red-table}

**Mutations, each must FAIL the named test:** maintenance on `_queue_alert_loop`, the whole-tree
`ingest_path_start` in place of the call-graph op, or a `semantic index` run in the step → R1;
offline env dropped → R1, R11; global store warmed, a fresh store refreshed, or freshness judged
by `metadata.json` → R2; no catch-up, or stacking → R3; output to `/dev/null`, a timeout read as
`ok`, the child left running, a job `error` read as `ok`, or SessionStart said twice → R4; busy read as down or failed → R5; a still-running job re-sent, or no
`stuck` ceiling → R6; `discover_roots()` as the roster → R7; the pause ignored → R8; `Popen`
without a wait, or `add_job` overwriting an unreadable file → R9; the op registering its job
before a refusal → R13. {#mutants}

## Files {#files}

New `src/refmatrix/maintain.py` (the thread, registry, due rule, stamps, run, `run_bounded`) and
`src/refmatrix/tldr_cache.py` (binary, freshness, refresh lock, offline env, the step); `hub.py`
(start and stop the `Maintainer`, `status()` reads `maintain`); `scheduler.py` (D1);
`cli/ingest_cmds.py` (`tldr_warm` on `tldr_cache`); `cli/hub_cmds.py` (`hub status`, `schedule
list`); `instructions.py` (`FAILURE_KINDS`, `failure_report`); `telemetry.py`
(`instructions_lines`); `ingest.py` (`ingest_call_graph`); `daemon.py` (the
`ingest_call_graph_start` op in `OPS`, not in `CLI_OPS`); `launchctl.py` (`render_hub_plist`
passes `RMX_HUB_MAINTAIN_AT`, `REFMATRIX_TLDR_BIN`); docs: `docs/SYSTEM.md` (the hub's nightly
refresh). Tests: new `tests/test_hub_maintain.py`, `tests/fake_tldr.py`;
`tests/test_sync_and_extras.py`; `tests/test_ingest_refuses_a_file.py`;
`tests/test_memory_only_guard.py`; the hub plist test file; `workflow/test_mock_registry.md`. No
`store.py` or `verbs.py` change: the op has no verb (only the hub calls it; ADR 0008 keeps raw ops
on line-JSON), and `payload_ingest` stays where it is. {#files-body}

## Specs this changes {#specs-changed}

17.2: its Why says `_queue_alert_loop` is the hub's only periodic loop; `Scheduler`'s thread
predates it (ARCH-DRIFT), and this slice retires it. 17.2 R2 gains the step kind (D1), the
outcomes `busy`, `interrupted`, `skipped:fresh|not_warmed|memory_only|missing`, and
the stamp fields of D4; 17.2's owner records them when it resumes. Plan-33 `#scheduler`: the one
scheduler exists after this slice. 33.2: the hub is a third writer of `hook_failures.jsonl` to move
onto `jsonl_ledger`. On approval ch-architect amends ADR 0007 `#dispatcher-failure` (the hub's
`maintain` rows share the file and the report). {#specs-changed-body}

## Revision for L461 (2026-12-03) {#revision-l461}

The user answered Q210 = a (L461): the nightly step runs `tldr warm` only and ingests only the
call graph. Status stays `approved` (L459); this revision applies the answer.

| change | where |
|---|---|
| `tldr semantic index` leaves the nightly step, and with it `degraded` and R4's semantic case; it joins when bug-529 decides what reads `metadata.json` | D2 step 6, D2 stamped list, D4, R1, R4, specs changed |
| freshness is `call_graph.json` against the newest `.py`; `metadata.json`'s age no longer counts (else every night would refresh) | D2 step 2, R2, mutants |
| the ingest is the call graph only, through a new daemon op `ingest_call_graph_start` (cooperative, single-active slot, polled by job id), not `ingest_path_start`'s whole tree (1,983 s, 62,068 entities); `payload_ingest` no longer moves | D2 steps 7-8, Files, R1, R13, mutants |
| the defaults come from the manual run: warm 480 s → `RMX_TLDR_TIMEOUT_S` 1800; the narrow ingest unmeasured alone, estimated from the 11 s `tldr/tree` phase | D3 |
| D5 stands for `rmx tldr-warm` by hand (its `--semantic`, both runs offline) | D5, R11 |
| no graphify step: `graphify update` misses `module.func()` calls as tldr does (L461); bug-526's second half is POP row 1r | out of scope here |

Stated, not fixed here: `metadata.json` now ages after each nightly run, and a by-hand
`source="auto"` ingest (`rmx ingest`) reads it before the call graph, so that run takes the older
calls. bug-529 owns what reads `metadata.json`. {#revision-l461-body}

rel: derives-from -> [[bug_registry#bug-529]]

## Questions {#questions}

Answered by L459 (the user, 2026-12-02): approved; Q-a = Q208 (a), Q-b and Q-d = Q209 (a). Q-c is Q210, answered by L461 (a): warm only and the call-graph ingest ([[#revision-l461]]). {#answers}

- Q-a: `rmx hub schedule` and `schedule.json` (no file on this machine): **(a, rec)** keep them,
  their jobs on the new thread (D1); (b) retire both here. {#q-a}
- Q-b: a durable per-store off (`rmx switch tldr-refresh off`, a `SWITCHES` row): **(a, rec)**
  not now: the opt-in is the cache a by-hand warm leaves, with `rmx hub pause` and `AT=off`; (b)
  add it here. {#q-b}
- Q-c: `rmx tldr-warm --semantic` writes `metadata.json` and then ingests with `source="tldr"`,
  which does not read it (`ingest._ingest_path_inner`), while `docs/SYSTEM.md` reads as if it
  did: **(a, rec)** a bug row (the lead's id), fixed apart; this step keeps `source="tldr"` (D2
  step 7); (b) fold it here. {#q-c}
- Q-d: the tldr children at macOS background QoS too (`taskpolicy -b`), for a catch-up in the
  working day: **(a, rec)** nice only, until the manual refresh measures the load; (b) both. {#q-d}
