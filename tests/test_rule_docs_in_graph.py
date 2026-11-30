"""Rule docs (CLAUDE.md, the project profile, .claude rules) in the graph: ignore re-includes,
hidden dirs, binding, replay fidelity and the reingest route (bug-216, bug-241).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from the 19 bug-216 / bug-241 round files; each
section below is headed by the file it came from.

bug-216 AC-2 (R1+R2), AC-3 (R2) and R2's behavioural walker table — end to end on a throwaway
store.

Spec: workflow/finished/plans/task-bug216-rule-docs-in-graph.md (#ac-2, #ac-3, #r2).

Every route is the production one, on a REAL `Store` under a SHORT `/tmp` mkdtemp root (macOS
`sun_path` is ~104 bytes; the in-process daemon opens no socket here, but the root shape is the
one the daemon tests use):

  sync     `sync.sync_files` -> `_sync_paths` -> `_sync_one` (the route the watcher, the
           post-commit hook and `rmx sync` share)
  watcher  `Daemon._start_watcher`: the REAL handler, debouncer, `_flush` and `sync_files`.
           Only `watchdog.observers.Observer` is replaced (external library; the fake records
           the handler so events are delivered deterministically instead of by FSEvents).
  ingest-gmd (daemon)  `daemon._op_ingest_gmd` on an in-process `Daemon` (no socket)
  ingest-gmd (cli)     `rmx ingest-gmd <proj>` through CliRunner with no daemon up: the CLI's
                       in-process branch (`_ingest_gmd_in_process`)
  ingest   `ingest.ingest_path` (the full `rmx ingest` walk)

Direction (bug-216's corrected diagnosis, 2026-11-13): the ingester stores `rel: X verb -> Y` as
`store.link(verb, X, Y)` = (linkage, concept, entity), i.e. `entity_links(entity_id = Y = the
TARGET, concept_id = X = the SOURCE)`. Every edge assertion below reads it that way and also
pins that the reversed row does NOT exist.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from pathlib import Path

import pytest

from refmatrix.store import Store
import rmx_sandbox  # task-29.4 #r5: test roots live under the sandbox root (short_root)
from refmatrix.ingest_gmd import ingest_gmd_paths
import ast
from refmatrix import ingest as ingest_mod
from refmatrix.ingest import INGEST_IGNORE_DIRS, load_ignore_spec, should_ignore
import subprocess
import sys
from click.testing import CliRunner
from refmatrix import cli as cli_mod
import json
from collections import Counter
from refmatrix import daemon as daemon_mod
from refmatrix import verbs
import duckdb
import numpy as np
import stat
from pyroaring import BitMap64
from refmatrix.store import _CONCEPT_SHIFT, _ENTITY_MASK
import re
from tests import gmd_gate_tree
from devbin import dev_env, dev_rmx
import signal

# ---------------------------------------------------------------- the fixture repo

CLAUDE_MD = """---
gmd: "0.1"
id: claude
title: "Project rules"
tags: [rules]
---

# Project rules {#root}

## No silent failures {#no-silent-failures}

Anything between a memory file and the store surfaces its failure.
"""

PROFILE_MD_bug216_remedy_r1 = """---
gmd: "0.1"
id: project-profile
title: "Project profile"
tags: [profile]
---

# Project profile {#root}

## Project constraints {#constraints}

Store access routes through the daemon.
"""

AGENT_MD = """---
gmd: "0.1"
id: agent-x
title: "An agent template"
tags: [agent]
---

# An agent template {#root}

## Duty {#duty}

Program data, not knowledge.
"""

FINDING_MD = """---
gmd: "0.1"
id: finding
title: "A finding"
tags: [audit]
---

# A finding {#root}

Intro paragraph.

## The swallow {#swallow}

A bare except hides the failure.

rel: contradicts -> [[claude#no-silent-failures]]

## The profile cite {#profile-cite}

Opens the catalog directly.

rel: contradicts -> [[project-profile#constraints]]
"""


def _mini(doc_id: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\nBody.\n")


def _rel_line(text: str, needle: str) -> int:
    """1-based line number of the `rel:` line citing `needle` (the evidence row's `line`)."""
    hits = [i for i, ln in enumerate(text.splitlines(), 1)
            if ln.startswith("rel:") and needle in ln]
    assert len(hits) == 1, (needle, hits)
    return hits[0]


CLAUDE_LINE = _rel_line(FINDING_MD, "[[claude#no-silent-failures]]")
PROFILE_LINE = _rel_line(FINDING_MD, "[[project-profile#constraints]]")

# R4's config for this store (spec #r4): the CLAUDE.md line removed, `.claude` kept, the profile
# re-included. `src/refmatrix/templates` is the live file's other program-data line.
NEW_SPEC = [".claude", "!.claude/PROJECT_PROFILE.md", "src/refmatrix/templates",
            "!node_modules/n.md"]
# The config at HEAD (2026-09-04).
OLD_SPEC = [".claude", "CLAUDE.md", "src/refmatrix/templates"]

# Files whose GMD doc must reach the store under NEW_SPEC — the same set for EVERY walker (R2).
# Excluded: the agent template (spec `.claude`, hidden dir), the template dir (spec, anchored),
# node_modules (INGEST_IGNORE_DIRS — the `!node_modules/n.md` line must not beat it).
EXPECTED_NEW = {"CLAUDE.md", ".claude/PROJECT_PROFILE.md", "docs/finding.md", "docs/other.md"}
EXPECTED_OLD = {"docs/finding.md", "docs/other.md"}


def _make_proj() -> tuple[Path, Path, Path]:
    """(base, proj, store_root). `store_root` = `<proj>/.refmatrix` with an initialised store."""
    base_bug216_remedy_r1 = Path(rmx_sandbox.short_root("b216")).resolve()
    proj = base_bug216_remedy_r1 / "proj"
    files = {
        "CLAUDE.md": CLAUDE_MD,
        ".claude/PROJECT_PROFILE.md": PROFILE_MD_bug216_remedy_r1,
        ".claude/agents/x.md": AGENT_MD,
        "docs/finding.md": FINDING_MD,
        "docs/other.md": _mini("other"),
        "src/refmatrix/templates/t.md": _mini("template-t"),
        "node_modules/n.md": _mini("vendored-n"),
    }
    for rel, body in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    root = proj / ".refmatrix"
    root.mkdir()
    s = Store(root)
    try:
        s.init()
    finally:
        s.close()
    return base_bug216_remedy_r1, proj, root


def _write_spec(proj: Path, lines: list[str]) -> None:
    f = proj / ".refmatrix" / ".refmatrix_ignore"
    old = f.stat().st_mtime if f.exists() else None
    f.write_text("\n".join(lines) + "\n")
    if old is not None:  # load_ignore_spec caches by mtime
        os.utime(f, (old + 5, old + 5))


@pytest.fixture
def proj_new():
    base_bug216_remedy_r1, proj, root = _make_proj()
    _write_spec(proj, NEW_SPEC)
    yield proj, root
    shutil.rmtree(base_bug216_remedy_r1)


@pytest.fixture
def proj_old():
    base_bug216_remedy_r1, proj, root = _make_proj()
    _write_spec(proj, OLD_SPEC)
    yield proj, root
    shutil.rmtree(base_bug216_remedy_r1)


def _all_files(proj: Path) -> list[Path]:
    return sorted(p for p in proj.rglob("*.md")
                  if p.is_file() and ".refmatrix" not in p.relative_to(proj).parts)


# ---------------------------------------------------------------- reading the store back


def _open(root: Path) -> Store:
    s = Store(root)
    s.init()
    return s


def _eid(s: Store, kind: str, name: str) -> int | None:
    e = s.get_entity(kind, name)
    return None if e is None else e.id


def _ingested(s: Store, proj: Path) -> set[str]:
    """Project-relative files that own at least one entity in the store's partition."""
    rows = s._connect().execute(
        "SELECT DISTINCT path FROM entities WHERE partition_id=? AND path IS NOT NULL",
        (s._partition_id,)).fetchall()
    out: set[str] = set()
    for (p,) in rows:
        try:
            out.add(Path(p).resolve().relative_to(proj).as_posix())
        except ValueError:
            continue
    return out


def _lid(s: Store, verb: str) -> int | None:
    row = s._connect().execute("SELECT id FROM linkage_types WHERE name=?", (verb,)).fetchone()
    return None if row is None else row[0]


def _edge_rows(s: Store, verb: str, entity_id: int, concept_id: int) -> int:
    lid = _lid(s, verb)
    if lid is None:
        return 0
    return s._connect().execute(
        "SELECT count(*) FROM entity_links WHERE linkage_id=? AND entity_id=? AND concept_id=?",
        (lid, entity_id, concept_id)).fetchone()[0]


def _evidence(s: Store, verb: str, entity_id: int, concept_id: int) -> list[tuple]:
    lid = _lid(s, verb)
    if lid is None:
        return []
    return s._connect().execute(
        "SELECT file, line FROM linkage_evidence WHERE linkage_id=? AND entity_id=? "
        "AND concept_id=?", (lid, entity_id, concept_id)).fetchall()


TARGET_FILE = {"claude": "CLAUDE.md", "project-profile": ".claude/PROJECT_PROFILE.md"}


def _assert_edge_landed(s: Store, proj: Path, target: str, src: str, line: int) -> None:
    """The node exists, ONE `contradicts` edge lands on it in the store's direction, and its
    evidence row names the citing file and line."""
    tgt = _eid(s, "concept", target)
    assert tgt is not None, f"no `{target}` node in the store"
    # The NODE ENTITY of the rule doc, not merely some row with that name (lead, 2026-11-13:
    # bsd-215m1 found ~38% of resolved rel: lines landing on a path-less same-named concept).
    ent = s.get_entity_by_id(tgt)
    want = TARGET_FILE[target.split("#")[0]]
    assert ent.kind == "concept" and ent.path and \
        Path(ent.path).resolve() == (proj / want).resolve(), (
            f"`{target}` is not {want}'s node entity: kind={ent.kind} path={ent.path}")
    src_id = _eid(s, "concept", src)
    assert src_id is not None, f"no `{src}` node (the citing section) in the store"
    lid = _lid(s, "contradicts")
    assert lid is not None, "no `contradicts` linkage type at all"
    into = s._connect().execute(
        "SELECT concept_id FROM entity_links WHERE linkage_id=? AND entity_id=?",
        (lid, tgt)).fetchall()
    assert [r[0] for r in into] == [src_id], (
        f"`{target}` must carry exactly one contradicts edge, from `{src}`; got {into}")
    assert _edge_rows(s, "contradicts", src_id, tgt) == 0, (
        "edge stored source->target: entity_id must be the TARGET, concept_id the SOURCE")
    ev = _evidence(s, "contradicts", tgt, src_id)
    finding = str(proj / "docs" / "finding.md")
    assert [(Path(f).resolve().as_posix(), ln) for f, ln in ev] == \
        [(Path(finding).resolve().as_posix(), line)], f"evidence rows: {ev}"


def _assert_no_node(s: Store, target: str, src: str) -> None:
    assert _eid(s, "concept", target) is None, f"`{target}` node exists under the old config"
    src_id = _eid(s, "concept", src)
    assert src_id is not None, f"the citing section `{src}` was not ingested at all"
    lid = _lid(s, "contradicts")
    if lid is not None:
        out = s._connect().execute(
            "SELECT count(*) FROM entity_links WHERE linkage_id=? AND concept_id=?",
            (lid, src_id)).fetchone()[0]
        ev = s._connect().execute(
            "SELECT count(*) FROM linkage_evidence WHERE linkage_id=? AND concept_id=?",
            (lid, src_id)).fetchone()[0]
        assert (out, ev) == (0, 0), f"`{src}` has a contradicts edge/evidence with no target"


def _assert_rest_of_dot_claude_stays_out(s: Store, proj: Path) -> None:
    """The re-include lets ONE file in; the rest of `.claude/` (agent templates) stays out
    (spec #why-consistent). At HEAD ingest-gmd's walk takes it, as it takes every `*.md`."""
    assert _eid(s, "concept", "agent-x#duty") is None, "the agent template reached the store"
    assert ".claude/agents/x.md" not in _ingested(s, proj)


# ---------------------------------------------------------------- the routes


def _route_sync(proj: Path, root: Path) -> dict:
    from refmatrix.sync import sync_files
    s = _open(root)
    try:
        rep = sync_files(s, [str(p) for p in _all_files(proj)], project_root=proj)
    finally:
        s.close()
    assert not rep.get("memory_ownership_errors"), rep
    return {"report": rep}


class _FakeObserver:
    """`watchdog.observers.Observer` stand-in (external library). Records each scheduled
    handler so the test delivers events itself; start/stop/join are no-ops."""
    instances: list["_FakeObserver"] = []

    def __init__(self, *a, **k):
        self.handlers: list[tuple[object, str]] = []
        _FakeObserver.instances.append(self)

    def schedule(self, handler, path, recursive=False):
        self.handlers.append((handler, path))

    def start(self):
        pass

    def stop(self):
        pass

    def join(self, timeout=None):
        pass


def _route_watcher(proj: Path, root: Path, monkeypatch) -> dict:
    import watchdog.observers as wo
    from watchdog.events import FileModifiedEvent

    from refmatrix.daemon import Daemon
    _FakeObserver.instances = []
    monkeypatch.setattr(wo, "Observer", _FakeObserver)
    d = Daemon(root, watch_root=proj, watch_debounce_ms=50)
    d.store = _open(root)
    try:
        d._start_watcher()
        assert len(_FakeObserver.instances) == 1, "watcher did not build one observer"
        (handler, path), = _FakeObserver.instances[0].handlers
        assert Path(path).resolve() == proj
        for p in _all_files(proj):
            handler.on_modified(FileModifiedEvent(str(p)))
        # Stopping the runner runs `debouncer.stop()`, which flushes what is pending through
        # the REAL `_flush` -> `sync_files` on this thread before `join` returns.
        d._watch_stop.set()
        d._watch_thread.join(timeout=30)
        assert not d._watch_thread.is_alive(), "watcher thread did not stop"
        assert d.sync_errors() == [], f"the watcher flush failed: {d.sync_errors()}"
    finally:
        d.store.close()
    return {}


def _route_op_ingest_gmd(proj: Path, root: Path) -> dict:
    from refmatrix.daemon import Daemon, _op_ingest_gmd
    d = Daemon(root)
    d.store = _open(root)
    try:
        res = _op_ingest_gmd(d, {"targets": [str(proj)]})
    finally:
        d.store.close()
    return res


def _route_cli_ingest_gmd(proj: Path, root: Path, monkeypatch) -> dict:
    from click.testing import CliRunner

    from refmatrix import cli as cli_mod
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", str(proj)], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    return {"report": r.output}


def _route_ingest_path(proj: Path, root: Path) -> dict:
    from refmatrix.ingest import ingest_path
    s = _open(root)
    try:
        n = ingest_path(s, proj)
    finally:
        s.close()
    return {"n": n}


ROUTES = ["sync", "watcher", "op-ingest-gmd", "cli-ingest-gmd", "ingest-path"]


def _run(route: str, proj: Path, root: Path, monkeypatch) -> dict:
    if route == "sync":
        return _route_sync(proj, root)
    if route == "watcher":
        return _route_watcher(proj, root, monkeypatch)
    if route == "op-ingest-gmd":
        return _route_op_ingest_gmd(proj, root)
    if route == "cli-ingest-gmd":
        return _route_cli_ingest_gmd(proj, root, monkeypatch)
    if route == "ingest-path":
        return _route_ingest_path(proj, root)
    raise AssertionError(route)


# ---------------------------------------------------------------- AC-2


AC2_ROUTES = ["sync", "watcher", "op-ingest-gmd", "cli-ingest-gmd"]


@pytest.mark.parametrize("route", AC2_ROUTES)
def test_ac2_reinclude_config_lands_the_claude_node_and_its_edge(route, proj_new, monkeypatch):
    proj, root = proj_new
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        _assert_edge_landed(s, proj, "claude#no-silent-failures", "finding#swallow", CLAUDE_LINE)
        _assert_rest_of_dot_claude_stays_out(s, proj)
    finally:
        s.close()


@pytest.mark.parametrize("route", AC2_ROUTES)
def test_ac2_reinclude_config_lands_the_profile_node_and_its_edge(route, proj_new, monkeypatch):
    """The profile sits under a hidden dir: only the re-include's hidden-dir override lets it
    in, on every route (R1 + R2)."""
    proj, root = proj_new
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        _assert_edge_landed(s, proj, "project-profile#constraints", "finding#profile-cite",
                            PROFILE_LINE)
        _assert_rest_of_dot_claude_stays_out(s, proj)
    finally:
        s.close()


@pytest.mark.parametrize("route", AC2_ROUTES)
def test_ac2_old_config_has_no_rule_doc_nodes(route, proj_old, monkeypatch):
    """With the 2026-09-04 config neither rule doc reaches the store on ANY route, and the
    citing lines land nothing. (At HEAD ingest-gmd's walk honours no ignore spec at all.)"""
    proj, root = proj_old
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        _assert_no_node(s, "claude#no-silent-failures", "finding#swallow")
        _assert_no_node(s, "project-profile#constraints", "finding#profile-cite")
    finally:
        s.close()


@pytest.mark.parametrize("route", ["op-ingest-gmd", "cli-ingest-gmd"])
def test_ac2_old_config_counts_both_lines_unresolved(route, proj_old, monkeypatch):
    """ingest-gmd's report names unresolved refs (`IngestStats.report`), so the AC's 'the line
    counted unresolved' is observable there. (The sync route discards the GMD stats; see the
    RED summary.)"""
    proj, root = proj_old
    res = _run(route, proj, root, monkeypatch)
    rep = str(res.get("report"))
    assert "claude#no-silent-failures" in rep, rep
    assert "project-profile#constraints" in rep, rep
    if route == "op-ingest-gmd":
        assert res["unresolved"] >= 2, res


# ---------------------------------------------------------------- R2: one predicate, every walker


@pytest.mark.parametrize("route", ROUTES)
def test_r2_every_walker_ingests_the_same_files_under_the_new_config(route, proj_new,
                                                                     monkeypatch):
    """One fixture tree, one spec, the SAME included set on every walk. The tree has a spec
    re-include under a hidden dir (the profile), a hidden-dir file the spec also ignores (the
    agent template), an anchored spec exclusion (templates) and a re-include that must lose to
    INGEST_IGNORE_DIRS (`!node_modules/n.md`)."""
    proj, root = proj_new
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        got = _ingested(s, proj)
    finally:
        s.close()
    assert got == EXPECTED_NEW, (
        f"{route}: missing {sorted(EXPECTED_NEW - got)}, extra {sorted(got - EXPECTED_NEW)}")


@pytest.mark.parametrize("route", ROUTES)
def test_r2_every_walker_ingests_the_same_files_under_the_old_config(route, proj_old,
                                                                     monkeypatch):
    proj, root = proj_old
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        got = _ingested(s, proj)
    finally:
        s.close()
    assert got == EXPECTED_OLD, (
        f"{route}: missing {sorted(EXPECTED_OLD - got)}, extra {sorted(got - EXPECTED_OLD)}")


def test_r2_watch_is_relevant_agrees_with_should_ignore(proj_new):
    """The `rmx watch` (watch.py) handler's filter, file by file, against the one predicate."""
    from refmatrix.ingest import should_ignore
    from refmatrix.watch import is_relevant
    proj, _root = proj_new
    diff = [p.relative_to(proj).as_posix() for p in _all_files(proj)
            if is_relevant(p, proj) == should_ignore(p, proj)]
    assert diff == [], f"is_relevant disagrees with should_ignore on {diff}"
    assert is_relevant(proj / ".claude" / "PROJECT_PROFILE.md", proj) is True


# ---------------------------------------------------------------- AC-3


def _sync(proj: Path, root: Path, rels: list[str]) -> dict:
    from refmatrix.sync import sync_files
    s = _open(root)
    try:
        return sync_files(s, [str(proj / r) for r in rels], project_root=proj)
    finally:
        s.close()


def _bump(p: Path) -> None:
    t = time.time() + 10
    os.utime(p, (t, t))


def test_ac3_a_path_that_becomes_reincluded_is_picked_up_by_the_next_sync():
    """Ingest with the profile excluded, then add `!.claude/PROJECT_PROFILE.md`: the next sync
    that names the profile ingests it. Its citing doc re-syncs (touched) and the edge lands."""
    base_bug216_remedy_r1, proj, root = _make_proj()
    try:
        _write_spec(proj, [".claude"])
        _sync(proj, root, [p.relative_to(proj).as_posix() for p in _all_files(proj)])
        s = _open(root)
        try:
            assert _eid(s, "concept", "project-profile#constraints") is None, "precondition"
        finally:
            s.close()
        _write_spec(proj, [".claude", "!.claude/PROJECT_PROFILE.md"])
        rep = _sync(proj, root, [".claude/PROJECT_PROFILE.md"])
        s = _open(root)
        try:
            assert _eid(s, "concept", "project-profile#constraints") is not None, (
                f"re-included profile not picked up by the next sync: {rep}")
        finally:
            s.close()
        _bump(proj / "docs" / "finding.md")
        _sync(proj, root, ["docs/finding.md"])
        s = _open(root)
        try:
            _assert_edge_landed(s, proj, "project-profile#constraints", "finding#profile-cite",
                                PROFILE_LINE)
            assert ".claude/agents/x.md" not in _ingested(s, proj)
        finally:
            s.close()
    finally:
        shutil.rmtree(base_bug216_remedy_r1)


def test_ac3_a_path_that_becomes_ignored_is_purged_by_the_next_sync():
    """Existing behaviour, re-asserted over a re-included file: drop the re-include and the next
    sync naming the profile purges its doc and nodes, and the edge into it goes with them."""
    base_bug216_remedy_r1, proj, root = _make_proj()
    try:
        _write_spec(proj, NEW_SPEC)
        _sync(proj, root, [p.relative_to(proj).as_posix() for p in _all_files(proj)])
        s = _open(root)
        try:
            _assert_edge_landed(s, proj, "project-profile#constraints", "finding#profile-cite",
                                PROFILE_LINE)
        finally:
            s.close()
        _write_spec(proj, [".claude"])
        rep = _sync(proj, root, [".claude/PROJECT_PROFILE.md"])
        assert rep["purged"] >= 1, rep
        s = _open(root)
        try:
            assert _eid(s, "concept", "project-profile#constraints") is None
            assert ".claude/PROJECT_PROFILE.md" not in _ingested(s, proj)
            src_id = _eid(s, "concept", "finding#profile-cite")
            lid = _lid(s, "contradicts")
            left = s._connect().execute(
                "SELECT count(*) FROM entity_links WHERE linkage_id=? AND concept_id=?",
                (lid, src_id)).fetchone()[0]
            assert left == 0, "an edge into the purged node survived"
        finally:
            s.close()
    finally:
        shutil.rmtree(base_bug216_remedy_r1)


def test_ac3_purge_of_a_path_that_becomes_ignored_is_unchanged_for_a_plain_path():
    """The purge half of AC-3 on a path no re-include is involved in (CLAUDE.md is not under a
    hidden dir): ingested under the R4 config, then the old `CLAUDE.md` line comes back and the
    next sync naming it purges it. Existing behaviour — green at HEAD; it pins that R1 did not
    break the purge branch of `_sync_one`."""
    base_bug216_remedy_r1, proj, root = _make_proj()
    try:
        _write_spec(proj, NEW_SPEC)
        _sync(proj, root, [p.relative_to(proj).as_posix() for p in _all_files(proj)])
        s = _open(root)
        try:
            assert _eid(s, "concept", "claude#no-silent-failures") is not None, "precondition"
        finally:
            s.close()
        _write_spec(proj, OLD_SPEC)
        rep = _sync(proj, root, ["CLAUDE.md"])
        assert rep["purged"] >= 1, rep
        s = _open(root)
        try:
            assert _eid(s, "concept", "claude#no-silent-failures") is None
            assert "CLAUDE.md" not in _ingested(s, proj)
        finally:
            s.close()
    finally:
        shutil.rmtree(base_bug216_remedy_r1)


# ---------------------------------------------------------------- guard: the memory walk


def test_the_memory_walk_is_not_put_through_should_ignore():
    """`ingest-gmd --as-memory` walks a memdir that lives under `~/.claude/projects/…` — a hidden
    dir on every machine. R2 routes the DOC walk through `should_ignore`; the memory walk
    (`memory_layout.iter_memory_files`, ADR-0005 #one-walk) must not be, or every memory is
    dropped. Green at HEAD; a guard for the implementation."""
    from refmatrix.ingest_gmd import collect_gmd_files
    base_bug216_remedy_r1 = Path(rmx_sandbox.short_root("b216m")).resolve()
    try:
        mem = base_bug216_remedy_r1 / ".claude" / "projects" / "p" / "memory"
        mem.mkdir(parents=True)
        (mem / "feedback_x.md").write_text(_mini("feedback_x"))
        files = collect_gmd_files([mem], as_memory=True, skipped=[])
        assert [p.name for p in files] == ["feedback_x.md"], files
    finally:
        shutil.rmtree(base_bug216_remedy_r1)


# ---- folded from test_bug216_binding.py: bug-216 rev 2/3 — AC-7 (R6), AC-8 rev 3 (R7 `denotes`) and AC-10 (R9). 

# The one-time derive op of R7(a), looked up in the daemon's op registry. The spec names it
# only as "a one-time derive op, run through the daemon (`_op_*`)"; this is the name these
# tests assume (after `coref_link` / `memory_link` / `subject_link`).
DENOTES_OP = "denotes_link"


def _gmd(doc_id: str, body: str = "Body.\n") -> str:
    # The title is NOT the id: the ingester mints title-term concepts, so a title equal to a
    # hyphenated id would itself create the same-named concept and hide which producer did.
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n---\n\n'
            f"# Fixture document {{#root}}\n\n{body}")


B_MD = _gmd("b-doc", "Target body.\n\n## Sec {#sec}\n\nSection text.\n")
# The production producer of the same-named concept: a plain mention.
M_MD = _gmd("mention-doc", "See [[b-doc]] for context.\n")
A_MD = _gmd("a", "Intro.\n\n## Cite {#cite}\n\nCitation section.\n\n"
                 "rel: derives-from -> [[b-doc]]\n"
                 "rel: depends-on -> [[b-doc#sec]]\n")


@pytest.fixture
def env():
    base_bug216_remedy_r1 = Path(rmx_sandbox.short_root("b216b")).resolve()
    proj = base_bug216_remedy_r1 / "proj"
    (proj / "docs").mkdir(parents=True)
    root = proj / ".refmatrix"
    root.mkdir()
    s = Store(root)
    s.init()
    s.close()
    yield proj, root
    shutil.rmtree(base_bug216_remedy_r1)


def _write(proj: Path, rel: str, body: str) -> Path:
    p = proj / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)
    return p


def _ingest(root: Path, paths: list[Path], **kw):
    s = Store(root)
    s.init()
    try:
        return ingest_gmd_paths(s, paths, **kw)
    finally:
        s.close()


def _lid_bug216_binding(s: Store, verb: str) -> int | None:
    r = s._connect().execute("SELECT id FROM linkage_types WHERE name=?", (verb,)).fetchone()
    return None if r is None else r[0]


def _targets(s: Store, verb: str, src_id: int) -> list[tuple[str, str, str | None]]:
    """(kind, name, path) of every entity `src_id` reaches by `verb`, store direction."""
    lid = _lid_bug216_binding(s, verb)
    if lid is None:
        return []
    rows = s._connect().execute(
        "SELECT e.kind, e.name, e.path FROM entity_links el JOIN entities e ON e.id=el.entity_id "
        "WHERE el.linkage_id=? AND el.concept_id=? ORDER BY e.kind, e.name",
        (lid, src_id)).fetchall()
    return [(k, n, (str(Path(p).resolve()) if p else None)) for k, n, p in rows]


def _link(s: Store, verb: str, concept_id: int, entity_id: int) -> None:
    """`store.link` for a verb the fixture writes by hand (registered first, as the GMD
    ingester's `_ensure_linkage` does)."""
    try:
        s.get_linkage_id(verb)
    except KeyError:
        s.add_linkage_type(verb, directed=True, description=f"bug-216 fixture '{verb}'")
    s.link(verb, concept_id, entity_id)


def _src(s: Store, name: str) -> int:
    e = s.get_entity("concept", name)
    assert e is not None, f"no `{name}` node"
    return e.id


def _assert_binds_doc(root: Path, b: Path, *, src: str = "a#cite") -> None:
    s = _open(root)
    try:
        got = _targets(s, "derives-from", _src(s, src))
    finally:
        s.close()
    assert got == [("doc", "b-doc", str(b.resolve()))], (
        f"bare [[b-doc]] must bind B's doc entity, never a path-less concept; got {got}")


def _assert_concept_exists(root: Path, name: str = "b-doc") -> None:
    s = _open(root)
    try:
        e = s.get_entity("concept", name)
    finally:
        s.close()
    assert e is not None and not e.path, (
        f"precondition: the production mention must mint a path-less `{name}` concept")


# ---------------------------------------------------------------- AC-7 (R6)


def test_ac7_target_ingested_earlier_concept_minted_after_binds_the_doc(env):
    """B ingested; then a plain mention mints the `b-doc` concept; then A. HEAD binds the
    concept: it was created after the doc, and the lookup is concept-first."""
    proj, root = env
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [b])
    s = _open(root)
    try:
        assert s.get_entity("concept", "b-doc") is None, (
            "precondition: ingesting B alone mints no `b-doc` concept (the mention must)")
    finally:
        s.close()
    _ingest(root, [_write(proj, "docs/m.md", M_MD)])
    _assert_concept_exists(root)
    _ingest(root, [_write(proj, "docs/a.md", A_MD)])
    _assert_binds_doc(root, b)


def test_ac7_citing_doc_ingested_first_then_resynced_binds_the_doc(env):
    """A first (its link is unresolved), then B, then the mention; A is edited and re-synced
    file by file — the watcher's per-file `sync_files` route."""
    from refmatrix.sync import sync_files
    proj, root = env
    a = _write(proj, "docs/a.md", A_MD)
    b = _write(proj, "docs/b.md", B_MD)
    m = _write(proj, "docs/m.md", M_MD)
    for p in (a, b, m):
        s = _open(root)
        try:
            sync_files(s, [str(p)], project_root=proj)
        finally:
            s.close()
    _assert_concept_exists(root)
    a.write_text(A_MD + "\nEdited.\n")
    t = os.stat(a).st_mtime + 10
    os.utime(a, (t, t))
    s = _open(root)
    try:
        sync_files(s, [str(a)], project_root=proj)
    finally:
        s.close()
    _assert_binds_doc(root, b)


def test_ac7_guard_one_batch_with_an_unchanged_target_binds_the_doc(env):
    """GUARD (green at HEAD): one batch [A, B] where B is UNCHANGED since an earlier ingest and
    the concept already exists (the whole-tree re-ingest shape). Pass 1 still registers B's
    doc id in the batch dict on the resume skip, so A binds the doc. Must keep passing."""
    proj, root = env
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [b, _write(proj, "docs/m.md", M_MD)])
    _assert_concept_exists(root)
    _ingest(root, [_write(proj, "docs/a.md", A_MD), b])
    _assert_binds_doc(root, b)


@pytest.mark.parametrize("order", ["a-b-m", "m-a-b", "b-m-a"])
def test_ac7_guard_fresh_one_batch_binds_the_doc(env, order):
    """GUARD (green at HEAD): every file new in one batch — pass 1 puts `b-doc -> doc` in the
    batch dict before any link resolves. Must keep passing."""
    proj, root = env
    files = {"a": _write(proj, "docs/a.md", A_MD), "b": _write(proj, "docs/b.md", B_MD),
             "m": _write(proj, "docs/m.md", M_MD)}
    _ingest(root, [files[k] for k in order.split("-")])
    _assert_binds_doc(root, files["b"])


def test_ac7_two_citing_docs_in_one_batch_both_bind_the_doc(env):
    """The batch dict must not hand a later citation a concept id under the bare name: B and
    the concept pre-exist, then ONE batch holds two citing docs (each also carrying the plain
    mention that calls `add_concept`). Kills 'let the batch dict cache the concept'."""
    proj, root = env
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [b, _write(proj, "docs/m.md", M_MD)])
    a1 = _write(proj, "docs/a1.md", A_MD.replace("id: a\n", "id: a1\n").replace(
        "Intro.", "Intro, see [[b-doc]]."))
    a2 = _write(proj, "docs/a2.md", A_MD.replace("id: a\n", "id: a2\n"))
    _ingest(root, [a1, a2])
    _assert_binds_doc(root, b, src="a1#cite")
    _assert_binds_doc(root, b, src="a2#cite")


