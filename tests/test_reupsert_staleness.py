"""A no-op re-upsert must NOT bump `entities.updated_at`.

Regression guard for the ingest->embed coupling: every re-ingest used to set
`updated_at = excluded.updated_at` unconditionally, so an unchanged entity looked
freshly modified each cycle. `pending_embeddings` keys staleness on
`vectors_updated_at < updated_at`, so the whole store re-staled (the ~2709-vector
re-embed tax) on every no-op ingest. `updated_at` now advances only when an
embedding-/content-relevant field actually changes. Both upsert paths covered.
"""
from __future__ import annotations

import refmatrix.store as store_mod
from refmatrix.store import Store


def _clock(monkeypatch, start: float = 1000.0):
    """Deterministic, monotonic-on-demand clock for store.time.time()."""
    box = {"t": start}
    monkeypatch.setattr(store_mod.time, "time", lambda: box["t"])
    return box


def _updated_at(s: Store, eid: int) -> float:
    return s._connect().execute(
        "SELECT updated_at FROM entities WHERE id=?", (eid,)
    ).fetchone()[0]


def _mark_embedded(s: Store, eid: int, ts: float) -> None:
    con = s._connect()
    con.execute("UPDATE entities SET vectors_updated_at=? WHERE id=?", (ts, eid))
    con.commit()


def test_noop_reupsert_does_not_bump_updated_at(tmp_path, monkeypatch):
    clock = _clock(monkeypatch)
    s = Store(tmp_path / ".refmatrix")
    s.init()

    eid = s.upsert_entity("code", "pkg/mod.py", path="/abs/pkg/mod.py",
                          tldr="def f(x): summary")
    u1 = _updated_at(s, eid)
    assert u1 == 1000.0

    # Same content re-ingested later in time -> updated_at must NOT move.
    clock["t"] = 2000.0
    eid2 = s.upsert_entity("code", "pkg/mod.py", path="/abs/pkg/mod.py",
                           tldr="def f(x): summary")
    assert eid2 == eid
    assert _updated_at(s, eid) == u1, "no-op re-upsert bumped updated_at"

    # A real tldr change -> updated_at advances to the new now.
    clock["t"] = 3000.0
    s.upsert_entity("code", "pkg/mod.py", path="/abs/pkg/mod.py",
                    tldr="def f(x): NEW summary")
    assert _updated_at(s, eid) == 3000.0
    s.close()


def test_noop_reupsert_keeps_vector_fresh(tmp_path, monkeypatch):
    clock = _clock(monkeypatch)
    s = Store(tmp_path / ".refmatrix")
    s.init()

    eid = s.upsert_entity("code", "a.py", path="/a.py", tldr="alpha")
    # Simulate the embed pass having vectorized it at the same instant.
    _mark_embedded(s, eid, 1000.0)
    assert [r[0] for r in s.pending_embeddings(kinds=["code"])] == []

    # No-op re-ingest later: the vector must stay fresh (no re-embed tax).
    clock["t"] = 2000.0
    s.upsert_entity("code", "a.py", path="/a.py", tldr="alpha")
    assert s.pending_embeddings(kinds=["code"]) == [], \
        "no-op re-ingest re-staled an unchanged vector"

    # Content change re-stales exactly that entity.
    clock["t"] = 3000.0
    s.upsert_entity("code", "a.py", path="/a.py", tldr="alpha PRIME")
    assert [r[0] for r in s.pending_embeddings(kinds=["code"])] == [eid]
    s.close()


