"""bug-098: two cooperative daemon ingests write into each other's partition.

`_op_ingest_path` and the ingest-gmd job both bind the ONE shared writer
Store's partition (`with_partition`) and keep it bound across `_yield()`, which
releases `_store_lock`. Job A yields; job B takes the lock, binds its own
partition, and yields while still bound; A reacquires and writes into B's
partition. On 2026-10-08 a forced `rmx reingest` of the refmatrix store wrote
383 doc + 13 code + 221 concept rows, and its `ingest`/`semantic` derive
stamps, into `sessions-refmatrix` — while the hook's session-card ingest-gmd
job ran — and that partition had accumulated 2,658 code + 401 doc rows of the
project tree over time.

Real Store, real `_FairLock`, the real daemon ops; only the scheduling is
forced (yield on every unit) so the interleave happens in a test's time.
"""
from __future__ import annotations

import threading
import time
from collections import deque

import pytest

from refmatrix.store import Store


def _daemon(root):
    from refmatrix.daemon import Daemon, _FairLock

    s = Store(root)
    s.init()
    d = object.__new__(Daemon)
    d.root = root
    d.store = s
    d._store_lock = _FairLock()
    d._log = lambda *a, **k: None
    d._request_snapshot = lambda: None
    d._ingest_jobs = {}
    d._ingest_jobs_lock = threading.Lock()
    d._coop_ingests = {}       # Daemon.__init__'s in-flight marker (0930-B2)
    d._shutdown_event = threading.Event()
    d.memory_only = False
    return d, s


def _tree(base):
    proj = base / "proj"
    proj.mkdir()
    for i in range(30):
        (proj / f"note{i}.md").write_text(
            f"# Note {i}\n\nThe watcher flush re-synced file {i} under the store lock.\n")
        (proj / f"mod{i}.py").write_text(
            f"def handler_{i}(x):\n    return x + {i}\n")
    cards = base / "cards"
    cards.mkdir()
    files = []
    for i in range(30):
        p = cards / f"card{i}.md"
        p.write_text(f'---\ngmd: "0.1"\nid: card-{i}\ntitle: "Card {i}"\ntags: [session]\n---\n'
                     f"# Card {i} {{#root}}\n\nSession card {i} body.\n")
        files.append(p)
    return proj, files


def _pid(s, name):
    row = s._conn.execute("SELECT id FROM partitions WHERE name=?", (name,)).fetchone()
    return row[0] if row else None


