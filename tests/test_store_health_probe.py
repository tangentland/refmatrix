"""The hub health signal must exercise a read path and look at the file.

cliquet ran for six days reporting `daemon_up: true, stale_files: 0` while
every memory read raised (1013 logged failures) and its catalog had grown to
41GB for 45 documents. Both signals were true; neither could have caught it.
"""
from __future__ import annotations

import pytest

from refmatrix.store import Store
from pathlib import Path
from click.testing import CliRunner
from refmatrix import cli as cli_mod
from refmatrix import daemon as dm
from refmatrix import hub as hub_mod


@pytest.fixture
def store(tmp_path, monkeypatch):
    s = Store(tmp_path / ".refmatrix")
    s.init()
    yield s
    s.close()


def test_missing_partition_raises_a_diagnosis_not_a_typeerror(store, monkeypatch):
    """`row[0]` on a None gave `TypeError: 'NoneType' object is not
    subscriptable` forty frames from the cause, and the daemon swallowed it
    into a silent fallback. The message has to name the fault."""
    calls = {"n": 0}
    real = store._conn.execute

    def fake(sql, *a, **kw):
        # Starve BOTH partition lookups — the indexed one and the
        # pushdown-defeating retry — as an empty catalog would.
        if "FROM partitions WHERE name" in sql:
            calls["n"] += 1

            class Empty:
                def fetchone(self_inner):
                    return None
            return Empty()
        return real(sql, *a, **kw)

    monkeypatch.setattr(store._conn, "execute", fake)
    with pytest.raises(RuntimeError) as exc:
        store._ensure_partition()
    assert "partition" in str(exc.value)
    assert calls["n"] == 2, "must retry through a pushdown-defeating predicate"


def test_corrupt_statistics_are_named_as_such(store, monkeypatch):
    """When the indexed predicate misses but the expression form finds the row,
    that is a damaged zonemap — the exact live failure on cliquet. Say so."""
    real = store._conn.execute

    def fake(sql, *a, **kw):
        if "FROM partitions WHERE name=?" in sql:
            class Empty:
                def fetchone(self_inner):
                    return None
            return Empty()
        return real(sql, *a, **kw)

    monkeypatch.setattr(store._conn, "execute", fake)
    with pytest.raises(RuntimeError) as exc:
        store._ensure_partition()
    assert "statistics are corrupt" in str(exc.value)


def test_recent_memories_is_a_usable_liveness_probe(store):
    """`_store_health` calls this to prove the memory path works. It must be
    cheap and must not raise on an empty store."""
    assert store.recent_memories(limit=1) == []


# ---- folded from test_plan12_remedy.py: ch-bsd plan-12 remedy — the findings that survived the first round. 

# ---- #m-2: the renderers are REACHED, not merely correct -----------------

def test_hub_queues_renders_the_split_fleet(monkeypatch):
    """M4 deleted the `render_worker_split` call and 24 tests still passed."""
    row = {"project": "p", "daemon_up": True, "stale_files": 0,
           "private_workers": {"embed": "private", "rerank": "shared"}}
    from refmatrix import verbs as _verbs
    monkeypatch.setattr(_verbs, "queues",
                        lambda *a, **kw: {"queues": [row], "refinement_pending": 0})
    res = CliRunner().invoke(cli_mod.main, ["hub", "queues"])
    assert res.exit_code == 0, res.output
    assert "embed=private" in res.output


def test_hub_queues_renders_the_in_process_split(monkeypatch):
    row = {"project": "p", "daemon_up": True, "stale_files": 0,
           "private_workers": {"embed": "in-process", "rerank": "none"}}
    from refmatrix import verbs as _verbs
    monkeypatch.setattr(_verbs, "queues",
                        lambda *a, **kw: {"queues": [row], "refinement_pending": 0})
    res = CliRunner().invoke(cli_mod.main, ["hub", "queues"])
    assert "embed=in-process" in res.output


