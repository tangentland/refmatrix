"""Snapshot-tier + CLI policy fix.

Locks in the contract that `Store(read_only=True)` prefers the
daemon-maintained `read_only.duckdb` symlink (the lock-free reader
slot) over the primary catalog file. Also verifies the new daemon ops
that let CLI write commands (`partition add` / `partition rename`)
route through the daemon instead of grabbing the catalog lock from a
second process.

The corresponding bug class: `Could not set lock on catalog.B.duckdb`
when the CLI opens the same DuckDB file the daemon already holds. Fix
strategy: reads go via `_read_store()` (symlink-backed Store(
read_only=True)); writes go via daemon RPC when daemon is up.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from refmatrix.store import Store
import subprocess
import sys
import threading
from refmatrix.daemon import Daemon


def _make_duck_root(tmp_path: Path) -> Path:
    """Initialize a minimal .refmatrix root with a DuckDB catalog so
    Store(read_only=True) has something to open. Uses the same Store
    constructor path the daemon does."""
    s = Store(tmp_path)
    s._connect()
    s.close()
    return tmp_path


def test_read_only_store_prefers_read_only_symlink_when_present(tmp_path, monkeypatch):
    """The point of the snapshot-tier policy: with the daemon-maintained
    `read_only.duckdb` symlink present, Store(read_only=True) opens that
    file, not the primary catalog. This is what gives CLI reads a
    lock-free path while the daemon owns the writer."""
    root = _make_duck_root(tmp_path)
    # Create a real second catalog file and symlink to it. We just need
    # Store to pick the symlink path — its contents don't have to be a
    # valid DuckDB file for this assertion (we don't _connect() here).
    alt = root / "catalog.alt.duckdb"
    alt.write_text("")
    link = root / "read_only.duckdb"
    os.symlink("catalog.alt.duckdb", link)

    s = Store(root, read_only=True)
    try:
        assert s.db_path == link
    finally:
        s.close()


def test_read_only_store_falls_back_to_primary_when_no_symlink(tmp_path, monkeypatch):
    """Without the symlink (daemon down, fresh install),
    Store(read_only=True) opens the primary catalog file. The symlink
    optimization is purely additive."""
    root = _make_duck_root(tmp_path)
    primary = root / "catalog.duckdb"

    s = Store(root, read_only=True)
    try:
        assert s.db_path == primary
        assert not (root / "read_only.duckdb").exists()
    finally:
        s.close()


def test_daemon_partition_add_op_registered():
    """The CLI policy fix requires `partition_add` to exist on the daemon
    so `rmx partition add` can RPC instead of opening the catalog."""
    from refmatrix.daemon import OPS, CLI_OPS
    assert "partition_add" in OPS
    assert "partition_add" in CLI_OPS


def test_daemon_partition_rename_op_registered():
    """Same as partition_add — `partition rename` must route through the
    daemon when one is up."""
    from refmatrix.daemon import OPS, CLI_OPS
    assert "partition_rename" in OPS
    assert "partition_rename" in CLI_OPS


def test_daemon_partition_list_op_registered():
    """Regression guard for the partition_list daemon-routing fix that
    landed alongside the wider policy."""
    from refmatrix.daemon import OPS, CLI_OPS
    assert "partition_list" in OPS
    assert "partition_list" in CLI_OPS


# ---- folded from test_bug110_snapshot_keeps_lock.py: bug-110: a snapshot must not release the daemon's DuckDB lock on its own writer slot. 

_PROBE = (
    "import sys, duckdb\n"
    "con = duckdb.connect(sys.argv[1])\n"
    "con.execute('CREATE TABLE IF NOT EXISTS bug110_probe (x INTEGER)')\n"
    "con.execute('INSERT INTO bug110_probe VALUES (1)')\n"
    "con.close()\n"
)


def _second_writer(db_path: Path) -> subprocess.CompletedProcess:
    """Open `db_path` read-write from ANOTHER process and commit a row."""
    return subprocess.run([sys.executable, "-c", _PROBE, str(db_path)],
                          capture_output=True, text=True, timeout=60)


def _bare_daemon(root: Path, store: Store) -> Daemon:
    d = object.__new__(Daemon)
    d.root = root
    d._log = lambda *a, **k: None
    d.store = store
    d._store_lock = threading.Lock()
    d._snapshot_lock = threading.Lock()
    d._last_snapshot_ts = 0.0
    d._snapshot_dirty = False
    d._snapshot_event = threading.Event()
    d._snapshot_stop = threading.Event()
    return d


def test_second_writer_is_refused_before_and_after_a_snapshot(tmp_path):
    s = Store(tmp_path)
    s._connect()
    try:
        before = _second_writer(s.db_path)
        assert before.returncode != 0, "control: the open store must hold the lock"
        assert "lock" in before.stderr.lower(), before.stderr

        d = _bare_daemon(tmp_path, s)
        out = d._snapshot_catalog(force=True)
        assert "snapshot_path" in out, out

        after = _second_writer(s.db_path)
        assert after.returncode != 0, (
            "a second process committed to the live writer slot after a snapshot: "
            "the snapshot copy dropped the daemon's DuckDB lock")
        assert "lock" in after.stderr.lower(), after.stderr
    finally:
        s.close()


def test_snapshot_is_a_readable_copy_of_the_writer(tmp_path):
    """The fix changes HOW the bytes are copied; the snapshot must still open and match."""
    import duckdb

    s = Store(tmp_path)
    con = s._connect()
    con.execute("CREATE TABLE bug110_rows (x INTEGER)")
    con.execute("INSERT INTO bug110_rows VALUES (1), (2), (3)")
    try:
        d = _bare_daemon(tmp_path, s)
        out = d._snapshot_catalog(force=True)
        snap = Path(out["snapshot_path"])
        ro = duckdb.connect(str(snap), read_only=True)
        try:
            assert ro.execute("SELECT count(*) FROM bug110_rows").fetchone()[0] == 3
        finally:
            ro.close()
    finally:
        s.close()


# ---- ch-bsd r1 (bsd-bug110-lock-held-tests-now-fail-60893d3) #s-2: the copy's failure paths -----

def _fake_cp(tmp_path: Path, body: str) -> str:
    script = tmp_path / "fakecp.sh"
    script.write_text("#!/bin/sh\n" + body + "\n")
    script.chmod(0o755)
    return str(script)


def test_a_failed_copy_installs_no_snapshot_and_keeps_the_previous_one(tmp_path, monkeypatch):
    """A full volume makes cp exit 1 after writing part of the file. The partial tmp must never
    replace the snapshot readers use."""
    import refmatrix.daemon as dm

    s = Store(tmp_path)
    s._connect()
    try:
        d = _bare_daemon(tmp_path, s)
        good = d._snapshot_catalog(force=True)
        snap = Path(good["snapshot_path"])
        before = snap.read_bytes()
        # Writes a truncated tmp (the destination is the last argument), then fails.
        monkeypatch.setattr(dm, "_CP", _fake_cp(
            tmp_path, 'for a; do dst="$a"; done; printf partial > "$dst"; '
                      'echo "No space left on device" >&2; exit 1'))
        out = d._snapshot_catalog(force=True)
        assert out.get("error") == "copy", out
        assert "No space left on device" in out["detail"], out
        assert snap.read_bytes() == before, "a partial copy replaced the snapshot"
    finally:
        s.close()


def test_a_copy_that_hangs_times_out_as_an_oserror(tmp_path, monkeypatch):
    import refmatrix.daemon as dm

    src = tmp_path / "src.bin"
    src.write_bytes(b"x" * 1024)
    monkeypatch.setattr(dm, "_CP", _fake_cp(tmp_path, "sleep 30"))
    import pytest
    with pytest.raises(OSError, match="timed out"):
        dm._copy_out_of_process(src, tmp_path / "dst.bin", timeout_s=0.5)


def test_the_copy_preserves_mtime_like_copy2(tmp_path):
    import os
    import refmatrix.daemon as dm

    src = tmp_path / "src.bin"
    src.write_bytes(b"y" * 4096)
    os.utime(src, (1_700_000_000, 1_700_000_000))
    dst = tmp_path / "dst.bin"
    dm._copy_out_of_process(src, dst)
    assert dst.read_bytes() == src.read_bytes()
    assert int(dst.stat().st_mtime) == 1_700_000_000