def test_ac7_guard_anchored_target_binds_the_section_node(env):
    """GUARD: `[[b-doc#sec]]` keeps concept-first — it is B's `sec` node (kind concept, with
    B's path), in the order where the bare link misbinds at HEAD."""
    proj, root = env
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [b])
    _ingest(root, [_write(proj, "docs/m.md", M_MD)])
    _ingest(root, [_write(proj, "docs/a.md", A_MD)])
    s = _open(root)
    try:
        got = _targets(s, "depends-on", _src(s, "a#cite"))
    finally:
        s.close()
    assert got == [("concept", "b-doc#sec", str(b.resolve()))], got


def test_ac7_memory_target_binds_the_memory(env):
    """A memory (`--as-memory`, kind `memory`) cited by bare id binds the memory row, not the
    concept a plain mention of it minted."""
    proj, root = env
    mem = _write(proj, "mem/b-mem.md", _gmd("b-mem", "A memory.\n"))
    _ingest(root, [mem], as_memory=True)
    _ingest(root, [_write(proj, "docs/m.md", _gmd("mention-doc", "See [[b-mem]].\n"))])
    _assert_concept_exists(root, "b-mem")
    _ingest(root, [_write(proj, "docs/a.md", _gmd(
        "a", "Intro.\n\n## Cite {#cite}\n\nText.\n\nrel: derives-from -> [[b-mem]]\n"))])
    s = _open(root)
    try:
        got = _targets(s, "derives-from", _src(s, "a#cite"))
    finally:
        s.close()
    assert [(k, n) for k, n, _p in got] == [("memory", "b-mem")], got


# ---------------------------------------------------------------- AC-8 rev 3 (R7 denotes)


def _misbound_store(proj: Path, root: Path) -> dict:
    """The state HEAD wrote, built explicitly (the fixed ingester no longer produces it): A and B
    ingested, a `b-doc` concept minted by `add_concept` (with its `b_doc` / `b doc` variants and
    `same_as`), and A's `derives-from` row + evidence pointing at that path-less concept."""
    a = _write(proj, "docs/a.md", _gmd("a", "Intro.\n\n## Cite {#cite}\n\nText.\n"))
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [a, b])
    s = _open(root)
    try:
        cid = s.add_concept("b-doc")
        names = {"b-doc", "b_doc", "b doc"}
        ids = {}
        for n in names:
            e = s.get_entity("concept", n)
            assert e is not None, f"add_concept did not mint the `{n}` variant"
            ids[n] = e.id
        exact = ids["b-doc"]
        src = _src(s, "a#cite")
        _link(s, "derives-from", src, exact)
        s.add_evidence("derives-from", src, exact, file=str(a), line=12,
                       detail="rel: derives-from -> b-doc")
        doc = s.get_entity("doc", "b-doc")
        assert doc is not None
        return {"a": a, "b": b, "concepts": ids, "exact": exact, "canonical": cid,
                "src": src, "doc": doc.id}
    finally:
        s.close()


def _denotes_rows(s: Store, concept_ids) -> set[tuple[int, int]]:
    lid = _lid_bug216_binding(s, "denotes")
    if lid is None:
        return set()
    ph = ",".join("?" * len(concept_ids))
    return {(int(c), int(e)) for c, e in s._connect().execute(
        f"SELECT concept_id, entity_id FROM entity_links WHERE linkage_id=? "
        f"AND concept_id IN ({ph})", (lid, *concept_ids)).fetchall()}


def _run_op(root: Path) -> dict:
    from refmatrix import daemon as dm
    op = dm.OPS.get(DENOTES_OP) if isinstance(getattr(dm, "OPS", None), dict) else None
    assert op is not None, f"no `{DENOTES_OP}` op in the daemon's OPS registry (spec #r7-denotes)"
    d = dm.Daemon(root)
    d.store = _open(root)
    try:
        res = op(d, {})
    finally:
        d.store.close()
    return res


def test_ac8_derive_op_links_the_misbound_concept_and_its_variants_to_the_doc(env):
    proj, root = env
    st = _misbound_store(proj, root)
    cids = list(st["concepts"].values())
    s = _open(root)
    try:
        before = _denotes_rows(s, cids)
        evid_before = s._connect().execute(
            "SELECT count(*) FROM linkage_evidence").fetchone()[0]
    finally:
        s.close()
    res = _run_op(root)
    s = _open(root)
    try:
        after = _denotes_rows(s, cids)
        # every variant of the concept denotes B's doc — "skip the variants" mutation
        assert after == {(c, st["doc"]) for c in cids}, after
        # not via same_as — "link via same_as" mutation
        sa = _lid_bug216_binding(s, "same_as")
        stray = s._connect().execute(
            f"SELECT count(*) FROM entity_links WHERE linkage_id=? AND entity_id=? "
            f"AND concept_id IN ({','.join('?' * len(cids))})",
            (sa, st["doc"], *cids)).fetchone()[0]
        assert stray == 0, "the concept was linked to the doc by same_as"
        # the original misbound row and its evidence are untouched
        assert _targets(s, "derives-from", st["src"]) == [("concept", "b-doc", None)]
        assert s._connect().execute(
            "SELECT count(*) FROM linkage_evidence").fetchone()[0] == evid_before
    finally:
        s.close()
    added = len(after - before)
    assert isinstance(res, dict) and res.get("added") == added, (
        f"the op must count what it added (spec: counted and printed); got {res}")


def test_ac8_a_second_run_adds_nothing(env):
    proj, root = env
    st = _misbound_store(proj, root)
    _run_op(root)
    s = _open(root)
    try:
        n1 = s._connect().execute("SELECT count(*) FROM entity_links").fetchone()[0]
    finally:
        s.close()
    res = _run_op(root)
    s = _open(root)
    try:
        n2 = s._connect().execute("SELECT count(*) FROM entity_links").fetchone()[0]
        assert _denotes_rows(s, list(st["concepts"].values())), "first run linked nothing"
    finally:
        s.close()
    assert n2 == n1 and res.get("added") == 0, (n1, n2, res)


def test_ac8_ingest_links_a_preexisting_concept_and_purge_removes_it(env):
    """R7(b): the concept exists first; ingesting the doc with that id links every concept
    named after it (variants too); purging the doc removes the links."""
    proj, root = env
    s = _open(root)
    try:
        s.add_concept("b-doc")
        cids = [s.get_entity("concept", n).id for n in ("b-doc", "b_doc", "b doc")]
    finally:
        s.close()
    b = _write(proj, "docs/b.md", B_MD)
    _ingest(root, [b])
    s = _open(root)
    try:
        doc = s.get_entity("doc", "b-doc").id
        assert _denotes_rows(s, cids) == {(c, doc) for c in cids}, _denotes_rows(s, cids)
        s.purge_path(str(b))
        assert s.get_entity("doc", "b-doc") is None, "precondition: the purge removed the doc"
        assert _denotes_rows(s, cids) == set(), "purging the doc left its denotes links"
    finally:
        s.close()


# ---------------------------------------------------------------- AC-10 (R9)

WALK_TERM = "xylophonist"


def _walk_store(proj: Path, root: Path) -> dict:
    """A's ONLY route to B: A's root node -derives-from-> path-less `b-doc` concept -denotes->
    B's doc. Both edges are written explicitly so the case does not depend on R6/R7's writers.
    The rel sits on A's root node, where the walk's lexical seed (the term) is."""
    a = _write(proj, "docs/a.md", _gmd("a", f"The {WALK_TERM} plays alone.\n"))
    b = _write(proj, "docs/b.md", _gmd("b-doc", "Unrelated target body.\n"))
    _ingest(root, [a, b])
    s = _open(root)
    try:
        c = s.upsert_entity(kind="concept", name="b-doc")
        a_root = _src(s, "a#root")
        a_doc = s.get_entity("doc", "a").id
        b_doc = s.get_entity("doc", "b-doc").id
        for src in (a_root, a_doc):          # the root-mirror ingest writes both
            _link(s, "derives-from", src, c)
        _link(s, "denotes", c, b_doc)
        return {"a_root": a_root, "a_doc": a_doc, "b_doc": b_doc, "c": c}
    finally:
        s.close()


def test_ac10_expansion_walk_reaches_b_at_one_hop(env, monkeypatch):
    proj, root = env
    st = _walk_store(proj, root)
    monkeypatch.setenv("RMX_EXPAND_HOPS", "1")
    s = _open(root)
    try:
        base_bug216_remedy_r1 = {e for e, _ in s.content_rank([WALK_TERM], limit=200)}
        assert st["c"] in base_bug216_remedy_r1 or st["a_root"] in base_bug216_remedy_r1 or st["a_doc"] in base_bug216_remedy_r1, base_bug216_remedy_r1
        assert st["b_doc"] in base_bug216_remedy_r1, (
            "hops=1 from A must reach B through the path-less concept: `denotes` is a "
            "zero-cost hop")
        monkeypatch.setenv("RMX_EXPAND_HOPS", "0")
        lexical = {e for e, _ in s.content_rank([WALK_TERM], limit=200)}
        assert st["b_doc"] not in lexical, "precondition: B is not a lexical hit"
    finally:
        s.close()


def test_ac10_neighbors_of_a_lists_b(env):
    from refmatrix.graphread import neighbors_payload
    proj, root = env
    st = _walk_store(proj, root)
    s = _open(root)
    try:
        out = neighbors_payload(s, "a#root", depth=1)
    finally:
        s.close()
    ids = {e["id"] for e in out["entities"]}
    assert st["b_doc"] in ids, out


def test_ac10_pagerank_folds_the_in_edge_onto_b(env):
    from refmatrix.pagerank import build_adjacency
    proj, root = env
    st = _walk_store(proj, root)
    s = _open(root)
    try:
        adj = build_adjacency(s)
    finally:
        s.close()
    assert adj.get(st["a_root"], {}).get(st["b_doc"], 0) > 0, (
        "PageRank must fold the concept's typed in-edge onto its `denotes` target: no A-B edge "
        f"in {adj.get(st['a_root'])}")


# ---- folded from test_bug216_hidden_no_pollution.py: bug-216 R2 under the user's condition — hidden-dir files never pollute the graph, and the 

SENTINEL = "quodlibetzanzibar"     # a body term only the dot-dir files carry
DOT_IDS = ("rollback_aside_q7", "hidden_aside_q7")
MEM_PARTITION = "memory-proj"


def _gmd_bug216_hidden_no_pollution(doc_id: str, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n'
            f"metadata:\n  type: feedback\n---\n\n# Fixture document {{#root}}\n\n{body}\n\n"
            f"## Part {{#part}}\n\nMore text.\n")


# Two layouts, because each has a different rule doing the excluding:
#   dot-claude  the memdir sits under `<proj>/.claude/projects/x/memory` (the real shape) and the
#               ignore file lists `.claude` — the spec line ALSO covers the dot-dir files, so this
#               layout alone cannot tell whether the hidden-dir rule is doing anything;
#   visible     the memdir sits under `<proj>/notes/memory`, no spec line covers it, and ONLY the
#               built-in hidden-dir rule keeps `.organise-rollback-1/` and `.hidden/` out.
LAYOUTS = ("dot-claude", "visible")


def _make(layout: str = "dot-claude") -> dict:
    base_bug216_remedy_r1 = Path(rmx_sandbox.short_root("b216h")).resolve()
    proj = base_bug216_remedy_r1 / "proj"
    mem = (proj / ".claude" / "projects" / "x" / "memory" if layout == "dot-claude"
           else proj / "notes" / "memory")
    files = {
        proj / ".claude" / "PROJECT_PROFILE.md": _gmd_bug216_hidden_no_pollution("project-profile", "Project facts."),
        proj / ".claude" / "agents" / "x.md": _gmd_bug216_hidden_no_pollution("agent-x", "An agent template."),
        proj / "docs" / "d.md": _gmd_bug216_hidden_no_pollution("d", "A real doc."),
        mem / "keep_top.md": _gmd_bug216_hidden_no_pollution("keep_top", "A top-level memory."),
        mem / "feedback" / "keep_nested.md": _gmd_bug216_hidden_no_pollution("keep_nested", "A memory in a type folder."),
        mem / ".organise-rollback-1" / "x.md": _gmd_bug216_hidden_no_pollution(DOT_IDS[0], f"An aside {SENTINEL}."),
        mem / ".hidden" / "y.md": _gmd_bug216_hidden_no_pollution(DOT_IDS[1], f"A dot-dir file {SENTINEL}."),
    }
    for p, body in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    root = proj / ".refmatrix"
    root.mkdir()
    (root / ".refmatrix_ignore").write_text(".claude\n!.claude/PROJECT_PROFILE.md\n")
    s = Store(root)
    s.init()
    s.close()
    return {"base": base_bug216_remedy_r1, "proj": proj, "root": root, "mem": mem,
            "dot_dirs": [mem / ".organise-rollback-1", mem / ".hidden"],
            "profile": proj / ".claude" / "PROJECT_PROFILE.md",
            "agent": proj / ".claude" / "agents" / "x.md"}


@pytest.fixture(params=LAYOUTS)
def env_bug216_hidden_no_pollution(request):
    e = _make(request.param)
    yield e
    shutil.rmtree(e["base"])


@pytest.fixture
def dot_claude_env():
    e = _make("dot-claude")
    yield e
    shutil.rmtree(e["base"])


# ---------------------------------------------------------------- routes


def _daemon(root: Path):
    from refmatrix.daemon import Daemon
    d = Daemon(root)
    d.store = _open(root)
    return d


def r_doc_walk_op(e, mp):
    """The DOC walk on the memdir (no as_memory) — the route bug-220 is about."""
    from refmatrix.daemon import _op_ingest_gmd
    d = _daemon(e["root"])
    try:
        return _op_ingest_gmd(d, {"targets": [str(e["mem"])]})
    finally:
        d.store.close()


def r_doc_walk_cli(e, mp):
    return _cli(e, mp, ["ingest-gmd", str(e["mem"])])


def r_bridge_op(e, mp):
    from refmatrix.daemon import _op_ingest_gmd
    d = _daemon(e["root"])
    try:
        return _op_ingest_gmd(d, {"targets": [str(e["mem"])], "as_memory": True,
                                  "partition": MEM_PARTITION})
    finally:
        d.store.close()


def r_bridge_cli(e, mp):
    return _cli(e, mp, ["ingest-gmd", "--as-memory", str(e["mem"])])


def r_prestage_op(e, mp):
    from refmatrix.daemon import _op_prestage_hashes
    r_bridge_op(e, mp)
    d = _daemon(e["root"])
    try:
        return _op_prestage_hashes(d, {"targets": [str(e["mem"])], "as_memory": True,
                                       "partition": MEM_PARTITION})
    finally:
        d.store.close()


def r_project_sync(e, mp):
    return _run("sync", e["proj"], e["root"], mp)


def r_project_watcher(e, mp):
    return _run("watcher", e["proj"], e["root"], mp)


def r_project_ingest_gmd(e, mp):
    return _run("op-ingest-gmd", e["proj"], e["root"], mp)


def r_project_ingest_path(e, mp):
    return _run("ingest-path", e["proj"], e["root"], mp)


def _cli(e, mp, argv):
    from click.testing import CliRunner

    from refmatrix import cli as cli_mod
    mp.setenv("REFMATRIX_ROOT", str(e["root"]))
    mp.delenv("RMX_PARTITION", raising=False)
    r = CliRunner().invoke(cli_mod.main, argv, catch_exceptions=False)
    assert r.exit_code == 0, r.output
    return {"report": r.output}


ROUTES_bug216_hidden_no_pollution = {
    "doc-walk-op": r_doc_walk_op, "doc-walk-cli": r_doc_walk_cli,
    "bridge-op": r_bridge_op, "bridge-cli": r_bridge_cli, "prestage-op": r_prestage_op,
    "project-sync": r_project_sync, "project-watcher": r_project_watcher,
    "project-ingest-gmd": r_project_ingest_gmd, "project-ingest-path": r_project_ingest_path,
}


# ---------------------------------------------------------------- (a) no pollution


def _pollution(e) -> dict:
    s = _open(e["root"])
    try:
        con = s._connect()
        prefixes = [str(d) + "/" for d in e["dot_dirs"]]
        ents = [r for r in con.execute("SELECT id, kind, name, path FROM entities").fetchall()
                if (r[3] and any(str(r[3]).startswith(p) for p in prefixes))
                or str(r[2]).split("#")[0] in DOT_IDS or SENTINEL in str(r[2]).lower()]
        ids = [int(r[0]) for r in ents]
        ev = [r for r in con.execute("SELECT file, line FROM linkage_evidence").fetchall()
              if r[0] and any(str(r[0]).startswith(p) for p in prefixes)]
        links = 0
        if ids:
            ph = ",".join("?" * len(ids))
            links = con.execute(
                f"SELECT count(*) FROM entity_links WHERE entity_id IN ({ph}) "
                f"OR concept_id IN ({ph})", (*ids, *ids)).fetchone()[0]
        return {"entities": [(k, n, p) for _i, k, n, p in ents], "evidence": ev,
                "links": links}
    finally:
        s.close()


@pytest.mark.parametrize("route", list(ROUTES_bug216_hidden_no_pollution))
def test_a_dot_dir_files_reach_the_store_through_no_route(route, env_bug216_hidden_no_pollution, monkeypatch):
    ROUTES_bug216_hidden_no_pollution[route](env_bug216_hidden_no_pollution, monkeypatch)
    got = _pollution(env_bug216_hidden_no_pollution)
    assert got == {"entities": [], "evidence": [], "links": 0}, f"{route}: {got}"


def test_a_dot_dir_files_reach_the_store_through_no_route_all_routes_in_turn(env_bug216_hidden_no_pollution,
                                                                             monkeypatch):
    for name, fn in ROUTES_bug216_hidden_no_pollution.items():
        fn(env_bug216_hidden_no_pollution, monkeypatch)
        got = _pollution(env_bug216_hidden_no_pollution)
        assert got == {"entities": [], "evidence": [], "links": 0}, f"after {name}: {got}"


# ---------------------------------------------------------------- (b) the re-included profile


def _profile_rows(e) -> dict:
    s = _open(e["root"])
    try:
        con = s._connect()
        rows = con.execute(
            "SELECT e.kind, p.name FROM entities e JOIN partitions p ON p.id = e.partition_id "
            "WHERE e.name = 'project-profile'").fetchall()
        agent = con.execute(
            "SELECT kind, name FROM entities WHERE path = ? OR name = 'agent-x' "
            "OR name LIKE 'agent-x#%'", (str(e["agent"]),)).fetchall()
        return {"profile": sorted((str(k), str(n)) for k, n in rows),
                "agent": [tuple(r) for r in agent]}
    finally:
        s.close()


PROFILE_ONCE = {"profile": [("doc", "proj")], "agent": []}
PROJECT_ROUTES = ["project-sync", "project-watcher", "project-ingest-gmd", "project-ingest-path"]


@pytest.mark.parametrize("route", PROJECT_ROUTES)
def test_b_the_reincluded_profile_lands_once_as_a_project_doc(route, env_bug216_hidden_no_pollution, monkeypatch):
    ROUTES_bug216_hidden_no_pollution[route](env_bug216_hidden_no_pollution, monkeypatch)
    assert _profile_rows(env_bug216_hidden_no_pollution) == PROFILE_ONCE, route


def test_b_every_route_in_turn_still_leaves_one_profile_doc_and_no_agent(env_bug216_hidden_no_pollution, monkeypatch):
    """Every route, one after another, on one store: the bridge routes must not pick the
    profile up as a memory, and the project routes must not land it twice."""
    for name, fn in ROUTES_bug216_hidden_no_pollution.items():
        fn(env_bug216_hidden_no_pollution, monkeypatch)
    assert _profile_rows(env_bug216_hidden_no_pollution) == PROFILE_ONCE


# ---------------------------------------------------------------- (c) the bridge lands memories


def _memory_names(e) -> set[str]:
    s = _open(e["root"])
    try:
        return {str(r[0]) for r in s._connect().execute(
            "SELECT name FROM entities WHERE kind = 'memory'").fetchall()}
    finally:
        s.close()


def test_c_the_bridge_op_lands_memories_under_a_dot_claude_path(dot_claude_env, monkeypatch):
    """The memdir's absolute path contains `.claude` and the project ignore file lists `.claude`;
    the --as-memory daemon op must still land both memories and exclude only the dot-dirs."""
    env_bug216_hidden_no_pollution = dot_claude_env
    assert ".claude" in env_bug216_hidden_no_pollution["mem"].parts
    res = r_bridge_op(env_bug216_hidden_no_pollution, monkeypatch)
    assert {"keep_top", "keep_nested"} <= _memory_names(env_bug216_hidden_no_pollution), (
        f"the bridge dropped memories under a .claude path: {res.get('report')}")
    skipped = {Path(p) for p in res.get("skipped_paths") or []}
    assert not any(p.name.startswith("keep_") for p in skipped), skipped
    assert {p.parent for p in skipped} >= set(env_bug216_hidden_no_pollution["dot_dirs"]), skipped
    assert "keep_" not in "\n".join(
        ln for ln in str(res.get("report")).splitlines() if "ignored" in ln or "skipped" in ln)


