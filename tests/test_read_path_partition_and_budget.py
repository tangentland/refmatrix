"""ch-bsd r9 #b-1 / #b-2: the read path answers from the RIGHT partition, and a
budgeted rerank is actually bounded.

#b-1: `_open_read_store` re-pointed the ONE shared in-memory mirror Store's
partition OUTSIDE the mirror's use-lock. Once r8 moved `_op_context` onto the
read path, a concurrent read for another partition could re-point the store
mid-op: 39 of 40 context ops answered from the wrong partition in r9's probe
(0 of 40 before). Every `_read_with_fallback` caller shared the hazard.

#b-2: `RemoteReranker.with_budget` set a deadline but `score` never passed the
remaining budget to the socket (the client's 45 s default held) and estimated
cost from a CACHED `info` (a stale queue depth). And the context op's rerank
now held the mirror's single-reader lock.

Real daemon shell + real DuckDB + real `_MemMirror`; the model worker client is
the external boundary.
"""
from __future__ import annotations

import importlib.util
import os
import threading
import time
from pathlib import Path

import pytest

from refmatrix.store import Store
from tests.task3_7_helpers import HashEmbedder


def _daemon(tmp_path):
    from refmatrix.daemon import Daemon, _MemMirror

    s = Store(tmp_path)
    s._connect()
    d = object.__new__(Daemon)
    d.root = tmp_path
    d._log = lambda *a, **k: None
    d.store = s
    d._store_lock = threading.Lock()
    d._snapshot_lock = threading.Lock()
    d._last_snapshot_ts = 0.0
    d._snapshot_dirty = False
    d._snapshot_event = threading.Event()
    d._snapshot_stop = threading.Event()
    d._swap_gate = threading.Condition()
    d._read_inflight = 0
    d._active_slot = None
    for part, name in (("pa", "alpha_only"), ("pb", "beta_only")):
        with s.with_partition(part):
            s.add_concept(name)
    s._conn.commit()
    d._snapshot_catalog(force=True)
    d._mem_mirror = _MemMirror(d)
    assert d._mem_mirror.refresh() is True
    return d, s


# ---- #b-1 ----------------------------------------------------------------

def test_concurrent_reads_on_two_partitions_never_cross(tmp_path):
    """The race lives BETWEEN a reader's re-point and its own use-lock: a
    second reader re-points the shared store in that gap. Two threads hammer
    opposite partitions; any answer from the other partition is a failure."""
    from refmatrix.daemon import _read_with_fallback

    d, s = _daemon(tmp_path)
    wrong: list[tuple[str, str]] = []
    barrier = threading.Barrier(2)

    def slow(rs):
        # a real read takes time inside the use-lock (r9's probe raced a
        # context build); that is what makes readers queue and re-point
        time.sleep(0.002)
        return rs._partition_name

    def run(part):
        barrier.wait()
        for _ in range(100):
            got = _read_with_fallback(d, part, slow)
            if got != part:
                wrong.append((part, got))

    ts = [threading.Thread(target=run, args=(p,)) for p in ("pa", "pb")]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    s.close()
    assert wrong == [], f"{len(wrong)} of 200 reads answered from the other partition"


_CONCEPTS = "SELECT count(*) FROM entities WHERE partition_id = ?"


@pytest.mark.parametrize("private", [False, True])
def test_an_unknown_partition_never_answers_from_another(tmp_path, private):
    """ch-bsd r10 #s-1: the snapshot Store's read-only fast path resolves a
    missing partition to id 1 and keeps the REQUESTED name, so the old
    assertion (on the name) passed while the op answered from the default
    partition. Assert on the id and the rows: a partition no store has
    answers EMPTY by default, and never creates itself on a read."""
    from refmatrix.daemon import _read_with_fallback

    d, s = _daemon(tmp_path)
    assert _read_with_fallback(d, "pb", lambda rs: rs._partition_name,
                               private=private) == "pb"
    got = _read_with_fallback(
        d, "nosuch",
        lambda rs: (rs._partition_id,
                    rs._connect().execute(_CONCEPTS, (rs._partition_id,)).fetchone()[0]),
        private=private)
    created = s._conn.execute(
        "SELECT count(*) FROM partitions WHERE name='nosuch'").fetchone()[0]
    s.close()
    pid, n = got
    assert n == 0, f"answered {n} rows from partition id {pid}"
    assert pid not in (1, 2, 3), pid
    assert created == 0, "a read created the partition"


