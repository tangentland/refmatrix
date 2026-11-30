---
gmd: "0.1"
id: bsd-pattern-long-read-under-the-mirror-lock
title: "PATTERN: a long-running read op runs on the daemon's one shared mirror connection, so every reader of the store waits on it (3 sightings)"
tags: [ch-bsd, pattern, daemon, mirror, read-path, latency]
metadata:
  node_type: bsd-pattern
  created: 2026-11-30
---

# PATTERN: a long read under the mirror lock {#root}

rel: derives-from -> [[bsd-r1-remedy-r9-a3a324e#b-2]]
rel: derives-from -> [[bsd-t05-r1-61b0666c#s-1]]
rel: derives-from -> [[bsd-267-257fe8f6#b1]]

**Shape.** A daemon read op passes its work to `_read_with_fallback(d, part, fn)` without
`private=True`, so `fn` runs inside `mirror.acquire_use()` on the one shared in-memory
connection. The op is fast on a test store and slow on the live catalog (seconds), and while it
holds the lock every other mirror read of that daemon waits: scan-prompt, recall hooks, MCP
reads, from every session. The author bounds the client's wait and calls the read "lock-free",
which is true only with respect to the writer. {#shape}

**Sightings.**
1. r9 #b-2 (2026-10-07): the context rerank ran on the shared mirror connection.
2. t05 r1 s-1 (2026-11-19): the compile path (G7).
3. 267-B1 (2026-11-30): `_op_memory_index_graph` runs `graph_from_store` (2.3 s, 1,384 queries
   on a live copy) under the lock on every save-state in a marked dir.

{#sightings}

**Class fix.** A test runs every read op that can run long (a census of `_op_*` callers of
`_read_with_fallback`, not a hand list) with a non-blocking `acquire_use()` probe from a second
thread, and fails when the op holds the mirror lock; a new read op is timed on a copy of the
live catalog before it may run without `private=True`. Generalizes t05's P3 observer
(`tests/test_read_path_partition_and_budget.py`). {#class-fix}
