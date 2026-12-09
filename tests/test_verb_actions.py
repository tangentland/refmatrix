"""The verb-it backlog verbs as `rmx_*` actions: infra, canon, curation, curator, focus, graph,
matrix, refine, session, taxonomy (task 3.7).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 18 round, bug and task files; each
section below the first is headed by the file it came from.

Task 3.7 batch A — the shared verb-layer infrastructure (RED).

Spec: workflow/finished/plans/plan-3-verbs-parity-tasks/task-3.7-verb-it-backlog.md
  #c3   `verbs.snapshot_read(root, fn, *, partition)` — a per-call read-only open of
        `catalog.read.duckdb`, never cached, never the writer slot; daemon up with no
        snapshot is BUSY worded as a read; a truly ABSENT daemon opens the store
        read-only in-process EVEN when an old snapshot exists; busy is never absent;
        the result carries `source`.
  #c4a  `verbs.local_write(root, fn, *, partition)` — the ONE in-process write
        helper for the absent-daemon case; a read-then-write call does its reads on
        the writer handle (bug-135 `StaleDuckDBInstance`).
  #c6   `verbs.ACTION_DEFAULTS[(verb, action)]` resolves a param whose default
        differs by action; `rmx_focus.top` is `int | None = None`.
  #c1   every new verb is an MCP tool generated from its signature.

Interpretation (named in the RED report): `snapshot_read` returns `fn`'s dict with a
`source` key added ("the result dict carries source").
"""
from __future__ import annotations

import inspect
import typing
from pathlib import Path

import pytest

import refmatrix.mcp as mcp
from refmatrix import discovery, verbs
from refmatrix.store import Store
from tests.task3_7_helpers import (add_entities, init_store, make_snapshot, rm,
                                   short_root)
from tests.test_hook_install_and_promote import _PingOnlyDaemon, _SilentDaemon
from refmatrix import search
from tests.task3_7_helpers import FakeDaemon, graph_store
from tests.test_verb_daemon_states import up_without_replica
from refmatrix import daemon as dm
from tests.task3_7_helpers import entity_names
import ast
import json
import os
import re
import stat
import time
import uuid
from click.testing import CliRunner
from refmatrix import cli as cli_mod
from refmatrix import gmd_curator
from refmatrix import stm as stm_mod
import click
from refmatrix import hub as hub_mod
from tests.task3_7_helpers import HashEmbedder
import fcntl
import threading
from refmatrix import taxonomy as tax
import subprocess
import sys
from refmatrix import hooks as hooks_mod
import shutil
import signal
import tempfile
import textwrap
import numpy as np
from refmatrix import embedder as embedder_mod
from refmatrix import modelsrv
from refmatrix import recall as recall_mod
from refmatrix import subproc
import rmx_sandbox
from refmatrix.subproc import WorkerError
from tests.test_shared_worker_readoption import _FakePrivate, _StubHub
import gc
import logging
import socket
import weakref
from refmatrix.subproc import recv_frame, send_frame
from tests.test_shared_worker_readoption import _version
import math


@pytest.fixture
def absent_store(monkeypatch):
    """A real store with NO daemon (no pid, no socket): the bootstrap case."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, root = short_root("r37a-")
    init_store(root, [("concept", "alpha")])
    yield root
    rm(base)


def _has(name):
    return lambda s: {"found": s.get_entity("concept", name) is not None}


# ---- C3: snapshot_read ------------------------------------------------------


def test_snapshot_read_exists_with_the_specified_signature():
    sig = inspect.signature(verbs.snapshot_read)
    params = list(sig.parameters)
    assert params[:2] == ["root", "fn"], params
    assert sig.parameters["partition"].kind is inspect.Parameter.KEYWORD_ONLY


def test_absent_daemon_without_snapshot_reads_in_process_read_only(absent_store):
    p = discovery.store_name(absent_store)
    wrote: list = []

    def fn(s):
        try:
            s.upsert_entity("concept", "sneaky")
            wrote.append("write accepted")
        except Exception as e:  # noqa: BLE001 — the read-only refusal is the point
            wrote.append(type(e).__name__)
        return {"found": s.get_entity("concept", "alpha") is not None}
    out = verbs.snapshot_read(absent_store, fn, partition=p)
    assert out["found"] is True, out
    assert out["source"] == "in-process", out
    assert wrote and wrote[0] != "write accepted", "snapshot_read handed fn a WRITABLE store"


def test_absent_daemon_with_a_stale_snapshot_still_reads_in_process(absent_store):
    """r2 S2: with no daemon the snapshot is stale; a row written in-process after
    it must be visible to the next read."""
    p = discovery.store_name(absent_store)
    make_snapshot(absent_store)
    add_entities(absent_store, [("concept", "late")])
    out = verbs.snapshot_read(absent_store, _has("late"), partition=p)
    assert out == {"found": True, "source": "in-process"}, out


def test_daemon_up_without_snapshot_is_busy_worded_as_a_read(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _PingOnlyDaemon(seeded=True)
    try:
        assert not (d.root / "catalog.read.duckdb").exists()
        called: list = []
        with pytest.raises(verbs.VerbBusyError) as ei:
            verbs.snapshot_read(d.root, lambda s: called.append(1) or {},
                                partition=discovery.store_name(d.root))
        assert "no read snapshot yet" in str(ei.value), str(ei.value)
        assert "write" not in str(ei.value).lower(), ("a read must not be worded as a write",
                                                      str(ei.value))
        assert called == []
    finally:
        d.close()


def test_busy_daemon_without_snapshot_is_busy_never_in_process(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon(seeded=True)
    try:
        called: list = []
        with pytest.raises(verbs.VerbBusyError):
            verbs.snapshot_read(d.root, lambda s: called.append(1) or {},
                                partition=discovery.store_name(d.root))
        assert called == [], "a busy daemon was treated as absent (in-process open)"
    finally:
        d.close()


def test_busy_daemon_with_snapshot_reads_the_snapshot_not_the_primary(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    try:
        init_store(d.root, [("concept", "alpha")])
        make_snapshot(d.root)
        add_entities(d.root, [("concept", "after_snap")])   # primary only
        p = discovery.store_name(d.root)
        out = verbs.snapshot_read(d.root, _has("alpha"), partition=p)
        assert out == {"found": True, "source": "snapshot"}, out
        out2 = verbs.snapshot_read(d.root, _has("after_snap"), partition=p)
        assert out2 == {"found": False, "source": "snapshot"}, (
            "a busy daemon's read reached the primary catalog", out2)
    finally:
        d.close()


def test_snapshot_read_opens_per_call_and_never_caches(monkeypatch):
    """bug-136: `search.cached_replica` caches a Store for the life of `rmx mcp`.
    A re-written snapshot must be seen by the very next call."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    try:
        init_store(d.root, [("concept", "alpha")])
        make_snapshot(d.root)
        p = discovery.store_name(d.root)
        assert verbs.snapshot_read(d.root, _has("fresh"), partition=p)["found"] is False
        add_entities(d.root, [("concept", "fresh")])
        make_snapshot(d.root)
        assert verbs.snapshot_read(d.root, _has("fresh"), partition=p)["found"] is True, (
            "snapshot_read served a cached handle over a rotated snapshot")
    finally:
        d.close()


def test_snapshot_read_refuses_a_replica_path_that_is_the_writer_slot(monkeypatch):
    """C3: "refuses any file that is not the replica (never the active writer
    slot)". A `catalog.read.duckdb` symlinked at the primary is the writer's file."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    try:
        init_store(d.root, [("concept", "alpha")])
        primary = Path(Store(d.root).db_path)
        (d.root / "catalog.read.duckdb").symlink_to(primary)
        called: list = []
        with pytest.raises(verbs.VerbError):
            verbs.snapshot_read(d.root, lambda s: called.append(1) or {},
                                partition=discovery.store_name(d.root))
        assert called == [], "fn ran against the writer slot"
    finally:
        d.close()


def test_snapshot_read_honours_the_partition(absent_store):
    add_entities(absent_store, [("concept", "only_in_px")], partition="px")
    out = verbs.snapshot_read(absent_store, _has("only_in_px"), partition="px")
    assert out["found"] is True, out
    out2 = verbs.snapshot_read(absent_store, _has("only_in_px"),
                               partition=discovery.store_name(absent_store))
    assert out2["found"] is False, out2


# ---- C4a: local_write -------------------------------------------------------


def test_local_write_exists_with_the_specified_signature():
    sig = inspect.signature(verbs.local_write)
    assert list(sig.parameters)[:2] == ["root", "fn"]
    assert sig.parameters["partition"].kind is inspect.Parameter.KEYWORD_ONLY


def test_local_write_writes_in_process_and_closes_the_writer(absent_store):
    """The `_memory_write` local-fallback shape: open read-write, run fn, CLOSE.
    A leaked writer handle makes the next read-only open in this process raise
    bug-135's `StaleDuckDBInstance … already attached`."""
    out = verbs.local_write(absent_store, lambda s: {"id": s.upsert_entity("concept", "w1")},
                            partition="pw")
    assert out["source"] == "in-process", out
    assert isinstance(out["id"], int)
    ro = Store(absent_store, read_only=True)
    try:
        with ro.with_partition("pw"):
            assert ro.get_entity("concept", "w1") is not None
    finally:
        ro.close()


def test_read_then_write_in_one_local_write_call_with_a_stale_snapshot(absent_store):
    """r3 M3: the reads happen inside `local_write`'s fn on the writer handle —
    never a `snapshot_read` in-process handle held while the writer opens."""
    p = discovery.store_name(absent_store)
    make_snapshot(absent_store)

    def fn(s):
        before = s.get_entity("concept", "alpha") is not None
        s.upsert_entity("concept", "beta")
        return {"before": before, "after": s.get_entity("concept", "beta") is not None}
    out = verbs.local_write(absent_store, fn, partition=p)
    assert out == {"before": True, "after": True, "source": "in-process"}, out


# ---- C6: action defaults -----------------------------------------------------


def test_action_defaults_resolve_the_focus_top_conflict():
    """r1 S1: focus `top` is 20 for `context` and 60 for `topics`."""
    ad = verbs.ACTION_DEFAULTS
    assert ad[("rmx_focus", "context")]["top"] == 20
    assert ad[("rmx_focus", "topics")]["top"] == 60
    assert ad[("rmx_focus", "tail")]["n"] == 20
    sig = inspect.signature(verbs.focus)
    assert sig.parameters["top"].default is None, "a per-action default is typed X | None = None"
    hint = typing.get_type_hints(verbs.focus)["top"]
    assert type(None) in typing.get_args(hint), hint


def test_action_defaults_keys_name_real_verbs_and_actions():
    for (vname, action), params in verbs.ACTION_DEFAULTS.items():
        assert vname in verbs.VERBS, vname
        hint = typing.get_type_hints(verbs.VERBS[vname].fn).get("action")
        assert hint is not None and action in typing.get_args(hint), (vname, action)
        sig = inspect.signature(verbs.VERBS[vname].fn)
        for p in params:
            assert p in sig.parameters, f"{vname}.{action}: {p} is not a verb param"


# ---- C1: the batch-A verbs are MCP tools generated from their signatures -----

_BATCH_A_ACTIONS = {
    "rmx_focus": {"context", "tail", "show", "topics", "subject", "subjects", "clear_subject",
                  "composite", "export", "detour", "detours", "return", "clear",
                  "summarize",                   # 24.2a R7 (L421 (7))
                  "call_text"},                  # 24.6 R9 (C4)
    "rmx_curate": {"protect", "unprotect", "noise", "unnoise", "forget"},
    "rmx_taxonomy": {"list", "add", "remove"},
    "rmx_curator": {"status", "drain"},
}


@pytest.mark.parametrize("vname", sorted(_BATCH_A_ACTIONS))
def test_batch_a_verb_is_a_generated_mcp_tool_with_its_actions(vname):
    assert vname in verbs.VERBS, f"{vname} is not a verb"
    assert vname in mcp.TOOLS, f"{vname} is not an MCP tool"
    schema = mcp.TOOLS[vname]["schema"]
    assert schema == verbs.VERBS[vname].schema
    assert set(schema["properties"]["action"]["enum"]) == _BATCH_A_ACTIONS[vname]


def test_rmx_focus_defaults_to_context_for_existing_mcp_callers():
    assert verbs.VERBS["rmx_focus"].defaults.get("action") == "context"


def test_curate_forget_defaults_to_a_dry_run_and_no_broad():
    d = verbs.VERBS["rmx_curate"].defaults
    assert d.get("dry_run") is True and d.get("broad") is False, d


# ---- folded from test_task3_7_canon.py: Task 3.7 batch B — `rmx_canon(action=find|siblings|link)` (RED). 

