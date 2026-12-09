"""Task 31.1 R6 (bug-264, bug-206; rulings L144, L147, L148, L295 (2)): an edit of a GMD doc keeps
its anchors and their inbound edges, and removes only what the new text no longer names.

WHY. Since 2026-11-15 every edit of a synced GMD doc dropped the anchors' inbound `rel:` edges.
The semantic pass re-creates the relpath-named `doc` row on every sync, so the guard in
`sync._sync_one` and in the code+docs markdown pass (`ingest._ingest_markdown_gmd`) fired on every
edit and called `purge_path`, which takes the doc-id row and every anchor with their inbound edges.
The citing doc is unchanged, so nothing wrote the edges back until a forced reingest
(`spec31b-sync-refusal-probe.log`, arm A/B against arm C). On the bridge the whole-path purge never
ran, so a heading deleted in place left its anchor for as long as the memory lived (bug-206).

Spec: `workflow/plans/plan-31-pre-mod-loose-ends-tasks/task-31.1-frontmatter-type-refusal.md`
`#r6`, `#ac-11`, `#mutations` rows 19-33. The spec names `tests/test_bug244_frontmatter_refusal.py`;
`test_suite_discipline` refuses a `test_bug<N>` name (L295), so this file is named for the
behaviour.

Every store is a throwaway under `rmx_sandbox.short_root`; no live `.refmatrix/` is opened. The
daemon leg spawns a real watching daemon, registered on the sandbox spawn ledger. Nothing is
mocked.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix.store import Store
from tests.test_bridge_move_safety import _with_store
from tests.test_bridge_move_safety import _pin_child_pythonpath
from tests.test_sync_fails_loudly import _log_lines


# ---- fixture text -------------------------------------------------------------------------

def _a(*, body: str = "Body one names zanzibar.", sec: bool = True, keep: bool = False,
       doc_id: str = "adoc", related: str = "p1.md") -> str:
    """Doc `a`. The `**Related:**` label is what the markdown semantic pass links from the
    relpath row (`ingest._emit_bold_metadata_refs`), so the row's links say which version made
    them."""
    t = (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "A"\ntags: [t]\n---\n\n# A {{#root}}\n\n'
         f"**Related:** {related}\n\nRoot prose.\n")
    if sec:
        t += f"\n## Sec {{#sec}}\n\n{body}\n"
    if keep:
        t += "\n## Keep {#keep}\n\nKept prose.\n"
    return t


B_MD = ('---\ngmd: "0.1"\nid: bdoc\ntitle: "B"\ntags: [t]\n---\n\n# B {#root}\n\n'
        "rel: depends-on -> [[adoc#sec]]\n\nBody of b.\n")
C_MD = ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n# C {#root}\n\n'
        "rel: depends-on -> [[adoc]]\n\nBody of c.\n")
PLAIN = "# Plain {n}\n\nA plain markdown file the label of a points at.\n"


def _m(*, sec: bool = True, doc_id: str = "m") -> str:
    t = (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "m"\ntags: [project]\nmetadata:\n'
         f"  type: feedback\n---\n# m {{#root}}\n\nBody of m.\n")
    if sec:
        t += "\n## Sec {#sec}\n\nsection prose of m.\n"
    t += "\n## Keep {#keep}\n\nkept prose of m.\n"
    return t


N_MD = ('---\ngmd: "0.1"\nid: n\ntitle: "n"\ntags: [project]\nmetadata:\n  type: feedback\n'
        "---\n# n {#root}\n\nn cites a section of m.\n\nrel: depends-on -> [[m#sec]]\n")

_MTIME = [1_700_000_000.0]


def _write(p: Path, text: str) -> Path:
    """Write and stamp a strictly later mtime, so the sync's mtime gate sees every edit with no
    real wait."""
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    _MTIME[0] += 10.0
    os.utime(p, (_MTIME[0], _MTIME[0]))
    return p


# ---- fixtures ------------------------------------------------------------------------------

def _new_project(prefix: str):
    base = Path(rmx_sandbox.short_root(prefix)).resolve()
    proj = base / "proj"
    proj.mkdir()
    root = proj / ".refmatrix"
    s = Store(root)
    s.init()
    s.close()
    assert len(str(dm.socket_path(root))) < 100, f"socket path too long: {dm.socket_path(root)}"
    return base, proj, root


@pytest.fixture
def proj_inproc(monkeypatch):
    _pin_child_pythonpath(monkeypatch)
    base, proj, root = _new_project("r6-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    yield base, proj, root
    shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def proj_watched(monkeypatch):
    _pin_child_pythonpath(monkeypatch)
    base, proj, root = _new_project("r6w-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    yield base, proj, root
    if dm.ping(root):
        dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


def _spawn_watching(root: Path, proj: Path) -> None:
    pid = dm.spawn_daemon_subprocess(root, watch_root=[proj])
    assert pid and dm.ping(root), "fixture: the watching daemon did not come up"
    rmx_sandbox.register_spawn(pid, root, "31.1 R6 watch-flush leg")


def _invoke(args, *, ok: bool = True) -> str:
    r = CliRunner().invoke(cli_mod.main, [str(a) for a in args])
    if ok:
        assert r.exit_code == 0, (f"rmx {' '.join(map(str, args))}: exit {r.exit_code}\n"
                                  f"{r.output}\n{r.exception!r}")
    return r.output


# ---- the two doc routes, as a user runs them -------------------------------------------------

def _route_sync(proj: Path, root: Path, paths: "list[Path]") -> str:
    """`rmx sync -f … --semantic` (daemon down: the CLI's in-process `_sync_paths`)."""
    args = ["sync", "--project-root", proj, "--semantic"]
    for p in paths:
        args += ["-f", p.resolve()]
    return _invoke(args)


def _route_ingest(proj: Path, root: Path, paths: "list[Path]") -> str:
    """`rmx ingest <tree>` (the twin; daemon down: the in-process code+docs pass)."""
    return _invoke(["ingest", proj])


ROUTES = {"sync": _route_sync, "ingest": _route_ingest}


# ---- readers on the throwaway store ----------------------------------------------------------

def _rows(root: Path, sql: str, args=()) -> list:
    return _with_store(root, lambda s: [tuple(r) for r in s._connect().execute(sql, args)
                                        .fetchall()])


def _ids(root: Path, *names: str) -> dict:
    got: dict = {}
    for i, n in _rows(root, f"SELECT id, name FROM entities WHERE name IN "
                            f"({','.join('?' * len(names))})", names):
        assert n not in got, f"two entities named {n!r}"
        got[n] = i
    return got


def _edges(root: Path, target: str, citer: str, verb: str = "depends-on") -> list:
    """(citing name, weight) of every live `verb` edge from `citer`'s rows to `target`."""
    return sorted(_rows(root, (
        "SELECT c.name, el.weight FROM entity_links el JOIN entities t ON t.id = el.entity_id "
        "JOIN entities c ON c.id = el.concept_id JOIN linkage_types lt ON lt.id = el.linkage_id "
        "WHERE t.name = ? AND (c.name = ? OR c.name LIKE ?) AND lt.name = ?"),
        (target, citer, f"{citer}#%", verb)))


def _evidence(root: Path, target: str, citer: str, verb: str = "depends-on") -> list:
    """(citing id, citing name, file, line, detail) of every evidence row of those edges."""
    return sorted(_rows(root, (
        "SELECT c.id, c.name, ev.file, ev.line, ev.detail FROM linkage_evidence ev "
        "JOIN entities t ON t.id = ev.entity_id JOIN entities c ON c.id = ev.concept_id "
        "JOIN linkage_types lt ON lt.id = ev.linkage_id "
        "WHERE t.name = ? AND (c.name = ? OR c.name LIKE ?) AND lt.name = ?"),
        (target, citer, f"{citer}#%", verb)))


def _pending(root: Path, target_name: str) -> list:
    """(source name, linkage, target_name, ref, file, line, weight, detail) per pending row."""
    return sorted(_rows(root, (
        "SELECT e.name, p.linkage, p.target_name, p.ref, p.file, p.line, p.weight, p.detail "
        "FROM pending_refs p JOIN entities e ON e.id = p.source_id WHERE p.target_name = ?"),
        (target_name,)))


def _links_at(root: Path, eid: int) -> int:
    return _rows(root, "SELECT count(*) FROM entity_links WHERE entity_id = ? OR concept_id = ?",
                 (eid, eid))[0][0]


def _rel_evidence_at(root: Path, eid: int) -> int:
    """`rel:` evidence rows with `eid` at either end. Only these are R6's to delete
    (#r6-removed-inbound); other evidence a purge leaves behind is bug-219's class."""
    return _rows(root, "SELECT count(*) FROM linkage_evidence WHERE (entity_id = ? OR "
                       "concept_id = ?) AND detail LIKE 'rel:%'", (eid, eid))[0][0]


def _relpath_links(root: Path, rel: str) -> list:
    """(linkage, concept name) of every link FROM the `doc` row named `rel`. Since bug-334
    (I1.d, L335) a GMD doc has no relpath-named twin: read a GMD doc's record links off its
    doc-id row (`adoc`); a relpath name is right only for a lenient doc (no frontmatter)."""
    return sorted(_rows(root, (
        "SELECT lt.name, c.name FROM entities d JOIN entity_links el ON el.entity_id = d.id "
        "JOIN entities c ON c.id = el.concept_id JOIN linkage_types lt ON lt.id = el.linkage_id "
        "WHERE d.kind = 'doc' AND d.name = ?"), (rel,)))


def _no_relpath_twin(root: Path, rel: str = "docs/a.md") -> int:
    """`doc` rows named by a GMD doc's relpath: 0 since bug-334 (I1.d)."""
    return _rows(root, "SELECT count(*) FROM entities WHERE kind = 'doc' AND name = ?",
                 (rel,))[0][0]


def _mentions_term(root: Path, owner: str, term: str) -> bool:
    return _rows(root, (
        "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
        "JOIN entities c ON c.id = el.concept_id "
        "WHERE (o.name = ? OR o.name LIKE ?) AND c.kind = 'concept' AND lower(c.name) LIKE ?"),
        (owner, f"{owner}#%", f"%{term}%"))[0][0] > 0


def _untracks(root: Path, path: Path) -> list:
    p = root / "facts.log"
    if not p.exists():
        return []
    out = []
    for ln in p.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if rec.get("op") == "untrack" and rec.get("path") == str(path):
            out.append(rec)
    return out


def _term(text: str, term: str) -> "int | None":
    m = re.search(rf"{re.escape(term)}\W{{0,3}}(\d+)\b", text)
    return int(m.group(1)) if m else None


def _assert_pending_from_evidence(root: Path, target: str, evidence: list,
                                  edges: list, what: str) -> None:
    """#r6-removed-fields: one pending row per removed evidence row, keyed by the removed row's
    own entity name, `ref` the link as written, `detail` the evidence row's own."""
    weight = {name: w for name, w in edges}
    want = sorted(
        (cname, "depends-on", target,
         detail.split("-> ", 1)[1].removesuffix(" (root-mirror)"), file, line,
         weight.get(cname), detail)
        for _cid, cname, file, line, detail in evidence)
    got = _pending(root, target)
    assert got == want, (f"{what}: pending rows for {target!r} are not one per removed "
                         f"evidence row:\n got  {got}\n want {want}")


# =============================================================================================
# AC-11 main leg: an edit keeps the ids of the doc row and its anchor, and b's inbound edges
# =============================================================================================

@pytest.mark.parametrize("route", sorted(ROUTES))
def test_ac11_an_edit_keeps_the_anchor_ids_and_their_inbound_edges(proj_inproc, route):
    """#baseline-bug264-table, arm C, through the route a user runs. Two edits: the first proves
    the guard no longer purges the path; the second proves the doc row carries only the newest
    version's record links. Since bug-334 (I1.d, L335) a GMD doc is named by its id with no
    relpath-named twin, so the markdown record's `**Related:**` link lands on `adoc` itself and
    the previous version's is cleared there (`clear_record_output`, keyed by the record's
    `evidence_file`; green-i1d's mutant R6M1 drops that key)."""
    base, proj, root = proj_inproc
    run = ROUTES[route]
    docs = proj / "docs"
    p1, p2, p3 = (_write(docs / f"p{n}.md", PLAIN.format(n=n)) for n in (1, 2, 3))
    a = _write(docs / "a.md", _a())
    b = _write(docs / "b.md", B_MD)
    run(proj, root, [p1, p2, p3, a, b])
    # A concept at a's path that no GMD pass wrote (no `meta.gmd_node`): a manual
    # `rmx add entity`. It is not a GMD row, so no edit removes it (#r6-removed-rows; L313,
    # green's mutant g7).
    _invoke(["add", "entity", "--kind", "concept", "note-on-a", "--path", a.resolve()])
    note = _ids(root, "note-on-a")
    assert note, "fixture: `rmx add entity` wrote no row"
    first = _ids(root, "adoc", "adoc#sec", "adoc#root")
    assert set(first) == {"adoc", "adoc#sec", "adoc#root"}, f"fixture: first {route}: {first}"
    edges0 = _edges(root, "adoc#sec", "bdoc")
    ev0 = _evidence(root, "adoc#sec", "bdoc")
    assert edges0 and ev0, f"fixture: b's edge to adoc#sec not bound by the first {route}"
    assert _no_relpath_twin(root) == 0, "fixture: a GMD doc has a relpath-named twin (bug-334)"
    assert ("related-to", "ref/p1.md") in _relpath_links(root, "adoc"), \
        f"fixture: the record's Related: link is not on adoc: {_relpath_links(root, 'adoc')}"
    untracks0 = len(_untracks(root, a.resolve()))

    for n, (term, related, stale) in enumerate(
            [("quokka", "p2.md", "p1.md"), ("pangolin", "p3.md", "p2.md")], start=1):
        _write(a, _a(body=f"Body edited {n} names {term}.", related=related))
        run(proj, root, [a])
        now = _ids(root, "adoc", "adoc#sec", "adoc#root")
        assert now == first, (f"edit {n} via {route}: the doc row or an anchor has a new id "
                              f"(first {first}, now {now})")
        assert _edges(root, "adoc#sec", "bdoc") == edges0, \
            f"edit {n} via {route}: b's edges to adoc#sec: {_edges(root, 'adoc#sec', 'bdoc')}"
        assert _evidence(root, "adoc#sec", "bdoc") == ev0, \
            f"edit {n} via {route}: b's evidence rows changed"
        assert _mentions_term(root, "adoc", term), \
            f"edit {n} via {route}: a's new body term {term!r} is not indexed"
        links = [lk for lk in _relpath_links(root, "adoc") if lk[0] == "related-to"]
        names = [c for _lt, c in links]
        assert any(c.endswith(related) for c in names), \
            f"edit {n} via {route}: adoc is missing this version's Related: link: {links}"
        assert not any(c.endswith(stale) for c in names), \
            f"edit {n} via {route}: adoc still links the last version's {stale}: {links}"
        assert len(links) == len(set(links)), f"edit {n} via {route}: doubled links {links}"
        assert _no_relpath_twin(root) == 0, \
            f"edit {n} via {route}: a relpath-named twin of a GMD doc appeared (bug-334)"
        assert _ids(root, "note-on-a") == note, \
            f"edit {n} via {route}: the manual concept at a's path was removed or re-made"
        assert len(_untracks(root, a.resolve())) == untracks0, \
            f"edit {n} via {route}: an `untrack` event for {a.name} is in facts.log"


@pytest.mark.timeout(300)
def test_ac11_a_watch_flush_of_an_edit_keeps_the_anchor_ids_and_their_inbound_edges(
        proj_watched):
    """The same, through a real daemon's watch flush. Setup goes through the watching daemon
    (`rmx sync -f` is handed to it when it answers a ping); the store is read with the daemon
    stopped, and the edit is flushed by a restarted watcher. The poll re-writes the edit (each
    write is a fresh fs event): the first can land before the observer is scheduled."""
    base, proj, root = proj_watched
    docs = proj / "docs"
    p1, p2 = (_write(docs / f"p{n}.md", PLAIN.format(n=n)) for n in (1, 2))
    a = _write(docs / "a.md", _a())
    b = _write(docs / "b.md", B_MD)
    _spawn_watching(root, proj)
    _invoke(["sync", "--project-root", proj] + sum((["-f", p.resolve()]
                                                     for p in (p1, p2, a, b)), []))
    dm.stop_daemon(root)
    first = _ids(root, "adoc", "adoc#sec", "adoc#root")
    edges0 = _edges(root, "adoc#sec", "bdoc")
    assert set(first) == {"adoc", "adoc#sec", "adoc#root"} and edges0, \
        f"fixture: the setup sync did not bind b's edge: {first} {edges0}"
    assert _no_relpath_twin(root) == 0, "fixture: a GMD doc has a relpath-named twin (bug-334)"

    _spawn_watching(root, proj)
    seen = len(_log_lines(root))
    deadline = time.monotonic() + 120.0
    n = 0
    while time.monotonic() < deadline:
        flushed = [ln for ln in _log_lines(root)[seen:] if "watch flush" in ln]
        if flushed:
            break
        n += 1
        _write(a, _a(body=f"Body edited by the watcher {n} names quokka.", related="p2.md"))
        for _ in range(15):
            time.sleep(0.2)
            if any("watch flush" in ln for ln in _log_lines(root)[seen:]):
                break
    else:
        raise AssertionError("no `watch flush` line in 120 s:\n" + "\n".join(_log_lines(root)[-20:]))
    assert not any("watch flush failed" in ln for ln in flushed), f"the flush failed: {flushed}"
    dm.stop_daemon(root)
    now = _ids(root, "adoc", "adoc#sec", "adoc#root")
    assert now == first, f"after the watch flush: new ids (first {first}, now {now})"
    assert _edges(root, "adoc#sec", "bdoc") == edges0, \
        f"after the watch flush: b's edges to adoc#sec: {_edges(root, 'adoc#sec', 'bdoc')}"
    assert _mentions_term(root, "adoc", "quokka"), "the watched edit's body term is not indexed"
    rel_links = [c for lt, c in _relpath_links(root, "adoc") if lt == "related-to"]
    assert rel_links == ["ref/p2.md"], \
        f"after the watch flush adoc's Related: links are {rel_links}, not this version's only"
    assert _no_relpath_twin(root) == 0, "a relpath-named twin of a GMD doc appeared (bug-334)"
    assert not _untracks(root, a.resolve()), "an `untrack` event for a.md is in facts.log"


# =============================================================================================
# AC-11 removed-heading leg: what the edit removed goes, with its links; b's line goes pending
# =============================================================================================

@pytest.mark.parametrize("b_tag", ["t", "adr"])
@pytest.mark.parametrize("route", sorted(ROUTES))
def test_ac11_a_removed_heading_takes_its_anchor_and_links_and_binds_again_when_put_back(
        proj_inproc, route, b_tag):
    """`b_tag=adr`: an ADR's `rel:` edges carry the authority weight (3.0,
    `ingest_gmd._doc_authority`), so the pending row's `weight` and the re-bound edge's weight
    are told apart from None (#r6-removed-fields; L313, green's mutant g2)."""
    base, proj, root = proj_inproc
    run = ROUTES[route]
    docs = proj / "docs"
    p1 = _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a(keep=True))
    b = _write(docs / "b.md", B_MD.replace("tags: [t]", f"tags: [{b_tag}]"))
    run(proj, root, [p1, a, b])
    _write(a, _a(keep=True, body="Body one, edited once."))
    run(proj, root, [a])
    before = _ids(root, "adoc", "adoc#root", "adoc#sec", "adoc#keep")
    assert len(before) == 4, f"fixture: {before}"
    sec_id = before["adoc#sec"]
    edges = _edges(root, "adoc#sec", "bdoc")
    evidence = _evidence(root, "adoc#sec", "bdoc")
    assert edges and evidence, \
        f"via {route}: the plain edit before the removal lost b's edge to adoc#sec (bug-264)"
    if b_tag == "adr":
        assert {w for _c, w in edges} == {3.0}, f"fixture: b's ADR edges are not weighted: {edges}"

    _write(a, _a(keep=True, sec=False))
    out = run(proj, root, [a])
    assert not _ids(root, "adoc#sec"), \
        f"via {route}: adoc#sec still exists with {_links_at(root, sec_id)} links"
    assert _links_at(root, sec_id) == 0, \
        f"via {route}: {_links_at(root, sec_id)} links at the removed anchor's old id remain"
    assert _rel_evidence_at(root, sec_id) == 0, \
        f"via {route}: b's `rel:` evidence rows at the removed anchor's old id {sec_id} remain"
    after = _ids(root, "adoc", "adoc#root", "adoc#keep")
    assert after == {k: before[k] for k in ("adoc", "adoc#root", "adoc#keep")}, \
        f"via {route}: a kept row has a new id (before {before}, after {after})"
    _assert_pending_from_evidence(root, "adoc#sec", evidence, edges, f"via {route}")
    assert _term(out, "anchors_removed") == 1 and "adoc#sec" in out, \
        f"via {route}: the report does not print anchors_removed: 1 naming adoc#sec:\n{out}"

    b_mtime = b.stat().st_mtime
    _write(a, _a(keep=True))
    run(proj, root, [a])
    assert b.stat().st_mtime == b_mtime, "fixture: b was touched"
    back = _edges(root, "adoc#sec", "bdoc")
    assert back == edges, \
        f"via {route}: after the put-back b's edges to adoc#sec (name, weight) are {back}, " \
        f"not {edges}"
    assert _pending(root, "adoc#sec") == [], f"via {route}: b's pending rows were not consumed"


