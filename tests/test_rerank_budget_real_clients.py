"""ch-bsd r10 #b-1 / #s-2: a budgeted rerank is a bound on the CALLER, proven on
the REAL client classes.

r9's remedy bounded the socket read and nothing else. r10 measured, on a real
`ModelServer` + `SharedWorkerClient` + `WorkerClient` over a stub model process:

- S2: the daemon's own unbudgeted rerank (memory_recall shape) holds the ONE
  shared client's lock; a context op with a 1.0 s budget waited 3.80 s.
- Q2/Q3: on a private worker the socket timeout `close()`d the model process,
  the respawn clause retried with an expired deadline (WorkerError, spawns
  1 -> 2), and the next op paid the cold load through an unbounded `info()`:
  6.01 s on a 3.0 s budget.
- S3b (#s-2): the "fresh" queue depth was read THROUGH the worker's lock, so
  it waited behind the very rerank it was predicting.

Every earlier budget test drove a fake `_Client` that implemented the timeout
itself and held no lock — which is why B3/B5/B7 survived. Only the model
process is a stub here (no model loads); its frame protocol, dequeue-deadline
drop, cold load and per-request scoring time are the real worker's shape.
"""
from __future__ import annotations

import os
import socket
import sys
import tempfile
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
import threading
import time
from pathlib import Path

import pytest

_STUB = r'''
import os, sys, time
sys.path.insert(0, sys.argv[1])
_OUT = os.fdopen(os.dup(1), "wb"); os.dup2(2, 1)
_IN = os.fdopen(os.dup(0), "rb")
from refmatrix.subproc import recv_frame, send_frame
D = sys.argv[2]; LOAD_S = float(sys.argv[3])
with open(os.path.join(D, "spawns"), "a") as fh:
    fh.write(f"{os.getpid()}\n")
loaded = False; ema = None; scored = 0
while True:
    try:
        req, blob = recv_frame(_IN)
    except EOFError:
        sys.exit(0)
    op = req.pop("op", ""); req.pop("role", None)
    dl = req.pop("deadline", None)
    if dl is not None and time.time() > float(dl):
        send_frame(_OUT, {"ok": False,
                          "error": f"deadline expired {time.time()-float(dl):.2f}s ago; not scored"})
        continue
    if op == "ping":
        send_frame(_OUT, {"ok": True}); continue
    if op == "info" and loaded and os.path.exists(os.path.join(D, "slowinfo")):
        time.sleep(float(open(os.path.join(D, "slowinfo")).read()))
    if op == "info" and loaded and os.path.exists(os.path.join(D, "failinfo")):
        send_frame(_OUT, {"ok": False, "error": "RuntimeError: info broke"}); continue
    if os.path.exists(os.path.join(D, "fail")):
        send_frame(_OUT, {"ok": False,
                          "error": "ModelNotCached: model 'stub/ce' is not in the local cache"})
        continue
    if not loaded:
        with open(os.path.join(D, "loads"), "a") as fh:
            fh.write("1\n")
        while os.path.exists(os.path.join(D, "hold_load")):
            time.sleep(0.01)                    # a load the TEST holds (29.4 R3 class C)
        time.sleep(LOAD_S); loaded = True
    if op == "info":
        send_frame(_OUT, {"ok": True, "model": "stub/ce", "cost_s_per_doc": ema,
                          "scored_docs": scored}); continue
    rr = float(open(os.path.join(D, "rr_s")).read().strip() or "0")
    docs = req.get("docs") or []
    with open(os.path.join(D, "rr_in"), "a") as fh:
        fh.write("1\n")
    while os.path.exists(os.path.join(D, "hold_rr")):
        time.sleep(0.01)                        # a rerank the TEST holds (29.4 R3 class C)
    t0 = time.time(); time.sleep(rr)
    if docs:
        pd = (time.time() - t0) / len(docs)
        ema = pd if ema is None else 0.3 * pd + 0.7 * ema
        scored += len(docs)
    send_frame(_OUT, {"ok": True, "scores": [0.0] * len(docs),
                      "cost_s_per_doc": ema, "scored_docs": scored})
'''

_SRC = str(Path(__file__).resolve().parents[1] / "src")


@pytest.fixture
def stub(monkeypatch):
    """Short root (macOS sun_path), a stub worker script, and a hub socket
    path INSIDE it — nothing here can reach the live ~/.refmatrix/models.sock."""
    root = Path(rmx_sandbox.short_root("rmxb"))
    (root / "w.py").write_text(_STUB)
    (root / "rr_s").write_text("0.05")
    (root / "spawns").write_text("")
    (root / "loads").write_text("")
    monkeypatch.setenv("RMX_MODEL_SOCK", str(root / "m.sock"))

    class S:
        dir = root

        @staticmethod
        def rr(seconds: float) -> None:
            (root / "rr_s").write_text(str(seconds))

        @staticmethod
        def spawns() -> int:
            return len((root / "spawns").read_text().split())

        @staticmethod
        def loads() -> int:
            return len((root / "loads").read_text().split())

        @staticmethod
        def reranks_in() -> int:
            p = root / "rr_in"
            return len(p.read_text().split()) if p.exists() else 0

        @staticmethod
        def hold(what: str) -> None:
            """Hold the stub's `load` or `rr` on a file the test owns, until `release`."""
            (root / f"hold_{what}").write_text("")

        @staticmethod
        def release(what: str) -> None:
            (root / f"hold_{what}").unlink(missing_ok=True)

        @staticmethod
        def argv(load_s: float = 0.2) -> list[str]:
            return [sys.executable, str(root / "w.py"), _SRC, str(root), str(load_s)]

    yield S
    import shutil
    shutil.rmtree(root, ignore_errors=True)


