"""Task 24.2 (plan-24, the mod): the in-daemon verb host and the per-store HTTP socket
`rmxd-http.sock` -- verbs only, run in-process without a self-dial, on bounded lanes of their own,
with a required session, a 25 s synchronous budget, submit-then-poll, and idempotency keys settled
in the write's own transaction.

RED tests from `workflow/finished/plans/plan-24-mod-transport-tasks/task-24.2-daemon-verb-host-http.md`
(`#acceptance` AC-1..AC-16). Written 2026-12-01 by red-242 BEFORE the build; the GREEN builder
makes them pass and never edits them. Each test names its AC; the per-test E line at the base is in
`workflow/implementation_summaries/task-24.2-red-notes.md`.

What is real: a daemon child per store running the shipped `Daemon(root).serve_forever()`, driven
over the real `rmxd-http.sock` by `tests/http_unix_support.py`'s client, and `rmx verb run` as a
real child. The seams (fixture verbs, a writer holder, a fast-exit trigger, a connect spy) are in
that module's docstring and registered in `workflow/test_mock_registry.md`.

Budgets. Nothing sits out a production timeout: a deadline is exercised with `deadline_s: 1` and a
gate, and the 25 s clamp is read off the `timeout` the host hands a probe verb. Two short pauses
are test-sized: 0.5 s so a first request is parked before a duplicate arrives (AC-7, AC-4), and
1.5 s to pass a 1 s deadline (AC-6, AC-13).

AC-1's regression leg ("the line-JSON daemon suites pass unchanged") is the existing suites run
on the GREEN sha, named in the notes; it is not a new test.
"""
from __future__ import annotations

import inspect
import json
import os
import stat
import time
from pathlib import Path

import pytest

from refmatrix import daemon as dm
from refmatrix.store import Store
from refmatrix.stm import Stm
from tests.http_unix_support import (HTTP_SOCKET_NAME, HostStore, NoResponse, key_rows,
                                     memory_rows, replayed, run_verb_cli)
from tests import mod_fixtures
from tests.timing import HANG_GUARD_S, wait_for

S = "S-red242"


# ================================================================================= fixtures ===

@pytest.fixture(scope="module")
def shared():
    """ONE daemon with one cli worker (AC-2's condition) for the tests that hold nothing."""
    st = HostStore("vhs-")
    d = st.start(RMX_DAEMON_CLI_WORKERS=1)
    try:
        yield d
    finally:
        st.close()


@pytest.fixture(scope="module")
def lanes():
    """ONE daemon at the default lane sizes for the tests that park callers in gates. Each test
    uses gate names of its own and frees them in a `finally`."""
    st = HostStore("vhl-")
    d = st.start()
    try:
        yield d
    finally:
        for f in st.fx.glob("*.entered"):                 # free anything a failed test left parked
            (st.fx / (f.name[: -len(".entered")] + ".release")).write_text("1")
        st.close()


@pytest.fixture
def make_store():
    stores: list = []

    def _make(tag: str = "vh-", **kw) -> HostStore:
        stores.append(HostStore(tag, **kw))
        return stores[-1]
    yield _make
    for st in stores:
        st.close()


def _ok(r, status: int = 200) -> dict:
    assert r.status == status, f"expected {status}, got {r.status}: {r.raw[:600]!r}"
    body = r.json
    assert body.get("ok") is True, body
    return body


def _submit_and_settle(client, name: str, args: dict, *, key: str, deadline_s: float = 60):
    """A keyed `mode: submit` request. Answered `202` -> poll the job once and return its body;
    answered anything else (a replay or a refusal at validation) -> that response's body.
    Returns `(status_of_submit, final_body_text)`."""
    r = client.verb(name, args, mode="submit", idempotency_key=key, deadline_s=deadline_s)
    if r.status != 202:
        return r.status, r.raw.decode("utf-8")
    jid = r.json["job_id"]
    p = client.verb("rmx_job", {"job_id": jid, "wait_s": 2})
    body = p.raw.decode("utf-8")
    assert '"running"' not in body, (
        f"the re-submit of {key!r} was RUN again (its job is still running): {body}")
    return 202, body


# ============================================================================ AC-1 (R1) ===

def test_ac1_dispatch_is_one_method_taking_op_args_and_deadline():
    """R1/d2: `Daemon.dispatch(op, args, deadline_s)` is the ONE extracted body `_handle` and the
    host both call. RED at base: `Daemon` has no `dispatch`."""
    assert hasattr(dm.Daemon, "dispatch"), "Daemon.dispatch does not exist (R1, d2)"
    params = list(inspect.signature(dm.Daemon.dispatch).parameters)
    assert params == ["self", "op", "args", "deadline_s"], params


# ============================================================================ R3 / R4 / AC-5 ===

def test_r3_the_http_socket_is_bound_mode_600_and_recorded(shared):
    """R3: `rmxd-http.sock` beside `rmxd.sock`, mode 0o600, recorded in identity.json with its
    byte length and no error."""
    ident = shared.identity()
    path = shared.root / HTTP_SOCKET_NAME
    assert ident.get("http_socket") == str(path), ident.get("http_socket")
    assert ident.get("http_socket_bytes") == len(os.fsencode(str(path)))
    assert ident.get("http_error") is None
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert (shared.root / "rmxd.sock").exists()


def test_r3_rmx_daemon_http_0_disables_the_socket_and_records_why(make_store):
    st = make_store()
    d = st.start(RMX_DAEMON_HTTP="0")
    ident = d.identity()
    assert not (st.root / HTTP_SOCKET_NAME).exists(), "RMX_DAEMON_HTTP=0 still bound the socket"
    assert ident.get("http_socket") is None
    assert ident.get("http_error"), "the identity record does not say why there is no HTTP socket"
    assert dm.ping(st.root, timeout=2, retries=0), "line-JSON must keep serving"


def test_ac5_a_too_long_http_socket_path_fails_loudly_and_line_json_keeps_serving(make_store):
    """R4/AC-5: a root whose `rmxd-http.sock` path is 104+ bytes while `rmxd.sock` is shorter."""
    st = make_store("vhx-", pad_root_to=91)
    line = len(os.fsencode(str(st.root / "rmxd.sock")))
    http = len(os.fsencode(str(st.root / HTTP_SOCKET_NAME)))
    assert line < 104 <= http, f"harness: lengths line={line} http={http}"
    d = st.start()
    assert dm.ping(st.root, timeout=2, retries=0), "line-JSON must serve under the long path"
    ident = d.identity()
    assert ident.get("http_socket") is None, ident.get("http_socket")
    assert ident.get("http_error"), "identity.json has no http_error for the too-long path"
    assert not (st.root / HTTP_SOCKET_NAME).exists()
    log = d.rmxd_log()
    hit = [ln for ln in log.splitlines() if str(st.root / HTTP_SOCKET_NAME) in ln and str(http) in ln]
    assert hit, f"rmxd.log has no line naming the path and its length {http}:\n{log[-1500:]}"


