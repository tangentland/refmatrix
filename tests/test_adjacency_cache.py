"""CSR adjacency cache (0.64.1): per-write-batch caching of the PPR graph.

Equivalence: CSR duck-type must produce identical PPR mass to the dict.
Freshness: same contract as the BM25 caches — dropped at flush_fragments.
"""
from __future__ import annotations

import json

import pytest

from refmatrix.pagerank import (
    CSRAdjacency, build_adjacency, cached_adjacency,
)
from refmatrix.ppr import local_push_ppr
from refmatrix.store import Store


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    c1 = s.add_concept("alpha")
    c2 = s.add_concept("beta")
    d1 = s.upsert_entity(kind="doc", name="a.md", tldr="alpha doc")
    d2 = s.upsert_entity(kind="doc", name="b.md", tldr="beta doc")
    s.link("mentions", c1, d1, weight=2.0)
    s.link("mentions", c2, d1, weight=1.0)
    s.link("mentions", c2, d2, weight=3.0)
    yield s
    s.close()


def test_csr_ppr_mass_equals_dict_ppr_mass(store):
    adj = build_adjacency(store)
    csr = CSRAdjacency.from_dict(adj)
    seeds = {next(iter(adj)): 1.0}
    m_dict = local_push_ppr(adj, seeds, alpha=0.15, eps=1e-5)
    m_csr = local_push_ppr(csr, seeds, alpha=0.15, eps=1e-5)
    assert set(m_dict) == set(m_csr)
    for n in m_dict:
        assert m_dict[n] == pytest.approx(m_csr[n], rel=1e-9)


def test_cached_adjacency_hits_and_invalidates(store):
    a1 = cached_adjacency(store)
    a2 = cached_adjacency(store)
    assert a1 is a2                      # cache hit
    # write batch boundary drops it
    store.flush_fragments()
    a3 = cached_adjacency(store)
    assert a3 is not a1
    # a new edge is visible after the boundary
    c = store.add_concept("gamma")
    d = store.upsert_entity(kind="doc", name="c.md", tldr="gamma doc")
    store.link("mentions", c, d, weight=1.0)
    store.flush_fragments()
    a4 = cached_adjacency(store)
    assert d in a4 or c in a4


def test_cache_key_varies_by_params(store):
    a1 = cached_adjacency(store, link_weight=2.0)
    a2 = cached_adjacency(store, link_weight=3.0)
    assert a1 is not a2


def test_disk_tier_serves_a_fresh_process_stand_in(store):
    """A second Store instance (the one-shot CLI shape) must load the CSR
    from disk, not rebuild — and a write that grows facts.log must miss."""
    a1 = cached_adjacency(store)
    npz = store.root / "adjacency.cache.npz"
    assert npz.exists()
    s2 = Store(store.root)
    s2._connect()          # resolve the partition, as any real caller does
    try:
        a2 = cached_adjacency(s2)
        assert a2 is not a1
        assert len(a2) == len(a1)
        seeds = {next(iter(a1._index)): 1.0}
        m1 = local_push_ppr(a1, seeds, alpha=0.15, eps=1e-5)
        m2 = local_push_ppr(a2, seeds, alpha=0.15, eps=1e-5)
        assert m1.keys() == m2.keys()
    finally:
        s2.close()
    # grow the log -> disk key mismatch -> rebuild (and re-persist)
    c = store.add_concept("delta")
    d = store.upsert_entity(kind="doc", name="d.md", tldr="delta doc")
    store.link("mentions", c, d, weight=1.0)
    store.flush_fragments()
    a3 = cached_adjacency(store)
    assert d in a3 or c in a3


# ---- bug-499: the first context call after a write meets a warm adjacency ----------------

import os
import threading
from pathlib import Path

import rmx_sandbox
from tests.test_rerank_budget_real_clients import _SRC, _STUB
from tests.timing import wait_for

_GAMMA = ("The gamma subsystem coordinates the ingest queue and the snapshot writer, "
          "and it hands every finished batch to the reader that asked for it. ") * 2


def _snapshot_ident_of(root):
    st = (root / "catalog.read.duckdb").stat()
    return [st.st_ino, st.st_mtime_ns, st.st_size]


def _warm_meta(root):
    """The disk tier's meta once it is keyed by the snapshot file now on disk, else None."""
    import json
    try:
        meta = json.loads((root / "adjacency.cache.json").read_text())
        if meta["key"][-1] == ["snapshot", *_snapshot_ident_of(root)]:
            return meta
    except (OSError, ValueError, KeyError, IndexError):
        pass
    return None