@pytest.fixture
def root(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37k-")
    yield r
    rm(base)


# ---- find -------------------------------------------------------------------------


def test_find_with_no_live_store_carries_an_empty_skipped(root, monkeypatch):
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    monkeypatch.setattr(search, "_live_roots", lambda: ([], []))
    out = verbs.canon(root, action="find", concept="alpha")
    assert out["projects"] == [] and out["skipped"] == [], out


def test_find_names_a_store_it_could_not_read(root, up_without_replica, monkeypatch):
    """A REAL up daemon whose replica is missing: the store lands in `skipped`,
    never a silent omission (r6 #s-3's shape, as rmx_where)."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [up_without_replica.root])
    out = verbs.canon(root, action="find", concept="held_row")
    assert out["skipped"], out
    assert any(str(up_without_replica.root) in str(s.get("root")) for s in out["skipped"]), out


# ---- siblings ---------------------------------------------------------------------


def _two_partitions_one_canon(root):
    p = discovery.store_name(root)
    s = Store(root)
    s.init()
    try:
        with s.with_partition(p):
            a = s.add_concept("alpha")
            s.link_canon(a, "canon", "Alpha")
        with s.with_partition("other"):
            b = s.add_concept("alpha_other")
            s.link_canon(b, "canon", "Alpha")
    finally:
        s.close()


def test_siblings_with_no_daemon_reads_in_process(root):
    _two_partitions_one_canon(root)
    out = verbs.canon(root, action="siblings", concept="alpha")
    assert [r["name"] for r in out["rows"]] == ["alpha_other"], out
    assert out["rows"][0]["partition_name"] == "other"
    assert out["source"] == "in-process"


def test_siblings_of_an_unknown_concept_is_a_verb_error(root):
    _two_partitions_one_canon(root)
    with pytest.raises(verbs.VerbError):
        verbs.canon(root, action="siblings", concept="nope")


# ---- link -------------------------------------------------------------------------


@pytest.fixture
def snap_store(root):
    ids = graph_store(root)
    make_snapshot(root)
    return root, ids


def test_link_is_one_classified_write_through_link_canon(snap_store, monkeypatch):
    root, ids = snap_store
    fd = FakeDaemon({"link_canon": {"ok": True, "result": {"canon_id": 4242}}}).install(monkeypatch)
    out = verbs.canon(root, action="link", concept="alpha", canon_name="Alpha")
    _op, args, timeout, retries = fd.last("link_canon")
    assert args["concept"] == "alpha", ("remedy r1 R-S1: the op resolves the NAME", args)
    assert args["canon_partition"] == "canon" and args["canon_concept_name"] == "Alpha"
    assert args["partition"] == discovery.store_name(root)
    assert timeout == 60.0 and retries == 0, (timeout, retries)
    assert out["canon_id"] == 4242


def test_link_canon_name_defaults_to_the_concept(snap_store, monkeypatch):
    root, _ids = snap_store
    fd = FakeDaemon({"link_canon": {"ok": True, "result": {"canon_id": 1}}}).install(monkeypatch)
    verbs.canon(root, action="link", concept="alpha")
    assert fd.last("link_canon")[1]["canon_concept_name"] == "alpha"


def test_link_forwards_the_cli_partition(root, monkeypatch):
    graph_store(root, partition="px")
    make_snapshot(root)
    fd = FakeDaemon({"link_canon": {"ok": True, "result": {"canon_id": 1}}}).install(monkeypatch)
    verbs.canon(root, action="link", concept="alpha", partition="px")
    assert fd.last("link_canon")[1]["partition"] == "px"


def test_link_timeout_is_busy_and_not_confirmed(snap_store, monkeypatch):
    root, _ids = snap_store
    FakeDaemon({"link_canon": TimeoutError("timed out")}).install(monkeypatch)
    with pytest.raises(verbs.VerbBusyError) as ei:
        verbs.canon(root, action="link", concept="alpha")
    assert "not confirmed" in str(ei.value), str(ei.value)


def test_link_refusal_carries_the_daemons_words(snap_store, monkeypatch):
    root, _ids = snap_store
    FakeDaemon({"link_canon": {"ok": False, "error": "CANARY-canon-no"}}).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.canon(root, action="link", concept="alpha")
    assert "CANARY-canon-no" in str(ei.value)


def test_link_of_an_unknown_concept_is_the_daemons_refusal(snap_store, monkeypatch):
    """Remedy r1 R-S1: the op resolves the name under the writer, so an unknown concept
    is the daemon's refusal, carried as a VerbError."""
    root, _ids = snap_store
    FakeDaemon({"link_canon": {"ok": False, "error": "ValueError: no concept named 'nope'"}}
               ).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.canon(root, action="link", concept="nope")
    assert "nope" in str(ei.value)


def test_link_with_no_daemon_writes_in_process(root):
    graph_store(root)
    out = verbs.canon(root, action="link", concept="alpha", canon_name="Alpha")
    assert out["source"] == "in-process" and isinstance(out["canon_id"], int), out
    s = Store(root, partition="canon")
    try:
        assert s.get_entity("concept", "Alpha") is not None
    finally:
        s.close()


# ---- folded from test_task3_7_curation.py: Task 3.7 batch A — `rmx_curate` (RED). ---------------

_FLAGS = {"protect": ("protected", True), "unprotect": ("protected", False),
          "noise": ("noise", True), "unnoise": ("noise", False)}


@pytest.fixture
def root_task3_7_curation(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37c-")
    yield r
    rm(base)


def _flag_answer(args):
    return {"ok": True, "result": {"count": len(args.get("names") or []) or 3,
                                   "names": list(args.get("names") or ["a", "b", "c"])}}


def _forget_answer(args):
    names = list(args.get("names") or ["c1", "c2", "c3"])
    if args.get("dry_run"):
        return {"ok": True, "result": {"forgotten": 0, "names": names, "dry_run": True}}
    return {"ok": True, "result": {"forgotten": len(names), "names": names, "dry_run": False}}


@pytest.mark.parametrize("action", sorted(_FLAGS))
def test_flag_actions_send_set_flag_with_the_selector_and_partition(root_task3_7_curation, monkeypatch, action):
    fd = FakeDaemon({"set_flag": _flag_answer}).install(monkeypatch)
    out = verbs.curate(root_task3_7_curation, action=action, names=["a"], like="x%", partition="px")
    _op, args, timeout, retries = fd.last("set_flag")
    flag, value = _FLAGS[action]
    assert args["flag"] == flag and bool(args["value"]) is value, args
    assert args["names"] == ["a"] and args["like"] == "x%", args
    assert args["partition"] == "px", "C7: the CLI's -p partition must reach the op"
    assert timeout == 60.0 and retries == 0, (timeout, retries)
    assert out["count"] == 1 and out["names"] == ["a"], out


def test_flag_action_without_partition_uses_the_project_partition(root_task3_7_curation, monkeypatch):
    fd = FakeDaemon({"set_flag": _flag_answer}).install(monkeypatch)
    verbs.curate(root_task3_7_curation, action="protect", names=["a"])
    assert fd.last("set_flag")[1]["partition"] == discovery.store_name(root_task3_7_curation)


@pytest.mark.parametrize("action", ["protect", "unprotect", "noise", "unnoise", "forget"])
def test_a_selector_is_required(root_task3_7_curation, monkeypatch, action):
    fd = FakeDaemon({}).install(monkeypatch)
    with pytest.raises(verbs.VerbArgsError):
        verbs.curate(root_task3_7_curation, action=action)
    assert fd.calls == [], "a selector-less curate reached the daemon"


def test_forget_defaults_to_a_dry_run(root_task3_7_curation, monkeypatch):
    fd = FakeDaemon({"forget": _forget_answer}).install(monkeypatch)
    out = verbs.curate(root_task3_7_curation, action="forget", names=["n1", "n2"])
    assert [c[1].get("dry_run") for c in fd.calls if c[0] == "forget"] == [True], fd.calls
    assert out["names"] == ["n1", "n2"] and out["dry_run"] is True, out


@pytest.mark.parametrize("sel", [{"kind": "code"}, {"namespace": "query"},
                                 {"kind": "doc", "namespace": "query"}])
def test_a_broad_destructive_forget_needs_broad_and_names_the_count(root_task3_7_curation, monkeypatch, sel):
    fd = FakeDaemon({"forget": _forget_answer}).install(monkeypatch)
    with pytest.raises(verbs.VerbArgsError) as ei:
        verbs.curate(root_task3_7_curation, action="forget", dry_run=False, **sel)
    assert "3" in str(ei.value), ("the refusal names the count it would remove", str(ei.value))
    assert not [c for c in fd.calls if c[0] == "forget" and not c[1].get("dry_run")], (
        "a non-dry forget was sent without broad=True")


def test_a_broad_forget_with_broad_true_runs_with_the_600s_budget(root_task3_7_curation, monkeypatch):
    fd = FakeDaemon({"forget": _forget_answer}).install(monkeypatch)
    out = verbs.curate(root_task3_7_curation, action="forget", kind="code", dry_run=False, broad=True)
    real = [c for c in fd.calls if c[0] == "forget" and not c[1].get("dry_run")]
    assert len(real) == 1, fd.calls
    _op, args, timeout, retries = real[0]
    assert args["kind"] == "code" and timeout == 600.0 and retries == 0, real[0]
    assert out["forgotten"] == 3, out


def test_a_named_forget_needs_no_broad(root_task3_7_curation, monkeypatch):
    fd = FakeDaemon({"forget": _forget_answer}).install(monkeypatch)
    out = verbs.curate(root_task3_7_curation, action="forget", names=["n1"], dry_run=False)
    assert out["forgotten"] == 1
    assert fd.last("forget")[1]["dry_run"] is False


# ---- C5: busy / refused / undiallable ------------------------------------------


def test_a_write_timeout_is_busy_and_not_confirmed(root_task3_7_curation, monkeypatch):
    FakeDaemon({"set_flag": TimeoutError("timed out")}).install(monkeypatch)
    with pytest.raises(verbs.VerbBusyError) as ei:
        verbs.curate(root_task3_7_curation, action="protect", names=["a"])
    assert "not confirmed" in str(ei.value), str(ei.value)


def test_a_refusal_carries_the_daemons_words(root_task3_7_curation, monkeypatch):
    FakeDaemon({"set_flag": {"ok": False, "error": "CANARY-refused flag"}}).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.curate(root_task3_7_curation, action="protect", names=["a"])
    assert "CANARY-refused flag" in str(ei.value)
    assert not isinstance(ei.value, (verbs.VerbBusyError, verbs.VerbAbsentError))


def test_an_undiallable_socket_path_is_neither_absent_nor_in_process(root_task3_7_curation, monkeypatch):
    FakeDaemon({"set_flag": OSError("AF_UNIX path too long")}).install(monkeypatch)
    opened: list = []
    monkeypatch.setattr(verbs, "local_write", lambda *a, **k: opened.append(a) or {})
    with pytest.raises(verbs.VerbError) as ei:
        verbs.curate(root_task3_7_curation, action="protect", names=["a"])
    assert not isinstance(ei.value, verbs.VerbAbsentError)
    assert opened == [], "path-too-long licensed the in-process store"


@pytest.mark.timeout(60)
def test_a_real_busy_daemon_is_busy_and_never_opens_the_store(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon(seeded=True)
    opened: list = []
    monkeypatch.setattr(verbs, "local_write", lambda *a, **k: opened.append(a) or {})
    try:
        with pytest.raises(verbs.VerbBusyError):
            verbs.curate(d.root, action="protect", names=["a"])
        assert opened == [], "a busy daemon was treated as absent"
    finally:
        d.close()


# ---- C4a: no daemon ⇒ in-process ------------------------------------------------


def test_no_daemon_protect_writes_in_process(root_task3_7_curation):
    init_store(root_task3_7_curation, [("concept", "keep_me")])
    assert not dm.ping(root_task3_7_curation)
    out = verbs.curate(root_task3_7_curation, action="protect", names=["keep_me"])
    assert out["count"] == 1 and out["source"] == "in-process", out
    from refmatrix.store import Store
    s = Store(root_task3_7_curation)
    try:
        with s.with_partition(discovery.store_name(root_task3_7_curation)):
            assert s.get_entity("concept", "keep_me").protected
    finally:
        s.close()


def test_no_daemon_forget_reads_then_writes_in_one_handle_over_a_stale_snapshot(root_task3_7_curation):
    """r3 M3 / C4a: the preview read and the purge share `local_write`'s writer
    handle; a `snapshot_read` in-process handle held across it is bug-135."""
    init_store(root_task3_7_curation, [("concept", "doomed"), ("concept", "spared")])
    make_snapshot(root_task3_7_curation)
    out = verbs.curate(root_task3_7_curation, action="forget", names=["doomed"], dry_run=False)
    assert out["forgotten"] == 1 and out["source"] == "in-process", out
    assert entity_names(root_task3_7_curation, "concept") == {"spared"}


def test_no_daemon_broad_forget_dry_run_names_the_count_and_deletes_nothing(root_task3_7_curation):
    init_store(root_task3_7_curation, [("code", "a.py"), ("code", "b.py"), ("concept", "c")])
    out = verbs.curate(root_task3_7_curation, action="forget", kind="code")
    assert sorted(out["names"]) == ["a.py", "b.py"] and out["dry_run"] is True, out
    with pytest.raises(verbs.VerbArgsError) as ei:
        verbs.curate(root_task3_7_curation, action="forget", kind="code", dry_run=False)
    assert "2" in str(ei.value)
    assert entity_names(root_task3_7_curation, "code") == {"a.py", "b.py"}


# ---- folded from test_task3_7_curator.py: Task 3.7 batch A — `rmx_curator` over a spool directory (RED). 

_REPO = Path(__file__).resolve().parent.parent
_SRC = _REPO / "src" / "refmatrix"
_NAME = re.compile(r"^\d{20}-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.jsonl$")


@pytest.fixture
def root_task3_7_curator(monkeypatch):
    base, r = short_root("r37q-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


def spool(root: Path) -> Path:
    return root / "curator.spool"


_SEQ = [0]


def flush(root: Path, paths, *, raw_lines=()) -> str:
    """One watcher flush in the WATCHER's format, named the way the spec names it."""
    d = spool(root)
    d.mkdir(exist_ok=True)
    _SEQ[0] += 1
    name = f"{time.time_ns() + _SEQ[0]:020d}-{uuid.uuid4()}.jsonl"
    lines = [json.dumps({"ts": time.time(), "path": str(p), "reason": "fs-change"})
             for p in paths] + list(raw_lines)
    (d / name).write_text("\n".join(lines) + "\n")
    return name


def _paths(out):
    return [e["path"] for e in out["entries"]]


# ---- status ---------------------------------------------------------------------


def test_status_on_an_empty_spool_is_empty(root_task3_7_curator):
    out = verbs.curator(root_task3_7_curator, action="status")
    assert out["entries"] == [] and out["token"] == [], out
    assert out["spool"] == {"files": 0, "bytes": 0, "remaining_files": 0}, out


def test_status_reads_whole_files_oldest_first_and_names_them(root_task3_7_curator):
    a = flush(root_task3_7_curator, ["/p/a.md", "/p/b.md"])
    b = flush(root_task3_7_curator, ["/p/c.md"])
    out = verbs.curator(root_task3_7_curator, action="status")
    assert out["token"] == [a, b], out
    assert _paths(out) == ["/p/a.md", "/p/b.md", "/p/c.md"], out
    assert out["entries"][0]["reason"] == "fs-change"
    assert out["spool"]["files"] == 2 and out["spool"]["remaining_files"] == 0, out
    assert out["spool"]["bytes"] == sum(f.stat().st_size for f in spool(root_task3_7_curator).iterdir())


def test_status_max_entries_takes_whole_files_and_reports_the_rest(root_task3_7_curator):
    names = [flush(root_task3_7_curator, [f"/p/{i}a.md", f"/p/{i}b.md"]) for i in range(3)]
    out = verbs.curator(root_task3_7_curator, action="status", max_entries=4)
    assert out["token"] == names[:2], out
    assert len(out["entries"]) == 4
    assert out["spool"] == {"files": 3, "bytes": out["spool"]["bytes"], "remaining_files": 1}
    out3 = verbs.curator(root_task3_7_curator, action="status", max_entries=3)
    assert out3["token"] == names[:1], ("whole files only", out3["token"])


def test_status_returns_at_least_one_whole_file_even_over_max_entries(root_task3_7_curator):
    big = flush(root_task3_7_curator, [f"/p/{i}.md" for i in range(5)])
    out = verbs.curator(root_task3_7_curator, action="status", max_entries=2)
    assert out["token"] == [big] and len(out["entries"]) == 5, out


def test_a_bad_line_is_counted_and_warned_not_dropped_silently(root_task3_7_curator):
    # remedy r1 R-M2: a raw PATH line is a legacy entry now, so the bad lines here are
    # ones no format accepts — broken JSON and a JSON value that is not an object.
    flush(root_task3_7_curator, ["/p/good.md"], raw_lines=['{"ts": 1, "path": ', '["not", "an", "object"]'])
    out = verbs.curator(root_task3_7_curator, action="status")
    assert _paths(out) == ["/p/good.md"], out
    assert out["warnings"] and any("2" in w for w in out["warnings"]), out


def test_readers_ignore_tmp_files(root_task3_7_curator):
    keep = flush(root_task3_7_curator, ["/p/a.md"])
    (spool(root_task3_7_curator) / f"{time.time_ns():020d}-{uuid.uuid4()}.jsonl.tmp").write_text(
        json.dumps({"ts": 1, "path": "/p/half.md", "reason": "x"}) + "\n")
    out = verbs.curator(root_task3_7_curator, action="status")
    assert out["token"] == [keep] and _paths(out) == ["/p/a.md"], out


def test_status_never_deletes_anything(root_task3_7_curator):
    flush(root_task3_7_curator, ["/p/a.md"])
    before = sorted(p.name for p in spool(root_task3_7_curator).iterdir())
    verbs.curator(root_task3_7_curator, action="status")
    assert sorted(p.name for p in spool(root_task3_7_curator).iterdir()) == before


# ---- drain ----------------------------------------------------------------------


def test_drain_without_a_token_is_an_args_error_and_deletes_nothing(root_task3_7_curator):
    flush(root_task3_7_curator, ["/p/a.md"])
    with pytest.raises(verbs.VerbArgsError):
        verbs.curator(root_task3_7_curator, action="drain")
    assert len(list(spool(root_task3_7_curator).glob("*.jsonl"))) == 1


def test_drain_unlinks_exactly_the_token_and_reports_missing(root_task3_7_curator):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    b = flush(root_task3_7_curator, ["/p/b.md"])
    out = verbs.curator(root_task3_7_curator, action="drain", token=[a, "00000000000000000001-gone.jsonl"])
    assert out["drained"] == [a], out
    assert out["missing"] == ["00000000000000000001-gone.jsonl"], out
    assert [p.name for p in spool(root_task3_7_curator).glob("*.jsonl")] == [b]


def test_a_token_name_is_never_followed_outside_the_spool(root_task3_7_curator):
    flush(root_task3_7_curator, ["/p/a.md"])
    victim = root_task3_7_curator / "victim.jsonl"
    victim.write_text("keep me\n")
    try:
        verbs.curator(root_task3_7_curator, action="drain", token=["../victim.jsonl"])
    except verbs.VerbArgsError:
        pass
    assert victim.exists(), "drain followed a token path out of the spool"


def test_the_race_status_hook_drain_new_flush_old_token(root_task3_7_curator):
    """The r1 B3 loss: entries appended between the agent's snapshot and its drain
    were destroyed unread. status → the hook's `status --drain` → a new flush →
    `drain(old token)` removes nothing new; the next status returns the new entries."""
    flush(root_task3_7_curator, ["/p/old.md"])
    snap = verbs.curator(root_task3_7_curator, action="status")
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain"])
    assert r.exit_code == 0, r.output
    new = flush(root_task3_7_curator, ["/p/new.md"])
    out = verbs.curator(root_task3_7_curator, action="drain", token=snap["token"])
    assert out["drained"] == [] and out["missing"] == snap["token"], out
    assert (spool(root_task3_7_curator) / new).exists(), "drain(old token) deleted a file it never read"
    nxt = verbs.curator(root_task3_7_curator, action="status")
    assert nxt["token"] == [new] and _paths(nxt) == ["/p/new.md"], nxt


# ---- ENOENT = a concurrent drain (r5 S2) ----------------------------------------


def test_a_listed_file_that_vanishes_before_its_read_is_missing(root_task3_7_curator, monkeypatch):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    b = flush(root_task3_7_curator, ["/p/b.md"])
    victim = spool(root_task3_7_curator) / a
    real_open, real_read_text, real_read_bytes = (Path.open, Path.read_text, Path.read_bytes)
    import builtins
    real_builtin_open = builtins.open

    def _vanish(p):
        if Path(p).name == a and victim.exists():
            victim.unlink()

    def b_open(file, *args, **kw):
        _vanish(file)
        return real_builtin_open(file, *args, **kw)

    def p_open(self, *args, **kw):
        _vanish(self)
        return real_open(self, *args, **kw)

    def p_read_text(self, *args, **kw):
        _vanish(self)
        return real_read_text(self, *args, **kw)

    def p_read_bytes(self, *args, **kw):
        _vanish(self)
        return real_read_bytes(self, *args, **kw)
    monkeypatch.setattr(builtins, "open", b_open)
    monkeypatch.setattr(Path, "open", p_open)
    monkeypatch.setattr(Path, "read_text", p_read_text)
    monkeypatch.setattr(Path, "read_bytes", p_read_bytes)
    out = verbs.curator(root_task3_7_curator, action="status")
    assert out["token"] == [b] and _paths(out) == ["/p/b.md"], out
    assert out["missing"] == [a], out


def test_an_unreadable_spool_file_raises_not_skipped(root_task3_7_curator):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    (spool(root_task3_7_curator) / a).chmod(0)
    try:
        with pytest.raises((OSError, verbs.VerbError)) as ei:
            verbs.curator(root_task3_7_curator, action="status")
        assert a in str(ei.value), str(ei.value)
    finally:
        (spool(root_task3_7_curator) / a).chmod(0o644)


# ---- the legacy queue rollout ---------------------------------------------------


def _legacy(root, paths):
    q = root / "curator.queue"
    q.write_text("".join(json.dumps({"ts": 1.0, "path": p, "reason": "fs-change"}) + "\n"
                         for p in paths))
    return q


def test_status_moves_a_legacy_queue_into_the_spool_with_one_rename(root_task3_7_curator):
    q = _legacy(root_task3_7_curator, ["/p/legacy.md"])
    ino = q.stat().st_ino
    out = verbs.curator(root_task3_7_curator, action="status")
    assert not q.exists()
    assert "/p/legacy.md" in _paths(out), out
    moved = [n for n in out["token"] if (spool(root_task3_7_curator) / n).stat().st_ino == ino]
    assert len(moved) == 1, ("the legacy file was copied, not renamed", out["token"])


def test_the_legacy_queue_drains_like_any_spool_file(root_task3_7_curator):
    _legacy(root_task3_7_curator, ["/p/legacy.md"])
    out = verbs.curator(root_task3_7_curator, action="status")
    d = verbs.curator(root_task3_7_curator, action="drain", token=out["token"])
    assert d["drained"] == out["token"] and not list(spool(root_task3_7_curator).glob("*.jsonl"))


def test_a_legacy_queue_taken_by_a_concurrent_drain_is_missing(root_task3_7_curator, monkeypatch):
    q = _legacy(root_task3_7_curator, ["/p/legacy.md"])
    real_rename, real_replace = os.rename, os.replace
    real_p_rename, real_p_replace = Path.rename, Path.replace

    def _take(src):
        if Path(src).name == "curator.queue" and Path(src).exists():
            Path(src).unlink()
    monkeypatch.setattr(os, "rename", lambda s, d, *a, **k: (_take(s), real_rename(s, d))[1])
    monkeypatch.setattr(os, "replace", lambda s, d, *a, **k: (_take(s), real_replace(s, d))[1])
    monkeypatch.setattr(Path, "rename", lambda self, t: (_take(self), real_p_rename(self, t))[1])
    monkeypatch.setattr(Path, "replace", lambda self, t: (_take(self), real_p_replace(self, t))[1])
    out = verbs.curator(root_task3_7_curator, action="status")
    assert out["missing"] == ["curator.queue"], out
    assert out["token"] == [] and not q.exists()


# ---- nothing else deletes a spool file or the legacy queue (r4 M1) --------------


_DELETES = {"unlink", "remove", "rmtree", "truncate"}
_LEGACY_NAMES = ("curator.queue", "curator_queue")
_SPOOL_NAMES = ("curator.spool", "curator_spool")


def _own_nodes(fn):
    """`fn`'s AST without the bodies of functions nested in it (each nested
    function is judged on its own)."""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        stack.extend(ast.iter_child_nodes(n))


def _deleting_functions():
    """(file, function, curator names it uses) for every src function whose OWN
    body both names the curator queue / spool and deletes (`unlink`, `os.remove`,
    `rmtree`, `truncate`, `write_text("")`)."""
    out = []
    for p in sorted(_SRC.rglob("*.py")):
        tree = ast.parse(p.read_text())
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            nodes = list(_own_nodes(fn))
            text = " ".join(ast.unparse(n) for n in nodes
                            if isinstance(n, (ast.Constant, ast.Name, ast.Attribute,
                                              ast.JoinedStr)))
            names = [n for n in _LEGACY_NAMES + _SPOOL_NAMES if n in text]
            if not names:
                continue
            deletes = False
            for c in nodes:
                if not isinstance(c, ast.Call):
                    continue
                f = c.func
                attr = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
                if attr in _DELETES:
                    deletes = True
                if attr == "write_text" and c.args and isinstance(c.args[0], ast.Constant) \
                        and c.args[0].value == "":
                    deletes = True
            if deletes:
                out.append((p.name, fn.name, names))
    return out


@pytest.mark.repo_guard("code")
def test_no_src_path_unlinks_the_legacy_queue_or_a_spool_file_but_drain_and_the_sweep():
    """Allowed: the curator `drain(token)` and the daemon's startup `*.tmp` sweep —
    functions whose name says so (`drain` / `sweep`). Everything else that deletes or
    truncates is the r1 B3 loss window again (today: cli.py `curator status --drain`
    and `curator drain`, `gmd_curator.drain_queue`). Nothing at all unlinks the legacy
    `curator.queue`: the rollout moves it into the spool with one rename."""
    found = _deleting_functions()
    bad = [f"{f}:{fn} ({', '.join(n)})" for f, fn, n in found
           if not ("drain" in fn.lower() or "sweep" in fn.lower())]
    legacy = [f"{f}:{fn} (unlinks the legacy queue)" for f, fn, n in found
              if any(x in n for x in _LEGACY_NAMES) and not any(x in n for x in _SPOOL_NAMES)]
    offenders = sorted(set(bad) | set(legacy))
    assert not offenders, ("these delete the curator queue/spool outside drain(token):\n"
                           + "\n".join(offenders))


# ---- the scheduled scan reads the watcher's format and drains by token -----------


def _bad_gmd(proj: Path) -> Path:
    p = proj / "docs" / "bad.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text('---\ngmd: "0.1"\nid: bad\n---\n# no anchor here\n')
    return p


def _failing_lint(tmp_path, monkeypatch):
    lint = tmp_path / "lint.py"
    lint.write_text("import sys; print('E: bad'); sys.exit(1)\n")
    monkeypatch.setenv("RMX_GMD_LINT", str(lint))


def test_scan_finds_files_named_in_the_watchers_format(root_task3_7_curator, tmp_path, monkeypatch):
    """r2 B1: `read_queue` read each line as a raw path; the watcher writes JSON, so
    the scheduled scan found zero files and then deleted the queue."""
    _failing_lint(tmp_path, monkeypatch)
    bad = _bad_gmd(root_task3_7_curator.parent)
    flush(root_task3_7_curator, [str(bad)])
    cands = gmd_curator.scan(root_task3_7_curator)
    assert [c["path"] for c in cands] == [str(bad)], cands


def test_scan_and_enqueue_drains_only_the_files_it_read(root_task3_7_curator, tmp_path, monkeypatch):
    _failing_lint(tmp_path, monkeypatch)
    monkeypatch.setattr("refmatrix.bus.refine_path", lambda: tmp_path / "refine.jsonl")
    bad = _bad_gmd(root_task3_7_curator.parent)
    flush(root_task3_7_curator, [str(bad)])
    tmpf = spool(root_task3_7_curator) / f"{time.time_ns():020d}-{uuid.uuid4()}.jsonl.tmp"
    tmpf.write_text("{}\n")
    res = gmd_curator.scan_and_enqueue(root_task3_7_curator, drain=True)
    assert res["candidates"] == 1, res
    assert not list(spool(root_task3_7_curator).glob("*.jsonl")), "the scanned file was not drained"
    assert tmpf.exists(), "the scan deleted a file it never read"


# ---- the CLI carries the token ---------------------------------------------------


def test_cli_status_json_emits_the_token_and_entries(root_task3_7_curator):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--json"])
    assert r.exit_code == 0, r.output
    doc = json.loads(r.output)
    assert doc["token"] == [a] and [e["path"] for e in doc["entries"]] == ["/p/a.md"], doc


def test_cli_drain_token_from_a_status_json_file(root_task3_7_curator, tmp_path):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    snap = tmp_path / "snap.json"
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--json"])
    snap.write_text(r.output)
    b = flush(root_task3_7_curator, ["/p/b.md"])
    r2 = CliRunner().invoke(cli_mod.main, ["curator", "drain", "--token", f"@{snap}"])
    assert r2.exit_code == 0, r2.output
    assert [p.name for p in spool(root_task3_7_curator).glob("*.jsonl")] == [b]
    assert a not in [p.name for p in spool(root_task3_7_curator).glob("*.jsonl")]


def test_cli_drain_with_repeated_token_names(root_task3_7_curator):
    a = flush(root_task3_7_curator, ["/p/a.md"])
    b = flush(root_task3_7_curator, ["/p/b.md"])
    c = flush(root_task3_7_curator, ["/p/c.md"])
    r = CliRunner().invoke(cli_mod.main, ["curator", "drain", "--token", a, "--token", b])
    assert r.exit_code == 0, r.output
    assert [p.name for p in spool(root_task3_7_curator).glob("*.jsonl")] == [c]


def test_cli_drain_without_a_token_fails_and_deletes_nothing(root_task3_7_curator):
    flush(root_task3_7_curator, ["/p/a.md"])
    r = CliRunner().invoke(cli_mod.main, ["curator", "drain"])
    assert r.exit_code != 0, r.output
    assert len(list(spool(root_task3_7_curator).glob("*.jsonl"))) == 1


def test_cli_drain_form_prints_the_summary_within_limit_and_keeps_what_it_did_not_show(root_task3_7_curator):
    """Remedy r1 R-B1 (ch-bsd post-impl #b-1): `--drain` drains only what that call
    printed (`max_entries = limit`); a file whose entries were partly shown stays."""
    flush(root_task3_7_curator, [f"/p/f{i}.md" for i in range(5)])
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain", "--limit", "2"])
    assert r.exit_code == 0, r.output
    assert "curator-queue: 5" in r.output and "+3 more" in r.output, r.output
    assert list(spool(root_task3_7_curator).glob("*.jsonl")), "drained entries the line never showed"


# ---- the gmd-curator flow carries the token (r5 S1) ------------------------------


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("rel", ["src/refmatrix/templates/agents/gmd-curator.md",
                                 ".claude/agents/gmd-curator.md"])
def test_the_gmd_curator_flow_snapshots_with_json_and_drains_by_token(rel):
    text = (_REPO / rel).read_text()
    assert "rmx curator status --json" in text, rel
    drains = [ln for ln in text.splitlines() if re.search(r"rmx curator drain\b", ln)]
    assert drains, rel
    bare = [ln for ln in drains if "--token" not in ln]
    assert not bare, f"{rel}: a drain without the token:\n" + "\n".join(bare)


# ---- the watcher writes the spool; startup sweeps stale tmp (real daemon) ---------


@pytest.mark.timeout(240)
def test_a_real_daemon_watcher_writes_one_spool_file_per_flush_and_sweeps_tmp(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, root = short_root("r37w-")
    proj = root.parent
    try:
        Store(root).init()
        (proj / "docs" / "adr").mkdir(parents=True)   # a curator-relevant segment
        spool(root).mkdir()
        stale = spool(root) / f"{1:020d}-{uuid.uuid4()}.jsonl.tmp"
        stale.write_text("{}\n")
        pid = dm.spawn_daemon_subprocess(root, watch_root=[proj])
        assert pid and dm.ping(root)
        deadline = time.monotonic() + 20
        while stale.exists() and time.monotonic() < deadline:
            time.sleep(0.2)
        assert not stale.exists(), "the daemon did not sweep its stale *.tmp at startup"
        # Bounded poll that re-touches the doc (each write is a fresh fs event): under a
        # loaded full suite the first event can land before the observer is scheduled
        # (`spawn` returns on ping, not on watcher readiness), and one write was lost in two
        # full runs. The poll ends the moment a spool file exists; the bound is generous.
        doc = proj / "docs" / "adr" / "ADR-0001-notes.md"
        deadline = time.monotonic() + 120
        next_touch = 0.0
        files: list = []
        n = 0
        while time.monotonic() < deadline:
            files = sorted(spool(root).glob("*.jsonl"))
            if files:
                break
            if time.monotonic() >= next_touch:
                n += 1
                doc.write_text(f'---\ngmd: "0.1"\nid: notes\n---\n# N {{#root}}\nrev {n}\n')
                next_touch = time.monotonic() + 3.0
            time.sleep(0.2)
        assert files, f"the watcher wrote no spool file in 120 s ({n} writes of the doc)"
        assert all(_NAME.match(f.name) for f in files), [f.name for f in files]
        rows = [json.loads(ln) for f in files for ln in f.read_text().splitlines() if ln]
        assert any(r.get("path", "").endswith("ADR-0001-notes.md") for r in rows), rows
        assert all({"ts", "path", "reason"} <= set(r) for r in rows), rows
        assert not (root / "curator.queue").exists(), "the watcher still appends the legacy queue"
    finally:
        if dm.ping(root):
            dm.stop_daemon(root)
        rm(base)


# ---- the watcher's write path, driven directly (deterministic) --------------------------


def test_write_spool_is_tmp_fsync_rename_and_never_visible_half_written(root_task3_7_curator, monkeypatch):
    """The durable sequence is: fsync the WHOLE tmp file -> rename it within the spool dir ->
    fsync the spool directory (remedy r1 R-L added the last step: a crash after an un-synced
    rename can lose the new name). Each fsync is identified by `fstat` on its fd, so the
    trailing directory fsync can never stand in for a missing file fsync."""
    events: list = []
    real_fsync, real_rename = os.fsync, os.rename

    def fsync(fd):
        st = os.fstat(fd)
        kind = "dir" if stat.S_ISDIR(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else "?"
        events.append(("fsync", kind, st.st_ino, st.st_size))
        return real_fsync(fd)

    def rename(src, dst, *a, **k):
        s, d = Path(src), Path(dst)
        events.append(("rename", s.name, d.name, s.stat().st_ino))
        assert s.parent == d.parent == spool(root_task3_7_curator), (s, d)
        assert s.name.endswith(".jsonl.tmp") and _NAME.match(d.name), (s.name, d.name)
        assert not list(spool(root_task3_7_curator).glob("*.jsonl")), "a reader could see a half-written file"
        return real_rename(src, dst, *a, **k)
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(os, "rename", rename)
    name = gmd_curator.write_spool(root_task3_7_curator, ["/p/a.md", "/p/b.md"])
    final = spool(root_task3_7_curator) / name
    shape = [e[:2] if e[0] == "fsync" else e[:1] for e in events]
    assert shape == [("fsync", "file"), ("rename",), ("fsync", "dir")], events
    file_sync, ren, dir_sync = events
    assert ren[2] == name
    # the file fsync hit the very inode that was renamed into place, at its FULL size
    assert file_sync[2] == ren[3] == final.stat().st_ino, (file_sync, ren)
    assert file_sync[3] == final.stat().st_size > 0, (file_sync, final.stat().st_size)
    # the trailing fsync is the spool directory itself, not some other directory
    assert dir_sync[2] == spool(root_task3_7_curator).stat().st_ino, (dir_sync, spool(root_task3_7_curator).stat().st_ino)
    rows = [json.loads(ln) for ln in final.read_text().splitlines()]
    assert [r["path"] for r in rows] == ["/p/a.md", "/p/b.md"]
    assert all(r["reason"] == "fs-change" and isinstance(r["ts"], float) for r in rows)
    assert not list(spool(root_task3_7_curator).glob("*.tmp"))


# ---- the generated curator hook keeps its stderr (extra 2) ------------------------------


def test_the_generated_curator_hook_no_longer_discards_stderr(tmp_path):
    """`rmx curator status --drain 2>/dev/null || true` hid every curator failure from the
    agent (CLAUDE.md #no-silent-failures). Task 24.6 R8 (L458's one failure surface): no `||
    true` either; the command goes through `hooks._counted` (kind `hook`), so it still never
    fails the prompt and a non-zero exit is counted, said at the next SessionStart."""
    from refmatrix import hooks as hooks_mod
    block = hooks_mod._claude_hook_block(tmp_path / ".refmatrix")
    cmds = [h["command"] for evs in block["hooks"].values() for e in evs
            for h in e.get("hooks", []) if "command" in h]
    runs = [c for c in cmds if "rmx curator status" in c]
    assert runs, "no generated hook runs `rmx curator status`"
    for c in runs:
        seg = c[c.find("{ rmx curator status"):].split(" ; }", 1)[0]
        assert seg == "{ rmx curator status", seg       # the bare command, inside `_counted`
        assert '"hook": "curator status", "kind": "hook"' in c, c
        assert "2>/dev/null" not in seg and "|| true" not in c, c


# ---- folded from test_task3_7_focus.py: Task 3.7 batch A — the focus family as actions on `rmx_focus` (RED). 

_NO_SESSION_ENV = ("RMX_SESSION", "CLAUDE_PID", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID")


@pytest.fixture
def root_task3_7_focus(monkeypatch):
    for k in _NO_SESSION_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37f-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


def _ring(root, session, lines):
    s = stm_mod.Stm(root, session)
    for ln in lines:
        s.record("input", ln)
    return s


def _ring_files(root, session):
    return sorted(p.name for p in (root / "stm").glob(f"{session}*"))


# ---- the dispatcher ----------------------------------------------------------


def test_context_is_unchanged_for_a_caller_that_sends_no_action(root_task3_7_focus):
    """Existing MCP callers send no `action` (a guard that must keep holding)."""
    _ring(root_task3_7_focus, "sA", ["AlphaParser alpha_lexer"])
    out = verbs.VERBS["rmx_focus"].run(root_task3_7_focus, {"session": "sA"})
    assert {"graph", "tasks", "dialogue", "milestones", "last_line", "events_total"} <= set(out)


def test_tail_returns_the_last_n_events_with_its_session_provenance(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["one AlphaX", "two BetaX", "three GammaX"])
    out = verbs.focus(root_task3_7_focus, action="tail", n=2, session="sA")
    assert out["session"] == "sA" and out["session_source"] == "explicit", out
    assert [e["terse"] for e in out["events"]] == ["two BetaX", "three GammaX"], out


def test_tail_default_n_is_the_cli_default_20(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", [f"event number {i} Sym{i}" for i in range(25)])
    out = verbs.focus(root_task3_7_focus, action="tail", session="sA")
    assert len(out["events"]) == 20, len(out["events"])


def test_show_returns_the_line_and_its_context_window(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["l1 A1", "l2 A2", "l3 A3", "l4 A4"])
    out = verbs.focus(root_task3_7_focus, action="show", line=2, context=1, session="sA")
    assert [e["line"] for e in out["events"]] == [1, 2, 3], out
    assert out["events"][1]["terse"] == "l2 A2"
    assert out["total"] == 4


def test_export_returns_every_event_line_numbered_and_never_writes_a_file(root_task3_7_focus, tmp_path,
                                                                        monkeypatch):
    """r3 M1: `-o/--out` is a CLI-only render option; an MCP call never writes."""
    _ring(root_task3_7_focus, "sA", [f"ev {i} Sym{i}" for i in range(30)])
    monkeypatch.chdir(tmp_path)
    out = verbs.focus(root_task3_7_focus, action="export", session="sA")
    assert [e["line"] for e in out["events"]] == list(range(1, 31))
    assert out["events"][0]["terse"] == "ev 0 Sym0"
    assert "out" not in verbs.VERBS["rmx_focus"].schema["properties"], (
        "an MCP-reachable file write")
    assert list(tmp_path.iterdir()) == []


def test_topics_returns_clusters_with_their_log_ranges(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["AlphaParser alpha_lexer AlphaToken"] * 3
          + ["BetaWidget beta_gadget BetaSprocket"] * 3)
    out = verbs.focus(root_task3_7_focus, action="topics", session="sA")
    assert out["topics"], out
    t = out["topics"][0]
    assert {"lead", "members", "first_line", "last_line"} <= set(t), t


def test_subject_and_clear_subject_round_trip(root_task3_7_focus):
    s = _ring(root_task3_7_focus, "sA", ["x Alpha"])
    s.set_subject("Topic Q")
    got = verbs.focus(root_task3_7_focus, action="subject", session="sA")
    assert got["subject"]["label"] == "Topic Q", got
    cl = verbs.focus(root_task3_7_focus, action="clear_subject", session="sA")
    assert cl["cleared"] is True, cl
    assert verbs.focus(root_task3_7_focus, action="subject", session="sA")["subject"] is None


def test_detour_detours_return_round_trip(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["AlphaParser alpha_lexer"])
    m = verbs.focus(root_task3_7_focus, action="detour", label="tangent", session="sA")
    assert m["label"] == "tangent" and isinstance(m["line"], int), m
    ds = verbs.focus(root_task3_7_focus, action="detours", session="sA")["detours"]
    assert [(d["index"], d["label"]) for d in ds] == [(1, "tangent")], ds
    r = verbs.focus(root_task3_7_focus, action="return", selector="1", session="sA")
    assert r["returned"] == "tangent" and r["remaining"] == 0, r
    assert verbs.focus(root_task3_7_focus, action="detours", session="sA")["detours"] == []


@pytest.mark.parametrize("action,kw", [("detour", {"label": "x"}), ("return", {}),
                                       ("clear_subject", {}), ("clear", {})])
def test_every_stm_write_refuses_an_unresolved_session(root_task3_7_focus, action, kw):
    """21.1 D2: a write that does not resolve is refused, never the newest ring."""
    _ring(root_task3_7_focus, "newest", ["AlphaParser"])
    with pytest.raises(verbs.SessionUnresolved):
        verbs.focus(root_task3_7_focus, action=action, **kw)


def test_an_mcp_call_reaches_an_action_through_the_tool_args(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["one AlphaX", "two BetaX"])
    out = verbs.VERBS["rmx_focus"].run(root_task3_7_focus, {"action": "tail", "n": 1, "session": "sA"})
    assert [e["terse"] for e in out["events"]] == ["two BetaX"], out


# ---- #fam-focus-clear ----------------------------------------------------------


def test_focus_clear_clears_the_resolved_ring_only(root_task3_7_focus):
    _ring(root_task3_7_focus, "sA", ["a Alpha"])
    _ring(root_task3_7_focus, "default", ["d Delta"])
    out = verbs.focus(root_task3_7_focus, action="clear", session="sA")
    assert out["cleared"] is True and out["session"] == "sA", out
    assert not any(n.endswith(".jsonl") for n in _ring_files(root_task3_7_focus, "sA")), _ring_files(root_task3_7_focus, "sA")
    assert "default.jsonl" in _ring_files(root_task3_7_focus, "default"), "clear touched another ring"


def test_cli_focus_clear_with_no_session_is_refused_and_clears_nothing(root_task3_7_focus):
    """The defect: hooks do not export RMX_SESSION, so `rmx focus clear` cleared
    the literal `default` ring and said "focus cleared"."""
    _ring(root_task3_7_focus, "default", ["d Delta"])
    _ring(root_task3_7_focus, "claude-sess", ["c Gamma"])
    r = CliRunner().invoke(cli_mod.main, ["focus", "clear"])
    assert r.exit_code == 2, (r.exit_code, r.output)
    assert "SessionUnresolved" in (r.output + (r.stderr or "")), r.output
    assert "focus cleared" not in r.output
    assert "default.jsonl" in _ring_files(root_task3_7_focus, "default")
    assert "claude-sess.jsonl" in _ring_files(root_task3_7_focus, "claude-sess")


def test_cli_focus_clear_with_rmx_session_clears_that_ring_and_names_it(root_task3_7_focus, monkeypatch):
    _ring(root_task3_7_focus, "sA", ["a Alpha"])
    _ring(root_task3_7_focus, "default", ["d Delta"])
    monkeypatch.setenv("RMX_SESSION", "sA")
    r = CliRunner().invoke(cli_mod.main, ["focus", "clear"])
    assert r.exit_code == 0, r.output
    assert "sA" in r.output, "the CLI must say WHICH ring it cleared"
    assert "default.jsonl" in _ring_files(root_task3_7_focus, "default")


# ---- #fam-focus-subjects -------------------------------------------------------


def _legacy_partition_answers(root, subject_rows):
    legacy = f"memory-{discovery.store_name(root)}"
    return legacy, {
        "partition_list": {"ok": True, "result": {"rows": [{"name": discovery.store_name(root)},
                                                           {"name": legacy}]}},
        "subject_list": {"ok": True, "result": {"rows": subject_rows}},
    }


def test_subjects_reads_the_memory_partition_with_one_budgeted_attempt(root_task3_7_focus, monkeypatch):
    """The defect shows only when the memory partition differs from the project
    partition (legacy `memory-<p>`), so the RED test sets that up (r1)."""
    legacy, answers = _legacy_partition_answers(
        root_task3_7_focus, [{"id": 7, "name": "topic-q", "label": "Topic Q", "leaves": 2}])
    fd = FakeDaemon(answers).install(monkeypatch)
    out = verbs.focus(root_task3_7_focus, action="subjects")
    assert [r["label"] for r in out["rows"]] == ["Topic Q"], out
    _op, args, timeout, retries = fd.last("subject_list")
    assert args.get("partition") == legacy, ("subjects read the code partition", args)
    assert timeout <= 10.0 and retries == 0, (timeout, retries)


def test_subjects_refusal_is_a_verb_error_not_an_empty_list(root_task3_7_focus, monkeypatch):
    _legacy, answers = _legacy_partition_answers(root_task3_7_focus, [])
    answers["subject_list"] = {"ok": False, "error": "CANARY-refusal: catalog unreadable"}
    FakeDaemon(answers).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.focus(root_task3_7_focus, action="subjects")
    assert "CANARY-refusal" in str(ei.value)


def test_subjects_transport_timeout_is_busy(root_task3_7_focus, monkeypatch):
    _legacy, answers = _legacy_partition_answers(root_task3_7_focus, [])
    answers["subject_list"] = TimeoutError("timed out")
    FakeDaemon(answers).install(monkeypatch)
    with pytest.raises(verbs.VerbBusyError):
        verbs.focus(root_task3_7_focus, action="subjects")


def test_cli_subjects_refusal_fails_loudly_not_no_subjects_yet(root_task3_7_focus, monkeypatch):
    _legacy, answers = _legacy_partition_answers(root_task3_7_focus, [])
    answers["subject_list"] = {"ok": False, "error": "CANARY-refusal"}
    FakeDaemon(answers).install(monkeypatch)
    r = CliRunner().invoke(cli_mod.main, ["focus", "subjects"])
    assert r.exit_code != 0, r.output
    assert "no subjects yet" not in r.output
    assert "CANARY-refusal" in r.output + (r.stderr or "")


def test_subjects_with_no_daemon_reads_the_legacy_memory_partition_in_process(root_task3_7_focus):
    """C4a: absent ⇒ snapshot_read's in-process branch, on the SAME partition
    `change_subject` writes (`memory_partition(root)`)."""
    from refmatrix.store import Store
    legacy = f"memory-{discovery.store_name(root_task3_7_focus)}"
    init_store(root_task3_7_focus)
    s = Store(root_task3_7_focus)
    try:
        with s.with_partition(legacy):
            s.upsert_subject("Legacy Topic")
    finally:
        s.close()
    out = verbs.focus(root_task3_7_focus, action="subjects")
    assert "Legacy Topic" in [r.get("label") for r in out["rows"]], out
    assert out.get("source") == "in-process", out


# ---- #fam-focus-composite ------------------------------------------------------


def _two_rings(root):
    _ring(root, "sA", ["AlphaParser alpha_lexer AlphaToken working"] * 4)
    _ring(root, "sB", ["BetaWidget beta_gadget BetaSprocket working"] * 4)  # newest
    assert stm_mod.latest_session(root) == "sB"


def test_composite_uses_the_explicit_session_not_the_newest_ring(root_task3_7_focus):
    init_store(root_task3_7_focus)
    _two_rings(root_task3_7_focus)
    out = verbs.focus(root_task3_7_focus, action="composite", session="sA", no_expand=True)
    assert "AlphaParser" in out["composite"], out
    assert "BetaWidget" not in out["composite"], out
    assert out["session"] == "sA"


def test_composite_resolves_through_the_one_resolver(root_task3_7_focus, monkeypatch):
    """$RMX_SESSION beats the newest ring in the resolver; `latest_session`
    alone (composite.py's own default) would pick sB."""
    init_store(root_task3_7_focus)
    _two_rings(root_task3_7_focus)
    monkeypatch.setenv("RMX_SESSION", "sA")
    out = verbs.focus(root_task3_7_focus, action="composite", no_expand=True)
    assert out["session"] == "sA" and "AlphaParser" in out["composite"], out


def test_cli_composite_gains_session(root_task3_7_focus):
    init_store(root_task3_7_focus)
    _two_rings(root_task3_7_focus)
    r = CliRunner().invoke(cli_mod.main, ["focus", "composite", "--session", "sA",
                                          "--no-expand"])
    assert r.exit_code == 0, r.output
    assert "AlphaParser" in r.output and "BetaWidget" not in r.output, r.output


# ---- folded from test_task3_7_folded.py: Task 3.7 batch A — folded deferral row R53 (RED). ------

@pytest.fixture
def global_store():
    """The sandbox's global store exists (conftest initialises it)."""
    g = hub_mod.global_store_root()
    assert g.exists(), g
    return g


@pytest.mark.parametrize("exc,typ", [
    (ConnectionRefusedError(61, "Connection refused"), verbs.VerbAbsentError),
    (FileNotFoundError(2, "No such file or directory"), verbs.VerbAbsentError),
    (TimeoutError("timed out"), verbs.VerbBusyError),
])
def test_global_recall_rows_types_its_transport_error(global_store, monkeypatch, exc, typ):
    def raising(*a, **k):
        raise exc
    monkeypatch.setattr(hub_mod, "global_call", raising)
    with pytest.raises(typ) as ei:
        verbs.global_recall_rows("x", k=3, recent=False, since_s=None, timeout=3.0, retries=0)
    assert str(global_store) in str(ei.value), ("worded by THE classifier (it names the root)",
                                                str(ei.value))


def test_global_recall_rows_keeps_an_answered_refusal_plain(global_store, monkeypatch):
    monkeypatch.setattr(hub_mod, "global_call",
                        lambda *a, **k: {"ok": False, "error": "CANARY-refused"})
    with pytest.raises(verbs.VerbError) as ei:
        verbs.global_recall_rows("x", k=3, recent=False, since_s=None, timeout=30.0)  # R13
    assert "CANARY-refused" in str(ei.value)
    assert not isinstance(ei.value, (verbs.VerbBusyError, verbs.VerbAbsentError))


def _subject_session(tmp_path):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    s = stm_mod.Stm(root, "sA")
    s.record("input", "x Alpha")
    s.set_subject("Topic Q")
    return root, s


def test_a_non_oserror_transport_failure_is_not_called_a_refusal(tmp_path, monkeypatch):
    root, s = _subject_session(tmp_path)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)

    def dying(*a, **k):
        raise json.JSONDecodeError("Expecting value", "", 0)
    monkeypatch.setattr(dm, "call", dying)
    try:
        cli_mod._file_under_active_subject(s, 5, timeout=2.0, retries=0, daemon_up=True)
    except click.ClickException as e:
        assert "refused" not in e.message, ("a dying daemon's empty reply was labelled a "
                                            "refusal", e.message)
    except json.JSONDecodeError:
        pass        # narrowed: the catch-all no longer swallows a transport failure
    else:
        pytest.fail("the failure vanished")


def test_an_ok_false_refusal_is_still_named_a_refusal(tmp_path, monkeypatch):
    """The guard that keeps holding: the narrowed handler still names a real refusal."""
    root, s = _subject_session(tmp_path)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(dm, "call", lambda *a, **k: {"ok": False, "error": "CANARY-no"})
    with pytest.raises(click.ClickException) as ei:
        cli_mod._file_under_active_subject(s, 5, timeout=2.0, retries=0, daemon_up=True)
    assert "refused" in ei.value.message and "CANARY-no" in ei.value.message


# ---- folded from test_task3_7_graph.py: Task 3.7 batch B — the graph-read family as `rmx_graph` actions (RED). 

@pytest.fixture
def root_task3_7_graph(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37g-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


@pytest.fixture
def gstore(root_task3_7_graph):
    """No daemon (absent), a real graph, no snapshot."""
    ids = graph_store(root_task3_7_graph)
    return root_task3_7_graph, ids


@pytest.fixture
def silent_with_snapshot(monkeypatch):
    """A REAL busy daemon (live pid, socket that never answers) over a real graph
    WITH a snapshot."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    graph_store(d.root)
    make_snapshot(d.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
    yield d
    d.close()


# ---- neighbors ------------------------------------------------------------------


def test_neighbors_with_no_daemon_reads_in_process(gstore):
    root, ids = gstore
    out = verbs.graph(root, action="neighbors", concept="alpha")
    assert sorted(e["id"] for e in out["entities"]) == ids["docs"][:4], out
    assert out["cardinality"] == 4 and out["source"] == "in-process", out
    assert {"id", "kind", "name", "path"} <= set(out["entities"][0])


def test_neighbors_limit_truncates_rows_not_the_cardinality(gstore):
    root, _ids = gstore
    out = verbs.graph(root, action="neighbors", concept="alpha", limit=2)
    assert len(out["entities"]) == 2 and out["cardinality"] == 4, out


def test_neighbors_on_a_busy_daemon_reads_the_snapshot(silent_with_snapshot):
    out = verbs.graph(silent_with_snapshot.root, action="neighbors", concept="alpha")
    assert out["source"] == "snapshot" and out["cardinality"] == 4, out


def test_cli_neighbors_on_a_busy_daemon_is_worded_as_a_read_not_a_write(monkeypatch):
    """The defect: with no snapshot the CLI read through `_store()` — the WRITE
    accessor — so a busy daemon said "writes go through the daemon"."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()       # unseeded: a seeded in-process writer turns this into a
    try:                      # same-process DuckDB attach conflict, not the defect
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        r = CliRunner().invoke(cli_mod.main, ["neighbors", "alpha"])
        out = r.output + (r.stderr or "")
        assert r.exit_code != 0, out
        assert "writes go through the daemon" not in out, out
        assert "no read snapshot yet" in out, out
    finally:
        d.close()


# ---- co_occur / top -------------------------------------------------------------


def test_co_occur_reads_with_no_daemon_and_no_snapshot(gstore):
    root, _ids = gstore
    out = verbs.graph(root, action="co_occur", concept="alpha")
    assert out["rows"] == [{"concept": "beta", "overlap": 2}], out
    assert out["source"] == "in-process"


def test_cli_co_occur_works_on_a_daemonless_store(gstore):
    """C4a guard: `co-occur` on a daemonless, snapshotless store answers (it holds at
    2bc1405 and must keep holding once the CLI calls the verb)."""
    r = CliRunner().invoke(cli_mod.main, ["co-occur", "alpha"])
    assert r.exit_code == 0, r.output
    assert "beta" in r.output


def test_top_ranks_by_weight(gstore):
    root, ids = gstore
    out = verbs.graph(root, action="top", concept="alpha", k=3)
    d = ids["docs"]
    assert [r["id"] for r in out["rows"]] == [d[3], d[2], d[1]], out
    assert [r["weight"] for r in out["rows"]] == [4.0, 3.0, 2.0]
    assert out["rows"][0]["name"] == "d3.md"


def test_top_of_an_unknown_concept_is_a_verb_error(gstore):
    root, _ids = gstore
    with pytest.raises(verbs.VerbError):
        verbs.graph(root, action="top", concept="nope")


# ---- describe ---------------------------------------------------------------------


def test_describe_goes_through_its_daemon_op_with_one_budgeted_attempt(root_task3_7_graph, monkeypatch):
    fd = FakeDaemon({"describe": {"ok": True, "result": {
        "found": {"id": 6, "name": "d3.md"}, "candidates": [{"id": 6}]}}}).install(monkeypatch)
    out = verbs.graph(root_task3_7_graph, action="describe", ref="d3.md", first=True, edge_limit=7,
                      no_vectors=True, partition="px")
    _op, args, timeout, retries = fd.last("describe")
    assert args["ref"] == "d3.md" and args["first"] is True and args["edge_limit"] == 7
    assert args["include_vectors"] is False and args["partition"] == "px", args
    assert timeout == 10.0 and retries == 0, (timeout, retries)
    assert out["found"]["name"] == "d3.md"


def test_describe_refusal_is_a_verb_error(root_task3_7_graph, monkeypatch):
    FakeDaemon({"describe": {"ok": False, "error": "CANARY-desc-refused"}}).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.graph(root_task3_7_graph, action="describe", ref="x")
    assert "CANARY-desc-refused" in str(ei.value)


def test_describe_with_no_daemon_reads_in_process(gstore):
    root, ids = gstore
    out = verbs.graph(root, action="describe", ref="d3.md", no_vectors=True)
    assert out["found"] is not None and out["source"] == "in-process", out


def test_describe_on_a_busy_daemon_is_busy(silent_with_snapshot):
    with pytest.raises(verbs.VerbBusyError):
        verbs.graph(silent_with_snapshot.root, action="describe", ref="d3.md")


# ---- recall: the graph_recall op ----------------------------------------------------


def test_recall_sends_graph_recall_with_the_180s_budget(root_task3_7_graph, monkeypatch):
    fd = FakeDaemon({"graph_recall": {"ok": True, "result": {"hits": [
        {"rank": 1, "id": 6, "score": 0.0, "kind": "doc", "name": "d3.md", "path": "/p"}]}}}
    ).install(monkeypatch)
    out = verbs.graph(root_task3_7_graph, action="recall", query="document number 3", k=3, kinds=["doc"],
                      concept=["beta"], symbolic=["8", "3"], partition="px")
    _op, args, timeout, retries = fd.last("graph_recall")
    assert args["query"] == "document number 3" and args["k"] == 3
    assert args["kinds"] == ["doc"] and args["concept"] == ["beta"], args
    assert args["symbolic"] == [8, 3], "-s values travel as validated ints"
    assert args["partition"] == "px"
    assert timeout == 180.0 and retries == 0, (timeout, retries)
    assert out["hits"][0]["id"] == 6


def test_recall_symbolic_values_must_be_ints(root_task3_7_graph, monkeypatch):
    fd = FakeDaemon({}).install(monkeypatch)
    with pytest.raises(verbs.VerbArgsError):
        verbs.graph(root_task3_7_graph, action="recall", query="q", symbolic=["8", "not-an-id"])
    assert fd.calls == []


def test_recall_transport_timeout_is_busy(root_task3_7_graph, monkeypatch):
    FakeDaemon({"graph_recall": TimeoutError("timed out")}).install(monkeypatch)
    with pytest.raises(verbs.VerbBusyError):
        verbs.graph(root_task3_7_graph, action="recall", query="q")


def test_cli_recall_never_loads_an_embedder_in_process(gstore, monkeypatch):
    """The defect: `rmx recall` built `Embedder()` (sentence-transformers) in the
    CLI process. Through the verb the daemon embeds."""
    root, _ids = gstore
    make_snapshot(root)

    class _NoLocalModel:
        def __init__(self, *a, **k):
            raise AssertionError("Embedder() constructed in the caller's process")
    monkeypatch.setattr("refmatrix.embedder.Embedder", _NoLocalModel)
    fd = FakeDaemon({"graph_recall": {"ok": True, "result": {"hits": [
        {"rank": 1, "id": 6, "score": 0.0, "kind": "doc", "name": "CANARY-d3",
         "path": "/p"}]}}}).install(monkeypatch)
    r = CliRunner().invoke(cli_mod.main, ["recall", "document number 3", "--json"])
    assert not isinstance(r.exception, AssertionError), r.exception
    assert r.exit_code == 0, r.output
    assert "graph_recall" in fd.ops() and "CANARY-d3" in r.output


# The base CLI's rank order (591a2fb `recall_cmd`, unchanged at 2bc1405) on the
# `graph_store` fixture with `HashEmbedder` patched in as `refmatrix.embedder.Embedder`
# — recorded in workflow/review-output/task-3.7/probe-b.log. ids: d0..d5 = 3..8.
_BASE_ORDER = {
    "dense": ({"query": "document number 3"},
              [(6, 0.0), (7, 0.1563), (4, 0.2483), (5, 0.2927), (3, 0.4916), (8, 0.7308)]),
    "prefilter": ({"query": "document number 3", "concept": ["beta"]},
                  [(6, 0.0), (7, 0.1563), (5, 0.2927), (8, 0.7308)]),
    "hybrid": ({"query": "document number 3", "symbolic": [8, 3]},
               [(8, 0.0321), (3, 0.032), (6, 0.0167), (7, 0.0164), (4, 0.0161), (5, 0.0159)]),
    "symbolic_only": ({"query": "x", "symbolic": [4, 7], "no_dense": True},
                      [(4, 1.0), (7, 0.5)]),
}


@pytest.mark.parametrize("case", sorted(_BASE_ORDER))
def test_graph_recall_op_reproduces_the_base_cli_rank_order(gstore, case):
    """#fam-graph-read-recall (r1 B2, r2 M3): `graph_recall` runs the CLI's own
    algorithm server-side — bitmap_prefilter → dense_recall, hybrid_recall when -s,
    the symbolic-only fallback — no rerank, no BM25 fusion. ONE deterministic
    embedder is injected through the daemon's `_embedder()` cache."""
    root, _ids = gstore
    make_snapshot(root)
    assert "graph_recall" in dm.OPS, "no graph_recall daemon op"
    args, expected = _BASE_ORDER[case]
    s = Store(root)
    s.init()
    d = dm.Daemon(root)
    d.store = s
    d._log = lambda msg: None
    d._embedder_inst = HashEmbedder()
    try:
        out = dm.OPS["graph_recall"](d, {"k": 10, "kinds": None,
                                          "partition": discovery.store_name(root), **args})
    finally:
        s.close()
    got = [(h["id"], round(float(h["score"]), 4)) for h in out["hits"]]
    assert got == expected, (case, got)
    assert [h["rank"] for h in out["hits"]] == list(range(1, len(expected) + 1))
    assert out["hits"][0]["name"] == f"d{expected[0][0] - 3}.md"


# ---- dense (search-dense) ------------------------------------------------------------


def _ann_answer(args):
    return {"ok": True, "result": {"hits": [{"id": 6, "distance": 0.1},
                                            {"id": 3, "distance": 0.5}]}}


def test_dense_sends_partition_and_resolves_names_from_it(root_task3_7_graph, monkeypatch):
    graph_store(root_task3_7_graph, partition="px")
    make_snapshot(root_task3_7_graph)
    fd = FakeDaemon({"ann_search": _ann_answer}).install(monkeypatch)
    out = verbs.graph(root_task3_7_graph, action="dense", query="q", k=4, kinds=["doc"], partition="px")
    _op, args, timeout, retries = fd.last("ann_search")
    assert args.get("partition") == "px", ("ids resolve against the wrong partition", args)
    assert args["k"] == 4 and args["kinds"] == ["doc"]
    assert timeout == 180.0 and retries == 0
    assert [h["name"] for h in out["hits"]] == ["d3.md", "d0.md"], out


def test_cli_search_dense_forwards_the_cli_partition(root_task3_7_graph, monkeypatch):
    """The defect: `rmx -p X search-dense` never sent `partition` to ann_search."""
    graph_store(root_task3_7_graph, partition="px")
    make_snapshot(root_task3_7_graph)
    fd = FakeDaemon({"ann_search": _ann_answer}).install(monkeypatch)
    r = CliRunner().invoke(cli_mod.main, ["-p", "px", "search-dense", "q"])
    assert "ann_search" in fd.ops(), r.output
    assert fd.last("ann_search")[1].get("partition") == "px"


# ---- stats ----------------------------------------------------------------------------


def test_stats_reads_counts_from_the_snapshot_route(gstore):
    root, _ids = gstore
    out = verbs.graph(root, action="stats")
    assert out["entities"] == {"doc": 6, "concept": 2}, out
    assert out["source"] == "in-process"


def test_stats_stale_goes_through_the_daemon_stats_op(root_task3_7_graph, monkeypatch):
    """r3 S1: the replica's tracked_files is not refreshed, so --stale is the writer's."""
    fd = FakeDaemon({"stats": {"ok": True, "result": {
        "entities": {}, "linkages": {}, "stale_files": []}}}).install(monkeypatch)
    out = verbs.graph(root_task3_7_graph, action="stats", stale=True)
    _op, args, timeout, retries = fd.last("stats")
    assert args.get("include_stale") is True, args
    assert timeout == 10.0 and retries == 0
    assert out["stale_files"] == []


def test_stats_stale_with_no_daemon_is_in_process(gstore):
    root, _ids = gstore
    out = verbs.graph(root, action="stats", stale=True)
    assert "stale_files" in out and out["source"] == "in-process", out


def test_stats_stale_on_a_busy_daemon_is_busy(silent_with_snapshot):
    with pytest.raises(verbs.VerbBusyError):
        verbs.graph(silent_with_snapshot.root, action="stats", stale=True)


# ---- concept timeline -----------------------------------------------------------------

_SESSION_ROW = {"id": 90, "name": "sess-1", "mtype": "session",
                "content": "# Session about alpha {#root}\nworked on alpha",
                "metadata": {"session_id": "sess-1", "ended": "2026-10-01T10:00:00",
                             "files_touched": []}}


def test_timeline_session_leg_goes_through_memory_search_on_the_sessions_partition(
        root_task3_7_graph, monkeypatch):
    graph_store(root_task3_7_graph)
    make_snapshot(root_task3_7_graph)
    fd = FakeDaemon({
        "memory_search": {"ok": True, "result": {"rows": [_SESSION_ROW]}},
        "memory_iter": {"ok": True, "result": {"rows": [_SESSION_ROW]}},
    }).install(monkeypatch)
    out = verbs.graph(root_task3_7_graph, action="timeline", concept="alpha", git=False)
    _op, args, timeout, retries = fd.last("memory_search")
    assert args["partition"] == "sessions-proj", args
    assert timeout <= 60.0 and retries == 0, (timeout, retries)
    assert any(e["type"] == "session" for e in out["events"]), out
    assert out["resolved_files"] == 4 and out["warnings"] == [], out


def _rw_store_opens(monkeypatch) -> list:
    opened: list = []
    real = Store.__init__

    def rec(self, root, *a, **kw):
        if not kw.get("read_only") and not (len(a) >= 3 and a[2]):
            opened.append(str(root))
        return real(self, root, *a, **kw)
    monkeypatch.setattr(Store, "__init__", rec)
    return opened


def test_timeline_on_a_busy_daemon_warns_and_never_opens_the_writer(silent_with_snapshot,
                                                                  monkeypatch):
    """The defect: a busy daemon failed ping, the helper opened `Store(root,
    partition=…)` read-WRITE on the active slot, and `except Exception: pass` hid it."""
    opened = _rw_store_opens(monkeypatch)
    out = verbs.graph(silent_with_snapshot.root, action="timeline", concept="alpha", git=False)
    assert opened == [], f"read-write Store opened under a busy daemon: {opened}"
    assert out["warnings"] and any("session" in w for w in out["warnings"]), out
    assert out["resolved_files"] == 4, "the graph leg still answers"


def test_cli_timeline_json_carries_the_failed_leg(silent_with_snapshot):
    r = CliRunner().invoke(cli_mod.main, ["concept", "timeline", "alpha", "--no-git", "--json"])
    assert r.exit_code == 0, r.output
    doc = json.loads(r.output)
    assert doc.get("warnings"), ("a failed session leg must be reported", doc)


def test_timeline_git_leg_outside_a_repo_is_a_warning(gstore):
    """C8: a leg skipped by design (no git repo) reports it."""
    root, _ids = gstore
    out = verbs.graph(root, action="timeline", concept="alpha", git=True)
    assert any("git" in w.lower() for w in out["warnings"]), out


def _funcs_named(path: Path, pred):
    tree = ast.parse(path.read_text())
    return [f for f in ast.walk(tree)
            if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and pred(f.name)]


@pytest.mark.repo_guard("code")
def test_no_timeline_code_swallows_an_exception_or_opens_the_writer():
    """C8 + #fam-graph-read: the two `except Exception: pass` blocks and the direct
    `Store(...)` open in `_iter_session_memories` are gone."""
    bad = []
    for path in (*sorted((_SRC / "cli").glob("*.py")), _SRC / "verbs.py"):
        for fn in _funcs_named(path, lambda n: "timeline" in n or n == "_iter_session_memories"):
            for h in ast.walk(fn):
                if isinstance(h, ast.ExceptHandler) and all(isinstance(b, ast.Pass)
                                                            for b in h.body):
                    bad.append(f"{path.name}:{fn.name}:{h.lineno} except: pass")
            if fn.name == "_iter_session_memories":
                for c in ast.walk(fn):
                    if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "Store":
                        bad.append(f"{path.name}:{fn.name}:{c.lineno} direct Store(...) open")
    assert not bad, "\n".join(bad)


# ---- the gmd-curator `top mentions` lines → `rmx primer` (r1 M3) ------------------------


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("rel", ["src/refmatrix/templates/agents/gmd-curator.md",
                                 ".claude/agents/gmd-curator.md"])
def test_gmd_curator_no_longer_teaches_top_mentions(rel):
    text = (_REPO / rel).read_text()
    assert "rmx top mentions" not in text, f"{rel} still teaches `rmx top mentions -k N`"
    assert "rmx primer" in text, f"{rel}: the most-referenced entities are `rmx primer`"


# ---- C1 / C6: the batch-B verbs are generated MCP tools; per-action defaults ------------

_BATCH_B_ACTIONS = {
    "rmx_graph": {"neighbors", "co_occur", "top", "describe", "recall", "dense", "stats",
                  "timeline"},
    "rmx_canon": {"find", "siblings", "link"},
}


@pytest.mark.parametrize("vname", sorted(_BATCH_B_ACTIONS))
def test_batch_b_verb_is_a_generated_mcp_tool_with_its_actions(vname):
    import refmatrix.mcp as mcp
    assert vname in verbs.VERBS and vname in mcp.TOOLS, vname
    schema = mcp.TOOLS[vname]["schema"]
    assert schema == verbs.VERBS[vname].schema
    assert set(schema["properties"]["action"]["enum"]) == _BATCH_B_ACTIONS[vname]


def test_graph_action_defaults_resolve_the_shared_param_conflicts():
    """r1 S1: `limit` 50 vs 20, `k` 10 vs 40, `linkage` multi/None vs "mentions";
    recall / dense carry the 180 s cold-model budget (#budgets)."""
    ad = verbs.ACTION_DEFAULTS
    assert ad[("rmx_graph", "neighbors")]["limit"] == 50
    assert ad[("rmx_graph", "co_occur")]["limit"] == 20
    assert ad[("rmx_graph", "co_occur")]["linkage"] == "mentions"
    assert ad[("rmx_graph", "top")]["linkage"] == "mentions"
    assert ad[("rmx_graph", "top")]["k"] == 10
    assert ad[("rmx_graph", "timeline")]["k"] == 40
    assert ad[("rmx_graph", "recall")]["timeout"] == 180.0
    assert ad[("rmx_graph", "dense")]["timeout"] == 180.0
    import inspect
    sig = inspect.signature(verbs.graph)
    for p in ("limit", "k", "linkage"):
        assert sig.parameters[p].default is None, f"{p}: a per-action default is X | None = None"


# ---- recall / dense with NO daemon (spec b12c0ed #fam-graph-read-recall "No daemon") -----
#
# C4a: on VerbAbsentError ONLY, recall / dense run the SAME library function the
# `graph_recall` / `ann_search` op runs, in-process over a read-only store, with the
# embedder from the ONE module-level accessor `recall.shared_embedder(root)` — which
# `Daemon._embedder` delegates to, so no in-process `Daemon(...)` is ever needed (C3) —
# patched here to the ONE HashEmbedder for both paths; `source: "in-process"`. Busy
# never runs in-process.
# RMX_RERANK=0 keeps the cross-encoder (on by default) out of both paths.


def _op_result(root, op, args):
    s = Store(root)
    s.init()
    d = dm.Daemon(root)
    d.store = s
    d._log = lambda msg: None
    try:
        return dm.OPS[op](d, {"partition": discovery.store_name(root), **args})
    finally:
        s.close()


@pytest.mark.parametrize("case", sorted(_BASE_ORDER))
def test_recall_with_no_daemon_ranks_exactly_as_the_daemon_op(gstore, monkeypatch, case):
    root, _ids = gstore
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.setattr("refmatrix.recall.shared_embedder", lambda root, *a, **k: HashEmbedder())
    assert not dm.ping(root)
    args, expected = _BASE_ORDER[case]
    out = verbs.graph(root, action="recall", k=10, **args)
    got = [(h["id"], round(float(h["score"]), 4)) for h in out["hits"]]
    assert got == expected, (case, got)
    assert out["source"] == "in-process", out
    assert "graph_recall" in dm.OPS
    op = _op_result(root, "graph_recall", {"k": 10, "kinds": None, **args})
    assert [(h["id"], round(float(h["score"]), 4)) for h in op["hits"]] == got, (
        "the no-daemon path and the daemon op disagree")


def test_dense_with_no_daemon_ranks_exactly_as_the_ann_search_op(gstore, monkeypatch):
    root, _ids = gstore
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.setattr("refmatrix.recall.shared_embedder", lambda root, *a, **k: HashEmbedder())
    assert not dm.ping(root)
    out = verbs.graph(root, action="dense", query="document number 3", k=10)
    assert out["source"] == "in-process", out
    op = _op_result(root, "ann_search", {"query": "document number 3", "k": 10,
                                         "rerank": False})
    want = [(h["id"], round(float(h["distance"]), 4)) for h in op["hits"]]
    got = [(h["id"], round(float(h["distance"]), 4)) for h in out["hits"]]
    assert got == want and got[0][0] == 6, (got, want)
    assert out["hits"][0]["name"] == "d3.md"


@pytest.mark.parametrize("action,kw", [("recall", {"query": "document number 3"}),
                                       ("dense", {"query": "document number 3"})])
def test_recall_and_dense_on_a_busy_daemon_never_run_in_process(silent_with_snapshot,
                                                                monkeypatch, action, kw):
    loaded: list = []
    monkeypatch.setattr("refmatrix.recall.shared_embedder",
                        lambda root, *a, **k: loaded.append("shared_embedder") or HashEmbedder())

    class _NoModel:
        def __init__(self, *a, **k):
            loaded.append("Embedder()")
            raise AssertionError("embedder constructed under a busy daemon")
    monkeypatch.setattr("refmatrix.embedder.Embedder", _NoModel)
    opened: list = []
    real = Store.__init__

    def rec(self, root, *a, **k):
        opened.append((str(root), k.get("read_only")))
        return real(self, root, *a, **k)
    monkeypatch.setattr(Store, "__init__", rec)
    with pytest.raises(verbs.VerbBusyError):
        verbs.graph(silent_with_snapshot.root, action=action, **kw)
    assert opened == [], f"an in-process store was opened under a busy daemon: {opened}"
    assert loaded == [], f"an embedder was loaded under a busy daemon: {loaded}"


def test_the_daemon_embedder_accessor_delegates_to_the_one_shared_seam(gstore, monkeypatch):
    """The daemon path and the in-process path provably share ONE embedder seam."""
    root, _ids = gstore
    sentinel = HashEmbedder()
    seen: list = []
    monkeypatch.setattr("refmatrix.recall.shared_embedder",
                        lambda r, *a, **k: seen.append(r) or sentinel)
    d = dm.Daemon(root)
    d._log = lambda msg: None
    assert d._embedder() is sentinel, "Daemon._embedder does not delegate to recall.shared_embedder"
    assert seen, "recall.shared_embedder was never asked"


@pytest.mark.parametrize("action,kw", [("recall", {"query": "document number 3"}),
                                       ("dense", {"query": "document number 3"})])
def test_the_no_daemon_path_never_constructs_a_daemon(gstore, monkeypatch, action, kw):
    """C3: never an in-process `Daemon(...)` — the old search-dense fallback built one."""
    root, _ids = gstore
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.setattr("refmatrix.recall.shared_embedder", lambda r, *a, **k: HashEmbedder())
    built: list = []
    real = dm.Daemon.__init__

    def rec(self, *a, **k):
        built.append(a[:1])
        return real(self, *a, **k)
    monkeypatch.setattr(dm.Daemon, "__init__", rec)
    out = verbs.graph(root, action=action, k=10, **kw)
    assert out["source"] == "in-process", out
    assert built == [], f"Daemon(...) constructed on the in-process {action} path: {built}"


# ---- folded from test_task3_7_matrix.py: Task 3.7 batch C — the matrix-edit family as `rmx_matrix` actions (RED). 

@pytest.fixture
def root_task3_7_matrix(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37m-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


# ---- #fam-matrix-edit-partition: the two ops honour `partition` ----------------------


def _daemon_on(root):
    s = Store(root)
    s.init()
    d = dm.Daemon(root)
    d.store = s
    d._log = lambda msg: None
    return d, s


@pytest.mark.parametrize("op,args,kind", [
    ("add_concept", {"name": "foo"}, "concept"),
    ("upsert_entity", {"kind": "doc", "name": "foo.md"}, "doc"),
])
def test_the_write_op_lands_in_the_requested_partition(root_task3_7_matrix, op, args, kind):
    init_store(root_task3_7_matrix)
    d, s = _daemon_on(root_task3_7_matrix)
    try:
        dm.OPS[op](d, {**args, "partition": "px"})
    finally:
        s.close()
    assert entity_names(root_task3_7_matrix, kind, partition="px") == {args["name"]}, (
        f"{op} ignored partition — it wrote to the daemon's bound partition")
    assert entity_names(root_task3_7_matrix, kind) == set()


# ---- writes: one classified attempt, partition forwarded ------------------------------


def test_add_concept_is_one_write_with_partition(root_task3_7_matrix, monkeypatch):
    fd = FakeDaemon({"add_concept": {"ok": True, "result": {"id": 4242}}}).install(monkeypatch)
    out = verbs.matrix(root_task3_7_matrix, action="add_concept", name="foo", description="d",
                       no_protect=True, partition="px")
    _op, args, timeout, retries = fd.last("add_concept")
    assert args["name"] == "foo" and args["description"] == "d"
    assert args["protected"] is False and args["partition"] == "px", args
    assert timeout == 60.0 and retries == 0
    assert out["id"] == 4242


def test_add_entity_forwards_its_fields(root_task3_7_matrix, monkeypatch):
    fd = FakeDaemon({"upsert_entity": {"ok": True, "result": {"id": 7}}}).install(monkeypatch)
    verbs.matrix(root_task3_7_matrix, action="add_entity", kind="doc", name="x.md", path="/p/x.md",
                 tldr="t", meta='{"a": 1}')
    _op, args, _t, _r = fd.last("upsert_entity")
    assert (args["kind"], args["name"], args["path"], args["tldr"]) == ("doc", "x.md",
                                                                        "/p/x.md", "t")
    assert args["meta"] in ('{"a": 1}', {"a": 1}) and args["protected"] is True
    assert args["partition"] == discovery.store_name(root_task3_7_matrix)


def test_link_sends_names_and_one_write(root_task3_7_matrix, monkeypatch):
    """Remedy r1 R-S1: the verb sends NAMES; the op resolves them under the writer (an
    id resolved on the lagging snapshot made add-then-link fail)."""
    fd = FakeDaemon({"link": {"ok": True, "result": {"created": True}}}).install(monkeypatch)
    out = verbs.matrix(root_task3_7_matrix, action="link", concept="beta", entity="d0.md", linkage="defines")
    _op, args, timeout, retries = fd.last("link")
    assert args["concept"] == "beta" and args["entity"] == "d0.md", args
    assert args["linkage"] == "defines" and timeout == 60.0 and retries == 0
    assert out["created"] is True


def test_a_write_timeout_is_busy_and_not_confirmed_task3_7_matrix(root_task3_7_matrix, monkeypatch):
    FakeDaemon({"add_concept": TimeoutError("timed out")}).install(monkeypatch)
    with pytest.raises(verbs.VerbBusyError) as ei:
        verbs.matrix(root_task3_7_matrix, action="add_concept", name="foo")
    assert "not confirmed" in str(ei.value)


def test_a_write_refusal_carries_the_daemons_words(root_task3_7_matrix, monkeypatch):
    FakeDaemon({"add_linkage_type": {"ok": False, "error": "CANARY-lt-no"}}).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.matrix(root_task3_7_matrix, action="add_linkage_type", name="frob")
    assert "CANARY-lt-no" in str(ei.value)


# ---- C4a: no daemon ⇒ in-process ---------------------------------------------------------


def test_no_daemon_add_then_link_then_list_in_process(root_task3_7_matrix):
    init_store(root_task3_7_matrix, [("doc", "a.md")])
    assert not dm.ping(root_task3_7_matrix)
    c = verbs.matrix(root_task3_7_matrix, action="add_concept", name="topic")
    assert c["source"] == "in-process" and isinstance(c["id"], int), c
    lk = verbs.matrix(root_task3_7_matrix, action="link", concept="topic", entity="a.md")
    assert lk["created"] is True, lk
    rows = verbs.matrix(root_task3_7_matrix, action="list_entities", kind="concept")["rows"]
    assert "topic" in [r["name"] for r in rows]


def test_no_daemon_save_query_then_run(root_task3_7_matrix):
    ids = graph_store(root_task3_7_matrix)
    verbs.matrix(root_task3_7_matrix, action="save_query", name="q1", body="mentions:alpha")
    qs = verbs.matrix(root_task3_7_matrix, action="list_queries")["rows"]
    assert {"name": "q1", "body": "mentions:alpha"} in qs, qs
    out = verbs.matrix(root_task3_7_matrix, action="run", name="q1")
    assert sorted(r["id"] for r in out["rows"]) == ids["docs"][:4], out


def test_list_linkages_reads_the_registered_types(root_task3_7_matrix):
    graph_store(root_task3_7_matrix)
    rows = verbs.matrix(root_task3_7_matrix, action="list_linkages")["rows"]
    assert "mentions" in [r["name"] for r in rows]


# ---- list_entities: limit + CLI --json -----------------------------------------------------


def test_list_entities_defaults_to_200_rows(root_task3_7_matrix):
    init_store(root_task3_7_matrix, [("doc", f"f{i:03d}.md") for i in range(205)])
    out = verbs.matrix(root_task3_7_matrix, action="list_entities")
    assert len(out["rows"]) == 200, len(out["rows"])
    assert len(verbs.matrix(root_task3_7_matrix, action="list_entities", limit=5)["rows"]) == 5


def test_cli_list_entities_json(root_task3_7_matrix):
    init_store(root_task3_7_matrix, [("code", "x.py")])
    r = CliRunner().invoke(cli_mod.main, ["list", "entities", "--kind", "code", "--json"])
    assert r.exit_code == 0, r.output
    doc = json.loads(r.output)
    rows = doc["rows"] if isinstance(doc, dict) else doc
    assert [x["name"] for x in rows] == ["x.py"], doc


# ---- #fam-matrix-edit-dead -------------------------------------------------------------------


_DIALS = {"_call", "call", "global_call", "_write_or_local", "_memory_daemon_call",
          "_session_call"}


def _src_dials_of(op: str) -> list:
    """Every src call that DIALS the daemon op `op`: a call of `_call` / `daemon.call` /
    `global_call` (or a wrapper that takes the op name the same way) whose op argument is
    the literal `op`. A string that merely equals an op name — `list_linkages` is also an
    rmx_matrix ACTION — is not a dial."""
    import ast
    hits = []
    for p in sorted((_REPO / "src" / "refmatrix").rglob("*.py")):
        for c in ast.walk(ast.parse(p.read_text())):
            if not isinstance(c, ast.Call):
                continue
            f = c.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if name not in _DIALS:
                continue
            args = list(c.args) + [k.value for k in c.keywords if k.arg == "op"]
            if any(isinstance(a, ast.Constant) and a.value == op for a in args):
                hits.append(f"{p.name}:{c.lineno}")
    return hits


@pytest.mark.repo_guard("code")
@pytest.mark.parametrize("op", ["iter_entities", "list_linkages", "list_saved_queries"])
def test_a_dead_writer_locking_read_op_is_gone_unless_a_verb_calls_it(op):
    if _src_dials_of(op):          # something in src dials it: then it must exist
        assert op in dm.OPS, f"{op} is dialled ({_src_dials_of(op)}) but not served"
        return
    assert op not in dm.OPS, f"{op} is still registered"
    assert op not in dm.CLI_OPS, f"{op} is still on the interactive pool list"


# ---- the hidden aliases follow their targets -----------------------------------------------


def test_every_hidden_alias_target_is_a_rmx_matrix_twin():
    for alias, target in verbs.HIDDEN_ALIASES.items():
        twin = "rmx_matrix" if verbs.CLI_MAP.get("rmx_matrix") == target else (
            verbs.CLI_ACTIONS.get(target, (None, None))[0])
        assert twin == "rmx_matrix", (alias, target, twin)


def test_a_hidden_alias_calls_the_verb_like_its_target(root_task3_7_matrix, monkeypatch):
    import inspect
    sig = inspect.signature(verbs.matrix)
    seen: list = []

    def rec(r, *a, **kw):
        b = sig.bind(r, *a, **kw)
        b.apply_defaults()
        seen.append(b.arguments)
        return {"id": 4242}
    monkeypatch.setattr(verbs, "matrix", rec)
    res = CliRunner().invoke(cli_mod.main, ["add-concept", "foo"])
    assert res.exit_code == 0, res.output
    assert seen and seen[-1]["action"] == "add_concept" and seen[-1]["name"] == "foo"
    assert "4242" in res.output


# ---- folded from test_task3_7_refine.py: Task 3.7 batch C — `rmx_refine(action=list|show)` over `verbs._hub_rpc` (RED). 

_ROWS = [
    {"id": "a1b2c3d4e5f6", "ts": "2026-10-01T10:00", "scope": "project", "project": "proj",
     "status": "pending", "suggested": {"name": "n1", "mtype": "note", "content": "body one"}},
    {"id": "a1ffffffffff", "ts": "2026-10-02T10:00", "scope": "global", "project": None,
     "status": "pending", "suggested": {"name": "n2", "mtype": "note", "content": "body two"}},
    {"id": "b9b9b9b9b9b9", "ts": "2026-10-03T10:00", "scope": "project", "project": "other",
     "status": "pending", "suggested": {"name": "n3", "mtype": "note", "content": "body 3"}},
]


@pytest.fixture
def hub(monkeypatch, tmp_path):
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    sent: list = []
    state = {"resp": {"ok": True, "result": {"candidates": list(_ROWS)}}}

    def rpc(op, args=None, **kw):
        sent.append((op, args))
        r = state["resp"]
        if isinstance(r, BaseException):
            raise r
        return r
    monkeypatch.setattr(hub_mod, "is_running", lambda: True)
    monkeypatch.setattr(hub_mod, "rpc", rpc)
    return root, sent, state


def test_list_goes_through_the_hub_and_filters(hub):
    root, sent, _state = hub
    out = verbs.refine(root, action="list", scope="project", project_filter="other")
    assert sent[-1] == ("refine_list", {"status": "pending"}), sent
    assert [c["id"] for c in out["candidates"]] == ["b9b9b9b9b9b9"]
    assert out["total"] == 1 and out["shown"] == 1


def test_list_limit_caps_shown_not_total(hub):
    root, _sent, _state = hub
    out = verbs.refine(root, action="list", limit=2)
    assert out["shown"] == 2 and out["total"] == 3, out


def test_a_hub_refusal_is_a_verb_error_not_an_empty_list(hub):
    root, _sent, state = hub
    state["resp"] = {"ok": False, "error": "CANARY-hub-no"}
    with pytest.raises(verbs.VerbError) as ei:
        verbs.refine(root, action="list")
    assert "CANARY-hub-no" in str(ei.value)


def test_a_hub_timeout_is_a_verb_error(hub):
    root, _sent, state = hub
    state["resp"] = TimeoutError("timed out")
    with pytest.raises(verbs.VerbError):
        verbs.refine(root, action="list")


def test_cli_refine_list_refusal_fails_loudly(hub):
    _root, _sent, state = hub
    state["resp"] = {"ok": False, "error": "CANARY-hub-no"}
    r = CliRunner().invoke(cli_mod.main, ["refine", "list"])
    assert r.exit_code != 0, r.output
    assert "no pending candidates" not in r.output
    assert "CANARY-hub-no" in r.output + (r.stderr or "")


def test_show_resolves_a_unique_prefix_over_all_statuses(hub):
    root, sent, _state = hub
    out = verbs.refine(root, action="show", cand_id="b9b9")
    assert sent[-1] == ("refine_list", {"status": "all"})
    assert out["candidate"]["id"] == "b9b9b9b9b9b9"


def test_show_ambiguous_prefix_is_an_args_error_and_no_match_a_verb_error(hub):
    root, _sent, _state = hub
    with pytest.raises(verbs.VerbArgsError):
        verbs.refine(root, action="show", cand_id="a1")
    with pytest.raises(verbs.VerbError):
        verbs.refine(root, action="show", cand_id="zz")


def test_the_project_filter_is_not_named_project():
    import inspect
    sig = inspect.signature(verbs.refine)
    assert "project_filter" in sig.parameters and "project" not in sig.parameters
    assert set(verbs.VERBS["rmx_refine"].schema["properties"]["action"]["enum"]) == {
        "list", "show"}


@pytest.mark.repo_guard("code", "process")
@pytest.mark.parametrize("path", [("refine", "accept"), ("refine", "reject")])
def test_accept_and_reject_are_the_operator_gate_with_a_code_checked_reason(path):
    cat, reason = verbs.LEGACY_UNPAIRED[path]
    assert cat == "operator", cat
    assert "verb-it" not in reason and "gmd-curator agent drives" not in reason, reason
    assert "approval" in reason, "the reason names the human approval gate"
    for rel in ("src/refmatrix/templates/agents/gmd-curator.md", ".claude/agents/gmd-curator.md"):
        assert "rmx refine" not in (_REPO / rel).read_text(), rel


# ---- folded from test_task3_7_session.py: Task 3.7 batch C — `rmx_session(action=list|recall|show)` (RED). 

@pytest.fixture
def root_task3_7_session(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37s-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


def _card(i, *, project="/w/proj", branch="main", ended=None, body="worked on parser"):
    sid = f"{i:08d}-aaaa-bbbb-cccc-dddddddddddd"
    return {"name": f"session-{sid[:8]}", "mtype": "session",
            "content": f"# Session {i} title {{#root}}\n{body}",
            "metadata": {"session_id": sid, "project": project, "branch": branch,
                         "started": f"2026-10-0{i}T09:00:00",
                         "ended": ended or f"2026-10-0{i}T10:00:00", "turn_count": i}}


def _seed(root, cards):
    init_store(root)
    s = Store(root)
    try:
        with s.with_partition("sessions-proj"):
            for c in cards:
                s.add_memory(name=c["name"], content=c["content"], mtype="session",
                             metadata=c["metadata"])
    finally:
        s.close()


def _store_opens(monkeypatch) -> list:
    opened: list = []
    real = Store.__init__

    def rec(self, r, *a, **k):
        opened.append((str(r), k.get("read_only")))
        return real(self, r, *a, **k)
    monkeypatch.setattr(Store, "__init__", rec)
    return opened


# ---- C9: project_filter ---------------------------------------------------------------


def test_the_project_filter_is_not_named_project_task3_7_session():
    sig = inspect.signature(verbs.session)
    assert "project_filter" in sig.parameters and "project" not in sig.parameters
    props = verbs.VERBS["rmx_session"].schema["properties"]
    assert "project_filter" in props
    assert set(props["action"]["enum"]) == {"list", "recall", "show"}


def test_an_mcp_project_selector_does_not_filter_sessions(root_task3_7_session):
    _seed(root_task3_7_session, [_card(1, project="/w/proj"), _card(2, project="/w/other")])
    out = verbs.VERBS["rmx_session"].run(root_task3_7_session, {"action": "list", "project": "elsewhere",
                                                "project_filter": "other"})
    assert [s["project"] for s in out["sessions"]] == ["/w/other"], out


# ---- budgets + routing (daemon up) -------------------------------------------------------


def test_list_reads_memory_iter_on_the_sessions_partition_with_one_attempt(root_task3_7_session, monkeypatch):
    fd = FakeDaemon({"memory_iter": {"ok": True, "result": {
        "rows": [_card(1), _card(3), _card(2)]}}}).install(monkeypatch)
    out = verbs.session(root_task3_7_session, action="list")
    _op, args, timeout, retries = fd.last("memory_iter")
    assert args["partition"] == "sessions-proj" and timeout == 60.0 and retries == 0, (args,
                                                                                      timeout)
    assert [s["turn_count"] for s in out["sessions"]] == [3, 2, 1], "ended DESC"
    assert out["total"] == 3
    assert {"session_id", "project", "branch", "ended", "turn_count", "title"} <= set(
        out["sessions"][0])


def test_list_limit_offset_and_filters(root_task3_7_session, monkeypatch):
    FakeDaemon({"memory_iter": {"ok": True, "result": {"rows": [
        _card(i, branch="main" if i % 2 else "dev") for i in range(1, 7)]}}}).install(monkeypatch)
    out = verbs.session(root_task3_7_session, action="list", branch="main", limit=2, offset=1)
    assert [s["turn_count"] for s in out["sessions"]] == [3, 1], out
    assert out["total"] == 3


def test_recall_with_a_query_searches_with_the_cli_limit(root_task3_7_session, monkeypatch):
    fd = FakeDaemon({"memory_search": {"ok": True, "result": {
        "rows": [_card(2, body="the parser bug"), {"name": "x", "mtype": "note"}]}}}
    ).install(monkeypatch)
    out = verbs.session(root_task3_7_session, action="recall", query="parser", k=5)
    _op, args, timeout, retries = fd.last("memory_search")
    assert args["query"] == "parser" and args["limit"] == 100, "max(k * 4, 100)"
    assert args["partition"] == "sessions-proj" and timeout == 60.0 and retries == 0
    assert [s["turn_count"] for s in out["sessions"]] == [2], "non-session rows dropped"
    assert out["sessions"][0]["snippet"], out


def test_show_gets_the_card_by_name(root_task3_7_session, monkeypatch):
    fd = FakeDaemon({"memory_get": {"ok": True, "result": {"memory": _card(4)}}}
                    ).install(monkeypatch)
    out = verbs.session(root_task3_7_session, action="show", session_id="00000004")
    assert fd.last("memory_get")[1]["partition"] == "sessions-proj"
    assert out["session"]["name"] == "session-00000004", out


def test_a_refusal_is_a_verb_error_not_an_empty_list(root_task3_7_session, monkeypatch):
    FakeDaemon({"memory_iter": {"ok": False, "error": "CANARY-sess-no"}}).install(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.session(root_task3_7_session, action="list")
    assert "CANARY-sess-no" in str(ei.value)


# ---- busy ⇒ VerbBusyError, no Store opened -------------------------------------------------


@pytest.mark.parametrize("action,kw", [("list", {}), ("recall", {"query": "parser"}),
                                       ("show", {"session_id": "00000001"})])
def test_a_busy_daemon_is_busy_and_opens_no_store(monkeypatch, action, kw):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    try:
        opened = _store_opens(monkeypatch)
        with pytest.raises(verbs.VerbBusyError):
            verbs.session(d.root, action=action, **kw)
        assert opened == [], f"a Store was opened under a busy daemon: {opened}"
    finally:
        d.close()


def test_cli_session_recall_query_on_a_busy_daemon_never_opens_the_writer(monkeypatch):
    """The defect at ee12ebd: ping failed → `Store(root, partition=…)` read-WRITE."""
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    d = _SilentDaemon()
    try:
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        opened = _store_opens(monkeypatch)
        r = CliRunner().invoke(cli_mod.main, ["session", "recall", "parser"])
        assert [o for o in opened if not o[1]] == [], f"read-write Store opened: {opened}"
        assert r.exit_code != 0 and "busy" in (r.output + (r.stderr or "")), r.output
    finally:
        d.close()


# ---- absent ⇒ C4a in-process ---------------------------------------------------------------


def test_no_daemon_list_recall_show_read_in_process(root_task3_7_session):
    # card 1's body must NOT contain "parser": the in-process recall is the same substring
    # search the daemon's `memory_search` op runs, so the default body would match too.
    _seed(root_task3_7_session, [_card(1, body="worked on the lexer"), _card(2, body="the parser bug")])
    lst = verbs.session(root_task3_7_session, action="list")
    assert [s["turn_count"] for s in lst["sessions"]] == [2, 1], lst
    rec = verbs.session(root_task3_7_session, action="recall", query="parser")
    assert [s["turn_count"] for s in rec["sessions"]] == [2], rec
    show = verbs.session(root_task3_7_session, action="show", session_id="00000002")
    assert show["session"]["name"] == "session-00000002", show


def test_show_of_an_unknown_session_is_a_verb_error(root_task3_7_session):
    _seed(root_task3_7_session, [_card(1)])
    with pytest.raises(verbs.VerbError):
        verbs.session(root_task3_7_session, action="show", session_id="ffffffff")


# ---- #fam-session-stats: harness, re-routed onto the verb's list read ------------------------


def test_session_stats_is_harness_with_a_true_reason():
    cat, reason = verbs.LEGACY_UNPAIRED[("session", "stats")]
    assert cat == "harness" and "verb-it" not in reason, (cat, reason)


def test_session_stats_reads_through_the_verbs_list(root_task3_7_session, monkeypatch):
    _seed(root_task3_7_session, [_card(1), _card(2)])
    real = verbs.session
    calls: list = []

    def spy(r, *a, **kw):
        calls.append(kw.get("action", a[0] if a else None))
        return real(r, *a, **kw)
    monkeypatch.setattr(verbs, "session", spy)
    opened = _store_opens(monkeypatch)
    res = CliRunner().invoke(cli_mod.main, ["session", "stats"])
    assert res.exit_code == 0, res.output
    assert calls and set(calls) == {"list"}, calls
    assert [o for o in opened if not o[1]] == [], f"session stats opened the writer: {opened}"


# ---- folded from test_task3_7_taxonomy.py: Task 3.7 batch A — `rmx_taxonomy` and the tag-warning parity fix (RED). 

CORRUPT = b'{"categories": {"mine": {"tags": {"precious": {}}}  <-- truncated'


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "rmxhome"
    h.mkdir()
    monkeypatch.setenv("RMX_HOME", str(h))
    assert tax.taxonomy_path() == h / "taxonomy.json"
    return h


@pytest.fixture
def root_task3_7_taxonomy(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37t-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


def test_list_on_a_missing_file_returns_the_defaults_and_writes_nothing(home, root_task3_7_taxonomy):
    out = verbs.taxonomy(root_task3_7_taxonomy, action="list")
    assert out["categories"], out
    assert not (home / "taxonomy.json").exists(), "a READ wrote the taxonomy file"


def test_add_then_list_then_remove(home, root_task3_7_taxonomy):
    a = verbs.taxonomy(root_task3_7_taxonomy, action="add", category="mine", tag="shiny", desc="d",
                       color="#123456")
    assert a["added"] is True and a["tag"] == "shiny" and a["category"] == "mine", a
    cats = verbs.taxonomy(root_task3_7_taxonomy, action="list")["categories"]
    assert cats["mine"]["tags"]["shiny"] == {"description": "d", "color": "#123456"}
    r = verbs.taxonomy(root_task3_7_taxonomy, action="remove", tag="shiny")
    assert r == {"removed": True, "tag": "shiny"}, r
    assert verbs.taxonomy(root_task3_7_taxonomy, action="remove", tag="shiny")["removed"] is False


def test_add_uses_a_sidecar_lock_that_is_never_deleted(home, root_task3_7_taxonomy):
    verbs.taxonomy(root_task3_7_taxonomy, action="add", category="mine", tag="t1")
    assert (home / "taxonomy.json.lock").exists(), "no sidecar lock"
    verbs.taxonomy(root_task3_7_taxonomy, action="add", category="mine", tag="t2")
    assert (home / "taxonomy.json.lock").exists(), "the sidecar lock was deleted"
    assert not list(home.glob("*.tmp")), "a temp file was left behind"


def test_add_waits_for_the_sidecar_lock(home, root_task3_7_taxonomy):
    """r6 M3: the lock is on `taxonomy.json.lock`, not on the file the rename
    replaces. Held here, an add must not complete until it is released."""
    lock = home / "taxonomy.json.lock"
    fh = open(lock, "a+")
    fcntl.flock(fh, fcntl.LOCK_EX)
    done: list = []
    t = threading.Thread(target=lambda: done.append(
        verbs.taxonomy(root_task3_7_taxonomy, action="add", category="mine", tag="waited")))
    t.start()
    time.sleep(0.5)
    finished_while_held = bool(done)
    fcntl.flock(fh, fcntl.LOCK_UN)
    fh.close()
    t.join(10)
    assert not finished_while_held, "add ran while another writer held the sidecar lock"
    assert done and done[0]["added"] is True


@pytest.mark.parametrize("action,kw", [("add", {"category": "c", "tag": "t"}),
                                       ("remove", {"tag": "precious"})])
def test_a_corrupt_file_is_never_overwritten(home, root_task3_7_taxonomy, action, kw):
    p = home / "taxonomy.json"
    p.write_bytes(CORRUPT)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.taxonomy(root_task3_7_taxonomy, action=action, **kw)
    assert str(p) in str(ei.value), ("the refusal names the file", str(ei.value))
    assert p.read_bytes() == CORRUPT, "the user's vocabulary was overwritten"


def test_list_degrades_on_a_corrupt_file_with_a_warning(home, root_task3_7_taxonomy):
    p = home / "taxonomy.json"
    p.write_bytes(CORRUPT)
    out = verbs.taxonomy(root_task3_7_taxonomy, action="list")
    assert out["warnings"] and any(str(p) in w for w in out["warnings"]), out
    assert out["categories"] == {}, "a corrupt vocabulary must validate against nothing"
    assert p.read_bytes() == CORRUPT


def test_cli_add_on_a_corrupt_file_fails_and_keeps_the_file(home, root_task3_7_taxonomy):
    p = home / "taxonomy.json"
    p.write_bytes(CORRUPT)
    r = CliRunner().invoke(cli_mod.main, ["taxonomy", "add", "c", "t"])
    assert r.exit_code != 0, r.output
    assert p.read_bytes() == CORRUPT


# ---- tag_warnings parity -----------------------------------------------------------


def _memory_daemon(monkeypatch, root):
    from refmatrix import discovery
    return FakeDaemon({
        "partition_list": {"ok": True, "result": {"rows": [{"name": discovery.store_name(root)}]}},
        "memory_add": {"ok": True, "result": {"id": 11}},
        "memory_retag": lambda a: {"ok": True, "result": {"tags": list(a.get("add") or [])}},
    }).install(monkeypatch)


def test_memory_add_returns_tag_warnings_for_off_vocabulary_tags(home, root_task3_7_taxonomy, monkeypatch):
    fd = _memory_daemon(monkeypatch, root_task3_7_taxonomy)
    out = verbs.memory_add(root_task3_7_taxonomy, "n", "c", tags=["bug", "zzz-unknown"])
    assert fd.last("memory_add"), "the write must still happen"
    warns = out.get("tag_warnings")
    assert warns, out
    joined = " ".join(warns)
    assert "zzz-unknown" in joined and "bug" not in joined.replace("zzz-unknown", "")
    assert "rmx_taxonomy" in joined, "the warning points at rmx_taxonomy (action add)"


def test_memory_add_with_known_tags_has_no_tag_warnings(home, root_task3_7_taxonomy, monkeypatch):
    _memory_daemon(monkeypatch, root_task3_7_taxonomy)
    out = verbs.memory_add(root_task3_7_taxonomy, "n", "c", tags=["bug"])
    assert not out.get("tag_warnings"), out


def test_retag_returns_tag_warnings(home, root_task3_7_taxonomy, monkeypatch):
    _memory_daemon(monkeypatch, root_task3_7_taxonomy)
    out = verbs.memory(root_task3_7_taxonomy, action="retag", name="n", add=["zzz-unknown"])
    assert any("zzz-unknown" in w for w in out.get("tag_warnings") or []), out


def test_a_corrupt_vocabulary_never_blocks_memory_add(home, root_task3_7_taxonomy, monkeypatch):
    p = home / "taxonomy.json"
    p.write_bytes(CORRUPT)
    fd = _memory_daemon(monkeypatch, root_task3_7_taxonomy)
    out = verbs.memory_add(root_task3_7_taxonomy, "n", "c", tags=["zzz-unknown"])
    assert fd.last("memory_add")
    assert any(str(p) in w for w in out.get("tag_warnings") or []), (
        "the corruption is reported as a warning", out)
    assert p.read_bytes() == CORRUPT


# ---- folded from test_task3_7_remedy_r1.py: Task 3.7 remedy round 1 — RED (spec #remedy-r1; ch-bsd [[bsd-plan3-task37-impl-41c3568]] 

@pytest.fixture
def root_task3_7_remedy_r1(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37r-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


def _hook_commands(tmp_path) -> list:
    block = hooks_mod._claude_hook_block(tmp_path / ".refmatrix")
    return [h["command"] for evs in block["hooks"].values() for e in evs
            for h in e.get("hooks", []) if "command" in h]


# ---- R-B1 ---------------------------------------------------------------------------------


def test_no_generated_hook_drains_the_curator_spool(tmp_path):
    segs = [seg.strip() for c in _hook_commands(tmp_path) for seg in c.split(";")
            if "curator status" in seg]
    assert segs, "no generated hook runs `rmx curator status`"
    bad = [s for s in segs if "--drain" in s]
    assert not bad, f"a prompt hook drains entries the curator never saw: {bad}"


def test_cli_drain_that_printed_more_leaves_the_rest_in_the_spool(root_task3_7_remedy_r1):
    """The ledger's probe: 15 paths, the line shows at most 10 (`--limit`) and "+N more" — the
    N were never shown, so they must survive.

    Task 25.1 R0b (2026-11-13 contract update): the line is also fitted to
    `budget("curator_status")` (500 B), whole paths only, so it can show FEWER than 10; its
    trailer reads `+N more path(s) not shown within 500 B`. N counts every unshown path (the
    5 past `--limit` and any the byte cap cut), and the drain safety this test pins is
    unchanged: what was not shown stays in the spool."""
    gmd_curator.write_spool(root_task3_7_remedy_r1, [str(root_task3_7_remedy_r1.parent / f"PLAN-{i}.md") for i in range(15)])
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain"])
    assert r.exit_code == 0, r.output
    m = re.search(r"\+(\d+) more", r.output)
    assert m and int(m.group(1)) >= 5, r.output
    shown = [i for i in range(15) if f"PLAN-{i}.md" in r.output]
    assert len(shown) + int(m.group(1)) == 15, (shown, r.output)
    assert gmd_curator.read_spool(root_task3_7_remedy_r1)["entries"], "the hook emptied what it only counted"


def test_cli_drain_removes_exactly_the_files_it_printed(root_task3_7_remedy_r1):
    names = [gmd_curator.write_spool(root_task3_7_remedy_r1, [str(root_task3_7_remedy_r1.parent / f"PLAN-{i}{j}.md")
                                            for j in "ab"]) for i in range(3)]
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain", "--limit", "4"])
    assert r.exit_code == 0, r.output
    left = gmd_curator.read_spool(root_task3_7_remedy_r1)
    assert left["token"] == names[2:], left["token"]
    for i in range(2):
        assert f"PLAN-{i}a.md" in r.output and f"PLAN-{i}b.md" in r.output


# ---- R-B2 ---------------------------------------------------------------------------------


def _marker(root, name):
    (root / "partition").write_text(name + "\n")


def test_project_partition_reads_the_partition_marker(root_task3_7_remedy_r1, monkeypatch):
    _marker(root_task3_7_remedy_r1, "px")
    monkeypatch.chdir(root_task3_7_remedy_r1.parent)
    assert verbs.project_partition(root_task3_7_remedy_r1) == "px"
    assert cli_mod._resolve_partition() == "px"


def test_env_beats_the_marker_in_both(root_task3_7_remedy_r1, monkeypatch):
    _marker(root_task3_7_remedy_r1, "px")
    monkeypatch.chdir(root_task3_7_remedy_r1.parent)
    monkeypatch.setenv("RMX_PARTITION", "pe")
    assert verbs.project_partition(root_task3_7_remedy_r1) == "pe"
    assert cli_mod._resolve_partition() == "pe"


def test_no_override_is_the_store_name_in_both(root_task3_7_remedy_r1, monkeypatch):
    monkeypatch.chdir(root_task3_7_remedy_r1.parent)
    assert verbs.project_partition(root_task3_7_remedy_r1) == cli_mod._resolve_partition() == "proj"


def _callees(mod_path: Path, fn_name: str) -> set:
    tree = ast.parse(mod_path.read_text())
    fn = next(f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and f.name == fn_name)
    out = set()
    for c in ast.walk(fn):
        if isinstance(c, ast.Call):
            f = c.func
            out.add(f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None))
    return out


@pytest.mark.repo_guard("code")
def test_one_resolver_is_shared_by_the_cli_and_the_verbs():
    """R-B2: ONE function decides flag → env → marker → store name; both entry points
    call it (the defect was two orders that disagreed on the marker)."""
    defined = set()
    for p in _SRC.rglob("*.py"):
        defined |= {f.name for f in ast.parse(p.read_text()).body
                    if isinstance(f, ast.FunctionDef)}
    common = (_callees(_SRC / "cli" / "__init__.py", "_resolve_partition")
              & _callees(_SRC / "verbs.py", "project_partition")) & defined
    common -= {"store_name", "default_partition_name", "_root"}
    assert common, "cli._resolve_partition and verbs.project_partition share no resolver"


def test_rmx_focus_takes_a_partition():
    assert "partition" in inspect.signature(verbs.focus).parameters
    assert "partition" in verbs.VERBS["rmx_focus"].schema["properties"]


def test_cli_focus_composite_forwards_the_cli_partition(root_task3_7_remedy_r1, monkeypatch):
    seen: list = []
    monkeypatch.setattr(verbs, "focus", lambda r, **kw: seen.append(kw) or {
        "composite": "CANARY", "session": "S1", "session_source": "explicit"})
    r = CliRunner().invoke(cli_mod.main, ["-p", "px", "focus", "composite", "--session", "S1"])
    assert r.exit_code == 0, r.output
    assert seen and seen[-1].get("partition") == "px", seen


def test_focus_composite_reads_the_partition_it_is_given(root_task3_7_remedy_r1, monkeypatch):
    from refmatrix import stm as stm_mod
    graph_store(root_task3_7_remedy_r1, partition="px")
    s = stm_mod.Stm(root_task3_7_remedy_r1, "sA")
    for _ in range(4):
        s.record("input", "AlphaParser alpha_lexer AlphaToken working")
    real = verbs.snapshot_read
    parts: list = []

    def spy(r, fn, *, partition):
        parts.append(partition)
        return real(r, fn, partition=partition)
    monkeypatch.setattr(verbs, "snapshot_read", spy)
    verbs.focus(root_task3_7_remedy_r1, action="composite", session="sA", partition="px")
    assert parts and set(parts) == {"px"}, parts


# ---- R-S1 (op level): the write ops resolve NAMES under the writer --------------------------


def _daemon_with(root):
    s = Store(root)
    s.init()
    d = dm.Daemon(root)
    d.store = s
    d._log = lambda msg: None
    d._request_snapshot = lambda: None
    return d, s


def test_the_link_and_unlink_ops_take_names(root_task3_7_remedy_r1):
    graph_store(root_task3_7_remedy_r1)
    d, s = _daemon_with(root_task3_7_remedy_r1)
    p = discovery.store_name(root_task3_7_remedy_r1)
    try:
        out = dm.OPS["link"](d, {"linkage": "defines", "concept": "beta", "entity": "d0.md",
                                  "partition": p})
        assert out["created"] is True, out
        out2 = dm.OPS["unlink"](d, {"linkage": "defines", "concept": "beta",
                                     "entity": "d0.md", "partition": p})
        assert out2["unlinked"] is True, out2
    finally:
        s.close()


def test_the_link_canon_op_takes_a_name(root_task3_7_remedy_r1):
    graph_store(root_task3_7_remedy_r1)
    d, s = _daemon_with(root_task3_7_remedy_r1)
    try:
        out = dm.OPS["link_canon"](d, {"concept": "alpha", "canon_partition": "canon",
                                        "canon_concept_name": "Alpha",
                                        "partition": discovery.store_name(root_task3_7_remedy_r1)})
        assert isinstance(out["canon_id"], int), out
    finally:
        s.close()


def test_the_verbs_send_names_not_snapshot_ids(root_task3_7_remedy_r1, monkeypatch):
    """No snapshot exists: a verb that resolves ids on the snapshot cannot even start."""
    fd = FakeDaemon({"link": {"ok": True, "result": {"created": True}},
                     "unlink": {"ok": True, "result": {"unlinked": True}},
                     "link_canon": {"ok": True, "result": {"canon_id": 9}}}).install(monkeypatch)
    verbs.matrix(root_task3_7_remedy_r1, action="link", concept="beta", entity="d0.md")
    verbs.matrix(root_task3_7_remedy_r1, action="unlink", concept="beta", entity="d0.md")
    verbs.canon(root_task3_7_remedy_r1, action="link", concept="alpha")
    for op in ("link", "unlink"):
        a = fd.last(op)[1]
        assert a["concept"] == "beta" and a["entity"] == "d0.md", (op, a)
    assert fd.last("link_canon")[1]["concept"] == "alpha"


# ---- R-S2: unknown partition reads EMPTY (kills M11 / M18) ----------------------------------


def _partition_one_is_proj(root):
    s = Store(root, read_only=True)
    try:
        row = s._connect().execute("SELECT id FROM partitions WHERE name=?",
                                   ("proj",)).fetchone()
    finally:
        s.close()
    assert row is not None and row[0] == 1, ("precondition: proj is partition 1", row)


def test_snapshot_read_of_an_unknown_partition_is_empty(root_task3_7_remedy_r1):
    graph_store(root_task3_7_remedy_r1)
    _partition_one_is_proj(root_task3_7_remedy_r1)

    def fn(s):
        n = s._connect().execute("SELECT count(*) FROM entities WHERE partition_id=?",
                                 (s._partition_id,)).fetchone()[0]
        return {"n": n, "alpha": s.get_entity("concept", "alpha") is not None}
    out = verbs.snapshot_read(root_task3_7_remedy_r1, fn, partition="no-such-partition")
    assert out["n"] == 0 and out["alpha"] is False, (
        "an unknown partition answered from partition 1", out)


def test_read_only_with_partition_of_an_unknown_partition_is_empty(root_task3_7_remedy_r1):
    graph_store(root_task3_7_remedy_r1)
    _partition_one_is_proj(root_task3_7_remedy_r1)
    s = Store(root_task3_7_remedy_r1, read_only=True)
    try:
        with s.with_partition("no-such-partition"):
            assert s.get_entity("concept", "alpha") is None, (
                "read-only with_partition answered from partition 1")
            assert s._partition_id != 1
    finally:
        s.close()


# ---- R-M2: raw-path legacy lines are legacy entries ------------------------------------------


def test_a_raw_path_legacy_queue_line_is_a_legacy_entry(root_task3_7_remedy_r1):
    (root_task3_7_remedy_r1 / "curator.queue").write_text("docs/plan/a.md\n/abs/ADR-1.md\n")
    out = verbs.curator(root_task3_7_remedy_r1, action="status")
    got = [(e["path"], e["reason"]) for e in out["entries"]]
    assert got == [("docs/plan/a.md", "legacy"), ("/abs/ADR-1.md", "legacy")], out
    assert not out["warnings"], out["warnings"]


# ---- R-H1: one embed client per process -------------------------------------------------------


def test_no_daemon_graph_calls_share_one_embed_client(root_task3_7_remedy_r1, monkeypatch):
    import atexit

    from refmatrix import recall as recall_mod
    from refmatrix import subproc
    graph_store(root_task3_7_remedy_r1)
    monkeypatch.setenv("RMX_RERANK", "0")
    monkeypatch.setattr(subproc, "subproc_embed_enabled", lambda: True)
    # Off the machine's live hub socket: a cached non-shared client may be re-probed
    # against the hub (remedy r3 S-1), and this test's fake is not a worker.
    monkeypatch.setenv("RMX_SHARED_MODELS", "0")
    # All process-wide globals (ch-bsd r2 #m-2/#m-3): a leaked ATEXIT flag made the
    # registration count below 0 whatever the code did.
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT", None)
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT_REBUILDS", 0)
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT_ATEXIT", False)
    clients: list = []

    class _Client:
        def close(self, *a, **k):
            pass
    monkeypatch.setattr(recall_mod, "new_model_client",
                        lambda *a, **k: clients.append(_Client()) or clients[-1])
    monkeypatch.setattr(recall_mod, "remote_embedder", lambda client, *a, **k: HashEmbedder())
    # Counts EVERY callable `refmatrix.recall` registers (ch-bsd r2 #m-3: the spy counted
    # only functions named `close`, and the closer is `_close_process_embed_client`, so
    # the count was always 0). Recorded, not really registered.
    closes: list = []
    real_register = atexit.register
    monkeypatch.setattr(atexit, "register",
                        lambda fn, *a, **k: (closes.append(fn) or fn)
                        if getattr(fn, "__module__", "") == recall_mod.__name__
                        else real_register(fn, *a, **k))
    for _ in range(3):
        verbs.graph(root_task3_7_remedy_r1, action="dense", query="document number 3", k=3)
    for _ in range(2):
        verbs.graph(root_task3_7_remedy_r1, action="recall", query="document number 3", k=3)
    assert len(clients) <= 1, f"{len(clients)} embed clients for 5 calls in one process"
    assert closes == [recall_mod._close_process_embed_client], (
        f"{len(closes)} atexit closer(s) registered for one process: {closes}")


# ---- R-RM1 / R-RM2: no store read outside _store_lock -----------------------------------------


class _Unlocked:
    def __getattr__(self, n):
        raise AssertionError(f"store.{n} read OUTSIDE _store_lock")


class _SwapInLock:
    """Delegates to the daemon's real lock; on enter, swaps the real store in."""

    def __init__(self, d, real_lock, store):
        self.d, self.lock, self.store = d, real_lock, store

    def __enter__(self):
        self.lock.__enter__()
        self.d.store = self.store
        return self

    def __exit__(self, *exc):
        return self.lock.__exit__(*exc)

    def acquire(self, *a, **k):
        got = self.lock.acquire(*a, **k)
        if got:
            self.d.store = self.store
        return got

    def release(self):
        return self.lock.release()

    def __getattr__(self, n):
        return getattr(self.lock, n)


def _sentinel_daemon(root, monkeypatch):
    graph_store(root)
    make_snapshot(root)
    monkeypatch.setattr("refmatrix.recall.shared_embedder", lambda r, *a, **k: HashEmbedder())
    s = Store(root)
    s.init()
    d = dm.Daemon(root)
    d._log = lambda msg: None
    d._embedder_inst = HashEmbedder()
    d._store_lock = _SwapInLock(d, d._store_lock, s)
    d.store = _Unlocked()
    return d, s


def test_ann_search_resolves_the_store_inside_the_lock(root_task3_7_remedy_r1, monkeypatch):
    d, s = _sentinel_daemon(root_task3_7_remedy_r1, monkeypatch)
    try:
        out = dm.OPS["ann_search"](d, {"query": "document number 3", "k": 3, "rerank": False,
                                        "partition": discovery.store_name(root_task3_7_remedy_r1)})
    finally:
        s.close()
    assert out["hits"] and out["hits"][0]["id"] == 6, out


def test_graph_recall_takes_the_partition_from_d_partition(root_task3_7_remedy_r1, monkeypatch):
    d, s = _sentinel_daemon(root_task3_7_remedy_r1, monkeypatch)
    d.partition = discovery.store_name(root_task3_7_remedy_r1)
    try:
        out = dm.OPS["graph_recall"](d, {"query": "document number 3", "k": 3})
    finally:
        s.close()
    assert [h["id"] for h in out["hits"]][:1] == [6], out


# ---- R-RM5 / R-RM6 ----------------------------------------------------------------------------


def test_forget_preview_carries_the_600s_budget(root_task3_7_remedy_r1, monkeypatch):
    fd = FakeDaemon({"forget": {"ok": True, "result": {"forgotten": 0, "names": ["a"],
                                                       "dry_run": True}}}).install(monkeypatch)
    verbs.curate(root_task3_7_remedy_r1, action="forget", names=["a"])
    _op, args, timeout, _r = fd.last("forget")
    assert args["dry_run"] is True and timeout == 600.0, (args, timeout)


def test_a_taxonomy_write_that_cannot_write_names_the_file(tmp_path, root_task3_7_remedy_r1, monkeypatch):
    home = tmp_path / "rmxhome"
    home.mkdir()
    monkeypatch.setenv("RMX_HOME", str(home))
    verbs.taxonomy(root_task3_7_remedy_r1, action="add", category="c", tag="t1")
    home.chmod(0o500)
    try:
        with pytest.raises(verbs.VerbError) as ei:
            verbs.taxonomy(root_task3_7_remedy_r1, action="add", category="c", tag="t2")
        assert "taxonomy.json" in str(ei.value), str(ei.value)
    finally:
        home.chmod(0o700)


# ---- R-L ------------------------------------------------------------------------------------


def _session_cards(root):
    init_store(root)
    s = Store(root)
    try:
        with s.with_partition("sessions-proj"):
            for i in (1, 2):
                sid = f"0000000{i}-aaaa-bbbb-cccc-dddddddddddd"
                s.add_memory(name=f"session-{sid[:8]}", content=f"# S{i} {{#root}}\nx",
                             mtype="session", metadata={"session_id": sid,
                                                        "ended": f"2026-10-0{i}"})
    finally:
        s.close()


def test_session_show_refuses_an_ambiguous_prefix(root_task3_7_remedy_r1):
    _session_cards(root_task3_7_remedy_r1)
    with pytest.raises(verbs.VerbArgsError):
        verbs.session(root_task3_7_remedy_r1, action="show", session_id="0000000")
    r = CliRunner().invoke(cli_mod.main, ["session", "show", "0000000"])
    assert r.exit_code != 0 and "matches 2" in r.output, r.output


@pytest.mark.parametrize("argv", [["neighbors", "alpha", "--via-replica"],
                                  ["describe", "d0.md", "--via-replica", "--no-vectors"]])
def test_an_ignored_via_replica_warns_that_it_is_deprecated(root_task3_7_remedy_r1, argv):
    graph_store(root_task3_7_remedy_r1)
    r = CliRunner().invoke(cli_mod.main, argv)
    assert r.exit_code == 0, r.output
    assert "deprecated" in (r.output + (r.stderr or "")).lower(), r.output


# ---- R-OBJC -------------------------------------------------------------------------------------

_FORK_ENV = {"OBJC_DISABLE_INITIALIZE_FORK_SAFETY": "YES", "TOKENIZERS_PARALLELISM": "false"}


def test_every_generated_rmx_hook_exports_the_fork_safety_env(tmp_path):
    cmds = [c for c in _hook_commands(tmp_path) if "rmx " in c]
    assert cmds
    for c in cmds:
        for k, v in _FORK_ENV.items():
            assert f"{k}={v}" in c, (k, c[:160])


@pytest.mark.skipif(sys.platform != "darwin", reason="the re-exec is macOS-only")
def test_a_hook_run_rmx_does_not_re_exec():
    exports = dict(re.findall(r"export ([A-Z_]+)=([^;\s]+)", hooks_mod.HOOK_ENV))
    env = {k: v for k, v in os.environ.items() if k not in _FORK_ENV}
    env.update(exports)
    probe = ("import os, sys\n"
             "os.execv = lambda *a: (print('RE-EXEC'), sys.exit(3))\n"
             "from refmatrix import cli\n"
             "cli._reexec_for_fork_safety()\n"
             "print('NO-REEXEC')\n")
    r = subprocess.run([sys.executable, "-c", probe], env=env, capture_output=True, text=True,
                       timeout=120)
    assert "NO-REEXEC" in r.stdout and "RE-EXEC" not in r.stdout.replace("NO-REEXEC", ""), (
        r.stdout, r.stderr[-800:])


# ---- folded from test_task3_7_remedy_r2.py: Task 3.7 remedy round 2 — RED (spec #remedy-r2; ch-bsd 

_SRC_task3_7_remedy_r2 = Path(recall_mod.__file__).resolve().parent.parent

_STUB_WORKER = textwrap.dedent("""
    import os, sys
    _OUT = os.fdopen(os.dup(1), "wb"); os.dup2(2, 1); sys.stdout = sys.stderr
    _IN = os.fdopen(os.dup(0), "rb")
    from refmatrix.subproc import recv_frame, send_frame
    tag = sys.argv[1]
    while True:
        try:
            req, blob = recv_frame(_IN)
        except EOFError:
            sys.exit(0)
        op = req.get("op")
        if op == "info":
            send_frame(_OUT, {"ok": True, "model": "stub/" + tag, "dim": 4,
                              "pid": os.getpid()})
        elif op == "embed":
            n = len(req.get("texts") or [])
            send_frame(_OUT, {"ok": True, "n": n, "dim": 4,
                              "model": "stub/" + tag}, b"\\x00\\x00\\x80\\x3f" * 4 * n)
        else:
            send_frame(_OUT, {"ok": False, "error": "stub: unknown op " + str(op)})
""")

_HUB = textwrap.dedent("""
    import signal, sys
    from refmatrix.modelsrv import ModelServer
    from refmatrix.subproc import WorkerClient
    stub = sys.argv[1]
    srv = ModelServer()
    def worker(role):
        with srv._lock:
            w = srv._clients.get(role)
            if w is None:
                w = WorkerClient(role, argv=[sys.executable, stub, "hub"], timeout=15.0)
                srv._clients[role] = w
            return w
    srv._worker = worker
    assert srv.start()
    print("ready", flush=True)
    signal.pause()
""")


@pytest.fixture
def rig(monkeypatch):
    """A short socket dir, the stub scripts, the counting in-process model, the stub
    private worker, and a clean process-wide embed client (restored afterwards)."""
    base = Path(rmx_sandbox.short_root("r37r2-"))
    sock = base / "models.sock"
    stub = base / "stub_worker.py"
    stub.write_text(_STUB_WORKER)
    hub_py = base / "hub.py"
    hub_py.write_text(_HUB)
    monkeypatch.setenv("RMX_MODEL_SOCK", str(sock))
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_EMBED_SUBPROC", "1")
    # ALL process-wide globals (ch-bsd r2 #m-2: only `_EMBED_CLIENT` was reset, so
    # REBUILDS / ATEXIT leaked from test to test and order decided the outcome). The
    # ISSUED global went with its conjunct in remedy r3.
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT", None)
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT_REBUILDS", 0)
    monkeypatch.setattr(recall_mod, "_EMBED_CLIENT_ATEXIT", False)
    # atexit recorder: every callable `refmatrix.recall` registers is recorded and NOT
    # really registered (a reset ATEXIT flag would otherwise pile real closers onto the
    # interpreter's exit list, one per test); anything else passes through.
    import atexit
    registered: list = []
    real_register = atexit.register

    def _register(fn, *a, **k):
        if getattr(fn, "__module__", "") == recall_mod.__name__:
            registered.append(fn)
            return fn
        return real_register(fn, *a, **k)
    monkeypatch.setattr(atexit, "register", _register)

    loads: list = []

    class _CountingInProcessModel:
        """Stands in for the in-process model load (the ~610 MB RSS the audit counts)."""

        def __init__(self):
            loads.append(1)
            self.dim = 4
            self.model_name = "in-process"

        def embed_texts(self, texts):
            return np.ones((len(texts), 4), dtype="float32")

    monkeypatch.setattr(embedder_mod, "Embedder", _CountingInProcessModel)

    privates: list = []
    real_worker = subproc.WorkerClient

    class _StubPrivateWorker(real_worker):
        """A real `WorkerClient`; only the spawned model process is the stub."""

        def __init__(self, role, **kw):
            kw.setdefault("argv", [sys.executable, str(stub), "private"])
            kw.setdefault("timeout", 15.0)
            super().__init__(role, **kw)
            privates.append(self)

    monkeypatch.setattr(subproc, "WorkerClient", _StubPrivateWorker)

    hubs: list = []

    def start_hub():
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join([str(_SRC_task3_7_remedy_r2), env.get("PYTHONPATH", "")])
        p = subprocess.Popen([sys.executable, str(hub_py), str(stub)], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        hubs.append(p)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if modelsrv.shared_available():
                return p
            if p.poll() is not None:
                raise AssertionError(f"stub hub exited rc={p.returncode} before listening")
            time.sleep(0.05)
        raise AssertionError("stub hub never listened")

    def kill_hub(p):
        p.send_signal(signal.SIGKILL)
        p.wait(timeout=10)
        assert not modelsrv.shared_available(), "hub still answers after SIGKILL"

    yield {"loads": loads, "privates": privates, "start_hub": start_hub,
           "kill_hub": kill_hub, "root": base, "registered": registered, "stub": stub,
           "hub_py": hub_py}

    cached = recall_mod._EMBED_CLIENT
    for c in [cached, *privates]:
        try:
            if c is not None:
                c.close()
        except Exception as exc:  # noqa: BLE001 — teardown; named, never masks the test
            print(f"teardown close failed: {exc!r}")
    for p in hubs:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=10)
    shutil.rmtree(base, ignore_errors=True)


def _one_call(root, logs):
    """One daemonless dense/recall call as the verb makes it: get the embedder, embed the
    query (`verbs._graph_dense` / `prepare_graph_recall_embedder`)."""
    try:
        e = recall_mod.shared_embedder(root, log=logs.append)
        e.embed_texts(["document number 3"])
        return {"ok": True, "model": e.model_name, "client": recall_mod._EMBED_CLIENT}
    except Exception as exc:  # noqa: BLE001 — the outcome IS the observation
        return {"ok": False, "error": repr(exc)[:120], "client": recall_mod._EMBED_CLIENT}


def test_a_hub_crash_does_not_pin_the_process_to_its_dead_shared_client(rig):
    root, logs = rig["root"], []
    hub = rig["start_hub"]()
    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "stub/hub", first
    dead = recall_mod._EMBED_CLIENT
    assert isinstance(dead, modelsrv.SharedWorkerClient), type(dead)

    rig["kill_hub"](hub)
    after = [_one_call(root, logs) for _ in range(3)]
    shown = [{k: (v if k != "client" else type(v).__name__ + ("(dead)" if v is dead else ""))
              for k, v in o.items()} for o in after]

    # The call that meets the dead socket may fail or degrade; the ones after it must not
    # go back to that client object.
    assert all(o["client"] is not dead for o in after[1:]), (
        f"the process kept the dead hub-shared client after it failed: {shown}")
    assert all(o["ok"] and o["model"] == "stub/private" for o in after[1:]), (
        f"no fresh worker was adopted after the hub died: {shown}")
    assert after[1]["client"] is after[2]["client"], (
        f"recovered calls built more than one client (R13): {shown}")
    assert len(rig["loads"]) <= 1, (
        f"in-process model loaded {len(rig['loads'])}x across 3 calls: {shown}")


def test_a_disconnected_cached_shared_client_is_rebuilt_before_it_serves(rig):
    """Remedy r3 (ch-bsd r2 #m-2) replaces r2's
    `test_a_cached_client_that_fails_in_shared_embedder_is_dropped_not_retried`.

    That test seeded `_EMBED_CLIENT` with a never-connected `SharedWorkerClient` and
    expected the first call to load the IN-PROCESS model, because `_EMBED_CLIENT_ISSUED`
    shielded a cached client that had not been handed out. No production sequence reaches
    that state: `new_model_client` returns a shared client only after its `info()` probe
    connected it, and `_process_embed_client` marks every client it caches as issued in
    the same critical section. The conjunct guards a test shape (mutation M4 died only
    here). The decision (r3): drop the conjunct. A cached hub-shared client that holds no
    socket is dead, whatever its history; it is rebuilt BEFORE it serves, so the first
    call already embeds through a fresh private worker and the in-process model never
    loads."""
    root, logs = rig["root"], []
    seeded = modelsrv.SharedWorkerClient("embed", timeout=2)
    recall_mod._EMBED_CLIENT = seeded   # monkeypatch restores the module global

    calls = [_one_call(root, logs) for _ in range(3)]
    shown = [{k: (v if k != "client" else type(v).__name__ + ("(dead)" if v is seeded
                                                             else ""))
              for k, v in o.items()} for o in calls]

    assert all(o["client"] is not seeded for o in calls), (
        f"a cached hub-shared client with no socket served a call: {shown}")
    assert all(o["ok"] and o["model"] == "stub/private" for o in calls), shown
    assert calls[0]["client"] is calls[1]["client"] is calls[2]["client"], shown
    assert rig["loads"] == [], (
        f"in-process model loaded {len(rig['loads'])}x across 3 calls: {shown}")


# ---- folded from test_task3_7_remedy_r2_meh.py: Task 3.7 remedy round 2 — RED for the three MEH findings (spec #remedy-r2-meh-red; ch-bsd 

_TEMPLATE = _REPO / "src" / "refmatrix" / "templates" / "agents" / "gmd-curator.md"


@pytest.fixture
def root_task3_7_remedy_r2_meh(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37m-")
    monkeypatch.setattr(cli_mod, "_root", lambda: r)
    yield r
    rm(base)


# ---- R2-M1: an oversized head file is a COUNTED keep ---------------------------------------


def test_drain_behind_an_oversized_head_file_reports_what_it_kept_on_stderr(root_task3_7_remedy_r2_meh):
    head = gmd_curator.write_spool(root_task3_7_remedy_r2_meh, [str(root_task3_7_remedy_r2_meh.parent / f"BIG-{i}.md") for i in range(15)])
    newer = [gmd_curator.write_spool(root_task3_7_remedy_r2_meh, [str(root_task3_7_remedy_r2_meh.parent / f"N{i}{j}.md") for j in "ab"])
             for i in range(3)]
    before = sorted(p.name for p in gmd_curator.curator_spool_dir(root_task3_7_remedy_r2_meh).glob("*.jsonl"))
    r = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain"])
    assert r.exit_code == 0, r.output
    after = sorted(p.name for p in gmd_curator.curator_spool_dir(root_task3_7_remedy_r2_meh).glob("*.jsonl"))
    assert after == before == sorted([head, *newer]), "data safety (R-B1) regressed"
    # Task 25.1 R0b (2026-11-13 contract update): the line is fitted to
    # budget("curator_status") (500 B), so the trailer reads `+N more path(s) not shown within
    # 500 B` with N >= the 5 past `--limit`; the keep notice below still names `--limit`.
    m = re.search(r"\+(\d+) more", r.stdout)
    assert "curator-queue: 15" in r.stdout and m and int(m.group(1)) >= 5, r.stdout
    assert "kept" not in r.stdout, f"the keep notice belongs on stderr: {r.stdout!r}"
    err = r.stderr or ""
    assert re.search(r"\bkept 1 spool file", err) and "--limit" in err, (
        "status --drain kept the oversized head spool file without saying so "
        f"(uncounted skip); stderr={err!r}")
    # Control: once --limit (and, since 25.1 R0b, `--max-bytes`) covers the head file,
    # everything shown is drained and the keep notice is silent.
    r2 = CliRunner().invoke(cli_mod.main, ["curator", "status", "--drain", "--limit", "100",
                                           "--max-bytes", "100000"])
    assert r2.exit_code == 0, r2.output
    assert "kept" not in (r2.stderr or ""), r2.stderr


# ---- R2-M2: the template tells the truth about the hooks -----------------------------------


def _curator_hook_segments(tmp_path) -> list:
    block = hooks_mod._claude_hook_block(tmp_path / ".refmatrix")
    cmds = [h["command"] for evs in block["hooks"].values() for e in evs
            for h in e.get("hooks", []) if "command" in h]
    return [seg.strip() for c in cmds for seg in c.split(";") if "curator status" in seg]


_HOOK_DRAIN_CLAIM = re.compile(r"\bhooks?\b.*\bdrain|\bdrain\w*\b.*\bhooks?\b", re.I)


def test_the_shipped_curator_template_does_not_say_a_hook_drains_the_spool(tmp_path):
    segs = _curator_hook_segments(tmp_path)
    assert segs, "no generated hook runs `rmx curator status`"
    if any("--drain" in s for s in segs):
        pytest.fail(f"a generated hook drains again — R-B1 regressed: {segs}")
    claims = [f"{i}: {ln.strip()}" for i, ln in enumerate(_TEMPLATE.read_text().splitlines(), 1)
              if _HOOK_DRAIN_CLAIM.search(ln)]
    assert not claims, ("the generated hooks run `curator status` without --drain, but the "
                        "shipped template says a hook drains:\n" + "\n".join(claims))


# ---- R2-M3: only a path-shaped non-JSON line is a legacy entry ------------------------------


def test_a_non_path_legacy_line_is_counted_bad_not_an_entry(root_task3_7_remedy_r2_meh):
    (root_task3_7_remedy_r2_meh / "curator.queue").write_text(
        "docs/plan/a.md\nnot a path at all\nTraceback (most recent call last):\n/abs/ADR-1.md\n")
    out = verbs.curator(root_task3_7_remedy_r2_meh, action="status")
    got = [(e["path"], e["reason"]) for e in out["entries"]]
    assert got == [("docs/plan/a.md", "legacy"), ("/abs/ADR-1.md", "legacy")], (
        "a non-path line became a file-change entry", got)
    assert any(w.startswith("2 unparseable line(s)") for w in out["warnings"]), out["warnings"]


def test_a_non_path_raw_line_in_a_watcher_spool_file_is_counted_bad(root_task3_7_remedy_r2_meh):
    name = gmd_curator.write_spool(root_task3_7_remedy_r2_meh, [str(root_task3_7_remedy_r2_meh.parent / "GOOD.md")])
    with open(gmd_curator.curator_spool_dir(root_task3_7_remedy_r2_meh) / name, "a") as fh:
        fh.write("not a path at all\n")
    out = verbs.curator(root_task3_7_remedy_r2_meh, action="status")
    assert [e["path"] for e in out["entries"]] == [str(root_task3_7_remedy_r2_meh.parent / "GOOD.md")], out["entries"]
    assert any(w.startswith("1 unparseable line(s)") and name in w
               for w in out["warnings"]), out["warnings"]


# ---- folded from test_task3_7_remedy_r3.py: Task 3.7 remedy round 3 — RED (spec #remedy-r3-red; ch-bsd 

def _shown(calls, mark=None):
    return [{k: (v if k != "client" else type(v).__name__ + ("(mark)" if v is mark else ""))
             for k, v in o.items()} for o in calls]


# ---- S-1: re-adopt the hub after a private fallback ----------------------------------------


def test_a_private_fallback_returns_to_the_hub_once_it_answers_again(rig, monkeypatch):
    # The daemon's re-probe backoff knob (task 12.1), at 0: probe on every call, so the
    # bound below is a count of calls, not of wall-clock seconds.
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "0")
    root, logs = rig["root"], []
    hub = rig["start_hub"]()
    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "stub/hub", first

    rig["kill_hub"](hub)
    down = [_one_call(root, logs) for _ in range(3)]
    # Precondition (r2's contract, green at HEAD): the process fell back to ONE private
    # worker while the hub was down.
    assert down[-1]["ok"] and down[-1]["model"] == "stub/private", _shown(down)
    private = down[-1]["client"]
    assert isinstance(private, rig["privates"][0].__class__), type(private)
    proc = private._proc
    assert proc is not None and proc.poll() is None, "the private worker is not running"

    rig["start_hub"]()
    back: list = []
    for _ in range(3):                      # the bound: three calls after the hub returns
        back.append(_one_call(root, logs))
        if back[-1]["ok"] and back[-1]["model"] == "stub/hub":
            break
    back.append(_one_call(root, logs))      # and it STAYS on the hub
    shown = _shown(back, private)

    assert back[-2]["ok"] and back[-2]["model"] == "stub/hub", (
        f"the process never returned to the hub-shared worker within 3 calls of the hub "
        f"answering again (bug-024 in a daemonless process): {shown}")
    assert isinstance(back[-1]["client"], modelsrv.SharedWorkerClient), shown
    assert back[-1]["ok"] and back[-1]["model"] == "stub/hub", shown
    assert back[-1]["client"] is back[-2]["client"], (
        f"the re-adopted hub client was not reused: {shown}")
    assert proc.poll() is not None, (
        f"the private worker pid={proc.pid} is still running after the hub was "
        f"re-adopted: {shown}")
    assert private._proc is None, "the dropped private client respawned its worker"
    assert len(rig["privates"]) + len(rig["loads"]) <= 1, (
        f"{len(rig['privates'])} private worker(s) + {len(rig['loads'])} in-process "
        f"load(s) across one outage: {shown}")
    assert len(rig["registered"]) == 1, (
        f"atexit registrations from recall across hub -> private -> hub: "
        f"{rig['registered']}")


# ---- S-2: a healthy hub client is reused, not rebuilt ---------------------------------------


def test_a_healthy_hub_client_is_reused_across_calls_without_a_rebuild(rig):
    root, logs = rig["root"], []
    rig["start_hub"]()
    before = recall_mod._EMBED_CLIENT_REBUILDS
    calls = [_one_call(root, logs) for _ in range(2)]
    shown = _shown(calls)
    assert all(o["ok"] and o["model"] == "stub/hub" for o in calls), shown
    assert isinstance(calls[0]["client"], modelsrv.SharedWorkerClient), shown
    assert calls[0]["client"] is calls[1]["client"], (
        f"a healthy hub-shared client was replaced between two calls: {shown}")
    assert recall_mod._EMBED_CLIENT_REBUILDS == before, (
        f"rebuild counter moved {before} -> {recall_mod._EMBED_CLIENT_REBUILDS} with the "
        f"hub up: {shown}")
    assert not [m for m in logs if "lost its connection" in m], logs


# ---- M-3: one atexit closer across a rebuild ------------------------------------------------


def test_the_atexit_closer_is_registered_once_across_a_crash_and_rebuild(rig):
    root, logs = rig["root"], []
    hub = rig["start_hub"]()
    assert _one_call(root, logs)["ok"]
    rig["kill_hub"](hub)
    after = [_one_call(root, logs) for _ in range(3)]
    assert recall_mod._EMBED_CLIENT_REBUILDS == 1, _shown(after)   # precondition
    assert len(rig["registered"]) == 1, (
        f"recall registered {len(rig['registered'])} atexit callable(s) for one "
        f"process: {rig['registered']}")
    assert rig["registered"][0] is recall_mod._close_process_embed_client


# ---- M-1: the production path tells the operator ---------------------------------------------

_CHILD = textwrap.dedent("""
    import json, os, signal, sys, time
    import numpy as np
    from refmatrix import embedder as embedder_mod, modelsrv, recall, subproc
    mode, stub, hub_pid, root = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    real = subproc.WorkerClient
    argv = ([sys.executable, stub, "private"] if mode == "rebuild"
            else [sys.executable, "-c", "raise SystemExit(3)"])

    class Priv(real):
        def __init__(self, role, **kw):
            kw.setdefault("argv", argv)
            kw.setdefault("timeout", 15.0)
            super().__init__(role, **kw)
    subproc.WorkerClient = Priv
    loads = []

    class InProc:
        def __init__(self):
            loads.append(1)
            self.dim = 4
            self.model_name = "in-process"

        def embed_texts(self, texts):
            return np.ones((len(texts), 4), dtype="float32")
    embedder_mod.Embedder = InProc

    def one():
        # The verb's call shape (`verbs._graph_dense`): NO log argument.
        try:
            e = recall.shared_embedder(root)
            e.embed_texts(["document number 3"])
            return {"ok": True, "model": e.model_name}
        except Exception as exc:
            return {"ok": False, "error": repr(exc)[:120]}

    out = [one()]
    if mode == "rebuild":
        os.kill(hub_pid, signal.SIGKILL)
        deadline = time.monotonic() + 10
        while modelsrv.shared_available() and time.monotonic() < deadline:
            time.sleep(0.05)
        out += [one() for _ in range(3)]
    print(json.dumps({"calls": out, "rebuilds": recall._EMBED_CLIENT_REBUILDS,
                      "loads": len(loads)}))
""")


def _run_child(rig, mode, hub_pid, env_extra):
    child = rig["root"] / "child.py"
    child.write_text(_CHILD)
    env = dict(os.environ)
    env.update(env_extra)
    env["PYTHONPATH"] = os.pathsep.join([str(_SRC_task3_7_remedy_r2), env.get("PYTHONPATH", "")])
    for k in ("RMX_SHARED_REPROBE_S", "RMX_SHARED_REPROBE_MAX_S"):
        env.pop(k, None)
    p = subprocess.run([sys.executable, str(child), mode, str(rig["stub"]), str(hub_pid),
                        str(rig["root"])], env=env, capture_output=True, text=True,
                       timeout=120)
    assert p.returncode == 0, f"child rc={p.returncode}\nstderr:\n{p.stderr}"
    return json.loads(p.stdout.strip().splitlines()[-1]), p.stderr


def test_a_rebuild_on_the_production_path_reaches_stderr_with_its_count(rig):
    hub = rig["start_hub"]()
    out, err = _run_child(rig, "rebuild", hub.pid, {})
    hub.wait(timeout=10)
    calls = out["calls"]
    # Preconditions (green at HEAD): the hub served, the crash rebuilt once, a private
    # worker served after it.
    assert calls[0]["ok"] and calls[0]["model"] == "stub/hub", out
    assert out["rebuilds"] == 1 and calls[-1]["model"] == "stub/private", out
    line = re.search(r"(?im)^.*rebuil.*$", err)
    assert line, (
        f"a hub-shared client was rebuilt in a process with no log configured and the "
        f"operator saw nothing on stderr (ch-bsd r2 #m-1): stderr={err!r}")
    assert re.search(r"\b1\b", line.group(0)), (
        f"the rebuild notice does not carry the rebuild count: {line.group(0)!r}")


def test_an_in_process_fallback_on_the_production_path_reaches_stderr(rig, monkeypatch):
    # No hub at all, and a private worker that cannot start: the "loudly" in-process
    # fallback line of `shared_embedder`.
    monkeypatch.setenv("RMX_SHARED_MODELS", "0")
    out, err = _run_child(rig, "fallback", 0, {"RMX_SHARED_MODELS": "0"})
    assert out["calls"][0] == {"ok": True, "model": "in-process"}, out   # precondition
    assert out["loads"] == 1, out
    assert re.search(r"(?i)in-process", err), (
        f"the process fell back to the in-process model (the model's RSS) with no log "
        f"configured and stderr said nothing (ch-bsd r2 #m-1): stderr={err!r}")


# ---- M-4: each clause of the legacy path-shape rule ------------------------------------------


@pytest.fixture
def root_task3_7_remedy_r3(monkeypatch):
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    base, r = short_root("r37r3-")
    yield r
    rm(base)


def _legacy_task3_7_remedy_r3(root, text):
    (root / "curator.queue").write_text(text)
    out = verbs.curator(root, action="status")
    return [(e["path"], e["reason"]) for e in out["entries"]], out["warnings"]


def test_a_line_with_internal_whitespace_is_bad_even_with_a_slash_and_a_suffix(root_task3_7_remedy_r3):
    got, warnings = _legacy_task3_7_remedy_r3(root_task3_7_remedy_r3, "docs/plan/a.md\nsee src/a.py for details\n")
    assert got == [("docs/plan/a.md", "legacy")], got
    assert any(w.startswith("1 unparseable line(s)") for w in warnings), warnings


@pytest.mark.parametrize("name", ["README.md", "docs/Makefile"], ids=["suffix-only", "slash-only"])
def test_a_suffix_or_slash_only_name_is_a_legacy_path(root_task3_7_remedy_r3, name):
    got, warnings = _legacy_task3_7_remedy_r3(root_task3_7_remedy_r3, name + "\n")
    assert got == [(name, "legacy")], got
    assert not warnings, warnings


def test_a_name_with_neither_slash_nor_suffix_is_bad(root_task3_7_remedy_r3):
    got, warnings = _legacy_task3_7_remedy_r3(root_task3_7_remedy_r3, "README\n")
    assert got == [], got
    assert any(w.startswith("1 unparseable line(s)") for w in warnings), warnings


# ---- folded from test_task3_7_remedy_r4.py: Task 3.7 remedy round 4 — RED (spec #remedy-r4-red; ch-bsd 

REQUEST_PATH_CEILING_S = 2.5
COLD_PROBE_S = 6.0          # PROBE_TIMEOUT_S under test: must never be paid on a request


@pytest.fixture
def rig4(rig, monkeypatch):
    """The r2 rig plus a clean re-probe throttle: `_EMBED_REPROBE_NEXT` / `_BACKOFF` are
    process-wide dicts the r2/r3 rig never reset, so throttle state leaked between
    tests."""
    monkeypatch.setattr(recall_mod, "_EMBED_REPROBE_NEXT", {}, raising=False)
    monkeypatch.setattr(recall_mod, "_EMBED_REPROBE_BACKOFF", {}, raising=False)
    rig["sock"] = rig["root"] / "models.sock"
    yield rig


def _unspawnable_private(monkeypatch):
    """A real `WorkerClient` whose model process exits at once (rc=3): a sandbox that
    forbids the spawn, an interpreter the child cannot reach (bsd-r3-probe_173.py)."""
    made: list = []
    real = subproc.WorkerClient.__mro__[0]
    while real.__module__ != subproc.__name__:   # unwrap the rig's stub subclass
        real = real.__mro__[1]

    class _DeadOnArrival(real):
        def __init__(self, role, **kw):
            kw.setdefault("argv", [sys.executable, "-c", "raise SystemExit(3)"])
            kw.setdefault("timeout", 5.0)
            super().__init__(role, **kw)
            made.append(self)

    monkeypatch.setattr(subproc, "WorkerClient", _DeadOnArrival)
    return made


def _brief(calls):
    return [{k: (v if k != "client" else type(v).__name__) for k, v in o.items()}
            for o in calls]


# ---- B-1 (bug-173): one in-process load per process, not one per call ----------------------


@pytest.mark.timeout(90)
@pytest.mark.parametrize("shared_models", ["0", "1"])
def test_an_unspawnable_private_worker_loads_the_in_process_model_at_most_once(
        rig4, monkeypatch, shared_models):
    monkeypatch.setenv("RMX_SHARED_MODELS", shared_models)
    # Probe on every call: a re-probe never hides behind the backoff window here.
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "0")
    _unspawnable_private(monkeypatch)
    root, logs = rig4["root"], []
    assert not rig4["sock"].exists()            # no hub at all

    calls = [_one_call(root, logs) for _ in range(4)]
    shown = _brief(calls)
    # Precondition (green at HEAD): every call is served, by the in-process model.
    assert all(o["ok"] and o["model"] == "in-process" for o in calls), shown
    assert len(rig4["loads"]) <= 1, (
        f"bug-173: the in-process model loaded {len(rig4['loads'])}x across "
        f"{len(calls)} daemonless calls with RMX_SHARED_MODELS={shared_models} and a "
        f"private worker that cannot spawn (each load ~610 MB, 6-33 s): {shown}")

    if shared_models == "1":
        # And the cached fallback must not pin the process: the hub is re-adopted.
        rig4["start_hub"]()
        back: list = []
        for _ in range(3):
            back.append(_one_call(root, logs))
            if back[-1]["ok"] and back[-1]["model"] == "stub/hub":
                break
        shown = _brief(back)
        assert back[-1]["ok"] and back[-1]["model"] == "stub/hub", (
            f"the process never returned to the hub within 3 calls of it answering "
            f"after an in-process fallback: {shown}")
        assert isinstance(recall_mod._EMBED_CLIENT, modelsrv.SharedWorkerClient), shown
        assert len(rig4["loads"]) <= 1, (len(rig4["loads"]), shown)


# ---- S-1: the request-path re-probe is bounded and throttled -------------------------------


@pytest.mark.timeout(90)
def test_two_concurrent_calls_behind_a_mute_hub_finish_within_the_request_path_bound(
        rig4, monkeypatch):
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", COLD_PROBE_S)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "2")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "60")
    root, logs = rig4["root"], []

    # No hub: the build goes private without probing (no socket file).
    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "stub/private", _brief([first])
    time.sleep(2.2)                              # past the base window: a re-probe is due

    hub = _StubHub(rig4["sock"], answer=False)   # a hub mid-restart: accepts, never answers
    try:
        out: dict = {}

        def call(tag):
            t0 = time.monotonic()
            o = _one_call(root, logs)
            o["s"] = round(time.monotonic() - t0, 2)
            out[tag] = o

        ts = [threading.Thread(target=call, args=(t,)) for t in ("A", "B")]
        for t in ts:
            t.start()
        for t in ts:
            t.join(timeout=60)
        shown = {k: _brief([v])[0] for k, v in out.items()}
        assert set(out) == {"A", "B"}, f"a concurrent call never returned: {shown}"
        assert all(o["ok"] and o["model"] == "stub/private" for o in out.values()), shown
        slow = {k: o["s"] for k, o in out.items() if o["s"] > REQUEST_PATH_CEILING_S}
        assert not slow, (
            f"ch-bsd r3 #s-1: concurrent calls behind a mute hub stalled on the request-"
            f"path re-probe {slow} (bound {REQUEST_PATH_CEILING_S}s; PROBE_TIMEOUT_S="
            f"{COLD_PROBE_S}s is the cold-worker probe and must not be paid here): {shown}")

        time.sleep(0.3)
        before = hub.connections
        nxt = _one_call(root, logs)
        time.sleep(0.3)
        assert nxt["ok"] and nxt["model"] == "stub/private", _brief([nxt])
        # 29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): `took < 1.0` is replaced by the mechanism
        # it stood for. The mute hub accepts every connection and never answers, so a re-probe
        # inside the backoff window is a new connection: none may appear.
        assert hub.connections == before, (
            f"the call after a failed re-probe probed again inside the backoff window: "
            f"{hub.connections - before} new hub connection(s)")
    finally:
        hub.close()


@pytest.mark.timeout(60)
def test_a_build_that_fell_back_to_private_sets_the_reprobe_throttle(rig4, monkeypatch):
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", 0.5)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "300")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1800")
    root, logs = rig4["root"], []
    hub = _StubHub(rig4["sock"], answer=False)
    try:
        # The build probes the mute hub (new_model_client's cold probe), fails, goes private.
        first = _one_call(root, logs)
        assert first["ok"] and first["model"] == "stub/private", _brief([first])
        time.sleep(0.3)
        assert hub.connections >= 1, "precondition: the build never probed the hub"
        before = hub.connections

        second = _one_call(root, logs)
        time.sleep(0.3)
        assert second["ok"] and second["model"] == "stub/private", _brief([second])
        assert hub.connections == before, (
            f"ch-bsd r3 #s-1: the build that just probed the hub and went private left "
            f"the throttle clear, so the very next call (inside RMX_SHARED_REPROBE_S=300) "
            f"probed again: {hub.connections - before} new hub connection(s); "
            f"next_at={dict(recall_mod._EMBED_REPROBE_NEXT)}")
    finally:
        hub.close()


# ---- M-1 / M3: a captured private embedder is retired by the swap --------------------------


@pytest.mark.timeout(60)
def test_an_embedder_captured_before_the_hub_swap_is_refused_not_respawned(rig4, monkeypatch):
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "0")
    root, logs = rig4["root"], []
    captured = recall_mod.shared_embedder(root, log=logs.append)
    captured.embed_texts(["a"])
    private = recall_mod._EMBED_CLIENT
    assert isinstance(private, subproc.WorkerClient), type(private)
    assert captured.model_name == "stub/private"

    rig4["start_hub"]()
    fresh = _one_call(root, logs)
    assert fresh["ok"] and fresh["model"] == "stub/hub", _brief([fresh])

    with pytest.raises(WorkerError, match=r"retired.*not respawning"):
        captured.embed_texts(["c"])
    assert private._proc is None, (
        f"the swapped-away private client respawned a worker pid={private._proc.pid}")


# ---- M-1 / M10: a successful re-probe clears the backoff ------------------------------------


@pytest.mark.timeout(60)
def test_a_successful_reprobe_clears_the_backoff_so_the_next_stint_starts_at_base(
        rig4, monkeypatch):
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", 2.0)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "100")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1000")
    nxt: dict = {}
    back: dict = {}
    logs: list = []
    t = 1_000_000.0
    assert recall_mod.reprobe_shared_client("embed", next_at=nxt, backoff=back,
                                            log=logs.append, now=t) is None
    t = nxt["embed"]
    assert recall_mod.reprobe_shared_client("embed", next_at=nxt, backoff=back,
                                            log=logs.append, now=t) is None
    assert back["embed"] == 200, back            # precondition: the wait doubled
    t = nxt["embed"]
    hub = rig4["start_hub"]()
    client = recall_mod.reprobe_shared_client("embed", next_at=nxt, backoff=back,
                                              log=logs.append, now=t)
    try:
        assert isinstance(client, modelsrv.SharedWorkerClient), client
        assert "embed" not in back and "embed" not in nxt, (
            f"a successful re-probe left the throttle behind: backoff={back} "
            f"next_at={nxt}")
    finally:
        if client is not None:
            client.close()
    rig4["kill_hub"](hub)
    t += 500
    assert recall_mod.reprobe_shared_client("embed", next_at=nxt, backoff=back,
                                            log=logs.append, now=t) is None
    assert round(nxt["embed"] - t) == 100, (
        f"after adopt + hub loss the next private stint waits {nxt['embed'] - t:.0f}s, "
        f"not the base 100s: backoff={back}")


@pytest.fixture
def daemon4(monkeypatch):
    base = Path(rmx_sandbox.short_root("r37r4d-"))
    root = base / "p" / ".refmatrix"
    root.parent.mkdir(parents=True)
    sock = base / "models.sock"
    monkeypatch.setenv("RMX_MODEL_SOCK", str(sock))
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    d = dm.Daemon(root)
    logs: list = []
    d._log = logs.append
    yield d, sock, logs
    for w in (getattr(d, "_embed_worker", None), getattr(d, "_rerank_worker", None)):
        if isinstance(w, modelsrv.SharedWorkerClient):
            w.close()
    shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(60)
def test_the_daemon_after_adopt_and_hub_loss_reprobes_at_base(daemon4, monkeypatch):
    d, sock, logs = daemon4
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", 2.0)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "100")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1000")
    d._embed_worker = _FakePrivate()

    t = 1_000_000.0
    assert d._maybe_adopt_shared(now=t) == []            # no hub: wait 100
    t = d._reprobe_next["embed"]
    assert d._maybe_adopt_shared(now=t) == []            # still none: wait 200
    assert d._reprobe_backoff["embed"] == 200, d._reprobe_backoff
    t = d._reprobe_next["embed"]
    hub = _StubHub(sock)
    try:
        assert d._maybe_adopt_shared(now=t) == ["embed"], logs
    finally:
        hub.close()
    assert "embed" not in d._reprobe_backoff and "embed" not in d._reprobe_next, (
        f"the daemon adopted the hub but kept its throttle: "
        f"backoff={d._reprobe_backoff} next_at={d._reprobe_next}")

    # The hub goes away; the daemon is private again (whatever brought it there).
    d._embed_worker.close()
    d._embed_worker = _FakePrivate()
    t += 500
    assert d._maybe_adopt_shared(now=t) == []
    assert round(d._reprobe_next["embed"] - t) == 100, (
        f"the daemon's next private stint waits {d._reprobe_next['embed'] - t:.0f}s, not "
        f"the base 100s (a success did not clear the doubled backoff): "
        f"{d._reprobe_backoff}")


# ---- M-1 / M12: the named close-failure line of the re-probe --------------------------------


@pytest.mark.timeout(60)
def test_a_failing_close_of_the_mute_probe_client_is_named_in_the_log(daemon4, monkeypatch):
    d, sock, logs = daemon4
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", 0.5)

    def _raising_close(self, *, timeout: float = 0.0):
        raise RuntimeError("close boom r4")

    monkeypatch.setattr(modelsrv.SharedWorkerClient, "close", _raising_close)
    priv = _FakePrivate()
    d._embed_worker = priv
    hub = _StubHub(sock, answer=False)
    try:
        assert d._maybe_adopt_shared(now=time.time() + 10_000) == []
    finally:
        hub.close()
    assert d._embed_worker is priv and priv.closed is False
    named = [m for m in logs if "closing the unusable shared client failed" in m]
    assert named and "close boom r4" in named[0], (
        f"the re-probe's close of the unusable shared client raised and the log did not "
        f"name it: {logs}")


# ---- r4 GREEN mutation killer: one request-path probe in flight ---------------------------


@pytest.mark.timeout(60)
def test_two_concurrent_eligible_callers_behind_a_mute_hub_run_one_probe_not_two(
        rig4, monkeypatch):
    """`_EMBED_REPROBE_INFLIGHT` survived r4's own mutation run (r4-green-minflight.log):
    two parallel 1.0 s request probes still fit the 2.5 s ceiling above, so nothing pinned
    "one probe in flight at a time". Count it instead: one probe of the mute hub is 2 new
    connections (`shared_available`'s connect + the `SharedWorkerClient`), or 3 when the
    stub's handler drops the socket after reading the frame and the client takes its ONE
    reconnect (`SharedWorkerClient` "reconnected once"); two probes are 4-6 (the mutated
    run measured 6). The probe count itself is read from the spy below.

    Deterministic, no sleeps-as-synchronisation: a SPY on `modelsrv.shared_available`
    (delegates to the real one; not the function under test) holds caller A inside its
    probe until caller B's whole call has returned, OR until B itself enters a probe (the
    mutated build), whichever comes first. So B always meets A's in-flight probe."""
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", COLD_PROBE_S)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "300")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1800")
    root, logs = rig4["root"], []

    # No hub: the build goes private (no socket file, no probe) and the client is cached.
    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "stub/private", _brief([first])
    private = recall_mod._EMBED_CLIENT
    assert isinstance(private, subproc.WorkerClient), type(private)
    recall_mod._EMBED_REPROBE_NEXT.clear()       # a re-probe is due for BOTH callers now

    real_available = modelsrv.shared_available
    entered: list = []
    a_probing = threading.Event()
    release = threading.Event()
    entered_lock = threading.Lock()

    def _spy_available(timeout: float = 0.5) -> bool:
        with entered_lock:
            entered.append(threading.current_thread().name)
            nth = len(entered)
        if nth == 1:
            a_probing.set()
            release.wait(timeout=10)             # held until B is done or B probes too
        else:
            release.set()                        # a second probe: let both run
        return real_available(timeout=timeout)

    monkeypatch.setattr(modelsrv, "shared_available", _spy_available)
    hub = _StubHub(rig4["sock"], answer=False)   # a hub mid-restart: accepts, never answers
    try:
        out: dict = {}

        def call(tag):
            out[tag] = _one_call(root, logs)
            if tag == "B":
                release.set()

        a = threading.Thread(target=call, args=("A",), name="A")
        b = threading.Thread(target=call, args=("B",), name="B")
        a.start()
        assert a_probing.wait(timeout=10), (
            f"precondition: caller A never reached the re-probe: {logs}")
        b.start()
        b.join(timeout=20)
        a.join(timeout=20)
        shown = {k: _brief([v])[0] for k, v in out.items()}
        assert set(out) == {"A", "B"}, f"a concurrent call never returned: {shown}"
        assert all(o["ok"] and o["model"] == "stub/private" for o in out.values()), shown
        assert recall_mod._EMBED_CLIENT is private, shown

        # Let the accept loop catch up on any connection already made (bounded poll).
        deadline = time.monotonic() + 1.0
        seen = hub.connections
        while time.monotonic() < deadline:
            time.sleep(0.05)
            if hub.connections != seen:
                seen, deadline = hub.connections, time.monotonic() + 1.0
        assert entered == ["A"] and 2 <= hub.connections <= 3, (
            f"two eligible callers behind a mute hub ran {len(entered)} request-path "
            f"probe(s) {entered} and made {hub.connections} hub connection(s); one probe "
            f"in flight at a time is 1 probe, 2-3 connections (`_EMBED_REPROBE_INFLIGHT`): "
            f"{shown} {logs}")
    finally:
        hub.close()


# ---- folded from test_task3_7_remedy_r5.py: Task 3.7 remedy round 5 — RED (spec #remedy-r5; ch-bsd 

@pytest.fixture
def rig5(rig4, monkeypatch):
    """The r4 rig plus the two r4 globals it does not reset: the in-process stand-in and
    the in-flight flag (both process-wide; a test that leaves either set decides the
    next test's outcome)."""
    monkeypatch.setattr(recall_mod, "_EMBED_INPROC", None, raising=False)
    monkeypatch.setattr(recall_mod, "_EMBED_REPROBE_INFLIGHT", False, raising=False)
    yield rig4


class _SlowHub(_StubHub):
    """A hub whose worker is COLD: it accepts, reads the frame, and answers only after
    `delay` seconds (the model load of a freshly (re)started hub, 6-33 s live). The
    connect succeeds; a bounded `info` times out."""

    def __init__(self, path, *, delay: float):
        self.delay = float(delay)                # set before the accept thread starts
        super().__init__(path, answer=True)

    def _handle(self, conn):
        rw = conn.makefile("rwb")
        try:
            req, _ = recv_frame(rw)
        except (EOFError, OSError):
            return
        if self._stop.wait(self.delay):
            return
        try:
            send_frame(rw, {"ok": True, "model": "stub", "dim": 384,
                            "version": _version(), "op": req.get("op")})
        except OSError:
            return                               # the prober already gave up


def _unspawnable_private_with_pids(monkeypatch):
    """r4's `_DeadOnArrival` (argv exits at once), recording every child pid it spawns."""
    made = _unspawnable_private(monkeypatch)
    dead_on_arrival = subproc.WorkerClient
    pids: list = []

    class _DeadOnArrivalPids(dead_on_arrival):
        def _spawn(self) -> None:
            super()._spawn()
            pids.append(self._proc.pid)

    monkeypatch.setattr(subproc, "WorkerClient", _DeadOnArrivalPids)
    return made, pids


def _settle(hub, *, quiet_s: float = 0.5, limit_s: float = 3.0) -> int:
    """Let the stub's accept loop catch up: wait until `connections` stops moving."""
    deadline = time.monotonic() + limit_s
    seen = hub.connections
    quiet_until = time.monotonic() + quiet_s
    while time.monotonic() < min(deadline, quiet_until):
        time.sleep(0.05)
        if hub.connections != seen:
            seen = hub.connections
            quiet_until = time.monotonic() + quiet_s
    return seen


# ---- M-1 / F2: a probe that raises still clears the in-flight flag ---------------------------


@pytest.mark.timeout(60)
def test_a_request_path_probe_that_raises_clears_the_inflight_flag_and_the_next_call_probes(
        rig5, monkeypatch):
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")     # a re-probe is due on every call
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "0")
    root, logs = rig5["root"], []

    first = _one_call(root, logs)                       # no hub: the build goes private
    assert first["ok"] and first["model"] == "stub/private", _brief([first])
    private = recall_mod._EMBED_CLIENT
    assert isinstance(private, subproc.WorkerClient), type(private)

    real_enabled = modelsrv.shared_enabled
    raised: list = []

    def _spy_enabled() -> bool:
        # Raise ONCE, and only inside the request-path re-probe: the probe that raises
        # past its own `except` (as `_reprobe_window`'s `float()` did on a typo'd env).
        if not raised and sys._getframe(1).f_code.co_name == "reprobe_shared_client":
            raised.append(1)
            raise RuntimeError("probe boom r5")
        return real_enabled()

    monkeypatch.setattr(modelsrv, "shared_enabled", _spy_enabled)
    second = _one_call(root, logs)
    assert raised == [1], (
        f"precondition: the request-path re-probe never ran (so it never raised): "
        f"{_brief([second])} {logs}")
    assert recall_mod._EMBED_REPROBE_INFLIGHT is False, (
        "a request-path re-probe that RAISED left `_EMBED_REPROBE_INFLIGHT` set: no later "
        "call of this process will ever re-probe, and the hub is never re-adopted (the "
        "clear must sit in `finally`)")

    rig5["start_hub"]()
    third = _one_call(root, logs)
    assert third["ok"] and third["model"] == "stub/hub", (
        f"after a re-probe that raised, the next eligible call did not probe the "
        f"answering hub: {_brief([third])} inflight={recall_mod._EMBED_REPROBE_INFLIGHT}")
    assert isinstance(recall_mod._EMBED_CLIENT, modelsrv.SharedWorkerClient)


# ---- M-1 / F8: re-adoption drops (and frees) the in-process stand-in -------------------------


@pytest.mark.timeout(90)
def test_readoption_drops_and_frees_the_in_process_standin(rig5, monkeypatch):
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "0")
    _unspawnable_private(monkeypatch)
    root, logs = rig5["root"], []

    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "in-process", _brief([first])
    held = recall_mod._EMBED_INPROC
    assert held is not None and held[0] is recall_mod._EMBED_CLIENT, (
        f"precondition: no stand-in was cached for the failed private client: {held!r}")
    standin = weakref.ref(held[1])
    del held

    rig5["start_hub"]()
    back: list = []
    for _ in range(3):
        back.append(_one_call(root, logs))
        if back[-1]["ok"] and back[-1]["model"] == "stub/hub":
            break
    assert back[-1]["ok"] and back[-1]["model"] == "stub/hub", _brief(back)
    assert recall_mod._EMBED_INPROC is None, (
        f"the process re-adopted the hub but kept its in-process stand-in "
        f"({recall_mod._EMBED_INPROC!r}): ~610 MB retained for nothing; the swap must drop "
        f"`_EMBED_INPROC` (the docstring's 'dropped when the hub is re-adopted')")
    gc.collect()
    assert standin() is None, (
        "the in-process stand-in is still referenced after re-adoption: its model RSS "
        "is never returned")


# ---- M-1 / F13: the failed private worker is closed and reaped -------------------------------


@pytest.mark.timeout(60)
@pytest.mark.parametrize("shared_models", ["0", "1"])
def test_the_failed_private_worker_is_closed_and_reaped_when_the_standin_loads(
        rig5, monkeypatch, shared_models):
    monkeypatch.setenv("RMX_SHARED_MODELS", shared_models)
    _made, pids = _unspawnable_private_with_pids(monkeypatch)
    root, logs = rig5["root"], []

    first = _one_call(root, logs)
    assert first["ok"] and first["model"] == "in-process", _brief([first])
    client = recall_mod._EMBED_CLIENT
    assert client is not None and not isinstance(client, modelsrv.SharedWorkerClient), client
    assert pids, "precondition: the private worker never spawned a child"
    assert client._proc is None, (
        f"the stand-in loaded but the failed private worker still holds its process "
        f"pid={client._proc.pid} (never closed: not reaped)")
    unreaped = []
    for pid in pids:
        try:
            got, _status = os.waitpid(pid, os.WNOHANG)
        except ChildProcessError:
            continue                              # already reaped: what we want
        unreaped.append((pid, "zombie" if got == pid else "running"))
    assert not unreaped, (
        f"the failed private worker's child(ren) were not reaped when the stand-in "
        f"loaded: {unreaped}")


# ---- M-2: a malformed reprobe env falls back to the defaults ---------------------------------


@pytest.mark.timeout(60)
@pytest.mark.parametrize("var,value,shared_models", [
    ("RMX_SHARED_REPROBE_S", "300s", "1"),
    ("RMX_SHARED_REPROBE_S", "300s", "0"),
    ("RMX_SHARED_REPROBE_MAX_S", "30m", "1"),
], ids=["base-typo-shared", "base-typo-unshared", "cap-typo-shared"])
def test_a_malformed_reprobe_env_never_costs_an_in_process_load_with_a_healthy_private_worker(
        rig5, monkeypatch, caplog, var, value, shared_models):
    monkeypatch.setenv("RMX_SHARED_MODELS", shared_models)
    monkeypatch.delenv("RMX_SHARED_REPROBE_S", raising=False)
    monkeypatch.delenv("RMX_SHARED_REPROBE_MAX_S", raising=False)
    monkeypatch.setenv(var, value)
    caplog.set_level(logging.WARNING)
    root, logs = rig5["root"], []
    assert not rig5["sock"].exists()             # no hub; the private worker is healthy

    calls = [_one_call(root, logs) for _ in range(4)]
    shown = _brief(calls)
    assert all(o["ok"] for o in calls), shown
    assert len(rig5["loads"]) == 0 and all(o["model"] == "stub/private" for o in calls), (
        f"ch-bsd r5 #m-2: {var}={value!r} (an operator typo) with a HEALTHY private worker "
        f"and RMX_SHARED_MODELS={shared_models} cost {len(rig5['loads'])} in-process "
        f"load(s) across 4 calls (each ~610 MB, 6-33 s: bug-173's cost); a malformed env "
        f"must fall back to the defaults: {shown}")
    assert len(rig5["privates"]) == 1, f"one private worker per process: {shown}"

    named = [r.getMessage() for r in caplog.records
             if r.levelno >= logging.WARNING and var in r.getMessage()]
    named += [m for m in logs if var in m]
    if shared_models == "1":
        assert len(named) == 1, (
            f"a malformed {var} must be named in exactly ONE warning (not none, not one "
            f"per call): {named}")
        assert recall_mod._EMBED_REPROBE_BACKOFF.get("embed") == 300.0, (
            f"the throttle does not hold the default base 300 s after the fallback: "
            f"backoff={dict(recall_mod._EMBED_REPROBE_BACKOFF)}")
    else:
        assert len(named) <= 1, named


# ---- M-3: a cold hub worker re-arms the re-probe at base; a refused socket doubles -----------


def _stale_socket_file(path) -> None:
    """A socket file nobody listens on (a hub that crashed without unlinking): connect is
    REFUSED."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(path))
    s.close()


@pytest.mark.timeout(60)
@pytest.mark.parametrize("hub_state", ["cold", "absent", "refused"])
def test_a_cold_hub_rearms_at_base_while_an_absent_or_refused_socket_doubles(
        rig5, monkeypatch, hub_state):
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "100")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1000")
    sock, logs = rig5["sock"], []
    nxt: dict = {}
    back: dict = {}
    t = 1_000_000.0
    # The state a build that went private leaves behind (`hold_reprobe`): backoff = base.
    recall_mod.hold_reprobe("embed", next_at=nxt, backoff=back, now=t)
    assert back["embed"] == 100.0, back           # precondition
    t = nxt["embed"]                              # the re-probe is due

    hub = None
    if hub_state == "cold":
        hub = _SlowHub(sock, delay=5.0)
    elif hub_state == "refused":
        _stale_socket_file(sock)
        assert sock.exists() and not modelsrv.shared_available()
    else:
        assert not sock.exists()
    try:
        client = recall_mod.reprobe_shared_client(
            "embed", next_at=nxt, backoff=back, log=logs.append, now=t, probe_timeout=0.3)
        assert client is None, client
        if hub is not None:
            assert _settle(hub) >= 1, "precondition: the probe never connected to the hub"
    finally:
        if hub is not None:
            hub.close()
        elif sock.exists():
            sock.unlink()

    waited = round(nxt["embed"] - t)
    if hub_state == "cold":
        assert waited == 100 and back["embed"] == 100.0, (
            f"ch-bsd r5 #m-3: the hub socket CONNECTED and only the info header timed out "
            f"(its worker is warming), yet the next re-probe waits {waited}s "
            f"(backoff={back}), not the base 100s: a cold worker costs a doubled window "
            f"with a duplicate private worker beside the hub's. {logs}")
    else:
        assert waited == 200 and back["embed"] == 200.0, (
            f"no hub ({hub_state}) must still double the wait (base 100 -> 200), or a "
            f"machine with no hub probes at full rate forever: waited {waited}s "
            f"backoff={back} {logs}")


@pytest.mark.timeout(60)
def test_a_request_path_probe_of_a_cold_hub_rearms_at_base(rig5, monkeypatch):
    """The audit's process-level shape (`bsd-r5-probe_coldhub.py`): a private client is
    cached, the hub comes up with a cold worker, the request-path probe (1.0 s bound)
    connects and times out on the header. The throttle must re-arm at base."""
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "2")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "60")
    root, logs = rig5["root"], []

    first = _one_call(root, logs)                 # no hub: private, backoff = base
    assert first["ok"] and first["model"] == "stub/private", _brief([first])
    assert recall_mod._EMBED_REPROBE_BACKOFF.get("embed") == 2.0, (
        dict(recall_mod._EMBED_REPROBE_BACKOFF))

    hub = _SlowHub(rig5["sock"], delay=6.0)
    try:
        due = recall_mod._EMBED_REPROBE_NEXT["embed"]
        while time.time() <= due + 0.1:           # bounded: base is 2 s
            time.sleep(0.05)
        t0 = time.time()
        second = _one_call(root, logs)
        assert second["ok"] and second["model"] == "stub/private", _brief([second])
        assert _settle(hub) >= 1, f"precondition: the request path never probed: {logs}"
    finally:
        hub.close()
    nxt = recall_mod._EMBED_REPROBE_NEXT["embed"]
    back = recall_mod._EMBED_REPROBE_BACKOFF["embed"]
    assert back == 2.0 and nxt - t0 < 3.5, (
        f"ch-bsd r5 #m-3: a request-path probe of a hub whose worker is cold (connected, "
        f"header timed out) doubled the re-probe window: backoff={back}s, next in "
        f"{nxt - t0:.1f}s (base 2 s). {logs}")


# ---- r5 GREEN killers (spec #remedy-r5-green; requested from ch-test-engineer) --------------
#
# Two GREEN lines survived their mutations (`r5-green-mut-once.log`, `r5-green-mut-type.log`):
#   once  `first = True` in `modelsrv.env_float`: the M-2 test reads the env only ONCE per
#         process (calls 2-4 fall inside the 300 s window), so nothing counted a second read.
#   type  `cold = stage == "header"`: no test reached the header stage with an error that is
#         NOT a `TimeoutError`, so "any header-stage failure is cold" passed everything.


@pytest.fixture
def env_warned(monkeypatch):
    """A fresh `modelsrv._ENV_WARNED` (process-wide: a (name, value) another test already
    warned for would make this test's first read silent)."""
    fresh: set = set()
    monkeypatch.setattr(modelsrv, "_ENV_WARNED", fresh)
    return fresh


def _env_warnings(caplog, name: str) -> list:
    """The `env_float` WARNINGs for `name`, as the raw values they named (matched on the
    record's args, so `RMX_SHARED_REPROBE_S` never counts a `..._MAX_S` warning)."""
    return [r.args[1] for r in caplog.records
            if r.name == "refmatrix.modelsrv" and r.levelno >= logging.WARNING
            and isinstance(r.args, tuple) and len(r.args) >= 2 and r.args[0] == name]


@pytest.mark.timeout(30)
def test_a_malformed_knob_read_many_times_warns_once_per_name_and_value(
        env_warned, monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="refmatrix.modelsrv")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "300s")
    monkeypatch.delenv("RMX_SHARED_REPROBE_MAX_S", raising=False)

    windows = [recall_mod._reprobe_window() for _ in range(4)]
    direct = [modelsrv.env_float("RMX_SHARED_REPROBE_S", 300.0) for _ in range(3)]
    assert windows == [(300.0, 1800.0)] * 4 and direct == [300.0] * 3, (windows, direct)
    assert _env_warnings(caplog, "RMX_SHARED_REPROBE_S") == ["300s"], (
        f"ch-bsd r5 #m-2 GREEN: 7 reads of the SAME malformed RMX_SHARED_REPROBE_S='300s' "
        f"in one process must warn exactly ONCE (the per-call read of `_reprobe_window` "
        f"would otherwise flood the log): {_env_warnings(caplog, 'RMX_SHARED_REPROBE_S')}")

    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "5m")       # a second, distinct typo
    for _ in range(3):
        assert recall_mod._reprobe_window() == (300.0, 1800.0)
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "300s")     # the first one again
    assert recall_mod._reprobe_window() == (300.0, 1800.0)
    assert _env_warnings(caplog, "RMX_SHARED_REPROBE_S") == ["300s", "5m"], (
        f"once per (name, value): a distinct bad value warns once more, a repeat of an "
        f"already-named value never does: {_env_warnings(caplog, 'RMX_SHARED_REPROBE_S')}")
    assert ("RMX_SHARED_REPROBE_S", "300s") in env_warned
    assert ("RMX_SHARED_REPROBE_S", "5m") in env_warned


@pytest.mark.timeout(60)
def test_a_typod_cap_reread_on_every_request_path_probe_warns_once(
        rig5, env_warned, monkeypatch, caplog):
    """The process-level shape: base `0` puts a re-probe on EVERY call, so the typo'd cap
    is re-read by `_reprobe_window` each time; the private worker serves throughout."""
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "30m")
    caplog.set_level(logging.WARNING, logger="refmatrix.modelsrv")
    root, logs = rig5["root"], []
    assert not rig5["sock"].exists()             # no hub: each re-probe misses

    reads: list = []
    real_window = recall_mod._reprobe_window

    def _counting_window():
        reads.append(1)
        return real_window()

    monkeypatch.setattr(recall_mod, "_reprobe_window", _counting_window)
    calls = [_one_call(root, logs) for _ in range(4)]
    assert all(o["ok"] and o["model"] == "stub/private" for o in calls), _brief(calls)
    assert len(reads) >= 3, (
        f"precondition: the typo'd cap was read only {len(reads)}x in 4 calls (base 0 "
        f"should re-probe on every call): {logs}")
    assert _env_warnings(caplog, "RMX_SHARED_REPROBE_MAX_S") == ["30m"], (
        f"{len(reads)} reads of RMX_SHARED_REPROBE_MAX_S='30m' must warn exactly once: "
        f"{_env_warnings(caplog, 'RMX_SHARED_REPROBE_MAX_S')}")


class _FailingHeaderHub(_StubHub):
    """A hub that ACCEPTS (so `shared_available` passes and the probe reaches the header
    stage) and then fails the `info` with something that is not a timeout:
      `error`  answers `{"ok": false}` (a hub whose worker failed to start), which
               `SharedWorkerClient._call_once` raises as `WorkerError`;
      `eof`    reads the frame and closes the connection (a hub dying mid-request), which
               the client's one reconnect meets again and raises as `EOFError`.
    Neither is a cold worker; both must double like any other miss."""

    def __init__(self, path, *, mode: str):
        self.mode = mode                         # set before the accept thread starts
        super().__init__(path, answer=True)

    def _handle(self, conn):
        rw = conn.makefile("rwb")
        try:
            try:
                req, _ = recv_frame(rw)
            except (EOFError, OSError):
                return
            if self.mode == "error":
                try:
                    send_frame(rw, {"ok": False, "error": "worker failed to start (stub)",
                                    "op": req.get("op")})
                except OSError:
                    return
        finally:
            try:
                rw.close()
            finally:
                conn.close()


@pytest.mark.timeout(60)
@pytest.mark.parametrize("mode", ["error", "eof"])
def test_a_header_stage_failure_that_is_not_a_timeout_still_doubles(
        rig5, monkeypatch, mode):
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "100")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "1000")
    sock, logs = rig5["sock"], []
    nxt: dict = {}
    back: dict = {}
    t = 1_000_000.0
    recall_mod.hold_reprobe("embed", next_at=nxt, backoff=back, now=t)
    assert back["embed"] == 100.0, back           # precondition: backoff = base
    t = nxt["embed"]

    hub = _FailingHeaderHub(sock, mode=mode)
    try:
        assert modelsrv.shared_available(), "precondition: the stub hub does not accept"
        client = recall_mod.reprobe_shared_client(
            "embed", next_at=nxt, backoff=back, log=logs.append, now=t, probe_timeout=5.0)
        assert client is None, client
        assert _settle(hub) >= 2, (
            f"precondition: the probe never reached the header stage (connections="
            f"{hub.connections}; `shared_available` is one): {logs}")
    finally:
        hub.close()

    unusable = [m for m in logs if "shared worker still unusable" in m]
    assert unusable and "TimeoutError" not in unusable[-1], (
        f"precondition: the miss was not logged, or the header failed by timeout: {logs}")
    waited = round(nxt["embed"] - t)
    assert waited == 200 and back["embed"] == 200.0, (
        f"ch-bsd r5 #m-3: the hub accepted and the info header failed with a NON-timeout "
        f"error ({mode}); only a header TIMEOUT is a cold worker, so this miss must double "
        f"(base 100 -> 200), yet the next re-probe waits {waited}s (backoff={back}). {logs}")
    assert "cold" not in unusable[-1], (
        f"a non-timeout header failure was reported as a cold worker: {unusable[-1]}")