# 29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): "skipped at once" bounds (`wall < 0.3`) become
# ordering checks. The worker is held on a file the test owns (`stub.hold`), the budget is ten
# times the hang guard, and the call runs on a thread the test waits for under the hang guard:
# a call that returns at all returned while the worker was held, without spending its budget.
from tests.timing import HANG_GUARD_S, wait_for

FAR_BUDGET_S = 10 * HANG_GUARD_S


def _attempt_while_held(view, docs=("a", "b", "c")) -> str:
    box: dict = {}
    th = threading.Thread(target=lambda: box.setdefault("r", _attempt(view, docs)), daemon=True)
    th.start()
    wait_for(lambda: "r" in box, what="the budgeted call to return while the worker is held")
    return box["r"][1]


def _attempt(view, docs=("a", "b", "c")):
    from refmatrix.reranker import RerankSkipped
    t0 = time.time()
    try:
        view.score("why does the daemon die", list(docs))
        out = "scored"
    except RerankSkipped as exc:
        out = f"skipped: {exc}"
    except Exception as exc:  # noqa: BLE001 — the outcome IS the assertion
        out = f"{type(exc).__name__}: {exc}"
    return time.time() - t0, out


@pytest.fixture
def hub(stub, monkeypatch):
    """A REAL ModelServer whose role workers are REAL WorkerClients over the
    stub argv, and the daemon's REAL long-lived SharedWorkerClient."""
    from refmatrix import modelsrv, subproc

    argv = stub.argv()

    class _StubWC(subproc.WorkerClient):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            super().__init__(role, **kw)

    monkeypatch.setattr(modelsrv, "WorkerClient", _StubWC)
    srv = modelsrv.ModelServer()
    assert srv.start()
    daemon_client = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
    daemon_client.info(timeout=5.0)              # Daemon._model_client's probe
    yield srv, daemon_client
    daemon_client.close()
    srv.stop()


# ---- #b-1, shared worker ---------------------------------------------------

def test_the_daemons_own_unbudgeted_rerank_does_not_hold_a_budgeted_view(stub, hub):
    """S2: memory_recall's rerank on the daemon's ONE client must not make a
    budgeted context view wait for the client's lock."""
    from refmatrix.reranker import RemoteReranker

    _srv, client = hub
    base = RemoteReranker(client)
    stub.rr(2.5)
    th = threading.Thread(target=lambda: _attempt(base))
    th.start()
    time.sleep(0.3)
    wall, out = _attempt(base.with_budget(0.8))
    th.join()
    assert out.startswith("skipped"), out
    assert wall < 1.2, f"budget 0.8 s, waited {wall:.2f} s behind the client lock"


def test_the_queue_estimate_is_answered_while_the_worker_is_busy(stub, hub):
    """#s-2 / S3b: the hub must answer the cost header WITHOUT the worker lock,
    so a pool that cannot fit behind a busy worker is skipped at once instead
    of after the whole budget."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    _srv, client = hub
    base = RemoteReranker(client)
    stub.rr(0.6)
    assert _attempt(base)[1] == "scored"          # seeds ~0.2 s/doc
    # 29.4 R3 class C: `wall < 0.6` is an ordering check. The other rerank is held on the
    # worker by the test; the estimate must answer "queued" WHILE it is held. A header that
    # waited on the worker lock would time out and read the worker as cold, not queued.
    stub.hold("rr")
    other = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
    th = threading.Thread(target=lambda: _attempt(RemoteReranker(other)))
    th.start()
    try:
        wait_for(lambda: stub.reranks_in() >= 2, what="the other rerank to reach the worker")
        _wall, out = _attempt(base.with_budget(2.5), docs=["d"] * 20)
        assert th.is_alive(), "the held rerank finished before the estimate answered"
    finally:
        stub.release("rr")
        th.join()
        other.close()
    assert out.startswith("skipped") and "queued" in out, out


def test_a_cold_hub_worker_is_skipped_not_loaded_inside_the_budget(stub, monkeypatch):
    """A budget is no place to pay a cold model load (6-33 s on the real hub)."""
    from refmatrix import modelsrv, subproc
    from refmatrix.reranker import RemoteReranker

    argv = stub.argv(load_s=0.1)

    class _StubWC(subproc.WorkerClient):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            super().__init__(role, **kw)

    monkeypatch.setattr(modelsrv, "WorkerClient", _StubWC)
    srv = modelsrv.ModelServer()
    assert srv.start()
    stub.hold("load")                   # 29.4 R3 class C: the cold load is the test's to end
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        out = _attempt_while_held(RemoteReranker(c).with_budget(FAR_BUDGET_S))
        c.close()
    finally:
        stub.release("load")
        srv.stop()
    assert out.startswith("skipped") and "cold" in out, out


# ---- #b-1, private worker --------------------------------------------------

def test_a_busy_private_worker_is_skipped_not_waited_on(stub):
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    try:
        base = RemoteReranker(wc)
        base.model_name                              # Daemon._reranker(): loads
        stub.rr(2.5)
        th = threading.Thread(target=lambda: _attempt(base))
        th.start()
        time.sleep(0.3)
        wall, out = _attempt(base.with_budget(0.8))
        th.join()
    finally:
        wc.close()
    assert out.startswith("skipped") and "busy" in out, out
    assert wall < 1.2, wall
    assert stub.spawns() == 1


def test_a_slow_private_rerank_finishes_and_keeps_the_worker(stub):
    """Q2/Q3: a timeout on a private pipe KILLS the model. The budget must
    never do that: a started forward pass finishes, the overrun is recorded,
    and the next op does not pay a cold load."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=1.5))
    try:
        base = RemoteReranker(wc)
        base.model_name
        stub.rr(1.2)
        view = base.with_budget(0.8)
        wall, out = _attempt(view, docs=["a"])
        assert out == "scored", out
        assert view.overrun_s and view.overrun_s > 0.2, view.overrun_s
        stub.rr(0.05)
        # one doc: the EMA now says 1.2 s/doc, and 1.2 s fits in 3.0 s
        wall2, out2 = _attempt(base.with_budget(3.0), docs=["a"])
    finally:
        wc.close()
    assert stub.spawns() == 1, "the budget killed the private model process"
    # 29.4 R3 class C (T0.3 + 29.4c): `wall2 < 0.6` stood for "the next op does not pay a cold
    # load"; that is the single load asserted here, so the clock is dropped.
    assert stub.loads() == 1
    assert out2 == "scored", out2