def test_daemon_status_renders_the_stale_derive_line(tmp_path, monkeypatch):
    """M5 deleted the `render_derive_warning` call and 13 tests still passed."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(dm, "read_repair_marker", lambda r: None)
    monkeypatch.setattr(dm, "read_pid", lambda r: 4242)
    monkeypatch.setattr(dm, "ping", lambda r, **kw: True)

    def _call(r, op, args=None, timeout=0.0, retries=1, **kw):
        if op == "ping":
            return {"ok": True, "result": {"code_path": "/x/src/refmatrix/__init__.py",
                                           "dev_tree": False}}
        if op == "derive_status":
            assert (args or {}).get("all"), "status must ask every partition"
            return {"ok": True, "result": {"partitions": {
                "memory-p": {"stale": True, "oldest_version": "0.49.1",
                             "running_version": "0.71.0", "never_stamped": False,
                             "reason": "derived by gmd@0.49.1, running 0.71.0"},
                "p": {"stale": False, "oldest_version": "0.71.0",
                      "running_version": "0.71.0", "reason": None},
            }}}
        return {"ok": False}

    monkeypatch.setattr(dm, "call", _call)
    res = CliRunner().invoke(cli_mod.main, ["daemon", "status"])
    # rich wraps at the test console width; compare without whitespace.
    flat = "".join(res.output.split())
    assert "derive[memory-p]" in flat and "0.49.1" in flat
    assert "derive[p]:" not in flat, "a current partition stays quiet"


def test_daemon_status_marks_an_unknown_derive_unverified(tmp_path, monkeypatch):
    """The store most likely to be stale is the one too busy to answer, so
    `unknown` here is not clean (bsd-plan1 #s-3 applied to the new line)."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(dm, "read_repair_marker", lambda r: None)
    monkeypatch.setattr(dm, "read_pid", lambda r: 4242)
    monkeypatch.setattr(dm, "ping", lambda r, **kw: True)

    def _call(r, op, args=None, timeout=0.0, retries=1, **kw):
        if op == "ping":
            return {"ok": True, "result": {"code_path": "/x/src/refmatrix/__init__.py"}}
        raise TimeoutError("daemon busy")

    monkeypatch.setattr(dm, "call", _call)
    res = CliRunner().invoke(cli_mod.main, ["daemon", "status"])
    flat = "".join(res.output.split())
    assert "derive:" in flat and "UNVERIFIED" in flat


# ---- #b-3: the gate fires on the incident, and not on ship day -----------

def test_a_stamped_and_different_store_is_hot():
    assert hub_mod._queue_row_is_hot(
        {"daemon_up": True, "stale_files": 0, "derive_stale": "0.49.1"}) is True


def test_an_unstamped_store_is_carried_but_not_hot():
    """On the release that introduces stamping, every store is unstamped. A
    gate that fired there would alert eight rows once and be ignored after."""
    assert hub_mod._queue_row_is_hot(
        {"daemon_up": True, "stale_files": 0, "derive_unstamped": True}) is False


def test_a_split_fleet_is_hot():
    assert hub_mod._queue_row_is_hot(
        {"daemon_up": True, "stale_files": 0,
         "private_workers": {"embed": "private"}}) is True


def test_gather_queues_separates_unstamped_from_stale(tmp_path, monkeypatch):
    from refmatrix import daemon as daemon_mod

    root = tmp_path / "p" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [root])
    monkeypatch.setattr("refmatrix.discovery.daemon_status",
                        lambda r: {"up": True, "pid": 1})
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda r: "p")

    def _mk(derive):
        def _call(r, op, args=None, timeout=0.0, retries=2, **kw):
            if op == "stats":
                return {"ok": True, "result": {"stale_files": [],
                                               "health": {"derive": derive}}}
            if op == "ping":
                return {"ok": True, "result": {"pid": 1, "version": "x",
                                               "code_path": "/x/src/refmatrix/__init__.py",
                                               "dev_tree": False}}
            return {"ok": False}
        return _call

    monkeypatch.setattr(daemon_mod, "call",
                        _mk({"stale": True, "never_stamped": True}))
    row = hub_mod.Hub._gather_queues(None)[0]
    assert row.get("derive_unstamped") is True and "derive_stale" not in row
    assert hub_mod._queue_row_is_hot(row) is False

    # Stamped by an older VERSION but not behind the deriving CODE: carried as
    # drift, and COLD. 34 version bumps in ten days would otherwise turn every
    # store in the fleet permanently hot (ch-bsd plan-12 r2).
    monkeypatch.setattr(daemon_mod, "call",
                        _mk({"stale": True, "never_stamped": False,
                             "behind_code": False, "oldest_version": "0.49.1"}))
    row = hub_mod.Hub._gather_queues(None)[0]
    assert row["derive_version_drift"] == "0.49.1" and "derive_stale" not in row
    assert hub_mod._queue_row_is_hot(row) is False

    # Derived before the ingest code moved: that is the incident, and it is hot.
    monkeypatch.setattr(daemon_mod, "call",
                        _mk({"stale": True, "never_stamped": False,
                             "behind_code": True, "oldest_version": "0.49.1"}))
    row = hub_mod.Hub._gather_queues(None)[0]
    assert row["derive_stale"] == "0.49.1" and "derive_unstamped" not in row
    assert hub_mod._queue_row_is_hot(row) is True


