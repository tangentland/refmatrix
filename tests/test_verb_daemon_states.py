"""Verbs and their CLI twins against busy, held, absent and refused daemons: busy is not absent, one
bound per verb, typed transport errors (plan-3 r1-r7, tasks 3.5 and 3.6).

Folded 2026-11-30 (build-1j4, POP row 1j part 4) from 9 round, bug and task files; each
section below the first is headed by the file it came from.

ch-bsd plan-3 r1 remediation: #sk-4 one 'which rows' (dense payload +
row annotation + recent/widen helper shared with the CLI fallback), #sk-5 a
named include_session divergence, #sk-7 warnings instead of silent swallows,
#meh-9 descriptions + no dead transport prop, #meh-10 no redundant ping."""
from __future__ import annotations

import json
import shutil
import tempfile
import time
from pathlib import Path

import pytest
from click.testing import CliRunner

from refmatrix import cli as cli_mod
from refmatrix import daemon as daemon_mod
from refmatrix import verbs
from refmatrix.cli import main as cli_main
from refmatrix.store import Store
from tests.test_verbs_memory_recall import _spawn, DAY
import os
from refmatrix import hub as hub_mod
from tests.test_hook_install_and_promote import _SilentDaemon
from tests.test_verbs_migrated import _MiniHub, home
from tests.test_hook_install_and_promote import _PingOnlyDaemon
import inspect
import click
from refmatrix import daemon as dm
from refmatrix import handoff
from tests.timing import assert_one_deadline, record_transport
from refmatrix import discovery, search
import socket
import rmx_sandbox
import contextlib
import signal
import subprocess
from tests import transport_guard as _tg


# The read budget, test-sized (CLAUDE.md #test-discipline rule 6; build-1j4, 2026-11-30). A held
# daemon never answers, so a test against one waits out the whole `verbs.MEMORY_READ_BUDGET_S`
# (10 s). Every test that takes this fixture asserts the MECHANISM (`assert_one_deadline`, or
# `<= verbs.MEMORY_READ_BUDGET_S` on what reached the transport), read at assert time, so it holds
# at any budget and still fails a fixed or per-call timeout; the three plan-3 r6 tests keep their
# absolute bounds (< 20 s, < 36 s against the 90 s and 180 s they caught). ONE test keeps the real
# 10 s:
# test_list_and_search_twins_reach_the_replica_within_the_budget_on_a_held_writer. The tests
# that bound wall time with a fixed slack (`elapsed < budget + 3.0`) keep the real budget too: a
# smaller budget would let their defect (a probe spent twice) fit inside the slack. So does
# test_read_twins_on_a_held_writer_without_a_replica_never_say_reading_the_replica: its partition
# probe is capped at min(5 s, budget) and the read then gets a floor, so under a 5 s budget the
# two timeouts sum past it by design (full-1j4: 2.42 s against 2 s).
SHORT_READ_BUDGET_S = 2.0


@pytest.fixture
def short_read_budget(monkeypatch):
    monkeypatch.setattr(verbs, "MEMORY_READ_BUDGET_S", SHORT_READ_BUDGET_S)
    return SHORT_READ_BUDGET_S


# ---- #sk-4 shared row selection ---------------------------------------------

def test_recent_rows_helper_overfetches_filters_and_widens():
    calls = []

    def fetch(since_seconds, limit):
        calls.append((since_seconds, limit))
        if since_seconds is not None:
            return []
        return [{"name": "d", "mtype": "session/digest"}, {"name": "a", "mtype": "note"}]
    rows, widened = verbs.recent_rows(fetch, k=1, patterns=["session/*"],
                                      since_seconds=7 * DAY, widen_if_empty=True)
    assert widened is True and [r["name"] for r in rows] == ["a"]
    assert calls == [(7 * DAY, 10), (None, 10)]          # ×10 over-fetch when filtering
    rows, widened = verbs.recent_rows(fetch, k=1, patterns=[], since_seconds=7 * DAY,
                                      widen_if_empty=False)
    assert rows == [] and widened is False


def test_annotate_hit_puts_score_distance_fused_on_the_row():
    m = verbs.annotate_hit({"name": "x"}, {"distance": 0.0})
    assert m["score"] == pytest.approx(1.0) and m["distance"] == 0.0 and m["fused"] is False
    f = verbs.annotate_hit({"name": "y"}, {"score": 0.3, "fused": True})
    assert f["score"] == 0.3 and f["fused"] is True


def test_verb_dense_rows_carry_the_annotation(monkeypatch, tmp_path):
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)

    def call(root, op, args=None, **kw):
        if op == "partition_list":
            return {"ok": True, "result": {"rows": []}}
        if op == "memory_recall":
            return {"ok": True, "result": {"hits": [{"id": 1, "distance": 0.0}]}}
        if op == "memory_get":
            return {"ok": True, "result": {"memory": {"id": 1, "name": "m", "mtype": "note"}}}
        return {"ok": False, "error": op}
    monkeypatch.setattr(daemon_mod, "call", call)
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda root: "p")
    out = verbs.memory_recall(tmp_path, query="q")
    assert out["memories"][0]["score"] == pytest.approx(1.0)
    # Task 25.1 R5 (2026-11-13 contract update): "the verb's `warnings` name which leg and
    # which embedder served". A clean daemon answer carries exactly that one line and no
    # degrade warning (the original intent of `== []`).
    assert out["memories"][0]["fused"] is False and out["warnings"] == [
        "recall leg: daemon RPC (the daemon's embedder and rerank default)"], out["warnings"]


def test_cli_dense_path_builds_its_payload_through_the_verb_helper(monkeypatch, tmp_path):
    root = tmp_path / ".refmatrix"; root.mkdir()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setenv("RMX_RECALL_REPLICA_FIRST", "0")
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: True)
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda root: "p")
    real = verbs.payload_memory_recall
    built = []
    monkeypatch.setattr(verbs, "payload_memory_recall",
                        lambda *a, **kw: built.append(real(*a, **kw)) or built[-1])
    sent = []

    def call(root, op, args=None, **kw):
        sent.append((op, args))
        if op == "partition_list":
            return {"ok": True, "result": {"rows": []}}
        if op == "memory_recall":
            return {"ok": True, "result": {"hits": [{"id": 1, "distance": 0.0}]}}
        if op == "memory_get":
            return {"ok": True, "result": {"memory": {"id": 1, "name": "m", "mtype": "note",
                                                      "tags": [], "metadata": {}, "content": "c"}}}
        return {"ok": False, "error": op}
    monkeypatch.setattr(daemon_mod, "call", call)
    r = CliRunner().invoke(cli_main, ["memory", "recall", "hello", "--json", "-k", "3"],
                                           catch_exceptions=False)
    assert r.exit_code == 0, r.output + (r.stderr or "")
    assert built and built[0]["query"] == "hello"
    op_args = dict(sent)["memory_recall"]
    for k, v in built[0].items():
        assert op_args[k] == v
    rows = json.loads(r.stdout)
    assert rows[0]["score"] == pytest.approx(1.0) and rows[0]["fused"] is False


@pytest.fixture
def old_store():
    """A store whose newest memory is 8d old, NO daemon: the CLI must degrade
    to the reader and still widen (#sk-4: the fallback was a second untested
    implementation of the rule)."""
    base = Path(tempfile.mkdtemp(prefix="rmxo-"))
    root = base / "proj" / ".refmatrix"; root.parent.mkdir()
    s = Store(root); s.init()
    now = time.time()
    for name, age in (("fresh", 8 * DAY), ("old", 10 * DAY)):
        s.add_memory(name=name, content=name, mtype="project")
        s._connect().execute("UPDATE entities SET created_at=? WHERE name=? AND kind='memory'",
                             [now - age, name])
    s.close()
    yield root
    shutil.rmtree(base, ignore_errors=True)


def test_cli_session_start_widens_with_the_daemon_down(old_store, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: old_store)
    assert not daemon_mod.ping(old_store)
    r = CliRunner().invoke(cli_main, ["memory", "recall", "--session-start", "-k", "5", "--json"],
                                           catch_exceptions=False)
    assert r.exit_code == 0, r.output + (r.stderr or "")
    assert [m["name"] for m in json.loads(r.stdout)] == ["fresh", "old"]
    assert "widened" in (r.stderr or "")
    assert "reading the replica" in (r.stderr or "")


# ---- #sk-5 the divergence is a named parameter -----------------------------

@pytest.fixture
def live():
    base, root = _spawn(1 * DAY)
    yield root
    daemon_mod.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


def test_cli_recent_passes_include_session_explicitly(live, monkeypatch):
    """`rmx memory recall --recent` shows session cards (operator affordance);
    it says so by passing include_session=True, not by an empty exclude list."""
    monkeypatch.setattr(cli_mod, "_root", lambda: live)
    seen = []
    real = verbs.memory_recall
    monkeypatch.setattr(verbs, "memory_recall",
                        lambda root, **kw: seen.append(kw) or real(root, **kw))
    r = CliRunner().invoke(cli_main, ["memory", "recall", "--recent", "--json"],
                                           catch_exceptions=False)
    assert r.exit_code == 0, r.output + (r.stderr or "")
    assert seen[0]["include_session"] is True and seen[0].get("exclude_mtype") is None
    assert "digest" in [m["name"] for m in json.loads(r.stdout)]
    seen.clear()
    r = CliRunner().invoke(cli_main, ["memory", "recall", "--session-start", "--json"],
                                           catch_exceptions=False)
    assert seen[0]["include_session"] is False
    assert "digest" not in [m["name"] for m in json.loads(r.stdout)]


# ---- #sk-7 warnings, not silence --------------------------------------------

def test_global_failure_surfaces_as_a_warning(live, monkeypatch):
    monkeypatch.setattr("refmatrix.hub.global_store_root", lambda: live)  # exists → tries the hub
    def boom(*a, **kw):
        raise OSError("hub socket refused")
    monkeypatch.setattr("refmatrix.hub.global_call", boom)
    out = verbs.memory_recall(live, recent=True, scope="both", k=5)
    assert [m["name"] for m in out["memories"]] == ["fresh", "old", "older"]
    assert out["warnings"] and "global" in out["warnings"][0] and "hub socket refused" in out["warnings"][0]


def test_cli_prints_verb_warnings_on_stderr(live, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: live)
    monkeypatch.setattr("refmatrix.hub.global_store_root", lambda: live)
    def boom(*a, **kw):
        raise OSError("hub socket refused")
    monkeypatch.setattr("refmatrix.hub.global_call", boom)
    r = CliRunner().invoke(cli_main, ["memory", "recall", "--recent", "--scope", "both", "--json"],
                                           catch_exceptions=False)
    assert r.exit_code == 0
    assert json.loads(r.stdout)
    assert "warning" in (r.stderr or "") and "hub socket refused" in (r.stderr or "")


def test_context_failure_is_named_on_the_row(live, monkeypatch):
    real_call = daemon_mod.call
    def call(root, op, args=None, **kw):
        if op == "context":
            raise OSError("context op blew up")
        return real_call(root, op, args, **kw)
    monkeypatch.setattr(daemon_mod, "call", call)
    out = verbs.memory_recall(live, recent=True, k=1, degree=1)
    row = out["memories"][0]
    assert row.get("context") is None and "context op blew up" in row["context_error"]
    assert any("context op blew up" in w for w in out["warnings"])


# ---- #meh-9 / #meh-10 schema hygiene -----------------------------------------

def test_recall_schema_documents_its_knobs_and_its_session():
    props = verbs.VERBS["rmx_memory_recall"].schema["properties"]
    assert "session/*" in props["exclude_mtype"]["description"]
    assert props["k"].get("description")
    # 24.2a R2/R9 (L421 (7)): `session` is live on recall now, no longer a dead prop.
    assert "session" in props
    assert "session" in verbs.VERBS["rmx_focus"].schema["properties"]
    assert props["root"].get("description") and props["project"].get("description")


def test_verb_defaults_match_the_cli_k():
    assert verbs.VERBS["rmx_memory_recall"].defaults["k"] == 10
    assert verbs.VERBS["rmx_memory_recall"].defaults["query"] is None


def test_dense_path_pings_once(monkeypatch, tmp_path):
    pings = []
    monkeypatch.setattr(daemon_mod, "ping", lambda root, **kw: pings.append(1) or True)
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda root: "p")

    def call(root, op, args=None, **kw):
        if op == "memory_recall":
            return {"ok": True, "result": {"hits": []}}
        return {"ok": True, "result": {"rows": []}}
    monkeypatch.setattr(daemon_mod, "call", call)
    verbs.memory_recall(tmp_path, query="q")
    # memory_partition pings once (legacy partition probe) + _call pings once
    assert len(pings) == 2


# ---- folded from test_plan3_remedy_r2.py: ch-bsd plan-3 r2 remediation: #b-1 the hub boundary never swallows 

# ---- #b-1 hub boundary -------------------------------------------------------

class _QueuesHub(_MiniHub):
    """The bus shim plus a `queues` op served from canned rows."""
    rows = [{"project": "p", "root": "/r", "daemon_up": True, "stale_files": 2}]

    def _gather_queues(self):
        return list(self.rows)

    def _serve(self):  # allow the queues op through the bus-only gate
        import json as _json, socket as _socket
        while not self._stop:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            try:
                buf = b""
                while not buf.endswith(b"\n"):
                    chunk = conn.recv(65536)
                    if not chunk:
                        break
                    buf += chunk
                req = _json.loads(buf.decode()) if buf else {}
                op, args = req.get("op"), req.get("args") or {}
                if op == "ping":
                    resp = {"ok": True, "result": {"pid": os.getpid(), "port": 0}}
                elif op == "queues":
                    resp = {"ok": True, "result": self._hub.Hub._op_queues(self, args)}
                else:
                    h = getattr(self._hub.Hub, f"_op_{op}", None)
                    if h is None or not str(op).startswith("bus_"):
                        resp = {"ok": False, "error": f"unknown op {op}"}
                    else:
                        try:
                            resp = {"ok": True, "result": h(self, args)}
                        except Exception as e:  # noqa: BLE001
                            resp = {"ok": False, "error": str(e)}
                conn.sendall((_json.dumps(resp) + "\n").encode())
            finally:
                conn.close()


@pytest.fixture
def qhub(home):
    h = _QueuesHub()
    assert hub_mod.is_running()
    yield h
    h.close()


def test_hub_rpc_raises_on_ok_false_and_on_a_dead_socket(qhub, tmp_path, monkeypatch):
    with pytest.raises(verbs.VerbError, match="unknown op"):
        verbs._hub_rpc("no_such_op", {})
    def boom(op, args=None, **kw):
        raise TimeoutError("timed out")
    monkeypatch.setattr(hub_mod, "is_running", lambda: True)
    monkeypatch.setattr(hub_mod, "rpc", boom)
    with pytest.raises(verbs.VerbError, match="timed out"):
        verbs._hub_rpc("bus_channels")
    with pytest.raises(verbs.VerbError, match="timed out"):
        verbs.queues(tmp_path)


def test_queues_positive_path_on_a_real_socket(qhub, tmp_path):
    out = verbs.queues(tmp_path)
    assert out["queues"][0]["project"] == "p" and out["queues"][0]["stale_files"] == 2


def test_bus_pub_reports_a_hub_refusal_instead_of_a_keyerror(tmp_path, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    monkeypatch.setattr(hub_mod, "is_running", lambda: True)
    monkeypatch.setattr(hub_mod, "rpc", lambda op, args=None, **kw: {"ok": False, "error": "bus refused: boom"})
    r = CliRunner().invoke(cli_main, ["bus", "pub", "global:t", "hi"])
    assert r.exit_code != 0
    assert "boom" in r.output and "Traceback" not in r.output and "KeyError" not in r.output


# ---- #b-2 busy is not absent --------------------------------------------------

@pytest.fixture
def silent():
    d = _SilentDaemon()
    yield d
    d.close()


def test_verb_call_distinguishes_busy_from_absent(silent, tmp_path):
    with pytest.raises(verbs.VerbBusyError) as ei:
        verbs.ingest_status(silent.root)
    assert f"pid={silent.pid}" in str(ei.value) and "busy" in str(ei.value)   # the lookalike child, not pytest
    assert isinstance(ei.value, verbs.VerbError)
    absent = tmp_path / "none" / ".refmatrix"; absent.mkdir(parents=True)
    with pytest.raises(verbs.VerbAbsentError, match="not running"):
        verbs.ingest_status(absent)


def test_memory_add_bootstrap_fallback_never_fires_on_a_busy_daemon(silent, monkeypatch):
    """The in-process fallback exists for a store with NO daemon; on a busy
    one it would open the active slot under the writer."""
    monkeypatch.setattr(cli_mod, "_root", lambda: silent.root)
    r = CliRunner().invoke(cli_main, ["memory", "add", "n", "-c", "body"])
    assert r.exit_code != 0
    assert "busy" in r.output and "not running" not in r.output
    assert not list(silent.root.glob("catalog*.duckdb")), "fallback opened the store"
    from refmatrix import mcp
    out = mcp._t_memory_add({"name": "n", "content": "c", "root": str(silent.root.parent)})
    assert "busy" in out.get("error", "")
    assert not list(silent.root.glob("catalog*.duckdb"))


def test_cli_twins_report_busy_by_type_not_by_string(silent, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: silent.root)
    for argv in (["ingest-status"], ["memory", "get", "x"], ["memory", "recall", "--recent", "--json"]):
        r = CliRunner().invoke(cli_main, argv)
        assert r.exit_code != 0, argv
        assert "busy" in (r.output + (r.stderr or "")), (argv, r.output)


def test_federated_search_names_a_busy_store_instead_of_dropping_it(silent, monkeypatch):
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [silent.root])
    out = verbs.locate(silent.root, file="x.md")
    assert out["results"] == []
    assert out["skipped"] and "busy" in out["skipped"][0]["reason"]
    out2 = verbs.where(silent.root, "x")
    assert out2["skipped"] and "busy" in out2["skipped"][0]["reason"]