def test_c_the_in_process_bridge_lands_memories_under_a_dot_claude_path(dot_claude_env,
                                                                       monkeypatch):
    env_bug216_hidden_no_pollution = dot_claude_env
    assert ".claude" in env_bug216_hidden_no_pollution["mem"].parts
    out = r_bridge_cli(env_bug216_hidden_no_pollution, monkeypatch)["report"]
    assert {"keep_top", "keep_nested"} <= _memory_names(env_bug216_hidden_no_pollution), out
    exclusion_lines = [ln for ln in out.splitlines() if "ignored" in ln or "skipped" in ln]
    assert not any("keep_" in ln for ln in exclusion_lines), exclusion_lines
    assert any(".organise-rollback-1" in ln for ln in exclusion_lines), out
    assert any(".hidden" in ln for ln in exclusion_lines), out


# ---- folded from test_bug216_ignore_reinclude.py: bug-216 AC-1 (R1) and R2's static half — `!path` re-include lines in `.refmatrix_ignore`. 

SRC = Path(ingest_mod.__file__).resolve().parent


@pytest.fixture
def root():
    base_bug216_remedy_r1 = Path(rmx_sandbox.short_root("b216i")).resolve()
    assert not any(seg.startswith(".") for seg in base_bug216_remedy_r1.parts[1:]), base_bug216_remedy_r1
    yield base_bug216_remedy_r1
    shutil.rmtree(base_bug216_remedy_r1)


def _spec(root: Path, *lines: str) -> Path:
    d = root / ".refmatrix"
    d.mkdir(parents=True, exist_ok=True)
    f = d / ".refmatrix_ignore"
    if f.exists():
        # load_ignore_spec caches by (path, mtime): a rewrite inside the same mtime tick is
        # invisible, so bump it explicitly.
        old = f.stat().st_mtime
        f.write_text("\n".join(lines) + "\n")
        os.utime(f, (old + 5, old + 5))
    else:
        f.write_text("\n".join(lines) + "\n")
    return f


