---
gmd: "0.1"
id: impl-fix-g5
title: "fix-g5: fix group G5, a failed read-store close and helix's dropped STM reads are said (bug-538, bug-603)"
tags: [implementation-summary, bug-fix, daemon, helix, stm, silent-failure]
metadata:
  node_type: implementation-summary
  status: complete
  kind: bug fix
  created: 2026-12-08
---

# fix-g5: bug-538 and bug-603, silent failures on memory read paths {#root}

rel: implements -> [[agent-brief-fix-634#amendments]]
rel: implements -> [[bug_registry#bug-538]]
rel: implements -> [[bug_registry#bug-603]]

`kind: bug fix` for both rows (one agent, no red run, L413-L415). Agent `fix-634` (ch-builder),
clone `/Volumes/littlebig/refmatrix-fix-634`, branch `fix-g5` from master `cf6e072e`. {#lead}

## Orient {#orient}

- **Memory search** (`rmx-master memory search`, the daemon busy, replica leg): "swallowed close
  error snapshot read store" and "helix stale annotation STM ring read error": no matches.
- **Registry, family `silent-failure`:** bug-538 and bug-603 (these), bug-333 (hook_failures
  ledger, not this mechanism), bug-527 (scheduler). bug-601 (the per-writer temp name
  `build_index` already uses) is the row whose census found bug-603.
- **Context:** `_read_with_fallback`'s close; `Daemon._open_read_store`'s close wrapper (it
  calls `Store.close`, which swallowed its own two steps, so the `except: pass` at the caller
  could almost never fire: the real silence was one level down); helix's callers in
  `context.py` (three more `except Exception` around it).

{#orient-body}

## The change {#changes}

- **bug-538.** `Store.close` keeps its best-effort contract (never raises) and records each
  failed step in `close_errors`. `daemon._close_read_store(d, rs)` is the one close of a read
  Store: it closes, reads `close_errors` (or the exception), and says a failure as one rmxd.log
  line ("read store close failed (<file>): flush_fragments: ...") and one count in
  `d._read_close_failures`, which the `stats` op reports as `read_close_failures` beside
  `expired_reads`. `_read_with_fallback` and the adjacency warm (`_warm_adjacency`, the
  other `_open_read_store` caller) close through it.
- **bug-603.** `helix.note_drop(kind, path, exc, n=)` counts each drop by kind (`helix.drops()`)
  and says the first per (kind, path) per process on stderr (`# rmx helix: ...`), so stdout
  (the injected context) stays the answer and a per-prompt hook prints one line per broken
  file. Each site:
  - `build_index`'s ring read: an unreadable ring is said and NOT stamped (it was stamped
    before the read, so its touches vanished until its mtime next moved), and a build with
    one is not memoized; unparseable lines and events with no readable `ts` are counted per
    ring.
  - the index read (rebuilt from the rings, nothing lost, said) and the index write (said; the
    next process re-parses).
  - `snapshot_at`'s ring read (`{}`, no annotation, said) and its unparseable lines.
  - both `helix.log` appends (`flush`, `annotate`).
  - `_current_session`'s lookup (no session excluded, said).
  - `context.py`'s three helix call sites (`build_context`, the neighbor annotation,
    `_helix_flush`) say a raised failure through `_helix_failed` instead of `pass`.

{#changes-body}

## Census {#census}

Every `except ...: pass` / uncounted `continue` in daemon.py's read helpers and in helix.py:

| site | on a memory path | now |
|---|---|---|
| `daemon._read_with_fallback` close | yes (every in-host verb read) | `_close_read_store` (bug-538) |
| `Store.close` flush / connection close | yes (the read stores) | recorded in `close_errors` |
| `Daemon._warm_adjacency` close | graph read | `_close_read_store` |
| `_MemMirror.refresh` / `.close` `old.close()` | no: the mirror Store's `close` is patched to a no-op, so the `except` cannot fire | listed |
| `_store_health` store_bytes `stat` | no: a footprint estimate (a WAL rotated between glob and stat) | listed |
| `_store_health` db_file / active_slot | no: a monitor surface; absent keys read as healthy | listed |
| helix ring read, lines, index read/write, `snapshot_at`, `helix.log`, `_current_session` | yes (STM, L221) | `note_drop` (bug-603) |
| helix `_stopwords`, `_candidates` | no: code imports; a fallback still matches | a comment says why |
| helix `_window_s`, `_parse_ts` | env parse / a bad `ts` (counted where it drops an event) | listed |

`tests/test_read_path_partition_and_budget.py::test_every_read_store_opener_closes_through_the_helper_that_says_a_failure`
holds the bug-538 class: a daemon function that calls `_open_read_store` and not
`_close_read_store` is named (a planted opener calling `rs.close()` is). {#census-body}

## Tests {#tests}

- `tests/test_helix.py::test_an_unreadable_ring_is_said_and_read_again_once_readable`: through
  `rmx context zone_class` (CliRunner, the sandbox store, the in-process read), the stale
  touch's ring at mode 000: no `[helix]` note, stderr names the ring, `drops()` counts 1; made
  readable (same mtime, the index from that run on disk), the next `rmx context` carries the
  note. At the base the ring was stamped and the second call had no note.
- `tests/test_helix.py::test_an_unwritable_helix_log_is_said`: `helix.log` a directory; the
  note returns and the append failure is said and counted.
- `tests/test_read_path_partition_and_budget.py::test_a_failed_read_store_close_is_logged_and_counted_in_stats`:
  the `snapshot_read` op on a real daemon shell with a verb `fn` that leaves a fragment write
  on the read-only snapshot Store: the answer stands, one rmxd.log line names
  `flush_fragments`, and the `stats` op's `read_close_failures` goes 0 to 1.
- the class guard above.

Runs: [[#run]].

{#tests-body}

## Run {#run}

- `fix-g5` (mini rmxtest2, sha `a4ace0b0`, `LANE_GUARDS=1`, the two files plus the repo
  guards): 2 failed, 973 passed, 1 xfailed in 989.70 s.
  - `tests/test_helix.py::test_an_unreadable_ring_is_said_and_read_again_once_readable`:
    "E AssertionError: {'ring unreadable, its touches are not indexed': 2} / assert 2 == 1".
    The test was wrong, not the code: one `rmx context` builds the index twice (the anchor,
    then `_annotate_neighbors`), and an unmemoized failed build is counted each time. The test
    now asserts one stderr line and a count of at least 1 (`da87e1e5`).
  - `tests/test_deferrals_clean.py::test_no_stale_phase_language_in_src`: "E AssertionError:
    stale phase language in src/: ... src/refmatrix/handoff.py:1982: 'not yet'": bug-701, red on
    master (handoff.py is not in this change).
- `fix-g5-helix` (mini rmxtest1, sha `da87e1e5`, the fix surface: `tests/test_helix.py`,
  `LANE_GUARDS=0`): 19 passed in 1.65 s.

A duplicate run: the first start waited on busy slots, and stopping its local script left its
remote half running; it finished as the run above, and a second start at the same sha was
stopped on the mini (`rmxtest1`) before it ran.

{#run-body}

## Self-audit {#self-audit}

```
SA-1 real:     scratchpad g5probe.py (dev code, throwaway HOME and store): `rmx context zone_class`
               readable -> [helix] in stdout; ring chmod 000 -> no note, stderr
               "# rmx helix: ring unreadable, its touches are not indexed .../stm/ancient.jsonl:
               PermissionError: [Errno 13] Permission denied"; readable again -> [helix] in stdout
SA-10 power:   N/A: a bug fix has no red run (L413-L415); the class guard's plant is named
SA-8 handoff:  none; the listed census rows are not memory paths (reasons in the table)
```

{#self-audit-body}
