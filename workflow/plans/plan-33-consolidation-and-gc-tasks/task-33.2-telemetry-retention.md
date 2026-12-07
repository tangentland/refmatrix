---
gmd: "0.1"
id: task-33.2-telemetry-retention
title: "Task 33.2: telemetry retention: cli.log, query.log, recall-events.jsonl and hook_failures.jsonl rotated at 10 MiB, kept 60 days or 128 MiB per class with a rollup and an archive offer before any delete; rmxd.log and the launchd logs capped; the wake's empty waits counted (bug-609)"
tags: [task, plan-33, retention, telemetry, jsonl-ledger, logs, rotation, row-1o]
metadata:
  node_type: task
  status: approved
  plan: plan-33-consolidation-and-gc
  kind: feature
  pop_row: 1o
  created: 2026-12-07
---

# Task 33.2: telemetry retention {#root}

> Plan: [[plan-33-consolidation-and-gc]] step 33.2 · POP row 1o · kind: feature (RED and GREEN
> apart) · rulings L444, L450, L454, L535, L537 · bug-518, bug-519, bug-333, bug-524 (the cap;
> the loop's cause is 33.8), bug-609 · read at `f34e32e7`; every line cited was checked there.
> Approved by L537 with Q289's rotation ([[#d2-rotation]]) and every other question (a).

rel: part-of -> [[plan-33-consolidation-and-gc]]
rel: implements -> [[plan-33-consolidation-and-gc#steps-table]]
rel: implements -> [[plan-33-consolidation-and-gc#policy-table]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c5]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c6]]
rel: derives-from -> [[consolidation-inventory-2026-12-02#c11]]
rel: derives-from -> [[bug_registry#bug-333]]
rel: derives-from -> [[ledger-rulings#rulings]]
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
or skip rows (bug-333). Policy (L450, L454, L537): the four ledgers rotate at 10 MiB; each class
keeps 60 days or 128 MiB, whichever comes first; a segment past either is offered to the user
for archiving and deleted only when asked; a daily rollup is written first and kept forever;
`rmxd.log` rotates at 32 MiB with one old file. {#why}

## D1. Four ledgers on `jsonl_ledger`, appends never rotate or reap {#d1-ledgers}

`cli.log` (`_append_cli_row` and `log_cli_intent`, one append), `query.log` (the call row,
`:692`), `recall-events.jsonl` (`emit_recall_events`; `use_observations.py:271` checks it) and
`hook_failures.jsonl` (`hook_reports.record`, `hook_reports.py:93`, and the bash wrapper
`hooks._counted`, `hooks.py:944`) append under the ledger's lock, `jsonl_ledger.locked`
(`.<name>.lock`, flock). A new `append(..., reap=False)` writes the row and nothing else:
rotation and the limits run on the daemon's tick ([[#d2-rotation]]), never on a hook's path.
The bash wrapper runs its one `printf >>` under `/usr/bin/lockf -k -t 2` on the same lock file
(BSD `lockf` takes an `flock(2)` lock, the one Python's `fcntl.flock` takes); a lock it cannot
get in 2 s, or a missing `lockf`, appends unlocked and says so on stderr. Each writer's failure
policy is unchanged (6b's G6 owns it, below). {#d1-body}

## D2. Rotation, the per-class limits and the archive offer (Q289, L537) {#d2-rotation}

One step, `telemetry_retention`, on the daemon's existing tick thread
(`_start_factslog_compact_tick`, `daemon.py:2819`; no new thread, plan `#scheduler`; Q286),
outside `_store_lock`, for its own store root's four classes; the hub home's are the hub home
daemon's. A class is the live file and its segments. Test knobs (CLAUDE.md `#test-discipline`
rule 6): the tick interval (exists), `RMX_TELEMETRY_SEGMENT_BYTES` (10 MiB),
`RMX_TELEMETRY_CLASS_MAX_BYTES` (128 MiB), `RMX_TELEMETRY_KEEP_DAYS` (60) and a clock
`RMX_RETENTION_NOW`. {#d2-lead}

1. **Rotate at 10 MiB.** A live file at or over 10 MiB is renamed, under its lock, to
   `<class>.rotating` (the lock is held for the rename only; the next append starts a fresh
   live file). Outside the lock it is split at line boundaries into segments of at most 10 MiB,
   `<class>.<seq>` (6 digits, increasing, oldest first), then removed. The first sequence
   number is written to `<class>.rotating.seq` before the split, so a rerun after a crash
   writes the same names; while `<class>.rotating` exists, readers ignore the segments
   numbered from that sequence. The first run on today's files splits them (dev `cli.log`
   66 MiB into 7 segments). A segment is never written again.
2. **The limits, per class.** A segment is past a limit when its newest row's day is more than
   60 days before today (the day from the row's own `ts`: local for `cli.log` and `query.log`,
   UTC for `recall-events.jsonl`, the epoch's local day for `hook_failures.jsonl`), or when the
   class's bytes exceed 128 MiB: oldest first, segments are past the limit until the live file
   and the segments not offered fit in 128 MiB. The live file is never past a limit.
3. **Rollup first.** Before a segment is offered, its rows roll up into
   `<class>.rollup.jsonl` (never rotated): one row per (segment, day, key) of [[#d4-keys]],
   `{"segment", "day", "class", "key", "rows", "sum"}`; a line that is not a JSON object is
   counted on a `{"segment", "unreadable"}` row, never dropped unsaid. A segment the rollup names is never
   rolled again, and lifetime counts are the rollup plus the raw rows of the files it does not
   name, so a crash between the rollup and any later step counts each row once.
4. **Offer, never delete.** A rolled segment past a limit is recorded as offered in
   `<store>/telemetry-retention.json` (class, segment, bytes, first and last day, reason `age`
   or `size`, offered at). Nothing is deleted or moved by the tick. With no answer the segment
   stays, offered, for as long as the user leaves it; the class may then exceed 128 MiB.
5. **Said.** One `rmxd.log` line per class per run (rotated, segments, offered, bytes, error);
   `rmx daemon status` and `rmx telemetry retention` list the offers (`never` when no run). A
   failed class is loud there; the next class still runs (plan `#counted`).

## D3. How the offer reaches the user, and the answer {#d3-offer}

- **SessionStart.** `rmx rules fire --event SessionStart` (`cli/admin_cmds.py:327`, the
  generated SessionStart entry that already prints the failure report; file reads only, no
  daemon) prints one line when segments were offered since it last said:
  `rmx telemetry: <n> log segment(s), <MiB> MiB, past 60 days or 128 MiB (<classes>): kept
  until you answer: rmx telemetry retention --archive DIR | --delete`. Said once per newly
  offered segment (the said set kept in `telemetry-retention.json`); no new hook entry.
- **The answer.** `rmx telemetry retention` lists the offers. `--archive DIR` moves each
  offered segment to `DIR/<store-name>/<class>/` (made if missing), checks size and sha256 at
  the destination, then removes it from the store. `--delete` prints what it will remove and
  asks y/N (`--yes` skips the prompt). Both act only on offered segments (never the live file,
  never an unoffered segment; `--class` narrows), write the rollup first if a segment lacks it,
  print one line per segment and exit 1 naming any segment left. A CLI admin command, not a
  verb: no agent deletes telemetry (subagents are read-only on live stores); GREEN adds it to
  the verb parity test's CLI-only set.

## D4. Rollup keys {#d4-keys}

| class | key | sum |
|---|---|---|
| `cli.log` | `cmd` (mod rows) or `_subcommand_of(argv)`, `source`, `phase`, `_outcome_of(row)` | `latency_ms`; `out_bytes` and the rows that had it |
| `query.log` | `kind`, `source`, `invocation`, `outcome` | `latency_ms`; rows with `cardinality` 0 |
| `recall-events.jsonl` | `channel`, `invocation`, `stage`, `scope`, `kind` | none |
| `hook_failures.jsonl` | `instructions._failure_kind(row)`, `hook` | none |

No session, name, query id, argv or body in a key. `rmx telemetry` (`summarize_cli_log`) and
`rmx telemetry --agent-usage` print one line of lifetime totals from the rollup, and say when
their window starts before the oldest raw row on disk. {#d4-said}

## D5. Readers read the class {#d5-readers}

`jsonl_ledger.class_files(path)` returns a class's files in order (segments, then the live
file, minus the split-in-progress rule of D2 point 1). Every reader goes through it: `read_log`
(`telemetry.py:703`), `read_cli_log` (`:783`), `read_query_log` (`:913`),
`delivered_in_session` (`:1985`, its 4 MB backward cap continues into the newest segment),
`agent_usage_report` (`:2193`, `:2280`, `:2312`), `hook_failures_view` (`:2983`),
`use_observations` (`use_observations.py:1101`), `modctl` (`modctl.py:389`), `rmx cli-log` and
`rmx log` (`cli/daemon_cmds.py:1264`, `:1364`), `failure_report` (`instructions.py:3154`) and
`hook_reports._recent_keys` (`hook_reports.py:69`, its tail spanning a rotation). {#d5-body}

## D6. The hook-failure report counts per kind for life (bug-333) {#d6-report}

`failure_report` (`instructions.py:3126`) keeps, per kind, the lifetime count it has said
(`lifetime` in `.hook_failures.reported.json`); the new rows of a kind are its lifetime count
now minus that, and they are the newest rows of that kind in the class. Rows of a segment
archived or deleted before they were said are said as a count (`N, K of them in a segment
removed before this report`). A state without `lifetime` is read once by today's
`_said_rows` and rewritten; the old keys are still written, so a rollback re-says rows at most
once. {#d6-body}

## D7. `rmxd.log`: a repeat once, a cap (bug-518) {#d7-rmxd}

The learn drain's skip line (`daemon.py:2563`) is written when the state or the queue depth
changes, not every tick; the ingest's per-file `pass1-skip` / `pass2-skip` progress lines
(`_progress`, `daemon.py:4375`, `:4494`) become one summary line per ingest run with the
skipped count. Over 32 MiB (`RMX_DAEMON_LOG_MAX_BYTES`), `_log` closes the file, renames it to
`rmxd.log.1` (replacing the old one) and reopens; the size is the handle's position, no stat.
The two tailers, `_stream_ingest_progress` (`cli/ingest_cmds.py:21`) and the UI's log tail
(`ui/server.py:604`), reopen when the path's inode changes. {#d7-body}

## D8. The launchd logs are capped at 4 MiB (bug-524, the cap; Q290) {#d8-launchd}

The daemon, the hub and the session indexer's run each check their own `StandardOutPath` and
`StandardErrorPath` (`launchctl.py:397`, `:467`; `session_launchctl.py:207`) first thing at
start (the daemon's before the supervised start's "already running" refusal), and the daemon
and the hub again on their existing loop: over 4 MiB, rename to `<name>.1` (replacing the old
one) and `os.dup2` a fresh file at the path onto fd 1 or 2, so no line is lost and the next
launch appends to the fresh file. {#d8-body}

## D9. An empty wake wait is a count, not a row (bug-609; Q292) {#d9-wake}

The verb host writes no row for an `rmx_bus_wait` request answered 2xx with no delivery and not
`stopping`; it counts it per session, and writes one row `{"cmd": "verb rmx_bus_wait",
"outcome": "empty", "count", "first_ts", "last_ts", "session"}` when the session's next wait
delivers (before that wait's row), when the window's hour has passed (checked on each wait),
and at the host's stop. A hard kill loses at most one window's count. This amends 24.2 R9's
"one row per call" ([[task-24.2-daemon-verb-host-http#r9]]) for this one verb. {#d9-body}

## D10. `query.log` keeps no prompt text (Q287, Q288) {#d10-query}

A `scan` row's `body` (the raw prompt) is written as `null` with `body_sha256` and `body_len`;
every other kind keeps its body, which two `rmx telemetry` reports read (`telemetry.py:1026`,
`:1043`). Prompt text already in the log ages out with its segments. {#d10-body}

## Acceptance {#acceptance}

- **AC-1** A live file over the segment size is rotated by the next tick into segments of at
  most that size, at line boundaries, in order; the lock is held only for the rename; rows
  appended meanwhile land in the fresh live file. {#ac-1}
- **AC-2** At `RMX_RETENTION_NOW` = day 0 + 61, a segment whose newest day is older than 60
  days is offered; with the class over its byte limit, the oldest segments are offered until
  the rest fits; the live file is never offered; every offered segment is in the rollup first,
  and for every key the rollup plus the raw rows of unnamed files equal the counts before.
  {#ac-2}
- **AC-3** Nothing is removed by the tick: after ten more ticks with no answer every offered
  segment is still on disk and still listed. {#ac-3}
- **AC-4** The SessionStart entry prints the offer line once per newly offered segment, and
  not again until another is offered; `--archive DIR` moves the offered segments with size and
  sha256 checked; `--delete` removes them after a yes; neither touches the live file or an
  unoffered segment; lifetime counts are unchanged across both. {#ac-4}
- **AC-5** At each crash point (a `.rotating` file half split; a rollup appended and the
  segment not yet offered; a segment archived and not yet removed) lifetime counts are exact
  and the next run finishes. {#ac-5}
- **AC-6** No append is lost: rows appended by `rmx` during a rotation or while the test holds
  the lock are in the class after it; the bash wrapper's append waits on a held lock. {#ac-6}
- **AC-7** Every D5 reader returns the same rows across a rotation as before it.
  {#ac-7}
- **AC-8** The SessionStart failure report says each hook-failure row once across a rotation
  and an archive, and says removed unsaid rows as a count. {#ac-8}
- **AC-9** `rmxd.log` rotates at its cap with one `.1`; an `rmx ingest` that streams progress
  across a rotation keeps streaming; a repeated skip is one line per change. {#ac-9}
- **AC-10** A launchd log over 4 MiB is rotated at the next start; the start's own line is in
  the fresh file. {#ac-10}
- **AC-11** 20 empty waits and one delivering wait write two rows (one with `count` 20); the
  hour's end and the host's stop each flush an open count. {#ac-11}
- **AC-12** A `scan` row holds no prompt text; a `context` row keeps its body. {#ac-12}

## RED tests {#red}

Through what users call: a real sandbox daemon with the tick knob and D2's knobs (status read by
`rmx daemon status --json`); `rmx` CLI calls for appends and for `rmx telemetry retention`; the
generated SessionStart and wrapper commands run by real bash; the hub's verb host over its
socket (`tests/test_hub_http.py`'s fixture). Each class's seed rows copy a real row's shape from
the dev logs (fields and value forms; no prompt text, lesson [[spec-lessons#t-real-input]]).
Locks are held by a real `jsonl_ledger.locked` in the test, never patched. {#red-lead}

| # | test [cases] | file | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_telemetry_class_rotates_at_its_segment_size` [cli.log; query.log; recall-events; hook_failures; a first-run oversized file split] | new `tests/test_telemetry_retention.py` | AC-1 | `AssertionError: no retention run in daemon status after the tick` |
| R2 | `test_a_segment_past_60_days_or_the_class_size_is_rolled_up_and_offered` [age; size; both; live file over size (not offered); an unreadable line] | `tests/test_telemetry_retention.py` | AC-2, AC-3 | `AssertionError: no retention run in daemon status after the tick` |
| R3 | `test_the_user_is_asked_before_a_segment_leaves` [SessionStart line once; second session silent; `--archive DIR`; `--delete` with yes; `--delete` answered no (kept); live file and unoffered segment untouched] | `tests/test_telemetry_retention.py` | AC-4 | `Error: No such command 'retention'.` |
| R4 | `test_an_interrupted_rotation_or_answer_counts_each_row_once` [half-split `.rotating`; rollup without offer; archived and not removed] | `tests/test_telemetry_retention.py` | AC-5 | `AssertionError: no retention run in daemon status after the tick` |
| R5 | `test_an_append_during_a_rotation_is_kept` [CLI row while the test holds the lock; wrapper row while the lock is held; `lockf` missing (unlocked, said)] | `tests/test_telemetry_retention.py` | AC-6 | `AssertionError: wrapper appended while the ledger lock was held` |
| R6 | `test_readers_see_the_same_rows_across_a_rotation` [`rmx telemetry`; `--agent-usage`; `rmx cli-log`; `delivered_in_session` across the segment edge] | `tests/test_telemetry_retention.py` | AC-7 | (pass) at HEAD: no rotation exists; a guard for D5 |
| R7 | `test_the_failure_report_says_each_row_once_across_a_rotation` [said then archived; archived unsaid; a pre-33.2 state file] | `tests/test_hook_reports.py` | AC-8, through the generated SessionStart command | `AssertionError: no retention run in daemon status after the tick` |
| R8 | `test_rmxd_log_rotates_at_its_cap_and_tailers_follow` [cap 64 KiB; a streaming `rmx ingest`; two rotations keep one `.1`] | `tests/test_telemetry_retention.py` | AC-9 | `AssertionError: rmxd.log is 70 KiB over a 64 KiB cap, no rmxd.log.1` |
| R9 | `test_a_repeated_skip_is_logged_once_per_change` [learn-disabled, 5 ticks, same depth; depth changes; 20 unchanged GMD docs] | `tests/test_daemon_learn_guard.py`, `tests/test_ingest_progress.py` | AC-9 | `AssertionError: 5 learn-disabled lines for one state` |
| R10 | `test_a_launchd_log_is_capped_at_start` [daemon "already running" start; hub; session indexer] | `tests/test_telemetry_retention.py` | AC-10; the test opens the file `O_APPEND` as launchd does (the faked boundary, registered) | `AssertionError: daemon.stderr.log 5 MiB over a 4 MiB cap at start` |
| R11 | `test_an_empty_bus_wait_is_a_count_not_a_row` [20 empty + 1 delivering; window end; host stop] | `tests/test_hub_http.py` | AC-11 | `AssertionError: 21 cli.log rows for 20 empty waits and one delivery` |
| R12 | `test_query_log_keeps_no_prompt_text` [scan row; context row keeps its body] | `tests/test_telemetry_outcomes.py` | AC-12 | `AssertionError: prompt text in query.log` |

{#red-table}

**Mutants, each must fail the named test:** the tick deletes an offered segment → R2, R3; the
rollup after the offer → R4; a rolled segment rolled again → R4; the split without its recorded
sequence → R4 half-split case; the live file offered → R2; `--delete` without the prompt → R3
no case; the offer line said every session → R3 second-session case; a reader on the live file
only → R6; the wrapper without `lockf` → R5; the report keyed by row count → R7; the rotation
without reopening → R8's tail; the skip logged per tick → R9; the cap checked after the refusal
→ R10 "already running"; the count never flushed at stop → R11. {#mutants}

## Files {#files}

`jsonl_ledger.py` (`append(reap=False)`, rotation and split, `class_files`, the limits, the
rollup, lifetime counts), `telemetry.py` (the three writers, the readers, rollup keys, the
lifetime line, `scan` bodies, the `retention` command's core), `cli/` (`rmx telemetry
retention`; `rules fire --event SessionStart`'s offer line), `daemon.py` (`telemetry_retention`
on the tick, status, `_log`'s cap, the skip lines, the launchd cap), `hub.py` and
`session_ingest.py` (the launchd cap at start), `verbs_host.py` (the empty-wait count),
`hooks.py` (`_counted`'s `lockf`), `hook_reports.py`, `instructions.py` (`failure_report`),
`use_observations.py`, `modctl.py`, `cli/ingest_cmds.py`, `ui/server.py` (reopen on rotation),
`docs/SYSTEM.md` (retention, the offer, the answer). Tests above. {#files-body}

## Specs this changes {#specs-changed}

24.2 R9 (one row per verb call): amended for `rmx_bus_wait`'s empty waits. I1.b2 `#d6`: the
helper gains `reap=False`, rotation and a rollup; its three ledgers keep reap-on-append.
I1.b3's counted-failure wrapper and bsd-0900 M2's `_said_rows` (D6 keeps reading the old state
once); `test_hook_wiring.py::test_every_counted_producer_is_reported_at_session_start` finds
producers by their `>> '<root>/hook_failures.jsonl'` sink text (`hooks.py:865`), which the
`lockf` form must keep matching. CF1 `#specs-changed` named this task for
`hook_reports.record`. Plan-33's 60-day row cut (L450) is replaced by L537's rotation and
offer. In flight in 0.94.0 on the same files: 6b's G6 (telemetry writers, bug-545: telemetry
only under a resolved store) and G5/G22 (`daemon.py`); bug-609 left 6b's G24a by L535. Re-read
against master at the merge ([[spec-lessons#i-stale-by-another-task]]). {#specs-changed-body}

## Risks {#risks}

- SA-3: every writer of the four classes is in D1 and every reader in D5 (`rg -n
  "CLI_LOG_NAME|LOG_NAME|EVENTS_NAME|HOOK_FAILURES_REL|cli.log"` at HEAD; GREEN lists any it
  adds); every writer of `rmxd.log` is the daemon's `_log` (else D7's position count
  undercounts).
- SA-4: the tick holds a class's lock for a rename only; the first run's split of the dev
  store's 156 MiB `recall-events.jsonl` runs on the tick thread, never on a hook.
- SA-5: a store with no running daemon is not rotated and its status says `never`.
- SA-6: each limit has a real state in R2 (an aged segment, an oversized class).
- SA-7: a failed rotation, a missed lock, a failed archive check and an offer the user has not
  answered are each said and counted.
- [[spec-lessons#i-decision-against-risks]]: D2's "offer, never delete" means a class can grow
  past 128 MiB when the user does not answer; that is the user's rule (L537: nothing deleted
  unasked), and AC-3 pins it, so no later change may read the limit as a delete trigger.

## Questions {#questions}

All answered by the user on 2026-12-07 (L537). {#q-lead}

- Q-a (Q286): the reap's trigger: **(a)** the daemon's tick; (b) on append. Answered (a).
  {#q-a}
- Q-b (Q287): `query.log`'s body: **(a)** hash only `scan` rows; (b) every body. Answered (a):
  D10. {#q-b}
- Q-c (Q288): prompt text already in `query.log`: **(a)** ages out; (b) scrubbed. Answered (a):
  it leaves with its segments under D2. {#q-c}
- Q-d (Q289): a size cap beside the 60 days: (a) 256 MiB, oldest days dropped; (b) days only.
  Answered otherwise: rotate at 10 MiB; per class 60 days or 128 MiB, whichever first; an
  archive offer before any delete, nothing deleted unasked; the rollup first. D2, D3. {#q-d}
- Q-e (Q290): the launchd log cap: **(a)** 4 MiB with one `.1`; (b) 32 MiB. Answered (a): D8.
  {#q-e}
- Q-f (Q291): `sync.log`, `helix.log`, `hub.log`: **(a)** a deferral row to 33.7 on 17.2; (b)
  here. Answered (a); the lead writes the deferral row. {#q-f}
- Q-g (Q292): the empty-wait window: **(a)** an hour; (b) a day. Answered (a): D9. {#q-g}