@pytest.mark.parametrize("route", sorted(ROUTES))
def test_ac11_a_changed_id_takes_the_old_doc_row_and_its_citers_bind_again_when_changed_back(
        proj_inproc, route):
    base, proj, root = proj_inproc
    run = ROUTES[route]
    docs = proj / "docs"
    p1 = _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a())
    c = _write(docs / "c.md", C_MD)
    run(proj, root, [p1, a, c])
    edges = _edges(root, "adoc", "cdoc")
    evidence = _evidence(root, "adoc", "cdoc")
    assert edges and evidence, "fixture: c's edge to adoc is not bound"
    old = _ids(root, "adoc", "adoc#root", "adoc#sec")

    _write(a, _a(doc_id="adoc2"))
    run(proj, root, [a])
    stale = _rows(root, "SELECT kind, name FROM entities WHERE name = 'adoc' OR name LIKE 'adoc#%'")
    assert stale == [], f"via {route}: rows under the old id remain: {stale}"
    for eid in old.values():
        assert _links_at(root, eid) == 0, f"via {route}: links at old id {eid} remain"
        assert _rel_evidence_at(root, eid) == 0, \
            f"via {route}: `rel:` evidence at old id {eid} remains"
    assert set(_ids(root, "adoc2", "adoc2#root", "adoc2#sec")) == {
        "adoc2", "adoc2#root", "adoc2#sec"}, f"via {route}: rows under the new id missing"
    _assert_pending_from_evidence(root, "adoc", evidence, edges, f"via {route}")

    c_mtime = c.stat().st_mtime
    _write(a, _a())
    run(proj, root, [a])
    assert c.stat().st_mtime == c_mtime, "fixture: c was touched"
    back = _edges(root, "adoc", "cdoc")
    assert [n for n, _w in back] == [n for n, _w in edges], \
        f"via {route}: after the id came back c's edges to adoc are {back}, not {edges}"


# =============================================================================================
# AC-11 bridge leg (bug-206, L148): a heading deleted in place takes the memory's anchor
# =============================================================================================

@pytest.fixture
def memdir(proj_inproc):
    base, proj, root = proj_inproc
    d = base / "memory"
    _write(d / "m.md", _m())
    _write(d / "n.md", N_MD)
    return base, root, d


def _bridge(d: Path) -> str:
    return _invoke(["ingest-gmd", "--as-memory", d])


def _memory(root: Path, name: str) -> "tuple[int, str] | None":
    r = _rows(root, "SELECT e.id, mc.content FROM entities e JOIN memory_content mc "
                    "ON mc.entity_id = e.id WHERE e.kind = 'memory' AND e.name = ?", (name,))
    assert len(r) <= 1, f"{len(r)} memory rows named {name!r}"
    return r[0] if r else None


def test_ac11_bridge_a_heading_deleted_in_place_takes_the_memory_anchor(memdir):
    base, root, d = memdir
    _bridge(d)
    before = _ids(root, "m#sec", "m#keep", "m#root")
    mem0 = _memory(root, "m")
    assert len(before) == 3 and mem0, f"fixture: first bridge: {before} {mem0}"
    sec_id = before["m#sec"]
    edges = _edges(root, "m#sec", "n")
    evidence = _evidence(root, "m#sec", "n")
    assert edges and evidence, "fixture: n's edge to m#sec is not bound"

    _write(d / "m.md", _m(sec=False))
    out = _bridge(d)
    assert not _ids(root, "m#sec"), \
        f"m#sec still exists after the second bridge with {_links_at(root, sec_id)} links"
    assert _links_at(root, sec_id) == 0, f"links at m#sec's old id {sec_id} remain"
    assert _rel_evidence_at(root, sec_id) == 0, f"n's `rel:` evidence at m#sec's old id remains"
    mem1 = _memory(root, "m")
    assert mem1 and mem1[0] == mem0[0], f"the memory row m changed id: {mem0[0]} -> {mem1}"
    assert "section prose of m" not in mem1[1] and "kept prose of m" in mem1[1], \
        "m's content is not the new text"
    assert _ids(root, "m#keep") == {"m#keep": before["m#keep"]}, "m#keep has a new id"
    _assert_pending_from_evidence(root, "m#sec", evidence, edges, "bridge")
    assert _term(out, "anchors_removed") == 1 and "m#sec" in out, \
        f"the bridge's report does not print anchors_removed: 1 naming m#sec:\n{out}"

    # 26.2's keep is unchanged: a purge of m's path still declines m#keep.
    path = str((d / "m.md").resolve())
    _with_store(root, lambda s: s.purge_path(path))
    assert _ids(root, "m#keep") == {"m#keep": before["m#keep"]}, \
        "a purge_path of m's file removed m#keep (26.2's memory-anchor keep broken)"

    n_mtime = (d / "n.md").stat().st_mtime
    _write(d / "m.md", _m())
    _bridge(d)
    assert (d / "n.md").stat().st_mtime == n_mtime, "fixture: n was touched"
    back = _edges(root, "m#sec", "n")
    assert [c for c, _w in back] == [c for c, _w in edges], \
        f"after the put-back n's edges to m#sec are {back}, not {edges}"


