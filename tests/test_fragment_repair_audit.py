"""bug-105 hotfix audit regressions (ch-bsd `bsd-bug105-hotfix-20c5ab4`, 2026-10-14).

The per-binding fragment cache (0d05525) stopped the cross-partition leak but broke two paths
that worked before it, and the repair (20c5ab4) had gaps. Each test below is one audit probe,
adopted from the auditor's probe file, plus the m8 mutant (the repair must leave no stale cache
that re-contaminates on the next write).
"""
import pytest
from pyroaring import BitMap64

from refmatrix.store import Store
import threading
import os
import shutil
import tempfile
import time
from pathlib import Path
from refmatrix import daemon as dm
from refmatrix.daemon import _FairLock
import rmx_sandbox
import hashlib
import re
import subprocess
import sys
from click.testing import CliRunner
from pyroaring import BitMap
from refmatrix import cli as cli_mod
from tests.test_git_hooks_and_store_guard import _base_env, _entry
from refmatrix.ingest_gmd import ingest_gmd_paths
from refmatrix.store import _CONCEPT_SHIFT


@pytest.fixture
def s(tmp_path, monkeypatch):
    st = Store(tmp_path / ".refmatrix"); st.init()
    yield st
    st.close()


def _rows(s):
    con = s._connect()
    out = {}
    for pid, L, blob in con._duck.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments").fetchall():
        out[(pid, L)] = {int(b) & 0xFFFFFFFF for b in BitMap64.deserialize(bytes(blob))}
    return out


def test_rename_with_dirty_cache_keeps_both_bits(s):
    with s.with_partition("p"):
        pid = s.partition_id
    s._partition_name, s._partition_id = "p", pid
    c = s.add_concept("k")
    a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a)              # dirty under (pid, 'p'), not flushed
    s.rename_partition("p", "q")
    b = s.upsert_entity(kind="doc", name="b.md")
    s.link("mentions", c, b)              # now under (pid, 'q')
    s.flush_fragments()
    assert _rows(s).get((pid, "mentions")) == {a, b}


def test_transaction_exit_flushes_other_binding(s):
    c = s.add_concept("k")
    with s.transaction():
        with s.with_partition("other"):
            oid = s.partition_id
            e = s.upsert_entity(kind="doc", name="o.md")
            s.link("mentions", c, e)
    # transaction exit is the documented durability point for fragments
    assert _rows(s).get((oid, "mentions")) == {e}


def test_merge_moves_persisted_fragment_rows(s):
    with s.with_partition("src"):
        sid = s.partition_id
        c = s.add_concept("k")
        e = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", c, e)
        s.flush_fragments()
    with s.with_partition("dst"):
        did = s.partition_id
    s.merge_partition("src", "dst")
    rows = _rows(s)
    assert (sid, "mentions") not in rows, rows
    assert rows.get((did, "mentions")) == {e}


def test_repair_drops_dead_concept_bits(s, tmp_path):
    c = s.add_concept("k")
    a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a)
    s.flush_fragments()
    con = s._connect()
    frag = BitMap64.deserialize(bytes(con._duck.execute(
        "SELECT blob FROM bitmap_fragments WHERE linkage='mentions'").fetchone()[0]))
    frag.add(s._pack(888_888, a))          # live entity, dead concept, no entity_links row
    con._duck.execute("UPDATE bitmap_fragments SET blob=? WHERE linkage='mentions'",
                      [frag.serialize()])
    s._clear_fragment_caches()
    rep = s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead_concept"] == 1 and rep["dropped_dead"] == 0
    assert _rows(s)[(s.partition_id, "mentions")] == {a}


def test_repair_orphan_partition_row_and_raw_alias(s, tmp_path):
    c = s.add_concept("k")
    a = s.upsert_entity(kind="doc", name="a.md")
    s.flush_fragments()
    con = s._connect()
    # a bit for live entity `a`, under a pid with no partitions row and a raw alias name
    con._duck.execute("INSERT INTO bitmap_fragments VALUES (?, ?, ?)",
                      [4242, "related_to", BitMap64([s._pack(c, a)]).serialize()])
    rep = s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    rows = _rows(s)
    assert (4242, "related_to") not in rows
    assert rows.get((s.partition_id, "related-to")) == {a}, rows
    assert rep["moved"] == 1


def test_repair_rolls_back_on_failure(s, tmp_path, monkeypatch):
    with s.with_partition("other"):
        c = s.add_concept("k")
        e = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", c, e)
        s.flush_fragments()
    con = s._connect()
    con._duck.execute("INSERT INTO bitmap_fragments VALUES (?, 'mentions', ?)",
                      [s.partition_id, BitMap64([s._pack(c, e)]).serialize()])
    before = _rows(s)
    real = con._duck.execute
    n = {"i": 0}
    class Boom(Exception): pass
    def ex(sql, *a, **k):
        if sql.startswith("INSERT INTO bitmap_fragments"):
            n["i"] += 1
            if n["i"] == 1:
                raise Boom()
        return real(sql, *a, **k)
    import types
    duck = con._duck
    class W:
        def __getattr__(self, k): return getattr(duck, k)
        def execute(self, sql, *a, **k): return ex(sql, *a, **k)
    con._duck = W()
    with pytest.raises(Boom):
        s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    con._duck = duck
    assert _rows(s) == before


def test_periodic_flush_guard_sees_other_binding_dirty(s):
    """Audit #b-1: the daemon tick gated on the home binding's dirty set only."""
    with s.with_partition("memory-x"):
        c = s.add_concept("k")
        e = s.upsert_entity(kind="memory", name="m1")
        s.link("mentions", c, e)
    assert s.has_dirty_fragments()
    assert s.dirty_fragment_count() == 1


