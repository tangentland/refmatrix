"""bug-117: a rebuild from facts.log dropped every link / evidence row whose CONCEPT end is not an
entity of kind `concept` — a doc anchor, a memory row, a code symbol used as a `rel:` target.

The write side logged only the concept's NAME (`c`); the replay side looked it up as kind
`concept`. On cliquedb all 14,745 dead-concept evidence rows were `rel:` edges of that shape, found
by ch-bsd plan-16/22 r7 (`#code-facts`) while 22.2's replay-order rule was being specified.
"""
from __future__ import annotations

import json

import pytest

from refmatrix.store import Store


@pytest.fixture
def log_on(monkeypatch):
    monkeypatch.setenv("RMX_LOG", "1")
    yield


def _links(s: Store) -> set:
    con = s._connect()
    return {
        (lt, ck, cn, ek, en)
        for lt, ck, cn, ek, en in con.execute(
            """SELECT lt.name, c.kind, c.name, e.kind, e.name
               FROM entity_links el
               JOIN linkage_types lt ON lt.id = el.linkage_id
               JOIN entities c ON c.id = el.concept_id
               JOIN entities e ON e.id = el.entity_id""").fetchall()
    }


def _evidence(s: Store) -> set:
    con = s._connect()
    return {
        (lt, ck, cn, ek, en, f, ln)
        for lt, ck, cn, ek, en, f, ln in con.execute(
            """SELECT lt.name, c.kind, c.name, e.kind, e.name, ev.file, ev.line
               FROM linkage_evidence ev
               JOIN linkage_types lt ON lt.id = ev.linkage_id
               JOIN entities c ON c.id = ev.concept_id
               JOIN entities e ON e.id = ev.entity_id""").fetchall()
    }


def _seed_non_concept(s: Store) -> None:
    s.add_linkage_type("part-of")
    s.add_linkage_type("depends-on")
    doc = s.upsert_entity(kind="doc", name="adr-0004#rule-no-delete")
    mem = s.upsert_entity(kind="memory", name="feedback_x")
    code = s.upsert_entity(kind="code", name="src/a.py")
    plain = s.add_concept("parser")
    s.link("part-of", doc, code)
    s.link("depends-on", mem, code, weight=0.5)
    s.link("mentions", plain, code)
    s.add_evidence("part-of", doc, code, file="src/a.py", line=7)
    s.add_evidence("depends-on", mem, code, file="src/a.py", line=9)