def test_ac11_bridge_a_changed_id_never_removes_the_memory_row(memdir):
    """#r6-removed-bridge: on the bridge the `memory` row itself is never removed, whatever the
    file's `id:` now says (forgetting a memory is `forget_memory`'s). Mutation 30."""
    base, root, d = memdir
    _bridge(d)
    mem0 = _memory(root, "m")
    anchors0 = _ids(root, "m#root", "m#sec", "m#keep")
    assert mem0 and len(anchors0) == 3, f"fixture: {mem0} {anchors0}"
    _write(d / "m.md", _m(doc_id="m2"))
    _bridge(d)
    mem1 = _memory(root, "m")
    assert mem1 and mem1[0] == mem0[0], \
        f"the memory row m was removed or re-made when m.md's id changed: {mem0[0]} -> {mem1}"
    # On the bridge only the file's OWN id's anchors are judged (#r6-removed-bridge): m's
    # anchors belong to the memory row m, which stays, so they stay too (L313, green's g5).
    anchors1 = _ids(root, "m#root", "m#sec", "m#keep")
    assert anchors1 == anchors0, \
        f"m's anchors were judged under m.md's new id m2: before {anchors0}, after {anchors1}"


# =============================================================================================
# L321 F5: four R6 contracts no test pinned (green-311r6's survivors), one case each
# =============================================================================================

def _rel_snapshot(root: Path) -> dict:
    """The `rel:` evidence rows and the pending rows, by NAME (so a rebuilt catalog, whose ids
    differ, compares): the parts of the catalog R6's removal step writes."""
    def _read(s):
        con = s._connect()
        from collections import Counter
        ev = Counter(tuple(r) for r in con.execute(
            "SELECT lt.name, c.kind, c.name, e.kind, e.name, ev.file, ev.line, ev.detail "
            "FROM linkage_evidence ev JOIN linkage_types lt ON lt.id = ev.linkage_id "
            "JOIN entities c ON c.id = ev.concept_id JOIN entities e ON e.id = ev.entity_id "
            "WHERE ev.detail LIKE 'rel: %'").fetchall())
        orphans = con.execute(
            "SELECT count(*) FROM linkage_evidence ev WHERE ev.detail LIKE 'rel: %' AND ("
            "NOT EXISTS (SELECT 1 FROM entities e WHERE e.id = ev.entity_id) OR "
            "NOT EXISTS (SELECT 1 FROM entities c WHERE c.id = ev.concept_id))").fetchone()[0]
        pending = Counter(tuple(r) for r in con.execute(
            "SELECT s.name, p.linkage, p.target_name, p.ref, p.file, p.line, p.weight, p.detail "
            "FROM pending_refs p JOIN entities s ON s.id = p.source_id").fetchall())
        return {"rel_evidence": ev, "rel_evidence_orphans": orphans, "pending": pending}
    return _with_store(root, _read)


def _rebuilt_from_log(base: Path, root: Path, monkeypatch, n: int) -> dict:
    """`rmx rebuild --from-log --yes` on a FRESH store holding a byte copy of `root`'s
    facts.log. Its project dir is named `proj` like the source's, so the default partition's
    name matches."""
    fresh = base / f"rb{n}" / "proj" / ".refmatrix"
    fresh.mkdir(parents=True)
    s = Store(fresh)
    s.init()
    s.close()
    (fresh / "facts.log").write_bytes((root / "facts.log").read_bytes())
    monkeypatch.setenv("REFMATRIX_ROOT", str(fresh))
    try:
        _invoke(["rebuild", "--from-log", "--yes"])
    finally:
        monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    return _rel_snapshot(fresh)