# ---- folded from test_task3_7_remedy_r6.py: Task 3.7 remedy round 6 -- RED (ch-bsd r6 -----------

SRC = Path(__file__).resolve().parents[1] / "src"


# ---- S-1: a mute hub's consecutive header-timeout misses double to the cap ------------------


@pytest.fixture
def mute_daemon(monkeypatch):
    """A real `Daemon` (never served) with a PRIVATE embed worker, its log captured, and a
    models.sock path in a SHORT root (macOS `sun_path` is ~104 bytes)."""
    base = Path(rmx_sandbox.short_root("r37r6-"))
    root = base / "p" / ".refmatrix"
    root.parent.mkdir(parents=True)
    sock = base / "models.sock"
    monkeypatch.setenv("RMX_MODEL_SOCK", str(sock))
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    d = dm.Daemon(root)
    logs: list = []
    d._log = logs.append
    d._embed_worker = _FakePrivate()
    yield d, sock, logs
    shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(90)
def test_a_mute_hub_daemon_tick_backoff_doubles_to_the_cap(mute_daemon, monkeypatch):
    """`bsd-r6-probe-daemon-mutehub.log`'s shape: the real `_maybe_adopt_shared`, a hub that
    accepts and never answers, base 100, cap 400. Six due ticks; each probe times out on the
    header (bound 0.5 s here, 45 s live). Waits must be [100, 200, 400, 400, 400, 400]."""
    d, sock, logs = mute_daemon
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "100")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "400")
    monkeypatch.setattr(modelsrv, "PROBE_TIMEOUT_S", 0.5)
    hub = _StubHub(sock, answer=False)
    t = 1_000_000.0
    waits: list = []
    try:
        for _ in range(6):
            assert d._maybe_adopt_shared(now=t) == [], logs
            nxt = d._reprobe_next["embed"]
            waits.append(round(nxt - t))
            t = nxt
        probes = _settle(hub)
    finally:
        hub.close()
    assert probes >= 6, (
        f"precondition: the mute hub saw {probes} connects for 6 due ticks (each probe must "
        f"connect and time out on the header): {logs}")
    unusable = [m for m in logs if "shared worker still unusable" in m]
    assert len(unusable) == 6 and all("TimeoutError" in m for m in unusable), (
        f"precondition: every miss must be a header TIMEOUT (the mute hub): {unusable}")
    assert waits == [100, 200, 400, 400, 400, 400], (
        f"ch-bsd r6 #s-1: a hub that ACCEPTS and never answers re-armed the daemon tick's "
        f"re-probe at {waits} (base 100, cap 400). Only the FIRST cold miss of a run may "
        f"re-arm at base; a worker still silent after a full base window is not loading, so "
        f"each consecutive header-timeout miss must double to the cap. Live, the tick paid "
        f"the full 45 s PROBE_TIMEOUT_S per role every 300 s for as long as the hub stayed "
        f"wedged. {logs}")
    assert not any("re-probing at the base window" in m for m in unusable[1:]), (
        f"the log must not claim a base-window re-probe for a miss that doubled: "
        f"{unusable[1:]}")