# ---- #s-3 rmx_focus carries what the CLI renders ---------------------------------

def test_focus_verb_returns_dialogue_milestones_and_line_refs(tmp_path):
    from refmatrix import stm as stm_mod
    root = tmp_path / ".refmatrix"; root.mkdir()
    s = stm_mod.Stm(root, "s9")
    s.record("input", "fix the parser in cli.py")
    s.record("git", "commit abc: fix parser")
    s.record("say", "done, parser fixed")
    out = verbs.focus(root, top=5, session="s9")
    assert [d["kind"] for d in out["dialogue"]] == ["input", "say"]
    assert out["dialogue"][0]["line"] == 1 and out["dialogue"][1]["line"] == 3
    assert out["milestones"] == [{"line": 2, "terse": "commit abc: fix parser"}]
    assert out["events_total"] == 3
    assert isinstance(out["last_line"], dict)


# ---- folded from test_plan3_remedy_r3.py: ch-bsd plan-3 r3 remediation: #b-1 the promote-digest write path never 

@pytest.fixture
def silent_plan3_remedy_r3():
    d = _SilentDaemon(); yield d; d.close()


@pytest.fixture
def pingonly():
    d = _PingOnlyDaemon(); yield d; d.close()


# ---- #b-1 promote never opens the slot under a busy daemon ---------------------

def test_promote_digest_queues_on_a_busy_daemon_and_never_opens_the_store(silent_plan3_remedy_r3):
    """#b-1: under a busy daemon the promote never opens the writer slot, and the handoff is
    written.

    Was `test_promote_digest_reports_busy_and_never_opens_the_store`. task-hook-writes-queue
    (L212, 2026-11-24; R11.4-R11.5, AC-8) reversed its busy half: the save-state promote is
    best-effort, its handoff file is already on disk and the subject filing rides in the
    entry, so a busy daemon QUEUES the digest (the busy probe enqueues without a dial).
    `_promote_digest` returns `{"queued": <name>, "name": <name>, "note": QUEUED_WRITE_MSG}`
    with no `error`, and `verbs.save_state` RETURNS (no `SaveStateIncompleteError`: bug-212 r5 /
    L95's raise is for a promote that FAILED, and a queued one did not). The two protections
    this test exists for stand: the writer slot is never opened (no `catalog*.duckdb`
    appears) and the handoff file is written. Each call leaves its own spool entry."""
    from refmatrix import handoff, stm as stm_mod
    from tests.held_writer import spool_files
    name = "focus_summary_s1"
    note = verbs.QUEUED_WRITE_MSG.format(name=name) if hasattr(verbs, "QUEUED_WRITE_MSG") \
        else None
    s = stm_mod.Stm(silent_plan3_remedy_r3.root, "s1"); s.record("input", "hi")
    out = handoff._promote_digest(silent_plan3_remedy_r3.root, s)
    assert not out.get("error"), f"a busy daemon must queue the promote, not fail it: {out}"
    assert (out.get("queued"), out.get("name"), out.get("note")) == (name, name, note), out
    assert not list(silent_plan3_remedy_r3.root.glob("catalog*.duckdb")), "opened the writer slot under a busy daemon"
    res = verbs.save_state(silent_plan3_remedy_r3.root, session="s1", memory_dir=str(silent_plan3_remedy_r3.base / "mem"),
                           lint=False, sync=False)
    promoted = res.get("promoted") or {}
    assert not promoted.get("error") and promoted.get("queued") == name, res
    assert Path(res["target"]).is_file(), f"the handoff was not written: {res.get('target')}"
    assert not list(silent_plan3_remedy_r3.root.glob("catalog*.duckdb"))
    assert len(spool_files(silent_plan3_remedy_r3.root)) == 2, spool_files(silent_plan3_remedy_r3.root)


# ---- #b-2 skipped stores reach the operator ------------------------------------

def test_locate_cli_prints_skipped_stores(silent_plan3_remedy_r3, monkeypatch):
    monkeypatch.setattr(cli_mod, "_root", lambda: silent_plan3_remedy_r3.root)
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [silent_plan3_remedy_r3.root])
    r = CliRunner().invoke(cli_main, ["locate", "x.md"])
    assert r.exit_code == 0, r.output
    assert "no matches" in r.output and "1 store" in r.output and "skipped" in r.output
    assert "busy" in (r.stderr or "") and "skipped" in (r.stderr or "")


def test_federated_query_and_concept_carry_skipped(silent_plan3_remedy_r3, monkeypatch):
    from refmatrix import search
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [silent_plan3_remedy_r3.root])
    out = search.federated_query("mentions:x")
    assert out["projects"] == [] and out["skipped"] and "busy" in out["skipped"][0]["reason"]
    out2 = search.federated_concept("x")
    assert out2["projects"] == [] and out2["skipped"] and "busy" in out2["skipped"][0]["reason"]
    out3 = verbs.search(silent_plan3_remedy_r3.root, "mentions:x")
    assert out3["skipped"]


# ---- #s-3 / #s-4 the last bare pings classify; a socket timeout is busy --------

def test_memory_partition_raises_busy_and_defaults_on_absent(silent_plan3_remedy_r3, tmp_path):
    with pytest.raises(verbs.VerbBusyError):
        verbs.memory_partition(silent_plan3_remedy_r3.root)
    absent = tmp_path / "proj" / ".refmatrix"; absent.mkdir(parents=True)
    assert verbs.memory_partition(absent) == "proj"


def test_attach_context_names_busy(silent_plan3_remedy_r3):
    w: list = []
    rows = verbs.attach_context(silent_plan3_remedy_r3.root, [{"name": "x"}], 1, None, w,
                                timeout=120.0)  # R13: the old default, now required
    assert rows[0].get("context") is None
    assert w and "busy" in w[0]


def test_socket_timeout_on_an_op_is_busy(pingonly):
    with pytest.raises(verbs.VerbBusyError, match="ingest_gmd_status"):
        verbs.ingest_status(pingonly.root)


def test_promote_action_goes_through_the_typed_wrappers(tmp_path, monkeypatch):
    monkeypatch.setattr("refmatrix.discovery.daemon_status", lambda r, **kw: {"up": True, "busy": False, "pid": 1})
    monkeypatch.setattr("refmatrix.discovery.store_name", lambda r: "p")
    monkeypatch.setattr(daemon_mod, "ping", lambda r, **kw: True)
    monkeypatch.setattr(daemon_mod, "call", lambda r, op, args=None, **kw:
                        {"ok": True, "result": {"rows": []}} if op == "partition_list"
                        else {"ok": False, "error": "no such memory"})
    with pytest.raises(verbs.VerbError, match="no such memory"):
        verbs.memory(tmp_path, action="promote", name="m")
    monkeypatch.setattr(daemon_mod, "call", lambda r, op, args=None, **kw:
                        {"ok": True, "result": {"rows": []}} if op == "partition_list"
                        else {"ok": True, "result": {"memory": {"name": "m", "content": "c", "tags": []}}})
    def boom(*a, **kw):
        raise OSError("hub down")
    monkeypatch.setattr(hub_mod, "global_call", boom)
    with pytest.raises(verbs.VerbError, match="hub down"):
        verbs.memory(tmp_path, action="promote", name="m")


# ---- #m-5 reads fall through to the lock-free reader on busy, loudly ----------

def test_memory_get_reads_the_replica_when_the_daemon_is_busy(silent_plan3_remedy_r3, monkeypatch):
    s = Store(silent_plan3_remedy_r3.root); s.init()
    s.add_memory(name="r1", content="from the reader", mtype="note"); s.close()
    monkeypatch.setattr(cli_mod, "_root", lambda: silent_plan3_remedy_r3.root)
    r = CliRunner().invoke(cli_main, ["memory", "get", "r1"])
    assert r.exit_code == 0, r.output + (r.stderr or "")
    assert "from the reader" in r.output
    assert "busy" in (r.stderr or "") and "replica" in (r.stderr or "")


def test_memory_recall_recent_reads_the_replica_when_the_daemon_is_busy(silent_plan3_remedy_r3, monkeypatch):
    import json
    s = Store(silent_plan3_remedy_r3.root); s.init()
    s.add_memory(name="r2", content="recent", mtype="note"); s.close()
    monkeypatch.setattr(cli_mod, "_root", lambda: silent_plan3_remedy_r3.root)
    r = CliRunner().invoke(cli_main, ["memory", "recall", "--recent", "--json", "--timeout", "1"])
    assert r.exit_code == 0, r.output + (r.stderr or "")
    assert [m["name"] for m in json.loads(r.stdout)] == ["r2"]
    assert "busy" in (r.stderr or "") and "replica" in (r.stderr or "")


# ---- the hub's queue row says busy, not down -------------------------------------

def test_gather_queues_marks_a_busy_daemon_busy(silent_plan3_remedy_r3, monkeypatch):
    monkeypatch.setattr("refmatrix.discovery.discover_roots", lambda: [silent_plan3_remedy_r3.root])
    hub = hub_mod.Hub.__new__(hub_mod.Hub)
    rows = hub_mod.Hub._gather_queues(hub)
    assert rows[0]["daemon_up"] is False and rows[0]["daemon_busy"] is True
    assert rows[0].get("identity") == "unknown"
    monkeypatch.setattr(cli_mod, "_root", lambda: silent_plan3_remedy_r3.root)
    monkeypatch.setattr(verbs, "queues", lambda root: {"queues": rows})
    r = CliRunner().invoke(cli_main, ["hub", "queues"])
    assert "busy" in r.output


# ---- folded from test_plan3_remedy_r4.py: bsd-plan3-r4 remedy (round 5 of plan 3): every read and write verb against 

# `verbs.memory_partition` probes the daemon once with `min(10.0, timeout)` (bsd-plan3-r4 #b-2).
PARTITION_PROBE_CAP_S = 10.0

GMD_ROW = {"name": "held_row", "content": "a row the replica can serve", "mtype": "note"}


@pytest.fixture
def held():
    """Seeded store + a daemon that answers ping and stalls every op."""
    d = _PingOnlyDaemon(seeded=True)
    try:
        yield d
    finally:
        d.close()


def _snapshot(root: Path) -> None:
    """Write the lock-free read replica the way the daemon does, with one
    memory row in the project's default partition (the partition the CLI
    falls back to when the held writer stalls `partition_list`)."""
    from refmatrix.store import default_partition_name
    s = Store(root); s.init()
    with s.with_partition(default_partition_name(root)):
        s.add_memory(name=GMD_ROW["name"], content=GMD_ROW["content"], mtype=GMD_ROW["mtype"])
    d = dm.Daemon(root); d.store = s; d._log = lambda msg: None
    d._snapshot_catalog(force=True)
    s.close()


# ---- #b-1 recall-state --------------------------------------------------------------

def test_recall_state_reports_a_busy_daemon_as_busy_not_stale(tmp_path, monkeypatch):
    d = _SilentDaemon(seeded=True)
    try:
        memdir = tmp_path / "mem"; memdir.mkdir()
        monkeypatch.setenv("RMX_SESSION", "s1")
        rep = verbs.recall_state(d.root, memory_dir=str(memdir))
        assert rep["daemon"]["busy"] is True and rep["daemon"]["running"] is False
        assert rep["daemon"]["pid"] == d.pid
        assert not any("stale" in a for a in rep["anomalies"]), rep["anomalies"]
        assert any("busy" in a for a in rep["anomalies"]), rep["anomalies"]
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        r = CliRunner().invoke(cli_mod.main, ["recall-state", "--memory-dir", str(memdir)])
        assert "busy pid" in r.output and "stale" not in r.output, r.output
    finally:
        d.close()


def test_recall_state_still_says_stale_for_a_dead_pid(tmp_path, monkeypatch):
    base = Path("/tmp") / f"rmxrs-{time.time_ns()}"
    root = base / ".refmatrix"; root.mkdir(parents=True)
    try:
        dm.pid_path(root).write_text("999999")
        memdir = tmp_path / "mem"; memdir.mkdir()
        monkeypatch.setenv("RMX_SESSION", "s1")
        rep = verbs.recall_state(root, memory_dir=str(memdir))
        assert rep["daemon"]["busy"] is False and rep["daemon"]["running"] is False
        assert any("stale" in a for a in rep["anomalies"]), rep["anomalies"]
    finally:
        shutil.rmtree(base, ignore_errors=True)


# ---- #b-2 read budgets on a held writer ---------------------------------------------

def test_memory_get_verb_is_bounded_on_a_held_writer(held, monkeypatch, short_read_budget):
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 16.0` is replaced by the mechanism:
    # the held daemon's calls are one attempt each, inside the read budget as one deadline.
    calls = record_transport(monkeypatch, dm)
    with pytest.raises(verbs.VerbBusyError):
        verbs.memory(held.root, action="get", name="x")
    assert_one_deadline(calls, budget=verbs.MEMORY_READ_BUDGET_S, root=held.root,
                        what="the read verb must give up within its budget")


def test_mcp_recall_default_timeout_is_bounded_on_a_held_writer(held, monkeypatch):
    assert inspect.signature(verbs.memory_recall).parameters["timeout"].default == 30.0
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 36.0` is replaced by the mechanism:
    # the default 30 s is one deadline across the held daemon's calls, one attempt each.
    calls = record_transport(monkeypatch, dm)
    with pytest.raises(verbs.VerbBusyError):
        verbs.memory_recall(held.root, recent=True)
    assert_one_deadline(calls, budget=30.0, root=held.root)


def test_memory_get_cli_reads_the_replica_within_the_budget_on_a_held_writer(held, monkeypatch, short_read_budget):
    _snapshot(held.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held.root)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 16.0` is replaced by the mechanism:
    # the held daemon is asked once, inside the read budget, before the replica serves the row.
    calls = record_transport(monkeypatch, dm)
    r = CliRunner().invoke(cli_mod.main, ["memory", "get", "held_row"])
    assert r.exit_code == 0, r.output
    assert "a row the replica can serve" in r.output
    assert "reading the replica" in r.output
    assert_one_deadline(calls, budget=verbs.MEMORY_READ_BUDGET_S, root=held.root,
                        what="to reach the replica")


def test_memory_recall_recent_cli_reads_the_replica_within_the_budget(held, monkeypatch):
    _snapshot(held.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held.root)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 12.0` is replaced by the mechanism:
    # `--timeout 5` is one deadline across the held daemon's calls, one attempt each.
    calls = record_transport(monkeypatch, dm)
    r = CliRunner().invoke(cli_mod.main, ["memory", "recall", "--recent", "--json", "--timeout", "5"])
    assert r.exit_code == 0, r.output
    assert "held_row" in r.output and "reading the replica" in r.output
    assert_one_deadline(calls, budget=5.0, root=held.root)


# ---- #s-3 promote + per-hit get through the typed wrapper -----------------------------

