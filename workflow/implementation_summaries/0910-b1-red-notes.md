---
gmd: "0.1"
id: 0910-b1-red-notes
title: "0910-B1 RED notes: the tests and the E line each fails on at base"
tags: [red, ch-bsd, daemon, mirror, read-path]
metadata:
  node_type: summary
  kind: red
  created: 2026-12-03
---

# 0910-B1 RED notes {#root}

rel: implements -> [[agent-brief-red-0910b1]]
rel: evidence-for -> [[bsd-0910-fb4ae5f9#b1]]
rel: related-to -> [[bsd-pattern-long-read-under-the-mirror-lock]]

Branch `red-0910b1`, base `3002f6ef` (master). No `src/` code. Files: `tests/test_verb_host_http.py`
(one test), `tests/http_unix_support.py` (the fixture verb `rmx_fx_mirror_probe`),
`tests/test_read_path_partition_and_budget.py` (census over `INPROC_OPS`, a census test, a table
row, a private-run case), one row in `workflow/test_mock_registry.md`. {#summary}

## Orient {#orient}

- Memory recall on the mirror lock and long reads: nothing.
- The PATTERN `bsd-pattern-long-read-under-the-mirror-lock`: its class fix is a census of daemon
  read ops plus a non-blocking `acquire_use()` probe; 0910-B1 is a recurrence the census could not
  see (it walked `daemon.OPS` only).
- Registry: no row for this mechanism beyond the pattern's three sightings.
{#orient-body}

## Runs {#runs}

Two commits, so the census test is seen failing for its own reason:

- `a255a2d3` (all tests, census walk still `OPS`-only): log `red-0910b1-step1`, 4 failed, 6 passed.
- `2ccb5acb` (census walks `INPROC_OPS`): log `red-0910b1-step2`, 2 failed, 8 passed. The two that
  fail are the two that need the `src/` fix.

## Tests {#tests}

| node id | E line at base (`a255a2d3`; the last two also at `2ccb5acb`) |
|---|---|
| `tests/test_verb_host_http.py::test_an_in_host_snapshot_read_leaves_the_mirror_lock_free` | `AssertionError: an in-host snapshot_read held the mirror's use-lock while its fn ran: {'mirror_ready': True, 'in_host_read_second_reader_got_it': False, 'control_mirror_read_second_reader_got_it': False}` |
| `tests/test_read_path_partition_and_budget.py::test_a_long_read_op_holds_no_mirror_lock[snapshot_read]` | `AssertionError: ('snapshot_read', [False])` |
| `tests/test_read_path_partition_and_budget.py::test_the_read_census_walks_the_in_process_ops` | `assert 'snapshot_read' in ['context', 'describe', ...]` (step 1 only; green at step 2: the census gap is a test gap) |
| `tests/test_read_path_partition_and_budget.py::test_every_read_op_is_timed_on_the_live_catalog` | `AssertionError: the table names an op the census no longer finds` (step 1 only; green at step 2) |

The host test runs through a real daemon child, the real HTTP socket and `Daemon.dispatch`; the
second reader's try is made inside the read, so it needs no sleep, and a control read in the same
verb proves the probe sees a held lock. {#tests-body}

## Open items {#open}

- GREEN fix: `_op_snapshot_read` passes `private=True` (the table row says `"private"`).
- The in-host verb partition in the host test is the daemon's own (`d.store._partition_name`).