# ======================================================================== AC-2 / AC-3 (R2) ===

def test_ac2_four_concurrent_verbs_answer_200_with_one_cli_worker_and_no_self_dial(shared):
    """R2/d1/d3: in-host `_call` short-circuits to `dispatch`: four concurrent `rmx_context`
    requests all answer 200 on one cli worker, and the daemon made no socket call to its own
    root during them."""
    c = shared.client()
    before = shared.self_dials()
    futs = [c.verb_async("rmx_context", {"ref": f"zz-ac2-{i}"}, session=f"S-ac2-{i}")
            for i in range(4)]
    for f in futs:
        _ok(f.result(HANG_GUARD_S))
    assert shared.self_dials() == before, (
        f"the host dialled its own line-JSON socket {shared.self_dials() - before} time(s)")


def test_ac3_a_snapshot_read_verb_answers_in_host_without_a_second_attach(shared):
    """d8/AC-3: `rmx_graph stats` is a `snapshot_read` verb; with the snapshot rotated between
    calls it still answers, and the daemon log never says `already attached` (bug-135)."""
    c = shared.client()
    for _ in range(3):
        dm.call(shared.root, "snapshot", {"force": True}, timeout=30, retries=0)
        wait_for((shared.root / "catalog.read.duckdb").exists, what="the read snapshot")
        body = _ok(c.verb("rmx_graph", {"action": "stats"}))
        assert "error" not in body["result"], body
    text = shared.rmxd_log() + shared.stderr_tail(20000)
    assert "already attached" not in text, "a second DuckDB attach happened in the host"


def test_ac3_local_write_inside_the_host_raises_verb_error(shared):
    """d8/AC-3: a verb forced onto `local_write` in-host gets `VerbError` (422), never opens
    the writer slot under the writer."""
    r = shared.client().verb("rmx_fx_local_write", {})
    assert r.status == 422, (r.status, r.raw[:400])
    assert r.type == "VerbError", r.json


def test_an_in_host_snapshot_read_leaves_the_mirror_lock_free(shared):
    """bsd-0910 B1 (the pattern `bsd-pattern-long-read-under-the-mirror-lock`): a verb read in the
    host goes `verbs.snapshot_read` -> `Daemon.dispatch` -> `_op_snapshot_read`, whose `fn` may run
    long (every `rmx_scan_prompt`, `rmx_graph`, `rmx_memory` read), so it must not hold the one
    shared mirror connection's use-lock against the daemon's other readers. The fixture verb makes
    a second reader's non-blocking try from a thread of its own while the read's `fn` is running;
    its control makes the same try inside a plain mirror read, so a probe that cannot see a held
    lock fails the test for that reason instead of passing."""
    body = _ok(shared.client().verb("rmx_fx_mirror_probe", {}))
    got = body["result"]
    assert got["mirror_ready"] is True, f"the daemon has no ready mirror to hold: {got}"
    assert got["control_mirror_read_second_reader_got_it"] is False, (
        f"the probe cannot see a held mirror lock: {got}")
    assert got["in_host_read_second_reader_got_it"] is True, (
        f"an in-host snapshot_read held the mirror's use-lock while its fn ran: {got}")


# ============================================================================ AC-4 (R5, R6) ===

_ERROR_ROWS = [
    # id, verb, args, session, status, type
    ("verb-args", "rmx_context", {}, S, 400, "VerbArgsError"),
    ("missing-session", "rmx_fx_echo", {}, None, 400, "SessionRequired"),
    ("foreign-root", "rmx_context", {"ref": "x", "root": "/tmp/rmx-not-this-store"}, S, 400,
     "VerbArgsError"),
    ("session-unresolved", "rmx_fx_raise", {"kind": "SessionUnresolved"}, S, 400,
     "SessionUnresolved"),
    ("verb-error", "rmx_fx_raise", {"kind": "VerbError"}, S, 422, "VerbError"),
    ("verb-absent", "rmx_fx_raise", {"kind": "VerbAbsentError"}, S, 424, "VerbAbsentError"),
    ("verb-busy", "rmx_fx_raise", {"kind": "VerbBusyError"}, S, 503, "VerbBusyError"),
    ("unexpected", "rmx_fx_raise", {"kind": "RuntimeError", "message": "boom-ac4"}, S, 500, None),
]


@pytest.mark.parametrize("case", _ERROR_ROWS, ids=[c[0] for c in _ERROR_ROWS])
def test_ac4_each_error_row_has_its_status_and_a_typed_body(shared, case):
    """R6's table: status AND `error.type`; clients map by `type`, never by status."""
    _id, name, args, session, status, etype = case
    r = shared.client().verb(name, args, session=session)
    assert r.status == status, (r.status, r.raw[:500])
    body = r.json
    assert body.get("ok") is False, body
    assert isinstance(r.error.get("message"), str) and r.error["message"], body
    if etype is not None:
        assert r.type == etype, body
    else:
        assert r.type, body


def test_ac4_a_foreign_root_is_refused_with_the_stores_own_socket_named(shared):
    """d7: the 400 says to use that store's socket."""
    r = shared.client().verb("rmx_context", {"ref": "x", "root": "/tmp/rmx-not-this-store"})
    assert r.status == 400 and "socket" in r.error.get("message", "").lower(), r.json


@pytest.mark.parametrize("method,path,body,status", [
    ("POST", "/v1/verbs/rmx_no_such_verb", {"args": {}, "session": S}, 404),
    ("POST", "/v1/verbs/rmx_fx_hub_only", {"args": {}, "session": S}, 404),   # tier "hub": not routed
    ("POST", "/v1/nope", {"args": {}, "session": S}, 404),
    ("GET", "/v1/verbs/rmx_context", None, 405),
], ids=["unknown-verb", "hub-tier-verb", "unknown-path", "wrong-method"])
def test_ac4_unknown_route_404_and_wrong_method_405(shared, method, path, body, status):
    r = shared.client().request(method, path, body=body)
    assert r.status == status, (r.status, r.raw[:300])


def test_ac4_a_schema_mismatch_answers_409_names_both_hashes_and_runs_nothing(shared):
    real = shared.identity()["verb_hashes"]["rmx_fx_mark"]
    c = shared.client()
    r = c.verb("rmx_fx_mark", {"name": "ac4-mismatch"}, schema="0" * 64)
    assert r.status == 409 and r.type == "SchemaMismatch", (r.status, r.json)
    assert "0" * 64 in r.error["message"] and real in r.error["message"], r.error
    assert not shared.ran("ac4-mismatch"), "a 409 must run nothing"
    _ok(c.verb("rmx_fx_mark", {"name": "ac4-match"}, schema=real))      # control: the right hash runs
    assert shared.ran("ac4-match")