def test_promote_digest_queues_on_a_held_writer(held, monkeypatch):
    """Was `test_promote_digest_is_typed_busy_on_a_held_writer` (#s-3: typed busy, one
    attempt). task-hook-writes-queue (L212, 2026-11-24; R11.4-R11.5, AC-8): the save-state
    promote is best-effort, its handoff file is already on disk and the subject filing rides in
    the entry, so a held writer now QUEUES the digest: `{"queued": <name>, "name": <name>,
    "note": QUEUED_WRITE_MSG}` and no `error`. Still one attempt inside the budget (the dial
    gets `deadline - now - ENQUEUE_RESERVE_S`), and the held slot is never written. The
    budget is test-sized (2 s); the 30 s default stays pinned on the signature."""
    from refmatrix import stm as stm_mod
    from tests.held_writer import spool_files
    assert inspect.signature(handoff._promote_digest).parameters["timeout"].default == 30.0
    s = stm_mod.Stm(held.root, "s9")
    s.record("input", "hello")
    before = {p.name: (p.stat().st_mtime_ns, p.stat().st_size) for p in held.root.glob("catalog*.duckdb")}
    calls = record_transport(monkeypatch, dm)
    out = handoff._promote_digest(held.root, s, timeout=2.0)
    assert not out.get("error"), out
    assert out.get("queued") == "focus_summary_s9" and out.get("name") == "focus_summary_s9", out
    assert out.get("note") == verbs.QUEUED_WRITE_MSG.format(name="focus_summary_s9"), out
    assert len(spool_files(held.root)) == 1, list(held.root.iterdir())
    assert_one_deadline(calls, budget=2.0 - 1.0, root=held.root,
                        what="the dial leaves ENQUEUE_RESERVE_S of the budget to enqueue")
    after = {p.name: (p.stat().st_mtime_ns, p.stat().st_size) for p in held.root.glob("catalog*.duckdb")}
    assert after == before, "the slot was written"


def test_dense_per_hit_get_goes_through_call(monkeypatch, tmp_path):
    """The per-hit `memory_get` in the dense loop used a bare daemon call:
    a timeout there was a raw TimeoutError out of the MCP tool."""
    root = tmp_path / ".refmatrix"; root.mkdir()
    seen = []

    def fake_call(r, op, payload, *, timeout=60.0, retries=2):
        seen.append((op, retries))
        if op == "memory_recall":
            return {"hits": [{"id": 7, "distance": 0.1}]}
        if op == "memory_get":
            return {"memory": {"id": 7, "name": "m", "content": "c", "mtype": "note",
                               "tags": [], "metadata": {}}}
        return {}
    monkeypatch.setattr(verbs, "_call", fake_call)
    monkeypatch.setattr(verbs, "memory_partition", lambda r, **kw: "p")
    monkeypatch.setattr(dm, "call", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("bare daemon.call")))
    res = verbs.memory_recall(root, query="hello", k=3, timeout=5.0)
    assert [m["name"] for m in res["memories"]] == ["m"]
    assert ("memory_get", 0) in seen, seen


# ---- #s-4 memory_partition on a held writer --------------------------------------------

def test_memory_partition_raises_busy_on_a_held_writer_without_a_replica(held, monkeypatch):
    """No replica to read (rotation layout before the first snapshot): the
    daemon decides, and a held writer is BUSY — never a guessed partition."""
    (held.root / "catalog.duckdb").rename(held.root / "catalog.A.duckdb")
    (held.root / "active").write_text("A")
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 16.0` is replaced by the mechanism:
    # the partition probe is one attempt under `memory_partition`'s 10 s probe cap.
    calls = record_transport(monkeypatch, dm)
    with pytest.raises(verbs.VerbBusyError):
        verbs.memory_partition(held.root)
    assert_one_deadline(calls, budget=PARTITION_PROBE_CAP_S, root=held.root)


def test_memory_partition_reads_the_replica_under_a_held_writer(held, monkeypatch):
    """With a replica the answer is lock-free and instant (plan-2 r8): the
    daemon is not asked at all. The replica is the SNAPSHOT — the held
    writer's own file is locked and never readable (2026-09-15)."""
    from refmatrix import discovery
    _snapshot(held.root)
    monkeypatch.setattr(dm, "call", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("asked the daemon")))
    assert verbs.memory_partition(held.root) == discovery.store_name(held.root)
    # 29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): `elapsed < 1.0` ("instant") is an ordering
    # check: the answer came while the test held the writer, and no op that waits on the lock
    # reached the held daemon.
    assert [op for op in held.ops if op != "ping"] == [], held.ops


class _OldOpDaemon(_PingOnlyDaemon):
    """A daemon that answers `ping` and answers every other op with an ERROR, the way a daemon
    older than an op answers it (`unknown op …`). Nothing faked below the socket."""

    def _serve_one(self, c):
        import json as _json
        try:
            buf = b""
            while not buf.endswith(b"\n"):
                chunk = c.recv(65536)
                if not chunk:
                    return
                buf += chunk
            req = _json.loads(buf.decode() or "{}")
            op = req.get("op")
            self.ops.append(op)
            resp = ({"ok": True, "result": {"pid": self.pid, "version": "x"}} if op == "ping"
                    else {"ok": False, "error": f"unknown op {op}"})
            c.sendall((_json.dumps(resp) + "\n").encode())
        except OSError:
            pass
        finally:
            c.close()


def test_memory_partition_guesses_loudly_on_an_answered_error(caplog):
    """T0.4 R4.4 (ch-bsd plan-6 r1 #s-2): an ANSWERED error from `partition_list` is the one case
    the project default is a legitimate guess, and it is said, never mute: a `warning` naming the
    root, the daemon's error and the partition it falls back to. Through the real socket: no
    replica yet, a live daemon that answers ping and refuses the op. M4.4 (the warning is not
    logged) is red here."""
    from refmatrix import discovery
    d = _OldOpDaemon()
    try:
        with caplog.at_level("WARNING", logger="refmatrix.verbs"):
            got = verbs.memory_partition(d.root)
        project = discovery.store_name(d.root)
        assert got == project
        assert "partition_list" in d.ops, d.ops
        warned = [r.getMessage() for r in caplog.records
                  if r.name == "refmatrix.verbs" and r.levelname == "WARNING"]
        assert len(warned) == 1, warned
        assert str(d.root) in warned[0], warned
        assert "unknown op partition_list" in warned[0], warned
        assert repr(project) in warned[0], warned
    finally:
        d.close()


# ---- global leg: one attempt under a budget ---------------------------------------------

def test_global_recall_rows_passes_retries_to_the_hub_call(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(hub_mod, "global_store_root", lambda: tmp_path)
    monkeypatch.setattr(hub_mod, "ensure_global_daemon", lambda: None)

    def fake_call(root, op, args, *, timeout=60.0, retries=2):
        seen.update(op=op, timeout=timeout, retries=retries)
        return {"ok": True, "result": {"rows": [{"name": "g"}]}}
    monkeypatch.setattr(dm, "call", fake_call)
    rows = verbs.global_recall_rows("q", k=5, recent=False, since_s=None, timeout=3.0, retries=0)
    assert rows[0]["scope"] == "global"
    assert seen == {"op": "memory_search", "timeout": 3.0, "retries": 0}, seen


# ---- #m-6 read on a busy store without a replica ------------------------------------------

def test_read_on_a_busy_store_without_a_replica_is_read_worded(monkeypatch):
    """The r4 probe's state: a BUSY root (silent socket) on a rotation-layout
    store before its first snapshot — `active` marker + the writer slot only
    (no `catalog.read.duckdb`, no symlink, no inactive slot)."""
    d = _SilentDaemon(seeded=True)
    try:
        (d.root / "catalog.duckdb").rename(d.root / "catalog.A.duckdb")
        (d.root / "active").write_text("A")
        for name in ("catalog.read.duckdb", "read_only.duckdb"):
            p = d.root / name
            if p.exists() or p.is_symlink():
                p.unlink()
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        r = CliRunner().invoke(cli_mod.main, ["memory", "get", "x"])
    finally:
        d.close()
    assert r.exit_code != 0
    assert "no read replica" in r.output, r.output
    assert "writes go through" not in r.output, r.output
    assert "reading the replica" not in r.output, r.output


# ---- folded from test_plan3_remedy_r5.py: bsd-plan3-r5 remedy (round 6 of plan 3): the bound lives in the verb and 

@pytest.fixture
def held_plan3_remedy_r5():
    d = _PingOnlyDaemon(seeded=True)
    try:
        yield d
    finally:
        d.close()


@pytest.fixture
def held_replica(held_plan3_remedy_r5):
    _snapshot(held_plan3_remedy_r5.root)
    return held_plan3_remedy_r5


def _no_replica(root: Path) -> None:
    """Rotation layout before the first snapshot: the held writer's slot and
    the `active` marker only — nothing lock-free to read."""
    (root / "catalog.duckdb").rename(root / "catalog.A.duckdb")
    (root / "active").write_text("A")
    for name in ("catalog.read.duckdb", "read_only.duckdb"):
        p = root / name
        if p.exists() or p.is_symlink():
            p.unlink()


# ---- #b-1 the list/search twins call the verb ----------------------------------------

@pytest.mark.timeout(40)
@pytest.mark.parametrize("argv", [["memory", "list", "--limit", "3"],
                                  ["memory", "search", "held"]])
def test_list_and_search_twins_reach_the_replica_within_the_budget_on_a_held_writer(
        held_replica, monkeypatch, argv):
    monkeypatch.setattr(cli_mod, "_root", lambda: held_replica.root)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 16.0` is replaced by the mechanism:
    # the bound lives in the verb, so the twin's calls to the held daemon are one attempt inside
    # the verb's read budget.
    calls = record_transport(monkeypatch, dm)
    r = CliRunner().invoke(cli_mod.main, argv)
    assert r.exit_code == 0, r.output
    assert "held_row" in r.output and "reading the replica" in r.output, r.output
    assert_one_deadline(calls, budget=verbs.MEMORY_READ_BUDGET_S, root=held_replica.root,
                        what="the bound lives in the verb; the twin must call it")
    assert held_replica.ops.count("memory_iter") + held_replica.ops.count("memory_search") == 1, \
        held_replica.ops           # one attempt, never the library's three


def test_list_and_search_twins_route_through_the_memory_verb(held_replica, monkeypatch, short_read_budget):
    """The parity gate pairs `rmx_memory` with `get` only, so the wiring is
    asserted here: the verb is what the twins call."""
    seen = []
    real = verbs.memory

    def spy(root, action, **kw):
        seen.append((action, kw.get("timeout")))
        return real(root, action, **kw)
    monkeypatch.setattr(verbs, "memory", spy)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_replica.root)
    CliRunner().invoke(cli_mod.main, ["memory", "list", "--limit", "3"])
    CliRunner().invoke(cli_mod.main, ["memory", "search", "held"])
    assert [a for a, _ in seen] == ["list", "search"], seen
    assert all(t is not None and t <= verbs.MEMORY_READ_BUDGET_S for _, t in seen), seen


# ---- #s-2 a read on a held writer without a replica says ONE read-worded thing ---------

@pytest.mark.timeout(60)
@pytest.mark.parametrize("argv", [["memory", "get", "x"],
                                  ["memory", "list", "--limit", "3"],
                                  ["memory", "search", "held"],
                                  ["memory", "recall", "--recent", "--timeout", "5"]])
def test_read_twins_on_a_held_writer_without_a_replica_never_say_reading_the_replica(
        held_plan3_remedy_r5, monkeypatch, argv):
    _no_replica(held_plan3_remedy_r5.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_plan3_remedy_r5.root)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 36.0` is replaced by the mechanism:
    # the partition probe and the read share ONE deadline (the read budget, or the recall's
    # `--timeout`), one attempt each.
    calls = record_transport(monkeypatch, dm)
    r = CliRunner().invoke(cli_mod.main, argv)
    assert r.exit_code != 0, r.output
    assert "reading the replica" not in r.output, r.output
    assert "no read replica" in r.output, r.output
    assert "writes go through" not in r.output and "snapshot not built" not in r.output, r.output
    budget = (float(argv[argv.index("--timeout") + 1]) if "--timeout" in argv
              else verbs.MEMORY_READ_BUDGET_S)
    assert_one_deadline(calls, budget=budget, root=held_plan3_remedy_r5.root)


def test_read_store_raises_read_worded_when_the_daemon_is_up_without_a_replica(held_plan3_remedy_r5, monkeypatch):
    """`_read_store` used to hand back the write proxy for an UP daemon (the
    proxy's first read then raised 'no lock-free reader … snapshot not
    built'); a read never goes to the proxy."""
    import click
    _no_replica(held_plan3_remedy_r5.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_plan3_remedy_r5.root)
    with pytest.raises(click.ClickException, match="no read replica"):
        cli_mod._read_store()


# ---- #s-3 fan-outs say what they skipped --------------------------------------------------

@pytest.mark.timeout(60)
def test_federated_query_reports_a_held_store_as_skipped_within_the_bound(held_replica, monkeypatch):
    monkeypatch.setattr(discovery, "discover_roots", lambda: [held_replica.root])
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 25.0` (was 60 s x retries) is
    # replaced by the mechanism: the held store gets ONE `query` with the fan-out's op timeout.
    calls = record_transport(monkeypatch, dm)
    out = search.federated_query("kind:memory")
    assert out["projects"] == []
    assert [s["root"] for s in out["skipped"]] == [str(held_replica.root)], out
    assert "did not answer" in out["skipped"][0]["reason"], out["skipped"]
    assert_one_deadline(calls, budget=search.QUERY_OP_TIMEOUT_S, root=held_replica.root)
    assert held_replica.ops.count("query") == 1, held_replica.ops


@pytest.mark.timeout(60)
def test_federated_where_reports_the_stalled_memory_leg(held_replica, monkeypatch):
    monkeypatch.setattr(discovery, "discover_roots", lambda: [held_replica.root])
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 12.0` is replaced by the mechanism:
    # the held store's memory leg is ONE call bounded by the where fan-out's memory-op timeout.
    calls = record_transport(monkeypatch, dm)
    out = search.federated_where("held")
    roots = [s["root"] for s in out["skipped"]]
    assert str(held_replica.root) in roots, out["skipped"]
    reason = next(s["reason"] for s in out["skipped"] if s["root"] == str(held_replica.root))
    assert "did not answer" in reason, reason
    assert_one_deadline(calls, budget=search.WHERE_MEMORY_OP_S, root=held_replica.root)


@pytest.mark.timeout(60)
def test_federated_locate_names_a_straggler_past_the_fan_out_deadline(held_replica, monkeypatch):
    """`_locate_one_project` reads the replica only (it never asks the
    daemon), so a held writer cannot stall it; the pool's contract — a
    store still running past the deadline is NAMED — is proven with a
    per-project helper that sleeps past a 1 s deadline."""
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 2.5` against a 3 s straggler is an
    # ordering check now. The per-project helper is held on an event the test owns, so the
    # fan-out returning at all (under the hang guard) means its 1 s deadline did not wait for
    # the straggler, which is still held when the result comes back.
    import threading

    from tests.timing import HANG_GUARD_S
    entered, release, finished = threading.Event(), threading.Event(), threading.Event()

    def straggler(root, filename, keywords):
        entered.set()
        release.wait(HANG_GUARD_S)
        finished.set()
        return {}, []

    monkeypatch.setattr(discovery, "discover_roots", lambda: [held_replica.root])
    monkeypatch.setattr(search, "LOCATE_FANOUT_S", 1.0)
    monkeypatch.setattr(search, "_locate_one_project", straggler)
    try:
        out = search.federated_locate(keywords=["held"])
        assert entered.is_set() and not finished.is_set(), "the fan-out waited for the straggler"
    finally:
        release.set()
    assert out["results"] == []
    assert [s["root"] for s in out["skipped"]] == [str(held_replica.root)], out["skipped"]
    assert "did not answer within 1s" in out["skipped"][0]["reason"], out["skipped"]


@pytest.mark.timeout(60)
def test_federated_locate_on_a_held_writer_with_a_replica_skips_nothing(held_replica, monkeypatch):
    """The honest counterpart: locate needs no daemon, so a held writer with
    a replica is served, not skipped."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [held_replica.root])
    out = search.federated_locate(keywords=["held"])
    assert out["skipped"] == [], out["skipped"]
    # 29.4 R3 class C (T0.3 + 29.4c, 2026-11-15): `elapsed < 10.0` stood for "locate does not
    # wait on the held writer". Asserted directly: the held daemon, which stalls every op but
    # ping, was asked nothing while the test held it.
    assert [op for op in held_replica.ops if op != "ping"] == [], held_replica.ops


# ---- #m-4 one partition probe per command ------------------------------------------------

@pytest.mark.timeout(90)
def test_recall_twin_probes_the_partition_once_on_a_held_writer_without_a_replica(held_plan3_remedy_r5, monkeypatch):
    _no_replica(held_plan3_remedy_r5.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_plan3_remedy_r5.root)
    CliRunner().invoke(cli_mod.main, ["memory", "recall", "--recent", "--json", "--timeout", "30"])
    assert held_plan3_remedy_r5.ops.count("partition_list") == 1, held_plan3_remedy_r5.ops


@pytest.mark.timeout(60)
def test_get_twin_probes_the_partition_once_on_a_held_writer_without_a_replica(held_plan3_remedy_r5, monkeypatch):
    _no_replica(held_plan3_remedy_r5.root)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_plan3_remedy_r5.root)
    CliRunner().invoke(cli_mod.main, ["memory", "get", "x"])
    assert held_plan3_remedy_r5.ops.count("partition_list") == 1, held_plan3_remedy_r5.ops


# ---- folded from test_plan3_remedy_r6.py: bsd-plan3-r6 remedy (round 7 of plan 3): the memory group's last two read 

@pytest.fixture
def held_plan3_remedy_r6():
    d = _PingOnlyDaemon(seeded=True)
    try:
        yield d
    finally:
        d.close()


@pytest.fixture
def held_replica_plan3_remedy_r6(held_plan3_remedy_r6):
    _snapshot(held_plan3_remedy_r6.root)
    return held_plan3_remedy_r6


@pytest.fixture
def answering(tmp_path, monkeypatch):
    """A store whose daemon answers: `discovery.daemon_status` up plus a
    `daemon.call` that serves the three ops this path uses. The socket-level
    fixtures in this suite all simulate a daemon that does NOT answer; the
    crash in #b-1 lives on the branch a HEALTHY daemon takes."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    seen: list[str] = []
    row = {"id": 7, "name": "held_row", "mtype": "project", "tags": ["t"],
           "metadata": {}, "content": "body of held_row"}

    def call(root_, op, args=None, timeout=60.0, retries=2, **kw):
        seen.append(op)
        if op == "partition_list":
            return {"ok": True, "result": {"rows": [{"name": discovery.store_name(root_)}]}}
        if op == "memory_get":
            return {"ok": True, "result": {"memory": dict(row)}}
        if op == "context":
            return {"ok": True, "result": {"body": "CONTEXT BUNDLE for held_row"}}
        return {"ok": False, "error": f"unexpected op {op}"}

    monkeypatch.setattr(discovery, "daemon_status",
                        lambda r, **kw: {"up": True, "busy": False, "pid": 4242})
    monkeypatch.setattr(dm, "call", call)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    return type("Answering", (), {"root": root, "ops": seen, "row": row})()