def test_repair_leaves_no_stale_cache_to_recontaminate(s, tmp_path):
    """Audit #s-3 m8: after an applied repair, the next link + flush must not write back the
    contaminated bitmap still held in the cache."""
    home = s.partition_name
    c = s.add_concept("k")
    a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a)
    s.flush_fragments()
    with s.with_partition("other"):
        oid = s.partition_id
        c2 = s.add_concept("k")
        b = s.upsert_entity(kind="doc", name="b.md")
        s.link("mentions", c2, b)
        s.flush_fragments()
    # contaminate the persisted home row AND load it into the cache
    con = s._connect()
    hid = s.partition_id
    con._duck.execute("UPDATE bitmap_fragments SET blob=? WHERE partition_id=? AND linkage='mentions'",
                      [BitMap64([s._pack(c, a), s._pack(c2, b)]).serialize(), hid])
    s._clear_fragment_caches()
    s._load_fragment("mentions")                       # cache now holds the foreign bit
    s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    x = s.upsert_entity(kind="doc", name="x.md")
    s.link("mentions", c, x)
    s.flush_fragments()
    assert _rows(s)[(hid, "mentions")] == {a, x}
    assert _rows(s)[(oid, "mentions")] == {b}


def test_dry_run_does_not_flush_dirty_cache(s, tmp_path):
    """Audit #m-1: a dry run must write nothing, including the dirty cache."""
    c = s.add_concept("k")
    a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a)                          # dirty, not flushed
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert _rows(s).get((s.partition_id, "mentions")) is None
    assert rep["added_from_links"] == 0 and rep["kept"] == 1   # overlay saw the cached bit


# ---- folded from test_fragment_repair_audit_r2.py: bug-105 hotfix round-2 audit regressions (ch-bsd `bsd-bug105-hotfix-r2-4fb803b`, 2026-10-1 

def _rows_fragment_repair_audit_r2(s):
    """Full packed bits per (partition_id, linkage) — concept AND entity, unlike the r1 file."""
    con = s._connect()
    out = {}
    for pid, L, blob in con._duck.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments").fetchall():
        out[(pid, L)] = {int(b) for b in BitMap64.deserialize(bytes(blob))}
    return out


class _RecLock:
    """Re-entrant stand-in for the daemon's _store_lock that records whether it is held."""
    def __init__(self):
        self._l = threading.RLock(); self.depth = 0

    def __enter__(self):
        self._l.acquire(); self.depth += 1; return self

    def __exit__(self, *a):
        self.depth -= 1; self._l.release()


def test_merge_store_wide_flush_and_repair_run_under_the_writer_lock(s, monkeypatch):
    lock = _RecLock()
    seen = []
    for name in ("flush_fragments", "_clear_fragment_caches", "repair_fragments"):
        orig = getattr(Store, name)

        def wrap(self, *a, _o=orig, _n=name, **k):
            seen.append((_n, lock.depth > 0))
            return _o(self, *a, **k)
        monkeypatch.setattr(Store, name, wrap)
    with s.with_partition("src"):
        c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", c, e)
    with s.with_partition("dst"):
        pass
    s.merge_partition("src", "dst", lock=lock)
    assert seen, "merge ran no fragment step"
    unlocked = [n for n, held in seen if not held]
    assert not unlocked, f"called outside the writer lock: {unlocked}"


def test_merge_interleaved_unlink_is_not_resurrected(s):
    home = s.partition_name
    c = s.add_concept("k"); a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a); s.flush_fragments()
    hid = s.partition_id
    with s.with_partition("src"):
        e = s.upsert_entity(kind="doc", name="o.md"); s.link("mentions", c, e)
    done = []

    def progress(phase, d, t):
        if not done:
            done.append(1); s.unlink("mentions", c, a)   # dirty, not flushed
    s.merge_partition("src", home, lock=_RecLock(), progress=progress)
    assert done, "progress never fired"
    assert s._pack(c, a) not in _rows_fragment_repair_audit_r2(s).get((hid, "mentions"), set())


def test_repair_does_not_call_a_live_wikilink_target_a_dead_concept(s, tmp_path):
    m1 = s.upsert_entity(kind="memory", name="m1"); m2 = s.upsert_entity(kind="memory", name="m2")
    s.link("mentions", m2, m1); s.flush_fragments()
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead_concept"] == 0, rep
    assert rep["manifest"] is None, rep


def test_repair_keeps_a_fragment_only_bit_whose_concept_is_a_live_doc(s, tmp_path):
    d1 = s.upsert_entity(kind="doc", name="a.md"); d2 = s.upsert_entity(kind="doc", name="b.md")
    s.link("mentions", d2, d1); s.flush_fragments()
    s._connect()._duck.execute("DELETE FROM entity_links")
    s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    assert s._pack(d2, d1) in _rows_fragment_repair_audit_r2(s).get((s.partition_id, "mentions"), set())


def test_merge_returns_the_repair_report_with_its_manifest(s):
    c = s.add_concept("k"); a = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, a); s.flush_fragments()
    hid = s.partition_id
    bad = BitMap64([s._pack(999999, a), s._pack(c, a)])
    s._connect()._duck.execute(
        "UPDATE bitmap_fragments SET blob=? WHERE partition_id=? AND linkage='mentions'",
        [bad.serialize(), hid])
    s._clear_fragment_caches()
    with s.with_partition("src"):
        pass
    res = s.merge_partition("src", s.partition_name)
    rep = res.get("fragments_repair")
    assert rep is not None, res
    assert rep["dropped_dead_concept"] == 1 and rep["manifest"], rep


# ---- folded from test_fragment_repair_audit_r3.py: bug-105 hotfix round-3 audit regressions (ch-bsd `bsd-bug105-hotfix-r3-27b3653`, 2026-10-1 

def _rows_fragment_repair_audit_r3(s):
    con = s._connect()
    out = {}
    for pid, L, blob in con._duck.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments").fetchall():
        out[(pid, L)] = {int(b) for b in BitMap64.deserialize(bytes(blob))}
    return out


def _seed(s, n=6):
    with s.with_partition("src"):
        for i in range(n):
            c = s.add_concept(f"shared{i}")
            s.link("mentions", c, s.upsert_entity(kind="doc", name=f"s{i}.md"))
        s.add_concept("src-only")
    with s.with_partition("dst"):
        for i in range(n):
            s.add_concept(f"shared{i}")
    s.flush_fragments()