def test_a_broken_derive_detector_is_reported_not_silently_clean(tmp_path,
                                                                 monkeypatch):
    """bug-072. `_store_health` catches a failing `derive_status` into
    `derive_error` and drops the `derive` key, so a store whose DETECTOR is
    broken produced a row indistinguishable from a clean one — and nothing in
    `src/` read `derive_error`. The alert cannot fire on it (that would make a
    probe timeout hot), but it must be SAID."""
    from refmatrix import daemon as daemon_mod

    root = tmp_path / "p" / ".refmatrix"
    root.mkdir(parents=True)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [root])
    monkeypatch.setattr("refmatrix.discovery.daemon_status",
                        lambda r: {"up": True, "pid": 1})
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda r: "p")

    def _call(r, op, args=None, timeout=0.0, retries=2, **kw):
        if op == "stats":
            return {"ok": True, "result": {
                "stale_files": [],
                "health": {"derive_error": "TypeError: takes 0 positional "
                                           "arguments but 1 was given"}}}
        if op == "ping":
            return {"ok": True, "result": {
                "pid": 1, "version": "x",
                "code_path": "/x/src/refmatrix/__init__.py",
                "dev_tree": False}}
        return {"ok": False}

    monkeypatch.setattr(daemon_mod, "call", _call)
    row = hub_mod.Hub._gather_queues(None)[0]
    assert "TypeError" in row.get("derive_error", ""), row


# ---- #s-4: the in-process embedder is a split, and it can be healed ------

def test_worker_kinds_names_the_in_process_model(tmp_path):
    from refmatrix.embedder import Embedder

    d = dm.Daemon(tmp_path / ".refmatrix")
    assert d.worker_kinds()["embed"] == "none"
    d._embedder_inst = Embedder.__new__(Embedder)
    assert d.worker_kinds()["embed"] == "in-process", (
        "a daemon carrying the model itself is the heaviest split there is")
    assert cli_mod.render_worker_split(d.worker_kinds()) != ""