# ---- #b-1 the --degree tail runs, and runs through the verb -----------------------------

def test_memory_get_degree_renders_the_context_bundle_on_a_healthy_daemon(answering):
    """The deployed build printed the body, then a NameError traceback. The
    flag's whole point is body + graph in one command."""
    r = CliRunner().invoke(cli_mod.main, ["memory", "get", "held_row", "--degree", "1"])
    assert r.exit_code == 0, r.output
    assert "NameError" not in r.output, r.output
    assert r.exception is None, repr(r.exception)
    assert "body of held_row" in r.output, r.output
    assert "--- context ---" in r.output, r.output
    assert "CONTEXT BUNDLE for held_row" in r.output, r.output
    assert "context" in answering.ops, answering.ops


def test_memory_get_degree_routes_through_the_attach_context_verb(answering, monkeypatch):
    """Wiring, not behaviour: `rmx context`'s bundle is a verb, and the
    capability has one implementation (project-profile #constraints). A CLI
    that re-implements the daemon call is how the import went missing."""
    seen = []
    real = verbs.attach_context

    def spy(root, rows, degree, *a, **kw):
        seen.append((degree, [r.get("name") for r in rows]))
        return real(root, rows, degree, *a, **kw)
    monkeypatch.setattr(verbs, "attach_context", spy)
    r = CliRunner().invoke(cli_mod.main, ["memory", "get", "held_row", "--degree", "1"])
    assert r.exit_code == 0, r.output
    assert seen == [(1, ["held_row"])], seen


@pytest.mark.timeout(60)
def test_memory_get_degree_on_a_held_writer_degrades_by_name(held_replica_plan3_remedy_r6, monkeypatch, short_read_budget):
    """The held-writer probe reached the same crash line (10.1 s, replica rows
    rendered, then NameError). Busy is a named degradation, never a traceback."""
    monkeypatch.setattr(cli_mod, "_root", lambda: held_replica_plan3_remedy_r6.root)
    t0 = time.monotonic()
    r = CliRunner().invoke(cli_mod.main, ["memory", "get", "held_row", "--degree", "1"])
    elapsed = time.monotonic() - t0
    assert "NameError" not in r.output, r.output
    assert not isinstance(r.exception, NameError), repr(r.exception)
    assert "held_row" in r.output, r.output
    assert "busy" in r.output.lower(), r.output
    assert elapsed < 36.0, f"{elapsed:.1f}s"


# ---- #b-2 promote is a bounded read like its three siblings ------------------------------

@pytest.mark.timeout(60)
def test_promote_on_a_held_writer_says_busy_within_the_budget(held_replica_plan3_remedy_r6, monkeypatch, short_read_budget):
    """180.2 s and an EMPTY message on the deployed build. The group's other
    three read paths answer inside the verb's budget with a typed word."""
    monkeypatch.setattr(cli_mod, "_root", lambda: held_replica_plan3_remedy_r6.root)
    t0 = time.monotonic()
    r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    elapsed = time.monotonic() - t0
    assert r.exit_code != 0, r.output
    assert r.output.strip(), "exit 1 with no output is the defect"
    assert "busy" in r.output.lower(), r.output
    assert elapsed < 36.0, f"{elapsed:.1f}s — was 180.2 s (ping + memory_get 60 s x 3)"
    assert held_replica_plan3_remedy_r6.ops.count("memory_get") <= 1, held_replica_plan3_remedy_r6.ops


def test_promote_twin_routes_through_the_memory_verb(held_replica_plan3_remedy_r6, monkeypatch, short_read_budget):
    """The parity gate pairs `rmx_memory` with `get`; the promote wiring is
    asserted here. `grep -n "_verbs.memory(" cli.py` returned get/list/search
    and never promote (r6 #b-2)."""
    seen = []
    real = verbs.memory

    def spy(root, action, **kw):
        seen.append((action, kw.get("timeout")))
        return real(root, action, **kw)
    monkeypatch.setattr(verbs, "memory", spy)
    monkeypatch.setattr(cli_mod, "_root", lambda: held_replica_plan3_remedy_r6.root)
    CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    assert [a for a, _ in seen] == ["promote"], seen
    assert all(t is not None and t <= verbs.MEMORY_READ_BUDGET_S for _, t in seen), seen


@pytest.mark.timeout(60)
def test_promote_verb_read_is_single_attempt_under_the_action_budget(held_replica_plan3_remedy_r6, short_read_budget):
    """Q11 says the promote read uses `retries=0`; the code took the library
    default, so the verb itself waited 90.2 s (ping, ping, memory_get x 3)."""
    t0 = time.monotonic()
    with pytest.raises(verbs.VerbBusyError):
        verbs.memory(held_replica_plan3_remedy_r6.root, action="promote", name="held_row")
    elapsed = time.monotonic() - t0
    assert elapsed < 20.0, f"{elapsed:.1f}s — was 90.2 s"
    assert held_replica_plan3_remedy_r6.ops.count("memory_get") <= 1, held_replica_plan3_remedy_r6.ops


# ---- #s-3 the fourth fan-out, and the consumer that reads its skipped list ---------------

@pytest.mark.timeout(60)
def test_canon_find_names_the_skipped_store(monkeypatch):
    """`rmx canon find X` told the operator a concept exists nowhere when the
    truth was that the only store was busy — verbatim the r3 #b-2 defect,
    fixed for `locate` and left standing one command over.

    `_SilentDaemon`, not `_PingOnlyDaemon`: a daemon that answers ping is
    classified UP and goes into the fan-out's roots. `busy` is the state that
    never answers at all, which is what `_live_roots` skips."""
    d = _SilentDaemon(seeded=True)
    try:
        _snapshot(d.root)
        monkeypatch.setattr(discovery, "discover_roots", lambda: [d.root])
        r = CliRunner().invoke(cli_mod.main, ["canon", "find", "held_row"])
        assert "skipped" in r.output, r.output
        assert str(d.pid) in r.output or "busy" in r.output.lower(), r.output
    finally:
        d.close()


def test_federated_concept_names_a_failing_root(tmp_path, monkeypatch):
    """The per-root `except Exception: pass` the other three fan-outs lost."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(search, "_live_roots", lambda: ([root], []))

    def boom(*a, **kw):
        raise RuntimeError("replica bundle exploded")
    monkeypatch.setattr(search, "_replica_bundle", boom)
    out = search.federated_concept("held_row")
    assert out["projects"] == []
    reasons = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "replica bundle exploded" in reasons, out["skipped"]


# ---- #s-4 one test per "said, never mute" leg of federated_where -------------------------

def test_federated_where_names_a_failing_replica_bundle_leg(tmp_path, monkeypatch):
    """Mutation M3: the leg back to `except Exception: pass` left the suite
    green. It is also the unbounded leg (`build_context` on a cold big
    store), so it is the one most likely to fail in the field."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(search, "_live_roots", lambda: ([root], []))

    def boom(*a, **kw):
        raise RuntimeError("bundle leg exploded")
    monkeypatch.setattr(search, "_replica_bundle", boom)
    out = search.federated_where("held")
    reasons = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "bundle leg exploded" in reasons, out["skipped"]


def test_federated_where_names_a_failing_global_memory_leg(tmp_path, monkeypatch):
    """Mutation M4."""
    from refmatrix import hub as hub_mod
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    monkeypatch.setattr(search, "_live_roots", lambda: ([], []))
    monkeypatch.setattr(hub_mod, "global_store_root", lambda: root)

    def boom(*a, **kw):
        raise TimeoutError("global leg did not answer")
    monkeypatch.setattr(hub_mod, "global_call", boom)
    out = search.federated_where("held")
    globals_ = [s for s in out["skipped"] if s.get("project") == "global"]
    assert globals_, out["skipped"]
    assert "did not answer" in globals_[0]["reason"], globals_


def test_federated_where_names_pool_stragglers(tmp_path, monkeypatch):
    """Mutation M5: deleting `_name_stragglers` from `federated_where` left
    the suite green — the straggler mutation was caught only at the `locate`
    call site."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    monkeypatch.setattr(discovery, "discover_roots", lambda: [root])
    monkeypatch.setattr(search, "_live_roots", lambda: ([root], []))
    monkeypatch.setattr(search, "WHERE_FANOUT_S", 0.5)

    def sleeper(*a, **kw):
        time.sleep(5.0)
        return [], []
    monkeypatch.setattr(search, "_where_one_project", sleeper)
    t0 = time.monotonic()
    out = search.federated_where("held")
    elapsed = time.monotonic() - t0
    roots = [s.get("root") for s in out["skipped"]]
    assert str(root) in roots, out["skipped"]
    assert elapsed < 4.0, f"{elapsed:.1f}s — the fan-out deadline must not wait for it"


# ---- folded from test_plan3_remedy_r7.py: bsd-plan3-r7 remedy (round 8): the `skipped` legs must be able to FIRE, and 

@pytest.fixture
def up_without_replica():
    """A store whose daemon ANSWERS ping — so `_live_roots` classifies it `up`
    and the fan-out queries it — but which has no `catalog.read.duckdb`, so
    `cached_replica` raises inside `_replica_bundle`.

    This is a real daemon state, not a contrivance: it is the boot window
    `search.cached_replica` wrote a dedicated "no replica catalog to read at …"
    error for. That error's own caller discards it, which is what #b-1 is."""
    d = _PingOnlyDaemon(seeded=True)
    try:
        _no_replica(d.root)
        yield d
    finally:
        d.close()


# ---- #b-1: the skipped legs must fire on the REAL failure ------------------

def test_federated_concept_names_a_store_whose_replica_is_missing(
        up_without_replica, monkeypatch):
    """No patching of `_replica_bundle`. The replica file is gone from disk,
    which is how this fails in production."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [up_without_replica.root])
    out = search.federated_concept("held_row")
    assert out["projects"] == [], out
    assert out["skipped"], (
        "an up store with no replica was dropped silently — the except leg "
        "cannot fire because _replica_bundle returns {} instead of raising")
    reason = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "replica" in reason.lower(), out["skipped"]


def test_federated_where_names_a_store_whose_replica_is_missing(
        up_without_replica, monkeypatch):
    """r6 #s-4's M3 leg, tested against the real failure this time."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [up_without_replica.root])
    monkeypatch.setattr(search, "_live_roots",
                        lambda: ([up_without_replica.root], []))
    out = search.federated_where("held")
    reason = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "replica" in reason.lower(), out["skipped"]


