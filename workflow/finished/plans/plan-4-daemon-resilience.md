---
gmd: "0.1"
id: plan-4-daemon-resilience
title: "A read never kills the daemon; index corruption is repaired in-band; supervisors never SIGKILL a working daemon"
tags: [plan, remediation, bsd]
metadata:
  node_type: plan
  status: completed
  created: 2026-09-14
  bsd_findings: "#bs-3, incident 2026-09-14, G3, G9"
---

# Proposed Plan: A read never kills the daemon; index corruption is repaired in-band; supervisors never SIGKILL a working daemon {#root}

**Date:** 2026-09-14
**Status:** Accepted
**Location:** `workflow/finished/plans/plan-4-daemon-resilience.md` — permanent home; stage is `metadata.status`.

rel: evidence-for -> [[bsd-0661-e2e-memory-bridge]]
rel: depends-on -> [[constitution]]
rel: implements -> [[tdd-governance]]
rel: specifies -> [[task-4.1-plan-4-daemon-resilience]]
rel: specifies -> [[task-4.2-plan-4-daemon-resilience]]
rel: specifies -> [[task-4.3-plan-4-daemon-resilience]]
rel: specifies -> [[task-4.4-plan-4-daemon-resilience]]
rel: specifies -> [[task-4.5-r4-remedy]]
rel: specifies -> [[task-4.6-r5-remedy]]

## Context {#context}

BSD #bs-3 + the 2026-09-14 incident: `_op_learn_from_grep` (fed by every `rmx grep` miss, including the PreToolUse rewrite)
upserts entities unguarded; with a drifted entities PK/UNIQUE ART index the daemon fast-exits, launchd respawns it, the next grep
kills it again (39 runs). Boot-time repair rebuilds only `idx_entity_links_lk_concept`. The corruption itself came from the hub
watchdog `kickstart -k` (SIGKILL) on a daemon that was merely reconnecting to an idle-evicted model worker. Separately, the
orderly launchd service spawned 11,251 times behind a manual unsupervised daemon.

## Proposed Approach {#proposed-approach}

1. Read surfaces degrade: `_op_learn_from_grep` catches DuckDB fatals, logs `learn skipped: store invalid`, returns
   `{"added": 0, "skipped": "store-invalid"}`, and sets `d._repair_needed = "entities"` + writes `.refmatrix/repair.needed`.
   Fast-exit remains for write ops.
2. `rmx repair-index --entities` (in-band, daemon-routed op `repair_entities`) = the offline recipe: rebuild `entities` from
   itself with fresh PK/UNIQUE + 5 secondary indexes, abort on real dup groups, CHECKPOINT; boot runs it when `repair.needed`
   exists (before serving) and clears the marker; `daemon status` shows `repair pending`.
3. Watchdog: a daemon heartbeat file (`.refmatrix/heartbeat`, touched every 5 s by a thread that holds no locks) lets
   `hub.Watchdog._check` classify `dead` (pid gone or heartbeat > 60 s stale) vs `busy` (pid alive, heartbeat fresh, ping slow);
   busy never restarts; `_restart` sends graceful `daemon stop` first and only `kickstart -k` after `RMX_HUB_KILL_GRACE_S` (30).
   The model-worker reconnect path becomes non-blocking for the ping responder.
4. `rmx daemon start` under a supervisor that finds an unsupervised live daemon on the same root: stop it gracefully, adopt the
   root, log `adopted unsupervised daemon pid=…` — no permanent exit-1 loop. Apply to orderly.

## Open Questions {#open-questions}

### Q1: Q1 Repair in the daemon process or a lean subprocess? {#q1}
**Status:** RESOLVED

**Decision:** In the daemon at boot BEFORE the store is opened for serving (single writer, no contention); the 0.3 s rebuild on 75k rows makes it cheap.
**Rationale:** see Decisions Log.

### Q2: Q2 Heartbeat file vs richer ping? {#q2}
**Status:** RESOLVED

**Decision:** File. A ping that must go through the socket accept loop is exactly what blocks when the daemon is busy.
**Rationale:** see Decisions Log.

## Decisions Log {#decisions-log}

