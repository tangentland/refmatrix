---
gmd: "0.1"
id: green-332
title: "green-332 GREEN summary: task 33.2 telemetry retention (D1-D10)"
tags: [implementation-summary, green, 0.94.0, plan-33, retention, telemetry, jsonl-ledger]
metadata:
  node_type: summary
  kind: feature
  created: 2026-12-08
---

# green-332 GREEN summary {#root}

rel: implements -> [[agent-brief-green-332]]
rel: evidence-for -> [[task-33.2-telemetry-retention#red]]
rel: evidence-for -> [[task-33.2-telemetry-retention#mutants]]
rel: depends-on -> [[red-332]]

kind: feature

Branch `green-332`. Master `9c4e1e4e` merged first (`f45abc1f`; the one conflict, two additive
row sets in `workflow/test_mock_registry.md`, kept both). The fixed-is-reachable commit check
tripped on that merge: it read the registry rows master brought in as newly fixed on a branch.
That is bug-469 (fixed on master `a3f9edca`, live at 0.94.0's deploy), and the commit is left as it is (the lead). The code head is `c1abda03`; `a12711cd`
adds the parity guard's seed; red-332's two test corrections are merged at `044dbf11`, the
sha of the run of record. No RED test was
changed. I added one test of my own for the CF2 rollback that no RED case covers. {#lead}

## Orient {#orient}

- Recall (`--k 5`, telemetry ledgers rotation retention): nothing on 33.2's mechanism; nearest
  `project_memory_recall_cascade_fixes`, `project_bulk_forget_shipped` (unrelated mechanisms).
- Registry: bug-333 (`hook_failures.jsonl` outside `jsonl_ledger`, keyed by row count: this
  task's D1 and D6 fix it); `budget-latency` bug-609 (D9's row), bug-719/720 (lanes, not
  this code); `silent-failure` bug-119 (a bad facts.log line dropped uncounted: not these
  ledgers), bug-684 (`append_sync_log` swallows `OSError`: sync.log is 33.7's, Q291).
- Context: the spec's D1-D10 sites, each re-read at `f45abc1f` (CF2's `failure_report`,
  `failure_kind`, `USAGE_ERROR_RE`, `capability_said` in place).

## Per acceptance criterion {#per-ac}

| AC | change | test (RED's unless marked) |
|---|---|---|
| AC-1 | `jsonl_ledger.append_line` (one `O_APPEND` write under the lock; `rotate_at` closes by a rename, `AppendResult.closed`); `retention.append` (the writers' entry; `rotate_at` only in the root's daemon, `retention.install`); the tick's `(b)` close, `(c)` split (`begin_splits` renames before the socket binds, `_split` on the tick thread) | R1 (6 cases) |
| AC-2, AC-3 | `retention.apply_limits` (age by the newest rolled day, size oldest first, live never), `roll_segment` first, offers in `telemetry-retention.json`, nothing removed | R2 (5) |
| AC-4 | `rmx telemetry` a group (`invoke_without_command`); `telemetry retention` (`--archive`, `--delete`, `--yes`, `--class`); `retention.offer_line` in `rules fire --event SessionStart`; parity CLI-only set | R3 (8) |
| AC-5 | the split's order and rerun (`.seq` first number, temp + rename, `.rotating` then `.seq` removed); rollup coverage by byte range (never rolled twice); the archive rerun (same sha counts as archived) | R4 (3; [[#spec-issues]] for `rolled-not-offered`) |
| AC-6 | `_counted`'s `lockf -s -t 2 9` group (D1's exact form); the Python writers' bytes unchanged | R5 (6) |
| AC-7 | `jsonl_ledger.class_files` (the split rule), `read_class_bytes`, `tail_class_bytes`; every D5 reader through them | R6 (9) |
| AC-8 | `failure_report`: `said_total`, the newest rows by class order (raw while on disk, removed segments as rollup counts), `lifetime`, the clamp and its line, legacy keys over the live file | R7 (6; [[#spec-issues]] for `usage-error-0.93`), the `cut` case, **mine**: `test_hook_reports.py::test_a_rollback_across_cf2_and_the_roll_forward_say_nothing_again` |
| AC-9 | `Daemon._log` cap (handle position, `rmxd.log.1`); the learn skip line once per depth; the GMD ingest's skip summary line; both tailers reopen on a new inode | R8, R9 (2) |
| AC-10 | `retention.cap_launchd_logs` (only a file that IS fd 1 or 2), first thing in `serve_foreground`, `Hub.run`, `session ingest`; again on the daemon's full tick and the hub's watchdog tick | R10 (3) |
| AC-11 | the verb host counts empty `rmx_bus_wait` waits per session (`_row`), flushed on delivery, window (`RMX_BUS_WAIT_COUNT_WINDOW_S`) and stop (`HttpServer.on_stop`); `retention.row_count` in `_aggregate_cli_rows` and `summarize_context` | R11 (3) |
| AC-12 | `log_query`: a `scan` row's body null with `body_sha256`, `body_len` | R12 (2) |
| AC-13 | `retention.on_rotate`, the queue and wake; dispatch on `rmxd-factslog`; done records per (segment, subscriber); built-ins `rollup`, `limits`, `summary` | R13 (3) |
| AC-14 | `retention._age_cut` (leading rows past 60 days sealed, the rest live) | R14 (2) |
| AC-15 | SessionStart reads `telemetry-retention.json` and the `hook_failures` class through the rollup (raw only past its coverage); `hook_failures` is rolled first in a full run | R15 |
| AC-16 | supplements (`_supplements`, `roll_segment` from the covered byte); the answer rolls first | R16 (2) |
| AC-17 | `.claude/settings.json` regenerated with the clone's `hooks.render_managed` + `_strip_rmx_hooks` (install's sequence) for the dev tree's root: 16 entries changed, each only by the `lockf` group (checked by script: 37 commands, 16 changed, 0 other differences) | R17 (`test_every_counted_producer_is_reported_at_session_start` run; `test_repo_hooks_in_sync` skips outside the dev tree: the lead's merge gate) |

D4's lifetime line (`rmx telemetry`, `--agent-usage`: `lifetime rows (rollup + raw)` and the
window-before-raw line) has no RED case; it is run for real in SA-1. {#per-ac-body}

## Decisions beyond the spec {#decisions}

- **The first run's split begins before the socket binds** (accepted by the lead as D2's
  first run's split; covered by R1 `first-run-split`) (`retention.begin_splits` in
  `_start_factslog_compact_tick`): `rmx daemon start`'s launcher appends its own `cli.log` row
  as soon as the socket answers, before the first tick; a split on the tick alone carried it
  into the segments (R1 `first-run-split`, `g332-a-eb7a87fc`: 229,729 bytes for 229,458). The
  rename is O(1) under the lock; the split itself stays on the tick thread (SA-4).
- **A bare `Daemon(root).serve_forever()` loads the verb host** (accepted by the lead: a
  daemon binds its verb socket whoever started it; covered by R13, all three cases; the daemon
  change makes this a shared-code merge, ch-bsd's review, L559) (`_start_http` uses
  `httpsock.load_host()`, the hub's rule since 24.3 R1): R13 runs a bare daemon and the CLI
  entry was the only importer of `verbs_host`.
- **`hook_failures.jsonl` first in a full run**, so SessionStart's lifetime count reads the
  rollup, not a 10 MiB segment raw (AC-15).
- **A wake runs only what raised it** (a close's queued events; at the daemon's start, the
  split begun before the socket bound); the catch-up of not-yet-done segments (D2 point 2 (e))
  stays on the interval tick. A catch-up at the start wake wrote `telemetry-retention.json`
  before the `hook_failures` segment was rolled, and R15 (which waits for that file) measured
  a raw 10 MiB read: `the SessionStart entry gained 183.4 ms (cap 20 ms)`,
  `g332-final-c-c4961212`; fixed in `36e4dcb3`.
- **The repo guards my diff touched** (a guarded run on `c4961212`, `g332-final-a-c4961212`,
  stale by then): `telemetry retention` is in `INTERNAL_CLI`, not `LEGACY_UNPAIRED`, which only
  shrinks (the spec said "the verb parity test's CLI-only set"; the guard names the right
  one); the recall event log's file name is spelled only in `telemetry.py` (task 21.1 AC-9):
  `retention` imports the ledgers' names from their writers, and `--class` is checked in the
  command; no "not yet" phrasing in `src/` (`test_deferrals_clean`). Fixed in `c1abda03`.
- **A malformed segment-size knob** is said once in `rmxd.log` and closes nothing; it never
  fails the append it rides on.
- **The release-deploy skill is unchanged:** `#checklist-deploy` step 6 already runs the fleet
  `rmx install-hooks --apply` the new `_counted` form needs.

## Census (SA-3) {#census}

- **Classes the daemon appends to:** `cli.log` (the verb host's `mod` rows, `log_mod_verb`),
  `query.log` (verbs run in the daemon, `log_query`), `recall-events.jsonl` (the daemon's
  `rmx_memory get` emits `used` from the verb host: R1 `events-daemon` passes, so RED's
  premise holds). `hook_failures.jsonl` has no daemon writer (bash `_counted`,
  `hook_reports.record` in CLI processes): the tick's `(b)` closes it.
- **Writers** (`CLI_LOG_NAME|LOG_NAME|EVENTS_NAME|HOOK_FAILURES_REL|cli.log` over `src/`):
  `_append_cli_row`, `log_cli_intent`, `log_query`, `emit_recall_events`, `log_wait_count`
  (new), `hook_reports.record`, `hooks._counted`: all through `retention.append` or the `lockf`
  group. No other writer.
- **Readers:** `read_log`, `read_cli_log`, `read_query_log` (missed by my first pass, fixed in
  `ec0067ad`), `_read_jsonl_counted` (so `agent_usage_report`), `delivered_in_session`,
  `hook_failures_view`, `use_observations.report`, `modctl._tail_text`, `rmx log`
  (`_read_log_tail`, `tail -F`), `failure_report`, `hook_reports._recent_keys`. `rmxd.log`'s
  writer is `_log` only (its two tailers reopen).

## Spec issues {#spec-issues}

spec issues: two RED cases conflicted with the spec on a real daemon. I asked the lead (L562)
and left them unedited; the lead ruled (a) on both, and red-332 corrected each (merged at
`044dbf11`, both pass in `g332-final-a-044dbf11` / `g332-final-b-044dbf11`):

- R7 `usage-error-0.93`: red-332 `22a15e41`, the case's segment `8 * T.KIB`. Its E line at
  RED's base: `AssertionError: no retention run in daemon status after the tick
  (hook_failures.jsonl, 12s): Usage: rmx daemon status [OPTIONS]` (`red-332-e-22a15e41`).
- R4 `rolled-not-offered`: red-332 `f78b7389`, the case on `hook_failures.jsonl` (no
  live-clock row in the segment; assertions unchanged). Its E line at RED's base:
  `AssertionError: no retention run in daemon status after the tick (hook_failures.jsonl,
  12s): Usage: rmx daemon status [OPTIONS]` (`red-332-f-f78b7389`). D2's "newest row's day"
  stands (the lead).

What I reported, for the record:

- `test_hook_reports.py::test_the_failure_report_says_each_row_once_across_a_rotation[usage-error-0.93]`:
  its 112 rows are 15,780 bytes, under the case's 16 KiB segment, and 1 day old, so no close
  happens (`the closed hook_failures.jsonl segment was not rolled up: []`, `g332-b-eb7a87fc`).
- `test_telemetry_retention.py::test_an_interrupted_rotation_or_answer_counts_each_row_once[rolled-not-offered]`:
  the launcher's today-dated `cli.log` row lands in the closed segment before the first tick,
  so its newest row is today and D2 point 3 keeps it young (`the rolled segment past 60 days
  was not offered`, `g332-c-85762112`); a close at start would break R1 `cli-append`.

## Runs {#runs}

| log | sha | files | tally |
|---|---|---|---|
| `green-332-d6gap-ca53a7aa` | `ca53a7aa` (my test alone) | the D6 gap test | 1 failed (seen failing) |
| `g332-b-eb7a87fc` | `eb7a87fc` | `test_hook_reports.py`; RED's nodes in `test_hook_wiring.py`, `test_hub_http.py`, `test_telemetry_outcomes.py`; `test_daemon_learn_guard.py`, `test_ingest_progress.py` | 33 passed, 1 failed (`usage-error-0.93`) |
| `g332-a-eb7a87fc` | `eb7a87fc` | `test_telemetry_retention.py` | 43 passed, 5 failed |
| `g332-c-85762112` | `85762112` | R1, R4, R13 (the fix surface) | 11 passed, 1 failed (`rolled-not-offered`) |
| `g332-final-b-c4961212` | `c4961212` | `test_telemetry_retention.py` | 48 passed, 1 failed (`rolled-not-offered`) |
| `g332-final-c-c4961212` | `c4961212` | `test_hook_wiring.py`, `test_hub_http.py` | 158 passed, 1 failed (R15, 183.4 ms: the start wake's catch-up; fixed `36e4dcb3`) |
| `g332-final-a-c4961212` | `c4961212` (stale: finished after `36e4dcb3`) | shard a + 145 repo guards | 1027 passed, 1 xfailed, 6 failed: `usage-error-0.93` and 5 guards (fixed `c1abda03`) |
| `g332-final-b-36e4dcb3` / `-c-36e4dcb3` | `36e4dcb3` | shards b, c | 48 passed + `rolled-not-offered`; 159 passed |
| **`g332-final-a-c1abda03`** | `c1abda03` | `test_hook_reports.py`, `test_daemon_learn_guard.py`, `test_ingest_progress.py`, `test_telemetry_outcomes.py` + 145 repo guards (by the diff) | 1031 passed, 1 xfailed, 2 failed: `usage-error-0.93`; `test_verb_parity.py::test_internal_cli_is_exactly_the_seeded_set_and_quotes_the_decision` (the seed, fixed `a12711cd`) |
| **`g332-final-b-c1abda03`** | `c1abda03` | `test_telemetry_retention.py` | 48 passed, 1 failed (`rolled-not-offered`) |
| **`g332-final-c-c1abda03`** | `c1abda03` | `test_hook_wiring.py`, `test_hub_http.py` | 159 passed |
| `g332-final-d-a12711cd` | `a12711cd` | `test_verb_parity.py` + 144 repo guards (by the diff) | 979 passed, 1 xfailed |
| **`g332-final-a-044dbf11`** (run of record) | `044dbf11` (red-332's fixes merged) | `test_hook_reports.py`, `test_daemon_learn_guard.py`, `test_ingest_progress.py`, `test_telemetry_outcomes.py` + 145 repo guards (by the diff) | 1033 passed, 1 xfailed |
| **`g332-final-b-044dbf11`** (run of record) | `044dbf11` | `test_telemetry_retention.py` | 49 passed |
| **`g332-final-c-044dbf11`** (run of record) | `044dbf11` | `test_hook_wiring.py`, `test_hub_http.py` | 159 passed |

{#runs-body}

## Mutation table {#mutants}

Each mutant is a scratch commit made with git plumbing (refs `g332-mut-<id>`, the working tree
untouched), run on its killing test's file, one log per mutant `g332-mut-<id>-<sha>`. 29 ran on
`455294a0`. The three that survived there were rebuilt on `c4961212` and run again:
`c4961212` adds my AC-2 failure-path test (`5a7331f0`) and drops `_supplements` (`c4961212`, a
second path to what `apply_limits`' rollup-first already does, so m31's first form was
equivalent). The other 29 mutated lines are the same at `c4961212`. "Killed" names the first
failing tests beyond the two cases that already fail at the base ([[#spec-issues]]).

| id | file | mutation (the spec's `#mutants`) | named killer | result | log |
|---|---|---|---|---|---|
| m01 | `retention.py` | the tick deletes an offered segment | R2, R3 | killed: R2 [age], [size], ..., R3 | `g332-mut-m01-072d6561` |
| m02 | `retention.py` | the rollup after the offer (limits rolls nothing first) | R4 | killed by tests/test_telemetry_retention.py::test_a_segment_whose_rollup_cannot_be_written_is_not_offered E AssertionError: offered with no rollup row for them: ['cli.log.000001', 'cli.log.000002'] (rollup rows: 0) (at `c4961212`; it survived at `455294a0`, `g332-mut-m02-a9a67540`: the `rollup` subscriber runs first anyway) | `g332-mut-m02-0b15bd52` |
| m03 | `retention.py` | a rolled segment rolled again | R4 | killed: R2 [age], [size] (rows doubled in the rollup) | `g332-mut-m03-02d20c40` |
| m04 | `retention.py` | the split without its recorded sequence | R4 half-split | killed: R4 [half-split] | `g332-mut-m04-f636c1c7` |
| m05 | `retention.py` | the live file offered | R2 | killed: R2 [live-over-size] | `g332-mut-m05-dfb40351` |
| m06 | `cli/daemon_cmds.py` | `--delete` without the prompt | R3 no | killed: R3 [delete-no], [delete-no-terminal] | `g332-mut-m06-ef1f4d89` |
| m07 | `retention.py` | the offer line said every session | R3 second session | killed: R3 [session-start-once] | `g332-mut-m07-f21f3afd` |
| m08 | `jsonl_ledger.py` | a reader on the live file only | R6 | killed: R6 [cli-log], [telemetry], ... | `g332-mut-m08-9adad767` |
| m09 | `hooks.py` | the wrapper without `lockf` | R5 | killed: R5 [wrapper-lock-held], [lockf-missing] | `g332-mut-m09-17932c4a` |
| m10 | `instructions.py` | the report keyed by the row position (`_said_rows`) | R7 | killed: R7 [clamp], my D6 gap test | `g332-mut-m10-d7ff4175` |
| m11 | `cli/ingest_cmds.py` | the rotation without reopening | R8's tail | killed: R8 | `g332-mut-m11-507f999d` |
| m12 | `daemon.py` | the skip logged per tick | R9 | killed: R9 (learn guard) | `g332-mut-m12-da0bddf3` |
| m13 | `daemon.py` | the cap not checked at start (so after the refusal) | R10 "already running" | killed: R10 [daemon-already-running] | `g332-mut-m13-137342c9` |
| m14 | `verbs_host.py` | the count never flushed at stop | R11 | killed: R11 [window-end], [host-stop] | `g332-mut-m14-12401a88` |
| m15 | `retention.py` | subscribers run on the appending thread | R13 gate | killed: R13 [gate-order-raise], [restart], [long-interval] | `g332-mut-m15-c9299f6d` |
| m16 | `retention.py` | a subscriber run again after a restart though recorded done | R13 restart | killed: R13 [restart] | `g332-mut-m16-012d09d4` |
| m17 | `retention.py` | a CLI append closing a segment | R1 CLI case | killed: R1 [cli-append] | `g332-mut-m17-d2e6ed51` |
| m18 | `retention.py` | the age cut keeping old rows live | R14 | killed: R14 [old-and-new] | `g332-mut-m18-7cd99041` |
| m19 | `retention.py` | closes left to the tick only | R13 long-interval | killed: R1 [cli-daemon], [query-daemon], [events-daemon], R13 | `g332-mut-m19-5c22bac6` |
| m20 | `retention.py` | a count row read as one call | R11's `rmx telemetry` case | killed: R11 [empty-then-delivery] | `g332-mut-m20-f0a748e5` |
| m21 | `retention.py` | an archive that removes before its sha check | R3 other-sha | killed: R3 [dest-same-sha], [dest-other-sha], R4 [archived-not-removed] | `g332-mut-m21-6f311d8c` |
| m22 | `cli/daemon_cmds.py` | `rmx telemetry` a group without `invoke_without_command` | R3 options | killed: R3 [telemetry-options], R6 [telemetry], [agent-usage] | `g332-mut-m22-5d2417f8` |
| m23a | `jsonl_ledger.py` | a reader that skips both `.rotating` and its segments | R6 split | killed: R6 [split-rotating-alone], [split-seq-written], [split-some-segments] | `g332-mut-m23a-d5121e30` |
| m23b | `jsonl_ledger.py` | a reader that reads both | R6 split | killed: R6 [split-some-segments] | `g332-mut-m23b-a4e5967a` |
| m24 | `hooks.py` | the wrapper re-quoting its `printf` through `sh -c` | R5 quote | killed: R5 [quote-bytes] | `g332-mut-m24-82f845d8` |
| m25 | `telemetry.py` | the writers serialized sorted (`append`'s way) | R5 bytes | killed: R5 [python-writer-bytes] | `g332-mut-m25-9c9d5c0d` |
| m26 | `retention.py` | the rollup key without `usage_error` | R7 0.93 (key assertion) | killed by tests/test_hook_reports.py::test_the_failure_report_says_each_row_once_across_a_rotation[usage-error-0.93] E `AssertionError: the rollup key does not carry usage_error: true: [{'kind': 'handoff', 'hook': 'rules fire PreToolUse'}, {'kind': 'agents', 'hook': 'rules fire PreToolUse'}]` (at `044dbf11`; it survived before red-332's R7 fix, [[#m26]]) | `g332-mut-m26-28fef0a3` |
| m27 | `instructions.py` | "new" as a per-kind count minus said | R7 0.93 | killed: R7 [said-then-archived], [legacy-rows] | `g332-mut-m27-2c7d10c7` |
| m28 | `instructions.py` | the position reset to 0 on a shorter live file | R7 said-then-archived | killed: R7 [said-then-archived], [clamp] | `g332-mut-m28-5efbd2e6` |
| m29 | `instructions.py` | no clamp | R7 clamp | killed: R7 [clamp] | `g332-mut-m29-6f489a34` |
| m30 | `instructions.py` | the legacy `rows` written as the lifetime total | R7 legacy | killed: R7 [said-then-archived], [archived-unsaid], [legacy-rows] | `g332-mut-m30-565d1cd2` |
| m31 | `retention.py` | a grown segment never re-rolled (`roll_segment` rolls nothing past a covered start) | R16 | killed by tests/test_telemetry_retention.py::test_a_late_unlocked_row_in_a_closed_segment_is_counted[tick] E AssertionError: run 1: 499 rows rolled for 500 in the grown segment (the late row lost or rolled twice) (at `c4961212`; its first form, `_supplements` off, survived at `455294a0` as an equivalent: `g332-mut-m31-f19e811d`) | `g332-mut-m31-568b6a22` |

**m26 on the verify set** (`g332-mut-m26-verify-8863216b`, rebuilt on `c1abda03`, the seven
files): 2 failed, 260 passed; the two failures are the two cases that fail at the base. Its
named killer is R7 `usage-error-0.93`'s key assertion (`usage_error: true` in the rollup key),
which was never reached while that case could not close a segment. Rebuilt on `044dbf11`
(red-332's fix merged), it is killed by that assertion (`g332-mut-m26-28fef0a3`: 1 failed, 15
passed). All 32 mutants are killed. {#m26}

The spec's "render changed without the regenerated `.claude/settings.json` -> R17" is not run
here: `test_repo_hooks_in_sync` skips outside the dev tree (the lead's merge gate runs it).
{#mutants-body}

## Self-audit {#self-audit}

```
SA-1 real:     a throwaway store and HOME, the clone's code, a real daemon (knobs: 64 KiB
               segment, clock 2026-11-01), cli.log seeded with 3,000 rows of 2026-08-20..22:
               rmx daemon status --json -> running True, cli.log last_close cli.log.000006
               (size), offered {count 6, bytes 361890}; rmx telemetry retention -> 6
               segments listed, reason age; rmx telemetry --agent-usage -> "lifetime rows
               (rollup + raw): ... cli.log 3004 ..."; --archive -> "archived cli.log.000004
               -> .../arch/p/cli.log/cli.log.000004 (65461 bytes, sha256 b62f4a0bb810)" exit 0;
               rmxd.log: "telemetry split begun: cli.log renamed to cli.log.rotating", "telemetry
               split cli.log: 6 segment(s)", "telemetry offer cli.log.000001: ... reason age"
SA-10 power:   tests/test_telemetry_retention.py::test_a_segment_whose_rollup_cannot_be_written_is_not_offered
               passes at c1abda03 and fails on mutant m02 (limits rolls nothing first),
               g332-mut-m02-0b15bd52: E AssertionError: offered with no rollup row for them
               (its reason: an offer before the rollup)
               tests/test_hook_reports.py::test_a_rollback_across_cf2_and_the_roll_forward_say_nothing_again
               fails at ca53a7aa: E AssertionError: the roll-forward said rows again: "rmx
               handoff: 4 compaction hook failures since ... rmx hook reports: 3 reports ...
               rmx hooks: 6 hook command failures ..." (assert not [4, 3, 6, 4]); RED's tests'
               E lines at their sha are in [[red-332#tests]]
SA-8 handoff:  the two RED cases -> the lead (L562 questions 1 and 2), ruled (a), fixed by
               red-332 (22a15e41, f78b7389), merged at 044dbf11 and passing in the run of
               record; nothing deferred to a row
```