def test_ac4_an_unknown_job_answers_410_unknown_job(shared):
    r = shared.client().verb("rmx_job", {"job_id": "no-such-job"})
    assert r.status == 410 and r.type == "UnknownJob", (r.status, r.json)


def test_ac4_a_second_request_with_a_running_requests_key_answers_425_and_runs_nothing(lanes):
    c = lanes.client()
    first = c.verb_async("rmx_fx_write_gate", {"gate": "in425"}, idempotency_key="k-425",
                         deadline_s=20)
    try:
        lanes.wait_entered("in425", 1)
        r = c.verb("rmx_fx_write_gate", {"gate": "in425"}, idempotency_key="k-425",
                   deadline_s=20)
        assert r.status == 425 and r.type == "InFlight", (r.status, r.json)
        assert r.headers.get("retry-after") == "2", r.headers
        assert lanes.entered("in425") == 1, "the duplicate RAN; a 425 runs nothing"
    finally:
        lanes.release("in425")
    _ok(first.result(HANG_GUARD_S))


def test_ac4_an_unexpected_exception_is_a_500_logged_with_its_traceback(shared):
    r = shared.client().verb("rmx_fx_raise", {"kind": "RuntimeError", "message": "boom-tb-ac4"})
    assert r.status == 500, r.status
    wait_for(lambda: "boom-tb-ac4" in shared.rmxd_log(), what="the 500's log line")
    log = shared.rmxd_log()
    assert "Traceback" in log[log.index("boom-tb-ac4") - 4000: log.index("boom-tb-ac4") + 4000], (
        "the 500 was logged without its traceback")


def test_ac4_a_duckdb_invalidation_in_a_verb_fast_exits_the_daemon(make_store):
    """R6's last row: `_fast_exit_if_invalidated` applies to a host verb's failure."""
    st = make_store()
    d = st.start()
    c = d.client()
    try:
        c.verb("rmx_fx_invalidate", {}, timeout=20)
    except (NoResponse, ConnectionError):
        pass                                     # a reset is the other legitimate view of the exit
    assert d.proc.wait(timeout=HANG_GUARD_S) == 2, "the daemon did not fast-exit (rc 2)"


# ================================================================== AC-6 (R6, R7, d3) ===

def test_ac6_a_read_queued_behind_a_held_read_lane_answers_504_and_never_runs(lanes):
    c = lanes.client()
    held = [c.verb_async("rmx_fx_gate", {"gate": "q504"}, deadline_s=30) for _ in range(4)]
    try:
        lanes.wait_entered("q504", 4)            # the four default read workers are all parked
        late = c.verb_async("rmx_fx_mark", {"name": "q504-late"}, deadline_s=1)
        time.sleep(1.5)                          # test-sized: past the 1 s deadline
    finally:
        lanes.release("q504")
    for f in held:
        _ok(f.result(HANG_GUARD_S))
    r = late.result(HANG_GUARD_S)
    assert r.status == 504, (r.status, r.raw[:300])
    assert not lanes.ran("q504-late"), "a read past its deadline was RUN (bug-116)"


def test_ac6_a_write_held_in_its_op_past_the_deadline_answers_503_not_confirmed_and_lands(make_store):
    st = make_store()
    d = st.start()
    c = d.client()
    d.hold_writer()
    r = c.verb("rmx_memory_add", {"name": "ac6-held", "content": "held write body"},
               deadline_s=1, idempotency_key="k-ac6", timeout=HANG_GUARD_S)
    assert r.status == 503 and r.type == "NotConfirmed", (r.status, r.json)
    msg = r.error["message"]
    assert "may still complete" in msg or "may have completed" in msg, msg
    d.release_writer()
    wait_for(lambda: any("ac6-held" in ln for ln in d.facts_lines()),
             what="the held write to land after the release")
    d.stop()
    assert memory_rows(st.root, "ac6-held") == 1, "a write is never dropped: its effect must land"


def test_ac6_with_the_write_lane_saturated_a_read_still_answers_200(lanes):
    c = lanes.client()
    writes = [c.verb_async("rmx_fx_write_gate", {"gate": "wsat"}, deadline_s=30,
                           idempotency_key=f"k-wsat-{i}") for i in range(4)]
    try:
        lanes.wait_entered("wsat", 4)
        _ok(c.verb("rmx_fx_echo", {}, deadline_s=5))
    finally:
        lanes.release("wsat")
    for f in writes:
        _ok(f.result(HANG_GUARD_S))


@pytest.mark.parametrize("deadline_s,expected", [(60, 25), (None, 25), (5, 5), (25, 25)])
def test_ac6_a_synchronous_deadline_is_clamped_to_25(shared, deadline_s, expected):
    """R7: the host hands the verb `timeout` = the clamped deadline when the caller left it unset."""
    body = _ok(shared.client().verb("rmx_fx_echo", {}, deadline_s=deadline_s))
    assert body["result"]["timeout"] == expected, body["result"]


# ================================================================== AC-7 (R8, d10) ===

_GIT_COMMIT = {"event": "tool", "session": S + "-7a", "tool": "Bash",
               "input": {"command": "git commit -m 'ac7 fixture'"},
               "result": "[main abc1234] ac7 fixture\n 1 file changed, 1 insertion(+)",
               "tool_use_id": "tu-ac7"}


def test_ac7_a_ring_write_keyed_by_tool_use_id_lands_once_also_across_a_restart(make_store):
    st = make_store()
    d = st.start()
    sess = S + "-7a"
    c = d.client()
    first = c.verb("rmx_focus_observe", _GIT_COMMIT, session=sess, idempotency_key="tu-ac7")
    assert not replayed(_ok(first)), first.json
    n1 = len(Stm(st.root, sess).all_events())
    assert n1 >= 1, "the first observe recorded nothing"
    second = _ok(c.verb("rmx_focus_observe", _GIT_COMMIT, session=sess,
                        idempotency_key="tu-ac7"))
    assert second["result"].get("recorded") is False and second["result"].get("replayed") is True, second
    assert len(Stm(st.root, sess).all_events()) == n1, "the duplicate recorded a second event"
    d.kill()
    d2 = st.start()
    third = _ok(d2.client().verb("rmx_focus_observe", _GIT_COMMIT, session=sess,
                                 idempotency_key="tu-ac7"))
    assert third["result"].get("replayed") is True, third
    assert len(Stm(st.root, sess).all_events()) == n1, "a restart re-recorded the event"


