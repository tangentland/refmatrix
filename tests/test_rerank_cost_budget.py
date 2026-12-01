"""bug-025 / todo G13: the rerank worker never said what it costs.

7/7 runs of the exact deployed hook argv burned the full 5 s budget with
`rerank failed (TimeoutError: timed out)` and 0 of 5 rows reranked, returning
exactly what `--no-rerank` returns in 0.79 s. bug-019's fix capped the pool
until ONE measurement fit; the cost was never made KNOWABLE to the caller, and
the same capped 10 x 700 pool took 9.26 / 14.08 / 3.72 s on three consecutive
tries.

Two halves, and both are required: a caller that skips politely while the
abandoned request keeps scoring has fixed nothing — the next caller's 1 s probe
still queues behind it.
"""
from __future__ import annotations

import io
import os
import time

import pytest

from refmatrix import reranker as rr


# ---- half 1: the arithmetic ---------------------------------------------

def test_estimate_multiplies_by_the_queue_ahead_of_us():
    info = {"cost_s_per_doc": 0.4, "queue_depth": 2}
    assert rr.estimate_rerank_s(info, 10) == pytest.approx(12.0)


def test_estimate_with_an_empty_queue_is_the_single_caller_case():
    assert rr.estimate_rerank_s({"cost_s_per_doc": 0.4, "queue_depth": 0}, 5) \
        == pytest.approx(2.0)


def test_estimate_is_none_when_the_worker_has_no_samples():
    """An EMA with no samples reports nothing; a guess would be worse than
    silence, because the caller would act on it."""
    assert rr.estimate_rerank_s({"cost_s_per_doc": None, "queue_depth": 0}, 5) is None
    assert rr.estimate_rerank_s({}, 5) is None
    assert rr.estimate_rerank_s({"cost_s_per_doc": 0.4}, 0) == 0.0


# ---- half 1: the decision, in ONE place ---------------------------------

class _StubClient:
    def __init__(self, info: dict, *, scores=None):
        self._info = dict(info)
        self.calls: list[dict] = []
        self._scores = scores

    def info(self, *, timeout=None) -> dict:
        return self._info

    def call(self, op, payload=None, *, blob=None, timeout=None):
        self.calls.append({"op": op, **(payload or {})})
        n = len((payload or {}).get("docs") or [])
        return ({"ok": True, "scores": self._scores or [1.0] * n}, b"")


def test_a_pool_that_cannot_fit_is_skipped_with_the_numbers():
    """The incident shape: 0.42 s/doc, 2 queued, 10 docs, 3.8 s left."""
    c = _StubClient({"cost_s_per_doc": 0.42, "queue_depth": 2})
    r = rr.RemoteReranker(c, budget_s=3.8)
    with pytest.raises(rr.RerankSkipped) as e:
        r.score("q", ["doc"] * 10)
    msg = str(e.value)
    assert "10 docs" in msg and "0.42" in msg and "2 queued" in msg
    assert "3.8" in msg or "3.7" in msg          # remaining budget, named
    assert c.calls == [], "a skipped rerank must not reach the worker"


def test_the_same_pool_runs_when_the_budget_covers_it():
    c = _StubClient({"cost_s_per_doc": 0.42, "queue_depth": 2})
    r = rr.RemoteReranker(c, budget_s=30.0)
    assert r.score("q", ["doc"] * 10) == [1.0] * 10
    assert c.calls[0]["op"] == "rerank"


def test_an_unknown_cost_does_not_block_the_rerank():
    """No samples yet — the caller cannot refuse on data it does not have."""
    c = _StubClient({"cost_s_per_doc": None, "queue_depth": 0})
    r = rr.RemoteReranker(c, budget_s=1.0)
    assert r.score("q", ["a", "b"]) == [1.0, 1.0]


def test_a_reranker_with_no_budget_never_skips():
    c = _StubClient({"cost_s_per_doc": 99.0, "queue_depth": 9})
    r = rr.RemoteReranker(c)
    assert r.score("q", ["a"]) == [1.0]


