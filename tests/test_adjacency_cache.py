"""CSR adjacency cache (0.64.1): per-write-batch caching of the PPR graph.

Equivalence: CSR duck-type must produce identical PPR mass to the dict.
Freshness: same contract as the BM25 caches — dropped at flush_fragments.
"""
from __future__ import annotations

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

def _snapshot_ident_of(root):
    st = (root / "catalog.read.duckdb").stat()
    return [st.st_ino, st.st_mtime_ns, st.st_size]


def _wait_warm_for_current_snapshot(root, timeout=60.0):
    """Wait until the disk tier is keyed by the snapshot file now on disk."""
    import json
    import time
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            meta = json.loads((root / "adjacency.cache.json").read_text())
            if meta["key"][-1] == ["snapshot", *_snapshot_ident_of(root)]:
                return meta
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(0.1)
    raise AssertionError("the daemon never warmed the adjacency of its current snapshot")


@pytest.fixture(scope="module")
def live_root():
    import shutil
    from pathlib import Path

    import rmx_sandbox
    from refmatrix import daemon as dm

    base = Path(rmx_sandbox.short_root("rmxa-"))
    root = base / "proj" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root)
    s.init()
    c = s.add_concept("alpha")
    d = s.upsert_entity(kind="doc", name="a.md", tldr="alpha doc")
    s.link("mentions", c, d, weight=2.0)
    s.close()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    yield root
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(300)
def test_first_context_after_a_write_meets_a_warm_adjacency(live_root):
    """bug-499: a catalog write used to leave the disk tier keyed by the old
    facts.log size, so the first `context` call after it rebuilt the graph inside
    its own budget. The daemon now builds the new snapshot's adjacency off the
    request path; the call must find it (the cache file untouched by the call)
    and the graph must hold what the write added."""
    import json

    import numpy as np

    from refmatrix import daemon as dm
    from refmatrix import verbs

    root = live_root
    verbs.matrix(root, action="add_concept", name="gamma")
    verbs.matrix(root, action="add_entity", kind="doc", name="g.md")
    # a typed edge: it reaches the snapshot through entity_links. A `mentions` bitmap
    # waits for the daemon's next fragment flush, and the snapshot (so any adjacency
    # built from it) lacks it until then, with or without this fix.
    verbs.matrix(root, action="link", concept="gamma", entity="g.md", linkage="defines")
    _wait_warm_for_current_snapshot(root)
    npz = root / "adjacency.cache.npz"
    before = (npz.stat().st_ino, npz.stat().st_mtime_ns)

    resp = dm.call(root, "context", {"ref": "gamma", "format": "json", "degree": 1,
                                     "grep_backstop": False})
    result = resp["result"]

    assert (npz.stat().st_ino, npz.stat().st_mtime_ns) == before, \
        "the context call rebuilt the adjacency on its own path"
    assert not [w for w in result.get("warnings", []) if "rerank" in w], result
    assert "g.md" in json.dumps(json.loads(result["body"])), result["body"]
    ro = Store(root, read_only=True)
    try:
        gamma = ro.resolve_concept_ids("gamma")
    finally:
        ro.close()
    nodes = set(int(k) for k in np.load(npz)["idx_keys"])
    assert set(gamma) <= nodes, "the warm graph does not hold the write"


def test_snapshot_reader_key_ignores_writes_the_snapshot_lacks(tmp_path):
    """The disk key of a snapshot reader is the snapshot file, not facts.log: a
    write the snapshot has not absorbed leaves a cache built from it valid, and a
    new snapshot file misses it."""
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

    def reader():
        r = Store(s.root, read_only=True)
        r._connect()
        assert r.db_path == snap and r._snapshot_ident is not None
        return r

    r1 = reader()
    a1 = cached_adjacency(r1)
    r1.close()
    npz = s.root / "adjacency.cache.npz"
    built = (npz.stat().st_ino, npz.stat().st_mtime_ns)
    s.add_concept("later")            # grows facts.log; the snapshot lacks it
    s.flush_fragments()
    r2 = reader()
    a2 = cached_adjacency(r2)
    assert a2 is not a1 and len(a2) == len(a1)
    assert (npz.stat().st_ino, npz.stat().st_mtime_ns) == built   # served from disk
    r2.close()
    meta_before = (s.root / "adjacency.cache.json").read_text()
    # a new snapshot file (different inode) is a different graph: it misses
    shutil.copy(s.db_path, s.root / "snap.tmp")
    (s.root / "snap.tmp").replace(snap)
    r3 = reader()
    cached_adjacency(r3)
    assert (s.root / "adjacency.cache.json").read_text() != meta_before
    r3.close()
    s.close()