def test_ac7_a_catalog_write_leaves_one_row_and_one_key_and_the_repeat_is_replayed(make_store):
    st = make_store()
    d = st.start()
    c = d.client()
    args = {"name": "ac7-mem", "content": "keyed catalog write"}
    first = _ok(c.verb("rmx_memory_add", args, idempotency_key="k-ac7"))
    assert "replayed" not in first or first["replayed"] is False
    second = _ok(c.verb("rmx_memory_add", args, idempotency_key="k-ac7"))
    assert second.get("replayed") is True, second
    d.stop()
    assert memory_rows(st.root, "ac7-mem") == 1
    assert key_rows(st.root, "k-ac7") == 1, "one idempotency_keys row per op of the write"


def test_ac7_a_repeat_while_the_first_is_held_answers_425_then_replayed_after_release(make_store):
    st = make_store()
    d = st.start()
    c = d.client()
    args = {"name": "ac7-held", "content": "held keyed write"}
    d.hold_writer()
    first = c.verb_async("rmx_memory_add", args, idempotency_key="k-ac7c", deadline_s=30)
    time.sleep(0.5)                              # test-sized: let the first park in its op
    dup = c.verb("rmx_memory_add", args, idempotency_key="k-ac7c", deadline_s=30)
    assert dup.status == 425 and dup.type == "InFlight", (dup.status, dup.json)
    assert dup.headers.get("retry-after") == "2", dup.headers
    d.release_writer()
    _ok(first.result(HANG_GUARD_S))
    again = _ok(c.verb("rmx_memory_add", args, idempotency_key="k-ac7c"))
    assert again.get("replayed") is True, again
    d.stop()
    assert memory_rows(st.root, "ac7-held") == 1


def test_r8_an_idempotency_key_over_128_characters_is_refused_400_and_runs_nothing(shared):
    r = shared.client().verb("rmx_fx_mark", {"name": "ac7-longkey"}, idempotency_key="k" * 129)
    assert r.status == 400, (r.status, r.raw[:300])
    assert not shared.ran("ac7-longkey"), "a 129-character key RAN the verb"
    ok = shared.client().verb("rmx_fx_mark", {"name": "ac7-key128"}, idempotency_key="k" * 128)
    _ok(ok)                                              # control: 128 is the limit, inclusive


# ================================================================== AC-8 (R9) ===

def test_ac8_each_request_leaves_one_mod_row_in_cli_log(shared):
    c = shared.client()
    sessions = [f"S-ac8-{i}" for i in range(4)]
    futs = [c.verb_async("rmx_context", {"ref": f"zz-ac8-secret-{i}"}, session=s,
                         caller={"hook_event": "UserPromptSubmit", "prompt_id": f"p-{i}"})
            for i, s in enumerate(sessions)]
    for f in futs:
        _ok(f.result(HANG_GUARD_S))

    def rows():
        return [r for r in shared.cli_rows() if r.get("session") in sessions]
    wait_for(lambda: len(rows()) >= 4, what="four `mod` rows in cli.log")
    got = rows()
    assert len(got) == 4, got
    for r in got:
        assert r.get("invocation") == "mod" and r.get("cmd") == "verb rmx_context", r
        assert r.get("hook_event") == "UserPromptSubmit"
        assert r.get("prompt_id") == f"p-{sessions.index(r['session'])}"
        assert r["wall_ms"] >= r["queue_ms"] >= 0, r
        assert r["t_end_ms"] >= r["t_start_ms"], r
        assert "argv" not in r and "zz-ac8-secret" not in json.dumps(r), (
            "the row carries argv or the args body")


@pytest.mark.parametrize("event,logged", [("SubagentStart", "SubagentStart"),
                                          ("InstructionsLoaded", "InstructionsLoaded"),
                                          ("NotARealHookEvent", "other")])
def test_ac8_a_hook_event_is_kept_when_known_else_other_with_the_raw_value_beside(
        shared, event, logged):
    sess = f"S-ac8-ev-{event}"
    _ok(shared.client().verb("rmx_fx_echo", {}, session=sess, caller={"hook_event": event}))
    wait_for(lambda: [r for r in shared.cli_rows() if r.get("session") == sess],
             what="the row")
    row = [r for r in shared.cli_rows() if r.get("session") == sess][0]
    assert row.get("hook_event") == logged, row
    if logged == "other":
        assert event in json.dumps(row), f"the raw value {event!r} is nowhere in the row: {row}"


def _mod_header_problems(row: dict, sent: "dict[str, str | None]") -> "list[str]":
    """Task 24.7 d8: the row's `mod_version` / `mod_provenance` are the request's
    `X-Rmx-Mod-Version` / `X-Rmx-Mod-Provenance` (null when the request sent none)."""
    return [f"{field} is {row.get(field)!r}, the request sent {sent.get(field)!r}"
            for field in ("mod_version", "mod_provenance") if row.get(field) != sent.get(field)]


def test_the_mod_headers_land_in_the_requests_cli_log_row(shared):
    """Task 24.7 d8, AC-4 (red-247; a pin, green at HEAD by design: 24.2 built the host half,
    `verbs_host.py:768`): a request with `X-Rmx-Mod-Version` and `X-Rmx-Mod-Provenance` leaves
    both in its `cli.log` row, and one without reads null: `rmx mod status` reads these rows. The
    planted case: the header-less row checked against the sent values is reported."""
    c = shared.client()
    sent = {"mod_version": "0.0.0-red247", "mod_provenance": "rmx@tangentland"}
    with_h = c.request("POST", "/v1/verbs/rmx_fx_echo",
                       body={"args": {}, "session": "S-247-with"},
                       headers={"X-Rmx-Mod-Version": sent["mod_version"],
                                "X-Rmx-Mod-Provenance": sent["mod_provenance"]})
    _ok(with_h)
    _ok(c.verb("rmx_fx_echo", {}, session="S-247-without"))

    def row(sess):
        got = [r for r in shared.cli_rows() if r.get("session") == sess]
        return got[0] if got else None
    wait_for(lambda: row("S-247-with") and row("S-247-without"), what="both `mod` rows")
    assert _mod_header_problems(row("S-247-with"), sent) == [], row("S-247-with")
    none = {"mod_version": None, "mod_provenance": None}
    assert _mod_header_problems(row("S-247-without"), none) == [], row("S-247-without")
    assert len(_mod_header_problems(row("S-247-without"), sent)) == 2, (
        "the planted case: the header-less row passed against the sent values")


# ================================================================== AC-9 (R10) ===