def test_a_cold_private_worker_is_skipped_without_spawning(stub, monkeypatch):
    """bug-190 (T0.3, ruling L164, 2026-11-15): under suite load this failed `spawns == 1`.
    The harness's captures from 22 of 26 PASSING base trials show why: every spawn came from the
    background `_warm` thread that the cold skip starts by design (r11 #b-1), and the test read
    the stub's `spawns` file in a race with it (`close()` does not retire, so the warm could
    spawn after it). What the test claims is that the BUDGETED CALL does not spawn: so every
    spawn is recorded with its thread and stack (a wrapper that calls the real `_spawn`
    through), the assertion is "no spawn on the caller's thread", and the client is retired at
    the end, so the designed background warm can neither respawn after the test nor leave a
    stub process behind. The old `wall < 0.3` (29.4 R3 class C) is dropped: the outcome it
    stood for, no spawn on the skip path, is the assertion. R3.4: a failure names every spawn's
    thread and stack."""
    import traceback

    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    caller = threading.get_ident()
    spawns: list = []
    real_spawn = subproc.WorkerClient._spawn

    def recording_spawn(self):
        t = threading.current_thread()
        spawns.append((t.ident, t.name, "".join(traceback.format_stack(limit=25)[:-1])))
        return real_spawn(self)

    monkeypatch.setattr(subproc.WorkerClient, "_spawn", recording_spawn)
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=3.0))
    try:
        _wall, out = _attempt(RemoteReranker(wc).with_budget(2.0))
    finally:
        wc.retire()
    assert out.startswith("skipped") and "cold" in out, out
    on_caller = [sp for sp in spawns if sp[0] == caller]
    assert not on_caller, (
        f"bug-190: the cold skip path spawned a worker on the caller's thread "
        f"({len(on_caller)} of {len(spawns)} recorded spawn(s)); every spawn, thread and stack:\n"
        + "\n---\n".join(f"[{name}{' = caller' if ident == caller else ''}]\n{stack}"
                          for ident, name, stack in spawns))


def test_an_evicted_private_worker_reads_as_cold(stub):
    """`evict_if_idle` closes the process; a header cached before that must not
    make the next budgeted call look warm and pay the respawn's load."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=2.0))
    try:
        base = RemoteReranker(wc)
        base.model_name
        assert wc.evict_if_idle(0.0)
        # 29.4 R3 class C (T0.3 + 29.4c): `wall < 0.3` is an ordering check. Any respawn's load
        # is held by the test, and the budget is far past the hang guard: the call returns
        # "cold" while no load can finish, so it paid none.
        stub.hold("load")
        try:
            out = _attempt_while_held(base.with_budget(FAR_BUDGET_S))
            assert not wc.info(nowait=True).get("model"), "the evicted worker read as warm"
        finally:
            stub.release("load")
    finally:
        wc.close()
    assert out.startswith("skipped") and "cold" in out, out


def test_the_private_header_tracks_the_cost_of_real_calls(stub):
    """The private estimate is read from the client's header, never from a
    blocking probe, so every rerank reply must refresh its cost."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    try:
        base = RemoteReranker(wc)
        base.model_name
        assert wc.info(nowait=True).get("cost_s_per_doc") is None
        stub.rr(0.4)
        _attempt(base, docs=["a", "b"])
        cost = wc.info(nowait=True).get("cost_s_per_doc")
    finally:
        wc.close()
    assert cost is not None and cost == pytest.approx(0.2, abs=0.08), cost


# ---- the budget's own arithmetic, on a real SharedWorkerClient -------------