@pytest.mark.timeout(60)
def test_canon_find_does_not_claim_nowhere_when_a_store_could_not_be_read(
        up_without_replica, monkeypatch):
    """The exact sentence #s-3 was written to delete, still reproducing at
    round 7's HEAD: `no live project hosts held_row`, exit 0, no skipped line."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [up_without_replica.root])
    r = CliRunner().invoke(cli_mod.main, ["canon", "find", "held_row"])
    out = r.output
    # UNCONDITIONAL (task 3.5, ch-bsd plan-3 r8 #s-1 M8): this assertion used
    # to sit under `if "no live project hosts" in out:`, so a canon_find that
    # printed a DIFFERENT nowhere line with no suffix skipped the check and
    # passed. The probe's exact output (r8 P3) is the contract.
    assert r.exit_code == 0, out
    assert "# rmx: skipped" in out, f"no per-store skipped line on stderr: {out!r}"
    assert "no live project hosts held_row (1 store skipped — see stderr)" in out, (
        "told the operator the concept exists NOWHERE while a store could "
        f"not be read, with no skipped suffix: {out!r}")


def test_replica_bundle_reports_its_failure_to_a_caller_that_asks():
    """The 3-line fix, asserted directly: `_replica_bundle` keeps returning {}
    (every existing caller depends on that) but appends the reason to an
    `on_error` list when one is given. A caller cannot name a failure the callee
    swallows, and no amount of test-side patching changes that."""
    import inspect
    sig = inspect.signature(search._replica_bundle)
    assert "on_error" in sig.parameters, (
        "_replica_bundle has no way to report failure, so both skipped legs "
        "above are unreachable by construction")
    errs: list = []
    out = search._replica_bundle(Path("/nonexistent/.refmatrix"), "x",
                                 on_error=errs)
    assert out == {}, out
    assert errs, "a failing bundle reported nothing to its caller"


# ---- #b-2 / #m-5: the bound must cover the leg that costs the time ---------

@pytest.fixture
def held_global(tmp_path, monkeypatch):
    """A real project store that answers, plus a HELD GLOBAL writer: the global
    daemon answers ping and stalls every op. That is the state that costs
    180.2 s, and it is the half round 7 left unbounded."""
    from refmatrix import hub as hub_mod
    g = _PingOnlyDaemon(seeded=True)
    monkeypatch.setattr(hub_mod, "global_store_root", lambda: g.root)
    try:
        yield g
    finally:
        g.close()


@pytest.mark.timeout(90)
def test_promote_is_bounded_on_the_global_write_too(held_global, tmp_path, monkeypatch):
    """r6 #b-2's number, one leg over: round 7 bounded the project READ and left
    `hub.global_call` at the library default of 60 s x 3.

    The PROJECT read must SUCCEED for the global write to be reached — a first
    draft of this test used a held writer on both sides, promote failed fast on
    the read, and both assertions passed against the unbounded code. The thing
    under test is the global bound, so the global daemon is REAL (socket, held)
    and only the project-side read is answered."""
    root = tmp_path / ".refmatrix"
    root.mkdir()
    row = {"id": 7, "name": "held_row", "mtype": "project", "tags": [],
           "metadata": {}, "content": "body"}

    # Dispatch on ROOT. A blanket `monkeypatch.setattr("refmatrix.daemon.call")`
    # also answers the GLOBAL write, because `hub.global_call` routes through the
    # same function — the fake then returns ok:false in 0.00 s, every assertion
    # passes for free, and the test would pass identically against
    # `timeout=10000, retries=99`. That is the #b-1 defect shape reproduced
    # inside the fix for #b-2, and this file caught it once in a first draft and
    # then shipped it again by a different mechanism. Only the PROJECT root is
    # faked; the global side stays on the real held socket.
    import refmatrix.daemon as _dm
    real_call = _dm.call

    def call(root_, op, args=None, **kw):
        if Path(root_) != root:
            return real_call(root_, op, args, **kw)
        if op == "partition_list":
            return {"ok": True, "result": {"rows": [{"name": discovery.store_name(root_)}]}}
        if op == "memory_get":
            return {"ok": True, "result": {"memory": dict(row)}}
        return {"ok": False, "error": f"unexpected {op}"}
    monkeypatch.setattr(discovery, "daemon_status",
                        lambda r, **kw: {"up": True, "busy": False, "pid": 1})
    monkeypatch.setattr(_dm, "call", call)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)

    t0 = time.monotonic()
    r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    elapsed = time.monotonic() - t0
    assert r.exit_code != 0, f"the held global store answered? {r.output!r}"
    # The command PROMISES `MEMORY_READ_BUDGET_S` (10 s) and runs in 10.0 s.
    # This bound was `< 40.0`, so a fixed `timeout=30.0` (30.3 s, a 3x
    # regression of the promise) passed it — r8 mutant M4 (task 3.5). Same
    # bound as the sibling below.
    assert elapsed < verbs.MEMORY_READ_BUDGET_S + 3.0, (
        f"{elapsed:.1f}s against a promised {verbs.MEMORY_READ_BUDGET_S:g}s — the "
        f"global write is not bounded by the remaining budget "
        f"(60s x 3 = 180.2s was r6 #b-2's measurement, reproduced at r7)")
    # Busy stays busy (r8 #s-2): a held global store is not "not running".
    assert "not running" not in r.output, r.output
    assert held_global.ops.count("memory_add") <= 1, (
        f"retried a write on a stalled global store: {held_global.ops}")


@pytest.mark.timeout(60)
def test_promote_subtracts_its_partition_probe_from_the_budget(monkeypatch):
    """#m-5: the three sibling twins pass `max(0.5, _budget - elapsed)`; promote
    passed the whole budget, so the probe was spent twice over — 15.0 s measured
    against a stated 10 s."""
    # NO `_snapshot()`. With a replica on disk the partition probe is answered
    # from the replica and the 5 s is never spent, so the defect is invisible:
    # measured 10.0 s with a replica (passes) against 15.0 s without (fails),
    # and #m-5 named the state `[ping/replica=False]` explicitly. A test must
    # run in the state the finding measured.
    d = _PingOnlyDaemon(seeded=True)
    try:
        monkeypatch.setattr(cli_mod, "_root", lambda: d.root)
        t0 = time.monotonic()
        CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
        elapsed = time.monotonic() - t0
        assert elapsed < verbs.MEMORY_READ_BUDGET_S + 3.0, (
            f"{elapsed:.1f}s against a stated {verbs.MEMORY_READ_BUDGET_S:g}s — "
            f"the partition probe is not subtracted from the budget")
    finally:
        d.close()


def test_locate_names_a_store_whose_replica_is_missing(
        up_without_replica, monkeypatch):
    """The THIRD caller of `_replica_bundle`, found by sweeping the callers
    instead of fixing the two the finding quoted.

    `_locate_one_project` had no reasons channel at all, so a missing replica
    produced `{}`, `federated_locate` merged nothing, and `rmx locate` printed
    "no matches" with no skipped line — the r3 #b-2 symptom, fixed at the
    fan-out level and still live one frame down. Both of its legs are covered:
    the filename query and the keyword bundle."""
    monkeypatch.setattr(discovery, "discover_roots",
                        lambda: [up_without_replica.root])
    monkeypatch.setattr(search, "_live_roots",
                        lambda: ([up_without_replica.root], []))
    out = search.federated_locate(filename="held.md", keywords=["held"])
    assert out["results"] == [], out
    reason = " ".join(s.get("reason", "") for s in out["skipped"])
    assert reason, (
        "locate dropped an unreadable store silently — its per-project legs "
        "had no way to report, so the fan-out's skipped list never saw them")
    assert "replica" in reason.lower() or "failed" in reason.lower(), out["skipped"]


def test_locate_reports_the_filename_leg_on_its_own(up_without_replica,
                                                    monkeypatch):
    """bug-069: `_locate_one_project`'s filename leg was a bare
    `except Exception: pass` — the only silent drop left in the fan-out. The
    keyword leg's reason could mask it, so this drives the filename leg ALONE
    (no keywords) and requires a skipped row from it."""
    monkeypatch.setattr(discovery, "discover_roots",
                        lambda: [up_without_replica.root])
    monkeypatch.setattr(search, "_live_roots",
                        lambda: ([up_without_replica.root], []))
    out = search.federated_locate(filename="held.md")
    assert out["results"] == [], out
    reason = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "filename query failed" in reason, out["skipped"]


# ---- folded from test_task3_5_r8_remedy.py: Task 3.5 — the plan-3 r8 remedy (ch-bsd plan-3 r8, DIRTY 0B/4S/1M at d4bf001). 

BODY = "body of held_row"


def _short_dir(prefix: str) -> Path:
    return Path(rmx_sandbox.short_root(prefix))


@pytest.fixture
def cold_global(monkeypatch):
    """A global store root with NO daemon: the state r8's probe P2 measured.
    `RMX_HOME` is the global store root (`hub.global_store_root` is
    `taxonomy.user_home()`), so the redirect is an env input, not a patch."""
    groot = _short_dir("rmxg-")
    monkeypatch.setenv("RMX_HOME", str(groot))
    assert hub_mod.global_store_root() == groot
    assert not dm.ping(groot)
    yield groot
    if dm.ping(groot):
        dm.stop_daemon(groot)
    shutil.rmtree(groot, ignore_errors=True)


@pytest.fixture
def live_project(monkeypatch):
    """A real project store behind a real spawned daemon, holding `held_row`."""
    base = _short_dir("rmxp-")
    root = base / "p" / ".refmatrix"
    root.parent.mkdir()
    Store(root).init()
    pid = dm.spawn_daemon_subprocess(root, watch_root=[])
    assert pid and dm.ping(root)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    # Seeded through the CLI twin, so the row lands in the partition the
    # `rmx memory` commands under test resolve (`memory-<project>`).
    r = CliRunner().invoke(cli_mod.main, ["memory", "add", "held_row", "-c", BODY,
                                          "--type", "project"])
    assert r.exit_code == 0, r.output
    # A daemon write lands on the writer slot; reads are served once the next
    # snapshot makes it visible (test_memory_bridge's `_get` waits the same way).
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        g = dm.call(root, "memory_get", {"name": "held_row",
                                         "partition": verbs.memory_partition(root)}, timeout=10)
        if g.get("ok") and (g.get("result") or {}).get("memory"):
            break
        time.sleep(0.2)
    else:
        pytest.fail("the seeded row never became readable")
    yield root
    dm.stop_daemon(root)
    shutil.rmtree(base, ignore_errors=True)


@pytest.fixture
def no_projects(monkeypatch):
    """Only the GLOBAL leg of `federated_where` runs."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [])
    monkeypatch.setattr(search, "_live_roots", lambda: ([], []))


def _global_reasons(out: dict) -> list[str]:
    return [s.get("reason", "") for s in out["skipped"] if s.get("project") == "global"]


# ---- #s-1 M10: the keyword leg reports on its own ---------------------------

def test_locate_reports_the_keyword_leg_on_its_own(up_without_replica, monkeypatch):  # noqa: F811
    """r8 M10 survived 125/125: the r7 test accepts "failed", and with a filename
    in the query the FILENAME leg supplies it. Keyword ONLY (r8 probe P4c's
    shape), and the reason must carry the keyword it was for."""
    monkeypatch.setattr(discovery, "discover_roots", lambda: [up_without_replica.root])
    monkeypatch.setattr(search, "_live_roots", lambda: ([up_without_replica.root], []))
    out = search.federated_locate(keywords=["held"])
    assert out["results"] == [], out
    reason = " ".join(s.get("reason", "") for s in out["skipped"])
    assert "(keyword 'held')" in reason, (
        f"the keyword leg dropped an unreadable store silently: {out['skipped']}")
    assert "replica" in reason.lower(), out["skipped"]


# ---- #s-1 M12: the omnibox zero-hit branch says which stores were skipped ---

def test_the_omnibox_zero_hit_branch_says_which_stores_were_skipped():
    """r8 M12 brought back r7 #s-3's exact symptom — every store skipped renders
    as "no hits" — and survived 125/125: the r1 #b-4 test checks only the
    GROUPED branch, and its `"skipNote" in body` is satisfied elsewhere.

    Source-level, like its sibling in `test_ui_server.py`: this repo runs no JS.
    It pins the zero-hit branch itself."""
    from refmatrix import ui

    js = (Path(ui.__file__).resolve().parent / "static" / "app.js").read_text()
    body = js[js.index("async function doWhere("):]
    body = body[:body.index("\n}\n")]
    start = body.index("if (!hits.length) {")
    branch = body[start:body.index("return;", start)]
    assert "skipNote" in branch, (
        "the zero-hit branch renders without the skipped-store note — a store "
        f"that could not be searched reads as 'no hits':\n{branch}")
    # "no hits" may only be the fallback when NOTHING was skipped.
    assert "skipNote ||" in branch, branch


# ---- #s-2: absent is not busy on the global legs ----------------------------

@pytest.mark.timeout(120)
def test_promote_starts_an_absent_global_daemon_and_the_row_lands(cold_global, live_project):
    """r8 probe P2: 0.0 s, exit 1, `global store memory_add failed: [Errno 2]
    No such file or directory`, ensure_global_daemon calls = 0. Before r8 this
    spawned the global daemon and wrote the row; `memory add --global` still
    does. Real project daemon, real cold global root — nothing faked."""
    r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    assert "Errno" not in r.output, r.output
    assert r.exit_code == 0, r.output
    assert "promoted to global" in r.output, r.output
    assert dm.ping(cold_global), "promote did not start the global daemon"
    # Visible once the global daemon's next snapshot lands (as in the fixture).
    deadline, g = time.monotonic() + 30, {}
    while time.monotonic() < deadline:
        g = hub_mod.global_call("memory_get", {"name": "held_row"}, timeout=10.0, retries=0)
        if g.get("ok") and (g.get("result") or {}).get("memory"):
            break
        time.sleep(0.2)
    assert g.get("ok"), g
    assert (g["result"].get("memory") or {}).get("content") == BODY, g


@pytest.mark.timeout(120)
def test_promote_and_add_global_share_one_global_write_helper(cold_global, live_project,
                                                              monkeypatch):
    """The anti-drift half of #s-2: the two global WRITE paths diverged (one
    ensured the daemon, one did not) because each called `hub.global_call`
    itself. One helper, `verbs.global_write`, and both commands go through it.
    The spy passes through to the real helper and the real daemons."""
    real = verbs.global_write
    seen: list = []

    def spy(*a, **kw):
        seen.append((a, kw))
        return real(*a, **kw)
    monkeypatch.setattr(verbs, "global_write", spy)

    r1 = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    assert r1.exit_code == 0, r1.output
    n = len(seen)
    assert n >= 1, "memory promote wrote the global store without verbs.global_write"
    r2 = CliRunner().invoke(cli_mod.main, ["memory", "add", "other_row", "-c", "b", "--global"])
    assert r2.exit_code == 0, r2.output
    assert len(seen) > n, "memory add --global wrote the global store without verbs.global_write"


@pytest.mark.timeout(60)
def test_promote_says_not_running_when_the_global_daemon_cannot_start(cold_global, live_project,
                                                                       monkeypatch):
    """Absent and could not be started: the error names the state ("not
    running"), never the errno of a connect to a socket that is not there."""
    def refuse(*a, **kw):
        raise RuntimeError("daemon spawn refused (test)")
    monkeypatch.setattr(dm, "spawn_daemon_subprocess", refuse)
    t0 = time.monotonic()
    r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    elapsed = time.monotonic() - t0
    assert r.exit_code != 0, r.output
    assert "not running" in r.output.lower(), r.output
    assert "Errno" not in r.output, r.output
    assert elapsed < verbs.MEMORY_READ_BUDGET_S + 3.0, f"{elapsed:.1f}s"


def test_where_calls_an_absent_global_socket_not_running(cold_global, no_projects):
    """r8 probe P4b: `global memory_search did not answer within 3s
    (FileNotFoundError)` — a timeout claim for an op that failed instantly."""
    reasons = _global_reasons(search.federated_where("held"))
    assert reasons, "the absent global leg was dropped silently"
    assert "not running" in reasons[0], reasons
    assert "did not answer within" not in reasons[0], reasons


def test_where_calls_a_refused_global_socket_not_running(cold_global, no_projects):
    """A socket FILE with no listener (a daemon that died without unlinking it):
    `ConnectionRefusedError`, which is absent, not busy."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(dm.socket_path(cold_global)))
    s.close()
    reasons = _global_reasons(search.federated_where("held"))
    assert reasons, "the refused global leg was dropped silently"
    assert "not running" in reasons[0], reasons
    assert "did not answer within" not in reasons[0], reasons


@pytest.mark.timeout(60)
def test_where_still_calls_a_held_global_store_busy(no_projects, monkeypatch):
    """Busy stays busy: a global daemon that answers ping and stalls the op is
    "did not answer within", never "not running"."""
    g = _PingOnlyDaemon(seeded=True)
    try:
        monkeypatch.setenv("RMX_HOME", str(g.root))
        reasons = _global_reasons(search.federated_where("held"))
        assert reasons, "the held global leg was dropped silently"
        assert "did not answer within" in reasons[0], reasons
        assert "not running" not in reasons[0], reasons
    finally:
        g.close()


# ---- #s-3: the real-daemon --degree test r7 #s-4 asked for ------------------

@pytest.mark.timeout(120)
def test_memory_get_degree_renders_the_bundle_from_a_real_daemon(live_project):
    """Graduates r6's `answering` fixture (a faked `daemon.call`) for the
    healthy-path `--degree` evidence. bug-026's NameError lived on exactly the
    branch a HEALTHY daemon takes. No `# rmx:` line: the bundle came from the
    daemon's `context` op, not a degraded fallthrough."""
    r = CliRunner().invoke(cli_mod.main, ["memory", "get", "held_row", "--degree", "1"])
    assert r.exit_code == 0, r.output
    assert r.exception is None, repr(r.exception)
    assert BODY in r.output, r.output
    assert "--- context ---" in r.output, r.output
    tail = r.output.split("--- context ---", 1)[1]
    assert "held_row" in tail, f"no bundle under the context header: {tail!r}"
    assert "# rmx:" not in r.output, f"the bundle degraded: {r.output!r}"


# ---- 3.5 amendment: the PROJECT-store sibling of #s-2 (verbs._call) ---------
#
# `verbs._call` wrapped EVERY transport exception from `daemon.call` as
# `VerbBusyError("… did not answer within Ns (…); the daemon is busy")`. Found
# 2026-10-19 after task 3.4 GREEN: `rmx memory forget` under a pytest tmp root
# printed "did not answer within 120s (AF_UNIX path too long); the daemon is
# busy" — an op that never reached a socket, worded as a timeout on a busy
# daemon. Same lineage as r8 #s-2's global leg (Q11: absent is not busy), one
# store over. ONE classifier, `verbs.classify_transport_error`, words both.
#
# `discovery.daemon_status` is patched to UP in the first three: that is the
# state in which `_call` reaches `daemon.call` at all (`require_daemon` raises
# absent first otherwise), i.e. the race where the status probe said up and the
# socket was gone, refused, or unreachable by the time the op dialled it. The
# socket conditions themselves are real files on disk; the timeout case is a
# real held daemon.

def _status_up(monkeypatch):
    monkeypatch.setattr(discovery, "daemon_status",
                        lambda r, **kw: {"up": True, "busy": False, "pid": 4242})


def _call_error(root: Path, **kw) -> BaseException:
    with pytest.raises(verbs.VerbError) as ei:
        verbs._call(root, "memory_get", {"name": "x", "partition": "p"}, **kw)
    return ei.value


def test_call_names_a_missing_project_socket_not_running(monkeypatch):
    base = _short_dir("rmxm-")
    root = base / ".refmatrix"
    root.mkdir()
    _status_up(monkeypatch)
    try:
        e = _call_error(root, timeout=5.0, retries=0)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    assert "not running" in str(e), str(e)
    assert "did not answer" not in str(e) and "busy" not in str(e), str(e)
    assert isinstance(e, verbs.VerbAbsentError), type(e)


def test_call_names_a_refused_project_socket_not_running(monkeypatch):
    base = _short_dir("rmxr-")
    root = base / ".refmatrix"
    root.mkdir()
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(dm.socket_path(root)))
    s.close()                      # a socket FILE with no listener: a dead daemon
    _status_up(monkeypatch)
    try:
        e = _call_error(root, timeout=5.0, retries=0)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    assert "not running" in str(e), str(e)
    assert "did not answer" not in str(e) and "busy" not in str(e), str(e)
    assert isinstance(e, verbs.VerbAbsentError), type(e)


def test_call_says_a_socket_path_is_too_long_plainly(monkeypatch):
    """macOS `sun_path` is ~104 bytes. A store under a deep root cannot be
    dialled at all; that is neither busy nor absent, and it must not be typed
    absent (absent licenses the in-process store fallback, Q11)."""
    base = _short_dir("rmxl-")
    root = base / ("d" * 120) / ".refmatrix"
    root.mkdir(parents=True)
    assert len(str(dm.socket_path(root))) > 104
    _status_up(monkeypatch)
    try:
        e = _call_error(root, timeout=5.0, retries=0)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    assert "too long" in str(e), str(e)
    assert "did not answer" not in str(e) and "busy" not in str(e), str(e)
    assert not isinstance(e, (verbs.VerbBusyError, verbs.VerbAbsentError)), type(e)


@pytest.mark.timeout(60)
def test_call_still_calls_a_real_timeout_busy():
    """Busy stays busy: a daemon that answers ping and stalls the op."""
    d = _PingOnlyDaemon(seeded=True)
    try:
        e = _call_error(d.root, timeout=1.0, retries=0)
    finally:
        d.close()
    assert isinstance(e, verbs.VerbBusyError), (type(e), str(e))
    assert "did not answer within" in str(e), str(e)