def test_a_rebuild_keeps_links_and_evidence_whose_concept_is_not_kind_concept(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed_non_concept(s)
    before_links, before_ev = _links(s), _evidence(s)
    assert ("part-of", "doc", "adr-0004#rule-no-delete", "code", "src/a.py") in before_links
    s.rebuild_index_from_log()
    assert _links(s) == before_links, f"lost: {before_links - _links(s)}"
    assert _evidence(s) == before_ev, f"lost: {before_ev - _evidence(s)}"
    s.close()


def test_an_unlink_of_a_non_concept_link_is_honoured_by_the_rebuild(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    doc = s.upsert_entity(kind="doc", name="README.md")
    code = s.upsert_entity(kind="code", name="src/a.py")
    other = s.upsert_entity(kind="code", name="src/b.py")
    s.link("mentions", doc, code)
    s.link("mentions", doc, other)
    s.unlink("mentions", doc, code)
    s.rebuild_index_from_log()
    links = _links(s)
    # The kept sibling makes this test able to fail: at HEAD every doc-concept link is
    # dropped, so "the unlinked one is gone" alone would pass by accident.
    assert ("mentions", "doc", "README.md", "code", "src/b.py") in links, links
    assert ("mentions", "doc", "README.md", "code", "src/a.py") not in links, links
    s.close()


def test_the_compacted_log_rebuilds_non_concept_rows_too(tmp_path, log_on):
    """`dump_catalog_to_log` is what every live facts.log becomes after a compaction."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed_non_concept(s)
    before_links, before_ev = _links(s), _evidence(s)
    s.dump_catalog_to_log()
    dumped = [json.loads(l) for l in s.log_path.read_text().splitlines()]
    # The legacy fallback would rescue these unique names, so assert the dump itself names
    # the kind; otherwise a dump that forgot `c_kind` passes this test by accident.
    assert all(ev.get("c_kind") for ev in dumped if ev.get("op") in ("link", "evidence")), \
        [ev for ev in dumped if ev.get("op") in ("link", "evidence") and not ev.get("c_kind")]
    s.rebuild_index_from_log()
    assert _links(s) == before_links
    assert _evidence(s) == before_ev
    s.close()


def test_the_incremental_replay_resolves_non_concept_rows(tmp_path, log_on):
    """`apply_log_delta` replays events one at a time through `_apply_event_body`."""
    src = Store(tmp_path / "a" / ".refmatrix")
    src.init()
    _seed_non_concept(src)
    want_links, want_ev = _links(src), _evidence(src)
    src.close()
    dst = Store(tmp_path / "b" / ".refmatrix")
    dst.init()
    dst.log_path.write_bytes((tmp_path / "a" / ".refmatrix" / "facts.log").read_bytes())
    dst.apply_log_delta(0)
    assert _links(dst) == want_links, f"lost: {want_links - _links(dst)}"
    assert _evidence(dst) == want_ev
    dst.close()


def _legacy_log(path, events):
    with open(path, "w") as fh:
        for i, ev in enumerate(events):
            fh.write(json.dumps({"ts": 1000.0 + i, **ev}) + "\n")


def test_a_legacy_event_without_c_kind_resolves_by_unique_name(tmp_path, log_on):
    """Every log written before this fix carries no `c_kind`. A name held by exactly one
    entity in the partition resolves to it; a `concept` of that name still wins (the old rule)."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _legacy_log(s.log_path, [
        {"op": "entity", "kind": "doc", "name": "README.md"},
        {"op": "entity", "kind": "code", "name": "src/a.py"},
        {"op": "entity", "kind": "concept", "name": "parser"},
        {"op": "entity", "kind": "doc", "name": "parser"},
        {"op": "link", "linkage": "mentions", "c": "README.md", "e_kind": "code", "e": "src/a.py"},
        {"op": "link", "linkage": "mentions", "c": "parser", "e_kind": "code", "e": "src/a.py"},
        {"op": "evidence", "linkage": "mentions", "c": "README.md", "e_kind": "code",
         "e": "src/a.py", "file": "src/a.py", "line": 3},
    ])
    s.rebuild_index_from_log()
    links = _links(s)
    assert ("mentions", "doc", "README.md", "code", "src/a.py") in links
    assert ("mentions", "concept", "parser", "code", "src/a.py") in links
    assert ("mentions", "doc", "parser", "code", "src/a.py") not in links
    assert ("mentions", "doc", "README.md", "code", "src/a.py", "src/a.py", 3) in _evidence(s)
    s.close()