def test_the_reprobe_heals_an_in_process_embedder(tmp_path, monkeypatch):
    from refmatrix import modelsrv
    from refmatrix.embedder import Embedder

    probes = []

    class _C:
        def __init__(self, role, **kw):
            self.role = role

        def info(self, *, timeout=None):
            probes.append(self.role)
            return {"model": "stub"}

        def close(self, *, timeout=0.0):
            pass

    monkeypatch.setenv("RMX_SHARED_MODELS", "1")
    monkeypatch.setattr(modelsrv, "shared_available", lambda timeout=0.5: True)
    monkeypatch.setattr(modelsrv, "SharedWorkerClient", _C)

    d = dm.Daemon(tmp_path / ".refmatrix")
    d._log = lambda m: None
    d._embedder_inst = Embedder.__new__(Embedder)
    assert d._maybe_adopt_shared() == ["embed"]
    assert d._embedder_inst is None, "the resident model must be dropped"
    assert probes == ["embed"]


# ---- #s-1: the oldest version is the oldest VERSION ----------------------

def test_oldest_version_is_numeric_not_lexicographic(tmp_path):
    from refmatrix.store import Store

    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        f = tmp_path / "a.md"
        f.write_text("# a\n")
        s.mark_tracked(str(f.resolve()), f.stat().st_mtime)
        s.stamp_derive("gmd", version="0.71.0")
        s.stamp_derive("ingest", version="0.9.0")
        st = s.derive_status()
        assert st["oldest_version"] == "0.9.0", (
            "min() over strings puts 0.71.0 before 0.9.0 and the line then "
            "read `derived by the version you are running — stale`")
    finally:
        s.close()


# ---- #s-2: the status probe rides the CLI pool ---------------------------

def test_derive_status_is_a_cli_op():
    """It takes `_store_lock` and a status surface asks it every invocation;
    behind a fat ingest in the bulk pool it would time out exactly when a
    store is most likely to be stale."""
    assert "derive_status" in dm.CLI_OPS


# ---- the partition walk itself, not a canned answer ----------------------

def test_op_derive_status_walks_every_partition(tmp_path):
    """ch-bsd plan-12 r2: deleting the `all: True` branch left all 75 tests
    green, because the CLI test cans `daemon.call`. This drives the REAL op
    against a REAL Store with two partitions."""
    import threading

    from refmatrix.store import Store

    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        f = tmp_path / "a.md"
        f.write_text("# a\n")
        s.mark_tracked(str(f.resolve()), f.stat().st_mtime)
        s.stamp_derive("ingest")                       # default: current
        with s.with_partition("memory-p"):
            s.stamp_derive("gmd", version="0.49.1")    # memory: stale

        class _D:
            _store_lock = threading.RLock()

            def _st(self):
                return s

        out = dm._op_derive_status(_D(), {"all": True})
        assert set(out["partitions"]) >= {s._partition_name, "memory-p"}
        assert out["partitions"]["memory-p"]["stale"] is True
        assert out["partitions"]["memory-p"]["oldest_version"] == "0.49.1"
        assert out["partitions"][s._partition_name]["stale"] is False
        # the top level reports the WHOLE store, or a stale memory partition
        # would be invisible to a caller that only reads `stale`
        assert out["stale"] is True

        # and the default-partition call still answers the default partition
        one = dm._op_derive_status(_D(), {})
        assert one.get("partitions") is None and one["stale"] is False
    finally:
        s.close()


