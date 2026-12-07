---
gmd: "0.1"
id: green-0930r
title: "green-0930r GREEN summary: writer swaps refused during a cooperative ingest (0930-B2, bug-598); MB's false 'killed by' corrected"
tags: [implementation-summary, green, ch-bsd-finding, daemon, daemon-concurrency, bug-598]
metadata:
  node_type: implementation-summary
  kind: "feature GREEN"
  status: green-complete
  created: 2026-12-06
---

# green-0930r GREEN summary {#root}

rel: implements -> [[agent-brief-green-0930r]]
rel: implements -> [[bsd-0930-c4e2b034#b2]]
rel: implements -> [[bsd-0930-c4e2b034#s2]]
rel: implements -> [[bsd-0930-c4e2b034#m1]]
rel: depends-on -> [[0930-red-notes#tests-b2]]
rel: related-to -> [[bug_registry]]

Branch `green-0930r`, base `04054340` (red-0930's `e28ede97` with master `8e786ed1`). Commits
`65d1bdcd` (the fix, the guard, the corrections) and `7ce5bdc7` (the bare-Daemon fixture). No
test RED wrote was changed. {#summary}

## Orient {#orient}

- Memory recall (bug-586, the yield, the replica merge): `project_bug098_writer_partition_race`
  ("sweep every way the shared binding can change"), `project_replica_merge_shipped` (the merge
  closes the writer and reopens it), `project_session_0710` (rotation dropped; the writer is
  pinned). Nothing on a merge during an ingest.
- Context: `daemon.py` `_partition_keeping_yield`, `_daemon_bind`, `_register_ingest_job`,
  `_op_ingest_path`, `_op_ingest_path_start`, `_run_ingest_gmd_body`, `_op_replica_merge`,
  `_reopen_writer`, `_op_ann_search`; `cli/catalog_cmds.py` `replica merge`; `tests/held_writer.py`'s
  yield gate. Callers by `rg -n` (bug-526).
- Registry: bug-598 (this row), bug-586 (recurring, `daemon-concurrency`: T1-T3 and the yield
  gate), bug-098 (the binding moved under in-flight writes), bug-124 (merge copies no derived
  tables; not touched). {#orient-body}

## What changed {#changes}

- `daemon.py`: `_writer_swap_refusal(d, op)` returns the refusal line while an ingest job runs or
  a cooperative ingest is in flight, naming each (`ingest job <id> is running; retry when it
  ends (`rmx ingest-status <id>`)`). `_op_replica_merge` asks it on both paths (real and dry
  run) before the swap gate and the writer lock (A1 (5): never queued behind a parked job),
  answering `{enabled: true, ok: false, refused: true, error}`, and again first thing inside
  its hold, for an ingest registered between the two.
- `daemon.py`: `_cooperative_ingest(d, label, what)` marks a cooperative ingest in flight
  (`Daemon._coop_ingests`, under `_ingest_jobs_lock`) around every hold that yields through
  `_partition_keeping_yield`: `_run_ingest_gmd_body` (label: its job id) and `_op_ingest_path`
  (label: the detached job id passed by `_op_ingest_path_start`, else its log tag).
- `daemon.py`: the yield no longer rebinds a swapped writer
  (`dataclasses.replace(held, vectors=None)` is gone, with the import); a writer that is not
  the Store the yield released raises `RuntimeError`, so a swap that bypassed the refusal stops
  the ingest loudly instead of writing through a closed Store.
- `cli/catalog_cmds.py`: `rmx replica merge` exits 1 with the refusal line itself (not
  `merge failed: ...`).
- Claims: `daemon.py`'s R3 docstring and the `_op_ann_search` comment say why "while
  `_store_lock` is free the writer is bound to home" now holds; `docs/ARCHITECTURE.md`
  `#partition-binding-r3` likewise; `586-green.md` `#mutants` and the spec's `#mutants` say MB
  is equivalent under R3 (L525) with the reason; T3's `_op_ann_search` exempt reason
  (bsd-0930 `#s3`) now says it passes `args.partition` as given. T1's docstring was already
  corrected by red-0930 and reads true; left as is.
- `workflow/bug_registry.md` bug-598: the fix, the Guard; status stays `open` until the merge
  (the `fixed-is-reachable` commit check: a fix is recorded on master).

{#changes-body}

### Beyond RED's census {#beyond-census}

RED's census lists the ops that replace the writer (only `replica_merge`). The other side of
the mechanism is who yields the lock while holding a Store: RED's tests and the brief name the
registered ingest job. The synchronous `ingest_path` op also yields through
`_partition_keeping_yield` and registers no job: `rmx ingest` and `tldr-warm` reach it with the
daemon up (`cli/__init__.py` `DaemonWriter.ingest_path`, a 24 h RPC). A refusal keyed on
`_ingest_jobs` alone would let a merge swap the writer under it, the same #s2 / #m1 state. So
the in-flight marker is `_cooperative_ingest`, entered by every yield user, and the refusal
reads both it and the running jobs. {#beyond-census-body}

## Census of sites {#census}

- Writer swaps (`rg -n '_install_writer_store|_reopen_writer|_force_close_store|\.store\s*='`
  over `src/`): `_op_replica_merge` (via `_reopen_writer_after_merge` and
  `_repair_missing_slot_locked`) is the only `OPS` handler; the rest run at startup or on a bare
  in-process Daemon (RED's census holds). The guard derives this from the AST.
- Yield users (`rg -n '_partition_keeping_yield\('`): `_op_ingest_path`, `_run_ingest_gmd_body`.
  Both run inside `_cooperative_ingest`.
- Bare-Daemon fixtures reaching the changed functions: `tests/test_ingest_partition_yield_race.py`
  `_daemon` (gains `_coop_ingests`; it mirrors `__init__`'s fields, not a test RED wrote);
  `tests/test_ingest_concurrency.py`'s bare daemons reach only the job registry and status ops.

The class check: `test_every_writer_swap_is_refused_during_a_cooperative_ingest` (`census`,
`planted-swap`, `planted-yield`) fails an `OPS` handler that reaches a swap (directly or through
a helper) without `_writer_swap_refusal`, and a yield builder outside `_cooperative_ingest`.
{#census-body}

## Tests {#tests}

Log `workflow/review-output/green-0930r-7ce5bdc7.log` (`scripts/lane-local.sh`, slot rmxtest4;
the mini was unreachable, `DID NOT RUN`): `tests/test_ingest_partition_yield_race.py`,
`tests/test_replica_merge.py`, `tests/test_replica_merge_recovery.py`,
`tests/test_ingest_concurrency.py`, `tests/test_rule_docs_in_graph.py`: **381 passed in
455.95s**. RED's B2 tests are in it: `test_a_writer_swap_is_refused_while_an_ingest_job_runs`
`[replica_merge]`, `[replica_merge-dry-run]`, `[rmx replica merge]`, `[no-job]`, 4 passed; and
the guard's 3 cases passed.

The first run, `green-0930r-65d1bdcd.log` (`65d1bdcd`, the three brief files): 1 failed, 62
passed. `test_two_cooperative_ingests_never_write_into_each_others_partition`: `E
AssertionError: [AttributeError("'Daemon' object has no attribute '_coop_ingests'"), ...]`:
the file's bare `object.__new__(Daemon)` fixture lacked the new field; `7ce5bdc7` adds it.

GMD gate: `./scripts/lint-gmd.sh` (with `RMX_DEV_PYTHON` set to the dev venv): 1793 files, 0
errors, 0 warnings. {#tests-body}

## Self-audit {#self-audit}

```
SA-1 real:     tests/test_ingest_partition_yield_race.py::test_a_writer_swap_is_refused_while_an_ingest_job_runs[rmx replica merge]
               runs `rmx replica merge --yes` as a subprocess against a real daemon on a mkdtemp
               root while a session ingest is parked at its yield: exit != 0, the job id in the
               output, the writer Store id unchanged across every yield, then the merge runs once
               the job is done (green-0930r-7ce5bdc7.log, 381 passed). No hand run outside the
               lane: a daemon on this machine's account would register with the user's hub.
SA-10 power:   RED's B2 cases failed at e187b13e (0930-red-notes #tests-b2), e.g. [replica_merge]:
               E AssertionError: replica_merge was not refused while ingest job 49a82ef484ab ran:
               {'ok': True, 'result': {'a_counts': ...
               The guard's census case has no red run (GREEN's own check); its planted cases show
               it fires: planted-swap names `_op_planted_swap` (swap through a helper, no refusal)
               and not `_op_planted_refusing`; planted-yield names `_op_planted_ingest`.
SA-8 handoff:  none deferred. bug-598 flips to `fixed <sha>` at the merge (lead).
```

## Open {#open}

- bug-598's status is `open` on the branch; the lead records `fixed <merge sha>` on master.
- The refusal reads in-flight state; an ingest that starts while a merge holds the lock waits on
  the lock and resolves the new writer afterwards, so it needs no refusal of its own.
- No mutant was run against the guard beyond its planted cases.

{#open-body}