class _RawHub:
    """A raw unix-socket peer speaking the frame protocol, for the two shapes
    a real hub cannot be made to produce on demand: a slow header and a
    worker-side deadline refusal. The CLIENT under test is real."""

    def __init__(self, path: Path, *, info_delay=0.0, rerank_reply=None):
        self.frames: list[dict] = []
        self.connections = 0
        self.hangups = 0       # client closed before a reply could be written
        self._info_delay = info_delay
        self._rerank_reply = rerank_reply
        self._srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self._srv.bind(str(path))
        self._srv.listen(8)
        self._srv.settimeout(0.2)
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._serve, daemon=True)
        self._t.start()

    def _serve(self):
        from refmatrix.subproc import recv_frame, send_frame
        while not self._stop.is_set():
            try:
                conn, _ = self._srv.accept()
            except (socket.timeout, OSError):
                continue
            self.connections += 1

            def one(c=conn):
                rw = c.makefile("rwb")
                while True:
                    try:
                        req, _ = recv_frame(rw)
                    except Exception:
                        return
                    self.frames.append(req)
                    if req.get("op") == "info":
                        time.sleep(self._info_delay)
                        reply = {"ok": True, "model": "stub/ce",
                                 "cost_s_per_doc": None, "queue_depth": 0}
                    elif self._rerank_reply is not None:
                        reply = self._rerank_reply
                    else:
                        continue       # never answer a rerank
                    try:
                        send_frame(rw, reply)
                    except OSError:
                        # the client gave up (budget) and closed the socket
                        self.hangups += 1
                        return
            threading.Thread(target=one, daemon=True).start()

    def close(self):
        self._stop.set()
        self._srv.close()


def test_a_spent_budget_sends_nothing(stub):
    """B5: a caller already past its deadline must not put a frame on the wire."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker, RerankSkipped

    raw = _RawHub(stub.dir / "m.sock")
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        view = RemoteReranker(c, deadline=time.time() - 0.5)
        with pytest.raises(RerankSkipped):
            view.score("q", ["a", "b"])
        c.close()
    finally:
        raw.close()
    assert raw.frames == [] and raw.connections == 0, raw.frames


def test_the_socket_gets_what_is_left_after_the_header_not_the_whole_budget(stub):
    """B7: a 0.5 s header on a 1.0 s budget leaves 0.5 s for the rerank."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    raw = _RawHub(stub.dir / "m.sock", info_delay=0.5)
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        wall, out = _attempt(RemoteReranker(c).with_budget(1.0))
        c.close()
    finally:
        raw.close()
    assert out.startswith("skipped"), out
    assert wall < 1.2, f"budget 1.0 s, took {wall:.2f} s"


def test_a_worker_side_deadline_refusal_is_a_skip_not_an_error(stub):
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    raw = _RawHub(stub.dir / "m.sock", rerank_reply={
        "ok": False, "error": "WorkerError: deadline expired 0.10s ago; not scored"})
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        _wall, out = _attempt(RemoteReranker(c).with_budget(2.0))
        c.close()
    finally:
        raw.close()
    assert out.startswith("skipped") and "deadline" in out, out


# ---- the worker's half of the contract ------------------------------------

def test_the_rerank_reply_carries_the_workers_cost():
    from refmatrix.embed_worker import _RerankRole

    class _RR:
        model_name = "stub/ce"

        def score(self, q, docs):
            time.sleep(0.05)
            return [0.0] * len(docs)

    role = object.__new__(_RerankRole)
    role._rr = _RR()
    role._ema = None
    role._scored_docs = 0
    hdr, _ = role.handle("rerank", {"query": "q", "docs": ["a", "b"]}, b"")
    assert hdr["cost_s_per_doc"] == pytest.approx(0.025, abs=0.02)
    assert hdr["scored_docs"] == 2


# ---- the surface: an overrun is said, not swallowed ------------------------

def test_a_recorded_overrun_reaches_the_answers_warnings(monkeypatch):
    """The private path lets a started forward pass finish; the answer must
    say it ran over, or the overrun is the silent kind of bound."""
    from refmatrix import context as ctx
    import refmatrix.embedder as embmod
    import refmatrix.reranker as rmod

    class _Ent:
        kind = "doc"

    class _S:
        def get_entity_by_id(self, eid):
            return _Ent()

    class _RR:
        overrun_s = 0.7

    # the boundary: entity text and the scorer's I/O; `_rerank_bodied` is real
    monkeypatch.setattr(embmod, "extract_text_for_entity", lambda s, eid, kind: "x" * 400)
    monkeypatch.setattr(rmod, "rerank_entity_hits", lambda s, rr, q, subset, k: list(subset))
    warnings: list[str] = []
    ctx._rerank_bodied(_S(), _RR(), "q", [(1, 1.0), (2, 0.5)], warnings)
    assert any("overran" in w and "0.7" in w for w in warnings), warnings


@pytest.mark.filterwarnings("error::pytest.PytestUnhandledThreadExceptionWarning")
def test_a_header_that_eats_the_budget_sends_no_rerank(stub):
    """When the cost header alone outlasts the budget, nothing is left to
    score with; a rerank frame then is a request the caller has already
    abandoned, which the worker would still queue. The probe is bounded by
    the remaining budget, so such a header times out and reads as cold —
    which is why the explicit "spent on the cost header" guard is an
    equivalent mutant (F16 in r10-remedy-mutations.log); it stays for timing
    jitter between the probe's end and the deadline."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    raw = _RawHub(stub.dir / "m.sock", info_delay=0.9)
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        _wall, out = _attempt(RemoteReranker(c).with_budget(0.8))
        c.close()
        time.sleep(0.3)        # let a stray frame land before counting
    finally:
        raw.close()
    assert out.startswith("skipped"), out
    assert [f.get("op") for f in raw.frames] == ["info"], raw.frames
    # the budget path gave up and closed the connection while the stub slept
    assert raw.hangups >= 1, raw.hangups



# ---- ch-bsd r11 #b-1: a private worker does not stay cold ------------------

def _until(pred, timeout=6.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pred():
            return True
        time.sleep(0.05)
    return False


def test_a_respawned_private_worker_is_warm_again_after_any_real_call(stub):
    """r11 #b-1: `close()`/`_spawn()` clear the header and nothing refilled it,
    so after ONE jetsam respawn every budgeted rerank skipped as "cold" while
    the unbudgeted recall reranks kept the model loaded and serving."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    try:
        base = RemoteReranker(wc)
        base.model_name
        wc._proc.kill()
        wc._proc.wait()
        stub.rr(0.05)
        assert _attempt(base)[1] == "scored"            # respawns: the jetsam case
        assert stub.spawns() == 2
        outs = [_attempt(base.with_budget(2.0))[1] for _ in range(3)]
    finally:
        wc.close()
    assert outs == ["scored"] * 3, outs


