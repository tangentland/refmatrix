"""plan-4 task 4.1 — a READ surface never kills the daemon.

2026-09-14: every `rmx grep` miss called `learn_from_grep`, which upserted
entities under a drifted PK index; the fatal fast-exited the daemon, launchd
respawned it, the next grep killed it again (39 runs)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from refmatrix import daemon as dm
from refmatrix.store import Store


class _Fatal(Exception):
    pass


@pytest.fixture
def d():
    base = Path(tempfile.mkdtemp(prefix="rmxg-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    Store(root).init()
    daemon = dm.Daemon(root)
    daemon.store = Store(root); daemon.store.init()
    daemon._request_snapshot = lambda: None
    yield daemon
    daemon.store.close()
    import shutil
    shutil.rmtree(base, ignore_errors=True)


def test_learn_from_grep_degrades_instead_of_fast_exiting(d, monkeypatch):
    def boom(store, pattern, hits, project_root):
        raise _Fatal("FATAL Error: Invalid Input Error: Failed to delete all rows from index. Only deleted 0 out of 1 rows.")
    monkeypatch.setattr(dm, "_learn_grep_hits", boom)
    # The degrade arms a DEFERRED exit (plan-4 r1 #m-10) so the boot repair
    # runs soon; keep it inside this test's patched os._exit.
    monkeypatch.setenv("RMX_DEGRADE_EXIT_S", "0.2")
    exited = {"n": 0}
    monkeypatch.setattr(dm.os, "_exit", lambda code: exited.__setitem__("n", exited["n"] + 1))
    res = dm._op_learn_from_grep(d, {"pattern": "x", "hits": [{"file": "a.py", "line": 1}],
                                     "project_root": str(d.root.parent)})
    assert res == {"added": 0, "skipped": "store-invalid"}
    assert exited["n"] == 0, "the READ itself must never take the daemon down"
    import time as _time
    _time.sleep(0.8)
    assert exited["n"] == 1, "the deferred exit (boot repair) was not armed"
    marker = d.root / "repair.needed"
    assert marker.exists()
    body = json.loads(marker.read_text())
    assert body["table"] == "entities" and body["op"] == "learn_from_grep"


def test_learn_from_grep_non_fatal_errors_still_raise(d, monkeypatch):
    monkeypatch.setattr(dm, "_learn_grep_hits", lambda *a: (_ for _ in ()).throw(ValueError("bad pattern")))
    with pytest.raises(ValueError):
        dm._op_learn_from_grep(d, {"pattern": "x", "hits": [{"file": "a.py", "line": 1}]})
    assert not (d.root / "repair.needed").exists()


def test_a_repeated_skip_is_logged_once_per_change(d, monkeypatch):
    """Task 33.2 R9 (AC-9, D7, bug-518): `rmxd.log` was 93% two repeated lines, one of them the
    learn drain's `skipped (learning-disabled)` line, written on every tick for the same state.
    The line is written when the state or the queue depth changes: five ticks at one depth are
    one line; a new queued record (the depth changes) is a second."""
    from refmatrix import learn_queue, learn_switch
    monkeypatch.delenv(learn_switch.ENV_VAR, raising=False)   # the store marker decides
    d.log_fh = (d.root / "rmxd.log").open("a", encoding="utf-8")
    try:
        learn_switch.set_enabled(d.root, False, scope="store")
        learn_queue.enqueue(d.root, "probe_pattern", [{"file": "a.py", "line": 1}])
        for _ in range(5):
            assert d._drain_learn_queue().get("skipped") == "learning-disabled"
        lines = [ln for ln in (d.root / "rmxd.log").read_text(encoding="utf-8").splitlines()
                 if "learn drain: skipped (learning-disabled)" in ln]
        assert len(lines) == 1, f"{len(lines)} learn-disabled lines for one state"
        learn_queue.enqueue(d.root, "probe_pattern_2", [{"file": "b.py", "line": 2}])
        for _ in range(3):
            d._drain_learn_queue()
        lines = [ln for ln in (d.root / "rmxd.log").read_text(encoding="utf-8").splitlines()
                 if "learn drain: skipped (learning-disabled)" in ln]
        assert len(lines) == 2, f"{len(lines)} learn-disabled lines for two depths: {lines}"
    finally:
        d.log_fh.close()
