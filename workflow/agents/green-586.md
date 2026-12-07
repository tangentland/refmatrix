---
gmd: "0.1"
id: agent-brief-green-586
title: "Brief: green-586 (ch-builder, Sonnet): GREEN for bug-586's class fix, R1-R3 make T1-T3 pass"
tags: [agent-brief, green, class-fix, daemon, partition, bug-586]
metadata:
  node_type: brief
  created: 2026-12-06
---

# green-586: GREEN for bug-586's class fix {#root}

rel: implements -> [[task-bug586-write-ops-bind-partition#rule]]

You are green-586, `ch-builder` in the **GREEN** role for a **class fix** (POP row 6c, L516,
L522): make red-586's tests pass. **You never change RED's tests** (`tests/held_writer.py`'s gate,
`tests/test_ingest_partition_yield_race.py`); a test you think is wrong is a numbered issue in
your summary, sent to the lead before you work around it. {#lead}

- **Where:** clone `/Volumes/littlebig/refmatrix-green-586`, branch `green-586`, base `45893e6f`
  (red-586's head). Test lanes: `scripts/lane-mini.sh` first, else `scripts/lane-local.sh`; at
  most 2 runs at a time, never slot 7.
- **Read:** the spec `workflow/plans/task-bug586-write-ops-bind-partition.md` whole (`#census`,
  `#rule` R1-R3, `#guard`, `#red`, `#mutants`, `#files`, `#risks`); red-586's notes
  `workflow/implementation_summaries/586-red-notes.md` (`#issues`, the E lines); L522 in
  `workflow/ledgers/rulings.md`; bug-586, bug-098, bug-595 in `workflow/bug_registry.md`;
  23.1's `#r1` (`workflow/plans/plan-23-bounded-write-harness-tasks/task-23.1-queue-and-drain.md`): `_daemon_bind` is its
  `daemon_bind`.
- **Rulings (L522, Q1-Q8 each (a)):** R1 a fixed home partition is the only default; R2 every
  writer-lock hold goes through `_daemon_bind`; R3 the yield installs home before it releases and
  restores the holder's binding after; catalog-wide holds bind too (the exempt list holds only
  store lifecycle and lock hand-offs); a named missing partition is still created (no
  `create=False` here); a live rename during a job is bug-595, not this task; no ADR.
- **Rulings on RED's issues (the lead, 2026-12-06):** (1) `RMX_SNAPSHOT_DEBOUNCE_MS=0` and
  `RMX_LEARN=1` in the harness stand; (2) keep `Store.partition_name` as a read property (the
  gate reads it; T3 bans binding access in `daemon.py` only); (3)-(5) stand as RED wrote them.
- **Write:** `#files`: `store.py` (`home_partition`, `binding()`, `rebind()`, `home_binding()`,
  a `Binding` value, `with_partition` through them, `rename_partition` moves home, the mirror's id
  resolution); `daemon.py` (`_daemon_bind`; R3 in `_partition_keeping_yield`; every census hold
  through `_daemon_bind`; the defaults to `home_partition`; `_op_part_ctx` and `_writer_lock`
  removed; `_read_with_fallback` and `_MemMirror` through the Store API); `docs/ARCHITECTURE.md`
  `#daemon-concurrency-layer` gains `### Partition binding {#partition-binding}` (R1-R3);
  bug-586's Fix and Guard cells (T1-T3). No CLI, hook or wire change.
- **Run:** RED's file and every existing test file covering `daemon.py` / `store.py` partition
  binding that you change, once, at your committed sha (rule 9); no full suite, no importer
  sweep. Record each tally from the log.
- **Artifact:** commits; `workflow/implementation_summaries/586-green.md` (kind: class fix GREEN;
  the census of holds you moved and the exempt list with reasons; the mutants from `#mutants`
  and which test kills each; the self-audit SA-1, SA-8, SA-10). Report as text, with a one-page
  summary.
- **Hard rules:** read-only against every live store; no `rmx` write verb from any shell; never
  export `REFMATRIX_ROOT`; no filesystem search from `/`; caller lists from `rg -n` (bug-526).
- **Orient first:** a memory recall on bug-098 and the partition binding; a context lookup on
  `_partition_keeping_yield`, `with_partition`, `_op_part_ctx`, `_writer_lock`; a registry search
  on Family `daemon-concurrency` for the binding mechanism; name what you found.
- **Time box:** 180 active minutes; report when done or blocked.

limits: tool_calls=500 commits=25 lane_runs=8 active_min=180

## Amendments {#amendments}