def test_two_cooperative_ingests_never_write_into_each_others_partition(tmp_path, monkeypatch):
    from refmatrix.daemon import _op_ingest_path, _run_ingest_gmd_body

    monkeypatch.setenv("RMX_INGEST_YIELD_EVERY_UNITS", "1")
    monkeypatch.setenv("RMX_INGEST_YIELD_EVERY", "1")
    monkeypatch.setenv("RMX_INGEST_YIELD_SLEEP_S", "0.002")
    d, s = _daemon(tmp_path / ".refmatrix")
    proj, cards = _tree(tmp_path)
    home = s._partition_name
    with s.with_partition("sessions-x"):           # exists before either job starts
        pass
    s._conn.commit()
    d._ingest_jobs["j1"] = {"events": deque(maxlen=1000), "next_seq": 0,
                            "status": "running"}
    errors: list[BaseException] = []
    barrier = threading.Barrier(2)

    def a():
        try:
            barrier.wait()
            _op_ingest_path(d, {"path": str(proj), "semantic": True})
        except BaseException as exc:  # noqa: BLE001 — surfaced below
            errors.append(exc)

    def b():
        try:
            barrier.wait()
            time.sleep(0.05)       # land in the middle of A's run
            _run_ingest_gmd_body(d, "j1", cards, {"partition": "sessions-x"})
        except BaseException as exc:  # noqa: BLE001 — surfaced below
            errors.append(exc)

    ts = [threading.Thread(target=a), threading.Thread(target=b)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(120)
    assert not errors, errors

    home_id, sess_id = _pid(s, home), _pid(s, "sessions-x")
    con = s._conn
    stray_project = con.execute(
        "SELECT kind, name FROM entities WHERE partition_id=? AND kind IN ('code','doc') "
        "AND name NOT LIKE 'card%'", (sess_id,)).fetchall()
    stray_cards = con.execute(
        "SELECT name FROM entities WHERE partition_id=? AND name LIKE 'card%'",
        (home_id,)).fetchall()
    stamps = {(r[0], r[1]) for r in con.execute(
        "SELECT partition_id, pass_name FROM derive_stamps").fetchall()}
    s.close()
    assert stray_project == [], f"{len(stray_project)} project rows in the sessions partition"
    assert stray_cards == [], f"{len(stray_cards)} session-card rows in the project partition"
    assert (sess_id, "ingest") not in stamps and (sess_id, "semantic") not in stamps, stamps
    assert (home_id, "ingest") in stamps and (sess_id, "gmd") in stamps, stamps


# ---- the other direction: a lock-FREE op re-binding the writer's partition ----
#
# Found by the sweep for every way the shared writer's binding can change while
# its owner holds `_store_lock` (bug-098). `ping` (every hub watchdog tick) ran
# `_store_health`, which looped `with_partition` over every partition ON THE
# WRITER without the lock; `memory_score` and `memory_recall`'s concept
# prefilter did the same from the lock-free cli pool. Each such re-bind lands
# any write in flight under the lock in the wrong partition.

import numpy as np  # noqa: E402


def _writer_binding_moves(d, op, seconds=1.0):
    """Hold the lock with the writer bound to `pa` (an ingest's shape) while
    `op` runs on another thread; return every foreign binding observed."""
    s = d.store
    moved: list = []
    started, stop = threading.Event(), threading.Event()

    def writer():
        with d._store_lock, s.with_partition("pa"):
            want = s._partition_id
            started.set()
            while not stop.is_set():
                if s._partition_id != want:
                    moved.append(s._partition_name)
                time.sleep(0.0002)

    w = threading.Thread(target=writer)
    w.start()
    started.wait()
    errs: list = []

    def run():
        try:
            for _ in range(20):
                op()
        except Exception as exc:  # noqa: BLE001 — the op's own failure is not the subject
            errs.append(exc)

    o = threading.Thread(target=run, daemon=True)
    o.start()
    time.sleep(seconds)
    stop.set()
    w.join()
    o.join(10)
    return moved


def _read_daemon(tmp_path):
    from tests.test_read_path_partition_and_budget import _daemon
    return _daemon(tmp_path)


def test_ping_health_never_rebinds_the_writer(tmp_path):
    from refmatrix.daemon import _store_health

    d, s = _read_daemon(tmp_path)
    moved = _writer_binding_moves(d, lambda: _store_health(d))
    s.close()
    assert moved == [], f"the writer was re-bound {len(moved)}x: {sorted(set(moved))}"


def test_memory_score_never_rebinds_the_writer(tmp_path):
    from refmatrix.daemon import _op_memory_score

    d, s = _read_daemon(tmp_path)
    moved = _writer_binding_moves(
        d, lambda: _op_memory_score(d, {"concept": "beta_only", "partition": "pb"}))
    s.close()
    assert moved == [], f"the writer was re-bound {len(moved)}x: {sorted(set(moved))}"


def test_the_recall_prefilter_never_rebinds_the_writer(tmp_path):
    from refmatrix.daemon import _op_memory_recall

    class _Emb:
        dim = 4
        model_name = "stub"

        def embed_texts(self, texts):
            return np.array([[1.0, 0.5, 0.25, 0.125]] * len(texts), dtype="float32")

    d, s = _read_daemon(tmp_path)
    d._embedder = lambda: _Emb()
    d._maybe_rerank = lambda args: False
    moved = _writer_binding_moves(
        d, lambda: _op_memory_recall(d, {"query": "beta_only", "partition": "pb",
                                         "prefilter": True, "k": 3}))
    s.close()
    assert moved == [], f"the writer was re-bound {len(moved)}x: {sorted(set(moved))}"


# ---- bug-586: a write during a session ingest lands in the session's partition ----
#
# bug-098's fix (0.77.1) made a cooperative job keep ITS binding across a yield, but the yield
# still releases `_store_lock` with that binding installed. The session-card ingest binds
# `sessions-<project>` and yields after every card; any hold that takes the lock in that window
# and binds nothing (or reads its default from the binding) writes there. The 2026-12-06 leak
# audit found 2,651 code, 12 doc and 211 `tracked_files` project rows in refmatrix's sessions
# partition, the last written 2026-12-01. Spec: workflow/plans/task-bug586-write-ops-bind-
# partition.md (`#red`). A REAL daemon child (tests/held_writer.py) runs the real job, ops,
# pools and Store; the only seam is the yield gate, which parks the job's first yield before it
# releases (lock held, `sessions-t` bound) until the op under test is waiting on the lock.

import ast  # noqa: E402
import os  # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path  # noqa: E402

import rmx_sandbox  # noqa: E402  (tests/sandbox_site, on sys.path via tests/conftest.py)

from tests.held_writer import HeldWriterDaemon  # noqa: E402
from tests.timing import HANG_GUARD_S, wait_for  # noqa: E402

_SESS = "sessions-t"
_HOME = "p586"
# Quiet ticks (spec `#harness`): no flush tick, no facts.log tick, no snapshot tick, so the op
# under test is the lock's only waiter. Learning on by env, which wins over any marker.
_GATE_ENV = {"RMX_FACTSLOG_COMPACT_INTERVAL_S": "0", "RMX_SNAPSHOT_DEBOUNCE_MS": "0",
             "RMX_LEARN": "1"}


def _git(proj: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(proj), "-c", "user.name=t", "-c", "user.email=t@t",
                    "-c", "commit.gpgsign=false", *args],
                   check=True, capture_output=True, timeout=HANG_GUARD_S)


def _gate_tree() -> "tuple[Path, Path, Path, Path]":
    """(base, proj, root, cards): `<short>/p586/.refmatrix` (home `p586`), the project's
    `a.md` committed, and three GMD session cards outside the project."""
    base = Path(rmx_sandbox.short_root("b586-")).resolve()
    proj = base / _HOME
    root = proj / ".refmatrix"
    root.mkdir(parents=True)
    (proj / "a.md").write_text("# A\n\nThe r586 note about the partition yield.\n")
    cards = base / "cards"
    cards.mkdir()
    for i in range(3):
        (cards / f"card{i}.md").write_text(
            f'---\ngmd: "0.1"\nid: card-{i}\ntitle: "Card {i}"\ntags: [session]\n---\n'
            f"# Card {i} {{#root}}\n\nSession card {i} body.\n")
    _git(proj, "init", "-q")
    _git(proj, "add", "a.md")
    _git(proj, "commit", "-q", "-m", "a")
    return base, proj, root, cards


def _ok(resp: dict, what: str):
    assert resp.get("ok"), f"{what} failed: {resp}"
    return resp.get("result")


def _call(root: Path, op: str, args: dict):
    from refmatrix import daemon as dm
    return _ok(dm.call(root, op, args, timeout=HANG_GUARD_S, retries=0), op)


def _job_status(root: Path, job_id: str) -> str:
    return _call(root, "ingest_gmd_status", {"job_id": job_id})["job"]["status"]


def _start_session_ingest(root: Path, cards: Path) -> str:
    """The op `rmx session ingest` sends (`as_memory` off, so no model loads)."""
    r = _call(root, "ingest_gmd_start", {"targets": [str(cards)], "partition": _SESS})
    assert r.get("job_id"), f"ingest_gmd_start started no job: {r}"
    return r["job_id"]


def _wait_job_done(root: Path, job_id: str) -> None:
    st = wait_for(lambda: (lambda s: s if s != "running" else None)(_job_status(root, job_id)),
                  what=f"session ingest job {job_id} to end")
    assert st == "done", f"session ingest job {job_id} ended {st!r}"