def test_the_budget_shrinks_with_wall_clock(monkeypatch):
    """The budget is a DEADLINE, not a constant: a probe that ate 4 of 5 s
    leaves 1 s for the scoring decision, which is the live shape of bug-019."""
    now = [1000.0]
    monkeypatch.setattr(rr.time, "time", lambda: now[0])
    c = _StubClient({"cost_s_per_doc": 0.2, "queue_depth": 0})
    r = rr.RemoteReranker(c, budget_s=5.0)          # deadline = 1005
    now[0] = 1004.0                                  # 1 s left; 10 docs = 2 s
    with pytest.raises(rr.RerankSkipped):
        r.score("q", ["doc"] * 10)


def test_shared_reranker_carries_its_timeout_as_the_budget(monkeypatch):
    monkeypatch.setattr(rr, "rerank_enabled", lambda: True)
    monkeypatch.setattr(rr, "rerank_available", lambda: True)
    made = {}

    class _C(_StubClient):
        def __init__(self, role, **kw):
            super().__init__({"cost_s_per_doc": 0.1, "queue_depth": 0})
            made["timeout"] = kw.get("timeout")

    from refmatrix import modelsrv
    monkeypatch.setattr(modelsrv, "shared_enabled", lambda: True)
    monkeypatch.setattr(modelsrv, "shared_available", lambda timeout=0.5: True)
    monkeypatch.setattr(modelsrv, "SharedWorkerClient", _C)
    r = rr.shared_reranker(timeout=7.0, probe_timeout=1.0)
    assert r is not None and made["timeout"] == 7.0
    assert r._deadline is not None


# ---- half 2: an expired frame is dropped --------------------------------

class _CountingReranker:
    def __init__(self, *a, **kw):
        self.scored = 0
        self.model_name = "stub"

    def _load(self):
        pass

    def score(self, query, docs):
        self.scored += 1
        return [1.0] * len(docs)


def _run_worker(frames: list[dict], monkeypatch) -> tuple[list[dict], _CountingReranker]:
    """Drive the REAL worker loop over in-memory pipes."""
    from refmatrix import embed_worker as ew
    from refmatrix.subproc import recv_frame, send_frame

    stub = _CountingReranker()
    monkeypatch.setattr("refmatrix.reranker.Reranker", lambda *a, **kw: stub)

    inbuf = io.BytesIO()
    for f in frames:
        send_frame(inbuf, f)
    inbuf.seek(0)
    outbuf = io.BytesIO()
    monkeypatch.setattr(ew, "CHAN_IN", inbuf)
    monkeypatch.setattr(ew, "CHAN_OUT", outbuf)
    ew.main(["--role", "rerank"])
    outbuf.seek(0)
    out = []
    while True:
        try:
            hdr, _ = recv_frame(outbuf)
        except EOFError:
            break
        out.append(hdr)
    return out, stub


def test_a_frame_whose_deadline_passed_is_never_scored(monkeypatch):
    out, stub = _run_worker([{
        "op": "rerank", "query": "q", "docs": ["a", "b"],
        "deadline": time.time() - 3.0,
    }], monkeypatch)
    assert out[0]["ok"] is False
    assert "deadline expired" in out[0]["error"]
    assert stub.scored == 0, "the worker scored a request its caller abandoned"


def test_a_frame_with_a_live_deadline_is_scored(monkeypatch):
    out, stub = _run_worker([{
        "op": "rerank", "query": "q", "docs": ["a", "b"],
        "deadline": time.time() + 60.0,
    }], monkeypatch)
    assert out[0]["ok"] is True and out[0]["scores"] == [1.0, 1.0]
    assert stub.scored == 1


def test_the_worker_reports_its_cost_after_it_has_measured_one(monkeypatch):
    out, _ = _run_worker([
        {"op": "info"},
        {"op": "rerank", "query": "q", "docs": ["a", "b", "c"]},
        {"op": "info"},
    ], monkeypatch)
    assert out[0]["cost_s_per_doc"] is None and out[0]["scored_docs"] == 0
    assert out[2]["scored_docs"] == 3
    assert out[2]["cost_s_per_doc"] is not None and out[2]["cost_s_per_doc"] >= 0.0