# ---- P1: the real, NON-re-entrant _FairLock: no nested acquire, fragment steps held ----------
def test_p1_merge_with_real_fairlock_completes_and_holds_lock_for_fragment_steps(s, monkeypatch):
    _seed(s)
    lock = _FairLock()
    seen = []
    for name in ("flush_fragments", "_clear_fragment_caches", "repair_fragments"):
        orig = getattr(Store, name)

        def wrap(self, *a, _o=orig, _n=name, **k):
            seen.append((_n, lock.locked()))
            return _o(self, *a, **k)
        monkeypatch.setattr(Store, name, wrap)
    out = {}
    t = threading.Thread(target=lambda: out.update(
        r=s.merge_partition("src", "dst", lock=lock, chunk=2)), daemon=True)
    t.start(); t.join(30)
    assert not t.is_alive(), "merge deadlocked on the non-re-entrant _FairLock"
    assert out["r"]["fragments_repair"] is not None
    assert seen and all(held for _n, held in seen), seen
    assert not lock.locked()


# ---- P2: concurrent writer interleaving with a chunked merge, real _FairLock -----------------
def test_p2_concurrent_ops_during_merge_leave_every_link_in_its_entitys_partition(s):
    _seed(s, n=40)
    lock = _FairLock()
    home = s.partition_name
    stop = threading.Event(); errs = []
    with lock:
        hc = s.add_concept("home-k")

    def writer():
        i = 0
        try:
            while not stop.is_set():
                with lock:
                    with s.with_partition("dst"):
                        e = s.upsert_entity(kind="doc", name=f"w{i}.md")
                        s.link("mentions", hc, e)
                with lock:
                    e2 = s.upsert_entity(kind="doc", name=f"h{i}.md")
                    s.link("mentions", hc, e2)
                i += 1
                time.sleep(0.001)
        except Exception as ex:  # surfaced below
            errs.append(repr(ex))
    t = threading.Thread(target=writer, daemon=True); t.start()
    res = s.merge_partition("src", "dst", lock=lock, chunk=1)
    stop.set(); t.join(10)
    assert not errs, errs
    with lock:
        s.flush_fragments()
    con = s._connect()
    ent_part = dict(con.execute("SELECT id, partition_id FROM entities").fetchall())
    rows = _rows_fragment_repair_audit_r3(s)
    missing = misplaced = 0
    for eid, cid in con.execute(
            "SELECT entity_id, concept_id FROM entity_links el JOIN linkage_types lt "
            "ON el.linkage_id = lt.id WHERE lt.name='mentions'").fetchall():
        if s._pack(cid, eid) not in rows.get((ent_part[eid], "mentions"), set()):
            missing += 1
    for (pid, L), bits in rows.items():
        for b in bits:
            if ent_part.get(b & 0xFFFFFFFF) != pid:
                misplaced += 1
    assert (missing, misplaced) == (0, 0), (missing, misplaced, res["fragments_repair"])
    assert s.partition_name == home


# ---- P3: the binding rebind at the merge's end (prescribed under the lock in r2) -------------
def test_p3_home_binding_rebind_happens_under_the_writer_lock(s):
    _seed(s)
    with s.with_partition("src"):
        sid = s.partition_id
    s._partition_name, s._partition_id = "src", sid   # daemon bound to SRC
    lock = _FairLock()
    log = []

    class Spy(Store):
        def __setattr__(self, k, v):
            if k == "_partition_name" and v == "dst":
                log.append(lock.locked())
            object.__setattr__(self, k, v)
    s.__class__ = Spy
    try:
        s.merge_partition("src", "dst", lock=lock, chunk=2)
    finally:
        s.__class__ = Store
    assert log and all(log), f"rebinding to dst with the lock held: {log}"


# ---- P5: daemon-up path end to end (spawned subprocess on a short tmp root, isolated HOME) ---
@pytest.fixture
def live(monkeypatch):
    base = Path(rmx_sandbox.short_root("r3b-"))
    home = base / "h"; home.mkdir()
    for k, v in {"HOME": str(home), "RMX_HOME": str(home / ".refmatrix"),
                 "RMX_SHARED_MODELS": "0", "RMX_MODEL_SOCK": str(base / "m.sock")}.items():
        monkeypatch.setenv(k, v)
    root = base / "p" / ".refmatrix"; root.parent.mkdir()
    st = Store(root); st.init()
    with st.with_partition("src"):
        c = st.add_concept("k"); e = st.upsert_entity(kind="doc", name="o.md")
        st.link("mentions", c, e)
        st.add_concept("k2")
    with st.with_partition("dst"):
        st.add_concept("k")
    with st.with_partition("src2"):
        c3 = st.add_concept("k3"); st.link("mentions", c3, st.upsert_entity(kind="doc", name="q.md"))
    st.flush_fragments(); st.close()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    try:
        yield root
    finally:
        dm.stop_daemon(root); shutil.rmtree(base, ignore_errors=True)


# P5 and P6 drove a LIVE daemon merge, which bug-105 r4 fenced (d9ae); the fence and the
# offline merge's report are pinned in test_fragment_repair_audit_r4.py.


# ---- P7: merge collisions — fragment bits are never remapped src_eid -> dst_eid ---------------
def test_p7_merge_collision_bits_are_remapped_not_reported_dropped(s, tmp_path):
    with s.with_partition("src"):
        sk = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", sk, e)
        f = s.upsert_entity(kind="doc", name="frag-only.md")
        s.link("mentions", sk, f)
    with s.with_partition("dst"):
        dk = s.add_concept("k")
    s.flush_fragments()
    con = s._connect()
    con._duck.execute("DELETE FROM entity_links WHERE entity_id=?", [f])  # fragment-only bit
    res = s.merge_partition("src", "dst")
    rep = res["fragments_repair"]
    rows = _rows_fragment_repair_audit_r3(s)
    with s.with_partition("dst"):
        did = s.partition_id
    got = rows.get((did, "mentions"), set())
    print("REPORT", rep, "dst bits", sorted(got), "dk", dk, "sk", sk)
    assert rep["dropped_dead_concept"] == 0, rep   # a remapped concept is not a dead one
    assert s._pack(dk, f) in got                    # the fragment-only bit follows the remap


def test_p8_cli_repair_index_fragments_dry_run_then_apply_daemon_up(live, monkeypatch):
    from click.testing import CliRunner
    from refmatrix import cli as cli_mod
    monkeypatch.chdir(live.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(live))
    for argv in (["repair-index", "--fragments", "--dry-run"], ["repair-index", "--fragments"],
                 ["repair-index", "--fragments", "--dry-run"]):
        r = CliRunner().invoke(cli_mod.main, argv)
        print("$ rmx " + " ".join(argv) + "\n" + r.output)
        assert r.exit_code == 0, r.output
        assert "dropped_dead_concept=" in r.output and "links_skipped=" in r.output, r.output
        assert "links_dead_concept=" in r.output and "links_dead_entity=" in r.output, r.output
    log = (live / "rmxd.log").read_text()
    print("RMXD:\n" + "\n".join(l for l in log.splitlines() if "repair_fragments" in l))