@pytest.mark.timeout(90)
def test_a_mute_hub_request_path_backoff_doubles_to_the_cap(rig5, monkeypatch):
    """`bsd-r6-probe-mutehub-backoff.log`'s shape, scaled down: a daemonless process with a
    cached private client (no hub -> `hold_reprobe`, backoff = base), then a MUTE hub. Each
    eligible embed call probes on the request path (bound `REQUEST_PROBE_TIMEOUT_S`, 0.3 s
    here, 1.0 s live), misses on the header, and keeps serving from the private worker. The
    backoff recorded after each probe must be [base, 2*base, 4*base, cap, cap]."""
    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", "0.5")
    monkeypatch.setenv("RMX_SHARED_REPROBE_MAX_S", "2")
    monkeypatch.setattr(modelsrv, "REQUEST_PROBE_TIMEOUT_S", 0.3)
    root, logs = rig5["root"], []

    first = _one_call(root, logs)                 # no hub: private, backoff = base
    assert first["ok"] and first["model"] == "stub/private", _brief([first])
    assert recall_mod._EMBED_REPROBE_BACKOFF.get("embed") == 0.5, (
        dict(recall_mod._EMBED_REPROBE_BACKOFF))

    hub = _StubHub(rig5["sock"], answer=False)
    backoffs: list = []
    served: list = []
    try:
        hard_stop = time.monotonic() + 45.0
        while len(backoffs) < 5 and time.monotonic() < hard_stop:
            due = recall_mod._EMBED_REPROBE_NEXT["embed"]
            while time.time() <= due + 0.05:
                time.sleep(0.02)
            out = _one_call(root, logs)
            served.append(out["ok"] and out["model"] == "stub/private")
            if recall_mod._EMBED_REPROBE_NEXT.get("embed") != due:
                backoffs.append(recall_mod._EMBED_REPROBE_BACKOFF.get("embed"))
        probes = _settle(hub)
    finally:
        hub.close()
    assert all(served), f"the private worker must serve every call: {served} {logs}"
    assert probes >= 5, f"precondition: the request path never reached the mute hub: {logs}"
    assert backoffs == [0.5, 1.0, 2.0, 2.0, 2.0], (
        f"ch-bsd r6 #s-1: behind a hub that accepts and never answers, the request path's "
        f"backoff after each probe was {backoffs} (base 0.5, cap 2). r5 re-arms at base on "
        f"every header-timeout miss, so it probes (and stalls the caller for the probe "
        f"bound) once per base window forever: 22 probes / 22.0 s of stall in 25 s at base "
        f"1. Consecutive misses must double to the cap. {logs[-6:]}")