def _catalog(root: Path):
    """The stopped daemon's writer catalog, opened read-only."""
    import duckdb
    try:
        slot = (root / "active").read_text().strip()
    except OSError:
        slot = ""
    f = root / f"catalog.{slot}.duckdb" if slot in ("A", "B") else root / "catalog.duckdb"
    return duckdb.connect(str(f), read_only=True)


def _pids(con) -> dict:
    return {n: i for i, n in con.execute("SELECT id, name FROM partitions").fetchall()}


_REL = ("a.md", "b.md", "c.md", "q.md", "w.md")


def _project_rows(con, pid: int, proj: Path) -> list:
    """Rows of the project or of the op under test in partition `pid`: entities by path or name,
    `tracked_files` by path, and the stamps a project write leaves."""
    like = f"{proj}/%"
    ents = con.execute(
        "SELECT kind, name FROM entities WHERE partition_id=? AND (path LIKE ? "
        "OR name LIKE '%r586%' OR name IN (?, ?, ?, ?, ?)) ORDER BY kind, name",
        (pid, like, *_REL)).fetchall()
    tracked = con.execute(
        "SELECT 'tracked_files', path FROM tracked_files WHERE partition_id=? AND path LIKE ? "
        "ORDER BY path", (pid, like)).fetchall()
    stamps = con.execute(
        "SELECT 'derive_stamp', pass_name FROM derive_stamps WHERE partition_id=? "
        "AND pass_name IN ('ingest', 'semantic', 'r586') ORDER BY pass_name", (pid,)).fetchall()
    return [tuple(r) for r in ents + tracked + stamps]


def _tracked(con, pid: int, path: Path) -> "tuple | None":
    return con.execute("SELECT mtime, last_synced FROM tracked_files "
                       "WHERE partition_id=? AND path=?", (pid, str(path))).fetchone()


def _entity(con, pid: int, name: str, kind: "str | None" = None) -> bool:
    q = "SELECT 1 FROM entities WHERE partition_id=? AND name=?"
    args: tuple = (pid, name)
    if kind:
        q += " AND kind=?"
        args += (kind,)
    return con.execute(q, args).fetchone() is not None


# Each case: (prep before the gate, the op under test, its rows in home). `prep(ctx)` runs with
# the daemon up and the writer bound to home; `send(ctx)` runs on a client thread once the job
# is parked (the watcher case writes a file instead); `home(ctx, con, pids)` returns what is
# missing from home, or None.

def _prep_none(ctx):
    pass


def _prep_sync_files(ctx):
    a = ctx["proj"] / "a.md"
    a.write_text("# A\n\nThe r586 note, edited during the session ingest.\n")
    st = a.stat()
    os.utime(a, (st.st_atime, st.st_mtime + 5))


def _home_sync_files(ctx, con, pids):
    t = _tracked(con, pids[_HOME], ctx["proj"] / "a.md")
    return None if t and t[1] >= ctx["t_send"] else f"a.md's edit not synced in {_HOME}: {t}"


def _send_sync_files(ctx):
    return _call(ctx["root"], "sync_files", {"files": [str(ctx["proj"] / "a.md")],
                                             "project_root": str(ctx["proj"])})


def _prep_sync_since(ctx):
    (ctx["proj"] / "b.md").write_text("# B\n\nCommitted during the session ingest.\n")
    _git(ctx["proj"], "add", "b.md")
    _git(ctx["proj"], "commit", "-q", "-m", "b")


def _send_sync_since(ctx):
    # the post-commit hook's call (`rmx sync --since HEAD~1`)
    return _call(ctx["root"], "sync_since", {"git_ref": "HEAD~1",
                                             "project_root": str(ctx["proj"])})


def _home_tracked(rel):
    def _f(ctx, con, pids):
        t = _tracked(con, pids[_HOME], ctx["proj"] / rel)
        return None if t else f"{rel} not tracked in {_HOME}"
    return _f


def _prep_flush_queue(ctx):
    q = ctx["proj"] / "q.md"
    q.write_text("# Q\n\nQueued by an Edit hook.\n")
    _call(ctx["root"], "enqueue", {"paths": [str(q)]})


def _send_flush_queue(ctx):
    return _call(ctx["root"], "flush_queue", {"project_root": str(ctx["proj"])})


def _send_watcher(ctx):
    (ctx["proj"] / "w.md").write_text("# W\n\nWritten while the session ingest runs.\n")
    return None


def _prep_ingest_path(ctx):
    (ctx["proj"] / "c.md").write_text("# C\n\nOnly the ingest brings this one in.\n")


def _send_ingest_path(ctx):
    return _call(ctx["root"], "ingest_path", {"path": str(ctx["proj"])})


def _prep_learn(ctx):
    # learning is on in THIS daemon: a teach before the gate lands
    r = _call(ctx["root"], "learn_from_grep", {
        "pattern": "learnprobe", "hits": [{"file": str(ctx["proj"] / "a.md"), "line": 1}],
        "project_root": str(ctx["proj"])})
    assert r.get("added", 0) >= 1 and not r.get("skipped"), f"learning is not on: {r}"


def _send_learn(ctx):
    return _call(ctx["root"], "learn_from_grep", {
        "pattern": "r586", "hits": [{"file": str(ctx["proj"] / "a.md"), "line": 1}],
        "project_root": str(ctx["proj"])})


def _home_entity(name, kind=None):
    def _f(ctx, con, pids):
        return None if _entity(con, pids[_HOME], name, kind) else f"{name} not in {_HOME}"
    return _f


def _send_upsert(ctx):
    return _call(ctx["root"], "upsert_entity", {"kind": "doc", "name": "r586-ent"})


def _send_derive_stamp(ctx):
    return _call(ctx["root"], "derive_stamp", {"pass_name": "r586"})


def _send_memory_add(ctx):
    return _call(ctx["root"], "memory_add", {"name": "r586-mem",
                                             "content": "a memory written mid-ingest"})


def _prep_forget(ctx):
    _call(ctx["root"], "upsert_entity", {"kind": "doc", "name": "r586-target"})


def _send_forget(ctx):
    return _call(ctx["root"], "forget", {"names": ["r586-target"]})