def test_a_cold_private_worker_warms_in_the_background_then_scores(stub):
    """Nothing but budgeted callers: the first skips as cold AND starts one
    warmup; once it lands, budgeted reranks score."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.5))
    try:
        rr = RemoteReranker(wc)
        first = _attempt(rr.with_budget(1.0))
        _attempt(rr.with_budget(1.0))                     # a second skip starts no second load
        assert _until(lambda: wc.info(nowait=True).get("model")), "never warmed"
        later = _attempt(rr.with_budget(2.0))
    finally:
        wc.close()
    assert first[1].startswith("skipped") and "cold" in first[1], first
    assert later[1] == "scored", later
    assert stub.spawns() == 1 and stub.loads() == 1


def test_a_failing_warmup_is_named_by_the_skip(stub):
    """r6 #s-2's rule on the new path: a ModelNotCached is an operator action;
    the cold skip must carry it, not only `rmxd.log`."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    (stub.dir / "fail").write_text("1")
    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    try:
        rr = RemoteReranker(wc)
        _attempt(rr.with_budget(1.0))
        assert _until(lambda: wc.warm_error is not None), "warm never reported"
        out = _attempt(rr.with_budget(1.0))[1]
    finally:
        wc.close()
    assert "cold" in out and "ModelNotCached" in out, out


def test_the_daemons_reranker_never_loads_a_cold_private_model(stub, monkeypatch):
    """r11 #b-1, second route: after an idle eviction `_op_context` rebuilds
    the reranker BEFORE its budget starts, and `model_name` paid the full cold
    load there. A cold private worker warms in the background instead."""
    import threading as _th

    from refmatrix import reranker as rmod
    from refmatrix import subproc
    from refmatrix.daemon import Daemon

    monkeypatch.setattr(rmod, "rerank_available", lambda: True)
    d = object.__new__(Daemon)
    d._log = lambda *a, **k: None
    d._worker_lock = _th.Lock()
    d._reranker_inst = None
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.1))
    d._rerank_worker = wc
    # 29.4 R3 class C (T0.3 + 29.4c): `wall < 0.5` is an ordering check. The load is held by
    # the test, so `_reranker()` returning at all (under the hang guard) means it did not pay
    # the load; the worker is still cold when it returns.
    stub.hold("load")
    try:
        box: dict = {}
        th = threading.Thread(target=lambda: box.setdefault("r", d._reranker()), daemon=True)
        th.start()
        wait_for(lambda: "r" in box, what="_reranker() to return while the load is held")
        r = box["r"]
        assert r is not None
        assert not wc.info(nowait=True).get("model"), "the model loaded before the test let it"
        stub.release("load")
        assert _until(lambda: wc.info(nowait=True).get("model")), "never warmed"
        assert _attempt(r.with_budget(2.0))[1] == "scored"
    finally:
        wc.close()


# ---- ch-bsd r11 #m-1: K2 / K3 / K7 ----------------------------------------

def test_a_cold_hub_role_warms_once_and_then_scores(stub, monkeypatch):
    """K2: the cold `nowait` answer must start the hub's warmup — and only one
    (K3), however many budgeted reads ask while it loads."""
    from refmatrix import modelsrv, subproc
    from refmatrix.reranker import RemoteReranker

    argv = stub.argv(load_s=0.6)

    class _StubWC(subproc.WorkerClient):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            super().__init__(role, **kw)

    monkeypatch.setattr(modelsrv, "WorkerClient", _StubWC)
    srv = modelsrv.ModelServer()
    assert srv.start()
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        rr = RemoteReranker(c)
        firsts = [_attempt(rr.with_budget(1.0))[1] for _ in range(4)]
        assert _until(lambda: (srv._clients.get("rerank") is not None
                               and srv._clients["rerank"].info(nowait=True).get("model")))
        later = _attempt(rr.with_budget(2.0))[1]
        c.close()
    finally:
        srv.stop()
    assert all(f.startswith("skipped") for f in firsts), firsts
    assert later == "scored", later
    assert stub.spawns() == 1 and stub.loads() == 1, (stub.spawns(), stub.loads())


class _EofProxy:
    """A unix socket that forwards every connection to the real hub socket and records, per
    connection, when the CLIENT side reached EOF: what the hub's handler thread sees when a
    client closes. Fake process boundary in front of the real ModelServer, registered in
    workflow/test_mock_registry.md."""

    def __init__(self, path, upstream):
        self.upstream = str(upstream)
        self.srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.srv.bind(str(path))
        self.srv.listen(8)
        self.conns: list = []          # one threading.Event per accepted connection: EOF seen
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            up = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            up.connect(self.upstream)
            eof = threading.Event()
            self.conns.append(eof)
            threading.Thread(target=self._pump, args=(c, up, eof), daemon=True).start()
            threading.Thread(target=self._pump, args=(up, c, None), daemon=True).start()

    @staticmethod
    def _pump(src, dst, eof):
        try:
            while True:
                b = src.recv(65536)
                if not b:
                    break
                dst.sendall(b)
        except OSError:
            pass
        finally:
            if eof is not None:
                eof.set()
            for x in (src, dst):
                try:
                    x.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def close(self):
        self.srv.close()


