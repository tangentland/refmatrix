---
gmd: "0.1"
id: bsd-0940-bbaee0c6
title: "ch-bsd bsd-0940: 0.94.0's narrowed release pass (L622) over rmx--v0.93.2..bbaee0c6: GO, no BULLSHIT; 7 SKETCHY (bug-725..731), four texts to fix before the cut"
tags: [bsd, release, 0.94.0, retention, gmd, agent-limits]
metadata:
  node_type: bsd-report
  created: 2026-12-09
---

# ch-bsd bsd-0940: 0.94.0's release pass, narrowed {#root}

Written 2026-12-09T02:50-0800 by bsd-0940 (`ch-bsd`). Range `rmx--v0.93.2` (`c7977350`)
`..bbaee0c6`, first-parent merges, read on branch `bsd-0940` at `bbaee0c6` (master plus the
brief). Scope (L622): the merges with no ch-bsd pass or confirm of their own in `INDEX.md`.
Probes ran the clone's `src/` under `.venv-eval` on throwaway daemons and stores under short
`mkdtemp()` roots in `/tmp` with a throwaway `HOME` / `RMX_HOME`, and read-only queries on a
scratchpad copy of the dev store's `catalog.read.duckdb` (02:35). The only live reads were file
stats, the launch ledger and limits rows (read with `python3`, read-only) and one
`agent_limits.resolve` of this agent's own row. No lane run, no live store written, no `rmx`
write verb run. {#lead}

**Verdict: GO.** No BULLSHIT, no GATE. Seven SKETCHY findings become bug rows bug-725 to
bug-731. Four of them are, or carry, misleading documentation, which is fixed before the cut
(`bsd-pass` `#docs`): the brief skill's round-counting sentence (S6), the deploy step's
re-derive text in POP row 6b (S5), the verb host's empty-wait bound (S3) and the noise judge's
docstring (S4). Each can be fixed by its text, or by making the code true. {#verdict-lead}

rel: evidence-for -> [[task-33.2-telemetry-retention]]
rel: evidence-for -> [[impl-fix-667]]

## Scope and coverage {#scope}

| merge | what | depth |
|---|---|---|
| `47f8baf2` green-332 (33.2, its L559 pass folded in) | telemetry retention, daemon tick, `rmxd.log` cap, launchd caps, `daemon status --json`, `rmx telemetry retention`, `_start_http` `load_host` | probed: 3 throwaway daemons; R17 render compared; rollup timed on live-log slices |
| `32f5360e` fix-667 | prose wikilink node edge, the two-way noise judge | probed: throwaway store; the store copy queried for the deploy re-derive |
| `ac9dd357` fix-261 | `.refmatrix/.gitignore` | read |
| `cf5446f1` fix-541 | `_sync_paths` stamps touched paths | read |
| `33712501` G1, `feb9b823` G5, `0a31cacf` G23 | reingest / sync exits, helix drops, nudge transcript | read |
| `826215b4` chg-rounds, `850df5ac` L610 cut, `d8528c8b` G8 | `agent_limits` rounds and limits | read; `resolve()` run for this agent |
| `a75291fe` chg-lc (04ecf0ae; no pass in INDEX) | SubagentStop refusal, watch arming | read |
| `869c54ae` fix-cc, `be7abd88` chg-w1, `be363bf0` green-0940cf, `23c23e7f` chg-sw 699/701 (no pass in INDEX), `ffa97476` G9, `9b4bd769` / `d7abc65a` fix-719, `af738c29` / `f39797e8` chg-guards, `2db3faf3` chg-texts | commit checks, deny units, lane scripts, guard labels, process texts | diffstat and summary only: **not rated** (budget) |

The unrated row is said plainly: those merges got no read of their code here. {#scope-coverage}

**Orient.** Recall ("release pass telemetry retention daemon tick; GMD wikilink noise"): the
busy-is-not-absent and partial-bound impressions, `feedback_green_tests_are_not_a_working_command`;
nothing on retention or the noise judge. Registry by mechanism: bug-333 (hook_failures, closed by
33.2 here), bug-724 (vacuum), bug-677 (outside paths), bug-667; nothing on a brief path, a
`stop_hook_active` bound or the worker's stderr handle. OPEN rows in the range: i1b3-r1-S3 (closes,
[[#carried-over]]), 680-B1/B2 (open). {#orient}

## The builders' self-audit answers, re-run {#self-audit-check}

- green-332 SA-1 (a real daemon, a 64 KiB segment, 3,000 aged `cli.log` rows): reproduced. My
  probe: 556,890 bytes split at start into `cli.log.000001`..`000009`, all rolled and offered
  (age), `daemon status --json` names them, `rmx telemetry retention` lists 9, `rules fire
  --event SessionStart` prints the offer line once and nothing the second time, `rmx telemetry
  --agent-usage` prints `lifetime rows (rollup + raw): ... cli.log 3003`; the verb socket binds
  on a daemon the product spawned (`load_host`). AC-17: the clone's render for the dev tree and
  the committed `.claude/settings.json` hold the same 37 commands, 16 with the `lockf` group.
- green-332's first-run cost on the live store: `rmxd.log` 43.6 MiB (rotates on the first line
  after the deploy), `cli.log` 113 MiB and `recall-events.jsonl` 191 MiB (both split at the
  first start). The rollup's aggregation runs at 49 MiB/s (`cli.log` slice) and 134 MiB/s
  (`recall-events` slice): a few seconds on the tick thread, not a concern.
- fix-667 SA-1 (the re-derive on a copy): it ran the GMD leg in-process at `761d9b05`, not the
  deploy's command ([[#s5]]). The copy shows 0 hand-set noise flags the judge would revert (no
  noise concept is both wikilink-cited and linked by another producer), so the disclosed
  "a re-judge reverts a hand `rmx noise`" costs nothing on this store today.

## Findings {#findings}

### SKETCHY S1: a `rmxd.log` rotation closes the private model worker's stderr handle; its next spawn raises {#s1}

**Site:** `bbaee0c6:src/refmatrix/daemon.py:1126` (`Daemon._model_client`) "client = new_model_client(role, log=self._log, stderr=self.log_fh)"; `bbaee0c6:src/refmatrix/daemon.py:1063` (`Daemon._log`) "os.replace(path, path.with_name(path.name + \".1\"))". Introduced by eb7a87fc (green-332: `_log` now closes the handle it handed out at 05a8ce31).
**What:** 33.2 D7 closes `self.log_fh` and opens a new one at 32 MiB. A private `WorkerClient` (the
fallback when the hub's shared worker is unusable) keeps the old file object and passes it to
`subprocess.Popen` on every spawn.
**Evidence:** `WorkerClient("embed").set_stderr(fh); fh.close(); c._ensure()` raises
`ValueError: I/O operation on closed file` (probe). The ValueError is not a `WorkerError`, and the
client is cached for the daemon's life. A live worker's own stderr keeps writing the renamed
`rmxd.log.1`, and after a second rotation an unlinked inode.
**Consequence:** in a daemon on the private worker, once `rmxd.log` has rotated (the dev store's
is 43.6 MiB today, so at the deploy) and the worker dies (crash, jetsam, `RMX_WORKER_IDLE_S`),
every embed and rerank fails until a restart; worker tracebacks after a second rotation are lost.
**Fix:** hand the worker a way to the current handle (a getter, or `set_stderr` on the live
clients at each rotation), with a test that rotates the log and respawns the worker.
**Recorded mechanism:** NO. **Owner:** green-332 (33.2's area). **Row:** bug-725.

### SKETCHY S2: `rmx daemon status --json` reads a busy daemon as `running: false` {#s2}

**Site:** `bbaee0c6:src/refmatrix/cli/daemon_cmds.py:590` (`daemon_status`) "\"running\": bool(pid and daemon_mod.ping(root)),". Introduced by eb7a87fc.
**Evidence:** a throwaway daemon, SIGSTOPped: `--json` says `"running": false, "pid": 13549` (2.2 s);
the text form of the same command says `busy pid=13549 ... (alive, not answering yet — startup or
a long write)`; after SIGCONT, `running: true`.
**Consequence:** the new JSON surface (its help names `running`) contradicts the text form for a
busy daemon; no production reader uses it yet.
**Fix:** `discovery.daemon_status(root, retries=0)` and a `state: up|busy|absent` field (or
`running` true for busy), with the SIGSTOP case as its test.
**Recorded mechanism:** INDEPENDENT RECURRENCE of `2026-09-14-PATTERN-busy-is-not-absent`
(a bypass of its classifier, `discovery.daemon_status`): MEH raised one level. **Owner:** green-332.
**Row:** bug-726.

### SKETCHY S3: an ended session's empty-wait count is held until the host stops; the "one window" bound is false {#s3}

**Site:** `bbaee0c6:src/refmatrix/verbs_host.py:812` (`Handler._row`) "stale = w is not None and now_m - w[\"t0\"] >= _wait_window_s()"; `bbaee0c6:src/refmatrix/verbs_host.py:793` (`Handler.flush_wait_counts`) "\"\"\"The host's stop: every open count is written (a hard kill loses at most one". Introduced by eb7a87fc.
**What:** the window check reads only the waiting session's own entry, so a session that stops
waiting is never checked again; its count is written only at the host's stop.
**Consequence:** a hard kill of the hub or a daemon (SIGKILL, jetsam) loses every ended session's
empty-wait count since the host started, not one window's; `rmx telemetry` undercounts bug-609's
waits. The docstring and spec D9 state the one-window bound.
**Fix:** on each wait, flush every entry past its window (not only the caller's), or scope the
text to what holds. Text before the cut.
**Recorded mechanism:** NO. **Owner:** green-332. **Row:** bug-727.

### SKETCHY S4: the noise judge runs only in a GMD ingest, and counts non-GMD NULL-weight `mentions` as wikilinks {#s4}

**Site:** `bbaee0c6:src/refmatrix/ingest_gmd.py:1880` (`judge_bare_anchor_noise`) "f\"  AND NOT (lt.name = 'mentions' AND el.weight IS NULL)) \""; `bbaee0c6:src/refmatrix/ingest_gmd.py:2696` (`ingest_gmd_paths`) "_m, _u = judge_bare_anchor_noise(store, bare_anchor_cids, touched_cids)". Introduced by 761d9b05.
**What:** (a) the only callers that set or clear `noise` are this judge and `rmx noise|unnoise`
(census: `set_entity_flag(..., "noise", ...)` has no other caller), and the judge sees only the
concepts its own GMD ingest touched; (b) its "other producer" test treats every NULL-weight
`mentions` as a wikilink, but `ingest.py:2198` (SQL body refs), `ingest.py:2380-2430` (pseudo type
refs) and `daemon.py:5611` (a learned grep hit) also write NULL-weight `mentions`.
**Evidence:** throwaway store: `[[b#zork-fn]]` → concept `zork_fn` noise 1; a later `rmx ingest .`
re-derives nothing in the unchanged docs (`0 node(s)`), so nothing re-judges it.
**Consequence:** a concept marked while wikilink-only stays hidden from scan-prompt
(`search.py:410` `noise = 0`), the primer and default `neighbors` after code starts defining or
calling it, until a GMD doc citing it is re-ingested; a SQL- or pseudo-referenced name that is
also an anchor is marked though another producer links it. The docstring says "one that gains
another producer's link is unmarked", which holds only for links a GMD ingest writes.
**Fix:** re-judge a marked concept when any producer links it (or at `link_denotes` / the
derive's end over all marked concepts), and exclude the non-GMD NULL-weight producers by linkage
evidence, not weight; until then scope the docstring. Text before the cut.
**Recorded mechanism:** NO. **Owner:** fix-667's area owner (ingest_gmd). **Row:** bug-728.

### SKETCHY S5: the deploy's re-derive command skips vacuum's precondition, and its time is the GMD leg's {#s5}

**Site:** `bbaee0c6:src/refmatrix/cli/__init__.py:1383` (`reingest`) "r = _store(write=True).clear_tracked_stamps()"; POP row 6b (`workflow/pop/queue/6b.md:14`) "the deploy re-derives GMD with `rmx reingest --force --no-sessions`, ~22 min"; [[impl-fix-667#rederive]]. Introduced: the deploy step, 32f5360e's summary and the 6b row.
**What:** `Store.clear_tracked_stamps` says "Run `vacuum` FIRST if paths may have disappeared from
disk: vacuum derives its missing-file worklist from these same rows, so clearing them first would
orphan the entities of deleted files"; `reingest --force` clears the project and memory partitions'
rows and runs no vacuum, and vacuum is broken (bug-724). The "~22 min" is fix-667's in-process GMD
leg at `761d9b05` (1,293 s); the command also re-derives every code and markdown file (stamps
cleared), then embeds and runs pagerank.
**Evidence:** on the snapshot copy, 96 of 3,751 tracked paths are missing on disk, all under
`/Volumes/littlebig/refmatrix-*` clones (bug-677's outside paths); after the clear they leave
vacuum's worklist for good.
**Consequence:** the deploy leaves 96 files' stale clone entities that no vacuum can find (still
removable by `rmx forget --like`), and holds the live daemon's writer longer than planned.
**Is it safe on a live store copy?** Yes: a copy is a throwaway, with `HOME` a scratch dir and
`REFMATRIX_ROOT` set for that one process. It was never run as a command (the builder ran its GMD
leg in-process), and I did not run it (budget). On the live store it is safe from loss (nothing is
purged; the judge reverts 0 hand flags on this store) apart from the 96 orphans.
**Fix (text, before the cut):** the deploy step names the 96 and runs `rmx forget --like
'/Volumes/littlebig/%'` (with the backup) before it, or accepts them; it says the command's time
is unmeasured, or measures it on the copy.
**Recorded mechanism:** NO. **Owner:** the lead (the deploy step), with fix-667. **Row:** bug-729.

### SKETCHY S6: the limits hook reads a relative brief from the dev tree, not the clone where amendments are committed {#s6}

**Site:** `bbaee0c6:src/refmatrix/agent_limits.py:346` (`brief_path_of`) "return p if p.is_absolute() else Path(root).parent / p"; `.claude/skills/brief/SKILL.md:88` and `src/refmatrix/templates/skills/brief/SKILL.md:87` "The limits hook counts the same entries". Introduced by 7f9abad1 (green-1m); made load-bearing by 826215b4 (chg-rounds, L612) and L610's amendment-in-the-clone rule.
**Evidence:** the launch ledger holds 11 rows with a relative brief and a clone, every dispatch
since fix-541 among them (fix-541, fix-261, fix-667, green-332's second launch, bsd-0940);
`agent_limits.resolve(<dev store>, "absd-0940-a82dee8bf67b314e")` reads
`/Users/tholley/claude_tools/refmatrix/workflow/agents/bsd-0940.md`, not the clone's copy (the
launch row names the clone).
**Consequence:** for that dispatch form the L612 round cap never counts a clone amendment (its 5th
round deny cannot fire), and a `- **Raise` committed to the clone does not lift a limit: the agent
stays denied after the raise until the lead copies it to master. No stop row shows it yet (0 stops
for the four relative-brief agents read).
**Fix:** resolve a relative brief against the launch row's `clone` when it names one, with a
test on a clone amendment and a clone raise; and the brief skill's sentence then holds. Text
before the cut either way.
**Recorded mechanism:** NO. **Owner:** chg-lc (`agent_limits`). **Row:** bug-730.

### SKETCHY S7: the SubagentStop refusal has no bound {#s7}

**Site:** `bbaee0c6:src/refmatrix/cli/state_cmds.py:777` (`handoff_agent`) "reason, problems = agent_ledger.stop_check(d)"; `src/refmatrix/agent_ledger.py` (`stop_check`). Introduced by 2eb6b3b2 (chg-lc, L580 (1)).
**What:** the stop is refused while `stop_check` judges a background run running; nothing reads
the envelope's `stop_hook_active` or counts the refusals.
**Consequence:** a run whose end reaches neither the agent's transcript, the envelope's
`background_tasks` nor the parent transcript's queue (a parent whose transcript changed) refuses
every stop; past the agent's limits every tool but SendMessage is denied and the stop is still
refused, until the lead ends it. Not probed: no real SubagentStop envelope was captured; reading
only. Goes live at 0.94.0's deploy (the live hook is 0.93.1).
**Fix:** after N refusals for the same run set (or with `stop_hook_active` and no new transcript
line), allow the stop with a counted problem naming the run.
**Recorded mechanism:** NO. **Owner:** chg-lc. **Row:** bug-731.

### MEH {#meh}

- M1 (G5, `helix.py:70` `drops`): the per-kind drop counts are read only by the test; the
  once-per-path stderr line is the only trace a user sees.
- M2 (33.2, `retention.py:634` `_age_cut`): the cut replaces the live file's inode (`os.replace`), unlike a
  close, so a bash row appended unlocked after a >2 s lock wait during the cut lands in the old
  inode and is lost, uncounted (D2 point 7 covers closed segments only).
- M3 (fix-261, `store.py:74` `ensure_store_gitignore`): an `os.write` failure after the `O_EXCL` create
  leaves an empty `.gitignore`, read as `differs` and said on every later start, never repaired.

## Carried over {#carried-over}

- **i1b3-r1-S3** (bug-333, hook_failures outside the ledger helper): **closes, `fixed 47f8baf2`**
  (on master): `hook_reports.record` appends through `retention.append` under the ledger lock,
  `_counted` under `lockf` on the same lock file, the report keys on `said_total` (R5, R7; m09,
  m10, m27-m30 killed), and the class rotates and is offered past 60 days or 128 MiB (L537: never
  deleted unasked).
- **680-B1, 680-B2**: open; `d7b17d95` is not on master (it merges in the deploy step).
- **i1g-early-B1, i1g-early-G1**: open; 36.5's GREEN has not merged.
- t02-r1-S4, 294a-r1-s-2, h1b-r1-S3, h1b-r1-S4, 311r6-c-S1, m3-S1, m3-S2, 0890-r1-S1, 0890-r1-S4,
  0890-c-C1: not touched by the scoped merges; open as recorded.

## For the lead to persist {#for-the-lead-to-persist}

No BULLSHIT, GATE or handed-off SKETCHY: no new `OPEN.md` record. The seven SKETCHY are rows
bug-725 to bug-731 in `workflow/bug_registry.md` `#new` (written here). i1b3-r1-S3's record takes
`outcome: upheld`, `evidence: fixed 47f8baf2`, `closed: 2026-12-09`. bug-732 to bug-736 are unused.

## Verdict {#verdict}

10 findings (0 BULLSHIT, 0 GATE, 7 SKETCHY, 3 MEH). **GO**, once S3's, S4's, S5's and S6's texts
are fixed or made true.

rel: contradicts -> [[bsd-pattern-busy-is-not-absent]]
