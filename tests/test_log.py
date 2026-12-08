"""Tests for the append-only fact log (RMX_LOG=1) + dump/rebuild round-trip."""
from __future__ import annotations

import json
import os

import pytest

from refmatrix.store import Store


@pytest.fixture
def log_on(monkeypatch):
    monkeypatch.setenv("RMX_LOG", "1")
    yield


@pytest.fixture
def log_off(monkeypatch):
    monkeypatch.setenv("RMX_LOG", "0")
    yield


def _seed(s: Store) -> dict:
    parser = s.add_concept("parser", description="parses input", protected=True)
    tokenizer = s.add_concept("tokenizer")
    foo = s.upsert_entity(kind="code", name="src/foo.py", tldr="foo module")
    lex = s.upsert_entity(kind="code", name="src/lex.py")
    readme = s.upsert_entity(kind="doc", name="README.md")
    s.link("defines", parser, foo, weight=0.9)
    s.link("mentions", parser, readme)
    s.link("defines", tokenizer, lex)
    s.link_many("related_to", parser, [lex, foo])
    s.add_evidence("mentions", parser, readme, file="README.md", line=3)
    return {
        "parser": parser, "tokenizer": tokenizer,
        "foo": foo, "lex": lex, "readme": readme,
    }


def _snapshot(s: Store) -> dict:
    """Return a name-keyed view of catalog state for equality checks."""
    con = s._connect()
    entities = sorted(
        (r["kind"], r["name"], r["path"], r["tldr"], r["protected"], r["noise"])
        for r in con.execute(
            "SELECT kind, name, path, tldr, protected, noise FROM entities"
        )
    )
    links = sorted(
        (lt, c_name, e_kind, e_name, weight)
        for lt, c_name, e_kind, e_name, weight in con.execute(
            """
            SELECT lt.name, c.name, e.kind, e.name, el.weight
            FROM entity_links el
            JOIN linkage_types lt ON lt.id = el.linkage_id
            JOIN entities c ON c.id = el.concept_id
            JOIN entities e ON e.id = el.entity_id
            """
        )
    )
    evidence = sorted(
        (lt, c_name, e_kind, e_name, file, line)
        for lt, c_name, e_kind, e_name, file, line in con.execute(
            """
            SELECT lt.name, c.name, e.kind, e.name, ev.file, ev.line
            FROM linkage_evidence ev
            JOIN linkage_types lt ON lt.id = ev.linkage_id
            JOIN entities c ON c.id = ev.concept_id
            JOIN entities e ON e.id = ev.entity_id
            """
        )
    )
    return {"entities": entities, "links": links, "evidence": evidence}


def test_log_disabled_writes_nothing(tmp_path, log_off):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed(s)
    s.close()
    assert not (tmp_path / ".refmatrix" / "facts.log").exists()