def test_ac9_a_fast_exit_mid_request_resets_the_client_and_the_respawn_serves_again(make_store):
    st = make_store()
    d = st.start()
    c = d.client()
    mid = c.verb_async("rmx_fx_gate", {"gate": "ac9"}, deadline_s=30)
    d.wait_entered("ac9", 1)
    d.fast_exit()
    with pytest.raises(ConnectionError):                  # NoResponse is one; so is a reset
        mid.result(HANG_GUARD_S)
    assert d.proc.wait(timeout=HANG_GUARD_S) == 2
    assert d.http_path.exists(), "a fast-exit leaves the socket file (R10)"
    d2 = st.start()                                       # the launchd respawn
    _ok(d2.client().verb("rmx_fx_echo", {}))


# ================================================================== AC-10 (R11) ===

def test_ac10_verb_run_leaves_the_same_note_and_body_with_the_daemon_up_and_absent(make_store):
    st = make_store()
    sess = "S-ac10"
    d = st.start()
    up = run_verb_cli(st.root, "rmx_focus_note", {"text": "ac10 the same note"}, session=sess)
    assert up.rc == 0, (up.rc, up.out, up.err)
    d.stop()
    wait_for(lambda: not dm.ping(st.root, timeout=0.3, retries=0), what="the daemon to be absent")
    absent = run_verb_cli(st.root, "rmx_focus_note", {"text": "ac10 the same note"}, session=sess)
    assert absent.rc == 0, (absent.rc, absent.out, absent.err)
    assert json.loads(up.out) == json.loads(absent.out), (up.out, absent.out)
    notes = [e for e in Stm(st.root, sess).all_events() if e.get("kind") == "reason"]
    assert len(notes) == 2 and notes[0]["terse"] == notes[1]["terse"], notes


def test_ac10_verb_run_against_a_busy_daemon_exits_3_and_opens_no_catalog(make_store):
    st = make_store()
    d = st.start()
    d.freeze()                                            # alive, not answering: busy, not absent
    try:
        busy = run_verb_cli(st.root, "rmx_focus_note", {"text": "ac10 busy"}, session="S-ac10b")
    finally:
        d.thaw()
    assert busy.rc == 3, (busy.rc, busy.out, busy.err)
    assert busy.opened == [], f"a busy daemon was met by an in-process catalog open: {busy.opened}"


# ================================================================== AC-11 (d4) ===

def test_ac11_idle_and_half_sent_connections_hold_no_lane_thread(shared):
    """d4: more idle connections than ALL lanes have threads (4+4+2+2+16 = 28) and a few half-sent
    requests; a fresh client's verb still answers."""
    c = shared.client()
    idle = [c.open_idle() for _ in range(40)]
    half = []
    for _ in range(3):
        s = c.open_idle()
        s.sendall(b"POST /v1/verbs/rmx_fx_echo HTTP/1.1\r\nHost: rmx\r\nContent-Le")
        half.append(s)
    try:
        _ok(c.verb("rmx_fx_echo", {}, deadline_s=5, timeout=20))
    finally:
        for s in idle + half:
            s.close()


# ================================================================== AC-12 (d6) ===

def test_ac12_a_verb_reading_caller_inside_the_lane_sees_the_requests_session(shared):
    c = shared.client()
    futs = {f"S-ac12-{i}": c.verb_async("rmx_fx_echo", {}, session=f"S-ac12-{i}",
                                        caller={"hook_event": "PreToolUse",
                                                "prompt_id": f"p{i}", "agent_id": f"a{i}"})
            for i in range(8)}
    for sess, f in futs.items():
        i = sess.rsplit("-", 1)[1]
        got = _ok(f.result(HANG_GUARD_S))["result"]["caller"]
        assert got is not None, "verbs.CALLER is unset inside the lane thread (d6)"
        assert got["session"] == sess and got["in_host"] is True, got
        assert got["hook_event"] == "PreToolUse" and got["prompt_id"] == f"p{i}", got
        assert got["agent_id"] == f"a{i}" and got["invocation"] == "mod", got


# ================================================================== AC-13 (R13, d3) ===

def test_ac13_a_submitted_verb_answers_202_at_once_then_polls_running_then_done(lanes):
    c = lanes.client()
    r = c.verb("rmx_fx_gate", {"gate": "j1"}, mode="submit", deadline_s=600)
    body = _ok(r, 202)
    jid = body["job_id"]
    try:
        running = _ok(c.verb("rmx_job", {"job_id": jid, "wait_s": 1}))
        assert running["result"]["status"] == "running", running
    finally:
        lanes.release("j1")
    done = _ok(c.verb("rmx_job", {"job_id": jid, "wait_s": 10}))
    assert done["result"]["status"] == "done" and done["result"]["result"]["gate"] == "j1", done


def test_ac13_after_a_daemon_restart_a_job_id_answers_unknown_job(make_store):
    st = make_store()
    d = st.start()
    jid = _ok(d.client().verb("rmx_fx_gate", {"gate": "jr"}, mode="submit", deadline_s=600),
              202)["job_id"]
    d.kill()
    d2 = st.start()
    r = d2.client().verb("rmx_job", {"job_id": jid, "wait_s": 1})
    assert r.status == 410 and r.type == "UnknownJob", (r.status, r.json)


def test_ac13_three_waiting_polls_and_a_long_read_job_leave_a_synchronous_verb_answering(lanes):
    c = lanes.client()
    jid = _ok(c.verb("rmx_fx_gate", {"gate": "j2"}, mode="submit", deadline_s=600), 202)["job_id"]
    lanes.wait_entered("j2", 1)
    polls = [c.verb_async("rmx_job", {"job_id": jid, "wait_s": 8}) for _ in range(3)]
    try:
        time.sleep(0.5)                                   # test-sized: the polls are parked
        assert not any(p.done() for p in polls), "a poll returned before its job ended"
        _ok(c.verb("rmx_context", {"ref": "zz-ac13"}, deadline_s=10))
    finally:
        lanes.release("j2")
    for p in polls:
        _ok(p.result(HANG_GUARD_S))


def test_ac13_a_write_job_starts_while_two_read_jobs_hold_the_read_job_lane(lanes):
    c = lanes.client()
    try:
        for g in ("jr1", "jr2"):
            _ok(c.verb("rmx_fx_gate", {"gate": g}, mode="submit", deadline_s=600), 202)
        lanes.wait_entered("jr1", 1)
        lanes.wait_entered("jr2", 1)
        _ok(c.verb("rmx_fx_write_gate", {"gate": "jw"}, mode="submit", deadline_s=600,
                   idempotency_key="k-jw"), 202)
        lanes.wait_entered("jw", 1)                       # started with both read jobs still held
    finally:
        for g in ("jr1", "jr2", "jw"):
            lanes.release(g)