def _home_forget(ctx, con, pids):
    return None  # asserted first, with its own line


_T1 = {
    "sync_files": (_prep_sync_files, _send_sync_files, _home_sync_files),
    "sync_since": (_prep_sync_since, _send_sync_since, _home_tracked("b.md")),
    "flush_queue": (_prep_flush_queue, _send_flush_queue, _home_tracked("q.md")),
    "watcher": (_prep_none, _send_watcher, _home_tracked("w.md")),
    "ingest_path": (_prep_ingest_path, _send_ingest_path, _home_tracked("c.md")),
    "learn_from_grep": (_prep_learn, _send_learn, _home_entity("query/r586", "concept")),
    "upsert_entity": (_prep_none, _send_upsert, _home_entity("r586-ent", "doc")),
    "derive_stamp": (_prep_none, _send_derive_stamp, None),
    "memory_add": (_prep_none, _send_memory_add, _home_entity("r586-mem", "memory")),
    "forget": (_prep_forget, _send_forget, _home_forget),
}


def _assert_cards_in_sessions(con, pids, cards: Path) -> None:
    like = f"{cards}/%"
    n_sess = con.execute("SELECT count(*) FROM entities WHERE partition_id=? AND path LIKE ?",
                         (pids[_SESS], like)).fetchone()[0]
    in_home = con.execute("SELECT kind, name FROM entities WHERE partition_id=? "
                          "AND path LIKE ?", (pids[_HOME], like)).fetchall()
    assert in_home == [], f"{len(in_home)} card row(s) in {_HOME}, want 0: {in_home}"
    assert n_sess >= 3, f"{n_sess} card row(s) in {_SESS}, want >= 3"


@pytest.mark.parametrize("case", list(_T1))
def test_a_write_during_a_session_ingest_lands_in_its_own_partition(case):
    """bug-586 T1 (spec `#red-table`): a write op sent with no `partition` while the session
    ingest is parked at a yield (lock held, `sessions-t` bound) lands in home `p586` and none of
    its rows in `sessions-t`; the job's card rows all land in `sessions-t`. Ten cases: the three
    sync ops, the watcher, `ingest_path`, `learn_from_grep`, `upsert_entity` (shape U and C),
    `derive_stamp` and `forget` (shape D: their default is read before the lock, R1's pin) and
    `memory_add` (D, read inside the hold). Mutant: one default left on the binding. MB
    (`_daemon_bind` binding the inherited binding when `partition` is None) is NOT killed here:
    R3 leaves the writer bound to home whenever the lock is free, so R2's bind-home-when-None
    is never exercised (bsd-0930 #b2); L525 rules MB equivalent under R3, and the one state
    that told them apart (a writer swapped inside a yield, #s2) is refused by
    `test_a_writer_swap_is_refused_while_an_ingest_job_runs`."""
    import threading as _th

    prep, send, home = _T1[case]
    base, proj, root, cards = _gate_tree()
    ctx = {"base": base, "proj": proj, "root": root, "cards": cards}
    out: dict = {}
    with HeldWriterDaemon(root, flush_s=3600, yield_gate=True,
                          watch_root=proj if case == "watcher" else None, **_GATE_ENV) as hd:
        try:
            _call(root, "sync_files", {"files": [str(proj / "a.md")],
                                       "project_root": str(proj)})
            _call(root, "partition_add", {"name": _SESS})
            prep(ctx)
            hd.park()
            job = _start_session_ingest(root, cards)
            parked = wait_for(lambda: hd.parked() is not None
                              or _job_status(root, job) != "running",
                              what="the session ingest to park at its first yield")
            assert hd.parked() is not None, (
                f"the job ended ({_job_status(root, job)}) without a yield to park")
            assert hd.parked() == 0, (
                f"{hd.parked()} waiter(s) on the lock when the job parked, want 0 (the op "
                f"under test must be the only one) [{parked}]")
            ctx["t_send"] = time.time()

            def _client():
                try:
                    out["result"] = send(ctx)
                except BaseException as exc:  # noqa: BLE001 — surfaced below
                    out["error"] = exc

            t = _th.Thread(target=_client, daemon=True)
            t.start()
            wait_for(lambda: (hd.waiters() or 0) >= 1 or "error" in out,
                     what=f"{case} to wait on the writer lock")
            assert "error" not in out, f"{case} failed before it waited: {out['error']!r}"
            hd.unpark()
            t.join(HANG_GUARD_S)
            assert not t.is_alive(), f"{case} did not return within {HANG_GUARD_S} s"
            assert "error" not in out, f"{case} failed: {out['error']!r}"
            _wait_job_done(root, job)
        except BaseException:
            print(hd.stderr_tail())
            raise
    con = _catalog(root)
    try:
        pids = _pids(con)
        if case == "derive_stamp":
            where = [n for n, i in pids.items() if con.execute(
                "SELECT 1 FROM derive_stamps WHERE partition_id=? AND pass_name='r586'",
                (i,)).fetchone()]
            assert where == [_HOME], (
                f"stamp 'r586' in {', '.join(where) or 'no partition'}, want {_HOME}")
        if case == "forget":
            assert not _entity(con, pids[_HOME], "r586-target"), (
                f"r586-target still in {_HOME} (forget looked in "
                f"{(out.get('result') or {}).get('partition', _SESS)})")
        stray = _project_rows(con, pids[_SESS], proj)
        assert stray == [], f"{case}: {len(stray)} row(s) in {_SESS}, want 0: {stray}"
        if home is not None:
            missing = home(ctx, con, pids)
            assert missing is None, f"{case}: {missing}"
        _assert_cards_in_sessions(con, pids, cards)
    finally:
        con.close()