@pytest.fixture(scope="module")
def model_hub():
    """A REAL ModelServer on a sandbox socket whose role workers are REAL WorkerClients over a
    stub model process (the `_STUB` of test_rerank_budget_real_clients: real frame protocol, no
    model load). The spawned daemon reaches it through RMX_MODEL_SOCK as it reaches the hub's
    shared worker, so its rerank leg runs for real. Registered in test_mock_registry.md."""
    import shutil
    import sys

    from refmatrix import modelsrv, subproc

    d = Path(rmx_sandbox.short_root("rmxh-"))
    (d / "w.py").write_text(_STUB)
    (d / "rr_s").write_text("0.05")
    (d / "spawns").write_text("")
    (d / "loads").write_text("")
    argv = [sys.executable, str(d / "w.py"), _SRC, str(d), "0.2"]

    class _StubWC(subproc.WorkerClient):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            super().__init__(role, **kw)

    mp = pytest.MonkeyPatch()
    mp.setenv("RMX_MODEL_SOCK", str(d / "m.sock"))
    mp.setattr(modelsrv, "WorkerClient", _StubWC)
    srv = modelsrv.ModelServer()
    assert srv.start()
    yield d
    srv.stop()
    mp.undo()
    shutil.rmtree(d, ignore_errors=True)


def _reranks_in(hub_dir) -> int:
    p = hub_dir / "rr_in"
    return len(p.read_text().split()) if p.exists() else 0


def _spawn_context_daemon(extra_env=None):
    """A real spawned daemon over a store holding two bodied docs that match `gamma` (so the
    context op's rerank runs). Returns (root, base); the caller stops it."""
    from refmatrix import daemon as dm
    from refmatrix.ingest import ingest_path

    base = Path(rmx_sandbox.short_root("rmxa-"))
    root = base / "proj" / ".refmatrix"
    docs = base / "proj" / "docs"
    docs.mkdir(parents=True)
    for n in range(2):
        (docs / f"gamma{n}.md").write_text(f"# Gamma {n}\n\n{_GAMMA}\n")
    s = Store(root)
    s.init()
    ingest_path(s, docs)
    s.close()
    saved = {k: os.environ.get(k) for k in (extra_env or {})}
    os.environ.update(extra_env or {})
    try:
        pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    assert pid and dm.ping(root)
    return root, base


def _context(root, ref="gamma"):
    from refmatrix import daemon as dm
    resp = dm.call(root, "context", {"ref": ref, "format": "json", "degree": 1,
                                     "grep_backstop": False, "rerank": True})
    result = resp["result"]
    return result, json.loads(result["body"])


@pytest.fixture(scope="module")
def live_root(model_hub):
    import shutil

    from refmatrix import daemon as dm

    root, base = _spawn_context_daemon()
    wait_for(lambda: (root / "catalog.read.duckdb").exists(), what="the first snapshot")
    yield root
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(300)
def test_first_context_after_a_write_meets_a_warm_adjacency(live_root, model_hub):
    """bug-499: a catalog write used to leave the disk tier keyed by the old facts.log size,
    so the first `context` call after it rebuilt the graph inside its own rerank budget and
    came back unreranked. The daemon now builds the new snapshot's adjacency off the request
    path; the call must find it (the cache file untouched by the call), the rerank must run
    and not be skipped (the skip is a warning in the BODY), and the graph must hold the write."""
    import numpy as np

    from refmatrix import verbs

    root = live_root
    verbs.matrix(root, action="add_concept", name="gamma")
    verbs.matrix(root, action="add_entity", kind="doc", name="g.md")
    # a typed edge: it reaches the snapshot through entity_links. A `mentions` bitmap
    # waits for the daemon's next fragment flush, and the snapshot (so any adjacency
    # built from it) lacks it until then, with or without this fix.
    verbs.matrix(root, action="link", concept="gamma", entity="g.md", linkage="defines")
    wait_for(lambda: _warm_meta(root), what="the warm adjacency of the new snapshot")
    npz = root / "adjacency.cache.npz"
    before = (npz.stat().st_ino, npz.stat().st_mtime_ns)
    ranked_before = _reranks_in(model_hub)

    result, body = _context(root)

    assert (npz.stat().st_ino, npz.stat().st_mtime_ns) == before, \
        "the context call rebuilt the adjacency on its own path"
    assert _reranks_in(model_hub) > ranked_before, "the rerank never ran: the fixture is too small"
    assert not [w for w in body.get("warnings", []) if "rerank skipped" in w], body["warnings"]
    assert not [w for w in result.get("warnings", []) if "rerank" in w], result
    assert "g.md" in json.dumps(body), body
    ro = Store(root, read_only=True)
    try:
        gamma = ro.resolve_concept_ids("gamma")
    finally:
        ro.close()
    nodes = set(int(k) for k in np.load(npz)["idx_keys"])
    assert set(gamma) <= nodes, "the warm graph does not hold the write"


@pytest.mark.timeout(300)
def test_a_spent_rerank_budget_shows_in_the_body(model_hub):
    """The planted must-fail case of the test above: the same call on a daemon whose rerank
    budget is spent says `rerank skipped` in the body's warnings, so that assertion can fire."""
    import shutil

    from refmatrix import daemon as dm

    root, base = _spawn_context_daemon({"RMX_CONTEXT_RERANK_S": "0.001"})
    try:
        wait_for(lambda: (root / "catalog.read.duckdb").exists(), what="the first snapshot")
        _result, body = _context(root)
        assert any("rerank skipped" in w for w in body.get("warnings", [])), body
    finally:
        dm.stop_daemon(root)
        shutil.rmtree(base, ignore_errors=True)