def test_ac13_a_write_submit_without_a_key_answers_400_and_runs_nothing(lanes):
    r = lanes.client().verb("rmx_fx_write_gate", {"gate": "jnokey"}, mode="submit",
                            deadline_s=600)
    assert r.status == 400, (r.status, r.raw[:300])
    assert lanes.entered("jnokey") == 0, "a keyless write submit RAN"


def test_ac13_a_full_wait_lane_answers_503_at_once(lanes):
    c = lanes.client()
    jid = _ok(c.verb("rmx_fx_gate", {"gate": "jf"}, mode="submit", deadline_s=600), 202)["job_id"]
    lanes.wait_entered("jf", 1)
    polls = [c.verb_async("rmx_job", {"job_id": jid, "wait_s": 6}) for _ in range(16)]
    try:
        time.sleep(0.7)                                   # test-sized: all 16 polls are parked
        r = c.verb("rmx_job", {"job_id": jid, "wait_s": 1}, timeout=5)
        assert r.status == 503, (r.status, r.raw[:300])
    finally:
        lanes.release("jf")
    for p in polls:
        p.result(HANG_GUARD_S)


def test_ac13_a_read_job_past_its_deadline_is_abandoned_and_a_write_job_is_not_confirmed(lanes):
    c = lanes.client()
    rj = _ok(c.verb("rmx_fx_gate", {"gate": "jdr"}, mode="submit", deadline_s=1), 202)["job_id"]
    wj = _ok(c.verb("rmx_fx_write_gate", {"gate": "jdw"}, mode="submit", deadline_s=1,
                    idempotency_key="k-jdw"), 202)["job_id"]
    try:
        time.sleep(1.5)                                   # test-sized: past both 1 s deadlines
        rbody = c.verb("rmx_job", {"job_id": rj, "wait_s": 5}).raw.decode()
        wbody = c.verb("rmx_job", {"job_id": wj, "wait_s": 5}).raw.decode()
    finally:
        lanes.release("jdr")
        lanes.release("jdw")
    assert "DeadlineExceeded" in rbody, rbody
    assert "NotConfirmed" in wbody, wbody


# ================================================================== AC-14 (d10, d10c) ===

_ADD14 = {"name": "ac14-mem", "content": "ac14 keyed catalog write"}


def test_ac14_killed_before_the_commit_the_resubmit_runs_the_write_exactly_once(make_store):
    st = make_store()
    d = st.start()
    d.hold_writer()                                       # the op parks before its transaction
    _ok(d.client().verb("rmx_memory_add", _ADD14, mode="submit", idempotency_key="k14a",
                        deadline_s=60), 202)
    d.kill()
    d2 = st.start()
    status, body = _submit_and_settle(d2.client(), "rmx_memory_add", _ADD14, key="k14a")
    assert status == 202 and '"done"' in body and not replayed(json.loads(body)), (status, body)
    d2.stop()
    assert memory_rows(st.root, "ac14-mem") == 1
    assert key_rows(st.root, "k14a") == 1


def test_ac14_killed_after_the_commit_the_resubmit_is_replayed_and_there_is_one_effect(make_store):
    st = make_store()
    d = st.start()
    _ok(d.client().verb("rmx_memory_add", _ADD14, mode="submit", idempotency_key="k14b",
                        deadline_s=60), 202)
    wait_for(lambda: any('"idempotency"' in ln and "k14b" in ln for ln in d.facts_lines()),
             what="the key's idempotency event (the effect committed)")
    d.kill()                                              # the client never read the response
    d2 = st.start()
    status, body = _submit_and_settle(d2.client(), "rmx_memory_add", _ADD14, key="k14b")
    assert replayed(json.loads(body)), (status, body)
    d2.stop()
    assert memory_rows(st.root, "ac14-mem") == 1
    assert key_rows(st.root, "k14b") == 1


def test_ac14_a_not_confirmable_write_killed_mid_run_answers_not_confirmed_and_does_not_run(
        make_store):
    st = make_store()
    d = st.start()
    _ok(d.client().verb("rmx_fx_unconfirmable", {"gate": "u14"}, mode="submit",
                        idempotency_key="k14c", deadline_s=600), 202)
    d.wait_entered("u14", 1)
    pending = st.root / "idempotency-pending.jsonl"
    wait_for(lambda: pending.exists() and "k14c" in pending.read_text(),
             what="the fsynced pending marker for the key")
    d.kill()
    d2 = st.start()
    status, body = _submit_and_settle(d2.client(), "rmx_fx_unconfirmable", {"gate": "u14"},
                                      key="k14c", deadline_s=600)
    assert "NotConfirmed" in body, (status, body)
    assert d2.runs("u14") == ["start"], f"the not-confirmable write was RUN again: {d2.runs('u14')}"


# ================================================================== AC-15 (d10b) ===

def _insert_key(con, key: str, age_days: float) -> None:
    row = con.execute("SELECT data_type FROM information_schema.columns "
                      "WHERE table_name='idempotency_keys' AND column_name='key_ts'").fetchone()
    assert row is not None, "the catalog has no idempotency_keys.key_ts (d10b: its DDL is missing)"
    ts = time.time() - age_days * 86400
    if "TIMESTAMP" in str(row[0]).upper():
        import datetime
        ts = datetime.datetime.fromtimestamp(ts)
    con.execute("INSERT INTO idempotency_keys(key, verb, key_ts, result_json) VALUES (?,?,?,?)",
                (key, "rmx_memory_add", ts, "{}"))


def test_ac15_a_rebuild_from_the_log_restores_keys_so_a_resubmit_is_replayed(make_store):
    st = make_store()
    d = st.start()
    args = {"name": "ac15-mem", "content": "ac15 keyed catalog write"}
    _ok(d.client().verb("rmx_memory_add", args, idempotency_key="k-ac15"))
    wait_for(lambda: any('"idempotency"' in ln and "k-ac15" in ln for ln in d.facts_lines()),
             what="the key's idempotency event in facts.log")
    d.stop()
    s = Store(st.root)
    try:
        s.rebuild_index_from_log()
    finally:
        s.close()
    d2 = st.start()
    again = _ok(d2.client().verb("rmx_memory_add", args, idempotency_key="k-ac15"))
    assert again.get("replayed") is True, again
    d2.stop()
    assert memory_rows(st.root, "ac15-mem") == 1
    assert key_rows(st.root, "k-ac15") == 1