def test_f5_a_rebuild_from_the_log_drops_the_rel_evidence_the_removal_dropped(
        proj_inproc, monkeypatch):
    """A removed anchor's inbound `rel:` evidence is deleted and logged as
    `rel_evidence_delete` (`Store.take_rel_evidence_at`); the facts.log replay drops the same
    rows. Checked after the removal and after the put-back re-binds the line: in both states
    the rebuilt catalog's `rel:` evidence and pending rows equal the live catalog's.
    Mutant: the replay ignores `rel_evidence_delete` (`rebuild_index_from_log`'s branch)."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    p1 = _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a(keep=True))
    b = _write(docs / "b.md", B_MD)
    _route_sync(proj, root, [p1, a, b])
    _write(a, _a(keep=True, sec=False))
    _route_sync(proj, root, [a])
    live = _rel_snapshot(root)
    assert live["pending"] and live["rel_evidence_orphans"] == 0, f"fixture: {live}"
    got = _rebuilt_from_log(base, root, monkeypatch, 1)
    assert got == live, f"after the removal, the rebuild differs from the catalog:\n" \
                        f" live {live}\n rebuilt {got}"
    _write(a, _a(keep=True))
    _route_sync(proj, root, [a])
    live = _rel_snapshot(root)
    assert any(k[4] == "adoc#sec" for k in live["rel_evidence"]), f"fixture: no re-bind {live}"
    got = _rebuilt_from_log(base, root, monkeypatch, 2)
    assert got == live, f"after the put-back, the rebuild differs from the catalog:\n" \
                        f" live {live}\n rebuilt {got}"


@pytest.fixture
def proj_daemon(monkeypatch):
    _pin_child_pythonpath(monkeypatch)
    base, proj, root = _new_project("r6d-")
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    try:
        pid = dm.spawn_daemon_subprocess(root, watch_root=[])
        assert pid and dm.ping(root), "fixture: the daemon did not come up"
    except BaseException:
        # A spawn that times out under load can leave its daemon half up (lane
        # `311r6-l325-r6`: "did not start within 30.0s", then a leak): stop it before failing.
        dm.stop_daemon(root)
        shutil.rmtree(base, ignore_errors=True)
        raise
    rmx_sandbox.register_spawn(pid, root, "31.1 R6 daemon-op legs")
    yield base, proj, root
    if dm.ping(root):
        dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


def test_f5_the_daemon_ingest_path_op_returns_this_ops_removed_anchors(proj_daemon):
    """The daemon's `ingest_path` op (what `rmx ingest <tree>` calls with a daemon up) returns
    `anchors_removed` and `anchors_removed_names` for THIS op: 1 and `adoc#sec` on the edit
    that removes the heading, 0 and [] on the next op. Read off the op result itself, because
    the CLI falls back to the names' length when the count is missing.
    Mutants: the op drops the count; the op drops the names; the op stops resetting the list
    per op (`d._st().gmd_anchors_removed = []`)."""
    from refmatrix.verbs import payload_ingest
    base, proj, root = proj_daemon
    docs = proj / "docs"
    _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a(keep=True))
    _write(docs / "b.md", B_MD)

    def op() -> dict:
        r = dm.call(root, "ingest_path", payload_ingest(str(proj)), timeout=120)
        assert r.get("ok"), f"ingest_path op failed: {r}"
        return r["result"]

    first = op()
    assert first.get("anchors_removed") == 0, f"first ingest removed rows: {first}"
    _write(a, _a(keep=True, sec=False))
    removed = op()
    assert removed.get("anchors_removed") == 1 and \
        removed.get("anchors_removed_names") == ["adoc#sec"], \
        f"the op's result does not carry this op's removed anchor: {removed}"
    _write(a, _a(keep=True, sec=False).replace("Root prose.", "Root prose, edited."))
    after = op()
    assert after.get("anchors_removed") == 0 and after.get("anchors_removed_names") == [], \
        f"an op that removed nothing reports another op's rows: {after}"


def test_f5_the_narrow_purge_never_takes_a_relpath_row_another_file_owns(proj_inproc):
    """`Store.purge_legacy_relpath_doc` purges the relpath-named `doc` row only when its path is
    THIS file's. Two project roots share one store (repeated `--watch-root`): A's plain
    `docs/a.md` holds the row `docs/a.md`; syncing B's GMD `docs/a.md` (same relpath) must not
    purge A's row, which keeps its id.
    Mutant: the path check in `purge_legacy_relpath_doc` dropped."""
    base, proj, root = proj_inproc
    proj_b = base / "projb"
    a_plain = _write(proj / "docs" / "a.md", PLAIN.format(n="A"))
    _route_sync(proj, root, [a_plain])
    row = _rows(root, "SELECT id, path FROM entities WHERE kind = 'doc' AND name = 'docs/a.md'")
    assert row and row[0][1] == str(a_plain.resolve()), f"fixture: A's relpath row: {row}"
    b_gmd = _write(proj_b / "docs" / "a.md", _a())
    _route_sync(proj_b, root, [b_gmd])
    assert _ids(root, "adoc"), "fixture: B's GMD doc was not ingested"
    after = _rows(root, "SELECT id FROM entities WHERE kind = 'doc' AND name = 'docs/a.md'")
    assert after and after[0][0] == row[0][0], \
        f"B's sync purged the relpath row A's file owns: id {row[0][0]} -> {after}"


def test_f5_a_non_memory_route_never_removes_an_anchor_a_memory_owns(proj_inproc):
    """#r6-removed-bridge: on a non-memory route an anchor that a memory owns (a memory row
    named x whose `source_path` is this file) is never selected for removal; only the memory's
    own re-derive decides. Memory x is bridged from `<proj>/mem/a/x.md`; its `## Second {#two}`
    heading is deleted and the file is ingested as a plain GMD doc (`rmx ingest-gmd <file>`):
    `x#two` keeps its id. The next bridge then removes it.
    Mutant: `_stale_gmd_rows` drops the `_memory_owned_anchor_ids` filter."""
    from tests.test_bridge_move_safety import X_MD, _memdir
    base, proj, root = proj_inproc
    memdir = _memdir(proj, marker=False, name="mem")
    x = memdir / "a" / "x.md"
    _bridge(memdir)
    before = _ids(root, "x#two")
    assert before, "fixture: the bridge made no x#two"
    _write(x, X_MD.format(id="x", body="body of x").replace(
        "\n\n## Second {#two}\n\nbeta\n", "\n"))
    out = _invoke(["ingest-gmd", x.resolve()])
    assert _ids(root, "x#two") == before, \
        f"a non-memory ingest removed x#two, which memory x owns:\n{out}"
    out = _bridge(memdir)
    assert not _ids(root, "x#two") and "x#two" in out, \
        f"fixture: the bridge did not remove x#two after all:\n{out}"


# =============================================================================================
# L325 (1), B1 / bug-352: an in-place re-derive drops the old version's OUTGOING state
# =============================================================================================
#
# R6 keeps the doc-id row and the anchors in place, but pass 2 only adds links. At base the
# GMD dispatch's whole-path purge removed the old version's links; under R6 they stayed
# (bsd-311r6 r1 B1, probe `81b96b55`). The edit below replaces the body term zanzibar with
# quokka, renames the heading Zebrafish to Narwhal, deletes the root's `rel:` line to cdoc, and
# moves `### Child` up to `##` (its parent changes from #sec to the root). Kept throughout:
# b's inbound `rel:` edge, a manual (protected) `rmx link` onto #sec, and a learned-shaped
# `query/zanzibar` link onto #sec.

def _b1_doc(doc_id: str, *, v2: bool, memory: bool = False) -> str:
    fm = (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "A"\ntags: [project]\n'
          + ("metadata:\n  type: feedback\n" if memory else "") + "---\n\n")
    if not v2:
        return (fm + f"# A {{#root}}\n\nrel: depends-on -> [[{'c' if memory else 'cdoc'}]]\n\n"
                "Root prose.\n\n## Zebrafish {#sec}\n\nBody names zanzibar zanzibar.\n\n"
                "### Child {#child}\n\nchild prose.\n")
    return (fm + "# A {#root}\n\nRoot prose.\n\n## Narwhal {#sec}\n\n"
            "Body names quokka quokka.\n\n## Child {#child}\n\nchild prose.\n")


def _b1_count(root: Path, sql: str, args) -> int:
    return _rows(root, sql, args)[0][0]


def _b1_measure(root: Path, d: str, citer: str, target: str, other: str) -> dict:
    """GMD-produced state of doc `d` by NAME; learned (`query/…`) and manual (`note-…`)
    concepts are counted apart, never as body terms."""
    on_sec = ("SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
              "JOIN entities c ON c.id = el.concept_id WHERE o.name = ? "
              "AND lower(c.name) LIKE ? AND c.name NOT LIKE 'query/%' "
              "AND c.name NOT LIKE 'note-%'")
    edge = ("SELECT count(*) FROM entity_links el JOIN entities c ON c.id = el.concept_id "
            "JOIN entities t ON t.id = el.entity_id JOIN linkage_types lt ON lt.id = el.linkage_id "
            "WHERE (c.name = ? OR c.name LIKE ?) AND t.name = ? AND lt.name = ?")
    part = ("SELECT count(*) FROM entity_links el JOIN entities c ON c.id = el.concept_id "
            "JOIN entities t ON t.id = el.entity_id JOIN linkage_types lt ON lt.id = el.linkage_id "
            "WHERE c.name = ? AND t.name IN ({}) AND lt.name = 'part-of'")
    sec, child = f"{d}#sec", f"{d}#child"
    return {
        "zanzibar on #sec": _b1_count(root, on_sec, (sec, "%zanzibar%")),
        "zebrafish on #sec": _b1_count(root, on_sec, (sec, "%zebrafish%")),
        "quokka on #sec": _b1_count(root, on_sec, (sec, "%quokka%")),
        "narwhal on #sec": _b1_count(root, on_sec, (sec, "%narwhal%")),
        f"depends-on {d}->{target}": _b1_count(root, edge, (d, f"{d}#%", target, "depends-on")),
        "part-of child->#sec": _b1_count(root, part.format("?"), (child, sec)),
        "part-of child->root": _b1_count(root, part.format("?, ?"), (child, d, f"{d}#root")),
        "inbound from citer": _b1_count(root, edge, (citer, f"{citer}#%", sec, "depends-on")),
        "manual note-manual on #sec": _b1_count(root, (
            "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
            "JOIN entities c ON c.id = el.concept_id WHERE o.name = ? AND c.name = 'note-manual'"),
            (sec,)),
        "default rmx link note-free on #sec": _b1_count(root, (
            "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
            "JOIN entities c ON c.id = el.concept_id WHERE o.name = ? "
            "AND c.name IN ('note-free', 'note_free')"), (sec,)),
        "note-free / note_free pinned": _b1_count(root, (
            "SELECT count(*) FROM entities WHERE name IN ('note-free', 'note_free') "
            "AND protected = 1"), ()),
        "--no-protect rmx link note-loose on #sec": _b1_count(root, (
            "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
            "JOIN entities c ON c.id = el.concept_id WHERE o.name = ? "
            "AND c.name IN ('note-loose', 'note_loose')"), (sec,)),
        "default part-of #sec->other": _b1_count(root, edge, (sec, sec, other, "part-of")),
        "default imports #sec->other": _b1_count(root, edge, (sec, sec, other, "imports")),
        "#sec pinned": _b1_count(root, "SELECT count(*) FROM entities WHERE name = ? "
                                       "AND protected = 1", (sec,)),
        "learned query/zanzibar on #sec": _b1_count(root, (
            "SELECT count(*) FROM entity_links el JOIN entities o ON o.id = el.entity_id "
            "JOIN entities c ON c.id = el.concept_id WHERE o.name = ? "
            "AND c.name = 'query/zanzibar'"), (sec,)),
    }


def _b1_plant(d: str, other: str) -> None:
    """One manual link from a protected concept and one learned-shaped link (a protected
    `query/…` concept, as `learn_from_grep` writes) onto `d#sec`, through the CLI. The links are
    `--no-protect`, so `d#sec` itself stays unpinned: the edit must still clean its GMD links.
    A real `learn_from_grep` targets the relpath-named row, never an anchor (trap: see report)."""
    _invoke(["add", "concept", "note-manual"])
    _invoke(["link", "--no-protect", "note-manual", f"{d}#sec"])
    _invoke(["add", "concept", "query/zanzibar"])
    _invoke(["link", "--no-protect", "query/zanzibar", f"{d}#sec"])
    # L328 (amends L326): for the body-link types the catalog keeps no provenance, so the pin
    # IS the provenance. A DEFAULT `rmx link` protects (the layer that outlives ingester
    # re-runs) and survives; a `--no-protect` link is cleared with the stale links. Both
    # concepts start unpinned (`--no-protect` add); the default link pins its endpoints, so
    # the anchor is unpinned again afterwards (`rmx unprotect`), leaving the pin variants to the
    # caller.
    _invoke(["add", "concept", "--no-protect", "note-free"])
    _invoke(["link", "note-free", f"{d}#sec"])
    _invoke(["unprotect", f"{d}#sec"])
    _invoke(["add", "concept", "--no-protect", "note-loose"])
    _invoke(["link", "--no-protect", "note-loose", f"{d}#sec"])
    # L330 (1), c-B1: default (pinned) manual links on the OUT-of-row leg, from the anchor to
    # a row OUTSIDE the doc (`other`): both survive the re-derive. The anchor is unpinned again
    # after, as above; `other` stays pinned (it is not a row of the re-derived doc).
    for verb in ("part-of", "imports"):
        out = _invoke(["link", "--type", verb, f"{d}#sec", other])
        assert "(pinned)" in out, f"fixture: the default `rmx link --type {verb}` did not pin:\n{out}"
    _invoke(["unprotect", f"{d}#sec"])



def _b1_assert(before: dict, after: dict, d: str, target: str, what: str, *,
               pinned: bool = False) -> None:
    pre = {k: v for k, v in before.items() if not v and k not in (
        "quokka on #sec", "narwhal on #sec", "part-of child->root", "#sec pinned",
        "note-free / note_free pinned")}
    assert not pre, f"fixture ({what}): the first version did not write {sorted(pre)}: {before}"
    assert bool(before["#sec pinned"]) == pinned, \
        f"fixture ({what}): #sec pinned={before['#sec pinned']}, expected {pinned}: {before}"
    # L326: the delete is keyed on a link's provenance, never on the row's `protected` flag;
    # a pinned anchor keeps its pin and its row and loses its stale GMD links like any other.
    assert bool(after["#sec pinned"]) == pinned, \
        f"{what}: #sec's pin changed across the edit (pinned={pinned}): {after}"
    gone = ["zanzibar on #sec", "zebrafish on #sec", f"depends-on {d}->{target}",
            "part-of child->#sec", "--no-protect rmx link note-loose on #sec"]
    new = ["quokka on #sec", "narwhal on #sec", "part-of child->root"]
    assert before["note-free / note_free pinned"], \
        f"fixture ({what}): the default `rmx link` did not pin note-free: {before}"
    kept = ["inbound from citer", "manual note-manual on #sec", "learned query/zanzibar on #sec",
            "default rmx link note-free on #sec", "note-free / note_free pinned",
            "default part-of #sec->other", "default imports #sec->other"]
    bad = {k: after[k] for k in gone if after[k]}
    assert not bad, f"{what}: the old version's links survived the edit: {bad} (all: {after})"
    missing = [k for k in new if not after[k]]
    assert not missing, f"{what}: the new version's links are missing: {missing} (all: {after})"
    lost = {k: (before[k], after[k]) for k in kept if after[k] != before[k]}
    assert not lost, f"{what}: inbound / protected / learned links changed: {lost}"


def _b1_ingest_gmd(proj: Path, root: Path, paths: "list[Path]") -> str:
    """`rmx ingest-gmd <docs dir>` (the non-memory GMD verb)."""
    return _invoke(["ingest-gmd", proj / "docs"])


B1_ROUTES = {**ROUTES, "ingest-gmd": _b1_ingest_gmd}


@pytest.mark.parametrize("route, pin", [
    *[(r, False) for r in sorted(B1_ROUTES)],
    ("sync", True),          # L326: `rmx protect adoc#sec` before the edit
])
def test_b1_an_in_place_edit_drops_the_old_versions_links_and_keeps_inbound_and_pinned(
        proj_inproc, route, pin):
    base, proj, root = proj_inproc
    run = B1_ROUTES[route]
    docs = proj / "docs"
    c = _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                               "# C {#root}\n\nBody of c.\n"))
    a = _write(docs / "a.md", _b1_doc("adoc", v2=False))
    b = _write(docs / "b.md", B_MD)
    e = _write(docs / "e.md", ('---\ngmd: "0.1"\nid: edoc\ntitle: "E"\ntags: [t]\n---\n\n'
                               "# E {#root}\n\nBody of e.\n"))
    run(proj, root, [c, a, b, e])
    _b1_plant("adoc", "edoc")
    if pin:
        _invoke(["protect", "adoc#sec"])
    sec0 = _ids(root, "adoc#sec")
    before = _b1_measure(root, "adoc", "bdoc", "cdoc", "edoc")
    _write(a, _b1_doc("adoc", v2=True))
    run(proj, root, [a])
    assert _ids(root, "adoc#sec") == sec0, f"via {route}: adoc#sec has a new id"
    _b1_assert(before, _b1_measure(root, "adoc", "bdoc", "cdoc", "edoc"), "adoc", "cdoc",
               f"via {route}" + (" (adoc#sec pinned)" if pin else ""), pinned=pin)


def test_b1_bridge_an_in_place_edit_drops_the_old_versions_links(memdir):
    """The bridge (`ingest-gmd --as-memory`): memory `m` edited in place, cited by memory `n`."""
    base, root, d = memdir
    _write(d / "c.md", ('---\ngmd: "0.1"\nid: c\ntitle: "c"\ntags: [project]\nmetadata:\n'
                        "  type: feedback\n---\n# c {#root}\n\nBody of c.\n"))
    _write(d / "e.md", ('---\ngmd: "0.1"\nid: e\ntitle: "e"\ntags: [project]\nmetadata:\n'
                        "  type: feedback\n---\n# e {#root}\n\nBody of e.\n"))
    _write(d / "m.md", _b1_doc("m", v2=False, memory=True))
    _bridge(d)
    _b1_plant("m", "e")
    sec0 = _ids(root, "m#sec")
    before = _b1_measure(root, "m", "n", "c", "e")
    _write(d / "m.md", _b1_doc("m", v2=True, memory=True))
    _bridge(d)
    assert _ids(root, "m#sec") == sec0, "via the bridge: m#sec has a new id"
    _b1_assert(before, _b1_measure(root, "m", "n", "c", "e"), "m", "c", "via the bridge")


@pytest.mark.timeout(300)
def test_b1_watch_flush_an_in_place_edit_drops_the_old_versions_links(proj_watched):
    """The same through a real daemon's watch flush (setup handed to the watching daemon; the
    store is read with the daemon stopped)."""
    base, proj, root = proj_watched
    docs = proj / "docs"
    c = _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                               "# C {#root}\n\nBody of c.\n"))
    a = _write(docs / "a.md", _b1_doc("adoc", v2=False))
    b = _write(docs / "b.md", B_MD)
    e = _write(docs / "e.md", ('---\ngmd: "0.1"\nid: edoc\ntitle: "E"\ntags: [t]\n---\n\n'
                               "# E {#root}\n\nBody of e.\n"))
    _spawn_watching(root, proj)
    _invoke(["sync", "--project-root", proj, "-f", c.resolve(), "-f", a.resolve(),
             "-f", b.resolve(), "-f", e.resolve()])
    _b1_plant("adoc", "edoc")
    dm.stop_daemon(root)
    before = _b1_measure(root, "adoc", "bdoc", "cdoc", "edoc")
    _spawn_watching(root, proj)
    seen = len(_log_lines(root))
    deadline = time.monotonic() + 120.0
    n = 0
    while time.monotonic() < deadline:
        if any("watch flush" in ln for ln in _log_lines(root)[seen:]):
            break
        n += 1
        _write(a, _b1_doc("adoc", v2=True).replace("Root prose.", f"Root prose {n}."))
        for _ in range(15):
            time.sleep(0.2)
            if any("watch flush" in ln for ln in _log_lines(root)[seen:]):
                break
    flushed = [ln for ln in _log_lines(root)[seen:] if "watch flush" in ln]
    assert flushed and not any("failed" in ln for ln in flushed), \
        f"fixture: no clean watch flush in 120 s: {flushed or _log_lines(root)[-10:]}"
    dm.stop_daemon(root)
    _b1_assert(before, _b1_measure(root, "adoc", "bdoc", "cdoc", "edoc"), "adoc", "cdoc",
               "via the watch flush")


# =============================================================================================
# L325 (2), B2 / bug-353: a GMD citer's edge to a lenient (plain) doc survives re-ingests
# =============================================================================================

def test_b2_a_gmd_citers_edge_to_a_plain_doc_survives_two_ingests_and_a_sync(proj_inproc):
    """A lenient doc's GMD id IS its relpath, so the narrow purge took its doc-id row on every
    `rmx ingest`, and the resume-skipped citer never re-bound (probe `18bd1ea0`: 2, 0, 0).
    L325 (2): the narrow purge skips a relpath row the GMD pass owns (`gmd_version` in meta).
    Mutant: `purge_legacy_relpath_doc` without that skip."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    _write(docs / "p1.md", PLAIN.format(n=1))
    g = _write(docs / "g.md", ('---\ngmd: "0.1"\nid: gdoc\ntitle: "G"\ntags: [t]\n---\n\n'
                               "# G {#root}\n\nrel: depends-on -> [[docs/p1.md]]\n\nBody.\n"))
    steps = []
    for label, cmd in (("ingest 1", ["ingest", proj]), ("ingest 2 (no edit)", ["ingest", proj]),
                       ("sync -f g.md", ["sync", "--project-root", proj, "-f", g.resolve()])):
        _invoke(cmd)
        steps.append((label, len(_edges(root, "docs/p1.md", "gdoc"))))
    assert all(n > 0 for _l, n in steps), \
        f"the depends-on edge gdoc -> docs/p1.md was lost: {steps}"


# =============================================================================================
# L325 (3), G2: a daemon-up `rmx sync -f` prints `anchors_removed`
# =============================================================================================

def test_g2_daemon_up_sync_prints_anchors_removed(proj_daemon):
    """The `[daemon]` branch of `rmx sync` says what the GMD pass removed (L305: every route).
    Mutant `5b49d06d`: `_say_anchors_removed(r)` dropped from that branch."""
    base, proj, root = proj_daemon
    docs = proj / "docs"
    _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a(keep=True))
    b = _write(docs / "b.md", B_MD)
    _invoke(["sync", "--project-root", proj, "-f", a.resolve(), "-f", b.resolve()])
    _write(a, _a(keep=True, sec=False))
    out = _invoke(["sync", "--project-root", proj, "-f", a.resolve()])
    assert dm.ping(root), "fixture: the daemon went down; this is the daemon leg"
    assert _term(out, "anchors_removed") == 1 and "adoc#sec" in out, \
        f"the daemon-up `rmx sync -f` does not print anchors_removed: 1 naming adoc#sec:\n{out}"


# =============================================================================================
# L325 (3), M1: the foreground `rmx watch` prints `anchors_removed`
# =============================================================================================