def test_the_global_leg_and_call_share_one_classifier(cold_global, no_projects, monkeypatch):
    """Converged: `search`'s global-leg wording and `verbs._call` go through the
    same `verbs.classify_transport_error` (spy passes through to the real one)."""
    real = verbs.classify_transport_error
    seen: list = []

    def spy(e, *a, **kw):
        seen.append(type(e).__name__)
        return real(e, *a, **kw)
    monkeypatch.setattr(verbs, "classify_transport_error", spy)
    reasons = _global_reasons(search.federated_where("held"))
    assert reasons and "not running" in reasons[0], reasons
    assert seen, "search's global leg words its reason without the shared classifier"
    n = len(seen)
    root = cold_global / "proj" / ".refmatrix"
    root.mkdir(parents=True)
    _status_up(monkeypatch)
    _call_error(root, timeout=5.0, retries=0)
    assert len(seen) > n, "verbs._call words its transport error without the shared classifier"


# ---- 3.5 amendment: bulk-forget's 600 s write and its warning label ---------

def test_memory_write_actions_honour_an_explicit_timeout(monkeypatch, tmp_path):
    """Task 3.4 R3 at the VERB level: `bulk-forget`'s real delete carried 600 s
    before it was routed through `verbs.memory`; the CLI wiring test proves the
    600 reaches the verb, this proves the verb hands it to the daemon call. The
    default for a write with no timeout stays 120 s."""
    _status_up(monkeypatch)
    sent: list = []

    def call(root, op, args=None, timeout=60.0, retries=2, **kw):
        sent.append((op, timeout))
        return {"ok": True, "result": {"forgotten": 0, "ids": []}}
    monkeypatch.setattr(dm, "call", call)
    root = tmp_path / ".refmatrix"
    verbs.memory(root, action="bulk_forget", mtypes=["session-x"], dry_run=False,
                 partition="p", timeout=600.0)
    verbs.memory(root, action="bulk_forget", mtypes=["session-x"], dry_run=False,
                 partition="p")
    assert sent == [("memory_bulk_forget", 600.0), ("memory_bulk_forget", 120.0)], sent


def test_bulk_forget_names_itself_on_a_failed_vector_delete(monkeypatch, tmp_path):
    """The warning names the command the user ran, not its sibling."""
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    monkeypatch.setenv("RMX_PARTITION", "p")

    def recorder(root, action=None, **kw):
        if kw.get("dry_run"):
            return {"ids": [1, 2], "by_mtype": {"session-x": 2}}
        return {"forgotten": 2, "vector_delete_failed": 2}
    monkeypatch.setattr(verbs, "memory", recorder)
    r = CliRunner().invoke(cli_mod.main, ["memory", "bulk-forget", "--mtype", "session-x", "-y"])
    assert r.exit_code == 0, (r.output, r.stderr)
    assert "rmx memory bulk-forget: 2 vector delete(s) FAILED" in r.stderr, (r.output, r.stderr)


# ---- folded from test_task3_6_r9_remedy.py: Task 3.6 (ch-bsd plan-3 r9 remedy) and task 3.7's pin (the verb-it backlog). 

_REPO = Path(__file__).resolve().parent.parent


def _record_kw(monkeypatch, obj, name: str, *keys: str) -> list:
    """29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): a recording wrapper that calls the REAL
    `obj.<name>` through and keeps the budget arguments it was given (`keys`), so a test asserts
    the budget that reached the spawn or the launcher instead of timing the whole command."""
    real = getattr(obj, name)
    seen: list = []

    def recording(*a, **kw):
        rec = {k: kw.get(k) for k in keys}
        rec["arg0"] = a[0] if a else None
        seen.append(rec)
        return real(*a, **kw)

    monkeypatch.setattr(obj, name, recording)
    return seen


def _is_daemon_start(argv) -> bool:
    """The `rmx daemon start` launcher `spawn_daemon_subprocess` runs (its argv ends in
    `daemon start ...`); any other `subprocess.run` in the window is not the spawn."""
    return isinstance(argv, (list, tuple)) and "daemon" in argv and "start" in argv
_SRC = _REPO / "src" / "refmatrix"
_TRANSPORT_WORDS = ("did not answer", "busy")


def _status_up_task3_6_r9_remedy(monkeypatch):
    """The race every #2 probe runs in: the liveness check said UP."""
    monkeypatch.setattr(discovery, "daemon_status",
                        lambda r, **kw: {"up": True, "busy": False, "pid": 4242})


def _refused_root(prefix: str) -> "tuple[Path, Path]":
    base = _short_dir(prefix)
    root = base / "p" / ".refmatrix"
    root.mkdir(parents=True)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(dm.socket_path(root)))
    s.close()                      # a socket FILE with no listener
    return base, root


def _says_not_running(text: str) -> None:
    assert "not running" in text, text
    for w in _TRANSPORT_WORDS:
        assert w not in text, f"{w!r} in {text!r}"


@contextlib.contextmanager
def _held(root: Path):
    """A REAL held daemon: pid alive, socket present, nothing answers."""
    pid = dm.read_pid(root)
    assert pid, f"no daemon pid for {root}"
    os.kill(pid, signal.SIGSTOP)
    try:
        yield pid
    finally:
        os.kill(pid, signal.SIGCONT)


# ---- #2: every store-daemon transport site words through the classifier ----

def test_where_project_leg_names_a_refused_socket_not_running():
    """search.py `_where_one_project` memory leg — 20 lines above the global
    leg r8 fixed, still "memory_search did not answer within 3s"."""
    base, root = _refused_root("rmxw-")
    try:
        _rows, reasons = search._where_one_project(root, "held")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    mem = [r for r in reasons if "memory_search" in r]
    assert mem, reasons
    _says_not_running(mem[0])


def test_federated_query_names_a_refused_socket_not_running(monkeypatch):
    base, root = _refused_root("rmxq-")
    monkeypatch.setattr(search, "_live_roots", lambda: ([root], []))
    try:
        out = search.federated_query("mentions:x")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    reasons = [s.get("reason", "") for s in out["skipped"]]
    assert reasons, out
    _says_not_running(reasons[0])


def test_memory_partition_names_a_refused_socket_not_running(monkeypatch):
    """No replica, status UP, the `partition_list` dial refused: the classifier's
    absent, not "daemon busy … partition_list did not answer"."""
    base, root = _refused_root("rmxm-")
    _status_up_task3_6_r9_remedy(monkeypatch)
    try:
        with pytest.raises(verbs.VerbError) as ei:
            verbs.memory_partition(root, timeout=5.0)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    _says_not_running(str(ei.value))
    assert isinstance(ei.value, verbs.VerbAbsentError), type(ei.value)


@pytest.mark.parametrize("argv", [["derive", "log"], ["derive", "status"]],
                         ids=["derive-log", "derive-status"])
def test_derive_reads_name_a_refused_socket_not_running(argv, monkeypatch):
    """cli.py derive log / derive status: ping said UP (the gate these two use),
    the op's dial was refused. They still degrade to the replica — the NOTE on
    stderr is what must say "not running" rather than "did not answer"."""
    base = _short_dir("rmxd-")
    root = base / "p" / ".refmatrix"
    root.mkdir(parents=True)
    _snapshot(root)                  # a replica, so the degraded read can answer
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(str(dm.socket_path(root)))
    s.close()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setattr(dm, "ping", lambda *a, **k: True)
    try:
        r = CliRunner().invoke(cli_mod.main, argv)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    note = [ln for ln in r.stderr.splitlines() if ln.startswith("# rmx:")]
    assert note, (r.output, r.stderr)
    _says_not_running(note[0])


# The guard lives in tests/transport_guard.py (widened by #r10-amend after r10
# #s-2 planted eight evasions of the r9 version and it passed all of them).

_second_classifiers = _tg.second_classifiers


@pytest.mark.repo_guard("code")
def test_no_site_words_a_daemon_transport_error_itself():
    """AC-5 / AC-R10-4. At 1081a05 the widened guard names `cli.py:1341`
    (focus summarize --promote, through `_memory_daemon_call`) and
    `cli.py:12270` (memory recall's dense leg, `_degrade_or_raise`): both word a
    raw OSError — a refused or missing socket — as "daemon busy"."""
    files = {str(p.relative_to(_SRC)): p.read_text() for p in sorted(_SRC.rglob("*.py"))}
    bad = _second_classifiers(files)
    assert not bad, ("these handlers word a store-daemon transport error themselves; route "
                     "them through verbs.classify_transport_error:\n" + "\n".join(bad))


_HDR = "from refmatrix import daemon as daemon_mod\nfrom refmatrix import verbs\n"
# One plant per evasion shape r10 #s-2 listed, plus the r9 baseline. Each MUST
# be flagged — a clean corpus cannot show the guard can fail.
_PLANTS_FLAGGED = {
    "baseline": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"daemon busy: x did not answer ({e})")
""",
    "fstring_helper": _HDR + """
def _busy_msg(root, e):
    return f"daemon for {root} did not answer ({e})"

def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(_busy_msg(root, e))
""",
    "module_constant": _HDR + """
BUSY_MSG = "daemon busy: %s"

def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except OSError as e:
        raise RuntimeError(BUSY_MSG % e)
""",
    "unlisted_alias": """
import refmatrix.daemon as rd2

def f(root):
    try:
        rd2.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"store is busy ({e})")
""",
    "from_imported_call": """
from refmatrix.daemon import call as dcall

def f(root):
    try:
        dcall(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"daemon did not answer ({e})")
""",
    "dial_wrapper": _HDR + """
def _memory_daemon_call(op, args):
    return daemon_mod.call("/r", op, args)

def f():
    try:
        _memory_daemon_call("memory_add", {})
    except (TimeoutError, OSError) as e:
        raise RuntimeError(f"daemon busy: promote not confirmed ({e})")
""",
    "synonym_down": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"the daemon is down ({e})")
""",
    "synonym_wedged": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"the daemon looks wedged ({e})")
""",
    "mixed_delegate": _HDR + """
def _reason(root, e):
    if isinstance(e, TimeoutError):
        return "daemon wedged"
    return str(verbs.classify_transport_error(e, op="x", root=root, timeout=1.0))

def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(_reason(root, e))
""",
    "mixed_handler": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        if isinstance(e, TimeoutError):
            raise RuntimeError("daemon busy")
        raise verbs.classify_transport_error(e, op="x", root=root, timeout=1.0)
""",
    "discarded_result_N8": _HDR + """
def f(root, pid):
    try:
        daemon_mod.call(root, "ingest_gmd_start", {})
    except OSError as e:
        c = verbs.classify_transport_error(e, op="ingest_gmd_start", root=root, timeout=1.0)
        raise RuntimeError(f"daemon busy (pid={pid}; the ingest job was not accepted)")
""",
    "discarded_bare_call": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except OSError as e:
        verbs.classify_transport_error(e, op="x", root=root, timeout=1.0)
        raise RuntimeError(f"x failed: busy ({e})")
""",
}
# #r11-amend (ch-bsd plan-3 r11 #s-1): four more shapes the r10 guard missed.
_PLANTS_FLAGGED.update({
    "two_level_wrapper": _HDR + """
def _memory_daemon_call(op, args):
    return daemon_mod.call("/r", op, args)

def _subject_upsert(label):
    return _memory_daemon_call("subject_upsert", {"label": label})

def f():
    try:
        _subject_upsert("x")
    except OSError as e:
        raise RuntimeError(f"subject filing not confirmed ({e}); the daemon may still complete it")
""",
    "dict_of_messages": _HDR + """
MSGS = {"busy": "the daemon is busy", "gone": "the daemon is gone"}

def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(MSGS["busy"] + f" ({e})")
""",
    "getattr_dial": _HDR + """
def f(root):
    try:
        getattr(daemon_mod, "call")(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"daemon did not answer ({e})")
""",
    "synonym_no_answer": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"no answer from the store ({e})")
""",
})
# Task 3.7 #folded-r52 (ch-bsd plan-3 r12 #m-1). `two_level_wrapper` defines its
# INNER wrapper first, so mutant Q5 (drop `changed = True`: the fixed point becomes
# one pass in source order) still flags it and survived all 53 tests. The live
# layout that hid r11 #s-1 is OUTER-first (`_subject_upsert` above
# `_memory_daemon_call`). Plus the two r12 evasions most likely in real code.
_PLANTS_FLAGGED.update({
    "two_level_outer_first_Q5": _HDR + """
def f():
    try:
        _subject_upsert("x")
    except OSError as e:
        raise RuntimeError(f"subject filing not confirmed ({e}); the daemon may still complete it")

def _subject_upsert(label):
    return _memory_daemon_call("subject_upsert", {"label": label})

def _memory_daemon_call(op, args):
    return daemon_mod.call("/r", op, args)
""",
    "message_prepared_before_try": _HDR + """
def f(root):
    msg = f"the daemon for {root} did not answer"
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise RuntimeError(msg)
""",
    "local_alias_dial": _HDR + """
def f(root):
    dial = daemon_mod.call
    try:
        dial(root, "x", {})
    except Exception as e:
        raise RuntimeError(f"daemon busy ({e})")
""",
})
_PLANTS_CLEAN = {
    "raises_the_classifier": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        raise verbs.classify_transport_error(e, op="x", root=root, timeout=1.0) from e
""",
    "uses_the_result_in_its_words": _HDR + """
def f(root, pid):
    try:
        daemon_mod.call(root, "x", {})
    except OSError as e:
        c = verbs.classify_transport_error(e, op="x", root=root, timeout=1.0)
        raise RuntimeError(f"{c} (pid={pid}; the daemon may still complete it)") from e
""",
    "clean_delegate": _HDR + """
def _reason(root, e):
    c = verbs.classify_transport_error(e, op="x", root=root, timeout=1.0)
    return f"global store: {c}"

def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception as e:
        return _reason(root, e)
""",
    "silent": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except Exception:
        return None
""",
    "typed_only": _HDR + """
def f(root):
    try:
        daemon_mod.call(root, "x", {})
    except verbs.VerbBusyError as e:
        raise RuntimeError(f"recall not confirmed — daemon busy ({e})")
""",
}


@pytest.mark.parametrize("shape", sorted(_PLANTS_FLAGGED))
def test_the_guard_flags_every_evasion_shape(shape):
    """r10 #s-2: each shape passed the r9 guard. Each must be flagged now."""
    assert _second_classifiers({f"{shape}.py": _PLANTS_FLAGGED[shape]}), (
        f"the guard does not see the {shape!r} evasion")


def test_the_outer_first_plant_kills_mutant_q5():
    """Task 3.7 R52 (ch-bsd plan-3 r12 #m-1): Q5 drops `changed = True` inside the
    fixed-point loop, so it runs one pass in source order. The inner-first plant
    still passed under Q5; the outer-first plant must not."""
    import importlib.util
    import types
    src = Path(_tg.__file__).read_text()
    needle = "                    self.wrappers.add(fname)\n                    changed = True\n"
    mutant = types.ModuleType("transport_guard_q5")
    exec(compile(src.replace(needle, "                    self.wrappers.add(fname)\n"),
                 "transport_guard_q5", "exec"), mutant.__dict__)
    plant = {"p.py": _PLANTS_FLAGGED["two_level_outer_first_Q5"]}
    assert _second_classifiers(plant), "the real guard misses the outer-first plant"
    assert not mutant.second_classifiers(plant), "Q5 survives: the plant does not pin the loop"
    assert mutant.second_classifiers({"p.py": _PLANTS_FLAGGED["two_level_wrapper"]}), (
        "control: the inner-first plant is the one Q5 still flags")


@pytest.mark.parametrize("shape", sorted(_PLANTS_CLEAN))
def test_the_guard_passes_a_handler_that_delegates(shape):
    assert _second_classifiers({f"{shape}.py": _PLANTS_CLEAN[shape]}) == [], shape


def test_ingest_gmd_detach_names_a_refused_socket_not_running(tmp_path, monkeypatch):
    """The behavioural pin r10's N8 survived (cli.py ingest-gmd start op: the
    classifier's result computed and discarded, "daemon busy (pid=…" back)."""
    base, root = _refused_root("rmxi-")
    d = tmp_path / "mem"
    d.mkdir()
    (d / "a.md").write_text("# a\n\nbody\n")
    _status_up_task3_6_r9_remedy(monkeypatch)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setenv("RMX_PARTITION", "p")
    monkeypatch.setenv("RMX_DETACH_WAIT_S", "2")
    try:
        r = CliRunner().invoke(cli_mod.main, ["ingest-gmd", str(d), "--detach"])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    out = r.output + (r.stderr or "")
    assert r.exit_code != 0, out
    assert "not running" in out, out
    assert "daemon busy" not in out, out