def _touch(root: Path, rel: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x\n")
    return p


# ---------------------------------------------------------------- AC-1 as worded


def test_ac1_profile_reincluded_under_an_ignored_claude_dir(root):
    """`.claude` in the spec + `!.claude/PROJECT_PROFILE.md`: the profile is NOT ignored and
    `.claude/agents/x.md` IS. The override has to beat BOTH the spec's `.claude` line and the
    built-in hidden-dir rule (spec #why-hidden)."""
    _spec(root, ".claude", "!.claude/PROJECT_PROFILE.md")
    prof = _touch(root, ".claude/PROJECT_PROFILE.md")
    agent = _touch(root, ".claude/agents/x.md")
    assert should_ignore(prof, root) is False, "re-included profile is still ignored"
    assert should_ignore(agent, root) is True, "a re-include of one file let the whole dir in"


def test_ac1_claude_md_removed_from_the_spec_is_not_ignored(root):
    """The R4 config drops the `CLAUDE.md` line; a root CLAUDE.md is then not ignored (it is not
    under a hidden dir, so no override is needed). Re-asserted, not new: green at HEAD."""
    _spec(root, ".claude", "!.claude/PROJECT_PROFILE.md", "src/refmatrix/templates")
    cm = _touch(root, "CLAUDE.md")
    assert should_ignore(cm, root) is False


def test_reinclude_never_beats_ingest_ignore_dirs(root):
    """`!node_modules/x.md` stays ignored (mutation M2). Every INGEST_IGNORE_DIRS member, at the
    root and nested."""
    assert set(INGEST_IGNORE_DIRS) >= {"node_modules", "venv"}
    lines = []
    paths = []
    for d in INGEST_IGNORE_DIRS:
        for rel in (f"{d}/x.md", f"pkg/{d}/y.md"):
            lines.append(f"!{rel}")
            paths.append(_touch(root, rel))
    _spec(root, *lines)
    for p in paths:
        assert should_ignore(p, root) is True, f"re-include beat INGEST_IGNORE_DIRS: {p}"


def test_a_reinclude_naming_a_directory_is_reported_once_and_reincludes_nothing(root, capfd):
    """R1: a re-include applies to files only; a `!dir` line re-includes nothing and is reported
    ONCE, loudly (stderr), when the spec loads — not once per walked file."""
    (root / ".claude" / "agents").mkdir(parents=True)
    inside = _touch(root, ".claude/agents/a.md")
    _spec(root, ".claude", "!.claude/agents")
    capfd.readouterr()
    load_ignore_spec(root)
    load_ignore_spec(root)          # cached: same (path, mtime)
    for _ in range(3):
        should_ignore(inside, root)
    err = capfd.readouterr().err
    assert err.count("!.claude/agents") == 1, (
        f"a `!dir` line must be reported exactly once on stderr; got:\n{err!r}")
    assert should_ignore(inside, root) is True, "a `!dir` line re-included the files under it"


# ---------------------------------------------------------------- R1 semantics the AC relies on


def test_reinclude_beats_the_hidden_dir_rule_with_no_spec_line(root):
    """Mutation M1 in isolation: no ignore pattern at all, only the re-include. The ONLY rule
    that excludes the profile is the built-in hidden-dir rule, so only the hidden-dir override
    can make this pass. (Also pins that a spec holding nothing but re-includes is not dropped as
    empty — `load_ignore_spec` returns None for a spec it judges empty.)"""
    _spec(root, "# rule docs", "!.claude/PROJECT_PROFILE.md")
    prof = _touch(root, ".claude/PROJECT_PROFILE.md")
    other = _touch(root, ".claude/settings.md")
    assert should_ignore(prof, root) is False
    assert should_ignore(other, root) is True, "the hidden-dir rule still covers the rest"


def test_reinclude_beats_every_spec_pattern_shape_wherever_it_appears(root):
    """R1 (a): bare name, basename glob and anchored path are all overridden, and the re-include
    line may come BEFORE the pattern it overrides."""
    _spec(root,
          "!docs/keep.md",             # before the line it overrides
          "docs",                      # bare name -> segment anywhere
          "*.draft.md",                # basename glob
          "notes/private",             # anchored
          "!notes/private/ok.md",
          "!a.draft.md")
    keep = _touch(root, "docs/keep.md")
    drop = _touch(root, "docs/drop.md")
    ok = _touch(root, "notes/private/ok.md")
    secret = _touch(root, "notes/private/secret.md")
    draft_root = _touch(root, "a.draft.md")
    draft_other = _touch(root, "b.draft.md")
    assert should_ignore(keep, root) is False
    assert should_ignore(drop, root) is True
    assert should_ignore(ok, root) is False
    assert should_ignore(secret, root) is True
    assert should_ignore(draft_root, root) is False
    assert should_ignore(draft_other, root) is True


def test_reinclude_is_anchored_to_the_project_root(root):
    """R1: `!path` is anchored. `!CLAUDE.md` re-includes the ROOT CLAUDE.md, not a nested one a
    bare `CLAUDE.md` pattern still excludes."""
    _spec(root, "CLAUDE.md", "!CLAUDE.md")
    top = _touch(root, "CLAUDE.md")
    nested = _touch(root, "pkg/CLAUDE.md")
    assert should_ignore(top, root) is False
    assert should_ignore(nested, root) is True


def test_reinclude_accepts_a_glob(root):
    """R1: 'a glob is allowed'."""
    _spec(root, ".claude", "!.claude/*PROFILE*.md")
    prof = _touch(root, ".claude/PROJECT_PROFILE.md")
    other = _touch(root, ".claude/settings.md")
    assert should_ignore(prof, root) is False
    assert should_ignore(other, root) is True


def test_without_a_root_only_the_builtin_rules_apply(root):
    """`should_ignore(p)` with no root has no spec to read, so nothing re-includes: unchanged."""
    _spec(root, "!.claude/PROJECT_PROFILE.md")
    prof = _touch(root, ".claude/PROJECT_PROFILE.md")
    assert should_ignore(prof) is True


# ---------------------------------------------------------------- R2: one predicate (static)
#
# The behavioural half (each walker includes exactly the same files on one fixture tree) is in
# tests/test_rule_docs_in_graph.py. These pin the SHAPE: no walk keeps its own copy of the
# hidden-dir rule or reads the spec itself.


def _src_files() -> list[Path]:
    return sorted(p for p in SRC.rglob("*.py") if "templates" not in p.parts)


def _names_used(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            out.add(node.id)
        elif isinstance(node, ast.Attribute):
            out.add(node.attr)
        elif isinstance(node, ast.alias):
            out.add(node.name)
    return out


def test_r2_only_ingest_reads_the_ignore_spec():
    """`load_ignore_spec` is read by `should_ignore` and nothing else. At HEAD `watch.py` calls
    it and re-implements the match (`is_relevant`)."""
    users = [p.relative_to(SRC).as_posix() for p in _src_files()
             if p.name != "ingest.py" and "load_ignore_spec" in _names_used(p)]
    assert users == [], f"walks reading the ignore spec themselves: {users}"


def test_r2_only_ingest_uses_the_builtin_segment_rule():
    users = [p.relative_to(SRC).as_posix() for p in _src_files()
             if p.name != "ingest.py" and "_is_ignored" in _names_used(p)]
    assert users == [], f"walks calling the private segment rule directly: {users}"


def _func_src(mod_path: Path, qualname: str) -> ast.AST:
    tree = ast.parse(mod_path.read_text())
    head, *rest = qualname.split(".")
    found = [n for n in ast.walk(tree)
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == head]
    assert len(found) == 1, f"{mod_path.name}: expected one `def {head}`, found {len(found)}"
    node = found[0]
    for name in rest:
        inner = [n for n in ast.walk(node)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        assert len(inner) == 1, f"{qualname}: expected one nested `def {name}`"
        node = inner[0]
    return node


def _calls(node: ast.AST) -> list[ast.Call]:
    return [c for c in ast.walk(node) if isinstance(c, ast.Call)]


def _call_name(c: ast.Call) -> str | None:
    f = c.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return None


def _has_private_hidden_dir_rule(node: ast.AST) -> bool:
    """A `<x>.startswith(".")` call — the shape every private copy of the hidden-dir rule has."""
    for c in _calls(node):
        if (_call_name(c) == "startswith" and c.args and isinstance(c.args[0], ast.Constant)
                and c.args[0].value == "."):
            return True
    return False


# The walkers R2 enumerates (spec #r2): ingest_path's walk, the watchers, `_sync_paths` (its
# per-path body `_sync_one`, including the purge of a path that became ignored) and ingest-gmd's
# walk. Each must call `should_ignore` and must not carry a private hidden-dir rule. `is_relevant`
# is listed because both watchers filter through it; it may stay, as a thin wrapper.
WALKERS = [
    ("ingest.py", "_ingest_tree"),
    ("sync.py", "_sync_one"),
    ("watch.py", "is_relevant"),
    ("ingest_gmd.py", "collect_gmd_files"),
]


@pytest.mark.parametrize("module,func", WALKERS, ids=[f"{m}:{f}" for m, f in WALKERS])
def test_r2_each_walker_goes_through_should_ignore(module, func):
    node = _func_src(SRC / module, func)
    names = {_call_name(c) for c in _calls(node)}
    assert "should_ignore" in names, f"{module}:{func} does not call should_ignore"
    assert not _has_private_hidden_dir_rule(node), (
        f"{module}:{func} keeps a private copy of the hidden-dir rule")


def test_r2_the_daemon_watcher_filters_against_its_owning_root():
    """The daemon's watcher handler (`_start_watcher` -> `_Handler._maybe`) called
    `is_relevant(p)` with NO root, so the spec — and with it any re-include — never reached
    the watcher's first filter. Whatever it calls (`is_relevant` or `should_ignore`), it must
    pass a root."""
    maybe = _func_src(SRC / "daemon.py", "_start_watcher._maybe")
    filt = [c for c in _calls(maybe) if _call_name(c) in ("is_relevant", "should_ignore")]
    assert filt, "the daemon watcher handler no longer filters at all"
    for c in filt:
        n = len(c.args) + len([k for k in c.keywords if k.arg == "root"])
        assert n >= 2, f"daemon watcher filter called without a root: {ast.unparse(c)}"


# ---- folded from test_bug216_remedy_l86.py: bug-216 remedy pins, ruling L86 (dev master, 2026-11-14) — beside tests/test_bug216_remedy 

def _point_cli_at(monkeypatch, root) -> None:
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.setattr(cli_mod, "_partition_override", None, raising=False)


# ---------------------------------------------------------------- 1. B1 with the profile


def test_l86_ingest_of_dot_claude_lands_exactly_the_builtin_included_profile(base_bug216_remedy_r1, monkeypatch):
    proj = base_bug216_remedy_r1 / "proj"
    _write_bug216_remedy_r1(proj, "docs/d.md", _gmd_bug216_remedy_r1("d"))
    _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    _write_bug216_remedy_r1(proj, ".claude/agents/x.md", _gmd_bug216_remedy_r1("agent-x"))
    _write_bug216_remedy_r1(proj, f"{MEM_bug216_remedy_r1}/feedback_a.md", _gmd_bug216_remedy_r1("feedback_a", extra_fm="metadata:\n  type: feedback\n"))
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    _point_cli_at(monkeypatch, root)
    r = CliRunner().invoke(cli_mod.main, ["ingest", str(proj / ".claude")], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    # "Exactly the profile" is judged by FILE: `ingest_path` also writes a relpath twin doc row
    # for every markdown file it walks (`rmx ingest <proj>` gives both `docs/d.md` and `d`,
    # measured 2026-11-14) — pre-existing, not bug-216's, so the twin is allowed; any doc row
    # from another file under `.claude/` is not.
    prof = (proj / ".claude" / "PROJECT_PROFILE.md").resolve()
    s = _open(root)
    try:
        rows = [(str(k), str(n), str(Path(pth).resolve())) for k, n, pth in s._connect().execute(
            "SELECT kind, name, path FROM entities WHERE kind = 'doc' AND path IS NOT NULL")
            .fetchall() if str(Path(pth).resolve()).startswith(str(proj / ".claude") + "/")]
    finally:
        s.close()
    others = sorted({(n, pth) for _k, n, pth in rows if pth != str(prof)})
    assert others == [], f"`rmx ingest <proj>/.claude` landed doc rows from other files: {others}"
    assert ("doc", "project-profile", str(prof)) in rows, (
        f"the GMD profile (built-in include, R11) did not land as `project-profile`: {rows}")


# ---------------------------------------------------------------- 2. S1, the reingest procedure


@pytest.fixture
def gmd_built_old_store(base_bug216_remedy_r1):
    """The ingest-gmd-built old store of aac951c's S1 RED: 758bca1's `ingest_gmd_paths` over the
    citer, with the 2026-09-04 ignore file. The citer carries its GMD doc with a matching
    content hash and NO legacy relpath row."""
    proj = base_bug216_remedy_r1 / "proj"
    _write_bug216_remedy_r1(proj, "CLAUDE.md", CLAUDE_MD_bug216_remedy_r1)
    _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    _write_bug216_remedy_r1(proj, "docs/finding.md", FINDING_MD_bug216_remedy_r1)
    root = proj / ".refmatrix"
    root.mkdir()
    (root / ".refmatrix_ignore").write_text(OLD_SPEC_bug216_remedy_r1)
    p = subprocess.run([sys.executable, "-c", _OLD_BUILD_bug216_remedy_r1, str(_old_src_bug216_remedy_r1(base_bug216_remedy_r1)), str(root),
                        str(proj), "ingest-gmd"], capture_output=True, text=True,
                       env=dict(os.environ), timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    s = _open(root)
    try:
        assert s.get_entity("concept", "finding#swallow") is not None, "old build: no citer"
        assert s.get_entity("doc", "docs/finding.md") is None, "old build: a relpath row exists"
        assert s.get_entity("concept", "claude#no-silent-failures") is None
    finally:
        s.close()
    return {"proj": proj, "root": root}


def test_l86_r4_edit_then_reingest_force_binds_both_citers(gmd_built_old_store, monkeypatch):
    o = gmd_built_old_store
    f = o["root"] / ".refmatrix_ignore"
    t = f.stat().st_mtime
    f.write_text(R4_SPEC_bug216_remedy_r1)
    os.utime(f, (t + 5, t + 5))
    _point_cli_at(monkeypatch, o["root"])
    monkeypatch.chdir(o["proj"])
    r = CliRunner().invoke(cli_mod.main, ["reingest", "--force", "--no-sessions"],
                           catch_exceptions=False)
    got = _bound_bug216_remedy_r1(o["root"])
    assert all(v > 0 for v in got.values()), (
        f"the R4 procedure (edit, then `rmx reingest --force --no-sessions`) left citers "
        f"unbound: {got}\n--- reingest output (exit {r.exit_code}) ---\n{r.output[-3000:]}")


# ---- folded from test_bug216_remedy_r1.py: bug-216 remedy RED — bsd-216 r1 at df092ac (DIRTY 1B/2S/4M, NO-GO), ruling L81. 

REPO = Path(__file__).resolve().parents[1]
OLD_SHA = "758bca1"          # the branch base: the code every live store was built by


def _gmd_bug216_remedy_r1(doc_id: str, body: str = "Body.\n", extra_fm: str = "") -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n{extra_fm}'
            f"---\n\n# Fixture document {{#root}}\n\n{body}")


def _write_bug216_remedy_r1(root: Path, rel: str, body: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)
    return p


def _new_store_bug216_remedy_r1(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    s = Store(root)
    s.init()
    s.close()


@pytest.fixture
def base_bug216_remedy_r1():
    b = Path(rmx_sandbox.short_root("b216r")).resolve()
    yield b
    shutil.rmtree(b)


def _lid_bug216_remedy_r1(s: Store, verb: str) -> "int | None":
    r = s._connect().execute("SELECT id FROM linkage_types WHERE name=?", (verb,)).fetchone()
    return None if r is None else int(r[0])


def _link_any(s: Store, verb: str, c: int, e: int) -> None:
    try:
        s.get_linkage_id(verb)
    except KeyError:
        s.add_linkage_type(verb, directed=True, description=f"bug-216 fixture '{verb}'")
    s.link(verb, c, e)


# ================================================================ B1

MEM_bug216_remedy_r1 = ".claude/projects/x/memory"


@pytest.fixture
def b1(base_bug216_remedy_r1, monkeypatch):
    proj = base_bug216_remedy_r1 / "proj"
    _write_bug216_remedy_r1(proj, "docs/d.md", _gmd_bug216_remedy_r1("d"))
    _write_bug216_remedy_r1(proj, f"{MEM_bug216_remedy_r1}/feedback_a.md", _gmd_bug216_remedy_r1("feedback_a", extra_fm="metadata:\n  type: feedback\n"))
    _write_bug216_remedy_r1(proj, f"{MEM_bug216_remedy_r1}/feedback/feedback_b.md",
           _gmd_bug216_remedy_r1("feedback_b", extra_fm="metadata:\n  type: feedback\n"))
    _write_bug216_remedy_r1(proj, ".claude/agents/x.md", _gmd_bug216_remedy_r1("agent-x"))
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.setattr(cli_mod, "_partition_override", None, raising=False)
    return {"proj": proj, "root": root, "mem": proj / MEM_bug216_remedy_r1, "claude": proj / ".claude"}


def _rows_under(root: Path, under: Path) -> "list[tuple[str, str]]":
    s = _open(root)
    try:
        return sorted((str(k), str(n)) for k, n, p in s._connect().execute(
            "SELECT kind, name, path FROM entities WHERE path IS NOT NULL").fetchall()
            if str(Path(p).resolve()).startswith(str(under) + "/"))
    finally:
        s.close()


def _assert_no_rows_under(root: Path, under: Path, what: str) -> None:
    rows = _rows_under(root, under)
    docs = [r for r in rows if r[0] == "doc"]
    assert docs == [], f"{what}: kind=doc rows from under {under.name}/: {docs}"
    assert rows == [], f"{what}: rows from under {under.name}/: {rows}"


def test_b1_cli_ingest_of_a_memdir_under_the_project_stores_no_doc_rows(b1):
    """`rmx ingest <proj>/.claude/projects/x/memory` (daemon down: the CLI's in-process branch).
    Judged against the project root, every path carries `.claude`."""
    r = CliRunner().invoke(cli_mod.main, ["ingest", str(b1["mem"])], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    _assert_no_rows_under(b1["root"], b1["claude"], "rmx ingest <memdir>")


def test_b1_cli_ingest_of_dot_claude_stores_no_doc_rows(b1):
    r = CliRunner().invoke(cli_mod.main, ["ingest", str(b1["claude"])], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    _assert_no_rows_under(b1["root"], b1["claude"], "rmx ingest <proj>/.claude")


def test_b1_mcp_rmx_ingest_of_a_memdir_stores_no_doc_rows(b1, monkeypatch):
    """MCP `rmx_ingest(path=<memdir>)`, the REAL `_op_ingest_path` on an in-process daemon. The
    transport fake answers `ingest_path_start` by running the op body synchronously (the
    detached job runs the same `_op_ingest_path`)."""
    import refmatrix.mcp as mcp
    d = daemon_mod.Daemon(b1["root"])
    d.store = _open(b1["root"])

    def _call(root, op, args, **kw):
        if op == "ingest_path_start":
            daemon_mod._op_ingest_path(d, dict(args))
            return {"ok": True, "result": {"job_id": "sync", "status": "done"}}
        return {"ok": True, "result": daemon_mod.OPS[op](d, dict(args))}
    monkeypatch.setattr(verbs, "require_daemon", lambda *a, **k: None)
    monkeypatch.setattr(daemon_mod, "call", _call)
    try:
        res = mcp.TOOLS["rmx_ingest"]["fn"]({"root": str(b1["root"]), "path": str(b1["mem"])})
        assert "error" not in res, res
    finally:
        d.store.close()
    _assert_no_rows_under(b1["root"], b1["claude"], "MCP rmx_ingest(<memdir>)")


def test_b1_guard_the_project_root_ingest_still_lands_its_docs(b1):
    """GUARD: `rmx ingest <proj>` lands `docs/d.md` and nothing from `.claude/`."""
    r = CliRunner().invoke(cli_mod.main, ["ingest", str(b1["proj"])], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    assert ("doc", "d") in _rows_under(b1["root"], b1["proj"])
    _assert_no_rows_under(b1["root"], b1["claude"], "rmx ingest <proj>")


# ================================================================ S1

CLAUDE_MD_bug216_remedy_r1 = _gmd_bug216_remedy_r1("claude", "Rules.\n\n## No silent failures {#no-silent-failures}\n\nNever.\n")
PROFILE_MD_bug216_remedy_r1 = _gmd_bug216_remedy_r1("project-profile", "Facts.\n\n## Constraints {#constraints}\n\nDaemon.\n")
FINDING_MD_bug216_remedy_r1 = _gmd_bug216_remedy_r1("finding", "Intro.\n\n## Swallow {#swallow}\n\nA bare except.\n\n"
                             "rel: contradicts -> [[claude#no-silent-failures]]\n\n"
                             "## Profile cite {#profile-cite}\n\nDirect open.\n\n"
                             "rel: contradicts -> [[project-profile#constraints]]\n")
OLD_SPEC_bug216_remedy_r1 = ".claude\nCLAUDE.md\nsrc/refmatrix/templates\n"
R4_SPEC_bug216_remedy_r1 = ".claude\n!.claude/PROJECT_PROFILE.md\nsrc/refmatrix/templates\n"

_OLD_BUILD_bug216_remedy_r1 = """
import sys
sys.path.insert(0, sys.argv[1])
import refmatrix
assert refmatrix.__file__.startswith(sys.argv[1]), refmatrix.__file__
from pathlib import Path
from refmatrix.store import Store
s = Store(Path(sys.argv[2]))
s.init()
proj = Path(sys.argv[3])
try:
    if sys.argv[4] == "ingest":
        from refmatrix.ingest import ingest_path
        print("old ingest_path ->", ingest_path(s, proj))
    elif sys.argv[4] == "sync":
        from refmatrix.sync import sync_files
        files = [str(p) for p in sorted(proj.rglob("*.md")) if ".refmatrix" not in p.parts]
        print("old sync_files ->", sync_files(s, files, project_root=proj))
    else:
        from refmatrix.ingest_gmd import ingest_gmd_paths
        files = [p for p in sorted(proj.rglob("*.md")) if ".refmatrix" not in p.parts
                 and ".claude" not in p.parts and p.name != "CLAUDE.md"]
        print("old ingest_gmd_paths ->", ingest_gmd_paths(s, files).report())
finally:
    s.close()
"""


def _old_src_bug216_remedy_r1(base_bug216_remedy_r1: Path) -> Path:
    """`src/` at OLD_SHA, extracted from this checkout's history (read-only on the repo)."""
    out = base_bug216_remedy_r1 / "oldsrc"
    out.mkdir()
    arch = subprocess.run(["git", "-C", str(REPO), "archive", OLD_SHA, "src"],
                          capture_output=True, check=True)
    subprocess.run(["tar", "-x", "-C", str(out)], input=arch.stdout, check=True)
    return out / "src"


@pytest.fixture(params=["ingest", "sync", "ingest-gmd"])
def old_store(base_bug216_remedy_r1, request):
    """A project and its store built by 758bca1 code, with the 2026-09-04 ignore file
    (`.claude`, `CLAUDE.md`): the shape of every live store before bug-216. Two builders,
    because they leave different rows (measured, 2026-11-14): 758bca1's `ingest_path` and its
    `sync_files` both leave a plain relpath `doc` row (`docs/finding.md`) beside the GMD doc
    (`finding`, content hash stamped); its `ingest_gmd_paths` (the `rmx ingest-gmd <dir>` route,
    the old code honouring no ignore spec there, so the rule docs are left out by the caller)
    leaves the GMD doc only. Since 31.1 R6 the legacy relpath row's guard removes that row
    alone (`Store.purge_legacy_relpath_doc`), never the GMD doc or its content hash, so on every
    build the unchanged citer is skipped as unchanged, records no pending rows, and binds
    nothing until the forced reingest (L86, L315)."""
    proj = base_bug216_remedy_r1 / "proj"
    _write_bug216_remedy_r1(proj, "CLAUDE.md", CLAUDE_MD_bug216_remedy_r1)
    _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    _write_bug216_remedy_r1(proj, "docs/finding.md", FINDING_MD_bug216_remedy_r1)
    root = proj / ".refmatrix"
    root.mkdir()
    (root / ".refmatrix_ignore").write_text(OLD_SPEC_bug216_remedy_r1)
    env = dict(os.environ)
    p = subprocess.run([sys.executable, "-c", _OLD_BUILD_bug216_remedy_r1, str(_old_src_bug216_remedy_r1(base_bug216_remedy_r1)), str(root),
                        str(proj), request.param], capture_output=True, text=True, env=env,
                       timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    s = _open(root)
    try:
        assert s.get_entity("concept", "finding#swallow") is not None, "old build: no citer"
        assert s.get_entity("concept", "claude#no-silent-failures") is None, "old build: rule doc in"
    finally:
        s.close()
    return {"proj": proj, "root": root, "built_by": request.param}


def _bound_bug216_remedy_r1(root: Path) -> "dict[str, int]":
    """`contradicts` rows landing on each rule doc's NODE (entity side = the target)."""
    s = _open(root)
    try:
        lid = _lid_bug216_remedy_r1(s, "contradicts")
        out = {}
        for tgt in ("claude#no-silent-failures", "project-profile#constraints"):
            e = s.get_entity("concept", tgt)
            out[tgt] = 0 if (e is None or lid is None) else int(s._connect().execute(
                "SELECT count(*) FROM entity_links WHERE linkage_id=? AND entity_id=?",
                (lid, e.id)).fetchone()[0])
        return out
    finally:
        s.close()


def _r4(o) -> None:
    f = o["root"] / ".refmatrix_ignore"
    t = f.stat().st_mtime
    f.write_text(R4_SPEC_bug216_remedy_r1)
    os.utime(f, (t + 5, t + 5))


def _citer_row(root: Path, eid: "int | None" = None) -> "tuple | None":
    """The citer's GMD doc-id row: `(id, name, gmd_content_hash)`. Located by name once (no
    `eid`), then always re-read by that ID, so a purge-and-recreate under the same name shows
    as a missing row instead of passing."""
    s = _open(root)
    try:
        con = s._connect()
        if eid is None:
            r = con.execute("SELECT id, name, meta FROM entities WHERE kind = 'doc' "
                            "AND name = 'finding'").fetchone()
        else:
            r = con.execute("SELECT id, name, meta FROM entities WHERE id = ?",
                            (eid,)).fetchone()
        if r is None:
            return None
        meta = json.loads(r[2]) if r[2] else {}
        return (int(r[0]), r[1], meta.get("gmd_content_hash"))
    finally:
        s.close()


def _sync_rule_docs(o) -> None:
    from refmatrix.sync import sync_files
    s = _open(o["root"])
    try:
        sync_files(s, [str(o["proj"] / "CLAUDE.md"), str(o["proj"] / ".claude/PROJECT_PROFILE.md")],
                   project_root=o["proj"])
        assert s.get_entity("concept", "claude#no-silent-failures") is not None
        assert s.get_entity("concept", "project-profile#constraints") is not None
    finally:
        s.close()


def _ingest_dot(o) -> None:
    from refmatrix.ingest import ingest_path
    s = _open(o["root"])
    try:
        ingest_path(s, o["proj"])
    finally:
        s.close()


@pytest.mark.parametrize("after_edit", ["sync-rule-docs", "ingest-dot"])
def test_s1_on_an_old_code_store_the_r4_edit_then_a_sync_or_ingest_leaves_the_citer_unbound(
        old_store, after_edit):
    """Why R4's live procedure is the forced reingest (L86: `rmx reingest --force
    --no-sessions`, pinned in tests/test_rule_docs_in_graph.py), on every old-code build.
    After the ignore edit, neither a sync of the two rule docs nor `rmx ingest .`
    (`ingest_path(proj)`) re-derives the unchanged citer: its doc-id row keeps its id and its
    `gmd_content_hash`, so the content-hash resume skip holds, no pending row is recorded, and
    its `contradicts` lines bind nothing. The edit makes no file event.

    Before 31.1 R6 `rmx ingest .` did bind them on the `ingest` and `sync` builds, by accident:
    the legacy relpath row's guard ran `purge_path`, which also took the doc-id row and its
    hash (bug-264's mechanism). R6 never touches that row (#r6-not-touched), so the pin moved
    to this behaviour (L315); binding is the forced reingest's job."""
    before = _citer_row(old_store["root"])
    assert before is not None and before[2], f"fixture: no hashed citer doc row: {before}"
    _r4(old_store)
    {"sync-rule-docs": _sync_rule_docs, "ingest-dot": _ingest_dot}[after_edit](old_store)
    after = _citer_row(old_store["root"], before[0])
    assert after == before, (f"{after_edit}: the citer's doc-id row was re-made or re-hashed "
                             f"(before {before}, after {after})")
    assert _bound_bug216_remedy_r1(old_store["root"]) == {"claude#no-silent-failures": 0,
                                         "project-profile#constraints": 0}, \
        f"{after_edit}: citers bound without the forced reingest: {_bound_bug216_remedy_r1(old_store['root'])}"


# ================================================================ S2


def _pending(con, *, by_name: bool = True) -> Counter:
    return Counter(tuple(r) for r in con.execute(
        "SELECT p.name, s.kind, s.name, pr.linkage, pr.target_name, pr.file, pr.line "
        "FROM pending_refs pr JOIN entities s ON s.id = pr.source_id "
        "JOIN partitions p ON p.id = pr.partition_id").fetchall())


def _orphans(con) -> int:
    return int(con.execute(
        "SELECT count(*) FROM pending_refs pr WHERE NOT EXISTS "
        "(SELECT 1 FROM entities e WHERE e.id = pr.source_id) OR NOT EXISTS "
        "(SELECT 1 FROM partitions p WHERE p.id = pr.partition_id)").fetchone()[0])


def _citer(doc_id: str, target: str) -> str:
    return _gmd_bug216_remedy_r1(doc_id, f"Intro.\n\n## Cite {{#cite}}\n\nText.\n\nrel: depends-on -> [[{target}]]\n")


@pytest.fixture
def slots(base_bug216_remedy_r1):
    """Slot A and slot B diverged from one base: each gained a different citer AFTER the copy,
    so their new entities collide on id and B's are remapped by the merge."""
    proj = base_bug216_remedy_r1 / "proj"
    a_root, b_root = base_bug216_remedy_r1 / "A" / "proj" / ".refmatrix", base_bug216_remedy_r1 / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    s = _open(a_root)
    try:
        ingest_gmd_paths(s, [_write_bug216_remedy_r1(proj, "docs/base.md", _citer("base-doc", "missing-1"))])
    finally:
        s.close()
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    for root, doc, tgt in ((a_root, "a-only", "missing-a"), (b_root, "b-only", "missing-b")):
        s = _open(root)
        try:
            ingest_gmd_paths(s, [_write_bug216_remedy_r1(proj, f"docs/{doc}.md", _citer(doc, tgt))])
        finally:
            s.close()
    return {"a": a_root / "catalog.duckdb", "b": b_root / "catalog.duckdb",
            "target": base_bug216_remedy_r1 / "T" / "catalog.duckdb"}


def test_s2_a_slot_merge_keeps_every_pending_row_with_its_source(slots):
    import duckdb

    from refmatrix.replica_merge import merge_slots
    want = Counter()
    for k in ("a", "b"):
        con = duckdb.connect(str(slots[k]), read_only=True)
        try:
            want |= _pending(con)
        finally:
            con.close()
    assert {r[4] for r in want} == {"missing-1", "missing-a", "missing-b"}, want
    slots["target"].parent.mkdir()
    res = merge_slots(slots["a"], slots["b"], slots["target"])
    assert res["merged_counts"].get("pending_refs") == 3, res["merged_counts"]
    con = duckdb.connect(str(slots["target"]), read_only=True)
    try:
        got = _pending(con)
        orphans = _orphans(con)
    finally:
        con.close()
    assert got == want, f"merged pending rows by name: missing {dict(want - got)}, extra {dict(got - want)}"
    assert orphans == 0, "a merged pending row points at no entity (B's source_id not remapped)"


def test_s2_both_slot_audits_count_pending_refs(slots):
    """The other two `replica_merge` table lists: `audit_slots` and `audit_via_writer`."""
    import duckdb

    from refmatrix.replica_merge import audit_slots, audit_via_writer
    a = audit_slots(slots["a"], slots["b"])
    assert "pending_refs" in a["a_counts"] and "pending_refs" in a["b_counts"], a["a_counts"]
    con = duckdb.connect(str(slots["a"]))
    try:
        # keywords, as the daemon (daemon.py) and bug-113's test call it: the signature is
        # keyword-only after the connection (bsd-216 r2 #m2r2, ruling L94)
        w = audit_via_writer(con, writer_slot="A", reader_path=slots["b"], reader_slot="B")
    finally:
        con.close()
    assert "pending_refs" in w["a_counts"], w["a_counts"]


def _pending_in(s: Store, part: str) -> Counter:
    return Counter((r[0], r[1], r[2]) for r in s._connect().execute(
        "SELECT s.name, pr.linkage, pr.target_name FROM pending_refs pr "
        "JOIN entities s ON s.id = pr.source_id JOIN partitions p ON p.id = pr.partition_id "
        "WHERE p.name = ?", (part,)).fetchall())


def test_s2_merge_partition_repoints_pending_rows_and_drops_dead_ones_counted(base_bug216_remedy_r1):
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    shared = _write_bug216_remedy_r1(proj, "docs/shared.md", _citer("shared", "missing-s"))
    s = _open(root)
    try:
        with s.with_partition("src"):
            ingest_gmd_paths(s, [shared, _write_bug216_remedy_r1(proj, "docs/src-only.md",
                                                _citer("src-only", "missing-x"))])
            src_pid = s._partition_id
        with s.with_partition("dst"):
            ingest_gmd_paths(s, [shared])            # collides with src's `shared` entities
        con = s._connect()
        con.execute(
            "INSERT INTO pending_refs(partition_id, source_id, linkage, target_name, ref, file, "
            "line, weight, detail, created_at) VALUES (?, 987654321, 'depends-on', 'missing-z', "
            "'missing-z', ?, 9, NULL, 'rel: depends-on -> missing-z', 0)",
            (src_pid, str(proj / "docs" / "gone.md")))
        s._maybe_commit(con)
        res = s.merge_partition("src", "dst")
        got = _pending_in(s, "dst")
        orphans = _orphans(s._connect())
    finally:
        s.close()
    assert got == Counter({("shared#cite", "depends-on", "missing-s"): 1,
                           ("src-only#cite", "depends-on", "missing-x"): 1}), (
        f"dst pending rows after the merge (repointed, deduped on the collided source): {got}")
    assert orphans == 0, "a pending row kept a dead partition or a dead source after the merge"
    assert res.get("pending_refs_dropped") == 1, f"the dead-source row is not counted: {res}"


# ================================================================ M1 / M2


@pytest.fixture
def walk(base_bug216_remedy_r1):
    """A's `#cite` -derives-from-> path-less concept `b-doc` -denotes-> B's doc (the misbound
    row); and X MENTIONS that concept as a plain term (concept side = the term, entity = X)."""
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    a = _write_bug216_remedy_r1(proj, "docs/a.md", _gmd_bug216_remedy_r1("a", "Intro.\n\n## Cite {#cite}\n\nText.\n"))
    b = _write_bug216_remedy_r1(proj, "docs/b.md", _gmd_bug216_remedy_r1("b-doc", "The target.\n"))
    # X shares NO title, tag or body term with B (green-216, 2026-11-14): with the shared
    # `_gmd` title "Fixture document" and tag `t`, X was B's own mention sibling under
    # (mentions, 'Fixture') and reached B's context with no `denotes` at all.
    x = _write_bug216_remedy_r1(proj, "docs/x.md",
               '---\ngmd: "0.1"\nid: x-doc\ntitle: "Zebra quokka"\ntags: [zq]\n---\n\n'
               "# Zebra quokka {#root}\n\nPangolin wombat.\n")
    s = _open(root)
    try:
        ingest_gmd_paths(s, [a, b, x])
        c = s.upsert_entity(kind="concept", name="b-doc")
        cite = s.get_entity("concept", "a#cite").id
        x_doc = s.get_entity("doc", "x-doc").id
        b_doc = s.get_entity("doc", "b-doc").id
        _link_any(s, "derives-from", cite, c)
        _link_any(s, "mentions", c, x_doc)
        _link_any(s, "denotes", c, b_doc)
        return {"root": root, "c": c, "cite": cite, "x": x_doc, "b": b_doc}
    finally:
        s.close()


def _context_ids(w) -> "dict[int, set[str]]":
    """build_context anchored on B's DOC entity: entity id -> the linkages it arrived by."""
    from refmatrix.context import build_context
    s = _open(w["root"])
    try:
        # `doc:` names the doc: a bare `b-doc` resolves to the path-less concept first.
        b = build_context(s, "doc:b-doc", max_entities=200, max_tokens=200_000,
                          grep_backstop=False)
        assert b.anchor is not None and b.anchor.id == w["b"], (
            f"precondition: the bundle must anchor on B's doc, got {b.anchor}")
        out: "dict[int, set[str]]" = {}
        for entries in b.groups.values():
            for en in entries:
                out.setdefault(en.entity.id, set()).add(en.linkage)
        return out
    finally:
        s.close()


def test_m1_build_context_crosses_denotes_for_typed_edges(walk):
    """R9 / M1a: B's context lists A's `#cite` — reached only through the concept that
    denotes B, by its typed `derives-from` in-edge."""
    got = _context_ids(walk)
    assert walk["cite"] in got, f"the typed edge through `denotes` is missing: {got}"


def test_m2_build_context_mention_chain_does_not_cross_denotes(walk):
    """L81 M2: a doc that merely MENTIONS the term concept is not B's neighbour (PageRank folds
    typed edges only; until G30 decides the fold, build_context does the same)."""
    got = _context_ids(walk)
    # `content` is the CONTENT MATCH group: a lexical hit of the ref's own term (X mentions the
    # term `b-doc`), which reaches X with or without `denotes` (measured: still there with the
    # denotes chain switched off). It is not a graph chain, so it is not what M2 is about.
    via = got.get(walk["x"], set()) - {"content"}
    assert not via, f"a plain `mentions` of the denoting concept reached B's context via {via}"


def test_m2_neighbors_of_the_concept_lists_its_raw_denotes_link(walk):
    """L81 M2: `neighbors` keeps listing raw `denotes` links — `rmx neighbors <concept>` names
    the doc the concept denotes. At df092ac `QueryEngine.neighbors` drops `denotes` from its
    linkage list (it only folds the hop through equivalents of the NEXT frontier), so a concept's
    own denotes target is never listed."""
    from refmatrix.graphread import neighbors_payload
    s = _open(walk["root"])
    try:
        out = neighbors_payload(s, "b-doc", depth=1)
    finally:
        s.close()
    assert walk["b"] in {e["id"] for e in out["entities"]}, out


def test_m1_a_compaction_dump_keeps_pending_rows(base_bug216_remedy_r1, monkeypatch):
    """M1b: `dump_catalog_to_log` (the facts.log compaction) emits the pending rows, so a
    rebuild of the compacted log keeps them."""
    monkeypatch.setenv("RMX_LOG", "1")
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    s = _open(root)
    try:
        ingest_gmd_paths(s, [_write_bug216_remedy_r1(proj, "docs/a.md", _citer("a", "missing-m"))])
        want = _pending(s._connect())
        assert [r[4] for r in want] == ["missing-m"], want
        s.dump_catalog_to_log()
        log = s.log_path.read_bytes()
    finally:
        s.close()
    r2 = base_bug216_remedy_r1 / "r" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(r2)
    s = _open(r2)
    try:
        s.log_path.write_bytes(log)
        s.rebuild_index_from_log()
        got = _pending(s._connect())
    finally:
        s.close()
    assert got == want, f"the compacted log lost pending rows: want {dict(want)}, got {dict(got)}"


def test_m1_a_pending_row_whose_source_is_gone_is_dropped_and_counted(base_bug216_remedy_r1):
    """M1c: a pending row whose source was removed by a path that does not run `purge_entity`
    is deleted and counted when its target arrives — never linked from a dead id."""
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    s = _open(root)
    try:
        con = s._connect()
        con.execute(
            "INSERT INTO pending_refs(partition_id, source_id, linkage, target_name, ref, file, "
            "line, weight, detail, created_at) VALUES (?, 987654321, 'depends-on', 'late-doc', "
            "'late-doc', ?, 9, NULL, 'rel: depends-on -> late-doc', 0)",
            (s._partition_id, str(proj / "docs" / "gone.md")))
        s._maybe_commit(con)
        try:
            st = ingest_gmd_paths(s, [_write_bug216_remedy_r1(proj, "docs/late.md", _gmd_bug216_remedy_r1("late-doc"))])
        except Exception as e:          # noqa: BLE001 — a crash is a failure, said plainly
            pytest.fail(f"resolving a dead-source pending row raised {type(e).__name__}: {e}")
        con = s._connect()
        left = con.execute("SELECT count(*) FROM pending_refs").fetchone()[0]
        dead = con.execute("SELECT count(*) FROM entity_links WHERE concept_id = 987654321 "
                           "OR entity_id = 987654321").fetchone()[0]
    finally:
        s.close()
    assert (left, dead) == (0, 0), f"pending rows left {left}, links from the dead id {dead}"
    assert st.pending_dropped == 1, st.report()


# ================================================================ M3


def test_m3_the_watcher_purges_a_deleted_builtin_included_profile(base_bug216_remedy_r1, monkeypatch):
    """No ignore file: the GMD profile is in by the R11 built-in include. Delete it: the
    watcher's delete event must reach `_sync_one`, which purges the doc. At df092ac the include
    sniffs the (gone) file, the hidden-dir rule wins, and the event is dropped."""
    import watchdog.observers as wo
    from watchdog.events import FileDeletedEvent

    from refmatrix.sync import sync_files
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    prof = _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    s = _open(root)
    try:
        sync_files(s, [str(prof)], project_root=proj)
        assert s.get_entity("doc", "project-profile") is not None, "precondition: profile in"
    finally:
        s.close()
    prof.unlink()
    _FakeObserver.instances = []
    monkeypatch.setattr(wo, "Observer", _FakeObserver)
    d = daemon_mod.Daemon(root, watch_root=proj, watch_debounce_ms=50)
    d.store = _open(root)
    try:
        d._start_watcher()
        (handler, _p), = _FakeObserver.instances[0].handlers
        handler.on_deleted(FileDeletedEvent(str(prof)))
        d._watch_stop.set()
        d._watch_thread.join(timeout=30)
        assert not d._watch_thread.is_alive()
        assert d.sync_errors() == [], d.sync_errors()
    finally:
        d.store.close()
    s = _open(root)
    try:
        left = s.get_entity("doc", "project-profile")
        node = s.get_entity("concept", "project-profile#constraints")
    finally:
        s.close()
    assert left is None and node is None, "the deleted profile's doc / node survived the watcher"


def test_m3_guard_a_sync_of_the_deleted_profile_purges_it(base_bug216_remedy_r1):
    """GUARD: `sync_files` naming the deleted path purges it already (ignored -> purge)."""
    from refmatrix.sync import sync_files
    proj = base_bug216_remedy_r1 / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    prof = _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    s = _open(root)
    try:
        sync_files(s, [str(prof)], project_root=proj)
        prof.unlink()
        sync_files(s, [str(prof)], project_root=proj)
        assert s.get_entity("doc", "project-profile") is None
    finally:
        s.close()


# ---- folded from test_bug216_remedy_r2.py: bug-216 remedy r2 RED — bsd-216 r2 at 25ceacd (DIRTY 2B/0S/2M, NO-GO), ruling L94. 

FEEDBACK_FM = "metadata:\n  type: feedback\n"


@pytest.fixture
def base():
    b = Path(rmx_sandbox.short_root("b216q")).resolve()
    # The test's own premise: no `.refmatrix/` anywhere above the mkdtemp root.
    assert not any((p / ".refmatrix").exists() for p in b.parents), b
    yield b
    shutil.rmtree(b)


def _point_cli_at_bug216_remedy_r2(monkeypatch, root: Path) -> None:
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.setattr(cli_mod, "_partition_override", None, raising=False)


def _rows_from(root: Path, under: Path) -> "list[tuple[str, str]]":
    s = _open(root)
    try:
        return sorted((str(k), str(n)) for k, n, p in s._connect().execute(
            "SELECT kind, name, path FROM entities WHERE path IS NOT NULL").fetchall()
            if str(Path(p).resolve()).startswith(str(under) + "/"))
    finally:
        s.close()


def _files_from(root: Path, under: Path) -> "set[str]":
    """The files under `under` that own at least one entity (the 'file count' L94 compares)."""
    s = _open(root)
    try:
        return {Path(p).resolve().relative_to(under).as_posix() for (p,) in s._connect().execute(
            "SELECT DISTINCT path FROM entities WHERE path IS NOT NULL").fetchall()
            if str(Path(p).resolve()).startswith(str(under) + "/")}
    finally:
        s.close()


# ================================================================ B1-r2 (i)


@pytest.fixture
def outside_memdir(base, monkeypatch):
    """r1's repro shape: the store's project at `<base>/github/proj`, the memdir at
    `<base>/home/.claude/projects/x/memory` — OUTSIDE the project, as Claude Code puts it, and
    with no `.refmatrix/` above it (the global store at `~` is what hid this on the workstation)."""
    proj = base / "github" / "proj"
    _write_bug216_remedy_r1(proj, "docs/d.md", _gmd_bug216_remedy_r1("d"))
    mem = base / "home" / ".claude" / "projects" / "x" / "memory"
    _write_bug216_remedy_r1(mem, "feedback_a.md", _gmd_bug216_remedy_r1("feedback_a", extra_fm=FEEDBACK_FM))
    _write_bug216_remedy_r1(mem, "feedback/feedback_b.md", _gmd_bug216_remedy_r1("feedback_b", extra_fm=FEEDBACK_FM))
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    _point_cli_at_bug216_remedy_r2(monkeypatch, root)
    assert not any((p / ".refmatrix").exists() for p in mem.parents if p != proj)
    return {"proj": proj, "root": root, "mem": mem}


def test_b1r2_ingest_path_of_an_outside_memdir_stores_no_doc_rows(outside_memdir):
    """`ingest_path(store, <memdir>)` — the op `rmx ingest <memdir>` and MCP `rmx_ingest` run.
    Judged on its absolute path, every file carries `.claude`."""
    from refmatrix.ingest import ingest_path
    o = outside_memdir
    s = _open(o["root"])
    try:
        ingest_path(s, o["mem"])
    finally:
        s.close()
    docs = [r for r in _rows_from(o["root"], o["mem"]) if r[0] == "doc"]
    assert docs == [], f"an outside memdir landed kind=doc rows: {docs}"


def test_b1r2_cli_ingest_of_an_outside_memdir_stores_no_doc_rows(outside_memdir):
    o = outside_memdir
    r = CliRunner().invoke(cli_mod.main, ["ingest", str(o["mem"])], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    docs = [x for x in _rows_from(o["root"], o["mem"]) if x[0] == "doc"]
    assert docs == [], f"`rmx ingest <outside memdir>` landed kind=doc rows: {docs}"


# ================================================================ B1-r2 (ii)

_OLD_INGEST = """
import sys
sys.path.insert(0, sys.argv[1])
import refmatrix
assert refmatrix.__file__.startswith(sys.argv[1]), refmatrix.__file__
from pathlib import Path
from refmatrix.store import Store
from refmatrix.ingest import ingest_path
s = Store(Path(sys.argv[2]))
s.init()
try:
    ingest_path(s, Path(sys.argv[3]))
finally:
    s.close()
"""


def _foreign_layout(home: Path) -> dict:
    """`<home>/.refmatrix/.refmatrix_ignore` lists `claude_tools` (the global store's spec on
    the workstation lists `Library`, `refmatrix`, `claude_tools`); this store's project is
    `<home>/github/proj`; the target is `<home>/claude_tools/gmd`, outside the project."""
    (home / ".refmatrix").mkdir(parents=True)
    (home / ".refmatrix" / ".refmatrix_ignore").write_text("Library\nrefmatrix\nclaude_tools\n")
    proj = home / "github" / "proj"
    _write_bug216_remedy_r1(proj, "docs/d.md", _gmd_bug216_remedy_r1("d"))
    tree = home / "claude_tools" / "gmd"
    _write_bug216_remedy_r1(tree, "SPEC.md", _gmd_bug216_remedy_r1("gmd-spec", "The GMD spec.\n"))
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    return {"proj": proj, "root": root, "tree": tree}


def test_b1r2_an_outside_tree_is_not_judged_by_a_foreign_stores_spec(base):
    new = _foreign_layout(base / "new" / "home")
    old = _foreign_layout(base / "old" / "home")
    p = subprocess.run([sys.executable, "-c", _OLD_INGEST, str(_old_src_bug216_remedy_r1(base)),
                        str(old["root"]), str(old["tree"])],
                       capture_output=True, text=True, env=dict(os.environ), timeout=600)
    assert p.returncode == 0, p.stdout + p.stderr
    want = _files_from(old["root"], old["tree"])
    assert want, "precondition: 758bca1 ingests the outside tree's doc (bsd r2 measured 1 file)"
    from refmatrix.ingest import ingest_path
    s = _open(new["root"])
    try:
        ingest_path(s, new["tree"])
    finally:
        s.close()
    got = _files_from(new["root"], new["tree"])
    assert got == want, (
        f"the outside tree was judged by the PARENT store's spec (`claude_tools`): 758bca1 "
        f"ingested files {sorted(want)}, this code {sorted(got)}")


# ================================================================ B2 — merge_slots fresh-id move


def _slot_pair(base: Path) -> dict:
    """Two slots diverged from ONE copy (the bug-216 S2 shape): each later wrote a new MEMORY,
    so both allocated the same next id for different (kind, name). B wrote after A (newer)."""
    a_root = base / "A" / "proj" / ".refmatrix"
    b_root = base / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    s = _open(a_root)
    try:
        topic = s.add_concept("topic")
    finally:
        s.close()
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    s = _open(a_root)
    try:
        a_id = s.add_memory("mem-a", "BODY OF A", mtype="feedback")
    finally:
        s.close()
    s = _open(b_root)
    try:
        b_id = s.add_memory("mem-b", "BODY OF B", mtype="feedback")
        # a linkage only B has: its fragment row is copied from B as-is by step 12
        try:
            s.get_linkage_id("zz-b-only")
        except KeyError:
            s.add_linkage_type("zz-b-only", directed=True, description="bug-216 r2 fixture")
        s.link("zz-b-only", topic, b_id)
        s.flush_fragments()
    finally:
        s.close()
    assert a_id == b_id, f"precondition: the two new memories share an id ({a_id} vs {b_id})"
    return {"a": a_root / "catalog.duckdb", "b": b_root / "catalog.duckdb", "id": a_id,
            "topic": topic, "target": base / "T" / "catalog.duckdb"}


def _merge(pair: dict) -> dict:
    from refmatrix.replica_merge import merge_slots
    pair["target"].parent.mkdir(parents=True, exist_ok=True)
    return merge_slots(pair["a"], pair["b"], pair["target"])


def _bodies(target: Path) -> dict:
    con = duckdb.connect(str(target), read_only=True)
    try:
        return {str(n): (int(i), str(c)) for i, n, c in con.execute(
            "SELECT e.id, e.name, mc.content FROM entities e "
            "JOIN memory_content mc ON mc.entity_id = e.id WHERE e.kind = 'memory'").fetchall()}
    finally:
        con.close()


def test_b2a_a_fresh_id_move_keeps_each_memory_its_own_body(base):
    pair = _slot_pair(base)
    _merge(pair)
    got = _bodies(pair["target"])
    assert {n: c for n, (_i, c) in got.items()} == {"mem-a": "BODY OF A", "mem-b": "BODY OF B"}, (
        f"merged memory bodies: {got}")
    assert got["mem-a"][0] == pair["id"] and got["mem-b"][0] != pair["id"], got


def test_b2b_b_only_fragment_rows_follow_the_moved_id(base):
    """`zz-b-only` exists only in B, so step 12 copies B's fragment row verbatim. Its bit for
    mem-b must sit on mem-b's FRESH id; at the old id it names mem-a."""
    pair = _slot_pair(base)
    _merge(pair)
    new_id = _bodies(pair["target"])["mem-b"][0]
    probe = base / "P" / "proj" / ".refmatrix"
    probe.mkdir(parents=True)
    shutil.copy2(pair["target"], probe / "catalog.duckdb")
    s = Store(probe)
    s.init()
    try:
        with s.with_partition("proj"):
            bm = set(s.load_bitmap("zz-b-only", pair["topic"]))
    finally:
        s.close()
    assert new_id in bm and pair["id"] not in bm, (
        f"zz-b-only[topic] = {sorted(bm)}: mem-b moved {pair['id']} -> {new_id}; the bit must "
        f"follow it (a bit at {pair['id']} now names mem-a)")


def test_b2c_the_moved_ids_are_reported_apart_from_the_loser_count(base):
    pair = _slot_pair(base)
    res = _merge(pair)
    new_id = _bodies(pair["target"])["mem-b"][0]
    moved = res.get("fresh_moved", (res.get("remap") or {}).get("fresh_moved"))
    assert moved is not None and [list(m) for m in moved] == [[pair["id"], new_id]], (
        f"the merge must name the moved ids (to re-embed them): {res.get('remap')}")
    assert res["remap"]["b_loser_count"] == 0, (
        f"b_loser_count folds the moves into the name-losers: {res['remap']}")


def test_b2d_pin_merge_refused_past_the_headroom_leaves_no_target(base, monkeypatch):
    """PIN (green at 25ceacd — bsd r2: loud, but no test drove it). Two fresh-id collisions
    against a headroom of 1: `MergeRefused`, and no target file."""
    import refmatrix.replica_merge as rm
    a_root = base / "A" / "proj" / ".refmatrix"
    b_root = base / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    for root, side in ((a_root, "a"), (b_root, "b")):
        s = _open(root)
        try:
            for k in range(2):
                s.add_memory(f"mem-{side}{k}", f"body {side}{k}")
        finally:
            s.close()
    monkeypatch.setattr(rm, "REMAP_HEADROOM", 1)
    target = base / "T" / "catalog.duckdb"
    target.parent.mkdir()
    with pytest.raises(rm.MergeRefused):
        rm.merge_slots(a_root / "catalog.duckdb", b_root / "catalog.duckdb", target)
    assert not target.exists(), "a refused merge left a target file"


def test_b2d_pin_the_replica_merge_op_refuses_loudly_and_unlinks_the_target(base, monkeypatch):
    """PIN, the op half: `_op_replica_merge` (the `rmx replica merge` path) answers the refusal
    with ok:False naming it, leaves no merge target, and reopens the writer on slot A."""
    import refmatrix.replica_merge as rm
    from refmatrix import daemon as dm
    a_root = base / "A" / "proj" / ".refmatrix"
    b_root = base / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    for root, side in ((a_root, "a"), (b_root, "b")):
        s = _open(root)
        try:
            for k in range(2):
                s.add_memory(f"mem-{side}{k}", f"body {side}{k}")
        finally:
            s.close()
    droot = base / "D" / "proj" / ".refmatrix"
    droot.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", droot / "catalog.A.duckdb")
    shutil.copy2(b_root / "catalog.duckdb", droot / "catalog.B.duckdb")
    (droot / "active").write_text("A")
    monkeypatch.setattr(rm, "REMAP_HEADROOM", 1)
    d = dm.Daemon(droot, partition="proj")
    d._log = lambda msg: None
    d.store = Store(droot, partition="proj")
    d.store.init()
    d.store._connect()
    try:
        r = dm._op_replica_merge(d, {"dry_run": False})
        assert r.get("ok") is False and "MergeRefused" in str(r.get("error")), r
        assert not (droot / "catalog.merge.tmp.duckdb").exists(), "the refused target was left"
        assert d.store is not None and d.store.db_path.name == "catalog.A.duckdb", (
            "the writer was not reopened on slot A after the refusal")
    finally:
        if d.store is not None:
            d.store.close()


def _seed(path: Path, rows) -> None:
    con = duckdb.connect(str(path))
    try:
        for eid, name, upd in rows:
            con.execute(
                "INSERT INTO entities(id, partition_id, kind, name, created_at, updated_at) "
                "VALUES (?, (SELECT min(id) FROM partitions), 'doc', ?, 1.0, ?)",
                [eid, name, upd])
    finally:
        con.close()


def test_b2e_a_name_loser_id_held_by_a_different_a_entity_merges(base):
    """Shape 4 of bsd r2 #b2: `shared` is id 101 in A (newer, wins) and id 100 in B, so B's 100
    is a name-loser remapped to 101 — while A holds a DIFFERENT entity, `a-x`, at 100. The
    entity UPDATE (it excludes only the fresh moves) writes B's `shared` row over `a-x` and dies
    on the unique (partition, kind, name) key. Expected: both of A's entities, untouched."""
    from refmatrix.replica_merge import merge_slots
    a_root = base / "A" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    a = a_root / "catalog.duckdb"
    b = base / "B" / "catalog.duckdb"
    b.parent.mkdir()
    shutil.copy2(a, b)
    _seed(a, [(100, "a-x", 1.0), (101, "shared", 9.0)])
    _seed(b, [(100, "shared", 5.0)])
    target = base / "T" / "catalog.duckdb"
    target.parent.mkdir()
    try:
        merge_slots(a, b, target)
    except Exception as e:  # noqa: BLE001 — the crash is the defect; said plainly
        pytest.fail(f"merge_slots died on a name-loser id held by another A entity: "
                    f"{type(e).__name__}: {str(e)[:300]}")
    con = duckdb.connect(str(target), read_only=True)
    try:
        got = sorted((int(i), str(n)) for i, n in con.execute(
            "SELECT id, name FROM entities WHERE name IN ('a-x', 'shared')").fetchall())
    finally:
        con.close()
    assert got == [(100, "a-x"), (101, "shared")], f"merged entities: {got}"


# ================================================================ M1-r2


def test_m1r2_removing_the_profiles_frontmatter_purges_it_on_the_next_watcher_event(base,
                                                                                   monkeypatch):
    """No ignore file: the GMD profile is in by R11. Its author removes the frontmatter and
    keeps the file. The watcher's modify event must reach `_sync_one` (is_relevant True for a
    BUILTIN_INCLUDES path, whatever its content), which purges the now-ignored path. At
    25ceacd the include needs `is_gmd_file`, the hidden-dir rule wins, and the event is dropped."""
    import watchdog.observers as wo
    from watchdog.events import FileModifiedEvent

    from refmatrix import daemon as daemon_mod
    from refmatrix.sync import sync_files
    proj = base / "proj"
    root = proj / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    prof = _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", PROFILE_MD_bug216_remedy_r1)
    s = _open(root)
    try:
        sync_files(s, [str(prof)], project_root=proj)
        assert s.get_entity("doc", "project-profile") is not None, "precondition: profile in"
    finally:
        s.close()
    prof.write_text("# Project profile\n\nPlain markdown now, no frontmatter.\n")
    t = prof.stat().st_mtime + 10
    os.utime(prof, (t, t))
    _FakeObserver.instances = []
    monkeypatch.setattr(wo, "Observer", _FakeObserver)
    d = daemon_mod.Daemon(root, watch_root=proj, watch_debounce_ms=50)
    d.store = _open(root)
    try:
        d._start_watcher()
        (handler, _p), = _FakeObserver.instances[0].handlers
        handler.on_modified(FileModifiedEvent(str(prof)))
        d._watch_stop.set()
        d._watch_thread.join(timeout=30)
        assert not d._watch_thread.is_alive()
        assert d.sync_errors() == [], d.sync_errors()
    finally:
        d.store.close()
    s = _open(root)
    try:
        left = s.get_entity("doc", "project-profile")
    finally:
        s.close()
    assert left is None, "the profile lost its frontmatter but its doc survived the watcher"


def test_m1r2_watch_is_relevant_for_a_builtin_include_path_whatever_its_content(base):
    from refmatrix.watch import is_relevant
    proj = base / "proj"
    prof = _write_bug216_remedy_r1(proj, ".claude/PROJECT_PROFILE.md", "# Plain\n\nNo frontmatter.\n")
    assert is_relevant(prof, proj) is True, (
        "a BUILTIN_INCLUDES path must reach `_sync_one`, which decides include vs purge")


# ---- folded from test_bug216_remedy_r3.py: bug-216 remedy r3 RED — bsd-216 r3 at bff34c1 (DIRTY 0B/1S/3M), ruling L97. 

TERM = "zebrafinch"


@pytest.fixture
def base_bug216_remedy_r3():
    b = Path(rmx_sandbox.short_root("b216s")).resolve()
    yield b
    shutil.rmtree(b)


def _diverged(base_bug216_remedy_r3: Path) -> "tuple[Path, Path]":
    """(A_root, B_root): stores at `<X>/proj/.refmatrix` (partition `proj`), B a file copy of A."""
    a_root = base_bug216_remedy_r3 / "A" / "proj" / ".refmatrix"
    b_root = base_bug216_remedy_r3 / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    return a_root, b_root


def _copy_slot(a_root: Path, b_root: Path) -> None:
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")


def _merge_bug216_remedy_r3(a_root: Path, b_root: Path, target: Path) -> dict:
    from refmatrix.replica_merge import merge_slots
    target.parent.mkdir(parents=True, exist_ok=True)
    return merge_slots(a_root / "catalog.duckdb", b_root / "catalog.duckdb", target)


def _store_on(target: Path, base_bug216_remedy_r3: Path, name: str) -> Store:
    """A Store over a COPY of a merged catalog (read-only use)."""
    root = base_bug216_remedy_r3 / name / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    shutil.copy2(target, root / "catalog.duckdb")
    s = Store(root)
    s.init()
    return s


# ================================================================ S1


def _term_slots(base_bug216_remedy_r3: Path) -> dict:
    """bsd's probe: a base doc d0 mentions the term; after the copy, A adds `adoc` and B adds
    `bdoc`, each mentioning it, so the new entities collide on id and B's are moved. Both slots
    hold the `(proj, mentions)` fragment row."""
    a_root, b_root = _diverged(base_bug216_remedy_r3)
    src = base_bug216_remedy_r3 / "docs"
    d0 = _write_bug216_remedy_r1(src, "d0.md", _gmd_bug216_remedy_r1("d0", f"The {TERM} sings.\n"))
    s = _open(a_root)
    try:
        ingest_gmd_paths(s, [d0])
        s.flush_fragments()
    finally:
        s.close()
    _copy_slot(a_root, b_root)
    for root, doc in ((a_root, "adoc"), (b_root, "bdoc")):
        p = _write_bug216_remedy_r1(src, f"{doc}.md", _gmd_bug216_remedy_r1(doc, f"Another {TERM} here.\n"))
        s = _open(root)
        try:
            ingest_gmd_paths(s, [p])
            s.flush_fragments()
        finally:
            s.close()
    return {"a": a_root, "b": b_root}


def _term_state(s: Store) -> dict:
    """The term concept's `mentions` bitmap and its `entity_links` set, by entity id."""
    e = s.get_entity("concept", TERM)
    assert e is not None, f"no `{TERM}` concept"
    lid = s.get_linkage_id("mentions")
    links = {int(r[0]) for r in s._connect().execute(
        "SELECT entity_id FROM entity_links WHERE linkage_id=? AND concept_id=?",
        (lid, e.id)).fetchall()}
    with s.with_partition("proj"):
        bm = {int(x) for x in s.load_bitmap("mentions", e.id)}
    names = {int(i): str(n) for i, n in s._connect().execute(
        "SELECT id, name FROM entities").fetchall()}
    return {"links": links, "bits": bm, "names": names}


def test_s1_a_shared_fragment_row_keeps_b_bits_on_their_remapped_ids(base_bug216_remedy_r3):
    sl = _term_slots(base_bug216_remedy_r3)
    sa = _open(sl["a"])
    try:
        a_before = _term_state(sa)
    finally:
        sa.close()
    res = _merge_bug216_remedy_r3(sl["a"], sl["b"], base_bug216_remedy_r3 / "T" / "catalog.duckdb")
    moved = {int(o): int(n) for o, n in (res.get("fresh_moved") or [])}
    assert moved, f"precondition: the fixture must produce fresh moves: {res.get('remap')}"
    s = _store_on(base_bug216_remedy_r3 / "T" / "catalog.duckdb", base_bug216_remedy_r3, "probe")
    try:
        st = _term_state(s)
    finally:
        s.close()
    nm = lambda ids: sorted(st["names"].get(i, f"<{i}>") for i in ids)  # noqa: E731
    assert {"adoc#root", "bdoc#root", "d0#root"} <= set(nm(st["links"])), nm(st["links"])
    assert st["bits"] == st["links"], (
        f"`mentions`[{TERM}] bitmap {nm(st['bits'])} != its entity_links {nm(st['links'])} — "
        f"B's bits in a row A also holds were dropped")
    assert a_before["bits"] <= st["bits"], "A's own bits changed in the merged row"
    bdoc_root = next(i for i, n in st["names"].items() if n == "bdoc#root")
    assert bdoc_root in moved.values() and bdoc_root in st["bits"], (
        f"bdoc#root (id {bdoc_root}) must be in the bitmap at its fresh id; moved={moved}")


# ================================================================ M1 / M2


def _memory_slots(base_bug216_remedy_r3: Path, n_moves: int = 2) -> dict:
    """Both slots diverge from one copy that already holds an embedded memory (`keep`), then
    each writes `n_moves` new memories: same ids, different names, so B's are moved. Every
    entity is marked embedded in its slot (the state a live store is in after `rmx embed`)."""
    a_root, b_root = _diverged(base_bug216_remedy_r3)
    s = _open(a_root)
    try:
        keep = s.add_memory("keep", "an unmoved, embedded memory")
    finally:
        s.close()
    _copy_slot(a_root, b_root)
    ids = {}
    for root, side in ((a_root, "a"), (b_root, "b")):
        s = _open(root)
        try:
            ids[side] = [s.add_memory(f"mem-{side}{k}", f"body {side}{k}")
                         for k in range(n_moves)]
            con = s._connect()
            con.execute("UPDATE entities SET vectors_updated_at = updated_at + 1, "
                        "vectors_partition = 'proj'")
            s._maybe_commit(con)
        finally:
            s.close()
    assert ids["a"] == ids["b"], f"precondition: colliding ids {ids}"
    return {"a": a_root, "b": b_root, "ids": ids["a"], "keep": keep}


def test_m2_both_ids_of_every_move_are_requeued_for_embedding(base_bug216_remedy_r3):
    m = _memory_slots(base_bug216_remedy_r3)
    res = _merge_bug216_remedy_r3(m["a"], m["b"], base_bug216_remedy_r3 / "T" / "catalog.duckdb")
    moved = [(int(o), int(n)) for o, n in (res.get("fresh_moved") or [])]
    assert sorted(o for o, _n in moved) == sorted(m["ids"]), f"precondition: {moved}"
    s = _store_on(base_bug216_remedy_r3 / "T" / "catalog.duckdb", base_bug216_remedy_r3, "probe")
    try:
        with s.with_partition("proj"):
            pending = {int(r[0]) for r in s.pending_embeddings()}
    finally:
        s.close()
    want = {i for pair in moved for i in pair}
    assert want <= pending, (
        f"moved ids not re-queued for embedding: missing {sorted(want - pending)}")
    assert m["keep"] not in pending, "an unmoved, embedded entity was re-queued"


DIM = 4


def _op_daemon(base_bug216_remedy_r3: Path, m: dict):
    from refmatrix import daemon as dm
    droot = base_bug216_remedy_r3 / "D" / "proj" / ".refmatrix"
    droot.mkdir(parents=True)
    shutil.copy2(m["a"] / "catalog.duckdb", droot / "catalog.A.duckdb")
    shutil.copy2(m["b"] / "catalog.duckdb", droot / "catalog.B.duckdb")
    (droot / "active").write_text("A")
    d = dm.Daemon(droot, partition="proj")
    d._log = lambda msg: None
    d.store = Store(droot, partition="proj")
    d.store.init()
    d.store._connect()
    return d, droot


def test_m1_the_merge_deletes_the_vectors_of_both_ids_of_every_move_in_one_batch(base_bug216_remedy_r3,
                                                                               monkeypatch):
    import lance

    from refmatrix import daemon as dm
    from refmatrix.vectors import LanceVectorStore
    m = _memory_slots(base_bug216_remedy_r3, n_moves=2)
    d, droot = _op_daemon(base_bug216_remedy_r3, m)
    fresh_guess = list(range(max(m["ids"]) + 1, max(m["ids"]) + 1 + len(m["ids"])))
    seeded = sorted(set(m["ids"]) | {m["keep"]} | set(fresh_guess))
    vs = LanceVectorStore(droot / "vectors", partition="proj", dim=DIM)
    vs.upsert_vectors(seeded, np.ones((len(seeded), DIM), dtype="float32"), kind="memory")
    calls: list = []
    real = lance.LanceDataset.delete

    def counting(self, *a, **k):                       # pass-through spy on the library
        calls.append((str(getattr(self, "uri", "")), a, k))
        return real(self, *a, **k)
    monkeypatch.setattr(lance.LanceDataset, "delete", counting)
    try:
        r = dm._op_replica_merge(d, {"dry_run": False})
    finally:
        if d.store is not None:
            d.store.close()
    assert r.get("ok") is True, r
    moved = [(int(o), int(n)) for o, n in (r.get("fresh_moved") or [])]
    assert sorted(o for o, _n in moved) == sorted(m["ids"]), f"precondition: {moved}"
    both = sorted({i for pair in moved for i in pair})
    got_ids, _mat = LanceVectorStore(droot / "vectors", partition="proj", dim=0).read_vectors(
        kind="memory", ids=both)
    assert got_ids == [], (
        f"Lance rows of moved ids survive the merge: {sorted(got_ids)} (a dense read returns "
        f"A's entity for B's text until the re-embed)")
    kept, _ = LanceVectorStore(droot / "vectors", partition="proj", dim=0).read_vectors(
        kind="memory", ids=[m["keep"]])
    assert kept == [m["keep"]], "the merge deleted an unmoved entity's vector"
    memory_deletes = [c for c in calls if "memory.lance" in c[0]]
    assert len(memory_deletes) == 1, (
        f"{len(memory_deletes)} Lance delete call(s) on the (proj, memory) table for "
        f"{len(both)} ids: the delete must be ONE batched call per (partition, kind) table "
        f"(bug-085)")


# ---- folded from test_bug216_remedy_r4.py: bug-216 remedy r4 RED — bsd-216 r4 at dfbaa2d (DIRTY 1B/0S/2M, NO-GO), ruling L99. 

@pytest.fixture
def base_bug216_remedy_r4():
    b = Path(rmx_sandbox.short_root("b216t")).resolve()
    yield b
    for p in b.rglob("*"):                          # undo any read-only fixture dirs
        if p.is_dir():
            os.chmod(p, 0o755)
    shutil.rmtree(b)


# ---------------------------------------------------------------- catalog readers


def _fragment_pairs(con) -> "dict[tuple[int, str], set[tuple[int, int]]]":
    out: dict = {}
    for pid, linkage, blob in con.execute(
            "SELECT partition_id, linkage, blob FROM bitmap_fragments").fetchall():
        out[(int(pid), str(linkage))] = {(b >> _CONCEPT_SHIFT, b & _ENTITY_MASK)
                                         for b in BitMap64.deserialize(bytes(blob))}
    return out


def _link_pairs(con) -> "dict[tuple[int, str], set[tuple[int, int]]]":
    out: dict = {}
    for pid, linkage, c, e in con.execute(
            "SELECT en.partition_id, lt.name, el.concept_id, el.entity_id FROM entity_links el "
            "JOIN linkage_types lt ON lt.id = el.linkage_id "
            "JOIN entities en ON en.id = el.entity_id").fetchall():
        out.setdefault((int(pid), str(linkage)), set()).add((int(c), int(e)))
    return out


def _assert_fragments_equal_links(path: Path, what: str) -> None:
    con = duckdb.connect(str(path), read_only=True)
    try:
        frags, links = _fragment_pairs(con), _link_pairs(con)
        names = {int(i): str(n) for i, n in con.execute(
            "SELECT id, name FROM entities").fetchall()}
    finally:
        con.close()
    nm = lambda ps: sorted((names.get(c, f"<{c}>"), names.get(e, f"<{e}>")) for c, e in ps)  # noqa: E731
    bad = {}
    for key in sorted(set(frags) | set(links)):
        f, ln = frags.get(key, set()), links.get(key, set())
        if f != ln:
            bad[key] = {"bits_not_links": nm(f - ln), "links_not_bits": nm(ln - f)}
    assert not bad, f"{what}: fragment bits differ from entity_links: {bad}"


def _memories(path: Path) -> "dict[str, tuple[int, str]]":
    con = duckdb.connect(str(path), read_only=True)
    try:
        return {str(n): (int(i), str(c)) for i, n, c in con.execute(
            "SELECT e.id, e.name, mc.content FROM entities e "
            "JOIN memory_content mc ON mc.entity_id = e.id WHERE e.kind = 'memory'").fetchall()}
    finally:
        con.close()


def _named(path: Path, sql: str) -> list:
    con = duckdb.connect(str(path), read_only=True)
    try:
        names = {int(i): str(n) for i, n in con.execute(
            "SELECT id, name FROM entities").fetchall()}
        return sorted(tuple(names.get(int(x), f"<{x}>") if isinstance(x, int) else x for x in r)
                      for r in con.execute(sql).fetchall())
    finally:
        con.close()


# ---------------------------------------------------------------- slot builders


def _slot_roots(base_bug216_remedy_r4: Path) -> "tuple[Path, Path]":
    a_root = base_bug216_remedy_r4 / "A" / "proj" / ".refmatrix"
    b_root = base_bug216_remedy_r4 / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    s = _open(a_root)
    try:
        s.add_concept("topicx")
        try:
            s.get_linkage_id("related-to")
        except KeyError:
            s.add_linkage_type("related-to", directed=True)
    finally:
        s.close()
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    return a_root, b_root


def _link_shared(s: Store, shared: int, *, file: str) -> None:
    """A-shared's own graph: `shared related-to topicx` with evidence, and a pending ref."""
    topic = s.get_entity("concept", "topicx").id
    s.link("related-to", shared, topic)
    s.add_evidence("related-to", shared, topic, file=file, line=7,
                   detail="rel: related-to -> topicx")
    s.add_pending_ref(shared, "depends-on", "missing-doc", ref="missing-doc", file=file, line=9)
    s.flush_fragments()


def _merge_bug216_remedy_r4(a_root: Path, b_root: Path, target: Path) -> dict:
    from refmatrix.replica_merge import merge_slots
    target.parent.mkdir(parents=True, exist_ok=True)
    return merge_slots(a_root / "catalog.duckdb", b_root / "catalog.duckdb", target)


# ================================================================ B1a


def test_b1a_an_a_losers_bits_follow_it_and_never_name_the_b_entity_at_its_old_id(base_bug216_remedy_r4):
    a_root, b_root = _slot_roots(base_bug216_remedy_r4)
    s = _open(a_root)
    try:
        a_shared = s.add_memory("shared", "SHARED A")
        _link_shared(s, a_shared, file=str(base_bug216_remedy_r4 / "a.md"))
    finally:
        s.close()
    s = _open(b_root)
    try:
        b1 = s.add_memory("b1", "B ONE")
        s.add_memory("b-two", "B TWO")
        b_shared = s.add_memory("shared", "SHARED B (newer)")
        s.flush_fragments()
    finally:
        s.close()
    assert b1 == a_shared and b_shared != a_shared, (
        f"precondition: B's b1 holds A-shared's id ({a_shared}); B's shared is {b_shared}")
    for root in (a_root, b_root):
        _assert_fragments_equal_links(root / "catalog.duckdb", f"precondition {root.parent.parent.name}")
    target = base_bug216_remedy_r4 / "T" / "catalog.duckdb"
    res = _merge_bug216_remedy_r4(a_root, b_root, target)
    assert res["remap"]["a_loser_count"] == 1, f"precondition: A's shared loses: {res['remap']}"
    _assert_fragments_equal_links(target, "merged catalog")
    links = _named(target, "SELECT el.concept_id, lt.name, el.entity_id FROM entity_links el "
                           "JOIN linkage_types lt ON lt.id = el.linkage_id "
                           "WHERE lt.name = 'related-to'")
    assert links == [("shared", "related-to", "topicx")], links


# ================================================================ B1b


def test_b1b_an_a_loser_is_chained_through_the_fresh_move_and_no_a_entity_inherits_it(base_bug216_remedy_r4):
    a_root, b_root = _slot_roots(base_bug216_remedy_r4)
    s = _open(a_root)
    try:
        only_a = s.add_memory("only-a", "ONLY A")
        a_shared = s.add_memory("shared", "SHARED A")
        _link_shared(s, a_shared, file=str(base_bug216_remedy_r4 / "a.md"))
    finally:
        s.close()
    s = _open(b_root)
    try:
        b_shared = s.add_memory("shared", "SHARED B (newer)")
        s.flush_fragments()
    finally:
        s.close()
    assert b_shared == only_a and a_shared != b_shared, (
        f"precondition (bsd's 4 -> 3 -> 5): B's shared {b_shared} must sit at only-a's id "
        f"{only_a}; A's shared {a_shared}")
    target = base_bug216_remedy_r4 / "T" / "catalog.duckdb"
    res = _merge_bug216_remedy_r4(a_root, b_root, target)
    moved = {int(o): int(n) for o, n in (res.get("fresh_moved") or [])}
    assert b_shared in moved, f"precondition: B's shared is moved: {res.get('fresh_moved')}"
    final = moved[b_shared]
    # Every table the chain gap reaches, checked and reported together.
    got = {
        "memory_content": _memories(target),
        "entity_links": _named(target, "SELECT el.concept_id, lt.name, el.entity_id "
                                       "FROM entity_links el JOIN linkage_types lt "
                                       "ON lt.id = el.linkage_id WHERE lt.name = 'related-to'"),
        "linkage_evidence": _named(target, "SELECT le.concept_id, le.entity_id, "
                                           "CAST(le.line AS VARCHAR) "
                                           "FROM linkage_evidence le JOIN linkage_types lt "
                                           "ON lt.id = le.linkage_id "
                                           "WHERE lt.name = 'related-to'"),
        "pending_refs": _named(target, "SELECT source_id, target_name FROM pending_refs"),
    }
    want = {
        "memory_content": {"only-a": (only_a, "ONLY A"), "shared": (final, "SHARED B (newer)")},
        "entity_links": [("shared", "related-to", "topicx")],
        "linkage_evidence": [("shared", "topicx", "7")],
        "pending_refs": [("shared", "missing-doc")],
    }
    got["memory_content"] = {k: v for k, v in got["memory_content"].items()
                             if k in ("only-a", "shared")}
    wrong = {t: {"want": want[t], "got": got[t]} for t in want if got[t] != want[t]}
    assert not wrong, (
        f"A's loser (`shared`, {a_shared}) -> B's `shared` ({b_shared}) -> moved to {final}; "
        f"tables that followed the stale remap_a onto `only-a` ({only_a}): {wrong}")
    _assert_fragments_equal_links(target, "merged catalog")


# ================================================================ M2 / M1 (the op)


def _seed_vectors(droot: Path, ids) -> None:
    from refmatrix.vectors import LanceVectorStore
    ids = sorted(ids)
    LanceVectorStore(droot / "vectors", partition="proj", dim=DIM).upsert_vectors(
        ids, np.ones((len(ids), DIM), dtype="float32"), kind="memory")


def _vector_ids(droot: Path) -> "set[int]":
    from refmatrix.vectors import LanceVectorStore
    ids, _ = LanceVectorStore(droot / "vectors", partition="proj", dim=0).read_vectors(
        kind="memory")
    return set(ids)


def _read_only_tree(p: Path) -> None:
    for q in [p, *p.rglob("*")]:
        mode = q.stat().st_mode
        os.chmod(q, (mode | stat.S_IRUSR | (stat.S_IXUSR if q.is_dir() else 0))
                 & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


@pytest.fixture
def op_env(base_bug216_remedy_r4):
    m = _memory_slots(base_bug216_remedy_r4, n_moves=2)
    d, droot = _op_daemon(base_bug216_remedy_r4, m)
    yield {"m": m, "d": d, "droot": droot}
    if d.store is not None:
        d.store.close()


def test_m2_a_failed_vector_delete_is_named_and_the_merge_stays_committed(op_env):
    from refmatrix import daemon as dm
    m, d, droot = op_env["m"], op_env["d"], op_env["droot"]
    _seed_vectors(droot, m["ids"] + [m["keep"]])
    table = droot / "vectors" / "proj" / "memory.lance"
    _read_only_tree(table)
    probe = table / "_rmx_write_probe"
    try:
        probe.write_text("x")
        probe.unlink()
        pytest.fail("precondition: the read-only Lance table dir is still writable "
                    "(running as root?)")
    except PermissionError:
        pass
    r = dm._op_replica_merge(d, {"dry_run": False})
    assert r.get("ok") is True, f"a vector-delete failure must not fail the merge: {r}"
    err = str(r.get("vector_delete_error") or "")
    assert err and "committed" in err and "memory.lance" in err, (
        f"the reply must say the merge is committed and name the table: {r}")
    # read through the reopened writer: a second connection to the slot from this process
    # would be refused by DuckDB (different configuration)
    assert d.store is not None and d.store.db_path.name == "catalog.A.duckdb", d.store
    names = {str(n) for (n,) in d.store._connect().execute(
        "SELECT name FROM entities WHERE kind = 'memory'").fetchall()}
    assert {"mem-a0", "mem-a1", "mem-b0", "mem-b1", "keep"} <= names, (
        f"the merged catalog is not installed on slot A: {names}")


@pytest.mark.parametrize("as_json", [False, True], ids=["text", "json"])
def test_m2_rmx_replica_merge_exits_1_after_printing_on_a_vector_delete_failure(op_env,
                                                                               monkeypatch,
                                                                               as_json):
    """`rmx replica merge --yes [--json]` through the REAL op (the transport answered in
    process): exit 1, the error on stderr, and the summary / JSON printed first."""
    from refmatrix import cli as cli_mod
    from refmatrix import daemon as dm
    m, d, droot = op_env["m"], op_env["d"], op_env["droot"]
    _seed_vectors(droot, m["ids"] + [m["keep"]])
    _read_only_tree(droot / "vectors" / "proj" / "memory.lance")
    monkeypatch.setattr(cli_mod, "_root", lambda: droot)
    monkeypatch.setattr(dm, "ping", lambda *a, **k: True)
    monkeypatch.setattr(dm, "call", lambda root, op, args, **kw:
                        {"ok": True, "result": dm.OPS[op](d, dict(args))})
    argv = ["replica", "merge", "--yes"] + (["--json"] if as_json else [])
    r = CliRunner().invoke(cli_mod.main, argv)
    assert r.exit_code == 1, f"exit {r.exit_code}:\n{r.output}"
    assert "memory.lance" in (r.stderr or ""), f"stderr does not name the table:\n{r.stderr!r}"
    printed = r.stdout
    if as_json:
        assert '"vector_delete_error"' in printed and '"fresh_moved"' in printed, printed
    else:
        assert "MERGED" in printed, f"the summary was not printed before the error:\n{printed}"


def test_m1_vectors_deleted_counts_the_rows_actually_removed(op_env):
    """Two moves -> four ids to delete; only THREE of them have a vector row. The reply's
    `vectors_deleted.deleted` must be 3 (rows removed), not 4 (ids issued)."""
    from refmatrix import daemon as dm
    m, d, droot = op_env["m"], op_env["d"], op_env["droot"]
    fresh_guess = list(range(max(m["ids"]) + 1, max(m["ids"]) + 1 + len(m["ids"])))
    seeded = [m["ids"][0], m["ids"][1], fresh_guess[0], m["keep"]]   # fresh_guess[1] has none
    _seed_vectors(droot, seeded)
    before = _vector_ids(droot)
    r = dm._op_replica_merge(d, {"dry_run": False})
    assert r.get("ok") is True and not r.get("vector_delete_error"), r
    moved = [(int(o), int(n)) for o, n in (r.get("fresh_moved") or [])]
    both = {i for pair in moved for i in pair}
    assert both == set(m["ids"]) | set(fresh_guess), f"precondition: moves {moved}"
    removed = len(before - _vector_ids(droot))
    assert removed == 3, f"precondition: 3 rows actually deleted, measured {removed}"
    assert r["vectors_deleted"]["deleted"] == removed, (
        f"`deleted` = {r['vectors_deleted']['deleted']} for {removed} rows removed "
        f"({len(both)} ids issued): it must count rows, not ids")


# ================================================================ vector owners (lead's L99 extension)


def test_b1a_op_deletes_the_vector_at_an_id_an_a_loser_vacated_and_requeues_its_new_owner(base_bug216_remedy_r4):
    """PIN for the lead's extension of L99 (green-216, at 9def24a: dropping the two `remap_a`
    UNION branches from replica_merge's `vector_rows` query survived r3 + r4, 9 passed).

    The B1a shape through the REAL `_op_replica_merge`: A's `shared` loses to B's newer twin and
    B's `b1` holds A-shared's old id. The Lance row at that id is A-shared's vector, so after the
    merge it names `b1` wrongly: it must be deleted and `b1` re-queued. B-shared's row (the
    canonical, owner unchanged) and an unrelated memory's row stay; the unrelated memory is
    not re-queued."""
    from refmatrix import daemon as dm
    a_root = base_bug216_remedy_r4 / "A" / "proj" / ".refmatrix"
    b_root = base_bug216_remedy_r4 / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    s = _open(a_root)
    try:
        keep = s.add_memory("keep", "an unrelated, embedded memory")
    finally:
        s.close()
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    s = _open(a_root)
    try:
        a_shared = s.add_memory("shared", "SHARED A")
    finally:
        s.close()
    s = _open(b_root)
    try:
        b1 = s.add_memory("b1", "B ONE")
        s.add_memory("b-two", "B TWO")
        b_shared = s.add_memory("shared", "SHARED B (newer)")
    finally:
        s.close()
    assert b1 == a_shared and b_shared not in (a_shared, keep), (
        f"precondition: b1 at A-shared's id {a_shared}; b_shared {b_shared}; keep {keep}")
    for root in (a_root, b_root):                 # every entity embedded, as after `rmx embed`
        con = duckdb.connect(str(root / "catalog.duckdb"))
        try:
            con.execute("UPDATE entities SET vectors_updated_at = updated_at + 1, "
                        "vectors_partition = 'proj'")
        finally:
            con.close()
    droot = base_bug216_remedy_r4 / "D" / "proj" / ".refmatrix"
    droot.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", droot / "catalog.A.duckdb")
    shutil.copy2(b_root / "catalog.duckdb", droot / "catalog.B.duckdb")
    (droot / "active").write_text("A")
    _seed_vectors(droot, [a_shared, b_shared, keep])
    d = dm.Daemon(droot, partition="proj")
    d._log = lambda msg: None
    d.store = Store(droot, partition="proj")
    d.store.init()
    d.store._connect()
    try:
        r = dm._op_replica_merge(d, {"dry_run": False})
        assert r.get("ok") is True and not r.get("vector_delete_error"), r
        assert r["remap"]["a_loser_count"] == 1, f"precondition: A's shared loses: {r['remap']}"
        with d.store.with_partition("proj"):
            pending = {int(row[0]) for row in d.store.pending_embeddings()}
    finally:
        if d.store is not None:
            d.store.close()
    left = _vector_ids(droot)
    assert a_shared not in left, (
        f"the Lance row at {a_shared} (A-shared's vector, now under b1) survived the merge")
    assert {b_shared, keep} <= left, (
        f"the merge deleted a vector whose owner did not change: kept {sorted(left)}")
    assert b1 in pending, f"b1 ({b1}) holds a vacated id but was not re-queued: {sorted(pending)}"
    assert keep not in pending, "an unrelated, embedded memory was re-queued"


# ---- folded from test_bug216_remedy_r5.py: bug-216 remedy r5 RED — bsd-216 r5 at aaa1ba5 (DIRTY 0B/1S/1M), ruling L101. 

@pytest.fixture
def base_bug216_remedy_r5():
    b = Path(rmx_sandbox.short_root("b216u")).resolve()
    yield b
    shutil.rmtree(b)


def _daemon_root(base_bug216_remedy_r5: Path, a_root: Path, b_root: Path) -> Path:
    droot = base_bug216_remedy_r5 / "D" / "proj" / ".refmatrix"
    droot.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", droot / "catalog.A.duckdb")
    shutil.copy2(b_root / "catalog.duckdb", droot / "catalog.B.duckdb")
    (droot / "active").write_text("A")
    return droot


def _mark_embedded(*roots: Path) -> None:
    for root in roots:
        con = duckdb.connect(str(root / "catalog.duckdb"))
        try:
            con.execute("UPDATE entities SET vectors_updated_at = updated_at + 1, "
                        "vectors_partition = 'proj'")
        finally:
            con.close()


# ================================================================ S1


def test_s1_an_id_a_b_loser_vacated_loses_its_stale_vector_and_its_holder_is_requeued(base_bug216_remedy_r5):
    from refmatrix import daemon as dm
    a_root = base_bug216_remedy_r5 / "A" / "proj" / ".refmatrix"
    b_root = base_bug216_remedy_r5 / "B" / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(a_root)
    s = _open(a_root)
    try:
        keep = s.add_memory("keep", "an unrelated, embedded memory")
    finally:
        s.close()
    b_root.mkdir(parents=True)
    shutil.copy2(a_root / "catalog.duckdb", b_root / "catalog.duckdb")
    s = _open(b_root)
    try:
        b_shared = s.add_memory("shared", "SHARED B (older)")      # written first: loses
    finally:
        s.close()
    s = _open(a_root)
    try:
        x_only_a = s.add_memory("x-only-a", "ONLY IN A")
        a_shared = s.add_memory("shared", "SHARED A (newer)")
    finally:
        s.close()
    assert x_only_a == b_shared and a_shared not in (b_shared, keep), (
        f"precondition: A's x-only-a at B-shared's id {b_shared}; a_shared {a_shared}; "
        f"keep {keep}")
    _mark_embedded(a_root, b_root)
    droot = _daemon_root(base_bug216_remedy_r5, a_root, b_root)
    _seed_vectors(droot, [b_shared, a_shared, keep])
    d = dm.Daemon(droot, partition="proj")
    d._log = lambda msg: None
    d.store = Store(droot, partition="proj")
    d.store.init()
    d.store._connect()
    try:
        r = dm._op_replica_merge(d, {"dry_run": False})
        assert r.get("ok") is True and not r.get("vector_delete_error"), r
        assert r["remap"]["b_loser_count"] == 1 and not r.get("fresh_moved"), (
            f"precondition: B's shared is a name-loser, nothing moves: {r['remap']} "
            f"{r.get('fresh_moved')}")
        with d.store.with_partition("proj"):
            pending = {int(row[0]) for row in d.store.pending_embeddings()}
    finally:
        if d.store is not None:
            d.store.close()
    left = _vector_ids(droot)
    vrows = [list(v) for v in (r.get("vector_rows") or [])]
    problems = []
    if b_shared in left:
        problems.append(f"the Lance row at {b_shared} (B-shared's vector, now under x-only-a) "
                        f"survived")
    if not {a_shared, keep} <= left:
        problems.append(f"a vector whose owner did not change was deleted: kept {sorted(left)}")
    if x_only_a not in pending:
        problems.append(f"x-only-a ({x_only_a}) holds a vacated id but was not re-queued: "
                        f"{sorted(pending)}")
    if keep in pending or a_shared in pending:
        problems.append(f"an entity whose owner did not change was re-queued: {sorted(pending)}")
    if ["proj", "memory", b_shared] not in vrows:
        problems.append(f"vector_rows does not name proj/memory/{b_shared}: {vrows}")
    if not re.search(rf"\b{b_shared}\b", str(r.get("re_embed") or "")):
        problems.append(f"re_embed does not name id {b_shared}: {r.get('re_embed')!r}")
    assert not problems, "\n".join(problems)


# ================================================================ M1

_CHILD = r"""
import json, sys
sys.modules["lance"] = None          # lance cannot be imported in this process
from pathlib import Path
from click.testing import CliRunner
from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix.store import Store

droot = Path(sys.argv[1])
d = dm.Daemon(droot, partition="proj")
d._log = lambda msg: None
d.store = Store(droot, partition="proj")
d.store.init()
d.store._connect()
cli_mod._root = lambda: droot
dm.ping = lambda *a, **k: True
dm.call = lambda root, op, args, **kw: {"ok": True, "result": dm.OPS[op](d, dict(args))}
r = CliRunner().invoke(cli_mod.main, ["replica", "merge", "--yes"] + sys.argv[2:])
print("@@RESULT@@" + json.dumps({"exit": r.exit_code, "stdout": r.stdout,
                                  "stderr": r.stderr or ""}))
"""


@pytest.mark.parametrize("as_json", [False, True], ids=["text", "json"])
def test_m1_a_merge_with_lance_unavailable_exits_non_zero_naming_the_rows_left(base_bug216_remedy_r5, as_json):
    m = _memory_slots(base_bug216_remedy_r5, n_moves=2)
    droot = _daemon_root(base_bug216_remedy_r5, m["a"], m["b"])
    _seed_vectors(droot, m["ids"] + [m["keep"]])      # rows the merge must delete
    before = _vector_ids(droot)
    env = dict(os.environ)
    p = subprocess.run([sys.executable, "-c", _CHILD, str(droot)]
                       + (["--json"] if as_json else []),
                       capture_output=True, text=True, env=env, timeout=600)
    out = p.stdout.split("@@RESULT@@")
    assert len(out) == 2, f"child failed (rc {p.returncode}):\n{p.stdout}\n{p.stderr}"
    res = json.loads(out[1])
    assert _vector_ids(droot) == before, "precondition: lance was blocked, nothing deleted"
    assert res["exit"] != 0, (
        f"`rmx replica merge` exited 0 with lance unavailable and vector rows left:\n"
        f"{res['stdout'][-1500:]}\n{res['stderr']}")
    err = res["stderr"]
    assert "lance unavailable" in err and "memory.lance" in err and "not deleted" in err, (
        f"stderr must say lance is unavailable and name the rows left: {err!r}")
    if as_json:
        assert '"vector_delete_error"' in res["stdout"], res["stdout"][-1500:]


# ---- folded from test_bug216_remedy_r6.py: bug-216 remedy r6 RED — bsd-216 r6 at f8db8f6 (MEH-only), ruling L103, #m1. 

_CHILD_bug216_remedy_r6 = r"""
import json, sys
sys.modules["lance"] = None              # the [dense] extra is not importable here
import importlib.util
assert importlib.util.find_spec("lance") is None
from pathlib import Path
from refmatrix.store import Store
root, mode, ids = Path(sys.argv[1]), sys.argv[2], [int(x) for x in sys.argv[3].split(",")]
s = Store(root)
s.init()
try:
    with s.with_partition("proj"):
        if mode == "batch":
            res = s.bulk_forget_memories(ids=ids)
            res = {k: v for k, v in res.items() if isinstance(v, (int, str, bool, type(None)))}
        else:
            res = [s.purge_entity(i) for i in ids]
    print("@@RESULT@@" + json.dumps({"failures": getattr(s, "vector_delete_failures", 0),
                                      "result": res}))
finally:
    s.close()
"""


@pytest.fixture
def store_with_vectors():
    base = Path(rmx_sandbox.short_root("b216v")).resolve()
    root = base / "proj" / ".refmatrix"
    _new_store_bug216_remedy_r1(root)
    s = _open(root)
    try:
        ids = [s.add_memory(f"mem-{k}", f"body {k}") for k in range(3)]
    finally:
        s.close()
    from refmatrix.vectors import LanceVectorStore
    LanceVectorStore(root / "vectors", partition="proj", dim=4).upsert_vectors(
        ids, np.ones((3, 4), dtype="float32"), kind="memory")
    yield {"root": root, "ids": ids}
    shutil.rmtree(base)


def _lance_ids(root: Path) -> "list[int]":
    from refmatrix.vectors import LanceVectorStore
    got, _ = LanceVectorStore(root / "vectors", partition="proj", dim=0).read_vectors(
        kind="memory")
    return sorted(got)


@pytest.mark.parametrize("mode", ["batch", "single"])
def test_m1_a_purge_with_lance_missing_but_the_table_present_is_counted_and_said(
        store_with_vectors, mode):
    st = store_with_vectors
    p = subprocess.run([sys.executable, "-c", _CHILD_bug216_remedy_r6, str(st["root"]), mode,
                        ",".join(str(i) for i in st["ids"])],
                       capture_output=True, text=True, env=dict(os.environ), timeout=600)
    parts = p.stdout.split("@@RESULT@@")
    assert len(parts) == 2, f"child failed (rc {p.returncode}):\n{p.stdout}\n{p.stderr}"
    res = json.loads(parts[1])
    assert _lance_ids(st["root"]) == sorted(st["ids"]), (
        "precondition: with lance unavailable the purge cannot have deleted any vector row")
    err = p.stderr
    problems = []
    if not res["failures"] >= len(st["ids"]):
        problems.append(f"vector_delete_failures = {res['failures']} for {len(st['ids'])} rows "
                        f"left behind (the purge returned {res['result']})")
    if not (re.search(r"\blance\b", err)
            and re.search(r"not installed|missing|unavailable", err, re.I)):
        problems.append("stderr does not say lance is missing")
    if not ("memory" in err and "proj" in err):
        problems.append("stderr does not name the (partition, kind) table proj/memory")
    if not re.search(r"orphan|left behind|not deleted", err, re.I):
        problems.append("stderr does not say the rows were left behind")
    assert not problems, f"{mode} purge with lance missing:\n- " + "\n- ".join(problems) + (
        f"\nstderr: {err!r}")


# ---- folded from test_bug216_replay_fidelity.py: bug-216 R13 — every GMD-path write bug-216 adds is a facts.log event that the rebuild 

REL_VERBS = ("derives-from", "depends-on", "related-to", "amends")
# The ops a log written before bug-216 R13 can hold.
LEGACY_OPS = {"entity", "tombstone", "protect", "noise", "linkage_type", "link", "unlink",
              "evidence", "memory_content", "track", "untrack"}


def _gmd_bug216_replay_fidelity(doc_id: str, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n---\n\n'
            f"# Fixture document {{#root}}\n\n{body}")


B_MD_bug216_replay_fidelity = _gmd_bug216_replay_fidelity("b-doc", "Target.\n\n## Sec {#sec}\n\nS.\n")
C_MD = _gmd_bug216_replay_fidelity("c-doc", "The late target.\n")
A_V1 = _gmd_bug216_replay_fidelity("a", "Intro.\n\n## Cite {#cite}\n\nText.\n\n"
                 "rel: derives-from -> [[b-doc]]\n"
                 "rel: depends-on -> [[c-doc]]\n")
# v2: the existing-target line changes verb, the missing-target line MOVES (a line inserted
# above it), and a second missing target appears.
A_V2 = _gmd_bug216_replay_fidelity("a", "Intro.\n\n## Cite {#cite}\n\nText, edited.\n\nInserted line.\n\n"
                 "rel: related-to -> [[b-doc]]\n"
                 "rel: depends-on -> [[c-doc]]\n"
                 "rel: amends -> [[d-doc]]\n")


@pytest.fixture
def env_bug216_replay_fidelity(monkeypatch):
    monkeypatch.setenv("RMX_LOG", "1")
    base = Path(rmx_sandbox.short_root("b216l")).resolve()
    proj = base / "proj"
    (proj / "docs").mkdir(parents=True)
    root = proj / ".refmatrix"
    root.mkdir()
    s = Store(root)
    s.init()
    s.close()
    yield {"base": base, "proj": proj, "root": root, "n": [0]}
    shutil.rmtree(base)


def _write_bug216_replay_fidelity(e, rel: str, body: str) -> Path:
    p = e["proj"] / rel
    p.write_text(body)
    return p


def _ingest_bug216_replay_fidelity(e, paths):
    s = Store(e["root"])
    s.init()
    try:
        return ingest_gmd_paths(s, paths)
    finally:
        s.close()


# ---------------------------------------------------------------- reading a catalog by names


def _snapshot(root: Path) -> dict:
    s = Store(root)
    s.init()
    try:
        con = s._connect()
        ev = Counter(tuple(r) for r in con.execute(
            "SELECT p.name, lt.name, c.kind, c.name, e.kind, e.name, ev.file, ev.line, ev.detail "
            "FROM linkage_evidence ev "
            "JOIN linkage_types lt ON lt.id = ev.linkage_id "
            "JOIN entities c ON c.id = ev.concept_id "
            "JOIN entities e ON e.id = ev.entity_id "
            "JOIN partitions p ON p.id = c.partition_id").fetchall())
        pending = Counter(tuple(r) for r in con.execute(
            "SELECT p.name, s.kind, s.name, pr.linkage, pr.target_name, pr.ref, pr.file, "
            "pr.line, pr.weight, pr.detail FROM pending_refs pr "
            "JOIN entities s ON s.id = pr.source_id "
            "JOIN partitions p ON p.id = pr.partition_id").fetchall())
        orphan_pending = con.execute(
            "SELECT count(*) FROM pending_refs pr WHERE NOT EXISTS "
            "(SELECT 1 FROM entities e WHERE e.id = pr.source_id)").fetchone()[0]
        ph = ",".join("?" * len(REL_VERBS))
        rel_links = Counter(tuple(r) for r in con.execute(
            f"SELECT lt.name, c.kind, c.name, e.kind, e.name FROM entity_links el "
            f"JOIN linkage_types lt ON lt.id = el.linkage_id "
            f"JOIN entities c ON c.id = el.concept_id "
            f"JOIN entities e ON e.id = el.entity_id WHERE lt.name IN ({ph})",
            REL_VERBS).fetchall())
        return {"evidence": ev, "pending": pending, "orphan_pending": orphan_pending,
                "rel_links": rel_links}
    finally:
        s.close()


def _replay(e, log_bytes: "bytes | None" = None) -> dict:
    """A FRESH catalog rebuilt from (a byte copy of) the source store's facts.log."""
    e["n"][0] += 1
    # `.../<n>/proj/.refmatrix`: the default partition is the project dir's name, so the
    # replay's default partition is `proj`, as the source's is (legacy events carry none).
    root = e["base"] / f"r{e['n'][0]}" / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    s = Store(root)
    s.init()
    try:
        s.log_path.write_bytes(log_bytes if log_bytes is not None
                               else (e["root"] / "facts.log").read_bytes())
        s.rebuild_index_from_log()
    finally:
        s.close()
    return _snapshot(root)


def _diff(want: dict, got: dict) -> str:
    out = []
    for k in ("evidence", "pending", "rel_links"):
        extra, missing = got[k] - want[k], want[k] - got[k]
        if extra or missing:
            out.append(f"{k}: replay has extra {dict(extra)}; replay is missing {dict(missing)}")
    if got["orphan_pending"] != want["orphan_pending"]:
        out.append(f"orphan pending rows: {got['orphan_pending']} vs {want['orphan_pending']}")
    return "\n".join(out)


def _v1_then_v2(e) -> dict:
    b = _write_bug216_replay_fidelity(e, "docs/b.md", B_MD_bug216_replay_fidelity)
    _ingest_bug216_replay_fidelity(e, [b])
    a = _write_bug216_replay_fidelity(e, "docs/a.md", A_V1)
    _ingest_bug216_replay_fidelity(e, [a])
    a.write_text(A_V2)
    st = _ingest_bug216_replay_fidelity(e, [a])
    assert st.docs == 1, st.report()
    want = _snapshot(e["root"])
    # Preconditions the comparison rests on: the CATALOG is right.
    a_rel = [k for k in want["evidence"] if k[6] == str(a) and str(k[8]).startswith("rel: ")]
    assert all(want["evidence"][k] == 1 for k in a_rel), f"catalog duplicates: {a_rel}"
    lines = sorted(k[7] for k in a_rel)
    assert lines == [A_V2.splitlines().index("rel: related-to -> [[b-doc]]") + 1], lines
    targets = sorted(k[4] for k in want["pending"])
    assert targets == ["c-doc", "d-doc"], f"catalog pending rows: {dict(want['pending'])}"
    assert want["orphan_pending"] == 0
    return want


# ---------------------------------------------------------------- AC-14


def test_ac14_a_replay_after_a_changed_doc_matches_the_catalog(env_bug216_replay_fidelity):
    """v1 then v2 of a doc with an existing and a missing `rel:` target: the replay holds the
    catalog's evidence rows (no v1 leftovers, no duplicates) and its pending rows."""
    want = _v1_then_v2(env_bug216_replay_fidelity)
    got = _replay(env_bug216_replay_fidelity)
    assert got == want, f"the rebuild differs from the catalog:\n{_diff(want, got)}"


def test_ac14_a_pending_ref_binds_identically_after_replay(env_bug216_replay_fidelity):
    """Then the missing target is ingested: the pending ref binds (edge + evidence, row gone) in
    the catalog, and the rebuild holds exactly the same."""
    _v1_then_v2(env_bug216_replay_fidelity)
    _ingest_bug216_replay_fidelity(env_bug216_replay_fidelity, [_write_bug216_replay_fidelity(env_bug216_replay_fidelity, "docs/c.md", C_MD)])
    want = _snapshot(env_bug216_replay_fidelity["root"])
    assert [k[4] for k in want["pending"]] == ["d-doc"], dict(want["pending"])
    assert any(k[0] == "depends-on" and k[3] == "doc" and k[4] == "c-doc"
               for k in want["rel_links"]), dict(want["rel_links"])
    got = _replay(env_bug216_replay_fidelity)
    assert got == want, f"the rebuild differs from the catalog:\n{_diff(want, got)}"


def test_ac14_guard_a_log_without_the_new_events_replays_as_before(env_bug216_replay_fidelity):
    """GUARD: a log written before R13 (only the legacy ops) still replays, materializing one
    evidence row per `evidence` event as it always did."""
    _v1_then_v2(env_bug216_replay_fidelity)
    events = [json.loads(ln) for ln in (env_bug216_replay_fidelity["root"] / "facts.log").read_text().splitlines()
              if ln.strip()]
    legacy = [ev for ev in events if ev.get("op") in LEGACY_OPS]
    data = ("\n".join(json.dumps(ev, sort_keys=True) for ev in legacy) + "\n").encode()
    got = _replay(env_bug216_replay_fidelity, data)
    n_ev = sum(1 for ev in legacy if ev.get("op") == "evidence")
    assert sum(got["evidence"].values()) == n_ev, (sum(got["evidence"].values()), n_ev)
    assert not got["pending"], "a legacy log carries no pending rows"


A2_MD = _gmd_bug216_replay_fidelity("a2", "Other citer.\n\n## Cite {#cite}\n\nText.\n\nrel: depends-on -> [[d-doc]]\n")


def test_ac14_a_purged_citer_leaves_no_pending_rows_after_replay(env_bug216_replay_fidelity):
    """R13 (lead, 2026-11-13, from green-216): `purge_entity` deletes the source's pending rows
    without an event of its own; its `tombstone` event exists, and the rebuild must honour it for
    pending rows too. Two citers with pending refs; one is purged. The rebuild holds the
    survivor's row and NONE of the purged citer's — no row by file, and no row left pointing at a
    dead source."""
    a = _write_bug216_replay_fidelity(env_bug216_replay_fidelity, "docs/a.md", A_V1)
    a2 = _write_bug216_replay_fidelity(env_bug216_replay_fidelity, "docs/a2.md", A2_MD)
    _ingest_bug216_replay_fidelity(env_bug216_replay_fidelity, [_write_bug216_replay_fidelity(env_bug216_replay_fidelity, "docs/b.md", B_MD_bug216_replay_fidelity)])
    _ingest_bug216_replay_fidelity(env_bug216_replay_fidelity, [a, a2])
    s = Store(env_bug216_replay_fidelity["root"])
    s.init()
    try:
        assert s.purge_path(str(a)) > 0, "precondition: the purge removed A"
    finally:
        s.close()
    want = _snapshot(env_bug216_replay_fidelity["root"])
    assert [(k[2], k[4]) for k in want["pending"]] == [("a2#cite", "d-doc")], (
        f"precondition: only the survivor's pending row in the catalog: {dict(want['pending'])}")
    assert want["orphan_pending"] == 0
    got = _replay(env_bug216_replay_fidelity)
    assert not [k for k in got["pending"] if k[6] == str(a)], dict(got["pending"])
    assert got == want, f"the rebuild differs from the catalog:\n{_diff(want, got)}"


# ---- folded from test_bug216_rev4.py: bug-216 rev 4 — AC-11 (R10 pending refs), AC-12 (R11 built-in include), AC-13 (R12 one ign 

def _gmd_bug216_rev4(doc_id: str, body: str = "Body.\n") -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n---\n\n'
            f"# Fixture document {{#root}}\n\n{body}")


@pytest.fixture
def store_env():
    base = Path(rmx_sandbox.short_root("b216p4")).resolve()
    proj = base / "proj"
    (proj / "docs").mkdir(parents=True)
    root = proj / ".refmatrix"
    root.mkdir()
    s = Store(root)
    s.init()
    s.close()
    yield proj, root
    shutil.rmtree(base)


def _ingest_bug216_rev4(root: Path, paths: list[Path]):
    s = Store(root)
    s.init()
    try:
        return ingest_gmd_paths(s, paths)
    finally:
        s.close()


# ---------------------------------------------------------------- AC-11 (R10)

A_CITES = _gmd_bug216_rev4("a", "Intro.\n\n## Cite {#cite}\n\nText.\n\n"
                    "rel: derives-from -> [[b-doc]]\n"
                    "rel: depends-on -> [[b-doc#sec]]\n")
B_DOC = _gmd_bug216_rev4("b-doc", "Target.\n\n## Sec {#sec}\n\nS.\n")
DERIVES_LINE = A_CITES.splitlines().index("rel: derives-from -> [[b-doc]]") + 1
DEPENDS_LINE = A_CITES.splitlines().index("rel: depends-on -> [[b-doc#sec]]") + 1


def _rows_from_bug216_rev4(s: Store, verb: str, src: int) -> list[tuple[str, str, str | None]]:
    lid = _lid(s, verb)
    if lid is None:
        return []
    return [(k, n, str(Path(p).resolve()) if p else None) for k, n, p in s._connect().execute(
        "SELECT e.kind, e.name, e.path FROM entity_links el JOIN entities e ON e.id=el.entity_id "
        "WHERE el.linkage_id=? AND el.concept_id=?", (lid, src)).fetchall()]


def _evidence_at(s: Store, file: Path, line: int) -> int:
    return s._connect().execute(
        "SELECT count(*) FROM linkage_evidence WHERE file=? AND line=?",
        (str(file), line)).fetchone()[0]


def test_ac11_a_pending_ref_resolves_when_its_target_is_ingested(store_env):
    """A cites `[[b-doc]]` and `[[b-doc#sec]]` before b-doc exists; ingesting b-doc LATER, in a
    separate call, lands both edges with evidence — A is not re-ingested."""
    proj, root = store_env
    a = _write(proj, "docs/a.md", A_CITES)
    st = _ingest_bug216_rev4(root, [a])
    assert len(st.unresolved) >= 2, f"precondition: both lines unresolved; {st.report()}"
    b = _write(proj, "docs/b.md", B_DOC)
    _ingest_bug216_rev4(root, [b])
    s = _open(root)
    try:
        src = _eid(s, "concept", "a#cite")
        assert _rows_from_bug216_rev4(s, "derives-from", src) == [("doc", "b-doc", str(b.resolve()))], (
            "the pending bare ref did not resolve (to B's doc) when B was ingested")
        assert _rows_from_bug216_rev4(s, "depends-on", src) == [("concept", "b-doc#sec", str(b.resolve()))]
        assert _evidence_at(s, a, DERIVES_LINE) == 1
        assert _evidence_at(s, a, DEPENDS_LINE) == 1
    finally:
        s.close()


def test_ac11_a_resolved_pending_row_is_cleared(store_env):
    """Mutation 'never clear pending rows': ingesting b-doc a second time (changed) must not
    resolve the same line again — exactly one edge and one evidence row per line."""
    proj, root = store_env
    a = _write(proj, "docs/a.md", A_CITES)
    _ingest_bug216_rev4(root, [a])
    b = _write(proj, "docs/b.md", B_DOC)
    _ingest_bug216_rev4(root, [b])
    b.write_text(B_DOC + "\nEdited.\n")
    _ingest_bug216_rev4(root, [b])
    s = _open(root)
    try:
        src = _eid(s, "concept", "a#cite")
        assert len(_rows_from_bug216_rev4(s, "derives-from", src)) == 1
        assert _evidence_at(s, a, DERIVES_LINE) == 1, "a cleared pending row resolved twice"
        assert _evidence_at(s, a, DEPENDS_LINE) == 1, "a cleared pending row resolved twice"
    finally:
        s.close()


def test_ac11_purging_the_citer_drops_its_pending_rows(store_env):
    """Purge A while its refs are pending; ingesting b-doc then writes nothing for A — no edge,
    no evidence for A's file, and no `entity_links` row naming an entity that no longer
    exists."""
    proj, root = store_env
    a = _write(proj, "docs/a.md", A_CITES)
    _ingest_bug216_rev4(root, [a])
    s = _open(root)
    try:
        s.purge_path(str(a))
        assert _eid(s, "concept", "a#cite") is None, "precondition: the purge removed A"
    finally:
        s.close()
    _ingest_bug216_rev4(root, [_write(proj, "docs/b.md", B_DOC)])
    s = _open(root)
    try:
        con = s._connect()
        ev = con.execute("SELECT count(*) FROM linkage_evidence WHERE file=?",
                         (str(a),)).fetchone()[0]
        dead = con.execute(
            "SELECT count(*) FROM entity_links el WHERE NOT EXISTS "
            "(SELECT 1 FROM entities e WHERE e.id = el.concept_id) OR NOT EXISTS "
            "(SELECT 1 FROM entities e WHERE e.id = el.entity_id)").fetchone()[0]
        assert (ev, dead) == (0, 0), f"a purged citer's pending ref resolved: ev={ev} dead={dead}"
    finally:
        s.close()


def test_ac11_resolution_is_counted_in_the_ingest_report(store_env):
    """R10: 'Counted and printed' — the ingest that resolves pending refs says so."""
    proj, root = store_env
    _ingest_bug216_rev4(root, [_write(proj, "docs/a.md", A_CITES)])
    st = _ingest_bug216_rev4(root, [_write(proj, "docs/b.md", B_DOC)])
    assert "pending" in st.report().lower(), st.report()


def test_ac11_the_rule_doc_lines_land_when_claude_md_is_unignored_without_touching_citers():
    """The R4 apply, end to end through `sync_files`: the citing doc was synced while CLAUDE.md
    was ignored; the ignore line goes, ONLY CLAUDE.md is synced, and the citing line lands on
    CLAUDE.md's node with its evidence. (AC-3 touched the citer; R10 makes that unnecessary.)"""
    from refmatrix.sync import sync_files
    base, proj, root = _make_proj()
    try:
        _write_spec(proj, [".claude", "CLAUDE.md"])
        s = _open(root)
        try:
            sync_files(s, [str(p) for p in _all_files(proj)], project_root=proj)
            assert _eid(s, "concept", "claude#no-silent-failures") is None, "precondition"
        finally:
            s.close()
        _write_spec(proj, [".claude"])
        s = _open(root)
        try:
            sync_files(s, [str(proj / "CLAUDE.md")], project_root=proj)
            _assert_edge_landed(s, proj, "claude#no-silent-failures", "finding#swallow",
                                CLAUDE_LINE)
        finally:
            s.close()
    finally:
        shutil.rmtree(base)


# ---------------------------------------------------------------- AC-12 (R11)


def _tree(root: Path, files: dict[str, str]) -> None:
    for rel, body in files.items():
        _write(root, rel, body)


@pytest.fixture
def bare_root():
    base = Path(rmx_sandbox.short_root("b216r11")).resolve()
    yield base
    shutil.rmtree(base)


def test_ac12_no_ignore_file_includes_the_gmd_profile(bare_root):
    """No `.refmatrix_ignore` at all: a profile with GMD frontmatter is included, the rest of
    `.claude/` is not, and CLAUDE.md (GMD) is included."""
    from refmatrix.ingest import should_ignore
    _tree(bare_root, {"CLAUDE.md": _gmd_bug216_rev4("claude"),
                      ".claude/PROJECT_PROFILE.md": _gmd_bug216_rev4("project-profile"),
                      ".claude/agents/x.md": _gmd_bug216_rev4("agent-x")})
    assert should_ignore(bare_root / ".claude/PROJECT_PROFILE.md", bare_root) is False
    assert should_ignore(bare_root / "CLAUDE.md", bare_root) is False
    assert should_ignore(bare_root / ".claude/agents/x.md", bare_root) is True


def test_ac12_guard_a_profile_without_frontmatter_is_not_included(bare_root):
    """GUARD (green at HEAD): the built-in include needs GMD frontmatter."""
    from refmatrix.ingest import should_ignore
    _tree(bare_root, {".claude/PROJECT_PROFILE.md": "# Profile\n\nPlain markdown.\n"})
    assert should_ignore(bare_root / ".claude/PROJECT_PROFILE.md", bare_root) is True


def test_ac12_guard_explicit_ignore_lines_beat_the_builtin_include(bare_root):
    """GUARD: the fleet's ignore file lists `CLAUDE.md` and `.claude`; it keeps excluding both
    until the user removes the lines (R11, Q-2)."""
    from refmatrix.ingest import should_ignore
    _tree(bare_root, {"CLAUDE.md": _gmd_bug216_rev4("claude"),
                      ".claude/PROJECT_PROFILE.md": _gmd_bug216_rev4("project-profile")})
    _write(bare_root, ".refmatrix/.refmatrix_ignore", ".claude\nCLAUDE.md\n")
    assert should_ignore(bare_root / "CLAUDE.md", bare_root) is True
    assert should_ignore(bare_root / ".claude/PROJECT_PROFILE.md", bare_root) is True


def test_ac12_reinclude_beats_an_explicit_ignore(bare_root):
    from refmatrix.ingest import should_ignore
    _tree(bare_root, {"CLAUDE.md": _gmd_bug216_rev4("claude"),
                      ".claude/PROJECT_PROFILE.md": _gmd_bug216_rev4("project-profile")})
    _write(bare_root, ".refmatrix/.refmatrix_ignore",
           ".claude\nCLAUDE.md\n!CLAUDE.md\n!.claude/PROJECT_PROFILE.md\n")
    assert should_ignore(bare_root / "CLAUDE.md", bare_root) is False
    assert should_ignore(bare_root / ".claude/PROJECT_PROFILE.md", bare_root) is False


@pytest.mark.parametrize("route", ["sync", "watcher", "op-ingest-gmd", "cli-ingest-gmd",
                                   "ingest-path"])
def test_ac12_every_walker_ingests_the_rule_docs_with_no_ignore_file(route, monkeypatch):
    base, proj, root = _make_proj()
    try:
        _run(route, proj, root, monkeypatch)
        s = _open(root)
        try:
            got = _ingested(s, proj)
        finally:
            s.close()
        want = {"CLAUDE.md", ".claude/PROJECT_PROFILE.md", "docs/finding.md", "docs/other.md",
                "src/refmatrix/templates/t.md"}
        assert got == want, f"{route}: missing {sorted(want - got)}, extra {sorted(got - want)}"
    finally:
        shutil.rmtree(base)


def _gate_root() -> Path:
    """The gate's checkout, placed by the one gate-tree helper (task 31.3 R6), with the dev
    interpreter and the ledger doc the gate's third step needs."""
    root = gmd_gate_tree.build("b216g", venv=True, ledger=True).resolve()
    _tree(root, {"CLAUDE.md": _gmd_bug216_rev4("claude"),
                 ".claude/PROJECT_PROFILE.md": _gmd_bug216_rev4("project-profile"),
                 "docs/d.md": _gmd_bug216_rev4("d"), "workflow/w.md": _gmd_bug216_rev4("w"), "eval/e.md": _gmd_bug216_rev4("e")})
    return root


def test_ac12_the_gate_passes_a_checkout_with_no_ignore_file():
    """R11's point: a fresh clone / CI has no `.refmatrix/` at all, and the R3 gate must pass.
    Green at HEAD (no scope check yet) — a guard against R3 landing without R11."""
    import subprocess
    root = _gate_root()
    try:
        assert not (root / ".refmatrix").exists()
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        p = subprocess.run(["bash", str(root / "scripts" / "lint-gmd.sh")], capture_output=True,
                           text=True, cwd=root, env=env, timeout=600)
        assert p.returncode == 0, p.stdout + p.stderr
    finally:
        shutil.rmtree(root)


# ---------------------------------------------------------------- AC-13 (R12)

TOOL_DIRS = ("dist", "build", "__pycache__")


def test_ac13_ingest_ignore_dirs_holds_the_watchers_dirs():
    from refmatrix.ingest import INGEST_IGNORE_DIRS
    assert set(INGEST_IGNORE_DIRS) >= {"node_modules", "venv", *TOOL_DIRS}, INGEST_IGNORE_DIRS


def test_ac13_watch_py_defines_no_ignore_list():
    import refmatrix.watch as w
    tree = ast.parse(Path(w.__file__).read_text())
    names = [t.id for n in tree.body if isinstance(n, (ast.Assign, ast.AnnAssign))
             for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
             if isinstance(t, ast.Name) and "IGNORE" in t.id.upper()]
    assert names == [], f"watch.py still defines its own ignore list: {names}"


@pytest.mark.parametrize("route", ["sync", "watcher", "op-ingest-gmd", "cli-ingest-gmd",
                                   "ingest-path"])
def test_ac13_tool_dirs_are_ignored_by_every_walker(route, monkeypatch):
    base, proj, root = _make_proj()
    try:
        for d in TOOL_DIRS:
            _write(proj, f"{d}/x.md", _gmd_bug216_rev4(f"tool-{d.strip('_')}"))
            _write(proj, f"pkg/{d}/y.md", _gmd_bug216_rev4(f"nested-{d.strip('_')}"))
        _write_spec(proj, [".claude", "!.claude/PROJECT_PROFILE.md"])
        _run(route, proj, root, monkeypatch)
        s = _open(root)
        try:
            got = _ingested(s, proj)
        finally:
            s.close()
        leaked = sorted(p for p in got if any(seg in TOOL_DIRS for seg in Path(p).parts))
        assert leaked == [], f"{route} ingested {leaked}"
    finally:
        shutil.rmtree(base)


# ---------------------------------------------------------------- ingest-gmd <subdir>


@pytest.mark.parametrize("route", ["op", "cli"])
def test_ingest_gmd_on_a_subdir_reads_the_spec_from_the_project_root(route, monkeypatch):
    """`rmx ingest-gmd docs/` must find the project root by walking up to `.refmatrix/` and
    apply the spec relative to IT: the anchored `docs/private` line excludes
    `docs/private/p.md`. (Taking the target dir as the root would anchor the line at
    `docs/docs/private` and let it through.)"""
    base, proj, root = _make_proj()
    try:
        _write(proj, "docs/private/p.md", _gmd_bug216_rev4("private-p"))
        _write_spec(proj, [".claude", "!.claude/PROJECT_PROFILE.md", "docs/private"])
        target = proj / "docs"
        if route == "op":
            from refmatrix.daemon import Daemon, _op_ingest_gmd
            d = Daemon(root)
            d.store = _open(root)
            try:
                _op_ingest_gmd(d, {"targets": [str(target)]})
            finally:
                d.store.close()
        else:
            from click.testing import CliRunner

            from refmatrix import cli as cli_mod
            monkeypatch.setenv("REFMATRIX_ROOT", str(root))
            monkeypatch.delenv("RMX_PARTITION", raising=False)
            r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", str(target)],
                                   catch_exceptions=False)
            assert r.exit_code == 0, r.output
        s = _open(root)
        try:
            got = _ingested(s, proj)
        finally:
            s.close()
        assert "docs/private/p.md" not in got, got
        assert "docs/finding.md" in got, got
    finally:
        shutil.rmtree(base)


# ---- folded from test_bug216_surfaces.py: bug-216 rev 6 — R14 (the `denotes_link` derive is a verb with a CLI and an MCP twin) and R 

VERB = "rmx_derive_denotes"
COUNT_KEYS = ("added", "concepts", "targets", "multi_target")


def _gmd_bug216_surfaces(doc_id: str, body: str = "Body.\n") -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n---\n\n'
            f"# Fixture document {{#root}}\n\n{body}")


@pytest.fixture
def env_bug216_surfaces(monkeypatch):
    base = Path(rmx_sandbox.short_root("b216s")).resolve()
    proj = base / "proj"
    (proj / "docs").mkdir(parents=True)
    root = proj / ".refmatrix"
    root.mkdir()
    b = proj / "docs" / "b.md"
    b.write_text(_gmd_bug216_surfaces("b-doc"))
    s = Store(root)
    s.init()
    try:
        ingest_gmd_paths(s, [b])
        s.add_concept("b-doc")          # + `b_doc` / `b doc` variants: 3 path-less concepts
    finally:
        s.close()
    monkeypatch.setenv("REFMATRIX_ROOT", str(root))
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    monkeypatch.setattr(cli_mod, "_partition_override", None, raising=False)
    yield {"base": base, "proj": proj, "root": root}
    shutil.rmtree(base)


def _denotes_count(root: Path) -> int:
    s = Store(root)
    s.init()
    try:
        r = s._connect().execute(
            "SELECT count(*) FROM entity_links el JOIN linkage_types lt "
            "ON lt.id = el.linkage_id WHERE lt.name = 'denotes'").fetchone()
        return int(r[0])
    finally:
        s.close()


@pytest.fixture
def in_process_daemon(env_bug216_surfaces, monkeypatch):
    """The daemon transport answered by the REAL op registry on an in-process Daemon."""
    d = daemon_mod.Daemon(env_bug216_surfaces["root"])
    d.store = Store(env_bug216_surfaces["root"])
    d.store.init()

    def _call(root, op, args, **kw):
        assert Path(root).resolve() == env_bug216_surfaces["root"].resolve(), root
        return {"ok": True, "result": daemon_mod.OPS[op](d, dict(args))}
    monkeypatch.setattr(verbs, "require_daemon", lambda *a, **k: None)
    monkeypatch.setattr(daemon_mod, "call", _call)
    monkeypatch.setattr(daemon_mod, "ping", lambda *a, **k: True)
    yield d
    d.store.close()


# ---------------------------------------------------------------- AC-15 (R14)


def test_ac15_the_derive_is_a_verb_with_cli_and_mcp_twins():
    """Registration — after which tests/test_verb_parity.py's generic gates (tool == verb,
    schema, CLI twin resolves, wiring, click defaults) cover it."""
    import refmatrix.mcp as mcp
    assert VERB in verbs.VERBS, f"no `{VERB}` verb"
    assert verbs.CLI_MAP.get(VERB) == ("derive", "denotes"), verbs.CLI_MAP.get(VERB)
    assert verbs.CLI_WIRING.get(VERB) == "calls"
    assert VERB in mcp.TOOLS
    assert verbs.VERBS[VERB].fn.__name__ == "derive_denotes"


def test_ac15_the_verb_returns_the_ops_counts(env_bug216_surfaces, in_process_daemon):
    res = verbs.VERBS[VERB].fn(env_bug216_surfaces["root"])
    assert {k: res.get(k) for k in COUNT_KEYS} == \
        {"added": 3, "concepts": 3, "targets": 1, "multi_target": 0}, res
    assert _denotes_count(env_bug216_surfaces["root"]) == 3


def test_ac15_the_cli_prints_the_ops_counts(env_bug216_surfaces, in_process_daemon):
    r = CliRunner().invoke(cli_mod.main, ["derive", "denotes"], catch_exceptions=False)
    assert r.exit_code == 0, r.output
    for k, v in {"added": 3, "concepts": 3, "targets": 1, "multi_target": 0}.items():
        assert re.search(rf"\b{k}=({v})\b", r.output), f"`{k}={v}` not in:\n{r.output}"
    r2 = CliRunner().invoke(cli_mod.main, ["derive", "denotes"], catch_exceptions=False)
    assert r2.exit_code == 0 and re.search(r"\badded=0\b", r2.output), r2.output


def test_ac15_the_mcp_tool_returns_the_ops_counts(env_bug216_surfaces, in_process_daemon):
    import refmatrix.mcp as mcp
    res = mcp.TOOLS[VERB]["fn"]({"root": str(env_bug216_surfaces["root"])})
    assert "error" not in res, res
    assert {k: res.get(k) for k in COUNT_KEYS} == \
        {"added": 3, "concepts": 3, "targets": 1, "multi_target": 0}, res


def test_ac15_daemon_down_the_cli_fails_loudly_and_writes_nothing(env_bug216_surfaces):
    """No daemon for this throwaway store: non-zero exit, the reason on stderr, and no
    in-process fallback (the store is untouched)."""
    r = CliRunner().invoke(cli_mod.main, ["derive", "denotes"])
    assert r.exit_code != 0, f"exit 0 with no daemon:\n{r.output}"
    assert r.exit_code != 2 or "No such command" not in (r.stderr or ""), (
        f"the command does not exist:\n{r.stderr}")
    assert "daemon" in (r.stderr or "").lower(), f"stderr does not say why:\n{r.stderr!r}"
    assert _denotes_count(env_bug216_surfaces["root"]) == 0, "the CLI wrote links without a daemon"


def test_ac15_daemon_down_the_mcp_tool_returns_an_error(env_bug216_surfaces):
    import refmatrix.mcp as mcp
    assert VERB in mcp.TOOLS, f"no `{VERB}` tool"
    res = mcp.TOOLS[VERB]["fn"]({"root": str(env_bug216_surfaces["root"])})
    assert "error" in res and "daemon" in str(res["error"]).lower(), res
    assert _denotes_count(env_bug216_surfaces["root"]) == 0


# ---------------------------------------------------------------- AC-16 (R6b)


@pytest.fixture
def memdir(env_bug216_surfaces):
    mem = env_bug216_surfaces["proj"] / "notes" / "memory"
    (mem / ".hidden").mkdir(parents=True)
    (mem / "keep_top.md").write_text(_gmd_bug216_surfaces("keep_top"))
    (mem / ".hidden" / "y.md").write_text(_gmd_bug216_surfaces("hidden_y"))
    return mem


def test_ac16_the_prestage_op_names_its_ignored_path_in_the_result(env_bug216_surfaces, memdir):
    from refmatrix.daemon import Daemon, _op_prestage_hashes
    d = Daemon(env_bug216_surfaces["root"])
    d.store = Store(env_bug216_surfaces["root"])
    d.store.init()
    try:
        res = _op_prestage_hashes(d, {"targets": [str(memdir)]})
    finally:
        d.store.close()
    hidden = str(memdir / ".hidden" / "y.md")
    assert res.get("ignored") == 1, res
    assert [str(p) for p in res.get("ignored_paths") or []] == [hidden], res


def _prestage_cli(memdir: Path) -> str:
    r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", "--prestage", str(memdir)])
    assert r.exit_code == 0, r.output
    return r.stdout


def test_ac16_the_prestage_cli_names_its_ignored_path_daemon_down(env_bug216_surfaces, memdir):
    """The CLI's no-daemon branch: the line is in the command's STDOUT (what it reports), not
    left to a stderr print inside the walk."""
    out = _prestage_cli(memdir)
    assert "ignored 1 path(s)" in out and str(memdir / ".hidden" / "y.md") in out, out


def test_ac16_the_prestage_cli_names_its_ignored_path_daemon_up(env_bug216_surfaces, memdir, in_process_daemon):
    """The CLI's daemon branch prints what the OP returned."""
    out = _prestage_cli(memdir)
    assert "ignored 1 path(s)" in out and str(memdir / ".hidden" / "y.md") in out, out


def test_ac16_guard_the_memory_prestage_still_names_its_skips(env_bug216_surfaces, memdir):
    """GUARD: `--as-memory` prestage already returns the memory walk's skips."""
    from refmatrix.daemon import Daemon, _op_prestage_hashes
    d = Daemon(env_bug216_surfaces["root"])
    d.store = Store(env_bug216_surfaces["root"])
    d.store.init()
    try:
        res = _op_prestage_hashes(d, {"targets": [str(memdir)], "as_memory": True})
    finally:
        d.store.close()
    skipped = (res.get("walk_skipped") or {}).get("skipped_paths") or []
    assert str(memdir / ".hidden" / "y.md") in [str(p) for p in skipped], res


# ---- folded from test_bug216_watch_base.py: bug-216 — a project whose ROOT sits below a dot-dir or a dir named like an ignore dir must 

ANCESTORS = (".hidden", "build")
ROUTES_bug216_watch_base = ("watcher", "sync", "ingest-path", "op-ingest-gmd")


def _gmd_bug216_watch_base(doc_id: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "Fixture document"\ntags: [t]\n---\n\n'
            f"# Fixture document {{#root}}\n\nBody.\n")


@pytest.fixture(params=ANCESTORS)
def proj(request):
    base = Path(rmx_sandbox.short_root("b216w")).resolve()
    proj = base / request.param / "proj"
    for rel, doc_id in (("docs/d.md", "d"), ("build/x.md", "inner-build-x"),
                        ("dist/y.md", "inner-dist-y")):
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_gmd_bug216_watch_base(doc_id))
    root = proj / ".refmatrix"
    root.mkdir()
    s = Store(root)
    s.init()
    s.close()
    yield proj
    shutil.rmtree(base)


@pytest.mark.parametrize("route", ROUTES_bug216_watch_base)
def test_ac17_a_project_below_an_ignored_ancestor_still_syncs(route, proj, monkeypatch):
    root = proj / ".refmatrix"
    _run(route, proj, root, monkeypatch)
    s = _open(root)
    try:
        got = _ingested(s, proj)
    finally:
        s.close()
    assert "docs/d.md" in got, (
        f"{route}: nothing synced for a project under `{proj.parent.name}/`: {got}")
    assert not {"build/x.md", "dist/y.md"} & got, f"{route}: an in-project ignore dir leaked: {got}"


def test_ac17_watch_is_relevant_judges_paths_below_the_root(proj):
    from refmatrix.watch import is_relevant
    assert is_relevant(proj / "docs" / "d.md", proj) is True
    assert is_relevant(proj / "build" / "x.md", proj) is False
    assert is_relevant(proj / "dist" / "y.md", proj) is False


# ---- folded from test_bug241_rule_docs_reingest.py: bug-241 RED: `rmx reingest --force --no-sessions` must land the GMD rule docs as GMD. 

RMX = dev_rmx()
LANDING = REPO / "scripts" / "check-rel-landing.py"

OLD_RULES = ["CLAUDE.md", ".claude"]
NEW_RULES = [".claude", "!.claude/PROJECT_PROFILE.md"]


def _gmd_bug241_rule_docs_reingest(doc_id: str, body: str) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id} title"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n{body}")


FILES = {
    "CLAUDE.md": _gmd_bug241_rule_docs_reingest("claude", "## Section x {#x}\n\nRule text about frobnication.\n"),
    ".claude/PROJECT_PROFILE.md": _gmd_bug241_rule_docs_reingest(
        "project-profile", "## Section y {#y}\n\nProfile text about quuxing.\n"),
    ".claude/agents/other.md": _gmd_bug241_rule_docs_reingest("other-agent", "## Z {#z}\n\nMust stay out.\n"),
    "docs/cite.md": _gmd_bug241_rule_docs_reingest(
        "cite",
        "## Cites {#cites}\n\nCites both rule docs.\n\n"
        "rel: depends-on -> [[claude#x]]\n"
        "rel: depends-on -> [[project-profile#y]]\n"),
    "src/pkg/a.py": "def hello():\n    return bye()\n\n\ndef bye():\n    return 1\n",
}

# The minimal caches `_ingest_path_inner` takes as the primary source: one unit / one edge, so
# the pass returns n > 0 exactly as the live tree's caches do.
TLDR = {
    "metadata": (".tldr/cache/semantic/metadata.json", {"units": [
        {"qualified_name": "src/pkg/a.py::hello", "file": "src/pkg/a.py", "name": "hello",
         "unit_type": "function", "line": 1, "language": "python"}]}),
    "call_graph": (".tldr/cache/call_graph.json", {"edges": [
        {"from_file": "src/pkg/a.py", "from_func": "hello",
         "to_file": "src/pkg/a.py", "to_func": "bye"}]}),
}

PLAIN_ROWS = ["CLAUDE.md", ".claude/PROJECT_PROFILE.md"]


def _env(root: Path) -> dict:
    # This checkout's code in every child (the dev rmx's site-packages point at the dev tree).
    return {**dev_env(), "REFMATRIX_ROOT": str(root), "RMX_INVOCATION_SOURCE": "eval"}


def _rmx(env: dict, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run([str(RMX), *args], env=env, capture_output=True, text=True,
                          timeout=timeout)


def _write_ignore(root: Path, base: list[str], rules: list[str]) -> None:
    (root / ".refmatrix_ignore").write_text("\n".join(base + rules) + "\n")


def _seed_plain_rows(root: Path, proj: Path) -> None:
    """The rows an older store holds: kind doc, name = relpath, meta NULL, mtime stamped.
    Written with the daemon DOWN, on this throwaway store only."""
    from refmatrix.store import Store
    s = Store(root)
    try:
        with s.with_partition(proj.name):
            for rel in PLAIN_ROWS:
                p = proj / rel
                s.upsert_entity(kind="doc", name=rel, path=str(p))
                s.mark_tracked(str(p), p.stat().st_mtime)
    finally:
        s.close()


def _wait_sock(root: Path) -> None:
    for _ in range(120):
        if list(root.glob("*.sock")):
            return
        time.sleep(0.5)
    raise AssertionError(f"daemon socket never appeared under {root}")


CASES = [(tldr, prior, route)
         for route in ("reingest", "sync")
         for tldr in ("none", "metadata", "call_graph")
         for prior in ("fresh", "plain_row")]


@pytest.fixture(scope="module", params=CASES, ids=[f"{r}-tldr_{t}-{p}" for t, p, r in CASES])
def case(request):
    tldr, prior, route = request.param
    assert RMX.exists(), f"dev rmx missing at {RMX}"
    base = Path(rmx_sandbox.short_root("b241.")).resolve()
    proj = base / "proj"
    proj.mkdir()
    for rel, text in FILES.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    if tldr != "none":
        rel, payload = TLDR[tldr]
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload))
    (base / "mem").mkdir()
    root = proj / ".refmatrix"
    env = _env(root)
    out: dict = {"proj": proj, "root": root, "env": env, "base": base}
    try:
        r = _rmx(env, "init", "--path", str(proj), "--no-hooks", "--no-agents",
                 "--no-memory-hooks")
        assert r.returncode == 0, r.stdout + r.stderr
        ign = root / ".refmatrix_ignore"
        base_lines = ign.read_text().splitlines() if ign.exists() else []
        _write_ignore(root, base_lines, OLD_RULES)
        if prior == "plain_row":
            _seed_plain_rows(root, proj)
        r = _rmx(env, "daemon", "start", "--no-watch", timeout=180)
        assert r.returncode == 0, r.stdout + r.stderr
        _wait_sock(root)
        # The store as it stood before R4: one ingest under the OLD config.
        r = _rmx(env, "ingest", str(proj))
        out["old_ingest"] = r
        assert r.returncode == 0, r.stdout + r.stderr
        _write_ignore(root, base_lines, NEW_RULES)         # R4's edit
        if route == "reingest":
            r = _rmx(env, "reingest", "--force", "--no-sessions", "--no-embed",
                     "--memory-dir", str(base / "mem"), timeout=600)
        else:
            files = []
            for rel in ("CLAUDE.md", ".claude/PROJECT_PROFILE.md", "docs/cite.md"):
                files += ["-f", str(proj / rel)]
            r = _rmx(env, "sync", "--project-root", str(proj), *files)
        out["run"] = r
        assert r.returncode == 0, r.stdout + r.stderr
    finally:
        _rmx(env, "daemon", "stop", timeout=120)
    yield out
    shutil.rmtree(base, ignore_errors=True)


def _catalog(root: Path) -> Path:
    active = (root / "active").read_text().strip() if (root / "active").exists() else "A"
    cat = root / f"catalog.{active}.duckdb"
    assert cat.is_file(), f"no writer slot at {cat} (files: {sorted(p.name for p in root.iterdir())})"
    return cat


def _rows(root: Path, name: str) -> list[tuple]:
    import duckdb
    con = duckdb.connect(str(_catalog(root)), read_only=True)
    try:
        return con.execute("SELECT kind, name, path, meta FROM entities WHERE name = ?",
                           [name]).fetchall()
    finally:
        con.close()


def _says(c) -> str:
    return (f"\n--- run stdout ---\n{c['run'].stdout[-3000:]}"
            f"\n--- run stderr ---\n{c['run'].stderr[-2000:]}")


# `cite` is not a rule doc: it shows whether the miss is the rule docs' or every GMD doc's.
DOCS = [("claude", "x"), ("project-profile", "y"), ("cite", "cites")]


@pytest.mark.parametrize("doc_id,anchor", DOCS)
def test_the_rule_doc_has_a_gmd_doc_row(case, doc_id, anchor):
    rows = [r for r in _rows(case["root"], doc_id) if r[0] == "doc"]
    assert rows and all(r[3] and "gmd_version" in json.loads(r[3]) for r in rows), (
        f"no GMD doc row named {doc_id!r} (rows: {rows}); plain rows: "
        f"{[_rows(case['root'], p) for p in PLAIN_ROWS]}" + _says(case))


@pytest.mark.parametrize("doc_id,anchor", DOCS)
def test_the_rule_doc_has_its_anchor_node(case, doc_id, anchor):
    rows = _rows(case["root"], f"{doc_id}#{anchor}")
    assert rows, f"no anchor node {doc_id}#{anchor}" + _says(case)


def test_the_rest_of_dot_claude_stays_out(case):
    """Guard: the re-include is the profile only."""
    assert not _rows(case["root"], "other-agent"), "an ignored .claude doc was ingested"
    assert not _rows(case["root"], ".claude/agents/other.md")


def test_check_rel_landing_shows_no_unresolved_rule_doc_citation(case):
    r = subprocess.run([sys.executable, str(LANDING), str(_catalog(case["root"])),
                        str(case["proj"]), "--json"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    res = json.loads(r.stdout)
    by_doc = res["unresolved_by_target_doc"]
    bad = {k: v for k, v in by_doc.items() if k in ("claude", "project-profile")}
    assert not bad, (f"target_unresolved for the rule docs: {bad} (full: {res})"
                     + _says(case))
    # The only authored rel: lines are docs/cite.md's two; both must land (a file that never
    # reached the GMD pass would count `file_not_ingested` instead and hide from `by_doc`).
    assert (res["authored"], res["landed"]) == (2, 2), f"recount: {res}" + _says(case)


# ---- folded from test_bug241_r2_l112.py: 0.83.1 ch-bsd r1 fold (ruling L112): REDs for S1, S2 and M1. 

N_MD = 25          # > 10: the GMD pass's own yield cadence, and > yield_every below
YIELD_EVERY = 5

METADATA = (".tldr/cache/semantic/metadata.json", {"units": [
    {"qualified_name": "src/pkg/a.py::hello", "file": "src/pkg/a.py", "name": "hello",
     "unit_type": "function", "line": 1, "language": "python"}]})
CALL_GRAPH = (".tldr/cache/call_graph.json", {"edges": [
    {"from_file": "src/pkg/a.py", "from_func": "hello",
     "to_file": "src/pkg/a.py", "to_func": "bye"}]})
CACHES = {"metadata": METADATA, "call_graph": CALL_GRAPH, "none": None}

# The registered patch (task 31.1 R4): `rmx` with `ingest_gmd_paths` raising.
PATCHED_RMX = REPO / "tests" / "fixtures" / "rmx_gmd_pass_raises.py"
PATCHED_MESSAGE = "injected GMD pass failure"


def _gmd_bug241_r2_l112(doc_id: str, i: int) -> str:
    return (f'---\ngmd: "0.1"\nid: {doc_id}\ntitle: "{doc_id}"\ntags: [t]\n---\n\n'
            f"# {doc_id} {{#root}}\n\n## Part {i} {{#p{i}}}\n\nBody {i} about frobnication.\n")


def _project(base_bug241_r2_l112: Path, cache: str, *, n_md: int = 3, extra: "dict | None" = None) -> Path:
    """A code+docs tree: one Python file, `n_md` GMD docs, `extra` ({relpath: str | bytes}) and
    the tldr cache named by `cache`."""
    proj = base_bug241_r2_l112 / "proj"
    files = {"src/pkg/a.py": "def hello():\n    return bye()\n\n\ndef bye():\n    return 1\n"}
    for i in range(n_md):
        files[f"docs/d{i:02d}.md"] = _gmd_bug241_r2_l112(f"d{i:02d}", i)
    files.update(extra or {})
    for rel, text in files.items():
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text)
    if CACHES[cache] is not None:
        rel, payload = CACHES[cache]
        p = proj / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload))
    return proj


def _env_bug241_r2_l112(root: Path) -> dict:
    return {**dev_env(), "REFMATRIX_ROOT": str(root), "RMX_INVOCATION_SOURCE": "eval"}


def _rmx_bug241_r2_l112(env: dict, *args: str, timeout: int = 300, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(RMX), *args], env=env, capture_output=True, text=True,
                          timeout=timeout, **kw)


def _init(proj: Path) -> tuple[Path, dict]:
    root = proj / ".refmatrix"
    env = _env_bug241_r2_l112(root)
    r = _rmx_bug241_r2_l112(env, "init", "--path", str(proj), "--no-hooks", "--no-agents", "--no-memory-hooks")
    assert r.returncode == 0, r.stdout + r.stderr
    return root, env


def _start(root: Path, env: dict) -> None:
    r = _rmx_bug241_r2_l112(env, "daemon", "start", "--no-watch", timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    for _ in range(120):
        if list(root.glob("*.sock")):
            return
        time.sleep(0.5)
    raise AssertionError(f"daemon socket never appeared under {root}")


def _patched(env: dict, *args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    """The CLI as the registered patch script (task 31.1 R4): `ingest_gmd_paths` raises."""
    return subprocess.run([sys.executable, str(PATCHED_RMX), *args], env=env,
                          capture_output=True, text=True, timeout=timeout)


def _start_patched(root: Path, env: dict) -> subprocess.Popen:
    """The daemon AS the patch script, in the foreground (task 31.1 `#r4-where`): registered on
    the sandbox spawn ledger, its store under the `short_root` the `base` fixture made. Stop it
    with `_stop_patched`."""
    from refmatrix import daemon as daemon_mod
    log = (root / "patched-daemon.out").open("wb")
    proc = subprocess.Popen([sys.executable, str(PATCHED_RMX), "daemon", "start", "--no-watch",
                             "--no-detach"], env=env, stdout=log, stderr=subprocess.STDOUT)
    log.close()
    for _ in range(240):
        if proc.poll() is not None:
            break
        if daemon_mod.ping(root):
            rmx_sandbox.register_spawn(proc.pid, root, "31.1 R4: the patched foreground daemon")
            return proc
        time.sleep(0.25)
    out = (root / "patched-daemon.out").read_text(errors="replace")
    proc.kill()
    raise AssertionError(f"the patched daemon never answered under {root} "
                         f"(exit {proc.poll()}):\n{out[-2000:]}")


def _stop_patched(proc: subprocess.Popen, env: dict) -> None:
    _rmx_bug241_r2_l112(env, "daemon", "stop", timeout=120)
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        raise AssertionError("the patched foreground daemon did not exit on `rmx daemon stop`")


@pytest.fixture
def base_bug241_r2_l112():
    assert RMX.exists(), f"dev rmx missing at {RMX}"
    b = Path(rmx_sandbox.short_root("b241r2.")).resolve()
    yield b
    shutil.rmtree(b, ignore_errors=True)


# ---- S1 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("cache,phase", [
    ("metadata", "code+docs: markdown/gmd"),     # `_ingest_path_inner` -> the GMD pass
    ("call_graph", "code+docs: markdown/gmd"),
    ("none", "code+docs: tldr/tree"),            # `_ingest_tree` -> the GMD pass
])
def test_s1_a_cooperative_ingest_yields_during_the_markdown_gmd_pass(base_bug241_r2_l112, cache, phase):
    from refmatrix.ingest import ingest_path
    from refmatrix.store import Store
    proj = _project(base_bug241_r2_l112, cache, n_md=N_MD)
    root = proj / ".refmatrix"
    root.mkdir()
    current = {"phase": None}
    yields: dict = {}

    def _progress(name: str, done: int = 0, total: int = 0) -> None:
        current["phase"] = name

    def _yield() -> None:
        yields[current["phase"]] = yields.get(current["phase"], 0) + 1

    s = Store(root)
    try:
        with s.with_partition("proj"):
            ingest_path(s, proj, yield_lock=_yield, yield_every=YIELD_EVERY,
                        progress_cb=_progress)
            gmd_docs = sum(1 for i in range(N_MD) if s.get_entity("doc", f"d{i:02d}"))
    finally:
        s.close()
    assert gmd_docs == N_MD, f"the GMD pass ingested {gmd_docs}/{N_MD} docs (fixture broken)"
    # >= 2, not > 0: one yield after the whole pass would still hold the lock throughout.
    assert yields.get(phase, 0) >= 2, (
        f"no yield during the markdown GMD pass ({N_MD} docs, yield_every={YIELD_EVERY}, "
        f"cache={cache}): the store lock is held for the whole pass; yields by phase: {yields}")


# ---- S2 ---------------------------------------------------------------------------------


@pytest.fixture(params=["metadata", "none"])
def patched_daemon(base_bug241_r2_l112, request):
    """A clean tree, its daemon the patch script: the GMD pass raises (task 31.1 R4)."""
    proj = _project(base_bug241_r2_l112, request.param)
    root, env = _init(proj)
    proc = _start_patched(root, env)
    try:
        yield {"proj": proj, "root": root, "env": env}
    finally:
        _stop_patched(proc, env)


def test_s2_the_ingest_op_result_counts_a_failed_gmd_pass(patched_daemon):
    from refmatrix import daemon as daemon_mod
    c = patched_daemon
    r = daemon_mod.call(c["root"], "ingest_path", {"path": str(c["proj"])},
                        timeout=180, retries=0)
    assert r.get("ok"), f"the ingest op itself failed: {r}"
    res = r.get("result") or {}
    counts = {k: v for k, v in res.items()
              if "gmd" in k.lower() and isinstance(v, int) and not isinstance(v, bool)}
    assert any(v > 0 for v in counts.values()), (
        f"a GMD pass that raised is not counted in the op result: {res}")
    assert PATCHED_MESSAGE in str(res.get("gmd_pass_error")), (
        f"the op result does not carry the patched pass's error: {res}")


@pytest.mark.parametrize("route", ["daemon", "in_process"])
def test_s2_rmx_ingest_fails_loudly_naming_the_gmd_pass(base_bug241_r2_l112, route):
    """`daemon`: the daemon is the patch script, the CLI the unpatched `rmx`. `in_process`: no
    daemon, the CLI is the patch script (task 31.1 R4)."""
    proj = _project(base_bug241_r2_l112, "metadata")
    root, env = _init(proj)
    proc = _start_patched(root, env) if route == "daemon" else None
    try:
        r = _rmx_bug241_r2_l112(env, "ingest", str(proj)) if route == "daemon" else _patched(env, "ingest",
                                                                               str(proj))
    finally:
        if proc is not None:
            _stop_patched(proc, env)
    out = r.stdout + r.stderr
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert r.returncode != 0, f"`rmx ingest` exited 0 after the GMD pass failed:\n{out}"
    assert any("gmd" in ln.lower() for ln in errs), (
        f"no `Error:` line naming the GMD pass; Error lines: {errs}\n{out}")
    assert any(PATCHED_MESSAGE in ln for ln in errs), (
        f"the `Error:` line does not carry the patched pass's error: {errs}\n{out}")


def test_s2_guard_a_clean_tree_ingests_quietly(base_bug241_r2_l112):
    """The loud path is for a failure only: the same tree without the bad file exits 0."""
    proj = _project(base_bug241_r2_l112, "metadata")
    root, env = _init(proj)
    _start(root, env)
    try:
        r = _rmx_bug241_r2_l112(env, "ingest", str(proj))
    finally:
        _rmx_bug241_r2_l112(env, "daemon", "stop", timeout=120)
    assert r.returncode == 0 and "Error:" not in r.stdout + r.stderr, r.stdout + r.stderr


# ---- M1 ---------------------------------------------------------------------------------


def test_m1_a_file_target_is_refused_naming_sync_while_the_daemon_is_busy(base_bug241_r2_l112):
    from refmatrix import discovery
    proj = _project(base_bug241_r2_l112, "none")
    root, env = _init(proj)
    _start(root, env)
    pid = discovery.daemon_status(root).get("pid")
    assert pid, "no daemon pid"
    os.kill(pid, signal.SIGSTOP)               # alive, not answering: `busy`
    try:
        st = discovery.daemon_status(root, retries=0)
        assert st.get("busy") and not st.get("up"), f"the daemon is not busy: {st}"
        r = _rmx_bug241_r2_l112(env, "ingest", str(proj / "docs" / "d00.md"), timeout=180)
    finally:
        os.kill(pid, signal.SIGCONT)
        _rmx_bug241_r2_l112(env, "daemon", "stop", timeout=120)
    out = r.stdout + r.stderr
    errs = [ln for ln in out.splitlines() if ln.startswith("Error:")]
    assert r.returncode != 0, out
    assert len(errs) == 1 and "rmx sync -f" in errs[0], (
        f"a file target under a busy daemon must get the `rmx sync -f` refusal: {errs}\n{out}")
    assert "busy" not in errs[0], f"the busy message won over the file refusal: {errs[0]!r}"


# ---- folded from test_bug241_r3_l114.py: 0.83.1 ch-bsd r2 fold (ruling L114): REDs for M1 and M2. 

DAEMON_YIELD_EVERY = 200     # `_op_ingest_path`: RMX_INGEST_YIELD_EVERY_UNITS default
N_DOCS = 12
TOP_LEVEL = ("error", "warning", "warnings", "failure", "failures")


# ---- M1 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("cache,phase", [
    ("metadata", "code+docs: markdown/gmd"),
    ("none", "code+docs: tldr/tree"),
])
def test_m1_the_gmd_pass_yields_per_doc_under_the_daemons_code_cadence(base_bug241_r2_l112, cache, phase):
    from refmatrix.ingest import ingest_path
    from refmatrix.store import Store
    proj = _project(base_bug241_r2_l112, cache, n_md=N_DOCS)
    root = proj / ".refmatrix"
    root.mkdir()
    current = {"phase": None}
    yields: dict = {}

    def _progress(name: str, done: int = 0, total: int = 0) -> None:
        current["phase"] = name

    def _yield() -> None:
        yields[current["phase"]] = yields.get(current["phase"], 0) + 1

    s = Store(root)
    try:
        with s.with_partition("proj"):
            ingest_path(s, proj, yield_lock=_yield, yield_every=DAEMON_YIELD_EVERY,
                        progress_cb=_progress)
            gmd_docs = sum(1 for i in range(N_DOCS) if s.get_entity("doc", f"d{i:02d}"))
    finally:
        s.close()
    assert gmd_docs == N_DOCS, f"the GMD pass ingested {gmd_docs}/{N_DOCS} docs (fixture broken)"
    assert yields.get(phase, 0) >= N_DOCS, (
        f"the GMD pass yielded {yields.get(phase, 0)} times over {N_DOCS} docs with the "
        f"daemon's yield_every={DAEMON_YIELD_EVERY}: it inherits the code-unit cadence, not the "
        f"GMD op's per-doc one; yields by phase: {yields}")