def test_the_ema_moves_toward_a_slow_call():
    from refmatrix.embed_worker import _RerankRole

    role = _RerankRole.__new__(_RerankRole)
    role._ema = None
    role._scored_docs = 0
    role._observe(1.0, 10)              # 0.1 s/doc, first sample seeds
    assert role._ema == pytest.approx(0.1)
    role._observe(10.0, 10)             # 1.0 s/doc
    assert 0.1 < role._ema < 1.0
    fast_then = role._ema
    role._observe(0.1, 10)              # 0.01 s/doc
    assert role._ema < fast_then


# ---- the server's half of the cost ---------------------------------------

def test_the_server_reports_the_callers_ahead_of_you(monkeypatch):
    """Driven through the REAL `_handle`, not by setting the counter.

    ch-bsd plan-12 #b-1: the first version read `_pending` AFTER `_handle`'s
    `finally` drained it and subtracted one more, so a caller with two reranks
    ahead read `queue_depth: 0` — the single-contender case the term exists for.
    """
    import socket
    import threading

    from refmatrix import modelsrv
    from refmatrix.subproc import recv_frame, send_frame

    started = threading.Event()
    release = threading.Event()

    class _SlowWorker:
        """One serialized worker: a rerank blocks until released."""

        def __init__(self, *a, **kw):
            self._lock = threading.Lock()

        def call(self, op, payload=None, *, blob=None, timeout=None):
            with self._lock:
                if op == "rerank":
                    started.set()
                    release.wait(5)
                    return ({"ok": True, "scores": []}, b"")
                return ({"ok": True, "model": "stub", "cost_s_per_doc": 0.2}, b"")

        def close(self, *, timeout=0.0):
            pass

    srv = modelsrv.ModelServer()
    monkeypatch.setattr(modelsrv, "WorkerClient", _SlowWorker)

    def _client(req: dict) -> dict:
        a, b = socket.socketpair()
        threading.Thread(target=srv._handle, args=(a,), daemon=True).start()
        rw = b.makefile("rwb")
        send_frame(rw, req)
        hdr, _ = recv_frame(rw)
        b.close()
        return hdr

    out: dict = {}

    def _rerank():
        _client({"role": "rerank", "op": "rerank", "query": "q", "docs": ["a"]})

    t1 = threading.Thread(target=_rerank, daemon=True)
    t1.start()
    assert started.wait(5), "the blocking rerank never reached the worker"
    t2 = threading.Thread(target=_rerank, daemon=True)
    t2.start()
    time.sleep(0.2)                       # let the second one queue

    def _info():
        out["hdr"] = _client({"role": "rerank", "op": "info"})

    t3 = threading.Thread(target=_info, daemon=True)
    t3.start()
    time.sleep(0.2)                       # the info caller is now third in line
    release.set()
    for th in (t1, t2, t3):
        th.join(5)

    assert out["hdr"]["queue_depth"] == 2, out["hdr"]


def test_a_lone_caller_reads_zero(monkeypatch):
    from refmatrix import modelsrv

    class _W:
        def __init__(self, *a, **kw):
            pass

        def call(self, op, payload=None, *, blob=None, timeout=None):
            return ({"ok": True, "model": "stub"}, b"")

        def close(self, *, timeout=0.0):
            pass

    srv = modelsrv.ModelServer()
    monkeypatch.setattr(modelsrv, "WorkerClient", _W)
    import socket
    import threading

    from refmatrix.subproc import recv_frame, send_frame

    a, b = socket.socketpair()
    threading.Thread(target=srv._handle, args=(a,), daemon=True).start()
    rw = b.makefile("rwb")
    send_frame(rw, {"role": "rerank", "op": "info"})
    hdr, _ = recv_frame(rw)
    b.close()
    assert hdr["queue_depth"] == 0