# ---- M-1: env_float's own edges (G1, G2) ----------------------------------------------------


@pytest.mark.timeout(30)
@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "-5", "-0.5"])
def test_env_float_rejects_non_finite_and_negative_with_one_warning(
        env_warned, monkeypatch, caplog, raw):
    """G1 (`nan`/`inf` accepted) and G2 (negative accepted). `-5` as RMX_SHARED_REPROBE_S
    makes the re-probe wait negative, so it would probe on EVERY call."""
    caplog.set_level(logging.WARNING, logger="refmatrix.modelsrv")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", raw)
    got = [modelsrv.env_float("RMX_SHARED_REPROBE_S", 300.0) for _ in range(3)]
    assert got == [300.0] * 3 and all(math.isfinite(g) for g in got), (
        f"ch-bsd r6 #m-1 (G1/G2): RMX_SHARED_REPROBE_S={raw!r} must read as the default 300.0 "
        f"(not a finite non-negative number of seconds), got {got}")
    assert recall_mod._reprobe_window()[0] == 300.0
    assert _env_warnings(caplog, "RMX_SHARED_REPROBE_S") == [raw], (
        f"one warning naming {raw!r}: {_env_warnings(caplog, 'RMX_SHARED_REPROBE_S')}")


@pytest.mark.timeout(30)
@pytest.mark.parametrize("raw,want", [("0", 0.0), ("2.5", 2.5), ("1e2", 100.0)])
def test_env_float_accepts_zero_and_positive_silently(env_warned, monkeypatch, caplog,
                                                      raw, want):
    """The other side of G1/G2: a bound too tight (rejecting 0, which the r5 tests use to
    re-probe on every call) must fail too."""
    caplog.set_level(logging.WARNING, logger="refmatrix.modelsrv")
    monkeypatch.setenv("RMX_SHARED_REPROBE_S", raw)
    assert modelsrv.env_float("RMX_SHARED_REPROBE_S", 300.0) == want
    assert _env_warnings(caplog, "RMX_SHARED_REPROBE_S") == []