@pytest.mark.timeout(240)
def test_m1_foreground_watch_prints_anchors_removed(proj_inproc):
    """`rmx watch <proj>` (no daemon) runs `sync_files` per batch and prints the batch; the
    batch that removes an anchor says so. Run as a child, the way a user runs it."""
    import signal
    import subprocess
    import sys
    from tests.test_sync_fails_loudly import _cli_env
    base, proj, root = proj_inproc
    docs = proj / "docs"
    _write(docs / "p1.md", PLAIN.format(n=1))
    a = _write(docs / "a.md", _a(keep=True))
    env = _cli_env(root)
    r = subprocess.run([sys.executable, "-m", "refmatrix.cli", "sync", "--project-root",
                        str(proj), "-f", str(a.resolve())], capture_output=True, text=True,
                       cwd=str(proj), env=env, timeout=180)
    assert r.returncode == 0, f"fixture: setup sync failed:\n{r.stdout}\n{r.stderr}"
    log = base / "watch.out"
    with log.open("w") as fh:
        p = subprocess.Popen([sys.executable, "-m", "refmatrix.cli", "watch", "--debounce",
                              "100", str(proj)], stdout=fh, stderr=subprocess.STDOUT,
                             cwd=str(proj), env=env)
    rmx_sandbox.register_spawn(p.pid, root, "31.1 R6 M1 foreground rmx watch")
    try:
        deadline = time.monotonic() + 120.0
        n = 0
        while time.monotonic() < deadline:
            text = log.read_text(errors="replace")
            if "synced" in text:
                break
            if "watching" in text:
                n += 1
                _write(a, _a(keep=True, sec=False).replace("Root prose.", f"Root prose {n}."))
            time.sleep(1.5)
        text = log.read_text(errors="replace")
        assert "synced" in text, f"fixture: the watcher synced no batch in 120 s:\n{text}"
    finally:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=10)
    assert _term(text, "anchors_removed") == 1 and "adoc#sec" in text, \
        f"the foreground watcher's batch line does not print anchors_removed naming adoc#sec:\n{text}"


# =============================================================================================
# B1 coref leg (red-311r6 brief (b), 2026-11-28): the bridge's re-derive clears the old
# version's coref links on the kept memory row, and keeps another memory's
# =============================================================================================

_COREF_V1 = "The walrus sleeps on the ice. The walrus eats fish. It swims fast. It dives deep."
_COREF_V2 = _COREF_V1.replace("walrus", "narwhal")


def _coref_links(root: Path, term: str, memory: str) -> int:
    return _rows(root, (
        "SELECT count(*) FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
        "JOIN entities c ON c.id = el.concept_id JOIN entities e ON e.id = el.entity_id "
        "WHERE lt.name = 'coref' AND c.name = ? AND e.kind = 'memory' AND e.name = ?"),
        (term, memory))[0][0]


def test_b1_bridge_coref_links_of_the_old_version_go_and_another_memorys_stay(
        memdir, monkeypatch):
    """`RMX_INGEST_COREF=1` (the coref knob, off by default): memory m's prose resolves `It`
    to walrus, so the bridge writes `coref` walrus -> m; memory n has its own walrus prose,
    so walrus -> n too. m's edit swaps walrus for narwhal: walrus -> m goes, narwhal -> m is
    written, and n's walrus -> n (n untouched, resume-skipped) stays."""
    monkeypatch.setenv("RMX_INGEST_COREF", "1")
    base, root, d = memdir
    head = ('---\ngmd: "0.1"\nid: m\ntitle: "m"\ntags: [project]\nmetadata:\n'
            "  type: feedback\n---\n# m {#root}\n\n")
    _write(d / "m.md", head + _COREF_V1 + "\n\n## Sec {#sec}\n\nsection prose of m.\n")
    _write(d / "n.md", N_MD + "\n" + _COREF_V1 + "\n")
    _bridge(d)
    m0 = _memory(root, "m")
    before = {"walrus->m": _coref_links(root, "walrus", "m"),
              "walrus->n": _coref_links(root, "walrus", "n")}
    assert m0 and all(before.values()), f"fixture: no coref links were written: {before}"
    _write(d / "m.md", head + _COREF_V2 + "\n\n## Sec {#sec}\n\nsection prose of m.\n")
    _bridge(d)
    m1 = _memory(root, "m")
    assert m1 and m1[0] == m0[0], f"the memory row m changed id: {m0} -> {m1}"
    after = {"walrus->m": _coref_links(root, "walrus", "m"),
             "narwhal->m": _coref_links(root, "narwhal", "m"),
             "walrus->n": _coref_links(root, "walrus", "n")}
    assert after["walrus->m"] == 0, f"m's old coref link survived the edit: {after}"
    assert after["narwhal->m"] > 0, f"m's new coref link is missing: {after}"
    assert after["walrus->n"] == before["walrus->n"], \
        f"another memory's coref link changed with m's edit: before {before}, after {after}"


# =============================================================================================
# B1 through the bitmap path (lead brief, 2026-11-28): `rmx query` answers from the roaring
# fragments, not `entity_links`; the re-derive clear must discard the stale bits too
# =============================================================================================

def _query_names(term: str) -> str:
    """`rmx query --explain "mentions:<term>"`. Body terms are plain concept names (the GMD
    pass's `_body_term_frequencies`: lowercase tokens), so `mentions:zanzibar` is the form the
    ingester writes. `--explain` forces the writer path (the daemon's store when one is up),
    never the lock-free replica, which a daemon refreshes on a debounce."""
    return _invoke(["query", "--explain", f"mentions:{term}"])


@pytest.mark.parametrize("leg", ["in-process", "daemon"])
def test_b1_query_path_drops_the_old_body_term_after_an_edit(request, leg):
    """After the edit, `mentions:zanzibar` no longer returns adoc#sec, and `mentions:quokka`
    does. Mutant: `Store.unlink_many` deletes the `entity_links` rows but keeps the fragment
    bits (`frag.discard(bit)` dropped)."""
    base, proj, root = request.getfixturevalue(
        "proj_inproc" if leg == "in-process" else "proj_daemon")
    docs = proj / "docs"
    c = _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                               "# C {#root}\n\nBody of c.\n"))
    a = _write(docs / "a.md", _b1_doc("adoc", v2=False))
    _invoke(["sync", "--project-root", proj, "-f", c.resolve(), "-f", a.resolve()])
    before = _query_names("zanzibar")
    assert "adoc#sec" in before, f"fixture ({leg}): mentions:zanzibar does not return adoc#sec:\n{before}"
    _write(a, _b1_doc("adoc", v2=True))
    _invoke(["sync", "--project-root", proj, "-f", a.resolve()])
    if leg == "daemon":
        assert dm.ping(root), "fixture: the daemon went down; this is the daemon leg"
    old = _query_names("zanzibar")
    new = _query_names("quokka")
    assert "adoc#sec" not in old, \
        f"{leg}: `rmx query mentions:zanzibar` still returns adoc#sec after the edit:\n{old}"
    assert "adoc#sec" in new, f"{leg}: `rmx query mentions:quokka` does not return adoc#sec:\n{new}"


# =============================================================================================
# L330 (2), c-B2: a kept row the markdown semantic record rewrites loses that record's previous
# output first (the plain doc's `**Related:**` label, on `rmx ingest`)
# =============================================================================================

def test_c_b2_a_plain_docs_related_label_edit_leaves_only_the_new_link(proj_inproc):
    """A plain `docs/p.md` (no frontmatter: on `rmx ingest` a lenient GMD doc whose id is its
    relpath, kept in place since bug-353's fix) has `**Related:** x.md`, edited to `y.md`.
    Across two `rmx ingest` runs after the edit the row `docs/p.md` holds `related-to` to
    `ref/y.md` only, and keeps its id. (bsd probe: x.md's link stayed beside y.md's.)
    The GMD twin is the relpath-row check of `test_ac11_an_edit_keeps_the_anchor_ids_…`
    (`**Related:** p1.md` -> p2.md -> p3.md on a strict GMD doc, sync and ingest)."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    _write(docs / "x.md", PLAIN.format(n="x"))
    _write(docs / "y.md", PLAIN.format(n="y"))
    p = _write(docs / "p.md", "# Plain\n\n**Related:** x.md\n\nA plain doc.\n")
    _invoke(["ingest", proj])
    row0 = _rows(root, "SELECT id FROM entities WHERE kind = 'doc' AND name = 'docs/p.md'")
    assert row0 and ("related-to", "ref/x.md") in _relpath_links(root, "docs/p.md"), \
        f"fixture: the first ingest did not link x.md: {_relpath_links(root, 'docs/p.md')}"
    _write(p, "# Plain\n\n**Related:** y.md\n\nA plain doc, edited.\n")
    for n in (1, 2):
        _invoke(["ingest", proj])
        rel = [lk for lk in _relpath_links(root, "docs/p.md") if lk[0] == "related-to"]
        assert rel == [("related-to", "ref/y.md")], \
            f"ingest {n} after the edit: docs/p.md's related-to links are {rel}, not y.md only"
        row = _rows(root, "SELECT id FROM entities WHERE kind = 'doc' AND name = 'docs/p.md'")
        assert row == row0, f"ingest {n} after the edit: docs/p.md's row id {row0} -> {row}"


# =============================================================================================
# L330 (3), c-M1: the clear counts and logs only links that existed
# =============================================================================================

def _unlink_events(root: Path, verb: str, cs: "tuple[str, ...]", e: str) -> int:
    n = 0
    for ln in (root / "facts.log").read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if rec.get("op") == "unlink" and rec.get("linkage") == verb and rec.get("c") in cs \
                and rec.get("e") == e:
            n += 1
    return n


def test_c_m1_a_rel_key_whose_link_is_already_gone_is_not_unlinked_again(proj_inproc):
    """a.md's root `rel: depends-on -> [[cdoc]]` writes the edge from adoc#root and its root
    mirror adoc. The user unlinks adoc#root's (`rmx unlink`; the CLI cannot name the doc-kind
    mirror `adoc` as a concept); its evidence row stays. The edit then deletes the `rel:` line,
    so the clear's `rel:` leg selects both keys: the mirror's link is cleared (one `unlink`
    event, as it existed), adoc#root's is already gone and gets NO second event.
    Mutant: `unlink_many` counts and logs every item, set bit or not (before L330 (3))."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    c = _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                               "# C {#root}\n\nBody of c.\n"))
    a = _write(docs / "a.md", _b1_doc("adoc", v2=False))
    _route_sync(proj, root, [c, a])
    assert sorted(n for n, _w in _edges(root, "cdoc", "adoc")) == ["adoc", "adoc#root"], \
        f"fixture: adoc's rel: edges to cdoc: {_edges(root, 'cdoc', 'adoc')}"
    _invoke(["unlink", "--type", "depends-on", "adoc#root", "cdoc"])
    assert [n for n, _w in _edges(root, "cdoc", "adoc")] == ["adoc"], \
        f"fixture: `rmx unlink` left {_edges(root, 'cdoc', 'adoc')}"
    gone0 = _unlink_events(root, "depends-on", ("adoc#root",), "cdoc")
    mirror0 = _unlink_events(root, "depends-on", ("adoc",), "cdoc")
    assert (gone0, mirror0) == (1, 0), f"fixture: unlink events before the edit {gone0}, {mirror0}"
    _write(a, _b1_doc("adoc", v2=True))
    _route_sync(proj, root, [a])
    assert not _edges(root, "cdoc", "adoc"), \
        f"fixture: the deleted rel: line's mirror edge stayed: {_edges(root, 'cdoc', 'adoc')}"
    gone1 = _unlink_events(root, "depends-on", ("adoc#root",), "cdoc")
    mirror1 = _unlink_events(root, "depends-on", ("adoc",), "cdoc")
    assert mirror1 == 1, f"the existing mirror link was unlinked {mirror1} times, not once"
    assert gone1 == gone0, (f"the re-derive logged {gone1 - gone0} `unlink` event(s) for the "
                            f"depends-on adoc#root -> cdoc link that was already gone")


# =============================================================================================
# L330 fold-2 pins (lead brief, 2026-11-29): green-311r6's three unpinned paths
# =============================================================================================

def _evidence_rows(root: Path, sql_where: str, args=()) -> list:
    return _rows(root, "SELECT ev.file, ev.line, ev.detail FROM linkage_evidence ev "
                       f"WHERE {sql_where}", args)


def _dangling_evidence(root: Path) -> int:
    return _rows(root, (
        "SELECT count(*) FROM linkage_evidence ev WHERE "
        "NOT EXISTS (SELECT 1 FROM entities e WHERE e.id = ev.entity_id) OR "
        "NOT EXISTS (SELECT 1 FROM entities c WHERE c.id = ev.concept_id)"))[0][0]