# ---- folded from test_fragment_repair_audit_r4.py: bug-105 hotfix round-4 audit regressions (ch-bsd `bsd-bug105-hotfix-r4-fb285cc`, 2026-10-1 

def _rows_fragment_repair_audit_r4(s):
    con = s._connect()
    out = {}
    for pid, L, blob in con._duck.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments").fetchall():
        out[(pid, L)] = {int(b) for b in BitMap64.deserialize(bytes(blob))}
    return out


def _seed_two_partitions(root: Path) -> None:
    st = Store(root); st.init()
    with st.with_partition("src"):
        c = st.add_concept("k"); st.link("mentions", c, st.upsert_entity(kind="doc", name="o.md"))
    with st.with_partition("dst"):
        st.add_concept("k")
    st.flush_fragments(); st.close()


@pytest.fixture
def live_fragment_repair_audit_r4(monkeypatch):
    base = Path(rmx_sandbox.short_root("r4f-"))
    home = base / "h"; home.mkdir()
    for k, v in {"HOME": str(home), "RMX_HOME": str(home / ".refmatrix"),
                 "RMX_SHARED_MODELS": "0", "RMX_MODEL_SOCK": str(base / "m.sock")}.items():
        monkeypatch.setenv(k, v)
    root = base / "p" / ".refmatrix"; root.parent.mkdir()
    _seed_two_partitions(root)
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    try:
        yield root
    finally:
        dm.stop_daemon(root); shutil.rmtree(base, ignore_errors=True)


# ---- the fence (d9ae) --------------------------------------------------------------------------

def test_daemon_refuses_a_live_merge_sync_and_async(live_fragment_repair_audit_r4):
    for extra in ({}, {"async": True}):
        r = dm.call(live_fragment_repair_audit_r4, "partition_merge", {"src": "src", "dst": "dst", "dry_run": False,
                                              **extra}, timeout=60.0)
        assert not r.get("ok"), r
        assert "offline" in r.get("error", ""), r
    res = dm.call(live_fragment_repair_audit_r4, "partition_list", {}, timeout=30.0)["result"]
    rows = res.get("rows", res) if isinstance(res, dict) else res
    names = {p["name"] if isinstance(p, dict) else p for p in rows}
    assert {"src", "dst"} <= names, names          # nothing was merged


def test_daemon_still_answers_a_dry_run_merge(live_fragment_repair_audit_r4):
    r = dm.call(live_fragment_repair_audit_r4, "partition_merge", {"src": "src", "dst": "dst", "dry_run": True},
                timeout=60.0)
    assert r.get("ok") and r["result"]["dry_run"] is True, r


def test_cli_merge_with_the_daemon_up_is_refused(live_fragment_repair_audit_r4, monkeypatch):
    monkeypatch.chdir(live_fragment_repair_audit_r4.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(live_fragment_repair_audit_r4))
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code != 0, r.output
    assert "offline" in r.output, r.output


def test_offline_cli_merge_runs_and_prints_the_repair(tmp_path, monkeypatch):
    """With no daemon there is no concurrent writer, so the offline merge stays available and
    still prints its fragment repair (pins the CLI print, M22/M23)."""
    root = tmp_path / "p" / ".refmatrix"; root.parent.mkdir()
    _seed_two_partitions(root)
    monkeypatch.chdir(root.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code == 0, r.output
    assert "fragments repair:" in r.output and "dropped_dead_concept=" in r.output, r.output
    assert "links_dead_concept=" in r.output and "links_dead_entity=" in r.output, r.output


# ---- M1: the daemon's periodic flush guard spans every binding ---------------------------------

def test_periodic_flush_persists_another_bindings_dirty_bits(s):
    with s.with_partition("p"):
        pid = s.partition_id
        c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="a.md")
        s.link("mentions", c, e)                 # dirty under ('p'), NOT flushed
    logs = []
    n = dm._periodic_flush(s, threading.Lock(), logs.append)
    assert n >= 1, logs
    assert s._pack(c, e) in _rows_fragment_repair_audit_r4(s).get((pid, "mentions"), set())


# ---- M11: an entity_links row whose entity is gone is counted, not dropped silently ------------

def test_links_skipped_counts_a_link_to_a_missing_entity(s, tmp_path):
    c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="a.md")
    s.link("mentions", c, e); s.flush_fragments()
    con = s._connect()._duck
    lid = con.execute("SELECT id FROM linkage_types WHERE name='mentions'").fetchone()[0]
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, ?, ?)",
                [987_654, lid, c])
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["links_skipped"] == 1, rep


# ---- M14: a legacy non-canonical linkage name lands in the canonical fragment -------------------

def test_repair_files_a_legacy_snake_verb_link_under_the_canonical_kebab_name(s, tmp_path):
    c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="a.md")
    con = s._connect()._duck
    con.execute("INSERT INTO linkage_types (id, name) VALUES (9001, 'related_to')")
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, 9001, ?)",
                [e, c])
    s._clear_fragment_caches()
    s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    rows = _rows_fragment_repair_audit_r4(s)
    assert s._pack(c, e) in rows.get((s.partition_id, "related-to"), set()), rows
    assert (s.partition_id, "related_to") not in rows, rows


# ---- M24 / M25: the operator sees every counter --------------------------------------------------

def _tree_digests(d: Path) -> dict:
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.rglob("*")) if p.is_file()}


def _named(planted: Path, store_root: Path, reported: "list[str]") -> bool:
    """`planted` is named: a reported entry is the planted dir itself or an ancestor of it
    strictly inside the store (`fragments/` / `bitmaps/` as a whole)."""
    for e in reported:
        ep = Path(e)
        if ep == planted or (ep in planted.parents and store_root in ep.parents):
            return True
    return False


