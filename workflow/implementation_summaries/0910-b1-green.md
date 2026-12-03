---
gmd: "0.1"
id: 0910-b1-green
title: "0910-B1 GREEN summary: the in-host snapshot_read runs private, off the mirror lock"
tags: [implementation-summary, green, ch-bsd, daemon, mirror, read-path]
metadata:
  node_type: implementation-summary
  kind: "major finding GREEN"
  status: green-complete
  created: 2026-12-03
---

# 0910-B1 GREEN summary {#root}

rel: implements -> [[agent-brief-green-0910b1]]
rel: implements -> [[bsd-0910-fb4ae5f9#b1]]
rel: depends-on -> [[0910-b1-red-notes]]
rel: related-to -> [[bsd-pattern-long-read-under-the-mirror-lock]]

- **kind:** major finding GREEN (L467).
- **Branch:** `green-0910b1`; base `ac54deea` (RED `1bc6b2b4` + master `eb8b7258`); fix commit
  `6cf3ce92`. RED's tests are unchanged:
  `git diff --quiet 1bc6b2b4 HEAD -- tests/test_verb_host_http.py
  tests/test_read_path_partition_and_budget.py tests/http_unix_support.py` exits 0. {#lead}

## Orient {#orient}

- Memory recall ("mirror use-lock private snapshot read long read"): nothing.
- Context on `_read_with_fallback`: its callers in `daemon.py`; `context`, `graph_recall`,
  `query`, the brief and the memory graph already pass `private=True`.
- Registry: the mechanism is the PATTERN `bsd-pattern-long-read-under-the-mirror-lock` (three
  sightings); 0910-B1 is its recurrence in `INPROC_OPS`, which the census did not walk. {#orient-body}

## The change {#change}

`src/refmatrix/daemon.py` `_op_snapshot_read`: `_read_with_fallback(d, args.get("partition"),
fn, private=True)`, and its docstring now says the read takes its own snapshot Store, then the
writer under the lock, never the mirror, and why (0910-B1, L467). No other `src/` line. {#change-body}

## Census {#census}

- `INPROC_OPS` holds one op, `snapshot_read`; it is now private.
- `verbs.snapshot_read` (`src/refmatrix/verbs.py:590`) has two paths: in the host it dispatches
  `snapshot_read` (fixed here); outside the host it already opens `catalog.read.duckdb`
  read-only per call and closes it, so it never touched the mirror.
- Every `OPS` read is covered by RED's census over `{**OPS, **INPROC_OPS}` and its timed table,
  so a new in-process op that reads the mirror fails the census. {#census-body}

## Tests {#tests}

Lane `scripts/lane-local.sh`, slot rmxtest4, sha `6cf3ce92`, files
`tests/test_verb_host_http.py tests/test_read_path_partition_and_budget.py`: log
`workflow/review-output/green-0910b1-run1.log`, verdict line `85 passed in 57.01s`, 0 failed,
0 skipped. {#tests-body}

## The cost of a private read {#timing}

A private read opens and closes its own snapshot Store per call. Measured on an APFS clone of
the dev tree's `catalog.read.duckdb` (2,160,340,992 bytes) under a `mkdtemp()` root in
`/private/tmp/claude-501`, opened read-only; the live file was never opened. Each call is
`Store(read_only=True)`, `_connect()`, the partition check `_read_with_fallback` runs, and
`close()`, as on the private path. Log `workflow/review-output/green-0910b1-timing.log`:

| measure | ms |
|---|---|
| first (cold) | 7.9 |
| median of 20 | 6.7 |
| p90 of 20 | 7.6 |
| min / max | 6.1 / 7.9 |

So each in-host verb read now pays about 7 ms before its `fn` runs, and no longer blocks the
daemon's other mirror reads. {#timing-body}

## Self-audit {#self-audit}

- SA-1 real: `tests/test_verb_host_http.py::test_an_in_host_snapshot_read_leaves_the_mirror_lock_free`
  runs the real path (a real daemon child, its HTTP socket, `Daemon.dispatch`, the fixture verb
  `rmx_fx_mirror_probe`) on a lane user's throwaway store and passes at `6cf3ce92`
  (`green-0910b1-run1.log`). A dev daemon was not started on this workstation: it would meet the
  live hub's version handshake. The open/close path the fix adds was run on a copy of real data
  (`#timing`). {#sa-1}
- SA-10 power: RED's notes `[[0910-b1-red-notes#tests]]`: at `a255a2d3`
  `test_an_in_host_snapshot_read_leaves_the_mirror_lock_free` failed with
  `AssertionError: an in-host snapshot_read held the mirror's use-lock while its fn ran: {...
  'in_host_read_second_reader_got_it': False ...}` and
  `test_a_long_read_op_holds_no_mirror_lock[snapshot_read]` with
  `AssertionError: ('snapshot_read', [False])`; both also at `2ccb5acb`. GREEN wrote no test. {#sa-10}
- SA-8 handoff: none deferred. One observation for the lead, not changed here (outside the brief):
  `_read_with_fallback` closes the private read store under `except Exception: pass`, a swallowed
  close failure on a read path that serves memory reads; it predates this change and has no
  registry row. {#sa-8}