# ---- #3: one deadline for the launcher AND the readiness poll ---------------

def _slow_launcher_env(tmp: Path, monkeypatch, delay_s: float) -> None:
    """A `sitecustomize` FIRST on the children's PYTHONPATH that sleeps only in
    the `rmx daemon start` interpreter, then chains the sandbox's own
    `sitecustomize` so the child keeps the sandbox refusal (task 23.0 R4)."""
    site = tmp / "slowsite"
    site.mkdir()
    sandbox_site = _REPO / "tests" / "sandbox_site" / "sitecustomize.py"
    (site / "sitecustomize.py").write_text(
        "import os, sys, time, runpy\n"
        "_argv = list(getattr(sys, 'orig_argv', sys.argv))\n"
        "if 'daemon' in _argv and 'start' in _argv:\n"
        "    time.sleep(float(os.environ.get('RMX_TEST_LAUNCHER_DELAY_S', '0')))\n"
        f"runpy.run_path({str(sandbox_site)!r})\n")
    pp = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH", str(site) + (os.pathsep + pp if pp else ""))
    monkeypatch.setenv("RMX_TEST_LAUNCHER_DELAY_S", str(delay_s))


@pytest.mark.timeout(90)
def test_spawn_holds_one_deadline_for_launcher_and_readiness(monkeypatch):
    """W = 3 s, launcher stalls 20 s: one deadline set at entry fails by ~W.
    At 1acadd2 the launcher alone may take W + 5 = 8 s and then the poll starts
    a fresh W: ~11 s."""
    base = _short_dir("rmxs-")
    root = base / "p" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root)
    s.init()
    s.close()
    _slow_launcher_env(base, monkeypatch, 20.0)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < 3.0 + 2.0` is replaced by the
    # mechanism. The launcher is given only what is left of the ONE 3 s deadline (at 1acadd2 it
    # got W + 5), and the readiness poll finds that deadline already spent: the error says the
    # launcher was killed at it, not that a fresh window ran out.
    launches = _record_kw(monkeypatch, subprocess, "run", "timeout")
    try:
        with pytest.raises(RuntimeError) as ei:
            dm.spawn_daemon_subprocess(root, watch_root=[], wait_for_ready=3.0)
    finally:
        if dm.ping(root):
            dm.stop_daemon(root)
        shutil.rmtree(base, ignore_errors=True)
    starts = [x for x in launches if _is_daemon_start(x["arg0"])]
    assert len(starts) == 1 and 0 < starts[0]["timeout"] <= 3.0, launches
    assert "launcher was still running at the deadline" in str(ei.value), str(ei.value)


@pytest.mark.timeout(120)
def test_promote_with_a_slow_launcher_stays_inside_its_budget(cold_global, live_project,
                                                              monkeypatch, short_read_budget):
    """r9 probe: launcher delay 20 s → promote took 25.24 s against its 10 s
    promise, and said "within 10s" at 25 s."""
    site_root = _short_dir("rmxss-")
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < MEMORY_READ_BUDGET_S + 3.0` is
    # replaced by the mechanism: the spawn's readiness window and the launcher's timeout are
    # what is LEFT of promote's budget, never their own defaults (r9: 25.24 s for a 10 s
    # promise, a 30 s window plus a W + 5 launcher).
    ensures = _record_kw(monkeypatch, hub_mod, "ensure_global_daemon", "wait_for_ready")
    spawns = _record_kw(monkeypatch, dm, "spawn_daemon_subprocess", "wait_for_ready")
    launches = _record_kw(monkeypatch, subprocess, "run", "timeout")
    try:
        _slow_launcher_env(site_root, monkeypatch, 20.0)
        r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    finally:
        shutil.rmtree(site_root, ignore_errors=True)
    assert r.exit_code != 0, r.output
    budget = verbs.MEMORY_READ_BUDGET_S
    assert ensures and all(0 < e["wait_for_ready"] <= budget for e in ensures), ensures
    assert spawns and all(0 < s_["wait_for_ready"] <= budget for s_ in spawns), spawns
    starts = [x for x in launches if _is_daemon_start(x["arg0"])]
    assert starts and all(0 < x["timeout"] <= budget for x in starts), launches


# ---- #4: kill the four surviving mutants ------------------------------------