@pytest.mark.parametrize("private", [False, True])
def test_the_context_op_refuses_an_unknown_partition(tmp_path, private):
    """A typo'd `-p` must not read as "no matches"."""
    from refmatrix.daemon import _read_with_fallback

    d, s = _daemon(tmp_path)
    seen: list = []
    with pytest.raises(ValueError, match="unknown partition 'nosuch'"):
        _read_with_fallback(d, "nosuch", lambda rs: seen.append(rs._partition_id),
                            private=private, missing="raise")
    s.close()
    assert seen == [], f"fn ran on {seen}"


@pytest.mark.parametrize("private", [False, True])
def test_a_partition_newer_than_the_snapshot_answers_from_its_own_rows(tmp_path, private):
    """Created on the writer inside the snapshot debounce: the read stores do
    not have it yet, the writer does. The answer must come from ITS id."""
    from refmatrix.daemon import _read_with_fallback

    d, s = _daemon(tmp_path)
    with s.with_partition("fresh"):
        s.add_concept("fresh_only")
    s._conn.commit()
    want = s._conn.execute("SELECT id FROM partitions WHERE name='fresh'").fetchone()[0]
    got = _read_with_fallback(d, "fresh", lambda rs: rs._partition_id, private=private)
    s.close()
    assert got == want, f"bound id {got}; 'fresh' is {want} (1 = the default partition)"


def test_the_context_op_holds_no_shared_mirror_lock_while_scoring(tmp_path):
    from refmatrix.daemon import _op_context

    d, s = _daemon(tmp_path)
    free: list[bool] = []

    class _RR:
        def with_budget(self, b):
            return self

        def score(self, q, docs):
            got: list[bool] = []

            def probe():
                lk = d._mem_mirror.acquire_use()
                ok = lk.acquire(blocking=False)
                got.append(ok)
                if ok:
                    lk.release()

            t = threading.Thread(target=probe)
            t.start()
            t.join()
            free.append(got[0])
            return [0.0] * len(docs)

    d._maybe_rerank = lambda args: True
    d._reranker = lambda: _RR()
    d._request_snapshot = lambda: None
    # a corpus in partition pa that reaches the model (>= 2 bodied rows)
    from refmatrix.ingest import ingest_path
    docs = tmp_path / "docs"
    docs.mkdir()
    body = ("The daemon was SIGKILLed by macOS jetsam under memory pressure while the "
            "embed worker held the model. ") * 4
    for i in range(3):
        (docs / f"d{i}.md").write_text(f"# D{i}\n\n{body}\n")
    with s.with_partition("pa"):
        ingest_path(s, docs)
    s._conn.commit()
    d._snapshot_catalog(force=True)
    d._mem_mirror.refresh()

    _op_context(d, {"ref": "memory pressure", "format": "json", "partition": "pa",
                    "grep_backstop": False})
    s.close()
    assert free == [True], free


def test_a_compiling_brief_never_plans_under_the_mirror_use_lock(tmp_path, monkeypatch):
    """T0.5 (bsd-t05 r1 #s-1, probe P3 adopted): `memory brief` with `compile` runs the
    clustering pass inside the op, seconds on a real corpus. On the shared mirror that pass
    would hold the mirror's single use-lock against every other read -- r9 #b-2's defect, on
    the context op above. A CALL-THROUGH observer over `consolidate.compile_memories` (the real
    function still plans; registered as an observer) tries the use-lock, non-blocking, from a
    second thread just before planning: it must be free. Mutation G7 (the compiling path drops
    `private=True`) survived every other test and fails here."""
    from refmatrix import consolidate, daemon as dm
    from tests.test_brief_detectors import seed_compilable

    d, s = _daemon(tmp_path)
    seed_compilable(s, "pa")
    s._conn.commit()
    d._snapshot_catalog(force=True)
    assert d._mem_mirror.refresh() is True
    real = consolidate.compile_memories
    free: list[bool] = []

    def observed(store, **kw):
        got: list[bool] = []

        def probe():
            lk = d._mem_mirror.acquire_use()
            ok = lk.acquire(blocking=False)
            got.append(ok)
            if ok:
                lk.release()

        t = threading.Thread(target=probe)
        t.start()
        t.join()
        free.append(got[0])
        return real(store, **kw)

    monkeypatch.setattr(consolidate, "compile_memories", observed)
    out = dm.OPS["memory_brief"](d, {"partition": "pa", "compile": True})
    s.close()
    assert free == [True], free
    assert (out.get("stats") or {}).get("by_class", {}).get("corroborated") == 1, out.get("stats")


