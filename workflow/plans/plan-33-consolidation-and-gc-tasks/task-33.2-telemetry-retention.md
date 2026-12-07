---
gmd: "0.1"
id: task-33.2-telemetry-retention
title: "Task 33.2: telemetry retention: cli.log, query.log, recall-events.jsonl and hook_failures.jsonl on jsonl_ledger with a daily rollup, rmxd.log and the launchd logs capped, the wake's empty waits counted (bug-609)"
tags: [task, plan-33, retention, telemetry, jsonl-ledger, logs, row-1o]
metadata:
  node_type: task
  status: drafting
  plan: plan-33-consolidation-and-gc
  kind: feature
  pop_row: 1o
  created: 2026-12-07
---

# Task 33.2: telemetry retention {#root}

> Plan: [[plan-33-consolidation-and-gc]] step 33.2 · POP row 1o · kind: feature (RED and GREEN
> apart) · rulings L444, L450, L454, L535 · bug-518, bug-519, bug-333, bug-524 (the cap; the
> loop's cause is 33.8), bug-609 · read at `f34e32e7`; every line cited was checked there.

rel: part-of -> [[plan-33-consolidation-and-gc]]
rel: implements -> [[plan-33-consolidation-and-gc#steps-table]]
rel: implements -> [[plan-33-consolidation-and-gc#policy-table]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c5]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c6]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c11]]
rel: derives-from -> [[bug_registry#bug-333]]
rel: derives-from -> [[agent-brief-arch-331]]
rel: amends -> [[task-24.2-daemon-verb-host-http#r9]]
rel: depends-on -> [[refmatrix/adr-0007-instruction-architecture#ledger]]
rel: depends-on -> [[task-I1.b2-marker-and-ledger#d6]]
rel: related-to -> [[task-cf1-hook-report-surface]]
rel: related-to -> [[task-6d-bus-wake]]
rel: related-to -> [[task-33.1-stop-no-op-writes]]
rel: related-to -> [[spec-lessons#m-contradicting-specs]]
rel: related-to -> [[spec-lessons#i-stale-by-another-task]]

**Why.** `cli.log` (66 MiB), `query.log` (5.8 MiB, prompt text kept) and
`recall-events.jsonl` (156 MiB, 12.7 MiB a day over 7 days) are bare appends that are never
reaped (`telemetry.py:416`, `:497`, `:692`, `:1592`); `rmxd.log` is 93% two repeated lines
and never rotates (`daemon.py:1004`); the launchd logs hold a relaunch loop's 20,293 lines; the
hub's verb host writes one `cli.log` row per 20 s wake wait, about 4,100 a day per idle
session (bug-609, `verbs_host.py:763`). `hook_failures.jsonl` grows under a persistent
failure, and its SessionStart report keys what it said by row position, so a reap would re-say
or skip rows (bug-333). Policy (L450, L454): 60 days per row, a daily rollup kept forever so
lifetime counts stay exact, `rmxd.log` rotated at 32 MiB with one old file. {#why}

## D1. Four ledgers on `jsonl_ledger`, appends never reap {#d1-ledgers}

`cli.log` (`_append_cli_row` and `log_cli_intent`, one append), `query.log` (the call row,
`:692`), `recall-events.jsonl` (`emit_recall_events`) and `hook_failures.jsonl`
(`hook_reports.record`, `hook_reports.py:93`, and the bash wrapper `hooks._counted`,
`hooks.py:944`) append under the ledger's lock, `jsonl_ledger.locked` (`.<name>.lock`, flock).
A new `append(..., reap=False)` writes the row without the reap: a reap reads the whole file,
and 60 days of `recall-events.jsonl` at the 7-day rate is about 760 MiB, which a prompt hook
must never pay. The bash wrapper runs its one `printf >>` under `/usr/bin/lockf -k -t 2` on
the same lock file (BSD `lockf` takes an `flock(2)` lock, the one Python's `fcntl.flock`
takes); a lock it cannot get in 2 s, or a missing `lockf`, appends unlocked and says so on
stderr. Each writer's failure policy is unchanged (6b's G6 owns it, below). {#d1-body}

## D2. The reap: daily, on the daemon's tick, day by day, with a rollup {#d2-reap}

One step, `telemetry_retention`, on the daemon's existing tick thread
(`_start_factslog_compact_tick`, `daemon.py:2819`; no new thread, plan `#scheduler`), outside
`_store_lock`, for its own store root's four ledgers; the hub home's are reaped by the hub
home's daemon. Each ledger at most once a day by `jsonl_ledger`'s stamp. Test knobs: the tick
interval (exists) and a retention clock `RMX_RETENTION_NOW` (CLAUDE.md `#test-discipline`
rule 6). {#d2-lead}

1. **Cut by whole days.** A row is dropped when its day (from its own `ts`: the local date for
   `cli.log` and `query.log`, the UTC date for `recall-events.jsonl`, the local date of the
   epoch for `hook_failures.jsonl`) is older than today minus 60 days. A row with no readable
   day and an unreadable line are kept, as today (`jsonl_ledger._reap_unlocked`).
2. **Rollup first.** The dropped rows' counts go to `<ledger>.rollup.jsonl` beside it, never
   reaped: one row per (day, key) of [[#d3-keys]], `{"day", "ledger", "key", "rows", "sum"}`,
   appended before the ledger is replaced. A day the rollup already holds is never rolled again;
   its rows are dropped and counted as `already_rolled`. Lifetime counts are the rollup plus the
   raw rows whose day it does not hold, so a crash between the rollup and the replace counts
   every row once.
3. **Appends wait only for the tail.** Phase 1, unlocked: read the file to its size at start,
   write the kept rows to a temp file, compute the rollup. Phase 2, under the lock: copy the
   bytes appended since verbatim, append the rollup, replace. A stale temp from a crash is
   removed by the next run and counted.
4. **Said.** One `rmxd.log` line per ledger per run (`dropped`, `kept`, `rolled_days`,
   `already_rolled`, bytes before and after, error), and `rmx daemon status` shows the last run
   per ledger (`never` when none). A failed ledger is loud there; the next ledger still runs
   (plan `#counted`).

## D3. Rollup keys {#d3-keys}

| ledger | key | sum |
|---|---|---|
| `cli.log` | `cmd` (mod rows) or `_subcommand_of(argv)`, `source`, `phase`, `_outcome_of(row)` | `latency_ms`; `out_bytes` and the rows that had it |
| `query.log` | `kind`, `source`, `invocation`, `outcome` | `latency_ms`; rows with `cardinality` 0 |
| `recall-events.jsonl` | `channel`, `invocation`, `stage`, `scope`, `kind` | none |
| `hook_failures.jsonl` | `instructions._failure_kind(row)`, `hook` | none |

No session, name, query id, argv or body in a key. `rmx telemetry` (`summarize_cli_log`) and
`rmx telemetry --agent-usage` print one line of lifetime totals from the rollup, and say when
their window starts before the oldest raw day. {#d3-said}

## D4. The hook-failure report counts per kind for life (bug-333) {#d4-report}

`failure_report` (`instructions.py:3126`) keeps, per kind, the lifetime count it has said
(`lifetime` in `.hook_failures.reported.json`); the new rows of a kind are its lifetime count
now minus that, and they are the newest rows of that kind in the file. Rows rolled up before
they were said are said as a count (`N, K of them reaped before this report`). A state without
`lifetime` is read once by today's `_said_rows` and rewritten; the old keys are still written,
so a rollback re-says rows at most once. {#d4-body}

## D5. `rmxd.log`: a repeat once, a cap (bug-518) {#d5-rmxd}

The learn drain's skip line (`daemon.py:2563`) is written when the state or the queue depth
changes, not every tick; the ingest's per-file `pass1-skip` / `pass2-skip` progress lines
(`_progress`, `daemon.py:4375`, `:4494`) become one summary line per ingest run with the
skipped count. Over 32 MiB (`RMX_DAEMON_LOG_MAX_BYTES`), `_log` closes the file, renames it to
`rmxd.log.1` (replacing the old one) and reopens; the size is the handle's position, no stat.
The two tailers, `_stream_ingest_progress` (`cli/ingest_cmds.py:21`) and the UI's log tail
(`ui/server.py:604`), reopen when the path's inode changes. {#d5-body}

## D6. The launchd logs are capped (bug-524, the cap) {#d6-launchd}

The daemon, the hub and the session indexer's run each check their own `StandardOutPath` and
`StandardErrorPath` (`launchctl.py:397`, `:467`; `session_launchctl.py:207`) first thing at
start (the daemon's before the supervised start's "already running" refusal), and the daemon
and the hub again on their existing loop:
over the cap, rename to `<name>.1` and `os.dup2` a fresh file at the path onto fd 1 or 2, so no
line is lost and the next launch appends to the fresh file. {#d6-body}

## D7. An empty wake wait is a count, not a row (bug-609) {#d7-wake}

The verb host writes no row for an `rmx_bus_wait` request answered 2xx with no delivery and not
`stopping`; it counts it per session, and writes one row `{"cmd": "verb rmx_bus_wait",
"outcome": "empty", "count", "first_ts", "last_ts", "session"}` when the session's next wait
delivers (before that wait's row), when the window's hour has passed (checked on each wait),
and at the host's stop. A hard kill loses at most one window's count. This amends 24.2 R9's
"one row per call" ([[task-24.2-daemon-verb-host-http#r9]]) for this one verb. {#d7-body}

## Acceptance {#acceptance}

- **AC-1** After a retention run at `RMX_RETENTION_NOW` = day 0 + 61, each of the four ledgers
  holds no row of a day older than 60 days, keeps every newer row and every unreadable line,
  and for every key its rollup rows plus its raw rows equal the counts before the run. {#ac-1}
- **AC-2** At each crash point (rollup appended and file not replaced; stale temp left) the
  lifetime counts are exact and the next run finishes without rolling a day twice. {#ac-2}
- **AC-3** No append is lost: rows appended by `rmx` while a reap is in phase 1 or holds the
  lock are in the file after it; the bash wrapper's append waits on a held ledger lock. {#ac-3}
- **AC-4** The SessionStart report says each hook-failure row once across a reap, and says rows
  reaped before they were said as a count. {#ac-4}
- **AC-5** `rmxd.log` rotates at its cap with one `.1`; an `rmx ingest` that streams progress
  across a rotation keeps streaming; a repeated skip is one line per change. {#ac-5}
- **AC-6** A launchd log over its cap is rotated at the next start; the start's own line is in
  the fresh file. {#ac-6}
- **AC-7** 20 empty waits and one delivering wait write two rows (one with `count` 20); the
  hour's end and the host's stop each flush an open count. {#ac-7}
- **AC-8** `rmx daemon status` shows the last retention run per ledger; `rmx telemetry` prints
  the lifetime line. {#ac-8}

## RED tests {#red}

Through what users call: a real sandbox daemon with the tick knob and `RMX_RETENTION_NOW`
(status read by `rmx daemon status --json`); `rmx` CLI calls for appends; the generated wrapper
command run by real bash; the hub's verb host over its socket (`tests/test_hub_http.py`'s
fixture). Each ledger's seed rows copy a real row's shape from the dev logs (fields and value
forms; no prompt text, lesson [[spec-lessons#t-real-input]]). Locks are held by a real
`jsonl_ledger.locked` in the test, never patched. {#red-lead}

| # | test [cases] | file | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_telemetry_ledger_keeps_60_days_and_rolls_up_the_rest` [cli.log; query.log; recall-events (UTC); hook_failures (epoch); an unreadable line] | new `tests/test_telemetry_retention.py` | AC-1, AC-8 | `AssertionError: no retention run in daemon status after the tick` |
| R2 | `test_an_interrupted_reap_counts_each_row_once` [rollup without replace; stale temp] | `tests/test_telemetry_retention.py` | AC-2 | `AssertionError: no retention run in daemon status after the tick` |
| R3 | `test_an_append_during_a_reap_is_kept` [CLI row while the test holds the lock; wrapper row while the lock is held; `lockf` missing (unlocked, said)] | `tests/test_telemetry_retention.py` | AC-3 | `AssertionError: wrapper appended while the ledger lock was held` |
| R4 | `test_the_failure_report_says_each_row_once_across_a_reap` [said then reaped; reaped unsaid; a pre-33.2 state file] | `tests/test_hook_reports.py` | AC-4, through the generated SessionStart command | `AssertionError: no retention run in daemon status after the tick` |
| R5 | `test_rmxd_log_rotates_at_its_cap_and_tailers_follow` [cap 64 KiB; a streaming `rmx ingest`; two rotations keep one `.1`] | `tests/test_telemetry_retention.py` | AC-5 | `AssertionError: rmxd.log is 70 KiB over a 64 KiB cap, no rmxd.log.1` |
| R6 | `test_a_repeated_skip_is_logged_once_per_change` [learn-disabled, 5 ticks, same depth; depth changes; 20 unchanged GMD docs] | `tests/test_daemon_learn_guard.py`, `tests/test_ingest_progress.py` | AC-5 | `AssertionError: 5 learn-disabled lines for one state` |
| R7 | `test_a_launchd_log_is_capped_at_start` [daemon "already running" start; hub; session indexer] | `tests/test_telemetry_retention.py` | AC-6; the test opens the file `O_APPEND` as launchd does (the faked boundary, registered) | `AssertionError: daemon.stderr.log 5 MiB over a 4 MiB cap at start` |
| R8 | `test_an_empty_bus_wait_is_a_count_not_a_row` [20 empty + 1 delivering; window end; host stop] | `tests/test_hub_http.py` | AC-7 | `AssertionError: 21 cli.log rows for 20 empty waits and one delivery` |
| R9 | `test_query_log_keeps_no_prompt_text` [scan row; context row keeps its body] (per Q-b) | `tests/test_telemetry_outcomes.py` | `body` null, `body_sha256` and `body_len` set on a scan row | `AssertionError: prompt text in query.log` |

{#red-table}

**Mutants, each must fail the named test:** the rollup after the replace → R2; a rolled day
rolled again → R2; phase 2 without the tail copy → R3; the wrapper without `lockf` → R3; the
report keyed by row count → R4; the rotation without reopening → R5's tail; the skip logged
per tick → R6; the cap checked after the refusal → R7 "already running"; the count never
flushed at stop → R8. {#mutants}

## Files {#files}

`jsonl_ledger.py` (`append(reap=False)`, the day cut, the rollup, the two-phase reap, lifetime
counts), `telemetry.py` (the three writers, rollup keys, the lifetime line), `daemon.py`
(`telemetry_retention` on the tick, status, `_log`'s cap, the skip lines, the launchd cap),
`hub.py` and `session_ingest.py` (the launchd cap at start), `verbs_host.py` (the empty-wait count),
`hooks.py` (`_counted`'s `lockf`), `hook_reports.py`, `instructions.py` (`failure_report`),
`cli/ingest_cmds.py`, `ui/server.py` (reopen on rotation), `docs/SYSTEM.md` (retention). Tests
above. {#files-body}

## Specs this changes {#specs-changed}

24.2 R9 (one row per verb call): amended for `rmx_bus_wait`'s empty waits. I1.b2 `#d6`: the
helper gains `reap=False` and a rollup; its three ledgers keep reap-on-append. I1.b3's
counted-failure wrapper and bsd-0900 M2's `_said_rows` (D4 keeps reading the old state once).
CF1 `#specs-changed` named this task for `hook_reports.record`. In flight in 0.94.0 on the same
files: 6b's G6 (telemetry writers, bug-545: telemetry only under a resolved store) and G5/G22
(`daemon.py`); bug-609 sat in 6b's G24a and moves here by L535. Re-read against master at the
merge ([[spec-lessons#i-stale-by-another-task]]). {#specs-changed-body}

## Risks {#risks}

- SA-3: every writer of the four files is in D1 (`rg -n "CLI_LOG_NAME|LOG_NAME|EVENTS_NAME|HOOK_FAILURES_REL"`
  at HEAD, GREEN lists them); every reader of them still reads (they see a shorter file only);
  every writer of `rmxd.log` is the daemon's `_log` (else D5's position count undercounts).
- SA-4: the reap holds the lock for the tail copy only; the first run on the dev store reads
  156 MiB on the tick thread, never on a hook.
- SA-5: a store with no running daemon is not reaped and its status says `never`.
- SA-7: a failed reap, a missed lock and a dropped late row are each said and counted.
- [[spec-lessons#i-decision-against-risks]]: D2's day-granular cut is what makes the rollup's
  crash rule (point 2) exact.

## Questions {#questions}

- Q-a: the reap's trigger: **(a, rec)** the daemon's tick (D2); (b) `jsonl_ledger`'s stamp on
  append, as the three small ledgers do (a prompt hook pays a whole-file pass once a day). {#q-a}
- Q-b: `query.log`'s body: **(a, rec)** hash only `scan` rows (the raw prompt); other kinds
  keep the lookup string two `rmx telemetry` reports read (`telemetry.py:1026`, `:1043`); (b)
  hash every body, as the plan's words say, and drop those two reports. {#q-b}
- Q-c: prompt text already in `query.log`: **(a, rec)** ages out within 60 days; (b) the first
  reap scrubs it. {#q-c}
- Q-d: 60 days of `recall-events.jsonl` at 5 to 12.7 MiB a day is 300 to 760 MiB: **(a, rec)**
  also cap each ledger at 256 MiB, oldest whole days first, rolled up the same way (needs the
  user's word; L450 named days only); (b) 60 days only, measured a month after deploy. {#q-d}
- Q-e: the launchd log cap: **(a, rec)** 4 MiB with one `.1`; (b) 32 MiB as `rmxd.log`. {#q-e}
- Q-f: `sync.log`, `helix.log`, `hub.log` (plain, each under 1.1 MiB) are in the policy table
  but not in 33.2's text: **(a, rec)** a deferral row to 33.7 on 17.2; (b) D5's cap here. {#q-f}
- Q-g: the empty-wait window: **(a, rec)** an hour (at most 24 rows a session a day); (b) a
  day. {#q-g}