| # | Question | Decision | Date |
|---|----------|----------|------|
| Q1 | Q1 Repair in the daemon process or a lean subprocess? | In the daemon at boot BEFORE the store is opened for serving (single writer, no contention); the 0.3 s rebuild on 75k rows makes it cheap. | 2026-09-14 |
| Q2 | Q2 Heartbeat file vs richer ping? | File. A ping that must go through the socket accept loop is exactly what blocks when the daemon is busy. | 2026-09-14 |
| Q3 | (task 4.3) Move the model-worker reconnect off the ping responder? | Not as separate machinery: the probe is already bounded (plan 1, `PROBE_TIMEOUT_S` 5 s, no retry) and runs on the worker pool, and with the heartbeat file the supervisor no longer reads the ping for liveness at all. Recorded in [[impl-task-4.3-plan-4-daemon-resilience#responder]]. | 2026-09-14 |
| Q5 {#q5} | (r1 #s-7) What does the heartbeat prove? | Serving progress, not scheduling: once the cli pool exists the tick is a no-op the pool must complete within the interval; a deadlocked pool stops the heartbeat and the watchdog's wedged branch is reachable for a 0.69 daemon. Before the pools exist (store open, boot repairs) the tick is unconditional. Amends Q2. | 2026-09-14 |
| Q6 {#q6} | (r1 #b-2/#b-3/#m-9) When may a supervisor signal or kill? | Signal first, wait after: `hub.graceful_stop` sends the `stop` op (or SIGTERM) and THEN waits `RMX_HUB_KILL_GRACE_S`; `daemon.stop_daemon` escalates to SIGKILL only when the heartbeat is stale or absent (a wedge) and reports what it did; adoption (gated on `RMX_SUPERVISED=1`, set by the plist) asks a live-or-busy predecessor to stop and the startup reap YIELDS to a fresh heartbeat instead of killing. | 2026-09-14 |
| Q7 | (r1 #b-4/#m-10) Which detector queues the repair? | Every one: `_fast_exit_if_invalidated` writes `repair.needed` before exiting; a degraded read arms a deferred exit (`RMX_DEGRADE_EXIT_S`, 2 s) so the boot repair is seconds away, not "next op". | 2026-09-14 |
| Q8 | (r1 #b-6) How does a deploy reach every store? | `rmx hub relaunch-fleet` (per supervised root: `daemon restart --relaunch`, verified) is the deploy step; `rmx hub status` prints each daemon's version and flags one that differs from the hub's as STALE. | 2026-09-14 |
| Q9 | (r2 #b-2, amends Q5) When does the heartbeat tick? | On COMPLETION of the no-op the cli pool ran, however late (`add_done_callback`): a saturated pool that is making progress ticks at its own pace; only a no-op that never completes (deadlock) stops the beat. r1 waited one interval and discarded a late result, so a busy daemon read as a wedge after 60 s. | 2026-09-15 |
| Q10 | (r2 #b-1/#b-4) What makes a start supervised, and how is the plist kept current? | `daemon.is_supervised_start`: `RMX_SUPERVISED=1` OR launchd's own `XPC_SERVICE_NAME` naming a `com.refmatrix.daemon.*` label (no re-render needed). The unsupervised gate is typed (`refuse_unsupervised_start`: up → refuse, busy → refuse, absent → serve; never reaps). `rmx daemon launchctl install --check` compares the installed plist with its render (flags recovered from the installed ProgramArguments); `relaunch-fleet` reinstalls a drifted plist (verified loaded) before restarting. | 2026-09-15 |
| Q11 | (r2 #b-3/#s-5, amends Q6) One stop order for every supervisor | `daemon.graceful_stop` (stop op if ping answers, else SIGTERM at t=0, THEN the grace, never SIGKILL) is the one implementation; `stop_daemon` = graceful_stop + (SIGTERM if the stop op was ignored) + the heartbeat-gated SIGKILL; `hub.graceful_stop` delegates. `RMX_HUB_KILL_GRACE_S` defaults to 45 s (3 pool drains at 10 s + the store close), and the watchdog waits one more grace before `kickstart -k` while the pid is alive with a fresh heartbeat (it is shutting down). | 2026-09-15 |
| Q4 {#q4} | (task 4.4) Operator step for orderly? | None: the supervised start adopts the unsupervised daemon on its own; the deploy at 21:54 did it (pid 39128 → 27922, launchd `runs` static). | 2026-09-14 |
| Q12 | (r3 #b-1, amends Q11) launchd is a supervisor too | ONE stop grace: `launchctl.EXIT_TIMEOUT_S` (45) is the plist's `ExitTimeOut`, the hub's `DEFAULT_KILL_GRACE_S` and the daemon's `DEFAULT_STOP_GRACE_S` (`RMX_STOP_GRACE_S` overrides). `rmx daemon restart` under launchd: pause the hub watchdog for the root, `graceful_stop` with the grace, `kickstart` WITHOUT `-k` when the daemon stopped (KeepAlive respawns it), `-k` only when it ignored the signal — said, because that is SIGTERM + a SIGKILL at ExitTimeOut. `_verify_relaunch` SIGKILLs a clinging predecessor only when its heartbeat is stale; a fresh one is working and the command fails loud. The standalone path uses the same grace and refuses to spawn beside a predecessor that is still alive. A forced plist reinstall (the drift fixer) and a forced hub reinstall stop the process gracefully BEFORE launchd's bootout, and the hub's plist carries `ExitTimeOut` too. Acceptance: zero `Sending SIGKILL` lines on `com.refmatrix.daemon.*` in launchd's log after the next `relaunch-fleet`. LIVE 2026-09-15 05:27–05:40 (`deploy-r6-r4.log`): two full `relaunch-fleet` runs (the first re-rendered all 8 plists; every label now `exit timeout = 45`, the hub too) — **0 `Sending SIGKILL` lines on `com.refmatrix.*`** in launchd's log since the deploy started (24 in the 4 h before). | 2026-09-15 |
| Q13 | (r3 #b-2, amends Q11) The shutdown produces its own signal | `shutdown.started` is written as the first act of serve_forever's finally and removed at boot; `Watchdog._await_shutdown` waits on THAT marker (younger than `daemon.SHUTDOWN_BUDGET_S`, 60 s = the drain's derivation) with the pid alive, bounded by what is left of the budget. The heartbeat is not read there: the shutdown stops it first, so its age only grows and the r2 guard could never fire (pattern guard-cannot-fire). The caller's precondition is written beside the callee's branch. Proven through `_check` on a real draining process. | 2026-09-15 |
| Q14 | (r3 #s-3) A relaunch is not a wedge | The watchdog's no-process branch kicks on the SECOND consecutive no-process tick (`noproc_counts`; launchd's KeepAlive covers the interval); `rmx daemon restart` under launchd pauses the hub watchdog for the root (`pause` RPC, 2 × grace + 60 s) and resumes after — a hub that is down is said, never fatal. | 2026-09-15 |
| Q15 | (r3 #s-4) The plist runs the caller's binary, never a dev tree | `render_plist` / `check` / `reinstall` / `install` take `rmx=`; `relaunch-fleet` passes the binary it resolved; `launchctl.binary_identity` asks the binary itself (`rmx version -v --json`) and `install` refuses a dev-tree binary before anything is booted out or written (`allow_dev` overrides); `check` names it as drift that must not be "fixed". | 2026-09-15 |
| Q16 | (r3 #m-5/#m-6) The kept pid, the said beat | `graceful_stop` records the pid it waited on (`report["pid"]`: pid file or ping-discovered) and `stop_daemon` escalates on it — a stale pid file no longer returns "stopped" on a running daemon; `Daemon._heartbeat_touch` logs a failed touch once per errno. | 2026-09-15 |

## Task Breakdown {#task-breakdown}

| Task ID | Title | Depends On |
|---------|-------|------------|
| 4.1 | learn_from_grep never fast-exits | — |
| 4.2 | repair-index --entities, in-band and at boot | 4.1 |
| 4.3 | Heartbeat + watchdog grace + graceful restart | — |
| 4.4 | Supervised start adopts an unsupervised daemon; fix orderly | — |
| 4.5 | r4 remedy: unknown binary fails closed, one stop grace, reachable `--allow-dev`, session ExitTimeOut ([[task-4.5-r4-remedy]]) | 4.4 |
| 4.6 | r5 remedy: upgrade honours a failed stop via the shared launchd helper, one binary resolver, the dev venv is a dev tree, session plist lifecycle, identity is not drift, no tree-dependent tests ([[task-4.6-r5-remedy]]) | 4.5 |

## Execution contract {#execution}

TDD per [[tdd-governance]]: RED test recorded to `workflow/review-output/` before GREEN; mutation check on every new test;
implementation summary per task under `workflow/implementation_summaries/`; then `@ch-bsd` over the plan's commit range —
remedy and re-review until the verdict is CLEAN; then the plan's `metadata.status` → `completed`.

## Status re-verification 2026-10-01 {#status-2026-10-01}

`in-progress` is CORRECT, not stale bookkeeping. The question was asked because
plan-12 closed several bugs in this area; it did not close this plan's round-4
verdict. Each finding below was re-checked against `master` at `0714a11`, in
code, today — not read off the report.

rel: depends-on -> [[bug_registry#registry]]

| r4 finding | State | Evidence |
|---|---|---|
| #b-1 hub plist has no `rmx=` / refusal / `check_hub` | **CLOSED** | bug-028, `7db2e38`. `render_hub_plist(*, port, host, rmx=None, allow_dev=False)` calls `_refuse_dev_tree`; `check_hub` exists; `hub launchctl install` gained `--check` / `--allow-dev` |
| #s-2 `binary_identity` says an unknown binary is not a dev tree | **OPEN** | the guard is still `if ident.get("dev_tree"):` at `launchctl.py:139`, `:549`, `:715` — `None` is falsy, so an old or unreadable binary still passes. One-line fix is still `is not False` |
| #s-3 one stop grace reaches 3 of 7 stop paths | **OPEN** | `daemon.py:6190` still reads `def stop_daemon(root, *, timeout: float = 5.0,` — the default nobody changed |
| #s-4 tests append to the LIVE `~/.refmatrix/hub.log` | **OPEN, and worse** | the live log now carries **104** lines naming a `/tmp/rmxp4-…` root and **50** naming `/nowhere`, against 43 total at the r4 audit. bug-023's family |
| #m-5 `install`'s `allow_dev` unreachable from any command | **OPEN for the daemon plists** | `allow_dev` is reachable now only via `hub_launchctl_install` (cli.py:2605). The daemon-side `install(..., allow_dev=)` still has no caller that passes it, and the refusal message still tells the operator to use it |
| #m-6 the session-indexer label carries launchd's 5 s | **OPEN** | `session_launchctl.py` contains **0** occurrences of `ExitTimeOut` |
| #s-2 (task 4.5, 2026-10-19) | **CLOSED** | `launchctl._identity_objection` is the one reading of `binary_identity`: anything but `dev_tree is False` objects. `_refuse_dev_tree` raises `identity unknown` naming the binary, the identity `error` and `--allow-dev`; `check` / `check_hub` return `(False, "… identity unknown …")`, never `drifted`. `tests/test_task4_5_r4_remedy.py` AC-1..AC-4 |
| #s-3 (task 4.5, 2026-10-19) | **CLOSED** | `stop_daemon(timeout=None)` resolves `stop_grace_s()`, so stop paths 1/5/6/8 (`daemon stop`, `compact`, `upgrade._default_restart`, hub UI stop) take it; `launchctl.install(force)` asks `daemon.stop_grace_s()`; `_respawn` raises naming the still-alive predecessor instead of spawning beside it. Watchdog `RMX_HUB_KILL_GRACE_S` and adoption `ADOPT_GRACE_S` deliberately unchanged. AC-5..AC-7 |
| #s-4 (task 4.5, 2026-10-19) | **CLOSED** | isolation by task 23.0's sandbox (AC-10 guard); the `_await_shutdown` marker-wait line now names its root (AC-11) |
| #m-5 (task 4.5, 2026-10-19) | **CLOSED** | `rmx daemon launchctl install --allow-dev` forwards to `install(allow_dev=)`; the refusal names the CLI flag. AC-8 |
| #m-6 (task 4.5, 2026-10-19) | **CLOSED** | `session_launchctl.render_plist` sets `ExitTimeOut` from `launchctl.EXIT_TIMEOUT_S`. AC-9 |
| todo G9 (task 4.5 R6, 2026-10-19) | **CLOSED** | bookkeeping: fixed by task 4.4 (`Daemon._adopt_unsupervised`, `tests/test_daemon_adopt.py`); the todo row now reads Done |

Three of these are one-liners (#s-2, #s-3, #m-6). #s-4 is the one worth doing
first: it is actively growing, and `hub.log` is the surface r3 used to prove the
watchdog's behaviour — a log 154 lines of which are tests cannot serve as
evidence for the next incident.