@pytest.mark.timeout(120)
def test_a_held_real_global_daemon_is_busy_and_never_spawned_over(cold_global, live_project,
                                                                  monkeypatch, short_read_budget):
    """ME (drop the busy branch in `global_write`): a held global store was
    spawned over — the in-process bootstrap hit `Conflicting lock is held` on
    the live catalog, reported as "not running". The 2026-09-14 lock-crash
    shape. REAL global daemon, SIGSTOPped."""
    assert hub_mod.ensure_global_daemon(), "could not start the global daemon"
    spawns: list = []
    real_spawn = dm.spawn_daemon_subprocess

    def spy(*a, **kw):
        spawns.append(a)
        return real_spawn(*a, **kw)
    monkeypatch.setattr(dm, "spawn_daemon_subprocess", spy)
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < MEMORY_READ_BUDGET_S + 3.0` is
    # replaced by the mechanism: every daemon call is one attempt inside promote's budget, and
    # the held global store is judged busy by ONE status probe (no retries), never written to.
    calls = record_transport(monkeypatch, dm)
    statuses = _record_kw(monkeypatch, discovery, "daemon_status", "retries")
    writes = _record_kw(monkeypatch, hub_mod, "global_call", "timeout")
    with _held(cold_global):
        r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    assert r.exit_code != 0, r.output
    assert "busy" in r.output, r.output
    assert "not running" not in r.output, r.output
    # The busy message itself may say "holding the store lock"; the spawn-over
    # symptom is DuckDB's lock conflict from the in-process bootstrap.
    assert "Conflicting lock" not in r.output and "IOException" not in r.output, r.output
    assert spawns == [], f"spawned over a held global store: {spawns}"
    assert_one_deadline(calls, budget=verbs.MEMORY_READ_BUDGET_S)
    global_probes = [st for st in statuses if Path(st["arg0"]) == Path(cold_global)]
    assert global_probes and all(st["retries"] == 0 for st in global_probes), statuses
    assert writes == [], f"wrote to a held global store: {writes}"


@pytest.mark.timeout(120)
def test_promote_cannot_start_a_real_overlong_global_root_within_budget(live_project,
                                                                       monkeypatch, short_read_budget):
    """MD (spawn readiness back to the 30 s default): 30.45 s. No spawn patch —
    a global root whose socket path exceeds AF_UNIX's ~104 bytes cannot start."""
    base = _short_dir("rmxo-")
    groot = base / ("g" * 110)
    groot.mkdir()
    monkeypatch.setenv("RMX_HOME", str(groot))
    assert len(str(dm.socket_path(groot))) > 104
    # 29.4 R3 class B (T0.3 + 29.4c, 2026-11-15): `elapsed < MEMORY_READ_BUDGET_S + 3.0` is
    # replaced by the mechanism MD broke: the spawn's readiness window is what is left of
    # promote's budget, not the 30 s default (MD measured 30.45 s).
    ensures = _record_kw(monkeypatch, hub_mod, "ensure_global_daemon", "wait_for_ready")
    try:
        r = CliRunner().invoke(cli_mod.main, ["memory", "promote", "held_row"])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    assert r.exit_code != 0, r.output
    assert "not running" in r.output, r.output
    assert "Errno" not in r.output.splitlines()[-1], r.output
    budget = verbs.MEMORY_READ_BUDGET_S
    assert ensures and all(0 < e["wait_for_ready"] <= budget for e in ensures), ensures


def test_global_write_types_a_daemon_that_vanished_after_the_probe(cold_global, monkeypatch):
    """ML (`global_write` raises a raw VerbError, classifier bypassed): the
    probe said UP, the socket is gone by the write — absent, said so."""
    _status_up_task3_6_r9_remedy(monkeypatch)
    with pytest.raises(verbs.VerbError) as ei:
        verbs.global_write("memory_add", {"name": "n", "content": "c"}, timeout=5.0)
    assert isinstance(ei.value, verbs.VerbAbsentError), (type(ei.value), str(ei.value))
    assert "not running" in str(ei.value), str(ei.value)


@pytest.mark.timeout(60)
def test_global_write_types_a_stalled_write_busy(monkeypatch):
    """ML's other half: a write that does not answer is busy, typed."""
    g = _PingOnlyDaemon(seeded=True)
    try:
        monkeypatch.setenv("RMX_HOME", str(g.root))
        with pytest.raises(verbs.VerbError) as ei:
            verbs.global_write("memory_add", {"name": "n", "content": "c"}, timeout=2.0)
    finally:
        g.close()
    assert isinstance(ei.value, verbs.VerbBusyError), (type(ei.value), str(ei.value))


def test_memory_write_falls_back_only_on_absent(tmp_path, monkeypatch):
    """MF (`_memory_write` falls back to `local()` on ANY VerbError). Q11: only
    ABSENT may open the store in-process."""
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    monkeypatch.setenv("RMX_PARTITION", "p")
    calls: list = []

    def local():
        calls.append(1)
        return {"forgotten": True}

    def busy(*a, **kw):
        raise verbs.VerbBusyError("held (test)")
    monkeypatch.setattr(verbs, "memory", busy)
    import click
    with pytest.raises(click.ClickException):
        cli_mod._memory_write("forget", local, name="x")
    assert calls == [], "busy fell back to the in-process store"

    def absent(*a, **kw):
        raise verbs.VerbAbsentError("no daemon (test)")
    monkeypatch.setattr(verbs, "memory", absent)
    assert cli_mod._memory_write("forget", local, name="x") == {"forgotten": True}
    assert calls == [1]


@pytest.mark.timeout(120)
def test_a_write_on_a_real_held_project_daemon_never_opens_the_store(live_project,
                                                                     monkeypatch):
    """MF on real daemons: a SIGSTOPped project daemon, `rmx memory forget`.
    The in-process store must never be opened."""
    monkeypatch.setenv("RMX_PARTITION", discovery.store_name(live_project))
    opened: list = []

    def no_store(*a, **kw):
        opened.append(a)
        raise AssertionError("the in-process store was opened under a held daemon")
    monkeypatch.setattr(cli_mod, "_store", no_store)
    with _held(live_project):
        r = CliRunner().invoke(cli_mod.main, ["memory", "forget", "held_row", "--yes"])
    assert opened == [], r.output
    assert r.exit_code != 0, r.output
    assert "busy" in r.output, r.output


# ---- #5: `memory add` bootstraps a store with no daemon and no replica ------

@pytest.mark.timeout(60)
def test_memory_add_bootstraps_a_store_with_no_daemon_and_no_replica(monkeypatch):
    """plan-3 r2 #b-2's promise (cli.py memory_add): "a fresh store has NO daemon
    and the first memory must still land". r9: StaleDuckDBInstanceError …
    "already attached by database rmx_ro" (bug-135)."""
    base = _short_dir("rmxa-")
    root = base / "p" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root)
    s.init()
    s.close()
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    try:
        assert not dm.ping(root)
        assert not (root / "catalog.read.duckdb").exists()
        r = CliRunner().invoke(cli_mod.main, ["memory", "add", "z1", "-c", "bootstrap body"])
        out = r.output + (r.stderr or "")
        assert "rmx_ro" not in out and "StaleDuckDB" not in out, out
        assert r.exit_code == 0, (out, repr(r.exception))
        s = Store(root)
        try:
            with s.with_partition(discovery.store_name(root)):
                m = s.get_memory("z1")
        finally:
            s.close()
        assert m is not None and m["content"] == "bootstrap body", m
    finally:
        shutil.rmtree(base, ignore_errors=True)


# ---- #6: four LEGACY decisions recorded with true reasons --------------------

_REFILED = {
    ("focus", "record"): "harness",
    ("install-hooks",): "operator",
    ("memory", "sync-disk"): "maintenance",
    ("curator", "scan"): "maintenance",
}


def test_four_legacy_reasons_are_true_against_the_code():
    """r9 #m-1. The category IS the decision; a wrong reason is a wrong record.
    - no generated hook runs `focus record` or `install-hooks`;
    - `memory sync-disk` is not the SessionStart/save-state bridge;
    - `curator scan` is driven by the scheduler, not the gmd-curator agent."""
    for path, cat in _REFILED.items():
        got_cat, reason = verbs.LEGACY_UNPAIRED[path]
        assert got_cat == cat, f"{' '.join(path)}: {got_cat!r}, expected {cat!r}"
        assert "generated Claude Code hook" not in reason, (path, reason)
    assert "SessionStart" not in verbs.LEGACY_UNPAIRED[("memory", "sync-disk")][1]
    assert "scheduler" in verbs.LEGACY_UNPAIRED[("curator", "scan")][1]
    hook_src = (_SRC / "hooks.py").read_text() + (_SRC / "search_hooks.py").read_text()
    for cmd in ('"record"', "focus record"):
        assert cmd not in hook_src, f"a generated hook does reference {cmd}"
    sched = (_SRC / "scheduler.py").read_text()
    assert '["curator", "scan"]' in sched


# ---- task 3.7: every verb-it path names its backlog family ------------------

# Mirrors task-3.7-verb-it-backlog.md#families (r9 #b-1). `curator scan` is not
# here: 3.6 #6 re-files it as maintenance (49 paths).
VERB_IT_FAMILIES = {
    "fam-graph-read": {("neighbors",), ("co-occur",), ("top",), ("describe",), ("recall",),
                       ("search-dense",), ("concept", "timeline"), ("pairs", "show")},
    "fam-canon": {("canon", "find"), ("canon", "siblings"), ("canon", "link")},
    "fam-matrix-edit": {("add", "concept"), ("add", "entity"), ("add", "linkage-type"),
                        ("link",), ("unlink",), ("list", "entities"), ("list", "linkages"),
                        ("list", "queries"), ("run",), ("save-query",)},
    "fam-curation": {("protect",), ("unprotect",), ("noise",), ("unnoise",), ("forget",)},
    "fam-focus": {("focus", "tail"), ("focus", "topics"), ("focus", "show"),
                  ("focus", "subject"), ("focus", "subjects"), ("focus", "clear-subject"),
                  ("focus", "composite"), ("focus", "detour"), ("focus", "detours"),
                  ("focus", "return"), ("focus", "clear")},
    "fam-session": {("session", "list"), ("session", "recall"), ("session", "show"),
                    ("session", "stats")},
    "fam-refine": {("refine", "list"), ("refine", "show"), ("refine", "accept"),
                   ("refine", "reject"), ("curator", "drain")},
    "fam-taxonomy": {("taxonomy", "list"), ("taxonomy", "add"), ("taxonomy", "remove")},
}
# Finished plans moved to workflow/finished/plans/ (bf4bee08, 2026-11-26); the 0.87.0 gate
# (full-0870) failed both tests below on FileNotFoundError at the old path.
_SPEC_37 = (_REPO / "workflow" / "finished" / "plans" / "plan-3-verbs-parity-tasks"
            / "task-3.7-verb-it-backlog.md")


def test_every_verb_it_path_names_its_task_3_7_family():
    """r9 #b-1, updated by AC-G1: the `verb-it` set is EMPTY once batch C lands (the
    per-path decision is test_every_one_of_the_49_paths_is_a_twin_…)."""
    left = sorted(p for p, (cat, _r) in verbs.LEGACY_UNPAIRED.items() if cat == "verb-it")
    assert left == [], f"still verb-it: {left}"


# Task 3.7 batch A (#schedule): these families left `verb-it` by gaining verbs.
# Each path is now a twin (CLI_MAP or CLI_ACTIONS) of the verb #decisions names;
# `curator status` (was `hook`) and `focus export` (was `harness`) join them.
_BATCH_A_TWINS = {
    "rmx_focus": VERB_IT_FAMILIES["fam-focus"] | {("focus", "export")},
    "rmx_curate": VERB_IT_FAMILIES["fam-curation"],
    "rmx_taxonomy": VERB_IT_FAMILIES["fam-taxonomy"],
    "rmx_curator": {("curator", "drain"), ("curator", "status")},
}


def test_batch_a_paths_are_twins_of_their_decided_verb_and_left_legacy():
    bad = []
    for vname, paths in _BATCH_A_TWINS.items():
        for path in sorted(paths):
            if path in verbs.LEGACY_UNPAIRED:
                bad.append(f"{' '.join(path)}: still LEGACY_UNPAIRED "
                           f"{verbs.LEGACY_UNPAIRED[path][0]}")
                continue
            twin = vname if verbs.CLI_MAP.get(vname) == path else (
                verbs.CLI_ACTIONS.get(path, (None, None))[0])
            if twin != vname:
                bad.append(f"{' '.join(path)}: twin of {twin!r}, expected {vname}")
    assert not bad, "\n" + "\n".join(bad)


# Task 3.7 batch B: graph-read (less `pairs show`) + `stats` (was `harness`,
# #decisions-r2) → rmx_graph; canon → rmx_canon.
_BATCH_B_TWINS = {
    "rmx_graph": (VERB_IT_FAMILIES["fam-graph-read"] - {("pairs", "show")}) | {("stats",)},
    "rmx_canon": VERB_IT_FAMILIES["fam-canon"],
}


def test_batch_b_paths_are_twins_of_their_decided_verb_and_left_legacy():
    bad = []
    for vname, paths in _BATCH_B_TWINS.items():
        for path in sorted(paths):
            if path in verbs.LEGACY_UNPAIRED:
                bad.append(f"{' '.join(path)}: still LEGACY_UNPAIRED "
                           f"{verbs.LEGACY_UNPAIRED[path][0]}")
                continue
            twin = vname if verbs.CLI_MAP.get(vname) == path else (
                verbs.CLI_ACTIONS.get(path, (None, None))[0])
            if twin != vname:
                bad.append(f"{' '.join(path)}: twin of {twin!r}, expected {vname}")
    assert not bad, "\n" + "\n".join(bad)


@pytest.mark.repo_guard("code", "process")
def test_pairs_show_is_re_decided_as_harness_with_a_true_reason():
    """#fam-graph-read-pairs / AC-family 2: a re-decided path moves to its category
    and its reason no longer says verb-it. Code check behind the reason: no template,
    primer or hook teaches `pairs show`."""
    cat, reason = verbs.LEGACY_UNPAIRED[("pairs", "show")]
    assert cat == "harness", cat
    assert "verb-it" not in reason and "owes" not in reason, reason
    assert "pairs compile" in reason, "the reason names what it inspects"
    taught = (_SRC / "primer.py").read_text() + (_SRC / "hooks.py").read_text() + \
        "".join(p.read_text() for p in (_SRC / "templates").rglob("*.md"))
    assert "pairs show" not in taught


# AC-G2: VERB_IT_FAMILIES mirrors task-3.7 #decisions — per path, the verb it became a
# twin of, or the LEGACY category it was re-decided into.
_DECIDED = {
    "fam-graph-read": {**{p: ("verb", "rmx_graph")
                          for p in VERB_IT_FAMILIES["fam-graph-read"] - {("pairs", "show")}},
                       ("pairs", "show"): ("legacy", "harness")},
    "fam-canon": {p: ("verb", "rmx_canon") for p in VERB_IT_FAMILIES["fam-canon"]},
    "fam-matrix-edit": {p: ("verb", "rmx_matrix") for p in VERB_IT_FAMILIES["fam-matrix-edit"]},
    "fam-curation": {p: ("verb", "rmx_curate") for p in VERB_IT_FAMILIES["fam-curation"]},
    "fam-focus": {p: ("verb", "rmx_focus") for p in VERB_IT_FAMILIES["fam-focus"]},
    "fam-session": {("session", "list"): ("verb", "rmx_session"),
                    ("session", "recall"): ("verb", "rmx_session"),
                    ("session", "show"): ("verb", "rmx_session"),
                    ("session", "stats"): ("legacy", "harness")},
    "fam-refine": {("refine", "list"): ("verb", "rmx_refine"),
                   ("refine", "show"): ("verb", "rmx_refine"),
                   ("refine", "accept"): ("legacy", "operator"),
                   ("refine", "reject"): ("legacy", "operator"),
                   ("curator", "drain"): ("verb", "rmx_curator")},
    "fam-taxonomy": {p: ("verb", "rmx_taxonomy") for p in VERB_IT_FAMILIES["fam-taxonomy"]},
}


@pytest.mark.repo_guard("process")
def test_the_decisions_mirror_the_families_and_the_spec_table():
    """AC-G2: the decision map covers exactly the 49 paths, family by family, and
    45 are verbed + 4 re-decided (#decisions-count)."""
    for fam, paths in VERB_IT_FAMILIES.items():
        assert set(_DECIDED[fam]) == paths, fam
    kinds = [k for d in _DECIDED.values() for k, _ in d.values()]
    assert kinds.count("verb") == 45 and kinds.count("legacy") == 4, kinds
    spec = _SPEC_37.read_text()
    for d in _DECIDED.values():
        for _k, target in d.values():
            if target.startswith("rmx_"):
                assert f"`{target}`" in spec, target


def test_every_one_of_the_49_paths_is_a_twin_of_its_verb_or_in_its_category():
    """AC-G1: no path is left in `verb-it`; each of the 49 is a twin of the verb
    #decisions names or sits in the re-decided category with a reason that no longer
    says verb-it."""
    bad = []
    for fam, decided in _DECIDED.items():
        for path, (kind, target) in sorted(decided.items()):
            name = " ".join(path)
            if kind == "verb":
                twin = target if verbs.CLI_MAP.get(target) == path else (
                    verbs.CLI_ACTIONS.get(path, (None, None))[0])
                if twin != target:
                    bad.append(f"{name}: twin of {twin!r}, expected {target} ({fam})")
                if path in verbs.LEGACY_UNPAIRED:
                    bad.append(f"{name}: still in LEGACY_UNPAIRED")
            else:
                cat, reason = verbs.LEGACY_UNPAIRED.get(path, (None, ""))
                if cat != target:
                    bad.append(f"{name}: category {cat!r}, expected {target!r} ({fam})")
                if "verb-it" in reason or "owes" in reason:
                    bad.append(f"{name}: reason still says verb-it: {reason!r}")
    assert not bad, "\n" + "\n".join(bad)


def test_the_verb_it_category_is_gone():
    """AC-G1: the category is removed once empty, so the shrink-only pin forbids its
    return (`_legacy` refuses an unknown category at import)."""
    assert "verb-it" not in verbs.LEGACY_CATEGORIES
    assert not [p for p, (c, _r) in verbs.LEGACY_UNPAIRED.items() if c == "verb-it"]
    with pytest.raises(ValueError):
        verbs._legacy("verb-it", "probe", ("zz-probe",))


# ---- #r10-amend S1: ONE legacy-partition detector for CLI, MCP and verbs ----
#
# ch-bsd plan-3 r10 #s-1: bug-135's fix made `cached_replica` refuse the writer's
# primary catalog, which was the only thing `verbs.memory_partition` used to see a
# legacy `memory-<project>` partition on a never-snapshotted store. With no daemon
# it now falls to absent → the project partition, while the CLI's own detector
# (`cli._legacy_memory_partition_exists`) still finds the legacy one: MCP
# `rmx_memory_add` lands in `p`, CLI `memory add` in `memory-p`. Split brain.
# Decision: ONE detector, `verbs.legacy_memory_partition_exists(root, legacy)` —
# a read-only open, CLOSED afterwards, never cached — used by both.

def _legacy_store(prefix: str) -> "tuple[Path, Path]":
    """No daemon, no snapshot, a pre-merge `memory-p` partition holding a row."""
    base = _short_dir(prefix)
    root = base / "p" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root)
    s.init()
    with s.with_partition("memory-p"):
        s.add_memory(name="legacy_row", content="pre-merge")
    s.close()
    assert not dm.ping(root)
    assert not (root / "catalog.read.duckdb").exists()
    return base, root


def _get_in(s: Store, part: str, name: str) -> bool:
    with s.with_partition(part):
        return s.get_memory(name) is not None


def test_memory_partition_sees_a_legacy_partition_on_a_never_snapshotted_store():
    base, root = _legacy_store("rmxl1-")
    try:
        assert verbs.memory_partition(root) == "memory-p"
    finally:
        shutil.rmtree(base, ignore_errors=True)


@pytest.mark.timeout(60)
def test_mcp_and_cli_bootstrap_writes_land_in_the_same_partition(monkeypatch):
    """r10 probe_r10_mcp: MCP `rmx_memory_add` → `p`, CLI `memory add` →
    `memory-p`, on the same store state. Both must land in `memory-p`. And the
    detector must leave no attach behind: an in-process WRITE in this same
    process afterwards succeeds (bug-135 stays fixed)."""
    from refmatrix import mcp
    base, root = _legacy_store("rmxl2-")
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    try:
        out = mcp._t_memory_add({"root": str(root), "name": "mcp_row", "content": "via mcp"})
        assert "error" not in out, out
        r = CliRunner().invoke(cli_mod.main, ["memory", "add", "cli_row", "-c", "via cli"])
        assert r.exit_code == 0, (r.output, r.stderr)
        s = Store(root)
        try:
            where = {n: [p for p in ("p", "memory-p") if _get_in(s, p, n)]
                     for n in ("mcp_row", "cli_row")}
            assert where == {"mcp_row": ["memory-p"], "cli_row": ["memory-p"]}, where
            with s.with_partition("memory-p"):
                s.add_memory(name="after_row", content="no stale attach")
        finally:
            s.close()
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_the_legacy_detector_is_shared_closed_and_never_cached(monkeypatch):
    """One helper; it reports the CURRENT state (a legacy partition created after
    the first call is seen by the second — no process cache), and between the
    calls a writer opens the same catalog in-process (no lingering attach)."""
    base = _short_dir("rmxl3-")
    root = base / "p" / ".refmatrix"
    root.parent.mkdir()
    s = Store(root)
    s.init()
    s.close()
    try:
        assert verbs.legacy_memory_partition_exists(root, "memory-p") is False
        s = Store(root)
        with s.with_partition("memory-p"):
            s.add_memory(name="late_legacy", content="x")
        s.close()
        assert verbs.legacy_memory_partition_exists(root, "memory-p") is True
    finally:
        shutil.rmtree(base, ignore_errors=True)


def test_cli_and_verbs_both_use_the_shared_detector(monkeypatch):
    """Converged: the CLI's memory-partition default and `verbs.memory_partition`
    both reach `verbs.legacy_memory_partition_exists` (pass-through spy)."""
    base, root = _legacy_store("rmxl4-")
    real = verbs.legacy_memory_partition_exists
    seen: list = []

    def spy(*a, **kw):
        seen.append(a)
        return real(*a, **kw)
    monkeypatch.setattr(verbs, "legacy_memory_partition_exists", spy)
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.delenv("RMX_PARTITION", raising=False)
    try:
        verbs.memory_partition(root)
        assert seen, "verbs.memory_partition does not use the shared detector"
        n = len(seen)
        r = CliRunner().invoke(cli_mod.main, ["memory", "add", "cli_row2", "-c", "b"])
        assert r.exit_code == 0, (r.output, r.stderr)
        assert len(seen) > n, "the CLI memory-partition default does not use the shared detector"
    finally:
        shutil.rmtree(base, ignore_errors=True)


# ---- #r10-amend M1: bug-135's registry row is closed ------------------------


# ---- #r10-amend S2: the classifier words a WRITE timeout itself -------------

def test_a_write_timeout_is_not_confirmed_and_may_still_complete():
    """`classify_transport_error(write=True)`: a timeout on a WRITE says the
    write is not confirmed and the daemon may still complete it (the request may
    already be in its hands — bsd-plan2-r3 #m-6, formerly `focus summarize
    --promote`'s own words). A read timeout says neither."""
    e = verbs.classify_transport_error(TimeoutError("timed out"), op="memory_add",
                                       root="/r", timeout=5.0, write=True)
    assert isinstance(e, verbs.VerbBusyError), type(e)
    assert "not confirmed" in str(e) and "may still complete" in str(e), str(e)
    r = verbs.classify_transport_error(TimeoutError("timed out"), op="memory_get",
                                       root="/r", timeout=5.0)
    assert isinstance(r, verbs.VerbBusyError), type(r)
    assert "not confirmed" not in str(r) and "may still complete" not in str(r), str(r)


@pytest.mark.parametrize("exc", [ConnectionRefusedError(61, "Connection refused"),
                                 FileNotFoundError(2, "No such file or directory")],
                         ids=["refused", "missing"])
def test_a_write_that_never_reached_a_socket_is_plainly_not_running(exc):
    """A refused or missing socket rules out "may still complete": nothing was
    sent. `write=True` must not add the not-confirmed clause there."""
    e = verbs.classify_transport_error(exc, op="memory_add", root="/r", timeout=5.0, write=True)
    assert isinstance(e, verbs.VerbAbsentError), type(e)
    assert "not running" in str(e), str(e)
    assert "not confirmed" not in str(e) and "may still complete" not in str(e), str(e)


# ---- #r11-amend (ch-bsd plan-3 r11, 999313c) ---------------------------------

@pytest.mark.timeout(60)
def test_subject_filing_on_a_refused_socket_does_not_claim_it_may_still_complete(monkeypatch):
    """r11 #s-1: `focus summarize --promote`'s memory_add leg is classified
    (`write=True`), but its subject-filing leg — two wrappers deep
    (`_subject_upsert` -> `_memory_daemon_call`) — still said "not confirmed …
    the daemon may still complete it" for a REFUSED socket, where nothing was
    sent. Real refused socket file; `daemon_up=True` as the command passes it
    after its status probe (the race)."""
    import click
    base, root = _refused_root("rmxf-")
    monkeypatch.setattr(cli_mod, "_root", lambda: root)
    monkeypatch.setenv("RMX_PARTITION", "p")
    try:
        s = cli_mod._stm("sess-r11", prefer_latest=False)
        s.set_subject("subj-x")
        with pytest.raises(click.ClickException) as ei:
            cli_mod._file_under_active_subject(s, 1, timeout=3.0, retries=0, daemon_up=True)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    msg = ei.value.message
    assert "promoted id=1" in msg, msg
    assert "may still complete" not in msg and "not confirmed" not in msg, msg
    assert "not running" in msg, msg


def test_the_legacy_detector_closes_its_handle(monkeypatch):
    """r11 #m-1 P2: removing the detector's `close()` survived 45 tests, because
    refcounting frees the handle on return. Pin the close itself: every Store
    the detector opens is closed before it returns."""
    base, root = _legacy_store("rmxc-")
    opened: list = []
    closed: list = []
    real_init, real_close = Store.__init__, Store.close

    def rec_init(self, *a, **kw):
        opened.append(id(self))
        real_init(self, *a, **kw)

    def rec_close(self, *a, **kw):
        closed.append(id(self))
        return real_close(self, *a, **kw)
    monkeypatch.setattr(Store, "__init__", rec_init)
    monkeypatch.setattr(Store, "close", rec_close)
    try:
        assert verbs.legacy_memory_partition_exists(root, "memory-p") is True
    finally:
        shutil.rmtree(base, ignore_errors=True)
    assert opened, "the detector opened no Store"
    assert set(opened) <= set(closed), (
        f"the detector returned with {len(set(opened) - set(closed))} Store handle(s) open")


@pytest.mark.timeout(60)
def test_memory_partition_never_guesses_past_an_unreadable_catalog(monkeypatch):
    """r11 #m-1 P8: with no daemon and no snapshot, a catalog that cannot be read
    (another, non-daemon process holds it) must be typed busy — never the
    project partition guessed past it. A REAL second process holds the writer."""
    import subprocess
    import sys
    base, root = _legacy_store("rmxh-")
    holder = subprocess.Popen(
        [sys.executable, "-c",
         "import sys, time; from refmatrix.store import Store; "
         "s = Store(sys.argv[1]); s._connect(); print('held', flush=True); time.sleep(60)",
         str(root)],
        stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        assert not dm.ping(root)
        with pytest.raises(verbs.VerbBusyError) as ei:
            verbs.memory_partition(root, timeout=5.0)
        assert "could not be read" in str(ei.value), str(ei.value)
    finally:
        holder.kill()
        holder.wait()
        shutil.rmtree(base, ignore_errors=True)


def test_summarize_promote_global_goes_through_global_write_within_its_timeout(monkeypatch,
                                                                               tmp_path):
    """r11 observation, orchestrator decision: `focus summarize --promote
    --global` wrote with `hub.global_call("memory_add", args)` directly —
    unbudgeted, ignoring `--timeout`, bypassing the one global-write helper.
    It goes through `verbs.global_write` with its budget bounded by --timeout."""
    from refmatrix import hub as _hub
    monkeypatch.setattr(cli_mod, "_root", lambda: tmp_path / ".refmatrix")
    seen: list = []

    def recorder(op, args, *, timeout=None):
        seen.append((op, timeout))
        return {"id": 7}
    monkeypatch.setattr(verbs, "global_write", recorder)

    def tripwire(*a, **kw):
        raise AssertionError("focus summarize --global dialled hub.global_call directly")
    monkeypatch.setattr(_hub, "global_call", tripwire)
    r = CliRunner().invoke(cli_mod.main, ["focus", "summarize", "-s", "sess-g", "--promote",
                                          "--global", "--timeout", "5"])
    assert seen, (r.output, r.stderr, repr(r.exception))
    op, timeout = seen[0]
    assert op == "memory_add", seen
    assert timeout is not None and timeout <= 5.0, f"budget {timeout!r} does not honour --timeout 5"
    assert r.exit_code == 0, (r.output, r.stderr)