def test_the_yield_hands_the_lock_over_bound_to_home():
    """bug-586 T2 (spec `#red-table`, R3's pin): the session ingest alone, the gate never
    parked. Every time its yield releases `_store_lock`, the writer is bound to home `p586`,
    not to the job's `sessions-t`, so a hold that binds nothing cannot write into the session
    partition. Mutant: a yield that installs home but never reinstalls the holder's binding
    (T1's card rows then land in `p586`)."""
    base, proj, root, cards = _gate_tree()
    with HeldWriterDaemon(root, flush_s=3600, yield_gate=True, **_GATE_ENV) as hd:
        try:
            _call(root, "partition_add", {"name": _SESS})
            job = _start_session_ingest(root, cards)
            _wait_job_done(root, job)
            released = hd.released()
        except BaseException:
            print(hd.stderr_tail())
            raise
    assert released, "the session ingest never yielded the lock"
    assert set(released) == {_HOME}, (
        f"bound while the yield released the lock: {set(released) - {_HOME} or set(released)}"
        f", want {{{_HOME!r}}}")
    con = _catalog(root)
    try:
        _assert_cards_in_sessions(con, _pids(con), cards)
    finally:
        con.close()


# ---- 0930-B2 (L525; bsd-0930 #s2, #m1): no writer swap while a cooperative ingest job runs ------
#
# `_op_replica_merge` force-closes the writer and reopens a NEW Store; inside a session ingest's
# yield that left the job writing through the swapped-out Store (#m1) and the new writer bound to
# the job's partition after it (#s2). L525: every daemon op that replaces the writer Store is
# refused while a cooperative ingest job is registered (`_ingest_jobs` running), naming the job id.
#
# The census (`rg -n` over src/, 44f13f38): the writer Store object is replaced only by
# `Daemon._install_writer_store` (via `_reopen_writer`), `Daemon.serve_forever`'s open and
# defensive rebind, and `_bootstrap_rotation_if_needed` (with `_repair_missing_slot_locked`).
# The last three run at startup, before anything is served; `cli._inproc_daemon` sets `d.store`
# on a bare in-process Daemon. Of the `OPS` handlers only `replica_merge` reaches a reopen
# (`_reopen_writer_after_merge`, `_repair_missing_slot_locked`), on BOTH its paths: the real
# merge and the dry run (which closes the writer and reopens the prior slot). `replica_refresh`
# is a no-op since rotation was dropped; `replica_relink` / `replica_audit` and the repair ops
# keep the writer. So the cases are the op's two paths and the CLI users call.

_SWAP_CASES = {
    "replica_merge": ("op", {"dry_run": False}),
    "replica_merge-dry-run": ("op", {"dry_run": True}),
    "rmx replica merge": ("cli", ["replica", "merge", "--yes"]),
    "no-job": ("op", {"dry_run": False}),
}


def _refusal(resp: dict) -> "str | None":
    """The refusal text of a `replica_merge` reply, or None when it merged: the op may raise
    (`ok` false) or answer `{ok: false, error}`."""
    if not resp.get("ok"):
        return str(resp.get("error") or resp)
    res = resp.get("result") or {}
    return None if res.get("ok") else str(res.get("error") or res)


@pytest.mark.parametrize("case", list(_SWAP_CASES))
def test_a_writer_swap_is_refused_while_an_ingest_job_runs(case):
    """0930-B2 (L525): with a session ingest parked at its first yield (the job registered and
    running), `replica_merge` (real, dry run, and `rmx replica merge --yes`) is refused naming
    the job id: the op replies refused, the CLI exits non-zero with the id in its output. The
    writer Store is the same object at the park and after every yield; once the job ends
    `done`, the merge runs, and the job's card rows are in `sessions-t`. `no-job` is the
    control: with no job registered the merge is not refused (a refusal that always fires
    fails it). 44f13f38: nothing refuses; the merge waits on the parked job's lock and runs
    inside its yield, swapping the writer under the job (#m1)."""
    import threading as _th
    from refmatrix import daemon as dm
    from tests import task21_1_support as h

    kind, arg = _SWAP_CASES[case]
    base, proj, root, cards = _gate_tree()
    out: dict = {}

    def _during_the_job(hd) -> None:
        hd.park()
        job = _start_session_ingest(root, cards)
        wait_for(lambda: hd.parked() is not None or _job_status(root, job) != "running",
                 what="the session ingest to park at its first yield")
        assert hd.parked() is not None, (
            f"the job ended ({_job_status(root, job)}) without a yield to park")
        w0 = hd.writer()
        assert w0 is not None, "the parked yield recorded no writer"

        def _client():
            try:
                if kind == "op":
                    out["resp"] = dm.call(root, "replica_merge", arg, timeout=HANG_GUARD_S,
                                          retries=0)
                else:
                    out["cli"] = h.run_rmx(arg, root=root, cwd=proj, timeout=HANG_GUARD_S)
            except BaseException as exc:  # noqa: BLE001 — surfaced below
                out["error"] = exc

        t = _th.Thread(target=_client, daemon=True)
        t.start()
        wait_for(lambda: out or (hd.waiters() or 0) >= 1,
                 what=f"{case} to answer or to wait on the writer lock")
        hd.unpark()
        t.join(HANG_GUARD_S)
        assert not t.is_alive(), f"{case} did not return within {HANG_GUARD_S} s"
        assert "error" not in out, f"{case} failed: {out['error']!r}"
        if kind == "op":
            said = _refusal(out["resp"])
            assert said is not None, (
                f"{case} was not refused while ingest job {job} ran: {out['resp']}")
        else:
            r = out["cli"]
            said = r.stdout + r.stderr
            assert r.returncode != 0, (
                f"`rmx {' '.join(arg)}` exited 0 while ingest job {job} ran:\n{said}")
        assert job in said, f"{case}: the refusal does not name job {job}: {said}"
        _wait_job_done(root, job)
        moved = [w for w in hd.writers() if w != w0]
        assert not moved, (
            f"{case}: the writer Store was replaced during the job ({w0} -> {moved})")

    with HeldWriterDaemon(root, flush_s=3600, yield_gate=True, **_GATE_ENV) as hd:
        try:
            _call(root, "partition_add", {"name": _SESS})
            if case == "no-job":
                _wait_job_done(root, _start_session_ingest(root, cards))
            else:
                _during_the_job(hd)
            merged = _call(root, "replica_merge", {"dry_run": False})
            assert merged.get("ok") is True, (
                f"the merge with no ingest job running failed: {merged}")
        except BaseException:
            print(hd.stderr_tail())
            raise
    con = _catalog(root)
    try:
        _assert_cards_in_sessions(con, _pids(con), cards)
    finally:
        con.close()