def test_a_budgeted_view_closes_its_forked_connection(stub, hub):
    """K7: a fork per request that is never closed is a socket (and a hub handler thread)
    leaked per context op. Seen at the hub side: every connection the budgeted view opened has
    reached EOF from the client once the call returned. The proxy's wait is a hang guard: a
    connection still open after it is the leak."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    _srv, client = hub
    real = str(modelsrv.model_sock_path())
    proxy = _EofProxy(stub.dir / "p.sock", real)
    os.environ["RMX_MODEL_SOCK"] = str(stub.dir / "p.sock")
    try:
        view = RemoteReranker(client).with_budget(2.0)
        assert view._client is not client
        assert _attempt(view)[1] == "scored"
        assert proxy.conns, "the budgeted view never reached the hub"
        still_open = [i for i, eof in enumerate(proxy.conns) if not eof.wait(10.0)]
        assert still_open == [], (
            f"the forked connection was left open: {len(still_open)} of {len(proxy.conns)} "
            f"connection(s) never reached EOF at the hub side")
    finally:
        os.environ["RMX_MODEL_SOCK"] = real
        proxy.close()


def test_concurrent_cold_skips_start_one_warm_thread(stub):
    """G5: every budgeted read on a cold worker asks for a warmup; one thread
    loads, the rest must not pile up behind the worker lock."""
    import threading as _th

    from refmatrix import subproc

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=1.0))
    try:
        for _ in range(5):
            wc.warm_async()
        warmers = [t for t in _th.enumerate() if t.name == "rmx-warm-rerank"]
        assert len(warmers) == 1, len(warmers)
        assert _until(lambda: wc.info(nowait=True).get("model"))
    finally:
        wc.close()


def test_an_unprobed_view_asks_the_worker_nothing_after_scoring(stub):
    """G7: the model name comes from the header the budget already read. Asked
    after scoring, `model_name` was a worker-bound `info` outside every bound."""
    from refmatrix import modelsrv
    from refmatrix.reranker import RemoteReranker

    raw = _RawHub(stub.dir / "m.sock", rerank_reply={"ok": True, "scores": [0.0, 0.0]})
    try:
        c = modelsrv.SharedWorkerClient("rerank", timeout=45.0)
        out = _attempt(RemoteReranker(c).with_budget(2.0), docs=["a", "b"])[1]
        c.close()
        time.sleep(0.2)
    finally:
        raw.close()
    assert out == "scored", out
    assert [(f.get("op"), bool(f.get("nowait"))) for f in raw.frames] == \
        [("info", True), ("rerank", False)], raw.frames



# ---- ch-bsd r12 #s-1: a retired client never respawns --------------------

def test_a_retired_client_neither_warms_nor_respawns(stub):
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    base = RemoteReranker(wc)
    base.model_name
    view = base.with_budget(1.0)                    # built before the swap
    wc.retire()
    out = _attempt(view)[1]
    time.sleep(0.6)                                 # a warm thread would have spawned by now
    with pytest.raises(subproc.WorkerError, match="retired"):
        wc.call("rerank", {"query": "q", "docs": ["a"]})
    assert out.startswith("skipped"), out
    assert stub.spawns() == 1, f"a retired client spawned {stub.spawns() - 1} more"


def test_adoption_retires_the_private_worker(stub, hub, monkeypatch):
    """The op in flight across `_maybe_adopt_shared` held the private client;
    its cold skip's `warm_async()` spawned a model process nothing tracked."""
    import threading as _th

    from refmatrix import subproc
    from refmatrix.daemon import Daemon

    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    wc.info()
    d = object.__new__(Daemon)
    d._log = lambda *a, **k: None
    d._worker_lock = _th.Lock()
    d._embed_worker = None
    d._embedder_inst = None
    d._rerank_worker = wc
    d._reranker_inst = None
    d._reprobe_next, d._reprobe_backoff = {}, {}
    assert "rerank" in d._maybe_adopt_shared(now=time.time())
    wc.warm_async()
    time.sleep(0.6)
    n = stub.spawns()
    d._rerank_worker.close()
    assert wc._retired and n == 2, (wc._retired, n)   # hub's own worker + ours, no third


def test_shutdown_retires_the_workers(stub):
    import threading as _th

    from refmatrix import subproc
    from refmatrix.daemon import Daemon

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    wc.info()
    d = object.__new__(Daemon)
    d._log = lambda *a, **k: None
    d._embed_worker = None
    d._rerank_worker = wc
    d._close_workers()
    wc.warm_async()
    time.sleep(0.6)
    assert wc._retired and stub.spawns() == 1


# ---- ch-bsd r12 #s-2: H1 / H3 / H11 / K3 --------------------------------