def test_ac15_dump_catalog_to_log_emits_only_the_keys_inside_retention(tmp_path):
    root = tmp_path / ".refmatrix"
    s = Store(root)
    try:
        s.init()
        con = s._connect()
        _insert_key(con, "k-six-days", 6)
        _insert_key(con, "k-eight-days", 8)
        s.dump_catalog_to_log()
        lines = (root / "facts.log").read_text(encoding="utf-8").splitlines()
    finally:
        s.close()
    keyed = [ln for ln in lines if '"idempotency"' in ln]
    assert any("k-six-days" in ln for ln in keyed), "the 6-day key is not in the dumped log"
    assert not any("k-eight-days" in ln for ln in lines), "the 8-day key outlived its 7-day keep"


def test_ac15_a_replica_merge_of_two_slots_holding_one_key_keeps_one_row(tmp_path):
    import duckdb
    from refmatrix.replica_merge import merge_slots
    from tests.test_replica_merge import _make_slot, _seed_baseline
    a, b, out = tmp_path / "a.duckdb", tmp_path / "b.duckdb", tmp_path / "merged.duckdb"
    for p, age in ((a, 1), (b, 2)):
        _make_slot(p)
        _seed_baseline(p)
        con = duckdb.connect(str(p))
        try:
            _insert_key(con, "k-merge", age)
        finally:
            con.close()
    merge_slots(a, b, out)
    con = duckdb.connect(str(out), read_only=True)
    try:
        n = con.execute("SELECT count(*) FROM idempotency_keys WHERE key='k-merge'").fetchone()[0]
    finally:
        con.close()
    assert n == 1, f"the merge kept {n} rows for one key"


# ================================================== the production start path (GREEN, L421 (7)) ===

def test_the_launchd_start_registers_the_host_so_identity_and_ping_carry_the_verb_hashes():
    """ADR 0008 #host-registration: the engine never imports `verbs`, so a daemon has verb hashes
    only when its process imported the host before serving. launchd runs `rmx daemon start
    --no-detach` (the plist's argv, `RMX_SUPERVISED=1`); that command imports the host itself.
    Without that import the record carries no hashes and the ping no `verb_schema_hash`.
    Written by green-242 for the lead's condition on the test_store_identity child edit."""
    import signal
    import subprocess
    from refmatrix import verbs
    from tests.held_writer import QUIET_ENV
    from tests.task21_1_support import rmx_bin, rmx_env
    st = HostStore("vhp-")
    log = open(st.base / "launchd-start.log", "wb")
    proc = subprocess.Popen([rmx_bin(), "daemon", "start", "--no-detach"],
                            env=rmx_env(st.root, RMX_SUPERVISED="1", **QUIET_ENV),
                            cwd=str(st.root.parent), stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_for(lambda: proc.poll() is not None or dm.ping(st.root, timeout=0.5, retries=0),
                 what="`rmx daemon start --no-detach` to answer ping")
        assert proc.poll() is None, (st.base / "launchd-start.log").read_text(errors="replace")
        ident = json.loads((st.root / "identity.json").read_text(encoding="utf-8"))
        all_hash, per_verb = verbs.verb_schema_hashes()
        assert ident["verb_hashes"] == per_verb, (
            f"identity.json carries {len(ident['verb_hashes'] or {})} verb hashes "
            f"(http_error={ident.get('http_error')!r}): the start path did not import the host")
        assert ident["verb_schema_hash"] == all_hash
        ping = dm.call(st.root, "ping", {}, timeout=10, retries=0)["result"]
        assert ping.get("verb_schema_hash") == all_hash, ping
        assert ident.get("http_socket") and (st.root / HTTP_SOCKET_NAME).exists(), ident
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
            try:
                proc.wait(timeout=HANG_GUARD_S)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=HANG_GUARD_S)
        log.close()
        st.close()


# ======================================================== task 24.5 R13: the recorded bodies ===

STORE_FIXTURE = "store_bodies.ts"


def _record_store_bodies(st: HostStore) -> dict:
    """One recording of the bodies 24.5's TS tests answer `$.http.fetch` / `$.process.run` with,
    from a REAL daemon on `st` (task 24.5 R13): a verb dict (AC-13), a 422 `VerbError` (AC-13),
    a 503 `VerbBusyError` (R4, AC-6: the TS tests derive `NotConfirmed` / `InFlight` from its
    envelope), the store identity (R6), a submit, a running and a done poll (AC-14), the identity
    file a graceful stop leaves (R6: `stopped_at`), and `rmx verb run --json`'s stdout with the
    daemon absent (d5, R4)."""
    d = st.start()
    c = d.client()

    def rec(r) -> dict:
        return {"status": r.status, "body": r.json}

    out: dict = {}
    try:
        out["context_200"] = rec(c.verb("rmx_context", {"ref": "x"}, session=S))
        out["verb_error_422"] = rec(c.verb("rmx_fx_raise", {"kind": "VerbError",
                                                            "message": "the verb failed"},
                                           session=S))
        out["verb_busy_503"] = rec(c.verb("rmx_fx_raise", {"kind": "VerbBusyError",
                                                           "message": "the daemon is busy"},
                                          session=S))
        out["store_identity_200"] = rec(c.verb("rmx_store_identity", {}, session=S))
        sub = c.verb("rmx_fx_gate", {"gate": "rec245"}, mode="submit", deadline_s=600, session=S)
        out["submit_202"] = rec(sub)
        jid = sub.json["job_id"]
        try:
            d.wait_entered("rec245")
            out["job_running"] = rec(c.verb("rmx_job", {"job_id": jid, "wait_s": 1}, session=S))
        finally:
            d.release("rec245")
        out["job_done"] = rec(c.verb("rmx_job", {"job_id": jid, "wait_s": 10}, session=S))
    finally:
        d.stop()
    out["identity_file_stopped"] = json.loads((st.root / "identity.json").read_text("utf-8"))
    wait_for(lambda: not dm.ping(st.root, timeout=0.3, retries=0), what="the daemon to be absent")
    run = run_verb_cli(st.root, "rmx_context", {"ref": "x"}, session=S)
    out["verb_run_context_absent"] = {"exit": run.rc, "stdout": json.loads(run.out)}
    subs = {str(st.root): "<store_root>", str(st.root.parent): "<project_root>",
            str(st.base): "<base>"}
    return mod_fixtures.normalise(out, subs)


def test_the_recorded_store_bodies_are_what_the_host_answers(make_store):
    """task 24.5 R13 (a guard, green at HEAD by design): `mod/tests/fixtures/store_bodies.ts` is
    a recording of THIS host. Two recordings on two fresh stores must agree (a volatile field the
    normaliser misses fails here, never as a flaky fixture), and the committed file must equal
    them. The planted case: the committed text with one byte changed is reported."""
    first = _record_store_bodies(make_store("rsa-"))
    second = _record_store_bodies(make_store("rsb-"))
    assert first == second, ("two recordings differ: a field the normaliser does not cover "
                             f"moves between runs:\n{json.dumps([first, second], indent=1)[:6000]}")
    fresh = mod_fixtures.render("STORE_BODIES", "tests/test_verb_host_http.py", first)
    text = mod_fixtures.committed(STORE_FIXTURE)
    assert mod_fixtures.mismatch(fresh, mod_fixtures.one_byte_edit(fresh), STORE_FIXTURE), (
        "the planted one-byte edit was not reported: the comparison cannot fail")
    problem = mod_fixtures.mismatch(fresh, text, STORE_FIXTURE)
    assert problem is None, problem