def test_pin_an_edit_deletes_the_old_versions_evidence_rows_and_leaves_none_dangling(
        proj_inproc):
    """(1) The evidence a re-derive drops goes from the store, not only its links. On
    `rmx ingest`: the plain doc p.md's `**Related:** x.md` -> `y.md` (the markdown record's
    evidence, `Store.take_file_evidence` -> `evidence_delete`), and the GMD doc g.md's deleted
    `rel: depends-on -> [[cdoc]]` line (its `rel:` evidence). Another doc's evidence for the
    same targets stays (q.md's `**Related:** x.md`, h.md's `rel:` line to cdoc), and no
    evidence row is left naming a missing entity (bug-219's class).
    Mutant: `take_file_evidence` returns the rows but skips its DELETE.

    L333 f2-S1: a grep-learned link on the edited plain doc, planted by the writer itself
    (`daemon._learn_grep_hits`: a protected `query/zanzibar` concept, `mentions` onto the
    relpath row, evidence `learned from grep 'zanzibar'` keyed by the same relpath), keeps BOTH
    its link and its evidence row across the edit, while the record's own old evidence goes."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    for n in ("x", "y"):
        _write(docs / f"{n}.md", PLAIN.format(n=n))
    p = _write(docs / "p.md", "# P\n\n**Related:** x.md\n\nA plain doc.\n")
    _write(docs / "q.md", "# Q\n\n**Related:** x.md\n\nAnother plain doc.\n")
    _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                           "# C {#root}\n\nBody of c.\n"))
    g_v1 = ('---\ngmd: "0.1"\nid: gdoc\ntitle: "G"\ntags: [t]\n---\n\n# G {#root}\n\n'
            "rel: depends-on -> [[cdoc]]\n\nBody of g.\n")
    g = _write(docs / "g.md", g_v1)
    _write(docs / "h.md", ('---\ngmd: "0.1"\nid: hdoc\ntitle: "H"\ntags: [t]\n---\n\n'
                           "# H {#root}\n\nrel: depends-on -> [[cdoc]]\n\nBody of h.\n"))
    _invoke(["ingest", proj])
    from refmatrix.daemon import _learn_grep_hits
    _with_store(root, lambda s: _learn_grep_hits(
        s, "zanzibar", [{"file": str(p.resolve()), "line": 3}], proj.resolve()))
    learned_link = ("SELECT count(*) FROM entity_links el JOIN entities c ON c.id = el.concept_id "
                    "JOIN entities d ON d.id = el.entity_id WHERE c.name = 'query/zanzibar' "
                    "AND d.kind = 'doc' AND d.name = 'docs/p.md'")
    learned_ev = "detail LIKE 'learned from grep%' AND file = 'docs/p.md'"
    learned0 = (_rows(root, learned_link)[0][0], len(_evidence_rows(root, learned_ev)))
    assert learned0 == (1, 1), f"fixture: the learned link / evidence were not planted: {learned0}"
    p_rel = "detail = 'Related: x.md' AND file = 'docs/p.md'"
    q_rel = "detail = 'Related: x.md' AND file = 'docs/q.md'"
    g_ev = "detail LIKE 'rel: depends-on -> %cdoc%' AND file = ?"
    g_file, h_file = str(g.resolve()), str((docs / "h.md").resolve())
    before = {"p": len(_evidence_rows(root, p_rel)), "q": len(_evidence_rows(root, q_rel)),
              "g": len(_evidence_rows(root, g_ev, (g_file,))),
              "h": len(_evidence_rows(root, g_ev, (h_file,)))}
    assert all(before.values()) and _dangling_evidence(root) == 0, \
        f"fixture: evidence before the edit {before}, dangling {_dangling_evidence(root)}"
    _write(p, "# P\n\n**Related:** y.md\n\nA plain doc, edited.\n")
    _write(g, g_v1.replace("rel: depends-on -> [[cdoc]]\n\n", ""))
    _invoke(["ingest", proj])
    after = {"p": len(_evidence_rows(root, p_rel)), "q": len(_evidence_rows(root, q_rel)),
             "g": len(_evidence_rows(root, g_ev, (g_file,))),
             "h": len(_evidence_rows(root, g_ev, (h_file,)))}
    assert after["p"] == 0, f"p.md's old `Related: x.md` evidence row survived the edit: {after}"
    learned1 = (_rows(root, learned_link)[0][0], len(_evidence_rows(root, learned_ev)))
    assert learned1 == learned0, \
        (f"the grep-learned (link, evidence) on docs/p.md changed across the edit: "
         f"{learned0} -> {learned1}")
    assert after["g"] == 0, f"g.md's deleted rel: line kept its evidence row: {after}"
    assert after["q"] == before["q"] and after["h"] == before["h"], \
        f"another doc's evidence for the same target changed: before {before}, after {after}"
    assert _dangling_evidence(root) == 0, \
        f"{_dangling_evidence(root)} evidence row(s) name a missing entity after the edit"


_SPEC_V1 = ("# Spec\n\nThe classes.\n\n```\nWalrus:\n    swim(depth) -> Ocean\n"
            "Narwhal:\n    dive(depth) -> Reef\n```\n")


def _sub_mentions(root: Path, sub: str) -> list:
    return sorted(r[0] for r in _rows(root, (
        "SELECT c.name FROM entity_links el JOIN entities o ON o.id = el.entity_id "
        "JOIN entities c ON c.id = el.concept_id JOIN linkage_types lt ON lt.id = el.linkage_id "
        "WHERE o.name = ? AND lt.name = 'mentions'"), (sub,)))


def test_pin_an_edit_clears_a_sub_rows_old_mentions_and_keeps_its_siblings(proj_inproc):
    """(2) The markdown semantic record's sub-rows: a fenced class spec in a plain doc writes
    one `doc` sub-row per class (`docs/s.md::Walrus`, `docs/s.md::Narwhal`) with evidence-less
    `mentions` of its methods and type refs. Under bug-353's fix the lenient doc's rows are
    kept across `rmx ingest`, so `clear_record_output` must clear each sub-row's previous
    mentions. Walrus's `swim` -> `paddle` (and `Ocean` -> `Lagoon`): its old mentions go, the
    new ones land, and the sibling Narwhal keeps its own (`dive`, `Reef`).
    (A GMD `###` anchor's body terms are B1's: the into-leg clear on every kept anchor.)
    Mutant: `clear_record_output` without its sub-row `mentions` query."""
    base, proj, root = proj_inproc
    s = _write(proj / "docs" / "s.md", _SPEC_V1)
    _invoke(["ingest", proj])
    w0, n0 = _sub_mentions(root, "docs/s.md::Walrus"), _sub_mentions(root, "docs/s.md::Narwhal")
    assert "swim" in w0 and "Ocean" in w0 and "dive" in n0 and "Reef" in n0, \
        f"fixture: the sub-rows' mentions: Walrus {w0}, Narwhal {n0}"
    _write(s, _SPEC_V1.replace("swim(depth) -> Ocean", "paddle(depth) -> Lagoon"))
    _invoke(["ingest", proj])
    w1, n1 = _sub_mentions(root, "docs/s.md::Walrus"), _sub_mentions(root, "docs/s.md::Narwhal")
    assert "swim" not in w1 and "Ocean" not in w1, \
        f"Walrus's old mentions survived the edit: {w1}"
    assert "paddle" in w1 and "Lagoon" in w1, f"Walrus's new mentions are missing: {w1}"
    assert n1 == n0, f"the sibling Narwhal's mentions changed: {n0} -> {n1}"


def test_pin_links_cleared_counts_only_the_links_that_existed(proj_inproc):
    """(3) c-M1's count: `links_cleared` on the report equals the `unlink` events the
    re-derive logged (each a link that existed), not the keys it tried. Through
    `rmx ingest-gmd <docs>`, whose report prints `links_cleared`; the edit deletes only the
    root `rel:` line, whose adoc#root key was unlinked by hand before (tried, already gone).
    Mutant: `unlink_many` returns `len(items)` (every key tried)."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                           "# C {#root}\n\nBody of c.\n"))
    a_v1 = _b1_doc("adoc", v2=False)
    a = _write(docs / "a.md", a_v1)
    _invoke(["ingest-gmd", docs])
    _invoke(["unlink", "--type", "depends-on", "adoc#root", "cdoc"])
    log = root / "facts.log"
    mark = len(log.read_text(encoding="utf-8").splitlines())
    _write(a, a_v1.replace("rel: depends-on -> [[cdoc]]\n\n", ""))
    out = _invoke(["ingest-gmd", docs])
    events = [json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines()[mark:]
              if ln.strip()]
    unlinks = [e for e in events if e.get("op") == "unlink"]
    assert not [e for e in unlinks if e.get("c") == "adoc#root" and e.get("e") == "cdoc"
                and e.get("linkage") == "depends-on"], "the gone adoc#root key was logged"
    reported = _term(out, "links_cleared")
    assert reported is not None, f"the ingest-gmd report prints no links_cleared:\n{out}"
    assert reported == len(unlinks), \
        (f"links_cleared reports {reported}, but the re-derive logged {len(unlinks)} unlink "
         f"event(s): it counts keys tried, not links removed")


def test_pin_a_drifted_relational_row_is_deleted_and_logged(proj_inproc):
    """L333 f2-M1: a relational `entity_links` row whose fragment bit is unset (drift: the
    bitmap and the table disagree) is deleted by the re-derive clear AND gets its `unlink`
    event in facts.log, so a replay drops it too. The drift is planted on the throwaway store:
    the zanzibar -> adoc#sec `mentions` bit is discarded from its fragment, its row kept."""
    base, proj, root = proj_inproc
    docs = proj / "docs"
    c = _write(docs / "c.md", ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n'
                               "# C {#root}\n\nBody of c.\n"))
    a = _write(docs / "a.md", _b1_doc("adoc", v2=False))
    _route_sync(proj, root, [c, a])
    ids = _ids(root, "zanzibar", "adoc#sec")
    assert len(ids) == 2, f"fixture: {ids}"
    row = ("SELECT count(*) FROM entity_links el JOIN linkage_types lt ON lt.id = el.linkage_id "
           "WHERE lt.name = 'mentions' AND el.concept_id = ? AND el.entity_id = ?")
    args = (ids["zanzibar"], ids["adoc#sec"])

    def _drift(s):
        frag = s._load_fragment("mentions")
        bit = s._pack(*args)
        assert bit in frag, "fixture: the mentions bit is not set before the drift"
        frag.discard(bit)
        s._dirty_fragments.add("mentions")
        s.flush_fragments()
    _with_store(root, _drift)
    assert _rows(root, row, args)[0][0] == 1, "fixture: the drift took the relational row too"
    log = root / "facts.log"
    mark = len(log.read_text(encoding="utf-8").splitlines())
    _write(a, _b1_doc("adoc", v2=True))
    _route_sync(proj, root, [a])
    assert _rows(root, row, args)[0][0] == 0, "the drifted zanzibar -> adoc#sec row survived the clear"
    events = [json.loads(ln) for ln in log.read_text(encoding="utf-8").splitlines()[mark:]
              if ln.strip()]
    hit = [e for e in events if e.get("op") == "unlink" and e.get("linkage") == "mentions"
           and e.get("c") == "zanzibar" and e.get("e") == "adoc#sec"]
    assert len(hit) == 1, (f"the drifted row was deleted with {len(hit)} `unlink` event(s), not 1: "
                           "a replay would keep it")


# =============================================================================================
# Task 33.1 R3 (AC-4, bug-517): an edited doc writes only its edge delta. The expected events
# come from two fresh stores' ingests of the two versions, never a fixed zero: `unlink` events
# are exactly the keys the edit removed (each once), `link` events the keys it added plus those
# whose weight changed, `entity` events the rows whose (path, tldr, meta) differ; `entity_links`
# grows by at most the added keys' slots; the doc's edges and weights equal a fresh store's
# ingest of the edited version.
# =============================================================================================

def _edge_state(root: Path) -> dict:
    """{(linkage, concept kind, concept name, entity kind, entity name): weight}, by NAME."""
    return {(lt, ck, cn, ek, en): (None if w is None else round(float(w), 6))
            for lt, ck, cn, ek, en, w in _rows(root, (
                "SELECT lt.name, c.kind, c.name, e.kind, e.name, el.weight FROM entity_links el "
                "JOIN linkage_types lt ON lt.id = el.linkage_id "
                "JOIN entities c ON c.id = el.concept_id JOIN entities e ON e.id = el.entity_id"))}


def _entity_state(root: Path) -> dict:
    """{(kind, name): (path, tldr, meta as parsed JSON text)}."""
    return {(k, n): (p, t, None if m is None else json.dumps(json.loads(m), sort_keys=True))
            for k, n, p, t, m in _rows(root, "SELECT kind, name, path, tldr, meta FROM entities")}


def _link_slots(root: Path) -> int:
    return _rows(root, "SELECT estimated_size FROM duckdb_tables() "
                       "WHERE table_name = 'entity_links'")[0][0]


def _events_after(root: Path, offset: int) -> list:
    with open(root / "facts.log", "rb") as fh:
        fh.seek(offset)
        tail = fh.read().decode("utf-8")
    return [json.loads(ln) for ln in tail.splitlines() if ln.strip()]


def _edge_key(ev: dict) -> tuple:
    return (ev.get("linkage"), ev.get("c_kind"), ev.get("c"), ev.get("e_kind"), ev.get("e"))


def _three_nodes(extra: str = "") -> str:
    return ('---\ngmd: "0.1"\nid: tdoc\ntitle: "T"\ntags: [t]\n---\n\n# T {#root}\n\n'
            f"Root prose.\n\n{extra}## One {{#one}}\n\nwalrus prose.\n\n"
            "## Two {#two}\n\nnarwhal prose.\n\n## Three {#three}\n\nquokka prose.\n")


_C_DOC = ('---\ngmd: "0.1"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n# C {#root}\n\n'
          "Body of c.\n")

