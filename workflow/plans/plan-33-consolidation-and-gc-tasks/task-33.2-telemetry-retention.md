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
> Approved by L537 with Q289's rotation ([[#d2-rotation]]) and every other question (a); a
> segment's close drives the work through the rotate event ([[#d2b-event]]; the user,
> 2026-12-07, through the lead); Q-h answered (Q293 = a, L540): `summary` is the third
> built-in subscriber, every other candidate later or elsewhere. Build order (arch-cf1b,
> 2026-12-07, [[#d6-cf2]]): CF2 merges first and 33.2's GREEN follows it, behind 26.5 (L548);
> 33.2's RED can be written now.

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

## D1. Four ledgers on `jsonl_ledger`; only the store's daemon rotates {#d1-ledgers}

`cli.log` (`_append_cli_row` and `log_cli_intent`, one append), `query.log` (the call row,
`:692`), `recall-events.jsonl` (`emit_recall_events`; `use_observations.py:271` checks it) and
`hook_failures.jsonl` (`hook_reports.record`, `hook_reports.py:93`, and the bash wrapper
`hooks._counted`, `hooks.py:944`) append under the ledger's lock, `jsonl_ledger.locked`
(`.<name>.lock`, flock). {#d1-lead}

- **The Python writers** call a new `jsonl_ledger.append_line(path, line, *, rotate_at=None)
  -> AppendResult`: it takes the writer's own serialized line, so every row's bytes stay as
  today (`json.dumps(record)` for `cli.log` and `query.log`, `json.dumps(rec, default=str)` for
  `recall-events.jsonl`, `hook_reports.record`'s own line), and `delivered_in_session`'s 4 MB
  backward cap and `hook_reports._recent_keys`' tail read the same bytes. It never reaps and
  takes no `now`, `keep_s` or `row_epoch`. The existing `append(path, row, *, now, keep_s,
  row_epoch)` (sorted keys, ASCII escaping, reap when due) is unchanged for its three ledgers.
- **Who closes.** A CLI, hook or hub process passes no `rotate_at` and only appends; the
  store's daemon passes the segment size for its own root (`retention.rotate_at(root)`, set
  only in the process that installed the daemon's registry, [[#d2b-event]]), so its appends
  close a full segment ([[#d2-rotation]] point 1). `AppendResult` gains `closed` (the segment
  path, or None). No whole-file pass ever runs on an append.
- **The bash wrapper.** In `_counted`'s failure path (`hooks.py:989`) the one `printf … >>
  '<root>/hook_failures.jsonl'` is wrapped, and nothing else changes; the `$( { <body> ; } …)`
  capture before it keeps its form, so CF2's R8 parser still reads it. The rendered text:

  ```
  { /usr/bin/lockf -s -t 2 9 || printf 'rmx <hook>: hook_failures lock not taken in 2 s; row appended unlocked\n' >&2;
    printf '<row>' "$(/bin/date +%s)" "$s" "$L" >> '<root>/hook_failures.jsonl'; } 9>> '<root>/.hook_failures.jsonl.lock';
  ```

  (one line in the rendered command). `lockf`'s file-descriptor form (`lockf [-s] [-t
  seconds] fd`, man page: "used to lock inside a shell script") locks fd 9, which the group
  holds open until its `}`; the lock is the `flock(2)` lock Python's `fcntl.flock` takes on
  the same file. Nothing is re-quoted: the `printf` and its arguments are today's, so a cause
  holding `'` or `%` is written as today. `9>>` creates the lock file when it is missing (a
  first failure in a fresh store). A timeout, or a missing `/usr/bin/lockf` (exit 127), takes
  the `||` branch: one stderr line, and the row is still appended, unlocked
  ([[#d2-rotation]] point 7 counts such a row).
- Each writer's failure policy is unchanged (6b's G6 owns it, below). {#d1-body}

## D2. Rotation, the per-class limits and the archive offer (Q289, L537) {#d2-rotation}

A segment's close is the event that drives the work (the user, 2026-12-07: "we can use the
rotation for triggering actions"); the daemon's daily tick is the backstop. Each store's daemon
does it for its own root's four classes (the hub home's are the hub home daemon's), outside
`_store_lock`. A class is the live file and its segments. Test knobs (CLAUDE.md
`#test-discipline` rule 6): the tick interval (exists), `RMX_TELEMETRY_SEGMENT_BYTES` (10 MiB),
`RMX_TELEMETRY_CLASS_MAX_BYTES` (128 MiB), `RMX_TELEMETRY_KEEP_DAYS` (60) and a clock
`RMX_RETENTION_NOW`. {#d2-lead}

1. **Close a segment at 10 MiB.** When the daemon's own append to a class leaves the file at or
   over 10 MiB (the position after an `O_APPEND` write is the file's size, whoever wrote the
   rest), it renames the live file, under the lock it already holds, to `<class>.<seq>` (6
   digits, increasing; the next append starts a fresh live file) and raises the rotate event
   ([[#d2b-event]]) with reason `size`. A rename only: the lock is held no longer than the
   append's. A locked writer never writes a closed segment; the one exception, the bash
   wrapper's unlocked fallback, is point 7's. The segment's size at its close is recorded in
   `telemetry-retention.json`.
2. **The tick, as the backstop.** The daily `telemetry_retention` step on the existing tick
   thread (`_start_factslog_compact_tick`, `daemon.py:2819`; no new thread, plan `#scheduler`;
   Q286) does only what no append can: (a) the age cut for a ledger that never fills a segment:
   a live file whose oldest row is past 60 days has those rows sealed into a segment and the
   rest kept live (a rewrite of a file under 10 MiB, under its lock), reason `age`; (b) a class
   at or over 10 MiB that no daemon append closed (`hook_failures.jsonl`, whose writers are
   bash and CLI processes), reason `size`; (c) a live file over twice the segment size (today's
   files at the first run: dev `cli.log` 66 MiB becomes 7 segments) is renamed to
   `<class>.rotating` and split at line boundaries, in this order: the first sequence number
   is written to `<class>.rotating.seq`; each segment is written to a temp name and renamed to
   `<class>.<seq>`; `<class>.rotating` is removed; `<class>.rotating.seq` is removed. A rerun
   after a crash reads the same first number and writes the same names. Readers follow
   [[#d5-readers]]'s split rule, so they see each row once throughout. One event per segment,
   raised after `<class>.rotating` is removed; (d) the limits check of
   point 3 for segments that aged past 60 days with no new close; (e) any rotate event not yet
   dispatched (a crash or a stop between a close and its subscribers).
3. **The limits, per class.** A segment is past a limit when its newest row's day is more than
   60 days before today (the day from the row's own `ts`: local for `cli.log` and `query.log`,
   UTC for `recall-events.jsonl`, the epoch's local day for `hook_failures.jsonl`), or when the
   class's bytes exceed 128 MiB: oldest first, segments are past the limit until the live file
   and the segments not offered fit in 128 MiB. The live file is never past a limit.
4. **Rollup first.** Before a segment is offered, its rows roll up into
   `<class>.rollup.jsonl` (never rotated): one row per (segment, day, key) of [[#d4-keys]],
   `{"segment", "day", "class", "key", "rows", "sum"}`; a line that is not a JSON object is
   counted on a `{"segment", "unreadable"}` row, never dropped unsaid. A segment the rollup
   names is never rolled again over the bytes it covers, and lifetime counts are the rollup
   plus the raw rows of the files it does not name and of a named segment's bytes past its
   rolled size (point 7), so a crash between the rollup and any later step counts each row
   once.
5. **Offer, never delete.** A rolled segment past a limit is recorded as offered in
   `<store>/telemetry-retention.json` (class, segment, bytes, first and last day, reason `age`
   or `size`, offered at). Nothing is deleted or moved by the daemon. With no answer the
   segment stays, offered, for as long as the user leaves it; the class may then exceed
   128 MiB.
6. **Said.** One `rmxd.log` line per close and per tick run (class, segment, reason, offered,
   bytes, each subscriber's outcome); `rmx daemon status` and `rmx telemetry retention` list
   the last close and tick per class and the offers (`never` when none). A failed class or
   subscriber is loud there; the next still runs (plan `#counted`).
7. **A late row in a closed segment is counted.** The bash fallback ([[#d1-body]]) can open
   the live path just before a close and write just after it, so its row lands in the segment.
   The tick (and every answer of D3, before it acts) compares each segment's size with its
   recorded size; a segment that grew has its new tail rolled up as a supplement, keyed
   `(segment, from_byte)` so it is rolled once, and its recorded size moves to the new end.
   Lifetime counts read a segment's raw bytes past its rolled size as raw rows. Each
   supplement is one `rmxd.log` line.

## D2b. The rotate event {#d2b-event}

A small in-process registry in the daemon, `retention.on_rotate(name, fn)`: no shell command,
no hook config, nothing a CLI or hook process loads. {#d2b-lead}

- **Raised** by every close of D2 (points 1 and 2), with `(root, class, segment, reason)`.
  Raising only queues the event and wakes the tick thread (its interval wait becomes a wait on
  the stop event or this queue), so the append that closed the segment returns at once and no
  subscriber runs on a request thread or under a ledger lock.
- **Dispatched** on the tick thread, events in sequence order, subscribers in registration
  order. Each (segment, subscriber) done is recorded in `telemetry-retention.json` (under its
  own `jsonl_ledger.locked`), so a restart runs only what is missing: at least once, and each
  subscriber is idempotent per segment. A subscriber that raises is one `rmxd.log` line and a
  count in status; the next subscriber and the next event still run.
- **Registered at daemon start, in this order**, the three this task builds: `rollup` (D2 point
  4), `limits` (point 3, over the whole class, offering what is past either limit, point 5),
  and `summary` (one `rmxd.log` line per closed segment from its rollup: rows, days, error
  rate, hook bytes per prompt; Q293 = a, L540). Every later subscriber is Q-h's table's, and
  each later task registers its own. {#d2b-body}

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
- **The command's shape.** `rmx telemetry` (`cli/daemon_cmds.py:978`) becomes a click group
  with `invoke_without_command=True`, so every current `rmx telemetry [options]` call runs as
  today, and `retention` is its subcommand; the generated CLI-tree docs are regenerated.
- **Failure modes of the answer.** A destination file of the same name and sha256 counts as
  archived (a rerun after a crash removes the store copy); one with another sha256 is refused
  for that segment, which stays. An unwritable `DIR` or a failed check removes nothing.
  `--delete` with no terminal and no `--yes` reads no answer, so it keeps everything and exits
  1 saying so. A segment answered while the tick offers more is unaffected: each answer acts
  only on the segments it listed. The answer takes the class's lock only to remove a segment's
  file and record it in `telemetry-retention.json`.
- **Status.** `rmx daemon status --json` carries `retention`: per class the last close (time,
  segment, reason), the last tick run, the offered segments (count, bytes), subscriber failures
  and the last error; the text form prints one line per class.
- **SessionStart cost.** 33.2 adds to `rules fire --event SessionStart` at most the offer
  line (one line, at most 300 B, only when a segment was newly offered) and D6's lifetime
  count. The offer line reads only `telemetry-retention.json`; the lifetime count reads the
  `hook_failures` class (small: 44 KB in dev today) and its rollup. No segment of the three
  large classes is read at SessionStart. The entry has no `hook_budget` channel today; CF2 adds
  its capability check to the same entry in the same release. AC-15 measures the entry with
  both: the second of 33.2 and CF2 to merge runs the joint measurement, and the figure goes in
  its implementation summary and in both specs.

## D4. Rollup keys {#d4-keys}

| class | key | sum |
|---|---|---|
| `cli.log` | `cmd` (mod rows) or `_subcommand_of(argv)`, `source`, `phase`, `_outcome_of(row)` | `latency_ms`; `out_bytes` and the rows that had it |
| `query.log` | `kind`, `source`, `invocation`, `outcome` | `latency_ms`; rows with `cardinality` 0 |
| `recall-events.jsonl` | `channel`, `invocation`, `stage`, `scope`, `kind` | none |
| `hook_failures.jsonl` | `kind` as written in the row (absent: `dispatcher`), `hook`, `usage_error` (`bool(instructions.USAGE_ERROR_RE.search(row["stderr"]))`, computed when the row is rolled) | none |

No session, name, query id, argv or body in a key. Every key is a field the writer wrote or a
pure function of written fields fixed when the row is rolled, never a classification a later
release recomputes: `hook_failures` is keyed on the written `kind`, `hook` and `usage_error`,
not on `_failure_kind(row)`, which CF2 changes ([[#d6-cf2]]). `usage_error` is frozen at the
roll: a later change to `USAGE_ERROR_RE` reclassifies raw rows only, never a rolled one, so a
rolled `skew` count is history. A rollup row without `usage_error` (none is written, but a
hand-made or older one) reads false. A row's kind, raw or rolled, is one rule,
`instructions.failure_kind(kind, usage_error)` (CF2's: `skew` when `usage_error`, else the
written `kind`, an absent or unknown one read as `dispatcher`); the hook_failures key function
in `telemetry.py` imports `USAGE_ERROR_RE` from `instructions` inside the function, so neither
module imports the other at load. `rmx telemetry` (`summarize_cli_log`) and
`rmx telemetry --agent-usage` print one line of lifetime totals from the rollup, and say when
their window starts before the oldest raw row on disk. {#d4-said}

## D5. Readers read the class {#d5-readers}

`jsonl_ledger.class_files(path)` returns a class's files in order: segments by sequence, then
the live file. **The split rule** (D2 point 2 (c)): while `<class>.rotating` exists it is
returned in place of the segments its split writes, namely every segment numbered from the
first number in `<class>.rotating.seq` up; all their rows are still in `<class>.rotating`, so
each row is read once. `.rotating` with no `.seq` file yet: no segment of the split exists, so
nothing is left out. A `.seq` file with no `.rotating` (a crash between the last two steps):
the split is complete, every segment is returned, and the next run removes the `.seq` file. A
reader whose listed `.rotating` vanishes before it opens it lists the class again, once; a
second vanish is an error it says. `delivered_in_session` at SessionStart during the first
run's 156 MiB split therefore reads `.rotating` and loses or doubles nothing (AC-7).
Every reader goes through `class_files`: `read_log`
(`telemetry.py:703`), `read_cli_log` (`:783`), `read_query_log` (`:913`),
`delivered_in_session` (`:1985`, its 4 MB backward cap continues into the newest segment),
`agent_usage_report` (`:2193`, `:2280`, `:2312`), `hook_failures_view` (`:2983`),
`use_observations` (`use_observations.py:1101`), `modctl` (`modctl.py:389`), `rmx cli-log` and
`rmx log` (`cli/daemon_cmds.py:1264`, `:1364`), `failure_report` (`instructions.py:3154`) and
`hook_reports._recent_keys` (`hook_reports.py:69`, its tail spanning a rotation). {#d5-body}

## D6. The hook-failure report counts the class for life (bug-333) {#d6-report}

`failure_report` (`instructions.py:3126`) finds new rows today by one position in the live
file (`_said_rows`, `rows[said:]`), and resets it to 0 when the file has fewer rows than the
position (`:3166`: "the file was cut"). Rotation cuts the live file at every close, so that
position would say the whole new live file again after each one. 33.2 replaces the position
with one count over the class's lifetime, all kinds together:

1. **`said_total`** in `.hook_failures.reported.json` is the rows of the class said in its
   lifetime. It is the one authority for "new". The lifetime total now is D2 point 4's
   lifetime count (the rollup's rows, plus the raw rows of the files it does not name and of a
   named segment's bytes past its rolled size). The new rows are the newest (lifetime total
   now − `said_total`) rows of the class, in class order (segments by sequence, the live file
   last, rows by offset), classified at report time: a raw row by `_failure_kind(row)`, a
   rollup row by `failure_kind(key.kind, key.usage_error)`. Each kind's line counts its new
   rows; `said_total` becomes the lifetime total now. {#d6-said-total}
2. **New rows no longer on disk.** A new row is read raw while its file is on disk (rolled or
   not, so the line keeps its `since`, cause and `newest`). New rows in a segment already
   archived or deleted exist only as rollup counts. They are said as a count inside their
   kind's line: `N ... since <ts>, K of them in a segment removed before this report`, `since`
   then being the oldest such segment's first day. {#d6-removed}
3. **`lifetime`** ({kind: count} over the whole class under today's rule) is written for display
   (`rmx telemetry`'s lifetime line, D3's SessionStart cost) and is never subtracted. A row that
   a later release reads under another kind (CF2's `skew`) moves between `lifetime` counts and
   is never said again, because "new" is counted over all kinds together. {#d6-lifetime}
4. **Clamp.** When the lifetime total now is below `said_total` (a state file copied from
   another store, a hand edit, or a rollback that kept `said_total` from a newer class), nothing
   new is said, `said_total` is reset to the lifetime total now, and the report adds one line:
   `rmx rules: failure report state said <said_total> rows, the class holds <total>; reset,
   nothing said`. No count is ever negative. {#d6-clamp}
5. **First read, rollback.** A state without `said_total` (0.93's, or CF2's alone) starts from
   `_said_rows(state)`. That is correct across rotations: the position counts the live file
   from its start, the class's first rows are the file's first rows, and no segment is removed
   unasked, so before 33.2's first report the position equals the rows said in the class's
   lifetime. The legacy `rows` and per-kind keys stay written, counted over the live file
   `hook_failures.jsonl` alone, which is all a release before 33.2 reads, so a rollback reads a
   position in the file it reads and re-says rows at most once. `capability_said` (CF2) holds
   no count and no position; 33.2 carries it as found. {#d6-rollback}

A row appended without the lock after the 2 s wait can land in a segment closed just before it
(the bash wrapper opens the live path after the wait, D1). Its count is exact (the segment's
tail past its rolled size is a supplement, D2 point 7), but in class order it sits before rows
already said, so the line that counts it may name a newer row's cause. Accepted: the wrapper
says the unlocked append on stderr, and the count is never lost or doubled. {#d6-body}

**Shared with CF2** ([[task-cf2-generated-config-ahead-of-runtime]], 0.94.0, rev-specs
`#t332-cf2`, `#tcf2-rotation`). CF2 changes the same function and state file: `_failure_kind`
(a row read as `skew` from its `stderr`), `FAILURE_KINDS`, and `capability_said` in
`.hook_failures.reported.json`. Were "new" a per-kind subtraction, rows said under `handoff`
before CF2 and read as `skew` after it would go negative under one kind and be said again
under the other. The schema below was agreed with arch-cf1b, who owns it, on 2026-12-07, and
CF2 states the same text in its D4b (`#failure-schema`):

- **One rule for a row's kind.** `instructions.failure_kind(kind, usage_error)`: `skew` when
  `usage_error`, else the written `kind`, an absent or unknown one read as `dispatcher`.
  `_failure_kind(row)` is `failure_kind(row.get("kind"),
  bool(USAGE_ERROR_RE.search(row.get("stderr") or "")))`. `USAGE_ERROR_RE` and
  `failure_kind` live in `instructions.py`; CF2's `capabilities` imports them.
- **A stable rollup key** (D4): the written `kind`, `hook`, `usage_error`, frozen at the roll;
  a rollup row without `usage_error` reads false.
- **One authority for "new"**: `said_total` (D6 point 1). `lifetime` is display only (point 3).
  A state without `said_total` starts from `_said_rows(state)`; the legacy keys stay written
  (point 5).
- **The clamp** (point 4), stated in both specs.
- **`capability_said`** is CF2's: `{"runtime": "<version>", "misses": [sorted names]}`. It holds
  no count and no position, so no rotation resets it; whether a `skew` row is new comes from
  `said_total`.
- **Build order.** CF2 merges first: it adds `skew`, `USAGE_ERROR_RE`, `failure_kind` and
  `capability_said`, and keeps today's position. 33.2's GREEN follows it: it adds
  `said_total`, `lifetime`, the rollup's frozen key and the clamp. CF2's GREEN waits for 26.5
  (L548), so 33.2's GREEN waits behind both. 33.2's RED is written against this schema now:
  its tests write usage-error rows as `_counted` writes them (click's `Error: No such
  command ...` as literal `stderr`) and import nothing CF2 adds, so they collect and fail for
  their named reason before and after CF2 merges. If the lead orders 33.2 first, the schema holds unchanged
  and 33.2's GREEN adds `USAGE_ERROR_RE` (CF2 D4's forms) and `failure_kind` itself, with
  `skew` absent from `FAILURE_KINDS` until CF2. {#d6-cf2}

rel: depends-on -> [[task-cf2-generated-config-ahead-of-runtime]]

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
delivers (before that wait's row), when the window's hour has passed (checked only on the same
session's next wait), and at the host's stop. A session that stops waiting is never checked
again, so its count is held until the host stops, and a hard kill loses every ended session's
count since the host started, not one window's (bug-727). This amends 24.2 R9's
"one row per call" ([[task-24.2-daemon-verb-host-http#r9]]) for this one verb. Every reader that
counts calls counts a count row as its `count`: `_aggregate_cli_rows` (`telemetry.py:809`),
`summarize_context` (`:1125`), `agent_usage_report` (`:2174`) and D4's rollup (`rows` adds
`count`), so `rmx telemetry` reports the same number of waits as before. {#d9-body}

## D10. `query.log` keeps no prompt text (Q287, Q288) {#d10-query}

A `scan` row's `body` (the raw prompt) is written as `null` with `body_sha256` and `body_len`;
every other kind keeps its body, which two `rmx telemetry` reports read (`telemetry.py:1026`,
`:1043`). Prompt text already in the log ages out with its segments. {#d10-body}

## Acceptance {#acceptance}

- **AC-1** The daemon's append that takes a class to the segment size closes the segment at
  once (a rename under the lock it holds) and raises the event; a CLI or hook append past the
  size closes nothing; a class only CLI and bash processes write is closed by the next tick; a
  file over twice the size is split by the tick into segments of at most the size, at line
  boundaries, in order; rows appended meanwhile land in the fresh live file. {#ac-1}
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
  unoffered segment; lifetime counts are unchanged across both; a same-sha destination counts
  as archived, another sha is refused and the segment stays; `--delete` with no terminal and no
  `--yes` keeps everything and exits 1; `rmx telemetry` with each of its current options runs as
  before the group. {#ac-4}
- **AC-5** At each crash point (a `.rotating` file half split; a rollup appended and the
  segment not yet offered; a segment archived and not yet removed) lifetime counts are exact
  and the next run finishes. {#ac-5}
- **AC-6** No append is lost: rows appended by `rmx` during a rotation or while the test holds
  the lock are in the class after it; the bash wrapper's append waits on a held lock; its row
  is byte-identical to today's for a cause holding `'`, `%` and `"`; in a fresh store with no
  lock file the wrapper creates it and writes its row; each Python writer's row bytes equal
  today's. {#ac-6}
- **AC-7** Every D5 reader returns the same rows across a rotation as before it, and the same
  rows at each step of a split (`.rotating` alone; `.seq` written; some segments written;
  `.rotating` removed; `.seq` removed): each row once, none lost. {#ac-7}
- **AC-8** The SessionStart failure report says each hook-failure row once across a rotation
  and an archive, and says removed unsaid rows as a count; `said_total` after a report equals
  the lifetime total (D2 point 4) and the per-key rollup plus the raw rows equal the rows
  written. From a pre-CF2 (0.93) state whose usage-error rows were already said under
  `handoff` and `agents`, a rotation and the next two reports say nothing again and print no
  negative count, whatever `_failure_kind` reads those rows as. With `said_total` above the
  lifetime total, the report says nothing new, prints the one clamp line and resets
  `said_total`. The legacy `rows` key equals the live file's rows. {#ac-8}
- **AC-9** `rmxd.log` rotates at its cap with one `.1`; an `rmx ingest` that streams progress
  across a rotation keeps streaming; a repeated skip is one line per change. {#ac-9}
- **AC-10** A launchd log over 4 MiB is rotated at the next start; the start's own line is in
  the fresh file. {#ac-10}
- **AC-11** 20 empty waits and one delivering wait write two rows (one with `count` 20); the
  hour's end and the host's stop each flush an open count; `rmx telemetry` counts 21 waits.
  {#ac-11}
- **AC-12** A `scan` row holds no prompt text; a `context` row keeps its body. {#ac-12}
- **AC-13** The rotate event: the closing append returns while a subscriber is held on a gate;
  subscribers run on the tick thread in registration order, each once per segment; a raising
  subscriber is said and counted and the next one runs; after a daemon restart between two
  subscribers only the missing one runs; a close's rollup and offer are in place before the
  next tick interval would have run (the tick interval set long in the test); each close
  writes one `summary` line, and a re-run after a restart writes none. {#ac-13}
- **AC-14** A ledger that never fills a segment: at day 0 + 61 the tick seals its rows older
  than 60 days into a segment, rolls it up and offers it, and keeps the newer rows live.
  {#ac-14}
- **AC-15** The SessionStart entry's cost: on a store with three offered segments, a 10 MiB
  `hook_failures` segment and a rollup of 1,000 rows, the median of 10 runs of the generated
  `rules fire --event SessionStart` command gains at most 300 B of stdout and 20 ms of wall
  time over the same store before 33.2; measured with CF2's check in place by whichever of the
  two merges second. {#ac-15}
- **AC-16** A row the bash wrapper writes unlocked into a segment after its close is counted:
  the next tick rolls the segment's new tail once, lifetime counts include the row, and an
  answer of D3 on that segment rolls the tail first. {#ac-16}
- **AC-17** The generated hook config holds the new `_counted` form; the dev tree's
  `.claude/settings.json` is regenerated in the same commit, and `test_repo_hooks_in_sync`
  and `rmx install-hooks --check` pass on it. {#ac-17}

**Shapes and knobs settled at RED (red-332 A1, 2026-12-08).** `rmx daemon status --json` carries
`retention[<class file name>]` = `{last_tick (null before any run), offered: {count, bytes},
subscriber_failures, last_close}`; tests read `last_tick`, `offered.count` and
`subscriber_failures` only. `rmx telemetry retention` names each offered segment's file on its
line. A rollup row's `key` is a JSON object with D4's field names (`hook_failures`: `kind`,
`hook`, `usage_error`). Knobs: `RMX_RETENTION_NOW` (epoch seconds) and
`RMX_BUS_WAIT_COUNT_WINDOW_S` (default 3600, one case at the default); the launchd cap needs
none. The daemon's start installs the retention registry with its three built-ins, and
re-registering a name replaces it. R6's rotation cases build the rotated state on disk, so a
reader of the live file only fails at HEAD. {#red-settled}

## RED tests {#red}

Through what users call: a real sandbox daemon with the tick knob and D2's knobs (status read by
`rmx daemon status --json`); `rmx` CLI calls for appends and for `rmx telemetry retention`; the
generated SessionStart and wrapper commands run by real bash; the hub's verb host over its
socket (`tests/test_hub_http.py`'s fixture). Each class's seed rows copy a real row's shape from
the dev logs (fields and value forms; no prompt text, lesson [[spec-lessons#t-real-input]]).
Locks are held by a real `jsonl_ledger.locked` in the test, never patched. {#red-lead}

| # | test [cases] | file | asserts | E at HEAD |
|---|---|---|---|---|
| R1 | `test_a_telemetry_class_closes_a_segment_when_it_fills` [daemon's verb-host append crosses the size (cli.log); query.log; recall-events; CLI append past the size (no close); hook_failures by the bash wrapper (tick); a first-run oversized file split] | new `tests/test_telemetry_retention.py` | AC-1 | `AssertionError: cli.log is 70 KiB over a 64 KiB segment and no segment was closed` |
| R2 | `test_a_segment_past_60_days_or_the_class_size_is_rolled_up_and_offered` [age; size; both; live file over size (not offered); an unreadable line] | `tests/test_telemetry_retention.py` | AC-2, AC-3 | `AssertionError: no retention run in daemon status after the tick` |
| R3 | `test_the_user_is_asked_before_a_segment_leaves` [SessionStart line once; second session silent; `--archive DIR`; `--delete` with yes; `--delete` answered no (kept); `--delete` with no terminal (kept, exit 1); destination with the same sha; with another sha (refused); live file and unoffered segment untouched; `rmx telemetry --since`, `--agent-usage`, `--zero-results` unchanged (pass)] | `tests/test_telemetry_retention.py` | AC-4 | `Error: No such command 'retention'.` |
| R4 | `test_an_interrupted_rotation_or_answer_counts_each_row_once` [half-split `.rotating`; rollup without offer; archived and not removed] | `tests/test_telemetry_retention.py` | AC-5 | `AssertionError: no retention run in daemon status after the tick` |
| R5 | `test_an_append_during_a_rotation_is_kept` [CLI row while the test holds the lock; wrapper row while the lock is held; `lockf` missing (unlocked, said); a cause holding `'`, `%` and `"` (bytes as today); a fresh store with no lock file; each Python writer's row bytes as at HEAD] | `tests/test_telemetry_retention.py` | AC-6 | `AssertionError: wrapper appended while the ledger lock was held` |
| R6 | `test_readers_see_the_same_rows_across_a_rotation` [`rmx telemetry`; `--agent-usage`; `rmx cli-log`; `delivered_in_session` across the segment edge; each of the five split states, built on disk by the test] | `tests/test_telemetry_retention.py` | AC-7 | the rotation cases pass at HEAD (no rotation exists), a guard for D5; the split-state cases fail: `AssertionError: 120 rows read twice during a split` |
| R7 | `test_the_failure_report_says_each_row_once_across_a_rotation` [said then archived; archived unsaid (said as a count); a pre-33.2 state file (`_said_rows` once, then `said_total`); a 0.93 state holding 112 usage-error rows (click's `Error: No such command` as `stderr`) already said under `handoff` and `agents`, then a close and a rollup of their segment, then two SessionStarts: nothing said again, no negative count, the rollup key carries `usage_error: true`; `said_total` above the class total: the one clamp line, nothing said, reset; the legacy `rows` equals the live file's rows] | `tests/test_hook_reports.py` | AC-8, through the generated SessionStart command | `AssertionError: no retention run in daemon status after the tick` |
| R8 | `test_rmxd_log_rotates_at_its_cap_and_tailers_follow` [cap 64 KiB; a streaming `rmx ingest`; two rotations keep one `.1`] | `tests/test_telemetry_retention.py` | AC-9 | `AssertionError: rmxd.log is 70 KiB over a 64 KiB cap, no rmxd.log.1` |
| R9 | `test_a_repeated_skip_is_logged_once_per_change` [learn-disabled, 5 ticks, same depth; depth changes; 20 unchanged GMD docs] | `tests/test_daemon_learn_guard.py`, `tests/test_ingest_progress.py` | AC-9 | `AssertionError: 5 learn-disabled lines for one state` |
| R10 | `test_a_launchd_log_is_capped_at_start` [daemon "already running" start; hub; session indexer] | `tests/test_telemetry_retention.py` | AC-10; the test opens the file `O_APPEND` as launchd does (the faked boundary: RED adds its `workflow/test_mock_registry.md` row with the test) | `AssertionError: daemon.stderr.log 5 MiB over a 4 MiB cap at start` |
| R11 | `test_an_empty_bus_wait_is_a_count_not_a_row` [20 empty + 1 delivering; window end; host stop; `rmx telemetry` counts 21 waits] | `tests/test_hub_http.py` | AC-11 | `AssertionError: 21 cli.log rows for 20 empty waits and one delivery` |
| R12 | `test_query_log_keeps_no_prompt_text` [scan row; context row keeps its body] | `tests/test_telemetry_outcomes.py` | AC-12 | `AssertionError: prompt text in query.log` |
| R13 | `test_the_rotate_event_runs_each_subscriber_once_off_the_request_thread` [gated subscriber, append returns; order; a raising subscriber; restart between two subscribers; tick interval set long; one `summary` line per close] | `tests/test_telemetry_retention.py`, an in-process `Daemon` (the `_make_daemon` shape of `tests/test_daemon_dense_ops.py`) with a test subscriber registered through `retention.on_rotate` | AC-13 | `AttributeError: module 'refmatrix' has no attribute 'retention'` |
| R14 | `test_a_ledger_that_never_fills_is_cut_by_age` [hook_failures rows 61 and 10 days old; a class with no row past 60 days (nothing sealed)] | `tests/test_telemetry_retention.py` | AC-14 | `AssertionError: no retention run in daemon status after the tick` |
| R15 | `test_the_session_start_entry_stays_within_its_cost` [the AC-15 store; with CF2's check once merged] | `tests/test_hook_wiring.py`, beside the SessionStart report tests | AC-15, through the generated command | `AssertionError: no offer line on a store with three offered segments` |
| R16 | `test_a_late_unlocked_row_in_a_closed_segment_is_counted` [a segment grown past its recorded size; an answer on such a segment] | `tests/test_telemetry_retention.py` | AC-16 | `AssertionError: no retention run in daemon status after the tick` |
| R17 | the existing `test_repo_hooks_in_sync` and `test_every_counted_producer_is_reported_at_session_start` | `tests/test_repo_hooks_in_sync.py`, `tests/test_hook_wiring.py` | AC-17 | (pass) at HEAD: guards; they fail if the render changes without the regenerated config or the sink text |

{#red-table}

**Mutants, each must fail the named test:** the tick deletes an offered segment → R2, R3; the
rollup after the offer → R4; a rolled segment rolled again → R4; the split without its recorded
sequence → R4 half-split case; the live file offered → R2; `--delete` without the prompt → R3
no case; the offer line said every session → R3 second-session case; a reader on the live file
only → R6; the wrapper without `lockf` → R5; the report keyed by row count → R7; the rotation
without reopening → R8's tail; the skip logged per tick → R9; the cap checked after the refusal
→ R10 "already running"; the count never flushed at stop → R11; subscribers run on the
appending thread → R13 gate case; a subscriber run again after a restart though recorded done →
R13 restart case; a CLI append closing a segment → R1 CLI case; the age cut keeping old rows
live → R14; closes left to the tick only → R13's long-interval case; a count row read as one
call → R11's `rmx telemetry` case; an archive that removes before its sha check → R3
other-sha case; `rmx telemetry` turned into a group without `invoke_without_command` → R3's
unchanged-options case; a reader that skips both `.rotating` and its segments, or reads both →
R6's split-state cases; the wrapper re-quoting its `printf` through `sh -c` → R5's quote case;
the writers serialized by `append` (sorted, re-escaped) → R5's bytes case; the rollup keyed
on `_failure_kind` or without `usage_error` → R7's 0.93 case (its key assertion); "new" as a
per-kind lifetime minus said → R7's 0.93 case; the position kept and reset to 0 on a shorter
live file → R7's said-then-archived case; no clamp (`said_total` left above the total) → R7's
clamp case; the legacy `rows` written as the lifetime total → R7's legacy case; a grown segment never re-rolled → R16; the render
changed without the regenerated `.claude/settings.json` → R17. {#mutants}

## Files {#files}

`jsonl_ledger.py` (`append_line(path, line, *, rotate_at=None)`, `AppendResult.closed`, the
close, the split and its order, `class_files` and the split rule, the limits, the rollup and its
supplements, lifetime counts), a new `retention.py` (the rotate event's registry, queue
and dispatch record, `rotate_at`, the built-in subscribers `rollup`, `limits`, `summary`),
`telemetry.py` (the three writers, the readers through `class_files`, rollup keys, count rows
in `_aggregate_cli_rows`, `summarize_context` and `agent_usage_report`, the lifetime line,
`scan` bodies, the `retention` command's core), `cli/daemon_cmds.py` (`rmx telemetry` as a
group, its `retention` subcommand, `rmx cli-log` and `rmx log` through `class_files`),
`cli/admin_cmds.py` (`rules fire --event SessionStart`'s offer line), the generated CLI-tree
docs, `daemon.py` (`telemetry_retention` on the tick, the tick's wait on the event queue,
`retention` in status, `_log`'s cap, the skip lines, the launchd cap), `hub.py` and
`session_ingest.py` (the launchd cap at start), `verbs_host.py` (the empty-wait count),
`hooks.py` (`_counted`'s failure-path `lockf` group, D1's exact form), the dev tree's
`.claude/settings.json` (regenerated by `rmx install-hooks --apply` in the same commit as the
render change), `hook_reports.py` (`record` through `append_line`), `instructions.py`
(`failure_report`: `said_total`, `lifetime`, the clamp and its line, the removed-segment count,
the legacy keys over the live file; `failure_kind` and `USAGE_ERROR_RE` are CF2's, and 33.2
adds them only if the lead orders it first, [[#d6-cf2]]), `use_observations.py`,
`modctl.py`, `cli/ingest_cmds.py`, `ui/server.py` (reopen on rotation), `docs/SYSTEM.md`
(retention, the offer, the answer), the `release-deploy` skill's `#checklist-deploy` (a fleet
`rmx install-hooks --apply` after the deploy, since every consumer's `--check` fails on the new
`_counted` form until then). Tests above. {#files-body}

## Specs this changes {#specs-changed}

24.2 R9 (one row per verb call): amended for `rmx_bus_wait`'s empty waits. I1.b2 `#d6`: the
helper gains `append_line`, rotation and a rollup; its `append` and its three ledgers are
unchanged. The generated hook config changes with `_counted`'s form: the dev tree's
`.claude/settings.json` is regenerated in the same commit (`test_repo_hooks_in_sync`), and each
consumer project's `rmx install-hooks --check` fails until the deploy's fleet `--apply`.
I1.b3's counted-failure wrapper and bsd-0900 M2's `_said_rows` (D6 replaces its position with
`said_total` and reads the old state through it once; the "file was cut" reset to 0 goes);
`test_hook_wiring.py::test_every_counted_producer_is_reported_at_session_start` finds
producers by their `>> '<root>/hook_failures.jsonl'` sink text (`hooks.py:865`), which the
`lockf` form must keep matching. CF1 `#specs-changed` named this task for
`hook_reports.record`. Plan-33's 60-day row cut (L450) is replaced by L537's rotation and
offer. In flight in 0.94.0 on the same files: CF2 (`instructions.failure_report`,
`_failure_kind`, `FAILURE_KINDS`, `capability_said`, the SessionStart entry, `hooks.py`'s
`CheckReport` and its R8 parse of `_counted`'s body). The failure-row schema is shared and
stated in both specs ([[#d6-cf2]], CF2 D4b `#failure-schema`, agreed 2026-12-07); CF2 merges
first and 33.2's GREEN follows it, so 33.2's GREEN also waits for 26.5 (L548). 6b's G6 (telemetry writers, bug-545: telemetry only under a resolved store)
and G5/G22 (`daemon.py`); bug-609 left 6b's G24a by L535. Re-read
against master at the merge ([[spec-lessons#i-stale-by-another-task]]). {#specs-changed-body}

## Risks {#risks}

- SA-1: R1 and R2 run the real daemon tick and the real verb host; the seed rows copy the dev
  logs' row shapes.
- SA-2: every test goes through `rmx`, the generated SessionStart or wrapper command, the hub's
  socket or a real daemon; R13's in-process daemon uses the registry's public API, not a patch.
- SA-3: every writer of the four classes is in D1 and every reader in D5 (`rg -n
  "CLI_LOG_NAME|LOG_NAME|EVENTS_NAME|HOOK_FAILURES_REL|cli.log"` at HEAD; GREEN lists any it
  adds); every writer of `rmxd.log` is the daemon's `_log` (else D7's position count
  undercounts); GREEN names which classes the daemon itself appends to (the verb host's rows,
  the verbs it runs): a class it does not append to is closed only by the tick's D2 point 2 (b).
- SA-4: a close is a rename under a lock the append already holds; the tick holds a class's
  lock for a rename, or for the age cut's rewrite of a file under 10 MiB that is rarely
  written; every subscriber, and the first run's split of the dev store's 156 MiB
  `recall-events.jsonl`, runs on the tick thread, never on a request thread, a hook or a
  ledger lock.
- SA-5: a store with no running daemon is not rotated and its status says `never`.
- SA-6: each limit has a real state in R2 (an aged segment, an oversized class).
- SA-7: a failed rotation, a missed lock, a failed archive check, a raising subscriber and an
  offer the user has not answered are each said and counted.
- SA-8: handed off with owners: `sync.log`, `helix.log`, `hub.log` to 33.7 (Q291, the lead's
  deferral row); the bus push, compression and the hook-cost watch to their own tasks, the
  `global:queues` summary to 17.2 (L540); facts.log's segments to 33.4.
- SA-9: AC-2 counts rows per key before and after (the rollup's claim), and AC-11 counts waits
  as `rmx telemetry` reports them, not rows in a file.
- SA-10: each E line names the missing behaviour (no close, no run in status, no command, a
  row per wait); R6 passes at HEAD and is marked so.
- [[spec-lessons#i-decision-against-risks]]: D2's "offer, never delete" means a class can grow
  past 128 MiB when the user does not answer; that is the user's rule (L537: nothing deleted
  unasked), and AC-3 pins it, so no later change may read the limit as a delete trigger. D2b
  is at least once, which is safe only because every subscriber is idempotent per segment; a
  later subscriber (Q-h) must say how it is.

## Questions {#questions}

Q-a to Q-g answered by the user on 2026-12-07 (L537); Q-h on the same day (Q293 = a, L540).
{#q-lead}

- Q-a (Q286): the reap's trigger: **(a)** the daemon's tick; (b) on append. Answered (a);
  refined by the user's later input (rotation triggers the work): the daemon's own close of a
  full segment raises the event, the tick is the backstop, and no hook or CLI append does
  either (D2, D2b). {#q-a}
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
- Q-h: which subscribers the rotate event ([[#d2b-event]]) carries beyond `rollup` and
  `limits`. One recommendation per candidate. Answered (a), each candidate as recommended:
  `summary` in 33.2 (D2b, AC-13). {#q-h}

| candidate | what it does on a close | rec |
|---|---|---|
| `summary` | one `rmxd.log` line per closed segment from its rollup: rows, days, error rate, hook bytes per prompt | **in 33.2**: free given the rollup, and it makes each close visible |
| bus push of the offer | publishes the archive offer on the bus so the 6d wake shows it in a live session, beside the SessionStart line | **later**: every live session pays tokens for it; SessionStart and status reach the user already |
| 33.4's facts.log checkpoint | builds the checkpoint when a facts.log segment closes | **not a subscriber here**: facts.log is not one of these four classes; 33.4 registers facts.log as a ledger on the same registry, with its checkpoint as that ledger's subscriber, in 33.4's spec |
| curator spool report (33.3) | reports spool entries past 7 days | **no**: a telemetry close is an arbitrary time for it; 33.3 reports on `rmx curator status` and the tick |
| compress a closed segment | gzip a segment while it is kept (about 10 MiB to 1-2 MiB) | **later**: every D5 reader would read gzip; worth it only if the user keeps offered segments for long |
| hook cost watch | compares a closed `recall-events` segment's bytes per prompt with the previous one and flags a jump | **later**: needs a threshold of its own; the `summary` line shows the number meanwhile |
| maintenance summary to `global:queues` | sends the close and offer counts to 17.2's hub summary | **with 17.2**: that summary does not exist yet |

{#q-h-table}