def test_bulk_upsert_noop_does_not_bump_updated_at(tmp_path, monkeypatch):
    clock = _clock(monkeypatch)
    s = Store(tmp_path / ".refmatrix")
    s.init()

    rows = [
        ("code", "one.py", "/one.py", "tldr one", None),
        ("code", "two.py", "/two.py", "tldr two", None),
    ]
    ids = s.bulk_upsert_entity(rows)
    u_before = {i: _updated_at(s, i) for i in ids}
    assert set(u_before.values()) == {1000.0}

    # Identical bulk re-upsert later -> no row bumps.
    clock["t"] = 2000.0
    s.bulk_upsert_entity(rows)
    for i in ids:
        assert _updated_at(s, i) == u_before[i], "bulk no-op bumped updated_at"

    # Change just one row's tldr -> only that row advances.
    clock["t"] = 3000.0
    s.bulk_upsert_entity([
        ("code", "one.py", "/one.py", "tldr one CHANGED", None),
        ("code", "two.py", "/two.py", "tldr two", None),
    ])
    assert _updated_at(s, ids[0]) == 3000.0
    assert _updated_at(s, ids[1]) == u_before[ids[1]]
    s.close()


# =============================================================================================
# Task 33.1 (stop no-op writes, bug-515, bug-517): R1, R2, R4, R6. An unchanged write appends
# nothing to facts.log and adds no row slot; a changed one writes only what changed. Row slots are
# `duckdb_tables().estimated_size`, the measure bug-515 was found by (an ON CONFLICT DO UPDATE on
# an indexed column deletes and re-inserts the row even when every value is equal).
# =============================================================================================

import json  # noqa: E402
import os  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from tests.test_bridge_move_safety import _with_store  # noqa: E402
from tests.test_gmd_edit_keeps_anchors import (  # noqa: E402,F401  (fixtures are used by name)
    B_MD, PLAIN, _a, _invoke, _write, memdir, proj_daemon, proj_inproc)

_SLOT_TABLES = ("entities", "entity_links", "concepts", "tracked_files", "linkage_evidence")


def _slots_of(con, table: str) -> int:
    return con.execute("SELECT estimated_size FROM duckdb_tables() WHERE table_name = ?",
                       (table,)).fetchone()[0]


def _seq_of(con) -> "int | None":
    row = con.execute("SELECT last_value FROM duckdb_sequences() "
                      "WHERE sequence_name = 'seq_entities_id'").fetchone()
    return None if row is None else row[0]


def _log_size(root: Path) -> int:
    p = Path(root) / "facts.log"
    return p.stat().st_size if p.exists() else 0


def _events_from(root: Path, offset: int) -> list:
    p = Path(root) / "facts.log"
    if not p.exists():
        return []
    with open(p, "rb") as fh:
        fh.seek(offset)
        tail = fh.read().decode("utf-8")
    return [json.loads(ln) for ln in tail.splitlines() if ln.strip()]


def _footprint(root: Path, *, catalog: bool = True) -> dict:
    """facts.log bytes, the row slots of AC-1's tables and the entity sequence, read on the
    throwaway store (the catalog part only when no daemon holds it)."""
    out = {"facts.log bytes": _log_size(root)}
    if catalog:
        def _read(s):
            con = s._connect()
            got = {f"{t} slots": _slots_of(con, t) for t in _SLOT_TABLES}
            got["seq_entities_id"] = _seq_of(con)
            return got
        out.update(_with_store(root, _read))
    return out


def _tree(proj: Path) -> None:
    """Code, plain markdown and GMD (AC-1)."""
    _write(proj / "src" / "mod.py", "def walrus(depth):\n    return depth + 1\n")
    _write(proj / "docs" / "p1.md", PLAIN.format(n=1))
    _write(proj / "docs" / "a.md", _a(keep=True))
    _write(proj / "docs" / "b.md", B_MD)


def _diff(before: dict, after: dict) -> list:
    return [f"{k} grew by {after[k] - before[k]}" if k == "facts.log bytes"
            else f"{k} {before[k]} -> {after[k]}"
            for k in before if after.get(k) != before[k]]