# ---- T3: the guard (spec D3) -------------------------------------------------------------------
#
# Every function in daemon.py that references `_store_lock` binds its partition: it is
# `_daemon_bind`, the yield, or exempt for a stated reason. No code in daemon.py reads or sets
# the binding attributes; the binding moves only through the Store's API, and only the yield
# and `_read_with_fallback` call `binding()` / `rebind()`. The checker runs on planted sources
# too, so it is seen to fire.

_HOLDERS = frozenset({"_daemon_bind", "_partition_keeping_yield"})
_HOLD_EXEMPT = {
    "Daemon.__init__": "store open: creates the lock",
    "Daemon._reopen_writer": "store swap",
    "Daemon._run_pending_repair": "store open: boot repair before anything is served",
    "Daemon._bootstrap_rotation_if_needed": "store open: slot bootstrap",
    "Daemon._final_flush": "store close",
    "Daemon._drain_hook_writes": "hands the lock to hook_writes.drain, which binds each entry",
    "Daemon._start_periodic_flush": "flush_fragments writes each binding's bits under its id",
    # bsd-0930 #s3: it passes `args.partition` as given (None included), not "or home"; with
    # None the read is the binding the lock was freed with, home under R3 (586-green issue 1).
    "_op_ann_search": "hands the lock to recall.ann_search, which embeds and reranks outside "
                      "it; with no partition it reads the binding the lock was freed with",
}
_BINDING_ATTRS = frozenset({"_partition_name", "partition_name", "_partition_id"})
_BINDING_CALLERS = frozenset({"_partition_keeping_yield", "_read_with_fallback"})


def _qualified_defs(tree):
    """(qualname, node) for each top-level function and each class's method."""
    fn = (ast.FunctionDef, ast.AsyncFunctionDef)
    for node in tree.body:
        if isinstance(node, fn):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for m in node.body:
                if isinstance(m, fn):
                    yield f"{node.name}.{m.name}", m


def _binding_findings(source: str, exempt: dict) -> dict:
    """`holds`: functions referencing `_store_lock` that are neither a holder nor exempt (in
    source order); `stale`: exempt names that do not reference it; `access`: binding attribute
    loads/stores as `qualname:line`; `calls`: `.binding()` / `.rebind()` outside the yield and
    `_read_with_fallback`."""
    tree = ast.parse(source)
    lockers: list = []
    access: list = []
    calls: list = []
    for qn, node in _qualified_defs(tree):
        short = qn.rsplit(".", 1)[-1]
        if any(isinstance(n, ast.Attribute) and n.attr == "_store_lock"
               for n in ast.walk(node)):
            lockers.append(qn)
        for n in ast.walk(node):
            if isinstance(n, ast.Attribute) and n.attr in _BINDING_ATTRS:
                access.append(f"{qn}:{n.lineno}")
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("binding", "rebind") and short not in _BINDING_CALLERS):
                calls.append(f"{qn}:{n.lineno}")
    defined = {qn for qn, _ in _qualified_defs(tree)}
    # module-level binding access (outside any def) counts too
    in_defs = {id(n) for _, d in _qualified_defs(tree) for n in ast.walk(d)}
    for n in ast.walk(tree):
        if (isinstance(n, ast.Attribute) and n.attr in _BINDING_ATTRS
                and id(n) not in in_defs):
            access.append(f"<module>:{n.lineno}")
    holds = [qn for qn in lockers
             if qn.rsplit(".", 1)[-1] not in _HOLDERS and qn not in exempt]
    stale = [qn for qn in exempt if qn not in lockers or qn not in defined]
    return {"holds": holds, "stale": stale, "access": access, "calls": calls}


_PLANTED_HOLD = '''
def _op_planted(d, args):
    with d._store_lock:
        eid = d._st().upsert_entity(kind="doc", name=args["name"])
    return {"id": eid}
'''

_PLANTED_DEFAULT = '''
def _op_planted_default(d, args):
    part = args.get("partition") or d._st()._partition_name
    return {"partition": part}
'''

_PLANTED_STALE = '''
def _op_gone(d, args):
    return {}
'''


def _daemon_source() -> str:
    import refmatrix.daemon as dm
    return Path(dm.__file__).read_text(encoding="utf-8")


@pytest.mark.parametrize("case", ["holds", "binding-access", "planted-hold",
                                  "planted-default", "stale-exempt"])
def test_every_writer_lock_hold_binds_its_partition(case):
    """bug-586 T3 (spec D3, R2's pin): the guard over daemon.py's AST. `holds`: every function
    that references `_store_lock` is `_daemon_bind`, `_partition_keeping_yield` or exempt with
    its reason, and no exempt name is stale. `binding-access`: no `_partition_name`,
    `partition_name` or `_partition_id` attribute anywhere in daemon.py, and `binding()` /
    `rebind()` only in the yield and `_read_with_fallback`. The three planted cases prove the
    checker fails: an op holding the lock unbound is named, a default read off the binding is
    named, an exempt entry with no lock reference is named stale."""
    if case == "holds":
        f = _binding_findings(_daemon_source(), _HOLD_EXEMPT)
        assert not f["holds"] and not f["stale"], (
            f"{len(f['holds'])} writer-lock hold(s) outside _daemon_bind: "
            f"{', '.join(f['holds'])}"
            + (f"; stale exempt: {', '.join(f['stale'])}" if f["stale"] else ""))
    elif case == "binding-access":
        f = _binding_findings(_daemon_source(), _HOLD_EXEMPT)
        assert not f["access"] and not f["calls"], (
            f"{len(f['access'])} binding attribute access(es) in daemon.py, want 0"
            + (f"; binding()/rebind() outside the yield: {', '.join(f['calls'])}"
               if f["calls"] else "")
            + f"\n{', '.join(f['access'])}")
    elif case == "planted-hold":
        f = _binding_findings(_PLANTED_HOLD, {})
        assert f["holds"] == ["_op_planted"], f
    elif case == "planted-default":
        f = _binding_findings(_PLANTED_DEFAULT, {})
        assert [a.split(":")[0] for a in f["access"]] == ["_op_planted_default"], f
    else:
        f = _binding_findings(_PLANTED_HOLD, {"_op_planted": "planted", "_op_gone": "planted"})
        assert f["stale"] == ["_op_gone"] and f["holds"] == [], f
        f = _binding_findings(_PLANTED_STALE, {"_op_gone": "planted"})
        assert f["stale"] == ["_op_gone"], f