def test_store_health_sees_a_stale_memory_partition(tmp_path, monkeypatch):
    """ch-bsd plan-12 r3: `_store_health` asked only the DEFAULT partition, so
    a `memory-<project>` graph derived by other code reached `rmx daemon
    status` and never reached the hub row or the hot gate — the alert path is
    the one that matters for a store nobody is looking at."""
    import refmatrix.store as store_mod
    from refmatrix.store import Store

    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        f = tmp_path / "a.md"
        f.write_text("# a\n")
        s.mark_tracked(str(f.resolve()), f.stat().st_mtime)
        # Task 15.1 gave the hash a `pass_name`; a 0-arg double made
        # `derive_status` raise, `_store_health` swallow it into
        # `derive_error`, and the whole `derive` key vanish (bug-072).
        monkeypatch.setattr(store_mod, "derive_code_hash",
                            lambda pass_name=None: "p1:current")
        s.stamp_derive("ingest")                       # default: current code
        with s.with_partition("memory-p"):
            s.stamp_derive("gmd", version="0.49.1", code_hash="p1:older")

        class _D:
            # a real Daemon's lock + read path: health reads derive status
            # per partition through them, never re-binding the writer unlocked
            # (bug-098)
            _store_lock = __import__('threading').Lock()
            _mem_mirror = None

            def _open_read_store(self, partition=None, **kw):
                return None

            root = tmp_path / ".refmatrix"

            def _st(self):
                return s

            def _read_active_slot(self):
                return None

        h = dm._store_health(_D())
        assert h["derive"]["behind_code"] is True
        assert "memory-p" in h["derive"]["stale_partitions"]
    finally:
        s.close()


def test_health_labels_an_unstamped_store_on_release_day(tmp_path, monkeypatch):
    """ch-bsd plan-12 r4: `all(never_stamped)` spanned EVERY partition, and a
    `memory-<project>` partition has no tracked files so it honestly answers
    False — collapsing the aggregate on the one day the label exists for. The
    row then rendered `derive-drift@?`, which tells a reader nothing."""
    from refmatrix.store import Store

    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        f = tmp_path / "a.md"
        f.write_text("# a\n")
        s.mark_tracked(str(f.resolve()), f.stat().st_mtime)   # tracked, unstamped
        with s.with_partition("memory-p"):
            pass                                              # exists, empty

        class _D:
            # a real Daemon's lock + read path: health reads derive status
            # per partition through them, never re-binding the writer unlocked
            # (bug-098)
            _store_lock = __import__('threading').Lock()
            _mem_mirror = None

            def _open_read_store(self, partition=None, **kw):
                return None

            root = tmp_path / ".refmatrix"

            def _st(self):
                return s

            def _read_active_slot(self):
                return None

        d_ = dm._store_health(_D())["derive"]
        assert d_["stale"] is True
        assert d_["never_stamped"] is True, "release day must read unstamped"
        assert d_["behind_code"] is False, "unstamped must never be hot"
        assert "passes" not in d_, "a composite must not carry one partition's rows"
    finally:
        s.close()


def test_health_names_the_worst_partition_not_the_first_alphabetically(tmp_path,
                                                                       monkeypatch):
    import refmatrix.store as store_mod
    from refmatrix.store import Store

    s = Store(tmp_path / ".refmatrix")
    s.init()
    try:
        f = tmp_path / "a.md"
        f.write_text("# a\n")
        s.mark_tracked(str(f.resolve()), f.stat().st_mtime)
        # Task 15.1 gave the hash a `pass_name`; a 0-arg double made
        # `derive_status` raise, `_store_health` swallow it into
        # `derive_error`, and the whole `derive` key vanish (bug-072).
        monkeypatch.setattr(store_mod, "derive_code_hash",
                            lambda pass_name=None: "p1:current")
        # alphabetically first, but the NEWER of the two stale versions
        with s.with_partition("aaa-p"):
            s.stamp_derive("ingest", version="0.70.0", code_hash="p1:older")
        with s.with_partition("zzz-p"):
            s.stamp_derive("ingest", version="0.49.1", code_hash="p1:older")

        class _D:
            # a real Daemon's lock + read path: health reads derive status
            # per partition through them, never re-binding the writer unlocked
            # (bug-098)
            _store_lock = __import__('threading').Lock()
            _mem_mirror = None

            def _open_read_store(self, partition=None, **kw):
                return None

            root = tmp_path / ".refmatrix"

            def _st(self):
                return s

            def _read_active_slot(self):
                return None

        d_ = dm._store_health(_D())["derive"]
        assert d_["worst_partition"] == "zzz-p"
        assert d_["oldest_version"] == "0.49.1"
    finally:
        s.close()