@pytest.mark.parametrize("case", ["ingest", "ingest-gmd", "bridge", "daemon-ingest_path"])
def test_an_unchanged_reingest_writes_nothing(request, case):
    """R1, AC-1: the same tree ingested twice appends 0 bytes to facts.log, adds 0 row slots to
    entities / entity_links / concepts / tracked_files / linkage_evidence and leaves
    seq_entities_id where it was. Through what users call: `rmx ingest`, `rmx ingest-gmd`, the
    memory bridge (`ingest-gmd --as-memory`) and the daemon's `ingest_path` op on a real sandbox
    daemon (facts.log bytes only there: the daemon holds the catalog). At HEAD `ingest-gmd` and
    the bridge already write nothing: guards."""
    if case == "bridge":
        base, root, d = request.getfixturevalue("memdir")
        run = lambda: _invoke(["ingest-gmd", "--as-memory", d])  # noqa: E731
    elif case == "daemon-ingest_path":
        from refmatrix import daemon as dm
        from refmatrix.verbs import payload_ingest
        base, proj, root = request.getfixturevalue("proj_daemon")
        _tree(proj)

        def run():
            r = dm.call(root, "ingest_path", payload_ingest(str(proj)), timeout=120)
            assert r.get("ok"), f"ingest_path op failed: {r}"
    else:
        base, proj, root = request.getfixturevalue("proj_inproc")
        _tree(proj)
        args = ["ingest", proj] if case == "ingest" else ["ingest-gmd", proj / "docs"]
        run = lambda: _invoke(args)  # noqa: E731
    catalog = case != "daemon-ingest_path"
    run()
    before = _footprint(root, catalog=catalog)
    assert before["facts.log bytes"] > 0, f"fixture ({case}): the first ingest logged nothing"
    run()
    after = _footprint(root, catalog=catalog)
    grew = _diff(before, after)
    assert not grew, f"{case}: facts.log grew by " \
        f"{after['facts.log bytes'] - before['facts.log bytes']} bytes on an unchanged " \
        f"re-ingest; all: {grew}"


# ---- R2, R4: the entity upsert, direct (beside R1's commands, SA-2) ------------------------------

@pytest.fixture
def log_store(tmp_path, monkeypatch):
    monkeypatch.setenv("RMX_LOG", "1")
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


def _st(s: Store) -> dict:
    con = s._connect()
    return {"entities": _slots_of(con, "entities"), "concepts": _slots_of(con, "concepts"),
            "seq": _seq_of(con), "log": _log_size(s.root)}


def _ops(events: list, *ops: str) -> list:
    return [e for e in events if e.get("op") in ops]


@pytest.mark.parametrize("case", ["single", "bulk", "concept-with-variants",
                                  "protect-on-a-protected-row", "replayed-event",
                                  "other-partition-new-row"])