# ---- the class: a long read never runs under the mirror lock (bsd-267 B1) ----------------
#
# PATTERN bsd-pattern-long-read-under-the-mirror-lock (3 sightings: r9 #b-2 the context rerank,
# t05 r1 s-1 the compiling brief, 267-B1 the memory-index graph). Every daemon op that reads
# through `_read_with_fallback`, directly or through a daemon helper, is found by a census of
# `daemon.OPS` and `daemon.INPROC_OPS` (not a hand list; 0910-B1: the in-process ops, the verb
# host's `snapshot_read` among them, run on the same read path) and is timed on a copy of the
# live catalog before it may run on the shared mirror: an op measured at LONG_MS or more runs with `private=True`, which the probe
# below checks, op by op, on a real daemon shell.

# Each census op's read, timed on a mirror the daemon's own `_MemMirror` loader built from a copy
# of the live catalog (2026-11-30, task 26.7, best of 3, ms; `memory_recall` is its two mirror
# reads, the prefilter and the cue lookup; the model call runs outside them). "private" marks
# an op private before this table (r9 #b-2): it is probed below all the same.
LIVE_COPY_MS = {
    "context": "private",
    "graph_recall": "private",
    # bug-498: the daemon op reads the snapshot, as the CLI's `query-replica` route does; the
    # work was 0.016-0.20 s on a copy (perf-slowverbs `#query-work`), private all the same:
    # an expression's cost is the caller's, not a bound.
    "query": "private",
    # 0910-B1: every verb read the verb host sends (`verbs.snapshot_read`) runs an `fn` of the
    # verb's own; its cost is the verb's, not a bound.
    "snapshot_read": "private",
    # bug-634 (634-B2): these read the writer when its lock comes free within the read bound
    # and the read snapshot past it (`_bounded_read`; `ann_search` since bug-703), always
    # private; the probe below holds the writer so it sees that leg.
    "ann_search": "private",
    "derive_history": "private",
    "derive_status": "private",
    "grep_indexed": "private",
    "partition_audit": "private",
    "partition_list": "private",
    "describe": 10,
    "memory_brief": 651,
    "memory_facets": 2,
    "memory_get": 1,
    "memory_index_graph": 2235,
    "memory_iter": 7,
    "memory_recall": 90,
    "memory_recent": 4,
    "memory_score": 2,
    "memory_search": 6,
    "stats": 124,
    "subject_leaves": 11,
    "subject_list": 39,
    "top_concepts": 416,
}
LONG_MS = 250
# daemon.py's source as of this file's import (the census reads it; see `_daemon_read_census`).
_DAEMON_SRC = Path(importlib.util.find_spec("refmatrix.daemon").origin).read_text(
    encoding="utf-8")
# A writer lock that is always held (bug-634): an op given it as `_store_lock` finds the writer
# busy and reads its snapshot leg; the probe sets the read bound to 0, so nothing waits.
_HELD_WRITER = threading.Lock()
_HELD_WRITER.acquire()
# How each op that must be private runs on the test daemon below: its args, and the daemon
# attributes its non-read steps need (the reranker is off; the model call is skipped).
PRIVATE_OP_RUN = {
    "context": ({"ref": "alpha_only", "partition": "pa", "format": "json",
                 "grep_backstop": False},
                {"_maybe_rerank": lambda args: False, "_request_snapshot": lambda: None}),
    "graph_recall": ({"partition": "pa", "query": "alpha_only", "no_dense": True,
                      "symbolic": [1]},
                     {"_embedder": None, "partition": None}),
    "memory_brief": ({"partition": "pa"}, {}),
    "query": ({"expr": "mentions:alpha_only", "partition": "pa", "limit": 5}, {}),
    "memory_index_graph": ({"partition": "pa"}, {}),
    "top_concepts": ({"partition": "pa", "n": 5}, {}),
    "snapshot_read": ({"partition": "pa", "fn": lambda store: {"n": 1}}, {}),
    # bug-634: the writer held (`_HELD_WRITER`), so each runs its snapshot leg.
    "ann_search": ({"partition": "pa", "query": "alpha_only", "k": 5},
                   {"_store_lock": _HELD_WRITER, "_embedder": lambda: HashEmbedder(),
                    "_maybe_rerank": lambda args: False}),
    "derive_history": ({"partition": "pa"}, {"_store_lock": _HELD_WRITER}),
    "derive_status": ({"partition": "pa"}, {"_store_lock": _HELD_WRITER}),
    "grep_indexed": ({"pattern": "alpha_only"}, {"_store_lock": _HELD_WRITER}),
    "partition_audit": ({}, {"_store_lock": _HELD_WRITER}),
    "partition_list": ({}, {"_store_lock": _HELD_WRITER}),
}