@pytest.mark.timeout(120)
@pytest.mark.parametrize("dry_run", [True, False], ids=["dry-run", "applied"])
@pytest.mark.parametrize("entry", ["cli", "store"])
def test_the_repair_names_and_keeps_every_unread_file_layout_dir(entry, dry_run):
    """bsd-s1 r1 #b-1 (ruling L191, 2026-11-19): since S1 nothing reads the on-disk fragment
    layouts, `fragments/<partition>/*.rb64` and the older `bitmaps/<linkage>/<cid>.rb`. On a
    real DuckDB store holding both, `rmx repair-index --fragments` (and the store method it
    runs with no daemon) NAMES both dirs in the unread-dirs report, leaves both byte-identical,
    and leaves `bitmap_fragments` as it was. RED at GREEN be1c6b6c: the writer `_connect`'s kept
    `_migrate_legacy_bitmaps_if_needed` deletes the `.rb` files (no `bitmaps/` dir is ever
    named). Replaces the deleted `test_cli_repair_lists_unread_dirs`."""
    base = Path(rmx_sandbox.short_root("r4u-")).resolve()
    try:
        root = base / "p" / ".refmatrix"
        root.parent.mkdir()
        st = Store(root); st.init()
        c = st.add_concept("k")
        e = st.upsert_entity(kind="doc", name="a.md")
        st.link("mentions", c, e)
        st.flush_fragments()
        part = st.partition_name
        packed = st._pack(c, e)
        before_rows = _rows_fragment_repair_audit_r4(st)
        st.close()
        assert before_rows, "fixture: no bitmap_fragments rows"
        frag_dir = root / "fragments" / part
        frag_dir.mkdir(parents=True)
        (frag_dir / "x.rb64").write_bytes(BitMap64([packed]).serialize())
        bm_dir = root / "bitmaps" / "mentions"
        bm_dir.mkdir(parents=True)
        (bm_dir / f"{c}.rb").write_bytes(BitMap([e]).serialize())
        planted = {"fragments": frag_dir, "bitmaps": bm_dir}
        before_files = {k: _tree_digests(d) for k, d in planted.items()}

        if entry == "cli":
            env = {**_base_env(), "REFMATRIX_ROOT": str(root), "COLUMNS": "1000"}
            argv = ["repair-index", "--fragments"] + (["--dry-run"] if dry_run else [])
            r = subprocess.run([sys.executable, str(_entry(base)), *argv], cwd=str(root.parent),
                               env=env, capture_output=True, text=True, timeout=90)
            text = f"exit {r.returncode}\nstdout:\n{r.stdout}\nstderr:\n{r.stderr}"
            assert r.returncode == 0, text
            prefix = "unread, left in place:"
            reported = [ln.split(prefix, 1)[1].strip() for ln in r.stdout.splitlines()
                        if prefix in ln]
            ro = Store(root, read_only=True)
            try:
                after_rows = _rows_fragment_repair_audit_r4(ro)
            finally:
                ro.close()
        else:
            st = Store(root)
            try:
                rep = st.repair_fragments(dry_run=dry_run, manifest_dir=base / "m")
                after_rows = _rows_fragment_repair_audit_r4(st)
            finally:
                st.close()
            reported = list(rep.get("unread_dirs") or [])
            text = f"repair_fragments returned {rep}"
        where = f"[{entry}, dry_run={dry_run}]"
        unnamed = [k for k, d in planted.items() if not _named(d, root, reported)]
        assert not unnamed, (f"{where} the unread-dirs report does not name the {unnamed} "
                             f"layout dir(s); reported {reported}\n{text}")
        moved = {k: (before_files[k], _tree_digests(d) if d.is_dir() else None)
                 for k, d in planted.items() if (_tree_digests(d) if d.is_dir() else None)
                 != before_files[k]}
        assert not moved, f"{where} changed or removed a planted unread dir: {moved}\n{text}"
        assert after_rows == before_rows, (
            f"{where} changed bitmap_fragments: {before_rows} -> {after_rows}\n{text}")
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_daemon_repair_log_line_names_every_counter(live_fragment_repair_audit_r4, monkeypatch):
    r = dm.call(live_fragment_repair_audit_r4, "repair_fragments", {"dry_run": True}, timeout=120.0)
    assert r.get("ok"), r
    log = (live_fragment_repair_audit_r4 / "rmxd.log").read_text()
    lines = [l for l in log.splitlines() if "repair_fragments dry_run=" in l]
    assert lines, log[-2000:]
    for field in ("dropped_dead=", "dropped_dead_concept=", "links_skipped=", "unread_dirs=",
                  "manifest=", "links_dead_concept=", "links_dead_entity="):  # bug-111
        assert field in lines[-1], (field, lines[-1])


# ---- r5 (ch-bsd bsd-bug105-hotfix-r5-fccca72) ---------------------------------------------------

def _drop_link(s, eid, cid):
    s._connect()._duck.execute(
        "DELETE FROM entity_links WHERE entity_id=? AND concept_id=?", [eid, cid])


def _pid(s, name):
    r = s._connect().execute("SELECT id FROM partitions WHERE name=?", (name,)).fetchone()
    return None if r is None else int(r[0])


def test_r5_both_halves_collided_fragment_only_bit_follows_both_remaps(s):
    """#s5-2 (r4 probe Q1, adopted): kills N1 (remap the concept half only)."""
    with s.with_partition("src"):
        sk = s.add_concept("k"); se = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", sk, se)
    with s.with_partition("dst"):
        dk = s.add_concept("k"); de = s.upsert_entity(kind="doc", name="o.md")
    s.flush_fragments()
    _drop_link(s, se, sk)
    rep = s.merge_partition("src", "dst")["fragments_repair"]
    assert s._pack(dk, de) in _rows_fragment_repair_audit_r4(s).get((_pid(s, "dst"), "mentions"), set())
    assert rep["dropped_dead"] == 0 and rep["dropped_dead_concept"] == 0, rep
    assert rep["remapped"] >= 1, rep


def test_r5_entity_half_only_collided_bit_is_remapped(s):
    """#s5-2 (r4 probe Q2, adopted)."""
    with s.with_partition("dst"):
        dc = s.add_concept("dst-only"); de = s.upsert_entity(kind="doc", name="o.md")
    with s.with_partition("src"):
        se = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", dc, se)
    s.flush_fragments()
    _drop_link(s, se, dc)
    rep = s.merge_partition("src", "dst")["fragments_repair"]
    assert s._pack(dc, de) in _rows_fragment_repair_audit_r4(s).get((_pid(s, "dst"), "mentions"), set())
    assert rep["dropped_dead"] == 0, rep