# ---- M-1: import-time knobs (G8, G9) and the hand-rolled siblings ---------------------------


def _import_with_env(module: str, expr: str, **env) -> "tuple[int, object, str]":
    """`import refmatrix.<module>` in a FRESH interpreter with `env` set; print `expr` (a
    Python expression over the imported module `m`) as JSON. Returns (rc, value, stderr).
    The interpreter's logging is unconfigured, so a `logging.warning` reaches stderr through
    the last-resort handler -- the operator's view of an import-time knob."""
    home = rmx_sandbox.short_root("r37r6h-")
    try:
        e = {k: v for k, v in os.environ.items()
             if not k.startswith(("RMX_", "CLAUDE", "REFMATRIX_"))}
        pp = [p for p in e.get("PYTHONPATH", "").split(os.pathsep) if p and p != str(SRC)]
        e.update(PYTHONPATH=os.pathsep.join([str(SRC)] + pp), HOME=home, HF_HUB_OFFLINE="1",
                 REFMATRIX_ROOT=str(Path(home) / "p" / ".refmatrix"))
        e.update({k: str(v) for k, v in env.items()})
        code = (f"import json, importlib; m = importlib.import_module('refmatrix.{module}'); "
                f"print(json.dumps({expr}))")
        r = subprocess.run([sys.executable, "-c", code], env=e, cwd=home,
                           capture_output=True, text=True, timeout=120)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    value = None
    if r.returncode == 0 and r.stdout.strip():
        value = json.loads(r.stdout.strip().splitlines()[-1])
    return r.returncode, value, r.stderr