# ============================================================ 24.6 AC-1 (R1, d4), red-246 ===
#
# The mod's `prompt.submit` asks for the scan and the recall as PUSHES: a verb call over the
# store's HTTP socket whose `caller.hook_event` is `UserPromptSubmit` is the push the shell hook
# is (31.5's capture record, U1's hold-out and the delivered events), and the same two verbs with
# no `hook_event` are pulls that write none. The store is the hook ACs' served fixture store
# (`tests/test_use_observations.py::uo`: a real daemon over a real corpus, memories and cue
# terms); the requests are the mod's own (`session` the mod's, `caller` the ids it sends).

from tests.http_unix_support import HttpUnixClient  # noqa: E402
from tests.test_use_observations import (  # noqa: E402,F401  (the fixture and its helpers)
    RECALL_PROMPT, SCAN_PROMPT, rate, uo)


def _capture_rows(root: Path, session: str) -> "list[dict]":
    out = []
    d = root / "injection-capture"
    for p in sorted(d.glob("capture-*.jsonl")) if d.is_dir() else []:
        out += [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]
    return [r for r in out if r.get("session") == session]


def test_a_push_over_http_writes_one_capture_row_per_verb_and_withholds_a_held_out_item(uo):
    """AC-1 (R1, d4): over `rmxd-http.sock`, `rmx_scan_prompt` and `rmx_memory_recall` called with
    `caller.hook_event = "UserPromptSubmit"` write ONE capture row each (channels `scan_prompt`
    and `prompt_recall`, invocation `mod`) and, at hold-out rate 1, withhold an eligible item (the
    scan's text is shorter than a pull's, and a `held_out` row carries the session); the same two
    calls with no `hook_event` write no capture row and hold nothing out. HEAD:
    `rmx_memory_recall`'s push half stays in `cli.memory_cmds._RecallCall`, so the recall writes
    no capture row (`AssertionError: rmx_memory_recall: expected 1 capture row, received 0`)."""
    root = uo["root"]
    client = HttpUnixClient(root / HTTP_SOCKET_NAME)
    sid = f"hv-push-{os.getpid()}"
    pull_sid = f"hv-pull-{os.getpid()}"
    ev = root / "recall-events.jsonl"

    def ask(verb, args, session, push):
        caller = {"hook_event": "UserPromptSubmit", "prompt_id": f"{session}:1"} if push else None
        r = client.verb(verb, args, session=session, caller=caller, deadline_s=120, timeout=150)
        return _ok(r)["result"]

    scan_args = {"text": SCAN_PROMPT}
    recall_args = {"query": RECALL_PROMPT, "k": 12, "scope": "both", "pack": True,
                   "trigger": "prompt"}
    with rate(root, "1"):
        pulled = ask("rmx_scan_prompt", dict(scan_args), pull_sid, False)
        ask("rmx_memory_recall", dict(recall_args), pull_sid, False)
        assert _capture_rows(root, pull_sid) == [], "a pull (no hook_event) wrote a capture row"
        assert not [e for e in (json.loads(ln) for ln in ev.read_text().splitlines() if ln.strip())
                    if e.get("session") == pull_sid and e.get("stage") == "held_out"], \
            "a pull held an item out"
        n0 = len(ev.read_text().splitlines()) if ev.exists() else 0
        pushed = ask("rmx_scan_prompt", dict(scan_args), sid, True)
        ask("rmx_memory_recall", dict(recall_args), sid, True)
        rows = [json.loads(ln) for ln in ev.read_text().splitlines()[n0:] if ln.strip()]
    caps = _capture_rows(root, sid)
    by_channel = {c: [r for r in caps if r["channel"] == c] for c in ("scan_prompt", "prompt_recall")}
    for verb, channel in (("rmx_scan_prompt", "scan_prompt"), ("rmx_memory_recall", "prompt_recall")):
        assert len(by_channel[channel]) == 1, (
            f"{verb}: expected 1 capture row, received {len(by_channel[channel])}")
        assert by_channel[channel][0]["invocation"] == "mod", by_channel[channel][0]
    held = [e for e in rows if e.get("session") == sid and e.get("stage") == "held_out"]
    assert held, "a push at hold-out rate 1 withheld nothing"
    assert len(pushed["text"]) < len(pulled["text"]), "the push's scan text was not thinned"


# ======================================================= task 24.6 A1 (4): the curator line ===

def test_a_mods_prompt_gets_the_curator_line_once_per_change(shared):
    """Task 24.6 A1 (4), bug-476 through the mod's request: `rmx_curator(status)` under the
    mod's push caller (`hook_event` UserPromptSubmit, the request's session) answers the line
    once per session and again only when it changes; the same call with no hook event (an
    agent's pull) and another session always get it. The shell's twin is
    `tests/test_scan_prompt_dedup.py::test_the_curator_line_is_said_once_per_change_per_session`."""
    from refmatrix import gmd_curator
    root = shared.root
    c = shared.client()
    sess, other = "S-a1-cur-one", "S-a1-cur-two"
    gmd_curator.write_spool(root, [str(root.parent / "docs" / f"a1_cur_{i}.md")
                                   for i in range(3)])

    def status(session: str, hook: bool) -> dict:
        caller = {"hook_event": "UserPromptSubmit", "prompt_id": f"{session}:1"} if hook else None
        return _ok(c.verb("rmx_curator", {"action": "status"}, session=session,
                          caller=caller))["result"]

    first = status(sess, True)
    assert first["text"].startswith("curator-queue: "), f"control: no curator line: {first}"
    again = status(sess, True)
    assert again["text"] == "" and again.get("said_before") is True, (
        f"bug-476: the mod's push got an unchanged line twice: {again}")
    assert status(sess, False)["text"] == first["text"], "a pull (no hook event) lost the line"
    assert status(other, True)["text"] == first["text"], "another session never got the line"
    gmd_curator.write_spool(root, [str(root.parent / "docs" / "a1_cur_3.md")])
    changed = status(sess, True)
    assert changed["text"].startswith("curator-queue: ") and changed["text"] != first["text"], (
        f"a changed line was not given: {changed}")
    assert status(sess, True)["text"] == "", "bug-476: the changed line given twice"