# A copy of two real `workflow/bug_registry.md` row blocks (bug-615 and bug-616, read at
# 119ea8c9), frontmatter, table rows and detail sections as the registry holds them
# (lesson spec-lessons#t-real-input). The edit is bug-615's status cell, as the lead edits it.
_REGISTRY = (
    '---\ngmd: "0.1"\nid: bug_registry\ntitle: "Bug Registry — known bugs, root causes, and '
    'fixes"\ntags: [process, bugs, governance]\nmetadata:\n  node_type: registry\n---\n\n'
    "# Bug Registry {#root}\n\n## Registry {#registry}\n\n"
    "| ID | Opened | Release | Summary | Status | Fix | Seen | Family | Guard |\n"
    "|----|----|----|----|----|----|----|----|----|\n"
    "| bug-615 | 2026-12-07 | - | [arch-331's facts.log count (2026-12-07, 33.1 Q-c): a "
    "concept's description is…](#bug-615) | open | - | 1 | graph-consistency | prose-only |\n"
    "| bug-616 | 2026-12-07 | - | [arch-331's 33.1 Q-d (2026-12-07): a Lance vector delete "
    "inside a transaction() that…](#bug-616) | open | - | 1 | graph-consistency | prose-only |\n"
    "\n## Details {#details}\n\n### bug-615 {#bug-615}\n\n- **Opened:** 2026-12-07\n"
    "- **Release:** -\n- **Symptom:** arch-331's facts.log count (2026-12-07, 33.1 Q-c): a "
    "concept's description is last-writer-wins across the docs that define it, while the code "
    "comment says first-wins; 4.4% of repeated concept events flip one\n"
    "- **Files:** `src/refmatrix/store.py` (`_bulk_add_concepts`, the concept upsert)\n"
    "- **Root cause:** the bulk path's conflict clause overwrites `tldr` on every upsert\n"
    "- **Fix:** open: decide first-wins or a merge rule after 33.1's AC-6 measurement (L537)\n"
    "- **Status:** open\n- **Tags:** concepts, ingest, 33.1\n"
    "- **Prior:** `none` / n/a / novel\n"
    "- **Seen:** 1 · family graph-consistency · guard prose-only\n\n"
    "### bug-616 {#bug-616}\n\n- **Opened:** 2026-12-07\n- **Release:** -\n"
    "- **Symptom:** arch-331's 33.1 Q-d (2026-12-07): a Lance vector delete inside a "
    "`transaction()` that rolls back is not undone; the catalog keeps rows whose vectors are "
    "gone\n- **Files:** `src/refmatrix/store.py` (the batched Lance drops "
    "[[task-33.1-stop-no-op-writes#q-d]] names)\n"
    "- **Root cause:** Lance deletes apply at once, outside DuckDB's transaction; bug-248's "
    "fix in 33.1 covers only the facts.log event and the bitmap bits\n"
    "- **Fix:** open: 33.1 GREEN's census lists each site; then defer the deletes to COMMIT or "
    "re-add on rollback (Q-d (a), L537)\n- **Status:** open\n"
    "- **Tags:** lance, transaction, rollback, 33.1\n- **Prior:** `none` / n/a / novel\n"
    "- **Seen:** 1 · family graph-consistency · guard prose-only\n")

_COREF_HEAD = ('---\ngmd: "0.1"\nid: m\ntitle: "m"\ntags: [project]\nmetadata:\n'
               "  type: feedback\n---\n# m {#root}\n\n")
_COREF_TAIL = "\n\n## Sec {#sec}\n\nsection prose of m.\n"

# case: (route, owner, {relpath: v1 text}, {relpath: v2 text}). `route` is how the user runs it;
# the bridge's paths are under the memory dir, every other case's under the project. `owner` names
# the edited doc's rows (`owner`, `owner#<anchor>`, `owner::<sub>`): "the doc's own edges" are the
# edges with an end among them. An edge between two other rows (`ref/x.md` -> `docs/x.md`, made
# when p.md first named x.md) is not the doc's: the edit does not remove it, though a fresh
# ingest of the edited version never makes it.
_DELTA_CASES = {
    "body-term-within-a-line": ("sync", "adoc", {"docs/c.md": _C_DOC,
                                         "docs/a.md": _b1_doc("adoc", v2=False)},
                                {"docs/a.md": _b1_doc("adoc", v2=False).replace(
                                    "Body names zanzibar zanzibar.", "Body names quokka quokka.")}),
    "line-added-above-three-nodes": ("ingest-gmd", "tdoc", {"docs/t.md": _three_nodes()},
                                     {"docs/t.md": _three_nodes("An added line.\n\n")}),
    "term-weight-changed": ("sync", "adoc", {"docs/c.md": _C_DOC, "docs/a.md": _b1_doc("adoc", v2=False)},
                            {"docs/a.md": _b1_doc("adoc", v2=False).replace(
                                "Body names zanzibar zanzibar.",
                                "Body names zanzibar zanzibar zanzibar.")}),
    "rel-line-removed": ("sync", "adoc", {"docs/c.md": _C_DOC, "docs/a.md": _b1_doc("adoc", v2=False)},
                         {"docs/a.md": _b1_doc("adoc", v2=False).replace(
                             "rel: depends-on -> [[cdoc]]\n\n", "")}),
    "registry-row-edited": ("sync", "bug_registry", {"docs/bug_registry.md": _REGISTRY},
                            {"docs/bug_registry.md": _REGISTRY.replace(
                                "#bug-615) | open | - |", "#bug-615) | fixed | 0a1b2c3d |")}),
    "related-label-rmx-ingest": ("ingest", "docs/p.md", {
        "docs/x.md": PLAIN.format(n="x"), "docs/y.md": PLAIN.format(n="y"),
        "docs/p.md": "# Plain\n\n**Related:** x.md\n\nA plain doc.\n"},
        {"docs/p.md": "# Plain\n\n**Related:** y.md\n\nA plain doc.\n"}),
    "related-label-rmx-sync": ("sync", "docs/p.md", {
        "docs/x.md": PLAIN.format(n="x"), "docs/y.md": PLAIN.format(n="y"),
        "docs/p.md": "# Plain\n\n**Related:** x.md\n\nA plain doc.\n"},
        {"docs/p.md": "# Plain\n\n**Related:** y.md\n\nA plain doc.\n"}),
    "bridge-memory-coref": ("bridge", "m", {"m.md": _COREF_HEAD + _COREF_V1 + _COREF_TAIL,
                                       "n.md": N_MD + "\n" + _COREF_V1 + "\n"},
                            {"m.md": _COREF_HEAD + _COREF_V2 + _COREF_TAIL}),
}


def _delta_run(route: str, proj: Path, files: "list[Path]") -> None:
    if route == "sync":
        _route_sync(proj, None, files)
    elif route == "ingest":
        _invoke(["ingest", proj])
    elif route == "ingest-gmd":
        _invoke(["ingest-gmd", proj / "docs"])
    else:
        _bridge(proj)


@pytest.mark.parametrize("case", sorted(_DELTA_CASES))
def test_an_edited_doc_writes_only_its_edge_delta(proj_inproc, monkeypatch, case):
    """Through the commands users run: `rmx sync -f --semantic` (its batch's `deferred_links`),
    `rmx ingest` (the records applier's outer `deferred_links`), `rmx ingest-gmd` and the
    bridge (`RMX_INGEST_COREF=1`: the coref `bulk_link`). Every problem is listed in one
    message, the first leading. Mutants: the scope unlinks nothing at exit (removed-term
    cases); it unlinks a re-written key (an `unlink` of a kept key); a weight change inside the
    scope not logged (weight case); `bulk_link`'s first-wins applied to a kept key (the
    fresh-store equality); writes caught at the `deferred_links` flush (the two records
    cases)."""
    route, owner, v1, v2 = _DELTA_CASES[case]
    base, proj, root = proj_inproc
    if route == "bridge":
        monkeypatch.setenv("RMX_INGEST_COREF", "1")
    home = base / "memory" if route == "bridge" else proj
    paths = {rel: _write(home / rel, text) for rel, text in v1.items()}
    _delta_run(route, home, list(paths.values()))
    s1_edges, s1_ents = _edge_state(root), _entity_state(root)
    slots0 = _link_slots(root)
    mark = (root / "facts.log").stat().st_size
    for rel, text in v2.items():
        _write(paths[rel], text)
    _delta_run(route, home, [paths[rel] for rel in v2])
    events = _events_after(root, mark)
    live_edges, slots1 = _edge_state(root), _link_slots(root)

    fresh = base / "fresh" / "proj" / ".refmatrix"
    fresh.mkdir(parents=True)
    fs = Store(fresh)
    fs.init()
    fs.close()
    monkeypatch.setenv("REFMATRIX_ROOT", str(fresh))
    try:
        _delta_run(route, home, list(paths.values()))
    finally:
        monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    f2_edges, f2_ents = _edge_state(fresh), _entity_state(fresh)
    assert f2_edges and s1_edges, f"fixture ({case}): an ingest wrote no edges"

    def owned(k: tuple) -> bool:
        return any(n == owner or n.startswith((owner + "#", owner + "::")) for n in (k[2], k[4]))

    removed = {k for k in set(s1_edges) - set(f2_edges) if owned(k)}
    added = set(f2_edges) - set(s1_edges)
    reweighted = {k for k in set(s1_edges) & set(f2_edges) if s1_edges[k] != f2_edges[k]}
    changed_rows = {k for k, v in f2_ents.items() if s1_ents.get(k) != v}
    unlinks = [_edge_key(e) for e in events if e.get("op") == "unlink"]
    links = {_edge_key(e) for e in events if e.get("op") == "link"}
    entity_evs = {(e.get("kind"), e.get("name")) for e in events if e.get("op") == "entity"}
    problems = []
    if sorted(unlinks) != sorted(removed):
        problems.append(f"{len(unlinks)} unlink events for an edit that removed {len(removed)} "
                        f"link(s); of a kept key: {len(set(unlinks) - removed)}, missing: "
                        f"{sorted(removed - set(unlinks))[:5]}")
    if links != added | reweighted:
        problems.append(f"{len(links)} link event keys for {len(added)} added and "
                        f"{len(reweighted)} reweighted key(s); unchanged keys re-linked: "
                        f"{len(links - added - reweighted)}, missing: "
                        f"{sorted((added | reweighted) - links)[:5]}")
    if entity_evs != changed_rows:
        problems.append(f"{len(entity_evs)} entity events for {len(changed_rows)} changed "
                        f"row(s); unchanged rows logged: {len(entity_evs - changed_rows)}, "
                        f"missing: {sorted(changed_rows - entity_evs)[:5]}")
    if slots1 - slots0 > len(added):
        problems.append(f"entity_links slots {slots0} -> {slots1} for {len(added)} added key(s)")
    live_own = {k: w for k, w in live_edges.items() if owned(k)}
    f2_own = {k: w for k, w in f2_edges.items() if owned(k)}
    if live_own != f2_own:
        diff = {k: (live_own.get(k), f2_own.get(k))
                for k in set(live_own) ^ set(f2_own) | {
                    k for k in set(live_own) & set(f2_own) if live_own[k] != f2_own[k]}}
        problems.append(f"the doc's edges after the edit differ from a fresh ingest of the edited "
                        f"version at {len(diff)} key(s) (live, fresh): {sorted(diff.items())[:5]}")
    assert not problems, f"{case}: " + "; ".join(problems)


# =============================================================================================
# Fix round 331b (bsd-331 B2): sync keeps an edited plain doc in place (33.1 A2), so it must
# also remove what the purge used to clean, and write nothing for what did not change: a
# removed or renamed `### PascalCase` sub-entity (B2-1), and the lenient anchors `rmx ingest`
# gave the plain doc (B2-2).
# =============================================================================================

_PLAN_V1 = ("# Feature plan\n\nThe feature.\n\n### WidgetStore\n\nHolds the widgets.\n\n"
            "### CacheLayer\n\nCaches the widgets.\n")


def _subs(root: Path, rel: str) -> dict:
    """{sub-entity name: its `specifies` link count} for `rel`'s `::` rows."""
    return dict(_rows(root, (
        "SELECT e.name, (SELECT count(*) FROM entity_links el JOIN linkage_types lt "
        "ON lt.id = el.linkage_id WHERE el.entity_id = e.id AND lt.name = 'specifies') "
        "FROM entities e WHERE e.kind = 'doc' AND e.name LIKE ?"), (f"{rel}::%",)))


def _events_naming(events: list, prefix: str) -> list:
    """Graph events (entity, link, unlink, protect, tombstone...) naming a row under `prefix`.
    Evidence ops are left out: 33.1 D3 keeps evidence's clear-and-add for an edited doc
    (`task-33.1-stop-no-op-writes#d3-scope`), so an unchanged sub-row's `evidence_delete` +
    `evidence` pair is by design (seen at 8c40228d, lane red-331b-7373d2d1)."""
    return [(e.get("op"), e.get("name") or e.get("e") or e.get("c")) for e in events
            if e.get("op") not in ("evidence", "evidence_delete", "rel_evidence_delete")
            and any(isinstance(e.get(k), str) and e[k].startswith(prefix)
                    for k in ("name", "e", "c"))]