def test_an_unchanged_upsert_writes_no_row_and_no_event(log_store, case):
    """R2, AC-2: an unchanged upsert returns the stored id and writes no statement (no row
    slot), no event and no sequence draw, in `upsert_entity`, `bulk_upsert_entity`,
    `add_concept` (its variants' rows and `same_as` links too) and through replay
    (`apply_log_delta` of an event equal to the stored row). A key held in another partition
    is not a match: there the upsert is a new row (guard; mutant: the probe keyed without
    `partition_id`)."""
    s = log_store
    meta = {"k": 1}
    if case == "single":
        first = s.upsert_entity("code", "a.py", path="/a.py", tldr="alpha", meta=meta)
        again = lambda: s.upsert_entity("code", "a.py", path="/a.py", tldr="alpha", meta=meta)  # noqa: E731
    elif case == "bulk":
        rows = [("code", "one.py", "/one.py", "tldr one", meta),
                ("code", "two.py", "/two.py", "tldr two", None)]
        first = s.bulk_upsert_entity(rows)
        again = lambda: s.bulk_upsert_entity(rows)  # noqa: E731
    elif case == "concept-with-variants":
        first = s.add_concept("token_parser", description="parses tokens")
        again = lambda: s.add_concept("token_parser", description="parses tokens")  # noqa: E731
    elif case == "protect-on-a-protected-row":
        first = s.upsert_entity("code", "p.py", path="/p.py", tldr="pinned", protected=True)
        again = lambda: s.upsert_entity("code", "p.py", path="/p.py", tldr="pinned",  # noqa: E731
                                        protected=True)
    elif case == "replayed-event":
        first = s.upsert_entity("code", "r.py", path="/r.py", tldr="replayed", meta=meta)
        line = json.dumps({"ts": 1.0, "op": "entity", "kind": "code", "name": "r.py",
                           "path": "/r.py", "tldr": "replayed", "meta": meta}, sort_keys=True)

        def again():
            off = _log_size(s.root)
            with open(s.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
            s.apply_log_delta(off)
            return first
    else:  # other-partition-new-row
        first = s.upsert_entity("code", "o.py", path="/o.py", tldr="other")
        before = _st(s)
        with s.with_partition("elsewhere"):
            new = s.upsert_entity("code", "o.py", path="/o.py", tldr="other")
        after = _st(s)
        evs = _ops(_events_from(s.root, before["log"]), "entity")
        assert new != first, "an upsert in another partition returned the first partition's id"
        assert after["entities"] == before["entities"] + 1 and len(evs) == 1, \
            f"other partition: slots {before['entities']} -> {after['entities']}, " \
            f"{len(evs)} entity events; a key in another partition is a new row"
        return
    if case == "replayed-event":
        before = _st(s)
        before["log"] += len(line) + 1  # the planted event itself is the test's, not a write
    else:
        before = _st(s)
    got = again()
    after = _st(s)
    assert got == first, f"{case}: the unchanged upsert returned {got}, not the stored {first}"
    assert after["entities"] == before["entities"], \
        f"entities slots {before['entities']} -> {after['entities']} on an unchanged upsert ({case})"
    assert after["concepts"] == before["concepts"], \
        f"concepts slots {before['concepts']} -> {after['concepts']} on an unchanged upsert ({case})"
    evs = _events_from(s.root, before["log"])
    assert not evs, f"{case}: an unchanged upsert logged {len(evs)} event(s): " \
                    f"{sorted({e.get('op') for e in evs})}"
    assert after["seq"] == before["seq"], \
        f"{case}: seq_entities_id {before['seq']} -> {after['seq']} on an unchanged upsert"


def _row(s: Store, name: str) -> tuple:
    return tuple(s._connect().execute(
        "SELECT path, tldr, meta, protected, updated_at FROM entities WHERE name = ?",
        (name,)).fetchone())


@pytest.mark.parametrize("case", ["tldr-only", "meta-only", "path", "protect-rise"])
def test_a_changed_upsert_writes_only_what_changed(log_store, monkeypatch, case):
    """R4, AC-3: a changed upsert writes ONE `entity` event; a `tldr` or `meta` change adds 0
    row slots (it touches no indexed column); a `protected` rise writes one `protect` event;
    `updated_at` moves exactly as today (path / tldr / meta change: to now; a protect rise
    alone: not). Mutant: the probe compares `path` only (tldr-only case)."""
    s = log_store
    clock = _clock(monkeypatch)
    kw = {"path": "/a.py", "tldr": "alpha", "meta": {"k": 1}}
    s.upsert_entity("code", "a.py", **kw)
    for i in range(3):
        s.upsert_entity("code", f"pad{i}.py", path=f"/pad{i}.py")
    clock["t"] = 2000.0
    new = dict(kw)
    protected = False
    if case == "tldr-only":
        new["tldr"] = "alpha changed"
    elif case == "meta-only":
        new["meta"] = {"k": 2}
    elif case == "path":
        new["path"] = "/moved/a.py"
    else:
        protected = True
    before = _st(s)
    s.upsert_entity("code", "a.py", protected=protected, **new)
    after = _st(s)
    path, tldr, meta, prot, updated = _row(s, "a.py")
    assert (path, tldr, json.loads(meta), prot) == (new["path"], new["tldr"], new["meta"],
                                                    1 if protected else 0), \
        f"{case}: the stored row is not the new values: {(path, tldr, meta, prot)}"
    if case in ("tldr-only", "meta-only"):
        assert after["entities"] == before["entities"], \
            f"entities slots {before['entities']} -> {after['entities']} on a " \
            f"{case.replace('-only', '')}-only change"
    evs = _events_from(s.root, before["log"])
    assert len(_ops(evs, "entity")) == 1, \
        f"{case}: {len(_ops(evs, 'entity'))} entity events for one changed upsert"
    assert len(_ops(evs, "protect")) == (1 if protected else 0), \
        f"{case}: {len(_ops(evs, 'protect'))} protect events"
    want_updated = 1000.0 if case == "protect-rise" else 2000.0
    assert updated == want_updated, f"{case}: updated_at {updated}, today's rule gives " \
                                    f"{want_updated}"


# ---- R6: mark_tracked through `rmx sync -f` -----------------------------------------------------

def _tracks(root: Path, offset: int, path: "str | None" = None) -> list:
    return [e for e in _events_from(root, offset)
            if e.get("op") == "track" and (path is None or e.get("path") == path)]


@pytest.mark.parametrize("case", ["same-mtime", "new-mtime", "new-path"])
def test_mark_tracked_writes_only_a_changed_mtime(proj_inproc, case):
    """R6, D2: `rmx sync -f` of an unchanged file (and `mark_tracked` with the stored mtime)
    writes and logs no `track`; a new mtime and a new path log one each, with the new mtime.
    Mutant: `mark_tracked` skipping a changed mtime (new-mtime case)."""
    base, proj, root = proj_inproc
    p = _write(proj / "docs" / "p.md", PLAIN.format(n="p"))
    m = _write(proj / "src" / "m.py", "def narwhal():\n    return 1\n")

    def sync(*files: Path) -> None:
        args = ["sync", "--project-root", proj, "--semantic"]
        for f in files:
            args += ["-f", f.resolve()]
        _invoke(args)
    sync(p, m)
    mark = _log_size(root)
    if case == "same-mtime":
        sync(p, m)
        key, mt = str(p.resolve()), p.stat().st_mtime
        _with_store(root, lambda s: s.mark_tracked(key, mt))
        got = _tracks(root, mark)
        assert not got, f"track event for an unchanged mtime: {got}"
    elif case == "new-mtime":
        _write(p, PLAIN.format(n="p"))
        sync(p)
        got = _tracks(root, mark, str(p.resolve()))
        assert len(got) == 1 and got[0].get("mtime") == p.stat().st_mtime, \
            f"a changed mtime logged {got}, not one track event with the new mtime"
    else:
        q = _write(proj / "docs" / "q.md", PLAIN.format(n="q"))
        sync(q)
        got = _tracks(root, mark, str(q.resolve()))
        assert len(got) == 1 and got[0].get("mtime") == q.stat().st_mtime, \
            f"a new path logged {got}, not one track event"


# ---- green-331 A2: a second pass's relpath twin is not re-made and re-purged ---------------------

_ADR_ONE = ('---\ngmd: "0.1"\nid: proj/0001-walrus-store\ntitle: "ADR-0001: Walrus store"\n'
            'tags: [adr]\n---\n\n# ADR-0001: Walrus store {#root}\n\nThe walrus store.\n')
_ADR_TWO = ('---\ngmd: "0.1"\nid: proj/0002-narwhal-index\ntitle: "ADR-0002: Narwhal index"\n'
            'tags: [adr]\n---\n\n# ADR-0002: Narwhal index {#root}\n\n'
            "Builds on ADR-0001 for the narwhal index.\n")
# `id:` frontmatter and no `gmd:` key, as the packaged practice stance carries: the lenient GMD
# pass named it by its id, the markdown pass by its path; since A5 both name it by its path.
_LENIENT_ID = ("---\nid: practice-walrus-stance\ntitle: \"practice/walrus: the stance\"\n---\n\n"
               "# The walrus stance\n\nPractice: walrus-driven.\n")


@pytest.mark.parametrize("case", ["adr-doc", "lenient-id-doc"])
def test_a_reingest_remakes_no_relpath_twin(proj_inproc, case):
    """green-331 A2 (AC-6 (a)'s residue on the dev store, 2 and 3): `rmx ingest` named an ADR's
    doc and a lenient doc with an `id:` by their relpath in one pass and by their id in the GMD
    pass, so each ingest (the ADR pass) or each edit (the markdown pass) made a relpath row that
    the next ingest's `purge_legacy_relpath_doc` tombstoned. The second ingest of an unchanged
    tree appends nothing; the ADR has no relpath row and its cross-reference lands on the live
    doc row the GMD pass named; the `id:`-only doc (no `gmd:`) is ONE row, named by its path
    (the lead's A5)."""
    base, proj, root = proj_inproc
    if case == "adr-doc":
        _write(proj / "docs" / "adr" / "0001-walrus-store.md", _ADR_ONE)
        _write(proj / "docs" / "adr" / "0002-narwhal-index.md", _ADR_TWO)
        rels = ["docs/adr/0001-walrus-store.md", "docs/adr/0002-narwhal-index.md"]
    else:
        _write(proj / "docs" / "stance.md", _LENIENT_ID)
        rels = []
    _invoke(["ingest", proj])
    mark = _log_size(root)
    _invoke(["ingest", proj])
    evs = _events_from(root, mark)
    twins = _with_store(root, lambda s: [r[0] for r in s._connect().execute(
        f"SELECT name FROM entities WHERE kind = 'doc' AND name IN "
        f"({', '.join('?' for _ in rels)})", rels).fetchall()]) if rels else []
    if case == "lenient-id-doc":
        docs = _with_store(root, lambda s: sorted(r[0] for r in s._connect().execute(
            "SELECT name FROM entities WHERE kind = 'doc' AND name IN "
            "('docs/stance.md', 'practice-walrus-stance')").fetchall()))
        assert docs == ["docs/stance.md"], \
            f"the `id:`-only doc is not one row named by its path: {docs}"
    assert not evs and not twins, \
        f"{case}: an unchanged re-ingest logged {len(evs)} event(s) " \
        f"{sorted({(e.get('op'), e.get('name') or e.get('e')) for e in evs})[:6]}; relpath " \
        f"rows left: {twins}"
    if case == "adr-doc":
        hit = _with_store(root, lambda s: s._connect().execute(
            "SELECT e.name FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
            "JOIN entities c ON c.id = el.concept_id JOIN entities e ON e.id = el.entity_id "
            "WHERE lt.name = 'related-to' AND c.name = 'adr/0001'").fetchall())
        assert ("proj/0001-walrus-store",) in [tuple(r) for r in hit], \
            f"ADR-0001's cross-reference does not land on its live GMD doc row: {hit}"


def test_a_changed_bulk_upsert_logs_only_its_changed_row(log_store):
    """green-331 mutation pass (mutant m02: `bulk_upsert_entity`'s changed rows not logged
    survived RED's files: no fixture there changes a row the bulk path writes). A batch with one
    row's `tldr` changed and one unchanged logs ONE `entity` event, for the changed row, adds
    no row slot (a `tldr` change touches no indexed column), and a replay of the log holds the
    new `tldr` (AC-3, AC-5 on the bulk path)."""
    s = log_store
    rows = [("code", "one.py", "/one.py", "tldr one", {"k": 1}),
            ("code", "two.py", "/two.py", "tldr two", None)]
    s.bulk_upsert_entity(rows)
    before = _st(s)
    s.bulk_upsert_entity([rows[0], ("code", "two.py", "/two.py", "tldr two changed", None)])
    after = _st(s)
    evs = _events_from(s.root, before["log"])
    assert [(e.get("op"), e.get("name"), e.get("tldr")) for e in evs] == \
        [("entity", "two.py", "tldr two changed")], \
        f"a changed bulk upsert logged {[(e.get('op'), e.get('name')) for e in evs]}, not one " \
        f"entity event for two.py"
    assert after["entities"] == before["entities"] and after["seq"] == before["seq"], \
        f"entities slots {before['entities']} -> {after['entities']}, seq {before['seq']} -> " \
        f"{after['seq']} on a tldr-only bulk change"
    s.close()
    fresh = s.root.parent / "replay" / ".refmatrix"
    fresh.mkdir(parents=True)
    f = Store(fresh)
    f.init()
    f.close()
    (fresh / "facts.log").write_bytes((s.root / "facts.log").read_bytes())
    f = Store(fresh)
    f.rebuild_index_from_log()
    got = f._connect().execute("SELECT tldr FROM entities WHERE name = 'two.py'").fetchone()
    f.close()
    assert got is not None and got[0] == "tldr two changed", \
        f"a replay of the log holds tldr {got}, not the changed one"


# ---- fix round 331b (bsd-331 B1, M2): the sync route names a GMD ADR and an `id:` doc as ingest does

_GMD_CITER = ('---\ngmd: "0.1"\nid: proj/walrus-notes\ntitle: "Walrus notes"\ntags: [t]\n---\n\n'
              "# Walrus notes {#root}\n\nThe store follows ADR-0001.\n")
_PLAIN_CITER = "# Notes\n\nThe store follows ADR-0001.\n"


def _adr_xref(root: Path, citer: str) -> "tuple[int, int]":
    """(`related-to(adr/0001, citer)` links, their evidence rows)."""
    def _read(s):
        con = s._connect()
        q = ("FROM {t} x JOIN linkage_types lt ON lt.id = x.linkage_id "
             "JOIN entities c ON c.id = x.concept_id JOIN entities e ON e.id = x.entity_id "
             "WHERE lt.name = 'related-to' AND c.name = 'adr/0001' AND e.name = ?")
        return (con.execute("SELECT count(*) " + q.format(t="entity_links"),
                            (citer,)).fetchone()[0],
                con.execute("SELECT count(*) " + q.format(t="linkage_evidence"),
                            (citer,)).fetchone()[0])
    return _with_store(root, _read)


@pytest.mark.parametrize("first", ["rmx-sync", "rmx-ingest"])
@pytest.mark.parametrize("citer", ["gmd-citer", "plain-citer"])
def test_an_adr_cross_reference_survives_a_sync_of_its_citer(proj_inproc, citer, first):
    """bsd-331 B1: with every ADR a GMD file (its doc row named by its id since A2), `rmx sync`
    resolved `ADR-NNNN` only by an ADR's relpath row (or `name LIKE '%/adr/%'`), so a sync of
    an edited citer re-wrote no `related-to(adr/0001, citer)`: the scope unlinked it and its
    evidence went. The tree is first indexed by `rmx sync` or by `rmx ingest`; after the citer's
    edit and its `rmx sync -f`, the edge and its evidence are there."""
    base, proj, root = proj_inproc
    adrs = [_write(proj / "docs" / "adr" / "0001-walrus-store.md", _ADR_ONE),
            _write(proj / "docs" / "adr" / "0002-narwhal-index.md", _ADR_TWO)]
    if citer == "gmd-citer":
        name, text = "proj/walrus-notes", _GMD_CITER
    else:
        name, text = "docs/notes.md", _PLAIN_CITER
    c = _write(proj / "docs" / "notes.md", text)

    def sync(*files: Path) -> None:
        args = ["sync", "--project-root", proj, "--semantic"]
        for f in files:
            args += ["-f", f.resolve()]
        _invoke(args)
    if first == "rmx-sync":
        sync(*adrs, c)
    else:
        _invoke(["ingest", proj])
    before = _adr_xref(root, name)
    assert before[0] == 1 and before[1] >= 1, \
        f"{citer}: after the first {first} the citer {name} has {before[0]} " \
        f"related-to(adr/0001) link(s) and {before[1]} evidence row(s), not 1 and >= 1"
    _write(c, text.replace("follows ADR-0001.", "follows ADR-0001, as edited."))
    sync(c)
    after = _adr_xref(root, name)
    assert after == before, \
        f"{citer}: the `rmx sync` of the edited citer left {after[0]} related-to(adr/0001) " \
        f"link(s) and {after[1]} evidence row(s), not {before} (its ADR cross-ref was unlinked)"


@pytest.mark.parametrize("first", ["rmx-sync", "rmx-ingest"])
def test_an_id_only_doc_gets_no_relpath_twin_and_no_tombstone_on_any_route(proj_inproc, first):
    """bsd-331 M2, as the lead ruled it (A5 (b), with L329 (2)'s guard): a plain `.md` with
    `id:` and no `gmd:` is named by its PATH on both routes. At 8c40228d `rmx ingest` named
    `docs/stance.md` by its id while sync named it by its relpath, so each sync re-made the
    relpath row and the next ingest tombstoned it. Through `rmx sync`, `rmx ingest` and
    `rmx sync` again (after an edit), in either order of the first two: after every step ONE
    doc row `docs/stance.md`, no row named by the id (`practice-walrus-stance`, or one of its
    anchors), and no `tombstone` in the log."""
    base, proj, root = proj_inproc
    p = _write(proj / "docs" / "stance.md", _LENIENT_ID)
    sync = ["sync", "--project-root", proj, "--semantic", "-f", p.resolve()]
    steps = [("rmx sync", sync), ("rmx ingest", ["ingest", proj])]
    if first == "rmx-ingest":
        steps.reverse()
    steps.append(("edit and rmx sync", sync))
    problems = []
    for what, args in steps:
        if what.startswith("edit"):
            _write(p, _LENIENT_ID.replace("walrus-driven.", "walrus-driven, edited."))
        _invoke(args)
        by_path, by_id = _with_store(root, lambda s: s._connect().execute(
            "SELECT count(*) FILTER (WHERE name = 'docs/stance.md'), "
            "count(*) FILTER (WHERE name = 'practice-walrus-stance' "
            "OR name LIKE 'practice-walrus-stance#%') FROM entities WHERE kind = 'doc'"
        ).fetchone())
        if by_path != 1:
            problems.append(f"{by_path} doc row(s) docs/stance.md after {what}, not 1")
        if by_id:
            problems.append(f"{by_id} id-named practice-walrus-stance row(s) after {what}")
    tombs = [e.get("name") for e in _events_from(root, 0) if e.get("op") == "tombstone"]
    if tombs:
        problems.append(f"tombstone event(s) for {tombs}")
    assert not problems, "; ".join(problems)


@pytest.mark.parametrize("case", ["untracked-unsupported-file", "tracked-file-deleted"])
def test_purge_path_logs_untrack_only_for_a_tracked_row(proj_inproc, case):
    """bsd-331 S2's sync leg (AC-6 (d), green-331): an unchanged `rmx sync -f` of the tree
    logged one `untrack` per ignored or unsupported file it purged, 82 events on the dev
    corpus, though nothing was tracked or removed. `purge_path` logs `untrack` only for a
    tracked row it deleted: an untracked unsupported file synced twice logs nothing; a tracked
    file deleted and then synced logs exactly its one `untrack` (bug-670: both sides of the
    rule, so neither an always-log nor a never-log `purge_path` passes)."""
    base, proj, root = proj_inproc
    sync = ["sync", "--project-root", proj, "--semantic", "-f"]
    if case == "untracked-unsupported-file":
        f = _write(proj / "notes" / "scratch.xyz", "not an indexed file type\n")
        mark = _log_size(root)
        for _ in range(2):
            _invoke(sync + [f.resolve()])
        evs = _events_from(root, mark)
        assert not evs, f"a sync of an untracked unsupported file logged " \
                        f"{[(e.get('op'), e.get('path')) for e in evs]}"
        return
    f = _write(proj / "src" / "gone.py", "def walrus():\n    return 1\n")
    key = str(f.resolve())
    _invoke(sync + [key])
    assert _with_store(root, lambda s: s.get_tracked_mtime(key)) is not None, \
        "fixture: the synced file is not tracked"
    mark = _log_size(root)
    f.unlink()
    _invoke(sync + [key])
    untracks = [e.get("path") for e in _events_from(root, mark) if e.get("op") == "untrack"]
    assert untracks == [key], \
        f"a tracked file deleted and synced logged untrack for {untracks}, not once for {key}"