def test_an_ambiguous_legacy_name_is_counted_never_guessed(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _legacy_log(s.log_path, [
        {"op": "entity", "kind": "doc", "name": "notes"},
        {"op": "entity", "kind": "memory", "name": "notes"},
        {"op": "entity", "kind": "code", "name": "src/a.py"},
        {"op": "link", "linkage": "mentions", "c": "notes", "e_kind": "code", "e": "src/a.py"},
        {"op": "evidence", "linkage": "mentions", "c": "notes", "e_kind": "code",
         "e": "src/a.py", "file": "x", "line": 1},
    ])
    out = s.rebuild_index_from_log()
    assert not any(l[2] == "notes" for l in _links(s)), "an ambiguous name was guessed"
    assert out.get("links_unresolved") == 1, out
    assert out.get("evidence_unresolved") == 1, out
    s.close()


def test_new_link_and_evidence_events_carry_the_concept_kind(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed_non_concept(s)
    evs = [json.loads(l) for l in s.log_path.read_text().splitlines()]
    for ev in evs:
        if ev.get("op") in ("link", "unlink", "evidence"):
            assert ev.get("c_kind"), ev
    s.close()


def test_the_ingest_recorder_uses_the_edge_format_and_keeps_span_end(tmp_path):
    """The parallel-ingest recorder spelled an edge `src` / `dst` and silently dropped
    `span_end` from evidence. It now writes the one edge format (`edge_records`), so a
    recorded evidence row reaches the store with every field it was given."""
    from refmatrix.ingest_records import RecordingStore, apply_record
    rs = RecordingStore("a.md", str(tmp_path / "a.md"))
    c = rs.add_concept("parser")
    rs.add_evidence("mentions", c, "@doc", file="a.md", line=3, span_end=9)
    rec = rs.record
    ev = [op for op in rec.ops if op["op"] == "evidence"][0]
    assert {"linkage", "c_kind", "c", "e_kind", "e"} <= set(ev), ev
    s = Store(tmp_path / ".refmatrix")
    s.init()
    apply_record(s, rec)
    con = s._connect()
    rows = con.execute("SELECT line, span_end FROM linkage_evidence").fetchall()
    assert (3, 9) in [tuple(r) for r in rows], rows
    s.close()


def test_one_name_held_by_two_kinds_keeps_both_edges(tmp_path, log_on):
    """The kind is part of the edge's identity: a doc and a memory both named `notes`, each
    linked, are two edges. Keyed by name alone they collapse into one ambiguous key and both
    are lost (mutation M9)."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    d = s.upsert_entity(kind="doc", name="notes")
    m = s.upsert_entity(kind="memory", name="notes")
    code = s.upsert_entity(kind="code", name="src/a.py")
    s.link("mentions", d, code)
    s.link("mentions", m, code, weight=0.4)
    before = _links(s)
    out = s.rebuild_index_from_log()
    assert _links(s) == before, f"lost: {before - _links(s)}"
    assert out["links_unresolved"] == 0, out
    s.close()


# =============================================================================================
# Task 33.1 R5 (AC-5): a replay of the log equals the catalog, after an unchanged re-ingest,
# after edits (a weight change, a removed `rel:` line, a `**Related:**` label), after a
# `compact-log` followed by an edit, and through `apply_log_delta` onto a copy. A guard at HEAD
# for D3's weight-change events and D1's skipped no-op events (mutants: a changed row not
# logged; `bulk_link`'s weight change written but not logged).
# =============================================================================================

import os  # noqa: E402
import shutil  # noqa: E402
from pathlib import Path  # noqa: E402

import rmx_sandbox  # noqa: E402
from tests.test_bridge_move_safety import _with_store  # noqa: E402
from tests.test_gmd_edit_keeps_anchors import (  # noqa: E402,F401  (fixtures are used by name)
    PLAIN, _C_DOC, _b1_doc, _invoke, _write, proj_inproc)


# The GMD pass's gate markers in a doc row's meta: written by the pass's own meta UPDATE with no
# event at HEAD, so a replay never holds them (seen on red-331's first lane run, f7dcee9a: the only
# difference in all four cases). They are the store's own re-derive gate, not a fact the log
# carries; AC-5 compares the rest of the meta. Reported to the lead as a spec issue.
_GATE_KEYS = ("gmd_content_hash", "gmd_pass2_done")


def _meta(m: "str | None") -> "str | None":
    if m is None:
        return None
    d = json.loads(m)
    if isinstance(d, dict):
        d = {k: v for k, v in d.items() if k not in _GATE_KEYS}
    return json.dumps(d, sort_keys=True)


def _state(root: Path) -> dict:
    """The catalog by NAME: entities (key, path, tldr, meta, protected), links with weights,
    evidence."""
    def _read(s):
        con = s._connect()
        ents = sorted(
            (p, k, n, path, tldr, _meta(m), int(prot))
            for p, k, n, path, tldr, m, prot in con.execute(
                "SELECT pa.name, e.kind, e.name, e.path, e.tldr, e.meta, e.protected "
                "FROM entities e JOIN partitions pa ON pa.id = e.partition_id").fetchall())
        links = sorted(
            (lt, ck, cn, ek, en, None if w is None else round(float(w), 6))
            for lt, ck, cn, ek, en, w in con.execute(
                "SELECT lt.name, c.kind, c.name, e.kind, e.name, el.weight FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "JOIN entities c ON c.id = el.concept_id "
                "JOIN entities e ON e.id = el.entity_id").fetchall())
        ev = sorted(
            tuple(r) for r in con.execute(
                "SELECT lt.name, c.kind, c.name, e.kind, e.name, ev.file, ev.line, ev.detail "
                "FROM linkage_evidence ev JOIN linkage_types lt ON lt.id = ev.linkage_id "
                "JOIN entities c ON c.id = ev.concept_id "
                "JOIN entities e ON e.id = ev.entity_id").fetchall())
        return {"entities": ents, "links": links, "evidence": ev}
    return _with_store(root, _read)


def _first_diff(live: dict, got: dict) -> str:
    out = []
    for part in ("entities", "links", "evidence"):
        a, b = set(live[part]), set(got[part])
        if a != b:
            out.append(f"{part}: only in the catalog {sorted(a - b)[:4]}, only in the replay "
                       f"{sorted(b - a)[:4]}")
    return "; ".join(out)


def _replayed(base: Path, root: Path, monkeypatch, how: str) -> dict:
    fresh = base / f"rp-{how}" / "proj" / ".refmatrix"
    fresh.mkdir(parents=True)
    s = Store(fresh)
    s.init()
    s.close()
    shutil.copyfile(root / "facts.log", fresh / "facts.log")
    if how == "rebuild":
        monkeypatch.setenv("REFMATRIX_ROOT", str(fresh))
        try:
            _invoke(["rebuild", "--from-log", "--yes"])
        finally:
            monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    else:
        s = Store(fresh)
        s.apply_log_delta(0)
        s.close()
    return _state(fresh)


def _replay_tree(proj: Path) -> dict:
    docs = proj / "docs"
    files = {"c": _write(docs / "c.md", _C_DOC), "a": _write(docs / "a.md", _b1_doc("adoc", v2=False)),
             "x": _write(docs / "x.md", PLAIN.format(n="x")),
             "y": _write(docs / "y.md", PLAIN.format(n="y")),
             "p": _write(docs / "p.md", "# Plain\n\n**Related:** x.md\n\nA plain doc.\n"),
             "m": _write(proj / "src" / "m.py", "def walrus(depth):\n    return depth\n")}
    return files


def _replay_edit(files: dict) -> None:
    _write(files["a"], _b1_doc("adoc", v2=False)
           .replace("Body names zanzibar zanzibar.", "Body names zanzibar zanzibar zanzibar.")
           .replace("rel: depends-on -> [[cdoc]]\n\n", ""))
    _write(files["p"], "# Plain\n\n**Related:** y.md\n\nA plain doc.\n")


@pytest.mark.parametrize("case", [
    "after-unchanged-reingest", "after-edits", "compact-log-then-edit",
    # The incremental replay keeps evidence rows the catalog deleted (a removed `rel:` line's,
    # the old `Related: x.md` row): bug-247's mechanism (no evidence-drop event) on the slot
    # catch-up path, fixed with plan-31's 31.2, not in 33.1 (lead ruling A3, red-331).
    pytest.param("apply_log_delta-onto-a-copy",
                 marks=pytest.mark.xfail(strict=True, reason="bug-247"))])
def test_a_replay_of_the_log_equals_the_catalog(proj_inproc, monkeypatch, case):
    base, proj, root = proj_inproc
    files = _replay_tree(proj)
    _invoke(["ingest", proj])
    if case == "after-unchanged-reingest":
        _invoke(["ingest", proj])
    else:
        if case == "compact-log-then-edit":
            _invoke(["compact-log", "--force"])
        _replay_edit(files)
        _invoke(["ingest", proj])
    live = _state(root)
    assert live["links"], f"fixture ({case}): the ingest wrote no links"
    got = _replayed(base, root, monkeypatch,
                    "delta" if case == "apply_log_delta-onto-a-copy" else "rebuild")
    assert got == live, f"{case}: the replay of facts.log differs from the catalog: " \
                        f"{_first_diff(live, got)}"


# =============================================================================================
# Task 33.1 R7 (AC-7, bug-248): a rolled-back transaction leaves no event and no bit. Inside the
# outermost `transaction()` events go to a spool (`facts.log.txn`), appended to facts.log at
# COMMIT and removed at ROLLBACK; a mutated fragment is copied first and restored at ROLLBACK.
#
# The planted `.committed` spool follows the lead's answer A1 (red-331 question 1, choice (c),
# folded into the spec): the log's size before the append is in the NAME,
# `facts.log.txn.committed.<size>`, set by the one rename at COMMIT, and the spool's bytes are
# exactly the event lines to append (what the recovery's prefix check compares). A leftover plain
# `facts.log.txn` holds event lines only. "The writer's open" is `Store(root)._connect()` (the
# non-read-only open).
# =============================================================================================

def _store_at(prefix: str) -> "tuple[Path, Store]":
    base = Path(rmx_sandbox.short_root(prefix)).resolve()
    root = base / "proj" / ".refmatrix"
    s = Store(root)
    s.init()
    return root, s


def _frag(s: Store, linkage: str = "mentions") -> frozenset:
    return frozenset(s._load_fragment(linkage))


def _seeded(prefix: str) -> "tuple[Path, Store, dict]":
    """A store with one committed, flushed link (so facts.log and the fragment exist)."""
    root, s = _store_at(prefix)
    ids = {"c": s.add_concept("walrus"), "e": s.upsert_entity("code", "src/a.py", path="/a.py")}
    s.link("mentions", ids["c"], ids["e"])
    s.flush_fragments()
    return root, s, ids


class _Boom(RuntimeError):
    pass


def _raise_after_writes(s: Store, ids: dict) -> None:
    with pytest.raises(_Boom):
        with s.transaction():
            eid = s.upsert_entity("code", "src/rolled.py", path="/rolled.py", tldr="rolled")
            s.link("mentions", ids["c"], eid)
            s.add_memory(name="rolled_memory", content="a memory the rollback takes")
            raise _Boom("raised after an entity, a link and a memory")


def _no_rows(root: Path, monkeypatch, base: Path) -> list:
    """Names of the rolled-back rows a fresh replay of facts.log brings back."""
    fresh = base / "replay" / "proj" / ".refmatrix"
    fresh.mkdir(parents=True)
    f = Store(fresh)
    f.init()
    f.close()
    shutil.copyfile(root / "facts.log", fresh / "facts.log")
    f = Store(fresh)
    f.rebuild_index_from_log()
    got = [r[0] for r in f._connect().execute(
        "SELECT name FROM entities WHERE name IN ('src/rolled.py', 'rolled_memory')").fetchall()]
    f.close()
    return got


def _plant_committed(root: Path, log_size: int, events: bytes) -> Path:
    p = root / f"facts.log.txn.committed.{log_size}"
    p.write_bytes(events)
    return p


def _committed_spools(root: Path) -> list:
    return sorted(q.name for q in root.glob("facts.log.txn.committed.*"))


def _events_blob(*names: str) -> bytes:
    return b"".join(json.dumps({"ts": 1.0, "op": "entity", "kind": "code", "name": n,
                                "path": None, "tldr": None, "meta": None},
                               sort_keys=True).encode() + b"\n" for n in names)


_R7_CASES = ["drain-entry-raises-after-its-first-write", "entity-link-memory-then-raise",
             "nested-scopes", "fragment-dirty-before-the-scope",
             "fragment-first-loaded-inside-the-scope", "leftover-spool",
             "leftover-committed-spool-half-appended", "committed-spool-tail-not-its-prefix",
             "committed-spool-size-past-the-log-end", "append-after-commit-fails-read-only",
             "drain-counts-a-log-behind-entry-applied", "committed-scope"]


def _drain_daemon(root: Path):
    from refmatrix import daemon as dm
    d = dm.Daemon(root)
    s = Store(root)
    s.init()
    d.store = s
    d._log = lambda m: d.__dict__.setdefault("_logs", []).append(m)
    return d


def _plant_entry(root: Path, content: str) -> Path:
    """A spool entry `hook_writes.validate` admits. Written with `ensure_ascii=True`, so a lone
    surrogate in `content` survives as `\\ud800` and json-loads back into the str."""
    from refmatrix import discovery, hook_writes
    part = discovery.resolve_partition(root, cwd=root.parent)
    entry = {"op": "memory_add", "partition": part, "name": "drained_memory",
             "args": {"name": "drained_memory", "content": content, "mtype": "session/digest",
                      "updated_at": 1_800_000_000.0},
             "subject": None, "origin": "stop-hook", "ts": 1_800_000_000.0}
    hook_writes.validate(json.loads(json.dumps(entry)))
    d = hook_writes.spool_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    p = d / hook_writes._spool_name()
    p.write_text(json.dumps(entry, sort_keys=True), encoding="ascii")
    return p


@pytest.mark.parametrize("case", _R7_CASES)
def test_a_rolled_back_transaction_writes_no_event_and_no_bit(monkeypatch, capfd, case):
    """Mutants: the buffer written before COMMIT or on ROLLBACK (every raise case); the inner
    scope flushing it (nested); a rollback reloading the fragment instead of restoring the copy
    (dirty-before); no eviction of a fragment first loaded inside the scope; a `.committed`
    spool appended without the cut (half-appended); a cut before the tail check (tail not its
    prefix); a post-COMMIT failure raised as a plain OSError, so the drain rejects a committed
    entry (read-only). The committed scope is a guard (passes at HEAD)."""
    monkeypatch.setenv("RMX_LOG", "1")
    root, s, ids = _seeded("r7-")
    base = root.parent.parent
    log = root / "facts.log"
    try:
        if case == "drain-entry-raises-after-its-first-write":
            # The apply refuses a lone surrogate at the memory_content INSERT, after
            # `upsert_entity` wrote (and at HEAD logged) the memory's entity row: the C2 probe.
            s.close()
            entry = _plant_entry(root, "a digest with a lone surrogate \ud800 in it")
            d = _drain_daemon(root)
            before = log.read_bytes()
            out = d._drain_hook_writes()
            grew = log.stat().st_size - len(before)
            assert grew == 0, f"facts.log grew by {grew} bytes in a rolled-back transaction " \
                              f"(the drain's rejected entry): {log.read_bytes()[len(before):][:200]!r}"
            assert out.get("bad") == 1 and not entry.exists(), f"fixture: drain {out}"
            return
        if case == "drain-counts-a-log-behind-entry-applied":
            s.close()
            entry = _plant_entry(root, "a good digest")
            d = _drain_daemon(root)
            os.chmod(log, 0o444)
            try:
                out = d._drain_hook_writes()
            finally:
                os.chmod(log, 0o644)
            assert out.get("bad") == 0 and out.get("applied") == 1, \
                f"the drain set aside an entry whose transaction committed (facts.log could " \
                f"not be appended after COMMIT): {out}; logs {d.__dict__.get('_logs')}"
            assert not entry.exists(), "the applied entry's pending file was not removed"
            assert len(_committed_spools(root)) == 1, \
                f"no facts.log.txn.committed.<size> spool was left for the next writer open: " \
                f"{sorted(q.name for q in root.iterdir())}"
            return
        if case == "committed-scope":
            mark = log.stat().st_size
            with s.transaction():
                eid = s.upsert_entity("code", "src/kept.py", path="/kept.py")
                s.link("mentions", ids["c"], eid)
            evs = [json.loads(x) for x in log.read_bytes()[mark:].decode().splitlines() if x]
            ops = [e["op"] for e in evs]
            assert "entity" in ops and "link" in ops and ops.index("entity") < ops.index("link"), \
                f"a committed scope's events are not in the log in their order: {ops}"
            assert s.get_entity("code", "src/kept.py") is not None
            return
        if case == "append-after-commit-fails-read-only":
            from refmatrix import store as store_mod
            raised = None
            try:
                with s.transaction():
                    s.upsert_entity("code", "src/committed.py", path="/committed.py")
                    os.chmod(log, 0o444)
            except Exception as exc:  # noqa: BLE001 -- the assertion below names what it must be
                raised = exc
            finally:
                os.chmod(log, 0o644)
            assert raised is not None, \
                "a facts.log append that fails after COMMIT raised nothing: the events were " \
                "written before COMMIT"
            lbe = getattr(store_mod, "LogBehindError", None)
            assert lbe is not None and isinstance(raised, lbe) and isinstance(raised, OSError) \
                and getattr(raised, "committed", None) is True, \
                f"the post-COMMIT failure is {raised!r}, not a LogBehindError(committed=True)"
            assert s.get_entity("code", "src/committed.py") is not None, \
                "the committed row is not in the catalog"
            assert len(_committed_spools(root)) == 1, \
                f"no facts.log.txn.committed.<size> spool was left for the next writer open: " \
                f"{sorted(q.name for q in root.iterdir())}"
            return
        if case in ("leftover-spool", "leftover-committed-spool-half-appended",
                    "committed-spool-tail-not-its-prefix",
                    "committed-spool-size-past-the-log-end"):
            s.close()
            capfd.readouterr()
            orig = log.read_bytes()
            evs = _events_blob("src/one.py", "src/two.py")
            if case == "leftover-spool":
                (root / "facts.log.txn").write_bytes(evs)
                want, gone = orig, root / "facts.log.txn"
            elif case == "leftover-committed-spool-half-appended":
                gone = _plant_committed(root, len(orig), evs)
                log.write_bytes(orig + evs[: len(evs) // 2])
                want = orig + evs
            elif case == "committed-spool-tail-not-its-prefix":
                gone = _plant_committed(root, len(orig), evs)
                tail = _events_blob("src/rewritten.py")
                log.write_bytes(orig + tail)
                want = orig + tail
            else:
                gone = _plant_committed(root, len(orig) + 4096, evs)
                want = orig
            s2 = Store(root)
            s2._connect()
            s2.close()
            err = capfd.readouterr().err
            assert not gone.exists(), f"{case}: the leftover {gone.name} is still there after " \
                                      f"the writer's open"
            assert log.read_bytes() == want, \
                f"{case}: facts.log after the open is {len(log.read_bytes())} bytes, " \
                f"want {len(want)} (each committed event once; a refused spool cuts nothing)"
            if case in ("committed-spool-tail-not-its-prefix",
                        "committed-spool-size-past-the-log-end"):
                refused = list(root.glob("facts.log.txn.refused-*"))
                assert len(refused) == 1, f"{case}: the spool was not renamed refused: " \
                                          f"{sorted(p.name for p in root.iterdir())}"
            if case != "leftover-spool":
                assert "facts.log.txn" in err, f"{case}: the recovery said nothing on stderr: " \
                                               f"{err!r}"
            return

        # The direct raise cases: an entity, a link and a memory written, then a raise.
        if case == "fragment-first-loaded-inside-the-scope":
            s.close()
            s = Store(root)
            s._connect()
        if case == "fragment-dirty-before-the-scope":
            pre = s.upsert_entity("code", "src/pre.py", path="/pre.py")
            s.link("mentions", ids["c"], pre)
            assert "mentions" in s._dirty_fragments, "fixture: the pre-scope link is not dirty"
        before_log = log.read_bytes()
        before_frag = None if case == "fragment-first-loaded-inside-the-scope" else _frag(s)
        if case == "nested-scopes":
            with pytest.raises(_Boom):
                with s.transaction():
                    with s.transaction():
                        eid = s.upsert_entity("code", "src/rolled.py", path="/rolled.py")
                        s.link("mentions", ids["c"], eid)
                    s.add_memory(name="rolled_memory", content="inner scope closed, outer raises")
                    raise _Boom("outer raise after a closed inner scope")
        else:
            _raise_after_writes(s, ids)
        grew = log.stat().st_size - len(before_log)
        assert grew == 0, f"facts.log grew by {grew} bytes in a rolled-back transaction ({case})"
        assert log.read_bytes() == before_log, f"{case}: facts.log is not byte-identical"
        rolled = s._connect().execute(
            "SELECT id FROM entities WHERE name = 'src/rolled.py'").fetchone()
        assert rolled is None, "fixture: the catalog kept a rolled-back row"
        if case == "fragment-first-loaded-inside-the-scope":
            disk = Store(root)
            want = _frag(disk)
            disk.close()
            assert _frag(s) == want, \
                f"a fragment first loaded inside the rolled-back scope kept " \
                f"{len(_frag(s) - want)} bit(s) the catalog never committed"
            return
        assert _frag(s) == before_frag, \
            f"{case}: the in-memory fragment gained {len(_frag(s) - before_frag)} and lost " \
            f"{len(before_frag - _frag(s))} bit(s) across a rolled-back transaction"
        if case == "fragment-dirty-before-the-scope":
            assert "mentions" in s._dirty_fragments, \
                "a fragment dirty before the scope is not dirty after its rollback"
        s.flush_fragments()
        s.close()
        s = Store(root)
        assert _frag(s) == before_frag, f"{case}: the fragment on disk differs after the rollback"
        s.close()
        back = _no_rows(root, monkeypatch, base)
        assert not back, f"{case}: a replay of facts.log brings back rolled-back rows {back}"
    finally:
        try:
            s.close()
        except Exception:  # noqa: BLE001 -- teardown of a throwaway store
            pass
        if log.exists():
            os.chmod(log, 0o644)
        shutil.rmtree(base, ignore_errors=True)


# =============================================================================================
# Fix round 331b (bsd-331 S1, S3): a `.committed` spool a failed post-COMMIT append left is
# appended before the next append that succeeds, so the log never loses a committed event; and
# `rmx daemon status` names a refused spool.
# =============================================================================================

@pytest.mark.parametrize("later", ["an-upsert-outside-a-transaction",
                                   "the-next-transaction-commits"])
def test_a_later_append_after_a_log_behind_error_appends_the_committed_spool_first(
        monkeypatch, capfd, later):
    """S1 (bsd-331 P5): a transaction writes `src/t1.py`; facts.log is read-only at its COMMIT,
    so the append fails (`LogBehindError`) and leaves `facts.log.txn.committed.<size>`. The
    permission is restored and the store keeps writing, as a daemon does: one later write
    (outside a transaction, or a second transaction) appends. Then t1's `entity` event is in
    facts.log once, before the later write's, no spool is left or refused at the next writer
    open, and a replay of the log holds `src/t1.py`. At 8c40228d the later append lands first,
    so the next open refuses the spool and t1's event is lost."""
    from refmatrix.store import LogBehindError
    monkeypatch.setenv("RMX_LOG", "1")
    root, s, ids = _seeded("s1-")
    base = root.parent.parent
    log = root / "facts.log"
    try:
        with pytest.raises(LogBehindError):
            try:
                with s.transaction():
                    s.upsert_entity("code", "src/t1.py", path="/t1.py")
                    os.chmod(log, 0o444)
            finally:
                os.chmod(log, 0o644)
        assert _committed_spools(root), "fixture: no .committed spool after the LogBehindError"
        if later == "an-upsert-outside-a-transaction":
            s.upsert_entity("code", "src/later.py", path="/later.py")
        else:
            with s.transaction():
                s.upsert_entity("code", "src/later.py", path="/later.py")
        names = [json.loads(x).get("name") for x in log.read_text().splitlines() if x.strip()]
        problems = []
        if names.count("src/t1.py") != 1 or "src/later.py" not in names or \
                names.index("src/t1.py") > names.index("src/later.py"):
            problems.append(f"after a later append succeeded ({later}), facts.log holds "
                            f"src/t1.py {names.count('src/t1.py')} time(s) and src/later.py "
                            f"{names.count('src/later.py')} time(s), t1 first: "
                            f"{'src/t1.py' in names and 'src/later.py' in names and names.index('src/t1.py') < names.index('src/later.py')}")
        s.close()
        capfd.readouterr()
        s2 = Store(root)
        s2._connect()
        s2.close()
        left = _committed_spools(root) + sorted(p.name for p in root.glob("facts.log.txn.refused-*"))
        if left:
            problems.append(f"spools at the next writer open: {left} "
                            f"(stderr {capfd.readouterr().err.strip()[:200]!r})")
        back = _no_rows_named(root, base, "src/t1.py")
        if not back:
            problems.append("a replay of facts.log does not hold the committed row src/t1.py")
        assert not problems, "; ".join(problems)
    finally:
        try:
            s.close()
        except Exception:  # noqa: BLE001 -- teardown of a throwaway store
            pass
        if log.exists():
            os.chmod(log, 0o644)
        shutil.rmtree(base, ignore_errors=True)


def _no_rows_named(root: Path, base: Path, name: str) -> list:
    fresh = base / "replay-s1" / "proj" / ".refmatrix"
    fresh.mkdir(parents=True)
    f = Store(fresh)
    f.init()
    f.close()
    shutil.copyfile(root / "facts.log", fresh / "facts.log")
    f = Store(fresh)
    f.rebuild_index_from_log()
    got = [r[0] for r in f._connect().execute(
        "SELECT name FROM entities WHERE name = ?", (name,)).fetchall()]
    f.close()
    return got


def test_daemon_status_names_a_refused_spool(proj_inproc):
    """S3 (bsd-331 P4): D4 says a refused spool is said on stderr AND in `rmx daemon status`.
    A `facts.log.txn.refused-<ts>` under the test root: `rmx daemon status` (no daemon up)
    names it. A guard: it passes at 8c40228d (P4 ran it for real); deleting the status block
    fails it."""
    base, proj, root = proj_inproc
    (root / "facts.log.txn.refused-1796700000").write_bytes(_events_blob("src/refused.py"))
    out = _invoke(["daemon", "status"], ok=False)
    assert "facts.log.txn.refused-1796700000" in out, \
        f"`rmx daemon status` does not name the refused spool:\n{out}"