def _snapshot_store(tmp_path):
    """A writer store with a linked pair and its first snapshot file."""
    import shutil

    s = Store(tmp_path / ".refmatrix")
    s.init()
    c = s.add_concept("alpha")
    d = s.upsert_entity(kind="doc", name="a.md", tldr="alpha doc")
    s.link("mentions", c, d, weight=2.0)
    s.flush_fragments()
    s._connect().execute("CHECKPOINT")
    snap = s.root / "catalog.read.duckdb"
    shutil.copy(s.db_path, snap)
    return s, snap


def _snapshot_reader(s, snap):
    r = Store(s.root, read_only=True)
    r._connect()
    assert r.db_path == snap and r._snapshot_ident is not None
    return r


def _publish_new_snapshot(s, snap):
    import shutil

    s.flush_fragments()
    s._connect().execute("CHECKPOINT")
    shutil.copy(s.db_path, s.root / "snap.tmp")
    (s.root / "snap.tmp").replace(snap)


def test_snapshot_reader_key_ignores_writes_the_snapshot_lacks(tmp_path):
    """The disk key of a snapshot reader is the snapshot file, not facts.log: a write the
    snapshot has not absorbed leaves a cache built from it valid, and a new snapshot file
    misses it."""
    s, snap = _snapshot_store(tmp_path)
    r1 = _snapshot_reader(s, snap)
    a1 = cached_adjacency(r1)
    r1.close()
    npz = s.root / "adjacency.cache.npz"
    built = (npz.stat().st_ino, npz.stat().st_mtime_ns)
    s.add_concept("later")            # grows facts.log; the snapshot lacks it
    s.flush_fragments()
    r2 = _snapshot_reader(s, snap)
    a2 = cached_adjacency(r2)
    assert a2 is not a1 and len(a2) == len(a1)
    assert (npz.stat().st_ino, npz.stat().st_mtime_ns) == built   # served from disk
    r2.close()
    meta_before = (s.root / "adjacency.cache.json").read_text()
    _publish_new_snapshot(s, snap)
    r3 = _snapshot_reader(s, snap)
    cached_adjacency(r3)
    assert (s.root / "adjacency.cache.json").read_text() != meta_before
    r3.close()
    s.close()


def test_a_reader_keeps_the_key_of_the_snapshot_it_opened(tmp_path):
    """A snapshot swapped in after a reader connected must not become that reader's key: the
    graph it builds is the OLD file's, and filing it under the new key would serve a graph
    lacking the write to every later reader of the new file (bsd-fix499 M3)."""
    import json

    s, snap = _snapshot_store(tmp_path)
    r_old = _snapshot_reader(s, snap)
    opened = ["snapshot", *r_old._snapshot_ident]
    c2 = s.add_concept("later")
    d2 = s.upsert_entity(kind="doc", name="later.md", tldr="later doc")
    s.link("defines", c2, d2)
    _publish_new_snapshot(s, snap)               # the swap, after r_old connected
    old_graph = cached_adjacency(r_old)
    key = json.loads((s.root / "adjacency.cache.json").read_text())["key"][-1]
    assert key == opened, "the cache was filed under a snapshot the reader did not open"
    r_new = _snapshot_reader(s, snap)
    new_graph = cached_adjacency(r_new)
    assert c2 in new_graph and c2 not in old_graph, "a reader of the new file got the old graph"
    r_old.close()
    r_new.close()
    s.close()


def test_two_misses_on_one_key_build_once(tmp_path, monkeypatch):
    """The build lock's reason to exist: a call that waited on another's build of the same
    snapshot reads its result from the disk tier instead of building again (bsd-fix499 M4).
    `build_adjacency` and `_adj_disk_load` are spied, delegating to the real functions."""
    from refmatrix import pagerank

    s, snap = _snapshot_store(tmp_path)
    readers = [_snapshot_reader(s, snap), _snapshot_reader(s, snap)]
    builds, loads = [], []
    real_build, real_load = pagerank.build_adjacency, pagerank._adj_disk_load

    def spy_load(store, disk_key):
        loads.append(1)
        return real_load(store, disk_key)

    def spy_build(store, **kw):
        builds.append(1)
        # hold the first build open until the second caller has missed the disk tier
        wait_for(lambda: len(loads) >= 2, what="the second caller's miss")
        return real_build(store, **kw)

    monkeypatch.setattr(pagerank, "_adj_disk_load", spy_load)
    monkeypatch.setattr(pagerank, "build_adjacency", spy_build)
    out = {}
    first = threading.Thread(target=lambda: out.setdefault(0, cached_adjacency(readers[0])))
    first.start()
    wait_for(lambda: builds, what="the first build to start")
    second = threading.Thread(target=lambda: out.setdefault(1, cached_adjacency(readers[1])))
    second.start()
    first.join(60)
    second.join(60)
    assert not first.is_alive() and not second.is_alive()
    assert len(builds) == 1, f"the graph was built {len(builds)} times"
    assert len(out[0]) == len(out[1]) > 0
    for r in readers:
        r.close()
    s.close()