def test_r5_a_remap_only_change_in_an_unmoved_row_is_written(s):
    """#s5-2 (r4 probe Q3, adopted): kills N2 (changed set computed from the remapped rows)."""
    with s.with_partition("src"):
        sk = s.add_concept("k")
    with s.with_partition("dst"):
        dk = s.add_concept("k"); x = s.upsert_entity(kind="doc", name="x.md")
        s.link("mentions", sk, x)
    s.flush_fragments()
    dpid = _pid(s, "dst")
    rep = s.merge_partition("src", "dst")["fragments_repair"]
    got = _rows_fragment_repair_audit_r4(s).get((dpid, "mentions"), set())
    assert s._pack(dk, x) in got and s._pack(sk, x) not in got, got
    assert rep["rows_changed"] >= 1 and rep["remapped"] >= 1, rep


def test_r5_offline_merge_prints_remapped_and_the_manifest(tmp_path, monkeypatch):
    """#s5-2 / F4: the offline merge's report names `remapped` and the manifest path."""
    root = tmp_path / "p" / ".refmatrix"; root.parent.mkdir()
    st = Store(root); st.init()
    with st.with_partition("src"):
        c = st.add_concept("k"); e = st.upsert_entity(kind="doc", name="o.md")
        st.link("mentions", c, e)
    with st.with_partition("dst"):
        st.add_concept("k")
    st.flush_fragments()
    hid = _pid(st, "src")
    con = st._connect()._duck
    blob = con.execute("SELECT blob FROM bitmap_fragments WHERE partition_id=? AND "
                       "linkage='mentions'", [hid]).fetchone()[0]
    bm = BitMap64.deserialize(bytes(blob)); bm.add(st._pack(888_888, e))     # a dead concept
    con.execute("UPDATE bitmap_fragments SET blob=? WHERE partition_id=? AND linkage='mentions'",
                [bm.serialize(), hid])
    st.close()
    monkeypatch.chdir(root.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code == 0, r.output
    assert "remapped=" in r.output and "manifest:" in r.output, r.output
    assert "hub resume" in r.output, r.output        # #m5-2: the restart hint, not kickstart -k


def test_r5_cli_fence_refuses_a_busy_daemon_too(tmp_path, monkeypatch):
    """#m5-1: `ping` cannot tell busy from absent; the fence asks require_daemon, so a busy
    daemon (alive, not answering) is refused, not treated as offline."""
    from refmatrix import verbs as verbs_mod
    root = tmp_path / "p" / ".refmatrix"; root.parent.mkdir()
    _seed_two_partitions(root)
    monkeypatch.chdir(root.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))

    def busy(r, **kw):
        raise verbs_mod.VerbBusyError("daemon busy pid=1")
    monkeypatch.setattr(verbs_mod, "require_daemon", busy)
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    # A busy daemon is refused at the preview's store open, before the fence; the fence's busy
    # branch covers a daemon that turns busy between the preview and the merge. F5 (drop that
    # branch) is equivalent for this probe; recorded in bug105-r6-mutations.log.
    assert r.exit_code != 0 and "busy" in r.output, r.output


def test_r5_the_dead_job_api_is_gone():
    """#b5-1: the fence removed the async merge, the only writer of the daemon's job table, so
    its reader (`job_status`, `rmx daemon job`) goes too."""
    assert "job_status" not in dm.OPS
    assert "job" not in cli_mod.daemon.commands


# ---- r6 (ch-bsd bsd-bug105-hotfix-r6-fe7abea): the auditor's probes P1-P4, adopted ------------

def _seq_require(monkeypatch, seq):
    """require_daemon answers from `seq` in order: 'absent' | 'busy' | 'up'."""
    from refmatrix import verbs as verbs_mod
    calls = []

    def fake(root, **kw):
        state = seq[min(len(calls), len(seq) - 1)]
        calls.append(state)
        if state == "absent":
            raise verbs_mod.VerbAbsentError("daemon not running")
        if state == "busy":
            raise verbs_mod.VerbBusyError("daemon busy pid=1")
        return {"up": True}
    monkeypatch.setattr(verbs_mod, "require_daemon", fake)
    return calls


def _offline_root(tmp_path, monkeypatch):
    root = tmp_path / "p" / ".refmatrix"; root.parent.mkdir()
    _seed_two_partitions(root)
    monkeypatch.chdir(root.parent)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    return root


def test_p1_fence_refuses_a_daemon_that_turned_busy_after_the_preview(tmp_path, monkeypatch):
    """Kills F5: preview offline (absent), the FENCE sees busy -> its own refusal."""
    root = _offline_root(tmp_path, monkeypatch)
    calls = _seq_require(monkeypatch, ["absent", "busy"])
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code != 0, r.output
    assert "live partition merge is disabled" in r.output and "busy" in r.output, (calls, r.output)
    st = Store(root)
    names = {n for (n,) in st._connect().execute("SELECT name FROM partitions").fetchall()}
    st.close()
    assert {"src", "dst"} <= names, names


def test_p2_fence_refusal_names_hub_pause(tmp_path, monkeypatch):
    """Pins #m5-2's refusal text: preview offline, the fence sees an up daemon."""
    _offline_root(tmp_path, monkeypatch)
    _seq_require(monkeypatch, ["absent", "up"])
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code != 0, r.output
    assert "hub pause" in r.output and "hub resume" in r.output, r.output


def test_p3_remapped_counts_exactly_the_rewritten_bits(s):
    """`remapped` == number of fragment bits whose (concept, entity) pack changed: one
    collided bit with both halves remapped -> exactly 1; an untouched DST bit -> 0."""
    with s.with_partition("src"):
        sk = s.add_concept("k"); se = s.upsert_entity(kind="doc", name="o.md")
        s.link("mentions", sk, se)
    with s.with_partition("dst"):
        dk = s.add_concept("k"); de = s.upsert_entity(kind="doc", name="o.md")
        other = s.add_concept("other"); y = s.upsert_entity(kind="doc", name="y.md")
        s.link("mentions", other, y)
    s.flush_fragments()
    before = _rows_fragment_repair_audit_r4(s)
    expect = 0
    idmap = {sk: dk, se: de}
    mask = (1 << 32) - 1
    for _k, bits in before.items():
        for b in bits:
            c, e = b >> 32, b & mask
            if c in idmap or e in idmap:
                expect += 1
    rep = s.merge_partition("src", "dst")["fragments_repair"]
    assert rep["remapped"] == expect and expect >= 1, (rep, expect, before)


