---
gmd: "0.1"
id: finished-bugs
title: "Finished bugs — fixed and closed registry rows, moved whole from the bug registry"
tags: [process, bugs, archive]
metadata:
  node_type: registry
---

# Finished bugs {#root}

Fixed and closed rows of [[bug_registry]], moved here whole by `scripts/bug-registry-tidy.py` (the user, 2026-12-01). The registry keeps a one-line index row for each. {#lead}

rel: part-of -> [[bug_registry]]

## Rows {#rows}

### bug-001 {#bug-001}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** deploy venv `.pth` → dev checkout; `rmx`/daemons/hub ran uncommitted code (2026-09-14)
- **Files:** `~/refmatrix/.venv/.../__editable__.refmatrix-*.pth`, save-state memory step 4
- **Root cause:** absolute `pip install -e <dev tree>` into the deploy venv
- **Fix:** `upgrade.runtime_identity` + `verify_editable`; `rmx version -v`; memory rewritten (0.66.3)
- **Status:** fixed
- **Tags:** deploy, venv
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-002 {#bug-002}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** `rmx install-hooks --enforce` accepted but ignored (want() only honoured it with no project root)
- **Files:** src/refmatrix/hooks.py
- **Root cause:** forced branch unreachable from every production caller
- **Fix:** `if enforce is True: return True` (0.68.1)
- **Status:** fixed
- **Tags:** hooks
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-003 {#bug-003}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** `--force` stripped user hooks named `enforce-*.sh`
- **Files:** src/refmatrix/hooks.py `_RMX_HOOK_SIGNATURES`
- **Root cause:** prefix signature `.claude/hooks/enforce-`
- **Fix:** exact script names (0.68.1)
- **Status:** fixed
- **Tags:** hooks
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-004 {#bug-004}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** daemon wedged 300 s adopting a mute `models.sock`; `test_daemon_falls_back_when_shared_socket_does_not_answer` timed out
- **Files:** src/refmatrix/modelsrv.py, daemon.py `_model_client`
- **Root cause:** probe used the worker op timeout; a socket timeout (an OSError) triggered reconnect with the default timeout
- **Fix:** bounded `info(timeout=PROBE_TIMEOUT_S)`, no retry on TimeoutError (0.68.1)
- **Status:** fixed
- **Tags:** daemon, models
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-005 {#bug-005}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** Claude Code shell snapshots contained `set -o #`; user function bodies had grep rewritten to rmxgrep
- **Files:** bin/rmxgrep, hooks.AGENT_BASHRC_SECTION, cli.py `_grep_stdin_addendum`
- **Root cause:** BASH_ENV alias + expand_aliases + RMXGREP_MODE=rich in the snapshot shell; index note on stdout
- **Fix:** note → stderr (0.66.2); piped stdin = real grep; grep()/rg() functions (cf3d87d)
- **Status:** fixed
- **Tags:** grep, hooks
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-006 {#bug-006}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** `rmx ingest-gmd --detach` said "no daemon running" to a busy daemon; SessionStart catch-up skipped after every deploy
- **Files:** src/refmatrix/cli.py ingest_gmd
- **Root cause:** ping cannot tell busy from absent
- **Fix:** discovery.daemon_status busy → retry then busy-specific error (0.68.1)
- **Status:** fixed
- **Tags:** daemon, bridge
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-007 {#bug-007}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** `rmx_where` / `rmx_locate` / `rmx locate` returned stale (or empty) results from a long-lived process after the store changed; `test_locate_verb_finds_an_ingested_file_by_basename` → `{'results': []}`
- **Files:** src/refmatrix/search.py `cached_replica`
- **Root cause:** the cached read-only DuckDB connection stays bound to the OLD `catalog.read.duckdb` inode after the daemon's tmp+rename snapshot; the MCP server / hub never reopen
- **Fix:** `_snapshot_sig` (ino, mtime_ns, size) recorded at open; `cached_replica` reopens when it changes (plan-3 r1 remedy)
- **Status:** fixed
- **Tags:** search, replica, staleness
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-008 {#bug-008}

- **Opened:** 2026-09-14
- **Release:** ~0.71.0
- **Symptom:** `tests/test_repo_hooks_in_sync.py` red: `script rmxgrep-rewrite.py differs from the generator's render` — live `~/.claude/hooks/rmxgrep-rewrite.py` carried `RMXGREP = "/Users/tholley/claude_tools/refmatrix/bin/rmxgrep"` (dev tree) at 21:43 after a 21:31 deploy regen
- **Files:** src/refmatrix/search_hooks.py `install_search_hooks` / `render_scripts`
- **Root cause:** the rewriter bakes the GENERATOR's tree into a USER-GLOBAL script; any `install-hooks --apply` from the dev venv (a test without the `RMX_CLAUDE_HOOKS_DIR` redirect, an audit probe) overwrites the live hook with dev paths
- **Fix:** DURABLE FIX SHIPPED (task 6.5, 2026-09-16). Two defences: (a) `RMXGREP`/`RMXRG` became functions resolving from the tree that owns the `rmx` on PATH, so the rendered bytes no longer depend on the generating tree — proven by rendering from the DEV tree and executing it, which resolves `/Users/tholley/refmatrix/.venv/bin/rmxgrep` (deploy); (b) `install_search_hooks(apply=True)` refuses the user-global dir when `runtime_identity()['venv_tree']` != `path_rmx_tree()`, naming both trees and the `RMX_CLAUDE_HOOKS_DIR` escape. 24 tests; 2 mutations. **Graduated live 2026-09-16** (`workflow/deferral_registry.md:37`, GRADUATED LIVE on 0.72.2: the user-global `rmxgrep-rewrite.py` defines `RMXGREP()`/`RMXRG()` as functions with no baked tree path and `rmx install-hooks --check` reads in sync). At task close, before that deploy, `rmx` on PATH was the 0.69.1 build whose hook still carried `RMXGREP = "/Users/tholley/refmatrix/bin/rmxgrep"` — the DEPLOY tree, so correct, not drifted. (Row corrected 2026-10-19, W1-d: its not-verified-live caveat outlived the graduation by 15 days.) **CAVEAT CLEARED 2026-10-01 — verified live on the 0.73.0 deploy, independently by ch-bsd plan-6 r1 and by me.** `~/.claude/hooks/rmxgrep-rewrite.py:40` now reads `rmx = _shutil.which("rmx")` with `RMXGREP()`/`RMXRG()` resolving through it and NO tree literal anywhere in the file; all three user-global scripts are byte-identical to the current render; `rmx install-hooks --check` reports *hooks in sync*, and that check does cover the scripts (`hooks.py:630-639`), not just `settings.json`. The caveat had been stale for 15 days while `deferral_registry.md:37` already recorded the graduation — a row saying "not verified" is as misleading as one saying "fixed", and this family has now bitten twice (cf. bug-058)
- **Status:** fixed 2026-09-16
- **Tags:** hooks, dev-deploy
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family generated-config · guard -

### bug-009 {#bug-009}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** pytest died silently mid-run (no summary line) after `test_daemon_learn_guard` — `...........F.........` then nothing
- **Files:** tests/test_daemon_learn_guard.py, src/refmatrix/daemon.py `_arm_deferred_exit`
- **Root cause:** the degrade path arms a deferred `os._exit` thread (2 s); the test's `os._exit` monkeypatch was undone before it fired, so the REAL exit killed the test process
- **Fix:** the test sets `RMX_DEGRADE_EXIT_S=0.2` and asserts the deferred exit inside its patch; also `test_hub_watchdog` now records `hub.graceful_stop` instead of letting it signal a fake pid
- **Status:** fixed
- **Tags:** tests, daemon
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-010 {#bug-010}

- **Opened:** 2026-09-14
- **Release:** ~0.66.0
- **Symptom:** full suite at e1dba80: `test_coref.py::test_as_memory_ingest_emits_coref_linkage` → `assert None is not None` (row looked up as `note.md`); `test_phase8_mcp_sched.py::test_federated_concept_groups_by_project` → `assert set() == {'a', 'b'}`
- **Files:** tests/test_coref.py, tests/test_phase8_mcp_sched.py
- **Root cause:** production changes outran their tests' fakes: plan-5 5.1 (3039d2e) names bridged memories by stem, and plan-3 r2 moved `_live_roots` from `daemon_mod.ping` to `discovery.daemon_status` (busy ≠ absent) — the test patched the old seam, so the real probe ran against `/a/.refmatrix` and classified it absent
- **Fix:** tests look up `note` and patch `search.discovery.daemon_status`; the fake-signature sweep is the plan-6 6.4 registry pass
- **Status:** fixed
- **Tags:** test-fake, seam-drift, plan-6
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-011 {#bug-011}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** SessionStart in nine projects: `compile_guardrails: rmx memory sync-disk … exited 2: No such command 'sync-disk'` behind `>/dev/null 2>&1 || true` — edited guardrails never reached the store; plus two daemon boots died on `Could not set lock on file catalog.B.duckdb: Conflicting lock is held`
- **Files:** src/refmatrix/discovery.py `daemon_status`, src/refmatrix/cli.py `memory_sync_disk` / `_store` / `_ingest_gmd_sync`, src/refmatrix/hooks.py `_add_enforce_entries`, .claude/p20-0/compile_guardrails.py
- **Root cause:** (a) `daemon_status` said busy only when the socket file existed, but `serve_forever` binds the socket LAST — the boot window (pid alive, Store open, no socket) classified absent and the CLI opened the slot in-process; (b) plan-5 deleted `memory sync-disk` without sweeping callers, and the generated hook silenced the compiler
- **Fix:** (a) `pid_is_rmx` (live pid + command line names rmx/refmatrix) → busy with or without socket; `daemon status` renders `starting — socket not bound yet`; (b) alias restored as a thin forward to the bridge, compiler calls `ingest-gmd --as-memory` and fails the compile on a failed seed, SessionStart entry is a plain `if` with no redirect; tests `tests/test_plan5_remedy.py`
- **Status:** fixed
- **Tags:** busy-not-absent, boot-window, silent-hook, sync-disk
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-012 {#bug-012}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `test_stop_daemon_signals_first_when_ping_fails` → `stop_daemon` returned False after 7.5 s with `kill: SIGKILL (heartbeat infs stale)` although the SIGTERM'd child was dead
- **Files:** src/refmatrix/daemon.py `is_alive`
- **Root cause:** `os.kill(pid, 0)` succeeds on a ZOMBIE (our own exited child before `wait`), so a signalled child daemon looked alive for the whole grace and drew the stale-heartbeat SIGKILL
- **Fix:** `is_alive` first tries `os.waitpid(pid, WNOHANG)` — reaps/sees an exited child; a foreign pid (launchd's daemons) falls to the signal probe
- **Status:** fixed
- **Tags:** zombie, liveness, plan-4
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-013 {#bug-013}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** after `rmx hub relaunch-fleet` (098774a) the project and global labels were UNLOADED (`launchctl print` rc 113) while their daemons ran standalone (ppid 1, no adoption); the plist files on disk were current
- **Files:** src/refmatrix/launchctl.py `install` / `_wait_loaded`, src/refmatrix/cli.py `daemon_restart` (relaunch)
- **Root cause:** `install(force=True)` bootouts a RUNNING label, waits 3 s for it to leave the domain and IGNORES the result; the bootstrap then fails against the still-loaded (draining) label and the `load` fallback too, and `_wait_loaded(True)` only proves *something* is loaded; a moment later the old job finishes booting out → nothing loaded. `daemon restart --relaunch` then took the not-loaded branch and spawned a standalone daemon
- **Fix:** `install(force)` waits for the bootout to complete (up to the kill grace) and raises if the label is still loaded; after bootstrap it re-reads `launchctl print` and requires the rendered env; `check` compares the LOADED job's env too; `relaunch` on an installed-but-unloaded plist bootstraps it instead of spawning standalone. Live fix 2026-09-15 01:33: plain `install` on both roots → supervised daemons adopted the standalone ones
- **Status:** fixed
- **Tags:** launchd, install-force, plist, plan-4
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family daemon-concurrency · guard -

### bug-014 {#bug-014}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** every daemon logs `embed: hub-shared worker unusable (TimeoutError('timed out')); falling back to a private worker` at boot; `hub.log`: `models worker[rerank] warm in 2195.3s`, repeated `models role=rerank op=info failed: BrokenPipeError`; fleet back on 16 private workers (~450 MB each)
- **Files:** src/refmatrix/modelsrv.py `SharedWorkerClient` (daemon side), src/refmatrix/hub.py models supervisor
- **Root cause:** the daemon probes the shared worker with a 5 s timeout, but a COLD worker (first spawn, or re-created after the 900 s idle-evict) needs 10–20 s to load its model (36 min under the benchmark's CPU saturation), so every daemon that boots or reconnects while the worker is cold falls back to a private worker for good; the hub's `info` op on a still-loading worker breaks the pipe
- **Fix:** ROOT CAUSE (2026-09-15 02:35, hub.log): the `BrokenPipeError` lines are the hub failing to SEND the reply to a daemon whose bounded probe (5 s) had already given up while the worker was still loading (measured warm: embed 14.9 s, rerank 33 s) — the worker was never broken. Fix: `PROBE_TIMEOUT_S` 5 → 45 s so a booting daemon waits for a cold worker instead of going private; `ModelServer._handle` treats a client-side send failure as "client left" (worker kept) and drops a worker only when ITS pipe failed after `WorkerClient`'s own respawn-and-retry, and only that worker (a stale reference must not close the replacement — the bug-015 follow-up's first version did exactly that and cascaded across the fleet)
- **Status:** fixed
- **Tags:** models, hub, memory-footprint, cold-start
- **Prior:** `project_hub_version_handshake#fix` / unknown-transcript / check-gap
- **Seen:** 2 · family daemon-concurrency · guard -

### bug-015 {#bug-015}

- **Opened:** 2026-09-15
- **Release:** -
- **Symptom:** the project daemon wedges minutes after boot: ping answers, heartbeat goes stale (88 s), `rmx partition list` > 25 s, `hub queues` says busy, no job lines in rmxd.log; the hub watchdog restarted it 01:47, 01:53, 02:26 (`graceful stop … not answering ping (SIGTERM sent now)`); every hook probe in the window returned `[]`
- **Files:** src/refmatrix/daemon.py (`_reranker` / `_model_client`, the rerank under an op), src/refmatrix/modelsrv.py (hub worker proxy), src/refmatrix/scan.py `scan_prompt` (`shared_reranker()` unbounded)
- **Root cause:** hypothesis (no stacks: the daemon has no dump signal): the hub's shared rerank worker is broken (`models role=rerank op=rerank failed: BrokenPipeError` on every call) and a daemon-side rerank inside an op waits on it at the worker's 300 s default while holding the store lock; the CLI's `scan-prompt` blocks on the same worker for 20 s+ (killed at 20 s in the probe)
- **Fix:** remedied (root cause still a hypothesis; bug-014's cold-worker finding makes the daemon-side rerank-under-lock on a cold/mute worker the leading one): `SHARED_OP_TIMEOUT_S` (30 s) on the daemon's shared-worker client, `scan-prompt --timeout 5` (rerank probe 1 s) in the generator, `ModelServer._drop_worker` on a broken pipe, `kill -USR1 <pid>` dumps every thread's stack to daemon.stderr.log — `workflow/implementation_summaries/bug-015-daemon-wedge.md`; the next wedge gets a dump
- **Status:** closed: remedied
- **Tags:** wedge, rerank, shared-worker, heartbeat
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family budget-latency · guard -

### bug-016 {#bug-016}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** 21 `-p global daemon start --no-watch` processes alive (ppid 1) on deleted `/tmp/rmxh-*` roots, each holding a catalog + socket, from 21:09 to 01:57 (ch-bsd plan-5 r3 observation)
- **Files:** tests/test_verbs_migrated.py `home` fixture
- **Root cause:** tests that reach the global store spawn a global daemon under the tmp `RMX_HOME` (`hub.ensure_global_daemon`); the fixture's teardown only removed the directory
- **Fix:** the fixture stops the global daemon under its home before `rmtree`; the 21 leaked daemons were SIGTERMed 2026-09-15 03:2x (deleted roots, never live stores)
- **Status:** fixed
- **Tags:** test-leak, global-daemon, fixture
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-017 {#bug-017}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `test_recall_hook_wall_is_within_budget_on_a_held_writer` answered `[]` with an empty stderr (no busy word) once the partition probe read the replica first; first seen as order-dependent (the `Store.__init__` spy fired on a "bare" root that was in fact the seeded one)
- **Files:** tests/test_plan2_remedy.py (`_SilentDaemon(seeded=True)`), tests/test_plan3_remedy_r4.py
- **Root cause:** the seeded held-writer simulation created its catalog and CLOSED it, so the legacy `catalog.duckdb` was readable as a replica — a live daemon's exclusive lock refuses that read-only open; the fixture was less faithful than the daemon it simulates, and the replica-first probe exposed it
- **Fix:** the fixture holds its writer Store open for its lifetime (same-process DuckDB raises `Can't open a connection to same database file with a different configuration` on the read-only open — the lock conflict's in-process twin); the replica test snapshots first. Mutation C (`pytest-partition-probe-mutation.log`) proves the fidelity is load-bearing
- **Status:** fixed
- **Tags:** fixture-fidelity, held-writer, replica-first, order-dependent
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-018 {#bug-018}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `test_verb_call_distinguishes_busy_from_absent` asserted `pid={os.getpid()}` in the busy error and failed with the lookalike child's pid
- **Files:** tests/test_plan3_remedy_r2.py
- **Root cause:** the plan-4 r2 remedy pointed `_SilentDaemon`'s pid file at a child process whose argv carries `rmx` (the ps race); the plan-3 r2 test still expected pytest's own pid and was not in the runs since
- **Fix:** the assertion compares against `silent.pid`
- **Status:** fixed
- **Tags:** test-drift, busy-absent
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-019 {#bug-019}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** the per-prompt recall hook's rerank leg alternated "rerank failed (TimeoutError)" / "rerank skipped: shared worker unavailable" on an idle fleet while a bare probe answered in 10 ms
- **Files:** src/refmatrix/cli.py `_replica_memory_recall`, src/refmatrix/reranker.py `collect_rerank_docs`
- **Root cause:** the pool as extracted (10 memory docs, 28.7k chars, max 4.2k) costs the shared cross-encoder 4.8 s — the whole 5 s hook — and the worker keeps scoring after the client's deadline, so the next hook's 1 s probe queues behind it
- **Fix:** `collect_rerank_docs(doc_chars=)`; the hook passes `RERANK_DOC_CHARS`=700 (measured: 768 → 3.4 s, 512 → 2–3 s); todo G13 for the worker-reported cost. RECURRED 2026-09-15: the capped pool still costs 3.7-14.1 s under ordinary load and the leg times out every run - see bug-025, which supersedes this fix SUPERSEDED BY bug-025's fix (task 12.2): the rerank leg no longer alternates timeout/unavailable by accident — it either fits its budget (deadline-bounded, and the worker drops the frame if the caller gave up) or it skips and says the arithmetic.
- **Status:** fixed 2026-09-16
- **Tags:** rerank, shared-worker, hook-budget
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family daemon-concurrency · guard -

### bug-020 {#bug-020}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** launchd SIGKILLed five draining daemons in one night (`Service did not exit 5 seconds after SIGTERM. Sending SIGKILL.`), every one during `relaunch-fleet`; the boot-time index repair ran on every project boot
- **Files:** src/refmatrix/launchctl.py `render_plist`, src/refmatrix/cli.py `daemon restart`
- **Root cause:** the plist set no `ExitTimeOut` (launchd default 5 s) while the daemon's drain is up to ~50 s; the deploy step was a bare `kickstart -k` with no stop order first (ch-bsd plan-4 r3 #b-1)
- **Fix:** `ExitTimeOut` = `EXIT_TIMEOUT_S` (45) on every plist (relaunch-fleet re-renders on drift); `daemon restart` stops gracefully before the kick and kicks without `-k` when it stopped
- **Status:** fixed
- **Tags:** launchd, sigkill, deploy
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-021 {#bug-021}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `Watchdog._await_shutdown` returned in 0.0 ms from the only state its caller produces (heartbeat > 60 s stale), so the r2 remedy for the mid-drain SIGKILL never waited
- **Files:** src/refmatrix/hub.py `_await_shutdown`, src/refmatrix/daemon.py
- **Root cause:** the guard read the heartbeat, which the shutdown stops as its first act — a value the caller had already ruled out (pattern guard-cannot-fire, 4th sighting)
- **Fix:** the daemon writes `shutdown.started`; the watchdog waits on that marker bounded by `SHUTDOWN_BUDGET_S`; the test runs the CALLER (`_check`) on a real draining process
- **Status:** fixed
- **Tags:** watchdog, guard-cannot-fire, shutdown
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-022 {#bug-022}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** after `rmx hub launchctl install --force` printed `hub supervised`, `launchctl list` had no `com.refmatrix.hub` and `rmx hub status` said not running (deploy 2026-09-15 05:27); the fleet then relaunched with the hub down
- **Files:** src/refmatrix/launchctl.py `install_hub`
- **Root cause:** bug-013's shape in the hub twin: a 3 s bootout wait, then a bootstrap that landed on a job still unloading (read as loaded), then launchd finished the bootout and removed the label
- **Fix:** `install_hub` waits `BOOTOUT_WAIT_S` for the domain to release the label (error, never a shrug), bootstraps, settles `HUB_SETTLE_S` and re-checks, bootstrapping once more when the label vanished; three state-machine tests
- **Status:** fixed
- **Tags:** launchd, bootstrap-race, hub, quoted-line-sibling
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-023 {#bug-023}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** a real LaunchAgent `com.refmatrix.daemon.rmxp4-…` appeared for a deleted pytest tmp root (program = the test's fake `bin/rmx`), loaded, `runs = 1`
- **Files:** tests/test_plan4_remedy_r3.py `test_install_refuses_a_dev_tree_binary`
- **Root cause:** the test faked nothing below the refusal, so mutation P4-G (the refusal removed) let `launchctl.install` write and bootstrap a real plist — a test able to reach launchd when the code under test is wrong
- **Fix:** every launchd surface is faked in that test (`plist_path`, `LAUNCH_AGENTS_DIR`, `_migrate_legacy`, `is_loaded`, `subprocess.run`), asserting zero `launchctl` calls; the stray label was booted out and its plist removed
- **Status:** fixed
- **Tags:** test-hygiene, mutation-side-effect, launchd
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-024 {#bug-024}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** after the fleet relaunched while the hub was down (bug-022), every daemon booted with PRIVATE embed + rerank workers (16 model processes = bug-014's count) and kept them after the hub returned; the shared rerank worker then scored 10 × 700-char docs in 16–25 s (0.7 s for one), and every per-prompt hook rerank timed out
- **Files:** src/refmatrix/daemon.py `_model_client` (the adoption probe runs once at boot)
- **Root cause:** a daemon that goes private never re-probes the shared worker; N torch processes on one CPU oversubscribe its threads (the reason sharing exists)
- **Fix:** FIXED (task 12.1, G14). `Daemon._maybe_adopt_shared` re-probes the shared model socket on the daemon's existing background tick for any role still holding a private worker, and on a successful bounded `info` swaps the client under `_worker_lock`, closes the private worker and drops the cached proxy — so a call already in flight finishes against the worker it started with. Failure keeps the private worker serving and backs off (`RMX_SHARED_REPROBE_S` 300, doubling to `RMX_SHARED_REPROBE_MAX_S` 1800), so a host that will never have a hub does not probe at full rate. `RMX_SHARED_MODELS=0` still outranks it. The split is now VISIBLE as well as self-healing: `Daemon.worker_kinds()` -> `_store_health['workers']` -> hub row `private_workers` -> a `rmx hub queues` flag. Tested against a real unix socket speaking the real frame protocol (stub worker, no torch); the 16-process fleet replay is not reproduced in the suite
- **Status:** fixed 2026-09-16
- **Tags:** shared-worker, private-fallback, cpu-contention
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-025 {#bug-025}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** the deployed per-prompt recall hook reranks nothing under ordinary load: 7/7 runs of the exact hook argv burned the full 5 s budget (5.23–5.27 s) with `rerank failed (TimeoutError: timed out)` and 0 of 5 rows reranked, returning exactly what `--no-rerank` returns in 0.79 s (ch-bsd plan-2 r9, 05:48–06:02, load 3.5–5.8)
- **Files:** src/refmatrix/cli.py `_replica_memory_recall` (`RERANK_DOC_CHARS`=700), src/refmatrix/reranker.py `collect_rerank_docs` / `apply_rerank`, docs/architecture/todo.md G13
- **Root cause:** bug-019's fix capped the pool until ONE measurement fit; the cost was never made knowable to the caller. Real memory prose at 700 chars is the expensive case — the identical capped 10×700 pool sent straight to `models.sock` took 9.26 / 14.08 / 3.72 s on three consecutive tries (synthetic filler at the same size: 1.00 s), and one serialized worker serves every hook of every session. The 1.7–2.8 s acceptance number was taken 40 s after `relaunch-fleet`, the quiet window
- **Fix:** FIXED (task 12.2, G13) — acceptance pending deploy. Cost is now KNOWABLE before the call: the rerank worker keeps a seconds-per-doc EMA over real scoring calls only (a warmup `info` never seeds it) and reports `cost_s_per_doc` + `scored_docs`; `ModelServer` adds `queue_depth` (the term bug-019's fix was missing — one serialized worker serves every hook of every session); `reranker.estimate_rerank_s` = `(1+queue) x docs x cost` in ONE place, called by both legs. `RemoteReranker` holds a DEADLINE (so a 4 s probe leaves 1 s, not 5) and raises `RerankSkipped` naming docs, per-doc cost, queue depth and the remaining budget; `_replica_memory_recall` and `context._rerank_bodied` catch it, keep retrieval order and SAY the numbers. Second half: the `rerank` frame carries the deadline and the worker DROPS it at dequeue (`deadline expired N.NNs ago; not scored`) — verified against a real cross-encoder — so an abandoned request stops starving the caller behind it. Measured: `workflow/measurements/rerank-cost-budget-0916.md`. The skip cannot fire live until the HUB runs this worker code: the deployed 0.71.0 `info` carries no cost, and a missing cost is treated as unknown, never guessed **ACCEPTANCE MET 2026-09-16 after deploying 0.72.0** (fleet relaunched, hub restarted so its model workers run this code): four runs of the exact deployed hook argv across two windows two and a half minutes apart, load 3.9-4.5 — **20 of 20 rows reranked**, 4.77-5.15 s, against 0 of 5 with `rerank failed (TimeoutError)` four hours earlier on the same machine. No skip warning fired, which is correct: the worker reports a real cost, the estimate fits, the leg runs. `workflow/measurements/rerank-cost-budget-0916.md#acceptance`
- **Status:** fixed 2026-09-16
- **Tags:** rerank, shared-worker, hook-budget, cost-measured-idle, plan-2
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-026 {#bug-026}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `rmx memory get <name> --degree 1` prints the body then dies on the DEPLOYED 0.69.1, in every daemon state: `NameError: name 'daemon_mod' is not defined. Did you mean: 'daemon_job'?` at cli.py:9708
- **Files:** src/refmatrix/cli.py:9708 (`if daemon_mod.ping(root):` in `memory_get`'s `--degree` tail) vs :9662-9690 (the r5-rewritten body)
- **Root cause:** the plan-3 r5 remedy (a035117, in dfc0e62) routed `memory get`'s daemon branch through `_verbs.memory(action="get", …)` and dropped the function-local `from refmatrix import daemon as daemon_mod`; the `--degree` tail thirty lines below still calls it, and there is no module-level binding. 169 tests pass at HEAD because NO test invokes the flag
- **Fix:** FIXED 763aaa0 (round 7): the tail routes through `verbs.attach_context` — the bundle verb the recall twin already calls, so the capability has ONE implementation — bounded by `MEMORY_CONTEXT_TAIL_S` (30 s) and skipped entirely when the read leg already fell to the replica. Three tests; mutation A (the tail back to its own `daemon_mod.ping`) kills all three
- **Status:** fixed
- **Tags:** dead-flag, verb-migration-residue, plan-3
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-027 {#bug-027}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `rmx memory promote <name>` on a held writer waits **180.2 s** and exits 1 with EMPTY output (unhandled `TimeoutError`, raw traceback); the verb twin `verbs.memory(…, "promote")` waits 90.2 s (3 × 30 s) before `VerbBusyError` — 3× its own stated bound
- **Files:** src/refmatrix/cli.py:9744-9750 (`memory_promote` behind a bare `daemon_mod.ping`), :9513-9525 (`_memory_daemon_call` default `timeout=60.0, retries=2`), src/refmatrix/verbs.py:1100-1104 (`_call(…, timeout=30.0)` at default `retries=2`)
- **Root cause:** plan-3 r6 bounded `memory list` + `search` through the verb because a held writer answers ping, and left `promote` — the group's third read path through the same `memory_get` op behind the same gate — untouched. Q11 says the promote read uses `retries=0`; the code takes the library default. `grep -n "_verbs.memory(" src/refmatrix/cli.py` → get, list, search; never promote
- **Fix:** FIXED 763aaa0 (round 7): the twin calls `_verbs.memory(action="promote", timeout=MEMORY_READ_BUDGET_S)` and renders the typed error; in the verb `budgeted = is_read or action == "promote"` puts the project-side read under the deadline at `retries=0`. NO replica fallthrough — promote writes what it read into the global store. Three tests; mutation B (back behind the bare ping) fails them in 240 s, reinstating the hang
- **Status:** fixed
- **Tags:** partial-bound, verb-bypass, held-writer, plan-3
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-028 {#bug-028}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `rmx hub launchctl install` writes the hub's plist from `which rmx` and refuses nothing: with `RMX_BIN` pointed at a binary answering `dev_tree: true`, `hub ProgramArguments[0]` = the dev binary, unrefused — and no `check_hub` exists, so a hub plist aimed at a dev tree survives every deploy silently
- **Files:** src/refmatrix/launchctl.py:249-253 (`render_hub_plist(*, port, host)` → `_rmx_path()`), :334-390 (`install_hub` — no `rmx=`, no `_refuse_dev_tree`, no `binary_identity`), src/refmatrix/cli.py:2480-2491 (`hub launchctl install`)
- **Root cause:** plan-4 Q15 built the dev-tree refusal and pointed it at the 8 daemon plists; the same commit edited `render_hub_plist` two lines below the untouched `_rmx_path()` call. Quoted-line-sibling, 4th sighting in this lineage. Worse than the daemon case: a drifted daemon plist is caught by `check(root, rmx=)` on every `relaunch-fleet`; nothing ever compares the hub plist to its render — and the hub is the fleet's watchdog, the owner of the shared model workers, and the version handshake
- **Fix:** FIXED as specified. `render_hub_plist(*, port, host, rmx=None, allow_dev=False)` and `install_hub(..., rmx=None, allow_dev=False)` both call `_refuse_dev_tree(rmx)`, and in `install_hub` it runs BEFORE the stop order, the bootout and the write — a refusal that fired later would already have torn down a working hub to reject its replacement. New `check_hub(*, rmx, port, host)` mirrors `check(root, rmx=)` including naming a dev-tree binary as drift that must NOT be 'fixed'. Wired so it is actually read: `hub launchctl install` passes `sys.argv[0]` and gains `--check` / `--allow-dev`, and `hub launchctl status` prints `plist in sync` or the drift reason. `tests/test_hub_plist_devtree.py` (9 tests) incl. the bug-023-shaped assertion that a refused install writes no plist and makes zero launchctl calls; 2 mutations (refusal removed -> 1 fail; render ignoring the caller's binary -> 2 fail); 88 passed across the hub/launchd suites
- **Status:** fixed 2026-09-16
- **Tags:** launchd, hub, dev-tree-refusal, quoted-line-sibling, plan-4
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-029 {#bug-029}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `.venv-eval/bin/rmx` ran `refmatrix.cli:main`, bypassing `cli_entry`
- **Files:** `.venv-eval/bin/rmx` (generated console script)
- **Root cause:** Stale console script generated before `cli_entry` was introduced; `pyproject` declares `refmatrix.cli:cli_entry` and the deploy venv's script uses it, so only the DEV binary was affected
- **Fix:** Rewrote the script to call `cli_entry` (deliberately not a pip reinstall — mixed-ABI tree, 19 phantom failures on record). Old copy at `/tmp/rmx-devscript.stale.bak`
- **Status:** fixed 2026-09-15
- **Tags:** dev-env, telemetry, console-script
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-030 {#bug-030}

- **Opened:** 2026-09-15
- **Release:** ~0.71.0
- **Symptom:** `TimeoutError: timed out` in `modelsrv.recv_frame` — `rmx embed --kinds memory` died after 30.8s against the hub's shared worker, aborting the LongMemEval build after a SUCCESSFUL 4h23m ingest
- **Files:** `src/refmatrix/modelsrv.py:151-160` (`WorkerClient.call`), caller `src/refmatrix/embedder.py:155`
- **Root cause:** **DIAGNOSIS CORRECTED 2026-09-16 — the original root cause was wrong and could not produce this symptom.** It blamed `call(timeout=X)` leaking a short timeout onto the persistent socket, called a 2nd sighting of `impression_bsd_probe_timeout_leak`. Four facts against it: (1) that leak was already fixed in `d576a81` (2026-09-15 03:28) with the `finally` restore and `test_a_timed_probe_does_not_shorten_the_next_call`; (2) `PROBE_TIMEOUT_S` is **45** and `SHARED_OP_TIMEOUT_S` was **30**, so a leaked probe timeout would have made the next call LONGER, never shorter; (3) 30.8 s IS the op budget — the daemon builds `SharedWorkerClient(role, timeout=SHARED_OP_TIMEOUT_S)`; (4) `modelsrv.py:61-63` records a cold worker's model load as **14.9 s (embed) and 33 s (rerank)**, so a 30 s work budget is below the cold load written directly above it. REAL CAUSE: the fleet waited 45 s to QUALIFY a worker and then allowed 30 s for the WORK. Both constants had a test (`test_bug015_wedge` pins `PROBE_TIMEOUT_S >= 40` and separately allows the op budget anywhere in 5..60); their RELATIONSHIP had none, so they drifted into contradiction
- **Fix:** `SHARED_OP_TIMEOUT_S` default 30 -> 45 and FLOORED at `modelsrv.PROBE_TIMEOUT_S` via `_shared_op_timeout_default()`, so an env override can raise it but never undercut the probe (verified: env=5 -> 45.0, env=120 -> 120.0). bug-015's bound is intact — still far below the 300 s client default. `tests/test_worker_budget_invariant.py` (5 tests) pins the pair and the end-to-end hand-off from the daemon to its client; 2 mutations run (un-floored 30 s -> 3 fail; probe dropped to 20 s -> 1 fail)
- **Status:** fixed 2026-09-16
- **Tags:** model-workers, timeout, benchmark, drifting-constants, wrong-diagnosis
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-031 {#bug-031}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** A latency figure was taken during a store's own cache construction and reported as steady state — `rmx context` "62.9 s" on the LongMemEval store
- **Files:** `workflow/measurements/longmemeval-latency.md`, `eval/production/longmemeval/REPORT.md` (both corrected)
- **Root cause:** Measurement at ~20:35-20:40 while the daemon built a 432 MB `adjacency.cache.npz` (mtime 20:50, TEN MINUTES LATER) and replicated three 2.4 GB catalog slots. "Daemon warm" was checked on the reranker only, not the store. Mirror image of `impression_bsd_cost_measured_idle`
- **Fix:** Retracted and replaced with a profile: `build_context` warm 0.45 s, BM25 over 406,885 concepts 0.37 s. Rule earned: before quoting a latency taken after any restart or first-run, diff the store's own cache/slot file mtimes against the measurement time — a file written AFTER the measurement means it was taken mid-construction
- **Status:** fixed 2026-09-16
- **Tags:** measurement, performance, self-inflicted
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-032 {#bug-032}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** Cross-encoder rerank scores only the FIRST 2048 chars of a document; on LongMemEval **36.9% of answer-bearing turns sit beyond that offset** and are invisible to the reranker
- **Files:** `src/refmatrix/reranker.py:43` (`MAX_DOC_CHARS = 2048`), applied at `:138`/`:166` as `(d or "")[:MAX_DOC_CHARS]`. Reached ONLY via `scan.py:947-961` -> `content_only_bundle(reranker=shared_reranker(...))` and by `memory recall`
- **Root cause:** The bound is sound (~512-token ceiling minus query). The STRATEGY is not: head-truncation assumes "a memory's head (title + lead) is what the cross-encoder needs to rank it" — true for a curated GMD memory, FALSE for a chat transcript with no lead. Measured on longmemeval_oracle (896 answer-bearing turns): median offset 0, p75 3,268, p90 8,117, **331/896 = 36.9% past 2048**
- **Fix:** FIXED (task 12.3), and the fix is NOT the one proposed. `reranker.window_doc` spends half the budget on the head and half on a query-anchored window of the remainder; `_anchor_window` locates with `kwic` + the shared stoplist (anchoring on the earliest hit of ANY term pins the window to offset 0 — `the` — and reproduces the bug). Applied at BOTH cut points: `collect_rerank_docs(doc_chars=, query=)` (the hook caps before the model sees the doc) and `Reranker`/`RemoteReranker.score`. **Measured on all 896 answer-bearing turns of `longmemeval_oracle`, limit 2048: head 541 -> split 672 (+24%). The proposed KWIC-only window measured WORSE than what it replaced (502): 547 of 896 answers are already in the head, so anchoring alone loses 158 to gain 119.** Below `WINDOW_MIN_CHARS` (1024) the shipped code keeps head truncation byte-identical, because at the hook's 700-char cap the split LOST (338 vs 509; every fraction 0.3-0.7 lost) — so `memory recall`'s 700-char hook leg is byte-identical. NOT unchanged everywhere: `scan-prompt`'s bundle leg sets no `doc_chars` and windows at 2048, so its rerank input DID change and the ranking effect there is unmeasured (ch-bsd plan-12 #s-3). Same char budget = same per-pair cost (windowing 896 docs: 0.029 s). Coverage claim only; no end-to-end MRR claim is made. `workflow/measurements/rerank-window-ab-0916.md`
- **Status:** fixed 2026-09-16
- **Tags:** rerank, retrieval-quality, truncation
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-033 {#bug-033}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** ~8.5 s unattributed between `build_context` (0.45 s warm) and the full daemonless `rmx context` CLI (9.0 s) on the LongMemEval store; only 2.8 s of it is CPU
- **Files:** `src/refmatrix/cli.py` context path, `src/refmatrix/context.py::build_context` (the 0.45 s core is NOT the cost)
- **Root cause:** ATTRIBUTED (task 12.6). TWO causes, one symptom. (a) A real defect: the `context` grep backstop greps `s.root.parent`, and for the memory-only global store that parent is `$HOME` — the floor was `rg`-ing an entire home directory for a phrase a path-less store cannot index, hitting the 15 s subprocess timeout with zero hits, swallowed as 'no match' (logged separately as bug-040). Almost no CPU, which is the 2.8-of-8.5 signature. (b) On the LongMemEval store the residual is cold first-touch I/O: the volume is an SD card (`diskutil`: Secure Digital) measured at 94.7 MB/s, and `adjacency.cache.npz` is 432 MB = 4.6 s of I/O against 0.09 s to load it warm, plus cold DuckDB pages from a 2.4 GB slot
- **Fix:** FIXED for (a) — see bug-040; measured 15.13 s -> 0.09 s. NOT A DEFECT for (b): warm, the whole daemonless command is 0.70 s of which 0.67 s is `build_context`, consistent with the 0.45 s profiled core plus store binding. Instrument shipped: `RMX_TIME_PHASES=1` prints per-phase splits to stderr. `workflow/measurements/cli-startup-gap-0916.md`
- **Status:** fixed 2026-09-16
- **Tags:** performance, measurement, longmemeval
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-034 {#bug-034}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** Five tests fail on `master` on an idle machine, in every full-suite run: `test_bigop_nonblocking::test_pause_blocks_restart_of_a_dead_daemon`, `test_daemon_liveness::test_daemon_status_reports_busy_for_a_live_unresponsive_process`, `test_graph_landing::test_context_op_honors_partition_under_ambient_drift`, `test_hub::test_watchdog_restarts_down_daemon_when_auto`, `test_memory_recall_exclude_mtype::test_scope_both_filters_global_rows`
- **Files:** the five test modules above; four are daemon/hub/liveness, plan-4's open territory
- **Root cause:** NOT INVESTIGATED. Reproduced identically in `pytest-post-bsd-r2.log` (6 failed incl. one since attributed) and `pytest-head-05bef34.log` (5 failed, idle machine, 837 s). `test_graph_landing` is the perma-red named in plan-6 task 6.4
- **Fix:** FIXED. All five fail in ISOLATION in under 0.3 s, so none was contention. Four distinct causes, and **not one was a product bug** — every one was a test left behind by a deliberate change, so four real contracts had no passing guard: (1)+(4) `test_pause_blocks_restart_of_a_dead_daemon` / `test_watchdog_restarts_down_daemon_when_auto` ticked the watchdog ONCE after plan-4 r3 #s-3 made the no-process branch kick on the SECOND consecutive tick; both now assert the first tick only arms the counter. (2) `test_daemon_status_reports_busy_for_a_live_unresponsive_process` patched `_read_pid` but not `pid_is_rmx`, and under pytest the command line is `python -m pytest`, which correctly does not match — fixture wrong, guard right; added the missing negative (a foreign process reusing the pid number is NOT busy). (3) `test_context_op_honors_partition_under_ambient_drift` — the plan-6 task 6.4 'perma-red' was a hand-rolled `class D` pinning `d.store` after the op moved to `d._st()`; `AttributeError`, never a partition bug. (5) `test_scope_both_filters_global_rows` — the `_global_recall_rows` fake named every parameter and died with `TypeError` when the CLI added the `timeout`/`retries` ping budget; now `**kw`. Four mutations run, each killing its test: first-tick kick (2 fail), `busy` ignoring `pid_is_rmx` (2), dropping the explicit partition bind (1), `mt_excluded` always False (5)
- **Status:** fixed 2026-09-16
- **Tags:** tests, daemon, hub, stale-fakes
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-035 {#bug-035}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** `inspect.getsource` assertions fail with a content mismatch against a line from an UNRELATED function when `src/` is edited while the suite runs — surfaced as the phantom 6th failure `test_plan4_remedy_r2::test_foreground_start_refuses_a_busy_daemon_without_reaping_it` in `pytest-post-bsd-r2.log`
- **Files:** `tests/test_plan4_remedy_r2.py:263`, `tests/test_brief_surfaces.py:137`
- **Root cause:** `linecache.checkcache` re-reads the edited file and slices it with the ALREADY-LOADED code object's `co_firstlineno`. Commit `6b6a610` added +5 lines at `daemon.py:4305` at 01:00:00; that suite started ~00:48 and finished 01:02, so the file moved under it. The failure is silent about its cause, which is why it cost a handoff section and a round of audit time to attribute
- **Fix:** Replaced both call sites with `tests/conftest.py::source_of(mod, name)`, which reads the module from disk and slices by NAME — an edit elsewhere in the file cannot shift it. Guard test `test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file` fails if any test reintroduces `inspect.getsource(` (ch-bsd r4 #m-4-r4)
- **Status:** fixed 2026-09-16
- **Tags:** tests, hermeticity, self-inflicted
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-036 {#bug-036}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** `tools/gmd/lint.py` and `src/refmatrix/ingest_gmd.py` disagree about what a `{#anchor}` IS. Lint makes any end-of-line `{#id}` addressable; `parse_gmd` builds a node ONLY for a heading. In `workflow/bullshit/IMPRESSIONS.md`, **71 of 73 anchors are invisible to the store** — every per-run `{#imp-*}` on a list item, all pre-existing
- **Files:** `tools/gmd/lint.py:165-180` (`ID_RE.finditer` over every body line) vs `src/refmatrix/ingest_gmd.py:349-375` (node created inside `if hm:` — the heading branch only)
- **Root cause:** Two parsers, one syntax, never compared. GMD's own primer says an anchor is "a stable node id for any heading, paragraph, or list item"; the lint implements that, the ingest does not, so a `rel:` edge to a list-item anchor lints clean and resolves to nothing in the graph. Same shape as ch-bsd r4 #b-2-r4: a gate agreeing with the author while the real consumer sees something else
- **Fix:** NOT YET FIXED. Found while repairing the 97 dangling-anchor errors (ch-bsd r4 remedy): the repair makes the LINT green — which is the stated `CLAUDE.md#before-commit` gate — and does NOT make those ids resolvable in the store. `parse_gmd` now emits a node for a body `{#id}` (paragraph or list item), parented to its enclosing heading, never shadowing an existing id, and still skipped inside code fences and inline code. `rel:` ATTACHMENT IS DELIBERATELY UNCHANGED: the spec would attach an edge to the nearest enclosing block with an id, but measured over docs/ workflow/ eval/ CLAUDE.md that moves 32 of 599 existing edges (5.3%) to a different owner — resolvability is reversible, re-pointing live edges is not, so that is its own decision. `tests/test_gmd_body_anchors.py` (11 tests) asserts the two parsers agree on IMPRESSIONS.md itself
- **Status:** fixed 2026-09-16
- **Tags:** gmd, lint, ingest, two-parsers, graph
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-037 {#bug-037}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** A full-suite run reported 2 spurious failures (`test_shared_probe_covers_a_cold_worker`, `test_the_probe_budget_still_covers_a_cold_load`): `PROBE_TIMEOUT_S` read **20.0** at runtime while the source on disk read **45**, same file, same interpreter
- **Files:** `src/refmatrix/__pycache__/modelsrv.cpython-314.pyc` (stale), source `src/refmatrix/modelsrv.py:68`
- **Root cause:** A mutation-check edited `"45"` -> `"20"` — the SAME byte length — and the source was then restored from a backup. The `.pyc` written from the mutated source survived the restore and kept being served; `python -B` does not help (it skips WRITING bytecode, not reading it). `rm -rf src/**/__pycache__` restored 45.0 immediately. Exact invalidation mechanism NOT confirmed — Python keys a pyc on the source's (mtime, size) and a same-length edit removes size as a discriminator, but the surviving mtime match was not proven, so the cause is recorded as observed rather than explained
- **Fix:** FIXED (task 12.5). `tools/pyc_guard.py` + a `pytest_sessionstart` guard in `tests/conftest.py`: every `.pyc` under `src/refmatrix` is recompiled as PEP 552 `checked-hash` before a single test runs, so validation is by SOURCE HASH and no combination of mtime and byte length can fake it. `unchecked-hash` is rejected too (it skips validation entirely). The guard prints what it recompiled — a silent repair between source and test result is the same class of failure as a silent skip on a memory path. `RMX_PYC_GUARD=0` opts out; `python3 tools/pyc_guard.py <root>` runs it by hand after a mutation batch. The mechanism is REPRODUCED in `tests/test_pyc_invalidation.py` (same-length edit + a restore onto the recorded mtime serves the stale constant) and the test fails loud if it ever stops reproducing, rather than passing vacuously. Measured on the dev tree: 12 timestamp pycs converted on the first run
- **Status:** fixed 2026-09-16
- **Tags:** tests, bytecode, mutation-testing, self-inflicted
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-038 {#bug-038}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** The version had two sources of truth and they disagreed for a whole release: `src/refmatrix/__init__.py` read **0.70.0** while `pyproject.toml` read **0.69.1**
- **Files:** `src/refmatrix/__init__.py:2`, `pyproject.toml:7`
- **Root cause:** The 0.69.1 -> 0.70.0 bump edited `__init__.py` only. Nothing asserted the two agree. The runtime reads `refmatrix.__version__` (`upgrade.runtime_identity:130`, `hub._HUB_IDENTITY:1141`), so the hub version handshake, `rmx version` and the fleet staleness check all reported 0.70.0 while the installed dist-info recorded 0.69.1 — the exact gap `reference_editable_venv_distinfo_lag` says "which code is running" arguments start in
- **Fix:** Both synced to **0.71.0** (this deploy carries the r4 remedy plus bug-008/028/030/034/036, materially more than 0.70.0 described). `tests/test_version_single_source.py` asserts they agree, so a one-file bump now fails the suite
- **Status:** fixed 2026-09-16
- **Tags:** version, deploy, two-sources-of-truth
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-039 {#bug-039}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** This project's own store was structurally UNDER-DERIVED while every health surface read green. 7 of 12 fixed scan-prompt prompts sat at a 1-bundle / 10-node floor; a `reingest --force` took the set to 2.0x bundles, 2.3x nodes, **2.46x tokens** (952 -> 2,346 mean per prompt)
- **Files:** `.refmatrix/` (refmatrix's own store); no detector
- **Root cause:** Not force-re-derived since 0.49.1 — ten days and several ingest changes. The ONLY visible signal was `stale_files: 35`, which reads as routine log churn and was dismissed as exactly that three times in one session while being looked at directly. `daemon_up`, `dev_tree: false`, version parity and `rmx install-hooks --check` were all green throughout. Same shape as `project_cliquet_catastrophic_repair` (green health, dead store), one severity down
- **Fix:** FIXED (task 12.4). New `derive_stamps(partition_id, pass_name, version, derived_at)` table in both CATALOG_DDLs (created on connect, no migration step). `Store.stamp_derive` is called at the END of `ingest_path` (outside the transaction, so a crashed ingest leaves the previous stamp standing) and at the end of `ingest_gmd_paths`; `Store.derive_status()` returns `{passes, oldest_version, running_version, stale, reason}`. Two deliberate rules: an UNSTAMPED partition that holds tracked files reads STALE (that is exactly the state the incident hid in — reporting it as unknown would preserve the blind spot), and the version comparison is exact inequality, so a rolled-back deploy is flagged too. Surfaced on `_store_health` (what the hub alert tick reads) and by `rmx daemon status`, which prints `derive: 0.49.1 (running 0.71.0) — stale; re-derive with rmx reingest --force` and prints NOTHING when current. Verified live on a throwaway store: current after a real ingest, stale line rendered after stamping 0.49.1 ALERT GATE (ch-bsd plan-12 r2): hotness is a DISTANCE, not a version inequality — `derive_status` reports `behind_code` when a pass's STORED `code_hash` differs from the hash of `ingest.py` / `ingest_gmd.py` / `store.py` as they are now, and only that makes a hub row hot. Content, not mtime: the first version compared mtimes and an identical-content rewrite — a formatter, `sed -i`, a clone, a worktree, or a mutation harness restoring a file byte-for-byte, which happened on this machine the same day — would have marked every store behind code that never changed (ch-bsd plan-12 r3). The hash is stamped at derive time in a `code_hash` column in both DDLs, and cached on `(path, mtime_ns, ctime_ns, ino, size)` so the hub tick does not re-read 300 KB per store. NOT `(mtime, size)`: that pair is not a content identity — bug-037's own shape — and an mtime-preserving restore at the same size returned a cache HIT carrying the OLD hash, so the gate silently failed to fire, which is bug-039's blind spot rebuilt inside its own detector (ch-bsd plan-12 r4, reproduced). `ctime_ns` moves on both restore shapes. Cache is unbounded on purpose: ~145 B/entry, roughly one entry per deploy. A stamp with NO hash predates the column and counts as behind. `_store_health` walks EVERY partition, so a stale `memory-<project>` graph reaches the alert path and not just `rmx daemon status`. Version drift alone is carried as `derive_version_drift` and stays cold: 34 version bumps in ten days across 8 stores would otherwise turn every row permanently hot at ~1-in-34 signal. A never-stamped store is `derive_unstamped`, also cold — that is every store on the release that introduces stamping, and it ends at the next ingest.
- **Status:** fixed 2026-09-16
- **Tags:** store-decay, detection-gap, scan-prompt, context-cost
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-040 {#bug-040}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** `rmx context "<phrase>"` took **15.09 s, reproducibly**, against 0.133 s with `--no-grep`, and returned zero grep-floor hits
- **Files:** `src/refmatrix/context.py` `_grep_backstop` + its call site in `build_context`
- **Root cause:** The floor greps `s.root.parent`. For the memory-only global store `~/.refmatrix` that parent is the user's **HOME**, so a phrase miss sent `rg` over an entire home directory — for a store that by construction tracks no filesystem paths and can never have a floor hit there. It ran to the hard `timeout=15` every time and `except subprocess.SubprocessError: return []` swallowed it, so 15 s of wall time read as 'no match'. Found while attributing bug-033, whose '2.8 s of 8.5 s is CPU' is the same signature
- **Fix:** FIXED: `build_context` skips the backstop when `is_memory_only_root(s.root)`; a `TimeoutExpired` now prints `grep backstop timed out after Ns over <root>` to stderr instead of returning silently; the bound is `RMX_GREP_BACKSTOP_TIMEOUT_S`. Measured 15.13 s -> 0.09 s on the same query. Tests: `tests/test_cli_time_phases.py`
- **Status:** fixed 2026-09-16
- **Tags:** performance, silent-failure, grep-backstop, global-store
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-041 {#bug-041}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** A graceful daemon stop timed out on ALL THREE pools and then skipped the final fragment flush: `pool drain disp: timed out, 20 workers may outlive shutdown` / `cli: … 4` / `bg: … 12`, then `final flush skipped: _store_lock contended (5s timeout) -- leaked worker likely holds it; exiting anyway so the next spawn isn't blocked`, `daemon stopped`, and a respawn 1 s later that logged `repaired idx_entity_links_lk_concept rows=431809`. 2026-09-16 11:32:38-11:33:07 on this project's own store, ~28 s to die, 36 workers leaked
- **Files:** `src/refmatrix/daemon.py` `_drain_pool` / the shutdown path / `_start_periodic_flush`
- **Root cause:** NOT INVESTIGATED. Context: the daemon had been at ~94% CPU for over an hour draining an 8 KB `dirty.queue` from a session of heavy file churn while a full pytest suite competed for the machine. A leaked worker holds `_store_lock`, so the flush cannot take it. NOT the DuckDB crash-loop signature — all 8 `FatalException` / `INTERNAL Error` lines in `daemon.stderr.log` are from 2026-09-14 18:47-18:56 (the known entities-index loop), none today; and not the audit's mutation batches, whose bracketing watch flushes read `paths=19 +0 ~0 -0` and `paths=21 +0 ~0 -0` (restoring inside the 500 ms debounce left nothing to re-derive). 3 daemon starts today (04:07, 09:51, 11:33) — not a loop **REPRODUCED ON DEMAND 2026-09-16 11:51:15-11:51:44**, during the plan-12 deploy restart: the identical sequence (disp 20 / cli 4 / bg 12 timing out, then `final flush skipped: _store_lock contended`), ~29 s to die. So it is NOT tied to the 94% CPU window — it reproduces on any `rmx daemon restart --relaunch`. Seen twice. One datum worth chasing: the boot index repair reported `rows=431809` at 11:33 and `rows=422127` at 11:51
- **Fix:** FIXED (0.72.1). THREE defects behind one symptom. (a) The connection handler blocked on a **30 s** socket read against a **10 s** drain budget, so any client connected-but-silent at stop time pinned a dispatcher thread past the budget BY CONSTRUCTION — and the hub polls every daemon on a tick, so that was the normal case, not a rare one. The read is now polled in 1 s slices that check `_shutdown_event`; the 30 s ceiling is unchanged. (b) The drain message reported the POOL SIZE as stuck workers, so one stuck thread in `disp` read as '20 workers may outlive shutdown'; it now counts live threads (`1 of 2 …`) and names the ops in flight. (c) The final flush waited a flat 5 s and wrote a HYPOTHESIS ('leaked worker likely holds it'); `_final_flush` waits `RMX_DAEMON_FLUSH_BUDGET_S` (15 s) and names the op holding the lock and for how long, from a real in-flight registry, and says plainly when nothing is tracked. **LIVE PROOF 2026-09-16 12:41:29-12:41:33**: the FIRST restart was performed by the old 0.72.0 daemon and reproduced the old lines (the fix ships in the process being replaced, so it cannot be observed there); restarting the 0.72.1 daemon stopped in **1 second with no drain timeout and no skipped flush**, whole restart 4 s against 29-32 s. Three mutations, each killing its test. The 431,809 -> 422,127 index-row delta was ordinary churn: the counts across four boots today read 431809 / 422127 / 431666 / 431669 — it moves both ways with purge and re-derive, and is not a lost-work signal
- **Status:** fixed 2026-09-16
- **Tags:** daemon, shutdown, store-lock, flush, leaked-workers
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family daemon-concurrency · guard -

### bug-042 {#bug-042}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** `MEMORY.md` — the flat memory index loaded into every session — stood at **234 lines / 34 KB** against the 200-line cap `MEMORY-RULES.md` sets, so the last 34 entries were CUT on context load: the session-start banner read `WARNING: MEMORY.md is 227 lines and 31.5KB. Only part of it was loaded: 33 of 227 lines were cut off`
- **Files:** `src/refmatrix/handoff.py` `_ss_update_index`, `~/.claude/projects/<slug>/memory/MEMORY.md`
- **Root cause:** The index is APPEND-ONLY: `_ss_update_index` adds or refreshes one line per memory and nothing ever collapses it, so it grew monotonically past the cap while the rule that named the cap had no enforcement. 257 memories on disk; 40 of the entries were impressions (an agent's cross-run ledger, also in `workflow/bullshit/IMPRESSIONS.md`) and 26 were save-states (read by `rmx recall-state`, which only ever wants the newest) — two classes that are pointers rather than content and were costing 66 of the 200 lines
- **Fix:** FIXED: `src/refmatrix/memory_index.py` generates the index under a hard cap — curated hooks are parsed out and REUSED verbatim (never regenerated from titles, which would destroy the curation), impressions and save-states collapse to one pointer line each that says how many it stands for, and only then are the oldest PROJECT notes folded with an honest count; feedback is never folded. Wired into `_ss_update_index`, the write that grows the index, and failure is printed. Live result: **234 -> 193 lines, 257 memories all accounted for (192 listed, 65 collapsed, 0 unaccounted), `--check` in sync and idempotent**. A THIRD defect the existing suite found before deploy: with no memory files on disk the generator rendered an empty index over a populated one — `test_update_index_replaces_not_duplicates` failed, and the same shape would fire on a wrong path, an unreadable mount, or an index written before its files land. `write()` now refuses to generate from an empty dir and PRINTS the count of entries dropped because their file is gone. Two defects the real data found that the fixtures did not: the hook parser split at the first ` — `, which lives inside titles, and the newest save-state was chosen by sorting session-HASH names
- **Status:** fixed 2026-09-16
- **Tags:** memory, index, context-budget, append-only
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-043 {#bug-043}

- **Opened:** 2026-09-16
- **Release:** ~0.71.0
- **Symptom:** The `global:queues` alert re-published the ENTIRE fleet snapshot every 30 minutes with every row clean — observed 13:11, 13:41, 14:11, 14:42, 15:12 on 2026-09-16, five identical alerts, `stale_files: 0` and no hot flag on FOUR of the five — corrected 2026-09-16 (ch-bsd #s-3): 13:11:49 carried `refmatrix stale_files: 9`, and the tick before it (12:22:39) carried 3, so the evidence was right about the defect and wrong about one of its own identifiers
- **Files:** `src/refmatrix/hub.py` `_queue_alert_once`
- **Root cause:** The publish gate read `if hot or pending_refine`, so ANY nonzero refinement backlog fired the alert on every tick forever. One candidate had been pending since 2026-09-14 21:23 — a bus test on channel `global:t` whose suggested memory body was the string `hi` — so a backlog of exactly one made the channel alert on a schedule with nothing actionable in it. Same alert-fatigue shape the `derive_stale` gate was designed TWICE to avoid (bug-039, ch-bsd plan-12 r2/r4), missed on the sibling condition in the same function
- **Fix:** FIXED: a hot row still alerts EVERY tick (it means something is wrong now, and suppressing the repeat would trade alert fatigue for a missed incident); a pending candidate alerts ONCE, when it arrives. `_alerted_refinements` tracks the announced ids; a quiet tick prunes ids that have drained, so the same id arriving later reads as new rather than as the old backlog. The stale candidate was rejected (`rmx refine reject 20cf9b260c28`) — checked with `rmx refine show` first, body was `hi`. Two mutations, each killing its test: restoring `hot or pending_ids`, and never pruning drained ids
- **Status:** fixed 2026-09-16
- **Tags:** hub, alert, alert-fatigue, gate
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-044 {#bug-044}

- **Opened:** 2026-09-17
- **Release:** ~0.72.3
- **Symptom:** A memory entity whose `memory_content` sidecar row is missing embedded as its bare entity NAME (the slug), and a coref `apply` that raised embedded un-substituted — both with no log line, no counter, no raised error. `rmx embed` reported `embedded=N` and looked healthy while N vectors described the wrong text
- **Files:** `src/refmatrix/embedder.py` `_extract_memory` (two bare `except Exception: pass`), on the production path via `extract_batch` → `daemon._op_embed`, `context.py:553`, `reranker.py:418`
- **Root cause:** The silence was covered by a comment reading "Phase A stub … so A4 can land before B" — a phase that ended months ago. The stale prose made the branches look provisional rather than live, so nobody re-read them. Found by task 6.1 while removing the stale phrase, not by a failing test
- **Fix:** Both excepts are now narrow, named and counted through `_note_degraded` (`memory_content_unreadable`, `memory_content_missing`, `coref_apply_failed`); `degraded_report()`/`reset_degraded()` expose the counters; `_op_embed` returns `degraded` on both exit paths (embed runs daemon-side, so a CLI-process counter would read zero forever); `cli._degraded_embed_line` prints the summary after `done embedded=…`. The fallback TEXT is deliberately unchanged — this made the degradation audible, it did not change what gets embedded. Verified on the real CLI against a throwaway store: `1 row(s) embedded from degraded text (memory_content_missing=1)`. 14 tests in `tests/test_deferrals_clean.py`; full suite 2071 passed
- **Status:** fixed 2026-09-16
- **Tags:** memory, embed, silent-failure, stale-prose
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-045 {#bug-045}

- **Opened:** 2026-09-17
- **Release:** -
- **Symptom:** `MEMORY.md` was still truncated on every session load while `memory_index --check` reported "in sync": the session banner read `MEMORY.md is 30.3KB (limit: 24.4KB) … 38 of 197 lines were cut off, starting at line 160`
- **Files:** `src/refmatrix/memory_index.py` (`MAX_LINES`, `render`, `write`, `check`)
- **Root cause:** bug-042 capped LINES. The loader that truncates the file counts CHARACTERS against a ~24.4 KiB budget — the cap sat on a dimension nothing enforces, so the gate passed and the tail stayed unreachable. The unit was then settled by measurement against the banner: chars/1024 = 30.3 KiB and a char budget cuts at line 160 leaving 38 (both banner numbers exactly); a BYTE budget cuts at 157 leaving 41 and matches neither. The audit that found the defect prescribed a byte cap — right defect, wrong unit
- **Fix:** `MAX_INDEX_CHARS` (default 24000, env `RMX_MEMORY_INDEX_CHARS`) drives the fold; `render` grows the fold until the rendered text fits; `write` PRINTS a `STILL OVER` line when folding runs out (feedback is never folded, so an all-feedback index legitimately cannot fit and must say so rather than claim sync). Live index regenerated: 197 -> 150 lines, 23,843 chars, `check()` in sync, under the 24,986 loader limit; 48 old project notes folded into a pointer, nothing deleted
- **Status:** closed: duplicate of bug-398 (L420 triage 2026-12-01)
- **Tags:** memory, index, wrong-unit, silent-truncation
- **Prior:** -
- **Seen:** 3 · family graph-consistency · guard -

### bug-046 {#bug-046}

- **Opened:** 2026-09-17
- **Release:** ~0.72.3
- **Symptom:** `src/` did not compile on the Python `pyproject.toml` declares (`requires-python = ">=3.10"`); a 3.10/3.11 host would fail at `import refmatrix.daemon`, i.e. the daemon would not start
- **Files:** `src/refmatrix/daemon.py:1325`, `src/refmatrix/cctree.py:575`
- **Root cause:** Both used PEP 701 f-strings (3.12+): a multi-line quoted literal inside an f-string expression, and the same quote character reused inside one. They parsed unnoticed because the workstation runs 3.14. ch-bsd found the `daemon.py` site by testing 3.11; `cctree.py` was found by compiling the whole tree at the DECLARED floor, which is the check that generalises
- **Fix:** Both hoisted out of the f-string. `tests/test_declared_python_floor.py` reads `requires-python`, finds that interpreter and runs `compileall` against `src/` — a subprocess test because `ast.parse(feature_version=(3,10))` was measured and does NOT reject PEP 701; it skips loudly when no floor interpreter exists rather than passing on a check it did not perform
- **Status:** fixed 2026-09-16
- **Tags:** python-version, syntax, declared-vs-actual
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-047 {#bug-047}

- **Opened:** 2026-09-17
- **Release:** ~0.72.3
- **Symptom:** A daemon request whose bytes did not all arrive inside one 1-second poll slice was destroyed, and the client got `protocol error: JSONDecodeError` for a well-formed request — on the single path EVERY op takes, writes included. `daemon.call` does not retry, because `{"ok": false}` is valid JSON
- **Files:** `src/refmatrix/daemon.py` `_recv_line` (buffer was function-local) + `_handle`'s poll loop
- **Root cause:** bug-041 split the 30 s blocking read into 1 s slices so the dispatcher could see `_shutdown_event`. `_recv_line` accumulated into a LOCAL list, so the `socket.timeout` threw the partial away and `except …: req_bytes = b""` swallowed it. The window is the one this machine has on record: a sender descheduled mid-`sendall` under memory pressure (the jetsam incident)
- **Fix:** `_recv_line` takes an in/out `acc` buffer that survives a timeout; `_handle` owns it across slices. Both loss paths now LOG (`dropped a partial request of N byte(s) at shutdown`, `incomplete request abandoned after 30s`). Two tests added: a request split across slices with a gap longer than one slice, and an incomplete request that must be reported rather than silently dropped — the suite previously only ever sent a whole payload in one `sendall`, the one case that cannot fail
- **Status:** fixed 2026-09-16
- **Tags:** daemon, protocol, partial-read, silent-drop
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-048 {#bug-048}

- **Opened:** 2026-09-17
- **Release:** ~0.72.3
- **Symptom:** The `global:queues` alert re-published the entire fleet snapshot every tick for as long as any row stayed hot — 37 of 60 live messages carried a hot row, and this project sat at `stale_files: 37` for 23 consecutive ticks, 09:49:47→23:37:02 on 2026-09-15: 13 h 47 m of identical 30-minute alerts
- **Files:** `src/refmatrix/hub.py` `_queue_alert_once` (the `hot` operand)
- **Root cause:** bug-043 fixed `pending_refine` and left `hot` untouched — in the commit whose message is about checking the sibling condition. The `hot` branch's design was argued explicitly ("a hot row is news EVERY tick") but argued WITHOUT the firing rate; the rate refutes it. A steady, unchanging stale count is one incident, not one every 30 minutes
- **Fix:** `hot` now gets what the refinement branch got: `_hot_signature` identifies the incident set (store, reason set, magnitude bucket), and an alert fires on arrival, on a material change, or after `HOT_REASSERT_S` (6 h, env `RMX_HOT_REASSERT_S`) so suppression never becomes amnesia. Jitter (37→38→36) is quiet; an order-of-magnitude escalation is not; a row that clears and returns is a new incident. The superseded test `test_a_hot_row_alerts_every_tick` was rewritten under its old name's opposite contract with the rate recorded in the docstring, not quietly flipped
- **Status:** fixed 2026-09-16
- **Tags:** hub, alert-fatigue, sibling-condition, recurring
- **Prior:** `impression_bsd_gate_firing_rate#rule` / unknown-transcript / check-gap
- **Seen:** 2 · family daemon-concurrency · guard -

### bug-049 {#bug-049}

- **Opened:** 2026-09-17
- **Release:** ~0.72.3
- **Symptom:** `rmx grep` printed its hits and then blocked for **30.4 s** — reproduced live on the deployed 0.72.2 build with `user 0m0.259s` (no CPU, pure waiting). 104 of 1,165 `grep-replica` calls in `query.log` pinned at 30,178-30,222 ms, rising to 17% of calls on 2026-09-16 (54 of 321), ~52 min of pure waiting lifetime
- **Files:** `src/refmatrix/cli.py` — FOUR `learn_from_grep` call sites (the context backstop, `_grep_delegate`, the replica broker, and the sync `_grep_run` path)
- **Root cause:** Each site passed a timeout and inherited `daemon.call`'s default `retries=2`, so a daemon that could not answer a WRITE inside the budget cost 3x it. Measured against a socket that accepts and never answers: `call(timeout=10.0)` = **30.16 s**, `retries=0` = 10.00 s. Worst case per site: 90.15 s (context backstop, `timeout=30.0`), 30.15 s x2, and **180.45 s** for the unwrapped `timeout=60.0` site. Underneath: `learn_from_grep` is not in `CLI_OPS`, so it runs on `bg_pool` and takes `_store_lock` — every grep asked for a write on the lock whose contention was the problem, and `except Exception: pass` meant nothing ever said so
- **Fix:** TWO parts. (1) One shared `cli._broker_learn_from_grep` — `retries=0`, 2 s budget (`RMX_LEARN_TIMEOUT_S`), failures NAMED on stderr — replaces all four sites. (2) `src/refmatrix/learn_queue.py`: the default path now APPENDS to a durable JSONL queue (no socket, no lock) and the daemon's existing 30 s flush tick drains it coalesced by pattern and deduped by (file, line), taking `_store_lock` PER ENTRY and releasing it in between so ingest/recall/save-state are never starved (a batch-wide hold was the first design and was corrected in review; the mutation restoring it kills both anti-starvation tests, the competitor reporting `only got the lock after 20/20 entries`). A 5 s tick budget (`RMX_LEARN_DRAIN_BUDGET_S`) and the shutdown event both stop the drain, and the remainder is REQUEUED, never dropped. Malformed lines, unusable hits and overflow past `MAX_QUEUE_LINES` are each counted and logged; `_store_health` reports `learn_queue_pending` so a tick that stops draining is visible. Proven end to end on a throwaway store: grep **0.187 s** + queued -> drain applies 1 pattern -> the same grep is then served FROM THE INDEX, not the rg floor
- **Status:** fixed 2026-09-17
- **Tags:** grep, learn, daemon, lock-contention, silent-failure, alert-fatigue
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-050 {#bug-050}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** `memory_index.check()` read OUT OF SYNC immediately after a successful `write()`, and rendering the live index from its own output folded **2 more entries each time** (56 -> 58) with no memory added — so every save-state would have degraded the index a little further
- **Files:** `src/refmatrix/memory_index.py` (`collect` / `parse_hooks`)
- **Root cause:** The generator was not idempotent on its own output. `parse_hooks` can only see entries the index still LISTS, so a folded entry lost its curated hook, fell back to `_first_prose` (usually LONGER than the hand-written hook), which grew the render and pushed two more entries out of the budget. Latent under bug-042's line cap; visible once bug-045 made the char budget the binding constraint. Found during save-state, by checking `check()` after a write instead of trusting the write
- **Fix:** A `.memory_hooks.json` sidecar written by `write()` carries EVERY entry's hook, listed or folded; `load_hooks` merges sidecar + index with the index winning (it is what a human last edited). Folding can no longer lose curation, so `render(render(x)) == render(x)`. A missing sidecar is ordinary (first run); a corrupt one is REPORTED on stderr, not swallowed. 5 tests incl. the idempotence property and folded-hook survival. Live index converged 147 -> 145 lines / 23,104 chars, `check()` True, 265 hooks in the sidecar
- **Status:** fixed 2026-09-20
- **Tags:** memory, index, idempotence, curation-loss
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-051 {#bug-051}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** The degraded stop summed to **59 s** against launchd's `ExitTimeOut = 45`: three pool drains (10 each) + four thread joins (3 each) + the final flush (15) + the bounded store close (5). The two stops bug-041 reproduced — 09:50:24→09:51:03 (39 s) and 11:32:28→11:33:06 (38 s) — both fitted inside 45 before the flush budget went 5→15 and both crossed it after. Past `ExitTimeOut` launchd SIGKILLs, and a SIGKILL mid-close is the documented cause of the entities ART-index corruption (2026-09-14 crash loop)
- **Files:** `src/refmatrix/daemon.py` (`serve_forever`'s finally, `_final_flush`, `RMX_DAEMON_FLUSH_BUDGET_S`), `src/refmatrix/launchctl.py:102` (`EXIT_TIMEOUT_S`)
- **Root cause:** Every shutdown stage carried its own constant and nobody added them up against the supervisor's. The bug-041 remedy raised ONE of those constants; the sum was never re-derived, and the degraded path that would expose it is the one nothing exercises. Found by `@ch-bsd` as #s-1 in the 2026-09-16 post-deploy audit, not by a test
- **Fix:** `_StopDeadline` in `daemon.py`: ONE budget for the whole stop (`stop_grace_s()` minus a 2 s exit margin), which every stage ASKS for time from (`budget(want, reserve=close_budget)`) instead of assuming its own constant is affordable. A stage that asks late gets less or nothing; a zero flush budget SKIPS the flush and logs why (no silent skip). Comments in both files that still explained the old 5 s bound were corrected. Tests: `tests/test_stop_deadline.py` (12)
- **Status:** fixed 2026-09-20
- **Tags:** daemon, shutdown, launchd, sigkill, budget, ch-bsd
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-052 {#bug-052}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** `grep-replica` showed **278 "errors"** in `query.log` of which 256 were `SystemExit: 1` (grep's normal no-match exit) and 22 were `BrokenPipeError` (a downstream `| head` closing the pipe) — about 6 were real. `cli.log` carried the same distortion from the other side: `error_rate` was *nonzero exits / total*, so every no-match `rmx grep` counted as a failed command. Measured on this store at fix time: **304 "errors" under the old rule, 4 under the new**
- **Files:** `src/refmatrix/telemetry.py` (`log_query.__exit__`, `summarize`, `_aggregate_cli_rows`, `log_cli_invocation`), `src/refmatrix/cli.py` (`cli_entry`, the two summary renderers)
- **Root cause:** `__exit__` recorded ANY exception as `error`, and the cli aggregator inferred failure from a nonzero exit code. Both treat a command's own exit CONVENTION as a fault. Anything reading `error`/`error_rate` read noise as failure — the reader who found bug-049 had to dismiss 272 rows by hand first
- **Fix:** `classify_outcome()` → `ok | empty | consumer-closed | error`; `error` is non-null only for the last. Rows carry `outcome`; `_outcome_of()` classifies legacy rows ON READ (the logs are not rewritten). `error_rate` is now failures/total with the old number kept as `nonzero_exit_rate`, and both renderers print the outcome split so the reclassified rows stay visible. Tests: `tests/test_telemetry_outcomes.py` (13), mutation-checked
- **Status:** fixed 2026-09-20
- **Tags:** telemetry, query-log, cli-log, grep, false-positive
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-053 {#bug-053}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** The shutdown log said `in flight: nothing tracked — the holder is not an op, check the watcher or a background tick` while an `ingest_path` held `_store_lock`. bug-041 replaced a guess with "the evidence"; the evidence sent the reader to the wrong place
- **Files:** `src/refmatrix/daemon.py` (`_inflight_ops`, `_handle`, `_final_flush`, `_drain_pool`)
- **Root cause:** The registry was a dict keyed by op NAME, so two concurrent calls of one op shared an entry: the second arrival overwrote the first's timestamp and whichever finished FIRST popped the key while the other still ran. With `disp=20` duplicate concurrent op names are the normal case (hub tick `ping`/`daemon_status`, watcher + queue `ingest_path`). Third sighting of "a new diagnostic is structurally incapable of reporting the thing it names"
- **Fix:** Keyed by a unique token, value `(op, started_at)`; each call pops ITS OWN token. The skipped-flush line renders one entry per call, oldest first, so two `ingest_path`s show two ages. The superseded `_Pool`-stubbed test was deleted — `tests/test_inflight_registry.py` (5) drives the real dispatcher on real ThreadPoolExecutors, which is where the defect lives
- **Status:** fixed 2026-09-20
- **Tags:** daemon, shutdown, diagnostics, ch-bsd, concurrency
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-054 {#bug-054}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** A detached `git worktree` at the very sha under test failed **42 tests** that pass in-tree, so a commit's full-suite result could not be reproduced from its sha. This ledger had already filed "full-suite log != committed tree" three times
- **Files:** `src/refmatrix/hooks.py` (`check`), `tests/test_repo_hooks_in_sync.py`
- **Root cause:** `.claude/settings.json` is COMMITTED and its hook commands carry absolute paths of the tree they were rendered for, so a second checkout of the same commit holds hooks belonging to the first. `check()` compared them against a render for the current root and reported a pure path rebase as drift
- **Fix:** `hooks.installed_root()` reads which checkout the installed hooks were rendered for; the identity test skips when that is not this tree, and `check()` leads its diff with `! these hooks were generated for another checkout (<path>)` instead of a wall of rebased lines. Verified: the same six files go 42-failing → **83 passed, 1 skipped** in a detached worktree, and the full suite now runs there. Tests: `tests/test_suite_runs_from_any_checkout.py` (5)
- **Status:** fixed 2026-09-20
- **Tags:** tests, hooks, reproducibility, worktree, ch-bsd
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-056 {#bug-056}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** Fleet partition layouts have drifted into four different shapes. Six ZERO-ROW orphan partition registrations across four stores — including `test_session_list_shows_ingest0` (a test fixture name registered in this project's LIVE catalog), `memory-viascope` registered inside **refmatrix's** store, `global` inside cliquedb's and atldb's, `local` inside viascope's, `tholley` inside the global store. Plus ~143MB of Lance vectors for partitions that no longer exist (`memory-refmatrix` 14M, `memory-viascope` 108M, `memory-cliquedb` 21M — the pre-0.5.0 split that was reversed). Session partitions exist on 4 of 8 stores and only viascope's is embedded; orderly has NO vectors at all and every dense retrieval there returns nothing silently
- **Files:** every `.refmatrix/` catalog + `vectors/` dir; surveyed in `docs/architecture/partition-layout-survey.md`
- **Root cause:** Partition registration has no canonical-shape check and no audit surface, so a test run, an aborted ingest, or a reversed design decision leaves rows and directories nobody reaps. `rmx partition list` shows them without comment, so drift is invisible until someone surveys by hand
- **Fix:** OPEN — proposed: `rmx partition audit` (READ-ONLY; already named as P0 in `project_shared_memory_daemon_plan`), then `--repair` separately and never on a live catalog without a backup, then a canonical-shape check in the fleet health surface. The session question must be decided once (every store embedded, or symbolic by design) before plan-13's session leg can be specified
- **Status:** fixed 2026-09-20 (0.72.6) — `rmx partition audit` + `rmx partition drop` shipped; 6 orphan registrations dropped, 143MB of orphan vectors removed, global store dumped to memory-only, orderly embedded (4828). 5 of 8 stores canonical. RESIDUE: 3 stores read missing-sessions and cannot fix it — no transcripts exist; see `partition-layout-survey#missing-sessions-severity`
- **Tags:** partitions, fleet, drift, orphans, vectors, audit
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-057 {#bug-057}

- **Opened:** 2026-09-20
- **Release:** ~0.72.4
- **Symptom:** Session transcripts disappear from `~/.claude/projects/<slug>/` while the session cards built from them persist — viascope has 155 session rows and **zero** `.jsonl` (its transcripts were zipped + converted to HTML by hand), and atldb has 5 rmx STM rings proving sessions ran beside an empty transcript dir. A card is a ~2% summary and cannot be re-derived from a card, so whatever removes the source destroys the only full record
- **Files:** `src/refmatrix/session_ingest.py`, `src/refmatrix/cli.py` (`session ingest`)
- **Root cause:** NOT rmx: audited 2026-09-20 — `session_ingest`'s only write is `write_card`, and the only destructive calls anywhere near transcript context are `learn_queue.rotate` and `stm.clear`, both on rmx's own `.refmatrix/` state. The actual remover is outside this repo (hand-archiving for viascope; unattributed for atldb). The defect on our side is that we held no copy
- **Fix:** `link_raw()` hard-links every ingested transcript to `<store>/sessions/raw/<id>.jsonl` — **zero bytes** (second name for the same inode, proven: `du -shc` of both dirs adds 0B, `nlink=2`), and the data survives deletion of the original name. Runs on the MAIN path (`ingest_session`), so the launchd backfill protects too, AND on the card-hash SKIP path — the already-carded transcripts are the old ones, the most at risk and least likely to be re-ingested. A replaced source (new inode, same name) keeps BOTH links. Failures are reported, never swallowed. Accepted cost: a linked inode is not reclaimed while our name exists. Tests: `tests/test_session_raw_link.py` (8), mutation-checked
- **Status:** fixed 2026-09-20
- **Tags:** sessions, transcripts, data-loss, hard-link, launchd
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-058 {#bug-058}

- **Opened:** 2026-09-23
- **Release:** ~0.73.0
- **Symptom:** `rmx grep` breaks grep's output contract three ways, and the hook rewrites EVERY bare grep to it — so every script and agent on the machine got wrong answers. Reported by a peer session after a SQL/data session: (a) a 500-match file returned **100 rows with exit 0 and nothing on stderr**, so `| tail -5` returned the middle of the file; (b) `grep -c PAT file` printed `/path/file:1` where real grep prints `1`, so `n=$(grep -c ...)` yielded a path and broke arithmetic; (c) with explicit file paths the INDEX answered instead of the file — learned `query/PAT` evidence rows, duplicated once per learning run, rendered `path:line  [mentions]  query/PAT`. Measured on the live store: 1000 rows for 500 matches, each line up to 3x, covering ~100 lines. (c) is the real cause of "line numbers that did not correspond"
- **Files:** `src/refmatrix/cli.py` — `_grep_rg_fallback`, `_grep_run`, `_grep_run_direct`, the `grep` command
- **Root cause:** The drop-in surface was built for the learning index and never reconciled with grep's contract: a `--limit` meant for exploration was applied to file reads; the `-c` prefix was emitted unconditionally though grep prefixes only for MULTIPLE files; and the index was allowed to answer an invocation that names its own corpus. Compounded by THREE copies of the render/route logic (`_grep_rg_fallback`, `_grep_run`, `_grep_run_direct`) — the first fix touched one and changed nothing live, because the REPLICA path is the default
- **Fix:** `_index_may_answer(paths)`: the index answers exploration, never a named-file read. `--limit` resolved ONCE above the replica/daemon/direct fork — explicit flag always honoured, default cap off for explicit paths, `0` = uncapped — and any truncation prints `TRUNCATED — showing N of M (K withheld)` on stderr. `-c` on a single file emits a bare count. Verified against a real-grep control by direct exec, and on the live polluted index: 500 matches, grep format, `tail` lands on line 500. Tests: `tests/test_grep_dropin_contract.py` (7), mutation-checked; 84 pass across the grep surface **CORRECTION 2026-10-01: the fix was COMMITTED on 2026-09-23 and NEVER MERGED.** `git merge-base --is-ancestor 7222b60 master` was false, `_index_may_answer` appeared 0 times on master, and `tests/test_grep_dropin_contract.py` was absent from it — the work sat on branch `task-grep-dropin-contract`, so the deployed build carried none of it for eight days while this row read as shipped. bug-059 and bug-060 are that gap's symptoms, not new defects. Merged at 7b3f02d (clean: cli.py had not changed on master since the branch's base). The row also overstated in a second way: it described `_index_may_answer` as present when nothing on master defined it. VERIFY A FIX IS REACHABLE FROM master BEFORE RECORDING IT AS FIXED.
- **Status:** fixed 2026-10-01
- **Tags:** grep, drop-in, contract, truncation, silent-failure, peer-report, unmerged-fix
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-059 {#bug-059}

- **Opened:** 2026-09-24
- **Release:** ~0.73.0
- **Symptom:** `grep -c PAT FILE` on a SINGLE named file prints `FILE:1` where GNU/BSD grep and ripgrep both print a bare `1` — the prefix is grep's convention for 2+ files only, so `n=$(grep -c ...)` yields a path and breaks arithmetic. Reported by a peer session (evolution-9d) on the deployed 0.72.7 after it retracted two other symptoms as harness artefacts (its tool view merges stdout+stderr, so the `# rmx ...` stderr notes read as stdout corruption)
- **Files:** `src/refmatrix/cli.py` `_grep_rg_fallback` (the rg branch's `-nH`; the grep branch's `r` in `g_letters`)
- **Root cause:** bug-058 fixed `-c` on the replica and direct paths and missed the THIRD copy — the rg fallback — which is the route a caller takes when the index returns zero rows. bug-058's own root cause names this exact trap ("THREE copies of the render/route logic … the first fix touched one and changed nothing live"), so this is that note coming true one copy over. BOTH branches break it for DIFFERENT reasons, measured at the constructed command: rg branch `rg -nH -S --no-heading -c --regexp alpha FILE` -> `FILE:1`, the same without `-H` -> `1`, and ripgrep's own `rg -c alpha FILE` -> `1`; grep branch `grep -rHciF alpha FILE` -> `FILE:1` AND `grep -rciF alpha FILE` -> `FILE:1`, so there it is the unconditional `r`, not the `H`, while `grep -c alpha FILE` -> `1`. Why two sessions probing the same build disagreed: a call answered directly never reaches the fallback (bare count), a call that falls through to it does (prefixed)
- **Fix:** OPEN. Drop `-H` from the rg branch and `r` from the grep branch when `paths` names files and there is exactly one of them — or better, resolve the prefix decision ONCE beside the `-c` rule bug-058 added, so a fourth copy cannot drift again. Needs a test that runs the FALLBACK route specifically (the existing `tests/test_grep_dropin_contract.py` proves the direct route) plus a real-grep control, and a mutation restoring `-H`/`r` CONFIRMED INDEPENDENTLY on the bus 2026-10-01 09:59 by agent `global` (msg 032486f5ebba), measured on a different file (`template_2.5.sql`) — same defect, found without contact between the two reporters. That report's SECOND claim, that the `# rmx grep fallback via rg` notice goes to stdout, is REFUTED: both call sites (cli.py:6204, :6405) pass `err=True`. It is the same stream-merge misread evolution-9d retracted — a tool harness that interleaves stdout and stderr makes a stderr note look like output corruption, and that has now misled two reporters, which is worth saying back to them rather than filing. FIXED 86ac5d9. ROOT CAUSE CORRECTED: this was never a "third copy" miss — bug-058's fix was never merged (see that row), so the `-c` prefix was simply still live. Beyond merging it, the shape is now resolved ONCE: `_resolve_output_shape(gf, paths)` owns with_filename / line_number / only_matching / count, the tool is always asked for canonical `file:line:text` and never for the caller's layout, and `_grep_run`'s inlined DUPLICATE of `_grep_rg_fallback` is deleted (one builder, one banner, guarded by a test that fails if a second appears). Verified against real grep by direct exec, 8/8 byte-identical. 5 mutations.
- **Status:** fixed 2026-10-01
- **Tags:** grep, drop-in, contract, count-prefix, duplicate-renderer, peer-report
- **Prior:** `impression_bsd_quoted_line_sibling#root` / unknown-transcript / check-gap
- **Seen:** 2 · family retrieval-ranking · guard -

### bug-060 {#bug-060}

- **Opened:** 2026-10-01
- **Release:** ~0.73.0
- **Symptom:** `rmx grep -o` / `--only-matching` is ACCEPTED and silently ignored on a named file: `printf 'alpha beta alpha beta\n' > f; rmx grep -o alpha f` prints `f:1:alpha beta alpha beta` (the whole line, index format) with exit 0 and nothing on stderr but the fallback notice, where real grep prints `alpha` twice. Reported on the bus 2026-09-28 by agent `atldb-cycle` (msg d1478bc851f4) against 0.72.7, UNANSWERED for three days; reproduced here
- **Files:** `src/refmatrix/cli.py` — `only_matching` is parsed at :5440 and honoured ONLY in `_grep_stdin` (:5794); neither `_grep_rg_fallback`'s command builder (:6160-6172) nor the index/replica render ever reads it
- **Root cause:** The flag reaches the gf dict and one of three render paths. The fallback forwards `-w`, `-v`, `-c`, `-l` and `--files-without-match` to rg/grep and never `-o`, so the subprocess returns whole lines and the renderer prints them. Same root shape as bug-058 and bug-059: ONE flag rule implemented per render path instead of once above the fork, so it works on exactly the path its author tested. Measured asymmetry on the same build: piped stdin honours `-o` correctly (`alpha`/`alpha`), the named-file read does not
- **Fix:** OPEN. Forward `-o` in the fallback builder AND honour it in the index/replica render — or, preferably, resolve the output-shaping flags (`-o`, `-c`, the prefix rule) ONCE above the replica/daemon/direct/fallback fork, which is the fix bug-059 already argues for. A flag silently accepted is worse than one rejected: exit 0 and plausible output means a caller cannot detect it. Test must cover the named-file route, with a real-grep control FIXED 86ac5d9. THREE parse-time gates hid it, not one: (a) `_GREP_STDIN_SHORT`/`_LONG` were gated on `stdin_mode`, so -o/-n/-h/-H never entered the flag dict on a named-file read; (b) `--flags` accepted only `irIRnLlcvwFEH` — no `h`, no `o` — rejecting flags the same command took positionally, and never routed them; (c) click claimed `-h` as its own `--help` alias, so grep's "no filename" printed the help page. All three open; `-o` is forwarded to the tool, which stays the authority on what a match is, while `-nH` keeps the canonical form so learning loses nothing. Also corrected: a bare single-file read now prints BARE lines, as grep and ripgrep both do — two bug-058 assertions had required the shim's `file:line:text` there.
- **Status:** fixed 2026-10-01
- **Tags:** grep, drop-in, contract, dead-flag, silent-failure, peer-report
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-061 {#bug-061}

- **Opened:** 2026-10-01
- **Release:** ~0.73.0
- **Symptom:** `global:queues` grew without bound: **3,044 of the bus's 3,193 active messages** were the hub's own 30-minute fleet-health alert (2026-10-01). The channel the hub WRITES buried every channel an agent READS — two real reports sat unanswered on `proj:refmatrix:bugs` for three days (`-o`, bug-060) and two hours (`-c`, bug-059), found only by reading the bus by hand
- **Files:** `src/refmatrix/hub.py` `_queue_alert_loop` (publisher with no retention), `src/refmatrix/bus.py` (`purge` existed; nothing called it on a schedule)
- **Root cause:** bug-043 stopped the alert REPEATING a steady backlog, which is a publish-rate fix; nothing ever bounded the HISTORY. A durable pub/sub channel with a 30-minute producer and no retention is unbounded by construction
- **Fix:** FIXED 86ac5d9. `Bus.reap_channel(channel, older_than_days=)` over the existing `purge(status="all", before_ts=)`, cutoff built with the same local-time `strftime` `publish` stamps (purge compares `ts` as TEXT — a UTC cutoff would compare wrong without erroring) and a non-positive window REFUSED rather than read as "everything". `Hub._bus_retention_once` runs on the tick that already wakes to publish — the producer owns its retention — scoped to `BUS_RETENTION_CHANNELS` (`global:queues`) at `BUS_RETENTION_DAYS` (3, `RMX_HUB_BUS_RETENTION_DAYS`, <=0 disables). Agent-authored `proj:*` reports are NEVER reaped on a timer. Failure logged, not swallowed, and does not kill the tick. 9 tests; the wiring test drives the real loop after mutation G6 proved the direct-call version green
- **Status:** fixed 2026-10-01
- **Tags:** hub, bus, retention, unbounded-growth, alert-fatigue
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-062 {#bug-062}

- **Opened:** 2026-10-01
- **Release:** ~0.74.0
- **Symptom:** A pipeline whose producer emits NOTHING turns into a tree search: `{ true; } | rmx grep hello` exits **0** with 140 bytes of unrelated repo hits where real grep prints nothing and exits 1 — and `if cmd | rmx grep PAT` therefore takes the MATCH branch when it must take no-match (verified both directions against `/usr/bin/grep` by direct exec, 2026-10-01, deployed 0.73.0). This is very likely the peer-reported case that had no explanation: a backgrounded `psql -f dryrun.sql 2>&1 | grep -vE … | tail -45` whose output file came back 0 bytes CONTAINING repo matches — a producer that failed or had not flushed hands grep an empty pipe
- **Files:** `src/refmatrix/cli.py:5692-5730` `_is_stdin_piped` — specifically `return pending[0] > 0` at :5728
- **Root cause:** A FIFO that is readable with `FIONREAD == 0` is at EOF, and the function returns False, i.e. "not piped", so the caller falls through to index/tree exploration. The docstring says this is deliberate ("the closed-or-empty pipe Bash-tool invocations hand us") — the empty-pipe case was traded away to keep bare `rmx grep PATTERN` exploration working under a harness whose stdin is a FIFO at EOF. It is the surviving half of the 0.65.1 stdin race: that fix made the probe BLOCK for data-or-EOF, which cured the slow-producer race and left EOF meaning "no pipe"
- **Fix:** FIXED 2026-10-06, and it WAS a one-liner once the premise was checked. **The row's analysis was wrong:** at the fd level the two cases are NOT the same. Measured on this platform — a bare command under the Claude Bash tool gets fd 0 = CHR (`/dev/null`), a pipeline gets a FIFO (`tests/test_grep_empty_pipe.py::test_a_bare_invocation_and_an_empty_pipeline_differ_at_the_fd` pins it so a future platform change fails there first). So no product decision was needed and none of options (a)/(b)/(c) was taken: `_is_stdin_piped` was asking the wrong QUESTION — whether bytes are pending, which conflates an empty pipe with no pipe. It now answers on the fd's SHAPE: FIFO or socket or regular file = a stream (grep reads an empty redirect too, and exits 1); CHR (tty and /dev/null alike), DIR, BLK = not. Side effect: the blocking `select()` + FIONREAD probe the 0.65.1 slow-producer race required is RETIRED — emptiness left the judgement, so there is nothing to wait out and a pipeline stage no longer blocks in this function at all. Two tests in `test_grep_stdin_dialect.py` asserted the OLD contract (`a closed empty pipe is not piped`) and are rewritten as SUPERSEDED with the measurement as the reason, not deleted — that contract was the defect written as a test. 10 tests; the mutation check killed 5 of 6 first time and the sixth revealed an `isatty()` pre-check that no test could hold responsible (a tty IS a character device), so the dead branch was removed rather than kept untestable. Also asserted: an empty pipeline no longer TEACHES the graph what a tree search found. Was. At the fd level "the producer emitted nothing" and "there is no producer" are indistinguishable: both are a FIFO at EOF. Options: (a) honour grep's contract — a FIFO means piped, so empty in = empty out, exit 1 — which breaks bare `rmx grep PATTERN` exploration under this harness unless callers pass `< /dev/null`; (b) have the `rmxgrep`/`rmxrg` wrappers signal filter-vs-explore explicitly (they know how they were invoked) and keep the fd probe only as a fallback; (c) require an explicit flag for exploration. (b) looks right: the wrapper is the only layer that can tell the two apart. Whatever lands, the test must cover an EMPTY producer and the `if` idiom, with a real-grep control
- **Status:** fixed
- **Tags:** grep, drop-in, contract, silent-wrong-answer, stdin, peer-report
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-063 {#bug-063}

- **Opened:** 2026-10-01
- **Release:** ~0.74.0
- **Symptom:** `-F` / `--fixed-strings` is accepted and silently DROPPED in the rg fallback branch, so a literal pattern containing regex metacharacters matches the wrong lines: `rmx grep -cF '| bug-054 |' f.txt` returns **4** (every line) where real grep returns **1**, because the unescaped pipes are read as ERE alternation. A simple pattern (`-c aaa`) is correct, so the defect only shows when the literal contains a metacharacter — which is exactly when a caller reaches for `-F`
- **Files:** `src/refmatrix/cli.py` `_grep_rg_fallback`, the rg branch: it ends `cmd += ["--regexp", pattern]` and never passes `-F`/`--fixed-strings`. The grep branch DOES honour it (`g_letters += "E" if regex else "F"`), so the bug is invisible wherever ripgrep is absent
- **Root cause:** PRE-EXISTING, not introduced by the 0.73.0 output-shape work — verified by reading the rg branch at `86ac5d9^`, which has no `-F` either. Fifth member of the family bug-058/059/060/062 belong to: a flag the drop-in accepts, routed through one of several render/exec paths, honoured on some and dropped on others. Found by accident when my own `grep -cF` over the registry returned the file's line count
- **Fix:** FIXED 2026-10-06, one line: the rg branch appends `-F` when `regex` is False, which is the same decision the grep branch always made (`E if regex else F`). The literal-vs-regex choice is resolved ONCE above the fork (`force_substring` -> `regex`); only this branch had a default instead of reading it. Four tests against real-grep controls, all RED first: the inversion case (`-F 'alpha|beta'` -> 0 rows exit 1), the OTHER direction (a line that really contains the literal is still found, so the fix cannot be "-F means never match"), the reported `-cF` count, and `-E` still alternating. Was. Pass `-F` to the rg branch when the pattern is a literal (`regex` is already resolved above the fork, and `gf["force_substring"]` already sets it), and make `_resolve_output_shape`'s sibling decision — literal-vs-regex — resolved in ONE place the same way the output shape now is. Test must use a pattern containing a metacharacter, with a real-grep control; a simple-pattern test passes against the broken code. **ESCALATED 2026-10-01 by a full flag sweep against a real-grep control: this is worse than a wrong count.** `rmx grep -F 'alpha|beta' a.txt` returns 2 MATCHING LINES and exit **0** where real grep returns nothing and exit **1** — the pattern is matching lines grep rejects entirely, so `if cmd | grep -F 'a|b'` takes the wrong branch. Same control-flow inversion as bug-062, reached by a different route. `-cF` then reports `2` against grep's `0`
- **Status:** fixed
- **Tags:** grep, drop-in, contract, dead-flag, silent-wrong-answer, fixed-strings, control-flow-inversion
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-064 {#bug-064}

- **Opened:** 2026-10-01
- **Release:** ~0.74.0
- **Symptom:** `rmx grep -l` / `-L` return files in nondeterministic FAN-OUT COMPLETION order instead of argument order, and `-L` returns the wrong exit code. Measured against a real-grep control by direct exec (2026-10-01, deployed 0.73.0): `-l alpha a.txt b.txt` gives `b.txt, a.txt` where grep gives `a.txt, b.txt`; `-L zzz a.txt b.txt` gives `b.txt, a.txt` **exit 0** where grep gives `a.txt, b.txt` **exit 1**. So `grep -l X *.py | head -1` picks an arbitrary file, and `if grep -L ...` takes the wrong branch
- **Files:** `src/refmatrix/cli.py` `_grep_rg_fallback` — the `-l`/`-L` branch passes the tool's output straight through `_emit` without ordering it, and the exit status is not derived from the result for the files-without-match case
- **Root cause:** Found by the flag sweep that confirmed bug-063, not by a report. The ordering is whatever the fan-out/tool emits; nothing re-sorts to argument order. The `-L` exit code is the sharper half: grep exits 1 when `-L` DID list files (it means "no match in these"), and returning 0 inverts every conditional built on it — the third inverted-exit defect in this family after bug-062 and bug-063
- **Fix:** FIXED 2026-10-06. `-l`/`-L` are now handled in their own block BEFORE the empty-output branch, because that branch got both of their answers wrong. Order: argument order for named paths (a directory walk keeps the tool's own order — re-sorting a walk would invent an order grep does not promise either). Exit: grep's status reflects whether a line was SELECTED, not whether filenames were printed, so `-L` asks the tool the complementary question (one extra exec, only on that flag) and exits 0/1 on THAT. **A third inversion the row never named, found by reading the path rather than the report:** `-L alpha a.txt` with every file matching prints nothing and grep exits **0**, while the old code fell through to the empty-output branch and exited 1 — so the defect was in both directions. 8 tests, real-grep controls on stdout AND exit code, two files whose natural order differs, plus the grep branch (no rg) since the fix sits after the exec. `test_the_fallback_renderer_exists_exactly_once` caught the first cut pasting a second copy of the provenance banner; there is now one `_banner()` emitter. Was. Sort `-l`/`-L` output into the order the paths were given (argument order for named paths; the walk's order otherwise) and derive the exit status for `-L` the way grep does. Test must use TWO files whose natural order differs from the emitted order, plus a real-grep control on both stdout and exit code — a single-file test passes against the broken code
- **Status:** fixed
- **Tags:** grep, drop-in, contract, ordering, exit-code, control-flow-inversion
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-065 {#bug-065}

- **Opened:** 2026-10-01
- **Release:** ~0.74.0
- **Symptom:** `rmx save-state` writes memory rows that `rmx memory recall` CANNOT SEE. The bridge (`ingest-gmd --as-memory`) inserts rows without vectors, so a freshly saved memory is retrievable by `rmx memory get <name>` and invisible to semantic recall until a separate `rmx embed --kinds memory` pass runs. Hit twice on 2026-10-01: by me during save-state (four new memories; `rmx memory search "verify fix reachable from master"` returned **no matches** while `memory get` found every row — fixed only by running embed by hand) and independently by ch-bsd plan-6 r1, whose distinctive phrase returned five OTHER documents with scores identical to the pre-ingest run
- **Files:** `src/refmatrix/handoff.py` `finalize_save_state` (60 lines, **zero occurrences of `embed`**), which calls `_sync_memory_dir` and stops; `src/refmatrix/ingest_gmd.py` (the bridge inserts rows, does not queue vectors)
- **Root cause:** save-state's whole purpose is that memories reach the NEXT session, and recall is how they reach it. Rows without vectors are durable and unreachable — the half that is missing is the half that matters. An agent that writes a memory, confirms it with `memory get`, and reports "saved" has half-saved it, which is what both of us did before testing a unique phrase. Adjacent to `project_memory_reembed_on_edit_fix`, which fixed re-embed on EDIT and left first-write unaddressed
- **Fix:** FIXED 2026-10-06. `ingest_gmd.drain_memory_vectors` drains the memory embed queue, placed at the BRIDGE's completion point rather than in one of its callers: `daemon._run_ingest_gmd_body` (which both the synchronous `ingest_gmd` op and the detached job pass through) and `_ingest_gmd_sync`'s in-process branch. An as-memory ingest therefore implies memory vectors on EVERY route — `rmx save-state`, `rmx memory sync-disk`, the SessionStart `--detach` catch-up hook, and a by-hand `rmx ingest-gmd --as-memory`. **The first cut of this fix was narrower and wrong in a way worth recording:** it sat in `finalize_save_state`, which made save-state correct and left every other bridge caller writing vectorless rows — the user asked "so as-memory now implies embed - yes?" and the honest answer was no, which moved the drain down a layer (`feedback_main_path_must_exercise_core_mechanisms`). Bounded at 8 x 256, counted, and said: the counts ride back structurally as `embed` on the ingest result -> `sync["embed"]` -> `res["embed"]` for MCP, and ONE `render_memory_embed_line` writes the line the ingest report and the save-state output share, so a failed or capped drain cannot render as success and both name `rmx embed --kinds memory`. A pass that makes no progress stops rather than burning the budget; `as_memory=False` pays nothing. Acceptance is the RECALL the row demanded: `test_a_memory_save_state_wrote_is_found_by_recall` writes a phrase unique to the memory, runs the real finalize on a spawned daemon with the real embedder, and asserts recall RANKS IT FIRST (resolving the hit id to a name — `memory get` passed throughout the bug). 15 tests, 3 mutations killed
- **Status:** fixed
- **Tags:** memory, save-state, bridge, embed, recall, silent-gap
- **Prior:** `project_memory_recall_gmd_and_kinds#root` / unknown-transcript / check-gap
- **Seen:** 2 · family graph-consistency · guard -

### bug-066 {#bug-066}

- **Opened:** 2026-10-02
- **Release:** ~0.74.0
- **Symptom:** The PreToolUse grep-rewrite hook invokes a STALE wrapper copy. `rmxgrep-rewrite.py` emits `/Users/tholley/refmatrix/.venv/bin/rmxgrep` (4,760 bytes, Sep 14 19:40) while the DEPLOYED wrapper is `/Users/tholley/refmatrix/bin/rmxgrep` (5,714 bytes, Sep 15 02:18) — 954 bytes of fixes never reach the path every rewritten grep in every agent session takes. Two concrete divergences, both verified: (a) the hook copy still honours `RMXGREP_MODE=plain`, the bypass the USER ordered removed 2026-09-15, and it is demonstrably live — `RMXGREP_MODE=plain .venv/bin/rmxgrep -n alpha f` returns grep output; (b) the hook copy LACKS the pipe short-circuit `if [ -p /dev/stdin ] || [ -p /dev/fd/0 ]; then exec "$REAL" "$@"; fi`, which is bug-005's fix for "a grep that READS A PIPE is a filter, byte-exact, no teach"
- **Files:** `~/.claude/hooks/rmxgrep-rewrite.py` (resolves the wrapper from the tree owning `rmx` on PATH, which lands in `.venv/bin`), `bin/rmxgrep` vs `~/refmatrix/.venv/bin/rmxgrep`, `src/refmatrix/search_hooks.py`
- **Root cause:** Wrappers deploy by COPY to `~/refmatrix/bin` — pip install does not move them (`project_grep_stdin_race_dialect_fix`). So `.venv/bin/rmxgrep` is whatever pip last installed and `bin/rmxgrep` is the fresh copy, and bug-008's durable fix made the rewriter resolve the wrapper AT RUNTIME from the tree owning `rmx`, which resolves to the venv — i.e. the fix for one stale-path bug selected the stale COPY. bug-008's family on a new axis: that row is `fixed`, and it is, for the path it was about
- **Fix:** FIXED 2026-10-06 (resolver half): `_wrapper()` in the generated rewriter now checks `<tree>/bin/<name>` BEFORE the sibling of the `rmx` on PATH, so the live path takes the DEPLOYED copy. The sibling stays in the chain for an editable install with no `bin/`. 4 tests, 2 RED first (`workflow/review-output/pytest-bug066-RED.log`): a fabricated deploy tree where both copies exist proves the ORDER, a bin-less tree proves the fallback still resolves, bug-008's property is re-asserted (the rendered bytes name no checkout), and a live assertion on THIS machine proves the order picks the 5,714-byte file — checked on the `plain)` case arm rather than on the prose, because the fixed wrapper mentions the bypass in the comment explaining its removal. **The deploy half is still open and the live test pins it:** `.venv/bin/rmxgrep` remains the stale 4,760-byte copy that still honours `RMXGREP_MODE=plain`, and the test asserts it DOES, so the day deploy syncs both locations that assertion fails and says so. Nothing resolves to it today. The `RMXGREP_MODE=rich` setting in `~/.claude/settings.json` is untouched — config, and the user's call. Until then the `plain` bypass is reachable and the pipe short-circuit is absent on the live path — the latter is the layer bug-005 added BECAUSE the Python-level `_is_stdin_piped` probe raced (the 0.65.1 stdin race), so its absence is a missing defence rather than a visible break: my probe of the peer's `diff | grep '^>'` case returns the right answer on BOTH copies today, because `rmx grep`'s own probe catches it. Reported by peer session gmd-b1, whose §3 non-reproducible observations (`-c` and non-`-c` disagreeing on one pipe) are consistent with that race and are the thing this row exists to pre-empt
- **Status:** fixed
- **Tags:** grep, wrapper, hook, stale-copy, deploy, bypass-still-live
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-067 {#bug-067}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** A learned `query/PATTERN` concept is UNREACHABLE by the very query that created it, whenever the pattern's literal text is not the canonical identifier form. `rmx grep 'roaring bitmap'` falls to the floor, teaches, and the NEXT identical grep falls to the floor again — forever. Measured on a throwaway store built from this repo's `src` + `docs` through the production ingest, replaying this project's own 121 repeated grep patterns (`eval/production/grep_learning_replay.py --reachability --repeated-only`, `workflow/review-output/grep-reachability-repeated.json`, 2026-10-06): of the 76 patterns that fell to the floor AND taught something, only **24 (31.6%)** were index-answered on an immediate repeat with the teach already drained — the most generous timing the loop can ever be given. **0 of 28 multi-word patterns moved** (patterns containing a space, over those that taught something; the row read `0 of 18` until ch-bsd r1 #s-4 found no definition reproduces that denominator from the committed JSON), and the stuck single tokens are the ones carrying `-`, `.` or quotes (`bug-008`, `project.scripts`, `scan-prompt`, `monkeypatch.setattr`)
- **Files:** `src/refmatrix/daemon.py` `_learn_grep_hits` (writes), `_op_grep_indexed` + `cli.py` `_grep_run`/`_grep_run_direct` (read)
- **Root cause:** `store.add_concept("query/<pattern>")` creates the canonical row PLUS identifier-variant ALIAS rows as separate entities, and ALL evidence is attached to the canonical id. The read matches `c.name ILIKE '%<literal pattern>%'` and JOINs `linkage_evidence`, so a pattern whose literal form is an alias finds a concept with ZERO evidence and the join yields nothing. Proven by direct SQL on the store: `query/roaring bitmap` evidence=**0**, `query/roaring-bitmap` evidence=**0**, `query/roaring_bitmap` evidence=**10**; same shape for `query/bug-008` (0) vs `query/bug_008` (8). `learning_enabled` works only because its literal IS the canonical form. Note this is NOT the normalization dropping the literal — the literal row EXISTS, it is just empty
- **Fix:** FIXED 2026-10-06 (`Store.grep_evidence`): the substring read now also matches `c.canonical_name ILIKE '%canonicalize_name(pattern)%'`, which is the SAME resolution `resolve_concept_ids` already used for query/context/neighbors — the read side of [[project_identifier_expansion]]'s variant unification, finally applied to grep. The SQL was in THREE copies (daemon op with `regexp_matches`, CLI direct and CLI replica with `~`, already drifted); all three now delegate to one `Store.grep_evidence`, so this did not get fixed three times. `SELECT DISTINCT` because canonical and alias rows can both match and a hit must not be returned once per spelling. A REGEX pattern is deliberately NOT canonicalized (a regex is not an identifier). **Re-measured on the same harness:** taught-and-reachable went **24/76 (31.6%) -> 49/60 (81.7%)**, multi-word **0/28 -> 24/27 (88.9%)** (CORRECTED 2026-10-06 per ch-bsd r1 #s-4 — the row said `0/18 -> 14/15`, i.e. 93%, and those denominators reproduce under no definition; `docs/measurements/grep-learning-replay.md#fix-correction` states the definition and gives the two other defensible pairings), and first-call index answers rose 29 -> 43 of 122 because the canonical predicate also reaches ingest-time concepts (`workflow/review-output/grep-reachability-repeated-fixed.json`). 11 patterns remain stuck, 10 of them regexes (`^ **r3 (2026-10-06):** bug-074's literal line check silently cut this reach (5 of bug-070's 16 instrument patterns lost their index answer) and the guards were moved to `verify=False`; restored by bug-078. | `, `daemon_mod\.(ping|call)\(`, `\{#[a-z0-9-]+\}`) where the learned name is the literal regex text and regex-matching a name is a different operation — a known limitation, not the same defect. 14 tests, 9 RED first (`workflow/review-output/pytest-bug067-RED.log`) (the second is the one-place fix and matches [[project_identifier_expansion]]'s query-time variant unification — the read side of that unification was never applied to the grep lookup). Acceptance is the reachability harness, not a unit test: the number to move is 24/76, and a fix that only handles spaces leaves the `-`/`.` cases. A SECOND finding from the same run, worth its own row if it survives triage: a BRE-invalid pattern is rejected at the fail-loud guard with exit 2 BEFORE any telemetry row is written, so those greps are invisible in `query.log` (9 of the 121 repeated patterns) while the `rmxgrep` wrapper silently serves them from real grep
- **Status:** fixed
- **Tags:** grep, learning, index, aliases, identifier-expansion, silent-wrong-answer, measured
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-068 {#bug-068}

- **Opened:** 2026-10-06
- **Release:** unreleased
- **Symptom:** `84cd783` ("Namespace GMD doc ids by project; **sync gmd tooling**") replaced `tools/gmd/lint.py` with the upstream canonical copy and REVERTED two refmatrix-specific hardenings, taking **8 tests** red with it: `no-gmd-version` went from `error` back to `warn` (landed 4 commits earlier as `40edd2f`) and the `unclosed-fence` check disappeared entirely (landed in `8c090f0`, plan7-10 r4 #b-2-r4). Found 2026-10-06 by a full-suite run during plan-14, not by the sync
- **Files:** `tools/gmd/lint.py` (vendored), `~/claude_tools/gmd/lint.py` (canonical, STILL MISSING BOTH)
- **Root cause:** A vendored copy was re-synced FROM a canonical tree that is behind the vendored one. The sync was one-directional and nothing compared behaviour — only text. `84cd783`'s own verification says "lint error counts are identical before and after in this repo", and that was TRUE: `40edd2f` had already converted every file that lacked a `gmd:` key, so a demoted gate had nothing left to fire on. **A check whose corpus is already clean cannot tell you it stopped checking** — the same shape as `impression_bsd_guard_cannot_fire`
- **Fix:** FIXED 2026-10-06: both hardenings ported forward onto the NEWER linter (keeping its two-phase lint and SPEC §3 id-shape enforcement) rather than reverting the sync wholesale — `NOT_GMD_RE` + the error-with-opt-out block, and `fence_opened_at` + the `unclosed-fence` issue. 29 tests pass; project lint 0 errors, 44 warnings. **UPSTREAM CLOSED 2026-10-06** (`~/claude_tools/gmd` `8a65aa2`): canonical now owns both gates, `SPEC.md` gains `#declare` (the error + the `<!-- not-gmd: <why> -->` line-1 opt-out, reason required) and `#fences`, and `scripts/test-lint-gates.py` pins them with 9 stdlib fixtures wired into the self-lint CI — verified load-bearing, 6 of 9 fail against the pre-hardening lint.py. Both SPEC sections re-vendored here, so `lint.py` is byte-identical to canonical again and the only SPEC difference is the project-prefixed `id`. The next sync cannot silently revert this because the gates now have fixtures that MUST fail rather than an error count that can be clean for the wrong reason
- **Status:** fixed
- **Tags:** gmd, lint, vendored-copy, upstream-sync, regression, guard-cannot-fire
- **Prior:** -
- **Seen:** 1 · family docs-process · guard -

### bug-069 {#bug-069}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** Three tests fail at `660442c` (the plan-14 branch point) and were ALREADY failing before any plan-14 work — verified by running them in a detached worktree at that sha: `test_plan3_remedy_r7::test_locate_names_a_store_whose_replica_is_missing` (asserts `federated_locate` reports a skip reason for a store whose replica is missing; `out["skipped"]` carries no reason, so a store that could not be read is dropped SILENTLY), `test_phase8_mcp_sched::test_federated_concept_groups_by_project` and `test_ui_server::test_where_federates`
- **Files:** `src/refmatrix/search.py` (`federated_locate`/`_locate_one_project`/`_replica_bundle`), `src/refmatrix/hub.py` + the UI `where` route
- **Root cause:** NOT diagnosed — logged so the next full-suite run does not re-attribute them to whatever work is in flight. The locate one is the plan-3 r8 symptom (`_replica_bundle`'s third caller reporting its skips) reappearing or never fully closed, which would make it a RECURRENCE of that remedy rather than a new defect; the other two are federation across discovered roots and may be environment-dependent on this machine's fleet
- **Fix:** FIXED 2026-10-06. The registry's question — r8 regressing, or its test asserting something r8 never shipped — resolved as **the latter, plus a second unrelated cause**. (1) `_locate_one_project` really had no reasons channel: r8 fixed the two call sites its finding quoted and left the third, whose filename leg was a bare `except Exception: pass` and whose keyword leg called `_replica_bundle` WITHOUT `on_error` (and `_replica_bundle` swallows its own failures, so the wrapping `except` there was dead code). It now returns `(hits, reasons)` like `_where_one_project`, and `federated_locate` turns each reason into a `skipped` row. (2) The other two failures were NOT a product defect at all: r8 added the `on_error=` keyword at two call sites and both tests' `_replica_bundle` doubles were 2-positional lambdas, so the real code raised `TypeError: <lambda>() got an unexpected keyword argument 'on_error'` — `federated_concept` correctly reported every project as skipped (so `projects` was empty) and `/api/where` lost its code leg and answered with memory hits alone. Both doubles take `**kw` now. Gates: r7's own `test_locate_names_a_store_whose_replica_is_missing` (the RED, failing since r8) plus `test_locate_reports_the_filename_leg_on_its_own`, which drives the filename leg with NO keywords so the keyword leg's reason cannot mask it
- **Status:** fixed
- **Tags:** tests, federation, locate, replica, silent-skip, stale-double, signature-change
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-070 {#bug-070}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** bug-067's fix widens the index match on SHORT PUNCTUATED patterns: `rmx grep 'error:'` went from 0 index rows to **62**, because `canonicalize_name` drops the `:` and the pattern then joins every `error`-family learned concept. Precision against the floor's own `rg` control falls to 0.05 for `error:`, 0.01 for `' error: '`, 0.02 for `ERROR`, 0.50 for `timeout` (4 of 59 scored patterns; the other 55 have a median precision of **1.000**, `docs/measurements/grep-learning-replay.md#precision-outliers`)
- **Files:** `src/refmatrix/store.py` `grep_evidence` (the `c.canonical_name ILIKE` predicate), `src/refmatrix/identifier.py` `canonicalize_name`
- **Root cause:** The breadth is OLDER than the fix for unpunctuated tokens — measured on one store, `ERROR` returns 62 rows with the canonical predicate and 62 without, so plain substring `ILIKE` over concept names was always this wide. What the fix adds is the punctuated spelling: `error:` was 0 rows before and 62 after, i.e. a caller who asked for a narrower thing now gets the family. `roaring bitmap` 0 -> 10 on the same probe is the same mechanism doing its job
- **Fix:** FIXED 2026-10-06 on the token-aligned candidate, chosen by measuring FOUR arms over one store built through the production ingest (`docs/measurements/grep-canonical-breadth.md`; raw in `eval/production/results/grep_learning/bug070-*.json`; new instrument `eval/production/grep_evidence_breadth.py`). **The obvious fix was wrong and the measurement is what said so:** plain equality on `canonical_name` destroyed the bridge — 10 of 16 patterns lost their index answer — because a concept's canonical name is NAMESPACE-PREFIXED (`keyword_roaring_bitmap`, not `roaring_bitmap`). Anchoring on `c.name`'s post-slash tail lost `replica bundle`, whose concept is `keyword/_replica_bundle`. The shipped predicate anchors on the canonical name's TRAILING SEGMENT (`canonical_name = canon OR canonical_name LIKE '%\_canon' ESCAPE '\'`, with `_`/`%` escaped so they are not LIKE wildcards): `error:` drops from 74 rows / 26 distinct concepts to 41 / 5, all 16 patterns still answered. THE TRADE THE ROW DEMANDED, measured: reachability over this project's own 132 repeated patterns is IDENTICAL between arms — 42 first-call index answers, 46 taught, 78 second-call index, 38 scored, precision median 1.000, same single outlier (`timeout` 0.50), 301 index rows — so the narrowing costs nothing the instrument can see. Precision against a literal `rg` control was tried as the metric and DISCARDED: it reads 0.000 for every multi-word pattern by construction (the bridge answers a space-spelled query from underscore-spelled evidence) and would have indicted the mechanism it was built to protect. **`ERROR` and `timeout` are unchanged on purpose** (74/26 and 26/6 in both arms): their breadth is the OTHER predicate, `c.name ILIKE '%pattern%'`, the pre-bug-067 contract — the registry's cap-the-distinct-concepts candidate applies to that one and stays open as a separate decision, pinned by `test_the_name_predicate_breadth_is_deliberately_unchanged`. 6 tests (1 RED at HEAD + 5 guards that fire against the rejected arms), 4 mutations killed **r3 (2026-10-06):** "all 16 patterns still answered" stopped being true when bug-074 shipped; see bug-078 for the restoration and its re-measure.
- **Status:** fixed
- **Tags:** grep, learning, index, precision, canonicalization, measured, tradeoff
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-071 {#bug-071}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** **A REGRESSION I introduced and hit within minutes of deploying it.** bug-062's fix judged stdin by the fd's shape and counted `S_ISSOCK` as a stream. This harness hands a BACKGROUNDED command a unix socket on fd 0, so `rmx grep PATTERN` tried to FILTER a socket that never delivers data and never delivers EOF and blocked forever: a real process (pid 56420) sat at **0.11 s CPU for 4:52** with `lsof` showing `0u unix ->0xfff1e71d1b0d9230`, while the identical grep in the foreground took **0.21 s**
- **Files:** `src/refmatrix/cli.py` `_is_stdin_piped`
- **Root cause:** The fd-shape rule was right about FIFO-vs-CHR (that is bug-062) and wrong to generalise to every stream-ish type. A socket on fd 0 is not a producer in a pipeline — nothing in a shell pipeline hands a socket to a filter — it is an artifact of HOW the command was launched, and this harness produces it for every backgrounded command, i.e. for a very common agent invocation
- **Fix:** FIXED 2026-10-06 in the same session, before the next commit: `S_ISSOCK` no longer counts. FIFO (a shell pipeline, bug-062's actual case) and REG (an explicit `< file`) remain streams; CHR, SOCK, DIR, BLK explore. RED first with a hard 30 s timeout, because the failure mode is a HANG and a test for it must fail by timing out rather than hanging the suite (`test_a_socket_stdin_explores_instead_of_blocking_forever`). **The lesson is the diagnosis, not the patch:** I first assumed my own change was innocent because a bare command's fd 0 measured CHR, re-measured the two command SHAPES I thought were involved, and both said CHR — the answer only came from `lsof -p <pid>` on the stuck process itself, which named a type I had not considered. A hang is the worst failure a read command has: indistinguishable from slow, and it costs the whole turn
- **Status:** fixed
- **Tags:** grep, stdin, regression, self-inflicted, hang, socket, harness
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-072 {#bug-072}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** Plan-15 (0.75.0) shipped with two plan-12 guard tests failing, and NOBODY ran the full suite after it landed: `test_plan12_remedy.py::test_store_health_sees_a_stale_memory_partition` and `::test_health_names_the_worst_partition_not_the_first_alphabetically`. Both patched `store.derive_code_hash` with a ZERO-ARG `lambda: "current"`; task 15.1 gave the function a `pass_name`, so `stamp_derive` raised `TypeError: <lambda>() takes 0 positional arguments but 1 was given`, `_store_health` caught it into `derive_error`, and the whole `derive` key vanished from health — the second test then died on `KeyError: 'derive'`. Fixing the arity exposed the real semantic half: 15.1 reads an UNTAGGED stamp hash as `legacy-union` / `code_unknown`, never `behind_code`, so an untagged `code_hash="older"` fixture can no longer reproduce the hot gate those tests exist for
- **Files:** `tests/test_plan12_remedy.py` (the two doubles), `src/refmatrix/store.py` `derive_code_hash` / `derive_status` (15.1's scheme tag), `src/refmatrix/daemon.py` `_store_health` (the catch), `src/refmatrix/hub.py` `_gather_queues`
- **Root cause:** A signature change swept its `src/` callers and not its test doubles, and the one surface that would have said so swallows the error into a field NO code in `src/` read — `grep -rn derive_error src/` returned exactly the line that WRITES it. So a store whose derive DETECTOR is broken produced a hub row identical to a clean one: the alert does not fire, which is correct (a probe timeout must not be hot), but nothing said anything either. Same shape as bug-039 one level in — the detector's own failure mode was invisible
- **Fix:** FIXED 2026-10-06 on `task-15.4-stamp-coverage`: both doubles take `pass_name=None` and speak 15.1's scheme (`"p1:current"` expected vs `"p1:older"` stamped), so the `behind_code` branch is what they test again; `hub._gather_queues` now carries `derive_error` onto the row, pinned by `test_a_broken_derive_detector_is_reported_not_silently_clean`. Full suite 2404 passed / 5 failed at the branch point, 3 of which are bug-069
- **Status:** fixed
- **Tags:** tests, derive, stale-double, signature-change, silent-failure, plan-15
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-073 {#bug-073}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** `rmx grep ERROR` returns index rows on a corpus where real grep matches `ERROR` NOWHERE. `Store.grep_evidence` matched `c.name ILIKE '%pattern%'` unconditionally; ILIKE is case-INSENSITIVE and grep is case-SENSITIVE unless `-i`. Measured on a src+docs store: `grep_evidence("ERROR")` and `grep_evidence("error")` returned BYTE-IDENTICAL row sets (74 each), while `rg -l ERROR` matched 0 files and `rg -l error` matched 52. The canonical predicate folds case too (`canonicalize_name` lowercases), so neither predicate could honour it
- **Files:** `src/refmatrix/store.py` `grep_evidence`, `src/refmatrix/cli.py` (both read paths), `src/refmatrix/daemon.py` `_op_grep_indexed`
- **Root cause:** `gf["ignore_case"]` was ALREADY parsed and already reached the regex path (`_re.IGNORECASE`) and the tool argv (`-i`) — it simply never reached the index read. Found by the user asking what the ILIKE issue was, while bug-070's row framed the same predicate purely as BREADTH; case explained the precision outlier that breadth could not (`ERROR` 0.02 was the control matching nothing, not a loose family)
- **Fix:** FIXED 2026-10-06: `ignore_case` threaded into `grep_evidence` from all three callers, and the row verification (bug-074) applies the caller's case to the actual line. Live: `rmx grep error f.txt` hits, `rmx grep ERROR f.txt` reports no matches, `rmx grep -i ERROR f.txt` hits — grep's behaviour exactly. 2 tests in `tests/test_grep_evidence_verified.py` **r3 (2026-10-06):** the fix reached two of three `grep_evidence` callers — the daemon RPC never sent `ignore_case`, and the live evidence above used NAMED files, which never reach the index. Completed by bug-077. Fixed on `bsd-r1-remedy` only; not on master until the merge.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, case, drop-in, ilike, measured
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-074 {#bug-074}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** An index row names a `file:line` where the pattern IS NOT. `grep_evidence("error")` returned `brief.py:155`, which is `def _pairs(...)`; that function's body holds "error" at line **159**. Hand-verified, 6 of 6 sampled rows were `def` lines. For a code symbol the semantic ingest attaches a keyword concept's evidence to the enclosing SYMBOL'S DEFINITION line, not to the token's line. Precision against a literal `rg` control, measured on a src+docs store: `error` **0.000** (66 rows), `bitmap` 0.087, `partition` 0.230, `timeout` 0.542, `pagerank` 0.227
- **Files:** `src/refmatrix/store.py` `grep_evidence` (the read), `src/refmatrix/ingest.py` (the writer that chose the def line)
- **Root cause:** Correct for a GRAPH — "this symbol mentions this concept" — and wrong for a grep drop-in, which promises lines that match. It explains three things that were separately unexplained: the ~0 precision on single tokens, why the replay measured precision median 1.000 (it scored LEARNED `query/*` rows only, whose evidence came from a real floor result and therefore IS a match line), and why the rg-control metric looked like 0.000 and was discarded. **Word-boundary matching does NOT fix it** — measured: `error` 0.000 -> 0.000, `bitmap` 0.087 -> 0.056 (worse), `partition` 0.230 -> 0.223 (worse), only `timeout` improves; it halves the concept list and changes nothing about row correctness
- **Fix:** FIXED 2026-10-06 by the user's suggestion — verify keyword presence per row before returning it. `store.verify_evidence_rows` reads each row's line (one read per DISTINCT file, cached) and drops rows that do not hold the pattern, honouring `regex` and `ignore_case`. Measured after: every pattern that still answers is precision **1.000** (`bitmap` 4 rows, `timeout` 13, `partition` 43, `pagerank` 5) and `error`/`ERROR` return ZERO rows and fall through to the real grep floor. Cost +2-3.6 ms p50 (3.0 -> 5.4-6.6 ms) against a floor measured in tens of ms to seconds. **The safety property**: every caller's shape is `if rows: render; return` then the floor, so a fully-filtered answer degrades to REAL GREP, never to a false "no matches" — that is what makes it a filter and not a bug-058-class short read, and it is pinned by an end-to-end test asserting the floor banner. Unreadable rows are dropped AND COUNTED in `verify_stats`. 12 tests; two existing fixtures were exposed as unfaithful (they attached evidence to lines that never contained the pattern, which production cannot do) and now derive their hit lines. **NOTE**: this will LOWER the measured index share in `docs/measurements/grep-learning-replay.md` (18.5% -> 31.7% counted all index answers, including the low-precision ones) while raising quality — the report needs a re-run and a scope line **r3 (2026-10-06):** shipped bug-076 (verification after the SQL `LIMIT`) and bug-078 (the spelling bridge cut). Fixed on `bsd-r1-remedy` only; not on master until the merge.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, evidence, granularity, precision, measured, user-found
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-076 {#bug-076}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** `rmx grep error` returned **13 of 96** real matches with exit 0 and nothing on stderr; `partition` 51 of 128 (copy of the live replica, default `--limit 100`).
- **Files:** `src/refmatrix/store.py` `grep_evidence`; `src/refmatrix/cli.py` `_grep_index_notes`; `src/refmatrix/daemon.py` `_op_grep_indexed`
- **Root cause:** bug-074 verified rows AFTER the SQL `LIMIT`; most raw rows are `def`-line rows verification drops, so the cap was spent on rows that never reach the user. bug-058's silent short read, introduced by its own fix.
- **Fix:** Page the SQL until `limit + 1` VERIFIED rows exist; `stats["capped"]` travels through the daemon op, and every index read path prints `rmx grep: index answer capped at --limit N` on stderr when it bites. Live copy after: `error` 96 of 96, `partition` 100 + capped note. tests/test_grep_verify_before_cap.py (5, all RED at bb5b97f). ch-bsd r3 #b-1.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, truncation, silent-failure, bsd
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-077 {#bug-077}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** `rmx grep -i error` answered from the index on the direct path and fell to the floor on the daemon path, same store. Separately, `rmx grep error e.txt` matched `ERROR here` and exited 0 where grep exits 1.
- **Files:** `src/refmatrix/cli.py` `_grep_run` (RPC args), `_grep_rg_fallback` (case flag)
- **Root cause:** bug-073 threaded `ignore_case` into the two in-process callers and not into the RPC. The floor mapped no flag to rg `-S` (smart-case) and grep `-i` — rmx's old "case-insensitive substring" default, never grep's.
- **Fix:** The RPC sends `ignore_case`; the floor is `-s` / no `i` unless `-i`; the `--regex` help no longer claims case-insensitive. tests/test_grep_case_every_path.py drives `_grep_run` with only the socket replaced (RPC test + 2 floor tests RED at bb5b97f). ch-bsd r3 #b-2.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, case, sibling-path, drop-in, bsd
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-078 {#bug-078}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** On a copy of the live replica `build context`, `scan prompt`, `replica bundle` all returned 0 index rows after bug-074 (they had 12/20/7). The tests that guarded this reach had been moved to `verify=False` and stayed green.
- **Files:** `src/refmatrix/store.py` `identifier_variant_regex`, `verify_evidence_rows`; `tests/test_grep_learned_reachable.py`; `eval/production/grep_evidence_breadth.py`
- **Root cause:** bug-074 checked `pattern in line`; a row reached through bug-067's canonical bridge sits on a line holding the IDENTIFIER (`roaring_bitmap`, `RoaringBitmap`), never the space spelling.
- **Fix:** When the canonical bridge is engaged and the pattern has 2+ words, verification also accepts the words joined by `_`/`-`/space/nothing, case-insensitively; single-word patterns get no variants (bug-073's case and `error:`'s colon hold). The two guards assert `_op_grep_indexed` again, on corpus lines that hold the identifier. The instrument passes `verify=` explicitly and reports both. Live copy after: build context 1, scan prompt 4, replica bundle 4 — the rest are `def`/wrong-line rows bug-074 correctly drops. ch-bsd r3 #b-3.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, canonical, test-bent, bsd
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-079 {#bug-079}

- **Opened:** 2026-10-06
- **Release:** ~0.74.0
- **Symptom:** `rmx grep -rc zzz sub` printed a bare `0` (grep: a row per walked file); `-c alpha ./f0.txt f0.txt` printed ONE row `f0.txt:6` (grep: `./f0.txt:3` `f0.txt:3`).
- **Files:** `src/refmatrix/cli.py` `grep()` (`paths`), `argv_count_rows`, `argv_rank`, the nothing-matched `-c` branch
- **Root cause:** r2's remedy dropped the `with_filename` guard on the empty-output `else: echo 0`, and `grep()` converted argv to `Path` objects before any of the spelling-identity fix ran (`str(Path('./f0.txt')) == 'f0.txt'`).
- **Fix:** `paths` stays the argv strings; `argv_count_rows` expands a directory into its walked files (`rg --files --sort path`, `os.walk` without rg); a bare `0` only for a path-less read; `argv_rank` matches the raw spelling before `normpath`. tests/test_grep_count_rows_e2e.py, `/usr/bin/grep` as the control (5, all RED at bb5b97f). Without `-r`, rmx still walks a directory where BSD grep refuses it — pre-existing, rg semantics. ch-bsd r3 #b-4.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, drop-in, count, argv, bsd
- **Prior:** -
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-080 {#bug-080}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** An UNREADABLE per-store `learn.off` marker read as "no marker" with no word: `learn_switch.decision()` on a `chmod 000` store dir returned `Decision(enabled=True, rule='default', marker_error=None)`.
- **Files:** `src/refmatrix/learn_switch.py` `decision`; sibling: `bin/rmxgrep`/`bin/rmxrg` `[ -f "$root/.refmatrix/learn.off" ]`
- **Root cause:** ch-bsd r1 #m-3's fix wrapped `Path.exists()` in `except OSError`, but on Python 3.14 `exists()` returns False on PermissionError and never raises, so the branch was dead. It was verified only with `exists` PATCHED to raise (`tests/test_learn_toggle_sites.py`), a state production cannot reach. Found by ch-bsd r3 #m-2's request for a test.
- **Fix:** `_marker_present` stats the path: FileNotFoundError/NotADirectoryError means absent, any other OSError propagates to the existing `marker_error` report. Both tests now use a real `chmod 000` (RED on the old code). **Siblings fixed the same day at the user's direction:** `bin/rmxgrep` (`[ -f ]` → `_marker_on`: `[ -e ]`, an unsearchable parent dir counts as unreadable), and the rendered rewriter (`os.path.exists` → a stat-based `_marker_present`). Both report to `~/.refmatrix/learn-switch.log`, not stderr, because their output must stay the real tool's bytes; `rmx learn status` prints that log and shows `UNREADABLE` instead of `-`. **`bin/rmxrg` had NO toggle check at all** (with `RMX_LEARN=0` it still called `rmx grep`); it now carries the same block. 4 tests RED on the old code (`bug080-shell-red.log`).
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** learn-switch, silent-failure, test-patched-unreachable, bsd
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-081 {#bug-081}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** Through the PreToolUse rewrite, `grep -c 'self.root\b' store.py` printed `0` and exit 1 (`/usr/bin/grep`: 26, exit 0), and `grep -c '^ **Also the PIPE path (2026-10-07):** `printf '+ a\n- b\n+ c\n' | rmx grep -c '^+'` prints `0` where grep prints `2` — rmx's stdin filter reads a non-`-E` pattern as a fixed string, so the documented `git diff | rmx grep -f '-c' "^+"` never worked. | 15 |' plan-of-plans.md` printed `0`/exit 1 (grep: 1). Silent false negatives on deployed 0.76.0, 2026-10-06.
- **Files:** `src/refmatrix/cli.py` grep floor (`-F` for a non-regex pattern)
- **Root cause:** rmx treats a pattern without `-E` as a FIXED string, while grep treats it as a BRE. `\b`, `^`, `$`, `.`, `*` and `[...]` are BRE syntax, read literally by `rg -F`. Only `|` was given a loud refusal (0.65.1), so the rest fall through as literals and answer "no matches". bug-058's shape: a wrong answer that looks like a real one.
- **Fix:** Not fixed in `rmx grep`. The drop-in exposure ends with plan-16 (the shim execs the real grep, whose BRE is native). The explicit `rmx grep` still needs BRE → ERE translation or a loud refusal for any BRE metacharacter, logged here for that command's backlog.
- **Status:** closed: duplicate of bug-167 (L420 triage 2026-12-01)
- **Tags:** grep, drop-in, bre, false-negative, silent-failure
- **Prior:** `project_grep_dropin_sync_stale_sql_calls#grep` / unknown-transcript / check-gap
- **Seen:** 3 · family silent-failure · guard -

### bug-082 {#bug-082}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** `rmx grep`'s delegate branch (flags the index cannot express, e.g. `--include`) ended its learn call in a bare `except Exception: pass`, so a failed teach vanished; it also taught the tool's cwd-relative path spelling.
- **Files:** `src/refmatrix/cli.py` `_grep_delegate`
- **Root cause:** The no-silent-failures and absolute-path fixes (321ff97) were applied to `_grep_rg_fallback` and not to its sibling. Found by ch-bsd plan-16 spec review #m-5 and round 4 #b-5.
- **Fix:** The failure is named on stderr (stdout stays the tool's bytes); hits are absolute (`normpath(join(cwd, f))`); unparsable lines are counted on stderr. `tests/test_grep_learned_paths_absolute.py::test_the_delegate_branch_teaches_absolute_paths_too` RED (`'./a.txt'`). The branch itself is replaced by plan-16 task 16.5.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, learn, silent-failure, sibling-path, bsd
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-083 {#bug-083}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** The bug-076 fix duplicated one row and lost another at each page boundary: `rmx grep error` on the replica returned a row twice in 2 of 5 runs; the paged read was also up to 11x slower than one read (1004 ms vs 87 ms).
- **Files:** `src/refmatrix/store.py` `grep_evidence`
- **Root cause:** `LIMIT ? OFFSET ?` paging over `ORDER BY e.path, ev.line`, which ties whenever several concepts share one line; DuckDB promises no tie order between two queries. ch-bsd r4 #b-1.
- **Fix:** ONE read in a TOTAL order (`path, line, linkage, concept, entity`), verified lazily until `limit + 1` rows are kept (`verify_evidence_rows(stop_after=)`); no OFFSET. Replica copy: no duplicates, `Q` 66 ms. `test_a_capped_read_never_duplicates_or_loses_a_tied_row` RED (10 rows, 7 distinct) on the old code.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, paging, order, bsd
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-084 {#bug-084}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** The index answer depended on the cwd: `rmx grep error` returned 96 rows from the project root and 5 from `src/` ("660 dropped").
- **Files:** `src/refmatrix/store.py` `verify_evidence_rows`
- **Root cause:** 515 of 747 raw `error` rows carry RELATIVE paths learned before 321ff97; verification read them against the process cwd. 321ff97 made only NEW rows absolute, and old rows are never relearned because the index keeps answering. ch-bsd r4 #b-5.
- **Fix:** Relative row paths resolve against `base` = the project root (`store.root.parent`), what they were relative to when learned. Replica copy: 88 rows from the root, `src/` and `/tmp` alike. `test_a_relative_row_verifies_regardless_of_the_cwd` RED. **r5:** rows were read resolved but PRINTED unresolved (7 of 10 printed paths missing from a subdirectory; one file split into two `-c` rows). Now each row carries the resolved path, de-duplicated after resolution. The GLOBAL store's relative rows (387 of 1,087 resolve under `$HOME`) need a data decision; see `impl-remedy-bsd-r5-c8278b1`.
- **Status:** fixed (bsd-r1-remedy, unmerged)
- **Tags:** grep, index, paths, cwd, bsd
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-085 {#bug-085}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** 2026-10-07 ~02:05–02:23: the refmatrix project daemon (pid 53061, up 4 h, 0.76.0) stopped answering — `rmx daemon status` hung past 10 s while the hub answered at once. The process was CPU-bound in Python on its main thread (93% CPU, 1.9 GB RSS) with DuckDB's TaskScheduler threads idle, and `rmxd.log` has no entry for the op between 02:05 and the restart. On relaunch (pid 15099) the boot repaired `idx_entity_links_lk_concept rows=589248`. Separately, an UNSUPERVISED `rmx hub start` (pid 63339) held :7777, so the first hub kickstart started a supervised hub that could not bind. **Third wedge, 2026-10-07 ~10:00, with NO test suite running:** pid 22418 (up 7.5 h) at 129% CPU, 18 clients queued on the live socket, `daemon status` hung past 5 s. The `sample` shows most threads in `lock_PyThread_acquire_lock` / `__psynch_cvwait` and DuckDB workers idle: one Python op holds the store lock and spins while everything queues. The last log lines were learn-queue drains (09:55:35, 09:56:05). A `rmx save-state` sat behind it at 0% CPU. Evidence: `workflow/review-output/daemon-22418-wedge-sample.txt`. The suite is a trigger but not the only one. **Fourth, CAUGHT, 2026-10-07 10:14:** a py-spy watcher (CPU >= 80% for 60 s) fired on pid 1569 6 min after an edit to `src/refmatrix/store.py`; it held 90% CPU for 7+ min.
- **Files:** `src/refmatrix/store.py` (`purge_path`, `fold_concept_dups`, `prune_noise`, `_drop_lance_for_purge`); hub supervision
- **Root cause:** **py-spy names the op (2026-10-07 10:14):** `watch flush -> sync_files -> _sync_paths -> purge_path -> purge_entity -> _drop_lance_for_purge -> lance.dataset.delete("id = N")`, ONE Lance delete per entity of the re-synced file, all under `_store_lock`. 910 of ~990 busy-thread samples in a 20 s record sat in `lance/dataset.py:2377 delete`. store.py has 221 entities (cli.py 510, daemon.py 268), and `code.lance` carries 60,944 versions / 10,189 deletion files / 168 fragments, never compacted, so each delete cost ~1-2 s. The batched `_drop_lance_for_purge_batch` existed (used by `_bulk_purge_ids`) but `purge_path`, `fold_concept_dups` and `prune_noise(drop=True)` looped the per-entity form. This proves wedge 4; wedges 1-3 match its signature (CPU busy, store-lock waiters, no op log) but were not profiled. Evidence: `workflow/review-output/pyspy-wedge-1569-20261007-101452.*` (dump with locals, raw record, speedscope), idle baseline `pyspy-daemon-1569-idle-baseline.txt`.
- **Fix:** Restarted at the user's direction: `rmx daemon restart --relaunch` (verified 53061->15099), orphan hub 63339 stopped, hub kickstarted once more (15591). **Fix (bsd-r1-remedy, undeployed):** the three loops issue ONE Lance delete per kind (`_drop_lance_for_purge_batch`) and purge each entity with `_skip_lance=True`; `tests/test_purge_path_batched_lance.py` counts Lance versions on a real dataset (RED at HEAD: 12/6/4 commits, `bug085-red*.log`). **Still open:** `code.lance` compaction + old-version cleanup (store surgery, user decision); an op-start log line so the next wedge names itself without a profiler.
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: store.py _drop_lance_for_purge_batch)
- **Tags:** daemon, wedge, hub, orphan, index-drift, visibility
- **Prior:** `none` / n/a / novel
- **Seen:** 4 · family budget-latency · guard -

### bug-087 {#bug-087}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** Live outbound HTTPS to huggingface.co's CloudFront (108.138.246.x:443) from the hub's embed/rerank workers and from a pytest run; after the fix, the eval CodeRankEmbed retriever still made 4 connects under a socket guard (ch-bsd r6 #b-2). A partial model cache loaded SILENTLY (tokenizer missing: cosine 0.553; modules.json missing: no Normalize, cosine 0.952) (r6 #s-2).
- **Files:** `src/refmatrix/models_local.py`, `embedder.py`, `reranker.py`, `eval/retrievers/coderankembed_retriever.py`, `daemon.py` (`_op_context`)
- **Root cause:** `SentenceTransformer(name)` / `CrossEncoder(name)` check the hub for a newer revision on every load. `huggingface_hub` freezes `HF_HUB_OFFLINE` at import, so an env var set after the import does nothing, and model REMOTE code calls `cached_file` without `local_files_only`.
- **Fix:** `43e0fa5` (load_local, local_files_only) then `f39ec41`: `enforce_offline()` flips the imported hub constant, `missing_files()` refuses a partial cache, load TypeError/ValueError map to ModelNotCached, the eval retriever loads through `load_local`, and `rmx context` returns a rerank failure as a `warnings` entry (stderr). Tests: `tests/test_models_offline.py` (14), `tests/test_context_rerank_warning.py` (3); mutations D1/D2/S2/S2b killed. Deployed hub workers keep calling out until deploy.
- **Status:** fixed (`43e0fa5`; L420 triage 2026-12-01: 43e0fa5, f39ec41 models_local.enforce_offline)
- **Tags:** models, network, offline, huggingface, eval
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-088 {#bug-088}

- **Opened:** 2026-10-07
- **Release:** post-mod
- **Symptom:** The test suite reaches LIVE rmx sockets: the conftest recorder (92c374c) logged 72 in-process connects in one full run (66 to the hub's `models.sock`, 6 federated reads of `~/.refmatrix/rmxd.sock`). The recorder only records; it cannot see spawned `rmx` subprocesses, omits the third live store (`~/github/atollogy/bdep/viascope/.refmatrix/rmxd.sock`) and IPv6 loopback `::1:7777` (ch-bsd r6 #s-5). **2nd sighting, 2026-10-07 ~12:25:** a new test of mine (`test_each_cli_render_site_prints_the_count[memory bulk-forget]`, `_root` unpatched) reached THIS project's live daemon socket with a `memory_bulk_forget` DRY-RUN preview and hung on the busy daemon. The recorder logged it (pid 18577). Nothing was deleted: the apply never ran, entity 1 is a doc (no memory match), and the memory count was 489 before and after. Fixed in the test (`_root` → tmp, `daemon.ping` → False); the refuse stage would have stopped it.
- **Files:** `tests/conftest.py` (`_LIVE_UNIX`, `_LIVE_TCP`, record mode)
- **Root cause:** `conftest.py` isolates `~/.claude/hooks` and the agent bashrc, but not `_root()` or `$HOME`, and the recorder is an in-process `pytest_configure` patch with a hard-coded path list.
- **Fix:** NOT FIXED; isolation DEFERRED by the user (2026-10-07). The planned refuse stage: tests get their own model worker; federated tests a tmp global root; spawned subprocesses a tmp HOME (with `HF_HOME` at the real cache) and a sitecustomize via `PYTHONPATH` so children record too; the unix set built from `registry.json`; `::1` matched; then the recorder REFUSES. Until then auditors run targeted test files only (memory `project_suite_reaches_live_sockets`).
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: tests/conftest.py:62-75 task 23.0 sandbox)
- **Tags:** tests, isolation, live-socket, conftest
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-089 {#bug-089}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** `rmx search-dense "database migration" --kinds code --k 2` on viascope (0.76.1): `File "src/refmatrix/cli.py", line 10353, in search_dense_cmd: dist = h["distance"] KeyError: 'distance'`.
- **Files:** `src/refmatrix/cli.py` (`search_dense_cmd`)
- **Root cause:** The daemon's `ann_search` returns RERANKED hits as `{id, reranked, score}` with no `distance`; the CLI's table assumes every hit carries `distance`. Found 2026-10-07 while checking the store after the Lance compaction. Not caused by it: the before/after fingerprints are identical and the op answered `ok`.
- **Fix:** NOT FIXED. Render `score` when `reranked` is set (and label the column), else `distance`; add a test with a reranked hit.
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: cli/vectors_cmds.py:293-302)
- **Tags:** cli, search-dense, rerank, render
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-090 {#bug-090}

- **Opened:** 2026-10-07
- **Release:** 0.77.0
- **Symptom:** `rmx hub relaunch-fleet` (2026-10-07) printed `loaded job env PATH: loaded '...' != rendered '...'` for the fleet, and "fixing" it wrote the INSTALLING shell's PATH into all plists: a Claude Code session's versioned `~/.claude/plugins/cache/.../<hash>/bin` dirs, plus `::` and `./` (both the cwd).
- **Files:** `src/refmatrix/launchctl.py` (`render_plist`, `render_hub_plist`), `src/refmatrix/session_launchctl.py` (`render_plist`)
- **Root cause:** All three LaunchAgent renderers exported `os.environ["PATH"]` of the caller, so a render depended on which shell ran it, and the drift check could never agree across shells.
- **Fix:** `fbb7134` (deployed as 0.76.2, `f2055e6` + `d0273a5` on master): `launchctl.launchd_path(rmx)` = the installed rmx's bin dir, then `~/bin`, `~/.local/bin`, MacPorts, Homebrew and the system dirs, existing ones only. Fleet re-rendered: `relaunch-fleet` (8 daemons, each verified), 6 session indexers `install --force`, hub `install --force` (single listener on :7777). All 15 plists carry one PATH; every `--check` is in sync. `tests/test_launchd_path_deterministic.py` (RED before).
- **Status:** fixed (deployed 0.76.2)
- **Tags:** launchd, plist, PATH, drift, deploy
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-091 {#bug-091}

- **Opened:** 2026-10-07
- **Release:** -
- **Symptom:** `tests/test_watch.py::test_run_watcher_picks_up_new_file`: `AssertionError: watcher did not fire` / `where False = wait(timeout=3.0)` in a 101-test targeted run (2026-10-07, `r7-s2-green.log`); the same file passed 3/3 alone (`r7-watch-rerun.log`). RECURRED 2026-10-19 in the plan-3 #r11-amend full suite (`task3.6-r11-green-full.log`, same `watcher did not fire` / `wait(timeout=3.0)`); `tests/test_watch.py` passed 3/3 alone right after (`task3.6-r11-watch-rerun.log`). That range touched no watcher code (cli.py focus summarize only).
- **Files:** `tests/test_watch.py`
- **Root cause:** Timing: the test waits 3 s for a real FSEvents callback, and under a loaded run (live daemons + 100 tests) delivery can exceed that. Not caused by the r7 #s-2 change (it touches no watcher code).
- **Fix:** NOT FIXED. Widen the wait (or poll until a deadline) so it measures delivery, not latency; log here if it recurs.
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: tests/test_watch.py polls to deadline)
- **Tags:** tests, watch, fsevents, flaky
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-092 {#bug-092}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** `env -u PYTHONPATH .venv-eval/bin/python -c 'import lance'` → `ModuleNotFoundError: No module named 'typing_inspection'` (2026-10-07, ch-bsd r7/r8). The dev venv imports lance only because the shell's ambient `PYTHONPATH` lends it `typing_inspection` from `/Library/Frameworks/…` site-packages (the mixed-ABI tree, `reference_mixed_abi_python_tree`).
- **Files:** `.venv-eval/` (dev venv), every lance-using test
- **Root cause:** `.venv-eval` lacks a transitive dependency of pydantic → lance_namespace → lance. Seven lance test files used `importorskip("lance")`, so a clean-env run SKIPPED them silently (ch-bsd r8 #s-4).
- **Fix:** Tests: skip only when `find_spec("lance") is None`; an installed-but-broken lance now fails collection loudly (7 files, this commit). **Env NOT fixed:** the real fix is `.venv-eval/bin/pip install typing-inspection` (PyPI, allowed), awaiting the user's go-ahead per #no-workarounds. **Env FIXED 2026-10-07 (user: "the type-extension install is fine"):** pip itself ran under the ambient PYTHONPATH and saw the borrowed copy, so the install was a no-op until run as `env -u PYTHONPATH .venv-eval/bin/pip install …`. `pip check` in the clean env then named four more borrowed deps, all installed: typing-inspection, annotated-types, distro, jiter, sniffio. Now `No broken requirements found`, and `import lance` works without PYTHONPATH (`bug092-cleanenv.log`).
- **Status:** fixed
- **Tags:** venv, tests, lance, skip, env
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-093 {#bug-093}

- **Opened:** 2026-10-07
- **Release:** 0.76.3
- **Symptom:** 2026-10-07 11:41, 11:48, 12:21: the DEPLOYED (0.76.2) project daemon stopped answering ping and the hub watchdog SIGTERMed it three times; pid 16409 then ran at 110-118% CPU. py-spy (`workflow/review-output/pyspy-wedge5-16409-*`): 599 of 749 busy samples in `backend.execute` ← `upsert_entity` ← `add_concept` ← `add_namespaced_concept` ← `_python_semantic_emit_body` ← `_ingest_python_semantics` ← `_sync_paths` ← the watch `_flush`, re-syncing `src/refmatrix/cli.py` (~14k lines) and `daemon.py` after edits.
- **Files:** `src/refmatrix/ingest.py` (`_ingest_python_semantics`, `_python_semantic_emit_body`), `src/refmatrix/store.py` (`upsert_entity`), the watch flush
- **Root cause:** bug-085's sibling on the DuckDB side: the watcher's semantic pass (`watch_semantic=True`) writes one single-row `INSERT … ON CONFLICT` per docstring keyword concept under `_store_lock`, plus a `facts.log` event each. On a 600 MB catalog that holds the lock for minutes per large-file edit; the watchdog kills the daemon, it restarts, re-syncs, and loops. bug-085's batching (0.76.1) covered the Lance deletes only.
- **Fix:** The watch/sync semantic pass now builds each file's record off the store (`_build_python_semantic_record`, the RecordingStore path full ingest uses) and applies them with `bulk_apply_records` (batched upserts + one deferred link flush). Graph identical to the per-row path (test). Measured on a fresh store, re-syncing the real `cli.py` + `daemon.py`: **61.1 s → 14.9 s** (4.1x); RED: 22 single-row concept upserts for one small file. Still open: yield the writer BETWEEN files (one flush holds `_store_lock` across all its files), and the op-start log line. **Deployed 0.76.3** (master `88705fe` + `aeee560`); the fleet was relaunched and all 8 daemons verified on 0.76.3.
- **Status:** fixed (deployed 0.76.3); between-file yield + op-start log open
- **Tags:** daemon, wedge, watch, semantic, ingest, lock, bug-085-family
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-094 {#bug-094}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** `tests/test_plan2_remedy_r7.py::test_shared_reranker_scores_after_a_short_probe` FAILED at 06711cd: `AssertionError: assert ['info', 'info', 'rerank'] == ['info', 'rerank']`. Found by the r10-remedy family run (2026-10-07); r9's family runs did not include the file.
- **Files:** `src/refmatrix/reranker.py` (`RemoteReranker.score`), `tests/test_plan2_remedy_r7.py`
- **Root cause:** r9 #b-2 (09db9a6) made the budgeted `score` ask a FRESH header, a second worker-bound `info` frame on the hook path after `shared_reranker`'s probe. The test pinned the frame sequence and went red with nobody running it.
- **Fix:** The budgeted header is now the hub's lock-free `nowait` answer (ch-bsd r10 #s-2). The test asserts the sequence probe → nowait header → rerank, and that only the header carries `nowait`.
- **Status:** fixed (r10 remedy, undeployed)
- **Tags:** tests, rerank, hook, unrun-family
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-095 {#bug-095}

- **Opened:** 2026-10-07
- **Release:** ~0.76.1
- **Symptom:** An unbudgeted rerank (the `memory_recall`/`ann_search` shape) in flight across `Daemon._maybe_adopt_shared` respawned the private `WorkerClient` the swap had just closed: one live private model process per such op, untracked, with `worker_kinds()` reporting `shared` (ch-bsd r12 #s-1, `r12-probe-adoption-orphan.log`; present at 9a1b745, before the r11 warm path made it reachable from budgeted ops too).
- **Files:** `src/refmatrix/subproc.py` (`WorkerClient._ensure`, `close`), `src/refmatrix/daemon.py` (`_maybe_adopt_shared`, `_close_workers`)
- **Root cause:** `close()` does not retire a client: `call` and the warm thread both respawn a closed one, and the daemon's adoption/shutdown only closed it.
- **Fix:** `WorkerClient.retire()`: `_ensure` refuses to respawn and `warm_async` is a no-op; adoption and `_close_workers` retire. The op in flight fails with a named `WorkerError ... retired` instead of leaking a process (r13: 0 live processes at HEAD for both shapes).
- **Status:** fixed (r12 remedy 4fb5000, undeployed)
- **Tags:** worker, subproc, adoption, leak, rerank
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-098 {#bug-098}

- **Opened:** 2026-10-08
- **Release:** ~0.77.1
- **Symptom:** After `rmx reingest --force` on the refmatrix store (0.77.0, 2026-10-08 01:09-01:39) `rmx derive status` showed no `ingest`/`semantic` stamp from the run. They were NOT lost: `derive_stamps` holds them in **sessions-refmatrix** (id 68) at 01:23:22, the second the hook's session-card ingest-gmd job (`cea984e3231b`, partition 68) ran. Rows crossed too: 383 doc + 13 code + 221 concept entities of the project tree were written into partition 68 during the run, and partition 68 holds 2,658 code + 401 doc entities overall (project rows in a sessions partition: the race is old). viascope's sessions partition has 40 doc rows (unclassified); other stores clean.
- **Files:** `src/refmatrix/daemon.py` (`_op_ingest_path` and the ingest-gmd job: `with d._st().with_partition(...)` around a cooperative `_yield` that releases `_store_lock`), `src/refmatrix/ingest.py` (`_CommitWindow.boundary`)
- **Root cause:** A WRITER-side partition race, the r9 #b-1 class on writes. Both cooperative daemon ingests bind the ONE shared writer Store's `_partition_id` and keep it bound across `_yield()`, which releases the lock. Job A yields; job B takes the lock, binds its partition, yields while still bound; job A reacquires and writes (and stamps) into B's partition.
- **Fix:** FIXED 0.77.1: both cooperative yields go through `_partition_keeping_yield` (the binding is the lock holder's: recorded before release, restored after reacquire). The sweep for EVERY way the writer's binding can change found three more, the other direction: lock-FREE ops re-binding the writer — `_store_health` (every `ping`, i.e. every hub watchdog tick, looped `with_partition` over all partitions unlocked), `_op_memory_score`, and `_op_memory_recall`'s concept prefilter. All three now read through `_read_with_fallback` (`ping` with `writer_wait_s=0`: the writer only if its lock is free now). Store-internal re-binds (`rebuild_index_from_log`, `merge_verb_alias`) run under the lock; `apply_log_delta` has no caller. Tests: `tests/test_ingest_partition_yield_race.py` (4; RED 30 project rows / re-bound 92x, 81x, 1x). Repair of sessions-refmatrix: see the 0.77.1 summary.
- **Status:** fixed (0.77.1), repaired, confirmed
- **Tags:** partition, race, writer, yield, ingest, data-integrity Repair (2026-10-08 ~17:00, backup `.refmatrix/backups/catalog.read.pre-bug098-repair-20261008-165958.duckdb` + sessions vectors, sha-verified): `rmx -p sessions-refmatrix forget` of 401 doc + 2,658 code + 25,876 concept rows, `clear_tracked_stamps` + `ingest-gmd --as-memory` of all 77 cards -> partition 68 = 77 memory + 18,875 concept, 0 project rows; two stray `ingest`/`semantic` derive stamps remained; 0.77.2 adds `rmx derive unstamp PASS` (daemon op `derive_unstamp`) and they were removed. Confirmed on a throwaway store on 0.77.1: a forced reingest with 80 session-card ingest-gmd progress lines interleaved inside its 3 s window left 0 project rows in the sessions partition, 0 card rows outside it, all ingest stamps on the project partition.
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-101 {#bug-101}

- **Opened:** 2026-10-14
- **Release:** -
- **Symptom:** The test suite WROTE into the live global store: its `facts.log` holds 143,108 events on 1,655 pytest tmp-dir entities (`query/ERROR` 138,342, `query/alpha` 1,456), 2026-09-23 to 2026-10-07 15:12, none tombstoned; the live `~/.refmatrix/query.log` holds 235 fixture `alpha|beta` grep rows (plan-22 spec r1 #b-8, plan-21 spec r1 #s-7; read-only parse of the logs).
- **Files:** `tests/test_grep_dropin_contract.py`, `tests/test_grep_output_shape.py`; the grep learn path to the global daemon
- **Root cause:** Tests run `rmx grep` without isolating `$HOME`/the global root, so the learn spawn reaches the live global daemon. bug-088 recorded only the READ side (live-socket touches).
- **Fix:** Open. Removal of the 1,655 rows is proposed for plan-22 task 22.3's audited apply (pending the user); the isolation fix belongs with bug-088's refuse stage.
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: same sandbox as bug-088)
- **Tags:** tests, isolation, global-store, bug-088, grep-learn
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-105 {#bug-105}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** The bitmap fragment cache is partition-agnostic: `Store._fragments` / `_dirty_fragments` are keyed by linkage only and `with_partition` never swaps them, so fragment bits cross partitions. A tmp-store probe moves bits both ways between two partitions; a census of a tmp COPY of this repo's live read snapshot (ch-bsd plan-23/17 re-review, 2026-10-14) found `sessions-refmatrix mentions` 195,003 of 422,811 bits, `imports` 2,364 of 2,410, `lead` 58,487 of 101,809 and `refmatrix lead` 17,901 of 125,865 belonging to another partition's entities, plus 16 linkages under a `partition_id` with no `partitions` row.
- **Files:** `src/refmatrix/store.py:1055`, `:1911`, `:4092`, `:4156`
- **Root cause:** The bug-098 class on the bitmap side: bug-098's fix (and plan-23's `bind`) rebinds `_partition_id` but not the fragment cache keyed by it.
- **Fix:** Hotfix in the littlebig clone, branch `bug-105-fragment-partition` (NOT merged): 0d05525 cache keyed per (partition_id, partition_name); 20c5ab4 `rmx repair-index --fragments`; 4fb803b ch-bsd r1 remedies; 27b3653 r2 remedies (merge's fragment work under the writer lock, flush not clear; a concept is alive if in `entities` or `concepts`; every counter printed). The repair is a UNION (entity_links ∪ every fragment bit whose entity lives in the partition), not a rebuild from `entity_links` (that would lose fragment-only bits); it drops only dead-entity/dead-concept bits, into a manifest. fc4c8d1/fb285cc r3 remedies; 325d702/104322b r4-r5: LIVE merge fenced (d9ae), job API removed, `remapped` counter, runbook (fleet relaunch, consistent slot backup); Released in 0.78.0 (master 8ea8f03, pushed); fleet relaunched; live repair applied 2026-10-14 19:09 to refmatrix (670,447 moved, 506,044 dead, 723 dead-concept), cliquedb (10,398 / 131,289 / 41,856), cliquet (1,956 moved), viascope (580,018 / 162,188 / 79,275); global, thiquet, atldb, orderly were clean; slot backups in each store's backups/pre-bug105-repair-20261014/, manifests beside them; re-dry-run clean except bug-111. 23.1 adopts the contract with AC-3d. Live repair waits on a clean audit and the user's go, per-store slot backup first.
- **Status:** fixed
- **Tags:** fragments, bitmap, partition, bug-098, store, plan-23
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-108 {#bug-108}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** `tests/test_save_state_embeds_memories.py::test_no_memory_row_is_left_without_a_vector` (and two siblings) fail about 1 run in 5: `_duckdb.TransactionException: TransactionContext Error: Failed to commit: Could not set lock on file "…/proj/.refmatrix/catalog.A.duckdb.wal": Conflicting lock is held in …/Python (PID …)`
- **Files:** `tests/test_save_state_embeds_memories.py`
- **Root cause:** **bug-110 seen from the test side** (ch-bsd bug-110 r1 #b-1): three tests opened `Store(root)` on the LIVE writer slot under the fixture's daemon. That open succeeded only because the daemon's snapshot copy had already dropped its DuckDB lock; the two writers then collided on the WAL lock about 1 run in 5 (outside pytest the same race committed twice and the daemon hit `Failure while replaying WAL file`).
- **Fix:** 0.78.1: with the lock held the open is refused every run, so the tests force a snapshot and read it from a child process, as a CLI read does (7954a97); 10/10 runs green
- **Status:** fixed
- **Tags:** tests, duckdb, lock, wal, flaky, bug-110
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-109 {#bug-109}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** MCP `rmx_focus_note` / `rmx_save_state` / `rmx_task` / `rmx_change_subject` write into the WRONG STM session: the `rmx mcp` server is spawned once per Claude process, so its `CLAUDE_CODE_SESSION_ID` is frozen at spawn (after `/clear` it names the old session), and `verbs.resolve_session` fell through to the newest ring on disk, another session's whenever two run
- **Files:** `src/refmatrix/verbs.py`, `stm.py`, `mcp.py`, `cli.py` (`focus hook`, `focus promote-edges`)
- **Root cause:** No session source in the long-lived server; the newest-ring fallback is a guess and was silent
- **Fix:** Littlebig clone `/Volumes/littlebig/refmatrix-bug109`, branch `bug-109-mcp-session` (NOT merged): 06ecd0f per-Claude-process pointer `stm/by-pid/<pid>.json` written by the input hook, read by the server via `os.getppid()`; 54e13c6 conftest checkout guard (d9w); 320dc82 ch-bsd r1 remedies (failures recorded in `stm/by-pid/_errors.jsonl`, `session_source` on write verbs, ancestor-checked `$CLAUDE_PID`, CLI-resolved `promote-edges`). Released in 0.78.0 after ch-bsd r1-r4 (merge gate held at r4); this checkout's MCP server reconnected on it; the IntelliJ-hosted session's server was killed so it respawns on the new code. Reads `composite.py`/`helix.py` and SessionStart pointer stay with 19.0 R5 (d9s). Deploy, then `/mcp` reconnect.
- **Status:** fixed
- **Tags:** mcp, stm, session, silent-fallback, d9s
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-110 {#bug-110}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** A second process opened a LIVE daemon's active catalog slot and committed a write (ch-bsd bug-105 r5 #s5-3, probe q2b on a throwaway daemon): DuckDB's "Conflicting lock" did not stop it
- **Files:** `src/refmatrix/daemon.py` (`_snapshot_catalog`, the rotation survivor clone)
- **Root cause:** POSIX `fcntl` record locks belong to the (process, file) pair and drop on ANY close of ANY descriptor for that file in the process; the snapshot's in-process `shutil.copy2` of the writer slot closed one, so after the first snapshot (during boot) the daemon held no lock. Measured: an in-process `open().close()` drops it; stat, a second in-process `duckdb.connect`, ATTACH and a child `cp` do not
- **Fix:** 0.78.1: `_copy_out_of_process` runs `/bin/cp -p` in a child (60893d3, r1 7954a97); dead `_rebuild_slot_from` deleted; survivor clone closes in a `finally`; failure paths tested (a partial copy is never installed). e2e: second writer REFUSED after every op of a 40-op sweep (ch-bsd r1). A running daemon regains the lock only on restart
- **Status:** fixed
- **Tags:** duckdb, lock, daemon, snapshot, second-writer, posix-locks
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-111 {#bug-111}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** Six seconds after the bug-105 repair on cliquedb, a re-dry-run found 1 new dead-concept bit: `part-of`, entity 724972 (`architecture-readme`, kind concept) -> concept 2791209, an id in neither `entities` nor `concepts` (max entity id 3,454,135)
- **Files:** `src/refmatrix/store.py` (`repair_fragments`, `purge_entity`, `_bulk_purge_ids`), `src/refmatrix/ingest_gmd.py` (as-memory doc drop)
- **Root cause:** NOT a writer on stale state: the REPAIR wrote it. Its `entity_links` half checked only that the entity was alive, its fragment half also the concept, so an orphan `entity_links` row (concept deleted long ago by a path bypassing `purge_entity`) came back as a bit on every apply and every dry run re-flagged it (a fixed point; manifests 19:09:55 and 19:30:30 byte-identical). Same class one layer down: both purge paths cleared bits only in the current binding's fragments while `entity_links` is global; `ingest_gmd_paths(as_memory=True)` dropped a doc entity with a raw `DELETE`
- **Fix:** 0.78.1 (176a0cd, 0f268f5, ab088f4): the links half has the concept-liveness gate (`links_dead_concept`, `links_dead_entity` counters printed at 3 sites); `Store._clear_purged_bits` clears every partition for both purge paths; the doc drop goes through `purge_entity`, by name AND path, failures counted in `doc_drop_failed` (carried to the bridge result). The 5,298 + 8 orphan rows on cliquedb stay until plan 22's `dangling-link` class (d9an). Live: one applied `rmx repair-index --fragments` on cliquedb drops the bit
- **Status:** fixed
- **Tags:** fragments, part-of, repair, purge, partition, cliquedb
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-112 {#bug-112}

- **Opened:** 2026-10-14
- **Release:** ~0.78.2
- **Symptom:** A reader INSIDE a process saw an OLD `catalog.read.duckdb` after a forced snapshot: `Store(root, read_only=True)` returned `vectors_updated_at = NULL` for rows a fresh subprocess read as stamped (bug-110 r1 test remedy, 2026-10-14)
- **Files:** `src/refmatrix/search.py` (`_REPLICA_CACHE` / `cached_replica`), `src/refmatrix/verbs.py:246` (`memory_partition`), any second in-process opener of the snapshot
- **Root cause:** MEASURED (DuckDB 1.5.2, `workflow/review-output/bug112-measure.log`): Python `duckdb.connect(path)` goes through a process-wide instance cache, so while ANY connection to a path is open in the process a new connect returns THAT database even after `os.replace` put a new inode at the path. Read side: a second read-only connect read the old value (the bug-110 r1 symptom). Write side (ch-bsd 18.1 r1 B-1): two writers, close one, replace, reopen, INSERT + CHECKPOINT -> the reopen served the OLD database and the row never reached the new file (a child process read the file without it). A read-write ATTACH, or a connect beside a read-only ATTACH of the old inode, fails `Unique file handle conflict`; only closing every holder of the old inode frees the path. `ATTACH ... (READ_ONLY)` from `:memory:` is not cached
- **Fix:** ONE opener, `backend.open_duckdb(path, read_only=)`, for every file-backed open in `src/`, and ONE `backend.attach_file` for every file ATTACH (mirror, merge, audit, sqlite migration/view); AST tests refuse a second site of either. Read-only: ONE private `:memory:` instance per (realpath, inode) ATTACHes the file and hands out `USE`d cursors, so a replace means a new instance on the new file (no staleness) while readers of one file share a buffer pool (ch-bsd r1 s-1, 8 concurrent readers of the 828 MB snapshot on 1.5.3: r1 instance-per-open +732 MB / +120 threads, now +5 MB / +0, as before the fix; `s1-measure.log`); the instance closes with its last cursor. Write: every registered holder of a REPLACED inode is interrupted, then closed (warning on `refmatrix.backend`, routed to rmxd.log by the daemon); the inode is checked before and after connecting (retry on a move); a path DuckDB still refuses (unregistered holder, 1.5.2 deferred close) or a holder that cannot be closed raises `StaleDuckDBInstanceError` (a `duckdb.ConnectionException`). ch-bsd r2 s-r2-1: closing a stale instance while its cursors executed segfaulted duckdb 1.5.2 (3/3); each read handle now counts statements in flight, `shut` stops new statements, interrupts, waits up to 1 s for the count to drain and only then closes (or the last statement closes it); an 8-reader + replacer stress child exits 0 on 1.5.2 and 1.5.3 (3x30 s each, ~119k reads, 0 stale reads, 0 INTERNAL; `r2-stress-both.log`). Tests: `tests/test_bug112_duckdb_reopen.py` (21, incl. the 18.1 B-1 swap case and a mid-statement stale reader, green on 1.5.2 and 1.5.3)
- **Status:** fixed (0.79.0)
- **Tags:** duckdb, snapshot, stale-read, instance-cache, replica-cache
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-113 {#bug-113}

- **Opened:** 2026-10-14
- **Release:** ~0.78.2
- **Symptom:** `rmx replica merge --dry-run` fails `table entities has 13 columns but 14 values were supplied`, its reopen fails `Unique file handle conflict`, and a second process can then open the live `catalog.A.duckdb` until a later tick reconnects (ch-bsd bug-110 r1 #s-1; identical at 0.78.0 and the fix)
- **Files:** `src/refmatrix/replica_merge.py` (`merge_slots`), `src/refmatrix/daemon.py` (`_op_replica_merge`)
- **Root cause:** Three defects. (1) Schema lag: `duckdb_catalog.init_catalog` built `entities` without `vectors_partition`, which only the Store ALTERed in on open, so `INSERT INTO entities SELECT ae.*` from a Store-built slot failed; the newer-wins `UPDATE entities SET ...` was hand-listed and also dropped it. (2) `_op_replica_merge` never passed `dry_run` to `merge_slots`. (3) On error `merge_slots` left its target connection (slots ATTACHed) and probe connections open; while the op's `except ... as exc` kept that frame alive the writer reopen failed `Unique file handle conflict` (measured, `bug113-measure.log`) and the op returned with the writer closed and unlocked. ch-bsd r1 (462bd0b) found three more exits: `_writer_lost` raced the graceful shutdown, which exits 0 (launchd's SuccessfulExit=0 does not respawn); the swap-failure exit returned with the writer force-closed; and the newer-wins SET named columns a stale source slot lacks (the global store's 2026-06-20 B has no `vectors_partition`)
- **Fix:** (1) `duckdb_catalog.ENTITY_COLUMN_UPGRADES` + `upgrade_catalog()` run inside `init_catalog`: one schema for the Store, the merge target and the sqlite migration (parity test). (2) Rows copied `INSERT ... BY NAME`; every newer-wins SET list is generated from both catalogs (`col = NULL` where the winning source predates the column); the loser-redirect memory_content inserts too. (3) `dry_run` passed. (4) `merge_slots`/`audit_slots` close every connection on every path and delete a half-built target. (5) Every op exit, the swap failure included, reopens the writer through `_reopen_writer_after_merge`, which delegates to THE reopen `Daemon._reopen_writer()` (asserts `_store_lock`, opens via `open_duckdb`, installs through `_install_writer_store`) and, on failure, THE writer-lost exit `Daemon._writer_lost(reason)`: one log line, then `os._exit(2)` immediately under `_store_lock` (decision d9bw(d); plan-18.3 uses the same exit; the op's reply is lost). A swap that installed A removes the partial B and makes A the writer. Fleet copies (global snapshot + its stale B; refmatrix snapshot + its stale A) now merge both ways on 1.5.2 and 1.5.3 (`r1-remedy-fleet-merge-*.log`). r2: a `copy2` swap failure re-clones B right after the reopen through the one `_repair_missing_slot_locked` the startup repair also uses (a failed re-clone names the restart). Tests: `tests/test_bug113_replica_merge_recovery.py` (28, incl. a real `serve_forever` child that must exit 2)
- **Status:** fixed (0.79.0)
- **Tags:** replica, merge, schema, lock, dry-run
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-114 {#bug-114}

- **Opened:** 2026-10-14
- **Release:** ~0.78.0
- **Symptom:** `tests/test_gmd_body_anchors.py::test_cited_impression_anchors_resolve_in_the_graph[imp-getsource-mid-run-edit]` failed on master: the anchor was absent from `workflow/bullshit/IMPRESSIONS.md`
- **Files:** `workflow/bullshit/IMPRESSIONS.md`
- **Root cause:** A ch-bsd consolidation (8645ef6, r12, 2026-10-07) folded the bullet that carried `{#imp-getsource-mid-run-edit}` into a summary line without moving the anchor to the "Former anchors, restored" list, while `2026-09-16-1700-bug-041-042-043-post-deploy-00d0ded.md` still cites it
- **Fix:** 0.78.1: anchor restored in the former-anchors list; `test_gmd_body_anchors.py` 11/11
- **Status:** fixed
- **Tags:** gmd, anchors, impressions, consolidation
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-115 {#bug-115}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** The hub watchdog restarted a BUSY refmatrix daemon: `graceful stop ... skipped: not answering ping (SIGTERM sent now)` at 2026-10-15 00:13:18 (pool drain: `3 of 20 workers still running (in flight: stats, stats, stats)`); a second 52 s heartbeat stall at 00:16:52-00:17:44 recovered on its own
- **Files:** `src/refmatrix/daemon.py` (`Daemon._handle`, `_start_heartbeat`)
- **Root cause:** Liveness rode the work pool. `ping` is in `CLI_OPS`, so it queued FIFO on the 4-worker cli pool behind multi-second reads (`scan-prompt` p95 18.6 s, `memory recall` p50 1.5 s, seven agents' hooks); the heartbeat is a no-op submitted to the same pool, so a queue deeper than 60 s read as a wedge. 16 cli ops take `_store_lock`, so one long write (two concurrent post-commit `sync --since HEAD~1`, 80 s and 110 s, ch-bsd 23/17 r7) parks every worker.
- **Fix:** `ping` is answered on the dispatcher thread; every cli-pool completion touches the heartbeat (a deadlocked pool still never beats). The read stall itself (writers holding `_store_lock` for minutes) is NOT fixed here: 23.3 (sync yields between files) and 23.1 bound it.
- **Status:** fixed (0.78.2)
- **Tags:** daemon, liveness, watchdog, heartbeat, pool
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-116 {#bug-116}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** Hooks overran their own `--timeout`: `scan-prompt --timeout 5` p95 18.6 s; `focus summarize --promote --timeout 5` exited 1 at 5.03 s on 7 of 11 Stops (2026-10-15 cli.log)
- **Files:** `src/refmatrix/daemon.py` (`call`, `Daemon._handle`), `src/refmatrix/search_hooks.py` (teach hook)
- **Root cause:** `daemon.call` retried a socket timeout AFTER the request was sent, re-sending work the daemon already had (3 copies, 3x the wait); the daemon then ran queued reads whose callers had gone. Separately the Grep-tool teach hook spawned `rmx grep` with learning off. The summarize timeouts are the write waiting on `_store_lock` under that load, reported loudly; the daemon still completes the write.
- **Fix:** `call` sends `deadline_s` and retries only before the request is sent; the dispatcher refuses a queued READ past its deadline (`DeadlineExceeded`, counted, logged at most once a minute); writes are never dropped. Teach hook honours `learn.off` / `RMX_LEARN`.
- **Status:** fixed (0.78.2)
- **Tags:** daemon, client, timeout, retry, hooks, load
- **Prior:** -
- **Seen:** 1 · family budget-latency · guard -

### bug-117 {#bug-117}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** A rebuild from `facts.log` drops every `link` / `evidence` row whose concept is a doc or memory node (all 14,745 cliquedb dead-concept evidence rows are `rel:` edges of that shape): the rebuilt catalog lacks rows the live store holds (ch-bsd plan-16/22 r7 `#code-facts`, 2026-10-15)
- **Files:** `src/refmatrix/store.py` (`rebuild_index_from_log`, concept resolution ~`:8090` / `:7841`)
- **Root cause:** Replay resolves an event's concept `c` only as an entity of kind `concept`; a `rel:` edge whose target is a doc anchor or a memory row names a non-concept entity, which the lookup never finds, so the row is skipped. Pre-existing; found while specifying 22.2's replay-order rule (d9av).
- **Fix:** `edge_records.py` is the ONE edge-record format (`linkage`, `c_kind`, `c`, `e_kind`, `e`, ...): every store writer, the compaction dump and the ingest recorder (which spelled edges `src`/`dst` and dropped `span_end`) build through it, so every new edge event names its concept kind. Both replay paths resolve the concept by (kind, name); a legacy event (no `c_kind`) resolves to a `concept` of that name, else a name held by ONE kind, else is COUNTED (`links_unresolved` / `evidence_unresolved`, never guessed); dead-endpoint skips are counted too. On the live refmatrix log a rebuild would have dropped 3,054 links + 736 evidence rows; all resolve now, 0 ambiguous.
- **Status:** fixed (0.78.3)
- **Tags:** rebuild, facts-log, replay, rel, evidence
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-118 {#bug-118}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** The cat-herder BLOCKING hooks never block: the generated PreToolUse command is `[ -x "$CLAUDE_PROJECT_DIR/.claude/hooks/enforce-test-to-file.sh" ] && "…/enforce-test-to-file.sh" || true` (same for `enforce-rmx-grep.sh`), so the script's `exit 2` is followed by `|| true` and the hook exits 0 (ch-bsd plan-16/22 r8, 2026-10-15; read from `.claude/settings.json:149`). CLAUDE.md relies on `enforce-test-to-file` blocking inline test runs.
- **Files:** `src/refmatrix/hooks.py` (`_add_enforce_entries` :380-395)
- **Root cause:** A presence guard written as `A && B || true` swallows B's non-zero exit; the generator used it for every optional project script. `adr-gate.sh` always exits 0, so only the two enforce hooks lose behaviour.
- **Fix:** ONE helper `hooks._optional_project_hook(script)` renders `if [ -x P ]; then P; fi` (exit = P's status when present, 0 when absent; no stderr redirect); the enforce pair and `adr-gate.sh` route through it; an AST test refuses a second `$CLAUDE_PROJECT_DIR/.claude/hooks` literal outside it. `.claude/settings.json` regenerated (3 commands). Tests: `tests/test_bug118_optional_hook_exit.py` runs the generated command under bash with a stub exiting 2 and requires 2. Consequence (ch-bsd r1 s-4, no behaviour change): `enforce-rmx-grep.sh` now genuinely BLOCKS (exit 2) a bare corpus grep (`grep -rn X src`, `grep X src/…`) and so preempts the global grep-rewrite-guard in this repo; piped grep and /tmp paths pass. 0611d2f (the `learn.off` stand-down) is cherry-picked onto this branch as 30579e0, so master gets it with the merge; a test runs the generated command + the script with a decoy `~/.refmatrix/learn.off` in a tmp HOME (exit 0) and without it (exit 2). plan-16 task 16.3 retires the redirect (d9bj)
- **Status:** fixed (0.79.0)
- **Tags:** hooks, generator, blocking, cat-herder, silent-failure
- **Prior:** -
- **Seen:** 1 · family silent-failure · guard -

### bug-122 {#bug-122}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** `tests/test_grep_output_shape.py` (7 tests) failed `no refmatrix at <HOME>/.refmatrix` under an isolated HOME; with the real HOME they ran `rmx grep` against the LIVE global store (ch-bsd r1 m-1, 2026-10-15; identical at b381b6d)
- **Files:** `tests/test_grep_output_shape.py`
- **Root cause:** `tmp_path` sits under no store, so `cli._root()` falls back to `~/.refmatrix`
- **Fix:** An autouse fixture gives every test its own initialised tmp store (`REFMATRIX_ROOT`) and tmp HOME/RMX_HOME
- **Status:** fixed (0.79.0)
- **Tags:** tests, isolation, live-store, home
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-125 {#bug-125}

- **Opened:** 2026-10-15
- **Release:** -
- **Symptom:** `cli._root_from_projects_slug` compares a RESOLVED cwd against an UNRESOLVED `Path.home()`, so on a host where HOME has a symlink component (macOS `/var` -> `/private/var`, sandboxed homes) the `~/.claude/projects/<slug>/` detection misses (23.0 implementer, 2026-10-15)
- **Files:** `src/refmatrix/cli.py` (`_root_from_projects_slug`)
- **Root cause:** Mixed resolved/unresolved path comparison.
- **Fix:** Planned: resolve both sides (one helper); a test with a symlinked HOME.
- **Status:** withdrawn: never reproduced; reopen if a host or slot whose HOME resolves through a symlink misses a `~/.claude/projects/<slug>/` root (L577, 6b-withdraw-pass)
- **Tags:** cli, paths, symlink, 23.0
- **Prior:** -
- **Seen:** 1 · family generated-config · guard -

### bug-126 {#bug-126}

- **Opened:** 2026-10-15
- **Release:** 0.80.0
- **Symptom:** The 23.0 sandbox's own cleanup tripped its deny rule: `shutil.rmtree` uses fd-relative `os.open(dir_fd=)` whose audited path is the bare entry name, which the deny check resolved against the cwd (23.0 implementer, 2026-10-15)
- **Files:** `tests/sandbox_site/rmx_sandbox.py` (`violation`)
- **Root cause:** A relative path from a `dir_fd` call is not relative to cwd.
- **Fix:** Fixed in 23.0 (`7ba1dd4`): fd-relative opens are exempt from the path check (they can only reach an fd already opened, which itself was checked).
- **Status:** fixed (pending merge)
- **Tags:** tests, sandbox, 23.0
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-127 {#bug-127}

- **Opened:** 2026-10-15
- **Release:** 0.85.0
- **Symptom:** `tests/test_brief_real_daemon.py` fails with DuckDB `Could not set lock` (same error at the 23ad703 baseline); in a clone it only SKIPS because it needs `<repo>/.venv-eval` (23.0 ch-bsd r1 S4, 2026-10-15)
- **Files:** `tests/test_brief_real_daemon.py`
- **Root cause:** A real-daemon test contends for the catalog lock with another opener; not root-caused.
- **Fix:** Open: reproduce in the main tree after 23.0 merges; find the second opener.
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open
- **Tags:** tests, duckdb-lock, real-daemon
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-128 {#bug-128}

- **Opened:** 2026-10-15
- **Release:** ~0.78.2
- **Symptom:** `merge_slots(snapshot, stale A)` on refmatrix copies failed `ConstraintException: Duplicate key "name: part-of"` in both directions (ch-bsd r1 s-3, 2026-10-15; pre-existing at b381b6d; filed as bug-123 on `bugs-112-113-118`, renumbered bug-128 at the 0.79.0 merge because wave0 had already filed bug-123) — `rmx replica merge` could not recover the frozen inactive slots it exists for
- **Files:** `src/refmatrix/replica_merge.py` (step 3)
- **Root cause:** linkage_types were merged by id (`WHERE id NOT IN`), but `name` is UNIQUE and two slots that added linkages in a different order hold one name under different ids; partitions have the same shape
- **Fix:** `_merge_linkage_types`: A's rows as they are, each B row maps to A's id for the same name, else keeps a free id, else gets a fresh one; `remap_lk_b` carries B's ids into entity_links, linkage_evidence and `inverse_of`; the linkage sequence gets headroom. Partition identity clashes (a name under two ids, an id under two names) come from one `_partition_clashes`: `merge_slots` refuses with `MergeRefused` before anything is written (partition ids reach every table); `audit_slots` and `audit_via_writer` report them as `partition_collisions` drift (ch-bsd r2 m-r2-1). Real merges of the fleet copies: 0 duplicate names, 0 orphan link/evidence rows. Tests in `tests/test_bug113_replica_merge_recovery.py`
- **Status:** fixed (0.79.0)
- **Tags:** replica, merge, linkage, partition, recovery
- **Prior:** -
- **Seen:** 1 · family graph-consistency · guard -

### bug-129 {#bug-129}

- **Opened:** 2026-10-16
- **Release:** ~0.79.0
- **Symptom:** The live hub (launchd pid 4191, :7777) ran with NO `~/.refmatrix/hub.pid`; `hub_pid()` returned None and `stop_hub`'s SIGTERM leg was blind to it (23.0 ch-bsd r2, 2026-10-15)
- **Files:** `src/refmatrix/hub.py`, `src/refmatrix/ui/server.py`, `src/refmatrix/bus.py`, `src/refmatrix/daemon.py`, `tests/test_hub.py`
- **Root cause:** **Measured (ch-bsd bug-129 r1):** `tests/test_hub.py`'s two `stop_hub` tests ran with no `RMX_HOME` and released the LIVE pid file; a pytest session ran after 4191 started. The restart race first blamed did not happen (cli.log: the 01:58 `rmx hub stop` ended 4 s before 4191 existed). Five review rounds then found the same symptom reachable by design: unconditional unlinks in `stop_hub`/`Hub.shutdown`; a second hub (rmx ui, detached start, inside the live hub's startup window) claiming the file then releasing it; a daemon forked (no exec) from inside the hub inheriting hub.lock and uvicorn's listening socket, so no later hub could start.
- **Fix:** The two tests on `short_home` (0.79.1's 23.0 sandbox isolates `RMX_HOME` suite-wide). One owner for hub.pid (`_claim_pid_file` tmp+rename; `_release_pid_file` only while it names our pid, a declined release logged), guarded across `src/refmatrix/`. `Hub.run` takes a lifetime flock on `hub.lock` before claiming anything, then the port preflight (only with the `[ui]` extra). Forked children close their lock copy (`os.register_at_fork`); `_drop_hub_lock` unlocks then closes. The UI's daemon start and the bus's refinement accept exec (`spawn_daemon_subprocess`), asserted by behaviour with `os.fork` refusing; a launcher that exits non-zero fails fast with its stderr; both UI handlers run in the threadpool, and the launcher is handed the caller's whole readiness window so a slow boot is not reported as a failure. `stop_hub` waits (15 s) for the old hub's pid to exit. **Known MEH, open:** a stale hub.pid naming a reused unrelated pid makes `stop_hub` wait the full 15 s and return False (no wrong signal is sent) — ch-bsd r4 m1-r4; its fix is to stop waiting once that pid is shown not to be a hub. Supersedes the `wave0-spec-reviews` row filed for this symptom as `bug-128` (that id belongs to the `merge_slots` row here; renumbered at the merge to master).
- **Status:** fixed (pending merge to master as 0.79.0; one MEH open)
- **Tags:** hub, pidfile, flock, fork, test-isolation
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-130 {#bug-130}

- **Opened:** 2026-10-16
- **Release:** -
- **Symptom:** `tests/test_catalog_measure.py::test_rewrite_bytes_is_the_median_of_the_runs` failed `KeyError: 'rewrite_bytes_all'` in the 0.79.0 full run (`measured 0/1 stores; failed=1; verdict: INCOMPLETE`), passed 3/3 alone (rel079 clone, 2026-10-16, `RMX_HOME` under /tmp)
- **Files:** `eval/catalog_maint/measure_catalogs.py`, `tests/test_catalog_measure.py`
- **Root cause:** Not measured: the store's rewrite failed under full-suite load and the test indexes a key only a measured store carries.
- **Fix:** Open: capture the failed store's error in the test output; assert on `failed` before indexing.
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: test_catalog_measure.py:336; load cause bug-270)
- **Tags:** eval, catalog, flaky, test Seen 2 (2026-11-14): green-216 full run at bug-241 `b1bc9d1` (refmatrix-bug241 clone), same `KeyError: 'rewrite_bytes_all'`; passes alone 30/30 at b1bc9d1 and at base `78c0c11`, so load-dependent.
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-131 {#bug-131}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** AC-8b `scan_prompt` legs (3 tests in `tests/test_task21_1_emitters.py`) failed "AC-8b: no \`scan_prompt\` recall event was appended to recall-events.jsonl (R8/R11 emitter missing); new lines: []" against a GREEN emitter (task 21.1, 2026-10-16)
- **Files:** `tests/test_task21_1_emitters.py` (`B8_PROMPT`, the ambient prompt)
- **Root cause:** Test defect: the prompts (`please extend alpha_topic_a with omicron_prompt_ref`, `<task-notification>agent alpha_topic_a finished</task-notification>`) named no term of the AC-8 corpus, so scan-prompt matched nothing and correctly emitted nothing; the legs asserted on an event that could not exist.
- **Fix:** Both prompts carry the corpus term `zorbulate` (written into every AC-8 doc and module by `_corpus`); the AC-8b pre-check still passes. Mutation (`workflow/review-output/fix-ac8b-mutation.log`): with the `emit_call(channel="scan_prompt")` call removed from `cli.py` the 3 legs FAIL (no event); restored, they pass.
- **Status:** fixed (43f1d0c)
- **Tags:** tests, task-21.1, scan-prompt, vacuous-fixture
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-132 {#bug-132}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** Six AC-4 tests in `tests/test_mcp_session_pointer.py` raised `UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte` in file order, passed alone (task 21.1 GREEN full run, 2026-10-16)
- **Files:** `tests/test_mcp_session_pointer.py` (`test_every_corrupt_sink_line_is_counted_never_raised[\\xff…]`, `_no_pointer_for_this_process`), `tests/conftest.py`
- **Root cause:** 21.1 D3 made the pointer dir and its `_errors.jsonl` USER-level (`<RMX_HOME>/by-pid/`), one dir for the whole sandbox session; the corrupt-sink test wrote non-UTF-8 bytes there and the file's fixture cleaned only the `getpid()`/`getppid()` pointer files, so the next AC-4 readers decoded the leftover bytes.
- **Fix:** Converged, not patched per test: a suite-wide autouse fixture `_fresh_pointer_dir` in `tests/conftest.py` removes `<sandbox RMX_HOME>/by-pid/` before and after every test (session-start state; children resolve the same dir); the per-file pid unlink is retired. Control run with the fixture reverted reproduces the 6 failures.
- **Status:** fixed (43f1d0c)
- **Tags:** tests, isolation, pointer-dir, task-21.1, user-level-state
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-133 {#bug-133}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** `tests/test_phase8_mcp_sched.py::test_mcp_focus_tool` failed `assert False` (`any(n["name"] == "alpha" ...)`) only in combined/full runs (task 21.1 GREEN full run, 2026-10-16)
- **Files:** `tests/conftest.py`
- **Root cause:** The pointer-dir leak of bug-132, second symptom: an earlier in-process input-hook test wrote a session pointer for the runner's REAL Claude pid into the shared user-level `by-pid/`; the focus read then resolved that pointer's session instead of the test's ring.
- **Fix:** Same fixture as bug-132 (`_fresh_pointer_dir`): every test starts with no pointer dir. Verified in the full run (`workflow/review-output/task21.1-tests-fixed-full.log`: passes). The reset also UNMASKED three `tests/test_save_state_embeds_memories.py` tests (`SessionUnresolved` on save-state, a D2 write) that had passed only through the same leaked pointer and failed alone at d3ec62d; their `quiet` fixture now sets `RMX_SESSION` (5e58139).
- **Status:** fixed (43f1d0c, 5e58139)
- **Tags:** tests, isolation, pointer-dir, task-21.1
- **Prior:** -
- **Seen:** 1 · family test-isolation · guard -

### bug-134 {#bug-134}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** `ERROR at teardown of test_ac4b_xiii_text_key_envelope_on_the_recall_path`: `AssertionError: a LIVE log moved during the test (inode, size): {'/Users/tholley/claude_tools/refmatrix/.refmatrix/query.log': ((320528161, 2575604), (320528161, 2575983))}` (task21.1-r1-tests-final-full.log, 2026-10-19)
- **Files:** `tests/task21_1_support.py` (`live_snapshot` / `assert_live_logs_unchanged`, autouse teardown in the task-21.1 test files)
- **Root cause:** The guard compared only `(st_ino, st_size)` of the live logs; the main dev tree's `query.log` is appended by every hook of whichever Claude session works there, so the +379 B was a concurrent live `scan-prompt` hook row (deploy build, no `session`/`query_id` fields), not the test (ch-bsd r2 #s2).
- **Fix:** The guard attributes what moved, converged with 23.0: the PER-TEST guard (`assert_live_logs_unchanged`) only STATS a live log -- fails on an inode change or a shrink, and records growth (path, inode, start, end, nodeid, markers: sandbox paths + tokens minted via `h.mark_token`) to the sandbox growth ledger (`workflow/review-output/live-log-growth.jsonl`, `rmx_sandbox.record_growth`); the end-of-run 23.0 content check (`rmx_sandbox.check_logs` -> `growth_leaks`, run by `scripts/sandbox-proof.sh`, outside any sandboxed process) reads each recorded range ONCE and fails on a complete row carrying a recorded marker; unrelated live rows and a partial trailing line are ignored. Second symptom fixed on the way: the 3e399f0 guard OPENED the live main-tree `query.log` to read the appended bytes and the 23.0 audit hook refused it (`rmx_sandbox.SandboxViolation: open on live target .../.refmatrix/query.log` at teardown of `test_r2_closed_pipe_reports_the_broken_pipe_once_never_from_telemetry`). `tests/test_task21_1_live_guard.py`: stat-only (mode-000 stand-in), rotation, truncation, planted leaks caught and unrelated rows ignored by the checker. Fix shas 3e399f0 (attribution), ef83617 (stat-only + ledger).
- **Status:** fixed
- **Tags:** test-isolation, task-21.1, task-23.0, live-log-guard
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-135 {#bug-135}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** `rmx memory add z1 -c b` on a store with NO daemon and NO `catalog.read.duckdb` exits 1: `StaleDuckDBInstanceError: …/catalog.duckdb: another connection in this process still holds this path … Binder Error: Unique file handle conflict: Cannot attach "catalog" … is already attached by database "rmx_ro"` (ch-bsd plan-3 r9 #s-4, reproduced at c287f67 and 1acadd2; the seven 3.4-routed writes succeed in-process on the same store)
- **Files:** `src/refmatrix/cli.py` `memory_add` (:11377-11385 bootstrap promise, plan-3 r2 #b-2)
- **Root cause:** **MEASURED 2026-10-19 (task 3.6 #5, `workflow/review-output/bug135-measure.log`):** two read-only openers run before the in-process write, and only ONE leaks. With no `catalog.read.duckdb` and no `read_only.duckdb`, `Store(read_only=True)` resolves `db_path` to the WRITER's primary `catalog.duckdb` (store.py snapshot-tier fallback). (1) `cli._legacy_memory_partition_exists` → `_reader_store()` opens it read-only and CLOSES it — isolated, a write afterwards succeeds. (2) `verbs.memory_partition`'s replica-first probe → `search.cached_replica(root)` opens the same primary file read-only (the `rmx_ro` attach of `backend._ROInstance`) and CACHES it process-wide in `search._REPLICA_CACHE` — isolated, the next in-process write fails with exactly the reported error; popping and closing that cache entry makes the write succeed. Cause = `cached_replica` caching the writer's primary file as if it were a replica. The r9 hypothesis was right about the attach and silent about which opener; the seven 3.4 writes pass `partition=` explicitly, so they never reach `memory_partition`'s probe
- **Fix:** task 3.6 #5: `search.cached_replica` refuses (FileNotFoundError, "no replica catalog") when the read-only Store resolves to the primary catalog — a process-lifetime cache never holds the writer's file; `memory_partition` then falls to its documented bootstrap branch (no daemon → project partition); RED `tests/test_task3_6_r9_remedy.py::test_memory_add_bootstraps_a_store_with_no_daemon_and_no_replica` — **Closure (r10 #m-1):** this fix moved the no-daemon legacy-partition check (it had ridden on `cached_replica`'s cached attach); task 3.6 #r10-amend S1 restores it as `verbs.legacy_memory_partition_exists`, a closed-after, never-cached read-only probe shared by `verbs.memory_partition` and the CLI default. The enabler (`Store(read_only=True)` resolving to the writer's file) is bug-136, owned by task 23.5
- **Status:** fixed (1919764; detector restored by the #r10-amend commit)
- **Tags:** memory, bootstrap, duckdb, plan-3
- **Prior:** -
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-137 {#bug-137}

- **Opened:** 2026-10-19
- **Release:** ~0.80.0
- **Symptom:** `tests/test_task3_6_r9_remedy.py::test_no_site_words_a_daemon_transport_error_itself` failed at the 0.80.1 release merge: `AssertionError: these handlers word a store-daemon transport error themselves; route them through verbs.classify_transport_error: cli.py:7902`
- **Files:** `src/refmatrix/cli.py` `_expired_reads`; `src/refmatrix/telemetry.py` `classify_outcome` (docstring)
- **Root cause:** Cross-branch integration: task 21.1 (d3ec62d, R7) added `_expired_reads`, whose `(OSError, ValueError)` handler around the `stats` dial wrote "daemon did not answer: <type>: <e>" itself (a refused socket included); plan-3's transport guard (task 3.6) forbids that shape, but plan-3's branch base d4bf001 predates 21.1, so neither branch alone could fail. The 21.1 telemetry docstring also still described the pre-plan-3 `_call` that wrapped every transport error as `VerbBusyError`
- **Fix:** The handler routes through `verbs.classify_transport_error(e, op="stats", root=root, timeout=10.0)` and returns `unavailable (<classified>)`, ValueError (empty reply) still caught and classified; the `classify_outcome` docstring names VerbBusyError / VerbAbsentError / plain VerbError and how each is counted (ae7713d, on release-0.80.1)
- **Status:** fixed (ae7713d)
- **Tags:** cross-branch, release-merge, transport-classifier, task-21.1, plan-3, telemetry
- **Prior:** -
- **Seen:** 1 · family other · guard -

### bug-139 {#bug-139}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx focus clear` printed "focus cleared" after clearing the WRONG ring: with no `--session` and no `$RMX_SESSION` (hooks do not export it) it cleared the literal `default` ring, leaving the agent's real session untouched (task 3.7 catalog A, `tests/test_task3_7_focus.py::test_cli_focus_clear_with_no_session_is_refused_and_clears_nothing`)
- **Files:** `src/refmatrix/cli.py` (`focus_clear`), `src/refmatrix/verbs.py` (`focus`)
- **Root cause:** The command called `_stm()` without `prefer_latest`, so it skipped THE session resolver (`resolve_session_source`) every other STM write uses and fell to `stm.session_id()` (`$RMX_SESSION` or `"default"`).
- **Fix:** `rmx_focus` action `clear` resolves as a `write`: an unresolved session raises `SessionUnresolved` (exit 2, one stderr line naming the sources tried, nothing cleared); the CLI names the ring it cleared and gains `-s/--session`.
- **Status:** fixed (8e01d11)
- **Tags:** focus, stm, session-resolver, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-140 {#bug-140}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx focus subjects` listed subjects from the CODE partition while `rmx focus change-subject` writes them to `memory_partition(root)` (legacy `memory-<project>` or `-p`), so a filed subject was invisible; a daemon `ok:false` printed "no subjects yet" (task 3.7 catalog A)
- **Files:** `src/refmatrix/cli.py` (`focus_subjects`), `src/refmatrix/verbs.py` (`_focus_subjects`)
- **Root cause:** `_memory_daemon_call("subject_list", {})` injected `_resolve_partition()` (the project partition), not the legacy-aware memory partition; the `ok:false` branch became `[]`; the no-daemon branch read `_store()` (the writer accessor).
- **Fix:** `rmx_focus` action `subjects` reads `memory_partition(root)` through ONE budgeted attempt (10 s for the probe and the list), a refusal is a `VerbError` with the daemon's words, a stall is `VerbBusyError`, no daemon reads in-process read-only through `snapshot_read` on the same partition (C4a).
- **Status:** fixed (8e01d11)
- **Tags:** focus, subjects, partition, split-brain, silent-failure, task-3.7, plan-3
- **Prior:** `project_ingest_gmd_partition_fix#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-141 {#bug-141}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx focus composite` rendered the NEWEST ring's topics, not the active session's: it had no `--session`, and `composite.build_topic_composite` defaulted to `stm.latest_session` (task 3.7 catalog A, spec review r1 S4)
- **Files:** `src/refmatrix/cli.py` (`focus_composite`), `src/refmatrix/verbs.py` (`focus` action `composite`), `src/refmatrix/composite.py` (default)
- **Root cause:** The command skipped the one session resolver; with two sessions running the composite came from whichever ring was written last.
- **Fix:** `rmx_focus` action `composite` resolves through `resolve_session_source(purpose="read")`, passes that session to `build_topic_composite`, and reads the long-term store through `snapshot_read`; the CLI gains `--session`. `scan-prompt`'s own call to `build_topic_composite` (no session) is unchanged — out of batch-A scope.
- **Status:** fixed (8e01d11)
- **Tags:** focus, composite, session-resolver, task-3.7, plan-3
- **Prior:** `project_session_0621_focusnote_fixes#session-symmetry` / unknown-transcript / retrieval-miss
- **Seen:** 1 · family memory-session · guard -

### bug-142 {#bug-142}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** A corrupt `~/.refmatrix/taxonomy.json` silently loaded the DEFAULT vocabulary, and the next `rmx taxonomy add` / `remove` saved those defaults over the user's file (data loss); every first READ also wrote the default file (task 3.7 #fam-taxonomy-corrupt, spec review r1 S5)
- **Files:** `src/refmatrix/taxonomy.py` (`load`, `save`, `add_tag`, `remove_tag`)
- **Root cause:** `load()` caught `JSONDecodeError` and returned the defaults with no warning; `add_tag` / `remove_tag` saved whatever `load()` returned; `load()` seeded the file on a missing path; no lock guarded the read-modify-write.
- **Fix:** `read()` returns `(vocabulary, warnings)` and never writes: a corrupt / unreadable file degrades to an EMPTY vocabulary plus a warning naming it (tag validation never blocks `memory add` / `retag`); `add_tag` / `remove_tag` raise `TaxonomyCorrupt` naming the file instead of replacing it, and run under an `fcntl` lock on the never-deleted sidecar `taxonomy.json.lock`, writing tmp → fsync → `os.replace`.
- **Status:** fixed (1085cf6)
- **Tags:** taxonomy, data-loss, silent-failure, lock, task-3.7, plan-3
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-143 {#bug-143}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** The scheduled `rmx curator scan` found ZERO files in a curator queue the watcher had filled, then deleted the queue: `gmd_curator.read_queue` read each line as a raw path while the daemon watcher writes one `{ts, path, reason}` JSON object per line; its test fixture used raw paths, so it passed on a format nobody writes (task 3.7 spec review r2 B1)
- **Files:** `src/refmatrix/gmd_curator.py` (`read_queue`, `scan`, `scan_and_enqueue`), `tests/test_onboard_huballd_curator.py` (old fixtures)
- **Root cause:** Two parsers of one file disagreed on its format; the reader's fixture encoded the reader's assumption, not the writer's output.
- **Fix:** ONE parser (`gmd_curator._parse_spool_bytes`) of the watcher's format reads every spool file; a bad line is counted and returned as a warning; fixtures use the watcher's format.
- **Status:** fixed (1085cf6)
- **Tags:** curator, queue, parser, fixture, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-144 {#bug-144}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** Curator-queue entries were destroyed unread: `rmx curator drain` / `curator status --drain` / `gmd_curator.drain_queue` unlinked the whole `curator.queue`, so paths the watcher appended between an agent's `status` snapshot and its `drain` (or the prompt hook's `status --drain`) were lost; `drain_queue` and the status read swallowed `OSError` (`except OSError: pass` / `return`) (task 3.7 #fam-refine-drain, spec review r1 B3, redesigned r4)
- **Files:** `src/refmatrix/cli.py` (`curator_status`, `curator_drain`), `src/refmatrix/gmd_curator.py` (`drain_queue`), `src/refmatrix/daemon.py` (`_enqueue_curator`)
- **Root cause:** One shared mutable file with no notion of "what was read"; every r2-r4 patch (token, lock, generation counter, in-place truncate) opened a new loss window.
- **Fix:** The queue is a spool directory: the watcher writes ONE tmp → fsync → rename file per flush (`gmd_curator.write_spool`, a failed write logged with its count), the daemon sweeps stale `*.tmp` at startup, `rmx_curator` status returns whole oldest files plus a `token` naming them, drain(token) unlinks exactly those (ENOENT = `missing`), a legacy `curator.queue` is adopted with one rename and never unlinked, `scan_and_enqueue` drains only the files it read; a source-wide AST test pins that nothing else deletes a spool file.
- **Status:** fixed (1085cf6)
- **Tags:** curator, queue, data-loss, silent-failure, race, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-145 {#bug-145}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx -p X search-dense <q>` returned hits whose ids resolved against the WRONG partition: the `ann_search` call carried no `partition`, so the daemon searched its own bound partition's Lance vectors, and the names were then looked up from a reader bound elsewhere; with no daemon it built an in-process `Daemon(root)` (task 3.7 catalog A, `tests/test_task3_7_graph.py::test_cli_search_dense_forwards_the_cli_partition`)
- **Files:** `src/refmatrix/cli.py` (`search_dense_cmd`), `src/refmatrix/verbs.py` (`_graph_dense`)
- **Root cause:** The CLI built the op payload by hand (`{query, k, kinds}`) and never forwarded `-p`; the daemonless fallback constructed a Daemon to reach `_op_ann_search`.
- **Fix:** `rmx_graph` action `dense` sends `partition` to `ann_search` (one attempt, 180 s), resolves names from the SAME partition's snapshot, and with no daemon runs `recall.ann_search` — the op's own algorithm — in-process over a read-only store with the shared embedder; no `Daemon(` is built.
- **Status:** fixed (08c63cd)
- **Tags:** dense, partition, split-brain, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-146 {#bug-146}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx concept timeline` hid failed legs and opened the writer slot: two `except Exception: pass` blocks swallowed the git pickaxe and the whole session collection, and `_iter_session_memories` / `_resolve_session` opened `Store(root, partition=…)` READ-WRITE on the active slot whenever ping failed — a busy daemon included — and after an `ok:false` (the 2026-09-14 lock-crash shape) (task 3.7 #fam-graph-read / #fam-session-store)
- **Files:** `src/refmatrix/cli.py` (`concept_timeline_cmd`, `_iter_session_memories`, `_resolve_session`), `src/refmatrix/verbs.py` (`_graph_timeline`, `session_memories`, `session_memory_get`), `src/refmatrix/graphread.py`
- **Root cause:** Best-effort legs implemented as silent passes; the session readers' fallback treated "ping failed" as "no daemon".
- **Fix:** The timeline is `rmx_graph` action `timeline`: graph leg from the snapshot, session leg through the daemon `memory_search` / `memory_iter` ops on `sessions-<project>` under one budget (absent ⇒ read-only in-process), git leg by subprocess; every failed or skipped leg is a `warnings` entry (the CLI prints them, `--json` carries them). The session readers route through `verbs.session_memories` / `session_memory_get`: busy ⇒ `VerbBusyError`, never a read-write open. `init`, `session ingest` and the in-process derive stamp now close their writer at once (a writer held to interpreter exit broke the read-only opens).
- **Status:** fixed (08c63cd)
- **Tags:** timeline, silent-failure, writer-slot, busy-not-absent, task-3.7, plan-3
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-147 {#bug-147}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx neighbors <c>` on a busy daemon with no read snapshot failed "… — writes go through the daemon": the read went through `_store()`, the WRITE accessor (task 3.7 catalog A, `tests/test_task3_7_graph.py::test_cli_neighbors_on_a_busy_daemon_is_worded_as_a_read_not_a_write`)
- **Files:** `src/refmatrix/cli.py` (`neighbors`), `src/refmatrix/verbs.py` (`graph` action `neighbors`)
- **Root cause:** Without `--via-replica` and without a replica file the command ran `_run(_store())`, so a read took the write control point (and, with no daemon, opened the writer slot read-write).
- **Fix:** `rmx_graph` action `neighbors` reads through `verbs.snapshot_read`: the snapshot under a live daemon, `VerbBusyError` "no read snapshot yet" when there is none, the primary read-only in-process only when no daemon exists.
- **Status:** fixed (08c63cd)
- **Tags:** neighbors, read-path, write-accessor, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-148 {#bug-148}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx -p X add concept foo` (and `add entity`) wrote into the DAEMON's bound partition, so a following `rmx -p X link foo …` could not find `foo` (task 3.7 #fam-matrix-edit-partition, `tests/test_task3_7_matrix.py::test_the_write_op_lands_in_the_requested_partition`)
- **Files:** `src/refmatrix/daemon.py` (`_op_add_concept`, `_op_upsert_entity`), `src/refmatrix/verbs.py` (`matrix`)
- **Root cause:** The two ops took `_store_lock` without `_op_part_ctx`, while `link` / `unlink` / `link_canon` / `save_query` honoured `partition` — a split-brain between two halves of one edit flow.
- **Fix:** Both ops run under `_op_part_ctx(d, args)`; `rmx_matrix` forwards the CLI's `-p` to every op it calls.
- **Status:** fixed (c7285a5)
- **Tags:** matrix, partition, split-brain, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-149 {#bug-149}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx session recall QUERY` / `session list` / `session show` opened `Store(root, partition=…)` READ-WRITE on the active writer slot whenever ping failed — a busy daemon included — and after an `ok:false` (the 2026-09-14 lock-crash shape); a daemon refusal on `memory_iter` read as an empty index (task 3.7 #fam-session-store, `tests/test_task3_7_session.py::test_cli_session_recall_query_on_a_busy_daemon_never_opens_the_writer`)
- **Files:** `src/refmatrix/cli.py` (`session_recall_cmd`, `session_list_cmd`, `session_show_cmd`, `session_stats_cmd`; the removed `_iter_session_memories`, `_resolve_session`, `_session_call`), `src/refmatrix/verbs.py` (`session`, `session_memories`, `session_memory_get`)
- **Root cause:** The session readers treated "ping failed" as "no daemon" and fell back to a writer open; `ok:false` became `[]`.
- **Fix:** `rmx_session` (list / recall / show) reads through the daemon's `memory_iter` / `memory_search` / `memory_get` ops — one attempt, 60 s; busy ⇒ `VerbBusyError` with no Store opened, refused ⇒ `VerbError`, absent ⇒ read-only in-process (C4a). `session stats` aggregates over the verb's list. (bug-146 fixed the timeline's share of the same readers in batch B.)
- **Status:** fixed (7995a1a)
- **Tags:** session, writer-slot, busy-not-absent, silent-failure, task-3.7, plan-3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-150 {#bug-150}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx refine list` printed "no pending candidates" when the hub REFUSED the request (`refine_list` answered `ok:false`), and a hub timeout was a traceback (task 3.7 #fam-refine, `tests/test_task3_7_refine.py::test_cli_refine_list_refusal_fails_loudly`)
- **Files:** `src/refmatrix/cli.py` (`_refine_rows`), `src/refmatrix/verbs.py` (`refine`, `refine_rows`)
- **Root cause:** `_refine_rows` read `resp.get("result", {}).get("candidates", [])` without checking `ok`, bypassing the typed hub boundary `verbs._hub_rpc`.
- **Fix:** `rmx_refine` (list / show) and the CLI's `_refine_rows` (which accept / reject also use) go through `verbs._hub_rpc`: a refusal or timeout is a `VerbError` with the hub's words, never an empty list.
- **Status:** fixed (7995a1a)
- **Tags:** refine, hub, silent-failure, task-3.7, plan-3
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-151 {#bug-151}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine accept <id>` on a gmd-curator candidate raises `KeyError`: `curator scan` files candidates whose `suggested` is `{action, path, hint}` and which carry no `scope`, while `Bus.accept_refinement` / `_write_memory` read `sug["name"]`, `sug["content"]`, `sug["mtype"]` and `cand["scope"]` (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`accept_refinement`, `_write_memory`), `src/refmatrix/gmd_curator.py` (`_scan_paths` candidate shape)
- **Root cause:** Two producers of one queue with different candidate shapes; the consumer assumes the bus producer's.
- **Fix:** Open (operator path, re-decided `operator` in task 3.7, not fixed there): accept must refuse a candidate whose `suggested` is not a memory (a lint candidate is a fix-it task, not a promotion) with a named error.
- **Status:** withdrawn: no live consequence; reopen if `curator scan` files candidates (a hook, the gmd-curator agent, or a user runs it) (L577, 6b-withdraw-pass)
- **Tags:** refine, curator, operator, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-152 {#bug-152}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine reject <id>` rejects a candidate in ANY status — an already-accepted candidate is flipped to `rejected` while its memory stays written (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`reject_refinement`)
- **Root cause:** `reject_refinement` has no `status == "pending"` check, unlike `accept_refinement`.
- **Fix:** Open (operator path): refuse a non-pending candidate with `already <status>`, as accept does.
- **Status:** withdrawn: cosmetic; reopen if a non-pending candidate is rejected (L577, 6b-withdraw-pass)
- **Tags:** refine, operator, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-153 {#bug-153}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** `rmx refine accept` writes a PROJECT-scope memory into the partition named by `discovery.store_name(root)`, not `memory_partition(root)` — on a store with a legacy `memory-<project>` partition the accepted memory lands where `rmx memory` reads never look (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/bus.py` (`_write_memory`, the `memory_add` call's `partition`)
- **Root cause:** The hub routes the write by store name instead of the one legacy-aware memory partition resolver.
- **Fix:** Open (operator path): resolve the partition with `verbs.memory_partition(root)` (the split-brain family's one router).
- **Status:** withdrawn: no live consequence; reopen if a store gains a memory partition other than its store name, or an accepted memory is missing from `rmx memory` reads (L577, 6b-withdraw-pass)
- **Tags:** refine, partition, split-brain, operator, open
- **Prior:** `project_ingest_gmd_partition_fix#root` / unknown-transcript / check-gap
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-154 {#bug-154}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** gmd-curator candidate ids are `gmd-{abs(hash((path, detail))) % 10**10}` — Python's per-process string hashing (PYTHONHASHSEED) makes the same lint finding a NEW id on every `curator scan` run, so a re-scan files duplicates and an id seen in one process is not reproducible in another (task 3.7 #fam-refine-bugs; read at 098dbbb)
- **Files:** `src/refmatrix/gmd_curator.py` (`_scan_paths`)
- **Root cause:** `hash()` of a str is salted per process.
- **Fix:** Open: derive the id from a stable digest (sha256 of path + detail) and skip a candidate already pending.
- **Status:** withdrawn: no live consequence; reopen if as bug-151 (L577, 6b-withdraw-pass)
- **Tags:** curator, refine, determinism, open
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-155 {#bug-155}

- **Opened:** 2026-10-20
- **Release:** 0.83.0
- **Symptom:** `tests/test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate` fails in the task-3.7 clone: `AssertionError: in-scope GMD errors: docs/INDEX.md:31: error: [dangling-doc] [[adr-0000-adr-overview]] …` (adr-0000/0002/0003/0004, architecture-readme, architecture-todo, project-queued-work; 20 errors) — identical by E-line in a `git archive` tree of 591a2fb (task 3.7 suite runs, 2026-10-20; ch-bsd post-impl R-M1) — RECURRING in every 0.83.0 clone (2026-11-14): 25.1 rev7 + r8 (`/Volumes/littlebig/refmatrix-plan25-1`; bsd-251 reproduced it at master base `0d2a270` in a clone), bug-216 remedy r1, bug-212 r1-r4; set now 21-22 errors: docs/INDEX.md ×12, docs/adr/0000-adr-overview.md ×6, docs/adr/0001-intuition-lance-integration.md ×2. The dev tree's `./scripts/lint-gmd.sh` exits 0 on master `eafa89b`
- **Files:** `scripts/lint-gmd.sh` scope, `docs/INDEX.md`, `docs/adr/*.md`, `tests/test_gmd_lint_requires_version.py`, `tools/gmd/lint.py` `project_name` (:496), `.gmd/config.yml`
- **Root cause:** ROOT-CAUSED 2026-11-14 (lead, from green-216's "the clone's directory name" report; the earlier memory-dir guess was wrong): GMD ids are project-prefixed (`id: refmatrix/adr-0000-adr-overview`) and an unprefixed `[[adr-0000-adr-overview]]` resolves only inside the doc's own project (`lint.py:410`). `project_name` takes `.gmd/config.yml` `project:` and otherwise the repo DIRECTORY NAME (`lint.py:516`); the tracked `.gmd/config.yml` has no `project:` key, so a clone at `/Volumes/littlebig/refmatrix-<worker>` is project `refmatrix-<worker>` and every unprefixed ref to a `refmatrix/…` id dangles. green-216: the gate exits 0 on a copy of the clone named `refmatrix`. SECOND CAUSE, found after the first fix (2026-11-14): `scripts/lint-gmd.sh` derives the memory dir from the checkout path's slug (`MEMDIR=$HOME/.claude/projects/$SLUG/memory`, `lint-gmd.sh:43`); a clone's slug has no memory dir, so every `[[feedback_…]]` / `[[impression_…]]` / `[[project_…]]` link in docs/ and workflow/ dangles there. Both causes were real; the original memory-dir guess was half of it
- **Fix:** FIXED, both causes, on master: cause 1 `988e96d` (`project: refmatrix` in `.gmd/config.yml`); cause 2 `44d1a34` (Q18 a): `lint-gmd.sh` falls back to the clone's local-path `origin`'s memory dir when its own slug has none, saying so on stderr, and the test's decoy home copies that dir. Verified in a throwaway clone of master: test file 9 passed with the change, the repo-scope test failed without it; dev tree 9 passed; clone gate exit 0 RESIDUAL, two cases (queue review `#st-8`; ch-bsd T0 fresh r1 S1; T0.1', 29.4 stage 1). The shipped fallback (`scripts/lint-gmd.sh:49-64`) and the test's copy of it (`tests/test_gmd_lint_requires_version.py:125-140`) look at one directory per checkout and follow the origin one hop. (1) LIVE: a clone whose origin is another clone. The origin's slug has no memory dir either, the gate prints `lint-gmd: no memory dir for <clone> or its origin <clone>; memory-id refs will dangle` and exits 1 on every memory id: 1,234 `dangling-doc` in `/Volumes/littlebig/refmatrix-bsdt0-r1` at `5b04e2d` (`bsdt0-r1-chained-origin-probe.log`). 8 of the 33 `refmatrix-*` clones have another clone as origin, and so does every review clone cut from an author's clone. (2) NOT LIVE on 2026-11-15: an own-slug `memory/` that exists and holds no `*.md` (Claude Code creates one for a session whose cwd is the checkout) is used as the memory dir, no fallback is taken, and every memory-id ref dangles; no `~/.claude/projects/-Volumes-littlebig-refmatrix*` exists yet. The two copies also differ on the origin: the script keeps `cd && pwd`, the test `resolve()`s; neither takes a relative or `<path>/.git` origin; neither checks that the origin's dir is populated. Fix: T0.1' R1.4, one stdlib resolver `resolve_memdir(root, home)` in `scripts/gmd_memdir.py`, run under `python3`, used by the script and by the test: populated check on every dir, the origin canonicalised, local origins walked hop by hop (bound 5, cycle guard), and the chain with each reason (`absent` or `empty`) on stderr. RED: AC-1.5 case 1 (the repo-scope test in a clone of a clone) and case 2 (the empty-directory run). (proposed in [[task-t0-suite-trust-sweep#rev-note-fresh-bug155]], written by the lead 2026-11-15, L122/L123)
- **Status:** fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate)
- **Tags:** gmd, lint, base-failure, clone, project-namespace, recurring
- **Prior:** `impression_bsd_lint_scope_is_checkout_derived#root` / unknown-transcript / check-gap
- **Seen:** 5 · family test-isolation · guard -

### bug-156 {#bug-156}

- **Opened:** 2026-10-20
- **Release:** 0.82.0
- **Symptom:** `tests/test_task21_1_agent_usage_report.py::test_ac6_frozen_fixture_prints_the_exact_counts` fails in every clone: `AC-6 BLOCKED: the redacted fixture is not committed; run python3 tools/cut_agent_usage_fixture.py …` — identical at 591a2fb (task 3.7 suite runs; ch-bsd post-impl R-M1)
- **Files:** `tests/fixtures/agent_usage/` (untracked in the main tree, so absent from clones), `tests/test_task21_1_agent_usage_report.py`
- **Root cause:** The AC-6 fixture was cut in the main tree and never committed; a clone or fresh checkout cannot have it. Deferral row "AC-6 frozen fixture" already names the gap.
- **Fix:** Open: commit the redacted fixture (or make the test skip-with-reason only when the fixture is absent from a clone — a decision for the owner of task 21.1).  Second symptom (2026-11-10, merged master `9b2c4ac`, main tree where the untracked fixture IS present): the report prints `legacy_unattributed=4709` / `query.log: counted=4709` instead of the frozen counts — reproduced in isolation, so the fixture on disk and the test's expected counts disagree (fixture recut or report changed), not a load flake.  Resolved 2026-11-10 (user: merge now): the redacted 1.6 MB cut from `ac6-fixture` (`3deabee`) is committed; the untracked 24.8 MB main-tree cut is backed up under `~/.refmatrix/backups/agent-usage-fixture-untracked-20261110-105325/`. AC-6 now runs in every clone and fails only on its recall figure, which is bug-196.
- **Status:** fixed (ac6-fixture merge)
- **Tags:** telemetry, fixture, base-failure, clone
- **Prior:** `feedback_no_raw_prompts_in_public_repo#how` / unknown-transcript / check-gap
- **Seen:** 2 · family test-isolation · guard -

### bug-157 {#bug-157}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** The generated per-prompt hook `rmx curator status --drain` drained curator-spool entries it never showed (printed 10 paths and "+5 more", drained all 15), so the gmd-curator's `status --json → work → drain --token` flow never saw them (ch-bsd post-impl #b-1, task 3.7 remedy r1 R-B1)
- **Files:** `src/refmatrix/hooks.py` (the SessionStart / UserPromptSubmit curator segments), `src/refmatrix/cli.py` (`curator_status`), `src/refmatrix/gmd_curator.py` (`read_spool`)
- **Root cause:** The hook form drained the whole token of what it READ, not what it SHOWED.
- **Fix:** The generated hooks run `rmx curator status` without `--drain` (the line is the reminder until the curator drains by token); the CLI `--drain` reads at most `--limit` entries and drains only the files whose every entry it printed (status entries name their `file`).
- **Status:** fixed (cae4373)
- **Tags:** curator, hook, data-loss, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-158 {#bug-158}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx -p X focus composite` read the project partition, not X, and `verbs.project_partition` skipped the `.refmatrix/partition` marker the CLI honours — two partition orders for one store (ch-bsd post-impl #b-2 / code review M3, task 3.7 remedy r1 R-B2)
- **Files:** `src/refmatrix/verbs.py` (`project_partition`, `focus`), `src/refmatrix/cli.py` (`_resolve_partition`, `_focus_verb`), `src/refmatrix/discovery.py` (`resolve_partition`)
- **Root cause:** `rmx_focus` had no partition param and the verb layer resolved partitions with its own, shorter order.
- **Fix:** ONE resolver `discovery.resolve_partition` (flag → $RMX_PARTITION → marker → store name) called by both; `rmx_focus` takes `partition` and the CLI passes its resolved one.
- **Status:** fixed (68df326)
- **Tags:** partition, split-brain, focus, task-3.7
- **Prior:** `task-3.7-verb-it-backlog#c7` / brief / salience-miss
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-159 {#bug-159}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** `rmx add concept foo` followed at once by `rmx link foo doc` failed "no concept named 'foo'" on a live daemon (also `unlink`, `canon link`): the verbs resolved names on the read snapshot, which lags the writer by its debounce (ch-bsd post-impl #s-1, task 3.7 remedy r1 R-S1)
- **Files:** `src/refmatrix/verbs.py` (`matrix` link / unlink, `canon` link, `_matrix_write`), `src/refmatrix/daemon.py` (`_op_link`, `_op_unlink`, `_op_link_canon`, `_edge_ends`)
- **Root cause:** Read-your-writes broken by resolving on the replica instead of the writer.
- **Fix:** The verbs send NAMES and the ops resolve them under `_store_lock` on the writer; a real-daemon test pins add-then-link.
- **Status:** fixed (7e20c4a)
- **Tags:** matrix, canon, read-your-writes, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-160 {#bug-160}

- **Opened:** 2026-10-20
- **Release:** ~0.80.2
- **Symptom:** With no daemon, every `rmx_graph` recall / dense call in the long-lived `rmx mcp` spawned a NEW embed-worker client and registered another atexit close — N calls, N never-reaped worker processes (code review H1, task 3.7 remedy r1 R-H1)
- **Files:** `src/refmatrix/recall.py` (`shared_embedder`, `_process_embed_client`)
- **Root cause:** The daemonless branch built a client per call.
- **Fix:** ONE client per process, created under a lock with one atexit close; reused by every no-daemon call.
- **Status:** fixed (7e20c4a)
- **Tags:** embedder, process-leak, mcp, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-161 {#bug-161}

- **Opened:** 2026-10-20
- **Release:** -
- **Symptom:** Hub wedged ~13 h after start (pid 55483, up since 2026-10-19 23:09): `rmx hub status` → "hub not running", HTTP :7777 timed out after 5 s, `hub.sock` accepted connections and never replied, 0% CPU; `hub.log` silent after the model workers warmed at 23:10; one :7777 conn in CLOSE_WAIT. Found 2026-10-20 12:2x when `rmx save-state`'s bridge ran slow.
- **Files:** `src/refmatrix/hub.py` (hub `_handle` threads, watchdog/sched/queue-alert loops), `src/refmatrix/ui/server.py`
- **Root cause:** **Diagnosed in part (macOS `sample`, no root for py-spy):** `Thread-26 (_handle)` blocked in `recv()` with NO timeout while the main thread, `rmx-hub-watchdog`, `rmx-hub-sched`, `rmx-hub-queue-alert` and two other `_handle` threads all wait in `lock_PyThread_acquire_lock` — consistent with a hub-wide lock held across a blocking socket read. Which lock and which peer the recv waits on are NOT yet identified (needs Python frames: `sudo py-spy dump` on the next occurrence). Evidence: `workflow/review-output/hub-wedge-20261020/{sample.txt,lsof.txt}` (local).
- **Fix:** Restarted per runbook (`rmx hub stop` + one `launchctl kickstart`); single hub pid 55738, HTTP 200, all 8 daemons up, no `private_workers` flag (shared workers re-adopted). Root fix pending: bound every hub-handler socket read with a timeout and never hold a hub lock across I/O.
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: Seen 1, cause never found; hub _handle already has settimeout)
- **Tags:** hub, wedge, lock, recv, liveness
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-162 {#bug-162}

- **Opened:** 2026-11-08
- **Release:** 0.80.3
- **Symptom:** scan-prompt on every prompt: `# warning: rerank skipped: TimeoutError: timed out; BM25 order kept` / `rerank skipped: no answer within the 4.9s budget; BM25 order kept` (cliquedb field report, bus `ae9c57ed7f13`, 2026-11-08; reproduced in cliquedb on "yes next")
- **Files:** `src/refmatrix/launchctl.py` `render_hub_plist`
- **Root cause:** The hub LaunchAgent ran at `ProcessType=Background`; the shared embed/rerank workers it spawns inherit background QoS (PRI 4, throttled efficiency cores, ~117% CPU). Same 10 x 2160-char pool on ms-marco-MiniLM-L-12-v2: 0.23 s at normal QoS, 2.7-3.5 s under `taskpolicy -b`, 3.6 s on the live worker — the cost EMA (0.35 s/doc) still let the 10-doc pool through the estimate, then the call overran
- **Fix:** Hub plist `ProcessType=Standard` (daemon plists unchanged — not measured); test `tests/test_bug162_163_worker_qos_hook_path.py`. Live: `rmx hub launchctl install` from the deployed rmx, then restart the hub
- **Status:** fixed (2ade58b, deployed 0.80.2 `d624344`; hub plist Standard, rerank worker PRI 20, cliquedb scan-prompt 0.57 s no skip)
- **Tags:** launchd, qos, rerank, shared-worker, scan-prompt, hub
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-163 {#bug-163}

- **Opened:** 2026-11-08
- **Release:** 0.80.3
- **Symptom:** Every rmx Claude hook in a Herdr-launched session: `Stop hook error: Failed with non-blocking status code: /bin/sh: rmx: command not found` (exit 127) — SessionStart recall/ingest-gmd/focus, UserPromptSubmit recall, Stop summarize; the `|| true` hooks failed silently. Knock-on: no session pointer, so MCP `rmx_focus_note` → `SessionUnresolved`
- **Files:** `src/refmatrix/hooks.py` `HOOK_ENV`; `~/.profile`
- **Root cause:** Generated hooks call a bare `rmx` and inherit the launcher's PATH. Herdr runs `bash -l`, which reads `~/.bash_profile` → `~/.profile` but never `~/.bashrc`, the only file that put `~/bin` on PATH
- **Fix:** `HOOK_ENV` now exports `PATH="$HOME/bin:$HOME/.local/bin:$PATH"` (expanded at hook time, so generated text is machine-independent); `~/.profile` adds `~/bin` for login shells. Every project must re-run `rmx install-hooks` after deploy
- **Status:** fixed (2ade58b, deployed 0.80.2 `d624344`; refmatrix hooks regenerated `70ae0b5`; other projects pending)
- **Tags:** hooks, path, launcher, herdr, silent-failure, stop-hook
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-164 {#bug-164}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** memory-recall UserPromptSubmit hook: `Output too large (15–49KB). Full output saved to: …/tool-results/hook-*.txt` — the model sees a 2 KB preview, so most recall never reaches it (cliquedb, bus `ae9c57ed7f13` item 3; their top priority)
- **Files:** `rmx memory recall --stdin-json --k 5 --scope both --json` hook
- **Root cause:** Hook payload has no size budget; Claude Code passes hook output whole only up to ~10k chars
- **Fix:** — (proposed: top-k with snippet truncation under the ~10k cap)
- **Status:** fixed (`16ace001`; L420 triage 2026-12-01: 16ace001 25.1 --pack byte budget)
- **Tags:** hooks, memory-recall, budget, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-166 {#bug-166}

- **Opened:** 2026-11-08
- **Release:** -
- **Symptom:** STM topic composite admits shell-snippet fragments as members (`S/as.sh`, `s.repla`, `s.count`, `cliquedb.pk`, `pk8a.kitem`); helix line `docs/adr32-35_chat_history.md: last worked … (131d ago)` on nearly every prompt (cliquedb item 4)
- **Files:** `src/refmatrix/stm.py` topic composite; helix annotation
- **Root cause:** Tokens from sed/python/heredoc text pass the topic token gate; helix not gated on topic relevance
- **Fix:** —
- **Status:** closed: duplicate of bug-104 (L420 triage 2026-12-01)
- **Tags:** stm, focus, helix, token-gate, cliquedb
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-168 {#bug-168}

- **Opened:** 2026-11-08
- **Release:** 0.85.0
- **Symptom:** At master `8824ae2`, 2026-11-08, 10 tests fail that the 0.80.1 release recorded as passing: `tests/test_search_hooks.py::test_rewriter_catches_dodges[*]` (8) + `test_env_assignments_survive_in_place` → `AssertionError: ('grep -rn pat src/', '')` (the rewriter emits nothing); `tests/test_brief_real_daemon.py::test_an_unknown_class_fails_loudly_through_the_daemon` → `_duckdb.IOException: ... Conflicting lock is held in ... Python (PID 51391)`. Identical errors with branch `fix-worker-qos-hook-path` and with master's src, with and without `~/bin` on PATH Seen again 2026-11-14 in the 0.83.0 release suite (`release-0.83.0-full.log`) and after the 0.83.0 fleet hook re-install (`post-deploy-hooks.log`): the same 9, unchanged by the re-install.
- **Files:** `tests/test_search_hooks.py`, `tests/test_brief_real_daemon.py`, the grep rewriter in `search_hooks.py`
- **Root cause:** Diagnosed 2026-11-08 (session 8d9a255f). **Rewriter (9):** the rendered rewriter's `_learning_off(cwd)` walks UP from the cwd for `.refmatrix/learn.off`; the dev tree lives under `$HOME`, so the walk reaches the user's `~/.refmatrix/learn.off` (learning turned off 2026-10-15) and the rewriter stands down → `''`. Proof: a master clone on `/Volumes/littlebig` passes 24/24, fails the same 9 once `.refmatrix/learn.off` is touched in the clone; the dev tree passes 24/24 with `RMX_LEARN=on`. The release suites ran in `/Volumes/littlebig` clones (no `$HOME` ancestor), which is why 0.80.1 recorded them passing. Test-isolation defect: the tests inherit the cwd ancestry and the real `~`. **Brief (1):** this is bug-127, same `Conflicting lock` error at master `8824ae2` when the clone has a `.venv-eval` (2/2 runs); a clone without one only SKIPS it — the test opens `Store()` on the catalog its own daemon holds
- **Fix:** Proposed: `_rewrite()` passes `RMX_LEARN=on` (or a sandbox HOME + a cwd outside `$HOME`) so the rewriter test measures rewriting, plus one test that asserts the stand-down under a planted marker; bug-127's test reads via the daemon instead of `Store()`
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring
- **Tags:** tests, search-hooks, rewriter, duckdb-lock, pre-existing
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-170 {#bug-170}

- **Opened:** 2026-11-08
- **Release:** 0.85.0
- **Symptom:** `tests/test_repo_hooks_in_sync.py::test_installed_hooks_match_generated` fails in the dev tree even right after `rmx install-hooks --apply --force` (deployed 0.80.2, `--check` = "hooks in sync"): `- PostToolUse/Grep: …/Users/tholley/.claude/hooks/grep-tool-teach.sh` / `+ …/private/tmp/rmx-i8smr5dg/h/.claude/hooks/grep-tool-teach.sh`, same for `grep-rewrite-guard.sh` and the SessionStart `ingest-gmd` memory dir, plus `script … differs from the generator's render` ×3 Seen again 2026-11-14: the 0.83.0 release suite and right after the 0.83.0 fleet re-install (`--check` 8/8 "hooks in sync"; the installed `~/.claude/hooks` scripts equal `render_scripts` under the real HOME), so the 3 HOME lines + 3 "script differs" lines are the sandbox HOME, as diagnosed. The lead wrongly expected the re-install to clear it (handoff, memory and the bug-212 merge message).
- **Files:** `tests/test_repo_hooks_in_sync.py`, `tests/conftest.py` (the 23.0 sandbox)
- **Root cause:** The 23.0 sandbox redirects `HOME` to `/private/tmp/rmx-*/h`; the test undoes only `RMX_CLAUDE_HOOKS_DIR`, so the generator renders every `~`-relative path under the sandbox HOME and compares it with the real installed file. Present in every dev-tree run since 0.79.1 (the 2026-11-08 full run and rerun carry the same 3 HOME lines); release suites run in `/Volumes/littlebig` clones where the test SKIPS ("hooks belong to another checkout"), so no release saw it — same blind spot as bug-168
- **Fix:** Proposed: the test also restores the real `HOME` (it is read-only by design) or renders through `hooks_mod.check` with an explicit home; and the release gate should run the dev-tree-only tests (`test_repo_hooks_in_sync`, bug-127, bug-168) in the owning checkout
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: recurring
- **Tags:** tests, hooks, sandbox, release-gate, blind-spot
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-171 {#bug-171}

- **Opened:** 2026-11-08
- **Release:** ~0.80.2
- **Symptom:** After the hub died, a daemonless `rmx mcp` kept R-H1's cached hub-shared embed client (`recall._EMBED_CLIENT`) forever: every later recall / dense call failed with `ConnectionRefusedError` on the same dead socket, and when the failure came inside `shared_embedder` the in-process model loaded again on every call (ch-bsd 2026-11-08-2256 #s-1; task 3.7 remedy r2)
- **Files:** `src/refmatrix/recall.py` (`_process_embed_client`, `_embed_client_is_dead`)
- **Root cause:** bug-160's fix cached the client and nothing ever judged or replaced it. Before that fix each call ran `new_model_client`, which fell back to a private worker.
- **Fix:** `_process_embed_client` closes, counts, and logs a handed-out `SharedWorkerClient` whose `alive()` is False, then builds a fresh client. A private worker is not rebuilt because it respawns itself.
- **Status:** fixed (4643541; r3 e60033e: a process that fell back to a private worker re-adopts the hub once it answers, through the daemon's own re-probe `recall.reprobe_shared_client`, and the rebuild notice reaches stderr at WARNING)
- **Tags:** embedder, hub, mcp, regression, task-3.7
- **Prior:** `project_shared_worker_private_split#fact` / injected / salience-miss
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-172 {#bug-172}

- **Opened:** 2026-11-08
- **Release:** ~0.80.2
- **Symptom:** 5 repos fired every core rmx hook TWICE per event: atldb, atlftpd, cliquet, orderly, prep_prolific each carried the cat-herder template's rmx hooks in the committed `.claude/settings.json` AND a pre-0.67 generator copy in `.claude/settings.local.json` (12-13 marker entries each) — two `memory recall --stdin-json`, two `scan-prompt`, two `focus hook --event input/say` per prompt/turn. Found 2026-11-08 while applying bug-163's PATH fix fleet-wide (none of the 10 repos carries a `.claude/rmx-hooks.json` flags record)
- **Files:** `<repo>/.claude/settings.json`, `<repo>/.claude/settings.local.json` (outside this repo)
- **Root cause:** The 0.67 move of hooks from `settings.local.json` to the committed file strips the local copy only when `install-hooks` runs; these repos got their committed hooks from the cat-herder template instead, so the strip never ran and both copies stayed live
- **Fix:** Applied 2026-11-08 (session 8d9a255f), by a scripted edit, NOT a regeneration (the template hooks differ from generator output: `command -v rmx` guards, adr-gate/enforce/p20-0 entries, `--max-tokens 1200`): (1) bug-163 PATH prefix added to every `RMX_INVOCATION_SOURCE=hook` command in both files of 10 repos (atldb, atlftpd, cat-herder, cliquedb, cliquet, orderly, portal, prep_prolific, bdep/thiquet, viascope); (2) in the 5 double-firing repos, each local rmx entry dropped only when the committed file runs the same subcommand under the same event (`focus summarize --promote` counted as covering bare `focus summarize`; the local `scan-prompt ; curator status --drain` dropped as a second scan-prompt, so those 5 lose the curator nudge); `focus hook --event tool-pre` kept in atlftpd + orderly (unique). Verified: every non-hook key and every non-rmx hook entry byte-identical; each core hook now present once; prefixed command resolves `~/bin/rmx` under `PATH=/usr/bin:/bin`. Backups in the session scratchpad `repo-hooks-bak/`. Changes left UNCOMMITTED in each repo (thiquet + viascope `settings.local.json` already had foreign uncommitted edits)
- **Status:** fixed (uncommitted in target repos)
- **Tags:** hooks, double-fire, cat-herder, settings-local, fleet
- **Prior:** `project-profile#constraints` / unknown-transcript / check-gap
- **Seen:** 1 · family generated-config · guard -

### bug-173 {#bug-173}

- **Opened:** 2026-11-09
- **Release:** 0.81.0
- **Symptom:** With no daemon and no hub, when the private embed worker cannot spawn, every daemonless recall / dense call constructs a fresh in-process `Embedder()` (the model's RSS, a 6-33 s load each time): `shared_embedder` degrades per call, and the cached private `WorkerClient` is never rebuilt, so its respawn fails again on the next call (found by ch-test-engineer, task 3.7 remedy r3 RED; number is on branch task-3.7-verb-it-backlog, check master for a collision at merge)
- **Files:** `src/refmatrix/recall.py` (`shared_embedder`, `_process_embed_client`)
- **Root cause:** The in-process fallback is per call and uncached in a daemonless process; `_embed_client_is_dead` judges only a hub-shared client, so a private client whose spawn fails stays cached.
- **Fix:** Fixing in task 3.7 remedy r4 (ch-bsd r3 #b-1 ruled the r3 "out of scope" an unanchored deferral of 3.7's own accessor). RED `4e46ca0`: `tests/test_task3_7_remedy_r4.py::test_an_unspawnable_private_worker_loads_the_in_process_model_at_most_once` (4 loads in 4 calls at HEAD under `RMX_SHARED_MODELS` 0 and 1; required at most 1, and the hub still re-adopted). Spec `task-3.7-verb-it-backlog.md#remedy-r4-red`. GREEN `d093f65`: the in-process model is loaded ONCE and cached as the stand-in for the cached private client (`recall._load_process_inproc_standin`, keyed to `_EMBED_CLIENT`); later calls are served by it without respawning the failed worker, and the re-probe's swap to the hub (or a dead-shared rebuild) drops it, as `Daemon._embedder` / `_maybe_adopt_shared` do. r4 file 8/8 (`workflow/review-output/task-3.7/r4-green-first.log`); disabling the cache fails both B-1 cases (`r4-green-mstandin.log`).
- **Status:** fixed (`d093f65`, branch task-3.7-verb-it-backlog; pending merge)
- **Tags:** embedder, mcp, performance, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-174 {#bug-174}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** In the default substring mode `rmx grep 'a.b' file` matches only the literal `a.b`; grep's BRE reads `.` as any character (likewise unescaped `*`, `[…]`, `^`, `$`), so a drop-in call misses lines grep returns, silently
- **Files:** `src/refmatrix/cli.py` `grep` (`--regex/--substring`, default substring)
- **Root cause:** Substring is the default for index matching; a BRE without backslashes is never read as a regex. Scoped out of task-25.4 (its b6) because changing it moves every plain call
- **Fix:** — (planned: task-25.5 — drop-in legs read BRE via 25.4's translator; the index leg follows a pre-registered count of changed real calls; logged 2026-11-09 per bsd-plan25-spec-r1 #m8)
- **Status:** closed: duplicate of bug-167 (L420 triage 2026-12-01)
- **Tags:** grep, bre, drop-in, substring
- **Prior:** `project_grep_dropin_sync_stale_sql_calls#grep` / unknown-transcript / check-gap
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-176 {#bug-176}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** Per-store daemon plists still rendered `ProcessType=Background` after bug-162 fixed the hub's: all 8 daemons at PRI 4 (2026-11-09). Under three concurrent `reingest --force --rebuild` (atldb, orderly, viascope) a post-commit `rmx sync --since HEAD~1` of a few markdown files held the refmatrix daemon's writer 71.7 s (00:30:55→00:32:07); two Stop `focus summarize --promote --timeout 5` timed out (`promote: daemon op memory_add … did not answer within 5s (timed out); the daemon is busy`) and `scan-prompt --timeout 5` took 12.8 s. At idle the same context op was equal via daemon and in-process (0.95-1.0 s) — Background only bites when performance cores are busy
- **Files:** `src/refmatrix/launchctl.py` (`render_plist`)
- **Root cause:** launchd Background QoS clamps the daemon onto throttled efficiency cores under contention; `taskpolicy -B -p` cannot lift a launchd-clamped process (tried)
- **Fix:** `render_plist` renders `ProcessType=Standard`; RED test `test_store_daemon_plist_does_not_run_at_background_qos`; deploy re-renders every daemon plist (`rmx daemon launchctl install --force` per store, verify loaded) then relaunch
- **Status:** fixed (branch fix-daemon-qos, deploy pending)
- **Tags:** launchd, qos, daemon, performance, hooks
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-177 {#bug-177}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** A Stop-hook `focus summarize --promote` (a write) exits 1 when the daemon's single writer is held by a long op (here a 71.7 s window first logged as a post-commit `sync`; that sync was a WAITER, `touched=0`, behind a watch flush's GMD re-ingest, bug-185, [[bsd-plan23-3-5-freshness-62a2465#p-holder]]): "the write is not confirmed". Corrected 2026-11-09 ([[bsd-plan23-1-2-freshness-9bcf464#p-not-dropped]]): the digest is NOT lost: the dispatcher never drops a write (`daemon.py::Daemon.serve_forever`'s dispatch sets `expires` only for cli reads, `:3336-3343` at `9901589`) and `_op_memory_add` completes once the lock frees. What is lost is the CONFIRMATION (a false failure: 10 of 83 Stop promotes on 2026-11-08/09 exited 1 at 5,028-5,087 ms) and the SUBJECT FILING (`_file_under_active_subject` runs only after a confirmed write) until the next promote that succeeds. The scan-prompt overrun first logged here is split out as bug-182
- **Files:** `src/refmatrix/cli.py` (`focus_summarize` promote branch, `_file_under_active_subject`), `src/refmatrix/handoff.py` (`_promote_digest`), `src/refmatrix/daemon.py` (writer lock)
- **Root cause:** the hook write waits on the one writer with no queue, inside a 5 s budget shorter than the holders (a GMD re-ingest run by the watch flush or the first `sync --since` of a window, 19-40 s for ONE document, bug-185; corrected 2026-11-09: the agent `sync --since` runs logged at 30-94 s were mostly waiters behind it, `touched=0`, [[bsd-plan23-3-5-freshness-62a2465#p-holder]]; the periodic facts.log compaction ~12 s)
- **Fix:** — (planned: [[task-23.1-queue-and-drain#r11]] / [[task-23.1-queue-and-drain#ac-21]]: a `hook_writes` queue; the promote enqueues when the daemon is busy, exits 0 "queued", and the digest + its `part-of` filing land once in one batch; merge order 3.7 → bug-178 → plan-26 → 23.2 → 23.1. The holders themselves: bug-185's bulk GMD ingest, [[task-bug185-bulk-gmd-ingest]]; 23.3 (one `bounded_steps` step per GMD document); 23.5 R5)
- **Status:** fixed (`f76db480`; L420 triage 2026-12-01: f76db480 hook_writes queue)
- **Tags:** hooks, writer-lock, timeout, plan-23
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 3 · family budget-latency · guard -

### bug-178 {#bug-178}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** `executemany` is per-row on DuckDB: a 2026-11-09 viascope reingest sat minutes in `pagerank.store_scores -> backend.executemany` (SIGUSR1 dump 00:50:30) holding the writer lock while `derive_status` and the periodic flush waited; `store_scores` on 50k entities measured 19.405 s
- **Files:** `src/refmatrix/backend.py`, `store.py` (bulk_upsert_entity dup-key fallback, _backfill_canonical_name_if_needed, link_many, _clear_gmd_content_hashes, save_coref, compile_pairs, + bulk_link/bulk_mark_tracked Arrow branches), `pagerank.py`, `replica_merge.py`
- **Root cause:** The Arrow `INSERT ... SELECT` fix was copy-pasted into 3 sites; 10 other DuckDB-reachable sites (incl. raw-connection replica_merge remap tables) still called executemany
- **Fix:** One helper `backend.bulk_write` (Arrow batch + one set-based statement on DuckDB, executemany on SQLite); every site routes through it; dup keys collapsed in Python with an explicit updated_at touch; `DuckDBConnection.executemany` raises above 32 rows, else counted + warned; AST guard in tests/test_bug178_bulk_write.py. store_scores 50k: 0.035 s best of 3. save_coref duplicate pos is now all-or-nothing (user decision)
- **Status:** fixed 76ec748 (merge of fix-bug178-bulk-write: eeda2a1 + r2 96873e3; ch-bsd r2 closed; released 0.81.1)
- **Tags:** duckdb, performance, writer-lock, executemany
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-179 {#bug-179}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** `rmx context "bsd-impressions#imp-cost-measured-idle"` → `(unknown symbol)` after efa5f33, while `tools/gmd/lint.py` reported 0 errors; 188 of 200 former-anchor ids missing from the store graph
- **Files:** `tools/gmd/lint.py`, `tools/gmd/slice.py`, `src/refmatrix/ingest_gmd.py`, `scripts/check-gmd-parity.py`, `scripts/lint-gmd.sh`, `workflow/bullshit/IMPRESSIONS.md`
- **Root cause:** the linter collects every `{#id}` on a line; the ingester registers only the first (GMD SPEC §3: one id per block). A compaction packed 7-30 ids per line to meet the 50-line cap, so lint (the commit gate) passed on a doc the store could not address
- **Fix:** 4c1e2a0: one id per line in IMPRESSIONS former-anchors; ch-bsd.local.md exempts that section from the cap and forbids packing. 44c6196 (spec `workflow/finished/plans/task-bug179-lint-ingest-anchor-parity.md`): upstream gmd efb514a makes lint ERROR on >1 anchor per line (`[multi-anchor]`, first registers) and on `{#id}` on any `rel:` line (`[anchor-on-rel]`, never registers), CommonMark backtick-run inline code, slice heading parity; re-vendored byte-identical; ingester reads heading anchors past inline code, cuts only the span from the title, skips the anchor scan on malformed `rel:`; `scripts/check-gmd-parity.py` runs in `scripts/lint-gmd.sh` (corpus lint==ingest parity); 2 plan-14 rel-line ids moved. Summary `workflow/implementation_summaries/bug-179-lint-ingest-anchor-parity.md`
- **Status:** fixed aea4098 (merge; branch fix 44c6196, upstream gmd efb514a after viascope 0b443ef69; released 0.81.2)
- **Tags:** gmd, lint, ingest, anchors, impressions
- **Prior:** `impression_bsd_doc_edit_is_graph_mutation#how-to-apply` / not-reached / check-gap
- **Seen:** 1 · family graph-consistency · guard -

### bug-181 {#bug-181}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** An MCP memory read names a store that does not resolve and silently reads ANOTHER store: `mcp._resolve_root` (`mcp.py:49-67`) tries `root`, then `project` via `_resolve_project_root` (`mcp.py:33`, matching `discovery.store_name` over `discovery.discover_roots()`: launchd labels, the registry, the cwd); on a miss it falls through to `$REFMATRIX_ROOT`, then the nearest `.refmatrix` above the server's cwd, with no error and no warning, so `rmx_memory_recall(project=B)` for an unregistered B returns the cwd store's rows as if they were B's (found reading the code for plan-25 spec review r3 #m4, 2026-11-09; not reproduced against a live store)
- **Files:** `src/refmatrix/mcp.py` (`_resolve_root`, `_resolve_project_root`)
- **Root cause:** an explicit-but-unresolvable `project` is treated like an absent one; the cwd fallback exists for the no-target case and was never fenced from the named-target case
- **Fix:** folded into plan-25 task 25.1 R10/AC-4 (e) (user, 2026-11-09): a `project` that resolves nothing raises `VerbUnknownProjectError` (a `VerbArgsError`) naming the project and the discovered names, on every MCP tool; `project=None` keeps the cwd fallback ([[task-25.1-recall-hook-byte-budget#r10]])
- **Status:** fixed (`16ace001`; L420 triage 2026-12-01: 16ace001 mcp.py VerbUnknownProjectError)
- **Tags:** mcp, memory, silent-failure, root-resolution, plan-25
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-183 {#bug-183}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** `~/.claude/hooks/lint-memory-gmd.sh` exists (dated 2026-05-28) but no settings file wires it (`~/.claude/settings*.json`, project `.claude/settings*.json`: 0 references), while `~/.claude/MEMORY-RULES.md#validation` says a PostToolUse hook lints memory writes in warn mode
- **Files:** `~/.claude/hooks/lint-memory-gmd.sh`, `~/.claude/settings.json`, `~/.claude/MEMORY-RULES.md`
- **Root cause:** the hook was written but never registered; the rules doc describes the intended state, not the real one, so memory files get no automatic GMD lint (found by the bug-179 spec review r1 s3, 2026-11-09)
- **Fix:** proposed: wire it as a PostToolUse hook on Write/Edit under the memory dir (user-level settings — the user's config, so the user applies or authorises it), or correct MEMORY-RULES to say no hook runs. Pairs with bug-179's parity script
- **Status:** fixed 2026-11-09 (user-level config, not in this repo): the user chose to wire it. Registered in `~/.claude/settings.json` PostToolUse `Write|Edit|MultiEdit`; the hook was also fixed: warn mode now reaches the MODEL via `additionalContext` (exit 1 had shown findings to the user only) and a lint that fails to run is reported, not read as clean (`|| true` + `grep error:` passed a traceback). MEMORY-RULES `#validation` updated. Verified: a live Write of a memory file with a dangling local link surfaced the lint error to the agent. Backups `*.bak-bug183-20261109-192325`
- **Tags:** gmd, lint, hooks, memory, settings
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-184 {#bug-184}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** Under full-suite or whole-file load, `tests/test_task21_1_used_events.py` fixtures that call the generated per-prompt recall hook ONCE fail on an empty delivery: `AssertionError: fixture: recall did not deliver: []` / `fixture: recall rows []`, and the dependent counts read 0 (`R12 MCP memory get: used after by-id get=0, after by-name get=0; expected (0, 1)`; `R12 context_by_name: ... = (0, 1); expected (1, 1)`). Which tests fail changes run to run: ac11a x2 (task 3.7 r5 full suite at 55a5e8d), ac11b + ac11c (`tests/test_task21_1_*.py` at 55a5e8d), ac11e + r12_no_resolved_session (the same set with `src` at f8d1acd, before r5). The file alone passes 13/13 (2026-11-09; id taken after master's bug-183)
- **Files:** `tests/test_task21_1_used_events.py` (`_prompt_recall`, used directly by ac11a/b/c/e and r12; `_prompt_recall_delivering` retries only for ac11f)
- **Root cause:** Measured: the generated per-prompt recall hook's 5 s budget expired. Every degraded attempt that was instrumented wrote a `query.log` recall row with outcome `skipped_budget`, error None, `latency_ms` 5001-5003 and cardinality None, and returned `[]`. Two cases: ac11f's retrying helper in `r5-green-task21_1-all-at-red.log` (`skipped_budget`, 5003), and ac11a in `bug184-with-r1-r5.log` (`skipped_budget`, 5001; that test is one that failed in the r5 full suite). Under suite load the hook does not finish inside `--timeout 5`. Not measured: why the hook takes more than 5 s under load. The single-call setups that failed before were not instrumented, so for them the same cause is inferred from the matching shape (`[]` delivered, the same file, the same runs).
- **Fix:** Test-side (ch-test-engineer). Every AC-11/R12 setup that needs a delivery now goes through `_prompt_recall_delivering`: ac11a x2, ac11b x2 (S and S3), ac11c (now a tuple `(ALPHA, BETA)`), ac11d, ac11e (GAMMA in partition `intuition`), r12_no_resolved_session, and ac11f as before. The helper allows 3 attempts. Each retry warns with the `query.log` outcome of the attempts that failed, and if all 3 fail it raises a SETUP AssertionError that lists every attempt. Nothing is skipped silently, and no assertion was weakened (an empty attempt emits no delivered event, and the hook invocation never emits `used`). Stability: `tests/test_task21_1_*.py` ran 3 times in a row, each 182 passed and 1 failed, and the one failure was bug-156 ac6 (`bug184-task21_1-run1..3.log`). The same set together with 3.7 remedy r1-r5 gave 247 passed and 1 failed (bug-156), with one recorded retry (ac11a) (`bug184-with-r1-r5.log`). Logs are in `workflow/review-output/task-3.7/`.
- **Status:** fixed 37c487f (readiness wait + monotonic deadlines; ch-bsd r7 full suite at dae0f9e: 2 failed = bug-155/156 by error text, 3762 passed, zero AC-11 retries; merged to master with task 3.7) — previously REOPENED by ch-bsd r6 #b-1 (`workflow/bullshit/2026-11-09-1058-task-3.7-remedy-r5-e285c1c.md`, 2026-11-09): the 9b664c6 "fix" was claimed from a narrower run than the gate; the full suite at e285c1c failed 4 AC-11 setups (ac11a, ac11b code symbol, ac11d, ac11f) with every attempt `skipped_budget` (`bsd-r6-full-suite.log`). Measured mechanism (replaces "under suite load"): a sandbox has no hub (`RMX_HUB_MODELS=0`), so every fresh `SandboxDaemon` cold-loads PRIVATE embed (~7.4-7.9 s idle) and rerank (~4.7-5.5 s) workers, and a recall issued before they are warm misses the 5 s budget deterministically, load or no load (`bsd-r6-probe-recall-latency.log`); 3 attempts cover that window only while it is under 15 s. r6 test fix (ch-test-engineer): `SandboxDaemon.wait_models_warm` waits for the warmup thread's terminal `rmxd.log` lines (`embedder warm in` / `reranker warm in`, read from the launch's own offset; no daemon op reports warmth: `ping`'s `workers` says `private` once the client object exists, before its model loads), and `_prompt_recall_delivering(..., daemons=)` waits on both sandbox daemons before retrying the hook to a 60 s deadline (warns per retry; SETUP error listing every attempt). Same hook-budget family as bug-182 (scan-prompt 5 s overrun); the recall hook's latency policy is owned by task-25.1-recall-hook-byte-budget (d10: hook modes stay hub-only, a 6-33 s spawn cannot fit 5 s) -- the sandbox is that situation made deterministic. Orchestrator flips this to fixed only after a FULL suite whose only failures are bug-155 and bug-156
- **Tags:** tests, flaky, load, task-21.1, prompt-recall, setup-degrade, cold-workers
- **Prior:** `task-21.1-context-usage-telemetry#req-query-log` / brief / salience-miss
- **Seen:** 2 · family test-isolation · guard -

### bug-187 {#bug-187}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** Intermittent sandbox boot failure in daemon-backed test setups: `RuntimeError: sandbox daemon never answered ping on <root>: ...` (`tests/task21_1_support.py` `SandboxDaemon` start), with a healthy daemon log; seen in task 3.7 r6 runs on a clamshell-sleeping laptop on battery
- **Files:** `tests/task21_1_support.py` (`SandboxDaemon` boot wait; `_prompt_recall_delivering` / `wait_models_warm` deadlines)
- **Root cause:** The boot wait used a WALL-CLOCK deadline (`time.time() + boot_timeout`). `pmset -g log` showed the host in Clamshell Sleep with 45 s DarkWake bursts during the failing runs: wall time advanced across the sleep gaps while the daemon (and the test) were suspended, so the deadline expired before the daemon had had `boot_timeout` seconds of run time, and the wait read as a daemon that never answered.
- **Fix:** Test-side (ch-test-engineer, 37c487f): every setup deadline uses `time.monotonic()` (mach_absolute_time on macOS, which does not advance while the host sleeps), so a host sleep is not counted as setup time. No `src/` change: the product's own waits were not implicated.
- **Status:** fixed 37c487f
- **Tags:** tests, test-setup, sleep, flaky, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-188 {#bug-188}

- **Opened:** 2026-11-09
- **Release:** -
- **Symptom:** A typo in a float env knob (e.g. `RMX_HUB_*=300s`) makes a bare `float(os.environ[...])` raise `ValueError: could not convert string to float: '300s'` at import time, so the whole command or process fails to start; a few sites instead swallow the `ValueError` silently. Sites left after task 3.7 r6 (which moved daemon/modelsrv/subproc onto `envknob.env_float`, ch-bsd 3.7 r6 #m-1): `cli.py` 586, 10069, 10271, 10297, 10530, 11152, 11157, 11160, 13725; `hub.py` 40, 63, 64, 71, 1324; `search.py` 129-131; `launchctl.py` 475, 617; `context.py:897`; `scheduler.py:23`; `stm.py:40`; `reranker.py:83`; function-level `assoc.py:62`, `helix.py:55`, `ingest.py:2110`, `promote.py:46`, `scan.py:498`, `scan.py:512`; two more private parsers `store.py:54` and `reinforcement._env_float`. ALSO in `daemon.py` (r6 converted only the import-time knobs and the stop/flush/evict budgets; ch-bsd 3.7 r7 #m-2): runtime `float()`/`int()` reads of `RMX_DAEMON_SHUTDOWN_TIMEOUT_S` (`:2089`, in the same stop sequence r6 converted), `RMX_INDEX_REPAIR_S` (`:2362`), `RMX_FACTSLOG_COMPACT_INTERVAL_S` (`:2531`), `RMX_SNAPSHOT_DEBOUNCE_MS` (`:2783`, `:2857`), `RMX_INGEST_YIELD_SLEEP_S` (`:3524`, `:3615`), `RMX_DAEMON_SPAWN_WAIT` (`:6596`), plus the int knobs `RMX_DAEMON_CLI_WORKERS`/`BG_WORKERS`, `RMX_FACTSLOG_MAX_BYTES`, `RMX_PRE_REPAIR_THRESHOLD`, `RMX_INGEST_YIELD_EVERY*`, `RMX_INGEST_SNAPSHOT_EVERY`, `RMX_REPLICA_REBUILD_DELTA_BYTES`. **HAZARD:** `RMX_INDEX_REPAIR_S` and `RMX_FACTSLOG_COMPACT_INTERVAL_S` document `<= 0` as DISABLED; `env_float` rejects negatives and returns the default, so a naive conversion turns `-1` (off) into 1800 s (on). Those need an explicit off value or an `allow_nonpositive` option before converting. The 8 conversions r6 did make are untested (r7 mutants K1-K8 survive): add a typo test per plain function
- **Files:** the files listed
- **Root cause:** Each knob hand-rolls its parse; no shared parser existed until `envknob.py` (3.7 r6, branch `task-3.7-verb-it-backlog` `dae0f9e`)
- **Fix:** Move every site onto `envknob.env_float` (default + one warning per (name, value), rejects non-finite/negative); fold the two private parsers into it; a subprocess-import test per import-time knob
- **Status:** withdrawn: never reproduced; reopen if a float env knob's bad value crashes a command at import or is silently ignored (L577, 6b-withdraw-pass)
- **Tags:** env, config, import-time, converge, task-3.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-189 {#bug-189}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** The rule that ENDS a cold-miss streak in `recall.reprobe_shared_client` is untested: with a refused/absent-socket miss no longer resetting the `<role>#cold-streak` counter (ch-bsd 3.7 r7 mutant S3), every test passes, and a hub that goes cold → refused → cold is re-armed at 1200 s instead of the 300 s base. Pinning the counter at 1 (S5) also survives (log text only)
- **Files:** `src/refmatrix/recall.py`, `tests/test_task3_7_remedy_r6.py`
- **Root cause:** the r6 RED set pinned the streak's growth (mute hub doubles) and its start (first cold miss at base) but not its end
- **Fix:** add one test: mute → refused → mute asserts the third probe re-arms at base; and one asserting the "N consecutive" count in the log line
- **Status:** withdrawn: no live consequence; reopen if the cold-streak reset logic is edited, or a hub re-arms at 1200 s after a refused probe (L577, 6b-withdraw-pass)
- **Tags:** tests, backoff, shared-workers, task-3.7
- **Prior:** `ch-test-engineer.local#red-discipline` / definition / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-190 {#bug-190}

- **Opened:** 2026-11-09
- **Release:** 0.85.0
- **Symptom:** `tests/test_rerank_budget_real_clients.py::test_a_cold_private_worker_is_skipped_without_spawning` fails under full-suite load with `spawns == 1` (bug-179 post-impl AC-9 run at 9a5cd78, 2026-11-09) and passes in isolation; it touches no GMD code
- **Files:** `tests/test_rerank_budget_real_clients.py`
- **Root cause:** Not root-caused: a load-dependent spawn count (same family as bug-184's cold private workers — the sandbox has no hub, so cold-worker timing depends on suite load)
- **Fix:** Open: reproduce under load; if it is timing, wait on a readiness signal like bug-184's fix rather than a count
- **Status:** fixed: test-side (L164); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** tests, flaky, load, shared-workers
- **Prior:** `bug_registry#bug-014` / unknown-transcript / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-191 {#bug-191}

- **Opened:** 2026-11-26
- **Release:** ~0.87.0
- **Symptom:** `./scripts/lint-gmd.sh` on master reports 12 errors that are NOT bug-155's clone-only set, so `tests/test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate` fails in the dev tree too: 9× `[dangling-doc]` from plan-25 to `plan-24-mod-transport` / `task-24.2a-hook-verbs-explicit-session` / `task-24.6-context-and-observation`; 2× `[dangling-local] [[#r5-own-appends]]` / `[[#r5-timeline]]` in `workflow/bullshit/2026-10-15-0424-plan16-22-r11-…-d8188ee.md:244`; 1× `[no-gmd-version]` on `workflow/review-output/plan-24-probes/batch2-results.md` (found at the bug-179 merge, 2026-11-09)
- **Files:** `workflow/plans/plan-25-*`, the r11 ledger file, `scripts/lint-gmd.sh` scope
- **Root cause:** (a) the plan-24 specs exist only on branch `wave0-spec-reviews` (`6d3575b`), never merged to master, while plan-25 (on master) links them; (b) the r11 ledger cites two anchors its target never had; (c) the gate's `workflow/` scope includes the gitignored `review-output/`, so a local untracked probe file fails lint in the dev tree but not in CI
- **Fix:** (a) merge the plan-24 spec docs to master (docs only) or retarget plan-25's links until plan-24 lands; (b) re-point or drop the two r11 links; (c) exclude `workflow/review-output/` from the gate scope (it is gitignored and never committed except force-added logs)
- **Status:** fixed (wave0-spec-reviews merge)
- **Tags:** gmd, lint, docs, plan-24, plan-25, gate-scope Resolved 2026-11-10 (user: merge the branch): `wave0-spec-reviews` merged (plan-24 specs on master; its 6 run bullets folded into `impression_bsd_ledger_2026_10_20`); the r11 ledger's two local links repointed to their real target `task-22.6-removal-entry-points`; the probe write-up got GMD frontmatter in `eval/mod_probe/`, and its gitignored duplicate under `workflow/review-output/plan-24-probes/` was moved to `~/.refmatrix/backups/`. `./scripts/lint-gmd.sh` exit 0.
- **Prior:** `claude#graph-markdown` / injected / check-gap
- **Seen:** 1 · family docs-process · guard -

### bug-192 {#bug-192}

- **Opened:** 2026-11-09
- **Release:** ~0.80.3
- **Symptom:** `MEMORY.md` entries for memories with long titles have no link: `memory_index.Entry.line` cuts every rendered line at 200 characters, so a title + hook over the limit loses its `](rel)` link; live cliquedb has 19 memories unreachable from its index (8 lines with no link at all, 11 cut inside the `](rel` link) plus 1 line ending `.md)…`; cliquet 7, refmatrix 1 (counts corrected by ch-bsd 26.1 r2, 2026-11-09) (found by ch-bsd 26.1 #b-1, 2026-11-09)
- **Files:** `src/refmatrix/memory_index.py` (`Entry.line`, `:197-203` at 0.81.2)
- **Root cause:** the 200-char cap is applied to the whole line instead of to the title/hook text before the link is appended
- **Fix:** fixed in task 26.1's remedy: shorten title and hook, never the link; a generated entry line is never re-read as prose. Changes marker-off bytes only for dirs with long titles
- **Status:** fixed 9b2c4ac (merge of task 26.1; ships with the next release, after the 26.1 follow-up that also stops the false "dropped N entries whose file is gone" line the first post-fix render prints)
- **Tags:** memory, index, memory-index, truncation, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-193 {#bug-193}

- **Opened:** 2026-11-09
- **Release:** 0.82.0
- **Symptom:** A curated hook in `.memory_hooks.json` is overwritten by its own cut copy: `memory_index.Entry.line` shortens a long hook to `prefix…` in `MEMORY.md`, and on the next render `load_hooks` reads that non-empty `prefix…` back from the index and it wins over the full sidecar text, so a 246-char hand-written hook survives exactly one render and then stays at 171 chars; live refmatrix's sidecar already holds 66 values cut this way (39 on index lines + 27 on folded entries; count corrected by ch-bsd 26.1 r3 #s-2, 2026-11-10), and 3 sidecar values across the fleet copies are a bare `…` (ch-bsd 26.1 r2 #s-1, 2026-11-09; pre-existing at 0.81.2)
- **Files:** `src/refmatrix/memory_index.py` (`load_hooks`, `Entry.line`)
- **Root cause:** the index is read back as a hook SOURCE although the renderer writes a lossy, cut view of it
- **Fix:** a hook read from the index never replaces the sidecar value when it is the rendered cut of that value (`prefix…` whose prefix matches) or a bare `…`; restore the 30 cut hooks from git history of the sidecar where recoverable — the precedence half is on `task-26.1-followup` (85098fe + r3 remedy); the restore half is bug-195
- **Status:** fixed `25af9ca` (precedence; ch-bsd 26.1 r4 GO); restore half open as bug-195
- **Tags:** memory, index, hooks, truncation, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-195 {#bug-195}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** The live refmatrix `.memory_hooks.json` holds 66 hook values ending in `…` (39 on index lines, 27 on folded entries) left by bug-193; 1 is a bare `…` (`project_bug105_fragment_cache_partition.md`). 35 are cuts of the memory's own first prose and 30 are curated text with no source left (measured by the repair's own starts-with rule, ch-bsd bug-195 r1, 2026-11-10; r3's 37/29 matched prefixes anywhere in the body) (the sidecar is untracked; `~/.claude` git recovers 1, `project_session_0623_arc.md`). Under the fixed precedence these never heal on their own (ch-bsd 26.1 r3 #s-2, 2026-11-10)
- **Files:** the refmatrix memory dir's `.memory_hooks.json`; `src/refmatrix/memory_index.py`
- **Root cause:** bug-193's renderer cut was saved back as the hook value for months
- **Fix:** a committed one-shot repair (dry-run default, `--apply` backs the sidecar up first and prints the backup path): drop each key whose cut prefix starts the file's `_first_prose` (derived text returns), restore the git-recoverable value, drop the bare `…`, and print every remaining curated cut by name for the user to rewrite. AC: dry-run lists 66 with the 3 classes and counts; apply on a scratch copy leaves 0 derived cuts and 0 bare `…`; a second apply is a no-op; the live run is announced and backed up first. Runs after 26.1 merges, before the release that ships it Live run 2026-11-10 11:12 (user-approved): dry-run 35/1/30/0 matched the audit; apply dropped 36 keys, restored `project_session_0623_arc.md` from ~/.claude git, backup `~/.refmatrix/backups/memory-hooks/Users-tholley-claude-tools-refmatrix-20261110T111205-067172000/`; write + `--check` in sync, sidecar mode 0644 kept; 29 curated-lost remain for the user to rewrite.
- **Status:** fixed `102524d`
- **Tags:** memory, hooks, repair, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-196 {#bug-196}

- **Opened:** 2026-11-26
- **Release:** ~0.87.0
- **Symptom:** AC-6 `test_ac6_frozen_fixture_prints_the_exact_counts` fails on the recall figure: the report prints `cli.log: memory recall commands=244` and no line holds 34 (ac6-report-fixture.log, 2026-10-19)
- **Files:** `src/refmatrix/telemetry.py` `agent_usage_report` (the cli.log leg)
- **Root cause:** R7 requires recall per invocation and per R11 channel, recomputed from the row. The report applies that only to `kind=recall` query.log rows, which no pre-21.1 store has. The cli.log leg counts every `memory recall` end row into one total: 201 `prompt_recall` + 6 `session_start` + 3 `precompact` hook calls + 34 agent `recall` calls. The channel IS recomputable from a cli.log row: the flag names survive redaction, and `source` is the invocation.
- **Fix:** OPEN: RED `tests/test_task21_1_agent_usage_report.py::test_ac6_cli_log_recalls_are_split_per_channel` (+ AC-6). Implementer: split the cli.log recall count by `recall_channel(session_start=, stdin_json=, recent=, invocation=source)` from the argv flag names, one line per channel. Watch the double count once 21.1's query.log `kind=recall` rows exist for the same calls.
- **Status:** fixed (T0.8, merged at this commit; ships in R1 with 29.4's release point)
- **Tags:** telemetry, report, recall, channel, task-21.1, AC-6
- **Prior:** `task-21.1-context-usage-telemetry#req-query-log` / brief / salience-miss
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-197 {#bug-197}

- **Opened:** 2026-11-10
- **Release:** ~0.82.0
- **Symptom:** A compiled subject whose `compiled_scope` this rmx does not know makes `Store._memory_compile_status` raise `ValueError` inside `derive_status`, which hides the WHOLE partition verdict: ping health sets `derive_error`, `rmx daemon status` prints `derive: unknown`, and the `derive_status` op and `rmx derive status` fail (ch-bsd 26.6 r2 #m-1-r2, probe; reachable after a rollback from a release that writes a new scope, or a hand-edited row)
- **Files:** `src/refmatrix/store.py` (`_memory_compile_status`), `src/refmatrix/cli.py` (`render_memory_compile_warning`)
- **Root cause:** fail-closed placed at the shared status function instead of the one scope record
- **Fix:** record `scopes[<name>] = {unknown: true, needs_compile: true}` and print `scope <name>: unknown to this rmx`; never raise out of `derive_status`; test with a hand-written unknown-scope row
- **Status:** fixed (task-bug197-198 merge; ch-bsd r1 GO)
- **Tags:** memory, compile, derive, status, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-198 {#bug-198}

- **Opened:** 2026-11-10
- **Release:** ~0.82.0
- **Symptom:** `memory brief`'s compile scope rides `rmx_memory`'s `scope` parameter (`verbs.py:1735,1758`), which recall uses for `project|global|both`; the schema documents neither meaning, and the CLI `memory brief` has no `--scope`, so MCP can brief the pattern corpus and the CLI cannot (ch-bsd 26.6 r2 #m-2-r2)
- **Files:** `src/refmatrix/verbs.py`, `src/refmatrix/cli.py` (`memory brief`)
- **Root cause:** one parameter name carries two vocabularies
- **Fix:** a dedicated `compile_scope` key (memory|pattern) on the brief action plus `memory brief --scope memory|pattern`; schema descriptions for both; parity test
- **Status:** fixed (task-bug197-198 merge; ch-bsd r1 GO)
- **Tags:** memory, brief, verbs, parity, plan-26
- **Prior:** `project_verbs_layer_antidrift#root` / not-reached / retrieval-miss
- **Seen:** 1 · family generated-config · guard -

### bug-199 {#bug-199}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** `memory_index --repair-cut-hooks --apply --restore k=text` is undone by the next `write` for any memory whose `MEMORY.md` line still carries the old `prefix…` cut on a line with room: live run 2026-11-10, 29 hooks restored, the following `write` put 26 of them back to their old cuts (`mismatched: 26`, `remaining …-ended: 26`)
- **Files:** `src/refmatrix/memory_index.py` (`repair_cut_hooks`, `_index_hook_wins`)
- **Root cause:** the repair writes only the sidecar; the 26.1 r3 precedence correctly reads a `prefix…` on a line with room as a hand edit, so the stale index line wins over the restored value. The bug-195 audit's "restore survives a later write" was checked on a folded key, which has no index line
- **Fix:** the repair (drop or restore) also rewrites the hook part of each affected index line, or renders the index itself after the sidecar write, so the index never holds a pre-repair cut; test: restore a key whose index line has room and a cut, then `write`, value kept. Live state repaired by hand the same day (index lines updated, `write` + `--check` in sync, 0 `…` values left); by 16:56 the live sidecar held 20 `…` values again (11 derived, full in both restore backups; 9 curated-lost) because the deployed 0.81.2 lacks the bug-193 precedence fix `25af9ca` (ch-bsd r1 #m-2). Re-run the live repair only after the deploy that carries this fix and the S-1/S-2 remedy: dry-run, apply, write, --check, then re-count after one save-state
- **Status:** fixed (merges `6c2abb2` r1 + `54e4f70` r2 remedy; ch-bsd r2 MEH-only GO: a drop keeps a hand edit, a restore replaces it and says so, an index-write failure rolls the sidecar back, an old-path restore reaches the moved line). Follow-up r2 #m-1-r2: the rollback-also-fails branch is proven by one hand run only (`bug199-r2-double-failure.log`). Live re-run done at the 0.82.0 deploy: dropped 11 derived, restored 9 curated (texts from the 2026-11-10 hand repair), after a write 0 `…` values, 9/9 restores intact, a second dry-run "nothing to repair" (backup `~/.refmatrix/backups/memory-hooks/…-20261111T121747…`); re-counted after a 0.82.0 save-state (2026-11-11): 0 `…` of 369, 9/9 restores intact, MEMORY.md in sync
- **Tags:** memory, hooks, repair, index, plan-26
- **Prior:** `bug_registry#bug-050` / not-reached / retrieval-miss
- **Seen:** 1 · family graph-consistency · guard -

### bug-200 {#bug-200}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** Follow-ups from ch-bsd bug-197/198 r1: (m-1) `rmx_memory brief` with the OLD key `scope=pattern` is silently ignored and returns the memory corpus (probe), while `workflow/implementation_summaries/task-26.6-compile-subject-hygiene.md` (lines ~184, 231-233) still says `scope` is forwarded for brief; (m-2) `tests/test_bug198_brief_compile_scope.py:160-176` fakes `compile_memories` with a scope-less plan and `_read_store` with `object()`, so a plan/brief scope disagreement cannot be caught, and those fakes have no `test_mock_registry` row
- **Files:** `src/refmatrix/verbs.py` (`memory` brief branch), the 26.6 implementation summary, `tests/test_bug198_brief_compile_scope.py`, `workflow/test_mock_registry.md`
- **Root cause:** a renamed parameter's old spelling was dropped instead of refused; a CLI test kept a fake shape the real op refuses
- **Fix:** brief refuses a non-None `scope` with a `VerbArgsError` pointing at `compile_scope` (+1 test); amend the 26.6 summary lines; replace the faked `--compile` test with a real-daemon test in the auditor's probe shape, or register the fakes
- **Status:** fixed (merge `6c2abb2`; ch-bsd r1 GO; m-2's cited lines 160-176 now hold a pointer to `tests/test_bug200_brief_compile_real_daemon.py`)
- **Tags:** memory, brief, verbs, tests, plan-26
- **Prior:** `impression_bsd_dead_flag_surface#root` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard -

### bug-202 {#bug-202}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** An EDITED memory file in a git-tracked memdir under `.claude/` loses its anchor concepts for good: edit, bridge, commit, then the post-commit `rmx sync --since HEAD~1` purges them (`.claude` hits `should_ignore` → `purge_path`), and the next bridge skips the unchanged file (marker OFF too; pre-plan-26) — found by ch-bsd 26.2 r1 [[bsd-task-26.2-r1-bridge-move-safety-90abc72]]#b-1 (`26.2-bsd-r1-probe-postcommit-edit.log`)
- **Files:** `src/refmatrix/sync.py` `_sync_paths`, `src/refmatrix/store.py` `purge_path`
- **Root cause:** `purge_path` deletes every entity at the path, including the anchors the memory bridge owns
- **Fix:** 26.2 r1 remedy `497f7f0`: `purge_path` keeps the `x#…` anchors of a memory whose `metadata.source_path` is that path (as written or resolved), counted as `memory_anchors_kept`; pinned by `test_b1_post_commit_sync_since_after_an_edit_keeps_the_anchors[marker-off]`
- **Status:** fixed (merge `05164ce`, 26.2 ch-bsd r3 GO); ch-bsd 26.2 r2 [[bsd-task-26.2-r2-remedy-9204814#m2-2]]: a SECOND, fleet-wide route — PostToolUse enqueues an edited memory file in ANY project and the Stop `rmx sync --flush-queue --async` purges its anchors once the bridge has run. Measured on a copy of refmatrix's snapshot: 2 of 349 bridged memories lost ALL anchors (`guardrail-coordinator-lane-dispatch`, `guardrail-two-writers-one-logical-db`), ~10 some. The 0.82.0 deploy stops new loss; restoring those needs a forced re-bridge (26.5 AC-5's force input)
- **Tags:** memory, sync, purge, bridge, anchors, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-204 {#bug-204}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** `_write_content_hash` bumped `entities.updated_at` on every bridge pass-2 run, re-staling the vector of a moved, UNCHANGED memory file (found by 26.2 GREEN's AC-1 `vectors_updated_at` assertion; ch-bsd 26.2 r1 [[bsd-task-26.2-r1-bridge-move-safety-90abc72]]#m-2)
- **Files:** `src/refmatrix/ingest_gmd.py` `_write_content_hash`
- **Root cause:** the hash write always touched `updated_at`, even when the stored hash was already current
- **Fix:** 26.2 GREEN `b5a6b0e`: a no-op when the marker is already current; pinned by AC-1
- **Status:** fixed (merge `05164ce`, 26.2 ch-bsd r3 GO)
- **Tags:** memory, bridge, vectors, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-205 {#bug-205}

- **Opened:** 2026-11-10
- **Release:** 0.82.0
- **Symptom:** The daemon-down `_ingest_gmd_sync` never closed its writer: the MCP save-state process kept DuckDB's exclusive lock and an un-checkpointed WAL for its lifetime, so a copied catalog missed the rows just written (ch-bsd 26.2 r1 [[bsd-task-26.2-r1-bridge-move-safety-90abc72]]#m-2)
- **Files:** `src/refmatrix/cli.py` `_ingest_gmd_sync`
- **Root cause:** the in-process writer was opened per call and never closed
- **Fix:** 26.2 GREEN `b5a6b0e`: closes the writer, as 3.7's session ingest does
- **Status:** fixed (merge `05164ce`, 26.2 ch-bsd r3 GO)
- **Tags:** memory, bridge, duckdb, lock, mcp, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-206 {#bug-206}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** A memory whose `## Heading {#anchor}` is deleted IN PLACE keeps the stale `x#anchor` concept for as long as the memory lives: the bridge re-ingest does not remove anchors the file no longer has, and 26.2 r1's `purge_path` guard keeps every `x#…` concept whose memory's `source_path` is that path (found by red-262r1 writing 26.2 r1's b2 tests, 2026-11-10; a MOVED file's dropped anchor is stranded on the old path and is purged, the in-place one is not)
- **Files:** `src/refmatrix/ingest_gmd.py` (memory re-ingest), `src/refmatrix/store.py` `purge_path` guard (branch `task-26.2-bridge-move-safety`)
- **Root cause:** the re-ingest upserts the anchors the file has and never deletes the ones it lost; the guard then protects the leftovers
- **Fix:** on a memory re-ingest, delete that memory's `x#…` anchor concepts that the new parse no longer contains (count + print them); test: drop a heading in place, bridge, the anchor is gone and the others stay
- **Status:** fixed (`8d089cef`; L420 triage 2026-12-01: 31.1 R6 8d089cef, 1c73434b)
- **Tags:** memory, bridge, anchors, concepts, plan-26
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-207 {#bug-207}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** The in-process `rmx sync` command never closes its `_store()`: a process that ran it keeps the catalog writer lock, and a daemon spawned afterwards from that process times out at start (found by red-262r1 building 26.2 r1's watcher test, 2026-11-10; the test works around it by setting up through a non-watching daemon)
- **Files:** `src/refmatrix/cli.py` (`sync` command, in-process branch)
- **Root cause:** the in-process branch opens a writer Store and returns without closing it (same family as bug-205's `_ingest_gmd_sync` and 3.7's session-ingest close)
- **Fix:** close the Store on every exit of the in-process branch (try/finally); test: run `rmx sync -f P` in-process, then start a daemon on the same root from the same process — it starts
- **Status:** withdrawn: no live consequence; reopen if a long-lived process (MCP server, hub, daemon) runs the in-process `sync` branch, or a daemon start times out after `rmx sync` in one process (L577, 6b-withdraw-pass)
- **Tags:** cli, sync, duckdb, lock, daemon
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-208 {#bug-208}

- **Opened:** 2026-11-10
- **Release:** -
- **Symptom:** 26.3's fail-closed save-state write is not atomic: `handoff.compose_save_state` writes `savestates/<id>.md` with `Path.write_text` (truncate first); a write that fails PART-WAY (ENOSPC, EIO) leaves a truncated folder copy with a fresh mtime, the walk then ranks it newest and skips the intact top-level copy the error says was kept (ch-bsd 26.3 r2 [[bsd-task-26.3-r2-remedy-39bfc4a#s-1]]). Same review's MEH: a flat dir with `savestates/` takes `created:` from the unkept copy (#m-1); the AC-2 move error omits that the legacy file moved (#m-2); the CLI message branches, the `SaveStateWriteError`→`VerbError` conversion and the `remove_failed` catch have no killing test (#m-3)
- **Files:** `src/refmatrix/handoff.py` (~:461-483)
- **Root cause:** in-place write; only an open-time failure leaves both copies intact
- **Fix:** (fix-208, branch `fix-208`, 2026-12-07, L551 Q312) every save-state write goes through the one atomic helper `memory_index._atomic_write_text` (temp `.<name>.<rand>.tmp` in the target's dir, fsync, `os.replace`, mode kept; its temp is now hidden): the save-state file (`compose_save_state`), the flat dir's MEMORY.md line replace (`_ss_update_index`, whose failure is now said on stderr and returned as `index.outcome: failed`, not a raw OSError) and the flat compaction (`memory_index.write`); the organised render and the sidecar already used it. R-208b: the error after a moved-legacy failure names the move (CLI and verb). R-208c: `savestate_pair` is no longer guarded by the marker, so a flat dir's `created:` comes from the kept copy. Tests: 26.5 `#ac-208` (a)-(e) through `rmx save-state`, `rmx save-state --precompact` and the `rmx_save_state` verb, the part-way failure a real `RLIMIT_FSIZE` EFBIG in the child (mock registry row, non-mock), plus R-208d's three killing tests, a mode-kept test, a flat MEMORY.md part-way census test and a source guard on the save-state writers
- **Status:** fixed (`168be0db`, fix-208, merged 2026-12-07). Spec issue ruled by the lead: AC-208 (e)'s "stdout is empty" cannot hold, since PreCompact prints its summary instruction on stdout even when the save fails (R1/AC-4); the test asserts stdout carries no failure text and names the last good save-state.
- **Tags:** memory, save-state, atomic-write, plan-26
- **Prior:** `bug_registry#bug-142` / not-reached / retrieval-miss
- **Seen:** 1 · family memory-session · guard `tests/test_savestate_subfolder.py::test_bug208_guard_every_save_state_write_goes_through_the_atomic_helper` + the `test_bug208_*` part-way tests

### bug-209 {#bug-209}

- **Opened:** 2026-11-10
- **Release:** 0.87.0
- **Symptom:** `rmx install-hooks --check` (and `tests/test_repo_hooks_in_sync.py`) compare only the Claude settings block, never the installed `.git/hooks/*` scripts: a project still running an old hook body (e.g. the pre-26.2 `rmx sync --since … >/dev/null 2>&1 || true`, which hides every sync error) reads `in sync` (found by green-262r1 building 26.2 r1's loud round, 2026-11-10)
- **Files:** `src/refmatrix/hooks.py` (`GIT_HOOK_SCRIPTS`, the `--check` path), `src/refmatrix/cli.py` (`install-hooks`)
- **Root cause:** the check was built for the generated Claude hook config; the git hooks are installed by the same command but never diffed
- **Fix:** `--check` also diffs each installed `.git/hooks/<name>` that carries the refmatrix marker against `GIT_HOOK_SCRIPTS`, names the drifted ones and exits non-zero; test: install, rewrite one hook body, `--check` fails naming it
- **Status:** **fixed** 2026-11-25 (I1.b1 merged `bf29ded2`: `--check` diffs every refmatrix-marked `.git/hooks/*` and fails on drift or an unknown marked hook; GREEN `2f392131`, fold `9c7394dd`) — was: recurring — seen again 2026-11-11 by ch-bsd bug-212 r1 #s-2: the 0.82.0 fleet re-install (driven from the hub registry) MISSED atlftpd and bdep/thiquet, which still run the pre-26.2 silent bodies (`[ -d … ]` gate, `>/dev/null 2>&1 || true`); nothing could tell. 0.83.0 must land this (`--check` diffs every refmatrix-marked `.git/hooks/<name>`), find fleet repos by the installed hook marker rather than `rmx hub status`, and byte-compare after install
- **Tags:** hooks, git, install-hooks, drift, no-silent-failures
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family generated-config · guard -

### bug-211 {#bug-211}

- **Opened:** 2026-11-10
- **Release:** ~0.82.0
- **Symptom:** `tests/test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate` (and `./scripts/lint-gmd.sh`, exit 1) failed on master from the 26.6 merge `8a867bc` on: `workflow/bullshit/2026-11-10-1021-task26.6-r1-compile-hygiene-290348a.md:95/139/207: error: [dangling-doc] [[refmatrix-claude-md#…]] — no doc with id refmatrix-claude-md` (seen in the 0.82.0 release suite at 037d10c and at 26.2's base; read there as pre-existing, but no open row matched these E lines — bug-155 is a clone-only set, bug-191 was fixed)
- **Files:** `workflow/bullshit/2026-11-10-1021-task26.6-r1-compile-hygiene-290348a.md`
- **Root cause:** the ch-bsd 26.6 r1 report linked CLAUDE.md by a guessed id; its GMD id is `claude` (104 links use `[[claude#…]]`); the report merged without a repo-scope lint run
- **Fix:** the 3 links now read `[[claude#…]]`; `lint-gmd.sh` exit 0; the test 9/9 (`release-0.82.0-gmdlint.log`)
- **Status:** fixed (0.82.0 release prep)
- **Tags:** gmd, lint, docs, bsd-report
- **Prior:** `claude#before-commit` / injected / check-gap
- **Seen:** 1 · family docs-process · guard -

### bug-212 {#bug-212}

- **Opened:** 2026-11-11
- **Release:** 0.83.0
- **Symptom:** The 0.82.0 git hooks fail loudly but crash in throwaway worktrees (seen running the fleet command cleanup, 2026-11-11): (a) post-checkout on `git worktree add` gets a null previous HEAD and runs `rmx sync --since 0000000000000000000000000000000000000000..<sha>` → raw `subprocess.CalledProcessError` traceback from `sync.changed_since` instead of a clean `Error:` line; (b) the backgrounded post-commit outlives `git worktree remove` → raw `FileNotFoundError` from `Path.cwd()` in `cli_entry`; (c) the hooks' only gate is `[ -d "$ROOT/.refmatrix" ]`, which passes in a fresh worktree/clone where `.refmatrix/CLAUDE.md` is TRACKED although no store exists there
- **Files:** `src/refmatrix/hooks.py` (`GIT_HOOK_SCRIPTS`), `src/refmatrix/sync.py` (`changed_since`), `src/refmatrix/cli.py` (`cli_entry`, `sync`)
- **Root cause:** the hook bodies assume a primary checkout with a store; `changed_since` lets git's error escape; nothing guards a vanished cwd
- **Fix:** post-checkout skips a null old sha (initial checkout) and passes `$1..$2` only for a real branch switch; the gate tests for a store (`.refmatrix/catalog*.duckdb` or the daemon socket), not the dir; `sync --since` turns a git failure into `Error: sync --since <ref> failed: <git stderr>` (exit 1); `cli_entry` reports a vanished cwd as a clean error; tests: worktree add + commit + remove in a tmp repo with the generated hooks produce no traceback
- **Status:** fixed — merged to master `cc061f4` (2026-11-14), ships in 0.83.0: worktree hooks no longer crash; no in-process read-write open of a git-tracked catalog (store-level check in `_store_rw`, compact, migrate-to-duckdb aimed at dst, `verbs.local_write`; resource-keyed census with copy family); save-state promote/bridge failures are one verb error (CLI exit 1, MCP isError carrying the result); a bridge deferred behind a running ingest job is a typed `sync.deferred` warning; change-subject is store-first; init / partition drop refuse under a busy daemon; `timeout=10` on `sync.changed_since`. Rulings L72, L82, L95, L98, L102; ch-bsd r1-r7. Follow-up bug-232
- **Tags:** hooks, git, worktree, sync, loud-failure
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-214 {#bug-214}

- **Opened:** 2026-11-11
- **Release:** unreleased
- **Symptom:** Three fleet repos TRACK their live refmatrix store files in git (ch-bsd bug-212 r1 #b-1, read-only survey 2026-11-11): cliquet tracks `.refmatrix/catalog.A.duckdb`/`catalog.B.duckdb`/`catalog.duckdb` (21.8/4.7/7.4 MB) plus `active`, `rmxd.pid`, `daemon.lock`, `read_only.duckdb` on HEAD and `main`; atldb tracks the three catalogs on `cycle_query_5.0`; prep_prolific tracks `catalog.duckdb` on `master`. A worktree/clone of them passes bug-212's file-presence store gate and the post-commit writes the tracked catalog (` M .refmatrix/catalog.duckdb`), `git worktree remove` refuses, and a `commit -a` would commit the mutated binary; a branch switch in their main checkouts rewrites a catalog under a running daemon
- **Files:** fleet repos `~/github/atollogy/bdep/{cliquet,atldb,prep_prolific}` (`.gitignore`, index)
- **Root cause:** the store files were committed before `.refmatrix/` runtime state was ignored
- **Fix:** untrack (`git rm --cached` the runtime files + `.gitignore` them) in each repo — touches fleet repos, so it is the USER's decision; independently bug-212's remedy gates on the daemon socket or an UNtracked catalog
- **Status:** fixed on the checked-out branches (user decision 2026-11-13: untrack + ignore): cliquet `74bea2d` (gmd-conformance-sweep), atldb `e9a3289` (cycle_query_5.0), prep_prolific `88c683e` (gmd-conformance-sweep) — `.gitignore` gains `.refmatrix/`, `git rm -r --cached`, files kept on disk, 0 tracked after. Still tracked on unmerged branches until they merge: cliquet `main` + `fix-hooks-path`, atldb `fix-hooks-path`, prep_prolific `master` + `fix-hooks-path`. Not pushed (user pushes). History keeps the old blobs (STM rings, query/facts logs)
- **Tags:** fleet, git, store, hooks, worktree
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-215 {#bug-215}

- **Opened:** 2026-11-11
- **Release:** -
- **Symptom:** In a littlebig clone every pytest run that reaches `test_installed_hooks_match_generated` exits 1 although the summary line reads "N passed, 1 skipped" (ch-bsd bug-212 r1 #m-4; seen in both bug-212 GREEN logs and the r1 merge-sim)
- **Files:** `tests/conftest.py:286` (`ALLOWED_SKIPS = {} if (_REPO / ".venv-eval").is_dir() else …`)
- **Root cause:** `is_dir()` is true for the symlinked dev venv every clone uses, so `_CLONE_ONLY_SKIPS` is dropped, the skip is UNPINNED and `SkipGate` sets `TESTS_FAILED`
- **Fix:** treat a `.venv-eval` that resolves outside `_REPO` as a clone (`not (_REPO/".venv-eval").resolve().is_relative_to(_REPO)`); implementation summaries quote the pytest exit code, not only the counts
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: conftest allowed_skips by hooks.installed_root)
- **Tags:** tests, conftest, skipgate, littlebig, clone
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-216 {#bug-216}

- **Opened:** 2026-11-13
- **Release:** 0.83.0
- **Symptom:** GMD `rel:` edges do not bind the doc they cite. (1) MAIN CLASS (ch-bsd `bsd-215m1`, 2026-11-13): a bare doc-id target binds a same-named path-less CONCEPT instead of the doc — `ingest_gmd._resolve_target_eid` tries concept→doc→memory; 67.4% of 5,431 `rel:` evidence rows land path-less, ≥ 1,909 on a doc that IS ingested (the probe's 66.9% was right; the lead's direction theory was wrong — the probe walked both ways). (2) RULE DOCS: 247 authored lines target `[[claude#…]]` (209: no-silent-failures 103, no-workarounds 41, no-mocks 38, …) and `[[project-profile#…]]` (38) — lint resolves them, the store has no `claude#…` / `project-profile#…` node entities. Storage direction is `rel: X verb -> Y` → `entity_links(entity_id=Y, concept_id=X)`. Evidence-row recount against the ingester's own evidence rows (`linkage_evidence` file+line, read-only copy): 4,048 of 4,490 authored wikilink `rel:` lines landed (90.2%); of the 442 without a row: 316 target unresolved at ingest (209 claude, 38 project-profile, 13 bsd-0661-e2e-memory-bridge, 9 CLAUDE, 9 bsd-impressions anchors, …; 291 from workflow/bullshit), 66 in un-ingested past_handoffs, 58 line drift, 2 stale
- **Files:** `.refmatrix/.refmatrix_ignore` (`CLAUDE.md`, `.claude`), `src/refmatrix/ingest.py` (`_is_ignored`: every hidden dir; `IgnoreSpec`), `scripts/lint-gmd.sh` / `scripts/check-gmd-parity.py` (scope)
- **Root cause:** CLAUDE.md and `.claude` were ignored on 2026-09-04 as "program data, not knowledge"; the 2026-09-14 cat-herder bootstrap made CLAUDE.md and `.claude/PROJECT_PROFILE.md` GMD docs whose anchors every audit cites. The lint gate's scope (CLAUDE.md, the profile, docs, workflow, eval, memory) is wider than the ingest scope and nothing compares the two; the built-in hidden-dir rule also drops the profile regardless of the ignore file
- **Fix:** spec `workflow/finished/plans/task-bug216-rule-docs-in-graph.md`: an explicit re-include (`!path`) in the ignore spec that also overrides the hidden-dir rule; the parity gate fails when a lint-scope GMD doc is excluded from ingest; this store un-ignores CLAUDE.md and re-includes the profile; fleet ignore files are the user's decision
- **Status:** fixed in code — merged to master `7aed8df` (2026-11-14), ships in 0.83.0; R4 ignore edit applied to the live store before the merge (backup `~/.refmatrix/backups/refmatrix_ignore.refmatrix.20261114-085623`); the forced `rmx reingest --force --no-sessions` (R4) runs after the 0.83.0 deploy; spec rev 2 R6-R8 included; bsd-216 r1-r6 + diff check; rulings L81, L86, L94, L97, L99, L101, L103
- **Tags:** gmd, linkages, graph, ingest, ignore, scope
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-217 {#bug-217}

- **Opened:** 2026-11-13
- **Release:** 0.83.0
- **Symptom:** `./scripts/lint-gmd.sh` exits 1 on dev master: 4 `dangling-doc` errors in `task-24.6-context-and-observation.md` (lines 88, 127, 301, 304) — `[[task-21.5-tool-used-signal]]` resolves only on the `task-21.5-tool-used-signal` branch (clone `/Volumes/littlebig/refmatrix-plan21-5`)
- **Files:** `workflow/plans/plan-24-mod-transport-tasks/task-24.6-context-and-observation.md`
- **Root cause:** 24.6 r5 (`99d96c7`, 2026-11-11) was committed to master citing the 21.5 spec while that spec lived only on its branch; the gate was not run on master after it (found 2026-11-13 while linting the handhold exploration, which had made the same mistake — fixed before commit by citing branch paths instead)
- **Fix:** land the 21.5 spec (and its measurements) on master when 21.5 is approved or explicitly parked; until then the gate is red on master for this one reason
- **Status:** fixed `0818327` (2026-11-13, user: gate must run clean): the 21.5 task branch (docs only) merged to master; `./scripts/lint-gmd.sh` exit 0, 0 errors
- **Tags:** gmd, lint, branches, specs
- **Prior:** `bug_registry#bug-191` / read / check-gap
- **Seen:** 1 · family docs-process · guard -

### bug-224 {#bug-224}

- **Opened:** 2026-11-13
- **Release:** -
- **Symptom:** Under heavy load (load average ~33, 2026-11-13) the per-prompt recall hook returned an EMPTY payload with exit 0: `test_task25_1_recall_budget::test_ac3_reach_at_least_8_distinct_memories` → `the model receives 0 distinct memories ([]) from a 0 B payload`. Passed on a rerun at load ~15. Seen by `red-251b` on the 25.1 clone at `23caf45` (log `workflow/review-output/plan25/25.1-redb-g7.log`); the hook's stderr was not captured, so the cause (budget degrade, daemon busy, worker timeout) is unconfirmed. An empty payload with exit 0 looks like "nothing relevant" to the agent, which is close to a silent failure
- **Files:** `src/refmatrix/cli.py` (`memory recall --pack` hook mode), `recall_pack.py`, `hook_budget.py`
- **Root cause:** CONFIRMED 2026-11-14 by bsd-251 (25.1 at `f656f78`): on a hook-mode skip with `--pack`, `_degrade_or_raise` (cli.py:12630-12655) returns before printing anything; exit 0, 0 B stdout, cause on stderr only ("recall skipped … daemon busy")
- **Fix:** open — fix owner task-25.1b R18 / AC-28 (one skip line in the payload naming the cause, through `hook_budget.emit`; approved 2026-11-14, L68/L70/L75/L76, spec-wave-t3a `8e8e307`); 25.1 ships under d8 in 0.83.0; T0.3 keeps only the load reproduction
- **Status:** closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: memory recall --pack hook mode; mod calls verb)
- **Tags:** hooks, memory-recall, load, flaky, silent-degrade, task-25.1, T0
- **Prior:** `feedback_no_silent_failures#root` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard -

### bug-225 {#bug-225}

- **Opened:** 2026-11-13
- **Release:** 0.83.0
- **Symptom:** `save-state` / `recall-state` measure commits-ahead against a hard-coded trunk list and never read the repo's default branch: in `~/github/atollogy/bdep/atlftpd`, whose trunk is `develop` (the user, 2026-11-14: "for atlftpd the remote branch should be develop"), the handoff reports ahead-of `origin/master` (24 commits) instead of `origin/develop` (12)
- **Files:** `src/refmatrix/handoff.py:91` (`for base in ("origin/main", "origin/master", "main", "master")`)
- **Root cause:** the trunk is guessed from a fixed name list; `refs/remotes/origin/HEAD` (set per repo with `git remote set-head`) is ignored
- **Fix:** read `git symbolic-ref --short refs/remotes/origin/HEAD` first and fall back to the list only when it is unset; a test with a repo whose origin/HEAD is `develop`. **Shipped (merge `3e37fb3`, fix `81c3e95` + r2 `053499d` + r3 `4e7a155`):** origin/HEAD read first; every candidate verified as `X^{commit}`; only exit 1 with empty stderr is "not found", any other git failure stops the walk and lands in `trunk_error` with git's own words (save-state doc line, recall-state anomaly, CLI console, MCP result); a repo with no trunk gets one `- trunk: none (…)` info line. Rulings L82, L96, L100; ch-bsd r1-r3 (r3 MEH-only GO, m-1 pinned `b14d4c1`). Installed `~/.claude/commands/recall-state.md` refreshes at the 0.83.0 deploy via `rmx init --force`. Workaround applied 2026-11-14: `git remote set-head origin develop` in atlftpd (local ref; undo with `git remote set-head origin master`), which the fix will read
- **Status:** fixed — merged to master `3e37fb3` (2026-11-14), ships in 0.83.0
- **Tags:** handoff, save-state, recall-state, git, trunk, fleet
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-227 {#bug-227}

- **Opened:** 2026-11-13
- **Release:** 0.83.0
- **Symptom:** `replica_merge.merge_slots` silently lost an entity: two DIFFERENT entities that share an id across diverged A/B slots were read as one, and B's newer row overwrote A's (no error, no count). Found by accident by green-216 on 2026-11-14 while building bug-216 S2's `pending_refs` merge fixture (clone `/Volumes/littlebig/refmatrix-bug216`)
- **Files:** `src/refmatrix/replica_merge.py` (`merge_slots` :76, `REMAP_HEADROOM` :45, `MergeRefused` :174)
- **Root cause:** the merge keyed rows by entity id alone; ids allocated independently on two diverged slots can collide while naming different entities, and the newer row won
- **Fix:** in branch `task-bug216-rule-docs-in-graph` (`b8c680a`, src final at `dea70a0`): B's colliding row moves to a fresh id in the sequence headroom, and `MergeRefused` fires past `REMAP_HEADROOM`. Under review in bsd-216 r2 (asked: are B's links, bitmaps, pending_refs and vectors remapped with it; is the collision pinned by a test; is the headroom refusal loud). Live stores: unknown whether any past merge hit a collision — not audited
- **Status:** fixed — merged with bug-216 `7aed8df` (2026-11-14), ships in 0.83.0: memory_content, entity_links, linkage_evidence, pending_refs and fragments follow remap_a/remap_b (remap_a chained through fresh_b); shared fragment rows OR B's remapped bits; every id whose owner changed loses its Lance row in one batched delete per table and is re-queued; lance-unavailable is counted and loud on merge and purge
- **Tags:** replica-merge, data-loss, silent, entity-id, slots, bug-216
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-228 {#bug-228}

- **Opened:** 2026-11-14
- **Release:** 0.85.0
- **Symptom:** `tests/test_task21_1_recall_skip.py::test_ac2b_live_daemon_recall_writes_one_ok_recall_row` fails intermittently: `assert 'skipped_budget' == 'ok'` (a live-daemon recall over its 5 s budget). Seen 2026-11-14 in green-212r2's full suite at `ef8b38c` (passes 8/8 alone), in green-216's at `af89663`, and at bases `758bca1` and `df092ac`, which carry no bug-212 code; at `758bca1` it also failed in an isolated 8-test run (bsd-212r4 m-6), and it passed 3/3 at `f7c0d39` and `03d7b27` and in bsd-216's full run
- **Files:** `tests/test_task21_1_recall_skip.py`, the live recall budget it asserts on
- **Root cause:** not established. Load is suspected (the failing full suites ran 49-58 min against a 46 min baseline) but the isolated failure at `758bca1` is not explained by suite load; a 5 s wall-clock budget against a live daemon is load-sensitive by construction
- **Fix:** Open: measure the recall's wall time on a failing run (which leg spends it), then either pin the assertion to the budget mechanism (inject the clock) or move the live-latency check out of the default suite. Until then a failure of this one test is compared by E line, not counted against a branch
- **Status:** fixed: test-side replacement, confirm trials pass (T0.3 `#ac-3-1`); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** tests, flaky, recall, budget, live-daemon, task-21.1
- **Prior:** `task-21.1-context-usage-telemetry#req-query-log` / brief / salience-miss
- **Seen:** 4 · family test-isolation · guard -

### bug-229 {#bug-229}

- **Opened:** 2026-11-14
- **Release:** 0.85.0
- **Symptom:** A test daemon outlived its test by 20 h: pid 89734, `…/refmatrix-bug212/src/refmatrix/cli.py daemon start --no-watch`, started 2026-11-13 11:12:26, parent launchd, serving the throwaway store `/private/tmp/r1-hcn81cf7/proj/.refmatrix` with its own embed + rerank workers; the temp dir was never removed. Found 2026-11-14 07:31 while a bug-212 full suite crawled at load 12-15 (not shown to be the cause) **Seen again 2026-11-15:** pid 35281, `.venv-eval/bin/rmx daemon start --no-watch` from a `test_bug241_*` run, parent launchd, up 9 h 40 m serving `/private/tmp/b241.96tsufy2/proj/.refmatrix`, still mapping the pre-1.5.3 duckdb from pip's uninstall dir; stopped by the lead (L142). T0.2's reaper closes the class
- **Files:** `tests/test_bridge_move_safety_r1.py:77-99` (`_git_project` mkdtemp prefix `r1-` under /tmp; `gitproj` fixture teardown `dm.stop_daemon(root)` then `shutil.rmtree(base, ignore_errors=True)`)
- **Root cause:** NOT MEASURED. The dir surviving says the teardown never completed: either the run was killed before teardown (a mutation / interrupted run in the bug-212 clone) or `stop_daemon` raised or returned with the daemon alive. Which one is unknown
- **Fix:** Lead stopped pid 89734 (SIGTERM; its two workers exited with it). Proposed: a session-scoped reaper in conftest that stops every daemon a test spawned (by socket path under the sandbox root) and FAILS the session naming any it had to kill; teardown asserts `not dm.ping(root)` after `stop_daemon`
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open
- **Tags:** tests, daemon, isolation, leak, sandbox
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard -

### bug-230 {#bug-230}

- **Opened:** 2026-11-14
- **Release:** ~0.83.0
- **Symptom:** On the dev tree after the bug-216 merge, `tests/test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate` PASSES while erroring at teardown: `SandboxViolation in a child process (it exited 86; its spawner did not fail the test): … open /Users/tholley/claude_tools/refmatrix/.refmatrix/.refmatrix_ignore`. The bug-216 R3 scope-parity step (`scripts/check-gmd-parity.py` → `ignore_reason` → the store's ignore spec) is killed by the sandbox; `lint-gmd.sh` exits 86 with no `: error` line and the test, which rejects only exit 2 and error lines, passes on a gate that never ran
- **Files:** `tests/test_gmd_lint_requires_version.py:143-157` (asserts `returncode != 2` and no `: error` lines, never `returncode == 0`); `tests/sandbox_site/rmx_sandbox.py` (any open under a live `.refmatrix/` is a violation); `scripts/check-gmd-parity.py` (R3 reads the repo's `.refmatrix/.refmatrix_ignore`)
- **Root cause:** Two: (1) the repo-scope test accepts any non-2 exit as clean — the bug-179 "gate that did not run reads as clean" shape again; (2) the R3 check must read this repo's ignore spec, a read the sandbox forbids on a live store. Invisible in the littlebig clones (no `.refmatrix/` there), so every bug-216 review round missed it
- **Fix:** Proposed: the test asserts `returncode == 0` (a crashed step fails it with its own message); the decoy-home pattern extends to the store config — the test runs lint-gmd on a checkout copy whose `.refmatrix/.refmatrix_ignore` is a COPY of the live one (read once by the test process outside the sandbox, or by a narrow read-only allow for exactly that file, chosen in RED)
- **Status:** fixed — merged to master (2026-11-14): `assert_gate_ran_clean` requires exit 0; the sandbox allows only a provably read-only open of this checkout's `.refmatrix/.refmatrix_ignore` (a symlinked spec gets no allow; O_RDONLY with CREAT/TRUNC/EXCL denied). Dev tree 139 passed, no teardown violation. ch-bsd r1 MEH-only GO, M1/M2 fixed
- **Tags:** tests, gmd, gate, sandbox, bug-216
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-231 {#bug-231}

- **Opened:** 2026-11-14
- **Release:** 0.85.0
- **Symptom:** `tests/test_plan4_remedy.py::test_graceful_stop_on_a_live_daemon_returns_quickly` failed once in the bug-212 r7 full suite (`green-r7-wide.log`, 2026-11-14, load average 12-20 with two full suites and the hub's shared workers busy): `assert (667488.70560075 - 667478.654565041) < 8.0` — the stop took 10.05 s. Rerun alone at load ~6: 16 passed twice, 5.29 s and 5.27 s for spawn + stop. Seen again in the 0.83.0 release suite at `af83867` (`release-0.83.0-full.log`, load 5.6-7.6): 9.02 s < 8.0 failed
- **Files:** `tests/test_plan4_remedy.py` (wall-clock bound 8.0 s on `hub.graceful_stop`)
- **Root cause:** NOT MEASURED. A wall-clock bound under a loaded machine; the r7 diff (migrate `names=`) cannot reach `hub.graceful_stop`. Same family as bug-228 (timing under load), compared by E line, not counted against a branch
- **Fix:** Open: decide whether the bound measures the outcome (the stop op answered and the pid exited, per [[feedback_measure_the_outcome_not_the_wall]]) rather than seconds
- **Status:** fixed: class-A replacement under HANG_GUARD_S, confirm trials pass after bug-269; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** tests, timing, load, daemon, stop
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 2 · family test-isolation · guard -

### bug-232 {#bug-232}

- **Opened:** 2026-11-14
- **Release:** post-mod
- **Symptom:** The tracked-catalog refusal gives store-shaped remedies to every caller (ch-bsd bug-212 r7 #m-1): `rmx migrate-to-duckdb --out <repo>/x.duckdb` onto a committed x.duckdb prints `git tracks this store's catalog (x.duckdb) … Untrack it (git rm --cached .refmatrix/catalog*, …), or start the daemon (rmx daemon start)` — x.duckdb is not a store catalog, that `git rm` does not untrack it, and no daemon runs migrate; `rmx compact` refuses before it pings or stops the daemon, so following "start the daemon" loops
- **Files:** `src/refmatrix/store.py` (`refuse_tracked_catalog_open`, one fixed message); callers `cli._store_rw`, `cli` compact, `cli` migrate-to-duckdb, `verbs.local_write`
- **Root cause:** One refusal text shared by three callers carries the first caller's remedy
- **Fix:** Each caller supplies its remedy: `_store_rw` / `local_write` keep today's text; compact names only untracking; migrate `--out` says `git tracks <dst>; choose an untracked --out path or git rm --cached <dst>`; pin each caller's wording
- **Status:** withdrawn: cosmetic; reopen if a user follows the printed remedy and loops or loses work (L577, 6b-withdraw-pass)
- **Tags:** store, cli, error-message, tracked-catalog, bug-212
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-235 {#bug-235}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** A saved PQL query using `Count()` crashes the MCP `rmx_matrix` verb's `run` action with `TypeError: 'int' object is not iterable`: `Count()` yields an `int`, and the verb does `list(result)`. The CLI checks `isinstance(result, int)`; the verb does not. `QueryEngine.run_pql` is annotated `BitMap | list` and `cast`s, hiding the int (its NOTE admits it). Found reviewing an external model's assessment of `query.py` (2026-11-14); read from the code, not reproduced
- **Files:** `src/refmatrix/query.py` `run_pql` (~207), `_PQLEvaluator._call` `count` (~474); `src/refmatrix/verbs.py` matrix `run` (~3195-3205)
- **Root cause:** The return type is a lie the callers each handle differently
- **Fix:** Proposed: `run_pql` returns a typed result (bitmap / weighted list / count) or is annotated `BitMap | list | int` with every caller handling int; the verb returns `{"count": n, "shape": "count"}`; RED: save `Count(Row(mentions, x))`, run it through the verb
- **Status:** withdrawn: no live consequence; reopen if a saved PQL `Count()` query is run through the verb (L577, 6b-withdraw-pass)
- **Tags:** query, pql, mcp, verbs, typing
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-238 {#bug-238}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** PQL never type-checks its arguments, so a bare name or a string where a bitmap belongs gives a wrong answer or a raw exception. Reproduced on the evaluator alone (`_PQLEvaluator(None).eval`, 2026-11-14): `Count(foo)` → `3` (the length of the string "foo"), `Count("abcdef")` → `6`; a top-level bare `foo` → the str `'foo'` (the CLI then iterates its characters as entity ids); `Intersect(foo, bar)` / `Xor(foo, bar)` → `TypeError: unsupported operand type(s) for &: 'str' and 'str'`. Found reviewing an external model's assessment of `query.py`
- **Files:** `src/refmatrix/query.py` `_PQLEvaluator._parse` (~412: a bare identifier is returned as a str, top level included), `_call` (~447: `count` is `len(args[0])`, set ops apply `&`/`|`/`-`/`^` to whatever arrived)
- **Root cause:** Bare names are meant only as `Row` / `Neighbors` concept arguments; nothing enforces it
- **Fix:** Proposed: a bitmap-typed argument check in `_call` (`Count`, `Intersect`, `Union`, `Difference`, `Xor`, `TopN` take bitmaps; `Row` / `Neighbors` take names) with a `PQL:` ValueError naming the function and argument; a top-level bare identifier is an error; RED: each shape above
- **Status:** withdrawn: no live consequence; reopen if PQL gets a caller (CLI, verb or mod tool) (L577, 6b-withdraw-pass)
- **Tags:** query, pql, typing, silent-wrong-answer
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-239 {#bug-239}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** `README.md` says the suite is "1361 tests"; the 0.83.0 full suite runs about 4,480 (`workflow/review-output/release-0.83.0-full.log`). Found reviewing an external model's assessment
- **Files:** `README.md` (~434)
- **Root cause:** A hand-written count that nothing updates
- **Fix:** Proposed: drop the number or state it with its date; same pass for the README's other figures
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: README.md:521 dated current count)
- **Tags:** docs, readme
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard -

### bug-240 {#bug-240}

- **Opened:** 2026-11-14
- **Release:** ~0.83.0
- **Symptom:** `rmx ingest <FILE>` exits 0 printing `ingested 0 entities from CLAUDE.md` and ingests nothing: the command walks a DIRECTORY (`Ingest a directory`), and a single file path walks no tree. Hit 2026-11-14 at the 0.83.0 deploy re-including `CLAUDE.md` in four fleet stores (cliquedb, viascope, cliquet, atldb: 0 entities each, also with an absolute path); `rmx sync -f CLAUDE.md` then synced `+1` in each
- **Files:** `src/refmatrix/cli.py` `ingest` (~8378: `click.Path(exists=True)` accepts a file; `_ingest(...)` returns 0)
- **Root cause:** A file argument is accepted and silently treated as an empty tree — a quiet success on a write the user asked for
- **Fix:** Proposed: a file argument routes to the single-file sync (`sync_paths`) or is refused with `Error: rmx ingest takes a directory; for one file use rmx sync -f <file>`; a test for each
- **Status:** fixed b11e5e5 (0.84.0, deployed 2026-11-15)
- **Tags:** cli, ingest, silent-failure, ux
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-241 {#bug-241}

- **Opened:** 2026-11-14
- **Release:** ~0.83.0
- **Symptom:** bug-216 AC-6 FAILS live after the 0.83.0 deploy + R4 + `rmx reingest --force --no-sessions` (2026-11-14, all 5 steps ok, 50,608 embedded): `scripts/check-rel-landing.py` on the fresh read snapshot still shows `target_unresolved` `claude: 234` (was 209) and `project-profile: 38` (was 38) — AC-6 requires 0 — plus `misbound: 928` (AC-6 amended requires 0 or each listed). Measured: both files are GMD (`gmd: "0.1"`, ids `claude` / `project-profile`) and `ignore_reason` returns None for both, yet the store holds ONLY a plain markdown `doc` row for each (names `CLAUDE.md`, `.claude/PROJECT_PROFILE.md`, meta NULL) — no GMD doc row (name = id, `gmd_version` meta) and no `#anchor` nodes, unlike every landing GMD doc (e.g. `docs/SYSTEM.md` → `refmatrix/SYSTEM` + 15 anchors). `PROJECT_PROFILE.md`'s row was updated during the reingest; `CLAUDE.md`'s row last on ~2026-10-14 (the reingest did not touch it)
- **Files:** `src/refmatrix/ingest.py` markdown/GMD pass of `ingest_path` (code+docs: `markdown 737`), `BUILTIN_INCLUDES`; `scripts/check-rel-landing.py`; logs `workflow/review-output/r4-reingest-0.83.0.log`, `r4-recount-refmatrix.log`
- **Root cause:** MEASURED by red-216 (RED `a2ac833`, trace `bug241-trace.log`): `ingest._ingest_path_inner` runs `_ingest_tree` only `if source in ("auto","tree") and n == 0`, and `_ingest_tree` is the ONLY code+docs pass that routes `.md` to `ingest_gmd_paths`. With a `.tldr/cache/semantic/metadata.json` (live: 3149 units = the reingest's "ingested 3149 entities") or `call_graph.json`, the tldr pass answers, so a forced reingest GMD-parses NO markdown — bug-216's R4/R7 repair-by-reingest was a no-op on this store. Landing GMD docs got there through the watcher/sync GMD dispatch when edited; CLAUDE.md was ignored until R4 and is unedited since. The reingest already printed "never stamped: gmd"
- **Fix:** Proposed: RED on a throwaway store shaped like this repo (root `CLAUDE.md` + `.claude/PROJECT_PROFILE.md` GMD files, an ignore file with `.claude` + `!.claude/PROJECT_PROFILE.md`, a pre-existing plain doc row) where `reingest --force` must produce the GMD doc + anchors; then fix; then re-run R4's reingest + recount live (AC-6)
- **Status:** fixed b11e5e5 (0.84.0). AC-6 recount 2026-11-15 after deploy + `rmx reingest --force --no-sessions` (`workflow/review-output/recount-0.84.0-refmatrix.log`): target_unresolved `claude` 234 → 0, `project-profile` 38 → 0; misbound 928 → 0; landed 2,685 → 4,187 of 4,232; stale 807 → 8. The 37 still unresolved are bug-251
- **Tags:** bug-216, gmd, ingest, rule-docs, live, deploy
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-242 {#bug-242}

- **Opened:** 2026-11-14
- **Release:** 0.88.0
- **Symptom:** Three ch-bsd ledger bullets in `workflow/bullshit/IMPRESSIONS.md` were committed cut to their first line, with no body and no `{#anchor}`: `- 2026-11-13 (bug-216 r1, df092ac): A DEFAULT CHANGED IN THE ONE PREDICATE CHANGES EVERY CALLER, SO` and two more bug-216 r1 lines. Found 2026-11-14 at the IMPRESSIONS fold. Lint passed because a bullet without an anchor is legal GMD
- **Files:** `workflow/bullshit/IMPRESSIONS.md` (commit `b98924b`); source `workflow/bullshit/2026-11-13-1619-bug216-r1-df092ac.md:290-301`
- **Root cause:** The lead copied the report's IMPRESSIONS bullets into the ledger by first line only. The report wraps each bullet over 3-5 lines, so only the first line was kept. Nothing checks that a run bullet ends with an id
- **Fix:** Full text and ids restored in `impression_bsd_ledger_2026_11_11_13` (fold `e7f1c8e`). The fold script refuses a window bullet without exactly one end anchor. Proposed: copy multi-line bullets as whole blocks; a ledger lint (every `- 20YY-MM-DD` bullet ends with `{#id}`) is the durable guard
- **Status:** fixed e7f1c8e; guard landed `dec72c34` (task 31.3)
- **Tags:** bsd, impressions, ledger, gmd, lead-process
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard `scripts/check-ledger-anchors.py` (the third step of `scripts/lint-gmd.sh`; `tests/test_ledger_anchor_guard.py`), 31.3, merged at `dec72c34`

### bug-244 {#bug-244}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** One markdown file whose frontmatter `id:` is a list (`id: [a, b]`) makes the whole batched `ingest_gmd_paths` call raise `TypeError: cannot use 'list' as a dict key`; bug-241's fallback then registers EVERY markdown file of the tree as a plain doc (`registering 4 markdown file(s) as plain docs`), and every later ingest does it again. Found 2026-11-14 by red-216 writing the L112 S2 RED (`tests/test_bug241_r2_l112.py`, branch `task-bug241-rule-docs-gmd-on-reingest` @ `b509e1b`)
- **Files:** `src/refmatrix/ingest_gmd.py` `ingest_gmd_paths` (per-file `parse_gmd` errors ARE caught at :1386 and counted in `skipped_unparseable`; the list id raises later, past that guard); `ingest.py` `_ingest_markdown_gmd` fallback
- **Root cause:** A non-string `id` passes the per-file parse guard and raises in the batch passes, where one file's error fails the whole batch
- **Fix:** Proposed: validate `id` (and `title`) as strings at parse time so the file lands in `skipped_unparseable`, counted and named, while the rest of the batch is GMD-parsed. Measured 2026-11-14: 0 of 813 frontmatter files in this repo trip it (the real `_parse_frontmatter`), so 0.83.1's live reingest is not exposed; fleet repos unmeasured. Not in 0.83.1 (L112 addendum): fixing it removes S2's only real raising input, so its RED moves with it
- **Status:** fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81)
- **Tags:** gmd, ingest, frontmatter, batch-failure, bug-241-fallback
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-245 {#bug-245}

- **Opened:** 2026-11-14
- **Release:** 0.83.1
- **Symptom:** `tests/test_verb_parity.py::test_daemon_writer_ingest_uses_the_verb_payload` failed `assert {'entities': 3} == 3` in the 0.83.1 family run (2026-11-14, branch `task-bug241-rule-docs-gmd-on-reingest` @ `1a34a30`)
- **Files:** `src/refmatrix/cli.py` `_DaemonWriter.ingest_path`
- **Root cause:** L112 S2's GREEN changed `_DaemonWriter.ingest_path` to return the op's whole result dict (to carry the GMD-pass failure count) and broke the proxy's int contract that the verb-parity test pins
- **Fix:** Self-caught by green-216 before review: `bba7313` returns the entity count again and keeps the full result on `_DaemonWriter.last_ingest_result`, which `_ingest` reads (verb_parity + L112: 176 passed). The side-channel attribute is for ch-bsd r2 to judge
- **Status:** fixed bba7313 (on master via b11e5e5; 0.84.0)
- **Tags:** regression, green, verb-parity, daemon-writer, bug-241
- **Prior:** `claude#before-commit` / injected / salience-miss
- **Seen:** 1 · family other · guard -

### bug-249 {#bug-249}

- **Opened:** 2026-11-14
- **Release:** 0.83.1
- **Symptom:** `tests/test_gmd_lint_requires_version.py::test_the_repo_scope_is_clean_under_the_stricter_gate` failed `[dangling-doc] [[bsd-bug241-bug240-r1-13ffd77]]` in the 0.83.1 branch full suite at `bba7313` (2026-11-14)
- **Files:** `workflow/implementation_summaries/bug-241-reingest-gmd-pass.md` (uncommitted draft in green-216's clone)
- **Root cause:** The summary cited a ch-bsd report by wikilink; the report exists only on dev `master`, not on the task branch, so the branch's repo-scope lint saw a dangling doc. Same cross-branch link shape as the plan-30 report (L116)
- **Fix:** Fixed on branch `2f533ef` (edge made prose). Durable fix is the branch-aware lint (resolve against the target branch ∪ `master`), proposed in the 2026-11-15 GMD assessment
- **Status:** fixed b11e5e5 (0.84.0; repo-scope lint test green in the 0.84.0 gate)
- **Tags:** gmd, lint, cross-branch, wikilink, summary
- **Prior:** `feedback_repo_gate_before_persisting_reports#root` / injected / salience-miss
- **Seen:** 1 · family docs-process · guard -

### bug-250 {#bug-250}

- **Opened:** 2026-11-14
- **Release:** post-mod
- **Symptom:** A path that does not exist is not refused on the verb / daemon-op ingest routes (`rmx_ingest` verb, `ingest_path_start`, `ingest_path`); only the CLI's click `exists=True` check covers it. Reported 2026-11-14 by green-216 while finishing bug-240
- **Files:** `src/refmatrix/verbs.py` `rmx_ingest`, `src/refmatrix/daemon.py` `_op_ingest_path_start` / `_op_ingest_path`, `src/refmatrix/ingest.py` `refuse_file_target`
- **Root cause:** bug-240's shared refusal checks file-vs-directory but not existence; the MCP/verb route has no click layer
- **Fix:** Open, not in 0.83.1: extend `refuse_file_target` (one helper) to refuse a missing path with one loud error on every route, with a RED per route
- **Status:** withdrawn: no live consequence; reopen if a verb or daemon-op ingest of a missing path reports success, or purges rows (L577, 6b-withdraw-pass)
- **Tags:** ingest, verbs, mcp, validation, bug-240
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-252 {#bug-252}

- **Opened:** 2026-11-14
- **Release:** -
- **Symptom:** The 0.84.0 forced reingest of the refmatrix store (`rmx reingest --force --no-sessions`, 2026-11-14 21:01 → ~22:04 PST, all 5 steps ok, `workflow/review-output/reingest-0.84.0-force.log`) took ~63 min; the 0.83.0 one with the same flags on the same store took 22 min (11:29 → 11:51, `r4-reingest-0.83.0.log`). Step 1 code+docs alone took ~51 min (21:01 → 21:52); memory 408 docs 21:52:36 → 22:00:52
- **Files:** `src/refmatrix/ingest.py` / `ingest_gmd.py` / daemon ingest routes (unmeasured)
- **Root cause:** Not measured. 0.84.0 changed this path twice: markdown routed to GMD on every code+docs ingest (bug-241) and the GMD pass yields the store lock per doc (`RMX_INGEST_YIELD_EVERY`, default 1, L114). Neither is named the cause until a per-phase timing on a throwaway copy separates them
- **Fix:** open: time the code+docs pass on a copy of the store with yield-every 1 vs 200 and with/without the GMD routing; state the bands first
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one 0.84.0 timing, cause not measured)
- **Tags:** performance, ingest, reingest, gmd
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-253 {#bug-253}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** 29.4 stage-0 serial run in clone `/Volumes/littlebig/refmatrix-r0` at `4c6a0c6` (2026-11-14 22:07-23:01): 127 ERRORs, one E line, `AssertionError: dev rmx missing at /Volumes/littlebig/refmatrix-r0/.venv-eval/bin/rmx` (tests/test_bug241_rule_docs_reingest.py 96, test_bug240_ingest_file_arg_mcp 10, test_bug241_r2_l112 9, test_bug240_ingest_file_arg 8, test_bug241_r3_l114 4); plus `test_scanorder_r2_l120::test_m1_…` FileNotFoundError on the same path, and `test_gmd_lint_requires_version::test_the_repo_scope_is_clean_under_the_stricter_gate` (`lint-gmd.sh` exits 2: dev interpreter not found at `<clone>/.venv-eval/bin/python`). Counts from perf-r0's digest (L121). The dev-tree 0.84.0 gate passed them
- **Files:** `tests/test_bug241_rule_docs_reingest.py:132`, `tests/test_bug240_ingest_file_arg.py:64`, `tests/test_bug240_ingest_file_arg_mcp.py:67`, `tests/test_bug241_r2_l112.py:118` (+ r3_l114)
- **Root cause:** The fixtures locate the subprocess `rmx` as `<checkout>/.venv-eval/bin/rmx`; a littlebig clone has no venv of its own (ORCHESTRATION runs clones with the dev tree's interpreter + `PYTHONPATH=<clone>/src`), so every clone run of these tests errors at setup and a branch run cannot see whether they pass. Written this session by red-216 / the scan-order RED; review clones ran them with a different layout and did not hit it
- **Fix:** open: resolve the dev rmx from `sys.executable`'s bin dir (the interpreter running the suite), with the checkout's `src` on `PYTHONPATH` for the subprocess; one helper shared by the five files (converge the shape). Owner: 29.4 (suite health), stage 2 T0.2/29.4b or the next RED that touches these files
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open
- **Tags:** tests, portability, clone, fixture
- **Prior:** `bug_registry#bug-127` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard -

### bug-254 {#bug-254}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** Found by red-t01 (T0.1' RED, 2026-11-15, report item 4): `tests/test_bug179_anchor_parity.py` `_memdir()` (L123-127) is a third copy of `lint-gmd.sh`'s slug rule (`tr '/_' '--'`), rooted at `Path.home()`; under the suite `HOME` is the sandbox home, so `_scope_paths()` (L130-133) returns `[]` for the memory dir (`mem.is_dir()` false) and the four tests that read it (L334-394) lint the scope without the memory dir, silently
- **Files:** `tests/test_bug179_anchor_parity.py`
- **Root cause:** A test copy of the slug rule, written before the sandbox redirected `HOME`; it reads the sandbox home instead of `RMX_SANDBOX_REAL_HOME`, and a missing dir is dropped from the scope instead of failing. The same shape bug-155 R1.4 converges (one resolver)
- **Fix:** T0.1' (L124): `_memdir` is replaced by `scripts/gmd_memdir.py`'s resolver against `RMX_SANDBOX_REAL_HOME` (read-only), and a scope with no memory dir where the gate would have one fails loudly instead of dropping it; RED by red-t01 on `task-t0.1-skip-gate-memdir`
- **Status:** fixed a0c7560 (T0.1', 29.4 stage 1; ships in the next major release (0.N.0), full-suite gate)
- **Tags:** tests, gmd, lint, sandbox, silent-drop, bug-155
- **Prior:** `impression_bsd_lint_scope_is_checkout_derived#root` / not-reached / retrieval-miss
- **Seen:** 1 · family test-isolation · guard -

### bug-255 {#bug-255}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** Found by arch-31b writing the 31.1 spec (2026-11-15, probed on a throwaway dir): `tools/gmd/lint.py` crashes with a TypeError traceback (not an issue line) on a list-valued frontmatter `id:`, and passes a list-valued `title:` with 0 errors while the ingester raises on it (`_title_concept_tokens`)
- **Files:** `tools/gmd/lint.py`; `src/refmatrix/ingest_gmd.py`
- **Root cause:** The lint assumes `id`/`title` are strings and has no type check; lint and ingest disagree on which frontmatter types are legal (bug-244 is the ingest side: one bad file demotes the batch)
- **Fix:** folds into plan-31 task 31.1 with bug-244: a non-string `id:`/`title:` is a lint ERROR line (no traceback) and an ingest refusal of that one file (`skipped_unparseable`), the same rule on both sides
- **Status:** fixed (`b667a6df`; L420 triage 2026-12-01: 31.1 b667a6df, e692cb81)
- **Tags:** gmd, lint, ingest, parity, frontmatter, bug-244
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-256 {#bug-256}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** Found by arch-31a writing the 31.5 spec (2026-11-15): `scan._composite_text` wraps the STM composite build in `except Exception: comp = ""`, and the hook command runs behind `2>/dev/null`, so a failing composite is indistinguishable from an absent one
- **Files:** `src/refmatrix/scan.py` (`_composite_text`); the generated scan-prompt hook
- **Root cause:** A broad except on an injection path with stderr discarded: the failure is never counted or shown (CLAUDE.md `#no-silent-failures`)
- **Fix:** folds into plan-31 31.5 release A, which edits the composite path: the failure is recorded as `composite_error` on the capture record and counted on the `rmx telemetry --context` line (the hook discards stderr, so stderr is not a surface)
- **Status:** fixed (`c3e04d39`; L420 triage 2026-12-01: c3e04d39 (31.5 GREEN release A); scan.py composite_error said and counted)
- **Tags:** silent-failure, scan-prompt, composite, stm
- **Prior:** `feedback_no_silent_failures#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-257 {#bug-257}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** A `rel:` edge is never unlinked when its line is re-targeted or deleted: 114 evidence-less edges (onto 28 path-less concepts) left by bug-216's re-bind are still in the dev store (arch-31b, 31.6 spec, 2026-11-15)
- **Files:** `src/refmatrix/ingest_gmd.py` (rel re-derivation), the evidence/edge pair
- **Root cause:** re-ingesting a GMD doc clears its `rel:` evidence but not the `entity_links` row the old evidence produced
- **Fix:** folds into plan-31 31.6 R5 (re-bind unlinks the superseded edge) (L132)
- **Status:** closed: duplicate of bug-221 (L136); built by 31.6 as bug-185 R10's rule
- **Tags:** gmd, rel, edges, stale, bug-216
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-258 {#bug-258}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `skipped_unparseable` is dropped on the `rmx ingest` and `rmx sync` routes: `_ingest_markdown_gmd` returns `.docs` only, and `rmx sync`'s batch call is not in a try, so today a list `id:` rolls back the whole sync and a non-UTF-8 markdown file is skipped with nothing printed (arch-31b, 31.1 spec, 2026-11-15)
- **Files:** `src/refmatrix/ingest.py` (`_ingest_markdown_gmd`), `src/refmatrix/sync.py`
- **Root cause:** the skip count is produced by `ingest_gmd_paths` and not carried to the caller on two of three routes (CLAUDE.md `#no-silent-failures`)
- **Fix:** folds into plan-31 31.1 (the skip reaches the caller; D11: `Error:` and exit 1) (L132)
- **Status:** fixed (`e692cb81`; L420 triage 2026-12-01: e692cb81)
- **Tags:** silent-failure, ingest, sync, gmd
- **Prior:** `claude#no-silent-failures` / injected / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-264 {#bug-264}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** **LIVE:** a plain edit of a synced GMD doc drops the inbound `rel:` edges of its anchors. arch-31b's sync probe (2026-11-15, throwaway store, `src/` untouched): editing `a` took `b`'s two edges to `adoc#sec` to 0, and nothing writes them back because `b` is unchanged. Happens on every edit of every synced GMD doc, learning on or off; a plausible part of bsd-31b's recount drift (`stale` 340, `target_unresolved` 355)
- **Files:** `src/refmatrix/sync.py` (`_sync_one`), the semantic pass, `purge_path`
- **Root cause:** the semantic pass re-creates the relpath row on every sync (bsd-31b S6), so the guard's `purge_path` runs on every edit and takes the anchors with their inbound edges
- **Fix:** admitted under the freeze rule (breaks something live: graph edges lost on every edit). The GMD-dispatch half of 31.2 R3 (`#r3-gmd`) moves into plan-31 31.1, which already reorders `_sync_one` (B1) and ships in R1 before 31.6's reingest (L144)
- **Status:** fixed (`8d089cef`; L420 triage 2026-12-01: 31.1 R6 8d089cef)
- **Tags:** gmd, sync, edges, data-loss, live
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-267 {#bug-267}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** `Daemon.serve_forever` always ends in `os._exit(0)` (`src/refmatrix/daemon.py` ≈2220, the "belt-and-suspenders force-exit"), also for an in-process caller: stopping an in-process daemon (the `stop` op / `_stop` flag) kills the host process with exit 0. green-t02 measured it: an inner pytest session printed `[100%]` and exited 0 mid-sessionfinish, before its summary (T0.2, 2026-11-15)
- **Files:** `src/refmatrix/daemon.py` (`serve_forever`, `_drain_pool`)
- **Root cause:** the force-exit exists because workers leaked by `_drain_pool` would block interpreter shutdown through `concurrent.futures`' atexit join; it was written for the daemon process and applied to every caller
- **Fix:** T0.2 + 29.4b (L151): keep the force-exit when `serve_forever` is the process's serving path; when it runs off the main thread in a host process it returns, after shutting its pool down without leaving a worker the host's shutdown would join; RED by red-t02 (the host survives, its session exits under a deadline, no hang), GREEN by green-t02
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open → scheduled: T0.2 (29.4 stage 2)
- **Tags:** daemon, exit, in-process, tests, bug-229
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-268 {#bug-268}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** `rmx scan-prompt` crashes (AttributeError / KeyError at `cli.py:9872`, exit 1, traceback, no recall events) when the STM focus graph is valid JSON of the wrong shape (`[]`, `{"nodes":{"x":1}}`, a node with no name); the same calls at `cli.py:13344`, `:13347` (recall). The crash comes after the payload prints, and the hook's `2>/dev/null || true` hides it (red-315, 31.5 S0 RED, 2026-11-15; repro in its `probe.log`)
- **Files:** `src/refmatrix/stm.py` (`Stm._load_graph`, `phase_fields`), `src/refmatrix/cli.py`
- **Root cause:** `_load_graph` catches only `JSONDecodeError` / `OSError`, so a parseable wrong-shaped graph reaches code that assumes the shape; the hook discards the failure
- **Fix:** folds into plan-31 31.5 release A beside bug-256 (L152): a wrong-shaped graph is treated as corrupt, counted on the capture record and the `telemetry --context` line, never a traceback
- **Status:** fixed: `83125cc` (every reader; L178), merged `655fad9f`; remainder logged as bug-285. History: scheduled plan-31 31.5. Release A at `51bbdfb` fixed the phase read only (`phase_fields_checked`, `focus_graph_problem`, `stm_error` on the record); bsd-315 r1 S4: `Stm.snapshot_pre_prompt` (`stm.py:1344`), `_ingest_into_graph` (`:1451`, the focus hook: the corruption is sticky), `focus_graph` (`:1560`), `pin` (`:1566`) still raise on `[]`. red-315 (L178 RED, 2026-11-15) adds a sixth shape: a non-finite turn (`{"turn": Infinity}`, accepted by `json.loads`) passes `focus_graph_problem` and `phase_fields` raises `OverflowError: cannot convert float infinity to integer` (scan-prompt and both recall routes exit 1); kept in the fold. Fold (L178): `_load_graph` treats a wrong shape as corrupt for every reader
- **Tags:** silent-failure, stm, scan-prompt, hook
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-269 {#bug-269}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** Under load, `graceful_stop(grace=10)` returns False at 10.01-10.06 s with the stop op sent: a daemon does not exit within its grace (T0.3 base sweep, red-t03, 2026-11-15: `assert False is True` in bug-231's node at L3 5/9, L5 9/9, L8 3/4; the row's own `< 8.0` E line once) **Final sweep (a8b9bdc):** L3 6/9, L5 9/9, L8 3/8 any failure; every over-grace stop fell in a 05:14-07:20 window at every level, and after 07:40 stops took 5.7-6.0 s: it tracks the time window, not the load level (candidates: concurrent agents' heavy runs or thermal throttling then; the harness records awake vs held time)
- **Files:** `src/refmatrix/daemon.py` stop path / `graceful_stop`
- **Root cause:** **Diagnosed and measured (green-t03, T0.3, 2026-11-15):** shutdown waits out the startup model warm-up. `_close_workers` → `WorkerClient.retire()` blocks on the worker `_lock` that the warm thread holds for the whole cold load; retire's `timeout=2.0` bounds only the close after the lock. Quiet A/B, 3 each: a stop during warm-up 5.02 / 5.48 / 5.54 s, after warm 1.88 / 1.89 / 1.92 s; `rmxd.log` shows each worker "closed" in the second of its "warm in". The sweep's window had embed loads of 9.1 s / 5.6 s, so embed + rerank warm-up exceeded the 10 s grace; why loads were slow then is not measured
- **Fix:** T0.3 (L161): `retire()` does not wait on the warm lock — a stop during warm-up ends within a bound independent of warm-up time (the warm is abandoned or the lock acquired with the retire timeout); RED by red-t03 first (a stop during an artificially slow warm-up completes within the bound), GREEN by green-t03
- **Status:** fixed: `e8277d4` (L161) + the L177 fold; merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** daemon, shutdown, load, bug-231
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-270 {#bug-270}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** `tests/test_catalog_measure.py`'s fixture `bytes_hook` indexes `(0,100,300)[ix]`; under load `measure_catalogs` reruns a noisy rehearsal batch, `ix` reaches 3 and the test fails with `IndexError: tuple index out of range` (T0.3 base sweep, the only bug-130 failures seen: L3 1/9, L5 1/9)
- **Files:** `tests/test_catalog_measure.py`
- **Root cause:** a test fixture sized for the no-rerun path
- **Fix:** a test fix by T0.3's RED author (L157); bug-130's own mechanism was not reproduced in 22 trials
- **Status:** fixed (`350fdfd8`; L420 triage 2026-12-01: 350fdfd8)
- **Tags:** tests, flaky, bug-130
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-271 {#bug-271}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** Every daemon start logs `<unknown>:11: SyntaxWarning: "|" is an invalid escape sequence` to `.refmatrix/daemon.stderr.log` (seen since at least 2026-11-14)
- **Files:** `tests/test_grep_stdin_dialect.py` (module docstring, line 11)
- **Root cause:** the daemon's ingest parses test files; the docstring quotes the GNU BRE escape `a|b` in a non-raw string, which Python 3.14 warns on (an error under `-W error`)
- **Fix:** the docstring is now raw (`r"""`); found by the 2026-11-15 test audit's AST scan
- **Status:** fixed (dev master, not deployed)
- **Tags:** tests, ingest, python-3.14
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-272 {#bug-272}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** Stop-path race (green-t03's self-audit Q6, T0.3 `041e3ab`): the daemon's warm thread passes its `_stop_began` check just before the shutdown event is set, then creates a reranker client after `_close_workers` has already read that worker slot as empty; the client's model process is not retired and lives until the daemon process exits
- **Files:** `src/refmatrix/daemon.py` (warm thread, `_close_workers`, `_model_client`)
- **Root cause:** a check-then-act window between the warm thread's stop check and the shutdown's read of the worker slots; predates bug-269's fix (`e8277d4`), which narrowed the warm path but did not close it
- **Fix:** bsd-t03 r1 (M1, code reading): reachable in production and wider than first stated: `new_model_client`'s shared probe (`client.info(timeout=PROBE_TIMEOUT_S=45)`, `recall.py:305`) runs between the check and the assignment, so a mute hub makes the window up to 45 s and a probe failure loads an unretired PRIVATE worker; the EMBED role has the same race with no `_stop_began` check at all. Harm: one transient model process (6-33 s, ~610 MB). Fold (L177): in `_model_client`, after the slot assignment, `if self._stop_began()`: retire the client and raise, so either `_close_workers` sees the client or the recheck sees the event
- **Status:** fixed: the `_model_client` post-assignment recheck (both roles, L177); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** daemon, shutdown, race, models
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-273 {#bug-273}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** `scripts/lane-mini.sh` with a log name containing `/` reports "mini-lane: checkout failed", exit 2 (red-t02, 2026-11-15)
- **Files:** `scripts/lane-mini.sh`, `scripts/lane-local.sh`
- **Root cause:** the log name is used as a path component (`mktemp -d ~/lane/runs/<name>.XXXX`, the `refs/lane/<name>` ref, `~/lane/logs/<name>.log`); a `/` makes mktemp and `git worktree add` fail
- **Fix:** the name is flattened (`/` and space → `-`) at the top of both scripts
- **Status:** fixed (dev master)
- **Tags:** lanes, scripts
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-274 {#bug-274}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** `tests/test_bug253_dev_bin.py::test_a_child_run_through_the_helper_runs_this_checkouts_code` fails in the mini lane only: it reads an empty `code:` value although the child ran the lane checkout's code (bsd-t02 confirm-lite, 2026-11-15, `a7b30b3`)
- **Files:** `tests/test_bug253_dev_bin.py` (`:153`)
- **Root cause:** `rmx version -v` (rich) wraps the long lane checkout path onto the next line; the test reads only the line that starts with `code:`; local clone paths are short enough not to wrap, so it never showed
- **Fix:** the child runs with a wide `COLUMNS` (green-t02, before T0.2 merges)
- **Status:** **fixed `b0d5eabf`** (T0.2 merge, 2026-11-15; verified on merged master, 83 passed). Before: open
- **Tags:** tests, lanes, rich-wrap
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-275 {#bug-275}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** Hub bus → `notifications/claude/channel` push did not reach Claude Code 2.1.325 in a 2026-11-15 probe: headless `claude -p` and an interactive session under `screen`, both launched with `--channels server:refmatrix --dangerously-load-development-channels server:refmatrix`, the dev-channel dialog confirmed, the server in a project `.mcp.json`, `REFMATRIX_CHANNEL_PATTERNS=agent:probe-*`; the bus held the messages (`#551067f1543f`, `b157baa2cda4`) and both agents reported NONE. The startup panel showed `server:refmatrix · server: entries need --dangerously-load-development-channels` although the flag was given
- **Files:** `src/refmatrix/mcp.py` (`_channel_loop`), Claude Code client
- **Root cause:** diagnosed from the docs 2026-11-18 (code.claude.com/docs/en/channels.md, channels-reference.md, mcp.md; not yet re-probed): (1) the probe passed `--channels server:refmatrix` WITH `--dangerously-load-development-channels server:refmatrix`; the bypass is per-entry and a bare `server:` entry is accepted only by the dev flag, so the `--channels` entry was refused (the panel's message); (2) `-p` ignores the dev flag, so the headless half could not register; (3) NOT the cause: the v2 runtime's refusal of servers negotiating MCP 2026-07-28 (`mcp.py` answers `PROTOCOL_VERSION = "2024-11-05"`). The flags are absent from `claude --help` by design during the preview
- **Fix:** **re-probed 2026-11-18, push works end to end on 2.1.327**: an interactive session in a scratch project (`.mcp.json`: `rmx mcp`, `REFMATRIX_CHANNEL_PATTERNS=agent:probe-275`) launched with `--dangerously-load-development-channels server:refmatrix` ALONE showed 'Channels (experimental) messages from server:refmatrix inject directly in this session'; `rmx bus pub agent:probe-275 …` (`#2e2d214073c7`) arrived as `← refmatrix: …` and the session answered on the bus (`#c90440edb494`). A fourth trap seen on the way: the project MCP prompt 'New MCP server found' DEFAULTS to 'Continue without using this MCP server'. No code change: the procedure is the fix (dev flag only, interactive, the server approved). bug-288 (the echo) found in the same probe
- **Status:** fixed (procedure; no code change)
- **Tags:** mcp, channels, bus
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-276 {#bug-276}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** 31.5 injection capture changes the hook's exit status (bsd-315 r1 S1, 2026-11-15): a lone-surrogate prompt (`\ud800` in the JSON envelope) raises `UnicodeEncodeError` at `telemetry.py:2335` `prompt.encode("utf-8")` (capture off exits 0, on exits 1); a capture dir at 0o300 raises at `telemetry.py:2226` `os.listdir` (scan-prompt exits 1 with a traceback, payload unchanged; `rmx telemetry --context` exits 1, losing the `capture:` line)
- **Files:** `src/refmatrix/telemetry.py` (`write_capture`, `_capture_day_files`), `src/refmatrix/cli.py` (scan-prompt, `_RecallCall` pack path)
- **Root cause:** the writer's promise "never raises on an I/O failure" is kept only for `OSError`; the listdir catches only `FileNotFoundError`; the recall `--pack` hooks carry no `|| true`
- **Fix:** fold (L178): `errors="surrogatepass"` on hash/encode; `OSError` on the listdir counted `list_failed`; one guard around `write_capture` at both call sites (`capture_failed` errors line + one stderr line, exit unchanged)
- **Status:** fixed: `83125cc` (green-315), merged `655fad9f`; RED nodes seen failing at `51bbdfb`, mutations killed (red-315 round 2)
- **Tags:** telemetry, capture, hook, exit-status, unicode
- **Prior:** `task-31.5-scan-prompt-block-measure#r0-6-list` / brief / salience-miss
- **Seen:** 1 · family generated-config · guard -

### bug-277 {#bug-277}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** 31.5 R2.0: an unchanged composite is re-sent (bsd-315 r1 S2, P2, 2026-11-15): after `the` and `buigger` join a topic, the identical `Members:` line is delivered again and recorded `delivered`, not `suppressed_unchanged`
- **Files:** `src/refmatrix/composite.py:144-145` (signature), `:213`/`:277` (`_printable_members`)
- **Root cause:** the "unchanged" signature hashes `t["members"]`, which still includes the stopword/typo members the render now hides
- **Fix:** fold (L178): the signature covers each topic's printable members
- **Status:** fixed: `83125cc` (green-315), merged `655fad9f`; RED nodes seen failing at `51bbdfb`, mutations killed (red-315 round 2)
- **Tags:** composite, injection, dedup
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard -

### bug-278 {#bug-278}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** Daemon stop is unbounded while a hub-shared model call is in flight (bsd-t03 r1 B1, 2026-11-15; measured: `_close_workers took 5.50s` against a 6 s in-flight call on a mute hub socket): `SharedWorkerClient.close` ignores its timeout and takes the lock `call()` holds, so a stop waits up to `SHARED_OP_TIMEOUT_S` = 45 s per role, 90 s for both: past the 45 s grace and launchd's ExitTimeOut (SIGKILL)
- **Files:** `src/refmatrix/modelsrv.py:170-171`, `:201`; `src/refmatrix/daemon.py:1176` (`_close_workers`)
- **Root cause:** bug-269's fix gave `retire(abandon_in_flight=)` to the private worker class only; the shared client (the normal hub-up state) kept a blocking `close()`
- **Fix:** fold (L177 as amended by L180): the shared client connects per call, holding no socket or lock across calls; `retire` shuts down any in-flight socket (the call ends at once) and refuses a reconnect; `_close_workers` retires both classes, no blocking `close()`
- **Status:** fixed: per-call `SharedWorkerClient` (L180), A2/R2 pinned (L181); merged `c42a2b04` (T0.3 + 29.4c; bsd-t03 r1 + confirm-lite GO; merged-master verify on the mini 2865 passed, 1 failed = bug-281)
- **Tags:** daemon, shutdown, models, hub, sigkill
- **Prior:** `impression_bsd_quoted_line_sibling#root` / not-reached / retrieval-miss
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-279 {#bug-279}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** Mini test lane: a 163-file verify set (green-315, L178) ERRORs every test from ~65% and pytest dies in sessionfinish with `OSError: [Errno 24] Too many open files`, printing no summary or E lines
- **Files:** `scripts/lane-mini.sh`
- **Root cause:** the mini's `rmxtestN` logins get launchd `maxfiles` soft 256 (hard unlimited); this workstation's slots get 1,048,576, so a set that passes locally exhausts the mini slot
- **Fix:** the lane raises its own soft limit (`ulimit -n 65536`, exit 2 with a message if refused) and prints `nofile=` in the log header; checked on rmxtest2@mini: `nofile=65536`, 3 passed
- **Status:** fixed
- **Tags:** lane, mini, ulimit, test-infra
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-280 {#bug-280}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** `scripts/lane-mini.sh`: the ssh session to `rmxtest2@mini` stayed open ~1 h after the remote run ended (16:40; log complete, ending `exit 1`; no rmxtest2 test process left), so the caller blocked; green-315 fetched the log with scp and killed the ssh (2026-11-15, `315-l178-green-verify-r2`)
- **Files:** `scripts/lane-mini.sh`
- **Root cause:** measured by the lead 2026-11-15 (second sighting, red-315's `315-l178r2-verify-e7bb081`; four clients stuck 1.7-4.5 h): on the mini no sshd session remained for any of them (remote runs finished, logs complete), while here all four sat `ESTABLISHED` (`lsof`): half-open TCP, and the client had no `ServerAliveInterval` to notice a dead peer. The fd-holding-descendant suspect was wrong. Why the connections dropped is not known (one client was bound to a different local IP, .139 vs .129: an interface switch is a guess, not shown)
- **Fix:** `SSH` gains `ServerAliveInterval=15`, `ServerAliveCountMax=4` (~60 s to give up); on ssh exit 255 the lane takes pytest's verdict from the copied log's `exit N` line, else exit 5 "RUN STATE UNKNOWN"; the script is replaced atomically (running copies keep their inode); the four stuck clients were killed and their lane scripts copied their logs
- **Status:** fixed (the drop's cause open; third sighting 2026-11-16 on rmxtest1, `t03-merged-master-verify`: the fix took the exit from the log, no hang)
- **Tags:** lane, mini, ssh, hang, tcp
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family test-isolation · guard -

### bug-283 {#bug-283}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** `scripts/lane-mini.sh` consumes the CALLER's stdin: red-315's mutation driver, looping over a list on stdin, stopped after its first entry (M2-1a) because the lane's ssh read the rest (2026-11-15)
- **Files:** `scripts/lane-mini.sh`
- **Root cause:** the reachability `ssh … true`, the `git push` over ssh and the `scp` inherited the caller's stdin; ssh reads stdin by default
- **Fix:** `-n` on the reachability ssh, `</dev/null` on the push and the scp (the run's own ssh reads only its heredoc); proven: `printf 'a\nb\nc\n' | { lane-mini.sh …; cat; }` left `a b c` with the fix and nothing with the previous script
- **Status:** fixed
- **Tags:** lane, mini, ssh, stdin
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-284 {#bug-284}

- **Opened:** 2026-11-15
- **Release:** ~0.85.0
- **Symptom:** `tests/test_docs_generated.py::test_hooks_table_section_equals_its_render` and `::test_check_mode_reports_drift_and_apply_fixes_it` fail on master: README's generated hooks table says `rmx focus summarize --promote --timeout 5`, the code renders `--timeout 8` (found by the lead's 31.5 merged-master verify, `ba74fe5f`, 2026-11-15)
- **Files:** `README.md` (`hooks-table` section), `src/refmatrix/hooks.py`
- **Root cause:** `c1647c3a` (the Stop-hook promote bound 5 s → 8 s, a lead commit) changed `hooks.py` without running `scripts/gen-cli-tree.py`; its verify ran only the hooks tests, not the generated-docs test (`feedback_family_list_misses_generated_checks`, again)
- **Fix:** `scripts/gen-cli-tree.py` regenerated the section; `--check` clean
- **Status:** fixed
- **Tags:** docs, generated, hooks, lead-slip
- **Prior:** `feedback_family_list_misses_generated_checks#rule` / injected / check-gap
- **Seen:** 1 · family generated-config · guard -

### bug-285 {#bug-285}

- **Opened:** 2026-11-15
- **Release:** 0.85.0
- **Symptom:** A `<session>.pre.json` whose `graph` is not a JSON object (e.g. `[]`) skips `focus_graph_problem` (`isinstance(pre.get("graph"), dict)` is false) and `pre_prompt_state` falls back to the live state WITHOUT saying it; a wrong-shaped OBJECT is said once (bug-268). Found by red-315 writing the L178 snapshot-fallback test (2026-11-15)
- **Files:** `src/refmatrix/stm.py` (`pre_prompt_state`)
- **Root cause:** the shape check runs only inside the `isinstance(…, dict)` branch
- **Fix:** fixed: a non-dict snapshot `graph` in a close-enough `pre.json` goes through `_say_corrupt` and the live state like a wrong-shaped object (2026-11-18, `d9ca8031`; test: `test_injection_capture.py::test_a_corrupt_snapshot_graph_falls_back_to_the_live_state` parametrized `[]`/`5`)
- **Status:** fixed
- **Tags:** silent-failure, stm
- **Prior:** `bug_registry#bug-268` / brief / salience-miss
- **Seen:** 1 · family silent-failure · guard -

### bug-286 {#bug-286}

- **Opened:** 2026-11-15
- **Release:** -
- **Symptom:** In a DAEMONLESS process, concurrent calls on one `SharedWorkerClient` (possible since bug-278's per-call fix removed the lock across I/O): one call's timeout sets `_alive = False`, the next caller's rebuild in `recall._process_embed_client` (recall.py:590-601) calls `cached.close()`, now `retire(abandon)`, which shuts down the OTHER calls still in flight (bsd-t03 confirm-lite M1, code reading, 2026-11-16)
- **Files:** `src/refmatrix/recall.py` (`_process_embed_client`), `src/refmatrix/modelsrv.py`
- **Root cause:** before bug-278 the client lock serialized those calls; the rebuild's close now abandons in-flight work
- **Fix:** open: the rebuild retires without abandon (`retire(timeout=2.0)`); reachable only when a daemonless process (MCP / verb C4a branch) embeds concurrently; candidate for W1, where the daemonless client changes anyway
- **Status:** withdrawn: never reproduced; reopen if a daemonless embed aborts another call's in-flight request (L577, 6b-withdraw-pass)
- **Tags:** models, concurrency, daemonless
- **Prior:** `impression_bsd_ledger_2026_11_11_13#imp-default-reaches-every-caller` / not-reached / retrieval-miss
- **Seen:** 1 · family daemon-concurrency · guard -

### bug-287 {#bug-287}

- **Opened:** 2026-11-18
- **Release:** ~0.85.0
- **Symptom:** `scripts/agent-isolated.sh`: after Claude Code updated (2.1.327), both isolated agents launched on 2026-11-18 sat on first-run screens ("Press Enter to continue" security notice; "Syntax theme") and the start prompt, typed by the launcher, was lost; the agents idled at an empty input box
- **Files:** `scripts/agent-isolated.sh`
- **Root cause:** the start-up loop answered only the folder-trust prompt and "Enter to confirm"; an update re-shows the onboarding screens, which it did not recognise, so it broke out on a later screen's text and typed the prompt too early
- **Fix:** the loop also presses Enter on `Press Enter to continue`, `Syntax theme`, `Choose the text style`; the two stuck agents were stepped through by hand and the prompt re-typed
- **Status:** fixed
- **Tags:** isolated-agents, tmux, claude-code-update
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-288 {#bug-288}

- **Opened:** 2026-11-18
- **Release:** -
- **Symptom:** The MCP channel bridge echoes a session's own bus publications back into it: in the bug-275 re-probe (2026-11-18) the session replied with `rmx_bus_pub` to `agent:probe-275`, the channel its bridge subscribes to, and its own reply arrived as a new `← refmatrix:` message and started another turn (stopped by the lead after one echo)
- **Files:** `src/refmatrix/mcp.py` (`_channel_loop`, `_channel_patterns`)
- **Root cause:** the bridge forwards every message on its patterns, including ones this MCP server's session published; nothing tags or filters 'from self'
- **Fix:** open: the bridge drops messages whose `from` is this session's own agent id (or the server tags its own publications and skips them); a lead→agent channel is one-way by convention (`agent:<label>` in, replies on `lead:<label>`); A1 picks it up
- **Status:** closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: rmx mcp channel bridge retired (G4, 24.8))
- **Tags:** mcp, channels, bus, loop
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-290 {#bug-290}

- **Opened:** 2026-11-18
- **Release:** 0.85.0
- **Symptom:** The sandbox leak gate (bug-229) fails a test session intermittently with a leaked `python -m refmatrix.embed_worker --role embed` spawned by `tests/test_deferrals_clean.py::test_op_embed_reports_degraded_rows_to_its_caller` (task 6.1, `1f65b0d8`): 66 passed, exit 1 (green-t04's `t04-green-fold` at `d380d9ca`; also in red-t04's base runs and the M4.6 run; absent in an earlier run at `578b48ea`)
- **Files:** `tests/test_deferrals_clean.py`
- **Root cause:** the test runs `_op_embed` on a bare `Daemon(root)`; `d._embedder()` spawns a private embed worker and the test never closes it (`d._close_workers()`); whether the leak gate sees it depends on the worker's start-up timing, hence intermittent. Its siblings (`test_op_embed_reports_no_degradation_for_healthy_memories`, the new R4.6 cancel test) share the shape
- **Fix:** red-t04 `0038f810` (T0.4 fold): a `bare_daemon` fixture whose teardown calls `Daemon._close_workers()` before closing the store, used by all three bare-Daemon `_op_embed` tests; lane-mini at `0038f810`: 95 passed, no leak line, then `test_deferrals_clean.py` 3 more times (23 passed each, 0 leaks; before the fix the leak showed in 4 of 8 single runs) (the leak was intermittent: one clean run supports the fix; the mechanism, the worker retired at teardown, is the evidence)
- **Status:** fixed (merged `21728dac`)
- **Tags:** tests, leak, embed-worker, sandbox
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-292 {#bug-292}

- **Opened:** 2026-11-18
- **Release:** 0.85.0
- **Symptom:** `tests/test_tmp_root_census.py::test_the_tree_holds_no_tmp_root_outside_the_allow_list` fails on master: `tests/test_injection_capture.py::_new_base` (`mkdtemp(prefix='cap.', dir='/tmp')`) and `tests/test_stm_composite_members.py::make_store._make` (`prefix='mem.'`) put test roots under `/tmp` outside the sandbox (found by the lead's T0.4 merged-master verify, `c073a9e3`, 2026-11-18)
- **Files:** `tests/test_injection_capture.py`, `tests/test_stm_composite_members.py`
- **Root cause:** 31.5 (merged `655fad9f`) added both roots; its merged-master verify set (importers of the changed modules) did not include the census test, so master has been red on it since (a lead slip of bug-284's class: a hand-picked verify set misses a repo-wide guard)
- **Fix:** both roots move to `rmx_sandbox.short_root(prefix)` (task-29.4 #r5)
- **Status:** fixed: red-t04 `d40e6772` (census RED at `c073a9e3` naming both roots; after: 90 passed on lane-mini), merged to master
- **Tags:** tests, tmp-root, census, lead-slip
- **Prior:** `feedback_family_list_misses_generated_checks#root` / injected / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-293 {#bug-293}

- **Opened:** 2026-11-19
- **Release:** 0.85.0
- **Symptom:** `PytestUnhandledThreadExceptionWarning: Exception in thread Thread-143 (one)` … `BrokenPipeError: [Errno 32] Broken pipe` at `tests/test_rerank_budget_real_clients.py:443` (`send_frame` in the stub models server's per-connection thread), during `test_a_header_that_eats_the_budget_sends_no_rerank`; the test passes (seen in `t03-l181.log`, `t03-merged-master-verify.log`, `t1-0b-merged-verify.log`, 2026-11-16..19)
- **Files:** `tests/test_rerank_budget_real_clients.py`
- **Root cause:** the stub server's `one()` catches failures of `recv_frame` but not of `send_frame`: when the client under test gives up on its budget and closes the socket while the stub sleeps `_info_delay`, the reply write raises in a daemon thread nobody joins, so the failure surfaces only as a pytest warning
- **Fix:** `one()` treats an `OSError` on `send_frame` as the client hanging up (return), and the test asserts the hang-up was seen (the budget path closes the connection) rather than letting it pass silently; test-side only, FIXED in `b8ba605a`: `_RawHub.one()` counts an `OSError` from `send_frame` in `hangups` and returns; the test asserts `hangups >= 1` and runs with `error::pytest.PytestUnhandledThreadExceptionWarning`, seen RED at base first
- **Status:** fixed
- **Tags:** tests, stub, thread, warning, rerank-budget
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family test-isolation · guard -

### bug-294 {#bug-294}

- **Opened:** 2026-11-19
- **Release:** 0.85.0
- **Symptom:** `tests/test_plan4_remedy.py::test_relaunch_fleet_relaunches_every_supervised_store` fails when run inside the isolated agent's tmux (local rmxtest1, 2026-11-19, before and after T1 item 3): `AssertionError: assert ('b/.refmatrix' in 'relaunched \n/private/tmp/pytest-of-rmxtest1/…/a/.ref\nmatrix  relaunch verif…skip \n/private/tmp/pytest-of-rmxtest1/…/b/.ref\nmatrix (not supervised)\n')`; passes on the mini lane (131 passed at `465608ed`)
- **Files:** `src/refmatrix/cli.py` (`hub relaunch-fleet` output), `tests/test_plan4_remedy.py`
- **Root cause:** `rmx hub relaunch-fleet` prints store paths through rich, which wraps them at the terminal width: in a narrow tty (tmux pane) with a long `tmp_path` the path is split mid-word (`.ref\nmatrix`), so the test's substring check fails, and a user copying the path from the output gets a broken one. The test's result depends on the caller's terminal width
- **Fix:** print store paths unwrapped (`soft_wrap=True` / `overflow="ignore"`, or plain `click.echo`) in `relaunch-fleet`, and check the other rich path printers in `cli.py` for the same; the test pins a narrow width (`COLUMNS=40`) so it fails today wherever it runs **Fixed 2026-11-23 at `8a554e08`**: `hub relaunch-fleet` and `hub status` print store paths with `soft_wrap=True`; both tests pin `COLUMNS=40`. Other path printers checked: `hub launchctl status`, `daemon status` (short single-token paths, not a failing case); no `daemon list` command exists.
- **Status:** fixed
- **Tags:** cli, rich, wrapping, terminal-width, test-env
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-295 {#bug-295}

- **Opened:** 2026-11-19
- **Release:** 0.87.0
- **Symptom:** (latent; found by green-t05 at T0.5 L189, 2026-11-19, no live sighting) a caller-supplied `plan=` to `rmx_memory` brief whose clusters list rows outside the brief's corpus (e.g. saved `brief/*` rows from a dry-run `memory_compile` plan) yields a `corroborated` brief whose evidence and member count include those rows
- **Files:** `src/refmatrix/brief.py` (`corroborated`); GATE MB1d: `src/refmatrix/daemon.py` (`_op_memory_brief`, unchanged)
- **Root cause:** after L189, `_plan_unplaced` and `singleton` read only the brief's own corpus, but `corroborated` still takes every cluster member the plan lists; the compile path is immune since its plan excludes `brief.EXCLUDE_MTYPES`, so only a hand-built or dry-run caller plan reaches it (verb / MCP; the CLI cannot pass a plan)
- **Fix:** `corroborated` takes the brief's corpus as a REQUIRED keyword (`corpus=rows`, the set `_plan_unplaced` and `singleton` read), drops cluster members outside it, and applies `min_members` / `min_dates` to the filtered members (`1df1ea5c`). The op's `exclude_mtypes=brief.EXCLUDE_MTYPES` is now pinned by a store with an EMBEDDED saved `brief/singleton` row (vector written with `upsert_vector`, no worker faked): without the exclusion the op's plan pairs it with `lone-0` and `lone-0` stops being a singleton (MB1d killed, GATE t05-c2-MB1d). RED `066d025c`; mutations a/b/c each fail a test ([[impl-fix-bug295-brief-corpus]])
- **Status:** fixed `a0f2c72c`
- **Tags:** brief, one-corpus, caller-plan, corroborated
- **Prior:** `task-26.6-compile-subject-hygiene#rm-one-corpus` / read / salience-miss
- **Seen:** 0 · family memory-session · guard `tests/test_brief_real_daemon.py::test_a_caller_plans_subject_counts_only_the_briefs_corpus`, `::test_the_compiling_ops_own_plan_never_holds_an_embedded_saved_brief`

### bug-296 {#bug-296}

- **Opened:** 2026-11-19
- **Release:** 0.85.0
- **Symptom:** `tests/test_wallclock_census.py` fails on master after the T1 item-3 merge (`465608ed`): the bound `test_plan4_remedy_r2.py::test_foreground_start_refuses_a_busy_daemon_without_reaping_it::time.monotonic() - t0 < 15.0` is not in `tests/wallclock_allow.json`, and that file's legacy entry `… < 4.0` names an assert that no longer exists (found by green-s1's S1 full-suite shards, 2026-11-19; same E line at base `1fadfb61`)
- **Files:** `tests/test_plan4_remedy_r2.py`, `tests/wallclock_allow.json`
- **Root cause:** the item-3 isolated agent rewrote the test through `serve_foreground` in a subprocess and changed its elapsed bound; the lead's merged-master verify set (`t1-item3-merged-verify.log`, 131 passed) carried the five repo guards but not the wall-clock census: a third lead verify-set slip of bug-284/bug-292's class
- **Fix:** the elapsed upper bound is dropped (the subprocess's `communicate(timeout=20)` is the hang guard, wall-clock class A; elapsed goes in the failure message) and the stale legacy entry deleted (the list only shrinks); the lead's guard set gains `test_wallclock_census.py`, `test_budget_outcome_census.py`, `test_verb_parity.py`, `test_bug212_r4_red.py`
- **Status:** fixed `56c0a1b5` (the 9-guard set + `test_plan4_remedy_r2.py` on the mini: 394 passed, `bug296-verify.log`)
- **Tags:** tests, wallclock-census, lead-slip, verify-set
- **Prior:** `bug_registry#bug-284` / read / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-297 {#bug-297}

- **Opened:** 2026-11-19
- **Release:** -
- **Symptom:** On the Mac mini lane, at base `1fadfb61` and at S1 GREEN `56a7ee04` alike (green-s1's full-suite shards, 2026-11-19): 11 `tests/test_bug179_anchor_parity.py` cases, `tests/test_gmd_lint_requires_version.py` and `tests/test_lint_gmd_memdir_fallback.py` (dangling-doc errors) fail, and `tests/test_grep_argv_order_e2e.py` / `test_grep_fixed_and_file_lists` exit through a SkipGate ("needs rg") — **also the LOCAL lane** (`lane-local.sh`, 2026-11-26, fix-impidx at `73bb85a3` and master `ec0f8f66`): `test_the_repo_scope_is_clean_under_the_stricter_gate`, 1,378 dangling-doc errors on memory ids, E lines byte-identical at base; passes as tholley — **2026-11-29, the mini back:** its two causes split. (a) 6 `test_bug179_anchor_parity` cases (`upstream GMD repo not found at /Users/rmxtest1/claude_tools/gmd`): the lane accounts had no gmd checkout; fixed on the mini (bare mirror `/Users/Shared/rmx-lane/gmd.git`, cloned to `~/claude_tools/gmd` for rmxtest1-3; 13 failed → 7, log `mini-bug297-gmd`). The local slots had none either; `scripts/lane-gmd-sync.sh` now gives all seven local slots and the mini's three accounts one (same day): the three files are 7 failed / 68 passed on both lanes (`local-bug297-gmd`, `mini-bug297-gmd`). (b) the other 7 (dangling-doc on memory ids) are the lane user having no memory dir: `devtree`-tier tests, which a lane cannot pass by design. Not the interpreter: with `python3` = 3.14 on the lane's PATH (`e5fb908a`) the same 13 failed (`mini-bug297-recheck`)
- **Files:** the mini lane environment; those test files
- **Root cause:** the mini's `rmxtestN` users have no `~/claude_tools/gmd` upstream lint tree, no project memory dir, and no `rg`, so tests that need them fail rather than being gated; the lane is not yet a faithful copy of the workstation's tooling (T0.9 c)
- **Fix:** T0.9 (c): provision the mini lane with the gmd tree, a fixture memory dir and `rg`, or gate each test on its named tool with a SkipGate that the release gate counts; until then these are compared by E line against base on the same lane
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: lane-gmd-sync.sh exists; named tests gone)
- **Tags:** tests, mini-lane, environment, t0.9
- **Prior:** `bug_registry#bug-155` / read / check-gap
- **Seen:** 2 · family test-isolation · guard -

### bug-299 {#bug-299}

- **Opened:** 2026-11-23
- **Release:** 0.85.0
- **Symptom:** A plain `pytest --collect-only -q` (no path) collects 5370 tests in 379 files, then stops on 1 collection error: `tests/fixtures/suite_health/case_killed_mid_test.py` → `ModuleNotFoundError: No module named 'suite_health_support'` (found by red-294a's R0 at `33825985`, 2026-11-23)
- **Files:** `tests/fixtures/suite_health/case_killed_mid_test.py`; no `[tool.pytest.ini_options]` in `pyproject.toml`
- **Root cause:** the fixture's name ends in `_test.py`, pytest's second default collection pattern, so a bare run collects a fixture meant to be run only by the suite-health tests; every lane run passes an explicit file list, so none saw it, but the release gate's full-suite command and any plain `pytest` do
- **Fix:** `41b107fa` (29.4a GREEN): the fixture is renamed `case_killed_mid_run.py` (its one reference in `tests/test_daemon_reaper.py` follows), and `pyproject.toml` gains `[tool.pytest.ini_options] norecursedirs` = pytest's defaults + `fixtures` + `sandbox_site`, so a stray `test_*.py` under either is not collected either. Pinned by `tests/test_suite_tiers.py::test_no_fixture_file_matches_pytests_default_test_patterns`, `::test_norecursedirs_keeps_a_planted_test_file_out_of_the_plain_collection` and `::test_plain_collection_is_clean_and_every_item_carries_its_files_tier_marker` (a bare `--collect-only` exits 0)
- **Status:** fixed `41b107fa`
- **Tags:** tests, collection, fixtures, 29.4a
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard -

### bug-300 {#bug-300}

- **Opened:** 2026-11-23
- **Release:** 0.85.1
- **Symptom:** `rmx memory recall --fuse` is a no-op on the LongMemEval store: `recall` and `recall-fuse` rankings are byte-identical for 120 of 120 questions (T0.6 run, 0.84.0, 2026-11-24, `results/rank-recall*.json`); `store.content_rank(terms, kinds=['memory'])` returns [] for 40 of 40 questions probed
- **Files:** `src/refmatrix/recall.py` (`hybrid_memory_recall`), `src/refmatrix/store.py` (`content_rank`), memory ingest (GMD → `mentions`)
- **Root cause:** the flag DOES run (live store: hits carry `fused: True` and the order changes), but the BM25 leg only sees a memory entity's own `mentions` edges, which hold its title and tag words (live: ~18 per memory, e.g. `feedback_lsof_the_stuck_process` → re_reasoning, inspecting, stuck, hang…); body words hang off the GMD block nodes (`kind=concept`), which `kinds=['memory']` filters out. LongMemEval memories are titled by session id, so their mentions are `session`, `longmemeval` and ids (79,042 links / 19,829 memories) and the symbolic leg never matches; RRF over the dense list alone keeps dense's order. The earlier 'fusion wins recall' result (memory-recall eval) rode on descriptive titles. Consequence: T0.6's `recall-fuse` rows are dense rows, and `recall-fuse-rr` differs from `recall-rr` only by the hybrid's wider dense pool, not by fusion
- **Fix:** lead's lead lines, for a ruling: (a) `content_rank` for memories also scores the block concepts' postings and maps them to their memory (the body becomes searchable); or (b) report fusion as `symbolic leg empty` in the recall result and the harness when `content_rank` returns [], so a no-op fuse is said, not silent. T0.6 labels the fuse rows as such (no fusion claim)
- **Status:** fixed (merged `09175133`, 2026-11-24; GREEN `a5887fd8` + L209 fold `8cd15f00`; merged-master verify 968 passed)
- **Tags:** recall, fuse, bm25, memory, gmd-blocks, longmemeval, silent
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-301 {#bug-301}

- **Opened:** 2026-11-23
- **Release:** ~0.85.0
- **Symptom:** `terms.content_terms` keeps punctuation on tokens: `'How long is my daily commute to work?'` → `['long','daily','commute','work?']`, `'is the grep (backstop) ok, really?'` → `['grep','(backstop)','ok,','really?']` (lead's probe on deploy 0.84.0, 2026-11-24)
- **Files:** `src/refmatrix/terms.py` (`content_terms`)
- **Root cause:** whitespace split with no punctuation strip, so the last word of every question (and any bracketed or comma-trailed word) never resolves to its concept; it reaches every `content_rank` caller (`rmx context` natural-language queries, `memory recall --fuse`, scan)
- **Fix:** FIXED 2c337775: `content_terms` strips edge `?!,;:()[]{}"'` per token (internal `_`, `.`, `/`, `-` kept, leading `--` kept), test the three inputs above through `content_terms` and through `rmx context` on a fixture
- **Status:** fixed
- **Tags:** terms, tokenizer, bm25, context, recall
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard -

### bug-302 {#bug-302}

- **Opened:** 2026-11-23
- **Release:** ~0.85.0
- **Symptom:** The live dev store (a read-only copy, 2026-11-24) holds 3 GMD block nodes whose memory entity and file are gone: `impression_bsd_isolation_drops_the_suite#root`, `#the-pythonpath-trap`, `#how-to-apply` (found by red-b300's bug-300 R0)
- **Files:** `src/refmatrix/store.py` (`forget_memory`, `bulk_forget_memories`, `forget_by_selector`, new `_memory_block_rows` / `_purge_memory_blocks` / `purge_orphan_gmd_blocks`), `src/refmatrix/daemon.py` (`_op_memory_forget`, `_op_memory_dedup`), `src/refmatrix/cli.py` (`memory forget`, `memory bulk-forget`, `forget`, `memory dedup --orphan-blocks`), `src/refmatrix/verbs.py` (`memory` dedup `orphan_blocks`)
- **Root cause:** forgetting or removing a memory deletes the memory entity but leaves its GMD block nodes (`kind=concept`, `meta.doc` = the memory's name) and their edges: stale graph state that `rmx context` can still surface and that bug-300's body join must skip
- **Fix:** FIXED 9edfdbf1 + 21125243: every path that removes a memory row (`rmx memory forget` / op `memory_forget`, `rmx memory bulk-forget` / op `memory_bulk_forget`, `rmx forget` / op `forget` / `rmx_curate`; a log replay drops the blocks through their own tombstones) also purges the memory's block nodes, matched in the MEMORY's partition by exact name prefix `<name>#` (`substr`, re-checked in Python) or `meta.doc == name`, never a LIKE (`_` is a wildcard and memory ids contain it); a prefix row whose readable `meta.doc` names another doc is kept. Counted on `memory_blocks_purged`, returned as `blocks_purged` and printed (`forgot x and 3 GMD block node(s)`). Repair for blocks a pre-fix forget left: `rmx -p <memory partition> memory dedup --orphan-blocks --dry-run`, then without `--dry-run` (its own step: a plain `memory dedup` would also fold 403 body-term concepts on the live dev store, bug-317); on a read-only copy of the dev store it lists exactly the 3 orphans in partition `refmatrix`. Tests `tests/test_memory.py` (bug-302 group: forget through each CLI path, re-add not ranked by the old body, the LIKE trap with planted name-only and meta-naming rows, the repair dry-run first), each seen failing at the base; `test_b1_forgetting_the_memory_releases_its_anchors_to_the_purge` now builds the pre-fix state by purging the row alone. Live repair is a lead step (announced, backed up)
- **Status:** fixed
- **Tags:** memory, forget, gmd-blocks, stale-graph
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard -

### bug-303 {#bug-303}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** T0.6's `recall-rr` / `recall-fuse-rr` rows on LongMemEval were mostly NOT reranked: `recall-rr` equals `recall`'s dense top 50 on 86 of 120 questions, `recall-fuse-rr` equals `recall-fuse` on 72 of 120, while the artifact said `n_failed=0` (bsd-t06 r1 b-1, 2026-11-24)
- **Files:** `eval/production/longmemeval/run.py`
- **Root cause:** `memory recall --rerank` falls back to dense when its rerank probe gives up ("rerank skipped … hits unreranked", in the JSON `warnings`); `run.py` keeps only the ids and drops `warnings`, so a skipped rerank is counted as a reranked answer. The run used `--workers 4` against one shared rerank worker; the skip cause is not measured (the warning text was discarded)
- **Fix:** `run.py` records per-method `n_reranked` and the rerank warnings in `_meta`; the artifact test asserts `n_reranked == n_questions` for every `-rr` method; the two `-rr` methods are re-run (L196)
- **Status:** fixed (`cc6ea811`; L420 triage 2026-12-01: cc6ea811 run.py records n_reranked and rerank warnings)
- **Tags:** eval, rerank, silent-failure, longmemeval
- **Prior:** `impression_bsd_probe_timeout_leak#root` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard -

### bug-304 {#bug-304}

- **Opened:** 2026-11-23
- **Release:** 0.85.0
- **Symptom:** 29.4a `scripts/ptest.py --merge-gate`: a gate that FAILED with a NEW failure passes when run again (exit 0, "all open in the previous gate"), and so does a different merge carrying the same failure (bsd-294a r1 b-1, 2026-11-24, branch `task-29.4a-tiers-runner` at `1bb14a5b`)
- **Files:** `scripts/ptest.py` (`previous_gate`, `make_run_dir`)
- **Root cause:** `previous_gate` takes the newest `merge-gate-*` run with a summary as the baseline, including failed gates and the `merge-gate-<sha>.<ts>` copy `make_run_dir` moves aside; no test covered the carry-over (MX1, the gate never reads the previous run, survived all 69 RED tests)
- **Fix:** baseline = only a gate that PASSED and whose merge head is an ancestor of HEAD, never a moved-aside copy; 3 tests (L197)
- **Status:** fixed (29.4a fold `f639c6b2`, merged with 29.4a; bsd-294a confirm-lite CLEAN; single-condition tests `5c14d2b3`)
- **Tags:** test-runner, merge-gate, 29.4a
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-307 {#bug-307}

- **Opened:** 2026-11-23
- **Release:** 0.85.0
- **Symptom:** C1 (compaction-as-handoff, branch at `cbbe9e3f`, unreleased): the read gate, the pull marker and the handoff file are keyed by `session_id` only; subagents and teammates carry the lead's `session_id` plus an `agent_id`, so a gated lead denies every teammate's tool call (exit 2), a teammate's Read of the lead's file lifts the lead's gate and is logged as the lead's pull, and a subagent's own compaction arms the gate for the lead and all siblings; PreCompact also cuts a subagent's own summary to one line and hands it the lead's recall-state (bsd-cah r1 b-1, b-2, probe p5)
- **Files:** `src/refmatrix/hooks.py`, `handoff.py` (C1 gate, PreCompact, SessionStart compact)
- **Root cause:** nothing reads `agent_id` from the hook envelope; the spec and RED modelled one session per `session_id`
- **Fix:** gate, marker, pull and PreCompact/SessionStart handling key on (`session_id`, `agent_id`); an envelope with `agent_id` is never gated, never lifts or arms the lead's gate, and its compaction keeps Claude Code's normal summary (L202)
- **Status:** fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`)
- **Tags:** hooks, compaction, subagent, gate
- **Prior:** `bug_registry#bug-103` / not-reached / retrieval-miss
- **Seen:** 1 · family graph-consistency · guard -

### bug-308 {#bug-308}

- **Opened:** 2026-11-23
- **Release:** 0.85.0
- **Symptom:** C1 gate can trap a session: with `handoffs/` unwritable after the gate is armed (chmod 555, probe p4) the Read is allowed but `pulled` exits 1 and the gate stays, denying every call until the 24 h expiry; and the deny uses exit 2, also click's usage-error code, so a rollback `rmx` without the `handoff` command ("No such command 'handoff'", exit 2) blocks every tool including the Read (probe p7) (bsd-cah r1 b-3, s-1)
- **Files:** `src/refmatrix/hooks.py`, `handoff.py` (gate commands)
- **Root cause:** the gate's lift depends on a successful marker write, and a deny is signalled by a code any failure can produce
- **Fix:** unlink the gate before writing the marker; stand down when the dir is not writable; deny only by JSON `permissionDecision: deny` at exit 0, any other failure exits 1 (non-blocking) and allows (L202)
- **Status:** fixed (C1 fold `8daaa0aa`, confirmed by bsd-cah confirm-lite; merged `641401c4`)
- **Tags:** hooks, gate, never-trap, exit-codes
- **Prior:** `task-compaction-as-handoff#r3b` / brief / salience-miss
- **Seen:** 1 · family generated-config · guard -

### bug-309 {#bug-309}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** The Stop hook's turn-end promote (`focus summarize --promote --timeout 5`) hits its 5 s bound on 26% of 2,051 live runs (all time) and 62-69% of runs on 2026-11-19 and 2026-11-23 (green-cah's L203 read of the live `cli.log`, 2026-11-24); censored above 5 s **Measured 2026-11-24 (lead, live `cli.log` since 2026-11-23, n=136 Stop promotes at `--timeout 8`):** 72 timed out (8.04 s each), 64 finished (p50 ~120 ms) — bimodal. **70 of the 72 timeouts overlap a `rmx sync --since HEAD~1` > 1 s** (source `agent`: the git post-commit hook of the lead's own commits), against 5 of the 64 successes; those syncs ran 25-37 s for a 1-3 path commit (`sync.log`: `paths=1 +1 … semantic=True`). So the holder at the Stop timeout is the post-commit sync; the Stop hook's own async flush is not needed to explain them. Open: where a 1-path `sync_since` spends 30 s (no per-phase timing in `rmxd.log`) **Correction, same day (L211 measurement):** the post-commit syncs are WAITERS, not the holder: each logged `+0 ~0 -0 touched=0` (nothing to do). On a full-size COPY of the store, the flush path (`_sync_paths(semantic=True)`) for one GMD doc holds the writer 2.3-2.8 s (POP), 1.6-1.8 s (registry), 0.4-0.6 s (CLAUDE.md); the snapshot's 1.3 GB `cp -p` 0.33-0.41 s (APFS clone), CHECKPOINT ~0 s (`bug309-sync-measure.log`). Yet the daemon's 30 s learn-drain tick stalls 45-55 s around each timeout and every waiter (watch flush, post-commit sync, flush) finishes in the same second: an untracked holder of `_store_lock` for ~25-30 s. A 15-min 1 s root `py-spy dump` sample (823 dumps, 11:41-11:56, a commit and two Stop hooks inside) caught NO stall: post-commit sync 2.0 s, promotes 0.1 s; the one contended second was the session indexer's GMD ingest (1-2 s, minute :51). The daemon's flush-thread tick (30 s, ends in `_periodic_flush` under `_store_lock`) shows 45-480 s gaps in busy periods (2026-11-23 18:00-02:46, around restarts) and none after 11:28; nearly every gap ends with a `watch flush` line, which syncs under `_store_lock` (`daemon.py` ~3205) but logs only at its end, so holder vs waiter is not settled. Next: a 3-h 2 s sample (`spy309b`) to catch one in the act **Measured 2026-11-24 (lead, spy309b: py-spy dump of the live daemon every 2 s for 3 h, 4,432 dumps):** a `_fairlock` waiter (`daemon.py:297`) is present in 544 dumps (12%), in 27 episodes, the longest 44 consecutive dumps (~88 s); waiters are `_periodic_flush`, `_op_memory_add`, `_flush`, `_op_sync_since`, `_snapshot_catalog`. The holder is not untracked: it is the sync itself, in `ingest_gmd_paths` → `add_concept` → `upsert_entity` → `backend.execute`, one statement per concept (436 of 485 holder samples at `add_concept`), reached from `_op_sync_since` (post-commit, 290) and the watch `_flush` (177) and `flush_queue` (19). So the 25-37 s post-commit sync is a per-concept row-by-row upsert while re-ingesting a changed GMD file (bug-177's large-GMD re-ingest); the bulk path (`bulk_upsert_entity`) appears in 8 samples only. Raw dumps: session scratchpad `spy309b/`
- **Files:** `src/refmatrix/hooks.py` (Stop entry), `cli.py` (`focus summarize --promote`), the daemon's single writer
- **Root cause:** the promote waits on the store's single writer; the holders since Nov 19 are agent `rmx sync` runs (p50 31 s, p95 59 s, n=75); green-cah believes the Stop hook's own parallel async flush also collides, NOT measured. A timed-out promote is applied when the writer frees (proven once in a sandbox: `--timeout 2` against a 4-min sync), so the digest is deferred, not lost, unless the daemon dies first
- **Fix:** measure first: which writer holds the lock at each Stop timeout (the daemon's lock-holder record), and whether the Stop hook's own flush is one; then decide (order the Stop entries, or a promote queue); the memory-commit concern is the user's (L203). **Candidate fix, held here until measured (L205):** `_op_sync_files` / `_op_sync_since` hold `_store_lock` for the whole batch (`daemon.py:3631`, `:4099`), while ingest and the GMD bridge already yield every N units (`_partition_keeping_yield`); a sync that yields the same way lets every short writer in (Stop and PreCompact promotes included). Also measured with it: the six launchd session indexers (`com.refmatrix.session-indexer.*`, `StartInterval` 600, one per store) fire independently and overlapped 7-wide under load on 2026-11-24; staggering them or running one at a time is a candidate, held with this row until measured. A priority ticket on `_FairLock` (strict FIFO) was considered and not taken: it cannot pass the current holder, and the post-compaction bridge already queues behind the PreCompact commit
- **Status:** fixed (`f76db480`; L420 triage 2026-12-01: f76db480 hook writes enqueue and return; Stop moves to mod anyway)
- **Tags:** stm, promote, stop-hook, writer-contention, memory-commit
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 2 · family memory-session · guard -

### bug-310 {#bug-310}

- **Opened:** 2026-11-23
- **Release:** -
- **Symptom:** Both UserPromptSubmit hooks (`rmx scan-prompt … --timeout 5` and `rmx memory recall --stdin-json … --pack --timeout 5`) were killed by Claude Code: "timed out after 30s — output discarded" (the user's session, 2026-11-24 ~06:25Z), with the machine at load average 180-235 on 16 cores (75% CPU idle; 112 GB used, 14 GB compressor; two lane verify batches with 8 test-daemon model workers, 7 overlapping launchd `rmx session ingest` jobs, Spotlight `mdbulkimport`). The same recall timed by hand then: 16.4 s wall, 4.6 s user CPU
- **Files:** `src/refmatrix/hooks.py` (UserPromptSubmit commands), `cli.py` (`--timeout` handling)
- **Root cause:** `--timeout` bounds the daemon RPC legs only; interpreter start, imports and pre-RPC work are outside it, so under heavy load the command outruns Claude Code's per-hook limit and the output is lost (no injection that turn)
- **Fix:** measure first: start-up and import time vs load (cold, warm, loaded); then a whole-command wall bound measured from process start, or a load-aware early exit that prints one line; the generated entries' Claude Code `timeout` set from the measurement
- **Status:** closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: UserPromptSubmit 30 s kill; engine-resident in mod)
- **Tags:** hooks, timeout, load, wall-clock
- **Prior:** `impression_bsd_partial_bound_guard#partial-bound-fact` / unknown-transcript / check-gap
- **Seen:** 1 · family budget-latency · guard -

### bug-311 {#bug-311}

- **Opened:** 2026-11-23
- **Release:** ~0.85.0
- **Symptom:** Six launchd session indexers (`com.refmatrix.session-indexer.<slug>`, generated by `session_launchctl.render_plist` with `StartInterval` 600, one per fleet store) each ran `rmx session ingest` on their own clock and overlapped seven at once under load (2026-11-24 ~06:25Z), helping push the machine to load average ~200 and get the user's prompt hooks killed (bug-310; bug-309 note)
- **Files:** `src/refmatrix/session_launchctl.py`, `src/refmatrix/session_ingest.py`, `src/refmatrix/cli.py` (`session ingest`, `session launchctl install`)
- **Root cause:** `StartInterval` runs each job on its own clock from load time: nothing spread the stores apart and nothing stopped two indexers running at once (a tick missed in sleep also fires on wake for every store together)
- **Fix:** L206, commit 2d7e41f6: the plist fires on `StartCalendarInterval` minutes at a per-store offset (sha256 of the label mod the step, probing past minutes other installed session plists fire on; once installed the offset is read back by `installed_flags` and kept); the step is the interval rounded down to a divisor of 60, and under 60 s or over 3600 s is refused; `check()` reports an old `StartInterval` plist as drift, so `rmx hub relaunch-fleet` re-renders it on deploy; `rmx session ingest` takes `~/.refmatrix/session-indexer.lock` (`fcntl.flock`, non-blocking, released by the kernel on exit) and a run that finds it held exits 0 with `session ingest: skipped=1 — another indexer holds <lock> (pid N, root R, since T)`. Tests in `tests/test_session_launchctl.py`
- **Status:** fixed
- **Tags:** launchd, session-indexer, load, stagger, lock
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard -

### bug-316 {#bug-316}

- **Opened:** 2026-11-24
- **Release:** -
- **Symptom:** `tests/test_bridge_move_safety_r1.py` leaves 4 `embed_worker` processes behind and fails the sandbox leak gate (exit 1 with every test passing) — seen by fix-302 on its verify set, identically at base `9d09a5dd` (2026-11-24) **Seen 2 (2026-11-24, lead):** a second file leaks the same way: `tests/test_plan5_remedy.py::test_sync_disk_is_a_thin_alias_of_the_bridge` leaves one `embed_worker` (the bridge path, `memory sync-disk`), every test passing, exit 1 from the leak gate; identical at `7b0beafe` (before the ch-bsd consequence package) and at `d0598dc9` (`b1-package-base.log`, `b1-package-verify.log`). Both sightings go through the memory bridge, so the cause is likely the bridge's private embed worker not retired in a sandbox store, not one fixture **Seen 3 (2026-11-24, lead, red-hwq's lane run M22 at `22309bb3`):** a third file, `tests/test_bridge_move_safety.py::test_ac1_in_process_move_refreshes_the_row_and_its_anchors`, leaks one embed worker (pid named by no `rmxd.pid`), 34 passed, exit 1 from the leak gate — the bridge path again **Seen 4 (2026-11-27, red-311r6, lanes `311r6-leakfix-1/-2` on green-311r6's `bd047816`):** 31.1 R6's two bridge tests leak one embed worker each, 9 passed, exit 1; a fixture closing `recall._EMBED_CLIENT` does not stop it
- **Files:** `src/refmatrix/cli.py` (the in-process `ingest-gmd --as-memory` drain, `d = Daemon(root)` then `_op_embed(d, …)`; five sibling in-process `Daemon(root)` sites), the sandbox reaper; `tests/test_bug216_hidden_no_pollution.py` (bridge op and in-process bridge cases, 6 workers, bsd-i1d r1 M5, 2026-11-29)
- **Root cause:** **root cause (red-311r6, 2026-11-27):** the in-process bridge drain builds a bare `Daemon(root)` whose `_model_client("embed")` caches a private `WorkerClient` on `d._embed_worker`, and nothing calls `d._close_workers()`; no fixture holds `d`, so no teardown can stop it. A one-shot CLI loses the worker at exit (stdin EOF); an in-process caller keeps one per call. bug-290 was the test-side twin (a bare-Daemon fixture), fixed there by `_close_workers()` at teardown
- **Fix:** L308: one helper closes the workers of every in-process `Daemon(root)` site in `cli.py` (census of all six), RED's direct test first (red-311r6), GREEN in 31.1 R6 (green-311r6); the leak gate stays strict
- **Status:** fixed (`814b0bb7`; L420 triage 2026-12-01: 814b0bb7 _inproc_daemon closes workers (cli/__init__.py:498-513))
- **Tags:** tests, leak, embed-worker, sandbox, bridge
- **Prior:** `none` / n/a / novel
- **Seen:** 5 · family test-isolation · guard -

### bug-318 {#bug-318}

- **Opened:** 2026-11-24
- **Release:** 0.86.0
- **Symptom:** The compaction handoff file (C1) is 62,591 B / ~31k tokens, over the Read tool's 25k-token cap: the first Read returns lines 1-391 of 572 flagged PARTIAL, so the gate is satisfied by a page that looks whole. ~330 of its lines are the STM digest's `## Milestones`, most of them output fragments filed as git milestones (`- git commit: 0 errors`, `- git commit: 1`, `- git checkout: ?? .venv-eval`, `- git merge: fatal: ...`, `- git init: Usage: rmx install-hooks`), and it carries no in-flight agents, so the state the lead needed after the compact came only from the compaction summary (first live auto-compact after 0.85.x, session 8adeba5c, 2026-11-24)
- **Files:** `src/refmatrix/handoff.py` (digest `## Milestones`, the handoff file writer), `src/refmatrix/cli.py` (`_GIT_MILESTONE_RE` / git event capture)
- **Root cause:** (1) the milestone regex matches `git <verb>` anywhere in a compound Bash command (`... && git commit ...; echo 0 errors`), and the event's terse is taken from the command's output, not the commit subject; (2) the digest lists every milestone of a 9-day session, uncapped; (3) the handoff file has no size bound against the Read cap
- **Fix:** milestones = real ref-moving events with their subject (`<verb> <sha> <subject>`), deduped, newest N; the handoff file bounded under the Read cap with the cut said; an in-flight agents section near the top (isolated agent fix-handoff, brief `workflow/agents/fix-handoff.md`)
- **Status:** fixed `4ae4ecef` (parts 1-2) and `7514ba6d` (part 3, agents in flight)
- **Tags:** handoff, compaction, stm, milestones, c1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard `tests/test_compaction_handoff.py`: `test_handoff_file_caps_milestones_and_states_the_cut`, `test_handoff_file_is_cut_to_the_cap_in_reverse_priority_and_says_so`, `test_agents_in_flight_ride_the_save_state_and_the_handoff_file`, `test_agents_in_flight_are_capped_newest_first_within_the_handoff_bound`

### bug-319 {#bug-319}

- **Opened:** 2026-11-25
- **Release:** 0.86.0
- **Symptom:** The gmd-curator agent installed everywhere except refmatrix is a pre-task-3.7 copy: `~/.claude/agents/gmd-curator.md` (2026-10-02, used in any repo without a project copy) and the cat-herder-installed copies in the fleet (cliquedb, atldb, thiquet checked: 757 lines, identical to cat-herder `87f9d51` but for the id) tell the agent the queue is `.refmatrix/curator.queue` and to finish with a bare `rmx curator drain`; since task 3.7 the queue is the spool `.refmatrix/curator.spool/` and `rmx curator drain` without `--token` is an error ("drain never deletes what nobody read"). They also use `rmx top mentions -k N` (needs a CONCEPT argument now) and lack the read-only refmatrix MCP tools. Found by the lead comparing the copies (user ask, 2026-11-25)
- **Files:** `~/.claude/agents/gmd-curator.md`; cat-herder `.claude/agents/gmd-curator.md`; each fleet repo's installed copy
- **Root cause:** task 3.7 changed the curator CLI contract in refmatrix only; cat-herder and the user-level copy were never re-rendered (two installers, H1)
- **Fix:** H1.a (one template copy, the spool/token contract) then roll the curator to the fleet with backups on the user's go per repo (H1.f, curator first); Q71 removes the user-level copy after release
- **Status:** fixed (template `ec537111`, H1.a, released 0.86.0; fleet rollout + Q71 done 2026-11-25, L246)
- **Tags:** agents, curator, fleet, template, cat-herder
- **Prior:** `impression_bsd_boot_window_absent#root` / not-reached / check-gap
- **Seen:** 1 · family generated-config · guard -

### bug-321 {#bug-321}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `daemon.read_pid` returns None ("not running") on ANY `OSError` reading the pid file, so a refusal (`PermissionError`) reads as a stopped daemon and nothing is printed. Seen by the T0.9 (a) probe: in the container, a sandbox `PermissionError` gave `rmx exited 0 against …/decoy/.refmatrix: 'not running…'` (`workflow/measurements/t0.9-docker-probe.md`)
- **Files:** `src/refmatrix/daemon.py` (`read_pid`)
- **Root cause:** `except (OSError, ValueError): return None` merges "no pid file" (handled above by `exists()`) with "cannot read it"
- **Fix:** a read error other than the file vanishing is loud (stderr, or raised to the caller's status line), never "not running"; small path
- **Status:** withdrawn: never reproduced; reopen if `daemon status` says "not running" for a daemon that runs, or a pid-file read error on a fleet host (L577, 6b-withdraw-pass)
- **Tags:** daemon, silent-failure, status
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard -

### bug-325 {#bug-325}

- **Opened:** 2026-11-25
- **Release:** 0.87.0
- **Symptom:** Superseded memories are delivered as if current: M4 (2026-11-25, logged product path 11-11 → 11-25) found 4.7% of memory deliveries were already superseded when delivered (20.3% only amended), and 19.4% of queries that delivered memories delivered at least one superseded memory. 2026-11-25, lead from meta-assoc's M4 report
- **Files:** scan-prompt and prompt-recall memory legs (`scan.py`, the recall path); `brief.py` is the only reader that consults `supersedes`
- **Root cause:** no injection path reads the `supersedes` edge; GMD semantics (`rel: supersedes`) say the target is history, loaded only as context for the successor
- **Fix:** not fixed yet: Q88 = a (L254), a queue row: the live successor in the superseded memory's place, chains to the head; an amended memory carries a pointer. Branch `fix-bug325-supersede` (fix-325, folded after bsd-325 r1): scan-prompt, per-prompt recall and SessionStart recall (verb and replica fall-through) honour `supersedes` / `amends` (`supersede.py`). **Known limits (lead's ruling on bsd-325 r1 S1):** global-scope recall rows are not substituted (the view reads the project store; the global store held 0 `supersedes` edges on 2026-11-25), the STM topic composite scan-prompt appends is not, and `rmx scan-prompt --format json` (an answer, not the hook payload) is not; an `amended by:` line can name an amender that is itself superseded (bsd-325 r1 M3 residual, left by the lead)
- **Status:** fixed `e3b7c8c7`
- **Tags:** memory, recall, scan-prompt, gmd, supersedes
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard `tests/test_scan_prompt_dedup.py` + `tests/test_verbs_memory_recall.py` (the supersede hook cases)

### bug-326 {#bug-326}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** The STM ring records no Agent, SendMessage or MCP tool calls: M4 candidate 8 (2026-11-25) found no `agent` events in any ring, so U1's `mode` buckets `agent` and MCP `search` would always read 0, and orchestration work is invisible to STM. 2026-11-25, lead from meta-assoc
- **Files:** `src/refmatrix/hooks.py:378,382` (the focus capture `PostToolUse` / `PreToolUse` matcher `Edit|Write|MultiEdit|NotebookEdit|Read|Bash|Grep|Glob`)
- **Root cause:** the capture matcher was written for read/edit/run tools only (focus graph refs); spawns, messages and MCP reads were never in it
- **Fix:** fix on U1's branch (`task-U1-use-observations`, src `16a9c370`, green-u1 2026-11-26): the matcher widened to Agent, SendMessage and `mcp__refmatrix__.*`, tool name only; fixed at U1's merge, live at its install window (L234)
- **Status:** fixed (`0443ad0c`; L420 triage 2026-12-01: 0443ad0c (U1 GREEN, D2c); hooks.py FOCUS_CAPTURE_MATCHER adds Agent, SendMessage, mcp)
- **Tags:** stm, hooks, capture, u1, mode
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard -

### bug-328 {#bug-328}

- **Opened:** 2026-11-25
- **Release:** -
- **Symptom:** `tests/test_plan4_remedy.py::test_adoption_never_kills_a_busy_predecessor` failed on the bug-325 fold lane (`a4370862`, b325-verify-fold, started at load 10-25 beside M10): `AssertionError: the predecessor was killed` / `assert False` where `dm.is_alive(87085)`. The same file at the same sha passed 15/15 at load 4.3 (b325-plan4-recheck), and the test passed in b325-verify-r2. 2026-11-25, lead
- **Files:** `tests/test_plan4_remedy.py` (`ADOPT_GRACE_S` 1.0); `src/refmatrix/daemon.py` (`_adopt_unsupervised`, `_reap_predecessor`)
- **Root cause:** not yet established: the test sizes adoption with a 1 s grace on a real daemon, and under heavy load the busy predecessor's liveness or heartbeat evidence apparently does not land inside it. Whether the product can kill a busy predecessor under load (a real defect) or only the test's 1 s budget is too tight is NOT measured
- **Fix:** open: reproduce under controlled load (CPU hog on the lane) and read which branch killed it (adopt vs reap, logs) before any fix
- **Status:** withdrawn: never reproduced; reopen if it fails again, or a busy predecessor is killed in production (L577, 6b-withdraw-pass)
- **Tags:** test, load-sensitive, daemon, adoption, plan-4
- **Prior:** `impression_bsd_cost_measured_idle#pattern` / unknown-transcript / check-gap
- **Seen:** 1 · family test-isolation · guard -

### bug-329 {#bug-329}

- **Opened:** 2026-11-26
- **Release:** ~0.87.0
- **Symptom:** Release gate on `ef8d3bb0` (lane-local, shard 1, 2026-11-26): `tests/test_suite_tiers.py::test_plain_collection_is_clean_and_every_item_carries_its_files_tier_marker` `AssertionError: the plain collection exited 2` / `workflow/measurements/prior-knowledge-2026-11-25/recall_test.py:20` `KeyError: 'M7_ROOT'`. 2026-11-26, lead
- **Files:** `workflow/measurements/prior-knowledge-2026-11-25/recall_test.py` (M7, `0fae6f58`)
- **Root cause:** a measurement script named `*_test.py` matches pytest's default `python_files`, so a plain `pytest --collect-only` from the repo root imports it, and it reads a required env var at import
- **Fix:** renamed to `recall_probe.py`; references in `docs/architecture/explorations/prior-knowledge.md` and `impression-routes-2026-11-25/routes.py` updated
- **Status:** fixed
- **Tags:** tests, collection, measurement-scripts, naming
- **Prior:** `CLAUDE.md#test-discipline` / injected / check-gap
- **Seen:** 1 · family test-isolation · guard `test_suite_tiers::test_plain_collection_is_clean…` (it caught this)

### bug-330 {#bug-330}

- **Opened:** 2026-11-26
- **Release:** 0.87.0
- **Symptom:** H1.b build lane `h1b-green-r2` at `59ddf362` (2026-11-26): `tests/test_hooks.py::test_packaged_agents_and_commands_hold_no_stack_term` `AssertionError: packaged cores/commands missing: ['agents/ch-alignment.md', …]` with `0 stack-term line(s)`, after GREEN had packaged every core. 2026-11-26, red-h1b's test, found by build-h1b
- **Files:** `tests/test_hooks.py` (H1.b RED `12a92520`)
- **Root cause:** operator precedence: `{agents} | {commands} - names` parses as `agents | (commands - names)`, so every core always reads as missing. At the RED base the cores really were absent, so the E line read the same for the right reason and RED's runs could not show it
- **Fix:** union parenthesised in a helper `missing_cores_and_commands` (`9af4fd77`); a planted-omission case deletes a real core file from a copied templates dir and proves the missing half can fail (`b9f83822`, replacing `e7e7f3e1`), merged lane 72 passed
- **Status:** fixed (pending H1.b merge)
- **Tags:** tests, guard, set-algebra, operator-precedence, H1.b
- **Prior:** `CLAUDE.md#test-discipline` (rule 5: a guard plants a must-fail case) / brief / salience-miss
- **Seen:** 1 · family other · guard `test_hooks.py::test_missing_core_guard_fails_on_a_planted_omission`

### bug-331 {#bug-331}

- **Opened:** 2026-11-26
- **Release:** 0.87.0
- **Symptom:** I1.b3 final verify `i1b3-green-final` at `34c293dc` (2026-11-26): `tests/test_task25_1_recall_budget.py::test_m2_by_producer_counts_every_hook_producer` `AssertionError: no generated PreToolUse segment runs 'rmx rules fire --event PreToolUse'`. red-i1b3's own fixture
- **Files:** `tests/test_task25_1_recall_budget.py` (red-i1b3 `7a74f065`)
- **Root cause:** the fixture compiled only `sample-context`, which after the trap-1 revert (L273, `502637cd`) delivers on PostToolUse alone. RED had verified it at `8ee625d0`, which still rendered both tool entries, so its pass rested on the behaviour the ruling removed
- **Fix:** the fixture compiles `sample-deny` beside it (`a0a9b7ff`)
- **Status:** fixed (pending I1.b3 merge)
- **Tags:** tests, fixture, ruling-order, I1.b3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `test_m2_by_producer_counts_every_hook_producer` (it caught this)

### bug-332 {#bug-332}

- **Opened:** 2026-11-26
- **Release:** 0.93.0
- **Symptom:** ch-bsd i1b3 r1 probe p7 (2026-11-26): 12 parallel `focus hook` tool-pre captures under the instructions option give 11 of 12 entries parked in `stm/<session>.inflight.json` and 1 counted `FileNotFoundError` row blamed on the wrong caller
- **Files:** `src/refmatrix/stm.py` `Stm._write_inflight`
- **Root cause:** read-modify-write of one shared file with no lock, and a fixed `.inflight.json.tmp` name: parallel hooks overwrite each other's parked entries (silently, predates I1.b3) and race on the temp rename
- **Fix:** I1.b3's fold took the per-process temp name (ends the misattributed rows); the lost update is closed by bug-601's fix `c5e32461` (fix-601, 0.93.0): `Stm.inflight_begin`, `inflight_end` and `inflight_sweep` (and the graph, task and mark read-modify-writes) run under `stm._rmw_locked`, a per-file in-process lock plus the flock `jsonl_ledger.locked` takes, so the daemon's threads and the shell hook's processes both serialize; 12 threads x 10 trials keep every park
- **Status:** fixed (`c5e32461`, merged `572657a3`; reopened 2026-12-01: 15 live capture failures; the fixed temp name half was bug-474, superseded by bug-601's per-writer name)
- **Tags:** stm, capture, concurrency, memory-path, silent-loss
- **Prior:** `claude#no-silent-failures` / injected / check-gap
- **Seen:** 1 · family memory-session · guard `tests/test_stm.py::test_parallel_threads_of_one_process_keep_every_write_to_one_session_file`

### bug-334 {#bug-334}

- **Opened:** 2026-11-26
- **Release:** 0.88.0
- **Symptom:** red-i1d, I1.d AC-2 (2026-11-26): `tests/test_instruction_units.py::test_a_packaged_file_is_one_graph_node[agent]` `the store holds 2 docs for one packaged file`: ('gmd-curator', templates path) and ('src/refmatrix/templates/agents/gmd-curator.md', the same path), in a sandbox synced by a sandbox daemon
- **Files:** ingest path (not yet located)
- **Root cause:** not yet measured: one sync of one GMD source file yields a doc named by the GMD `id` and a doc named by the relative path; may be every GMD file in a walked tree (bug-266 is a sibling shape). The installed `.claude/` copy is not walked (hidden dir)
- **Fix:** I1.d GREEN (AC-2): `markdown_doc_name` names a GMD doc by its frontmatter id, so a packaged or authored GMD file is ONE graph node; a plain .md with `id:` and no `gmd:` keeps its path name (G1). Left as before: ADRs, GMD files with no id, and lenient docs stay path-named; path refs resolve through `resolve_entity`'s fallback (S1). Under R6 (L335) the GMD record's evidence is keyed by `IngestRecord.evidence_file`. The live store's leftover relpath twins are removed by the narrow purge on each doc's next sync, and all of them by the 0.88.0 release's reingest
- **Status:** fixed `a4419f5d` + `09470b8b` (I1.d, merge of `0cfa86d3`; L329, L335)
- **Tags:** ingest, gmd, duplicate-entity, graph, I1.d
- **Prior:** `task-I1.d-first-skills#ac-2` / brief / check-gap
- **Seen:** 1 · family graph-consistency · guard `tests/test_instruction_units.py::test_a_packaged_file_is_one_graph_node`, `::test_a_plain_markdown_file_keeps_its_path_name`, `::test_a_path_ref_resolves_to_its_gmd_doc`

### bug-335 {#bug-335}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-h1c1 verify `h1c1-verify-6b9f7c05-3` (2026-11-26): `tests/test_wallclock_census.py::test_the_tree_passes_the_wallclock_census` `unlisted wall-clock bound in test_composition.py, test test_detection_failures (line 471): \`took < 8\``
- **Files:** `tests/test_composition.py` (red-h1c1 RED `9250a5c2`)
- **Root cause:** RED asserted elapsed time to prove `RMX_LS_FILES_TIMEOUT_S` is honoured, and its lane runs covered its 5 files but not the nine repo guards, so the census never saw the bound
- **Fix:** red-h1c1 replaces `took < 8` with an assertion that the refusal names the knob and its 0.5 s value (O9 still dies), on `red-h1c1-fix`
- **Status:** fixed (`6a15082e`; L420 triage 2026-12-01: 6a15082e; "took < 8" gone from test_composition)
- **Tags:** tests, wallclock, budget, guard, H1.c1
- **Prior:** `CLAUDE.md#test-discipline` (rule 6: no real waits) / brief / check-gap
- **Seen:** 1 · family budget-latency · guard `test_wallclock_census.py` (it caught this)

### bug-336 {#bug-336}

- **Opened:** 2026-11-26
- **Release:** ~0.87.0
- **Symptom:** lead, 2026-11-26 (the user: "is there anything else increasing task durations"): with every lane slot busy, 84 Spotlight processes (`mdworker_shared` per slot user, root's `mds`/`mds_stores`) used ~200% CPU against ~139% for the 24 test processes; load average 30 on 16 cores
- **Files:** `scripts/lane-local.sh`
- **Root cause:** each lane run checks out a fresh worktree of the repo under the slot user's `~/lane/runs/` on the boot volume, which Spotlight indexes; littlebig has indexing off, so the clones were never the cost
- **Fix:** worktrees go under `~/lane/runs.noindex/` (Spotlight skips a `.noindex` folder); smoke run `noindex-smoke` on slot 7: 7 passed. Old worktrees still being indexed age out
- **Status:** fixed (pending verification: mdworker CPU under load)
- **Tags:** lanes, spotlight, cpu, performance, test-isolation
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-338 {#bug-338}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-h1c1 verify `h1c1-verify-e1bb210a-1` (2026-11-26): `tests/test_install_commands_user_level.py::test_init_and_install_hooks_render_the_same` `differing: ['.claude/settings.json']`; the diff is only the memory-dir slug (`…-s-b.x7e8-r-1/memory` vs `…-r-2/memory`)
- **Files:** `tests/test_install_commands_user_level.py` `_project_files`
- **Root cause:** the test rewrites each project's path with `real.replace("/", "-")`, a copy of the slug rule; the slug baked into SessionStart's `ingest-gmd --as-memory` is `cctree.slug_for`, which also maps `_` to `-`, so a sandbox `mkdtemp` name holding `_` (about 1 run in 5) leaves the slug unsubstituted; independent of `src/`
- **Fix:** fixed on H1.c1's branch: `_project_files` derives the slug with `cctree.slug_for` (`217cb97f`) and an `[underscore-root]` case forces an `_` every run (`8a2e8870`; 1 failed before, 16 passed after); merged into `task-H1.c1-composition` at `3ee63d80`; fixed at H1.c1's merge
- **Status:** fixed (`3ee63d80`; L420 triage 2026-12-01: 3ee63d80 AC-10 slug via cctree.slug_for)
- **Tags:** tests, flake, slug, h1c1, install-hooks
- **Prior:** `bug-254` / unknown-transcript / retrieval-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-339 {#bug-339}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** green-u1 verify `u1-green-final-s1` (2026-11-26, load 16-18): `tests/test_hub.py::test_set_watchdog_via_rpc` `ConnectionRefusedError` at `hub.py:1169`; the file re-run at the same sha gave 12 passed
- **Files:** `tests/test_hub.py`
- **Root cause:** the test connects as soon as the hub's socket file exists, before the hub calls `listen`; under load the window is wide enough to hit; U1 does not touch `hub.py`
- **Fix:** open: wait on the hub's ready signal (a ping that answers), not the socket file's existence; small, test-only, group B
- **Status:** withdrawn: never reproduced; reopen if the test fails again in any lane (L577, 6b-withdraw-pass)
- **Tags:** tests, flake, hub, socket, readiness, load
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-340 {#bug-340}

- **Opened:** 2026-11-26
- **Release:** -
- **Symptom:** lead, 2026-11-26 (the user asked whether today's efficiency changes affect measurements): prompt-hook latency on the dev store has drifted up in `.refmatrix/query.log` (hook invocations): scan-prompt p50 2.0 s / p90 4.3 s on 11-10 to p50 3.3-3.6 s / p90 6-8 s on 11-24..26 (max 24.8 s); memory-recall p50 0.7 s to 2-3 s; the daemon bursts ~150% CPU for ~5 s per prompt
- **Files:** `src/refmatrix/scan.py`, `src/refmatrix/recall.py`, the daemon's query path (unconfirmed)
- **Root cause:** **not measured.** Candidates, none confirmed: machine load from the lane runs (load 12-18 on the heavy days), store growth, code added since 11-10. Per `feedback_causal_story_before_evidence` no cause is named until a measurement separates them
- **Fix:** open: an M-lane reading that splits the legs (embed, BM25, rerank, graph, grep floor) per call from the daemon's own timings, against load from `workflow/review-output/utilization.jsonl`, on a catalog copy and live
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: cause not measured; live query.log drift; per-prompt hook latency)
- **Tags:** scan-prompt, recall, latency, hooks, daemon, load
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-341 {#bug-341}

- **Opened:** 2026-11-26
- **Release:** ~0.87.0
- **Symptom:** lead, 2026-11-26: the merged-master verify logs `i1b3-merged-58649a55-1/2` and fix-recall-checks' logs end with no summary line (`N passed`), only progress dots and `exit 0`; counts had to be read from the dots
- **Files:** `scripts/lane-local.sh`
- **Root cause:** the lane runs the test runner with `-q -p no:cacheprovider` and appends the caller's args; a caller who also passes `-q` (every brief's habit) gets `-qq`, which suppresses the summary line
- **Fix:** fixed (lead): the caller's `-q` and `-p no:cacheprovider` are dropped before the args are appended; every other argument passes through (checked on `-p argprobe`, a quoted `-k`)
- **Status:** fixed
- **Tags:** lanes, tests, logs, reporting
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-344 {#bug-344}

- **Opened:** 2026-11-26
- **Release:** 0.88.0
- **Symptom:** align-row5, 2026-11-26 (spec alignment, row 5): 15 of the 302 impression-archive bullets (exactly D7's 15 ids) have no `[[ledger#id]]` pointer in `workflow/bullshit/IMPRESSION_ANCHORS.md`, so a cut that drops one of those anchors fails no lint; the 30 bullets in `IMPRESSIONS.md`'s window are guarded by nothing (bug-242's shape)
- **Files:** `workflow/bullshit/IMPRESSION_ANCHORS.md`
- **Root cause:** D7 (2026-11-15) added the 15 ids to the archives, but the register that turns a lost anchor into a `dangling-anchor` lint error was not extended
- **Fix:** 31.3 added the 15 ids to the register under their ledgers' groups, and its lint gate's ledger step guards the window (`dec72c34`)
- **Status:** fixed dec72c34
- **Tags:** impressions, anchors, lint, ledger
- **Prior:** `bug-242` / unknown-transcript / check-gap
- **Seen:** 1 · family docs-process · guard `scripts/check-ledger-anchors.py` + `tests/test_ledger_anchor_guard.py`

### bug-345 {#bug-345}

- **Opened:** 2026-11-26
- **Release:** 0.87.0
- **Symptom:** the 0.87.0 gate (full-0870 at `85b53d9d`, `rmxtest7`): `tests/test_task3_6_r9_remedy.py::test_the_backlog_families_partition_and_are_anchored_in_the_spec` and `::test_the_decisions_mirror_the_families_and_the_spec_table` fail with `FileNotFoundError: ... workflow/plans/plan-3-verbs-parity-tasks/task-3.7-verb-it-backlog.md`
- **Files:** `tests/test_task3_6_r9_remedy.py`
- **Root cause:** `bf4bee08` moved finished plans to `workflow/finished/plans/`; this test hard-codes the spec's old path; the move's verify set did not include the tests that read a moved spec by path (20 others name the file only in a docstring)
- **Fix:** fixed (lead) `5fafde1b`, merged: the path follows the move; lane `t37-path-fix` 63 passed
- **Status:** fixed
- **Tags:** tests, paths, finished-plans, release-gate
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-346 {#bug-346}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** lead, 2026-11-27: 12 ch-bsd reports persisted since 2026-11-25 had no `workflow/bullshit/INDEX.md` row, and 4 had no `last_run.log` line (c2-r1, bug325 r1/c1, i1b2 r1/c1, h1b r1/c1, i1b3 r1/c, i1c r1, u1 r1)
- **Files:** `workflow/bullshit/INDEX.md`, `last_run.log`
- **Root cause:** ORCHESTRATION `#reports` names the INDEX row and the `last_run.log` line, but the lead persisted reports by hand under load and nothing checks the three files agree; `bsd-tally.py` reads only OPEN.md
- **Fix:** backfilled (lead, `9ea57bc9`); the check belongs to I1.e's commit-time checks (a persisted report under `workflow/bullshit/` has its INDEX row and log line in the same commit)
- **Status:** withdrawn: cost > saves; reopen if an audit finds a persisted ch-bsd report with no INDEX row or `last_run.log` line again (L577, 6b-withdraw-pass)
- **Tags:** ch-bsd, reports, index, process
- **Prior:** `orchestration#reports` / read / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-347 {#bug-347}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** green-i1e, 2026-11-27 (lane `i1e-green-r1` at `e8c85a5c`): all 15 `test_builtin` cases fail `KeyError: '#root'` at `tests/test_instruction_checks.py:365` (`_base_files`) before any src runs; red-i1e's own `i1e-red-final.log` shows the KeyError, but its notes' E-line table says `D3: no generated commit-msg hook`
- **Files:** `tests/test_instruction_checks.py` (`_POP`, `_REGISTRY`); `workflow/review-output/i1e-red-notes.md` `#e-table`
- **Root cause:** a GMD anchor `{#root}` inside a `str.format` template; RED wrote the E-line table from the expected reason, not from the log, so a test failing for the wrong reason was recorded as seen failing for the right one
- **Fix:** red-i1e folds it (L307): `{{#root}}`, re-run on the RED base, `#e-table` corrected from the log
- **Status:** fixed (`a2174bef`; L420 triage 2026-12-01: a2174bef doubled braces)
- **Tags:** red, seen-failing, e-lines, format-string
- **Prior:** `agent-brief-red-wave-1126#tests` / brief / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-348 {#bug-348}

- **Opened:** 2026-11-27
- **Release:** 0.88.0
- **Symptom:** bsd-u1's confirm-lite on the U1 fold ([[bsd-u1-c-de8f9798]] S-c1, MEH-c1): (1) a prompt naming a memory that has no same-named concept (252 of 692 live memory names) and then `memory get` is classed `caused`, not D8's `informed` (`cue=[165, 163]`, `name_cid=None`); (2) at rate 1 the scan payload still shows a withhold: an empty content-bundle section (`=== context for ... ===` / `[~9 tokens, 0 neighbors`) and a recomputed footer that counts the removed group-label bytes (`[~87 tokens, 0 neighbors` over a bare anchor line)
- **Files:** `src/refmatrix/use_observations.py` (the named-cue rule, row fields), the scan payload cut (`section_cut`, footer recompute)
- **Root cause:** (1) L291 (3) compares the cue with the concept id of the item's name, recorded at write time; an item whose name has no concept has no id to compare, and no text is kept to decide later; (2) only symbol sections carry `section_cut`, and the footer recompute keeps the cut label's bytes
- **Fix:** L309: one agent, test then fix, after the U1 merge, shipped before the rate is set: a text-free `cue_named` boolean at write time (a prompt token whose canonical form equals the item name's); the content section cut like a symbol section; the footer counted after every cut; rows written before it are classed by the concept rule
- **Status:** fixed `b645f260` (fix-348 `cb76ac4a`; L316, L317, L320)
- **Tags:** u1, use-observations, held-out, payload
- **Prior:** `task-U1-use-observations#d8-rules` / brief / check-gap
- **Seen:** 1 · family other · guard -

### bug-349 {#bug-349}

- **Opened:** 2026-11-27
- **Release:** -
- **Symptom:** green-i1c, 2026-11-27 (lane `i1c-integ-0d9ec4b1-vAB`, `rmxtest2`): pytest printed its summary (636 passed) at about 01:19, but its process (pid 70536) stayed alive until about 02:45, spawning `rmx ingest-gmd` + `embed_worker` children every few seconds and holding the group A slot ~85 min; the set added `test_stm` and `test_use_observations` as importers after U1's merge. Possibly related (unverified, may be the SIGINT): fix-348's interrupted shard s0 ended with `LEAKED PROCESS pid=85748 age=4881s spawned in tests/test_learn_toggle_sites.py::test_the_context_op_does_not_learn_when_off` (an `embed_worker --role rerank`)
- **Files:** `tests/test_stm*.py` or `tests/test_use_observations.py` (not isolated), the lane slot
- **Root cause:** a test leaves a spawner running (a watching daemon or a detached bridge) that the session-end reaper does not stop before pytest exits; the lane's `lockf` holds the slot until the process tree ends
- **Fix:** not fixed: isolate the test by the reaper's spawn ledger, stop it in the fixture (rule 6); a lane run whose pytest has printed its summary should not hold the slot
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one-off lane process held 85 min; no repro)
- **Tags:** tests, leak, lane, embed-worker, sandbox
- **Prior:** `bug_registry#bug-316` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard -

### bug-351 {#bug-351}

- **Opened:** 2026-11-27
- **Release:** 0.88.0
- **Symptom:** bsd-i1c's recheck of I1.c fold 4 ([[bsd-i1c-r4-a3dc8eca]] r4-B1, r4-S1, r4-M1), all DENIED through the generated PreToolUse command: (1) `.venv-eval/bin/python -m pytest -q $(ls tests/test_a*.py | grep -v b) 2>&1 | tee x.log` (test-output-to-file; 3 in 30 days); (2) `cd <clone> && REFMATRIX_ROOT=$PWD/.refmatrix .venv-eval/bin/rmx sync` (dev-rmx-live-store; 3 newly live); (3) `.venv-eval/bin/rmx memory -h 2>&1 | head -5`
- **Files:** `src/refmatrix/templates/practices/tdd/triggers/test-output-to-file.md`, `src/refmatrix/instructions.py`, `src/refmatrix/shell_calls.py`
- **Root cause:** (1) the first-stage `unless` is a `^[^|]*` text scan, so a `|` inside an unquoted `$( … )` ends the stage; (2) c2-M2's fail-closed on an unresolved `$` assignment treats `$PWD`, the call's own resolvable directory, as unresolved; (3) help passes only as the last word or before `|`, so a redirect after it counts as an argument
- **Fix:** L324 (2): one agent, test then fix on merged master `8485195d`: the first stage from the parsed pipeline (`Call.piped`); `$PWD` / `${PWD}` expanded to the call's `here`; a redirect after `-h` / `-V` is not an argument
- **Status:** fixed 4b45b47c
- **Tags:** i1c, denies, over-deny, shell-parse
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py` fixtures (test-output-to-file `$( … )` case, dev-rmx-live-store pass[38-40] `$PWD` roots and pass[46-48] help-then-redirect) + `tests/test_instruction_dispatch.py`; M1-M4 killed

### bug-352 {#bug-352}

- **Opened:** 2026-11-27
- **Release:** 0.88.0
- **Symptom:** bsd-311r6's r1 on 31.1 R6 ([[bsd-311r6-r1-5e557913]] B1): after an in-place edit (body term zanzibar → quokka, heading Zebrafish → Narwhal, `rel: depends-on -> [[cdoc]]` deleted, `### Child` → `##`), head / base: `adoc#sec` mentions zanzibar 2 / 0; mentions zebrafish 1 / 0; depends-on adoc→cdoc 2 / 0; part-of child→sec (old parent) 1 / 0 (probe `81b96b55`)
- **Files:** `src/refmatrix/ingest_gmd.py` (pass 2), `src/refmatrix/sync.py` `_sync_one`, `src/refmatrix/ingest.py` `_ingest_markdown_gmd`
- **Root cause:** pass 2 only adds; at base the GMD dispatch's `purge_path` cleaned the old version's links, and R6 keeps the rows in place without deleting what they produced
- **Fix:** L325 (1): before pass 2 of each re-derived doc, delete the GMD-produced links on its kept rows (mentions, titles, aliases, coref as `entity_id`; part-of, imports, same_as as `concept_id`; its own outgoing `rel:` edges by evidence key), counted; inbound edges and learned or protected rows kept
- **Status:** fixed `af642394` + `21bf851f` (R6 folds L325/L330/L333, merge of `d30e41e9`)
- **Tags:** plan-31, 31.1, r6, gmd, stale-links
- **Prior:** `bsd-impressions#imp-dropped-purge-drops-its-cleanup` / brief / check-gap
- **Seen:** 1 · family graph-consistency · guard `tests/test_gmd_edit_keeps_anchors.py::test_b1_an_in_place_edit_drops_the_old_versions_links_and_keeps_inbound_and_pinned`, `::test_b1_query_path_drops_the_old_body_term_after_an_edit`

### bug-353 {#bug-353}

- **Opened:** 2026-11-27
- **Release:** 0.88.0
- **Symptom:** bsd-311r6's r1 on 31.1 R6 ([[bsd-311r6-r1-5e557913]] B2): g.md `rel: depends-on -> [[docs/p1.md]]`, p1.md without frontmatter, `rmx ingest` twice with no edit then `rmx sync -f g.md`: depends-on g→p1 head 2 → 0 → 0, base 2 / 2 / 2; 0 pending rows (probe `18bd1ea0`)
- **Files:** `src/refmatrix/store.py` `purge_legacy_relpath_doc`, L315's resume-skip
- **Root cause:** a lenient doc's id is its relpath, so the narrow purge deletes its doc-id row on every `rmx ingest`; the GMD citer is resume-skipped, so its edge is not re-bound, and the purge writes no pending row
- **Fix:** L325 (2): the narrow purge skips a relpath row the GMD pass owns (meta carries `gmd_version`); a case of two ingests with no edit
- **Status:** fixed `af642394` + `21bf851f` (R6 folds L325/L330, merge of `d30e41e9`)
- **Tags:** plan-31, 31.1, r6, gmd, lost-edge
- **Prior:** `bsd-impressions#imp-dropped-purge-drops-its-cleanup` / not-reached / retrieval-miss
- **Seen:** 1 · family graph-consistency · guard `tests/test_gmd_edit_keeps_anchors.py::test_b2_a_gmd_citers_edge_to_a_plain_doc_survives_two_ingests_and_a_sync`, `::test_c_b2_a_plain_docs_related_label_edit_leaves_only_the_new_link`

### bug-355 {#bug-355}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** red-311r6, 2026-11-29 (R6 fold 2 RED, trap 1): `rmx unlink --type depends-on adoc cdoc` fails "no concept named 'adoc'": a GMD doc's root mirror row (doc kind, named by its id) cannot be named as the concept side, so a user cannot hand-unlink a mirror edge
- **Files:** `src/refmatrix/cli.py` (`unlink`'s concept lookup), `src/refmatrix/daemon.py` `_op_unlink`
- **Root cause:** the concept argument resolves through the concept table only; a `rel:` root mirror edge's concept end is the doc-kind row
- **Fix:** open: resolve the concept side as `rmx link` does (any entity by name), with a case through the CLI; not on the R6 path
- **Status:** withdrawn: no live consequence; reopen if a user needs to unlink a GMD mirror edge by hand (L577, 6b-withdraw-pass)
- **Tags:** cli, unlink, gmd, mirror
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-356 {#bug-356}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-i1d's confirm on the I1.d fold ([[bsd-i1d-c-17d9d817]] M1, M2): (1) a ch-test-engineer's `sed -i '' 's/if version < 3/if version <= 3/' src/app/__init__.py` gets no mutation checklist; (2) a main-session `sed -i '' 's/target-version = "py310"/…/' pyproject.toml` gets the release checklist; its text ends "Then retry the edit." for a Bash sed
- **Files:** `.claude/triggers/release-version-gate.md`, `src/refmatrix/templates/practices/tdd/triggers/mutation-loop-gate.md`
- **Root cause:** mutation-loop's `unless` and release-version-gate's Bash bind match `version` anywhere before the file name instead of a line-anchored `version =` / `__version__ =` assignment, as version-edit's Edit bind does
- **Fix:** open: anchor both on the assignment (`^version\s*=`, `^__version__\s*=`) inside the in-place expression; the checklist's last line names the call (edit or command); pass and fire fixtures for both probes
- **Status:** withdrawn: cosmetic; reopen if a version-edit checklist blocks an edit it should not, or a release bump goes unreminded (L577, 6b-withdraw-pass)
- **Tags:** i1d, gates, over-match
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard -

### bug-357 {#bug-357}

- **Opened:** 2026-11-29
- **Release:** ~0.88.0
- **Symptom:** `tests/test_use_observations.py::test_holdout_is_sticky_and_proportional` fails intermittently: `AssertionError: AC-3: a second session withheld the same set (keyed on the item only?)` (green-h1c1's verify at `aaf5f7b6`, shard 1, 2026-11-29); it passed on a re-run at `aaf5f7b6` and at master `8af36fb0` (60 passed each)
- **Files:** `tests/test_use_observations.py` (`_sid`, the `hb != h1` assertion)
- **Root cause:** `_sid` appends `uuid4().hex[:10]`, so each run draws new session ids, and `hb != h1` compares two sessions' withheld sets over ONE call's few eligible items at rate 0.5: two independent fair choices over n items agree with probability 0.5^n (12.5% at n=3; n not yet measured). The 400-key check below it already proves session dependence deterministically
- **Fix:** the leg draws up to 12 second sessions and stops at the first whose withheld set differs (a session-keyed hash differs within one or two; all 12 agreeing is <= 0.25^12 at n=2; an item-only key agrees every time and still fails); it failed the 0.88.0 full suite (full-0880) before the fix
- **Status:** fixed 8450214d
- **Tags:** test, flake, use-observations, u1
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_use_observations.py::test_holdout_is_sticky_and_proportional` (mutant `676e0cf3`: held_out ignores the session)

### bug-362 {#bug-362}

- **Opened:** 2026-12-01
- **Release:** 0.88.0
- **Symptom:** build-313's mutant M11 (31.3, `4dc4539f`: the ledger checker imports `refmatrix.ingest_gmd`) is killed by `tests/test_ledger_anchor_guard.py::test_the_ledger_step_does_not_need_the_dev_interpreter` only because the system `python3` lacks `pyroaring`: `AssertionError: the step needs more than /usr/bin/python3:` (`ModuleNotFoundError: No module named 'pyroaring'`). A system `python3` that has pyroaring installed would let the mutant live
- **Files:** `tests/test_ledger_anchor_guard.py` (the dev-interpreter leg)
- **Root cause:** The test proves "stdlib only" by running the checker under the system interpreter and reading the import failure, so its power depends on what that interpreter happens to have installed. True today for MacPorts, Homebrew and Apple `python3` (none has pyroaring), not guaranteed
- **Fix:** The leg runs the checker as `python3 -I -S` (no site-packages, no PYTHON* variable), so any non-stdlib import fails whatever that `python3` has installed; the resolved-binary inequality is dropped. It had also failed the 31.3 merge gate on master `717e3a8f` with `AssertionError: ('/opt/local/bin/python3', '.../.venv-eval/bin/python')`: with MacPorts first on PATH (Q122 = b) the venv's python resolves to the same binary. Lane `313-bug362-fix` 13 passed; M11 on top (`236b46d0`) fails it (`313-bug362-mutM11`). The lead's fold, `dec72c34`
- **Status:** fixed dec72c34
- **Tags:** test, mutation, lint, ledger, 31.3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `tests/test_ledger_anchor_guard.py::test_the_ledger_step_does_not_need_the_dev_interpreter`

### bug-367 {#bug-367}

- **Opened:** 2026-11-29
- **Release:** ~0.88.0
- **Symptom:** fix-i1v re-reading the `fallback:` units for I1.v (2026-11-29): `brief#checklist` and `lane-verify#checklist`, the texts of `brief-gate` and `lane-verify-gate`, end `Then retry the call.`; with CONTEXT_VERIFIED on they arrive as `additionalContext` beside a call that already ran (P1b), so the line tells the model to run a test lane or dispatch an agent a second time
- **Files:** `src/refmatrix/templates/skills/brief/SKILL.md`, `.claude/skills/lane-verify/SKILL.md`
- **Root cause:** the checklists were written for the gate fallback; [[task-I1.d-first-skills#context-fallback]] said "no unit text changes then", which holds for the bind and not for a text that names the gate's retry
- **Fix:** the line is `If this call was held, retry it.`, true under both deliveries; the compiled table and the installed brief copy regenerated (I1.v)
- **Status:** fixed 2d4f9c20
- **Tags:** instructions, context-mode, skills, I1.v, L284
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard `tests/test_instruction_units.py::test_context_skills_take_their_fallback[committed-*]` (a context unit's text names no unconditional retry)

### bug-374 {#bug-374}

- **Opened:** 2026-11-29
- **Release:** 0.88.0
- **Symptom:** full-0880 (the 0.88.0 full suite, rmxtest7 at `902d4649`): `tests/test_bug253_dev_bin.py::test_no_test_file_but_the_helper_looks_up_a_checkout_venv_bin` fails: `AssertionError: files that still build `<checkout>/.venv-eval/bin` themselves; they use tests/devbin.py (bug-253):` naming `tests/test_instruction_units.py:1101`, `:1816-1818`
- **Files:** `tests/test_bug253_dev_bin.py` (`NOT_A_LOOKUP`), `tests/test_instruction_units.py`
- **Root cause:** I1.c's unit fixtures are shell command text the dev-rmx-live-store and test-output-to-file units must match (`.venv-eval/bin/rmx sync`); the scan reads any string holding `.venv-eval/bin` as a lookup. No merge gate ran the guard: it was neither touched nor in `ALWAYS_FILES`, so I1.c merged past it
- **Fix:** `test_instruction_units.py` and `test_use_observations.py` (U1's `TEST_CMDS`) join `NOT_A_LOOKUP` with their reasons (`8450214d`, `eff73ed9`); the scan joins `ALWAYS_FILES` (`b7a44491`). Not measured: the slot-7 run at `902d4649` did not flag `test_use_observations.py:749`, which the mini and local lanes flag at `8450214d`
- **Status:** fixed 8450214d
- **Tags:** test, guard, bug-253, i1c, merge-gate
- **Prior:** `feedback_verify_set_includes_repo_guards` / not-reached / check-gap
- **Seen:** 1 · family test-isolation · guard `tests/test_bug253_dev_bin.py` (the guard itself; a repo-wide guard missing from the merge gate is bug-374's lesson)

### bug-377 {#bug-377}

- **Opened:** 2026-12-01
- **Release:** 0.89.0
- **Symptom:** the dev-tree merge gate of build-row4 at `2893f869` failed five `tests/test_test_lanes.py` cases (the `FULL` runner mode, the plain-mode pins): `OSError: The temporary directory /private/tmp/pytest-of-rmxtest7 is not owned by the current user`; the same file passed on the mini lane
- **Files:** `tests/test_test_lanes.py` (the fake `sudo`)
- **Root cause:** the fake `sudo` ran the slot as the caller with `env -i USER=<slot>` and the system TMPDIR, so the slot's pytest took `/private/tmp/pytest-of-<slot>`, which on this workstation belongs to the real slot user; the mini has no such users
- **Fix:** the fake gives each slot its own `TMPDIR` under its fake home, as real slots have (`784ac9c1`)
- **Status:** fixed 784ac9c1
- **Tags:** test, lanes, fake, tmpdir, row-4
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard the five cases themselves (they ran in the dev-tree merge gate)

### bug-380 {#bug-380}

- **Opened:** 2026-11-29
- **Release:** 0.89.0
- **Symptom:** replay-i1c2's second replay ([[instruction-replay#second-new]], L341), every one an over-deny of a harmless call through the generated PreToolUse command, none an unsafe pass: P8 (1 hit) `pytest --help` followed by more arguments denied by test-output-to-file; P10 (17) a `cd $S/…` / `REFMATRIX_ROOT=$P/…` whose `S` / `P` the same command assigned from a literal temp path or derived from `$(mktemp …)` judged at cwd (add-all-shared-tree 8, dev-rmx-live-store 9); P11 (1) `git add -A` in a `git init` sandbox under `/private/tmp` with a `mkdir`-made `.refmatrix` denied; P12 (6) `export REFMATRIX_ROOT=$PWD/.refmatrix` at a temp-root `cd` denied as text; P13 (143) `sed -n`/`cat`/`grep`/`rg` naming `scripts/lane-*.sh` took lane-verify-gate's one delivery
- **Files:** `src/refmatrix/shell_calls.py`, `src/refmatrix/instructions.py`, `.claude/triggers/{no-store-export,lane-verify-gate,dev-rmx-live-store,add-all-shared-tree}.md`, `src/refmatrix/templates/practices/tdd/triggers/{test-output-to-file,no-skipped-groups}.md`, `.claude/rmx-instructions.json`
- **Root cause:** P8: the tdd heads exempted help only right after `pytest`, not c2-S1's "anywhere in the call's words"; P10: `calls` followed no variable (L289 (5), L324 (2) as ruled then); P11: `where: store` counted any `.refmatrix/` dir; P12: the export bind matched `$PWD` as text, with no `where`; P13: lane-verify-gate (I1.d) was written after L290 (2) with unanchored heads (`[ /]lane-…`, `-m +pytest` anywhere)
- **Fix:** L341 (fix-replay2, one agent, test then fix on `20435232`): P10 `shell_calls.calls(dispatch)` resolves a variable assigned earlier, unconditionally (top level, first of its list or reached by `&&` only, not piped or backgrounded), once (no other binding, no `source`/`.`/`eval`), from a literal absolute path, `$(mktemp …)` or a resolved variable plus a literal suffix, in `cd`/`pushd`/`git -C` and `Call.resolved` for `REFMATRIX_ROOT=`/`--root`; P11 `_where` treats a store tree whose realpath is under `/private/tmp`, `/private/var/folders` or the hook's `$TMPDIR` as scratch (`decide(temp_roots=)`: the fixture runner passes `()`; `RMX_INSTRUCTIONS_SCRATCH_ROOTS` narrows, never widens; the test sandbox sets it empty); P12 an `export REFMATRIX_ROOT=` names its call's target and the `$PWD` form is its own `where: store` bind; P13 heads anchored at the call's start; P8 test-output-to-file and no-skipped-groups take dev-rmx-live-store's help lookahead
- **Status:** fixed 2ff1fda4
- **Tags:** i1c, denies, over-deny, shell-parse, replay
- **Prior:** `ledger-rulings#rulings` (L290 (2) anchors heads at the call's start, for P13; L320 (2) c2-S1, for P8) / unknown-transcript / check-gap (labels not checked against transcripts: the lead confirms under the M8 rubric)
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py` (`test_first_denies_fire_and_pass` P8/P10/P12 cases, `test_scratch_store_under_a_temp_root` (THE production-default test), `test_first_skills_gate` `lane-arg-*`), `tests/test_instruction_dispatch.py` (`test_deny_who_where` `var-*`); mutants in `workflow/review-output/bug380-notes.md`

### bug-381 {#bug-381}

- **Opened:** 2026-11-29
- **Release:** ~0.88.0
- **Symptom:** fix-replay2's RED (2026-11-29, `a9589709`): `git -C $X add -A` from the store tree PASSED add-all-shared-tree (`fire[30]`: "not denied with the unit's text (stdout '')"), and any `where: store` unit passed a `git -C $X` call: an unsafe pass
- **Files:** `src/refmatrix/shell_calls.py`
- **Root cause:** `calls` resolved `-C $X` with `resolve_dir`, giving `<cwd>/$X`, a directory that does not exist, so `where: store` was false and `no-store` false; the unfollowed `cd $X` path (`?cd $X`, fail-closed at cwd, P5 / L320 (4)) never saw it
- **Fix:** dispatch mode: a `-C` argument that still holds `$` after P10's resolution is `?cd <arg>`, which `_call_target` fails closed at cwd (bug-380's commit); milestone capture (non-dispatch) unchanged
- **Status:** fixed 2ff1fda4
- **Tags:** i1c, denies, fail-open, shell-parse
- **Prior:** `ledger-rulings#rulings` (L320 (4): an unresolved target fails closed, as an unresolved `cd` does) / unknown-transcript / check-gap (labels not checked against transcripts)
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py` add-all-shared-tree `fire[30]`, `tests/test_instruction_dispatch.py` `test_deny_who_where[unresolved-git-C]`

### bug-382 {#bug-382}

- **Opened:** 2026-11-29
- **Release:** ~0.88.0
- **Symptom:** green-311 (task 31.1 R2, 2026-11-29), reading the readers of a sync report: `rmx watch` (the foreground watcher, `cli.watch`'s `on_batch`) printed `synced N path(s) +a ~u -p` and nothing else for a path the sync refused per path, so a memory whose metadata is unreadable (26.2's `memory_ownership_errors`) was refused with nothing on the terminal; a refused GMD file (31.1's `gmd_refused`) would have been the same
- **Files:** `src/refmatrix/cli.py` (`watch`'s `on_batch`)
- **Root cause:** the 26.2 refusal was wired into its readers by the report key, and the 31.1 census listed the five readers of `memory_ownership_errors`; `on_batch` never read the key, so neither census found it
- **Fix:** `on_batch` prints `Error: watch flush failed: <refusal_summary>` on stderr through `sync.sync_refusals` (both kinds); the watcher keeps running and the file is refused again on its next event (`task-31.1-type-refusal` branch, GREEN commit; sha recorded at merge)
- **Status:** fixed b667a6df (merged e692cb81)
- **Tags:** sync, watch, refusal, silent-failure, task-31.1, incidental
- **Prior:** `feedback_errors_fail_loudly_on_the_console` / unknown-transcript / check-gap
- **Seen:** 1 · family silent-failure · guard prose-only (no RED test drives `rmx watch`; named for ch-test-engineer in the 31.1 GREEN summary)

### bug-383 {#bug-383}

- **Opened:** 2026-11-29
- **Release:** 0.90.1
- **Symptom:** ADR 0006's census (adr-0006, `a1c2be17`): under `python -m refmatrix.cli -p X`, `-p` sets `_partition_override` in `__main__`, but `handoff`'s function-level `from refmatrix import cli` imports a second copy of the module and reads the override unset
- **Files:** `src/refmatrix/cli.py`, `src/refmatrix/handoff.py:757,788`, `src/refmatrix/telemetry.py:1012`
- **Root cause:** module state held in `cli.py` and read back through an engine-to-cli import: `-m` runs the file as `__main__`, so two module objects exist and only one holds the flag; the `rmx` console script imports `refmatrix.cli` once and is not affected
- **Fix:** FIXED `d9a48a37` (29.5's merge): `cli/__main__.py` imports the package, so a `-m` process holds one copy of the CLI and `-p` reaches every reader; 29.5's R0 item 5: of the production `-m` spawn sites only save-state's `finalize_save_state` reached the two-copy path
- **Status:** fixed
- **Tags:** cli, partition, module-state, adr-0006, 29.5
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_fork_safety_reexec.py::test_a_python_m_process_holds_one_copy_of_the_cli`

### bug-384 {#bug-384}

- **Opened:** 2026-11-29
- **Release:** ~0.88.0
- **Symptom:** fix-replay2's notes on bug-380 (`80d0c44e`, `#traps` 3, 4 and 7): (a) P5's fresh set is a whole-command regex that ignores order, so `S=$(mktemp -d); S=<dev tree>; cd $S && git add -A` may be judged no store; (b) after an unresolved `cd $X`, `export REFMATRIX_ROOT=$PWD/…` is judged at a no-store cwd and passes (the text bind fired before bug-380); (c) `hook_temp_roots`' guard that ignores a `$TMPDIR` at `/` or at or above the home has no test
- **Files:** `src/refmatrix/instructions.py`, `src/refmatrix/shell_calls.py`, `.claude/triggers/no-store-export.md`
- **Root cause:** (a) P5 predates the ordered resolver bug-380 added and was kept by L341 (3); (b) bug-380 moved the `$PWD` form onto `where:` with L324 (2)'s at-cwd rule, which passes from a no-store cwd; (c) the guard was written without a must-fail case
- **Fix:** small fix after bug-380 (L345): one ordered resolver, last unconditional assignment wins, P5's forms become cases of it; `$PWD` after an unresolved `cd` fires `no-store-export`; a must-fail case per guard leg
- **Status:** fixed 87c73eaa
- **Tags:** instructions, deny, under-match, p5, pwd, tmpdir, bug-380
- **Prior:** `ledger-rulings#rulings` (L288 P5, L324 (2)) / read / check-gap
- **Seen:** 1 · family other · guard prose-only

### bug-387 {#bug-387}

- **Opened:** 2026-11-29
- **Release:** 0.89.0
- **Symptom:** bsd-pass-r4, 2026-11-29: regenerating this repo's installed agents after a core edit (`compose.install_composition(..., force=True)`, the path of `install-hooks --apply --force`) wrote `id: ch-bsd` over `.claude/agents/ch-bsd.md`'s `id: refmatrix/ch-bsd`, which 10 docs link to (`[[refmatrix/ch-bsd#…]]`). RED at `ad42b165` (lane `bsd-pass-r4-bug387-red`): `E AssertionError: --apply --force reset the project's own id: ['id: ch-bsd']`
- **Files:** `src/refmatrix/compose.py` (`_decide`)
- **Root cause:** `_decide`'s agent/command branch kept the project's own `id:` (`keep_id`) only for an out-of-sync `skills:` line; a copy whose core differs (a release edit or a hand edit) was written under `--force` as the raw render, the core's `id:` included (since `4d171f72`, H1.c1 GREEN; carried into `_decide` at `1991a404`)
- **Fix:** the forced write goes through `keep_id(render, installed)` as the out-of-sync branch does: `bd268a45` merged `f874e9a5`
- **Status:** fixed `bd268a45`
- **Tags:** compose, install-hooks, force, gmd-id, h1c
- **Prior:** `task-H1.a-reconcile-shipped-files#ac-2` / read / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_composition.py::test_agent_render[force-keeps-project-id]`

### bug-388 {#bug-388}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890 r1 B1 ([[bsd-0890-r1-0e02f931#b1]], 2026-11-29; PATTERN [[bsd-pattern-unresolved-target-judged-at-cwd]], third sighting after bug-381 and bug-384 (b)): through `instructions.fire` on the compiled table, as a subagent from a clone, `cd $FOO; cd <dev tree> && rmx sync`, `cd $FOO && git -C <dev tree> add -A`, `cd $FOO && rmx --root <dev tree> sync`, `cd $FOO && REFMATRIX_ROOT=<dev tree>/.refmatrix .venv-eval/bin/rmx sync`, `cd $FOO; pushd ~/claude_tools/refmatrix && git add -A` and `S=$(mktemp -d) && cd $S && cd .. && cd <dev tree> && rmx sync` each returned nothing (RED `e7f04948`, `test_a_mover_leaves_any_base`)
- **Files:** `src/refmatrix/shell_calls.py` (`move`, `resolve_dir`), `src/refmatrix/instructions.py` (`_copy_into_worktree`, `_when`, docstrings)
- **Root cause:** bug-384's `move` let an absolute path leave the `FRESH` base only and sent an unknown `?cd` base to `resolve_dir`, which returned it unchanged, so every later mover stayed unknown and `_call_target` judged the call at the envelope's cwd: closed at a store cwd, open from a no-store one (every littlebig clone). The docstrings called it "fails closed". Sibling: `_copy_into_worktree` returned False for any unknown or fresh `here` and `_when` returned False at a fresh dir before the copy state, so an absolute `.refmatrix` copy into a clone after `cd $X` passed `no-store-export`
- **Fix:** `resolve_dir` is the one place a target is decided: an absolute or `~` path leaves any base (a `..` out of the fresh base stays `?cd`); the copy state judges absolute paths after any cd and in a fresh dir; the docstrings say an unresolved target is no longer judged at cwd alone. L360 (the user, Q130 = a): a target still unresolved after that (`cd $FOO`, `cd $HOME/…`, `git -C $X`, a `$` root) is `instructions.UNRESOLVED`, UNKNOWN on `where: store` units (they ask from any cwd) and judged at cwd by every other `where:` (`_where_at`). Fix `8a7bfddd` + L360 `18e18e19` on `fix-0890-b1`; merge sha recorded by the lead
- **Status:** fixed (`c73f4852`; L420 triage 2026-12-01: c73f4852 fix-0890-b1 class fix, 0.89.1)
- **Tags:** instructions, shell-parse, where-store, fail-open, sibling, window-1, release-0890
- **Prior:** `feedback_check_the_sibling_condition#how` / unknown-transcript / check-gap (as bsd-0890 r1 labelled it)
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py::test_a_mover_leaves_any_base` (5 movers x after none / fresh / `cd $FOO;` / `cd $FOO &&` / fresh then `..`, absolute and `~`), `test_first_denies_fire_and_pass[no-store-export]` (the copy cases), the L360 cases in `test_first_denies_fire_and_pass[subagent-store-write]`, `[add-all-shared-tree]`, `[dev-rmx-live-store]` (fire from a clone) and `[push-from-deploy]` (a `where: path:` unit still passes at cwd)

### bug-389 {#bug-389}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** bsd-0890 r1 S2 ([[bsd-0890-r1-0e02f931#s2]], 2026-11-29): as a subagent from a clone, `rmx memory add --global x`, `rmx --root ~/.refmatrix sync` and `cd ~ && rmx memory add x` returned nothing from `subagent-store-write` (RED `e7f04948`, `test_first_denies_fire_and_pass[subagent-store-write]`); by a second route (the lead's ruling), a bare `rmx sync` / `rmx memory add` from a clone or scratch dir writes the global store too (RED `0a36d031`)
- **Files:** `.claude/triggers/subagent-store-write.md`
- **Root cause:** the unit's only bind was `where: store`, and `instructions.store_tree` leaves the user-level home store out (on purpose: every directory under the home would be a store tree), so no write to `~/.refmatrix` or `~/.refmatrix/global` ever held; and `cli._root` falls back to the GLOBAL store when no project store is at or above the cwd and no root is named, which the dispatcher never modelled, so a write verb from any no-store dir passed. The unit's own text says "every live store" (since I1.c, 0.88.0)
- **Fix:** `cli._root`'s walk moved to `discovery.resolve_root`, the one resolver `cli._root` and the dispatcher share; a new `where: user-store` (`instructions._opens_user_store`): a named root is that root, else the store `resolve_root` gives from the call's target (a fresh mktemp dir, P5, is a sandbox). The unit gains two binds on bind 0's command and verb list: the verbs with `--global` from any cwd, and `where: user-store`. Fixtures old -> new: pass `rmx sync` (store: absent) and pass `cd .. && rmx memory compile --apply` -> fire; new passes for a read verb, a named non-user root and `memory compile` without `--apply`. The inventory test pins every bind to bind 0's command. Fix `8a7bfddd` + `cb190153` on `fix-0890-b1`
- **Status:** fixed (`c73f4852`; L420 triage 2026-12-01: c73f4852, 3d7f3102, 0.89.1)
- **Tags:** instructions, where-store, global-store, subagent, window-1, release-0890
- **Prior:** `project-profile#corpus` / injected / salience-miss
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py::test_first_denies_fire_and_pass[subagent-store-write]`, the unit's fire fixtures (`install-hooks --check`), `test_first_denies_inventory[subagent-store-write]`

### bug-391 {#bug-391}

- **Opened:** 2026-11-29
- **Release:** 0.90.0
- **Symptom:** bsd-h1c2 r1 B1 ([[bsd-h1c2-r1-cf013d9a]] #b1, 2026-11-29): in an uncomposed project `rmx init --force` replaced an installed agent carrying `id: consu/ch-architect` and `skills: [self-audit]` with the raw core: written, backed up, then `id: ch-architect` and no `skills:` line, neither named; the same copy read `generated` in `--check` and "differs" in the writer. Composed sibling: a local-edit agent with `skills: [my-notes]` replaced under `--force` dropped `my-notes` unnamed. RED `fe82d4bd`: `E AssertionError: B1: rmx init --force reset the project's own id:` (the test's message, backticks dropped here), `E AssertionError: B1: a copy differing only in its id and skills lines was rewritten:`, `E AssertionError: B1: the dropped preload is not named:`
- **Files:** `src/refmatrix/compose.py` (`decide`, `_forced`)
- **Root cause:** `decide`'s `core` tail wrote the raw core under `--force` (no `keep_id`), its byte compare disagreed with `template_copy_class`, and `dropped` was computed only in the OUT_OF_SYNC branch: bug-387's mechanism at the sibling branch of the one it fixed
- **Fix:** every backed-up write goes through `compose._forced` (`adopt` keeps the own `id:` and stamp for any kind, every dropped `skills:` entry named with how to bind it); the `core` branch classes by `template_copy_class` (an id/skills-only copy is current): `90058036` on `task-H1.c2-replace-safely` (fixed when it merges)
- **Status:** fixed `90058036` (merged with H1.c2)
- **Tags:** compose, init, force, gmd-id, preload, h1c2
- **Prior:** `bug_registry#bug-387` / brief / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_replace_with_backup[core-force-keeps-id]`, `[core-id-skills-only-current]`, `[agent-local-edit-dropped]`; `test_every_install_writer_is_preflighted[forced]` (+ `[forced-plant]`)

### bug-392 {#bug-392}

- **Opened:** 2026-11-29
- **Release:** 0.90.0
- **Symptom:** bsd-h1c2 r1 B2 ([[bsd-h1c2-r1-cf013d9a]] #b2, 2026-11-29): with `<user home>/backups/commands` a file, `rmx init --force` (uncomposed) and `install-hooks --apply --force` (composed) exited 1 with `FileExistsError: [Errno 17] File exists: '…/backups/commands'` after the project's agent and `.git/hooks/post-commit` were replaced; no plan line printed. RED `fe82d4bd`: `E AssertionError: B2: a failed user-level backup is a traceback:` (both entry points)
- **Files:** `src/refmatrix/init_agents.py` (`_install_user_level`, removed), `src/refmatrix/hooks.py` (`install`, `_install_composed`, `_install_git_hooks`, `_install_briefing`), `src/refmatrix/compose.py` (`preflight_targets`, `place`), `src/refmatrix/cli.py` (`init`)
- **Root cause:** the user-level pair kept its own write and backup outside `compose.preflight_targets`, so its failure came after the other writers had written: PATTERN write-outside-the-preflight, third sighting
- **Fix:** the pair is a `user-command` target (`compose.user_level_targets`) checked and backed up with every other target before any write (`install`, `_install_composed`, `install_commands`, `rmx init`'s uncomposed preflight); `BackupFailed` is a ComposeRefused and an OSError; `compose.place` and the orphan sweep refuse a target no preflight saw (`WriteOutsidePreflight`): `90058036` (fixed when it merges)
- **Status:** fixed `90058036` (merged with H1.c2)
- **Tags:** compose, install-hooks, init, user-level, backup, preflight, h1c2
- **Prior:** `bsd-h1c1-c-613cedd9#c-s1` / brief / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_install_commands_user_level.py::test_a_failed_user_level_backup_replaces_nothing[composed-apply|uncomposed-init]`; `tests/test_hooks_reproducible.py::test_every_install_writer_is_preflighted[writers|writers-plant|unpreflighted]`

### bug-393 {#bug-393}

- **Opened:** 2026-11-29
- **Release:** 0.90.0
- **Symptom:** bsd-h1c2 r1 S2 ([[bsd-h1c2-r1-cf013d9a]] #s2, 2026-11-29): a pristine 0.88.0 consumer's `.claude/skills/brief/SKILL.md` read `local edit: it equals no released version`, which is false; 7 of 68 files carry a 1.0.0 body at 0.88.0 that the current 1.0.0 replaced with no bump, and VERSIONS.json had no row for it. RED `fe82d4bd`: `E AssertionError: S2: no earlier same-version row for 0.88.0's bodies: [...]`, `--history` unknown to the script
- **Files:** `src/refmatrix/templates/VERSIONS.json`, `scripts/template-versions.py`
- **Root cause:** the seeding (brief build-h1c2 #build) recorded earlier bodies only at a different version, and the script could only append a higher version
- **Fix:** `scripts/template-versions.py --history` records an older release's body before the last row of its version (never the last row; a higher version is `--append`'s); the seven 0.88.0 rows (`7b121d3d`) recorded with it; a same-version stale line reads `1.0.0 (an earlier body) -> 1.0.0`: `90058036` (fixed when it merges)
- **Status:** fixed `90058036` (merged with H1.c2)
- **Tags:** versions, templates, install-hooks, h1c2
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_hooks.py::test_template_versions[seeded-0880]`, `[history-row]`; `tests/test_hooks_reproducible.py::test_check_classes[stale-same-version]`

### bug-394 {#bug-394}

- **Opened:** 2026-11-29
- **Release:** 0.90.0
- **Symptom:** bsd-h1c2 r1 S4 ([[bsd-h1c2-r1-cf013d9a]] #s4, 2026-11-29): a project's own `.git/hooks/post-commit` (no refmatrix marker) passed `--check` as `local … (no refmatrix marker; not compared)` while `--apply` treated it as a differing copy `--force` replaces; refmatrix's sync hook never ran there and the tree read clean. RED `fe82d4bd`: `E AssertionError: S4: an unmarked post-commit passed --check:`
- **Files:** `src/refmatrix/hooks.py` (`_check_git_hooks`)
- **Root cause:** D8 routes a git hook with no marker through the helper as a local edit, but the `--check` leg kept I1.b1's "listed, never failed" for every unmarked hook
- **Fix:** an unmarked hook at a name refmatrix writes (`GIT_HOOK_SCRIPTS`, and `commit-msg` when rendered) is `local edit` with the `--force` line and fails `--check`; any other unmarked hook stays `local`. Survey (read-only, 2026-11-29): 0 of the 9 store repos (refmatrix, atldb, atlftpd, cliquedb, cliquet, orderly, viascope, thiquet, prep_prolific) carries one, so no consumer turns red: `90058036` (fixed when it merges)
- **Status:** fixed `90058036` (merged with H1.c2)
- **Tags:** git-hooks, install-hooks, check, h1c2
- **Prior:** `task-H1.c-composition-and-detection#d8` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_check_covers_git_hooks[unmarked-at-refmatrix-name]` (`[unmarked-hook-listed]` keeps the other names `local`)

### bug-398 {#bug-398}

- **Opened:** 2026-11-29
- **Release:** -
- **Symptom:** save-state, 2026-11-29 23:3x: `MEMORY.md: STILL OVER the 24000-char budget at 25148 chars — the tail WILL be cut on load; nothing left to fold (feedback entries are never folded)`. At 143 lines the file passes Claude Code's documented load limit ("the first 200 lines or 25KB of `MEMORY.md`, whichever comes first", code.claude.com/docs/en/memory.md#how-it-works; no setting or env var raises it), so the last 2 lines (chars) or 5 (bytes) are cut today: the save-states pointer, the fold line, SA-8..SA-10
- **Files:** `src/refmatrix/memory_index.py` (`MAX_LINE_CHARS = 200`, `CLASS_LINE_CHARS = 300`, the fold order)
- **Root cause:** the char budget is reached by lines, not entries: 143 entries at a median of 191 chars. The fold only removes project notes, and feedback is never folded, so once project notes are gone nothing shrinks the file; each new feedback memory pushes the tail further out. The cap belongs to the harness (25KB) and cannot be raised
- **Fix:** `MAX_LINE_CHARS` 200 → 150 (L366): the live index renders 22,695 chars; the parser's hook room uses the same constant, so the transition keeps every full hook. Test: `test_a_live_shaped_index_fits_the_load_limit_without_folding` (seen failing at `203867a7`: 28,743 chars, STILL OVER) and `test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook`. Residual, the class: feedback never folds, so the index regrows past the limit (about 9 entries of headroom); a fold or consolidation of feedback is the user's later decision
- **Status:** fixed (`646c5941`, the class fix: feedback folds into class lines, 26.10 D6, L475; bsd-0920 confirmed the live `MEMORY.md` at 23,906 chars under 24,000, 2026-12-06) — was: recurring (Seen 3: bug-042, bug-045, bug-398 are one class, feedback never folds; 0900-r1-S2; Q143) — was: merged (`89078c41`); the 18 fixture tests sized for the 200 cap fixed `f3274aa7` (sizes from `MAX_LINE_CHARS`; `fix398-verify` 819 passed, bug-155's 2); ships with the next release (H1.c2's)
- **Tags:** memory-index, MEMORY.md, harness-limit, fold, generated-config
- **Prior:** `bug_registry#bug-045` / read / check-gap
- **Seen:** 3 · family memory-session · guard `test_memory_index_char_budget.py::test_a_live_shaped_index_fits_the_load_limit_without_folding`

### bug-400 {#bug-400}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** build-h1c2's hint census (H1.c2 summary `#fc2-census`, 2026-11-30): `install-hooks --check` on a project missing its rendered `commit-msg` git hook says `run rmx install-hooks --apply --force`
- **Files:** `src/refmatrix/hooks.py` `_check_git_hooks` (I1.e's line)
- **Root cause:** the line names `--force` for a missing file; plain `--apply` writes a missing hook (`decide`, current None), and `--force` also replaces every other local edit in the project (backed up). Same family as the PATTERN hint-route-not-followed: a printed remedy no test follows
- **Fix:** folded into bug-406's fix (fix-0900-b2 `8cf5583a`): the line names `rmx install-hooks --apply`, and it is printed with no `.git/hooks` directory too. Seen failing at `507129da` (`b2-red-507129da`): `bug-400: the missing line names rmx install-hooks --apply --force, but rmx install-hooks --apply already fixes it, and --force also replaces every other local edit`
- **Status:** fixed `e1e876a1` (merge of fix-0900-b2; bsd-0900 confirm by probe: GO)
- **Tags:** install-hooks, git-hooks, hint, check
- **Prior:** `bsd-pattern-hint-route-not-followed#class-fix` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_every_git_hook_hint_works[*-missing]` (a `--force` route must need `--force`)

### bug-401 {#bug-401}

- **Opened:** 2026-12-01
- **Release:** 0.90.0
- **Symptom:** agent-defs' merge verify on `98972d21` (2026-11-30): 9 failed in `test_hooks_reproducible.py::test_check_classes[stale-*|pending-major-skill]` and `::test_replace_with_backup[*-stale-replaced]`: `fixture: the script did not append the 1.1.0 rows: ... skills/self-audit/SKILL.md: its body changed with no version bump (still 1.1.0 ...)`
- **Files:** `tests/instruction_units_support.py` `build_newer_site`, `tests/test_hooks.py`, `tests/test_hooks_reproducible.py`, `tests/test_install_commands_user_level.py`
- **Root cause:** H1.c2's fixtures planted "newer releases" of real templates at absolute versions (1.1.0, 2.0.0) and printed pairs like `1.0.0 -> 1.1.0`; agent-defs' L363 bump of self-audit to 1.1.0 made the plant equal the file's own version, so the fixture failed, not the class under test
- **Fix:** `version_above` / `newer_pair` / `build_newer_site(dest, part)`: every plant is relative to the file's own version, five callers (agent-defs `98972d21`, `5b6d7933`; verify 140 + 1429 passed)
- **Status:** fixed `5b6d7933` (merged with agent-defs)
- **Tags:** test-fixtures, template-versions, h1c2, agent-defs
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only (the shared helper; nothing stops a new literal pair)

### bug-403 {#bug-403}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 B1 (2026-11-30): with the `instructions` option off (every consumer's default), the agent-ledger hooks' failures go to `hook_failures.jsonl` and are never said: 2 counted entries, 0 SessionStart report entries; hooks.py:581 and INTEGRATION.md:200 say "said at the next SessionStart"
- **Files:** `src/refmatrix/hooks.py` (`_add_agent_ledger_entries`, the SessionStart report entry), `docs/INTEGRATION.md`
- **Root cause:** i1b3-r1-B3's class fix coupled the report to the option, and no census check catches a counted producer added later
- **Fix:** `hooks._add_failure_report_entry`, called last in `_claude_hook_block`, renders the SessionStart report whenever the render holds a `_counted` command on that store, option on or off (`_add_instruction_entries` no longer renders it); docstrings and INTEGRATION.md corrected. M2 folded: `failure_report` reads the said rows as one file position (`_said_rows`), so 0.89.1's dispatcher-named rows are not said again; `FAILURE_KINDS` / `_failure_kind` are the one split (telemetry uses it). M1: both ledger entries carry `timeout: 10`. Seen failing at `81ac547a` (log `fix0900-red`), fixed at `a9d009ca`
- **Status:** fixed `a9d009ca` on fix-0900 (fixed when it merges)
- **Tags:** hooks, agent-ledger, silent-failure, counted
- **Prior:** `bsd-i1b3-r1-7b6c8bef#b-3` / read / salience-miss
- **Seen:** 1 · family silent-failure · guard `test_hook_wiring.py::test_every_counted_producer_is_reported_at_session_start` (the producer census over every option setting, two planted bypasses seen flagged), `::test_agent_ledger_failures_are_counted[off]`, `::test_a_failure_row_is_said_once_across_releases`

### bug-404 {#bug-404}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 B3 (2026-11-30): `test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook` passes with the hook parser's room computed at 200 (fixture title 95 / hook 160 never reaches the loss; title 10 / hook 100 loses curated hooks 100 → 98 chars); merged with "E none" (rule 7)
- **Files:** `tests/test_memory_index_char_budget.py`
- **Root cause:** a transition guard sized to the old shape; the seen-failing step was skipped by the lead (fix-398)
- **Fix:** the guard is parametrized: `fits-the-old-cap-only` (title 10, hook 100) beside the live shape, and it renders twice at the lower cap (the second render reads the first's cuts). Seen failing on the planted mutant `75c34431` (MUTANT, branch `fix-0900-mut398`, never merged; log `fix0900-mut398`: `100-char hooks now [97, 98] chars`), passing on the real code; the old case passes the mutant, as bsd said. No production change (bsd: every reader shares the constant)
- **Status:** fixed `a9d009ca` on fix-0900 (fixed when it merges)
- **Tags:** memory-index, test-guard, seen-failing
- **Prior:** `feedback_red_test_must_fail_at_head#root` / injected / check-gap
- **Seen:** 1 · family memory-session · guard `test_memory_index_char_budget.py::test_the_first_render_at_a_lower_line_cap_keeps_every_full_hook[fits-the-old-cap-only]`; the seen-failing check the report asks of the merge (no "E none" without a named mutant and its log) is the lead's to name

### bug-405 {#bug-405}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 S1 (2026-11-30): recall-state's agents section lists teammates idle for 7 days, newest 12 by launch time, so a teammate stalled 6 h ago drops behind 14 newer idle ones ("+3 older open launch(es) not listed"); INTEGRATION.md:201 says "every teammate"
- **Files:** `src/refmatrix/agent_ledger.py`, `docs/INTEGRATION.md`
- **Root cause:** the sort key is launch time only and teammates never close
- **Fix:** `agent_ledger.open_agents` knows every open launch's activity before the cut (one stat for a launch idle by its stop, `_idle_by_stop`; a transcript tail otherwise) and lists the `waiting` ones first, then newest first; the cut line and INTEGRATION.md name the order and the cap of 12. Seen failing at `81ac547a` (log `fix0900-red`: `aledgerstall1 is not listed`), fixed at `a9d009ca`
- **Status:** fixed `a9d009ca` on fix-0900 (fixed when it merges)
- **Tags:** agent-ledger, recall-state, docs
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard `test_compaction_handoff.py::test_a_waiting_agent_is_listed_ahead_of_newer_idle_teammates`, `::test_recall_state_lists_open_ledger_agents_across_sessions_waiting_first`

### bug-406 {#bug-406}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 B2 (2026-11-30): `install-hooks --check` prints "drift .git/hooks/<name>: carries the refmatrix marker, but this version renders no such hook (remove it, or rmx install-hooks --apply --force)"; `--apply --force` leaves the hook and `--check` stays red in both project kinds
- **Files:** `src/refmatrix/hooks.py` (`_check_git_hooks`)
- **Root cause:** B3's hint-following class test derived its cases from `USER_LEVEL_CLASSES` only; no test follows any `_check_git_hooks` hint (PATTERN hint-route-not-followed, 4th)
- **Fix:** fix-0900-b2 `8cf5583a`: `_check_git_hooks` prints only through `hooks.GIT_HOOK_LINES`. A marked hook the render does not hold is an orphan (`hooks.git_hook_orphans`), removed by the one sweep `compose.remove_orphans` after the preflight. A stale generated `commit-msg` goes by plain `--apply`; an edited one, and a hook of a name this version does not render, go only by `--apply --force`, backed up first. The line names that route. Sibling fixed: the `commit-msg` was unlinked outside the preflight with no backup. bug-400 folded. Seen failing at `507129da`: `B2: rmx install-hooks --apply --force, which the unrendered-name line names, left it` (both kinds). PATTERN `#class-fix-per-function` and `#census` written
- **Status:** fixed `e1e876a1` (merge of fix-0900-b2; bsd-0900 confirm by probe: GO)
- **Tags:** install-hooks, hints, git-hooks, generated-config
- **Prior:** `bsd-h1c2-r1-cf013d9a#s1` / brief / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_every_git_hook_hint_works` (cases from `GIT_HOOK_CLASSES`, both kinds) and `::test_git_hook_hint_guard` (no line around the table; planted must-fail cases)

### bug-407 {#bug-407}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** the lead's dispatch of fix-0900 (2026-11-30): the `dispatch-red-green-gate` unit held the Agent call with "Large: RED (the test engineer) and GREEN (the implementer) in separate hands, even when the work is urgent"; this repo runs one path since L355 (one agent writes the test and the change)
- **Files:** `.claude/rmx-instructions.json` (the `practice/tdd` dispatch slot), `.claude/skills/dispatch-red-green/SKILL.md`, `src/refmatrix/templates/practices/tdd/skills/dispatch-red-green/SKILL.md`
- **Root cause:** L355 changed this repo's process; the tdd practice pack's dispatch slot is still selected here and still teaches the split
- **Fix:** none, by ruling: Q144 = L376 (2026-11-30) restored RED and GREEN in separate agents here, and the packaged tdd practice keeps its split as shipped, so the dispatch-red-green units stay as they are, with no packaged change and no local supersede. H1.c3 `c0e34de0`: tdd's stance teaches the split (AC-30)
- **Status:** closed: ruled L376: the split stands; narrowed by L386 to features and bug-fix groups (a change or a single bug fix is one agent); `dispatch-red-green` 2.0.0 classifies by kind (POP row 1j, `process-v2-texts`)
- **Tags:** instructions, practice-pack, docs, generated-config
- **Prior:** `feedback_one_process_path_cut_queue#root` / injected / salience-miss
- **Seen:** 1 · family docs-process · guard `tests/test_repo_hooks_in_sync.py::test_the_tdd_stance_teaches_the_split_and_this_checkout_carries_it` (AC-30)

### bug-408 {#bug-408}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** build-h1c3's test-first run (2026-11-30, H1.c3 `da17caa4`): a composed project never renders `.git/hooks/commit-msg`; the dev tree (composed, checks compiled, the instructions option on) has none, so I1.e's trigger one (commit-time checks) never runs in any composed project
- **Files:** `src/refmatrix/hooks.py` (`install`: `want_msg = wants_commit_msg(..., artifacts.get(compiled) if artifacts is not None else None)`; `_check_artifacts`' composed leg calls `_check_git_hooks(project_root)` with no `commit_msg`)
- **Root cause:** the commit-msg condition reads the uncomposed artifacts, which are `None` on the composed path; three sites carry the same condition
- **Fix:** H1.c3 `571ecb62` (task-H1.c3-practice): one rule, `hooks.wants_commit_msg(project_root, instructions, compiled)`, fed by `hooks.compiled_of(artifacts, composed)` at install and by the composed render's compiled bytes at both `--check` legs; `e00cbeeb` installs this clone's git hooks before the composed-checkout test. Seen failing at `11e1d0bc`: `bug-408: --apply --instructions wrote no commit-msg hook in a composed-empty project ...` (`h1c3-red2-11e1d0bc-A`)
- **Status:** fixed `571ecb62` (H1.c3 merged to master)
- **Tags:** install-hooks, commit-msg, compose, task-I1.e, generated-config
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_commit_msg_rendered_in_every_kind` (3 kinds x 3 cases) and `::test_commit_msg_one_rule` (AST: one input at every site; planted must-fail)

### bug-409 {#bug-409}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 S3, re-rated BULLSHIT (2026-11-30): the packaged `ch-doc-writer` 1.1.0 tells each instance "You MUST leverage sub-agents aggressively" and to fire `Task(ch-doc-writer, run_in_background=true)` for research and drafting, so every dispatched instance dispatches more of itself; its table also names `code-reviewer`, `security-auditor`, `test-engineer`, `docs-writer`, which do not exist; installed in this repo at 1.1.0
- **Files:** `src/refmatrix/templates/agents/ch-doc-writer.md`, `.claude/agents/ch-doc-writer.md`
- **Root cause:** agent-defs' L363 census (`ccc8b9f1`) replaced every `general-purpose` mechanically, inside ch-doc-writer with its own type; no check reads the dispatch graph the packaged texts form
- **Fix:** ch-doc-writer 1.2.0 never dispatches ch-doc-writer: research and reference lookups go to Explore (read-only), drafting stays with the instance, a document set too large goes back to the lead; "a dispatched instance dispatches nothing"; real `ch-*` / `gmd-curator` names (1.1.1, `a9d009ca`). The guard also found a second member of the class: ch-code-reviewer and ch-security-auditor invoked each other (`@...` in their Collaboration tables); ch-security-auditor 1.1.0 no longer invokes the reviewer. Guard seen failing at the 1.1.0 text (`2099e669`, log `fix0900-dgraph-at-110`: 18 problems, the self-dispatch, the four unknown types and the cycle) and at `6420aab9` (log `fix0900-dgraph-red`: the self-dispatch and the cycle); fixed at `2c02e159` (logs `fix0900-dgraph-verify-1/2`)
- **Status:** fixed `2c02e159` on fix-0900 (fixed when it merges)
- **Tags:** agents, templates, dispatch, recursion, generated-config
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `test_hooks.py::test_packaged_dispatch_graph_has_no_self_dispatch_cycle_or_unknown_type` (the dispatch graph of every packaged instruction text: no self-dispatch, no cycle, no unknown type) and `::test_dispatch_graph_guard_fails_on_a_planted_dispatch` (8 plants: self, cycle, an unknown type in each of the five forms, one in a lead skill)

### bug-410 {#bug-410}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-h1c3-early B1 (2026-11-30): three registry rows (bug-400, bug-407, bug-408) said "open: H1.c3's area", and H1.c3's spec named none of them; PATTERN handoff-without-sibling-ac's 6th sighting
- **Files:** `workflow/bug_registry.md`, `workflow/bullshit/OPEN.md` (hand-off cells), a check under `scripts/`
- **Root cause:** a hand-off is written as prose in an owner cell; nothing checks that the receiving spec holds an AC naming the bug
- **Fix:** open: a hand-off cell names `[[<spec-id>#<ac-anchor>]]`, and a check fails an open row whose anchored AC does not name the bug id; owner: the 1d builder (fix-bsdpass-l369) after 1d merges
- **Status:** fixed `92356b76` (fix-handoff-check merged to master)
- **Tags:** process, registry, hand-off, docs-process
- **Prior:** `bsd-pattern-handoff-without-sibling-ac#rule` / unknown-transcript / check-gap
- **Seen:** 1 · family docs-process · guard pending: the hand-off check

### bug-411 {#bug-411}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** fix-bsdpass-l369's SA-8 (2026-11-30): the packaged ch-bsd core's `#0a-open-findings` still reads as if every run re-checks the open OPEN.md rows, while bsd-pass 2.1.0 scopes an early look to its task (no range, no carried-over rows); the skill ch-bsd preloads wins today, the core's text misleads
- **Files:** `src/refmatrix/templates/agents/ch-bsd.md` (`#0a-open-findings`), its installed copy
- **Root cause:** the 1d fix changed the skill and its gate only; agent definitions were another builder's this release (L370)
- **Fix:** open: the core's `#0a` says an early look skips it (one line), with a version bump and VERSIONS row; owner: the next agent-definitions task (the lead assigns; an AC in that task's brief)
- **Status:** closed: process v1, retired by process v2 (L385-L387) (L420 triage 2026-12-01: process-v2.md:136; bsd-pass SKILL "no early look")
- **Tags:** agents, ch-bsd, docs, early-look
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-412 {#bug-412}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** fix-bsdpass-l369 while building bug-410 (2026-11-30): `checks._table_rows` resets its header at any non-table line; `workflow/bug_registry.md` has an HTML comment mid-table (lines 88-97) with no header after it, so every check reading the registry through `_registry_ids` / `_table_rows` sees bug-001..bug-074 only (44 of ~400 rows): `fixed-is-reachable` (R162) has never checked a later row, `never-red` (R058) was NOT affected: `_registry_ids` reads ids by line (397 ids, bug-408 among them, on master); its rejection at the fix-0900-b2 merge was `reason=_COMPOSED_NO_COMMIT_MSG`, a Name the AST read cannot see (a separate defect)
- **Files:** `src/refmatrix/checks.py` (`_table_rows`, `_registry_ids`), `workflow/bug_registry.md`
- **Root cause:** a table reader that treats any non-table line as the table's end; its checks always passed on the rows it saw, so nothing showed it had stopped reading
- **Fix:** `_table_rows(..., row_id=)` keeps the header across non-table lines and reads only rows whose first cell matches; `registry_rows` is the one reader of the registry's cells (fixed-is-reachable, handoff-ac); `_registry_ids` stays a header-free line read (registry-row, never-red). fixed-is-reachable still judges only rows newly reading `fixed` (R162), so no old row blocks a commit. Replay (`instruction-check-replay.md` `#handoff`): 537 trunk commits touching the registry since 2026-09-01, 32 → 146 commits flagged (229 problems: 221 a `fixed` row with no backticked sha, 6 a sha not yet an ancestor when recorded, all reachable now, 2 another repo's sha: bug-068 `8a65aa2`, bug-214 `74bea2d`)
- **Status:** fixed `92356b76` (fix-handoff-check merged to master)
- **Tags:** checks, registry, silent-failure, guard-cannot-fire
- **Prior:** `feedback_clean_corpus_hides_a_dead_gate#root` / injected / check-gap
- **Seen:** 1 · family silent-failure · guard `tests/test_instruction_checks.py::test_builtin[fixed-is-reachable/sha-not-ancestor-after-a-comment]`, `…[never-red/xfail-strict-row-after-a-comment]`, `…[never-red/xfail-strict-naming-no-row]`, the handoff-ac cases

### bug-413 {#bug-413}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** bsd-0900 confirm on fix-0900-b2 (2026-11-30, SKETCHY a): no test fails if `compose.remove_orphans`' `_PREFLIGHTED` check is deleted: the writer census accepts it by its label, its `unpreflighted` case covers `place` only, and the hint tests always preflight first (the old `write_files` entry had the same gap)
- **Files:** `tests/test_hooks_reproducible.py` (`_CENSUS_CASES`), `src/refmatrix/compose.py` (`remove_orphans`)
- **Root cause:** a census that trusts a writer's label instead of planting its refusal
- **Fix:** H1.c3 `f984c555` (task-H1.c3-practice): `_CENSUS_CASES` gains `unpreflighted-orphan`: `compose.remove_orphans` with no preflight raises `WriteOutsidePreflight`, the file stays. Seen failing on mutant `2cb81ea4` (side branch, never merged; the check deleted): `Failed: DID NOT RAISE <class 'refmatrix.compose.WriteOutsidePreflight'>` (`h1c3-mut39-2cb81ea4`)
- **Status:** fixed `f984c555` (H1.c3 merged to master: the AC-39 guard; the check already held)
- **Tags:** compose, preflight, census, test-guard
- **Prior:** `bsd-pattern-write-outside-the-preflight` / read / check-gap
- **Seen:** 1 · family test-isolation · guard `tests/test_hooks_reproducible.py::test_every_install_writer_is_preflighted[unpreflighted-orphan]`

### bug-414 {#bug-414}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** bsd-0900 confirm on fix-0900-b2 (2026-11-30, SKETCHY b): PATTERN hint-route-not-followed `#census` counts 108 hint-printing functions and has tabled 2; the install-hooks / init ones are "next" with no task or owner, and nothing fails when a new untabled hint function is added
- **Files:** `src/refmatrix/hooks.py`, `src/refmatrix/compose.py`, the PATTERN file
- **Root cause:** the class fix was tabled per function by hand; no ratchet
- **Fix:** H1.c3 `fec42525`, `4478c691`, `ad22f1e5`..`ab8016f8` (task-H1.c3-practice): the census is a ratchet, `test_hint_census_ratchet` (103 of 107 scopes listed by name after 29.5's move; a new one fails, a listed one that prints none fails); the install-hooks / init functions print through `compose.INSTALL_LINES` / `USER_ROUTES`, `cli/ingest_cmds.py` `init` too after 29.5, followed by `test_composition.py::test_every_install_hint_works`, which found the 5th and 6th sightings (`overlay-local-edit`; `init-at-home`, whose route prints the user-level block and installs nothing). Seen failing at `f984c555` naming the 9 (`h1c3-red3-f984c555`) and at `452a0fc4` naming `cli/ingest_cmds.py:init` (`h1c3-red295-452a0fc4`)
- **Status:** fixed `fec42525` (H1.c3 merged to master)
- **Tags:** hints, census, ratchet, generated-config
- **Prior:** `bsd-pattern-hint-route-not-followed#class-fix` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_hint_census_ratchet` (planted must-fail cases) and `tests/test_composition.py::test_every_install_hint_works`, `::test_install_hint_guard`

### bug-415 {#bug-415}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** bsd-0900 confirm on fix-0900-b2 (2026-11-30, MEH): `preflight_targets` records an orphan in `_PREFLIGHTED` even when it skipped it (edited, no `--force`), so a later forced sweep in the same process would remove it (backed up) without the writability pre-check; unreachable today (every caller passes one force value)
- **Files:** `src/refmatrix/compose.py` (`preflight_targets`)
- **Root cause:** the preflighted set records "seen", not "checked for this force"
- **Fix:** H1.c3 `24f81714` (task-H1.c3-practice): `_PREFLIGHTED` maps each target to the force it was checked under (a forced preflight covers both); `compose._preflighted` is the one check `place` and `remove_orphans` make. The sibling, a skipped local-edit target written by a later forced `place`, is fixed by the same check. Seen failing at `f984c555`: `DID NOT RAISE WriteOutsidePreflight` (`force-orphan`, `force-target`, `h1c3-red3-f984c555`)
- **Status:** fixed `24f81714` (H1.c3 merged to master)
- **Tags:** compose, preflight
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_hooks_reproducible.py::test_every_install_writer_is_preflighted[force-orphan, force-target, preflighted-read]` (the read check planted)

### bug-416 {#bug-416}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** fix0900-verify-m1.log (mini rmxtest2, fix-0900 at `625b719e`, 2026-11-30) and fix0900-guard-at-master.log (master `1ff29294`): `tests/test_plan7_10_remedy_r4.py::test_no_test_reinterprets_a_loaded_code_object_against_an_edited_file` fails: "['test_hooks_reproducible.py'] assert on inspect.getsource; snapshot the module source at import (Path(mod.__file__).read_text()) or assert on behaviour"
- **Files:** `tests/test_hooks_reproducible.py` (`_table_bypasses(_inspect.getsource(hooks_mod))`, L1155)
- **Root cause:** fix-0900-b2's test-first commit `75c4acde` read `hooks.py` through `inspect.getsource`; the guard that forbids it is not one of the nine repo guards the verify set names, so b2's verify never ran it and master went red at the merge `1ff29294`
- **Fix:** `110315d0` (fix-0900): `test_hooks_reproducible` snapshots `hooks.py`'s source at import; verified `fix0900-guardfold` (145 passed); merged `42660e50`
- **Status:** fixed
- **Tags:** tests, verify-set, guard
- **Prior:** `bsd-h1c2-r1-cf013d9a#s3` / unknown-transcript / check-gap (corrected by bsd-0900's confirm; the class is bug-417)
- **Seen:** 1 · family test-isolation · guard `test_plan7_10_remedy_r4` (caught it; outside the nine)

### bug-417 {#bug-417}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 confirm (2026-11-30, new BULLSHIT 0900-c-B1, PATTERN repeat): the verify set's repo-wide guards are a hand list (the nine in the `lane-verify` skill); `test_plan7_10_remedy_r4` is not on it, so fix-0900-b2's verify never ran it and master went red at the merge `1ff29294` (bug-416). Second sighting: h1c2-r1-S3 (the version guard, `test_template_versions`) was fixed by adding one name
- **Files:** `.claude/skills/lane-verify/SKILL.md` (`#verify-set`), `scripts/lane-mini.sh`, `scripts/lane-local.sh`, `tests/` (every repo-wide scanner)
- **Root cause:** the set of repo-wide guards is named by hand in prose, so a guard added later is in no verify set until someone adds its name
- **Fix:** `@pytest.mark.repo_guard` (registered in tests/conftest.py): the nine files the skill named carry it as `pytestmark`, and the 49 other tests the census finds listing the repo's tree carry it on the test (test_plan7_10_remedy_r4's guard, test_template_versions, the packaged-template guards among them). `scripts/repo-guards.py` lists the marked tests at a sha that a run's args do not select; `lane-local.sh` (groups A, B) and `lane-mini.sh` add them to every run that names a whole test file, refuse to run when the list cannot be read, and count them on the log's second line; a run of node ids only (a red, mutant or seen-failing run) gets none and says "0 (node-only run: not a verify run)" (amendment 3: the args' shape decides, no flag). lane-verify 1.2.0 and the ch-builder / ch-runner overlays name the mark, not nine names; verify evidence comes from a file-level run. Seen failing at `d8d61b43` (log `guardset-red`: "64 test(s) read the repo's tree without @pytest.mark.repo_guard"; "guard node missing from"), `7e6d623d` (log `guardset-red2`: "verify lanes that do not add the marked repo-wide guards: ['lane-local.sh', 'lane-mini.sh']") and `9dae1c0b` (log `guardset-red3`: "guard node added to" for a node-only run); fixed at `6ad438ac` and `d4cedd1c`. bsd-0900's confirm (`#confirm-bug417`; 0900-c-B1 left open: fixed-path readers unseen; S1: a `-k` file run counted guards pytest dropped): the census also counts a rooted one-file read (`read_text`, `read_bytes`, `open`) outside the module under test, through helpers and paths handed down; exempt for a stated reason: `src/` and code outside tests/ (`.py`, `.sh`, `bin/`, a read parsed as Python unless a test file) are the module under test, `fixtures` are test data, the test's own file, `workflow/review-output` is a run's output; an unresolvable path part counts. It found 58 unmarked (ledger, rule, doc, flags-file, pyproject, eval-artifact and test-file readers, and walkers 29.5's merge brought in), all marked (118 marked nodes). A file run with `-k`, `-m`, `--deselect`, `--ignore` is `filtered`: no guards, line 2 "(filtered run: not a verify run)"; an unparsable marked file is named and the lane refuses. Seen failing at `1f124da6` (log `guardset-red4`: the read plants "assert [] == [...]", the helper "'file' != 'filtered'", the slot run "guard node added to" with `-k`, the refusal "'repo-guards: tests/test_broken_guard.py does not parse at' in 'Traceback…'") and `f6a8b709` (log `guardset-red5`: 5 read plants unseen); the change at `09a9ed66` (log `guardset-red6`: the census "58 test(s) read the repo's tree without @pytest.mark.repo_guard", the rest pass); marks at `72b259fa`
- **Status:** fixed `72b259fa` (fix-guard-set merged to master)
- **Tags:** tests, verify-set, lanes
- **Prior:** `bsd-h1c2-r1-cf013d9a#s3` / unknown-transcript / check-gap
- **Seen:** 2 · family docs-process · guard `tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark` (the census: a test that lists the repo's tree, or reads a file of it outside the module under test, without the mark fails; 10 planted cases), `tests/test_test_lanes.py::test_a_slot_run_carries_every_marked_repo_guard` (a file run adds the marked guard it does not name, once; a node-only or filtered run adds none and says why; node ids beside a file make a file run), `::test_a_run_whose_repo_guards_cannot_be_listed_does_not_run` (exit 2, no slot, the file named) and `::test_every_verify_lane_adds_the_marked_repo_guards` (both lanes call the helper; planted removal)

### bug-418 {#bug-418}

- **Opened:** 2026-11-30
- **Release:** 0.90.1
- **Symptom:** bsd-0900 confirm (2026-11-30, B3 not closed): bug-404's fix gives bug-398's transition guard a case that fails on a planted mutant, but B3 was rated BULLSHIT as a repeated breach of rule 7 (seen failing first), and no mechanism enforces it: a merge or summary can still carry an `E none` seen-failing entry with no mutant
- **Files:** `src/refmatrix/checks.py` (the `seen-failing` builtin, R057)
- **Root cause:** the seen-failing check accepts any text after `E`, so `E none` passes
- **Fix:** `builtin_seen_failing` reads each naming line's error (`_error_text`: the text after `E`, or a table row's `E …` cell, else its last other cell) and fails a test whose every naming line gives no error, judged by the E text's FIRST WORD (`none`, `n/a`, `nothing`, `passes`/`passed`, `no error`, a dash, or empty; prose after it does not count: 89078c41's `E none: a transition guard (bug-193), passes at the base by design` fails), unless that line names a mutant, a hex token that is a commit of the repo judged, and a `.log` present under `workflow/review-output/` at the commit judged (`_names_mutant_and_log`). Fold after bsd-0900's confirm of B3 (NO-GO at `957dcb2e`: a whole-piece compare and a three-token exception). A renamed or xfail entry keeps its own pass
- **Status:** fixed `ca6d02f7` (fix-handoff-check merged to master; the B3 fold)
- **Tags:** checks, seen-failing, rule-7
- **Prior:** `feedback_red_test_must_fail_at_head#root` / injected / check-gap
- **Seen:** 1 · family test-isolation · guard `tests/test_instruction_checks.py::test_builtin[seen-failing/test-named-e-none]`, `…[…-in-table-row-e-dash]`, `…[…-e-none-colon-prose]` (89078c41's line), `…[…-e-none-period-prose]`, `…[…-e-na-dash-prose]`, `…[…-e-none-fake-mutant]`, `…[…-e-none-with-mutant-and-log]` (a real commit and a present log passes)

### bug-419 {#bug-419}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's AC-S1 re-measure on a copy of the live memory dir and catalog (2026-11-30): `impression_bsd_ledger_2026_11_25` is on disk but has no memory row in the store; the 26.7 render keeps a line for it rather than drop it
- **Files:** `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/` (the impression file), the live store's memory partition
- **Root cause:** not known: the bridge never wrote the row (a skipped file not counted, or a refusal not seen); to be found from the bridge's last runs
- **Fix:** open: the lead, after the 0.90.x deploy: run the bridge on a copy, read its skip/refusal output; a re-bridge is a live write, announced and backed up
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one live-store memory row missing; cause unknown)
- **Tags:** memory-bridge, data
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard pending

### bug-420 {#bug-420}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's AC-S1 re-measure (2026-11-30): `reference_utilities_dir` is stored with memory type `curated` while its file's `metadata.type` is `reference`
- **Files:** the live store's memory row; `reference_utilities_dir.md`
- **Root cause:** not known: a stale row from before the file's type changed, or the bridge's type mapping; to be found
- **Fix:** open: the lead, with bug-419 (same probe on a copy)
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: stale row type vs file type, cause unknown)
- **Tags:** memory-bridge, data, mtype
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard pending

### bug-421 {#bug-421}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-267's open item (26.7 at `257fe8f6`, 2026-11-30): the CLI's in-process bridge (`cli.py:11546`, the daemon-down path) passes no `read_graph`, so an organised dir's index renders from the last snapshot with its dated note, not from the writer's graph (AC-B1 holds for the daemon path only)
- **Files:** `src/refmatrix/cli.py` (the in-process `ingest-gmd` bridge), after 29.5 `cli/`
- **Root cause:** the `cli.py` edit waits for 29.5's window (R9), like AC-B5's four CLI cases
- **Fix:** open: build-267 (`memory_index` owner, L370) with AC-B5 after 29.5 merges: the in-process bridge passes the graph read over its own store, plus a test through the CLI with the daemon down
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089; cli/__init__.py:1590 read_graph=_bridge_index_graph)
- **Tags:** memory-index, cli, bridge
- **Prior:** `bsd-267-early-82fb6fd8#b1` / brief / check-gap
- **Seen:** 1 · family memory-session · guard pending: the CLI case

### bug-422 {#bug-422}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** 29.5's open item 1 (`890bf8b3`, 2026-11-30): `python -m refmatrix.cli daemon start --bogus` printed `Usage: cli.py daemon start [OPTIONS]` before the package move and prints `Usage: __main__.py daemon start [OPTIONS]` after, when the macOS fork-safety re-exec runs; without the re-exec both print `Usage: python -m refmatrix.cli ...`
- **Files:** `src/refmatrix/cli/__main__.py`, the fork-safety re-exec in `src/refmatrix/cli/__init__.py`
- **Root cause:** the re-exec re-runs `sys.argv[0]` as a script, which is now `cli/__main__.py`, so click takes the program name from that file; only usage and error lines of `-m` runs differ (the four spawn sites never print help)
- **Fix:** none: accepted by the lead's ruling before the merge (29.5 summary `#behaviour`, case 1: no test, template or caller parses the program name; no `prog_name` added). Logged here after the merge by mistake; kept as the record
- **Status:** closed: accepted
- **Tags:** cli, fork-safety, adr-0006, 29.5
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-424 {#bug-424}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 S3 ([[bsd-267-257fe8f6#s3]], 26.7 at `257fe8f6`): every save-state bridge and SessionStart catch-up in a marked dir holds the daemon's `_store_lock` for about 2.3-3 s while `graph_from_store` runs 1,384 queries on the writer
- **Files:** `src/refmatrix/daemon.py:5948`, `src/refmatrix/memory_index.py` (`graph_from_store`)
- **Root cause:** AC-B1 reads the graph on the writer; the read was never timed on the live catalog
- **Fix:** open: build-267, with 267-B1's cheap `graph_from_store` (partition-scoped `memory_edges`, subject leaves in one query)
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1473 one join)
- **Tags:** memory-index, lock, latency, 26.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-425 {#bug-425}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M1 ([[bsd-267-257fe8f6#m1]]): the save-state result carries no index outcome; an index refusal or the "no daemon graph" note reaches an MCP caller only as server stderr
- **Files:** `src/refmatrix/handoff.py` (`_ss_update_index`, the result dict)
- **Root cause:** the index report goes to stderr (stdout is MCP's channel, bsd-bug-041 b-2) and the result was never given a field
- **Fix:** open: build-267: an `index` field in the save-state result (outcome, refusal reason)
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 handoff.py:810 index outcome returned)
- **Tags:** memory-index, save-state, mcp
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-427 {#bug-427}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M3 ([[bsd-267-257fe8f6#m3]]): `memory_edges` is not partition-scoped, so `no_line` and `encoded_as` are keyed by memory name across every partition; nothing guards encoded-as; its `skipped` counts are discarded at `memory_index.py:1504`
- **Files:** `src/refmatrix/memory_index.py` (`memory_edges`, `graph_from_store`)
- **Root cause:** the edge read walks every partition's rel edges
- **Fix:** open: build-267, with 267-B1's partition-scoped `memory_edges`; the skipped count reported
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1473 partition-scoped, skips counted)
- **Tags:** memory-index, partition, supersede
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family graph-consistency · guard prose-only

### bug-428 {#bug-428}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M4 ([[bsd-267-257fe8f6#m4]]): `Reach.checked` is `len(disk)` by construction, so the test's `checked == len(collect)` kills only the empty-set mutant
- **Files:** `src/refmatrix/memory_index.py` (`check_reach`), `tests/test_memory_index.py`
- **Root cause:** the count is derived, not observed
- **Fix:** open: build-267: `checked` counts the memories a route was run for
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:1553 checked per route)
- **Tags:** memory-index, tests
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-430 {#bug-430}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 M6 ([[bsd-267-257fe8f6#m6]]): `python -m refmatrix.memory_index --allow-shrink` exits 0 when the write refused; `render_memory_index_line` prints "regenerated (0 line(s))" above "index left untouched" (the 26.6 shape)
- **Files:** `src/refmatrix/memory_index.py` (`main`), `src/refmatrix/ingest_gmd.py` (`render_memory_index_line`)
- **Root cause:** the exit code and the report line read the call, not its outcome
- **Fix:** open: build-267: a refused write exits non-zero; the report prints the refusal only
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 memory_index.py:2381 refusal exits rc)
- **Tags:** memory-index, exit-code
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-431 {#bug-431}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-0900's bug-417 confirm, S2 ([[bsd-0900-r1-e01aaa82#confirm-bug417-s2]]): the node-only exemption (a node-id lane run carries no repo guards) is enforced only by lane-verify 1.2.0's text and log line 2's label; nothing checks that verify evidence a summary cites comes from a file run
- **Files:** `scripts/lane-local.sh`, `scripts/lane-mini.sh`, `scripts/repo-guards.py`, the merge-side checks
- **Root cause:** the exemption was added for cost (593 s of guards per file run) with no consumer-side check
- **Fix:** open: fix-0900 or the next lane owner: a merge-side check that every cited verify log's line 2 reads "by scripts/repo-guards.py" with N > 0, or node-only only with a stated reason
- **Status:** closed: process v1, retired by process v2 (L385-L387) (L420 triage 2026-12-01: process-v2 #changes 1)
- **Tags:** lanes, verify-set, repo-guards
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-432 {#bug-432}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-0900's bug-417 confirm, MEH ([[bsd-0900-r1-e01aaa82#confirm-bug417-meh]]): the repo-walk census misses idioms it does not claim (a module-level list fed to `@pytest.mark.parametrize`, a walking fixture, a class `setup_method`, a `git ls-files` read); no live instance found
- **Files:** `tests/` (the repo_guard census)
- **Root cause:** the census matches the shapes it was written for
- **Fix:** open: two plants when the census is next edited
- **Status:** withdrawn: never reproduced; reopen if a repo-reading test escapes the census in an idiom it misses (L577, 6b-withdraw-pass)
- **Tags:** repo-guards, census, tests
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-433 {#bug-433}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** bsd-267 confirm MEH ([[bsd-267-257fe8f6#confirm-b2]]): `index.unnamed` in the save-state result is computed before `finalize_save_state`'s bridge, so when compose's index write was refused or failed and the bridge's later write lands, the line says "does not name" about an index that does name the save-state
- **Files:** `src/refmatrix/handoff.py` (`compose_save_state`, `finalize_save_state`)
- **Root cause:** the outcome is read once, before the second writer runs
- **Fix:** open: build-267: recompute `unnamed` after the bridge (fold if one line)
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 handoff.py:871 pops stale unnamed)
- **Tags:** memory-index, save-state
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-434 {#bug-434}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** 267-B4, re-rated SKETCHY by L381 ([[bsd-267-257fe8f6#confirm-b4]]): `test_save_state_is_bounded_when_the_daemon_cannot_answer` resumes the stopped daemon 20 s past the 3 s budget (`GATE_MARGIN_S = 20.0`), so a read that ignores the deadline and waits the 10 s default (mutant `8c633e3e`) passes all three cases
- **Files:** `tests/test_memory_index.py`
- **Root cause:** the discriminator was sized to the one named mutant (30 s)
- **Fix:** open: build-267: resume the daemon soon after the budget (or a test-sized default far above the gate); `8c633e3e` and `f7ff0041` seen failing
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 NO_DEADLINE_GRAPH_S knob)
- **Tags:** memory-index, tests, deadline
- **Prior:** `bsd-pattern-test-sized-below-its-property#shape` / read / check-gap
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-435 {#bug-435}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** 267-B5, re-rated SKETCHY by L381 ([[bsd-267-257fe8f6#confirm-b5]]): nothing fails a refusal that `_write_organised` prints around `memory_index.REFUSALS`, so a new free-form remedy would pass
- **Files:** `src/refmatrix/memory_index.py` (`_write_organised`, `_refuse`), `tests/test_memory_index.py`
- **Root cause:** the table exists but nothing forces its use
- **Fix:** open: build-267: an `ast` census of `_write_organised` (every refusal through `_refuse`) with a planted must-fail
- **Status:** fixed (`8982e089`; L420 triage 2026-12-01: 8982e089 test_memory_index.py:1854 ast census)
- **Tags:** memory-index, hints, census
- **Prior:** `bsd-pattern-hint-route-not-followed#class-fix-per-function` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-436 {#bug-436}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** Every mini-lane run that reaches `tests/test_declared_python_floor.py` exits 1 with no failed test: "SkipGate: 1 skip(s) not pinned ... SKIPPED-UNPINNED tests/test_declared_python_floor.py::test_every_src_module_compiles_on_the_declared_floor: Skipped: no python3.10 on this machine" (fix-0900 `guardset-verify2-mini` at `9682d349`: 1034 passed, 2 skipped, exit 1; first seen in `t03-fold-green-verify` at `1bb7e9d3`, 2026-11-15, never logged)
- **Files:** the mini lane environment; `tests/test_declared_python_floor.py`
- **Root cause:** the mini's lane accounts have only MacPorts python3.14; the workstation has `/opt/local/bin/python3.10`, so the local lane runs the floor check and the mini cannot. The skip is loud by design (bug-046's guard), so every mini verify set that carries the repo guards reads exit 1 while its tally is clean, and an agent must tell this exit from a real one by hand
- **Fix:** provisioned (L402, Q168 = a, 2026-11-30): MacPorts `python310` 3.10.22 on the mini (`/opt/local/bin/python3.10`; `port select` not run, so `python3` stays 3.14); `mini-floor-436` at `14b2412a`: `test_every_src_module_compiles_on_the_declared_floor` 1 passed, exit 0, no skip
- **Status:** fixed (live step, no sha; evidence `workflow/review-output/mini-floor-436.log`)
- **Tags:** tests, mini-lane, environment, skip-gate
- **Prior:** `bug_registry#bug-297` / read / check-gap
- **Seen:** 1 · family test-isolation · guard `tests/conftest.py` SkipGate (fails the run; the gap is the host)

### bug-437 {#bug-437}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** never-red cannot read an xfail reason held in a name: at the b2 merge it stopped with `reason=_COMPOSED_NO_COMMIT_MSG` (an `ast.Name`), the same at master and on fix-handoff-check (fix-bsdpass-l369's report, 2026-11-30)
- **Files:** `src/refmatrix/checks.py` (`builtin_never_red`)
- **Root cause:** the check reads only string-literal `reason=` arguments; a module constant is unreadable, so a strict xfail whose reason is a constant is judged as naming no row
- **Fix:** open: resolve a module-level `Name` to its string constant (or require literal reasons by a lint), with a planted case; a `src/` change, so RED and GREEN separate (L379); after fix-handoff-check merges (`checks.py` owner, L370)
- **Status:** closed: obsolete, the code it names is gone (L420 triage 2026-12-01: checks.py:1043 never-red gone)
- **Tags:** checks, never-red, ast
- **Prior:** `bug_registry#bug-412` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-438 {#bug-438}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** H1.c3's local pack skills compile but are not copied into `.claude/skills/` (build-h1c3's report, 2026-11-30, summary `task-H1.c3-practice.md` `#open`); bsd-h1c3 (partial): a local pack's rule unit is also compiled without a copy into `.claude/rules/` (the same copy step)
- **Files:** `src/refmatrix/compose.py`, `src/refmatrix/instructions.py` (the local-pack render)
- **Root cause:** the copy step exists for packaged skills only; a local pack's skill reaches the compiled units but not the directory Claude Code loads skills from
- **Fix:** open: H1.c3's owner (the H1.c builder, L370) after H1.c3 merges; a `src/` change, so RED and GREEN separate (L379)
- **Status:** withdrawn: no live consequence; reopen if a project adds a local pack with a skill or rule (L577, 6b-withdraw-pass)
- **Tags:** composition, skills, local-pack
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-439 {#bug-439}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** seen-failing counts `def test_*` lines inside string literals as added tests: the fix-guard-set merge (`f4ab9038`) was flagged for `tests/test_test_lanes.py::test_reads_the_tree` and `::test_not_a_guard`, which are defs inside the `_GUARD_CASE` fixture string (test_test_lanes.py:363-374) and are never collected
- **Files:** `src/refmatrix/checks.py` (`builtin_seen_failing`)
- **Root cause:** the added-test scan reads `def test_` lines from the diff text, not the module's AST, so a planted test inside a fixture string reads as a new test that was never seen failing
- **Fix:** open: take added tests from the AST of the file at both sides (module-level and class-level `def test_*` only), with a planted fixture-string case; a `src/` change, RED and GREEN separate (L379); after fix-handoff-check merges (`checks.py` owner, L370)
- **Status:** withdrawn: cost > saves; reopen if a second merge is flagged for a `def test_` inside a string (L577, 6b-withdraw-pass)
- **Tags:** checks, seen-failing, false-positive
- **Prior:** `bug_registry#bug-418` / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-441 {#bug-441}

- **Opened:** 2026-11-30
- **Release:** 0.90.2
- **Symptom:** After H1.c3's merge the dev tree reads not current: "missing .git/hooks/commit-msg: a check is compiled and the instructions option is on; run `rmx install-hooks --apply`" (`test_repo_instruction_artifacts_match_their_render`, merge-gate-850cbd81; devtree tier, so no lane saw it)
- **Files:** `src/refmatrix/compose.py` / `hooks.py` (the commit-msg requirement, bug-408's fix), `tests/test_repo_hooks_in_sync.py`
- **Root cause:** H1.c3 makes the commit-msg hook required whenever a check is compiled and the instructions option is on; this checkout is in window 1, where commit checks run only as the PostToolUse report, and the commit-msg hook (blocking checks) is window 2's install step
- **Fix:** the requirement waits for window 2's explicit opt-in: a recorded `commit_msg` option (`rmx install-hooks --apply --commit-msg`, default off, kept by a plain `--apply`, `--no-commit-msg` removes it) in `.claude/rmx-hooks.json` beside `instructions`; `hooks.wants_commit_msg` reads it (`recorded_commit_msg`) at every site (install, both `--check` legs), so a window-1 checkout is current without the hook and `--apply` removes a generated one; the `--check` `missing` and `not-rendered` lines name the option; the test's strict xfail and its helper are gone. Seen failing at `4b993191`: `bug-441: --apply wrote the blocking commit-msg hook in a window-1 checkout (uncomposed)` and `Error: No such option: --commit-msg` (`fix441-red`)
- **Status:** fixed `35fb30bb` (fix-441, L409; lands in 0.90.2)
- **Tags:** composition, hooks, commit-msg, windows
- **Prior:** `bug_registry#bug-408` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_commit_msg_rendered_in_every_kind[*-window-1]`, `[*-window-1-stale-hook]`, `[*-window-2-opt-in]`; `tests/test_repo_hooks_in_sync.py::test_repo_instruction_artifacts_match_their_render` (devtree tier)

### bug-443 {#bug-443}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, S3): a plain GMD citation in a local unit (`rel: amends -> [[adr-0007-instruction-architecture#practice-packs]]`) is refused as an amendment with the misleading reason "amendment changes the binding: bind[0].event"; AC-34(d) says a rel to a doc that is not a unit stays a GMD edge
- **Files:** `src/refmatrix/instructions.py:137,335-341`
- **Root cause:** every `rel: amends|supersedes` line in a local unit is read as a practice edge, whatever its target
- **Fix:** open: read a rel as a practice edge only when its target is a unit id; one agent, test first
- **Status:** withdrawn: no live consequence; reopen if as bug-438 (L577, 6b-withdraw-pass)
- **Tags:** instructions, gmd, refusal
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-444 {#bug-444}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** bsd-h1c3 (partial, S4): the CLAUDE.md stance pair can land inside its YAML frontmatter when the frontmatter holds a `# comment` line; the frontmatter is corrupted with no error (backed up first; `--check` then reports it current)
- **Files:** `src/refmatrix/practices.py:676-677`
- **Root cause:** the first-heading search does not skip YAML frontmatter or fenced blocks
- **Fix:** open: skip the frontmatter and fences when finding the first heading; one agent, test first
- **Status:** withdrawn: no live consequence; reopen if a fleet CLAUDE.md gains YAML frontmatter with a `#` line, or `install-hooks --apply` writes into one (L577, 6b-withdraw-pass)
- **Tags:** practices, claude-md, render
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-446 {#bug-446}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** A commit check whose builtin the running rmx does not have is reported as a failure with "fix it and amend": "rules builtin handoff-ac: no builtin check 'handoff-ac'" on every commit since b873aec0 (the deployed rmx 0.89.1 vs the compiled table)
- **Files:** `src/refmatrix/checks.py` (`run_checks`, the builtin lookup)
- **Root cause:** a missing builtin is an error of the check's runner (version skew), not a finding about the commit, but it is classed as a failed check
- **Fix:** open: report it as "could not run (the running rmx has no builtin X; deploy)", never as a failure to fix; one agent
- **Status:** withdrawn: covered; reopen if 0930-CF1 merges and a missing builtin still reads as a failure to fix (L577, 6b-withdraw-pass)
- **Tags:** checks, version-skew, reporting
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-447 {#bug-447}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** build-1j amendment 8 (2026-11-30): taking ch-test-engineer, ch-implementer and ch-gap-master off the composition record's roster left their `.claude/agents/*.md` copies and the two retired `*.local.md` overlays in place; the render reports "unrostered … not compared" and keeps the file
- **Files:** `src/refmatrix/compose.py` (the render's agent copies)
- **Root cause:** the render compares and writes rostered agents only; it has no rule for a copy that has left the roster, so a roster cut needs a hand `git rm`
- **Fix:** open: an orphan rule (a copy the render once wrote and the roster no longer names is removed, backed up first); build-1j removed the five files by `git rm` (`dc1e462d`)
- **Status:** withdrawn: cost > saves; reopen if a roster cut leaves a copy that is dispatched or shipped (L577, 6b-withdraw-pass)
- **Tags:** compose, roster, generated-config
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-452 {#bug-452}

- **Opened:** 2026-11-30
- **Release:** 0.90.3
- **Symptom:** `scripts/utilization.py watch` exits at its first alert of any kind, so it cannot stay armed while agents run (`feedback_keep_utilization_watch_armed`): on 2026-11-30 it exited three times in 20 minutes, on stale lane-groups registrations (finished agents "807/60 min"), on load 49.3 during a reingest, and on an advisory "POP behind build-1j4" (an agent's own commit not yet named in the POP)
- **Files:** `scripts/utilization.py` (`watch`)
- **Root cause:** every alert class ends the loop, advisory ones included, and a busy agent commits faster than the POP is updated
- **Fix:** open: advisory classes (POP drift) report and keep watching; only the classes that need the lead stop it; folds into POP row 1m (agent run limits, L403)
- **Status:** fixed `437ed6bc` (green-1m, row 1m, 0.90.3)
- **Tags:** lanes, agents, watch
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-456 {#bug-456}

- **Opened:** 2026-11-30
- **Release:** 0.90.3
- **Symptom:** ch-builder preloads neither `dispatch-red-green` nor `mutation-loop` (binds name only the cut agents); `/ch-review`, `/ch-test-gen` name ch-test-engineer and ch-gap-master (bsd-0902 S2)
- **Files:** tdd skills `dispatch-red-green`, `mutation-loop`; `.claude/commands/ch-review.md`, `ch-test-gen.md`
- **Root cause:** the L392 roster cut rebound lane-verify only
- **Fix:** built in row 1l (branch `build-1l`; status moves to `fixed <sha>` at its merge): both binds name `agent:ch-builder`; `/ch-review`, `/ch-test-gen` and the rest of the packaged chain follow process v2; the three retired agents and every packaged reference left (self-audit, commit-before-mutation, the stack cells, the commands, the agents' tables); NOT built: the check on binds naming no rostered agent (the roster-name guard below covers the three names only)
- **Status:** fixed `d9ecb747` (build-1l, row 1l, 0.90.3)
- **Tags:** composition, roster, skills
- **Prior:** `bug_registry#bug-447` / read / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_repo_hooks_in_sync.py::test_no_packaged_file_names_a_retired_agent`, `tests/test_composition.py::test_builder_preloads_the_tdd_practice_skills`

### bug-457 {#bug-457}

- **Opened:** 2026-11-30
- **Release:** 0.90.3
- **Symptom:** process-v2 `#review` and bsd-pass `#checklist-lead` item 1 say the release pass runs beside the full suite; L401 says before the cut (bsd-0902 S3)
- **Files:** `workflow/plans/process-v2.md:72`; bsd-pass SKILL.md (local :46, packaged :45)
- **Root cause:** L401 applied to `#go-no-go` only
- **Fix:** built in row 1l (branch `build-1l`; status moves to `fixed <sha>` at its merge): process-v2 `#review` and bsd-pass `#checklist-lead` item 1 (4.0.1, local copy rendered) say before the cut
- **Status:** fixed `d9ecb747` (build-1l, row 1l, 0.90.3)
- **Tags:** docs, bsd-pass, L401
- **Prior:** `ledger-rulings` L401 / read / check-gap
- **Seen:** 1 · family docs-process · guard prose-only

### bug-461 {#bug-461}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** The dev-tree store's `rmx reingest --force` (2026-11-30 15:27:39) was killed by the fleet script's 150-min timeout at 17:57:43 (rc=137, "Timeout: aborting command ``rmx'' with signal 9"); `rmx daemon status` still reads "derive[refmatrix]: ingest, semantic derived by code that has since CHANGED". The daemon (pid 16508) stayed up, no new FatalException
- **Files:** daemon ingest routes, `ingest.py` / `ingest_gmd.py` (unmeasured)
- **Root cause:** not measured; bug-252 measured the same store's forced reingest at 63 min with `--no-sessions`; this run had sessions on and a larger tree
- **Fix:** open: rerun with `--no-sessions` behind a backup and time each step, after 0.90.2 deploys
- **Status:** closed: unverifiable, no reproduction or named code (L420 triage 2026-12-01: one-off 150-min kill; not measured; see bug-252)
- **Tags:** reingest, latency, dev-tree
- **Prior:** `bug_registry#bug-252` / read / salience-miss
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-462 {#bug-462}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** At the 0.90.2 deploy, `git -C ~/refmatrix merge --ff-only 47119223` drew a PostToolUse `[rmx check]` gmd-lint failure on the release commit in `/Users/tholley/refmatrix`: "[ingest-scope] a linted GMD doc the store ingest excludes, by pattern `refmatrix` in /Users/tholley/.refmatrix/.refmatrix_ignore" for `.claude/PROJECT_PROFILE.md` and two `eval/spikes/*/README.md`; the same commit lints exit 0 in the dev tree; again at the 0.90.3 deploy (`ed83e448`)
- **Files:** the commit check's leg on HEAD, `tools/gmd/lint.py` ingest-scope rule
- **Root cause:** the deploy tree has no store of its own, so the lint resolves ingest scope against the global store's ignore file, whose `refmatrix` pattern excludes the whole deploy tree; the check runs on a fast-forward in a tree no one commits in
- **Fix:** open: skip the commit check in the deploy tree (it is never committed in), or judge ingest scope only where the tree has its own store
- **Status:** closed: duplicate of bug-448 (L420 triage 2026-12-01)
- **Tags:** checks, deploy-tree, lint, ingest-scope
- **Prior:** `bug_registry#bug-388` / read / salience-miss
- **Seen:** 2 · family generated-config · guard prose-only

### bug-464 {#bug-464}

- **Opened:** 2026-11-30
- **Release:** -
- **Symptom:** `scripts/ptest.sh --merge-gate` during a `--no-commit` merge fails `test_this_checkout_is_composed_and_current` (and, at fix-441, `test_repo_instruction_artifacts_match_their_render`): "this checkout's artifacts are not current — run `rmx install-hooks --apply`" (stale agent versions, compiled table out of sync); the same tests pass on the committed merge (`bcc06a55`: devtree 39 passed). At fix-441 the lead read the backgrounded pipeline's exit 0 (tee/tail) as the gate's and recorded "363 passed" in `15ae682e`'s message; the log's last line said FAILED
- **Files:** `tests/test_repo_hooks_in_sync.py` (`git clone --shared REPO` clones HEAD), `scripts/ptest.sh --merge-gate`
- **Root cause:** the devtree tests clone the committed HEAD but import the working tree's merged `src/`, so any merge that changes templates or the render compares pre-merge files against the merged render
- **Fix:** open: the merge gate runs those tests against the merge's tree (clone, then check out the index / `MERGE_HEAD` merge), or says they need a committed merge; the lead reads the gate's verdict line, never a pipeline's exit code
- **Status:** closed: duplicate of bug-440 (L420 triage 2026-12-01)
- **Tags:** merge-gate, devtree, test-isolation
- **Prior:** `feedback_review_clones_cannot_see_dev_tree_failures` / read / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-466 {#bug-466}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** Row 1m's D11 replay (200 sampled subagent envelopes, 85% Bash): the limits step adds 73 ms mean per subagent call (75-147 ms), inside the spec's 60-120 ms band: installed, with a queue row to move the count into the shell prefilter
- **Files:** `src/refmatrix/instructions.py` (`fire`), the generated PreToolUse command
- **Root cause:** every subagent call now starts Python to be counted (the `agent_id` literal on the PreToolUse sidecar line)
- **Fix:** open: count in the shell prefilter, start Python only near a limit or for a unit (spec-1m D11)
- **Status:** closed: shell-hook transport that the mod replaces (plan-24) (L420 triage 2026-12-01: per-subagent-call Python sidecar spawn; dispatcher moves to engine)
- **Tags:** agents, limits, latency
- **Prior:** `task-1m-agent-run-limits#decisions` / read / check-gap
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-467 {#bug-467}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** red-240 and red-241 (2026-12-01) were dispatched from briefs with no `limits:` line: the hook enforced the class defaults (active_min 180, not the briefs' 90-minute box) and neither agent was told its limits
- **Files:** `src/refmatrix/agent_limits.py`, the brief-gate trigger, the SubagentStart entry
- **Root cause:** the brief skill's item 8 is only context at the Agent call; nothing checks that a brief carries the line, and nothing gives the agent its resolved limits
- **Fix:** (2) only, as ruled (brief amendment 1, L418): `agent_limits.hold_reason`, called from `Step.begin` for a main-session `Agent` call, denies it when the brief its prompt names has no column-0 `limits:` line outside a fence, or cannot be read; the sidecar's PreToolUse line gains `workflow/agents/` beside `agent_id` (`instructions.LIMITS_LITERALS`) so the call reaches the step; branch `fix-467b`. Part (1) (telling the agent its limits) is not built here. The two dispatches were amended by hand
- **Status:** fixed (`71dc8cdb`)
- **Tags:** agent-limits, brief, subagent-start, l416
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_agent_limits.py::test_the_leads_dispatch_is_held_until_its_brief_states_its_limits`

### bug-470 {#bug-470}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `tests/test_instruction_dispatch.py::test_prefilter_starts_no_process[subagent-miss]` fails on master since 1m (0.90.3): `D2: a non-matching call started a process: 'rmx rules fire --event PreToolUse'` (found by fix-467, 2026-12-01; same E line at fd08230d)
- **Files:** `tests/test_instruction_dispatch.py`
- **Root cause:** task 1m D8 put the `agent_id` literal in the PreToolUse sidecar so every subagent call reaches the limits step; the AC-2 case still expected a subagent miss to start nothing; 0.90.3's change set did not run this file
- **Fix:** the lead's test edit (L418, `5d8a69bf`): `subagent-miss` expects a start and no output; no `src/` change; lands with bug-467 on `fix-467b`
- **Status:** fixed (`71dc8cdb`)
- **Tags:** tests, prefilter, agent-limits
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `test_prefilter_starts_no_process`

### bug-472 {#bug-472}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** `rmx memory get <name>` prints `Error: no memory matching '<name>'` and exits 0 (2026-12-01, after `rmx memory forget savestate_0f8e7d6c1111`)
- **Files:** the `memory get` command (`src/refmatrix/cli/`)
- **Root cause:** the not-found path prints an error but returns success
- **Fix:** exit non-zero on no match (feedback_errors_fail_loudly_on_the_console)
- **Status:** closed: fixed at master, verified in code, no single fix sha (L420 triage 2026-12-01: deployed rmx exits 1 on no match (checked 2026-12-01))
- **Tags:** cli, memory, exit-code
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-473 {#bug-473}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** the session start after a /clear (2026-12-01) said `rmx handoff agent: 94 agent-ledger failures since 2026-11-30T02:28:19-08:00` and `rmx handoff: 70 compaction hook failures since …`: every row was from 11-30, before 0.90.x added `handoff agent` and `handoff nudge`, and nothing on the line said they had stopped
- **Files:** `src/refmatrix/instructions.py` (`failure_report`)
- **Root cause:** each line names its first row's time (`since <ts>`) and its newest row's cause, never the newest row's time
- **Fix:** `failure_report`: every line ends `, newest <ts>`, the newest row it counts (branch `fix-hooknoise`, merged 2026-12-01)
- **Status:** fixed (`03ad49cf`)
- **Tags:** hooks, session-start, failure-report
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_hook_wiring.py::test_a_failure_line_names_its_newest_row`

### bug-474 {#bug-474}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** 15 capture rows `Error: focus hook tool: STM not written: FileNotFoundError: … <session>.focus.json.tmp` in the dev store, the last 2026-12-01T02:16
- **Files:** `src/refmatrix/stm.py` (`_save_graph`, the input hook's pre-snapshot, every fixed `.json.tmp`)
- **Root cause:** the focus graph and the pre-snapshot are written through one fixed temp name per file, so parallel captures of one session take each other's temp file (S2, 2026-11-26, fixed only the inflight write)
- **Fix:** `stm._tmp_for`: every STM temp write (11 sites) takes a per-process `.<name>.<pid>.tmp` (branch `fix-hooknoise`, merged 2026-12-01)
- **Status:** fixed (`03ad49cf`)
- **Tags:** stm, capture, race, temp-file
- **Prior:** `finished-bugs#bug-332` / read / salience-miss
- **Seen:** 1 · family memory-session · guard `tests/test_hook_wiring.py::test_no_capture_write_goes_through_a_fixed_temp_name`

### bug-475 {#bug-475}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** a subagent's report reaches the lead as a UserPromptSubmit whose prompt starts `<agent-message from="…">`; the scan-prompt and memory-recall entries searched it and injected context for the symbols in the agent's text (HF_HUB_OFFLINE, ADOPT_GRACE_S, …) on every report (2026-12-01)
- **Files:** `refmatrix.cli` (`scan-prompt`, `memory recall --stdin-json`, `curator status`), where the prompt is read
- **Root cause:** the UserPromptSubmit entries treat every prompt as the user's
- **Fix:** `stm.is_agent_message`, read in `cli._resolve_query_env`: an agent report resolves to no prompt; memory recall writes no query row and no capture (`log_query.suppress`); 03ad49cf + 94ab77ad (branch `fix-hooknoise`, merged 2026-12-01)
- **Status:** fixed (`94ab77ad`)
- **Tags:** hooks, scan-prompt, recall, injection, tokens
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard `tests/test_scan_prompt_dedup.py::test_an_agent_message_prompt_gets_no_injected_context`

### bug-476 {#bug-476}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `curator-queue: 249 curator-relevant file change(s) since last drain …` came back unchanged on every prompt of a session (2026-12-01, ~500 B each)
- **Files:** `src/refmatrix/cli/hub_cmds.py` (`curator_status`)
- **Root cause:** the UserPromptSubmit entry prints the line on every prompt and nothing keeps what was said
- **Fix:** `hub_cmds._curator_line_already_said`: with `CLAUDE_CODE_SESSION_ID` set, the line prints once per session and again when it changes (`<store>/curator_said/<session>.sha`) (branch `fix-hooknoise`, merged 2026-12-01)
- **Status:** fixed (`03ad49cf`)
- **Tags:** hooks, curator, injection, tokens
- **Prior:** `feedback_injection_presentation_rules` / injected / salience-miss
- **Seen:** 1 · family budget-latency · guard `tests/test_scan_prompt_dedup.py::test_the_curator_line_is_said_once_per_change_per_session`

### bug-477 {#bug-477}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `scripts/rmx-master grep …` (a triage subagent, 2026-12-01): `rmx-master: refused: 'grep' is not a read verb`, so subagents in littlebig clones could not grep the dev tree's store
- **Files:** `scripts/rmx-master`
- **Root cause:** the read-verb list left `grep` out: `rmx grep` folds hits into the store unless `--no-learn` (learning is off today, `~/.refmatrix/learn.off`)
- **Fix:** `rmx-master` allows `grep` and appends `--no-learn`, so it stays a read whatever the learn switch says
- **Status:** fixed (`6dea8d69`)
- **Tags:** rmx-master, subagents, read-only, grep
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-478 {#bug-478}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise` fails on master `287a7cca` (lane `lead-l2-census`, 2026-12-01): `AssertionError: assert ['daemon.py: ...s, ratchet 1'] == []`; found by arch-242 reading the code
- **Files:** `src/refmatrix/daemon.py:3553` (`_verb_schema_hashes`)
- **Root cause:** 24.1 GREEN (`3348fc44`) added `from refmatrix import verbs` in the engine, against ADR 0006 L2; `L2_RATCHET` does not list `daemon`; 24.1's lane run did not include the census file
- **Fix:** 24.2 GREEN (`af25e60b`): `daemon._verb_schema_hashes` reads the host slot (ADR 0008 #layering); `daemon.py` imports no `verbs`; `L2_RATCHET` not raised (green-242, merged 2026-12-01)
- **Status:** fixed (`af25e60b`)
- **Tags:** layering, adr-0006, census, 24.1
- **Prior:** `refmatrix/adr-0006-module-layout-and-layering` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise`

### bug-479 {#bug-479}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** `tests/test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_global` fails on master `287a7cca`: `state_cmds.py:427: binds from the package (refmatrix.cli.ingest_cmds import BridgeStartRefused, start_bridge_job)`
- **Files:** `src/refmatrix/cli/state_cmds.py:427`; `src/refmatrix/handoff.py:3140`
- **Root cause:** green-1k (`402f67bc`, 2026-11-30, task 1k D1/D2) imported a sibling member's names, against ADR 0006's member rule, and added an engine import of `verbs` in `handoff.py` past its L2 ratchet; 0.90.2/0.90.3's runs did not stop either
- **Fix:** `a5ac0e64` (fix-census, merged): `cli/__init__.py` re-exports `BridgeStartRefused` and `start_bridge_job` beside `ingest_gmd`, and `state_cmds._precompact_bridge` reads them as `_cli.<name>` (no sibling import); `handoff.py` has one `refmatrix.verbs` import, in `_verbs_late()`, which the digest writer and `focus_block` both call (`L2_RATCHET["handoff"]` stays 1). Run at `a5ac0e64`: `test_a_member_reads_the_core_late_and_holds_no_global` passes; `test_l2_the_engine_imports_of_verbs_do_not_rise` no longer names `handoff.py`, and still fails on `modgen.py: 3 imports of refmatrix.verbs, ratchet 0` (24.7, a different cause, left open for the lead)
- **Status:** fixed (`a5ac0e64`)
- **Tags:** layering, adr-0006, census, 1k
- **Prior:** `refmatrix/adr-0006-module-layout-and-layering` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_import_layering_census.py::test_a_member_reads_the_core_late_and_holds_no_global`

### bug-480 {#bug-480}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the session start after a /clear (2026-12-01) said `rmx rules: dispatcher failed 57 times since 2026-12-01T09:53:42-08:00 (last: Error: rules fire PreToolUse: /Volumes/littlebig/refmatrix-arch-242/workflow/agents/arch-242.md: line 49: `lane_runs=0` is not a positive integer)`: every tool call of arch-242 counted a failure, and its lane limit silently stayed the review default (6), not the 0 the lead meant
- **Files:** `src/refmatrix/agent_limits.py` (`hold_reason`, `has_limits_line`), `src/refmatrix/templates/skills/brief/SKILL.md` (item 8)
- **Root cause:** the lead's brief wrote `limits: … lane_runs=0` (a review agent with no lane runs); D4 allows positive integers only, and the brief skill's item 8 shows `lane_runs=N` without saying so. The dispatch hold (bug-467) checks only that a `limits:` line exists (`has_limits_line`), so a malformed line passes the hold and fails open on every later call
- **Fix:** open (a change, L413): the hold also holds an `Agent` call whose brief's `limits:` lines have problems (`parse_brief_limits`), naming each; the brief skill's item 8 says each N is a positive integer and that an agent with no lane runs says so in its rules, not with `=0`
- **Status:** withdrawn: covered; reopen if 548's fix lands and a malformed `limits:` line still passes the dispatch hold (L577, 6b-withdraw-pass)
- **Tags:** agent-limits, brief, dispatch-hold, 1m
- **Prior:** `task-1m-agent-run-limits#d4` / not-reached / retrieval-miss (session 99ebb612's transcript never opens the spec; the brief skill does not carry the rule)
- **Seen:** 1 · family docs-process · guard prose-only

### bug-481 {#bug-481}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `tests/test_compaction_handoff.py::test_a_refused_bridge_start_is_loud_counted_and_pointed_at[writer-held]` and `::test_versions_and_bridge_blocks_say_state_version_and_lag[behind]` fail with `E ModuleNotFoundError: No module named 'tests.test_plan2_remedy'` (fix-hooknoise lane r1, 2026-12-01; also at master)
- **Files:** `tests/test_compaction_handoff.py` (`_held_fx`, the lookalike daemon class)
- **Root cause:** the test fold (`472e8fb4`, 2026-11-30) moved `_PingOnlyDaemon` and `rmx_lookalike_process` into `tests/test_hook_install_and_promote.py` and deleted `test_plan2_remedy.py`; two function-local imports still named the old module, so only a run of those two tests could see it
- **Fix:** the two imports name `tests.test_hook_install_and_promote` (the lead, 2026-12-01)
- **Status:** fixed (`83b238fd`); lane `lead-bug481-482` at 83b238fd: 34 passed
- **Tags:** tests, fold, imports
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `tests/test_compaction_handoff.py` (the import fails loudly)

### bug-482 {#bug-482}

- **Opened:** 2026-12-01
- **Release:** unreleased
- **Symptom:** `tests/test_telemetry_outcomes.py` does not collect in a run that does not first put `eval/production/longmemeval` on `sys.path` (fix-hooknoise lane r2, 2026-12-01: a collection error on `import run as lme`)
- **Files:** `tests/test_telemetry_outcomes.py`
- **Root cause:** the test fold hoisted the folded file's `import run as lme` to the module top, above the `sys.path.insert` it depends on; a full suite passes only when another file inserted the path first
- **Fix:** the import sits right after its path insert (the lead, 2026-12-01)
- **Status:** fixed (`83b238fd`); lane `lead-bug481-482` at 83b238fd: 34 passed
- **Tags:** tests, fold, imports, eval
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `tests/test_telemetry_outcomes.py` (collection fails loudly)

### bug-487 {#bug-487}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** red-0904fix (session 40f5047c, 2026-12-01) started two `scripts/lane-mini.sh` runs with `run_in_background: true` at 23:18:46Z, said "Both lane runs are in progress; I'll continue when they complete." and ended its turn at 23:19:01Z. Its transcript records both `<task-notification>` (status completed, exit 0) as `queued_command` attachments at 23:19:21Z and 23:19:50Z, then nothing until the lead's SendMessage at 01:21:53Z: 2 h idle with its results on disk. The lead's /recall-state had not re-armed `scripts/utilization.py watch`, and the watch has no alert for this state anyway
- **Files:** `scripts/utilization.py` (STOP alerts: a stalled ask only), `.claude/skills/lane-verify/SKILL.md`, the `ch-builder` / `ch-runner` definitions (how an agent waits on a lane)
- **Root cause:** Claude Code queues a background task's completion for an idle teammate in the PARENT session: a `queue-operation` `enqueue` record in the parent transcript (the lead's 40f5047c.jsonl lines 215-216, 23:19:21Z / 23:19:50Z) whose content names the agent's `<tool-use-id>`; it starts no turn for it, and `remove`s it (lines 270-271, 01:21:55Z) only when something else wakes the agent (here the lead's SendMessage). The agent's own transcript gains nothing during the stall; the `queued_command` attachments are written there at the dequeue, after the wake, stamped with the enqueue time (measured by fix-487, 2026-12-01; the lead's first reading, an attachment written at enqueue time, was wrong). The lead's watch looked only for a tool call left waiting (an ask)
- **Fix:** `9879f7c4` (fix-487, a change; the lead's tests `54b516d8`, merged 2026-12-01): `agent_ledger.queued_completions` reads the parent transcript's tail for `queue-operation` enqueues naming a `<tool-use-id>` with no later remove; `last_activity` says `queued` when one names a tool call of the agent with no assistant record after it; `open_agents` reads the agent's transcript where its newest stop row puts it (it moves after a /clear) and keeps a queued stall over `idle since <stop>`; `utilization.py watch` STOP alert past 5 min; recall-state says it and the re-arm line; lane-verify `#foreground` and the ch-builder / ch-runner overlays. SA-1: a replay of red-0904fix's stall alerts at 6 min, none after the wake
- **Status:** fixed (`9879f7c4`)
- **Tags:** agents, background, task-notification, lane, utilization, harness
- **Prior:** `feedback_check_the_log_when_an_agent_idles_on_a_background_run#root` / injected / salience-miss (the lead had the rule in its index and said it would read the logs, then set no timer; the user asked "well?" 2 h later)
- **Seen:** 3 (green-216, 73 min; the 2026-11-26 utilization report's "agents idle with their runs long finished"; red-0904fix, 2 h) · family other · guard `tests/test_agent_limits.py::test_watch_stops_on_an_agent_idle_on_a_queued_completion`

### bug-489 {#bug-489}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the 0.90.4 change set at `6346b38a` (`rel-0904-changeset.log`, mini): `tests/test_repo_guards.py::test_every_repo_wide_scanner_carries_the_repo_guard_mark` failed: 4 tests read the repo's tree without `@pytest.mark.repo_guard`
- **Files:** the 4 tests the E line names; `tests/test_repo_guards.py`
- **Root cause:** tests added by process-v2-texts (`18553ced` / `d40fb7f8`) and row 1l (`495496c1` / `5b67e66d`) scan the repo without the mark; 0.90.2 and 0.90.3 ran no full suite, so nothing caught it (full-0904's reading)
- **Fix:** open: mark the 4 (a change). `f4b40714` (fix-0920b) marks the 19 at master (`test_repo_guards` census empty over them); red-248's two (`test_hooks.py`) are 24.8's and stay open
- **Status:** fixed `90e07f84` (fix-0930s marks the last two and splits test_6d_cli_bus_wait; `tests/test_repo_guards.py` fails on any new instance; 6b-withdraw-pass)
- **Tags:** tests, repo-guard, 0.90.3
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family test-isolation · guard `tests/test_repo_guards.py`

### bug-490 {#bug-490}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** the 0.90.4 change set at `6346b38a`: `tests/test_instruction_dispatch.py::test_prefilter_starts_no_process[subagent-miss]` failed: `AssertionError: D2: a non-matching call started a process: 'rmx rules fire --event PreToolUse\n'`; it passed in full-0901 (0.90.1, local slot)
- **Files:** the generated PreToolUse prefilter line, `src/refmatrix/agent_limits.py` (suspected), `tests/test_instruction_dispatch.py`
- **Root cause:** not measured; full-0904 suspects row 1m's run limits (`48a7adda`, 0.90.3), which must count every subagent call, so D2's "a non-matching call starts no process" no longer holds for subagents
- **Fix:** open: measure first; then the test's subagent case states what 1m requires, or the line skips
- **Status:** withdrawn: never reproduced; reopen if the subagent-miss case fails again in a full suite (L577, 6b-withdraw-pass)
- **Tags:** instructions, prefilter, agent-limits, 0.90.3
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/test_instruction_dispatch.py`

### bug-491 {#bug-491}

- **Opened:** 2026-12-01
- **Release:** -
- **Symptom:** full-0904 (ch-runner teammate) wrote its final report and SendMessage at 2026-12-02T02:36:43Z; neither reached the lead's session until about 04:10Z (delivered with the user's next message), while an AskUserQuestion was pending in the lead from about 02:2xZ to 04:02Z; the lead read the report from the agent's transcript at 04:02Z
- **Files:** none in rmx (Claude Code's teammate delivery); `scripts/utilization.py` cannot see it (the agent is idle, not stalled)
- **Root cause:** not measured (teammate messages appear held while the lead waits on an AskUserQuestion, and delivered only with the next user turn)
- **Fix:** open: briefs ask a teammate to SendMessage its report before its final text; the watch could flag an agent idle with an unsent final report
- **Status:** withdrawn: covered; reopen if a teammate report is lost (not delayed) (L577, 6b-withdraw-pass)
- **Tags:** agents, delivery, harness
- **Prior:** `bug_registry#bug-487` / read / novel
- **Seen:** 1 · family other · guard prose-only

### bug-494 {#bug-494}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-243: `LIMIT lane_runs 13/12. The hook reads 12 as the limit, so your raise to 15 is not seen`; the clone's brief had no amendment line.
- **Files:** `/Volumes/littlebig/refmatrix-green-243/workflow/agents/green-243.md` (the brief the limits hook reads, `agent_limits.parse_brief_limits`)
- **Root cause:** the lead appended the amendment to the clone's working copy without committing it; the agent's branch switch (probe branch `green-243-probe-watchdog`) and return dropped the uncommitted change. The hook reads the clone's file on disk.
- **Fix:** re-written and committed on the agent's branch (`9dac86e1`), master's copy matched (`d83d1afa`). Rule for the lead: an amendment in an agent's clone is a commit, never a working-tree edit.
- **Status:** withdrawn: covered; reopen if an uncommitted brief amendment is lost again (L577, 6b-withdraw-pass)
- **Tags:** limits, brief, amendment, lead
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-496 {#bug-496}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-244's report, `#slip` of `task-24.4-red-notes.md`: "I ran `find /` while looking for the engine's type files, against the brief's rule".
- **Files:** `workflow/agents/red-244.md` (hard rules: no filesystem search from `/`)
- **Root cause:** an instruction breach by the agent: the rule was in its brief and in `CLAUDE.md`-loaded memory; a second breach is BULLSHIT at the next ch-bsd pass (L380 (1)).
- **Fix:** none in code; the agent reported it. Candidate guard: a PreToolUse rule denying `find /` and `find / …` in Bash for agents.
- **Status:** withdrawn: covered; reopen if a second `find /` by an agent (L577, 6b-withdraw-pass)
- **Tags:** agent, instruction-breach, filesystem
- **Prior:** `feedback_never_search_from_root` / brief / salience-miss
- **Seen:** 1 · family docs-process · guard prose-only

### bug-497 {#bug-497}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-2610's `#open` (task 26.10 at `9cba615a`): "a stale impression lesson stays stderr-only (an existing test pins one line), so --check and the note do not name it; the missing-map finding is --check only".
- **Files:** `src/refmatrix/memory_index.py` (`_say_stale_lessons`, `check_classes`, the note line), `tests/test_memory_index.py`
- **Root cause:** 26.10 put map findings on the note line for the feedback map's own findings; two reports kept their older channel: a stale impression lesson (stderr, pinned by an existing one-line test) and a marked dir with no feedback map (`--check` only, to leave marked fleet dirs' indexes unchanged).
- **Fix:** open: in 0904-CF1's class fix (the next release), both reports reach the note line beside their stderr line, with a test through save-state and the SessionStart bridge (L445 (3)).
- **Status:** fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03)
- **Tags:** memory-index, class-map, hook-path, stderr
- **Prior:** `2026-12-01-pattern-scan-hook-stderr-not-a-surface` / brief / salience-miss
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-498 {#bug-498}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): 2 of 53 `rmx_query` daemon-op probes took 6.8 s and 42.2 s, each returning at the second `rmxd.log` logged a `watch flush`.
- **Files:** `src/refmatrix/daemon.py` (`_op_query`, `_store_lock`)
- **Root cause:** the query op takes the writer lock though it only reads; the CLI twin reads the snapshot in process, so `cli.log` never showed the wait.
- **Fix:** `_op_query` (no `explain`) reads the snapshot off `_store_lock` (`8a24074c`); `--explain` stays on the writer (`af799c96`); bsd-fix498 folds: the watch flush requests a snapshot after a flush that wrote (S1) and the writer fallback is bounded by `writer_wait_s=0` (S3) (`2e05dfc6`); merged `d927711a`.
- **Status:** fixed (`8a24074c`, reachable from master)
- **Tags:** query, lock, daemon, latency
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-499 {#bug-499}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): 3.31 s against 0.75-1.0 s with a valid cache on a quiet copy; the 4 live calls after a write took 3.9-5.2 s and all skipped the rerank.
- **Files:** `src/refmatrix/context.py` / `daemon.py` (the adjacency cache, the snapshot store per call)
- **Root cause:** the adjacency cache key changes on every write and the op opens a fresh snapshot store each call, so the first read after a write pays the rebuild inside its own budget.
- **Fix:** the daemon builds the new snapshot's adjacency off the request path (`Daemon._warm_adjacency`, `_start_adjacency_warm`, woken by `_snapshot_catalog`), keyed by the snapshot file's identity (`199dc57c`); merged `6abd3d89`.
- **Status:** fixed (`199dc57c`, reachable from master)
- **Tags:** context, adjacency, cache, rerank
- **Prior:** `bug_registry#bug-243` / unknown-transcript / check-gap (the lead sets reach and class under the M8 rubric)
- **Seen:** 1 · family budget-latency · guard `tests/test_adjacency_cache.py::test_first_context_after_a_write_meets_a_warm_adjacency`

### bug-500 {#bug-500}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** measured by perf-slowverbs, `workflow/measurements/slow-verbs-2026-12-02.md` (branch `perf-slowverbs` `650a1a45`): one copy measurement, 8.75 s for two new docs; live bursts of continuous `facts.log` growth of 16 s and 60 s.
- **Files:** `src/refmatrix/daemon.py` (the watch flush), `src/refmatrix/store.py` (`upsert_entity`)
- **Root cause:** the flush holds the lock across the batch instead of yielding between files as the ingest jobs do.
- **Fix:** the watch flush syncs per chunk (`_sync_watch_batch`), yielding `_store_lock` between chunks (`8a24074c`); merged `d927711a`. Cross-chunk bold-label and ADR refs: bug-508.
- **Status:** fixed (`8a24074c`, reachable from master)
- **Tags:** flush, lock, daemon
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-507 {#bug-507}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** bsd-fix498 (`workflow/bullshit/2026-12-02-bsd-fix498-1078f3df.md`) or fix-498's summary (`#open`), M3: the flush-yield test does not assert the queued flush carried all 6 paths.
- **Files:** `src/refmatrix/daemon.py`
- **Root cause:** see the symptom; found reviewing fix-498 (bug-498, bug-500).
- **Fix:** open.
- **Status:** withdrawn: no live consequence; reopen if the flush-yield path is edited, or a queued flush drops a path (L577, 6b-withdraw-pass)
- **Tags:** fix-498, lock, flush
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-512 {#bug-512}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-244's touched-module sweep (`green-244-c.log`) and its base run (`green-244-base-docs.log`, 2 failed, 5 passed): E line `- .main` (231 visible commands)` against `+ .main` (230 visible commands)`: `test_docs_generated.py::test_cli_tree_section_equals_its_render` and `::test_check_mode_reports_drift_and_apply_fixes_it` fail on the lane: the committed cli-tree section says 231 visible commands, the lane's render 230; same E lines at base `3426a12f`.
- **Files:** `docs/` cli-tree section, `tests/test_docs_generated.py`
- **Root cause:** not diagnosed: the dev tree's render and the lane's differ by one visible command (an environment-dependent command, or a section regenerated from a tree with one more).
- **Fix:** open.
- **Status:** fixed `90e07f84` (fix-0930s regenerated the cli-tree section; `scripts/gen-cli-tree.py --check` reads ok at `0f8b45a0`; 6b-withdraw-pass)
- **Tags:** docs, cli-tree, generated, lane
- **Prior:** `none` / n/a / novel
- **Seen:** 2 · family generated-config · guard prose-only

### bug-513 {#bug-513}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** green-244's summary `#open` item 3 and `#census`: 24.2a R13's code-scan check for default bounds outside `@verb` misses `hub.rpc(timeout=30.0)` and module constants (`_MATRIX_WRITE_BUDGET_S`, `DERIVE_DENOTES_TIMEOUT_S`); widen it (arch-244 a2 (a)).
- **Files:** `src/refmatrix/hub.py`, `src/refmatrix/verbs.py`, the R13 check
- **Root cause:** the check matches inline literals in a verb body only; a keyword default on a call and a module constant are other forms.
- **Fix:** open.
- **Status:** withdrawn: cost > saves; reopen if a default bound outside `@verb` causes a timeout mismatch, or R13 is next edited (L577, 6b-withdraw-pass)
- **Tags:** verbs, timeouts, task-24.4
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-528 {#bug-528}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** arch-cf1, writing CF1's spec (read-only on the live state): `hook_failures.jsonl` holds 258 rows, 70 of kind `handoff`; `_said_rows` answers 83, so each SessionStart reports the other 175 rows again. Seen at this session's start: `rmx handoff agent: 33 agent-ledger failures since 2026-11-30…` and `rmx handoff: 70 compaction hook failures since 2026-11-30…`, newest 2026-11-30, re-said on 2026-12-02.
- **Files:** `src/refmatrix/instructions.py` (`_said_rows`)
- **Root cause:** `_said_rows` checks `rows` against `dispatcher + capture + agents`; task 1k added the `handoff` kind and the sum was not widened, so the check fails and it falls back to `dispatcher + capture`.
- **Fix:** open; in CF1 (its R4 covers every kind) unless Q206 says otherwise.
- **Status:** fixed `db239847` (CF1, POP row 1p; merged to master 2026-12-03)
- **Tags:** session-start, hook-failures, row-1p
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-532 {#bug-532}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-cf1 (CF1 RED, spec issue 2): with an impression lesson that names no memory file, `rmx save-state` prints the stale-lesson stderr line twice at `9069ec18`; hook text is paid in tokens, a duplicate line is a defect.
- **Files:** `src/refmatrix/memory_index.py` (`_say_stale_lessons`), its save-state callers
- **Root cause:** not yet read: two index writes per save-state each say it.
- **Fix:** open; a small change after CF1.
- **Status:** withdrawn: cosmetic; reopen if the duplicate line recurs on every save-state, or a hook budget overflows on it (L577, 6b-withdraw-pass)
- **Tags:** memory-index, save-state, duplicate-line
- **Prior:** `feedback_hook_text_is_paid_in_tokens` / not-reached / retrieval-miss
- **Seen:** 1 · family memory-session · guard prose-only

### bug-533 {#bug-533}

- **Opened:** 2026-12-02
- **Release:** -
- **Symptom:** red-cf1 (CF1 RED, spec issue 3): `rmx memory index <dir> --check` prints `MEMORY.md: in sync` and then its class-map findings, and exits 1; after CF1 the stale-lesson findings take the same path, so a failing check still says `in sync`.
- **Files:** `src/refmatrix/memory_index.py` (`run` / `check_classes`), `cli` `memory index`
- **Root cause:** the sync verdict and the class-map findings are printed by separate steps.
- **Fix:** open; a small change after CF1 (say `in sync` only when nothing is found, or name it as the index-body verdict).
- **Status:** withdrawn: cosmetic; reopen if a script or gate reads `in sync` as the verdict (L577, 6b-withdraw-pass)
- **Tags:** memory-index, check, misleading-output
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard prose-only

### bug-534 {#bug-534}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): CF1's D6 exempts `curator status` as stdout-only; it prints the curator verb's warnings with `err=True` behind `|| true` (0910-S1).
- **Files:** `src/refmatrix/cli/hub_cmds.py`; the CF1 spec, ADR 0007, `tests/test_hook_wiring.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** fixed `ff6ead98` (24.6 R8: both `curator status` entries counted through `_counted`, no mask; 6b-withdraw-pass)
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-535 {#bug-535}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** bsd-0910's release pass ([[bsd-0910-fb4ae5f9]]): 26.10's D6 steps 1-3 (the draft feedback map, Q192) have no owner; live MEMORY.md 24,768 chars vs the 24,000 cap (0910-S2).
- **Files:** POP row 1f; `memory_index.py`
- **Root cause:** in the report.
- **Fix:** open; triaged after the release's go / no-go.
- **Status:** fixed 2026-12-04: the map drafted and merged `646c5941`, live per L475 (backup `refmatrix-backup-memdir-2610-20261204-0855`); MEMORY.md 23,088 chars, `--check` 0
- **Tags:** bsd-0910
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-539 {#bug-539}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** 0.91.0's full suite (full-0910, `e6626eeb`): 8 failures whose tests lag an intended `src/` change. `test_ac4b_xii_c_one_hook_envelope_reader` flags `cli/verb_cmds.py:54` (`verb_run` parses a verb request on stdin, not a hook envelope; since `2863a2f9`). `test_ac2_replica_merge_matches_head_and_reference` ×2: `{'rows': 50015} != {'rows': 50014}` (green-242 added `idempotency_keys` to the merge; `tests/test_bulk_write.py:468` `POST_HEAD_TABLES` lacks it). `test_ac8b_ambient_prompt_snapshots_too` ×2: no recall event (its prompt is a `<task-notification>`, which L426's bsd-0904 S1 fix skips; since `6f99e67f`). `test_deferrals_clean` ×3: the `TODO` stoplist line moved to `stm_capture.py` (`5d2b9b95`), allow-list at `tests/test_deferrals_clean.py:106`; `pagerank.py:185` "not yet" (`3c8e3f65`).
- **Files:** `tests/test_agent_context_usage.py`, `tests/test_bulk_write.py`, `tests/test_deferrals_clean.py`, `src/refmatrix/pagerank.py` (a comment)
- **Root cause:** each change's own test run did not include these files (a task runs its own tests); the full suite is the first run that sees them.
- **Fix:** open: one change: a reviewed exemption for `verb_run`, `idempotency_keys` in `POST_HEAD_TABLES`, a non-harness ac8b prompt, the moved allow-list entry, the `pagerank.py` wording.
- **Status:** fixed `4ec400e0` (fix-539; 231 passed on rmxtest4; ac8b's prompt is a `<channel>` prompt, ambient and still read, the lead accepted)
- **Tags:** full-suite, 0.91.0, test-lag
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-540 {#bug-540}

- **Opened:** 2026-12-03
- **Release:** -
- **Symptom:** `tests/test_watch.py::test_run_watcher_picks_up_new_file`: `watcher did not fire: elapsed 30.0 s against the delivery deadline 30 s after 30 write(s); watcher thread alive=True (alive and silent: the observer never delivered ...), batches seen=0`, at `e6626eeb` and at the 0.90.1 baseline `c3e00d42` (passed in full-0901), while `fseventsd` held ~100% CPU all session.
- **Files:** `tests/test_watch.py` (the machine, not the code)
- **Root cause:** not measured: a pegged `fseventsd` is the leading guess (full-0910 triage).
- **Fix:** open: a test that cannot get an FSEvents batch says the observer is starved, not that the watcher is broken; the stuck `fseventsd` is the user's machine to restart.
- **Status:** withdrawn: never reproduced; reopen if it fails with `fseventsd` at normal CPU (L577, 6b-withdraw-pass)
- **Tags:** watcher, fsevents, environment, full-suite
- **Prior:** `finished-bugs#bug-091` / unknown-transcript / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-542 {#bug-542}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** draft-2610 (26.10 D6 step 2): `memory_index.graph_from_store` on a fresh `Store(read_only=True)` of a catalog copy reads `store._partition_id` while it is still None and returns 0 ids, 0 subjects and empty `type_counts` with no message, while `successors` stays full; a marked render then had no subject lines and `--check-reach` failed on 290.
- **Files:** `src/refmatrix/memory_index.py` (`graph_from_store`)
- **Root cause:** the partition is resolved lazily (`store.partition_id`) and this reader takes the raw attribute; the daemon paths bind it first, so production looks unaffected (draft-2610's read).
- **Fix:** open: resolve `store.partition_id` first, and refuse loudly on an unresolved partition; a change, one agent.
- **Status:** withdrawn: no live consequence; reopen if a non-daemon caller of `memory_index.graph_from_store` appears, or a render loses its subject lines (L577, 6b-withdraw-pass)
- **Tags:** memory-index, silent-failure, partition
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-544 {#bug-544}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** draft-2610: `feedback_prefer_existing_infra.md` carries `type: feedback` at the top level of its frontmatter, not under `metadata:`; the store reads it as `curated`.
- **Files:** `~/.claude/projects/-Users-tholley-claude-tools-refmatrix/memory/feedback_prefer_existing_infra.md`
- **Root cause:** a hand-written file outside MEMORY-RULES `#frontmatter`; the same shape as 26.7 AC-S1's `reference_utilities_dir`.
- **Fix:** open: move `type:` under `metadata:` at 26.10's D6 step 4 (the live write, backed up).
- **Status:** closed 2026-12-04: a live memory file, no repo sha: `type` moved under `metadata` at L475's write (backed up first to `refmatrix-backup-memdir-2610-20261204-0855`)
- **Tags:** memory, frontmatter
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard prose-only

### bug-545 {#bug-545}

- **Opened:** 2026-12-04
- **Release:** 0.91.0
- **Symptom:** `rmx memory index <memdir> --check-reach --root /Users/tholley/claude_tools/refmatrix` (the repo root, not its `.refmatrix/`) ran 50 route commands; each exited 1 with `Error: no refmatrix at /Users/tholley/claude_tools/refmatrix. Run \`rmx init\` first or set REFMATRIX_ROOT.`, and the telemetry still wrote `cli.log` (200 lines) and `query.log` (90 lines) into the repo root (moved to the session scratchpad).
- **Files:** `src/refmatrix/telemetry.py` (where `cli.log` / `query.log` resolve), `src/refmatrix/memory_index.py` (`--check-reach --root`)
- **Root cause:** not measured: the log path is taken from the given root before the store is found, and `--root` accepts a directory with no store.
- **Fix:** open: write telemetry only under a resolved store; `--check-reach --root` refuses a directory with no store before running any route.
- **Status:** withdrawn: cosmetic; reopen if telemetry files appear in a repo root again (L577, 6b-withdraw-pass)
- **Tags:** telemetry, check-reach, stray-files
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-546 {#bug-546}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** bsd-fix539 MEH-1 ([[bsd-fix539-47d4ab38#meh-1]]): fix-539's exemption filter and stale-entry assert have no committed must-fail case; the control at `:4030` plants only into the scanner. The probe (`3e321832`) showed both fire today.
- **Files:** `tests/test_agent_context_usage.py`
- **Root cause:** the fixer's SA-6 disclosed it; no control was committed.
- **Fix:** open: commit the probe's q1a / q1b cases (a parse beside `verb_run` in `verb_cmds.py`, a stale entry) as a control; a change, one agent.
- **Status:** withdrawn: no live consequence; reopen if the exemption filter or stale-entry assert is edited, or either is found not to fire (L577, 6b-withdraw-pass)
- **Tags:** guard, must-fail, bsd-fix539
- **Prior:** `claude#test-discipline` / injected / salience-miss
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-547 {#bug-547}

- **Opened:** 2026-12-04
- **Release:** -
- **Symptom:** perf-relform's readers (`a6b85d93…`, `a60b86f4…`, `aa468033…`, `a1694ab3…`; `.refmatrix/agents/launches.jsonl`) each call `SubagentHandback` 4-5 times; each answers `{"success":false,"message":"Nothing was sent: the agent that spawned you is no longer running."}` and `[handback-send-enforce]` blocks the stop again (4-5 `stop` rows per reader). It succeeds after perf-relform sends the reader a message. perf-relform re-spawned the same reader 4 times chasing the answer.
- **Files:** none in rmx (`handback-send-enforce` is the Claude Code harness's, not rmx's); the cost lands on perf-relform's usage.
- **Root cause:** suspected harness: a teammate waiting on a foreground Agent call is seen as not running by its child's handback.
- **Fix:** open: a nested-reader brief tells the reader to write its answer to a named file and the parent reads the file; feedback drafted to Claude Code.
- **Status:** withdrawn: covered; reopen if a nested reader's answer is lost after the file practice is used (L577, 6b-withdraw-pass)
- **Tags:** agents, handback, harness, perf-relform
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard prose-only

### bug-549 {#bug-549}

- **Opened:** 2026-12-05
- **Release:** 0.92.0
- **Symptom:** `rmx context <function>` (resolved to its concept, the default path) prints the anchor's callers under `CALLS (calls)` and its callees under `CALLED BY`: `build_context`'s 23 tests listed as what it calls; `require_daemon` shown with 4 callers against 14. `PRIMER.md`'s `build_context(224) called_by:15 calls:83` reads backwards the same way (83 callers). perf-relform: 4 of 4 direction questions wrong in prose, Opus and Sonnet
- **Files:** `src/refmatrix/context.py:40` (`LINKAGE_LABELS`), `_concept_rows` (`context.py:1199`); the PRIMER renderer
- **Root cause:** for a concept anchor the `calls` bitmap holds the entities that call the anchor, but the label reads from the member's side, while every other label (`DEFINED BY`, `MENTIONED IN`) reads from the anchor; for a code-entity anchor (`_entity_anchored_rows`) the labels are right
- **Fix:** fix-549g `07c603b5`: one direction table (`context.direction_from_anchor` / `linkage_label`, keyed by anchor kind and linkage) names every label; the context renderer and `primer.build_primer` read it, so `CALLS` / `CALLED BY` and `calls:` / `called_by:` mean the same for a concept anchor as for an entity one; tests `tests/test_context.py::test_context_direction_labels_read_from_the_anchor`, `tests/test_v2_features.py::test_primer_counts_read_from_the_concept` (open until the lead merges)
- **Status:** fixed `07c603b5`
- **Tags:** context, render, labels, direction, primer
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard prose-only

### bug-550 {#bug-550}

- **Opened:** 2026-12-05
- **Release:** 0.92.0
- **Symptom:** `rmx context` prose prints no file for a non-code content hit: 10 of `bug-098`'s 15 rows carry no location though the bundle has `path`; perf-relform: 2 answers lost
- **Files:** `src/refmatrix/context.py:1502` (`_single_location`)
- **Root cause:** returns `None` for a `content` entry that is not code
- **Fix:** fix-549g `07c603b5`: `_single_location` prints a content hit's path (entity path, else the evidence file) and its line when known, for every kind; test `tests/test_context.py::test_markdown_content_hit_prints_its_path_and_line` (open until the lead merges)
- **Status:** fixed `07c603b5`
- **Tags:** context, render, location
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard prose-only

### bug-551 {#bug-551}

- **Opened:** 2026-12-05
- **Release:** 0.92.0
- **Symptom:** `rmx context plan-of-plans#queue` returns 1 neighbour (`part-of`) while the catalog holds 112 inbound `implements`, 54 `depends-on` and 827 `mentions` rows for it; `claude#no-silent-failures` likewise returns 1 (perf-relform, read-only catalog copy)
- **Files:** `src/refmatrix/context.py:1199` (`_concept_rows`)
- **Root cause:** a concept anchor reads only its `concept_id` side; typed `rel:` edges INTO a section are stored on the `entity_id` side, and a second entity of the same name exists
- **Fix:** fix-549g `07c603b5`: `_section_inbound_rows` reads a `doc#anchor` concept's typed edges on the entity side (citing concepts only, no `mentions`-class linkages, capped per linkage), in the plain and the fused walk; test `tests/test_context.py::test_section_anchor_lists_the_typed_edges_into_it` (open until the lead merges)
- **Status:** fixed `07c603b5`
- **Tags:** context, gmd, sections, inbound-edges
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard prose-only

### bug-557 {#bug-557}

- **Opened:** 2026-12-05
- **Release:** 0.92.0
- **Symptom:** 24.5 GREEN: 5 outbox tests (29, 30, 31, an engineWrite absent + spawn-failed case, `clear` › an entry queued before the clear) fail `AssertionError: expected 1 outbox entry, received 0`; the engine line: "test's store.get hook was skipped: test: JSON Parse error: Unexpected identifier \"undefined\"" (green-245 at `d3be0ef9`, log `green-245-ts1.log`)
- **Files:** `mod/tests/support.ts` (`answers()` `'store.get'`)
- **Root cause:** RED's test double (L480 (2)'s `harness()` and the kit world) answered `clone(w.store.get(key))` for every key; `clone` is `JSON.parse(JSON.stringify(x))`, which throws on `undefined`, so the first read of an unset key (the outbox before its first enqueue) failed. The engine answers `undefined` for an unset key (2.1.337 types, `$.store.get`)
- **Fix:** the lead's test edit `7e91df19` (branch `lead-245`): an unset key reads `undefined`; GREEN's code unchanged and not catching the error (green-245's dispute, ruled by the lead)
- **Status:** fixed `7e91df19` (merged with 24.5)
- **Tags:** test-double, mod, store, 24.5
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `mod/tests/outbox.test.ts` (tests 29-31 read an unset outbox through the double)

### bug-561 {#bug-561}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** 24.6 GREEN (green-246 `#open` 1): RED test #41 `test_a_held_out_row_is_withheld_and_the_capture_names_its_span` failed at GREEN's head: `AssertionError: the delivered span is not the row: b'#3 corpus/plover_notes.md [doc] @corpus/plover_notes.md gr:L3 gr:w1 n=2'`
- **Files:** `tests/test_scan_prompt_block_order.py:615`
- **Root cause:** two items name one file (its concept row `#1 plover_notes.md#_h1` from the content match and its doc row `#3 corpus/plover_notes.md` from the grep floor; P showed both too); the test took the first row naming the file and held every span naming it to that row
- **Fix:** the lead's test edit (lead-246): each delivered span is held to the row whose id is the event's name
- **Status:** fixed `8379cf94`
- **Tags:** tests, scan, hold-out, red
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard the test itself

### bug-562 {#bug-562}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** the lead's 24.6 AC-9 run (green-246 `594ab696`, a scratch project made by `rmx init`): `rmx install-hooks --apply --mod-guard prompt,tool,stop,rules` printed `skip .claude/settings.json (already has rmx hooks; pass --force to replace)` and still wrote `flags.mod_guard`; the mod then worked every class while the unguarded shell entries ran too, and the session's ring held `input`, `say` and `Agent` twice
- **Files:** `src/refmatrix/hooks.py` (`MOD_GUARD`, the apply path), the `install-hooks` member
- **Root cause:** the flag is written apart from the settings render, so a skipped render leaves a recorded class with no guard (24.6 rev row 21's hazard: both transports inject)
- **Fix:** green-246 amendment A2 (`c46fe21d`): the flag and the guarded entries land together or not at all; a skipped write records nothing and exits non-zero naming `--force`
- **Status:** fixed `c46fe21d`
- **Tags:** hooks, mod, install, guard
- **Prior:** `task-24.6-context-and-observation#rev-2026-12-05` / brief / check-gap
- **Seen:** 1 · family generated-config · guard prose-only

### bug-563 {#bug-563}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** `tests/test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]` fails on master (green-247's lane, base `eb48544c`): `AssertionError: hint-printing functions outside a class table (PATTERN hint-route-not-followed #class-fix; table each, with a derived hint-following test): verbs.py:_trailer`
- **Files:** `src/refmatrix/verbs.py` (`_trailer`, near `:4120`); `tests/test_hooks_reproducible.py` (`_UNTABLED_HINTS`)
- **Root cause:** 24.6 GREEN (`ff6ead98`, R1 the curator text in the verb) moved the curator overflow trailer, which names `` `rmx curator status --json` ``, from `cli/hub_cmds.py:_trailer` into `verbs.py`; `_UNTABLED_HINTS` still lists it under `cli/hub_cmds.py`, so the census sees a new untabled hint (and a listed scope gone, masked by the first assert); the census is a repo guard no task of 24.6 ran
- **Fix:** `a5ac0e64` (fix-census, merged): the `_UNTABLED_HINTS` entry `_trailer` moved from `cli/hub_cmds.py` to `verbs.py` (a moved hint, the list does not grow); `test_hint_census_ratchet` passes (4 cases)
- **Status:** fixed `a5ac0e64`
- **Tags:** hints, census, curator, 24.6
- **Prior:** `bug_registry#bug-414` / not-reached / retrieval-miss
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_hint_census_ratchet`

### bug-564 {#bug-564}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 S1 (release pass over `v0.91.0..52846c49`): with `rules` recorded, the mod's rules leg allows every call when the daemon is busy (VerbBusyError at a full 4-worker write lane, a 9 s timeout, or 425); probe in bsd-0920's scratchpad
- **Files:** `mod/src/rules.ts`
- **Root cause:** R6's "every failure allows" was written for dispatcher faults; the shell's `rmx rules fire` makes no daemon call, so ask / deny units (subagent-store-write, dev-rmx-live-store, deploy-tree-edit, push-from-deploy, release-branch-commit) held under load and the mod's do not
- **Fix:** `b2f8fb57` (green-0920r, merged): with 0920-B1 in the rules-leg group (the busy path runs the daemon-free verb, 24.5 d5's spawn path)
- **Status:** fixed `b2f8fb57`
- **Tags:** mod, rules, busy, 24.6
- **Prior:** `2026-09-14-PATTERN-busy-is-not-absent` / not-reached / retrieval-miss
- **Seen:** 1 · family daemon-concurrency · guard `mod/tests/rules.test.ts` (`rules under load (bug-564)`)

### bug-565 {#bug-565}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 S2: parallel `stm.call_log_append` calls mis-index records: 4 threads x 20 trials left 45 of 80 unreadable (`the record at 0 is 'toolu_0_0', not 'toolu_0_1'`); `call_text` raises for them
- **Files:** `src/refmatrix/stm.py:1123` (`call_log_append`)
- **Root cause:** no lock; the record's offset is taken before the write (several Agent calls in one message race)
- **Fix:** `f4b40714` (fix-0920b): `stm.call_log_append` holds `jsonl_ledger.locked` (public now) around the once-check, the offset and the index line; the threaded-append test (`test_stm.py`) reads back every record
- **Status:** fixed `f4b40714`
- **Tags:** stm, call-log, race, 24.6
- **Prior:** `bug_registry#bug-333` / not-reached / retrieval-miss
- **Seen:** 1 · family daemon-concurrency · guard `tests/test_stm.py::test_parallel_call_log_appends_each_read_back_their_own_record`

### bug-566 {#bug-566}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 S3: `rmx mod enable` writes the settings backup `-rw-r--r--` under `~/.refmatrix/backups/settings/` (dirs 755) while `~/.claude/settings.json` is `-rw-------` (probe on a scratch HOME)
- **Files:** `src/refmatrix/modctl.py` (the backup write)
- **Root cause:** the backup copy takes the default umask, not the source's mode; readable by the lane users
- **Fix:** `bc6553c6` (fix-0920a, merged): `compose.Backup.save(mode=)` creates the copy at the source's mode, `modctl._write` passes it
- **Status:** fixed `bc6553c6`
- **Tags:** mod, settings, backup, permissions, 24.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_mod_operator.py::test_enable_adds_the_deploy_mod_to_the_user_env_and_keeps_other_keys[mode-0600]`

### bug-567 {#bug-567}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 S4: on the mod path an edit is never enqueued for sync when its observe was queued (daemon busy, or absent with a failed spawn); the replay does not enqueue either
- **Files:** `mod/src/observe.ts:73`, `mod/src/outbox.ts`
- **Root cause:** the edit's enqueue reads the observe answer's `refs`; the shell's `--enqueue-only` appended to `dirty.queue` with no daemon
- **Fix:** `bf1a3905` (green-0920o, merged): with 0920-B2 in the outbox group
- **Status:** fixed `bf1a3905`
- **Tags:** mod, outbox, sync, 24.5
- **Prior:** `task-24.5-mod-core#decisions` / brief / check-gap
- **Seen:** 1 · family silent-failure · guard `mod/tests/observe.test.ts` (the edit tools under a queued observe)

### bug-569 {#bug-569}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 M2: an overflow line whose only cut id is longer than the line prints `rmx context … ; rmx focus composite`, and `rmx context` queries `…` as a symbol
- **Files:** `src/refmatrix/scan.py` (`_overflow_line`), `rmx context`
- **Root cause:** the ellipsis is popped only after at least one id
- **Fix:** `f4b40714` (fix-0920b): `_overflow_line` prints `…` only after an id (none fits: `+N more`, plus `: rmx focus composite` for a cut composite); `rmx context` skips a trailing `…`, alone or last
- **Status:** fixed `f4b40714`
- **Tags:** scan, overflow, 24.6
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family retrieval-ranking · guard `tests/test_scan_prompt_block_order.py::test_an_overflow_line_never_prints_ellipsis_without_an_id_before_it`

### bug-570 {#bug-570}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 M3: `rmx mod status` reads the whole `cli.log` into memory (75 MB, 0.86 s, 750 MB RSS on a copy of the dev store's log)
- **Files:** `src/refmatrix/modctl.py` (status)
- **Root cause:** the served-copy lookup reads every line
- **Fix:** `bc6553c6` (fix-0920a, merged): `modctl._tail_text` reads the last 4 MiB (`LOG_TAIL_BYTES`)
- **Status:** fixed `bc6553c6`
- **Tags:** mod, status, 24.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard `tests/test_mod_operator.py::test_status_reads_the_logs_tail_not_the_whole_file` (aea42724)

### bug-571 {#bug-571}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 M4: `modgen` with no `pyproject.toml` exits through an uncaught `ValueError` traceback (names the file, exits 1)
- **Files:** `src/refmatrix/modgen.py`
- **Root cause:** the version read raises past the CLI
- **Fix:** `bc6553c6` (fix-0920a, merged): `modgen.main` catches the generation `ValueError`, prints `modgen: <message>`, exits 1
- **Status:** fixed `bc6553c6`
- **Tags:** modgen, errors, 24.7
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_modgen.py::test_a_tree_without_pyproject_toml_prints_one_error_line_and_exits_1`

### bug-572 {#bug-572}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** fix-census's lane (`a5ac0e64`, `fix-census-a5ac0e64.log`): `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise` fails `modgen.py: 3 imports of refmatrix.verbs, ratchet 0 (a module joining the list)`; masked at green-247's base behind handoff.py (`Left contains 2 more items`)
- **Files:** `src/refmatrix/modgen.py`; `tests/test_import_layering_census.py` (`L2_RATCHET`)
- **Root cause:** modgen renders the mod surface from the verb registry, so it reads `verbs`, three times, and the ratchet holds no entry for it
- **Fix:** `bc6553c6` (fix-0920a, merged): `modgen._verbs()` is the one late import and `L2_RATCHET["modgen"] = 1` (the lead's ruling: a generator of the verb surface reads the registry by design)
- **Status:** fixed `bc6553c6`
- **Tags:** layering, adr-0006, census, modgen
- **Prior:** `refmatrix/adr-0006-module-layout-and-layering` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_import_layering_census.py::test_l2_the_engine_imports_of_verbs_do_not_rise`

### bug-573 {#bug-573}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the lead never received three teammates' reports this session (fix-census 11:15Z, bsd-0920 11:18Z and 11:32Z, green-248 11:29Z): each agent's transcript shows its SendMessage or final text, ListAgents shows each idle, no notification arrived in 2 h; the reports were read from the transcripts
- **Files:** Claude Code teammate mailbox (2.1.337)
- **Root cause:** not lost but held: all of them (and green-247's from 10:54Z) arrived together when the lead's long turn ended; teammate messages reach the lead between turns, not mid-turn, so a lead turn that runs for hours holds every report
- **Fix:** open: keep lead turns short while agents run (end the turn after a dispatch; the watch's exit wakes it), and read an idle agent's transcript when the watch shows its summary committed
- **Status:** withdrawn: covered; reopen if a teammate report never arrives, or the watch misses an idle agent with a committed summary (L577, 6b-withdraw-pass)
- **Tags:** agents, teammates, mailbox
- **Prior:** `bug_registry#bug-487` / read / salience-miss
- **Seen:** 1 · family other · guard prose-only

### bug-574 {#bug-574}

- **Opened:** 2026-12-06
- **Release:** 0.92.0
- **Symptom:** bsd-0920 B3: the lead's 24.6 merge notes recorded mutant M7 surviving every cap assertion (`b4d40212`, "M7 ... survived it: the fixture's overflow line is short") and the merge went ahead; the fourth sighting of bsd-pattern-test-sized-below-its-property
- **Files:** `src/refmatrix/checks.py` (the merge-time checks), `.claude/rules/`
- **Root cause:** the pattern's class fix is a practice (plant the named mutant, see it fail before merge) with no check: a recorded survivor holds nothing
- **Fix:** `1229a127` (fix-0920c): `builtin_seen_failing` also fails a line of the merge message, or of a summary or notes file the range adds or changes, that names a mutant beside `survived`/`survives`/`survivor` unless the line says `killed by <file>::<test> E <error>` for a test that exists; no declared kind exempts it (seen-failing 1.3.0)
- **Status:** fixed `1229a127`
- **Tags:** checks, mutation, merge, pattern
- **Prior:** `bsd-pattern-test-sized-below-its-property#class-fix` / read / check-gap
- **Seen:** 1 · family docs-process · guard `tests/test_instruction_checks.py::test_builtin` (the `seen-failing/` states)

### bug-584 {#bug-584}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** leak-audit L1 (2026-12-06, the lead re-counted on a copy): 211 of the global store's 232 memory rows come from other projects' memory dirs (cliquedb 183, portal 16, `~/Desktop/job-search` 5 with private non-work data, `claude_tools/gmd` 4, cat-herder's p20-0 guardrails 3), and SessionStart and per-prompt recall run `--scope both`, so any project can be handed them
- **Files:** `src/refmatrix/discovery.py` (`resolve_root`: `_store_walk(cwd) or user_home()`), the bridge, `save-state`, `memory sync-disk`
- **Root cause:** a memory write from a dir with no store (a project never `rmx init`ed, a worktree, a clone) falls back to the global store; last on 2026-11-16
- **Fix:** `9f4dc25e` (fix-584, branch `fix-584`; the lead records `fixed` on master after the merge): the route closed under L516. `discovery.refuse_storeless_memory_write` is the one check and `cli._memory_write_root` the one resolver every CLI memory write takes (`memory add`, `ingest-gmd --as-memory` sync/`--detach`/`--progress`/`--prestage`, `memory sync-disk`, `save-state` and `--precompact`, `focus summarize --promote`, `session ingest`): with no `REFMATRIX_ROOT` and no project store, the write is refused before anything is written (`Error: no store here: run rmx init, or pass --global`, exit 1) unless the cwd is the home dir or its own Claude project dir and every source memory dir is the home dir's own; `--global` (new on `ingest-gmd`, `memory sync-disk`, `save-state`) is the explicit route; reads unchanged. MCP verbs never fell back to global (`mcp._target_root` uses `store_for_cwd`). A1 (`8e7a7bc3`, L519): `memory forget`/`bulk-forget`/`link`/`retag`/`reclassify`/`dedup` (through `_memory_write`), `memory compile --apply`, `memory brief --save` and `focus change-subject` take the resolver too; `rmx verb run` with a memory-write verb answers a `StorelessMemoryWrite` envelope (`verbs.refuse_storeless_verb_write`); the MCP half is bug-594. The 211 rows' removal stays the lead's live step, backed up ([[cross-project-leak-audit-2026-12-06#l1]])
- **Status:** fixed
- **Tags:** global, memory, isolation, privacy
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard `tests/test_global_memory.py::test_storeless_memory_write_is_refused_loudly` (21 paths), `::test_memory_write_with_a_store_or_global_route_still_writes` (8 routes), `::test_verb_run_refuses_a_storeless_memory_write_as_an_envelope`, `::test_every_memory_write_command_resolves_through_the_one_resolver` (guard; must-fail `::test_the_resolver_guard_fires_on_a_planted_bypass`)

### bug-587 {#bug-587}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** full-0920 (0.92.0's gate, `725b7abc`): `health > the status line for up, busy, absent, skew, hub down (5 cases)` expected no `≠` and got `v0.91.0≠v0.92.0 | hub v0.91.0≠v0.92.0`; it fails `test_mod_gates::test_claude_plugin_test_passes_every_ts_test_file` and `::test_the_unmutated_copy_passes_the_transport_tests` (`claude plugin test mod: exit 1`)
- **Files:** `mod/tests/support.ts:30`
- **Root cause:** the fixture hard-codes `STORE_VERSION = '0.91.0'` while the release bump renders `MOD_VERSION` 0.92.0 into `mod/src/version.ts`, so every bump breaks it
- **Fix:** `ffd63229` (fix-0920d): `STORE_VERSION = MOD_VERSION`, imported from `mod/src/version.ts` (modgen's render), and `health.test.ts`'s status-line regex, which carried the same literal, is built from `STORE_VERSION`; `claude plugin test mod` on a `git archive` of `ffd63229`: 148 pass, 0 fail; both `test_mod_gates` cases pass (log `fix-0920d-2`)
- **Status:** fixed
- **Tags:** mod, tests, version, fixtures
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `mod/tests/health.test.ts` (the status line for up ... (5 cases)) reads `STORE_VERSION`; no version literal left in `mod/tests` (`rg`)

### bug-588 {#bug-588}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** full-0920: 6 `test_recall_hook_budget` tests (ac2 [2000/4000/9000], s1 [20/30], ac12) fail `the generated scan command chains no curator status: ...`
- **Files:** `tests/task25_1_support.py:195` (`scan_prompt_part`)
- **Root cause:** it cuts the command at `" ; rmx curator status"`, and 24.6 GREEN (`ff6ead98`, R8) made the curator leg a counted subshell (`src/refmatrix/hooks.py:820-822`), so the text it looks for is gone
- **Fix:** `ffd63229` (fix-0920d): `scan_prompt_part` cuts the curator leg by `hooks._curator_status_cmd`, reads the scan argv out of the `_counted` wrapper (rendered around a sentinel) and returns `HOOK_ENV + argv`, so an appended `--max-bytes N` is an argument, not text after ` )` (bash: `syntax error near unexpected token --max-bytes`), and `_ok` sees the command's own exit (the wrapper always exits 0); `ac12_scan_prompt_alone` and `ac2[scan_prompt-9000]` pass (log `fix-0920d-2`). The fix exposes 4 cases whose assertions predate 24.6 A1: `ac2[scan_prompt-2000/4000]` and `s1[scan_prompt-20/30]` assert stdout <= N, but 24.6 A1 prints the overflow line outside N under `SCAN_OVERFLOW_LINE_BYTES` (`hook_budget.py:37`); a new row, the lead's (assertions unchanged per the brief)
- **Status:** fixed
- **Tags:** tests, hooks, generated-command
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard `tests/task25_1_support.py::scan_prompt_part` asserts the generated form (curator leg, `_counted` head and tail, `rmx scan-prompt` argv) and fails naming the command

### bug-591 {#bug-591}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** fix-0920d (after bug-588's helper fix): `test_recall_hook_budget` `ac2[scan_prompt-2000]` E `scan_prompt: 2125 B > --max-bytes 2000`, `ac2[scan_prompt-4000]` E `4080 B > --max-bytes 4000`, `s1[scan_prompt-20]` and `s1[scan_prompt-30]` E `scan_prompt put 481 B on the wire > --max-bytes 20` (the payload is the `+27 more: rmx context …` line alone)
- **Files:** `tests/test_recall_hook_budget.py` (the ac2 and s1 cases)
- **Root cause:** the tests assert stdout ≤ N; L497 q3 (24.6 A1, `55937fa8`) puts the overflow line outside the budget under its own cap (`hook_budget.SCAN_OVERFLOW_LINE_BYTES`), so the hook's clamp is N plus that cap; bug-588's broken helper hid it
- **Fix:** `547bac86` (fix-0920d, L518): `_scan_split` splits scan-prompt's stdout into the content and the last `+N more` line, each as its bytes on the wire; `ac2[scan_prompt-*]` and `s1[scan_prompt-*]` assert the content ≤ N and the line ≤ `hook_budget.SCAN_OVERFLOW_LINE_BYTES` (imported); `s1`'s `== n` edge stays for the other two producers (at 20/30 B no scan row fits; the scan's edge is `test_scan_prompt_block_order`'s); log `fix-0920d-3`: `21 passed in 30.12s`
- **Status:** fixed
- **Tags:** tests, hooks, budget
- **Prior:** `task-24.6-context-and-observation#rev-questions` / brief / check-gap
- **Seen:** 1 · family budget-latency · guard `tests/test_recall_hook_budget.py` `ac2` and `s1` (scan_prompt cases) assert L497's clamp

### bug-593 {#bug-593}

- **Opened:** 2026-12-06
- **Release:** -
- **Symptom:** the same SessionStart report: `rmx hooks: 2 hook command failures since 2026-12-06T16:25:53 (last: PostToolUse: sync enqueue: json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0))`, during the lead's fleet `install-hooks --apply` and daemon relaunches
- **Files:** the PostToolUse enqueue entry (`--enqueue-only`)
- **Root cause:** unknown: a JSON file read while another process rewrote it (the install's `rmx-hooks.json`, or the queue file) is the likeliest; not reproduced
- **Fix:** open: find the file the enqueue read at 16:25:53; a reader of a file another process rewrites reads it atomically (the writer replaces it)
- **Status:** withdrawn: never reproduced; reopen if a `sync enqueue` JSONDecodeError outside a hook install or relaunch (L577, 6b-withdraw-pass)
- **Tags:** hooks, enqueue, json
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-594 {#bug-594}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** fix-584's census (2026-12-06): a store-less MCP `rmx_memory_add` or `rmx_save_state` with no daemon reaches `local_write(create=True)` and makes a new store at `<cwd>/.refmatrix`
- **Files:** `src/refmatrix/verbs.py` (the MCP write verbs' `local_write` fallback)
- **Root cause:** a write with no daemon and no store creates one where the session happens to be, so a stray store appears in any dir an MCP client runs from
- **Fix:** `8e7a7bc3` (fix-584 A1, branch `fix-584`; the lead records `fixed` on master after the merge): `mcp._target_root` runs `verbs.refuse_storeless_verb_write(verb, args, cwd)` before its cwd fallback, so a memory-write verb (`verbs.writes_memory`: `rmx_memory_add` without `to_global`, `rmx_save_state`, `rmx_change_subject`, `rmx_memory` add/forget/bulk_forget/link/retag/reclassify/dedup and brief with `save`, `rmx_memory_compile` with `apply`, `rmx_focus` summarize with `promote` and not `global_`) from a cwd with no store is an isError reply carrying the L516 line before the verb runs, and `local_write(create=True)` is never reached; the home dir and its own memory dir keep the global store, a project cwd its store
- **Status:** fixed
- **Tags:** mcp, store, isolation
- **Prior:** `bug_registry#bug-584` / read / novel
- **Seen:** 1 · family memory-session · guard `tests/test_global_memory.py::test_mcp_storeless_memory_write_is_refused_and_creates_no_store` (4 verbs), `::test_mcp_memory_write_in_a_project_still_writes_that_store`

### bug-597 {#bug-597}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** bsd-0930 B3 (2026-12-06): `rmx forget <name>` (or `--kind memory`, `-y`) and `rmx verb run rmx_curate` from a store-less dir reach the global store and delete its memory rows, behind a preview and a confirm
- **Files:** `src/refmatrix/cli/removal_cmds.py` (`_curate`, `forget_cmd`), `src/refmatrix/verbs.py` (`writes_memory`: no `rmx_curate`), `src/refmatrix/cli/__init__.py` (`_matrix_verb`, `_memory_write_root`'s docstring), `src/refmatrix/cli/graph_cmds.py` (`_canon_verb`), `src/refmatrix/cli/catalog_cmds.py` (`derive_denotes_cmd`), `tests/test_global_memory.py` (`_SINK_NAMES`, `_SINK_VERB_ATTRS`)
- **Root cause:** fix-584's census and its AST guard keyed on command names (a hand list of sinks), not on the resource, so the generic curate route was never a sink; L528 found the graph writes (`rmx_matrix`, `rmx_canon` link, `rmx_derive_denotes`) on the same global fallback
- **Fix:** `14bf8cc2` (green-0930f, branch `green-0930f`; the lead records `fixed` on master after the merge; L525, L528): `verbs.writes_memory` refuses `rmx_curate` protect/unprotect/noise/unnoise and a forget that is not a dry run, and the graph writes (`STORELESS_GRAPH_WRITE_VERBS`: each action of their `writes`), so `rmx verb run` and the MCP cwd fallback refuse them store-less; the CLI's `forget` (resolved before its preview and prompt; `--dry-run` keeps `_root()`, A1 (7)), `protect`, `unprotect`, `noise`, `unnoise`, `_matrix_verb`'s write actions, `canon link` and `derive denotes` take `_memory_write_root`; from `$HOME` they act on global (L519 (2)). A2 (`738c8485` tests, `149b97dd` src): the guard counts a write verb's call whose action is not a literal read action (a variable or `**kw` forwarded) as a sink, so `_matrix_verb`, `_canon_verb` and `focus_cmds._focus_verb` take the resolver when `writes_memory` says their call writes; the refusal never advises a flag the command lacks (a command with `--global` keeps L516's line; every other command, `rmx verb run` and MCP say `no store here: run rmx init, or run it from your home dir to act on the global store`). Residual: `_SINK_NAMES` (the CLI's own funnels) stays a hand list (A1 (8))
- **Status:** fixed `14bf8cc2`
- **Tags:** memory, store-less, forget, curate, guard
- **Prior:** `bsd-pattern-control-point-claim-without-census#amend-census-the-resource` / brief / salience-miss
- **Seen:** 1 · family silent-failure · guard `tests/test_global_memory.py::test_every_write_verb_is_refused_storeless_or_exempt` (census over `VERBS[...].writes` less `_STORELESS_EXEMPT`; must-fail `[planted-verb]`, `[stale-exempt]`, `[planted-command]`), `::test_every_memory_write_command_resolves_through_the_one_resolver` (sinks derived from the same table; must-fail `::test_every_write_verb_is_refused_storeless_or_exempt[planted-kw-helper]`), `::test_storeless_memory_write_is_refused_loudly[nostore-curate-*]`

### bug-598 {#bug-598}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** bsd-0930 B2 / S2 / M1 (2026-12-06): mutant MB (`_daemon_bind` binds nothing when no partition is named) survives every test while `586-green.md:104`, T1's docstring and the spec's `#mutants` say T1 kills it; `_op_replica_merge` may swap the writer inside a session ingest's yield, leaving the new writer bound to `sessions-<p>` and the job on the old Store
- **Files:** `src/refmatrix/daemon.py` (`_op_replica_merge`, `_partition_keeping_yield`), `docs/ARCHITECTURE.md:350`, `workflow/implementation_summaries/586-green.md`, `tests/test_ingest_partition_yield_race.py`
- **Root cause:** nothing refuses a writer swap while a cooperative ingest job runs; R3 masks R2's None-bind, so no test can kill MB and the 'killed by' was never run
- **Fix:** on branch `green-0930r`, `fixed` at its merge (L525): `_writer_swap_refusal` refuses `replica_merge` (real and dry run, before the lock and again inside the hold) while an ingest job runs or a cooperative ingest is in flight, naming each and saying to retry when it ends (`rmx ingest-status <id>`); `rmx replica merge` exits 1 with that line; every `_partition_keeping_yield` user runs inside `_cooperative_ingest` (the synchronous `ingest_path` op too, which registers no job); the yield fails loudly if it reacquires a different writer instead of rebinding it; MB ruled equivalent under R3, the claims corrected (`586-green.md`, the spec's `#mutants`, T3's `_op_ann_search` reason, `daemon.py` R3 and `_op_ann_search`, ARCHITECTURE `#partition-binding-r3`)
- **Status:** fixed `65d1bdcd`
- **Tags:** daemon, replica-merge, partition, mutant
- **Prior:** `bsd-pattern-test-sized-below-its-property#class-fix` / definition / check-gap
- **Seen:** 1 · family daemon-concurrency · guard `tests/test_ingest_partition_yield_race.py::test_a_writer_swap_is_refused_while_an_ingest_job_runs` (4 cases) and `::test_every_writer_swap_is_refused_during_a_cooperative_ingest` (AST guard: swap ops refuse, yield users mark themselves; planted cases)

### bug-600 {#bug-600}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** bsd-0930 S1 (2026-12-06): five tests in `tests/test_mcp_parity.py` fail with `TypeError` on master since `4a2a95fe`: they patch `mcp._resolve_root` with `lambda a: tmp_path`, and fix-584 made it `_resolve_root(args, verb)`
- **Files:** `tests/test_mcp_parity.py` (`:30`, `:41`, `:53`, `:79`, `:95`)
- **Root cause:** fix-584 changed the signature and ran only `test_global_memory.py`; green-248 ran the MCP files before fix-584 merged
- **Fix:** `186a9a1e` (green-0930f, L525; the lead records `fixed` on master after the merge): the five patches are `lambda a, *_: tmp_path`; `tests/test_mcp_*.py` 358-test run with `test_global_memory.py` and `test_verb_parity.py` green (`green-0930f-b3-14bf8cc2.log`)
- **Status:** fixed `186a9a1e`
- **Tags:** tests, mcp, signature
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard prose-only

### bug-601 {#bug-601}

- **Opened:** 2026-12-06
- **Release:** 0.93.0
- **Symptom:** the user, session `14886357` (2026-12-06, the mod, four teammates live): `rmx: tool.call: observe tool-pre of Edit not recorded: VerbError: STM not written: FileNotFoundError: [Errno 2] No such file or directory: '.../.refmatrix/stm/.<session>.inflight.json.35117.tmp' -> '.../stm/<session>.inflight.json'` (35117 = the daemon)
- **Files:** `src/refmatrix/stm.py` (`_tmp_for`, `Stm._write_inflight`, every STM write through `_tmp_for`)
- **Root cause:** bug-474's fix named the temp per process, right while capture ran in one shell hook per call; 24.6 moved capture into the daemon, one process with many threads, so two concurrent observes of one session share `.<file>.<pid>.tmp`; bug-332's unlocked read-modify-write of the in-flight file races inside that process too
- **Fix:** `c5e32461` (fix-601, 0.93.0): `stm._tmp_for` names the temp per writer (pid, thread, random suffix; helix's index temp goes through it too); `stm._rmw_locked` (a per-file in-process lock, then `jsonl_ledger.locked`'s flock) holds every STM read-modify-write: the in-flight park/end/sweep, the focus graph (ingest, pin, rebuild), the task stack and the detour marks; each save raises outside its lock (the class guard). With the src reverted (probe `82bcc142`, log `fix-601-revert-probe`) the daemon test failed 422 `VerbError: STM not written: FileNotFoundError ... .sess-f601-daemon.inflight.json.<pid>.tmp`, the live line
- **Status:** fixed `c5e32461`
- **Tags:** stm, capture, mod, concurrency, memory-path
- **Prior:** `bug_registry#bug-474` / read / check-gap
- **Seen:** 1 · family memory-session · guard `tests/test_stm.py::test_parallel_observes_of_one_session_through_the_daemon_park_and_clear_every_call`, `::test_parallel_threads_of_one_process_keep_every_write_to_one_session_file`, `::test_a_read_modify_write_save_outside_its_lock_raises`

### bug-604 {#bug-604}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** green-6d's open item 6 (2026-12-07): `bus_keys` rows (one per recipient loop: a session, an agent) are never reaped, while D11 reaps `session:` mail; nor are `bus_reads` rows keyed by session (bsd-0930b M6)
- **Files:** `src/refmatrix/bus.py` (`bus_keys`, the D11 retention pass)
- **Root cause:** the spec's retention covered messages and `bus_reads`, not the floor table
- **Fix:** open: reap a key and its session-keyed `bus_reads` rows with its session's mail (D11's age)
- **Status:** withdrawn: no live consequence; reopen if `bus_keys` passes 10,000 rows, or a bus query slows on it (L577, 6b-withdraw-pass)
- **Tags:** bus, retention, 6d
- **Prior:** `task-6d-bus-wake#risk-other` / brief / check-gap
- **Seen:** 1 · family other · guard prose-only

### bug-605 {#bug-605}

- **Opened:** 2026-12-07
- **Release:** 0.93.0
- **Symptom:** bsd-0930b 6d-S1 (2026-12-07): `bus._render` prints a message's `from`, `type`, `channel` and `reply_to` with no escaping and no cap: a newline in `from` writes text inside the "not the user's words" header sentence, a forged `--- id=` line rides in `type`, and a 20 KB `from` gives a 25,539 B wake text against the 8,000 B `bus_wake` budget
- **Files:** `src/refmatrix/bus.py` (`_render`, :654-673); `docs/INTEGRATION.md:332`
- **Root cause:** only the body was treated as untrusted and cut; the publisher's header fields are printed as trusted inside the guard
- **Fix:** `0e3d92da` (fix-605, branch `green-6d`; the lead records `fixed` on master after the merge): `bus._render` prints every publisher-chosen header field (`from`, `type`, `channel`, `reply_to`, `ts`, `id`, the address) through `bus._field`: C0/C1 control characters and U+2028/2029 become a space, each field is cut at `WAKE_FIELD_MAX_BYTES` (120 B, `…`), the header's sender list at 200 B; every block, the first included, is counted against the `bus_wake` budget (a first block over the room has its body cut shorter), so the text never exceeds 8,000 B
- **Status:** fixed `0e3d92da`
- **Tags:** bus, wake, untrusted-text, 6d
- **Prior:** `task-6d-bus-wake#risk-other` / brief / salience-miss
- **Seen:** 1 · family other · guard `tests/test_bus.py::test_render_header_fields_are_data` (`forged-frame`, `20kb-sender`)

### bug-606 {#bug-606}

- **Opened:** 2026-12-07
- **Release:** 0.93.0
- **Symptom:** bsd-0930b 6d-S2 (2026-12-07): two task-6d rules no test can fail on: D4's `loops="caller"` own-loop filter (bus.py:482, :506, :516, :625; no test kills mutant `7a1827f9`, 94 passed) and the merge ruling's acks per delivery (wake.ts:238-245; the test mailbox answers one delivery at most, `slice(0, 1)`)
- **Files:** `tests/test_bus.py`, `tests/test_hub_http.py`, `mod/tests/wake.test.ts`
- **Root cause:** the ACs name mutations, not every rule a decision states
- **Fix:** `0e3d92da` (fix-605): `tests/test_bus.py::test_wait_rules_echo_floor_cursor[bug606-caller-own-loop]` (main-loop and agent mail both unread, the main loop consumes, the agent's mail stays; killed bsd-0930b's mutant `7a1827f9`, cherry-picked as `ec657eea`: E `AssertionError: the main loop's consuming wait returned ['e228a288ea09', '180061ff09e1'], not its own mail`, log `fix-605-mut-own`) and `mod/tests/wake.test.ts` "bug-606: two deliveries, one fails" (killed the D7 all-or-nothing variant on a scratch copy: E `AssertionError: the resolved agent delivery was not acked on its own`)
- **Status:** fixed `0e3d92da`
- **Tags:** tests, mutation, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard the two tests in the Fix cell

### bug-610 {#bug-610}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b 6d-M3 (2026-12-07): `$.prompt.submit` and `$.session.send` (wake.ts:263, :281) are awaited with no time limit inside the `waking` guard; one that never resolves stops the wake with no line or status (no known state causes it)
- **Files:** `mod/src/wake.ts`
- **Root cause:** the delivery calls were treated as bounded by the host
- **Fix:** open: race each with a bound; on timeout a failure line and `waking` cleared
- **Status:** withdrawn: never reproduced; reopen if a wake stops with `waking` stuck, or a delivery await never resolves (L577, 6b-withdraw-pass)
- **Tags:** wake, bound, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-611 {#bug-611}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b 6d-M4 (2026-12-07): mail for an agent that cannot be reached is retried every 2 s for the whole running turn
- **Files:** `mod/src/wake.ts` (:254, :274)
- **Root cause:** the 2 s retry has no cap or back-off for a refused `session.send`
- **Fix:** open: back off, or hand the mail to the main loop after a few refusals
- **Status:** withdrawn: no live consequence; reopen if a log or the hub shows repeated refused sends to one agent (L577, 6b-withdraw-pass)
- **Tags:** wake, retry, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard prose-only

### bug-612 {#bug-612}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** bsd-0930b 6d-M5 (2026-12-07): the `rmx bus wait` CLI reaches `bus_wait` over `hub.sock` (a thread per connection, hub.py:941-947), outside the hub-wait lane's bound
- **Files:** `src/refmatrix/hub.py`; `src/refmatrix/cli/hub_cmds.py`
- **Root cause:** the lane bound is on hub-http only
- **Fix:** open: route the CLI's wait through the hub-wait lane, or bound waits on `hub.sock`
- **Status:** withdrawn: no live consequence; reopen if a hook, brief, script or agent calls `rmx bus wait` (L577, 6b-withdraw-pass)
- **Tags:** hub, bound, 6d
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard prose-only

### bug-613 {#bug-613}

- **Opened:** 2026-12-07
- **Release:** 0.93.0
- **Symptom:** bsd-0930b (2026-12-07, seen, not rated): `scripts/littlebig-clones.sh archive` neither counts nor bundles a clone's `git stash` (`refs.txt` lists `refs/heads` only), so `rm -rf` loses stashed work; the 60 clones archived 2026-12-07 were not checked for stashes before removal
- **Files:** `scripts/littlebig-clones.sh`
- **Root cause:** the archive took L276's list (refs, branches, dirty diff, ignored outputs), which names no stash
- **Fix:** fixed `95e9c42b` (the lead, kind: change): the inventory counts stash entries as missing; the archive gives each a `refs/stash-archive/<n>` ref, bundles it and writes `stash.txt`; checked on a throwaway clone (a stash archived, removed, and fetched back from the bundle)
- **Status:** fixed `95e9c42b`
- **Tags:** littlebig, clones, archive
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard prose-only

### bug-617 {#bug-617}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930 (0.93.0's full suite, 2026-12-07): `test_bulk_write.py::test_ac5_executemany_only_in_the_helper`: `AssertionError: 1 executemany call(s) outside ['backend.DuckDBConnection.executemany', 'backend.bulk_write'] — every bulk write goes through the one helper (bug-178 R1/R3): bus.py:598 (bus.Bus._apply_acks)`
- **Files:** `src/refmatrix/bus.py` (`Bus._apply_acks`, task 6d); `tests/test_bulk_write.py`
- **Root cause:** the AC-5 scan covered every module, but bug-178's rule is DuckDB's (one statement per row under the writer lock) and the helper registers an Arrow view only a DuckDB connection has; 6d's ack write is on the hub bus's `bus.db` (S1 R6), which the helper cannot serve
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the scan skips a `NO_DUCKDB` module (the bus) only while `_reaches_no_duckdb` holds for its source (no import of duckdb, `refmatrix.backend`, `.store`, `.replica_merge`); planted DuckDB and Store imports make the bus's `executemany` stray again
- **Status:** fixed `d4c69cf8`
- **Tags:** tests, bulk-write, bus, guard-scope, 0.93.0
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_bulk_write.py::test_ac5_a_no_duckdb_module_is_skipped_only_while_it_reaches_no_duckdb`

### bug-618 {#bug-618}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930: `test_graph_landing.py::test_top_concepts_ranks_by_density` and `::test_top_concepts_partition_scoped_no_cross_partition_dupes`: `AttributeError: '_D' object has no attribute '_st'`
- **Files:** `tests/test_graph_landing.py`
- **Root cause:** the tests drove `_op_top_concepts` with a hand-rolled `_D` (only `store` + `_store_lock`) and relied on the caller's ambient partition; green-586 (`fc835add`) made every writer hold go through `_daemon_bind`, which reads `d._st()` and binds the named partition or the Store's home
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): a real `Daemon` over the test's Store, and the partition named in the args as the Graph tab's `/api/top` names it
- **Status:** fixed `d4c69cf8`
- **Tags:** tests, fake, daemon-bind, graph-ui, 0.93.0
- **Prior:** `claude#test-discipline` / injected / salience-miss
- **Seen:** 1 · family test-isolation · guard `tests/test_graph_landing.py` (a real Daemon; no fake left)

### bug-619 {#bug-619}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930: `test_hooks_reproducible.py::test_hint_census_ratchet[ratchet]`: `AssertionError: hint-printing functions outside a class table (PATTERN hint-route-not-followed #class-fix; table each, with a derived hint-following test): agent_ledger.py:check, daemon.py:_writer_swap_refusal`
- **Files:** `src/refmatrix/daemon.py` (`_writer_swap_refusal`, green-0930r `65d1bdcd`), `src/refmatrix/agent_ledger.py` (`check`, green-0930w), `tests/test_hooks_reproducible.py`
- **Root cause:** two 0.93.0 fixes printed a backtick-quoted `rmx <verb>` remedy from a function that is neither a class table nor in `_UNTABLED_HINTS` (a ratchet that only shrinks), so no test followed either route
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `19c3fb48`): the refusal prints through `daemon.SWAP_REFUSAL_LINES`, registered in `_HINT_TABLES`; `test_every_swap_refusal_hint_works` plants both classes on a real daemon parked at a yield and follows `rmx ingest-status <jid>` as printed; `agent_ledger.check` prints through `agent_ledger.CHECK_LINES`, registered too; `test_hook_wiring.py::test_every_agent_check_hint_works` plants the class, runs `rmx mod status` and `rmx mod enable` as printed in a sandbox HOME with a deploy tree, and fakes the session restart as a fresh `RMX_MOD_LIVE` (test_mock_registry.md). The derived refusal test's first lane run (`fix-0930s-run1.log`) found the route itself broken: `rmx ingest-status <jid>` on a RUNNING job exited 1 with `AttributeError: 'NoneType' object has no attribute 'get'` (`cli/ingest_cmds.py` `ingest_status`: `job.get("result", {}).get("report")`, and a running job carries `result: None`); fixed as `(job.get("result") or {})`, the shape `_tail_ingest_progress` already used (census: the one job-result read of that shape)
- **Status:** fixed `19c3fb48`
- **Tags:** hints, census, refusal, agent-check, 0.93.0
- **Prior:** `bsd-pattern-hint-route-not-followed#class-fix-per-function` / read / check-gap
- **Seen:** 1 · family generated-config · guard `tests/test_hooks_reproducible.py::test_hint_census_ratchet`, `tests/test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works`, `tests/test_hook_wiring.py::test_every_agent_check_hint_works`

### bug-620 {#bug-620}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930: `test_ingest_async.py::test_ingest_path_start_returns_job_then_completes`: `AssertionError: the detached ingest body never started` (`assert False`, `where False = wait(60.0)`)
- **Files:** `tests/test_ingest_async.py`
- **Root cause:** the test's `held_body(dd, args)` wrapper took no keywords; green-0930r (`65d1bdcd`) made the start op call `_op_ingest_path(d, args, ingest_job=job_id)`, so the wrapper raised `TypeError` in the job thread and never set `entered`
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): `held_body(dd, args, **kw)` passes the keywords to the real body
- **Status:** fixed `d4c69cf8`
- **Tags:** tests, ingest, async, 0.93.0
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `tests/test_ingest_async.py::test_ingest_path_start_returns_job_then_completes`

### bug-621 {#bug-621}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930: `test_single_backend.py::test_no_sqlite_backend_trace_outside_the_bus_the_refusal_and_the_allow_list`: `AssertionError: 4 SQLite-backend trace(s) outside the bus, the refusal and the allow-list (S1 AC-3)`: `src/refmatrix/hub.py:559`, `src/refmatrix/verbs_host.py:149`, `tests/test_bus.py:554`, `tests/test_hub_http.py:892`
- **Files:** `src/refmatrix/hub.py`, `src/refmatrix/verbs_host.py`, `tests/test_bus.py`, `tests/test_hub_http.py`, `tests/test_single_backend.py`
- **Root cause:** task 6d's prose named the bus's database by its engine, and its migration test writes a pre-ALTER `bus.db` with `sqlite3`, outside the census's two bus exclusions (`bus.py`, `test_bus_retention.py`)
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the three prose lines say `bus.db`; the migration line is an ALLOW entry pinned to the exact line, reason "R6: the 6d bus migration test writes a pre-ALTER bus.db", owner S1 R6
- **Status:** fixed `d4c69cf8`
- **Tags:** tests, single-backend, bus, census, 0.93.0
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family docs-process · guard `tests/test_single_backend.py::test_no_sqlite_backend_trace_outside_the_bus_the_refusal_and_the_allow_list`

### bug-622 {#bug-622}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** full-0930: `test_stm_rationale_capture.py::test_a_sig_parked_by_the_old_build_is_before_unknown_not_a_crash`: `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`
- **Files:** `tests/test_stm_rationale_capture.py`
- **Root cause:** `inf.glob("*inflight*")` took the first match; fix-601 (`c5e32461`) puts a hidden, empty `.m1.inflight.json.lock` beside the file, which the glob also matches (pathlib globs dotfiles)
- **Fix:** fix-0930s (kind: change; branch `fix-0930s`, merged with 0.93.0, fixed `d4c69cf8`): the test reads `m1.inflight.json` by name; census `rg -n 'glob\("\*inflight' tests/`: this was the one site
- **Status:** fixed `d4c69cf8`
- **Tags:** tests, stm, glob, lock, 0.93.0
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family test-isolation · guard `tests/test_stm_rationale_capture.py::test_a_sig_parked_by_the_old_build_is_before_unknown_not_a_crash`

### bug-623 {#bug-623}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** fix-0930s's `test_every_swap_refusal_hint_works[ingest-job]` (`fix-0930s-run1.log`, 2026-12-07), following the writer-swap refusal's printed route: `rmx ingest-status <jid>` on a RUNNING job exited 1 with `AttributeError: 'NoneType' object has no attribute 'get'`
- **Files:** `src/refmatrix/cli/ingest_cmds.py` (`ingest_status`)
- **Root cause:** `job.get("result", {}).get("report")`: a running job carries `result: None` (the key is set at registration), so `.get(k, {})` returns None; the line dates from 0.5.3 (`ef9b4468`), so every deployed build crashes on a running job's status
- **Fix:** fixed `8a9f5dd3` (fix-0930s, kind: change): `(job.get("result") or {}).get("report")`, the shape `_tail_ingest_progress` already used; census: the one job-result read of that shape
- **Status:** fixed `8a9f5dd3`
- **Tags:** ingest, cli, status, crash
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_ingest_partition_yield_race.py::test_every_swap_refusal_hint_works`

### bug-625 {#bug-625}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** 0.93.0's live check 6d `#risk-real` (2), 2026-12-07: cliquedb's reply `d0b98711636e` (10:47:42) to the lead's post `9b1412b5b820` started a turn only ~20 minutes late (about 11:07), after the lead had already answered it (`ec440a3d7591`) and acked it through `bus_wait` at 11:05: the user saw it as a pending prompt meanwhile ("you going to answer the prompt from cliquedb"). Two defects: a queued wake waits past idle points, and a queued wake is not withdrawn when its mail is acked elsewhere (a duplicate delivery)
- **Files:** `mod/src/wake.ts` (the session delivery), Claude Code's prompt queue
- **Root cause:** the hub routed it right (`bus_wait`: `rule: reply`, `to: session:5228aee2…`, unread) and the mod's long poll fetched it at 10:47:42 (12.9 s wait), while the lead's turn ran with an AskUserQuestion dialog open; the submitted prompt was not delivered at the idle points after, and a later mod `bus_wait` (10:59:47, 5 ms) saw it unread again with no new turn. Check (1), published while the lead's turn ran without a dialog, started a turn at the turn's end. Cause not yet traced: the dialog, a teammate message winning the next turn, or the retry path (bsd-0930b 6d-M4)
- **Fix:** withdrawn, not a bug (the user, 2026-12-07: "the turn wasn't quite[quiet], are you sure thats a bug"): the session was never idle from 10:47 to 11:06 (each turn ended with a user message, a teammate report or a goal check-in already queued, and a plugin prompt lands only between turns), so the wake came at the first quiet point; the repeat after the lead's ack is 6d D7's at-least-once delivery (a queued prompt is not withdrawn; the id makes the duplicate recognisable), [[task-6d-bus-wake#d7]]
- **Status:** withdrawn
- **Tags:** bus, wake, mod, live-check
- **Prior:** `bsd-0930b-0586298c#live-check` / read / check-gap
- **Seen:** 1 · family other · guard none needed

### bug-626 {#bug-626}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** after-240 (24.0's AFTER run, 2026-12-07) and the lead's read of the live `cli.log`: the mod's UserPromptSubmit `rmx_memory_recall` answers `status: 503, outcome: error` at `wall_ms` 5014-5379 on 14 of 29 calls on 0.93.0 (13 of the lead's prompts, 10:46-11:31; one agent call at 25075 ms) and 17 of 78 on 0.92.0; the calls that succeed take 0-13128 ms
- **Files:** `mod/src/context.ts:64-69` (its deadline is the generated `HOOK_ARGS` timeout), the recall verb's path
- **Root cause:** the prompt recall often needs more than its generated 5 s deadline on the live store; at the deadline the call answers 503 and the prompt gets no recall. Not traced: which leg is slow (embedder, query, snapshot), and whether the shell hook lost the same share under the same budget
- **Fix:** fix-626 (`a68fe477`): traced per leg on the live store and its logs: 30 of 81 mod prompt recalls (query.log, 2026-12-06/07) failed at 5 s, 19 in the `memory_recall` op and 11 in a `snapshot_read` queued in the cli pool; the in-host verb has no replica leg (bug-135), so its dense leg is the op, which searched under `_store_lock` and waited on any write on a cli worker it kept after its caller left (rmxd.log: reads dropped up to 105 s past their deadline). Paired at load 6: the CLI's lock-free replica leg 2.1-2.3 s with 12 rows, the op no answer in 30 s (3 of 3); quiet: the op 2.4 s, rerank 1.2-1.9 s of it, the global leg ~0. The op now reads in one private read on the daemon's read path (`_read_with_fallback(private=True)`), off the writer lock except where that helper falls back to the writer with no wait bound (a partition the snapshot lacks, or no read store: bug-633, bsd-0931 S1); and `PROMPT_RECALL_TIMEOUT_S` 5 -> 10 (L554), the settings entry, `hookargs.ts` and the README table regenerated
- **Status:** fixed (`a68fe477`)
- **Tags:** mod, recall, budget, prompt
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard `tests/test_recall_hook_budget.py::test_mod_prompt_recall_answers_rows_under_a_held_writer` (the mod's request on a real held-writer daemon, a 3 s budget), `tests/test_hook_install_and_promote.py::test_recall_hook_modes_carry_their_budget_and_the_generator_says_so`

### bug-630 {#bug-630}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** arch-295b, 2026-12-07: the `fixed-is-reachable` check flagged its merge of master into its branch (`d5215241`) with "bug-605..623 newly fixed off master", though the merged `workflow/bug_registry.md` is byte-identical to master's `8985f393`; seen again on its next master merge (`dc9d6734`, bug-208)
- **Files:** the rules check `fixed-is-reachable`
- **Root cause:** confirmed by perf-cc F4: `_Env.old` is the first parent only (`checks.py:573-578`, used at :740-746), so a merge of master into a branch reads master's newly fixed rows as new
- **Fix:** `215cd81f` (fix-cc): `builtin_fixed_is_reachable` reads the row in every parent (`_Env.parents` / `olds`: a made commit's parents, or HEAD and the MERGE_HEAD tips while it is made); a row is newly fixed only when it differs from that row in all of them; seen again 2026-12-07 on arch-350's merge of master `1bce5669` (bug-642's `fixed` row, recorded on master)
- **Status:** fixed (`215cd81f`)
- **Tags:** rules-check, false-positive, merge
- **Prior:** `none` / n/a / novel
- **Seen:** 3 · family docs-process · guard tests/test_instruction_checks.py::test_merge_being_made[master-into-branch-fixed-by-master], [fixed-in-merge-commit-off-history]; tests/test_instruction_dispatch.py::test_post_leg_fixed_on_task_branch[master-merged-into-branch]

### bug-635 {#bug-635}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** fix-626's lane run `fix626-a` (2026-12-07): `test_hooks.py::test_template_versions[repo]` and `[history-row]` fail on master: `dispatch-red-green/SKILL.md: version 2.1.1 has no row (its last row is 2.1.0)`
- **Files:** `src/refmatrix/templates/VERSIONS.json`
- **Root cause:** the lead's L550 edit `4e9c7247` bumped the packaged skill to 2.1.1 without `scripts/template-versions.py --append`
- **Fix:** fixed `57927495`: the row appended by the script (2.1.1)
- **Status:** fixed (`57927495`)
- **Tags:** templates, versions, lead
- **Prior:** `test_hooks#test_template_versions` / injected / salience-miss
- **Seen:** 1 · family generated-config · guard `tests/test_hooks.py::test_template_versions`

### bug-636 {#bug-636}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F5 (2026-12-07): `checks.hook_context` (`checks.py:183-204`) lacks the PostToolUse leg's demotion of a merge of master into a branch (`instructions.py:2816-2822`); on a staged merge of `8985f393`, seen-failing fails on master's tests
- **Files:** `src/refmatrix/checks.py`, `src/refmatrix/instructions.py`
- **Root cause:** the commit-msg path builds its context without the merge-of-master rule the PostToolUse path applies
- **Fix:** `215cd81f` (fix-cc): `checks.check_context` is the one builder (`rules_check` and the PostToolUse leg); `demote_off_trunk` applies to a merge read from the repository (`--on auto` or `--head`) on a branch other than master
- **Status:** fixed (`215cd81f`)
- **Tags:** rules-check, merge, latent
- **Prior:** `bug_registry#bug-630` / read / salience-miss
- **Seen:** 1 · family generated-config · guard tests/test_instruction_checks.py::test_merge_being_made[master-into-branch], [branch-into-master]

### bug-637 {#bug-637}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F8 (2026-12-07): seen-failing reads an added implementation summary twice (`checks.py:599-603` and :810), so a surviving mutant is reported twice; 25 of the last 60 merges into master carried the double report. Also, its mutant rule reads prose that describes a mutant as a recorded one: it failed the merge of perf-cc's report on its own F8 sentence
- **Files:** `src/refmatrix/checks.py`
- **Root cause:** two readers of the same added file in one check; the mutant pattern matches any line naming a mutant beside `survive*`
- **Fix:** `215cd81f` (fix-cc): `source_texts(*also)` reads each path once (the added `.md` files and the range's summaries); `recorded_survivors`: a mutation table's row (a `mutant`/`mutation` column) or a line naming a mutant by its id (`M7`, `mutant <id>`) beside a survive word; seen-failing 1.4.0
- **Status:** fixed (`215cd81f`)
- **Tags:** rules-check, seen-failing, duplicate, false-positive
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard tests/test_instruction_checks.py::test_builtin[seen-failing/mutant-survived-in-summary-file] (reported once), [seen-failing/mutant-prose-names-no-mutant], [seen-failing/mutation-table-row-without-an-id]

### bug-638 {#bug-638}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F10 (2026-12-07, not measured: the live daemon is off-limits): `rmx_rules_fire` is `writes=True`, so on the mod path a 3 s commit check holds one of the daemon's 4 write-lane workers (`verbs_host.py:66-67`)
- **Files:** `src/refmatrix/verbs_host.py`, the rules-fire verb
- **Root cause:** a read-mostly check registered as a write verb takes the write lane
- **Fix:** `215cd81f` (fix-cc): in the verb host (`httpsock.in_host()`) `_post_checks` judges in a child process (`_judge_in_child` / `leg_child_main`, the budget left handed over, a child that fails said as a failure); `Verb.lane` (joins the schema entry only when set) and `rmx_rules_fire` declares `lane="read"` (it writes ledger and once files, no store row)
- **Status:** fixed (`215cd81f`)
- **Tags:** mod, daemon, lanes, rules-check
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family daemon-concurrency · guard tests/test_instruction_dispatch.py::test_rules_fire_on_the_mod_path_judges_in_a_child_off_the_write_lane

### bug-639 {#bug-639}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F11 (2026-12-07): `instructions.decide` recomputes `hook_temp_roots()` for every unit (`instructions.py:1746`, reached from :2731): 80 calls and 1,138 lstat calls per commit check, 0.002 s quiet and 15.7 s when 4 CPU-bound threads share the GIL; every PreToolUse decision pays 39 of 40 calls needlessly
- **Files:** `src/refmatrix/instructions.py`
- **Root cause:** a per-fire value computed per unit
- **Fix:** `215cd81f` (fix-cc): `fire` reads `hook_temp_roots()` once and passes `temp_roots` to every `_decide_each` / `decide` (budget sim K=4: 24-28 s → 8.7 s before the checks)
- **Status:** fixed (`215cd81f`)
- **Tags:** instructions, dispatcher, budget, gil
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family budget-latency · guard tests/test_instruction_dispatch.py::test_fire_reads_the_temp_roots_once

### bug-640 {#bug-640}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F13 (2026-12-07): a check the dispatcher's budget cuts is reported wrongly in seven ways: "after X s" is time since the checks started, not the budget; checks still start once the budget is gone and are killed by timing; the header counts `could not run` as a break (arch-265's clean lint read as "breaks 1 check"); the next step says "fix it and amend" with nothing to fix and no command judges HEAD; the once marker is written whatever the outcome, so HEAD is not judged again; the ledger cause is only `could not run` (budget, missing script and timeout look alike, 8 live rows today); the kept output shows a killed step's partial text unlabelled
- **Files:** `src/refmatrix/checks.py:376-414`, :469, :520-521; `src/refmatrix/instructions.py:2824`, :2839-2840
- **Root cause:** the budget-cut path was written as a failure path, not as "not judged"
- **Fix:** `215cd81f` (fix-cc): outcome `not judged` (cause `budget`) for a check the budget stopped or never started; no check starts once the budget is gone; the window, the time used before the checks and each check's own seconds named; the header counts only `fail` as a break; next step `rmx rules check --on auto --head` (new `--head`, verb arg `head`); the once marker only when `rep.finished`; ledger cause `<class> <s>s`, the class `fail`, `cannot-start`, `timeout` or `budget`, or `budget not-started`; a cut check's output marked partial
- **Status:** fixed (`215cd81f`)
- **Tags:** rules-check, dispatcher, reporting
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family silent-failure · guard tests/test_instruction_dispatch.py::test_post_leg_budget_reports_what_did_not_run[cut-mid-run], [spent-before-start]; tests/test_instruction_checks.py::test_rules_check_seconds_and_head (`--head`)

### bug-641 {#bug-641}

- **Opened:** 2026-12-07
- **Release:** -
- **Symptom:** perf-cc F14 (2026-12-07): the commit-check leg applies the dispatcher's own project's checks to a commit in any repo (`instructions.py:2781`), while `rmx rules check` loads the target repo's own table (`verbs.py:3397`); a commit in a non-refmatrix repo got "breaks 4 check(s)", each script check failing with exit 127, and the live ledger shows the same four failing together on 2026-12-03 14:58 (agent tldr-fix)
- **Files:** `src/refmatrix/instructions.py`, `src/refmatrix/verbs.py`
- **Root cause:** two loaders of the check table, one keyed on the wrong repo
- **Fix:** `215cd81f` (fix-cc): `_judge_commits` loads `checks.load_checks(repo)` per repository; the dispatcher's table only says the leg exists; a repository with no table is not judged
- **Status:** fixed (`215cd81f`)
- **Tags:** rules-check, cross-project, dispatcher
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard tests/test_instruction_dispatch.py::test_post_leg_judges_a_repo_by_its_own_table

### bug-642 {#bug-642}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** ctx-inv (2026-12-07) and the lead's probe the same day (Claude Code 2.1.337): an agent spawned as a named teammate gets NONE of its agent definition's preloaded skill bodies; a plain background subagent of the same role gets them. Probe: two `ch-runner` agents, no tools; the plain one quoted `lane-verify`'s first sentence and `ch-runner-local`'s H1 verbatim, the teammate (probe-642t) answered "absent" for both and saw no skill body at all. Every named dispatch (all of this week's agents) ran without its procedure skills: `dispatch-red-green`, `self-audit`, `lane-verify`, `mutation-loop`, `bsd-pass`, `spec-lessons`; only the overlay has a fallback line ("If your preloaded skills do not include `<role>-local` … read it first")
- **Files:** `src/refmatrix/templates/agents/*.md` (the generated definitions' fallback line), the lead's dispatch prompts
- **Root cause:** Claude Code's teammate spawn does not apply the `skills:` preload a subagent spawn does; the definitions assume the preload and cover only the overlay
- **Fix:** open: the fix is on branch fix-642 (`f7788a58`, `21cf7649`), recorded `fixed` on master after the merge: `compose.with_skills` renders, at a `<!-- rmx:preloads -->` marker in each of the 12 cores, one line asking for `.claude/skills/<name>/SKILL.md` of each skill on the `skills:` line, from the same list (`compose.preload_fallback`); `instructions.strip_generated` reduces the region to the marker, so copy class and version rows ignore it; a core that has skills to preload but no marker is refused; cores bumped a minor with VERSIONS rows, installed copies re-rendered
- **Status:** fixed `21cf7649`
- **Tags:** agents, skills, teammates, delivery
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family memory-session · guard `tests/test_hooks.py::test_core_preamble` (the marker; plant `missing-preloads-marker`), `tests/test_composition.py::test_overlay_skill[preload-fallback]` and `[preload-planted-skill]`, `test_agent_render[core-without-preloads-marker]`

### bug-646 {#bug-646}

- **Opened:** 2026-12-07
- **Release:** 0.93.1
- **Symptom:** the lead, 2026-12-07, checking bsd-0931 B1's fix: the brief skill's `#checklist` is 2,108 B after chg-limits (`469d8ae1`, brief 2.2.0), over the 2,000 B inject cap of `brief-gate`, so the dev tree's `install-hooks` would refuse on it too once bsd-pass is cut
- **Files:** `src/refmatrix/templates/skills/brief/SKILL.md`, `.claude/skills/brief/SKILL.md`
- **Root cause:** a template section that feeds an inject unit grew with no compile of the units before the commit; chg-limits' tests did not compile the units
- **Fix:** fixed by the lead in `d19f0623`: `#checklist` cut to 1,957 B (brief 2.2.1); the class fix is 0931-CF1 (a commit check that compiles the units on a template edit)
- **Status:** fixed `d19f0623`
- **Tags:** instruction-units, inject-cap, templates
- **Prior:** `reference_skill_section_feeds_an_inject_cap#how` / unknown-transcript / check-gap
- **Seen:** 3 · family generated-config · guard `.claude/checks/units-compile.md` (0931-CF1, green-0931): a commit or merge touching `src/refmatrix/templates/` or `.claude/{skills,triggers,checks,rules,agents,practices}/` compiles both layers and stops on a refusal; `tests/test_instruction_checks.py::test_units_compile_refuses_an_over_cap_inject`

### bug-654 {#bug-654}

- **Opened:** 2026-12-07
- **Release:** unreleased
- **Symptom:** full-0931 (0.93.1's full suite at `822fe07e`): `tests/test_instruction_units.py::test_first_skills_are_units[brief]` E `assert '2.3.1' == '2.1.0'`; `[bsd-pass]` E `assert '4.1.2' == '4.0.1'`; `[dispatch-red-green]` E `assert '2.1.1' == '2.1.0'`
- **Files:** `822fe07e:tests/test_instruction_units.py:992` (`_SKILL_VERSION`) "_SKILL_VERSION = {"bsd-pass": "4.0.1", "brief": "2.1.0", "self-audit": "2.0.1","
- **Root cause:** the test pins each first skill's version as a literal, so every template bump breaks it; the release's bumps (brief: `469d8ae1`, `bf8a5f75`, `02b70ed9`, `d19f0623`, `2d92cc9e`; bsd-pass: `933bfa91`, `d19f0623`, `2d92cc9e`; dispatch-red-green: `4e9c7247`) ran no test of this file; introduced by `4e9c7247`, `469d8ae1`, `933bfa91` (the first bump of each)
- **Fix:** fix-pins `4a0c4eb6` (Status reads `fixed` on master at the merge, R162): `tests/instruction_units_support.py::released_version(rel)` reads a template's newest `VERSIONS.json` row (a file with no row fails); every site of the mechanism reads it instead of a literal table: `_SKILL_VERSION` and `_UNIT_VERSION` (`test_instruction_units.py`, 3 asserts), `PACK_VERSIONS` (`pack_problems`), `_CHECK_VERSION` (`test_instruction_checks.py`); mini lane `fix-pins-4a0c4eb6`: 611 passed, 1 skipped, 1 xfailed
- **Status:** fixed (`4a0c4eb6`)
- **Tags:** tests, pin, templates, versions
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_instruction_units.py::test_first_skills_are_units` (its skills and their gates), `::test_first_denies_inventory`, `::test_pack_files_are_well_formed`, `tests/test_instruction_checks.py::test_first_checks_table` (each through `u.released_version`; no literal version table is left in `tests/`)

### bug-655 {#bug-655}

- **Opened:** 2026-12-07
- **Release:** unreleased
- **Symptom:** full-0931 at `822fe07e`: `tests/test_repo_hooks_in_sync.py::test_repo_instruction_artifacts_match_their_render` E `instruction artifacts drift — run rmx install-hooks --apply`; `::test_this_checkout_is_composed_and_current` E `this checkout's artifacts are not current`
- **Files:** `822fe07e:.claude/skills/brief/SKILL.md:9` "installed_from: "0.90.2+b62c90eccc32""; `822fe07e:.claude/skills/bsd-pass/SKILL.md:9` "installed_from: "0.90.2+0981e85672b5""; `822fe07e:.claude/commands/ch-implement.md:10` "installed_from: "0.90.2+7ea80c46fafc""; `822fe07e:.claude/commands/ch-review.md:10` "installed_from: "0.90.2+8cd2557d31b3""; `.claude/skills/dispatch-red-green/SKILL.md` (a local edit, `cd29710c`)
- **Root cause:** the release edited the templates of these five without re-rendering the repo's own installed copies; the deployed `rmx` (0.93.0) renders only its own templates, so the copies trail until the deploy's `install-hooks --apply`, while the test runs the release sha's render; introduced by `2d92cc9e`, `d19f0623`, `91c77d2b`, `4e9c7247`
- **Fix:** `6eed8fd6` (0.93.1's deploy step 6: the copies re-rendered by 0.93.1's `install-hooks --apply`, dispatch-red-green under `--force`); `tests/test_repo_hooks_in_sync.py` passes at `4a0c4eb6` (mini lane `fix-pins-4a0c4eb6`, fix-pins); the class (a template commit re-renders this repo's copy) stays bug-650's open units-compile leg
- **Status:** fixed (`6eed8fd6`)
- **Tags:** tests, generated-config, install-hooks, templates
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family generated-config · guard prose-only

### bug-656 {#bug-656}

- **Opened:** 2026-12-07
- **Release:** unreleased
- **Symptom:** full-0931 at `822fe07e`: `tests/test_timing_helpers.py::test_bug228_the_generated_recall_command_carries_the_5s_budget_and_with_budget_swaps_only_it` E `assert (1 == 1 and 10.0 == 5.0)`
- **Files:** `822fe07e:tests/test_timing_helpers.py:138` (`test_bug228_the_generated_recall_command_carries_the_5s_budget_and_with_budget_swaps_only_it`) "assert len(idx) == 1 and float(toks[idx[0] + 1]) == 5.0, cmd"; `822fe07e:src/refmatrix/hooks.py:96` "PROMPT_RECALL_TIMEOUT_S = 10"
- **Root cause:** fix-626 raised the prompt recall's budget to 10 s (L554) and did not run this file, which pins 5 s as a literal; introduced by `a68fe477`
- **Fix:** fix-pins `4a0c4eb6` (Status reads `fixed` on master at the merge, R162): the assert reads `hooks.PROMPT_RECALL_TIMEOUT_S`, and asserts it differs from `HANG_GUARD_S` so the `--with-budget` swap stays observable; renamed `test_bug228_the_generated_recall_command_carries_its_budget_and_with_budget_swaps_only_it`; mini lane `fix-pins-4a0c4eb6`: 611 passed, 1 skipped, 1 xfailed
- **Status:** fixed (`4a0c4eb6`)
- **Tags:** tests, pin, recall, budget
- **Prior:** `none` / n/a / novel
- **Seen:** 1 · family other · guard `tests/test_timing_helpers.py::test_bug228_the_generated_recall_command_carries_its_budget_and_with_budget_swaps_only_it`