# (env name, typo, module, expression over `m`, the default it must fall back to)
_IMPORT_KNOBS = [
    # G9: `modelsrv.PROBE_TIMEOUT_S = env_float(...)` hand-rolled again -> import raises.
    ("RMX_SHARED_PROBE_TIMEOUT_S", "45s", "modelsrv", "m.PROBE_TIMEOUT_S", 45.0),
    # G8: `daemon._shared_op_timeout_default` hand-rolled again -> import raises.
    ("RMX_SHARED_OP_TIMEOUT_S", "45s", "daemon", "m.SHARED_OP_TIMEOUT_S", 45.0),
    # Siblings, RED at HEAD: each is a bare `float(os.environ.get(...))` at import.
    ("RMX_WORKER_TIMEOUT_S", "300s", "subproc", "m.DEFAULT_TIMEOUT_S", 300.0),   # subproc:52
    ("RMX_WORKER_TIMEOUT_S", "300s", "modelsrv",                                # via subproc
     "__import__('refmatrix.subproc').subproc.DEFAULT_TIMEOUT_S", 300.0),
    ("RMX_ADOPT_GRACE_S", "20s", "daemon", "m.ADOPT_GRACE_S", 20.0),             # daemon:61
    ("RMX_HEARTBEAT_S", "5s", "daemon", "m.HEARTBEAT_INTERVAL_S", 5.0),          # daemon:63
    ("RMX_HUB_HEARTBEAT_STALE_S", "60s", "daemon", "m.HEARTBEAT_STALE_S", 60.0),  # daemon:66
    ("RMX_LEARN_DRAIN_BUDGET_S", "5s", "daemon", "m.LEARN_DRAIN_BUDGET_S", 5.0),  # daemon:708
    # Swallowed, not raised: `ModelServer.idle_seconds` (modelsrv:447) catches ValueError
    # and returns 0.0 with NO warning -- an operator's typo silently disables idle reaping.
    ("RMX_WORKER_IDLE_S", "300s", "modelsrv", "m.ModelServer().idle_seconds()", 0.0),
]