def test_the_client_stamps_a_deadline_from_its_own_timeout(monkeypatch):
    """A bounded client cannot forget: if it gave itself N seconds, the frame says so, and a
    worker that dequeues it late drops it. Read at the receiving end: a real socket server
    (`_FakeModelSock`, the frame-recording models.sock of test_plan2_remedy_r7) at
    `RMX_MODEL_SOCK` records the frame the client sent."""
    import tempfile
    from pathlib import Path

    from refmatrix import modelsrv
    from tests.test_recall_hook_budget import _FakeModelSock

    base = Path(tempfile.mkdtemp(prefix="rmxd", dir=os.environ.get("RMX_SANDBOX_ROOT") or None))
    path = base / "m.sock"
    monkeypatch.setenv("RMX_MODEL_SOCK", str(path))
    srv = _FakeModelSock(path, delay=0.0)
    c = modelsrv.SharedWorkerClient("rerank", timeout=5.0)
    try:
        t0 = time.time()
        c.call("rerank", {"query": "q", "docs": ["a"]}, timeout=4.0)
        (frame,) = srv.frames
        assert frame.get("op") == "rerank" and "deadline" in frame, frame
        assert t0 + 3.5 <= frame["deadline"] <= t0 + 4.5, (t0, frame)
    finally:
        c.close()
        srv.close()


# ---- the call sites ------------------------------------------------------

class _FakeStore:
    def item_meta(self, ids):
        # The moved leg (task 25.1 R5) merges each hit's catalog meta (21.1 R10); a fake
        # store has none to give, which `apply_item_meta` takes as "nothing to merge".
        return {}

    def with_partition(self, name):
        from contextlib import contextmanager

        @contextmanager
        def _s():
            yield self
        return _s()


def _wire_replica_leg(monkeypatch, *, cost, queue, scores=None):
    """Stand the replica recall leg up with everything below the rerank
    decision faked, so the test is about the DECISION."""
    from refmatrix import modelsrv, recall
    from refmatrix.embedder import RemoteEmbedder

    monkeypatch.setenv("RMX_RECALL_REPLICA_FIRST", "1")
    monkeypatch.setattr(modelsrv, "shared_enabled", lambda: True)
    monkeypatch.setattr(modelsrv, "shared_available", lambda timeout=0.5: True)
    monkeypatch.setattr(modelsrv, "SharedWorkerClient",
                        lambda role, **kw: _StubClient({"cost_s_per_doc": cost,
                                                        "queue_depth": queue}))
    monkeypatch.setattr(RemoteEmbedder, "__init__", lambda self, c: None)
    # Task 25.1 R5 (2026-11-13 contract update): the leg moved to
    # `recall.replica_memory_recall(root, *, partition, ...)`, which reads its store through
    # `search.cached_replica(root)` (was `cli._reader_store()` / `cli._resolve_partition()`)
    # and embeds the query before the replica lock -- so the stand-in embedder yields a
    # vector (`dense_recall` is canned below; the value is never read).
    import threading
    import numpy as np
    from refmatrix import search
    monkeypatch.setattr(RemoteEmbedder, "dim", 4)
    monkeypatch.setattr(RemoteEmbedder, "model_name", "stub-embedder")
    monkeypatch.setattr(RemoteEmbedder, "embed_texts",
                        lambda self, texts: np.zeros((len(texts), 4), dtype="float32"))
    monkeypatch.setattr(search, "cached_replica",
                        lambda root: (_FakeStore(), threading.Lock()))
    hits = [(i, 0.5 - i / 100) for i in range(1, 11)]
    monkeypatch.setattr(recall, "dense_recall",
                        lambda *a, **kw: list(hits))
    monkeypatch.setattr(recall, "hybrid_memory_recall",
                        lambda *a, **kw: list(hits))
    client = _StubClient({"cost_s_per_doc": cost, "queue_depth": queue},
                         scores=scores)
    monkeypatch.setattr(rr, "shared_reranker",
                        lambda log=None, timeout=None, probe_timeout=None, why=None:
                        rr.RemoteReranker(client, budget_s=timeout))
    monkeypatch.setattr(rr, "collect_rerank_docs",
                        lambda s, h, **kw: ([(e, "body " * 40) for e, _ in h[:10]],
                                            [], []))
    return client