@pytest.mark.parametrize("edit", ["renamed", "removed"])
@pytest.mark.parametrize("route", ["rmx-sync", "rmx-ingest"])
def test_a_plain_docs_gone_sub_entity_is_removed_and_an_unchanged_one_writes_nothing(
        proj_inproc, route, edit):
    """B2-1: a plan doc's `### CacheLayer` renamed (`QueueLayer`) or removed. After the edit's
    `rmx sync -f` (then also after an unchanged `rmx ingest`) or its `rmx ingest`, the row
    `plans/feature.md::CacheLayer` and its `specifies` edge are gone, and the unchanged
    `::WidgetStore` sub-entity logged no event (at 8c40228d the sync kept CacheLayer forever;
    the ingest route kept it too, pre-existing)."""
    base, proj, root = proj_inproc
    rel = "plans/feature.md"
    p = _write(proj / rel, _PLAN_V1)
    _invoke(["ingest", proj])
    subs0 = _subs(root, rel)
    assert subs0.get(f"{rel}::CacheLayer") and subs0.get(f"{rel}::WidgetStore"), \
        f"fixture: the plan's sub-entities after the first ingest: {subs0}"
    v2 = (_PLAN_V1.replace("### CacheLayer", "### QueueLayer") if edit == "renamed"
          else _PLAN_V1.replace("\n\n### CacheLayer\n\nCaches the widgets.", ""))
    mark = (root / "facts.log").stat().st_size
    _write(p, v2)
    runs = ([("rmx sync", ["sync", "--project-root", proj, "--semantic", "-f", p.resolve()]),
             ("the next rmx ingest", ["ingest", proj])] if route == "rmx-sync"
            else [("rmx ingest", ["ingest", proj])])
    problems = []
    for what, args in runs:
        _invoke(args)
        subs = _subs(root, rel)
        if f"{rel}::CacheLayer" in subs:
            problems.append(f"{rel}::CacheLayer still exists after {what}, with "
                            f"{subs[f'{rel}::CacheLayer']} specifies edge(s)")
        if edit == "renamed" and not subs.get(f"{rel}::QueueLayer"):
            problems.append(f"{rel}::QueueLayer or its specifies edge is missing after {what}")
        if not subs.get(f"{rel}::WidgetStore"):
            problems.append(f"the unchanged {rel}::WidgetStore lost its row or edge after {what}")
    touched = _events_naming(_events_after(root, mark), f"{rel}::WidgetStore")
    if touched:
        problems.append(f"the unchanged {rel}::WidgetStore logged {touched}")
    assert not problems, "; ".join(problems)


def _anchor_terms(root: Path, rel: str) -> dict:
    """{anchor name: sorted (linkage, concept) of its `mentions` / `lead` edges}."""
    out: dict = {}
    for a, lt, c in _rows(root, (
            "SELECT e.name, lt.name, c.name FROM entities e JOIN entity_links el "
            "ON el.entity_id = e.id JOIN linkage_types lt ON lt.id = el.linkage_id "
            "JOIN entities c ON c.id = el.concept_id "
            "WHERE e.name LIKE ? AND lt.name IN ('mentions', 'lead')"), (f"{rel}#%",)):
        out.setdefault(a, []).append((lt, c.lower()))
    return {a: sorted(v) for a, v in out.items()}


def test_a_plain_docs_lenient_anchor_drops_an_edited_away_term_on_sync(proj_inproc):
    """B2-2 (bsd-331 P6): `rmx ingest` gives plain `docs/zoo.md` lenient anchors with
    `mentions` / `lead` edges to their terms. "Walrus tusks." edited to "Penguin flippers."
    and `rmx sync -f`: no anchor of zoo.md keeps a `mentions` or `lead` edge to walrus or
    tusks, and the unchanged section's anchor logs no event."""
    base, proj, root = proj_inproc
    rel = "docs/zoo.md"
    v1 = "# Zoo\n\nWalrus tusks.\n\n## Otters\n\nOtters float calmly.\n"
    p = _write(proj / rel, v1)
    _invoke(["ingest", proj])
    terms0 = _anchor_terms(root, rel)
    edited = [a for a, v in terms0.items() if any(c == "walrus" for _lt, c in v)]
    kept = [a for a, v in terms0.items() if any(c == "otters" for _lt, c in v)]
    assert edited and kept and not set(edited) & set(kept), \
        f"fixture: zoo.md's lenient anchors after the ingest: {terms0}"
    mark = (root / "facts.log").stat().st_size
    _write(p, v1.replace("Walrus tusks.", "Penguin flippers."))
    _invoke(["sync", "--project-root", proj, "--semantic", "-f", p.resolve()])
    terms1 = _anchor_terms(root, rel)
    stale = {a: [x for x in v if x[1] in ("walrus", "tusks")] for a, v in terms1.items()}
    stale = {a: v for a, v in stale.items() if v}
    assert not stale, f"after the edit's rmx sync, zoo.md's anchors keep {stale}"
    touched = [t for a in kept for t in _events_naming(_events_after(root, mark), a)]
    assert not touched, f"the unchanged anchor(s) {kept} logged {touched}"


# =============================================================================================
# 35.0's fix round, bsd-350 pass 2 (350-B1 narrowed; the lead's A5): the background flushes and
# the daemon legs. The watch flush (`_sync_watch_batch`) and the async flush
# (`_op_flush_queue_async`) run `sync_files` with no terminal and dropped `gmd_report` and
# `gmd_stats`: their surface is the `sync.log` line `_sync_paths` writes, which said
# `paths=1 +1 ~0 -0 touched=1 semantic=False` for a doc with an unresolved commit ref. The
# ruling: each nonzero counter is a ` <name>=<n>` token on that line. The pins below hold the
# daemon legs green-350's B1 fix built (D1 the op's `gmd_report`, D2 its per-op reset, R1 the
# refused sync's error, X6 the foreground watcher), each killed by bsd-350's survivor bundle.
# =============================================================================================

def _commit_doc(n: int = 0) -> str:
    """A 0.2 doc citing a commit no git answers for: the pass counts `commit_unresolved` 1."""
    return ('---\ngmd: "0.2"\nid: cdoc\ntitle: "C"\ntags: [t]\n---\n\n# C {#root}\n\n'
            f"Fixed in [[commit:deadbeefcafe]], revision {n}.\n")


def _sync_log(root: Path) -> list:
    p = root / "sync.log"
    return p.read_text().splitlines() if p.exists() else []


def _token(line: str, name: str) -> "int | None":
    m = re.search(rf"(?:^|\s){re.escape(name)}=(\d+)(?=\s|$)", line)
    return int(m.group(1)) if m else None


def _one_line(text: str) -> str:
    return " ".join(text.split())


@pytest.mark.timeout(300)
def test_a5_a_watch_flush_writes_the_counters_on_its_sync_log_line(proj_watched):
    """A real watching daemon flushes a 0.2 doc citing `[[commit:deadbeefcafe]]`; the
    `sync.log` line of that flush carries ` commit_unresolved=1` (the A5 ruling). The poll
    re-writes the doc (each write a fresh fs event: the first can land before the observer is
    scheduled)."""
    base, proj, root = proj_watched
    c = proj / "docs" / "c.md"
    _spawn_watching(root, proj)
    seen, n0 = len(_log_lines(root)), len(_sync_log(root))
    deadline = time.monotonic() + 120.0
    n = 0
    while time.monotonic() < deadline:
        if any("watch flush" in ln for ln in _log_lines(root)[seen:]):
            break
        n += 1
        _write(c, _commit_doc(n))
        for _ in range(15):
            time.sleep(0.2)
            if any("watch flush" in ln for ln in _log_lines(root)[seen:]):
                break
    flushed = [ln for ln in _log_lines(root)[seen:] if "watch flush" in ln]
    assert flushed and not any("failed" in ln for ln in flushed), \
        f"fixture: no clean watch flush in 120 s: {flushed or _log_lines(root)[-10:]}"
    new = _sync_log(root)[n0:]
    assert new, f"fixture: the watch flush wrote no sync.log line: {flushed}"
    assert any(_token(ln, "commit_unresolved") == 1 for ln in new), \
        f"the watch flush's sync.log line does not carry commit_unresolved=1:\n" + "\n".join(new)


@pytest.mark.timeout(240)
def test_a5_an_async_flush_writes_the_counters_on_its_sync_log_line(proj_daemon):
    """The same doc, queued and flushed by the daemon's `flush_queue_async` op (what the Edit,
    Stop and SessionStart hooks dial): the flush's `sync.log` line carries
    ` commit_unresolved=1`."""
    from refmatrix.sync import enqueue
    base, proj, root = proj_daemon
    c = _write(proj / "docs" / "c.md", _commit_doc())
    n0 = len(_sync_log(root))
    enqueue(root, [str(c.resolve())])
    resp = dm.call(root, "flush_queue_async", {"project_root": str(proj), "semantic": False},
                   timeout=30.0, retries=0)
    assert resp.get("ok") and resp["result"].get("queued"), \
        f"fixture: the async flush was not queued: {resp}"
    deadline = time.monotonic() + 60.0
    mine: list = []
    while time.monotonic() < deadline:
        mine = [ln for ln in _sync_log(root)[n0:] if " paths=1 " in f" {ln} "]
        if mine:
            break
        time.sleep(0.3)
    assert mine, ("fixture: no sync.log line for the one queued path in 60 s; rmxd.log tail:\n"
                  + "\n".join(_log_lines(root)[-10:]))
    assert _token(mine[0], "commit_unresolved") == 1, \
        f"the async flush's sync.log line does not carry commit_unresolved=1:\n{mine[0]}"


@pytest.mark.timeout(300)
def test_a5_pin_daemon_up_ingest_prints_this_ops_report_once(proj_daemon):
    """D1, D2: `rmx ingest <proj>` with the daemon up prints the GMD pass's report from the
    `ingest_path` op's `gmd_report`, and the op resets the report list per op, so the second
    ingest (after an edit) prints exactly one report, with its own commit_unresolved line.
    Mutants (f84d4c3e): MUT-D1 the op drops `gmd_report`; MUT-D2 the per-op reset goes."""
    base, proj, root = proj_daemon
    c = _write(proj / "docs" / "c.md", _commit_doc(1))
    first = _invoke(["ingest", proj])
    _write(c, _commit_doc(2))
    second = _one_line(_invoke(["ingest", proj]))
    assert dm.ping(root), "fixture: the daemon went down; this is the daemon leg"
    heads = re.findall(r"ingested \d+ doc\(s\), \d+ node\(s\)", second)
    commits = re.findall(r"commit refs unresolved: 1 ", second)
    assert len(heads) == 1 and len(commits) == 1, (
        f"the second daemon-up `rmx ingest` printed {len(heads)} report(s) and {len(commits)} "
        f"commit_unresolved line(s), want 1 and 1:\nfirst:\n{first}\nsecond:\n{second}")


@pytest.mark.timeout(240)
def test_a5_pin_a_refused_daemon_sync_error_carries_the_report(proj_daemon):
    """R1: a daemon-up `rmx sync -f` with one refused GMD file (a list title) and one healthy
    0.2 doc fails (exit 1) and its error still carries the pass's report: on the daemon route
    the raise replaces the result, so the error is the only surface. Mutant (f84d4c3e): MUT-R1
    `raise_if_refused` drops the report from `SyncRefusedError`."""
    base, proj, root = proj_daemon
    c = _write(proj / "docs" / "c.md", _commit_doc())
    bad = _write(proj / "docs" / "bad.md", '---\ngmd: "0.1"\nid: bad\ntitle: [x, y]\ntags: [t]\n'
                                            "---\n\n# Bad {#root}\n\nBad.\n")
    r = CliRunner().invoke(cli_mod.main, ["sync", "--project-root", str(proj), "-f",
                                          str(c.resolve()), "-f", str(bad.resolve())])
    text = _one_line(r.output)
    assert dm.ping(root), "fixture: the daemon went down; this is the daemon leg"
    assert r.exit_code == 1 and "refused" in text, \
        f"fixture: the sync was not refused (exit {r.exit_code}):\n{r.output}"
    assert "commit refs unresolved: 1 " in text, \
        f"the refused daemon sync's error does not carry the GMD report:\n{r.output}"


@pytest.mark.timeout(240)
def test_a5_pin_foreground_watch_prints_the_report(proj_inproc):
    """X6: `rmx watch <proj>` (no daemon) prints the GMD pass's report for a batch, so a 0.2
    doc's unresolved commit ref reaches the terminal. Run as a child, the way a user runs it.
    Mutant (f84d4c3e): MUT-X6 the watcher's `_say_gmd_report(report)` goes."""
    import signal
    import subprocess
    import sys
    from tests.test_sync_fails_loudly import _cli_env
    base, proj, root = proj_inproc
    c = proj / "docs" / "c.md"
    env = _cli_env(root)
    log = base / "watch.out"
    with log.open("w") as fh:
        p = subprocess.Popen([sys.executable, "-m", "refmatrix.cli", "watch", "--debounce",
                              "100", str(proj)], stdout=fh, stderr=subprocess.STDOUT,
                             cwd=str(proj), env=env)
    rmx_sandbox.register_spawn(p.pid, root, "35.0 A5 X6 foreground rmx watch")
    try:
        deadline = time.monotonic() + 120.0
        n = 0
        while time.monotonic() < deadline:
            text = log.read_text(errors="replace")
            if "synced" in text:
                break
            if "watching" in text:
                n += 1
                _write(c, _commit_doc(n))
            time.sleep(1.5)
        time.sleep(0.5)  # the batch's report lines follow its `synced` line
        text = log.read_text(errors="replace")
        assert "synced" in text, f"fixture: the watcher synced no batch in 120 s:\n{text}"
    finally:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=10)
    text = log.read_text(errors="replace")
    assert "commit refs unresolved: 1 " in _one_line(text), \
        f"the foreground watcher's batch does not print the GMD report:\n{text}"