@pytest.mark.timeout(150)
@pytest.mark.parametrize("name,raw,module,expr,default", _IMPORT_KNOBS,
                         ids=[f"{k[0]}-{k[2]}" for k in _IMPORT_KNOBS])
def test_a_typod_knob_on_an_import_path_is_its_default_plus_one_warning(
        name, raw, module, expr, default):
    rc, value, err = _import_with_env(module, expr, **{name: raw})
    assert rc == 0, (
        f"ch-bsd r6 #m-1: {name}={raw!r} (an operator typo) made `import refmatrix.{module}` "
        f"(or reading {expr}) RAISE, so every caller of that module fails before it starts. "
        f"It must read as the default {default} with one warning. stderr: {err[-600:]}")
    assert value == default, f"{name}={raw!r}: {expr} = {value!r}, want the default {default}"
    named = [ln for ln in err.splitlines() if name in ln and raw in ln]
    assert len(named) == 1, (
        f"{name}={raw!r} must produce exactly ONE warning naming the variable and the value "
        f"(the `env_float` contract); got {len(named)}: {named} stderr: {err[-600:]}")


@pytest.mark.timeout(150)
@pytest.mark.parametrize("name,module,expr,want", [
    ("RMX_SHARED_PROBE_TIMEOUT_S", "modelsrv", "m.PROBE_TIMEOUT_S", 7.5),
    ("RMX_SHARED_OP_TIMEOUT_S", "daemon", "m.SHARED_OP_TIMEOUT_S", 90.0),
    ("RMX_WORKER_TIMEOUT_S", "subproc", "m.DEFAULT_TIMEOUT_S", 120.0),
    ("RMX_ADOPT_GRACE_S", "daemon", "m.ADOPT_GRACE_S", 3.0),
    ("RMX_LEARN_DRAIN_BUDGET_S", "daemon", "m.LEARN_DRAIN_BUDGET_S", 2.0),
    ("RMX_WORKER_IDLE_S", "modelsrv", "m.ModelServer().idle_seconds()", 600.0),
])
def test_a_wellformed_knob_on_an_import_path_is_honoured_silently(name, module, expr, want):
    """The other side: moving a knob onto the shared parser must not drop the operator's
    valid value (a parser that always returned the default would pass the typo test)."""
    rc, value, err = _import_with_env(module, expr, **{name: repr(want)})
    assert rc == 0, err[-600:]
    assert value == want, f"{name}={want!r}: {expr} = {value!r}"
    assert not [ln for ln in err.splitlines() if name in ln], err[-600:]


# ---- task 24.6 R1 (red-246): `rmx_curator` status answers the line the hook prints ---------------

def test_curator_status_answers_the_line_the_hook_prints(root_task3_7_curator, monkeypatch):
    """R1, event map row 1: the curator line is rendered in the VERB (`text`), so the mod adds the
    same line the shell command prints and renders nothing itself. With watcher flushes queued
    the verb's `text` is the CLI's stdout (one trailing newline aside); an empty spool answers
    `text == ""` and the CLI prints nothing. HEAD: the verb answers `{entries, token, spool}`
    (`KeyError: 'text'`); the line is rendered by `cli/hub_cmds.py`."""
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    empty = verbs.curator(root_task3_7_curator, action="status")
    assert empty["text"] == "", empty
    assert CliRunner().invoke(cli_mod.main, ["curator", "status"]).output == ""
    flush(root_task3_7_curator, ["/p/a.md", "/p/b.md"])
    flush(root_task3_7_curator, ["/p/c.md"])
    out = verbs.curator(root_task3_7_curator, action="status")
    r = CliRunner().invoke(cli_mod.main, ["curator", "status"])
    assert r.exit_code == 0, r.output
    assert out["text"].rstrip("\n") == r.output.rstrip("\n") != "", (out.get("text"), r.output)
    assert out["entries"] and out["token"], "the verb's other fields are kept"