def _read_census(sources: dict, ops: dict) -> list:
    """The ops that read through `_read_with_fallback`: `sources` maps each daemon function
    name to its source, `ops` maps an op to its function name. A function reads when it calls
    `_read_with_fallback` or a function that reads (the closure), so a helper such as
    `_store_health` (the `stats` op's health leg) is not a way around the census."""
    import re
    reads = {"_read_with_fallback"}
    grew = True
    while grew:
        grew = False
        for name, src in sources.items():
            if name not in reads and any(re.search(rf"\b{re.escape(r)}\(", src) for r in reads):
                reads.add(name)
                grew = True
    return sorted(op for op, fname in ops.items() if fname in reads)


def _daemon_read_census() -> list:
    """The census over `daemon.py`'s top-level functions, each sliced from the module source
    snapshotted at this file's import (`_DAEMON_SRC`) by `ast`, never `inspect.getsource`:
    that re-reads the current file against a loaded code object's line numbers
    (tests/test_plan7_10_remedy_r4.py, ch-bsd r4 #m-4-r4)."""
    import ast
    from refmatrix import daemon as dm
    tree = ast.parse(_DAEMON_SRC)
    sources = {n.name: ast.get_source_segment(_DAEMON_SRC, n) or "" for n in tree.body
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    return _read_census(sources, {op: getattr(fn, "__name__", "")
                                  for op, fn in _all_ops(dm).items()})


def _all_ops(dm) -> dict:
    """Every op `Daemon.dispatch` can run: the socket's `OPS` and the in-process-only
    `INPROC_OPS` (0910-B1: the census walked `OPS` alone and never saw `snapshot_read`)."""
    return {**dm.OPS, **dm.INPROC_OPS}


def test_the_read_census_walks_the_in_process_ops():
    """0910-B1: the census names a read op that only `INPROC_OPS` carries. Planted must-fail: a
    daemon function that reads, reachable only through an in-process op table, is named; the
    real census names `snapshot_read`, which the walk of `OPS` alone never did."""
    from refmatrix import daemon as dm
    sources = {"_read_with_fallback": "def _read_with_fallback(d, p, fn):\n    ...",
               "_op_inproc_new": "def _op_inproc_new(d, args):\n"
                                 "    return _read_with_fallback(d, None, len)"}
    assert _read_census(sources, {"inproc_new": "_op_inproc_new"}) == ["inproc_new"]
    assert set(dm.INPROC_OPS) <= set(_all_ops(dm)), "the census table misses an in-process op"
    census = _daemon_read_census()
    assert "snapshot_read" in census, census


def test_every_read_op_is_timed_on_the_live_catalog():
    """A new read op is timed on a copy of the live catalog before it may run on the shared
    mirror, and every op measured long is probed below. Planted must-fail: an op that reads
    through a helper, unknown to the table, is named."""
    planted = _read_census(
        {"_read_with_fallback": "def _read_with_fallback(d, p, fn):\n    ...",
         "_helper": "def _helper(d):\n    return _read_with_fallback(d, None, len)",
         "_op_new": "def _op_new(d, args):\n    return _helper(d)",
         "_op_write": "def _op_write(d, args):\n    return None"},
        {"new": "_op_new", "write": "_op_write"})
    assert planted == ["new"]
    assert [op for op in planted if op not in LIVE_COPY_MS] == ["new"]
    census = _daemon_read_census()
    assert "stats" in census, census          # the helper-reached reader
    assert [op for op in census if op not in LIVE_COPY_MS] == [], census
    assert sorted(LIVE_COPY_MS) == census, "the table names an op the census no longer finds"
    must_be_private = sorted(op for op, ms in LIVE_COPY_MS.items()
                             if ms == "private" or ms >= LONG_MS)
    assert must_be_private == sorted(PRIVATE_OP_RUN), must_be_private


def _observe_mirror(monkeypatch, d) -> list:
    """A CALL-THROUGH observer on `_read_with_fallback` (the real routing still runs): each
    `fn` it is handed first tries the mirror's use-lock, non-blocking, from a second thread, and
    records whether it was free. Registered in `workflow/test_mock_registry.md`."""
    from refmatrix import daemon as dm

    real = dm._read_with_fallback
    free: list = []

    def probe() -> None:
        got: list = []

        def run():
            lk = d._mem_mirror.acquire_use()
            ok = lk.acquire(blocking=False)
            got.append(ok)
            if ok:
                lk.release()

        t = threading.Thread(target=run)
        t.start()
        t.join()
        free.append(got[0])

    def observed(dd, partition, fn, **kw):
        def wrapped(store):
            probe()
            return fn(store)
        return real(dd, partition, wrapped, **kw)

    monkeypatch.setattr(dm, "_read_with_fallback", observed)
    return free


@pytest.mark.parametrize("op", sorted(PRIVATE_OP_RUN))
def test_a_long_read_op_holds_no_mirror_lock(tmp_path, monkeypatch, op):
    """Every op the live-copy table measures at LONG_MS or more (and every op private before
    it) runs on a real daemon shell (real DuckDB, a real `_MemMirror`) with the observer: the
    mirror's use-lock is free while its read runs. Planted must-fail: the same observer on a
    read that is not private sees the lock held."""
    from refmatrix import daemon as dm

    d, s = _daemon(tmp_path)
    args, attrs = PRIVATE_OP_RUN[op]
    for k, v in attrs.items():
        setattr(d, k, v)
    # bug-634's read bound, test-sized: an op beside `_HELD_WRITER` takes its snapshot leg at once.
    monkeypatch.setattr(dm, "READ_WRITER_WAIT_S", 0.0)
    free = _observe_mirror(monkeypatch, d)
    dm._read_with_fallback(d, "pa", lambda st: None)
    assert free == [False], "the probe cannot see a held mirror lock"
    free.clear()
    _all_ops(dm)[op](d, dict(args))
    s.close()
    assert free and all(free), (op, free)


# ---- #b-2 ----------------------------------------------------------------

class _Client:
    """The worker boundary: records each call's timeout; `info` reports a
    queue that changes after the first probe (a cached header would miss it)."""

    def __init__(self, *, rerank_sleep=0.0, cost=0.01):
        self.calls: list[tuple[str, float | None]] = []
        self.infos = 0
        self.rerank_sleep = rerank_sleep
        self.cost = cost

    def info(self, timeout=None, nowait=False):
        # the cached header (nowait=False) always shows the first, idle queue
        if not nowait:
            return {"model": "m", "cost_s_per_doc": self.cost, "queue_depth": 0}
        self.infos += 1
        return {"model": "m", "cost_s_per_doc": self.cost,
                "queue_depth": 0 if self.infos == 1 else 500}

    def call(self, op, payload=None, *, blob=None, timeout=None):
        self.calls.append((op, timeout))
        if self.rerank_sleep:
            if timeout is not None and self.rerank_sleep > timeout:
                time.sleep(timeout)
                raise TimeoutError("timed out")
            time.sleep(self.rerank_sleep)
        return {"scores": [0.0] * len(payload["docs"])}, b""


def test_the_budget_reaches_the_socket(tmp_path):
    from refmatrix.reranker import RemoteReranker

    c = _Client()
    rr = RemoteReranker(c).with_budget(2.0)
    rr.score("q", ["a doc", "b doc"])
    rerank_timeouts = [t for op, t in c.calls if op == "rerank"]
    assert rerank_timeouts and rerank_timeouts[0] is not None and rerank_timeouts[0] <= 2.0


def test_the_estimate_uses_a_fresh_queue_depth(tmp_path):
    from refmatrix.reranker import RemoteReranker, RerankSkipped

    c = _Client(cost=0.05)
    RemoteReranker(c).with_budget(5.0).score("q", ["d"] * 4)    # queue 0: fits
    with pytest.raises(RerankSkipped):
        RemoteReranker(c).with_budget(5.0).score("q", ["d"] * 4)  # queue 500: does not


def test_a_busy_worker_costs_at_most_the_budget(tmp_path):
    from refmatrix.reranker import RemoteReranker, RerankSkipped

    c = _Client(rerank_sleep=3.0)
    t0 = time.time()
    with pytest.raises(RerankSkipped):
        RemoteReranker(c).with_budget(0.5).score("q", ["a", "b"])
    assert time.time() - t0 < 1.0



def test_with_no_read_store_an_unknown_partition_is_neither_answered_nor_created(tmp_path):
    """K1 (ch-bsd r11 #m-1): the no-snapshot branch (early boot) reads the
    WRITER, whose `with_partition` CREATES a missing row. A read must not."""
    from refmatrix.daemon import _read_with_fallback

    d, s = _daemon(tmp_path)
    d._mem_mirror = None
    d._open_read_store = lambda *a, **k: None       # boot: no snapshot yet
    pid, n = _read_with_fallback(
        d, "nosuch",
        lambda rs: (rs._partition_id,
                    rs._connect().execute(_CONCEPTS, (rs._partition_id,)).fetchone()[0]))
    created = s._conn.execute(
        "SELECT count(*) FROM partitions WHERE name='nosuch'").fetchone()[0]
    with pytest.raises(ValueError, match="unknown partition"):
        _read_with_fallback(d, "nosuch", lambda rs: None, missing="raise")
    s.close()
    assert created == 0 and n == 0 and pid not in (1, 2, 3), (created, n, pid)



def test_a_context_answer_from_the_writer_is_not_reranked(tmp_path):
    """ch-bsd r12 #s-3: a partition newer than the snapshot is read from the
    writer under `_store_lock`; a rerank there (a private pass is let finish)
    held every writer. It answers unreranked, and says so — the op's normal
    fallback whenever a rerank is skipped."""
    from refmatrix.daemon import _op_context
    from refmatrix.ingest import ingest_path

    d, s = _daemon(tmp_path)
    scored: list[int] = []

    class _RR:
        def with_budget(self, b):
            return self

        def score(self, q, docs):
            scored.append(len(docs))
            return [0.0] * len(docs)

    d._maybe_rerank = lambda args: True
    d._reranker = lambda: _RR()
    d._request_snapshot = lambda: None
    docs = tmp_path / "docs"
    docs.mkdir()
    body = ("The daemon was SIGKILLed by macOS jetsam under memory pressure while the "
            "embed worker held the model. ") * 4
    for i in range(3):
        (docs / f"d{i}.md").write_text(f"# D{i}\n\n{body}\n")
    with s.with_partition("fresh"):                  # after the snapshot
        ingest_path(s, docs)
    s._conn.commit()
    out = _op_context(d, {"ref": "memory pressure", "format": "json", "partition": "fresh",
                          "grep_backstop": False})
    s.close()
    assert scored == [], "reranked under the writer lock"
    warns = out.get("warnings") or []
    assert any("writer" in w and "unreranked" in w for w in warns), out


# ---- bug-498 ----------------------------------------------------------------------------------

def test_the_query_op_answers_beside_a_held_writer():
    """bug-498: `rmx_query`'s daemon op never waits on `_store_lock`. A REAL daemon (its own
    process, the shipped dispatcher and ops) whose writer lock the test holds answers `query`
    with the rows it answered before the hold, while the hold is still on. At HEAD the op ran
    `with d._store_lock` and queued behind every holder (a watch flush: 42.2 s in one of 53
    live probes), so the call below returned no reply until the hold ended. The test-sized
    call timeout turns that wait into a failure; a pass never sits it out."""
    from refmatrix import daemon as dm
    from tests.held_writer import HeldWriterDaemon
    from tests.timing import wait_for
    root = Path(os.environ["REFMATRIX_ROOT"])
    st = Store(root)
    st.init()
    part = st._partition_name
    st.link("mentions", st.add_concept("held_query_probe"),
            st.upsert_entity(kind="doc", name="held_query_doc.md"))
    st.close()
    args = {"expr": "mentions:held_query_probe", "partition": part, "limit": 10}
    box: dict = {}

    def ask() -> None:
        try:
            box["reply"] = dm.call(root, "query", args, timeout=20, retries=0)
        except Exception as exc:  # the wait this test exists to catch
            box["error"] = repr(exc)

    with HeldWriterDaemon(root, flush_s=3600) as hd:
        snap = dm.call(root, "snapshot", {"force": True}, timeout=300)
        assert snap.get("ok"), snap
        before = dm.call(root, "query", args, timeout=60, retries=0)
        assert before.get("ok"), before
        hd.hold()
        t = threading.Thread(target=ask)
        t.start()
        try:
            wait_for(lambda: box, timeout=30, what="the query reply beside a held _store_lock")
            assert hd.is_held(), "fixture: the hold ended before the reply"
            # bsd-fix498 S3: a partition the snapshot lacks is looked up on the writer; beside a
            # held writer that lookup answers busy at once, it never queues behind the hold.
            ghost = dm.call(root, "query", {**args, "partition": "no_such_partition"},
                            timeout=20, retries=0)
            assert hd.is_held(), "fixture: the hold ended before the unknown-partition reply"
            assert not ghost.get("ok") and "writer is busy" in str(ghost.get("error")), ghost
        finally:
            hd.release()
            t.join(timeout=60)
    assert "error" not in box, f"the query op did not answer beside the hold: {box}"
    reply = box["reply"]
    assert reply.get("ok") and reply["result"] == before["result"], (reply, before)
    assert [r["name"] for r in reply["result"]["rows"]] == ["held_query_doc.md"], reply


def test_a_watch_flush_refreshes_the_snapshot_the_query_op_reads():
    """bsd-fix498 S1: a doc synced by the WATCH FLUSH, with no write op after it, is returned by
    the `rmx_query` verb (the daemon `query` op, no `explain`, which reads the snapshot). A real
    daemon with a real watcher and snapshot tick; the doc is re-written (each write is a fresh
    fs event: the first can land before the observer is scheduled) until a `watch flush` line
    appears, then the verb is asked for up to 15 s (many debounces). Planted must-fail: with the
    flush's `_request_snapshot()` call removed this test fails for that reason (the mutant's log
    is in the summary)."""
    from refmatrix import daemon as dm
    from refmatrix import verbs
    from tests.timing import wait_for
    root = Path(os.environ["REFMATRIX_ROOT"])
    proj = root.parent
    docs = proj / "docs"
    docs.mkdir(exist_ok=True)
    doc = docs / "snapdoc.md"
    term = "flushsnapprobe"
    body = ('---\ngmd: "0.1"\nid: snapdoc\ntitle: "S"\ntags: [t]\n---\n\n'
            "# S {#root}\n\nBody names " + term + " " + term + ", rev %d.\n")

    def flushes() -> list:
        p = root / dm.LOG_NAME
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines() if p.exists() else []
        return [ln for ln in lines if "watch flush" in ln]

    def rows() -> list:
        out = verbs.VERBS["rmx_query"].run(root, {"dsl": f"mentions:{term}"})
        return [r["name"] for r in out["rows"]]

    assert dm.spawn_daemon_subprocess(root, watch_root=[proj]) and dm.ping(root)
    try:
        assert rows() == [], "fixture: the doc is in the store before the watcher synced it"
        n = [0]

        def touch() -> bool:
            n[0] += 1
            doc.write_text(body % n[0], encoding="utf-8")
            time.sleep(1.0)
            return bool(flushes())
        wait_for(touch, timeout=120, interval=0.1, what="a watch flush line")
        assert not any("failed" in ln for ln in flushes()), flushes()
        got = wait_for(rows, timeout=15, what="the query op to return the watcher-synced doc")
        assert any(name.startswith("snapdoc") for name in got), got
    finally:
        if dm.ping(root):
            dm.stop_daemon(root)


_EXPLAIN_DOC = ('---\ngmd: "0.1"\nid: zdoc\ntitle: "Z"\ntags: [t]\n---\n\n'
                "# Z {#root}\n\nBody of zanzibar.\n")


def test_query_explain_beside_a_held_writer_never_prints_a_snapshot_older_than_the_write():
    """bsd-634 B1 (2026-12-08), bug-498's contract through `rmx query --explain`: the CLI's
    answer is the writer's own, current one ("never the lock-free replica", `_op_query`'s
    docstring). fix-634 moved the explain read onto `_bounded_read`, so with the writer held
    past the read bound the CLI printed the read snapshot's answer, which lags a write the
    caller just made: an empty table, `cardinality=0`, exit 0, no busy line (bsd-634 probe P2).

    A real daemon (`HeldWriterDaemon`); its snapshot tick is off (`RMX_SNAPSHOT_DEBOUNCE_MS=0`),
    so the read snapshot stays the one forced before the write, as a long write holds the tick
    off on the live store. The read bound is the test-sized knob (0.2 s; the real 2 s default
    is `test_daemon_liveness`'s). The doc is synced, then the writer is held while the CLI runs,
    until the CLI exits or 15 s pass. Held throughout, the CLI must refuse loudly (non-zero,
    naming the busy writer); finished after the release, it must print the writer's answer (or
    refuse). It must never exit 0 without the synced doc."""
    from refmatrix import daemon as dm
    from tests.held_writer import HeldWriterDaemon
    from tests.task21_1_support import run_rmx
    from tests.timing import HANG_GUARD_S
    root = Path(os.environ["REFMATRIX_ROOT"])
    st = Store(root)
    st.init()
    st.close()
    proj = root.parent
    doc = proj / "docs" / "z.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_text(_EXPLAIN_DOC, encoding="utf-8")
    q = {"expr": "mentions:zanzibar", "explain": True, "limit": 50}
    box: dict = {}

    def cli() -> None:
        p = run_rmx(["query", "--explain", "mentions:zanzibar"], root=root,
                    timeout=HANG_GUARD_S * 2)
        box.update(rc=p.returncode, out=p.stdout, err=p.stderr, held=hd.is_held())

    with HeldWriterDaemon(root, flush_s=3600, RMX_SNAPSHOT_DEBOUNCE_MS=0,
                          RMX_DAEMON_READ_WRITER_WAIT_S=0.2) as hd:
        assert dm.call(root, "snapshot", {"force": True}, timeout=300).get("ok")
        sync = dm.call(root, "sync_files", {"project_root": str(proj),
                                            "files": [str(doc.resolve())]}, timeout=120)
        assert sync.get("ok"), sync
        fresh = dm.call(root, "query", q, timeout=30, retries=0)
        assert fresh.get("ok") and fresh["result"]["cardinality"] >= 1, \
            f"fixture: the writer does not have the synced doc: {fresh}"
        snap = dm.call(root, "query", {**q, "explain": False}, timeout=30, retries=0)
        assert snap.get("ok") and snap["result"]["rows"] == [], \
            f"fixture: the read snapshot already has the doc, so it does not lag: {snap}"
        hd.hold()
        th = threading.Thread(target=cli, daemon=True)
        th.start()
        try:
            th.join(timeout=15.0)
        finally:
            hd.release()
        th.join(timeout=HANG_GUARD_S * 2)
    assert box, "the CLI did not finish"
    said = (box["out"] + box["err"]).lower()
    if box["rc"] == 0:
        assert not box["held"], (
            "rmx query --explain printed an answer while the writer was held, so it came from "
            f"the read snapshot: {box}")
        assert "zdoc" in box["out"], f"the writer's answer lacks the synced doc: {box}"
    else:
        assert "busy" in said and "writer" in said, \
            f"the refusal does not name the busy writer: {box}"


# ---- bug-538: a read store that fails to close is said and counted ------------------------

def test_a_failed_read_store_close_is_logged_and_counted_in_stats(tmp_path):
    """bug-538 (2026-12-08): `_read_with_fallback` closed its snapshot read Store with
    `try: rs.close() except Exception: pass`, and `Store.close` swallowed its own steps, so a
    failed close was said nowhere on the path every in-host verb read takes. Through the
    `snapshot_read` op (the verb host's read) on a real daemon shell: the verb's `fn` leaves a
    fragment write on the read-only snapshot Store, whose flush at close the snapshot refuses.
    The read's answer stands; `rmxd.log` gets one "read store close failed" line naming the
    flush, and the `stats` op reports `read_close_failures: 1` (0 before the read)."""
    from pyroaring import BitMap
    from refmatrix import daemon as dm

    d, s = _daemon(tmp_path)
    logs: list = []
    d._log = logs.append
    assert _all_ops(dm)["stats"](d, {})["read_close_failures"] == 0

    def fn(store) -> dict:
        store.save_bitmap("mentions", 1, BitMap([1]))     # dirties a fragment, no DB write
        return {"n": 1}

    out = _all_ops(dm)["snapshot_read"](d, {"partition": "pa", "fn": fn})
    after = _all_ops(dm)["stats"](d, {})
    s.close()
    assert out["n"] == 1 and out["source"] == "snapshot", out
    assert after["read_close_failures"] == 1, after
    said = [line for line in logs if "read store close failed" in line]
    assert len(said) == 1 and "flush_fragments" in said[0], logs


def _unsaid_read_store_closes(source: str) -> list:
    """Functions that open a read Store (`_open_read_store(`) and do not close it through
    `_close_read_store(`, the one close that says a failure (bug-538)."""
    import ast
    tree = ast.parse(source)
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name == "_open_read_store":
            continue
        calls = {ast.unparse(c.func).rsplit(".", 1)[-1] for c in ast.walk(node)
                 if isinstance(c, ast.Call)}
        if "_open_read_store" in calls and "_close_read_store" not in calls:
            out.append(node.name)
    return sorted(out)


def test_every_read_store_opener_closes_through_the_helper_that_says_a_failure():
    """bug-538's class: each daemon function that opens a read Store closes it through
    `_close_read_store`. Planted must-fail: an opener that calls `rs.close()` is named."""
    planted = ("def _op_new(d, args):\n"
               "    rs = d._open_read_store(None)\n"
               "    try:\n"
               "        return rs.stats()\n"
               "    finally:\n"
               "        rs.close()\n")
    assert _unsaid_read_store_closes(planted) == ["_op_new"]
    assert _unsaid_read_store_closes(_DAEMON_SRC) == []