def test_log_writes_link_events(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed(s)
    s.close()
    log = tmp_path / ".refmatrix" / "facts.log"
    assert log.exists()
    events = [json.loads(l) for l in log.read_text().splitlines() if l]
    ops = [e["op"] for e in events]
    assert "entity" in ops
    assert "link" in ops
    assert "evidence" in ops
    assert "protect" in ops  # parser is protected
    # Links carry name-keyed refs, not branch-local IDs.
    link_events = [e for e in events if e["op"] == "link"]
    assert any(
        e["linkage"] == "defines" and e["c"] == "parser" and e["e"] == "src/foo.py"
        for e in link_events
    )


def test_unlink_logs_tombstone(tmp_path, log_on):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ids = _seed(s)
    s.unlink("mentions", ids["parser"], ids["readme"])
    s.close()
    log = tmp_path / ".refmatrix" / "facts.log"
    events = [json.loads(l) for l in log.read_text().splitlines() if l]
    assert any(
        e["op"] == "unlink" and e["c"] == "parser" and e["e"] == "README.md"
        for e in events
    )


def test_dump_rebuild_round_trip(tmp_path, log_off):
    """Build a catalog without logging, dump it to a log, wipe, replay, and
    confirm the rebuilt catalog is equivalent (name-keyed)."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    _seed(s)
    before = _snapshot(s)
    counts = s.dump_catalog_to_log()
    assert counts["entity"] == 5
    assert counts["link"] >= 4
    s.close()

    s2 = Store(tmp_path / ".refmatrix")
    s2.init()
    s2.rebuild_index_from_log()
    after = _snapshot(s2)
    s2.close()

    assert before == after


def test_purge_then_rebuild_drops_entity(tmp_path, log_on):
    """Purging an entity must produce a tombstone that survives replay."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    ids = _seed(s)
    s.purge_entity(ids["readme"])
    before = _snapshot(s)
    s.close()

    # Reuse the live log (already populated by mutations under RMX_LOG=1).
    s2 = Store(tmp_path / ".refmatrix")
    s2.init()
    s2.rebuild_index_from_log()
    after = _snapshot(s2)
    s2.close()

    assert before == after
    names = {(k, n) for k, n, *_ in after["entities"]}
    assert ("doc", "README.md") not in names


def test_protect_lww(tmp_path, log_on):
    """A later PROTECT=0 wins over an earlier PROTECT=1."""
    s = Store(tmp_path / ".refmatrix")
    s.init()
    s.add_concept("foo", protected=True)
    # Manually flip via SQL + log a later protect=0 event to simulate two
    # branches converging where the unprotect happens after the protect.
    s._connect().execute(
        "UPDATE entities SET protected=0 WHERE kind='concept' AND name='foo'"
    )
    s._connect().commit()
    s._log_event("protect", kind="concept", name="foo", value=0)
    s.close()

    s2 = Store(tmp_path / ".refmatrix")
    s2.init()
    s2.rebuild_index_from_log()
    row = s2._connect().execute(
        "SELECT protected FROM entities WHERE kind='concept' AND name='foo'"
    ).fetchone()
    s2.close()
    assert row["protected"] == 0


# =============================================================================================
# Task 33.1 R8 (AC-8, D3b): outside a `replacing_links` scope, a re-link of an existing edge at
# an equal or NULL weight writes no statement and no event; a weight change through
# `bulk_link(update_weight=True)` writes one `link` event with the new weight, and a replay then
# holds it. Through `rmx link`, `rmx memory link`, `rmx add concept` and the daemon's hook-writes
# drain (`link_part_of`), beside the direct `bulk_link` case.
# =============================================================================================

from tests.test_gmd_edit_keeps_anchors import (  # noqa: E402,F401  (fixtures are used by name)
    PLAIN, _invoke, _write, proj_inproc)


def _size(root) -> int:
    p = root / "facts.log"
    return p.stat().st_size if p.exists() else 0


def _tail(root, offset: int) -> list:
    with open(root / "facts.log", "rb") as fh:
        fh.seek(offset)
        return [json.loads(x) for x in fh.read().decode("utf-8").splitlines() if x.strip()]


def _drain_entry(root, ts: float) -> None:
    from refmatrix import discovery, hook_writes
    part = discovery.resolve_partition(root, cwd=root.parent)
    hook_writes.enqueue(root, {
        "op": "memory_add", "partition": part, "name": "digest_with_subject",
        "args": {"name": "digest_with_subject", "content": "a digest filed under a subject",
                 "mtype": "session/digest", "updated_at": ts},
        "subject": "walrus topics", "subjects": ["walrus topics"], "origin": "stop-hook",
        "ts": ts})


@pytest.mark.parametrize("case", ["rmx-link-twice", "link-at-a-null-or-equal-weight",
                                  "rmx-add-concept-with-variants-twice",
                                  "memory-with-a-subject-drained-twice",
                                  "bulk_link-update_weight-weight-change"])
def test_a_relink_that_changes_nothing_writes_nothing(request, monkeypatch, case):
    """Mutants: `link()` skipping a changed weight (the null-or-equal case's last step);
    `bulk_link`'s weight change written but not logged (the bulk case and R5). The NULL / equal
    weight case is direct: `rmx link` takes no weight, and `rmx memory link` cannot run in-process
    beside the other commands (its memory-partition probe's read-only attach collides with the
    catalog this process holds; red-331's first lane run)."""
    monkeypatch.setenv("RMX_LOG", "1")
    if case == "link-at-a-null-or-equal-weight":
        tmp_path = request.getfixturevalue("tmp_path")
        s = Store(tmp_path / ".refmatrix")
        s.init()
        c, e = s.add_concept("walrus"), s.upsert_entity(kind="code", name="src/w.py")
        s.link("reinforces", c, e, weight=0.5)
        mark = _size(s.root)
        s.link("reinforces", c, e)
        s.link("reinforces", c, e, weight=0.5)
        evs = _tail(s.root, mark)
        assert not evs, f"a link event for an unchanged re-link (NULL, then equal weight): {evs}"
        s.link("reinforces", c, e, weight=0.7)
        changed = [x for x in _tail(s.root, mark) if x.get("op") == "link"]
        s.close()
        assert len(changed) == 1 and changed[0].get("weight") == 0.7, \
            f"a changed weight through link() logged {changed}, not one link event at 0.7"
        return
    if case == "bulk_link-update_weight-weight-change":
        tmp_path = request.getfixturevalue("tmp_path")
        s = Store(tmp_path / ".refmatrix")
        s.init()
        c, e = s.add_concept("walrus"), s.upsert_entity(kind="code", name="src/w.py")
        s.link("mentions", c, e, weight=0.5)
        mark = _size(s.root)
        s.bulk_link([("mentions", c, e, 0.9)], update_weight=True)
        links = [x for x in _tail(s.root, mark) if x.get("op") == "link"]
        assert len(links) == 1 and links[0].get("weight") == 0.9 \
            and (links[0].get("c"), links[0].get("e")) == ("walrus", "src/w.py"), \
            f"a weight change through bulk_link(update_weight=True) logged {links}, not one " \
            f"link event with weight 0.9"
        s.close()
        s2 = Store(tmp_path / ".refmatrix")
        s2.init()
        s2.rebuild_index_from_log()
        w = s2._connect().execute(
            "SELECT weight FROM entity_links el JOIN entities c ON c.id = el.concept_id "
            "WHERE c.name = 'walrus'").fetchone()
        s2.close()
        assert w is not None and abs(w[0] - 0.9) < 1e-9, f"the replay holds weight {w}, not 0.9"
        return
    base, proj, root = request.getfixturevalue("proj_inproc")
    if case == "memory-with-a-subject-drained-twice":
        from tests.test_rebuild_from_log import _drain_daemon
        d = _drain_daemon(root)
        _drain_entry(root, 1_800_000_000.0)
        first = d._drain_hook_writes()
        assert first.get("applied") == 1, f"fixture: first drain {first}"
        mark = _size(root)
        _drain_entry(root, 1_800_000_100.0)
        d._drain_hook_writes()
        d.store.close()
        relinks = [x for x in _tail(root, mark) if x.get("op") in ("link", "protect")]
        assert not relinks, f"a link event for an unchanged re-link: the drain's " \
                            f"link_part_of re-filed an existing part-of edge: {relinks}"
        return
    x = _write(proj / "docs" / "x.md", PLAIN.format(n="x"))
    _invoke(["sync", "--project-root", proj, "-f", x.resolve()])
    if case == "rmx-link-twice":
        cmd = ["link", "walrus", "docs/x.md"]
        _invoke(["add", "concept", "walrus"])
        _invoke(cmd)
    else:
        cmd = ["add", "concept", "token_parser"]
        _invoke(cmd)
    mark = _size(root)
    _invoke(cmd)
    evs = _tail(root, mark)
    links = [e for e in evs if e.get("op") in ("link", "protect")]
    assert not links, f"a link event for an unchanged re-link ({case}): {links}"
    assert not evs, f"{case}: an unchanged re-link logged {len(evs)} event(s): " \
                    f"{sorted({e.get('op') for e in evs})}"