def test_p4_offline_merge_cli_prints_the_true_remapped_count(tmp_path, monkeypatch):
    """Kills R5 (CLI prints a constant): the seed's one collided bit prints remapped=1+."""
    root = _offline_root(tmp_path, monkeypatch)
    r = CliRunner().invoke(cli_mod.main, ["partition", "merge", "src", "dst", "-y"])
    assert r.exit_code == 0, r.output
    m = re.search(r"remapped=(\d+)", r.output)
    assert m and int(m.group(1)) >= 1, r.output


# ---- folded from test_bug111_repair_dead_concept_links.py: bug-111: the fragment repair re-added a dead-concept bit from `entity_links`, and an inges 

def _all_bits(s: Store) -> set[int]:
    out: set[int] = set()
    for bm in s._read_all_fragment_rows().values():
        out |= set(bm)
    return out


def _orphan_link(s: Store, linkage: str = "part-of") -> tuple[int, int]:
    """A live entity E with an `entity_links` row to a concept id that exists nowhere."""
    e = s.upsert_entity(kind="concept", name="architecture-readme")
    parent = s.upsert_entity(kind="concept", name="heading")
    s.add_linkage_type(linkage)
    s.link(linkage, parent, e); s.flush_fragments()
    con = s._connect()._duck
    lid = con.execute("SELECT id FROM linkage_types WHERE name=?", [linkage]).fetchone()[0]
    dead = 2_791_209
    assert con.execute("SELECT count(*) FROM entities WHERE id=?", [dead]).fetchone()[0] == 0
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, ?, ?)",
                [e, lid, dead])
    return e, dead


def test_apply_does_not_restore_a_dead_concept_bit_from_entity_links(s, tmp_path):
    e, dead = _orphan_link(s)
    bit = (dead << _CONCEPT_SHIFT) | e
    applied = s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    assert bit not in _all_bits(s), "the repair wrote a bit whose concept does not exist"
    assert applied["links_dead_concept"] == 1, applied
    again = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert again["dropped_dead_concept"] == 0, again       # the cliquedb symptom
    assert again["rows_changed"] == 0, again                # idempotent: a fixed point
    assert again["links_dead_concept"] == 1, again          # the orphan row stays visible


def test_a_dead_concept_bit_already_in_a_fragment_is_dropped_once_and_stays_dropped(s, tmp_path):
    e, dead = _orphan_link(s)
    bit = (dead << _CONCEPT_SHIFT) | e
    pid = s._partition_id
    rows = s._read_all_fragment_rows()
    rows[(pid, "part-of")] = rows[(pid, "part-of")] | BitMap64([bit])
    with s.transaction():
        s._write_all_fragment_rows(rows)
    s._clear_fragment_caches()
    first = s.repair_fragments(dry_run=False, manifest_dir=tmp_path / "m")
    assert first["dropped_dead_concept"] == 1 and first["manifest"], first
    assert bit not in _all_bits(s)
    second = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert second["dropped_dead_concept"] == 0 and second["rows_changed"] == 0, second


def test_as_memory_ingest_replacing_a_doc_entity_leaves_no_orphan_links(s, tmp_path):
    md = tmp_path / "note.md"
    md.write_text('---\ngmd: "0.1"\nid: note\ntitle: "Note"\ntags: [t]\n---\n'
                  "# Note {#root}\n\n## Part {#part}\n\nBody about [[other]].\n")
    ingest_gmd_paths(s, [md])                       # kind='doc' entity + heading part-of links
    con = s._connect()._duck
    doc_id = con.execute("SELECT id FROM entities WHERE kind='doc' AND name='note'").fetchone()
    assert doc_id is not None
    ingest_gmd_paths(s, [md], as_memory=True)       # drops the doc entity for the memory row
    orphans = con.execute(
        "SELECT count(*) FROM entity_links l WHERE NOT EXISTS "
        "(SELECT 1 FROM entities e WHERE e.id = l.entity_id) OR (NOT EXISTS "
        "(SELECT 1 FROM entities e WHERE e.id = l.concept_id) AND NOT EXISTS "
        "(SELECT 1 FROM concepts c WHERE c.id = l.concept_id))").fetchone()[0]
    assert orphans == 0, "the as-memory doc drop left entity_links rows naming a deleted id"
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead"] == 0 and rep["dropped_dead_concept"] == 0, rep


# ---- ch-bsd r1 (bsd-bug111-repair-dead-links-0f268f5) -------------------------------------------

def _cross_partition_part_of(s: Store) -> tuple[int, int]:
    """Doc D in partition `mem`; entity E in the default partition; E part-of D (probe1)."""
    s.add_linkage_type("part-of")
    with s.with_partition("mem"):
        d = s.upsert_entity(kind="doc", name="d.md")
    e = s.upsert_entity(kind="concept", name="e")
    s.link("part-of", d, e); s.flush_fragments()
    return d, e


def test_purge_clears_a_concept_bit_that_lives_in_another_partition(s, tmp_path):
    d, e = _cross_partition_part_of(s)
    with s.with_partition("mem"):
        s.purge_entity(d)
    s.flush_fragments()
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead_concept"] == 0 and rep["dropped_dead"] == 0, rep


def test_purge_under_a_foreign_binding_clears_the_entitys_own_bit(s, tmp_path):
    d, e = _cross_partition_part_of(s)
    with s.with_partition("mem"):
        s.purge_entity(e)                      # E lives in the default partition
    s.flush_fragments()
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead"] == 0 and rep["dropped_dead_concept"] == 0, rep


def test_bulk_purge_clears_bits_in_every_partition(s, tmp_path):
    d, e = _cross_partition_part_of(s)
    with s.with_partition("mem"):
        s._bulk_purge_ids([(d, "doc", "d.md")])
    s.flush_fragments()
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["dropped_dead_concept"] == 0 and rep["dropped_dead"] == 0, rep