# ---- M2 ---------------------------------------------------------------------------------


def _run_job(base_bug241_r2_l112, *, patched: bool) -> dict:
    """`rmx_ingest(path=<tree>)` through the verb on a real daemon; the finished job record.
    `patched`: the daemon is the patch script, whose GMD pass raises (task 31.1 R4)."""
    from refmatrix.verbs import VERBS
    proj = _project(base_bug241_r2_l112, "metadata")
    root, env = _init(proj)
    proc = None
    if patched:
        proc = _start_patched(root, env)
    else:
        _start(root, env)
    try:
        started = VERBS["rmx_ingest"].run(root, {"path": str(proj)})
        job_id = started["job_id"]
        job: dict = {}
        for _ in range(360):
            job = VERBS["rmx_ingest_status"].run(root, {"job_id": job_id}).get("job") or {}
            if job.get("status") != "running":
                break
            time.sleep(0.5)
        assert job.get("status") != "running", f"the job never finished: {job}"
        return job
    finally:
        if proc is not None:
            _stop_patched(proc, env)
        else:
            _rmx_bug241_r2_l112(env, "daemon", "stop", timeout=120)


def _top_level_reports(job: dict) -> dict:
    return {k: job[k] for k in TOP_LEVEL if job.get(k)}


def test_m2_a_failed_gmd_pass_is_reported_at_the_top_of_the_job_record(base_bug241_r2_l112):
    job = _run_job(base_bug241_r2_l112, patched=True)
    reports = _top_level_reports(job)
    assert "gmd" in json.dumps(reports, default=str).lower(), (
        f"the agent route reports a failed GMD pass only inside `result`: status="
        f"{job.get('status')!r}, top-level reports={reports}, result={job.get('result')}")
    assert PATCHED_MESSAGE in json.dumps(reports, default=str), (
        f"the job record does not carry the patched pass's error: {reports}")
    assert job.get("status") in ("error", "done"), job


def test_m2_guard_a_clean_trees_job_ends_done_with_no_report(base_bug241_r2_l112):
    job = _run_job(base_bug241_r2_l112, patched=False)
    assert job.get("status") == "done", job
    assert not _top_level_reports(job), f"a clean ingest carries a report: {job}"