def test_the_replica_recall_leg_skips_and_says_the_numbers(monkeypatch):
    from pathlib import Path
    from refmatrix import recall

    client = _wire_replica_leg(monkeypatch, cost=0.42, queue=2)
    ws: list[str] = []
    out = recall.replica_memory_recall(
        Path("/nonexistent/.refmatrix"), partition="p", query="why did the daemon restart",
        k=5, kinds=["memory"], fuse=False, rerank=True, left=lambda default: 3.8,
        warnings=ws)
    rows = (out or {}).get("hits")

    assert rows and not any(r.get("reranked") for r in rows)
    assert any("rerank skipped" in w and "10 docs" in w and "queued" in w
               for w in ws), ws
    assert client.calls == [], "the worker was asked for a pool that cannot fit"


def test_the_replica_recall_leg_reranks_when_the_budget_covers_it(monkeypatch):
    from pathlib import Path
    from refmatrix import recall

    client = _wire_replica_leg(monkeypatch, cost=0.05, queue=0)
    ws: list[str] = []
    out = recall.replica_memory_recall(
        Path("/nonexistent/.refmatrix"), partition="p", query="why did the daemon restart",
        k=5, kinds=["memory"], fuse=False, rerank=True, left=lambda default: 30.0,
        warnings=ws)
    rows = (out or {}).get("hits")

    assert rows and all(r.get("reranked") for r in rows)
    assert [c["op"] for c in client.calls] == ["rerank"]
    assert "deadline" in client.calls[0], "the frame carried no deadline"
    assert not [w for w in ws if "rerank" in w], ws


def test_the_scan_bundle_leg_keeps_bm25_order_and_says_why(monkeypatch, capsys):
    """`scan-prompt`'s leg goes through `context._rerank_bodied`. A skip there
    must not be swallowed — the hook's stderr is a log channel."""
    from refmatrix import context as ctx

    hits = [(1, 0.9), (2, 0.8), (3, 0.7)]

    class _S:
        def get_entity_by_id(self, eid):
            return type("E", (), {"kind": "memory"})()

    monkeypatch.setattr("refmatrix.embedder.extract_text_for_entity",
                        lambda s, eid, kind: "x" * 400)
    monkeypatch.setattr(rr, "collect_rerank_docs",
                        lambda store, h, **kw: ([(e, "x" * 400) for e, _ in h],
                                                [], []))
    client = _StubClient({"cost_s_per_doc": 5.0, "queue_depth": 3})
    reranker = rr.RemoteReranker(client, budget_s=1.0)

    out = ctx._rerank_bodied(_S(), reranker, "q", list(hits))
    assert out == hits, "a skipped rerank must leave retrieval order alone"
    assert client.calls == []
    assert "rerank skipped" in capsys.readouterr().err


def test_the_budget_is_anchored_before_the_probe(monkeypatch):
    """ch-bsd plan-12 #m-1: `shared_reranker` probes, THEN built the reranker,
    which started a fresh budget after the probe had spent part of it — so the
    leg could outlive the caller's deadline by the probe's length."""
    monkeypatch.setattr(rr, "rerank_enabled", lambda: True)
    monkeypatch.setattr(rr, "rerank_available", lambda: True)

    class _SlowProbe(_StubClient):
        def __init__(self, role, **kw):
            super().__init__({"cost_s_per_doc": 0.1, "queue_depth": 0})

        def info(self, *, timeout=None):
            time.sleep(0.3)               # the probe costs part of the budget
            return self._info

    from refmatrix import modelsrv
    monkeypatch.setattr(modelsrv, "shared_enabled", lambda: True)
    monkeypatch.setattr(modelsrv, "shared_available", lambda timeout=0.5: True)
    monkeypatch.setattr(modelsrv, "SharedWorkerClient", _SlowProbe)

    t0 = time.time()
    r = rr.shared_reranker(timeout=5.0, probe_timeout=1.0)
    assert r is not None
    # the deadline counts from before the probe, not from after it
    assert r._deadline <= t0 + 5.0 + 0.05
    assert r._deadline < time.time() + 5.0 - 0.2