def test_links_dead_entity_counts_the_orphan_share_of_links_skipped(s, tmp_path):
    c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="a.md")
    s.add_linkage_type("mentions"); s.link("mentions", c, e); s.flush_fragments()
    con = s._connect()._duck
    lid = con.execute("SELECT id FROM linkage_types WHERE name='mentions'").fetchone()[0]
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, ?, ?)",
                [987_654, lid, c])
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["links_dead_entity"] == 1 and rep["links_skipped"] == 1, rep


def _memo(tmp_path, name="note", sub="mem"):
    md = tmp_path / sub / f"{name}.md"
    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text(f'---\ngmd: "0.1"\nid: {name}\ntitle: "N"\ntags: [t]\n---\n'
                  f"# N {{#root}}\n\n## Part {{#part}}\n\nBody.\n")
    return md


def test_a_failed_doc_drop_is_counted_reported_printed_and_bridged(s, tmp_path, monkeypatch,
                                                                     capsys):
    from refmatrix.cli import _bridge_stats

    md = _memo(tmp_path)
    ingest_gmd_paths(s, [md])

    def _boom(*a, **k):
        raise RuntimeError("purge refused")
    monkeypatch.setattr(s, "purge_entity", _boom)
    stats = ingest_gmd_paths(s, [md], as_memory=True)       # verbose stays False
    assert len(stats.doc_drop_failed) == 1, stats.doc_drop_failed
    assert "purge refused" in stats.doc_drop_failed[0][1]
    assert stats.as_dict()["doc_drop_failed"][0][0] == str(md)
    assert "doc_drop_failed: 1" in stats.report()
    assert "doc->memory cleanup failed" in capsys.readouterr().out
    out: dict = {}
    _bridge_stats(out, stats.as_dict())
    assert out["doc_drop_failed"] and out["doc_drop_failed"][0]["path"] == str(md), out


def test_a_failed_vector_delete_counts_as_a_failed_doc_drop(s, tmp_path, monkeypatch):
    md = _memo(tmp_path)
    ingest_gmd_paths(s, [md])
    real = s.purge_entity

    def _lance_fails(eid, **k):
        s.vector_delete_failures = getattr(s, "vector_delete_failures", 0) + 1
        return real(eid, **k)
    monkeypatch.setattr(s, "purge_entity", _lance_fails)
    stats = ingest_gmd_paths(s, [md], as_memory=True)
    assert len(stats.doc_drop_failed) == 1 and "vector delete" in stats.doc_drop_failed[0][1]


def test_as_memory_ingest_does_not_purge_a_same_id_doc_at_another_path(s, tmp_path):
    project_doc = _memo(tmp_path, sub="docs")             # project doc, GMD id "note"
    memory_file = _memo(tmp_path, sub="mem")               # memory file, same id
    ingest_gmd_paths(s, [project_doc])
    con = s._connect()._duck
    before = con.execute("SELECT id FROM entities WHERE kind='doc' AND name='note'").fetchall()
    assert len(before) == 1
    ingest_gmd_paths(s, [memory_file], as_memory=True)
    after = con.execute("SELECT id FROM entities WHERE kind='doc' AND name='note'").fetchall()
    assert after == before, "a different file's doc entity was purged by name alone"


# ---- ch-bsd r2 (bsd-bug111-r2-remedy-129366b) ----------------------------------------------------

def test_links_dead_entity_is_not_links_skipped_when_a_linkage_is_unknown(s, tmp_path):
    """D1: an unknown-linkage row is skipped but its entity is alive — not an orphan."""
    c = s.add_concept("k"); e = s.upsert_entity(kind="doc", name="a.md")
    s.add_linkage_type("mentions"); s.link("mentions", c, e); s.flush_fragments()
    con = s._connect()._duck
    lid = con.execute("SELECT id FROM linkage_types WHERE name='mentions'").fetchone()[0]
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, ?, ?)",
                [987_654, lid, c])                                   # dead entity
    con.execute("INSERT INTO entity_links (entity_id, linkage_id, concept_id) VALUES (?, ?, ?)",
                [e, 99_999, c])                                      # unknown linkage, live entity
    rep = s.repair_fragments(dry_run=True, manifest_dir=tmp_path / "m")
    assert rep["links_skipped"] == 2 and rep["links_dead_entity"] == 1, rep


def test_purge_never_upserts_a_partition(s, monkeypatch):
    """r2 #1: the per-partition clear swaps the binding directly; `with_partition` (an INSERT OR
    IGNORE + commit + lookup per partition per purge, and no damaged-zonemap fallback) is not on
    the purge path."""
    d, e = _cross_partition_part_of(s)

    def _no(*a, **k):
        raise AssertionError("purge went through with_partition")
    monkeypatch.setattr(s, "with_partition", _no)
    s.purge_entity(e)
    s._bulk_purge_ids([(d, "doc", "d.md")])
    assert s.partition_name == s._partition_name  # binding restored


def _linked_dir(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    return real, link


def test_doc_drop_matches_a_doc_stored_under_the_symlinked_path(s, tmp_path):
    """I2: both ingests pass the symlinked path; the stored path is the unresolved string."""
    real, link = _linked_dir(tmp_path)
    md = _memo(real, sub=".")
    via = link / md.name
    ingest_gmd_paths(s, [via])
    con = s._connect()._duck
    assert con.execute("SELECT path FROM entities WHERE kind='doc' AND name='note'"
                       ).fetchone()[0] == str(via)
    ingest_gmd_paths(s, [via], as_memory=True)
    assert con.execute("SELECT count(*) FROM entities WHERE kind='doc' AND name='note'"
                       ).fetchone()[0] == 0


def test_doc_drop_matches_a_doc_stored_under_the_resolved_path(s, tmp_path):
    """I3: the doc was ingested by its real path, the memory bridge passes the symlinked one."""
    real, link = _linked_dir(tmp_path)
    md = _memo(real, sub=".")
    ingest_gmd_paths(s, [md.resolve()])
    ingest_gmd_paths(s, [link / md.name], as_memory=True)
    con = s._connect()._duck
    assert con.execute("SELECT count(*) FROM entities WHERE kind='doc' AND name='note'"
                       ).fetchone()[0] == 0