def test_a_failing_header_refill_does_not_fail_the_op(stub):
    """H1: the scoring op succeeded; a refill that fails is logged, not raised."""
    from refmatrix import subproc

    (stub.dir / "failinfo").write_text("1")
    logged: list[str] = []
    wc = subproc.WorkerClient("rerank", argv=stub.argv(), log=logged.append)
    try:
        hdr, _ = wc.call("rerank", {"query": "q", "docs": ["a", "b"]})
    finally:
        wc.close()
    assert hdr["scores"] == [0.0, 0.0]
    assert any("header refill" in m for m in logged), logged


def test_a_later_success_clears_the_warm_error(stub):
    """H3: a fixed ModelNotCached must not be named by the next cold episode."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    (stub.dir / "fail").write_text("1")
    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    try:
        wc.warm_async()
        assert _until(lambda: wc.warm_error is not None)
        (stub.dir / "fail").unlink()
        RemoteReranker(wc).score("q", ["a"])          # loads; the refill succeeds
        err = wc.warm_error
    finally:
        wc.close()
    assert err is None, err


def test_every_cold_episode_warms_again(stub):
    """H11: a warmup flag never reset means one warm per client lifetime; the
    second cold episode (an idle eviction) then stays cold for good."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.3))
    try:
        rr = RemoteReranker(wc)
        for episode in range(2):
            _attempt(rr.with_budget(1.0))
            assert _until(lambda: wc.info(nowait=True).get("model")), f"episode {episode}"
            assert wc.evict_if_idle(0.0)
    finally:
        wc.close()
    assert stub.loads() == 2


def test_the_hub_starts_one_warm_thread_per_role(stub, monkeypatch):
    """K3: counted as threads, not loads — a duplicate warm blocks on the
    worker's lock and then finds the header cached, so loads cannot see it."""
    import threading as _th

    from refmatrix import modelsrv, subproc

    argv = stub.argv(load_s=1.0)

    class _StubWC(subproc.WorkerClient):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            super().__init__(role, **kw)

    monkeypatch.setattr(modelsrv, "WorkerClient", _StubWC)
    srv = modelsrv.ModelServer()
    try:
        for _ in range(4):
            srv.warm(("rerank",))
        n = len([t for t in _th.enumerate() if t.name == "rmx-models-warm"])
        assert _until(lambda: srv._clients.get("rerank") is not None
                      and srv._clients["rerank"].info(nowait=True).get("model"))
    finally:
        srv.stop()
    assert n == 1, n


# ---- ch-bsd r12 #m-1 ------------------------------------------------------

def test_a_warming_worker_is_skipped_at_once(stub):
    """The warm thread holds the worker lock for the whole load; a budgeted
    caller must not spend its budget waiting on it to say "busy"."""
    from refmatrix import subproc
    from refmatrix.reranker import RemoteReranker

    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.1))
    # 29.4 R3 class C (T0.3 + 29.4c): `wall < 0.2` is an ordering check. The warm thread's load
    # is held by the test; a caller that waited on the worker lock could not return before the
    # test releases it, and the budget is far past the hang guard.
    stub.hold("load")
    try:
        rr = RemoteReranker(wc)
        _attempt(rr.with_budget(1.0))                  # starts the warm
        wait_for(lambda: stub.loads() >= 1, what="the warm thread to start the load")
        out = _attempt_while_held(rr.with_budget(FAR_BUDGET_S))
    finally:
        stub.release("load")
        wc.close()
    assert "warming" in out, out


def test_the_startup_warmup_really_loads(stub, monkeypatch):
    """`_start_embedder_warmup` logged "reranker warm in 0.0s" over a worker
    that had only started warming."""
    import threading as _th

    from refmatrix import reranker as rmod
    from refmatrix import subproc
    from refmatrix.daemon import Daemon

    monkeypatch.setattr(rmod, "rerank_available", lambda: True)
    d = object.__new__(Daemon)
    d._log = lambda *a, **k: None
    d._worker_lock = _th.Lock()
    d._reranker_inst = None
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.5))
    d._rerank_worker = wc
    try:
        d._reranker(load=True)
        warm = bool(wc.info(nowait=True).get("model"))
    finally:
        wc.close()
    assert warm and d._reranker_inst is not None


def test_a_worker_side_missing_extra_is_named_as_such():
    from refmatrix.daemon import _apply_rerank_safe
    from refmatrix.subproc import WorkerError

    class _RR:
        model_name = "x"

        def score(self, q, docs):
            raise WorkerError("ModuleNotFoundError: No module named 'sentence_transformers'")

    class _D:
        def _log(self, m):
            pass

        def _reranker(self):
            return _RR()

    warnings: list[str] = []
    _apply_rerank_safe(_D(), "q", ([(1, "a" * 300), (2, "b" * 300)], [], []), 2, warnings)
    assert any("dense extra missing" in w for w in warnings), warnings


def test_a_retired_client_starts_no_warm_thread(stub):
    """J2: `_ensure` would refuse the respawn anyway, but a thread that runs to
    record "retired" as a warmup FAILURE puts a false operator action on the
    next skip."""
    import threading as _th

    from refmatrix import subproc

    wc = subproc.WorkerClient("rerank", argv=stub.argv())
    wc.retire()
    wc.warm_async()
    alive = [t for t in _th.enumerate() if t.name == "rmx-warm-rerank"]
    time.sleep(0.3)
    assert alive == [] and wc.warm_error is None, (alive, wc.warm_error)



# ---- ch-bsd r13 #s-1: pinned through the code path, not the helper --------