def test_the_queue_is_counted_across_a_cold_model_load(monkeypatch):
    """ch-bsd plan-12 r2: `_worker()` holds the server lock while it creates
    the client and runs the version handshake, and a COLD load blocks there for
    6-33 s. Counting the queue after that section reported 0 with two callers
    ahead — the same off-by-an-instant as #b-1, one scope out."""
    import socket
    import threading

    from refmatrix import modelsrv
    from refmatrix.subproc import recv_frame, send_frame

    loading = threading.Event()
    release = threading.Event()

    class _ColdWorker:
        def __init__(self, *a, **kw):
            loading.set()
            release.wait(5)               # the model load

        def call(self, op, payload=None, *, blob=None, timeout=None):
            return ({"ok": True, "model": "stub", "cost_s_per_doc": 0.2}, b"")

        def info(self):
            return {"version": None}

        def close(self, *, timeout=0.0):
            pass

    srv = modelsrv.ModelServer()
    monkeypatch.setattr(modelsrv, "WorkerClient", _ColdWorker)

    answers: dict = {}

    def _client(key: str, req: dict):
        a, b = socket.socketpair()
        threading.Thread(target=srv._handle, args=(a,), daemon=True).start()
        rw = b.makefile("rwb")
        send_frame(rw, req)
        hdr, _ = recv_frame(rw)
        answers[key] = hdr
        b.close()

    threads = [threading.Thread(
        target=_client, args=(f"r{i}", {"role": "rerank", "op": "rerank",
                                        "query": "q", "docs": ["a"]}),
        daemon=True) for i in range(2)]
    threads[0].start()
    assert loading.wait(5), "the cold load never started"
    threads[1].start()
    time.sleep(0.2)
    t3 = threading.Thread(target=_client,
                          args=("info", {"role": "rerank", "op": "info"}),
                          daemon=True)
    t3.start()
    time.sleep(0.2)
    release.set()
    for th in (*threads, t3):
        th.join(5)

    assert answers["info"]["queue_depth"] == 2, answers["info"]


def test_a_failure_in_worker_creation_never_drops_a_healthy_client(monkeypatch):
    """ch-bsd plan-12 r3: `_drop_worker(worker=None)` means "drop the CURRENT
    one" — its guard is `if worker is not None and cur is not worker: return`.
    So passing an unbound `w` would close the role's live client, which is the
    incident commented beside it. And `_pending` must still drain."""
    import socket
    import threading

    from refmatrix import modelsrv
    from refmatrix.subproc import recv_frame, send_frame

    closed: list = []

    class _Healthy:
        def call(self, op, payload=None, *, blob=None, timeout=None):
            return ({"ok": True}, b"")

        def close(self, *, timeout=0.0):
            closed.append("healthy")

    srv = modelsrv.ModelServer()
    healthy = _Healthy()
    srv._clients["rerank"] = healthy
    monkeypatch.setattr(srv, "_worker",
                        lambda role: (_ for _ in ()).throw(BrokenPipeError("boom")))

    a, b = socket.socketpair()
    threading.Thread(target=srv._handle, args=(a,), daemon=True).start()
    rw = b.makefile("rwb")
    send_frame(rw, {"role": "rerank", "op": "rerank", "query": "q", "docs": ["a"]})
    hdr, _ = recv_frame(rw)
    b.close()

    assert hdr["ok"] is False
    assert closed == [], "a creation failure closed the role's healthy client"
    assert srv._clients.get("rerank") is healthy
    assert srv._pending.get("rerank", 0) == 0, "the queue count must still drain"