# ---- 0930-B2's class guard (green-0930r): no op swaps the writer during a cooperative ingest -----
#
# Two halves of one rule, over daemon.py's AST. (1) Every `OPS` handler that reaches a writer
# swap (a call to `_force_close_store`, `_reopen_writer`, `_install_writer_store`, an assignment
# to `.store`, or a function that does one of these without refusing) calls
# `_writer_swap_refusal`. (2) Every function that builds a `_partition_keeping_yield` holds the
# writer inside `with _cooperative_ingest(...)`, so the refusal can see it. The planted sources
# show each half fires.

_SWAP_PRIMITIVES = frozenset({"_force_close_store", "_reopen_writer", "_install_writer_store"})


def _called_names(node) -> set:
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                out.add(f.id)
            elif isinstance(f, ast.Attribute):
                out.add(f.attr)
    return out


def _assigns_store(node) -> bool:
    return any(isinstance(n, (ast.Assign, ast.AnnAssign))
               and any(isinstance(t, ast.Attribute) and t.attr == "store"
                       for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))
               for n in ast.walk(node))


def _ops_handlers(tree) -> set:
    for node in tree.body:
        target = (node.targets[0] if isinstance(node, ast.Assign) and node.targets
                  else getattr(node, "target", None))
        if isinstance(target, ast.Name) and target.id == "OPS" \
                and isinstance(node.value, ast.Dict):
            return {v.id for v in node.value.values if isinstance(v, ast.Name)}
    return set()


def _swap_findings(source: str) -> dict:
    """`unrefused`: OPS handlers reaching a swap without `_writer_swap_refusal`; `swappers`:
    OPS handlers reaching a swap at all (refusal ignored); `unmarked`: functions building
    `_partition_keeping_yield` outside `with _cooperative_ingest(...)`; `yielders`: all of
    those builders."""
    tree = ast.parse(source)
    defs = list(_qualified_defs(tree))
    calls = {qn: _called_names(n) for qn, n in defs}

    def _closure(cut: bool) -> set:
        swaps = set(_SWAP_PRIMITIVES) | {qn.rsplit(".", 1)[-1] for qn, n in defs
                                         if _assigns_store(n)}
        while True:
            grown = {qn.rsplit(".", 1)[-1] for qn, _ in defs
                     if calls[qn] & swaps
                     and not (cut and "_writer_swap_refusal" in calls[qn])}
            if grown <= swaps:
                return swaps
            swaps |= grown

    ops = _ops_handlers(tree)
    unrefused = sorted(ops & _closure(cut=True))
    swappers = sorted(ops & _closure(cut=False))
    yielders, unmarked = [], []
    for qn, node in defs:
        if "_partition_keeping_yield" not in calls[qn] or qn.endswith("_partition_keeping_yield"):
            continue
        yielders.append(qn)
        marked = any(isinstance(w, ast.With) and any(
            isinstance(i.context_expr, ast.Call)
            and isinstance(i.context_expr.func, ast.Name)
            and i.context_expr.func.id == "_cooperative_ingest" for i in w.items)
            for w in ast.walk(node))
        if not marked:
            unmarked.append(qn)
    return {"unrefused": unrefused, "swappers": swappers,
            "unmarked": unmarked, "yielders": yielders}


_PLANTED_SWAP = '''
def _reopen_after(d):
    d._reopen_writer("A")

def _op_planted_swap(d, args):
    with _daemon_bind(d):
        _reopen_after(d)
    return {}

def _op_planted_refusing(d, args):
    if _writer_swap_refusal(d, "planted"):
        return {"ok": False}
    _reopen_after(d)
    return {}

OPS = {"planted_swap": _op_planted_swap, "planted_refusing": _op_planted_refusing}
'''

_PLANTED_YIELD = '''
def _op_planted_ingest(d, args):
    _yield = _partition_keeping_yield(d, 0.0)
    with _daemon_bind(d, args.get("partition")):
        work(d._st(), yield_lock=_yield)

def _op_planted_ingest_marked(d, args):
    _yield = _partition_keeping_yield(d, 0.0)
    with _cooperative_ingest(d, "t", "planted"), _daemon_bind(d):
        work(d._st(), yield_lock=_yield)
'''


@pytest.mark.parametrize("case", ["census", "planted-swap", "planted-yield"])
def test_every_writer_swap_is_refused_during_a_cooperative_ingest(case):
    """0930-B2's class guard (green-0930r, L525): `census` over daemon.py: no `OPS` handler
    reaches a writer swap without `_writer_swap_refusal`, `replica_merge` is among the
    swappers (the census is not empty), and both cooperative ingest bodies (`_op_ingest_path`,
    `_run_ingest_gmd_body`) yield only inside `_cooperative_ingest`. `planted-swap`: an op
    that swaps through a helper without refusing is named, one that refuses is not.
    `planted-yield`: a yield builder outside `_cooperative_ingest` is named, one inside is
    not."""
    if case == "census":
        f = _swap_findings(_daemon_source())
        assert "_op_replica_merge" in f["swappers"], (
            f"the census found no swapping op (want _op_replica_merge): {f['swappers']}")
        assert not f["unrefused"], (
            f"op(s) that replace the writer Store without `_writer_swap_refusal`: "
            f"{f['unrefused']}")
        assert {"_op_ingest_path", "_run_ingest_gmd_body"} <= set(f["yielders"]), f
        assert not f["unmarked"], (
            f"cooperative ingest(s) yielding outside `_cooperative_ingest`: {f['unmarked']}")
    elif case == "planted-swap":
        f = _swap_findings(_PLANTED_SWAP)
        assert f["unrefused"] == ["_op_planted_swap"], f
        assert f["swappers"] == ["_op_planted_refusing", "_op_planted_swap"], f
    else:
        f = _swap_findings(_PLANTED_YIELD)
        assert f["unmarked"] == ["_op_planted_ingest"], f