def test_the_daemon_startup_warmup_loads_the_private_reranker(stub, monkeypatch):
    """L6: `_start_embedder_warmup` itself must load, not just `_reranker(load=True)`
    when a test calls it."""
    import threading as _th

    from refmatrix import reranker as rmod
    from refmatrix import subproc
    from refmatrix.daemon import Daemon

    monkeypatch.delenv("RMX_NO_EMBED_WARMUP", raising=False)
    monkeypatch.setattr(rmod, "rerank_available", lambda: True)
    monkeypatch.setattr(rmod, "rerank_enabled", lambda: True)
    logged: list[str] = []
    d = object.__new__(Daemon)
    d._log = logged.append
    d._worker_lock = _th.Lock()
    d._reranker_inst = None

    def _no_dense():
        raise ImportError("no [dense] here")

    d._embedder = _no_dense
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.5))
    d._rerank_worker = wc
    try:
        d._start_embedder_warmup()
        assert _until(lambda: not any(t.name == "rmx-embed-warm" for t in _th.enumerate()))
        warm = bool(wc.info(nowait=True).get("model"))
    finally:
        wc.close()
    line = next((m for m in logged if m.startswith("reranker warm in")), "")
    assert warm and d._reranker_inst is not None, logged
    assert line and float(line.split()[3].rstrip("s")) >= 0.4, line


def test_the_header_refill_has_its_own_bound(stub, monkeypatch):
    """L1: a refill that waits on a wedged header is bounded by
    REFILL_TIMEOUT_S, not by the op's whole (300 s) timeout."""
    from refmatrix import subproc

    monkeypatch.setattr(subproc, "REFILL_TIMEOUT_S", 0.3)
    (stub.dir / "slowinfo").write_text("3.0")
    logged: list[str] = []
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.1), log=logged.append)
    try:
        t0 = time.time()
        hdr, _ = wc.call("rerank", {"query": "q", "docs": ["a"]})
        wall = time.time() - t0
    finally:
        wc.close()
    assert hdr["scores"] == [0.0]
    assert wall < 1.5, f"the refill waited {wall:.2f} s"
    assert any("header refill" in m for m in logged), logged


# ---- T0.7 AC-7.2 (ch-bsd r13 #m-1): the writer-branch warning, through the context op ------

def test_a_context_answer_read_from_the_writer_names_both_causes(stub, tmp_path, monkeypatch):
    """R7.2 (T0.7 AC-7.2, 2026-11-29). When no read snapshot holds the asked partition,
    `_op_context` builds on the WRITER and answers unreranked, and the answer's warnings say
    so. The store cannot tell at that site why the snapshot lacked it, so the message names
    both causes: a partition created moments ago (inside the snapshot debounce), and a
    snapshot that is missing or unreadable (`536e8240` worded it; nothing pinned it).

    The branch is reached by a real state, never by patching `_read_with_fallback`: a real
    DuckDB store and its real snapshot file, then a partition created on the writer after the
    snapshot was taken. The reranker is the daemon's own (`Daemon._reranker`) over the stub
    private worker. A partition the snapshot holds is the control: its answer carries no such
    warning. M7.2 (drop one cause from the message) turns this red; no `src/` change precedes
    it, so that mutant run is its seen-failing record."""
    import threading as _th

    from refmatrix import reranker as rmod
    from refmatrix import subproc
    from refmatrix.daemon import Daemon, _op_context
    from refmatrix.store import Store

    monkeypatch.setattr(rmod, "rerank_available", lambda: True)
    monkeypatch.setenv("RMX_RERANK", "1")
    s = Store(tmp_path)
    s._connect()
    d = object.__new__(Daemon)
    d.root = tmp_path
    logged: list[str] = []
    d._log = logged.append
    d.store = s
    d._store_lock = _th.Lock()
    d._snapshot_lock = _th.Lock()
    d._last_snapshot_ts = 0.0
    d._snapshot_dirty = False
    d._snapshot_event = _th.Event()
    d._snapshot_stop = _th.Event()
    d._swap_gate = _th.Condition()
    d._read_inflight = 0
    d._active_slot = None
    d._worker_lock = _th.Lock()
    d._reranker_inst = None
    wc = subproc.WorkerClient("rerank", argv=stub.argv(load_s=0.05))
    d._rerank_worker = wc
    with s.with_partition("pa"):
        s.add_concept("snapshotted_only")
    s._conn.commit()
    d._snapshot_catalog(force=True)
    # Created on the writer after the snapshot: inside the debounce, no snapshot has it yet.
    with s.with_partition("fresh"):
        s.add_concept("fresh_only")
    s._conn.commit()
    try:
        control = _op_context(d, {"ref": "snapshotted_only", "format": "json",
                                  "partition": "pa", "grep_backstop": False})
        fresh = _op_context(d, {"ref": "fresh_only", "format": "json",
                                "partition": "fresh", "grep_backstop": False})
    finally:
        wc.close()
        s.close()
    assert any("partition 'fresh' is newer than the snapshot" in m for m in logged), logged
    msgs = [w for w in fresh.get("warnings", []) if "no read snapshot had this partition" in w]
    assert len(msgs) == 1, f"the writer-branch answer's warnings: {fresh.get('warnings')}"
    msg = msgs[0]
    assert "created moments ago" in msg, f"the debounce cause is not named: {msg!r}"
    assert "snapshot is missing or unreadable" in msg, f"the snapshot cause is not named: {msg!r}"
    assert "from the writer" in msg and "unreranked" in msg, msg
    assert not any("no read snapshot had this partition" in w
                   for w in control.get("warnings", [])), control.get("warnings")
