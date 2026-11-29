---
gmd: "0.1"
id: 311-fold-red-notes
title: "31.1 fold RED notes (red-311, ruling L349): B1 and G1 of bsd-311 r1"
tags: [red, notes, plan-31, task-31.1, bsd-311, fold]
metadata:
  node_type: report
  created: 2026-11-29
---

# 31.1 fold RED notes {#root}

rel: depends-on -> [[311-red-notes]]

Branch `task-31.1-fold-red`, made from green-311's head `11ce527c`. The RED commit is `f61fe7a1`.
Tests only: both new tests extend `tests/test_gmd_frontmatter_refusal.py`, AC-4's family.
Nothing in `src/` changed on this branch. {#lead}

## Lane runs {#runs}

| log | sha | what | counts |
|---|---|---|---|
| `311-fold-red-r1.log` (mini) | `f61fe7a1` | B1 (2 params), G1, `test_suite_discipline`, `test_wallclock_census` | 2 failed (B1), 45 passed (G1 among them) |
| `311-fold-red-g1-mutant.log` (local) | `4a7fd77c` (scratch: bsd's mutant `3dc5065f`, `if refused and False:` in `cli.watch`) | G1 | 1 failed |

The mutant was applied as its own commit on the scratch branch `scratch-311-fold-g1`. The fold
branch was restored with `git checkout`: `cli.py` there still reads `if refused:`. Then
`__pycache__` was cleared. {#runs-body}

## E lines {#elines}

| test (full node id) | finding | E line | passes when |
|---|---|---|---|
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_a_file_rmx_ingest_refused_is_refused_again_by_every_sync_route[list-id]` | B1 | ``AssertionError: rmx sync -f (unchanged since the refused ingest): `rmx sync` exited 0 over a refused file`` (stdout `synced +0 ~0 -0 (touched=0)`) | every later sync refuses the file `rmx ingest` refused, the file unchanged |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_a_file_rmx_ingest_refused_is_refused_again_by_every_sync_route[list-title]` | B1 | the same | the same |
| `tests/test_gmd_frontmatter_refusal.py::test_ac4_rmx_watch_prints_each_refusal_and_keeps_watching` | G1 | passes at `11ce527c`; on the mutant: ``AssertionError: `rmx watch` printed 0 refusal line(s) naming …/proj/docs/a.md, wanted 1 (exit None):`` | the echo exists and the watcher stays up |

{#elines-table}

## What B1's test asserts, in order {#b1-legs}

1. A clean child `rmx ingest <tree>`. Then a.md gets a list `id:` or a list `title:`, and a
   second `rmx ingest` exits 1, naming a.md. That second ingest is a fixture assert.
2. `rmx sync -f a.md`, with the file unchanged: exit 1, and an `Error:` line holding the
   absolute path and `refused`. **RED here.**
3. a.md enqueued, then `rmx sync --flush-queue`: exit 1, named, and a.md back on the queue.
4. a.md's rows are unchanged from right after the refused ingest: the ids of `adoc`,
   `adoc#root`, `adoc#sec` and the edge from `bdoc`.
5. A watching daemon. Its async flush of the queued a.md logs `async flush failed` naming the
   path, and `rmx daemon status` prints it.
6. An fs event on the unchanged file (same bytes, mtime reset to the same value): the first
   watch flush line is `watch flush failed`, naming the path.

{#b1-legs-body}

## Traps {#traps}

- B1's test does not pin HOW the refused ingest leaves the file. GREEN may either not stamp
  the mtime or make the pending probe treat a refusal as pending. Only the later syncs'
  behaviour is asserted. The stamped flag is not asserted on this route.
- Leg 6 rewrites the file's own bytes and resets its mtime. It is the "unchanged file, new fs
  event" case, so the mtime gate is what decides it.

{#traps-body}