# ---- bug-619: every class of the writer-swap refusal is planted and its route followed ---------
#
# PATTERN hint-route-not-followed `#class-fix-per-function`: `_writer_swap_refusal` prints only
# through `daemon.SWAP_REFUSAL_LINES`, and the cases are that table's classes (a class with no
# plant fails). Each class is planted on a real daemon parked at a yield: a session ingest job
# (`ingest-job`), or a synchronous `ingest_path` op that registers no job (`cooperative-ingest`).
# `replica_merge` is refused with the class's line; every `rmx` route in the line is run as
# printed and answers about the named ingest; once the ingest ends, the retry merges (the line's
# "retry when it ends" turns current).

_BULK_FILES = 450   # past `ingest_path`'s yield_every (200 units), so the synchronous op yields


def _plant_job(hd, root: Path, proj: Path, cards: Path):
    """A session ingest job parked at its first yield: (label, what, wait for its end)."""
    job = _start_session_ingest(root, cards)
    wait_for(lambda: hd.parked() is not None or _job_status(root, job) != "running",
             what="the session ingest to park at its first yield")
    assert hd.parked() is not None, f"the job ended ({_job_status(root, job)}) unparked"
    return job, None, lambda: _wait_job_done(root, job)


def _plant_sync_ingest(hd, root: Path, proj: Path, cards: Path):
    """`rmx ingest`'s synchronous op parked at a yield, no job registered: (None, what, wait)."""
    import threading as _th
    bulk = proj / "bulk"
    bulk.mkdir()
    for i in range(_BULK_FILES):
        (bulk / f"n{i}.md").write_text(f"# N{i}\n\nBulk note {i} for the yield.\n")
    out: dict = {}

    def _run():
        try:
            out["r"] = _call(root, "ingest_path", {"path": str(bulk), "source": "tree"})
        except BaseException as exc:  # noqa: BLE001 — surfaced by the wait below
            out["error"] = exc
    t = _th.Thread(target=_run, daemon=True)
    t.start()
    wait_for(lambda: hd.parked() is not None or not t.is_alive(),
             what="the synchronous ingest to park at a yield")
    assert hd.parked() is not None, f"the synchronous ingest ended without a yield: {out}"

    def _done():
        t.join(HANG_GUARD_S)
        assert not t.is_alive(), "the synchronous ingest did not end"
        assert "error" not in out, f"the synchronous ingest failed: {out['error']!r}"
    return None, f"the ingest of {bulk.resolve()}", _done


_SWAP_PLANTS = {"ingest-job": _plant_job, "cooperative-ingest": _plant_sync_ingest}


def _line_pattern(template: str) -> "re.Pattern":
    """A table line as a regex: each `{field}` a named group. A label is one token; any other
    field starts on a non-space and holds no `;` (the refusal joins its busy lines with `; `), so
    the leftmost match is the line itself, not the refusal's preamble."""
    import re
    import string
    rx = ""
    for lit, field, _spec, _conv in string.Formatter().parse(template):
        rx += re.escape(lit)
        if field is not None:
            rx += (f"(?P={field})" if f"(?P<{field}>" in rx
                   else f"(?P<{field}>[^\\s()`;]+)" if field == "label"
                   else f"(?P<{field}>[^;\\s][^;]*?)")
    return re.compile(rx)


@pytest.mark.parametrize("cls", ["ingest-job", "cooperative-ingest"])
def test_every_swap_refusal_hint_works(cls):
    """bug-619: the refusal's class `cls` is planted on a real daemon; `replica_merge` is refused
    with exactly the table's line; each `rmx` route in the line, run as printed, exits 0 naming
    the ingest; the retry after the ingest ends merges."""
    import re
    from refmatrix import daemon as dm
    from refmatrix.daemon import SWAP_REFUSAL_LINES
    from tests import task21_1_support as h

    assert set(_SWAP_PLANTS) == set(SWAP_REFUSAL_LINES), (
        f"a refusal class with no plant, or a plant with no class: "
        f"{sorted(set(_SWAP_PLANTS) ^ set(SWAP_REFUSAL_LINES))}")
    base, proj, root, cards = _gate_tree()
    with HeldWriterDaemon(root, flush_s=3600, yield_gate=True, **_GATE_ENV) as hd:
        try:
            _call(root, "partition_add", {"name": _SESS})
            hd.park()
            label, what, wait_done = _SWAP_PLANTS[cls](hd, root, proj, cards)
            said = _refusal(dm.call(root, "replica_merge", {"dry_run": False},
                                    timeout=HANG_GUARD_S, retries=0))
            assert said is not None, f"{cls}: replica_merge was not refused"
            m = _line_pattern(SWAP_REFUSAL_LINES[cls]).search(said)
            assert m, f"{cls}: the refusal does not print the table's line: {said}"
            if label is not None:
                assert m.group("label") == label, (m.group("label"), label)
            if what is not None:
                assert m.group("what") == what, (m.group("what"), what)
            label = m.group("label")
            for route in re.findall(r"`(rmx [^`]+)`", m.group(0)):
                r = h.run_rmx(route.split()[1:], root=root, cwd=proj, timeout=HANG_GUARD_S)
                assert r.returncode == 0, f"`{route}` exited {r.returncode}: {r.stderr[-800:]}"
                assert label in r.stdout + r.stderr, f"`{route}` does not name {label}: {r.stdout}"
            hd.unpark()
            wait_done()
            merged = _call(root, "replica_merge", {"dry_run": False})
            assert merged.get("ok") is True, f"{cls}: the retry after the ingest ended: {merged}"
        except BaseException:
            print(hd.stderr_tail())
            raise
